"""TRANSCRIPTION — ij/macro/Tokenizer.java, macro source to a packed token stream.

293 lines over a `java.io.StreamTokenizer` (`java_stream_tokenizer.py`) whose whole dialect
is the six calls at `:20-26`. This class adds four things to it, and only the fourth is
large:

  1. **Relabelling** — `getToken:38-154` turns a `ttype` into one of `MacroConstants`'
     token numbers, and folds the fourteen two-character operators by reading one more
     character and pushing it back when it does not match.
  2. **Two look-aheads on a number** — `getHexConstant:192-215` and
     `tryScientificNotation:217-243`, which are how `0xff` and `1e3` exist in a language
     whose lexer parses neither.
  3. **Packing** — `addToken:156-190` puts a symbol-table address in the high 24 bits.
  4. **`addUserFunctions:246-278`**, a second pass that rewrites `code[]` in place.

EVERY ZERO IN A MACRO GOES THROUGH THE HEX LOOK-AHEAD
======================================================
`:56-57` is `if (tokenValue==0.0) tokenValue = getHexConstant();` — not *if the text was
`0x`*, but **if the value is zero**. So `v=0;` reads one more token (the `;`), finds it is
not a word, pushes it back and answers 0.0. `0.0`, `0.00` and a literal `0` all take the
same detour, and the only way a port gets this wrong without noticing is by special-casing
the text: the `zero` case of `docs/wayfinder/macro-reference.tsv`'s `tok` group is
`v=0;w=0.0;h=0+1` for exactly that.

**And the hex arm is the only place in the language where a parse failure is silent.**
`Long.parseLong(s,16)` on `0xZZ` throws, `:210-212` catches it, pushes the word back and
answers 0.0 — so `v=0xZZ` is `v=0` followed by the identifier **`xZZ`**, with no error.
The `x` goes back with the rest of the word, because the push-back returns the whole token
`StreamTokenizer` read and not the part `:206`'s `substring(1)` was interested in.

THE SCIENTIFIC-NOTATION LOOK-AHEAD HAS TWO SHAPES AND THEY MEET DIFFERENTLY
===========================================================================
After a non-zero number, `:217-243` reads the next token. If it is a word starting with `e`
or `E` the exponent is *inside the word* — `1e3` lexes as the number 1.0 then the word
`e3`, because `StreamTokenizer`'s word loop takes digits after a letter. If the word is
exactly `e`, the sign arrived as a separate ordinary token (`-` and `+` are both ordinary
here) and three more reads follow. A sign that is neither `-` nor `+`, or a non-number
after it, throws out of the whole look-ahead and `:241`'s empty catch swallows it — leaving
the stream **mid-look-ahead**, which is ij1's behaviour and not an oversight this port
tidied.

**`:235-236` strips a trailing `.0` from the exponent text** before parsing, because
`st.nval` for the exponent digits is a double and `""+2.0` is `"2.0"`. Without the strip,
`1.5e+2` would be `Double.parseDouble("1.5e2.0")` and throw.

WHAT IS NOT HERE

NOT TRANSCRIBED
---------------
* **`pgm.menus`, `queueCommands` and the `macro`/`var` counting a macro *set* needs** are
  `Program`'s, and the one this class touches — `macroCount` — is built.

[#578](https://github.com/aseeber/PyFiji/issues/578). Graded by the `tok` group of
`docs/wayfinder/macro-reference.tsv`, 29 sources and every packed int in each.
"""
from __future__ import annotations

from pyfiji.ij1 import java_math
from pyfiji.ij1 import java_stream_tokenizer as jst
from pyfiji.ij1 import macro_constants as mc
from pyfiji.ij1.program import Program
from pyfiji.ij1.symbol import Symbol

#: `:66-147`'s switch, as `(first character) -> {(second character): folded token}`. The
#: `>` and `<` rows are the two that have a **fallback**: an unmatched second character
#: still changes the token, to `GT` or `LT`. Everything else leaves `token` as the raw
#: character code, which is why `+` alone is 43 and `+=` is 9.
_TWO_CHAR = {
    '+': {'+': mc.PLUS_PLUS, '=': mc.PLUS_EQUAL},
    '-': {'-': mc.MINUS_MINUS, '=': mc.MINUS_EQUAL},
    '*': {'=': mc.MUL_EQUAL},
    '/': {'=': mc.DIV_EQUAL},
    '=': {'=': mc.EQ},
    '!': {'=': mc.NEQ},
    '>': {'=': mc.GTE, '>': mc.SHIFT_RIGHT},
    '<': {'=': mc.LTE, '<': mc.SHIFT_LEFT},
    '&': {'&': mc.LOGICAL_AND},
    '|': {'|': mc.LOGICAL_OR},
}

