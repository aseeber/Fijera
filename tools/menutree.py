"""Measure every drop-down and submenu Fiji lays out, and hold PyFiji to it (#73).

    python tools/menutree.py --predict --ijpath C:/Utility/Fiji.app
    python tools/menutree.py --drive   --ijpath C:/Utility/Fiji.app  # AFK: no operator
    python tools/menutree.py --parks   --ijpath C:/Utility/Fiji.app  # AFK: six parks, 1 launch
    python tools/menutree.py --measure            # HITL: eight clicks, writes the TSVs
    python tools/menutree.py --check --ijpath C:/Utility/Fiji.app
    python tools/menutree.py --origins            # the placement rule, offline, no Qt

`menus.py` used to say *"the shortcuts here are incomplete, so no drop-down's width is
a measurement"*. The shortcut table is complete now, so this is the tool that removes the
excuse: it reads the **granted** geometry of all 115 popups off the running Fiji and
diffs PyFiji's Qt layout against it, row rect for row rect.

TWO GESTURES, TWO INSTRUMENTS, TWO TABLES
-----------------------------------------
`--measure` waits for a **person** to open each drop-down; `--drive` opens all eight **by
message** with nobody at the desk ([#110](https://github.com/aseeber/PyFiji/issues/110)).
They are not interchangeable and the reference does not pretend they are, because
[#108](https://github.com/aseeber/PyFiji/issues/108) measured that the two gestures place
one drop-down 62 px apart: `Plugins` reaches `dropdown_origin`'s third branch, a clicked
drop-down slides clear of its own bar item there and a keyboard-opened one keeps the item's
left edge. `TPMPARAMS.rcExclude` exists to keep a popup clear of *what was clicked*, and a
keyboard-opened menu has nothing to keep clear of.

So each table records the instrument that produced it — measuring.md's rule from #94, where
a modal launch and a windowless one became two tables for the same reason:

    menu-geometry.tsv          --measure, a finger. 111 popups. THE PLACEMENT REFERENCE:
    menu-geometry-rows.tsv     a click is map #64's door, so the eight drop-down origins
    menu-geometry-bar.tsv      here are the ones fidelity is owed to.

    menu-geometry-driven.tsv        --drive, a message. 115 popups. THE ROW REFERENCE:
    menu-geometry-driven-rows.tsv   complete coverage of the tree, re-runnable with no
    menu-geometry-driven-bar.tsv    operator, and its eight origins are the keyboard's.

Merging them would have been cheaper and wrong: a mixed-provenance file cannot say which
gesture any row belongs to, and the one row where that matters is exactly the row somebody
would quote. Kept apart, the pair buys something neither could alone — **111 popups measured
twice, by two instruments, agreeing on every size and every row rect** — which is a
cross-instrument corroboration #73 had no way to state, and a second independent reading of
#108's gesture finding.

AND A THIRD ROUND, WHICH MOVES THE TREE INSTEAD OF READING IT WHERE IT SITS
---------------------------------------------------------------------------
`--parks` takes the driven round **six times in one launch**, at positions solved for rather
than chosen ([#112](https://github.com/aseeber/PyFiji/issues/112)). #111 held
`submenu_origin` to all 210 origins the two references carry and every one agreed — and then
said what those 210 do *not* evidence: two of the rule's six branch combinations, the
horizontal `>` and the clamp's own `if y < screen[1]`. Every one of those is a fact about
where the tree **sat**, not about the rule, so each is a park away.

    menu-geometry-parked.tsv        --parks, a message, six positions. THE BRANCH REFERENCE:
    menu-geometry-parked-rows.tsv   115 popups x 6 parks, with the park as a column of every
    menu-geometry-parked-bar.tsv    row, because the park is the ambient state it was read at.

The parks are `PARKS`, and each one carries the reason it exists. They are answers, not
guesses: the eight bar items translate with the frame, `dropdown_origin` places the
drop-downs, `submenu_origin` cascades below, and that model reproduces all 115 measured
origins of the driven reference — so which submenu lands in which arm is arithmetic.

Two controls ride inside the sweep rather than being appealed to. The **first park is the
reference park**, so its round has to reproduce `menu-geometry-driven.tsv` exactly; that is
what says moving somebody else's window with `SetWindowPos` changed nothing. And a popup's
**size** is a property of the tree rather than of the park, so 115 popups agreeing across six
rounds is the sweep saying it measured one tree six times.

WHY THE MESSAGE ROUTE REACHES A DROP-DOWN AT ALL
------------------------------------------------
This header used to say the last rung was somebody's index finger, on four true facts:
`GetMenuItemRect` on a *closed* popup returns TRUE with a degenerate rect; `keybd_event`,
`WM_SYSCOMMAND`/`SC_MOUSEMENU` and `java.awt.Robot` all fail here; and `AwtMenu::AddItem`
passes the peer pointer as `lpNewItem` under `MF_OWNERDRAW`, so no Fiji menu item is a
*string* in the `HMENU` and `SC_KEYMENU` has no mnemonic to match.

Every one of those is about **naming an item** to `SC_KEYMENU`, and none is about **entering
the bar**. With `wParam == 0` it matches nothing and activates the menu bar exactly as F10
does; posted arrow keys walk it and `VK_DOWN` drops the selected item — cross-process, and
without the foreground, which `SendInput` could never have. `menupopup.open_fiji_dropdown`
is that rung and `--drive` is this tool standing on it.

The other half was never in doubt: #23's `MN_SELECTITEM` / `MN_OPENHIERARCHY` address a
`#32768` window, so they cannot *open* a drop-down, but once one is open every submenu below
it is reachable by message, to any depth, with no synthetic input at all. Eight openings buy
107 submenus. Neither message activates anything (that is `MN_BUTTONUP`), so walking a tree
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
    PyFiji's own tree      48 -- has `TurboReg `, has `Install PlugIn...`, and has
                           `smFRET` from a jar installed after the round was driven.

**That third line said 46 and *"lacks `Install PlugIn...`"* until #229 ran the command and
read it.** #76 built the row; nothing here re-read the table, which is what a hand count in a
header does. Re-measured 2026-08-28 against `C:/Utility/Fiji.app`, and it moved in both
directions at once: PyFiji gained the row it lacked and gained one Fiji's own bar has too and
the reference does not, because the install has grown since. `--check --ijpath` prints all
three figures every run, so this paragraph is a reading of that output and not a second
opinion about it.

`--check` pairs the reference with PyFiji by **label path**, not index path — and the number
that used to justify it has gone to **zero**: with an install, 0 of the 115 popups sit at a
different index in the two trees, where the header said fifty. The pairing stays, and #229's
own state is why it has to. The `smFRET` row is the last row of `Plugins`, so it renumbers
nothing today; a jar landing one row higher renumbers everything below it, and label-path
pairing is what keeps `report_check` from holding fifty popups against their neighbour on the
day that happens. A justification that has to survive its own measurement going to zero is one
worth stating as the rule rather than as the count.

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
import difflib
import os
import pathlib
import sys
import time

try:
    import ctypes.wintypes as W
except (ImportError, ValueError, AttributeError):
    W = None

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from menupopup import (
    DROPDOWN_DONE,
    DROPDOWN_MARKER,
    MENUITEMINFOW,
    MFT_SEPARATOR,
    MIIM_SUBMENU,
    MIIM_TYPE,
    MN_CANCELMENUS,
    MN_GETHMENU,
    cancel_open_menus,
    client_rect,
    find_frame,
    monitor_rect,
    open_fiji_dropdown,
    open_hierarchy,
    open_popups,
    park_frame,
    rect_tuple,
    u32,
    window_rect,
)

from pyfiji import fiji_menubar
from pyfiji.ij1 import menus

#: `tools/check_sweep.py` reads this (#228). One entry per comparison this `--check` can
#: decline, as `<tag>: <what is not compared, and what would restore it>`.
#:
#: **`gated:` is [#229](https://github.com/aseeber/PyFiji/issues/229)'s answer, and what it
#: replaced was a `BARE_CHECK = "reading: report_check tracks map #140's backlog"` — a standing
#: red, declared on a premise that is false.** #229 asked whether the verdict should narrow to
#: the popups PyFiji claims to have finished. It should not, because the disagreement is not
#: about how much PyFiji has built. It is about whether there is an install to build it from.
#:
#: Measured 2026-08-28 by running both arms rather than reading either:
#:
#:     --check                                 --check --ijpath C:/Utility/Fiji.app
#:     49 popups, 62 with no popup at all      116 popups, 0 with no popup at all
#:     48 compared, 36 width, 27 row           110 and 115 compared, 0 width, 0 row-rect
#:
#: Every one of the 63 bare disagreements resolves when the install is there, and the reason is
#: structural rather than lucky: PyFiji's menu tree is *built from* the install — `menus.py`
#: reads `IJ_Props.txt`, `IJ_Prefs.txt` and the jars' own `plugins.config` — so a bare run
#: compares Fiji's measured tree against a 49-popup tree PyFiji shows nobody who has Fiji. Not
#: one of the 27 short popups is short in the other direction and not one is *wider* than the
#: reference, which is what a missing install looks like and is not what a layout defect looks
#: like. The left column is printed by every run below; the right one is an install-side reading
#: of this desktop on that date, re-derivable only with the command above it and expected to
#: move as the install does.
#:
#: So this is a **shut gate**, which is `command_survey.GATED_WITHOUT_AN_INSTALL`'s ruling over
#: the same rows — *"only asserted with `--ijpath`"* — reached again one instrument over. The red
#: is not silenced: every line it printed still prints, and the census below it is unchanged.
#: What changes is that the exit code stops carrying a verdict this run cannot form and starts
#: carrying one it can, so a real layout defect turns it red instead of joining a red that was
#: already there. Map #140's hundred-and-sixteenth caution says a silenced reference is how a
#: measurement expires unnoticed; this is the same caution's other edge, because a reference
#: that is red whatever it reads has expired too and says so to nobody.
DECLINES = (
    "reconcile: the committed inventory against the install's own tree, so a plugin added "
    "since the measurement re-keys every index path after it (#105) -- pass --ijpath",
    "gated: PyFiji's built popups against the reference, which needs the install PyFiji "
    "builds its own menu tree out of (#229) -- pass --ijpath",
)

INVENTORY = "docs/wayfinder/command-inventory.tsv"
GEOMETRY = "docs/wayfinder/menu-geometry.tsv"
ROWS = "docs/wayfinder/menu-geometry-rows.tsv"
BAR = "docs/wayfinder/menu-geometry-bar.tsv"

#: The driven round's own three files. Separate rather than merged because the two gestures
#: place one drop-down differently and a mixed table could not say which gesture a row
#: belongs to; see the module header.
DRIVEN_GEOMETRY = "docs/wayfinder/menu-geometry-driven.tsv"
DRIVEN_ROWS = "docs/wayfinder/menu-geometry-driven-rows.tsv"
DRIVEN_BAR = "docs/wayfinder/menu-geometry-driven-bar.tsv"

#: The parked round's three files ([#112](https://github.com/aseeber/PyFiji/issues/112)). One
#: file per *kind* rather than one per park, with the park as a column of every row — the park
#: is the ambient state the whole round was measured against, and measuring.md's rule is that
#: ambient state belongs to the row. Six parks in one file also make the cross-park assertions
#: expressible: a popup's size is a property of the tree and not of where the frame sits, so
#: 115 popups measured six times agreeing on every size is a claim this shape can state.
PARKED_GEOMETRY = "docs/wayfinder/menu-geometry-parked.tsv"
PARKED_ROWS = "docs/wayfinder/menu-geometry-parked-rows.tsv"
PARKED_BAR = "docs/wayfinder/menu-geometry-parked-bar.tsv"

GEOMETRY_COLUMNS = ("index_path", "path", "join", "depth", "rows", "items",
                    "separators", "win_w", "win_h", "client_w", "client_h",
                    "inset_x", "inset_y", "at_x", "at_y",
                    "mon_l", "mon_t", "mon_r", "mon_b", "scrolled")
ROW_COLUMNS = ("index_path", "idx", "kind", "x", "y", "w", "h")

BAR_LABELS = ("File", "Edit", "Image", "Process", "Analyze", "Plugins",
              "Window", "Help")

#: `click` or `message` — which gesture opened the drop-downs a round measured. Ambient
#: state, so it is a column of every row rather than a note in a header
#: (`docs/agents/measuring.md`), and it is the one thing that separates the two references:
#: the eight origins in a `click` file are the ones PyFiji owes fidelity to.
CLICKED, DRIVEN = "click", "message"

#: `GetSubMenu` comes back through a `W.HMENU` restype (unsigned) and `SendMessageW` through
#: a `c_longlong` (signed), so the two disagree about the top bit of the same handle. Mask
#: both before comparing, or the witness silently never matches on a large handle — the same
#: shape of failure as the one-ctypes-binding-per-DLL rule in `gdi_advances`.
HMENU_MASK = 0xFFFFFFFFFFFFFFFF

#: How long to wait for a submenu to appear after `MN_OPENHIERARCHY`, and how long for
#: the person's click. The first is generous because a jar-fed submenu of 40 rows is
#: still only a `WM_MEASUREITEM` per row; the second is a human.
CHILD_TIMEOUT = 1.5
CLICK_TIMEOUT = 900.0

#: The parks the sweep drives, and what each one was **solved for** rather than hoped to
#: catch ([#112](https://github.com/aseeber/PyFiji/issues/112)).
#:
#: #111 held `submenu_origin` to 210 measured origins and named exactly what those 210 do not
#: evidence: the two `flip-left`+vertical-fallback cells nothing in Fiji's tree at one park
#: reaches, the horizontal `>` (nothing lands on the monitor's right edge) and the clamp's own
#: `if y < screen[1]` (no mirror lands on the monitor's top). All three are properties of where
#: the tree *sits*, and `park_frame` moves the whole tree by whole pixels — so each is a park
#: away, and #110 measured that a submenu's origin follows its parent exactly.
#:
#: Solved offline against `menu-geometry-driven.tsv`: the eight bar items translate with the
#: frame, `dropdown_origin` places the drop-downs and `submenu_origin` cascades below, which
#: reproduces all 115 measured origins at the reference park. So these are the *answers* to
#: which park puts which submenu in which corner, and every specimen named below has an
#: ancestor chain in already-evidenced arms — a boundary specimen hanging off a boundary
#: parent would be a cascade rather than a reading.
#:
#: The box is the frame **wholly on the primary monitor**, `px 0..1935`, `py 0..1324`. The
#: second screen is 2560x1440 at 150% and a popup that wandered onto it would be measured
#: against the wrong monitor rect, which is the one input `submenu_origin` cannot be wrong
#: about and still agree.
PARKS = (
    ((1552, 1137), "THE CONTROL: the reference park, so the round must reproduce "
                   "menu-geometry-driven.tsv's 115 origins exactly"),
    ((1730, 1251), "flip-left+up x2 (Help > Examples > Macro, > JavaScript), "
                   "flip-left+monitor-bottom (Plugins > Process), "
                   "x edge (Plugins > Examples), clamp on the top (File > Save As)"),
    ((1781, 149), "flip-left+up x2 (Plugins > Labkit > Macro Recordable, "
                  "Plugins > Process), x edge x2 (Help > Examples, Plugins > HDF5), "
                  "clamp on the top (Plugins > Process)"),
    ((1823, 435), "flip-left+up x2 (Analyze > QuickPALM, Image > Stacks > Tools), "
                  "x edge (Analyze > Local Thickness), clamp on the top (Edit > Selection)"),
    ((1609, 539), "x edge x2 (Help > Examples > JavaScript, > Macro), "
                  "clamp on the top (Help > Examples > JavaScript)"),
    ((1647, 538), "flip-left+monitor-bottom (Help > Examples > JavaScript) — the only other "
                  "submenu in the tree that can reach that cell; x edge (Help > About "
                  "Plugins)"),
)

#: Why `flip-left+monitor-bottom` gets **two** specimens and no amount of searching finds a
#: third. The clamp is only reached when the mirror fails (`item_bottom + inset - height <
#: screen[1]`, so `height >= item_top + POPUP_ITEM_H + inset + 1`) and the mirror is only
#: computed when the main rule overflowed (`item_top - inset + height > screen[3]`, so
#: `height >= screen[3] + inset + 1 - item_top`). Those two cross at `item_top = 707`, so **no
#: submenu under 737 px tall can take the clamp at any park**, which is 7 of the 107. Four of
#: those seven hang off `File`, `Edit` and `Image` — the leftmost bar labels — and would need the
#: frame parked past x=2101 for the submenu to overrun the monitor's right edge as well, which is
#: outside the box above. The answer is a property of where Fiji puts its bar labels, not of the
#: search.
CLAMP_NEEDS_HEIGHT = 737

#: How many times to re-open a submenu that would not answer. **This is what the four
#: `NOT REACHED` popups were**: `Plugins ▸ Multiview Reconstruction ▸ Batch Processing`
#: closed between `_new_popup` finding it and `popup_geometry` reading it, and its three
#: descendants were therefore never attempted — one race costing four popups, on the one
#: subtree in the tree that is six deep. A transient window is a *race*, so the answer is a
#: retry rather than a wider guard.
CHILD_TRIES = 3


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
    with open(path, encoding="utf-8") as _fh:
        for row in csv.DictReader(_fh, delimiter="\t"):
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
            for (idx, kind, _, accel), item in zip(rows, live.items, strict=False)]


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
        hmenu = u32.SendMessageW(hwnd, MN_GETHMENU, 0, 0) & HMENU_MASK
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
            "monitor": monitor, "rows": rows, "submenus": submenus, "hmenu": hmenu}


def _new_popup(chain, timeout=CHILD_TIMEOUT):
    """The one visible popup that is not already in `chain`, or None if none arrives."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        fresh = [(h, r) for h, r in open_popups(minimum=8) if h not in chain]
        if len(fresh) == 1:
            return fresh[0]
        time.sleep(0.03)
    return None


