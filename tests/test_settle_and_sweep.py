"""#177: the sweep thread that parked, the settle that was a constant, and the two cells.

Eight tiers, and the order is the argument:

1. **the ruling** -- the two rows have two different causes and neither is the one #148 named
2. **the mechanism is measured** -- a thread's own stack, not a reading of AWT
3. **it is the sweep and not the row** -- the second box is what separates them
4. **the fix, in both directions** -- what it returns, what it must not lose, and the defect kept
5. **the settle is a condition** -- and it is priced on the row that pays rather than the row
   that needs it
6. **the two cells**, including the half of one that is still a coin flip
7. **the instrument's hygiene** -- the mode is in the harness, not in a copy of it
8. **one test per clause** -- [#213](https://github.com/aseeber/PyFiji/issues/213). Tiers 1 to 7
   assert what the table says; tier 8 asserts that `findings()` would *notice* if it stopped
   saying it. Before #213 the whole of tier 8 was `assert ss.findings() == []`, which #180
   measured as 44 clauses no test could tell from being deleted.
"""
from __future__ import annotations

import copy
import io
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import settle_and_sweep as ss

REPO = pathlib.Path(__file__).resolve().parent.parent
HARNESS = REPO / "tools" / "command_effects.js"

#: The committed evidence, read once at import so a monkeypatched reader can be built **from** it
#: rather than instead of it -- `test_outside_jvm._AUTHORED`'s idiom, for the same reason: a
#: planted table that replaces the real one moves every clause at once, and then no test can say
#: which clause it was testing.
_TABLE = tuple(ss.table())
_ENV = dict(ss.env())
_HALVES = {name: tuple(rows) for name, rows in ss.halves().items()}
_CORPUS_INDEX = ss.corpus_index
_SIBLING_SWEEPS = dict(ss.sibling_sweeps())
_DOWNSTREAM_RULINGS = tuple(ss.downstream_rulings())


#: Two read-only scans dominate the module's wall time: `_read` (every table `findings()` reads,
#: once per fault-planting test) and `_sources` (a read of every `tools/*.js`, called a dozen times
#: inside each `findings()`). Neither depends on anything a test plants -- a plant replaces
#: `table`, `env`, `arm` or `_function_body`, never the files -- so each is served from a memo
#: keyed on what the scan actually reads: a file's path, mtime and size. A test that rewrites a
#: file, patches `REPO`, `_function_body` or `_read` itself, or passes any argument, bypasses it,
#: and a hit is always handed back as a copy so nothing a test mutates reaches the next.
_ORIGINAL_READ = ss._read
_ORIGINAL_SOURCES = ss._sources
_ORIGINAL_REPO = ss.REPO
_ORIGINAL_FUNCTION_BODY = ss._function_body


def _stamp(path: pathlib.Path) -> tuple:
    stat = path.stat()
    return str(path), stat.st_mtime_ns, stat.st_size


def _memoised_read():
    cache: dict[tuple, list] = {}

    def read(path):
        key = _stamp(pathlib.Path(path))
        if key not in cache:
            cache[key] = _ORIGINAL_READ(path)
        return copy.deepcopy(cache[key])

    return read


def _memoised_sources():
    cache: dict[tuple, dict] = {}

    def sources(*args, **kwargs):
        if args or kwargs or ss.REPO is not _ORIGINAL_REPO \
                or ss._function_body is not _ORIGINAL_FUNCTION_BODY:
            return _ORIGINAL_SOURCES(*args, **kwargs)
        key = tuple(_stamp(p) for p in sorted((ss.REPO / "tools").glob("*.js")))
        if key not in cache:
            cache[key] = _ORIGINAL_SOURCES()
        return dict(cache[key])

    return sources


