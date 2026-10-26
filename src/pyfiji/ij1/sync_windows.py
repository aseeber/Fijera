"""TRANSCRIPTION — ij/plugin/frame/SyncWindows.java, `Analyze ▸ Tools ▸ Synchronize Windows`.

1,208 lines, one row, and until [#547](https://github.com/aseeber/PyFiji/issues/547) the
refusal was at **statement one**: this class's `run` is its constructor and the constructor
opens `super(s)`, a `ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-24`), so
[#329](https://github.com/aseeber/PyFiji/issues/329) filed the row under *a non-image
top-level window* and added no vocabulary. #406 built that frame, #537 built the sibling row
one line above it in the same submenu, and #538 built the two global listener registries this
class's constructor subscribes to — so what was left was the window and the broadcast.
Findings: `docs/wayfinder/analyze-tools-rows.md`.

    Analyze ▸ Tools ▸ Synchronize Windows    ij.plugin.frame.SyncWindows   IJ_Props.txt:365
                                                                           tools08

**This is the one row of the three whose window title is its own label.** `:87-89`'s
no-argument constructor is `this("Synchronize Windows")` and the string it hands down is the
label `Menus` draws, where `Fitter` opens `Curve Fitter` under `Curve Fitting...` and
`RoiManager` opens `ROI Manager` under `ROI Manager...`. So `command-effects.tsv:373`'s
`wins=Results|Synchronize Windows` is the only one of this submenu's three cells where the
name in `wins` is the name that was clicked, and a reader taking `wins` for *the row's own
name appeared* would be right once in three.

WHAT THE COMMITTED CELL SAYS
============================
`command-effects.tsv:373` records `wins=Results|Synchronize Windows` on both specimens, `OK`,
99 ms and 82 ms, and **nothing else**. Same shape as `Curve Fitting...` (`:369`) and
`Line Width... ` (`:162`); one key fewer than `ROI Manager...` (`:370`), whose `roiman` term is
written by a static assignment rather than by a window. `tests/test_sync_windows.py` drives
the label through `executer.run` and asserts that cell's `wins` term — one window appears, it
is named `Synchronize Windows`, and the two-image entry state is otherwise untouched.

No preference either, and here that is a fact about the class rather than about the sweep:
this window remembers where it was put in a **`static Point`** (`:82`, written at `close:1022`,
read at `:105-108`), not in `IJ_Prefs.txt`. So its position survives a second click and dies
with the JVM — between `fitter`, which remembers nowhere and re-centres every time, and
`roi_manager`, whose `manager.loc` is in the team's committed `IJ_Prefs.txt`.

**AND IT IS THE ONE WINDOW IN THIS PORT THAT NEVER CENTRES.** `:105-108` is

    if (location==null) location = getLocation();
    else                setLocation(location);

with no `GUI.centerOnImageJScreen` in either arm, where `Channels.java:124-128` — the same
two-arm `static Point` shape, and the file `ui/sync_windows._place` is modelled on — centres
in its null arm and this one *records* instead. So the first open lands wherever the window
manager put the frame and every later open lands there again. Worth stating because the two
code shapes are a line apart and differ by a whole behaviour, and because a reader who
assumed the `Channels` arm would look for a centring call that was never in the file.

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

WHAT LANDED, AND THE ONE REGISTRY THAT DECIDED IT
=================================================
The constructor, in its own order: `ijInstance = IJ.getInstance()` (`:93`), the `instance`
singleton and `WindowManager.toFront` (`:94-97`), `instance = this` (`:98`), `controlPanel()`
and its `add` (`:99-100`), `GUI.scale`/`pack`/`setResizable(false)`/`IJ.register` (`:101-104`),
the static-`Point` location branch (`:105-108`), `updateWindowList()` (`:109`),
`WindowManager.addWindow` (`:110`), `ImagePlus.addImageListener(this)` (`:111`),
`Executer.addCommandListener(this)` (`:112`) and `show()` (`:113`). All of it is built —
the widget half in `ui/sync_windows.SyncWindowsWindow.__init__`, the door in `SyncWindows.run`
below.

**The two registries at `:111-112` are what make the window a live thing rather than a
picture**, and the earlier refusal declined to name them on purpose. Its note read: *"they were
named here and not in the refusal, for `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — one
sentence names one mechanism — and because naming them would have been the wrong call: both are
`:111-112`, nineteen statements below where the click stops, and a row names what it reaches
first."* That judgement is now **measured and correct in both directions**: the registries
landed at #538 and this row did not move, and the window landed here and the registries were
waiting. A refusal that had named them would have gone stale at #538 with the row still dead.

`imageOpened` (`:619-621`) and `imageClosed` (`:624-626`) are the live half of the first
registry: open or close an image anywhere in the application and this window's list rebuilds.
`imageUpdated` (`:628-629`) is **empty in ij1** and is transcribed as empty.
`commandExecuting` (`:1029-1060`) is the second, and it is the zoom broadcast.

THE BROADCAST THIS PORT MAKES, AND THE EMITTER IT NEEDED
========================================================
`displayChanged` (`:153-214`) is the slice/channel/frame half, entered only through the three
statics `setC` (`:116-122`), `setZ` (`:124-130`) and `setT` (`:132-138`) — and the only caller
of those three in the whole 1.54p tree is `ij.gui.StackWindow`:
`grep -rn "SyncWindows" ij/` outside this file answers with `StackWindow.java` and nothing
else, at `:150-163` (`syncWindows`, the selector fan-out), `:202` (the mouse wheel) and `:221`
(`showSlice`). So this class is a **subscriber with exactly one publisher**, and
`ui/stack_window.py:42-43` has named that publisher as the behaviour its port left out since
#36. It is wired now, in `ui/stack_window.StackWindow._sync_windows`.

That makes the row do what a user asks it for: tick two stacks in the list, drag one's z
selector, and the other follows. It needs no mouse event, no canvas listener and no overlay.

WHAT IS NOT TRANSCRIBED
=======================
**The cursor half, and it is one absence rather than seven.** `mouseMoved` (`:225-274`),
`mouseDragged` (`:278-327`), `mouseClicked` (`:337-372`), `mouseEntered` (`:376-409`),
`mouseExited` (`:414-451`), `mousePressed` (`:456-495`) and `mouseReleased` (`:500-542`) are
seven methods with one subscription behind them, `addWindows`' two statements at `:830-831`:

    iw.getCanvas().addMouseMotionListener(this);
    iw.getCanvas().addMouseListener(this);

`MOUSE_SYNC_ABSENT` below is the name, and **the registry half of it was paid at
[#614](https://github.com/aseeber/PyFiji/issues/614)**. That sentence used to end *"a
`java.awt.Component` lets any object ask to see the events that reach it, and a `QWidget`
does not; `ui/canvas.py` handles `mousePressEvent`, `mouseMoveEvent`, `mouseReleaseEvent` and
`leaveEvent` itself and offers nothing for a third party to join"* — and that is exactly what
`ij1/awt_listener.ListenerRegistries` is now, mixed into `ij1/image_canvas.ImageCanvas`, with
`ui/canvas.py` dispatching to it after each of its own handlers. `:830-831` is two calls this
port has.

What is left is the two paragraphs below, and the name is **narrowed rather than retired**:
what `SyncWindows` cannot do here is not subscribe, it is draw. See the next paragraph for
the measurement, which did not change.

**And the measurement says building it would show the user nothing.** What the seven methods
propagate is `drawSyncCursor` (`:883-900`) — a red, width-2, non-scalable `ij.gui.ShapeRoi`
cross-hair pushed into each synced image's overlay by `setCursor` (`:902-924`) and tagged
`isCursor()` so the next pass can sweep it out. `ij.gui.ShapeRoi` arrived at
[#548](https://github.com/aseeber/PyFiji/issues/548) and the two flags did not: `roi.Roi` has
no `is_cursor` and no `non_scalable` field. But the flags are not the obstacle either —
`grep -n overlay src/pyfiji/ui/canvas.py` answers with **nothing**. That canvas paints
`self.roi` and no overlay at all, which #549 recorded from `Grid...`'s end, so a sync cursor
written into `imp.overlay` would be invisible on every window it reached. Three absences, one
visible consequence, and the one worth naming is the registry: it is the only one of the three
that is a *mechanism* rather than a field, and the other two are already written down
elsewhere.

`getMatchingCoords` (`:986-1003`), `adaptEvent` (`:1008-1012`) and the `currentSrcRect`/
`currentMag` pair's **reader** belong to that half and are absent with it. Their *writer*,
`storeCanvasState` (`:927-930`), is built, because `displayChanged:212-213` calls it on the
path that runs.

`boundingRect` (`:761-779`) is transcribed and **has no caller in ij1 either** —
`grep -n boundingRect SyncWindows.java` answers with its own declaration and nothing else, so
the only use of `RSZ`, `SZ` and `SCALE` in the file is inside a method nothing calls. It is
here because the three constants were declared here before this ticket and a reader finding
them with no arithmetic attached would have to guess whether the arithmetic was missing or
dead. It is dead, in ij1, and `tests/test_sync_windows.py` reads the pinned file to say so.

`addKeyListener(ijInstance)` on all eight widgets (`:708`, `:713`, `:720`, `:725`, `:731`,
`:737`, `:745`, `:751`) is the main window's key handling, which `ij1/line_width_adjuster.py`
has named absent since #406; `GUI.scale` (`:101`, `:787`) is `ij1/gui.py`'s declared early
return under `Prefs.getGuiScale()==1`.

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

**PyFiji's `run` tests the singleton *before* building a window**, which is the divergence
`frame_commands.Commands.run`, `color_picker` and `line_width_adjuster` all declare in the same
words: ij1 constructs a `Frame`, runs `super(s)`, and only then discovers it has one already.
Here that extra frame is never made, so `ijInstance`'s abandoned assignment has no counterpart
and the paragraph above is a reading of ij1 rather than a description of this file.
"""
from __future__ import annotations

