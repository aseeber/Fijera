"""TRANSCRIPTION — java/io/StreamTokenizer.java (OpenJDK 8u322), the lexer under ij1's macros.

Not an ij1 class. `ij.macro.Tokenizer` owns no character loop at all: `Tokenizer.java:19-26`
builds one of these over a `StringReader`, changes six things about its syntax table, and
then does nothing but relabel what `nextToken` hands back. So the macro language's lexical
grammar **is** this file, and the six calls are its whole dialect.

Read rather than fitted, which `docs/agents/measuring.md` section 2 asks for and this class
could easily have had the other way: six well-formed expressions would have confirmed any
number of wrong readings of the number loop. The source is `jdk8u`'s at the bundled JRE's
own build tag -- the install is Zulu 8.0.322, so `jdk8u322-b06` is the tree -- because the
JRE ships no `src.zip` and the jar gives bytecode.

**Every `:NNN` below counts from that file and is checked against it.**
`tools/line_citations.py` resolves a bare citation by `rglob`-ing the anchor's name under
`build/ij1src/ImageJ-1.54p`, so the fetch in section 2 puts a JDK source where the same
instrument that grades every ij1 citation in this tree grades these eighteen too. Without
it they read `UNKNOWN ANCHOR`, which is the tool refusing to believe a citation nobody can
open.

THE SIX CALLS, AND THE THREE THAT CHANGE WHAT A NUMBER IS
==========================================================
`Tokenizer.java:20-25`:

    st.ordinaryChar('-');  st.ordinaryChar('/');  st.ordinaryChar('.');
    st.wordChars('_', '_');  st.whitespaceChars(128, 255);
    st.slashStarComments(true);  st.slashSlashComments(true);

  * **`ordinaryChar('-')`** takes `CT_DIGIT` off the minus, so `-5` is two tokens and every
    negative literal in the language is unary minus applied in `Interpreter.getFactor:1727`.
  * **`ordinaryChar('.')`** takes it off the dot, so a *leading* dot no longer starts a
    number -- but `.5` is the only thing that changes, because the number loop at `:594`
    tests `c == '.'` **literally** and not through the syntax table. `1.5` still parses as
    one number. A transcription that moved the dot test into the table would break every
    decimal literal in the language, and nothing in a well-formed macro would say so.
  * **`whitespaceChars(128, 255)`** *clears* `CT_ALPHA` on 160..255, which the constructor
    had set at `:191`. So a non-breaking space is whitespace and an accented letter cannot
    be part of an identifier -- but a character at or above 256 still is, because `:555` is
    `c < 256 ? ct[c] : CT_ALPHA` and the table is only 256 long.
  * `ordinaryChar('/')` is undone immediately: `:706` tests `c=='/'` ahead of the syntax
    table whenever either comment flag is set, and both are.

WHAT IS NOT HERE
================

NOT TRANSCRIBED
---------------
* **`eolIsSignificant`, `lowerCaseMode`, `commentChar`, `quoteChar`, `parseNumbers`,
  `resetSyntax` and `ordinaryChars`** -- the seven public mutators `ij.macro.Tokenizer`
  never calls. `quoteChar` and `parseNumbers` run from the constructor and their *effect* is
  here as the initial table; what is absent is the ability to call them again. A caller that
  wants a different dialect of this lexer is not a caller this port has.
* **The `InputStream` constructor and `pushBack`'s `TT_NOTHING` no-op** -- `:231` is
  deprecated and takes bytes, and `:766`'s guard only matters to a caller that pushes back
  before reading, which `Tokenizer.getToken` cannot do.

[#578](https://github.com/aseeber/PyFiji/issues/578). Graded by the `tok` group of
`docs/wayfinder/macro-reference.tsv`, which is ij1's own `code[]` for 29 sources.
"""
from __future__ import annotations

import re

#: `:133-148` — the four `ttype` sentinels. **`TT_EOL` is `'\n'`, not a negative number**,
#: which matters only because a transcription that made all four negative would let a
#: newline read as end-of-line in a tokenizer that never asked for one. `eolIsSignificantP`
#: is false for every tokenizer this port builds, so the branch is unreachable here and the
#: value is still the value.
TT_EOF = -1
TT_EOL = ord('\n')
TT_NUMBER = -2
TT_WORD = -3
#: `:154` — private in Java, and the initial value of `ttype`.
TT_NOTHING = -4