@pytest.fixture(scope="module", autouse=True)
def _memoised_scans():
    """Read each committed table and each harness once per module, not once per planted fault."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(ss, "_read", _memoised_read())
        mp.setattr(ss, "_sources", _memoised_sources())
        yield


def harness_code_lines() -> list[str]:
    """The harness's *code* lines only.

    The same trap #175 hit with `MN_GETHMENU` and #176 with `Java.extend`: a string a header
    documents as forbidden is still in the file, so a search over the whole text finds the warning
    and calls it the defect. Search code, and assert the warning separately.
    """
    out = []
    for line in open(HARNESS, encoding="utf-8").read().splitlines():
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
        _wins, showing, sightings = row["state"].split("/")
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


# ------------------------------------------------- tier 8: one test per clause (#213)
#
# `docs/agents/testing-instruments.md`: a test asserting a non-zero exit -- or, weaker still,
# `findings() == []` -- cannot tell one clause from another. Every test below plants a fault
# **only one clause catches** and asserts that clause's tag, so deleting the clause turns its own
# test red rather than nothing at all.
#
# Two rules the plants obey, and both were learned by getting them wrong first:
#
# * **Plant the fault, not the pin, wherever the fault is what the clause is about.** A clause
#   comparing a derived count against a pin can be fired from either side; a clause reading a
#   *cell* can only be fired by moving the cell.
# * **Where a plant necessarily trips a count clause too, move that pin in the same test.** A
#   synthetic table is always the wrong length, which is `scijava_index`'s finding from #199 --
#   two absolute counts had to become injectable before any other clause could be planted alone.


def tags() -> set[str]:
    """The tag of every clause that fired, so a test names the clause and not the exit code.

    `findings()` opens each complaint with a tag and a colon; this splits on the first one. The
    four lines are `test_outside_jvm.tags`', unchanged, which is the point -- the recipe is the
    same recipe and it is in `docs/agents/testing-instruments.md`.
    """
    return {f.split(":", 1)[0] for f in ss.findings()}


def doctored(edits: dict[int, dict[str, str]]) -> list[dict[str, str]]:
    """The committed table with `edits` applied by row index: `{7: {"dlg": "-"}}`.

    Row indices rather than labels, because several labels are driven more than once and the
    clause under test is usually about one of the drives.
    """
    rows = [dict(r) for r in _TABLE]
    for index, cells in edits.items():
        rows[index].update(cells)
    return rows


def plant(monkeypatch, edits: dict[int, dict[str, str]]) -> None:
    """Make `findings()` read a table doctored by `edits` and nothing else."""
    monkeypatch.setattr(ss, "table", lambda: doctored(edits))


def row_index(arm: str, label: str, nth: int = 0) -> int:
    """Where a drive sits in the committed table -- derived, so a re-take moves it for free."""
    hits = [i for i, r in enumerate(_TABLE) if r["arm"] == arm and r["label"].strip() == label]
    return hits[nth]


# --- the pinned bytes and the shape of the table

def test_a_hand_edit_of_the_measured_table_fires_digest_alone(monkeypatch):
    """The pin is on the file, so the plant is on the pin: nothing may edit the evidence."""
    monkeypatch.setattr(ss, "DIGESTS", dict(ss.DIGESTS, **{"settle-and-sweep.tsv": "00" * 32}))
    assert tags() == {"digest"}


def test_a_renamed_column_fires_columns_alone(monkeypatch):
    monkeypatch.setattr(ss, "COLUMNS", (*ss.COLUMNS, "nonesuch"))
    assert tags() == {"columns"}


def test_a_lost_driven_row_fires_rows_alone(monkeypatch):
    monkeypatch.setattr(ss, "ROWS", ss.ROWS + 1)
    assert tags() == {"rows"}


def test_a_third_arm_fires_arms_alone(monkeypatch):
    """The arms are the experiment: a third one means the table is no longer two conditions."""
    monkeypatch.setattr(ss, "ARMS", (*ss.ARMS, "third"))
    assert tags() == {"arms"}


def test_the_verbatim_arm_changing_length_fires_verbatim_rows_alone(monkeypatch):
    monkeypatch.setattr(ss, "VERBATIM_ROWS", ss.VERBATIM_ROWS + 1)
    assert tags() == {"verbatim-rows"}


# --- 1. the parked frame

def env_with(**edits: str) -> dict[str, str]:
    """The committed env table plus or minus keys, so `settle_rule()` still has its line.

    `settle_rule()` reads `env()` too, and a planted env that dropped `settle rule` would fire
    a `KeyError` rather than a clause -- which is #156's *unreachable clause* in miniature.
    """
    return dict(_ENV, **edits)


def test_a_second_parked_thread_report_fires_parked_count_alone(monkeypatch):
    """Two reports naming the frame means the launch parked twice, and the stack below is one."""
    monkeypatch.setattr(ss, "env", lambda: env_with(
        **{"thread: verbatim, a second -- the parked frame": "state=WAITING"}))
    assert tags() == {"parked-count"}


def test_a_parked_thread_in_another_state_fires_parked_state_alone(monkeypatch):
    key = next(k for k in _ENV if "parked frame" in k)
    monkeypatch.setattr(ss, "env", lambda: env_with(
        **{key: _ENV[key].replace(ss.PARKED_STATE, "RUNNABLE")}))
    assert tags() == {"parked-state"}


def test_a_frame_missing_from_the_stack_fires_parked_frame_alone(monkeypatch):
    """Planted on `PARKED_FRAMES` rather than on the stack: the rule follows from the three
    frames, so a fourth frame the report does not name is exactly the fault to plant."""
    monkeypatch.setattr(ss, "PARKED_FRAMES", (*ss.PARKED_FRAMES, "Nonesuch.doDispose"))
    assert tags() == {"parked-frame"}


def test_no_control_report_for_the_fixed_arm_fires_fixed_thread_alone(monkeypatch):
    """Without the control, `WAITING` is a property of the thread rather than of the arm."""
    monkeypatch.setattr(ss, "env", lambda: {
        k: v for k, v in _ENV.items() if not k.startswith("thread: fixed")})
    assert tags() == {"fixed-thread"}


def test_a_parked_control_report_fires_fixed_thread_alone(monkeypatch):
    """The other direction of the same clause: present, and parked, is not a control."""
    key = next(k for k in _ENV if k.startswith("thread: fixed"))
    monkeypatch.setattr(ss, "env", lambda: env_with(**{key: "state=WAITING  planted"}))
    assert tags() == {"fixed-thread"}


# --- 2. the verbatim arm loses the sighting after the chooser

def test_an_unsighted_control_row_fires_control_alone(monkeypatch):
    """If the box was never sighted before the chooser there is no before-state to lose."""
    plant(monkeypatch, {row_index("verbatim", ss.BOX): {"dlg": "-"}})
    assert tags() == {"control"}


def test_a_second_row_that_is_not_the_chooser_fires_chooser_row_alone(monkeypatch):
    plant(monkeypatch, {1: {"label": "Nonesuch"}})
    assert tags() == {"chooser-row"}


def test_an_arm_that_stops_at_the_chooser_fires_no_after_alone(monkeypatch):
    """The one plant that has to move a pin as well, and the reason is arithmetic: an arm with
    no rows after the chooser is an arm two rows shorter, so `verbatim-rows` fires whatever else
    is true. `no-after` is fireable alone only because `second-box` moved under an `else` --
    an empty set is not a table that drove one box, and saying both would be saying it twice."""
    real = ss.arm
    monkeypatch.setattr(ss, "arm",
                        lambda name: real(name)[:2] if name == "verbatim" else real(name))
    monkeypatch.setattr(ss, "VERBATIM_ROWS", 2)
    assert tags() == {"no-after"}


def test_a_sighting_after_the_chooser_fires_after_sighted_alone(monkeypatch):
    plant(monkeypatch, {2: {"dlg": "MessageDialog[planted]"}})
    assert tags() == {"after-sighted"}


def test_a_row_after_the_chooser_that_did_not_time_out_fires_after_outcome_alone(monkeypatch):
    plant(monkeypatch, {2: {"outcome": "OK"}})
    assert tags() == {"after-outcome"}


def test_a_state_triple_that_is_not_unseen_fires_after_state_alone(monkeypatch):
    """`0/1/0` is the whole refutation of #187: showing, and nothing has seen it."""
    plant(monkeypatch, {2: {"state": "0/1/1"}})
    assert tags() == {"after-state"}


