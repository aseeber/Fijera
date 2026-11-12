"""TRANSCRIPTION — ij/plugin/Selection.java, *"the commands in the Edit/Selection submenu"*.

1,106 lines and **twenty rows**, which makes it the third-largest class in Fiji's menu bar by
rows backed (`command_survey --pane mechanism`: `URLOpener` 38, `SimpleCommands` 26, this 20).
`run(String)`'s `arg.equals` chain at `:29-84` is twenty-one branches, and **two** of them are
built here: `"from"`, which is `Edit ▸ Selection ▸ Create Selection` (`IJ_Props.txt:80`,
[#621](https://github.com/aseeber/PyFiji/issues/621)), and `"all"`, which is
`Edit ▸ Selection ▸ Select All` (`IJ_Props.txt` selection01,
[#612](https://github.com/aseeber/PyFiji/issues/612)). A third, `"none"`, is
`Edit ▸ Selection ▸ Select None` (`IJ_Props.txt` selection02): `:45-47`, two `ImagePlus` calls
that both existed before it did.

**THE TWO ARMS ARRIVED FOR UNRELATED REASONS AND NEITHER WOULD HAVE BUILT THE OTHER.** #621
came here from `Create Selection`'s own menu row; #612 came here from
`macros/ShowAllLuts.txt:16`, which is `run("Select All")` once per LUT inside a **macro in
another submenu**, so `Image ▸ Color ▸ Display LUTs` could not finish without an arm of this
class. A module can be a dependency of a row that is nowhere near it, and that is why
`MENU_ROWS` below is read as a set of labels rather than as one submenu's worth.

SEVENTEEN ROWS STAY `NotBuilt` WITH NO SENTENCE, WHICH IS ADR 0018 SECTION 3
=============================================================================
`MENU_ROWS` below holds three labels and `BUILT_LABELS` the same three. The other seventeen are
**not** in `MENU_GAPS` either: ADR 0018 §3 is that a row with no transcription at all refuses
as `NotBuilt` and gets no mechanism sentence, because a sentence is a claim about *where* a
walk stopped and nothing here has walked them. `ij1/rotator.py:489`, `ij1/edm.py:87` and
`ij1/straightener.py:23` are three modules that already name this class for rows of their own
and they are unchanged by either landing.

The arms this port has pieces of, so that the next ticket can price them rather than measure
them again: `"restore"` is one `ImagePlus` method (`:48-49`), `"inverse"` is
`Roi.getInverse` (`:673-682`), `"tobox"` is `roi.getBounds()` (`:1006-1012`),
`"hull"`/`"circle"`/`"ellipse"` are geometry over a `FloatPolygon` this port has in pieces,
and `"mask"`/`"properties"`/`"band"`/`"rotate"`/`"translate"` each want a class named in some
other module's absence list (`ij.gui.RoiProperties` is a `MECHANISM_NAMES` entry of its own).

WHAT `"all"` COSTS, AND THE ONE STATEMENT OF IT THAT CAN REFUSE
===============================================================
`:40-44` is three calls:

    if (imp.okToDeleteRoi()) { imp.saveRoi(); imp.setRoi(0,0,imp.getWidth(),imp.getHeight()); }

`okToDeleteRoi` and `saveRoi` were built before this module existed
(`image_plus.py`'s own sections); `ImagePlus.setRoi` was **not**, and was a named absence in
`ImagePlus.paste`'s docstring, which had written down its own expiry — *"the day
`ImagePlus.setRoi` is transcribed, these are two of its call sites"*. It is, they are, and
they stay assignments, because switching them would add a `draw()` and a `RoiListener.CREATED`
that #613 ruled on at `hyper_stack_converter:234`.

`okToDeleteRoi` (`:41`) is the one statement of this arm that can still refuse here: it raises
by name for a multi-point selection on an image **with a window**, which a click on
`Select All` can meet and which `macros/ShowAllLuts.txt` cannot.

`"from"` — WHAT THE ROW IS, AND THE THREE WAYS IT ENDS
======================================================
`createSelectionFromMask:650-672` is a four-way fork over the current image:

1. **thresholded** (`ip.isThreshold()`, `:651`) → `ThresholdToSelection` and return. This is
   the arm both ADR 0014 specimens take, because the precondition sets `thr=51-199` and
   `thr=61259-62009`;
2. **not binary** (`:656`) → an `IJ.error` with a four-line message and no selection;
3. **binary** → a threshold is *assumed* from the LUT and `Prefs.blackBackground`, logged, and
   the same plugin run.

**Arm 3's threshold is where ADR 0007 bites and the deviation is declared rather than
smuggled.** `:667` is `ip.setThreshold(threshold, threshold, NO_LUT_UPDATE)` — a write to the
**processor**, which PyFiji does not have — and `:671` reads it straight back. Those two
statements are one here: the pair of numbers goes to `threshold_to_selection.convert` as
arguments. `ij1/threshold_to_selection.py`'s own docstring is the account.

ONE STATEMENT OF ARM 3 IS A LIVE READ WITH ONE ANSWER AND IT IS NOT A REFUSAL
=============================================================================
`:664` is `ip.isInvertedLut()` and `:665-666` is `Prefs.blackBackground`. Both are built here
— `ij1/prefs.py` has the key and `ij1/image_processor.py` has the LUT test — so arm 3 is
transcribed whole. What it cannot be is *checked*: `command-effects.tsv:112` is the only
measured cell this label has and it records arm 1 on both specimens, so arms 2 and 3 run on no
evidence but ij1's source. They are written out because a fork a reader can see is worth more
than an arm that silently does not exist, and this paragraph is where that is said.
"""
from __future__ import annotations

