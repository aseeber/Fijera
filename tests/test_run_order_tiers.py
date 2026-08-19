"""A measured tier must be about the specimens, and nine of them are not — #163.

[#163](https://github.com/aseeber/PyFiji/issues/163) asked which of four rows are tiered
`specimen-dependent` by run order rather than by the specimens. `tools/run_order_tiers.py` is the
answer and it is bigger than four; this is the gate that runs it.

THREE TIERS, AND THE MIDDLE ONE IS WHERE THE INSTRUMENT COULD BE WRONG
======================================================================
`tests/test_claim_audit.py`'s shape, because this tool has the same failure mode: a screen whose
predicate matches nothing passes tier 1 for the wrong reason and stays green forever.

1. **The reference agrees with the census** — the assertion the ticket exists for, in both
   directions: a row that newly reads unlicensed is a finding, and so is a census entry the
   reference no longer earns.
2. **The predicate works** — fired at planted cells, in both directions. The three mechanisms are
   distinguished; the *direction* test that separates a first-invocation window from
   `Salt and Pepper`'s error Log is asserted on both; and the union hole — a differing field neither
   compared pass wrote — is planted rather than argued.
3. **Nothing dropped out of the harvest** — the precondition is read two ways and the readings must
   agree, so the harvest is an oracle and a disagreement must *raise* rather than pick a winner.
   `docs/agents/measuring.md`'s rule: a filter in the walk becomes a silence in the output.
"""
from __future__ import annotations

import copy
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import run_order_tiers as rot                                            # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def rows():
    return rot.read_rows()


@pytest.fixture(scope="module")
def live(rows):
    return rot.audit(rows)


def row(**over):
    """One synthetic reference row. Only the columns this tool reads are populated."""
    base = {"label": "planted", "klass": "ij.plugin.Planted", "tier": "specimen-dependent",
            "outcome_a": "OK", "outcome_b": "OK",
            "after_a": "-", "obs_a": "-", "after_b": "-", "obs_b": "-"}
    base.update(over)
    return base


# ------------------------------------------- 1. the reference agrees with the census
def test_the_check_is_green_and_the_census_is_why(live):
    """`--check` over the committed reference, with the whole census as the message."""
    bad = rot.findings(live)
    assert bad == [], "\n".join(bad)


def test_every_census_entry_is_earned_and_every_flagged_row_is_named(live):
    """The census is exactly the flagged set — neither a superset nor a subset.

    Two failures, not one: an entry nothing earns is a claim about a reference that has changed, and
    a flagged row nobody named is a mechanism nobody has looked at.
    """
    assert set(rot.KNOWN) == set(live.flagged)


def test_every_cause_is_named_with_the_fix_it_implies_and_a_citation(live):
    """A census that merged the three mechanisms would price the repair wrong.

    The citation is asserted as well as the fix: a mechanism named without a line to read it at is a
    claim, and this repository spends most of its ratchets on those.
    """
    assert {e["cause"] for e in rot.KNOWN.values()} <= set(rot.CAUSES)
    for name, why in rot.CAUSES.items():
        assert "FIX:" in why, f"{name} names no fix"
        assert ".js:" in why or ".java:" in why or "env.tsv" in why, f"{name} cites no source"
        assert [l for l, e in rot.KNOWN.items() if e["cause"] == name], f"{name} holds no row"


def test_the_measured_and_the_arithmetic_verdicts_are_the_ones_expected(live):
    """`would_agree` per row, so the arithmetic is asserted and not merely printed.

    Three rows have two passes that both moved something, so three rows have an arithmetic answer;
    everything else is `None`. Pinned by row rather than by count, because the interesting claim is
    *which* rows the arithmetic reaches.
    """
    got = {v.label: v.would_agree for v in live.unlicensed + live.contaminated_cell}
    assert got["New Hyperstack..."] is True
    assert got["Measure..."] is True
    assert got["Make Composite"] is False
    assert {l for l, a in got.items() if a is None} == {
        "Point Tool...", "Brightness/Contrast...", "Window/Level...", "Color Balance...",
        "Threshold...", "Channels Tool...", "Color Picker..."}


def test_the_precondition_terms_name_the_specimens_own_values(live, rows):
    """The union hole, per row: `img.thr` differs because neither compared pass wrote it."""
    by = {v.label: v for v in live.unlicensed}
    assert "img.thr" in by["Brightness/Contrast..."].precondition_terms
    pre, _ = rot.precondition(rows)
    cell = rot.fields({r["label"]: r for r in rows}["Brightness/Contrast..."]["after_b"])
    assert cell["img.thr"] == pre["b"]["img.thr"]
    # `Point Tool...`'s only differing field IS its first-invocation term, so it leaks nothing
    assert by["Point Tool..."].precondition_terms == ()


