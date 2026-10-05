"""TRANSCRIPTION — ij/plugin/filter/Printer.java, the whole class and neither of its two rows.

154 lines, two arguments, and **both rows stop at a mechanism PyFiji has not got** — so
[#308](https://github.com/aseeber/PyFiji/issues/308) moves two rows out of `NotBuilt` and costs
`command_survey.MECHANISM_NAMES` two names:

    arg     row                stops at                       mechanism
    setup   File > Page Setup  :48 enableYesNoCancel           GenericDialog.enableYesNoCancel
            (with an image open; :49 showDialog without one)
    print   File > Print...    :70 PrinterJob.getPrinterJob    java.awt.print.PrinterJob

THE FINDING: ONE ROW, TWO LIVE REFUSALS, ON TWO ARMS OF THE SAME CLICK
======================================================================
`Page Setup...` refuses in **two different places depending on the state it is clicked in**, and
both places are reachable from `page_setup` below:

    an image is open   `:47-48`  `gd.enableYesNoCancel(" OK ", "Print")` — the widget
    no image is open   `:49`     `gd.showDialog()` → `generic_dialog.arrange_grid` cannot
                                 place the dialog's first spanning cell

The row is filed under the **first** one, because `docs/wayfinder/command-effects.tsv:88`
records both specimens with an image open (`img=64x64x17:8bit` and `img=96x64x16:16bit`), so the
arm the reference measured is the arm that reaches the widget. That is `ij1/profiler.py`'s rule
read a second time — a row is filed under what it waits on, and the thing behind that goes in a
docstring and a test — and here the thing behind it is not an argument but a second raise this
file can be made to take.

**So the mechanism queue's promise is false for this row, and the row itself is the proof.**
`docs/wayfinder/the-mechanism-queue.md` says a mechanism's rows *turn green the day it lands*;
`GenericDialog.enableYesNoCancel` is three statements of `GenericDialog.java:1139-1145` and
landing it turns this row green in no state at all, because the dialog it finishes cannot be
laid out. `ij.process.FHT` ([#324](https://github.com/aseeber/PyFiji/issues/324)) and
`GenericDialog.addCheckboxGroup` ([#325](https://github.com/aseeber/PyFiji/issues/325)) were
the first two mechanisms with that property; this is the third of the three, and the only one of
them whose evidence is a *second arm of the row itself* — `FHT`'s is one call further along the
same arm and `addCheckboxGroup`'s is the same dialog constructed separately.

**`ij.process.FHT` has since been paid and its entry retired**
([#352](https://github.com/aseeber/PyFiji/issues/352)), so this and `addCheckboxGroup` are the
two that remain. The way it was paid sharpens the property rather than weakening it: the
warning held — landing the transform did not turn the row green — and the one-call-further
absence its sentence named had been *built* by two tickets in between, unnoticed, because no
row refused on it.

THE DIALOG, MEASURED — AND THE FIRST OF THE FIVE THAT A ZERO MEASURER LAYS OUT
==============================================================================
`page_setup_dialog` below is the seam, for `profiler.plot_defaults_dialog`'s reason: a geometry
inside a method that raises cannot be measured. Laid out with the buttons on:

    measurer                        first spanning cell to overflow      needs / has
    ij1's own advances, Dialog 12   `Center on page`                     124 / 107 px
    7 px per character              `Draw border`                        116 / 115 px
    0 px for every string           **none — it lays out at 52x199**

The two columns are the label/field pair of `addNumericField("Scale:", scaling, 0, 3, "%")`
(`:39`) and nothing else: `Scale:` gives column 0 its 48 px and the `%` panel — a one-column
`TextField` after `columns -= 2`, plus a `" %"` label — gives column 1 its 59. Every checkbox
spans both.

**This is the fifth row to reach `arrange_grid`'s raise and the first whose dialog a
zero-width measurer places.** The other four refuse under all three measurers, which was the
sentence `tests/test_fft.py`, `tests/test_profiler.py` and `tests/test_roi_defaults.py` each
wrote as *"the verdict does not depend on the measurer"*. It does here: strings are the whole
of this dialog's overflow, because its spanning cells are checkboxes with no insets to carry
them and the columns under them are a six-character label and a one-column field. #302 had
already found the claim weakening — one pixel of margin on ij1's own advances — and this row
is where it stops holding. **The raise is not measurer-independent; it was measurer-independent
on four dialogs.**

THE BUTTON ROW IS OVER THE LINE TOO, AND IT IS THE CELL THAT SENTENCE NAMED
===========================================================================
`arrange_grid`'s docstring used to say *"Nothing measured reaches that — the button panel is
111 px inside a 226 px span"*. #324 struck the first half. This row strikes the example: the
button panel is **111 px inside a 107 px span** here, so the cell the sentence chose to show
nothing reaches the growth pass is itself over the line, on the very next dialog.

And ij1's own button row for this row is wider still. `enableYesNoCancel(String,String)` does
two things (`:1140-1144`) and only one of them is a new button: `okay.setLabel(yesLabel)`
relabels OK from `"  OK  "` to `" OK "`, and `no = new Button(noLabel)` adds `Print` between OK
and Cancel (`:1535`). Measured at `Dialog 12` that is 37 + 39 + 53 px and two 5 px gaps —
**149 px** against the same 107. So the row overflows on its buttons whether it gets PyFiji's
two-button panel or ij1's three-button one, and paying the widget makes the overflow worse by
38 px. `tests/test_printer.py` pins all four numbers.

WHY `Print...` IS A MECHANISM AND NOT A RULING
==============================================
`docs/wayfinder/the-scope-floor.md` §2 already answered this and the answer is *buildable*:
*"`filter/Printer` (`File ▸ Print...`) is buildable. `QPrinter` exists."* §5 separates it from
the thing it is easily confused with — the row is one of ADR 0014's four the effect reference
cannot **drive**, which is a property of the instrument and not of the row. So this row is not
`NO_FAITHFUL_FORM`'s; it is `NeedsMechanism`'s, and the mechanism is the print subsystem
`print` asks the platform for at `:70`.

**It is the second mechanism in the vocabulary whose site is not an ij1 class**, after
`GridBagLayout's column-growth pass`, and `tools/mechanism_reach.SITES` handles it the same
way: the site is the ij1 method whose body *is* the subsystem. `java.awt` has no node in the
pinned tree, which #290 measured as the failure mode of naming a mechanism a walk cannot find.

> **CORRECTION, [#378](https://github.com/aseeber/PyFiji/issues/378): the mechanism landed
> and this row did not move.** `ij.plugin.ScaleBar`'s own dialog is a 3x2 checkbox grid and a
> `Remove Scale Bar` button, so building that row built `GenericDialog.addCheckboxGroup` and
> `GenericDialog.enableYesNoCancel` — and both names left `command_survey.MECHANISM_NAMES`,
> the first two it has ever retired because the mechanism arrived rather than because it was
> renamed. What every sentence below predicted is exactly what happened: the widget was never
> what stopped these rows, and each of them now names `GridBagLayout's column-growth pass`,
> which goes from three live refusals to seven. The measurements in this header stand
> unchanged; only the name at the top of the sentence moved.

WHAT IS NOT TRANSCRIBED BELOW EACH REFUSAL
==========================================
`pageSetup:50-66` — `wasCanceled`, the seven `getNextNumber`/`getNextBoolean` reads that commit
the statics, the `scaling<5.0` clamp at `:53`, and the `!gd.wasOKed() && imp!=null` guard at
`:63` that sends the `Print` button into `print(imp)`. Unreachable: `:48` or `:49` raises above
all of it. **`GenericDialog.wasOKed` is a named absence for the same reason** — ij1's is
`return wasOKed || macro` (`GenericDialog.java:1183-1185`), so a macro can never take the
`Print` half of this dialog, which is `tools/empty_cells.py`'s ruling for this row read from
its own source.

`print(Graphics, PageFormat, int)`, `:82-152` — the `Printable` callback, and the reason it is
named rather than written is that it is *two* steps below the refusal: nothing calls it but a
`PrinterJob`, and it wants ~~three~~ **two** more things PyFiji has not got.
~~`imp2.flatten()` at `:89` is `ImagePlus.flatten`, already a declared mechanism
([#288](https://github.com/aseeber/PyFiji/issues/288))~~ — that one is built by
[#526](https://github.com/aseeber/PyFiji/issues/526) and the method is still not written,
which is the point of naming a thing *two steps below the refusal*: paying it changed
nothing here, because `java.awt.PrinterJob` is still what nobody can call this callback.
`ImageProperties.getUnitIndex`/`getUnitsPerCm` at `:117-119` have no module here at all; and
`java.awt.PageFormat` is the same AWT absence as the job. Writing it would be transcribing
arithmetic against a page nothing can produce.

`:26` is `IJ.register(Printer.class)`, which `ij1/analyzer.py` names for its own class and
PyFiji has no `IJ.register` to call.

ONE THING IN THE CLASS THAT READS AS A BUG AND IS ONE
=====================================================
`:92-94` is ij1's, verbatim:

    if (printSelection && roi!=null && roi.isArea() )
        ip.setRoi(roi);
        ip = ip.crop();

The second statement is **not** in the `if` — Java takes one statement, and the indentation
says otherwise. So `Print...` crops to the ROI bounds on every image that has an area
selection, whether or not *Selection only* was ticked, and to the whole image when there is no
ROI (`crop()` with no ROI set returns the full rectangle). It is transcribed as ij1 spells it
in the paragraph above rather than as code, because the whole method is below the refusal —
but it is written down here so that whoever builds the callback copies the bug and not the
indentation. `CONTEXT.md`'s standing rule about a transcription that tidies its target.

WHAT THE TWO ROWS HAVE MEASURED ALREADY, SO THIS TICKET BUILT NO REFERENCE
==========================================================================
Both rows are answered by committed assets and neither needed a launch:

* `docs/wayfinder/command-effects.tsv:88` — `Page Setup...` `OK` on both specimens in 5 ms and
  4 ms, with `obs` and `after` both `-`: it moved **no watched key at all**, which is why it has
  an `empty-cells.tsv` entry under *instrument gap / unwatched subsystem*. `:89` is `Print...`
  at `NOT RUN`, with `excluded()`'s reason as data.
* `docs/wayfinder/options-census.pristine.a.tsv:3` and its three siblings — the seven private
  statics read by reflection, `sc=100/bd=0/ct=1/lb=0/ps=0/rt=0/as=0` before and
  `ct=1>0` after on the bare arm, `sc=50/bd=1/ct=1/lb=1/ps=1/rt=1/as=1` on the armed one.
  That is the whole observable of `Page Setup...` and it is where the initialisers below come
  from.
* `docs/wayfinder/outside-the-jvm.tsv:52-53` — the `printer` subsystem, `yes` for `Print...`
  and `no` for `Page Setup...`, with the reading that says why: *"`Page Setup...` at arg=setup
  reaches print(imp) only when `!gd.wasOKed()` at :63, and the macro door OKs the dialog, so
  the printer is never touched on the measured arm."*
* `docs/wayfinder/macro-fork.tsv:88` — `checkbox+macro-running`, six checkbox sites and one
  structural, `one arm of two`.
"""
from __future__ import annotations