from pyfiji.ij1 import (image_plus, image_processor, prefs, rank_filters,
                        threshold_to_selection)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `createSelectionFromMask:657-661` — the four lines of `IJ.error`'s message, joined with
#: `\n` as ij1 joins them. Spelled as the literal rather than built, because the only oracle
#: for a message is the source it was copied from and `tests/test_selection_create.py` diffs
#: it against `build/ij1src`.
NOT_A_MASK = ("This command creates a composite selection from\n"
              "a mask (8-bit binary image) or from an image\n"
              "thresholded using Image>Adjust>Threshold\n"
              "The current image is not a mask and has not\n"
              "been thresholded.")

#: The eighteen arguments `run` answers for and this port does not build, as the **words ij1
#: types** rather than as labels. `_refuse` raises on any of them so that a Python caller
#: reaching the class by hand gets the same answer a click gets; a click does not reach them
#: at all, because `MENU_ROWS` names three labels and `executer.register_menu_rows` files the
#: rest as `NotBuilt`. See the module docstring on why there is no sentence per arm.
#:
#: **This tuple plus `MENU_ROWS`' three arguments is the chain, and that is asserted rather
#: than counted**: `tests/test_macro_language.py` reads every `arg.equals` literal out of
#: `Selection.java:29-84` and requires the union to be exactly the twenty-one. #621 landed
#: this tuple with nineteen members and `"rect"` was not one of them — `fitRectangle` at
#: `:82-83` is the chain's last branch — so an argument ij1 answers fell through to the
#: *"this is none of them"* raise, which said something false about `Selection.java`.
#: #612 added `"rect"` and removed `"all"`, which it built, and the count stayed 19 by
#: coincidence; the derivation is what catches the next one. `"none"` left it for
#: `MENU_ROWS` with `Select None`, which made it eighteen.
UNBUILT_ARGUMENTS = ("add", "restore", "spline", "interpolate", "circle",
                     "ellipse", "hull", "mask", "inverse", "toarea", "toline",
                     "properties", "band", "tobox", "rotate", "translate", "enlarge",
                     "rect")