def test_one_box_after_the_chooser_fires_second_box_alone(monkeypatch):
    """Two different rows hanging is what separates the sweep from the row; one is an anecdote."""
    plant(monkeypatch, {3: {"label": "Nonesuch"}})
    assert tags() == {"second-box"}


# --- 3. the fix returns the sighting

def test_too_few_fixed_drives_of_the_box_fires_box_drives_alone(monkeypatch):
    plant(monkeypatch, {i: {"label": "Nonesuch"}
                        for i in range(len(_TABLE))
                        if _TABLE[i]["arm"] == "fixed" and _TABLE[i]["label"].strip() == ss.BOX})
    assert tags() == {"box-drives"}


def test_a_fixed_box_drive_recording_another_cell_fires_box_cell_alone(monkeypatch):
    plant(monkeypatch, {row_index("fixed", ss.BOX): {"dlg": "MessageDialog[planted]"}})
    assert tags() == {"box-cell"}


def test_a_fixed_box_drive_that_did_not_return_ok_fires_box_outcome_alone(monkeypatch):
    plant(monkeypatch, {row_index("fixed", ss.BOX): {"outcome": "THREW"}})
    assert tags() == {"box-outcome"}


def test_the_fixed_chooser_row_changing_outcome_fires_fixed_chooser_alone(monkeypatch):
    """The chooser must still throw under the fix: the fix is to the dismisser, not to the row."""
    plant(monkeypatch, {row_index("fixed", ss.CHOOSER): {"outcome": "OK"}})
    assert tags() == {"fixed-chooser"}


# --- 4. the regression pair

