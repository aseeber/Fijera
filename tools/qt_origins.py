"""Where Qt *actually* puts a shown menu, against where `_windows_origin` says (#115).

    python tools/qt_origins.py --sweep  --ijpath C:/Utility/Fiji.app   # shows windows
    python tools/qt_origins.py --check  --ijpath C:/Utility/Fiji.app   # re-takes and diffs
    python tools/qt_origins.py --report                                # offline, no Qt

THE HOP NOTHING HAD EVER READ
-----------------------------
`fiji_menubar.dropdown_origin` and `submenu_origin` are measured against **Windows**, 852
submenu origins and 24 drop-downs of them (#111, #112, #114). `pyfiji.ui.menu.Ij1Menu`
applies them in `showEvent`, and `tests/test_menu_popup_vs_fiji.py` holds that wiring to the
same rules. Neither of those asks **Qt** anything: `_windows_origin` is deliberately

    a function of widget state and nothing else -- no check that the parent is on
    screen -- so it can be asserted without showing a window, which the test suite never does.

So the rule was measured against Windows and the wiring against the rule, and nothing had
ever asked a *shown* window where it ended up. Every hazard in between was unexamined:
whether Qt honours a `move()` issued inside `showEvent` before `show_sys()`, whether it
re-clamps the result, whether the frame offsets `POPUP_CLIENT_INSET` describes are the ones
the real window gets. This tool is that reading.

THE SEAM, AND WHY IT IS NOT A TEST IN THE SUITE
-----------------------------------------------
`tests/conftest.py` is explicit that the suite runs on the **native** platform (offscreen has
no font database, so 609 px reads as 976) and that *"nothing is shown: widgets are
constructed but never `show()`n, so no window appears and the suite stays quiet"*. A shown
`QMenu` takes a mouse grab and paints on whatever desktop is in front of somebody. Spending
that on all 3000-odd runs of the suite, forever, to re-measure a toolkit that only changes
when PySide6 does, is the wrong trade.

So this is the shape every other measurement here already has: an instrument that writes a
committed reference, and a suite that asserts **off the reference** with no window shown
(`tests/test_qt_origins.py`). What makes that honest rather than a dodge is the same thing
that makes it honest for Fiji -- the round is **re-runnable AFK in one command**, needs no
Fiji, no operator and no `IJ_Prefs.txt`, so an expired reading costs seconds rather than
somebody's afternoon (measuring.md's #110 rule). `--check` is that command.

TWO WITNESSES PER READING, AND A THIRD THAT SAYS WHETHER THE READING MEANS ANYTHING
-----------------------------------------------------------------------------------
Per popup this records **three** positions, and the third is what makes the other two
evidence rather than a tautology:

* `qt_x/qt_y` -- where Qt had put the menu at the moment the show event was delivered,
  read by an event filter, which runs *ahead* of the widget's own handler. Qt's own answer,
  untouched by ours.
* `rule_x/rule_y` -- `Ij1Menu._windows_origin()`, the production function, called on the
  live widget after the show. It reads sizes and the parent's geometry and never its own
  position, so calling it late gives the value `showEvent` used.
* `win_l/win_t` -- `GetWindowRect`, i.e. **Windows'**, plus `qt_l/qt_t` for Qt's `geometry()`
  after the fact. Two toolkits' answer to *where is this window*, which is the pair that
  would separate "Qt moved it" from "Qt reported it moved".

`verdict` combines them, and the case that matters most is `ambiguous`: where Qt's own answer
is the same pixel as ours, the landing evidences **neither**. That is not a formality --
`dropdown_origin`'s third branch slides a drop-down clear of its bar item by exactly the
item's width, and `QMenuBarPrivate::popupAction` (qmenubar.cpp:309-325) shifts by
`actionWidth`, so the two agree by construction and no unmirrored third-branch reading can
ever witness the move. CONTEXT.md's seventy-first caution, met on the Qt side.

THE THREE ARMS, AND WHY A PARK IS NEEDED FOR EACH
-------------------------------------------------
`TARGETS` names them: `submenu_origin`'s two `flip-left` cells and `dropdown_origin`'s third
branch, which is where #111, #112 and #114 each left the rule wider and Qt unread. Nothing in
a tree at its default position runs out of room to the right *and* below at once, so each
needs the main window **parked** -- and here that is `win.move()` rather than #112's
cross-process `SetWindowPos`, because the subject is our own process. `solve_park` derives
each park from the rule and the tree's own measured offsets, so the park is arithmetic and
not a search of the desktop; the park is a **column of every row**, because it is the ambient
state the row was read at (measuring.md's rule from #36).

Two things are deliberately *not* claimed. The second monitor is 150% and this sweep stays on
the primary, so nothing here says what a menu does across a DPI boundary. And no popup in
this tree overflows a 1440-tall monitor, so `scrolled_popup_height`'s clamp is unexercised by
this round -- both are named in the env table rather than left to be assumed.

WINDOWS APPEAR ON SCREEN WHILE THIS RUNS
-----------------------------------------
About 90 popups per park, each up for some tens of milliseconds. Nothing is clicked outside
this process: the bar is opened with `QTest.mouseClick`, a synthetic Qt event delivered to our
own widget, and submenus with `Key_Right` on the highlighted row -- both of which are the
paths `QMenuBar::mousePressEvent` and `QMenu::keyPressEvent` take, so the placement code
under test is entered the way the application enters it. No Fiji is launched and no
preference file is touched.
"""
import csv
import ctypes
import ctypes.wintypes as wt
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import menutree

