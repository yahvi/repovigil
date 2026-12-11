"""Root entrypoint wrapper for deployments where the Git root contains Synapse_7-main/."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent / "Synapse_7-main"
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

if __name__ == "__main__":
    runpy.run_path(str(PROJECT_DIR / "web_app.py"), run_name="__main__")