def test_a_regression_row_not_driven_under_the_fix_fires_regression_missing_alone(monkeypatch):
    plant(monkeypatch, {row_index("fixed", "Insert..."): {"label": "Nonesuch"}})
    assert tags() == {"regression-missing"}


def test_a_regression_row_losing_its_dialog_fires_regression_dlg_alone(monkeypatch):
    """A change to the dismisser is a change to every cell, so this is the assertion #177 made
    rather than the hope: the fix must not buy the box by losing what the old path caught."""
    plant(monkeypatch, {row_index("fixed", "Insert..."): {"dlg": "-"}})
    assert tags() == {"regression-dlg"}


# --- 5. Fonts: the sampling race

def test_a_fourth_fonts_drive_fires_fonts_drives_alone(monkeypatch):
    monkeypatch.setattr(ss, "FONTS_DRIVES", ss.FONTS_DRIVES + 1)
    assert tags() == {"fonts-drives"}


def test_a_fonts_drive_recording_another_cell_fires_fonts_cell_alone(monkeypatch):
    """#148 prescribed the `wins=` term; the ruling is that the cell is the `dlg=` one."""
    plant(monkeypatch, {row_index("fixed", ss.FONTS): {"dlg": "GenericDialog[planted]"}})
    assert tags() == {"fonts-cell"}


def test_a_fonts_drive_that_no_longer_returns_early_fires_fonts_ms_alone(monkeypatch):
    """The race needs the command to return before its own window; 50 ms is not returning."""
    plant(monkeypatch, {row_index("fixed", ss.FONTS): {"ms": "50"}})
    assert tags() == {"fonts-ms"}


def test_a_moved_latency_fires_fonts_latency_alone(monkeypatch):
    monkeypatch.setattr(ss, "FONTS_LATENCY_MS",
                        (*ss.FONTS_LATENCY_MS[:-1], ss.FONTS_LATENCY_MS[-1] + 1))
    assert tags() == {"fonts-latency"}


def test_a_band_no_measurement_falls_inside_fires_fonts_band_alone(monkeypatch):
    """The band is six drives over two runs, and it is a wider claim than the three pinned
    latencies: planted on the band, the three committed values fall outside it and say so."""
    monkeypatch.setattr(ss, "FONTS_LATENCY_BAND", (300, 400))
    assert tags() == {"fonts-band"}


def test_a_settle_long_enough_to_have_caught_the_window_fires_fonts_race_alone(monkeypatch):
    """The clause that would retire the ruling: if the old settle had covered the latency there
    was never a race, so the plant is the old settle grown past the measured window."""
    monkeypatch.setattr(ss, "OLD_SETTLE_MS", 400)
    assert tags() == {"fonts-race"}


# --- 6. the price, and the ceiling

def test_a_moved_quiet_settle_fires_quiet_alone(monkeypatch):
    monkeypatch.setattr(ss, "QUIET_SETTLE_MS", (1, 2))
    assert tags() == {"quiet"}


def test_a_row_reaching_the_ceiling_fires_deadlines_alone(monkeypatch):
    monkeypatch.setattr(ss, "SETTLE_DEADLINES", 1)
    assert tags() == {"deadlines"}


def test_a_ceiling_the_launch_did_not_use_fires_ceiling_alone(monkeypatch):
    """The ceiling is read off the env table and only *then* compared to the pin, which is why
    this clause exists at all: the JS owns the constant and this module owns the count against it."""
    monkeypatch.setattr(ss, "SETTLE_DEADLINE_MS", ss.SETTLE_DEADLINE_MS + 1000)
    assert tags() == {"ceiling"}


def test_a_row_settled_in_too_few_samples_fires_samples_alone(monkeypatch):
    plant(monkeypatch, {0: {"settle_samples": "1"}})
    assert tags() == {"samples"}


def test_a_row_settled_under_the_rules_own_floor_fires_floor_alone(monkeypatch):
    """`stable * interval` is a floor the rule's own constants set, so a row under it means the
    table was not written by the rule the env line describes."""
    plant(monkeypatch, {0: {"settle_ms": "1"}})
    assert tags() == {"floor"}


# --- 7. #187's sixth row

def test_refresh_menus_losing_its_box_fires_refresh_alone(monkeypatch):
    plant(monkeypatch, {row_index("fixed", ss.REFRESH): {"dlg": "-"}})
    assert tags() == {"refresh"}


# --- 8. the corpus

def test_the_chooser_moving_in_the_corpus_fires_corpus_index_alone(monkeypatch):
    """Planted on the reader rather than on `CHOOSER_INDEX`, because that constant is also the
    cut `downstream_labels()` takes: moving the pin moves the 84 rows and three clauses fire."""
    monkeypatch.setattr(ss, "corpus_index", lambda label: _CORPUS_INDEX(label) + (
        1 if label == ss.CHOOSER else 0))
    assert tags() == {"corpus-index"}


