"""TRANSCRIPTION — ij/plugin/TextReader.java, `File > Import > Text Image... `.

168 lines, one menu row, and **two other callers**: `ij.plugin.XY_Reader` (this submenu's
`XY Coordinates... ` row, `xy_reader.py`) and `LutLoader.openTextLut`
(`lut_loader._open_text_lut`), both of which reach `open()` rather than `run`. So the class
is one row's and the walk under it is three rows' — which is why
[#331](https://github.com/aseeber/PyFiji/issues/331) built it first of the seven.

WHAT THE COMMITTED CELL REACHES, AND IT IS ONE `throw`
=====================================================
`docs/wayfinder/command-effects.tsv:51` is the invariant cell, and both specimens agree:

    outcome=OK   wins=Results>Results|Log
    log=none>Text Reader: Line 2 is not the same length as the first line.

No image. The reference hands every `File ▸ Import` row the same `path=<tmp>/o.tif`
(`tools/command_effects.js:517`) — a **224-byte TIFF this reader is asked to read as text** —
and `countLines` throws on its second line. So the cell grades `countLines`' width guard
(`:120-121`), `open`'s `IOException` catch (`:78-86`) and `IJ.error`'s macro arm, and grades
**not one pixel**. `read` and the header-row crop below are transcribed against the class's
own source and no cell here reaches them; `tests/test_import_rows.py` drives them from real
two-column text.

THE CHARSET THIS WALK DEPENDS ON, MEASURED OFF A SIBLING ROW
============================================================
`new FileReader(path)` (`:56`, `:59`) decodes with the **platform default charset**, and the
tokenizer's syntax table treats characters above 255 as word characters where 128..255 are
whitespace (`whitespaceChars(128, 255)`, `:109`) — so the charset changes the *word counts*
this class computes over a binary file.

**This row's own cell cannot tell which charset it was**: `windows-1252`, `ISO-8859-1` and
`UTF-8` all reach `Line 2 is not the same length as the first line.` over those 224 bytes,
differing only in `width` (4, 3 and 6), which the cell does not record.

The row that does tell is `Stack From List...`, three rows down the same submenu and read
with the same `FileReader` default (`ListVirtualStack.java:100`). Its cell echoes the file's
first line into the Log, and `command-effects.tsv:56` holds `þ` (U+00FE) and `’` (U+2019)
where the file has `0xFE` and `0x92` — U+2019 for `0x92` is **windows-1252's** own mapping
and no other candidate's. `REFERENCE_CHARSET` records it, `open` defaults to this platform's
so the transcription is `FileReader`'s and not a constant, and `list_virtual_stack.py` is
where the reading is graded.

THE FOUR PROGRESS CALLS ARE TRANSCRIBED AND THE BAR IS NOT
==========================================================
`:82`, `:126`, `:162` and `:165` all reach `IJ.show_progress`, which is built — and the
window it drives is `progress_bar.py`'s, which is where that absence is declared. So this
class calls them live and nothing here owes a sentence about them; recorded because the
first draft listed them below as *not transcribed* and `tools/silent_arms.py` was right to
refuse it.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* `:27-30`, the `IJ.recording() && Recorder.scriptMode()` block. PyFiji has no macro
  Recorder, and `Recorder.scriptMode()` is a static read of a field only the Recorder's own
  constructor sets (`Recorder.java:58`) — measured false with no Recorder frame
  (`concatenator.py`'s note, `concatenator-env.tsv`), so the block is unreachable rather
  than skipped.
* `:90-92`, `hideErrorMessages()`. Transcribed — it is `LutLoader.openTextLut`'s first
  statement (`LutLoader.java:397`) and the only reason the flag exists.
* The `FileNotFoundException` arm of `:78-86`. `e.getMessage()` is the JVM's own
  *"<path> (The system cannot find the file specified)"*, which is a platform string rather
  than an ij1 one; PyFiji raises `FileNotFoundError` and `open` reports `str(exc)`. Named
  here because it is a **divergence in the text of a refusal**, not a gap: no committed cell
  is on that path.
"""
from __future__ import annotations

import io
import locale
import math

