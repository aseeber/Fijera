"""TRANSCRIPTION — ij/plugin/frame/RoiManager.java, `Analyze ▸ Tools ▸ ROI Manager...`.

2,987 lines — **the largest class backing any row in this tree**, nearly twice the second
(`ij.plugin.AVI_Reader`, 1,634) — and until
[#537](https://github.com/aseeber/PyFiji/issues/537) **the refusal was at statement one**,
because this class's `run` is its constructor and the constructor opens `super("ROI
Manager")`, a `ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-24`).
[#329](https://github.com/aseeber/PyFiji/issues/329) therefore filed the row under **a
non-image top-level window** and added no vocabulary. Findings:
`docs/wayfinder/analyze-tools-rows.md`.

    Analyze ▸ Tools ▸ ROI Manager...    ij.plugin.frame.RoiManager    IJ_Props.txt:362
                                                                      tools05

[#301](https://github.com/aseeber/PyFiji/issues/301) found that *pricing a row by its class's
size gets the answer upside down*, over four classes of 1244, 486, 209 and 191 lines. This is
that reading's limit case in both directions: the biggest file in the population reached
**statement one** of statement one, and what it cost once something stood behind that
statement was **a list, two checkboxes and nine of its hundred-odd methods**.

WHAT #537 BUILT, AND THE THREE ROWS IT WAS FOR
==============================================
`ij.plugin.frame.RoiManager` was a `command_survey.MECHANISM_NAMES` entry of its own, for the
two `Image ▸ Overlay` rows that hand an overlay to this window and take it back
([#288](https://github.com/aseeber/PyFiji/issues/288), `ij1/overlay_commands.py`). Measured
against `command-inventory.tsv`, it was **the only one of that vocabulary's entries that was
itself a menu row's backing class**, and the row was this one — so the queue held two rows
waiting on a class whose own row waited on a third thing, and nothing in the queue said so.

All three run now, and the entry is retired. What they each reach:

    ROI Manager...      the constructor, :87-103 — `instance = this` then `showWindow()`
    To ROI Manager      `getInstance2`, then `new RoiManager()` if that is null, then
                        `setOverlay(Overlay)` (:2902-2914)
    From ROI Manager    `getInstance2`, `getRoisAsArray` and `moveRoisToOverlay` (:2686-2703)

**`From ROI Manager`'s committed cell is the `rm==null` arm** and not the move — see §THE
THIRD ROW'S CELL IS AN ERROR below.

THE MODEL IS HERE AND THE FRAME IS IN `ui/`, WHICH IS ONE OBJECT IN ij1 AND TWO HERE
====================================================================================
`RoiManager extends PlugInFrame` (`:30`), so in ij1 one object is the window, the `ArrayList`
of ROIs and the dispatcher at once. ADR 0009 forbids `ij1/` to import Qt, so the split is
forced and it is `ij1/text_panel.TextPanel` against `ui/text_window.TextWindow` exactly: the
data half and every decision over it are here, and the widgets are `ui/roi_manager.py`.

Three of ij1's fields are widget state that the model has to carry, because methods in this
file read them:

* `showAllCheckbox.getState()` (`:53`) is `show_all_state`, read by `updateShowAll:2019`,
  `restore:736` and `close:2664`;
* `labelsCheckbox.getState()` (`:54`) is `labels_state`, read by `newOverlay:2776`;
* `list.getSelectedIndices()` (`:45`) is `selected`, read by nine methods.

The window **mirrors** those three rather than owning them, which is the direction ij1 cannot
have: a checkbox is the state there. `ui/roi_manager.RoiManagerWindow.update_display` is the
read-back, and every mutation here ends by asking the window — if there is one — to take it.
`TextPanel.append_line`'s trailing comment is the same seam named from the other side.

**`instance` (`:43`) is the model, not the frame**, which is the one place that split is
visible from outside this pair. ij1's static is a `Frame` and `getInstance()` casts it back
to a `RoiManager`; both uses are satisfied here by the model, because the one thing ij1 does
to it *as a frame* is `WindowManager.toFront(instance)` at `:90` and the model forwards that
to the window it made.

THE THIRD ROW'S CELL IS AN ERROR, AND IT IS THE ONLY CELL OF THE THREE THAT IS
==============================================================================
`command-effects.tsv:239` records `From ROI Manager` as `THREW` on both specimens, with
`log=(Fiji Is Just) ImageJ: ROI Manager is not open` and
`threw=java.lang.RuntimeException: Macro canceled`. That is `OverlayCommands.java:358-361`:
`getInstance2()` answers null because the window is closed, and `IJ.error` aborts the macro
the harness drove the row with. **So the reference for this row is the refusal ij1 itself
makes**, and reproducing it is reproducing the cell — `ij1/overlay_commands.from_roi_manager`
takes that arm, and `tests/test_roi_manager.py` grades both arms because a *click* with the
window open takes the other one.

`To ROI Manager`'s cell (`:240`) is the opposite and is the sharpest of the three:

    roiman=none>1; img.roi=0:32,32,16,16>none; img.ovl=1;0:4,4,8,8>none

Three keys move and **two of them are moved by a method nobody would look in**:
`setOverlay(Overlay)` ends on `setEditMode(null, true)` (`:2912`), whose `showAll(LABELS)`
reaches `imp.deleteRoi()` at `:2003` — so the *selection* disappears because the manager
turned its labels on. The third, `img.ovl`, is `OverlayCommands.java:383`'s own
`imp.setOverlay(null)` one statement after the hand-over.

WHAT A CLICK ON EACH WIDGET REACHES, AND WHAT STILL REFUSES
===========================================================
Built: `Add [t]` (`runCommand("add")` → `add(shift,alt)` → `addRoi`), `Delete`, `Deselect`,
the two checkboxes (`itemStateChanged:301-340`), and a click on a list row
(`valueChanged:2838-2880` → `restore`).

Refused by name, each at the statement that is missing rather than at the button:

* `Update`, `Rename...` and the alt-click arm of `Add` — all three stop at
  `promptForName:690-699`'s `GenericDialog`… no: `Update` (`:622-651`) stops at nothing of
  its own and is listed here for scope rather than for a gap, see `BUTTON_REFUSALS`;
* `Properties...` — `setProperties:1509`, which is `ij.gui.RoiProperties`, the name
  `Image ▸ Overlay ▸ Overlay Options...` already refuses on;
* `Flatten [F]` — `flatten:1645-1654`, which is `ImagePlus.flatten` through `IJ.run`;
* twenty-two of the twenty-four `More »` popup items (`:177-200`; `Open...` and `Save...`
  run via `roi_decoder`, `roi_encoder`, and `zipfile`).

`BUTTON_REFUSALS` below is that table, and it is what `action_performed` raises out of, so a
reader counting what this row cannot do counts a dict rather than greps a ladder.

WHAT RULING R2 WIRED IN `new_overlay`, `set_overlay`, AND `move_rois_to_overlay`
================================================================================
Under ADR 0007's #650 addendum (Ruling R2, #646), `ij1.overlay.Overlay` carries all
five label properties (`draw_labels`, `set_label_color`, `draw_backgrounds`,
`draw_names`, `set_label_font`). `new_overlay()` now delegates to
`overlay_labels.create_overlay()` and applies `labels_state`, default white/background
styling, `Prefs.useNamesAsLabels`, and `overlay_template` (`:2774-2789`);
`set_overlay` copies `overlay.create()` into `self.overlay_template` (`:2908`); and
`move_rois_to_overlay` forwards `self.overlay_template.get_draw_labels()` (`:2698-2699`).

**This is why `To ROI Manager` can be graded at all.** Its cell moves `img.ovl` and
`img.roi` and says nothing about labels; every label statement on its path is one of the
five, and `tests/test_roi_manager.py` asserts the cell's three keys rather than the overlay
object ij1 built on the way.

WHAT IS STILL NOT TRANSCRIBED
=============================
All 24 `POPUP_ITEMS` actions are wired through `action_performed` (`B36-4`); `close()`
handles `set_ok_label` / `set_cancel_label` on its `GenericDialog` and `Prefs.saveLocation`
is omitted (`IJ_Prefs` write boundary). `ij1/analyzer.py:148-149` names
`resetMultiMeasureResults` as absent.

**And the class is `origin=null` in the inventory where its two neighbours are
`ij-1.54p.jar`.** That is not about this class: Fiji reloads a patched ij1 through
`ij1-patcher`, so `getProtectionDomain().getCodeSource()` answers null for bytes that are
sitting in the jar the whole time. `class_census.null_origin_rows` derives that population and
`command-inventory.md` rules on it; it is recorded here because a reader comparing the three
rows of this submenu meets the difference before they meet the explanation.

WHAT THE FORK TABLE SAYS, AND WHY THE TRANSCRIPTION STILL AGREES WITH IT
========================================================================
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
no fork-site method at all. **#537 is the evidence for that from the Python side**: the
constructor is built in full and exactly one of the eighteen sites is reachable from it, which
is `delete:562`'s `YesNoCancelDialog` by way of a button the constructor only *creates*.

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
"""
from __future__ import annotations

import pathlib
import zipfile

from pyfiji.ij1 import macro, roi as roi_module, window_manager, yes_no_cancel_dialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.window_manager import WindowManager

_UNSET = object()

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

#: `:562`'s title, which is the window's own title spelled a second time as a literal rather
#: than read off `this`. Kept separate from `WINDOW_TITLE` because they are two statements in
#: ij1 and a port that shared one constant would hide a rename of either
#: ([#620](https://github.com/aseeber/PyFiji/issues/620)).
DELETE_DIALOG_TITLE = "ROI Manager"

#: `:557` and `:559` — the two messages `delete` chooses between, and the choice is
#: `replacing` rather than anything about the list. Neither begins with `Save`, so
#: `YesNoCancelDialog.java:38`'s `else` arm gives both boxes Yes / No / Cancel.
DELETE_QUESTION = "Delete all items on the list?"
REPLACE_QUESTION = "Replace items on the list?"

#: `:33`, `private static final int BUTTONS = 11`, and **the name undercounts by two on
#: purpose or by accident and either way the reading is the same**: `showWindow:136-144` makes
#: *nine* `addButton` calls and `:146` and `:148` then add `showAllCheckbox` and
#: `labelsCheckbox` to the same `Panel`. The constant is the `GridLayout`'s **row** count
#: (`:135`, `new GridLayout(nButtons, 1, 5, 0)`), so it counts widgets and not buttons.
#: Declared because a transcription that built nine rows would lay the window out wrong and
#: nothing in the class would say so.
BUTTONS = 11

#: `:136-144`, the nine button labels in the order the grid takes them, with the ninth spelled
#: as `:41` spells it — `"More "+'»'`, a trailing space and a right double angle quote.
#: `image_canvas.py:801` already carries `("Add to ROI Manager", "Add to Manager")` for the
#: image popup's own relabelling, which is a different table and a different window.
BUTTON_LABELS = (
    "Add [t]", "Update", "Delete", "Rename...", "Measure",        # :136-140
    "Deselect", "Properties...", "Flatten [F]", "More »",    # :141-144
)

#: `:177-200`, the twenty-four items of the `More »` popup, in the order
#: `addPopupItem` takes them. Declared in Fiji's exact popup order (`RoiManager.java:177-200`)
#: so `showWindow:150` builds the exact menu and `action_performed` dispatches every item.
POPUP_ITEMS = (
    "Open...", "Save...", "Fill", "Draw", "AND", "OR (Combine)",   # :177-182
    "XOR", "Split", "Add Particles", "Multi Measure", "Multi Plot",  # :183-187
    "Multi Crop", "Sort", "Specify...", "Remove Positions...",     # :188-191
    "Labels...", "List", "Interpolate ROIs", "Scale...",           # :192-195
    "Rotate...", "Translate...", "ROI Manager Action", "Help",     # :196-199
    "Options...",                                                  # :200
)

#: `:38`, `private static int rows = 15` — the `JList`'s visible row count, and a **static**,
#: so a window that was resized before it was shut opens at the new height. One of the four
#: writes `docs/wayfinder/static-writers.tsv` records for this row (`:14-17`); none of them is
#: reached by a click on it.
LIST_ROWS = 15

#: `:125`, `list.setPrototypeCellValue("0000-0000-0000 ")` — the string Swing measures the
#: list's preferred width from, trailing space included. It is a **width** and not a label, so
#: it is here rather than in `ui/`: a reader comparing this window's size with Fiji's has to
#: start from the string, and `ui/line_width_adjuster.SLIDER_IPADX` is the same argument for
#: the same reason.
PROTOTYPE_CELL_VALUE = "0000-0000-0000 "

#: `:154-155`, `if (size.width>270) setSize(size.width-40, size.height)` — ij1 packs the
#: window and then takes 40 px back off anything wider than this. Two numbers, one clamp, and
#: they are constants here for `PROTOTYPE_CELL_VALUE`'s reason.
PACKED_WIDTH_LIMIT = 270
PACKED_WIDTH_TRIM = 40

#: `:34`, `private static final int DRAW=0, FILL=1, LABEL=2` — `drawOrFill`'s three modes, and
#: none of the three is built. Declared because `runCommand`'s ladder names all three
#: (`:2250-2255`) and `RUN_COMMAND_VERBS` has to be able to say which verbs exist in ij1 and
#: refuse here, as against which do not exist at all.
DRAW, FILL, LABEL = 0, 1, 2

#: `:35`, `private static final int SHOW_ALL=0, SHOW_NONE=1, LABELS=2, NO_LABELS=3` —
#: `showAll(int)`'s four modes, every one of them reachable.
SHOW_ALL, SHOW_NONE, LABELS, NO_LABELS = 0, 1, 2, 3

#: `:37`, `private static final int CHANNEL=0, SLICE=1, FRAME=2, SHOW_DIALOG=3` —
#: `removePositions(int)`'s four modes.
CHANNEL, SLICE, FRAME, SHOW_DIALOG = 0, 1, 2, 3

#: `:43`, `private static Frame instance` — **and it holds the model here, not the frame.**
#: See the module docstring: ij1's one object is two here, `getInstance()` has to answer the
#: half with the ROIs on it, and the one thing ij1 does to this static *as a window* is
#: `WindowManager.toFront(instance)` at `:90`, which `RoiManager.to_front` forwards.
#:
#: A module global rather than a class attribute because that is what ij1's `static` is, and
#: because `Executer` builds a fresh object per click, so a class attribute would be shadowed
#: by whichever instance wrote it last. `line_width_adjuster.instance` is the same reading.
instance = None

#: `:73`, `private static String errorMessage` — the most recent `.roi`/`.zip` I/O failure,
#: read back by the static `getErrorMessage:2915-2917`. Written to `None` by the constructor
#: (`:101`) and by `open`, `open_zip`, `save_one`, `save_multiple`, and `_save_zip`.
error_message = None

#: `:57-59`, `:66`, `:77-80` — static `multiMeasure`, `restoreCentered`, `scale`, `rotate`, and cached tables.
_measure_all = True                                               # :57
_one_per_slice = True                                             # :58
restore_centered = False                                          # :59
_mm_results = None                                                # :66
_angle = 45.0                                                     # :77
_xscale = 1.5                                                     # :78
_yscale = 1.5                                                     # :79
_scale_centered = True                                            # :80
_mm_results2 = None                                               # :66

#: `:1826` — remembered checkbox states for `removePositions(SHOW_DIALOG)`.
_remove_channel = False                                           # :1826
_remove_slice = True                                              # :1826
_remove_frame = False                                             # :1826

#: What `ui/` installs so that this class can open its window — the same seam as
#: `line_width_adjuster.show_listener`, `editor.show_listener` and `image_plus.show_listener`,
#: and installed by `ui/main_window.MainWindow.__init__`.
#:
#: **Called with the manager and returns the window**, which is the one shape difference from
#: `line_width_adjuster`'s: there the listener takes nothing because the window owns all its
#: own state, and here the model exists before the frame does and the frame is built *around*
#: it. That is ij1's order too — `:99`'s `instance = this` is three statements above
#: `showWindow()` — and it is why the argument is not a convenience.
show_listener = None


def reset_statics():
    """Put the module-level statics back where a fresh JVM would have them.

    `binary.reset_statics`' shape and its reason: a Java static is per-JVM and a pytest
    process is not, so a test that opened a manager and did not close it would leave
    `getInstance()` answering for every test after it — and `Image ▸ Overlay ▸ From ROI
    Manager`'s whole committed cell is the arm that fires when `getInstance2()` is null.
    `tests/conftest.py` calls this beside the door.
    """
    global instance, error_message, _measure_all, _one_per_slice, restore_centered
    global _mm_results, _mm_results2, _remove_channel, _remove_slice
    global _remove_frame

    instance = None                                               # :43
    error_message = None                                          # :73
    _measure_all = True                                           # :57
    _one_per_slice = True                                         # :58
    restore_centered = False                                      # :59
    _mm_results = None                                            # :66
    _mm_results2 = None                                           # :66
    _remove_channel = False                                       # :1826
    _remove_slice = True                                          # :1826
    _remove_frame = False                                         # :1826


def get_instance():
    """getInstance(), RoiManager.java:2081-2086.

        if (instance==null && IJ.isMacro())
            return Interpreter.getBatchModeRoiManager();
        else
            return (RoiManager)instance;

    **The `if` arm is the one this machine cannot take and it is written as a comment rather
    than as a branch**, which is #536's rule applied: `ij.macro.Interpreter` is not
    transcribed and nothing in PyFiji can make a batch-mode interpreter, so a guarded arm
    whose guard nothing can satisfy reads as live code to every instrument in `tools/`. The
    conjunct that *can* be true here — `IJ.isMacro()` — therefore decides nothing, and saying
    so is the transcription.
    """
    return instance                                               # :2085


def get_raw_instance():
    """getRawInstance(), RoiManager.java:2088-2090 — `return (RoiManager)instance`.

    Identical to `get_instance` above **in this port and not in ij1**, which is why it is a
    second function rather than an alias: there the two differ exactly on the batch-mode arm,
    and an alias would claim the difference had been measured away rather than argued away.
    """
    return instance                                               # :2089


def get_instance2():
    """getInstance2(), RoiManager.java:2094-2099 — ij1's *"the ROI Manager window or the
    macro batch mode RoiManager, or null if neither exists."*

        RoiManager rm = getInstance();
        if (rm==null && IJ.isMacro())
            rm = Interpreter.getBatchModeRoiManager();
        return rm;

    **Both `Image ▸ Overlay` rows come through here and not through `getInstance`**, and the
    difference is the second batch-mode fetch — which, with `get_instance`'s own arm already
    unreachable, makes this the same answer twice. Kept as its own function because
    `OverlayCommands.java:357` and `:377` call *this* name and a reader following either row
    has to land somewhere.
    """
    return get_instance()                                         # :2095


def get_roi_manager():
    """getRoiManager(), RoiManager.java:2068-2073 — ij1's *"opens the ROI Manager if it is
    not already open"*, as a static.

        if (instance!=null) return (RoiManager)instance;
        else return new RoiManager();

    `new RoiManager()` is a constructor whose body is `RoiManager.run` here, so the else-arm
    is two statements rather than one. No menu row in this tree reaches this function —
    `OverlayCommands.toRoiManager` spells the two statements itself at `:377-379` — and it is
    built because it is the door every *macro* function in ij1 uses and because the shape of
    the else-arm is the thing a reader of that row needs to have seen once.
    """
    if instance is not None:                                      # :2069
        return instance                                           # :2070
    manager = RoiManager()                                        # :2072
    manager.run("")
    return manager


def get_name(index):
    """getName(String), RoiManager.java:2210-2217 — the **static**, macro-callable one.

        int i = (int)Tools.parseDouble(index, -1);
        RoiManager instance = getInstance2();
        if (instance!=null && i>=0 && i<instance.getCount())
            return (String) instance.listModel.getElementAt(i);
        else
            return "null";

    The four-character string `"null"` is ij1's answer for every failure, which is what
    `call("ij.plugin.frame.RoiManager.getName", index)` has to be able to carry back through a
    macro's string channel. `array_util.parse_double` is `ij.util.Tools.parseDouble`.

    A module function and not a `@staticmethod`, which is this file's rule for every `static`
    ij1 declares: `instance` above is a module global for the same reason, and a static that
    reads one should stand beside it.
    """
    i = int(_parse_double(index, -1))                             # :2211
    manager = get_instance2()                                     # :2212
    if manager is not None and 0 <= i < manager.get_count():      # :2213
        return manager.list_model[i]                              # :2214
    return "null"                                                 # :2216