def test_the_tier_that_stands_is_the_one_whose_residual_survives(live):
    """`Make Composite` is the whole distinction between an unlicensed tier and a dirty cell."""
    stands = {v.label for v in live.contaminated_cell}
    assert stands == {l for l, e in rot.KNOWN.items() if e["stands"]}
    for v in live.contaminated_cell:
        assert v.residual, f"{v.label} stands with an empty residual, which cannot be"
    for v in live.unlicensed:
        assert not v.residual and v.first_invocation


def test_the_one_measured_corrected_tier_is_committed_and_was_unread():
    """`New Hyperstack...` is specimen-dependent in the reference and invariant in the re-drive.

    The same row, two launches, two tiers, and the specimens never changed — which is the only
    measured confirmation this module has, and it was sitting in a committed asset.
    """
    import csv
    import io
    with io.open(REPO / "docs" / "wayfinder" / "recorded-defaults.tsv",
                 encoding="utf-8", newline="") as handle:
        redrive = {r["label"]: r for r in csv.DictReader(handle, delimiter="\t")}
    reference = {r["label"]: r for r in rot.read_rows()}
    assert reference["New Hyperstack..."]["tier"] == "specimen-dependent"
    assert redrive["New Hyperstack..."]["tier"] == "invariant"
    assert "New Hyperstack..." in rot.KNOWN


def test_no_unlicensed_tier_claims_a_measured_correction(live):
    """The module must never say the corrected tier is `invariant` — it has not been measured.

    `would_agree` is arithmetic where both passes ran and `None` where one did not, and the
    docstring says so. Asserted because the tempting sentence is the one that would be wrong.
    """
    for v in live.unlicensed + live.contaminated_cell:
        assert v.would_agree in (True, False, None)
    inert = [v for v in live.unlicensed if v.would_agree is None]
    assert inert, "no row has an inert pass, so the `None` arm is dead and the claim is untested"
    assert "never that the\ncorrected tier is `invariant`" in rot.__doc__


# ------------------------------------------------------- 2. the predicate works
@pytest.mark.parametrize("cell_a,cell_b,extra", [
    # a singleton window the first invocation opened and the second found already there
    ("wins=Results|B&C", "wins=Results", {}),
    # a preference key the first invocation created
    ("prefs=(+.point.size=1)", "prefs=-", {}),
    # a dialog seen on the first pass only
    ("dlg=ColorPicker[CP]", "dlg=-", {}),
    # the union hole: a field NEITHER compared pass wrote, carrying each specimen's precondition
    ("wins=Results|B&C; img.thr=none", "wins=Results; img.thr=61259-62009",
     {"obs_a": "wins=Results>Results|B&C; img.thr=51-199>none"}),
])
def test_a_first_invocation_term_makes_the_tier_unlicensed(cell_a, cell_b, extra):
    planted = row(after_a=cell_a, after_b=cell_b, obs_a=cell_a, obs_b="-")
    planted.update(extra)
    pre, _ = rot.precondition([planted])
    v = rot.classify(planted, pre)
    assert not v.licensed, v


@pytest.mark.parametrize("cell_a,cell_b,obs_a,obs_b", [
    # the direction test: the extra window is on the SECOND pass, so it cannot be a first-invocation
    # term -- this is `Salt and Pepper`, whose 16-bit specimen earned an error Log
    ("wins=Results", "wins=Results|Log", "-", "wins=Results>Results|Log"),
    # both passes moved the field, to different values: a real effect difference
    ("img.px=aaaa1111", "img.px=bbbb2222",
     "img.px=d3ad2131>aaaa1111", "img.px=95e1f19c>bbbb2222"),
    # a window on the a side AND a real effect difference beside it: the tier stands
    ("wins=Results|B&C; img.px=aaaa1111", "wins=Results; img.px=bbbb2222",
     "wins=Results>Results|B&C; img.px=d3ad2131>aaaa1111", "img.px=95e1f19c>bbbb2222"),
])
def test_a_real_effect_difference_keeps_the_tier(cell_a, cell_b, obs_a, obs_b):
    planted = row(after_a=cell_a, after_b=cell_b, obs_a=obs_a, obs_b=obs_b)
    pre, _ = rot.precondition([planted])
    assert rot.classify(planted, pre).licensed


def test_the_direction_is_the_discrimination():
    """`a_side_extra` on the same pair of window lists, both ways round."""
    assert rot.a_side_extra("wins", "Results|B&C", "Results")
    assert not rot.a_side_extra("wins", "Results", "Results|B&C")
    # both sides hold something the other does not: not a first invocation, whatever it is
    assert not rot.a_side_extra("wins", "Results|B&C", "Results|Log")
    assert not rot.a_side_extra("img.thr", "none", "51-199")


