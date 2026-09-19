"""TRANSCRIPTION — ij/plugin/Options.java, `Edit ▸ Options`' seven ij1-backed rows.

One class, seven arguments, and [#224](https://github.com/aseeber/PyFiji/issues/224) built
one of them. `Conversions...` runs; the other six raise `NotTranscribed` naming the
mechanism each needs, which is `converter.py`'s precedent and the same argument — a menu row
that does nothing and gives no reason is a worse answer to a click than a refusal that says
what is missing.

WHY THIS ROW AND NOT THE OTHER SIX
==================================
Not because it is the smallest -- `Line Width...` is a shorter dialog. This one was built because
**`Image ▸ Type ▸ 8-bit` had a branch nothing could reach**: `ImageConverter.convertToGray8`
tests `Prefs.calibrateConversions` at `:31` and `Options.java:187` is the only thing in ij1
that can make it true from the user interface. So a row in `Edit ▸ Options` was the missing
half of a conversion in `Image ▸ Type`, and #189 is what found that out — by correcting a
committed comment here that had called the branch dead.

FOUR SETTINGS, ONE ROW, AND THREE OF THEM LEAVE THIS SUBMENU
============================================================
The dialog is four checkboxes and it writes four values, so the first thing #224 had to rule
was whether that makes it one row or four. It is **one row**: `Executer` sends one label to one
`run(arg)`, and nothing about the four is separable at the menu. But the blast radius is
four, and each is answered here **by name** rather than collectively, because three of them
are read somewhere else entirely:

    Scale when converting        ImageConverter.doScaling  ->  prefs.DO_SCALING
                                 read by every convertTo* arm in `image_converter`
                                 and `stack_converter`. BUILT.
    Calibrate                    Prefs.calibrateConversions -> prefs.CALIBRATE_CONVERSIONS
                                 read at ImageConverter.java:31 and
                                 StackConverter.java:45. BUILT, and this ticket built
                                 the arm behind it.
    Weighted RGB conversions     ColorProcessor's three static weights, plus the
                                 Prefs.weightedColor bit that records them.
                                 `color_processor.set_weighting_factors` is BUILT; the
                                 arithmetic that reads the weights is
                                 `TypeConverter.convertRGBToByte`, which is built and
                                 **hard-codes thirds** — see NOT_TRANSCRIBED['weights'].
    Full range 16-bit inversions Prefs.fullRange16bitInversions -> the key of the same
                                 name. Written here; its one reader is
                                 `ShortProcessor.invert`, which
                                 [#427](https://github.com/aseeber/PyFiji/issues/427)
                                 built for `Edit ▸ Invert`. BUILT, both arms.

**One of the four therefore writes a value nothing in PyFiji reads yet**, and that is
recorded rather than hidden: writing the value ij1 writes is the row's job, and having a
reader for it is the *other* row's job. A row that refused to store a setting because
nothing consumed it would be less faithful, not more.

**It was two until #427**, and the entry that went is the evidence for the paragraph above:
`full` sat in `NOT_TRANSCRIBED` naming `ShortProcessor.invert` as a method PyFiji did not
have, and the day `Edit ▸ Invert` was built the sentence stopped being true. A shortfall
named at the site that would read it is a shortfall that can be *retired* by name, which is
what makes naming it cheaper than leaving the setting unwritten.

A SECOND WRITER OF THE ONE WRITE THE CENSUS HAS
===============================================
`ImageConverter.convertAndCalibrate` opens with `setDoScaling(true)`
(`ImageConverter.java:80`), so a *conversion* also leaves `doScaling` changed for every row
after it — the same field this dialog writes at `Options.java:186`.

`docs/wayfinder/static-writers.tsv` holds **one** row for `Conversions...`, and it is that
field. So this is not a fifth write beside four; it is a second writer of the one the census
has, reached from `Image ▸ Type`. The census's population is writes made by `Edit ▸ Options`
rows, so a writer of its own subject sits outside it by construction — which belongs to
[#223](https://github.com/aseeber/PyFiji/issues/223)'s ledger rather than to this file's.
The other three settings below are not in that table at all.

AND ONE THING THE DIALOG DOES ON THE WAY OUT
============================================
`:192-195` rewrites `ColorProcessor`'s weighting factors — so accepting this dialog changes
the arithmetic of every RGB-to-grey conversion in the application, from a submenu that looks
like it only stores preferences. It is also **asymmetric**: `:193` restores thirds whenever
the box is unticked, but `:194-195` only writes the weighted triple when the box has just
*become* ticked (`weighted` is the state on the way in). So a user who set custom weights
from a macro and then accepts this dialog with the box already ticked keeps them, and one
who unticks it loses them. That is transcribed as ij1 wrote it.
"""
from __future__ import annotations

