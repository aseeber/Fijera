"""TRANSCRIPTION — ij/plugin/filter/Calibrator.java, `Analyze ▸ Calibrate...`.

486 lines, one row, and **the measured click reaches the third widget of its dialog**. For
[#301](https://github.com/aseeber/PyFiji/issues/301); findings in
`docs/wayfinder/analyze-rows.md`.

    Analyze ▸ Calibrate...    ij.plugin.filter.Calibrator    Menus.java:219

Not an `IJ_Props.txt` row — see `ij1/scale_dialog.py`'s docstring for why the `Analyze`
menu's own items cite `Menus.addPlugInItem` instead.

THE CELL IS EMPTY AND THE DEFAULT ARM IS A NO-OP THAT STILL WRITES
==================================================================
`docs/wayfinder/command-effects.tsv:355` records `OK` with `after=-` and `obs=-` on both
specimens, 8 ms and 9 ms. With *Function* left at **None** the whole of `calibrate` is
`function = Calibration.NONE` (`:151`), `cal.setFunction(NONE, null, unit, false)` (`:193`),
`cal.setValueUnit(unit)` (`:195`) and then `:196`'s `if (!cal.equals(calOrig))` — which is
**false**, because an uncalibrated `Calibration` already holds `NONE` and the unit already
holds `"Gray Value"`. So `imp.setCalibration` never runs, `global2` is false, and the
repaint at `:210` moves nothing a cell records.

`:213`'s plot arm cannot fire either: it is `function!=Calibration.NONE && showPlotFlag`,
and the first conjunct is false. That matters because the arm behind it is
`ij.plugin.frame.Fitter.plot`, a whole window — so *Function: None* is the one setting that
keeps this row from opening one, and it is the shipped default.

WHERE THE CLICK STOPS, WHICH IS THREE STATEMENTS INTO THE DIALOG
================================================================
`showDialog:98` is `gd.addTextAreas(xText, yText, 20, 14)` — the two-column editor holding
measured means on the left and known standards on the right. `GenericDialog.addTextAreas`
is the **thirty-third** mechanism name, and `generic_dialog.GenericDialog.TEXT_AREAS_ABSENT`
is where it is spelled. ~~*"a `java.awt.TextArea` has no row in
`docs/wayfinder/awt-peer-metrics.tsv`, so there is no width to place, and the pair goes into
a nested container `arrange_grid` has no cell kind for. Either half alone refuses."*~~ —
[#545](https://github.com/aseeber/PyFiji/issues/545) measured the peer and made the
container recurse, so both halves went false in one commit and the constant was rewritten
rather than struck. Read it there, never here: this module borrows it precisely so that the
two cannot drift, and the paragraph above is the one thing this file says about it that the
constant does not.

**Two statements later this dialog asks for a second absent widget**, `gd.addPanel` at
`:100` — the *Open...* / *Save...* button pair — and that one is already in the vocabulary
(`channel_arranger.PANEL_ABSENT`, #335). So this row waits on two, and the sentence names
the one it reaches first. `NOT_TRANSCRIBED_SENTENCE` cannot say so in that mechanism's own
spelling: `command_survey.mechanism_named` takes the first pattern that matches and the
patterns are asserted disjoint, so a refusal's sentence may not quote another refusal's
name (`GenericDialog.SAME_ROW_ABSENT`'s note, #314). The pair is recorded here instead.

**[#553](https://github.com/aseeber/PyFiji/issues/553) paid the second of the two and this
row did not move**, which is the cleanest confirmation that the order in this paragraph was
right: a sentence naming the statement a click reaches *first* survives its neighbour being
built. What `:100` wants now is not the method — that is nine statements and they exist —
but the two `Button`s' listeners at `:126` and `:129`, which are an `ij.io.SaveDialog`
write and an `ij.plugin.TextReader` read. `GenericDialog.TEXT_AREAS_ABSENT` carries that
re-reading; this module borrows the constant and so needs no edit of its own.

~~*"`Analyze ▸ Set Scale...` is the other half of that reading and it is in this ticket too:
it stops on the button panel alone, with every field of its dialog built. Two rows of one
menu, two dialogs, and between them the two widget kinds `ij1/generic_dialog.py` does not
have."*~~ — that row **runs** as of #553, so the pair is now a row that landed and a row
that did not, which is a sharper reading than the symmetry it replaced: the two widget kinds
were never the difference. The difference is that `ScaleDialog`'s one button writes four of
its own dialog's fields and `Calibrator`'s two open files.

WHAT THE LEFT COLUMN IS SEEDED WITH, WHICH IS A MEASUREMENT NOBODY TOOK
=======================================================================
`:92-94` fills `xText` from `getMeans()`, which reads `Analyzer.getUMeans()` — the first
twenty *uncalibrated* means the Results table accumulated. `ij1/analyzer.py:397` already
carries that array and answers `None` until something measures, and its docstring names
this class as the reader. So on a desktop where nothing has been measured the left column
opens empty, and `importedValues` (`:36`, `:361`) is the flag that stops a file the user
loaded from being overwritten by it.

**`:77`'s `unit == Calibration.DEFAULT_VALUE_UNIT` is Java reference equality on a
`String`**, not `.equals`, and it works only because `Calibration`'s field initialiser
assigns that very constant (`Calibration.java:12`, `:302`). An image whose value unit was
set to an equal-but-distinct `"Gray Value"` — by a reader, or by a macro — takes the other
arm and keeps its own unit instead of the class's remembered one. Transcribed as an
identity test, because Python's `is` on two equal literals is not reliable either and the
condition PyFiji can state truthfully is *the field still holds the module constant*.

NOT TRANSCRIBED, each named where it is: `calibrate` below `:151` — the curve-fitting arms
(`doCurveFitting:239-311` wants `ij.measure.CurveFitter.doFit` and `ij.measure.Minimizer`,
neither of which this tree has), the inverter and uncalibrated-OD arms, and the display-range
reset at `:200-206`; `showPlot` (`:313-334`) and `ij.plugin.frame.Fitter.plot` (`:215`);
`actionPerformed`'s *Open...* and *Save...* (`:407-486`), which reach `ij.io.OpenDialog` and
`ij.plugin.TextReader`; and `getData`/`validateXValues`, which only the fitting arms call.
"""
from __future__ import annotations