class Selection:
    """Selection, Selection.java:17-1106. `PlugIn` and `Measurements`, twenty rows.

    One instance field in ij1 that this port needs — `imp`, assigned by `run` at `:30` from
    `WindowManager.getCurrentImage()` — and seven statics that belong to arms nobody here
    takes (`bandSize`, `linec`, `fillc`, `lineWidth`, `smooth`, `adjust`, `translateX/Y`).
    The statics are not declared: ADR 0018 §3's rule for an arm with no transcription applies
    to its state as well, and a `lineWidth = 1` with no reader is a claim that the arm exists.
    """

    def __init__(self):
        self.imp = None

    def run(self, arg):
        """`run(String)`, Selection.java:29-84 — the twenty-one-way chain.

        The first three statements are not part of the chain and all three matter:
        `:30` takes the current image, `:31-34` answers `"add"` **before** the null check, and
        `:35-39` is the null check itself — whose own fork (`IJ.isMacro() && arg.equals
        ("none")`) is the one argument that is allowed to do nothing quietly with no image.

        **`"add"` is the only arm tested above the null check**, so
        `Edit ▸ Selection ▸ Add to Manager` reaches `addToRoiManager(null)` on an empty
        desktop where every other argument returns at `:35-39`. ij1 does that because the ROI
        Manager's *Add* is meaningful with no current image; the ordering is the behaviour and
        is kept, which is why `_refuse("add")` sits in front of the `None` test here too.

        The three built arms are in ij1's own chain order — `"all"` at `:40`, `"none"` at
        `:45`, `"from"` at `:62` — and everything else refuses by argument rather than by label, which is
        `UNBUILT_ARGUMENTS` above.
        """
        # `WindowManager.getCurrentImage()`. A property here rather than a getter, which is
        # #613's ruling on that class: ij1's `currentImage` is a static field and
        # `ij1/window_manager.py` reads it the other way round.
        self.imp = WindowManager.current_image                    # :30
        if arg == "add":                                          # :31
            _refuse(arg)                                          # :32
        if self.imp is None:                                      # :35
            # `:36-37` — `IJ.noImage()` unless a macro asked for `"none"`. Reached from a
            # click only on an empty desktop, which `command-effects.tsv`'s precondition
            # never is.
            if not (IJ.is_macro() and arg == "none"):             # :36
                IJ.no_image()                                     # :37
            return                                                # :38
        if arg == "all":                                          # :40
            if self.imp.ok_to_delete_roi():                       # :41
                self.imp.save_roi()                               # :42
                self.imp.set_roi_rect(                            # :43
                    0, 0, self.imp.width, self.imp.height)
            return                                                # :44
        if arg == "none":                                         # :45
            if self.imp.ok_to_delete_roi():                       # :46
                self.imp.delete_roi()                             # :47
            return
        if arg == "from":                                         # :62
            return self.create_selection_from_mask(self.imp)      # :63
        if arg in UNBUILT_ARGUMENTS:                              # :45-83
            _refuse(arg)
        raise NotTranscribed(
            f"ij.plugin.Selection has no {arg!r} argument: Selection.java:29-84 is a chain "
            "of twenty-one and this is none of them")

    def create_selection_from_mask(self, imp):
        """`createSelectionFromMask`, Selection.java:650-672 — **the row.**

            ImageProcessor ip = imp.getProcessor();
            if (ip.isThreshold()) { IJ.runPlugIn("…ThresholdToSelection", ""); return; }
            if (!ip.isBinary()) { IJ.error("Create Selection", …); return; }
            int threshold = ip.isInvertedLut()?255:0;
            if (Prefs.blackBackground) threshold = (threshold==255)?0:255;
            ip.setThreshold(threshold, threshold, ImageProcessor.NO_LUT_UPDATE);
            if (!IJ.isMacro()) IJ.log("Create Selection: threshold not set; assumed to be "…);
            IJ.runPlugIn("ij.plugin.filter.ThresholdToSelection", "");

        **The log line at `:669-670` is suppressed under a macro and the drive that measured
        this row is one** — `command_effects.js` runs every label with `macroRunning` set — so
        a cell for arm 3 would record no log either way. Said here because the committed cell
        records arm 1 and a reader could otherwise take the `log=` column's silence for
        evidence about this statement.

        `ip.isThreshold()` is `getMinThreshold() != NO_THRESHOLD` (`ImageProcessor.java:804`),
        which ADR 0007 keeps on the `ImagePlus`; `ip.isBinary()` is `false` on the base
        processor and overridden by `ByteProcessor` to mean *"two values, 0 and 255"*
        (`ByteProcessor.java:1142`), so a 16-bit unthresholded image takes arm 2 — which is
        what the 16-bit specimen would do if its threshold were cleared.
        """
        plane = imp.processor()                               # :651
        if imp.min_threshold != image_plus.NO_THRESHOLD:          # :652, ip.isThreshold()
            return _threshold_to_selection(imp)                   # :653-654
        if not image_processor.is_binary(plane):                  # :656
            IJ.error("Create Selection", NOT_A_MASK)              # :657-661
            return                                                # :662
        threshold = 255 if rank_filters.is_inverted_lut(plane) else 0           # :664
        if prefs.black_background():                              # :665
            threshold = 0 if threshold == 255 else 255            # :666
        # `:667`'s `ip.setThreshold(threshold, threshold, NO_LUT_UPDATE)` and `:671`'s read of
        # it are one statement here; the module docstring's ADR 0007 section is why.
        if not IJ.is_macro():                                     # :668
            IJ.log(f"Create Selection: threshold not set; assumed to be "
                   f"{threshold}-{threshold}")                    # :669-670
        return _threshold_to_selection(imp, threshold, threshold)     # :671


