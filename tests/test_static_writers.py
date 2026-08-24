"""The static a row writes and a later row inherits, held to being a derivation.

[#189](https://github.com/aseeber/PyFiji/issues/189) asked which statics the effect reference needs
as columns. `tools/static_writers.py` answers *none*, and the answer rests on two things this module
holds.

THE ARITHMETIC IS THE PROOF, SO IT IS TESTED THREE WAYS
=======================================================
The claim that `ImageConverter.doScaling` moved `8-bit`'s cell is not a reading of the source: the
module rebuilds specimen b from `command_effects.js`'s formulas, applies `reset()`'s one pixel edit,
and converts the stack both ways. It must land on the reference's *input* digest as well as its
output, or a model wrong in a way that cancelled would look right — so
`test_the_model_reproduces_the_input_digest_too` is as load-bearing as the two after-values.
`test_the_two_arms_disagree` is the third: if the arms computed the same digest the whole
attribution would be vacuous while every other test passed.

THE EXPERIMENT IS A SUBTRACTION OF A COMMITTED TABLE
====================================================
The exposure figure — one cell of 292 — comes from the replaced reference's resume boundary, and the
five other pixel cells that moved are excluded by `cell_reproducibility`'s census rather than by
hand. `test_the_residue_survives_only_because_the_census_removes_the_other_five` asserts both
halves: that the raw movers are more than one, and that the census is what reduces them.

WHY SOME TESTS EXPECT TWO TAGS
==============================
`docs/wayfinder/static-writers.tsv` is the derivation, so an `entries` list built to fire the
`vocabulary` or `dead` clause no longer matches what the scan derives and the `asset` clause fires
beside it. Those tests assert the exact pair and say why; `test_the_asset_is_the_derivation` holds
the `asset` clause on its own.
"""
from __future__ import annotations

import csv
import hashlib
import io
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import static_writers as sw                                       # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent

#: The figures the ruling, the ADR and the resolution comment all quote.
CHANGING = 28
OUTLIVING = 13
COVERED = 2
RESIDUE = 1
IDENTITY = 85

# The scan reads ~600 source files and shells out to git twice. Warm the memo once, before any test
# monkeypatches an input, so a patched `old_rows` cannot silently re-run the experiment.
sw.experiment()
sw.checkbox_writes()


@pytest.fixture()
def entries():
    return sw.committed()


@pytest.fixture()
def asset_follows(monkeypatch):
    """Point `committed()` at the derivation, so only the clause under test can fire."""
    monkeypatch.setattr(sw, "committed", lambda: list(csv.DictReader(
        io.StringIO(sw.render(sw.build())), delimiter="\t")))


def tags(rows=None):
    return {f.split(":", 1)[0] for f in sw.findings(rows)}


def arm_where(**over):
    """A stand-in `eight_bit()` with fields replaced. `"True"`/`"False"` name the two arms.

    The two arms are keyed by the booleans themselves, which cannot be keyword arguments -- so
    they are spelled as strings here and translated. And the base dict is taken NOW, before
    `monkeypatch` rebinds the name, or the stand-in calls itself.
    """
    base = dict(sw.eight_bit())
    for key, value in over.items():
        base[{"True": True, "False": False}.get(key, key)] = value
    return lambda: base


# ------------------------------------------------------------------ the census stands as read

def test_the_census_is_green_and_the_counts_are_the_ones_the_ruling_quotes():
    assert sw.findings() == []
    got = sw.counts()
    assert got["changing"] == CHANGING
    assert got["outliving"] == OUTLIVING
    assert got["covered"] == COVERED
    assert got["residue"] == RESIDUE
    assert got["identity"] == IDENTITY


def test_every_changing_write_is_in_the_committed_table(entries):
    assert len(entries) == len(sw.changing())
    assert {e["target"] for e in entries} == {w["target"] for w in sw.changing()}


def test_the_report_prints_and_names_every_verdict_it_has_rows_for(entries):
    text = sw.report()
    for verdict in sorted({e["verdict"] for e in entries}):
        assert verdict in text
    # The figure the refusal of a per-static column turns on: it is printed, never written here.
    assert str(sw.counts()["outliving"]) in text


# ------------------------------------------------------------------ the arithmetic