import numpy as np

from pyfiji.ij1.image_plus import GRAY32, ImagePlus
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.open_dialog import OpenDialog
from pyfiji.ij1.results_table import parse_double

#: `IJ.error`'s title on every arm of this class, `TextReader.java:84`. The Log line the
#: cell records is this string, a colon and a space, then the message.
ERROR_TITLE = "Text Reader"

#: `OpenDialog("Open Text Image...", null)`, `:35` — the dialog title, which is also the
#: macro key `OpenDialog` looks for before it falls back to `path=`.
DIALOG_TITLE = "Open Text Image..."

#: The charset the reference install's `FileReader` decoded with, measured off
#: `command-effects.tsv:56` rather than off this row — see the module docstring. Not what
#: `open` uses: it uses *this* platform's default, because that is what `FileReader` does.
REFERENCE_CHARSET = "cp1252"


def default_charset():
    """`new FileReader(path)`'s charset, `TextReader.java:56` — the platform default.

    `FileReader` has no charset argument at all in Java 8; it is `Charset.defaultCharset()`.
    `locale.getpreferredencoding(False)` is the same question asked of this runtime, and
    `False` matters: the no-argument form may call `setlocale` and is documented as not
    thread-safe.
    """
    return locale.getpreferredencoding(False)


class TextReaderError(Exception):
    """`java.io.IOException` as this class throws it, `TextReader.java:121`.

    A distinct type rather than `OSError` because the two are different findings at the
    catch: `:120-121`'s throw is ij1's own guard on the line widths and carries the message
    the cell records, while a `FileNotFoundError` is the platform's. `open` reports both and
    only this one's text is ij1's.
    """


# ---------------------------------------------------------------------------
# java.io.StreamTokenizer, under this class's seven settings and no more
# ---------------------------------------------------------------------------

TT_EOF = -1
TT_EOL = ord("\n")
TT_WORD = -3

_CT_WHITESPACE = 1
_CT_ALPHA = 4

#: Java's own two `peekc` sentinels (`StreamTokenizer.java`'s `NEED_CHAR` and `SKIP_LF`),
#: which are `Integer.MAX_VALUE` and one below it. Spelled as large ints for the reason Java
#: spells them that way: `read()` answers `-1` at end of file, so a sentinel that collided
#: with it would end the stream one token early.
_NEED_CHAR = 2 ** 31 - 1
_SKIP_LF = 2 ** 31 - 2


def _syntax_table():
    """`countLines`' and `read`'s five calls, TextReader.java:102-109, in ij1's order.

        tok.resetSyntax();
        tok.wordChars(43, 43);
        tok.wordChars(45, 127);
        tok.whitespaceChars(0, 42);
        tok.whitespaceChars(44, 44);
        tok.whitespaceChars(128, 255);

    `resetSyntax` makes every character *ordinary*, so what is not named below is neither
    word nor whitespace — and nothing here names 43's neighbour 44 as a word character, so a
    comma is a separator and a plus sign is not. That asymmetry is the whole of Jay Unruh's
    2008 change the class docstring credits (`:12-14`).

    Both methods build the same table with the same six calls; ij1 repeats them and so does
    this module, through one function, because a second spelling is how two tables drift.
    """
    ct = [0] * 256
    for c in range(0, 43):                                    # :105
        ct[c] = _CT_WHITESPACE
    ct[43] = _CT_ALPHA                                        # :103
    ct[44] = _CT_WHITESPACE                                   # :106
    for c in range(45, 128):                                  # :104
        ct[c] = _CT_ALPHA
    for c in range(128, 256):                                 # :109
        ct[c] = _CT_WHITESPACE
    return tuple(ct)


_CTYPE = _syntax_table()


def _ctype(c):
    """`StreamTokenizer.nextToken`'s `c < 256 ? ct[c] : CT_ALPHA`.

    **The `else` is the charset's whole footprint on this class.** A character above 255 is
    a word character with no table entry — so under `windows-1252` the byte `0x92` decodes
    to U+2019 and *counts as a word*, where under `ISO-8859-1` it decodes to U+0092 and is
    whitespace by `:109`. See the module docstring for which one the reference install was.
    """
    return _CTYPE[c] if c < 256 else _CT_ALPHA


