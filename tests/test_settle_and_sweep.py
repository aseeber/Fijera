"""#177: the sweep thread that parked, the settle that was a constant, and the two cells.

Seven tiers, and the order is the argument:

1. **the ruling** -- the two rows have two different causes and neither is the one #148 named
2. **the mechanism is measured** -- a thread's own stack, not a reading of AWT
3. **it is the sweep and not the row** -- the second box is what separates them
4. **the fix, in both directions** -- what it returns, what it must not lose, and the defect kept
5. **the settle is a condition** -- and it is priced on the row that pays rather than the row
   that needs it
6. **the two cells**, including the half of one that is still a coin flip
7. **the instrument's hygiene** -- the mode is in the harness, not in a copy of it
"""
from __future__ import annotations

import io
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import settle_and_sweep as ss                                    # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
HARNESS = REPO / "tools" / "command_effects.js"


def harness_code_lines() -> list[str]:
    """The harness's *code* lines only.

    The same trap #175 hit with `MN_GETHMENU` and #176 with `Java.extend`: a string a header
    documents as forbidden is still in the file, so a search over the whole text finds the warning
    and calls it the defect. Search code, and assert the warning separately.
    """
    out = []
    for line in io.open(HARNESS, encoding="utf-8").read().splitlines():
        stripped = line.strip()
        if stripped.startswith("//") or not stripped:
            continue
        out.append(line)
    return out


# ---------------------------------------------------------------- tier 1: the ruling

def test_the_two_rows_are_on_opposite_sides_of_the_chooser():
    """Which is why their causes differ, and it is a fact about the corpus rather than a choice."""
    assert ss.corpus_index(ss.FONTS) < ss.CHOOSER_INDEX < ss.corpus_index(ss.BOX)


def test_the_ruling_is_green():
    assert ss.findings() == []


def test_the_chooser_is_where_the_sighting_stops_in_every_reading_available():
    """Five full-walk readings on this box; the committed pair is the two that must be there."""
    seen = ss.halves()
    assert "command-effects.a.tsv" in seen and "command-effects.b.tsv" in seen
    for name, rows in seen.items():
        index, label = ss.last_sighting(rows)
        assert (index, label) == (ss.CHOOSER_INDEX, ss.CHOOSER), name


def test_the_downstream_population_is_derived_and_not_listed():
    labels = ss.downstream_labels()
    assert len(labels) == ss.DOWNSTREAM
    assert labels[0] != ss.CHOOSER
    assert ss.BOX in [lab.strip() for lab in labels]
    assert ss.FONTS not in [lab.strip() for lab in labels]


def test_a_third_of_the_empty_cell_rulings_sit_downstream_of_the_park():
    ruled = ss.downstream_rulings()
    assert len(ruled) == ss.DOWNSTREAM_RULED
    for label in ss.GEL_ROWS:
        assert label in ruled, "the four rows #187 owns are all downstream, which is the finding"


# ------------------------------------------------- tier 2: the mechanism is a measurement

def test_the_parked_frame_is_a_stack_and_names_the_invokeAndWait():
    parked = [v for k, v in ss.env().items() if "parked frame" in k]
    assert len(parked) == 1
    for frame in ss.PARKED_FRAMES:
        assert frame in parked[0]
    assert ss.PARKED_STATE in parked[0]


def test_the_fixed_arm_thread_is_not_parked():
    """The same question asked of the same thread after the same row: the control for tier 2."""
    reports = [v for k, v in ss.env().items() if k.startswith("thread: fixed")]
    assert reports
    for report in reports:
        assert "TIMED_WAITING" in report and "Thread.sleep" in report


def test_the_unseen_state_triple_refutes_187s_hypothesis():
    """#187 read the box as one whose `isShowing()` stays false. The triple says it is showing."""
    after = [r for r in ss.arm("verbatim") if not ss.sighted(r)]
    assert after
    for row in after:
        wins, showing, sightings = row["state"].split("/")
        assert showing == "1", "a modal dialog IS showing while the sweep records nothing"
        assert sightings == "0"
        assert row["state"] == ss.UNSEEN


# ------------------------------------------------- tier 3: the sweep, not the row

def test_a_second_unrelated_box_times_out_in_the_same_arm():
    """`Insert...` is answered at corpus row 198 of every committed half. Here it hangs too."""
    ver = ss.arm("verbatim")
    labels_after = [r["label"].strip() for r in ver[2:]]
    assert "Insert..." in labels_after and ss.BOX in labels_after
    for row in ver[2:]:
        assert row["outcome"] == "TIMED OUT" and not ss.sighted(row)


def test_the_same_two_rows_are_answered_before_the_chooser_and_after_the_fix():
    """The one row driven in all three conditions, so the arm is the only thing that moved."""
    before = ss.arm("verbatim")[0]
    assert before["label"].strip() == ss.BOX and ss.sighted(before)
    for row in ss.rows_for(ss.BOX, "fixed"):
        assert row["outcome"] == "OK" and row["dlg"] == ss.BOX_CELL


