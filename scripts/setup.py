"""Prepare a local environment and a verified Stockfish 19 binary."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import venv
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
PYTHON = VENV / "Scripts" / "python.exe"
ENGINE = ROOT / "stockfish.exe"
BUILD = "stockfish-windows-x86-64-universal"
RELEASE = "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/"
ARCHIVE_SHA256 = "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7"
ENGINE_SHA256 = "45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0"


def verify(path: Path, expected: str) -> None:
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != expected:
        raise SystemExit(f"Unexpected checksum for {path.name}. Check the file before retrying.")


def install_engine() -> None:
    if ENGINE.exists():
        verify(ENGINE, ENGINE_SHA256)
        return
    print("Downloading Stockfish 19 for Windows x64...")
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        archive = Path(tmp) / "stockfish.zip"
        with urllib.request.urlopen(RELEASE + BUILD + ".zip", timeout=90) as response:
            with archive.open("wb") as out:
                shutil.copyfileobj(response, out)
        verify(archive, ARCHIVE_SHA256)
        engine = Path(tmp) / ENGINE.name
        with ZipFile(archive) as package:
            with package.open(f"stockfish/{BUILD}.exe") as src, engine.open("wb") as out:
                shutil.copyfileobj(src, out)
        verify(engine, ENGINE_SHA256)
        engine.replace(ENGINE)


def main() -> None:
    if os.name != "nt" or sys.version_info[:2] != (3, 12) or sys.maxsize < 2**32:
        raise SystemExit("Use 64-bit Python 3.12 on Windows.")
    if not PYTHON.exists():
        venv.create(VENV, with_pip=True)
    subprocess.run(
        [str(PYTHON), "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")], check=True
    )
    subprocess.run(
        [str(PYTHON), "-c", "import tkinter, chess, cv2, win32gui, windows_capture, PIL.ImageTk"],
        check=True,
    )
    install_engine()
    print("Ready. Open Start-BoardLog.cmd.")


if __name__ == "__main__":
    main()
