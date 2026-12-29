# BoardLog

<img align="right" width="258" src="docs/panel.png" alt="BoardLog showing a knight move, the evaluation and a three-move score sheet">

BoardLog turns a visible chessboard into a PGN file on Windows. It reads the board from a single window, checks each change against legal moves and asks a local Stockfish process to evaluate the position.

The gold arrow marks the suggested move. Clicks pass through it to the board. BoardLog never moves the pieces.

Designed for practice against computer opponents and for reviewing games. Close BoardLog before playing people online. See the fair play policies for [Chess.com](https://www.chess.com/legal/fair-play) and [Lichess](https://lichess.org/page/fair-play).

## Run on Windows

1. Download **BoardLog-windows-x64.zip** from [Releases](https://github.com/africanfaris/BoardLog/releases/latest).
2. Extract the entire folder to a writable location.
3. Open **BoardLog.exe**. Keep the engine and the `_internal` folder beside it.

The portable build includes Stockfish 19 and the Python runtime. It is unsigned.

<br clear="right">

## Record a game

Use the switch in the top right to choose a source. Start with all 64 squares visible and leave the window unminimized.

| Source | Setup |
| --- | --- |
| Roblox | Use a steady, overhead view of a standard board. For a new piece set, start from the normal opening position. |
| Browser | Open [Chess.com Analysis](https://www.chess.com/analysis) or [Lichess Analysis](https://lichess.org/analysis) with the default 2D pieces. Keep the board tab active. Tested in Brave. |

**Board setup** lets you mark the four outside corners of the playing squares, clockwise from the top left. Check the grid before selecting **Use board**. For unfamiliar pieces, enable **Learn starting pieces** only when all 32 pieces are on their original squares. Set **Black at bottom** if the board is reversed.

**Sync** starts a fresh record from the visible position. Choose your orientation and the side to move. A single image cannot establish castling rights, en passant rights or the prior move count. Starting from move one preserves that history.

**Games** opens the local PGN folder. Scores are in pawns from White's perspective. A positive score favors White.

## How tracking works

The reader waits for a stable position before updating the game. If frames are missing, it searches up to four half-moves for a unique legal continuation. When it cannot resolve the move order, it clears the suggestion instead of guessing. Moving cameras, overlapping pieces, custom animations and results panels can obscure a move.

Frames are processed in memory. Game records, diagnostic logs and custom piece calibration stay in the local folder and are ignored by Git.

## Development

Use 64-bit Python 3.12 with Tk on Windows. Run these commands from the checkout in PowerShell.

```powershell
python scripts/setup.py
.\.venv\Scripts\python.exe -m boardlog
```

Setup creates a virtual environment, installs the pinned dependencies and downloads the [official Stockfish 19 Windows build](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19). It checks both the archive and the extracted executable against pinned SHA-256 digests. You can also place the matching executable at `stockfish.exe` before setup.

### Tests and packaging

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe scripts/build_windows.py
```

The build writes a portable ZIP and `SHA256SUMS.txt` to `dist`. To verify a download, compare its digest with the release checksum.

```powershell
Get-FileHash .\BoardLog-windows-x64.zip -Algorithm SHA256
```

## Third-party components

[Stockfish 19](https://github.com/official-stockfish/Stockfish/tree/sf_19) runs as a separate UCI engine. Its [authors](docs/Stockfish-Authors.txt) and [GPLv3 license](docs/Stockfish-License.txt) are included. The portable build also contains [python-chess](https://github.com/niklasf/python-chess), OpenCV, NumPy, Pillow, pywin32 and windows-capture. See `notices` in the download for dependency licenses.