def test_a_dialog_or_a_key_on_both_passes_is_not_a_first_invocation_term():
    """The second pass must hold *nothing*, not merely something else.

    Two different dialogs, or two different preference deltas, is a difference in what the command
    did — the first invocation created nothing the second did not also create.
    """
    assert not rot.a_side_extra("dlg", "ColorPicker[CP]", "MessageDialog[Gel Analyzer]")
    assert not rot.a_side_extra("prefs", "(+.point.size=1)", "(+.point.type=0)")
    assert rot.a_side_extra("dlg", "ColorPicker[CP]", "-")
    assert rot.a_side_extra("prefs", "(+.point.size=1)", "-")


#: One value pair per structural field for which `a_side_extra` must answer True. Its keys are
#: asserted equal to `STRUCTURAL` below, which is what stops the set and the branches drifting
#: apart -- #163's mutation pass widened `STRUCTURAL` to a field with no branch and moved no number.
A_SIDE_PROBES = {
    "wins": ("Results|B&C", "Results"),
    "prefs": ("(+.point.size=1)", "-"),
    "dlg": ("ColorPicker[CP]", "-"),
}


def test_structural_and_a_side_extra_agree_on_their_keys():
    assert set(A_SIDE_PROBES) == rot.STRUCTURAL
    for key, (va, vb) in A_SIDE_PROBES.items():
        assert rot.a_side_extra(key, va, vb), key
    for key in ("undo", "nwin", "img.thr", "img.px", "threw"):
        assert key not in rot.STRUCTURAL
        assert not rot.a_side_extra(key, "1", "0")


def test_an_inert_pass_carries_no_evidence_and_no_counterfactual():
    """A pass whose whole observable is `-` must contribute neither a residual nor arithmetic."""
    planted = row(after_a="wins=Results|B&C; img.thr=none",
                  after_b="wins=Results; img.thr=61259-62009",
                  obs_a="wins=Results>Results|B&C; img.thr=51-199>none", obs_b="-")
    pre, _ = rot.precondition([planted])
    v = rot.classify(planted, pre)
    assert v.residual == ()
    assert v.would_agree is None


def test_a_new_unlicensed_row_is_a_finding(live):
    """The planted-defect direction of `--check`: a row nobody has named."""
    planted = rot.classify(row(label="Nobody's Row", after_a="wins=Results|B&C",
                               after_b="wins=Results", obs_a="wins=Results>Results|B&C"),
                           {"a": {}, "b": {}})
    widened = rot.Audit(live.verdicts + (planted,), live.harvest, live.rows)
    bad = rot.findings(widened)
    assert any("NEW UNLICENSED TIER" in b and "Nobody's Row" in b for b in bad), bad


def test_a_dead_census_entry_is_a_finding(live):
    """And the other direction, which is the one a re-take will fire."""
    kept = tuple(v for v in live.verdicts if v.label != "Channels Tool...")
    narrowed = rot.Audit(kept, live.harvest, live.rows)
    bad = rot.findings(narrowed)
    assert any("DEAD CENSUS ENTRY" in b and "Channels Tool..." in b for b in bad), bad
    assert any("this is the win" in b for b in bad), "a re-take must read as a win, not a failure"


def test_a_cause_the_table_does_not_name_is_a_finding(live, monkeypatch):
    """`findings` must read `CAUSES` too, not only the tier-1 test that reads `KNOWN` directly.

    Two readers of one table is not two checks of it — the shape #159 found in its own `CLAIM MOVED`
    branch, and this is the same branch one tool over.
    """
    census = copy.deepcopy(rot.KNOWN)
    census["Point Tool..."]["cause"] = "gremlins"
    monkeypatch.setattr(rot, "KNOWN", census)
    bad = rot.findings(live)
    assert any("UNNAMED CAUSE" in b and "Point Tool..." in b for b in bad), bad


def test_a_verdict_that_moves_is_a_finding(live, monkeypatch):
    """A row that stops standing, or starts, is a change of mechanism and not a detail."""
    census = copy.deepcopy(rot.KNOWN)
    census["Make Composite"]["stands"] = False
    monkeypatch.setattr(rot, "KNOWN", census)
    bad = rot.findings(live)
    assert any("VERDICT MOVED" in b and "Make Composite" in b for b in bad), bad


def test_the_report_runs_and_names_what_it_cannot_see(live, capsys):
    rot.report(live, verbose=True)
    out = capsys.readouterr().out
    assert "what this cannot see" in out
    for label in rot.KNOWN:
        assert label in out
    for cause in rot.CAUSES:
        assert cause in out


