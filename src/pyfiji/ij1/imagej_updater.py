"""TRANSCRIPTION — ij/plugin/ImageJ_Updater.java, and the one branch that gives one class
two different answers.

`ImageJ_Updater` backs **two** menu rows, and they are the pair this tree answers furthest
apart — one ruled never, one running:

    Help > Update ImageJ...     ij.plugin.ImageJ_Updater          NoFaithfulForm
    Help > Refresh Menus        ij.plugin.ImageJ_Updater("menus") runs

They came from two different *refusal* vocabularies until
[#529](https://github.com/aseeber/PyFiji/issues/529), which is the shape #315 built this file
to record; what that ticket changed is that one of the two stopped being a refusal at all, so
a class-level answer would now have to be two contradictory things rather than one wrong one.

`docs/wayfinder/the-scope-floor.md` §2 predicted exactly this when it ruled the first of
them — *"`Help > Refresh Menus` is `ImageJ_Updater` at `arg="menus"` -> `Menus.update
ImageJMenus()`, touching no jar. **Buildable, and the reason the ruling is per row.**"*
#315 is that row arriving and #529 is it landing, so the prediction holds in both halves at
last. The half it guessed at — *buildable* — was recorded as wrong for exactly as long as the
adoption lived inside `ui/main_window`'s constructor, which is a fact about this port and not
about the sentence.

**The branch is one `String.equals` and it is the first statement of `run`** (`:17`). It
runs before the applet guard at `:21`, before `getResource("/ij/IJ.class")` at `:23` and
before every line `executer.NO_FAITHFUL_FORM` speaks about, so the ruled row's whole
argument — *"overwrites the running ij.jar, and PyFiji has none to overwrite"* — is
unreachable from this one. A class-shaped reading would have given both rows one answer;
`two-doors.md`'s rule is that which door a row takes is an arm ruling, and this is that
rule with the arms one line apart.

WHAT THE ROW WAS WAITING ON WAS ONE LINE OF `addMenuBar`, NOT A METHOD OF ITS OWN
================================================================================
`updateMenus` (`:183-190`) is a two-armed wrapper over one call, and `Menus.update
ImageJMenus` (`Menus.java:1705-1714`) is six statements. `UPDATE_IMAGEJ_MENUS` below pairs
each with what answers it here, and **five of the six were answered before this row had a
build** — the reset, the rebuild, the error report, the macro set and the status line all
existed and all ran.

What did not exist was anywhere for the result to go. The refusal this module carried from
#315 to #529 said so, and after [#515](https://github.com/aseeber/PyFiji/issues/515) it said
it sharply: `menus.set_menu_bar_peer` binds the peer to one `MenuBar` *object* and
`menus.showing` asks identity, exactly as AWT asks `peer != null` of a component, so every
`add` inside a rebuild was model-only by construction. **That reading was right and it had
the answer inside it.** The statement a rebuilt bar needs is not a statement of
`updateImageJMenus` at all — it is `addMenuBar`'s own last act, `ij.setMenuBar(mbar)` at
`Menus.java:270-273`, which ij1 runs on the *first* build too. PyFiji had moved that line
into `ui/main_window._build_menus` as a constructor's worth of inline code, and a constructor
is a thing a rebuild cannot call. So the build is `MainWindow.set_menu_bar` — one method, the
four statements AWT's adoption is — plus the two lines of `menus.add_menu_bar` that reach it.

**A rebuild therefore loses exactly what Fiji's loses**, which is a measurement and not a
decision this ticket took: `menus.update_imagej_menus` calls none of `_build_menus`' eight
mechanisms because `Menus.updateImageJMenus` calls none of them, and
`docs/wayfinder/the-menu-census.md` §5 records Fiji's answer — `Menus.getCommands()`
917 → 812, 126 menu leaves gone and the `Window` menu no longer listing open windows, until
the next restart. A `Refresh Menus` that re-ran the bridge would be *better* than Fiji and
therefore wrong.

THE MEASURED CELL PROVES WHICH ARM OF `updateMenus` ij1 TOOK, AND IT IS THE QUIET ONE
====================================================================================
`docs/wayfinder/command-effects.tsv`'s `Refresh Menus` row is `-` in `after` and `-` in
`obs` on **both** specimens: of the twenty-five terms the harness reads, not one moved.
That is `command_survey --pane tier`'s `silent` predicate, and on this row it is also a
reading of a branch. `updateMenus` logs *"Refresh Menus: N ms"* under `IJ.debugMode`
(`:187`) and says nothing otherwise (`:189`), and `IJ.log` opens a `Log` window that the
harness counts in `wins` and `titles`. Both specimens recorded neither. So `IJ.debugMode`
was false for both readings, and the cell grades the `else` at `:189`.

**That cell could not have graded this landing and nothing else could either**, which is why
the refusal was decided from the source rather than from the reference and why the test for
the landing is not the cell. The twenty-five terms do not include a menu bar: the harness
reads windows, images, selections and preferences. `docs/wayfinder/menu-census.mr.a.tsv` is
the reading that *can* see it — `mbgen gen1>gen2`, `cmds 917>812`, `menubar 8/108/1144 >
8/95/1018` — and it is a different instrument driven in a different launch.

**The durations are the other half of the cell's reading and they do not agree**: 8,023 ms
on specimen A and 152,705 ms on specimen B, a factor of nineteen for a row whose observable
effect in that instrument is nothing at all. `ms` is the only column of this cell that
moved, the tier is computed from the terms and not from the clock, and a row can therefore
be `invariant` and take two and a half minutes. Recorded because a later reader timing a
PyFiji `Refresh Menus` against *"the reference"* would be comparing against whichever of the
two they happened to read.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* **`:21-82`, the whole update path.** `executer.NO_FAITHFUL_FORM` rules it and
  `docs/adr/0018-refusal-classes.md` §7 carries the argument. Nothing is restated here:
  the row's answer is in that table, the branch that keeps it away from this file is at
  `:17`, and a second copy of the ruling would be a second thing to keep true.
* **`IJ.resetClassLoader` (`Menus.java:1711`)**, which is `setClassLoader(null)`
  (`IJ.java:2486-2488`) — a JVM classloader this package has no counterpart for and does
  not want one. It is the one statement of `updateImageJMenus` with no answer here, and
  `UPDATE_IMAGEJ_MENUS` carries it as `None` rather than dropping it, so the census below
  is a count of a spelled-out list rather than of what somebody remembered to write down.
* **`m.nPlugins` and `m.nMacros` as *instance* fields.** ij1 reads them off the `Menus`
  it just built; `menus.plugin_count`/`macro_count` are module-level and read the same
  counters the rebuild wrote. `menus_updated_status` below takes them as arguments for the
  reason `ij.free_memory` takes its two: a formatter a test can drive without a machine.
"""
from __future__ import annotations

