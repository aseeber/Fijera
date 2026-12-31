"""Fiji's own drop-down and submenu geometry, and PyFiji held to it ([#73], [#201]).

[#73]: https://github.com/aseeber/PyFiji/issues/73
[#201]: https://github.com/aseeber/PyFiji/issues/201

[#201] re-took all three menu-geometry TSV sets (clicked, driven, and parked) after
[#170](https://github.com/aseeber/PyFiji/issues/170) recorded `Plugins > smFRET` from the
locally installed snapshot jar: `Plugins` is now 48 rows (1220 px tall), and both the clicked
and driven rounds cover all 116 popups and 1265 row rects with zero unreached and zero
expired references.

`menus.py` used to say *"the shortcuts here are incomplete, so no drop-down's width is a
measurement"*. The shortcut table is complete now, so these are the assertions that remove
the excuse: `docs/wayfinder/menu-geometry.tsv` is what **Windows granted** for all 116 of
Fiji's popups, read off the live `HMENU` through `GetMenuItemRect`, and the rules in
`pyfiji.fiji_menubar` are held to it popup by popup and row by row.

WHAT THE LAUNCH ACTUALLY TESTED, WHICH IS NOT WHAT IT LOOKS LIKE
===============================================================
Before the launch, all 115 widths and heights were already **predicted** from
`popup_item_width`, `popup_width`, `popup_height` and the inventory's own labels — and
PyFiji's Qt layout already reproduced every one of them. So the measurement is not PyFiji
against the rule. It is **the rule against Windows**, on 115 popups instead of the four it
was fitted to, which is the sixteenth caution's shape.

The answer is that the size rules hold everywhere and one placement rule does not: see
`test_the_eighth_dropdown_sits_62_px_right_of_the_rule_and_here_is_that_number`.

TWO TREES, NOT SHARING AN INDEX PATH
====================================
An index path (`5.36.1`) is positional, so a tree one row out is renamed from that row on.
When #73 wrote this, Fiji's bar had 47 rows in `Plugins` and PyFiji 46 — having `TurboReg `
and lacking `Install PlugIn...` ([#74]) — so the PyFiji comparison pairs by **label path**,
and 50 of the 115 popups sat at a different index in the two trees.

**The two trees agree row for row as of [#76].** Pairing by label path stays: it is what
found three of that ticket's seven rows in the first place, and the day another row goes
missing the cascade comes back. What has changed is that a green run here now means the
labels *and* the indices match, so the comparison has stopped being load-bearing and become
a safety net.

[#76]: https://github.com/aseeber/PyFiji/issues/76

**This was three trees when #73 wrote it**, because `command-inventory.tsv` had been measured
before `TurboReg_-2.0.1.jar` was installed and held 46 rows for a *second* reason
([#105]) — so the width tests spliced the row in from PyFiji's own tree before predicting
anything, with Windows' row count and separator positions as the check on the splice.
Re-measuring in #105 removed the third tree and, with it, one place where a reference leaned
on the subject under test. `reconcile_with_install` still runs and now inserts nothing; see
`test_the_inventory_is_now_windows_own_shape_and_the_splice_inserts_nothing`.

[#105]: https://github.com/aseeber/PyFiji/issues/105
[#74]: https://github.com/aseeber/PyFiji/issues/74

TWO INSTRUMENTS, AND THE PAIR SAYS MORE THAN EITHER
===================================================
[#110] added a second round of the same measurement with **nobody at the desk**: `--drive`
opens all eight drop-downs by message rather than waiting for a finger, and its reference is
`menu-geometry-driven*.tsv`. The two are kept apart because the gesture is a real variable —
see `test_the_gesture_moves_fifty_one_popups_and_every_one_by_the_same_62_px` — and keeping
them apart is what makes the cross-check below possible at all:

    clicked   111 popups, 1 NOT REACHED, `File ▸ Open Recent` EXPIRED.  THE PLACEMENT
              reference: a click is map #64's door, so these eight origins are the ones
              fidelity is owed to.
    driven    115 popups, 0 NOT REACHED, every join `ok`.  THE ROW reference: complete
              coverage, re-runnable with one command, and every one of its 115 sizes
              confirmed by the prediction.

**110 popups and 1227 row rects measured twice, by two instruments, agreeing exactly** — a
corroboration #73 could not state, because it had only one instrument.

[#110]: https://github.com/aseeber/PyFiji/issues/110
"""
from __future__ import annotations

import csv
import io
import pathlib
import sys

import pytest

from pyfiji import fiji_menubar as fm

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import itertools

import menupopup as mp
import menutree as mt

REPO = pathlib.Path(__file__).resolve().parent.parent
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")

#: What one pass of eight clicks reached, and what it did not. 111 + 4 = 115, and the four
#: are `Plugins ▸ Multiview Reconstruction ▸ Batch Processing` plus its three descendants —
#: one popup closed between being found and being read, and its children were therefore
#: never attempted. Recorded rather than absent, which is the point of the number being here.
#:
#: **The clicked round is still 111 and the tree is now covered anyway**
#: ([#110]): `--drive` opens the eight drop-downs by message and reached all 115 in one AFK
#: launch, so the four are measured — in the *driven* reference, by a different instrument.
#: These numbers stay because they describe the file they are about.
POPUPS_EXPECTED = 116
POPUPS_MEASURED = 116
POPUPS_UNREACHED = 0
UNREACHED_ROOT = "Plugins > Multiview Reconstruction > Batch Processing"

#: The four the clicked round missed and the driven round reached, with the row counts
#: Windows reported for them. Named rather than counted, because the value of the AFK round
#: is these four specific popups and a count of 115 does not say which ones arrived.
NEWLY_REACHED = {UNREACHED_ROOT: 6,
                 f"{UNREACHED_ROOT} > Resave": 2,
                 f"{UNREACHED_ROOT} > Tools": 9,
                 f"{UNREACHED_ROOT} > Tools > Cluster": 2}

#: The **rows Fiji's bar has and PyFiji does not build** — [#74]'s residue, measured from
#: this reference rather than estimated. **Empty as of
#: [#76](https://github.com/aseeber/PyFiji/issues/76)**, which built all seven.
#:
#: It stays as a dictionary rather than becoming `assert not found`, because the shape is what
#: a *future* shortfall gets reported in and the seven were only found at all once the
#: comparison stopped keying on index paths: the `Plugins` cascade had `Tracking` lined up
#: against its neighbour, so its shortfall read as somebody else's.
MISSING_ROWS = {}

#: Of the 111 popups compared, the ones whose **width** moves because a row is missing — so
#: also empty as of #76, and this is the sharper half of that ticket's confirmation. Three of
#: the five popups were *narrower* than Fiji's because the missing row was the widest one in
#: them; a row built into the wrong menu, or built with the wrong label, would land the count
#: and miss the width. Both agree now, over all 111 popups and all 1235 rows.
NARROWED_BY_A_MISSING_ROW = set()

#: `Plugins`' drop-down: the only one in the tree that fits neither below its bar item nor
#: above it, so the only one that reaches `dropdown_origin`'s third branch. Windows put it at
#: the item's **right** edge, 62 px along and exactly the width of the `Plugins` bar item,
#: on three separate passes. This was the one placement disagreement in the whole tree until
#: [#108](https://github.com/aseeber/PyFiji/issues/108) corrected the rule to it.
PLUGINS_ITEM = (1824, 1168, 1886, 1187)
PLUGINS_DROPDOWN_AT = (1886, 220)
PLUGINS_DROPDOWN_SIZE = (216, 1220)
#: #108's historical dropdown sweep/drive assets (taken at 47 rows / 1194 px before #201).
PLUGINS_SWEEP_AT = (1886, 246)
PLUGINS_SWEEP_SIZE = (216, 1194)
#: How far right of the item's left edge it landed. Still named, because the rule's other two
#: branches use the left edge and this is the difference between them.
PLUGINS_RULE_OFFSET = 62


def _reference(tree=None):
    return mt.read_reference(REPO / mt.GEOMETRY, REPO / mt.ROWS, tree=tree)


def _bar(path=None):
    """A bar reference, split into its three kinds of row plus the gestures it records."""
    with open(REPO / (path or mt.BAR), encoding="utf-8") as _fh:
        rows = list(csv.DictReader(_fh, delimiter="\t"))
    ambient = {r["kind"]: tuple(int(r[k]) for k in ("left", "top", "right", "bottom"))
               for r in rows if r["kind"] in ("frame", "client", "monitor")}
    items = [tuple(int(r[k]) for k in ("left", "top", "right", "bottom"))
             for r in rows if r["kind"] == "bar"]
    rounds = [dict(which=r["which"], how=r["how"],
                   at=tuple(int(r[k]) for k in ("left", "top", "right", "bottom")))
              for r in rows if r["kind"] == "round"]
    return ambient, items, rounds, {r["gesture"] for r in rows}


def _sweep():
    """`docs/wayfinder/menupopup-dropdown-sweep.tsv`, one dict per case (#108)."""
    with open(REPO / mp.DROPDOWN_SWEEP_TSV, encoding="utf-8") as _fh:
        rows = list(csv.DictReader(_fh, delimiter="\t"))
    tuples = ("item", "size", "at", "rule", "monitor")
    return [{**r, **{k: tuple(int(v) for v in r[k].split(",")) for k in tuples}}
            for r in rows]


def test_no_menu_bar_of_our_own_slides_clear_of_its_item_whatever_is_varied():
    """The ten menu-bar cases of #108's sweep, and they are a **negative** result.

    `dropdown_origin`'s third branch is Fiji's, and Fiji's is the item's right edge. A
    menu bar we build ourselves takes the *left* edge in every one of ten cases — one of
    which carries Fiji's own item rect, Fiji's own 1194 px popup height and Fiji's own
    47 rows with separators at 7 and 40. So the divergence is not the `HMENU`'s shape, not
    which bar item, not how the item is created, not the height the bar item asks for and
    not the gesture.

    Asserted rather than left in a console log, because the value here is the *absence* of
    a difference: ten cases that all agree say nothing at all if nobody can re-check that
    they were ten different cases, on the inputs they claim.

    **The replication is named rather than searched for.** The first cut asked whether *some*
    row carried Fiji's item rect and popup height, and a mutant that changed the replicated
    row's height survived — because `narrow rows` carries the same item and the same height
    too, so the search found a different row and passed. A row identified by the properties
    under test is the same circularity `which_bar_item` was fixed for, one file over.
    """
    rows = {r["case"]: r for r in _sweep()}
    bar = [r for r in rows.values() if r["how"] == "menu-bar"]
    assert len(bar) == 10
    assert {r["edge"] for r in bar} == {"left"}
    assert all(r["at"][0] == r["item"][0] for r in bar), "every one at the item's left"
    # Ten distinct cases, and every row in the file accounted for by its instrument.
    assert len(rows) == 13
    assert sorted(r["how"] for r in rows.values()) == (
        ["control"] + ["menu-bar"] * 10 + ["positioner"] * 2)
    # And the case that claims to be Fiji's really is, on all four of its inputs.
    fiji = rows["Fiji's Plugins replicated"]
    assert fiji["item"] == PLUGINS_ITEM
    assert fiji["size"][1] == PLUGINS_SWEEP_SIZE[1] == 1194
    assert fiji["monitor"] == (0, 0, 2560, 1440)
    assert fiji["rule"] == PLUGINS_SWEEP_AT, "so the rule wanted Fiji's answer"
    assert fiji["at"] == (PLUGINS_ITEM[0], PLUGINS_SWEEP_AT[1]), "and Windows did not"


def test_the_probes_divergence_allowance_is_spent_on_one_branch_and_no_other():
    """`--dropdown-probe`'s one allowance, driven as a function rather than through a menu.

    The rule is Fiji's, so the probe's fits-neither case is *expected* to disagree with it
    and prints `DIVERGES-AS-MEASURED` instead of `WRONG`. An allowance like that is only
    safe if it is narrow, and this is the truth table that says it is: granted to the one
    named branch, and only for the one wrong answer that branch is known to give.

    **Why this is a test at all.** The decision used to be a branch inside a loop that only
    runs with a real desktop under it, so no test could reach it — the position #109 found
    three surviving mutants in, in `command_survey`'s reporting. Two mutants survived here
    for the same reason before `dropdown_probe_verdict` was lifted out.
    """
    item, at = PLUGINS_ITEM, PLUGINS_DROPDOWN_AT
    left, right = (item[0], at[1]), (item[2], at[1])
    verdict = mp.dropdown_probe_verdict
    assert "fits neither" in mp.PROBE_DIVERGES
    # The one case it is granted for, and the one answer it is granted for.
    assert verdict("fits neither", item, left, right) == "DIVERGES-AS-MEASURED"
    assert verdict("fits neither", item, left, left) == "OK   ", "agreement is not spent"
    assert verdict("fits neither", item, left, (item[2] + 1, at[1])) == "WRONG"
    assert verdict("fits neither", item, left, (item[2], at[1] + 1)) == "WRONG", "the y"
    # And not for any other branch, whose names are the probe's own case list.
    for other in [name for name, *_ in mp.DROPDOWN_CASES if name not in mp.PROBE_DIVERGES]:
        assert verdict(other, item, left, right) == "WRONG", other
        assert verdict(other, item, left, left) == "OK   ", other
    assert len(mp.PROBE_DIVERGES) == 1, "one branch, so a second needs its own reason"


def test_the_exclude_rect_is_what_slides_a_popup_clear_and_the_control_says_so():
    """The positive half: Windows' positioner, and the row that isolates the cause (#108).

    `TrackPopupMenuEx` handed the bar item as `TPMPARAMS.rcExclude` puts Fiji's own popup
    on Fiji's own x. The **control** — the same call at the same point with no `TPMPARAMS`
    at all — puts it on the item's left edge, so the exclusion is the cause rather than the
    call.

    And two things the call is *not* evidence for, both asserted so they cannot be quoted
    away. Its `y` is the **work area's** where a drop-down's is the monitor's. And it
    excludes *always*: the `44 rows` case fits above and it still slides right, where
    Fiji's menu bar keeps the left edge. One branch of two, one coordinate of two — which
    is exactly why the rule's third branch is Fiji's reading and not this call's.
    """
    rows = {r["case"]: r for r in _sweep()}
    excluded = rows["TrackPopupMenuEx, rcExclude"]
    control = rows["CONTROL: no rcExclude"]
    assert excluded["item"] == control["item"] == PLUGINS_ITEM
    assert excluded["size"] == control["size"], "the same popup, so only the rect differs"
    assert excluded["at"][0] == PLUGINS_ITEM[2] == PLUGINS_SWEEP_AT[0], "Fiji's x"
    assert control["at"][0] == PLUGINS_ITEM[0], "and without the rect, the left edge"
    assert excluded["at"][0] - control["at"][0] == PLUGINS_RULE_OFFSET

    # Not the y: both TrackPopupMenuEx rows stop short of the monitor's bottom.
    assert excluded["at"][1] == control["at"][1]
    assert excluded["at"][1] + excluded["size"][1] < excluded["monitor"][3]
    assert PLUGINS_SWEEP_AT[1] - excluded["at"][1] == 48

    # Nor the branch: this one fits above and is still slid sideways.
    fits_above = rows["...and 44 rows, which FIT above"]
    assert fits_above["item"][1] - fits_above["size"][1] >= fits_above["monitor"][1]
    assert fits_above["at"][0] == fits_above["item"][2], "slid anyway"
    assert fits_above["rule"][0] == fits_above["item"][0], "where the rule keeps the left"


def _tree_with_install():
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — `File ▸ Open Recent`'s fifteen widths are "
                    f"read from it at run time (their labels cannot be committed), and "
                    f"`reconcile_with_install` needs it to say the inventory is still "
                    f"current (#105)")
    from pyfiji.ij1 import prefs
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    prefs.load()
    return mt.tree_for(str(FIJI_APP), out=io.StringIO())


# ===========================================================================
# 1. The rule against Windows — the thing the launch bought
# ===========================================================================

def test_every_popup_windows_opened_is_the_size_the_rule_predicted():
    """All 111 measured popups, client width and window height, against the rules alone.

    This is the ticket's question and its answer. The prediction is made from
    `popup_item_width` over the inventory's own labels and accelerator strings, `popup_width`
    with its two pads, and `popup_height` — no measurement anywhere in it — so agreement here
    is the rules being right and not a reading being copied.

    **Both numbers, because the two functions are asymmetric on purpose**: `popup_width`
    returns a *client* width where `popup_height` returns a *window* height, insets included.
    A reader who assumes symmetry is 6 px out on every row, so the reference records both and
    so does this.

    **110 of the 111 as of [#110], because one popup's reference has expired** — see
    `test_the_one_popup_whose_reference_expires_says_so_rather_than_failing`. It is
    `File ▸ Open Recent`, whose width is a reading of one machine's `IJ_Prefs.txt` rather than
    a property of the tree, and it is excluded here by name and by a check that it really has
    moved. The claim itself is not dropped: the driven reference re-takes it AFK.
    """
    tree, paths = _tree_with_install()
    predicted = mt.predict(tree, screen_height=1440)
    popups, _rows, _unreached = _reference(tree)
    stale = mt.expired(popups, predicted, paths)
    checked = 0
    for index_path, row in popups.items():
        assert index_path in predicted, f"{row['path']} was measured and not predicted"
        if index_path in stale:
            continue
        client_w, win_h, _n, _scrolled = predicted[index_path]
        assert (int(row["client_w"]), int(row["win_h"])) == (client_w, win_h), row["path"]
        checked += 1
    assert stale == {}, "fresh #201 reference agrees with the install on every popup"
    assert checked == POPUPS_MEASURED - len(stale) == 116


def test_every_row_is_26_or_9_px_tall_and_spans_the_whole_client():
    """Every row rect, not just each popup's total — a right total of wrong rows.

    `POPUP_ITEM_H` and `POPUP_SEPARATOR_H` were fitted to a handful of popups; this is the
    same two numbers over **1235 rows**. And each row spanning the full client width is the
    claim that makes a popup's width a property of the popup rather than of its widest item:
    Windows stretches every row, including the separators.
    """
    popups, rows, _ = _reference()
    seen = 0
    for index_path, row in popups.items():
        client_w = int(row["client_w"])
        for r in rows[index_path]:
            want = fm.POPUP_SEPARATOR_H if r["kind"] == "separator" else fm.POPUP_ITEM_H
            assert int(r["h"]) == want, f"{row['path']} row {r['idx']} is {r['h']} px"
            assert int(r["w"]) == client_w, f"{row['path']} row {r['idx']} is {r['w']} wide"
            assert int(r["x"]) == 0, f"{row['path']} row {r['idx']} starts at {r['x']}"
            seen += 1
    assert seen == sum(int(p["rows"]) for p in popups.values())
    assert seen > 1200, "the whole tree's rows, not one menu's"


def test_nothing_on_this_monitor_scrolled_and_the_tallest_popup_is_named():
    """#24's clamp and its scroll arrows are **not exercised by this tree**, on this screen.

    Worth an assertion rather than a shrug, because the clamp is real code with real
    constants and this says plainly that none of it is under test here: the tallest popup
    Fiji opens is `File ▸ Import` at 1333 px against a 1440-tall monitor. On a 1080-tall
    screen a third of this tree would scroll and none of these numbers would hold — which is
    the residue, stated where the numbers are rather than in prose somewhere else.
    """
    _ambient, _items, _rounds, _g = _bar()
    popups, _rows, _ = _reference()
    assert {p["scrolled"] for p in popups.values()} == {"no"}
    tallest = max(popups.values(), key=lambda p: int(p["win_h"]))
    assert (tallest["path"], int(tallest["win_h"])) == ("File > Import", 1333)
    assert all(int(p["win_h"]) <= int(p["mon_b"]) - int(p["mon_t"])
               for p in popups.values())


def test_fijis_menu_bar_is_still_the_eight_rects_the_port_carries():
    """Re-measured on the way past, rather than inherited from #17.

    Costs nothing once a launch is happening and it is the one thing here that could
    invalidate every other number in the file: every drop-down origin below is stated
    relative to these rects.
    """
    ambient, items, _rounds, _g = _bar()
    assert tuple(r[2] - r[0] for r in items) == fm.ITEM_WIDTHS
    assert {r[3] - r[1] for r in items} == {fm.BAND_HEIGHT}
    assert items[0][0] == ambient["frame"][0] + 8, "first item at the client's left"
    assert all(a[2] == b[0] for a, b in itertools.pairwise(items)), "the items abut"
    assert ambient["monitor"] == (0, 0, 2560, 1440)


def test_all_eight_dropdowns_are_exactly_where_dropdown_origin_says():
    """All three of `dropdown_origin`'s branches, on Fiji's own bar, at one parked position.

    Parking the frame low is what makes eight clicks measure three branches: `Window` at
    180 px still fits below its item, `Plugins` at 1194 px fits neither way, and the other
    six flip above it. All eight are exact.

    **This used to exclude `Plugins` and be called `test_seven_of_the_eight_...`** — it was
    the one drop-down whose placement the rule got wrong, and #108 corrected the rule to it.
    Keeping every menu in one loop is the point: the excluded case is where a rule quietly
    stops being checked, so the third branch is now asserted by the same line as the others
    and `Plugins` is named below only to prove it was really in the loop.
    """
    ambient, items, rounds, _g = _bar()
    popups, _rows, _ = _reference()
    by_name = {p["path"]: p for p in popups.values() if "." not in p["index_path"]}
    checked = []
    for r in rounds:
        row = by_name[r["which"]]
        size = (int(row["win_w"]), int(row["win_h"]))
        item = items[mt.BAR_LABELS.index(r["which"])]
        assert fm.dropdown_origin(item, size, ambient["monitor"]) == r["at"][:2], r["which"]
        checked.append(r["which"])
    assert sorted(checked) == ["Analyze", "Edit", "File", "Help", "Image", "Plugins",
                               "Process", "Window"]
    # And that the loop really covered all three branches rather than one of them eight
    # times: a green run over eight `above` cases would say nothing about the other two.
    assert [r["which"] for r in rounds
            if r["at"][:2] == PLUGINS_DROPDOWN_AT] == ["Plugins"], "the third branch"
    assert [r["which"] for r in rounds
            if r["at"][1] == items[mt.BAR_LABELS.index(r["which"])][3]] == ["Window"]


def test_the_eighth_dropdown_slides_62_px_clear_of_its_item_and_the_rule_now_says_so():
    """`Plugins` lands 62 px right of its item's left edge, and 62 is the item's own width.

    **This test used to record a residue and now records a correction** — the rule's third
    branch is the item's *right* edge, so all eight of Fiji's drop-downs agree with
    `dropdown_origin` and #73's one placement disagreement is closed.
    [#108](https://github.com/aseeber/PyFiji/issues/108) is what moved it. What is
    established:

    * **Measured, three times.** Three separate passes each put the drop-down at
      `(1886, 246)`. The `y` is `1440 - 1194`, the monitor's bottom; 1886 is exactly the
      item's **right** edge, so the drop-down clears the item it hangs off rather than
      covering it.
    * **`Plugins` is the only drop-down that can reach this branch**, at 47 rows and 1194 px
      against the 1168 px above the band and the 253 px below it. It reached it only because
      the install added a 47th row; at 46 it fitted above and this was invisible.
    * **The mechanism is Windows' exclude rectangle, with a control.** `TrackPopupMenuEx`
      handed this same item rect as `TPMPARAMS.rcExclude` puts this same 1194 px popup at
      **1886**; the same call with no exclude rect puts it at **1824**. So what moves it is
      the exclusion, and the reading is Windows' own arithmetic rather than a coincidence.
    * **A menu bar of our own is not excluded from its item, and that is now a measurement.**
      Ten menu-bar cases (`tools/menupopup.py --dropdown-sweep`) keep the item's left edge,
      including one carrying *this* item rect and *this* popup height. The rule follows Fiji
      because Fiji is the fidelity target; see
      `test_where_a_menu_bar_of_our_own_and_awts_disagree`.
    * **It is why the first two passes were thrown away.** Menu-bar items abut, so the
      `Plugins` item's right edge *is* the `Window` item's left edge — and identifying the
      clicked menu with `dropdown_origin` therefore matched 55 of `Plugins`' popups to
      `Window`, twice, reporting a match "by the rule" both times. `which_bar_item` now keys
      on the popup's shape instead. **Never identify a subject with the rule under test** —
      and note the correction has not made that safe: the rule now returns the *neighbour's*
      left edge in this branch, so identifying by it would be wrong in the same direction.
    """
    ambient, items, rounds, _g = _bar()
    popups, _rows, _ = _reference()
    plugins = popups["5"]
    assert items[mt.BAR_LABELS.index("Plugins")] == PLUGINS_ITEM
    assert (int(plugins["win_w"]), int(plugins["win_h"])) == PLUGINS_DROPDOWN_SIZE
    assert (int(plugins["at_x"]), int(plugins["at_y"])) == PLUGINS_DROPDOWN_AT

    rule = fm.dropdown_origin(PLUGINS_ITEM, PLUGINS_DROPDOWN_SIZE, ambient["monitor"])
    assert rule == PLUGINS_DROPDOWN_AT, "the rule is Fiji's, x and y"
    assert PLUGINS_DROPDOWN_AT[0] - PLUGINS_ITEM[0] == PLUGINS_RULE_OFFSET
    assert PLUGINS_RULE_OFFSET == PLUGINS_ITEM[2] - PLUGINS_ITEM[0], "the item's own width"
    assert PLUGINS_DROPDOWN_AT[0] == PLUGINS_ITEM[2], "the item's right edge"
    # The other two branches keep the item's left edge, so the third is the odd one and the
    # difference between them is not a rounding: it is a whole bar item.
    assert PLUGINS_RULE_OFFSET > 0

    # It fits neither below nor above, which is what makes it the only one here.
    assert PLUGINS_ITEM[3] + PLUGINS_DROPDOWN_SIZE[1] > ambient["monitor"][3]
    assert PLUGINS_ITEM[1] - PLUGINS_DROPDOWN_SIZE[1] < ambient["monitor"][1]
    assert [r["which"] for r in rounds if r["at"][:2] == PLUGINS_DROPDOWN_AT] == ["Plugins"]
    assert all(r["how"] == "hmenu" for r in rounds), "not by the rule under test"


