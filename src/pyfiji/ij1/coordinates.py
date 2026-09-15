"""TRANSCRIPTION — ij/plugin/Coordinates.java, `Image ▸ Adjust ▸ Coordinates...`.

187 lines, one row, and **the measured click is a round trip that lands exactly where it
started.** For [#316](https://github.com/aseeber/PyFiji/issues/316); findings in
`docs/wayfinder/adjust-rows.md`.

    Image ▸ Adjust ▸ Coordinates...    ij.plugin.Coordinates    IJ_Props.txt:129 adjust09

THE CELL IS `-` AND THAT IS A MEASUREMENT, NOT AN ABSENCE
==========================================================
`command-effects.tsv:163` records `OK` and an empty `after` on both specimens, 7 ms and
6 ms; `macro-fork.tsv:163` reads `no fork site`. An empty cell is the sweep saying *every
one of the twenty-nine produced keys held its value*, and for this row that is a strong
statement rather than a weak one: the class writes six fields of `Calibration` on the path
it takes, and each of the six is written back the value it was read from.

Both specimens are `roi=32,32,16,16`, uncalibrated (`img.cal=1,1,1,pixel,0,0,20`), and
17 and 16 slices deep. So:

* the selection's box is non-degenerate, which puts `mode` at `ROI_BOUNDS` (`:49`) and the
  title at *Selection Coordinates*;
* `getNSlices()` is above one, so `isStack` is true and the dialog grows *Front* and
  *Back* (`:67-70`) and a *Z_unit* field (`:78-79`);
* the six numeric defaults are `getX(32)=32`, `getX(48)=48`, `getY(32,h)=32`,
  `getY(48,h)=48`, `getZ(0)=0` and `getZ(nSlices)=nSlices` — every one of them the identity,
  because `pixelWidth`, `pixelHeight` and `pixelDepth` are 1 and the three origins are 0;
* `IJ.run` suppresses the dialog, so every `getNextNumber` and `getNextString` reads that
  default straight back.

Then `:111-120` recompute from those numbers: `pixelWidth = (48-32)/16 = 1`,
`pixelHeight = (48-32)/16 = 1`, `pixelDepth = (nSlices-0)/nSlices = 1`, and each origin is
`coordinate2offset(v, v, 1) = v - v/1 = 0`. **The arithmetic is not a no-op; its fixed point
is.** A transcription that dropped `:113`'s `bounds.x` term, or divided by `bounds.width`
where ij1 divides by `pixelWidth`, would still produce an empty cell on these two specimens
and would be wrong on the first calibrated image it met — which is why
`tests/test_adjust_rows.py` grades the six writes on a calibrated fixture as well as on the
reference's own.

**The two unit fields are the part the empty cell really does pin.** `Y_unit` and `Z_unit`
are seeded with the sentinel `"<same as x unit>"` whenever they match the default unit
(`:77`, `:79`), and `:130` and `:136` compare the answer against **both** the old unit and
that sentinel before calling a setter. Read the sentinel back and nothing is written. Get
that test wrong in either direction and `img.cal`'s unit field moves — from `pixel` to the
literal string `<same as x unit>` — which the cell would have reported.

THE HELP BUTTON IS BUILT AND ITS DOCUMENT IS AN `<html>` ONE
=============================================================
`:80`'s `addHelp(help)` is transcribed — `gd.add_help(HELP)` at the call site — and the
string at `:21-28` is an `<html>` document rather than a URL. `ij1/generic_dialog.py`'s
`add_help` keeps whatever it is given and `ui/` refuses the `<html>` arm of `showHelp` by
name, so what this row has is a Help button whose *press* is the thing that stops. The
measured arm never shows a dialog at all, so nothing here reaches either. **Said above the
heading below on purpose**: a bullet under that heading claiming something *is* transcribed
is the shape `tools/silent_arms.py` reads as an absence sentence that outlived its subject,
and it caught this one on the commit that landed the module.

WHAT IS NOT TRANSCRIBED
=======================
* **`:142-158`, the whole `Recorder` bracket.** `IJ.recording()` is false with no Recorder
  frame and `ij1/generic_dialog.py` rules the family out; `ij1/concatenator.py` measured
  `Recorder.scriptMode()` false on this desktop for the same reason. Both of ij1's arms
  here — `recordCall("imp.getCalibration().setXUnit(...)")` and
  `Recorder.record("Stack.setXUnit", ...)` — are below that guard, so the block is
  unreachable rather than missing.
* **`:140`'s `ImageWindow win = imp.getWindow()` is dead in ij1 too** — the local is
  assigned and never read, one statement before `imp.repaintWindow()`. Not transcribed,
  and named here so that a reader diffing the two files does not go looking for it.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog
from pyfiji.ij1.ij import IJ

#: `:30`, `private final static String SAME_AS_X = "<same as x unit>"`. The sentinel the Y
#: and Z unit fields carry when they agree with the default unit, and the string `:130` and
#: `:136` test the answer against before writing anything. It is *not* a valid unit: a
#: transcription that let it through would put those eleven characters in `img.cal`.
SAME_AS_X = "<same as x unit>"

#: `:31`, `private final static int IMAGE = 0, ROI_BOUNDS = 1, POINT = 2`. Which set of
#: coordinates the dialog is asking for, decided at `:44-52` by whether there is a selection
#: and whether its float box has any extent.
IMAGE = 0
ROI_BOUNDS = 1
POINT = 2

#: `:21-28`, the help document — one `<html>` string built by concatenation. Declared whole
#: because `add_help` stores it verbatim and a reader comparing a dialog against ij1's needs
#: the bytes, not a summary.
HELP = ("<html>"
        "<h1>Image&gt;Adjust&gt;Coordinates</h1>"
        "<font size=+1>"
        "This command allows the user to set the corner coordinates of<br>the selection "
        "bounds or the full image. This modifies the image<br>scale (<i>pixelWidth</i>, "
        "<i>pixelHeight</i>) and <i>xOrigin</i> and <i>yOrigin</i>. If a<br>single point "
        "is selected, the coordinates of the point can be<br>specified, which only "
        "sets <i>xOrigin</i> and <i>yOrigin</i>. The units for X<br>and Y can be also "
        "selected.<br> "
        "</font>")


def coordinate2offset(coordinate: float, pixel_pos: float, pixel_size: float) -> float:
    """coordinate2offset, Coordinates.java:183-185 — `pixelPos - coordinate/pixelSize`.

        // Calculates pixel offset from scaled coordinates of a point with given pixel position
        return pixelPos - coordinate/pixelSize;

    ij1's own comment is the specification. **It is not `getRawX`'s inverse**, which is the
    near miss worth recording: `Calibration.getRawX` is `x/pixelWidth + xOrigin` and this is
    `pixelPos - x/pixelWidth` — the same division with the *other* term, because what is
    being solved for here is the origin rather than the pixel. Swap them and every origin
    this class writes comes out with the wrong sign.

    A module function rather than a method, because it reads no field: ij1 makes it private
    on the instance and nothing about it is per-click.
    """
    return pixel_pos - coordinate / pixel_size                       # :184


class Coordinates:
    """Coordinates, Coordinates.java:19-187 — a `PlugIn` **and** a `DialogListener`.

    Two fields, `mode` and `isStack`, written by `run` before the dialog is built and read
    by `dialogItemChanged` afterwards. They are the whole of the state the two interfaces
    share, and they are why this is a class rather than a function: the listener has to know
    how many fields to consume, and the count depends on both.

    **The listener runs on the macro arm too, and it runs first.** `showDialog` under macro
    options calls `dispose()` and returns (`GenericDialog.java:1509-1512`), and `dispose`
    ends at `finalizeRecording`, which calls the **first** listener once with a null event
    (`:1577-1580`). So on the reference's own arm `dialogItemChanged` consumes all six
    numeric fields before `run:103` has read one, and `reset_counters` either side of it is
    what keeps the two readings from interleaving. A bad number therefore produces *two*
    `Macro Error` log lines for one field, which `tests/test_adjust_rows.py` §4 asserts.
    `ij.plugin.filter.MaximumFinder` is where that second call was found by measurement.

    `mode` is declared `= IMAGE` at `:32` and that initial value is **reachable**: a click
    with no selection leaves it alone (`:50-52` sets only `bounds`), and the title at `:53`
    reads *Image Coordinates*. Both of ADR 0014's specimens carry a rectangle, so the
    reference never measured that arm.
    """

    def __init__(self):
        """`:32-33`, the two field declarations.

        `mode = IMAGE` is an initialiser with a live arm; `isStack` is Java's default
        `false` and is overwritten by `run:43` on every path, so it exists here only so
        that a `dialogItemChanged` called before `run` reads a boolean rather than raising.
        """
        self.mode = IMAGE                                            # :32
        self.is_stack = False                                        # :33

    def run(self, arg):
        """Coordinates.run, Coordinates.java:35-159 — read six numbers, write six fields.

        `arg` is never read; `IJ_Props.txt:129` is a bare class name.

        **The mode is decided by the selection's *float* box and by nothing else.**
        `getFloatBounds` (`:45`) rather than `getBounds`, so a sub-pixel selection is
        measured at its own resolution; and the `POINT` test is `width==0 && height==0`
        (`:46`), which is an **and** — a horizontal line selection has zero height and a
        non-zero width and is therefore `ROI_BOUNDS`, asked for four corners it cannot
        distinguish. That is ij1's behaviour and `:112`'s division by `bounds.height` is
        where it shows: a zero-height box divides by zero and lands `pixelHeight` at
        infinity or NaN.

        **`getY` here is the two-argument overload** (`:59`, `:65-66`), so the Y fields
        honour `invertY` and the global *Invert Y Coordinates* measurement bit where the X
        fields cannot. The write-back at `:114` does **not** use its inverse — it calls
        `coordinate2offset` with the plain `pixelHeight` — so an inverted image's read and
        its write disagree by construction. Transcribed as written; ADR 0005 reproduces
        Fiji's defects.
        """
        imp = IJ.get_image()                                         # :36
        if imp is None:                                              # `get_image`'s divergence
            return
        image_height = imp.height                                    # :37
        cal = imp.calibration                                        # :38
        roi = imp.roi                                                # :39
        num_slices = imp.n_slices                                    # :41
        curr_slice = imp.current_slice                               # :42
        self.is_stack = num_slices > 1                               # :43
        if roi is not None:                                          # :44
            bounds = roi.float_bounds()                              # :45
            if bounds[2] == 0 and bounds[3] == 0:                    # :46
                self.mode = POINT                                    # :47
            else:
                self.mode = ROI_BOUNDS                               # :49
        else:                                                        # :50
            bounds = (0.0, 0.0, float(imp.width), float(imp.height))         # :51
        bx, by, bw, bh = bounds

        title = ("Image" if self.mode == IMAGE else "Selection") + " Coordinates"     # :53
        if self.mode == POINT:                                       # :54
            title = "Point Coordinates"                              # :55
        gd = generic_dialog.GenericDialog(title)                     # :56
        if self.mode == POINT:                                       # :57
            gd.add_numeric_field("X:", cal.get_x(bx), 2, 8, "")      # :58
            gd.add_numeric_field("Y:", cal.get_y_with_height(by, image_height), 2, 8, "")  # :59
            if self.is_stack:                                        # :60
                gd.add_numeric_field("Z:", cal.get_z(curr_slice - 1), 2, 8, "")        # :61
        else:                                                        # :62
            gd.add_numeric_field("Left:", cal.get_x(bx), 2, 8, "")   # :63
            gd.add_numeric_field("Right:", cal.get_x(bx + bw), 2, 8, "")               # :64
            gd.add_numeric_field(                                    # :65
                "Top:", cal.get_y_with_height(by, image_height), 2, 8, "")
            gd.add_numeric_field(                                    # :66
                "Bottom:", cal.get_y_with_height(by + bh, image_height), 2, 8, "")
            if self.is_stack:                                        # :67
                gd.add_numeric_field("Front:", cal.get_z(0), 2, 8, "")                 # :68
                gd.add_numeric_field("Back:", cal.get_z(num_slices), 2, 8, "")         # :69

        x_unit = cal.get_unit()                                      # :72
        y_unit = cal.get_y_unit()                                    # :73
        z_unit = cal.get_z_unit()                                    # :74
        x_unit_changed = y_unit_changed = z_unit_changed = False     # :75
        gd.add_string_field("X_unit:", x_unit, 18)                   # :76
        gd.add_string_field(                                         # :77
            "Y_unit:", SAME_AS_X if y_unit == x_unit else y_unit, 18)
        if self.is_stack:                                            # :78
            gd.add_string_field(                                     # :79
                "Z_unit:", SAME_AS_X if z_unit == x_unit else z_unit, 18)
        gd.add_help(HELP)                                            # :80
        gd.add_dialog_listener(self)                                 # :81
        gd.show_dialog()                                             # :82
        if gd.was_canceled:                                          # :83
            return                                                   # :84

        if self.mode == POINT:                                       # :85
            x = gd.get_next_number()                                 # :86
            y = gd.get_next_number()                                 # :87
            if gd.invalid_number:                                    # :88
                IJ.error("Invalid number")                           # :89
                return                                               # :90
            cal.x_origin = coordinate2offset(x, bx, cal.pixel_width)             # :92
            cal.y_origin = coordinate2offset(                        # :93
                y, by, -cal.pixel_height if cal.get_invert_y() else cal.pixel_height)
            if self.is_stack:                                        # :94
                z = gd.get_next_number()                             # :95
                if gd.invalid_number:                                # :96
                    IJ.error("Invalid number")                       # :97
                    return                                           # :98
                cal.z_origin = coordinate2offset(z, curr_slice - 1, cal.pixel_depth)   # :100
        else:                                                        # :102
            xl = gd.get_next_number()                                # :103
            xr = gd.get_next_number()                                # :104
            yt = gd.get_next_number()                                # :105
            yb = gd.get_next_number()                                # :106
            if gd.invalid_number:                                    # :107
                IJ.error("Invalid number")                           # :108
                return                                               # :109
            cal.pixel_width = (xr - xl) / bw                         # :111
            cal.pixel_height = (yb - yt) / bh                        # :112
            cal.x_origin = coordinate2offset(xl, bx, cal.pixel_width)            # :113
            cal.y_origin = coordinate2offset(yt, by, cal.pixel_height)           # :114
            cal.set_invert_y(cal.pixel_height < 0)                   # :115
            if self.is_stack:                                        # :116
                zf = gd.get_next_number()                            # :117
                zl = gd.get_next_number()                            # :118
                cal.pixel_depth = (zl - zf) / num_slices             # :119
                cal.z_origin = coordinate2offset(zf, 0, cal.pixel_depth)         # :120
            if cal.pixel_height < 0:                                 # :122
                cal.pixel_height = -cal.pixel_height                 # :123

        # **`:117-118` have no `invalidNumber` check and the four above them do.** A
        # non-numeric *Front* or *Back* reaches `:119` as NaN and lands in `pixelDepth`,
        # where the four corner fields would have been caught at `:107`. ij1's asymmetry,
        # kept.
        x_unit2 = gd.get_next_string()                               # :125
        x_unit_changed = x_unit2 != x_unit                           # :126
        if x_unit_changed:                                           # :127
            # `:128`'s `cal.setXUnit(xUnit2)` — and `setXUnit` **is** `setUnit`
            # (`Calibration.java:108-110`), which is why `get_x_unit` has no field of its
            # own. `set_unit` is that one method here.
            cal.set_unit(x_unit2)                                    # :128
        y_unit2 = gd.get_next_string()                               # :129
        y_unit_changed = y_unit2 != y_unit and y_unit2 != SAME_AS_X  # :130
        if y_unit_changed:                                           # :131
            cal.set_y_unit(y_unit2)                                  # :132
        z_unit2 = None                                               # :133
        if self.is_stack:                                            # :134
            z_unit2 = gd.get_next_string()                           # :135
            z_unit_changed = z_unit2 != z_unit and z_unit2 != SAME_AS_X          # :136
            if z_unit_changed:                                       # :137
                cal.set_z_unit(z_unit2)                              # :138
        # `:140`'s unread `ImageWindow win` is not transcribed — see the module docstring.
        imp.repaint_window()                                         # :141
        # `:142-158`, the `Recorder` bracket, is below an `IJ.recording()` PyFiji has no
        # recorder to make true. The three `*_changed` flags and `zUnit2` are what it would
        # have read; all four exist above anyway, because `:126`, `:130` and `:136` are also
        # the tests the three setters are guarded by. So the block's absence costs no
        # statement here — which is why it is named in the module docstring and nowhere else.

    def dialog_item_changed(self, gd, event) -> bool:
        """dialogItemChanged, Coordinates.java:161-180 — **it consumes, then it judges.**

            if (mode == POINT) {
                gd.getNextNumber(); gd.getNextNumber();
                if (isStack) gd.getNextNumber();
                return (!gd.invalidNumber());
            } else {
                double xl = ..., xr = ..., yt = ..., yb = ...;
                if (isStack) { double zf = ..., zl = ...;
                    return (!gd.invalidNumber() && (xr>xl) && (yt!=yb) && (zl>zf));
                } else
                    return (!gd.invalidNumber() && xr>xl && yt!=yb);
            }

        The two `getNextNumber` calls in the `POINT` arm have their results **thrown away**:
        what the arm needs is the side effect, because `invalidNumber` is a flag the reads
        set (`GenericDialog.java:1218-1220`). Written the same way here, with the discards
        explicit.

        **The three inequalities are not symmetric and that is the finding.** `xr>xl` and
        `zl>zf` are strict *orderings* — a right edge left of the left edge disables OK —
        but the vertical test is `yt!=yb`, which **allows a top below its bottom**. That is
        what makes a negative `pixelHeight` reachable at `run:112`, and therefore what
        `:115`'s `setInvertY` and `:122-123`'s absolute value exist to catch. Tighten this
        one test to match its neighbours and two later statements become dead.

        Returns `True` where ij1 returns `true`; `generic_dialog.notify_listeners` is the
        veto chain that reads it, and a `False` disables OK rather than raising.
        """
        if self.mode == POINT:                                       # :162
            gd.get_next_number()                                     # :163
            gd.get_next_number()                                     # :164
            if self.is_stack:                                        # :165
                gd.get_next_number()                                 # :166
            return not gd.invalid_number                             # :167
        xl = gd.get_next_number()                                    # :169
        xr = gd.get_next_number()                                    # :170
        yt = gd.get_next_number()                                    # :171
        yb = gd.get_next_number()                                    # :172
        if self.is_stack:                                            # :173
            zf = gd.get_next_number()                                # :174
            zl = gd.get_next_number()                                # :175
            return (not gd.invalid_number) and xr > xl and yt != yb and zl > zf   # :176
        return (not gd.invalid_number) and xr > xl and yt != yb      # :178


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. A bare class name in `IJ_Props.txt`, so the argument is
#: `""` and `run("")` is the live path.
MENU_ROWS = {
    "Coordinates...": "",                             # IJ_Props.txt:129 adjust09
}
MENU_COMMAND = Coordinates
