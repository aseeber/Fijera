"""TRANSCRIPTION — ij/macro/Symbol.java, an entry in the macro symbol table.

37 lines and whole. Three mutable fields and one classifier, and the classifier is the only
thing in it with an opinion: `getFunctionType:18-30` reads a built-in's **id band** and
answers which of the five function token types it is, so `sin` (1010) is a
`NUMERIC_FUNCTION` and `substring` (2005) a `STRING_FUNCTION` without either name appearing
anywhere but `MacroConstants`.

**`Symbol(int,String)` masks its token to 16 bits** (`:10`), which `Tokenizer.addToken:174`
relies on: it hands in the raw `token` for a word it has never seen, and `WORD` is 129, so
the mask is a no-op there and a guard everywhere else.

[#578](https://github.com/aseeber/PyFiji/issues/578).
"""
from __future__ import annotations

from pyfiji.ij1 import macro_constants as mc


class Symbol:
    """`:4-37`.

    Java has two constructors — `(int token, String str)` and `(double value)` — which
    cannot be told apart by arity in Python, so they are one signature here with `value`
    keyword-only. `Symbol(value=…)` is the number arm: `type` stays 0 and `str` stays None,
    which is exactly what `Tokenizer.addToken:183`'s `new Symbol(tokenValue)` leaves.
    """

    __slots__ = ("type", "value", "str")

    def __init__(self, token: int = 0, string: str | None = None, *, value: float = 0.0):
        self.type = token & 0xFFFF                                    # :10
        self.value = value
        self.str = string

    def get_function_type(self) -> int:
        """`:18-31` — the id band, and 0 for anything that is not a built-in.

        Keywords (200-214) and `WORD` (129) fall through to 0, which is what
        `Tokenizer.addToken:163` tests to decide whether a symbol's own `type` is the token
        or whether the band is.
        """
        t = self.type
        if 300 <= t < 1000:
            return mc.PREDEFINED_FUNCTION
        if 1000 <= t < 2000:
            return mc.NUMERIC_FUNCTION
        if 2000 <= t < 3000:
            return mc.STRING_FUNCTION
        if 3000 <= t < 4000:
            return mc.ARRAY_FUNCTION
        if 4000 <= t < 5000:
            return mc.VARIABLE_FUNCTION
        return 0

    def __repr__(self) -> str:
        """`:33-35` — `type+" "+value+" "+str`, which the `tok` group's `s` cells carry.

        Two Java spellings Python would get wrong on its own: the value is
        `Double.toString`, so `50.0` and not `50`, and a null `str` concatenates as the
        four characters `null` and not as `None`.
        """
        from pyfiji.ij1.java_math import double_string

        text = "null" if self.str is None else self.str
        return f"{self.type} {double_string(self.value)} {text}"