def test_the_model_reproduces_the_input_digest_too():
    """The control that licenses the other two: the same model, a value taken independently.

    A model that reproduced only the after-values could be wrong in a way that cancelled -- a
    transposed axis, say, which changes both arms identically. The reference committed the input
    digest from a running Fiji's own `stackDigest`, so landing on it is a second measurement.
    """
    committed = sw._PX.search({r["label"]: r for r in sw.rows()}["8-bit"]["obs_b"])
    assert sw.eight_bit()["before"] == committed.group(1)


def test_the_committed_cell_is_the_unscaled_arm_and_the_replaced_one_was_the_scaled():
    arm = sw.eight_bit()
    table = {r["label"]: r for r in sw.rows()}
    old = {r["label"]: r for r in sw.old_rows()}
    assert sw._PX.search(table["8-bit"]["obs_b"]).group(2) == arm[False]
    assert sw._PX.search(old["8-bit"]["obs_b"]).group(2) == arm[True]


def test_the_two_arms_disagree():
    """Without this the attribution is vacuous and every other test still passes."""
    arm = sw.eight_bit()
    assert arm[True] != arm[False]


def test_the_committed_cell_is_a_blank_white_stack():
    """`convertShortToByte`'s else-arm clamps every value over 255, and the specimen has none under.

    Spelled as the digest of the bytes rather than as a constant, so it is a derivation.
    """
    spec = sw.SPEC_B
    flat = hashlib.sha256(b"\xff" * (spec["w"] * spec["h"] * spec["n"])).hexdigest()[:8]
    assert sw.eight_bit()[False] == flat
    assert sw.eight_bit()["flat"] is True


def test_the_display_range_is_what_makes_the_scaled_arm_reachable():
    """`StackConverter` reads the range once, so both arms are functions of it and the pixels.

    A range of 0..65535 collapses the scaled arm onto the specimen's own top byte, which is a
    different digest again -- the point being that the reference's committed `img.dmin`/`img.dmax`
    are load-bearing inputs to this model and not decoration.
    """
    slices = sw.specimen_b()
    wide = dict(sw.SPEC_B, dmin=0)
    narrow = sw.digest_byte(sw.convert_short_to_byte(slices, True))
    try:
        sw.SPEC_B.update(wide)
        assert sw.digest_byte(sw.convert_short_to_byte(slices, True)) != narrow
    finally:
        sw.SPEC_B.update({"dmin": 60000})


# ------------------------------------------------------------------ the experiment

def test_the_replaced_reference_resumed_and_the_current_one_did_not():
    bounds = sw.resume_boundaries()
    assert bounds["old"] > 0
    assert bounds["a"] == 0 and bounds["b"] == 0


def test_the_boundary_falls_between_the_write_and_the_read():
    """The whole experiment: `Conversions...` before the boundary, `8-bit` after it."""
    order = [r["label"] for r in sw.rows()]
    boundary = sw.experiment()["boundary"]
    assert order.index("Conversions...") + 1 <= boundary
    assert order.index("8-bit") + 1 > boundary


def test_the_residue_survives_only_because_the_census_removes_the_other_five():
    exp = sw.experiment()
    assert len(exp["moved"]) > RESIDUE
    assert [label for _, label, _ in exp["residue"]] == ["8-bit"]
    removed = {label for _, label, _ in exp["moved"]} - {"8-bit"}
    assert removed and removed <= sw.census_labels()


def test_the_two_rows_the_ticket_named_beside_it_do_not_read_the_flag():
    """#189's claim, refuted by the experiment rather than by reading the plot code.

    Both rows sit in the tail, so the two references measured them under different values of every
    flag written before the boundary. Their cells are byte-identical, which is what says they read
    none of them.
    """
    order = [r["label"] for r in sw.rows()]
    boundary = sw.experiment()["boundary"]
    table = {r["label"]: r for r in sw.rows()}
    old = {r["label"]: r for r in sw.old_rows()}
    for label in sw.REFUTED:
        assert order.index(label) + 1 > boundary
        assert table[label]["obs_b"] == old[label]["obs_b"]
        assert table[label]["obs_a"] == old[label]["obs_a"]
        # And the refutation is not vacuous by way of the row being excluded some other way.
        assert label not in sw.census_labels()


# ------------------------------------------------------------------ the scan