def test_a_moved_downstream_count_fires_downstream_alone(monkeypatch):
    monkeypatch.setattr(ss, "DOWNSTREAM", ss.DOWNSTREAM + 1)
    assert tags() == {"downstream"}


def test_the_two_rows_landing_on_one_side_fires_opposite_alone(monkeypatch):
    """The two causes differ *because* the rows straddle the park, so this clause is the ruling's
    own precondition. Planted by moving `Fonts...` past the chooser and nothing else."""
    monkeypatch.setattr(ss, "corpus_index", lambda label: (
        ss.CHOOSER_INDEX + 5 if label == ss.FONTS else _CORPUS_INDEX(label)))
    assert tags() == {"opposite"}


def test_an_unreadable_pair_of_halves_fires_halves_alone(monkeypatch):
    """`halves()` skips the untracked readings and must not skip the committed two: zero of them
    is a clone whose evidence is gone, and the per-half loop has nothing to say about that."""
    monkeypatch.setattr(ss, "halves", dict)
    assert tags() == {"halves"}


def test_a_half_whose_last_sighting_moved_fires_last_sighting_alone(monkeypatch):
    """The plant is a real one: the chooser row's `obs` loses its `dlg=` term, which is what a
    re-take with the dismisser fixed would actually look like in a committed half."""
    name = "command-effects.a.tsv"
    rows = [dict(r) for r in _HALVES[name]]
    rows[ss.CHOOSER_INDEX - 1]["obs"] = rows[ss.CHOOSER_INDEX - 1]["obs"].replace("dlg=", "was=")
    monkeypatch.setattr(ss, "halves", lambda: {
        name: rows, "command-effects.b.tsv": [dict(r) for r in _HALVES["command-effects.b.tsv"]]})
    assert tags() == {"last-sighting"}


# --- 9. the same shape in the other sweeps

def test_a_sixth_instrument_growing_a_sweep_fires_sweeps_alone(monkeypatch):
    monkeypatch.setattr(ss, "SWEEPS", ss.SWEEPS + 1)
    assert tags() == {"sweeps"}


def test_the_harness_disposing_on_its_own_thread_again_fires_cef_dispose_alone(monkeypatch):
    """The defect this module exists to have fixed, and the plant has to move `SIBLING_SWEEPS`
    with it: `command_effects.js` regressing makes the raw count five rather than four, so the
    sibling census fires too unless the pin follows the plant."""
    monkeypatch.setattr(ss, "sibling_sweeps",
                        lambda: dict(_SIBLING_SWEEPS, **{"command_effects.js": True}))
    monkeypatch.setattr(ss, "SIBLING_SWEEPS", ss.SIBLING_SWEEPS + 1)
    assert tags() == {"cef-dispose"}


def test_a_sibling_sweep_regressing_fires_siblings_alone(monkeypatch):
    """#210 took the count to zero, so the only direction left is up -- and up is the finding.

    Before #210 this test moved the pin down, because four sweeps were waiting to be fixed. There
    are none now, which is why the plant is a *sweep* that regresses rather than a pin that falls:
    a bound nobody can breach is a bound nobody is reading."""
    monkeypatch.setattr(ss, "sibling_sweeps",
                        lambda: dict(_SIBLING_SWEEPS, **{"window_census.js": True}))
    assert tags() == {"siblings"}


def test_a_moved_downstream_ruling_count_fires_ruled_alone(monkeypatch):
    monkeypatch.setattr(ss, "DOWNSTREAM_RULED", ss.DOWNSTREAM_RULED + 1)
    assert tags() == {"ruled"}


def test_a_named_row_losing_its_ruling_fires_join_alone(monkeypatch):
    """Length preserved on purpose: the count clause above and this one are different questions,
    and a plant that shortened the list would answer the wrong one."""
    swapped = ["Nonesuch" if lab == ss.GEL_ROWS[0] else lab for lab in _DOWNSTREAM_RULINGS]
    assert len(swapped) == len(_DOWNSTREAM_RULINGS)
    monkeypatch.setattr(ss, "downstream_rulings", lambda: swapped)
    assert tags() == {"join"}


# ---------------------------------------------------------- tier 10: #210, the four siblings
#
# What #210 had to establish is that the sentence this module used to carry -- *"every dialog those
# four recorded has an OK button, which takes the click branch"* -- is false in both halves, and
# that their committed tables are sound anyway for a reason that is a property of the instruments
# rather than of the dialogs they happened to meet. These assert the reason.