# `:96-100` — the syntax table's four bits.
CT_WHITESPACE = 1
CT_DIGIT = 2
CT_ALPHA = 4
CT_QUOTE = 8
CT_COMMENT = 16

#: `:82-83` — `peekc`'s two sentinels, which are `Integer.MAX_VALUE` and one below it. They
#: are spelled as the integers they are rather than as `None`, because `:536` and `:543`
#: test them apart and a single sentinel would merge two different states.
NEED_CHAR = 2147483647
SKIP_LF = 2147483646

_ORD_LF = 10
_ORD_CR = 13
_ORD_MINUS = 45
_ORD_DOT = 46
_ORD_SLASH = 47
_ORD_STAR = 42
_ORD_0 = 48
_ORD_3 = 51
_ORD_7 = 55
_ORD_9 = 57
_ORD_BSLASH = 92

_NUM_RE = re.compile(r"[0-9]+(?:\.[0-9]*)?")
_LINE_RE = re.compile(r"[^\r\n]*")
_NEWLINE_RE = re.compile(r"\r\n|\r|\n")
_POW10 = tuple(10.0 ** k for k in range(23))
_SYNTAX_CACHE: dict[tuple[int, ...], tuple[re.Pattern[str] | None, re.Pattern[str], dict[int, re.Pattern[str]]]] = {}


def _char_class(codes: list[int]) -> str:
    """Build a regex character class body from sorted code points in 0..255."""
    parts: list[str] = []
    i = 0
    n = len(codes)
    while i < n:
        lo = codes[i]
        hi = lo
        while i + 1 < n and codes[i + 1] == hi + 1:
            i += 1
            hi = codes[i]
        if lo == hi:
            parts.append(re.escape(chr(lo)))
        else:
            parts.append(f"{re.escape(chr(lo))}-{re.escape(chr(hi))}")
        i += 1
    return "".join(parts)


def _get_syntax_patterns(
    ct: list[int],
) -> tuple[re.Pattern[str] | None, re.Pattern[str], dict[int, re.Pattern[str]]]:
    """Return cached `(ws_re, word_re, quote_res)` compiled for syntax table `ct`."""
    key = tuple(ct)
    cached = _SYNTAX_CACHE.get(key)
    if cached is not None:
        return cached
    ws_codes = [i for i, v in enumerate(ct) if v & CT_WHITESPACE]
    if ws_codes and (ct[_ORD_LF] & CT_WHITESPACE) and (ct[_ORD_CR] & CT_WHITESPACE):
        ws_re: re.Pattern[str] | None = re.compile(f"[{_char_class(ws_codes)}]+")
    else:
        ws_re = None
    word_codes = [i for i, v in enumerate(ct) if v & (CT_ALPHA | CT_DIGIT)]
    word_body = _char_class(word_codes)
    word_re = re.compile(f"[{word_body}\\u0100-\\U0010ffff]+")
    quote_res: dict[int, re.Pattern[str]] = {}
    for i, v in enumerate(ct):
        if v & CT_QUOTE:
            quote_res[i] = re.compile(f"[^\\r\\n\\\\{re.escape(chr(i))}]*")
    res = (ws_re, word_re, quote_res)
    _SYNTAX_CACHE[key] = res
    return res


def _parse_java_number(s: str) -> float:
    """Bit-exact Java `StreamTokenizer` decimal accumulation for digit/dot string `s`."""
    dot = s.find(".")
    if dot < 0:
        if len(s) <= 15:
            return float(int(s))
        v = 0.0
        for ch in s:
            v = v * 10 + (ord(ch) - _ORD_0)
        return v
    int_part = s[:dot]
    frac_part = s[dot + 1:]
    decexp = len(frac_part)
    total_digits = len(int_part) + decexp
    if total_digits <= 15 and decexp <= 22:
        val = float(int(int_part + frac_part)) if total_digits else 0.0
        return val / _POW10[decexp] if decexp else val
    v = 0.0
    for ch in int_part:
        v = v * 10 + (ord(ch) - _ORD_0)
    for ch in frac_part:
        v = v * 10 + (ord(ch) - _ORD_0)
    if decexp != 0:
        denom = 10.0
        decexp -= 1
        while decexp > 0:
            denom *= 10
            decexp -= 1
        v = v / denom
    return v


_LIST_SETITEM = list.__dict__["__setitem__"]