from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `IJ.degreeSymbol`, `IJ.java:59` — `public static final char degreeSymbol = '\\u00B0'`.
#: Hosted here rather than on `IJ` for `generic_dialog.DARK_GRAY`'s reason: `Printer.java:45`
#: is its only use in this file's reach, and a constant belongs at the site that reads it with
#: the citation attached. Load-bearing for the geometry — it is one character of
#: `Rotate 90°`'s 97 px.
DEGREE_SYMBOL = "°"

# ---------------------------------------------------------------------------
# The seven statics, Printer.java:13-20 — and the eighth this class never writes
# ---------------------------------------------------------------------------
#
# `private static` on all eight, so they are the session's and not a click's, and
# `docs/wayfinder/static-writers.tsv:12` is the measurement of what that costs: `center`
# flips true→false on the reference's bare arm and `reset()` does not restore it, so the row
# leaks its history over the 337 rows the walk visits after it.
#
# The initialisers are ij1's and they are also what the options census read back before the
# row ran (`sc=100/bd=0/ct=1/lb=0/ps=0/rt=0/as=0`), which is the one place in this file where
# a transcription and a measurement can be checked against each other.

#: `:13`, and the only one that is not a boolean. `:52` writes it and `:53` clamps it to 5.
SCALING = 100.0
#: `:14`. `:100` turns it into a one-pixel margin and `:144-145` draws the rectangle.
DRAW_BORDER = False
#: `:15`, **the one that starts true**, and the one the reference measured moving.
CENTER = True
#: `:16`. Named `label` in ij1; renamed here because `label` is this package's word for a
#: menu row's text and the collision would be read as one.
PRINT_TITLE = False
#: `:17`. Only ever written when the dialog had a sixth checkbox (`:57-60`), and written
#: `False` when it did not — so this static is reset by any `Page Setup...` on an image with
#: no area selection.
PRINT_SELECTION = False
#: `:18`. `:96` is `ip.rotateLeft()`.
ROTATE = False
#: `:19`. Chooses between `:115-128`'s calibrated placement and `:129-139`'s scale-to-fit.
ACTUAL_SIZE = False
#: `:20` — **the eighth, and this class has no writer for it.** `empty_cells.py`'s ruling for
#: `Page Setup...` names it as *"an eighth static this row never touches"*; its three readers
#: are all in the callback (`:111`, `:113`, `:147-149`).
FONT_SIZE = 12