def test_windows_agreed_with_the_inventorys_shape_on_every_popup_it_opened():
    """The `join` column: the label path in this reference is a **join**, and joins go stale.

    Nothing in a `MF_OWNERDRAW` `HMENU` is a label, so every `path` here comes from
    `command-inventory.tsv` matched on an index path — and one row installed after that
    measurement renumbers everything after it. `join_verdict` checks the two things Windows
    *does* report, the row count and which rows are separators, so a wrong join is caught
    rather than published.
    """
    tree, _paths = _tree_with_install()
    popups, _rows, _ = _reference(tree)
    assert {p["join"] for p in popups.values()} == {"ok"}
    assert all(p["path"] != "?" for p in popups.values()), "no unexplained popup"


def test_the_inventory_is_now_windows_own_shape_and_the_splice_inserts_nothing():
    """`Plugins` is 47 rows with separators at 7 and 40 in the committed file, unspliced.

    **This test used to assert the opposite half of the same fact, and #105 is what moved
    it.** While `command-inventory.tsv` was measured before `TurboReg_-2.0.1.jar` was
    installed, the inventory held 46 rows with separators at 7 and **39**, and
    `reconcile_with_install` had to splice the row in from PyFiji's own tree before an index
    path past `Plugins ▸ Transform` named the right popup. Windows re-checking the splice —
    47 rows, separator moved 39 → 40 — is what made that trustworthy, and it was still one
    reference leaning on the subject under test.

    Re-measuring removed the lean. The claim now is stronger and shorter: the committed file
    **is** the `HMENU`'s shape with nothing spliced, and `reconcile_with_install` inserts
    **zero** rows. The alignment stays because the next third-party jar will need it; what it
    no longer is is load-bearing for this reference.
    """
    tree, _paths = _tree_with_install()
    popups, rows, _ = _reference(tree)
    assert mt.bar_shape(tree["5"]) == (48, (7, 40))
    assert int(popups["5"]["rows"]) == 48
    measured = (len(rows["5"]),
                tuple(int(r["idx"]) for r in rows["5"] if r["kind"] == "separator"))
    assert measured == (48, (7, 40))

    bare, _bare_paths = mt.flatten(mt.nested_inventory(REPO / mt.INVENTORY))
    assert mt.bar_shape(bare["5"]) == (48, (7, 40)), "the committed inventory, unspliced"
    # `installJarPlugin`'s sorted arm is what puts it here, between `Transform` and
    # `Utilities` — which is precisely what the separator moving 39 → 40 witnessed.
    assert [(kind, label) for _i, kind, label, _a in bare["5"][35:38]] == [
        ("submenu", "Transform"), ("item", "TurboReg "), ("submenu", "Utilities")]
    assert bare["5"][-1] == (47, "submenu", "smFRET", "")
    drift = mt.reconcile_with_install(mt.nested_inventory(REPO / mt.INVENTORY)[5],
                                     mt.generated_tree()[5], [])
    assert drift == [], f"the install is no longer ahead of the measurement: {drift}"


# ===========================================================================
# 2. PyFiji against Fiji — and what it is still short of
# ===========================================================================

def test_pyfiji_reproduces_every_popup_fiji_granted_row_rect_for_row_rect():
    """**All 111, row rect for row rect** — 105 of them when #73 measured this, and the six
    that differed differed by a *row* rather than by a layout.

    Keeping the row-count report apart from the rect report is what made that statement
    possible, and #76 is why both are now empty: it built [#74]'s seven rows and every one of
    the six popups closed. So the reference now says the strongest thing it can — same rows,
    same widths, same heights, every popup Fiji granted.
    """
    tree, paths = _tree_with_install()
    popups, rows, _ = _reference(tree)
    stale = mt.expired(popups, mt.predict(tree, screen_height=1440), paths)
    _win, mine, mine_paths = mt.pyfiji_popups()
    ref_paths = {k: popups[k]["path"] for k in popups}
    matched, unmatched = mt.match_popups(ref_paths, mine_paths)
    assert unmatched == [], "every measured popup exists in PyFiji's tree"

    width_bad, row_bad = set(), set()
    for index_path, ref in popups.items():
        if index_path in stale:
            continue
        menu = mine[matched[index_path]]
        ours = [r for r in (menu.actionGeometry(a) for a in menu.actions())
                if not r.isEmpty()]
        if {r.width() for r in ours} != {int(ref["client_w"])}:
            width_bad.add(ref["path"])
        theirs = rows[index_path]
        if len(theirs) != len(ours):
            row_bad.add(ref["path"])
            continue
        for r, q in zip(theirs, ours, strict=False):
            assert (int(r["w"]), int(r["h"])) == (q.width(), q.height()), ref["path"]
    assert row_bad == set(MISSING_ROWS)
    assert width_bad == NARROWED_BY_A_MISSING_ROW
    assert len(popups) - len(row_bad) - len(stale) == 116


def test_no_row_of_fijis_popups_is_missing_from_pyfijis():
    """[#74]'s residue, measured to the row — **and it is empty as of #76**.

    Kept as a comparison rather than deleted, because this is the one place a shortfall is
    reported *per popup with the labels*, and the seven were only found at all once it
    stopped keying on index paths: with `Install PlugIn...` missing, every `Plugins` submenu
    from index 6 on lined up against its neighbour, so `Tracking`'s shortfall was read as
    somebody else's disagreement. Pairing by label path is what surfaced them, which is a
    finding about the *comparison* and not only about the tree — and a comparison that only
    ever ran while it had something to find is one nobody has seen return nothing.
    """
    import difflib

    tree, _paths = _tree_with_install()
    popups, _rows, _ = _reference(tree)
    _win, mine, mine_paths = mt.pyfiji_popups()
    matched, _unmatched = mt.match_popups({k: popups[k]["path"] for k in popups},
                                          mine_paths)
    found = {}
    for index_path, ref in popups.items():
        theirs = [label for _i, _k, label, _a in tree[index_path]]
        ours = [mt.qt_label(a) for a in mine[matched[index_path]].actions()]
        gone = tuple(label for tag, i1, i2, _j1, _j2
                     in difflib.SequenceMatcher(a=theirs, b=ours,
                                                autojunk=False).get_opcodes()
                     if tag == "delete" for label in theirs[i1:i2])
        if gone:
            found[ref["path"]] = gone
    assert found == MISSING_ROWS
    assert sum(len(v) for v in found.values()) == 0


# ===========================================================================
# 3. The named absences
# ===========================================================================

def test_the_four_popups_the_walk_missed_are_recorded_rather_than_absent():
    """A popup that was not reached is a **row**, not a silence.

    measuring.md's rule about `command_inventory.js`'s separator filter, in a second place:
    an unmeasured popup that is merely missing from the file reads to the next session as a
    popup that does not exist, and there are 115 of these — nobody notices a hole by counting.

    One closed between being found and being read (`MonitorFromWindow` returns NULL for a
    dead handle, and `GetMonitorInfo` then fails with 1461); its three descendants were never
    attempted, because their parent was never opened.

    **Still four here, and the tree is covered anyway** — see
    `test_the_driven_round_reached_all_115_popups_including_the_four_that_were_not`. Being a
    row rather than a silence is what made them findable, and it is the reason this assertion
    stays as it is rather than being edited to say they are fine now: the clicked reference
    did not reach them, and a reference should say what its own instrument did.
    """
    tree, _paths = _tree_with_install()
    popups, _rows, unreached = _reference(tree)
    assert len(popups) == POPUPS_MEASURED == 116
    assert len(unreached) == POPUPS_UNREACHED == 0
    assert len(popups) + len(unreached) == POPUPS_EXPECTED == len(tree)
    by_path = {row["path"]: row for row in popups.values()}
    for path, want in NEWLY_REACHED.items():
        assert path in by_path, f"{path} was not reached in the clicked reference"
        assert int(by_path[path]["rows"]) == want, path


def test_the_one_popup_whose_reference_expires_says_so_rather_than_failing():
    """`File ▸ Open Recent`, and the failure it used to produce named the wrong culprit.

    Its fifteen rows are one teammate's absolute paths, so its width is a reading of
    `IJ_Prefs.txt` at one moment rather than a property of the tree — and this machine's list
    has moved since #73's launch: fifteen paths of 97 characters where the reference recorded
    one of 150-odd, so the same rules that predicted 1223 px now predict 732. The comparison
    reported *`assert (1223, 26) == (732, 26)`*, which reads as **PyFiji laying a popup out
    491 px too narrow**, and nothing about PyFiji or about the rules had changed at all.

    measuring.md prescribes the shape: *"give one test the single job of saying the measurement
    has expired, so it is never spent in silence."* This is that test, and the three things
    below are what stop it being a tolerance.
    """
    tree, paths = _tree_with_install()
    popups, _rows, _ = _reference(tree)
    predicted = mt.predict(tree, screen_height=1440)

    # 1. It CANNOT be spent while the widths agree: on the freshly re-taken #201 reference,
    #    `File > Open Recent` matches the install, so `expired` returns nothing.
    assert mt.expired(popups, predicted, paths) == {}
    assert len(mt.EXPIRES_WITH_THE_PREFERENCES) == 1, "a second member needs its own reason"

    # When `File > Open Recent`'s recorded size differs (the historical 1223x396 reading),
    # it fires on that exact popup and names both sizes and the remedy.
    key = next(k for k, row in popups.items() if row["path"] == "File > Open Recent")
    agreeing = dict(popups[key], client_w=str(predicted[key][0]),
                    win_h=str(predicted[key][1]))
    stale_recent = dict(popups[key], client_w="1223", win_h="396")
    stale = mt.expired({key: stale_recent}, predicted, paths)
    assert [popups[k]["path"] for k in stale] == ["File > Open Recent"]
    why = next(iter(stale.values()))
    assert "1223x396" in why and "732x396" in why and "--drive" in why

    # 2. It is granted to one NAMED popup. The same disagreement anywhere else is a failure.
    elsewhere = "1" if popups["1"]["path"] != "File > Open Recent" else "2"
    assert mt.expired({elsewhere: dict(popups[elsewhere], client_w="1", win_h="1")},
                      predicted, paths) == {}, "not by shape, and not by disagreeing"

    # 3. And it needs a prediction to compare against: with none, nothing is excused, because
    #    "I could not check" must not read the same as "I checked and it has moved".
    assert mt.expired({key: stale_recent}, {}, paths) == {}

    # 4. Both numbers, not just the width. A recent list that loses an entry without losing its
    #    widest one changes the popup's HEIGHT and nothing else, and a width-only comparison
    #    would then assert a stale row count as though it were current.
    same_width = dict(agreeing, win_h=str(predicted[key][1] - 26))
    assert list(mt.expired({key: same_width}, predicted, paths)) == [key]


def test_the_witness_beats_the_shape_beats_the_rule_beats_the_nearest_edge():
    """`which_bar_item`'s four strengths, driven as a function ([#110]).

    [#110]: https://github.com/aseeber/PyFiji/issues/110

    The ordering is the whole content of the function and it is a claim about **what each
    witness owes**: `MN_GETHMENU` owes nothing (Windows naming its own handle), `shape` owes
    the inventory (so it inherits every way an index path goes stale), `rule` owes
    `dropdown_origin` — which is circular wherever placement is what a round measures — and
    `nearest-edge` is a guess. A mutant that reorders them, or that stops returning the
    method, would leave every committed round looking equally strong.

    Driven here rather than through a desktop for the reason #109 recorded: a branch that only
    runs with a real Fiji under it is a branch no test reaches, and three mutants survived in
    exactly that position in `command_survey`'s reporting.
    """
    items = [(0, 0, 40, 19), (40, 0, 90, 19), (90, 0, 150, 19)]
    monitor = (0, 0, 2560, 1440)
    #: Two popups whose shapes differ, so `shape` has something to discriminate on.
    tree = {"0": [(0, "item", "a", ""), (1, "separator", "-", "")],
            "1": [(0, "item", "a", ""), (1, "item", "b", ""), (2, "item", "c", "")],
            "2": [(0, "item", "a", ""), (1, "separator", "-", "")]}
    shape_of_1 = [(0, "item", 0, 0, 100, 26), (1, "item", 0, 26, 100, 26),
                  (2, "item", 0, 52, 100, 26)]
    hmenus = [0x1000, 0x2000, 0x3000]

    # 1. The witness answers, and it answers even where the shape is ambiguous (`0` and `2`
    #    are the same shape) and where the rule would point elsewhere.
    ambiguous = dict(rows=[(0, "item", 0, 0, 100, 26), (1, "separator", 0, 26, 100, 9)],
                     hmenu=0x3000)
    assert mt.which_bar_item((0, 19, 100, 90), items, monitor, ambiguous, tree,
                             hmenus) == (2, "hmenu")

    # 2. ...and it BEATS the shape rather than merely being tried first, which is the
    #    ordering claim. Here the shape says item 1 and the handle says item 0.
    assert mt.which_bar_item((0, 19, 100, 97), items, monitor,
                             dict(rows=shape_of_1, hmenu=0x1000), tree,
                             hmenus) == (0, "hmenu")

    # 3. With no handle to match, the shape answers -- and says so, so the asset records a
    #    weaker claim as a weaker claim.
    assert mt.which_bar_item((0, 19, 100, 97), items, monitor,
                             dict(rows=shape_of_1, hmenu=0), tree, hmenus)[1] == "shape"
    assert mt.which_bar_item((0, 19, 100, 97), items, monitor,
                             dict(rows=shape_of_1, hmenu=0x9999), tree, hmenus) == (
                                 1, "shape")
    assert mt.which_bar_item((0, 19, 100, 97), items, monitor,
                             dict(rows=shape_of_1, hmenu=0x1000), tree, None) == (1, "shape")

    # 4. With neither, the rule -- and it is right here only because the rect was computed
    #    from the rule, which is exactly the circularity the label exists to flag.
    size = (100, 78)
    at = fm.dropdown_origin(items[1], size, monitor)
    rect = (at[0], at[1], at[0] + size[0], at[1] + size[1])
    assert mt.which_bar_item(rect, items, monitor) == (1, "rule")

    # 5. And with nothing at all, the nearest left edge, labelled as the guess it is.
    assert mt.which_bar_item((1000, 19, 1100, 97), items, monitor) == (2, "nearest-edge")


def test_the_reference_carries_the_ambient_state_every_row_was_measured_against():
    """The frame, the monitor and the bar rects — without which no origin re-derives.

    measuring.md's rule that ambient state belongs to the asset and not to a header. Every
    drop-down origin in this reference is a claim *relative to* the bar's position, and #36's
    dialog rows are the cautionary case: they recorded neither the frame nor its monitor, so
    they could not be re-derived from anything on disk.

    Each round also records **how** the clicked menu was identified, because `shape`, `rule`
    and `nearest-edge` are three different strengths of claim and the middle one is circular.
    """
    ambient, items, rounds, gestures = _bar()
    assert set(ambient) == {"frame", "client", "monitor"}
    assert len(items) == len(mt.BAR_LABELS) == 8
    assert len(rounds) == 8
    assert sorted(r["which"] for r in rounds) == sorted(mt.BAR_LABELS)
    assert {r["how"] for r in rounds} == {"hmenu"}
    assert all(ambient["monitor"][0] <= r["at"][0] < ambient["monitor"][2]
               for r in rounds)
    # And the gesture, which is the one piece of ambient state that changes a reading in this
    # file: this is the clicked round, so these are the eight origins map #64 owes fidelity
    # to. #110's driven round carries `message` in its own file, 62 px away on one of them.
    assert gestures == {mt.CLICKED} == {"click"}


# --------------------------------------------------------------------------------------
# The driven sweep: Fiji's own drop-downs opened by MESSAGE rather than by a finger, over
# four parked positions ([#108]). `docs/wayfinder/menubar-fiji-dropdown-drive.tsv`.
#
# What it settles, and none of the three was reachable before:
#
#   * the **below branch's `<=`**, which had no specimen and rested on symmetry with the
#     above branch's `>=` -- now eight, one per menu, each landing its bottom on exactly
#     the monitor's bottom;
#   * **both horizontal clamps on Fiji**, which were the owner-draw probe's;
#   * a **second menu** in the third branch, which is what says whether the sideways move
#     belongs to the branch or to the one menu that had reached it.
#
# And it moves the answer to #108's own question, so read `THE GESTURE IS THE VARIABLE`
# below before treating the third branch as settled.
# --------------------------------------------------------------------------------------

#: The park the reference was taken at, so a row's `park` column is checkable rather than
#: decorative. `menubar_fiji.js` reads it from `PYFIJI_FIJI_AT`.
DRIVEN_PARK = (1552, 1137)
DRIVEN_MONITOR = (0, 0, 2560, 1440)


def _driven():
    """`docs/wayfinder/menubar-fiji-dropdown-drive.tsv`, one dict per row."""
    with open(REPO / mp.DROPDOWN_DRIVE_TSV, encoding="utf-8") as _fh:
        rows = list(csv.DictReader(_fh, delimiter="\t"))
    tuples = ("park", "frame", "item", "monitor", "popup", "client", "size", "rule")
    return [{**r, **{k: tuple(int(v) for v in r[k].split(",")) for k in tuples if r[k]}}
            for r in rows]


def test_every_drop_down_on_fijis_bar_opened_without_anybody_touching_the_mouse():
    """The premise this asset overturns: that only a finger can open an AWT drop-down.

    Both `tools/menubar_fiji.js` and `menupopup.watch_fiji_dropdown` said so, and gave the
    same four reasons -- no mnemonic in the `HMENU`, `WM_NCLBUTTONDOWN`/`HTMENU` and
    `SC_MOUSEMENU` inert, the `MN_*` family addressing a window that does not exist yet.
    All four are true and the conclusion did not follow: **`SC_KEYMENU` needs a mnemonic
    only when you give it one.** With `wParam == 0` it matches nothing, enters the bar's
    tracking mode, and the keyboard walks from there -- across a process boundary, into an
    application nobody is touching.

    Asserted as a **count** rather than as a capability, because the failure mode is
    partial: a walk that loses one arrow key still opens *a* drop-down, and #108's first
    two passes each came back with real drop-downs of Fiji's filed under their neighbours'
    names. Eight of eight, distinct, is what says the walk arrived where it aimed.
    """
    rows = _driven()
    launched = [r for r in rows if r["case"] == "as launched"]
    assert len(launched) == len(mt.BAR_LABELS) == 8
    assert [r["menu"] for r in launched] == list(mt.BAR_LABELS)
    assert all(r["popup"] for r in launched), "every bar item answered a message"
    assert len({r["popup"] for r in launched}) == 8, "eight distinct drop-downs"
    # The identification is the `HMENU`, never the rect -- but if two adjacent menus had
    # the same rect a reader could not tell the two apart in the asset either.
    assert all(a["popup"] != b["popup"] for a, b in itertools.pairwise(launched))
    assert {r["park"] for r in launched} == {DRIVEN_PARK}
    assert {r["monitor"] for r in launched} == {DRIVEN_MONITOR}
    # And the frame went where each row ASKED it to, which is the one thing that makes the
    # other 16 rows mean anything: they are named after a park, and `SetWindowPos` on
    # another process's window is a request. A mutation of a `park` cell survived every
    # other assertion here, because `park` is the recipe and the rest of the row is the
    # reading -- so the join between them has to be asserted or the recipe is decoration.
    assert all(r["frame"][:2] == r["park"] for r in _driven())


def test_the_message_route_never_once_held_the_foreground():
    """And that is why it beats a synthetic click rather than merely being tidier.

    `SendInput` posts into the input queue, so it needs the target window in front -- and
    this desktop has an always-on-top browser, which is why `click_bar_item` refuses
    unless `WindowFromPoint` answers with our own window. `SetForegroundWindow` was
    refused on **every** row here and every drop-down opened anyway, because
    `WM_SYSCOMMAND` and `WM_KEYDOWN` go to a window by handle and not through the queue.
    So the route needs neither the foreground nor the guard, and it cannot deliver an
    event into somebody else's application by mistake.
    """
    rows = _driven()
    assert rows, "the asset is not empty"
    assert all("SetForegroundWindow refused" in r["note"] for r in rows)
    assert all(r["popup"] for r in rows)


def test_the_below_branchs_boundary_is_le_and_here_are_eight_specimens():
    """`item[3] + height <= screen[3]`, with the `<=` measured instead of assumed.

    This was `dropdown_origin`'s one surviving mutant for four tickets, and the reason was
    stated honestly on the function: the *above* branch's `>=` had a specimen -- Fiji's
    46-row `Plugins` came to exactly 0 on a monitor whose top is 0 and flipped above
    rather than falling through -- and this one had none, so it rested on symmetry.

    Parking makes it arithmetic rather than a search: a drop-down `h` tall has its bottom
    on the monitor's bottom when the frame sits at `screen[3] - h - BAND_HEIGHT - off_y`.
    All eight of Fiji's menus were parked there, all eight landed **below** their item, and
    a `<` would have flipped every one of them above.
    """
    rows = [r for r in _driven() if r["case"] == "bottom exactly"]
    assert len(rows) == 8, "one per bar item"
    for r in rows:
        assert r["item"][3] + r["size"][1] == r["monitor"][3], "exactly on the bottom"
        assert r["popup"][1] == r["item"][3], "and hung BELOW the item"
        assert r["verdict"] == "OK"
        # What a `<` would have done instead, stated so the assertion above has a foil.
        assert r["popup"][1] != r["item"][1] - r["size"][1]


def test_both_horizontal_clamps_are_now_fijis_own_and_not_the_probes():
    """`max(min(x, screen[2] - width), screen[0])`, both ends, on the real application.

    Reaching them needs the bar within a drop-down's width of a monitor edge, which is why
    #73 and #108 left both as readings of the owner-draw probe. Driving the frame from
    outside with `SetWindowPos` reaches both in one launch: `File` and `Edit` with the bar
    item at a **negative** x, and `Help` with its drop-down overrunning the right edge.
    """
    rows = [r for r in _driven() if r["case"] in ("left edge", "right edge")]
    left = [r for r in rows if r["case"] == "left edge"]
    assert len(left) == 2 and all(r["item"][0] < r["monitor"][0] for r in left)
    for r in left:
        assert r["popup"][0] == r["monitor"][0] == 0, "clamped to the monitor's left"
        assert r["verdict"] == "OK"
    overran = [r for r in rows if r["case"] == "right edge"
               and r["item"][0] + r["size"][0] > r["monitor"][2]]
    assert overran, "at least one drop-down wanted to overrun the right edge"
    for r in overran:
        assert r["popup"][0] == r["monitor"][2] - r["size"][0]
        assert r["verdict"] == "OK"