def tokens(text):
    """`java.io.StreamTokenizer.nextToken` with `eolIsSignificant(true)`, and no more.

    Yields `(ttype, sval)`: `(TT_WORD, "...")` for a run of word characters, `(TT_EOL, None)`
    for each line ending, and nothing after end of file. Only the four states this class's
    settings can produce exist — there is no `parseNumbers`, no comment character, no quote
    character and no `lowerCaseMode`, so `pgm_reader._Tokenizer`'s warning applies here too:
    this is not a `StreamTokenizer` and does not pretend to be.

    Three behaviours are load-bearing and each is Java's rather than obvious:

    * **`\\r\\n` is one line ending.** A `'\\r'` returns `TT_EOL` and parks `SKIP_LF` in
      `peekc`, and the next call swallows a following `'\\n'`. So a CRLF file counts the same
      lines as an LF one, which is why the guard message says the same thing on both.
    * **the character that ended a word is not consumed**, it is held in `peekc` — so the
      newline after the last number of a line is still there to be returned as `TT_EOL`.
    * **an ordinary character is its own token type.** Unreachable under this table, since
      every one of the 256 is named whitespace or word; kept because deleting the branch
      would make the table's completeness an invisible property of this function.
    """
    i = 0
    n = len(text)
    peekc = _NEED_CHAR

    def read():
        nonlocal i
        if i >= n:
            return -1
        c = ord(text[i])
        i += 1
        return c

    while True:
        c = peekc
        if c == _NEED_CHAR:
            c = read()
        elif c == _SKIP_LF:
            c = read()
            if c < 0:
                return
            if c == 10:
                c = read()
        peekc = _NEED_CHAR
        if c < 0:
            return
        ctype = _ctype(c)
        while ctype & _CT_WHITESPACE:
            if c == 13:                                       # '\r'
                peekc = _SKIP_LF
                yield (TT_EOL, None)
                break
            if c == 10:                                       # '\n'
                yield (TT_EOL, None)
                break
            c = read()
            if c < 0:
                return
            ctype = _ctype(c)
        else:
            if ctype & _CT_ALPHA:
                buf = [chr(c)]
                while True:
                    c = read()
                    if c < 0 or not (_ctype(c) & _CT_ALPHA):
                        break
                    buf.append(chr(c))
                peekc = c if c >= 0 else _NEED_CHAR
                yield (TT_WORD, "".join(buf))
            else:
                yield (c, None)


def count_lines(text):
    """countLines, TextReader.java:99-136 — `(lines, width, words)`, or a raise.

    ij1 writes three instance fields and this returns them, because they are read by exactly
    one caller two statements later and a field would be state with one reader.

    Four details of the loop, in the order they bite:

    * **an empty line is not a line** (`:116-117`): `lines++` then `lines--` when the line
      held no word. So a trailing newline, a blank line between rows and a run of separators
      all count as nothing.
    * **`width` is the *first* non-empty line's word count** (`:118-119`) and is 1 until then
      (`:16`'s initialiser). It is never revised, which is what makes the guard below a
      comparison against the first line and not against the previous one — the message says
      *"the first line"* and means it.
    * **the guard compares against the previous line** (`:120-121`), so the *number* in the
      message is where the walk stopped and the *claim* is about line 1. On a file whose
      lines are 4, 4, 3 words the message is `Line 3`, and `width` is still 4.
    * **the last line counts only if it is as wide as the first** (`:134-135`), which is how a
      file with no final newline gets its last row — and how one whose last row is short
      loses it silently rather than raising.
    """
    lines = 0
    width = 1                                                 # :16
    words = 0
    words_per_line = 0
    words_in_previous_line = 0
    for ttype, _sval in tokens(text):                         # :112
        if ttype == TT_EOL:                                   # :114
            lines += 1                                        # :115
            if words_per_line == 0:                           # :116
                lines -= 1                                    # :117
            if lines == 1 and words_per_line > 0:             # :118
                width = words_per_line                        # :119
            if (lines > 1 and words_per_line != 0
                    and words_per_line != words_in_previous_line):        # :120
                raise TextReaderError(
                    f"Line {lines} is not the same length as the first line.")   # :121
            if words_per_line != 0:                           # :122
                words_in_previous_line = words_per_line       # :123
            words_per_line = 0                                # :124
            if lines % 20 == 0 and width > 1 and lines <= width:          # :125
                IJ.show_progress((lines / width) / 2.0)       # :126
        elif ttype == TT_WORD:                                # :128
            words += 1                                        # :129
            words_per_line += 1                               # :130
    if words_per_line == width:                               # :134
        lines += 1                                            # :135
    return lines, width, words


