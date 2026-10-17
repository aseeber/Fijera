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
        self.ctype = [0] * 256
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
        low = max(low, 0)
        hi = min(hi, len(self.ctype) - 1)
        for i in range(low, hi + 1):
            self.ctype[i] |= CT_ALPHA

    def whitespace_chars(self, low: int, hi: int) -> None:
        """`:295-302` — **assigns**, so it clears whatever else the range carried.

        That is why `Tokenizer.java:24`'s `whitespaceChars(128,255)` undoes the
        constructor's own `wordChars(160,255)` rather than adding to it.
        """
        low = max(low, 0)
        hi = min(hi, len(self.ctype) - 1)
        for i in range(low, hi + 1):
            self.ctype[i] = CT_WHITESPACE

    def ordinary_char(self, ch: int) -> None:
        """`:341-344` — zero the entry, so the character becomes a one-character token."""
        if 0 <= ch < len(self.ctype):
            self.ctype[ch] = 0

    def comment_char(self, ch: int) -> None:
        """`:355-358`."""
        if 0 <= ch < len(self.ctype):
            self.ctype[ch] = CT_COMMENT

    def quote_char(self, ch: int) -> None:
        """`:384-387`."""
        if 0 <= ch < len(self.ctype):
            self.ctype[ch] = CT_QUOTE

    def parse_numbers(self) -> None:
        """`:409-414` — *or* `CT_DIGIT` onto the ten digits, the dot and the minus."""
        for i in range(ord('0'), ord('9') + 1):
            self.ctype[i] |= CT_DIGIT
        self.ctype[ord('.')] |= CT_DIGIT
        self.ctype[ord('-')] |= CT_DIGIT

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
        while True:
            if self.pushedBack:                                           # :526-529
                self.pushedBack = False
                return self.ttype
            ct = self.ctype
            self.sval = None

            c = self.peekc                                                # :533
            if c < 0:
                c = NEED_CHAR
            if c == SKIP_LF:                                              # :536-542
                c = self._read()
                if c < 0:
                    self.ttype = TT_EOF
                    return self.ttype
                if c == ord('\n'):
                    c = NEED_CHAR
            if c == NEED_CHAR:                                            # :543-547
                c = self._read()
                if c < 0:
                    self.ttype = TT_EOF
                    return self.ttype
            self.ttype = c                                                # :548
            self.peekc = NEED_CHAR                                        # :553

            ctype = self._ct(c)
            while ctype & CT_WHITESPACE:                                  # :556-578
                if c == ord('\r'):
                    self.LINENO += 1
                    if self.eolIsSignificantP:
                        self.peekc = SKIP_LF
                        self.ttype = TT_EOL
                        return self.ttype
                    c = self._read()
                    if c == ord('\n'):
                        c = self._read()
                else:
                    if c == ord('\n'):
                        self.LINENO += 1
                        if self.eolIsSignificantP:
                            self.ttype = TT_EOL
                            return self.ttype
                    c = self._read()
                if c < 0:
                    self.ttype = TT_EOF
                    return self.ttype
                ctype = self._ct(c)

            if ctype & CT_DIGIT:                                          # :580-616
                neg = False
                if c == ord('-'):
                    # Unreachable under ij1's table -- `ordinaryChar('-')` cleared the bit --
                    # and kept because the arm is what makes `-` numeric for any *other*
                    # configuration of this class, and deleting it would make the next
                    # reader think the minus is handled somewhere else.
                    c = self._read()
                    if c != ord('.') and (c < ord('0') or c > ord('9')):
                        self.peekc = c
                        self.ttype = ord('-')
                        return self.ttype
                    neg = True
                v = 0.0
                decexp = 0
                seendot = 0
                while True:
                    # **`c == '.'` and not `ctype[c] & CT_DIGIT`.** This is the literal test
                    # the module docstring calls out: `ordinaryChar('.')` does not reach it,
                    # so `1.5` survives a configuration that says the dot is ordinary.
                    if c == ord('.') and seendot == 0:
                        seendot = 1
                    elif ord('0') <= c <= ord('9'):
                        v = v * 10 + (c - ord('0'))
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
                return self.ttype

            if ctype & CT_ALPHA:                                          # :618-633
                chars = []
                while True:
                    chars.append(chr(c))
                    c = self._read()
                    ctype = CT_WHITESPACE if c < 0 else self._ct(c)
                    if not (ctype & (CT_ALPHA | CT_DIGIT)):
                        break
                self.peekc = c
                self.sval = "".join(chars)
                if self.forceLower:
                    self.sval = self.sval.lower()
                self.ttype = TT_WORD
                return self.ttype

            if ctype & CT_QUOTE:                                          # :635-704
                self.ttype = c
                chars = []
                d = self._read()
                while d >= 0 and d != self.ttype and d != ord('\n') and d != ord('\r'):
                    if d == ord('\\'):
                        c = self._read()
                        first = c                      # "To allow \377, but not \477"
                        if ord('0') <= c <= ord('7'):
                            c = c - ord('0')
                            c2 = self._read()
                            if ord('0') <= c2 <= ord('7'):
                                c = (c << 3) + (c2 - ord('0'))
                                c2 = self._read()
                                if ord('0') <= c2 <= ord('7') and first <= ord('3'):
                                    c = (c << 3) + (c2 - ord('0'))
                                    d = self._read()
                                else:
                                    d = c2
                            else:
                                d = c2
                        else:
                            c = _ESCAPES.get(c, c)
                            d = self._read()
                    else:
                        c = d
                        d = self._read()
                    chars.append(chr(c))
                self.peekc = NEED_CHAR if d == self.ttype else d          # :700
                self.sval = "".join(chars)
                return self.ttype

            if c == ord('/') and (self.slashSlashCommentsP               # :706-743
                                  or self.slashStarCommentsP):
                c = self._read()
                if c == ord('*') and self.slashStarCommentsP:
                    prevc = 0
                    while True:
                        c = self._read()
                        if c == ord('/') and prevc == ord('*'):
                            break
                        if c == ord('\r'):
                            self.LINENO += 1
                            c = self._read()
                            if c == ord('\n'):
                                c = self._read()
                        elif c == ord('\n'):
                            self.LINENO += 1
                            c = self._read()
                        if c < 0:
                            self.ttype = TT_EOF
                            return self.ttype
                        prevc = c
                    continue                                              # :727
                if c == ord('/') and self.slashSlashCommentsP:
                    while True:
                        c = self._read()
                        if c == ord('\n') or c == ord('\r') or c < 0:
                            break
                    self.peekc = c
                    continue                                              # :731
                if ct[ord('/')] & CT_COMMENT:                             # :734
                    while True:
                        c = self._read()
                        if c == ord('\n') or c == ord('\r') or c < 0:
                            break
                    self.peekc = c
                    continue                                              # :737
                self.peekc = c
                self.ttype = ord('/')
                return self.ttype

            if ctype & CT_COMMENT:                                        # :745-749
                while True:
                    c = self._read()
                    if c == ord('\n') or c == ord('\r') or c < 0:
                        break
                self.peekc = c
                continue

            self.ttype = c                                                # :751
            return self.ttype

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
