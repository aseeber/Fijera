"""#178: the channel with no owner, the witness with no reader, and the reset that was refused.

Six tiers, and the order is the argument:

1. **the reader** -- the value was committed all along and the joined table's union is why nobody
   could see it
2. **the trajectory is classified, not counted** -- a race is not a movement and neither is a
   change of reader
3. **a normalisation could not have held** -- four launches, and no two of them the same desktop
4. **the witness lied, and the other launch is the proof**
5. **the two rows** -- what the reader row's cell is, and why the door row stays in the walk
6. **the instrument's hygiene** -- the harness change, the refusals, and the ratchets that hold
   another module to its correction
7. **one test per clause** -- [#213](https://github.com/aseeber/PyFiji/issues/213). Tiers 1 to 6
   assert what the halves say; tier 7 asserts that `findings()` would *notice* if they stopped
   saying it. Before #213 the whole of tier 7 was `assert found == []`, which #180 measured as
   18 clauses no test could tell from being deleted.
"""
from __future__ import annotations

import io
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                      # noqa: E402
import outside_jvm as oj                                         # noqa: E402
import run_order_tiers as rot                                    # noqa: E402
import settle_and_sweep as ss                                    # noqa: E402
import unreset_channel as uc                                     # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
HARNESS = REPO / "tools" / "command_effects.js"

#: The derivation, read once at import so a monkeypatched reader can be built **from** it rather
#: than instead of it -- `test_outside_jvm._AUTHORED`'s idiom. A planted trajectory that replaced
#: the real one would move every count at once and no test could say which clause it was testing.
_TRAJECTORY = tuple(uc.trajectory())
_TABLE = tuple(uc.table())


def harness_code_lines() -> list[str]:
    """The harness's *code* lines only.

    #175 hit this with `MN_GETHMENU`, #176 with `Java.extend`, #177 with a flag name: a string a
    header documents is still in the file, so a search over the whole text finds the comment and
    calls it the code. Search code; assert the comment separately.
    """
    out = []
    for line in io.open(HARNESS, encoding="utf-8").read().splitlines():
        stripped = line.strip()
        if stripped.startswith("//") or not stripped:
            continue
        out.append(line)
    return out


# ---------------------------------------------------------------- 1. the reader
def test_the_value_was_committed_all_along_on_every_snapshotting_row():
    """The point of the ticket: nothing had to be measured, only read."""
    for name in ("a", "b"):
        rows = uc.half(name)
        assert len(rows) == uc.ROWS_PER_HALF
        present = sum(1 for r in rows if uc.reading(r) is not None)
        assert present == uc.ROWS_PER_HALF - uc.NO_SNAPSHOT_PER_HALF
    assert uc.READINGS == 840


def test_the_joined_table_hides_it_on_the_one_row_that_reads_the_channel():
    """`afterSide`'s union is what a row MOVED, so a reader cannot appear in it."""
    carrying = [label for label, _ in uc.cells_carrying_key()]
    assert len(carrying) == 4
    assert uc.DOOR[0] in carrying, "the row that writes the channel is in the union"
    assert uc.READER[0] not in carrying, "the row that reads it cannot be"


def test_the_four_rows_that_do_carry_it_are_named_rather_than_counted():
    assert [label for label, _ in uc.cells_carrying_key()] == [
        "Neuron (5 channels)", "Home", "Copy to System", "Start Animation [\\]"]


# ---------------------------------------------------------------- 2. classified, not counted
def test_every_movement_lands_in_a_named_kind():
    for m in uc.trajectory():
        assert m["kind"] in uc.KINDS


def test_a_race_and_a_recovery_are_not_movements_of_the_channel():
    """The value either side of the race is the same, which is what makes it a failed reading."""
    tr = uc.trajectory()
    races = [m for m in tr if m["kind"] == "race"]
    recovered = [m for m in tr if m["kind"] == "recovered"]
    assert len(races) == uc.RACES == 1
    assert len(recovered) == 1
    assert races[0]["to"].startswith("ERR:")
    assert recovered[0]["to"] == races[0]["from"], "recovered to what stood before the race"


def test_the_reset_move_is_between_rows_and_the_door_move_is_inside_one():
    """`changed` is the discriminator, and it lands right in both directions."""
    for m in uc.trajectory():
        if m["kind"] == "reset":
            assert m["in_changed"] == "no"
            assert int(m["row"]) == uc.RESET_ROW
        if m["kind"] == "door":
            assert m["in_changed"] == "yes"
            assert m["label"] == uc.DOOR[0]


