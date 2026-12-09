"""Where a `GenericDialog` lands, against Fiji's own answers (#42).

Every coordinate here comes out of a committed TSV. Three references, written by two
tickets and each answering something the others cannot:

  * `dialogpos-center.tsv` (#42) — 40 sizes pushed through `GUI.center` itself, with an
    unshown `Frame` as the subject. This is the file that separates `/4` from a top
    bias, a `/2` and a `/3`, and the only one that reaches the two `Math.max(0, …)`
    clamps and the `width == 0` early return, because no ij1 command opens a window
    bigger than the screen or narrower than one pixel.
  * `dialogpos-shown.tsv` (#42) — five real dialogs measured *as shown*, which is the
    half the sweep cannot settle: that `showDialog` really feeds the rule its packed
    frame size and nothing moves the window afterwards.
  * `stackwin-geometry.tsv` (#36) — the ZProjection dialog at `1149,301`, measured in a
    different launch by a different script. Checked against the newer file rather than
    superseded by it, because two launches agreeing is evidence one cannot be.

**Nothing here shows a window.** `gui.center` is arithmetic, and the Qt half needs only
`create()` — the native window without the mapping — which is what lets the 3 px
residual be a measurement rather than a claim.
"""
from __future__ import annotations

import pathlib

import pytest

from pyfiji.ij1 import generic_dialog, gui

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"


def rows(name):
    """One reference TSV as a list of dicts, keyed by its own header."""
    lines = (WAYFINDER / name).read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    return [dict(zip(header, line.split("\t"), strict=False)) for line in lines[1:]]


def parse_rect(text):
    """`"0,0 2560x1392"` — the reference's own spelling — as `(x, y, w, h)`."""
    origin, size = text.split(" ")
    x, y = (int(v) for v in origin.split(","))
    w, h = (int(v) for v in size.split("x"))
    return x, y, w, h


def env(case, what):
    for row in rows("dialogpos-env.tsv"):
        if row["case"] == case and row["what"] == what:
            return row["value"]
    raise KeyError((case, what))


def quirk(what):
    for row in rows("dialogpos-quirks.tsv"):
        if row["what"] == what:
            return row["result"]
    raise KeyError(what)


SWEEP = rows("dialogpos-center.tsv")
SHOWN = rows("dialogpos-shown.tsv")


def ident(row):
    return f"{row['case']}-{row['got_w']}x{row['got_h']}"


# ---------------------------------------------------------------- the arithmetic
@pytest.mark.parametrize("row", SWEEP, ids=[ident(r) for r in SWEEP])
def test_center_reproduces_every_measured_size(row):
    """All 40 rows, including the ones no dialog can produce.

    `got_w`/`got_h` rather than `set_w`/`set_h`: the script recorded what AWT kept
    after `setSize`, and a row where those differ would be measuring the toolkit's
    clamping rather than the rule. They agree everywhere here, which is itself worth
    having recorded.
    """
    size = (int(row["got_w"]), int(row["got_h"]))
    got = gui.center(size, parse_rect(row["bounds"]))
    if row["pred_x"] == "<no move>":
        assert got is None
    else:
        assert got == (int(row["x"]), int(row["y"]))


def test_the_sweep_covers_forty_rows_and_fiji_agreed_with_all_of_them():
    """The reference's own verdict column, asserted.

    Without this, a file where every `agree` said `DIFFERS` would still pass the test
    above — it compares PyFiji against the *measured* coordinates, so a reference that
    disagreed with its own predictions would go unnoticed. The two checks are about
    different things: that one, that PyFiji reproduces Fiji; this one, that the
    reference is internally sound.
    """
    assert len(SWEEP) == 40
    assert {r["agree"] for r in SWEEP} == {"agrees", "agrees (early return, not moved)"}


def test_the_vertical_divisor_is_four_and_the_horizontal_one_is_two():
    """The finding, stated as the thing a single specimen could not have shown.

    #36 measured one dialog at `1149,301`. `1149` is the centre; `301` is a quarter.
    Any of `/4`, a fixed 301 px bias and `(H-h)/4.6` reproduce that one row — so the
    discriminating specimens are the extremes of the height sweep, where the three
    candidates are hundreds of pixels apart.
    """
    bounds = (0, 0, 2560, 1392)
    tall = gui.center((262, 1000), bounds)
    short = gui.center((262, 100), bounds)
    # A `/2` would give (1392-1000)//2 = 196 and (1392-100)//2 = 646.
    assert (tall[1], short[1]) == (98, 323)
    # And x really is halved, at both ends.
    assert tall[0] == short[0] == 1149


