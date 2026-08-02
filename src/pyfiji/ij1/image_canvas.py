"""TRANSCRIPTION — ij/gui/ImageCanvas.java.

Sole owner of the image-to-screen mapping: the zoom ladder, the source rectangle,
and the coordinate transforms. Nothing else in ij1 converts between image and
screen coordinates, and nothing else in PyFiji should either.

**And of the canvas's right-click behaviour**, which is the same file's and arrived
in three tickets: `raises_popup_menu` is the gesture that opens a popup (#72),
`popup_for` is which of the four things `handlePopupMenu` does (#104), `roi_popup_menu`
is the second popup's eight rows (#104), and `long_click_outcome` is the 1000 ms press
that opens one without a button (#104). `ui/canvas.py` is the wiring and holds none of
the rules.

Every function here is pure. Correctness is asserted in tests/test_image_canvas.py
with no display involved — including the two arms of `popup_for` that no PyFiji tool
can yet put an input in front of, which is why the rule takes values rather than
reading a canvas.
"""

import numpy as np

from pyfiji.ij1 import menus, roi, toolbar

# ImageCanvas.java:811-814 — the ladder, exactly 23 entries. Not a formula: a
# literal array. Zooming only ever lands on one of these values.
ZOOM_LEVELS = [1 / 72, 1 / 48, 1 / 32, 1 / 24, 1 / 16, 1 / 12, 1 / 8, 1 / 6,
               1 / 4, 1 / 3, 1 / 2, 0.75, 1.0, 1.5, 2, 3, 4, 6, 8, 12, 16, 24, 32]


def higher_zoom(mag):
    """ImageCanvas.getHigherZoomLevel — the next rung up, clamped at 32."""
    for z in ZOOM_LEVELS:
        if z > mag + 1e-9:
            return z
    return 32.0


def lower_zoom(mag):
    """ImageCanvas.getLowerZoomLevel, ImageCanvas.java:816 — next rung down."""
    for z in reversed(ZOOM_LEVELS):
        if z < mag - 1e-9:
            return z
    return 1 / 72


# --------------------------------------------------------------------------
# Coordinate transforms
# --------------------------------------------------------------------------
# Java's (int) cast truncates TOWARD ZERO. Python's math.floor and // do not:
# they round toward negative infinity. The two agree on positives and disagree
# on negatives, so the bug this causes only appears when the pointer goes off
# the left or top edge of the canvas while zoomed IN:
#
#   mag 2.0, sx = -1:   int(-0.5) == 0        floor(-0.5) == -1
#
# One pixel of disagreement in the readout and in ROI anchoring, right at the
# edge. Trap #3 in the UI inventory. int() on a float is the correct Python
# equivalent of the Java cast — do not "simplify" it to // or math.floor.

def off_screen_x(src_x, sx, mag):
    """ImageCanvas.offScreenX, ImageCanvas.java:678 — nearest pixel *centre*.

    Used for hit-testing and the pixel-value readout in the status bar.
    """
    return src_x + int(sx / mag)


def off_screen_x2(src_x, sx, mag):
    """ImageCanvas.offScreenX2, ImageCanvas.java:688 — nearest pixel *border*.

    Used for ROI geometry, so that a selection's edges land between pixels
    rather than on them. Java's Math.round is floor(x+0.5); Python's round() is
    banker's rounding and gives a different answer on every .5 boundary.
    """
    return src_x + int(np.floor(sx / mag + 0.5))


def screen_x(src_x, ox, mag):
    """ImageCanvas.screenX, ImageCanvas.java:709 — image back to screen."""
    return int((ox - src_x) * mag)


def adjust_source_rect(new_mag, cx, cy, dst_w, dst_h, img_w, img_h):
    """ImageCanvas.adjustSourceRect, ImageCanvas.java:872 — recentre the visible
    region on (cx, cy) at a new magnification.

    The `w += 1` correction is not defensive rounding: without it the blit falls
    one source pixel short of covering the canvas, and a 1 px strip down the
    right edge (and along the bottom) never gets painted.
    """
    w = int(np.floor(dst_w / new_mag + 0.5))
    if w * new_mag < dst_w:
        w += 1
    h = int(np.floor(dst_h / new_mag + 0.5))
    if h * new_mag < dst_h:
        h += 1
    x, y = cx - w // 2, cy - h // 2
    if w > img_w:
        w = img_w
    if h > img_h:
        h = img_h
    x = max(0, min(x, img_w - w))
    y = max(0, min(y, img_h - h))
    return x, y, w, h