class _SyntaxTable(list):
    """256-entry syntax table that invalidates cached regexes on direct mutation."""

    __slots__ = ("_cache_box",)

    def __init__(self, cache_box: list[object]) -> None:
        super().__init__([0] * 256)
        self._cache_box = cache_box

    def __setitem__(self, key, value) -> None:
        _LIST_SETITEM(self, key, value)
        self._cache_box[0] = None


class StreamTokenizer:
    """`java.io.StreamTokenizer` over a string.

    The Java class reads from a `Reader` one `int` at a time and treats a negative return
    as end of input. Here the source is the whole string and `_read` walks an index, which
    is the same observable: `ij.macro.Tokenizer` only ever wraps a `StringReader`.
    """

    def __init__(self, source: str):
        #: `:71` — Java grows this; Python's list does not need the branch at `:621`.
        self._buf: list[str] = []
        self._source = source
        self._pos = 0
        #: `:80`
        self.peekc = NEED_CHAR
        self.pushedBack = False
        #: `:88` — **one-based.** A macro's first line is 1 and `Program.lineNumbers[0]` is 1.
        self.LINENO = 1
        self.eolIsSignificantP = False
        self.slashSlashCommentsP = False
        self.slashStarCommentsP = False
        self.forceLower = False
        self.ttype = TT_NOTHING
        self.sval: str | None = None
        self.nval = 0.0
        #: `:94` — 256 entries, which is why `:555` sends everything above that to `CT_ALPHA`.
        self._syntax_box: list[object] = [None]
        self.ctype: list[int] = _SyntaxTable(self._syntax_box)
        self._syntax_ctype: list[int] = self.ctype
        # `:188-197`, the private constructor, in order. The order matters: `whitespaceChars`
        # and `commentChar` *assign* where `wordChars` and `parseNumbers` *or* in, so
        # running them out of sequence gives a different table.
        self.word_chars(ord('a'), ord('z'))
        self.word_chars(ord('A'), ord('Z'))
        self.word_chars(128 + 32, 255)
        self.whitespace_chars(0, ord(' '))
        self.comment_char(ord('/'))
        self.quote_char(ord('"'))
        self.quote_char(ord("'"))
        self.parse_numbers()

    # -- the syntax table, `:260-414` ----------------------------------------------------

    def word_chars(self, low: int, hi: int) -> None:
        """`:274-281` — *or* in `CT_ALPHA`, leaving every other attribute alone."""
        ct = self.ctype
        low = max(low, 0)
        hi = min(hi, len(ct) - 1)
        for i in range(low, hi + 1):
            _LIST_SETITEM(ct, i, ct[i] | CT_ALPHA)
        self._syntax_box[0] = None

    def whitespace_chars(self, low: int, hi: int) -> None:
        """`:295-302` — **assigns**, so it clears whatever else the range carried.

        That is why `Tokenizer.java:24`'s `whitespaceChars(128,255)` undoes the
        constructor's own `wordChars(160,255)` rather than adding to it.
        """
        ct = self.ctype
        low = max(low, 0)
        hi = min(hi, len(ct) - 1)
        for i in range(low, hi + 1):
            _LIST_SETITEM(ct, i, CT_WHITESPACE)
        self._syntax_box[0] = None

    def ordinary_char(self, ch: int) -> None:
        """`:341-344` — zero the entry, so the character becomes a one-character token."""
        ct = self.ctype
        if 0 <= ch < len(ct):
            _LIST_SETITEM(ct, ch, 0)
        self._syntax_box[0] = None

    def comment_char(self, ch: int) -> None:
        """`:355-358`."""
        ct = self.ctype
        if 0 <= ch < len(ct):
            _LIST_SETITEM(ct, ch, CT_COMMENT)
        self._syntax_box[0] = None

    def quote_char(self, ch: int) -> None:
        """`:384-387`."""
        ct = self.ctype
        if 0 <= ch < len(ct):
            _LIST_SETITEM(ct, ch, CT_QUOTE)
        self._syntax_box[0] = None

    def parse_numbers(self) -> None:
        """`:409-414` — *or* `CT_DIGIT` onto the ten digits, the dot and the minus."""
        ct = self.ctype
        for i in range(_ORD_0, _ORD_9 + 1):
            _LIST_SETITEM(ct, i, ct[i] | CT_DIGIT)
        _LIST_SETITEM(ct, _ORD_DOT, ct[_ORD_DOT] | CT_DIGIT)
        _LIST_SETITEM(ct, _ORD_MINUS, ct[_ORD_MINUS] | CT_DIGIT)
        self._syntax_box[0] = None

    def slash_star_comments(self, flag: bool) -> None:
        """`:455-457`."""
        self.slashStarCommentsP = flag

    def slash_slash_comments(self, flag: bool) -> None:
        """`:472-474`."""
        self.slashSlashCommentsP = flag

    # -- reading, `:497-752` -------------------------------------------------------------

    def _read(self) -> int:
        """`:498-505` over a string: the next code point, or -1 at the end."""
        if self._pos >= len(self._source):
            return -1
        ch = ord(self._source[self._pos])
        self._pos += 1
        return ch

    def _ct(self, c: int) -> int:
        """`:555`'s `c < 256 ? ct[c] : CT_ALPHA`, which is written four times in `nextToken`."""
        return self.ctype[c] if c < 256 else CT_ALPHA

    def next_token(self) -> int:
        """`nextToken`, `:525-752`.

        Transcribed as a loop around the one `return nextToken()` tail call Java makes from
        its three comment arms (`:727`, `:731`, `:737`, `:748`), because a comment at the end
        of a long file would otherwise recurse once per comment. The arms are marked below;
        everything else is straight-line.
        """
        if self.pushedBack:                                               # :526-529
            self.pushedBack = False
            return self.ttype

        src = self._source
        n_src = len(src)
        ct = self.ctype
        patterns = self._syntax_box[0] if ct is self._syntax_ctype else None
        if patterns is None:
            patterns = _get_syntax_patterns(ct)
            if ct is self._syntax_ctype:
                self._syntax_box[0] = patterns
        ws_re, word_re, quote_res = patterns
        eol_sig = self.eolIsSignificantP

        while True:
            self.sval = None

            c = self.peekc                                                # :533
            if c == NEED_CHAR:                                            # :543-547
                pos = self._pos
                if pos >= n_src:
                    self.ttype = TT_EOF
                    return TT_EOF
                c = ord(src[pos])
                pos += 1
                self._pos = pos
                from_src = True
            else:
                if c < 0:
                    pos = self._pos
                    if pos >= n_src:
                        self.peekc = NEED_CHAR
                        self.ttype = TT_EOF
                        return TT_EOF
                    c = ord(src[pos])
                    pos += 1
                    self._pos = pos
                    from_src = True
                elif c == SKIP_LF:                                        # :536-542
                    pos = self._pos
                    if pos >= n_src:
                        self.peekc = NEED_CHAR
                        self.ttype = TT_EOF
                        return TT_EOF
                    c = ord(src[pos])
                    pos += 1
                    if c == _ORD_LF:
                        if pos >= n_src:
                            self._pos = pos
                            self.peekc = NEED_CHAR
                            self.ttype = TT_EOF
                            return TT_EOF
                        c = ord(src[pos])
                        pos += 1
                    self._pos = pos
                    from_src = True
                else:
                    pos = self._pos
                    from_src = pos > 0 and ord(src[pos - 1]) == c
                self.peekc = NEED_CHAR                                    # :553

            self.ttype = c                                                # :548
            ctype = ct[c] if c < 256 else CT_ALPHA
            if ctype == 0:
                if c != _ORD_SLASH or not (self.slashSlashCommentsP or self.slashStarCommentsP):
                    return c
            if ctype & CT_WHITESPACE:                                     # :556-578
                if not eol_sig and ws_re is not None and from_src:
                    # Single-space fast path avoids regex overhead between adjacent tokens.
                    if c == 32 and pos < n_src:
                        c2 = ord(src[pos])
                        ct2 = ct[c2] if c2 < 256 else CT_ALPHA
                        if not (ct2 & CT_WHITESPACE):
                            c = c2
                            pos += 1
                            self._pos = pos
                            self.ttype = c
                            ctype = ct2
                            if ctype == 0 and (
                                c != _ORD_SLASH
                                or not (self.slashSlashCommentsP or self.slashStarCommentsP)
                            ):
                                return c
                        else:
                            m = ws_re.match(src, pos - 1)
                            assert m is not None
                            chunk = m.group(0)
                            if "\n" in chunk or "\r" in chunk:
                                self.LINENO += len(_NEWLINE_RE.findall(chunk))
                            pos = m.end()
                            if pos >= n_src:
                                self._pos = pos
                                self.ttype = TT_EOF
                                return TT_EOF
                            c = ord(src[pos])
                            pos += 1
                            self._pos = pos
                            self.ttype = c
                            ctype = ct[c] if c < 256 else CT_ALPHA
                    else:
                        m = ws_re.match(src, pos - 1)
                        assert m is not None
                        chunk = m.group(0)
                        if "\n" in chunk or "\r" in chunk:
                            self.LINENO += len(_NEWLINE_RE.findall(chunk))
                        pos = m.end()
                        if pos >= n_src:
                            self._pos = pos
                            self.ttype = TT_EOF
                            return TT_EOF
                        c = ord(src[pos])
                        pos += 1
                        self._pos = pos
                        self.ttype = c
                        ctype = ct[c] if c < 256 else CT_ALPHA
                    if ctype == 0 and (
                        c != _ORD_SLASH
                        or not (self.slashSlashCommentsP or self.slashStarCommentsP)
                    ):
                        return c
                else:
                    while ctype & CT_WHITESPACE:
                        if c == _ORD_CR:
                            self.LINENO += 1
                            if eol_sig:
                                self.peekc = SKIP_LF
                                self.ttype = TT_EOL
                                return TT_EOL
                            c = self._read()
                            if c == _ORD_LF:
                                c = self._read()
                        else:
                            if c == _ORD_LF:
                                self.LINENO += 1
                                if eol_sig:
                                    self.ttype = TT_EOL
                                    return TT_EOL
                            c = self._read()
                        if c < 0:
                            self.ttype = TT_EOF
                            return TT_EOF
                        ctype = ct[c] if c < 256 else CT_ALPHA
                    pos = self._pos
                    from_src = pos > 0 and ord(src[pos - 1]) == c

            if ctype & CT_ALPHA:                                          # :618-633
                if not (ctype & CT_DIGIT):
                    if from_src:
                        m = word_re.match(src, pos - 1)
                        assert m is not None
                        self._pos = m.end()
                        sval = m.group(0)
                        self.sval = sval.lower() if self.forceLower else sval
                        self.ttype = TT_WORD
                        return TT_WORD
                    chars = []
                    while True:
                        chars.append(chr(c))
                        c = self._read()
                        ctype = CT_WHITESPACE if c < 0 else (ct[c] if c < 256 else CT_ALPHA)
                        if not (ctype & (CT_ALPHA | CT_DIGIT)):
                            break
                    self.peekc = c
                    self.sval = "".join(chars)
                    if self.forceLower:
                        self.sval = self.sval.lower()
                    self.ttype = TT_WORD
                    return TT_WORD

            if ctype & CT_DIGIT:                                          # :580-616
                if _ORD_0 <= c <= _ORD_9 and from_src:
                    m = _NUM_RE.match(src, pos - 1)
                    assert m is not None
                    self._pos = m.end()
                    self.nval = _parse_java_number(m.group(0))
                    self.ttype = TT_NUMBER
                    return TT_NUMBER
                neg = False
                if c == _ORD_MINUS:
                    # Unreachable under ij1's table -- `ordinaryChar('-')` cleared the bit --
                    # and kept because the arm is what makes `-` numeric for any *other*
                    # configuration of this class, and deleting it would make the next
                    # reader think the minus is handled somewhere else.
                    c = self._read()
                    if c != _ORD_DOT and (c < _ORD_0 or c > _ORD_9):
                        self.peekc = c
                        self.ttype = _ORD_MINUS
                        return _ORD_MINUS
                    neg = True
                v = 0.0
                decexp = 0
                seendot = 0
                while True:
                    # **`c == '.'` and not `ctype[c] & CT_DIGIT`.** This is the literal test
                    # the module docstring calls out: `ordinaryChar('.')` does not reach it,
                    # so `1.5` survives a configuration that says the dot is ordinary.
                    if c == _ORD_DOT and seendot == 0:
                        seendot = 1
                    elif _ORD_0 <= c <= _ORD_9:
                        v = v * 10 + (c - _ORD_0)
                        decexp += seendot
                    else:
                        break
                    c = self._read()
                self.peekc = c
                if decexp != 0:
                    denom = 10.0
                    decexp -= 1
                    while decexp > 0:
                        denom *= 10
                        decexp -= 1
                    # **One division, at the end.** Accumulating the digits as an integer and
                    # dividing once is not the same double as scaling as you go, and `1.5e-3`
                    # is a committed row.
                    v = v / denom
                self.nval = -v if neg else v
                self.ttype = TT_NUMBER
                return TT_NUMBER

            if ctype & CT_QUOTE:                                          # :635-704
                self.ttype = c
                q_re = quote_res.get(c)
                if q_re is not None:
                    pos = self._pos
                    m = q_re.match(src, pos)
                    assert m is not None
                    end = m.end()
                    if end < n_src and ord(src[end]) == c:
                        self._pos = end + 1
                        self.sval = m.group(0)
                        return c
                    if end >= n_src or src[end] in "\r\n":
                        self._pos = end
                        self.sval = m.group(0)
                        return c
                    chars = [m.group(0)]
                    self._pos = end
                else:
                    chars = []
                d = self._read()
                while d >= 0 and d != c and d != _ORD_LF and d != _ORD_CR:
                    if d == _ORD_BSLASH:
                        ec = self._read()
                        first = ec                     # "To allow \377, but not \477"
                        if _ORD_0 <= ec <= _ORD_7:
                            ec = ec - _ORD_0
                            c2 = self._read()
                            if _ORD_0 <= c2 <= _ORD_7:
                                ec = (ec << 3) + (c2 - _ORD_0)
                                c2 = self._read()
                                if _ORD_0 <= c2 <= _ORD_7 and first <= _ORD_3:
                                    ec = (ec << 3) + (c2 - _ORD_0)
                                    d = self._read()
                                else:
                                    d = c2
                            else:
                                d = c2
                        else:
                            ec = _ESCAPES.get(ec, ec)
                            d = self._read()
                    else:
                        ec = d
                        d = self._read()
                    chars.append(chr(ec))
                self.peekc = NEED_CHAR if d == c else d                   # :700
                self.sval = "".join(chars)
                return c

            if c == _ORD_SLASH and (self.slashSlashCommentsP              # :706-743
                                    or self.slashStarCommentsP):
                pos = self._pos
                if pos < n_src:
                    nc = ord(src[pos])
                    if nc == _ORD_STAR and self.slashStarCommentsP:
                        start_body = pos + 1
                        end_idx = src.find("*/", start_body)
                        if (
                            end_idx != -1
                            and "\n" not in src[start_body:end_idx]
                            and "\r" not in src[start_body:end_idx]
                        ):
                            self._pos = end_idx + 2
                            continue                                      # :727
                        self._pos = start_body
                        prevc = 0
                        while True:
                            c = self._read()
                            if c == _ORD_SLASH and prevc == _ORD_STAR:
                                break
                            if c == _ORD_CR:
                                self.LINENO += 1
                                c = self._read()
                                if c == _ORD_LF:
                                    c = self._read()
                            elif c == _ORD_LF:
                                self.LINENO += 1
                                c = self._read()
                            if c < 0:
                                self.ttype = TT_EOF
                                return TT_EOF
                            prevc = c
                        continue                                          # :727
                    if nc == _ORD_SLASH and self.slashSlashCommentsP:
                        m = _LINE_RE.match(src, pos + 1)
                        assert m is not None
                        self._pos = m.end()
                        continue                                          # :731
                    if ct[_ORD_SLASH] & CT_COMMENT:                       # :734
                        # Java `:707` already consumed `src[pos]` before entering `:735`.
                        m = _LINE_RE.match(src, pos + 1)
                        assert m is not None
                        self._pos = m.end()
                        continue                                          # :737
                    self.ttype = _ORD_SLASH
                    return _ORD_SLASH
                if ct[_ORD_SLASH] & CT_COMMENT:                           # :734
                    continue                                              # :737
                self.ttype = _ORD_SLASH
                return _ORD_SLASH

            if ctype & CT_COMMENT:                                        # :745-749
                m = _LINE_RE.match(src, self._pos)
                assert m is not None
                self._pos = m.end()
                continue

            self.ttype = c                                                # :751
            return c

    def push_back(self) -> None:
        """`:765-768`. The `TT_NOTHING` guard is `NOT TRANSCRIBED` above."""
        self.pushedBack = True

    def lineno(self) -> int:
        """`:775-777`."""
        return self.LINENO


#: `:661-683`'s escape table, as a dict. `\b`, `\n`, `\r` and `\t` are Java's own characters;
#: `\a`, `\f` and `\v` are spelled as the code points Java writes them as, and every other
#: character after a backslash is itself.
_ESCAPES = {
    ord('a'): 0x7,
    ord('b'): ord('\b'),
    ord('f'): 0xC,
    ord('n'): ord('\n'),
    ord('r'): ord('\r'),
    ord('t'): ord('\t'),
    ord('v'): 0xB,
}
