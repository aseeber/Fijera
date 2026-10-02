"""TRANSCRIPTION — ij/plugin/XY_Reader.java, `File > Import > XY Coordinates... `.

58 lines, one row, and **the first 5 of them are `ij.plugin.TextReader`'s** — so this row
and `Text Image... ` are one reader wearing two labels, which is why
[#331](https://github.com/aseeber/PyFiji/issues/331) took both in one ticket and
`text_reader.py` is where the walk lives.

THE CELL IS THE WHOLE OF WHAT THIS ROW DOES, AND IT IS SOMEBODY ELSE'S MESSAGE
=============================================================================
`docs/wayfinder/command-effects.tsv:59` is **byte-identical** to `Text Image... `'s
(`:51`) on both specimens:

    outcome=OK   wins=Results>Results|Log
    log=none>Text Reader: Line 2 is not the same length as the first line.

`Text Reader`, not `XY Reader` — because `tr.open()` (`:18`) does the dialog, the read and
the `IJ.error`, and this class's own three messages are all past the `ip==null` return at
`:19-20`. Two rows, one guard, one recorded string, and this one contributes nothing to it.

It is also the only row of the seven that `docs/wayfinder/macro-fork.tsv:59` marks
**`no fork site`**: the class opens no dialog of its own and reads no checkbox, so the
reference arm and the click arm are the same arm. Every other row in this submenu is *one
arm of two*.

WHAT IS TRANSCRIBED PAST THE CELL, AND WHERE IT STOPS
=====================================================
`:21-41` is arithmetic over the two columns and it is here in full — the shape guard, the
integer test, the perimeter sum and the type choice — because it is readable, testable and
`File ▸ Save As ▸ XY Coordinates...` is the row that writes the files it reads.

**One arm past it refuses**, and it took [#509](https://github.com/aseeber/PyFiji/issues/509)
to find that the other never needed to. The entry that left said:

> `:24`, `IJ.showMessage("XY Reader", "Two column text file required")` — a modal message
> box. `IJ.show_message_with_cancel` exists and this is not it: ij1's one-button
> `MessageDialog` is a different window, and the mechanism is `command_survey`'s
> *a modal message box*, which two `Edit ▸ Options` rows already name.

Every sentence of that is true about `ij.gui.MessageDialog` and none of it is true about
`IJ.showMessage`, which is what `:24` calls: the method's `ij==null` arm is
`System.out.println(msg)` (`IJ.java:816-817`). It is also the module in this ticket's sweep
whose refusal had drifted furthest from its subject — the citation it gave, `IJ.java:1478-
1487`, is not `showMessage` at any version this repo pins, and nothing could have caught that
because a refusal's citation is prose. So `:24` is now a notice and a `return`, and what is
left is:

* `:45` and `:47`, `new PolygonRoi(...)`. `roi.Roi` carries the polygon family's vertices as
  **integer** tuples and derives `x/y/width/height` from them, which is
  `PolygonRoi.java:570-575`'s int branch — but the constructor is what applies it, along
  with the relative-vertex rewrite at `:576-578` and the degenerate-shape guard at
  `:588-591` that deletes the selection instead of setting it. Neither is transcribed, and
  the float branch (`:557-568`, `FloatPolygon.getFloatBounds`) has no store here at all. A
  row whose cell stops 25 lines earlier is not the ticket that should be inventing that.

So this module's `run` reproduces the committed cell exactly and refuses past it by name,
which is `folder_opener.run`'s shape for the three options its own cell never reaches.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import roi as roi_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.text_reader import TextReader

#: `IJ.showMessage("XY Reader", ...)`, `:24` — the title and the body. Declared **before** the
#: arm could use them, for `thread_lister.WINDOW_TITLE`'s reason: a later reader finding them
#: absent could not tell a reading from an oversight. As of
#: [#509](https://github.com/aseeber/PyFiji/issues/509) the arm passes them to
#: `IJ.show_message`, so the habit paid for itself — the literals were already right and the
#: landing was one statement.
MESSAGE_TITLE = "XY Reader"
MESSAGE_BODY = "Two column text file required"

#: `:43`'s threshold. A mean segment length over 10 pixels reads as a hand-drawn polygon and
#: anything tighter as a freehand trace — ij1's own guess, and the divisor is `x.length`
#: rather than the number of *segments*, so the mean is over one more term than there are
#: gaps. Kept as written; a corrected divisor would change which type a file opens as.
MEAN_SEGMENT_THRESHOLD = 10


def read_columns(ip):
    """`:27-41` — `(xs, ys, all_integers, length)` off a two-column float plane.

        for (int i=0; i<height; i++) {
            x[i] = ip.getf(0, i);
            y[i] = ip.getf(1, i);
            if ((int)x[i]!=x[i] || (int)y[i]!=y[i]) allIntegers = false;
            if (i>0) { dx = x[i]-x[i-1]; dy = y[i]-y[i-1]; length += sqrt(dx*dx+dy*dy); }
        }

    `ip.getf(0, i)` is column 0 of row `i`, so the arrays are the file's two columns and
    `height` is its row count — a plane this module never transposes.

    **`(int)x[i]!=x[i]` is a truncation and not a round**, so `2.0` is integral and `-0.5`
    is not; a single non-integral coordinate in either column turns the whole file's ROI
    into the float branch. And `length` is the polyline's perimeter *without* the closing
    segment, because the loop starts at `i>0` and never joins the last point to the first.
    """
    height = ip.shape[0]
    xs = [float(ip[i, 0]) for i in range(height)]             # :32
    ys = [float(ip[i, 1]) for i in range(height)]             # :33
    all_integers = True                                       # :29
    length = 0.0                                              # :30
    for i in range(height):
        if int(xs[i]) != xs[i] or int(ys[i]) != ys[i]:         # :34
            all_integers = False                              # :35
        if i > 0:                                             # :36
            dx = xs[i] - xs[i - 1]                            # :37
            dy = ys[i] - ys[i - 1]                            # :38
            length += math.sqrt(dx * dx + dy * dy)            # :39
    return xs, ys, all_integers, length


def roi_type(length, n_points):
    """`:43` — `Roi.POLYGON` for a mean segment over 10 pixels, else `Roi.FREEROI`.

        int type = length/x.length>10?Roi.POLYGON:Roi.FREEROI;

    A strict `>`, so exactly 10 is a freehand ROI. `n_points` is the *point* count, which is
    `MEAN_SEGMENT_THRESHOLD`'s note.
    """
    return (roi_module.POLYGON if length / n_points > MEAN_SEGMENT_THRESHOLD
            else roi_module.FREEROI)


def to_int_r(values):
    """Roi.toIntR, Roi.java:2507-2513 — `(int)Math.floor(v+0.5)` over an array.

    **Not `round`.** `Math.floor(v+0.5)` takes `-0.5` to `0` where Java's `Math.round` also
    gives `0` but Python's `round` gives `0` by banker's rounding and `round(0.5)` gives
    `0` where this gives `1`. The half-up-toward-positive-infinity rule is the one ij1
    applies to every coordinate it stores, and `:44-45` reaches it only for a file whose
    columns were already integral — so on the live path it is the identity, and it is
    transcribed for the path where it is not.
    """
    return tuple(int(math.floor(v + 0.5)) for v in values)


class XY_Reader:                                              # noqa: N801 — ij1's own name
    """XY_Reader, XY_Reader.java:14-58. `PlugIn`, one row, no state.

    The class name keeps ij1's underscore because that is what `IJ_Props.txt` names
    (`import12`) and what a citation has to be greppable as.
    """

    def run(self, arg):
        """run(String), XY_Reader.java:16-56.

        `arg` is ignored on both sides — the props entry is a bare class name. The dialog,
        the read and the error are all `TextReader`'s; see the module docstring for what
        that means for this row's recorded cell.
        """
        tr = TextReader()                                     # :17
        ip = tr.open()                                        # :18
        if ip is None:                                        # :19
            return                                            # :20
        height, width = ip.shape                              # :21-22
        if width != 2 or height < 3:                           # :23
            IJ.show_message(MESSAGE_TITLE, MESSAGE_BODY)       # :24
            return                                             # :25
        xs, ys, all_integers, length = read_columns(ip)        # :27-41
        kind = roi_type(length, len(xs))                       # :43
        vertices = (to_int_r(xs), to_int_r(ys)) if all_integers else (xs, ys)   # :44-47
        raise NotTranscribed(
            f"XY_Reader:{45 if all_integers else 47} builds the selection with "
            f"new PolygonRoi({'int[], int[]' if all_integers else 'float[], float[]'}, "
            f"{len(vertices[0])}, {kind}), whose constructor derives the bounding box from "
            "the vertices and rewrites them relative to it (PolygonRoi.java:570-578) and "
            "deletes the selection instead of setting it when the shape is degenerate "
            "(:588-591). ij1/roi.Roi holds the vertices and not that constructor, and for "
            "the float branch it has no store for them at all")


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — **trailing space included**, `IJ_Props.txt`'s own
#: spelling of `import12`.
MENU_ROWS = {
    "XY Coordinates... ": "",                                 # IJ_Props.txt import12
}
MENU_COMMAND = XY_Reader