# --------------------------------------------------------------------------
# The right-click popup's trigger — ImageCanvas.java:1127-1131 (#72)
# --------------------------------------------------------------------------


def raises_popup_menu(tool_id, button3, popup_trigger=False, macintosh=False):
    """`mousePressed`'s popup test, `ImageCanvas.java:1128`, as a predicate.

        if (toolID!=Toolbar.MAGNIFIER && (e.isPopupTrigger()
                ||(!IJ.isMacintosh()&&(flags&Event.META_MASK)!=0))) {
            handlePopupMenu(e);
            return;
        }

    **On Windows it is the second clause that fires, and that is why the argument is
    spelled `button3` rather than `popup_trigger`.** `Event.META_MASK` is `4`, and so is
    `InputEvent.BUTTON3_MASK`: the two names are the same bit, which is how a *right
    button* satisfies a test that reads as a modifier key. `isPopupTrigger()` is the
    portable spelling and the JDK sets it on Windows for the **release** event only
    (`awt_Component.cpp` fires `WM_RBUTTONUP` with it), so a handler in `mousePressed`
    would never see it — the popup a teammate gets comes from the mask. Both arms are kept
    because ij1 keeps both, and `popup_trigger` defaults false because nothing on this
    platform sets it here.

    **The magnifier is excluded and nothing else is.** With the magnifier selected a right
    click zooms *out* instead (`:1145`'s `zoomOut` arm), so the tool that has its own use
    for button 3 is the one tool with no popup. `tool_id` is `Toolbar.getToolId()`'s
    answer, which is not the strip index — see `toolbar.tool_id`.

    `macintosh` is `IJ.isMacintosh()`, false on ADR 0001's target; there the mask arm is
    suppressed because a Mac right-click sets `META_MASK` for the Command key too.

    **What this predicate is not:** the *other* door into `handlePopupMenu`, which is the
    long press — `mousePressed`'s own tail schedules it, and `long_click_outcome` below is
    its rule (#104). This one is about the gesture that opens a popup *now*; that one is
    about a timer that fires 1000 ms later.

    **A correction while #104 was building the other door.** This paragraph used to say
    *"`mouseReleased` (`:1231-1270`) starts a `java.util.Timer` on press"* — a sentence at
    odds with itself, and the method is wrong. The timer is scheduled at the end of
    **`mousePressed`** (`:1243-1269`), which is why it can capture `roi1` and `cursorLoc`
    as of the press at all; `mouseReleased` is where it is *cancelled* (`:1600-1602`), and
    that cancel is what makes it a *long* click rather than one that always fires.
    """
    if tool_id == toolbar.MAGNIFIER:
        return False
    return popup_trigger or (not macintosh and button3)


# --------------------------------------------------------------------------
# The second popup — ImageCanvas.java:1801-1826 (#104)
# --------------------------------------------------------------------------
#: `addRoiPopupMenu`'s eight `addPopupItem(label, command, roiPopupMenu, ij)` calls
#: (`:1807-1814`), in ij1's order, as `(label, action command)`. `None` is the literal
#: `null` ij1 passes, which `addPopupItem` reads as *"leave the action command alone"* —
#: and AWT then answers `getActionCommand()` with the label. So five of these rows send
#: their label and three send something else, which is what the measurement's `action`
#: column records for all eight at once.
#:
#: **The trailing space on `ROI Properties... ` and on its command `Properties... ` is
#: load-bearing rather than a typo.** `Edit ▸ Selection ▸ Properties... ` carries the
#: space and `Image ▸ Properties...` does not, so the space is the only thing that picks
#: the *selection* properties dialog out of the two — a trimmed transcription here would
#: quietly open the wrong one. Same shape as the fifteen pairs
#: `tests/test_menus.py::test_the_38_trailing_spaces_survive_and_two_labels_carry_two`
#: pins on the menu bar, arriving on a surface that has no props line to blame.
#:
#: **No row here is new work.** Every one of the eight commands is already on the menu
#: bar at a path of its own (`docs/wayfinder/roi-popup.tsv`'s `at_path`), so the eight are
#: eight *leaves* and zero commands: a second door onto rows the tree already has. Which
#: is what makes the surface cheap to finish and what settled the Destination's count.
#:
#: **And none of them is dead.** The `<popup>` surface has a row naming a command Fiji has
#: nowhere (`Duplicate Image...`, ij1 renamed it and never edited `IJ_Props.txt`); the
#: measurement's `entry` column is non-`NONE` on all eight of these.
ROI_POPUP_ROWS = (
    ("ROI Properties... ", "Properties... "),
    ("Roi Defaults...", None),
    ("Add to Overlay", "Add Selection..."),
    ("Add to ROI Manager", "Add to Manager"),
    ("Duplicate...", None),
    ("Fit Spline", None),
    ("Create Mask", None),
    ("Measure", None),
)


