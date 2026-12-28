"""NOT A TRANSCRIPTION — Public top-level Fijera package namespace (v0.7.0).

Fijera (formerly PyFiji) provides pure-Python ImageJ 1.x parity (``fijera.ij1``),
cleanroom MITNC-1.0 bioimaging and format extensions (``fijera.ext``), and the display-free
NumPy/``ImagePlus`` API (``fijera.api``), backed by ``pyfiji``.
"""
from __future__ import annotations

import importlib

from fijera import _alias
from pyfiji import __version__

_alias.install()

__all__ = ["__version__", "api", "ext", "ij1"]


def __getattr__(name: str):
    if name in _alias._ALLOWED_ROOTS:
        return importlib.import_module(f"fijera.{name}")
    raise AttributeError(f"module 'fijera' has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__) | set(_alias._ALLOWED_ROOTS))