def test_the_door_is_derived_from_outside_jvms_narrowing_and_not_from_a_list():
    assert uc.clipboard_classes() == {
        k for k, v in oj.EXIT_SITES.items() if "clipboard" in v}
    assert "ij.plugin.Clipboard" in uc.clipboard_classes()
    door_rows = [r for r in uc.half("a") if uc.reaches_door(r)]
    assert {r["label"] for r in door_rows} == {uc.READER[0], uc.DOOR[0]}


def test_the_unattributable_moves_are_on_classes_with_no_clipboard_door():
    moves = [m for m in uc.trajectory() if m["kind"] == "unattributable"]
    assert len(moves) == uc.UNATTRIBUTABLE == 2
    for m in moves:
        assert m["klass"] not in uc.clipboard_classes()
        assert m["in_changed"] == "yes", "inside a measured window, which is what makes it sharp"


# ---------------------------------------------------------------- 3. no two desktops the same
def test_four_launches_and_the_carry_is_the_contamination_reproduced():
    """Both b launches inherit the a launch's crop at row 1, before any command runs."""
    assert uc.CARRY["b"] == "image:16x16:" + uc.CROP["a"]
    assert uc.FIRST_RUN["b"]["carry"] == uc.CARRY["b"]
    assert uc.CARRY["a"] != uc.FIRST_RUN["a"]["carry"], "and the a carry is whatever was there"


def test_no_two_of_the_four_launches_failed_the_same_way():
    """The reason a normalisation could not have held, as arithmetic."""
    shapes = {
        ("run1", "a"): (uc.FIRST_RUN["a"]["unattributable"], uc.FIRST_RUN["a"]["race"],
                        uc.FIRST_RUN["a"]["ownership"]),
        ("run1", "b"): (uc.FIRST_RUN["b"]["unattributable"], uc.FIRST_RUN["b"]["race"],
                        uc.FIRST_RUN["b"]["ownership"]),
        ("committed", "pair"): (uc.UNATTRIBUTABLE, uc.RACES, uc.OWNERSHIP),
    }
    assert len(set(shapes.values())) == 3


@pytest.mark.skipif(not (uc.FIRST_RUN_DIR / "command-effects.a.tsv").exists(),
                    reason="the first run's halves were never committed; check() says so too")
def test_the_first_run_re_derives_while_its_untracked_halves_are_on_disk():
    got = uc.summarise(uc.FIRST_RUN_DIR)
    for name in ("a", "b"):
        for key, want in uc.FIRST_RUN[name].items():
            assert got[name][key] == want, (name, key)


# ---------------------------------------------------------------- 4. the witness lied
def test_half_the_readings_are_the_value_the_next_launch_disproves():
    total = sum(uc.OWNED.values())
    assert total == 426
    assert total * 2 > uc.READINGS, "more than half"
    for name in ("a", "b"):
        assert uc.census(name)["owned, rendered null"] == uc.OWNED[name]


def test_the_cross_process_read_is_the_proof_and_it_is_one_equality():
    published, last, carried = (v for _, v in uc.published_bytes())
    assert published == "image:16x16:" + uc.CROP["a"]
    assert last == uc.OWNED_VALUE, "the owning JVM kept reading null to the end of its launch"
    assert carried == published, "and the next process read the bytes back"


def test_an_ownership_flip_changes_the_reader_and_not_the_content():
    """Absent from the committed pair; present in the first run, which is why it has a kind."""
    assert uc.OWNERSHIP == 0
    if not (uc.FIRST_RUN_DIR / "command-effects.b.tsv").exists():
        pytest.skip("the first run's halves were never committed")
    flips = [m for m in uc.moves("b", uc.FIRST_RUN_DIR) if m["kind"] == "ownership"]
    assert len(flips) == 1
    flip = flips[0]
    assert flip["from"] == uc.OWNED_VALUE
    assert flip["to"] == "image:16x16:" + uc.CROP["b"], "the digest that launch published"
    assert flip["in_changed"] == "no", "between rows, so no row is responsible"
    assert int(flip["row"]) == uc.CHOOSER[1], "and it is #177's chooser row"