from pyfiji.ij1 import analyzer
from pyfiji.ij1 import calibration as cal_module
from pyfiji.ij1 import curve_fitter
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import d2s
from pyfiji.ij1.measurements import MAX_STANDARDS
from pyfiji.ij1.plugin_filter import DOES_ALL, DOES_RGB, NO_CHANGES
from pyfiji.ij1.shortfall import NotTranscribed

#: `Calibrator.java:19-22` — the four choice labels this class owns, as opposed to the
#: fourteen it borrows from `curve_fitter.FIT_LIST`.
NONE = "None"
INVERTER = "Pixel Inverter"
UNCALIBRATED_OD = "Uncalibrated OD"
CUSTOM = "Custom"

#: `Calibrator.java:28` — `private int nFits = Calibration.EXP_RECOVERY+1`, with ij1's own
#: comment beside it: *"don't set to CurveFitter.fitList.length; Calibration can't cope with
#: it"*. Fourteen of `CurveFitter`'s twenty-five fits, and the bound is a fact about
#: `ij.measure.Calibration` rather than about the fitter — `getCValue` switches on the
#: function id and has no arm above `EXP_RECOVERY`. `curve_fitter.FIT_LIST`'s note is the
#: other half: the list is held whole and sliced here, so the fourteen are ij1's fourteen.
N_FITS = cal_module.EXP_RECOVERY + 1

#: The mechanism this row waits on. One sentence, for `tests/test_command_registry.py`'s
#: disjointness rule — the reading about the second absent widget two statements below it is
#: in this module's docstring, never inside the refusal.
NOT_TRANSCRIBED_SENTENCE = GenericDialog.TEXT_AREAS_ABSENT