def open_child(hwnd, index, chain, tries=CHILD_TRIES):
    """Open item `index`'s submenu and measure it. `(hwnd, rect, geometry, why)`.

    **The retry is what closes #73's four `NOT REACHED` popups, and the reason it is a retry
    rather than a wider guard is that all three failures here are races.** A submenu that
    would not answer `MN_OPENHIERARCHY`, one that never appeared, and one that appeared and
    was destroyed before `GetMenuItemRect` could be asked about it are three readings of the
    same transient window, and #73 lost `Plugins ▸ Multiview Reconstruction ▸ Batch
    Processing` to the third — with its three descendants going unattempted behind it,
    because a parent that was never opened has no items to walk. One race, four popups, on
    the deepest subtree in the tree.

    Asking again costs nothing when it works and `CHILD_TIMEOUT` when it does not, and only
    a failing item ever pays. It also recovers from the *previous* attempt rather than
    fighting it: if a child is still open, `_new_popup` finds exactly that one popup and
    `popup_geometry` reads it, so a retry after a slow open is a read and not a re-open.

    The `why` is the last reason rather than a list, because a subject that failed three
    ways is not three findings — and it is only ever consumed as the text of a `NOT REACHED`
    row, whose job is to name what went wrong on the attempt that finally gave up.
    """
    why = "MN_OPENHIERARCHY refused"
    for _ in range(tries):
        if not open_hierarchy(hwnd, index):
            why = "MN_OPENHIERARCHY refused"
            continue
        child = _new_popup(chain)
        if child is None:
            why = "no submenu appeared"
            continue
        geometry = popup_geometry(child[0], child[1])
        if geometry is None:
            why = "popup closed before it could be read"
            continue
        return child[0], child[1], geometry, None
    return None, None, None, why


