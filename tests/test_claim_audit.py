"""No file may tell a reader a refusal is live when the code says it is not.

[#124](https://github.com/aseeber/PyFiji/issues/124) is
[#117](https://github.com/aseeber/PyFiji/issues/117)'s argument one artifact over: the
habit — *re-point the claim when the answer arrives* — has a record, and it is not a good
one. `tools/claim_audit.py` is the mechanism; this is the gate that runs it.

THREE TIERS, AND THE MIDDLE ONE IS THE POINT
============================================
Deliberately `tests/test_redaction.py`'s shape, because the two tools have the same
failure mode and it is not the one people expect.

1. **The tree agrees with itself** — the assertion the ticket exists for.
2. **The instrument works** — the rule is fired at planted prose, in both directions:
   a false claim must be caught, and the four idioms measured to be *legitimate* must
   not be. A sweep whose regex matches nothing passes tier 1 for the wrong reason and
   stays green forever after. Tier 2 includes the three false statements #96 found by
   hand, transcribed from `3f7f5e2^`, which is what turns "it would have caught them"
   into a measurement.
3. **Nothing dropped out of the walk** — the file that would not decode, and the bound
   on what the rule cannot resolve. A candidate the tool declines to judge must be
   *counted*, not silently omitted: `docs/agents/measuring.md`'s rule that a filter in
   the walk becomes a silence in the output.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import claim_audit as ca                                          # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent


# ------------------------------------------------- 1. the tree agrees with itself
def test_no_committed_file_claims_a_refusal_the_code_has_retired():
    """Every tracked text file, against the live refusal tables.

    The message names file, line, the class claimed and the module that transcribes it,
    because *"the claim audit failed"* sends the next person to read this test instead
    of to the sentence that lies.
    """
    result = ca.audit()
    assert result.checked > 100, f"only {result.checked} files read — is `git ls-files` working?"
    assert not result.findings, (
        "committed prose claims a live refusal the code has retired:\n"
        + "\n".join(f"  {f.where()}  waits on `{f.target}` — but "
                    f"{f.module} transcribes it and no live table names it\n"
                    f"      {f.line.strip()[:100]}"
                    for f in result.findings))


def test_the_triage_list_has_not_widened():
    """The bound, and the only thing standing between a ratchet and a wish.

    `TRIAGE_CEILING` is a count of candidates the rule **cannot** resolve, not of
    defects. It goes up when somebody writes an unnumbered deferral and down when
    somebody retires one; either way the diff shows it, which is the whole of what a
    ratchet buys. The number is meaningless without the census beside it, so
    `claim_audit.TRIAGE_ADMITS` records what it admits today and this asserts both.
    """
    result = ca.audit()
    assert len(result.triage) <= ca.TRIAGE_CEILING, (
        f"{len(result.triage)} unresolvable deferrals, ceiling {ca.TRIAGE_CEILING}. "
        f"Either name the ticket in the sentence, or raise the ceiling in "
        f"tools/claim_audit.py and update TRIAGE_ADMITS beside it:\n"
        + "\n".join(f"  {t.where()}  [{t.idiom}]  {t.line.strip()[:90]}"
                    for t in result.triage[:20]))
    assert sum(ca.TRIAGE_ADMITS.values()) == ca.TRIAGE_CEILING, (
        "TRIAGE_ADMITS and TRIAGE_CEILING disagree, so the ceiling no longer records "
        "what it admits — which is the one thing that makes a widening visible")


# ------------------------------------------------- 2. the instrument works
#: **The three false statements #96 found by hand**, transcribed from `3f7f5e2^` —
#: `src/pyfiji/ij1/__init__.py`, `tests/test_concatenator.py` and
#: `src/pyfiji/ij1/menus.py` as they stood before the sweep corrected them.
#:
#: They are the ticket's acceptance criterion and they do **not** all land in the same
#: pane, which is the finding this file exists to make legible rather than to hide. The
#: first two name a mechanism, so the rule resolves them against the live tables and the
#: gate fails. The third names none — deferring the jar, LUT and macro rows to tickets it
#: does not number asserts no predicate any oracle can evaluate, offline or online — so it
#: lands in the triage list, where a human reads it. See `claim_audit`'s docstring.
#:
#: **Every specimen below is assembled from halves**, for the reason
#: `tests/test_redaction.py` assembles its own and `tools/claim_audit.py` assembles its
#: patterns: so that this file is auditable by the rules it is testing. Written out
#: longhand, tier 2's fixtures would fail tier 1 — which is what the first draft did, and
#: it is the cheapest possible demonstration that the audit covers new files and not only
#: committed ones. Ten of the first run's fifteen findings were in these two files, and
#: three more sat in the triage census inflating the very ceiling they were measured
#: against — the halves are what keep the specimens out of both panes.
_RUNNER = "PlugIn" + "FilterRunner"
_DEFER = "later tick" + "et"
_N = "#"

REINTRODUCED = {
    "init": ("`arg.equals` chain, one arm built. The row\n"
             f"still waits on `{_RUNNER}` — {_N}89)"),
    "concatenator": (f"The first of the ten rows built since {_N}86 that raises "
                     f"**nothing** on any click: {_N}87's and\n{_N}89's wait on "
                     f"`{_RUNNER}`, {_N}88's refuses a multi-channel hyperstack."),
    "menus": ("**Nothing reads the two directories for rows yet** — the jar rows, the "
              f"LUT rows and the\nmacro rows are {_DEFER}s — so what this earns today "
              "is the third thing."),
}


@pytest.mark.parametrize("case", ["init", "concatenator"])
def test_the_two_mechanism_claims_ninety_six_found_are_caught_by_the_rule(tmp_path, case):
    """Reintroduce it and the gate goes red — which is the criterion, measured.

    Parametrised over the two rather than asserted as a pair, so a regression names the
    one that stopped being caught. Both name `PlugInFilterRunner`, which
    `src/pyfiji/ij1/plugin_filter_runner.py` transcribes since #106 and which no live
    table has named since — the two halves the rule needs.
    """
    planted = tmp_path / "planted.py"
    planted.write_text(f'"""{REINTRODUCED[case]}"""\n', encoding="utf-8")
    result = ca.audit([planted])
    assert [f.target for f in result.findings] == [_RUNNER]
    assert result.findings[0].module == "ij1/plugin_filter_runner.py"


def test_the_third_false_statement_is_a_triage_candidate_and_not_a_rule_finding(tmp_path):
    """The one no oracle can resolve, and saying so is the honest half of this ticket.

    #124 predicted shape 3 *"would have caught the three false statements"*. It catches
    two. The third is not a harder instance of the same claim — it is a different kind of
    sentence, one that names no mechanism, no symbol and no number, so there is nothing to
    look up. Shapes 1 and 2 cannot resolve it either: `gh` answers questions about issue
    numbers and this sentence has none.
    """
    planted = tmp_path / "planted.py"
    planted.write_text(f'"""{REINTRODUCED["menus"]}"""\n', encoding="utf-8")
    result = ca.audit([planted])
    assert not result.findings
    assert [t.idiom for t in result.triage] == [_DEFER]


def test_the_corrected_text_passes_where_the_false_one_failed(tmp_path):
    """`3f7f5e2`'s own fix, through the instrument that should have found it.

    Half a check is a check that fires; the other half is that the fix turns it off. The
    corrected sentence is *past* tense and names the ticket that changed the answer, which
    is the shape this repo asks for — so a rule that still flagged it would be telling
    everybody to write the false version.
    """
    planted = tmp_path / "planted.py"
    planted.write_text(
        '"""#87\'s and #89\'s waited on `PlugInFilterRunner` when this was written and\n'
        '#106 has since built it, so both now wait on a dialog instead."""\n',
        encoding="utf-8")
    result = ca.audit([planted])
    assert not result.findings
    assert not result.triage