def test_a_zero_width_window_is_left_where_it_was():
    """`if (window.width == 0) return;` (`GUI.java:29-30`), and why `None` is the answer.

    The reference parked the probe at a sentinel `-9999,-8888` before every call, so a
    row that came back with the sentinel is a *measured* no-move rather than an
    inferred one. A transcription returning `(0, 0)` here would move a window ij1 does
    not touch, and on this desktop `(0, 0)` is a legitimate clamped position — so the
    two outcomes are indistinguishable by coordinate alone.
    """
    zero = [r for r in SWEEP if r["case"].startswith("zero")]
    assert len(zero) == 2
    for row in zero:
        assert (row["x"], row["y"]) == ("-9999", "-8888")
        assert gui.center((int(row["got_w"]), int(row["got_h"])),
                          parse_rect(row["bounds"])) is None
    # A zero *height* is not the guard: only width is tested.
    assert gui.center((262, 0), (0, 0, 2560, 1392)) == (1149, 348)


def test_both_clamps_hold_at_the_screen_origin():
    """`Math.max(0, …)` on each axis, from the three oversized rows."""
    by_case = {r["case"]: r for r in SWEEP}
    for case, expected in (("wider than screen", (0, 301)),
                           ("taller than screen", (1149, 0)),
                           ("bigger both ways", (0, 0))):
        row = by_case[case]
        assert (int(row["x"]), int(row["y"])) == expected
        assert gui.center((int(row["got_w"]), int(row["got_h"])),
                          parse_rect(row["bounds"])) == expected


def test_python_floor_division_agrees_with_java_truncation_because_of_the_clamp():
    """The one row where the two divisions genuinely differ, and why it does not matter.

    `262x1393` on a 1392-tall area gives `(1392-1393)/4`: Java truncates toward zero to
    `0`, Python floors to `-1`. Both then clamp to `0`, which is why `//` is safe in the
    transcription — and the row exists so that claim rests on a measurement instead of
    on the reasoning above it.
    """
    row = next(r for r in SWEEP if r["got_w"] == "262" and r["got_h"] == "1393")
    assert int(row["y"]) == 0
    assert (1392 - 1393) // 4 == -1                      # Python floors
    assert gui.center((262, 1393), (0, 0, 2560, 1392))[1] == 0


def test_the_x_term_has_a_specimen_and_the_y_term_does_not():
    """`bounds.x +` is measured; `bounds.y +` is carried on the source read alone.

    Both monitors sit at y=0 and the taskbar is at the bottom, so `shrinkByInsets`
    never lifts `bounds.y` off zero on this desktop — no launch of any script here can
    produce a specimen for that term. Recorded as a test rather than a comment so the
    limit is as visible as the evidence, and so a future desktop with a top taskbar
    turns it into a real assertion instead of quietly satisfying it.
    """
    assert env("screen0", "insets (top,left,bottom,right)") == "0,0,48,0"
    assert env("screen1", "insets (top,left,bottom,right)") == "0,0,48,0"
    assert {parse_rect(r["bounds"])[1] for r in SWEEP} == {0}
    # The x term, which does have one: the same dialog on the second monitor.
    on_display0 = next(r for r in SWEEP if r["case"] == "frame on \\Display0")
    assert parse_rect(on_display0["bounds"])[0] == 2560
    assert int(on_display0["x"]) == 3709
    assert gui.center((262, 187), (2560, 0, 2560, 1392)) == (3709, 301)


# ---------------------------------------------------------------- the shown dialogs
@pytest.mark.parametrize("row", SHOWN, ids=[r["case"] for r in SHOWN])
def test_every_real_dialog_lands_where_the_rule_says(row):
    """Five commands, five heights, on the click path.

    Heights 187, 435, 462, 225 and 425 — where #36 had 187 and 435 — so the click path
    is now its own sweep rather than two points that a wrong rule could pass through.
    """
    frame = (int(row["frame_w"]), int(row["frame_h"]))
    assert gui.center(frame, parse_rect(row["bounds"])) == (int(row["x"]), int(row["y"]))
    assert row["agree"] == "agrees"
    assert row["closed_by"] == "cancelled via Cancel button"


