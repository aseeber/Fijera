"""TRANSCRIPTION — ij/plugin/CircularRoiMaker.java, and `Process ▸ FFT ▸ Make Circular
Selection...`.

Eighty-three lines of ij1, five methods, one static — and the row stops at a scrollbar it
reaches **one statement after it has already replaced the selection**. For
[#355](https://github.com/aseeber/PyFiji/issues/355); findings in
`docs/wayfinder/circular-roi-maker-rows.md`.

    run(arg)                  two int divisions, a static, two clamps          :15-32
    showDialog()              drawRoi, the slider, and where the row stops     :34-47
    dialogItemChanged(gd, e)  one read, one veto, one draw                     :49-55
    drawRoi()                 `new OvalRoi(x, y, r*2, r*2)` and `setRoi`       :57-63
    showRadius()              a status line with four arms and one literal     :65-81

THE REFUSAL WAS THE SECOND STATEMENT OF THE DIALOG AND THE FIRST ONE CHANGED THE IMAGE
======================================================================================

~~*"`showDialog:38` is `gd.addSlider("Radius:", 0, imp.getWidth()/2, radius)`, and
`generic_dialog`'s `add_slider` is a named absence … So this is a `NeedsMechanism` row on
`GenericDialog.addSlider`."*~~ — true from
[#355](https://github.com/aseeber/PyFiji/issues/355) until
[#545](https://github.com/aseeber/PyFiji/issues/545) measured the peer and built the
method. **This row runs**, and `MENU_ROWS` below is where that is declared.

**The asymmetry the rest of this section is about is what the landing closes, and it is
worth keeping because it was the sharpest argument for building the class under a
refusal.** `showDialog:36` is an unguarded `drawRoi()`, which calls `imp.setRoi` — so ij1
threw away whatever selection was on the image *before* it asked for the widget PyFiji did
not have, and `:41-46`'s cancel arm exists precisely to put it back. A `MENU_GAPS` row
answers before `Executer` builds the class, so PyFiji's refusal was a no-op where ij1's
same point was not: the port was **kinder than ij1** on this row for 190 tickets, which is
a divergence in the user's favour and still a divergence. Both statements run now and in
ij1's order, so the cancel arm is reachable and the asymmetry is gone. It is recorded
rather than deleted because *a refusal that lands between two statements inherits neither*
is the general form, and this is the only measured instance of it in the tree.

`ij.plugin.SpecifyROI` is the near miss and one word is the difference: its `drawRoi` at
`SpecifyROI.java:99-100` is guarded by `roi==null`, so *Specify* only draws when there is
nothing to lose. This one is not guarded at all.

AND THE STATE IT LEAVES IS THE ONE A RUNNING FIJI RECORDED, ON BOTH SPECIMENS
=============================================================================

`docs/wayfinder/command-effects.tsv:324` is this row driven by a real Fiji:

    specimen a   64x64 8-bit     img.roi=0:32,32,16,16>1:16,16,32,32:71889522
    specimen b   96x64 16-bit    img.roi=1:24,8,48,48:b164b938

Both are `drawRoi`'s answer at `:36`, *before* the slider — because under macro options the
listener's second `drawRoi` (`:53`) redraws the same circle: `getNextNumber` with no
`radius` key returns the slider's own printed text, which is the radius `run` computed. So
the selection PyFiji leaves at the moment it refuses is byte for byte the selection ij1
leaves when the row completes. `tests/test_circular_roi_maker.py` asserts both cells.

TWO INTEGER DIVISIONS PUT THE CIRCLE OFF CENTRE AND THE SUBMENU HIDES IT
========================================================================

`:20-23`, with `xcenter`, `ycenter` and `radius` all declared `double` (`:10`):

    xcenter = width/2;                                      // int/int, widened
    ycenter = height/2;
    radius = !macro&&saveRadius!=0.0 ? saveRadius : width/4; // int/int on the else arm

Seven `int/int` divisions over four distinct expressions, every one of them widened into a
`double` — `specify_roi`'s `TWO DIVISIONS ON ADJACENT LINES` one submenu over, at more than
three times the density. On a 101x51 image the centre is
`(50.0, 25.0)` where the image's is `(50.5, 25.5)`, `width/4` is 25 rather than 25.25, and
the measured box is `25,0,50,50`: a circle that touches the top edge and stops a pixel
short of the bottom. **It is invisible on the images this row exists for** — a power
spectrum is `2^n` on a side, so every one of these divisions is exact — and it is not
gated on one: `run:16` is `IJ.getImage()` and takes whatever is in front.

`:24-27` clamps twice, `width/2` then `height/2`, both integer divisions again. The
*height* clamp fires on any image wider than twice its height (64x20 gives radius 10 where
`width/4` asked for 16, measured). **The width clamp cannot fire on the first click of a
session**: `width/4 > width/2` is false for every non-negative width, so `:24-25` is
reachable only through `saveRadius` — see below.

THE STATIC IS WALLED OFF FROM MACROS BY TWO STATEMENTS AND CANCEL DOES NOT REACH IT
===================================================================================

`saveRadius` is the class's one `private static double` (`:9`). `:23` reads it only when
`Macro.getOptions()` is null and `:30` writes it only then, so **a scripted click can
neither see nor move the radius a hand-driven one left behind** — `roi_scaler`'s gating is
the same intent spelled with `IJ.macroRunning()` and `rotator`'s statics are the class that
does the opposite. `docs/wayfinder/macro-fork.tsv:324` recorded this fork as
`structural:get-options@CircularRoiMaker.run:22` with both arms `unread` and the verdict
*needs a reading*; §4 of the rows doc is that reading, and the short form is that the two
arms of `:23` agree on the **first** click of a session and on no later one, because
`saveRadius` starts at `0.0` and `saveRadius!=0.0` is the ternary's other conjunct.

**`:30` is below `showDialog()` and outside every guard it has**, so a user who drags the
slider and then presses *Cancel* gets the old selection back (`:44-45`) and the new radius
kept. The dialog's cancel arm restores the image and not the memory.

WHAT IS MEASURED AND WHAT COULD NOT BE
=======================================

`docs/wayfinder/circular-roi-maker-reference.tsv` is ij1 answering under `jjs` with no Fiji
running — `tools/circular_roi_maker_reference.js`, driven by
`tools/circular_roi_maker_survey.py --measure` and diffed by `--compare`. It carries the
whole of `run` and `drawRoi` (the three fields read back by reflection, the selection, the
static after the call), the **first measurement anywhere in this tree of `addSlider`'s
four-argument overload** (`GenericDialog.java:869-882`, whose rule `slider_parameters`
has transcribed since [#307](https://github.com/aseeber/PyFiji/issues/307) with no caller),
and every term of `showRadius`' string.

Two things it does not carry, both named in the rows doc §6:

* **the `!macro` arm of `:23`.** Reaching it means `Macro.getOptions()==null`, and a
  `GenericDialog` with no options *shows* (`GenericDialog.java:1509-1512`) — which is the
  `desktop` lock. The arithmetic on that arm is nothing but the clamps at `:24-27`, and
  those are measured through the other arm; the branch is not.
* **the status string as `IJ.showStatus` receives it.** `IJ.java:462-464` hands `s` to the
  `ij.ImageJ` instance and keeps no copy, and there is no instance without a main window.
  The reference measures every *term* — `cal.getUnits()`, `cal.scaled()`, and each
  `IJ.d2s` — and the concatenation is graded against the Java source text instead.

NOT TRANSCRIBED
===============

Nothing. Every statement of all five methods is here, and the only `raise` is
`generic_dialog.add_slider`'s own at `:38`.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog, macro, roi as roi_module
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.roi import OVAL

#: `:9` — `private static double saveRadius`, the class's whole memory, and a module global
#: for `specify_roi`'s reason: ij1's is a static, it survives switching windows, and a
#: per-instance copy would give a second click a dialog ij1 would not have opened. Read at
#: `:23` and written at `:30`, both under `!macro`, so the macro arm can neither see it nor
#: move it. `0.0` is the initialiser and is load-bearing: `saveRadius!=0.0` is what makes
#: the first click of a session take `width/4`.
save_radius = 0.0

#: `:37` — the dialog's title. One word apart from the row's label, which is ij1's habit and
#: not a slip: `Make Circular Selection...` opens a window called `Circular ROI`.
DIALOG_TITLE = "Circular ROI"

#: `:38` — the slider's label, its floor, and the two things that are not constants. The
#: ceiling is `imp.getWidth()/2` (integer division again) and the default is `radius`, so
#: the four-argument overload's *floating point* rule — `(max-min)<=5.0` and one of the
#: three not a whole number — needs an image **eleven pixels wide or narrower** and a
#: fractional radius, which only `saveRadius` can supply. Measured both ways.
SLIDER_LABEL = "Radius:"
SLIDER_MIN = 0


class CircularRoiMaker:
    """CircularRoiMaker, CircularRoiMaker.java:8-83 — a `PlugIn` **and** a `DialogListener`.

    The same pair as `ij.plugin.SpecifyROI`, and the same division of labour: `run` seeds,
    `showDialog` draws once and hands over, and the listener does the rest. What is
    different is that `showDialog`'s draw is unguarded — see the module docstring.
    """

    def __init__(self):
        #: `:10` — three `double`s, and every one of them is assigned from an `int`
        #: expression at `:20-23`.
        self.xcenter = 0.0
        self.ycenter = 0.0
        self.radius = 0.0
        #: `:11` — `bAbort` is declared and **never read or written anywhere in the class**,
        #: exactly as `SpecifyROI.bAbort` (`SpecifyROI.java:38`) is. Two classes, two dead
        #: fields of the same name; kept so the field list matches and named here so a
        #: reader does not go looking for the abort path it implies.
        self.b_abort = False
        self.imp = None                                          # :12
        self.cal = None                                          # :13

    def run(self, arg):
        """run, CircularRoiMaker.java:15-32 — twelve statements and seven `int/int` divisions.

            xcenter = width/2;
            ycenter = height/2;
            boolean macro = Macro.getOptions()!=null;
            radius = !macro&&saveRadius!=0.0?saveRadius:width/4;
            if (radius>width/2) radius = width/2;
            if (radius>height/2) radius = height/2;
            showDialog();
            if (!macro) saveRadius = radius;

        **`macro` is `Macro.getOptions()` and not `IJ.isMacro()`**, which is the fork
        `docs/wayfinder/macro-fork.tsv:324` names at `:22`. The two are different questions
        — `ij.plugin.XYCoordinates` asks both, one line apart, and #408 is the ticket that
        found the row forking on the one nothing on screen can set. Here the options string
        is the whole test, so a `Run$_` thread with options set takes the same arm a
        recorded macro does.

        **`showDialog()` at `:28` is where this method ends for PyFiji**, and `:29-30` is
        therefore unreachable here through a click. It is still transcribed: the module
        is the class, the refusal is one statement inside `showDialog`, and a reader who
        found `run` truncated would have to go to the Java to learn that the static is
        written after the dialog rather than before it.
        """
        global save_radius

        self.imp = IJ.get_image()                                # :16
        if self.imp is None:                                     # `get_image`'s divergence
            return
        self.cal = self.imp.calibration                          # :17
        width = self.imp.width                                   # :18
        height = self.imp.height                                 # :19
        # `double xcenter = width/2` — the division is `int/int` and the *field* is a
        # `double`, so Java truncates and then widens. `float(... // ...)` is both facts.
        self.xcenter = float(width // 2)                         # :20
        self.ycenter = float(height // 2)                        # :21
        is_macro = macro.get_options() is not None               # :22
        if not is_macro and save_radius != 0.0:                  # :23
            self.radius = save_radius
        else:
            self.radius = float(width // 4)
        if self.radius > width // 2:                             # :24
            self.radius = float(width // 2)                      # :25
        if self.radius > height // 2:                            # :26
            self.radius = float(height // 2)                     # :27
        self.show_dialog()                                       # :28
        if not is_macro:                                         # :29
            save_radius = self.radius                            # :30

    def show_dialog(self):
        """showDialog, CircularRoiMaker.java:34-47 — **the row stops at `:38`.**

            Roi roi = imp.getRoi();
            drawRoi();
            GenericDialog gd = new GenericDialog("Circular ROI");
            gd.addSlider("Radius:", 0, imp.getWidth()/2, radius);
            gd.addDialogListener(this);
            gd.showDialog();
            if (gd.wasCanceled()) {
                if (roi==null) imp.deleteRoi();
                else imp.setRoi(roi);            // restore initial ROI when cancelled
            }

        Two statements run before the refusal and the second of them is the row's whole
        visible effect. `new GenericDialog` is built; `gd.addSlider` raises.
        `generic_dialog.GenericDialog.SLIDER_ABSENT` is the sentence and the module
        docstring is the argument.

        **`roi` at `:35` is the object, not a copy**, and `:45` puts that same object back.
        So a cancelled *Make Circular Selection* restores the caller's selection by
        identity — where `ij.plugin.SpecifyROI.showDialog:123` does the same thing with the
        same statement, and neither clones. The two classes agree and `RoiScaler` does not:
        it calls `Roi.setPreviousRoi` so that `Edit ▸ Selection ▸ Restore Selection` can
        reach the old one too. This class arms nothing — no `Undo.setup`, no
        `setPreviousRoi` — so the circle it draws at `:36` is reversible by *Cancel* and by
        nothing else. `specify_roi`'s finding, and this is the second class it is true of.
        """
        roi = self.imp.roi                                       # :35
        self.draw_roi()                                          # :36
        gd = generic_dialog.GenericDialog(DIALOG_TITLE)          # :37
        gd.add_slider(SLIDER_LABEL, SLIDER_MIN,                  # :38 — the refusal
                      self.imp.width // 2, self.radius)
        gd.add_dialog_listener(self)                             # :39
        gd.show_dialog()                                         # :40
        if gd.was_canceled:                                      # :41
            if roi is None:                                      # :42
                self.imp.delete_roi()                            # :43
            else:                                                # :44
                self.imp.roi = roi                               # :45

    def dialog_item_changed(self, gd, event) -> bool:
        """dialogItemChanged, CircularRoiMaker.java:49-55 — four statements, no event test.

            radius = gd.getNextNumber();
            if (gd.invalidNumber()) return false;
            drawRoi();
            return true;

        **Every branch of this listener is reachable with a `null` event**, which is what
        separates it from `SpecifyROI.dialogItemChanged` next door: that one has four
        `e!=null` arms and `specify_roi` refuses all four by name. Here there is nothing to
        refuse, so the listener is transcribed whole and the macro arm runs all of it —
        `GenericDialog.showDialog` disposes without showing under options
        (`GenericDialog.java:1509-1511`), `dispose` calls `finalizeRecording` (`:1948`), and
        that calls the first registered listener once with `null` (`:1577-1580`).

        **The veto writes `radius` before it returns false.** `:50` assigns and `:51` tests,
        so an unparseable field leaves the instance holding `NaN` — and `run:30` then writes
        that `NaN` into `saveRadius` on the way out, where `saveRadius!=0.0` is true of it
        forever after. The next click of that session reads `NaN` as its radius and draws a
        selection with no bounds. ij1's, reproduced, and the reason `:51`'s early return is
        transcribed as a statement rather than folded into the line above it.
        """
        self.radius = gd.get_next_number()                       # :50
        if gd.invalid_number:                                    # :51
            return False                                         # :52
        self.draw_roi()                                          # :53
        return True                                              # :54

    def draw_roi(self):
        """drawRoi, CircularRoiMaker.java:57-63 — **the whole of what this row does.**

            double x = xcenter - radius;
            double y = ycenter - radius;
            Roi roi = new OvalRoi(x, y, radius*2.0, radius*2.0);
            imp.setRoi(roi);
            showRadius();

        `new OvalRoi(double,double,double,double)` is `super(x,y,width,height)` and then
        `type = OVAL` — two statements, `OvalRoi.java:19-22` — and ADR 0007's `Roi` carries
        the type where ij1 carries the class, so `roi.of_doubles` plus one assignment is the
        pair. `specify_roi.draw_roi:176-181` is the same two lines for the same reason.

        **`of_doubles` truncates the origin, ceilings the size and floors both at 1**
        (`Roi.java:147-148, 183-188`), which is reachable here and not theoretical: a
        two-pixel-wide image gives `width/4 == 0`, so `radius*2.0` is `0.0` and the
        selection ij1 makes is a **1x1 oval at the centre**, measured. Every other specimen
        in the reference has an integral radius and an integral centre, so `bounds` and the
        integer box agree and `subPixel` is true with nothing to show for it.
        """
        x = self.xcenter - self.radius                           # :58
        y = self.ycenter - self.radius                           # :59
        roi = roi_module.of_doubles(x, y,                        # :60
                                    self.radius * 2.0, self.radius * 2.0)
        roi.type = OVAL
        self.imp.roi = roi                                       # :61
        self.show_radius()                                       # :62

    def show_radius(self):
        """showRadius, CircularRoiMaker.java:65-81 — four arms over one status line.

            String units = cal.getUnits();
            String s = " radius = ";
            if (imp.getProperty("FHT")!=null) {
                int width = imp.getWidth();
                if (radius<1.0)
                    s += "Infinity/c";
                else if (cal.scaled())
                    s += IJ.d2s((width/radius)*cal.pixelWidth,2) + " " + units + "/c";
                else
                    s += IJ.d2s(width/radius,2) + " p/c";
            } else {
                int digits = cal.pixelWidth==1.0?0:2;
                s +=  IJ.d2s(radius*cal.pixelWidth,digits)+" "+units;
            }
            IJ.showStatus(s);

        **The `FHT` arm is reachable in this port and was not until
        [#352](https://github.com/aseeber/PyFiji/issues/352).** `FFT.doForwardTransform:290`
        is the only writer of that property in all of ij1
        (`docs/wayfinder/fft-invariant-rows.md` §6), `Process ▸ FFT ▸ FFT` was built by that
        ticket, and this row is the one the submenu puts underneath it — so *transform, then
        select* is the workflow these three arms exist for, and none of them is dead.

        **`units` is computed on every path and the FHT arm uses it on one of three.** `:66`
        runs before the fork and `:71`'s `"Infinity/c"` and `:75`'s `" p/c"` never name it,
        so a calibrated power spectrum with a sub-pixel radius reports no unit at all.

        **`radius<1.0` is a threshold and not a zero-guard.** It is the only thing standing
        between `:73`/`:75` and a division by zero — `radius` is `0.0` on any image three
        pixels wide or narrower — but it also swallows every radius in `(0, 1)`, for which
        `width/radius` is finite. So the string says `Infinity` for a period ij1 could have
        printed. A fractional radius below 1 needs `saveRadius`, which is the arm the
        reference could not drive; the zero is measured.

        **`digits` on the non-FHT arm tests `pixelWidth==1.0` and not `cal.scaled()`**,
        which the arm above it does test. The two disagree on an image whose calibration is
        a unit name alone — `setUnit("mm")` with both pixel sizes left at 1.0 — where
        `scaled()` is true (`Calibration.java:92-94` tests the unit as well as the three
        sizes) and this expression still writes zero decimals. Measured: `16 mm` where the
        neighbouring arm would have written `16.00`.
        """
        units = self.cal.get_units()                             # :66
        s = " radius = "                                         # :67
        if self.imp.get_property("FHT") is not None:             # :68
            width = self.imp.width                               # :69
            if self.radius < 1.0:                                # :70
                s += "Infinity/c"                                # :71
            elif self.cal.scaled():                              # :72
                s += d2s((width / self.radius) * self.cal.pixel_width, 2) + \
                    " " + units + "/c"                           # :73
            else:                                                # :74
                s += d2s(width / self.radius, 2) + " p/c"        # :75
        else:                                                    # :76
            digits = 0 if self.cal.pixel_width == 1.0 else 2     # :77
            s += d2s(self.radius * self.cal.pixel_width, digits) + " " + units   # :78
        IJ.show_status(s)                                        # :80


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: ~~`MENU_GAPS`, on `generic_dialog.GenericDialog.SLIDER_ABSENT`~~ — **`MENU_ROWS` since
#: [#545](https://github.com/aseeber/PyFiji/issues/545) built `add_slider`.**
#:
#: **This is the one of the five whose refusal was a smaller effect than ij1's, and the
#: landing is what closes that.** `showDialog:36` is an unguarded `drawRoi()` one statement
#: above the slider, so ij1 had already replaced the user's selection before it asked for
#: the widget, and a refusal here stopped *between* the two — the module docstring's
#: `:41-46` cancel arm is the thing that could not run. It runs now, so the row's two
#: halves are back in ij1's order.
#:
#: It is also the one of the five that reaches `addSlider`'s **four-argument** overload
#: (`:38`, `gd.addSlider("Radius:", 0, imp.getWidth()/2, radius)`), which is why
#: `docs/wayfinder/circular-roi-maker-reference.tsv`'s `slider` group and not
#: `rotator-reference.tsv`'s is what grades `slider_parameters` on this path.
#:
#: **The label carries no trailing space**, unlike `Rotate... `, which shared this
#: sentence, and there is no homonym anywhere in `IJ_Props.txt` to disambiguate it from.
MENU_ROWS = {
    "Make Circular Selection...": "",                    # IJ_Props.txt:320, fft10
}

MENU_COMMAND = CircularRoiMaker

#: Every row in `MENU_ROWS`, because the one row is built.
BUILT_LABELS = tuple(MENU_ROWS)
