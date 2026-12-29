"""Paths relative to the checkout, independent of the launch directory."""

import sys
from pathlib import Path

ROOT = (
    Path(sys.executable).parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)
MODELS = Path(__file__).resolve().parent / "models"