def function_list(custom: bool) -> list[str]:
    """getFunctionList, Calibrator.java:336-349 — the *Function* choice, in order.

        int n = nFits+4;
        if (custom) n++;
        String[] list = new String[n];
        list[0] = NONE;
        for (int i=0; i<nFits; i++) list[1+i] = CurveFitter.fitList[i];
        list[spacerIndex] = "-";
        list[inverterIndex] = INVERTER;
        list[odIndex] = UNCALIBRATED_OD;
        if (custom) list[customIndex] = CUSTOM;

    Eighteen entries, nineteen when the image already carries a custom function. The four
    index fields are `nFits+1..nFits+4` (`:30-33`), so the layout is: *None*, fourteen fit
    names, a `"-"` separator, *Pixel Inverter*, *Uncalibrated OD*, and *Custom* last.

    **The separator is an ordinary entry**, not a widget feature: `GenericDialog.addChoice`
    has no notion of a divider, so ij1 puts a one-character label in the list and
    `run:57`'s `choiceIndex==customIndex` arithmetic has to step over it. A user can select
    it, and `calibrate:152`'s `choiceIndex<=nFits` is what stops the selection meaning
    anything — index 15 is above 14, so the spacer falls through to `:176`'s inverter test
    and out of the chain with `function` still `NONE`.

    **`customIndex` is out of the array unless `custom`** — `n` is `nFits+4` = 18 and
    `customIndex` is 18 — so ij1 relies on the same flag to size the array and to fill the
    last slot. A list built with one and filled with the other would be an
    `ArrayIndexOutOfBoundsException` in Java and a silent `IndexError` here; written as an
    append so the two cannot disagree.
    """
    out = [NONE]                                                  # :340
    out.extend(curve_fitter.FIT_LIST[:N_FITS])                    # :341-342
    out.append("-")                                               # :343, spacerIndex
    out.append(INVERTER)                                          # :344, inverterIndex
    out.append(UNCALIBRATED_OD)                                   # :345, odIndex
    if custom:                                                    # :346
        out.append(CUSTOM)                                        # :347, customIndex
    return out


def get_means() -> str:
    """getMeans, Calibrator.java:351-363 — the left column's initial contents.

        float[] umeans = Analyzer.getUMeans();
        int count = Analyzer.getCounter();
        if (umeans==null || count==0) return "";
        if (count>MAX_STANDARDS) count = MAX_STANDARDS;
        String s = "";
        for (int i=0; i<count; i++) s += IJ.d2s(umeans[i],2)+"\\n";
        importedValues = false;

    One line per mean, two decimals, **trailing newline included** — the last iteration
    appends one like every other, so a one-mean table seeds `"128.00\\n"` and not
    `"128.00"`. That is what `getData` (`:365`) is written to survive.

    Two counters and they can disagree: `umeans` is a fixed `MAX_STANDARDS`-long array and
    `count` is the Results table's row count, so a table with more than twenty rows is
    clamped to twenty and a table with fewer reads only its own prefix. The clamp is the
    reason `Measurements.MAX_STANDARDS` exists at all — `ij1/measurements.py:30` says the
    same thing from the other end.

    **The side effect is the interesting half.** `:361` clears `importedValues`, the static
    that records whether the user loaded a calibration file into the two columns. So merely
    *seeding* the dialog forgets that they did, and the next click re-seeds from the Results
    table — but only if there is anything to seed with, because the early return at `:354`
    leaves the flag alone. A `Calibrate...` on an empty Results table therefore preserves an
    imported file that a `Calibrate...` on a measured one would discard.
    """
    global _imported_values
    umeans = analyzer.get_u_means()                               # :352
    count = analyzer.get_counter()                                # :353
    if umeans is None or count == 0:                              # :354
        return ""                                                 # :355
    if count > MAX_STANDARDS:                                     # :356
        count = MAX_STANDARDS                                     # :357
    s = ""                                                        # :358
    for i in range(count):                                        # :359
        s += d2s(umeans[i], 2) + "\n"                             # :360
    _imported_values = False                                      # :361
    return s                                                      # :362


def default_choice(function: int, coefficients) -> str:
    """showDialog:79-90 — which entry of `function_list` opens selected.

        if (function==Calibration.NONE) defaultChoice=NONE;
        else if (function<nFits && function==Calibration.STRAIGHT_LINE && p!=null
                 && p[0]==255.0 && p[1]==-1.0) defaultChoice=INVERTER;
        else if (function<nFits) defaultChoice = CurveFitter.fitList[function];
        else if (function==Calibration.UNCALIBRATED_OD) defaultChoice=UNCALIBRATED_OD;
        else if (function==Calibration.CUSTOM) defaultChoice=CUSTOM;
        else defaultChoice=NONE;

    **The inverter is not a function id**, and this chain is where that shows: ij1 stores
    *Pixel Inverter* as a `STRAIGHT_LINE` whose coefficients are exactly `(255, -1)`
    (`calibrate:176-183`), so the only way back to the label is to read the numbers. An
    8-bit image inverted this way and a 16-bit one are told apart by nothing here — `:180`
    writes `65535` for 16-bit and this test asks for `255.0` — so a 16-bit pixel inverter
    re-opens the dialog reading *Straight Line*, which is ij1's, not a transcription slip.

    `function<nFits` is asked twice and the second is the fall-through for the other
    thirteen; `Calibration.NONE` is 20 and `UNCALIBRATED_OD` 21 and `CUSTOM` 22, all above
    the bound, so the first test cannot be folded into the third.
    """
    if function == cal_module.NONE:                               # :79
        return NONE
    p = coefficients
    if (function < N_FITS and function == cal_module.STRAIGHT_LINE  # :81
            and p is not None and p[0] == 255.0 and p[1] == -1.0):
        return INVERTER                                           # :82
    if function < N_FITS:                                         # :83
        return curve_fitter.FIT_LIST[function]                    # :84
    if function == cal_module.UNCALIBRATED_OD:                    # :85
        return UNCALIBRATED_OD                                    # :86
    if function == cal_module.CUSTOM:                             # :87
        return CUSTOM                                             # :88
    return NONE                                                   # :90


