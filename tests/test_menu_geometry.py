"""Fiji's own drop-down and submenu geometry, and PyFiji held to it ([#73]).

[#73]: https://github.com/aseeber/PyFiji/issues/73

`menus.py` used to say *"the shortcuts here are incomplete, so no drop-down's width is a
measurement"*. The shortcut table is complete now, so these are the assertions that remove
the excuse: `docs/wayfinder/menu-geometry.tsv` is what **Windows granted** for 111 of Fiji's
115 popups, read off the live `HMENU` through `GetMenuItemRect`, and the rules in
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
"""
from __future__ import annotations

import csv
import io
import pathlib
import sys

import pytest

from pyfiji import fiji_menubar as fm

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import menupopup as mp                                            # noqa: E402
import menutree as mt                                              # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")

#: What one pass of eight clicks reached, and what it did not. 111 + 4 = 115, and the four
#: are `Plugins ▸ Multiview Reconstruction ▸ Batch Processing` plus its three descendants —
#: one popup closed between being found and being read, and its children were therefore
#: never attempted. Recorded rather than absent, which is the point of the number being here.
POPUPS_EXPECTED = 115
POPUPS_MEASURED = 111
POPUPS_UNREACHED = 4
UNREACHED_ROOT = "Plugins > Multiview Reconstruction > Batch Processing"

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
PLUGINS_DROPDOWN_AT = (1886, 246)
PLUGINS_DROPDOWN_SIZE = (216, 1194)
#: How far right of the item's left edge it landed. Still named, because the rule's other two
#: branches use the left edge and this is the difference between them.
PLUGINS_RULE_OFFSET = 62


def _reference(tree=None):
    return mt.read_reference(REPO / mt.GEOMETRY, REPO / mt.ROWS, tree=tree)


def _bar():
    """`docs/wayfinder/menu-geometry-bar.tsv`, split into its two kinds of row."""
    rows = list(csv.DictReader(io.open(REPO / mt.BAR, encoding="utf-8"), delimiter="\t"))
    ambient = {r["kind"]: tuple(int(r[k]) for k in ("left", "top", "right", "bottom"))
               for r in rows if r["kind"] in ("frame", "client", "monitor")}
    items = [tuple(int(r[k]) for k in ("left", "top", "right", "bottom"))
             for r in rows if r["kind"] == "bar"]
    rounds = [dict(which=r["which"], how=r["how"],
                   at=tuple(int(r[k]) for k in ("left", "top", "right", "bottom")))
              for r in rows if r["kind"] == "round"]
    return ambient, items, rounds


