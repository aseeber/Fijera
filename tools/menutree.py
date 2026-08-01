"""Measure every drop-down and submenu Fiji lays out, and hold PyFiji to it (#73).

    python tools/menutree.py --predict --ijpath C:/Utility/Fiji.app
    python tools/menutree.py --measure            # HITL: eight clicks, writes the TSVs
    python tools/menutree.py --check --ijpath C:/Utility/Fiji.app

`menus.py` used to say *"the shortcuts here are incomplete, so no drop-down's width is
a measurement"*. The shortcut table is complete now, so this is the tool that removes the
excuse: it reads the **granted** geometry of all 115 popups off the running Fiji and
diffs PyFiji's Qt layout against it, row rect for row rect.

WHY EIGHT CLICKS, AND WHY ONLY EIGHT
------------------------------------
`tools/menupopup.py` records the ladder and where it stops: `GetMenuItemRect` on a
*closed* popup returns TRUE with a degenerate rect, and nothing on this desktop can open
a menu-bar drop-down — not `keybd_event`, not `WM_SYSCOMMAND`/`SC_KEYMENU`, not
`java.awt.Robot` from inside Fiji — because `AwtMenu::AddItem` passes the peer pointer as
`lpNewItem` under `MF_OWNERDRAW`, so no Fiji menu item is a *string* in the `HMENU` and
there is no mnemonic to match. The last rung is somebody's index finger.

What is new here is that the finger is needed **once per top-level menu and no more**.
#23's `MN_SELECTITEM` / `MN_OPENHIERARCHY` address a `#32768` window, which is why they
cannot open a drop-down — but once a person has opened one, every submenu under it is
reachable by message, to any depth, with no synthetic input at all. Eight clicks buy 107
submenus. Neither message activates anything (that is `MN_BUTTONUP`), so walking a tree
whose items have real listeners is safe.

WHAT IT CANNOT READ, AND WHY THAT IS THE REDACTION ANSWER
---------------------------------------------------------
Nothing in the `HMENU` is a label, for the same `MF_OWNERDRAW` reason. So this reference
is **geometry keyed by index path** — `5.3.2` is item 2 of item 3 of `Plugins` — and the
labels come from `docs/wayfinder/command-inventory.tsv`, joined at write time. That falls
out well for `File ▸ Open Recent`, whose fifteen rows are one teammate's absolute paths:
they are the widest labels in the tree and no byte of them can be committed. Windows never
tells us what they say, only how wide it made them, and the inventory already writes them
`<recent N>`.

THE PREDICTION IS MADE FIRST, ON PURPOSE
----------------------------------------
`--predict` needs no Fiji: `popup_item_width` over the inventory's own labels and
accelerator strings, `popup_width`'s two pads, `popup_height` and `scrolled_popup_height`.
So all 115 widths are falsifiable claims *before* the launch rather than readings after
it — which is the only arrangement in which agreement means anything. The advances behind
them are GDI's, and #17's finding that Java2D's are identical is what makes one table
serve both applications; `--check` re-asserts that over all 1158 distinct strings rather
than the eight bar labels it was measured on.

TWO TREES, AND THEY DO NOT SHARE AN INDEX PATH
----------------------------------------------
An index path is positional, so any tree that is one row out is renamed from that row
onward.

    Fiji's live bar        47 rows in `Plugins`. The thing being measured.
    command-inventory.tsv  47 -- the same rows, re-measured in #105.
    PyFiji's own tree      46 -- has `TurboReg `, lacks `Install PlugIn...` (#74).

`--check` therefore pairs the reference with PyFiji by **label path**, not index path:
**50 of the 115 popups** sit at a different index in the two trees, so an index-keyed
comparison would hold fifty popups against their neighbour and report confident nonsense
about widths that are in fact right.

**It was three trees, and that is the more instructive state.** `command-inventory.tsv` was
measured before `TurboReg_-2.0.1.jar` was installed, so it held 46 rows for a *second*
reason and every index path past `Plugins ▸ Transform` named its neighbour. What stood in
was `reconcile_with_install`, splicing the install's extra row in from PyFiji's own tree
before the prediction, with `join_verdict` making Windows re-check every splice — a
reference leaning, however carefully, on the subject under test. Re-measuring
([#105](https://github.com/aseeber/PyFiji/issues/105)) removed the lean. The alignment stays
because the next third-party jar recreates the state; today it inserts nothing, and
`tools/install_drift.py --ijpath <install>` is the cheap check for whether that is still
true.
"""
import csv
import ctypes as C
import ctypes.wintypes as W
import difflib
import io
import os
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from menupopup import (DROPDOWN_DONE, DROPDOWN_MARKER, MENUITEMINFOW,  # noqa: E402
                       MFT_SEPARATOR, MIIM_SUBMENU, MIIM_TYPE, MN_CANCELMENUS,
                       client_rect, find_frame, monitor_rect, open_hierarchy,
                       open_popups, rect_tuple, u32, window_rect)
from pyfiji import fiji_menubar                                     # noqa: E402
from pyfiji.ij1 import menus                                        # noqa: E402

INVENTORY = "docs/wayfinder/command-inventory.tsv"
GEOMETRY = "docs/wayfinder/menu-geometry.tsv"
ROWS = "docs/wayfinder/menu-geometry-rows.tsv"
BAR = "docs/wayfinder/menu-geometry-bar.tsv"

GEOMETRY_COLUMNS = ("index_path", "path", "join", "depth", "rows", "items",
                    "separators", "win_w", "win_h", "client_w", "client_h",
                    "inset_x", "inset_y", "at_x", "at_y",
                    "mon_l", "mon_t", "mon_r", "mon_b", "scrolled")
ROW_COLUMNS = ("index_path", "idx", "kind", "x", "y", "w", "h")

BAR_LABELS = ("File", "Edit", "Image", "Process", "Analyze", "Plugins",
              "Window", "Help")

#: How long to wait for a submenu to appear after `MN_OPENHIERARCHY`, and how long for
#: the person's click. The first is generous because a jar-fed submenu of 40 rows is
#: still only a `WM_MEASUREITEM` per row; the second is a human.
CHILD_TIMEOUT = 1.5
CLICK_TIMEOUT = 900.0