from pyfiji.ij1.window_manager import WindowManager

#: `:88`'s `this("Synchronize Windows")`, handed to `super(s)` at `:92`. **The one window
#: title in this submenu that is also its row's label** — see the module docstring, and
#: `fitter.WINDOW_TITLE` and `roi_manager.WINDOW_TITLE` for the two where it is not.
WINDOW_TITLE = "Synchronize Windows"

#: `:707-735`, the six checkboxes of the control panel in construction order, with the state
#: each opens in. Five ticked and one clear, and none of them is an `ij.gui.GenericDialog`
#: widget — which is why `macro-fork.tsv:373` reads `no fork site` for the row with the most
#: checkboxes of the three. `ui/sync_windows.SyncWindowsWindow` builds its six boxes straight
#: out of this tuple, so the order and the defaults are declared once.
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

#: `:701`'s `new GridLayout(4,2)` with `setVgap(2)` and `setHgap(2)` — the control panel's
#: shape, four rows of two, which the six checkboxes and two buttons fill in order.
CONTROL_GRID = (4, 2)
CONTROL_GAP = 2

#: `:637`'s `layout.setVgap(3)` on the outer `BorderLayout`: the list above, the control panel
#: below, three pixels between them.
PANEL_VGAP = 3

#: `:655-659` — the `java.awt.List`'s visible row count is the number of open images, capped
#: at ten. An AWT `List(int rows, boolean multipleMode)` sizes itself from that count, so this
#: is a *geometry* and not a limit on what the list holds.
MAX_VISIBLE_ROWS = 10

#: `:77-79`, `RSZ`, `SZ` and `SCALE` — the cursor box's size in screen pixels, its half, and
#: the clipping factor. ij1 calls them *"control size of cursor box and clipping region. These
#: could be changed to tune performance."*, which makes them the one triple in this class that
#: is a rendering choice rather than a reading of anything — and the only thing that reads them
#: is `bounding_rect`, which nothing calls. See the module docstring.
CURSOR_BOX = 16
CURSOR_HALF = 8
CURSOR_SCALE = 3

#: `ij1`'s `private static SyncWindows instance` (`:81`), holding the window `:98` assigns.
#: A module global rather than a class attribute for `line_width_adjuster.instance`'s reason:
#: that is what `static` is, and `Executer` builds a fresh object per click.
#:
#: **Cleared by `ui/sync_windows.SyncWindowsWindow.close`**, which is `:1021`'s
#: `instance = null`. `ij.gui.StackWindow` asks for it by name on every selector move
#: (`StackWindow.java:150`), so a stale value here is a broadcast into a hidden window.
instance = None