def _threshold_to_selection(imp, min_threshold=None, max_threshold=None):
    """`IJ.runPlugIn("ij.plugin.filter.ThresholdToSelection", "")`, Selection.java:653 and :671.

    `IJ.runPlugIn(String, String)` loads the class, calls `setup(arg, imp)` through
    `PlugInFilterRunner` and then `run(ip)`; `ij1/threshold_to_selection.py`'s NOT TRANSCRIBED
    list says which of the runner's arithmetic is skipped and why none of it changes this row.
    The two call sites differ only in where the threshold comes from — the image's own on
    `:653`, the one `:667` just assumed on `:671` — which is the pair of statements ADR 0007
    collapses into an argument.
    """
    tts = threshold_to_selection.ThresholdToSelection()
    tts.setup("", imp)                                            # PlugInFilterRunner
    if min_threshold is None:
        tts.run(imp.processor())                                  # ThresholdToSelection:27-30
        return
    # Arm 3's assumed threshold, which ij1 writes to the processor at `:667` and reads back
    # here. `ThresholdToSelection.run`'s two statements, with the pair passed instead.
    tts.show_status = True                                        # ThresholdToSelection:28
    roi = tts.convert(imp.processor(), min_threshold, max_threshold)
    if roi is None:
        imp.delete_roi()
    else:
        imp.roi = roi


def _refuse(arg):
    """One raiser, so the class door and the row door say the same sentence.

    `commands._refuse`'s contract, with one difference that is ADR 0018 §3's: there is no
    `NOT_TRANSCRIBED` table of sentences here, because eighteen of these arms have no
    transcription and therefore no statement to name. See the module docstring.
    """
    raise NotTranscribed(
        f"PyFiji has no ij.plugin.Selection {arg!r} arm yet: Selection.java:29-84 answers "
        "twenty-one arguments and this port builds 'all' (Select All), 'none' "
        "(Select None) and 'from' (Create Selection)")


#: Three labels of the class's twenty, each with `IJ_Props.txt`'s own argument. The other
#: seventeen are deliberately not here: registering them would move seventeen rows out of
#: `NotBuilt` and into `NeedsMechanism` on the strength of a class this port has three arms of,
#: which is the reading ADR 0018 §3 exists to prevent.
#:
#: `Create Selection` is **not** on `<roipopup>`: that menu's four `Selection` rows are
#: `Add to ROI Manager`, `Fit Spline`, `ROI Properties...` and `Create Mask`
#: (`command_survey --pane backlog`), so neither label is registered twice.
MENU_ROWS = {
    "Select All": "all",                              # IJ_Props.txt selection01 · Ctrl+A
    "Select None": "none",                            # IJ_Props.txt selection02
    "Create Selection": "from",                       # IJ_Props.txt selection11
}
MENU_COMMAND = Selection
BUILT_LABELS = ("Select All", "Select None", "Create Selection")
