"""TRANSCRIPTION — ij/plugin/frame/SyncWindows.java, `Analyze ▸ Tools ▸ Synchronize Windows`.

1,208 lines, one row, and **the refusal is at statement one** for `memory_monitor`'s and
`line_width_adjuster`'s reason: this class's `run` is its constructor and the constructor
opens `super(s)`, a `ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-24`). So
[#329](https://github.com/aseeber/PyFiji/issues/329) files the row under **a non-image
top-level window** and adds no vocabulary. Findings:
`docs/wayfinder/analyze-tools-rows.md`.

    Analyze ▸ Tools ▸ Synchronize Windows    ij.plugin.frame.SyncWindows   IJ_Props.txt:365
                                                                           tools08

**This is the one row of the three whose window title is its own label.** `:87-89`'s no-argument
constructor is `this("Synchronize Windows")` and the string it hands down is the label
`Menus` draws, where `Fitter` opens `Curve Fitter` under `Curve Fitting...` and `RoiManager`
opens `ROI Manager` under `ROI Manager...`. So `command-effects.tsv:373`'s
`wins=Results|Synchronize Windows` is the only one of this submenu's three cells where the
name in `wins` is the name that was clicked, and a reader taking `wins` for *the row's own
name appeared* would be right once in three.

WHAT THE COMMITTED CELL SAYS
============================
`command-effects.tsv:373` records `wins=Results|Synchronize Windows` on both specimens, `OK`,
99 ms and 82 ms, and **nothing else**. Same shape as `Curve Fitting...` (`:369`) and
`Line Width... ` (`:162`); one key fewer than `ROI Manager...` (`:370`), whose `roiman` term is
written by a static assignment rather than by a window.

No preference either, and here that is a fact about the class rather than about the sweep:
this window remembers where it was put in a **`static Point`** (`:82`, written at `close:1022`,
read at `:105-108`), not in `IJ_Prefs.txt`. So its position survives a second click and dies
with the JVM — between `fitter`, which remembers nowhere and re-centres every time, and
`roi_manager`, whose `manager.loc` is in the team's committed `IJ_Prefs.txt`.

THE ROW WITH SIX CHECKBOXES AND NO FORK SITE
============================================
`macro-fork.tsv:373` reads `verdict=no fork site` and an empty `sites` column — the only one of
this submenu's three rows with none, where `ROI Manager...` has the file's largest count at 18.

That is worth reading rather than passing over, because this window has **six** checkboxes and
five of them open ticked: *Sync cursor* (`:707`), *Sync z-slices* (`:712`), *Sync channels*
(`:719`), *Sync t-frames* (`:724`) and *Image coordinates* (`:729`) are `true`, and *Image
scaling* (`:735`) is `false`, all six built inside `buildControlPanel`.
`macro_fork`'s `checkbox` family matches `.addCheckbox(` —
`ij.gui.GenericDialog`'s call, whose `getNextBoolean` discards the widget's state under macro
options — and every one of these is a `java.awt.Checkbox` constructed straight into a `Panel`.
A frame's checkbox is not a dialog's: nothing reads it through an options string, so the arm
[#370](https://github.com/aseeber/PyFiji/issues/370) found inverting a shipped default cannot
arise here. **The row with the most visible checkboxes in this submenu is the row with no fork
at all**, and the two facts have the same cause.

WHAT IS NOT TRANSCRIBED
=======================
Everything, and it is all below `super`. In the constructor's order: `ijInstance =
IJ.getInstance()` (`:93`), the `instance` singleton and `WindowManager.toFront` (`:94-97`),
`instance = this` (`:98`), `controlPanel()` and its `add` (`:99-100`), `GUI.scale`/`pack`/
`setResizable(false)`/`IJ.register` (`:101-104`), the static-`Point` location branch
(`:105-108`), `updateWindowList()` (`:109`), `WindowManager.addWindow` (`:110`),
`ImagePlus.addImageListener(this)` (`:111`), `Executer.addCommandListener(this)` (`:112`) and
`show()` (`:113`).

**Two of those are global listener registries, and PyFiji has both** as of
[#538](https://github.com/aseeber/PyFiji/issues/538) — `image_plus.add_image_listener` and
`executer.add_command_listener`, with eleven of ij1's thirty-eight firing sites behind them.
They were named here and **not** in the refusal below, for
`memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — one sentence names one mechanism — and
because naming them would have been the wrong call: both are `:111-112`, nineteen statements
below where the click stops, and a row names what it reaches first. That judgement is now
testable rather than argued, because the thing it declined to name has been built and this
row has not moved. The window is still what is in front of it.

Then the class, which is a cursor and slice broadcaster. Method extents below are the brace
walk's, not an eye's — `tools/macro_fork.py`'s `_method_spans` over the pinned file:

* `controlPanel` is three statements (`:634-642`) and hands the work to `buildWindowList`
  (`:646-697`) and `buildControlPanel` (`:700-755`) — the multi-select `java.awt.List` of open
  image windows, the six checkboxes above, and *Synchronize All* / *Unsynchronize All*
  (`:743`, `:749`).
* `mouseMoved` (`:225-274`), `mouseDragged` (`:278-327`), `mouseEntered` (`:376-409`) and
  `mouseExited` (`:414-451`) — the propagation itself, which converts a point through each
  synced window's `ImageCanvas` magnification and `srcRect`.
* `drawSyncCursor` (`:883-900`) and `setCursor` (`:902-924`) — a red, width-2, non-scalable
  `ij.gui.Roi` drawn into each synced image's overlay and tagged so it can be swept out again.
* `displayChanged` (`:153-214`) and the three statics `setC` (`:116-122`), `setZ` (`:124-130`)
  and `setT` (`:132-138`) — the entry ij1's own stack windows call into, which is why
  `ui/stack_window.py:42-43` already names this class as one of the two behaviours its port
  leaves out.
* `imageOpened` (`:619-621`), `imageClosed` (`:624-626`), `imageUpdated` (`:628-629`) and
  `commandExecuting` (`:1029-1060`) — the two registries' callbacks, the last of which rewrites
  `In [+]` and `Out [-]` so a zoom stays synchronised.

`SyncWindows` implements **seven** listener interfaces (`:33-35`) against `Fitter`'s five and
`RoiManager`'s six, and is the shortest of this submenu's three refusals to state.

ONE FIELD IS ASSIGNED ON THE PATH THAT RETURNS
==============================================
`ijInstance` is `protected final ImageJ` (`:66`) and `:93` assigns it **above** the
`instance!=null` early return — so the branch that raises an existing window still fills the
final field of the object it is about to abandon, and that object is then unreachable with a
live reference to the `ImageJ` frame. Java requires a definite assignment before the
constructor ends and this is where it is paid. Nothing observable follows from it; it is
recorded because the same guard in `RoiManager.java:89-92` and `LineWidthAdjuster.java:31-34`
returns before any field is written, and a reader comparing the three would otherwise read
this one as a copy of the others.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `:88`'s `this("Synchronize Windows")`, handed to `super(s)` at `:92`. **The one window
#: title in this submenu that is also its row's label** — see the module docstring, and
#: `fitter.WINDOW_TITLE` and `roi_manager.WINDOW_TITLE` for the two where it is not.
WINDOW_TITLE = "Synchronize Windows"

#: `:707-735`, the six checkboxes of the control panel in construction order, with the state
#: each opens in. Five ticked and one clear, and none of them is an `ij.gui.GenericDialog`
#: widget — which is why `macro-fork.tsv:373` reads `no fork site` for the row with the most
#: checkboxes of the three. Declared for `line_width_adjuster.SLIDER_RANGE`'s reason: a later
#: reader finding them absent would have to guess whether that was a reading or an oversight.
CONTROL_CHECKBOXES = (
    ("Sync cursor", True),          # :707
    ("Sync z-slices", True),        # :712
    ("Sync channels", True),        # :719
    ("Sync t-frames", True),        # :724
    ("Image coordinates", True),    # :729
    ("Image scaling", False),       # :735
)

#: `:743`, `:749`, the two buttons beneath the list.
CONTROL_BUTTONS = ("Synchronize All", "Unsynchronize All")

#: `:77-79`, `RSZ`, `SZ` and `SCALE` — the cursor box's size in screen pixels, its half, and
#: the clipping factor. ij1 calls them *"control size of cursor box and clipping region. These
#: could be changed to tune performance."*, which makes them the one triple in this class that
#: is a rendering choice rather than a reading of anything.
CURSOR_BOX = 16
CURSOR_HALF = 8
CURSOR_SCALE = 3

#: The mechanism this row waits on, at statement one. One sentence naming one mechanism,
#: `line_width_adjuster.NOT_TRANSCRIBED_SENTENCE`'s rule — the two listener registries, the
#: cross-hair overlay and the coordinate translation are named in this module's docstring and
#: not in the refusal.
NOT_TRANSCRIBED_SENTENCE = (
    "a non-image top-level window for ij.plugin.frame.PlugInFrame, which this class's "
    "constructor is (SyncWindows.java:92, super(s)) — and the whole class is below that "
    "statement: a multi-select java.awt.List of the open image windows, six Checkboxes and "
    "two Buttons (:634-758), shown at :113, whose mouse and display handlers broadcast a "
    "cursor position and a slice index to every window ticked in that list")


class SyncWindows:
    """SyncWindows, SyncWindows.java:33-1062. A `PlugInFrame`, one row, and the only class in
    `Analyze ▸ Tools` whose window is named exactly what the menu row is.

    **One of four classes in the file.** `SyncWindows.java` also declares the
    `DisplayChangeListener` interface (`:1069-1071`), `DisplayChangeEvent` (`:1081-1119`) and
    `IJEventMulticaster` (`:1172-1208`), none of which backs a row. That is the shape
    [#301](https://github.com/aseeber/PyFiji/issues/301) taught `mechanism_reach.Tree` to read
    — one class per path answered `None` for a sibling declared beside its neighbour — so the
    range above is the class's extent and not the file's.
    """

    def run(self, arg):
        """The constructor, SyncWindows.java:87-114, entered as `Executer` enters it.

        **Two constructors and the click takes the pair.** `IJ.runPlugIn` instantiates through
        the no-argument one (`:87-89`), whose whole body is `this("Synchronize Windows")`, and
        the string constructor (`:91-114`) is where `super(s)` is. So the stopping statement is
        one hop below the entry rather than at it, which is the only one of this submenu's
        three rows where that is true.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s reason:
        the door `executer` opens, and a refusal inside an object's initialisation is one a
        caller cannot catch as a row's answer.

        **The raise is here and there is no `_refuse` helper**, which is
        [#301](https://github.com/aseeber/PyFiji/issues/301)'s finding applied rather than
        `memory_monitor`'s shape copied: `claim_audit.refusing_functions` grades a whole `def`,
        so a `run` whose body is a *call* reads as a transcription and `mechanism_reach`'s
        `sealed` walk seals on it.
        """
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")   # :88, :92


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:365`'s `tools08`, and the only one of this
#: ticket's three with no ellipsis, because the row opens a window rather than asking anything.
#:
#: **`Analyze ▸ Tools` also holds a `Sync Windows` two rows below this one**, and it is a
#: different thing: a Fiji plugin class (`Sync_Windows`, no package) rather than ij1's, so
#: `command_survey.kind_of` files it outside the population this ticket owns. Two rows, two
#: classes, similar names, and the one keeping them apart is the full word.
#:
#: **No `MENU_ROWS` and no `MENU_COMMAND`**: `executer._register_module` reads that as a module
#: which registers a refusal and no command.
MENU_GAPS = {
    "Synchronize Windows": NOT_TRANSCRIBED_SENTENCE,     # IJ_Props.txt:365 tools08
}