from pyfiji.ij1 import color_processor, prefs
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import URL2, d2s
from pyfiji.ij1.image_converter import get_do_scaling, set_do_scaling
from pyfiji.ij1.shortfall import NotTranscribed

#: The mechanism each unbuilt argument waits for, keyed by the argument `Executer` sends.
#: One place a mechanism is named, so `tests/test_options.py` can walk it —
#: `simple_commands.NOT_TRANSCRIBED` is the shape this follows.
#:
#: **`weights` is not an argument and is here anyway**, and it is the one entry that is not
#: a row: it names a shortfall the *built* row leaves behind, so that `Conversions...`'s
#: answer to a checkbox is a stored value with a named consequence rather than a stored
#: value with none. `tests/test_options.py` asserts that split, so a second non-row entry
#: has to be added deliberately.
#:
#: **There were two until [#427](https://github.com/aseeber/PyFiji/issues/427)**, which
#: built `ShortProcessor.invert` for `Edit ▸ Invert` and so gave
#: `Prefs.fullRange16bitInversions` its reader. `full` is gone rather than reworded, and the
#: module docstring says why that is the point of writing a shortfall down at all.
NOT_TRANSCRIBED = {
    "misc": "the Miscellaneous Options dialog (Options.java:33-93), which writes "
            "FloatBlitter.divideByZeroValue, IJ.hideProcessStackDialog, IJ.debugMode and "
            "nine Prefs fields PyFiji has no readers for -- two of them behind an "
            "isMacOSX/isLinux gate, so the dialog is not the same shape on every platform",
    "line": "Line.setWidth and the Line ROI (Options.java:95-114)",
    "io": "the Input/Output dialog (Options.java:117-166), which needs "
          "Prefs.useJFileChooser, the raw-import dialog and a live ResultsTable",
    "dicom": "the DICOM Options dialog (Options.java:204-222), whose five settings are "
             "read by DICOM.run and Orthogonal_Views",
    "fresh-start": "Options.freshStart (Options.java:228-255) — closing every image, "
                   "emptying the ROI Manager and clearing the Results and Log windows",
    "reset": "Options.reset (Options.java:258-261), which is IJ.showMessageWithCancel "
             "plus Prefs.resetPreferences (Prefs.java:547-549) -- a modal PyFiji has "
             "not built, in front of a flag that only takes effect at the next startup",
    "weights": "TypeConverter.convertRGBToByte (TypeConverter.java:95-117), whose "
               "weights come from ColorProcessor.getWeightingFactors while PyFiji's "
               "type_converter.RGB_WEIGHTS is a literal. So PyFiji stores the weighted "
               "triple faithfully and no conversion here reads it yet; "
               "ij.plugin.Converter's RGB rows are where that closes",
}

#: Every label `ij.plugin.Options` answers, keyed to the argument the command table sends.
#: Read off `docs/wayfinder/command-inventory.tsv`, where the argument is the props value —
#: including **the trailing space in `Reset... `**, which is `IJ_Props.txt`'s and not a typo
#: here. `browser_launcher.py`'s header has the general form of that hazard.
LABELS = {
    "Conversions...": "conv",
    "DICOM...": "dicom",
    "Input/Output...": "io",
    "Line Width...": "line",
    "Misc...": "misc",
    "Fresh Start": "fresh-start",
    "Reset... ": "reset",
}

#: The one that runs. The other six are registered and refuse, for `converter.LABELS`'
#: reason; `executer` reads this to know which is which.
BUILT_LABELS = ("Conversions...",)