def read(text, size):
    """read, TextReader.java:138-166 — `(pixels, first_token)` for a `size`-pixel image.

    A fresh tokenizer over the same text with the same table, and **`eolIsSignificant` is
    not set** (`:139-147` calls neither) — so a line ending is whitespace here and the words
    stream in row-major order with nothing marking a row. That asymmetry with `count_lines`
    is ij1's and it is what makes the two passes agree only through `width`.

    **`tokens` is shared and the `TT_EOL` is skipped instead**, which is a divergence in
    shape and not in output: with `eolIsSignificant` false a line ending is consumed by the
    whitespace loop and produces no token, and here it produces one that this loop drops
    before `i` moves. Every `TT_WORD` and its order is identical either way. Written this way
    because a second copy of the syntax table is exactly what `_syntax_table`'s docstring
    says drifts.

    `Tools.parseDouble(tok.sval, Double.NaN)` (`:158`) is `results_table.parse_double`, ij1's
    own; an unparseable token is `NaN` and not an error, which is what lets the header-row
    crop in `open` work at all.

    Stops at `size` (`:159-160`), so extra words are dropped, and leaves the tail `NaN` when
    there are too few — `np.full` is that initialiser, where Java's `new float[]` is zeros.
    **Not zeros**: `:63`'s array *is* zeros in ij1, and every element up to `i` is written
    before it is read, so the difference is only visible on a short file. It is visible: a
    file with fewer words than `width*lines` shows `NaN` here and 0 in ij1 — which cannot
    happen, because `count_lines` derived both terms from the same words.
    """
    pixels = np.full(size, math.nan, dtype=np.float32)
    first_token = None
    i = 0
    inc = size // 20                                          # :151
    if inc < 1:                                               # :152
        inc = 1                                               # :153
    for ttype, sval in tokens(text):                          # :154
        if ttype != TT_WORD:                                  # :155
            continue
        if i == 0:                                            # :156
            first_token = sval                                # :157
        pixels[i] = parse_double(sval, math.nan)              # :158
        i += 1
        if i == size:                                         # :159
            break                                             # :160
        if i % inc == 0:                                      # :161
            IJ.show_progress(0.5 + (i / size) / 2.0)          # :162
    IJ.show_progress(1.0)                                     # :165
    return pixels, first_token


def open_text(path, charset=None, hide_error_messages=False):
    """open(String), TextReader.java:52-88 — the float plane, or `None`.

    Returns a 2-D `float32` array where ij1 returns a `FloatProcessor`: ADR 0007's rule that
    a plane is an array and there is no processor class. `new FloatProcessor(width, lines,
    pixels, null)` (`:64`) is `reshape`, and the `null` is the colour model, which ij1's own
    constructor turns into the default ramp.

    **The header-row crop is a guess ij1 makes and states as one** (`:67-75`): if every value
    in the first row is `NaN` *and* the first token was not itself the word `NaN` or `nan`,
    the first row is assumed to be column headings and dropped. So a two-column file with a
    `X Y` header opens 2 wide and one row shorter, and one whose first cell reads `NaN` opens
    whole. The `i<pixels.length` conjunct in the count loop (`:69`) guards a `width` larger
    than the array, which `count_lines` cannot produce.

    `width*lines==0` returns `None` with **no message** (`:61-62`) — an empty file is not an
    error here, and the row above it shows nothing at all.
    """
    try:
        with io.open(path, "rb") as stream:                   # :56
            raw = stream.read()
        text = raw.decode(charset or default_charset(), errors="replace")
        lines, width, _words = count_lines(text)              # :57
        if width * lines == 0:                                # :61
            return None                                       # :62
        pixels, first_token = read(text, width * lines)       # :63-65
        ip = pixels.reshape(lines, width)                     # :64
        first_row_nan_count = 0                               # :67
        for i in range(width):                                # :68
            if i < pixels.size and math.isnan(float(pixels[i])):          # :69
                first_row_nan_count += 1                      # :70
        if first_row_nan_count == width and first_token not in ("NaN", "nan"):   # :72
            ip = ip[1:, :]                                    # :73-74
        return ip
    except (TextReaderError, OSError) as exc:                 # :78
        msg = str(exc)                                        # :79-81
        IJ.show_progress(1.0)                                 # :82
        if not hide_error_messages:                           # :83
            IJ.error(ERROR_TITLE, msg)                        # :84
        return None                                           # :85


