"""Pytest configuration adding src/ and backend/ to sys.path."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
BACKEND_DIR = ROOT / "backend"

for p in (str(SRC_DIR), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault("ENABLE_YFINANCE", "false")
os.environ.setdefault("ENVIRONMENT", "development")