from pyfiji import fiji_menubar

#: `tools/check_sweep.py` reads this (#196). `--check` re-takes the tree off a real
#: install and diffs, so a bare one prints its own message and returns 2 rather than
#: going through argparse — a third spelling of *"this check needs an install"*
#: beside `install_drift`'s argparse exit and `jar_plugins`' `ap.error`. Three
#: spellings, one statement, and none of them was legible to a sweep until this line.
BARE_CHECK = "needs: --ijpath <install>"

REPO = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = REPO / "docs" / "wayfinder"
ROWS = WAYFINDER / "qt-menu-origins.tsv"
ENV = WAYFINDER / "qt-menu-origins-env.tsv"

#: One row per shown popup. `qt_*` is Qt's own answer, `rule_*` ours, `win_*` Windows' --
#: see the header for why three positions and not one.
#:
#: **`key` is an index path and `path` is a label path, and nothing is keyed on the label.**
#: `Plugins` holds two submenus both called `Utilities`, so a label-keyed pairing merges them
#: -- and this tool's first sweep did exactly that: it solved a park by pairing the taller
#: `Utilities`' size with the shorter one's item rect, reported an arm no popup was in, and
#: was believed until the round disagreed with it. #110 measured 50 moved popups instead of 51
#: on the same mistake, and measuring.md carries it; a new instrument met it anyway.
COLUMNS = ("key", "park_x", "park_y", "why", "surface", "path", "w", "h",
           "item_l", "item_t", "item_r", "item_b",
           "parent_l", "parent_t", "parent_r", "parent_b",
           "mon_l", "mon_t", "mon_r", "mon_b",
           "x_arm", "y_arm", "disc_x", "disc_y", "dx", "dy",
           "qt_x", "qt_y", "rule_x", "rule_y", "qt_l", "qt_t",
           "win_l", "win_t", "win_r", "win_b", "settled", "verdict")

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
u32.GetWindowRect.restype = wt.BOOL


def window_rect(widget):
    """What **Windows** says this widget's window is, or None if it has none.

    A separate binding from `menupopup.window_rect` on purpose: one ctypes binding per DLL
    per module, never crossed -- `argtypes` are per `WinDLL` instance and handing a typed
    handle to another module's untyped call is measuring.md's `OverflowError` hazard.
    """
    rect = wt.RECT()
    if not u32.GetWindowRect(wt.HWND(int(widget.winId())), ctypes.byref(rect)):
        return None
    return rect.left, rect.top, rect.right, rect.bottom


# ---- which arm produced the coordinate --------------------------------------
#
# `menutree.origin_arms` does this for `submenu_origin` and this module imports it rather
# than restating it. `dropdown_origin` had no classifier: its origins were asserted value for
# value (#108, #114) but never censused, so these two tuples are new here.
DROPDOWN_X_ARMS = ("item-left", "slid-right", "mirror-left", "clamp-left", "clamp-right")
DROPDOWN_Y_ARMS = ("below", "above", "monitor-bottom")


def dropdown_formulas(item, size, screen):
    """Every arm of `dropdown_origin`, x and y apart, as formulas rather than conditions.

    The same split `menutree.origin_formulas` draws and for the same reason: the half of the
    rule that says *where* belongs here, and the half that says *when* stays in the function
    under test. Re-testing `item[3] + height <= screen[3]` here would make the census a mirror
    of the code, and the mutant that loosens it would move both together.
    """
    width, height = size
    return ({"item-left": item[0], "slid-right": item[2], "mirror-left": item[0] - width,
             "clamp-left": screen[0], "clamp-right": screen[2] - width},
            {"below": item[3], "above": item[1] - height,
             "monitor-bottom": screen[3] - height})