# --------------------------------------------- 3. nothing dropped out of the harvest
def test_the_precondition_is_read_twice_and_the_readings_agree(rows):
    """The harvest over the committed reference, and every field is read many times."""
    pre, counts = rot.precondition(rows)
    for which in ("a", "b"):
        assert pre[which], f"specimen {which} harvested nothing"
        assert counts[which]["img.px"] > 50, "a harvest with few readings is not an oracle"
    # the two specimens disagree by construction -- if they agreed the reference proves nothing
    differ = [k for k in pre["a"] if k in pre["b"] and pre["a"][k] != pre["b"][k]]
    assert "img.px" in differ and "img.thr" in differ, differ


def test_a_precondition_that_reads_two_ways_raises(rows):
    """The oracle must refuse, not pick a winner. `img.fi` is why the guard exists."""
    poisoned = list(rows) + [row(after_a="img.px=deadbeef", obs_a="-")]
    with pytest.raises(AssertionError, match="reads two ways"):
        rot.precondition(poisoned)


def test_a_redaction_token_holding_an_angle_bracket_survives_the_split():
    """`<tmp>` contains a `>`, so a naive `before>after` split truncates it.

    Found by the harvest disagreeing with itself. Asserted on the field it was found on.
    """
    planted = row(after_a="img.fi=none", obs_a="img.fi=<tmp>/s.tif|->none")
    pre, _ = rot.precondition([planted])
    assert pre["a"]["img.fi"] == "<tmp>/s.tif|-"


def test_the_prefs_vocabulary_is_spelled_and_not_harvested(rows):
    """`prefs` means two different things in the two columns, so it cannot be harvested from both.

    `obs` carries the digest pair and `afterSide` carries the delta, and the harvest reads only the
    `obs` side of every other field — so `prefs` is skipped there and spelled instead. Asserted for
    **both** specimens, because only one of them happens to have an inert pass that reports it and a
    harvest that is complete for one specimen and not the other is the sort of gap a comparison
    silently absorbs.
    """
    pre, _ = rot.precondition(rows)
    assert pre["a"]["prefs"] == "-"
    assert pre["b"]["prefs"] == "-"


def test_the_pseudo_fields_are_not_read_as_a_before_side(rows):
    """`dlg`, `threw` and `stopped` are written `key=value`, not `key=before>after`."""
    planted = row(after_a="threw=x", obs_a="threw=java.lang.RuntimeException: a>b")
    pre, _ = rot.precondition([planted])
    assert "threw" not in pre["a"]
    assert rot.PSEUDO == {"threw", "dlg", "stopped"}


def test_the_controls_are_left_out_of_the_grading(rows):
    """`<no command>` and `<unrecognised command>` are not commands and must not be graded.

    Both are `invariant` in the committed table, so the tier filter alone excludes them today and
    the name filter looks redundant — asserted so the reason is on record. A control that came
    back specimen-dependent is `pane_tier`'s own loudest failure, and it must not also become a row
    in this census; the planted control is that case.
    """
    by_label = {r["label"]: r for r in rows}
    assert set(rot.CONTROLS) <= set(by_label), "the controls left the reference"
    for name in rot.CONTROLS:
        assert by_label[name]["tier"] == "invariant"
    graded = {v.label for v in rot.audit(rows).verdicts}
    assert not graded & set(rot.CONTROLS)
    broken = row(label=rot.CONTROLS[0], after_a="wins=Results|B&C", after_b="wins=Results",
                 obs_a="wins=Results>Results|B&C")
    graded = {v.label for v in rot.audit(list(rows) + [broken]).verdicts}
    assert not graded & set(rot.CONTROLS)


def test_a_pass_that_did_not_return_ok_is_not_harvested(rows):
    """A THREW or TIMED OUT pass left the state where it liked; its after-values are not a baseline.

    Nothing in the committed table exercises this, so the guard would be inert without a plant — and
    an inert guard is one somebody deletes. Planted as the poison it would let through.
    """
    poison = row(outcome_a="THREW", after_a="img.px=deadbeef", obs_a="-")
    pre, _ = rot.precondition(list(rows) + [poison])
    assert pre["a"]["img.px"] != "deadbeef"
    with pytest.raises(AssertionError, match="reads two ways"):
        rot.precondition(list(rows) + [row(after_a="img.px=deadbeef", obs_a="-")])


def test_every_graded_row_is_specimen_dependent(live, rows):
    """The screen is a ceiling: it may only ever look at rows already tiered against them."""
    tier_of = {r["label"]: r["tier"] for r in rows}
    for v in live.verdicts:
        assert tier_of[v.label] == "specimen-dependent"
    assert len(live.verdicts) == sum(
        1 for r in rows if r["tier"] == "specimen-dependent" and r["label"] not in rot.CONTROLS)