import time

from pyfiji.ij1 import menus
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `ImageJ_Updater.java:17` — `if (arg.equals("menus"))`. The whole of the difference
#: between this file's row and the one `executer.NO_FAITHFUL_FORM` rules.
MENUS_ARG = "menus"

#: `Menus.updateImageJMenus`, `Menus.java:1705-1714`, statement by statement, paired with
#: the name in this package that answers it — `None` where nothing does.
#:
#: A list and not a sentence, on [#319](https://github.com/aseeber/PyFiji/issues/319)'s
#: lesson: that ticket's refusal sentence claimed a number of absences beside a mechanism
#: name, `command_survey --check` graded the name and nothing at all graded the number,
#: and one of the absences had been built. So the datum is the pairing and every figure
#: about it is derived from here, in `tests/test_help_rows.py`, from both ends.
#:
#: **Unchanged by [#529](https://github.com/aseeber/PyFiji/issues/529), which is the point.**
#: Every pairing below was already true when the row refused; what the ticket added was a
#: caller — `menus.update_imagej_menus` — and a place for the result to go. A table that had
#: to be rewritten when the row landed would have been a table measuring the wrong thing.
UPDATE_IMAGEJ_MENUS = (
    ("Menus.java:1706", "jarFiles = macroFiles = null",
     "menus.reset_menu_bar"),
    ("Menus.java:1707-1708", "new Menus(...); String err = m.addMenuBar()",
     "menus.add_menu_bar"),
    ("Menus.java:1709", "if (err!=null) IJ.error(err)",
     "ij.IJ.error"),
    ("Menus.java:1710", "m.installStartupMacroSet()",
     "menus.install_startup_macro_set"),
    ("Menus.java:1711", "IJ.resetClassLoader()",
     None),
    ("Menus.java:1713", 'IJ.showStatus("Menus updated: ...")',
     "imagej_updater.menus_updated_status"),
)