def roi_popup_menu():
    """`ImageCanvas.addRoiPopupMenu`, `ImageCanvas.java:1801-1816`.

        void addRoiPopupMenu() {
            ImageJ ij = IJ.getInstance();
            if (ij==null) return;
            roiPopupMenu = new PopupMenu();
            GUI.scalePopupMenu(roiPopupMenu);
            addPopupItem("ROI Properties... ", "Properties... ", roiPopupMenu, ij);
            ...
            add(roiPopupMenu);
        }

    **A new `PopupMenu` per canvas, and that is the finding this surface turns on.**
    `Menus.popup` is one static object every canvas shows in turn (#72); this one is an
    instance field built lazily behind `if (roiPopupMenu==null)` at the call site
    (`:1322-1323`), so a program with three image windows has three of them. Which means
    `item.getParent()==Menus.getPopupMenu()` — `ImageJ.actionPerformed`'s test for
    *"should this command act on the canvas's image"* (`ImageJ.java:369`) — is **false**
    for every row here, so `imp` stays null and the eight rows act on the **front** image
    rather than on the canvas that was right-clicked.

    That was a source deduction until #104 measured it with a control: an
    `ij.CommandListener` reads `WindowManager.getCurrentImage()` from inside
    `Executer.run`, on the thread `new Executer(cmd, imp)` put `imp` on, and returns null
    so nothing runs. The ROI popup's `Measure` reported the front image; the *image*
    popup's `Rename...`, re-parented to the same canvas exactly as `handlePopupMenu` does,
    reported the canvas's. Same canvas, same dispatch, same thread — only the popup
    differs. `docs/wayfinder/roi-popup-witness.tsv`.

    It reads like an oversight in ij1 rather than a decision, and PyFiji reproduces
    whichever it is (ADR 0001). Note it is nearly unobservable by hand: clicking a canvas
    activates its window, which makes that image the front one, so the two answers
    coincide for everything but a scripted or focus-follows-mouse click.

    `GUI.scalePopupMenu` (`GUI.java:201-218`) is **not** transcribed as a call: on this
    install `Menus.getFontSize()` is 15, so it sets `Menus.getFont(false)` — the same font
    `getCachedFont()` gives the image popup (`Menus.java:1195`), reached by a different
    route. One font for both popups, and `ui/` applies it where it applies the image
    popup's, so a call here would set a field nothing on this side reads.
    """
    popup = menus.PopupMenu("")                                      # :1805
    for label, command in ROI_POPUP_ROWS:                            # :1807-1814
        popup.add(_popup_item(label, command))
    return popup


def _popup_item(label, command):
    """`ImageCanvas.addPopupItem`, `:1818-1824`.

        MenuItem mi=new MenuItem(label);
        if (command!=null) mi.setActionCommand(command);
        mi.addActionListener(ij);
        pm.add(mi);

    The listener is `ij` on all eight — never `MacroInstaller` — which is what puts every
    row on `ImageJ.actionPerformed`'s path and not on the macro runner's. #72 needed
    `menus.MenuItem.listener` to tell the image popup's two builders apart; this surface
    is a third builder that agrees with the first.
    """
    return menus.MenuItem(label, action_command=command,
                          listener=menus.LISTENER_IMAGEJ)


def popup_item_command(item):
    """`java.awt.MenuItem.getActionCommand()` — what a click on this row *sends*.

    AWT's own fallback: *"if the action command is `null`, the label becomes the action
    command"*. So this is one line, and it is the line that makes five of the eight rows
    send their label without anything having set it.

    Here rather than on `menus.MenuItem` because it is AWT's rule and not ij1's, and
    because the one other place that needs it — `ui/main_window._add_row`, via
    `QAction.setData` — already spells it out for the bar.
    """
    return item.label if item.action_command is None else item.action_command


# --------------------------------------------------------------------------
# Which popup a right click gets — ImageCanvas.handlePopupMenu, :1304-1334
# --------------------------------------------------------------------------
#: The four outcomes, as values rather than as a boolean pair, because two of them are
#: *"no popup"* for different reasons and one of those two has work to do.
BRUSH_TOOL = "brush tool"
FINALISE_POLYGON = "finalise polygon"
ROI_POPUP = "roi popup"
IMAGE_POPUP = "image popup"