# --------------------------------------------------------------------------
# THE INVENTORY'S OWN TREE, WHICH SUPPLIES THE LABELS AND THE PREDICTION
# --------------------------------------------------------------------------
def nested_inventory(path=INVENTORY):
    """Fiji's own measurement as a nested tree, one node per structural item.

    Built with a stack over document order and the `depth` column rather than by splitting
    `path` on ` > `, because a label may contain anything — including the trailing space
    that `command-inventory.tsv` carries verbatim for three rows and the `trailing` column
    marks.

    Nested rather than flat because an index path is **positional**, so anything that adds
    a row renumbers every sibling after it and every descendant of those siblings. That is
    not hypothetical here; see `reconcile_with_install`.

    The `<popup>` menu is dropped: the image canvas's popup hangs off no `MenuBar` and is
    [#72](https://github.com/aseeber/PyFiji/issues/72)'s surface, with a placement rule
    and a builder of its own.
    """
    roots = [{"kind": "submenu", "label": label, "accel": "", "items": []}
             for label in BAR_LABELS]
    stack = {}
    for row in csv.DictReader(io.open(path, encoding="utf-8"), delimiter="\t"):
        if row["menu"] == "<popup>":
            continue
        depth = int(row["depth"])
        parent = roots[BAR_LABELS.index(row["menu"])] if depth == 1 else stack[depth - 1]
        # `label` already carries any trailing space -- `Spirals `, `chess `, `New ` --
        # and `trailing` is the *marker* that says so, kept because a TSV cannot show one.
        # Appending on the flag doubles it, which reads as a 4 px measurement error.
        node = {"kind": row["kind"], "label": row["label"], "accel": row["accel_text"],
                "items": [] if row["kind"] == "submenu" else None}
        if len(parent["items"]) != int(row["idx"]):
            raise SystemExit(f"{path} is not in document order at {row['path']} "
                             f"{row['idx']}: got position {len(parent['items'])}")
        parent["items"].append(node)
        if row["kind"] == "submenu":
            stack[depth] = node
    return roots


def flatten(roots):
    """`({index_path: rows}, {index_path: label path})` — the walk's own keying.

    An **index path** — `5.36.1` is item 1 of item 36 of `Plugins` — is the key, and a
    label path is only a column. That is not fastidiousness: `Plugins` holds **two**
    submenus both titled `Utilities`, ij1's 23-row one at index 2 and Fiji's 8-row one at
    index 36, so a dict keyed on the label path silently merges them into one 31-row popup
    and predicts a width for a menu that does not exist.
    """
    tree, paths = {}, {}

    def walk(node, index_path, label_path):
        paths[index_path] = label_path
        tree[index_path] = [(i, c["kind"], c["label"], c["accel"])
                            for i, c in enumerate(node["items"])]
        for i, child in enumerate(node["items"]):
            if child["items"] is not None:
                walk(child, f"{index_path}.{i}", label_path + " > " + child["label"])

    for i, root in enumerate(roots):
        walk(root, str(i), root["label"])
    return tree, paths


def inventory_tree(path=INVENTORY):
    """`flatten(nested_inventory())` — the committed measurement, keyed for the walk."""
    return flatten(nested_inventory(path))


def generated_tree():
    """PyFiji's own generated bar as the same nested shape, for the reconciliation only.

    `menus.menu_bar()` and not `MainWindow`, because this is wanted by `--predict`, which
    must not need Qt: the prediction is the falsifiable half and it has to be runnable
    before anything is launched or shown.
    """
    def node(item):
        items = getattr(item, "items", None)
        return {"kind": "submenu" if items is not None
                        else ("separator" if item.label in ("-", "") else "item"),
                "label": item.label, "accel": "",
                "items": [node(c) for c in items] if items is not None else None}

    return [{"kind": "submenu", "label": menu.label, "accel": "",
             "items": [node(item) for item in menu.items]}
            for menu in menus.menu_bar().menus]