def reset():
    """Put the seven writable statics back to their `:13-19` initialisers.

    **Not ij1's** — ij1 has no reset and that is the finding `static-writers.tsv` recorded, so
    this exists for the same reason `fft.reset()` and `plot_window.reset()` do: a test that
    reached a write would otherwise hand the next one a configured session. ~~Nothing here can
    write them today (`:48`/`:49` raises above every assignment in `pageSetup`)~~ — and since
    [#502](https://github.com/aseeber/PyFiji/issues/502) seven of them are written on every
    accepted `Page Setup...`, so this function stopped being a precaution against a write
    nobody could make and became the thing that keeps one click's answers out of the next
    test. `tests/test_printer.py` drives the row and asserts the seven.
    """
    global SCALING, DRAW_BORDER, CENTER, PRINT_TITLE, PRINT_SELECTION, ROTATE, ACTUAL_SIZE
    SCALING = 100.0
    DRAW_BORDER = False
    CENTER = True
    PRINT_TITLE = False
    PRINT_SELECTION = False
    ROTATE = False
    ACTUAL_SIZE = False


#: The mechanism each of the two arguments waits on, keyed by the argument `Executer` sends —
#: `profiler.NOT_TRANSCRIBED`'s shape, and `MENU_GAPS` below is derived from it so the class
#: door and the row door cannot say different sentences.
#:
#: **Both sentences are new vocabulary**, which is this ticket's whole cost to
#: `command_survey.MECHANISM_NAMES`: two names for two rows, where #328 paid one name for ten
#: rows, #324 two for five, and #325 and #302 none for two apiece. The reason is not that the
#: class is hard — it is 154 lines and every statement of `pageSetup` is below. Neither name
#: had a row to be declared for before:
#: `enableYesNoCancel(String,String)` has **seven call sites in five files** outside
#: `GenericDialog` itself (`PlotDialog.java:288,290,292`, `Functions.java:4130`,
#: `Printer.java:48`, `frame/Commands.java:106`, `ScaleBar.java:684`) and this is the first
#: of them a backlog row reaches, and `java.awt.print` is named by exactly one ij1 class,
#: which is this one (`the-scope-floor.md` §2's grep).
#:
#: **Neither sentence spells `GridBagLayout's column-growth pass`**, for the rule
#: `profiler.NOT_TRANSCRIBED` states: `tests/test_command_registry.py`'s
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires exactly one entry of
#: `MECHANISM_NAMES` to match each live refusal. `setup`'s second clause points at the test
#: that measures the layout without naming the pattern.
NOT_TRANSCRIBED = {
    # ~~`"setup"`~~ was an entry here until
    # [#502](https://github.com/aseeber/PyFiji/issues/502), and the sentence it held had been
    # re-aimed twice without its **call site** moving: `_refuse("setup")` sat on `:48`, the
    # `enableYesNoCancel` #378 built, and the sentence was then rewritten to name the layout
    # two lines below it. Both halves were readable and the pair was not: the refusal fired
    # on a statement that works, for a reason the arm it fired on never reaches. The layout
    # reading survives in `page_setup`'s docstring and in `tests/test_printer.py`; what is
    # gone is the claim that it stood between this row and `command-effects.tsv:88`.
    "print": "java.awt.print.PrinterJob, which Printer.print:70 asks the platform for before "
             "this row does anything else — getPrinterJob(), then setPrintable(this) at :71 "
             "and printDialog() at :73 — so a print job is the whole of the row and not a "
             "step in it. docs/wayfinder/the-scope-floor.md §2 already ruled the row "
             "buildable rather than impossible (QPrinter exists), and §5 separates that from "
             "the effect reference declining to drive it. Printer.java:82-152's Printable "
             "callback is two steps below this and wants two more absences of its own, which "
             "ij1/printer.py's header names rather than this sentence — one mechanism per "
             "refusal is command_survey.MECHANISM_NAMES' rule",
}


