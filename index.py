"""Vercel entrypoint for the PM3 Constructions & Contractors Flask app."""
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent / "pm3-website"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from app import app  # noqa: E402, F401
