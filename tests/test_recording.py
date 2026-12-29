"""Regression cases for changes between two stable video frames."""

import tempfile
import unittest
from pathlib import Path

import chess
import chess.pgn

from boardlog.game import Recorder
from boardlog.reader import grid_for, placement, recover, resolve_glow


def play(board, line):
    for san in line.split():
        board.push_san(san)
    return board


class MoveRecovery(unittest.TestCase):
    def test_round_trip_for_both_orientations(self):
        board = play(chess.Board(), "d4 Nf6 c4")
        for black in (True, False):
            self.assertEqual(placement(grid_for(board, black), black), board.board_fen())

    def test_fast_recapture(self):
        start = play(chess.Board(), "e4 e5 Nf3 Nc6 Bb5 a6")
        target = play(start.copy(), "Bxc6 dxc6")
        self.assertEqual(recover(start, target.board_fen()), target.move_stack[-2:])
        self.assertEqual(start.ply(), 6)

    def test_ambiguous_move_order(self):
        target = play(chess.Board(), "Nf3 d5 Nc3")
        self.assertIsNone(recover(chess.Board(), target.board_fen()))

    def test_special_moves(self):
        cases = [
            ("e4 e5 Nf3 Nc6 Bc4 Bc5", "O-O"),
            ("e4 a6 e5 d5", "exd6"),
            ("f3 e5 g4", "Qh4#"),
        ]
        for moves, final in cases:
            with self.subTest(move=final):
                board = play(chess.Board(), moves)
                target = play(board.copy(), final)
                self.assertEqual(recover(board, target.board_fen()), [target.peek()])

    def test_promotion_choice(self):
        start = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        for piece in "qrbn":
            target = start.copy()
            target.push_uci("a7a8" + piece)
            self.assertEqual(recover(start, target.board_fen()), [target.peek()])

    def test_obscured_stationary_piece(self):
        start = play(chess.Board(), "e4 e5")
        observed = grid_for(play(start.copy(), "Nf3"), False)
        self.assertEqual(resolve_glow(observed.replace("Q", "?"), start, False), observed)


class Recording(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.rec = Recorder(self.folder)
        self.rec.update(grid_for(chess.Board(), False))

    def test_invalid_frame_preserves_game(self):
        board = play(chess.Board(), "Nf3 d5")
        self.rec.update(grid_for(board, False))
        data = self.rec.path.read_bytes()
        self.assertEqual(self.rec.update("." * 64), "lost")
        self.assertEqual(data, self.rec.path.read_bytes())

    def test_restart_and_checkmate(self):
        board = play(chess.Board(), "f3 e5")
        self.rec.update(grid_for(board, False))
        after = Recorder(self.folder)
        after.update(grid_for(play(board, "g4 Qh4#"), False))
        self.assertEqual(self.rec.path, after.path)
        with after.path.open(encoding="utf8") as stream:
            game = chess.pgn.read_game(stream)
        self.assertFalse(game.errors)
        self.assertEqual(game.headers["Result"], "0-1")
        self.assertTrue(game.end().board().is_checkmate())

    def test_analysis_branch_preserves_old_file(self):
        rec = Recorder(self.folder, site="Lichess")
        board = chess.Board()
        for san in ("d4", "d5", "c4"):
            rec.update(grid_for(play(board, san), False))
        original = rec.path
        data = original.read_bytes()
        board.pop()
        rec.update(grid_for(board, False))
        rec.update(grid_for(play(board, "Nf3"), False))
        self.assertNotEqual(rec.path, original)
        self.assertEqual(original.read_bytes(), data)
