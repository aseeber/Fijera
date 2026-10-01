"""TRANSCRIPTION — ij/plugin/filter/ParticleAnalyzer.java, `Analyze ▸ Analyze Particles...`.

1244 lines, one row, and **the only thing its measured click left behind is a selection the
class saved in order to put back**. For
[#301](https://github.com/aseeber/PyFiji/issues/301); findings in
`docs/wayfinder/analyze-rows.md`.

    Analyze ▸ Analyze Particles...    ij.plugin.filter.ParticleAnalyzer    Menus.java:211

Not an `IJ_Props.txt` row — see `ij1/scale_dialog.py`'s docstring for why the `Analyze`
menu's own items cite `Menus.addPlugInItem` instead.

THE CELL IS ONE TERM AND IT IS A GUARD THAT DID NOT FIRE
========================================================
`docs/wayfinder/command-effects.tsv:348` is `OK` on both specimens, 11 ms and 12 ms, and
the whole observable is

    img.roi=0:32,32,16,16>none

on each. No `rt` term, no new window, no pixel: the shipped defaults are *Show: Nothing*
with `Display results` and `Summarize` clear, so the analysis runs into a `ResultsTable`
nobody displays. One term, and it takes two statements in two methods to explain:

* `analyze:650` is `imp.deleteRoi()`, unconditional, after the scan loop. The class clears
  the selection because the next thing it may do is install a particle's outline.
* `run(ImageProcessor):282` is `if (slice==imp.getStackSize())`, and **inside that guard is
  `if (saveRoi!=null) imp.setRoi(saveRoi);`** — the restore.

`setup:258` saved that selection. `processStack` is false, because ADR 0014's arm answers
**No** to *Process Stack?*, so `PlugInFilterRunner` calls `run` once and `slice` is 1 while
`getStackSize()` is 17 on specimen a and 16 on specimen b. The guard is false on both, the
restore never runs, and the row's entire measured effect is the half of a save-and-restore
pair that executed.

**That is a stack-only defect and the cell proves it on two stacks and neither of them a
single image.** On a one-slice image `slice==1==getStackSize()` and the selection comes
back; `restores_selection` below is the predicate, one line, and it is the oracle for a
sentence that would otherwise be a reading of somebody's source.

WHERE THE CLICK STOPS HERE, WHICH IS THE LAST WIDGET OF THE DIALOG
==================================================================
`showDialog:360` is `gd.addCheckboxGroup(5, 2, labels, states)` — the nine options in a
five-by-two grid. `GenericDialog.addCheckboxGroup` has been in the vocabulary since
[#307](https://github.com/aseeber/PyFiji/issues/307) and this row is its third.

Everything above it is built and transcribed: the two `addStringField`s, the `addChoice`,
the calibrated-units arm and the nine labels and states themselves. So this dialog is one
widget short of drawable, and the widget is the last one it asks for — which is the same
shape `ij1/scale_dialog.py` and `ij1/calibrator.py` report from the same menu, with a
different missing widget each.

**Pricing this row by its class would have got the answer upside down**, which is #365's and
#335's recurring finding and this ticket's fourth instance: 1244 lines, a wand tracer, a
flood filler and an ellipse fitter, and the row stops on a checkbox grid. The three sibling
rows of this menu are 486, 209 and 191 lines and stop in exactly the same place — inside
`GenericDialog`, on a widget.

THE NINE BOXES DO NOT OPEN THE WAY ij1 DECLARES THEM
=====================================================
`staticOptions` is `Prefs.getInt("ap.options", CLEAR_WORKSHEET)` (`:98`), so the dialog's
nine ticks come out of `IJ_Prefs.txt` and the class default is one bit.
`docs/wayfinder/ij-prefs-fixture.txt:151` is `ap.options=264257`, and

    264257 = 262144 + 2048 + 64 + 1 = OVERLAY | ADD_TO_MANAGER | CLEAR_WORKSHEET | SHOW_RESULTS

so on the team's desktop four boxes open ticked — *Display results*, *Clear results*,
*Overlay*, *Add to Manager* — where a fresh install opens one. That is
[#370](https://github.com/aseeber/PyFiji/issues/370)'s inverted-default finding again and
`prefs.AP_OPTIONS` carries the arithmetic; `checkbox_states` below is where the two words
are turned into nine booleans, and both are graded in `tests/test_analyze_rows.py`.

**It changes nothing about this row's cell**, and saying so is the point of measuring it:
the reference drives through `IJ.run`, where `getNextBoolean` answers *is this label in the
options string* and none of them is, so every box reads clear whatever the file says. The
preference decides what a **user** of this desktop would have seen, and the instrument's arm
decides what the cell recorded. #370 is the ticket that separated those two readings.

NOT TRANSCRIBED, each named where it is: `analyze` and everything under it — the scan loop
(`:623-645`), `analyzeParticle`, `eraseOutsideRoi`, `saveResults` and the `ij.process.Wand`
and `ij.process.FloodFiller` drive that make a particle out of a threshold crossing; the
eight `showChoice` output images (`:609`, and `ImageStack outlines` at `:135`); the summary
table (`updateSliceSummary:664-`), which wants a displayed one; `ij.plugin.frame.RoiManager`
(`:655`); and the RGB arm at `:275-279`, which reads a `"Mask"` property off the image.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import macro
from pyfiji.ij1 import prefs
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ, d2s
from pyfiji.ij1.results_table import d2s as rt_d2s
from pyfiji.ij1.shortfall import NotTranscribed

# ParticleAnalyzer.java:32-88 — the option bits, in ij1's own order. Every one of them is
# public and five have no checkbox: `SHOW_SUMMARY` is marked obsolete at `:34`,
# `SHOW_OUTLINES`, `SHOW_ROI_MASKS`, `SHOW_MASKS` and `SHOW_OVERLAY_*` are the *Show:*
# choice's arms reached through the constructor rather than through the dialog, and
# `SHOW_PROGRESS`, `FOUR_CONNECTED` and `IN_SITU_SHOW` are macro-only.
SHOW_RESULTS = 1                                                  # :32
SHOW_SUMMARY = 2                                                  # :35
SHOW_OUTLINES = 4                                                 # :38
EXCLUDE_EDGE_PARTICLES = 8                                        # :41
SHOW_ROI_MASKS = 16                                               # :44
SHOW_PROGRESS = 32                                                # :47
CLEAR_WORKSHEET = 64                                              # :50
RECORD_STARTS = 128                                               # :53
DISPLAY_SUMMARY = 256                                             # :56
SHOW_NONE = 512                                                   # :60
INCLUDE_HOLES = 1024                                              # :63
ADD_TO_MANAGER = 2048                                             # :66
SHOW_MASKS = 4096                                                 # :69
FOUR_CONNECTED = 8192                                             # :72
IN_SITU_SHOW = 16384                                              # :75
SHOW_OVERLAY_OUTLINES = 32768                                     # :78
SHOW_OVERLAY_MASKS = 65536                                        # :81
COMPOSITE_ROIS = 131072                                           # :84
OVERLAY = 262144                                                  # :87

#: `:92-93` — the two size bounds. `DEFAULT_MAX_SIZE` is `Double.POSITIVE_INFINITY`, and
#: `showDialog:315-316` rewrites a stored `999999` into it, which is ij1 migrating the
#: literal an older version wrote into the preference file.
DEFAULT_MIN_SIZE = 0.0                                            # :92
DEFAULT_MAX_SIZE = math.inf                                       # :93

#: `:99-101` — the *Show:* choice. Two lists and a permutation, not one list: `showStrings`
#: is the **constant order** the `showChoice` field uses and `showStrings2` is the **display
#: order** the dialog draws, with `showStringOrder` mapping the second onto the first
#: (`:404`). So `staticShowChoice` and the choice's index are different numbers, and reading
#: either as the other silently selects Overlay where Outlines was asked for.
SHOW_STRINGS = ("Nothing", "Outlines", "Bare Outlines", "Ellipses",
                "Masks", "Count Masks", "Overlay", "Overlay Masks")      # :99
SHOW_STRINGS2 = ("Nothing", "Overlay", "Overlay Masks", "Outlines",
                 "Bare Outlines", "Ellipses", "Masks", "Count Masks")    # :100
SHOW_STRING_ORDER = (0, 6, 7, 1, 2, 3, 4, 5)                             # :101

#: `:351-359` — the nine checkbox labels, in the order `addCheckboxGroup(5, 2, ...)` lays
#: them out. Ten slots are allocated (`:349-350`) and nine are filled; the tenth is `null`,
#: which `GenericDialog.addCheckboxGroup` skips, so the grid's last cell is empty. Held
#: beside the bits rather than inside `checkbox_states` so that a reader can see the pairing
#: is positional and not by name.
CHECKBOX_LABELS = ("Display results", "Exclude on edges", "Clear results",
                   "Include holes", "Summarize", "Overlay", "Add to Manager",
                   "Composite ROIs", "Record starts")
CHECKBOX_BITS = (SHOW_RESULTS, EXCLUDE_EDGE_PARTICLES, CLEAR_WORKSHEET,
                 INCLUDE_HOLES, DISPLAY_SUMMARY, OVERLAY, ADD_TO_MANAGER,
                 COMPOSITE_ROIS, RECORD_STARTS)

#: ~~The mechanism this row waits on.~~ What `showDialog` refuses with, and since
#: [#502](https://github.com/aseeber/PyFiji/issues/502) it is **not** a
#: `command_survey.MECHANISM_NAMES` name and this row is **not** a `MENU_GAPS` entry: the
#: sentence named `GridBagLayout's column-growth pass`, and that pass gates a *click*, where
#: the arm `command-effects.tsv:348` measures goes through `GenericDialog.showDialog`'s macro
#: return at `:1509-1512` and lays nothing out. What stands between this row and
#: `img.roi=0:32,32,16,16>none` is the rest of its own class, in two places — `showDialog`
#: below `:360`, and then `ANALYSIS_ABSENT` in `run(ImageProcessor)`.
#:
#: The geometry is kept because it is a measurement and `tests/test_analyze_rows.py` makes
#: it: the 5x2 grid at `:360` is a Panel spanning both columns needing 240 px where they
#: give 196 on ij1's own advances, 268 against 238 at seven pixels a character, and 44
#: against 42 with a zero-width measurer. What changed is that it is the price of **drawing**
#: this dialog and not the price of this row.
NOT_TRANSCRIBED_SENTENCE = (
    "the rest of ParticleAnalyzer.showDialog, from :360 down: the 5x2 grid of option "
    "boxes, the four widgets below it and the eleven getNext* reads that fill "
    "staticMinSize, staticMaxSize and staticOptions. Every widget above it was already "
    "built and the grid itself has been since "
    "[#378](https://github.com/aseeber/PyFiji/issues/378), so the nine labels and the nine "
    "states are computed here and nothing places them -- ij1 allocates ten slots and fills "
    "nine (:349-359), and the null tenth is a grid cell the layout skips. Below that is "
    "ANALYSIS_ABSENT, which is the row's second wall and the larger one. A click cannot be "
    "drawn at all until GridBagLayout's column-growth pass lands, which is a fact about "
    "this dialog and not about this row: the measured arm returns above the layout")

#: `:96-98` — `staticMinSize`, `staticMaxSize` and `staticOptions`, and only the third has a
#: preference behind it. `None` until first asked, which is `plot_window._load`'s shape and
#: for its reason: ij1 reads `ap.options` in a static field initialiser and a Python module
#: body runs at import, so a read here would serve a preference before `prefs.load` could be
#: called and `prefs.PrefsLoadedTooLate` is what says so.
_static_options: int | None = None
_static_min_size = DEFAULT_MIN_SIZE                               # :96
_static_max_size = DEFAULT_MAX_SIZE                               # :97
_static_min_circularity = 0.0                                     # :102
_static_max_circularity = 1.0                                     # :102
_static_show_choice = 0                                           # :105, NOTHING
_pixel_units = False                                              # :95


def static_options() -> int:
    """`ParticleAnalyzer.staticOptions`, `:98`, deferred to first ask.

        private static int staticOptions = Prefs.getInt(OPTIONS, CLEAR_WORKSHEET);

    `plot_window.plot_width`'s arrangement exactly: one read, memoised, so that every caller
    in a process sees the launch the file was read at and none of them reads it at import.

    **The key is `ap.options` with no leading dot and that is load-bearing.**
    `Prefs.set(String,…)` refuses a key without a dot and stores under `"."+key`
    (`Prefs.java:226-233`), so this preference is reachable by neither `Prefs.set` nor
    `savePluginPrefs`: `ParticleAnalyzer.savePreferences:1241` puts it into the properties
    object directly, from `Prefs.savePreferences:516`. `prefs.AP_OPTIONS`' note carries the
    consequence, which is that it sits in the file's undotted block beside `measurements`.
    """
    global _static_options
    if _static_options is None:
        _static_options = prefs.get(prefs.AP_OPTIONS)             # :98
    return _static_options


def checkbox_states(options: int) -> list[bool]:
    """`showDialog:351-359` — the nine ticks, from the one options word.

        labels[0]="Display results"; states[0] = (options&SHOW_RESULTS)!=0;
        labels[1]="Exclude on edges"; states[1]=(options&EXCLUDE_EDGE_PARTICLES)!=0;
        ... nine of these ...

    Nine masks and nothing else, which is why this is worth having as a function: it is the
    whole of what `ap.options` means, and the two words that matter — ij1's `CLEAR_WORKSHEET`
    default and the team's measured `264257` — select different arms of it. See the module
    docstring and `prefs.AP_OPTIONS`.

    **The order is the grid's, not the bits'.** `addCheckboxGroup(5, 2, ...)` fills five rows
    of two column-major-looking but in fact row-major order, so *Display results* and
    *Exclude on edges* share the first row while their bit values are 1 and 8. Listing them
    by bit would draw a different dialog.
    """
    return [(options & bit) != 0 for bit in CHECKBOX_BITS]


def size_strings(unit_squared: float, min_size: float, max_size: float) -> tuple[str, str]:
    """`showDialog:321-339` — the *Size* field's `min-max` text.

        int places = 0;
        double cmin = minSize*unitSquared;
        if ((int)cmin!=cmin) places = 2;
        double cmax = maxSize*unitSquared;
        if ((int)cmax!=cmax && cmax!=DEFAULT_MAX_SIZE) places = 2;
        String minStr = ResultsTable.d2s(cmin,places);
        if (minStr.indexOf("-")!=-1) { for (int i=places; i<=6; i++) { ... } }

    **The loop is a hunt for a spelling with no minus sign in it**, and it is not about
    negative numbers: `ResultsTable.d2s` switches to scientific notation for a small
    magnitude, and `1.0E-4` contains a hyphen that the `min-max` field would then split on.
    So ij1 adds decimal places until the string stops containing one, up to six, and gives
    up silently after that. Transcribed with the give-up arm, because the field it writes
    into is parsed by `Tools.split(size, " -")` at `:374`.

    `cmax!=DEFAULT_MAX_SIZE` is the infinity guard: `d2s(Infinity, 0)` is `"Infinity"` and
    `(int)Infinity!=Infinity` is true, so without it the default upper bound would print
    with two decimals. `ij1/results_table.py:308` is the function that already owns the
    three non-finite spellings.

    On an uncalibrated image `unitSquared` is 1.0 and the defaults are 0 and infinity, so
    the measured dialog's field reads `0-Infinity`.
    """
    places = 0                                                    # :321
    cmin = min_size * unit_squared                                # :322
    if int(cmin) != cmin:                                         # :323
        places = 2
    cmax = max_size * unit_squared                                # :324
    if not math.isinf(cmax) and int(cmax) != cmax and cmax != DEFAULT_MAX_SIZE:   # :325
        places = 2
    min_str = rt_d2s(cmin, places)                                # :326
    if "-" in min_str:                                            # :327
        for i in range(places, 7):                                # :328
            min_str = rt_d2s(cmin, i)                             # :329
            if "-" not in min_str:                                # :330
                break
    max_str = rt_d2s(cmax, places)                                # :333
    if "-" in max_str:                                            # :334
        for i in range(places, 7):                                # :335
            max_str = rt_d2s(cmax, i)                             # :336
            if "-" not in max_str:                                # :337
                break
    return min_str, max_str


def restores_selection(slice_index: int, stack_size: int) -> bool:
    """`run(ImageProcessor):282` — whether this call puts the saved selection back.

        if (slice==imp.getStackSize()) {
            imp.updateAndDraw();
            if (saveRoi!=null) imp.setRoi(saveRoi);
            if (processStack) imp.setSlice(saveSlice);
        }

    One comparison, and it is the whole of this row's measured cell. `analyze:650` deletes
    the selection on every call; this guard is the only thing that puts it back, and it is
    written for the *stack* case — the last of N calls tidies up after all of them. Answer
    **No** to *Process Stack?* on a stack and `PlugInFilterRunner` makes one call with
    `slice` at 1, so on any stack of more than one slice the tidy-up is skipped and the
    selection stays deleted.

    A function rather than an inline test because it is the claim
    `docs/wayfinder/analyze-rows.md` makes and because a predicate can be graded on the two
    specimens the reference used and on the single-slice case it did not:
    `restores_selection(1, 1)` is `True` and `restores_selection(1, 17)` is `False`.

    **Not a bug this port may fix.** ADR 0001 is fidelity to a running Fiji, and the cell is
    the evidence that 1.54p behaves this way.
    """
    return slice_index == stack_size


def update_macro_options() -> bool:
    """updateMacroOptions, ParticleAnalyzer.java — the old-macro rewrite, `:296-297`.

        String options = Macro.getOptions();
        options = options.replace("show=[Overlay Outlines]", "show=Overlay");
        Macro.setOptions(options);
        int index = options.indexOf("maximum=");
        if (index==-1) return false;
        ... options = "size="+min+"-"+max+options.substring(index, len); ...

    Two migrations of a recorded macro, and the return value says which one ran. The first
    is unconditional and renames a *Show:* value the choice list no longer spells that way.
    The second turns a pre-1.42 `minimum=`/`maximum=` pair into the modern `size=min-max`
    field, and `showDialog:298` reads its `true` as *this is an old macro, so treat sizes as
    pixels* — which is the only caller of that bit.

    **The index walk looks for the end of the `maximum=` value and gives up at the last
    character** (`index==len-1`), so a macro whose options string *ends* with `maximum=` is
    left alone rather than rewritten into a truncated one. Transcribed as written; the two
    `return false`s mean different things and only the first means *there was nothing to
    migrate*.

    Reachable only under macro options, which is the arm the reference drives
    (`docs/wayfinder/the-macro-fork.md`), and its `size=` result is what
    `showDialog:367`'s `getNextString` would then read.
    """
    options = macro.get_options()                                 # :getOptions
    options = options.replace("show=[Overlay Outlines]", "show=Overlay")
    macro.set_options(options)
    index = options.find("maximum=")
    if index == -1:
        return False
    index += 8
    length = len(options)
    while index < length - 1 and options[index] != " ":
        index += 1
    if index == length - 1:
        return False
    minimum = int(_parse_double(macro.get_value(options, "minimum", "1")))
    maximum = int(_parse_double(macro.get_value(options, "maximum", "999999")))
    options = f"size={minimum}-{maximum}" + options[index:length]
    macro.set_options(options)
    return True


def _parse_double(s):
    """`Tools.parseDouble(String)` — NaN rather than an exception (`Tools.java:78-85`).

    `folder_opener._parse_double` is the same three lines one module over, and they are
    kept apart rather than shared because both are private in their own class in ij1 too:
    `ij.util.Tools` has no module here, and a `tools.py` created to hold one method would
    be a file this package's walk has to import for every row.
    """
    try:
        return float(s)
    except (TypeError, ValueError):
        return float("nan")


#: What `run(ImageProcessor)` refuses with. **Not a `MENU_GAPS` entry and therefore not a
#: `command_survey.MECHANISM_NAMES` name**: no click reaches it, because the dialog in
#: `setup` refuses first, and a second name in the queue with no row behind it is dead
#: vocabulary. `batch_converter.CONVERSION_ABSENT`'s rule.
ANALYSIS_ABSENT = (
    "ParticleAnalyzer.analyze (:573-661), the scan that turns a threshold crossing into a "
    "particle. It drives ij.process.Wand through analyzeParticle once per unvisited "
    "in-range pixel, fills the traced outline with a colour outside the range so the scan "
    "cannot re-enter it, and measures each one through ij.plugin.filter.Analyzer. "
    "ij1/wand.py and ij1/polygon_filler.py are both here and neither is wired to the "
    "other; eraseOutsideRoi, the eight showChoice output images and the ImageStack of "
    "outlines are not here at all. Only a thresholded image reaches it")


class ParticleAnalyzer:
    """ParticleAnalyzer, ParticleAnalyzer.java:29-1244 — a `PlugInFilter` and a
    `Measurements`, with three public constructors and a public `analyze` beside the row.

    **The dialog is in `setup`, not in `run`**, which makes this class the odd one of the
    three `PlugInFilter`s this ticket answers: `ScaleDialog` and `Calibrator` both show
    theirs from `run(ImageProcessor)`. The consequence is real rather than stylistic —
    `setup` returns a flag word that `IJ.setupDialog` has already turned into a *Process
    Stack?* answer (`:255`), so the number of times `run` is called is decided **after** the
    options dialog and by a second dialog. `restores_selection` above is what that decision
    reaches.
    """

    def __init__(self):
        self.arg = None
        self.imp = None
        self.slice = 1                                            # :237
        self.process_stack = False
        self.save_roi = None
        self.save_slice = 1
        self.canceled = False
        #: What `show_dialog` had computed when it reached `:360`. Not ij1's; see
        #: `scale_dialog.ScaleDialog.pending` for the arrangement and its reason.
        self.pending = None

    def setup(self, arg, imp):
        """ParticleAnalyzer.setup, ParticleAnalyzer.java:238-267 — **the row, and the
        dialog is the fourth statement.**

            this.arg = arg; this.imp = imp;
            IJ.register(ParticleAnalyzer.class);
            if (imp==null) { IJ.noImage(); return DONE; }
            if (imp.getBitDepth()==24 && !isThresholdedRGB(imp)) { IJ.error(...); return DONE; }
            if (!showDialog()) return DONE;

        Two guards before the dialog and both are reachable. The RGB one is the interesting
        half: an RGB image is refused unless it carries a `"Mask"` property put there by
        `Image ▸ Adjust ▸ Color Threshold...` — which is `ij1/color_thresholder.py`, the row
        #316 landed, and whose own cell is the error it shows a *non*-RGB image. So the two
        rows guard on opposite sides of the same type and each one's measured observable is
        the other's precondition.

        **Neither guard fires on either specimen**: both are single-channel stacks with a
        threshold set, so the click reaches `showDialog` and stops inside it.
        """
        self.arg = arg                                            # :239
        self.imp = imp                                            # :240
        # `:241` — `IJ.register`, a class-loader pin; see `scale_dialog.ScaleDialog.setup`.
        if imp is None:                                           # :242
            IJ.no_image()                                         # :243
            return 4096                                           # :244, PlugInFilter.DONE
        if imp.bit_depth() == 24 and not _is_thresholded_rgb(imp):            # :246
            IJ.error("Particle Analyzer",                         # :247
                     "RGB images must be thresholded using\nImage>Adjust>Color Threshold.")
            return 4096                                           # :250
        self.show_dialog()                                        # :252
        return 4096                                               # unreachable; :253 next

    def show_dialog(self):
        """ParticleAnalyzer.showDialog, ParticleAnalyzer.java:290-362 — **stops at `:360`.**

        Everything above the raise is the dialog's seed and all of it is inspectable
        afterwards through `self.pending`: the size field's text, the circularity field's,
        the *Show:* list and its selection, and the nine labels paired with the nine states
        `ap.options` produced. A later ticket that builds the widget inherits them graded.

        **`cal.scaled()` decides whether there are nine widgets or ten** (`:343-346`): the
        *Pixel units* checkbox exists only on a calibrated image, which is
        `prefs.ENLARGER_PIXELS`' shape one menu over and the reason `getNextBoolean`'s
        reading order at `:368-369` is conditional too. Both ADR 0014 specimens are
        uncalibrated, so the measured dialog has nine.
        """
        cal = self.imp.calibration if self.imp is not None else None          # :291
        unit_squared = (cal.pixel_width * cal.pixel_height) if cal else 1.0   # :292
        if _pixel_units:                                          # :293
            unit_squared = 1.0                                    # :294
        m_options = macro.get_options()                           # :295
        min_size, max_size = _static_min_size, _static_max_size
        min_circularity, max_circularity = _static_min_circularity, _static_max_circularity
        show_choice = _static_show_choice
        if m_options is not None:                                 # :296
            old_macro = update_macro_options()                    # :297
            if old_macro:                                         # :298
                unit_squared = 1.0
            # `:299-304` — the three `contains` tests seed `inSituShow`, `recordStarts` and
            # the four-connected wand mode, none of which the dialog offers.
            min_size, max_size = DEFAULT_MIN_SIZE, DEFAULT_MAX_SIZE           # :305
            min_circularity, max_circularity = 0.0, 1.0           # :306
            show_choice = 0                                       # :307, NOTHING
        gd = GenericDialog("Analyze Particles")                   # :309
        options = static_options()                                # :317
        unit = cal.get_unit() if cal else "pixel"                 # :318
        scaled = cal.scaled() if cal else False                   # :319
        units = unit + "^2"                                       # :320
        if max_size == 999999:                                    # :315
            max_size = DEFAULT_MAX_SIZE                           # :316
        min_str, max_str = size_strings(unit_squared, min_size, max_size)     # :321-339
        if scaled:                                                # :340
            gd.set_insets(5, 0, 0)                                # :341
        gd.add_string_field(f"Size ({units}):", f"{min_str}-{max_str}", 12)   # :342
        if scaled:                                                # :343
            gd.set_insets(0, 40, 5)                               # :344
            gd.add_checkbox("Pixel units", _pixel_units)          # :345
        circularity = f"{d2s(min_circularity)}-{d2s(max_circularity)}"        # :347
        gd.add_string_field("Circularity:", circularity, 12)      # :347
        gd.add_choice("Show:", list(SHOW_STRINGS2), SHOW_STRINGS[show_choice])   # :348
        states = checkbox_states(options)                         # :351-359
        self.pending = (f"{min_str}-{max_str}", circularity,
                        SHOW_STRINGS[show_choice], list(CHECKBOX_LABELS), states)
        # The raise is here rather than behind a `_refuse` helper; `ij1/scale_dialog.py`
        # carries the reason, which `tools/mechanism_reach.py` supplied by going red.
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")      # :360

    def run(self, ip):
        """ParticleAnalyzer.run, ParticleAnalyzer.java:269-287 — the per-slice call.

        Unreachable from a click, because `setup` refuses above it, and transcribed as far
        as the refusal because `:282` is where this row's whole measured cell comes from.
        `restores_selection` is that comparison lifted out; the module docstring is the
        reading.
        """
        if self.canceled:                                         # :270
            return                                                # :271
        self.slice += 1                                           # :272
        if self.imp.get_stack_size() > 1 and self.process_stack:  # :273
            self.imp.set_slice(self.slice)                        # :274
        raise NotTranscribed(f"PyFiji has no {ANALYSIS_ABSENT}")  # :275-286


def _is_thresholded_rgb(imp):
    """isThresholdedRGB, ParticleAnalyzer.java — the RGB guard's second conjunct.

        ImageProcessor mask = (ImageProcessor)imp.getProperty("Mask");
        ... return mask is a ByteProcessor of the image's size ...

    An RGB image is analysable only if something put a binary mask on it as an image
    property, and the only thing that does is `ij.plugin.frame.ColorThresholder`. PyFiji's
    `ij1/color_thresholder.py` refuses every non-RGB image at `:96-98` and has no path that
    sets this property, so the answer here is **False** for every RGB image this
    application can produce — the constant with a citation, which is
    `straightener.py:30-37`'s reading of a test whose subject has no door.
    """
    return False


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: ~~**No `MENU_ROWS` and no `MENU_COMMAND`**: `_register_module` reads that as a module
#: which registers a refusal and no command.~~ Since
#: [#502](https://github.com/aseeber/PyFiji/issues/502) there is one of each and an **empty**
#: `BUILT_LABELS`, which is `ij1/avi_writer.py:853-861`'s shape: a one-label module says
#: *this label is an unbuilt arm* by declaring the row and then declaring that nothing in it
#: is built. Without the empty tuple `executer.is_built` answers `True` for a single-label
#: module and the row would read as running, which is #141's eleven rows exactly.
#:
#: The class above is transcribed anyway, for `roi_enlarger.py`'s reason, and here that buys
#: two graded artefacts a refused click never reaches — `checkbox_states`, which is what the
#: team's `ap.options` means, and `restores_selection`, which is what the cell records.
MENU_ROWS = {
    "Analyze Particles...": "",                            # Menus.java:211
}
MENU_COMMAND = ParticleAnalyzer

#: **Empty, deliberately.** See above: the label is in `MENU_ROWS` and not here, so it is
#: `an unbuilt arm` and stays in the backlog.
BUILT_LABELS = ()
