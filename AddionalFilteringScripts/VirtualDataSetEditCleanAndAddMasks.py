"""Compatibility entry point for rebuilding the dataset masks."""

from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "VirtualDataSetEditCleanAndAddMasks.py"),
                   run_name="__main__")