def reconcile_with_install(roots, mine, drift, label_path=""):
    """Splice into the inventory any row the **install** has and the measurement has not.

    **It inserts nothing today, and it is kept for the state it was written for.**
    `command-inventory.tsv` was measured before `TurboReg_-2.0.1.jar` was installed, so
    Fiji's `Plugins` had 47 rows where the inventory had 46. An index path is positional, so
    that one row renamed **every** popup from `Plugins ▸ Utilities` onward — ~10 submenus and
    their descendants measured under their neighbour's name, with every width still looking
    plausible. #105 re-measured, which is the better repair; this is what holds the reference
    together in between, for the next jar somebody drops into `plugins/`. It was always a
    *reported* splice rather than a silent one: `--predict` and `--measure` both print what
    was inserted and the reference records the verdict per popup.

    Three things bound how much this is trusted to do.

    **It only ever inserts.** Aligned per menu on the label sequence, an `insert` opcode is
    a row the install has, and it is taken; a `delete` is a row PyFiji has not built yet
    ([#74](https://github.com/aseeber/PyFiji/issues/74)'s four) and the inventory's row
    stands; a `replace` is a disagreement an insertion cannot explain, so **nothing is
    invented** — `File ▸ Open Recent`'s fifteen redacted labels against fifteen real paths
    is exactly that shape, and `live_recent_rows` is what handles it.

    **The position is a consequence of a verified rule, not a guess.** PyFiji's jar-row
    order is #69's `String.compareTo` on the jar file name, checked against this install by
    `tools/jar_plugins.py --check --ijpath`, so `TurboReg ` landing between `Transform` and
    `Utilities` is that rule's output.

    **And Windows re-checks it.** `join_verdict` compares each popup's row count and
    separator positions against what the `HMENU` reports, so a splice in the wrong place
    fails the measurement rather than surviving it.

    Recursion follows the aligned *pairs* and not a label lookup, because `Plugins` has two
    submenus called `Utilities`.
    """
    theirs, ours = roots["items"], mine["items"]
    out, pairs = [], []
    matcher = difflib.SequenceMatcher(a=[c["label"] for c in theirs],
                                     b=[c["label"] for c in ours], autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                out.append(theirs[i1 + k])
                pairs.append((theirs[i1 + k], ours[j1 + k]))
        elif tag == "insert":
            for child in ours[j1:j2]:
                out.append(child)
                drift.append((label_path, child["label"]))
        else:                                   # delete, replace -- keep the measurement
            out.extend(theirs[i1:i2])
    roots["items"] = out
    counterpart = {id(t): m for t, m in pairs}
    for child in out:
        mate = counterpart.get(id(child))
        if child["items"] is not None and mate is not None and mate["items"] is not None:
            reconcile_with_install(child, mate, drift,
                                   label_path + " > " + child["label"]
                                   if label_path else child["label"])
    return drift


def gdi_advances(strings, face="Arial", px=menus.MENU_FONT_SIZE):
    """GDI's advance for each string, which #17 established is Java2D's `stringWidth`.

    `native_menubar` owns the `HFONT`, including the sign of `lfHeight` — positive is the
    cell height and returns the *12 px* advances, which is the easiest way to measure the
    wrong thing here.

    **Its own `user32` handle, not this module's.** `WinDLL` returns a fresh object per
    call, so `argtypes` are per instance: `menupopup` declares `GetDC` as returning an
    `HDC` where `native_menubar` leaves it at the default `int`, and handing a typed
    handle to an untyped `SelectObject` raises `OverflowError: int too long to convert`
    for any handle above 2^31. One ctypes binding per DLL per module, and never crossed.
    """
    import native_menubar
    gdi, user = native_menubar.gdi, native_menubar.u32
    hdc = user.GetDC(0)
    hf = native_menubar._hfont(face, px)
    old = gdi.SelectObject(hdc, hf)
    out = {}
    for s in strings:
        size = W.SIZE()
        gdi.GetTextExtentPoint32W(hdc, s, len(s), C.byref(size))
        out[s] = size.cx
    gdi.SelectObject(hdc, old)
    gdi.DeleteObject(hf)
    user.ReleaseDC(0, hdc)
    return out


def live_recent_rows(rows):
    """`rows` with `<recent N>` replaced by the paths this machine's preferences hold.

    The one popup whose width cannot be predicted from anything committed: `File ▸ Open
    Recent`'s fifteen rows are absolute paths on a company drive, and they are the widest
    labels in the tree by a long way — one is 150-odd characters. `command-inventory.tsv`
    redacts them and `tools/command_survey.py` does the same, so the committed reference
    predicts 106 px for a popup Fiji draws at four figures.

    So this popup is predicted from the **install**, the way `tools/bridge_rows.py --check
    --ijpath` regenerates its rows: `menus.open_recent_menu()` reads the same preferences
    ij1 does, nothing is written down, and the prediction becomes real. With no `--ijpath`
    and no preferences the rows stay redacted and the popup is reported as unpredictable
    rather than quietly predicted wrong.
    """
    if not any(label.startswith("<recent ") for _, _, label, _ in rows):
        return rows
    menus.menu_bar()                 # builds the tree, so `_recent` exists to be read
    live = menus.open_recent_menu()
    if live is None or len(live.items) != len(rows):
        return rows
    return [(idx, kind, item.label, accel)
            for (idx, kind, _, accel), item in zip(rows, live.items)]


def predict(tree, screen_height=None):
    """`{index_path: (client_w, win_h, rows, scrolled)}` from the rules alone.

    `client_w` rather than a window width because that is what `popup_width` returns —
    every item rect spans the popup's client — where `popup_height` returns the *window*
    height, insets included. The asymmetry is in those two functions and is kept here
    rather than papered over, because the measurement reports both and a reader who
    assumes symmetry is 6 px out on every row.
    """
    tree = dict(tree)
    for index_path in list(tree):
        tree[index_path] = live_recent_rows(tree[index_path])
    strings = {s for rows in tree.values() for _, _, label, accel in rows
               for s in (label, accel) if s}
    adv = gdi_advances(sorted(strings))
    out = {}
    for index_path, rows in tree.items():
        requests = [fiji_menubar.popup_item_width(adv[label],
                                                 adv[accel] if accel else None)
                    for _, kind, label, accel in rows if kind != "separator"]
        if not requests:
            continue
        heights = [fiji_menubar.POPUP_SEPARATOR_H if kind == "separator"
                   else fiji_menubar.POPUP_ITEM_H for _, kind, _, _ in rows]
        natural = fiji_menubar.popup_height(heights)
        granted = (fiji_menubar.scrolled_popup_height(heights, screen_height)
                   if screen_height else natural)
        separator = any(kind == "separator" for _, kind, _, _ in rows)
        out[index_path] = (fiji_menubar.popup_width(requests, separator), granted,
                           len(rows), granted != natural)
    return out


# --------------------------------------------------------------------------
# THE WALK
# --------------------------------------------------------------------------
def _hmenu_of(hwnd, timeout=0.5):
    """`MN_GETHMENU`, retried, because the window can exist before its menu is attached.

    A popup that answers 0 here is not an empty popup, and the difference matters: with the
    first version's single send, a `0` gave `GetMenuItemCount(0) == 0`, so the popup was
    recorded as having **no rows and no submenus** — which reads exactly like a leaf. That
    is how one round produced three popups where the tree has ten while printing nothing at
    all, and the seven that went missing had to be inferred afterwards.
    """
    deadline = time.time() + timeout
    while True:
        hmenu = u32.SendMessageW(hwnd, 0x01E1, 0, 0)              # MN_GETHMENU
        if hmenu or time.time() > deadline:
            return hmenu
        time.sleep(0.02)


def monitor_of(hwnd):
    """`monitor_rect`, but a window that has already gone is not an error.

    `MonitorFromWindow` returns NULL for a dead handle and `GetMonitorInfo` then fails with
    1461, `ERROR_INVALID_MONITOR_HANDLE`. That is a **race, not a fault**: a popup Windows
    closed between `open_popups` finding it and this reading it has no monitor, and the
    first version let the exception out — which lost fifteen already-measured popups and
    the operator's four clicks with them. A vanished popup is one `-` row.
    """
    if not u32.IsWindow(hwnd):
        return None
    try:
        return monitor_rect(hwnd)
    except RuntimeError:
        return None


def popup_geometry(hwnd, rect):
    """One popup's granted geometry, in its own client coordinates. No pixels.

    `measure_open_popup` in `tools/menupopup.py` is the pixel-bearing version and takes
    three `BitBlt`s per popup; 115 of those is a lot of asset for a width question, so
    this is the same `MN_GETHMENU` / `GetMenuItemRect` pair without them.

    `submenus` is read from `MIIM_SUBMENU` and is what the walk recurses on — the only
    thing the `HMENU` will tell us about an item besides its rect and whether Windows
    measured it itself.

    Returns None for a popup that is no longer a window, so the caller can record the
    absence instead of dying on it.
    """
    monitor = monitor_of(hwnd)
    if monitor is None:
        return None
    left, top, right, bottom = rect
    hmenu = _hmenu_of(hwnd)
    if not hmenu:
        return None
    origin = W.POINT(0, 0)
    u32.ClientToScreen(hwnd, C.byref(origin))
    _, _, client_w, client_h = rect_tuple(u32.GetClientRect, hwnd)
    rows, submenus = [], []
    for index in range(u32.GetMenuItemCount(hmenu)):
        info = MENUITEMINFOW()
        info.cbSize, info.fMask = C.sizeof(info), MIIM_TYPE | MIIM_SUBMENU
        u32.GetMenuItemInfoW(hmenu, index, True, C.byref(info))
        submenus.append(bool(info.hSubMenu))
        r = W.RECT()
        if not u32.GetMenuItemRect(hwnd, hmenu, index, C.byref(r)):
            rows.append((index, "unreadable", 0, 0, 0, 0))
            continue
        kind = "separator" if info.fType & MFT_SEPARATOR else "item"
        rows.append((index, kind, r.left - origin.x, r.top - origin.y,
                     r.right - r.left, r.bottom - r.top))
    return {"window": (right - left, bottom - top), "client": (client_w, client_h),
            "inset": (origin.x - left, origin.y - top), "at": (left, top),
            "monitor": monitor, "rows": rows, "submenus": submenus}


def _new_popup(chain, timeout=CHILD_TIMEOUT):
    """The one visible popup that is not already in `chain`, or None if none arrives."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        fresh = [(h, r) for h, r in open_popups(minimum=8) if h not in chain]
        if len(fresh) == 1:
            return fresh[0]
        time.sleep(0.03)
    return None


def walk(hwnd, rect, index_path, chain, out, log=sys.stdout, lost=None):
    """Measure this popup, then open and measure every submenu under it, recursively.

    Opening a sibling closes the previous sibling's whole subtree, because
    `MN_SELECTITEM` moves the highlight and Windows collapses what the old highlight had
    open — the same thing hovering does. So nothing here has to close anything, and the
    visible chain is always exactly this recursion's depth.

    **Every popup the `HMENU` claims and this does not reach is recorded in `lost`**, with
    the reason, and the round reports the count. The first version printed a line per
    failure and returned a dict whose *length* was the only summary — so a round that
    should have produced ten popups produced three, said so in a number nobody could check
    against anything, and the missing seven had to be worked out afterwards from the
    inventory. A shortfall is a finding; it should not need arithmetic to notice.
    """
    lost = [] if lost is None else lost
    geometry = popup_geometry(hwnd, rect)
    if geometry is None:
        lost.append((index_path, "popup closed before it could be read"))
        return out, lost
    out[index_path] = geometry
    for index, has_submenu in enumerate(geometry["submenus"]):
        if not has_submenu:
            continue
        if not open_hierarchy(hwnd, index):
            lost.append((f"{index_path}.{index}", "MN_OPENHIERARCHY refused"))
            continue
        child = _new_popup(chain | {hwnd})
        if child is None:
            lost.append((f"{index_path}.{index}", "no submenu appeared"))
            continue
        walk(child[0], child[1], f"{index_path}.{index}", chain | {hwnd}, out, log, lost)
    return out, lost


def bar_shape(rows):
    """`(row count, separator positions)` — the identity of a drop-down, per Windows.

    The two things a `MF_OWNERDRAW` `HMENU` *will* answer about its items, and across the
    eight menu-bar drop-downs the pair is unique: 23/(7,13,16,18,20), 16/(1,7,13),
    24/(1,8,16,18,22), 23/(11,16), 31/(7,15), 47/(7,40), 8/(5,6), 18/(1,5,9,12,15). `File`
    and `Process` are both 23 rows, so the count alone is not enough and the separators are
    not decoration.
    """
    return (len(rows), tuple(i for i, row in enumerate(rows) if row[1] == "separator"))


def which_bar_item(rect, items, monitor, geometry=None, tree=None):
    """Which bar item a drop-down hangs off — **by its shape, not by the rule under test.**

    The first version asked `dropdown_origin` where each item's drop-down would go and took
    the item that matched. That is circular, and the circularity is not academic: it sent
    **55 of `Plugins`' popups into `Window`'s keys, twice, reporting a match "by the rule"
    both times.** The arithmetic says why. `dropdown_origin`'s `y` depends only on the
    popup's height and the band, which every item shares, so `x` is the only discriminator
    — and for `Window`'s item to match, the popup has to be 675–736 px wide and flush to the
    monitor's right edge, against the 216 px the rule predicts. Windows had made the
    drop-down **multi-column**, and `dropdown_origin`'s third branch says it clamps instead.

    So a rule that is wrong does not merely fail to identify the menu; it identifies the
    wrong one confidently. Shape first, therefore: `bar_shape` against each candidate in the
    tree, which is data Windows reports and this ticket is not testing. The rule is kept as
    the second attempt and the nearest left edge as the third, and **the method is returned**
    so a round identified by a fallback is never read as one the rule agreed with.
    """
    if geometry is not None and tree is not None:
        shape = bar_shape(geometry["rows"])
        hits = [i for i in range(len(items))
                if bar_shape(tree.get(str(i), [])) == shape]
        if len(hits) == 1:
            return hits[0], "shape"
    size = (rect[2] - rect[0], rect[3] - rect[1])
    for i, item in enumerate(items):
        if fiji_menubar.dropdown_origin(item, size, monitor) == (rect[0], rect[1]):
            return i, "rule"
    nearest = min(range(len(items)), key=lambda i: abs(items[i][0] - rect[0]))
    return nearest, "nearest-edge"


def measure(tree=None, out=sys.stdout, timeout=CLICK_TIMEOUT):
    """Wait for `tools/menubar_fiji.js`, then walk whatever the person opens.

    Returns `{index_path: geometry}` plus the bar's own rects. One round per click; the
    round is announced as it completes so an interrupted walk is visible rather than
    silently short, and a menu can be clicked again to replace its rows.

    `tree` is the reconciled inventory, used only to say how many popups the round
    *should* have produced — a click that yields 3 popups where the tree has 10 is the
    thing worth seeing while the operator is still sitting there, not afterwards.
    """
    print(f"waiting for {DROPDOWN_MARKER}\n  "
          f"PYFIJI_FIJI_AT=1552,1137 ImageJ-win64.exe -- --allow-multiple "
          f"--run tools/menubar_fiji.js", file=out, flush=True)
    deadline = time.time() + timeout
    while not os.path.exists(DROPDOWN_MARKER):
        if time.time() > deadline:
            print("Fiji never wrote its marker", file=out)
            return None
        time.sleep(0.25)
    hwnd = find_frame()
    hmenu = u32.GetMenu(hwnd) if hwnd else None
    if not hmenu:
        print("no Fiji frame with a native menu bar", file=out)
        return None
    items = [rect_tuple(u32.GetMenuItemRect, hwnd, hmenu, i)
             for i in range(len(BAR_LABELS))]
    monitor = monitor_rect(hwnd)
    result = {"frame": window_rect(hwnd), "client": client_rect(hwnd),
              "monitor": monitor, "items": items, "popups": {}, "lost": []}
    print("\nFiji's menu bar:", file=out)
    for label, r in zip(BAR_LABELS, items):
        print(f"  {label:9} {r}  w={r[2] - r[0]} h={r[3] - r[1]}", file=out)
    print(f"\nOpen each menu in turn and then LEAVE THE MOUSE ALONE — every submenu "
          f"under it\nis walked by message, which takes a few seconds. Escape between "
          f"menus.\n{len(BAR_LABELS)} to go.", file=out, flush=True)

    done, deadline = set(), time.time() + timeout
    while len(done) < len(BAR_LABELS) and time.time() < deadline:
        # `menubar_fiji.js` holds the application for **fifteen minutes from launch** and
        # then `halt(0)`s regardless, deleting `DROPDOWN_MARKER` on the way out. That, and
        # not the operator's patience, is this measurement's real budget -- and without this
        # check the loop polls a dead desktop for popups until its own timeout, printing
        # nothing, which is indistinguishable from an operator who has not clicked yet. One
        # whole pass was spent that way.
        if not os.path.exists(DROPDOWN_MARKER):
            print(f"\nFiji has gone (its fifteen minutes ran out, or it exited): "
                  f"{len(done)} of {len(BAR_LABELS)} menus measured. Keeping those.",
                  file=out, flush=True)
            break
        roots = open_popups(minimum=8)
        if len(roots) != 1:
            time.sleep(0.1)
            continue
        root_hwnd, root_rect = roots[0]
        # Re-read the bar per round rather than once. The identification is
        # `dropdown_origin` against these rects, so a frame that moved between rounds would
        # match the drop-down to a *neighbouring* item and label 55 popups wrongly with no
        # fallback warning -- measuring.md's rule that ambient state belongs to the row and
        # not to the header. Recorded per round so "it did not move" is evidence.
        live = [rect_tuple(u32.GetMenuItemRect, hwnd, hmenu, i)
                for i in range(len(BAR_LABELS))]
        if live != items:
            print(f"  the menu bar MOVED: {items} -> {live}", file=out, flush=True)
            items, monitor = live, monitor_rect(hwnd)
            result["items"], result["monitor"] = items, monitor
        root = popup_geometry(root_hwnd, root_rect)
        if root is None:
            time.sleep(0.1)
            continue
        index, how = which_bar_item(root_rect, items, monitor, root, tree)
        result.setdefault("rounds", []).append(
            {"index": index, "how": how, "at": root_rect, "frame": window_rect(hwnd),
             "shape": bar_shape(root["rows"])})
        try:
            walked, lost = walk(root_hwnd, root_rect, str(index), set(), {}, out)
        except Exception as exc:                # one bad popup must not cost the round
            walked, lost = {}, [(str(index), f"{type(exc).__name__}: {exc}")]
        # A second round on the same menu **replaces** it, which `update` alone does not
        # do: the old round's descendants keep whatever keys they had, so a round that
        # walked the wrong subtree leaves 54 popups behind that the re-click cannot reach.
        for stale in [p for p in result["popups"]
                      if p == str(index) or p.startswith(f"{index}.")]:
            del result["popups"][stale]
        result["popups"].update(walked)
        result["lost"] = [(p, why) for p, why in result["lost"]
                          if not (p == str(index) or p.startswith(f"{index}."))] + lost
        done.add(index)
        u32.SendMessageW(root_hwnd, MN_CANCELMENUS, 0, 0)
        want = (sum(1 for p in tree if p == str(index) or p.startswith(f"{index}."))
                if tree else None)
        short = "" if want is None else (f" of {want}" if len(walked) != want
                                        else f" of {want}  all")
        print(f"  {BAR_LABELS[index]:9} {len(walked):3d} popups{short}"
              f"{f', {len(lost)} NOT reached' if lost else ''}"
              f"   by {how}   {len(BAR_LABELS) - len(done)} to go", file=out, flush=True)
        for where, why in lost:
            print(f"      {where}: {why}", file=out, flush=True)
        deadline = time.time() + timeout
        while open_popups(minimum=8):
            time.sleep(0.1)
    with io.open(DROPDOWN_DONE, "w", encoding="utf-8") as fh:   # lets Fiji halt(0)
        fh.write("done\n")
    return result


# --------------------------------------------------------------------------
# THE REFERENCE
# --------------------------------------------------------------------------
def join_verdict(rows, inventory_rows):
    """Whether the inventory's tree really describes the popup Windows just opened.

    The `HMENU` holds no labels — `MF_OWNERDRAW`, peer pointer as `lpNewItem` — so the
    `path` column is a **join**, not a reading, and a join on an index needs checking. It
    can go stale in a way nothing else here would notice, and it has: `TurboReg_-2.0.1.jar`
    was installed after `command-inventory.tsv` was measured
    ([#105](https://github.com/aseeber/PyFiji/issues/105)), and one extra row inside
    `Plugins` shifts every index after it, so ~35 submenus would be measured under their
    neighbour's name and every number would look plausible. The inventory has been
    re-measured, which is why the splice is now empty — this verdict is what would catch the
    next one.

    Checked on the two things Windows *does* report — the row count and which rows are
    separators. `ok`, or the way it disagrees.
    """
    if inventory_rows is None:
        return "no-inventory-row"
    if len(rows) != len(inventory_rows):
        return f"rows {len(inventory_rows)}!={len(rows)}"
    theirs = [kind == "separator" for _, kind, _, _ in inventory_rows]
    ours = [kind == "separator" for _, kind, _, _, _, _ in rows]
    return "ok" if theirs == ours else "separators-differ"


def write_reference(measured, tree, paths, geometry=GEOMETRY, rows_path=ROWS,
                    out=sys.stdout):
    """Both TSVs, in index-path order. Labels are joined in; none is written.

    A popup Windows opened at an index path the inventory has not got gets `?` rather
    than being dropped — an unexplained popup is a finding and a missing row is a silence.

    **A popup the walk failed to reach gets a row too**, with every geometry column `-` and
    the reason in `join`. measuring.md's rule about `command_inventory.js`'s separator
    filter is the same rule here: a popup that is merely absent reads to the next session
    as a popup that does not exist, and there are 115 of these — nobody is going to notice
    a hole by counting.
    """
    order = sorted(measured["popups"],
                   key=lambda p: [int(x) for x in p.split(".")])
    lost = {p: why for p, why in measured.get("lost", ())
            if p not in measured["popups"]}
    # A popup whose *parent* was never opened was never attempted either, so it appears in
    # neither list. Three went missing that way behind one unreached submenu, and only the
    # arithmetic 111 + 1 != 115 said so. Every popup the tree has and the walk has not now
    # carries a row.
    for index_path in tree:
        if index_path not in measured["popups"] and index_path not in lost:
            lost[index_path] = "parent not reached"
    with io.open(geometry, "w", encoding="utf-8", newline="\n") as gh, \
            io.open(rows_path, "w", encoding="utf-8", newline="\n") as rh:
        gh.write("\t".join(GEOMETRY_COLUMNS) + "\n")
        rh.write("\t".join(ROW_COLUMNS) + "\n")
        for index_path in order:
            g = measured["popups"][index_path]
            path = paths.get(index_path)
            heights = [fiji_menubar.POPUP_SEPARATOR_H if kind == "separator"
                       else fiji_menubar.POPUP_ITEM_H for _, kind, _, _, _, _ in g["rows"]]
            scrolled = g["window"][1] < fiji_menubar.popup_height(heights)
            gh.write("\t".join(str(v) for v in (
                index_path, path or "?",
                join_verdict(g["rows"], tree.get(index_path)),
                index_path.count(".") + 1, len(g["rows"]),
                sum(1 for r in g["rows"] if r[1] == "item"),
                sum(1 for r in g["rows"] if r[1] == "separator"),
                g["window"][0], g["window"][1], g["client"][0], g["client"][1],
                g["inset"][0], g["inset"][1], g["at"][0], g["at"][1],
                *g["monitor"], "yes" if scrolled else "no")) + "\n")
            for idx, kind, x, y, w, h in g["rows"]:
                rh.write("\t".join(str(v) for v in
                                   (index_path, idx, kind, x, y, w, h)) + "\n")
        for index_path in sorted(lost, key=lambda p: [int(x) for x in p.split(".")]):
            gh.write("\t".join([index_path, paths.get(index_path, "?"),
                                f"NOT REACHED: {lost[index_path]}",
                                str(index_path.count(".") + 1)]
                               + ["-"] * (len(GEOMETRY_COLUMNS) - 4)) + "\n")
    print(f"wrote {geometry} ({len(order)} popups measured, {len(lost)} NOT reached) "
          f"and {rows_path}", file=out)
    write_bar(measured, out=out)


def write_bar(measured, path=BAR, out=sys.stdout):
    """The ambient state every popup row was measured against, plus one row per click.

    Two kinds of row, and the second is why this file exists at all. `bar`/`frame`/`client`/
    `monitor` are what `dropdown_origin` takes as input, and without them not one drop-down
    origin in the reference can be re-derived from anything committed — measuring.md's rule
    that ambient state belongs in the asset and not in a header.

    A `round` row records **how the clicked menu was identified** (`shape`, `rule` or
    `nearest-edge`) beside the drop-down's observed origin. That is the difference between
    a reference that says *Windows put `Plugins` here* and one that says *something the rule
    could not place went here* — and on this desktop the second is the true statement for
    `Plugins`, whose drop-down goes multi-column.
    """
    columns = ("kind", "which", "how", "left", "top", "right", "bottom", "note")
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\t".join(columns) + "\n")
        for kind, which, rect in (("frame", "-", measured["frame"]),
                                 ("client", "-", measured["client"]),
                                 ("monitor", "-", measured["monitor"])):
            fh.write("\t".join(str(v) for v in (kind, which, "-", *rect, "-")) + "\n")
        for i, rect in enumerate(measured["items"]):
            fh.write("\t".join(str(v) for v in
                               ("bar", BAR_LABELS[i], "-", *rect, "-")) + "\n")
        for r in measured.get("rounds", ()):
            fh.write("\t".join(str(v) for v in
                               ("round", BAR_LABELS[r["index"]], r["how"], *r["at"],
                                f"rows={r['shape'][0]} separators={r['shape'][1]}"))
                     + "\n")
    print(f"wrote {path} ({len(measured.get('rounds', ()))} rounds)", file=out)


def read_reference(geometry=GEOMETRY, rows_path=ROWS, tree=None):
    """`(popups, rows, unreached)` — a dict per popup keyed by index path, and its rows.

    `unreached` is split out rather than left in `popups` because its geometry columns are
    all `-`: a consumer that treats them as numbers gets a `ValueError`, and one that treats
    them as zero gets a silent 0 px width. The split is the third option.

    Given `tree`, **`unreached` is derived from it** rather than only read off the file: any
    popup the tree has and the reference does not is unmeasured, whether or not a row says
    so. That is deliberately belt-and-braces — a reference written before this file learned
    to record `parent not reached` has three such holes, and a reference that goes stale
    against a changed install would grow more. A consumer must not be able to compare 111
    popups and report on 115.
    """
    popups, unreached = {}, {}
    for r in csv.DictReader(io.open(geometry, encoding="utf-8"), delimiter="\t"):
        (unreached if r["join"].startswith("NOT REACHED") else popups)[
            r["index_path"]] = r
    for index_path in (tree or ()):
        if index_path not in popups and index_path not in unreached:
            unreached[index_path] = {"index_path": index_path, "path": "?",
                                     "join": "NOT REACHED: absent from the reference"}
    rows = {}
    for r in csv.DictReader(io.open(rows_path, encoding="utf-8"), delimiter="\t"):
        rows.setdefault(r["index_path"], []).append(r)
    return popups, rows, unreached


def report_predict(tree, paths, out=sys.stdout, screen_height=1440):
    """Every popup's predicted geometry, and the measurement's verdict where there is one.

    Printed even with no reference on disk, because the prediction is the falsifiable half
    and it has to be readable before the launch rather than after it.
    """
    predicted = predict(tree, screen_height)
    print(f"PREDICTED, from the rules and the inventory's own labels "
          f"({len(predicted)} popups)", file=out)
    if os.path.exists(GEOMETRY):
        popups, _, unreached = read_reference(tree=tree)
    else:
        popups, unreached = {}, {}
    agree, disagree = 0, []
    for index_path, (client_w, win_h, rows, scrolled) in sorted(
            predicted.items(), key=lambda kv: paths.get(kv[0], "")):
        got = popups.get(index_path)
        note = ""
        if got:
            gw, gh = int(got["client_w"]), int(got["win_h"])
            if (gw, gh) == (client_w, win_h):
                agree += 1
                note = "  ok"
            else:
                disagree.append((paths.get(index_path), client_w, win_h, gw, gh))
                note = f"  MEASURED {gw}x{gh}"
        print(f"  {client_w:5d} x {win_h:5d}  {rows:3d} rows"
              f"{'  scrolled' if scrolled else '        '}  "
              f"{paths.get(index_path, index_path)}{note}", file=out)
    if popups or unreached:
        print(f"\n{agree} of {len(predicted)} predictions confirmed; "
              f"{len(popups)} popups measured, {len(unreached)} not reached", file=out)
        for path, cw, wh, gw, gh in disagree:
            print(f"  predicted {cw}x{wh}, measured {gw}x{gh}   {path}", file=out)
        for index_path in sorted(unreached, key=lambda p: [int(x) for x in p.split(".")]):
            row = unreached[index_path]
            name = row["path"] if row["path"] != "?" else paths.get(index_path, index_path)
            print(f"  UNMEASURED {name}: {row['join']}", file=out)
    return predicted


def qt_label(action):
    """What Qt will *draw* for this action, stripped back to the label alone.

    Three things sit on `text()` that no `HMENU` index carries: the accelerator after a
    `\\t`, Qt's `&` mnemonic marker, and the `&&` a literal ampersand has to be written as.
    Undoubling before dropping is the order that matters — `Memory && Threads...` is one
    ampersand on Fiji's bar and PyFiji currently draws two, which is a **width** finding and
    not a reason for the two trees to fail to line up.
    """
    if action.isSeparator():
        return "-"
    text = action.text().split("\t")[0]
    return text.replace("&&", "\x00").replace("&", "").replace("\x00", "&")


def pyfiji_popups():
    """`(win, {index_path: QMenu}, {index_path: label path})` for PyFiji's whole tree.

    Constructed and never shown — measuring.md's rule — and the index path is the position
    inside `actions()`, separators included, which is what makes it comparable to an
    `HMENU` index. The label path comes back beside it because the two trees do **not**
    share index paths yet; see `match_popups`.
    """
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from pyfiji.ui.main_window import MainWindow
    win = MainWindow()
    win.ensurePolished()
    out, paths = {}, {}

    def walk_qt(menu, index_path, label_path):
        menu.ensurePolished()
        menu.resize(menu.sizeHint())
        out[index_path] = menu
        paths[index_path] = label_path
        for index, action in enumerate(menu.actions()):
            if action.menu() is not None:
                walk_qt(action.menu(), f"{index_path}.{index}",
                        label_path + " > " + qt_label(action))

    for index, action in enumerate(win.menubar.actions()):
        if action.menu() is not None:
            walk_qt(action.menu(), str(index), qt_label(action))
    return win, out, paths


def match_popups(ref_paths, mine_paths):
    """`({ref index path: mine index path}, unmatched)` — paired by **label path**.

    The two trees cannot be compared on index paths, and saying why is most of the value.
    PyFiji is short four rows the bar has ([#74](https://github.com/aseeber/PyFiji/issues/74):
    `Tracks for TrackMate (807K)`, `N5`, `Install PlugIn...`, `*recent commands`), and an
    index path is positional — so `Install PlugIn...` alone renumbers all of `Plugins` from
    index 6 down, and a comparison keyed on the index would hold **~30 submenus against
    their neighbour**, reporting garbage widths for popups that are in fact correct while
    burying the four rows that are really missing.

    So the pairing is on the label path, which is stable under a missing sibling, and the
    four absences fall out as exactly four unmatched popups. Where a label path is not
    unique — `Plugins` has two submenus called `Utilities` — the candidates are paired in
    index order, which is the only tie-break either tree offers.
    """
    def by_label(paths):
        out = {}
        for index_path in sorted(paths, key=lambda p: [int(x) for x in p.split(".")]):
            out.setdefault(paths[index_path], []).append(index_path)
        return out

    theirs, ours = by_label(ref_paths), by_label(mine_paths)
    matched, unmatched = {}, []
    for label_path, refs in theirs.items():
        mine = ours.get(label_path, [])
        for i, ref in enumerate(refs):
            if i < len(mine):
                matched[ref] = mine[i]
            else:
                unmatched.append(ref)
    return matched, unmatched


def report_check(paths, tree=None, out=sys.stdout):
    """The reference against PyFiji's Qt layout, popup by popup and row by row.

    Three claims, and they are deliberately separate. The **advances** are GDI's for all
    1158 distinct strings, which is #17's finding taken from eight labels to the whole
    tree. The **widths** are Windows' granted client widths against Qt's item rects. The
    **rows** are every rect, which is what catches a right total made of wrong rows — a
    26 px item, a 9 px separator, and every item spanning the full client.

    Paired by label path (`match_popups`), so #74's four missing rows arrive as **four**
    row-count disagreements rather than as a fifty-popup cascade of wrong widths. Keeping
    the row-count report separate from the rect report is the same split: a popup that
    disagrees because it is missing a row is #74's, and one whose rows are the same and
    laid out differently is this ticket's.
    """
    if not os.path.exists(GEOMETRY):
        print(f"no {GEOMETRY} — run --measure first", file=out)
        return None
    popups, rows, unreached = read_reference(tree=tree)
    for index_path in sorted(unreached, key=lambda p: [int(x) for x in p.split(".")]):
        row = unreached[index_path]
        name = row["path"] if row["path"] != "?" else paths.get(index_path, index_path)
        print(f"  NOT MEASURED, so not compared: {name}  ({row['join']})", file=out)
    _win, mine, mine_paths = pyfiji_popups()
    ref_paths = {k: (popups[k]["path"] if popups[k]["path"] != "?" else paths.get(k, k))
                 for k in popups}
    matched, missing = match_popups(ref_paths, mine_paths)

    print(f"REFERENCE {len(popups)} popups against PyFiji's {len(mine)}, paired by "
          f"label path", file=out)
    for key in missing:
        print(f"  PyFiji has no popup at {ref_paths.get(key, key)}   (#74)", file=out)

    width_bad, row_bad, checked = [], [], 0
    inset = fiji_menubar.POPUP_CLIENT_INSET
    for index_path, ref in popups.items():
        menu = mine.get(matched.get(index_path))
        if menu is None:
            continue
        checked += 1
        name = ref_paths.get(index_path, index_path)
        want = int(ref["client_w"])
        ours = [menu.actionGeometry(a) for a in menu.actions()]
        ours = [r for r in ours if not r.isEmpty()]
        got = {r.width() for r in ours}
        if got != {want}:
            width_bad.append((name, want, sorted(got)))
        if menu.width() != want + 2 * inset:
            width_bad.append((name + " (window)", want + 2 * inset, menu.width()))
        theirs = rows.get(index_path, [])
        if len(theirs) != len(ours):
            row_bad.append((name, f"{len(theirs)} rows against {len(ours)}"))
            continue
        for r, q in zip(theirs, ours):
            if (int(r["w"]), int(r["h"])) != (q.width(), q.height()):
                row_bad.append((name, f"row {r['idx']} {r['w']}x{r['h']} against "
                                      f"{q.width()}x{q.height()}"))
                break
    print(f"  {checked} popups compared, {len(width_bad)} width disagreements, "
          f"{len(row_bad)} row disagreements", file=out)
    for name, want, got in width_bad[:20]:
        print(f"    width {name}: Fiji {want}, PyFiji {got}", file=out)
    for name, why in row_bad[:20]:
        print(f"    rows  {name}: {why}", file=out)
    return not (missing or width_bad or row_bad)


def tree_for(ijpath=None, out=sys.stdout):
    """The inventory's tree, reconciled against the install when there is one.

    Without `--ijpath` this is the committed measurement unchanged, and the caller is told
    so — a prediction made against a tree one row short of the running Fiji is not wrong by
    a width, it is keyed to the wrong popups from the splice point on.
    """
    roots = nested_inventory()
    if ijpath is None:
        print("no --ijpath: predicting against the committed inventory as measured.\n"
              "  If the install has gained a plugin since, every index path after it "
              "names its neighbour (#105) — `python tools/install_drift.py --ijpath "
              "<install>` is the check.", file=out)
        return flatten(roots)
    drift = reconcile_with_install(
        {"kind": "submenu", "label": "", "accel": "", "items": roots},
        {"kind": "submenu", "label": "", "accel": "", "items": generated_tree()}, [])
    if drift:
        print(f"install ahead of the inventory by {len(drift)} row(s) (#105): "
              f"spliced in, and `join` re-checks each against the HMENU.\n"
              f"  The measurement is stale — `python tools/install_drift.py --ijpath "
              f"{ijpath}` prints the re-measurement recipe.", file=out)
        for where, label in drift:
            print(f"  + {where} > {label!r}", file=out)
    else:
        print("install and inventory agree on every row; nothing spliced", file=out)
    return flatten(roots)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ijpath = None
    if "--ijpath" in argv:
        from pyfiji.ij1 import prefs
        ijpath = argv[argv.index("--ijpath") + 1]
        prefs.set_home_dir(ijpath)
        prefs.load()
    tree, paths = tree_for(ijpath)
    ok = True
    if "--measure" in argv:
        measured = measure(tree)
        if measured and measured["popups"]:
            write_reference(measured, tree, paths)
        else:
            print("nothing measured")
            ok = False
    if "--predict" in argv or "--measure" in argv:
        report_predict(tree, paths)
    if "--check" in argv:
        ok = bool(report_check(paths, tree)) and ok
    if not any(a.startswith("--") and a != "--ijpath" for a in argv):
        print(__doc__.strip().splitlines()[0])
        print("  --predict | --measure | --check")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