def test_the_two_modules_count_rows_the_same_way():
    """One table, two readers: an index convention that drifts makes both of them wrong."""
    assert ss.CHOOSER_INDEX == uc.CHOOSER[1]
    assert ss.corpus_index(uc.CHOOSER[0]) == uc.CHOOSER[1]
    for label, idx in (uc.READER, uc.DOOR, uc.CHOOSER):
        assert uc.half("a")[idx - 1]["label"] == label


# ---------------------------------------------------------------- 5. the two rows
def test_the_reader_rows_two_arms_differ_by_the_desktop_and_not_the_specimen():
    a, b = uc.half("a")[uc.READER[1] - 1], uc.half("b")[uc.READER[1] - 1]
    assert a["label"] == b["label"] == uc.READER[0]
    assert a["changed"] == "wins", "text on the clipboard opened an Editor and moved one field"
    assert "img.px" in b["changed"], "an image on the clipboard opened a whole image"
    assert uc.CROP["a"] in b["obs"], "and the pixels are the OTHER specimen's"


def test_the_run_order_census_still_owns_the_reader_row_under_the_named_cause():
    assert rot.KNOWN[uc.READER[0]]["cause"] == "a channel outside the JVM"


def test_the_door_row_is_not_excluded_and_its_own_cell_reproduces():
    for name, crop in uc.CROP.items():
        row = uc.half(name)[uc.DOOR[1] - 1]
        assert row["label"] == uc.DOOR[0]
        assert row["outcome"] == "OK", "not NOT RUN, which is what excluded() reads as"
        assert uc.reading(row) == "image:16x16:" + crop


# ---------------------------------------------------------------- 6. hygiene
def test_the_getter_names_the_object_that_returned_null_instead_of_asserting_a_state():
    code = "\n".join(harness_code_lines())
    assert 'return "image:null@" + t.getClass().getName();' in code
    assert 'return "image:null";' not in code, "the bare state is gone from the code"


def test_the_read_retries_a_lost_race_and_counts_it_where_a_count_belongs():
    code = "\n".join(harness_code_lines())
    assert "SYSCLIP_TRIES" in code and "SYSCLIP_RETRY_MS" in code
    assert "sysclipRetries++" in code and "sysclipGaveUp++" in code
    whole = io.open(HARNESS, encoding="utf-8").read()
    assert 'env("OS clipboard reads that lost a race"' in whole, "the env table is where it goes"


def test_the_harness_still_never_writes_the_operators_clipboard():
    """The one thing #156's human refused, asserted over code rather than over a comment."""
    code = "\n".join(harness_code_lines())
    assert "setContents" not in code
    assert "getSystemSelection" not in code
    assert "getSystemClipboard" in code, "it reads, and only reads"


def test_the_refuted_prescription_is_pinned_from_both_sides():
    src = (REPO / "tools" / "run_order_tiers.py").read_text(encoding="utf-8")
    assert uc.REFUTED_FIX not in src, "the live form of the prescription is gone"
    cause = rot.CAUSES["a channel outside the JVM"]
    assert uc.REFUTED_BY in cause, "and the correction names the module that made it"


def test_producing_the_key_would_turn_a_refusal_into_an_assertion_about_the_desktop():
    assert uc.KEY in cs.OBSERVABLE_KEYS
    assert uc.KEY not in cs.PRODUCED
    for label, _ in uc.cells_carrying_key():
        row = next(r for r in oj.effects() if r["label"] == label)
        for side in ("after_a", "after_b"):
            keys = {k for k, _ in cs.cell_keys(row[side])}
            assert not keys <= cs.PRODUCED, "so `observable` raises rather than comparing"


def test_the_measured_objection_that_failed_is_recorded_as_having_failed():
    """A refusal that leans on an unmeasured objection is the thing this repo keeps catching."""
    assert uc.FLAVOURS_NAMEABLE == uc.FLAVOURS, "the restore is not lossy, so that is not the reason"
    doc = (REPO / "docs" / "wayfinder" / "the-unreset-channel.md").read_text(encoding="utf-8")
    assert "did not survive" in doc


def test_the_asset_re_derives_and_the_check_is_green():
    found, unchecked = uc.check()
    assert found == []
    assert unchecked, "and it says out loud what it cannot check"
    assert [dict(r) for r in uc._read_asset()] == [dict(r) for r in uc.table()]
    assert uc.digest_of() == uc.DIGEST


