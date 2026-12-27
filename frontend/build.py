"""Compile the Python site using ARKlight's build pipeline."""
import argparse
from pathlib import Path

from arklight.compiler.pipeline import build


if __name__ == "__main__":
    frontend = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument("-o", type=Path, default=frontend.parent / "build")
    args = parser.parse_args()
    build(frontend / "site.py", args.o, devtools_console_reminder=False)
