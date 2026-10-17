"""TRANSCRIPTION — ij/plugin/Profiler.java, the whole class and neither of its two rows.

113 lines, two arguments, and **both rows refuse on a mechanism something else already
declared** — so [#325](https://github.com/aseeber/PyFiji/issues/325) costs the mechanism
vocabulary nothing and moves two rows out of `NotBuilt`:

    arg     row                             stops at              mechanism, and who declared it
    plot    Analyze > Plot Profile          :38 new ProfilePlot   ij.gui.ProfilePlot        (#290)
    set     Edit > Options > Plots...       :71 addCheckboxGroup  GenericDialog.addCheckboxGroup (#327)

`plot` becomes the **fourth** live refusal on `ij.gui.ProfilePlot`, beside `Analyze ▸ Gels`'
`Plot Lanes`, `Re-plot Lanes` and `Label Peaks`; `set` becomes the **second** on
`GenericDialog.addCheckboxGroup`, beside `Analyze ▸ Set Measurements...`.

> **CORRECTION, [#509](https://github.com/aseeber/PyFiji/issues/509): the three it was beside
> were never beside it.** `Analyze ▸ Gels`' `Plot Lanes`, `Re-plot Lanes` and `Label Peaks`
> were filed on this name by #290 and reach no `ProfilePlot` at all —
> `GelAnalyzer.java:124-127` returns on the no-first-lane guard above every arm that
> constructs one, so all three end in an `IJ.showMessage` notice and the plotter arms sit
> below a `return` no row of the 422 gets past. They ran the day the notice was built, without
> this mechanism being paid. So `plot` was the **second** live refusal on `ij.gui.ProfilePlot`
> and not the fourth, and it is one of the two that are left: `Analyze ▸ Plot Profile` here
> and `Image ▸ Stacks ▸ Tools  ▸ Plot XY Profile` ([#389](https://github.com/aseeber/PyFiji/issues/389)).
> `tests/test_profiler.py` derives that pair as a whole set rather than counting it, which is
> how the departure showed up at all. The `:38 new ProfilePlot` measurement in the table above
> stands unchanged; only the company it was said to keep moved.

> **CORRECTION, [#378](https://github.com/aseeber/PyFiji/issues/378): the mechanism landed
> and this row did not move.** `ij.plugin.ScaleBar`'s own dialog is a 3x2 checkbox grid and a
> `Remove Scale Bar` button, so building that row built `GenericDialog.addCheckboxGroup` and
> `GenericDialog.enableYesNoCancel` — and both names left `command_survey.MECHANISM_NAMES`,
> the first two it has ever retired because the mechanism arrived rather than because it was
> renamed. What every sentence below predicted is exactly what happened: the widget was never
> what stopped these rows, and each of them now names `GridBagLayout's column-growth pass`,
> which goes from three live refusals to seven. The measurements in this header stand
> unchanged; only the name at the top of the sentence moved.

THE FINDING: PAYING `addCheckboxGroup` DOES NOT MAKE `Plots...` WORK
====================================================================
`docs/wayfinder/analyzer-arms.md` prices `GenericDialog.addCheckboxGroup` as *"the
second-cheapest of the four"* mechanisms `Analyze` waits on, and the mechanism queue's promise
is *green the day it lands*. **That promise is false for this row, and it is measured rather
than argued.** `doOptions` makes sixteen `gd.` calls before `:71` — `:52-68`, twenty-one
statements in all counting the four state reads it opens with — and the dialog they build
cannot be laid out:

    measurer                          first spanning cell to overflow        needs / has
    ij1's own advances, Dialog 12     the `---------- Plot Defaults ---------` message   166 / 132 px
    7 px per character                the same message                        252 / 136 px
    0 px for every string             `Draw ticks`, on setInsets(5,20,0)'s
                                      20 px left inset                         39 /  38 px

So `generic_dialog.arrange_grid` raises `GridBagLayout's column-growth pass` — #324's
mechanism, declared for `Process ▸ FFT ▸ FFT Options...` — under every measurer, including one
that says every string is zero pixels wide. `tests/test_profiler.py` asserts all three.

**And the cause is a different one from #324's.** `arrange_grid`'s docstring explains that
refusal by *"a dialog with no `addNumericField`, `addStringField` or `addChoice` in it has no
single-column cell at all and both columns come out 0 px wide"* — which is true of both rows
that reached it before this one and is **not** why this dialog fails. `Plots...` calls
`addNumericField` five times, both columns have real width, and a 33-character message spanning
them still does not fit. That paragraph now says so; the sufficient cause was being read as the
necessary one.

WHAT THE REFERENCE SAYS ABOUT `Plot Profile`, WHICH IS THAT THE MECHANISM IS ON ITS PATH
========================================================================================
`docs/wayfinder/command-effects.tsv`'s cell for `Plot Profile` is the strongest evidence
available with no launch on the critical path, and it settles the row before PyFiji is
involved. Both specimens' preconditions carry `roi=32,32,16,16` — a rectangle — so both take
`getPlot`'s *second* arm, and both cells record a third image titled `Plot of s` at 696x405
(`img.w=696; img.h=405; front=Plot of s; nwin=2>3`). There is no measured arm of this row that
does not construct a `ProfilePlot`.

~~The consequence is the one worth writing down: **the arm PyFiji can run is the arm nothing
measured.**~~ That was true while `:38` refused, and #570 turned it inside out: the arm the
*reference* measured is now the arm that runs, graded on both specimens' `img.px`, and the
arm nothing measured — `getPlot:33-37`'s *Line or rectangular selection required*, which
needs a selection that is neither a line nor a rectangle — is still carried by a citation
rather than a digest, because `command-effects.tsv` has one precondition per row and both of
them are rectangles. `tests/test_profiler.py` walks all eleven ROI types against that guard,
which is the oracle the cell cannot be.

**AND THE CELL IS DOWNSTREAM OF A STATIC ANOTHER ROW LEFT BEHIND.** `command-effects.tsv:137`
is `Edit ▸ Options ▸ Plots...`, two hundred and twenty rows above this one in the same
file and the same JVM, and `doOptions:86` sets `PlotWindow.noTicks` from false to **true** on
every macro-driven click. `Plot.getDefaultFlags:709` reads that static, so the plot
`command-effects.tsv:357` recorded has **no ticks on its axes** — and a port that drew the
shipped default reproduces the size, the type, the calibration, the title and the properties
of that cell and misses every pixel of it. Measured under `jjs`:
`docs/wayfinder/plot-rows.md` §3 has the four digests.

WHAT IS NOT TRANSCRIBED BELOW THE REMAINING REFUSAL, AND THE TWO MEASURED WRITES PYFIJI MISSES
==============================================================================================
~~`run:24-28` — `plot.setPlotMaker(this)`, `plot.show()`, and the `"Label"` property write
that records whether a rectangle was averaged vertically or horizontally. Unreachable:
`get_plot` returns `None` or raises, so nothing here can hold a `Plot`.~~
[#570](https://github.com/aseeber/PyFiji/issues/570) built `ij.gui.ProfilePlot` and
`ij.gui.Plot`, so all four statements run and the `"Label"` property is the second of the two
`command-effects.tsv:357` counts in `img.prop=2:…`. The paragraph is struck through rather
than deleted because `tools/silent_arms.py` reads this block for absences that outlived their
subject, and that is exactly what this one did — it named `setPlotMaker()` while the module
below it had started calling `set_plot_maker()`, which is the stale shape that tool exists for.

`doOptions:69-110` — the checkbox group's two arrays, `addHelp`, `showDialog`, and the
statements that read the dialog back. `docs/wayfinder/static-writers.tsv` row 13 and
`tools/empty_cells.py`'s ruling for this row both measured what those statements do on the
reference's macro arm, and they agree on **two** writes: `:86` sets `PlotWindow.noTicks` false
to true, and `:96` sets `PlotWindow.interpolate` true to false. Both are `getNextBoolean`
discarding a checkbox's default under macro options
([#144](https://github.com/aseeber/PyFiji/issues/144)), which is why the row's cell is empty —
no watched preference key can see a `PlotWindow` static, and `PlotWindow.savePreferences` only
runs at quit.

**PyFiji reproduces neither**, and that is this refusal's whole cost. `:71` is two statements
above `showDialog` (`:73`), which is where every write in this method sits behind the
`wasCanceled` guard at `:74-75`; the first of them is `:82` and the two measured ones are
`:86` and `:96`. So a scripted click here refuses where ij1's moves two flags. Named rather
than worked around, because a transcription that skipped `addCheckboxGroup` to reach the
writes would be inventing the widget order `getNextBoolean` reads positionally.

`:109-110` is `Recorder.recordString`, guarded by `!Recorder.scriptMode()`. PyFiji has no macro
recorder — `concatenator.py` and `clipboard.py` carry the same absence — and it is below the
refusal twice over.

ONE THING THE CLASS DOES THAT IS EASY TO READ AS A BUG AND IS NOT
=================================================================
`firstTime` is an **instance** field (`:9`) and `Executer` builds a new `Profiler` per click, so
it is true on every click a menu can make. Its two readers are `:18-19`, which re-derives
`plotVertically` from the preference plus the Alt key, and `:34-35`, which gates the error. What
makes it look wrong is `:21`, `firstTime = false` — placed *after* `getPlot()` and before the
null test, so it only matters to the **other** caller: `PlotWindow`'s live-plot thread calls
`getPlot()` again through `PlotMaker`, and on those calls `firstTime` is false, so a selection
the user has since deleted silently stops updating the plot instead of raising an error dialog
per frame. A per-click transcription cannot show that, and dropping the field would make the
live-plot arm wrong when it lands.
"""
from __future__ import annotations

