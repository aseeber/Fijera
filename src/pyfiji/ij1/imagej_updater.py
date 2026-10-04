"""TRANSCRIPTION — ij/plugin/ImageJ_Updater.java, and the one branch that gives one class
two different answers.

`ImageJ_Updater` backs **two** menu rows, and they are the only pair in this tree whose
answers come from different refusal vocabularies:

    Help > Update ImageJ...     ij.plugin.ImageJ_Updater          NoFaithfulForm
    Help > Refresh Menus        ij.plugin.ImageJ_Updater("menus") NeedsMechanism

`docs/wayfinder/the-scope-floor.md` §2 predicted exactly this when it ruled the first of
them — *"`Help > Refresh Menus` is `ImageJ_Updater` at `arg="menus"` -> `Menus.update
ImageJMenus()`, touching no jar. **Buildable, and the reason the ruling is per row.**"*
[#315](https://github.com/aseeber/PyFiji/issues/315) is that row arriving, and the
prediction holds in the half that matters — nothing here goes near a jar — and fails in
the half the sentence guessed at: it is not buildable, and what stops it is a mechanism
that has carried two other rows since [#158](https://github.com/aseeber/PyFiji/issues/158)
declared it.

**The branch is one `String.equals` and it is the first statement of `run`** (`:17`). It
runs before the applet guard at `:21`, before `getResource("/ij/IJ.class")` at `:23` and
before every line `executer.NO_FAITHFUL_FORM` speaks about, so the ruled row's whole
argument — *"overwrites the running ij.jar, and PyFiji has none to overwrite"* — is
unreachable from this one. A class-shaped reading would have given both rows one answer;
`two-doors.md`'s rule is that which door a row takes is an arm ruling, and this is that
rule with the arms one line apart.

WHY `Refresh Menus` REFUSES, WHEN EVERY STATEMENT UNDER IT IS TRANSCRIBED
========================================================================
`updateMenus` (`:183-190`) is a two-armed wrapper over one call, and `Menus.update
ImageJMenus` (`Menus.java:1705-1714`) is six statements. `UPDATE_IMAGEJ_MENUS` below
pairs each with what answers it here, and **five of the six are answered** — the reset,
the rebuild, the error report, the macro set and the status line all exist and all run.

What does not exist is anywhere for the result to go. `menus.reset_menu_bar`'s own
docstring is the witness, and it was written before this row had a ticket: it says the
block is *"what makes a **second** `add_menu_bar` in one process safe, which PyFiji needs
and a JVM gets for free"*. PyFiji can rebuild the model as often as it likes. What it
cannot do is show the rebuilt bar.

**And that is still true after [#515](https://github.com/aseeber/PyFiji/issues/515), which
built the half this row does not use.** That ticket made `ui/main_window` the tree's peer,
so `Menus.installPlugin`'s `menu.add(item)` now draws a row, binds its accelerator and
reaches the command — `Plugins ▸ Shortcuts ▸ Add Shortcut...` runs. It changes nothing
here, and the reason is structural rather than a shortfall: `menus.set_menu_bar_peer`
records *which `MenuBar` object* the peer was installed over and `menus.showing` asks
identity, exactly as AWT asks `peer != null` of a component. `updateImageJMenus` builds a
**different** `MenuBar` (`:1707-1708`), so every `add` inside the rebuild is model-only, by
the same rule that makes every `add` inside the first `addMenuBar` model-only. What is
missing is the statement after it — ij1's `ij.setMenuBar(mbar)` at `Menus.java:271-273`,
the adoption — plus a ruling on which of `_build_menus`' eight mechanisms re-run when the
bar is replaced, since `Menus.updateImageJMenus` calls none of them and Fiji's measured
answer is that **105 commands and 126 leaves disappear** until the next restart
(`docs/wayfinder/the-menu-census.md` §5).

So a `Refresh Menus` that called `menus.add_menu_bar()` and returned would be a **false
green** of the exact kind this repo exists to refuse: every statement would execute, the
model would genuinely be rebuilt from a rescanned plugins directory, nothing on screen
would change, and the row would report success. The committed cell cannot tell that apart
from a correct run either — see `SILENT_ON_BOTH_SPECIMENS` below — which is why the
refusal is decided from the source and not from the reference.

THE MEASURED CELL PROVES WHICH ARM OF `updateMenus` ij1 TOOK, AND IT IS THE QUIET ONE
====================================================================================
`docs/wayfinder/command-effects.tsv`'s `Refresh Menus` row is `-` in `after` and `-` in
`obs` on **both** specimens: of the twenty-five terms the harness reads, not one moved.
That is `command_survey --pane tier`'s `silent` predicate, and on this row it is also a
reading of a branch. `updateMenus` logs *"Refresh Menus: N ms"* under `IJ.debugMode`
(`:187`) and says nothing otherwise (`:189`), and `IJ.log` opens a `Log` window that the
harness counts in `wins` and `titles`. Both specimens recorded neither. So `IJ.debugMode`
was false for both readings, and the cell grades the `else` at `:189`.

**The durations are the other half of that reading and they do not agree**: 8,023 ms on
specimen A and 152,705 ms on specimen B, a factor of nineteen for a row whose observable
effect is nothing at all. `ms` is the only column of this cell that moved, the tier is
computed from the terms and not from the clock, and a row can therefore be `invariant`
and take two and a half minutes. Recorded because a later reader timing a PyFiji
`Refresh Menus` against *"the reference"* would be comparing against whichever of the two
they happened to read.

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
  it just built; `menus.get_plugin_count`/`get_macro_count` are module-level and read the
  same counters the rebuild wrote. `menus_updated_status` below takes them as arguments
  for the reason `ij.free_memory` takes its two: a formatter a test can drive without a
  machine.
"""
from __future__ import annotations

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