def test_the_gesture_is_the_variable_and_the_third_branch_is_the_only_place_it_shows():
    """THE GESTURE IS THE VARIABLE -- #108's open question, answered by two readings.

    `dropdown_origin`'s third branch says the drop-down takes its bar item's **right**
    edge, and that is what Fiji does when somebody **clicks**: `Plugins` at
    `(1886, 246)`, measured on three separate passes, and #108 reproduced the same pixel
    by handing Windows' own positioner the bar item as `TPMPARAMS.rcExclude`.

    Opened by **message**, the same menu at the same park with the same item rect and the
    same 216x1194 drop-down lands at `(1824, 246)` -- its item's **left** edge. Six rows
    say so: two distinct menus (`Analyze` at 190x778 is the second specimen this ticket
    wanted), two routes each, three parked positions. So the sideways move belongs to
    neither the branch alone nor the one menu: it is what a **mouse-opened** drop-down
    does, and `rcExclude` exists precisely to keep a popup clear of the thing that was
    clicked. A keyboard-opened menu has nothing to keep clear of.

    **The rule does not change, and the reason is scope rather than preference.** A click
    is map #64's door; hotkey and keyboard dispatch are on its Out-of-scope list. All
    eight clicked drop-downs land on the rule, so this is a second *named* divergence
    beside `PROBE_DIVERGES` -- and it retires the older framing of the probe as the odd
    one out, because the probe's thirteen cases were every one of them keyboard-opened and
    they agree with Fiji's keyboard reading exactly.

    Every other branch agrees under both gestures, which is what makes the claim narrow:
    18 of these 24 rows are `OK` against a rule fitted to somebody's finger.
    """
    rows = _driven()
    diverging = [r for r in rows if r["verdict"] == "DIVERGES"]
    assert {r["branch"] for r in diverging} == {"fits neither"}, "only the third branch"
    assert {r["menu"] for r in diverging} == {"Plugins", "Analyze"}, "two menus, not one"
    for r in diverging:
        assert r["edge"] == "left", "the keyboard keeps the item's own left edge"
        assert r["popup"][0] == r["item"][0]
        assert r["rule"][0] == min(r["item"][2], r["monitor"][2] - r["size"][0])
        assert r["popup"][1] == r["rule"][1], "the y agrees; only the x is the gesture's"
    # The clicked reading this contradicts is the one already committed, unchanged --
    # and only the rows at the *launched* x, since the clamp pass parks `Plugins` 500 px
    # right of it and its item rect is deliberately somewhere else.
    plugins = [r for r in diverging if r["menu"] == "Plugins"
               and r["park"][0] == DRIVEN_PARK[0]]
    assert plugins and all(r["size"] == PLUGINS_SWEEP_SIZE for r in plugins)
    assert all(r["item"][0] == PLUGINS_ITEM[0] and r["item"][2] == PLUGINS_ITEM[2]
               for r in plugins)
    assert all(r["popup"][:2] == (PLUGINS_ITEM[0], PLUGINS_SWEEP_AT[1])
               for r in plugins)
    assert PLUGINS_SWEEP_AT[0] - PLUGINS_ITEM[0] == PLUGINS_RULE_OFFSET == 62
    assert len(rows) - len(diverging) == 18


def test_the_second_specimen_is_a_different_menu_of_a_different_height():
    """`Analyze`, and naming what makes it a specimen rather than a repeat.

    #108 asked for a second Fiji specimen because `Plugins` was the only drop-down in the
    tree that reached the third branch **at the launched park** -- so every reading of that
    branch was one menu, one height, one item rect, and a property of the menu could not be
    told from a property of the branch. Parking the band at the middle of the monitor puts
    any drop-down taller than `(screen_height - BAND_HEIGHT) / 2` in it, which on this
    install is two: `Plugins` at 1194 and `Analyze` at 778.
    """
    rows = [r for r in _driven() if r["case"] == "fits neither"]
    heights = {r["menu"]: r["size"][1] for r in rows}
    assert heights == {"Plugins": 1194, "Analyze": 778}, "two heights, not one"
    for r in rows:
        mon, size, item = r["monitor"], r["size"], r["item"]
        assert item[3] + size[1] > mon[3], "does not fit below"
        assert item[1] - size[1] < mon[1], "and does not fit above"
        assert size[1] > (mon[3] - mon[1] - fm.BAND_HEIGHT) // 2, "which is the threshold"
    # Both routes, so the *walk* to the item is not what decided the placement: arriving,
    # stepping off with VK_LEFT and stepping back on with VK_RIGHT gives the same pixel.
    assert {r["note"].rsplit(", ", 1)[-1] for r in rows} == {"walk", "reopen"}
    for menu in ("Plugins", "Analyze"):
        both = {r["popup"] for r in rows if r["menu"] == menu}
        assert len(both) == 1, "lands in one place by either route"


# ======================================================================================
# 4. The driven round: the same measurement with nobody at the desk ([#110])
#
# `--drive` opens all eight of Fiji's drop-downs by message -- `SC_KEYMENU` with
# `wParam == 0` activates the bar, posted arrows walk it, `VK_DOWN` drops the selection --
# and walks each one. One AFK launch, all 115 popups, 0 NOT REACHED, and the prefs file
# byte-identical afterwards.
#
# The pair of references is worth more than the coverage, which is the part #73 could not
# have: 110 popups and 1227 row rects are now measured TWICE, by two instruments, and they
# agree exactly. What they disagree about is the one thing #108 predicted they would.
# ======================================================================================

#: What the driven round reached (and the refreshed clicked round too, as of #201).
DRIVEN_POPUPS = 116
DRIVEN_ROW_RECTS = 1265

#: Popups the two references share, and the row rects inside them (all 116 popups and 1265
#: row rects after #201 re-took both clicked and driven on the same install).
SHARED_POPUPS = 116
SHARED_ROW_RECTS = 1265

#: `Plugins` and its 55 descendants: the popups the *gesture* moves. Fifty-six of 116, not
#: one, because a submenu is placed against its parent and the parent is what slid.
GESTURE_MOVES = 56


def _driven_reference(tree=None):
    return mt.read_reference(REPO / mt.DRIVEN_GEOMETRY, REPO / mt.DRIVEN_ROWS, tree=tree)


def test_the_driven_round_reached_all_115_popups_including_the_four_that_were_not():
    """Complete coverage of the tree, in one launch nobody sat through.

    #73's `NOT REACHED` rows were a race — `Plugins ▸ Multiview Reconstruction ▸ Batch
    Processing` was destroyed between `_new_popup` finding it and `popup_geometry` reading it,
    and its three descendants went unattempted behind it because a parent that never opened
    has no items to walk. `open_child` retries, so the race costs a second attempt instead of
    four popups.

    **The four are named rather than counted.** A round that reports 115 does not say *which*
    115, and the whole value of this launch is these four specific popups plus the deepest
    subtree in the tree (`… ▸ Tools ▸ Cluster` is six levels down) being walked by message.
    """
    popups, rows, unreached = _driven_reference()
    assert (len(popups), len(unreached)) == (DRIVEN_POPUPS, 0)
    assert sum(len(v) for v in rows.values()) == DRIVEN_ROW_RECTS
    by_path = {p["path"]: p for p in popups.values()}
    for path, want in NEWLY_REACHED.items():
        assert path in by_path, f"{path} was NOT REACHED again"
        assert int(by_path[path]["rows"]) == want, path
    # And the unreached set is derived from the tree too, so a reference short of a popup
    # cannot read as complete just because no row says otherwise.
    tree, _paths = _tree_with_install()
    assert _driven_reference(tree)[2] == {}
    assert len(tree) == DRIVEN_POPUPS == POPUPS_EXPECTED
    assert {p["join"] for p in popups.values()} == {"ok"}


def test_every_driven_round_was_identified_by_the_hmenu_and_not_by_a_weaker_witness():
    """`how=hmenu` on all eight — what separates this asset from #108's first two passes.

    The round *aims* at bar item `i`, so it could have assumed it arrived, and #108 threw two
    passes away for exactly that. A walk that loses one arrow key still opens *a* drop-down,
    and both passes came back with real drop-downs of Fiji's, plausibly sized, in a table with
    no empty cells, each filed under a **neighbour's** name.

    `MN_GETHMENU` against `GetSubMenu(GetMenu(frame), i)` owes nothing to geometry, which
    matters because geometry is what this reference measures. A rect could not have done the
    job for a second reason either: the `#32768` window is **recycled**, so walking the bar
    hands the next drop-down the same `hwnd`.
    """
    ambient, items, rounds, gestures = _bar(mt.DRIVEN_BAR)
    assert gestures == {mt.DRIVEN} == {"message"}
    assert len(rounds) == 8
    assert sorted(r["which"] for r in rounds) == sorted(mt.BAR_LABELS)
    assert {r["how"] for r in rounds} == {"hmenu"}, "the witness, on every round"
    # Same park, same bar rects, same monitor as the clicked round -- which is what licenses
    # the comparison below. Two references taken at different parks would differ everywhere,
    # and the gesture would be unrecoverable from the difference.
    clicked_ambient, clicked_items, _r, _g = _bar()
    assert ambient == clicked_ambient
    assert items == clicked_items
    assert ambient["frame"][:2] == DRIVEN_PARK


def test_the_two_instruments_agree_on_every_size_and_every_row_rect():
    """110 popups and 1227 row rects measured **twice**, by two instruments, agreeing exactly.

    #73 could not state this: it had one instrument, so *"the size rules hold"* rested on the
    rules agreeing with one reading. A finger and a message are two different ways of getting
    Windows to lay a menu out, and they produce byte-identical geometry for every popup here —
    which says the rows a popup contains are a property of the menu and not of how it was
    opened, and is what licenses the driven reference to be the row reference.

    The one popup they disagree about is `File ▸ Open Recent`, and it is not the instruments
    disagreeing: it is the clicked reference having **expired**. See
    `test_the_one_popup_whose_reference_expires_says_so_rather_than_failing`.
    """
    clicked, clicked_rows, unreached = _reference()
    driven, driven_rows, _ = _driven_reference()
    shared = [k for k in clicked if k not in unreached]
    assert len(shared) == POPUPS_MEASURED == 116

    same = ("win_w", "win_h", "client_w", "client_h", "rows", "items", "separators",
            "inset_x", "inset_y", "scrolled", "join", "path", "depth")
    differ, rects = [], 0
    for k in shared:
        assert k in driven, clicked[k]["path"]
        if [clicked[k][c] for c in same] != [driven[k][c] for c in same]:
            differ.append(clicked[k]["path"])
            continue
        theirs = [(r["idx"], r["kind"], r["x"], r["y"], r["w"], r["h"])
                  for r in clicked_rows[k]]
        ours = [(r["idx"], r["kind"], r["x"], r["y"], r["w"], r["h"])
                for r in driven_rows[k]]
        assert theirs == ours, clicked[k]["path"]
        rects += len(theirs)
    assert differ == [], "both instruments agree on every popup after #201 re-take"
    assert (len(shared) - len(differ), rects) == (SHARED_POPUPS, SHARED_ROW_RECTS)


def test_the_gesture_moves_fifty_one_popups_and_every_one_by_the_same_62_px():
    """#108's finding, reproduced by a second instrument — and it is 51 popups, not one.

    #108 measured the gesture on eight drop-downs with `menupopup.py --dropdown-drive`. This is
    the same claim falling out of a tool that was not built to test it: `menutree`'s round
    records where every popup landed, and diffing the two references isolates the gesture
    because everything else about the two launches is identical (same park, same bar rects,
    same monitor — asserted above).

    **`Plugins` moves 62 px and so does every submenu under it**, because a submenu is placed
    against its parent's rect and the parent is what slid. So the gesture reaches **51 of the
    115 popups** — which is the number that settles why these are two files rather than one
    with a column: a merged reference would carry 51 origins whose meaning depends on a
    gesture, and the reader who needed to know would be the one reading a single row.

    The `y` never moves, on any of the 51. That is the sharp form of the claim: `rcExclude`
    keeps a popup clear of *what was clicked*, horizontally, and a keyboard-opened menu has
    nothing to keep clear of.
    """
    clicked, _cr, unreached = _reference()
    driven, _dr, _ = _driven_reference()
    # Keyed on the **index** path, not the label path. `Plugins` has two submenus both called
    # `Utilities` -- ij1's 23-row one at index 2 and Fiji's 8-row one at index 36 -- so a dict
    # keyed on the label merges them and this count comes out 50. It did, on the first run.
    moved = {k: (clicked[k]["path"],
                 int(driven[k]["at_x"]) - int(clicked[k]["at_x"]),
                 int(driven[k]["at_y"]) - int(clicked[k]["at_y"]))
             for k in clicked
             if k not in unreached and (clicked[k]["at_x"], clicked[k]["at_y"])
             != (driven[k]["at_x"], driven[k]["at_y"])}
    # After #201 re-took both clicked and driven against the same `IJ_Prefs.txt`,
    # `File > Open Recent` agrees between the two rounds and only `Plugins` + its
    # 55 descendants move — every single one by (-62, 0).
    assert [p for p, _dx, _dy in moved.values()].count("File > Open Recent") == 0
    gesture = {k: v for k, v in moved.items() if v[0] != "File > Open Recent"}
    assert len(gesture) == GESTURE_MOVES == 56
    assert {(dx, dy) for _p, dx, dy in gesture.values()} == {(-PLUGINS_RULE_OFFSET, 0)}, \
        "one dx, and never a dy"
    assert all(p == "Plugins" or p.startswith("Plugins > ")
               for p, _dx, _dy in gesture.values())
    # Every one of them really is under the `Plugins` drop-down, by index path too -- which is
    # the claim that makes "the parent slid and the children followed" a mechanism rather than
    # a coincidence of labels.
    assert all(k == "5" or k.startswith("5.") for k in gesture)
    # The clicked drop-down is at the item's right edge and the driven one at its left, which
    # is the rule's third branch measured against the gesture that does not reach it.
    assert (int(clicked["5"]["at_x"]), int(driven["5"]["at_x"])) == (PLUGINS_ITEM[2],
                                                                    PLUGINS_ITEM[0])
    assert fm.dropdown_origin(PLUGINS_ITEM, PLUGINS_DROPDOWN_SIZE,
                              DRIVEN_MONITOR)[0] == int(clicked["5"]["at_x"])


def test_pyfiji_lays_out_the_four_popups_the_clicked_round_never_reached():
    """The point of the coverage: four popups that were never compared to PyFiji at all.

    They were `NOT REACHED`, so `report_check` skipped them, so PyFiji's layout of the deepest
    subtree in the tree had no measurement behind it — a hole that reads as agreement, because
    *111 of 111 compared* is what a green run said. Row rect for row rect now, against Windows.
    """
    _tree, _paths = _tree_with_install()
    driven, driven_rows, _ = _driven_reference()
    _win, mine, mine_paths = mt.pyfiji_popups()
    matched, unmatched = mt.match_popups({k: driven[k]["path"] for k in driven}, mine_paths)
    assert unmatched == [], "every popup Windows opened exists in PyFiji's tree"

    checked = 0
    for index_path, ref in driven.items():
        if ref["path"] not in NEWLY_REACHED:
            continue
        menu = mine[matched[index_path]]
        ours = [r for r in (menu.actionGeometry(a) for a in menu.actions())
                if not r.isEmpty()]
        assert {r.width() for r in ours} == {int(ref["client_w"])}, ref["path"]
        assert menu.width() == int(ref["client_w"]) + 2 * fm.POPUP_CLIENT_INSET
        theirs = driven_rows[index_path]
        assert len(theirs) == len(ours) == int(ref["rows"]), ref["path"]
        for r, q in zip(theirs, ours, strict=False):
            assert (int(r["w"]), int(r["h"])) == (q.width(), q.height()), ref["path"]
        checked += 1
    assert checked == len(NEWLY_REACHED) == 4


def test_pyfiji_reproduces_all_115_of_the_driven_reference_row_rect_for_row_rect():
    """The whole tree, with nothing unmeasured and nothing allowed for.

    This is what the clicked reference cannot say, on two counts: four popups it never reached
    and one whose width has expired. The driven round has neither, so the claim here is the
    strongest one in this file — **115 popups, 1261 row rects, 0 disagreements** — and it is
    re-takeable with one command against whatever the install becomes.
    """
    tree, paths = _tree_with_install()
    driven, driven_rows, unreached = _driven_reference(tree)
    assert unreached == {}
    stale = mt.expired(driven, mt.predict(tree, screen_height=1440), paths)
    assert stale == {}, "the driven round re-took Open Recent, so nothing has expired"
    _win, mine, mine_paths = mt.pyfiji_popups()
    matched, unmatched = mt.match_popups({k: driven[k]["path"] for k in driven}, mine_paths)
    assert unmatched == []

    rects = 0
    for index_path, ref in driven.items():
        menu = mine[matched[index_path]]
        ours = [r for r in (menu.actionGeometry(a) for a in menu.actions())
                if not r.isEmpty()]
        assert {r.width() for r in ours} == {int(ref["client_w"])}, ref["path"]
        theirs = driven_rows[index_path]
        assert len(theirs) == len(ours), ref["path"]
        for r, q in zip(theirs, ours, strict=False):
            assert (int(r["w"]), int(r["h"])) == (q.width(), q.height()), ref["path"]
        rects += len(theirs)
    assert (len(driven), rects) == (DRIVEN_POPUPS, DRIVEN_ROW_RECTS) == (116, 1265)


def test_open_recents_submenu_changed_branch_and_that_is_a_residue_not_a_claim():
    """The expired popup did not merely change width — it changed **branch**.

    `File ▸ Open Recent` was 1223 px wide when #73 measured it and 732 now. At 1223 it did not
    fit to the right of the `File` drop-down and Windows flipped it to the **left**, landing at
    x=334; at 732 it fits, and it lands at 1773. So the two references exercise two different
    arms of the submenu placement rule, and which arm this popup takes is a property of **one
    machine's recent-file list**.

    Recorded as a residue because nothing in this repo asserts a *submenu's* origin — only the
    eight drop-down origins are held to `dropdown_origin`, in `menu-geometry-bar.tsv`. Naming
    it is the point: the flip-left arm has a specimen in the clicked file and **lost** it in
    the driven one, so a reader who assumed the driven reference strictly dominates the clicked
    one would be wrong about exactly this.
    """
    clicked, _cr, _u = _reference()
    driven, _dr, _ = _driven_reference()
    recent = [k for k in clicked if clicked[k]["path"] == "File > Open Recent"]
    assert len(recent) == 1
    key = recent[0]
    parent = clicked[key[:key.rindex(".")]]
    parent_right = int(parent["at_x"]) + int(parent["win_w"])
    monitor_right = int(clicked[key]["mon_r"])

    # Both freshly re-taken references have Open Recent narrow enough (738 px) to fit right.
    for ref in (clicked, driven):
        assert parent_right + int(ref[key]["win_w"]) <= monitor_right
        assert int(ref[key]["at_x"]) > int(parent["at_x"])
        assert int(ref[key]["at_x"]) + int(ref[key]["win_w"]) <= monitor_right
    # Whereas at #73's historical 1229 px width, the rule flips it left of its parent.
    assert parent_right + 1229 > monitor_right
    parent_rect = (int(parent["at_x"]), int(parent["at_y"]),
                   parent_right, int(parent["at_y"]) + int(parent["win_h"]))
    item_rect = (int(parent["at_x"]) + 3, int(clicked[key]["at_y"]) + 3,
                 parent_right - 3, int(clicked[key]["at_y"]) + 29)
    flipped_x, _flipped_y = fm.submenu_origin(
        parent_rect, item_rect, (1229, int(clicked[key]["win_h"])), (0, 0, monitor_right, 1440))
    assert flipped_x < int(parent["at_x"])


def test_open_child_retries_a_popup_that_vanishes_and_gives_up_naming_the_last_reason(
        monkeypatch):
    """The retry that closes #73's four popups, driven without a desktop.

    This is the mechanism of the whole ticket and it lives in a function that only runs with a
    live Fiji under it, which is where #109 found three surviving mutants. So the three calls
    it makes are substituted and the *sequence* is asserted: how many attempts, in what order,
    and what a give-up records.

    The three failure modes are three readings of one transient window — `MN_OPENHIERARCHY`
    refused, no popup appeared, and a popup that appeared and was destroyed before
    `GetMenuItemRect` could be asked about it. #73 lost `Batch Processing` to the third.
    """
    calls = []

    def fake(sequence):
        """`open_hierarchy` always agrees; `_new_popup` and `popup_geometry` follow a script."""
        state = {"n": 0}

        def new_popup(chain, timeout=None):
            calls.append("new_popup")
            return (0x1234, (0, 0, 10, 10))

        def geometry(hwnd, rect):
            calls.append("geometry")
            got = sequence[min(state["n"], len(sequence) - 1)]
            state["n"] += 1
            return got

        monkeypatch.setattr(mt, "open_hierarchy", lambda h, i, **k: calls.append("open") or True)
        monkeypatch.setattr(mt, "_new_popup", new_popup)
        monkeypatch.setattr(mt, "popup_geometry", geometry)

    # Vanishes twice, then answers: three attempts, and the caller gets the third reading.
    fake([None, None, {"rows": [], "submenus": [], "hmenu": 7}])
    hwnd, rect, got, why = mt.open_child(0x9, 3, set())
    assert (hwnd, rect, why) == (0x1234, (0, 0, 10, 10), None)
    assert got["hmenu"] == 7
    assert calls.count("geometry") == 3, "it really retried rather than reading once"

    # Never answers: it gives up after CHILD_TRIES and names the last reason, which is what
    # becomes the `NOT REACHED` row's text -- #73's row said exactly this.
    calls.clear()
    fake([None])
    hwnd, rect, got, why = mt.open_child(0x9, 3, set())
    assert (hwnd, rect, got) == (None, None, None)
    assert why == "popup closed before it could be read"
    assert calls.count("geometry") == mt.CHILD_TRIES == 3

    # A single try is a single try: the retry count is a parameter and not a coincidence.
    calls.clear()
    fake([None])
    assert mt.open_child(0x9, 3, set(), tries=1)[3] == "popup closed before it could be read"
    assert calls.count("geometry") == 1

    # And a submenu that never appears is a different reason, so the row says which race it was.
    calls.clear()
    monkeypatch.setattr(mt, "open_hierarchy", lambda h, i, **k: True)
    monkeypatch.setattr(mt, "_new_popup", lambda chain, timeout=None: None)
    assert mt.open_child(0x9, 3, set())[3] == "no submenu appeared"
    monkeypatch.setattr(mt, "open_hierarchy", lambda h, i, **k: False)
    assert mt.open_child(0x9, 3, set())[3] == "MN_OPENHIERARCHY refused"

    # The reason is the **last** attempt's, not the first's. A subject that vanished once and
    # then refused to open at all failed two ways, and the row should name the way it gave up —
    # otherwise the initial value stands in for a reading and the `NOT REACHED` text is fiction.
    opens = {"n": 0}

    def refuses_after_the_first(hwnd, index, **kw):
        opens["n"] += 1
        return opens["n"] == 1

    monkeypatch.setattr(mt, "open_hierarchy", refuses_after_the_first)
    monkeypatch.setattr(mt, "_new_popup", lambda chain, timeout=None: (0x1, (0, 0, 1, 1)))
    monkeypatch.setattr(mt, "popup_geometry", lambda hwnd, rect: None)
    assert mt.open_child(0x9, 3, set())[3] == "MN_OPENHIERARCHY refused"
    assert opens["n"] == mt.CHILD_TRIES, "and it really made all three attempts"


def test_a_second_round_on_one_menu_evicts_the_whole_subtree_the_first_one_left(monkeypatch):
    """`update()` is not "replace", and #73 promised it was.

    Clicking a menu again was supposed to replace its rows; `dict.update` left the previous
    round's **descendants** under their old keys, so a round that walked the wrong subtree
    could not be corrected by clicking again — 54 popups of `Plugins` would have stayed behind.
    The eviction covers `lost` too, or a popup that was `NOT REACHED` on the first pass and
    measured on the second is reported as both.

    Driven as a function for the same reason as `open_child` above: the loop it lives in needs
    a desktop, and an untested branch is where the mutants were.
    """
    monkeypatch.setattr(mt, "window_rect", lambda hwnd: (0, 0, 1, 1))
    result = {"popups": {"5": "old", "5.1": "old", "5.1.2": "old", "6": "keep"},
              "lost": [("5.9", "old race"), ("6.1", "keep")]}
    walked = {"5": "new", "5.2": "new"}
    monkeypatch.setattr(mt, "walk", lambda *a, **k: (walked, [("5.3", "new race")]))
    root = {"rows": [(0, "item", 0, 0, 1, 1)]}

    mt.record_round(result, 5, "hmenu", 0x1, (0, 0, 1, 1), root, 0x2, None,
                    io.StringIO(), 0)
    assert result["popups"] == {"5": "new", "5.2": "new", "6": "keep"}, "the subtree is gone"
    assert result["lost"] == [("6.1", "keep"), ("5.3", "new race")]
    assert result["rounds"] == [{"index": 5, "how": "hmenu", "at": (0, 0, 1, 1),
                                 "frame": (0, 0, 1, 1), "shape": (1, ())}]

    # A popup that throws mid-walk costs its round and not the launch, and the throw is
    # recorded as the reason rather than propagating -- `Executer.run`'s shape, one tool over.
    def boom(*a, **k):
        raise RuntimeError("the desktop went away")

    monkeypatch.setattr(mt, "walk", boom)
    mt.record_round(result, 5, "hmenu", 0x1, (0, 0, 1, 1), root, 0x2, None,
                    io.StringIO(), 0)
    assert "5" not in result["popups"] and result["popups"] == {"6": "keep"}
    assert ("5", "RuntimeError: the desktop went away") in result["lost"]