def walk(hwnd, rect, index_path, chain, out, lost=None, geometry=None,
         tries=CHILD_TRIES):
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

    `geometry` is passed in for a popup the caller has already read, which is every popup
    but the root of the very first call: `open_child` measures a child in order to decide
    whether the open *worked*, so reading it a second time here would be a second sample of
    a window that is allowed to vanish — the identification and the recorded geometry have to
    be one reading or the round can record a popup it did not measure.
    """
    lost = [] if lost is None else lost
    if geometry is None:
        geometry = popup_geometry(hwnd, rect)
    if geometry is None:
        lost.append((index_path, "popup closed before it could be read"))
        return out, lost
    out[index_path] = geometry
    for index, has_submenu in enumerate(geometry["submenus"]):
        if not has_submenu:
            continue
        child, child_rect, child_geometry, why = open_child(hwnd, index, chain | {hwnd},
                                                            tries)
        if child_geometry is None:
            lost.append((f"{index_path}.{index}", why))
            continue
        walk(child, child_rect, f"{index_path}.{index}", chain | {hwnd}, out, lost,
             child_geometry, tries)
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


def bar_hmenus(hwnd):
    """`[HMENU]`, one per bar item, from `GetSubMenu(GetMenu(frame), i)`.

    The witness `which_bar_item` prefers to everything else, and the only identifier here
    that owes **nothing** to geometry or to the tree — Windows is being asked which of its
    own handles a bar item holds, and the answer would be the same on a blank desktop.
    """
    hmenu = u32.GetMenu(hwnd)
    return [u32.GetSubMenu(hmenu, i) & HMENU_MASK for i in range(len(BAR_LABELS))]


def which_bar_item(rect, items, monitor, geometry=None, tree=None, hmenus=None):
    """Which bar item a drop-down hangs off. `(index, how)`, strongest witness first.

    Four strengths of claim, reported as four and never as one:

        hmenu         the popup's own `MN_GETHMENU` against `GetSubMenu(GetMenu(frame), i)`.
                      Owes nothing to geometry and nothing to the inventory.
        shape         `bar_shape` against the tree — Windows' row count and separator
                      positions, which is data Windows reports and no rule here predicts.
        rule          `dropdown_origin`. **Circular**, kept only as a labelled fallback.
        nearest-edge  the closest bar item. A guess, and labelled as one.

    **`rule` is circular and the circularity is not academic**: the first version of this
    function used it alone and sent **55 of `Plugins`' popups into `Window`'s keys, twice,
    reporting a match "by the rule" both times.** The arithmetic says why.
    `dropdown_origin`'s `y` depends only on the popup's height and the band, which every item
    shares, so `x` is the only discriminator — and menu-bar items *abut*, so the `Plugins`
    item's right edge is the `Window` item's left edge. A rule that is wrong does not merely
    fail to identify the menu; it identifies the wrong one confidently.

    **`shape` was the fix and it is not enough either, which is why `hmenu` is now first**
    ([#110](https://github.com/aseeber/PyFiji/issues/110)). Two failures it cannot see. It
    needs the tree, so it inherits every way an index path can go stale — one jar dropped into
    `plugins/` renumbers `Plugins` and the shape lookup then asks about the wrong candidate.
    And it is *silent* rather than wrong when the pair is not unique: `File` and `Process` are
    both 23 rows, so the count alone never separated them and only the separators do. With the
    keyboard route the stakes rose again, because `--drive` walks *to* an item and needs to
    check it arrived at the one it aimed for — a question `shape` answers from the same tree
    the walk is indexed by, and `hmenu` answers from Windows.

    `MN_GETHMENU` is also the only witness that survives the popup window being **recycled**:
    walking the bar hands the next drop-down the same `hwnd`, so nothing about the window
    identifies the menu inside it.
    """
    if hmenus and geometry is not None and geometry.get("hmenu"):
        hits = [i for i, h in enumerate(hmenus) if h == geometry["hmenu"]]
        if len(hits) == 1:
            return hits[0], "hmenu"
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


def await_frame(out=sys.stdout, timeout=CLICK_TIMEOUT):
    """Wait for `tools/menubar_fiji.js`'s marker; `(hwnd, hmenu)` or `(None, None)`.

    Shared by both rounds because both stand on the same launch, and factored out for the
    same reason `dropdown_probe_verdict` was: a branch that only runs with a real desktop
    under it is a branch no test can reach, and #109 found three surviving mutants in exactly
    that position in `command_survey`'s reporting.
    """
    print(f"waiting for {DROPDOWN_MARKER}\n  "
          f"PYFIJI_FIJI_AT=1552,1137 .venv/Scripts/python.exe "
          f"tools/fiji_locks.py --launch tools/menubar_fiji.js", file=out, flush=True)
    deadline = time.time() + timeout
    while not os.path.exists(DROPDOWN_MARKER):
        if time.time() > deadline:
            print("Fiji never wrote its marker", file=out)
            return None, None
        time.sleep(0.25)
    hwnd = find_frame()
    hmenu = u32.GetMenu(hwnd) if hwnd else None
    if not hmenu:
        print("no Fiji frame with a native menu bar", file=out)
        return None, None
    return hwnd, hmenu


def bar_state(hwnd, hmenu):
    """The ambient state a round's every row is measured against, read in one place."""
    return {"frame": window_rect(hwnd), "client": client_rect(hwnd),
            "monitor": monitor_rect(hwnd),
            "items": [rect_tuple(u32.GetMenuItemRect, hwnd, hmenu, i)
                      for i in range(len(BAR_LABELS))]}


def measure(tree=None, out=sys.stdout, timeout=CLICK_TIMEOUT):
    """Wait for `tools/menubar_fiji.js`, then walk whatever the person opens.

    Returns `{index_path: geometry}` plus the bar's own rects. One round per click; the
    round is announced as it completes so an interrupted walk is visible rather than
    silently short, and a menu can be clicked again to replace its rows.

    `tree` is the reconciled inventory, used only to say how many popups the round
    *should* have produced — a click that yields 3 popups where the tree has 10 is the
    thing worth seeing while the operator is still sitting there, not afterwards.

    **Kept HITL on purpose, now that `drive` exists.** A click is
    [map #64](https://github.com/aseeber/PyFiji/issues/64)'s door and the two gestures place
    `Plugins`' drop-down 62 px apart (#108), so this is the round whose eight origins PyFiji
    owes fidelity to. What `drive` replaces is not this — it is the *coverage* half.
    """
    hwnd, hmenu = await_frame(out, timeout)
    if hwnd is None:
        return None
    state = bar_state(hwnd, hmenu)
    items, monitor = state["items"], state["monitor"]
    hmenus = bar_hmenus(hwnd)
    result = dict(state, gesture=CLICKED, popups={}, lost=[])
    print("\nFiji's menu bar:", file=out)
    for label, r in zip(BAR_LABELS, items, strict=False):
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
        index, how = which_bar_item(root_rect, items, monitor, root, tree, hmenus)
        record_round(result, index, how, root_hwnd, root_rect, root, hwnd, tree, out,
                     len(BAR_LABELS) - len(done) - 1)
        done.add(index)
        u32.SendMessageW(root_hwnd, MN_CANCELMENUS, 0, 0)
        deadline = time.time() + timeout
        while open_popups(minimum=8):
            time.sleep(0.1)
    with open(DROPDOWN_DONE, "w", encoding="utf-8") as fh:   # lets Fiji halt(0)
        fh.write("done\n")
    return result


def record_round(result, index, how, root_hwnd, root_rect, root, hwnd, tree, out, to_go):
    """Walk one open drop-down into `result`, replacing anything a previous round left.

    Shared by both gestures, because everything below the drop-down is the same
    measurement whichever way it was opened — the gesture changes where Windows *puts* the
    drop-down and nothing about the rows inside it, which is the whole reason the two
    references can be diffed against each other at all.

    **A second round on the same menu replaces it, which `update` alone does not do.** #73
    promised that clicking a menu again would replace its rows; the previous round's
    *descendants* kept whatever keys they had, so a round that walked the wrong subtree left
    54 popups behind that the re-click could not reach. Every key at or under `index` is
    evicted first, from `lost` as well as from `popups`.

    The eviction tests `p == str(index) or p.startswith(f"{index}.")` rather than
    `p.startswith(str(index))`, and the difference is currently **inert**: `index` is a bar
    item, so it is one digit, and every top-level key is one digit too. It is written the
    careful way for the day the bar has more than ten menus, when `1` would swallow `10`. A
    mutation to the loose form survives, and this paragraph is why rather than a missing test.
    """
    result.setdefault("rounds", []).append(
        {"index": index, "how": how, "at": root_rect, "frame": window_rect(hwnd),
         "shape": bar_shape(root["rows"])})
    try:
        walked, lost = walk(root_hwnd, root_rect, str(index), set(), {}, geometry=root)
    except Exception as exc:                    # one bad popup must not cost the round
        walked, lost = {}, [(str(index), f"{type(exc).__name__}: {exc}")]
    for stale in [p for p in result["popups"]
                  if p == str(index) or p.startswith(f"{index}.")]:
        del result["popups"][stale]
    result["popups"].update(walked)
    result["lost"] = [(p, why) for p, why in result["lost"]
                      if not (p == str(index) or p.startswith(f"{index}."))] + lost
    # `3 popups of 10` rather than `3 popups`. A round that reported only the first number
    # said nothing else, and the seven missing popups had to be worked out afterwards from
    # the inventory -- while the desktop that could still have been re-walked was gone.
    want = (sum(1 for p in tree if p == str(index) or p.startswith(f"{index}."))
            if tree else None)
    short = "" if want is None else (f" of {want}" if len(walked) != want
                                     else f" of {want}  all")
    print(f"  {BAR_LABELS[index]:9} {len(walked):3d} popups{short}"
          f"{f', {len(lost)} NOT reached' if lost else ''}"
          f"   by {how}   {to_go} to go", file=out, flush=True)
    for where, why in lost:
        print(f"      {where}: {why}", file=out, flush=True)
    return walked, lost


def drive(tree=None, out=sys.stdout, timeout=CLICK_TIMEOUT):
    """The same round with nobody at the desk: all eight drop-downs opened by MESSAGE.

    `menupopup.open_fiji_dropdown` is the rung four documents said did not exist —
    `SC_KEYMENU` with `wParam == 0` matches no mnemonic and merely activates Fiji's menu bar,
    posted arrow keys walk it, `VK_DOWN` drops the selected item — and this is that rung
    carrying `menutree`'s whole round. What it buys over `measure` is not convenience:

    * **Complete coverage.** #73's one HITL pass left four popups `NOT REACHED` behind one
      race, and re-running cost a person fifteen minutes. `open_child`'s retry and a round
      nobody has to sit through together take the reference from 111 popups to 115.
    * **Re-runnability.** `--check` can be pointed at a live Fiji whenever the install
      changes, which is what turns the reference from a historical reading into a check.
    * **No foreground, and no way to click into somebody else's application.**
      `SetForegroundWindow` was refused on all 24 rows of #108's sweep and every drop-down
      opened anyway, because `WM_SYSCOMMAND` and `WM_KEYDOWN` go to a window *by handle*.

    What it does **not** replace is the placement reading. In `dropdown_origin`'s third
    branch a clicked drop-down slides clear of its own bar item and a keyboard-opened one
    keeps the item's left edge, 62 px apart (#108) — so `Plugins`' origin here is the
    keyboard's and `menu-geometry-bar.tsv`'s is the one map #64 owes fidelity to. Every other
    number in the two files is expected to agree exactly, and asserting that is the point of
    keeping both.

    **The identification is `MN_GETHMENU` even though the index was asked for.** This round
    *aims* at bar item `i`, so it could simply assume it arrived — and #108's first two passes
    are why it does not: a walk that loses one arrow key still opens *a* drop-down, and both
    passes came back with real drop-downs of Fiji's filed under their neighbours' names, in a
    table with no empty cells. `open_fiji_dropdown` waits for a popup whose own `HMENU` is the
    one it wanted, and `which_bar_item` is asked again here so the *asset* records which
    witness answered rather than the caller's intention.
    """
    hwnd, hmenu = await_frame(out, timeout)
    if hwnd is None:
        return None
    try:
        return drive_rounds(hwnd, hmenu, bar_hmenus(hwnd), tree, out)
    finally:
        cancel_open_menus()
        with open(DROPDOWN_DONE, "w", encoding="utf-8") as fh:  # lets Fiji halt(0)
            fh.write("done\n")


def drive_rounds(hwnd, hmenu, hmenus, tree, out):
    """All eight drop-downs by message, against the bar as it stands **right now**.

    Split out of `drive` so the parked sweep can take the same round at six positions in one
    launch without a second copy of it: everything about the walk is the same measurement at
    every park, and the only thing that changes is the ambient state `bar_state` reads. Which
    is also why the bar is re-read here rather than passed in — a round that carried a stale
    item rect would identify every drop-down against a bar that has moved, and
    `which_bar_item` would file 55 popups under a neighbour's name.
    """
    state = bar_state(hwnd, hmenu)
    items, monitor = state["items"], state["monitor"]
    result = dict(state, gesture=DRIVEN, popups={}, lost=[])
    print("\nFiji's menu bar:", file=out)
    for label, r in zip(BAR_LABELS, items, strict=False):
        print(f"  {label:9} {r}  w={r[2] - r[0]} h={r[3] - r[1]}", file=out)
    print(f"\nOpening all {len(BAR_LABELS)} drop-downs by message. Nobody need touch "
          f"anything.", file=out, flush=True)
    for index in range(len(BAR_LABELS)):
        # The launch's own fifteen minutes is the budget, not an operator's patience --
        # `menubar_fiji.js` halts regardless and deletes its marker on the way out, and
        # without this check a dead desktop reads exactly like a slow one.
        if not os.path.exists(DROPDOWN_MARKER):
            print(f"\nFiji has gone (its fifteen minutes ran out, or it exited): "
                  f"{index} of {len(BAR_LABELS)} menus measured. Keeping those.",
                  file=out, flush=True)
            break
        root_hwnd, root_rect, note = open_fiji_dropdown(hwnd, index)
        if root_hwnd is None:
            result["lost"].append((str(index), f"no drop-down opened: {note}"))
            print(f"  {BAR_LABELS[index]:9} NO DROP-DOWN: {note}", file=out,
                  flush=True)
            continue
        root = popup_geometry(root_hwnd, root_rect)
        if root is None:
            result["lost"].append((str(index), "drop-down closed before it was read"))
            print(f"  {BAR_LABELS[index]:9} closed before it could be read",
                  file=out, flush=True)
            continue
        found, how = which_bar_item(root_rect, items, monitor, root, tree, hmenus)
        if found != index:
            # A finding, not a warning. It is the shape of the two passes #108 threw
            # away, and the only reason it is visible here is that the round asks a
            # witness rather than trusting where it aimed.
            print(f"  AIMED at {BAR_LABELS[index]} and got "
                  f"{BAR_LABELS[found]} (by {how}) — recording it as "
                  f"{BAR_LABELS[found]}", file=out, flush=True)
        record_round(result, found, how, root_hwnd, root_rect, root, hwnd, tree, out,
                     len(BAR_LABELS) - index - 1)
        cancel_open_menus()
    return result


def drive_parks(tree=None, out=sys.stdout, timeout=CLICK_TIMEOUT, parks=PARKS,
                on_round=None):
    """`{park: round}` — the same driven round at each of `PARKS`, in ONE launch (#112).

    What this buys is the three things #111 could not evidence, and it buys them by arithmetic
    rather than by hoping Fiji's tree happens to contain a specimen: `park_frame` moves the
    whole tree by whole pixels, #110 measured that a submenu's origin follows its parent
    exactly, so the arm any given submenu lands in is a *computable* function of the park. See
    `PARKS` for what each one was solved for.

    **Every park is another 107 readings, not only its own specimens.** So the sweep is also a
    widening of the reference in measuring.md's sense — six rounds of the whole tree, which is
    what makes the cross-park assertions available: a popup's size is a property of the tree
    and not of the park, and the first park is the reference park, so the control is *inside*
    the sweep rather than being an appeal to a file taken months ago.

    The marker is checked before every park for the reason `drive` checks it before every
    drop-down: the launch's fifteen minutes is the budget, and a park that never happened is a
    park missing from the file rather than a park measured against a dead desktop. `on_round`
    is called as each park finishes so the reference grows a park at a time — the same reason,
    one level out: a sweep that only wrote at the end would leave nothing behind at all.
    """
    hwnd, hmenu = await_frame(out, timeout)
    if hwnd is None:
        return None
    hmenus = bar_hmenus(hwnd)
    was = window_rect(hwnd)
    rounds = {}
    try:
        for (px, py), why in parks:
            if not os.path.exists(DROPDOWN_MARKER):
                print(f"\nFiji has gone: {len(rounds)} of {len(parks)} parks measured. "
                      f"Keeping those.", file=out, flush=True)
                break
            frame = park_frame(hwnd, px, py)
            # The park is recorded as what Windows GAVE, not as what was asked for. A frame
            # that landed elsewhere would put every specimen in a different arm, and a
            # reference whose park column said the request would be describing a desktop that
            # never existed.
            if frame[:2] != (px, py):
                print(f"\nPARK asked for ({px},{py}) and got {frame[:2]} — recording what "
                      f"it got; the solved specimens are for ({px},{py})", file=out)
            park = f"{frame[0]},{frame[1]}"
            print(f"\n=== PARK {park}   {why}", file=out, flush=True)
            rounds[park] = dict(drive_rounds(hwnd, hmenu, hmenus, tree, out), park=park,
                                asked=f"{px},{py}", why=why)
            if on_round is not None:
                on_round(park, rounds[park])
    finally:
        cancel_open_menus()
        park_frame(hwnd, *was[:2])          # leave it where the launch put it
        with open(DROPDOWN_DONE, "w", encoding="utf-8") as fh:  # lets Fiji halt(0)
            fh.write("done\n")
    return rounds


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
                    bar_path=BAR, out=sys.stdout, park=None, append=False):
    """Both TSVs, in index-path order. Labels are joined in; none is written.

    A popup Windows opened at an index path the inventory has not got gets `?` rather
    than being dropped — an unexplained popup is a finding and a missing row is a silence.

    **A popup the walk failed to reach gets a row too**, with every geometry column `-` and
    the reason in `join`. measuring.md's rule about `command_inventory.js`'s separator
    filter is the same rule here: a popup that is merely absent reads to the next session
    as a popup that does not exist, and there are 115 of these — nobody is going to notice
    a hole by counting.

    `park` writes one round of the parked sweep: the frame's own top-left as the first column
    of every row, and `append` puts the next park in the same file behind the same header. The
    park is ambient state and therefore a column (measuring.md), and it is the **measured**
    top-left rather than the requested one — `park_frame` asks Windows to move somebody else's
    window and what it recorded has to be what it got.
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
    prefix = () if park is None else (park,)
    named = () if park is None else ("park",)
    mode = "a" if append else "w"
    with open(geometry, mode, encoding="utf-8", newline="\n") as gh, \
            open(rows_path, mode, encoding="utf-8", newline="\n") as rh:
        if not append:
            gh.write("\t".join(named + GEOMETRY_COLUMNS) + "\n")
            rh.write("\t".join(named + ROW_COLUMNS) + "\n")
        for index_path in order:
            g = measured["popups"][index_path]
            path = paths.get(index_path)
            heights = [fiji_menubar.POPUP_SEPARATOR_H if kind == "separator"
                       else fiji_menubar.POPUP_ITEM_H for _, kind, _, _, _, _ in g["rows"]]
            scrolled = g["window"][1] < fiji_menubar.popup_height(heights)
            gh.write("\t".join(str(v) for v in (
                *prefix, index_path, path or "?",
                join_verdict(g["rows"], tree.get(index_path)),
                index_path.count(".") + 1, len(g["rows"]),
                sum(1 for r in g["rows"] if r[1] == "item"),
                sum(1 for r in g["rows"] if r[1] == "separator"),
                g["window"][0], g["window"][1], g["client"][0], g["client"][1],
                g["inset"][0], g["inset"][1], g["at"][0], g["at"][1],
                *g["monitor"], "yes" if scrolled else "no")) + "\n")
            for idx, kind, x, y, w, h in g["rows"]:
                rh.write("\t".join(str(v) for v in
                                   (*prefix, index_path, idx, kind, x, y, w, h)) + "\n")
        for index_path in sorted(lost, key=lambda p: [int(x) for x in p.split(".")]):
            gh.write("\t".join([*prefix, index_path, paths.get(index_path, "?"),
                                f"NOT REACHED: {lost[index_path]}",
                                str(index_path.count(".") + 1), *(["-"] * (len(GEOMETRY_COLUMNS) - 4))]) + "\n")
    print(f"wrote {geometry} ({len(order)} popups measured, {len(lost)} NOT reached) "
          f"and {rows_path}{'' if park is None else f'   park {park}'}", file=out)
    write_bar(measured, path=bar_path, out=out, park=park, append=append)


def write_bar(measured, path=BAR, out=sys.stdout, park=None, append=False):
    """The ambient state every popup row was measured against, plus one row per click.

    Two kinds of row, and the second is why this file exists at all. `bar`/`frame`/`client`/
    `monitor` are what `dropdown_origin` takes as input, and without them not one drop-down
    origin in the reference can be re-derived from anything committed — measuring.md's rule
    that ambient state belongs in the asset and not in a header.

    A `round` row records **how the menu was identified** (`hmenu`, `shape`, `rule` or
    `nearest-edge`) beside the drop-down's observed origin. That is the difference between
    a reference that says *Windows put `Plugins` here* and one that says *something the rule
    could not place went here* — four strengths of claim, and the third is circular.

    And a `gesture` column on **every** row, because the gesture is the one piece of ambient
    state that changes a reading in this file: `click` and `message` place `Plugins`'
    drop-down 62 px apart (#108). Constant per file by construction, and a column rather than
    a header for measuring.md's reason — ambient state belongs to the row, or a consumer
    reading one line has to know which file it came out of.
    """
    columns = ("kind", "which", "how", "gesture", "left", "top", "right", "bottom", "note")
    gesture = measured.get("gesture", CLICKED)
    prefix = () if park is None else (park,)
    named = () if park is None else ("park",)
    with open(path, "a" if append else "w", encoding="utf-8", newline="\n") as fh:
        if not append:
            fh.write("\t".join(named + columns) + "\n")
        for kind, which, rect in (("frame", "-", measured["frame"]),
                                 ("client", "-", measured["client"]),
                                 ("monitor", "-", measured["monitor"])):
            fh.write("\t".join(str(v) for v in
                               (*prefix, kind, which, "-", gesture, *rect, "-")) + "\n")
        for i, rect in enumerate(measured["items"]):
            fh.write("\t".join(str(v) for v in
                               (*prefix, "bar", BAR_LABELS[i], "-", gesture, *rect, "-"))
                     + "\n")
        for r in measured.get("rounds", ()):
            fh.write("\t".join(str(v) for v in
                               (*prefix, "round", BAR_LABELS[r["index"]], r["how"], gesture,
                                *r["at"],
                                f"rows={r['shape'][0]} separators={r['shape'][1]}"))
                     + "\n")
    print(f"wrote {path} ({len(measured.get('rounds', ()))} rounds, gesture={gesture})",
          file=out)


#: The `join` `read_reference` writes for a popup the **tree** has and the reference file
#: carries no row for at all, as against `NOT REACHED: popup closed before it could be read`,
#: which the file records about itself. Spelled once because `report_check` has to tell the two
#: apart ([#229](https://github.com/aseeber/PyFiji/issues/229)): the second is a reading that was
#: attempted and failed, and the parent's row count still counts that row; the first is a
#: reference that has gone stale against an install which has grown a submenu since, and the
#: parent's row count in the file cannot include it.
ABSENT_FROM_THE_REFERENCE = "NOT REACHED: absent from the reference"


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
    with open(geometry, encoding="utf-8") as _fh:
        for r in csv.DictReader(_fh, delimiter="\t"):
            (unreached if r["join"].startswith("NOT REACHED") else popups)[
                r["index_path"]] = r
    for index_path in (tree or ()):
        if index_path not in popups and index_path not in unreached:
            unreached[index_path] = {"index_path": index_path, "path": "?",
                                     "join": ABSENT_FROM_THE_REFERENCE}
    rows = {}
    with open(rows_path, encoding="utf-8") as _fh:
        for r in csv.DictReader(_fh, delimiter="\t"):
            rows.setdefault(r["index_path"], []).append(r)
    return popups, rows, unreached


def read_parked_reference(geometry=PARKED_GEOMETRY, rows_path=PARKED_ROWS, tree=None):
    """`{park: (popups, rows, unreached)}` — the parked sweep split back into its rounds.

    One file per kind with a `park` column, so this groups rather than globbing: a round is a
    park and nothing in the file is keyed by index path alone. Park order is the file's, which
    is `PARKS`' order, so the control comes first and a reader that takes the first round gets
    the one that has to reproduce the driven reference.
    """
    by_park = {}
    with open(geometry, encoding="utf-8") as _fh:
        for r in csv.DictReader(_fh, delimiter="\t"):
            popups, _rows, unreached = by_park.setdefault(r["park"], ({}, {}, {}))
            (unreached if r["join"].startswith("NOT REACHED") else popups)[
                r["index_path"]] = r
    with open(rows_path, encoding="utf-8") as _fh:
        for r in csv.DictReader(_fh, delimiter="\t"):
            by_park[r["park"]][1].setdefault(r["index_path"], []).append(r)
    for _park, (popups, _rows, unreached) in by_park.items():
        for index_path in (tree or ()):
            if index_path not in popups and index_path not in unreached:
                unreached[index_path] = {"index_path": index_path, "path": "?",
                                         "join": ABSENT_FROM_THE_REFERENCE}
    return by_park


#: The one popup in this tree whose reference **expires without anybody touching the repo**:
#: `File ▸ Open Recent`'s fifteen rows are one teammate's absolute paths, so its width is a
#: reading of `IJ_Prefs.txt` at one moment and not a property of the tree. Named as a tuple
#: rather than tested for by shape, so a second member has to be argued for.
EXPIRES_WITH_THE_PREFERENCES = ("File > Open Recent",)


def expired(popups, predicted, paths):
    """`{index_path: why}` for popups whose reference is a reading of state that has moved.

    **#73's clicked reference has expired here and the failure named the wrong culprit**,
    which is the whole reason this function exists rather than a tolerance. Its
    `File ▸ Open Recent` row recorded a 1223 px popup — fifteen absolute paths, one of them
    150-odd characters — and this machine's recent list is now fifteen paths of 97 characters
    apiece, so the same rules predict 732. The comparison reported that as
    *`File > Open Recent  assert (1223, 26) == (732, 26)`*, which reads as **PyFiji laying a
    popup out 491 px too narrow** and is not what happened at all: nothing about PyFiji or
    about the rules changed, somebody opened some files.

    `docs/agents/measuring.md` prescribes the shape of the answer — *"give one test the single
    job of saying the measurement has expired, so it is never spent in silence"* — and it is
    the same asymmetry trap the `command-inventory.tsv` drift note records, one asset over: a
    check borrows its direction from whichever side is the reference, and gets it backwards
    precisely when the reference is what moved.

    Three things keep this from being an allowance in disguise.

    **It cannot be spent while the widths agree.** The comparison is against what the *install*
    predicts right now, so on a machine whose recent list still matches the reference this
    returns nothing and the popup is asserted like every other.

    **It is granted to one named popup**, and only to the popup whose committed labels are
    redacted `<recent N>` — the one place in the tree where the reference *cannot* carry what
    it measured. Any other popup that disagrees is still a failure.

    **The claim is not lost, it moves to the instrument that can hold it.** `--drive` re-takes
    the whole round with no operator, so the driven reference's `Open Recent` is current and
    the width is asserted there. That is the difference the AFK round buys and the reason the
    two tables are worth keeping apart: an expired popup in a re-runnable reference is one
    command away from being a measurement again, and in a HITL one it is somebody's afternoon.
    """
    out = {}
    for index_path, row in popups.items():
        name = row["path"] if row["path"] != "?" else paths.get(index_path, index_path)
        if name not in EXPIRES_WITH_THE_PREFERENCES:
            continue
        want = predicted.get(index_path)
        if want is None:
            continue
        got = (int(row["client_w"]), int(row["win_h"]))
        if got != want[:2]:
            out[index_path] = (f"{name} was measured at {got[0]}x{got[1]} against a "
                               f"preferences file that has since changed; the install now "
                               f"predicts {want[0]}x{want[1]}. Re-take it with "
                               f"`--drive --ijpath <install>`")
    return out


#: `submenu_origin`'s branches, **per axis**, named by the formula each one uses rather than
#: by the condition that selects it. The docstring's table has four rows and the function has
#: two independent `if`s, so what it actually has is a 2x3 product; see `origin_arms`.
ORIGIN_X_ARMS = ("right", "flip-left")
ORIGIN_Y_ARMS = ("down", "up", "monitor-bottom")


def origin_case(popups, rows, index_path):
    """`submenu_origin`'s four arguments for one submenu, out of the reference alone.

    Returns `(parent_rect, item_rect, size, screen, measured_at)`, or None when the parent
    was never reached — in the clicked reference `Plugins ▸ Multiview Reconstruction ▸ Batch
    Processing` and its three descendants are exactly that, and a submenu whose parent has no
    geometry has no origin to compare.

    **Nothing here identifies a subject by geometry, which is the one way this comparison
    could quietly become circular.** The parent is `index_path`'s own prefix and the parent
    *item* is that popup's row at `index_path`'s last component — the walk's own keying, from
    the same `GetMenuItemRect` call that produced the row rects. So the pairing owes nothing
    to the rule under test and nothing to a label: `Plugins` holds two submenus called
    `Utilities` and a label-keyed pairing merges them (#110 measured 50 moved popups instead
    of 51 doing precisely this).

    The one piece of arithmetic is the item's rect in **screen** coordinates. `GetMenuItemRect`
    was recorded client-relative, so it is the parent's `at` plus its `inset` plus the row —
    which is also why the parent's *window* rect is `at` + `win_*` and not `client_*`:
    `submenu_origin`'s horizontal mirror takes the parent's window left, and the 6 px the two
    windows overlap is nothing but their two frames.
    """
    parent_path, _, index = index_path.rpartition(".")
    parent = popups.get(parent_path)
    if parent is None:
        return None
    row = next((r for r in rows.get(parent_path, ()) if r["idx"] == index), None)
    if row is None:
        return None
    child = popups[index_path]
    at_x, at_y = int(parent["at_x"]), int(parent["at_y"])
    left = at_x + int(parent["inset_x"]) + int(row["x"])
    top = at_y + int(parent["inset_y"]) + int(row["y"])
    return ((at_x, at_y, at_x + int(parent["win_w"]), at_y + int(parent["win_h"])),
            (left, top, left + int(row["w"]), top + int(row["h"])),
            (int(child["win_w"]), int(child["win_h"])),
            (int(parent["mon_l"]), int(parent["mon_t"]),
             int(parent["mon_r"]), int(parent["mon_b"])),
            (int(child["at_x"]), int(child["at_y"])))


def origin_formulas(parent, item, size, screen):
    """What **every** arm of `submenu_origin` would answer for one case, x and y apart.

    Five formulas and not five conditions: this is deliberately the half of the rule that
    says *where*, with the half that says *when* left to the function under test.
    """
    width, height = size
    inset = fiji_menubar.POPUP_CLIENT_INSET
    return ({"right": item[2] - inset, "flip-left": parent[0] + inset - width},
            {"down": item[1] - inset, "up": item[3] + inset - height,
             "monitor-bottom": screen[3] - height})


def origin_arms(parent, item, size, screen):
    """Which branch of `submenu_origin` this case lands in, `(x_arm, y_arm)`.

    **Read off the rule's answer, not off its conditions.** Each arm is one formula, so the
    arm taken is whichever formula produced the coordinate returned — which means a change to
    a *condition* moves the census instead of leaving it agreeing with itself. Re-testing
    `x + width > screen[2]` here would have made this a mirror of the code, and the mutant
    that swaps that `>` for `>=` would move the census and the rule together and be invisible.

    An arm is named only when exactly one formula gives that pixel. Where two coincide the
    case is `"ambiguous"` and evidences neither, which is `which_bar_item`'s `shape` hazard in
    another costume: a witness that cannot distinguish two answers is silent rather than wrong,
    and the honest thing is to say so instead of taking the first match.
    """
    got = fiji_menubar.submenu_origin(parent, item, size, screen)
    arms = []
    for coordinate, axis in zip(got, origin_formulas(parent, item, size, screen), strict=False):
        hits = [name for name, value in axis.items() if value == coordinate]
        arms.append(hits[0] if len(hits) == 1 else "ambiguous")
    return tuple(arms)


def origin_discriminates(parent, item, size, screen):
    """`(x, y)` — whether each axis's chosen arm is the *only* arm that gives that pixel.

    An arm agreed with by accident is not a specimen for it. Without this the census could be
    satisfied by 107 cases in which every formula coincides, and would read as coverage.

    **It is not a formality: 16 submenus in this tree cannot discriminate on the y axis no
    matter where Windows puts them.** A one-item popup is `POPUP_ITEM_H + 2 *
    POPUP_CLIENT_INSET` = 32 px tall and hangs off a 26 px row, so `down` (`item top - inset`)
    and `up` (`item bottom + inset - height`) are the same pixel *by construction* — the popup
    is exactly as tall as its own parent item plus the two frames. A census that took the first
    matching formula would have counted all sixteen as evidence for the main rule, and a test
    written on the one whose slack is zero would have claimed to settle `>` against `>=` while
    passing under either.
    """
    # Being named IS being alone, and a mutant is what said so: this used to also count the
    # formulas equal to the chosen arm's and require exactly one, which cannot ever differ --
    # `origin_arms` names an arm only when one formula matches the answer, and a named arm's
    # formula *is* the answer. The redundant half survived every test in the suite because it
    # could not change a verdict. Kept as a named predicate rather than inlined, because
    # "discriminates" is the concept the census counts and `!= "ambiguous"` is not.
    return tuple(arm != "ambiguous"
                 for arm in origin_arms(parent, item, size, screen))


def origin_slack(parent, item, size, screen):
    """`(x, y)` px of room the *main* rule had left, negative once it has overflowed.

    A **margin**, not a restatement of the branch condition, and what it is for is saying how
    tightly the reference brackets each `>` — a rule tested only on cases that miss by hundreds
    of pixels has not been tested at the place it could be wrong.

    **The two axes come out differently, and only one of them is settled.** Two submenus end
    *exactly* on the monitor's bottom edge, and one of them tells `>` from `>=`: swap the y test
    and `Plugins ▸ Labkit ▸ Macro Recordable` is placed by the mirror, 78 px up from where
    Windows put it. `Plugins ▸ Scripting` cannot, because a one-item popup is exactly
    `POPUP_ITEM_H + 2 * POPUP_CLIENT_INSET` tall and ends on the monitor's bottom, so all three
    y formulas return the same pixel. On the **x** axis nothing lands on the edge at all — the
    tightest fit is 45 px and the tightest overflow 28 — so a `>=` there agrees with all 210
    readings and that strictness stays a residue, as does the clamp's own `if y < screen[1]`,
    which needs a mirror landing exactly on the monitor's top and the four clamped popups
    overshoot it by 114 to 522 px.

    Note what that means for `origin_discriminates`: `Macro Recordable`'s *arm* is ambiguous and
    the case still settles the *condition*, because a `>=` sends it down a formula that neither
    of its two coinciding arms uses. Arm-ambiguity and condition-evidence are two questions.
    """
    inset = fiji_menubar.POPUP_CLIENT_INSET
    return (screen[2] - (item[2] - inset + size[0]),
            screen[3] - (item[1] - inset + size[1]))


def origin_census(popups, rows, paths):
    """`(census, discriminating, tightest, bad, skipped, subjects)` for one round of the tree.

    Split out of `report_origins` so the parked sweep can add six rounds' censuses together
    ([#112](https://github.com/aseeber/PyFiji/issues/112)) without a second implementation of
    the counting. The union is the whole point there: a cell with no specimen at any one park
    is not a cell with no specimen, and the residues #111 named are only closed by the parks
    that reach them.

    `subjects` maps each combination to the *set of popups* that reached it, which the union
    needs and one round does not: over six parks a cell holding seven readings could be one
    submenu measured seven times, and one subject is one specimen however many parks agree
    about it. Same hazard as `origin_discriminates` counts — a number that looks like coverage.
    """
    census, discriminating, tightest, bad, skipped, subjects = {}, {}, {}, [], [], {}
    for index_path in sorted((p for p in popups if "." in p),
                             key=lambda p: [int(x) for x in p.split(".")]):
        name = (popups[index_path]["path"] if popups[index_path]["path"] != "?"
                else paths.get(index_path, index_path))
        case = origin_case(popups, rows, index_path)
        if case is None:
            skipped.append(name)
            continue
        parent, item, size, screen, at = case
        arms = origin_arms(parent, item, size, screen)
        census[arms] = census.get(arms, 0) + 1
        subjects.setdefault(arms, set()).add(name)
        want = fiji_menubar.submenu_origin(parent, item, size, screen)
        slack = origin_slack(parent, item, size, screen)
        if want != at:
            bad.append((name, want, at, arms, slack))
        for axis, alone in enumerate(origin_discriminates(parent, item, size, screen)):
            if not alone:
                continue
            discriminating[(axis, arms[axis])] = (
                discriminating.get((axis, arms[axis]), 0) + 1)
            side = (axis, slack[axis] < 0)
            if side not in tightest or abs(slack[axis]) < abs(tightest[side][0]):
                tightest[side] = (slack[axis], name)
    return census, discriminating, tightest, bad, skipped, subjects


def print_census(census, discriminating, tightest, out=sys.stdout, subjects=None):
    """The per-axis counts, the 2x3 product's empty cells, and how tightly each `>` is pinned.

    One printer for one round and for the union of six, because the union is where the
    `NO SPECIMEN` markers are supposed to *go away* and a second copy of this could report a
    cell closed on one side and open on the other.
    """
    for axis, all_arms in ((0, ORIGIN_X_ARMS), (1, ORIGIN_Y_ARMS)):
        for arm in (*all_arms, "ambiguous",):
            got = sum(n for arms, n in census.items() if arms[axis] == arm)
            alone = discriminating.get((axis, arm), 0)
            print(f"  {'xy'[axis]}  {arm:15} {got:4d} reached, {alone:4d} discriminating"
                  f"{'   NO SPECIMEN' if not got and arm != 'ambiguous' else ''}", file=out)
    print("  combinations: " + ", ".join(
        f"{x}+{y} {census.get((x, y), 0)}"
        + ("" if subjects is None else f"/{len(subjects.get((x, y), ()))} subj")
        for x in ORIGIN_X_ARMS for y in ORIGIN_Y_ARMS)
        + " — " + (", ".join(f"NO SPECIMEN for {x}+{y}"
                             for x in ORIGIN_X_ARMS for y in ORIGIN_Y_ARMS
                             if not census.get((x, y), 0))
                   or "every combination reached"), file=out)
    # The bracket, not the verdict. How tightly the readings pin each `>` is descriptive; which
    # of the two comparisons Windows uses is settled in `tests/test_menu_geometry.py`, by running
    # the `>=` variant over every case and naming the popups that kill it.
    for axis in (0, 1):
        fit, over = tightest.get((axis, False)), tightest.get((axis, True))
        print(f"  {'xy'[axis]}  brackets the `>` at "
              f"[{over[0] if over else '?'}, {fit[0] if fit else '?'}] px: tightest fit "
              f"{fit[1] if fit else '-'}, tightest overflow {over[1] if over else '-'}",
              file=out)


def report_origins(paths, out=sys.stdout, geometry=GEOMETRY, rows_path=ROWS,
                   popups=None, rows=None, label=None):
    """Every submenu's measured origin against `submenu_origin`, and the branch census (#111).

    The two references carry an `at_x`/`at_y` for all 115 popups and until this existed
    **nothing read either column below the bar**: the eight drop-down origins are held to
    `dropdown_origin` in `menu-geometry-bar.tsv`, and the 107 submenu origins under them were
    compared to nothing. So `submenu_origin` was where `popup_width` stood before #73 — four
    branches fitted to two or three specimens each, with a whole tree of unexamined evidence
    sitting in the same files.

    Needs **no Fiji, no Qt and no install**: both files are committed, so this is a pure
    re-reading and it runs under `--check` unconditionally rather than behind `--ijpath`. That
    is the difference between an assertion and a launch, and it is why this ticket owed one.

    **Per branch, not per popup**, because a green run that says only *nothing disagreed*
    cannot tell a rule that holds everywhere from a rule whose fallbacks Fiji never reaches. A
    branch with **zero** specimens is a finding as much as a disagreement is, and there are
    two: `flip-left` is never combined with either y fallback, so the interaction between the
    axes is unevidenced in this tree even though all five arms are individually reached.

    Each arm is also counted as **discriminating** only where the other arms on that axis give
    a different pixel. An arm agreed with by accident is not a specimen for it, and the count
    is what stops the census being satisfied by 107 cases where every formula happens to
    coincide.

    A disagreement here would mean one of three different things, and they are three different
    tickets — decided in advance, because a failure invites whichever reading is nearest to
    hand. Windows placing a popup somewhere else means the **rule** is wrong. `pyfiji.ui.menu`
    laying its own submenu out elsewhere means the rule is right and **not consulted** — see
    `_windows_origin`, which declines to `None` on a computed position off the monitor's
    top-left, and which declines on none of these 107. Qt putting a submenu where Windows
    would have anyway means the third branch is still *correct by accident* rather than
    exercised. This function can only ever see the first: it compares Fiji's own measured
    origins with the rule and never asks PyFiji anything.
    """
    if popups is None:
        if not os.path.exists(geometry):
            print(f"no {geometry} — run --measure or --drive first", file=out)
            return None
        popups, rows, _unreached = read_reference(geometry, rows_path)
    census, discriminating, tightest, bad, skipped, _subjects = origin_census(
        popups, rows, paths)

    print(f"ORIGINS {label or geometry}: {sum(census.values())} submenu origins against "
          f"`submenu_origin`, paired by index path", file=out)
    print_census(census, discriminating, tightest, out)
    for name in skipped:
        print(f"  NOT COMPARED, parent never reached: {name}", file=out)
    print(f"  {len(bad)} disagreements", file=out)
    for name, want, at, arms, slack in bad:
        print(f"    {name}: rule {want} on the {arms} branch, Windows {at}, "
              f"main-rule slack {slack}", file=out)
    return not bad


def parked_size_drift(by_park, driven_popups):
    """Popups whose SIZE moved between parks, or away from the driven reference.

    A popup's width and height are functions of its labels, its accelerators and the monitor's
    height — none of which a park touches — so this should be empty, and it is the sweep's own
    control for having measured the same tree six times rather than six trees. `File ▸ Open
    Recent` is exempt on the width only for `expired`'s reason: its rows are fifteen absolute
    paths out of the preferences file, so somebody opening a file mid-sweep would move it and
    that is not a finding about the park.
    """
    out = []
    for park, (popups, _rows, _unreached) in by_park.items():
        for index_path, row in popups.items():
            got = (int(row["win_w"]), int(row["win_h"]))
            ref = driven_popups.get(index_path)
            if ref is None:
                continue
            want = (int(ref["win_w"]), int(ref["win_h"]))
            if got != want and row["path"] not in EXPIRES_WITH_THE_PREFERENCES:
                out.append((park, row["path"], want, got))
    return out


def parked_control(by_park, driven_popups, control=PARKS[0][0]):
    """The control park's origins against the driven reference's, popup for popup.

    `PARKS`' first entry is the park `menu-geometry-driven.tsv` was taken at, so this round has
    to reproduce it exactly — same frame, same gesture, same tree. It is what says the *park
    mechanism* changed nothing: `park_frame` moves somebody else's top-level window with
    `SetWindowPos` where the launch moved it with `ij.setLocation`, and if AWT and Win32
    disagreed about where the frame was, every park below would be measuring an offset desktop
    while agreeing with itself. Returns `(compared, disagreements)`, or `None` when the sweep
    did not reach the control park at all.

    `compared` counts the popups that really were compared rather than the round's size, so
    *"115 of 115 origins reproduce"* says what it sounds like: a popup the driven reference has
    not got is skipped, and counting it would inflate the control with rows it never looked at.
    """
    key = f"{control[0]},{control[1]}"
    if key not in by_park:
        return None
    popups, _rows, _unreached = by_park[key]
    bad, compared = [], 0
    for index_path, row in popups.items():
        ref = driven_popups.get(index_path)
        if ref is None:
            continue
        compared += 1
        got = (int(row["at_x"]), int(row["at_y"]))
        want = (int(ref["at_x"]), int(ref["at_y"]))
        if got != want:
            bad.append((row["path"], want, got))
    return compared, bad


def report_parks(paths, out=sys.stdout, geometry=PARKED_GEOMETRY, rows_path=PARKED_ROWS,
                 also=((GEOMETRY, ROWS), (DRIVEN_GEOMETRY, DRIVEN_ROWS)),
                 driven=(DRIVEN_GEOMETRY, DRIVEN_ROWS)):
    """The parked sweep: a census per park, then the union, then the two controls (#112).

    #111's census over one park said all five arms are reached and **two of the six
    combinations are not**, and that the horizontal `>` and the clamp's own `if y < screen[1]`
    had no specimen anywhere in Fiji's tree. All three are facts about where the tree *sat*, so
    this reads the same tree at six solved parks and takes the **union** — which is the only
    level at which a `NO SPECIMEN` marker means anything, since a cell empty at one park is not
    a cell Fiji cannot reach.

    `also` folds the two un-parked references in, because they are readings of the same rule
    and dropping them would make the union smaller than the evidence.

    Two controls, and they answer different objections. `parked_control` says the sweep
    measures the same desktop the driven reference did, so the parks below it are moves from a
    known position rather than an unrelated round. `parked_size_drift` says the six rounds
    measured one tree: every popup's size is identical at every park, which is 115 popups
    agreeing six times over and also a re-take of the drift check
    (`docs/agents/measuring.md`: what you measured will change without you).
    """
    if not os.path.exists(geometry):
        print(f"no {geometry} — run --parks --ijpath <install> first", file=out)
        return None
    by_park = read_parked_reference(geometry, rows_path)
    ok = True
    census, discriminating, tightest, subjects = {}, {}, {}, {}

    def fold(popups, rows, where):
        one, alone, tight, _bad, _skipped, mine = origin_census(popups, rows, paths)
        for arms, n in one.items():
            census[arms] = census.get(arms, 0) + n
        for key, n in alone.items():
            discriminating[key] = discriminating.get(key, 0) + n
        for arms, names in mine.items():
            subjects.setdefault(arms, set()).update(names)
        for side, (slack, name) in tight.items():
            if side not in tightest or abs(slack) < abs(tightest[side][0]):
                tightest[side] = (slack, f"{name} @ {where}")

    for park, (popups, rows, _unreached) in by_park.items():
        why = next((w for (px, py), w in PARKS if f"{px},{py}" == park), "not in PARKS")
        print(file=out)
        ok = bool(report_origins(paths, out=out, popups=popups, rows=rows,
                                 label=f"{geometry} @ {park} — {why}")) and ok
        fold(popups, rows, park)
    for files in also:
        if os.path.exists(files[0]):
            fold(*read_reference(*files)[:2], files[0])

    print(f"\nORIGINS UNION over {len(by_park)} parks and {len(also)} un-parked references: "
          f"{sum(census.values())} submenu origins", file=out)
    print_census(census, discriminating, tightest, out, subjects=subjects)

    driven_popups = read_reference(*driven)[0] if os.path.exists(driven[0]) else {}
    control = parked_control(by_park, driven_popups)
    if control is None:
        print(f"  CONTROL NOT TAKEN: no round at the reference park {PARKS[0][0]}, so nothing "
              f"says the park mechanism changed nothing", file=out)
        ok = False
    else:
        compared, bad = control
        print(f"  control park {PARKS[0][0]}: {compared - len(bad)} of {compared} origins "
              f"reproduce {driven[0]}", file=out)
        for name, want, got in bad:
            print(f"    {name}: driven {want}, parked {got}", file=out)
        ok = ok and not bad
    drift = parked_size_drift(by_park, driven_popups)
    print(f"  {len(drift)} popups changed SIZE between parks or against the driven reference",
          file=out)
    for park, name, want, got in drift:
        print(f"    @ {park} {name}: driven {want[0]}x{want[1]}, parked {got[0]}x{got[1]}",
              file=out)
    return ok and not drift


def report_predict(tree, paths, out=sys.stdout, screen_height=1440, geometry=GEOMETRY,
                   rows_path=ROWS):
    """Every popup's predicted geometry, and the measurement's verdict where there is one.

    Printed even with no reference on disk, because the prediction is the falsifiable half
    and it has to be readable before the launch rather than after it.
    """
    predicted = predict(tree, screen_height)
    print(f"PREDICTED, from the rules and the inventory's own labels "
          f"({len(predicted)} popups), against {geometry}", file=out)
    if os.path.exists(geometry):
        popups, _, unreached = read_reference(geometry, rows_path, tree=tree)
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

    The two trees cannot be assumed to share index paths, and saying why is most of the value.
    An index path is positional, so one row's difference renames every popup below it: PyFiji
    was once short four rows the bar has ([#74](https://github.com/aseeber/PyFiji/issues/74):
    `Tracks for TrackMate (807K)`, `N5`, `Install PlugIn...`, `*recent commands`), and
    `Install PlugIn...` alone renumbered all of `Plugins` from index 6 down — a comparison
    keyed on the index held **~30 submenus against their neighbour**, reporting garbage widths
    for popups that were in fact correct while burying the four rows really missing.

    **All four are built now** (#76; `command_survey.MISSING_ROW_RATCHET` is 0), and measured
    2026-08-28 against `C:/Utility/Fiji.app` this returns 111 and 115 matches with **nothing
    unmatched and nothing moved**. The pairing is not thereby unnecessary, and #229 is why: the
    install has since grown `Plugins ▸ smFRET`, so the trees are one row out again, in the other
    direction and from the other side. It lands last and renumbers nothing; the next jar need
    not. Pairing on the label path is stable under a sibling either tree lacks, which is the
    only property that keeps this working across a state nobody controls.

    Where a label path is not unique — `Plugins` has two submenus called `Utilities` — the
    candidates are paired in index order, which is the only tie-break either tree offers.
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


def child_popups(index_path, paths):
    """This popup's **direct** submenus, in row order, as index paths into `paths`.

    Direct rather than descendant, because the caller is counting *rows of one popup* and a
    grandchild is a row of somebody else. `Plugins ▸ Multiview Reconstruction ▸ Batch
    Processing`'s three unmeasured children are the live case: they are absent from the
    reference and they say nothing whatever about how many rows `Plugins` has.
    """
    depth = index_path.count(".") + 1
    return sorted((p for p in paths
                   if p.startswith(index_path + ".") and p.count(".") == depth),
                  key=lambda p: int(p.rsplit(".", 1)[1]))


def reference_carries(ref_paths, unreached, paths):
    """Every label path the reference file has a row for, reached or not.

    The `unreached` half is the part that matters and it is not all of `unreached`: a row saying
    `NOT REACHED: popup closed before it could be read` **is in the file**, so its parent's row
    count includes it, while one `read_reference` synthesised from the tree is not and cannot be.
    `ABSENT_FROM_THE_REFERENCE` is the seam.
    """
    out = set(ref_paths.values())
    for index_path, row in unreached.items():
        if row["join"] != ABSENT_FROM_THE_REFERENCE:
            out.add(row["path"] if row["path"] != "?" else paths.get(index_path, index_path))
    return out


def report_check(paths, tree=None, out=sys.stdout, geometry=GEOMETRY, rows_path=ROWS,
                 predicted=None, pyfiji=None, installed=False):
    """The reference against PyFiji's Qt layout, popup by popup and row by row.

    Three claims, and they are deliberately separate. The **advances** are GDI's for all
    1158 distinct strings, which is #17's finding taken from eight labels to the whole
    tree. The **widths** are Windows' granted client widths against Qt's item rects. The
    **rows** are every rect, which is what catches a right total made of wrong rows — a
    26 px item, a 9 px separator, and every item spanning the full client.

    Paired by label path (`match_popups`), so a row PyFiji does not have arrives as **one**
    row-count disagreement rather than as a fifty-popup cascade of wrong widths. Keeping
    the row-count report separate from the rect report is the same split: a popup that
    disagrees because it is missing a row is a build ticket's, and one whose rows are the same
    and laid out differently is this instrument's.

    **THE COMPARISON IS INSTALL-GATED, WHICH IS #229'S ANSWER.** `installed` is false on a bare
    run and then every line below still prints and the verdict is `None`: not a pass, not a
    failure, a comparison this run could not form. The whole census is kept because the reader
    who wants it is exactly the reader looking at a run that declined — what is withdrawn is
    the *claim*, since PyFiji builds its menu tree out of the install and without one the
    subject under test is a 49-popup tree it shows nobody. `DECLINES` carries the measurement.

    **A reference the install has outgrown is not a PyFiji defect, and it reads as one.** This
    is `expired`'s lesson at the row count: a check borrows its direction from whichever side is
    the reference and gets it backwards precisely when the reference is what moved. `Plugins`
    reports *"47 rows against 48"* on this desktop because a jar was installed after the round
    was driven, and `read_reference` already knows — it lists `Plugins ▸ smFRET` as absent from
    the reference one line above. So an excess that is exactly the popup's own submenus the
    reference has no row for is reported as `STALE REFERENCE` and those rows alone are dropped;
    the rest of the popup is asserted rect for rect, and the width is asserted too unless PyFiji
    came out **wider**, which is the one direction a dropped row can account for.

    **That is an excuse, so it owes `expired`'s three tests, and it is granted the same way.**
    It cannot be spent while the counts agree; it is granted not to a named popup but to a
    difference `read_reference` derives from the tree, so no allowance outlives the state that
    justified it; and the claim is not lost, because the reference this excuses is #201's and
    its seven tests go on failing rather than skipping until somebody re-drives the round at the
    console. A green here says *the 47 rows the reference measured are laid out right*, and the
    48th row's own popup is asserted whole two lines up in the same report — what nobody can
    assert is where `Plugins` put a row measured on a tree that did not have it.

    Run against **both** references by `main`, and neither one subsumes the other: the
    clicked file is 111 popups of the gesture PyFiji ships and the driven file is all 115 of
    a gesture it does not. Nothing here reads `at_x`/`at_y`, which is why one function can
    serve both — the placement claim is `menu-geometry-bar.tsv`'s and is asserted in
    `tests/test_menu_geometry.py`, not here.

    **`predicted` and `pyfiji` are passed in when there are two references, and they have to
    be.** Neither `menus.menu_bar()` nor `MainWindow()` is idempotent in one process: run twice
    without `prefs.reset()` in between and the tree comes back with **127** popups and every
    menu several rows longer, because the second build appends to the first. The second
    reference then disagreed on 36 popups' row counts — a table of confident nonsense about a
    tree that is in fact correct, produced by the *instrument* and not by the subject. Building
    each once and sharing it is the fix and is also what the tests do, by resetting.
    """
    if not os.path.exists(geometry):
        print(f"no {geometry} — run --measure or --drive first", file=out)
        return None
    popups, rows, unreached = read_reference(geometry, rows_path, tree=tree)
    for index_path in sorted(unreached, key=lambda p: [int(x) for x in p.split(".")]):
        row = unreached[index_path]
        name = row["path"] if row["path"] != "?" else paths.get(index_path, index_path)
        print(f"  NOT MEASURED, so not compared: {name}  ({row['join']})", file=out)
    if predicted is None:
        predicted = predict(tree, 1440) if tree else {}
    stale = expired(popups, predicted, paths)
    for _index_path, why in stale.items():
        print(f"  EXPIRED, so not compared: {why}", file=out)
    _win, mine, mine_paths = pyfiji_popups() if pyfiji is None else pyfiji
    ref_paths = {k: (popups[k]["path"] if popups[k]["path"] != "?" else paths.get(k, k))
                 for k in popups}
    matched, missing = match_popups(ref_paths, mine_paths)

    print(f"REFERENCE {geometry}: {len(popups)} popups against PyFiji's {len(mine)}, "
          f"paired by label path", file=out)
    for key in missing:
        print(f"  PyFiji has no popup at {ref_paths.get(key, key)}   (#74)", file=out)

    carried = reference_carries(ref_paths, unreached, paths)
    width_bad, row_bad, checked = [], [], 0
    inset = fiji_menubar.POPUP_CLIENT_INSET
    for index_path, ref in popups.items():
        mine_path = matched.get(index_path)
        menu = mine.get(mine_path)
        if menu is None or index_path in stale:
            continue
        checked += 1
        name = ref_paths.get(index_path, index_path)
        want = int(ref["client_w"])
        rects = [(i, menu.actionGeometry(a)) for i, a in enumerate(menu.actions())]
        rects = [(i, r) for i, r in rects if not r.isEmpty()]
        ours = [r for _i, r in rects]
        # The rows of this popup the reference has no row for, because the install grew a
        # submenu after the round was driven. Derived from the label path rather than the
        # index, for `match_popups`' reason: an index path is positional and this is the one
        # state in which the two trees are known to be one row out.
        outgrown = {}
        for child in child_popups(mine_path, mine_paths):
            if mine_paths[child] not in carried:
                outgrown[int(child.rsplit(".", 1)[1])] = mine_paths[child]
        kept = [r for i, r in rects if i not in outgrown]
        got = {r.width() for r in ours}
        # A row the reference cannot carry can only make PyFiji's popup *wider*, so that is the
        # one direction the stale reference excuses; narrower or differently-sized is asserted.
        widened = bool(outgrown) and menu.width() > want + 2 * inset
        if got != {want} and not widened:
            width_bad.append((name, want, sorted(got)))
        if menu.width() != want + 2 * inset and not widened:
            width_bad.append((name + " (window)", want + 2 * inset, menu.width()))
        theirs = rows.get(index_path, [])
        if outgrown and len(theirs) == len(kept):
            print(f"  STALE REFERENCE, so {len(outgrown)} row(s) not compared: {name} has "
                  f"{len(ours)} rows against the reference's {len(theirs)}, and the reference "
                  f"carries no row for {', '.join(sorted(outgrown.values()))} — the install has "
                  f"grown a submenu since the round was driven (#170, and the reference is "
                  f"#201's). The other {len(kept)} rows are compared. Re-take with "
                  f"`--drive --ijpath <install>`", file=out)
        elif len(theirs) != len(ours):
            row_bad.append((name, f"{len(theirs)} rows against {len(ours)}"))
            continue
        else:
            # The excuse did not apply, so nothing is dropped: a popup whose row count already
            # agrees is compared whole, outgrown submenus included, rather than compared short.
            kept = ours
        for r, q in zip(theirs, kept, strict=False):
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
    if not installed:
        print("DECLINED gated: PyFiji's popups against this reference — the census above is "
              "printed, and it is not a verdict.\n"
              "  PyFiji builds its menu tree out of the install (`IJ_Props.txt` and the jars' "
              "own `plugins.config`), so without one the tree compared here is not the one "
              "PyFiji shows anybody who has Fiji (#229) — pass --ijpath <install> to compare.",
              file=out)
        return None
    return not (missing or width_bad or row_bad)


def tree_for(ijpath=None, out=sys.stdout):
    """The inventory's tree, reconciled against the install when there is one.

    Without `--ijpath` this is the committed measurement unchanged, and the caller is told
    so — a prediction made against a tree one row short of the running Fiji is not wrong by
    a width, it is keyed to the wrong popups from the splice point on.
    """
    roots = nested_inventory()
    if ijpath is None:
        print("DECLINED reconcile: no --ijpath, predicting against the committed inventory "
              "as measured.\n"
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


def findings(origins_verdicts=None, parks_ok=None, check_verdicts=None):
    """The offline `--check` gates as tagged complaints, from verdicts already in hand.

    `origins_verdicts` and `check_verdicts` map a committed reference to its verdict; a
    `check_verdicts` value of `None` is a declined comparison (#229), which is not a finding,
    where `False` is. `parks_ok` is `None` when there was no parked reference to hold.
    """
    bad = []
    for ref, verdict in sorted((origins_verdicts or {}).items()):
        if not verdict:
            bad.append(f"origins-failed: the placement rule disagrees with {ref}")
    if parks_ok is not None and not parks_ok:
        bad.append(f"parks-failed: the parked sweep {PARKED_GEOMETRY} failed a verdict")
    for ref, verdict in sorted((check_verdicts or {}).items()):
        if verdict is not None and not verdict:
            bad.append(f"check-failed: PyFiji's popups disagree with {ref}")
    return bad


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
    origins_verdicts, parks_ok, check_verdicts = {}, None, {}
    for flag, round_, files in (("--measure", measure, (GEOMETRY, ROWS, BAR)),
                               ("--drive", drive, (DRIVEN_GEOMETRY, DRIVEN_ROWS,
                                                   DRIVEN_BAR))):
        if flag not in argv:
            continue
        measured = round_(tree)
        if measured and measured["popups"]:
            write_reference(measured, tree, paths, *files)
            report_predict(tree, paths, geometry=files[0], rows_path=files[1])
        else:
            print(f"{flag}: nothing measured")
            ok = False
    if "--parks" in argv:
        written = []

        def keep(park, measured):
            """Append this park to the reference the moment its round finishes.

            measuring.md's rule about rewriting the table at every group boundary, where the
            group is a park: a launch whose fifteen minutes run out then leaves a reference
            naming the parks it *did* reach, rather than nothing at all.
            """
            if not measured["popups"]:
                print(f"--parks: nothing measured at {park}")
                return False
            write_reference(measured, tree, paths, PARKED_GEOMETRY, PARKED_ROWS,
                            PARKED_BAR, park=park, append=bool(written))
            written.append(park)
            return True

        rounds = drive_parks(tree, on_round=keep)
        if not written:
            print("--parks: nothing measured")
        ok = bool(written) and len(written) == len(rounds or ()) and ok
    if "--predict" in argv:
        report_predict(tree, paths)
    if "--origins" in argv or "--check" in argv:
        # Before the PyFiji comparison and independent of it: this one needs no Qt, no install
        # and no launch, so a machine with neither can still hold the placement rule to 210
        # measured origins. Both references, because #110 established that the gesture moves
        # 51 popups -- a rule that agreed with only one of the two files would be a finding.
        for files in ((GEOMETRY, ROWS), (DRIVEN_GEOMETRY, DRIVEN_ROWS)):
            if os.path.exists(files[0]):
                origins_verdicts[files[0]] = bool(report_origins(
                    paths, geometry=files[0], rows_path=files[1]))
        # And the parked sweep, which is where the branches Fiji's tree at one position cannot
        # reach are evidenced. It carries its own two controls, so it reports a verdict of its
        # own rather than only a census.
        if os.path.exists(PARKED_GEOMETRY):
            parks_ok = bool(report_parks(paths))
    if "--check" in argv:
        # Both references, reported apart. A single verdict over the union would hide which
        # instrument disagreed, and the whole reason there are two files is that they are two
        # instruments -- `menu-geometry.tsv` is 111 popups of the gesture PyFiji ships and
        # `menu-geometry-driven.tsv` is all 115 of one it does not.
        #
        # The prediction and PyFiji's tree are built ONCE and shared, because neither
        # `menus.menu_bar()` nor `MainWindow()` is idempotent: a second build appends, so the
        # second reference was compared against a 127-popup tree and reported 36 row-count
        # disagreements about a tree that is correct. An instrument failing as a table of
        # findings is this ticket's own hazard, one file over.
        #
        # And the comparison is gated on there being an install, which is #229's answer: a
        # `None` back is a declined comparison and leaves `ok` alone, where `False` is a
        # verdict. `bool()` would collapse the two into the standing red this ticket removed.
        predicted = predict(tree, 1440) if tree else {}
        pyfiji = pyfiji_popups()
        for files in ((GEOMETRY, ROWS), (DRIVEN_GEOMETRY, DRIVEN_ROWS)):
            if os.path.exists(files[0]):
                verdict = report_check(paths, tree, geometry=files[0], rows_path=files[1],
                                       predicted=predicted, pyfiji=pyfiji,
                                       installed=ijpath is not None)
                check_verdicts[files[0]] = verdict
    ok = not findings(origins_verdicts, parks_ok, check_verdicts) and ok
    if not any(a.startswith("--") and a != "--ijpath" for a in argv):
        print(__doc__.strip().splitlines()[0])
        print("  --predict | --drive | --parks | --measure | --check | --origins")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