def test_the_instrument_is_ahead_of_its_table_and_says_so():
    """Goes red the day #209 re-drives, which is better than going stale."""
    found, unchecked = uc.check()
    assert any("ahead of its table" in u for u in unchecked)
    for name in ("a", "b"):
        assert all(uc.OWNED_VALUE == v or "@" not in (v or "")
                   for v in (uc.reading(r) for r in uc.half(name)) if v), \
            "no committed reading carries the new encoding yet"


def test_the_report_and_the_complaint_list_are_two_different_functions():
    """The rename #213 needed: `findings()` is the complaint list everywhere in this tree, and
    this was the one tool where it returned prose -- which is also the one tool whose eighteen
    clauses were all still inline in `check()`. `check_clauses.SEAM` looks for the name."""
    assert isinstance(uc.findings(), list)
    assert all(isinstance(f, str) for f in uc.findings())
    assert all(isinstance(t, str) and isinstance(lines, list) for t, lines in uc.sections())
    assert uc.check() == (uc.findings(), uc.unchecked())


# ------------------------------------------------- 7. one test per clause (#213)
#
# `docs/agents/testing-instruments.md`: a test asserting a non-zero exit -- or, weaker still,
# `found == []` -- cannot tell one clause from another. Every test below plants a fault **only one
# clause catches** and asserts that clause's tag, so deleting the clause turns its own test red
# rather than nothing at all.


def tags() -> set[str]:
    """The tag of every clause that fired, so a test names the clause and not the exit code."""
    return {f.split(":", 1)[0] for f in uc.findings()}


def plant_trajectory(monkeypatch, moves: list[dict[str, str]]) -> None:
    """Make `findings()` read a doctored trajectory, with the asset comparison held still.

    `table()` **is** `trajectory()`, so a planted trajectory also makes the committed asset fail
    to re-derive -- a second clause, and not the one under test. Holding `table()` at the real
    derivation is what keeps the plant to one clause; a plant that moved both would be asserting
    the tag of whichever clause happened to come first.
    """
    monkeypatch.setattr(uc, "trajectory", lambda base=uc.WAYFINDER: [dict(m) for m in moves])
    monkeypatch.setattr(uc, "table", lambda: [dict(r) for r in _TABLE])


# --- the trajectory and its kinds

def test_a_movement_count_off_its_pin_fires_moves_alone(monkeypatch):
    """Any of the six kinds; `unattributable` is the one the whole ruling is about."""
    monkeypatch.setattr(uc, "UNATTRIBUTABLE", uc.UNATTRIBUTABLE + 1)
    assert tags() == {"moves"}


def test_a_moved_carry_value_fires_carry_alone(monkeypatch):
    """What a launch inherited before it ran a command: if that moved, the halves were re-driven."""
    monkeypatch.setattr(uc, "CARRY", dict(uc.CARRY, a="text:planted0"))
    assert tags() == {"carry"}


def test_a_reset_move_away_from_the_door_row_fires_reset_row_alone(monkeypatch):
    """The flush follows the door row, and that adjacency is the argument that `reset()` did it."""
    monkeypatch.setattr(uc, "RESET_ROW", uc.RESET_ROW + 1)
    assert tags() == {"reset-row"}


def test_a_second_row_reaching_the_door_fires_second_door_alone(monkeypatch):
    """`outside_jvm.ARMS` said one row reaches the write door; a second one is a finding about
    the narrowing rather than about this table."""
    moves = [dict(m) for m in _TRAJECTORY]
    for m in moves:
        if m["kind"] == "door":
            m["label"] = "Nonesuch"
    plant_trajectory(monkeypatch, moves)
    assert tags() == {"second-door"}


# --- the census over one half

def test_a_moved_owned_reading_count_fires_owned_alone(monkeypatch):
    monkeypatch.setattr(uc, "OWNED", dict(uc.OWNED, a=uc.OWNED["a"] + 1))
    assert tags() == {"owned"}


def test_a_moved_no_snapshot_count_fires_no_snapshot_alone(monkeypatch):
    """The denominator of every count here, which is why it is pinned rather than derived twice."""
    monkeypatch.setattr(uc, "NO_SNAPSHOT_PER_HALF", uc.NO_SNAPSHOT_PER_HALF + 1)
    assert tags() == {"no-snapshot"}