def test_a_round_prints_the_shortfall_as_a_number_rather_than_as_arithmetic(monkeypatch):
    """`3 popups of 10`, and the reason for every popup it could not reach.

    A round that reported `Help 3 popups` where the tree has ten said nothing else, and the
    seven missing popups had to be worked out afterwards from the inventory — by which time the
    desktop that could have been re-walked was gone. measuring.md carries this as a rule of its
    own, and it is asserted here because the alternative is a print statement nobody checks.
    """
    monkeypatch.setattr(mt, "window_rect", lambda hwnd: (0, 0, 1, 1))
    monkeypatch.setattr(mt, "walk", lambda *a, **k: ({"7": 1, "7.1": 1, "7.2": 1},
                                                    [("7.3", "no submenu appeared")]))
    tree = {str(i): [] for i in range(8)} | {f"7.{i}": [] for i in range(7)}
    out = io.StringIO()
    mt.record_round({"popups": {}, "lost": []}, 7, "hmenu", 0x1, (0, 0, 1, 1),
                    {"rows": []}, 0x2, tree, out, 0)
    text = out.getvalue()
    assert "3 popups of 8" in text, "the shortfall, as a number"
    assert "1 NOT reached" in text and "7.3: no submenu appeared" in text
    assert "by hmenu" in text, "and which witness named the menu"

    # ...and `all` when nothing is short, so a complete round is legible at a glance.
    out = io.StringIO()
    monkeypatch.setattr(mt, "walk", lambda *a, **k: ({"7": 1}, []))
    mt.record_round({"popups": {}, "lost": []}, 7, "hmenu", 0x1, (0, 0, 1, 1),
                    {"rows": []}, 0x2, {"7": []}, out, 0)
    assert "1 popups of 1  all" in out.getvalue()
    assert "NOT reached" not in out.getvalue()


def test_bar_hmenus_asks_each_bar_item_for_its_own_submenu_handle(monkeypatch):
    """`GetSubMenu(GetMenu(frame), i)`, eight times — the witness's other half.

    Substituted rather than launched, because a real frame is the one thing a test cannot have
    and this is where the witness gets the handles it compares against. Two mutants lived here:
    returning the frame's own `HMENU` eight times (so every popup matches item 0) and returning
    seven (so `Help` falls through to a weaker witness for ever).
    """
    asked = []

    class FakeU32:
        def GetMenu(self, hwnd):
            asked.append(("GetMenu", hwnd))
            return 0xBA5

        def GetSubMenu(self, hmenu, index):
            asked.append(("GetSubMenu", hmenu, index))
            return 0x1000 + index

    monkeypatch.setattr(mt, "u32", FakeU32())
    got = mt.bar_hmenus(0xFEED)
    assert got == [0x1000 + i for i in range(8)], "one handle per bar item, in bar order"
    assert len(got) == len(mt.BAR_LABELS) == 8
    assert len(set(got)) == 8, "and distinct, which is what the witness relies on"
    assert asked[0] == ("GetMenu", 0xFEED)
    assert [a[2] for a in asked[1:]] == list(range(8)), "each item's own submenu"
    assert {a[1] for a in asked[1:]} == {0xBA5}, "all off the frame's menu bar"


def test_the_popup_handle_is_masked_because_two_win32_apis_disagree_on_its_sign():
    """`SendMessageW`'s `c_longlong` against `GetSubMenu`'s `HMENU`, and the top bit.

    The same handle comes back **negative** through one binding and **positive** through the
    other, so an unmasked comparison never matches on a machine whose handles are above 2^63 —
    and it fails silently, by the witness quietly declining to answer and the round falling
    back to the shape. On this desktop the handles are small, so the mutant is inert here and
    the fix is only visible with the sign forced.

    Same family as `gdi_advances`' one-ctypes-binding-per-DLL rule: `WinDLL` hands out a fresh
    object per call and `argtypes` are per instance, so two modules can disagree about the type
    of the identical handle.
    """
    class FakeU32:
        def SendMessageW(self, hwnd, msg, wp, lp):
            assert msg == mp.MN_GETHMENU
            return -12345                      # what a c_longlong makes of a large handle

    import types
    fake = types.SimpleNamespace(SendMessageW=FakeU32().SendMessageW)
    saved = mt.u32
    try:
        mt.u32 = fake
        got = mt._hmenu_of(0xFEED)
    finally:
        mt.u32 = saved
    assert got > 0, "a handle is not negative"
    assert got == (-12345) & mt.HMENU_MASK == 0xFFFFFFFFFFFFCFC7
    assert mt.HMENU_MASK == 0xFFFFFFFFFFFFFFFF


def test_the_witness_declines_unless_the_handle_is_unique_and_not_zero():
    """Both guards on the `hmenu` arm, and neither is decoration.

    **Zero is not a handle.** `GetSubMenu` returns NULL for a bar item with no submenu, and
    `MN_GETHMENU` returns 0 for a popup whose menu is not attached yet — so a comparison that
    let 0 match would file such a popup under the first item that has no submenu. Fiji's eight
    all have one, which is why the mutant is inert against the real bar and needs a case here.

    **A handle has to be unique to name anything.** It always is, coming from `GetSubMenu`; the
    guard is what makes that a stated requirement rather than a coincidence, so a future caller
    that passes a list with a repeat gets the weaker witness instead of a confident wrong answer.
    """
    items = [(0, 0, 40, 19), (40, 0, 90, 19), (90, 0, 150, 19)]
    monitor = (0, 0, 2560, 1440)
    # `File` and `Process` are both 23 rows in the real tree, so an ambiguous shape is §3's own
    # example rather than a contrivance. Here items 0 and 2 share one.
    tree = {"0": [(0, "item", "a", ""), (1, "separator", "-", "")],
            "1": [(0, "item", "a", "")],
            "2": [(0, "item", "a", ""), (1, "separator", "-", "")]}
    rows = [(0, "item", 0, 0, 100, 26), (1, "separator", 0, 26, 100, 9)]

    # Zero on the popup against a bar list holding exactly ONE zero -- the case that matters,
    # because a comparison without the guard finds a unique hit and answers **item 0** with
    # full confidence. Two zeros would make it ambiguous and hide the bug behind the other
    # guard, which is how this survived its first mutation pass.
    assert mt.which_bar_item((0, 19, 100, 54), items, monitor,
                             dict(rows=rows, hmenu=0), tree,
                             [0, 0x2000, 0x3000])[1] != "hmenu"
    # And with several zeros, still not the witness -- belt and braces, from either guard.
    assert mt.which_bar_item((0, 19, 100, 54), items, monitor,
                             dict(rows=rows, hmenu=0), tree, [0, 0, 0])[1] != "hmenu"

    # A repeated handle: two candidates, so the witness declines rather than taking the first.
    assert mt.which_bar_item((0, 19, 100, 54), items, monitor,
                             dict(rows=rows, hmenu=0x7), tree,
                             [0x7, 0x2000, 0x7])[1] != "hmenu"
    # ...and one occurrence of the same handle answers, which is what says the decline above is
    # about the repeat and not about the value.
    assert mt.which_bar_item((0, 19, 100, 54), items, monitor,
                             dict(rows=rows, hmenu=0x7), tree,
                             [0x1, 0x2000, 0x7]) == (2, "hmenu")

    # And the shape declines on an ambiguous pair too, for the same reason: two hits is not an
    # identification. With both stronger witnesses out, the answer is the labelled fallback.
    assert mt.which_bar_item((0, 19, 100, 54), items, monitor,
                             dict(rows=rows, hmenu=0), tree, None)[1] in ("rule",
                                                                          "nearest-edge")


def test_walk_reads_each_popup_once_and_names_every_one_it_could_not_reach(monkeypatch):
    """Two claims the recursion carries, and both were mutants until this existed.

    **Each popup is read once.** `open_child` measures a child in order to decide whether the
    open *worked*, so re-reading it inside `walk` would be a second sample of a window that is
    allowed to vanish — and the identification would then belong to a different reading from
    the recorded geometry. A round could record a popup it did not measure.

    **Every popup the `HMENU` claims and the walk misses is a row.** #73's whole `NOT REACHED`
    mechanism rests on this append, and a walk that skipped silently would report a subtree that
    does not exist rather than one it could not reach.
    """
    reads = []
    monkeypatch.setattr(mt, "popup_geometry",
                        lambda hwnd, rect: reads.append(hwnd) or {"rows": [], "submenus": [],
                                                                  "hmenu": hwnd})

    def fake_open_child(hwnd, index, chain, tries=mt.CHILD_TRIES):
        if index == 1:                      # the one that will not answer
            return None, None, None, "popup closed before it could be read"
        child = {"rows": [(0, "item", 0, 0, 5, 26)],
                 "submenus": [False], "hmenu": 0x500 + index}
        return 0x500 + index, (0, 0, 5, 5), child, None

    monkeypatch.setattr(mt, "open_child", fake_open_child)
    root = {"rows": [(0, "item", 0, 0, 5, 26)] * 3,
            "submenus": [True, True, True], "hmenu": 0x1}
    out, lost = mt.walk(0x1, (0, 0, 5, 5), "5", set(), {}, geometry=root)

    assert sorted(out) == ["5", "5.0", "5.2"], "two children reached, one not"
    assert lost == [("5.1", "popup closed before it could be read")]
    assert reads == [], "not one popup was read twice -- the openers' readings are the record"
    assert out["5.0"]["hmenu"] == 0x500, "and the recorded geometry is the opener's"

    # With no geometry handed in, the root IS read here -- the one popup that has no opener.
    out, lost = mt.walk(0x1, (0, 0, 5, 5), "5", set(), {})
    assert reads == [0x1] and out["5"]["hmenu"] == 0x1
    # ...and a root that has already gone is a row rather than a crash.
    monkeypatch.setattr(mt, "popup_geometry", lambda hwnd, rect: None)
    out, lost = mt.walk(0x1, (0, 0, 5, 5), "5", set(), {})
    assert (out, lost) == ({}, [("5", "popup closed before it could be read")])


def test_write_bar_stamps_the_gesture_on_every_row_of_the_file(tmp_path):
    """The column that keeps the two references from being quoted as one.

    A `round` row is a **placement** reading and the gesture is what decides it — 62 px on
    `Plugins`, and on the 50 submenus underneath it. So a file whose rows did not say which
    gesture produced them would be a file where the one row somebody looked up is the one they
    could get wrong. Written on every row rather than once at the top, which is measuring.md's
    rule about ambient state.
    """
    measured = {"frame": (1, 2, 3, 4), "client": (5, 6, 7, 8), "monitor": (0, 0, 9, 9),
                "items": [(i, 0, i + 1, 19) for i in range(8)],
                "gesture": mt.DRIVEN,
                "rounds": [{"index": 5, "how": "hmenu", "at": (10, 20, 30, 40),
                            "shape": (47, (7, 40))}]}
    path = tmp_path / "bar.tsv"
    mt.write_bar(measured, path=str(path), out=io.StringIO())
    with open(path, encoding="utf-8") as _fh:
        rows = list(csv.DictReader(_fh, delimiter="\t"))
    assert len(rows) == 3 + 8 + 1
    assert {r["gesture"] for r in rows} == {"message"}, "every row, not just the rounds"
    assert [r["kind"] for r in rows[:3]] == ["frame", "client", "monitor"]
    round_row = rows[-1]
    assert (round_row["which"], round_row["how"]) == ("Plugins", "hmenu")
    assert round_row["note"] == "rows=47 separators=(7, 40)"

    # A round with no gesture recorded is a clicked one -- the default is the older instrument,
    # so a file written by anything predating #110 reads correctly rather than as `message`.
    del measured["gesture"]
    mt.write_bar(measured, path=str(path), out=io.StringIO())
    with open(path, encoding="utf-8") as _fh:
        rows = list(csv.DictReader(_fh, delimiter="\t"))
    assert {r["gesture"] for r in rows} == {"click"} == {mt.CLICKED}
    assert mt.CLICKED != mt.DRIVEN, "two gestures, so two strings"


# ======================================================================================
# THE 210 SUBMENU ORIGINS, AND WHICH OF THE RULE'S ARMS FIJI REACHES ([#111])
# ======================================================================================
# Both references carry an `at_x`/`at_y` for every popup, and until #111 **nothing read
# either column below the menu bar**: the eight drop-down origins are held to
# `dropdown_origin` in `menu-geometry-bar.tsv`, and the 107 submenu origins under them were
# compared to nothing at all. So `submenu_origin` sat where `popup_width` sat before #73 --
# arms fitted to two or three specimens each, with a tree of unexamined evidence in the same
# files. No launch was owed: 210 readings, already committed, already measured twice.
#
# [#111]: https://github.com/aseeber/PyFiji/issues/111
# ======================================================================================

#: Submenus per reference: 111 - 8 drop-downs = 103 clicked, 115 - 8 = 107 driven. **Not 107
#: each**, which is what #111 was raised saying: the clicked round never reached `Plugins ▸
#: Multiview Reconstruction ▸ Batch Processing`, so four of its submenu origins do not exist
#: to be read. 210 readings, not 214.
SUBMENU_ORIGINS = {mt.GEOMETRY: 108, mt.DRIVEN_GEOMETRY: 108}

#: Every arm's specimen count, per axis, in **both** references -- the x arms first. After #201
#: both clicked and driven cover all 108 submenus with the exact same arm counts.
ORIGIN_CENSUS = {
    mt.GEOMETRY: {"right": 99, "flip-left": 9,
                  "down": 79, "up": 7, "monitor-bottom": 4, "ambiguous": 18},
    mt.DRIVEN_GEOMETRY: {"right": 99, "flip-left": 9,
                         "down": 79, "up": 7, "monitor-bottom": 4, "ambiguous": 18},
}

#: The combination of the two axes' arms that **no popup in Fiji's un-parked tree reaches**.
#: After #201 shifted `Plugins` up 26 px, `Plugins > Labkit > Macro Recordable` reached
#: `flip-left+up` un-parked, leaving only `flip-left+monitor-bottom` for the parked sweep.
NO_SPECIMEN = {("flip-left", "monitor-bottom")}

#: The one popup whose reading tells `>` from `>=` on the vertical test, in both references
#: (shifted one row up from `Plugins > Labkit > Macro Recordable` to `Plugins > Labkit` after
#: #201 added the 48th row to `Plugins`).
STRICTNESS_SPECIMEN = "Plugins > Labkit"

#: The new bottom `Plugins` submenu whose `up` and `monitor-bottom` y formulas coincide.
SILENT_BOUNDARY_SPECIMEN = "Plugins > smFRET"


def _origin_cases(geometry, rows_path):
    """`{index_path: (name, parent, item, size, screen, measured_at)}` for one reference."""
    popups, rows, _unreached = mt.read_reference(REPO / geometry, REPO / rows_path)
    out = {}
    for index_path in popups:
        if "." not in index_path:
            continue
        case = mt.origin_case(popups, rows, index_path)
        if case is not None:
            out[index_path] = (popups[index_path]["path"], *case)
    return out


def _both_references():
    return ((mt.GEOMETRY, mt.ROWS), (mt.DRIVEN_GEOMETRY, mt.DRIVEN_ROWS))


@pytest.mark.parametrize("geometry,rows_path", _both_references())
def test_every_submenu_origin_in_both_references_is_where_submenu_origin_says(geometry,
                                                                             rows_path):
    """The rule against Windows on 210 readings, having been fitted to about six.

    #23 measured `submenu_origin` on a handful of specimens and #24 added its third arm on two
    more. What was in the same files all along is where Windows put **every** submenu in Fiji's
    tree, twice over, and this is that comparison: the parent popup's window rect, the parent
    item's row rect and the child's granted size, all read off the reference, against the
    child's recorded `at_x`/`at_y`.

    It is the same shape as #73's width finding — a rule fitted to a few specimens held to a
    whole tree — and it comes out the same way: **no disagreements, on either instrument.**

    Cheap in a way that is worth naming: no Fiji, no Qt, no install and no launch. Everything
    this asserts was paid for by #73's eight clicks and #110's one AFK round.
    """
    cases = _origin_cases(geometry, rows_path)
    assert len(cases) == SUBMENU_ORIGINS[geometry]
    bad = {name: (fm.submenu_origin(parent, item, size, screen), at)
           for name, parent, item, size, screen, at in cases.values()
           if fm.submenu_origin(parent, item, size, screen) != at}
    assert bad == {}
    # Fitted to about six specimens, held to over a hundred: the count is the claim, so it is
    # asserted rather than left as the length of an empty dict.
    assert sum(SUBMENU_ORIGINS.values()) == 216

    # And the tool's own verdict, over the real files, with nothing skipped. The eight
    # drop-downs are excluded by having no parent *popup* — which is a fact about the bar and
    # not a failure to reach anything, so sweeping them would print eight `NOT COMPARED` rows
    # that read as holes in a complete round.
    printed = io.StringIO()
    assert mt.report_origins({}, out=printed, geometry=str(REPO / geometry),
                             rows_path=str(REPO / rows_path)) is True
    assert f"{SUBMENU_ORIGINS[geometry]} submenu origins" in printed.getvalue()
    assert "NOT COMPARED" not in printed.getvalue()
    assert "0 disagreements" in printed.getvalue()


@pytest.mark.parametrize("geometry,rows_path", _both_references())
def test_all_five_arms_have_specimens_and_two_combinations_have_none(geometry, rows_path):
    """Which branches Fiji actually reaches — the half of #111 a green comparison cannot say.

    *No disagreements* over 107 popups is compatible with a rule whose fallbacks are never
    taken, so the census is the answer and the zeroes in it are findings. Fiji reaches **all
    five arms**: 9 submenus have no room to the right, 7 none below, and 4 neither below nor
    above — the arm #24 added because `File ▸ Import` lands there, which turns out to have four
    tree specimens rather than the two it was measured on.

    **And two combinations have no specimen at all.** `submenu_origin` is two independent `if`s,
    so what its docstring's four-row table describes is really a 2x3 product, and nothing in
    Fiji's tree runs out of room on both axes at once. The vertical fallbacks are evidenced only
    while the horizontal one is not taken, which is a narrower claim than *all four branches
    hold* and is the honest one.
    """
    counts = {arm: 0 for arm in ORIGIN_CENSUS[geometry]}
    combinations = set()
    for _name, parent, item, size, screen, _at in _origin_cases(geometry,
                                                                rows_path).values():
        arms = mt.origin_arms(parent, item, size, screen)
        combinations.add(arms)
        for arm in dict.fromkeys(arms):
            counts[arm] += 1
    assert counts == ORIGIN_CENSUS[geometry]
    assert {(x, y) for x in mt.ORIGIN_X_ARMS for y in mt.ORIGIN_Y_ARMS} - combinations \
        == NO_SPECIMEN
    # Every arm named in the module's own tuples is reached, and no arm outside them is: a
    # sixth formula would have to be argued for rather than appearing in a count.
    assert set(mt.ORIGIN_X_ARMS + mt.ORIGIN_Y_ARMS + ("ambiguous",)) == set(counts)
    assert all(counts[arm] for arm in mt.ORIGIN_X_ARMS + mt.ORIGIN_Y_ARMS)


@pytest.mark.parametrize("geometry,rows_path", _both_references())
def test_sixteen_submenus_cannot_evidence_the_vertical_flip_however_windows_places_them(
        geometry, rows_path):
    """The 17 `ambiguous` readings, and 16 of them are silent **by construction**.

    A one-item popup is `POPUP_ITEM_H + 2 * POPUP_CLIENT_INSET` = 32 px tall and hangs off a
    26 px row, so *item top - inset* and *item bottom + inset - height* are the same pixel: the
    popup is exactly as tall as its own parent item plus the two frames. Fifteen submenus in
    this tree are that shape, `Plugins ▸ Scripting` is a sixteenth that also ends on the
    monitor's bottom edge so all **three** y formulas coincide, and one more —
    `Plugins ▸ Labkit ▸ Macro Recordable` — happens to end there at 110 px tall.

    Why it matters that the census says so instead of taking the first match: sixteen popups
    would otherwise have been counted as evidence for the main rule while being unable to
    contradict the mirror, and the count of specimens for `down` would have read 91 rather
    than 75. A witness that cannot distinguish two answers is silent, not wrong — the same
    thing `which_bar_item`'s `shape` arm is careful about one file over.
    """
    inset, silent = fm.POPUP_CLIENT_INSET, {}
    for name, parent, item, size, screen, _at in _origin_cases(geometry,
                                                               rows_path).values():
        if mt.origin_arms(parent, item, size, screen)[1] != "ambiguous":
            continue
        ys = mt.origin_formulas(parent, item, size, screen)[1]
        silent[name] = tuple(sorted(k for k, v in ys.items()
                                    if v == fm.submenu_origin(parent, item, size,
                                                              screen)[1]))
        assert not mt.origin_discriminates(parent, item, size, screen)[1]
    assert len(silent) == ORIGIN_CENSUS[geometry]["ambiguous"] == 18
    assert sum(1 for v in silent.values() if v == ("down", "up")) == 16
    assert silent[SILENT_BOUNDARY_SPECIMEN] == ("monitor-bottom", "up")
    assert silent[STRICTNESS_SPECIMEN] == ("down", "monitor-bottom")
    # The 32 px height is the mechanism, not a coincidence of this install: it is the item
    # height and the two frames, so the coincidence follows from the size rules themselves.
    assert fm.POPUP_ITEM_H + 2 * inset == 32
    assert all(size[1] == 32 for name, _p, _i, size, _s, _a
               in _origin_cases(geometry, rows_path).values()
               if silent.get(name) == ("down", "up"))


@pytest.mark.parametrize("geometry,rows_path", _both_references())
def test_the_reference_settles_the_vertical_comparison_and_not_the_horizontal_one(
        geometry, rows_path):
    """`>` against `>=`, asked of both axes by running the mutant over all 210 readings.

    A rule tested only on cases that miss by hundreds of pixels has not been tested where it
    could be wrong, so this is the boundary question asked directly: swap one comparison, keep
    everything else, and count what stops agreeing with Windows.

    **The vertical test is strict, and one popup in the whole tree says so.**
    `Plugins ▸ Labkit ▸ Macro Recordable` ends exactly on the monitor's bottom edge, so a `>=`
    sends it to the mirror and 78 px up from where Windows put it. That it is *also* one of the
    two readings whose **arm** is ambiguous is the interesting part: arm-ambiguity and
    condition-evidence are different questions, and a census that only counted discriminating
    arms would have called this boundary unevidenced.

    **The horizontal test is not settled and this is where that is recorded.** No submenu in
    the tree lands on the monitor's right edge — the tightest fit is 45 px and the tightest
    overflow 28 — so a `>=` there agrees with all 210 readings. It stays a residue rather than
    a claim; `menupopup.py --submenu` is what could measure it.
    """
    def variant(parent, item, size, screen, loose_x=False, loose_y=False):
        width, height = size
        inset = fm.POPUP_CLIENT_INSET
        x = item[2] - inset
        if (x + width >= screen[2]) if loose_x else (x + width > screen[2]):
            x = parent[0] + inset - width
        y = item[1] - inset
        if (y + height >= screen[3]) if loose_y else (y + height > screen[3]):
            y = item[3] + inset - height
            if y < screen[1]:
                y = screen[3] - height
        return x, y

    cases = _origin_cases(geometry, rows_path)
    killed = {}
    for axis in ("loose_x", "loose_y"):
        killed[axis] = sorted(
            name for name, parent, item, size, screen, at in cases.values()
            if variant(parent, item, size, screen, **{axis: True}) != at)
    assert killed["loose_y"] == [STRICTNESS_SPECIMEN]
    assert killed["loose_x"] == [], "no specimen on the monitor's right edge, in either file"
    # The mutant is a real one: with both comparisons left strict it agrees everywhere, so the
    # kill above is the `>=` and not the rewrite.
    assert all(variant(parent, item, size, screen) == at
               for _n, parent, item, size, screen, at in cases.values())
    # And the slack the tightest discriminating readings leave, which is what "not settled"
    # means quantitatively rather than as an absence.
    slack = {name: mt.origin_slack(parent, item, size, screen)
             for name, parent, item, size, screen, _at in cases.values()
             if all(mt.origin_discriminates(parent, item, size, screen))}
    assert min(abs(s[0]) for s in slack.values()) >= 24
    assert min(abs(s[1]) for s in slack.values()) == 2


