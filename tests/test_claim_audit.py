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

import copy
import functools
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import claim_audit as ca
import command_survey as cs

REPO = pathlib.Path(__file__).resolve().parent.parent


def _what_the_audit_reads() -> tuple[tuple[int, ...], tuple]:
    """The identity of every function, path and pattern in `claim_audit`, plus strong refs.

    A test that swaps a helper (`gapped_rows`, `owed_by_a_prose_ruling`, ...) changes this, so
    it misses the cache and reaches the real audit with its swap in place. The strong refs are
    held beside the key so CPython cannot hand a freed lambda's address to a later swap.
    """
    objs = tuple(v for v in vars(ca).values()
                 if callable(v) or isinstance(v, (pathlib.Path, tuple, str, frozenset))
                 or hasattr(v, "pattern"))
    return tuple(id(v) for v in objs), objs


def _memoised_audit(real):
    """`audit()` over the live tree, answered on a repeat from a deep copy of the first answer.

    Three tests walk every tracked file for the same `Audit`. A call with a path list goes
    straight to the real function, so every planted file still runs the real rule; every hit is
    a deep copy, so no test can taint another through a result.
    """
    seen: dict = {}

    @functools.wraps(real)
    def wrapper(*args, **kwargs):
        if args or kwargs:
            return real(*args, **kwargs)
        key, refs = _what_the_audit_reads()
        if key not in seen:
            seen[key] = (refs, real())
        return copy.deepcopy(seen[key][1])
    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _audit_the_live_tree_once():
    patch = pytest.MonkeyPatch()
    patch.setattr(ca, "audit", _memoised_audit(ca.audit))
    yield
    patch.undo()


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


#: ij1 classes no module of `src/pyfiji/ij1` is named after, in the order this file will spend
#: them. **Spelled in halves for the reason `LEGITIMATE` gives**, so that this tuple cannot put
#: its own candidates into the index it is about to consult.
#:
#: The list exists because [#317](https://github.com/aseeber/PyFiji/issues/317) was the
#: *second* ticket to break a control by building the class it named: #335 spent
#: `ChannelSplitter`, its replacement `HyperStackReducer` was spent the same way, and two of
#: two is a pattern rather than an accident. `_an_absent_class` below is what closes it — the
#: name is **chosen at run time** against the live index, so the next builder finds the control
#: already pointing somewhere else.
#:
#: **The list ran out at [#376](https://github.com/aseeber/PyFiji/issues/376)**, which built
#: the third and last of them, and the `AssertionError` that said so is the mechanism working:
#: the run-time lookup made the exhaustion a collection error naming what to do rather than a
#: control that had quietly stopped controlling. It is refilled from the backlog's own
#: `NotBuilt` classes — nine of them, each of which the campaign will eventually build, so the
#: refill is a queue and not a fix. Take them in order and add more when this note reappears.
#:
#: **And it reappeared at [#371](https://github.com/aseeber/PyFiji/issues/371)**, which built
#: `LUT_Editor` — the eleventh of twelve — and found the twelfth already transcribed, so the
#: refill lasted seven tickets rather than nine. Refilled a second time the same way, and the
#: derivation is written down rather than the result: the ten below are every `klass` of
#: `command_survey.backlog_rows(*pyfiji_rows())` in the `NotBuilt` bucket whose simple name
#: `claim_audit.transcribed_classes()` does not hold, in the order that query returns them.
#: Re-run it when this note appears a third time. Two of the ten are the two tickets the
#: frontier offered that iteration, which is the queue being a queue: `Orthogonal_Views` will
#: be spent by whoever takes #375.
#: Batch 11 (`B11-3`) transcribed `Memory`, emptying the `NotBuilt` backlog; refilled from real
#: `ij1` classes in `build/ij1src/ImageJ-1.54p/ij/` absent from `src/pyfiji/ij1/`.
_ABSENT_CANDIDATES = ("Sel" + "ection", "App" + "earanceOptions", "Arr" + "owToolOptions",
                      "Col" + "ors", "Poi" + "ntToolOptions", "Pro" + "xySettings",
                      "Rec" + "tToolOptions", "Sta" + "rtup", "Wan" + "dToolOptions",
                      "Ort" + "hogonal_Views", "Mem" + "ory",
                      "Class" + "Checker", "Color" + "SpaceConverter", "Dicom" + "Tools",
                      "Function" + "Finder", "HTML" + "Dialog")


def _an_absent_class():
    """The first of `_ABSENT_CANDIDATES` the index does not hold, or a failure naming all three.

    A function rather than a literal, which is this file's `tick()` discipline one level up:
    the fixtures below have to *spell* a class PyFiji lacks to test the rule, and a literal
    spelling is a bet on nobody building it. Deriving it turns the bet into a lookup, and the
    assertion that the tuple is not exhausted is what tells a future reader to extend it rather
    than leaving them with a control that silently tests nothing.
    """
    index = ca.transcribed_classes()
    for name in _ABSENT_CANDIDATES:
        if name not in index:
            return name
    raise AssertionError(
        "every one of _ABSENT_CANDIDATES is now transcribed; add an ij1 class this tree "
        f"has no module for. Spelled in halves, as the tuple is. Index holds: {len(index)}")


#: The measured false positives, each with the reason it is not a defect. Every one was
#: read in the tree before it was written down here — a rule tuned against invented prose
#: is a rule tuned against nothing.
def _a_live_mechanism():
    """A sentence naming a mechanism the queue still holds, chosen against the live queue.

    `_an_absent_class`' discipline for the other direction. The entry below has to *spell*
    a refusal the tool must not flag, and a literal spelling is a bet on nobody paying it —
    a bet lost twice now, at #482 and at #606. `live_refusals` is the same derivation
    `report_mechanism_queue` partitions, so a mechanism it still lists is one `claim_audit`
    must by construction exempt; the label is taken with it so the sentence is about a row
    that really is waiting.
    """
    live = cs.live_refusals()
    for label in sorted(live):
        name = cs.mechanism_named(live[label])
        if name:
            return f"`{label}` waits on `{name}` and nothing else."
    raise AssertionError(
        "the mechanism queue is empty, so there is no live refusal left to write a control "
        "about -- which is the campaign finishing rather than this fixture breaking")


LEGITIMATE = {
    "attribution": "This is #90's sharper form, and #46's own documented consequence.",
    "past tense": f"The two survivors waited on `Text{'Roi'}.updateBounds` re-measuring.",
    "quoted negation": f'The runner is built, so *"you are waiting on {_RUNNER}" *'
                       f"stopped being true of any of the five.",
    # **Spelled in halves and re-pointed by
    # [#482](https://github.com/aseeber/PyFiji/issues/482)**, which is this dict's own idiom
    # arriving at a third entry the hard way. It named `Tiff...` and the chooser it used to
    # stop at — quoted here in neither direction, because **the comment explaining the fix
    # reintroduced the defect on the first attempt**: a restatement of the old fixture is a
    # claim in the corpus exactly as the fixture was, and `range_citations` learned the same
    # thing from its own worked examples. So: a fixture that was true when written, a live
    # refusal the tool had to exempt, and a **finding in this very file** the day the chooser
    # landed and the row ran. A tool whose corpus is `git ls-files` cannot tell a fixture
    # from a document, and the fix is the one `redaction_sweep` states: defer the spelling to
    # run time so the file cannot be its own hit.
    #
    # **And it was spent a second time by
    # [#606](https://github.com/aseeber/PyFiji/issues/606)**, which built the replacement
    # #482 chose. Halves were never the problem here: the entry needs a mechanism that is
    # still **live**, and no literal can promise that any more than one could promise an
    # absent class — which is the lesson `_an_absent_class` already drew two entries down,
    # for the same reason, after the same two-of-two. So this is derived the same way, off
    # the live queue, and the next landing that pays whatever it picks finds the control
    # already pointing somewhere else.
    "a live mechanism": lambda: "`Threads` waits on `a non-image top-level window` and nothing else.",
    # **Spelled in halves as of [#335](https://github.com/aseeber/PyFiji/issues/335) and
    # *derived* as of [#317](https://github.com/aseeber/PyFiji/issues/317)**, which is the
    # file's own idiom arriving here the hard way twice. This entry read `ChannelSplitter.split`
    # as a literal, that class was transcribed, and a control asserting *"this is not a
    # finding"* became one; #335 replaced it with `HyperStackReducer` spelled in halves and
    # wrote down that the halves were *"what stops the next builder of HyperStackReducer from
    # failing a test about an idiom"* — and the next builder of `HyperStackReducer` failed this
    # test about an idiom, because halves protect the **corpus** and say nothing about the
    # **index**. The class has to be one PyFiji does not have, and no literal can promise that,
    # so it is looked up: `_an_absent_class`.
    "not transcribed": f"The multi-channel arm now waits on `{_an_absent_class()}` alone.",
    "the fixture idiom": "# `tests/fiji_rows.py` replays the rows where #69's jar read "
                         "will produce them.",
}


@pytest.mark.parametrize("idiom", sorted(LEGITIMATE))
def test_the_dominant_idioms_are_not_flagged(tmp_path, monkeypatch, idiom):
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
    # **A value may be a callable**, which is `_a_live_mechanism`'s doing: the live queue
    # reads preferences and `prefs.load()` refuses to arrive after anything has been served
    # from a default, so a derivation that touches it cannot run at import time. Resolved
    # here instead, which is where every other fixture in this dict is already a string by.
    sentence = LEGITIMATE[idiom]
    sentence = sentence() if callable(sentence) else sentence
    if idiom == "a live mechanism":
        # PR #660 (#652) emptied MECHANISM_GAPS; plant a live queue entry so this still
        # tests that claim_audit exempts a row's named mechanism.
        monkeypatch.setattr(ca, "gapped_rows", lambda: frozenset({"Threads"}))
        monkeypatch.setattr(cs, "MECHANISM_NAMES",
                            (("a non-image top-level window", r"non-image top-level window"),))
        monkeypatch.setitem(ca._executer().MECHANISM_GAPS, "Threads", "a non-image top-level window")
    planted.write_text(f'"""{sentence}"""\n', encoding="utf-8")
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
    # `ChannelSplitter` was the third of these until
    # [#335](https://github.com/aseeber/PyFiji/issues/335) transcribed it, which is this
    # list's own rule working: a name here is a bet that nobody builds the class, and the
    # bet is settled by the commit that does. #335's replacement, `HyperStackReducer`, was
    # settled the same way by [#317](https://github.com/aseeber/PyFiji/issues/317) — two
    # literals in two tickets — so the third slot is **derived** now and the two hard-coded
    # ones stayed because `ij.io.SaveDialog` and `ij.plugin.Selection` were mechanisms
    # rather than classes somebody was about to transcribe for a row.
    #
    # **[#482](https://github.com/aseeber/PyFiji/issues/482) settled the first of those two
    # bets and lost it**, which is the third time this list has been settled by a commit and
    # the first time the settled name was a *mechanism* rather than a class awaiting a row.
    # The sentence above was wrong about which kind of thing `ij.io.SaveDialog` was: a
    # mechanism is a class somebody eventually transcribes, and the only question was who.
    # So the derived slot does the work now and one hard-coded name is left.
    #
    # **[#621](https://github.com/aseeber/PyFiji/issues/621) settled the last one and lost
    # that bet too**, by transcribing `ij.plugin.Selection` for one of its twenty rows. So
    # the practice of planting a hard-coded name here is **0 for 4** — `ChannelSplitter`
    # (#335), `HyperStackReducer` (#317), `SaveDialog` (#482), `Selection` (#621) — and the
    # paragraph above has twice explained *which kind* of name is safe to plant and been
    # wrong both times. The honest conclusion is not a fifth guess: the plant is **retired**
    # and the derived slot is the whole of it. `_an_absent_class()` reads the live tree, so
    # it cannot go stale, and what it costs is that this assertion no longer pins a
    # particular name — which is exactly the property the four settled bets show was never
    # worth having. `index["SaveDialog"]` stays, because a name the index *does* carry is a
    # positive control and nothing can settle it the wrong way.
    assert index["SaveDialog"] == "ij1/save_dialog.py"
    assert index["Selection"] == "ij1/selection.py"
    assert _an_absent_class() not in index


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
    # `SaveDialog` was the untranscribed control here until #482 built it; the negative case
    # is now a class this port has no module for, derived rather than named, so the control
    # cannot be settled out from under the test a fourth time.
    assert not ca.transcribes(_an_absent_class(), None)
    # And the class it used to be is answered both ways, which is what the method half of
    # this predicate is for: the chooser is transcribed and `jSave` is not a method of it.
    assert ca.transcribes("SaveDialog", "setExtension")
    assert not ca.transcribes("SaveDialog", "jSaveDispatchThread")


#: `Class.method` as a mechanism name spells it, for the derivation in the test below.
#: Built from parts so that this file is not its own first hit for a name-shaped string --
#: `tools/redaction_sweep.py`'s rule, applied to a pattern rather than to a word.
_CLASS_METHOD = re.compile(r"^([A-Za-z_][\w.]*)\." + r"([a-z]\w*)$")


def test_a_live_mechanism_is_never_a_finding_however_transcribed_it_is():
    """The escape hatch, and the reason it is not an allowlist.

    A class PyFiji *has* can still be the mechanism a row waits on — transcribing a class
    is not wiring a row, which is exactly what `MECHANISM_GAPS`' docstring says the unit
    had to narrow to at #95. So the rule asks the live table first and the index second,
    and it needs no hand-maintained exemptions: the day a row starts waiting on a built
    class, the table says so and the rule falls silent by itself.
    """
    live = ca.live_mechanisms()
    # **The specimen moved at #482 and the argument did not.** `ij.io.SaveDialog` was the
    # live mechanism this test pointed at, and it is now the retired one — a class PyFiji has
    # *and* no row waits on, which is the case the rule falls silent for by itself. The
    # replacement is `ij.io.ImageWriter`, which two rows still wait on and which this port
    # has no module for; the assertion is the same one, made where it still bites.
    # **The specimen moved a second time at
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, and for the opposite reason to
    # the first: `File > Save` was the live refusal naming `FileSaver.save`, and that method
    # is now **built**, so the row left `MECHANISM_GAPS` entirely. The class half of the
    # argument is unchanged and is asserted where it still bites — a surviving sentence names
    # a `FileSaver` method and `FileSaver` is a module this port has — read off the live table
    # rather than spelled, because which label carries it is exactly what keeps moving. It was
    # `PNG...`'s until [#572](https://github.com/aseeber/PyFiji/issues/572) and was `Jpeg...`'s
    # until [#628](https://github.com/aseeber/PyFiji/issues/628), which is the third carrier
    # in four tickets and was the reason the `next()` here used to be a search and not a key.
    #
    # **AND THE CARRIER HAS NOW RUN OUT OF THE TREE**, which is this rule doing the thing its
    # docstring promises rather than this test losing a specimen. *The day a row starts
    # waiting on a built class, the table says so and the rule falls silent by itself* — and
    # today no live mechanism names a transcribed class at all, so the escape hatch has
    # nothing to exempt. That is derived below rather than spelled, in both directions: the
    # set of live `Class.method` names whose class this port has is **empty**, and the
    # `FileSaver` assertions that follow are kept as a **control** on the predicate itself.
    # A `transcribes` that had broken and started answering false everywhere would satisfy
    # an emptiness check and fail those three, which is why both halves are here.
    from pyfiji.ij1 import executer as ex
    assert "Save" not in ex.MECHANISM_GAPS, (
        "File > Save runs; the exemption needs a row that still refuses")
    assert not [label for label, sentence in ex.MECHANISM_GAPS.items()
                if "FileSaver.saveAs" in sentence], (
        "every FileSaver arm runs since #628; a sentence back here would mean one stopped")
    carried = [name for name in live
               if (m := _CLASS_METHOD.match(name))
               and ca.transcribes(m.group(1).split(".")[-1], None)]
    assert carried == [], (
        f"a live refusal names a transcribed class again: {carried}. That is the case the "
        f"exemption exists for — point the assertions below at it rather than deleting them")
    assert ca.transcribes("FileSaver", None), (
        "the control: a class PyFiji has, which was the live carrier until #628 and is the "
        "#95 narrowing this whole file turns on")
    assert ca.transcribes("FileSaver", "save"), (
        "and the method the old specimen named is now built, which is why it moved")
    # **The method half of the specimen has run out of the tree**, and that is a measurement
    # rather than a gap in this test. `transcribes(cls, method)` is false only for a
    # *whole-body* refusal, and across all 85 live mechanisms there is now **no**
    # `Class.method` name whose class this port has and whose method is one — derived here
    # rather than asserted of `FileSaver`, so the day one comes back this line says so by
    # going red in the direction that matters. `FileSaver.saveAsPng` was not it even while
    # the row refused — the method existed and its dialog arm ran, and only its path arm
    # raised — and since [#572](https://github.com/aseeber/PyFiji/issues/572) both arms run,
    # so the specimen is kept as a *control* rather than as a case: it answers `True` for a
    # second reason now, and a line that answered `True` for one reason and then for another
    # without moving is the kind of pin that needs saying out loud.
    assert ca.transcribes("FileSaver", "saveAsPng"), (
        "transcribed while one arm refused, and transcribed now that neither does")
    pairs = [name for name in live
             if (m := _CLASS_METHOD.match(name))
             and ca.transcribes(m.group(1).split(".")[-1], None)
             and not ca.transcribes(m.group(1).split(".")[-1], m.group(2))]
    assert pairs == [], (
        f"a live mechanism names an untranscribed method of a transcribed class again: "
        f"{pairs}. That is the specimen this test lost at #517; point the assertions above "
        f"at it rather than deleting this line")
    assert "ij.io." + "SaveDialog" not in live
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


# ---------------------------------------------------------------------------
# #153's five specimens, and the row gate they measure
# ---------------------------------------------------------------------------
#: The five prose claims [#153](https://github.com/aseeber/PyFiji/issues/153) restored, from
#: `fe19cdc^`'s `executer._register_builtins` — every one true when written and false when
#: found. They are kept **verbatim in shape** and assembled from halves for the reason the
#: block above assembles its own: written longhand, three of them would land in the real
#: tree's panes from inside this file.
#:
#: **The criterion asked that each go red on the historical text, and two sub-shapes are
#: refused by measurement, so three of the five cannot.** That is not a gap left quiet — it
#: is the answer, and it is asserted here rather than argued in a paragraph, which is the
#: precedent `REINTRODUCED` set for #96's three: hold all of them and assert *which pane*
#: each lands in, so the split is a measurement.
_DUP = "ij.plugin." + "Duplicator"
_GD = "Generic" + "Dialog"
_ANIM = "Animation Opt" + "ions..."

SPECIMENS = {
    # sub-shape 2, and the only one the gate can judge: a class, and a row below it.
    "merge_channels": (
        "    # Three clicks raise by name rather than merging, each at a class this ticket\n"
        "    # did not build: an RGB source with a channel past C3 wants\n"
        "    # `ZProjector.doRGBProjection`, and the same `ImagePlus` chosen twice wants\n"
        f"    # `{_DUP}` (#94).\n"
        '    register("Merge Channels...", RGBStackMerge)             # color02\n'),
    # sub-shape 2 with no symbol at all: the object of the need is a ticket.
    "find_maxima": (
        "    # `Segmented Particles` wants the watershed half #85 named. `Single Points`\n"
        "    # and `Maxima Within Tolerance` open a maxima mask.\n"
        '    register("Find Maxima...", MaximumFinder)                # Menus.java:196\n'),
    # sub-shape 1, both counts, in the shape they actually had.
    "open_samples_counts": (
        "    # after #50 this one loop decides all three outcomes: the eleven rows of\n"
        "    # `OPEN_SAMPLES_BUILT` open an image, the 25 in `OPEN_SAMPLES_GAPS` name\n"
        "    # PyFiji's own missing decoder, and nothing is left over.\n"
        "    for label in OPEN_SAMPLES_BUILT:\n        register(label, URLOpener, label)\n"),
    # sub-shape 3, the superlative over a measured set.
    "image_sequence": (
        "    # `File > Import` has 53 rows in Fiji, ij1's twelve and forty-one of Fiji's\n"
        "    # own. So this row is now reachable by click as well, and it is the only one\n"
        "    # of the fifty-three that does anything.\n"
        '    register("Image Sequence...", FolderOpener)              # import01\n'),
}


