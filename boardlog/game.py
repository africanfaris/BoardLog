"""Reconcile board observations, persist PGN and query the UCI engine."""

import datetime
import io
import os
import subprocess

import chess.engine
import chess.pgn

from .paths import ROOT
from .reader import START, placement, recover, resolve_glow

GAMES = ROOT / "Games"


class Recorder:
    """Maintain one game, writing the move list before analysis is available."""

    def __init__(self, folder=GAMES, site="Roblox"):
        self.folder = folder
        self.site = site
        self.board = chess.Board()
        self.black = None
        self.path = None
        self.scores = {}
        self.events = []
        self.generation = 0
        self.loaded = False

    def begin(self, black, board=None):
        self.black = black
        self.board = chess.Board() if board is None else board
        self.events = []
        self.path = None
        self.scores = {}
        self.generation += 1
        self.loaded = True

    def attach(self, grid, turn, black):
        # A partial game has no verifiable castling or en passant history.
        grid = resolve_glow(grid, self.board, black)
        if not grid:
            return False
        b = chess.Board(placement(grid, black) + (" w" if turn else " b") + " - - 0 1")
        if not b.is_valid():
            return False
        self.begin(black, b)
        return True

    def resume(self, grid):
        try:
            path = max(self.folder.glob("*.pgn"), key=lambda p: p.stat().st_mtime)
            game = chess.pgn.read_game(io.StringIO(path.read_text(encoding="utf8")))
            if not game or game.errors:
                return False
            black = game.headers.get("Black") == "You"
            b = game.end().board()
            grid = resolve_glow(grid, b, black)
            if not grid:
                return False
            fen = placement(grid, black)
            if b.board_fen() != fen and not recover(b, fen, 4):
                return False
            self.begin(black, game.board())
            self.path = path
            for node in game.mainline():
                self.add(node.move)
                if node.eval():
                    self.scores[len(self.events)] = node.eval()
            return True
        except (ValueError, OSError, AttributeError):
            return False

    def add(self, m):
        b = self.board
        self.events.append((b.fullmove_number, b.turn, b.san(m), m.uci()))
        b.push(m)

    def update(self, grid: str) -> str:
        """Accept a stable frame. Return live, attach or lost for the UI."""
        if "?" in grid:
            if self.black is None and not self.resume(grid):
                return "attach"
            grid = resolve_glow(grid, self.board, self.black)
            if not grid:
                return "lost"
        fens = [placement(grid, k) for k in (False, True)]
        if self.black is not None and fens[self.black] == self.board.board_fen():
            return "live"
        if self.site != "Roblox" and self.black is not None:
            if fens[not self.black] == self.board.board_fen():
                self.black = not self.black
                return "live"
            # Analysis boards let the user step back and branch. Preserve
            # the old PGN, then start a separate file on the next move.
            back = self.board.copy()
            while back.move_stack:
                back.pop()
                if back.board_fen() == fens[self.black]:
                    self.board = back
                    self.events = self.events[: len(back.move_stack)]
                    self.scores = {k: v for k, v in self.scores.items() if k <= len(self.events)}
                    self.path = None
                    self.generation += 1
                    return "live"
        if START in fens:
            self.begin(bool(fens.index(START)))
            return "live"
        if self.black is None:
            if not self.loaded:
                self.loaded = True
                self.resume(grid)
            if self.black is None:
                for side in [False, True]:
                    seq = recover(chess.Board(), fens[side])
                    if seq:
                        self.begin(side)
                        break
                else:
                    return "attach"
        if fens[self.black] == self.board.board_fen():
            return "live"
        seq = recover(self.board, fens[self.black])
        if not seq:
            return "lost"
        for m in seq:
            self.add(m)
        self.save()
        return "live"

    def save(self):
        if not self.events:
            return
        self.folder.mkdir(exist_ok=True, parents=True)
        if self.path is None:
            self.path = self.folder / (
                datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f") + ".pgn"
            )
        game = chess.pgn.Game.from_board(self.board)
        game.headers.update(
            {
                "Event": self.site + " Chess" if self.site == "Roblox" else self.site + " analysis",
                "Site": self.site,
                "Date": self.path.name[:10].replace("-", "."),
                "White": "Opponent" if self.black else "You",
                "Black": "You" if self.black else "Opponent",
            }
        )
        for i, node in enumerate(game.mainline(), 1):
            if i in self.scores:
                node.set_eval(self.scores[i])
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(str(game) + "\n\n", encoding="utf8")
        os.replace(tmp, self.path)


def engine():
    return chess.engine.SimpleEngine.popen_uci(
        str(ROOT / "stockfish.exe"), creationflags=subprocess.CREATE_NO_WINDOW, timeout=8
    )


def recommend(
    e: chess.engine.SimpleEngine, board: chess.Board
) -> tuple[chess.engine.PovScore, chess.Move | None]:
    info = e.analyse(
        board, chess.engine.Limit(time=0.31), info=chess.engine.INFO_SCORE | chess.engine.INFO_PV
    )
    line = info.get("pv", [])
    move = line[0] if line and not board.is_game_over() and board.is_legal(line[0]) else None
    return info["score"], move


def evaluate(e, board):
    return recommend(e, board)[0]


def format_score(score):
    pov = score.white()
    if pov.is_mate():
        return (
            ("White" if pov.score(mate_score=100000) > 0 else "Black")
            + "  M"
            + str(abs(pov.mate()))
        )
    return f"{pov.score() / 100:+.2f}"
