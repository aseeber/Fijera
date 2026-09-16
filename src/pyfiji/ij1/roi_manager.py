"""TRANSCRIPTION — ij/plugin/frame/RoiManager.java, `Analyze ▸ Tools ▸ ROI Manager...`.

2,987 lines — **the largest class backing any row in this tree**, nearly twice the second
(`ij.plugin.AVI_Reader`, 1,634) — and **the refusal is at statement one**, because this
class's `run` is its constructor and the constructor opens `super("ROI Manager")`, a
`ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-24`). So
[#329](https://github.com/aseeber/PyFiji/issues/329) files the row under **a non-image
top-level window** and adds no vocabulary. Findings:
`docs/wayfinder/analyze-tools-rows.md`.

    Analyze ▸ Tools ▸ ROI Manager...    ij.plugin.frame.RoiManager    IJ_Props.txt:362
                                                                      tools05

[#301](https://github.com/aseeber/PyFiji/issues/301) found that *pricing a row by its class's
size gets the answer upside down*, over four classes of 1244, 486, 209 and 191 lines. This is
that reading's limit case: the biggest file in the population reaches **statement one** of
statement one, and the three rows of this submenu — 327, 2,987 and 1,208 lines — cost exactly
the same single mechanism, which was already in the queue.

THE ROW WHOSE MECHANISM IS ITSELF
=================================
`ij.plugin.frame.RoiManager` is a name `tools/command_survey.py`'s `MECHANISM_NAMES` already
declares, for `Image ▸ Overlay ▸ From ROI Manager` and `To ROI Manager`
([#288](https://github.com/aseeber/PyFiji/issues/288), `ij1/overlay_commands.py`). Measured
against `command-inventory.tsv`, it is **the only one of that vocabulary's entries that is
itself a menu row's backing class**, and the row is this one.

So the queue holds two rows waiting on a class whose own row waits on a third thing, and
nothing in the queue says so — it ranks mechanisms and has no edges. That is not a defect in
the ranking (`the-mechanism-queue.md` §7 already says it cannot see a row nobody has
transcribed); it is a shape the vocabulary had not held before, and it is written here rather
than in the table because this is where the row lives.

**The refusal below therefore does not name its own class**, and that is deliberate twice
over. It would be circular — the mechanism a row waits on is not the row — and
`MECHANISM_NAMES`' patterns are asserted disjoint over every live refusal, so a sentence
carrying the literal `ij.plugin.frame.RoiManager` would be caught by that entry rather than by
`a non-image top-level window` and this row would join the two it is the mechanism for.
`generic_dialog.SAME_ROW_ABSENT` and `ij1/calibrator.py` state the same rule from the other
side: a refusal's sentence may not quote another refusal's name.

WHAT THE COMMITTED CELL SAYS, AND THE ONE TERM IN IT THAT IS NOT THE WINDOW
==========================================================================
`command-effects.tsv:370` records, identically on both specimens, `OK`, 69 ms and 77 ms:

    after   wins=Results|ROI Manager; roiman=0
    obs     wins=Results>Results|ROI Manager; roiman=none>0

`wins` is the frame. **`roiman` is not.** `command_effects.js:1694-1697` reads it as
`RoiManager.getInstance()`, answering `none` for null and `getCount()` otherwise, and
`getInstance:2081-2086` returns the `instance` static unless that is null *and* a macro is
running. So the `0` is written by `:99`'s `instance = this` — three statements above
`showWindow()` and twenty above the `WindowManager.addWindow` inside it — and it is the only
term in this submenu's three cells that a window going up did not produce.

**It also grades two branches the cell never mentions.** `instance` is only reached if both
early returns are skipped:

    :89   if (instance!=null) { WindowManager.toFront(instance); return; }
    :93   if (IJ.isMacro() && Interpreter.getBatchModeRoiManager()!=null) { ...; return; }

The harness drives every row through `IJ.run`, which sets `macroRunning` (`IJ.java:325-326`),
so `IJ.isMacro()` (`IJ.java:440-442`) is **true** on the measured arm and the second guard
turns entirely on its right conjunct. `Interpreter.getBatchModeRoiManager:2276-2284` answers
non-null only for a running interpreter in batch mode, and the reference is driven from `jjs`
rather than from ij1's macro interpreter. `roiman=0` rather than `roiman=none` is what says
so: had that arm been taken, `:99` would not have run, `instance` would still be null and the
key would not have moved. One key of one cell, discriminating a branch two calls down.

**PyFiji cannot assert that term and says so rather than answering it.** `roiman` is one of
the thirteen keys `command_survey.snapshot` refuses to produce — the same list `wins` is on,
for `the-image-census.md`'s reason — so a test over this row grades the *refusal* and the
committed cell's shape, and not a reproduction.

THE POSITION KEY IS IN THE TEAM'S FILE, WHICH IS `Line Width... `'S EVIDENCE INVERTED
====================================================================================
`showWindow:157` reads `Prefs.getLocation(LOC_KEY)` and `close:2664` writes
`Prefs.saveLocation(LOC_KEY, getLocation())`. `docs/wayfinder/ij-prefs-fixture.txt:39` carries
`.manager.loc=793,443` and `ij-prefs-audit.md:80` files it as geometry — so this window **has**
been opened and shut on the team's desktop, where
[#316](https://github.com/aseeber/PyFiji/issues/316) read `.line.loc`'s *absence* as evidence
that `LineWidthAdjuster.close` had never run there.

And the cell still moves no `prefs` term, for `Line Width... `'s reason rather than for a
different one: `Prefs.saveLocation` is inside `close()`, the constructor's last statements
return at once, and a sweep records before it dismisses
([#210](https://github.com/aseeber/PyFiji/issues/210)). So the key in the file is residue of
an earlier session and the cell is a window with no preference. The three rows of this submenu
remember their position in three different places and **none of the three cells records it**:
`fitter` nowhere, this one in `IJ_Prefs.txt`, `sync_windows` in a `static Point`.

WHAT THE FORK TABLE SAYS, AND WHY THE TRANSCRIPTION AGREES WITH IT
==================================================================
`macro-fork.tsv:370` gives this row **18 sites over five families** —
`checkbox`, `macro-running`, `open-dialog`, `save-dialog` and `yes-no-cancel` — which is the
most of any row in that file (the next is 12) and 18 of its 28 `class-level` attributions.
Every one of them is a button handler: `delete:562`, `open:804,811`, `saveOne:916`,
`saveMultiple:948`, `multiMeasure:1128-1130`, `multiCrop:1352-1353`, `removePositions:1852-1856`,
`options:1922-1924`, `scale:2411`, `close:2665`.

`class-level` is `tools/macro_fork.py` saying *nothing here decides whether this row reaches
these sites*, and this row is the one that whole reading was built around:
[#191](https://github.com/aseeber/PyFiji/issues/191) priced seeding the walk at the
constructor and refused, because the entire price fell here and every attribution it would
have bought was false. `macro_fork.CTOR_SEED_PRICE` was 14, then 11, and has been **0** since
[#226](https://github.com/aseeber/PyFiji/issues/226) took the seed — the constructor reaches
no fork-site method at all. A transcription that stops at `super("ROI Manager")` says the same
thing from the Python side, by hand, and the two readings did not consult each other.

WHAT IS NOT TRANSCRIBED
=======================
Everything, and it is all below `super`. In the constructor's order: the two early returns
(`:89-98`), `instance = this` and `new JList()` (`:99-100`), and `showWindow` (`:102`) — which
is itself 50 lines: four listener installs and `WindowManager.addWindow` (`:115-119`), a
`BorderLayout`, a `javax.swing.JList` in a `JScrollPane` with a prototype cell value
(`:121-132`), a `GridLayout` panel of **eleven** cells (see `BUTTONS` below), a `PopupMenu`
(`:150`), `GUI.scale`/`pack` and a width clamp at 270 px (`:151-156`), the location read
(`:157-161`) and `show()` (`:162`).

Then the class itself, which is a list editor with a second command dispatcher. The methods no
click on this row reaches, named with the brace walk's extents (`tools/macro_fork.py`'s
`_method_spans`) rather than with an eye's: `addRoi` (`:367-428`), `delete` (`:551-592`) and
`rename` (`:653-680`) over an `ArrayList` of `ij.gui.Roi`; `.roi` and `.zip` I/O through
`ij.io.RoiDecoder`, `RoiEncoder`, `OpenDialog` and `SaveDialog` — `open` (`:800-842`) and
`saveMultiple` (`:945-1004`); `measure` (`:1041-1078`) and `multiMeasure` (`:1100-1207`) into a
`ij.measure.ResultsTable`; the *Show All* overlay's `options` (`:1918-1959`) with its
`Prefs.showAllSliceOnly` and `useNamesAsLabels` writes; `multiCrop` (`:1338-1378`);
`scale` (`:2407-2425`), `rotate` (`:2437-2469`) and `translate` (`:2491-2507`); and
`runCommand` (`:2223-2323`) — a second `run(String)`-shaped dispatcher that `macro_fork`'s
`DISPATCH_LITERALS` counts and that `setOverlay:2913` calls with the literal `"show all"`.

`close()` at `:2660-2683` is worth naming on its own, because it is where three of this
class's absences meet: `Prefs.saveLocation`, `resetMultiMeasureResults()` — two statics
`ij1/analyzer.py:148-149` already names as absent — and a *Save the N displayed ROIs as an
overlay?* `GenericDialog` whose OK and Cancel labels are swapped (`setOKLabel("Discard")`,
`setCancelLabel("Save as Overlay")`). Nothing here reaches it; `ij.gui.ImageWindow.close` is
the mechanism `File ▸ Close` waits on and this is a different window's.

**And the class is `origin=null` in the inventory where its two neighbours are
`ij-1.54p.jar`.** That is not about this class: Fiji reloads a patched ij1 through
`ij1-patcher`, so `getProtectionDomain().getCodeSource()` answers null for bytes that are
sitting in the jar the whole time. `class_census.null_origin_rows` derives that population and
`command-inventory.md` rules on it; it is recorded here because a reader comparing the three
rows of this submenu meets the difference before they meet the explanation.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:31`, `public static final String LOC_KEY = "manager.loc"` — read at `showWindow:157` and
#: written at `close:2664`. **The team's `IJ_Prefs.txt` carries it**
#: (`docs/wayfinder/ij-prefs-fixture.txt:39`, `.manager.loc=793,443`), which is the inverse of
#: `line_width_adjuster.LOC_KEY`'s evidence: that key is absent from the same file and #316
#: read the absence as proof its `close` had never run there.
#:
#: Not in `prefs.REGISTRY`, which is `prefs.RESIZER_ZERO`'s and `ENLARGER_DISTANCE`'s
#: arrangement: that tuple is the audited set `tests/test_prefs.py` names key by key, and a
#: dotted per-window geometry key joins it only when a ticket audits it there.
LOC_KEY = "manager.loc"

#: `:32`, `private static final String MULTI_CROP_DIR = "multi-crop.dir"` — the second
#: preference key this class owns, read and written by `multiCrop:1344,1359`. Absent from the
#: team's file, which is the same reading `LOC_KEY`'s presence is the other half of.
MULTI_CROP_DIR = "multi-crop.dir"

#: `:88`'s `super("ROI Manager")`. **Not `ROI Manager...`**: the row's label carries an
#: ellipsis and the window's title does not, which is what `command-effects.tsv:370` quotes as
#: `wins=Results|ROI Manager`. `fitter.WINDOW_TITLE` is the same distinction twice over and
#: `sync_windows.WINDOW_TITLE` is the one row of this submenu where it does not arise.
WINDOW_TITLE = "ROI Manager"

#: `:33`, `private static final int BUTTONS = 11`, and **the name undercounts by two on
#: purpose or by accident and either way the reading is the same**: `showWindow:136-144` makes
#: *nine* `addButton` calls and `:146` and `:148` then add `showAllCheckbox` and
#: `labelsCheckbox` to the same `Panel`. The constant is the `GridLayout`'s **row** count
#: (`:135`, `new GridLayout(nButtons, 1, 5, 0)`), so it counts widgets and not buttons.
#: Declared because a transcription that built nine rows would lay the window out wrong and
#: nothing in the class would say so.
BUTTONS = 11

#: `:136-144`, the nine button labels in the order the grid takes them, with the ninth spelled
#: as `:38` spells it — `"More "+'»'`, a trailing space and a right double angle quote.
#: `image_canvas.py:801` already carries `("Add to ROI Manager", "Add to Manager")` for the
#: image popup's own relabelling, which is a different table and a different window.
BUTTON_LABELS = (
    "Add [t]", "Update", "Delete", "Rename...", "Measure",        # :136-140
    "Deselect", "Properties...", "Flatten [F]", "More »",    # :141-144
)

#: `:37`, `private static int rows = 15` — the `JList`'s visible row count, and a **static**,
#: so a window that was resized before it was shut opens at the new height. One of the four
#: writes `docs/wayfinder/static-writers.tsv` records for this row (`:14-17`); none of them is
#: reached by a click on it.
LIST_ROWS = 15

#: The mechanism this row waits on, at statement one. One sentence naming one mechanism, and
#: **it does not name this class** — see the module docstring: `command_survey.MECHANISM_NAMES`
#: declares `ij.plugin.frame.RoiManager` for the two `Image ▸ Overlay` rows that wait on this
#: window, its patterns are asserted disjoint over every live refusal, and a row may not quote
#: another row's mechanism. `line_width_adjuster.NOT_TRANSCRIBED_SENTENCE`'s rule for the rest:
#: the list, the I/O and the second dispatcher are named in the docstring and not in here.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInFrame, which this class's "
    "constructor is (RoiManager.java:88, super(\"ROI Manager\")) — and the whole of its 2987 "
    "lines is below that statement: a javax.swing.JList of selections in a JScrollPane beside "
    "an eleven-cell grid of buttons and checkboxes (showWindow:114-163), shown at :162, over "
    "an ArrayList the nine buttons add to, measure and write out as .roi and .zip")


class RoiManager:
    """RoiManager, RoiManager.java:30-2987. A `PlugInFrame`, one row, and the largest class
    backing any row in this tree.
    """

    def run(self, arg):
        """The constructor, RoiManager.java:87-103, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s
        reason: the door `executer` opens, and a refusal inside an object's initialisation is
        one a caller cannot catch as a row's answer.

        **The raise is here and there is no `_refuse` helper**, which is
        [#301](https://github.com/aseeber/PyFiji/issues/301)'s finding applied rather than
        `memory_monitor`'s shape copied: `claim_audit.refusing_functions` grades a whole
        `def`, so a `run` whose body is a *call* reads as a transcription and
        `mechanism_reach`'s `sealed` walk seals on it.

        **This is the one-argument constructor and not `RoiManager(boolean)`.**
        `:106-112` builds a manager that is never displayed, for the batch-mode interpreter,
        and `Executer` cannot reach it — `IJ.runPlugIn` instantiates through the no-argument
        one. Named because the two share a `super("ROI Manager")` and a reader diffing them
        would otherwise have to work out which this file is.
        """
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")   # :88


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:362`'s `tools05`. **No `MENU_ROWS` and no
#: `MENU_COMMAND`**: `executer._register_module` reads that as a module which registers a
#: refusal and no command.
#:
#: `ij1/overlay_commands.py`'s `MENU_GAPS` holds `From ROI Manager` and `To ROI Manager` and
#: names *this class* as what they wait on. Three labels, two tables, one window — and the two
#: over there are the reason the sentence above may not spell the class's own name.
MENU_GAPS = {
    "ROI Manager...": NOT_TRANSCRIBED_SENTENCE,       # IJ_Props.txt:362 tools05
}
