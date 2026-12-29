# BoardLog

<img align="right" width="222" src="docs/panel.png" alt="After 3...e5, BoardLog suggests taking the pawn with the knight on f3">

[**Download for Windows x64**](https://github.com/africanfaris/BoardLog/releases/latest/download/BoardLog-windows-x64.zip) · [Release notes and checksum](https://github.com/africanfaris/BoardLog/releases/latest)

BoardLog saves your Roblox chess games as PGNs, even when the game has no export button. It reads the board from the game window and runs Stockfish 19 on your PC.

In the screenshot, Black just played `3...e5`. Stockfish suggests taking the pawn with the knight on f3. You can click straight through the gold arrow, and BoardLog records whichever move you play.

## First game

1. Unzip the whole folder somewhere you can save files. Open **BoardLog.exe**. Python and Stockfish come with it.
2. Start a game against a bot. Pick **Roblox** in the top right and keep all 64 squares in view. A steady overhead camera works best.
3. Play a move and check **Last move**. Click **Games** to open the folder with your PGNs.

<br clear="right">

The score is in pawns. Positive numbers favor White, even when you're playing Black. Turn off **Arrow** to keep recording without a hint on the board.

## Review a game in the browser

Switch to **Browser** and open [Chess.com Analysis](https://www.chess.com/analysis) or [Lichess Analysis](https://lichess.org/analysis). Keep that tab active and use the default 2D pieces. Browser tracking was tested in Brave.

Try taking back a move and playing a different one. BoardLog saves the new line in a separate PGN, so you can compare both versions afterward.

Use BoardLog for bot practice and analysis. Close it before playing people online. See the fair play rules for [Chess.com](https://www.chess.com/legal/fair-play) and [Lichess](https://lichess.org/page/fair-play).

## When the board changes

One of the first bugs showed up during a Roblox cutscene. The board went in green and came back brown, with Black's knight already on f6. BoardLog missed the move.

**Give it a moment before pressing Sync.** Once the board settles, BoardLog checks whether a sequence of up to four legal half-moves explains the change. Sometimes two move orders fit equally well. Play `1. Nf3 d5 2. Nc3` or `1. Nc3 d5 2. Nf3` and you get the same position. If BoardLog can't tell which happened, it hides the arrow.

- **Wrong board or unfamiliar pieces?** Open **Board setup** in Roblox mode. Click the four outer corners of the playing grid clockwise from the top left. Check the grid, then choose **Use board**. Only select **Learn starting pieces** when all 32 pieces are on their starting squares. Select **Black at bottom** if needed.
- **Right board, wrong move history?** Use **Sync** to start a new record from the visible position. Set the orientation and whose turn it is. Starting from move one is best when castling or en passant matters, since a screenshot alone can't tell you whether either is legal.

If you [report a missed move](https://github.com/africanfaris/BoardLog/issues/new), include the game or site, the last move BoardLog got right, and what happened next. A screenshot cropped to the board helps.

## Under the hood

BoardLog processes frames in memory. PGNs, logs and custom piece settings stay on your PC. The portable build is unsigned.

[Build and test on Windows](docs/development.md) · [Move recovery](boardlog/reader.py) · [Recording tests](tests/test_recording.py)

[Stockfish 19](https://github.com/official-stockfish/Stockfish/tree/sf_19) runs as a separate UCI engine. Its [authors](docs/Stockfish-Authors.txt) and [GPLv3 license](docs/Stockfish-License.txt) are included. The portable build also includes [python-chess](https://github.com/niklasf/python-chess), OpenCV, NumPy, Pillow, pywin32 and windows-capture. Dependency licenses are in `notices` in the download.
