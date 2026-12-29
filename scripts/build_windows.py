"""Build the portable Windows distribution from an installed checkout."""

import hashlib
import importlib.metadata as metadata
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from setup import ENGINE, ENGINE_SHA256, ROOT, verify

APP = "BoardLog"
DIST = ROOT / "dist"
PORTABLE = DIST / APP
BUILD = ROOT / "build"


def notices():
    destination = PORTABLE / "notices"
    for name in ("chess", "numpy", "opencv-python", "pillow", "pywin32", "windows-capture"):
        dist = metadata.distribution(name)
        for file in dist.files or []:
            if "licen" not in file.name.lower() or ".." in file.parts:
                continue
            target = destination / name / str(file)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dist.locate_file(file), target)
    for file in ("LICENSE.txt", "README.txt"):
        original = Path(sys.base_prefix) / file
        if original.exists():
            shutil.copyfile(original, destination / ("Python-" + file))
    for name in ("Stockfish-Authors.txt", "Stockfish-License.txt"):
        shutil.copyfile(ROOT / "docs" / name, destination / name)


def build():
    verify(ENGINE, ENGINE_SHA256)
    BUILD.mkdir(exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--windowed",
            "--onedir",
            "--name",
            APP,
            "--paths",
            str(ROOT),
            "--specpath",
            str(BUILD),
            "--add-data",
            str(ROOT / "boardlog" / "models") + ";boardlog/models",
            "--noupx",
            "--log-level",
            "WARN",
            str(ROOT / "scripts" / "desktop.py"),
        ],
        cwd=ROOT,
        check=True,
    )
    shutil.copyfile(ENGINE, PORTABLE / "stockfish.exe")
    shutil.copyfile(ROOT / "README.md", PORTABLE / "README.md")
    notices()
    archive = DIST / "BoardLog-windows-x64.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as bundle:
        for path in sorted(PORTABLE.rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(DIST))
    with archive.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    (DIST / "SHA256SUMS.txt").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    print(archive, digest)


if __name__ == "__main__":
    build()