#: The two first characters whose unmatched arm still folds. `:118-121` and `:129-132`.
_FALLBACK = {'>': mc.GT, '<': mc.LT}


class Tokenizer:
    """`:6-293`."""

    def __init__(self):
        self.st: jst.StreamTokenizer | None = None
        self.token = 0
        self.tokenString: str | None = None
        self.tokenValue = 0.0
        self.pgm: Program | None = None
        self.lineNumber = 0

    def tokenize(self, program: str) -> Program:
        """`:16-36`.

        The `addSpacesToEmptyLines` guard is `contains("/*") && contains("*/")` — both, and
        anywhere in the source, so a program with a block comment has its empty lines
        changed and one without does not. The reference carries both: `emptylines` and
        `nolines` are the same shape of source with and without the comment.
        """
        if "/*" in program and "*/" in program:
            program = self._add_spaces_to_empty_lines(program)
        self.st = jst.StreamTokenizer(program)
        self.st.ordinary_char(ord('-'))                                   # :20
        self.st.ordinary_char(ord('/'))                                   # :21
        self.st.ordinary_char(ord('.'))                                   # :22
        self.st.word_chars(ord('_'), ord('_'))                            # :23
        self.st.whitespace_chars(128, 255)                                # :24
        self.st.slash_star_comments(True)                                 # :25
        self.st.slash_slash_comments(True)                                # :26
        self.pgm = Program()
        while True:
            self._get_token()
            self._add_token()
            if self.token == mc.EOF:
                break
        if self.pgm.hasFunctions:
            self._add_user_functions()
        return self.pgm

    def _get_token(self) -> None:
        """`:38-154` — one `StreamTokenizer` token, relabelled.

        **The whole method is inside one `try` whose `catch` is a bare `return`** (`:151`),
        so an exception anywhere leaves `token` and `tokenString` at whatever the last
        successful read set them to and the caller cannot tell. Reproduced rather than
        tightened: `tryScientificNotation` throws deliberately and is the one thing that
        can reach it, and a port that raised there would stop where ij1 continues.
        """
        try:
            self.token = self.st.next_token()
            self.lineNumber = self.st.lineno()
            ret = None
            ttype = self.st.ttype
            if ttype == jst.TT_EOF:                                       # :45-48
                ret = "EOF"
                self.token = mc.EOF
            elif ttype == jst.TT_WORD:                                    # :49-52
                ret = self.st.sval
                self.token = mc.WORD
            elif ttype == jst.TT_NUMBER:                                  # :53-61
                ret = java_math.double_string(self.st.nval)
                self.tokenValue = self.st.nval
                if self.tokenValue == 0.0:
                    self.tokenValue = self._get_hex_constant()
                elif self._try_scientific_notation():
                    # **`ret += st.sval` where `sval` can be null**, and Java appends the
                    # four characters `null` rather than throwing. It is null for exactly
                    # one of the two exponent shapes — `1.5e-3`, where the last read was
                    # the exponent's *digits* and `nextToken`'s number arm clears `sval`
                    # at `:531` — so a Python `+=` raises there, the bare `except` below
                    # swallows it, and the token escapes as the raw `TT_NUMBER` of -2.
                    # `v=1.5e-3` then tokenizes to a token 4094 that decodes to nothing.
                    # `tokenString` is never read for a NUMBER, so the four characters do
                    # not matter and the *absence of a throw* does.
                    ret += "null" if self.st.sval is None else self.st.sval
                self.token = mc.NUMBER
            elif ttype in (ord('"'), ord("'")):                           # :62-65
                ret = self.st.sval
                self.token = mc.STRING_CONSTANT
            else:
                ch = chr(ttype) if 0 <= ttype < 0x110000 else None
                folded = _TWO_CHAR.get(ch)
                if folded is not None:                                    # :66-147
                    next_token = self.st.next_token()
                    key = chr(next_token) if 0 <= next_token < 0x110000 else None
                    if key in folded:
                        self.token = folded[key]
                    else:
                        self.st.push_back()
                        if ch in _FALLBACK:
                            self.token = _FALLBACK[ch]
                # `:148` — `default:` with no body. Every other character keeps the token
                # `st.nextToken()` returned, which for an ordinary character **is** its code
                # point, and `ret` stays null.
            self.tokenString = ret                                        # :150
        except Exception:                                                 # :151-153
            return

    def _add_token(self) -> None:
        """`:156-190` — pack the token with a symbol-table address and append it.

        Three of the four arms add a symbol and use `stLoc`; the `WORD` arm is the one that
        may *find* one, and then uses `symTabLoc`, which `Program.lookup_word` set as a side
        effect of the search. Two different index fields, one line apart (`:172`, `:175`),
        and swapping them would make every repeated identifier point at the last symbol
        added instead of its own.
        """
        tok = self.token
        if self.token == mc.WORD:                                         # :159-177
            symbol = self.pgm.lookup_word(self.tokenString)
            if symbol is not None:
                function_type = symbol.get_function_type()
                if function_type == 0:
                    tok = symbol.type
                    if tok == mc.FUNCTION:
                        self.pgm.hasFunctions = True
                    elif tok == mc.VAR:
                        self.pgm.hasVars = True
                    elif tok == mc.MACRO:
                        self.pgm.macroCount += 1
                else:
                    tok = function_type
                tok += self.pgm.symTabLoc << mc.TOK_SHIFT
            else:
                self.pgm.add_symbol(Symbol(self.token, self.tokenString))
                tok += self.pgm.stLoc << mc.TOK_SHIFT
        elif self.token == mc.STRING_CONSTANT:                            # :178-181
            self.pgm.add_symbol(Symbol(self.token, self.tokenString))
            tok += self.pgm.stLoc << mc.TOK_SHIFT
        elif self.token == mc.NUMBER:                                     # :182-185
            self.pgm.add_symbol(Symbol(value=self.tokenValue))
            tok += self.pgm.stLoc << mc.TOK_SHIFT
        self.pgm.add_token(tok, self.lineNumber)                          # :189

    def _get_hex_constant(self) -> float:
        """`:192-215` — the look-ahead every literal zero takes. See the module docstring.

        `Long.parseLong(s, 16)` and not `Integer`: `0xdeadbeef` is 3735928559, past a
        signed 32-bit int, and the reference's `hex` case drives it.
        """
        try:
            self.token = self.st.next_token()
        except Exception:
            return 0.0
        if self.st.ttype != jst.TT_WORD:
            self.st.push_back()
            return 0.0
        if not self.st.sval.startswith("x"):
            self.st.push_back()
            return 0.0
        s = self.st.sval[1:]
        try:
            n = float(_parse_long_16(s))
        except ValueError:
            self.st.push_back()
            n = 0.0
        return n

    def _try_scientific_notation(self) -> bool:
        """`:217-243`. The two shapes are in the module docstring; this is their code.

        `sval` is captured **before** the `ttype` test (`:221`), so the `sval2.startsWith`
        below reads the word from this read and not from a previous one — and when the next
        token is not a word at all, `sval` is None and Java's `startsWith` would throw into
        the empty catch. Python's `None.startswith` would raise the same way into the same
        `except`, so the short-circuit on `ttype` is what keeps either from happening.
        """
        sval = java_math.double_string(self.tokenValue)
        try:
            next_token = self.st.next_token()
            sval2 = self.st.sval
            if self.st.ttype == jst.TT_WORD and (sval2.startswith("e")
                                                 or sval2.startswith("E")):
                if sval2.lower() == "e":                                  # :224
                    next_token = self.st.next_token()
                    if next_token == ord('-'):
                        sval2 += "-"
                    elif next_token != ord('+'):
                        raise _LookAheadFailed()
                    if self.st.next_token() != jst.TT_NUMBER:
                        raise _LookAheadFailed()
                    sval2 += java_math.double_string(self.st.nval)
                if sval2.endswith(".0"):                                  # :235-236
                    sval2 = sval2[:-2]
                self.tokenValue = float(sval + sval2)
                return True
            self.st.push_back()
        except Exception:                                                 # :241
            pass
        return False

    def _add_user_functions(self) -> None:
        """`:246-278` — the second pass, which rewrites `code[]` in place.

        For every `FUNCTION` token, the name that follows it is retyped `USER_FUNCTION` and
        given the function's address as its `value`, and then **the whole program is walked
        again** to retype every call site. So the pass is quadratic in the number of
        functions and that is ij1's own shape.

        **The arm at `:255-258` is the one a reader skips.** When the declared name is
        already a built-in — `function sin(a) {...}` — the token after `FUNCTION` is a
        `NUMERIC_FUNCTION` rather than a `WORD`, and ij1 does *not* retype that symbol: it
        **adds a new one** with the same text and repoints the declaration at it. The
        built-in's slot is left alone, so a program that overrides `sin` still has the
        original `sin` in its table at its original address, and the two are told apart
        only by which slot a call site points at. The reference's `override` case is
        `function sin(a) {return a;} v=sin(2);` for this.

        `:266`'s `(code[j-1]&0xfff)!=FUNCTION` is what stops the declaration itself being
        rewritten as a call, and `:270-271`'s `EOF` break is what stops the inner walk
        reading the zero fill.
        """
        code = self.pgm.get_code()
        for i in range(len(code)):
            self.token = code[i] & mc.TOK_MASK
            if self.token == mc.FUNCTION:
                next_token = code[i + 1] & mc.TOK_MASK
                if (next_token == mc.WORD
                        or mc.PREDEFINED_FUNCTION <= next_token <= mc.ARRAY_FUNCTION):
                    address = address2 = code[i + 1] >> mc.TOK_SHIFT
                    if next_token != mc.WORD:                             # :255-258
                        self.pgm.add_symbol(
                            Symbol(mc.WORD, self.pgm.get_symbol_table()[address].str))
                        address2 = self.pgm.stLoc
                        code[i + 1] = mc.WORD + (address2 << mc.TOK_SHIFT)
                    sym = self.pgm.get_symbol_table()[address2]
                    sym.type = mc.USER_FUNCTION
                    sym.value = i + 1                                     # :262
                    for j in range(len(code)):
                        self.token = code[j] & mc.TOK_MASK
                        if ((self.token == mc.WORD
                             or mc.PREDEFINED_FUNCTION <= self.token <= mc.ARRAY_FUNCTION)
                                and (code[j] >> mc.TOK_SHIFT) == address
                                and (j == 0 or (code[j - 1] & 0xFFF) != mc.FUNCTION)):
                            code[j] = mc.USER_FUNCTION + (address2 << mc.TOK_SHIFT)
                        elif self.token == mc.EOF:
                            break
            elif self.token == mc.EOF:
                break

    @staticmethod
    def _add_spaces_to_empty_lines(pgm: str) -> str:
        """`:280-291` — a space into every empty line, so the line **numbers** survive.

        The loop runs to `len-1` and appends the last character separately, which means a
        one-character program is appended twice over in Java — `jj<len-1` is false, so the
        loop body never runs and `:289` adds the only character once. The transcription
        keeps the shape because the off-by-one *is* the method: a trailing `\\n\\n` has no
        space inserted, because the test looks one character ahead and the last character
        is never looked at.
        """
        out = []
        length = len(pgm)
        for jj in range(length - 1):
            c = pgm[jj]
            out.append(c)
            if c == '\n' and pgm[jj + 1] == '\n':
                out.append(" ")
        out.append(pgm[length - 1])
        return "".join(out)


class _LookAheadFailed(Exception):
    """ij1's `throw new Exception()` inside `tryScientificNotation`, which `:241` catches.

    A named class rather than a bare `Exception` so that the `except` in that method is
    readable, and deliberately **not** caught anywhere else: `:241`'s catch is `Exception`,
    so it swallows this one and any other, which is the behaviour transcribed.
    """


def _parse_long_16(s: str) -> int:
    """`Long.parseLong(s, 16)`, which is narrower than Python's `int(s, 16)`.

    Python accepts a `0x` prefix, underscores and surrounding whitespace; Java accepts an
    optional sign and hex digits and nothing else. An empty string throws in both — which
    is the arm `v=0x` reaches, since `sval[1:]` of the word `x` is `""`.
    """
    if not s:
        raise ValueError("empty")
    body = s[1:] if s[0] in "+-" else s
    if not body or any(c not in "0123456789abcdefABCDEF" for c in body):
        raise ValueError(s)
    return int(s, 16)
