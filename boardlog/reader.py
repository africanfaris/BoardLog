"""Piece classification and legal move recovery for standard chess."""

import time

import chess
import cv2
import numpy as np

from .paths import MODELS

# A square is described by dark contours and pale interiors. Hue and
# brightness of the board itself can change when a square is selected.
SIDE = 64
START = chess.Board().board_fen()


def features(board):
    im = cv2.resize(board, (SIDE * 8, SIDE * 8), interpolation=cv2.INTER_AREA)
    b, g, r = [ch.astype(np.int16) for ch in cv2.split(im)[:3]]
    neutral = np.maximum(np.maximum(b, g), r) - np.minimum(np.minimum(b, g), r)
    dark = (g < 111) & (neutral < 7)
    light = (g > 195) & (neutral < 6)
    out = []
    for mask in (dark, light):
        x = mask.reshape(8, SIDE, 8, SIDE).transpose(0, 2, 1, 3).reshape(64, SIDE, SIDE).copy()
        x[:, :10] = False
        x[:, 58:] = False
        x[:, :, :6] = False
        x[:, :, 58:] = False
        x[:, 51:, :14] = False
        x[:, 51:, 50:] = False
        out.append(x.reshape(64, 16, 4, 16, 4).mean((2, 4), dtype=np.float32))
    return np.stack(out, 1)


