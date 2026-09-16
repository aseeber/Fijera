"""TRANSCRIPTION — ij/gui/Line.java's two statics, which are the whole of what this class
is to the rest of the port.

**A two-function module, and the reason is where ij1 put the field.** `ij.gui.Line` is 755
lines of straight-line selection, and PyFiji does not model it as a class at all: ADR 0007 §6
makes a line a `Roi` whose `type` is `LINE`, and `ij1/roi.py` says so. What has no home under
that arrangement is the *default line width* pair — `Line.getWidth()` and `Line.setWidth(int)`
(`Line.java:601-626`) — because they are **static methods on the subclass that read and write
a field declared on the superclass**: `Roi.java:73`, `protected static int lineWidth = 1`.

So the storage is `roi.line_width` and the interface is here, split exactly as ij1 splits it.
That split is not a curiosity; it is why `Roi.setDefaultStrokeWidth` has to *call*
`Line.setWidth(1)` (`Roi.java:1793-1794`) instead of assigning its own field, and why
`roi.set_default_stroke_width` imports this module rather than touching `roi.line_width`.

Built by [#406](https://github.com/aseeber/PyFiji/issues/406), whose row —
`Image ▸ Adjust ▸ Line Width... ` — is the one widget in ij1 whose entire subject is this
pair. Before it, `roi.set_default_stroke_width` carried a named absence saying the field did
not exist here; half of that sentence was wrong at the source, and its correction is in that
method's docstring.

WHAT IS NOT HERE
================
Everything else about `ij.gui.Line`: the endpoints, `getRawLength` (which
`ij1/scale_dialog.py` names as the absence it is), `getPixels`, the arrow subclass,
`drawPixels`, the mouse handling, and `Line.setStrokeWidth` (`:630-634`) — the *instance*
setter, whose one extra statement is `wideLine = true` and whose caller here is
`roi.Roi.update_wide_line`. Naming them matters because this file's name suggests it is the
class and it is two methods of it.
"""
from __future__ import annotations

from pyfiji.ij1 import roi as roi_module

#: `Line.java:21`, `static boolean widthChanged` — and **it has no reader in ij1 1.54p at
#: all**, which was measured rather than assumed: `grep -rn widthChanged build/ij1src/` finds
#: exactly two sites, the declaration here and `setWidth`'s last line. So this is a
#: write-only static in the original, not merely one PyFiji has not reached yet, and the
#: distinction is worth the line — a later reader finding it unread here would otherwise have
#: to guess whether that was a transcription gap.
#:
#: Kept anyway, because `set_width` writes it and a field written by a transcribed statement
#: has to exist for that statement to be the statement. `options.py`'s ruling, applied for the
#: third time in this neighbourhood after `roi.default_group` and `roi.default_stroke_width`:
#: *writing the value ij1 writes is the row's job, and having a reader for it is the other
#: row's job* — except that here ij1 itself never grew the other row.
width_changed = False

#: `Line.java:615`'s local `int max = 500`, the width above which `set_width` starts asking
#: the front image how big it is. A module constant rather than a literal because the
#: two-stage clamp below is the only interesting thing in this file and a reader should be
#: able to see which number is ij1's.
DEFAULT_MAX_WIDTH = 500


def get_width():
    """`Line.getWidth()`, Line.java:605-607 — `return lineWidth`.

    ij1's own javadoc: *"Returns the default line width. Use getStrokeWidth() to get the
    width of a Line instance."* The distinction is the whole of why both exist — this is the
    width the **next** line selection will be drawn at, and `Roi.stroke_width` is the width a
    particular one already has.
    """
    return roi_module.line_width                                  # :606


def set_width(w):
    """`Line.setWidth(int)`, Line.java:613-626 — a clamp in two stages, and the second one
    asks the front image.

        if (w<1) w = 1;
        int max = 500;
        if (w>max) {
            ImagePlus imp2 = WindowManager.getCurrentImage();
            if (imp2!=null) {
                max = Math.max(max, imp2.getWidth());
                max = Math.max(max, imp2.getHeight());
            }
            if (w>max) w = max;
        }
        lineWidth = w;
        widthChanged = true;

    **The upper clamp is not a constant**, which is the one thing here a reader would guess
    wrong: 500 is only the floor of the ceiling. A 4096-wide image raises the cap to 4096, and
    with no image open at all the cap stays 500 — so the same call with the same argument
    answers differently depending on what is in front, and it does so without erroring. That
    is reachable from the widget this port has: `Image ▸ Adjust ▸ Line Width... ` offers 1..300
    through its slider (`LineWidthAdjuster.java:18`) but its text field parses any number.

    The lower clamp has no such subtlety: `w<1` becomes 1, so zero and negatives are one.
    """
    global width_changed

    if w < 1:                                                     # :614
        w = 1
    max_width = DEFAULT_MAX_WIDTH                                 # :615
    if w > max_width:                                             # :616
        from pyfiji.ij1.window_manager import WindowManager

        imp2 = WindowManager.current_image                        # :617
        if imp2 is not None:                                      # :618
            max_width = max(max_width, imp2.width)                # :619
            max_width = max(max_width, imp2.height)               # :620
        if w > max_width:                                         # :622
            w = max_width
    roi_module.line_width = w                                     # :624
    width_changed = True                                          # :625