class Options:
    """Options, Options.java:13-263. A `PlugIn`: `run(arg)` and nothing else."""

    def run(self, arg):
        """run(String), Options.java:15-30.

        **Two chains, not one, and the shape is transcribed** because ij1's is odd enough
        that flattening it would be a silent change. `fresh-start` is tested by a bare `if`
        that returns; the remaining six start a *second* chain whose first arm is another
        bare `if` and whose other five are `else if`. Every arm returns, so no arm can fall
        into the next and the two chains behave as one — today. They would stop behaving as
        one the moment an arm lost its `return`, which is exactly the kind of edit a
        flattened transcription would make look safe.

        **And there is no `else`** (`:30`), so an unknown argument returns having done
        nothing. `simple_commands.run` transcribes the same absence for the same reason:
        `Executer` arriving here with an argument outside the table would mean the command
        table was wrong, and a silent no-op is what ij1 would do with it.
        """
        if arg == "fresh-start":                               # :16-17
            self.refuse("fresh-start")
            return
        if arg == "misc":                                      # :18-19
            self.refuse("misc")
        elif arg == "line":                                    # :20-21
            self.refuse("line")
        elif arg == "io":                                      # :22-23
            self.refuse("io")
        elif arg == "conv":                                    # :24-25
            self.conversions()
        elif arg == "dicom":                                   # :26-27
            self.refuse("dicom")
        elif arg == "reset":                                   # :28-29
            self.refuse("reset")
        # :30 — no `else`.

    @staticmethod
    def refuse(arg):
        """The mechanism sentence for one argument, raised."""
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[arg]} yet")

    def conversions(self):
        """conversions, Options.java:169-197 — `Edit ▸ Options ▸ Conversions...`.

        Four checkboxes, and **the third one's label is computed from live state**: when the
        weights are not thirds the prompt carries them, so the row a user reads is
        *"Weighted RGB conversions (0.299,0.587,0.114)"*. That is a dialog whose width
        depends on a static, which matters to anything measuring geometry.

        **`weighted` is derived and compared with `==`** (`:171`). The tolerant version is
        directly beneath it, commented out, so somebody wrote it and did not use it — and
        the exact comparison is what `color_processor.weighted` reproduces.

        **The four `getNextBoolean` calls must stay in dialog order** (`:186-189`).
        `GenericDialog` hands the checkboxes back positionally, so reordering these four
        statements would silently swap two settings rather than fail.

        The two postludes at `:190-195` are the part that reaches other rows' arithmetic:
        ticking *Calibrate* forces *Scale when converting* on, and the weights are rewritten
        on the way out — see the module docstring for the asymmetry in the second one.
        """
        weights = color_processor.weighting_factors()          # :170
        weighted = color_processor.weighted()                  # :171
        gd = GenericDialog("Conversion Options")               # :173
        gd.add_checkbox("Scale when converting", get_do_scaling())        # :174
        gd.set_insets(0, 40, 0)                                # :175
        gd.add_checkbox("Calibrate", prefs.get(prefs.CALIBRATE_CONVERSIONS))   # :176
        prompt = "Weighted RGB conversions"                    # :177
        if weighted:                                           # :178-179
            # `IJ.d2s` at its default of two decimals, and it **pads**: 0.299 draws as
            # "0.30" and 1/3 as "0.33". Measured under `jjs` rather than reasoned from
            # "two decimals", which admits both spellings. The label is lossy on purpose
            # and the stored weights are not.
            prompt += (" (" + d2s(weights[0]) + "," + d2s(weights[1]) + ","
                       + d2s(weights[2]) + ")")
        gd.add_checkbox(prompt, weighted)                      # :180
        gd.add_checkbox("Full range 16-bit inversions",
                        prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS))     # :181
        gd.add_help(URL2 + "/docs/menus/edit.html#conversions")           # :182
        gd.show_dialog()                                       # :183
        if gd.was_canceled:                                    # :184-185
            return
        set_do_scaling(gd.get_next_boolean())                  # :186
        prefs.set(prefs.CALIBRATE_CONVERSIONS, gd.get_next_boolean())     # :187
        prefs.set(prefs.WEIGHTED_COLOR, gd.get_next_boolean())            # :188
        prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, gd.get_next_boolean())   # :189
        if prefs.get(prefs.CALIBRATE_CONVERSIONS):             # :190-191
            # A calibrated conversion scales unconditionally (`ImageConverter.java:99`
            # passes a literal `true`), so ij1 makes the checkbox agree with what will
            # happen rather than leaving it saying something false.
            set_do_scaling(True)
        if not prefs.get(prefs.WEIGHTED_COLOR):                # :192-193
            color_processor.set_weighting_factors(*color_processor.DEFAULT_WEIGHTS)
        elif prefs.get(prefs.WEIGHTED_COLOR) and not weighted:  # :194-195
            color_processor.set_weighting_factors(*color_processor.WEIGHTED_WEIGHTS)
        return                                                 # :196


#: All seven of `LABELS`, for `converter.MENU_ROWS`' reason — the six that are not in
#: `BUILT_LABELS` refuse by naming a mechanism, which is a better answer to a click than a
#: row that does nothing. Derived from `LABELS` rather than typed again.
MENU_ROWS = dict(LABELS)
MENU_COMMAND = Options