#: The measured false positives, each with the reason it is not a defect. Every one was
#: read in the tree before it was written down here — a rule tuned against invented prose
#: is a rule tuned against nothing.
LEGITIMATE = {
    "attribution": "This is #90's sharper form, and #46's own documented consequence.",
    "past tense": f"The two survivors waited on `Text{'Roi'}.updateBounds` re-measuring.",
    "quoted negation": f'The runner is built, so *"you are waiting on {_RUNNER}" *'
                       f"stopped being true of any of the five.",
    "a live mechanism": "`Tiff...` waits on `ij.io.SaveDialog` and nothing else.",
    "not transcribed": "The multi-channel arm now waits on `ChannelSplitter.split` alone.",
    "the fixture idiom": "# `tests/fiji_rows.py` replays the rows where #69's jar read "
                         "will produce them.",
}


@pytest.mark.parametrize("idiom", sorted(LEGITIMATE))
def test_the_dominant_idioms_are_not_flagged(tmp_path, idiom):
    """~4600 reference sites and nearly all of them correct — so precision *is* the tool.

    #124's design problem in one assertion: a check that flags the attribution idiom
    reports thousands of findings and gets switched off, which is worse than no check.
    The last entry is the cluster #96 measured and recorded *because* it looks like a
    deferral and is not — three tests describing where a fixture stands in for a bare
    tree, not work still to come.

    **`quoted negation` passes for a reason worth naming, because it is the thin one.**
    `executer.py:910` reports the sentence it is retiring with the class spelled bare, and
    the rule needs a backtick — so it passes by how the tree happens to spell it, not by
    anything the rule understands about negation. A future writer who backticks a quoted
    claim gets a false finding. That is the failure mode chosen deliberately: a gate that
    is loud and wrong sends somebody to reword one line, where a negation detector that is
    quiet and wrong suppresses a real finding and nobody ever learns.
    """
    planted = tmp_path / "planted.py"
    planted.write_text(f'"""{LEGITIMATE[idiom]}"""\n', encoding="utf-8")
    result = ca.audit([planted])
    assert not result.findings, f"{idiom} was flagged: {result.findings}"
    assert not result.triage, f"{idiom} was triaged: {result.triage}"