def test_a_half_of_another_length_fires_half_rows_alone(monkeypatch):
    monkeypatch.setattr(uc, "ROWS_PER_HALF", uc.ROWS_PER_HALF + 1)
    assert tags() == {"half-rows"}


def test_a_moved_row_label_fires_row_label_alone(monkeypatch):
    """Row numbers here are 1-based over the whole walk, controls included, so a corpus that
    grew a row silently re-points every index in this module."""
    monkeypatch.setattr(uc, "READER", ("Nonesuch", uc.READER[1]))
    assert tags() == {"row-label"}


def test_a_text_value_nobody_named_fires_unknown_text_alone(monkeypatch):
    """`FOREIGN_TEXT` is a list rather than a count so that a fourth foreign value is a finding
    and not a bigger number -- planted by shortening the list to one."""
    monkeypatch.setattr(uc, "FOREIGN_TEXT", uc.FOREIGN_TEXT[:1])
    assert tags() == {"unknown-text"}


# --- the correction this module holds another module to, from both sides

def test_the_refuted_prescription_coming_back_fires_refuted_live_alone(monkeypatch):
    """Planted with a string that IS in `run_order_tiers.py`, so the clause is exercised against
    a real read of a real file rather than against a stubbed one."""
    monkeypatch.setattr(uc, "REFUTED_FIX", "a channel outside the JVM")
    assert tags() == {"refuted-live"}


def test_the_correction_losing_this_modules_name_fires_refuted_correction_alone(monkeypatch):
    """The negative pin only says the old prescription is gone; this one says the correction is
    still there, and an exemption nothing revokes outlives its reason."""
    monkeypatch.setattr(uc, "REFUTED_BY", "nonesuch_module")
    assert tags() == {"refuted-correction"}


# --- what a port sees

def test_the_key_joining_produced_fires_produced_alone(monkeypatch):
    """The valve #156 built: producing `sysclip` turns four rows' honest refusal into a
    comparison against whatever the operator last copied."""
    monkeypatch.setattr(cs, "PRODUCED", cs.PRODUCED | {uc.KEY})
    assert tags() == {"produced"}


def test_the_reader_row_carrying_the_key_fires_reader_carries_alone(monkeypatch):
    """It reads; it does not write. If it appears in the joined union its own command moved the
    channel, which would retire the whole `the reader cannot show it` half of the ruling."""
    monkeypatch.setattr(uc, "cells_carrying_key",
                        lambda: [(uc.READER[0], "ij.plugin.Clipboard")])
    assert tags() == {"reader-carries"}


def test_the_two_modules_disagreeing_on_a_row_index_fires_index_alone(monkeypatch):
    """One table, two readers. Planted on the *other* module, which is the direction that
    matters: this clause exists so a change over there cannot pass unnoticed over here."""
    monkeypatch.setattr(ss, "CHOOSER_INDEX", ss.CHOOSER_INDEX + 1)
    assert tags() == {"index"}


# --- the first run, and the asset

def test_a_first_run_summary_off_its_pin_fires_first_run_alone(monkeypatch):
    """Pointed at the committed halves rather than at `build/cef185`, which is what makes this
    test say the same thing on a fresh clone: #180 measured this clause reading *hotter* where
    the untracked directory is present, so a plant that needed it would be an environment test."""
    monkeypatch.setattr(uc, "FIRST_RUN_DIR", uc.WAYFINDER)
    assert tags() == {"first-run"}


def test_an_absent_asset_fires_asset_missing_alone(monkeypatch, tmp_path):
    monkeypatch.setattr(uc, "ASSET", tmp_path / "unreset-channel.tsv")
    assert tags() == {"asset-missing"}


def test_a_hand_edited_asset_fires_asset_digest_alone(monkeypatch):
    monkeypatch.setattr(uc, "DIGEST", "00" * 32)
    assert tags() == {"asset-digest"}


def test_an_asset_that_no_longer_re_derives_fires_asset_rederive_alone(monkeypatch):
    """The digest and the re-derivation are two questions: a table can hash to its pin and still
    disagree with what the halves now say, which is the case the pin alone cannot see."""
    stale = [dict(r) for r in uc._read_asset()]
    stale[0]["why"] = "planted"
    monkeypatch.setattr(uc, "_read_asset", lambda: stale)
    assert tags() == {"asset-rederive"}