def test_the_two_dialogs_36_measured_came_back_the_same_in_a_second_launch():
    """`1149,301` and `987,239`, from a different script months of tickets apart.

    The point is not the numbers — it is that #36's rows were taken with the ImageJ
    frame at a position nothing recorded, and #42's were taken with it at `1552,0` and
    the position written down. Agreeing across that difference is the evidence that the
    frame's *coordinates* never enter the rule; only its screen does.
    """
    geo = {(r["case"], r["what"]): r["value"] for r in rows("stackwin-geometry.tsv")}
    shown = {r["case"]: r for r in SHOWN}
    for case, key in (("zprojection", "zprojection"),
                      ("importsequence", "importsequence")):
        old = parse_rect(geo[(key, "dialog bounds")])
        new = shown[case]
        assert (old[0], old[1]) == (int(new["x"]), int(new["y"]))
        assert (old[2], old[3]) == (int(new["frame_w"]), int(new["frame_h"]))
    assert env("ijframe", "bounds") == "1552,0 625x116"


def test_awt_decorates_every_dialog_identically_which_is_what_makes_a_residual_a_number():
    """All five dialogs report insets `41,18,18,18`.

    Load-bearing for the write-up: if AWT's decoration varied with the dialog's size,
    "PyFiji's client lands 3 px high" would be true of one dialog rather than of the
    rule, and there would be nothing to pin.
    """
    assert {r["insets"] for r in SHOWN} == {"41,18,18,18"}


# ---------------------------------------------------------------- the flag
def test_a_fresh_dialog_is_centred_and_set_location_turns_that_off():
    """`centerDialog = true` (`:78`) and `setLocation` clearing it (`:1691`).

    Both halves measured, by reflecting the private field before and after — because
    the visible consequence of getting the second half wrong is a dialog that appears
    centred exactly once, which no screenshot distinguishes from correct.
    """
    assert env("centerDialog", "default") == "true"
    assert env("centerDialog", "after setLocation(10,10)") == "false"

    gd = generic_dialog.GenericDialog("probe")
    assert gd.center_dialog is True
    assert gd.location is None
    gd.set_location(10, 10)
    assert gd.location == (10, 10)
    assert gd.center_dialog is False


def test_the_javadoc_says_primary_screen_and_the_code_does_not():
    """Recorded as a quirk row, and true of the *measurement* rather than of a reading.

    `centerDialog(boolean)`'s javadoc claims the primary screen. Moving the ImageJ
    frame onto `\\Display0` — which is not the primary — moved the dialog with it.
    """
    assert "ImageJ frame's screen" in quirk("javadoc vs code")
    assert env("ijframe moved", "to 2660,100 -> maxWindowBounds") == "2560,0 2560x1392"
    assert env("env", "default screen device") == "\\Display1"


def test_the_frame_position_was_restored_so_the_reference_is_re_runnable():
    """The script moves the ImageJ window across both monitors and puts it back.

    Asserted because the restore is the difference between a reference a later session
    can reproduce and one whose rows quietly describe a different desktop.
    """
    assert env("ijframe", "bounds restored") == "1552,0 625x116"
    assert "restored to 1552,0 625x116" in quirk("main window position")


# ---------------------------------------------------------------- the Qt half
@pytest.fixture
def zprojection_client():
    """The ZProjection dialog's client size, from #36's measurement."""
    geo = {(r["case"], r["what"]): r["value"] for r in rows("stackwin-geometry.tsv")}
    w, h = geo[("zprojection", "client size")].split("x")
    return int(w), int(h)


def fiji_zprojection_client():
    """Fiji's ZProjection client origin: the frame origin plus the frame's own insets."""
    geo = {(r["case"], r["what"]): r["value"] for r in rows("stackwin-geometry.tsv")}
    fx, fy, _, _ = parse_rect(geo[("zprojection", "dialog bounds")])
    top, left, bottom, right = (int(v) for v in
                                geo[("zprojection", "dialog insets")].split(","))
    return (fx + left, fy + top), (top, left, bottom, right)


def test_the_whole_residual_is_the_decoration_and_nothing_else(zprojection_client):
    """Feed the *same* rule AWT's frame size and PyFiji lands exactly on Fiji.

    This is the assertion that says what the residual **is**: not an error in the
    arithmetic, not a rounding difference, but the one input the two toolkits cannot
    share. No Qt here on purpose — it is exact and it does not move.
    """
    client_w, client_h = zprojection_client
    fiji_client, (top, left, bottom, right) = fiji_zprojection_client()
    assert fiji_client == (1167, 342)

    awt_frame = (client_w + left + right, client_h + top + bottom)
    assert awt_frame == (262, 187)                       # #36's measured frame
    fx, fy = gui.center(awt_frame, (0, 0, 2560, 1392))
    assert (fx + left, fy + top) == fiji_client