class Vision:
    def __init__(self):
        data = np.load(MODELS / "model.npz")
        self.labels = str(data["labels"])
        self.refs = data["refs"].reshape(12, -1)
        self.sq = (self.refs**2).sum(1)
        self.last_rect = None

    def classify(self, board):
        x = features(board).reshape(64, -1)
        sq = (x * x).sum(1)
        score = 2 * cv2.gemm(x, self.refs.T, 1, None, 0) / (sq[:, None] + self.sq)
        best = score.argmax(1)
        quality = score.max(1)
        # Match the piece itself, irrespective of the board's colors. A
        # partial silhouette is reconciled with the legal move history.
        result = "".join(
            self.labels[j] if v >= 0.84 else "?" if v > 0.135 else "."
            for j, v in zip(best, quality)
        )
        return result, quality

    def crop(self, im, client):
        h, w = im.shape[:2]
        cw, ch = client
        boxes = []
        if self.last_rect:
            boxes.append(self.last_rect)
        for width, height, dx, dy in [
            (cw, ch, (w - cw) // 2, h - ch),
            (w, h, 0, 0),
            (cw, ch, 0, h - ch - 8),
        ]:
            if width < 260 or height < 260:
                continue
            for scale in [0.845, 0.84, 0.85, 0.835, 0.86, 0.82, 0.8, 0.875, 0.9, 0.95]:
                side = round(min(height * scale, width * 0.96) / 8) * 8
                boxes.append((dx + (width - side) // 2, dy + (height - side) // 2, side))
        # Look for alternating squares of either theme along the
        # margins of each piece. Rank closer fits using grid boundaries.
        best = 0
        rect = None
        for x, y, s in dict.fromkeys(boxes):
            if x < 0 or y < 0 or x + s > w or y + s > h:
                continue
            xs = x + ((np.arange(8) + 0.085) * s / 8).astype(int)
            ys = y + ((np.arange(8) + 0.39) * s / 8).astype(int)
            samples = im[ys[:, None], xs, :3].astype(float)
            checks = np.indices((8, 8)).sum(0) % 2 == 0
            even = np.median(samples[checks], axis=0)
            odd = np.median(samples[~checks], axis=0)
            channel = int(np.argmax(abs(even - odd)))
            sign = 1 if even[channel] > odd[channel] else -1
            light, dark = even[channel] * sign, odd[channel] * sign
            g = samples[:, :, channel] * sign
            contrast = light - dark
            if contrast < 17:
                continue
            split = (light + dark) / 2
            hits = (((g > split) & checks) | ((g < split) & ~checks)).sum()
            if hits < 45:
                continue
            edge = (np.arange(1, 8) * s / 8).astype(int)
            a = im[ys[:, None], x + edge - 2, channel].astype(float)
            b = im[ys[:, None], x + edge + 1, channel].astype(float)
            c = im[y + edge[:, None] - 2, xs, channel].astype(float)
            d = im[y + edge[:, None] + 1, xs, channel].astype(float)
            edge_min = max(12, contrast * 0.45)
            fit = hits + (abs(a - b) > edge_min).sum() + (abs(c - d) > edge_min).sum()
            if fit > best:
                best = fit
                rect = (x, y, s)
            if fit > 145:
                break
        if not rect or best < 86:
            # Textured and very low contrast themes may have no grid
            # edges. Locate the board from its pieces in the last bounds.
            for x, y, s in dict.fromkeys(boxes[:2]):
                if x < 0 or y < 0 or x + s > w or y + s > h:
                    continue
                region = im[y : y + s, x : x + s, :3]
                grid, q = self.classify(region)
                if grid.count("K") == grid.count("k") == 1 and (q > 0.89).sum() >= 3:
                    self.last_rect = (x, y, s)
                    return region
            return
        self.last_rect = rect
        x, y, s = rect
        return im[y : y + s, x : x + s, :3]


def resolve_glow(grid, board, black):
    if "?" not in grid:
        return grid
    if grid.count("?") > 6:
        return None
    visible = grid[::-1] if black else grid
    known = chess.BaseBoard.empty()
    mask = 0
    for i, c in enumerate(visible):
        if c == "?":
            continue
        mask |= 1 << (i ^ 56)
        if c != ".":
            known.set_piece_at(i ^ 56, chess.Piece.from_symbol(c))

    def matches(b):
        return (b.occupied & mask) == known.occupied and all(
            (b.pieces_mask(kind, color) & mask) == known.pieces_mask(kind, color)
            for kind in chess.PIECE_TYPES
            for color in chess.COLORS
        )

    if matches(board):
        return grid_for(board, black)
    b = board.copy(stack=False)
    for depth in (1, 2):
        found = None
        for m in b.legal_moves:
            b.push(m)
            for reply in b.legal_moves if depth == 2 else (None,):
                if reply:
                    b.push(reply)
                if matches(b):
                    candidate = grid_for(b, black)
                    if found and candidate != found:
                        return None
                    found = candidate
                if reply:
                    b.pop()
            b.pop()
        if found:
            return found
    # Several plies can pass during a scene change. Try keeping masked
    # stationary pieces only when a unique legal sequence explains the rest.
    before = grid_for(board, black)
    restored = "".join(old if observed == "?" else observed for old, observed in zip(before, grid))
    if recover(board, placement(restored, black), 4):
        return restored
    return None


def grid_for(board, black):
    s = "".join(str(board.piece_at(i ^ 56) or ".") for i in range(64))
    return s[::-1] if black else s


def placement(grid: str, black: bool) -> str:
    """Convert 64 symbols in screen order to the placement field of a FEN."""
    if black:
        grid = grid[::-1]
    result = chess.BaseBoard.empty()
    for i, c in enumerate(grid):
        if c != ".":
            result.set_piece_at(i ^ 56, chess.Piece.from_symbol(c))
    return result.board_fen()


def recover(board: chess.Board, fen: str, limit: int = 4) -> list[chess.Move] | None:
    """Return a unique shortest matching line or None on ambiguity or timeout."""
    # Accept only a unique shortest legal sequence. Prefer pieces whose
    # source is gone and whose destination is visible in the new frame.
    target = chess.BaseBoard.empty()
    target.set_board_fen(fen)
    if len(target.pieces(chess.KING, True)) != 1 or len(target.pieces(chess.KING, False)) != 1:
        return None
    if len(target.piece_map()) > len(board.piece_map()):
        return None
    board = board.copy(stack=False)
    goal = target.piece_map()
    deadline = time.monotonic() + 0.22

    def search(depth):
        if time.monotonic() > deadline:
            raise TimeoutError
        here = board.piece_map()
        if depth == 0:
            if here == goal:
                yield []
            return
        diff = {s for s, p in here.items() if goal.get(s) != p}
        if len(diff) > depth * 2:
            return
        for m in board.generate_legal_moves():
            if m.from_square not in diff:
                continue
            end = goal.get(m.to_square)
            if depth <= 2:
                # With two plies left the opponent may immediately take
                # the moving piece, replacing it on the very same square.
                stays = (
                    end
                    and end.color == board.turn
                    and end.piece_type == (m.promotion or here[m.from_square].piece_type)
                )
                recaptured = depth == 2 and end and end.color != board.turn
                if not (stays or recaptured):
                    continue
            board.push(m)
            try:
                for seq in search(depth - 1):
                    yield [m] + seq
            finally:
                board.pop()

    try:
        for n in range(1, limit + 1):
            it = search(n)
            answer = next(it, None)
            if answer:
                return answer if next(it, None) is None else None
    except TimeoutError:
        pass
    return None