def test_most_of_the_checkbox_writes_are_the_identity():
    """The narrowing that makes the census small enough to act on."""
    writes = sw.checkbox_writes()
    changing = sw.changing(writes)
    assert len(writes) - len(changing) == IDENTITY
    for write in writes:
        if write not in changing:
            assert write["default"] in ("false", "<none>")


def test_the_scope_split_is_by_where_the_static_is_declared(entries):
    by_target = {e["target"]: e for e in entries}
    assert by_target["ImageConverter.doScaling"]["scope"] == "outside its class"
    assert by_target["Thresholder.fill1"]["scope"] == "its class's other rows"
    assert by_target["Scaler.newWindow"]["scope"] == "its own row"


def test_every_site_points_at_a_line_that_holds_the_write(entries):
    """A citation carrying its own oracle, which is #182's one checkable class of claim."""
    text = sw.sources()
    for entry in entries:
        name, line = entry["site"].rsplit(":", 1)
        body = text[name[:-len(".java")]].splitlines()[int(line) - 1]
        field = entry["target"].split(".", 1)[1]
        assert "getNextBoolean" in body, entry["site"]
        assert field in body or field[0].upper() + field[1:] in body, entry["site"]


def test_the_write_site_the_whole_ruling_turns_on_is_the_one_the_census_names(entries):
    by_target = {e["target"]: e for e in entries}
    site = by_target["ImageConverter.doScaling"]["site"]
    assert site.startswith("Options.java:")
    body = sw.sources()["Options"].splitlines()[int(site.rsplit(":", 1)[1]) - 1]
    assert "ImageConverter.setDoScaling" in body and "gd.getNextBoolean" in body


def test_the_arg_attribution_is_what_gives_the_write_one_label(entries):
    """`ij.plugin.Options` holds seven labels and only one of them reaches this dialog."""
    by_target = {e["target"]: e for e in entries}
    entry = by_target["ImageConverter.doScaling"]
    assert entry["writer"] == "Conversions..."
    assert entry["arg"] == "conv"
    siblings = [r["label"] for r in sw.rows() if r["klass"] == "ij.plugin.Options"]
    assert len(siblings) > 1


def test_only_the_measured_write_carries_the_measured_verdict(entries):
    moved = [e for e in entries if e["verdict"] == "measured: a later cell moved"]
    assert [e["target"] for e in moved] == [sw.MEASURED_FIELD]
    assert moved[0]["instead"].startswith(sw.PURPOSE_BUILT)
    assert (REPO / sw.PURPOSE_BUILT).exists()


def test_covered_is_exactly_the_writers_before_the_boundary(entries):
    order = [r["label"] for r in sw.rows()]
    boundary = sw.experiment()["boundary"]
    for entry in entries:
        before = order.index(entry["writer"]) + 1 <= boundary
        assert (entry["covered"] == "yes") is before, entry["writer"]
    assert sum(1 for e in entries if e["covered"] == "yes") == COVERED


def test_the_hand_written_sites_are_real_files_in_the_pinned_tree():
    assert sw.HAND_WRITES
    for site in sw.HAND_WRITES:
        assert (sw.TREE / site.split(":", 1)[0]).exists(), site


# ------------------------------------------------------------------ one test per clause

def test_the_asset_is_the_derivation(entries):
    bent = [dict(e) for e in entries]
    bent[0]["rows_after"] = str(int(bent[0]["rows_after"]) + 1)
    assert tags(bent) == {"asset"}


def test_a_reference_whose_measured_row_lost_its_pixel_term_is_a_finding(
        monkeypatch, asset_follows):
    table = [dict(r) for r in sw.rows()]
    for row in table:
        if row["label"] == sw.MEASURED_ROW:
            row["obs_b"] = "-"
    monkeypatch.setattr(sw, "rows", lambda path=sw.EFFECTS: table)
    assert tags() == {"measured"}


def test_a_model_that_no_longer_reproduces_the_input_digest_is_a_finding(monkeypatch):
    monkeypatch.setattr(sw, "eight_bit", arm_where(before="deadbeef"))
    assert tags() == {"model"}


def test_an_after_value_the_unscaled_arm_no_longer_computes_is_a_finding(monkeypatch):
    monkeypatch.setattr(sw, "eight_bit", arm_where(**{"False": "deadbeef"}))
    assert tags() == {"arm"}