def popup_for(selection, ox, oy, tool_id, brush_size=0, alt=False, shift=False):
    """`handlePopupMenu`'s body as a verdict, `ImageCanvas.java:1304-1334`.

        Roi roi = imp.getRoi();
        if (roi!=null && roi.getType()==Roi.COMPOSITE && Toolbar.getToolId()==Toolbar.OVAL
                && Toolbar.getBrushSize()>0)
            return;                                             // selection brush tool
        if (roi!=null && (roi.getType()==Roi.POLYGON || roi.getType()==Roi.POLYLINE
                || roi.getType()==Roi.ANGLE) && roi.getState()==roi.CONSTRUCTING) {
            roi.handleMouseUp(sx, sy);   roi.handleMouseUp(sx, sy);
            return;                                             // finalize the polygon
        }
        if (roi!=null && !(e.isAltDown()||e.isShiftDown())) {    // show ROI popup?
            if (roi.contains(ox,oy)) { ... roiPopupMenu.show(this, sx, sy); return; }
        }
        PopupMenu popup = Menus.getPopupMenu();
        if (popup!=null) { add(popup); popup.show(this, sx, sy); }

    `ox`/`oy` are **image** coordinates — `offScreenX/Y` of the click (`:1307-1308`) —
    while the popup is shown at the *screen* point. Two coordinate spaces in one method,
    and mixing them would put the popup in the right place for the wrong click.

    **Why four verdicts and not a nullable popup.** The first arm returns with nothing at
    all; the second returns having *finalised* the selection with two `handleMouseUp`
    calls, which is work the caller must do; and the last two are different popups. A
    function returning `popup or None` would collapse the two returns into one answer and
    lose the only arm that has a side effect.

    **`selection` is the whole `Roi` rather than its four numbers**, so `contains` is the
    transcription that already exists and the two type/state reads are the fields ij1
    reads. `alt`/`shift` come from the event; `tool_id` and `brush_size` are
    `Toolbar.getToolId()` and `Toolbar.getBrushSize()`, both measured
    (`docs/wayfinder/roi-popup-env.tsv`: the oval tool is 1 and the brush is 0 until its
    own option turns it on).

    NOT TRANSCRIBED, and each for its own reason:

      * `if (disablePopupMenu) return;` (`:1305`), an instance field whose **only writer
        in all of ij1** is `Functions.java:4717`'s `setOption("DisablePopupMenu", …)`
        macro function — measured `false`, and a field PyFiji could never set is a guard
        that cannot change an answer (`CONTEXT.md`'s twelfth caution).
      * `if (IJ.debugMode) IJ.log(...)` (`:1306`), a log line.
      * `if (IJ.isMacOSX()) IJ.wait(10)` twice, a platform workaround for a toolkit this
        project does not target.

    **What the wiring can and cannot reach.** `ui/canvas.py` builds its selection from a
    finished rectangle drag, so it can supply `ROI_POPUP` and `IMAGE_POPUP` and the
    modifiers, and it cannot supply a `COMPOSITE` roi, a brush size or a `CONSTRUCTING`
    polygon — there is no tool for any of the three. Those two arms are reachable through
    this function's own parameters, which is why they are transcribed and asserted here
    rather than named as absences: the rule is complete, the *doorway* to two of its arms
    is what is missing, and that is a tool ticket rather than a rule one.
    """
    if (selection is not None and selection.type == roi.COMPOSITE
            and tool_id == toolbar.OVAL and brush_size > 0):          # :1315-1316
        return BRUSH_TOOL
    if (selection is not None
            and selection.type in (roi.POLYGON, roi.POLYLINE, roi.ANGLE)
            and selection.state == roi.CONSTRUCTING):                 # :1317-1318
        return FINALISE_POLYGON
    if selection is not None and not (alt or shift):                  # :1320
        if selection.contains(ox, oy):                                # :1321
            return ROI_POPUP
    return IMAGE_POPUP                                                # :1329-1334


# --------------------------------------------------------------------------
# The other door: the long press — ImageCanvas.java:1243-1269 (#104)
# --------------------------------------------------------------------------
#: `private static int longClickDelay = 1000; //ms` (`:91`), measured off the running
#: instance rather than read, because `ImageCanvas.setLongClickDelay` is public and Fiji
#: could have moved it. It has not: 1000.
#:
#: `setLongClickDelay(0)` disables the whole thing (`:1243`'s `if (longClickDelay>0)`),
#: and its only callers in ij1 are macro functions — so the *zero* case is ij1's own
#: opt-out and not a state this side can enter.
LONG_CLICK_DELAY_MS = 1000


