"""Compatibility entry point for the original single-file generator command."""

from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[2] / "main.py"), run_name="__main__")
