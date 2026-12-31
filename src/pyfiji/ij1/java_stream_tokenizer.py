"""NOT A TRANSCRIPTION — independent Java SE 8 java.io.StreamTokenizer implementation.

The public contract is https://docs.oracle.com/javase/8/docs/api/java/io/StreamTokenizer.html
ImageJ's Tokenizer.java:19-26 supplies the dialect. The syntax table classifies
token starts. Once a number starts, it can contain a decimal point even when a
leading dot is ordinary. ImageJ itself handles exponents and hex look-ahead.

The input is already a Python string. A cursor separates consumed text from
unread text, so push_back can replay a token without rewinding any characters.
"""
from __future__ import annotations

import re

TT_EOF = -1
TT_NUMBER = -2
TT_WORD = -3
TT_NOTHING = -4
TT_EOL = ord("\n")

CT_WHITESPACE = 1
CT_DIGIT = 2
CT_ALPHA = 4
CT_QUOTE = 8
CT_COMMENT = 16

_DECIMAL = re.compile(r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]*)")
_EOL = re.compile(r"\r\n?|\n")
_LINE_COMMENT = re.compile(r"[^\r\n]*")
_OCTAL = re.compile(r"[0-3][0-7]{2}|[0-7]{1,2}")
_ESCAPED = dict(zip("abfnrtv", "\a\b\f\n\r\t\v", strict=True))


def _decimal_value(literal: str) -> float:
    """Accumulate in binary64 before scaling to preserve macro numeric results."""
    whole, _, fraction = literal.removeprefix("-").partition(".")
    value = 0.0
    for digit in whole + fraction:
        value = value * 10 + (ord(digit) - ord("0"))
    if fraction:
        scale = 1.0
        for _ in fraction:
            scale *= 10
        value /= scale
    return -value if literal.startswith("-") else value


class StreamTokenizer:
    """Tokenize a string according to a mutable, byte-range syntax table."""

    def __init__(self, source: str):
        self._text = source
        self._pos = 0
        self._line = 1
        self._replay = False
        self._block_comments = False
        self._line_comments = False
        self.forceLower = False
        self.eolIsSignificantP = False
        self.ttype = TT_NOTHING
        self.sval: str | None = None
        self.nval = 0.0

        self.ctype = [0] * 256
        self.whitespace_chars(0, 32)
        self.word_chars(ord("A"), ord("Z"))
        self.word_chars(ord("a"), ord("z"))
        self.word_chars(160, 255)
        self.comment_char(ord("/"))
        self.quote_char(ord("'"))
        self.quote_char(ord('"'))
        self.parse_numbers()

    def word_chars(self, low: int, hi: int) -> None:
        for code in range(max(0, low), min(hi, 255) + 1):
            self.ctype[code] |= CT_ALPHA

    def whitespace_chars(self, low: int, hi: int) -> None:
        for code in range(max(0, low), min(hi, 255) + 1):
            self.ctype[code] = CT_WHITESPACE

    def ordinary_char(self, ch: int) -> None:
        if 0 <= ch < 256:
            self.ctype[ch] = 0

    def comment_char(self, ch: int) -> None:
        if 0 <= ch < 256:
            self.ctype[ch] = CT_COMMENT

    def quote_char(self, ch: int) -> None:
        if 0 <= ch < 256:
            self.ctype[ch] = CT_QUOTE

    def parse_numbers(self) -> None:
        for ch in "0123456789.-":
            self.ctype[ord(ch)] |= CT_DIGIT

    def slash_star_comments(self, flag: bool) -> None:
        self._block_comments = flag

    def slash_slash_comments(self, flag: bool) -> None:
        self._line_comments = flag

    def lower_case_mode(self, flag: bool) -> None:
        self.forceLower = flag

    def eol_is_significant(self, flag: bool) -> None:
        self.eolIsSignificantP = flag

    def lineno(self) -> int:
        return self._line

    def push_back(self) -> None:
        self._replay = self.ttype != TT_NOTHING

    def _attributes(self, ch: str) -> int:
        code = ord(ch)
        return self.ctype[code] if code < 256 else CT_ALPHA

    def _skip_separators(self) -> bool:
        """Consume whitespace and comments, stopping at a significant line ending."""
        text = self._text
        end = len(text)
        pos = self._pos
        token_flags = CT_DIGIT | CT_ALPHA | CT_QUOTE
        while pos < end:
            ch = text[pos]
            flags = self._attributes(ch)
            if flags & CT_WHITESPACE:
                pos += 1
                if ch in "\r\n":
                    if ch == "\r" and pos < end and text[pos] == "\n":
                        pos += 1
                    self._line += 1
                    if self.eolIsSignificantP:
                        self._pos = pos
                        return True
            elif flags & token_flags:
                break
            elif self._block_comments and text.startswith("/*", pos):
                close = text.find("*/", pos + 2)
                stop = end if close < 0 else close + 2
                self._line += sum(1 for _ in _EOL.finditer(text, pos, stop))
                pos = stop
            elif flags & CT_COMMENT or (self._line_comments and text.startswith("//", pos)):
                comment = _LINE_COMMENT.match(text, pos + 1)
                assert comment is not None  # An empty comment also matches.
                pos = comment.end()
            else:
                break
        self._pos = pos
        return False

    def _quoted(self, delimiter: str) -> str:
        text = self._text
        chars = []
        while self._pos < len(text):
            ch = text[self._pos]
            if ch in "\r\n":
                break
            self._pos += 1
            if ch == delimiter:
                break
            if ch == "\\":
                if self._pos == len(text):
                    # An escaped end of input narrows to the unsigned Java char.
                    chars.append("\uffff")
                    break
                octal = _OCTAL.match(text, self._pos)
                if octal:
                    chars.append(chr(int(octal[0], 8)))
                    self._pos = octal.end()
                    continue
                escape = text[self._pos]
                self._pos += 1
                ch = _ESCAPED.get(escape, escape)
            chars.append(ch)
        return "".join(chars)

    def next_token(self) -> int:
        if self._replay:
            self._replay = False
            return self.ttype

        self.sval = None
        if self._skip_separators():
            self.ttype = TT_EOL
            return self.ttype
        text = self._text
        start = self._pos
        if start == len(text):
            self.ttype = TT_EOF
            return self.ttype

        ch = text[start]
        flags = self._attributes(ch)
        if flags & CT_DIGIT:
            number = _DECIMAL.match(text, start)
            if number:
                self._pos = number.end()
                self.nval = _decimal_value(number[0])
                self.ttype = TT_NUMBER
            else:
                # A leading minus without a number stays ordinary even if also alphabetic.
                self._pos += 1
                self.ttype = ord(ch)
        elif flags & CT_ALPHA:
            self._pos += 1
            while self._pos < len(text) and self._attributes(text[self._pos]) & (CT_ALPHA | CT_DIGIT):
                self._pos += 1
            self.sval = text[start:self._pos]
            if self.forceLower:
                self.sval = self.sval.lower()
            self.ttype = TT_WORD
        else:
            self._pos += 1
            self.ttype = ord(ch)
            if flags & CT_QUOTE:
                self.sval = self._quoted(ch)
        return self.ttype