#: The mechanism this row waits on. **Already declared and already carrying two rows** —
#: `hotkeys.MENU_GAPS`' `Add Shortcut...` and `Add Shortcut by Name...` — so this ticket
#: adds a third row to a name and no name to the vocabulary.
#:
#: **That stopped being true at [#515](https://github.com/aseeber/PyFiji/issues/515), and
#: the two halves came apart in the direction this module's own docstring predicted.** The
#: name was `a menu bar that gains a row after the build` and it was chosen, in
#: `command_survey.MECHANISM_NAMES`' own words, for *the widest form of that mechanism
#: rather than the narrowest* — a judgement #315 recorded and #515 collected on. #515 built
#: the narrow form: `ui/main_window` is now the tree's peer and `Menus.installPlugin`'s
#: `menu.add(item)` draws. The wide form is untouched, so the name retired with its two
#: rows and this one re-files onto a name for the rebuild alone. **A re-file frees no row**,
#: which is why it is recorded here rather than claimed as progress.
#:
#: One sentence naming one mechanism, `java_properties.NOT_TRANSCRIBED_SENTENCE`'s rule:
#: the argument lives in this module's docstring and never in the refusal, because
#: `tests/test_command_registry.py` requires exactly one `MECHANISM_NAMES` pattern to
#: match a live refusal and a sentence that reached for a second name would file this row
#: under somebody else's.
#:
#: **It names the widest form of that mechanism rather than the narrowest**, and the
#: difference is the finding: the two rows already here add *one* row to a built bar,
#: where this one replaces every row of it.
#: **The five answered statements are referred to and never spelled**, which is
#: `image_info`'s discipline for the same hazard one level down: a refusal sentence is swept
#: by `tools/claim_audit.py`, which cannot tell a class named because it is *absent* from one
#: named because it is *present*, and listing five transcribed names here would have put all
#: five into that tool's residue as things a prose ruling owes. `UPDATE_IMAGEJ_MENUS` is the
#: list, one screen above, and it is graded from both ends.
NOT_TRANSCRIBED_SENTENCE = (
    "a menu bar rebuilt and replaced after the build, which is "
    "Menus.updateImageJMenus (Menus.java:1705-1714) and is not the row-level mechanism "
    "#515 built: that ticket made ui/main_window the tree's peer, so a row added to the "
    "bar that is showing now draws and binds its key, while :1707-1708 adds no row to it "
    "at all — it builds a second bar over a rescanned plugins directory and the frame "
    "adopts the whole of it. menus.set_menu_bar_peer binds the peer to one MenuBar "
    "object and menus.showing asks identity, so every add inside a rebuild is model-only "
    "by construction, which is the answer AWT gives for an unpeered menu and the reason "
    "this gap survived the row-level one intact. Five of the six statements are answered "
    "in this module's UPDATE_IMAGEJ_MENUS and the model is genuinely rebuilt, so a "
    "version of this row that ran every statement would report success having changed "
    "nothing a click can reach")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `java_properties._refuse`'s contract — see `thread_lister._refuse` for the reason
    repeated.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def menus_updated_status(n_plugins, n_macros):
    """`Menus.java:1713` — the status line `updateImageJMenus` ends on.

        IJ.showStatus("Menus updated: "+m.nPlugins + " commands, " + m.nMacros + " macros");

    **Both nouns are plural unconditionally**, so one command reads *"1 commands"*. That
    is ij1's and ADR 0005 reproduces its defects; `ij.free_memory`'s unit switch and
    `java_properties.cores`' singular are the same rule applied in both directions, and
    the pair is why this is spelled rather than formatted.

    Transcribed although the row refuses above it, for `java_properties.show`'s reason:
    the assertable part of a class that stops early is its *shape*, and a formatter is
    the one piece of this row a test can grade without a menu bar to show.
    """
    return f"Menus updated: {n_plugins} commands, {n_macros} macros"


def update_menus(debug_mode=False):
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
    asserting the absence of a window nothing opened.

    Both arms refuse, and at the same place: the call they share.
    """
    if debug_mode:                                          # :184
        _refuse()                                           # :186
    _refuse()                                               # :189


def run(arg):
    """`ImageJ_Updater.run`, `ImageJ_Updater.java:16-83` — the fork and nothing below it.

    `arg.equals("menus")` at `:17` returns at `:19` without reaching one line of the
    update path, which is why this file can exist at all while `Update ImageJ...` is
    ruled by `executer.NO_FAITHFUL_FORM`. Any other argument is that row's, and raising
    here rather than falling through keeps the two answers from meeting: a reader who
    lands on this function with `""` should be sent to the table that rules it, not
    given this row's mechanism sentence.
    """
    if arg == MENUS_ARG:                                    # :17
        update_menus()                                      # :18
        return                                              # :19
    raise NotTranscribed(
        "ImageJ_Updater.run below the arg==\"menus\" fork at ImageJ_Updater.java:17 is "
        "Help > Update ImageJ..., which executer.NO_FAITHFUL_FORM rules by "
        "docs/adr/0018-refusal-classes.md and this module does not answer")


#: `MENU_GAPS` and no `MENU_ROWS`: the class is transcribed and no row runs, which is
#: `java_properties`' and `image_info`'s shape. `Update ImageJ...` is deliberately absent
#: from this table — `executer.register_menu_rows` consults `NO_FAITHFUL_FORM` first
#: (`executer.py:1722-1724`), and a second claim on that label here would be a second
#: answer to one row.
MENU_GAPS = {
    "Refresh Menus": NOT_TRANSCRIBED_SENTENCE,              # Menus.java:253
}