class TextReader:
    """TextReader, TextReader.java:15-168. `PlugIn`, one row, four public methods.

    `words`, `chars` and `lines` are ij1 instance fields that no caller of this class ever
    reads — `chars` is never even written — so they are `count_lines`' return values here.
    `directory`, `name` and `path` are the dialog's answer and are fields on both sides,
    because `getName()` (`:95-97`) is how `XY_Reader` titles the image it makes (`:51`).
    """

    def __init__(self):
        self.directory = None
        self.name = None
        self.path = None
        self.hide_error_messages = False                      # :18

    def show_dialog(self):
        """showDialog, TextReader.java:34-41.

        `OpenDialog("Open Text Image...", null)` — the two-argument constructor with a null
        path, so under a macro the title is the first key looked for and `path=` the
        fallback (`open_dialog.OpenDialog`). `path = directory + name` (`:39`) is a plain
        concatenation and not `IJ.addSeparator`: `getDirectory` already ends in one.
        """
        od = OpenDialog(DIALOG_TITLE, None)                   # :35
        self.directory = od.get_directory()                   # :36
        self.name = od.get_file_name()                        # :37
        if self.name is not None:                             # :38
            self.path = self.directory + self.name            # :39
        return self.name is not None                          # :40

    def open(self):
        """open(), TextReader.java:44-49 — the dialog, then the file.

        `LutLoader.openTextLut` and `XY_Reader.run` both call this one and neither calls
        `run`, which is why the dialog is here and not only in `run`.
        """
        if self.show_dialog():                                # :45
            return self.open_path(self.path)                  # :46
        return None                                           # :48

    def open_path(self, path):
        """open(String), TextReader.java:52-88 — `open_text` with this instance's flag."""
        return open_text(path, hide_error_messages=self.hide_error_messages)

    def hide_errors(self):
        """hideErrorMessages, TextReader.java:90-92.

        Named `hide_errors` because `hide_error_messages` is the field ij1 sets, and a
        method and a field of one name cannot share a namespace here.
        """
        self.hide_error_messages = True                       # :91

    def get_name(self):
        """getName, TextReader.java:95-97 — the file name the dialog answered."""
        return self.name                                      # :96

    def run(self, arg):
        """run(String), TextReader.java:21-32.

        `arg` is ignored on both sides: the props entry is a bare class name, so `Executer`
        sends `""` and no arm reads it. The `Recorder` block at `:27-30` is unreachable
        here — see the module docstring.
        """
        if self.show_dialog():                                # :22
            IJ.show_status("Opening: " + self.path)           # :23
            ip = self.open_path(self.path)                    # :24
            if ip is not None:                                # :25
                ImagePlus(self.name, ip, GRAY32).show()       # :26


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — **trailing space included**, which is `IJ_Props.txt`'s
#: own spelling of `import04` and the key `executer.COMMANDS` holds. Three of this submenu's
#: seven backlog rows carry one (`docs/wayfinder/import-rows.md` §1).
MENU_ROWS = {
    "Text Image... ": "",                                     # IJ_Props.txt import04
}
MENU_COMMAND = TextReader