def _sweep():
    """`docs/wayfinder/menupopup-dropdown-sweep.tsv`, one dict per case (#108)."""
    rows = list(csv.DictReader(io.open(REPO / mp.DROPDOWN_SWEEP_TSV, encoding="utf-8"),
                               delimiter="\t"))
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
    assert fiji["size"][1] == PLUGINS_DROPDOWN_SIZE[1] == 1194
    assert fiji["monitor"] == (0, 0, 2560, 1440)
    assert fiji["rule"] == PLUGINS_DROPDOWN_AT, "so the rule wanted Fiji's answer"
    assert fiji["at"] == (PLUGINS_ITEM[0], PLUGINS_DROPDOWN_AT[1]), "and Windows did not"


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
    assert excluded["at"][0] == PLUGINS_ITEM[2] == PLUGINS_DROPDOWN_AT[0], "Fiji's x"
    assert control["at"][0] == PLUGINS_ITEM[0], "and without the rect, the left edge"
    assert excluded["at"][0] - control["at"][0] == PLUGINS_RULE_OFFSET

    # Not the y: both TrackPopupMenuEx rows stop short of the monitor's bottom.
    assert excluded["at"][1] == control["at"][1]
    assert excluded["at"][1] + excluded["size"][1] < excluded["monitor"][3]
    assert PLUGINS_DROPDOWN_AT[1] - excluded["at"][1] == 48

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
    """
    tree, paths = _tree_with_install()
    predicted = mt.predict(tree, screen_height=1440)
    popups, _rows, _unreached = _reference(tree)
    checked = 0
    for index_path, row in popups.items():
        assert index_path in predicted, f"{row['path']} was measured and not predicted"
        client_w, win_h, _n, _scrolled = predicted[index_path]
        assert (int(row["client_w"]), int(row["win_h"])) == (client_w, win_h), row["path"]
        checked += 1
    assert checked == POPUPS_MEASURED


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
    _ambient, _items, _rounds = _bar()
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
    ambient, items, _rounds = _bar()
    assert tuple(r[2] - r[0] for r in items) == fm.ITEM_WIDTHS
    assert {r[3] - r[1] for r in items} == {fm.BAND_HEIGHT}
    assert items[0][0] == ambient["frame"][0] + 8, "first item at the client's left"
    assert all(a[2] == b[0] for a, b in zip(items, items[1:])), "the items abut"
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
    ambient, items, rounds = _bar()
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
    ambient, items, rounds = _bar()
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
    assert all(r["how"] == "shape" for r in rounds), "not by the rule under test"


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
    assert mt.bar_shape(tree["5"]) == (47, (7, 40))
    assert int(popups["5"]["rows"]) == 47
    measured = (len(rows["5"]),
                tuple(int(r["idx"]) for r in rows["5"] if r["kind"] == "separator"))
    assert measured == (47, (7, 40))

    bare, _bare_paths = mt.flatten(mt.nested_inventory(REPO / mt.INVENTORY))
    assert mt.bar_shape(bare["5"]) == (47, (7, 40)), "the committed inventory, unspliced"
    # `installJarPlugin`'s sorted arm is what puts it here, between `Transform` and
    # `Utilities` — which is precisely what the separator moving 39 → 40 witnessed.
    assert [(kind, label) for _i, kind, label, _a in bare["5"][35:38]] == [
        ("submenu", "Transform"), ("item", "TurboReg "), ("submenu", "Utilities")]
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
    _win, mine, mine_paths = mt.pyfiji_popups()
    ref_paths = {k: popups[k]["path"] for k in popups}
    matched, unmatched = mt.match_popups(ref_paths, mine_paths)
    assert unmatched == [], "every measured popup exists in PyFiji's tree"

    width_bad, row_bad = set(), set()
    for index_path, ref in popups.items():
        menu = mine[matched[index_path]]
        ours = [r for r in (menu.actionGeometry(a) for a in menu.actions())
                if not r.isEmpty()]
        if {r.width() for r in ours} != {int(ref["client_w"])}:
            width_bad.add(ref["path"])
        theirs = rows[index_path]
        if len(theirs) != len(ours):
            row_bad.add(ref["path"])
            continue
        for r, q in zip(theirs, ours):
            assert (int(r["w"]), int(r["h"])) == (q.width(), q.height()), ref["path"]
    assert row_bad == set(MISSING_ROWS)
    assert width_bad == NARROWED_BY_A_MISSING_ROW
    assert len(popups) - len(row_bad) == POPUPS_MEASURED - len(MISSING_ROWS) == 111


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

    tree, paths = _tree_with_install()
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
    """
    tree, paths = _tree_with_install()
    popups, _rows, unreached = _reference(tree)
    assert len(popups) == POPUPS_MEASURED
    assert len(unreached) == POPUPS_UNREACHED
    assert len(popups) + len(unreached) == POPUPS_EXPECTED == len(tree)
    named = {paths[k] for k in unreached}
    assert named == {UNREACHED_ROOT} | {f"{UNREACHED_ROOT} > Resave",
                                        f"{UNREACHED_ROOT} > Tools",
                                        f"{UNREACHED_ROOT} > Tools > Cluster"}
    assert all(v["join"].startswith("NOT REACHED") for v in unreached.values())


def test_the_reference_carries_the_ambient_state_every_row_was_measured_against():
    """The frame, the monitor and the bar rects — without which no origin re-derives.

    measuring.md's rule that ambient state belongs to the asset and not to a header. Every
    drop-down origin in this reference is a claim *relative to* the bar's position, and #36's
    dialog rows are the cautionary case: they recorded neither the frame nor its monitor, so
    they could not be re-derived from anything on disk.

    Each round also records **how** the clicked menu was identified, because `shape`, `rule`
    and `nearest-edge` are three different strengths of claim and the middle one is circular.
    """
    ambient, items, rounds = _bar()
    assert set(ambient) == {"frame", "client", "monitor"}
    assert len(items) == len(mt.BAR_LABELS) == 8
    assert len(rounds) == 8
    assert sorted(r["which"] for r in rounds) == sorted(mt.BAR_LABELS)
    assert {r["how"] for r in rounds} == {"shape"}
    assert all(ambient["monitor"][0] <= r["at"][0] < ambient["monitor"][2]
               for r in rounds)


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
    rows = list(csv.DictReader(io.open(REPO / mp.DROPDOWN_DRIVE_TSV, encoding="utf-8"),
                               delimiter="\t"))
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
    assert all(a["popup"] != b["popup"] for a, b in zip(launched, launched[1:]))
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
    assert plugins and all(r["size"] == PLUGINS_DROPDOWN_SIZE for r in plugins)
    assert all(r["item"][0] == PLUGINS_ITEM[0] and r["item"][2] == PLUGINS_ITEM[2]
               for r in plugins)
    assert all(r["popup"][:2] == (PLUGINS_ITEM[0], PLUGINS_DROPDOWN_AT[1])
               for r in plugins)
    assert PLUGINS_DROPDOWN_AT[0] - PLUGINS_ITEM[0] == PLUGINS_RULE_OFFSET == 62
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
