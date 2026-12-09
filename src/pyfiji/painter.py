"""NOT A TRANSCRIPTION — the seam between the ij1 transcription and the toolkit that draws it.

Belongs to neither side: `pyfiji.ij1` draws *through* a Painter and never learns
what implements it, and `pyfiji.ui` implements one without owning the interface.
That is also why the first word is the negative rather than `TRANSCRIPTION`: the
methods below have a target and it is **java.awt.Graphics**, not an ij1 class —
there is no `ij.Painter` to cite a line of.

Every method is specified in **Java** semantics, because the thing being
reproduced is java.awt.Graphics output. An adapter's job is to make its toolkit
behave the Java way, and the differences are not cosmetic:

    fill_rect(x, y, w, h)       exactly w x h device pixels
    draw_line(x1, y1, x2, y2)   INCLUSIVE of both endpoints
                                (wx excludes the endpoint; Tk stops one short on
                                 axis-aligned runs. Both need +1 correction.)
    draw_rect(x, y, w, h)       spans w+1 x h+1 pixels, like java.awt drawRect
                                (wx's DrawRectangle spans w, so it needs w+1)
    draw_oval(x, y, w, h)       ditto
    draw_polyline(pts)          open path, 1 px
    draw_polygon(pts)           CLOSED outline — java.awt.Graphics.drawPolygon
                                closes the path itself; draw_polyline does not
    fill_polygon(pts)
    fill_oval(x, y, w, h)       spans w+1 x h+1, like draw_oval
    draw_string(s, x, y)        x = left edge, y = BASELINE, not top
                                (wx draws from the top-left)
    set_font(pixel_size, bold)  size is in PIXELS — ij1's sizes are pixel ems,
                                see pyfiji.ij1.fonts and ADR 0003. An adapter
                                must not pass this to a point-size API.

Those parenthetical corrections are the measured findings of the toolkit
bake-off, kept here because they are the reason this interface is specified in
Java terms at all rather than in Qt's.

Two adapters satisfy it, which is what makes the seam real rather than
hypothetical: `pyfiji.ui.painter.QtPainter` draws, and the tests'
`RecordingPainter` appends operations to a list so geometry can be asserted with
no window and no screenshot. That matters more than usual here: on the
development machine `PrintWindow` returns black for every toolkit tried, so
capture-and-compare is not a reliable check.
"""
from collections.abc import Sequence
from typing import Protocol, runtime_checkable

RGB = tuple[int, int, int]
Point = tuple[int, int]


@runtime_checkable
class Painter(Protocol):
    """java.awt.Graphics, narrowed to what reproducing ij1's chrome needs."""

    def set_antialias(self, on: bool) -> None:
        """Toggle antialiasing for subsequent primitives.

        Required, not optional. ij1 draws the toolbar with KEY_ANTIALIASING ON,
        but Java2D's default KEY_STROKE_CONTROL is STROKE_NORMALIZE, which snaps
        thin axis-aligned strokes to pixel centres. The net effect is *crisp
        bevels and smoothed diagonals in the same pass* — so an adapter that
        cannot separate the two gets one of them wrong.

        During the bake-off this was probed via getattr, because whether a
        toolkit could honour it at all was the measurement. Qt can, and Qt is
        the toolkit, so the optionality is gone.
        """

    def set_text_antialias(self, on: bool) -> None:
        """`KEY_TEXT_ANTIALIASING`, which is a **second** hint and not a view of the first.

        Declared here by [#636](https://github.com/aseeber/PyFiji/issues/636), which gave the
        protocol a second caller that sets it: `text_roi.draw_text` is `TextRoi.drawText`, and
        `:276` is `Java2.setAntialiasedText(g, getAntiAlias())`. Java2D keeps the two hints
        apart and so does this — `VALUE_TEXT_ANTIALIAS_DEFAULT` means *follow
        `KEY_ANTIALIASING`*, so an implementation that aliased this onto `set_antialias` would
        be unable to express `LutViewer.java:50`, which names the text hint while leaving the
        shape hint at Java2D's own OFF.

        **`raster_painter.RasterPainter` is the only implementation that has it**, and that is
        the honest state rather than an oversight: it is the only painter any caller of this
        method reaches. `ui/painter.QtPainter` is handed to `roi.draw_roi` by `ui/canvas.py`
        with no `roi=`, which takes the arm that draws the selection rectangle and nothing
        else, so no Qt surface in this port can reach a glyph. Widening it means deciding what
        Qt's `QPainter.TextAntialiasing` does to the measured coverage table, which is a
        measurement nobody has taken.
        """

    def set_font(self, pixel_size: int, bold: bool = False) -> None:
        """Select the UI face at `pixel_size` **pixels**.

        ij1 changes font mid-drawing — the toolbar's ">>" is drawn at 19 px
        inside a strip whose other text is not — so this belongs at the seam
        rather than being set once on a widget.

        The family is not a parameter: every family ij1 asks for in its chrome
        resolves to the same physical face on the target platform (ADR 0003).
        Surfaces needing Monospaced or Serif will need this widened.
        """

    def set_stroke_width(self, width: float) -> None:
        """`Graphics2D.setStroke(new BasicStroke(width))`, for subsequent strokes.

        Java2D's default is `BasicStroke()` — 1.0 wide, CAP_SQUARE, JOIN_MITER — and
        that is what everything in ij1's chrome used until
        `ScrollbarWithLabel.Icon`, which sets `BasicStroke(2*SCALE)` unconditionally
        (`ScrollbarWithLabel.java:152`). An adapter must keep the cap and join: a
        square cap makes a 2-wide line one pixel longer at each end than the
        coordinates say, which is measurable and measured (#38).

        Width, not scale: the caller has already applied `Prefs.getGuiScale()`, as
        ij1's constructor does.
        """

    def set_color(self, rgb: RGB) -> None: ...
    def fill_rect(self, x: int, y: int, w: int, h: int) -> None: ...
    def draw_line(self, x1: int, y1: int, x2: int, y2: int) -> None: ...
    def draw_rect(self, x: int, y: int, w: int, h: int) -> None: ...
    def draw_oval(self, x: int, y: int, w: int, h: int) -> None: ...
    def fill_oval(self, x: int, y: int, w: int, h: int) -> None: ...
    def draw_polyline(self, pts: Sequence[Point]) -> None: ...
    def draw_polygon(self, pts: Sequence[Point]) -> None: ...
    def fill_polygon(self, pts: Sequence[Point]) -> None: ...

    def fill_path(self, pts: Sequence[Point]) -> None:
        """`Graphics2D.fill(Shape)` — a closed path, filled, with NO outline stroke.

        **Not `fill_polygon`**, and the difference is measurable rather than
        stylistic. `java.awt.Graphics.fillPolygon` and `Graphics2D.fill(GeneralPath)`
        are different methods, and a toolkit call that strokes as well as fills widens
        the shape by half a pen width — under antialiasing that is 4 extra solid
        pixels and 34 changed ones on `ScrollbarWithLabel.Icon`'s 12x14 triangle,
        against a fill-only path that is solid-pixel-identical to Fiji's. #38 found it
        by regressing an exact match into an inexact one.

        Never normalised: a fill is not a stroke, and the measured triangle confirms
        raw coordinates are right.
        """
    def draw_string(self, s: str, x: int, y: int) -> None: ...
