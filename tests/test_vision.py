"""Synthetic geometry tests. No live window or user screenshots required."""

import unittest

import chess
import cv2
import numpy as np

from boardlog.browserboard import BrowserVision, locate
from boardlog.overlay import arrow_pixels, square_center
from boardlog.robloxboard import SQUARE, RobloxVision, warp


class BoardGeometry(unittest.TestCase):
    def test_grid_off_center(self):
        for x, y, size in [(75, 130, 448), (400, 20, 640)]:
            image = np.zeros((720, 1200, 4), dtype=np.uint8)
            grid = (np.indices((8, 8)).sum(axis=0) % 2).astype(np.uint8)
            values = cv2.resize(grid, (size, size), interpolation=cv2.INTER_NEAREST)
            image[y : y + size, x : x + size, :3] = 220 - 110 * values[:, :, None]
            self.assertEqual(locate(image), (x, y, size))

    def test_perspective(self):
        points = np.float32([[200, 60], [700, 95], [860, 675], [40, 630]])
        board = np.zeros((640, 640, 3), dtype=np.uint8)
        board[160:240, 320:400] = 255
        matrix = cv2.getPerspectiveTransform(SQUARE * 640, points)
        frame = cv2.warpPerspective(board, matrix, (960, 720))
        flat = warp(frame, points / [960, 720])
        self.assertGreater(flat[200, 360].mean(), 240)
        self.assertLess(flat[100, 360].mean(), 10)

    def test_black_orientation(self):
        for square in chess.SQUARES:
            white = square_center(square, False, 800)
            black = square_center(square, True, 800)
            np.testing.assert_allclose(white + black, [800, 800])

    def test_arrow_tip(self):
        move = chess.Move.from_uci("d2d4")
        for black in (True, False):
            x, y, bitmap = arrow_pixels(move, black, 800)
            tx, ty = square_center(move.to_square, black, 800).astype(int)
            self.assertGreater(bitmap[ty - y, tx - x, 3], 0)

    def test_packaged_templates(self):
        for vision in (RobloxVision(), BrowserVision("Lichess"), BrowserVision("Chess.com")):
            self.assertEqual(vision.refs.shape[0], 12)
            self.assertTrue(np.isfinite(vision.refs).all())