#: Which of the six have no counterpart — derived, so it cannot disagree with the table
#: above the way a written count would.
UNANSWERED_STATEMENTS = tuple(
    site for site, _source, answer in UPDATE_IMAGEJ_MENUS if answer is None)

#: The reading of the committed cell this module's docstring argues from, kept as a datum
#: so the test can check it against `command-effects.tsv` rather than against the prose.
#: `True` means the harness saw no term move on that specimen.
SILENT_ON_BOTH_SPECIMENS = True

#: **`:1709`'s guard reads a value `add_menu_bar` does not produce**, and that is the one
#: place the pairing above is generous to this port. ij1's `addMenuBar` returns the
#: accumulated `error`/`pluginError`/`jarError` string (`Menus.java:279-282`), which is
#: [#69](https://github.com/aseeber/PyFiji/issues/69)'s and not built; `menus.add_menu_bar`
#: returns the bar. So `ij.IJ.error` answers the *call* and nothing answers the *condition*,
#: which is a narrower claim than `None` would make and a weaker one than the pairing alone
#: reads as. Recorded here rather than by demoting the entry, because demoting it would say
#: `IJ.error` is absent and `IJ.error` is one of the most-used functions in this package.
#: `menus.update_imagej_menus` carries the same note at the statement.
ERROR_GUARD_HAS_NO_INPUT = True


def menus_updated_status(n_plugins, n_macros):
    """`Menus.java:1713` — the status line `updateImageJMenus` ends on.

        IJ.showStatus("Menus updated: "+m.nPlugins + " commands, " + m.nMacros + " macros");

    **Both nouns are plural unconditionally**, so one command reads *"1 commands"*. That
    is ij1's and ADR 0005 reproduces its defects; `ij.free_memory`'s unit switch and
    `java_properties.cores`' singular are the same rule applied in both directions, and
    the pair is why this is spelled rather than formatted.

    Module-level rather than a method for the reason it was module-level while the row
    refused: a formatter is the one piece of this class a test can grade without a menu bar,
    and fifteen lines of `tests/test_help_rows.py` call it that way.
    """
    return f"Menus updated: {n_plugins} commands, {n_macros} macros"