def dropdown_arms(item, size, screen):
    """`(x_arm, y_arm)` for one drop-down, each named only when one formula gives that pixel.

    Ambiguity is common here and is the point of saying so: a bar item at the monitor's left
    edge makes `item-left` and `clamp-left` the same pixel, and PyFiji's own bar items sit
    within a 609 px window, so several arms coincide at most parks.
    """
    got = fiji_menubar.dropdown_origin(item, size, screen)
    arms = []
    for coordinate, axis in zip(got, dropdown_formulas(item, size, screen), strict=False):
        hits = [name for name, value in axis.items() if value == coordinate]
        arms.append(hits[0] if len(hits) == 1 else "ambiguous")
    return tuple(arms)


def arms_of(surface, parent, item, size, screen):
    """`(x_arm, y_arm, disc_x, disc_y)` for either surface, so a row is classified once."""
    arms = (dropdown_arms(item, size, screen) if surface == "dropdown"
            else menutree.origin_arms(parent, item, size, screen))
    return arms + tuple(arm != "ambiguous" for arm in arms)


# ---- the tree, as offsets that translate with the frame ---------------------
def tree_model(win):
    """Every popup PyFiji's bar can show, as offsets from the window's own position.

    Returned per subject: the surface, the label path, the size Qt will give the popup, and
    the rect its parent item occupies **in its parent's coordinates** -- the bar's for a
    drop-down, the drop-down's for a submenu. Everything here translates with the frame, which
    is what makes a park arithmetic (#112's method, with `win.move` in place of `SetWindowPos`).

    The bar offset is measured off the shown window rather than assumed, because it is the one
    number a frame style could move: `bar.mapToGlobal` minus `win.pos()`, i.e. what the title
    bar and border cost.
    """
    from PySide6.QtCore import QPoint
    bar = win.menubar
    bar_at = bar.mapToGlobal(QPoint(0, 0)) - win.pos()
    subjects = []
    for index, action in enumerate(bar.actions()):
        menu = action.menu()
        if menu is None:
            continue
        rect = bar.actionGeometry(action)
        label = _label(action)
        # BAND_HEIGHT and not the action rect's height: Qt's rect is the whole 20 px
        # footprint and Windows hangs a drop-down off the 19 px band. `_dropdown_origin`
        # does the same, and a model that took the rect would predict a pixel low.
        subjects.append(dict(
            key=str(index), surface="dropdown", path=label,
            action=action, menu=menu, parent=bar,
            item=(bar_at.x() + rect.left(), bar_at.y() + rect.top(),
                  bar_at.x() + rect.left() + rect.width(),
                  bar_at.y() + rect.top() + fiji_menubar.BAND_HEIGHT),
            size=(menu.sizeHint().width(), menu.sizeHint().height())))
        for sub_index, sub_action in enumerate(menu.actions()):
            sub = sub_action.menu()
            if sub is None:
                continue
            item = menu.actionGeometry(sub_action)
            subjects.append(dict(
                key=f"{index}.{sub_index}", surface="submenu",
                path=f"{label} > {_label(sub_action)}", action=sub_action,
                menu=sub, parent=menu, of=str(index),
                of_size=(menu.sizeHint().width(), menu.sizeHint().height()),
                item=(item.left(), item.top(),
                      item.left() + item.width(), item.top() + item.height()),
                size=(sub.sizeHint().width(), sub.sizeHint().height())))
    return subjects


def _label(action):
    """The label a person sees: Qt's mnemonic `&` out, a real one left in."""
    return action.text().replace("&&", "\0").replace("&", "").replace("\0", "&")


def predict(subjects, park, screen):
    """Where every popup would land at `park`, by the rules alone -- no window shown.

    `{key: (origin_or_None, parent_rect_or_None, item_rect)}` -- keyed on the **index** path,
    never the label, for the reason `COLUMNS` gives. With the origin None where
    `Ij1Menu._clamped` would decline it (off the monitor's top or left, where Qt's answer is
    left standing). The drop-down's predicted rect is what a submenu's is measured against,
    so this cascades exactly as the shown tree does -- and a submenu whose drop-down was
    declined has no predictable state at all, which is a None rather than a guess.
    """
    px, py = park
    out = {}
    for subject in subjects:
        offset = subject["item"]
        if subject["surface"] == "dropdown":
            item = (px + offset[0], py + offset[1], px + offset[2], py + offset[3])
            origin = fiji_menubar.dropdown_origin(item, subject["size"], screen)
            out[subject["key"]] = (_declined(origin, screen), None, item)
            continue
        parent_origin, _, _ = out[subject["of"]]
        if parent_origin is None:
            out[subject["key"]] = (None, None, None)
            continue
        ox, oy = parent_origin
        pw, ph = subject["of_size"]
        parent = (ox, oy, ox + pw, oy + ph)
        item = (ox + offset[0], oy + offset[1], ox + offset[2], oy + offset[3])
        origin = fiji_menubar.submenu_origin(parent, item, subject["size"], screen)
        out[subject["key"]] = (_declined(origin, screen), parent, item)
    return out