#: `Calibrator.java:34-36` — the three statics the two text columns live in between clicks,
#: and the flag that says where they came from. Session state and no preference site in
#: either direction: `Prefs.savePluginPrefs` never sees them, so a JVM restart empties both
#: columns.
_x_text = ""
_y_text = ""
_imported_values = False

#: `Calibrator.java:45` — `private static String unitSaved = Calibration.DEFAULT_VALUE_UNIT`.
#: The unit the *last* click agreed to, and `showDialog:77-78`'s substitute for an image
#: that still holds the class default. Also session-only.
_unit_saved = cal_module.DEFAULT_VALUE_UNIT


class Calibrator:
    """Calibrator, Calibrator.java:17-486 — a `PlugInFilter`, a `Measurements` and an
    `ActionListener` at once.

    The third interface is the *Open...* / *Save...* buttons of the dialog this row cannot
    draw, which is the tidiest statement of what the refusal costs: two of the three
    interfaces are reachable and the one that is not is the one the missing widget serves.

    `setup` returns `DOES_ALL-DOES_RGB+NO_CHANGES` (`:50`) — every type but RGB, and no
    pixels touched. The subtraction is ij1's idiom for *clear this bit*, and it is safe only
    because `DOES_ALL` is the OR of the four type bits.
    """

    def __init__(self):
        self.imp = None
        self.choice_index = 0
        self.old_function = cal_module.NONE
        self.unit = cal_module.DEFAULT_VALUE_UNIT
        self.global1 = False
        self.global2 = False
        #: What `show_dialog` had computed when it reached `:98`. Not ij1's; see
        #: `scale_dialog.ScaleDialog.pending` for the same arrangement and its reason.
        self.pending = None

    def setup(self, arg, imp):
        """Calibrator.setup, Calibrator.java:48-51 — two statements and a flag word.

            this.imp = imp;
            return DOES_ALL-DOES_RGB+NO_CHANGES;

        **`DOES_ALL-DOES_RGB` and not a sum of the four**, which is ij1's own idiom for
        *everything except* and the reason `plugin_filter.DOES_ALL` is a sum rather than a
        mask: subtracting a bit that is set is the same as clearing it only because no bit
        appears twice.

        The line said `return 0` from #301 to
        [#525](https://github.com/aseeber/PyFiji/issues/525), with `:50` as its comment —
        a flag word nobody had transcribed wearing the citation of the one that was there.
        A zero clears `NO_IMAGE_REQUIRED` *and* every type bit, so the row stopped inside
        `PlugInFilterRunner.check_image_plus` with a *wrong type* message naming no type,
        rather than at the `addTextAreas` its `MENU_GAPS` entry names.
        `tests/test_plugin_filter_flags.py` is the derivation that would have caught it.
        """
        self.imp = imp                                            # :49
        return DOES_ALL - DOES_RGB + NO_CHANGES                   # :50

    def run(self, plane=None, *, roi=None, mask=None, snapshot=None):
        """Calibrator.run, Calibrator.java:53-67 — **the row, and `show_dialog` is all of
        it.**

        The signature is `PlugInFilterRunner._call`'s, for the reason
        `scale_dialog.ScaleDialog.run` carries in full: it was `run(self, ip)` until
        [#525](https://github.com/aseeber/PyFiji/issues/525), and a `setup` returning `0` is
        what kept that from being observable — the runner refused the row at its type gate
        and never made the call. None of the four parameters is read.

            global1 = imp.getGlobalCalibration()!=null;
            if (!showDialog(imp)) return;
            if (choiceIndex==customIndex) { showPlot(...); return; }
            else if (imp.getType()==ImagePlus.GRAY32) { ... }
            else calibrate(imp);

        `:54` is transcribed as the constant `False` for `ij1/scale_dialog.py`'s reason,
        stated there in full: ADR 0007 §7 moved ij1's `static globalCalibration` to
        application state, nothing built the accessor, and the three ij1 sites that could
        make it non-null are this row, `Analyze ▸ Set Scale...` and `Image ▸ Properties...`
        — two refusals and a class with no module. So the two readers of the global
        calibration are two of its three writers.

        **The 32-bit arm at `:60-64` is an error message and not a calculation**: a float
        image accepts a unit change and refuses every function, because a 32-bit pixel is
        already its own value. Unreachable from here — the dialog above refuses first — and
        named rather than transcribed for that reason.
        """
        # :54 — see the docstring, and `scale_dialog.ScaleDialog.run` for the call graph.
        self.global1 = False
        if not self.show_dialog(self.imp):                        # :55
            return                                                # :56
        raise NotTranscribed(f"PyFiji has no {CALIBRATE_ABSENT}")  # :57-66

    def show_dialog(self, imp):
        """Calibrator.showDialog, Calibrator.java:69-120 — **stops at `:98`.**

        Everything above the raise is the dialog's seed and every value of it is
        inspectable afterwards through `self.pending`, which is what makes *the row
        refuses* different from *the row does nothing*: the choice list, the selected
        entry, the unit and the left column are all computed with ij1's own rules, and a
        later ticket that builds the widget inherits them graded rather than guessed.
        """
        cal = imp.calibration                                     # :71
        functions = function_list(cal.function == cal_module.CUSTOM)          # :72
        function = cal.function                                   # :73
        self.old_function = function                              # :74
        p = cal.coefficients                                      # :75
        unit = cal.value_unit                                     # :76
        # `:77` — Java reference equality on a String, true exactly when the field still
        # holds `Calibration`'s own constant. See the module docstring.
        if unit is cal_module.DEFAULT_VALUE_UNIT:                 # :77
            unit = _unit_saved                                    # :78
        choice = default_choice(function, p)                      # :79-90
        tmp_text = get_means()                                    # :92
        x_text = _x_text
        if not _imported_values and tmp_text != "":               # :93
            x_text = tmp_text                                     # :94
        gd = GenericDialog("Calibrate...")                        # :95
        gd.add_choice("Function:", functions, choice)             # :96
        gd.add_string_field("Unit:", unit, 16)                    # :97
        self.unit = unit
        self.pending = (functions, choice, unit, x_text, _y_text)
        # **No `_refuse` helper here**, which `ij1/batch_converter.py` has and
        # `ij1/scale_dialog.py` copied: the raise comes out of the widget itself, so the
        # sentence the class door says and the sentence `MENU_GAPS` registers are one
        # object rather than two spellings that have to be kept equal.
        gd.add_text_areas(x_text, _y_text, 20, 14)                # :98
        return False                                              # unreachable; :100 next