#: `private static Point location` (`:82`), written at `close:1022` and read at `:105-108`.
#: Survives a second click and dies with the process, which is what a `static` is — see the
#: module docstring on why neither arm centres.
location = None

#: What `ui/` installs so that this class can open its window — the same seam as
#: `frame_commands.show_listener` and `line_width_adjuster.show_listener`, installed by
#: `ui/main_window.MainWindow.__init__`.
#:
#: Called with **no arguments** and returns the window. No argument because the window reads
#: its own list out of `WindowManager` at `:109`, where `CommandsWindow` is handed the stored
#: command list its `ij1/` half assembled.
show_listener = None

#: The one thing this class does that PyFiji does not, and
#: [#614](https://github.com/aseeber/PyFiji/issues/614) **moved it off the registry and onto
#: the drawing**, which is what the module docstring's own measurement had said all along.
#:
#: The sentence used to be *"`ij.gui.ImageCanvas`' own mouse registry … which a `QWidget` has
#: no counterpart for"*. `ij1/image_canvas.ImageCanvas` has that registry now, mixed in from
#: `ij1/awt_listener.py`, so `:830-831` is two calls this port can make. What it still cannot
#: do is the thing those seven handlers exist for: `drawSyncCursor:883-900` pushes a
#: `ShapeRoi` into every synced image's overlay and `ui/canvas.py` paints no overlay, so the
#: cursor would be invisible on every window it reached.
#:
#: **That is a sharper name for the same silence, arrived at by paying the other half**, and
#: it is the shape #614 found in this row's neighbour: a refusal's lead is graded and its
#: supporting clauses are not, so the clause about the `QWidget` outlived its truth by one
#: landing rather than by sixty-six only because something came back to read it.
#:
#: **Not a `MENU_GAPS` sentence and not a `MECHANISM_NAMES` entry**: no label rests on it, the
#: row runs, and #535's rule is that a mechanism name is bought by a label. It is a sentence
#: at a site, which is what `silent_arms` counts.
MOUSE_SYNC_ABSENT = (
    "the sync cursor's overlay -- SyncWindows.drawSyncCursor:883-900 pushes a red "
    "width-2 ShapeRoi into every synced image's overlay through setCursor:902-924, and "
    "ui/canvas.py paints no overlay at all, so the seven mouse handlers at :225-542 would "
    "propagate a cross-hair nobody could see; their two subscriptions at "
    "SyncWindows.java:830-831 are calls this port can now make")


# ---------------------------------------------------------------------------
# The statics half of close(), :1019-1023
# ---------------------------------------------------------------------------

def closed():
    """`close()`'s two static writes, SyncWindows.java:1021-1022, minus the position.

        super.close();
        instance = null;
        location = getLocation();

    Split from `close_position` below for `channels.closed`'s reason: a caller with no window
    — every test of the statics — can clear the singleton without inventing a position for it.

    **`:1022` reads the location after `super.close()` has disposed the frame**, which is legal
    in AWT (a disposed `Window` keeps its bounds) and is why `ui/sync_windows` keeps that order.
    """
    global instance

    instance = None                                               # :1021


def close_position(position):
    """`:1022`'s `location = getLocation()`, taken as an argument."""
    global location

    location = position                                           # :1022


# ---------------------------------------------------------------------------
# DisplayChangeEvent, SyncWindows.java:1081-1119
# ---------------------------------------------------------------------------

#: `:1087-1092`, the six event types. `X`, `Y` and `ZOOM` are declared in ij1 and **nothing
#: constructs one**: the only three publishers in the tree are `setC`, `setZ` and `setT`, so
#: three of the six ids are vocabulary ij1 reserved and never used. Transcribed whole because
#: a reader counting the arms of `display_changed` against this list needs to find the three
#: that have no arm rather than wonder which ones were dropped.
X = 1
Y = 2
Z = 3
ZOOM = 4
T = 5
CHANNEL = 6


class DisplayChangeEvent:
    """`DisplayChangeEvent`, SyncWindows.java:1081-1119 — `extends java.util.EventObject`.

    One of the four classes `SyncWindows.java` declares and the second this port needs: a
    source, a type and a value, with `getSource()` inherited from `EventObject`. The two
    setters (`:1106-1108`, `:1114-1116`) have no caller anywhere in the 1.54p tree, so the
    object is immutable in practice and is written that way here.
    """

    def __init__(self, source, type, value):                      # :1096-1100
        #: `EventObject.getSource()` — the `ij.gui.ImageWindow` the change came from.
        self.source = source                                      # :1097, super(source)
        self.type = type                                          # :1098
        self.value = value                                        # :1099

    def get_source(self):
        """`java.util.EventObject.getSource()`, which `displayChanged:158` reads."""
        return self.source

    def get_type(self):
        """`getType()`, SyncWindows.java:1102-1104."""
        return self.type

    def get_value(self):
        """`getValue()`, SyncWindows.java:1110-1112."""
        return self.value


# ---------------------------------------------------------------------------
# The window list, :646-697 — the half that is not a widget
# ---------------------------------------------------------------------------

