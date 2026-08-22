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