class ImageJ_Updater:
    """`ij.plugin.ImageJ_Updater` — a `PlugIn` with two rows and one fork.

    **A class as of [#529](https://github.com/aseeber/PyFiji/issues/529)**, and the reason is
    the registry rather than ij1: `executer.register` wants a factory it can call and then
    ask for `run(arg)` (`executer.py:386-395`), so a module that registers a row has to offer
    one. While both of this class's rows refused there was nothing to register and the two
    functions stood at module scope. ij1 has had the class the whole time.
    """

    def update_menus(self, debug_mode=False):
        """`ImageJ_Updater.updateMenus`, `ImageJ_Updater.java:183-190`.

            void updateMenus() {
                if (IJ.debugMode) {
                    long start = System.currentTimeMillis();
                    Menus.updateImageJMenus();
                    IJ.log("Refresh Menus: "+(System.currentTimeMillis()-start)+" ms");
                } else
                    Menus.updateImageJMenus();
            }

        **Two arms, one call, and the committed cell reads the `else`.** `IJ.log` opens a
        `Log` window the harness counts in `wins` and `titles`, and neither specimen recorded
        one — so `IJ.debugMode` was false for both readings and `:189` is the arm in evidence.
        The parameter exists so a test can say that in the other direction rather than
        asserting the absence of a window nothing opened; it is `IJ.debugMode` taken as an
        argument for `menus_updated_status`' reason, one level up.

        **The two arms differ by a clock and nothing else**, which is why the log line is
        built from `time.monotonic` rather than from `time.time`:
        `System.currentTimeMillis()` is a wall clock and a subtraction of two readings of one
        is what ij1 wants, so a monotonic source is the same arithmetic with one failure mode
        fewer. The truncation reproduces Java's `long` millisecond difference.
        """
        if debug_mode:                                      # :184
            start = time.monotonic()                        # :185
            menus.update_imagej_menus()                     # :186
            elapsed = int((time.monotonic() - start) * 1000)
            IJ.log(f"Refresh Menus: {elapsed} ms")          # :187
        else:
            menus.update_imagej_menus()                     # :189

    def run(self, arg):
        """`ImageJ_Updater.run`, `ImageJ_Updater.java:16-83` — the fork and nothing below it.

        `arg.equals("menus")` at `:17` returns at `:19` without reaching one line of the
        update path, which is why this file can exist at all while `Update ImageJ...` is
        ruled by `executer.NO_FAITHFUL_FORM`. Any other argument is that row's, and raising
        here rather than falling through keeps the two answers from meeting: a reader who
        lands on this method with `""` should be sent to the table that rules it, not
        given a sentence of this row's.

        **`updateMenus()` takes no argument in ij1 and takes one here, defaulted to the arm
        the reference measured.** `IJ.debugMode` is a public static this port does not have —
        five other modules say so at their own `IJ.debugMode` line, `fractal_box_counter`'s
        `:102` among them — so a click can only ever reach `:189`, which is the arm both
        committed specimens recorded. The parameter is for `tests/test_help_rows.py` to drive
        `:186-187` without a flag nothing else in this package reads.
        """
        if arg == MENUS_ARG:                                # :17
            self.update_menus()                             # :18
            return                                          # :19
        raise NotTranscribed(
            "ImageJ_Updater.run below the arg==\"menus\" fork at ImageJ_Updater.java:17 is "
            "Help > Update ImageJ..., which executer.NO_FAITHFUL_FORM rules by "
            "docs/adr/0018-refusal-classes.md and this module does not answer")


#: `Menus.java:253`. One row and one argument, which is the fork at `:17` spelled from the
#: menu's side. `Update ImageJ...` is deliberately absent — `executer.register_menu_rows`
#: consults `NO_FAITHFUL_FORM` first (`executer.py:1722-1724`), and a second claim on that
#: label here would be a second answer to one row.
MENU_ROWS = {
    "Refresh Menus": MENUS_ARG,                             # Menus.java:253
}

MENU_COMMAND = ImageJ_Updater

#: The one row of `MENU_ROWS`, which is `executer.ROW_DECLARATIONS`' `BUILT_LABELS`
#: paragraph: *what puts a label here is that the click the reference recorded completes*.
#: This one completes and leaves a bar with 105 fewer commands on it, which is what the
#: reference's click left too.
BUILT_LABELS = ("Refresh Menus",)

#: **Empty since [#529](https://github.com/aseeber/PyFiji/issues/529)**, and kept rather than
#: deleted for `clipboard.MENU_GAPS`' reason: `executer.ROW_DECLARATIONS` reads the name off
#: every command module, and an absent table and an empty one say different things to a
#: reader — the first that nobody has asked, the second that somebody asked and the answer is
#: none. `Refresh Menus` was the only entry, and the mechanism its sentence named — `a menu
#: bar rebuilt and replaced after the build` — retired with it.
MENU_GAPS = {}
