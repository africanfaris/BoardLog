"""Adaptive Roblox board location, calibration and perspective mapping."""

import threading
import time

import chess
import cv2
import numpy as np

from .browserboard import locate, verify
from .paths import MODELS, ROOT
from .reader import Vision, grid_for

LABELS = "pnbrqkPNBRQK"
SQUARE = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])


def shape_data(board):
    # Estimate each square's background separately, so a change in
    # square colors or last-move highlights need no new templates.
    im = cv2.resize(board, (384, 384), interpolation=cv2.INTER_AREA)
    tiles = (
        im.reshape(8, 48, 8, 48, 3)
        .transpose(0, 2, 1, 3, 4)
        .reshape(64, 48, 48, 3)
        .astype(np.float32)
    )
    border = tiles[:, 11:37:2, [2, 45]].reshape(64, -1, 3)
    bg = np.median(border, axis=1)[:, None, None, :]
    diff = np.max(abs(tiles - bg), axis=3)
    fg = np.clip((diff - 14) / 27, 0, 1)
    fg[:, :5] = 0
    fg[:, 44:] = 0
    fg[:, :, :5] = 0
    fg[:, :, 43:] = 0
    fg[:, 38:, :10] = 0
    fg[:, 38:, 38:] = 0
    # Three channels for foreground shape, brightness and chroma.
    light = np.clip((tiles.mean(3) - 85) / 120, 0, 1)
    tint = np.clip((tiles[:, :, :, 2] - tiles[:, :, :, 0] + 80) / 160, 0, 1)
    planes = [fg * 0.48, fg * light, fg * (1 - light), fg * tint * 0.55, fg * (1 - tint) * 0.55]
    return np.stack(planes, 1).reshape(64, 5, 16, 3, 16, 3).mean((3, 5)).reshape(64, -1)


def compare(f, refs):
    denom = (f * f).sum(1)[:, None] + (refs * refs).sum(1)[None, :] + 1e-5
    score = 2 * cv2.gemm(f, refs.T, 1, None, 0) / denom
    best = score.argmax(1)
    quality = score.max(1)
    result = "".join(
        LABELS[j] if v > 0.79 else "." if v < 0.23 else "?" for j, v in zip(best, quality)
    )
    return result, quality


def train(board, grid):
    f = shape_data(board)
    refs = np.stack([f[[i for i, c in enumerate(grid) if c == label]].mean(0) for label in LABELS])
    predicted, q = compare(f, refs)
    if predicted != grid or not np.isfinite(refs).all():
        raise ValueError("Check the corners and show all 32 starting pieces.")
    return refs


def try_start(f):
    occ = np.sum(f * f, axis=1)
    if occ[16:48].max() > 7 or min(occ[:16].min(), occ[48:].min()) < 11:
        return
    planes = f.reshape(64, 5, -1).sum(2)
    value = planes[:, 1] / (planes[:, 1] + planes[:, 2] + 1e-4)
    if abs(np.median(value[:16]) - np.median(value[48:])) < 0.18:
        return
    black = np.median(value[:16]) > np.median(value[48:])
    grid = grid_for(chess.Board(), black)
    refs = np.stack([f[[i for i, c in enumerate(grid) if c == label]].mean(0) for label in LABELS])
    predicted, q = compare(f, refs)
    if predicted == grid and min(q[:16].min(), q[48:].min()) > 0.85:
        return refs


class Selection:
    def __init__(self):
        self.request = threading.Event()
        self.params = None
        self.revision = 0

    def change(self, points=None, refs=None):
        self.params = (points, refs) if points is not None else None
        self.revision += 1


selection = Selection()


def corners(points, w, h):
    return np.array(points, np.float32) * [w, h]


def warp(im, points):
    h, w = im.shape[:2]
    p = corners(points, w, h).astype(np.float32)
    matrix = cv2.getPerspectiveTransform(p, SQUARE * 640)
    return cv2.warpPerspective(im, matrix, (640, 640))[:, :, :3]


class RobloxVision(Vision):
    def __init__(self):
        super().__init__()
        self.base = Vision()
        self.next_scan = 0
        self.revision = -1
        self.models = []
        for path in (MODELS / "rochess.npz", ROOT / "custom.npz"):
            if path.exists():
                with np.load(path) as data:
                    self.models.append(data["refs"])
        self.learned = None
        self.manual = None
        self.layout = None
        self.force = None

    def crop(self, im, client):
        if self.revision != selection.revision:
            self.revision = selection.revision
            self.manual = selection.params
            self.learned = None
            self.last_rect = None
            self.next_scan = 0
        self.force = None
        if self.manual:
            self.layout, self.force = self.manual
            return warp(im, self.layout)
        if self.last_rect and verify(im, self.last_rect):
            x, y, s = self.last_rect
            self.layout = self.last_rect
            return im[y : y + s, x : x + s, :3]
        # Retain the original detector for animated and low contrast themes.
        crop = self.base.crop(im, client)
        if crop is not None:
            self.layout = self.base.last_rect
            return crop
        if time.monotonic() >= self.next_scan:
            self.next_scan = time.monotonic() + 0.32
            self.last_rect = locate(im)
            if self.last_rect:
                x, y, s = self.last_rect
                self.layout = self.last_rect
                return im[y : y + s, x : x + s, :3]

    def classify(self, board):
        if self.force is not None:
            return compare(shape_data(board), self.force)
        raw, q = self.base.classify(board)
        if raw.count("k") == raw.count("K") == 1 and raw.count("?") <= 2 and (q > 0.93).sum() >= 3:
            return raw, q
        f = shape_data(board)
        if self.learned is None:
            self.learned = try_start(f)
        models = ([self.learned] if self.learned is not None else []) + self.models

        def rating(grid, confidence):
            return (
                (confidence > 0.9).sum()
                - grid.count("?") * 2
                - 12 * (abs(grid.count("K") - 1) + abs(grid.count("k") - 1))
            )

        options = [(raw, q)] + [compare(f, m) for m in models]
        return max(options, key=lambda pair: rating(*pair))