def window_list(vwins):
    """`buildWindowList()`, SyncWindows.java:646-697, with the `java.awt.List` taken out.

        int[] imageIDs = WindowManager.getIDList();
        if (imageIDs != null) {
            size = imageIDs.length < 10 ? imageIDs.length : 10;
            wList = new java.awt.List(size, true);
            vListMap = new Vector();
            for (int n=0; n<imageIDs.length; ++n) {
                ImagePlus imp = WindowManager.getImage(imageIDs[n]);
                if (imp == null) continue;
                vListMap.addElement(Integer.valueOf(imageIDs[n]));
                wList.add(imp.getTitle());
                if (vwins != null && vwins.contains(...)) wList.select(n);
            }
            ...clean vwins of ids that are no longer in vListMap...
        } else {
            Label label = new Label("No windows to select.");
            wList = null; vListMap = null; vwins = null;

    Returns `(titles, list_map, selected, vwins)`: the list's rows, the id behind each row, the
    row indices that open selected, and the cleaned `vwins` — `None` for all four on the
    no-images arm, which is the arm that puts a `java.awt.Label` where the list was.

    **`vwins` is an argument and a return value because ij1 mutates it in place** (`:676-682`),
    and it mutates it with a bug this port keeps: the clean-up loop removes an element and then
    decrements `n` by one, which is correct, but the *outer* `wList.select(n)` loop above used
    `n` as a **list index** against `imageIDs` while `vListMap` may be shorter — a `null` image
    at `:668` advances `n` without adding a row. So a closed-while-you-looked image selects the
    wrong row in ij1. Reproduced rather than repaired: `imp is None` cannot happen in this port
    (`get_id_list` and `get_image` read one list under one thread) so the arm is unreachable
    here either way, and quietly re-indexing it would be a divergence nothing could observe.

    **`select(n)` and not `select(len(titles)-1)`** is therefore transcribed exactly, and
    `tests/test_sync_windows.py` reads `SyncWindows.java:672` to say which one it is.
    """
    image_ids = WindowManager.get_id_list()                       # :651
    if image_ids is None:                                         # :653, the else at :690-696
        return None, None, None, None                             # :692-694

    titles = []
    list_map = []
    selected = []
    for n, image_id in enumerate(image_ids):                      # :666
        imp = WindowManager.get_image(image_id)                   # :667
        if imp is None:                                           # :668
            continue
        list_map.append(image_id)                                 # :669
        titles.append(imp.title)                                  # :670
        if vwins is not None and image_id in vwins:               # :671
            selected.append(n)                                    # :672

    if vwins is not None and len(vwins) != 0:                     # :676
        # `:677-682` — drop the ids of images that have been closed. Written as a filter in
        # place because ij1's `removeElementAt(n); n -= 1` is a filter in place, and the
        # caller holds the same list object.
        vwins[:] = [image_id for image_id in vwins if image_id in list_map]

    return titles, list_map, selected, vwins


def visible_rows(titles):
    """`:655-659` — `size = imageIDs.length < 10 ? imageIDs.length : 10`.

    The `java.awt.List`'s visible row count, which is a height and not a cap: the list still
    holds every open image and scrolls past the tenth. A function rather than an expression at
    the call site because `updateWindowList` (`:786`) builds a *new* list on every image event
    and the number has to come out the same way twice.
    """
    return min(len(titles), MAX_VISIBLE_ROWS)                     # :655-659


# ---------------------------------------------------------------------------
# The synchronized-window vector, :794-880 and :934-976
#
# Each of these is an instance method of ij1's frame, and `frame` is its `this` —
# `ui/sync_windows.SyncWindowsWindow`, which carries `vwins` and the six checkbox states.
# `ij1/` names the attributes and `ui/` supplies them, which is `window_manager.add_window`'s
# arrangement (`window_manager.py:440-443`) rather than a new one.
# ---------------------------------------------------------------------------

def get_image_from_vector(frame, n):
    """`getImageFromVector(int)`, SyncWindows.java:934-941.

        if (vwins == null || n<0 || vwins.size() < n+1) return null;
        imp = WindowManager.getImage(((Integer)vwins.elementAt(n)).intValue());
        if (imp.isLocked()) return null;    //must not touch locked windows
        return imp;

    **The locked test is the one guard in this class that is about another command**, and it is
    ij1's own comment. ADR 0009 greys a locked image's sliders; this stops the broadcast
    reaching one from the other side, so a filter running on window A cannot have its slice
    moved under it by a drag on window B.

    `imp.isLocked()` on a `null` `imp` would throw in ij1 — the id came out of `vwins`, which
    `window_list` cleans on every image event, so the race is narrow rather than absent.
    `imp is None` is tested here because this port can reach it the same way and a raise would
    be a divergence; ij1's NPE is recorded rather than reproduced.
    """
    vwins = frame.vwins
    if vwins is None or n < 0 or len(vwins) < n + 1:              # :935
        return None
    imp = WindowManager.get_image(vwins[n])                       # :938
    if imp is None or imp.locked:                                 # :939
        return None
    return imp                                                    # :940


def get_image_title_from_vector(frame, n):
    """`getImageTitleFromVector(int)`, SyncWindows.java:945-957 — the title without `.tif`.

        if (title.length()>=4 && (title.substring(title.length()-4)).equalsIgnoreCase(".tif"))
            title = title.substring(0, title.length()-4);
        else if (... ".tiff") ...

    **No caller anywhere in the 1.54p tree** — `grep -rn getImageTitleFromVector ij/` answers
    with this declaration alone, which is also true of `getIndexOfImage` below and of
    `bounding_rect`. Three public methods of one class with no call site is a finding about the
    class rather than about the port: `SyncWindows` grew an API for a plugin that was never
    written. Transcribed because `claim_audit` grades what a class declares, and a dead method
    silently dropped is indistinguishable from one overlooked.

    **It does not skip the lock**, where `get_image_from_vector` does: ij1 asks `WindowManager`
    directly here. Kept, because a title is not a touch.
    """
    vwins = frame.vwins
    if vwins is None or n < 0 or len(vwins) < n + 1:              # :946
        return ""
    imp = WindowManager.get_image(vwins[n])                       # :949
    title = imp.title                                             # :950
    if len(title) >= 4 and title[-4:].lower() == ".tif":          # :951
        return title[:-4]                                         # :952
    if len(title) >= 5 and title[-5:].lower() == ".tiff":         # :953
        return title[:-5]                                         # :954
    return title                                                  # :956


def get_index_of_image(frame, image):
    """`getIndexOfImage(ImagePlus)`, SyncWindows.java:962-976 — `-1` when it is not synced.

    Dead in ij1; see `get_image_title_from_vector`. **Identity and not id**: ij1's test is
    `imp == image`, a reference comparison, so two `ImagePlus` objects with the same id would
    not match — which cannot arise, because `WindowManager.getImage` returns the one object the
    registry holds.
    """
    vwins = frame.vwins
    if vwins is None or len(vwins) == 0:                          # :965
        return -1
    for n, image_id in enumerate(vwins):                          # :968
        if WindowManager.get_image(image_id) is image:            # :969-970
            return n                                              # :971
    return -1                                                     # :963, the initial value