def test_insert_is_driven_in_both_arms_which_is_what_makes_it_a_control():
    arms = {r["arm"] for r in ss.rows_for("Insert...")}
    assert arms == set(ss.ARMS)


# ------------------------------------------------- tier 4: the fix, both directions

def test_the_regression_pair_still_records_its_dialog_under_the_fix():
    for label in ss.REGRESSION:
        rows = ss.rows_for(label, "fixed")
        assert rows, label
        assert all(ss.sighted(r) for r in rows), label


def test_the_defect_is_still_runnable_and_the_walk_never_sets_it():
    """A fix whose before-state cannot be re-run is a fix nobody can re-measure."""
    code = harness_code_lines()
    sets_true = [l for l in code if "HIDE_ON_SWEEP_THREAD = true" in l]
    assert len(sets_true) == 1, "exactly one place turns the defect back on"
    assert any("SWEEPCHECK" in l for l in code)
    declared = [l for l in code if "var HIDE_ON_SWEEP_THREAD" in l]
    assert len(declared) == 1 and "false" in declared[0]


def test_the_sweep_no_longer_disposes_on_its_own_thread():
    text = HARNESS.read_text(encoding="utf-8")
    start = text.index("function sweepDialogs")
    body = text[start:text.index("\n}", start)]
    assert "dispose" not in body, "the sweep body must not dispose; hideDialog is one call away"
    assert "hideDialog(w)" in body


def test_the_hazard_is_documented_where_an_instrument_would_copy_it():
    """The trap and its warning are in the same file, so tier 4 searches code lines only."""
    header = HARNESS.read_text(encoding="utf-8")
    assert "Window.dispose()" in header and "invokeAndWait" in header
    recipe = (REPO / "docs" / "agents" / "measuring.md").read_text(encoding="utf-8")
    assert "invokeAndWait" in recipe and "sweep thread" in recipe


def test_every_sibling_sweep_is_counted_rather_than_described():
    sweeps = ss.sibling_sweeps()
    assert len(sweeps) == ss.SWEEPS
    assert sweeps["command_effects.js"] is False
    assert sum(1 for raw in sweeps.values() if raw) == ss.SIBLING_SWEEPS


# ------------------------------------------------- tier 5: the settle is a condition

def test_the_settle_constants_replaced_a_sleep():
    code = harness_code_lines()
    assert not [l for l in code if "SETTLE_MS" in l and "INTERVAL" not in l], \
        "the flat sleep is gone from the code; the header may still name it"
    for name in ("SETTLE_DEADLINE_MS", "SETTLE_STABLE", "SETTLE_INTERVAL_MS"):
        assert any(f"var {name}" in l for l in code), name


def test_the_settle_samples_counts_and_never_titles():
    """A window whose title ticks must not defeat the rule; `Monitor Memory...` is the row."""
    text = HARNESS.read_text(encoding="utf-8")
    start = text.index("function settle()")
    body = text[start:text.index("\n}", start)]
    assert "getNonImageTitles" in body and ".length" in body
    assert "showingDialogCount()" in body and "dialogs.size()" in body
    assert "SETTLE_DEADLINE_MS" in body, "bounded, or a row that never quiets costs the launch"


def test_the_price_is_measured_on_a_row_that_spawns_nothing():
    quiet = ss.rows_for("Select None", "fixed")
    assert len(quiet) == 2
    assert tuple(int(r["settle_ms"]) for r in quiet) == ss.QUIET_SETTLE_MS
    for row in quiet:
        stable, _, _ = ss.settle_rule()
        assert row["dlg"] == "-" and int(row["settle_samples"]) == stable + 1


def test_no_row_reached_the_ceiling():
    assert all(r["settle_why"] == "stable" for r in ss.table())


def test_both_settle_call_sites_are_the_same_function():
    code = harness_code_lines()
    assert len([l for l in code if l.strip() == "settle();"]) == 2, \
        "measure() and measureControl(), so the control settles the way a row does"


# ------------------------------------------------- tier 6: the two cells

def test_the_fonts_window_arrives_after_the_old_settle_every_time():
    fonts = ss.rows_for(ss.FONTS, "fixed")
    assert len(fonts) == ss.FONTS_DRIVES
    for row in fonts:
        assert int(row["latency_ms"]) > ss.OLD_SETTLE_MS
        assert int(row["ms"]) <= 3, "the command returns before its own effect exists"


def test_the_fonts_cell_is_the_sighting_and_not_the_window_list():
    """#148 prescribed `wins=Results>Results|Fonts`. Measured, that is the coin-flip half."""
    fonts = ss.rows_for(ss.FONTS, "fixed")
    assert all(r["dlg"] == ss.FONTS_CELL for r in fonts)
    first = fonts[0]
    assert first["wins_before"] == first["wins_after"] == "none", (
        "the first drive in a JVM is the analogue of the walk, and its wins term does not move")
    moved = [r for r in fonts if r["wins_before"] != r["wins_after"]]
    assert len(moved) <= 1, "the wins term is uncertain; the dlg term is not"


