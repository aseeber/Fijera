"""TRANSCRIPTION — ij/macro/Variable.java, the macro language's one value type.

147 lines, and the whole of the language's type system is `getType:114-120`: **array if
`array` is set, string if `str` is set, number otherwise**, tested in that order. There is
no declaration and no coercion on assignment — `setValue`, `setString` and `setArray` each
clear the other two fields (`:73-98`), so a variable changes type by being written to.

**`getValue` on a string parses it** (`:57-62`), returning NaN when it will not parse.
That is the one implicit conversion in the language and it is one-directional: a number
read as a string goes through `Interpreter.toString`, which is a different rule and lives
there.

`arraySize` is a *logical* length that can be shorter than the backing array (`:100-112`),
which exists because `doArrayElementAssignment:949-966` over-allocates when it grows one.

WHAT IS NOT HERE

NOT TRANSCRIBED
---------------
* **The `byte[]`, `int[]` and `double[]` constructors** (`:39-55`) — three loops that wrap a
  Java primitive array as `Variable[]`. Their callers are `Functions.getHistogram`,
  `getLut`, `getProfile` and the rest of the array built-ins, none of which this port
  builds; a port with numpy would not spell them this way in any case.
* **`clone()`** (`:142-145`) — `Functions.copyArray` and `Array.concat` are its callers.

[#578](https://github.com/aseeber/PyFiji/issues/578).
"""
from __future__ import annotations

import math

#: `:4` — the three answers `get_type` gives.
VALUE = 0
ARRAY = 1
STRING = 2


class Variable:
    """`:3-147`. One slot on `Interpreter`'s stack, or one element of an array."""

    __slots__ = ("_array", "_arraySize", "_str", "_value", "symTabIndex")

    def __init__(self, sym_tab_index: int = 0, value: float = 0.0,
                 string: str | None = None, array: list | None = None):
        """ij1's five constructors collapse to one, because four of them are the fifth with
        defaults: `:11` empty, `:14` value, `:18` string, `:22` array, `:26`/`:32` the
        two the interpreter uses."""
        self.symTabIndex = sym_tab_index
        self._value = value
        self._str = string
        self._array = array
        self._arraySize = 0

    def get_value(self) -> float:
        """`:57-62` — **a string is parsed, not refused.**

        `convertToDouble:64-71` is `Double.valueOf(str)` with the `NumberFormatException`
        answered as NaN. Python's `float()` accepts strings Java's does not (`"1_0"`) and
        refuses ones Java takes (`"1d"`, `"0x1p3"`), so the parse is spelled out rather than
        delegated — see `_java_parse_double`.
        """
        if self._str is not None:
            return _java_parse_double(self._str)
        return self._value

    def set_value(self, value: float) -> None:
        """`:73-77` — and it clears `str` and `array`, which is the whole type system."""
        self._value = value
        self._str = None
        self._array = None

    def get_string(self) -> str | None:
        """`:79-81`."""
        return self._str

    def set_string(self, string: str | None) -> None:
        """`:83-87`."""
        self._str = string
        self._value = 0.0
        self._array = None

    def get_array(self) -> list | None:
        """`:89-91`."""
        return self._array

    def set_array(self, array: list | None) -> None:
        """`:93-98` — and it resets `arraySize` as well as the other two fields."""
        self._array = array
        self._value = 0.0
        self._str = None
        self._arraySize = 0

    def set_array_size(self, size: int) -> None:
        """`:100-106` — clamped to the backing array, and zero when there is none."""
        if self._array is None:
            size = 0
        elif size > len(self._array):
            size = len(self._array)
        self._arraySize = size

    def get_array_size(self) -> int:
        """`:108-112` — the backing length unless a shorter logical one was set."""
        size = len(self._array) if self._array is not None else 0
        if self._arraySize > 0:
            size = self._arraySize
        return size

    def get_type(self) -> int:
        """`:114-121` — array, then string, then number."""
        if self._array is not None:
            return ARRAY
        if self._str is not None:
            return STRING
        return VALUE

    def __repr__(self) -> str:
        """`:123-140` — what `dumpStack` prints. Four decimals for a non-integral value."""
        from pyfiji.ij1.ij import d2s

        if self._array is not None:
            return f"array[{len(self._array)}]"
        if self._str is not None:
            s = self._str
            if len(s) > 80:
                s = s[:80] + "..."
            return '"' + s.replace("\n", " | ") + '"'
        if math.isfinite(self._value) and self._value == int(self._value):
            return str(int(self._value))
        return d2s(self._value, 4)


def _java_parse_double(text: str) -> float:
    """`Double.valueOf(String)`'s grammar, answered as NaN where Java throws.

    `Variable.convertToDouble:64-71` is the only caller and it swallows the exception, so
    the whole observable is *which strings parse*. Java and Python disagree in both
    directions and the macro language reaches it on every `getValue` of a string variable:

      * Python accepts `"1_0"`; Java does not, and that is the one this function rules on,
        because a macro string holding a label like `"1_0"` would otherwise read as 10 here
        and as NaN in ij1.
      * Java additionally accepts a trailing `d`, `D`, `f` or `F` type suffix and a
        hexadecimal `0x1p3` float. Python refuses all of those, so this function answers
        NaN where ij1 answers a number. Named rather than built: a `"1.5f"` reaching here
        is a string nothing in `Process ▸ Math ▸ Macro...` produces, and guessing at the
        grammar is what `docs/agents/measuring.md` section 2 warns against.
      * `"nan"` and `"infinity"` are case-insensitive in Python and case-**sensitive** in
        Java, which takes only `NaN`, `Infinity` and `-Infinity`. The lowercase spellings
        therefore parse here and are NaN in ij1 — same direction as the suffix arm, same
        reason for leaving it named.
    """
    if "_" in text:
        return float("nan")
    try:
        return float(text)
    except ValueError:
        return float("nan")
