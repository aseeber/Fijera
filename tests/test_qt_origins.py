"""RED ON PURPOSE, and [#201](https://github.com/aseeber/PyFiji/issues/201) is why.

`test_the_reading_expires_loudly_if_the_tree_or_the_monitor_has_moved` fails on the team
install as of [#170](https://github.com/aseeber/PyFiji/issues/170) — and it fails by doing
exactly what it is named for. Four rows arrived with a jar on 2026-08-01, so there is a new
reading for `Plugins > smFRET` and every Plugins submenu below it shifted 26 px. Re-taking
the reading holds the desktop lock; #201 owns it.

Where Qt actually put a shown menu, held to `_windows_origin`'s answer (#115).

**The hop nothing had read.** `fiji_menubar.dropdown_origin` and `submenu_origin` are measured
against Windows — 852 submenu origins and two dozen drop-downs of it (#111, #112, #114) — and
`pyfiji.ui.menu.Ij1Menu` applies them in `showEvent`. `tests/test_menu_popup_vs_fiji.py` holds
that wiring to the same rules **without showing anything**, because `_windows_origin` is
deliberately a function of widget state alone. So the rule was measured against Windows and
the wiring against the rule, and until this file nothing had asked a *shown* window where it
ended up.

**What was already guarded, and what exactly was not.** `test_menu_popup_vs_fiji.py`'s
`_show_unmapped` sets `Qt::WA_DontShowOnScreen` and calls `show()`, so the real `showEvent`
runs and its assertions do catch a `move()` that stopped happening — the wiring is not what
was unread. But that attribute means **no platform window is created**, so nothing the
platform plugin or Windows does to the geometry afterwards is observable there, and that is
precisely the hop: `QWidgetPrivate::show_helper` calls `show_sys()` *after* the show event, and
whether the move survives it was a reading of `qwidget.cpp`. This file's reference is of
windows that were really mapped.

**The seam is an instrument plus a committed reference, and not a test that shows menus.**
`conftest.py` is explicit that the suite runs on the native platform and that *"nothing is
shown … so no window appears and the suite stays quiet"*; a shown `QMenu` also takes a mouse
grab. `tools/qt_origins.py --sweep` spends that, once, deliberately, on 609 popups over seven
parks; everything here re-derives the rule from each row's own recorded state, so the suite
stays quiet and the assertions are still about Qt. `--check` re-takes the whole round AFK in
one command with no Fiji and no `IJ_Prefs.txt` in reach, which is what keeps the reference
alive (measuring.md's #110 rule) rather than making it a log.

**What the round found, in one line: every one of the 609 shown popups landed exactly where
the rule said** — and 441 of them at a pixel Qt did not want, which is the part that makes it
evidence. The rest is which arms can witness that and which cannot.
"""
import collections
import csv
import io
import pathlib
import sys

import pytest

from pyfiji import fiji_menubar as fm
from pyfiji.ij1 import prefs

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import qt_origins as qo

FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")

#: The reference's own shape, asserted rather than assumed — a file that has quietly lost a
#: park or a column still reports every cell agreeing (measuring.md's rule from #86).
READINGS = 609
PARKS = 7
SUBJECTS = 86           # 8 drop-downs + 79 submenus, less those no park could open: none