#: What `run` refuses with below the dialog. **Not a `MENU_GAPS` entry and therefore not a
#: `command_survey.MECHANISM_NAMES` name**: no click reaches it, because the dialog refuses
#: first, and a second name in the queue with no row behind it is dead vocabulary.
#: `batch_converter.CONVERSION_ABSENT`'s rule.
CALIBRATE_ABSENT = (
    "ij.measure.CurveFitter.doFit and ij.measure.Minimizer (Calibrator.java:262-265), the "
    "simplex fit behind eleven of the eighteen entries of the Function choice. "
    "ij1/curve_fitter.py evaluates a fit that has already been fitted -- f(fitType,p,x) and "
    "the fourteen arms Calibration's gate admits -- and holds none of the fitting: no "
    "initial parameters, no restarts, no status. Below it the custom arm wants "
    "ij.plugin.frame.Fitter.plot (:215) and the OD arm a display-range reset. Only a "
    "Function other than None reaches any of them")


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: **No `MENU_ROWS` and no `MENU_COMMAND`**: `_register_module` reads that as a module which
#: registers a refusal and no command. The value is
#: `generic_dialog.GenericDialog.TEXT_AREAS_ABSENT` by way of `NOT_TRANSCRIBED_SENTENCE`
#: above — shared with the method that raises it, which is `roi_enlarger.py`'s arrangement
#: and for its reason: the widget is the dialog's, not this class's, so the sentence lives
#: where the widget does.
MENU_GAPS = {
    "Calibrate...": NOT_TRANSCRIBED_SENTENCE,      # Menus.java:219
}