def sweep_fixture(hide: str) -> str:
    """A minimal sweep whose hider is `hide`, spelled at RUN TIME so this file is not its own hit.

    `settle_and_sweep._sources()` globs `tools/*.js` and a test module is not in that corpus today.
    The property worth having is that it *cannot* be, whatever the corpus becomes: the two names
    the derivation searches for are built by concatenation here, which is `test_prose_pins.tick()`'s
    move and `redaction_sweep`'s, for the reason #241 and #235 both paid for.
    """
    sweep, hider = "sweep" + "Dialogs", "hide" + "Dialog"
    return "\n".join([
        f"function {hider}(w) {{",
        hide,
        "}",
        f"function {sweep}() {{",
        "    var d = ws[0];",
        "    dialogs.add(describe(d));",
        f"    {hider}(d);",
        "}",
    ])


ON_THREAD = "    try { w.dispose(); } catch (e) {}"
ON_EDT = ("    EventQueue.invokeLater(function () {\n"
          "        try { w.dispose(); } catch (e) {}\n"
          "    });")


def test_a_dispose_on_the_sweep_thread_is_still_visible_to_the_derivation():
    """The positive control for a pin resting at zero -- #226's rule, and the reason `siblings`
    being 0 is not the same green a sweep with no dispose at all would give."""
    live, edt, flagged = ss._disposes(
        ss._strip_comments(ss.sweep_closure(sweep_fixture(ON_THREAD))),
        sweep_fixture(ON_THREAD))
    assert (live, edt, flagged) == (1, 0, 0)


def test_the_same_dispose_posted_to_the_edt_reads_as_fixed():
    live, edt, flagged = ss._disposes(
        ss._strip_comments(ss.sweep_closure(sweep_fixture(ON_EDT))),
        sweep_fixture(ON_EDT))
    assert (live, edt, flagged) == (0, 1, 0)


def test_the_kept_defect_is_told_from_a_live_one_by_its_flag():
    """#177 left `command_effects.js`'s pre-fix branch behind `var HIDE_ON_SWEEP_THREAD = false`.
    A derivation that could not see the flag would have to be lied to about the one file this
    whole module is about."""
    text = ss._sources()["command_effects.js"]
    assert "var HIDE_ON_SWEEP_THREAD = false" in text
    live, edt, flagged = ss.sweep_disposes()["command_effects.js"]
    assert (live, edt, flagged) == (0, 1, 1)
    assert ss.sibling_sweeps()["command_effects.js"] is False


def test_the_closure_reaches_the_hider_and_the_sweep_body_alone_does_not():
    """The hop is what makes the counts readable at all: every one of the five puts its dispose in
    a helper, so a derivation that read only `sweepDialogs`' body would count zero everywhere and
    call that a pass."""
    hider = "function " + "hide" + "Dialog("
    for name, text in ss._sources().items():
        body = ss._function_body(text, "sweepDialogs")
        assert hider not in body, name
        assert hider in ss.sweep_closure(text), name


def test_every_sweep_records_a_dialog_before_it_dismisses_it():
    """The property the whole of section 12 rests on, asserted over the population rather than
    argued: a park leaves its fingerprint in the very cell it parks on."""
    for name, text in ss._sources().items():
        body = ss._strip_comments(ss._function_body(text, "sweepDialogs"))
        add = body.index("dialogs.add")
        for hide in re.finditer(r"hideDialog\(", body):
            assert hide.start() > add, name


def test_five_copies_of_one_recipe_are_now_one_spelling():
    matchers = ss.button_matchers()
    assert len(matchers) == ss.SWEEPS
    assert len(set(matchers.values())) == ss.MATCHERS == 1
    assert ss.MATCHER_SPELLINGS_BEFORE == 4


def test_ij1s_ok_button_label_is_read_off_a_measurement_and_defeats_an_untrimmed_match():
    """`stackwin-widgets.tsv` holds `getLabel()` verbatim between two delimiters, from two
    different dialogs. The four spaces are the whole of #210's second defect."""
    label = ss.ok_label()
    assert label == ss.OK_LABEL == "  OK  "
    order = re.search(r"var CANCEL_ORDER = \[(.*?)\];", ss._sources()["command_effects.js"], re.S)
    terms = re.findall(r'"([^"]*)"', order.group(1))
    assert label.strip().lower() in terms
    assert label.lower() not in terms, "an untrimmed comparison cannot match ij1's OK button"


