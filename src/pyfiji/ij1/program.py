"""TRANSCRIPTION — ij/macro/Program.java, a tokenized macro and its symbol table.

286 lines. Two arrays and a growth rule: `code[]` holds one packed `int` per token and
`lineNumbers[]` holds the line each came from, both starting at 650 entries and doubling
(`:100-113`). **The arrays are kept at their Java length here rather than appended to**,
because `Interpreter.nextToken:249` reads `code[pc+1]` and `nextNextToken:253` reads
`code[pc+2]` with no bound of any kind: past the last token those read the **zero fill**,
and a Python list that stopped at the last token would raise instead. The `EOF` token is
what makes that safe in practice and the zeros are what make it safe at the edge.

THE SYSTEM TABLE IS A STATIC AND THAT IS OBSERVABLE
====================================================
`:15`'s `static Symbol[] systemTable` is built once per JVM by the first `Program` and
copied into every later one (`:27-43`). So the 226 built-in symbols occupy slots 0..225 of
every program's table and a user's first word lands at 226 — `docs/wayfinder/macro-reference.tsv`'s
`sysLoc` cell, 225 on all 29 cases, is that number measured rather than counted.

**It is a cache that can grow.** `Interpreter.reuseSymbolTable:134-142` *replaces*
`systemTable` with the current program's whole table, so after an `eval()` the next
program's built-ins start at a higher index. Here `SYSTEM_TABLE` is rebuilt from
`macro_constants.SYSTEM_TABLES` on first use and `reuseSymbolTable` is not built, which
makes the addresses a function of the constants alone. That is a divergence in a direction
nothing this port reaches can see — the one caller is `eval`, which is `NOT TRANSCRIBED` in
`interpreter.py` — and it is written down because a later `eval` would have to restore it.

WHAT IS NOT HERE

NOT TRANSCRIBED
---------------
* **`saveGlobals(Interpreter)`** (`:129-136`) is built; **`getGlobals`** and the `globals`
  field with it, because `ImageMath.applyMacro`'s wrapper declares `var` and a function and
  therefore takes exactly that path.
* **`dumpSymbolTable` and `dumpProgram`** (`:138-156`) — the `dump()` built-in's output,
  which goes to ij1's Log window.
* **`getMenus`, `menus`, `queueCommands` and `extensionRegistry`** (`:21-24`, `:260-262`) —
  `MacroInstaller`'s fields, set when a macro set is installed into a menu. Nothing that
  tokenizes an expression writes them.

[#578](https://github.com/aseeber/PyFiji/issues/578). Findings in
`docs/wayfinder/macro-language.md`.
"""
from __future__ import annotations

from pyfiji.ij1 import macro_constants as mc
from pyfiji.ij1.symbol import Symbol

#: `:8-9` — the two initial capacities, which decide where the doubling happens. Kept as
#: constants because a program of exactly 650 tokens is the only thing that tells a correct
#: growth rule from a list that never grows, and `tests/test_macro_language.py` drives one.
MAX_SYMBOLS = 500
MAX_PROGRAM_SIZE = 650

#: `:15`'s static, built on first use. See the module docstring on why this is rebuilt from
#: the constants rather than cached off a program.
_SYSTEM_TABLE: list[Symbol] | None = None


def system_table() -> list[Symbol]:
    """The 226 built-in symbols, in `Program`'s own order.

    `:34-39` calls `addKeywords`, `addFunctions`, `addNumericFunctions`,
    `addStringFunctions`, `addArrayFunctions`, `addVariableFunctions` in that order and
    each walks its table front to back, so this is six concatenations and the order is the
    whole of it.
    """
    global _SYSTEM_TABLE
    if _SYSTEM_TABLE is None:
        _SYSTEM_TABLE = [Symbol(identifier, name)
                         for table in mc.SYSTEM_TABLES
                         for name, identifier in table]
    return _SYSTEM_TABLE