from pyfiji.ij1 import plot, plot_window, prefs, profile_plot, roi as roi_module
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ, URL2
from pyfiji.ij1.shortfall import NotTranscribed

#: `Plot.MIN_FRAMEWIDTH` / `MIN_FRAMEHEIGHT`, `Plot.java:146,148`. ~~and **the only two
#: members of `ij.gui.Plot` this file needs**, which is why they are here rather than in a
#: `plot.py` holding two constants out of 4440 lines~~ —
#: [#570](https://github.com/aseeber/PyFiji/issues/570) built `ij1/plot.py`, so they are
#: declared there and this is the re-export `plot_defaults_dialog` reads. The argument that
#: put them here was explicitly about a module that did not exist; it stops applying the
#: moment one does, and a second declaration would be two spellings of one constant.
#:
#: `Profiler.java:78-79` is their only use outside `Plot.java` in the whole 1.54p tree, and
#: `Plot.getMinimumSize` (`:518-519`) is the other: it adds four margins to them, which is what
#: makes them the *frame* rather than the window and reconciles 160x90 here with the
#: reference's 696x405 plot.
MIN_FRAMEWIDTH = plot.MIN_FRAMEWIDTH
MIN_FRAMEHEIGHT = plot.MIN_FRAMEHEIGHT

#: The mechanism each of the two arguments waits on, keyed by the argument `Executer` sends —
#: `options.NOT_TRANSCRIBED`'s shape, and `MENU_GAPS` below is derived from it so the class
#: door and the row door cannot say different sentences.
#:
#: **Both sentences name a mechanism `command_survey.MECHANISM_NAMES` already had**, which is
#: the whole of this ticket's cost to that vocabulary: `ij.gui.ProfilePlot` since #290 and
#: `GenericDialog.addCheckboxGroup` since #327.
#:
#: **Neither sentence spells `GridBagLayout's column-growth pass`, and it is a rule rather
#: than a choice.** `tests/test_command_registry.py`'s
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires *exactly one* entry of
#: `MECHANISM_NAMES` to match each live refusal, so a sentence naming two mechanisms is red
#: whichever one `mechanism_named` picks. A row is filed under what it **waits on**, which
#: here is the widget; the layout absence behind it is the module docstring's finding and
#: `tests/test_profiler.py`'s assertion, and `set`'s second clause points at that test
#: without spelling the pattern. #324 put the same fact the same way — `FFT`'s statistics
#: engine is named in `ij1/fft.py`'s header and not in a refusal.
NOT_TRANSCRIBED = {
    # ~~`"plot"`~~ — *"ij.gui.ProfilePlot, for the profile Plot Profile constructs at
    # Profiler.java:38 and then asks for a Plot"* — was the one live key here until
    # [#570](https://github.com/aseeber/PyFiji/issues/570) built `ij1/profile_plot.py`'s
    # class and `ij1/plot.py`. The sentence was right about the row's one measured arm, and
    # that is why the row could be graded at all the day it landed: both specimens carry a
    # rectangle, so the committed cell measures `getColumnAverageProfile` and a default line
    # plot and nothing else. `MENU_GAPS` below is **derived** from this dict, so emptying it
    # is what moves the label out of `NeedsMechanism`; the dict is kept rather than deleted
    # because a reader of `MENU_GAPS` needs to find the derivation, not an absence.
    # ~~`"set"`~~ was an entry here until
    # [#502](https://github.com/aseeber/PyFiji/issues/502). Its history is the clearest of
    # the four that ticket re-read: #325 filed the row on the 2x2 checkbox grid, #378 built
    # the grid and re-aimed the sentence at the layout *without moving the `_refuse("set")`
    # call*, and the call was standing on `:69-71` — the statement #378 had just built — for
    # a reason that lives at `:73` and that no macro-driven arm ever reaches. Lifting it ran
    # `do_options` to its last statement on both specimens. The layout reading is in
    # `do_options`' docstring and `tests/test_profiler.py` still measures it under three
    # measurers, because what was wrong was the filing and not the geometry.
}