def test_the_box_cell_is_the_value_the_document_already_claimed():
    effects_md = (REPO / "docs" / "wayfinder" / "command-effects.md").read_text(encoding="utf-8")
    assert ss.BOX_CELL in effects_md, (
        "command-effects.md asserts this string for the row while the committed cell reads `-`; "
        "that disagreement is what #177 was raised to settle")
    assert all(r["dlg"] == ss.BOX_CELL for r in ss.rows_for(ss.BOX, "fixed"))


def test_the_committed_cells_are_still_empty_because_the_retake_is_not_this_ticket():
    """The one assertion that keeps this module honest about what it did NOT do."""
    for half in (ss.HALF_A, ss.HALF_B):
        rows = {r["label"].strip(): r for r in ss._read(half)}
        for label in (ss.FONTS, ss.BOX):
            assert rows[label]["obs"] == "-", (
                f"{label}'s cell has moved in {half.name}; the re-take happened, so this "
                f"module's `ahead of its table` framing is stale and needs rewriting")


def test_refresh_menus_joins_175s_launches():
    row = ss.rows_for(ss.REFRESH, "fixed")
    assert len(row) == 1 and row[0]["dlg"] == ss.REFRESH_CELL
    census = (REPO / "docs" / "wayfinder" / "menu-census.rm.a.tsv").read_text(encoding="utf-8")
    assert "Refresh Menus" in census, "the other census is the second reading of the same box"


@pytest.mark.parametrize("label", ss.GEL_ROWS)
def test_the_gel_rows_are_reported_and_not_ruled(label):
    """Driven with no image open, so they never reach the arm that shows their box."""
    rows = ss.rows_for(label, "fixed")
    assert len(rows) == 1
    assert rows[0]["outcome"] == "THREW" and rows[0]["dlg"] == "-"
    assert "no image open" in rows[0]["note"]
    assert "reported, not ruled" in ss.__doc__ or "Reported, not ruled" in ss.__doc__


# ------------------------------------------------- tier 7: the instrument's hygiene

def test_the_mode_lives_in_the_harness_and_not_in_a_copy():
    """A probe that copies the dismisser measures a copy -- the #155 entry's own argument."""
    code = harness_code_lines()
    assert any("settle-and-sweep.tsv" in l for l in code), \
        "the table's name is spelled in the instrument, which is how session_witness attributes it"
    assert not (REPO / "tools" / "dismiss_probe.js").exists(), (
        "the sweep check is an entry of command_effects.js; a separate probe would be a second "
        "implementation of the thing under test")


def test_the_mode_refuses_to_share_a_launch_with_either_other_entry():
    text = HARNESS.read_text(encoding="utf-8")
    assert "PYFIJI_CEF_SPECIMEN=\" + SPECIMEN + \" asks for a sweep and PYFIJI_CEF_SWEEPCHECK=1" \
        in text
    assert "asks for the sweep check and build/rd155/redrive.txt" in text


def test_an_unrecognised_flag_value_is_not_off():
    text = HARNESS.read_text(encoding="utf-8")
    assert "is neither 0 nor 1" in text
    assert "must not read as off" in text


def test_the_bound_is_a_parameter_and_the_reference_path_does_not_pass_one():
    code = harness_code_lines()
    assert any("function runCommand(label, options, boundMs)" in l for l in code)
    assert any("th.join(boundMs);" in l for l in code)
    calls = [l for l in code if "runCommand(label" in l and "function" not in l]
    assert len(calls) == 3, calls
    assert sum(1 for l in calls if "boundMs" in l) == 1, (
        "one caller bounds its rows on purpose; the reference walk and the #155 re-drive both "
        "still get CMD_TIMEOUT_MS")


def test_both_tables_are_pinned_and_ascii():
    for name, want in ss.DIGESTS.items():
        path = ss.WAY / name
        assert ss.digest(path) == want, name
        text = path.read_text(encoding="utf-8")
        assert all(ord(c) < 128 for c in text), name
        assert "\r" not in text, name


def test_the_table_carries_both_arms_and_the_columns_it_claims():
    rows = ss.table()
    assert tuple(rows[0].keys()) == ss.COLUMNS
    assert len(rows) == ss.ROWS
    assert [r["arm"] for r in rows] == ["verbatim"] * ss.VERBATIM_ROWS + \
                                       ["fixed"] * (ss.ROWS - ss.VERBATIM_ROWS)
    assert [int(r["round"]) for r in rows] == list(range(1, ss.ROWS + 1))


def test_the_check_says_what_it_cannot_check():
    out = io.StringIO()
    assert ss.check(out) == 0
    text = out.getvalue()
    assert "NOT checked" in text and "ahead of its table" in text