class Program:
    """`:6-286`."""

    def __init__(self):
        """`:26-45` — the `systemTable!=null` arm, which is every program after the first.

        ij1's first program runs the six `add*` calls and *then* snapshots them; the
        snapshot is `system_table()` here, so this constructor is always the copy arm.
        """
        self.maxSymbols = MAX_SYMBOLS
        self.maxProgramSize = MAX_PROGRAM_SIZE
        self.pc = -1
        self.table: list[Symbol] = [None] * MAX_SYMBOLS
        sys_table = system_table()
        if len(sys_table) > len(self.table):
            self._enlarge_symbol_table()
        self.stLoc = len(sys_table) - 1                               # :30
        for i in range(self.stLoc + 1):
            self.table[i] = sys_table[i]
        self.symTabLoc = 0
        self.code = [0] * MAX_PROGRAM_SIZE
        self.lineNumbers = [0] * MAX_PROGRAM_SIZE
        self.globals: list | None = None
        self.hasVars = False
        self.hasFunctions = False
        self.macroCount = 0

    def get_code(self) -> list[int]:
        """`:47-49`."""
        return self.code

    def get_symbol_table(self) -> list:
        """`:51-53`."""
        return self.table

    def add_symbol(self, sym: Symbol) -> None:
        """`:85-90`."""
        self.stLoc += 1
        if self.stLoc == len(self.table):
            self._enlarge_symbol_table()
        self.table[self.stLoc] = sym

    def _enlarge_symbol_table(self) -> None:
        """`:92-98` — double, copy, and leave the tail null."""
        self.table = self.table + [None] * self.maxSymbols
        self.maxSymbols *= 2

    def add_token(self, tok: int, line_number: int) -> None:
        """`:100-113` — and the two arrays grow together.

        The `//n__` comments in ij1 mark where `lineNumbers` was retrofitted beside `code`;
        both doublings are `maxProgramSize*2` off the *old* size, so the two stay aligned.
        """
        self.pc += 1
        if self.pc == len(self.code):
            self.code = self.code + [0] * self.maxProgramSize
            self.lineNumbers = self.lineNumbers + [0] * self.maxProgramSize
            self.maxProgramSize *= 2
        self.code[self.pc] = tok
        self.lineNumbers[self.pc] = line_number

    def lookup_word(self, string: str) -> Symbol | None:
        """`:115-127` — a **linear scan from slot 0**, and it sets `symTabLoc` on a hit.

        Linear and not a dict, and the difference is visible: the scan skips
        `STRING_CONSTANT` symbols (`:121`), so a program that has already stored the string
        `"sin"` still finds the *built-in* `sin` rather than its own constant. A dict keyed
        on `str` would have to carry the same exclusion, and the scan order is also what
        makes the **first** matching slot win when a user function has overridden a
        built-in and both spellings are in the table.
        """
        for i in range(self.stLoc + 1):
            symbol = self.table[i]
            if symbol.type != mc.STRING_CONSTANT and string == symbol.str:
                self.symTabLoc = i
                return symbol
        return None

    def save_globals(self, interp) -> None:
        """`:129-136` — everything on the stack becomes the program's globals."""
        if interp.topOfStack == -1:
            return
        n = interp.topOfStack + 1
        self.globals = [interp.stack[i] for i in range(n)]

    def has_vars(self) -> bool:
        """`:162-164`."""
        return self.hasVars

    def macro_count(self) -> int:
        """`:166-168`."""
        return self.macroCount

    def get_size(self) -> int:
        """`:278-280` — **`pc`, so the token count is one more than this.**

        A name that reads like a length and is an index. `Interpreter.undefined:2030` is
        `pgm.getSize()==1`, which is a *two*-token program — one word and the EOF.
        """
        return self.pc

    def decode_token(self, token: int, address: int | None = None) -> str:
        """`:170-258` — a token as text, for an error line or a dump.

        One method where Java has two overloads: `decodeToken(int)` splits the packed int
        and calls `decodeToken(int,int)`. `address is None` is the one-argument form.
        """
        if address is None:
            return self.decode_token(token & mc.TOK_MASK, token >> mc.TOK_SHIFT)
        if token in (mc.WORD, mc.PREDEFINED_FUNCTION, mc.NUMERIC_FUNCTION,
                     mc.STRING_FUNCTION, mc.ARRAY_FUNCTION, mc.VARIABLE_FUNCTION,
                     mc.USER_FUNCTION):
            return self.table[address].str
        if token == mc.STRING_CONSTANT:
            return '"' + self.table[address].str + '"'
        if token == mc.NUMBER:
            from pyfiji.ij1.ij import d2s
            from pyfiji.ij1.java_math import cast_int, double_string

            v = self.table[address].value
            if cast_int(v) == v:
                return d2s(v, 0)
            return double_string(v)
        if token == mc.EOF:
            return "EOF"
        if token < 32:
            return _OPERATOR_TEXT.get(token, "")
        if token >= 200:
            # **Keywords land here and so does every `PREDEFINED_FUNCTION` id**, because
            # `:248` is a bare `token>=200` with no upper bound. It is reached only for a
            # token the earlier arms did not claim, which in practice is a keyword.
            return self.table[address].str
        return chr(token)

    def has_word(self, word: str) -> bool:
        """`:265-276` — **and it reads the whole 650-entry array, zero fill included.**

        `ImageMath.applyMacro:237-240` is the only caller that matters here, asking four
        times whether the user's expression mentions `x`, `a`, `d` or `getPixel`. The loop
        runs to `code.length` and not to `pc`, with two guards doing the stopping: a packed
        int at or below 127 is skipped (`:269`), which is every single-character token
        *and* every zero in the fill, and `EOF` returns false. So the zero fill is walked
        and discarded rather than read as a symbol — the behaviour a Python list truncated
        at `pc` would have reproduced by accident and a list of the *wrong* length would
        not.
        """
        for token in self.code:
            if token <= 127:
                continue
            if token == mc.EOF:
                return False
            address = token >> mc.TOK_SHIFT
            s = self.table[address].str
            if s is not None and s == word:
                return True
        return False

    def __repr__(self) -> str:
        """`:282-284`."""
        return f"pgm[code={len(self.code)} tab={len(self.table)}]"


#: `:200-247`'s inner switch, as a table. Every one of these is a token below 32, which is
#: the band `MacroConstants:10-12` reserves for the folded multi-character operators.
_OPERATOR_TEXT = {
    mc.PLUS_PLUS: "++", mc.MINUS_MINUS: "--", mc.PLUS_EQUAL: "+=", mc.MINUS_EQUAL: "-=",
    mc.MUL_EQUAL: "*=", mc.DIV_EQUAL: "/=", mc.LOGICAL_AND: "&&", mc.LOGICAL_OR: "||",
    mc.EQ: "==", mc.NEQ: "!=", mc.GT: ">", mc.GTE: ">=", mc.LT: "<", mc.LTE: "<=",
}
