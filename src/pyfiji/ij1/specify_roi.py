"""TRANSCRIPTION — ij/plugin/SpecifyROI.java, `Edit ▸ Selection ▸ Specify...`.

225 lines, one row, and **its measured cell is empty because the dialog's defaults are the
selection that is already there**. For
[#314](https://github.com/aseeber/PyFiji/issues/314); findings in
`docs/wayfinder/selection-rows.md`.

    Edit ▸ Selection ▸ Specify...    ij.plugin.SpecifyROI    IJ_Props.txt:89 selection20

THE SILENT ROW IS NOT A ROW THAT DID NOTHING
=============================================
`docs/wayfinder/command-effects.tsv:120` is `OK` in 6 ms and 5 ms with **`-` in every
observable column on both specimens**, which is `command_survey --pane tier`'s `silent`
predicate and is what the generated ticket body called *"the one column saying this ticket
may be cheaper than its row count suggests"*. Read the cell and it is the opposite of
cheap: the row ran end to end and installed a **new** selection.

`run:50-57` seeds the four static fields from `imp.getRoi().getBounds()`, so with the
precondition's `32,32,16,16` rectangle in place the dialog opens offering 16, 16, 32, 32.
`dialogItemChanged` then reads those four numbers back and `drawRoi:147` builds
`new Roi(32, 32, 16, 16)` and sets it. A different object, the same four integers and the
same type — and `img.roi=0:32,32,16,16` is exactly what the observable prints either way.

**So the cell cannot tell a working row from a row that returned at its first statement**,
and that is the finding rather than a complaint: the evidence for this transcription is the
*absence* of every other term. `undo=` does not move, because `SpecifyROI` has neither call
— no `Undo.setup`, no `Roi.setPreviousRoi`, so neither `Edit ▸ Undo` nor `Restore
Selection` can reverse it. Of this ticket's four classes `RoiScaler` makes both calls and
`RoiEnlarger` makes the second; `ij.plugin.Straightener` makes neither either, and the
difference is that it moves no selection to put back. So the claim worth writing down is
the narrow one: **this is the only one of the four that changes a selection and arms
nothing to reverse it.** `slice=` does not move,
because `:218-219` sets the slice it read. `prefs=` does not move, because the four fields
are statics and nothing writes them to a file.

THE LISTENER RUNS ON THE MACRO ARM, AND THAT IS WHERE THE WHOLE ROW IS
======================================================================
`showDialog` acts only on **cancel** (`:119-124`). Everything the row does is in
`dialogItemChanged`, and under macro options `GenericDialog.showDialog` disposes without
showing (`GenericDialog.java:1509-1511`) — `dispose` then calls `finalizeRecording`
(`:1948`), which calls the **first** registered listener once with a `null` event
(`:1577-1580`). That one call is the row.

Four of that method's branches are `e!=null` and every one of them compares
`e.getSource()` against a widget. PyFiji has no live event at all —
`generic_dialog.notify_listeners` exists and nothing in `ui/` calls it — so the four are
refused by name at the first test rather than written as dead code. What runs is the
`e==null` path: read nine widgets, set the slice, draw the ROI.

THE FOUR CHECKBOXES ARE STATICS AND THE MACRO ARM FORCES THEM ALL FALSE
=======================================================================
`oval`, `square`, `centered` and `scaledUnits` are `private static boolean` (`:31-34`), and
`getNextBoolean` under macro options answers `isMatch(options, key+" ")` — false unless the
key is *present*, which no key of `path=<tmp>/o.tif` is
(`docs/wayfinder/the-macro-fork.md` §3). So the reference's click wrote `false` into four
statics, and `oval` is the one that can disagree with a click: `run:52` sets it from the
existing selection's type, so **a user with an oval selection gets *Oval* ticked and the
reference could not have**. That is #189's shape — a checkbox whose value goes into a
static outlives its own row — with the difference that all four of these statics are read
only by this class, so the blast radius is this row's next invocation and not the walk.

**`scaledUnits` is the one whose fork is invisible on this install anyway**: its checkbox
is added only under `cal.scaledOrOffset()` (`:111-115`), both ADR 0014 specimens are
uncalibrated, so the widget does not exist and `:163-164`'s read never runs. The static
keeps whatever it had, which on a fresh JVM is `false`.

TWO DIVISIONS ON ADJACENT LINES AND ONLY ONE OF THEM IS INTEGER
================================================================
`run:69-72`, the no-selection arm:

    width = imp.getWidth()/2;      // int / int  -> integer division
    height = imp.getHeight()/2;    // int / int  -> integer division
    xRoi = width/2;                // double / int -> double division
    yRoi = height/2;               // double / int -> double division

`width` and `height` are `double` **statics** being assigned from an `int` expression, so
Java evaluates `getWidth()/2` in integer arithmetic and widens the result. A 65-pixel-wide
image therefore gets a default width of 32 and an x of 16.0, where reading all four lines
as float arithmetic would give 32.5 and 16.25. `//` and `/` below are that difference,
and it is reachable: this arm runs whenever there is no selection and the previous values
do not fit.

NOT TRANSCRIBED, each named where it is: the four `e!=null` branches (`:171-206`) and the
`TextField.setText` writes they gate (`:208-216`); `IJ.isMacOSX()`'s `IJ.wait(50)` (`:152`),
which ADR 0001 pins false on the target install so the arm taken here is ij1's own on
Windows.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog, roi as roi_module
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.roi import OVAL, RECTANGLE

#: `:35` — the order `getNextNumber` reads the numeric fields in. Indices into the vector
#: `getNumericFields()` returns, which is why the `Slice:` field ij1 adds at `:107` sits
#: *after* all four: an index that counted it would be off by one on a stack and right on a
#: single image, which is the shape a test on one specimen cannot see.
WIDTH, HEIGHT, X_ROI, Y_ROI = 0, 1, 2, 3

#: `:36` — the order the checkboxes go in. `SCALED_UNITS` exists only on a calibrated image
#: (`:111`), so index 3 is a position that may not be occupied.
OVAL_CB, SQUARE, CENTERED, SCALED_UNITS = 0, 1, 2, 3

#: `:30-34` — six `private static` fields, and they are the whole of this dialog's memory.
#: Module globals for the same reason `roi_scaler.default_x_scale` is one: ij1's are statics,
#: they survive switching windows, and a per-instance copy would give a second click a dialog
#: ij1 would not have opened. See the module docstring for which of them the macro arm
#: forces and which a click can move.
width = 0.0
height = 0.0
x_roi = 0.0
y_roi = 0.0
oval = False
square = False
centered = False
scaled_units = False


def draw_roi(imp):
    """drawRoi, SpecifyROI.java:127-149 — **the whole of what this row does.**

        double xPxl = xRoi, yPxl = yRoi;
        if (centered) { xPxl -= width/2; yPxl -= height/2; }
        double widthPxl = width, heightPxl = height;
        if (scaledUnits && cal.scaledOrOffset()) {
            xPxl = cal.getRawX(xPxl); yPxl = cal.getRawY(yPxl);
            widthPxl /= cal.pixelWidth; heightPxl /= cal.pixelHeight;
        }
        Roi roi = oval ? new OvalRoi(xPxl,yPxl,widthPxl,heightPxl) : new Roi(...);
        imp.setRoi(roi);

    A module function rather than a method because it reads the statics and nothing else of
    the instance; ij1's is an instance method only so that it can reach `imp`.

    **The `double` constructors, not the `int` ones** — `Roi(double,double,double,double)`
    truncates the origin and *ceilings* the size (`roi.of_doubles`), so a specified width of
    16.2 becomes a 17-pixel box whose `bounds` still says 16.2. That is `of_doubles`' own
    account and it is what makes the scaled-units arm produce a sub-pixel selection where
    the pixel arm produces a plain one: 16.0 ceilings to 16 and the two agree.

    **The centred shift uses the *scaled* width**, before the conversion below it, which is
    the one ordering in this method a reader would get wrong: with *Scaled units* and
    *Centered* both on, `xRoi` is a physical coordinate and `width/2` is a physical
    half-width, so subtracting one from the other is coherent — and doing the conversion
    first would subtract pixels from millimetres.
    """
    x_pxl = x_roi                                                # :128
    y_pxl = y_roi                                                # :129
    if centered:                                                 # :130
        x_pxl -= width / 2                                       # :131
        y_pxl -= height / 2                                      # :132
    width_pxl = width                                            # :134
    height_pxl = height                                          # :135
    cal = imp.calibration                                        # :136
    if scaled_units and cal.scaled_or_offset():                  # :137
        x_pxl = cal.get_raw_x(x_pxl)                             # :138
        y_pxl = cal.get_raw_y(y_pxl)                             # :139
        width_pxl /= cal.pixel_width                             # :140
        height_pxl /= cal.pixel_height                           # :141
    roi = roi_module.of_doubles(x_pxl, y_pxl, width_pxl, height_pxl)   # :145, :147
    if oval:                                                     # :144
        # `new OvalRoi(double,double,double,double)` is `super(x,y,width,height)` and then
        # `type = OVAL` — two statements, `OvalRoi.java:19-22` — and ADR 0007's `Roi`
        # carries the type where ij1 carries the class, so the two arms of `:144-147` differ
        # by this assignment and by nothing else. Written as the assignment ij1 writes.
        roi.type = OVAL
    imp.roi = roi                                                # :148


class SpecifyROI:
    """SpecifyROI, SpecifyROI.java:29-225 — a `PlugIn` **and** a `DialogListener`.

    ij1's javadoc names three authors and two rewrites, and the second one is visible in the
    code: *"correctly handling existing oval ROIs, the case that 'Centered' is already
    selected when the plugin starts, and always restoring the original ROI when the dialog
    is cancelled"*. All three are `run`'s seeding block and `showDialog`'s cancel arm, which
    is why those are the two places this transcription spends its comments.
    """

    def __init__(self):
        self.imp = None                                          # :39
        self.i_slice = 0                                         # :37
        self.stack_size = 0                                      # :41
        #: `:38` — `bAbort` is declared and **never read or written anywhere in the class**.
        #: Kept so the field list matches, and named here so a reader does not go looking
        #: for the abort path it implies.
        self.b_abort = False
        #: `:40` — `fields` is assigned at `:116` and never read: `dialogItemChanged` calls
        #: `gd.getNumericFields()` again at `:168` rather than using it. A second spelling of
        #: one thing, ij1's, and transcribed because the assignment is a statement the row
        #: executes.
        self.fields = None
        self.checkboxes = None

    def run(self, arg):
        """SpecifyROI.run, SpecifyROI.java:43-76 — seed the statics, then hand over.

        `okToDeleteRoi` at `:45` is asked **before** anything is read, and unlike
        `ij.plugin.RoiScaler.run:24` it is not gated on `IJ.isMacro()` — so a scripted
        *Specify* asks where a scripted *Scale* does not. Two rows of one submenu, opposite
        answers, and `image_plus.ok_to_delete_roi` refuses the prompt for both.

        **The seeding block reads the selection and the `centered` static together**, which
        is the javadoc's second rewrite: `:64-67` adds half the width and half the height to
        the coordinates *if the static says centred*, so a second click after a centred one
        offers the box's middle rather than its corner. The first click of a session cannot
        reach it, because `centered` starts false.

        `:58-63`'s scaled arm converts the bounds into physical units before the centring,
        which is `drawRoi`'s ordering in reverse and agrees with it.
        """
        global width, height, x_roi, y_roi, oval

        self.imp = IJ.get_image()                                # :44
        if not self.imp.ok_to_delete_roi():                      # :45-46
            return
        self.stack_size = self.imp.stack_size()                  # :47
        roi = self.imp.roi                                       # :48
        cal = self.imp.calibration                               # :49
        if roi is not None:                                      # :50
            # `:51` recomputes `roi!=null` inside a branch that already knows it — ij1's,
            # left as written.
            rect_or_oval = roi.type in (RECTANGLE, OVAL)         # :51
            oval = rect_or_oval and roi.type == OVAL             # :52
            r = roi.bounds_rect()                                # :53
            width = r[2]                                         # :54
            height = r[3]                                        # :55
            x_roi = r[0]                                         # :56
            y_roi = r[1]                                         # :57
            if scaled_units and cal.scaled_or_offset():          # :58
                x_roi = cal.get_x(x_roi)                         # :59
                y_roi = cal.get_y(y_roi)                         # :60
                width = width * cal.pixel_width                  # :61
                height = height * cal.pixel_height               # :62
            if centered:                                         # :64
                x_roi += width / 2.0                             # :65
                y_roi += height / 2.0                            # :66
        elif not self.valid_dialog_values():                     # :68
            # `:69-70` are **integer** divisions and `:71-72` are not — see the module
            # docstring. `imp.width` is an int and `width` is a float from here on.
            width = self.imp.width // 2                          # :69
            height = self.imp.height // 2                        # :70
            x_roi = width / 2                                    # :71
            y_roi = height / 2                                   # :72
        self.i_slice = self.imp.current_slice                    # :74
        self.show_dialog()                                       # :75

    def valid_dialog_values(self) -> bool:
        """validDialogValues, SpecifyROI.java:78-86 — *do the remembered numbers still fit?*

            if (width/pw<1 || height/ph<1) return false;
            if (xRoi/pw>imp.getWidth() || yRoi/ph>imp.getHeight()) return false;

        **The first click of a session always answers false**, because all four statics
        start at 0.0 and `0/1 < 1`. So the no-selection arm above is not an edge case: it is
        what a fresh Fiji does the first time this row is clicked with nothing selected.

        The divisions are by `pixelWidth`/`pixelHeight` **unconditionally**, with no
        `scaledUnits` test — so on a calibrated image whose statics hold *pixel* values the
        test divides pixels by a pixel size and can reject a box that fits. ij1's, and
        reproduced: the consequence is a set of defaults, not a wrong selection.
        """
        cal = self.imp.calibration                               # :79
        pw, ph = cal.pixel_width, cal.pixel_height               # :80
        if width / pw < 1 or height / ph < 1:                    # :81-82
            return False
        if x_roi / pw > self.imp.width or y_roi / ph > self.imp.height:   # :83-84
            return False
        return True                                              # :85

    def show_dialog(self):
        """showDialog, SpecifyROI.java:93-125 — nine widgets, and it acts only on cancel.

        **`drawRoi` at `:99-100` is the row's other door into the image**, and it runs
        *before* the dialog exists: with no selection, `Specify` puts one on the image the
        moment it opens, so a user who then cancels gets `:120-121`'s `deleteRoi` to take it
        away again. With a selection, `:122-123` puts the original back — the javadoc's
        third rewrite, *"**ALWAYS** restore initial ROI when cancelled"*, capitals ij1's.

        The reference took neither: `wasCanceled` is false on the macro arm, so this method
        contributes nothing to the measured cell and every visible effect is the listener's.

        `digits` is 0 unless *Scaled units* is on **and** the image is calibrated (`:95-97`),
        so all four fields show integers here and `IJ.d2s(16.0, 0)` writes `"16"` —
        which is what makes `getNextNumber`'s unchanged-text shortcut hand back `16.0`
        exactly rather than re-parsing.
        """
        cal = self.imp.calibration                               # :94
        digits = 0                                               # :95
        if scaled_units and cal.scaled_or_offset():              # :96
            digits = 2                                           # :97
        roi = self.imp.roi                                       # :98
        if roi is None:                                          # :99
            draw_roi(self.imp)                                   # :100
        gd = generic_dialog.GenericDialog("Specify")             # :101
        gd.add_numeric_field("Width:", width, digits)            # :102
        gd.add_numeric_field("Height:", height, digits)          # :103
        gd.add_numeric_field("X coordinate:", x_roi, digits)     # :104
        gd.add_numeric_field("Y coordinate:", y_roi, digits)     # :105
        if self.stack_size > 1:                                  # :106
            gd.add_numeric_field("Slice:", self.i_slice, 0)      # :107
        gd.add_checkbox("Oval", oval)                            # :108
        gd.add_checkbox("Constrain square/circle", square)       # :109
        gd.add_checkbox("Centered", centered)                    # :110
        if cal.scaled_or_offset():                               # :111
            units_match = cal.get_x_unit() == cal.get_y_unit()   # :112
            units = (cal.get_units() if units_match              # :113
                     else f"{cal.get_x_unit()} x {cal.get_y_unit()}")
            gd.add_checkbox(f"Scaled units ({units})", scaled_units)   # :114
        self.fields = gd.get_numeric_fields()                    # :116
        gd.add_dialog_listener(self)                             # :117
        gd.show_dialog()                                         # :118
        if gd.was_canceled:                                      # :119
            if roi is None:                                      # :120
                self.imp.delete_roi()                            # :121
            else:                                                # :122
                self.imp.roi = roi                               # :123

    def dialog_item_changed(self, gd, event):
        """dialogItemChanged, SpecifyROI.java:151-223 — **and the macro arm runs all of it.**

        Nine reads in declaration order, one veto, four live branches, and a draw. Under the
        reference's door the event is `None`, so the four branches are skipped and the last
        line runs: `if (!newWidth && !newHeight && !newXY) drawRoi();` — ij1's own comment
        says *"don't draw if an update will come immediately"*, meaning a branch that
        rewrote a field will trigger a second listener call. With no event there is no
        update coming, so the draw happens here.

        **The veto at `:165-166` is `gd.invalidNumber() || width<=0 || height<=0`** and it
        returns *before* the fields are re-read, so a listener that vetoes has still written
        four statics. That is not a defect to fix: it is what lets the *next* call see the
        numbers the user typed.

        `imp.setSlice` at `:219` is guarded by `iSlice>0 && iSlice<=stackSize` and by
        `stackSize>1`, so a single-image click never touches the slice and the reference's
        17-slice stack is set to the slice it was already on. `slice=` unmoved in the
        committed cell is that guard, not an absence.
        """
        global width, height, x_roi, y_roi, oval, square, centered, scaled_units

        if IJ.is_mac_osx():                                      # :152
            IJ.wait(50)
        cal = self.imp.calibration                               # :153
        width = gd.get_next_number()                             # :154
        height = gd.get_next_number()                            # :155
        x_roi = gd.get_next_number()                             # :156
        y_roi = gd.get_next_number()                             # :157
        if self.stack_size > 1:                                  # :158
            self.i_slice = int(gd.get_next_number())             # :159
        oval = gd.get_next_boolean()                             # :160
        square = gd.get_next_boolean()                           # :161
        centered = gd.get_next_boolean()                         # :162
        if cal.scaled_or_offset():                               # :163
            scaled_units = gd.get_next_boolean()                 # :164
        if gd.invalid_number or width <= 0 or height <= 0:       # :165
            return False                                         # :166
        num_fields = gd.get_numeric_fields()                     # :168
        self.checkboxes = gd.get_checkboxes()                    # :169
        new_width = new_height = new_xy = False                  # :170
        source = generic_dialog.event_source(event)
        if event is not None and source is self.checkboxes[SQUARE] and square:  # :171
            width = 0.5 * (width + height)                       # :172
            height = width                                       # :173
            new_width = True                                     # :174
            new_height = True                                    # :175
        if event is not None and source is self.checkboxes[CENTERED]:    # :177
            shift_by = 0.5 if centered else -0.5                 # :178
            x_roi += shift_by * width                            # :179
            y_roi += shift_by * height                           # :180
            new_xy = True                                        # :181
        if square and width != height and event is not None:     # :183
            if source is num_fields[WIDTH]:                      # :184
                height = width                                   # :185
                new_height = True                                # :186
            elif source is num_fields[HEIGHT]:                   # :187
                width = height                                   # :188
                new_width = True                                 # :189
        if (event is not None and cal.scaled_or_offset()         # :192
                and source is self.checkboxes[SCALED_UNITS]):
            if scaled_units:                                     # :194
                width *= cal.pixel_width                         # :195
                height *= cal.pixel_width                        # :196
                x_roi = cal.get_x(x_roi)                         # :197
                y_roi = cal.get_y(y_roi)                         # :198
            else:                                                # :199
                width /= cal.pixel_width                         # :200
                height /= cal.pixel_width                        # :201
                x_roi = cal.get_raw_x(x_roi)                     # :202
                y_roi = cal.get_raw_y(y_roi)                     # :203
            new_width = new_height = new_xy = True               # :205
        digits = 2 if (scaled_units or int(width) != width) else 0        # :207
        if new_width:                                            # :208
            num_fields[WIDTH].text = d2s(width, digits)          # :209
        if new_height:                                           # :210
            num_fields[HEIGHT].text = d2s(height, digits)        # :211
        digits = 2 if (scaled_units or int(x_roi) != x_roi       # :212
                       or int(y_roi) != y_roi) else 0
        if new_xy:                                               # :213
            num_fields[X_ROI].text = d2s(x_roi, digits)          # :214
            num_fields[Y_ROI].text = d2s(y_roi, digits)          # :215
        if self.stack_size > 1 and 0 < self.i_slice <= self.stack_size:   # :218
            self.imp.set_slice(self.i_slice)                     # :219
        if not new_width and not new_height and not new_xy:      # :220
            draw_roi(self.imp)                                   # :221
        return True                                              # :222


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. **No `BUILT_LABELS`**, which `executer.is_built`'s
#: `label not in rows` fallthrough makes right for a one-label module: the click
#: `command-effects.tsv:120` recorded completes here, which is `gel_analyzer.BUILT_LABELS`'
#: rule for what makes a label built.
MENU_ROWS = {"Specify...": ""}                    # IJ_Props.txt:89 selection20
MENU_COMMAND = SpecifyROI