def add_windows(frame, ids):
    """`addWindows(Vector)`, SyncWindows.java:812-836 — tick a set of images.

        if (vwins == null && v.size() > 0) vwins = new Vector();
        for each I in v:
            if (!vwins.contains(I)) {
                imp = WindowManager.getImage(I.intValue());
                if (imp != null) {
                    iw = imp.getWindow();
                    iw.getCanvas().addMouseMotionListener(this);   // :830
                    iw.getCanvas().addMouseListener(this);         // :831
                    vwins.addElement(I);
                }
            }

    **`:830-831` are the two statements `MOUSE_SYNC_ABSENT` names** and the only two of this
    method's seven that are missing. They are not raised over: a refusal here would stop the
    slice broadcast, which needs nothing but `vwins`, and ADR 0018 §2's rule is that a row
    which cannot do half its job does the half it can and says so. The module docstring is
    where it says so, and `silent_arms` is the instrument that counts the saying.

    The image-window lookup at `:829` survives the absence because it is also the guard: an
    image with no window cannot be synced, and ij1 would have thrown on `getCanvas()` where
    this returns early.
    """
    if frame.vwins is None and len(ids) > 0:                      # :818
        frame.vwins = []                                          # :819
    for image_id in ids:                                          # :822
        if image_id in frame.vwins:                               # :826
            continue
        imp = WindowManager.get_image(image_id)                   # :827
        if imp is None:                                           # :828
            continue
        if imp.get_window() is None:                              # :829, iw.getCanvas()
            continue
        # `:830-831` — the two canvas registrations. See `MOUSE_SYNC_ABSENT`.
        frame.vwins.append(image_id)                              # :832


def add_selections(frame, indexes):
    """`addSelections()`, SyncWindows.java:794-807 — the list's selection, mapped to ids.

        int[] listIndexes = wList.getSelectedIndexes();
        for each: I = (Integer)vListMap.elementAt(listIndexes[n]); v.addElement(I);
        addWindows(v);

    `indexes` is `getSelectedIndexes()` handed in, because the selection is the widget's and
    this side does not know what a widget is. `:795`'s `if (wList == null) return` is the
    `v_list_map is None` test: the two are built and cleared together by `window_list`.
    """
    if frame.v_list_map is None:                                  # :795
        return
    add_windows(frame, [frame.v_list_map[i] for i in indexes])    # :801-806


def remove_all_windows(frame):
    """`removeAllWindows()`, SyncWindows.java:840-855 — *Unsynchronize All*, and the deselect.

        if (vwins != null) { for each I: removeWindow(I); vwins.removeAllElements(); }
        if (wList == null) return;
        for (n) wList.deselect(n);

    Returns `True` when the caller must clear the widget's selection — `:852`'s
    `if (wList == null) return` read as a value, because the deselect at `:853-854` is the one
    statement of this method that touches a `java.awt.List`.
    """
    if frame.vwins is not None:                                   # :841
        for image_id in list(frame.vwins):                        # :843
            remove_window(frame, image_id)                        # :845
        frame.vwins.clear()                                       # :848
    return frame.v_list_map is not None                           # :852


def remove_window(frame, image_id):
    """`removeWindow(Integer)`, SyncWindows.java:862-880 — untick one image.

        imp = WindowManager.getImage(I.intValue());
        if (imp != null) { iw = imp.getWindow();
            if (iw != null) { ic = iw.getCanvas();
                if (ic != null) { ic.removeMouseListener(this);
                                  ic.removeMouseMotionListener(this);
                                  ic.paint(ic.getGraphics()); } } }

    Four `null` tests and **three live statements, all three of them absent here**: the two
    removals are `MOUSE_SYNC_ABSENT`'s pair at the other end, and `ic.paint(ic.getGraphics())`
    is ij1 repainting a canvas from outside a paint callback — the thing
    `ui/toolbar.repaint_tool` was given a clip for at #539, and the thing a `QPainter` may not
    do. What it repaints *away* is the sync cursor, which this port never drew.

    So the method is its own guard chain and nothing else, and it is kept rather than deleted
    because `remove_all_windows` and `item_state_changed` both call it and because the day the
    registry lands this is where the two removals go.
    """
    imp = WindowManager.get_image(image_id)                       # :867
    if imp is None:                                               # :868
        return
    if imp.get_window() is None:                                  # :870
        return
    # `:873-876` — the two removals and the repaint. See `MOUSE_SYNC_ABSENT` and the module
    # docstring: nothing here subscribed, and nothing here drew.


def synced(frame, source):
    """`synced(ImageWindow)`, SyncWindows.java:140-147 — the guard on all three statics.

        if (source==null || vwins==null) return false;
        ImagePlus imp = source.getImagePlus();
        if (imp==null) return false;
        return vwins.contains(Integer.valueOf(imp.getID()));
    """
    if source is None or frame.vwins is None:                     # :141
        return False
    imp = source.get_image_plus()                                 # :143
    if imp is None:                                               # :144
        return False
    return imp.id in frame.vwins                                  # :146


# ---------------------------------------------------------------------------
# The broadcast, :116-214
# ---------------------------------------------------------------------------

def set_c(source, channel):
    """`SyncWindows.setC(ImageWindow, int)`, SyncWindows.java:116-122 — **a static**.

        SyncWindows syncWindows = instance;
        if (syncWindows==null || !syncWindows.synced(source)) return;
        DisplayChangeEvent event = new DisplayChangeEvent(source, CHANNEL, channel);
        syncWindows.displayChanged(event);

    `instance` is read into a local first, which is ij1 guarding against the window closing
    between the test and the call; the same read is what the global below is.
    """
    sync_windows = instance                                       # :117
    if sync_windows is None or not synced(sync_windows, source):  # :118
        return
    display_changed(sync_windows,
                    DisplayChangeEvent(source, CHANNEL, channel))  # :120-121


def set_z(source, slice_n):
    """`SyncWindows.setZ(ImageWindow, int)`, SyncWindows.java:124-130.

    The one of the three with more than one publisher: `StackWindow.java:161` (the z selector),
    `:202` (the mouse wheel) and `:221` (`showSlice`). The port wires the first; the second is
    `ui/stack_window.py`'s other named absence and the third has no PyFiji caller.
    """
    sync_windows = instance                                       # :125
    if sync_windows is None or not synced(sync_windows, source):  # :126
        return
    display_changed(sync_windows,
                    DisplayChangeEvent(source, Z, slice_n))        # :128-129