def long_click_outcome(before, after, cursor_moved, tool_id):
    """`mousePressed`'s `TimerTask`, `ImageCanvas.java:1247-1269` — the fourth way into
    `handlePopupMenu` and the only one that is not a gesture with a button in it.

        Roi roi2 = imp.getRoi();
        int size2 = roi2!=null?roi2.size():0;
        Rectangle r2 = roi2!=null?roi2.getBounds():null;
        boolean empty = r2!=null&&r2.width==0&&r2.height==0;
        int state = roi2!=null?roi2.getState():-1;
        boolean unchanged = state!=Roi.MOVING_HANDLE && r1!=null && r2!=null
            && r2.x==r1.x && r2.y==r1.y && r2.width==r1.width && r2.height==r1.height
            && size2==size1 && !(size2>1&&state==Roi.CONSTRUCTING);
        boolean cursorMoved = !getCursorLoc().equals(cursorLoc);
        if ((roi1==null && (size2<=1||empty)) || unchanged) {
            if (roi1==null) imp.deleteRoi();
            if (!cursorMoved && Toolbar.getToolId()!=Toolbar.HAND)
                handlePopupMenu(e);
        }

    Returns `(delete_selection, raise_popup)` — **two answers, decided by two different
    tests**, which is the part a single boolean would lose: a press that made a stray
    degenerate ROI tidies it away whether or not the cursor moved, and only the popup
    depends on the cursor and the tool.

    `before` and `after` are the selection at the press and at the moment the timer
    fires, either of them `None`. ij1 needs `r1` and `size1` as *copies* taken at the
    press because its `Roi` mutates in place; PyFiji's is a value object (ADR 0007), so
    `before` **is** the snapshot and no copying step exists to get wrong.

    `cursor_moved` is `!getCursorLoc().equals(cursorLoc)`, and `getCursorLoc` returns
    **image** coordinates (`:595-597`) — so a mouse that wandered inside one image pixel
    has not moved for this purpose. That is the caller's comparison because `xMouse`
    /`yMouse` are the canvas's own state.

    Two clauses of `unchanged` look like one and are not. `size2==size1` catches a
    polygon that gained a vertex *outside* the old bounds, where the box moved as well;
    `!(size2>1 && state==CONSTRUCTING)` catches one still being clicked out *inside*
    them, where the box did not. Drop either and a half-finished polygon gets a popup
    over the top of it.

    The **hand** tool is excluded here, where `raises_popup_menu` excludes the
    **magnifier** — two different tools, two different reasons, and neither list is the
    other's. A hand drag that ends where it began is a pan of no distance, not a request
    for a menu.

    NOT TRANSCRIBED: `imp.deleteRoi()`'s own side effects and the two `handleMouseUp`
    calls the popup's second arm makes — this returns *what to do*, and the caller is
    where doing it belongs.
    """
    size_before = before.size() if before is not None else 0
    size_after = after.size() if after is not None else 0
    state = after.state if after is not None else -1                  # :1258
    empty = after is not None and after.width == 0 and after.height == 0
    unchanged = (state != roi.MOVING_HANDLE and before is not None
                 and after is not None
                 and (after.x, after.y, after.width, after.height)
                 == (before.x, before.y, before.width, before.height)
                 and size_after == size_before
                 and not (size_after > 1 and state == roi.CONSTRUCTING))  # :1259-1262
    if not ((before is None and (size_after <= 1 or empty)) or unchanged):  # :1264
        return False, False
    delete = before is None                                           # :1265
    raise_popup = not cursor_moved and tool_id != toolbar.HAND         # :1266
    return delete, raise_popup


# ImageCanvas.java:249-259 — the rendering hints, and note there are three
# cases, not two:
#   mag < 1.0   KEY_RENDERING       = VALUE_RENDER_QUALITY       (smooth)
#   mag > 1.0   KEY_INTERPOLATION   = VALUE_INTERPOLATION_NEAREST_NEIGHBOR
#   mag == 1.0  no hint set at all
# Smoothing while zoomed IN would blur the pixels a microscopist is inspecting,
# which is the opposite of what is wanted; smoothing while zoomed OUT is what
# stops a 2048^2 image aliasing into noise.
SMOOTH_BELOW_1X = True
NEAREST_ABOVE_1X = True
