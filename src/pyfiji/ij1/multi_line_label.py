"""TRANSCRIPTION — ij/gui/MultiLineLabel.java, the component `addMessage` uses for a
message with a newline in it.

110 lines, *"Based on MultiLineLabel class from 'Java in a Nutshell' by David Flanagan"*,
and the only thing `GenericDialog` lays out that is **not** a native peer. Everything else
in a dialog — `Label`, `Button`, `TextField`, `Choice`, `Checkbox` — answers
`getPreferredSize()` from the Win32 peer, which is why `docs/wayfinder/awt-peer-metrics.tsv`
is a sweep of measured sizes. This is a `Canvas` and computes its own (`:74-78`):

    new Dimension(Math.max(min_width, max_width + 2*margin_width),
                  num_lines * line_height + 2*margin_height)

So a port needs **two numbers and a tokenizer**, not a peer: `fm.getHeight()` for the
dialog's font and `fm.stringWidth` per line. Both come from the caller here, as they come
from `getFont()`/`getFontMetrics` there.

`StringTokenizer` SKIPS EMPTY TOKENS, SO A BLANK LINE IS NOT A LINE
====================================================================
`:28-29` is `new StringTokenizer(text, "\\n")` and `countTokens()`. `"a\\nb\\n"` is **two**
lines and so is `"a\\n\\nb"`, and a leading newline is dropped the same way. That is one
row of height — 16 px at the dialog's font — on a message a reader would count as three
lines, and `ImageMath.getMacro:416`'s help text is exactly that shape: two visible lines
and a trailing newline. `docs/wayfinder/awt-peer-metrics.tsv`'s `trailing`, `blank` and
`leading newline` rows are the three cases, measured on ij1's own class.

A BARE `MultiLineLabel` REPORTS 12x12, WHICH IS THE TRAP
=========================================================
`measure()` (`:36-48`) returns early when `getFont()` is null and runs from `addNotify()`
(`:67-70`), i.e. when the peer is created. So a component that has not been added to a
realised container has `line_height == 0` and `max_width == 0`, and `getPreferredSize()`
answers `max(0, 0+12)` by `0*0+12`. Any measurement of this class that forgets to add it
to a packed `Frame` gets 12x12 for every input and looks consistent. `tools/awt_dialog_peers.js`
adds it to the same `Frame` the peer sweep uses.

WHAT IS NOT HERE

NOT TRANSCRIBED
---------------
* **`paint(Graphics)`** (`:88-99`) and `setAntialiasedText` (`:101-104`) — the drawing. The
  baseline is `line_ascent + (height - num_lines*line_height)/2`, i.e. vertically centred
  in whatever height the layout gave it rather than in the preferred one, so a stretched
  cell does not pin the text to the top. Nothing in PyFiji draws a dialog's message: `ui/`
  hands the text to a `QLabel`, which does its own wrapping.
* **`setText` and `setFont`** (`:51-62`) — both re-`measure()` and `repaint()`. ij1 has one
  caller for either, `ij.gui.YesNoCancelDialog`, ~~*which PyFiji does not build*~~ — built
  by [#620](https://github.com/aseeber/PyFiji/issues/620), and the item **survives the
  class arriving**, which is worth a sentence. `YesNoCancelDialog.java:26-27` constructs the
  label and sets its font on the next statement, so nothing has measured it yet: `measure()`
  runs over `line_height == 0`, the re-measure is the measure, and `repaint()` has no peer to
  repaint. `yes_no_cancel_dialog.YesNoCancelDialog.__init__` therefore stores the font and
  calls neither, which is the same observable with one method fewer. A method with exactly
  one caller can be absent and *correct* for that caller, which is not a case this list had
  before.
* **The two-argument constructor's `minimumWidth`** (`:22-25`) — `min_width` is in the
  arithmetic because `getPreferredSize` reads it, and the only `new MultiLineLabel(s, n)`
  in the 1.54p tree is `ij.plugin.frame.Recorder`'s. `GenericDialog.addMessage:794` takes
  the one-argument form, so it is 0 on every component this port can make.

[#578](https://github.com/aseeber/PyFiji/issues/578).
"""
from __future__ import annotations

#: `:11-12` — both 6, so each dimension gains 12.
MARGIN_WIDTH = 6
MARGIN_HEIGHT = 6


def split_lines(text: str) -> list[str]:
    """`init`'s `StringTokenizer(text, "\\n")`, `:27-32`.

    `str.split("\\n")` is **not** this: it keeps the empty strings a tokenizer drops, so a
    trailing newline would add a line and change the height by `fm.getHeight()`.
    """
    return [line for line in text.split("\n") if line != ""]


class MultiLineLabel:
    """`:7-110`, the geometry.

    `line_height` and the per-line widths are handed in rather than read off a font,
    because ij1 reads them off the realised peer's `FontMetrics` and this port's dialog
    already owns that seam (`generic_dialog.advance` and `FONT_METRICS_HEIGHTS`).
    """

    __slots__ = ("lines", "num_lines", "min_width", "max_width", "line_height")

    def __init__(self, label: str, minimum_width: int = 0):
        """`:18-25` and `init`, `:27-32`. `minimum_width` is the two-argument form."""
        self.lines = split_lines(label)
        self.num_lines = len(self.lines)
        self.min_width = minimum_width
        #: `:37-47`'s results before `measure` has run — both zero, which is the 12x12
        #: state the module docstring is about.
        self.max_width = 0
        self.line_height = 0

    def measure(self, line_height: int, width_of) -> None:
        """`measure()`, `:36-48` — `fm.getHeight()` and the widest `fm.stringWidth`.

        `width_of(line)` is the caller's text measurer, which is what `fm.stringWidth` is
        on the other side. `line_ascent` is `fm.getAscent()` and is read only by `paint`,
        so it is a named absence above rather than a field nothing uses.
        """
        self.line_height = line_height
        self.max_width = max((width_of(line) for line in self.lines), default=0)

    def get_preferred_size(self) -> tuple[int, int]:
        """`:74-78`."""
        return (max(self.min_width, self.max_width + 2 * MARGIN_WIDTH),
                self.num_lines * self.line_height + 2 * MARGIN_HEIGHT)

    def get_minimum_size(self) -> tuple[int, int]:
        """`:82-84` — the preferred size without either margin.

        Not a caller's number here: `GridBagLayout` lays out at the preferred size and
        `arrange_grid` never asks for a minimum. Transcribed because it is four of this
        class's hundred lines and because the pair is what
        `docs/wayfinder/awt-peer-metrics.tsv` records for each of its seven cases, which
        is how the `+12` on each axis was separated from the rest of the formula.
        """
        return (max(self.min_width, self.max_width),
                self.num_lines * self.line_height)