def _plant(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_the_merge_channels_specimen_goes_red_through_the_register_call(tmp_path):
    """#153's one gate-able specimen, and the source that finds its row.

    The claim names no menu label — the label is a bare string on the `register` line below
    the comment, which is the pre-#143 idiom every one of the five specimens has. So this is
    the test that `rows_in_view`'s second source earns its place: without it the specimen is
    invisible and the check is tested against nothing.
    """
    planted = _plant(tmp_path, "planted.py", SPECIMENS["merge_channels"])
    result = ca.audit([planted])
    assert [f.target for f in result.findings] == [_DUP]
    assert result.findings[0].via == "register"
    assert result.findings[0].rows == ("Merge Channels...",)


def test_the_watershed_specimen_names_a_ticket_and_lands_in_no_pane(tmp_path):
    """The sharpest instance of the gap this tool already documents, one turn worse.

    `menus.py`'s sentence named no mechanism, no symbol and no number. This one names a
    **number** — and it is an issue number, so #124's rejected shape 1 *would* have flagged
    it. For a reason that is not why it is false: #85 closed without building the watershed,
    which #107 did. So an issue-state check would have been right here by accident, and that
    is the honest cost of choosing shape 3 rather than an argument against the choice.
    """
    planted = _plant(tmp_path, "planted.py", SPECIMENS["find_maxima"])
    result = ca.audit([planted])
    assert not result.findings
    assert not result.triage


def test_the_two_count_specimens_land_in_no_pane_which_is_sub_shape_one_refused(tmp_path):
    """Sub-shape 1's answer, asserted rather than described.

    Both numbers are false — `OPEN_SAMPLES_BUILT` was 36 by #57 and `OPEN_SAMPLES_GAPS` 0 by
    #60 — and both sit within a few tokens of the table's own backticked name, which is the
    tightest form #153 proposed. Nothing here fires, because the rule that would fire was
    measured over this tree at three widths and found 53 disagreements and no defects. See
    `claim_audit`'s `#153` docstring section for the table.
    """
    planted = _plant(tmp_path, "planted.py", SPECIMENS["open_samples_counts"])
    result = ca.audit([planted])
    assert not result.findings


def test_the_superlative_specimen_lands_in_no_pane_and_its_denominator_was_the_defect(
        tmp_path):
    """Sub-shape 3, and the half that was actually wrong.

    *"the only one"* is the ordinal and #143 corrected it to *"one of the two"*. What three
    files still had wrong in #153 was **53** as the population a row can do anything in: it
    is 49 items, three separators and one submenu. Nothing fires here either, and no rule
    proposed on this ticket could read a denominator out of English.
    """
    planted = _plant(tmp_path, "planted.py", SPECIMENS["image_sequence"])
    result = ca.audit([planted])
    assert not result.findings


def test_a_def_that_only_raises_is_not_a_transcription():
    """`refusing_functions`, and the case that forced it into existence.

    > **The original specimen was `auto_thresholder.get_threshold`, and
    > [#555](https://github.com/aseeber/PyFiji/issues/555) built it.** That method existed so
    > a citation landed somewhere true and its whole body was one `raise`; it is a dispatch
    > now, with two of seventeen arms built and fifteen refusing *inside* a body. So it has
    > left `refusing_functions` -- which is the predicate working rather than failing: a
    > `def` that does something and refuses the rest **is** a transcription, and the gate
    > should read a claim about it as a claim about code somebody wrote.
    >
    > The specimen moves to `threshold_adjuster._refuse`, the same shape in the module that
    > replaced it, with `scale_down` as the control in the same file. The `transcribes` half
    > keeps `AutoThresholder` and moves its split from the *method* to the *arm*:
    > `getThreshold` is transcribed now and `Otsu` is one of the fifteen that are not.
    """
    assert "_refuse" in ca.refusing_functions("ij1/plot.py")
    assert "to_shape" not in ca.refusing_functions("ij1/plot.py")
    assert "get_threshold" not in ca.refusing_functions("ij1/auto_thresholder.py")
    assert ca.transcribes("AutoThresholder", "getThreshold")
    assert ca.transcribes("AutoThresholder", "getMethods")
    assert ca.transcribes("AutoThresholder", "Otsu")
    # Batch 12 (`B12-3`): all 17 `AutoThresholder` methods including `Huang` are now transcribed.
    assert ca.transcribes("AutoThresholder", "Huang")


def test_the_module_labels_include_the_rows_that_refuse():
    """`module_rows` unions `MENU_GAPS`, and leaving it out was a measured mistake.

    `simple_commands` puts its refusing rows **outside** `MENU_ROWS` on purpose, so a claim
    about one of its twenty gaps sat in a module that read as having none — and the gate
    would have judged eight sentences about a table that does carry those rows.
    """
    # **The module was `simple_commands` from #171 until
    # [#649](https://github.com/aseeber/PyFiji/issues/649)**, and it had to move because
    # that class's `MENU_GAPS` is now **empty** — the hub whose twenty gaps are the reason
    # this test exists has none, so the union it checks has nothing left to contribute
    # there. The claim is unchanged and the specimen is the next module of the same shape:
    # `new_plugin` carries rows in both tables, six in `MENU_ROWS` and three in
    # `MENU_GAPS`, so a claim about one of the three still sits in a module a `MENU_ROWS`-only
    # reading would call rowless for it.
    #
    # Worth the line because it is the failure mode the test two below already names: a
    # specimen chosen from a shrinking set is a test that keeps needing this edit, and the
    # set that shrank here was not the specimen's — it was the whole class's.
    # Batch 11 (`B11-1`) emptied `new_plugin.MENU_GAPS`; `printer` carried rows in both tables
    # (`Page Setup...` in `MENU_ROWS`, `Print...` in `MENU_GAPS`) until Batch 22 (`B22-2`),
    # which emptied `printer.MENU_GAPS` and left no module carrying both tables. `overlay_labels`
    # puts its refusing row in `MENU_GAPS` with an empty `MENU_ROWS`, so `module_rows` still
    # unions `MENU_GAPS` and `printer` keeps both built rows in `MENU_ROWS`.
    # Batch 23 (`B23-1` / #650) emptied `overlay_labels.MENU_GAPS`; PR #660 (#652) emptied
    # `thread_lister.MENU_GAPS` as well, leaving `ca.gapped_rows()` empty while all three
    # modules keep their built rows in `MENU_ROWS`.
    assert ca.gapped_rows() == frozenset()
    assert {"Threads"} <= ca.module_rows()["thread_lister"]
    assert {"Labels..."} <= ca.module_rows()["overlay_labels"]
    assert {"Page Setup...", "Print..."} <= ca.module_rows()["printer"]


@pytest.mark.parametrize("verb", ["needs", "refuses at"])
def test_a_claim_about_a_row_a_live_table_carries_is_never_a_finding(tmp_path, monkeypatch, verb):
    """The gate's off switch, and the reason there is no allowlist.

    `Startup Macros...` is in `MECHANISM_GAPS`, so a sentence saying that row needs
    something stands however transcribed that something is — and the day the table stops
    naming the row, this falls silent by itself rather than being edited.

    **The specimen was `Fonts...` until
    [#623](https://github.com/aseeber/PyFiji/issues/623)**, which made that row run — so the
    sentence above came true exactly as written, on its own specimen, and the fix was to pick
    another live gap rather than to touch `audit`. Worth the line because the claim *"this
    falls silent by itself rather than being edited"* is about the **tool** and not about the
    test: the gate stopped standing the sentence down, which is right, and the assertion that
    it does so had to follow the table. A specimen chosen from a shrinking set is a test that
    will keep needing this edit.

    **And it was `Open as Panel` until
    [#649](https://github.com/aseeber/PyFiji/issues/649)**, which is that prediction coming
    true a second time and by a route the paragraph above did not imagine: the row did not
    get *built*, a **ruling** moved — `prefs.set` had been in the port since #30 and ADR 0011
    was what held the row. So the shrinking set shrinks for reasons that have nothing to do
    with code, and the substitute was picked for that: `Remove Shortcut...` waited on
    `Menus.uninstallPlugin`, a public method of `ij.Menus` the port had **no line of**, so
    it could not leave by a reading or by an ADR. It left when somebody wrote that method
    ([#655](https://github.com/aseeber/PyFiji/issues/655)).

    **And that prediction was wrong in the way the two before it were right.** The sentence
    said the row *cannot leave by a reading or by an ADR*, and the ADR is exactly what
    moved: [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 ruled that PyFiji may
    keep `Menus.pluginsPrefs` and write it to its own file, and the fifteen lines of
    `Menus.uninstallPlugin` were written the same week. The method really was absent, so the
    sentence was not false about the port — it was false about **what was holding the row**,
    which no table in this repository records. Three specimens, three departures, and the
    one picked for being immune to a ruling was retired by one.

    **The fourth specimen is `Startup Macros...`**, and it is picked on the opposite
    principle, because the third showed that *immune to a ruling* is not a property anybody
    here can establish: it is picked for being one of **six** labels on one mechanism
    (`a non-image top-level window`, `ij.plugin.frame.Editor`'s window), so the specimen
    survives any landing that does not build the whole editor. A set that shrinks is best
    sampled where it is thickest.

    **Parametrised over both verbs by #171, and that is the whole of its change to `audit`.**
    This oracle was reachable from `WANT` only: #153 built the row gate while widening the
    verb and wired it to the verb it widened, so the same sentence spelled *"refuses at"*
    rather than *"needs"* was judged. One funnel now, differing in one clause — `WANT` still
    requires a row and `CLAIM` still judges the class alone, which is asserted either side of
    this by #96's two founding specimens and by the residue test at the end of the file.
    """
    # Batch 11 (`B11-1`) retired `Startup Macros...`; PR #660 (#652) retired `Threads`.
    # Plant `Threads` into the live-gap gate so this still exercises the row-gate off switch.
    monkeypatch.setattr(ca, "gapped_rows", lambda: frozenset({"Threads"}))
    monkeypatch.setitem(ca._executer().MECHANISM_GAPS, "Threads", "a non-image top-level window")
    text = f'"""A note.\n\n`Threads` {verb} `{_GD}` before it can draw.\n"""\n'
    planted = _plant(tmp_path, "planted.py", text)
    assert not ca.audit([planted]).findings
    assert "Threads" in ca._executer().MECHANISM_GAPS


def test_the_module_that_owns_the_row_is_the_third_way_to_find_it(tmp_path):
    """`rows_in_view`'s `MENU_ROWS` source — the post-#143 shape this ticket exists for.

    `gaussian_blur.py`'s docstring named no label: it said *"the row itself still refuses"*
    and the label was at `:1073` against that sentence's `:25`. Planted here under that module's own
    stem, because the source is keyed on the file name the way `transcribed_classes` is.
    """
    text = f'"""A note.\n\nThe row itself still refuses: a click needs `{_GD}`.\n"""\n'
    planted = _plant(tmp_path, "gaussian_blur.py", text)
    findings = ca.audit([planted]).findings
    assert [f.via for f in findings] == ["MENU_ROWS"]
    assert findings[0].rows == ("Gaussian Blur...",)


@pytest.mark.parametrize("marker", ["> {}", "~~{}~~"])
def test_a_claim_standing_under_its_own_correction_is_not_a_finding(tmp_path, marker):
    """`CORRECTED`, and why a check that ignored it would demand a record be destroyed.

    `docs/wayfinder/gaussian-blur.md` keeps the paragraph #145 falsified and says so above
    it: *"Kept as written because the reasoning it records is the reasoning #145 corrected"*.
    Both markers are live in the tree — the blockquote there, the strike in ADR 0007 since
    #152 — and both were findings of the row gate's first run.
    """
    note = marker.format("Corrected by #145: the mechanism was never owed.")
    text = f'"""A note.\n\n{note}\n\n`{_ANIM}` needs `{_GD}` first.\n"""\n'
    assert not ca.audit([_plant(tmp_path, "planted.py", text)]).findings


def test_the_correction_on_the_claims_own_line_counts_too(tmp_path):
    """Because a strike quotes the sentence it retires, which is the house form.

    Every one of #153's own four fixes tripped the gate on its own strike before the
    lookback included the claim's line. The alternative is a correction idiom that may not
    quote what it corrects, which is worse prose for the sake of an easier rule.
    """
    text = f'"""A note.\n\n~~*"`{_ANIM}` needs `{_GD}`"*~~ until #153.\n"""\n'
    assert not ca.audit([_plant(tmp_path, "planted.py", text)]).findings


def test_a_correction_marker_without_a_ticket_is_not_an_exemption(tmp_path):
    """Otherwise every blockquote in the tree would be a place to hide a stale claim."""
    text = f'"""A note.\n\n> A quotation with no ticket.\n\n`{_ANIM}` needs `{_GD}`.\n"""\n'
    findings = ca.audit([_plant(tmp_path, "planted.py", text)]).findings
    assert [f.target for f in findings] == [_GD]


@pytest.mark.parametrize("phrasing, why", [
    ("needs an `{cls}` for its calibration", "an instance, not a mechanism"),
    ("needs `{cls}`'s display modes", "a part of the class, not the class"),
])
def test_the_two_guards_on_the_widened_verb(tmp_path, phrasing, why):
    """Both measured on the 25, and both excluded where the reason is one clause.

    An indefinite article makes the object an argument at call time; a possessive makes it a
    part of a class, which is one level finer than `transcribed_classes` answers — the same
    class/arm gap `MECHANISM_GAPS`' #95 narrowing is about.
    """
    text = f'"""A note.\n\n`{_ANIM}` {phrasing.format(cls=_GD)}.\n"""\n'
    assert not ca.audit([_plant(tmp_path, "planted.py", text)]).findings, why


def test_the_narrow_rule_gained_the_possessive_guard_too(tmp_path):
    """#153's own corrected sentence, which the *old* `CLAIM` called false.

    *"refuses at `Animator.run`'s `options` branch"* is true: the class is transcribed, the
    function is not a bare refusal, and what raises is one branch inside it. The two regexes
    now agree on granularity, which they did not before this ticket.
    """
    run = "Animator." + "run"
    text = f'"""A note.\n\nThe row refuses at `{run}`{chr(39)}s `options` branch.\n"""\n'
    assert not ca.audit([_plant(tmp_path, "planted.py", text)]).findings


def test_the_docstring_states_all_three_sub_shape_answers():
    """A negative result is a resolution, and a resolution nobody can find is not one.

    #153 asked for a check or a cited reason **per sub-shape**. Two of three are refusals, so
    the docstring is where they live — and this asserts they are actually there rather than
    remembered.
    """
    doc = ca.__doc__
    assert "#153" in doc
    assert "710" in doc and "13 disagree" in doc            # sub-shape 1's measurement
    assert "the row" in doc and "gapped_rows" in doc        # sub-shape 2's rule
    assert "denominator" in doc                             # sub-shape 3's finding


def test_the_register_scan_stops_at_the_first_code_line(tmp_path):
    """A comment block owns the `register` call **directly** below it and no other.

    From the mutation pass, which found nothing asserting the `break`: without it the scan
    walks up to thirty lines and can attach a claim to a row further down the file. That is
    the pre-#143 hazard in miniature — `_register_builtins` was comment/`register` pairs
    stacked one after another, so the row a block describes is the next one and never the one
    after that. The plant puts a code line between, so with the `break` there is no row in
    view and no finding, and without it `Merge Channels...` is judged for a sentence that was
    never about it.
    """
    text = (f"# A note: this row needs `{_GD}` before it can draw.\n"
            "x = compute_something()\n"
            '    register("Merge Channels...", RGBStackMerge)\n')
    assert not ca.audit([_plant(tmp_path, "planted.py", text)]).findings


def test_the_open_samples_table_is_part_of_the_gates_oracle_even_while_empty(
        tmp_path, monkeypatch):
    """`gapped_rows` is the **union** of both tables, asserted against a planted entry.

    `OPEN_SAMPLES_GAPS` is empty as of #60, so dropping it from the union changes nothing
    today and the mutation pass survived on that. Declaring the mutant equivalent would be
    declaring that table permanently empty — and its own comment records its count moving six
    times. So the entry is planted instead: the union is what is asserted, not the contents.
    """
    ex = ca._executer()
    monkeypatch.setitem(ex.OPEN_SAMPLES_GAPS, "Merge Channels...", "a planted decoder")
    ca.gapped_rows.cache_clear()
    ca.live_mechanisms.cache_clear() if hasattr(ca.live_mechanisms, "cache_clear") else None
    try:
        assert "Merge Channels..." in ca.gapped_rows()
        text = f'"""A note.\n\n`Merge Channels...` needs `{_GD}` first.\n"""\n'
        assert not ca.audit([_plant(tmp_path, "planted.py", text)]).findings
    finally:
        ca.gapped_rows.cache_clear()


def test_a_prose_mechanism_puts_no_junk_in_the_exemption_set(monkeypatch):
    """`live_mechanisms` splits on the last dot, and #147 made most values sentences.

    The split was written when every `MECHANISM_GAPS` value was a dotted class name. After
    #147 twenty of the twenty-one are prose, so it was adding fourteen tokens of the shape
    `java:131-134)` to an **exemption** set — the direction where junk silences a finding
    rather than raising one. A dotted class name has no space and a sentence does, which is
    why this needs no parsing.

    **`Tiff...`/`ij.io.SaveDialog` was the control until
    [#482](https://github.com/aseeber/PyFiji/issues/482), and it is now the finding.** That
    ticket built the chooser, so the row runs and its value is gone — and it was the **last
    value in the whole table with no space in it**, which `writer.DIALOG_ARMS`' comment had
    said in as many words three tickets earlier: *"giving it one would leave that branch
    matching nothing at all."* It did.

    So the split branch is now unexercised by the live tables, and this test says both halves
    of that rather than one: the live tables must still put no junk in the set, and the split
    must still work — asserted against a **planted** value, because a branch tested only by
    whatever the tree happens to hold is a branch that stops being tested the day the tree
    changes. That is the same reason `test_a_planted_open_samples_gap_is_exempt` above plants
    rather than reads.
    """
    live = ca.live_mechanisms()
    assert not [m for m in live if m.startswith("java:")]
    assert not [m for m in live if m.endswith(")") and ":" in m and " " not in m]
    # The finding: no live value is a bare dotted class any more.
    assert not [m for m in live if " " not in m]

    ex = ca._executer()
    monkeypatch.setitem(ex.OPEN_SAMPLES_GAPS, "Merge Channels...", "ij.io." + "SaveDialog")
    ca.live_mechanisms.cache_clear() if hasattr(ca.live_mechanisms, "cache_clear") else None
    ca.gapped_rows.cache_clear()
    try:
        planted = ca.live_mechanisms()
        assert "SaveDialog" in planted and "ij.io." + "SaveDialog" in planted
    finally:
        ca.gapped_rows.cache_clear()


def test_the_prose_hole_is_the_row_at_one_end_and_the_class_alone_at_the_other(tmp_path, monkeypatch):
    """#171's ruling, in the two directions the ticket's own specimen has.

    This test used to pin the hole and say *"delete the test rather than the fix when this
    lands"*. It is re-pointed instead, because what landed split the shape in two rather than
    closing it: `MECHANISM_GAPS` says *"Opener.openResultsTable and a displayed ResultsTable
    (SimpleCommands.java:24)"*, and the two spellings of that true sentence now answer
    differently for a reason rather than by accident.

    **Named row: exempt, and the oracle is #153's.** `rows_in_view` finds the label by its
    own `label` source and `gapped_rows` carries it. So the ticket's premise — that the cause
    was the prose — was wrong twice over: the class names inside a sentence are still
    unreadable, and reading them was never what this specimen needed.

    **The label was `Results... ` until
    [#516](https://github.com/aseeber/PyFiji/issues/516) built it**, and the substitution is
    the specimen expiring in the one way a row-keyed exemption can: the row ran, so it left
    `gapped_rows`, so the sentence that named it stopped being exempt and started being a
    finding. That is the gate working — a claim about a row that no longer waits *is* stale
    — and it is why the fixture now names a row whose own module is still some arms short.
    `Open as Panel` is `SimpleCommands`' and waits on a non-image top-level window for
    `ControlPanel`'s `TreePanel`.

    **The specimen expired a second time at
    [#623](https://github.com/aseeber/PyFiji/issues/623)**, which built `Fonts...` — the row
    that replaced `Results... ` here. Twice is what makes the paragraph above a *rule* rather
    than an account of one ticket: a fixture keyed on *a row that still waits* is a fixture
    with a shelf life, and the shelf is this project's own backlog. `Open as Panel` is the
    third and this class has one other gap left.

    **It expired a third time at [#649](https://github.com/aseeber/PyFiji/issues/649)**, and
    the sentence above was wrong about the way it would go: `Open as Panel` did not *run* in
    the sense the two expiries before it did — nothing was built for it. `a preference write`
    named `Prefs.set`, which the port has had since #30, and ADR 0011 was what held the row
    until [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3. So the shelf life of a
    row-keyed fixture is shorter than *somebody has to build this*: a ruling can expire it
    too, and `ij.plugin.SimpleCommands` now has **no** gap left at all. `Remove Shortcut...`
    was the fourth, chosen because it waited on `Menus.uninstallPlugin` — a method of
    `ij.Menus` with no line in this port, so it could not leave by a reading or an ADR.

    **It expired a fourth time at [#655](https://github.com/aseeber/PyFiji/issues/655), on
    the clause the third expiry had just added.** The method was written, which is the way
    the first two went — and the reason it could be written was R3 again, which is the way
    the third went. Both halves of the shelf-life rule fired on one row at once, so the
    sentence above is not *shorter than somebody has to build this*; it is that **the
    fixture's shelf life is the backlog's, whatever moves the backlog.** `Startup Macros...`
    is the fifth and is chosen on a different principle, stated at
    `test_a_claim_about_a_row_a_live_table_carries_is_never_a_finding`: it is one of six
    labels on one mechanism, so the expiry needs an editor window rather than a ruling.

    **The class moved with it and for the same reason.** `ResultsTable` left
    `owed_by_a_prose_ruling()` on that commit too — the four sentences that named it went
    with the four statics — and the second half of this test needs a class the residue
    still owes, because that is what makes *class alone* a finding at all. `Overlay` is
    `ij1/overlay.py`'s, owed by `Image ▸ Overlay`'s own rulings, so the pairing (a gapped
    row, a transcribed class the residue owes) is the same shape #171 measured. Nothing
    about the ruling moved; the specimen did, twice, on one commit.

    **Class alone: still a finding, and that is the ruling and not the residue.** Both of #96's
    founding specimens are that shape, so requiring a row on `CLAIM` would silence the two
    findings this tool was built for — which is measured in
    `test_the_two_mechanism_claims_ninety_six_found_are_caught_by_the_rule` above, and this is
    the other end of the same clause.
    """
    # Batch 11 (`B11-1`) retired `Startup Macros...` and `Editor`; PR #660 (#652) retired
    # `Threads` and `TextWindow` from the live table. Plant both here to exercise both halves.
    rt = "Text" + "Window"
    monkeypatch.setattr(ca, "gapped_rows", lambda: frozenset({"Threads"}))
    monkeypatch.setattr(ca, "owed_by_a_prose_ruling", lambda: frozenset({rt}))
    named = f'"""A note.\n\n`Threads` refuses at `{rt}`.\n"""\n'
    assert not ca.audit([_plant(tmp_path, "named.py", named)]).findings, (
        "the row is in gapped_rows(), so this is the half #171 closed — and it closed it with "
        "an oracle #153 already built, not with a rule that reads prose")

    alone = f'"""A note.\n\nThe row refuses at `{rt}`.\n"""\n'
    findings = ca.audit([_plant(tmp_path, "alone.py", alone)]).findings
    assert [f.target for f in findings] == [rt], (
        "a claim naming only the class is #171's declared residue, not a bug: closing it needs "
        "either a regex over the rulings or a second field in MENU_GAPS, and both were "
        "measured and refused in tools/claim_audit.py's docstring")
    assert rt in ca.owed_by_a_prose_ruling()


def test_a_claim_under_its_own_strike_is_exempt_and_the_same_claim_without_one_is_not(tmp_path):
    """The second guard #153 wired to one verb, and the reason it is not cosmetic.

    `corrected_above` exists because this repo's correction idiom **quotes** the sentence it
    retires — ADR 0007's struck form is the house style — so a fix written properly *contains*
    the false claim verbatim, and every one of #153's own four fixes tripped the gate on its
    own strike. That guard went on `WANT` and not on `CLAIM`, so the identical strike over
    *"refuses at"* went red for being written correctly. Same cause as the row gate above, same
    one clause, and #171 took both rather than leaving a reader to join two tickets.

    Both directions off one sentence, so the strike is what is being tested and not the
    sentence: struck it is exempt, plain it is a finding.
    """
    rt = "Results" + "Table"
    body = f"the row refuses at `{rt}`"
    struck = f'"""A note.\n\n~~*"{body}"*~~ until #171, which ruled the hole.\n"""\n'
    assert not ca.audit([_plant(tmp_path, "struck.py", struck)]).findings

    plain = f'"""A note.\n\nToday {body}, and nothing has retired that.\n"""\n'
    assert [f.target for f in ca.audit([_plant(tmp_path, "plain.py", plain)]).findings] == [rt]


def test_the_residue_is_derived_from_the_rulings_rather_than_written_down(monkeypatch):
    """`owed_by_a_prose_ruling` is the population #171 turned on, and it must move with the table.

    The hole was priced by **reading** the sixteen prose rulings, which name a dozen classes,
    and it is two when `transcribes` is asked: everything else those sentences name is either
    an English word a menu path capitalised (`Folder`, `Show`, `Image`) or a class this project
    has not transcribed, and neither can reach a finding. That twelve-to-two gap is why the
    ticket's three shapes were all priced against the wrong number, so this is the one figure
    the ruling rests on and it is a derivation.

    **The census beside the number**, which is `claim_audit.TRIAGE_ADMITS`' own argument: a
    bare count says nothing when it moves, and naming the members means a diff shows *which*
    ruling started owing a transcribed class. `IJ.getDirectory` is in it and is not the prose
    shape — it is #153's class/arm gap, where the fix is to sharpen the sentence to the arm.

    **Two to five with [#307](https://github.com/aseeber/PyFiji/issues/307)**, and the census
    is doing exactly what it is for: three names arrive from one ticket's three `MENU_GAPS`
    sentences, and they are three different reasons rather than one slip.

      * `GenericDialog` is **`IJ.getDirectory`'s shape**, the class/arm gap: PyFiji has the
        class and has not got `addSlider`, and the sentence is already sharpened to the arm —
        the declared mechanism is literally `GenericDialog.addSlider`. Sharpening further
        would mean not naming the class at all, which would leave a reader unable to find it.
      * `ImagePlus` is named as **where the field is**, not as what is missing: ADR 0007 put
        the threshold there and `Plane` does not carry it. A sentence about an architectural
        choice has to name both sides of it.
      * `ImageMath` is the **refusing class citing its own arm**, which is new here. It is not
        ADR 0018's lie — that rule is about the *dotted* `ij.plugin.filter.ImageMath`, which
        would send a reader looking for a transcription that exists, and
        `test_image_math.test_a_refused_arm_names_an_image_processor_method_and_not_this_class`
        asserts the dotted name stays out. `ImageMath.java:97-105` points at ij1's source line,
        which is where the reader should go, and it is there because
        `test_command_registry`'s `sources` set says every live refusal cites the file its arm
        stops in.

    **Five to seven with [#288](https://github.com/aseeber/PyFiji/issues/288)**, and the two
    it adds are a **fourth** shape — the one this docstring's own third paragraph named as
    unreachable and was wrong about:

      * `Overlay` and `Options` arrive out of `ij.plugin.OverlayCommands`' eight refusals, and
        neither sentence is naming a class. They are **menu path words** — *"which
        Image > Overlay > Add Image... constructs"*, *"that Image > Overlay > Overlay
        Options... opens"* — exactly the `Folder`/`Show`/`Image` shape above, except that
        `ij1/overlay.py` and `ij1/options.py` both exist, so `transcribes` says yes where it
        said no for the other three. The paragraph above reads *"an English word a menu path
        capitalised … cannot reach a finding"*, and that held only while no menu word
        collided with a module name.
      * Two at once from one ticket, because `Image > Overlay` is a submenu whose own name is
        a class this project builds and whose rows include one called `Overlay Options...`.
        Sharpening is possible here and is refused for the same reason as the other five:
        dropping the path from the sentence would leave a reader who pasted a refusal into an
        issue unable to say which row raised it, and the path is the only part of a
        `NeedsMechanism` message that identifies the row at all.

    **Seven to eight with [#305](https://github.com/aseeber/PyFiji/issues/305)**, and the one
    it adds is the **first** of the eight to be named as a *precondition* rather than as a gap,
    a location or a path word:

      * `FileInfo` arrives from `File ▸ Revert`, whose sentence is *"which File > Revert
        constructs over the image's original FileInfo and hands the image to"*. PyFiji has
        `ij1/file_info.py`, so `transcribes` says yes — and the name is load-bearing anyway,
        because `ImagePlus.revert` returns at `:2303-2306` on a null one. The row is dead
        without a `FileInfo`, and a sentence that dropped it would name a mechanism
        (`ij.io.FileOpener`) whose whole argument is the thing left out.
      * A fifth shape, then: the other seven are what is missing, where the field lives, the
        refusing class's own arm, or a capitalised menu word. This one is what the mechanism is
        *given*. Not sharpenable and not droppable, which is the same conclusion by a third
        route.

    **Eight to nine with [#327](https://github.com/aseeber/PyFiji/issues/327)**, and the one
    it adds is the **fourth** shape again — a capitalised menu word that a new module gave a
    class's name:

      * `Measurements` arrives from `Analyze ▸ Set Measurements...`, whose sentence names the
        row it belongs to and nothing else by that name. `ij1/measurements.py` did not exist
        when the sentence was written; it is `ij.measure.Measurements`, the interface of
        twenty-four bits that dialog sets, and it was added by the same ticket. So this is
        `Overlay`'s and `Options`' collision a third time, and it now has a rule worth
        stating: **a row whose menu label is a plural English noun is one module away from
        this set**, because `plugin_filter.py`'s precedent says an interface of constants gets
        a file of its own and ij1 names those interfaces after what they configure.
      * **Three other names were candidates and none of them is here**, which is the part
        worth reading: `ij.plugin.filter.Analyzer` and `Analyzer.drawLabels` both appeared in
        `ij.plugin.OverlayCommands`' rulings the moment `ij1/analyzer.py` landed, and both
        were **corrected in the sentence** rather than admitted here. The first had become
        ADR 0018's lie outright — `Measure Overlay` said it waited for a class PyFiji now
        builds, when what it waits for is the window — and the second was a method name where
        the file line beside it says the same thing. Sharpening was available for those two
        and is not available for `Measurements`, which is the distinction this set keeps.

    **Nine to thirteen with [#306](https://github.com/aseeber/PyFiji/issues/306)**, the largest
    single move this set has had, and three of the four are a **sixth** shape: a name a ruling
    gives as *the thing PyFiji already has*, which is the ruling's own argument rather than an
    aside in it.

      * `Menus.installPlugin` and `Menus.getCommands` arrive from `Plugins ▸ Shortcuts`' four
        refusals, and both are named to be **denied** as the gap. *"Every write of that method
        is transcribed … what no part of PyFiji can do is show the result"* is what makes
        `Add Shortcut...`'s mechanism an effect rather than a method, and a sentence that
        dropped the name would be claiming the method is missing by silence. `ResultsTable.show`
        is the same move for `List Commands`, at the arm rather than the class — `show`'s
        `"Results"` half is built and its `TextWindow` half is not.
      * So this set now holds names for *both* answers to `transcribes`, and the reason is the
        same one it was opened with: it counts what a sentence names and PyFiji has, and a
        refusal that says **why** a transcribed method is not enough has to name it to say so.
        Not sharpenable in the direction the other five were: there the name could go and the
        sentence survive, here the name is the sentence.
      * `Commands` is the fourth and it is the fourth *shape* again — a capitalised word that a
        window title and two ij1 classes share. `rt.show("Commands")` is `Hotkeys.java:136`
        verbatim, and `ij.plugin.Commands` (`ij1/commands.py`) and `ij.plugin.frame.Commands`
        are two different classes, neither of them this window. Sharpening it means dropping
        ij1's own call from the sentence, which is `Overlay`'s and `Options`' refusal a fourth
        time.
      * **One name was sharpened away rather than admitted**: the same sentence read *"not
        removed until ImageJ restarts"* and now reads *"until a restart"*, because `ij.ImageJ`
        is a class this project builds and the citation `Hotkeys.java:98` carries the dialog's
        exact words anyway. That is the #327 test again — take the sharpening where it is
        available, admit the name where it is not.

    **Thirteen to fifteen with [#324](https://github.com/aseeber/PyFiji/issues/324)**, and the
    two are one of each of the shapes above — the fourth and the sixth, which is #306's own
    mixture and not a new one.

      * `GenericDialog.show_dialog` is the **sixth** shape, `Menus.installPlugin`'s exactly and
        for its reason: `FFT Options...`' ruling names it to say that the *macro* arm of the
        dialog runs — *"GenericDialog.show_dialog returns at :1509-1512 before it lays anything
        out, which is the empty cell the reference recorded"* — so the name is the sentence's
        argument for why the refusal is about a **layout** and not about a widget. Dropping it
        would leave the ruling claiming a dialog PyFiji cannot show at all, which is false and
        is the thing the empty cell disproves. Not sharpenable in the direction the first five
        were.
      * `FFT` is the **fourth** shape and the tightest instance of it this set has: the name is
        the refusing class's own, and it appears in the sentence only inside the citations
        `FFT.java:101`, `:348` and `:289` — the three lines the row's two absences sit on.
        Sharpening it means dropping ij1's file name from a sentence whose whole content is
        where in that file the row stops, which is `Overlay`'s and `Options`' refusal a fifth
        time. `ij1/fft.py` is what makes it a collision at all, and it arrived on the same
        commit as the sentence.
      * **One name was available to sharpen and was**: the same ruling's *"and no field of it
        supplies"* clause names `ij1/generic_dialog.arrange_grid` rather than
        `GenericDialog`, because the missing thing is PyFiji's own layout pass and not ij1's
        class. That is #327's test a third time — take the sharpening where it is available,
        admit the name where it is not.

    **Fifteen to seventeen with [#325](https://github.com/aseeber/PyFiji/issues/325)**, and the
    two are the fourth shape and a **seventh** — and the seventh is the first member this set
    has gained without anybody writing a sentence for it.

      * `Profiler.doOptions` is the **fourth** shape and `FFT`'s instance of it exactly, one
        ticket later: the name is the refusing class's own, and it appears in the sentence only
        inside the citation `Profiler.doOptions:71` — the widget the row stops at.
        `ij1/profiler.py` arrived on the same commit as the sentence, so the collision is the
        module's and not the ruling's, and sharpening it means dropping the one thing in the
        sentence a reader can open.
      * `ij.gui.ProfilePlot` is the **seventh** shape, and **no ruling changed to put it here.**
        It is a mechanism `command_survey.MECHANISM_NAMES` has carried since
        [#290](https://github.com/aseeber/PyFiji/issues/290) and **four** rulings name it —
        `Analyze ▸ Gels`' three and `Analyze ▸ Plot Profile`. What moved is the tree:
        `ij1/profile_plot.py` transcribes the class's two static y-axis fields and its three
        accessors, and **neither of the two members `mechanism_reach.SITES` names** (`<init>`
        and `getProfile`). So `transcribes` now says yes about a class PyFiji has a hundred
        lines of and none of the plotting of.
      * The rule that follows is worth having, because it fires without warning: **a module
        that transcribes a class's static state puts every refusal naming that class into this
        set at once**, whether or not the ticket that added the module wrote any of them.
        `ij1/plot_window.py` landed on the same commit and did not do it, for the only reason
        that matters here — no refusal names `PlotWindow`.
      * Not sharpenable by the ticket that caused it: three of the four rulings are
        `ij1/gel_analyzer.py`'s and the name is the key `MECHANISM_NAMES`' pattern is written
        against, so moving it to `ProfilePlot.<init>` is #290's to take and would re-verdict
        another ticket's rows. Not droppable either — it is what all four rows wait on. This is
        [#289](https://github.com/aseeber/PyFiji/issues/289)'s finding run backwards: there,
        four *false* claims survived four documented blind spots; here a set of true claims
        becomes a collision because somebody else's file landed.

    **Seventeen to eighteen with [#308](https://github.com/aseeber/PyFiji/issues/308)**, and
    the ticket added two sentences of which only one moved this set — which is the finding,
    because the other one was written the same way.

      * `Printer.pageSetup` is the **fourth** shape a third time, `FFT`'s and
        `Profiler.doOptions`' instance exactly: the refusing class's own name, appearing in the
        sentence only inside the citation `Printer.pageSetup:48`, on a commit that also added
        `ij1/printer.py`. Not sharpenable for their reason — the citation is the one thing in
        the sentence a reader can open.
      * **`Printer.print` is cited the same way in the other sentence and is NOT here**, and
        the reason is an **eighth** shape: `transcribes` asks the module for the *method*, and
        `ij1/printer.py` calls it `print_image` because ij1's two `print` overloads have no
        Python spelling and the name is a builtin besides. So this set is sensitive to
        PyFiji's own naming and not only to the sentence and the tree — a method renamed
        around a language collision is invisible to it, and the honest answer for
        `Printer.print(ImagePlus)` is that PyFiji *does* transcribe it.
      * Recorded rather than fixed. Making `transcribes` follow a rename needs a table of what
        PyFiji renamed and why, which nothing in this tree keeps, and inventing one here would
        re-verdict every sentence in both tables. This is one measured instance and no claim
        about how many others there are; `ij1/printer.py`'s own docstring is where the rename
        is stated, so the next reader of this paragraph has somewhere to start.

    **Eighteen to twenty-six with [#321](https://github.com/aseeber/PyFiji/issues/321)**, the
    largest arrival this set has had — seven refusals over seven ij1 classes — and **every one
    of the eight names is a shape already on this list**. That is the finding: a submenu ticket
    with no class in common produced no new *kind* of collision.

      * `ThreadLister.run`, `JavaProperties.run`, `EventListener.run` and
        `Benchmark.analyzeParticles` are the **fourth** shape a fourth through seventh time —
        `FFT`'s, `Profiler.doOptions`' and `Printer.pageSetup`' instance: the refusing class's
        own name inside the citation, on the commit that transcribed it. Not sharpenable for
        their reason — the citation is the one thing in the sentence a reader can open, and
        `test_command_registry`'s `sources` set requires every live refusal to cite the file
        its arm stops in.
      * `ControlPanel` is that shape without the method, and it arrives **twice over**: this
        ticket's own sentence and `simple_commands`' `opencp`, which had said
        *"ij.plugin.ControlPanel's tree window"* and was reworded on the same commit for
        exactly the reason this set exists — the **dotted** name is ADR 0018's lie and the bare
        one is the row's subject. `ImageMath` is the precedent and
        `test_image_math.test_a_refused_arm_names_an_image_processor_method_and_not_this_class`
        is the assertion on the other side of it.
      * `WindowManager` and `Undo.setup` are `ImagePlus`' shape — **named as where something
        is**, not as what is missing. `Control Panel...`' sentence says the row's window is one
        `WindowManager` never hears about, which is a fact about a class PyFiji builds three
        hundred lines of; `Benchmark`'s says `ImagePlus.paste`'s clicked arm is
        `roi.startPaste(clipboard)` **plus** `Undo.setup(PASTE)`, and PyFiji has that half. A
        sentence that named only the missing half would describe the arm wrongly.
      * `IJ.currentMemory` is the same shape with the sign flipped, and it is the one of the
        eight that is droppable: `Monitor Memory...`' sentence says the loop plots
        `IJ.currentMemory`, which PyFiji has, and *"plots the memory in use"* would carry the
        same meaning with no name in it. Kept because the name is the line a reader would open
        (`ij.py:274`), and recorded here so the choice is visible rather than inherited.

    **Twenty-six to twenty-eight with [#358](https://github.com/aseeber/PyFiji/issues/358)**, two
    entries from one ticket, and they are the **first pair where the class named is one the
    same commit built.** Every earlier entry is a class PyFiji does not have; these two are
    `ij.process.ImageStatistics`, which `ij1/image_statistics.py` transcribes.

      * The refusal is real and it is not about the class. `get_statistics` refuses on the
        *option word*: `MIN_MAX` and `MODE` are implemented and the eight bits behind
        `ELLIPSE`, `CENTROID`, `MEDIAN` and their siblings are a method per subclass that
        `Analyze ▸ Measure` will need. So the sentence has to name the class to say which
        options, and a claim naming that class is then judged on the class alone — which is
        the fifth instance of the granularity shape `IJ.getDirectory` is the first of, and
        the only one so far where the honest reading is *"the class is here and the option
        is not"* rather than *"the class is missing"*.
      * `ImageStatistics.getStatistics` arrives beside it for the **fourth** shape's reason,
        `FFT`'s and `Printer.pageSetup`'s: the method appears in the sentence as the thing
        the caller asks for, on a commit that added the module transcribing it. The two are
        one fact at two granularities, and this set holds both because nothing here can tell
        that they are.
      * Recorded rather than fixed, and the fix is somebody else's: a `transcribes` that
        could answer *"yes, for these option bits"* needs the option word in the ruling's
        key, which is `MECHANISM_NAMES`' pattern and therefore #290's.

    Left in rather than filtered, for the reason `IJ.getDirectory` is: excluding them needs a
    rule that reads granularity out of English, which is the same refusal one level down.

    **Thirty-three to thirty-five with [#388](https://github.com/aseeber/PyFiji/issues/388)**,
    and the pair is the fourth-shape one and the granularity one arriving together from one
    class.

      * `StackEditor.convertStackToImages` is `Raw.run`'s shape read from the other end. That
        method is one arm of three in a class the same commit transcribed, so the sentence has
        to name it to say *which* arm stops — and the class it names is one this repo now has
        a file for, which is exactly what makes the claim unresolvable by class alone.
      * `IJ.selectWindow` arrives on the **commit that built it** — #358's pair's shape with
        the granularity one step further in. There the class was built and an option word was
        missing; here the *method* is built and the sentence naming it was about a different
        absence all along. It is in two sentences at once: `ij1/stack_editor.py` names it as the
        thing `addSlice`'s last line calls, and `ij1/commands.py`'s `tab` ruling names it as
        the method whose *timeout arm* the row falls to. Neither sentence claims it is
        absent — the absence both of them are about is `WindowManager.setCurrentWindow` — and
        neither can say so in a way a rule over English could read.

    That second one is the sharpest argument this set makes for existing. The ruling it comes
    from was **wrong before this commit and right after it**: `tab` named that method as its
    gap, which was true right up until the method landed, and `claim_audit` could not have
    caught the moment it stopped being true, because the question it asks — *is the named
    method absent?* — had the same answer on both sides of the commit that corrected it.

    **Thirty-five to thirty-seven with [#335](https://github.com/aseeber/PyFiji/issues/335)**,
    and the pair is the fourth shape twice — with a third sentence written the same way on the
    same commit that is **not** here, which is what makes the boundary legible.

      * `Channels` and `LutViewer` are `FFT`'s and `Printer.pageSetup`'s shape: the refusing
        class's own name, on the commit that transcribed it. Neither is sharpenable.
        `Channels` reaches its sentence as `super("Channels")` — ij1's window title quoted
        verbatim, which is the statement the row stops at — and `LutViewer` as the bare subject
        of *"LutViewer draws a 326x188 image"*.
      * **`ColorPicker` is the third refusal of that ticket and is NOT here**, and the reason is
        purely where the name sits: that sentence spells it only inside the citation
        `ColorPicker.java:25`. So this set's fourth shape is not *"the refusing class was
        transcribed"* — it is *"the refusing class's name appears outside a filename"*, and
        three sentences written by one author on one commit fall on both sides of it. Recorded
        because the distinction had never had a controlled instance: every earlier fourth-shape
        entry arrived alone.

    **Thirty-seven to forty-one with [#340](https://github.com/aseeber/PyFiji/issues/340)**,
    four entries from one ticket — the largest single arrival this set has had — and three of
    the four are the same shape as each other while the fourth is the one worth reading.

      * `BatchMeasure.run`, `BatchConverter.addPanels` and `BatchProcessor.showDialog` are
        `Raw.run`'s and `StackEditor.convertStackToImages`' shape: the refusing class's own
        method, named so the sentence can say **where** the row stops, on the commit that
        transcribed that class. `Process ▸ Batch`'s four rows stop at four different
        statements in three classes, so a sentence that named only the mechanism would leave a
        reader unable to tell which of the four it was about.
      * `GUI.newNonBlockingDialog` is not that shape and not #358's either. It is the
        **mechanism's own factory**, named because the mechanism `ij.gui.NonBlockingGeneric
        Dialog` is only reachable through one of two overloads and the other one's arm PyFiji
        already builds — `ij1/gui.py:107` is the two-argument form, transcribed by #145. A
        sentence naming the class and not the factory would read as *the dialog is missing*,
        which is true of one overload and false of the other; naming the factory is what makes
        the claim checkable by a human, and unresolvable by this tool, at the same time.
      * So the granularity this set exists to record is, for once, **not** class-versus-method:
        both names are methods PyFiji does not have, and the residue is that the *arm* is the
        unit and no rule over English can lift an arm out of a sentence.

    **Thirty-nine to forty-four with [#301](https://github.com/aseeber/PyFiji/issues/301)**
    — and *thirty-nine* is measured off the literal below as it stood one commit earlier,
    where the paragraph above closes at forty-one. The discrepancy is recorded rather
    than resolved: this ticket added to the set and did not go looking for which two
    entries left it between #340 and here. The derivation is the number, which is this
    file's own rule and the reason the count is re-read rather than carried.

    Five from one ticket —
    the largest single arrival this set has had, passing #340's four — and they are
    three shapes, one of which is new here. The ticket's *fourth* refusal is
    the one that is **not** here, which is the controlled instance #335's paragraph wanted
    and did not get.

      * `ScaleDialog.run` and `ParticleAnalyzer.showDialog` are `BatchMeasure.run`'s shape
        exactly: the refusing class's own method, named so the sentence can say **where**
        the row stops. All four of that menu's rows stop inside `ij.gui.GenericDialog` and
        two of them on widgets that already had a name, so a sentence naming only the
        mechanism would not say which row it was about.
      * `Distribution` is the fourth shape — the refusing class's own name outside a
        filename — reaching the sentence as the subject of *"everything Distribution
        computes below :107 is one of its three constructor arguments"*.
      * `FloatProcessor` and `ij.gui.ImageWindow` are **`ImagePlus`' shape and the first
        pair of it**: classes PyFiji has, named to say what the missing thing *is* and
        what it is handed. The one sentence carries both — `ij.gui.HistogramWindow` is
        described as *an `ij.gui.ImageWindow` subclass* and its three arguments are listed,
        the first being the `FloatProcessor` — and neither is sharpenable without leaving a
        reader unable to tell a plot window from a top-level one. That is the residue this
        set exists to record: the unit is the **constructor**, and no rule over English can
        tell a class named as the absence from a class named as its neighbour.
      * **`Calibrator` is the ticket's fourth refusal and is NOT here**, and the reason is
        not where the name sits: that row's sentence is
        `generic_dialog.GenericDialog.TEXT_AREAS_ABSENT`, shared with the method that
        raises it, and the widget's own sentence has no reason to name the class that
        happens to call it. So the boundary #335 drew by *where the name sits* is drawn
        here by *whose sentence it is* — the two rows whose modules write their own
        refusal land, and the one that borrows the dialog's does not.

    **Forty-four to forty-six with [#329](https://github.com/aseeber/PyFiji/issues/329)**, and
    **neither arrival is a sentence this ticket wrote about a thing this ticket is short of.**
    Three rows refused, three sentences were written, and the set moved by two — one of them
    from a sentence written three tickets ago and one through a window title. So this is the
    first arrival here where the honest reading of *"which of the two moved, the sentence or
    the tree"* is **the tree**, for both.

      * `ij.plugin.frame.RoiManager` is #325's shape exactly, and its sharpest instance.
        `ij1/overlay_commands.py`'s two rulings have named that class since
        [#288](https://github.com/aseeber/PyFiji/issues/288) and neither changed a character;
        what changed is that `ij1/roi_manager.py` now transcribes part of the class, so
        `transcribes` answers yes and both rulings joined on the commit that added a **third**
        row's refusal. #325's paragraph predicted this by construction — a module that
        transcribes part of a class puts every refusal naming that class into this set at
        once — and there it was one module's own file doing it. Here the module that moved the
        set is not the module that wrote either sentence.
      * `Fitter` is #335's boundary reached by accident, and measured: the sentence names the
        class **twice**, once as `Fitter.java:42` and once inside `super("Curve Fitter")`, and
        the citation contributes nothing. So the name is lifted out of **ij1's window title**,
        whose second word happens to be the class's name. `Channels` is the standing precedent
        — `super("Channels")`, the statement its row stops at, quoted verbatim — and the
        difference is that there the title *is* the class name and here it merely ends in it.
        The other two of this ticket's three sentences quote titles too (`ROI Manager`,
        `Synchronize Windows`) and neither is a class name, so one of three lands.

    So the boundary #335 drew by *where the name sits* and #301 redrew by *whose sentence it
    is* has a third reading here: **what the sentence is quoting**. A refusal whose stopping
    statement is `super(title)` must quote the title, and whether that costs this set an entry
    is a fact about ij1's choice of window name.

    **Fifty-one to fifty-three with [#380](https://github.com/aseeber/PyFiji/issues/380)** — and
    *fifty-one* is measured off the literal below as it stood one commit earlier, where the
    paragraph above closes at forty-six, which is #301's discrepancy again and recorded the same
    way: the derivation is the number and the running total in these headings is not.

    Both arrivals are `BatchMeasure.run`'s shape — the refusing class's own method, named so the
    sentence can say **where** the row stops, on the commit that transcribed that class. What is
    new is that they are two methods of **one** class, arriving together: `ij.plugin.ScreenGrabber`
    has three rows and they stop in two of its own methods, `captureScreen` at `:48` for two of
    them and `captureImage` at `:78` for the third. #340's argument for naming the method rather
    than the mechanism was that *"four rows stop at four different statements in three classes, so
    a sentence that named only the mechanism would leave a reader unable to tell which of the four
    it was about"* — here all three rows name one mechanism, `java.awt.Robot`, and the method is
    the only thing in the sentence that tells them apart. So the reason holds inside a single class
    as well as across three, which is the direction it had not been tested from.

    **Fifty-three to fifty-four with [#392](https://github.com/aseeber/PyFiji/issues/392)**, and
    the arrival is the **sixth** shape — a name a ruling gives as the thing PyFiji already has
    — reached by a route this set had not seen: **the sentence was narrowed, not written.**

      * `StackStatistics` arrives from `image_statistics.NOT_TRANSCRIBED["limit"]`, which had
        said the `LIMIT` bit was clear in ij1's own default word and left it there. #392 built
        `Image ▸ Stacks ▸ Statistics`, whose plugin sets that bit itself, and measured that ij1
        spends it on a conjunction — so the sentence had to say which of the two paths still
        refuses. It now names the class to say its three methods **do** read the threshold,
        because they are handed an `ImagePlus` where the four subclass constructors are handed
        a processor and ADR 0007's `Plane` carries none.
      * Every previous arrival here came from a sentence that was *added*, or from a module
        landing under a sentence that already existed (#325's `ProfilePlot`, #301's
        `RoiManager`). This is the third route: a live ruling that was made **narrower and
        more true**, and paid for it with an entry. Sharpening is not available — dropping the
        name leaves the sentence claiming the bit is refused everywhere, which the reference's
        four-corner `limit` group disproves — and neither is dropping, because the reader who
        hits the refusal needs to know a path exists that does not.

    **Fifty-four to fifty-six with [#430](https://github.com/aseeber/PyFiji/issues/430)**, two
    names from one sentence — and the arrival's whole interest is the name that is **not** in
    it, because it is the *same name* as one of these, one ticket earlier, in the submenu's
    next row down.

      * `RoiWriter.saveRoi` is `BatchMeasure.run`'s shape — the refusing class's own method,
        named so the sentence can say **where** the row stops, which is `:42` of eighteen
        lines. It is `AVI_` + `Writer.run`'s and `XY` + `Coordinates.run`'s entry a third time,
        on the same mechanism, and it is doing the same work: `ij.io.SaveDialog` now holds
        seventeen labels and the method is what tells a reader which one the sentence is about.
      * `RoiEncoder` is the **sixth** shape — a name a ruling gives as the thing PyFiji
        *already has* — and it is #392's arrival reached from the other direction. That one
        paid an entry for a sentence made narrower; this one pays for a sentence that says the
        row's gap is **one statement deep**, because `ij1/roi_encoder.py` has been transcribed
        and graded byte for byte since [#123](https://github.com/aseeber/PyFiji/issues/123).
        Sharpening is not available: dropping the name leaves the reader unable to tell a row
        waiting on a chooser from a row waiting on a file format, which on this entry is the
        difference between one statement and 479 lines.

    **And `XYWriter.saveXYCoordinates` is not here, for a reason that is about neither the
    sentence nor the tree.** #450's ruling one props line below names its own method in exactly
    the shape ruled above, `ij1/xy_writer.py` defines `save_xy_coordinates`, and `transcribes`
    answers **False** — because `_snake("saveXYCoordinates")` is `save_xycoordinates`, and the
    acronym in the middle of a camelCase name has nowhere to put the second underscore. So the
    boundary this set has redrawn four times — by *where the name sits* (#335), by *whose
    sentence it is* (#301), by *what the sentence is quoting* (#329), and by whether the tree
    moved under a standing ruling (#325) — has a fifth reading, and it is not a boundary at
    all: **a name can miss this set because of how it is spelled.** `saveRoi` has no acronym
    and lands; `saveXYCoordinates` has one and does not. Recorded rather than fixed, for
    `owed_by_a_prose_ruling`'s own reason: the fix is a rule over English identifiers, which is
    the guess #171 spent a ticket refusing, and a `_snake` that special-cased runs of capitals
    would change what every other name in this literal derives from.

    **Fifty-six to fifty-eight with [#373](https://github.com/aseeber/PyFiji/issues/373)**, two
    names from one sentence again, one props line further down — and this pair is the first
    where the *second* name is something the same ticket built.

      * `MeasurementsWriter.save` is the shape above a fourth time: the refusing class's own
        method, named so the sentence can say where the row stops, which is `:39` of
        forty-nine lines. `ij.io.SaveDialog` now holds eighteen labels and the method is what
        tells a reader which one this sentence is about.
      * `ResultsTable.save` is the **sixth** shape a third time — a name a ruling gives as the
        thing PyFiji already has — and it is the sharpest instance of it so far, because the
        method did not exist when the sentence was drafted. `ResultsTable.saveAs` has been in
        the tree since [#327](https://github.com/aseeber/PyFiji/issues/327); `save` and
        `saveAndRename` sat in that module's *no caller here* list until this row became their
        caller. So the entry names something the landing built, while the row it names still
        refuses — which is the distinction this set exists to keep visible, and one a sentence
        naming only the chooser would have flattened.

    **And `TextPanel` and `TextWindow` are not here, for a reason that is about the sentence
    and is not a choice.** `MeasurementsWriter.save` reaches both before it reaches the
    chooser — `:18` and `:21` — and the module's docstring names them at length. The refusal
    does not, because *non-image top-level window* is a declared `command_survey`
    `MECHANISM_NAMES` entry and a sentence matching two entries makes the row's queue position
    depend on the order of that tuple. So the sixth reading of this boundary is the
    `MultiLineLabel` pressure above arriving on a *row* rather than on a phrase: a name can
    miss this set because naming it would have put the row in the wrong queue.

    The planted direction is what makes this a derivation rather than a copy of today's answer.
    """
    # **FIVE DEPARTURES AT ONCE WITH
    # [#502](https://github.com/aseeber/PyFiji/issues/502)**, against the one this set had
    # recorded in its whole history, and the shape is new in both directions: nothing
    # arrived, and nothing any of the five named was *built*. The ticket measured that
    # `GenericDialog.showDialog` returns at `:1509-1512` before `pack()`, so the layout
    # pass six `MENU_GAPS` sentences were filed under gates no committed cell, and the
    # sentences went with the rows -- four of which now run and two of which are
    # `an unbuilt arm`.
    #
    #     ~~`FF` + `T`~~                        `FFT Options...` runs; the module declares
    #                                           no `MENU_GAPS` at all now
    #     ~~`Measure` + `ments`~~               `Set Measurements...` is an unbuilt arm
    #     ~~`Printer.` + `pageSetup`~~          the row runs
    #     ~~`Profiler.` + `doOptions`~~         the row runs
    #     ~~`Particle` + `Analyzer.showDialog`~~  an unbuilt arm
    #
    # **Every one of the five was the fourth shape** -- *the refusing class's own name,
    # appearing in the sentence only inside a citation* -- which the docstring above
    # introduces at `FFT` and then counts seven more times. So the shape this set was
    # best populated with is also the one a mis-filing produces most readily: a sentence
    # that cites where the row stops will name the refusing class whether or not the
    # citation is on the arm the row is graded by. Four of these five cited a statement
    # that **works**; `Printer.pageSetup:48` is `enableYesNoCancel`, built by #378, and
    # `Profiler.doOptions:71` is `addCheckboxGroup`, built by the same ticket.
    #
    # #493's lone departure was *named because it works* -- a class the sentence named to
    # deny it was the gap. These five are the other half of that: a class the sentence
    # named because the row stopped there, on an arm nothing measures. The set's two
    # departure causes are therefore the two halves of #290's naming rule, and both of
    # them arrived as departures rather than as arrivals.
    # **~~`GenericDialog.show_dialog`~~ LEFT with
    # [#539](https://github.com/aseeber/PyFiji/issues/539)**, and it is the set's cleanest
    # departure: the **sixth** shape, admitted at #324 because `FFT Options...`' ruling named
    # it to argue that the macro arm of a dialog runs, and it survived that row's landing
    # because `Roi Defaults...`' ruling made the identical argument in the identical words.
    # #539 built `Toolbar.repaintTool`, that row runs, and its `MENU_GAPS` sentence was
    # deleted — so the name goes with the last sentence that needed it.
    #
    # **The argument itself did not go anywhere, and that is what the departure measures.**
    # The same sentence — *"`GenericDialog.show_dialog` returns at `:1509-1512` before
    # `pack()`"* — is still in `ij1/roi_defaults_dialog.py`'s module docstring and in
    # `tools/command_survey.py`'s retired-entry block, because it is still the reason a click
    # cannot draw this dialog and the row runs anyway. This set reads **refusal sentences**
    # and not prose, so a name can be argued at length in three files and owe nothing, which
    # is the discipline the whole set exists to enforce: a residue entry is a debt a *row*
    # carries, and a row that runs carries none.
    assert ca.owed_by_a_prose_ruling() == frozenset({
        # **`Results` + `Table` LEFT with
        # [#516](https://github.com/aseeber/PyFiji/issues/516)**, by the
        # `Menus.getCommands` route above: the four `SimpleCommands` sentences that named
        # it -- to say the singleton and the window are **built** and one static apiece is
        # not -- are gone with the four statics, and nothing else in the tree owes the bare
        # name. Second departure of the sixth shape, and its cleanest: `ResultsTable.show`
        # below shows the alternative, a sixth-shape name that changed owner rather than
        # leaving.
        # ~~`"IJ." + "getDirectory"`~~ **left with
        # [#561](https://github.com/aseeber/PyFiji/issues/561)**, which built the `else` arm.
        # It is the **first name in this set to leave by having its last unbuilt arm paid**,
        # and that is worth separating from the five departures above: those were sentences
        # that stopped being written, where this is a sentence that could no longer be
        # written truthfully. Fourteen of its arms landed at #500 and the fifteenth — the one
        # that is a dialog rather than a path expression — at #561, so the class/arm gap this
        # entry *names the shape of* has closed on the very name that gave the shape its
        # label. Nine other entries are still described as *"`IJ.getDirectory`'s shape"*;
        # those sentences are about the shape and stay, which is this file's standing rule
        # that a departure does not retire the vocabulary it was the first example of.
        # ~~`"Image" + "Plus"`~~ **left with
        # [#569](https://github.com/aseeber/PyFiji/issues/569)**, with
        # `"Float" + "Processor"` and `"Stack" + "Statistics"` below — **three names on one
        # sentence being rewritten, and three arriving on the same one, so this set turns
        # over by three and does not move.** That is a first: every earlier commit here
        # moved the count.
        #
        # All three were `ij.plugin.Distribution`'s ruling, which used to list what the
        # absent window's constructor is handed — *"the FloatProcessor, the ImagePlus over
        # it and the binned StackStatistics"*. #569 built the class, so the sentence is
        # about something else now (the window's own duplicate of the drawing) and names
        # none of the three. The derivation reads `MECHANISM_GAPS` values and nothing else,
        # which is why one edit to one string moves three entries at once — and why the
        # three it gained are `Histo` + `gram`, `ij.gui.` + `Histogram` + `Window` and
        # `HistogramPlot` + `.show`, every one of them a name that sentence now spells and
        # the tree now transcribes.
        # **~~`"Generic" + "Dialog"`~~ LEAVES with
        # [#630](https://github.com/aseeber/PyFiji/issues/630)**, and it leaves by the
        # plainest route this set has -- the one sentence that named it was deleted because
        # its row ran. `commands.NOT_TRANSCRIBED["quit"]` said `ImageJ.quit`'s thread
        # *"polls every image for unsaved changes, asks a GenericDialog, and calls
        # closeAllWindows"*, and `File > Quit` is built.
        #
        # What makes it worth a paragraph rather than a line is that the clause was **true
        # about ij1 and false about the row**. `ImageJ.java:849` really does build a
        # `GenericDialog`, and `:848`'s first conjunct is `windowClosed`, which is assigned
        # at exactly one statement in that file -- `:670`, inside `windowClosing` -- so the
        # menu row cannot reach the dialog at all. This set's two departure causes are *named
        # because it works* (#493) and *named because the row stopped there* (#502's five);
        # this is a third, **named because ij1 does it somewhere the row does not go**, and
        # it is the one a reader of the sentence could not have caught without counting the
        # assignments to a private field.
        # **`Image` + `Math` LEAVES and `Inter` + `preter` arrives twice, on one commit**
        # ([#578](https://github.com/aseeber/PyFiji/issues/578)), which is this set's
        # **first one-out-two-in** and the first time a departure and an arrival have had
        # the *same* cause. `image_math.MENU_GAPS` emptied, so the one sentence that named
        # this class is gone; the sentences that replaced it in the queue -- four
        # `SimpleCommands` keys, `macro_runner` and `batch_processor` -- name
        # `ij.macro.Interpreter`, which the tree now transcribes, and `curve_fitter`'s
        # bare `Interpreter` comes with it.
        #
        # So the residue grew by paying a refusal. That is not a defect in the set, it is
        # what the set is for: a row that now waits on a *member* of a class this port has
        # is exactly the claim this tool cannot lift out of a sentence, and there are
        # **nine** such members behind the eight labels left on that name.
        "Inter" + "preter", "ij.macro." + "Interpreter", "ij.macro." + "Functions",
        "Over" + "lay", "Opt" + "ions",
        # ~~`"File" + "Info"`~~ **left with
        # [#581](https://github.com/aseeber/PyFiji/issues/581)**, with
        # `FileInfoVirtualStack.init` and `ij.io.FileOpener` below -- see the block there.
        # **`Comm` + `ands` LEFT with
        # [#535](https://github.com/aseeber/PyFiji/issues/535)**, with `Chan` + `nels` below,
        # and the pair is the first time two entries have left this set on one commit for the
        # same reason — both sentences deleted because both rows run. **It is also the entry
        # whose departure settles what the fourth shape was measuring.** This name arrived as
        # the fourth *shape*, a capitalised word a window title and **two** ij1 classes share,
        # and the docstring's §`Commands` paragraph records that `rt.show("Commands")` at
        # `Hotkeys.java:136` reaches it as well. That second reader is still in the tree, so a
        # set keyed on *"the bare name appears outside a filename"* would have kept this entry
        # — and `claim_audit` drops it, because the four `ij.plugin.frame.Commands` sentences
        # that put it here are gone and `Hotkeys`' is a quoted string the tool resolves
        # offline. The shape was never *"a word two classes share"*; it was *"a word a
        # **refusal** needs outside a filename"*, and only a landing that removed one of the
        # two readers could tell those apart.

        # **`Menus.` + `installPlugin` LEFT with
        # [#515](https://github.com/aseeber/PyFiji/issues/515)**, and it is the one
        # departure in this set whose *presence here was the point of the mechanism it
        # came from*. `command_survey.MECHANISM_NAMES` declared `a menu bar that gains a
        # row after the build` as **named for an effect and not for a method ... the only
        # one here whose ij1 method PyFiji has already transcribed** — which is exactly the
        # predicate this set keys on, a ruling naming a method the port has. So the entry
        # was not a blunt edge of the tool: it was the tool correctly reporting a sentence
        # whose whole argument is *"the method is here and the moment is not"*, and it
        # leaves the instant that stops being true.
        #
        # **Nothing replaces it, and the replacement's absence is the other half.** The
        # re-filed sentences name `Menus.updateImageJMenus`, which `transcribes` answers
        # **False** for — `ij1/menus.py` has no `update_imagej_menus` — so the new ruling is
        # one this tool can resolve offline and never enters the residue. A mechanism named
        # for a method the port lacks costs this set nothing; one named for an effect the
        # port's own method cannot produce costs it an entry for as long as the effect is
        # missing. Third departure, and the first with a successor sentence that pays no
        # successor entry.
        # **`Menus.` + `getCommands` left with
        # [#493](https://github.com/aseeber/PyFiji/issues/493)**, and it is the **first
        # departure this set has recorded**: every entry above it is an arrival. `Plugins >
        # Shortcuts > List Commands` was the only ruling that named the method, to deny it as
        # the gap — *"Everything above that line is here: commands_table fills one Command and
        # one Plugin cell per row out of Menus.getCommands()"* — and the row runs now, so the
        # sentence is gone and nothing else in the tree owes the name.
        #
        # That is the sixth shape's own ending, and it is worth one line: a name admitted here
        # because *the name is the sentence* leaves when the sentence does, which a name
        # admitted for the fourth shape (a citation, a capitalised word) would not. The two
        # kinds are distinguishable by how they arrive and now also by how they go.
        #
        # `ResultsTable.` + `show` stays and changes owner on the same commit. It was
        # `List Commands`' — *"`show`'s `\"Results\"` half is built and its `TextWindow` half
        # is not"* — and is now `List Elements`', which names the arm to say that the window
        # is **built** and the sixteen columns above it are not. The same name, the same
        # shape, opposite arguments.
        #
        # **`ResultsTable.` + `show` LEFT with
        # [#519](https://github.com/aseeber/PyFiji/issues/519)**, by the `Menus.getCommands`
        # route exactly: `List Elements` runs, its sentence is gone, and nothing else in the
        # tree owes the name. So a name that *changed owner* once still goes the same way the
        # second time, which is the one thing the entry above could not say — the owner change
        # bought it one ticket and did not change its kind.
        #
        # **And it did not leave alone: `Analyzer.` + `drawLabels` arrived on the same
        # commit**, the sixth shape again and for the same argument one menu over.
        # `overlay_commands.NOT_TRANSCRIBED["options"]` names it to say that **PyFiji has it**
        # — `analyzer.draw_labels` — and that the statement beside it,
        # `overlay.drawBackgrounds(true)` at `RoiProperties.java:246`, is one of ADR 0007
        # §6's five. Without the name the sentence would read as if the whole cell were
        # missing, when half of it is a call this port makes.
        #
        # One in, one out, both sixth shape, both in the same file, and the pair is the
        # cleanest statement this set has of what it actually collects: **not absent methods,
        # but methods a refusal has to name in order to be honest about where it stops.**
        "Analyzer." + "drawLabels",
        # **`ResultsTable.` + `saveAs` arrived with
        # [#507](https://github.com/aseeber/PyFiji/issues/507) and LEFT with
        # [#516](https://github.com/aseeber/PyFiji/issues/516)**, one ticket later, and it is
        # the shortest residency this set has had. It arrived as a shape nothing else here
        # has: a method `ij1/results_table.py` transcribes, named in a refusal because its
        # *output* was said to disagree with ij1's. The entry closed
        #
        #     the tool is right that PyFiji has `save_as`, and the ruling is right that the
        #     row waits on it
        #
        # and the second half was false. #516 compared the file against the digest the cell
        # is written in -- a four-byte SHA-256 prefix (`command_effects.js:669`, `:695-705`),
        # where the test guarding the sentence had used a `zlib.crc32` -- and the bytes are
        # Fiji's exactly on both specimens once `Prefs.dontSaveHeaders` is set the way the
        # sweep's own `Edit > Options > Input/Output...` row, 232 rows upstream, left it.
        #
        # **So this residue has now admitted an entry on a false premise, and that is the
        # most useful thing it has recorded about itself.** The entry was unliftable for the
        # ordinary reason -- `transcribes` answers True for the class and the method -- and
        # the clause that said *"a reader who trusts that answer would look for the gap
        # somewhere else"* was exactly right about the mechanism and exactly wrong about
        # where the gap was: there was no gap, and the residue's own un-liftability is what
        # made the claim look examined. A name this tool cannot lift is a name nothing
        # automatic will ever re-check.
        # ~~`"ij.gui." + "Profile" + "Plot"`~~ **LEFT with
        # [#570](https://github.com/aseeber/PyFiji/issues/570), and `"ij.gui." + "Plot"`
        # arrived on the same commit — a straight swap, and this set's first.** Every
        # departure above is a sentence being deleted, retired or rewritten; every arrival is
        # a class the tree started transcribing. Here one ticket did both, to two classes in
        # one package, in opposite directions.
        #
        # The departing name went because **no prose ruling spells it any more**: the two
        # refusals that did were re-pointed at `ij.gui.Plot.getSize` and
        # `ij.gui.Line.getPixels`, and the entry retired from `MECHANISM_NAMES` with it.
        # The arriving name went in because `ij1/plot.py` transcribes `Plot.java` and three
        # rulings still name the bare class — `ij.io.FileOpener`'s `:164-167`,
        # `ij.io.FileSaver`'s `:110-116` and `CurveFitter`'s own plot window. **All three
        # want the serialisation half of that class, not the drawing half**: `new Plot(imp,
        # InputStream)` and `Plot.toByteArray` are an `ObjectInputStream` and an
        # `ObjectOutputStream` over a `PlotProperties` and a `Vector<PlotObject>`.
        #
        # So the entry above's rule — *a module that transcribes a class's static state puts
        # every refusal naming that class into this set* — generalises one step and gets
        # sharper: **a module that transcribes any part of a class does.** The residue is a
        # census of names a sentence cannot be granular about, and a class with two unrelated
        # halves is the case where that costs most. Two of the three rulings were stale in
        # their *reasons* when this landed (*"nothing in PyFiji builds a plot"*) and neither
        # was wrong in its verdict; both are corrected in place.
        #
        # ~~`"ij.gui." + "Plot"`~~ **LEFT with
        # [#588](https://github.com/aseeber/PyFiji/issues/588)**, on the same deleted
        # sentence as `Fitter` — see the entry below. The paragraph above named three
        # rulings as the reason it was here and **only one of them was ever visible to this
        # derivation**: `CurveFitter`'s own plot window, which was a `MECHANISM_GAPS` value.
        # `ij.io.FileOpener`'s and `ij.io.FileSaver`'s are raises inside methods, which this
        # loop does not read. So an entry that looked like it was held up by three sentences
        # was held up by one, and the paragraph could not have known: it was reasoning about
        # the prose rather than about the table.
        # #321's eight. Spelled in halves like the rest, so this file is not its own hit —
        # `prose_pins`' and `redaction_sweep`'s idiom, and the reason the assertion above can
        # be a literal at all.
        # **`Java` + `Properties.run` LEFT with [#500](https://github.com/aseeber/PyFiji/issues/500)**, and
        # it is the departure the `Menus.getCommands` entry above predicted the shape of
        # without predicting the cause: the sentence did not go, it was **rewritten**, and
        # the name went out of it. `JavaProperties.run`'s old refusal opened *"the
        # system-property table this row is a dump of -- JavaProperties.run's first
        # statement is show(\"java.version\") at :16"*, where the new one names
        # `JavaProperties.doFullDump` and `System.getProperties()`. Both sentences are
        # about the same row and the same class; only one of them spells a method this
        # repository has a file for.
        #
        # So this set can lose a member to a *sharpening*, which neither of the two
        # departure causes above covers -- #493's was *named because it works* and #502's
        # five were *named because the row stopped there, on an arm nothing measures*. A
        # third: **named because the sentence was the best available and a better one does
        # not need the name.** The row still refuses and the class is still PyFiji's.
        # **`Undo.` + `setup` LEFT WITH [#527](https://github.com/aseeber/PyFiji/issues/527)**,
        # and it is a **fourth** departure cause: the sentence that named it was *replaced*,
        # because the row stopped somewhere else. `Benchmark`'s refusal said
        # `ImagePlus.paste`'s clicked arm is `roi.startPaste(clipboard)` **plus**
        # `Undo.setup(PASTE)` -- the `ImagePlus` shape, naming a half PyFiji **has** so the
        # arm is not described wrongly. #527 built the macro arm, `Benchmark.analyzeParticles`
        # re-filed onto `IJ.setAutoThreshold` one statement down, and the new sentence has no
        # reason to mention `Undo` at all.
        #
        # So the three causes on record -- *named because it works* (#493), *named because
        # the row stopped there on an arm nothing measures* (#502) and *named because the
        # sentence was the best available* (#392) -- gain a fourth: **named by a sentence the
        # row outgrew.** The distinguishing test is that nothing about `Undo.setup` changed;
        # the row moved. `Bench` + `mark.analyzeParticles` stays, because the replacement
        # sentence still cites where the row stops.
        #
        # And the successor pays no entry, which is the set's own rule working: the new
        # sentence names `IJ.setAutoThreshold`, `transcribes` answers **false** for it
        # (`ij1/ij.py` has the class and not the method), so it is resolvable offline. #515's
        # `Menus.installPlugin` was the first departure with a successor sentence and no
        # successor entry; this is the second, and the two together say the shape is a habit
        # of re-filing rather than a coincidence.
        "Thread" + "Lister.run",
        # **`Event` + `Listener.run` left with [#538](https://github.com/aseeber/PyFiji/issues/538)**,
        # which built the four listener registries and made that row run. The departure is
        # the ordinary kind — the sentence it lived in was deleted — but the *arrivals* are
        # the entry worth keeping, because there were four and this set has none of them.
        # The first draft of `orthogonal_views.NOT_TRANSCRIBED_SENTENCE` named the two
        # registries #538 built and the two ij1 constructors that install the six it did not,
        # to say plainly which half had been paid; all four are things this port transcribes,
        # all four landed here, and the sentence was rewritten rather than the set widened.
        # **This set catching four names at once is what stopped a refusal from reading as a
        # progress report**, which is the nearest thing it has had to a positive control:
        # every other entry here arrived because somebody wrote a sentence and nobody read it
        # back, and this one arrived and was gone inside the hour.
        # **AND `Bench` + `mark.analyzeParticles` DID NOT STAY: it was swapped for
        # `Bench` + `mark.run` by [#638](https://github.com/aseeber/PyFiji/issues/638)**,
        # together with `IJ.` + `setAutoThreshold` leaving and **three** `ImagePlus`-shaped
        # names arriving — `ImagePlus`, `ImagePlus.paste` and `IJ.isMacro`. Four in, two
        # out, on one sentence, which is the largest single-sentence churn this set has had
        # after #586's four-name arrival and #636's four-name departure.
        #
        # **The shape is the fourth cause again — *named by a sentence the row outgrew* —
        # and it has now fired twice on the same row in opposite directions.** #527 retired
        # `Undo.setup` because the new sentence had no reason to mention it; #638 retires
        # `IJ.setAutoThreshold` and brings `ImagePlus.paste` back, because the new sentence
        # has every reason to mention it again. The row did not move toward anything: it was
        # re-filed onto the statement #321 had it on, and the names followed the sentence
        # both times.
        #
        # The three arrivals are all the `ImagePlus` shape — *named as where something is*,
        # the classes this port has and the sentence names to say which half is paid. The
        # new refusal explains why a flag the driver sets is off by the second pass, and it
        # cannot do that without naming `IJ.isMacro` (built), `ImagePlus.paste` (built, on
        # its other arm) and `ImagePlus` itself. **A refusal that has to explain a mechanism
        # rather than name one costs this set three entries**, and that is the price of the
        # explanation rather than a defect in it.
        #
        # **AND THE THREE `ImagePlus`-SHAPED NAMES LEAVE AGAIN WITH
        # [#642](https://github.com/aseeber/PyFiji/issues/642), FIVE TICKETS AFTER THEY
        # ARRIVED.** `ImagePlus`, `ImagePlus.paste` and `IJ.isMacro` go, `Benchmark.run`
        # stays, and nothing arrives: the new sentence names
        # `ij.measure.ResultsTable.sort(String)` and `ComparableEntry`, and
        # `transcribes(ResultsTable, sort)` answers **false** so the first is resolvable
        # offline and the second is a class this port has no line of.
        #
        # **That is the fourth cause firing a third time on this one row, and the third time
        # it has reversed direction.** #527 retired `Undo.setup`, #638 brought
        # `ImagePlus.paste` back, #642 takes it away — the row has not stopped refusing
        # once in any of the three, and the residue has churned by eight names across them.
        # Every churn was a sentence being re-written and none was a debt being paid or
        # incurred, which is this set's own rule (*it measures how rulings are phrased, not
        # what the port is missing*) measured over the longest run of re-filings in the
        # tree.
        #
        # The departure is also the clean form of #638's own closing sentence. That entry
        # said *"a refusal that has to explain a mechanism rather than name one costs this
        # set three entries, and that is the price of the explanation rather than a defect
        # in it."* The explanation is gone because there is nothing left to explain: the
        # mechanism is built, the row's stop is one statement, and a sentence that names one
        # statement names nothing this port has.
        #
        # **~~`"Bench" + "mark.run"`~~ LEAVES WITH
        # [#647](https://github.com/aseeber/PyFiji/issues/647)**, by the first cause: the
        # mechanism is built, the row runs, and `benchmark.NOT_TRANSCRIBED_SENTENCE` is
        # deleted outright. It is the **last** of the five names this one row has put into
        # this set across six re-filings — `Undo.setup`, `ImagePlus`, `ImagePlus.paste`,
        # `IJ.isMacro` and this one — and it is the only one that survived every churn,
        # because every sentence the row ever had had to say *where* it stopped.
        #
        # **What the whole run shows is that this set tracks sentences and not debts**, and
        # the row is the cleanest demonstration of it in the tree: eight names churned
        # across three reversals while the port's actual shortfall went from a canvas
        # gesture to a plugin filter to a rasteriser to one statement, and not one of those
        # four moves is legible here. The arrival/departure column measures how a ruling is
        # phrased. That is what it is for, and this is what it looks like when the phrasing
        # moves six times and the debt moves once.
        # **~~`"Control" + "Panel"`~~ AND ~~`"Window" + "Manager"`~~ LEFT TOGETHER with
        # [#631](https://github.com/aseeber/PyFiji/issues/631)**, and the pair is this set's
        # first **double** departure out of one landing where the two entries had different
        # shapes. `ControlPanel` was the fourth shape without a method and had arrived twice
        # over — `control_panel`'s own sentence and `simple_commands`' `opencp` — and both
        # went: the first was deleted when the row ran, the second was re-filed onto
        # `a preference write`, which names no class this port transcribes. `WindowManager`
        # was `ImagePlus`' shape, *named as where something is*, and it left on the first of
        # those two sentences alone, because nothing else in the tree owed the bare name.
        #
        # **The departure that is worth reading is the second one.** `opencp`'s sentence did
        # not lose its name by the gap being paid, the way every departure above it did — the
        # gap *was* paid, and the sentence moved **forward** to two statements standing in
        # front of the paid window. So this set has a third departure cause: a refusal that
        # outlives the mechanism it named and stops naming it. A reader of the two entries
        # above would predict a name leaves when its row runs or when its sentence is
        # deleted; here the row still refuses and the sentence is still a sentence.
        #
        # **~~`"IJ." + "currentMemory"`~~ LEFT with
        # [#657](https://github.com/aseeber/PyFiji/issues/657)**, by the first cause and
        # not the third: `ij1/memory_monitor.py`'s refusal was the only sentence in the
        # tree that named it, the row runs, and the sentence is deleted. What makes the
        # departure worth a line is the entry above, which admitted this name as *the one
        # of the six where the method PyFiji has is the one the sentence cites* -- a
        # refusal that names something **built** in order to say what it is short of.
        #
        # That shape is now unrepresented here, and its exit is clean: the row that
        # carried it did not stop citing `IJ.currentMemory`, it stopped having a
        # sentence. A residue entry admitted for *naming a built thing* can only ever
        # leave that way, because the thing it names cannot become more built.
        # #358's two -- and it is one now.
        #
        # **[#545](https://github.com/aseeber/PyFiji/issues/545) takes the class out and puts
        # three methods in**, which is this set's first swap of a *granularity* rather than a
        # name. That ticket's first draft declared `ij.process.ImageStatistics` as a mechanism
        # for `Remove Outliers...`, and `claim_audit --check` refuted it in one line:
        # `ij1/image_statistics.py` transcribes that class whole, so the claim named something
        # built. The mechanism was renamed to `ImagePlus.getRawStatistics` -- the six-line
        # door, `ImagePlus.java:1111-1117` -- and the class's own entry here went with the
        # sentence that had carried it.
        #
        # The three arrivals are what the two *rewritten* refusals now name, and all three are
        # the fourth shape (a method named as the thing a caller asks for):
        # `ImageStatistics.getStatistics`, back after leaving at #352 by the route its own
        # paragraph below predicted -- a sentence naming it was written again --
        # and `FloatProcessor.process` and `ShortProcessor.process`, which
        # `image_math.NOT_TRANSCRIBED["gamma"]` names because `ImageProcessor.gamma` is
        # `process(GAMMA, value)` and those two arms are where the absence actually is.
        #
        # **ALL THREE LEFT TOGETHER AT
        # [#556](https://github.com/aseeber/PyFiji/issues/556)**, which is this set's largest
        # single departure and its first *group* one -- #352's was one entry. They left for
        # the reason they arrived: they were the three names #545 wrote into two refusal
        # sentences, and #556 built what both sentences were about, so the sentences went and
        # the names went with them.
        #
        # **The round trip is eleven tickets and it is worth reading as one event.** This set
        # held `ij.process.ImageStatistics` until #545 refuted it and swapped in three
        # methods; #556 retired all three; and the *class* entry two shapes up never came
        # back, because what was absent was never the class. So a granularity swap is not
        # only a sharpening -- it is a bet that the finer names will be retired together, and
        # here that bet paid: three names in, one commit, three names out, one commit.
        #
        # ~~"Float" + "Processor.process"~~
        # ~~"Image" + "Statistics.getStatistics"~~
        # ~~"Short" + "Processor.process"~~
        # **#392's one, and it is the sixth shape arriving from a sentence that was *narrowed*
        # rather than written.** `image_statistics.NOT_TRANSCRIBED["limit"]` used to say the
        # bit was clear in ij1's default word and stop; #392 built the one row that sets it,
        # found ij1 spends it on `limitToThreshold && ip.isThreshold()`, and had to say which
        # of the two paths still refuses. The sentence now names `Stack` + `Statistics` to say
        # its three methods **do** read the threshold -- the class PyFiji has, given as the
        # ruling's own argument for why the remaining refusal is about a `Plane` and not about
        # the bit.
        #
        # Not sharpenable in the direction the first five were: dropping the name leaves the
        # sentence claiming the LIMIT bit is refused everywhere, which is the thing the four
        # corners of `docs/wayfinder/stack-statistics-reference.tsv`'s `limit` group disprove.
        # Not droppable either -- a reader who hits the refusal needs to know there is a path
        # that does not.
        #
        # ~~`"Stack" + "Statistics"`~~ **left with
        # [#569](https://github.com/aseeber/PyFiji/issues/569)** — and the paragraph above
        # is why it is worth a line rather than a deletion: **the sentence it describes is
        # unchanged.** `image_statistics.NOT_TRANSCRIBED["limit"]` still names the class
        # for exactly the reason given, and it is still in the tree. What went is a
        # different sentence in a different module: `ij.plugin.Distribution`'s ruling,
        # which also named the class and is the only one of the two this derivation can
        # see, because the loop reads `MECHANISM_GAPS` **values** and that table holds
        # rows' rulings and not modules' prose. So a name can leave this set while every
        # argument this file records for its presence is still true, and the entry below
        # is the one that was doing the work.
        # **`ImageStatistics.getStatistics` LEFT THIS SET with
        # [#352](https://github.com/aseeber/PyFiji/issues/352), and it is the first departure
        # this set has recorded.** #358 admitted it as the *fourth* shape -- a method named in
        # a sentence as the thing a caller asks for -- and the sentence was `ij1/fft.py`'s
        # `NOT_TRANSCRIBED["forward"]`, the only one in the tree that named it. #352 built the
        # row that sentence refused for, the sentence went, and the entry went with it. The
        # class above stays, because `image_statistics.NOT_TRANSCRIBED["options"]` still names
        # it for the eight option bits.
        #
        # What that pair shows is what #388's entry argued in the abstract: the two
        # granularities are one fact and this set holds both because nothing here can tell,
        # so **they do not have to leave together** -- the method's ruling was retired by a
        # ticket and the class's is still live. A departure is as much a finding as an
        # arrival, and this is the shape that says so.
        # #331's three, and not one of them is a missing class — all three are the
        # granularity shape `IJ.getDirectory` is the first of.
        #
        # `Raw.run` and `TextFileReader.run` are the first entries here that are a **method
        # of the very class the sentence is about**: each of those two rows *is* its class
        # (`Raw.java` is 67 lines and `TextFileReader.java` is 18), so the refusal has to name
        # the method to say where in ij1 the click stops, and the class it names is one this
        # repo does have a file for.
        #
        # `Prefs.get` is the sharpest instance of the shape yet: `ij1/prefs.py` transcribes
        # it, and it is in `avi_reader`'s sentence because the thing that refuses is an
        # **argument Java evaluates before the call** — so the class is here, the method is
        # here, and what is missing is one of `IJ.getDirectory`'s ten unbuilt arms, which the
        # same sentence names and which this set already holds one entry for.
        #
        # **`Prefs.` + `get` LEFT with [#500](https://github.com/aseeber/PyFiji/issues/500) and
        # `AVI_Reader.showDialog` arrived in the same sentence**, which is the first time
        # one rewrite has moved this set in both directions at once. The paragraph above
        # is what became false: the thing that refused is no longer *"an argument Java
        # evaluates before the call"*, because that arm is built -- so `Prefs.get` is out
        # of the sentence and the method the click now stops in is in it. The new name is
        # the fourth shape again (`AVI_Reader.showDialog:529`, inside a citation), and
        # `AVI_Reader` the bare class was already here from #331, so the pair is a class
        # and one of its methods in this set at once -- #388's two-granularities argument
        # arriving inside a single sentence rather than across two.
        #
        # ~~`"AVI_Reader." + "showDialog"`~~ **left with
        # [#507](https://github.com/aseeber/PyFiji/issues/507)**, and the pair came apart the
        # way the paragraph above describes it being formed. That ticket drove the row and
        # found `MENU_GAPS` declaring the *click*'s sentence while `avi_reader._refuse` raises
        # the macro arm's; the live refusal is now `DEMUXER_SENTENCE`, which cites
        # `AVI_Reader.java:1488-1560` and names the class without the method. So `AVI_Reader`
        # the bare class stays -- it has been here since #331 -- and its method goes, which
        # makes this the first time this set has lost the finer of two granularities and kept
        # the coarser. #388's argument reversed: a sentence about a *class*-sized absence has
        # no method to name, and the demuxer is 1,634 lines.
        #
        # ~~`"AVI_" + "Reader"`~~ **left with
        # [#637](https://github.com/aseeber/PyFiji/issues/637)**, after 306 issue numbers —
        # the longest any name has stayed in this set — and the departure is a **fifth**
        # cause. The four recorded are *named because it works*, *named because the row
        # stopped there*, *named because ij1 does it somewhere the row does not go*, and the
        # claim moving into prose nothing audits. This one is none of them: the class is
        # transcribed now, `DEMUXER_SENTENCE` is struck, and the five arms that still refuse
        # are named in `avi_reader.ARM_GAPS` by **arm** rather than by class. So the name
        # left because the sentence that owed it got *finer*, which is the exact inverse of
        # the paragraph above — #507 lost the method and kept the class, and #637 loses the
        # class without gaining a method, because `ARM_GAPS` keys on a word (`imageio`,
        # `yuv`, `avi2index`, `oversized`, `hyperstack`) and not on an ij1 name at all.
        # **A residue of class names cannot hold a refusal that has stopped being about a
        # class**, and that is the reading this departure is worth.
        # **`Macro.` + `getValue` arrived with the same ticket**, from
        # `ij1/batch_measure.py`'s re-filed sentence: `DirectoryChooser`'s macro arm reads
        # `Macro.getValue(options, title, null)` and has **no `path=` fallback**, which is
        # the fact that explains why the harness got a real dialog where `SaveDialog` would
        # have answered silently. `ij1/macro.py` transcribes `getValue`, so the name is
        # here -- and it is not droppable, because without it the sentence cannot say why
        # this row of the four in its submenu is the one that cost 1,200 ms.
        #
        # ~~`"Macro." + "getValue"`~~ **left with
        # [#561](https://github.com/aseeber/PyFiji/issues/561)**, with the sentence that
        # carried it: `batch_measure.NOT_TRANSCRIBED_SENTENCE` is struck, because the row
        # runs. The fact it was keeping is **not lost** — it moved into
        # `ij1/directory_chooser.py`'s docstring, which is prose this tool does not audit —
        # and that is the honest reading of this departure: an entry here can leave because
        # the claim became false, or because the claim moved somewhere nothing checks it.
        # This one is the second kind, and it is the first in this set.
        # ~~`"Raw." + "run"`~~ **left with
        # [#510](https://github.com/aseeber/PyFiji/issues/510)**, this set's fifth departure
        # and the second of `Stack` + `Editor.convertStackToImages`' kind: the row runs, so
        # the sentence that named it is gone and there is nothing for the entry to name.
        # `Text` + `FileReader.run` stayed, and the pair was worth reading apart — they
        # arrived together at #331 as *"the first entries here that are a method of the very
        # class the sentence is about"*, and only one of them was waiting on a class.
        #
        # **And it left two tickets later, with
        # [#528](https://github.com/aseeber/PyFiji/issues/528), for the identical reason
        # `Raw.run` did**: the row runs. So the pair that arrived together and was read apart
        # leaves together after all, by the same route and nineteen tickets apart — which is
        # the strongest case this set has that *the first entries here that are a method of
        # the very class the sentence is about* was a shape rather than a coincidence of #331.
        #
        # **Two arrived in its place and both are the same shape it left under**, which is
        # why the set grew by one over a ticket that ran two rows:
        #
        #   * `FileInfoVirtualStack.init` — the refusing class's own method, named because
        #     `File ▸ Import ▸ TIFF Virtual Stack...` re-filed onto a call its *own* class
        #     makes (`:78-82`) and the sentence has to say which of the class's methods
        #     stops. `FileInfoVirtualStack` the bare class was already here from #331, so
        #     this is #388's two-granularities pair forming again — and forming the way
        #     `AVI_Reader`'s did, from a sentence rewritten after the row was driven.
        #   * `ij.io.FileOpener` — the **sixth** shape, *a name a ruling gives as the thing
        #     PyFiji already has*, and the sharpest instance of it yet: the class was built
        #     by this very ticket, and it is in `file_info_virtual_stack`'s sentence
        #     precisely to say that it is **no longer** what the row waits on. `ResultsTable.
        #     save`'s entry above is the closest precedent and it is the weaker one — there
        #     the method was built by the landing and the name was incidental; here the
        #     sentence's whole job is to point past a class the same commit finished.
        #
        # **~~`FileInfoVirtualStack.init`~~, ~~`ij.io.FileOpener`~~ and ~~`File` + `Info`~~
        # ALL LEFT WITH [#581](https://github.com/aseeber/PyFiji/issues/581)**, on the
        # deletion of `file_info_virtual_stack.NOT_TRANSCRIBED_SENTENCE` -- **three names
        # out, nothing in**, because the row runs and the module has no `MENU_GAPS` left.
        #
        # Read against #580's four-out-nothing-in one commit earlier, the pair is the same
        # departure twice and the difference between them is which shape the names were.
        # #580's four were **all** the sixth (*a name a ruling gives as the thing PyFiji
        # already has*). These three are **three different shapes in one sentence**:
        # `FileInfoVirtualStack.init` is the refusing class's own method, `ij.io.FileOpener`
        # is the sixth, and `File` + `Info` is the *subject* of the absent method -- the
        # thing `getTiffInfo` returns, which the sentence had to name to say what was owed.
        #
        # **And the third one is a shape this set has never had leave before: a name whose
        # subject was neither built nor retired.** `ij1/file_info.py` has existed since #43
        # and still does; the name left because the one sentence that mentioned it stopped
        # being written. So a residue entry can go without anything in the port changing
        # about the thing it names, which is the clearest statement available of what this
        # set actually measures -- **how the port's rulings are phrased**, not what the port
        # has. Three departure causes were complete at #580 (a sentence that stopped being
        # written, one that could no longer be written truthfully, one whose subject was
        # built); this is the first of the first kind where the name is a class the tree
        # transcribes and goes on transcribing.
        # #388's two -- see the docstring. The second is named by the commit that built it.
        # ~~`Stack` + `Editor.convertStackToImages`~~ **left with
        # [#501](https://github.com/aseeber/PyFiji/issues/501)**, which is this set's **fourth**
        # departure and the plainest of the four: #352's went because the row it refused for
        # was built and the sentence went with it, #493's and #494's the same way, and this one
        # goes because the method itself was transcribed. The sentence that named it is gone
        # because there is nothing left for it to name.
        # ~~`"IJ." + "selectWindow"`~~ **left with
        # [#613](https://github.com/aseeber/PyFiji/issues/613)**, and it is the only entry in
        # this set whose **arrival and departure were both about the same method being
        # built**. The docstring records the arrival: it came in *on the commit that built
        # it* (#388), because building `IJ.selectWindow` is what let `Put Behind [tab]`'s
        # sentence move one call down to `WindowManager.setCurrentWindow` -- and a sentence
        # that re-aims past a method has to name the method it is re-aiming past. #613 built
        # that next call, the row runs, `commands.NOT_TRANSCRIBED["tab"]` is deleted, and the
        # name goes with it.
        #
        # **So the whole life of this entry was one sentence pointing one call further down
        # than the port had reached, twice.** It is the fourth departure cause stated
        # precisely: not *the subject was built* (it was built on arrival), not *the sentence
        # stopped being written* alone, but *the sentence ran out of places to move*. A
        # residue entry whose name is already transcribed is an entry waiting for the thing
        # below it, and this set cannot tell one of those from an ordinary debt -- which is
        # the reading #388's arrival paragraph in the docstring was reaching for and could
        # not finish, because the other end had not happened yet.
        # **#501's three, all from ONE sentence, and the sentence is a re-filing.**
        # `hyper_stack_converter.WINDOW_REPLACEMENT_ABSENT` moved from
        # `ij.gui.ImageWindow.close` -- built -- to `ij.gui.ImageWindow`'s replacing
        # constructor, and saying *which* constructor costs three names this port has:
        #
        #   * `StackWindow` is the class `HyperStackConverter.java:229` literally writes
        #     (`new StackWindow(imp2)`), and `ui/stack_window.py` is its two lines. The
        #     sentence has to name it to say the row's statement is not the gap -- what the
        #     row waits on is inside the *superclass* constructor that one delegates to. This
        #     is the **sixth** shape, a name a ruling gives as the thing PyFiji already has,
        #     and it is the first instance where naming it is the sentence's whole correction.
        #   * `Undo` and `Undo.reset` are the row's **only measured effect**: its cell moves
        #     `undo=1>0` and nothing else, and all three `Undo.reset()` call sites on that path
        #     are inside the constructor (`WindowManager.java:48` twice and `:431`). A sentence
        #     that named the constructor without them would leave a reader unable to connect
        #     the one moved key to the one absent mechanism, which is the connection the
        #     re-filing is *for*.
        #
        # Sharpening is not available on any of the three, and dropping them is what the
        # entries above call the cheaper mistake: `ij1/undo.py` and `ui/stack_window.py` being
        # finished is precisely what makes the sentence informative. Three names from one
        # sentence is this set's largest single-sentence arrival since #430's two, and the
        # first where every one of them is the sixth shape.
        #
        # **~~`Stack` + `Window`~~, ~~`Un` + `do`~~, ~~`Undo.` + `reset`~~ and
        # ~~`ij.gui.` + `Image` + `Window`~~ ALL LEFT WITH
        # [#580](https://github.com/aseeber/PyFiji/issues/580)**, on the deletion of that one
        # sentence — **four names out, nothing in, and the largest single-sentence departure
        # this set has recorded**, against #569's three in and three out on one sentence being
        # *rewritten*.
        #
        # The pair with that landing is the reading. There the sentence was re-aimed and the
        # set turned over without moving; here the sentence is **deleted**, because the row
        # runs and `hyper_stack_converter.WINDOW_REPLACEMENT_ABSENT` is gone rather than
        # struck through. Four names a ruling owed, all four of the sixth shape (*a name a
        # ruling gives as the thing PyFiji already has*), and every one of them discharged by
        # the mechanism arriving rather than by anybody editing English.
        #
        # So the three departure causes this set has are now complete and distinguishable: a
        # sentence that stopped being written (#502's five), a sentence that could no longer
        # be written truthfully (#561's `IJ.getDirectory`), and a sentence whose **subject**
        # was built (these four). Only the third kind takes every name a ruling carries,
        # because the ruling itself ceases to exist.
        # ~~`"Stack" + "Window", "Un" + "do", "Undo." + "reset"`~~ — see above.
        # #335's two, both the fourth shape, and the pair is a **contrast** rather than a
        # repetition: three of that ticket's six rows refuse and only two of the three land
        # here. `Chan` + `nels` is the class's own name reaching the sentence through
        # `super("Channels")` -- ij1's window title quoted verbatim -- and `Lut` + `Viewer`
        # reaches it as the bare subject of *"LutViewer draws a 326x188 image"*. The third
        # refusal, `Color Picker...`, names `ColorPicker` **only inside the citation
        # `ColorPicker.java:25`**, and that is not a claim this set can see. So the
        # difference between a member and a non-member here is whether ij1's class name
        # also happens to be a word the sentence needs outside a filename, which is the
        # fourth shape's boundary drawn by three sentences written on one commit.
        #
        # **`Chan` + `nels` LEFT with [#535](https://github.com/aseeber/PyFiji/issues/535)**,
        # and it is the cleanest departure of the fourth shape this set has had: the sentence
        # that carried it was deleted because the row runs, so the name goes with the claim
        # rather than being sharpened out of a claim that stayed. The contrast the paragraph
        # above drew now reads one way further — of #335's three refusals, the one that never
        # entered this set (`Color Picker...`) and the one that entered it (`Channels Tool...`)
        # have both since been built, and `Lut` + `Viewer` is the only one of the three still
        # refusing. So the boundary this set drew between the three had nothing to do with
        # which would land first, which is the right answer and worth having confirmed: a
        # residue entry is a statement about **where a name sits in a sentence** and never
        # about how far the row is from running.
        #
        # ~~`"Lut" + "Viewer"`~~ **LEFT with
        # [#622](https://github.com/aseeber/PyFiji/issues/622), and the row still refuses** —
        # which is the paragraph above tested from the one side it had not been. `Chan` +
        # `nels` left because its sentence was deleted; this one leaves because its sentence
        # was **rewritten**, and the rewrite moved the class name from the bare subject into
        # a citation. *"LutViewer draws a 326x188 image"* became *"LutViewer.java:116-118
        # asks for three times"*, which is exactly `Color Picker...`' shape — the name
        # appears only inside a filename — so the third of #335's refusals has now occupied
        # both sides of the boundary this set draws, without the row moving an inch towards
        # running. The fourth shape's boundary is a property of English, and a landing that
        # makes a refusal *more* precise can cross it in either direction.
        # #340's four -- see the docstring. Three are the refusing class's own method
        # and the fourth is the mechanism's factory, which is the first entry here that
        # is a method of a class **neither** refusing nor missing: `ij.gui.GUI` is built
        # (`ij1/gui.py`), and what is absent is the overload this one reaches.
        #
        # **Two of the four left with [#536](https://github.com/aseeber/PyFiji/issues/536)
        # and one arrived**, and the pair that left is the one the paragraph above singles
        # out. `GUI.` + `newNonBlockingDialog` was *the first entry here that is a method of
        # a class neither refusing nor missing*, admitted because the absent thing was an
        # **overload** and this set keys on names rather than on signatures — and that is
        # exactly the shape a ticket can discharge by writing the overload. It leaves with
        # `Batch` + `Processor.showDialog`, because the two batch sentences were rewritten
        # together: they now name `Batch` + `Processor.addPanels`, which arrives for
        # `Batch` + `Converter.addPanels`' reason one line up — a method of the refusing
        # class that the port does not have.
        #
        # So an overload-shaped entry is a **resolvable** one, and this set has now watched
        # one resolve. The distinction it draws is between a sentence naming a method the
        # port lacks (invisible here, judged offline) and a sentence naming one the port
        # *has* under a name that hides a missing sibling — and the second kind is a debt
        # with a landing at the end of it, where the fourth and sixth shapes above are not.
        # ~~`"Batch" + "Measure.run"`, `"Batch" + "Converter.addPanels"`,
        # `"Batch" + "Processor.addPanels"`~~ — **all three left with
        # [#561](https://github.com/aseeber/PyFiji/issues/561)**, and the three go out by
        # **two different routes on one commit**, which no earlier departure here has done.
        # `BatchMeasure.run` and `BatchConverter.addPanels` leave because their rows run, so
        # the sentences naming them are gone — `Scale` + `Dialog.run`'s route. The third
        # leaves while its row still refuses: `BatchProcessor`'s two labels re-filed onto
        # `GenericDialog.TEXT_AREAS_ABSENT`, which is `ij.gui.GenericDialog`'s own sentence
        # and names no method of `BatchProcessor` at all.
        #
        # **That third one is the overload-shaped entry's end**, and it ends the opposite way
        # the paragraph above predicted. It arrived at #553 as `addPanels` replacing
        # `showDialog` — *"a method of the refusing class that the port does not have"* — and
        # the prediction was that *"an overload-shaped entry is a resolvable one"*, meaning a
        # ticket writes the overload. What happened is that the **owner changed**: the row's
        # refusal stopped being this class's sentence, so there is no method to name and
        # nothing was written. A debt can be discharged by somebody else taking the loan.
        # #301's five, the largest arrival here -- see the docstring. Two are the refusing
        # class's own method, one is the fourth shape, and the last two are one sentence
        # naming a class PyFiji has to say what the absent window IS and what it is handed.
        # The ticket's fourth refusal borrows the dialog's own sentence and names no class.
        #
        # **`Scale` + `Dialog.run` left with
        # [#553](https://github.com/aseeber/PyFiji/issues/553)**, and it is the plainest
        # departure this set has had: the row runs, so the sentence that named the method
        # is gone and nothing replaced it. Four of #301's five remain, which is the ratio
        # #301's own paragraph predicted without meaning to -- it called these two *"the
        # refusing class's own method, named so the sentence can say **where** the row
        # stops"*, and an entry of that shape is the one kind this set can lose by a
        # landing rather than by a rewording. The other three name a class PyFiji has or a
        # class it lacks, and neither of those goes away when a row starts running.
        #
        # **It is also a `Batch` + `Converter.addPanels` control**, two lines up: #553
        # re-aimed that sentence at the chooser its Buttons open and the entry did not
        # move, because the last-dot token is the same method either way. A re-aimed
        # refusal keeps its residue entry and a paid one loses it.
        # ~~`"Float" + "Processor"`~~ **left with
        # [#569](https://github.com/aseeber/PyFiji/issues/569)**, the third of the three
        # that one rewritten sentence took. `"Distri" + "bution"` **stays**, on the same
        # sentence, because the new one names the class as the row's own plugin — which is
        # the distinction this set keeps making and the clearest instance of it yet: one
        # edit, one string, three names out and the fourth untouched.
        # `"ij.gui." + "Image" + "Window"` stood here and left with #580 — see the block
        # above, which is where all four of that departure are recorded together.
        # ~~`"Distri" + "bution"`~~ and ~~#569's three~~ **all four left together with
        # [#598](https://github.com/aseeber/PyFiji/issues/598)**, and it is this set's
        # largest single departure after #502's five — with the opposite cause. #502's five
        # went because six sentences turned out to be filed under a gate no cell measures;
        # these four go because the one sentence that carried all four was **deleted**, the
        # row runs and `ij.plugin.Distribution` has no `MENU_GAPS` entry at all.
        #
        # Their arrival notes are kept below because each named a different shape and three
        # of the four are now answered rather than merely gone:
        #
        #   * `Distri` + `bution` was the fourth shape — the refusing class's own name as
        #     the subject of *"everything Distribution computes below :107"* — and it
        #     **stayed** through #569's rewrite, which took the other three out of the same
        #     string. One edit, one string, three names out and the fourth untouched; and
        #     this edit takes the fourth, which is what a paid row does that a re-aimed one
        #     cannot.
        #   * `Histo` + `gram` was a **row label and a class name at once** — the sentence
        #     said `Analyze > Histogram` takes a different constructor, and the bare word is
        #     `ij.plugin.Histogram`. A set keyed on the class could not tell which was
        #     meant, which is #171's hole exactly, and the hole closes here by the sentence
        #     going rather than by the ambiguity being resolved.
        #   * `ij.gui.` + `Histogram` + `Window` was the **mechanism's own name**, a class
        #     PyFiji partly had — *the row waits on part of a class that exists*, the state
        #     this derivation was built to surface. It surfaced it for twenty-nine tickets
        #     and the part was then built, which is the entry doing its whole job.
        #   * `Histogram` + `Plot` + `.show` was `IJ.getDirectory`'s shape, the class/arm
        #     gap: the sentence named the method to say which door the row does **not**
        #     take. That reading survives in `ij1/histogram_window.py`'s docstring, where it
        #     is prose and owes nothing — this set reads refusal sentences and not prose.
        # #329's two -- see the docstring. Neither comes from a sentence that ticket wrote
        # about a thing it is short of: one is another module's ruling joining because the
        # class became transcribed, and one is lifted out of ij1's window title rather than
        # out of the citation beside it.
        #
        # **One of the two left with [#537](https://github.com/aseeber/PyFiji/issues/537),
        # and it is this set's first departure by *row*.** `ij.plugin.frame.` + `Roi` +
        # `Manager` was here because `ij1/overlay_commands.py`'s two rulings named the class
        # and `ij1/roi_manager.py` transcribed part of it; #537 built the window those two
        # rows hand an overlay to, and both sentences were **struck through in place** —
        # `~~...~~` plus *"both run as of #537"* — which is this tree's idiom for a refusal
        # that was paid rather than re-pointed. Every earlier departure named above went
        # because a sentence was replaced (#502's), because the row got past the name
        # (#493's), or because the ruling was sharpened; this one went because the thing
        # refused was **built and both rows run**, and a struck sentence is no longer a
        # present-tense claim, so the name leaves without a character of it being deleted.
        # The entry's arrival note one paragraph down predicted the arrival route and said
        # nothing about the exit, and the exit is its mirror: a module transcribing *part*
        # of a class drags every refusal naming that class in at once, and transcribing
        # enough of it to run the rows lets them all out at once. Here there were two and
        # they left together, on the commit that made them unnecessary.
        #
        # ~~`"Fit" + "ter"`~~ **LEFT with
        # [#588](https://github.com/aseeber/PyFiji/issues/588), and it took `ij.gui.Plot`
        # out with it — two names on one deleted sentence, which is this set's largest
        # single-sentence departure after #580's four.** `Curve Fitting...` runs, so
        # `fitter.MENU_GAPS` is **deleted** rather than struck through, and both names were
        # in that one value: the class twice (`Fitter.java:42` and `super("Curve Fitter")`,
        # the reading three paragraphs up) and the plot once (*"whose plot (:135-146) is an
        # ij.gui.Plot window of its own"*).
        #
        # **That is the sharpest available statement of what this derivation reads.** Three
        # other rulings in the tree still spell the bare class `ij.gui.Plot` —
        # `file_opener.py:427`'s live `NotTranscribed`, `file_saver.py:476`'s and
        # `distribution.py:102`'s — and none of them has ever been in this set, because the
        # loop below walks `MECHANISM_GAPS` and `OPEN_SAMPLES_GAPS` and nothing else. A
        # refusal raised *inside a method* is invisible here however bare its class name is;
        # only a refusal a **row** is registered under counts. So the paragraph above's
        # *"which of the two moved, the sentence or the tree"* has a third answer on this
        # landing: neither — what moved is whether the sentence is in the table at all.
        #
        # And `ij.measure.CurveFitter` did **not** arrive to replace it, which is the thing
        # to check rather than assume: `ij1/curve_fitter.py` transcribes that class and
        # `CurveFitter.get_plot` now raises by name, but that raise is inside a method and
        # the row it is reachable from runs. #581's correction — point a refusal at the
        # method when the tree transcribes the class — is about a different reader
        # (`live_mechanisms`), and this set would not have seen it either way.
        # #320's one, and it is the **first member that arrives on the same commit that made
        # its class transcribed**. Every earlier arrival of this shape was somebody else's
        # ruling joining later: #329's `RoiManager` came in because another module's #288
        # sentence suddenly named a class the tree had gained, and #325 measured four rulings
        # joining at once with none of them changing. This one is both halves at once —
        # `ij1/recorder.py` is the module and `Record...`'s own sentence is the ruling.
        #
        # It is `Chan` + `nels`' shape and it could not have been otherwise. A refusal whose
        # stopping statement is `super(title)` must quote the title, and this class's title is
        # its own name: `super("Recorder")`. `Synchronize Windows` is the one row in the tree
        # where that quote is the *label* instead, and `Curve Fitter` and `ROI Manager` are
        # two where it is neither — so whether a `PlugInFrame` refusal costs this set an entry
        # is decided by ij1's choice of window name and by nothing the refusal can do.
            # **#406's one, and it is the first member this set has gained from a *mechanism*
            # ticket rather than from a row ticket.** `ui/plug_in_frame.PlugInFrame` is now
            # transcribed, and **six** refusal sentences still name the class it is --
            # `Commands...`, `Curve Fitting...`, `Monitor Memory...`, `ROI Manager...`,
            # `Record...` and `Synchronize Windows`, whose own stopping statement is a
            # `super(title)` call into it. So this is `Roi` + `Manager`'s shape at six times
            # the scale: other modules' rulings joining the residue because the class became
            # transcribed underneath them, and not one sentence rewritten.
            #
            # **What those six sentences say is now imprecise, and the imprecision is worth
            # stating exactly rather than being repaired in passing.** Each reads *"a non-image
            # top-level window for ij.plugin.frame.PlugInFrame, which this class's constructor
            # is"*, and after #406 the frame is there while the subclass's window is not: what
            # `Commands...` is short of is a `java.awt.List` of 20 rows it fills from a
            # preference. The mechanism queue's name is still the right name -- a *window* is
            # what is missing -- and the class the sentence points at is no longer the thing it
            # lacks.
            #
            # **Six and not twenty-four is itself the reading**, and it is the one #406 got
            # wrong at raising time: that entry of the queue holds 24 labels naming **eight**
            # different window classes, and `PlugInFrame` is the largest group rather than the
            # whole of it. `tests/test_plug_in_frame.py` derives the split; the consequence
            # here is that re-pointing the sentences is six edits and not eighteen, against a
            # blast radius -- `test_command_registry.py`'s `sources` set losing
            # `PlugInFrame.java` and gaining up to six files -- that is the same either way.
            # #406 states it and does not do it, which is why this entry is a paragraph and not
            # a name: a residue member nobody wrote down a reason for is indistinguishable from
            # one nobody noticed.
            #
            # **Six is three now, and the member survives, which is the whole of what this
            # entry is for.** #537 freed `ROI Manager...`, #535 freed `Commands...` and
            # [#547](https://github.com/aseeber/PyFiji/issues/547) freed
            # `Synchronize Windows`; the three that remain are `Curve Fitting...`,
            # `Monitor Memory...` and `Record...`. A residue member is kept alive by **any**
            # live sentence naming the class, so halving the census moves nothing in the
            # frozenset — and the re-pointing #406 declared and did not do has now been
            # overtaken for half of its own population by the rows simply landing. Three edits
            # left rather than six, and the blast radius #406 priced has shrunk with it:
            # `test_command_registry.py`'s `sources` set has already lost `RoiManager.java`
            # and `SyncWindows.java` to the same route.
            #
            # **~~Three is zero and THE MEMBER LEAVES~~, with
            # [#657](https://github.com/aseeber/PyFiji/issues/657)**. #588 freed
            # `Curve Fitting...`, #597 freed `Record...` and this one freed
            # `Monitor Memory...`, so the six sentences #406 counted are none and the
            # entry goes with the last of them. **The re-pointing #406 declared and did
            # not do was never done, and is now unowed**: six edits became three became
            # zero by the rows simply landing, over 251 tickets and five tickets.
            #
            # That is the reading this paragraph was kept alive for, and it comes out
            # the opposite way from how it was framed. The entry argued that a residue
            # member survives any one row landing because **any** live sentence keeps it
            # -- true, and what it could not say is that the population only ever
            # shrinks: no new sentence has named this class since #406 built it, because
            # a refusal written after a class is transcribed does not name the class. So
            # a residue entry admitted by a mechanism ticket has a half-life and not a
            # balance, and the sibling entry below -- `PlugInDialog`, five sentences at
            # #499 and five now -- is the control that says so: nothing has landed under
            # it, and its count has not moved either.
            # **#499's one, and it is the paragraph above happening a second time to the
            # sibling class.** `ui/plug_in_dialog.PlugInDialog` is now transcribed and **five**
            # refusal sentences still name the class it is -- `Brightness/Contrast...`,
            # `Color Balance...`, `Window/Level...`, `Channels Tool...` and `Threshold...`,
            # each of whose stopping statement is a `super(title)` call into it. Not one
            # sentence was rewritten; the class became transcribed underneath them.
            #
            # **Six and five is the whole difference between this entry and the one above**,
            # and it is the measurement rather than the bookkeeping. `PlugInFrame`'s group was
            # six labels when #406 built it and six still name it; `PlugInDialog`'s was six and
            # **five** name it, because `Color Picker...` is the one #499 freed. So the two
            # entries are the same shape with one number apart, and the number is the ticket's
            # whole output -- which is the clearest thing this set has ever been able to say
            # about a mechanism landing, and it can say it only because the two classes are
            # 59 and 61 lines of the same code.
            #
            # **What the five sentences say is now imprecise in exactly the way #406's six
            # are**, and the imprecision is stated rather than repaired: each reads *"a
            # non-image top-level window for ij.plugin.frame.PlugInDialog, which this class
            # extends"*, and after #499 the dialog is there while the subclass's window is
            # not. What `Brightness/Contrast...` is short of is a `ContrastPlot` canvas, four
            # `java.awt.Scrollbar`s and a worker thread. The queue's name is still right -- a
            # *window* is what is missing -- and the class the sentence points at is no longer
            # the thing it lacks. `docs/wayfinder/plug-in-dialog.md` §3 is where the five are
            # read one at a time.
            "ij.plugin.frame." + "Plug" + "InDialog",
            # **#356's three, and the third is a shape this set has not had: a class named in
            # a refusal sentence because it WORKS.**
            #
            #   * `Compiler.edit` is `Batch` + `Measure.run`'s shape exactly -- the refusing
            #     class's own method, named so the sentence can say where the row stops, on a
            #     class `ij1/compiler.py` transcribes whole.
            #   * `GenericDialog.addMessage` is `GUI.newNonBlockingDialog`'s: a method of a
            #     class that is neither refusing nor missing. `ij1/generic_dialog.py` is two
            #     thousand lines and `add_message` is built; what is absent is the component
            #     ij1's own `addMessage` constructs for a string with a newline in it, and the
            #     sentence has to name the method to say which of that class's many widgets
            #     leads there.
            #   * `OpenDialog` is the new one. It reaches `Edit...`'s sentence through
            #     *"OpenDialog's three-argument constructor at :219 is title-keyed with no
            #     path= fallback, so the dialog showed and the sweep's dismisser cancelled
            #     it"* -- which is not a statement about anything PyFiji lacks. The chooser is
            #     built (`ij1/open_dialog.py`, #43); the sentence names it to explain why the
            #     row's measured cell never reached the window below it.
            #
            # So every earlier member here is a class the sentence names because something
            # about it is absent, borrowed, or handed to the absence; this one is named
            # because the row got past it. `transcribes` cannot tell the two apart and no rule
            # over English could -- which is this set's whole subject, arrived at from the one
            # direction it had not been approached from.
            #
            # **Two of the three left with [#495](https://github.com/aseeber/PyFiji/issues/495)**,
            # and it is the **second and third departures this set has recorded** -- #493's
            # `Menus.` + `getCommands` was the first. `Compiler.edit` and `Open` + `Dialog`
            # both reached this set through one sentence, `ij1/compiler.NOT_TRANSCRIBED["edit"]`,
            # and that sentence is gone because the row runs: `ij.plugin.frame.Editor` is built,
            # so `:46-47` is two statements rather than a refusal.
            #
            # **Both were members of the *"named because it WORKS"* shape this entry opened**,
            # and both leaving on one commit is the shape's own argument arriving in reverse.
            # A name that is here because the row got past it is a name that leaves the moment
            # the row stops needing a sentence at all -- where a name that is here because
            # something is absent survives its row. `GenericDialog.addMessage` is the one of
            # the three that stays, and it is the one of the three whose subject is absent.
            #
            # ~~`"GenericDialog." + "addMessage"`~~ **left with
            # [#507](https://github.com/aseeber/PyFiji/issues/507), and the sentence above is
            # the thing it falsifies.** Its subject *is* still absent — `ij.gui.MultiLineLabel`
            # is as unbuilt today as it was — and the name left anyway, because every sentence
            # that named the method named it for a row that turned out not to be waiting on it:
            # the refusal is raised in `generic_dialog.layout` and `GenericDialog.showDialog`
            # returns above `layout` under macro options, so all four cells were taken past it.
            #
            # So this set has a **third** way to lose a name, and it is the one the paragraph
            # above declares impossible. A name leaves when the row got past it (*named because
            # it works*), when the absence is paid — and now when the absence is real, unpaid,
            # and was never on the arm anything measured. The residue tracks **rulings**, and a
            # ruling can be withdrawn without its subject changing at all.
            # **~~#380's two~~ LEFT with [#599](https://github.com/aseeber/PyFiji/issues/599)**,
            # and they are this set's largest single departure since #493's apart from #598's
            # four:
            #
            #     ~~`Screen` + `Grabber.captureScreen`~~   `Capture Screen` and
            #                                              `Capture Delayed...` run
            #     ~~`Screen` + `Grabber.captureImage`~~    `Capture Image` runs
            #
            # They were the **fourth** shape -- the refusing class's own name, appearing only
            # inside a citation that says *where* the row stops -- and they leave by the
            # second cause rather than the first: **the absence was paid**, not revealed to
            # have been on an arm nothing measured. That matters because the two entries were
            # admitted together to make a point about #340's naming rule holding *inside* one
            # class, and the point survives their departure: three rows named one mechanism
            # and the method was the only thing telling them apart, right up to the commit
            # that made all three run.
            #
            # **A pair that arrived together and left together, which this set has now seen
            # twice** -- #495's `ij.plugin.frame.Editor`/`Editor.saveAs` below is the other,
            # and the two are not the same shape. Those were one class under two spellings,
            # so one of them had to go when the other did. These were two *different*
            # methods, and they left together only because one ticket paid one mechanism that
            # both of them cited. So a pair leaving together says nothing about the pair; it
            # says the sentences were about the same wall.
            # **#495's two, and they are one class arriving under both of its spellings.**
            # `ij.plugin.frame.Editor` is built, and `ij.plugin.TextWriter`'s refusal names it
            # twice: the dotted form for `saveText:22`'s `instanceof` and `Editor.saveAs` for
            # the writer one statement past it. So the sentence is `IJ.` + `getDirectory`'s
            # class/arm shape and `Text` + `Roi`'s *named because it works* shape at once --
            # the class is here and the method is not, and the sentence has to say both to be
            # about the right statement.
            #
            # **This is the first pair in this set where the two names are the same class**,
            # and the reason is that `transcribes` reads the last dot: `ij.plugin.frame.Editor`
            # resolves through the dotted spelling and `Editor.saveAs` through the bare one, so
            # one class in one sentence contributes two members. `ij.text.` + `TextWindow` did
            # not do this at #483, because that sentence named the class alone; what makes the
            # difference is naming a *method* of a built class beside its dotted name.
            #
            # **And the pair came apart at
            # [#528](https://github.com/aseeber/PyFiji/issues/528), which is the reading that
            # makes the paragraph above checkable.** ~~`ij.plugin.frame.` + `Editor`~~ left
            # with `Text...`'s sentence; `Edi` + `tor` **stays**, on
            # `ij1/simple_commands.py`'s `Startup Macros...` and
            # `Interactive Interpreter...`. So the two members one sentence contributed were
            # never one fact: the dotted spelling belonged to the sentence that named a method
            # beside it and the bare one belongs to two other sentences entirely, and only a
            # landing that deleted the first sentence could separate them.
            # Batch 11 (`B11-1`) retired `Startup Macros...`, removing `"Edi" + "tor"` and `"Sta" + "rtup"`.
            # **#315's one, from a two-row ticket, and it is the shape #356 opened three
            # entries up: a class named in a refusal sentence because it WORKS.**
            # `Help ▸ About ImageJ...` names `Text` + `Roi` to say where it stops --
            # `AboutBox.java:48` hands it `SansSerif PLAIN 45` and `updateBounds` asks
            # `stringWidth` for an advance `src/pyfiji/ij1/font_advances.txt` has no row at --
            # and on the *same call* that module answers the row's other six boxes. So it is
            # `Open` + `Dialog`'s member rather than `Compiler.edit`'s: named because the row
            # got past it, not because anything about it is absent. What is absent is one line
            # of a data file, which no class name can point at.
            #
            # **~~`Text` + `Roi`~~ LEAVES with
            # [#636](https://github.com/aseeber/PyFiji/issues/636)**, and the departure is
            # the entry above read backwards. It arrived at #315 on `About ImageJ...`'
            # sentence as a class *named because it works*; that row ran at #589 and the
            # name stayed, because `calibration_bar.NOT_TRANSCRIBED` was naming it too --
            # for the opposite reason, as the class ij1's fork goes to and this port does
            # not have. So one name sat in this set for 321 issue numbers meaning two
            # contradictory things, and only the second sentence's deletion could remove
            # it. A residue is a set of **names**, and a name carries no record of which
            # sentence put it there.
            #
            # **The ticket's other row contributed nothing, and that is the entry worth
            # reading.** `Help ▸ Refresh Menus` first carried a sentence that *listed* the
            # five statements of `Menus.updateImageJMenus` PyFiji answers, and this sweep read
            # all five as owed -- `ij.IJ.error` among them -- because it cannot tell a class
            # named because it is absent from one named because it is present, which is this
            # set's whole subject. The sentence was rewritten to refer to
            # `imagej_updater.UPDATE_IMAGEJ_MENUS` instead, which is `image_info`'s rule for
            # the same hazard, and the residue fell by one before this literal was touched.
            # A refusal that itemises what it has already built pays for it here.
            # **#333's one, and it is the pair's *asymmetry* that is worth recording.**
            # `File ▸ Save As`'s two invariant rows both name a method of their own refusing
            # class -- `Stack` + `Writer.showDialog:189` and this one -- and only one of them
            # lands here, because `transcribes` asks whether a `def` of that name exists.
            # `ij1/text_writer.py` has `save_text`, so the sentence's method is transcribed and
            # the name joins; `ij1/stack_writer.py` has no `show_dialog`, because the statement
            # that stops it is inside an *argument* and `default_directory` is what that
            # argument's evaluation was given as a name.
            #
            # So two modules written to one pattern, refusing on one commit, split across this
            # boundary on nothing but which Python `def` the reading happened to want. That is
            # the same blindness `Screen` + `Grabber.capture_screen` shows `port_barrier` one
            # tool over -- a predicate over `def`s cannot see the shape of the Java -- and it is
            # the first time this set has had both halves of it on the same commit.
            #
            # **GONE with [#528](https://github.com/aseeber/PyFiji/issues/528)**, and the
            # asymmetry this entry was written about survives it reversed: `Stack` +
            # `Writer.showDialog:189` never landed here and never left, and this one landed
            # because `ij1/text_writer.py` had a `save_text` def and left because the same def
            # stopped refusing. So a predicate over `def`s saw this row arrive and depart and
            # saw its sibling do neither, across two landings and seven tickets — the blindness
            # the entry names is stable rather than accidental, which is the only way to tell a
            # blind spot from a miss.

            # **#336's one, and it is the first entry here whose sentence names a method in
            # order to say which of *four* statements of that method it means.** `Stack` +
            # `Inserter.run` writes `IJ.showMessage` four times with one title, and the cell
            # the reference recorded is that title -- so the sentence has to carry a line
            # number, and carrying one means naming the method it is in. `Batch` +
            # `Measure.run`'s shape with the reason inverted: #340 named the method because
            # four rows stopped in four classes, and here one row stops at one of four
            # statements in one method.
            #
            # It lands because `ij1/stack_inserter.py` has a `run` def -- `transcribes`' test
            # -- and the module transcribes the whole of that method down to the refusing
            # line, which is the ticket's own point rather than an accident of the predicate.
            # **Its sibling row on the same commit contributes nothing here**, which is the
            # other half of the reading: the same submenu, the same tier, and a class that
            # runs has no ruling to owe.
            #
            # **GONE with [#509](https://github.com/aseeber/PyFiji/issues/509)**, and the
            # entry's own last sentence is why: that row runs now, so it has no ruling to owe
            # either. The departure is one of two on that ticket and the pair is worth reading
            # together — `IJ.` + `showMessage` left as well, from
            # `next_image_opener.NOT_TRANSCRIBED_SENTENCE`, which had been *distinguishing*
            # itself from the method rather than waiting on it. So this set shed one name
            # because a row landed and one because a sentence that cited a built method was
            # rewritten not to, which are the two halves of its own rule arriving on one
            # commit. 71 -> 70.
            # **#334's one, and it is the answer to the assertion directly below this
            # literal.** That assertion says `Printer.` + `print` is absent *because
            # `ij1/printer.py` renamed the method around a Python builtin*. `Next` +
            # `ImageOpener.open` is the same collision resolved the other way:
            # `ij1/next_image_opener.py` keeps ij1's name, because `open` is a **method** of
            # a class and shadows nothing, where `printer`'s was a module-level `def`.
            #
            # So the two together are what turn that paragraph from an anecdote into a rule.
            # This set does not care whether a name collides with a Python builtin; it cares
            # whether the port had to spend the name to avoid the collision. A method could
            # keep it and a module function could not, and the residue records exactly that
            # difference — one absent member and one present one, from one language quirk.
            #
            # `Batch` + `Measure.run`'s shape otherwise: the refusing class's own method,
            # named so the sentence can say where the row stops, on a class this port
            # transcribes down to the refusing line.
            #
            # **~~`Next` + `ImageOpener.open`~~ LEAVES AT
            # [#620](https://github.com/aseeber/PyFiji/issues/620)**, by #596's plainest
            # route and for the eighth time: the row runs, `NOT_TRANSCRIBED_SENTENCE` and
            # `_refuse` are deleted, and a name with no sentence behind it is not residue.
            #
            # **The paragraph above loses its live instance and keeps its rule**, which is
            # worth saying because the rule was built out of a *pair*. `Printer.` + `print`
            # is absent because `ij1/printer.py` had to spend the name on a module-level
            # `def` that would have shadowed a builtin; this one was present because a
            # **method** could keep it. The contrast still holds and can no longer be read
            # off this set, because the half that was present left for a reason that has
            # nothing to do with the collision — the row started running. A rule drawn from
            # one present member and one absent one is a rule that stops being observable
            # the moment the present one is paid, and this set has no way to say which of
            # its departures took an argument with them.
            # **#338's one, and it is the first member here named for a method whose ONLY
            # statement in this port is the refusal.** `Command` + `Lister.showList` reaches
            # the sentence because that is where the row stops -- `:83`'s
            # `new TextWindow(...)` -- and `ij1/command_lister.py` has a `show_list` def, so
            # `transcribes` answers yes and the name joins.
            #
            # What it adds is the **inverse** of `Text` + `Writer.saveText`'s entry four above.
            # There, a `def` existed and the port had written something useful in it; here the
            # `def` exists to hold `Arrays.sort` and then raise, and `transcribes` cannot tell
            # the two apart -- a method that is one transcribed statement and a refusal counts
            # the same as one that is forty. Which is this set's subject arrived at from the
            # thinnest possible direction: the predicate is over `def`s, and the smallest
            # honest `def` a refusing row can have still trips it.
            #
            # **Its own class contributes nothing else**, although eight of the module's nine
            # functions are transcription: the sentence names `showList` and no other method,
            # because that is the one statement the row does not get past.
            #
            # **`Command` + `Lister.showList` LEFT this set with
            # [#483](https://github.com/aseeber/PyFiji/issues/483)**, and it is the second
            # departure the set has recorded after `ImageStatistics.getStatistics`' — with the
            # cleanest cause either has had. The entry was here because the method was *one
            # transcribed statement and a refusal*; #483 built `ij.text.TextWindow`, `:83`
            # became a call, the sentence went, and the entry went with it. A member whose
            # whole argument was the thinness of its `def` leaves the moment the `def` stops
            # refusing, which is the departure direction of the reading above.
            #
            # **Four names arrived in the same commit and three of them are one row's.**
            # `Text` + `Panel`, `Text` + `Window` and `ij.text.` + `TextWindow` are the class
            # #483 built, now named by the four sentences that still refuse on it —
            # the paragraph above the `MeasurementsWriter.save` entry predicted the first two
            # would stay out *"because naming it would have put the row in the wrong queue"*,
            # and what changed is not that argument: the four sentences each name the class
            # **and** the declared mechanism phrase, so `mechanism_named` still matches one
            # entry and `transcribes` now answers yes. So this is the sixth shape once more —
            # a name a ruling gives as the thing PyFiji already has — arriving three times
            # over from one landing.
            #
            # `ij.io.` + `OpenDialog` is the fourth and is the **granularity** shape:
            # `ij1/text_file_reader.py`'s sentence now says the fourth `TextWindow`
            # constructor *"opens the file through ij.io.OpenDialog"*, naming a class this
            # port has had since #61 in order to say which of the class's four constructors
            # the row is waiting on. Dropping it would leave the sentence claiming a class is
            # absent that is not.
            #
            # **Two of the four LEFT with
            # [#528](https://github.com/aseeber/PyFiji/issues/528)** — derived against the base
            # tree, which says this commit is `left: [TextFileReader.run, TextPanel,
            # TextWriter.saveText, ij.io.OpenDialog, ij.plugin.frame.Editor]`, `arrived: []`,
            # 67 -> 62. ~~`Text` + `Panel`~~ and ~~`ij.io.` + `OpenDialog`~~ were named by the
            # two sentences that ticket paid, and both are the **cleanest** form of this set's
            # own departure rule: a sentence naming a class PyFiji *has*, in order to say which
            # of its members the row is waiting on, goes the moment the member lands.
            #
            # `Text` + `Window` and `ij.text.` + `TextWindow` **stay**, on `Threads`' and
            # `Show Info...`' sentences — which is the paragraph above being tested from the
            # other side. Four sentences named this class at #483 and two of them named
            # something *past* it; the two that did are the two that left, and the group the
            # class census and the mechanism census agree on is smaller by exactly those two.
            "Text" + "Window", "ij.text." + "TextWindow",
            # **#449's eleven, and it is the largest arrival this set has ever had — more
            # than twice #301's five.** Ten of them are one shape and one method apiece:
            # `File ▸ Save As`' ten remaining `ij.plugin.filter.Writer` rows each name the
            # `FileSaver` arm their click stops in, which is `Batch` + `Measure.run`'s shape
            # at ten times the scale and for the reason #340 gave — ten rows stop at ten
            # different statements of **one** class, so a sentence naming only the mechanism
            # would leave a reader unable to tell which row it was about. `ij1/file_saver.py`
            # transcribes every one of the ten, which is exactly why they land here: the
            # method named is present and what is absent is one statement further down.
            #
            # **The eleventh member is the interesting one and the eleventh row is not a
            # member at all.** `ij.io.ImageWriter` arrives as the tail of two sentences —
            # `LUT...`'s *768-byte write* and `Raw Data...`'s *header-less write* — and it is
            # `Float` + `Processor`'s shape: a class PyFiji has, named to say what the absent
            # thing would be done **through**. `Tiff...` contributes nothing, and that is a
            # decision rather than an omission: its gap is one deep, so its value stayed the
            # bare `ij.io.SaveDialog` and a bare value is not a sentence this set reads.
            # `writer.DIALOG_ARMS` carries the reason, and
            # `test_a_prose_mechanism_puts_no_junk_in_the_exemption_set` above is the other
            # half of it — that row is the last bare value in the table and the control for
            # `live_mechanisms`' last-dot split.
            #
            # So one ticket put ten entries here by writing ten sentences and kept an
            # eleventh out by **not** writing one, which is the sharpest statement this set
            # has of what it is actually measuring: not how many rows refused, but how many
            # rulings had something present to name.
            #
            # **Eleven fell to four with
            # [#494](https://github.com/aseeber/PyFiji/issues/494), and it is this set's
            # largest departure by a factor of three** — every earlier one was a single
            # name. The seven that left are the six built rows' `saveAsX` methods and
            # `ij.io.ImageWriter` itself, and they left the way `Menus.getCommands` did: the
            # sentence that named them is gone, so nothing in the tree owes the name.
            #
            # **`ij.io.ImageWriter`'s departure is the one to read.** The paragraph above
            # calls it `FloatProcessor`'s shape — *a class PyFiji has, named to say what the
            # absent thing would be done through* — and the honest ending is that the class
            # PyFiji had was the **whole** class, transcribed since #89, so the *through*
            # was never a gap at all. That is not a defect in this set: it recorded exactly
            # what it is for, a ruling naming something present, and it recorded it for nine
            # tickets. What no instrument here could add is whether the statement one hop
            # further down was also present — which is `docs/wayfinder/plain-writers-rows.md`
            # §2's whole subject, and the reason that document asks for a check over the
            # mechanism queue rather than over this residue.
            #
            # **Four became three with [#546](https://github.com/aseeber/PyFiji/issues/546)**,
            # and the one that left is the one whose entry above said the least. The other
            # three name an *encoder* PyFiji does not have, which is a ruling this set can
            # only ever judge on the class; the fourth named `saveAs` + `Zip`, a method of a
            # class PyFiji had whole — `ij.io.FileSaver` — whose refusal was about the
            # **stream** one statement further down. It is the same shape as `ImageWriter`'s
            # departure described above, and this time the resolution is a build rather than
            # a correction: `ij1/zip_output_stream.py` is the *through*, the method is
            # transcribed, and the sentence that named it is gone.
            #
            # **Three became two with [#572](https://github.com/aseeber/PyFiji/issues/572)**,
            # and `saveAs` + `Png` leaves by the **same route as `saveAsZip`** — a JDK
            # stand-in landing under a method this port already had whole. So that route has
            # now been taken twice and the pair bounds it: there the *through* was a
            # container around an encoder already present, here it was the encoder itself,
            # and in both cases what the residue had recorded was a ruling naming a class
            # PyFiji has. Two of this family are left and they are the two whose sentences
            # name something the port genuinely lacks — ij1's own LZW and a lossy codec.
            #
            # **Two became one with [#606](https://github.com/aseeber/PyFiji/issues/606)**,
            # and the sentence above is the one this set has been most comprehensively
            # wrong about. *ij1's own LZW* was offered as a thing *the port genuinely
            # lacks*, in a clause whose whole point was to separate it from the two that
            # had left by a build — and it was the easiest of the four, because ij1's own
            # LZW is ij1's own **source**: `GifWriter.java:957-1273`, in `build/ij1src`,
            # needing a reading and no reference at all. `saveAs` + `Gif` therefore leaves
            # by a **third** route: not a stand-in for a JDK class and not a container
            # around one, but a transcription of the thing itself. One of this family is
            # left and it is the only one of the four whose codec was ever the JDK's on
            # the arm its row takes.
            #
            # **And one became none with
            # [#628](https://github.com/aseeber/PyFiji/issues/628)**, by a **fourth** route:
            # a stand-in for a JDK class the port did not have, written from a measurement of
            # that class rather than from a reading of anything. So all four of this family
            # have now gone, and the clause that sorted them — *a thing the port genuinely
            # lacks* — was wrong about both of the last two, in opposite directions. ij1's
            # own LZW turned out to be ij1's own source; a lossy codec turned out to be one
            # `jjs` round and nine hundred lines. The honest summary of this family is that
            # **nothing in a refusal sentence predicts what paying it costs**, and four
            # consecutive specimens said so.
            # **#339's one, and it arrived by a route this set has not had: a sentence that
            # was *deleted* and a `def` that was *added*, on one commit.**
            # `Plugin` + `Installer.install` has been named in a refusal since #43 —
            # `ij1/opener.py`'s `.jar`/`.class` arm read *"a jar or class goes to
            # PluginInstaller.install (Opener.java:93)"* — and it stayed out of this set the
            # whole time, because `transcribes` asks whether the port has a `def` of that
            # name and it did not. #339 removed that sentence entirely (the arm now calls the
            # class ij1 names) and transcribed `install`, so the name joins here on the
            # commit that stopped a *caller* from claiming it and started the class claiming
            # it itself.
            #
            # It is `Batch` + `Measure.run`'s shape otherwise — the refusing class's own
            # method, named so the sentence can say where the row stops — with the difference
            # that this row stops in **three** places and the sentence names the method once
            # for all of them: `PluginInstaller.java:86`, `:64` and `:73` are one `def`, and
            # which of the three a click meets is decided by the file name it was handed. So
            # the residue gains one member for a row with three gaps, which is the inverse of
            # #449's ten members for ten rows with one gap each.
            # ~~`"Plugin" + "Installer.install"`~~ **LEFT with Batch 22 (`B22-1`)**:
            # `PluginInstaller.install` now installs into `~/.pyfiji/plugins/` and leaves
            # `MECHANISM_GAPS`, taking this prose-ruling entry with it.
            # **#354's one, and it is `Profiler.doOptions`' shape with the widget in common
            # as well as the shape**: `Analyze ▸ Tools ▸ Calibration Bar...` stops at
            # **#354's one was `Calibration` + `Bar.showDialog` and
            # [#378](https://github.com/aseeber/PyFiji/issues/378) replaced it with
            # `Calibration` + `Bar.run`, which is the first member of this set to be swapped
            # for another method of its own class.** Every departure above is a sentence
            # deleted or reworded off a name; this one is a sentence that still names a method
            # of the same class, thirty statements further down. `Analyze ▸ Tools ▸ Calibration
            # Bar...` stopped at `addCheckboxGroup`; #378 built that widget for `Scale Bar...`,
            # the dialog was then laid out and **fits**, and the row re-filed at
            # `CalibrationBar.run:132` on `ImagePlus.flatten`. `ij1/calibration_bar.py` has a
            # `def run`, so `transcribes` answers yes on the same commit, exactly as it did for
            # `show_dialog` before it.
            #
            # `Profiler.doOptions`' shape is still what it is, and the pair reads differently
            # now: that entry and this one used to be *one sentence at two widths* on one
            # mechanism, and paying the mechanism separated them. What survives the separation
            # is #340's argument — the method is the only thing in either sentence telling a
            # reader which row it is about — and it survived a change of mechanism, which is a
            # direction it had not been tested from.
            #
            # **~~`Calibration` + `Bar.run`~~ LEAVES with
            # [#636](https://github.com/aseeber/PyFiji/issues/636)**, the row having run,
            # and it is the **fourth shape** departing by the ordinary route after being
            # swapped once. What is worth the line is what the swap predicted and what it
            # did not. #378's entry above says the method is *"the only thing in either
            # sentence telling a reader which row it is about"*, and that held through two
            # further re-filings this entry never recorded (`ImagePlus.flatten` ->
            # `ij.gui.TextRoi.drawText` at #629) -- the member did not move, because all
            # four sentences named `CalibrationBar.run` and the mechanism changed under it.
            # So a residue entry is stable against the thing a mechanism queue measures,
            # which is the sharpest statement yet of what the two instruments are each for.
            # **#378's second, and it is `IJ.` + `getDirectory`'s shape — the class/arm gap
            # #153 ruled on — arriving for the first time since that ruling.** The same
            # sentence ends *"the arm IJ.isMacro() forces at :106-107"*, and `PROSE_IDENT`
            # lifts `IJ.isMacro` out of it because `ij1/ij.py` has a `def is_macro`. The name
            # is not what the row is short of; it is what *chooses* the arm that is. Left in
            # for #153's reason exactly: excluding it needs a rule that reads granularity out
            # of English, and a sentence that says which arm its refusal is on is the kind
            # this repo wants more of.
            #
            # **~~`IJ.` + `isMacro`~~ LEAVES with
            # [#636](https://github.com/aseeber/PyFiji/issues/636)**, with the sentence that
            # carried it, and #153's ruling is vindicated by the departure rather than
            # merely surviving it. The entry above left it in because excluding it needed a
            # rule reading granularity out of English; what the landing found is that the
            # clause was **the most useful sentence in the refusal** -- `IJ.isMacro()` at
            # `:106-107` forces `flatten=true`, so the only cell this row has ever had was
            # measured inside `:127`'s block and a user's default click takes the other arm.
            # Both arms are transcribed and only one is graded, which nothing but that
            # clause would have told the reader. A name owed for saying which arm a refusal
            # is on is a debt worth carrying, and this one was paid by the arm running.
            # **#378's third, and it is the one this function's own docstring predicted**:
            # *"a reader who finds a name here should ask which of the two moved, the sentence
            # or the tree."* Here it is the **tree**, and no sentence moved at all.
            # `Image ▸ Stacks ▸ Label...`'s ruling has named
            # `Image` + `Processor.getStringWidth` since #445 and stayed out of this set the
            # whole time, because `transcribes` asks whether the port has a `def` of that name
            # and it did not. #378 needed that method for `Scale Bar...`'s own arithmetic —
            # `max(advance sum, rasterized ink box)`, and the ink term wins on 71 of 144 — so
            # `ij1/image_processor.py` grew a `get_string_width` and a sentence written for a
            # different row in a different submenu joined here on a commit that did not touch
            # it.
            #
            # That is the inverse of `Plugin` + `Installer.install` above, which joined when a
            # *caller's* sentence was deleted and the class started claiming the name itself.
            # This one joins with its sentence untouched and its row still refusing, which is
            # the cleanest instance this set has of a residue that is a fact about the port
            # rather than about anybody's prose.
            # ~~`Image` + `Processor.getStringWidth`~~ **left with
            # [#571](https://github.com/aseeber/PyFiji/issues/571)**, and it leaves by a
            # route this set has not recorded: **the sentence that carried it was
            # deleted as false.** Every departure above is a sentence rewritten, a
            # sentence retired, or a row running past one. This name arrived because the
            # *tree* grew a `def` the sentence already named -- which the entry above
            # calls *a residue that is a fact about the port rather than about anybody's
            # prose* -- and the same fact, read one step further, is that the sentence
            # was **wrong from the moment the method landed**. #378 was one day after
            # #445. So this residue sat here for a hundred and ninety tickets being, on
            # its own terms, exactly the signal it was built to raise: *which of the two
            # moved, the sentence or the tree?* -- and the answer was *the tree, and the
            # sentence should have moved with it*.
            #
            # What stopped anyone reading it that way is the exemption one function over:
            # `claim_audit` suppresses a claim whose row is in `MECHANISM_GAPS`, so the
            # name could sit in this residue while the ruling it came from went
            # unaudited. A residue entry is a question, and nothing was obliged to
            # answer it.
            # **#410's one, and it is this shape's limit case: the method the sentence names
            # is transcribed and its body is the refusal.**
            # `File ▸ Save As ▸ AVI... ` stops at `ij.io.SaveDialog`, and the ruling says
            # *where* — `AVI_Writer.run:96` — so a reader meeting it learns the chooser is one
            # statement past the compression dialog rather than at the class door.
            # `ij1/avi_writer.py` has a `def run`, so `transcribes` answers yes.
            #
            # Every entry above names a method the port builds and then stops inside:
            # `Profiler.doOptions` lays out sixteen `gd.` calls first, `CalibrationBar
            # .showDialog` eleven. This `run` builds **nothing** — its body is `_refuse()` —
            # and the name is still owed, because what makes the sentence worth reading is
            # the class underneath it: `writeImage` is 300 statements and agrees with ij1 on
            # every byte of eleven files, and the row cannot reach it. So the set gains a name
            # for a method that is a single raise, and #340's argument survives the inversion
            # — the method is what tells a reader which of the **twelve** rows on this
            # mechanism the sentence is about, and here it does that while doing nothing else.
            # **Retired by [#482](https://github.com/aseeber/PyFiji/issues/482)**, which is
            # the first departure this set has recorded for a sentence that was *deleted*
            # rather than reworded. `AVI_` + `Writer.run`, `XY` + `Coordinates.run`,
            # `Coord` + `inates`, `Roi` + `Writer.saveRoi`, `Roi` + `Encoder`,
            # `Measurements` + `Writer.save` and `Results` + `Table.save` all reached this
            # set through one mechanism's sentences, and that mechanism was paid: four of the
            # five rows run, `AVI... ` became `an unbuilt arm`, and each module deleted its
            # `NOT_TRANSCRIBED_SENTENCE` with the `_refuse` under it.
            #
            # Six names out in one commit, which is this set's largest single loss and is
            # worth reading beside its largest single gain: the ten encoder sentences that
            # replaced them keep only their `FileSaver.saveAsX` members, because those
            # sentences name the method and no longer name the class the port has. A residue
            # derived from rulings shrinks when the rulings are discharged, which is what it
            # is for and the first time that has been visible at this size.
            #
            #
            # `XY` + `Coordinates.run` is the one to read twice, and it **stayed**: its row
            # still refuses, and the sentence that replaced its old one still names the
            # method — `XYCoordinates.run reaches at addMessage:59` — because that is still
            # where a reader has to look. Its partner `Coord` + `inates` left with the
            # chooser. One sentence rewritten, one name kept and one lost, which is the
            # finest grain this residue has ever moved at.
            #
            # ~~`"XY" + "Coordinates.run"`~~ **left with
            # [#507](https://github.com/aseeber/PyFiji/issues/507)**, on the third rewrite of
            # the same sentence, and the paragraph above is why it is worth a line: it stayed
            # through the second rewrite because *that is still where a reader has to look*,
            # and the third moved where a reader has to look. The row's dialog door is no
            # longer the one the queue counts — the selection door runs and writes a file that
            # is not Fiji's — so the sentence names `saveSelectionCoordinates:171` and
            # `ResultsTable.saveAs` below instead. A name can survive a rewrite that discharges
            # nothing and still leave on one that discharges nothing, if what changed is which
            # arm the ruling is about.
            # **#408's two, and they are the fourth shape and #410's limit case arriving
            # together — from one sentence, about one row, on the same mechanism.**
            #
            #   * `XY` + `Coordinates.run` is `AVI_` + `Writer.run` exactly, one ticket
            #     later: the sentence says *where* the chooser is — `XYCoordinates.run:86` —
            #     and `ij1/xy_coordinates.py` has a `def run` whose body is a door test and
            #     `_refuse()`. What it adds to #410's entry is that this class opens the
            #     chooser **twice**, so the method name is doing more work than it was
            #     there: `:86` and `:144` are two doors of one row, and a sentence naming
            #     only `ij.io.SaveDialog` would leave a reader unable to tell that the one
            #     they hit depends on whether anything is selected.
            #   * `Coord` + `inates` is the fourth shape — `Chan` + `nels`' and `Comm` +
            #     `ands`' exactly. It reaches the sentence inside
            #     `SaveDialog("Save Coordinates as Text...", …)`, which is `:86` quoted
            #     verbatim, and `ij1/coordinates.py` is `ij.plugin.Coordinates`, a different
            #     class in a different submenu that this dialog title has nothing to do with.
            #     Sharpening means dropping ij1's own statement from a sentence whose content
            #     is where in that file the row stops, which is `Overlay`'s and `Options`'
            #     refusal a sixth time.
            #
            # **A third name was available and was sharpened away**, which is #327's test
            # applied at writing time rather than admitted afterwards: the sentence's second
            # absence first read *"builds an ij.gui.MultiLineLabel for"* and now reads *"builds
            # a multi-line message label for"*, because `ij.gui.MultiLineLabel` is a declared
            # entry of `command_survey.MECHANISM_NAMES` and a sentence matching two entries
            # makes the row's queue position depend on the order of that tuple —
            # `ij1/compiler.py:423-426`'s rule. So the drop was forced by the *disjointness*
            # assertion rather than chosen for this set, and it happens to keep a name out of
            # it. Worth recording because the two pressures point the same way here and will
            # not always.

            # **#430's two, and the docstring's paragraph on them is mostly about the third
            # that is absent.** `Roi` + `Writer.saveRoi` is `AVI_` + `Writer.run`'s entry a
            # third time, on the same mechanism and doing the same work; `Roi` + `Encoder` is
            # #392's sixth shape reached from the other side — a name given as the thing
            # PyFiji *has*, so a reader can tell a row one statement from working from a row
            # short of a file format.

            # **#373's two, one props line on, and the second is a name PyFiji has because
            # of this very landing.** `Measurements` + `Writer.save` is `Roi` +
            # `Writer.saveRoi`'s entry a fourth time: the refusing class's own method, cited
            # at the statement the row stops at.
            #
            # `Results` + `Table.save` is #392's sixth shape again — the thing PyFiji *has*,
            # named so a reader can tell a row one statement from working from a row short of
            # a writer — and it is the sharpest instance of that shape so far, because the
            # method **did not exist when the sentence was drafted**. `ResultsTable.saveAs`
            # has been here since #327; `save` and `saveAndRename` sat in that module's
            # *no caller here* list until this row became their caller. So the residue names
            # something the ticket built, and the row still refuses — which is exactly the
            # distinction this set exists to keep visible, and one a sentence naming only the
            # chooser would have flattened.
            #
            # `Text` + `Panel` and `Text` + `Window` are named at length in the module's
            # docstring and are **not** here, because the audit reads the refusal sentence
            # and the sentence does not name them. That is forced rather than chosen:
            # *non-image top-level window* is a declared `command_survey.MECHANISM_NAMES`
            # entry, and a sentence matching two entries makes the row's queue position
            # depend on the order of that tuple — `ij1/compiler.py:423-426`'s rule, and the
            # same pressure the `MultiLineLabel` paragraph above records.

            # **#367's one, and it is `AVI_` + `Writer.run`'s entry a fifth time with the
            # citation doing a different job.** `Grid.` + `drawGrid` is the refusing class's
            # own method, named because this row's gap is not at its door: the cited
            # statement is the *shape* arm of a method whose other arm runs end to end, and
            # it is reached from `showDialog:182`, one statement above the dialog. A sentence
            # naming only `ij.gui.ShapeRoi` would leave a reader unable to tell that ij1 has
            # already replaced the overlay by then, or that `Grid type: None` never reaches
            # the refusal at all.
            #
            # **The `def` `transcribes` answers on is not the overload the sentence cites.**
            # ij1 has two `drawGrid` methods and Python can have one name; `ij1/grid.py`'s
            # `draw_grid` is the no-argument dispatch and `draw_grid_shape` is the one that
            # raises. So the name joins on a method the sentence is not about, which is
            # `Text` + `Writer.saveText`'s blindness arriving from a third direction: a
            # predicate over `def`s cannot see which of two Java overloads a name means.
            #
            # `Generic` + `Dialog` and `Over` + `lay` are named at length in that module's
            # docstring and neither joins on its account — both have been members from
            # elsewhere for many tickets, which is why an arrival here is a statement about
            # one sentence and never about one module.
            # **~~`Grid.` + `drawGrid`~~ LEFT with
            # [#548](https://github.com/aseeber/PyFiji/issues/548)**, which built
            # `ij.gui.ShapeRoi` and deleted the `MENU_GAPS` sentence that named it — the
            # departure this set's docstring calls the ordinary one, *a residue entry is a
            # debt a row carries, and a row that runs carries none*, a third time after
            # `GenericDialog.show_dialog` and `ResultsTable`.
            #
            # **What it takes with it is the overload blindness recorded above.** The entry's
            # own note says `transcribes` answered on `draw_grid`, the no-argument dispatch,
            # while the sentence cited the `Shape` overload that raises — so the name joined
            # on a method the sentence was not about. The landing removes that entry without
            # removing the blindness: `ij1/shape_roi.py` builds `ShapeRoi(Shape)` and not
            # `ShapeRoi(Roi)`, and `mechanism_reach.SITES`' `("ij.gui.ShapeRoi", "<init>")`
            # key could not tell those two apart either. Two instruments, two tables, one
            # coarseness — **a predicate over names cannot see a Java overload** — and this
            # ticket met it in both on the same commit.
            # **#389's one, and it is the first entry here whose cited method is the class's
            # *whole* row rather than one arm of it.** `Stack` + `Plotter.run` is named
            # because the sentence's second clause is about *where in `run` the refusal
            # sits* — `:65` is the second statement of the loop and `:58-63` is the first —
            # and neither half means anything without the method. `Grid.` + `drawGrid` above
            # is the near shape and the difference is instructive: that citation narrows a
            # method that also runs, and this one locates a statement inside a method that
            # never completes at all.
            #
            # **And unlike `Grid.` + `drawGrid`, the `def` `transcribes` joins on is the one
            # the sentence is about.** ij1 has a single `run` here, so the overload blindness
            # that entry records has nothing to hide behind. Worth saying because it is the
            # *absence* of a known defect rather than a new property: one Java method, one
            # Python `def`, and the join is exact for once.
            #
            # **~~`Stack` + `Plotter.run`~~ LEFT with
            # [#579](https://github.com/aseeber/PyFiji/issues/579)**, which built
            # `Plot.getSize` and deleted the sentence — the ordinary departure, *a residue
            # entry is a debt a row carries, and a row that runs carries none*, a fourth
            # time after `GenericDialog.show_dialog`, `ResultsTable` and `Grid.drawGrid`.
            #
            # **What it takes with it is the entry above's one piece of good news.** That
            # note was written to record a join that was *exact for once* — one Java
            # method, one Python `def`, no overload to hide behind — and the exactness
            # outlived nothing, because the sentence it was exact about is gone. A residue
            # entry cannot record a property of the join independently of the ruling that
            # produced it, which is the same lesson this set's docstring draws from the
            # other direction: the set measures how the port's rulings are **phrased**.
            #
            # The landing nearly replaced it with `Z` + `AxisProfiler`, from a corrected
            # sentence in `ij1/z_axis_profiler.py` that said *"the DOTTED_LINE door, which
            # nothing in ZAxisProfiler calls"*. That bare class name was incidental prose
            # inside a clause about a method ij1 never reaches, not a claim about a missing
            # class, and it was reworded to *"which this row never calls"* rather than
            # admitted. Worth recording because it is the cheapest way into this set there
            # is: a refusal sentence that **denies** something about a class it names joins
            # exactly as readily as one that owes it.
            # **#445's two, and they are both from one sentence — the first time a single
            # refusal has put two names in here.** `Stack` + `Labeler.dialogItemChanged` is
            # the ordinary half: the sentence's whole argument is about *which statement* of
            # that method stops, `:158`'s `getStringWidth`, ninety-one lines above the
            # `drawString` at `drawLabel:249` a reader would expect — so the method is
            # load-bearing exactly as `Stack` + `Plotter.run` above is, and again ij1 has one
            # `dialogItemChanged`, so the overload blindness two entries up has nothing to
            # hide behind.
            #
            # **`LUT` is the other half and it is not a class at all.** The sentence ends by
            # attributing the mechanism — *"which is java.awt.Graphics2D's own rasterisation
            # -- the mechanism #335 named for Image > Color > Show LUT"* — and the last-dot
            # split reads the final token of that **menu path** as a type. That is a defect
            # in the predicate and not in the sentence, and it is pinned here rather than
            # worked around: a clause that says where a mechanism came from is the kind this
            # repo wants more of, and the tool should not tax it. The third blindness this
            # set has found in its own predicate — after `Text` + `Writer.saveText`'s
            # overload split and `Grid.` + `drawGrid`'s two-methods-one-name — and the first
            # that mistakes a *menu label* for a class.
            # ~~`Stack` + `Labeler.dialogItemChanged`~~ and ~~`LUT`~~ **both left with
            # [#571](https://github.com/aseeber/PyFiji/issues/571)**, because the one
            # sentence that put both here is deleted: `Label...` runs, and the ruling it
            # raised named a method built at #378 and a `drawString` built at #563.
            # *The first time a single refusal put two names in here* is therefore also
            # the first time a single deletion took two out, which is the property that
            # paragraph was describing read backwards.
            #
            # **The `LUT` half is the one worth keeping in view.** It was pinned as a
            # defect in the predicate -- a last-dot split reading the final token of the
            # menu path *Image > Color > Show LUT* as a type -- and the defect has **not**
            # been fixed; it has merely lost its only live instance. `Show LUT` is still
            # a refusing row on `java.awt.Graphics2D's own rasterisation`, and the next
            # ruling that explains where a mechanism name came from by quoting a menu
            # path will put a menu label back in this set. Recorded rather than cleaned
            # up, because a blindness that leaves with its instance is a blindness nobody
            # will remember when it returns.
            # **#407's one, and it is `Stack` + `Plotter.run`'s shape on a refusal whose
            # method is *not* the one a reader would go to.** `Surface` +
            # `Plotter.drawAndLabelAxis` is in `surface_plotter.NOT_TRANSCRIBED["label"]`
            # because the sentence has to say which of the class's eight methods stops,
            # and `:303` is in the one that labels the axis rather than in the one that
            # draws the plot. ij1 has a single `drawAndLabelAxis`, so the overload
            # blindness the entries above record has nothing to hide behind here either.
            #
            # **`LUT` does not arrive twice.** This sentence attributes the same mechanism
            # as #445's — *"the mechanism #335 named for Image > Color > Show LUT"* — and
            # the set is a set, so a second sentence with the same last-dot token adds
            # nothing. That is worth one line because it is the first time this set has
            # been asked to hold a *second* instance of a known blindness and has answered
            # by staying the same size: the predicate is still wrong and the residue is
            # still one entry, so a count of entries is not a count of sentences.
            "Surface" + "Plotter.drawAndLabelAxis"} - {
                # **`ij.plugin.frame.PlugInDialog` leaves and `IJ.setAutoThreshold`
                # arrives at [#555](https://github.com/aseeber/PyFiji/issues/555)**,
                # and the two motions are unrelated. The first goes because
                # `Threshold...` was the last sentence naming the class and a residue
                # member is held alive by *any* live sentence -- so this is the first
                # time this set has lost a member to a landing rather than kept one
                # through three, which #547's entry recorded it had not yet done.
                "ij.plugin.frame." + "PlugInDialog"} | {
                # ~~The second arrives because `ij1/benchmark.py`'s sentence was
                # rewritten: the static is **built** now and the row is two statements
                # past it, so the sentence names the two arms that are still absent
                # (`setStackThreshold` and the ISODATA2 fallback) and this tool reads
                # the class off a name it cannot resolve to a row.~~
                #
                # **`IJ.` + `setAutoThreshold` ARRIVED HERE AT #555 AND LEFT AT
                # [#638](https://github.com/aseeber/PyFiji/issues/638)**, which rewrote
                # that same sentence a second time and took the name out of it
                # altogether: the row was never stopping there, and the two arms the
                # sentence had been naming are refused in `ij1/threshold_adjuster.py`
                # where no label waits on them. So one name arrived and departed on two
                # successive rewrites of **one** refusal sentence, which is as sharp a
                # demonstration as this set has that it measures *sentences* rather than
                # *tree state* -- nothing about those two unbuilt arms changed between
                # #555 and #638.
                # **`ij.` + `Macro` ARRIVES at
                # [#562](https://github.com/aseeber/PyFiji/issues/562) WITH NO SENTENCE
                # WRITTEN**, and it is a **third** route for the docstring's own warning
                # that this set *"can move with no sentence being written"*. The first two
                # were a module transcribing part of a class (#325) and a sentence being
                # rewritten for another reason (#555, directly above). This is neither: the
                # sentence is `batch_processor.PROCESSING_ABSENT`, it has been in the tree
                # since #340 word for word, and what changed is that **a live table adopted
                # it** — `MENU_GAPS`' two values moved off `GenericDialog.TEXT_AREAS_ABSENT`
                # when that widget was built, and `owed_by_a_prose_ruling` reads
                # `MECHANISM_GAPS.values()`.
                #
                # So a name can join this residue because a *row* changed what it points at,
                # with neither the sentence nor the tree moving. That is the sharpest form
                # of the warning available: the two things a reader is told to check — *did
                # the sentence move, or did the tree* — are both **no**.
                "ij." + "Macro"} | {
                # **FOUR ARRIVE AT [#586](https://github.com/aseeber/PyFiji/issues/586)**,
                # the set's largest single-commit motion, and all four for one reason: a
                # refusal that has to say *which half is already paid* must name the paid
                # half. `IJ.runMacroFile` is in all three remaining `ij.jar:` sentences,
                # each of which now says the transport *"is built"*; `Macro_Runner.runMacro`
                # is in `batch_processor`'s, which says the same of the macro door;
                # `Functions` is in `Measure Stack...`', which names
                # `Functions.STACK_MEMBERS` to say seven of its macro's members are among
                # the nine built; and `ij.plugin.frame.Editor` is in `Interactive
                # Interpreter...`', which stopped naming the language at all.
                #
                # So this set grows when refusals get **more precise**, which is the
                # opposite of what a reader would guess from its name, and it is the
                # strongest form of the docstring's rule yet: the residue measures how the
                # port's rulings are *phrased* and not what it is missing. A ticket that
                # re-reads four sentences honestly adds four names here and pays four
                # debts elsewhere.
                "IJ." + "runMacroFile", "Macro_" + "Runner.runMacro",
                "ij.plugin.frame." + "Editor",
                # **`R` + `oi` ARRIVES WITH
                # [#629](https://github.com/aseeber/PyFiji/issues/629)**, a **sixth-shape**
                # entry — a name a ruling gives as the thing PyFiji already has — with a
                # twist the instances before it did not have.
                # `calibration_bar.NOT_TRANSCRIBED` names it not to say which half is paid
                # but to say **why there is nowhere to put the half that is not**: ADR 0007
                # section 6 makes a Roi one class carrying a subtype where ij1 has a
                # hierarchy, so `ImageCanvas.java:418-419`'s fork into `TextRoi.drawText`
                # has no override to land in, and the refusal has to be a subtype test
                # inside the one class.
                #
                # So the name is owed by the sentence, the class is built, and the debt is
                # **an ADR's** rather than a method's. `Text` + `Roi` above is the ordinary
                # half of the same ruling — the class the fork goes to, which this port does
                # not have — and the two arriving by different routes is what this set
                # measures: one is named because it is missing, the other because the
                # decision that it should not exist separately is what makes the first
                # unreachable.
                #
                # **~~`R` + `oi`~~ LEAVES with
                # [#636](https://github.com/aseeber/PyFiji/issues/636)**, seven issue
                # numbers after it arrived and by the ordinary route — the sentence that
                # named it was deleted, because `Calibration Bar...` runs. It is one of
                # **four** this landing takes off that one sentence (`Text` + `Roi`,
                # `Calibration` + `Bar.run`, `IJ.` + `isMacro` and this), which is the
                # largest single-sentence departure this set has recorded against #586's
                # largest single-commit arrival, and the two figures are the same fact seen
                # twice: a refusal that says which half is paid, which arm it is on and why
                # there is nowhere to put the rest names four built things, and every one of
                # them is a debt only while the row refuses.
                #
                # **And the ADR debt the paragraph above calls *an ADR's rather than a
                # method's* was paid without the ADR moving.** ADR 0007 section 6 still says
                # a Roi is one class carrying a subtype; `roi.draw_roi` now forks on that
                # subtype into `text_roi.draw_text`, which is where `ImageCanvas.java:418`'s
                # `instanceof` lands when there is no hierarchy. So a residue entry whose
                # debt was a *decision* was discharged by building inside the decision, and
                # this set cannot tell that from a sentence being reworded off a name — both
                # read as one line gone.
                }) - frozenset({
                # Subtracted from the WHOLE union rather than from the group above it,
                # because `|` binds looser than `-` in Python and a `- {...}` written
                # inline would have applied to `{"ij." + "Macro"}` alone. The first draft
                # did exactly that and the assertion caught it.
                #
                # **`Surface` + `Plotter.drawAndLabelAxis` LEAVES at
                # [#563](https://github.com/aseeber/PyFiji/issues/563)**, and it is the
                # second departure this set has ever had -- after
                # `ij.plugin.frame.PlugInDialog` at #555 -- but by the **opposite** route.
                # That one went because the last sentence naming the class was rewritten
                # for a reason of its own. This one goes because the sentence was
                # **retired**: `surface_plotter.NOT_TRANSCRIBED["label"]` named
                # `ImageProcessor.drawString`, #563 built it, and the key is gone rather
                # than re-pointed.
                #
                # **`LUT` does not leave with it**, which is the entry above's own
                # observation read in reverse and the reason that entry is worth its
                # paragraph. `drawAndLabelAxis` arrived with a sentence that *also*
                # attributed the mechanism to `Image > Color > Show LUT`, and the set
                # stayed the same size because another sentence already contributed `LUT`.
                # Now the sentence is gone and `LUT` is still here, held by #445's. So a
                # residue member is held alive by **any** live sentence, in both
                # directions, and this is the first commit to show the second one.
                "Surface" + "Plotter.drawAndLabelAxis",
                # **~~`ij.` + `Macro`~~ LEAVES at
                # [#586](https://github.com/aseeber/PyFiji/issues/586)**, the set's third
                # departure and by a **fourth** route — and it is the entry twenty lines
                # above answered in its own terms. That one arrived *with no sentence
                # written*, because a live table adopted a sentence that had not moved; this
                # one goes because that same sentence was **rewritten for accuracy**. Its
                # clause *"ij1/macro.py is ij.Macro and carries … none of the interpreter
                # itself"* was true of `ij1/macro.py` and had stopped being true of the
                # tree, so the re-read names `Interpreter.runBatchMacro` instead and the
                # comparison that needed `ij.Macro` is gone.
                #
                # Arrival and departure of one name, four tickets apart, with the sentence
                # standing still for the first and the tree standing still for the second.
                "ij." + "Macro",
                # **~~`Functions`~~ LEAVES at
                # [#596](https://github.com/aseeber/PyFiji/issues/596)**, the set's fourth
                # departure and the **first by the plainest route there is**: the sentence
                # that named it is paid and deleted. `Measure Stack...`' ruling was the
                # only live sentence carrying the bare name — it said seven of its macro's
                # `Stack` members were among the nine `Functions.STACK_MEMBERS` has — and
                # that row now runs, so the ruling is gone and the name with it.
                #
                # **Ten tickets of this set's history and every departure so far had a
                # twist**: a sentence rewritten for its own reasons (#555), a key retired
                # (#563), a sentence corrected for accuracy (#586). This is the first one
                # where the thing the refusal was waiting for simply arrived. The entry
                # four groups above predicted the shape without naming the occasion —
                # *"this set grows when refusals get more precise"* — and the symmetric
                # half is here: it shrinks when they stop being needed.
                #
                # `ij.macro.Functions` stays, held by the three sentences that spell the
                # package-qualified name; so the departure is of a **spelling** and not of
                # a subject, which is `LUT`'s lesson at #563 read from the other end.
                "Functions",
                # **~~`Macro_Runner.runMacro`~~ LEAVES at
                # [#605](https://github.com/aseeber/PyFiji/issues/605)**, the set's fifth
                # departure, by the route #596 opened — the sentence carrying it left the
                # live table — and with the **twist back**, because this one did not get
                # paid. `batch_processor.PROCESSING_ABSENT` is the sentence; it is
                # unchanged, still declared, still raised, and still says
                # *"Macro_Runner.runMacro and the built-ins under it are built"*. What
                # left is `MECHANISM_GAPS`' two keys, because both rows now run, and
                # `owed_by_a_prose_ruling` reads that table.
                #
                # So this is the exact inverse of `ij.Macro`'s **arrival** at the entry
                # sixty lines up, which joined because a live table adopted a sentence
                # that had not moved. Here a live table **released** one. Both halves of
                # that pair are now on the record, three tickets of this file apart, and
                # together they are the strongest statement this set can make about what
                # it measures: a name is in the residue because of where its sentence is
                # *filed*, not because of what the sentence says or what the tree holds.
                # Neither the sentence nor the tree moved on either occasion.
                "Macro_" + "Runner.runMacro",
                # **~~`Inter` + `preter`~~ AND ~~`ij.plugin.frame.Editor`~~ BOTH LEAVE at
                # [#607](https://github.com/aseeber/PyFiji/issues/607)**, the set's sixth
                # and seventh departures and the **first pair to go on one commit**. Both
                # were held by `simple_commands.NOT_TRANSCRIBED["interactive"]` and nothing
                # else: the bare `Interpreter` by its clause *"builds an interpreter this
                # port now has"* and the qualified class by *"ij.plugin.frame.Editor, which
                # SimpleCommands.java:214-218 opens"*. The row runs, the key is deleted, and
                # the two names go together by #596's plainest route.
                #
                # The pair is worth the paragraph for what it says about the **arrival**
                # thirty lines up. `ij.plugin.frame.Editor` was one of #586's four, which
                # arrived because *"a refusal that has to say which half is already paid
                # must name the paid half"* — and the half it named was `Editor`, built at
                # #495. So this name sat in the residue for 21 tickets advertising that the
                # window was done, while the label it belonged to waited on **one statement
                # of that same window** (`Editor.java:163`, `ta.addKeyListener(this)`). The
                # residue was telling the truth about the class and the sentence was wrong
                # about the method, and nothing that reads either can see the difference —
                # which is this set's own rule (*it measures how rulings are phrased, not
                # what the port is missing*) taken to the case where the phrasing is
                # precise, honest and still points a reader at the wrong line.
                "Inter" + "preter", "ij.plugin.frame." + "Editor",
                # **~~`IJ.runMacroFile`~~, ~~`ij.macro.Functions`~~ and
                # ~~`ij.macro.Interpreter`~~ ALL LEAVE at
                # [#612](https://github.com/aseeber/PyFiji/issues/612)**, the set's
                # eighth, ninth and tenth departures and the **first trio on one commit**.
                # All three were held by `simple_commands.NOT_TRANSCRIBED["display"]` and
                # nothing else — the last of the three `ij.jar:` sentences #586's arrival
                # paragraph names — and the key is deleted because the row runs.
                #
                # So #586's four arrived together and have now left in a pair and a trio,
                # three tickets apart and by the same route: the sentence that had to say
                # *which half is already paid* stopped existing. What the trio adds to the
                # pair is a measurement of the arrival paragraph's own claim. It said the
                # set *"grows when refusals get more precise"* and that a ticket which
                # re-reads four sentences *"adds four names here and pays four debts
                # elsewhere"*. Four names arrived; **six** left, over two commits, and the
                # debts they stood for were not what the sentences said. `display`'s
                # sentence was precise about all three names and the row was waiting on
                # none of them — it stopped on `ij.plugin.Selection`, in another submenu,
                # which no clause of it mentions.
                "IJ." + "runMacroFile", "ij.macro." + "Functions",
                "ij.macro." + "Interpreter"}) - frozenset({
                # Batch 6 (`B6-7`, `B6-8`) built `OverlayOptions`, `Colors`, and the remaining
                # `Options` dialogs, retiring their `MECHANISM_GAPS` sentences.
                "Over" + "lay",
                "Opt" + "ions",
                "Analyzer." + "drawLabels",
                # PR #660 (#652) ran `Threads` (`ThreadLister`), retiring its `MECHANISM_GAPS` sentence.
                "Text" + "Window",
                "ij.text." + "TextWindow",
                "Thread" + "Lister.run"})
    assert "FileSaver." + "saveAsTiff" not in ca.owed_by_a_prose_ruling(), (
        "the paragraph above says `Tiff...` is out because its value is a bare class name "
        "rather than a sentence; if the name has arrived, that value has grown a tail and "
        "claim_audit's last-dot split has lost its only live case")
    assert "Printer." + "print" not in ca.owed_by_a_prose_ruling(), (
        "the census paragraph above says this name is absent because ij1/printer.py renamed "
        "the method around a Python builtin; if it has arrived, either the module gained a "
        "`print` or `transcribes` learned to follow a rename, and the paragraph is stale")

    ex = ca._executer()
    monkeypatch.setitem(ex.MECHANISM_GAPS, "Fonts...",
                        f"a top-level window for {_GD}, on its own thread (X.java:1)")
    ca.owed_by_a_prose_ruling.cache_clear()
    try:
        assert _GD in ca.owed_by_a_prose_ruling(), (
            "a ruling that starts naming a transcribed class must join the residue, or this "
            "figure is a transcription of the day it was measured")
    finally:
        ca.owed_by_a_prose_ruling.cache_clear()


# ---------------------------------------------------------------------------
# #214: the `--check` seam, one planted fault per tag
#
# `findings()` is deliberately NOT `audit()` or `report()` renamed. `audit()` appends
# `Finding` objects rather than strings and `report()` appends twenty lines of prose that
# say nothing about whether the tree is red, so either under this name would mint dozens
# of clauses nothing could plant — `settle_and_sweep.sections()`'s precedent.
# ---------------------------------------------------------------------------

def _audit(findings=(), triage=()):
    return ca.Audit(findings=list(findings), triage=list(triage), unread=[], checked=0)


def test_findings_is_silent_on_an_audit_with_nothing_to_say():
    assert ca.findings(_audit()) == []


def test_findings_names_each_sentence_the_tree_contradicts():
    finding = ca.Finding(path=pathlib.Path("docs/example.md"), lineno=7,
                         line="PyFiji does not transcribe ij.gui.Roi",
                         target="ij.gui.Roi", module="src/pyfiji/ij1/roi.py")
    bad = ca.findings(_audit(findings=[finding]))
    assert [b.split(":")[0] for b in bad] == ["contradicted"]
    assert "docs/example.md:7" in bad[0] and "ij.gui.Roi" in bad[0]


def test_findings_names_a_triage_list_that_widened_past_its_ceiling():
    candidate = ca.Candidate(path=pathlib.Path("docs/example.md"), lineno=3,
                             line="one day PyFiji may do this", idiom="may")
    bad = ca.findings(_audit(triage=[candidate, candidate]), ceiling=1)
    assert [b.split(":")[0] for b in bad] == ["widened"]
    assert "2 triage candidates" in bad[0] and "TRIAGE_ADMITS" in bad[0]


def test_the_ceiling_is_an_argument_so_a_widening_needs_no_edit_to_the_pin():
    """`silent_arms`' rule: a figure taken over the real tree trips any synthetic fixture."""
    candidate = ca.Candidate(path=pathlib.Path("x.md"), lineno=1, line="", idiom="may")
    assert ca.findings(_audit(triage=[candidate]), ceiling=1) == []


def test_joined_spans_and_whole_file_triage_match_line_scan(tmp_path):
    """`_joined_spans` line mapping and whole-file triage match per-line scans (no newline bleed)."""
    import bisect

    sample = (
        "plain text line\n"
        f"# note about {ca._DEFER} and {ca._OPEN_ON} the same line\n"
        "see #42\n"
        "will not match across a newline\n"
        "but #42  " + "will match on one line\n"
        f"#: wrapped refuses at\n#: `{_GD}`.\n"
    )
    lines = sample.split("\n")
    flat_old, owner = ca._joined(lines)
    flat_new, ends = ca._joined_spans(lines)
    assert flat_new == flat_old
    for i in range(len(flat_old)):
        assert bisect.bisect_right(ends, i) + 1 == owner[i]

    planted = _plant(tmp_path, "sample.md", sample)
    res = ca.audit([planted])
    assert [(c.lineno, c.idiom) for c in res.triage] == [
        (2, ca._DEFER),
        (2, ca._OPEN_ON),
        (5, "#N will"),
    ]
    assert [(f.lineno, f.target) for f in res.findings] == [(6, _GD)]