def test_two_arms_that_compute_the_same_digest_are_a_finding(monkeypatch):
    """The control that keeps the attribution from being vacuous, as a clause."""
    same = sw.eight_bit()[False]
    monkeypatch.setattr(sw, "eight_bit", arm_where(**{"True": same}))
    assert tags() == {"arm"}


def test_an_unscaled_arm_that_is_no_longer_flat_is_a_finding(monkeypatch):
    monkeypatch.setattr(sw, "eight_bit", arm_where(flat=False))
    assert tags() == {"flat"}


def test_a_replaced_reference_with_no_resume_boundary_is_a_finding(monkeypatch):
    monkeypatch.setattr(sw, "resume_boundaries", lambda: {"old": 0, "a": 0, "b": 0})
    assert tags() == {"boundary"}


def test_a_current_half_that_resumed_is_a_finding(monkeypatch):
    bent = dict(sw.resume_boundaries(), a=7)
    monkeypatch.setattr(sw, "resume_boundaries", lambda: bent)
    assert tags() == {"resume"}


def test_a_residue_that_is_not_the_measured_row_alone_is_a_finding(monkeypatch):
    """`pin` fires beside it: `PINS["residue"]` is the same fact counted instead of named."""
    bent = dict(sw.experiment(), residue=[])
    monkeypatch.setattr(sw, "experiment", lambda: bent)
    assert tags() == {"residue", "pin"}


def test_a_tail_that_does_not_account_for_the_reference_is_a_finding(monkeypatch):
    bent = dict(sw.experiment(), tail=1)
    monkeypatch.setattr(sw, "experiment", lambda: bent)
    assert tags() == {"tail"}


def test_a_refuted_row_absent_from_the_references_is_a_finding(monkeypatch):
    monkeypatch.setattr(sw, "REFUTED", ("Not A Row",))
    assert tags() == {"refuted"}


def test_a_refuted_row_whose_cell_moved_after_all_is_a_finding(monkeypatch, asset_follows):
    old = [dict(r) for r in sw.old_rows()]
    for row in old:
        if row["label"] == sw.REFUTED[0]:
            row["obs_b"] = row["obs_b"] + "; img.px=0>1"
    monkeypatch.setattr(sw, "old_rows", lambda: old)
    assert tags() == {"refuted"}


def test_a_verdict_outside_the_vocabulary_is_a_finding(entries):
    bent = [dict(e) for e in entries]
    bent[0]["verdict"] = "it seemed fine"
    # `asset` fires too: the table no longer matches the scan, which is the same defect seen from
    # the other side. Both are asserted so neither can be the only one firing.
    assert tags(bent) == {"vocabulary", "asset"}


def test_a_scope_outside_the_vocabulary_is_a_finding(entries):
    bent = [dict(e) for e in entries]
    bent[0]["scope"] = "somewhere"
    assert tags(bent) == {"vocabulary", "asset"}


def test_a_verdict_no_write_claims_is_a_finding(entries):
    """`dead` and `asset`: dropping the rows that claim a verdict is what makes it dead."""
    doomed = entries[0]["verdict"]
    bent = [dict(e) for e in entries if e["verdict"] != doomed]
    assert tags(bent) == {"dead", "asset"}


def test_a_scope_no_write_claims_is_a_finding(entries):
    doomed = entries[0]["scope"]
    bent = [dict(e) for e in entries if e["scope"] != doomed]
    assert tags(bent) == {"dead", "asset"}


def test_a_corrected_wording_that_came_back_is_a_finding(monkeypatch):
    monkeypatch.setattr(sw, "SPELLED", (("tools/static_writers.py", "MEASURED_ROW"),))
    assert tags() == {"spelled"}


def test_a_corrected_file_that_left_the_tree_is_a_finding(monkeypatch):
    monkeypatch.setattr(sw, "SPELLED", (("src/pyfiji/ij1/gone.py", "anything"),))
    assert tags() == {"spelled"}


def test_a_hand_written_site_naming_a_missing_file_is_a_finding(monkeypatch):
    monkeypatch.setattr(sw, "HAND_WRITES", {"ij/plugin/NoSuchThing.java:1": "invented"})
    assert tags() == {"hand-write"}


def test_a_pin_that_no_longer_holds_is_a_finding(monkeypatch):
    monkeypatch.setattr(sw, "PINS", dict(sw.PINS, changing=CHANGING + 1))
    assert tags() == {"pin"}