def _refuse(key: str):
    """One raiser, so the class door and the row door say the same sentence.

    `profiler._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value to
    `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside the method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


def page_setup_dialog(is_roi: bool) -> GenericDialog:
    """`pageSetup`'s widget statements, Printer.java:38-46 — the dialog up to the refusal.

    **A function of its own where ij1 has one method**, and it is `generic_dialog.layout`'s
    own seam for `generic_dialog.layout`'s own reason: *"separate from `show_dialog` so it can
    be asserted with no toolkit installed."* The module docstring's finding is a statement
    about this dialog's **geometry**, and a geometry inside a method that raises two
    statements later cannot be measured.

    `is_roi` is `:37`'s `roi!=null && roi.isArea()` and it is the whole of the difference:
    with an area selection the dialog has six checkboxes, without one it has five, and the
    sixth is `Selection only` at `:44`. It changes the dialog's *height* and not its width —
    `Selection only` is neither the widest checkbox nor the first to overflow — which is why
    the finding holds for both and `tests/test_printer.py` asserts it on both.

    Every value read here is a module static that this same dialog wrote on some earlier
    click, which is `static-writers.tsv`'s subject; on a fresh session they are `:13-19`.
    """
    gd = GenericDialog("Page Setup")                                # :38
    # `:39`, the five-argument overload: 0 decimal places, 3 columns, `"%"` for the units
    # panel. `add_numeric_field` then takes `columns -= 2` (`GenericDialog.java:184`, ADR
    # 0001's Windows branch), so the field is **one** column wide and column 1 of this dialog
    # is 59 px of `TextField` plus `" %"` label. That is the whole of the width the six
    # checkboxes below have to fit into.
    gd.add_numeric_field("Scale:", SCALING, 0, 3, "%")              # :39
    gd.add_checkbox("Draw border", DRAW_BORDER)                     # :40
    gd.add_checkbox("Center on page", CENTER)                       # :41
    gd.add_checkbox("Print title", PRINT_TITLE)                     # :42
    if is_roi:                                                      # :43
        gd.add_checkbox("Selection only", PRINT_SELECTION)          # :44
    # `:45` is `"Rotate 90"+IJ.degreeSymbol` — a `char` concatenated onto a `String`, so the
    # label ij1 draws is `Rotate 90°` and not `Rotate 90` plus a number.
    gd.add_checkbox("Rotate 90" + DEGREE_SYMBOL, ROTATE)            # :45
    # `:46`'s underscore is the macro-key convention `addCheckbox` strips for the screen
    # (`GenericDialog.java:559-561`): the label reads `Print actual size` and the options
    # string key is `print_actual`, which is what `recorded-macros.tsv:14` recorded.
    gd.add_checkbox("Print_actual size", ACTUAL_SIZE)               # :46
    return gd


class Printer:
    """Printer, Printer.java:11-154. `PlugInFilter` **and `java.awt.print.Printable`**, and
    the second interface is why the class has two `print` methods: `pj.setPrintable(this)` at
    `:71` hands the job the object, and the job calls `print(Graphics, PageFormat, int)` back
    once per page. Neither half can run here — the module docstring says what each waits on.
    """

    def __init__(self):
        self.imp = None                                             # :12

    def setup(self, arg, imp):
        """setup(String,ImagePlus), Printer.java:22-28 — the argument fork, and it is a fork
        between *two plugin shapes* rather than between two behaviours.

        `setup` **is** the whole of the `setup` arm: `:23-24` runs `pageSetup()` inside the
        setup call and returns `DONE`, so the row never reaches `run(ip)` and the runner
        never asks for an image. The `print` arm returns `DOES_ALL+NO_CHANGES` (159) and is
        an ordinary filter, so `PlugInFilterRunner` supplies the processor and `run` is the
        live method.

        That asymmetry is why `Page Setup...` has a measured cell with no image required and
        `Print...` does not: one of them is a dialog wearing a filter's interface.

        **`IJ.register(Printer.class)` (`:26`) is not called** — a named absence, the same one
        `ij1/analyzer.py` carries for `:94` of its own class. It exists in ij1 so the class
        loader keeps the statics above alive; PyFiji's are module globals and cannot be
        collected.
        """
        # Imported here rather than at module scope: `plugin_filter` is the flags module and
        # `analyzer.py`'s import block is the precedent for taking them by name.
        from pyfiji.ij1.plugin_filter import DOES_ALL, DONE, NO_CHANGES

        if arg == "setup":                                          # :23
            self.page_setup()                                       # :24
            return DONE                                             # :24
        self.imp = imp                                              # :25
        # `:26` — IJ.register, above.
        return DOES_ALL + NO_CHANGES                                # :27

    def run(self, ip):
        """run(ImageProcessor), Printer.java:30-32 — one statement, and it ignores `ip`.

        The processor the runner spent a `DOES_ALL` deciding is never read: `print(imp)` takes
        the `ImagePlus` off the field `setup` stored, and the callback at `:91` asks the image
        for its processor again. So `NO_CHANGES` is honest and `DOES_ALL` is doing nothing but
        making the runner hand over any image type.
        """
        self.print_image(self.imp)                                  # :31

    def page_setup(self):
        """pageSetup, Printer.java:34-67 — `File ▸ Page Setup...`, **whole since #502**.

        **The two arms are the module docstring's finding and only one of them lays out.**
        `:35-37` read the current image and its selection; `:38-46` build the dialog; then:

        * with an image open, `:47-48` calls `enableYesNoCancel(" OK ", "Print")`, which
          [#378](https://github.com/aseeber/PyFiji/issues/378) built. Both of the reference's
          specimens are on this arm, and under the macro options
          `tools/command_effects.js` drives every row with, `:49`'s `showDialog()` returns at
          `GenericDialog.java:1509-1512` **before `pack()`** — so the layout is never asked
          and the seven reads below run.
        * with no image open, `:47`'s test is false and a *click* reaches `layout`, where
          `generic_dialog.arrange_grid` raises because `Center on page` spans two columns
          17 px narrower than it needs. That wall is real and is a click's; it is the module
          docstring's reading and `tests/test_printer.py` measures it under three measurers.

        ~~Nothing is written before either raise~~ — [#502](https://github.com/aseeber/PyFiji/issues/502)
        struck that: `_refuse("setup")` stood at `:48` on a statement #378 had already built,
        so this method refused one line above the arm the reference took. Lifting it is what
        showed that the only thing between this row and its cell was the refusal itself. ij1's
        measured arm moves `center` (`options-census.pristine.a.tsv:3`, `ct=1>0`) and so does
        this one now; `command-effects.tsv:88` is `-` on both specimens because no static of
        this class is in the sweep's observable.

        **`:63-66` is where the `Print` button goes** — `if (!gd.wasOKed() && imp!=null)`,
        which sets the field and calls `print(imp)`. So this row's *other* button is the other
        row, and `java.awt.print.PrinterJob` is one call away on the arm nobody measured.
        `outside-the-jvm.tsv:52` is the reading that says the measured arm never gets there,
        and it is transcribed as the guard rather than as a refusal for exactly that reason:
        the macro door makes `wasOKed()` true (`GenericDialog.java:1183-1185`), so the call
        below is live only for a human who presses `Print`, and on that path
        `print_image` refuses by name one statement later.
        """
        global SCALING, DRAW_BORDER, CENTER, PRINT_TITLE, PRINT_SELECTION, ROTATE
        global ACTUAL_SIZE

        imp = WindowManager.current_image                           # :35
        roi = imp.roi if imp is not None else None                  # :36
        is_roi = roi is not None and roi.is_area()                  # :37
        gd = page_setup_dialog(is_roi)                              # :38-46
        if imp is not None:                                         # :47
            gd.enable_yes_no_cancel(" OK ", "Print")                # :48
        gd.show_dialog()                                            # :49
        if gd.was_canceled:                                         # :50
            return                                                  # :51
        # `:52-53`. The clamp is on the *static* and not on a local, so a `Scale:` of 1
        # leaves 5 behind for the next click — and it is `<5.0` against a `double`, so the
        # field's own `0` decimal places do not round it first.
        SCALING = gd.get_next_number()                              # :52
        if SCALING < 5.0:                                           # :53
            SCALING = 5                                             # :53
        DRAW_BORDER = gd.get_next_boolean()                         # :54
        CENTER = gd.get_next_boolean()                              # :55
        PRINT_TITLE = gd.get_next_boolean()                         # :56
        # `:57-60` — and the `else` is the half that matters: a dialog with no sixth checkbox
        # writes `False` here rather than leaving the static alone, so `Page Setup...` on an
        # image with no area selection **clears** a `Selection only` set by an earlier click.
        # `PRINT_SELECTION`'s own comment has said so since #308; this is the statement.
        if is_roi:                                                  # :57
            PRINT_SELECTION = gd.get_next_boolean()                 # :58
        else:                                                       # :59
            PRINT_SELECTION = False                                 # :60
        ROTATE = gd.get_next_boolean()                              # :61
        ACTUAL_SIZE = gd.get_next_boolean()                         # :62
        if not gd.was_oked and imp is not None:                     # :63
            self.imp = imp                                          # :64
            self.print_image(imp)                                   # :65

    def print_image(self, imp):
        """print(ImagePlus), Printer.java:69-80 — `File ▸ Print...`, and it refuses on its
        first statement.

        Named `print_image` and not `print` because ij1's two `print` methods are an overload
        Python has no way to spell — `calibration.get_c_value_int` is the precedent for
        renaming one arm of an overload rather than dispatching on argument shapes — and
        because the name is a builtin besides. The callback keeps the name a `PrinterJob`
        would call it by and is not built at all.

        `:72` is ij1's own commented-out `pj.pageDialog(pj.defaultPage())`, and it is worth a
        line because it is the *page* dialog — the row above's job — disabled inside the row
        below's. Somebody decided this class would have two menu entries rather than one
        dialog with a Print button, and then left both routes in.

        `:73`'s guard is the one the effect reference refused to drive:
        `if (IJ.macroRunning() || pj.printDialog())`. `docs/wayfinder/command-effects.md:94`
        is that reading — the door that suppresses dialogs *removes the confirmation a click
        gets*, so a scripted run submits the job. It is `NOT RUN` in the reference and
        `tools/empty_cells.py` carries the reason as data.
        """
        _refuse("print")                                            # :70


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: Every label this class answers, keyed to the argument the command table sends. Read off
#: `docs/wayfinder/command-inventory.tsv:191` and `ij1/menus.py:3216-3218`, where the argument
#: is the props value.
#:
#: ~~**Not `MENU_ROWS`**, and there is no `MENU_COMMAND` here either … the measured arm of
#: `Page Setup...` is precisely the one that stops at `:48`.~~ That last clause was the
#: mistake [#502](https://github.com/aseeber/PyFiji/issues/502) measured: `:48` is built, the
#: macro arm never lays out, and the measured arm now runs to `:65`. The rule it cites is
#: unchanged and is what puts the two rows in two different tables — *a label in `MENU_ROWS`
#: with a reachable `NotTranscribed` is a row whose measured arm runs* — and `Print...`
#: still has no measured arm at all.
LABELS = {
    "Page Setup...": "setup",           # IJ_Props.txt, File
    "Print...": "print",                # IJ_Props.txt, File
}

#: The one row a click runs, and `MENU_COMMAND` arrives with it.
MENU_ROWS = {"Page Setup...": LABELS["Page Setup..."]}
MENU_COMMAND = Printer

#: One row, one mechanism. Derived from `NOT_TRANSCRIBED` through `LABELS` rather than typed
#: again, so a sentence edited in one place cannot be stale in the other — and the
#: comprehension is over the labels this table still owns rather than over all of `LABELS`,
#: which is what makes `Page Setup...`' departure one line rather than two.
MENU_GAPS = {label: NOT_TRANSCRIBED[arg] for label, arg in LABELS.items()
             if label not in MENU_ROWS}
