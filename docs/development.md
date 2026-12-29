# Running BoardLog from source

Use 64-bit Python 3.12 with Tk on Windows. Open PowerShell in the repository root.

```powershell
python scripts/setup.py
.\.venv\Scripts\python.exe -m boardlog
```

[Setup](../scripts/setup.py) creates `.venv`, installs the pinned dependencies and downloads the [official Stockfish 19 Windows build](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19). It checks the SHA-256 hashes of both the ZIP and the extracted executable. If you already have the matching build, put it in the repository root as `stockfish.exe` before running setup.

After setup, you can also launch the app with [Start-BoardLog.cmd](../Start-BoardLog.cmd).

## Reproducing a missed move

Start with the last position the recorder got right and the first clear position after the gap. You can test the move order without replaying a whole game or capturing a video.

For example, in [test_fast_recapture](../tests/test_recording.py), the last clear position is after `1. e4 e5 2. Nf3 Nc6 3. Bb5 a6`. By the next frame the bishop and knight are gone and a black pawn is on c6. [recover](../boardlog/reader.py) has to find both `Bxc6` and `dxc6` without changing the original board.

Add similar cases to `MoveRecovery`. If two shortest lines reach the same piece placement, expect `None`. For bugs involving saved files or takebacks, see the `Recording` tests in the same file. They write to a temporary folder.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Building the portable ZIP

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe scripts/build_windows.py
```

The [build script](../scripts/build_windows.py) writes `dist/BoardLog-windows-x64.zip` and `dist/SHA256SUMS.txt`. Keep `stockfish.exe` and the entire `_internal` folder next to `BoardLog.exe` when copying the unpacked build.

[Back to BoardLog](../README.md)
