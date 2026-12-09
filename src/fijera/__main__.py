"""NOT A TRANSCRIPTION — Fijera CLI entry point (`fijera` / `python -m fijera`).

Delegates to `pyfiji.__main__.main` with `prog="fijera"` and `brand="Fijera"` without
importing `PySide6` at module import time or during headless CLI commands.
"""
from __future__ import annotations

import sys


def main(argv=None):
    from pyfiji.__main__ import main as _pyfiji_main

    return _pyfiji_main(argv, prog="fijera", brand="Fijera")


if __name__ == "__main__":
    sys.exit(main())