def _declined(origin, screen):
    """`Ij1Menu._clamped`'s answer: None where the rule would leave Qt's standing."""
    if origin[0] < screen[0] or origin[1] < screen[1]:
        return None
    return origin


#: The three arms the ticket names, each with the surface it belongs to and the reason it
#: needed a park at all. Order is the order the sweep visits them, after the control.
TARGETS = (
    ("flip-left+up", "submenu", ("flip-left", "up"),
     "submenu_origin's mirror on BOTH axes: nothing in a tree at its default position runs "
     "out of room right and below at once (#112 had to move Fiji's frame for the same cell)"),
    ("flip-left+monitor-bottom", "submenu", ("flip-left", "monitor-bottom"),
     "the same mirror with the vertical one failing too, so the popup goes to the monitor's "
     "bottom -- the cell #24 added and #112 filled, and Qt's answer here is the same pixel"),
    ("third-branch-mirror", "dropdown", ("mirror-left", "monitor-bottom"),
     "dropdown_origin's third branch as #114 corrected it: it fits neither below nor above, "
     "and the sideways slide would overrun the monitor, so it mirrors about its bar item"),
)

#: Where the sweep starts, and the round that says the ordinary arms still agree. Chosen to
#: be a position somebody would actually leave the window at rather than solved for anything:
#: `dropdown_origin`'s first branch and `submenu_origin`'s `right`/`down` for nearly every
#: popup in the tree, which is the control the three solved parks are read against.
CONTROL_PARK = (120, 80)