def test_a_findings_doc_table_row_is_dated_evidence_and_not_a_claim(tmp_path):
    """Four false positives, all four the same shape, all four excluded by one rule.

    `docs/wayfinder/*.md` record what each ticket moved as a three-cell row: the left cell
    names the mechanism, the other two the count before and after. That is ADR 0014
    evidence with a date on it, not a claim about today, and the pipe is what says so.
    Prose in the same file is swept exactly as everywhere else, which is where three of
    this tree's five real findings were.
    """
    planted = tmp_path / "doc.md"
    planted.write_text(
        f"| rows refusing at `{_RUNNER}` | 3 | 3 (unchanged) |\n"
        f"\nThe row still waits on `{_RUNNER}`, which is the live claim.\n",
        encoding="utf-8")
    result = ca.audit([planted])
    assert len(result.findings) == 1
    assert result.findings[0].lineno == 3


def test_the_claim_is_caught_when_it_wraps_across_a_line(tmp_path):
    """Two of the five real findings wrapped, and a line-at-a-time sweep sees neither.

    `docs/wayfinder/smfret-calls.md` breaks after *"refuses at"* and
    `docs/wayfinder/jdk-decoded-rows.md` after *"wait on"*, so the verb and its target are
    never on one line. The reported line is the **verb's**, not the target's, because that
    is the sentence a reader has to fix.
    """
    planted = tmp_path / "doc.md"
    planted.write_text(f"The row refuses at\n`{_RUNNER}` for the third time.\n",
                       encoding="utf-8")
    result = ca.audit([planted])
    assert len(result.findings) == 1
    assert result.findings[0].lineno == 1