def test_the_four_siblings_recorded_eight_dialogs_over_a_hundred_and_forty_two_rows():
    """The absence and the count beside it, together -- #170's sixth predicate."""
    seen = ss.sibling_sightings()
    assert len(seen) == ss.SIBLING_TABLES
    assert sum(v["rows"] for v in seen.values()) == ss.SIBLING_ROWS
    assert sum(v["sightings"] for v in seen.values()) == ss.SIBLING_SIGHTINGS
    assert sorted({d for v in seen.values() for d in v["descriptors"]}) == [ss.SIBLING_DESCRIPTOR]
    assert sum(1 for v in seen.values() if v["sightings"]) == ss.SIBLING_SIGHTED_TABLES


def test_the_three_silent_siblings_are_silent_over_a_measured_population():
    """The half of the ticket's argument that quantified over an empty set. Three instruments, ten
    tables, 114 rows and not one dialog -- so `every dialog they recorded has an OK button` was
    true of nothing."""
    seen = ss.sibling_sightings()
    silent = {n: v for n, v in seen.items() if not v["sightings"]}
    assert {v["tool"] for v in silent.values()} == {
        "image_census.js", "options_census.js", "window_census.js"}
    assert len(silent) == 10
    assert sum(v["rows"] for v in silent.values()) == 114


def test_the_eight_sightings_are_one_row_of_one_instrument_and_every_row_returned():
    seen = ss.sibling_sightings()
    sighted = {n: v for n, v in seen.items() if v["sightings"]}
    assert {v["tool"] for v in sighted.values()} == {"menu_census.js"}
    for name, v in sighted.items():
        assert v["at_risk"] == 0, name
        assert v["last_outcome"] not in ss.SIBLING_BAD_OUTCOMES, name


def test_the_record_passs_sighting_is_unwritten_rather_than_understated():
    """The fourth thing #210 had to settle. `out.dlg` is assigned once and read nowhere,
    and `RD_HEADER` has no column for it -- so the missing settle costs a measurement that was
    never kept."""
    assert ss.record_pass_dlg() == (1, 0, False)
    cells = ss.recorded_defaults_dlg_rows()
    assert len(cells) == ss.RECORDED_DEFAULTS_DLG_CELLS
    assert len({c.rsplit(" [", 1)[0] for c in cells}) == ss.RECORDED_DEFAULTS_DLG_ROWS
    for cell in cells:
        assert cell.rsplit(" [", 1)[1].rstrip("]") not in ss.RECORD_PASS_COLUMNS


# --- 10. one test per clause, #210's nineteen


def test_a_lost_edt_dispose_fires_edt_disposes_alone(monkeypatch):
    monkeypatch.setattr(ss, "EDT_DISPOSES", dict(ss.EDT_DISPOSES, **{"menu_census.js": 2}))
    assert tags() == {"edt-disposes"}


def test_a_second_kept_defect_fires_kept_defect_alone(monkeypatch):
    monkeypatch.setattr(ss, "KEPT_DEFECTS", dict(ss.KEPT_DEFECTS, **{"menu_census.js": 1}))
    assert tags() == {"kept-defect"}


def test_a_closure_that_stops_at_the_sweep_body_fires_closure_alone(monkeypatch):
    """The two dispose counts necessarily go to zero with the hop, so both pins move with the
    plant -- the idiom this module already uses for a synthetic table's length."""
    monkeypatch.setattr(ss, "HELPER_HOPS", 0)
    monkeypatch.setattr(ss, "EDT_DISPOSES", {name: 0 for name in ss.EDT_DISPOSES})
    monkeypatch.setattr(ss, "KEPT_DEFECTS", {})
    assert tags() == {"closure"}


def test_a_sweep_dismissing_before_it_records_fires_record_first_alone(monkeypatch):
    """The clause section 12 rests on, planted where it actually lives: in the order of two
    statements. `_function_body` is what both the clause and the plant read."""
    real = ss._function_body

    def swapped(text, name):
        body = real(text, name)
        if name != "sweepDialogs" or body is None or "hideDialog(" not in body:
            return body
        return body.replace("var desc = describe(d);", "hideDialog(d); var desc = describe(d);")

    monkeypatch.setattr(ss, "_function_body", swapped)
    assert tags() == {"record-first"}


def test_a_second_spelling_of_findbutton_fires_matchers_alone(monkeypatch):
    real = dict(ss.button_matchers())
    real["window_census.js"] = real["window_census.js"].replace('=== want', '== want')
    monkeypatch.setattr(ss, "button_matchers", lambda: real)
    assert tags() == {"matchers"}


def test_an_underivable_ok_label_fires_ok_label_alone(monkeypatch):
    def boom():
        raise ValueError("the geometry table reads [] for ij1's OK button")
    monkeypatch.setattr(ss, "ok_label", boom)
    assert tags() == {"ok-label"}