def _refuse(key: str):
    """One raiser, so the class door and the row door say the same sentence.

    `fft._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value to
    `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside the method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


def plot_defaults_dialog():
    """`doOptions`' widget statements, Profiler.java:47-68 — the dialog up to the refusal.

    **A function of its own where ij1 has one method**, and it is `generic_dialog.layout`'s
    own seam for `generic_dialog.layout`'s own reason: *"separate from `show_dialog` so it can
    be asserted with no toolkit installed."* The module docstring's finding is a statement
    about this dialog's **geometry**, and a geometry inside a method that raises two statements
    later cannot be measured. Splitting it is what makes the claim testable; the statement
    order is ij1's, unchanged, and `do_options` below is the only caller that matters to a
    click.

    Returns `(gd, ymin, ymax)`. `fixedScale` (`:49`) is not returned because it is derived from
    the pair and stored nowhere — see `profile_plot`'s docstring for why the checkbox *is* the
    two numbers.

    Every read here is a static that a row two submenus away wrote, and there are four owners:
    `profile_plot` for the y-axis pair, `plot_window` for five of its ten fields, and
    `prefs.vertical_profile` / `prefs.auto_live_plots` — the last two below `:68` and named in
    the docstring rather than read, since `addCheckboxGroup` is where they are passed.
    """
    ymin = profile_plot.get_fixed_min()                            # :47
    ymax = profile_plot.get_fixed_max()                            # :48
    gd = GenericDialog("Plot Defaults")                            # :51
    gd.set_insets(4, 0, 0)                                         # :52
    gd.add_message("---------- Plot Defaults ---------")           # :53
    # `:54-55` pass `0` decimal places; `:56` takes the two-argument overload and lets
    # `addNumericField` decide, so it is the one field on this dialog whose displayed
    # precision ij1 does not spell out. All three values are `int` in ij1 and are read back
    # through `(int)getNextNumber()`, so the decimals only ever reach the screen.
    gd.add_numeric_field("Width:", plot_window.plot_width(), 0)    # :54
    gd.add_numeric_field("Height:", plot_window.plot_height(), 0)  # :55
    gd.add_numeric_field("Font size:",
                         plot_window.get_default_font_size())      # :56
    gd.set_insets(5, 20, 0)                                        # :57
    # `:58` is `addCheckbox("Draw grid lines", !PlotWindow.noGridLines)`, **commented out in
    # ij1** — so `PlotWindow.noGridLines` is a documented *"To set, use Edit/Options/Plots"*
    # field that this dialog has not set since somebody disabled its widget.
    # `plot_window`'s table carries it.
    gd.add_checkbox("Draw_ticks", not plot_window.no_ticks)        # :59
    gd.add_checkbox("Auto-close", plot_window.get_auto_close())    # :60
    gd.add_checkbox("List values", plot_window.list_values)        # :61
    gd.set_insets(15, 0, 0)                                        # :62
    gd.add_message("------- Profile Plot Options -------")         # :63
    gd.set_insets(5, 20, 0)                                        # :64
    # `:65` — the tick is *derived* and not stored: `fixedScale = ymin!=0.0 || ymax!=0.0`
    # (`:49`), inlined here because the only other reader of that name is `:50`'s
    # `wasFixedScale` snapshot, which is below the refusal.
    gd.add_checkbox("Fixed y-axis scale", ymin != 0.0 or ymax != 0.0)   # :49, :65
    gd.add_numeric_field("Minimum Y:", ymin, 2)                    # :66
    gd.add_numeric_field("Maximum Y:", ymax, 2)                    # :67
    gd.set_insets(10, 20, 0)                                       # :68
    return gd, ymin, ymax


class Profiler:
    """Profiler, Profiler.java:7-113. `PlugIn` **and `PlotMaker`**, and the second interface
    is why `getPlot` and `getSourceImage` are public: `PlotWindow`'s live-plot thread calls
    them, not `run`. `plot_window.py` holds the field that arms that thread
    (`prefs.auto_live_plots`, read at `PlotWindow.java:269`) and nothing here can start it.
    """

    def __init__(self):
        self.imp = None                                            # :8
        #: `:9`, and **an instance field** — see the module docstring for what `:21` is for
        #: and why a per-click transcription cannot show it.
        self.first_time = True
        self.plot_vertically = False                               # :10

    def run(self, arg):
        """run(String), Profiler.java:12-29.

        Two arms and no `else`: `set` returns at `:15` and everything else is the plot. There
        is no argument table to be wrong about — `Executer` sends `set` or `plot` and an
        unknown argument would take the plot arm, which is ij1's own behaviour rather than a
        simplification (`:13`'s test is on the string and nothing re-tests it).
        """
        if arg == "set":                                           # :13
            self.do_options()                                      # :14
            return                                                 # :15
        self.imp = IJ.get_image()                                  # :17
        if self.first_time:                                        # :18
            # `IJ.alt_key_down` is false for every PyFiji gesture (`ij.py` says so at the
            # accessor), so the preference decides this alone here where ij1 has two terms.
            self.plot_vertically = (prefs.vertical_profile
                                    or IJ.alt_key_down())          # :19
        plot_object = self.get_plot()                              # :20
        self.first_time = False                                    # :21
        if plot_object is None:                                    # :22
            return                                                 # :23
        # ~~The `AssertionError` that used to stand here~~ — *"get_plot has gained a return
        # value and Profiler.java:24-28 is not transcribed"* — was a guard against exactly
        # this landing and #570 is the ticket that trips it. `:24-28` is four statements and
        # the last of them is the one a reader is most likely to drop.
        plot_object.set_plot_maker(self)                           # :24
        plot_object.show()                                         # :25
        roi = self.imp.roi                                         # :26
        if roi is not None and roi.type == roi_module.RECTANGLE:    # :27-28
            # **The second of the two properties `command-effects.tsv:357` counts.**
            # `img.prop=2:…` is `thePlot` (which `Plot.setImagePlus:1603` hangs on the
            # image) and this one, and it is written only for a *rectangle* — a line
            # profile's plot carries one property, not two. The string is the flag's name
            # and not its value: `plotVertically` picks between two words ij1 spells here
            # and nowhere else.
            plot_object.get_image_plus().set_property(
                "Label", "vertical" if self.plot_vertically else "horizontal")

    def get_plot(self):
        """getPlot, Profiler.java:31-40 — `PlotMaker`'s method, and the row's whole guard.

        Three admitted selections and PyFiji can only ever see two of them: `roi.isLine()` is
        `roi.is_line()` (`Roi.java:2311-2313`, a range that **includes `ANGLE`**), `RECTANGLE`
        is the type, and `roi instanceof RotatedRectRoi` has no counterpart — PyFiji has no
        `RotatedRectRoi`, so that disjunct is false here and would be false in ij1 for every
        selection PyFiji can make. A named absence rather than an omission: a rotated
        rectangle is a `PolygonRoi` subclass, so it reports `POLYGON` and the first two
        disjuncts reject it, which means the missing term is the whole of what admits it.

        **`firstTime` gates the error and not the return** (`:34-36`): a second call with no
        selection returns `null` silently. That is the live-plot arm, and it is the module
        docstring's paragraph on `:21`.
        """
        roi = self.imp.roi                                         # :32
        if roi is None or not (roi.is_line()                       # :33
                               or roi.type == roi_module.RECTANGLE):
            if self.first_time:                                    # :34
                # No committed cell reaches this: both specimens carry a rectangle. The
                # module docstring is the label on that.
                IJ.error("Plot Profile",
                         "Line or rectangular selection required")  # :35
            return None                                            # :36
        pp = profile_plot.ProfilePlot(self.imp, self.plot_vertically)   # :38
        return pp.get_plot()                                       # :39

    def get_source_image(self):
        """getSourceImage, Profiler.java:42-44 — `PlotMaker`'s other method, `return imp`.

        Transcribed rather than skipped because it is the half of `PlotMaker` that has no
        mechanism behind it: a live plot asks the maker which image to re-read, and that
        answer is one field. The interface's *other* method is `get_plot` above, which
        refuses — so this is the only member of `PlotMaker` PyFiji can honour.
        """
        return self.imp                                             # :43

    def do_options(self):
        """doOptions, Profiler.java:46-111 — `Edit ▸ Options ▸ Plots...`, **whole since
        #502**.

        Sixteen `gd.` calls in `plot_defaults_dialog` above, then the 2x2 checkbox group at
        `:69-71`, `showDialog()` at `:73`, and eleven settings read back.

        ~~`addCheckboxGroup(2, 2, ...)` at `:69-71`, which PyFiji has not got.~~
        [#378](https://github.com/aseeber/PyFiji/issues/378) built it, and
        [#502](https://github.com/aseeber/PyFiji/issues/502) found `_refuse("set")` still
        standing on that statement with its sentence re-aimed at the layout below it. Under
        the macro options `tools/command_effects.js` drives every row with,
        `generic_dialog.show_dialog` returns at `:1509-1512` **before `pack()`** — so the
        layout is never asked on the arm the reference took and lifting the refusal let this
        method run to its last statement. `command-effects.tsv:137` is `-` on both specimens
        because not one of the eleven settings is in the sweep's observable, which is why the
        grading here is `tests/test_profiler.py` on the statics rather than on a digest.

        ~~Nothing is written before the raise … a PyFiji click leaves all eleven of the
        dialog's settings where it found them.~~ Now it writes them, and the two
        `static-writers.tsv` already recorded from a running Fiji — `PlotWindow.noTicks` at
        `:86` and `PlotWindow.interpolate` at `:96` — are the two this transcription is
        graded against.

        **Three reads are clamped and each clamp lands somewhere different.** `w` and `h` are
        clamped against `Plot.MIN_FRAMEWIDTH`/`MIN_FRAMEHEIGHT` into *locals* (`:78-79`) and
        only then written; `fontSize` is not clamped here at all and
        `PlotWindow.setDefaultFontSize` applies its own floor of 9 (`:922`). So a `Width:` of
        1 leaves 160 in the static and a `Font size:` of 1 leaves 9 — the same outcome by two
        different routes, and the one that is *not* this method's is the one a reader would
        expect to be.

        **`invalidNumber()` guards three writes and not the other eight** (`:80-84`). A
        `Width:` that will not parse therefore leaves width, height *and* the font size
        alone while every checkbox below still takes effect — ij1's, and the reason the three
        are a block rather than three statements.

        **`fixedScale` is the dialog's only derived answer** (`:91`, `:102-110`). `:102` is
        the one that reads twice: a session that was *not* on a fixed scale, is still not
        ticked, and typed a non-zero bound gets the scale turned on for it. `wasFixedScale`
        is `:50`'s snapshot of the state `plot_defaults_dialog` computed, which is why that
        helper returns the pair it read rather than re-deriving it here.

        **`Recorder.recordString` at `:110-111` is a named absence** and not a gap of this
        row: PyFiji has no `Recorder`, which `generic_dialog.save_label` and
        `fft.run`'s `:111-116` already carry. What it would record is `setOption` for one of
        the eleven, which is a macro PyFiji cannot replay either.
        """
        gd, ymin, ymax = plot_defaults_dialog()                     # :47-68
        was_fixed_scale = ymin != 0.0 or ymax != 0.0                # :49-50
        gd.add_checkbox_group(2, 2, ["Vertical", "Interpolate", "Live"],
                              [prefs.vertical_profile, plot_window.interpolate,
                               prefs.auto_live_plots])              # :69-71
        gd.add_help(URL2 + "/docs/menus/edit.html#plot-options")     # :72
        gd.show_dialog()                                            # :73
        if gd.was_canceled:                                         # :74
            return                                                  # :75
        w = int(gd.get_next_number())                               # :76
        h = int(gd.get_next_number())                               # :77
        if w < MIN_FRAMEWIDTH:                                      # :78
            w = MIN_FRAMEWIDTH
        if h < MIN_FRAMEHEIGHT:                                     # :79
            h = MIN_FRAMEHEIGHT
        font_size = int(gd.get_next_number())                       # :80
        if not gd.invalid_number:                                   # :81
            plot_window.set_plot_width(w)                           # :82
            plot_window.set_plot_height(h)                          # :83
            plot_window.set_default_font_size(font_size)            # :84
        plot_window.no_ticks = not gd.get_next_boolean()            # :86
        plot_window.set_auto_close(gd.get_next_boolean())           # :88
        plot_window.list_values = gd.get_next_boolean()             # :89
        fixed_scale = gd.get_next_boolean()                         # :91
        ymin = gd.get_next_number()                                 # :92
        ymax = gd.get_next_number()                                 # :93
        prefs.vertical_profile = gd.get_next_boolean()              # :95
        plot_window.interpolate = gd.get_next_boolean()             # :96
        prefs.auto_live_plots = gd.get_next_boolean()               # :97
        if not fixed_scale and not was_fixed_scale and (ymin != 0.0 or ymax != 0.0):  # :102
            fixed_scale = True                                      # :103
        if not fixed_scale:                                         # :104
            ymin = 0.0                                              # :105
            ymax = 0.0                                              # :106
        elif ymin > ymax:                                           # :107
            ymin, ymax = ymax, ymin                                 # :108-110
        profile_plot.set_min_and_max(ymin, ymax)                    # :109
        # `:110-111` — `Recorder.recordString`, the docstring's named absence.


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: Every label this class answers, keyed to the argument the command table sends. Read off
#: `docs/wayfinder/command-inventory.tsv`, where the argument is the props value.
#:
#: ~~**Not `MENU_ROWS`**, and there is no `MENU_COMMAND` here either … this class has
#: neither.~~ Since [#502](https://github.com/aseeber/PyFiji/issues/502) it has one of each:
#: `Plots...`' measured arm runs end to end. The rule quoted there is unchanged and is
#: exactly what now splits the two rows — *a label in `MENU_ROWS` with a reachable
#: `NotTranscribed` is a row whose measured arm runs* — and `Plot Profile`'s measured arm
#: still ends at `get_plot`'s `_refuse("plot")`, because both specimens carry a rectangle.
LABELS = {
    "Plot Profile": "plot",             # IJ_Props.txt, Analyze
    "Plots...": "set",                  # IJ_Props.txt, Edit > Options
}

#: The rows a click runs — **both of them since
#: [#570](https://github.com/aseeber/PyFiji/issues/570)**, which built the plotter the other
#: one waited on. `MENU_GAPS` below is derived from the difference, so it is now empty and
#: the comprehension is what says so rather than a deleted line.
MENU_ROWS = {label: arg for label, arg in LABELS.items()}

#: `tests/test_command_registry.py`'s rule for a class with more than one label: the built
#: set is **declared** and never defaulted, so a third label arriving here reads as unbuilt
#: until somebody says otherwise. This module became a multi-label module with #570 — it had
#: two labels and one of them refused at the registry, so the walk that finds these modules
#: never saw it. Every label is in the set, which is the same shape four of the other five
#: multi-label modules have and is not an inert entry: the complement is the set
#: `test_every_label_outside_built_labels_refuses_by_name` clicks and demands a refusal from,
#: and here it is empty on purpose.
BUILT_LABELS = frozenset(MENU_ROWS)
MENU_COMMAND = Profiler

#: The other row, and its mechanism. Derived from `NOT_TRANSCRIBED` through `LABELS` rather
#: than typed again, so a sentence edited in one place cannot be stale in the other; the
#: comprehension skips whatever `MENU_ROWS` has claimed, which is the shape `ij1/printer.py`
#: took on the same day and for the same reason.
MENU_GAPS = {label: NOT_TRANSCRIBED[arg] for label, arg in LABELS.items()
             if label not in MENU_ROWS}
