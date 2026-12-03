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
the one it reaches first. `GLOBAL_CALIBRATION_ABSENT` cannot say so in that mechanism's own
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

NOT TRANSCRIBED: `ImagePlus.setGlobalCalibration` on the ticked-box arm of `calibrate:199`
(`GLOBAL_CALIBRATION_ABSENT`, ADR 0007 §7). The curve-fitting arms, inverter and
uncalibrated-OD arms, `validate_x_values`, `do_curve_fitting`, `show_plot`, `draw_label`,
display-range reset, and `Fitter.plot` are all transcribed.

`getData` **is** transcribed as of [#562](https://github.com/aseeber/PyFiji/issues/562), for
`save` rather than for the fitting: that method writes the two columns through it, so the
filter that silently deletes every character but ten is on a path a click takes.
"""
from __future__ import annotations

import io

import numpy as np

from pyfiji.ij1 import analyzer
from pyfiji.ij1 import calibration as cal_module
from pyfiji.ij1 import curve_fitter
from pyfiji.ij1 import fitter as fitter_mod
from pyfiji.ij1 import generic_dialog
from pyfiji.ij1 import ij as ij_module
from pyfiji.ij1 import minimizer
from pyfiji.ij1 import options as options_mod
from pyfiji.ij1 import plot as plot_mod
from pyfiji.ij1 import prefs
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.image_plus import GRAY16, GRAY32
from pyfiji.ij1.measurements import MAX_STANDARDS
from pyfiji.ij1.open_dialog import OpenDialog
from pyfiji.ij1.plugin_filter import DOES_ALL, DOES_RGB, NO_CHANGES
from pyfiji.ij1.save_dialog import SaveDialog
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.text_reader import TextReader, default_charset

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
#: disjointness rule — the reading about the other absences is in this module's docstring,
#: never inside the refusal.
#:
#: ~~`= GenericDialog.TEXT_AREAS_ABSENT`~~ — **re-pointed by
#: [#562](https://github.com/aseeber/PyFiji/issues/562)**, which built that widget and the
#: two buttons beside it and then drove the row to find the next wall rather than guessing
#: at it. It is **`ImagePlus.setGlobalCalibration`** (`Calibrator.java:197`), and three
#: things are worth reading off that:
#:
#: * **It is below the dialog, not in it.** The whole of `showDialog:69-120` runs, both
#:   text areas and both buttons included, and so does `calibrate:137-196`. A click gets
#:   twenty-seven statements further than it did and still refuses.
#: * **It is an ADR decision and not a transcription.** ADR 0007 §7 ruled that ij1's
#:   `private static Calibration globalCalibration` *"becomes application state rather than
#:   class state, because `Analyze ▸ Set Scale`'s Global checkbox makes it user-visible"*.
#:   Nothing has built that state, so the setter has nowhere to put its argument, and
#:   writing a module global here would be the class state the ADR declined. #564's and
#:   this ticket's instruction is the same: state the conflict and leave the ruling.
#: * **The refusal is on the `true` arm only**, which is `ij1/scale_dialog.py`'s shape and
#:   its reason: `setGlobalCalibration(null)` is faithfully nothing in a runtime with no
#:   global calibration to clear, so the row runs for every click that leaves the box
#:   clear — which under ADR 0014's macro arm is every click, because `:101` passes
#:   `IJ.isMacro()?false:global1`. **That is why this label still refuses and the cell is
#:   still reproduced**: the macro arm never ticks the box, so `command-effects.tsv:355`'s
#:   `-` on both specimens is driven end to end and the refusal is strictly above it.
#:   `tests/test_analyze_rows.py` asserts both halves.
GLOBAL_CALIBRATION_ABSENT = (
    "ImagePlus.setGlobalCalibration (ImagePlus.java:2753-2759), which Calibrator.java:197 "
    "calls with the dialog's Global calibration checkbox. ADR 0007 section 7 ruled ij1's "
    "private static Calibration globalCalibration into application state rather than class "
    "state and nothing has built that state, so there is nowhere for the argument to go; "
    "the null arm is faithfully nothing and is taken, so what refuses is a ticked box and "
    "not the row. ij1/scale_dialog.py and ij1/image_properties.py are the other two writers")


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


def get_data(x_data: str):
    """getData(String), Calibrator.java:365-385 — **a character filter, then a tokeniser.**

        for (int i=0; i<len; i++) {
            char c = xData.charAt(i);
            if ((c>='0'&&c<='9') || c=='-' || c=='.' || c==',' || c=='\n' || c=='\r'
                || c==' ')
                sb.append(c);
        }

    **Ten characters survive and everything else is deleted without a word**, which is the
    whole of ij1's input validation on these two columns and is not the same as parsing
    leniently: `12 apples` is `12`, `1e3` becomes `13`, and a tab-separated pair becomes one
    token with the tab gone. A user who pastes a spreadsheet column gets numbers that are
    *not* the ones on screen and no message.

    **The comma is kept and is not a separator.** `StringTokenizer` with no delimiter
    argument splits on whitespace only, so `1,2` survives the filter whole, arrives at
    `getNum` as one token, fails `Double.valueOf` and comes back `0.0`. Two values typed
    the way half the world writes a list are one zero.

    `\t` is **not** in the ten, so a tab-separated two-column paste into *one* text area
    joins its columns; the file `save` writes is tab-separated and is meant for the *other*
    door, `open`, which reads it through `TextReader` and never comes here.
    """
    filtered = "".join(c for c in x_data if c in DATA_CHARS)      # :366-373
    tokens = filtered.split()                                     # :375-376
    if len(tokens) < 1:                                           # :377
        return []                                                 # :378
    return [get_num(token) for token in tokens]                   # :381-384


def get_num(token: str) -> float:
    """getNum(StringTokenizer), Calibrator.java:387-397 — `Double.valueOf` or `0.0`.

    `float()` is not `Double.valueOf`: Python accepts `1_0`, `infinity` and surrounding
    whitespace where Java accepts none of the first two, and Java accepts a trailing `d`,
    `D`, `f` or `F` where Python does not. The filter above removes every letter, so the
    only one of those five that can reach here is the underscore — which the filter also
    removes. So the two agree over everything `get_data` can hand this, and the guard
    `ij1/convolver._parse_double` needs for the same reason is unnecessary here.
    """
    try:
        return float(token)                                       # :390
    except ValueError:                                            # :391
        return 0.0                                                # :396


def _num(value: float) -> str:
    """`""+x` on a Java `double`, which `save:427-428` uses to write each column.

    Not `IJ.d2s`: `Double.toString` is what string concatenation calls, and it answers the
    shortest decimal that round-trips — `1.0` for an integral value, where `d2s(v, 0)`
    would answer `1`. `convolver._format_float` is the `float` half of the same rule and
    this is the `double` half; they are separate because the two widths print differently
    and `repr` matches Java for the subset these columns hold.
    """
    return repr(float(value))


#: `Calibrator.java:34-36` — the three statics the two text columns live in between clicks,
#: and the flag that says where they came from. Session state and no preference site in
#: either direction: `Prefs.savePluginPrefs` never sees them, so a JVM restart empties both
#: columns.
#: `Calibrator.java:23` — `private static boolean showSettings`, passed to `CurveFitter.doFit`.
_show_settings = False
_x_text = ""
_y_text = ""
_imported_values = False

#: `:96-102` — the dialog's five widget arguments, in the order it adds them.
#: `UNIT_COLUMNS` and the text-area pair are the numbers `awt-peer-metrics.tsv` sizes
#: (`:242`, `132 x 340` each, and `:275`, `279 x 350` for the panel around the two).
FUNCTION_LABEL = "Function:"
UNIT_LABEL = "Unit:"
UNIT_COLUMNS = 16
TEXT_AREA_ROWS = 20
TEXT_AREA_COLUMNS = 14
GLOBAL_LABEL = "Global calibration"
SHOW_PLOT_LABEL = "Show plot"

#: `:103` — `gd.addHelp(IJ.URL2+"/docs/menus/analyze.html#cal")`. **`IJ.URL2` is a module
#: constant of `ij1/ij.py` and not an attribute of `IJ`**, which is exactly the shape of the
#: live defect [#557](https://github.com/aseeber/PyFiji/issues/557) found in
#: `ij1/rank_filters.py` — an `IJ.URL2` written as an attribute, unexecuted for 228 tickets
#: because the statement sat under a refusal. This row's `addHelp` sat under one too, so the
#: same `AttributeError` was one transcription away; it is a module-level read here and
#: `ij_module` is imported for it.
HELP_PATH = "/docs/menus/analyze.html#cal"

#: `:126`, `:129` and the two words `actionPerformed:478-484` dispatches on —
#: `Convolver`'s pair again, and `makeButtonPanel:123-133` is `Convolver.java:181-191`
#: character for character. The two classes are ij1's one *identical* pair of `addPanel`
#: callers.
OPEN_LABEL = "Open..."
SAVE_LABEL = "Save..."
OPEN_WORD = "Open"
SAVE_WORD = "Save"
PANEL_HGAP = 5

#: `:435` and `:409` — this class's two file-dialog titles. `SAVE_TITLE` is
#: `convolver.SAVE_TITLE` character for character and the default name is what tells them
#: apart on disk; they are **not** told apart as macro keys, because `Macro.trimKey` cuts at
#: the first space and both look up `save`.
OPEN_TITLE = "Open Calibration..."
SAVE_TITLE = "Save as Text..."
SAVE_DEFAULT_NAME = "calibration"
SAVE_EXTENSION = ".txt"

#: `getData:370`'s character filter, as a set. Ten characters survive and **everything else
#: is dropped silently** — so `12 apples` is `12`, `1e3` is `13`, and a column of values
#: separated by tabs comes through as one run of digits with the tabs gone. The `,` is kept
#: and is *not* a separator afterwards (`StringTokenizer`'s default delimiters are
#: whitespace), so `1,2` is the single token `1,2` and `getNum` parses it as `0.0`.
DATA_CHARS = frozenset("0123456789-.,\n\r ")

#: `Calibrator.java:43` — `private static boolean showPlotFlagSaved = true`, the *Show plot*
#: box's state between clicks. Session-only, like the three above.
_show_plot_flag_saved = True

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
        self.curve_fit_error = None                               # :29
        self.lx = 0.02                                            # :38
        self.ly = 0.1                                             # :38
        self.sum_residuals = None                                 # :40
        self.fit_goodness = None                                  # :40
        self.global1 = False
        self.global2 = False
        #: `:38` and `:44` — the dialog's two checkbox answers and the class's handle on
        #: the dialog, which `open`/`save` reach the text areas through.
        self.show_plot_flag = False                               # :44
        self.gd = None                                            # :41
        #: `:40`'s `private Button open, save`. Held because ij1 holds them and read by
        #: nothing: the dispatch is a closure per button rather than a source comparison —
        #: `convolver.Convolver.open_button`'s arrangement, and the same two labels.
        self.open_button = None                                   # :40
        self.save_button = None                                   # :40
        self.curve_fitter = None                                  # :46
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
        if self.choice_index == self.custom_index():              # :57
            self.show_plot(None, None, self.imp.calibration, None)  # :58
            return                                                # :59
        if self.imp.image_type == GRAY32:                         # :60
            if self.choice_index == 0:                            # :61
                self.imp.calibration.value_unit = self.unit       # :62
            else:
                IJ.error("Calibrate", 'Function must be "None" for 32-bit images,\n'
                                      "but you can change the Unit.")        # :64
            return
        self.calibrate(self.imp)                                  # :66

    def show_dialog(self, imp):
        """Calibrator.showDialog, Calibrator.java:69-120 — **stops at `:98`.**

        Everything above the raise is the dialog's seed and every value of it is
        inspectable afterwards through `self.pending`, which is what makes *the row
        refuses* different from *the row does nothing*: the choice list, the selected
        entry, the unit and the left column are all computed with ij1's own rules, and a
        later ticket that builds the widget inherits them graded rather than guessed.
        """
        global _x_text, _y_text, _show_plot_flag_saved, _unit_saved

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
        gd.add_text_areas(x_text, _y_text,                        # :98
                          TEXT_AREA_ROWS, TEXT_AREA_COLUMNS)
        # `:99` is ij1's own commented-out `addMessage` explaining the two columns, left
        # commented since the method was written. Not transcribed, because a comment is.
        gd.add_panel(self.make_button_panel(gd))                  # :100
        # `:101-102`'s `IJ.isMacro()?false:…` is the one place this dialog treats a scripted
        # click differently from a hand-driven one, and it is **two** boxes: a macro opens
        # with both clear whatever the last click left. That is also why this row's refusal
        # is unreachable from the reference — see `GLOBAL_CALIBRATION_ABSENT`.
        is_macro = IJ.is_macro()                                  # :101
        gd.add_checkbox(GLOBAL_LABEL, False if is_macro else self.global1)         # :101
        gd.add_checkbox(SHOW_PLOT_LABEL,                          # :102
                        False if is_macro else _show_plot_flag_saved)
        # `:103`'s `addCheckbox("Show Simplex Settings", showSettings)` is commented out in
        # ij1 beside the `showSettings` static that only it would have read.
        gd.add_help(ij_module.URL2 + HELP_PATH)                   # :104
        gd.show_dialog()                                          # :105
        if gd.was_canceled:                                       # :106
            return False                                          # :107
        self.choice_index = gd.get_next_choice_index()            # :109
        self.unit = unit = gd.get_next_string()                   # :110
        _x_text = gd.get_next_text()                              # :111
        _y_text = gd.get_next_text()                              # :112
        self.global2 = gd.get_next_boolean()                      # :113
        self.show_plot_flag = gd.get_next_boolean()               # :114
        _show_plot_flag_saved = self.show_plot_flag               # :116
        _unit_saved = unit                                        # :117
        self.pending = (functions, choice, unit, _x_text, _y_text)
        return True                                               # :118

    def spacer_index(self) -> int:
        """`:30`'s `spacerIndex = nFits+1`."""
        return N_FITS + 1                                         # :30

    def inverter_index(self) -> int:
        """`:31`'s `inverterIndex = nFits+2`."""
        return N_FITS + 2                                         # :31

    def od_index(self) -> int:
        """`:32`'s `odIndex = nFits+3`."""
        return N_FITS + 3                                         # :32

    def custom_index(self) -> int:
        """`:33`'s `customIndex = nFits+4`.

        **It is an index into the choice list and the list has two shapes**: `getFunctionList`
        returns `nFits+4` entries normally and `nFits+5` when the image already carries a
        `CUSTOM` calibration (`:338-340`), and `customIndex` is the *last* entry either way —
        so on an uncalibrated image `choiceIndex==customIndex` is unreachable, because the
        `Custom` row is not in the list to be chosen.
        """
        return N_FITS + 4                                         # :33

    def make_button_panel(self, gd):
        """makeButtonPanel(GenericDialog), Calibrator.java:123-133 — **built since #562.**

            Panel buttons = new Panel();
            buttons.setLayout(new FlowLayout(FlowLayout.CENTER, 5, 0));
            open = new Button("Open...");  open.addActionListener(this);  buttons.add(open);
            save = new Button("Save...");  save.addActionListener(this);  buttons.add(save);
            return buttons;

        **`Convolver.java:181-191` with a different javadoc and nothing else different** —
        the two are ij1's one pair of `addPanel` callers that are character-for-character
        identical, and `Convolver`'s comment is the wrong one (it promises three buttons,
        one of them named twice). Transcribed twice here rather than shared, because they
        are two methods of two classes in ij1 and a shared helper would be this port's
        invention sitting exactly where #553 found the mechanism hiding.
        """
        return generic_dialog.new_panel(                          # :124-125, :128, :131
            [self._open_cell(), self._save_cell()],
            align=generic_dialog.CENTER, hgap=PANEL_HGAP, vgap=0)

    def _open_cell(self):
        """`:126-127` — the button and its listener as one expression, for
        `scale_dialog.ScaleDialog._unscale_cell`'s reason."""
        self.open_button = generic_dialog.new_button(             # :126-127
            OPEN_LABEL, lambda: self.action_performed(OPEN_WORD))            # :483
        return self.open_button

    def _save_cell(self):
        """`:129-130` — the second button, the second listener. See `_open_cell`."""
        self.save_button = generic_dialog.new_button(             # :129-130
            SAVE_LABEL, lambda: self.action_performed(SAVE_WORD))            # :481
        return self.save_button

    def action_performed(self, which: str):
        """actionPerformed(ActionEvent), Calibrator.java:478-484 — **built since #562.**

        `Convolver.actionPerformed:452-459` without the `Recorder.disablePathRecording()`:
        this class records the path it opens and that one does not, which is a difference
        between two otherwise identical listeners and is ij1's.
        """
        if which == SAVE_WORD:                                    # :480
            self.save()                                           # :481
        elif which == OPEN_WORD:                                  # :482
            self.open()                                           # :483

    def save(self):
        """save(), Calibrator.java:398-432 — **built since #562.**

        The same four statements per column that `Convolver.save` writes once —
        `selectAll()`, `getText()`, `select(0, 0)` — and here the pair is what makes the
        sequence legible as a *flash* rather than as dead code. Neither selection is
        reproducible: a `Cell` carries text and no caret.

        **The file is two tab-separated columns padded to the longer one** (`:425-429`), and
        the padding literal is `"0"` for a column that *has* values and `""` for a column
        that has none — so a one-column calibration saves as `1.0\t`, `2.0\t` and a
        mismatched pair saves as `1.0\t5.0`, `2.0\t0`. `getData` is what turns the text into
        the numbers, so a value the filter dropped is not in the file either.

        `println` and not `print`: every row ends in the platform separator, which is
        `\r\n` here, and `newline=""` below is what stops Python translating it twice.
        """
        ta1 = self.gd.get_text_area1()                            # :399
        ta2 = self.gd.get_text_area2()                            # :400
        text1 = ta1.text                                          # :402
        text2 = ta2.text                                          # :405
        x = get_data(text1)                                       # :407
        y = get_data(text2)                                       # :408
        sd = SaveDialog(SAVE_TITLE, SAVE_DEFAULT_NAME, SAVE_EXTENSION)       # :409
        name = sd.get_file_name()                                 # :410
        if name is None:                                          # :411
            return                                                # :412
        directory = sd.get_directory()                            # :413
        try:
            stream = io.open(directory + name, "w",               # :416-418
                             encoding=default_charset(), newline="")
        except OSError as exc:                                    # :420
            IJ.error("" + str(exc))                               # :421
            return                                                # :422
        IJ.wait(250)                                              # :424
        n = max(len(x), len(y))                                   # :425
        with stream:
            for i in range(n):                                    # :426
                xs = "" if len(x) == 0 else (_num(x[i]) if i < len(x) else "0")  # :427
                ys = "" if len(y) == 0 else (_num(y[i]) if i < len(y) else "0")  # :428
                stream.write(xs + "\t" + ys + "\n")                # :429
        # `:431`'s `pw.close()` is the `with` above.

    def open(self):
        """open(), Calibrator.java:434-476 — **built since #562.**

        **A one-column file fills the RIGHT text area and a two-column file fills both**
        (`:456-474`), which is the opposite of what the variable names suggest: `s2` is
        assigned in both branches and `s1` only in the two-column one. So opening a bare
        list of standards puts them in the *known values* column, which is the one the fit
        needs and the one `getMeans()` does not fill.

        **The shape check is `(width==1||width==2) && height>1`** (`:447`) — so a 2x1 file
        is refused with *"This appears to not be a one or two column text file"* even
        though it has two columns, because one row is not more than one.

        `ta.selectAll()` before each `setText` (`:469`, `:473`) is the same unreproducible
        flash as in `save`. `importedValues = true` at `:475` is the static that stops
        `showDialog:93` overwriting the left column with `getMeans()` on the next click.
        """
        global _imported_values

        od = OpenDialog(OPEN_TITLE, "")                           # :435
        directory = od.get_directory()                            # :436
        name = od.get_file_name()                                 # :437
        if name is None:                                          # :438
            return                                                # :439
        path = directory + name                                   # :440
        ip = TextReader().open_path(path)                         # :441-442
        if ip is None:                                            # :443
            return                                                # :444
        height, width = ip.shape                                  # :445-446
        if not ((width == 1 or width == 2) and height > 1):       # :447
            IJ.error("Calibrate",                                 # :448
                     "This appears to not be a one or two column text file")
            return                                                # :449
        first = "".join(f"{float(ip[i, 0])!r}\n" for i in range(height))      # :451-455
        s1 = None                                                 # :456
        if width == 2:                                            # :457
            s1 = first                                            # :458
            s2 = "".join(f"{float(ip[i, 1])!r}\n" for i in range(height))     # :459-464
        else:
            s2 = first                                            # :466
        if s1 is not None:                                        # :467
            self.gd.get_text_area1().text = s1                    # :467-470
        self.gd.get_text_area2().text = s2                        # :472-474
        _imported_values = True                                   # :475

    def calibrate(self, imp):
        """calibrate(ImagePlus), Calibrator.java:137-219.

        **`cal.equals(calOrig)` is the guard that makes this row's cell a dash** (`:196`):
        `setFunction(NONE, …)` resets `valueUnit` to the class default (`:298-303`) and
        `:194` puts the dialog's unit straight back, so on an image whose unit was already
        the default the two calibrations compare equal and `setCalibration` is never
        called. The row runs, writes nothing, and `command-effects.tsv:355` says `-`.

        **`imp.setGlobalCalibration(global2?cal:null)` at `:199` is where a *ticked* box
        stops**, and `GLOBAL_CALIBRATION_ABSENT` is the reason.
        """
        cal = imp.calibration                                     # :138
        cal_orig = cal.copy()                                     # :139
        function = cal_module.NONE                                # :140
        is_16_bits = imp.image_type == GRAY16                     # :141
        parameters = None                                         # :142
        x = None                                                  # :143
        y = None                                                  # :143
        zero_clip = False                                         # :144
        self.curve_fitter = None                                  # :145
        if self.choice_index <= 0:                                # :146
            if (self.old_function == cal_module.NONE              # :147
                    and _y_text != "" and _x_text != ""):
                IJ.error("Calibrate", "Please select a function")  # :148
                return                                            # :149
            function = cal_module.NONE                            # :151
        elif self.choice_index <= N_FITS:                         # :152
            function = self.choice_index - 1                      # :153
            x = get_data(_x_text)                                 # :154
            y = get_data(_y_text)                                 # :155
            if cal.is_signed_16bit() or imp.get_property("WasSigned") is not None:  # :156
                x = [xi + 32768.0 for xi in x]                    # :157-158
                imp.set_property("WasSigned", "WasSigned")        # :159
            if not self.validate_x_values(imp, x):                # :161
                return                                            # :162
            if not cal.calibrated() or len(y) != 0 or function != self.old_function:  # :163
                parameters = self.do_curve_fitting(x, y, function)  # :164
                if parameters is None:                            # :165
                    IJ.error(self.curve_fit_error)                # :166
                    function = cal_module.NONE                    # :167
                    return                                        # :168
            if not is_16_bits and function != cal_module.STRAIGHT_LINE:  # :171
                zero_clip = True                                  # :172
                for yi in y:                                      # :173
                    if yi < 0.0:                                  # :174
                        zero_clip = False                         # :174
        elif self.choice_index == self.inverter_index():          # :176
            function = cal_module.STRAIGHT_LINE                   # :177
            parameters = [65535.0 if is_16_bits else 255.0, -1.0]  # :178-183
            self.unit = "Inverted Gray Value"                     # :184
        elif self.choice_index == self.od_index():                # :185
            if is_16_bits:                                        # :186
                IJ.error("Calibrate",
                         "Uncalibrated OD is not supported on 16-bit images.")  # :187
                return                                            # :188
            function = cal_module.UNCALIBRATED_OD                 # :190
            self.unit = "Uncalibrated OD"                         # :191
        cal.set_function(function, parameters, self.unit, zero_clip)         # :193
        if function == cal_module.NONE:                           # :194
            cal.set_value_unit(self.unit)                         # :195
        if not cal.equals(cal_orig):                              # :196
            imp.set_calibration(cal)                              # :197
        bit_depth = (imp.bit_depth() if hasattr(imp, "bit_depth")  # :198
                     else imp.get_bit_depth())
        if self.global2:                                          # :199
            raise NotTranscribed(f"PyFiji has no {GLOBAL_CALIBRATION_ABSENT}")
        # `:199`'s false arm is `setGlobalCalibration(null)`, faithfully nothing in a
        # runtime with no global calibration to clear — `ij1/scale_dialog.py:113` is the
        # same pair of lines on the other row that could write one.
        if (function != cal_module.NONE and bit_depth != 8        # :200
                and imp.n_channels == 1
                and not (bit_depth == 16 and prefs.get(prefs.DEFAULT_16BIT_RANGE) > 0)):
            stats = imp.get_raw_statistics()                      # :201
            dmin, dmax = imp.display_range()                      # :202
            if dmin < stats.min or dmax > stats.max:              # :202
                imp.reset_display_range()                         # :203
                imp.update_and_draw()                             # :204
        # `:207-210`'s `global2 || global2!=global1` is `False || False!=False`, so this row
        # always takes the `else` and repaints its own window.
        imp.repaint_window()                                      # :210
        if function != cal_module.NONE and self.show_plot_flag:   # :213
            if self.curve_fitter is not None:                     # :214
                fitter_mod.plot(self.curve_fitter, bit_depth == 8)  # :215
            else:                                                 # :216
                self.show_plot(x, y, cal, self.fit_goodness)      # :217

    def validate_x_values(self, imp, x) -> bool:
        """validateXValues(ImagePlus, double[]), Calibrator.java:221-237."""
        bit_depth = (imp.bit_depth() if hasattr(imp, "bit_depth")  # :222
                     else imp.get_bit_depth())
        if bit_depth == 32 or x is None:                          # :223
            return True                                           # :224
        max_val = 255                                             # :225
        if bit_depth == 16:                                       # :226
            max_val = 65535                                       # :227
        for val in x:                                             # :228
            if val < 0 or val > max_val:                          # :229
                title = ("8-bit" if bit_depth == 8 else "16-bit") + " Calibration"  # :230
                msg = ("Measured (uncalibrated) values in the left\n"
                       "column must be in the range 0-")          # :231
                IJ.error(title, msg + f"{max_val}.")              # :232
                return False                                      # :233
        return True                                               # :236

    def do_curve_fitting(self, x, y, fit_type: int):
        """doCurveFitting(double[], double[], int), Calibrator.java:239-276."""
        if len(x) != len(y) or len(y) == 0:                       # :240
            msg = (                                               # :242-250
                "To create a calibration curve, the left column must\n"
                "contain a list of measured mean pixel values and the\n"
                "right column must contain the same number of calibration\n"
                "standard values. Use the Measure command to add mean\n"
                "pixel value measurements to the left column.\n"
                " \n"
                f"    Left column: {len(x)} values\n"
                f"    Right column: {len(y)} values\n"
            )
            IJ.error("Calibrate", msg)                            # :241
            return None                                           # :251
        cf = curve_fitter.CurveFitter(x, y)                       # :261
        cf.do_fit(fit_type, _show_settings)                       # :262
        if cf.get_status() == minimizer.INITIALIZATION_FAILURE:   # :263
            self.curve_fit_error = cf.get_status_string()         # :264
            return None                                           # :265
        if options_mod.debug_mode:                                # :267
            IJ.log(cf.get_result_string())
        n_params = cf.get_num_params()                            # :268
        p = cf.get_params()                                       # :269
        self.fit_goodness = d2s(cf.get_r_squared(), 6)            # :270
        self.curve_fitter = cf                                    # :271
        return [float(p[i]) for i in range(n_params)]             # :272-275

    def show_plot(self, x, y, cal, r_squared) -> None:
        """showPlot(double[], double[], Calibration, String), Calibrator.java:278-326."""
        if not self.show_plot_flag or not cal.calibrated():       # :279
            return                                                # :280
        ctable = cal.c_table()                                    # :282
        if len(ctable) == 256:                                    # :283-289
            xmin, xmax = 0, 255
        else:
            xmin, xmax = 0, 65535
        n_pts = 256                                               # :290
        px = np.array([np.float32((i / 255.0) * xmax) for i in range(n_pts)],
                      dtype=np.float32)                           # :291-294
        py = np.array([ctable[int(px[i])] for i in range(n_pts)],
                      dtype=np.float32)                           # :292-296
        ymin, ymax = curve_fitter._min_max(py)                    # :297-299
        fit = cal.function                                        # :300
        unit = cal.value_unit                                     # :301
        plot_obj = plot_mod.Plot("Calibration Function", "pixel value", unit, px, py)  # :302
        plot_obj.set_limits(xmin, xmax, ymin, ymax)               # :303
        if x is not None and y is not None and len(x) > 0 and len(y) > 0:  # :304
            plot_obj.add_points(x, y, None, plot_mod.CIRCLE)      # :305
        p = cal.coefficients                                      # :306
        if fit <= curve_fitter.LOG2:                              # :307
            self.draw_label(plot_obj, curve_fitter.F_LIST[fit])   # :308
            self.ly += 0.04                                       # :309
        if p is not None:                                         # :311
            np_len = len(p)                                       # :312
            self.draw_label(plot_obj, "a=" + d2s(p[0], 6, 10))    # :313
            self.draw_label(plot_obj, "b=" + d2s(p[1], 6, 10))    # :314
            if np_len >= 3:                                       # :315
                self.draw_label(plot_obj, "c=" + d2s(p[2], 6, 10))  # :316
            if np_len >= 4:                                       # :317
                self.draw_label(plot_obj, "d=" + d2s(p[3], 6, 10))  # :318
            if np_len >= 5:                                       # :319
                self.draw_label(plot_obj, "e=" + d2s(p[4], 6, 10))  # :320
            self.ly += 0.04                                       # :321
        if r_squared is not None:                                 # :323
            self.draw_label(plot_obj, "R^2=" + r_squared)         # :324
            r_squared = None                                      # :324
        plot_obj.show()                                           # :325

    def draw_label(self, plot_obj, label: str) -> None:
        """drawLabel(Plot, String), Calibrator.java:328-331."""
        plot_obj.add_label(self.lx, self.ly, label)               # :329
        self.ly += 0.08                                           # :330


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one row, and it **runs** as of [#562](https://github.com/aseeber/PyFiji/issues/562).
#:
#: ~~*"**No `MENU_ROWS` and no `MENU_COMMAND`**: `_register_module` reads that as a module
#: which registers a refusal and no command. The value is
#: `generic_dialog.GenericDialog.TEXT_AREAS_ABSENT` by way of `GLOBAL_CALIBRATION_ABSENT`
#: above — shared with the method that raises it, which is `roi_enlarger.py`'s arrangement
#: and for its reason: the widget is the dialog's, not this class's, so the sentence lives
#: where the widget does."*~~ — the sharing was right and it is what let the whole entry go
#: in one edit when the widget landed.
#:
#: **What is left of that sentence is `GLOBAL_CALIBRATION_ABSENT`, and it is not a gap** —
#: it stands on `calibrate:199`'s `true` arm, which a click reaches only by ticking *Global
#: calibration*, and `:101` clears that box for every macro. `ij1/scale_dialog.py` is the
#: precedent with the same checkbox and the same ADR 0007 §7 conflict, two rows apart.
#:
#: **No `BUILT_LABELS`** — `executer.is_built`'s `built is None` fallthrough.
MENU_ROWS = {
    "Calibrate...": "",                            # Menus.java:219
}

MENU_COMMAND = Calibrator