def set_t(source, frame_n):
    """`SyncWindows.setT(ImageWindow, int)`, SyncWindows.java:132-138."""
    sync_windows = instance                                       # :133
    if sync_windows is None or not synced(sync_windows, source):  # :134
        return
    display_changed(sync_windows,
                    DisplayChangeEvent(source, T, frame_n))        # :136-137


def get_instance():
    """`getInstance()`, SyncWindows.java:1025-1027.

    `StackWindow.java:150`'s `if (SyncWindows.getInstance()==null) return` is the **only**
    caller in the 1.54p tree, and it is the reason the publisher costs a closed window nothing:
    a selector drag with no sync window open asks this, gets `None`, and stops before building
    an event.
    """
    return instance                                               # :1026


def set_display_position(imp, c, z, t):
    """`ImagePlus.setC/setZ/setT`, ImagePlus.java:1886-1898 — one position write, with the
    repaint `set_position` leaves to its caller.

        public void setC(int channel) { setPosition(channel, getZ(), getT()); }
        public void setZ(int slice)   { setPosition(getC(), slice, getT()); }
        public void setT(int frame)   { setPosition(getC(), getZ(), frame); }

    Three one-line methods over one `setPosition`, which is why this is one function and the
    three arms of `display_changed` fill in the two arguments they are not changing.

    **`ImagePlus.setPosition` is `:1870`'s `setSlice(index)` and `:1871`'s
    `updatePosition(c,z,t)`, and `image_plus.set_position` is the second of those two.** That
    split is #94's and it is deliberate — its docstring says *"`set_position` deliberately does
    not repaint: `set_stack` calls it to clamp, and a conversion that repainted per slice would
    repaint 17 times for one command"* — so a caller standing where ij1's `setZ` stands has to
    put `setSlice` back. That is the second statement here, and it is what makes the other
    window actually move: `ImagePlus.set_slice` ends in `updateAndRepaintWindow` and drags the
    slider with it, where `set_position` writes two fields and tells nobody.

    `set_position` has already clamped and already computed the flat index, so the argument is
    read back off the image rather than recomputed — the same value ij1's `:1870` builds, by
    the arithmetic `stack_index` is.
    """
    imp.set_position(c, z, t)                                     # :1871, updatePosition
    imp.set_slice(imp.current_slice)                              # :1870, setSlice + repaint


def display_changed(frame, event):
    """`displayChanged(DisplayChangeEvent)`, SyncWindows.java:153-214 — the whole broadcast.

    Three arms, one per checkbox, each walking `vwins` and skipping the window the event came
    from. `WindowManager.getCurrentImage().getWindow()` at `:166` is **unguarded in ij1** and
    would throw on a `null` current image; the guard is here because this port can reach that
    state from a test and an `AttributeError` is not a divergence worth inheriting.

    `:169`'s `if (!iwc.equals(source)) return` is the one statement that makes this method a
    *filter*: a `DisplayChangeEvent` from a window that is not the front one is dropped, so a
    programmatic slice change on a background image broadcasts nothing. `equals` on a
    `java.awt.Window` is identity, so this is `is`.

    **The z arm has a hyperstack branch the other two do not** (`:190-193`): an image whose
    `nSlices` is 1 and whose `nFrames` is more than 1 takes the *frame* position from a Z
    event, because a one-plane-deep time series has its frames on the z selector. That is the
    receiving end of `StackWindow.syncWindows:154-161`'s sending test, and the two do not
    agree: the sender asks whether an axis spans the **whole stack** and the receiver asks
    whether `nSlices` is 1. A 2-channel, 1-slice, 5-frame image sends `setZ` (no axis spans 10)
    and receives it as a `setT`, which is the pair working; a 1×5×2 image sends `setZ` and
    receives `setZ`, which is also right. They differ only where `nSlices==1` and the sender's
    `nFrames != stackSize`, i.e. a multi-channel one-slice stack — and there the receiver is
    the one that is right.

    `:212-213`'s `storeCanvasState(iwc.getCanvas())` is the last statement and it runs on
    every path that gets past `:169`, including the one where all three checkboxes are clear.
    It is the writer of the pair `get_matching_coords` reads, and that reader is absent — see
    the module docstring. Kept because dropping the write would make the day the reader lands
    a two-file change instead of a one-file one, and because it costs one tuple.
    """
    if frame.vwins is None:                                       # :156
        return

    source = event.get_source()                                   # :158
    type = event.get_type()                                       # :159
    value = event.get_value()                                     # :160

    current = WindowManager.current_image                         # :166
    if current is None:
        return
    iwc = current.get_window()                                    # :166
    if iwc is None:
        return
    if iwc is not source:                                         # :169
        return

    if frame.sync_channels and type == CHANNEL:                   # :172
        for n in range(len(frame.vwins)):                         # :173
            imp = get_image_from_vector(frame, n)                 # :174
            if imp is None:                                       # :175
                continue
            if imp.get_window() is source:                        # :177
                continue
            c, z, t = imp.position
            set_display_position(imp, value, z, t)                # :178, imp.setC(value)

    if frame.sync_slices and type == Z:                           # :184
        for n in range(len(frame.vwins)):                         # :185
            imp = get_image_from_vector(frame, n)                 # :186
            if imp is None:                                       # :187
                continue
            if imp.get_window() is source:                        # :189
                continue
            c, z, t = imp.position
            if imp.n_slices == 1 and imp.n_frames > 1:            # :190
                set_display_position(imp, c, z, value)            # :191, imp.setT(value)
            else:
                set_display_position(imp, c, value, t)            # :193, imp.setZ(value)

    if frame.sync_frames and type == T:                           # :200
        for n in range(len(frame.vwins)):                         # :201
            imp = get_image_from_vector(frame, n)                 # :202
            if imp is None:                                       # :203
                continue
            if imp.get_window() is source:                        # :205
                continue
            c, z, t = imp.position
            set_display_position(imp, c, z, value)                # :206, imp.setT(value)

    store_canvas_state(frame, iwc.get_canvas())                   # :212-213