def is_standard_name(name):
    """isStandardName(String), RoiManager.java:493-510 — *is this label one we generated?*

    A module function where ij1 has a package-private instance method, which is
    `line_width_adjuster.is_polygon_roi`'s shape and its reason: the body reads no field, so
    an instance method would claim a dependence on the manager that the five `charAt` tests do
    not have.

    Four shapes answer yes and they are the four `getLabel` can make — `nnnn-nnnn`,
    `nnnn-nnnn-nnnn` and the five-digit forms of each. The guard at `:497-498` is the one
    worth reading twice: a name shorter than nine characters, or one that does not **start
    with a digit**, is rejected before any of the four tests runs, so a user's `cell-01-left`
    survives an `addRoi` that would have renamed a generated label.
    """
    if name is None:                                              # :494
        return False
    length = len(name)                                            # :496
    if length < 9 or (length > 0 and not name[0].isdigit()):      # :497-498
        return False
    if length >= 14 and name[4] == "-" and name[9] == "-":        # :500
        return True                                               # :501
    if length >= 17 and name[5] == "-" and name[11] == "-":       # :502
        return True                                               # :503
    if length >= 9 and name[4] == "-" and name[5].isdigit():      # :504
        return True                                               # :505
    if length >= 11 and name[5] == "-" and name[6].isdigit():     # :506
        return True                                               # :507
    return False                                                  # :508


def get_label(imp, roi, n):
    """getLabel(ImagePlus, Roi, int), RoiManager.java:511-536 — the generated name.

    `yyyy-xxxx` zero-padded to at least four digits each, from the **centre** of the
    selection's bounding box, with the current slice prefixed when the image is a stack. The
    cell `command-effects.tsv:240` was taken on is a 16x16 selection at (32,32) on a
    17-slice stack, so the first label this port writes for it is `0001-0040-0040`.

    **`n>=0` does not add a field, it moves one** (`:515-516`): the slice number goes into the
    *x* position and `n` into *y*, so `add(imp, roi, n)`'s labels read `n-xc` where
    `addRoi`'s read `yc-xc`. That is why `setOverlay` can hand this method `i+1` and get a
    list numbered from one.

    `Character.isDigit` is not involved; the padding is `"000000"+value` sliced from the
    right, which is ij1's own idiom and is reproduced rather than replaced by a format string
    because the **width** is computed first and a format string would hide the computation.
    """
    bounds = roi.bounds_rect()                                    # :512
    xc = bounds[0] + bounds[2] // 2                               # :513
    yc = bounds[1] + bounds[3] // 2                               # :514
    if n >= 0:                                                    # :515
        xc, yc = yc, n                                            # :516
    if xc < 0:                                                    # :517
        xc = 0
    if yc < 0:                                                    # :518
        yc = 0
    digits = 4                                                    # :519
    xs = str(xc)                                                  # :520
    if len(xs) > digits:                                          # :521
        digits = len(xs)
    ys = str(yc)                                                  # :522
    if len(ys) > digits:                                          # :523
        digits = len(ys)
    if digits == 4 and imp is not None and (imp.stack_size() >= 10000
                                            or imp.height >= 10000):   # :524-525
        digits = 5
    xs = "000000" + str(xc)                                       # :526
    ys = "000000" + str(yc)                                       # :527
    label = ys[len(ys) - digits:] + "-" + xs[len(xs) - digits:]   # :528
    if imp is not None and imp.stack_size() > 1:                  # :529
        slice_index = imp.current_slice                           # :530
        zs = "000000" + str(slice_index)                          # :531
        label = zs[len(zs) - digits:] + "-" + label               # :532
    return label                                                  # :534


def get_slice_number(label):
    """getSliceNumber(String), RoiManager.java:775-787 — the slice a *label* carries.

        if (label.length()>=14 && label.charAt(4)=='-' && label.charAt(9)=='-')
            slice = (int)Tools.parseDouble(label.substring(0,4),-1);
        ...

    Three widths, `-1` for a label that carries none. The three are the three `getLabel` can
    make with a stack prefix; a label made without one falls through every test and answers
    `-1`, which is what `restore` then reads as *this ROI belongs to no particular slice*.
    """
    slice_index = -1                                              # :776
    if len(label) >= 14 and label[4] == "-" and label[9] == "-":  # :777
        slice_index = int(_parse_double(label[0:4], -1))          # :778
    elif len(label) >= 17 and label[5] == "-" and label[11] == "-":    # :779
        slice_index = int(_parse_double(label[0:5], -1))          # :780
    elif len(label) >= 20 and label[6] == "-" and label[13] == "-":    # :781
        slice_index = int(_parse_double(label[0:6], -1))          # :782
    return slice_index                                            # :784


def get_slice_number_for(roi, label):
    """getSliceNumber(Roi, String), RoiManager.java:788-798 — **the ROI's position wins.**

        int slice = roi!=null?roi.getPosition():-1;
        if (slice==0) slice=-1;
        if (slice==-1) slice = getSliceNumber(label);

    A second name because Python has no overloads and because the two really are different
    questions: this one asks the ROI first and only falls back to the string. `roi.position`
    is ij1's flat stack index (`Roi.java:116`), zero meaning *every plane*, which is the zero
    the second statement turns back into the sentinel.
    """
    slice_index = roi.position if roi is not None else -1         # :789
    if slice_index == 0:                                          # :791
        slice_index = -1
    if slice_index == -1:                                         # :793
        slice_index = get_slice_number(label)                     # :794
    return slice_index                                            # :796


def _is_hyper_stack(imp):
    """`ImagePlus.isHyperStack()`, ImagePlus.java:1296-1298 — `getNDimensions()>3`.

    Here rather than on `ImagePlus` because `restore` is its only caller in this tree and
    because `ij1/image_plus.py` has no such method to extend; `get_n_dimensions` is
    `ImagePlus.java:1301-1308`, three `>1` tests over the (c, z, t) triple ADR 0007 keeps in
    the array's own shape.

    **Not `isDisplayedHyperStack()`** (`:1311-1313`), which is the window's question and which
    `restore` does not ask: ij1 reads `isHyperStack()` at `:708` and the two differ exactly
    when a hyperstack is open in a plain `ImageWindow`.
    """
    dimensions = 2                                                # ImagePlus.java:1302
    if imp.n_channels > 1:                                        # :1304
        dimensions += 1
    if imp.n_slices > 1:                                          # :1305
        dimensions += 1
    if imp.n_frames > 1:                                          # :1306
        dimensions += 1
    return dimensions > 3                                         # :1297


#: The label each refusing widget stops on, `label -> sentence`. Every sentence names the ij1
#: **method** that is missing and not this class, which is `event_listener`'s precedent and
#: `claim_audit`'s rule: a refusal naming a class this port builds is a claim the code has
#: retired.
#:
#: **Five entries for twenty-nine refusing widgets**, and the gap is not an omission: the
#: twenty-four `POPUP_ITEMS` are not in this table at all, because `_popup_refusal` can say
#: more about them than a per-label sentence could — it splits them into the six that are a
#: **method of this class** (`POPUP_METHODS`) and the eighteen that are not. Twenty-nine is
#: `len(BUTTON_LABELS) - 4 + len(POPUP_ITEMS)`: `Add [t]`, `Delete`, `Deselect` and `More »`
#: are the four buttons that work. The dict is keyed by the **widget's label** rather than by
#: the verb, because that is what `action_performed` is handed and because a reader counting
#: what this window cannot do should be able to count this table against `BUTTON_LABELS` and
#: `POPUP_ITEMS`. `tests/test_roi_manager.py` derives both figures rather than restating them.
#: The label each refusing widget stops on, `label -> sentence`. Empty as of Batch 28
#: (`B28-3`), when `"Properties..."` (`RoiManager.setProperties:1509-1643`) landed; kept as
#: `{}` for the button-inventory tests.
BUTTON_REFUSALS = {}

#: The remaining popup verbs that are a **method of this class** and unbuilt.
#: Empty as of B30-4 when `AND`, `OR (Combine)`, and `XOR` landed.
POPUP_METHODS = {}

#: `runCommand(String)`'s verbs that this port executes, `:2223-2325`. All 30 verbs
#: in ij1's single-arg ladder now execute; unknown verbs still answer `False` (`:2322`).
RUN_COMMAND_VERBS = (
    "add", "add & draw", "update", "update2", "delete", "measure", "draw",
    "fill", "label", "and", "or", "combine", "xor", "split", "sort",
    "multi measure", "multi plot", "deselect", "reset", "show all",
    "show none", "show all with labels", "show all without labels", "debug",
    "enable interrupts", "remove channel info", "remove slice info",
    "remove frame info", "list", "interpolate rois",
)

# The one sentence `Analyze ▸ Tools ▸ ROI Manager...` used to refuse with is deleted rather
# than kept, and `NOT_TRANSCRIBED_SENTENCE` with it. It read *"a non-image top-level window
# for ij.plugin.frame.PlugInFrame, which this class's constructor is"*, which was right about
# where the row stopped and wrong about nothing; what it could not say is that the class under
# it is a list and nine methods rather than 2,987 lines, which is #301's finding one more time
# and the reason the ticket that paid it scoped the work by *row* and not by file. There is no
# `MENU_GAPS` here now: `executer._register_module` reads its absence as a module with no gaps.

#: The seven `Roi` types a `ij.gui.PolygonRoi` carries in ij1, which `_add_roi:380` tests with
#: `instanceof`. ADR 0007 §6 declines the subclass tree, so the test is made on the type field
#: and on `xs`, which is `overlay_commands._delete_after_add`'s disjunct and both
#: `_REFUSED_SUBTYPE` tables already read the same way.
POLYGON_FAMILY = (roi_module.POLYGON, roi_module.FREEROI, roi_module.TRACED_ROI,
                  roi_module.POLYLINE, roi_module.FREELINE, roi_module.ANGLE,
                  roi_module.POINT)


def get_unique_name(names, index):
    """`getUniqueName(String[], int)`, `RoiManager.java:1006-1023`."""
    name = names[index]
    n = 1
    index2 = _get_index_in_names(names, index, name)
    while index2 != -1:
        index2 = _get_index_in_names(names, index, name)
        if index2 != -1:
            last_dash = name.rfind("-")
            if last_dash != -1 and len(name) - last_dash < 5:
                name = name[:last_dash]
            name = f"{name}-{n}"
            n += 1
        index2 = _get_index_in_names(names, index, name)
    names[index] = name
    return name


def _get_index_in_names(names, index, name):
    """`getIndex(String[], int, String)`, `RoiManager.java:1025-1032`."""
    for i, existing in enumerate(names):
        if i != index and existing == name:
            return i
    return -1


def _parse_double(s, default_value=float("nan")):
    """`Tools.parseDouble(String, double)`, Tools.java:186-205 — the two-argument form.

    `convolver._parse_double` and `distribution._parse_double` are the same function under
    the same name in two other modules, and this is a third copy rather than an import for
    their reason: `ij.util.Tools` is not a module here, and a caller importing a private
    helper out of `ij1/convolver.py` to parse a ROI label would be reading the wrong file's
    rule. The whole body is three statements and the only thing to keep in step is the
    default, which both call sites here pass explicitly.
    """
    if s is None:                                                 # :187-188
        return default_value
    try:
        return float(s)                                           # :190
    except ValueError:                                            # :191
        return default_value                                      # :192


def _min_max_values(arr):
    """`Tools.getMinMax(double[])`, `Tools.java:59-79`."""
    import math

    lo = float("nan")                                             # :60
    hi = float("nan")                                             # :61
    it = iter(arr)
    for v in it:                                                  # :63-65
        vf = float(v)
        if not math.isnan(vf):                                    # :64
            lo = hi = vf                                          # :67-68
            break
    for v in it:                                                  # :70
        vf = float(v)
        if vf < lo:                                               # :72
            lo = vf                                               # :73
        elif vf > hi:                                             # :74
            hi = vf                                               # :75
    return lo, hi                                                 # :77-78