def reference():
    with open(pathlib.Path(qo.ROWS), encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def environment():
    with open(pathlib.Path(qo.ENV), encoding="utf-8", newline="") as handle:
        return {r["key"]: r["value"] for r in csv.DictReader(handle, delimiter="\t")}


def rule_for(row):
    """The rule's answer, re-derived from this row's own recorded state.

    Nothing here reads `rule_x`/`rule_y`: the point is that the state the popup was shown in
    is *in the row*, so the two rules can be re-run against it with no Qt and no window. That
    is what makes the committed file evidence rather than a log of what the tool believed.
    """
    item = tuple(int(row[f"item_{k}"]) for k in "ltrb")
    screen = tuple(int(row[f"mon_{k}"]) for k in "ltrb")
    size = (int(row["w"]), int(row["h"]))
    if row["surface"] == "dropdown":
        return fm.dropdown_origin(item, size, screen)
    parent = tuple(int(row[f"parent_{k}"]) for k in "ltrb")
    return fm.submenu_origin(parent, item, size, screen)


def cells(rows):
    return collections.Counter((r["surface"], r["x_arm"], r["y_arm"]) for r in rows)


def of_arm(rows, surface, x_arm, y_arm):
    return [r for r in rows
            if (r["surface"], r["x_arm"], r["y_arm"]) == (surface, x_arm, y_arm)]


# ===========================================================================
# 1. The hop itself — what the round bought
# ===========================================================================

def test_every_shown_popup_landed_where_the_rule_said_and_windows_is_the_witness():
    """All 609, against **`GetWindowRect`** and not against Qt's opinion of its own geometry.

    The reading that closes #115. For each popup the rule is re-derived from the row's state
    and compared with where Windows had the window after the show — so what is asserted is
    that `Ij1Menu.showEvent`'s `move()` survives `QWidgetPrivate::show_helper` calling
    `show_sys()` afterwards, which the module docstring in `ui/menu.py` had until now inferred
    from `qwidget.cpp` rather than measured.

    Two witnesses, and both are here: `qt_l/qt_t` is Qt's `geometry()` after the fact and
    `win_l/win_t` is Windows'. They agree on every one of the 609, which is also what says the
    two coordinate spaces coincide for these readings — a per-monitor DPI difference would
    show up here first, and the sweep stays on the 100% primary for exactly that reason.
    """
    rows = reference()
    assert len(rows) == READINGS
    for row in rows:
        expected = rule_for(row)
        assert row["rule_x"] != "-", f"{row['path']} declined: not this test's subject"
        assert (int(row["rule_x"]), int(row["rule_y"])) == expected, row["path"]
        assert (int(row["win_l"]), int(row["win_t"])) == expected, \
            f"{row['path']} at park {row['park_x']},{row['park_y']}"
        assert (int(row["qt_l"]), int(row["qt_t"])) == expected, \
            f"{row['path']}: Qt and Windows disagree about where this window is"


def test_no_reading_landed_on_qts_answer_and_none_moved_after_the_show():
    """The three failure modes that would have been the finding, all at zero.

    `ours-overridden` is Qt re-clamping the move; `elsewhere` is the window ending up at none
    of the three positions; and `settled` is the window moving *after* the show event, which
    one reading per popup could not have seen — `_read` takes two and records whether the
    second agreed. A round with all three at zero is what licenses `showEvent` as the hook.
    """
    rows = reference()
    tally = collections.Counter(r["verdict"] for r in rows)
    assert tally["ours-overridden"] == 0
    assert tally["elsewhere"] == 0
    assert tally["rule-declined"] == 0, "no popup in this tree left Qt's answer standing"
    assert [r["path"] for r in rows if r["settled"] != "yes"] == []
    assert tally["ours-stood"] == 441 and tally["ambiguous"] == 168
    assert sum(tally.values()) == READINGS


def test_the_move_is_worth_one_pixel_on_every_drop_down_and_every_ordinary_submenu():
    """The two divergences `ui/menu.py` names from Qt's source, now measured on shown windows.

    A `QMenuBar` action rect is the full 20 px `FOOTPRINT_H` where Windows hangs a drop-down
    off the 19 px `BAND_HEIGHT`, so **Qt lands one pixel low on every drop-down** — 53 of the
    56 here, the other three being the third branch where Qt pins to the monitor's bottom as
    we do. And `PM_SubMenuOverlap` wants `1 - POPUP_CLIENT_INSET`, so **Qt is one pixel out
    horizontally on an ordinary submenu** — 374 of the 375 in the `right` arm, the exception
    being the boundary specimen its own test covers.

    Small, and the reason to assert it is that these are the readings that make the other 609
    mean anything: a toolkit that agreed everywhere would leave the whole round unable to
    tell a move that happened from a move that was never needed.
    """
    rows = reference()
    drops = [r for r in rows if r["surface"] == "dropdown"]
    assert len(drops) == 8 * PARKS == 56
    assert collections.Counter(int(r["dy"]) for r in drops) == {-1: 53, 0: 3}
    assert {int(r["dx"]) for r in drops} == {0}, "Qt agrees on a drop-down's x, always"

    right = [r for r in rows if r["surface"] == "submenu" and r["x_arm"] == "right"]
    assert len(right) == 375
    assert collections.Counter(int(r["dx"]) for r in right) == {-1: 374, 369: 1}


# ===========================================================================
# 2. The three arms the ticket named
# ===========================================================================

def test_the_flip_left_and_up_corner_is_where_qt_is_hundreds_of_pixels_out():
    """`submenu_origin`'s double mirror, and the strongest reading in the round.

    Both axes fall back at once: no room to the right, so the submenu's window right takes the
    parent's client left, and no room below, so its client bottom takes the parent item's
    bottom. Qt mirrors to the same pixel horizontally and then goes to the bottom of the
    **screen** where Windows goes to the bottom of the **item** — so ours and Qt's differ by
    26 to 603 px on y, and all thirteen windows landed on ours.

    **Nine distinct submenus over three parks**, which is what makes it the branch's behaviour
    rather than one popup's (#108's second-specimen rule). Nothing in a tree at its default
    position reaches this cell, which is why #112 had to move Fiji's frame for the Windows
    half; here the frame is our own process's and `win.move` is the whole instrument.
    """
    rows = of_arm(reference(), "submenu", "flip-left", "up")
    assert len(rows) == 13
    assert len({r["path"] for r in rows}) == 9
    assert len({(r["park_x"], r["park_y"]) for r in rows}) >= 3
    assert {int(r["dx"]) for r in rows} == {0}, "the horizontal mirror is Qt's answer too"
    assert max(int(r["dy"]) for r in rows) == -26
    assert min(int(r["dy"]) for r in rows) == -603
    for row in rows:
        assert row["verdict"] == "ours-stood"
        assert (int(row["win_l"]), int(row["win_t"])) == rule_for(row)


def test_the_flip_left_and_monitor_bottom_corner_cannot_witness_the_move_at_all():
    """The second arm the ticket named, and the honest answer is that it evidences nothing.

    `submenu_origin`'s docstring already suspected it: the monitor-bottom clamp was *"correct
    by accident, because Qt's own answer happens to be the same pixel"*. That was a reading of
    `qmenu.cpp`; this is six shown windows saying it, over **four distinct submenus** so it is
    the branch's property and not one menu's. `dx` and `dy` are zero on every one, so the
    landing is compatible with the move happening and with `showEvent` doing nothing at all.

    Asserted rather than counted as coverage, which is the whole point of `verdict`'s
    `ambiguous`: CONTEXT.md's seventy-first caution — *a witness that cannot distinguish two
    answers is silent rather than wrong* — met on the Qt side instead of the Windows side.
    """
    rows = of_arm(reference(), "submenu", "flip-left", "monitor-bottom")
    assert len(rows) == 6
    assert len({r["path"] for r in rows}) == 4
    assert {(int(r["dx"]), int(r["dy"])) for r in rows} == {(0, 0)}
    assert {r["verdict"] for r in rows} == {"ambiguous"}
    for row in rows:
        assert (int(row["win_l"]), int(row["win_t"])) == rule_for(row)


def test_the_third_branchs_mirror_is_qts_answer_too_and_that_retires_the_worry():
    """`dropdown_origin`'s third branch as #114 corrected it — where Qt does the same thing.

    #114 spent a HITL Fiji launch showing that a clicked drop-down with nowhere above or below
    **mirrors** about its bar item rather than clamping to the monitor: `2097` and not the
    `2344` a clamp gives. Three shown drop-downs here, over **two distinct menus** (`Plugins`
    at 216x1194 and `Analyze` at 190x778), land on that same rule — and Qt wanted the identical
    pixel on both axes, so this is the one arm of the three where PyFiji cannot be wrong
    whatever `showEvent` does.

    That is worth having as an assertion rather than a shrug, because the ticket raised this
    arm as a risk and the reading is that it is not one. The rule still earns its place: it is
    one expression serving three branches and the other two are measured against Windows at
    both ends.
    """
    rows = of_arm(reference(), "dropdown", "mirror-left", "monitor-bottom")
    assert len(rows) == 3
    assert {r["path"] for r in rows} == {"Plugins", "Analyze"}
    assert {(int(r["dx"]), int(r["dy"])) for r in rows} == {(0, 0)}
    assert {r["verdict"] for r in rows} == {"ambiguous"}
    for row in rows:
        item = tuple(int(row[f"item_{k}"]) for k in "ltrb")
        # The mirror and not the clamp, restated from the row so a reader can see which:
        # window left = the item's left less the width, where a clamp would give
        # `screen right - width`.
        assert int(row["win_l"]) == item[0] - int(row["w"])
        assert int(row["win_l"]) != int(row["mon_r"]) - int(row["w"])


def test_the_horizontal_boundary_is_369_px_wide_and_pyfiji_takes_windows_side():
    """One submenu whose right edge lands **exactly** on the monitor's, and it is not academic.

    `submenu_origin`'s `x + width > screen[2]` was settled against `>=` by eight Fiji submenus
    whose right edge lands on 2560 and which Windows left where the main rule put them. This
    is that boundary seen from the other side: `Image ▸ Video Editing` at park (2112, 616) is
    151 px wide with its parent item's right at 2412, so the main rule puts it at 2409 and its
    right edge on 2560 — and **Qt mirrors it, to 2040**. 369 px apart, on the pixel where the
    comparison could have gone either way.

    So the strictness of that `>` is worth 369 px of fidelity in PyFiji, and a `>=` there
    would not be a subtle change: it would make PyFiji agree with Qt and disagree with Windows
    by more than two popup widths. The eight Fiji specimens said which way Windows goes; this
    one says what it costs to get it wrong.
    """
    rows = [r for r in reference() if int(r["dx"]) not in (0, -1)]
    assert len(rows) == 1
    row, = rows
    assert row["path"] == "Image > Video Editing"
    assert (row["x_arm"], row["y_arm"]) == ("right", "down")
    assert int(row["dx"]) == 369
    assert int(row["item_r"]) - fm.POPUP_CLIENT_INSET + int(row["w"]) == int(row["mon_r"]), \
        "the specimen is only a boundary while its right edge lands on the monitor's"
    assert (int(row["win_l"]), int(row["win_t"])) == rule_for(row) == (2409, 1144)
    assert int(row["qt_x"]) == 2040


# ===========================================================================
# 3. The reference's own shape, and the classifier that censuses it
# ===========================================================================

def test_the_reference_is_609_readings_over_seven_parks_with_the_park_per_row():
    """Shape first: a file that has lost a park still reports every cell agreeing.

    The park is a **column of every row** and not a header, because it is the ambient state the
    row was read at — measuring.md's rule from #36, where two dialog rows could not be
    re-derived because the frame's position was neither. Here it is what lets a later session
    re-solve a park and see whether it is still the one the tool would pick.
    """
    rows, env = reference(), environment()
    assert len(rows) == READINGS == int(env["readings"])
    assert len({(r["park_x"], r["park_y"]) for r in rows}) == PARKS
    assert len({r["path"] for r in rows}) == SUBJECTS
    assert (int(env["dropdowns"]), int(env["submenus"])) == (8, 79)
    assert set(rows[0]) == set(qo.COLUMNS)
    # Every park visited the whole tree, so a park with fewer readings than another is a
    # popup that would not open -- which the round prints and this would otherwise hide.
    per_park = collections.Counter((r["park_x"], r["park_y"]) for r in rows)
    assert set(per_park.values()) == {87}, per_park
    assert env["scroll_clamp"].startswith("unexercised"), \
        "a taller popup would put scrolled_popup_height in this round and needs saying"


def test_the_arm_census_covers_ten_cells_and_names_the_three_that_were_unread():
    """Which branches this round reached, per surface, by the formula that produced the pixel.

    Read off the rule's **answer** and never its conditions, so a `>` loosened to `>=` moves
    the census instead of leaving it agreeing with the code it audits — `menutree.origin_arms`
    for submenus, and `qt_origins.dropdown_arms`, which is new here because `dropdown_origin`'s
    origins were asserted value for value in #108 and #114 but never censused.
    """
    got = cells(reference())
    assert dict(got) == {
        ("dropdown", "item-left", "below"): 46,
        ("dropdown", "clamp-right", "below"): 7,
        ("dropdown", "mirror-left", "monitor-bottom"): 3,
        ("submenu", "right", "down"): 287,
        ("submenu", "right", "ambiguous"): 68,
        ("submenu", "right", "monitor-bottom"): 18,
        ("submenu", "right", "up"): 2,
        ("submenu", "flip-left", "down"): 141,
        ("submenu", "flip-left", "ambiguous"): 18,
        ("submenu", "flip-left", "up"): 13,
        ("submenu", "flip-left", "monitor-bottom"): 6,
    }
    # The three the ticket named, and none of them is reachable at the control park.
    for cell in (("submenu", "flip-left", "up"), ("submenu", "flip-left", "monitor-bottom"),
                 ("dropdown", "mirror-left", "monitor-bottom")):
        assert got[cell] >= 3
        assert "control" not in {r["why"] for r in of_arm(reference(), *cell)}


def test_an_arm_is_named_only_when_one_formula_gives_that_pixel():
    """`dropdown_arms`, driven as a function: coincidence is `ambiguous` and not the first hit.

    A bar item at the monitor's left edge makes `item-left` and `clamp-left` the same pixel,
    and a drop-down whose slid position happens to land on `screen right - width` makes
    `slid-right` and `clamp-right` agree. Taking the first match would count either as a
    specimen for a branch it cannot evidence.
    """
    screen = (0, 0, 2560, 1440)
    # Ordinary: hangs below its item, at the item's left, and nothing else gives those pixels.
    assert qo.dropdown_arms((100, 31, 160, 50), (200, 400), screen) == ("item-left", "below")
    # At the monitor's left edge `item-left` and `clamp-left` are one pixel.
    assert qo.dropdown_arms((0, 31, 60, 50), (200, 400), screen) == ("ambiguous", "below")
    # Fits neither way, and the slide overruns: the mirror, which is #114's arm.
    assert qo.dropdown_arms((2288, 231, 2350, 250), (216, 1194), screen) \
        == ("mirror-left", "monitor-bottom")
    # A popup exactly as tall as the room below its item cannot tell `below` from anything
    # that also lands there -- here the monitor's bottom.
    assert qo.dropdown_arms((100, 31, 160, 50), (200, 1390), screen)[1] == "ambiguous"


def test_the_tool_and_this_file_agree_over_the_committed_reference():
    """`--report` re-derives the same rules; a disagreement means one of the two is wrong.

    Cheap, and it is the only thing that holds the *tool's* arithmetic to the reference — the
    tests above deliberately re-implement the comparison rather than call it, so this is what
    stops the two drifting apart in silence.
    """
    out = io.StringIO()
    assert qo.report(out=out) is True
    assert "0 findings" in out.getvalue()
    assert "441 of them where the window landed on our answer" in out.getvalue()


def test_findings_fires_every_diff_clause_offline():
    """Pure offline seam for `--check`: one fault per tagged clause, zero findings on identity."""
    rows = reference()[:2]
    old = {(r["why"], r["key"]): dict(r) for r in rows}

    assert qo.findings(rows, old) == []

    missed_out = qo.findings(rows, old, missed=["popup did not open"])
    assert [m.split(":", 1)[0] for m in missed_out] == ["missed"]
    assert "popup did not open" in missed_out[0]

    extra = dict(rows[0], key="extra/key", path="Plugins > Synthetic")
    new_out = qo.findings([*rows, extra], old)
    assert [m.split(":", 1)[0] for m in new_out] == ["new-reading"]
    assert "Plugins > Synthetic" in new_out[0]

    mutated = [dict(rows[0], win_l=str(int(rows[0]["win_l"]) + 5)), rows[1]]
    changed_out = qo.findings(mutated, old)
    assert [m.split(":", 1)[0] for m in changed_out] == ["changed"]
    assert "win_l" in changed_out[0]

    gone_out = qo.findings(rows[:1], old)
    assert [m.split(":", 1)[0] for m in gone_out] == ["gone"]
    assert rows[1]["key"] in gone_out[0]


# ===========================================================================
# 4. The half the quiet suite can still hold: that the move happens at all
# ===========================================================================

def test_show_event_moves_the_popup_off_a_sentinel_and_onto_the_rules_answer(app, real_fonts):
    """`showEvent` really calls `move`, asserted with **nothing on screen** (#115).

    The division of labour this ticket settled: the committed reference is of *mapped* windows
    and answers what Windows and the platform plugin do afterwards, which no unmapped show can
    see. Whether the hook fires at all is a different claim and belongs here, where it costs
    nothing — `Qt::WA_DontShowOnScreen` runs the real `showEvent` and creates no window.

    **Parked at a sentinel first**, which is what makes it an assertion rather than a
    tautology: `_windows_origin` is a function of widget state and not of the menu's own
    position, so comparing `pos()` with it after a `move()` that never happened would pass on
    whatever Qt left there. measuring.md's rule from `GUI.center` — park at a sentinel, or an
    early return is indistinguishable from a legitimate answer.

    A mutation pass found this worth adding: deleting the `move()` in `showEvent` was caught by
    exactly one test in the whole suite, and that one is about a *clamped* 70-row popup, so the
    ordinary path had no direct guard at all.
    """
    from PySide6.QtCore import Qt

    from pyfiji.ui.fonts import ij_font
    from pyfiji.ui.menu import Ij1Menu
    sentinel = (7, 9)

    parent = Ij1Menu("Image")
    parent.setFont(ij_font(15))
    for label in ("8-bit", "16-bit", "32-bit", "Adjust"):
        parent.addAction(label)
    parent.resize(parent.sizeHint())
    parent.move(600, 400)
    child = Ij1Menu("Adjust", parent_menu=parent)
    child.setFont(ij_font(15))
    for label in ("Brightness/Contrast...", "Threshold...", "Color Balance..."):
        child.addAction(label)
    parent.addMenu(child)
    child.resize(child.sizeHint())
    child.move(*sentinel)

    expected = child._windows_origin()
    assert expected is not None and expected != sentinel, \
        "the sentinel has to be somewhere the rule would never answer"
    child.setAttribute(Qt.WA_DontShowOnScreen, True)
    child.show()
    try:
        assert (child.pos().x(), child.pos().y()) == expected
        # And the rule is still the same answer after the show, which is what lets the
        # instrument call it late: it reads sizes and the parent's geometry, never its own
        # position, so a hook that moved the popup cannot change what the rule says.
        assert child._windows_origin() == expected
    finally:
        child.hide()


# ===========================================================================
# 5. The expiry — one test whose whole job is to say the reading has moved
# ===========================================================================

def test_the_reading_expires_loudly_if_the_tree_or_the_monitor_has_moved(app, real_fonts):
    """Granted to named subjects, unspendable while the values agree, remedy in the message.

    Every park in the reference was solved from the sizes of one popup, so a plugin jar that
    changes that popup's height moves the arm it lands in — and the failure would read as
    PyFiji putting a window in the wrong place. #110 met exactly that with `File ▸ Open
    Recent`'s width and spent five tests on it before the real cause was found, which is why
    measuring.md prescribes this shape.

    It costs nothing to answer, because re-taking the round is one AFK command with no Fiji in
    it: `python tools/qt_origins.py --sweep --ijpath C:/Utility/Fiji.app`.
    """
    if not FIJI_APP.exists():
        pytest.skip(f"no install at {FIJI_APP}: the tree's rows come off it")
    from PySide6.QtGui import QGuiApplication

    from pyfiji.ui.main_window import MainWindow
    env = environment()
    remedy = ("re-take it: python tools/qt_origins.py --sweep "
              f"--ijpath {FIJI_APP.as_posix()}")

    geometry = QGuiApplication.primaryScreen().geometry()
    assert f"0,0,{geometry.width()},{geometry.height()}" == env["primary_monitor"], \
        f"this monitor is not the one the round was taken on -- {remedy}"

    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    win = MainWindow()
    try:
        subjects = {s["key"]: s for s in qo.tree_model(win)}
        assert len(subjects) == int(env["dropdowns"]) + int(env["submenus"]), remedy
        named = {k: v for k, v in env.items() if k.startswith("solved_on:")}
        assert len(named) == PARKS - 1, "one park per solved arm, plus the control"
        for label, value in named.items():
            path, _, size = value.rpartition(" at ")
            path, key = path.rsplit(" (", 1)
            subject = subjects.get(key.rstrip(")"))
            assert subject is not None, f"{label}: {key} is not in this tree -- {remedy}"
            assert subject["path"] == path, f"{label}: {key} is now {subject['path']}"
            assert f"{subject['size'][0]}x{subject['size'][1]}" == size, \
                f"{label}: {path} is now {subject['size']} and was {size} -- {remedy}"
    finally:
        prefs.reset()