# ------------------------------------------------------------------ the refusals, as assertions

def test_no_snapshot_key_of_the_reference_records_any_of_these_statics(entries):
    """The reason a column was even proposed: nothing in `after_all` can say what the flag was."""
    import command_effects_join as join
    keys = {k.lower() for k in join.ALL_KEYS}
    for entry in entries:
        field = entry["target"].split(".", 1)[1].lower()
        assert field not in keys
        assert not any(field in k for k in keys)


def test_the_precondition_already_resets_one_classs_statics_by_reflection():
    """What makes the reset bounded rather than unbounded: the mechanism is already in `reset()`."""
    text = io.open(REPO / "tools" / "command_effects.js", encoding="utf-8").read()
    assert "resetWindowCascade" in text
    assert "xbase" in text and "getDeclaredField" in text


# ------------------------------------------------------------------ the four mutation survivors
# `build/mutate189.py`'s first pass killed 20 of 24. Every one of the four survivors is a finding
# about these tests, and three of them are the same finding: a branch this specimen cannot reach.
# Recorded as tests rather than as an exemption, because a clamp nothing exercises is a clamp that
# could be deleted.

def test_the_scaled_arms_floor_clamp_is_unreachable_for_this_specimen_and_is_still_ij1s():
    """`if (value<0) value = 0` -- specimen b starts at the display minimum, so nothing goes under.

    Deleting the clamp passed all 42 tests. It is not dead code in ij1: a display range whose
    minimum sits *above* some pixel is ordinary, so the branch is exercised here with one.
    """
    slices = [[100, 60000, 65535]]
    assert min(min(px) for px in sw.specimen_b()) >= sw.SPEC_B["dmin"]
    try:
        sw.SPEC_B.update({"dmin": 1000, "dmax": 65535})
        assert sw.convert_short_to_byte(slices, True)[0][0] == 0
    finally:
        sw.SPEC_B.update({"dmin": 60000, "dmax": 65535})


def test_the_unscaled_arm_keeps_255_and_clamps_256():
    """`if (value>255) value = 255` -- strict, and no pixel of specimen b is anywhere near it.

    Turning the comparison inclusive passed all 42 tests, because the two arms are indistinguishable
    on a specimen whose every value is over 60000. A three-pixel slice separates them.
    """
    got = sw.convert_short_to_byte([[254, 255, 256]], False)[0]
    assert got == [254, 255, 255]


def test_neither_of_the_specimens_moduli_ever_wraps_at_this_geometry():
    """Why deleting `% 2000` from the slice-1 formula changes no digest.

    A fact about `command_effects.js`'s specimen and not about this model: the largest
    `5x + 13y` over 96x64 is 1294, under both 2000 and 5536, so **both** moduli are identities
    here. Measuring that is what turned the mutation survivor from a test gap into a property --
    and it is worth knowing about the harness's specimen, which reads as though it wraps.

    The formulas are transcribed with the moduli anyway: the harness has them, and a wider or
    deeper specimen reaches them. This test is the record of which is which.
    """
    w, h, n = sw.SPEC_B["w"], sw.SPEC_B["h"], sw.SPEC_B["n"]
    plane = max(x * 5 + y * 13 for x in range(w) for y in range(h))
    assert plane == 1294
    assert plane < 2000
    assert plane + n * 29 < 5536
    # So slice 1 spans 61000..62294 and the rest 60000..61758: the two ranges OVERLAP and slice 1
    # holds neither the global minimum nor the global maximum, which is the rule the specimen was
    # built to have somewhere to show.
    slices = sw.specimen_b()
    assert min(slices[0]) > min(min(px) for px in slices)
    assert max(slices[0]) < max(max(px) for px in slices)


def test_the_two_halves_are_what_the_resume_reading_comes_from(monkeypatch):
    """Reading the joined env table instead of the halves passed every test: all three say 0.

    The halves are what matter: the joined table is written by the joiner from one half, so a half
    that resumed could hide behind it. A stub that answers differently per path separates them.
    """
    seen = {}

    def stub(path):
        seen[path] = True
        return {sw.RESUMED: "0" if path in sw.ENV_HALVES else "99"}

    monkeypatch.setattr(sw, "env", stub)
    assert sw.resume_boundaries()["a"] == 0
    assert set(seen) == set(sw.ENV_HALVES)