class RoiManager:
    """RoiManager, RoiManager.java:30-2987 — the data half and the dispatcher.

    `extends PlugInFrame implements ActionListener, ItemListener, MouseListener,
    MouseWheelListener, ListSelectionListener, Iterable<Roi>` (`:30`): a window that is also
    six input paths and a collection. The window and the six paths are `ui/roi_manager.py`;
    what is here is everything they decide, plus `Iterable`, which is `__iter__` below.
    """

    def __init__(self, show=False):
        """The fields `:42-80` declares that a click can reach, and nothing else.

        Not ij1's constructor — that is `run` below, for `memory_monitor.MemoryMonitor.run`'s
        reason. ij1 initialises these at their declarations and PyFiji has no class-body
        initialiser that runs per instance, so they are here; the citation on each is the
        declaration's line. `show=False` keeps `RoiManager()` as the hidden constructor; passing
        `show=True` delegates to `run("")`.
        """
        #: `:47`, `private ArrayList rois` — the ROIs themselves, **clones** of whatever was
        #: added. Parallel to `list_model` by index and kept so by every mutation.
        self.rois = []                                            # :47
        #: `:46`, `private DefaultListModel listModel` — the **labels**, one per ROI. Two
        #: lists rather than one object with a name on it because that is ij1's storage, and
        #: because `rename` writes one without touching the other (`:682-688`).
        #:
        #: **Null until the window exists** in ij1 (`:100` makes the `JList` and
        #: `showWindow:122` makes the model), which `addRoi:368-369` tests for and logs
        #: *"<<Error: Uninitialized RoiManager>>"* about. There is no such interval here — a
        #: model exists from `__init__` — so that test is the one statement of `addRoi` this
        #: file does not make, and it is named there.
        self.list_model = []                                      # :46
        #: `list.getSelectedIndices()` (`:45`'s `JList`), as a sorted tuple of ints. Widget
        #: state the model has to carry; see the module docstring.
        self.selected = ()
        #: `:53`, `new Checkbox("Show All", false)` — the state, not the widget.
        self.show_all_state = False                               # :53
        #: `:54`, `new Checkbox("Labels", false)`.
        self.labels_state = False                                 # :54
        #: `:55`, `private Overlay overlayTemplate` — set by `set_overlay` via
        #: `overlay.create()` and read by `new_overlay` (`:2782-2787`) and
        #: `move_rois_to_overlay` (`:2698-2699`).
        self.overlay_template = None                              # :55
        #: `:60`, `private int prevID` — the image the last `addRoi` was made against, read
        #: by the duplicate test at `:402`.
        self.prev_id = 0                                          # :60
        #: `:61`, `private boolean noUpdateMode` — set by `restoreWithoutUpdate:767` and
        #: cleared inside `restore:759`. Nothing here sets it, because that method is reached
        #: only from `multiMeasure` and `multiPlot`; the field exists because `restore` reads
        #: it twice and a transcription that dropped it would have to drop the reads.
        self.no_update_mode = False                               # :61
        #: `:62`, `private int defaultLineWidth = 1`.
        self.default_line_width = 1                               # :62
        #: `:63`, `private Color defaultColor`.
        self.default_color = None                                 # :63
        #: `:65`, `private boolean appendResults` — read by `multiMeasure` alone.
        self.append_results = False                               # :65
        #: `:67`, `private int imageID` — which image the *Show All* overlay belongs to, so
        #: that `windowActivated:2884-2892` can drop it when a different image comes forward.
        self.image_id = 0                                         # :67
        #: `:70`, `private boolean allowDuplicates` — set by `addRoi(Roi)` (`:359`) and
        #: cleared by the four-argument one (`:409`), so it is true for exactly one call.
        self.allow_duplicates = False                             # :70
        #: `:49`, `private boolean macro` — true for the duration of a `runCommand`, read by
        #: `delete:561` to skip the confirmation dialog.
        self.macro = False                                        # :49
        #: `:48`, `private boolean canceled` — written by `delete`'s dialog arm and read by
        #: `runCommand("delete")`'s caller in ij1's macro functions.
        self.canceled = False                                     # :48
        #: `:50`, `private boolean ignoreInterrupts` — cleared by
        #: `runCommand("enable interrupts")` (`:2306`) and set by three macOS arms ADR 0001
        #: does not take. So the only live writer here is the one that clears it, which is
        #: the state it starts in; the field exists because that verb is otherwise an arm
        #: with nothing in it.
        self.ignore_interrupts = False                            # :50
        #: The `PlugInFrame` half, which is one object in ij1 and two here. `None` for a
        #: manager that has not been shown — ij1's second constructor (`:106-112`) is exactly
        #: that state and `text_panel.TextPanel.parent` is the same field for the same reason.
        self.window = None
        self.restore_centered = restore_centered                  # :59
        self.translate_x = 10.0                                   # :71
        self.translate_y = 10.0                                   # :72
        self.multi_crop_show = True                               # :74
        self.multi_crop_save = False                              # :75
        self.multi_crop_format_index = 0                          # :76
        #: `:68`, `private boolean allowRecording`, set around `actionPerformed` (:215/:292)
        #: so button presses record macro lines where `runCommand` does not.
        self.allow_recording = False                              # :68
        if show:
            self.run("")

    # -- the constructor, :87-103 ------------------------------------------
    def run(self, arg):
        """The constructor, RoiManager.java:87-103, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s
        reason: the door `executer` opens, and a refusal inside an object's initialisation is
        one a caller cannot catch as a row's answer. It keeps that shape now that the row
        runs, because the reason is about where a *caller* stands and not about what the body
        does.

        **This is the one-argument constructor and not `RoiManager(boolean)`.**
        `:106-112` builds a manager that is never displayed, for the batch-mode interpreter,
        and `Executer` cannot reach it — `IJ.runPlugIn` instantiates through the no-argument
        one. `RoiManager()` with no `run` is that second constructor here, which is a shape
        the split in the module docstring gives for free.
        """
        global instance

        # `:88` — `super("ROI Manager")` is `ui/plug_in_frame.PlugInFrame.__init__`, made by
        # the listener below rather than here.
        if instance is not None:                                  # :89
            if (instance.window is None and show_listener is not None
                    and not macro.is_batch_mode()):
                instance.window = show_listener(instance)
            window_manager.to_front(instance)                     # :90
            return                                                # :91
        self._set_instance_and_show()

    def _set_instance_and_show(self):
        """`:99-102` — `instance = this`, `list = new JList()`, `errorMessage = null`,
        `showWindow()`.

        When `show_listener` is unset or batch mode is active, registers `instance` headlessly
        with `window = None` instead of opening a UI frame.
        """
        global error_message, instance

        instance = self                                           # :99
        error_message = None                                      # :101
        if show_listener is not None and not macro.is_batch_mode():
            # `:102` — `showWindow()`, 50 lines of which `WindowManager.addWindow` at `:119`
            # and `show()` at `:162` are the two a committed cell can see.
            self.window = show_listener(self)                     # :102

    # -- the registered-window protocol, forwarded ------------------------
    def get_title(self):
        """`java.awt.Frame.getTitle()`, which ij1 answers because this object *is* the frame.

        Forwarded rather than duplicated, and it answers even before `run`: a manager built by
        the second constructor has no window and ij1's would still answer `"ROI Manager"`,
        because `super(title)` ran either way.
        """
        return WINDOW_TITLE if self.window is None else self.window.get_title()

    def to_front(self):
        """`WindowManager.toFront(instance)`'s target, RoiManager.java:90.

        The one thing ij1 does to the `instance` static *as a window*; see the module
        docstring on why the static holds the model. A manager with no window answers
        nothing, which is ij1's behaviour for the hidden batch-mode manager it cannot be
        handed here anyway.
        """
        if self.window is not None:
            self.window.to_front()

    def _display(self):
        """Ask the window, if there is one, to re-read this model.

        Every ij1 statement this stands for is a `DefaultListModel` call — `addElement`,
        `remove`, `removeAllElements` — which *is* the widget update there. The seam is
        `text_panel.TextPanel`'s trailing `# the widget's` comments made into a call, because
        this model is mutated by paths with no widget at all (`setOverlay` on a manager built
        by the second constructor) and a `None` window has to be the quiet case.
        """
        if self.window is not None:
            self.window.update_display()

    # -- the collection, :2106-2217 and :2731-2771 -------------------------
    def get_count(self):
        """getCount(), RoiManager.java:2131-2133 — `listModel!=null?listModel.getSize():0`.

        The null test is ij1's interval between `:100` and `showWindow:122`; there is none
        here, so the length is the whole answer. See `list_model`.
        """
        return len(self.list_model)                               # :2132

    def get_roi(self, index):
        """getRoi(int), RoiManager.java:2157-2162 — **a reference and not a copy.**

        ij1's own javadoc says *"a reference to the ROI"*, and `restore:703` relies on it: the
        `showAllCheckbox` arm hands this very object to `imp.setRoi`, so moving the selection
        on the image moves the manager's entry with it.
        """
        if index < 0 or index >= self.get_count():                # :2158
            return None
        return self.rois[index]                                   # :2160

    def get_rois_as_array(self):
        """getRoisAsArray(), RoiManager.java:2164-2167 — a **shallow** copy of the list.

        `synchronized` in ij1, which is about the EDT deleting entries under a measuring
        thread; the list here is only ever touched from the thread that is running the row.
        The elements are the same `Roi` objects, which is what `moveRoisToOverlay:2693` then
        clones one at a time.
        """
        return list(self.rois)                                    # :2165-2166

    def get_selected_rois_as_array(self):
        """getSelectedRoisAsArray(), RoiManager.java:2171-2182 — ij1's *"or all the ROIs if
        none are selected"*, which is `getIndexes` doing the work.
        """
        return [self.rois[i] for i in self.get_indexes()]         # :2173-2180

    def get_name(self, index):
        """getName(int), RoiManager.java:2184-2190 — the label, or `None` out of range.

        Not `get_name(index)` the module function above, which is the **static** macro door
        and answers the string `"null"` where this answers nothing.
        """
        if 0 <= index < self.get_count():                         # :2185
            return self.list_model[index]                         # :2186
        return None                                               # :2188

    def get_index(self, name):
        """getIndex(String), RoiManager.java:2195-2202 — **and it searches the ROIs, not the
        labels.**

            Roi[] rois = getRoisAsArray();
            for (int i=0; i<rois.length; i++)
                if (name.equals(rois[i].getName())) return i;

        The two can differ: `rename(int,String)` (`:682-688`) writes `listModel` and the ROI's
        own name, but `add(ImagePlus,Roi,int)` writes a *prefixed* label into the model and
        the unprefixed one onto the ROI (`:474-479`). So after a `setOverlay` the manager's
        list reads `1-spot` and this method answers to `spot`.
        """
        for i, roi in enumerate(self.get_rois_as_array()):        # :2196-2199
            if name == roi.name:
                return i                                          # :2198
        return -1                                                 # :2201

    def get_roi_index(self, roi):
        """getRoiIndex(Roi), RoiManager.java:2143-2150 — **identity, not equality.**

        `roi==roi2` in Java on two `Roi` references is reference identity, so this answers for
        the object the manager is holding and not for one that merely looks like it. `is`
        here for that reason; `Roi` is a dataclass and `==` would be the field comparison ij1
        is not making.
        """
        for i in range(self.get_count()):                         # :2145
            if roi is self.rois[i]:                               # :2147
                return i                                          # :2148
        return -1                                                 # :2150

    def get_rois(self):
        """getROIs(), RoiManager.java:2106-2114 — ij1's own *"Obsolete"*, a label-keyed map.

        Built because it is two statements over things that already exist and because it is
        the one accessor that shows the two stores are parallel by index: a manager holding
        two ROIs with the same label answers with one entry, which is ij1's and is why the
        method is deprecated.
        """
        rois = self.get_rois_as_array()                           # :2107
        return {self.list_model[i]: rois[i] for i in range(len(rois))}   # :2109-2111

    def selected(self):
        """selected(), RoiManager.java:2136-2138 — `getSelectedIndexes().length`."""
        return len(self.get_selected_indexes())                   # :2137

    def get_selected_index(self):
        """getSelectedIndex(), RoiManager.java:2152-2155 — `list.getSelectedIndex()`.

        Swing's `getSelectedIndex` answers the **smallest** selected index, or -1; the model
        keeps `selected` sorted so that this is the first element.
        """
        return self.selected[0] if self.selected else -1          # :2154

    def get_selected_indexes(self):
        """getSelectedIndexes(), RoiManager.java:2746-2748 — `list.getSelectedIndices()`."""
        return list(self.selected)                                # :2747

    def set_selected_indexes(self, indexes):
        """setSelectedIndexes(int[]), RoiManager.java:2735-2743 — **and it clamps in place.**

            for (int i=0; i<indexes.length; i++) {
                if (indexes[i]<0) indexes[i]=0;
                if (indexes[i]>=count) indexes[i]=count-1;
            }

        ij1 edits the caller's array, which is visible to whoever passed it; a tuple is stored
        here and the clamp is made on the way in, because nothing in this tree passes an array
        it then re-reads and a mutating argument is a divergence worth not inventing.

        `count==0` returns before the loop (`:2737`), so a manager with nothing in it cannot
        be given a selection.
        """
        count = self.get_count()                                  # :2736
        if count == 0:                                            # :2737
            return
        clamped = sorted({min(max(i, 0), count - 1) for i in indexes})   # :2738-2741
        self.selected = tuple(clamped)                            # :2742
        self._display()

    def get_indexes(self):
        """getIndexes(), RoiManager.java:2762-2766 — the selection, or **everything**.

        The fallback is what makes `Measure` with nothing selected measure the whole list, and
        what `getSelectedRoisAsArray` above is named for.
        """
        indexes = self.get_selected_indexes()                     # :2763
        if len(indexes) == 0:                                     # :2764
            indexes = self.get_all_indexes()                      # :2765
        return indexes

    def get_all_indexes(self):
        """getAllIndexes(), RoiManager.java:2033-2040 — `0..count-1`."""
        return list(range(self.get_count()))                      # :2034-2038

    def is_selected(self, index):
        """isSelected(int), RoiManager.java:2770-2772."""
        return 0 <= index < len(self.list_model) and index in self.selected   # :2771

    def __iter__(self):
        """`Iterable<Roi>`, RoiManager.java:2932-2961 — **and ij1's iterator is wrong.**

        Its `hasNext` and `next` both read `rm = RoiManager.getInstance()` captured at
        construction (`:2935`), not `this`, so iterating a manager that is not the open
        instance walks the open one's list — and iterating when none is open throws. The
        anonymous class is five lines and the bug is in the field.

        Transcribed as `self`, which is the divergence this file makes least apologetically:
        nothing in PyFiji reaches ij1's iterator, a `for roi in manager` that walked a
        *different* manager would be a trap nobody could read, and `remove()`'s
        `UnsupportedOperationException` (`:2956-2958`) is a generator's by construction.
        """
        for i in range(self.get_count()):                         # :2941-2952
            yield self.get_roi(i)

    # -- adding, :348-492 --------------------------------------------------
    def add(self, shift_key_down, alt_key_down):
        """add(boolean, boolean), RoiManager.java:348-356 — the `t` key and the Add button.

            if (shiftKeyDown) addAndDraw(altKeyDown);
            else if (altKeyDown) addRoi(true);
            else addRoi(false);

        The shift arm delegates to `add_and_draw` (`:537-549`); the alt arm reaches
        `promptForName`, which is `BUTTON_REFUSALS["Rename..."]`'s dialog by another door.
        """
        if shift_key_down:                                        # :349
            return self.add_and_draw(alt_key_down)                # :350
        if alt_key_down:                                          # :351
            return self.add_roi_prompting(True)                   # :352
        return self.add_roi_prompting(False)                      # :354

    def add_roi(self, roi):
        """addRoi(Roi), RoiManager.java:358-361 — ij1's public *"Adds the specified ROI"*.

            allowDuplicates = true;
            addRoi(roi, false, null, -1);

        The flag is the whole of the difference from the Add button: a caller handing a ROI in
        has already decided, so the duplicate test at `:400-407` is skipped for this one call.
        """
        self.allow_duplicates = True                              # :359
        return self._add_roi(roi, False, None, -1)                # :360

    def add_roi_prompting(self, prompt_for_name):
        """addRoi(boolean), RoiManager.java:363-365 — `addRoi(null, promptForName, null, -1)`.

        The `null` first argument is what sends `_add_roi` to the **front image's** selection
        rather than to one it was handed, which is the one line of difference between the two
        doors and is why this is not folded into `add_roi` above.
        """
        return self._add_roi(None, prompt_for_name, None, -1)     # :364

    def _add_roi(self, roi, prompt_for_name, color, line_width):
        """addRoi(Roi, boolean, Color, int), RoiManager.java:367-428 — the one that adds.

        **The first statement is the one this file does not make** (`:368-369`):
        `if (listModel==null) IJ.log("<<Error: Uninitialized RoiManager>>")`, which is ij1's
        interval between `:100` and `showWindow:122` and does not exist here — see
        `list_model`. ij1 logs and then dereferences the null anyway, so the statement is a
        diagnostic for a crash one line later.

        **Where the image comes from depends on the first argument** (`:370`):
        `roi==null?getImage():WindowManager.getCurrentImage()`. The two differ by
        `getImage`'s error dialog (`:2041-2049`), so the Add button reports *"There are no
        images open"* and a programmatic `addRoi(roi)` quietly adds to no image at all —
        which is legal, because `imp` is only read for the label and the position after this.

        `(roi instanceof PolygonRoi) && getNCoordinates()==0` (`:383-384`) is ADR 0007 §6's
        declined subclass: a polygon here is a `Roi` whose `xs`/`ys` are empty, so the test is
        made on the fields rather than on the type and the arm is reachable.
        """
        imp = self.get_image() if roi is None else WindowManager.current_image   # :370
        if roi is None:                                           # :371
            if imp is None:                                       # :372
                return False
            roi = imp.roi                                         # :374
            if roi is None:                                       # :375
                self.error("The active image does not have a selection.")   # :376
                return False                                      # :377
        if roi.type in POLYGON_FAMILY and len(roi.xs) == 0:       # :380-381
            return False
        if color is None and roi.stroke_color is not None:        # :382
            color = roi.stroke_color                              # :383
        elif color is None and self.default_color is not None:    # :384
            color = self.default_color                            # :385
        if line_width < 0:                                        # :386
            stroke = int(roi.stroke_width)                        # :387
            line_width = stroke if stroke > 1 else self.default_line_width   # :388
        if line_width > 100:                                      # :389
            line_width = 1
        n = self.get_count()                                      # :390
        if (n > 0 and not IJ.is_macro() and imp is not None
                and not self.allow_duplicates):                   # :392
            roi2 = self.rois[n - 1]                               # :394
            if roi2 is not None:                                  # :395
                label = self.list_model[n - 1]                    # :396
                slice2 = get_slice_number_for(roi2, label)        # :397
                # `:398`'s fourth conjunct is `!Interpreter.isBatchMode()`, which is the
                # macro interpreter this port has not got and which is therefore true.
                # `roi.equals(roi2)` and **not** `roi == roi2`: ij1's `Roi.equals`
                # (`Roi.java:2403-2412`) compares type, bounds and length where this
                # dataclass's `==` compares every field, and the stored ROI is a clone
                # carrying a name and a position the live selection has not got. See
                # `roi.Roi.equals`, which exists for this statement.
                if (roi.equals(roi2)
                        and (slice2 == -1 or slice2 == imp.current_slice)
                        and imp.id == self.prev_id):              # :398
                    return False                                  # :399
        self.allow_duplicates = False                             # :402
        self.prev_id = imp.id if imp is not None else 0           # :403
        name = roi.name                                           # :404
        if is_standard_name(name):                                # :405
            name = None                                           # :406
        label = name if name is not None else get_label(imp, roi, -1)    # :408
        if prompt_for_name:                                       # :409
            label = self.prompt_for_name(label)                   # :410
        if label is None:                                         # :411
            return False
        self.list_model.append(label)                             # :412
        roi.name = label                                          # :413
        roi_copy = roi.clone()                                    # :414
        # `:415-416` — `hasPosition` is three questions and PyFiji can answer two of them:
        # `getPosition()>0` and `hasHyperStackPosition()`. The third,
        # `PointRoi.POINTWISE_POSITION`, is ADR 0007 §6's declined subclass, and a plain
        # `Roi` never carries that sentinel.
        has_position = roi_copy.position > 0 or roi_copy.hyperstack_position
        if not has_position and imp is not None and imp.stack_size() > 1:    # :417
            roi_copy.set_position_from_image(imp)                 # :418
        if line_width > 1:                                        # :419
            roi_copy.set_stroke_width(line_width)                 # :420
        if color is not None:                                     # :421
            roi_copy.stroke_color = color                         # :422
        self.rois.append(roi_copy)                                # :423
        self.update_show_all()                                    # :424
        self._display()
        if self._record():                                        # :425
            self._record_add(self.default_color, self.default_line_width)  # :426
        return True                                               # :427

    def _record_add(self, color, line_width):
        """`recordAdd(Color, int)`, `RoiManager.java:430-439`."""
        from pyfiji.ij1 import recorder

        if recorder.script_mode():                                # :431
            recorder.record_call("rm.addRoi(roi);")               # :432
        elif color is not None and line_width == 1:               # :433
            recorder.record_string(
                f'roiManager("Add", "{self._get_hex(color)}");\n'
            )                                                     # :434
        elif line_width > 1:                                      # :435
            recorder.record_string(
                f'roiManager("Add", "{self._get_hex(color)}", {line_width});\n'
            )                                                     # :436
        else:
            recorder.record("roiManager", "Add")                  # :438

    @staticmethod
    def _get_hex(color):
        """`getHex(Color)`, `RoiManager.java:441-446`."""
        from pyfiji.ij1 import image_canvas

        if color is None:                                         # :442
            color = image_canvas.get_show_all_color()
        r, g, b = int(color[0]) & 0xFF, int(color[1]) & 0xFF, int(color[2]) & 0xFF
        return f"{r:02x}{g:02x}{b:02x}"                           # :443-445

    def add_at(self, imp, roi, n):
        """add(ImagePlus, Roi, int), RoiManager.java:463-485 — the one `setOverlay` uses.

        **It stores the ROI itself under a label that is not the ROI's name**, which is the
        shape `get_index` above is written around: `:474-475` prefixes `n-` onto a ROI that
        already had a name, and `:477-480` then puts the *unprefixed* name back on the object.
        So a manager filled from an overlay of named ROIs lists `1-spot` and holds `spot`.

        `add(Roi,int)` (`:453-455`) is this method with `imp` null, which is how
        `setOverlay:2908` calls it; there is one method here and the two-argument door is a
        `None`.

        `IJ.debugMode` at `:464` is a named absence five other modules share.
        """
        if roi is None:                                           # :465
            return                                                # :466
        label = roi.name                                          # :467
        label2 = label                                            # :468
        if label is None:                                         # :469
            label = get_label(imp, roi, n)                        # :470
        elif n >= 0:                                              # :472-473
            label = f"{n}-{label}"                                # :474
        if label is None:                                         # :476
            return                                                # :477
        self.list_model.append(label)                             # :478
        roi.name = label2 if label2 is not None else label        # :479-482
        self.rois.append(roi.clone())                             # :483
        self._display()

    def set_roi(self, roi, index):
        """setRoi(Roi, int), RoiManager.java:486-492 — replace, and redraw the overlay.

        `IllegalArgumentException` out of range is ij1's, and it is one of very few places in
        this class that throws rather than showing a dialog: the method is for callers rather
        than for buttons.
        """
        if index < 0 or index >= len(self.rois):                  # :487
            raise ValueError(f"setRoi: Index out of range: {index}")   # :488
        self.rois[index] = roi.clone()                            # :489
        self.update_show_all()                                    # :490
        self._display()

    def add_and_draw(self, alt_key_down=False):
        """`addAndDraw(boolean)`, `RoiManager.java:537-549`."""
        from pyfiji.ij1 import executer, undo

        if alt_key_down:                                          # :538
            if not self.add_roi_prompting(True):                  # :539
                return
        elif not self.add_roi_prompting(False):                   # :540
            return                                                # :541
        imp = WindowManager.current_image                         # :542
        if imp is not None:                                       # :543
            undo.Undo.setup(undo.COMPOUND_FILTER, imp)            # :544
            executer.run_with_options("Draw", "slice", imp)       # :545
            undo.Undo.setup(undo.COMPOUND_FILTER_DONE, imp)       # :546
        if self._record():                                        # :548
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "Add & Draw")           # :548

    def update(self, clone):
        """`update(boolean)`, `RoiManager.java:622-651`."""
        imp = self.get_image()                                    # :623
        if imp is None:                                           # :624
            return False                                          # :625
        ic = imp.get_canvas()                                     # :626
        showing_all = (ic is not None
                       and ic.show_all_list is not None)          # :627
        roi = imp.roi                                             # :628
        if roi is None:                                           # :629
            self.error("The active image does not have a selection.")   # :630
            return False                                          # :631
        index = self.get_selected_index()                         # :633
        if index < 0 and not showing_all:                         # :634
            return self.error("Exactly one item in the list must be selected.")  # :635
        if index >= 0:                                            # :636
            if clone:                                             # :637
                name = self.list_model[index]                     # :638
                roi2 = roi.clone()                                # :639
                # `:640` — `PointRoi.POINTWISE_POSITION` is ADR 0007 §6's declined subclass
                roi2.set_position_from_image(imp)                 # :641
                roi.name = name                                   # :642
                roi2.name = name                                  # :643
                self.rois[index] = roi2                           # :644
            else:
                self.rois[index] = roi                            # :646
        if self._record():                                        # :648
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "Update")               # :648
        self.update_show_all()                                    # :649
        self._display()
        return True                                               # :650

    def rename(self, name2):
        """`rename(String)`, `RoiManager.java:653-680`."""
        from pyfiji.ij1 import prefs

        index = self.get_selected_index()                         # :654
        if index < 0:                                             # :655
            return self.error("Exactly one item in the list must be selected.")
        name = self.list_model[index]                             # :657
        if name2 is None:                                         # :658
            name2 = self.prompt_for_name(name)                    # :659
        if name2 is None:                                         # :660
            return False                                          # :661
        if name2 == name:                                         # :662
            return False                                          # :663
        roi = self.rois[index]                                    # :664
        roi.name = name2                                          # :665
        position = get_slice_number(name2)                        # :666
        if position > 0 and not roi.hyperstack_position:          # :667
            roi.set_position(position)                            # :668
        self.rois[index] = roi                                    # :669
        self.list_model[index] = name2                            # :670
        self.selected = (index,)                                  # :671
        self._display()
        imp = WindowManager.current_image                         # :672
        if imp is not None and imp.roi is not None:               # :673
            imp.set_roi(roi)                                      # :674
        if prefs.use_names_as_labels and self.labels_state:       # :675
            if imp is not None:                                   # :676
                imp.draw()                                        # :676
        if self._record():                                        # :677
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "Rename", name2)        # :678
        return True                                               # :679

    def rename_at(self, index, new_name):
        """`rename(int, String)`, `RoiManager.java:682-688`."""
        if index < 0 or index >= self.get_count():                # :683
            raise ValueError(f"Index out of range: {index}")      # :684
        roi = self.rois[index]                                    # :685
        roi.name = new_name                                       # :686
        self.list_model[index] = new_name                         # :687
        self._display()

    def prompt_for_name(self, name):
        """`promptForName(String)`, `RoiManager.java:690-699`."""
        from pyfiji.ij1.generic_dialog import GenericDialog

        gd = GenericDialog("ROI Manager")                         # :691
        gd.add_string_field("Rename As:", name, 20)               # :692
        gd.show_dialog()                                          # :693
        if gd.was_canceled:                                       # :694
            return None                                           # :695
        return gd.get_next_string()                               # :697

    def open(self, path):
        """`open(String)`, `RoiManager.java:800-842`."""
        global error_message

        macro.set_options(None)                                   # :801
        name = None                                               # :802
        if path is None or path == "":                            # :803
            from pyfiji.ij1.open_dialog import OpenDialog

            od = OpenDialog("Open Selection(s)...", "")           # :804
            directory = od.get_directory()                        # :805
            name = od.get_file_name()                             # :806
            if name is None:                                      # :807
                return False                                      # :808
            path = directory + name                               # :809
        if IJ.recording() and not IJ.macro_running() and not self.macro:  # :811
            from pyfiji.ij1 import recorder

            if recorder.script_mode():                            # :812
                recorder.record_call(f'rm.open("{recorder.fix_path(path)}");')
            else:
                recorder.record("roiManager", "Open", path)       # :815
        if path.endswith(".zip"):                                 # :818
            from pyfiji.ij1 import recorder

            recorder.suspend_recording()                          # :819
            try:
                return self.open_zip(path)                        # :820
            finally:
                recorder.resume_recording()                       # :821
        from pyfiji.ij1 import opener, roi_decoder

        if name is None:                                          # :825
            name = opener.get_name(path)
        try:
            data = pathlib.Path(path).read_bytes()                # :826
        except OSError as exc:
            error_message = str(exc)
            return False
        roi = roi_decoder.decode(data, name)                      # :826
        if roi is not None:                                       # :827
            if roi.name is not None:                              # :828
                name = roi.name                                   # :829
            if name.endswith(".roi"):                             # :830
                name = name[:-4]                                  # :831
            self.list_model.append(name)                          # :832
            self.rois.append(roi)                                 # :833
            error_message = None                                  # :834
            ok = True                                             # :835
        else:
            error_message = f"Unable to open ROI at {path}"       # :837
            ok = False                                            # :838
        self.update_show_all()                                    # :840
        self._display()
        return ok                                                 # :841

    def open_zip(self, path):
        """`openZip(String)`, `RoiManager.java:845-890`."""
        global error_message
        from pyfiji.ij1 import roi_decoder

        n_rois = 0                                                # :848
        error_message = None                                      # :849
        try:
            with zipfile.ZipFile(path, "r") as zf:                # :851
                for info in zf.infolist():                        # :854-855
                    entry_name = info.filename                    # :856
                    if entry_name.endswith(".roi"):               # :857
                        data = zf.read(entry_name)                # :858-862
                        roi = roi_decoder.decode(data, entry_name)  # :863-864
                        if roi is not None:                       # :865
                            label = entry_name[:-4]               # :866
                            self.list_model.append(label)         # :867
                            self.rois.append(roi)                 # :868
                            n_rois += 1                           # :869
        except (OSError, zipfile.BadZipFile) as exc:              # :875
            error_message = str(exc)                              # :876
            self.error(error_message)                             # :877
        if n_rois == 0 and error_message is None:                 # :884
            error_message = f'This ZIP archive does not contain ".roi" files: {path}'
            self.error(error_message)                             # :886
        self.update_show_all()                                    # :888
        self._display()
        return error_message is None                              # :889

    def save(self, path):
        """`save(String)`, `RoiManager.java:898-907`."""
        if self.get_count() == 0:                                 # :899
            return self.error("The selection list is empty.")     # :900
        indexes = self.get_indexes()                              # :901
        if len(indexes) > 1:                                      # :902
            return self.save_multiple(indexes, path)              # :903
        return self.save_one(indexes, path)                       # :905

    def save_one(self, indexes, path):
        """`saveOne(int[], String)`, `RoiManager.java:909-943`."""
        global error_message

        if len(indexes) == 0:                                     # :910
            return self.error("The list is empty")                # :911
        roi = self.rois[indexes[0]]                               # :912
        if path is None:                                          # :913
            macro.set_options(None)                               # :914
            name = self.list_model[indexes[0]]                    # :915
            from pyfiji.ij1.save_dialog import SaveDialog

            sd = SaveDialog("Save Selection...", name, ".roi")    # :916
            name2 = sd.get_file_name()                            # :917
            if name2 is None:                                     # :918
                return False                                      # :919
            directory = sd.get_directory()                        # :920
            if not name2.endswith(".roi"):                        # :921
                name2 = name2 + ".roi"
            new_name = name2[:-4]                                 # :922
            self.rois[indexes[0]] = roi                           # :923
            roi.name = new_name                                   # :924
            self.list_model[indexes[0]] = new_name                # :925
            self._display()
            path = directory + name2                              # :926
        from pyfiji.ij1 import roi_encoder

        error_message = None                                      # :929
        try:
            roi_encoder.write(roi, path)                          # :931
        except OSError as exc:                                    # :932
            error_message = str(exc)                              # :933
            IJ.error("ROI Manager", error_message)                # :934
            return False
        if IJ.recording() and not IJ.is_macro() and not self.macro:  # :936
            from pyfiji.ij1 import recorder

            if recorder.script_mode():                            # :937
                recorder.record_call(f'rm.save("{recorder.fix_path(path)}");')
            else:
                recorder.record("roiManager", "Save", path)       # :940
        return True                                               # :942

    def save_multiple(self, indexes, path):
        """`saveMultiple(int[], String)`, `RoiManager.java:945-1004`."""
        global error_message
        from pyfiji.ij1 import roi_encoder

        macro.set_options(None)                                   # :946
        if path is None or path == "":                            # :947
            from pyfiji.ij1.save_dialog import SaveDialog

            sd = SaveDialog("Save ROIs...", "RoiSet", ".zip")     # :948
            name = sd.get_file_name()                             # :949
            if name is None:                                      # :950
                return False                                      # :951
            if not (name.endswith(".zip") or name.endswith(".ZIP")):  # :952
                name = name + ".zip"                              # :953
            directory = sd.get_directory()                        # :954
            path = directory + name                               # :955
        IJ.show_status(f"Saving {len(indexes)} ROIs  to {path}")  # :958
        names = list(self.list_model)                             # :960-962
        error_message = None                                      # :963
        used = set()
        try:
            with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:  # :965
                for i, idx in enumerate(indexes):                 # :968
                    IJ.show_progress_index(i, len(indexes))       # :969
                    roi = self.rois[idx]                          # :970
                    label = self.list_model[idx]                  # :971
                    if roi is None:                               # :973
                        continue
                    if not label.endswith(".roi"):                # :974
                        label += ".roi"
                    if label in used:                             # :977, duplicate ZipEntry
                        label = get_unique_name(names, idx)       # :978
                        if not label.endswith(".roi"):            # :979
                            label += ".roi"
                    used.add(label)
                    data = roi_encoder.save_as_byte_array(roi)    # :982
                    if data is not None:
                        zf.writestr(label, data)
        except OSError as exc:                                    # :986
            error_message = str(exc)                              # :987
            self.error(error_message)                             # :988
            return False                                          # :989
        IJ.show_progress(1.0)                                     # :995
        IJ.show_status(f"{len(indexes)} ROIs, {path}")            # :996
        if IJ.recording() and not IJ.is_macro() and not self.macro:  # :997
            from pyfiji.ij1 import recorder

            if recorder.script_mode():                            # :998
                recorder.record_call(f'rm.save("{recorder.fix_path(path)}");')
            else:
                recorder.record("roiManager", "Save", path)       # :1001
        return True                                               # :1003

    def _save_zip(self, name, save_selected):
        """`save(String, boolean)`, `RoiManager.java:2519-2539`."""
        global error_message

        error_message = None                                      # :2520
        if not name.endswith(".zip") and name != "":              # :2521
            error_message = "Name must end with '.zip'"           # :2522
            return self.error(error_message)                      # :2523
        if self.get_count() == 0:                                 # :2525
            return self.error("The list is empty")                # :2526
        indexes = self.get_indexes() if save_selected else self.get_all_indexes()  # :2528-2531
        ok = self.save_multiple(indexes, None if name == "" else name)  # :2533-2536
        self.macro = False                                        # :2537
        return ok                                                 # :2538

    def measure(self, imp):
        """`measure(ImagePlus)`, `RoiManager.java:1041-1078`."""
        from pyfiji.ij1 import (
            analyzer as analyzer_module,
            executer,
            measurements as measurements_module,
        )

        if imp is None:                                           # :1042
            return False                                          # :1043
        indexes = self.get_indexes()                              # :1044
        if len(indexes) == 0:                                     # :1045
            return False
        all_slice_one = True                                      # :1046
        if imp.stack_size() > 1:                                  # :1047
            for idx in indexes:                                   # :1048
                roi = self.rois[idx]                              # :1049
                label = self.list_model[idx]                      # :1050
                if get_slice_number_for(roi, label) > 1 or roi.hyperstack_position:  # :1051
                    all_slice_one = False                         # :1052
                    break                                         # :1053
        if not all_slice_one:                                     # :1056
            if not imp.lock():                                    # :1057
                return False
        saved_measurements = analyzer_module.get_measurements()   # :1058
        if imp.stack_size() > 1:                                  # :1059
            analyzer_module.set_measurements(
                saved_measurements | measurements_module.SLICE)   # :1060
        current_slice = imp.current_slice                         # :1061
        analyzer_module.set_measurements(
            saved_measurements & (~measurements_module.ADD_TO_OVERLAY))  # :1062
        try:
            for idx in indexes:                                   # :1063
                self.no_update_mode = True                        # :1064
                if self.restore(imp, idx, not all_slice_one):     # :1065
                    executer.run_with_options("Measure", "", imp)  # :1066
                else:
                    break                                         # :1068
        finally:
            analyzer_module.set_measurements(saved_measurements)  # :1070
            imp.set_slice(current_slice)                          # :1071
            if len(indexes) > 1:                                  # :1072
                imp.delete_roi()                                  # :1073
            if not all_slice_one:                                 # :1075
                imp.unlock()                                      # :1076
        if self._record():                                        # :1074
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "Measure")              # :1074
        return True                                               # :1077

    def list_rois(self):
        """`listRois()`, `RoiManager.java:1034-1039`."""
        from pyfiji.ij1 import overlay_commands

        rois = self.get_rois_as_array()                           # :1035
        overlay_commands.list_rois(rois)                          # :1036
        if self._record():                                        # :1037
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "List")                 # :1038

    def multi_measure(self, cmd_or_imp=""):
        """`multiMeasure(ImagePlus)` (`:1085-1090`) and `multiMeasure(String)` (`:1100-1207`),
        `RoiManager.java:1085-1207`.
        """
        global _measure_all, _one_per_slice, _mm_results, _mm_results2

        if not isinstance(cmd_or_imp, str):                       # :1085-1090
            imp = cmd_or_imp
            rois = self.get_selected_rois_as_array()              # :1086
            rt = multi_measure(imp, rois, False)                  # :1087
            imp.delete_roi()                                      # :1088
            return rt                                             # :1089

        from pyfiji.ij1 import (
            analyzer as analyzer_module,
            executer,
            measurements as measurements_module,
            results_table,
        )

        cmd = cmd_or_imp
        imp = self.get_image()                                    # :1101
        if imp is None:                                           # :1102
            return False
        indexes = self.get_indexes()                              # :1103
        if len(indexes) == 0:                                     # :1104
            self.error("Multi-measure: no selection")             # :1105
            return False                                          # :1106
        if not imp.lock():                                        # :1108
            return False                                          # :1109
        try:
            measurements = analyzer_module.get_measurements()     # :1110
            n_slices = imp.stack_size()                           # :1112
            if cmd is not None:                                   # :1113
                self.append_results = "append" in cmd             # :1114
            if IJ.is_macro():                                     # :1115
                if cmd.startswith("multi-measure"):               # :1116
                    _measure_all = (" measure" in cmd
                                    and n_slices > 1)             # :1117
                    _one_per_slice = " one" in cmd                # :1118
                    self.append_results = " append" in cmd        # :1119
                else:
                    if n_slices > 1:                              # :1121
                        _measure_all = True                       # :1122
                    _one_per_slice = True                         # :1123
            else:
                from pyfiji.ij1.generic_dialog import GenericDialog

                gd = GenericDialog("Multi Measure")               # :1126
                if n_slices > 1:                                  # :1127
                    gd.add_checkbox(
                        f"Measure all {n_slices} slices",
                        _measure_all)                             # :1128
                gd.add_checkbox(
                    "One row per slice", _one_per_slice)          # :1129
                gd.add_checkbox(
                    "Append results", self.append_results)        # :1130
                columns = (self.get_column_count(imp, measurements)
                           * len(indexes))                        # :1131
                opt_str = ("this option" if n_slices == 1
                           else "both options")                   # :1132
                gd.set_insets(10, 25, 0)                          # :1133
                gd.add_message(                                   # :1134
                    f"Enabling {opt_str} will result\n"
                    f"in a table with {columns} columns."
                )
                gd.show_dialog()                                  # :1138
                if gd.was_canceled:                               # :1139
                    return False                                  # :1141
                if n_slices > 1:                                  # :1143
                    _measure_all = gd.get_next_boolean()          # :1144
                _one_per_slice = gd.get_next_boolean()            # :1145
                self.append_results = gd.get_next_boolean()       # :1146
            if not _measure_all:                                  # :1148
                n_slices = 1
            current_slice = imp.current_slice                     # :1149

            if not _one_per_slice:                                # :1151
                measurements2 = (
                    measurements | measurements_module.SLICE
                    if n_slices > 1 else measurements)            # :1152
                rt = results_table.ResultsTable()                 # :1153
                rt.show_row_numbers(True)                         # :1154
                if self.append_results and _mm_results2 is not None:  # :1155
                    rt = _mm_results2                             # :1156
                analyzer = analyzer_module.Analyzer(
                    imp, measurements2, rt)                       # :1157
                analyzer.disable_reset(True)                      # :1158
                for slice_idx in range(1, n_slices + 1):          # :1159
                    if n_slices > 1:                              # :1160
                        imp.set_slice(slice_idx)
                    for idx in indexes:                           # :1161
                        if self.restore_without_update(imp, idx):  # :1162
                            analyzer.measure()                    # :1163
                        else:
                            break                                 # :1165
                _mm_results2 = rt.clone()                         # :1168
                rt.show("Results")                                # :1169
                if n_slices > 1:                                  # :1170
                    imp.set_slice(current_slice)                  # :1171
            else:
                rois = self.get_selected_rois_as_array()          # :1173
                # `:1174-1177` runs MultiMeasureRunner on a thread; inline per ADR 0009 §4.
                rt_multi = multi_measure(
                    imp, rois, self.append_results)               # :1178
                _mm_results = rt_multi.clone()                    # :1179
                rt_multi.show("Results")                          # :1180
                imp.set_slice(current_slice)                      # :1181
                if len(indexes) > 1:                              # :1182
                    executer.run("Select None")                   # :1183
            return True                                           # :1206
        finally:
            imp.unlock()                                          # :1205

    def get_column_count(self, imp, measurements):
        """`getColumnCount(ImagePlus, int)`, `RoiManager.java:1252-1266`."""
        from pyfiji.ij1 import (
            analyzer as analyzer_module,
            results_table,
        )

        stats = imp.get_statistics(measurements)                  # :1253
        rt = results_table.ResultsTable()                         # :1254
        rt.show_row_numbers(True)                                 # :1255
        analyzer = analyzer_module.Analyzer(imp, measurements, rt)  # :1256
        analyzer.save_results(stats, None)                        # :1257
        count = 0                                                 # :1258
        for i in range(rt.get_last_column() + 1):                 # :1259
            col = rt.get_column(i)                                # :1260
            head = rt.get_column_heading(i)                       # :1261
            if head is not None and col is not None:              # :1262
                count += 1                                        # :1263
        return count                                              # :1265

    def multi_plot(self):
        """`multiPlot()`, `RoiManager.java:1268-1336`."""
        from pyfiji.ij1 import (
            colors as colors_module,
            executer,
            plot as plot_module,
            prefs,
            profile_plot,
        )

        imp = self.get_image()                                    # :1269
        if imp is None:                                           # :1270
            return
        indexes = self.get_indexes()                              # :1271
        n = len(indexes)                                          # :1272
        if n == 0:                                                # :1273
            return
        if not imp.lock():                                        # :1274
            return
        try:
            plot_colors = [
                colors_module.BLUE, colors_module.GREEN,
                colors_module.MAGENTA, colors_module.RED,
                colors_module.CYAN, colors_module.YELLOW,
            ]                                                     # :1275
            if n > len(plot_colors):                              # :1276
                plot_colors = []                                  # :1277
                c = 0.0                                           # :1278
                inc = 150.0 / n                                   # :1279
                for _i in range(n):                               # :1280
                    ci = int(c)                                   # :1281
                    plot_colors.append((ci, ci, ci))
                    c += inc                                      # :1282
            current_slice = imp.current_slice                     # :1285
            x = [None] * n                                        # :1286
            y = [None] * n                                        # :1287
            min_y = 1.7976931348623157e308                        # :1288, Double.MAX_VALUE
            max_y = -1.7976931348623157e308                       # :1289, -Double.MAX_VALUE
            fixed_min = profile_plot.get_fixed_min()              # :1290
            fixed_max = profile_plot.get_fixed_max()              # :1291
            free_y_scale = fixed_min == 0.0 and fixed_max == 0.0  # :1292
            if not free_y_scale:                                  # :1293
                min_y = fixed_min                                 # :1294
                max_y = fixed_max                                 # :1295
            max_x = 0                                             # :1297
            cal = imp.calibration                                 # :1298
            xinc = cal.pixel_width                                # :1299
            for i in range(n):                                    # :1300
                if not self.restore(self.get_image(), indexes[i], True):  # :1301
                    break
                roi = imp.roi                                     # :1302
                if roi is None:                                   # :1303
                    break
                if roi.is_area() and roi.type != roi_module.RECTANGLE:  # :1304
                    executer.run_with_options("Area to Line", "", imp)  # :1305
                pp = profile_plot.ProfilePlot(
                    imp, prefs.vertical_profile or IJ.alt_key_down())   # :1306
                y_prof = pp.get_profile()                         # :1307
                if y_prof is None:                                # :1308
                    break
                y[i] = y_prof
                if len(y_prof) > max_x:                           # :1309
                    max_x = len(y_prof)
                if free_y_scale:                                  # :1310
                    lo, hi = _min_max_values(y_prof)              # :1311
                    if lo < min_y:                                # :1312
                        min_y = lo
                    if hi > max_y:                                # :1313
                        max_y = hi
                x[i] = [j * xinc for j in range(len(y_prof))]     # :1315-1318
            xlabel = f"Distance ({cal.get_units()})"              # :1320
            plot_obj = plot_module.Plot(
                "Profiles", xlabel, "Value", x[0], y[0])          # :1321
            plot_obj.set_limits(0, max_x * xinc, min_y, max_y)    # :1322
            for i in range(1, n):                                 # :1323
                plot_obj.set_color(plot_colors[i])                # :1324
                if x[i] is not None:                              # :1325
                    plot_obj.add_points(
                        x[i], y[i], None, plot_module.LINE, None)  # :1326
            plot_obj.set_color(plot_colors[0])                    # :1328
            if x[0] is not None:                                  # :1329
                plot_obj.show()                                   # :1330
            imp.set_slice(current_slice)                          # :1331
            if n > 1:                                             # :1332
                executer.run("Select None")                       # :1333
        finally:
            imp.unlock()                                          # :1335

    def split(self):
        """`split()`, `RoiManager.java:1975-1991`."""
        from pyfiji.ij1 import recorder, shape_roi

        imp = self.get_image()                                    # :1976
        if imp is None:                                           # :1977
            return
        roi = imp.roi                                             # :1978
        if roi is None or roi.type != roi_module.COMPOSITE:       # :1979
            self.error("Image with composite selection required")  # :1980
            return                                                # :1981
        recorder.suspend_recording()                              # :1983
        try:
            rois = shape_roi.get_rois(roi)                        # :1984
            for r in rois:                                        # :1985
                imp.set_roi(r)                                    # :1986
                self.add_roi_prompting(False)                     # :1987
        finally:
            recorder.resume_recording()                           # :1989
        if self._record():                                        # :1990
            recorder.record("roiManager", "Split")                # :1990

    def combine(self):
        """`combine()`, `RoiManager.java:1660-1673` — union of selected ROIs (or all ROIs)."""
        imp = self.get_image()                                    # :1661
        if imp is None:                                           # :1662
            return
        rois = self.get_selected_rois_as_array()                  # :1664
        if len(rois) == 0:
            return
        if len(rois) == 1 and not IJ.is_macro():                  # :1665
            self.error("More than one item must be selected, or none")  # :1666
            return
        if self._count_point_rois(rois) == len(rois):             # :1669
            self._combine_points(imp, rois)                       # :1670
        else:
            self._combine_rois(imp, rois)                         # :1672

    @staticmethod
    def _count_point_rois(rois):
        """`countPointRois(Roi[])`, `RoiManager.java:1675-1681`."""
        return sum(1 for r in rois if r is not None and r.type == roi_module.POINT)

    @staticmethod
    def _combine_rois(imp, rois):
        """`combineRois(ImagePlus, Roi[])`, `RoiManager.java:1683-1719`."""
        from pyfiji.ij1 import shape_roi

        if len(rois) == 1:                                        # :1684
            roi2 = rois[0].clone()                                # :1685
            roi2.set_position(0)                                  # :1686
            roi2.group = 0                                        # :1687
            imp.set_roi(roi2)                                     # :1688
            return
        IJ.reset_escape()                                         # :1691
        acc = None                                                # :1692
        seen_first = False
        for i, r in enumerate(rois):                              # :1693
            IJ.show_progress_index(i, max(len(rois) - 1, 1))      # :1694
            if IJ.escape_pressed():                               # :1695
                IJ.show_progress(1.0)                             # :1696
                return
            if r is None:
                continue
            if not r.is_area() and r.type != roi_module.POINT:    # :1700
                r = roi_module.convert_line_to_area(r)            # :1701
                if r is None:
                    continue
            if not seen_first:                                    # :1702
                acc = r.clone()                                   # :1704
                seen_first = True
            else:
                acc = shape_roi.or_(acc, r)                       # :1714
        if seen_first:                                            # :1717
            simplified = shape_roi.try_simplify(acc)              # :1718
            if simplified is None:
                imp.delete_roi()
            else:
                imp.set_roi(simplified)

    @staticmethod
    def _combine_points(imp, rois):
        """`combinePoints(ImagePlus, Roi[])`, `RoiManager.java:1721-1730`."""
        xs: list[float] = []
        ys: list[float] = []
        for r in rois:                                            # :1724
            if r is None:
                continue
            rxs = r.xs if r.xs else (r.x,)                        # :1725
            rys = r.ys if r.ys else (r.y,)
            xs.extend(rxs)                                        # :1726-1727
            ys.extend(rys)
        if xs:
            imp.set_roi(roi_module.polygon_roi_from_points(xs, ys, roi_module.POINT))  # :1729

    def and_(self):
        """`and()`, `RoiManager.java:1736-1781` — intersection of selected ROIs (or all ROIs)."""
        from pyfiji.ij1 import shape_roi

        imp = self.get_image()                                    # :1737
        if imp is None:                                           # :1738
            return
        rois = self.get_selected_rois_as_array()                  # :1739
        if len(rois) == 0:
            return
        if len(rois) == 1:                                        # :1740
            self.error("More than one item must be selected, or none")  # :1741
            return
        n_point_rois = self._count_point_rois(rois)               # :1744
        acc = None                                                # :1745
        seen_first = False
        point_roi = None                                          # :1746
        for r in rois:                                            # :1747
            if r is None:                                         # :1748
                continue
            if n_point_rois == 1 and r.type == roi_module.POINT:  # :1751, :1761
                point_roi = r                                     # :1752, :1762
                continue
            if not seen_first:                                    # :1750
                acc = r.clone()                                   # :1756
                seen_first = True
            else:
                acc = shape_roi.and_(acc, r)                      # :1771
        if not seen_first:                                        # :1774
            return
        if point_roi is not None:                                 # :1775
            if acc is None:
                imp.delete_roi()
            else:
                mask = roi_module.get_mask(acc)
                pxs = point_roi.xs if point_roi.xs else (point_roi.x,)
                pys = point_roi.ys if point_roi.ys else (point_roi.y,)
                kept_x = []
                kept_y = []
                for px, py in zip(pxs, pys, strict=False):
                    ix, iy = int(round(px)), int(round(py))
                    if acc.contains(ix, iy):
                        if mask is None or mask[iy - acc.y, ix - acc.x] > 0:
                            kept_x.append(px)
                            kept_y.append(py)
                if kept_x:
                    imp.set_roi(roi_module.polygon_roi_from_points(
                        kept_x, kept_y, roi_module.POINT))        # :1776
                else:
                    imp.delete_roi()
        else:
            simplified = shape_roi.try_simplify(acc)              # :1778
            if simplified is None:
                imp.delete_roi()
            else:
                imp.set_roi(simplified)
        if self._record():                                        # :1779
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "AND")                  # :1780

    def xor(self):
        """`xor()`, `RoiManager.java:1783-1794` — symmetric difference of selected ROIs (or all ROIs)."""
        from pyfiji.ij1 import shape_roi

        imp = self.get_image()                                    # :1784
        if imp is None:                                           # :1785
            return
        rois = self.get_selected_rois_as_array()                  # :1786
        if len(rois) == 0:
            return
        if len(rois) == 1:                                        # :1787
            self.error("More than one item must be selected, or none")  # :1788
            return
        acc = None
        seen_first = False
        for r in rois:
            if r is None:
                continue
            if not seen_first:
                acc = r.clone()
                seen_first = True
            else:
                acc = shape_roi.xor_(acc, r)
        if seen_first:                                            # :1791-1792
            simplified = shape_roi.try_simplify(acc)
            if simplified is None:
                imp.delete_roi()
            else:
                imp.set_roi(simplified)
        if self._record():                                        # :1793
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "XOR")                  # :1793

    def interpolate_rois(self):
        """`interpolateRois()`, `RoiManager.java:295-299`."""
        from pyfiji.ij1 import roi_interpolator

        roi_interpolator.RoiInterpolator().run("")                # :296
        if self._record():                                        # :297
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "Interpolate ROIs")     # :298

    def draw_or_fill(self, mode):
        """`drawOrFill(int)`, `RoiManager.java:1465-1507`."""
        from pyfiji.ij1 import image_processor, toolbar, undo

        indexes = self.get_indexes()                              # :1466
        imp = self.get_image()                                    # :1467
        if imp is None:                                           # :1468
            return False
        if not imp.lock():                                        # :1469
            return False
        try:
            imp.delete_roi()                                      # :1470
            imp.materialise_stack()
            ip = imp.processor()                                  # :1471
            fg_value = image_processor.color_value(
                ip, toolbar.get_foreground_color())               # :1472
            undo.Undo.setup(undo.FILTER, imp)                     # :1474
            slice_num = imp.current_slice                         # :1476
            for i, idx in enumerate(indexes):                     # :1477
                roi = self.rois[idx]                              # :1478
                if roi is None:                                   # :1480
                    continue
                roi_type = roi.type                               # :1479
                if (mode == FILL and roi_type in (
                        roi_module.POLYLINE, roi_module.FREELINE,
                        roi_module.ANGLE)):                       # :1481
                    mode = DRAW                                   # :1482
                name = self.list_model[idx]                       # :1483
                slice2 = get_slice_number_for(roi, name)          # :1484
                if 1 <= slice2 <= imp.stack_size():               # :1485
                    imp.set_slice(slice2)                         # :1486
                    ip = imp.processor()                          # :1487
                    fg_value = image_processor.color_value(
                        ip, toolbar.get_foreground_color())       # :1488
                    if slice2 != slice_num:                       # :1489
                        undo.Undo.reset()                         # :1489
                if mode == DRAW:                                  # :1492
                    ip = roi_module.draw_pixels(ip, roi, fg_value)
                elif mode == FILL:                                # :1493
                    ip = self._fill_roi(ip, roi, fg_value)
                elif mode == LABEL:                               # :1494
                    ip = roi_module.draw_pixels(ip, roi, fg_value)  # :1495
                    ip = self._draw_label(
                        imp, ip, i + 1, roi.bounds_rect())        # :1496
                imp.plane()[...] = ip.pixels
            if self._record() and mode in (DRAW, FILL):           # :1500
                from pyfiji.ij1 import recorder

                recorder.record(
                    "roiManager", "Draw" if mode == DRAW else "Fill"
                )                                                 # :1501
            if self.show_all_state:                               # :1502
                self.run_command("show none")                     # :1503
            imp.update_and_draw()                                 # :1504
            return True                                           # :1506
        finally:
            imp.unlock()                                          # :1505

    @staticmethod
    def _fill_roi(plane, roi, value):
        """`ImageProcessor.fill(Roi)`, `ImageProcessor.java:1739-1753`."""
        from pyfiji.ij1 import image_processor, roi_decoder

        if roi.is_line():                                         # ImageProcessor.java:1740
            if (roi.type == roi_module.LINE and roi.stroke_width > 1
                    and roi.subtype != roi_decoder.SUBTYPE_ARROW):  # ImageProcessor.java:1741
                x0, y0, mask = roi_module.line_area_mask(roi)
                rect = (x0, y0, mask.shape[1], mask.shape[0])
                return image_processor.fill(
                    plane, rect, value,
                    image_processor.set_roi_mask(plane, rect, mask))  # ImageProcessor.java:1742
            return roi_module.draw_pixels(plane, roi, value)      # ImageProcessor.java:1744
        mask = roi_module.get_mask(roi)                           # ImageProcessor.java:1749-1750
        rect = roi.bounds_rect()
        clipped = (image_processor.set_roi_mask(plane, rect, mask)
                   if mask is not None else None)
        return image_processor.fill(plane, rect, value, clipped)  # ImageProcessor.java:1750

    @staticmethod
    def _draw_label(imp, plane, count, r):
        """`Filler.drawLabel(ImagePlus, ImageProcessor, int, Rectangle)`, `Filler.java:175-204`."""
        from pyfiji.ij1 import fonts, image_processor, toolbar

        foreground = toolbar.get_foreground_color()               # Filler.java:176
        background = toolbar.get_background_color()               # Filler.java:177
        if foreground == background:                              # Filler.java:178
            foreground = (0, 0, 0)                                # Filler.java:179
            background = (255, 255, 255)                          # Filler.java:180
        size = 9                                                  # Filler.java:182
        ic = imp.get_canvas()                                     # Filler.java:183
        if ic is not None:                                        # Filler.java:184
            mag = ic.get_magnification()                          # Filler.java:185
            if mag < 1.0:                                         # Filler.java:186
                size = int(size / mag)                            # Filler.java:187
        if size == 9 and r[2] > 50 and r[3] > 50:                 # Filler.java:189
            size = 12                                             # Filler.java:190
        label = str(count)                                        # Filler.java:192
        w = image_processor.get_string_width(
            plane, label, size, "PLAIN")                          # Filler.java:193
        x = r[0] + r[2] // 2 - w // 2                             # Filler.java:194
        y = r[1] + r[3] // 2 + max(size // 2, 6)                  # Filler.java:195
        _ascent, _descent, _leading, h = fonts.java_font_metrics(
            size, "SansSerif")                                    # Filler.java:196-197
        bg_val = image_processor.color_value(plane, background)
        plane = image_processor.fill(
            plane, (x - 1, y - h + 2, w + 1, h - 3), bg_val)      # Filler.java:198-201
        plane, _ = image_processor.draw_string(
            plane, label, x, y, size, "PLAIN", None, foreground)  # Filler.java:202-203
        return plane

    def flatten(self):
        """`flatten()`, `RoiManager.java:1645-1654`."""
        from pyfiji.ij1 import executer

        imp = WindowManager.current_image                         # :1646
        if imp is None:                                           # :1647
            IJ.no_image()                                         # :1648
            return
        ic = imp.get_canvas()                                     # :1649
        if ((ic is not None and ic.show_all_list is None)
                and imp.overlay is None and imp.roi is None):     # :1650
            self.error("Image does not have an overlay or ROI")   # :1651
        else:
            executer.run("Flatten")                               # :1653

    def sort(self):
        """`sort()`, `RoiManager.java:1802-1818`."""
        n = len(self.list_model)                                  # :1803
        if n == 0:                                                # :1804
            return                                                # :1805
        labels = list(self.list_model)                            # :1806-1808
        # Tools.rank(String[]), Tools.java:305-319 — stable case-insensitive sort
        indices = sorted(range(n), key=lambda i: labels[i].lower())  # :1809
        rois2 = self.get_rois_as_array()                          # :1810
        self.list_model.clear()                                   # :1811
        self.rois.clear()                                         # :1812
        self.selected = ()
        for idx in indices:                                       # :1813
            self.list_model.append(labels[idx])                   # :1814
            self.rois.append(rois2[idx])                          # :1815
        self._display()
        if self._record():                                        # :1817
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "Sort")                 # :1817

    def remove_positions(self, position):
        """`removePositions(int)`, `RoiManager.java:1828-1897`."""
        global _remove_channel, _remove_slice, _remove_frame

        indexes = self.get_indexes()                              # :1829
        if len(indexes) == 0:                                     # :1830
            return                                                # :1831
        remove_channels = position == CHANNEL                     # :1832
        remove_frames = position == FRAME                         # :1833
        remove_slices = not (remove_channels or remove_frames)    # :1834
        imp = WindowManager.current_image                         # :1835
        if position == SHOW_DIALOG:                               # :1836
            from pyfiji.ij1.generic_dialog import GenericDialog

            if imp is not None and not _is_hyper_stack(imp):      # :1837
                _remove_channel = False                           # :1838
                _remove_slice = True                              # :1838
                _remove_frame = False                             # :1838
            if imp is not None and _is_hyper_stack(imp):          # :1840
                _remove_channel = _remove_slice = _remove_frame = False  # :1841
                if imp.n_slices > 1:                              # :1842
                    _remove_slice = True                          # :1843
                if imp.n_frames > 1 and imp.n_slices == 1:        # :1844
                    _remove_frame = True                          # :1845
            font = ("SansSerif", 12)                              # :1847
            gd = GenericDialog("Remove")                          # :1848
            gd.set_insets(5, 15, 0)                               # :1849
            gd.add_message("Remove positions for:      ", font)   # :1850
            gd.set_insets(6, 25, 0)                               # :1851
            gd.add_checkbox("Channels c:", _remove_channel)       # :1852
            gd.set_insets(0, 25, 0)                               # :1853
            gd.add_checkbox("Slices z:", _remove_slice)           # :1854
            gd.set_insets(0, 25, 0)                               # :1855
            gd.add_checkbox("Frames t:", _remove_frame)           # :1856
            gd.show_dialog()                                      # :1857
            if gd.was_canceled:                                   # :1858
                return                                            # :1859
            remove_channels = gd.get_next_boolean()               # :1860
            remove_slices = gd.get_next_boolean()                 # :1861
            remove_frames = gd.get_next_boolean()                 # :1862
        if (not remove_channels and not remove_slices
                and not remove_frames):                           # :1864
            _remove_slice = True                                  # :1865
            return                                                # :1866
        for index in indexes:                                     # :1868-1869
            roi = self.rois[index]                                # :1870
            name = self.list_model[index]                         # :1871
            n = get_slice_number(name)                            # :1872
            if n > 0:                                             # :1873
                name2 = name[5:]                                  # :1874
                roi.name = name2                                  # :1875
                self.rois[index] = roi                            # :1876
                self.list_model[index] = name2                    # :1877
            c = roi.c_position()                                  # :1879
            z = roi.z_position()                                  # :1880
            t = roi.t_position()                                  # :1881
            if roi.hyperstack_position:                           # :1882
                if remove_channels:                               # :1883
                    c = 0
                if remove_slices:                                 # :1884
                    z = 0
                if remove_frames:                                 # :1885
                    t = 0
                roi.set_position(c, z, t)                         # :1886
            elif remove_slices:                                   # :1887
                roi.set_position(0)                               # :1888
        self._display()
        if imp is not None:                                       # :1890
            imp.draw()                                            # :1891

    # -- deleting, :551-620 ------------------------------------------------
    def delete(self, replacing):
        """delete(boolean), RoiManager.java:551-591 — the Delete button.

        Three arms and PyFiji reaches all three as of
        [#620](https://github.com/aseeber/PyFiji/issues/620). With a selection and
        `replacing` false the method goes straight to the loop; with none, or with
        `replacing` true over more than one entry, ij1 asks *"Delete all items on the
        list?"* in a `ij.gui.YesNoCancelDialog` — ~~*a class `ij1/analyzer.py:152` and
        `ij1/filters.py:198` already name as absent*~~, built, and the three answers are
        transcribed.

        **`canceled` is written on the Cancel arm only** (`:559`, `:564`), and the
        distinction is the whole reason the field exists: Cancel and No both return `False`
        and only Cancel leaves the flag set, so `runCommand("delete")`'s caller can tell a
        user who said *no* from one who said *stop*. `:559`'s `canceled = false` runs above
        the macro guard, so a scripted delete clears it too.

        **The message is `"Replace items on the list?"` when `replacing` is true** (`:558`),
        and neither spelling begins with `Save`, so `YesNoCancelDialog.java:38`'s `else`
        gives both boxes Yes / No / Cancel.

        **`!IJ.isMacro() && !macro` is what skips the dialog** (`:561`), so `runCommand
        ("delete")` deletes everything without asking and the button does not. `self.macro`
        is the second conjunct and `runCommand` is its only writer.

        `EventQueue.isDispatchThread()` (`:571`) picks between removing in place and removing
        through `deleteOnEDT` (`:610-620`); both do the same two statements and ADR 0009's §4
        says the port calls inline, so the fork is a comment.
        """
        count = self.get_count()                                  # :552
        if count == 0:                                            # :553
            return self.error("The ROI Manager is empty.")        # :554
        index = self.get_selected_indexes()                       # :555
        if len(index) == 0 or (replacing and count > 1):          # :556
            msg = DELETE_QUESTION                                 # :557
            if replacing:                                         # :558
                msg = REPLACE_QUESTION                            # :559
            self.canceled = False                                 # :560
            if not IJ.is_macro() and not self.macro:              # :561
                d = yes_no_cancel_dialog.YesNoCancelDialog(       # :562
                    self, DELETE_DIALOG_TITLE, msg)
                if d.cancel_pressed:                              # :563
                    self.canceled = True                          # :564
                    return False
                if not d.yes_pressed:                             # :565
                    return False
            index = self.get_all_indexes()                        # :568
        if count == len(index) and not replacing:                 # :570
            self.rois.clear()                                     # :571
            self.list_model.clear()                               # :572
        else:
            for i in range(count - 1, -1, -1):                    # :574
                if i in index:                                    # :575-580
                    del self.rois[i]                              # :582
                    del self.list_model[i]                        # :583
        self.selected = ()
        self.update_show_all()                                    # :588
        self._display()
        if self._record():                                        # :589
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "Delete")               # :590
        return True                                               # :591

    def delete_at(self, index):
        """delete(int), RoiManager.java:595-608 — ij1's public *"Deletes the ROI at 'index'"*.

        **No range error and no dialog**: `index>=count` returns silently (`:597-598`), which
        is the opposite of `set_roi`'s throw three methods up and is ij1's.
        """
        count = self.get_count()                                  # :596
        if count == 0 or index >= count:                          # :597
            return                                                # :598
        del self.rois[index]                                      # :600
        del self.list_model[index]                                # :601
        self.selected = tuple(i for i in self.selected if i != index)
        self.update_show_all()                                    # :605
        self._display()                                           # :606, repaint()

    def reset(self):
        """reset(), RoiManager.java:2397-2405 — empty the manager.

        `IJ.isMacOSX() && IJ.isMacro()` setting `ignoreInterrupts` (`:2398-2399`) is ADR
        0001's platform arm and is not taken. The `listModel!=null` test is the interval
        `list_model` names.
        """
        self.list_model.clear()                                   # :2401
        self.overlay_template = None                              # :2402
        self.rois.clear()                                         # :2403
        self.selected = ()
        self.update_show_all()                                    # :2404
        self._display()

    # -- selecting, :700-765 and :2554-2651 --------------------------------
    def select(self, index, shift_key_down=False, alt_key_down=False):
        """`select(int)` (`:2554-2556`) and `select(int, boolean, boolean)` (`:2576-2593`)."""
        if not (shift_key_down or alt_key_down):                  # :2577
            self.select_on(None, index)                           # :2555, :2578
            return
        imp = IJ.get_image()                                      # :2579
        if imp is None:                                           # :2580
            return
        previous_roi = imp.roi                                    # :2582
        if previous_roi is None:                                  # :2583
            self.select_on(None, index)                           # :2584
            return
        from pyfiji.ij1 import roi as roi_module

        roi_module.set_previous_roi(previous_roi)                 # :2587
        roi = self.rois[index] if 0 <= index < len(self.rois) else None  # :2588
        if roi is not None:                                       # :2589
            roi.update(shift_key_down, alt_key_down, imp=imp)     # :2591

    def select_on(self, imp, index):
        """select(ImagePlus, int), RoiManager.java:2559-2568 — ij1's *"Assigns the ROI at the
        specified index to 'imp'"*.

            deselect();
            if (index<0) return;
            list.setSelectedIndex(index);
            if (imp==null) imp = WindowManager.getCurrentImage();
            if (imp!=null) restore(imp, index, true);

        The deselect first is what makes a negative index a *clear*, which is how
        `From ROI Manager`'s sibling rows end a selection without a second call.
        """
        self.deselect()                                           # :2560
        if index < 0:                                             # :2561
            return                                                # :2562
        self.selected = (index,)                                  # :2563
        self._display()
        if imp is None:                                           # :2564
            imp = WindowManager.current_image                     # :2565
        if imp is not None:                                       # :2566
            self.restore(imp, index, True)                        # :2567

    def deselect(self):
        """deselect(), RoiManager.java:2634-2639 — `list.clearSelection()`."""
        self.selected = ()                                        # :2636
        self._display()
        if self._record():                                        # :2637
            from pyfiji.ij1 import recorder

            recorder.record("roiManager", "Deselect")             # :2637

    def deselect_roi(self, roi):
        """deselect(Roi), RoiManager.java:2642-2651 — ij1's *"if it is the only one
        selected"*, and the test is on the **label**.

            if (indexes.length==1 && listModel.getSize()>0) {
                String label = (String)listModel.getElementAt(indexes[0]);
                if (label.equals(roi.getName())) { deselect(); repaint(); }
            }

        So it clears the selection for a ROI whose *name* matches the selected row's label,
        which after an `add_at` prefix is not the same question as `get_roi_index`. Both
        readings are ij1's and they disagree; this is the one the callers use.
        """
        indexes = self.get_selected_indexes()                     # :2643
        if len(indexes) == 1 and len(self.list_model) > 0:        # :2644
            label = self.list_model[indexes[0]]                   # :2645
            if label == roi.name:                                 # :2646
                self.deselect()                                   # :2647
                self._display()                                   # :2648, repaint()

    def restore(self, imp, index, set_slice):
        """restore(ImagePlus, int, boolean), RoiManager.java:700-765 — put entry `index` on
        the image.

        Two halves. The first (`:707-736`) moves the image to the ROI's plane and is an
        eight-arm ladder; the second decides whether the image gets **the manager's own ROI**
        or a clone.

        **The `showAllCheckbox` arm hands the object over** (`:736-740`): with *Show All*
        ticked, `roi.setImage(null)` then `imp.setRoi(roi)`, so the selection the user drags
        is the manager's entry. With it unticked a clone is made and re-centred if it would
        fall outside the image. `Roi.setImage` has no counterpart — ADR 0007 §6's `Roi` has
        no image back-reference at all — and the statement is therefore nothing to make
        rather than something missing.

        Three of the ladder's arms are not reachable here and each is commented where it sits:
        two read `PointRoi` (`:720-721`), which ADR 0007 §6 declines, and one reads
        `Prefs.showAllPoints`, which `ij1/prefs.py` has no entry for.

        `restoreCentered` (`:59`) is a module static synced with `RoiManager.restore_centered(flag)`
        (`RoiManager.java:2821-2823`) and `run_command("centered", flag)` (`:2380-2383`).
        """
        if index >= len(self.rois):                               # :701
            return False
        roi = self.rois[index]                                    # :703
        if imp is None or roi is None:                            # :704
            return False
        if set_slice:                                             # :707
            hyperstack = _is_hyper_stack(imp)                     # :708
            position = roi.position                               # :709
            if hyperstack and roi.hyperstack_position:            # :710
                imp.set_position(roi.c_position(), roi.z_position(),
                                 roi.t_position())                # :711
            elif hyperstack and imp.n_slices == 1:                # :712
                imp.set_position(imp.position[0], 1, position)    # :713
            elif hyperstack:                                      # :714
                # `:715`'s third argument is `imp.getChannel()` again, which is ij1's own
                # slip — the frame is set from the channel — and is transcribed as written.
                imp.set_position(imp.position[0], position, imp.position[0])
            elif roi.z_position() > 0 and imp.n_slices == imp.stack_size():   # :716
                imp.set_slice(roi.z_position())                   # :717
            elif position > 0 and position <= imp.stack_size():   # :718
                imp.set_slice(position)                           # :719
            # `:720-721` — the `PointRoi` arm, ADR 0007 §6's declined subclass plus
            # `Prefs.showAllPoints`, which has no entry in `ij1/prefs.py`.
            else:                                                 # :722
                label = self.list_model[index]                    # :723
                n = get_slice_number_for(roi, label)              # :724
                if 1 <= n <= imp.stack_size():                    # :725
                    if hyperstack:                                # :726
                        if imp.n_slices > 1 and n <= imp.n_slices:     # :727
                            imp.set_position(imp.position[0], n, imp.position[2])   # :728
                        elif imp.n_frames > 1 and n <= imp.n_frames:   # :729
                            imp.set_position(imp.position[0], imp.position[1], n)   # :730
                        else:                                     # :731
                            imp.set_slice(n)                      # :732, setPosition(n)
                    else:                                         # :733
                        imp.set_slice(n)                          # :734
        centered = self.restore_centered or (instance is None and restore_centered)
        if self.show_all_state and not centered and not self.no_update_mode:  # :738
            imp.roi = roi                                         # :740, setRoi(roi)
            imp.draw()
            return True                                           # :741
        roi2 = roi.clone()                                        # :743
        r = roi2.bounds_rect()                                    # :744
        width, height = imp.width, imp.height                     # :745
        if centered:                                              # :746
            ic = imp.get_canvas()                                 # :747
            if ic is not None:                                    # :748
                r1 = ic.get_src_rect()                            # :749
                r2 = roi2.bounds_rect()                           # :750
                roi2.set_location(                                # :751
                    r1[0] + r1[2] // 2 - r2[2] // 2,
                    r1[1] + r1[3] // 2 - r2[3] // 2,
                )
        if (r[0] >= width or r[1] >= height
                or (r[0] + r[2]) < 0 or (r[1] + r[3]) < 0):       # :754
            if roi2.type != roi_module.POINT:                     # :755
                roi2.set_location((width - r[2]) // 2, (height - r[3]) // 2)   # :756
        # `:758-762` — `setRoi(roi2, false)` then clear the flag, or `setRoi(roi2, true)`.
        # The boolean is `updateDisplay`, and the selection here is a plain field with no
        # repaint hanging off it, so the two arms are the same assignment and the only live
        # difference is the clear.
        should_draw = not self.no_update_mode
        if self.no_update_mode:                                   # :758
            self.no_update_mode = False                           # :760
        imp.roi = roi2                                            # :759, :762
        if should_draw:
            imp.draw()
        return True                                               # :763

    @staticmethod
    def restore_centered(b):
        """`restoreCentered(boolean)`, `RoiManager.java:2821-2823`."""
        global restore_centered
        restore_centered = bool(b)                                # :2822
        if instance is not None:
            instance.restore_centered = restore_centered

    def restore_without_update(self, imp, index):
        """`restoreWithoutUpdate(ImagePlus, int)`, `RoiManager.java:766-771`."""
        self.no_update_mode = True                                # :767
        if imp is None:                                           # :768
            imp = self.get_image()                                # :769
        return self.restore(imp, index, False)                    # :770

    # -- the overlay, :1993-2032 and :2686-2805 ----------------------------
    def new_overlay(self):
        """newOverlay(), RoiManager.java:2774-2789."""
        from pyfiji.ij1 import colors, overlay_labels, prefs

        overlay = overlay_labels.create_overlay()                 # :2775
        overlay.draw_labels(self.labels_state)                    # :2776
        if (overlay.get_label_font() is None
                and overlay.get_label_color() is None):           # :2777
            overlay.set_label_color(colors.WHITE)                 # :2778
            overlay.draw_backgrounds(True)                        # :2779
        overlay.draw_names(
            getattr(prefs, "use_names_as_labels", False))         # :2781
        if self.overlay_template is not None:                    # :2782
            overlay.draw_names(
                self.overlay_template.get_draw_names())           # :2783
            overlay.draw_backgrounds(
                self.overlay_template.get_draw_backgrounds())     # :2784
            overlay.set_label_color(
                self.overlay_template.get_label_color())          # :2785
            overlay.set_label_font(
                self.overlay_template.get_label_font(),
                self.overlay_template.scalable_labels())          # :2786
        return overlay                                            # :2788

    def _remove_overlay(self, imp):
        """removeOverlay(ImagePlus), RoiManager.java:2791-2794.

        `imp.getCanvas()!=null` is the guard, and it is the one that decides whether the
        manager writes the **canvas's** `showAllList` or the image's own overlay — see
        `_set_overlay`.
        """
        if imp is not None and imp.get_canvas() is not None:      # :2792
            self._set_overlay(imp, None)                          # :2793

    def _set_overlay(self, imp, overlay):
        """setOverlay(ImagePlus, Overlay), RoiManager.java:2796-2807 — **the private one, and
        it writes the canvas rather than the image.**

            ImageCanvas ic = imp.getCanvas();
            if (ic==null) {
                if (imp.getOverlay()==null) imp.setOverlay(overlay);
                return;
            }
            ic.setShowAllList(overlay);
            imp.draw();

        The fork is the whole method. An image with a window gets the manager's ROIs in
        `ImageCanvas.showAllList`, which `image_canvas` paints beside the image's own overlay
        and which `Image ▸ Overlay ▸ Remove Overlay` clears separately; an image **without**
        one gets them in `imp.overlay` — and only if that was empty, so the manager never
        overwrites an overlay it did not put there.

        Not to be confused with `set_overlay(overlay)` below, which is the public one two
        rows depend on and which does not write an image at all.
        """
        if imp is None:                                           # :2797
            return
        ic = imp.get_canvas()                                     # :2799
        if ic is None:                                            # :2800
            if imp.overlay is None:                               # :2801
                imp.set_overlay(overlay)                          # :2802
            return                                                # :2803
        ic.show_all_list = overlay                                # :2805
        imp.draw()                                                # :2806

    def show_all(self, mode):
        """showAll(int), RoiManager.java:1993-2015 — the four modes.

        **`imp.deleteRoi()` at `:2003` is the statement that moves `To ROI Manager`'s
        `img.roi` key**, and it is three calls down from the row: `setOverlay(Overlay)` ends
        on `setEditMode(null,true)`, which calls this with `LABELS`, which sets `showAll` true
        at `:2001` and deletes the image's selection at `:2003`. Nothing in the row's own two
        files mentions a selection.

        `LABELS` and `NO_LABELS` both mean *show*; the difference between them is a label
        property, so the two arms are identical here. Named rather than merged, because a
        caller still has to pass the right one for the day they are not.
        """
        imp = WindowManager.current_image                         # :1994
        if imp is None:                                           # :1995
            return
        show_all = mode == SHOW_ALL                               # :1997
        if show_all:                                              # :1998
            self.image_id = imp.id                                # :1999
        if mode in (LABELS, NO_LABELS):                           # :2000
            show_all = True                                       # :2001
        if show_all:                                              # :2002
            imp.delete_roi()                                      # :2003
        if mode == SHOW_NONE:                                     # :2004
            self._remove_overlay(imp)                             # :2005
            self.image_id = 0                                     # :2006
        elif self.get_count() > 0:                                # :2007
            rois = self.get_rois_as_array()                       # :2008
            overlay = self.new_overlay()                          # :2009
            for roi in rois:                                      # :2010-2011
                overlay.append(roi)
            self._set_overlay(imp, overlay)                       # :2012

    def update_show_all(self):
        """updateShowAll(), RoiManager.java:2016-2032 — what every mutation ends on.

        Three arms over one question: with *Show All* unticked, or with nothing in the list,
        the canvas's list is cleared; otherwise it is rebuilt from scratch. The rebuild is
        `showAll`'s `elif` arm again and ij1 spells it twice; it is spelled twice here too,
        because the two differ in what they do first and folding them would need an argument
        neither method makes.
        """
        imp = WindowManager.current_image                         # :2017
        if imp is None:                                           # :2018
            return
        if self.show_all_state:                                   # :2019
            if self.get_count() > 0:                              # :2020
                rois = self.get_rois_as_array()                   # :2021
                overlay = self.new_overlay()                      # :2022
                for roi in rois:                                  # :2023-2024
                    overlay.append(roi)
                self._set_overlay(imp, overlay)                   # :2025
            else:
                self._remove_overlay(imp)                         # :2027
        else:
            self._remove_overlay(imp)                             # :2029

    def set_edit_mode(self, imp, edit_mode):
        """setEditMode(ImagePlus, boolean), RoiManager.java:2653-2658 — **and `imp` is never
        read.**

            showAllCheckbox.setState(editMode);
            labelsCheckbox.setState(editMode);
            showAll(editMode?LABELS:SHOW_NONE);

        Three statements, none of which touches the argument: `showAll` reads
        `WindowManager.getCurrentImage()` for itself. The parameter is kept because both
        callers pass `null` (`setOverlay:2909,2912`) and a reader who saw it dropped would
        look for where it went.
        """
        self.show_all_state = edit_mode                           # :2654
        self.labels_state = edit_mode                             # :2655
        self.show_all(LABELS if edit_mode else SHOW_NONE)         # :2656
        self._display()

    def set_overlay(self, overlay):
        """setOverlay(Overlay), RoiManager.java:2902-2914 — **`Image ▸ Overlay ▸ To ROI
        Manager`'s whole second half.**

            if (overlay==null) { overlayTemplate = null; return; }
            reset();
            overlayTemplate = overlay.create();
            setEditMode(null, false);
            for (int i=0; i<overlay.size(); i++) add(overlay.get(i), i+1);
            setEditMode(null, true);
            runCommand("show all");

        Seven statements and the row's measured cell turns on three of them:

        * `reset()` is why `roiman` goes to the overlay's size and not to a running total;
        * the `add(roi, i+1)` loop is why the labels read `1-`, `2-`, … (see `add_at`);
        * `setEditMode(null, true)` reaches `showAll(LABELS)` reaches `imp.deleteRoi()`,
          which is why `img.roi` goes to `none`.

        `overlay.create()` (`:2908`) copies the overlay's label and interaction properties
        with no ROIs into `self.overlay_template`.
        """
        if overlay is None:                                       # :2903
            self.overlay_template = None                          # :2904
            return
        self.reset()                                              # :2907, :2397
        overlay_obj = overlay if isinstance(overlay, Overlay) else Overlay(overlay)
        self.overlay_template = overlay_obj.create()              # :2908
        self.set_edit_mode(None, False)                           # :2909
        for i, roi in enumerate(overlay):                         # :2910
            self.add_at(None, roi, i + 1)                         # :2911
        self.set_edit_mode(None, True)                            # :2912
        self.run_command("show all")                              # :2913

    def move_rois_to_overlay(self, imp):
        """moveRoisToOverlay(ImagePlus), RoiManager.java:2686-2703 — `From ROI Manager`'s
        second half, and it **adds** rather than replaces.

            Overlay overlay = imp.getOverlay();
            if (overlay==null) overlay = newOverlay();
            for (...) overlay.add((Roi)rois[i].clone());
            if (overlayTemplate!=null) overlay.drawLabels(...);
            imp.setOverlay(overlay);
            if (imp.getCanvas()!=null) setOverlay(imp, null);

        So an image that already had an overlay keeps it and gains the manager's ROIs on top.
        The last two statements are the pair that makes the hand-over one-way: the ROIs go
        into the image's own overlay and the canvas's *Show All* list is cleared, so they stop
        being the manager's copy and start being the image's.

        `overlay.draw_labels(self.overlay_template.get_draw_labels())` (`:2698-2699`) forwards
        the template's label visibility onto the destination overlay.
        """
        if imp is None:                                           # :2687
            return                                                # :2688
        rois = self.get_rois_as_array()                           # :2689
        overlay = imp.overlay                                     # :2691
        if overlay is None:                                       # :2692
            overlay = self.new_overlay()                          # :2693
        for roi in rois:                                          # :2694-2697
            overlay.add(roi.clone())
        if self.overlay_template is not None:                     # :2698
            overlay.draw_labels(                                  # :2699
                self.overlay_template.get_draw_labels())
        imp.set_overlay(overlay)                                  # :2700
        if imp.get_canvas() is not None:                          # :2701
            self._set_overlay(imp, None)                          # :2702

    # -- the three input paths a click takes, :210-340 and :2838-2892 ------
    def action_performed(self, label):
        """actionPerformed(ActionEvent), `RoiManager.java:210-293` — the button and popup
        dispatcher, by `getActionCommand()`.

        All 34 `command.equals` arms (`:216-291`) — 9 buttons and 24 `POPUP_ITEMS`
        plus `"\\"Show All\\" Color..."` — are wired.
        """
        if label is None:                                         # :212
            return                                                # :213
        self.allow_recording = True                               # :215
        try:
            if label == "Add [t]":                                # :216
                self.run_command("add")                           # :217
            elif label == "Update":                               # :218
                self.update(True)                                 # :219
            elif label == "Delete":                               # :220
                self.delete(False)                                # :221
            elif label == "Rename...":                            # :222
                self.rename(None)                                 # :223
            elif label == "Properties...":                        # :224
                self.set_properties(None, -1, None)               # :225
            elif label == "Flatten [F]":                          # :226
                self.flatten()                                    # :227
            elif label == "Measure":                              # :228
                self.measure(self.get_image())                    # :229
            elif label == "Open...":                              # :230
                self.open(None)                                   # :231
            elif label == "Save...":                              # :232
                self.save(None)                                   # :235
            elif label == "Fill":                                 # :239
                self.draw_or_fill(FILL)                           # :240
            elif label == "Draw":                                 # :241
                self.draw_or_fill(DRAW)                           # :242
            elif label == "Deselect":                             # :243
                self.deselect()                                   # :244
            elif label == "More »":
                # `:245-248` — the popup is shown at the panel's x and the button's y. A widget
                # placement and therefore `ui/roi_manager.py`'s; reaching it here would mean the
                # window had asked the model to open its own menu.
                return
            elif label == "OR (Combine)":                         # :249
                self.combine()                                    # :250
                if self._record():                                # :251
                    from pyfiji.ij1 import recorder

                    recorder.record("roiManager", "Combine")      # :251
            elif label == "Split":                                # :252
                self.split()                                      # :253
            elif label == "AND":                                  # :254
                self.and_()                                       # :255
            elif label == "XOR":                                  # :256
                self.xor()                                        # :257
            elif label == "Add Particles":                        # :258
                self.add_particles()                              # :259
            elif label == "Multi Measure":                        # :260
                self.multi_measure("")                            # :261
            elif label == "Multi Plot":                           # :262
                self.multi_plot()                                 # :263
            elif label == "Multi Crop":                           # :264
                self.multi_crop()                                 # :265
            elif label == "Sort":                                 # :266
                self.sort()                                       # :267
            elif label == "Specify...":                           # :268
                self.specify()                                    # :269
            elif label == "Remove Positions...":                  # :270
                self.remove_positions(SHOW_DIALOG)                # :271
            elif label == "Labels...":                            # :272
                self.labels()                                     # :273
            elif label == "List":                                 # :274
                self.list_rois()                                  # :275
            elif label == "Interpolate ROIs":                     # :276
                self.interpolate_rois()                           # :277
            elif label == "Scale...":                             # :278
                self.scale()                                      # :279
            elif label == "Rotate...":                            # :280
                self.rotate()                                     # :281
            elif label == "Translate...":                         # :282
                self.translate()                                  # :283
            elif label == "Help":                                 # :284
                self.help()                                       # :285
            elif label == "Options...":                           # :286
                self.options()                                    # :287
            elif label == "ROI Manager Action":                   # :290
                IJ.run(label)                                     # :291
            # `:290-291` — ij1's ladder has no `else`, so an unknown label does nothing.
        finally:
            self.allow_recording = False                          # :292

    def item_state_changed(self, source, state):
        """itemStateChanged(ItemEvent), RoiManager.java:301-340 — the two checkboxes.

        `source` is `"show all"` or `"labels"`, which is `e.getSource()==showAllCheckbox`
        made into an argument: the widgets are in `ui/` and the identity test cannot cross the
        seam, so the window says which of its two boxes moved.

        **`okToSet()` is `return false`** (`:343-346`), with its real body commented out in
        ij1 — *"!(IJ.isMacOSX()&&IJ.isJava18())"*. So the three arms that read it
        (`:304-305`, `:319-320`, `:332-335`) are dead in 1.54p on every platform, and
        `firstTime` (`:64`) is a field whose only readers are two of them. Transcribed as the
        constant it is, which is `line_width_adjuster.is_polygon_roi`'s shape.

        The `Recorder` lines (`:307-313`, `:326-331`) and the `recordShowAll` flag they gate
        are named absences.
        """
        if source == "show all":                                  # :303
            self.show_all_state = state
            self.show_all(SHOW_ALL if state else SHOW_NONE)       # :306
            if IJ.recording():                                    # :307-313
                from pyfiji.ij1 import recorder

                recorder.record("roiManager", "Show All" if state else "Show None")
            self._display()
            return                                                # :315
        if source == "labels":                                    # :317
            self.labels_state = state
            edit_state = state                                    # :321
            show_all_state = self.show_all_state                  # :322
            if not show_all_state and not edit_state:             # :323
                self.show_all(SHOW_NONE)                          # :324
            else:
                self.show_all(LABELS if edit_state else NO_LABELS)     # :326
                if IJ.recording():                                # :327-331
                    from pyfiji.ij1 import recorder

                    if edit_state:
                        recorder.record("roiManager", "Show All with labels")
                    elif show_all_state:
                        recorder.record("roiManager", "Show All without labels")
            self._display()
            return                                                # :338

    def value_changed(self, selected_indexes):
        """valueChanged(ListSelectionEvent), RoiManager.java:2838-2880 — a click on a list
        row.

        `getValueIsAdjusting()` (`:2839`) is Swing's *the user is still dragging*; Qt's
        `selectionChanged` fires once per settled selection, so there is nothing to filter and
        the window emits only the settled one.

        **Only a single selection restores anything** (`:2851`): select two rows and the image
        is untouched. `imageID` is written on that same arm, which is what lets
        `windowActivated` below notice that a different image has come forward.

        `Roi.setPreviousRoi` (`:2856`) is `roi.set_previous_roi`, which exists; it is what
        `Edit ▸ Selection ▸ Restore Selection` would read. `ResultsTable.selectRow`
        (`:2859`) is named absent — `ij1/results_table.py` has no selection at all, because
        the row highlight is `ij.text.TextPanel`'s and no row writes it.
        """
        self.selected = tuple(sorted(selected_indexes))
        if self.get_count() == 0:                                 # :2841
            return                                                # :2845
        if len(self.selected) == 0:                               # :2847
            self.image_id = 0                                     # :2848
            return                                                # :2849
        if WindowManager.current_image is not None:               # :2851
            if len(self.selected) == 1:                           # :2852
                imp = self.get_image()                            # :2853
                if imp is not None:                               # :2854
                    roi = imp.roi                                 # :2855
                    if roi is not None:                           # :2856
                        roi_module.set_previous_roi(roi)          # :2857
                self.restore(imp, self.selected[0], True)         # :2859
                self.image_id = imp.id if imp is not None else 0  # :2861

    def window_activated(self):
        """windowActivated(WindowEvent), RoiManager.java:2884-2892 — **it drops the overlay
        when a different image is in front.**

            if (imageID!=0 && imp.getID()!=imageID) {
                showAll(SHOW_NONE);
                if (okToSet()) showAllCheckbox.setState(false);
                deselect();
                imageID = 0;
            }

        `okToSet()` is false (see `item_state_changed`), so the checkbox keeps its state while
        the overlay goes — a manager whose *Show All* is ticked over image A, brought forward
        over image B, shows nothing and still reads ticked. That is ij1's and it is the kind
        of thing a transcription has to keep.

        `super.windowActivated(e)` (`:2885`) is `ui/plug_in_frame.PlugInFrame.window_activated`
        and is the window's; this is the override's body.
        """
        imp = WindowManager.current_image                         # :2886
        if imp is None:                                           # :2887
            return
        if self.image_id != 0 and imp.id != self.image_id:        # :2888
            self.show_all(SHOW_NONE)                              # :2889
            self.deselect()                                       # :2891
            self.image_id = 0                                     # :2892

    # -- the macro door, :2223-2394, :2543-2551 -----------------------------
    def run_command(self, cmd, name=_UNSET, line_width=_UNSET):
        """`runCommand(String)`, `runCommand(ImagePlus, String)`, `runCommand(String, String)`
        and `runCommand(String, String, double)`, `RoiManager.java:2223-2394` & `:2543-2551`.

        `macro = true` for the duration (`:2225`, `:2323`) is what makes `delete` skip its
        confirmation dialog; that is the field's whole purpose and `delete:561` is its one
        reader.
        """
        if not isinstance(cmd, str):                              # :2328-2333, (imp, cmd)
            WindowManager.set_temp_current_image(cmd)             # :2329
            try:
                return self.run_command(name)                     # :2330
            finally:
                WindowManager.set_temp_current_image(None)        # :2331

        if line_width is not _UNSET:                              # :2543-2551, (cmd, hex, lw)
            from pyfiji.ij1 import colors

            hex_color = None if name is _UNSET else name
            if hex_color is None and line_width == 1.0 and (
                    IJ.alt_key_down() and not macro.is_batch_mode()):
                self.add_roi_prompting(True)                      # :2545
            else:
                color = (colors.decode(hex_color, colors.CYAN)
                         if hex_color is not None else None)      # :2547
                self._add_roi(None, False, color,
                              int(round(line_width)))             # :2548
            return True                                           # :2550

        if name is not _UNSET:                                    # :2337-2394, (cmd, name)
            return self._run_command_two(cmd, name)

        cmd = cmd.lower()                                         # :2224
        self.macro = True                                         # :2225
        ok = True                                                 # :2226
        try:
            if cmd == "add":                                      # :2227
                # `:2228-2235` — `Interpreter.isBatchMode()` zeroes both modifiers, and both
                # are already false here.
                self.add(False, False)                            # :2234
            elif cmd == "add & draw":                             # :2237
                self.add_and_draw(False)                          # :2238
            elif cmd == "update":                                 # :2239
                self.update(True)                                 # :2240
            elif cmd == "update2":                                # :2241
                self.update(False)                                # :2242
            elif cmd == "delete":                                 # :2243
                self.delete(False)                                # :2244
            elif cmd == "measure":                                # :2245
                self.measure(self.get_image())                    # :2247
            elif cmd == "draw":                                   # :2257
                self.draw_or_fill(DRAW)                           # :2258
            elif cmd == "fill":                                   # :2259
                self.draw_or_fill(FILL)                           # :2260
            elif cmd == "label":                                  # :2261
                self.draw_or_fill(LABEL)                          # :2262
            elif cmd == "and":                                    # :2263
                self.and_()                                       # :2264
            elif cmd == "or" or cmd == "combine":                 # :2265
                self.combine()                                    # :2266
            elif cmd == "xor":                                    # :2267
                self.xor()                                        # :2268
            elif cmd == "split":                                  # :2269
                self.split()                                      # :2270
            elif cmd == "sort":                                   # :2271
                self.sort()                                       # :2272
            elif cmd.startswith("multi measure") or cmd.startswith("multi-measure"):  # :2273
                self.multi_measure(cmd)                           # :2274
            elif cmd == "multi plot":                             # :2275
                self.multi_plot()                                 # :2276
            elif cmd == "show all":                               # :2277
                if WindowManager.current_image is not None:       # :2278
                    self.show_all(SHOW_ALL)                       # :2279
                    self.show_all_state = True                    # :2280
                    self._display()
            elif cmd == "show none":                              # :2282
                if WindowManager.current_image is not None:       # :2283
                    self.show_all(SHOW_NONE)                      # :2284
                    self.show_all_state = False                   # :2285
                    self._display()
            elif cmd == "show all with labels":                   # :2287
                self.labels_state = True                          # :2288
                self.show_all(LABELS)                             # :2289
                self.show_all_state = True                        # :2290
                self._display()
                # `:2291` — `if (Interpreter.isBatchMode()) IJ.wait(250)` AWT repaint wait omitted.
            elif cmd == "show all without labels":                # :2292
                self.show_all_state = True                        # :2293
                self.labels_state = False                         # :2294
                self.show_all(NO_LABELS)                          # :2295
                self._display()
                # `:2296` — `if (Interpreter.isBatchMode()) IJ.wait(250)` AWT repaint wait omitted.
            # **`"all" in cmd` is greedy and the order above is what contains it**, which is
            # the one thing a reordering of this ladder would break silently: ij1 tests the
            # four `show all*` verbs *before* this arm, so `"show all"` reaches `:2277` and
            # not this one. A transcription that sorted the arms by what it had built would
            # turn `runCommand("show all")` into a deselect.
            elif cmd == "deselect" or "all" in cmd:               # :2297
                self.deselect()                                   # :2299
                # `:2300`'s `IJ.wait(50)` is a sleep around an AWT repaint and has no
                # counterpart; `:2298`'s `IJ.isMacOSX()` arm is ADR 0001's platform test.
            elif cmd == "reset":                                  # :2301
                self.reset()                                      # :2302
            elif cmd == "debug":                                  # :2303
                # `:2304-2306` are three commented-out lines in ij1 — the whole arm is
                # empty, so matching the verb and doing nothing *is* the transcription.
                pass
            elif cmd == "enable interrupts":                      # :2307
                self.ignore_interrupts = False                    # :2308
            elif cmd == "remove channel info":                    # :2309
                self.remove_positions(CHANNEL)                    # :2310
            elif cmd == "remove slice info":                      # :2311
                self.remove_positions(SLICE)                      # :2312
            elif cmd == "remove frame info":                      # :2313
                self.remove_positions(FRAME)                      # :2314
            elif cmd == "list":                                   # :2315
                self.list_rois()                                  # :2316
            elif cmd == "interpolate rois":                       # :2317
                self.interpolate_rois()                           # :2318
            else:
                ok = False                                        # :2321-2322
        finally:
            self.macro = False                                    # :2323
        return ok                                                 # :2324

    def _run_command_two(self, cmd, name):
        """`runCommand(String, String)`, `RoiManager.java:2337-2394`."""
        from pyfiji.ij1 import colors, opener, prefs

        cmd = cmd.lower()                                         # :2338
        self.macro = True                                         # :2339
        try:
            if cmd == "open":                                     # :2340
                return self.open(opener.make_full_path(name))     # :2341
            if cmd == "save":                                     # :2344
                if name is not None and name.endswith(".roi"):    # :2346
                    return self.save_one(self.get_indexes(), name)  # :2347
                return self._save_zip(name, False)                # :2349
            if cmd == "save selected":                            # :2351
                if name is not None and name.endswith(".roi"):    # :2352
                    return self.save_one(self.get_indexes(), name)  # :2353
                return self._save_zip(name, True)                 # :2355
            if cmd == "rename":                                   # :2356
                self.rename(name)                                 # :2357
                return True                                       # :2359
            if cmd == "set color":                                # :2360
                color = colors.decode(name, colors.CYAN)          # :2361
                self.set_properties(color, -1, None)              # :2362
                return True                                       # :2364
            if cmd == "set fill color":                           # :2365
                fill_color = colors.decode(name, colors.CYAN)     # :2366
                self.set_properties(None, -1, fill_color)         # :2367
                return True                                       # :2369
            if cmd == "set line width":                           # :2370
                lw_val = _parse_double(name, 0)                   # :2371
                line_width = 0 if lw_val != lw_val else int(lw_val)
                if line_width >= 0:                               # :2372
                    self.set_properties(None, line_width, None)   # :2373
                return True                                       # :2375
            if cmd == "associate":                                # :2376
                prefs.show_all_slice_only = (name == "true")      # :2377
                return True                                       # :2379
            if cmd == "centered":                                 # :2380
                global restore_centered
                restore_centered = (name == "true")               # :2381
                self.restore_centered = restore_centered
                return True                                       # :2383
            if cmd == "usenames":                                 # :2384
                prefs.use_names_as_labels = (name == "true")      # :2385
                if self.labels_state:                             # :2387
                    imp = WindowManager.current_image             # :2388
                    if imp is not None:                           # :2389
                        imp.draw()                                # :2389
                return True                                       # :2391
            return False                                          # :2393
        finally:
            self.macro = False

    def _record(self):
        """`record()`, `RoiManager.java:2809-2811`."""
        from pyfiji.ij1 import recorder

        return recorder.recording and self.allow_recording and not IJ.is_macro()

    def set_properties(self, color=None, line_width=-1, fill_color=None):
        """`setProperties(Color, int, Color)`, `RoiManager.java:1509-1643`."""
        from pyfiji.ij1 import (
            colors,
            image_roi,
            recorder,
            roi as roi_module,
            roi_decoder,
            text_roi,
        )
        from pyfiji.ij1.roi_properties import RoiProperties

        show_dialog = (color is None and line_width == -1
                       and fill_color is None)                    # :1510
        indexes = self.get_indexes()                              # :1511
        n = len(indexes)                                          # :1512
        if n == 0:                                                # :1513
            return
        rp_roi = None                                             # :1514
        rp_name = None                                            # :1515
        font = None                                               # :1516
        justification = text_roi.LEFT                             # :1517
        roi_text = None                                           # :1518
        opacity = -1.0                                            # :1519
        group = -1                                                # :1522
        position = -1                                             # :1523
        if show_dialog:                                           # :1524
            rp_roi = self.rois[indexes[0]]                        # :1526
            if n == 1:                                            # :1527
                fill_color = rp_roi.fill_color                    # :1528
                rp_name = rp_roi.name                             # :1529
            if rp_roi.stroke_color is None and rp_roi.fill_color is None:  # :1531
                rp_roi.stroke_color = roi_module.get_color()      # :1532
            rp_roi = rp_roi.clone()                               # :1533
            if n > 1:                                             # :1534
                rp_roi.name = f"range: {indexes[0] + 1}-{indexes[n - 1] + 1}"  # :1535
            rp_roi.set_fill_color(fill_color)                     # :1536
            rp = RoiProperties("Properties ", rp_roi)             # :1537
            if not rp.show_dialog():                              # :1538
                return                                            # :1539
            line_width = int(rp_roi.stroke_width)                 # :1541
            self.default_line_width = line_width                  # :1542
            color = rp_roi.stroke_color                           # :1543
            fill_color = rp_roi.fill_color                        # :1544
            group = rp_roi.group                                  # :1545
            position = rp_roi.position                            # :1546
            self.default_color = color                            # :1547
            if rp_roi.subtype == roi_decoder.SUBTYPE_TEXT:        # :1548
                font = rp_roi.text_font                           # :1549
                justification = rp_roi.justification              # :1550
                roi_text = rp_roi.text                            # :1551
            if image_roi.is_image_roi(rp_roi):                    # :1553
                opacity = image_roi.get_opacity(rp_roi)           # :1554
        imp = WindowManager.current_image                         # :1560
        if (n == self.get_count() and n > 1 and not IJ.is_macro()
                and imp is not None and imp.get_window() is not None):  # :1561
            from pyfiji.ij1.generic_dialog import GenericDialog

            gd = GenericDialog("ROI Manager")                     # :1562
            gd.add_message(f"Apply changes to all {n} selections?")  # :1563
            gd.show_dialog()                                      # :1564
            if gd.was_canceled:                                   # :1565
                return
        for idx in indexes:                                       # :1567
            entry = self.rois[idx]                                # :1568
            if entry is None:                                     # :1569
                continue
            if color is not None:                                 # :1570
                entry.stroke_color = color                        # :1571
            if line_width >= 0:                                   # :1572
                entry.set_stroke_width(line_width)                # :1573
            entry.set_fill_color(fill_color)                      # :1574
            if group >= 0:                                        # :1575
                entry.group = group                               # :1576
            if rp_roi is not None:                                # :1577
                if rp_roi.hyperstack_position:                    # :1579
                    entry.set_position(
                        rp_roi.channel, rp_roi.slice, rp_roi.frame)  # :1580
                else:
                    entry.set_position(rp_roi.position)           # :1582
            if entry.subtype == roi_decoder.SUBTYPE_TEXT and show_dialog:  # :1584
                if font is not None:                              # :1586
                    entry.text_font = font                        # :1587
                entry.justification = justification               # :1588
                if n == 1:                                        # :1589
                    entry.text = roi_text
                entry.anti_alias = rp_roi.anti_alias
                entry.angle = rp_roi.angle
            if image_roi.is_image_roi(entry) and opacity != -1.0:  # :1592
                image_roi.set_opacity(entry, opacity)             # :1593
        if (rp_roi is not None and rp_name is not None
                and rp_roi.name is not None
                and rp_roi.name != rp_name):                      # :1599
            self.rename(rp_roi.name)                              # :1600
        ic = imp.get_canvas() if imp is not None else None        # :1601
        roi = imp.roi if imp is not None else None                # :1602
        showing_all = (ic is not None
                       and ic.show_all_list is not None)          # :1603
        if roi is not None and (n == 1 or not showing_all):       # :1604
            if line_width >= 0:                                   # :1605
                roi.set_stroke_width(line_width)
            if color is not None:                                 # :1606
                roi.stroke_color = color
            if group >= 0:                                        # :1607
                roi.group = group
            if fill_color is not None:                            # :1608
                roi.set_fill_color(fill_color)
            if roi.subtype == roi_decoder.SUBTYPE_TEXT and show_dialog:  # :1609
                if font is not None:
                    roi.text_font = font                          # :1610
                roi.justification = justification                 # :1611
                roi.text = roi_text                               # :1612
                roi.anti_alias = rp_roi.anti_alias
                roi.angle = rp_roi.angle
            if image_roi.is_image_roi(roi) and opacity != -1.0:   # :1614
                image_roi.set_opacity(roi, opacity)               # :1615
        if line_width > 1 and not showing_all and roi is None:    # :1617
            self.show_all(SHOW_ALL)                               # :1618
        if imp is not None:                                       # :1621
            imp.draw()
        if self._record():                                        # :1622
            if group >= 0:                                        # :1623
                if recorder.script_mode():                        # :1624
                    recorder.record_call(f"rm.setGroup({group});")  # :1625
                else:                                             # :1626
                    recorder.record("RoiManager.setGroup", group)   # :1627
            if position >= 0:                                     # :1629
                if recorder.script_mode():                        # :1630
                    recorder.record_call(f"rm.setPosition({position});")  # :1631
                else:                                             # :1632
                    recorder.record("RoiManager.setPosition", position)   # :1633
            if fill_color is not None:                            # :1635
                recorder.record(
                    "roiManager", "Set Fill Color",
                    colors.color_to_string(fill_color),           # :1636
                )
            else:                                                 # :1637
                if group == 0:                                    # :1638
                    recorder.record(
                        "roiManager", "Set Color",
                        colors.color_to_string(
                            color if color is not None else colors.RED),  # :1639
                    )
                recorder.record("roiManager", "Set Line Width", int(line_width))  # :1640

    def add_particles(self):
        """`addParticles()`, `RoiManager.java:1796-1800`."""
        err = IJ.run_macro_file("ij.jar:AddParticles", None)      # :1797
        if err:                                                   # :1798
            self.error(err)                                       # :1799

    def specify(self):
        """`specify()`, `RoiManager.java:1820-1824`."""
        try:
            IJ.run("Specify...")                                  # :1821
        except Exception:                                         # :1822
            return
        self.run_command("add")                                   # :1823

    def help(self):
        """`help()`, `RoiManager.java:1899-1902`."""
        from pyfiji.ij1 import ij as ij_mod

        IJ.run("URL...", f"url={ij_mod.URL2}/docs/menus/analyze.html#manager")  # :1900-1901

    def labels(self):
        """`labels()`, `RoiManager.java:1904-1916`."""
        from pyfiji.ij1 import overlay_labels, prefs

        imp = WindowManager.current_image                         # :1905
        if imp is not None:                                       # :1906
            self.show_all_state = True                            # :1907
            self.labels_state = True                              # :1908
            self.show_all(LABELS)                                 # :1909
            self._display()
        try:
            IJ.run("Labels...")                                   # :1912
        except Exception:                                         # :1913
            pass
        default_overlay = overlay_labels.create_overlay()         # :1914
        prefs.use_names_as_labels = default_overlay.get_draw_names()  # :1915

    def options(self):
        """`options()`, `RoiManager.java:1918-1959`."""
        global restore_centered

        from pyfiji.ij1 import prefs, recorder
        from pyfiji.ij1.generic_dialog import GenericDialog

        gd = GenericDialog("Options")                             # :1920
        gd.add_checkbox('Associate "Show All" ROIs with slices',  # :1922
                        prefs.show_all_slice_only)
        gd.add_checkbox("Restore ROIs centered", restore_centered)  # :1923
        gd.add_checkbox("Use ROI names as labels",                # :1924
                        prefs.use_names_as_labels)
        gd.show_dialog()                                          # :1925
        if gd.was_canceled:                                       # :1926
            return                                                # :1929
        prefs.set(prefs.SHOW_ALL_SLICE_ONLY, gd.get_next_boolean())  # :1931
        restore_centered = gd.get_next_boolean()                  # :1932
        self.restore_centered = restore_centered
        prefs.use_names_as_labels = gd.get_next_boolean()         # :1933
        imp = WindowManager.current_image                         # :1934
        if imp is not None:                                       # :1935
            overlay = imp.overlay                                 # :1936
            if overlay is None:                                   # :1937
                ic = imp.get_canvas()                             # :1938
                if ic is not None:                                # :1939
                    overlay = ic.show_all_list                    # :1940
            if overlay is not None:                               # :1942
                overlay.draw_names(prefs.use_names_as_labels)     # :1943
                self._set_overlay(imp, overlay)                   # :1944
            else:
                imp.draw()                                        # :1946
        if self._record():                                        # :1948
            s_slice = str(prefs.show_all_slice_only).lower()
            s_cent = str(restore_centered).lower()
            s_names = str(prefs.use_names_as_labels).lower()
            if recorder.script_mode():                            # :1949-1952
                recorder.record_string(
                    f"Prefs.showAllSliceOnly = {s_slice};\n"
                    f"RoiManager.restoreCentered({s_cent});\n"
                    f"Prefs.useNamesAsLabels = {s_names};\n"
                )
            else:                                                 # :1953-1957
                recorder.record_string(
                    f"RoiManager.associateROIsWithSlices({s_slice});\n"
                    f"RoiManager.restoreCentered({s_cent});\n"
                    f"RoiManager.useNamesAsLabels({s_names});\n"
                )

    def scale(self, xscale=None, yscale=None, centered=None):
        """`scale()` (`RoiManager.java:2407-2425`) and `scale(double, double, boolean)` (`:2427-2435`)."""
        global _xscale, _yscale, _scale_centered

        if xscale is None and yscale is None:                     # :2407-2425
            from pyfiji.ij1 import recorder
            from pyfiji.ij1.generic_dialog import GenericDialog

            gd = GenericDialog("Scale")                           # :2408
            gd.add_numeric_field("X scale factor:", _xscale, 2, 4, "")  # :2409
            gd.add_numeric_field("Y scale factor:", _yscale, 2, 4, "")  # :2410
            gd.add_checkbox("Centered", _scale_centered)          # :2411
            gd.show_dialog()                                      # :2412
            if gd.was_canceled:                                   # :2413
                return                                            # :2414
            _xscale = gd.get_next_number()                        # :2415
            _yscale = gd.get_next_number()                        # :2416
            _scale_centered = gd.get_next_boolean()               # :2417
            self.scale(_xscale, _yscale, _scale_centered)         # :2418
            if self._record():                                    # :2419
                s_cent = str(_scale_centered).lower()
                if recorder.script_mode():
                    recorder.record_call(
                        f"rm.scale({_xscale}, {_yscale}, {s_cent});"
                    )                                             # :2421
                else:
                    recorder.record_string(
                        f"RoiManager.scale({_xscale}, {_yscale}, {s_cent});\n"
                    )                                             # :2423
            return
        from pyfiji.ij1 import roi_scaler

        xs = _xscale if xscale is None else float(xscale)
        ys = _yscale if yscale is None else float(yscale)
        cent = _scale_centered if centered is None else bool(centered)
        indexes = self.get_indexes()                              # :2428
        for idx in indexes:                                       # :2429
            roi = self.rois[idx]                                  # :2430
            roi2 = roi_scaler.scale(roi, xs, ys, cent)            # :2431
            self.rois[idx] = roi2                                 # :2432
        self.update_show_all()                                    # :2434

    def rotate(self, angle=None, xcenter=None, ycenter=None):
        """`rotate()` (`:2437-2469`), `rotate(double)` (`:2471-2473`), `rotate(double, double, double)` (`:2475-2489`)."""
        global _angle
        import math

        if angle is None:                                         # :2437-2469
            from pyfiji.ij1 import recorder
            from pyfiji.ij1.generic_dialog import GenericDialog

            xc = float("nan")                                     # :2438
            yc = float("nan")                                     # :2439
            gd = GenericDialog("Rotate")                          # :2440
            gd.add_numeric_field("Angle:", _angle, 2, 5, "degrees")  # :2441
            gd.add_checkbox("Rotate around image center", False)  # :2442
            gd.show_dialog()                                      # :2443
            if gd.was_canceled:                                   # :2444
                return                                            # :2445
            _angle = gd.get_next_number()                         # :2446
            if _angle == 0.0:                                     # :2447
                return                                            # :2448
            around_img = gd.get_next_boolean()                    # :2449
            imp = WindowManager.current_image                     # :2450
            if imp is not None and around_img:                    # :2451
                xc = imp.width / 2.0                              # :2452
                yc = imp.height / 2.0                             # :2453
            self.rotate(_angle, xc, yc)                           # :2455
            if self._record():                                    # :2456
                if recorder.script_mode():
                    if math.isnan(xc):
                        recorder.record_call(f"rm.rotate({_angle});")
                    else:
                        recorder.record_call(
                            f"rm.rotate({_angle}, {xc}, {yc});"
                        )
                else:
                    if math.isnan(xc):
                        recorder.record_string(f"RoiManager.rotate({_angle});\n")
                    else:
                        recorder.record_string(
                            f"RoiManager.rotate({_angle}, {xc}, {yc});\n"
                        )
            return
        from pyfiji.ij1 import roi_rotator

        ang = float(angle)
        xc = float("nan") if xcenter is None else float(xcenter)
        yc = float("nan") if ycenter is None else float(ycenter)
        use_roi_center = math.isnan(xc) or math.isnan(yc)         # :2476
        indexes = self.get_indexes()                              # :2477
        for idx in indexes:                                       # :2478
            roi = self.rois[idx]                                  # :2479
            if use_roi_center:                                    # :2480
                r_xc, r_yc = roi.get_rotation_center()            # :2481-2483
            else:
                r_xc, r_yc = xc, yc
            roi2 = roi_rotator.rotate(roi, ang, r_xc, r_yc)       # :2485
            if roi2 is not None:
                self.rois[idx] = roi2                             # :2486
        self.update_show_all()                                    # :2488

    def translate(self, dx=None, dy=None):
        """`translate()` (`RoiManager.java:2491-2507`) and `translate(double, double)` (`:2509-2517`)."""
        if dx is None and dy is None:                             # :2491-2507
            from pyfiji.ij1 import recorder
            from pyfiji.ij1.generic_dialog import GenericDialog

            gd = GenericDialog("Translate")                       # :2492
            gd.add_numeric_field("X offset (pixels): ", self.translate_x, 0)  # :2493
            gd.add_numeric_field("Y offset (pixels): ", self.translate_y, 0)  # :2494
            gd.show_dialog()                                      # :2495
            if gd.was_canceled:                                   # :2496
                return                                            # :2497
            self.translate_x = gd.get_next_number()               # :2498
            self.translate_y = gd.get_next_number()               # :2499
            self.translate(self.translate_x, self.translate_y)    # :2500
            if self._record():                                    # :2501
                if recorder.script_mode():
                    recorder.record_call(
                        f"rm.translate({self.translate_x}, {self.translate_y});"
                    )
                else:
                    recorder.record(
                        "RoiManager.translate",
                        int(self.translate_x), int(self.translate_y),
                    )
            return
        rois = self.get_selected_rois_as_array()                  # :2511
        for i in range(len(rois)):                                # :2512
            rois[i].translate(dx, dy)                             # :2513
        imp = WindowManager.current_image                         # :2514
        if imp is not None:                                       # :2515
            imp.draw()                                            # :2516

    def multi_crop(self, directory: str | None = None, options: str = ""):
        """`multiCrop()` (`:1338-1378`) and `multiCrop(String, String)` (`RoiManager.java:1380-1421`)."""
        import os

        import numpy as np

        from pyfiji.ij1 import (
            ij as ij_module,
            image_stack,
            overlay as overlay_module,
        )

        if directory is None:                                     # :1338-1378
            from pyfiji.ij1 import prefs, recorder
            from pyfiji.ij1.generic_dialog import GenericDialog

            imp = self.get_image()                                # :1339
            if imp is None:                                       # :1340
                return                                            # :1341
            indexes = self.get_indexes()                          # :1342
            n = len(indexes)                                      # :1343
            default_dir = ij_module.get_directory("downloads") or ""
            directory_val = prefs.get_string(MULTI_CROP_DIR) or (default_dir + "stack/")  # :1344
            formats = ["tif", "png", "jpg"]                       # :1345
            gd = GenericDialog("Multi Crop")                      # :1346
            gd.set_insets(5, 0, 0)                                # :1347
            gd.add_directory_field("Dir:", directory_val)         # :1348
            gd.set_insets(2, 70, 10)                              # :1349
            gd.add_message("drag and drop target")                # :1350
            gd.add_choice("Format:", formats,                     # :1351
                          formats[self.multi_crop_format_index])
            gd.add_checkbox(f"Show {n} cropped images:", self.multi_crop_show)  # :1352
            gd.add_checkbox(f"Save {n} cropped images:", self.multi_crop_save)  # :1353
            gd.show_dialog()                                      # :1354
            if gd.was_canceled:                                   # :1355
                return                                            # :1356
            directory_val = ij_module.add_separator(gd.get_next_string())  # :1357-1358
            prefs.set_string(MULTI_CROP_DIR, directory_val)       # :1359
            self.multi_crop_format_index = gd.get_next_choice_index()  # :1360
            fmt = formats[self.multi_crop_format_index]           # :1361
            self.multi_crop_show = gd.get_next_boolean()          # :1362
            self.multi_crop_save = gd.get_next_boolean()          # :1363
            opts = ""                                             # :1364
            if self.multi_crop_show:                              # :1365
                opts += " show"
            if self.multi_crop_save:                              # :1366-1368
                opts += f" save {fmt}"
            if self._record():                                    # :1370
                fixed = recorder.fix_path(directory_val)          # :1371
                if recorder.script_mode():
                    recorder.record_call(f'rm.multiCrop("{fixed}", "{opts}");')
                else:
                    recorder.record("RoiManager.multiCrop", fixed, opts)
            self.multi_crop(directory_val, opts)                  # :1377
            return

        imp = self.get_image()                                    # :1381
        if imp is None:                                           # :1382-1383
            return
        roi_orig = imp.roi                                        # :1384
        rois = self.get_selected_rois_as_array()                  # :1385
        # `ImagePlus.crop(Roi[], "slice")`, `ImagePlus.java:2593-2621`
        images = []
        n_rois = len(rois)
        for i in range(n_rois):
            crop_roi = rois[i]
            name = crop_roi.name
            if imp.stack_size() > 1:
                pos = crop_roi.position
                if 1 <= pos <= imp.stack_size():
                    imp.set_slice(pos)
            imp.set_roi(crop_roi)
            cropped = imp.crop()
            if crop_roi.type != roi_module.RECTANGLE:
                crop_roi2 = crop_roi.clone()
                crop_roi2.set_location(0, 0)
                cropped.set_roi(crop_roi2)
            name2 = f"{i + 1:03d}_{imp.title}"
            cropped.set_title(name if name is not None else name2)
            cropped.set_overlay(None)
            images.append(cropped)
        if options is None:                                       # :1387
            options = ""
        if "show" in options:                                     # :1388
            if images:
                w = max(im.width for im in images)                # ImageStack.java:664-669
                h = max(im.height for im in images)
                first = images[0]
                first_plane = first.plane()
                planes = []
                for im in images:
                    p = im.plane()
                    if p.shape != (h, w):
                        padded = np.zeros((h, w), dtype=first_plane.dtype)
                        ph, pw = p.shape[:2]
                        padded[:ph, :pw] = p
                        p = padded
                    planes.append(p)
                cm = first.color_model
                lo, hi = first.processor().range()
                stack = image_stack.Stack(
                    w, h, first.image_type, planes, lo, hi,
                    None if cm is None else cm.palette,
                )
                if first.bit_depth() in (16, 32):                 # ImageStack.java:675-679
                    stack.dmin, stack.dmax = image_stack.DOUBLE_MAX, 0.0
                img_stack = image_stack.image_of(
                    "CROPPED_" + self.get_title(), stack)         # :1390
                ov = overlay_module.Overlay.create_stack_overlay(rois)  # :1391
                img_stack.set_overlay(ov)                         # :1392
                img_stack.show()                                  # :1393
            if roi_orig is None:                                  # :1394-1395
                imp.delete_roi()
        if "save" in options:                                     # :1397
            fmt = "tif"                                           # :1398
            if "png" in options:                                  # :1399
                fmt = "png"
            if "jpg" in options:                                  # :1400
                fmt = "jpg"
            out_dir = "" if directory is None else os.fspath(directory)
            if out_dir:
                out_dir = ij_module.add_separator(out_dir)
                os.makedirs(out_dir, exist_ok=True)
            for i, im in enumerate(images):                       # :1401
                bx, by, _bw, _bh = rois[i].bounds_rect()          # :1402
                title = f"{_pad_zeros(bx, 4)}-{_pad_zeros(by, 4)}"  # :1403
                path = f"{out_dir}{title}.{fmt}"                  # :1404
                IJ.save_as(im, fmt, path)                         # :1405

    # -- the frame's two overrides, :2041-2054 and :2660-2683 --------------
    def get_image(self):
        """getImage(), RoiManager.java:2041-2049 — `WindowManager.getCurrentImage()` **with a
        dialog**.

            if (imp==null) { error("There are no images open."); return null; }
            else return imp;

        The error is why `_add_roi` picks between this and the bare `WindowManager` read on
        its first statement; see that method.
        """
        imp = WindowManager.current_image                         # :2042
        if imp is None:                                           # :2043
            self.error("There are no images open.")               # :2044
            return None                                           # :2045
        return imp                                                # :2047

    def error(self, msg):
        """error(String), RoiManager.java:2050-2054 — `new MessageDialog(this, "ROI Manager",
        msg)`, `Macro.abort()`, `return false`.

        **Routed through `IJ.error` and that is a declared divergence**, in two places. ij1
        constructs the dialog directly with *this window* as its parent where `IJ.error` uses
        the main window, and `IJ.error` also writes `lastErrorMessage` where a bare
        `MessageDialog` does not. The first is invisible to every channel this tree grades;
        the second is visible to `IJ.get_error_message()`, and it is taken on purpose, because
        the alternative is a second spelling of *a message the user has to dismiss* and #92's
        whole finding is that PyFiji records those on one channel rather than drawing them.

        No path reached by any of this row's three cells comes through here — the three
        callers are `delete` on an empty manager, `_add_roi` with no selection and
        `get_image` with no image.
        """
        IJ.error("ROI Manager", msg)                              # :2051
        macro.abort()                                             # :2052
        return False                                              # :2053

    def close(self):
        """close(), RoiManager.java:2660-2683 — ij1's own *"Overrides PlugInFrame.close()"*.

        `super.close()` is the window's, so what is here is the five statements after it. Two
        of them are named absences — `resetMultiMeasureResults` (`:2663`, two statics
        `ij1/analyzer.py:148-149` already names) and `Prefs.saveLocation` (`:2664`, which
        is `line_width_adjuster.LOC_KEY`'s reading) — and the third is the early return
        that makes the rest of the method unreachable for most closes.

        `Prefs.saveLocation` itself exists as of
        [#657](https://github.com/aseeber/PyFiji/issues/657); this sentence used to say
        *"`ij1/prefs.py` has no location family at all"* and now names the call rather
        than the function, on ADR 0022's clause that each geometry key arrives with the
        window that writes it.

        **The guard (`:2665-2666`)**: with *Show All* unticked, or under a macro, the method
        returns four statements in. When displayed ROIs remain, the arm below prompts whether
        to discard or save them as an overlay (`GenericDialog` with `Discard` OK and
        `Save as Overlay` Cancel, `:2672-2680`).
        """
        global instance

        instance = None                                           # :2662
        if not self.show_all_state or IJ.macro_running():         # :2665
            return                                                # :2666
        n = self.get_count()                                      # :2667
        imp = WindowManager.current_image                         # :2668
        if imp is None or (imp.get_canvas() is not None
                           and imp.get_canvas().show_all_list is None):   # :2669
            return                                                # :2670
        if n > 0:                                                 # :2671
            from pyfiji.ij1.generic_dialog import GenericDialog

            gd = GenericDialog("ROI Manager")                     # :2672
            gd.add_message(f"Save the {n} displayed ROIs as an overlay?")  # :2673
            gd.set_ok_label("Discard")                            # :2674
            gd.set_cancel_label("Save as Overlay")                # :2675
            gd.show_dialog()                                      # :2676
            if gd.was_canceled:                                   # :2677
                self.move_rois_to_overlay(imp)                    # :2678
            else:                                                 # :2679
                self._remove_overlay(imp)                         # :2680
        else:
            imp.draw()                                            # :2682

    def __repr__(self) -> str:
        """Concise Python representation."""
        return f"<RoiManager count={len(self.rois)}>"


def _pad_zeros(n: int, digits: int) -> str:
    """`IJ.pad(int, int)` — zero-pad `n` on the left to at least `digits` characters."""
    s = str(int(n))
    if len(s) < digits:
        return "0" * (digits - len(s)) + s
    return s


def multi_measure(imp, rois, append_results=False):
    """`multiMeasure(ImagePlus, Roi[], boolean)`, `RoiManager.java:1209-1250`."""
    from pyfiji.ij1 import (
        analyzer as analyzer_module,
        measurements as measurements_module,
        results_table,
    )

    n_slices = imp.stack_size()                                   # :1210
    if not _measure_all:                                          # :1211
        n_slices = 1                                              # :1212
    a_sys = analyzer_module.Analyzer(imp)                         # :1213
    rt_sys = analyzer_module.get_results_table()                  # :1214
    rt_multi = results_table.ResultsTable()                       # :1215
    rt_multi.show_row_numbers(True)                               # :1216
    if append_results and _mm_results is not None:                # :1217
        rt_multi = _mm_results                                    # :1218
    rt_sys.reset()                                                # :1219
    current_slice = imp.current_slice                             # :1220
    for slice_idx in range(1, n_slices + 1):                      # :1221
        slice_use = current_slice if n_slices == 1 else slice_idx  # :1222-1223
        imp.set_slice(slice_use)                                  # :1224
        rt_multi.increment_counter()                              # :1225
        if (analyzer_module.get_measurements()
                & measurements_module.LABELS) != 0:               # :1226
            rt_multi.add_label("Label", imp.title)                # :1227
        roi_index = 0                                             # :1228
        for roi_item in rois:                                     # :1229
            imp.set_roi(roi_item)                                 # :1230
            roi_index += 1                                        # :1231
            a_sys.measure()                                       # :1232
            for j in range(rt_sys.get_last_column() + 1):         # :1233
                col = rt_sys.get_column(j)                        # :1234
                head = rt_sys.get_column_heading(j)               # :1235
                suffix = str(roi_index)                           # :1236
                roi = imp.roi                                     # :1237
                if roi is not None:                               # :1238
                    name = roi.name                               # :1239
                    if (name is not None and len(name) > 0
                            and (len(name) < 9
                                 or not name[0].isdigit())):      # :1240
                        suffix = f"({name})"                      # :1241
                if head is not None and col is not None and head != "Slice":  # :1243
                    rt_multi.add_value(
                        head + suffix,
                        rt_sys.get_value_as_double(
                            j, rt_sys.get_counter() - 1))         # :1244
        if n_slices > 1:                                          # :1247
            IJ.show_progress_index(slice_idx, n_slices)           # :1247
    return rt_multi                                               # :1249


#: `runCommand`'s verbs that exist in ij1's ladder and not here, `verb -> sentence`.
#: Empty as of B30-4 when `and`, `or`, `combine`, and `xor` landed.
_RUN_COMMAND_LADDER = {}


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:362`'s `tools05`. `MENU_ROWS` and not
#: `MENU_GAPS` as of [#537](https://github.com/aseeber/PyFiji/issues/537).
#:
#: **No `BUILT_LABELS`**, which `executer.ROW_DECLARATIONS` requires only of a module whose
#: `MENU_ROWS` holds more than one label: this one holds one and a click runs it.
#:
#: `ij1/overlay_commands.py` holds `From ROI Manager` and `To ROI Manager`, which are this
#: class's other two rows and are declared over there because that is the class a click on
#: them enters. Three labels, two tables, one window.
MENU_ROWS = {
    "ROI Manager...": "",                             # IJ_Props.txt:362 tools05
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = RoiManager