def test_the_index_maps_a_class_only_to_the_module_named_after_it():
    """`roi_encoder.py` cites three ij1 classes in its docstring and transcribes one.

    The index is built by reading citations, so without this discipline a module would
    vouch for every class it merely *mentions* — and `RoiEncoder`, `FileSaver` and `Roi`
    are three different tickets. Matching the class against the module's own name is what
    keeps `plugin_filter_runner.py` ↔ `PlugInFilterRunner` (which no case convention
    predicts: ij1 spells it `PlugIn`, PyFiji spells it `plugin`).
    """
    index = ca.transcribed_classes()
    assert index["RoiEncoder"] == "ij1/roi_encoder.py"
    assert index["FileSaver"] == "ij1/file_saver.py"
    assert index["PlugInFilterRunner"] == "ij1/plugin_filter_runner.py"
    assert index["URLOpener"] == "ij1/url_opener.py"
    # Named in prose all over this repo, transcribed by nothing — so a row may still say
    # it waits on them, and the rule must stay quiet.
    for absent in ("SaveDialog", "Selection", "ChannelSplitter"):
        assert absent not in index


def test_a_method_claim_needs_the_method_and_not_just_the_class():
    """`TextRoi.updateBounds` is why the index alone is not enough.

    `text_roi.py` exists, so a class-level index calls the class built and stops. The
    claim is about a *method*, and a module can be transcribed with the one method a row
    waits on still missing — which is `NotBuilt` versus `NeedsMechanism`, ADR 0018's own
    distinction. `update_bounds` happens to be there, and that is what makes
    `docs/wayfinder/jdk-decoded-rows.md`'s claim false rather than merely unproven.
    """
    assert ca.transcribes("TextRoi", "updateBounds")
    assert ca.transcribes("TextRoi", None)
    assert not ca.transcribes("TextRoi", "thisMethodDoesNotExist")
    assert not ca.transcribes("SaveDialog", None)


def test_a_live_mechanism_is_never_a_finding_however_transcribed_it_is():
    """The escape hatch, and the reason it is not an allowlist.

    A class PyFiji *has* can still be the mechanism a row waits on — transcribing a class
    is not wiring a row, which is exactly what `MECHANISM_GAPS`' docstring says the unit
    had to narrow to at #95. So the rule asks the live table first and the index second,
    and it needs no hand-maintained exemptions: the day a row starts waiting on a built
    class, the table says so and the rule falls silent by itself.
    """
    live = ca.live_mechanisms()
    assert "ij.io.SaveDialog" in live
    assert "PlugInFilterRunner" not in live, (
        "#106 built the runner and re-pointed all five rows; if this fails the tree has "
        "changed and every finding below it is about a different question")


# ------------------------------------------------- 3. nothing dropped out of the walk
def test_a_file_that_will_not_decode_is_named_rather_than_skipped(tmp_path):
    """measuring.md's rule: a filter in the walk becomes a silence in the output.

    `tools/slice_reference.js` holds a NUL byte and four other control bytes, which is how
    `grep -I` came to call it binary and skip the absolute path it carried for four
    tickets. The same file is in this tool's surface.
    """
    bad = tmp_path / "bad.md"
    bad.write_bytes(f"waits on `{_RUNNER}`".encode() + b"\xff\xfe not utf-8")
    result = ca.audit([bad])
    assert result.unread == [bad]
    assert not result.findings


def test_the_report_says_what_it_cannot_see():
    """A pane that prints only findings implies it looked everywhere and judged everything.

    Three silences, and the tool owes all three out loud: the deferrals it cannot
    resolve, the files it could not read, and — the one #124 argued longest about — that
    it never consults issue state at all, so a reference to a genuinely open ticket and
    one to a ticket closed this morning look identical to it.
    """
    out = ca.report(ca.audit())
    assert "cannot" in out.lower()
    assert "issue state" in out.lower()