def store_canvas_state(frame, ic):
    """`storeCanvasState(ImageCanvas)`, SyncWindows.java:927-930.

        currentMag = ic.getMagnification();
        currentSrcRect = new Rectangle(ic.getSrcRect());

    ij1 copies the rectangle because `ImageCanvas.getSrcRect` hands out the live object;
    `ij1/image_canvas.get_src_rect` already returns a tuple, so the copy is the return value.

    Its reader, `getMatchingCoords` (`:986-1003`), is absent with the mouse half. See the
    module docstring on why the writer is here anyway. `ic` is `None` on a window this port
    has not given a canvas, which ij1 cannot reach.
    """
    if ic is None:
        return
    frame.current_mag = ic.get_magnification()                    # :928
    frame.current_src_rect = ic.get_src_rect()                    # :929


def bounding_rect(x, y, old_x, old_y):
    """`boundingRect(int,int,int,int)`, SyncWindows.java:761-779 — **and nothing calls it**.

        int dx = Math.abs(oldX - x)/2;        int dy = Math.abs(oldY - y)/2;
        int xOffset = dx + SCALE * SZ;        int yOffset = dy + SCALE * SZ;
        int xCenter = (x + oldX)/2;           int yCenter = (y + oldY)/2;
        int xOrg = Math.max(xCenter - xOffset,0);  int yOrg = Math.max(yCenter - yOffset,0);
        return new Rectangle(xOrg, yOrg, 2*xOffset, 2*yOffset);

    `grep -n boundingRect SyncWindows.java` answers with the declaration and nothing else, so
    `CURSOR_SCALE` and `CURSOR_HALF` are read here and in no other statement of the file: the
    whole of ij1's *"could be changed to tune performance"* comment is attached to arithmetic
    that never runs. Transcribed, and the deadness pinned in `tests/test_sync_windows.py`
    against the 1.54p file rather than asserted in prose.

    Integer division throughout, which is Java's `/` on `int` and Python's `//`. The two agree
    here because every operand is non-negative: `Math.abs` makes the first pair so and `(x +
    oldX)` is a sum of screen coordinates.
    """
    dx = abs(old_x - x) // 2                                      # :763
    dy = abs(old_y - y) // 2                                      # :764
    x_offset = dx + CURSOR_SCALE * CURSOR_HALF                    # :766
    y_offset = dy + CURSOR_SCALE * CURSOR_HALF                    # :767
    x_center = (x + old_x) // 2                                   # :769
    y_center = (y + old_y) // 2                                   # :770
    return (max(x_center - x_offset, 0),                          # :772
            max(y_center - y_offset, 0),                          # :773
            2 * x_offset,                                         # :775
            2 * y_offset)                                         # :776


# ---------------------------------------------------------------------------
# The two checkbox couplings, :594-602
# ---------------------------------------------------------------------------

def coords_cleared(scaling):
    """`itemStateChanged`'s first coupling, SyncWindows.java:594-597.

        if (cCoords != null && e.getSource() == cCoords)
            if (cScaling != null && e.getStateChange() == ItemEvent.DESELECTED)
                cScaling.setState(false);

    *Image scaling* is off the moment *Image coordinates* is cleared, because scaling is a
    refinement of the coordinate translation and cannot mean anything without it. Returns the
    state *Image scaling* must end in, so the caller writes one value rather than branching.
    """
    return False                                                  # :596


def scaling_set(coords):
    """`itemStateChanged`'s second coupling, SyncWindows.java:599-602 — the other direction.

        if (cScaling != null && e.getSource() == cScaling)
            if (cCoords != null && e.getStateChange() == ItemEvent.SELECTED)
                cCoords.setState(true);

    Ticking *Image scaling* ticks *Image coordinates*; **clearing it leaves them alone**, which
    is the asymmetry: `coords_cleared` fires on DESELECTED and this one on SELECTED, so the
    pair enforces *scaling implies coordinates* and nothing more. `coords` is the current state
    and is returned unchanged on the arm ij1 does not take, so a caller can write the result
    unconditionally.
    """
    return True                                                   # :601


# ---------------------------------------------------------------------------
# CommandListener, :1029-1060
# ---------------------------------------------------------------------------

#: `:1030`, the two commands this window rewrites the effect of. `Image ▸ Zoom ▸ In [+]` and
#: `Out [-]`, by their `IJ_Props.txt` labels — a string match on the command, which is what a
#: `CommandListener` gets.
ZOOM_COMMANDS = ("In [+]", "Out [-]")


def command_executing(frame, command):
    """`commandExecuting(String)`, SyncWindows.java:1029-1060 — zoom, broadcast.

        if (vwins!=null && cScaling!=null && cScaling.getState()
                && ("In [+]".equals(command) || "Out [-]".equals(command))) {
            ... find the current canvas and the point the zoom is about ...
            for each synced image: ic.zoomIn(sx,sy) / ic.zoomOut(sx,sy);
                                   if (ic.getMagnification()<=1.0) imp.repaintWindow();
        }
        return command;

    **It returns the command unchanged on every path**, which `Executer.java:57-63` requires:
    the chain reassigns `command` per listener and a `None` cancels the click. So this is a
    listener that observes rather than one that rewrites, and the window the command is *for*
    zooms through its own handler a moment later — this only reaches the others.

    **The gate is `cScaling`, not `cCursor`**, and that is the surprising half: *Image scaling*
    opens **clear** (`:735`), so a freshly opened Synchronize Windows does not sync zoom. Five
    of the six boxes open ticked and the one that gates the only behaviour this registry buys
    is the sixth.

    `:1035-1040` is the point the zoom is about: the cursor's position on the current canvas,
    or the centre of its source rectangle when the pointer is not over the image — the same
    fallback `ij1/zoom.py` takes, because `cursorOverImage()` is `!mouseExited` and a canvas
    nobody has pointed at reads as exited.

    `:1052-1053`'s `if (ic.getMagnification()<=1.0) imp.repaintWindow()` is ij1 repainting only
    when zooming out past 1:1 changed the window's *size*; `zoom_in`/`zoom_out` repaint the
    canvas themselves above that.
    """
    if frame.vwins is None or not frame.image_scaling:            # :1030
        return command
    if command not in ZOOM_COMMANDS:                              # :1030
        return command

    imp = WindowManager.current_image                             # :1031
    cic = imp.get_canvas() if imp is not None else None           # :1032
    if cic is None:                                               # :1033
        return command                                            # :1034

    loc_x, loc_y = cic.get_cursor_loc()                           # :1035
    if not cic.cursor_over_image():                               # :1036
        src_x, src_y, src_w, src_h = cic.get_src_rect()           # :1037
        loc_x = src_x + src_w // 2                                # :1038
        loc_y = src_y + src_h // 2                                # :1039
    sx = cic.screen_x(loc_x)                                      # :1041
    sy = cic.screen_y(loc_y)                                      # :1042

    for i in range(len(frame.vwins)):                             # :1043
        imp = get_image_from_vector(frame, i)                     # :1044
        if imp is None:                                           # :1045
            continue
        ic = imp.get_canvas()                                     # :1046
        if ic is None or ic is cic:                               # :1047
            continue
        if command == ZOOM_COMMANDS[0]:                           # :1048
            ic.zoom_in(sx, sy)                                    # :1049
        else:
            ic.zoom_out(sx, sy)                                   # :1051
        if ic.get_magnification() <= 1.0:                         # :1052
            imp.repaint_window()                                  # :1053

    return command                                                # :1059