def test_a_moved_ok_label_pin_fires_ok_pin_alone(monkeypatch):
    monkeypatch.setattr(ss, "OK_LABEL", " OK ")
    assert tags() == {"ok-pin"}


def test_a_label_the_sweep_does_not_look_for_fires_ok_term_alone(monkeypatch):
    """Pin and plant move together: the question is whether the label is in `CANCEL_ORDER`, not
    whether it matches the pin, and a plant that moved only one of them would ask both."""
    monkeypatch.setattr(ss, "ok_label", lambda: "  ZZ  ")
    monkeypatch.setattr(ss, "OK_LABEL", "  ZZ  ")
    assert tags() == {"ok-term"}


def test_a_label_that_needs_no_trimming_fires_ok_untrimmed_alone(monkeypatch):
    """If ij1's button were `OK` with no spaces the trim would be a decoration, and a clause that
    could not say so would be one too."""
    monkeypatch.setattr(ss, "ok_label", lambda: "OK")
    monkeypatch.setattr(ss, "OK_LABEL", "OK")
    assert tags() == {"ok-untrimmed"}


def test_a_missing_sibling_table_fires_sibling_tables_alone(monkeypatch):
    monkeypatch.setattr(ss, "SIBLING_TABLES", ss.SIBLING_TABLES + 1)
    assert tags() == {"sibling-tables"}


def test_a_moved_sibling_row_count_fires_sibling_rows_alone(monkeypatch):
    monkeypatch.setattr(ss, "SIBLING_ROWS", ss.SIBLING_ROWS + 1)
    assert tags() == {"sibling-rows"}


def test_a_moved_sighting_count_fires_sibling_sightings_alone(monkeypatch):
    monkeypatch.setattr(ss, "SIBLING_SIGHTINGS", ss.SIBLING_SIGHTINGS + 1)
    assert tags() == {"sibling-sightings"}


def test_a_second_descriptor_fires_sibling_descriptor_alone(monkeypatch):
    monkeypatch.setattr(ss, "SIBLING_DESCRIPTOR", "[Something Else]")
    assert tags() == {"sibling-descriptor"}


def test_a_row_taken_after_a_last_sighting_fires_at_risk_alone(monkeypatch):
    monkeypatch.setattr(ss, "SIBLING_AT_RISK", ss.SIBLING_AT_RISK + 1)
    assert tags() == {"at-risk"}


def test_a_table_gaining_or_losing_its_sighting_fires_sighted_tables_alone(monkeypatch):
    monkeypatch.setattr(ss, "SIBLING_SIGHTED_TABLES", ss.SIBLING_SIGHTED_TABLES + 1)
    assert tags() == {"sighted-tables"}


def test_an_unanswered_row_fires_unanswered_alone(monkeypatch):
    monkeypatch.setattr(ss, "SIBLING_UNANSWERED", ss.SIBLING_UNANSWERED + 1)
    assert tags() == {"unanswered"}


def test_a_last_sighting_in_a_timed_out_row_fires_witness_alone(monkeypatch):
    """Only `last_outcome` moves: the aggregates stay exactly where they were, so this asks the
    one question no count above asks."""
    seen = {name: dict(v) for name, v in ss.sibling_sightings().items()}
    for value in seen.values():
        if value["sightings"]:
            value["last_outcome"] = "TIMED OUT"
            break
    monkeypatch.setattr(ss, "sibling_sightings", lambda: seen)
    assert tags() == {"witness"}


def test_the_record_pass_sighting_becoming_readable_fires_record_dlg_alone(monkeypatch):
    monkeypatch.setattr(ss, "record_pass_dlg", lambda: (1, 1, False))
    assert tags() == {"record-dlg"}


def test_a_moved_recorded_defaults_dlg_count_fires_rd_dlg_alone(monkeypatch):
    shorter = ss.recorded_defaults_dlg_rows()[:-1]
    monkeypatch.setattr(ss, "recorded_defaults_dlg_rows", lambda: shorter)
    assert tags() == {"rd-dlg"}


def test_a_sighting_in_a_record_pass_column_fires_rd_column_alone(monkeypatch):
    """Counts preserved: the plant moves which column a cell sits in and nothing else, because
    `rd-dlg` and this clause are two questions about the same list."""
    cells = list(ss.recorded_defaults_dlg_rows())
    cells[0] = cells[0].rsplit(" [", 1)[0] + " [rec_a]"
    monkeypatch.setattr(ss, "recorded_defaults_dlg_rows", lambda: cells)
    assert tags() == {"rd-column"}