def test_the_gesture_tightens_the_horizontal_bracket_by_the_same_62_px():
    """A second thing the pair of references buys, and it is about the *rule* this time.

    `Plugins` and its fifty submenus sit 62 px further left when the drop-down is opened by
    message, so every one of them is 62 px further from the monitor's right edge — which means
    the driven reference brackets the horizontal `>` more tightly than the clicked one does, by
    exactly that number. `Plugins ▸ Stitching ▸ deprecated` overflows by 90 px under a finger
    and by 28 under a message.

    Neither instrument reaches the edge, so this does not settle the comparison; it says the AFK
    round is strictly better evidence about it, which is not a thing #73's single instrument
    could have said either way.
    """
    tightest = {}
    for geometry, rows_path in _both_references():
        overflowing = [(mt.origin_slack(p, i, s, m)[0], name)
                       for name, p, i, s, m, _at in _origin_cases(geometry,
                                                                  rows_path).values()
                       if mt.origin_slack(p, i, s, m)[0] < 0]
        tightest[geometry] = max(overflowing)
    assert tightest[mt.GEOMETRY] == (-90, "Plugins > Stitching > deprecated")
    assert tightest[mt.DRIVEN_GEOMETRY] == (-28, "Plugins > Stitching > deprecated")
    assert (tightest[mt.DRIVEN_GEOMETRY][0] - tightest[mt.GEOMETRY][0]
            == PLUGINS_RULE_OFFSET == 62)


def test_the_horizontal_flip_survives_open_recent_changing_its_mind():
    """#111's own worry, measured: the flip-left arm does not rest on one expiring popup.

    `File ▸ Open Recent`'s width is a reading of somebody's recent-file list, and it changed
    arm between the two rounds — 1229 px wide it did not fit right of `File` and Windows flipped
    it to x=334; 780 px wide it fits and lands at 1773. So the ticket asked whether the arm's
    only specimen was the one piece of evidence in the tree that expires without anybody
    touching the repo.

    It is not. **Nine specimens in each reference, eight of them the same eight**, none of them
    a preferences reading: seven `Plugins` submenus deep on the right of the screen, plus
    `Help ▸ Examples`' two. The clicked file's ninth is `Open Recent` and the driven file's is
    `Plugins ▸ Multiview Reconstruction ▸ Batch Processing`, which the clicked round never
    reached — so the two files lose and gain a specimen for entirely unrelated reasons and both
    still carry nine.
    """
    flipped = {}
    for geometry, rows_path in _both_references():
        flipped[geometry] = {name for name, p, i, s, m, _at
                             in _origin_cases(geometry, rows_path).values()
                             if mt.origin_arms(p, i, s, m)[0] == "flip-left"}
    clicked, driven = flipped[mt.GEOMETRY], flipped[mt.DRIVEN_GEOMETRY]
    assert len(clicked) == len(driven) == 9
    assert clicked == driven and len(clicked & driven) == 9
    assert UNREACHED_ROOT in clicked & driven
    assert not any(p in mt.EXPIRES_WITH_THE_PREFERENCES for p in clicked & driven)


def test_the_fifty_submenus_that_slid_with_plugins_are_derived_and_not_fitted():
    """The cascade hazard, turned into the strongest thing this comparison says.

    A submenu's origin is relative to its parent, so #110's finding that `Plugins` slides 62 px
    and all fifty submenus under it follow is the mechanism working — and it is also the failure
    mode #111 was warned about: a comparison that got one parent wrong would report fifty
    disagreements and bury whichever one was real.

    Neither reference reports any. Every one of the fifty is placed by the rule from **its own
    parent's** slid rect, in both files, so the 62 px cascade is *derived* rather than fitted:
    the same rule, fed the same tree in two positions, reproduces 50 different origins in each.
    """
    under_plugins = {}
    for geometry, rows_path in _both_references():
        cases = _origin_cases(geometry, rows_path)
        under_plugins[geometry] = {k: v for k, v in cases.items() if k.startswith("5.")}
        assert all(fm.submenu_origin(p, i, s, m) == at
                   for _n, p, i, s, m, at in under_plugins[geometry].values())
    shared = set(under_plugins[mt.GEOMETRY]) & set(under_plugins[mt.DRIVEN_GEOMETRY])
    assert len(shared) == 55
    moved = {under_plugins[mt.DRIVEN_GEOMETRY][k][-1][0]
             - under_plugins[mt.GEOMETRY][k][-1][0] for k in shared}
    assert moved == {-PLUGINS_RULE_OFFSET}, "one dx for all fifty, and the rule found each"


@pytest.mark.parametrize("geometry,rows_path", _both_references())
def test_pyfiji_would_consult_the_rule_on_every_one_of_these_submenus(geometry, rows_path):
    """The second of the three things a disagreement could have meant, ruled out in advance.

    `pyfiji.ui.menu._windows_origin` returns `None` — leaving Qt's own answer standing — for a
    computed position off the monitor's top or left, because nothing has measured a popup wider
    than the monitor. So a rule that is right and a popup that is placed wrongly are compatible,
    and the difference is whether PyFiji reaches the rule at all.

    It does, on all of them: no origin in either reference is off the monitor's top-left, so
    `_clamped` declines none of the 210 and none of these popups is Qt's answer by default. The
    third possibility — Qt agreeing with Windows by accident, which the docstring records for
    the arm #24 added — is not visible from here either way, and nothing in this file claims it.
    """
    for name, parent, item, size, screen, _at in _origin_cases(geometry,
                                                               rows_path).values():
        x, y = fm.submenu_origin(parent, item, size, screen)
        assert (x >= screen[0] and y >= screen[1]), name


def test_origin_case_pairs_parent_to_child_by_index_path_and_never_by_label():
    """The pairing, on a reference built to break a label-keyed one.

    Two submenus of the same parent with the **same label** at different indices is not a
    hypothetical: `Plugins` has ij1's 23-row `Utilities` at index 2 and Fiji's 8-row one at
    index 36, and #110 measured 50 moved popups instead of 51 by keying on the label. So the
    parent is the index path's own prefix and the parent item is that popup's row at the last
    component — the walk's own keying, owing nothing to a label and nothing to geometry.

    Also the arithmetic, which is the one place this function could be quietly wrong: the item
    rect is the parent's `at` plus its `inset` plus the client-relative row, and the parent
    rect is `at` plus `win_*` and **not** `client_*`, because the horizontal mirror takes the
    parent's *window* left edge.
    """
    popups = {"5": dict(at_x="100", at_y="200", inset_x="3", inset_y="3",
                        win_w="216", win_h="500", client_w="210", client_h="494",
                        mon_l="0", mon_t="0", mon_r="2560", mon_b="1440", path="Plugins"),
              "5.2": dict(at_x="313", at_y="223", win_w="90", win_h="84",
                          path="Plugins > Utilities"),
              "5.36": dict(at_x="313", at_y="483", win_w="70", win_h="58",
                           path="Plugins > Utilities")}
    rows = {"5": [dict(idx=str(i), kind="item", x="0", y=str(26 * i), w="210", h="26")
                  for i in range(40)]}
    first = mt.origin_case(popups, rows, "5.2")
    second = mt.origin_case(popups, rows, "5.36")
    assert first[1] == (103, 255, 313, 281), "row 2 of the parent's client, on screen"
    assert second[1] == (103, 1139, 313, 1165), "row 36, and not row 2 again"
    assert first[0] == second[0] == (100, 200, 316, 700), "the parent's WINDOW rect"
    assert (first[2], first[4]) == ((90, 84), (313, 223))
    # A submenu whose parent was never reached has no origin to compare -- the clicked
    # reference's four, and the reason this returns None instead of inventing a parent.
    assert mt.origin_case(popups, rows, "5.23.0") is None
    # ...and so does one whose parent was reached but whose row is not in the file.
    assert mt.origin_case(popups, {"5": rows["5"][:3]}, "5.36") is None


def test_origin_arms_reads_the_answer_rather_than_re_testing_the_condition():
    """Why the census is not a mirror of the code it is measuring.

    Each arm is one formula, so the arm taken is whichever formula produced the coordinate
    returned. Re-testing `x + width > screen[2]` here would have made the census restate the
    branch conditions, and the `>=` mutant would then move the census and the rule together
    and be invisible — the circularity `menu-geometry.md` §2c is about, in the small.

    So: a case placed by the main rule with a mutated `submenu_origin` reports the arm the
    *mutant* took, not the arm the condition says it should have.
    """
    parent, item, screen = (100, 200, 316, 700), (103, 255, 313, 281), (0, 0, 2560, 1440)
    assert mt.origin_arms(parent, item, (90, 84), screen) == ("right", "down")
    # No room to the right: 2500 + 90 > 2560, so the window's right edge takes the parent's
    # client left. No room below either would be the pair with no specimen in Fiji's tree.
    assert mt.origin_arms((2400, 200, 2540, 700), (2403, 255, 2500, 281),
                          (90, 84), screen) == ("flip-left", "down")
    assert mt.origin_arms(parent, (103, 1200, 313, 1226), (90, 300), screen) \
        == ("right", "up")
    # Taller than the room above it as well, so the mirror lands off the monitor's top and the
    # clamp takes over -- the arm #24 added, with `File ▸ Import`'s shape.
    assert mt.origin_arms(parent, (103, 1400, 313, 1426), (90, 1430), screen) \
        == ("right", "monitor-bottom")
    # Two formulas, one pixel: a 32 px popup off a 26 px row, which is 16 of the tree's.
    assert mt.origin_arms(parent, item, (90, 32), screen) == ("right", "ambiguous")
    assert mt.origin_discriminates(parent, item, (90, 32), screen) == (True, False)
    assert mt.origin_discriminates(parent, item, (90, 84), screen) == (True, True)


