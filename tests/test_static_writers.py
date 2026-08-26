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
#:
#: **28 -> 26 and 13 -> 11 by [#223](https://github.com/aseeber/PyFiji/issues/223)**, and the two
#: that left were never writes: `Thresholder.java:183-184` assigns to method-locals shadowing the
#: statics of the same name. Both had been among the eleven the census called `unmeasured`, so a
#: sixth of that population was an artefact of the scan and not a gap in the evidence. These pins
#: went DOWN, which a census is least likely to notice on its own.
CHANGING = 26
OUTLIVING = 11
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
    assert by_target["GelAnalyzer.invertPeaks"]["scope"] == "its class's other rows"
    assert by_target["Scaler.newWindow"]["scope"] == "its own row"
    # **`Thresholder.fill1` used to stand for the middle case and is no longer in the census at
    # all** — #223 found that `Thresholder.java:183` assigns to a method-local shadowing the
    # static, so the row recorded a write that does not happen. Replaced rather than deleted, so
    # the three-way split keeps a witness each.
    assert "Thresholder.fill1" not in by_target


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


# ------------------------------------------------------------------ #223's clauses
# Each plants a fault only its own clause catches, per docs/agents/testing-instruments.md.

def test_a_measured_write_that_gains_a_namer_is_a_finding(monkeypatch):
    """The `bound` clause, and it guards the argument that licenses `AUTHORED`.

    Six verdicts are authored rather than derived, and the licence is that the obvious
    derivation -- which later rows' classes NAME the field -- scores **zero** for both writes
    this census has measured, including the one that moved a cell 292 rows on. If that stops
    being true the licence weakens and somebody should re-open the question instead of
    inheriting the answer, so the control is asserted rather than told.
    """
    fresh = sw.build()
    for entry in fresh:
        if entry["verdict"].startswith("measured:"):
            entry["named_by"] = 3
            break
    monkeypatch.setattr(sw, "build", lambda: fresh)
    assert tags() == {"bound", "asset"}


def test_a_shadowed_site_the_pin_does_not_name_is_a_finding(monkeypatch):
    """The `shadow` clause. An exclusion nothing counts is how a scan quietly narrows, and this
    one removed two rows that had been in the census for two tickets."""
    monkeypatch.setattr(sw, "SHADOWED", ("Thresholder.java:183",))
    assert "shadow" in tags()


def test_the_shadow_check_removes_exactly_the_two_writes_that_do_not_happen():
    """And the other direction: the check must still FIRE. A regex that stopped matching would
    put both rows back and every count would move with them, which the pins would catch -- but
    not as a shadow finding, which is the one that says why."""
    body = sw.sources()["Thresholder"]
    for line in (183, 184):
        pos = sw._site_offset(body, {"site": "Thresholder.java:%d" % line})
        field = "fill1" if line == 183 else "fill2"
        assert sw._shadowed(body, field, pos), line
    # The static exists, so this is shadowing and not a missing field.
    assert ("Thresholder", "fill1") in sw.boolean_statics(sw.sources())
    assert "Thresholder.fill1" not in {e["target"] for e in sw.build()}


def test_an_authored_entry_with_no_write_to_land_on_is_a_finding(monkeypatch):
    """One half of the `authored` clause: an entry that no longer matches a write is a claim
    nothing checks."""
    monkeypatch.setattr(sw, "AUTHORED", dict(sw.AUTHORED,
                                             **{"Nowhere.field": ("no later reader", "-", "x")}))
    assert "authored" in tags()


def test_an_escaping_write_nothing_has_ruled_is_a_finding(monkeypatch):
    """The other half, and the one that matters: a NEW write outside the experiment's prefix with
    no ruling. That is precisely the state `unmeasured` used to hide -- a verdict that named the
    evidence and said nothing about the write -- so it has to be a red rather than a default.
    """
    thinner = {k: v for k, v in sw.AUTHORED.items() if k != "Prefs.intelByteOrder"}
    monkeypatch.setattr(sw, "AUTHORED", thinner)
    assert "authored" in tags()
    # And the placeholder is legal but loud, so nothing ships a quiet wrong answer.
    row = [e for e in sw.build() if e["target"] == "Prefs.intelByteOrder"][0]
    assert row["verdict"] in sw.VERDICTS
    assert "NOTHING HAS RULED THIS" in row["instead"]


def test_a_prefs_verdict_whose_writer_records_no_prefs_term_is_a_finding(monkeypatch):
    """The `prefs` clause -- the half `escapes_to_prefs` cannot assume.

    The source reading says the flag is folded into a `Prefs.set`; only the committed cell says
    the reference actually recorded it. Without this the verdict would rest on the reading alone,
    which is the shape this repository distrusts.
    """
    table = [dict(r) for r in sw.rows()]
    for row in table:
        if row["label"] == "Gel Analyzer Options...":
            row["after_a"] = row["after_b"] = "-"
    monkeypatch.setattr(sw, "rows", lambda path=sw.EFFECTS: table)
    assert "prefs" in tags()


def test_the_prefs_escape_is_the_three_gel_fields_and_not_the_method_that_merely_sets_one():
    """`escapes_to_prefs` traces the FIELD to the value, not the method to `Prefs.set`.

    The weaker test caught `Prefs.intelByteOrder` too, because `Options.io()` sets an unrelated
    `options.ext` in the same method and the writer's cell carries a `prefs` term for it -- both
    halves would have looked like corroboration for a claim that is false.
    """
    escaping = {w["target"] for w in sw.changing(sw.checkbox_writes()) if sw.escapes_to_prefs(w)}
    assert escaping == {"GelAnalyzer.invertPeaks", "GelAnalyzer.labelWithPercentages",
                        "GelAnalyzer.uncalibratedOD"}
    assert "Prefs.intelByteOrder" not in escaping


def test_a_holds_value_outside_the_vocabulary_is_a_finding(monkeypatch):
    """The `vocabulary` clause, extended to the second axis. `HOLDS` exists because nine of the
    eleven verdicts #223 reviewed stated a property of the application where only a property of
    this sweep had been shown."""
    # `committed`, not `build` -- the vocabulary clauses read the COMMITTED table, which is the
    # surface a hand edit to the .tsv would land on and the one worth guarding.
    entries = [dict(e) for e in sw.committed()]
    entries[0]["holds"] = "whenever"
    assert "vocabulary" in tags(entries)


def test_every_verdict_and_every_holds_value_is_claimed_by_some_write(entries):
    """A vocabulary value nothing claims is one nobody can tell from a deletion -- the `dead`
    clause's question, asked of the new values too."""
    assert {e["verdict"] for e in entries} == set(sw.VERDICTS)
    assert {e["holds"] for e in entries} <= set(sw.HOLDS)
    assert "unmeasured" not in {e["verdict"] for e in entries}