@pytest.mark.parametrize("margin_top,expected", [(31, 3), (30, 4)])
def test_the_client_lands_a_few_pixels_high_and_by_exactly_this_many(
        zprojection_client, margin_top, expected):
    """The residual for each title-bar height Qt reports on this platform.

    Two rows because **Qt's frame margin depends on the window it is read from**: a
    dialog parented to the main window — which is what the application builds — reports
    a 31 px title bar and no side or bottom margin, and a *parentless* one reports 30.
    A first version of this test read the margin off a parentless probe and pinned 3,
    which passed alone and failed in the full suite; the number was right about a window
    PyFiji never shows.

    So the parented case is the application's, and 3 px is the figure the docs quote.
    Both are pinned rather than one, because that is the honest width of the claim.
    """
    client_w, client_h = zprojection_client
    fiji_client, _ = fiji_zprojection_client()
    left, top = gui.center((client_w, client_h + margin_top), (0, 0, 2560, 1392))
    ours = (left, top + margin_top)
    assert ours[0] == fiji_client[0], "the x term is decoration-independent"
    assert fiji_client[1] - ours[1] == expected


def test_the_x_term_is_decoration_independent_for_any_symmetric_margin(
        zprojection_client):
    """Why x is exact and y is not, as a claim about the rule rather than one dialog.

    Halving distributes over the border: a client centred inside its frame stays centred
    on the screen whatever the border's width, as long as the left and right agree.
    Quartering does not, which is the entire reason there is a residual at all.
    """
    client_w, client_h = zprojection_client
    fiji_client, _ = fiji_zprojection_client()
    for side in (0, 1, 8, 18, 40):
        left, _ = gui.center((client_w + 2 * side, client_h), (0, 0, 2560, 1392))
        assert left + side == fiji_client[0]


def test_the_qt_dialog_really_reports_a_frame_before_it_is_shown(app,
                                                                zprojection_client):
    """`create()` is what makes `frameGeometry()` mean anything, which `place` relies on.

    Without the `create()` the frame *is* the client, so `place` would divide the client
    size and be wrong by a quarter of the title bar while looking entirely plausible.
    Skips rather than fails where a platform reports no decoration at all, since the
    residual is then undefined and there is nothing to be wrong about.
    """
    from PySide6.QtWidgets import QDialog

    client_w, client_h = zprojection_client
    dlg = QDialog()
    dlg.setFixedSize(client_w, client_h)
    assert dlg.frameGeometry().height() == client_h, "no frame before create()"
    dlg.create()
    margin_top = dlg.frameGeometry().height() - client_h
    if margin_top == 0:
        pytest.skip("this platform reports no window frame; the residual is not defined")
    assert margin_top in (30, 31), f"unmeasured title-bar height {margin_top}"
    assert dlg.frameGeometry().width() == client_w, "side margins are 0 on this platform"


def test_the_origin_terms_are_added_on_both_axes_and_the_y_one_is_a_source_read():
    """`bounds.x +` and `bounds.y +` (`GUI.java:31-32`).

    The x term is measured — the second monitor is at x=2560 and the dialog follows the
    ImageJ frame onto it. The y term **is not, and cannot be here**: no screen on this
    desktop has a work area whose origin is off zero. So this asserts a *source read*,
    on a synthetic rectangle, and says so in its name — a term with no specimen still
    has to be pinned, or dropping it costs nothing and nothing notices.
    """
    assert gui.center((262, 187), (0, 100, 2560, 1392)) == (1149, 401)
    assert gui.center((262, 187), (40, 0, 2560, 1392)) == (1189, 301)
    # And the clamp does not swallow the origin: a window too big for the screen still
    # lands *at* the work area's corner, not at 0,0.
    assert gui.center((6000, 3000), (2560, 100, 2560, 1392)) == (2560, 100)


def test_place_moves_the_dialog_to_the_computed_origin(app, monkeypatch):
    """`place` end to end, with nothing on screen.

    The whole hop is exercised — the screen choice, `availableGeometry`, `create()`,
    `gui.center` and the `move` — and the assertion is against `frameGeometry`, which
    is where the position actually lands.

    The `create()` gets its own assertion rather than being trusted, because the
    obvious version of this test cannot see it: reading `frameGeometry()` *after*
    `place` and computing the expectation from it agrees with itself whether or not the
    native window was ever made. So the frame is checked for being a real frame first.
    """
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QDialog

    from pyfiji.ui import generic_dialog as ui_gd

    monkeypatch.setattr(ui_gd, "_parent", None)      # the primary-screen branch
    gd = generic_dialog.GenericDialog("probe")
    dlg = QDialog()
    dlg.setFixedSize(226, 128)
    loc = ui_gd.place(dlg, gd)

    frame = dlg.frameGeometry()
    assert frame.height() > 128, "place did not create() the window: no frame to divide"
    area = QGuiApplication.primaryScreen().availableGeometry()
    assert loc == gui.center((frame.width(), frame.height()),
                             (area.x(), area.y(), area.width(), area.height()))
    assert (frame.x(), frame.y()) == loc


