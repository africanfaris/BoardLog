"""Entry point for the portable Windows application."""

import sys


def smoke_test():
    """Check bundled dependencies, model files and UCI without opening a game."""
    import tkinter as tk

    import chess

    from boardlog.browserboard import BrowserVision
    from boardlog.game import engine, recommend
    from boardlog.overlay import arrow_pixels
    from boardlog.panelui import GOLD, mark, plate
    from boardlog.robloxboard import RobloxVision

    root = tk.Tk()
    root.withdraw()
    try:
        plate(root, 0, 0, 32, 32, GOLD, art=mark)
        root.update_idletasks()
        for vision in [RobloxVision(), BrowserVision("Lichess"), BrowserVision("Chess.com")]:
            if vision.refs.shape[0] != 12:
                raise RuntimeError("Invalid piece model")
        board = chess.Board()
        for san in ("f3", "e5", "g4"):
            board.push_san(san)
        process = engine()
        try:
            score, move = recommend(process, board)
            if not score.is_mate() or board.san(move) != "Qh4#":
                raise RuntimeError("Expected Stockfish to find mate in one")
            arrow_pixels(move, True, 640)
        finally:
            process.quit()
    finally:
        root.destroy()


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        smoke_test()
    else:
        from boardlog.__main__ import run

        run()