def solve_park(subjects, target, screen, frame, avoid=(), step=8):
    """The first park, in a fixed scan order, that puts some popup in `target`'s arm.

    Deterministic and re-derivable rather than a search of the desktop: y outer, x inner,
    `step` px, over the parks that keep the whole main window on `screen`, taking the first
    hit in tree order. The subject it was solved on is recorded beside the park, because a
    park is only a park *for* a subject -- #112's method, and the reason a `NO PARK` is a
    statement about this tree rather than about how hard anybody looked.

    Three conditions, and the third is the one that stops a park being worthless. The arm has
    to match on **both** axes; the rule must not decline the case (or Qt's answer stands and
    there is nothing of ours to read); and it must **discriminate on both axes** -- a case
    where two of the rule's own formulas give the same pixel is not a specimen for either of
    them, which is `menutree.origin_discriminates`' whole subject.
    """
    _, surface, want, _ = target
    of_surface = [s for s in subjects
                  if s["surface"] == surface and s["key"] not in avoid]
    for y in range(screen[1], screen[3] - frame[1] + 1, step):
        for x in range(screen[0], screen[2] - frame[0] // 2, step):
            park = (x, y)
            got = predict(subjects, park, screen)
            for subject in of_surface:
                origin, parent, item = got[subject["key"]]
                if item is not None and item[2] > screen[2]:
                    continue                # the bar item itself must be on this monitor
                if origin is None:
                    continue
                if surface == "dropdown":
                    arms = dropdown_arms(item, subject["size"], screen)
                    disc = tuple(arm != "ambiguous" for arm in arms)
                else:
                    arms = menutree.origin_arms(parent, item, subject["size"], screen)
                    disc = menutree.origin_discriminates(parent, item, subject["size"],
                                                        screen)
                if arms == want and all(disc):
                    return park, subject["key"], subject["path"]
    return None, None, None


# ---- the round -------------------------------------------------------------
def sweep(ijpath, out=sys.stdout):
    """Every popup in the tree, at the control park and at one park per target arm.

    Returns `(rows, env)`. Each round moves the window with everything closed, then opens each
    drop-down and each of its submenus in turn, reads three positions per popup and closes it
    again.
    """
    from PySide6.QtCore import QEvent, QObject, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from pyfiji.ij1 import prefs

    class ShowWatcher(QObject):
        """Qt's own answer, taken before `Ij1Menu.showEvent` has run.

        An event filter is delivered ahead of the widget's own handler, so `pos()` here is
        what `QMenuPrivate::popup` chose. That is the only reading that can tell *our move
        stood* from *Qt was going to put it there anyway*, and without it every agreeing row
        would read as evidence.
        """

        def __init__(self):
            super().__init__()
            self.at = {}

        def eventFilter(self, obj, event):
            if event.type() == QEvent.Type.Show:
                self.at[obj] = (obj.pos().x(), obj.pos().y())
            return False

    app = QApplication.instance() or QApplication([])
    prefs.set_home_dir(ijpath)
    prefs.load()
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    win.move(*CONTROL_PARK)
    win.show()
    QApplication.processEvents()
    QTest.qWait(50)
    screen = _primary(app)
    subjects = tree_model(win)
    watcher = ShowWatcher()
    for subject in subjects:
        subject["menu"].installEventFilter(watcher)

    frame = (win.frameGeometry().width(), win.frameGeometry().height())
    plan = [(CONTROL_PARK, "control", None)]
    # Two specimens per arm where the tree has two, because one cannot say whether what the
    # arm shows is a property of the **branch** or of that one popup -- #108's second-specimen
    # rule, which is what turned "the right edge" from a guess about `Plugins` into a fact
    # about the branch. Where there is no second, the shortfall is printed as a sentence with
    # the bound in it rather than left to be inferred from a count.
    for target in TARGETS:
        used = set()
        for nth in ("", " (second specimen)"):
            park, key, path = solve_park(subjects, target, screen, frame, avoid=used)
            if park is None:
                print(f"ONE SPECIMEN ONLY for {target[0]}: no other popup in this tree "
                      f"reaches that arm at any park on this monitor" if used else
                      f"NO PARK for {target[0]}: no popup in this tree reaches that arm at "
                      f"any park on this monitor", file=out)
                break
            used.add(key)
            plan.append((park, target[0] + ("-2" if nth else ""), key))
            print(f"park {park} for {target[0]}{nth}, solved on {path} ({key})", file=out)

    rows, missed = [], []
    for park, why, _wanted_on in plan:
        rows.extend(_round(QTest, Qt, win, subjects, watcher, park, why, screen,
                           missed, out))
    # A park is solved from the rule and the tree's offsets, so a park that does not put its
    # subject in the arm it was solved for is a **loud** failure and never a quiet pass: it
    # says the model and the shown tree disagree, which is the one thing that would make the
    # whole round agree with itself.
    for _park, why, wanted_on in plan:
        if wanted_on is None:
            continue
        got = next((r for r in rows if r["why"] == why and r["key"] == wanted_on), None)
        target = next(t for t in TARGETS if t[0] == why.removesuffix("-2"))
        if got is None or (got["x_arm"], got["y_arm"]) != target[2]:
            print(f"PARK MISSED its arm: {why} on {wanted_on} landed in "
                  f"{got and (got['x_arm'], got['y_arm'])}, wanted {target[2]}", file=out)
            missed.append(f"{why}:{wanted_on}")
    win.hide()
    env = _env(app, win, subjects, plan, rows, screen)
    print(f"SWEEP {len(rows)} readings over {len(plan)} parks, "
          f"{len(missed)} problems", file=out)
    return rows, env, missed


def _round(QTest, Qt, win, subjects, watcher, park, why, screen, missed, out):
    """One park: open every drop-down and each of its submenus once, read it, close it.

    The window is moved with everything closed, because a popup already up would keep the
    position it was placed at and the row would describe a park that no longer exists.
    A subject that will not open is a **row of the round's report** naming which one it was
    and never a silent absence -- measuring.md's rule from #110, and the reason the shortfall
    is printed as a subject rather than left to be worked out from a count.
    """
    from PySide6.QtWidgets import QApplication
    win.move(*park)
    QApplication.processEvents()
    QTest.qWait(30)
    rows = []
    for subject in [s for s in subjects if s["surface"] == "dropdown"]:
        if not _open_dropdown(QTest, Qt, win, subject):
            missed.append(f"{why}:{subject['path']}")
            print(f"  NOT SHOWN {subject['path']} at park {park}: the bar refused to "
                  f"open it in three attempts", file=out)
            continue
        rows.append(_read(QTest, subject, watcher, park, why, screen))
        for sub in [s for s in subjects if s.get("of") == subject["key"]]:
            if _open_submenu(QTest, Qt, sub):
                rows.append(_read(QTest, sub, watcher, park, why, screen))
                sub["menu"].hide()
                QApplication.processEvents()
            else:
                missed.append(f"{why}:{sub['path']}")
                print(f"  NOT SHOWN {sub['path']} at park {park}: never highlighted, or "
                      f"highlighted and did not open", file=out)
        subject["menu"].hide()
        QApplication.processEvents()
    return [r for r in rows if r is not None]


def _open_dropdown(QTest, Qt, win, subject, tries=3):
    """`QMenuBar::mousePressEvent`'s door, retried -- measuring.md's #110 rule.

    A synthetic Qt press on our own bar, so nothing is delivered to anybody's application.
    Retried because asking again costs nothing when it works and only a failing subject pays.
    """
    from PySide6.QtWidgets import QApplication
    bar, menu = win.menubar, subject["menu"]
    for _ in range(tries):
        rect = bar.actionGeometry(subject["action"])
        QTest.mouseClick(bar, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         rect.center())
        QApplication.processEvents()
        QTest.qWait(10)
        if menu.isVisible():
            return True
        menu.hide()
    return False


def _open_submenu(QTest, Qt, subject, tries=3):
    """`QMenu::keyPressEvent`'s door: walk the parent's rows and press Right on the one.

    By highlighted action rather than by a count of `Key_Down`s, because Qt skips separators
    and disabled rows -- so `n` presses is not row `n` and a count would silently read a
    neighbour. Bounded, and a subject that never highlights is recorded rather than waited on.
    """
    from PySide6.QtWidgets import QApplication
    parent, menu, action = subject["parent"], subject["menu"], subject["action"]
    if not parent.isVisible():
        return False
    for _ in range(tries):
        for _ in range(2 * len(parent.actions()) + 2):
            if parent.activeAction() is action:
                break
            QTest.keyClick(parent, Qt.Key.Key_Down)
        if parent.activeAction() is not action:
            continue
        QTest.keyClick(parent, Qt.Key.Key_Right)
        QApplication.processEvents()
        QTest.qWait(10)
        if menu.isVisible():
            return True
    return False


def _read(QTest, subject, watcher, park, why, screen):
    """One popup's three positions, plus the state they are a function of.

    Read twice, `settled` recording whether the second agreed: a window that moves *after*
    the show event would be the finding, and one reading could not see it.
    """
    from PySide6.QtWidgets import QApplication
    menu = subject["menu"]
    QApplication.processEvents()
    QTest.qWait(15)
    first = window_rect(menu)
    QTest.qWait(40)
    QApplication.processEvents()
    win_rect = window_rect(menu)
    if win_rect is None:
        return None
    parent = subject["parent"]
    if subject["surface"] == "submenu":
        geo = parent.geometry()
        parent_rect = (geo.left(), geo.top(), geo.left() + geo.width(),
                       geo.top() + geo.height())
        rect = parent.actionGeometry(subject["action"])
        at = parent.mapToGlobal(rect.topLeft())
        item = (at.x(), at.y(), at.x() + rect.width(), at.y() + rect.height())
    else:
        parent_rect = None
        rect = parent.actionGeometry(subject["action"])
        at = parent.mapToGlobal(rect.topLeft())
        item = (at.x(), at.y(), at.x() + rect.width(),
                at.y() + fiji_menubar.BAND_HEIGHT)
    size = (menu.width(), menu.height())
    rule = menu._windows_origin()
    x_arm, y_arm, disc_x, disc_y = arms_of(subject["surface"], parent_rect, item, size,
                                          screen)
    qt_at = watcher.at.get(menu, (None, None))
    geo = menu.geometry()
    row = dict(key=subject["key"],
               park_x=park[0], park_y=park[1], why=why, surface=subject["surface"],
               path=subject["path"], w=size[0], h=size[1],
               item_l=item[0], item_t=item[1], item_r=item[2], item_b=item[3],
               parent_l=_or_dash(parent_rect, 0), parent_t=_or_dash(parent_rect, 1),
               parent_r=_or_dash(parent_rect, 2), parent_b=_or_dash(parent_rect, 3),
               mon_l=screen[0], mon_t=screen[1], mon_r=screen[2], mon_b=screen[3],
               x_arm=x_arm, y_arm=y_arm, disc_x=int(disc_x), disc_y=int(disc_y),
               # How far our answer is from Qt's, per axis. A zero is the reading saying it
               # cannot witness the move on that axis whatever it landed on -- the same
               # thing `disc_*` says about the rule's own arms, asked of the other toolkit.
               dx="-" if rule is None else rule[0] - qt_at[0],
               dy="-" if rule is None else rule[1] - qt_at[1],
               qt_x=qt_at[0], qt_y=qt_at[1],
               rule_x=_or_dash(rule, 0), rule_y=_or_dash(rule, 1),
               qt_l=geo.left(), qt_t=geo.top(),
               win_l=win_rect[0], win_t=win_rect[1], win_r=win_rect[2], win_b=win_rect[3],
               settled="yes" if first == win_rect else f"moved {first}->{win_rect}")
    row["verdict"] = verdict(row)
    return row


def _or_dash(pair, index):
    return "-" if pair is None else pair[index]


def verdict(row):
    """Which of the three positions the window actually landed on.

    ==================  =====================================================
    `ours-stood`        Windows' rect is the rule's answer and Qt wanted
                        another pixel -- the move happened and it was visible
    `ambiguous`         all three agree, so the reading evidences neither
    `ours-overridden`   Qt's answer is what stood
    `rule-declined`     `_windows_origin` returned None, by design
    `elsewhere`         none of the three, which would be the finding
    ==================  =====================================================
    """
    landed = (int(row["win_l"]), int(row["win_t"]))
    qt = (row["qt_x"], row["qt_y"])
    qt = None if qt[0] in (None, "-", "") else (int(qt[0]), int(qt[1]))
    if row["rule_x"] in ("-", "", None):
        return "rule-declined" if landed == qt else "declined-and-moved"
    rule = (int(row["rule_x"]), int(row["rule_y"]))
    if landed == rule:
        return "ambiguous" if landed == qt else "ours-stood"
    return "ours-overridden" if landed == qt else "elsewhere"


def _primary(app):
    """The primary monitor as an exclusive `(l, t, r, b)`.

    This sweep stays on it. The second screen here is 150% and Qt reports device-independent
    geometry, so a rule measured in Windows' physical pixels has an unmeasured conversion in
    front of it there -- named in the env table rather than swept and quietly believed.
    """
    g = app.primaryScreen().geometry()
    return (g.left(), g.top(), g.left() + g.width(), g.top() + g.height())


def _env(app, win, subjects, plan, rows, screen):
    """What this reading is a reading *of*, one key per row.

    The tree's own shape and the sizes of the popups the parks were solved on are here so a
    changed install expires the reference loudly (measuring.md's #110 rule) rather than
    reading as PyFiji having moved a window.
    """
    from PySide6 import __version__ as pyside_version
    from PySide6.QtCore import qVersion
    env = [("qt", qVersion()), ("pyside6", pyside_version),
           ("main_window", f"{win.width()}x{win.height()}"),
           ("primary_monitor", "{},{},{},{}".format(*screen)),
           ("screens", " | ".join(
               f"{s.geometry().getRect()} dpr={s.devicePixelRatio()}" for s in app.screens())),
           ("dropdowns", str(sum(1 for s in subjects if s["surface"] == "dropdown"))),
           ("submenus", str(sum(1 for s in subjects if s["surface"] == "submenu"))),
           ("readings", str(len(rows))),
           ("parks", " | ".join(f"{p}:{why}" for p, why, _ in plan)),
           ("tallest_popup", str(max(s["size"][1] for s in subjects))),
           ("scroll_clamp", "unexercised: no popup in this tree overflows this monitor"
                            if all(s["size"][1] <= screen[3] - screen[1] for s in subjects)
                            else "EXERCISED")]
    for _, why, key in plan:
        if key is None:
            continue
        subject = next(s for s in subjects if s["key"] == key)
        env.append((f"solved_on:{why}",
                    f"{subject['path']} ({key}) at "
                    f"{subject['size'][0]}x{subject['size'][1]}"))
    for name in ("ours-stood", "ambiguous", "ours-overridden", "rule-declined", "elsewhere"):
        env.append((f"verdict:{name}", str(sum(1 for r in rows if r["verdict"] == name))))
    return env


# ---- files ----------------------------------------------------------------
def write(rows, env):
    for path, columns, table in ((ROWS, COLUMNS, rows),
                                 (ENV, ("key", "value"),
                                  [dict(key=k, value=v) for k, v in env])):
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            writer = csv.DictWriter(handle, columns, delimiter="\t",
                                    lineterminator="\n", extrasaction="raise")
            writer.writeheader()
            writer.writerows(table)


def read(path=ROWS):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def report(rows=None, out=sys.stdout):
    """Re-derive every row's rule answer from the row's own state, offline.

    This is what the suite asserts and what makes the committed file evidence rather than a
    log: the state each popup was shown in is in the row, so `dropdown_origin` and
    `submenu_origin` can be re-run against it with no Qt and no window -- and the reading it
    is held to is **Windows'** `GetWindowRect`, not Qt's opinion of where it put things.
    """
    rows = read() if rows is None else rows
    bad, census = [], {}
    for row in rows:
        item = tuple(int(row[f"item_{k}"]) for k in "ltrb")
        screen = tuple(int(row[f"mon_{k}"]) for k in "ltrb")
        size = (int(row["w"]), int(row["h"]))
        if row["surface"] == "dropdown":
            origin, parent = fiji_menubar.dropdown_origin(item, size, screen), None
        else:
            parent = tuple(int(row[f"parent_{k}"]) for k in "ltrb")
            origin = fiji_menubar.submenu_origin(parent, item, size, screen)
        landed = (int(row["win_l"]), int(row["win_t"]))
        arms = arms_of(row["surface"], parent, item, size, screen)
        cell = (row["surface"], arms[0], arms[1])
        census.setdefault(cell, [0, 0, 0])
        census[cell][0] += 1
        # `str` because this runs on both a fresh sweep's rows, where the deltas are ints,
        # and a re-read of the TSV, where every cell is a string.
        census[cell][1] += str(row["dx"]) not in ("-", "0")
        census[cell][2] += str(row["dy"]) not in ("-", "0")
        if row["rule_x"] != "-" and (int(row["rule_x"]), int(row["rule_y"])) != origin:
            bad.append(f"{row['path']} at {row['park_x']},{row['park_y']}: the shown menu "
                       f"was placed at {row['rule_x']},{row['rule_y']} and the rule "
                       f"re-derived from this row says {origin}")
        elif row["rule_x"] != "-" and landed != origin:
            bad.append(f"{row['path']} at {row['park_x']},{row['park_y']}: rule {origin}, "
                       f"Windows put the window at {landed}")
        if row["settled"] != "yes":
            bad.append(f"{row['path']} at {row['park_x']},{row['park_y']}: {row['settled']}")
        if row["verdict"] == "elsewhere":
            bad.append(f"{row['path']} at {row['park_x']},{row['park_y']}: landed on none of "
                       f"Qt's answer, ours or a declined rule")
    # Per branch and not per subject, and the two right-hand columns are the point: a cell
    # where Qt's own answer is the same pixel as ours cannot witness the move however many
    # readings it has, so "12 readings" and "12 readings, none of which can tell" are
    # different facts and this prints both.
    for cell in sorted(census):
        total, x_says, y_says = census[cell]
        print(f"  {cell[0]:9s} {cell[1]:12s} {cell[2]:16s} {total:4d} readings, "
              f"Qt differs on x in {x_says:4d}, on y in {y_says:4d}", file=out)
    tally = {}
    for row in rows:
        tally[row["verdict"]] = tally.get(row["verdict"], 0) + 1
    print("  " + ", ".join(f"{name} {count}" for name, count in sorted(tally.items())),
          file=out)
    print(f"ORIGINS {len(rows)} shown popups, {tally.get('ours-stood', 0)} of them where the "
          f"window landed on our answer and Qt wanted another pixel, {len(bad)} findings",
          file=out)
    for line in bad:
        print(f"  {line}", file=out)
    return not bad


def findings(fresh, old, missed=()):
    """Diff a fresh round against the committed mapping `(why, key) -> row` offline."""
    remaining = dict(old)
    bad = []
    for msg in missed:
        bad.append(f"missed: {msg}")
    for row in fresh:
        was = remaining.pop((row["why"], row["key"]), None)
        if was is None:
            bad.append(f"new-reading: {row['why']}:{row['path']}")
            continue
        for column in COLUMNS:
            if str(row[column]) != str(was[column]):
                bad.append(f"changed: {row['why']}:{row['path']} {column} "
                           f"{was[column]} -> {row[column]}")
    for why, key in remaining:
        bad.append(f"gone: {why}:{key}")
    return bad


def check(ijpath, out=sys.stdout):
    """Re-take the round and diff it against the committed file, row for row."""
    fresh, _, missed = sweep(ijpath, out=out)
    old = {(r["why"], r["key"]): r for r in read()}
    found = findings(fresh, old, missed)
    print(f"CHECK {len(fresh)} readings, {len(found)} findings", file=out)
    for line in found[:40]:
        print(f"  {line}", file=out)
    if len(found) > 40:
        print(f"  ... {len(found) - 40} more", file=out)
    return not found


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ijpath = None
    for i, arg in enumerate(argv):
        if arg == "--ijpath" and i + 1 < len(argv):
            ijpath = argv[i + 1]
        elif arg.startswith("--ijpath="):
            ijpath = arg.split("=", 1)[1]
    if "--report" in argv:
        return 0 if report() else 1
    if "--check" in argv:
        if not ijpath:
            print("--check needs --ijpath: the tree's rows come off the install")
            return 2
        return 0 if check(ijpath) else 1
    if "--sweep" in argv:
        if not ijpath:
            print("--sweep needs --ijpath: the tree's rows come off the install")
            return 2
        rows, env, missed = sweep(ijpath)
        write(rows, env)
        print(f"wrote {ROWS.name} and {ENV.name}")
        return 0 if report(rows) and not missed else 1
    print(__doc__.splitlines()[0])
    print("  --sweep | --check | --report")
    return 2


if __name__ == "__main__":
    sys.exit(main())