def test_place_honours_set_location_and_a_cleared_flag(app):
    """The two ways ij1 declines to centre, and they are not the same way.

    `set_location` positions *and* opts out; clearing `center_dialog` on its own leaves
    the dialog wherever the toolkit put it. A `place` that treated the second as the
    first would move every dialog to the origin.
    """
    from PySide6.QtWidgets import QDialog

    from pyfiji.ui import generic_dialog as ui_gd

    gd = generic_dialog.GenericDialog("probe")
    gd.set_location(40, 50)
    dlg = QDialog()
    dlg.setFixedSize(226, 128)
    assert ui_gd.place(dlg, gd) == (40, 50)
    assert (dlg.pos().x(), dlg.pos().y()) == (40, 50)

    gd2 = generic_dialog.GenericDialog("probe")
    gd2.center_dialog = False
    dlg2 = QDialog()
    dlg2.setFixedSize(226, 128)
    before = dlg2.pos()
    assert ui_gd.place(dlg2, gd2) is None
    assert dlg2.pos() == before


def test_the_screen_branch_falls_back_to_the_primary_when_nothing_is_installed(
        app, monkeypatch):
    """`component == null ? getDefaultScreenDevice() : …` (`GUI.java:84`).

    The null arm is live in PyFiji in a way it barely is in ij1: the suite never calls
    `install`. Asserted against the measured identity of the default device — the
    monitor at the desktop origin, which is device *1* and not device 0.
    """
    from PySide6.QtGui import QGuiApplication

    from pyfiji.ui import generic_dialog as ui_gd

    monkeypatch.setattr(ui_gd, "_parent", None)
    assert ui_gd._imagej_screen() is QGuiApplication.primaryScreen()
    primary = QGuiApplication.primaryScreen().availableGeometry()
    assert (primary.x(), primary.y()) == parse_rect(
        env("screen1", "maxWindowBounds"))[:2]


def test_the_hop_places_the_dialog_before_it_runs_it(app, monkeypatch):
    """`_open`, whole: build, place, then the modal run — in ij1's order (`:1560-1568`).

    Reaches the placement through the same path a menu click does, with `run_modal`
    substituted the way the rest of the suite substitutes it. Written because the
    obvious gap in the other tests is the *call*: `place` can be correct and simply not
    invoked, and a dialog appearing wherever Qt likes is not a failing assertion
    anywhere else.
    """
    import threading

    from PySide6.QtGui import QGuiApplication

    from pyfiji.ui import generic_dialog as ui_gd
    from tests.test_generic_dialog import zprojection

    seen = {}

    def fake_run_modal(dlg):
        frame = dlg.frameGeometry()
        seen["pos"] = (frame.x(), frame.y())
        seen["frame"] = (frame.width(), frame.height())
        dlg._cancel_clicked()
        return 0

    monkeypatch.setattr(ui_gd, "run_modal", fake_run_modal)
    monkeypatch.setattr(ui_gd, "_parent", None)
    box = {"done": threading.Event()}
    ui_gd._open((zprojection(), box))

    assert box["done"].is_set()
    area = QGuiApplication.primaryScreen().availableGeometry()
    assert seen["pos"] == gui.center(
        seen["frame"], (area.x(), area.y(), area.width(), area.height()))


def test_qt_and_java_report_the_same_work_area(app):
    """`availableGeometry()` against `getMaxWindowBounds()`, which is the seam's premise.

    If the two toolkits disagreed about the taskbar, `gui.center` would be fed a
    different rectangle from the one Fiji divides and every position would be wrong for
    a reason nothing in the arithmetic could show. They agree on this desktop, for both
    monitors, and this is the test that would notice if they stopped.
    """
    from PySide6.QtGui import QGuiApplication

    java = {parse_rect(env(f"screen{i}", "maxWindowBounds")) for i in (0, 1)}
    qt = set()
    for screen in QGuiApplication.screens():
        a = screen.availableGeometry()
        qt.add((a.x(), a.y(), a.width(), a.height()))
    if len(qt) != len(java):
        pytest.skip(f"this machine has {len(qt)} screen(s); the reference has 2")
    assert qt == java
