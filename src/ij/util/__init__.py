"""NOT A TRANSCRIPTION — Fiji-style camelCase compatibility shim for ``ij.util``.

Exposes ``Tools`` matching the static utility methods of ImageJ 1.x's ``ij.util.Tools``.
"""
from __future__ import annotations

import hashlib
import math
import os
import pathlib
import shutil
import struct
from collections.abc import Sequence
from typing import Any

import numpy as np

from ij._wrap import coerce_color


def _is_delim(ch: str) -> bool:
    return ch.isspace() or ch in (",", ";")


def _with_backslash(ch: str) -> str:
    return {
        "b": "\b",
        "t": "\t",
        "f": "\f",
        "r": "\r",
        "n": "\n",
    }.get(ch, ch)


class Tools:
    """camelCase facade for ``ij.util.Tools`` static utility methods."""

    hexDigits: tuple[str, ...] = (
        "0", "1", "2", "3", "4", "5", "6", "7",
        "8", "9", "A", "B", "C", "D", "E", "F",
    )

    @staticmethod
    def c2hex(c: Any) -> str:
        """Convert a color (RGB tuple, hex, int, or name) to ``#RRGGBB``."""
        rgb = coerce_color(c)
        r, g, b = (0, 0, 0) if rgb is None else rgb
        return f"#{r & 0xFF:02X}{g & 0xFF:02X}{b & 0xFF:02X}"

    @staticmethod
    def f2hex(f: float) -> str:
        """Convert a float32 value to a 9-char ``#XXXXXXXX`` hex string."""
        bits = struct.unpack(">I", struct.pack(">f", float(f)))[0]
        return f"#{bits:08X}"

    @staticmethod
    def int2hex(i: int, digits: int) -> str:
        """Convert an int to a zero-padded uppercase hex string of exact length ``digits``."""
        n = max(int(digits), 0)
        if n == 0:
            return ""
        mask = (1 << (4 * n)) - 1
        return f"{int(i) & mask:0{n}X}"

    @staticmethod
    def getStatistics(a: Sequence[float] | np.ndarray) -> Any:
        """Return ``ImageStatistics`` computed over 1-D values ``a``."""
        from ij.process import FloatProcessor

        arr = np.asarray(a, dtype=np.float32).reshape(1, -1)
        return FloatProcessor(arr.shape[1], 1, arr).getStatistics()

    @staticmethod
    def getMinMax(a: Sequence[float] | np.ndarray) -> list[float]:
        """Return ``[min, max]`` ignoring NaNs (or ``[nan, nan]`` if empty/all-NaN)."""
        mn = math.nan
        mx = math.nan
        found = False
        for v in a:
            fv = float(v)
            if math.isnan(fv):
                continue
            if not found:
                mn = mx = fv
                found = True
            else:
                if fv < mn:
                    mn = fv
                elif fv > mx:
                    mx = fv
        return [mn, mx]

    @staticmethod
    def toDouble(a: Sequence[float] | np.ndarray | None) -> list[float] | None:
        if a is None:
            return None
        return [float(v) for v in a]

    @staticmethod
    def toFloat(a: Sequence[float] | np.ndarray | None) -> list[float] | None:
        if a is None:
            return None
        return [float(np.float32(v)) for v in a]

    @staticmethod
    def addToArray(a: Any, value: float) -> None:
        """Add ``value`` in-place to every element of array/list ``a``."""
        if isinstance(a, np.ndarray):
            a += value
            return
        fv = float(value)
        for i in range(len(a)):
            a[i] = a[i] + fv

    @staticmethod
    def indexOf(array: Sequence[Any], key: Any) -> int:
        """Return index of first element equal to ``key``, or ``-1``."""
        for i, item in enumerate(array):
            if key is None:
                if item is None:
                    return i
            elif item == key:
                return i
        return -1

    @staticmethod
    def fixNewLines(s: str | None) -> str | None:
        """Convert carriage returns ``\\r`` to line feeds ``\\n``."""
        if s is None:
            return None
        return str(s).replace("\r", "\n")

    @staticmethod
    def parseDouble(s: str | None, defaultValue: float = math.nan) -> float:
        """Parse string ``s`` as a float, returning ``defaultValue`` on failure."""
        if s is None:
            return float(defaultValue)
        try:
            return float(str(s).strip())
        except (TypeError, ValueError):
            return float(defaultValue)

    @staticmethod
    def getDecimalPlaces(n1: float, n2: float | None = None) -> int:
        """Return decimal places needed to display ``n1`` (or ``n1`` and ``n2``), or ``-2`` for sci."""
        if n2 is not None:
            f1, f2 = float(n1), float(n2)
            if (not math.isnan(f1) and math.isfinite(f1) and int(f1) == f1
                    and not math.isnan(f2) and math.isfinite(f2) and int(f2) == f2):
                return 0
            d1 = Tools.getDecimalPlaces(f1)
            d2 = Tools.getDecimalPlaces(f2)
            if d1 == 0:
                return d2
            if d2 == 0:
                return d1
            if d1 < 0 or d2 < 0:
                return d1
            return max(d1, d2)

        n = float(n1)
        if math.isnan(n) or (math.isfinite(n) and abs(n) < 2147483648 and int(n) == n):
            return 0
        s = str(n)
        if "e" in s or "E" in s:
            return -2
        while s.endswith("0"):
            s = s[:-1]
        idx = s.find(".")
        if idx == -1:
            return 0
        digits = len(s) - idx - 1
        return min(digits, 4)

    @staticmethod
    def split(s: str, delim: str = " \t\n\r") -> list[str]:
        """Split ``s`` using Java ``StringTokenizer`` semantics (or line splitting for ``\\n``)."""
        text = str(s)
        if delim == "\n":
            return text.splitlines()
        delim_set = set(delim)
        tokens: list[str] = []
        buf: list[str] = []
        for ch in text:
            if ch in delim_set:
                if buf:
                    tokens.append("".join(buf))
                    buf.clear()
            else:
                buf.append(ch)
        if buf:
            tokens.append("".join(buf))
        return tokens

    @staticmethod
    def rank(values: Sequence[Any]) -> list[int]:
        """Return sorted indices of ``values`` (case-insensitive for strings, numeric otherwise)."""
        seq = list(values)
        if not seq:
            return []
        if all(isinstance(v, str) for v in seq):
            return sorted(range(len(seq)), key=lambda i: seq[i].lower())
        return sorted(range(len(seq)), key=lambda i: float(seq[i]))

    @staticmethod
    def resampleArray(y1: Sequence[float] | np.ndarray, len2: int) -> list[float]:
        """Linearly resample ``y1`` to length ``len2`` (Tools.java:321-348)."""
        arr = [float(v) for v in y1]
        len1 = len(arr)
        n2 = int(len2)
        if n2 <= 0:
            return []
        if len1 == 0:
            return [0.0] * n2
        if len1 == 1:
            return [arr[0]] * n2
        if n2 == 1:
            return [arr[-1]]
        factor = (n2 - 1) / (len1 - 1)
        out = [0.0] * n2
        for jj in range(n2 - 1):
            pos = jj / factor
            left = int(math.floor(pos))
            right = min(left + 1, len1 - 1)
            frac = pos - left
            out[jj] = arr[left] + frac * (arr[right] - arr[left])
        out[n2 - 1] = arr[len1 - 1]
        return out

    @staticmethod
    def openFromIJJarAsString(path: str) -> str | None:
        """Open a bundled IJ1 macro/text resource by jar-relative path."""
        rel = str(path).lstrip("/")
        base = pathlib.Path(__file__).resolve().parent.parent / "pyfiji" / "ij1"
        if not base.exists():
            import pyfiji.ij1 as _ij1

            base = pathlib.Path(_ij1.__file__).resolve().parent
        candidate = base / rel
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8", errors="replace")
        return None

    @staticmethod
    def copyFile(path1: str | os.PathLike[str], path2: str | os.PathLike[str]) -> str:
        """Copy ``path1`` to ``path2`` preserving mtime; returns ``""`` on success else error msg."""
        p1 = pathlib.Path(path1)
        p2 = pathlib.Path(path2)
        try:
            if not p1.exists():
                return "Source file does not exist"
            shutil.copy2(p1, p2)
            return ""
        except Exception as exc:
            return str(exc)

    @staticmethod
    def getNumberFromList(
        list_str: str | None, key: str, defaultValue: float = math.nan
    ) -> float:
        """Retrieve a number after ``key`` in a delimited ``key=value`` string."""
        if list_str is None:
            return float(defaultValue)
        idx = list_str.find(key)
        if idx < 0:
            return float(defaultValue)
        start = idx + len(key)
        end = start
        while end < len(list_str) and not _is_delim(list_str[end]):
            end += 1
        val = Tools.parseDouble(list_str[start:end])
        return float(defaultValue) if math.isnan(val) else val

    @staticmethod
    def getStringFromList(
        list_str: str | None, key: str, defaultValue: str | None = None
    ) -> str | None:
        """Retrieve a possibly quoted/escaped string after ``key`` in a ``key=value`` string."""
        if list_str is None:
            return defaultValue
        idx = list_str.find(key)
        if idx < 0:
            return defaultValue
        start = idx + len(key)
        if start == len(list_str):
            return ""
        quote = list_str[start]
        has_quotes = quote in ("'", '"')
        if has_quotes:
            start += 1
        return Tools.decodeEscaped(list_str[start:], quote if has_quotes else -2)

    @staticmethod
    def decodeEscaped(s: str, delim: str | int = -1) -> str:
        """Decode backslash escapes and ``\\uXXXX`` unicode sequences up to ``delim``."""
        out: list[str] = []
        i = 0
        n = len(s)
        while i < n:
            ch = s[i]
            if (delim == -2 and _is_delim(ch)) or (isinstance(delim, str) and ch == delim):
                break
            if ch == "\\" and i + 1 < n:
                i += 1
                nxt = s[i]
                if nxt == "u" and i + 4 < n:
                    try:
                        code = int(s[i + 1 : i + 5], 16)
                        out.append(chr(code))
                        i += 5
                        continue
                    except ValueError:
                        pass
                out.append(_with_backslash(nxt))
            else:
                out.append(ch)
            i += 1
        return "".join(out)

    @staticmethod
    def getHash(method: str, fromFile: bool, pathOrString: str | os.PathLike[str]) -> str:
        """Return lowercase MD5 or SHA-256 hex digest of a file or string, or ``"0"``."""
        m = str(method).upper()
        if "MD5" in m:
            algo = "md5"
        elif "SHA-256" in m or "SHA256" in m:
            algo = "sha256"
        else:
            return "0"
        try:
            h = hashlib.new(algo)
            if fromFile:
                h.update(pathlib.Path(pathOrString).read_bytes())
            else:
                h.update(str(pathOrString).encode("utf-8"))
            return h.hexdigest()
        except Exception:
            return "0"


__all__ = ["Tools"]
