"""TRANSCRIPTION — ij/macro/MacroException.java and ij/macro/ReturnException.java.

Two eleven-line runtime exceptions, together because they are one idea: the macro
language's three non-local jumps are Java exceptions thrown through the recursive-descent
parser rather than return values threaded back through it.

**Which handler catches which is not symmetric, and that is a behaviour.**
`Interpreter.doFor:637-643`, `doWhile:674-681` and the loops' siblings catch
`MacroException` and then test `e.getType()==BREAK` — so a `CONTINUE` is caught and
**silently dropped**, which is how `continue` works at all: the statement unwinds to the
loop, the handler declines it, and control falls through to the increment. A port that
gave `continue` its own handler would skip the increment and hang. The reference's
`for_continue` row is `v=0; for (i=0;i<5;i++) { if (i==2) continue; v+=i; }` and ij1
answers 8, which is `0+1+3+4` — five iterations, one body skipped.

`ReturnException` is cached on the interpreter (`Interpreter.java:527`, *"cache exception
object for better performance"*) and re-filled on every `return`, so the same instance is
thrown over and over. Transcribed, because a recursive user function that read a *previous*
return's fields would be a real difference and the caching is why it cannot.

[#578](https://github.com/aseeber/PyFiji/issues/578).
"""
from __future__ import annotations


class MacroException(RuntimeError):
    """`MacroException.java:4-14` — thrown by `break` and `continue`.

    The type is `MacroConstants.BREAK` or `CONTINUE`. `RuntimeError` and not
    `NotTranscribed`: this is ij1's own control flow and nothing is missing.
    """

    def __init__(self, type_: int):
        super().__init__(type_)
        self._type = type_

    def get_type(self) -> int:
        """`:11-13`."""
        return self._type


class ReturnException(RuntimeError):
    """`ReturnException.java:5-13` — a `return` inside a user function.

    Four mutable fields and no constructor arguments, because `Interpreter.doReturn:575-582`
    fills them on the cached instance immediately before throwing.
    """

    def __init__(self):
        super().__init__()
        self.value = 0.0
        self.str: str | None = None
        self.array: list | None = None
        self.arraySize = 0