class SyncWindows:
    """SyncWindows, SyncWindows.java:33-1062. A `PlugInFrame`, one row, and the only class in
    `Analyze ▸ Tools` whose window is named exactly what the menu row is.

    **One of four classes in the file.** `SyncWindows.java` also declares the
    `DisplayChangeListener` interface (`:1069-1071`), `DisplayChangeEvent` (`:1081-1119`) and
    `IJEventMulticaster` (`:1172-1208`), none of which backs a row. That is the shape
    [#301](https://github.com/aseeber/PyFiji/issues/301) taught `mechanism_reach.Tree` to read
    — one class per path answered `None` for a sibling declared beside its neighbour — so the
    range above is the class's extent and not the file's.

    `DisplayChangeEvent` is transcribed above, because this class constructs three of them.
    `DisplayChangeListener` is the interface this class implements and Python has no word for;
    `IJEventMulticaster` is an `AWTEventMulticaster` clone with **no instance in the 1.54p
    tree** — `grep -rn IJEventMulticaster ij/` answers with its own declaration — so it is the
    file's fourth class and nobody's.
    """

    def run(self, arg):
        """The constructor, SyncWindows.java:87-114, entered as `Executer` enters it.

        **Two constructors and the click takes the pair.** `IJ.runPlugIn` instantiates through
        the no-argument one (`:87-89`), whose whole body is `this("Synchronize Windows")`, and
        the string constructor (`:91-114`) is where `super(s)` is. So the stopping statement was
        one hop below the entry rather than at it, which is the only one of this submenu's
        three rows where that was true.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s reason:
        the door `executer` opens, and a refusal inside an object's initialisation is one a
        caller cannot catch as a row's answer. It keeps that shape now the row runs, for
        `line_width_adjuster.LineWidthAdjuster.run`'s reason: the argument is about where a
        *caller* stands and not about what the body does.

        `arg` is never read; `IJ_Props.txt:365` is a bare class name, so it is `""`.

        **The singleton is tested before a window is built and ij1 tests it after**, which is
        the divergence `frame_commands`, `color_picker` and `line_width_adjuster` each declare:
        `super(s)` has already made a `Frame` by the time `:94` looks, so ij1 builds one it
        then abandons. See the module docstring on the one field that abandoned object still
        gets.
        """
        global instance

        # `:92` — `super(s)` is `ui/plug_in_frame.PlugInFrame.__init__`, made by the listener
        # below rather than here; `:93`'s `ijInstance = IJ.getInstance()` has no counterpart,
        # the main window being a module-level object here rather than a field to cache.
        if instance is not None:                                  # :94
            from pyfiji.ij1 import window_manager

            window_manager.to_front(instance)                     # :95
            return                                                # :96
        if show_listener is None:
            raise RuntimeError(
                "SyncWindows.run has no way to open a window: "
                "sync_windows.show_listener is unset. Install ui/main_window "
                "(the application does) or build a SyncWindowsWindow directly "
                "(a test does).")
        # `:98-113` — `instance = this`, the control panel, `pack`, `setResizable(false)`,
        # the location branch, `updateWindowList`, `WindowManager.addWindow`, the two listener
        # registrations and `show()`, all of which the window does for itself.
        instance = show_listener()                                # :98-113


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — `IJ_Props.txt:365`'s `tools08`, and the only one of
#: [#329](https://github.com/aseeber/PyFiji/issues/329)'s three with no ellipsis, because the
#: row opens a window rather than asking anything.
#:
#: **`Analyze ▸ Tools` also holds a `Sync Windows` two rows below this one**, and it is a
#: different thing: a Fiji plugin class (`Sync_Windows`, no package) rather than ij1's, so
#: `command_survey.kind_of` files it outside the population this ticket owns. Two rows, two
#: classes, similar names, and the one keeping them apart is the full word.
#:
#: `MENU_ROWS` and not `MENU_GAPS` as of [#547](https://github.com/aseeber/PyFiji/issues/547).
#: The retired sentence read *"a non-image top-level window for ij.plugin.frame.PlugInFrame,
#: which this class's constructor is (SyncWindows.java:92, super(s)) — and the whole class is
#: below that statement: a multi-select java.awt.List of the open image windows, six Checkboxes
#: and two Buttons (:634-758), shown at :113, whose mouse and display handlers broadcast a
#: cursor position and a slice index to every window ticked in that list"*. It was right about
#: every clause but one: the *display* handler is built and the *mouse* handler is not, and a
#: sentence that named both as one absence could not say which half a landing would pay for.
#:
#: **No `BUILT_LABELS`**, which `executer.ROW_DECLARATIONS` requires only of a module whose
#: `MENU_ROWS` holds more than one label: this one holds one and a click runs it.
MENU_ROWS = {
    "Synchronize Windows": "",                        # IJ_Props.txt:365 tools08
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = SyncWindows