def test_report_origins_names_the_popup_and_fails_when_the_rule_disagrees(tmp_path):
    """The reporting decision: a disagreement is a named row and a false verdict.

    Driven as a function because the assertion above can only ever pass — there are no
    disagreements — so the branch that *reports* one has no specimen in the repository and
    would be a mutant otherwise. Two popups written by hand, one of them 4 px from where the
    rule puts it.
    """
    geometry, rows_path = tmp_path / "g.tsv", tmp_path / "r.tsv"
    header = "\t".join(mt.GEOMETRY_COLUMNS)

    def row(index_path, path, at, size, join="ok"):
        values = dict(index_path=index_path, path=path, join=join, depth="1", rows="1",
                      items="1", separators="0", win_w=str(size[0]), win_h=str(size[1]),
                      client_w=str(size[0] - 6), client_h=str(size[1] - 6), inset_x="3",
                      inset_y="3", at_x=str(at[0]), at_y=str(at[1]), mon_l="0", mon_t="0",
                      mon_r="2560", mon_b="1440", scrolled="no")
        return "\t".join(values[c] for c in mt.GEOMETRY_COLUMNS)

    # Row 0 of `File`'s client is (103, 203)-(313, 229) on screen, so the rule puts `New` at
    # (310, 200) and `Import`, one row down, at (310, 226). `Import`'s is written 4 px out.
    # `9.0`'s parent is not in the file at all, which is the hole `read_reference`'s docstring
    # describes: a reference written before the `parent not reached` row existed has three.
    # It is a named row rather than a silent omission, and rather than a comparison against a
    # parent rect somebody invented.
    with open(geometry, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write("\n".join([
            header, row("0", "File", (100, 200), (216, 500)),
            row("0.0", "File > New", (310, 200), (90, 84)),
            row("0.1", "File > Import", (310, 230), (90, 84)),
            row("9.0", "Nowhere > Orphan", (10, 10), (90, 84))]) + "\n")
    with open(rows_path, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write("\n".join(
            ["\t".join(mt.ROW_COLUMNS)]
            + ["\t".join(("0", str(i), "item", "0", str(26 * i), "210", "26"))
               for i in range(2)]) + "\n")

    out = io.StringIO()
    assert mt.report_origins({}, out=out, geometry=str(geometry),
                             rows_path=str(rows_path)) is False
    printed = out.getvalue()
    assert "File > Import" in printed and "1 disagreements" in printed
    assert "File > New" not in printed.split("disagreements")[1]
    assert "NOT COMPARED, parent never reached: Nowhere > Orphan" in printed
    # The popup that agrees is still counted and still censused, so a green row is not
    # silence: two origins compared, one arm named per axis, and the orphan is not one of them.
    assert "2 submenu origins" in printed
    # The arms nothing reached are marked on their own line, not only in the combinations
    # summary -- asserted per line, because "NO SPECIMEN appears somewhere" passed with the
    # per-arm marker deleted.
    marked = {line.split()[1] for line in printed.splitlines() if "NO SPECIMEN" in line
              and line.startswith(("  x ", "  y "))}
    assert marked == {"flip-left", "up", "monitor-bottom"}
    # A missing reference is a message and no verdict, like every other report here.
    assert mt.report_origins({}, out=io.StringIO(), geometry=str(tmp_path / "nope.tsv"),
                             rows_path=str(rows_path)) is None


def test_check_runs_the_origin_sweep_over_both_references_before_the_qt_comparison(
        monkeypatch):
    """The wiring, which is a decision rather than plumbing.

    The sweep needs no Qt, no install and no launch, so it belongs in the *unconditional* part
    of `--check` rather than behind `--ijpath`: a machine with neither Fiji nor a display can
    still hold the placement rule to 210 measured origins. And it runs over **both** references,
    because #110 established that the gesture moves 51 popups — a rule that agreed with only one
    of the two files would be a finding, and a sweep that read only one could not see it.

    Driven with everything expensive stubbed, so this asserts the argument handling and nothing
    else. A failing sweep also has to fail the command, which is the other half of being a gate.
    """
    calls = []
    monkeypatch.setattr(mt, "tree_for", lambda ijpath=None, out=None: ({}, {}))
    monkeypatch.setattr(mt, "predict", lambda tree, height=None: {})
    monkeypatch.setattr(mt, "pyfiji_popups", lambda: (None, {}, {}))
    monkeypatch.setattr(mt, "report_check", lambda *a, **k: True)
    monkeypatch.setattr(mt, "report_origins",
                        lambda paths, **k: calls.append(k["geometry"]) or True)
    monkeypatch.setattr(mt, "report_parks",
                        lambda paths, **k: calls.append(mt.PARKED_GEOMETRY) or True)
    assert mt.main(["--check"]) == 0
    assert calls == [mt.GEOMETRY, mt.DRIVEN_GEOMETRY, mt.PARKED_GEOMETRY]

    calls.clear()
    assert mt.main(["--origins"]) == 0, "and on its own, without the Qt half"
    assert calls == [mt.GEOMETRY, mt.DRIVEN_GEOMETRY, mt.PARKED_GEOMETRY]

    monkeypatch.setattr(mt, "report_origins", lambda paths, **k: False)
    assert mt.main(["--origins"]) == 1, "a disagreeing sweep fails the command"
    assert mt.main(["--check"]) == 1
    # And the parked half is its own gate: with the two un-parked sweeps green, a parked round
    # that disagrees still fails the command. It has to be, because the branches only it
    # evidences are exactly the ones no other sweep can report on.
    monkeypatch.setattr(mt, "report_origins", lambda paths, **k: True)
    monkeypatch.setattr(mt, "report_parks", lambda paths, **k: False)
    assert mt.main(["--origins"]) == 1
    assert mt.main(["--check"]) == 1


# ======================================================================================
# THE VERDICT IS INSTALL-GATED, AND A STALE REFERENCE IS NOT A DEFECT ([#229])
#
# `--check` was red on every run for as long as anything had run it, on a `BARE_CHECK`
# declaring that the red tracked map #140's backlog. #229 ran both arms and the premise was
# false: with `--ijpath` the same command reports 0 width and 0 row-rect disagreements over
# all 115 popups, because PyFiji builds its menu tree out of the install and a bare run
# compares Fiji's tree against a 49-popup one PyFiji shows nobody.
#
# So the comparison declines without an install and gates with one. Everything it printed
# still prints; what it stops doing is answering a question it could not ask. The tests
# below are the four readings that decision rests on, and each plants its own fault: the
# stubbed-derivation test above cannot see any of them, which is #196's finding and the
# reason this section exists rather than a wider assertion in that one.
# ======================================================================================

class _Rect:
    """`QRect`'s three methods `report_check` uses, and `isEmpty` is one of them."""

    def __init__(self, w, h):
        self._w, self._h = w, h

    def isEmpty(self):
        return self._w <= 0 or self._h <= 0

    def width(self):
        return self._w

    def height(self):
        return self._h


class _Menu:
    """Enough of `QMenu` for `report_check`: `actions()`, `actionGeometry()`, `width()`.

    A fake rather than a real `QMenu` on purpose. A real one lays itself out, so a planted
    row-count fault would drag the width with it and no test could tell the row clause from
    the width clause — which is `docs/agents/testing-instruments.md`'s whole failure mode,
    arriving through the fixture instead of through the assertion.
    """

    def __init__(self, rects, width):
        self._rects = [_Rect(w, h) for w, h in rects]
        self._width = width

    def actions(self):
        return list(range(len(self._rects)))

    def actionGeometry(self, action):
        return self._rects[action]

    def width(self):
        return self._width


def _fake_reference(tmp_path, popups, rows):
    """A geometry/rows pair on disk. `popups` is `{index_path: (label path, client_w)}`."""
    geometry = tmp_path / "geometry.tsv"
    rows_path = tmp_path / "rows.tsv"
    with open(geometry, "w", encoding="utf-8", newline="") as fh:
        fh.write("\t".join(mt.GEOMETRY_COLUMNS) + "\n")
        for index_path, (label, client_w) in popups.items():
            cells = {c: "-" for c in mt.GEOMETRY_COLUMNS}
            cells.update(index_path=index_path, path=label, join="ok",
                         client_w=str(client_w), win_h="0", rows=str(len(rows[index_path])))
            fh.write("\t".join(cells[c] for c in mt.GEOMETRY_COLUMNS) + "\n")
    with open(rows_path, "w", encoding="utf-8", newline="") as fh:
        fh.write("\t".join(mt.ROW_COLUMNS) + "\n")
        for index_path, rects in rows.items():
            for idx, (w, h) in enumerate(rects):
                cells = {c: "-" for c in mt.ROW_COLUMNS}
                cells.update(index_path=index_path, idx=str(idx), w=str(w), h=str(h))
                fh.write("\t".join(cells[c] for c in mt.ROW_COLUMNS) + "\n")
    return str(geometry), str(rows_path)


WIDE = 200                                  # one client width for every fixture popup
BOXED = WIDE + 2 * fm.POPUP_CLIENT_INSET    # and the window width that goes with it


def _one_popup(tmp_path, ref_rects, our_rects, extra=(), our_width=None):
    """One popup called `File`, in both trees. `extra` names PyFiji-only submenus of it.

    Returns `(kwargs for report_check, out)` — the caller runs it and reads the buffer.
    """
    geometry, rows_path = _fake_reference(tmp_path, {"0": ("File", WIDE)},
                                          {"0": ref_rects})
    mine_paths = {"0": "File"}
    for index, label in extra:
        mine_paths[f"0.{index}"] = label
    menu = _Menu(our_rects, BOXED if our_width is None else our_width)
    out = io.StringIO()
    return dict(paths={"0": "File"}, out=out, geometry=geometry, rows_path=rows_path,
                predicted={}, pyfiji=(None, {"0": menu}, mine_paths)), out


ROW = (WIDE, 26)


def _dir(tmp_path, name):
    """A fresh directory, because two fixtures in one test must not share a file name."""
    (tmp_path / name).mkdir()
    return tmp_path / name


def test_the_comparison_declines_without_an_install_and_the_census_is_printed_anyway(
        tmp_path):
    """#229's answer, and the half of it that is easy to get wrong.

    Declining is not silencing. Every line the standing red printed still prints — the count,
    the disagreements, the popups PyFiji has none of — because the reader who most needs that
    census is the one looking at a run that could not form a verdict. What is withdrawn is
    the *claim*, and the run says which one and what would restore it, which is #228's channel
    rather than the exit code's one bit.
    """
    kwargs, out = _one_popup(tmp_path, [ROW], [(WIDE - 4, 26)])
    assert mt.report_check(**kwargs) is None, "not a pass and not a failure"
    printed = out.getvalue()
    assert "DECLINED gated:" in printed, "the tag `check_sweep` reads off the run (#228)"
    assert "--ijpath" in printed, "and the restorer, which is what makes it actionable"
    assert "1 width disagreements" in printed, "the census survives the decline"


def test_the_same_comparison_is_a_verdict_with_an_install_and_it_can_go_either_way(tmp_path):
    """The other half: `installed=True` and it gates. Both directions, because a gate that
    only ever returns one value is the standing red under a different name."""
    bad, out = _one_popup(_dir(tmp_path, "bad"), [ROW], [(WIDE - 4, 26)])
    assert mt.report_check(installed=True, **bad) is False
    assert "DECLINED gated:" not in out.getvalue(), "nothing was declined"

    good, _out = _one_popup(_dir(tmp_path, "good"), [ROW], [ROW])
    assert mt.report_check(installed=True, **good) is True


def test_a_submenu_the_reference_has_no_row_for_is_a_stale_reference_and_not_a_defect(
        tmp_path):
    """`expired`'s lesson at the row count, and the live case is `Plugins`.

    The reference is #201's and predates the jar that added `Plugins ▸ smFRET`, so PyFiji has
    48 rows where it measured 47 — and the comparison reports that as *"47 rows against 48"*,
    which reads as PyFiji having invented a row. Nothing about PyFiji moved; the install did.
    `read_reference` already knows, because it lists the child popup as absent from the
    reference; this is that knowledge reaching the parent's row count.
    """
    kwargs, out = _one_popup(tmp_path, [ROW, ROW], [ROW, ROW, ROW],
                             extra=[(2, "File > smFRET")])
    assert mt.report_check(installed=True, **kwargs) is True
    printed = out.getvalue()
    assert "STALE REFERENCE, so 1 row(s) not compared" in printed
    assert "File > smFRET" in printed, "named, so the excuse can be checked by hand"
    assert "The other 2 rows are compared" in printed, "and it excuses only the one row"
    assert "0 row disagreements" in printed


def test_a_row_pyfiji_is_short_is_never_excused_and_neither_is_an_extra_one_it_owns(tmp_path):
    """The direction that matters, planted twice.

    An absent submenu can only make PyFiji's popup *longer*, so a popup that is **short** of
    the reference is a finding whatever else is going on — and so is one that is long by a row
    the reference does carry, which is a real extra row rather than an unmeasured one.
    """
    short, out = _one_popup(_dir(tmp_path, "short"), [ROW, ROW], [ROW],
                            extra=[(1, "File > smFRET")])
    assert mt.report_check(installed=True, **short) is False
    assert "2 rows against 1" in out.getvalue()

    # PyFiji's third row is a plain row, not a submenu the reference is missing.
    owned, out = _one_popup(_dir(tmp_path, "owned"), [ROW, ROW], [ROW, ROW, ROW])
    assert mt.report_check(installed=True, **owned) is False
    assert "2 rows against 3" in out.getvalue()
    assert "STALE REFERENCE" not in out.getvalue()

    # And the excuse is **exact**: one unmeasured submenu excuses one row and not two. A
    # `<=` here would forgive an excess larger than the thing accounting for it, and then
    # compare the reference's rows against a truncated list without saying so.
    over, out = _one_popup(_dir(tmp_path, "over"), [ROW, ROW], [ROW, ROW, ROW, ROW],
                           extra=[(3, "File > smFRET")])
    assert mt.report_check(installed=True, **over) is False
    assert "2 rows against 4" in out.getvalue()
    assert "STALE REFERENCE" not in out.getvalue()


def test_the_rows_a_stale_reference_does_carry_are_still_asserted_rect_for_rect(tmp_path):
    """The excuse drops one row and not the popup. Planted on a row the reference **has**, so
    a version that skipped the whole comparison would pass this and a correct one cannot."""
    kwargs, out = _one_popup(tmp_path, [ROW, ROW], [ROW, (WIDE, 25), ROW],
                             extra=[(2, "File > smFRET")])
    assert mt.report_check(installed=True, **kwargs) is False
    printed = out.getvalue()
    assert "STALE REFERENCE" in printed, "the excuse still applied"
    assert f"row 1 {WIDE}x26 against {WIDE}x25" in printed, "and the kept rows still failed"


def test_a_popup_the_excuse_does_not_fit_is_compared_whole_and_not_compared_short(tmp_path):
    """The quietest way this could have gone wrong, and it needs both halves in one popup.

    The reference has three rows and PyFiji has three, and *one of PyFiji's is a submenu the
    reference carries no row for* — so the counts agree while the row lists do not line up.
    The excuse does not fit, and the rows that get compared must be all three rather than the
    two left after dropping. Dropping without excusing compares a three-row reference against
    a two-row list, `zip` truncates, and the third row is asserted by nobody.
    """
    kwargs, out = _one_popup(tmp_path, [ROW, ROW, ROW], [ROW, ROW, (WIDE, 25)],
                             extra=[(2, "File > smFRET")])
    assert mt.report_check(installed=True, **kwargs) is False
    printed = out.getvalue()
    assert "STALE REFERENCE" not in printed, "the counts agree, so nothing is excused"
    assert f"row 2 {WIDE}x26 against {WIDE}x25" in printed


def test_a_stale_reference_excuses_a_wider_popup_and_never_a_narrower_one(tmp_path):
    """The width has its own direction and it is the opposite of the row count's.

    An unmeasured row can be the widest label in the popup, so PyFiji coming out wider is
    accounted for. It cannot make PyFiji *narrower* than what the reference measured, so that
    is asserted — and this is where the excuse would turn into an allowance if it were granted
    by popup name rather than by direction.
    """
    wider, out = _one_popup(_dir(tmp_path, "wider"), [ROW, ROW],
                            [ROW, ROW, (WIDE + 40, 26)], extra=[(2, "File > smFRET")],
                            our_width=BOXED + 40)
    assert mt.report_check(installed=True, **wider) is True
    assert "0 width disagreements" in out.getvalue()

    narrower, out = _one_popup(_dir(tmp_path, "narrower"), [ROW, ROW],
                               [(WIDE - 40, 26)] * 3, extra=[(2, "File > smFRET")],
                               our_width=BOXED - 40)
    assert mt.report_check(installed=True, **narrower) is False
    assert "2 width disagreements" in out.getvalue()


def test_child_popups_is_direct_children_and_reference_carries_splits_the_two_unreached():
    """The two derivations under the excuse, apart from it.

    `child_popups` has to stop at one level or a grandchild would be counted as a row of its
    grandparent — `Plugins ▸ Multiview Reconstruction ▸ Batch Processing`'s three unmeasured
    children are the live case and they are rows of `Batch Processing`.

    `reference_carries` has to split `unreached` rather than take all of it, and the seam is
    `ABSENT_FROM_THE_REFERENCE`: a popup the reference says it *could not read* still has a row
    in the file, so its parent's count includes it, while one `read_reference` synthesised from
    the tree has no row at all. Conflating them would excuse a real row-count disagreement in
    every popup with an unread child.
    """
    paths = {"5": "Plugins", "5.1": "a", "5.23": "b", "5.23.4": "c", "50": "elsewhere"}
    assert mt.child_popups("5", paths) == ["5.1", "5.23"]
    assert mt.child_popups("5.23", paths) == ["5.23.4"]

    unreached = {
        "5.1": {"path": "Plugins > closed", "join": "NOT REACHED: popup closed before it "
                                                    "could be read"},
        "5.23": {"path": "?", "join": mt.ABSENT_FROM_THE_REFERENCE},
    }
    carried = mt.reference_carries({"5": "Plugins"}, unreached, {"5.23": "Plugins > smFRET"})
    assert carried == {"Plugins", "Plugins > closed"}
    assert "Plugins > smFRET" not in carried, "the file has no row for it, so nor has its parent"


def test_a_declined_comparison_leaves_the_commands_exit_code_alone(monkeypatch):
    """The wiring, and `bool()` is the bug it exists to prevent: `bool(None)` is `False`, so a
    declined comparison would have gone on failing the command under a new name."""
    monkeypatch.setattr(mt, "tree_for", lambda ijpath=None, out=None: ({}, {}))
    monkeypatch.setattr(mt, "predict", lambda tree, height=None: {})
    monkeypatch.setattr(mt, "pyfiji_popups", lambda: (None, {}, {}))
    monkeypatch.setattr(mt, "report_origins", lambda paths, **k: True)
    monkeypatch.setattr(mt, "report_parks", lambda paths, **k: True)

    seen = []
    monkeypatch.setattr(mt, "report_check",
                        lambda *a, **k: seen.append(k["installed"]) or None)
    assert mt.main(["--check"]) == 0, "a declined comparison is not a failure"
    assert seen == [False, False], "and it is bare-run only, both references"

    monkeypatch.setattr(mt, "report_check", lambda *a, **k: False)
    assert mt.main(["--check"]) == 1, "a verdict of False still fails the command"

    # And the gate opens on the flag rather than on nothing: `installed` is `main`'s only
    # reading of whether there is an install, so a wiring that passed a constant would decline
    # on a machine that has one and never compare anything anywhere.
    from pyfiji.ij1 import prefs
    monkeypatch.setattr(prefs, "set_home_dir", lambda path: None)
    monkeypatch.setattr(prefs, "load", lambda *a, **k: None)
    seen.clear()
    monkeypatch.setattr(mt, "report_check",
                        lambda *a, **k: seen.append(k["installed"]) or True)
    assert mt.main(["--check", "--ijpath", "C:/nowhere"]) == 0
    assert seen == [True, True], "with --ijpath the comparison is a verdict, both references"


def test_the_tool_declares_the_gate_it_declines_and_no_bare_check_at_all():
    """Both halves of #229's declaration, read off the module.

    `check_sweep` gates the first: a run printing `DECLINED gated` whose tool does not declare
    the tag is `undeclined:`, and a declared tag its source can never print is `unprintable:`.
    The second half is the absence — `menutree` declared the tree's only `reading:`, so a
    `BARE_CHECK` reappearing here means the standing red is back.
    """
    assert not hasattr(mt, "BARE_CHECK"), "#229 removed it; a bare --check is green"
    tags = {entry.split(":", 1)[0] for entry in mt.DECLINES}
    assert tags == {"reconcile", "gated"}
    source = pathlib.Path(mt.__file__).read_text(encoding="utf-8")
    for tag in tags:
        assert f"DECLINED {tag}" in source, f"nothing can announce {tag!r}"


# ======================================================================================
# THE THREE CORNERS FIJI'S OWN TREE AT ONE PARK CANNOT REACH ([#112])
#
# #111's census ended in three residues, and every one of them was a fact about where the
# frame **sat** rather than about the rule: two of the six branch combinations had no
# specimen, and neither the horizontal `>` nor the clamp's own `if y < screen[1]` had a
# reading on its boundary. `--parks` drives the whole round at six solved positions in one
# launch, and all three close. The rule needed no change.
#
# [#112]: https://github.com/aseeber/PyFiji/issues/112
# ======================================================================================

#: Submenus per park, and how many parks. Same tree at six positions, so the count is the
#: driven round's every time -- a park that came back short would be a lost popup rather than
#: a smaller tree, which is why this is asserted per park and not as a total.
PARKED_SUBMENUS, PARKED_PARKS = 108, 6

#: The union census in **distinct submenus** rather than in readings, over the six parks and
#: the two un-parked references. A subject measured at four parks counts once: over eight
#: rounds a cell holding seven readings could be one popup seven times, which is the number
#: that looks like coverage and is not. Both of #111's empty cells are filled.
UNION_SUBJECTS = {("right", "down"): 85, ("right", "up"): 12,
                  ("right", "monitor-bottom"): 4, ("flip-left", "down"): 32,
                  ("flip-left", "up"): 6, ("flip-left", "monitor-bottom"): 2}

#: The six submenus that reach `flip-left+up` -- no room to the right *and* no room below, the
#: interaction `dropdown_origin`'s third branch made worth measuring rather than assuming.
FLIP_LEFT_UP = ("Analyze > QuickPALM", "Help > Examples > JavaScript",
                "Help > Examples > Macro", "Image > Stacks > Tools ",
                "Plugins > Labkit > Macro Recordable", "Plugins > Process")

#: The two that reach `flip-left+monitor-bottom`, and there is no third -- see
#: `test_no_submenu_shorter_than_the_clamp_threshold_can_reach_the_clamp_at_any_park`.
FLIP_LEFT_CLAMP = ("Help > Examples > JavaScript", "Plugins > Process")

#: What kills each loosened comparison, over all 852 measured origins. The x boundary and the
#: clamp guard had no specimen anywhere before the parks; the y one is #111's single popup,
#: now read in six rounds rather than two.
BOUNDARY_SPECIMENS = {
    "loose_x": ("Analyze > Local Thickness", "Help > About Plugins", "Help > Examples",
                "Help > Examples > JavaScript", "Help > Examples > Macro",
                "Plugins > Examples", "Plugins > HDF5", "Plugins > Macros"),
    "loose_y": (STRICTNESS_SPECIMEN,),
    "loose_clamp": ("Edit > Selection", "File > Save As", "Help > Examples > JavaScript",
                    "Plugins > Process"),
}


def _parked_cases():
    """`{park: {index_path: (name, parent, item, size, screen, at)}}` for the parked sweep."""
    out = {}
    by_park = mt.read_parked_reference(REPO / mt.PARKED_GEOMETRY, REPO / mt.PARKED_ROWS)
    for park, (popups, rows, _unreached) in by_park.items():
        cases = {}
        for index_path in popups:
            if "." not in index_path:
                continue
            case = mt.origin_case(popups, rows, index_path)
            if case is not None:
                cases[index_path] = (popups[index_path]["path"], *case)
        out[park] = cases
    return out


def _every_reading():
    """Every measured origin there is: six parks plus both un-parked references."""
    for park, cases in _parked_cases().items():
        for case in cases.values():
            yield (park, *case)
    for geometry, rows_path in _both_references():
        for case in _origin_cases(geometry, rows_path).values():
            yield (geometry, *case)


def test_every_submenu_origin_at_every_park_is_where_submenu_origin_says():
    """852 measured origins, over eight rounds, and the rule needed no change for any of them.

    #111 held `submenu_origin` to the 210 the two committed references already carried. This
    adds 642 more, taken with the frame at six positions solved for the branches Fiji's tree at
    one park cannot reach — so the claim is no longer *the rule holds where Fiji happens to
    sit*, it is the rule holding in all six of its branch combinations.

    The count is asserted per park rather than as a total, because the interesting failure is a
    park that came back short: 107 every time means the same tree was walked six times, and a
    round of 103 would be four lost popups wearing a smaller number.
    """
    parked = _parked_cases()
    assert len(parked) == PARKED_PARKS
    assert {park: len(cases) for park, cases in parked.items()} \
        == {f"{px},{py}": PARKED_SUBMENUS for (px, py), _why in mt.PARKS}
    bad = {}
    for where, name, parent, item, size, screen, at in _every_reading():
        if fm.submenu_origin(parent, item, size, screen) != at:
            bad[(where, name)] = (fm.submenu_origin(parent, item, size, screen), at)
    assert bad == {}
    assert sum(1 for _ in _every_reading()) == 864 \
        == PARKED_PARKS * PARKED_SUBMENUS + sum(SUBMENU_ORIGINS.values())


def test_the_parks_fill_both_interaction_cells_so_no_combination_is_unevidenced():
    """The residue #111 named first, closed — and the answer is that the axes are independent.

    `submenu_origin` is two independent `if`s, so its docstring's four-row table is really a
    2x3 product and Fiji's tree at one park reaches four cells. Both empty ones are filled here,
    and that was worth a launch rather than an assumption: `dropdown_origin`'s third branch
    turned out to move **both** coordinates ([#108]) — a rule that looked like two independent
    axes right up to the case that needed both. This one is not like that. With no room on
    either axis each axis takes its own fallback and nothing else happens.

    Counted in **distinct submenus**, because over eight rounds a readings count cannot tell six
    specimens from one specimen measured six times.

    [#108]: https://github.com/aseeber/PyFiji/issues/108
    """
    subjects = {}
    for _where, name, parent, item, size, screen, _at in _every_reading():
        subjects.setdefault(mt.origin_arms(parent, item, size, screen), set()).add(name)
    filled = {arms: names for arms, names in subjects.items() if "ambiguous" not in arms}
    assert {arms: len(names) for arms, names in filled.items()} == UNION_SUBJECTS
    assert set(filled) == {(x, y) for x in mt.ORIGIN_X_ARMS for y in mt.ORIGIN_Y_ARMS}
    assert not NO_SPECIMEN - set(filled), "both cells #111 could not reach now have specimens"
    assert tuple(sorted(filled[("flip-left", "up")])) == FLIP_LEFT_UP
    assert tuple(sorted(filled[("flip-left", "monitor-bottom")])) == FLIP_LEFT_CLAMP
    # And #111's claim about the un-parked references is unchanged rather than superseded: the
    # cells are empty *there*, which is the reading those two files support and all they do.
    for geometry, rows_path in _both_references():
        one = {mt.origin_arms(p, i, s, m)
               for _n, p, i, s, m, _at in _origin_cases(geometry, rows_path).values()}
        assert not NO_SPECIMEN & one


def test_all_three_comparisons_are_settled_by_specimens_that_land_on_the_boundary():
    """`>` against `>=`, and `<` against `<=`, asked of all three by running the mutants.

    #111 could settle only the vertical one: nothing in Fiji's tree at its park landed on the
    monitor's right edge, and no mirror landed on its top, so a `>=` and a `<=` agreed with all
    210 readings and both stayed residues. Parking the frame is what makes the specimen exist,
    and each of the three is now killed by readings of the real application:

    * **the horizontal `>`** by eight submenus whose right edge lands exactly on 2560 — Windows
      keeps them where the main rule put them, where a `>=` flips them left;
    * **the vertical `>`** by `Plugins ▸ Labkit ▸ Macro Recordable`, in six of the eight rounds;
    * **the clamp's own `<`** by four whose mirror lands exactly on the monitor's top — Windows
      keeps the mirror at y=0, where a `<=` would clamp them to the monitor's bottom instead.

    `Help ▸ Examples ▸ JavaScript` parked at 1609,539 settles two of the three at once, at
    (2382, 0): its right edge lands on 2560 and its mirror lands on 0. Which is also why the
    subject lists overlap rather than partition.
    """
    def variant(parent, item, size, screen, loose_x=False, loose_y=False,
                loose_clamp=False):
        width, height = size
        inset = fm.POPUP_CLIENT_INSET
        x = item[2] - inset
        if (x + width >= screen[2]) if loose_x else (x + width > screen[2]):
            x = parent[0] + inset - width
        y = item[1] - inset
        if (y + height >= screen[3]) if loose_y else (y + height > screen[3]):
            y = item[3] + inset - height
            if (y <= screen[1]) if loose_clamp else (y < screen[1]):
                y = screen[3] - height
        return x, y

    readings = list(_every_reading())
    # With every comparison left strict the variant agrees everywhere, so each kill below is
    # the loosened comparison and not the rewrite.
    assert all(variant(p, i, s, m) == at for _w, _n, p, i, s, m, at in readings)
    killed, rounds = {}, {}
    for which in BOUNDARY_SPECIMENS:
        names, wheres = set(), set()
        for where, name, parent, item, size, screen, at in readings:
            if variant(parent, item, size, screen, **{which: True}) != at:
                names.add(name)
                wheres.add(where)
        killed[which] = tuple(sorted(names))
        rounds[which] = wheres
    assert killed == {k: tuple(v) for k, v in BOUNDARY_SPECIMENS.items()}
    # The vertical specimen is a property of the tree rather than of a park, so it turns up in
    # six of the eight rounds; the other two are properties of a park and turn up in one each.
    parks = {f"{px},{py}" for (px, py), _why in mt.PARKS}
    assert len(rounds["loose_y"]) == 6 and not rounds["loose_y"] <= parks
    # And these two are properties of a *park*, so no un-parked reference kills either — which
    # is #111's finding restated from the other side, and the reason the launch was owed. Five
    # parks carry the eight x specimens and four carry the four clamp ones, because a park that
    # puts one submenu's right edge on 2560 can do it for two at once.
    assert rounds["loose_x"] <= parks and len(rounds["loose_x"]) == 5
    assert rounds["loose_clamp"] <= parks and len(rounds["loose_clamp"]) == 4
    # And the one popup that settles two comparisons at once, named rather than left implicit.
    assert (set(BOUNDARY_SPECIMENS["loose_x"]) & set(BOUNDARY_SPECIMENS["loose_clamp"])
            == {"Help > Examples > JavaScript"})


def test_no_submenu_shorter_than_the_clamp_threshold_can_reach_the_clamp_at_any_park():
    """Why `flip-left+monitor-bottom` has two specimens and no amount of searching finds a third.

    This is the honest form of *no specimen*: a bound, not a report of how hard somebody looked.
    The clamp is reached only when the mirror fails (`item_bottom + inset - height < screen[1]`)
    and the mirror is only computed when the main rule overflowed (`item_top - inset + height >
    screen[3]`). With a 26 px parent row those two cross at `item_top = 707` — so no submenu
    shorter than **737 px** can take the clamp wherever the frame is parked.

    Seven of the 107 qualify, and both of the cell's specimens are among them. The other five
    are not a gap in the sweep: four hang off `File`, `Edit` and `Image`, the leftmost bar
    labels, and would need the frame parked past x=2101 for the submenu to overrun the monitor's
    right edge as well — outside the box the sweep is allowed, which is the frame wholly on the
    primary monitor because the second screen is at 150% and would supply the wrong monitor rect.
    """
    item_h, inset, screen_b = fm.POPUP_ITEM_H, fm.POPUP_CLIENT_INSET, 1440
    # The threshold, derived here rather than quoted: the smallest height for which some item
    # top satisfies both conditions at once.
    needed = min(max(screen_b + 1 + inset - top, top + item_h + inset + 1)
                 for top in range(screen_b + 1))
    assert needed == mt.CLAMP_NEEDS_HEIGHT == 737
    tall = {name for _w, name, _p, _i, size, _s, _a in _every_reading()
            if size[1] >= needed}
    assert len(tall) == 7
    assert set(FLIP_LEFT_CLAMP) <= tall
    # Nothing shorter reaches the clamp in any of the eight rounds, which is the claim the bound
    # is for -- the arm is available to seven submenus and taken by six.
    took = {name for _w, name, p, i, s, m, _a in _every_reading()
            if mt.origin_arms(p, i, s, m)[1] == "monitor-bottom"}
    assert took <= tall and len(took) == 6


def test_the_control_park_reproduces_the_driven_reference_and_nothing_changed_size():
    """The sweep's two controls, which ride inside it rather than being appealed to.

    `PARKS`' first entry is the park `menu-geometry-driven.tsv` was taken at, so that round has
    to reproduce it — all 115 origins, not only the 107 submenus. That is what says moving
    somebody else's top-level window with `SetWindowPos` is the same move `ij.setLocation` made:
    if AWT and Win32 disagreed about where the frame was, every park below would be measuring an
    offset desktop while agreeing with itself, and nothing else here would notice.

    And a popup's **size** is a function of its labels, its accelerators and the monitor's
    height, none of which a park touches — so 115 popups agreeing across six rounds is the sweep
    saying it measured one tree six times, and it is a re-take of the drift check as well
    (`docs/agents/measuring.md`: what you measured will change without you).
    """
    by_park = mt.read_parked_reference(REPO / mt.PARKED_GEOMETRY, REPO / mt.PARKED_ROWS)
    driven = mt.read_reference(REPO / mt.DRIVEN_GEOMETRY, REPO / mt.DRIVEN_ROWS)[0]
    compared, bad = mt.parked_control(by_park, driven)
    assert (compared, bad) == (116, [])
    assert mt.parked_size_drift(by_park, driven) == []
    # A sweep with no round at the reference park has taken no control, and that is a refusal
    # rather than a pass: `report_parks` says so and returns a false verdict.
    control = f"{mt.PARKS[0][0][0]},{mt.PARKS[0][0][1]}"
    assert mt.parked_control({k: v for k, v in by_park.items() if k != control},
                             driven) is None
    printed = io.StringIO()
    assert mt.report_parks(
        {}, out=printed, geometry=str(REPO / mt.PARKED_GEOMETRY),
        rows_path=str(REPO / mt.PARKED_ROWS), also=(),
        driven=(str(REPO / mt.DRIVEN_GEOMETRY), str(REPO / mt.DRIVEN_ROWS))) is True
    assert "control park (1552, 1137): 116 of 116" in printed.getvalue()
    assert "every combination reached" in printed.getvalue()
    assert "0 popups changed SIZE" in printed.getvalue()


def test_report_parks_refuses_without_a_control_park_and_names_a_size_that_moved(tmp_path):
    """The two controls' failure paths, which the real reference can only ever pass.

    Both are branches with no specimen in the repository, so they would be mutants otherwise —
    #109's lesson about reporting code that only runs with a real desktop under it. Driven on a
    hand-written parked file with one park that is **not** the reference park and one popup whose
    height moved.
    """
    geometry, rows_path = tmp_path / "p.tsv", tmp_path / "pr.tsv"

    def row(park, index_path, path, at, size):
        values = dict(park=park, index_path=index_path, path=path, join="ok", depth="1",
                      rows="1", items="1", separators="0", win_w=str(size[0]),
                      win_h=str(size[1]), client_w=str(size[0] - 6),
                      client_h=str(size[1] - 6), inset_x="3", inset_y="3",
                      at_x=str(at[0]), at_y=str(at[1]), mon_l="0", mon_t="0",
                      mon_r="2560", mon_b="1440", scrolled="no")
        return "\t".join(values[c] for c in ("park", *mt.GEOMETRY_COLUMNS))

    with open(geometry, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write("\n".join([
            "\t".join(("park", *mt.GEOMETRY_COLUMNS)),
            row("10,20", "0", "File", (100, 200), (216, 500)),
            row("10,20", "0.0", "File > New", (310, 200), (90, 84))]) + "\n")
    with open(rows_path, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write("\n".join([
            "\t".join(("park", *mt.ROW_COLUMNS)),
            "\t".join(("10,20", "0", "0", "item", "0", "0", "210", "26"))]) + "\n")

    out = io.StringIO()
    assert mt.report_parks({}, out=out, geometry=str(geometry), rows_path=str(rows_path),
                           also=(), driven=(str(REPO / mt.DRIVEN_GEOMETRY),
                                            str(REPO / mt.DRIVEN_ROWS))) is False
    printed = out.getvalue()
    assert "CONTROL NOT TAKEN" in printed
    assert "not in PARKS" in printed, "a park nobody solved for is labelled as one"
    # `File`'s real window is 219x519, so this file's 216x500 is a size that moved -- one row
    # named per popup and per park, with both numbers, rather than a count.
    assert "changed SIZE" in printed and "driven 219x519, parked 216x500" in printed
    # A missing reference is a message and no verdict, like every other report in this module.
    assert mt.report_parks({}, out=io.StringIO(),
                           geometry=str(tmp_path / "nope.tsv")) is None


def test_the_parks_were_solved_and_each_one_names_the_specimen_it_exists_for():
    """`PARKS` is a table of answers, so its shape is asserted rather than trusted.

    Every park carries the reason it is in the list, the first is the control, and none is
    outside the box the sweep is allowed — the frame wholly on the primary monitor, because a
    popup that wandered onto the 150% second screen would be measured against the wrong monitor
    rect, which is the one input `submenu_origin` cannot be wrong about and still agree.

    And every specimen those reasons name is a submenu that really exists in the reference, so a
    park whose reason went stale is a failure rather than a comment nobody reads.
    """
    names = {row["path"] for row
             in mt.read_reference(REPO / mt.DRIVEN_GEOMETRY, REPO / mt.DRIVEN_ROWS)[0].values()}
    assert mt.PARKS[0][0] == (1552, 1137) and "CONTROL" in mt.PARKS[0][1]
    assert len(mt.PARKS) == PARKED_PARKS == len({park for park, _why in mt.PARKS})
    for (px, py), why in mt.PARKS:
        assert 0 <= px <= 2560 - 625 and 0 <= py <= 1440 - 116, (px, py)
        assert why
        for specimen in FLIP_LEFT_UP + FLIP_LEFT_CLAMP + BOUNDARY_SPECIMENS["loose_x"]:
            if specimen.strip() in why:
                assert specimen in names, specimen


def test_parks_writes_the_reference_one_park_at_a_time_so_a_short_launch_leaves_some(
        monkeypatch):
    """The write-as-you-go wiring, which is a decision rather than plumbing.

    `menubar_fiji.js` holds the application for fifteen minutes and then `halt(0)`s regardless,
    so a sweep that only wrote at the end would leave **nothing** behind when the budget runs
    out mid-park — measuring.md's rule about rewriting the table at every group boundary, where
    the group here is a park. So each round is appended the moment it finishes, and the header is
    written by whichever park is written *first* rather than by the first park attempted.

    That last distinction is the one worth a test: a park that measured nothing must not consume
    the header, or the next park's rows land in a file with no columns. Driven with the launch
    stubbed, so this asserts the argument handling and nothing else.
    """
    written = []
    monkeypatch.setattr(mt, "tree_for", lambda ijpath=None, out=None: ({}, {}))
    monkeypatch.setattr(mt, "write_reference",
                        lambda measured, tree, paths, *files, **k:
                        written.append((k["park"], k["append"])))

    def rounds(*measured):
        got = {park: {"popups": popups} for park, popups in measured}

        def stub(tree, on_round=None):
            for park, one in got.items():
                on_round(park, one)
            return got
        monkeypatch.setattr(mt, "drive_parks", stub)

    rounds(("1,2", {"0": {}}), ("3,4", {"0": {}}))
    assert mt.main(["--parks"]) == 0
    assert written == [("1,2", False), ("3,4", True)]

    written.clear()
    rounds(("1,2", {}), ("3,4", {"0": {}}))
    assert mt.main(["--parks"]) == 1, "a park that measured nothing fails the command"
    assert written == [("3,4", False)], "and does not consume the header"

    written.clear()
    monkeypatch.setattr(mt, "drive_parks", lambda tree, on_round=None: None)
    assert mt.main(["--parks"]) == 1, "and a launch that never happened is not a green run"
    assert written == []


#: `File`'s drop-down as the driven reference has it, which is what the parked sweep's control
#: park has to reproduce. Written out here because the synthetic files below have to be able to
#: agree with it exactly and then disagree in exactly one way.
DRIVEN_FILE = dict(at=(1560, 649), size=(219, 519))


def _parked_file(tmp_path, rounds, name="p"):
    """Write a parked reference by hand. `rounds` is `{park: [(index_path, path, at, size)]}`.

    Every popup gets one 213x26 row, so a submenu at index `0.0` hangs off a parent item whose
    screen rect is the parent's `at` + inset + row — the same arithmetic `origin_case` does.
    """
    geometry, rows_path = tmp_path / f"{name}.tsv", tmp_path / f"{name}r.tsv"

    def row(park, index_path, path, at, size):
        values = dict(park=park, index_path=index_path, path=path, join="ok", depth="1",
                      rows="1", items="1", separators="0", win_w=str(size[0]),
                      win_h=str(size[1]), client_w=str(size[0] - 6),
                      client_h=str(size[1] - 6), inset_x="3", inset_y="3",
                      at_x=str(at[0]), at_y=str(at[1]), mon_l="0", mon_t="0",
                      mon_r="2560", mon_b="1440", scrolled="no")
        return "\t".join(values[c] for c in ("park", *mt.GEOMETRY_COLUMNS))

    lines = ["\t".join(("park", *mt.GEOMETRY_COLUMNS))]
    row_lines = ["\t".join(("park", *mt.ROW_COLUMNS))]
    for park, popups in rounds.items():
        for index_path, path, at, size in popups:
            lines.append(row(park, index_path, path, at, size))
            row_lines.append("\t".join((park, index_path, "0", "item", "0", "0", "213", "26")))
    with open(geometry, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write("\n".join(lines) + "\n")
    with open(rows_path, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write("\n".join(row_lines) + "\n")
    return geometry, rows_path


def _parked_verdict(tmp_path, rounds, name="p"):
    """`(verdict, printed)` for `report_parks` over a hand-written parked file."""
    geometry, rows_path = _parked_file(tmp_path, rounds, name)
    out = io.StringIO()
    verdict = mt.report_parks({}, out=out, geometry=str(geometry), rows_path=str(rows_path),
                             also=(), driven=(str(REPO / mt.DRIVEN_GEOMETRY),
                                              str(REPO / mt.DRIVEN_ROWS)))
    return verdict, out.getvalue()


#: The control park's key, and a `File` row that agrees with the driven reference in every way.
CONTROL_PARK = f"{mt.PARKS[0][0][0]},{mt.PARKS[0][0][1]}"
AGREEING_FILE = ("0", "File", DRIVEN_FILE["at"], DRIVEN_FILE["size"])


def test_the_control_park_fails_on_an_origin_that_moved_and_not_on_a_size_that_did_not(
        tmp_path):
    """The control's own failure path, on a fault that is *only* an origin.

    Its whole job is to say the park mechanism changed nothing, so it has to compare the thing a
    park changes — where the popup went — and a control that compared sizes instead would pass
    here while looking identical. That is not hypothetical: the sizes agree at every park by
    construction (`parked_size_drift` asserts exactly that), so a size-comparing control is a
    control that can never fail.

    One park, the reference park, one popup, 40 px off. Nothing else about the file is wrong.
    """
    verdict, printed = _parked_verdict(
        tmp_path, {CONTROL_PARK: [("0", "File", (1600, 649), DRIVEN_FILE["size"])]})
    assert verdict is False
    assert "control park (1552, 1137): 0 of 1 origins" in printed
    assert "File: driven (1560, 649), parked (1600, 649)" in printed
    # And the size half of the same file is clean, so the verdict above is the control's alone.
    assert "0 popups changed SIZE" in printed
    # The same file with the origin put back is green, which is what makes the failure a
    # measurement of the fault rather than of the fixture.
    ok, printed = _parked_verdict(tmp_path, {CONTROL_PARK: [AGREEING_FILE]}, name="q")
    assert ok is True and "control park (1552, 1137): 1 of 1 origins" in printed


def test_a_size_that_moved_fails_the_sweep_even_with_the_control_park_green(tmp_path):
    """The other control, isolated the same way — and the exemptions it does *not* grant.

    A popup's size is a function of its labels and the monitor, so a size that moved between
    parks means the sweep did not measure one tree and every branch it reports is about two. With
    the control park present and agreeing, this is the only fault in the file, so the verdict is
    the drift check's own.

    A popup the driven reference has never seen is **skipped** rather than reported: the check is
    for a size that *moved*, and there is nothing to have moved from. `File ▸ Open Recent` is the
    one popup exempt on its size, for `expired`'s reason — fifteen absolute paths out of the
    preferences file, so somebody opening a file mid-sweep would move it and that is not a
    finding about the park.
    """
    verdict, printed = _parked_verdict(tmp_path, {
        CONTROL_PARK: [AGREEING_FILE],
        "10,20": [("0", "File", (10, 20), (216, 500)),
                  ("9", "Synthetic", (1560, 649), (219, 519)),
                  ("9.0", "Synthetic > Child", (1773, 649), (90, 84))]})
    assert verdict is False
    assert "control park (1552, 1137): 1 of 1 origins" in printed
    assert "1 popups changed SIZE" in printed
    assert "@ 10,20 File: driven 219x519, parked 216x500" in printed
    assert "Synthetic" not in printed.split("changed SIZE")[1], \
        "a popup the driven reference lacks has no size to have moved from"


def test_a_park_whose_origins_disagree_with_the_rule_fails_the_whole_sweep(tmp_path):
    """A per-park disagreement has to reach the sweep's verdict, or the parks assert nothing.

    `report_parks` prints a census per park, and the branches only the parks evidence are
    reported nowhere else — so a park that disagrees and is merely *printed* would leave
    `--origins` green while the interaction cells were being measured wrongly.

    `File`'s row 0 puts the parent item at (1563, 652)-(1776, 678), so the rule places `0.0` at
    (1773, 649). This file writes it 4 px out in one of its two parks, with the control park
    green and no size drift — the submenu is a label the driven reference has not got, so neither
    control looks at it and the failure is the rule comparison's alone.
    """
    verdict, printed = _parked_verdict(tmp_path, {
        CONTROL_PARK: [AGREEING_FILE, ("9", "Synthetic", (1560, 649), (219, 519)),
                       ("9.0", "Synthetic > Child", (1773, 649), (90, 84))],
        "10,20": [AGREEING_FILE, ("9", "Synthetic", (1560, 649), (219, 519)),
                  ("9.0", "Synthetic > Child", (1777, 649), (90, 84))]})
    assert verdict is False
    assert "1 disagreements" in printed
    assert "Synthetic > Child: rule (1773, 649) on the ('right', 'down') branch" in printed
    # The park that agrees still reports zero, so the failure names which park it came from.
    assert printed.count("0 disagreements") == 1
    assert "control park (1552, 1137): 1 of 1 origins" in printed
    assert "0 popups changed SIZE" in printed


def test_a_sweep_with_no_control_park_refuses_even_when_everything_else_agrees(tmp_path):
    """`CONTROL NOT TAKEN` is a false verdict and not a warning.

    A parked reference whose rounds are all fine but which never visited the reference park has
    measured six desktops with nothing tying them to the one the driven reference describes. That
    is the failure mode where a green run would be worst — every number plausible, nothing
    anchored — so it fails, and the file below is otherwise completely clean.
    """
    verdict, printed = _parked_verdict(tmp_path, {"10,20": [AGREEING_FILE]})
    assert verdict is False
    assert "CONTROL NOT TAKEN" in printed
    assert "not in PARKS" in printed, "a park nobody solved for is labelled as one"
    assert "0 popups changed SIZE" in printed and "0 disagreements" in printed


def test_report_parks_prints_the_union_in_subjects_and_folds_every_round_into_it():
    """The union line, asserted number by number, because it is where the residues are closed.

    A `NO SPECIMEN` marker only means anything over the union: a cell empty at one park is not a
    cell Fiji cannot reach, which is the whole of #112. So this asserts the printed line rather
    than recomputing the census — a fold that dropped the un-parked references, or kept only the
    last park, or counted readings where it says subjects, would leave every per-park block
    correct and the one line that matters wrong.
    """
    printed = io.StringIO()
    assert mt.report_parks(
        {}, out=printed, geometry=str(REPO / mt.PARKED_GEOMETRY),
        rows_path=str(REPO / mt.PARKED_ROWS),
        also=((str(REPO / mt.GEOMETRY), str(REPO / mt.ROWS)),
              (str(REPO / mt.DRIVEN_GEOMETRY), str(REPO / mt.DRIVEN_ROWS))),
        driven=(str(REPO / mt.DRIVEN_GEOMETRY), str(REPO / mt.DRIVEN_ROWS))) is True
    union = [line for line in printed.getvalue().splitlines()
             if line.startswith("  combinations:")][-1]
    cells = {}
    for chunk in union.split("combinations: ")[1].split(" — ")[0].split(", "):
        label, counts, _subj = chunk.split(" ")
        readings, subjects = counts.split("/")
        cells[tuple(label.split("+"))] = (int(readings), int(subjects))
    assert {arms: n for arms, (_r, n) in cells.items()} == UNION_SUBJECTS
    # The combinations line holds the six NAMED cells, so its readings come to 724 and the
    # remaining 140 are the y-ambiguous ones, which have no cell by construction.
    assert sum(r for r, _n in cells.values()) == 724
    assert "every combination reached" in union
    assert (f"ORIGINS UNION over {PARKED_PARKS} parks and 2 un-parked references: 864"
            in printed.getvalue())


def test_write_reference_and_read_parked_reference_round_trip_two_parks(tmp_path):
    """The park column and the append, round-tripped — the file format's own test.

    Six rounds share one file and are told apart by a column, so the writer and the reader have
    to agree about it: a park written without its column reads as somebody else's round, and a
    second park that truncated the file would leave a reference whose header is right and whose
    contents are one park. Both halves are asserted here rather than trusted, and a `NOT REACHED`
    row is written for the same reason it is in the un-parked writer — a popup that is merely
    absent reads as a popup that does not exist.
    """
    def measured(at, lost=()):
        return {"popups": {"0": {"window": (219, 519), "client": (213, 513), "inset": (3, 3),
                                 "at": at, "monitor": (0, 0, 2560, 1440),
                                 "rows": [("0", "item", 0, 0, 213, 26)]}},
                "lost": [(p, "parent not reached") for p in lost],
                "frame": (0, 0, 625, 116), "client": (8, 51, 617, 108),
                "monitor": (0, 0, 2560, 1440), "items": [(0, 0, 10, 19)] * 8,
                "gesture": mt.DRIVEN}

    files = (str(tmp_path / "g.tsv"), str(tmp_path / "r.tsv"), str(tmp_path / "b.tsv"))
    paths = {"0": "File", "1": "Edit"}
    mt.write_reference(measured((100, 200)), {}, paths, *files, out=io.StringIO(),
                       park="100,200", append=False)
    mt.write_reference(measured((300, 400), lost=("1",)), {}, paths, *files,
                       out=io.StringIO(), park="300,400", append=True)
    by_park = mt.read_parked_reference(files[0], files[1])
    assert sorted(by_park) == ["100,200", "300,400"]
    assert [int(by_park[p][0]["0"]["at_x"]) for p in ("100,200", "300,400")] == [100, 300]
    assert all(rows["0"][0]["w"] == "213" for _p, rows, _u in by_park.values())
    # The second park's unreached popup is its own, and it did not leak into the first.
    assert list(by_park["300,400"][2]) == ["1"]
    assert by_park["100,200"][2] == {}
    # And the header is written once, by whichever park went in first.
    assert pathlib.Path(files[0]).read_text(encoding="utf-8").count("index_path") == 1
    assert pathlib.Path(files[1]).read_text(encoding="utf-8").count("index_path") == 1
    assert pathlib.Path(files[2]).read_text(encoding="utf-8").count("gesture") == 1
    bar = [line.split("\t") for line in
           pathlib.Path(files[2]).read_text(encoding="utf-8").splitlines()[1:]]
    assert {row[0] for row in bar} == {"100,200", "300,400"}


# ---------------------------------------------------------------------------------------
# #114: `dropdown_origin`'s third branch MIRRORS where the other two clamp
# ---------------------------------------------------------------------------------------
#: `docs/wayfinder/menubar-fiji-dropdown-clicked-park.tsv`: three parks in one launch, eight
#: drop-downs by message and one click at each. 27 rather than 24 because the click is a row.
CLICKED_PARK_ROWS, CLICKED_PARKS = 27, 3

#: The three clicked readings that settle the branch, as
#: `park -> (Plugins' item, where Windows put its 216x1194 drop-down)`. Written out rather
#: than only read from the file, because these three numbers *are* the finding and a reference
#: that changed silently would otherwise still pass.
#:
#: The middle one is the correction: `dropdown_origin` said 2344 -- the shared clamp -- and
#: Windows mirrored the drop-down about the bar item instead, right edge exactly on the item's
#: left. The third is the boundary that settles the comparison the mirror introduced.
CLICKED_THIRD_BRANCH = {
    (1552, 1137): ((1824, 1168, 1886, 1187), (1886, 246)),
    (2041, 1137): ((2313, 1168, 2375, 1187), (2097, 246)),
    (2010, 1137): ((2282, 1168, 2344, 1187), (2344, 246)),
}

#: The two controls that clamp in the same round the third branch mirrors in, at both parks
#: where the frame overhangs the second screen. They do two jobs with the same two numbers:
#: they say a horizontal overrun is absorbed differently *per branch*, and they say Windows
#: measured against the **primary** monitor rather than the screen the frame hangs over.
CLAMPED_CONTROLS = {
    (2041, 1137): {"Window": ((2375, 1168, 2442, 1187), (248, 180), (2312, 1187)),
                   "Help": ((2442, 1168, 2485, 1187), (210, 389), (2350, 779))},
    (2010, 1137): {"Window": ((2344, 1168, 2411, 1187), (248, 180), (2312, 1187)),
                   "Help": ((2411, 1168, 2454, 1187), (210, 389), (2350, 779))},
}

#: The one rule left standing by all three parks, of `mp.THIRD_BRANCH_HYPOTHESES`' six.
THE_THIRD_BRANCH_RULE = "mirrored_gt"

#: The monitor every reading here was taken against, and the work area of the same monitor.
#: The two share their right edge, which is why no horizontal reading here can tell a
#: work-area clamp from a monitor clamp -- and differ by 48 px vertically, which is why the
#: `y` can.
CLICKED_MONITOR, CLICKED_WORK = (0, 0, 2560, 1440), (0, 0, 2560, 1392)


def _clicked_parks(path=None):
    """`{park: [row]}` from the clicked-park reference, tuple columns parsed."""
    with open(path or (REPO / mp.CLICKED_PARK_TSV), encoding="utf-8") as _fh:
        rows = list(csv.DictReader(_fh, delimiter="\t"))
    tuples = ("park", "asked", "frame", "item", "monitor", "work", "popup", "client",
              "size", "rule")
    out = {}
    for r in rows:
        row = {**r, **{k: tuple(int(v) for v in r[k].split(",")) if r[k] else None
                       for k in tuples}}
        out.setdefault(row["park"], []).append(row)
    return out


def _bar_offsets(path=None):
    """`(labels -> (left, right) inside the frame, band offsets, sizes, frame width)`.

    Read off the **clicked** reference, which is the one `dropdown_origin` is held to, so the
    parks below are arithmetic against a committed reading rather than against typed numbers.
    """
    ambient, items, rounds, _gestures = _bar(path or mt.BAR)
    frame = ambient["frame"]
    labels = mt.BAR_LABELS
    off = {l: (it[0] - frame[0], it[2] - frame[0]) for l, it in zip(labels, items, strict=False)}
    size = {r["which"]: (r["at"][2] - r["at"][0], r["at"][3] - r["at"][1]) for r in rounds}
    return off, (items[0][1] - frame[1], items[0][3] - frame[1]), size, frame[2] - frame[0]


def _synthetic_round(park, clicked_x, plugins_message_x=None, drop=(), clicked=None,
                     clicked_item=None, why="synthetic"):
    """One round of the clicked sweep, built from the committed bar reference.

    The controls are `dropdown_origin`'s own answers except in the third branch, where a
    message-opened drop-down keeps the item's left edge (#108) -- so a fixture that used the
    rule there would be asserting the divergence away.
    """
    off, band, size, width = _bar_offsets()
    mon, work = CLICKED_MONITOR, CLICKED_WORK

    def item(label):
        return (park[0] + off[label][0], park[1] + band[0],
                park[0] + off[label][1], park[1] + band[1])

    def row(label, by, x, y, case):
        w, h = size[label]
        return {"case": case, "by": by, "menu": label, "why": why,
                "index": mt.BAR_LABELS.index(label), "park": park, "asked": park,
                "frame": (park[0], park[1], park[0] + width, park[1] + 116),
                "item": item(label), "monitor": mon, "work": work,
                "popup": (x, y, x + w, y + h), "client": (x + 3, y + 3, x + w - 3,
                                                          y + h - 3),
                "note": "synthetic"}

    driven = []
    for label in mt.BAR_LABELS:
        if label in drop:
            continue
        it = item(label)
        x, y = fm.dropdown_origin(it, size[label], mon)
        if it[3] + size[label][1] > mon[3] and it[1] - size[label][1] < mon[1]:
            x = it[0] if plugins_message_x is None else plugins_message_x
        driven.append(row(label, "message", x, y, "control"))
    if clicked is None:
        clicked = [row("Plugins", "finger", clicked_x, 246, "clicked")]
        if clicked_item is not None:
            clicked[0]["item"] = clicked_item
    return {"asked": park, "why": why, "park": park, "monitor": mon, "work": work,
            "frame": (park[0], park[1], park[0] + width, park[1] + 116),
            "items": [item(l) for l in mt.BAR_LABELS], "driven": driven,
            "clicked": clicked}


def _sweep_verdict(*rounds, path=None):
    """`(settled, printed)` for a synthetic sweep, written to `path` rather than the repo."""
    out = io.StringIO()
    settled = mp.report_clicked_park({"launched_at": (1552, 1137, 2177, 1253),
                                      "rounds": list(rounds)}, out=out, path=str(path))
    return settled, out.getvalue()


def test_the_third_branch_mirrors_about_its_bar_item_at_all_three_measured_parks():
    """The correction, and it is a correction rather than a confirmation.

    `dropdown_origin`'s third branch used to slide the drop-down to its bar item's right edge
    and then lean on the clamp the other two branches use. At `(2041,1137)` Windows put a
    clicked `Plugins` at **2097** where the clamp would give 2344 -- the drop-down's *right*
    edge exactly on the item's left, which is the other side of the same exclusion. So the
    rule gained four lines, and the three parks are what say which four.
    """
    for park, (item, at) in CLICKED_THIRD_BRANCH.items():
        size = (216, 1194)
        assert item[3] + size[1] > CLICKED_MONITOR[3], f"{park}: not the third branch"
        assert item[1] - size[1] < CLICKED_MONITOR[1], f"{park}: not the third branch"
        assert fm.dropdown_origin(item, size, CLICKED_MONITOR) == at, park
    # The middle park is the one that could not have been read before, and 2344 is what the
    # rule used to answer there. Named so a regression is legible as the old rule returning.
    item, at = CLICKED_THIRD_BRANCH[(2041, 1137)]
    assert at[0] == item[0] - 216 and at[0] != max(min(item[2], 2560 - 216), 0) == 2344


def test_the_other_two_branches_clamp_where_the_third_one_mirrors():
    """What makes the mirror a property of the BRANCH and not of the desktop.

    Both of these overran the monitor's right edge at the same park, in the same round, and
    both were absorbed by the clamp: `Window` hanging below its item, `Help` above it. If the
    mirror were something about that frame position, these two would have mirrored too.

    They are also the round's own witness that Windows measured against the **primary**
    monitor: the frame's right end overhangs a 150% second screen at both of these parks, and
    `2560 - width` is the primary's edge.
    """
    for park, controls in CLAMPED_CONTROLS.items():
        for menu, (item, size, at) in controls.items():
            assert fm.dropdown_origin(item, size, CLICKED_MONITOR) == at, (park, menu)
            assert at[0] == CLICKED_MONITOR[2] - size[0], (park, menu, "not clamped")
            mirror = item[0] - size[0]
            assert at[0] != mirror, (park, menu, "clamp and mirror agree -- no reading")


def test_every_clicked_reading_at_every_park_is_where_dropdown_origin_says():
    """The whole committed reference against the corrected rule, park by park.

    The finger rows are what map #64 owes fidelity to, so every one of them has to land. The
    message rows are held too, *except* in the third branch, where #108 measured the two
    gestures 62 px apart -- asserting those would be asserting the divergence away.
    """
    by_park = _clicked_parks()
    assert len(by_park) == CLICKED_PARKS
    assert sum(len(v) for v in by_park.values()) == CLICKED_PARK_ROWS
    fingers = 0
    for park, rows in by_park.items():
        for r in rows:
            if r["popup"] is None:
                assert r["by"] == "message", f"{park}: a CLICK went unrecorded"
                continue
            rule = fm.dropdown_origin(r["item"], r["size"], r["monitor"])
            if r["by"] == "finger":
                fingers += 1
                assert rule == r["popup"][:2], (park, r["menu"], r["verdict"])
            elif r["branch"] != "fits neither":
                assert rule == r["popup"][:2], (park, r["menu"], "a control diverged")
    assert fingers == CLICKED_PARKS, "one clicked reading per park"


def test_the_message_route_keeps_the_item_left_edge_in_the_third_branch_at_every_park():
    """#108's finding, re-taken at three parks, and it is this sweep's third control.

    A keyboard-opened drop-down has nothing to keep clear of, so the exclusion is not applied
    and the drop-down keeps the item's left edge. At the two outer parks that x is 31 and 62 px
    from the rule's, so a message row landing anywhere else would mean the frame is not where
    the sweep thinks it is.
    """
    for park, rows in _clicked_parks().items():
        third = [r for r in rows
                 if r["by"] == "message" and r["branch"] == "fits neither"]
        assert len(third) == 1, park
        r = third[0]
        assert r["popup"][0] == r["item"][0], (park, "not the item's left edge")
        assert r["hypothesis"] == "ignored", (park, r["hypothesis"])
        assert r["verdict"] == "DIVERGES", (park, "the two gestures agreed -- see #108")


def test_three_parks_leave_exactly_one_rule_standing_and_no_single_park_does():
    """Why the round reports an intersection rather than a verdict per park.

    Six candidate rules, and every pair of them agrees somewhere: a clamp and an unclamped
    slide are the same reading wherever the slide fits, mirroring and always-flipping are the
    same wherever it does not, and the two readings of the mirror's own comparison differ at
    exactly one pixel. So one specimen leaves a *set* standing however decisive it looks, and
    the thing to solve for is the set of parks whose intersection is a singleton.
    """
    size = (216, 1194)
    standing = {}
    for park, (item, at) in CLICKED_THIRD_BRANCH.items():
        standing[park] = {name for name, fn in mp.THIRD_BRANCH_HYPOTHESES.items()
                          if fn(item, size, CLICKED_MONITOR) == at[0]}
        assert len(standing[park]) > 1, f"{park} alone would have settled it"
    survivors = set.intersection(*standing.values())
    assert survivors == {THE_THIRD_BRANCH_RULE}, survivors
    # And no PAIR of them does either, which is what makes the third park worth its click.
    for a, b in ((0, 1), (0, 2), (1, 2)):
        parks = list(CLICKED_THIRD_BRANCH)
        pair = standing[parks[a]] & standing[parks[b]]
        assert pair >= survivors, (parks[a], parks[b])
        if {parks[a], parks[b]} != {(2041, 1137), (2010, 1137)}:
            assert len(pair) > 1, f"{parks[a]} and {parks[b]} alone would settle it"


def test_the_parks_would_have_settled_it_whichever_rule_had_been_true():
    """The parks discriminate, not merely agree with the answer that arrived.

    #111's trap in one sentence: a specimen that looks decisive can have slack 0 on an arm no
    formula can name. So each of the six candidates is fed in as the measured value in turn,
    and the three parks have to name *that* one. A park set that only separates the truth it
    happened to meet would pass a weaker version of the test above and fail here.
    """
    size = (216, 1194)
    for truth, fn in mp.THIRD_BRANCH_HYPOTHESES.items():
        standing = set(mp.THIRD_BRANCH_HYPOTHESES)
        for item, _at in CLICKED_THIRD_BRANCH.values():
            x = fn(item, size, CLICKED_MONITOR)
            standing &= {n for n, g in mp.THIRD_BRANCH_HYPOTHESES.items()
                         if g(item, size, CLICKED_MONITOR) == x}
        assert standing == {truth}, (truth, standing)


def test_the_boundary_park_is_what_settles_the_mirrors_own_comparison():
    """The `>` two lines into the third branch, and a `>=` would have moved it 278 px.

    The mirror needs a test for "will not fit", and a test has an edge. At `(2010,1137)` the
    slid drop-down's right edge lands **exactly** on the monitor's, so a `>` slides and a `>=`
    mirrors. Windows slid. Leaving this would have left precisely the mutant #111 left in
    `submenu_origin` and #112 spent a ticket closing.
    """
    item, at = CLICKED_THIRD_BRANCH[(2010, 1137)]
    size = (216, 1194)
    assert item[2] + size[0] == CLICKED_MONITOR[2], "not on the boundary"
    assert mp.THIRD_BRANCH_HYPOTHESES["mirrored_gt"](item, size, CLICKED_MONITOR) == at[0]
    tight = mp.THIRD_BRANCH_HYPOTHESES["mirrored_ge"](item, size, CLICKED_MONITOR)
    assert tight == item[0] - size[0] and at[0] - tight == 278, tight
    # And the two agree at both other parks, which is why this park exists at all.
    for park in ((1552, 1137), (2041, 1137)):
        other, _ = CLICKED_THIRD_BRANCH[park]
        assert (mp.THIRD_BRANCH_HYPOTHESES["mirrored_gt"](other, size, CLICKED_MONITOR)
                == mp.THIRD_BRANCH_HYPOTHESES["mirrored_ge"](other, size, CLICKED_MONITOR))


def test_no_park_can_reach_the_third_branchs_clamp_on_this_monitor():
    """The clamp stays in the code and is unreachable from this branch, by arithmetic.

    Both sides of the exclusion can only fail together when `2 * width + item_width` exceeds
    the monitor's width. Derived here rather than asserted as a number, so the bound moves if
    the tree or the monitor does -- and `Plugins` is the only drop-down that reaches the branch
    at all, which is what makes one inequality enough.
    """
    width, item_width = 216, 1886 - 1824
    monitor = CLICKED_MONITOR[2] - CLICKED_MONITOR[0]
    assert 2 * width + item_width <= monitor, "the clamp would be reachable"
    # Which is the same statement as: no frame x puts both sides off the monitor.
    off, _band, size, _w = _bar_offsets()
    assert size["Plugins"] == (width, 1220)
    reached = [px for px in range(-2000, 4000)
               if (px + off["Plugins"][1] + width > CLICKED_MONITOR[2]
                   and px + off["Plugins"][0] - width < CLICKED_MONITOR[0])]
    assert reached == [], reached[:4]


def test_the_third_branchs_y_says_the_monitor_and_not_the_work_area():
    """The half of the reading the `x` cannot carry.

    A clamp to the work area and a clamp to the monitor are indistinguishable horizontally on
    this desktop, because the two share their right edge. Vertically they are 48 px apart, and
    every third-branch reading lands on the monitor's bottom.
    """
    assert CLICKED_WORK[2] == CLICKED_MONITOR[2], "the x would separate them after all"
    assert CLICKED_MONITOR[3] - CLICKED_WORK[3] == 48
    for park, (_item, at) in CLICKED_THIRD_BRANCH.items():
        assert at[1] == CLICKED_MONITOR[3] - 1194, park
        assert at[1] != CLICKED_WORK[3] - 1194, park
    for rows in _clicked_parks().values():
        for r in rows:
            if r["work"] is not None:
                assert r["work"] == CLICKED_WORK, r["menu"]


def test_the_parks_are_arithmetic_against_a_reference_the_rule_already_reproduces():
    """Model first: the parks are answers only because the model reproduces a committed round.

    `dropdown_origin` reproduces all eight origins of the **clicked** reference, and the bar
    items translate with the frame -- so each park's item rects are computable, and the
    measured ones agree to the pixel. Without this the parks would be guesses wearing
    arithmetic (CONTEXT.md's seventy-second caution).
    """
    ambient, items, rounds, _g = _bar()
    for r, item in zip(rounds, items, strict=False):
        size = (r["at"][2] - r["at"][0], r["at"][3] - r["at"][1])
        assert fm.dropdown_origin(item, size, ambient["monitor"]) == r["at"][:2], r["which"]
    off, band, _size, _w = _bar_offsets()
    for (px, py), rows in _clicked_parks().items():
        for r in rows:
            if r["item"] is None:
                continue
            assert r["item"] == (px + off[r["menu"]][0], py + band[0],
                                 px + off[r["menu"]][1], py + band[1]), ((px, py), r["menu"])


def test_a_control_that_never_opened_is_not_a_control_that_diverged(tmp_path):
    """The failure that marked two good parks bad and then crashed the report.

    An operator's Escape leaves the bar's tracking mode unreliable, so the keyboard walk comes
    back empty for the first item or two at any park after the first -- three of eight, in the
    launch this reference came from. A round that counts those with the *diverging* controls is
    reporting a coverage gap as a disagreement, and then subscripts a rect that is `None`.
    """
    park = (2041, 1137)
    lost = _synthetic_round(park, 2097, drop=("File", "Edit", "Image"))
    v = mp.clicked_park_verdict(mp.clicked_park_rows(lost), lost["frame"])
    assert not v["bad"] and not v["lost"], "dropping a row is not the same as a null popup"
    # Now the shape the launch actually produced: the row is present and its popup is None.
    kept = _synthetic_round(park, 2097)
    for r in kept["driven"]:
        if r["menu"] in ("File", "Edit", "Image"):
            r["popup"] = r["client"] = None
    v = mp.clicked_park_verdict(mp.clicked_park_rows(kept), kept["frame"])
    assert [r["menu"] for r in v["lost"]] == ["File", "Edit", "Image"]
    assert v["bad"] == [], "a control that never opened is not one that disagreed"
    assert v["green"], "three lost controls must not fail a park that clamped twice"
    _settled, printed = _sweep_verdict(kept, path=tmp_path / "kept.tsv")
    assert "CONTROLS LOST (a gap, not a disagreement): File, Edit, Image" in printed
    assert "CONTROL DIVERGES" not in printed
    # And a control that really does disagree still fails it.
    bent = _synthetic_round(park, 2097)
    bent["driven"][0]["popup"] = tuple(v + 7 for v in bent["driven"][0]["popup"])
    v = mp.clicked_park_verdict(mp.clicked_park_rows(bent), bent["frame"])
    assert [r["menu"] for r in v["bad"]] == ["File"] and not v["green"]


def test_a_drifted_click_is_named_rather_than_credited_to_the_park(tmp_path):
    """A window somebody nudges is an honest reading of a park nobody solved for.

    Fiji's frame moved 68 px between one park's controls and its click. Because every click
    re-reads `GetMenuItemRect` the row was true -- and at the drifted position the slide fitted,
    so it answered a question nobody had asked. The verdict names it instead of counting it.
    """
    park = (2010, 1137)
    drifted = _synthetic_round(park, 2276, clicked_item=(2214, 1168, 2276, 1187))
    v = mp.clicked_park_verdict(mp.clicked_park_rows(drifted), drifted["frame"])
    assert [r["menu"] for r in v["drifted"]] == ["Plugins"]
    settled, printed = _sweep_verdict(drifted, path=tmp_path / "drift.tsv")
    assert "FRAME DRIFTED between the controls and the click" in printed
    assert not settled, "a drifted park must not settle the arm"
    assert mp.asked_item(v, "Plugins") == (2282, 1168, 2344, 1187)
    # The same reading at the park it was solved for does settle, so the refusal is the drift.
    ok = _synthetic_round(park, 2344)
    assert not mp.clicked_park_verdict(mp.clicked_park_rows(ok), ok["frame"])["drifted"]


def test_a_clamped_control_is_wanted_only_where_the_frame_overhangs_the_monitor(tmp_path):
    """Otherwise the control park -- whose whole job is reproducing a taken reading -- fails.

    The clamped controls exist to say which monitor Windows measured against, and there is no
    question to answer when the frame sits wholly on one. At `(1552,1137)` nothing clamps, and
    that park still has to be green.
    """
    inside = _synthetic_round((1552, 1137), 1886)
    v = mp.clicked_park_verdict(mp.clicked_park_rows(inside), inside["frame"])
    assert not v["needs_clamp"] and not v["clamped"] and v["green"]
    _settled, printed = _sweep_verdict(inside, path=tmp_path / "inside.tsv")
    assert "none needed, the frame is wholly on the monitor" in printed
    assert "NO CONTROL ON THE CLAMP" not in printed
    # Where it does overhang, losing both clamped controls stops the reading being attributable.
    over = _synthetic_round((2041, 1137), 2097, drop=("Window", "Help"))
    v = mp.clicked_park_verdict(mp.clicked_park_rows(over), over["frame"])
    assert v["needs_clamp"] and not v["clamped"] and not v["green"]
    _settled, printed = _sweep_verdict(over, path=tmp_path / "over.tsv")
    assert "NO CONTROL ON THE CLAMP" in printed


def _good_sweep():
    """The three rounds as measured, so a refusal can bend exactly one thing.

    Every refusal below is a **full sweep with one park bent**, not a single park. A one-park
    sweep is refused for the reason every one-park sweep is refused -- three candidates left
    standing -- so it cannot say whether the thing being tested was noticed. Six mutants
    survived a version of this test that used one park each.
    """
    return [_synthetic_round(p, at[0]) for p, (_i, at) in CLICKED_THIRD_BRANCH.items()]


def test_report_clicked_park_refuses_every_way_a_sweep_is_not_a_reading(tmp_path):
    """Nine refusals, because a green sweep is the thing this reference rests on."""
    assert _sweep_verdict(*_good_sweep(), path=tmp_path / "good.tsv")[0]

    def bend(index, **kw):
        rounds = _good_sweep()
        park = list(CLICKED_THIRD_BRANCH)[index]
        at = CLICKED_THIRD_BRANCH[park][1][0]
        rounds[index] = _synthetic_round(park, kw.pop("clicked_x", at), **kw)
        return rounds

    def lose_a_control(index, *menus, drop=False):
        """Either blank the row's popup (it never opened) or remove the row entirely."""
        rounds = _good_sweep()
        if drop:
            rounds[index]["driven"] = [r for r in rounds[index]["driven"]
                                       if r["menu"] not in menus]
            return rounds
        for r in rounds[index]["driven"]:
            if r["menu"] in menus:
                r["popup"] = r["client"] = None
        return rounds

    def bend_a_control(index, menu, by):
        """Move one control's item AND its popup together, so the control stays GREEN.

        The only way to make a park *drift* without also making a control diverge, and drift
        is the thing under test here. The popup follows the **keyboard's** rule -- the item's
        left edge -- because this row is in the third branch and #108 measured the two gestures
        apart there; giving it `dropdown_origin`'s answer would fail the park as a bad keyboard
        control instead, which is how this refusal passed while its mutant survived.
        """
        rounds = _good_sweep()
        for r in rounds[index]["driven"]:
            if r["menu"] != menu:
                continue
            w, h = r["popup"][2] - r["popup"][0], r["popup"][3] - r["popup"][1]
            r["item"] = tuple(v + by if i in (0, 2) else v for i, v in enumerate(r["item"]))
            x = (r["item"][0] if mp.dropdown_branch(r["item"], (w, h), r["monitor"])
                 == "fits neither" else fm.dropdown_origin(r["item"], (w, h),
                                                           r["monitor"])[0])
            r["popup"] = (x, r["popup"][1], x + w, r["popup"][3])
        return rounds

    cases = {
        "an x on none of the six": bend(1, clicked_x=9999),
        "the message row not on the item's left edge":
            bend(1, plugins_message_x=2344),
        "the operator clicked the wrong menu": bend(1, clicked=[]),
        "no keyboard control at all": lose_a_control(1, "Plugins"),
        "no clamped control where the frame overhangs":
            lose_a_control(1, "Window", "Help"),
        "the frame drifted before the click": bend_a_control(1, "Plugins", 4),
        "two parks that contradict each other":
            [_synthetic_round((2041, 1137), 2097), _synthetic_round((2010, 1137), 2282)],
        "one park short of unique": [_synthetic_round((1552, 1137), 1886)],
        "no rounds at all": [],
    }
    for name, rounds in cases.items():
        settled, printed = _sweep_verdict(*rounds, path=tmp_path / "x.tsv")
        assert not settled, name
        assert "NOT SETTLED" in printed, name

    # And a park with a *diverging* control fails even when its reading is right, which the
    # `drop` above cannot show because a dropped row is a gap.
    rounds = _good_sweep()
    rounds[1]["driven"][0]["popup"] = tuple(v + 7 for v in rounds[1]["driven"][0]["popup"])
    settled, printed = _sweep_verdict(*rounds, path=tmp_path / "bad.tsv")
    assert not settled and "CONTROL DIVERGES" in printed
    # Losing both clamped controls at an overhanging park is a refusal however they are lost.
    for drop in (False, True):
        rounds = lose_a_control(1, "Window", "Help", drop=drop)
        settled, printed = _sweep_verdict(*rounds, path=tmp_path / "noclamp.tsv")
        assert not settled and "NO CONTROL ON THE CLAMP" in printed, drop


def test_a_park_with_no_clicked_reading_constrains_nothing(tmp_path):
    """Its `explains` is empty, not every candidate.

    A park whose click never arrived has read nothing, so the set of rules it is consistent
    with is empty rather than universal -- and the sweep must not fold a universal set into
    the intersection and call it coverage. Asserted on the verdict rather than only through
    the sweep, because the sweep skips such a park and would agree either way.
    """
    round_ = _synthetic_round((2041, 1137), 2097, clicked=[])
    v = mp.clicked_park_verdict(mp.clicked_park_rows(round_), round_["frame"])
    assert v["third"] == [] and v["explains"] == set()
    full = _synthetic_round((2041, 1137), 2097)
    assert mp.clicked_park_verdict(mp.clicked_park_rows(full), full["frame"])["explains"]


def test_a_row_that_never_opened_says_so_in_its_verdict_and_its_hypothesis(tmp_path):
    """`NO POPUP` and `NONE OF THEM` are the two strings that keep the table honest.

    A control that never opened must not read as `OK`, and a reading on none of the candidate
    rules must not be filed under one of them -- both would turn a hole in the reference into
    something that looks like evidence.
    """
    round_ = _synthetic_round((2041, 1137), 2097)
    for r in round_["driven"]:
        if r["menu"] == "File":
            r["popup"] = r["client"] = None
    rows = mp.clicked_park_rows(round_)
    lost = next(r for r in rows if r["menu"] == "File")
    assert lost["verdict"] == "NO POPUP" and lost["hypothesis"] is None
    off = mp.clicked_park_rows(_synthetic_round((2041, 1137), 9999))
    click = next(r for r in off if r["by"] == "finger")
    assert click["hypothesis"] == "NONE OF THEM", click["hypothesis"]
    # And both survive the round trip into the committed table.
    mp.write_clicked_park(rows + off, path=str(tmp_path / "t.tsv"), out=io.StringIO())
    written = [r for v in _clicked_parks(tmp_path / "t.tsv").values() for r in v]
    assert "NO POPUP" in {r["verdict"] for r in written}
    assert "NONE OF THEM" in {r["hypothesis"] for r in written}


def test_the_branch_is_decided_by_the_fit_and_never_by_the_rules_own_answer():
    """§3's rule, in the one place a shortcut would have been tempting.

    `clicked_park_rows` needs each row's branch to decide which controls are exempt from
    divergence and which rows are the reading -- and `dropdown_origin`'s answer is *not*
    allowed to be how it decides, because the answer is the thing under test. A row whose
    branch came from the rule would take the third branch's rows out of the reading entirely.
    """
    round_ = _synthetic_round((2041, 1137), 2097)
    rows = mp.clicked_park_rows(round_)
    third = [r for r in rows if r["branch"] == "fits neither"]
    assert {r["menu"] for r in third} == {"Plugins"}
    for r in third:
        assert r["item"][3] + r["size"][1] > r["monitor"][3]
        assert r["item"][1] - r["size"][1] < r["monitor"][1]
        # The rule's own y agrees here, and that agreement is not what classified it.
        assert r["rule"][1] == r["monitor"][3] - r["size"][1]
    below = [r for r in rows if r["branch"] == "below"]
    assert {r["menu"] for r in below} == {"Window"}
    assert all(r["branch"] == "above" for r in rows
               if r["menu"] not in ("Plugins", "Window"))
    # And the `<=` is #110's, measured eight times: a drop-down whose bottom lands EXACTLY on
    # the monitor's bottom hangs below its item. Asserted on the shared classifier, because no
    # row of this reference sits on that boundary and a `<` would otherwise go unnoticed.
    mon = CLICKED_MONITOR
    for item, size, want in (((0, 1300, 50, 1319), (200, 121), "below"),
                             ((0, 1300, 50, 1319), (200, 122), "above"),
                             ((0, 1168, 50, 1187), (200, 1194), "fits neither"),
                             ((0, 1168, 50, 1187), (200, 1168), "above")):
        assert mp.dropdown_branch(item, size, mon) == want, (item, size)
    # The first pair is the `<=` and the last is the above branch's `>=`: bottom exactly on
    # 1440 hangs below, and `item_top - height` coming to exactly 0 flips above.
    assert 1319 + 121 == mon[3] and 1168 - 1168 == mon[1]


def test_both_reporters_classify_a_branch_the_same_way_and_neither_asks_the_rule(tmp_path):
    """`report_dropdown_drive` and `clicked_park_rows` share one classifier, so assert both.

    #108's reference is read from its committed file everywhere else in this suite, so nothing
    ran the reporter that wrote it -- and a mutation of its branch column survived saying only
    that. Re-running it over its own rows closes the gap and, incidentally, says the committed
    `branch` column is still what the code computes rather than what it computed once.
    """
    with open(REPO / mp.DROPDOWN_DRIVE_TSV, encoding="utf-8") as _fh:
        rows = list(csv.DictReader(_fh, delimiter="\t"))
    tuples = ("park", "frame", "item", "monitor", "popup", "client")
    measured = {"frame": (1552, 1137, 2177, 1253), "sizes": {},
                "rows": [{**r, "index": int(r["index"]),
                          **{k: tuple(int(v) for v in r[k].split(",")) if r[k] else None
                             for k in tuples}} for r in rows]}
    out = io.StringIO()
    recomputed = mp.report_dropdown_drive(measured, out=out,
                                          path=str(tmp_path / "drive.tsv"))
    assert len(recomputed) == len(rows)
    for was, now in zip(rows, recomputed, strict=False):
        assert now.get("branch", was["branch"]) == was["branch"], (was["case"], was["menu"])
        if now.get("size"):
            assert mp.dropdown_branch(now["item"], now["size"],
                                      now["monitor"]) == was["branch"]
    assert {r["branch"] for r in rows} == {"below", "above", "fits neither"}


def test_the_dropdown_park_command_writes_each_park_before_the_report_runs(monkeypatch,
                                                                          tmp_path):
    """The wiring, and the decision it carries: a raising report must not cost the launch.

    `run_dropdown_park` exists as a function rather than four lines in `__main__` for exactly
    this -- so the append can be asserted. The sweep is replaced by the three measured rounds
    and the report is made to raise; the file still has to hold all three parks.
    """
    path = tmp_path / "parks.tsv"
    rounds = _good_sweep()
    monkeypatch.setattr(mp, "watch_clicked_park",
                        lambda parks, on_round, out: (
                            [on_round(r) for r in rounds] and
                            {"launched_at": (0, 0, 1, 1), "rounds": rounds}))

    def boom(*_a, **_k):
        raise RuntimeError("a control that never opened")

    monkeypatch.setattr(mp, "report_clicked_park", boom)
    with pytest.raises(RuntimeError):
        mp.run_dropdown_park(path=str(path), out=io.StringIO())
    assert list(_clicked_parks(path)) == list(CLICKED_THIRD_BRANCH), \
        "the parks were overwritten, so a raising report cost the launch"
    assert sum(len(v) for v in _clicked_parks(path).values()) == 9 * CLICKED_PARKS

    # The command's verdict is the report's, not a cheerful True: a sweep that did not settle
    # the arm has to fail the command, or `--dropdown-park` exits 0 on a reading of nothing.
    monkeypatch.setattr(mp, "report_clicked_park", lambda *_a, **_k: False)
    assert mp.run_dropdown_park(path=str(tmp_path / "p2.tsv"), out=io.StringIO()) is False
    monkeypatch.setattr(mp, "report_clicked_park", lambda *_a, **_k: True)
    assert mp.run_dropdown_park(path=str(tmp_path / "p3.tsv"), out=io.StringIO()) is True

    # And a sweep nobody clicked in is a refusal rather than an empty file.
    monkeypatch.setattr(mp, "watch_clicked_park", lambda parks, on_round, out: None)
    monkeypatch.setattr(mp, "report_clicked_park", boom)
    out = io.StringIO()
    assert mp.run_dropdown_park(path=str(tmp_path / "none.tsv"), out=out) is False
    assert "nothing was clicked" in out.getvalue()


def test_the_sweep_writes_a_park_at_a_time_so_a_failing_report_cannot_cost_the_launch(
        tmp_path):
    """The reason the rows are committed before any verdict is computed: a report DID raise.

    `menupopup.py --dropdown-park` writes each park's rows as the park finishes, so a launch
    whose report crashes -- or whose fifteen minutes run out -- leaves a file naming the parks
    it reached. Same reason `menutree --parks` appends.
    """
    path = tmp_path / "parks.tsv"
    written = []
    for park, (_item, at) in CLICKED_THIRD_BRANCH.items():
        round_ = _synthetic_round(park, at[0])
        mp.write_clicked_park(mp.clicked_park_rows(round_), path=str(path),
                              append=bool(written), out=io.StringIO())
        written.append(park)
        rows = _clicked_parks(path)
        assert len(rows) == len(written), "a park was overwritten rather than appended"
    assert sum(len(v) for v in _clicked_parks(path).values()) == 9 * len(written)
    assert list(_clicked_parks(path)) == written, "the parks are in the order they were read"


def test_the_clicked_park_sweep_asks_for_the_parks_it_says_it_solved_for():
    """`THIRD_BRANCH_PARKS`' shape, and that every entry carries the reason it exists.

    Three parks, each with a sentence saying what it discriminates -- the same idiom as
    `menutree.PARKS`, and for the same reason: a park with no stated purpose is a park a later
    session cannot tell from a lucky one.
    """
    assert len(mp.THIRD_BRANCH_PARKS) == CLICKED_PARKS
    assert [p for p, _why in mp.THIRD_BRANCH_PARKS] == list(CLICKED_THIRD_BRANCH)
    assert mp.THIRD_BRANCH_PARKS[0][0] == _bar()[0]["frame"][:2], "the first is the control"
    for park, why in mp.THIRD_BRANCH_PARKS:
        assert len(why) > 40 and why.strip() == why, park
    for name in ("CONTROL", "READING", "BOUNDARY"):
        assert any(name in why for _p, why in mp.THIRD_BRANCH_PARKS), name


def test_the_mirror_helper_is_the_one_comparison_and_nothing_else():
    """`_mirror`'s `tight` is the whole difference between the two surviving candidates.

    Asserted directly, because the two differ at exactly one pixel per park and a helper that
    ignored the flag would still pass every reading except the boundary's.
    """
    size = (216, 1194)
    for item, _at in CLICKED_THIRD_BRANCH.values():
        loose = mp._mirror(item, size, CLICKED_MONITOR, False)
        tight = mp._mirror(item, size, CLICKED_MONITOR, True)
        assert loose in (item[2], item[0] - size[0])
        assert tight in (item[2], item[0] - size[0])
        if item[2] + size[0] == CLICKED_MONITOR[2]:
            assert loose == item[2] and tight == item[0] - size[0], item
        else:
            assert loose == tight, item
    assert mp._mirror((0, 0, 10, 19), (5000, 1194), CLICKED_MONITOR, False) == 0, \
        "with neither side fitting the clamp is what is left"
