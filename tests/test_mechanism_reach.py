"""The reach reading, held to the two things it claims: the citation derives, the verdict cannot.

[#166](https://github.com/aseeber/PyFiji/issues/166) asked for the derived table that would turn
map [#140](https://github.com/aseeber/PyFiji/issues/140)'s 38-mechanism ranking into a query.
`tools/mechanism_reach.py` is the measurement that says there is no such table, plus the one
derived thing that survives — the shortest call path from a row's own arm to the mechanism's
site, which is a *candidate citation* and not a verdict.

THREE TIERS, AND THE THIRD IS THE POINT
=======================================
1. **The asset agrees with itself** — the site vocabulary against `MECHANISM_NAMES`, the
   calibration's digest, and the constant: `class` rules out **nothing** for every mechanism.
   Offline, so it runs anywhere.
2. **The instrument discriminates** — the guard, the brace-scoped guard, the cross-class hop and
   the signature line are each fired at a planted case, in both directions. A walk whose guard
   never fires would pass tier 1 for the wrong reason, and both of `arg_reach`'s open findings
   are exactly that shape.
3. **The two ground truths, and the second is the ruling.** Four of #150's five hand-written
   citations must keep deriving; `ContrastAdjuster`'s authored *zero* must keep failing to
   derive. A tool whose refusal to answer is only in prose has not refused.
"""
from __future__ import annotations

import contextlib
import io
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import mechanism_reach as mr                                         # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent

#: `name` and `guarded` on `ij.io.SaveDialog` are the pair that reproduces #150's *"84 and 242
#: are the same method with two regexes"* with better instruments. Asserted as an inequality
#: rather than as the measured 18-against-357, so a tree bump moves it without a re-pin — the
#: claim is that the two instruments disagree by an order of magnitude, not that they disagree
#: by 339 rows.
SKETCH_GAP = 10


@pytest.fixture(scope="module")
def tree():
    if not mr.TREE.exists():
        pytest.skip(f"no ij1 source tree at {mr.TREE}")
    return mr.Tree()


def _plant(root: pathlib.Path, klass: str, body: str) -> None:
    path = root / (klass.replace(".", "/") + ".java")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def _planted(tmp_path: pathlib.Path, body: str) -> mr.Tree:
    """A two-class tree: the subject, and a `SaveDialog` for it to reach."""
    root = tmp_path / "ij"
    _plant(root, "io.SaveDialog", "package ij.io;\npublic class SaveDialog {\n"
                                  "\tpublic SaveDialog(String t) { }\n}\n")
    _plant(root, "plugin.Subject", body)
    return mr.Tree(root)


# ---------------------------------------------------------------- 1. the asset agrees with itself

def test_every_mechanism_in_the_queue_has_a_site_here_and_no_site_is_orphaned():
    """The vocabulary is closed in both directions, which is `MECHANISM_NAMES`' own rule.

    A mechanism the queue declares and this reading has no site for would be *silently* absent
    from every column — the same failure `MECHANISM_NAMES` exists to stop one tool over, where a
    refusal naming an undeclared mechanism drops out of the ranking rather than erroring.
    """
    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert set(mr.SITES) == declared


def test_the_class_level_reading_rules_out_nothing_at_all():
    """The finding, asserted: a transitive class-level answer is a **constant function**.

    Not a footnote. This is why #166 has no transitive half, and it is the one number in the
    calibration that a reader should meet as an assertion rather than as a row in a table: if it
    ever stops being zero, the ruling is worth re-reading and this test is where that shows.
    """
    calibration = mr.load()
    classwise = [row for row in calibration if row["reading"] == "class"]
    assert len(classwise) == len(mr.SITES)
    assert {row["ruled_out"] for row in classwise} == {"0"}
    assert {row["reaches"] for row in classwise} == {row["of_rows"] for row in classwise}


def test_an_incomplete_walk_looks_more_discriminating_than_a_complete_one():
    """The finding worth taking away, and it is a comparison rather than a count.

    `partial` is this walk with its own three completions removed — no constructor spans, no
    one-line method bodies, no inherited entry methods. It rules out **more** than `guarded`
    does on every mechanism, which is the whole point: the apparent discrimination of a static
    reachability reading is a measure of the walk's blindness, not of ij1's structure. So a
    future reach table that *does* separate the mechanisms is evidence about the tool, and this
    is the assertion that says so.
    """
    per = {(row["reading"], row["mechanism"]): int(row["ruled_out"]) for row in mr.load()}
    for mechanism in sorted(mr.SITES):
        assert per[("partial", mechanism)] > per[("guarded", mechanism)], mechanism


def test_no_row_backing_class_is_left_without_an_arm(tree):
    """A filter in the walk must not become a silence in the output.

    Eight `ij.plugin.frame.*` classes declare no `run` of their own — they inherit
    `PlugInFrame.run` and do their work in a constructor. Seeding nothing for them would have
    made every mechanism read as unreachable *for the wrong reason*, which is the one failure
    `docs/agents/measuring.md` forbids by name and the one this reading would have been least
    likely to notice, because it looks like an answer.
    """
    population = [row for row in mr.rows() if row["klass"] in tree.lines]
    unseeded = sorted({row["klass"] for row in population if not tree.entries(row["klass"])})
    assert unseeded == []
    inherited = sorted({row["klass"] for row in population
                        if not tree.entries(row["klass"])[0][0] == row["klass"]})
    assert all(k.startswith("ij.plugin.frame.") for k in inherited), inherited


def test_the_sketch_and_the_walk_disagree_by_an_order_of_magnitude_on_savedialog():
    """#150's *"84 and 242 are the same method with two regexes"*, with better regexes.

    The mechanism map #140 leads with — *"no image can be saved"* — is the one where a name scan
    and an arm-aware walk disagree most, and in the direction the scan cannot see: `Writer.java`
    names `SaveDialog` nowhere.
    """
    reaches = {(row["mechanism"], row["reading"]): int(row["reaches"]) for row in mr.load()}
    named = reaches[("ij.io.SaveDialog", "name")]
    walked = reaches[("ij.io.SaveDialog", "guarded")]
    assert walked > named * SKETCH_GAP, (named, walked)


def test_check_is_green_and_says_what_it_will_not_assert():
    """A refusal that is only in a docstring is not a refusal; it has to be on every run."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = mr.check()
    text = out.getvalue()
    assert code == 0, text
    assert "NOT checked, and not checkable by any query: whether a row is *gated*" in text
    assert "ContrastAdjuster" in text


def test_the_calibration_reproduces_and_is_the_shape_it_claims(tree):
    fresh = mr.render(mr.calibrate(tree))
    assert mr.digest(fresh) == mr.DIGEST
    assert fresh == mr.ASSET.read_text(encoding="utf-8")
    assert len(mr.load()) == len(mr.SITES) * len(mr.READINGS)


# ------------------------------------------------------------- 2. the instrument discriminates

def test_a_guarded_branch_is_reached_by_its_own_arm_and_not_by_another(tmp_path):
    """The gate fires, both ways. Without this the whole `guarded` column is decoration."""
    planted = _planted(tmp_path, """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) {
\t\tif (arg.equals("save"))
\t\t\tsaveIt();
\t\telse if (arg.equals("other"))
\t\t\tsomethingElse();
\t}
\tvoid saveIt() {
\t\tSaveDialog sd = new SaveDialog("Save as");
\t}
\tvoid somethingElse() { }
}
""")
    with_arm = planted.witness("ij.plugin.Subject", "save", "ij.io.SaveDialog")
    without = planted.witness("ij.plugin.Subject", "other", "ij.io.SaveDialog")
    assert with_arm is not None and ("ij.plugin.Subject", "saveIt") in [n for n, _ in with_arm]
    assert without is None


def test_a_guard_survives_a_braced_branch(tmp_path):
    """`} else if (...) {` nets zero braces and still opens a block.

    The first draft expired the guard on the line after the test, so `Options ▸ Conversions...`
    read as reaching `Options.reset` — a branch it cannot enter. The planted shape is that one:
    the guard must still be active inside the block it opened, and dead after it closes.
    """
    planted = _planted(tmp_path, """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) {
\t\tif (arg.equals("first")) {
\t\t\tfirstThing();
\t\t} else if (arg.equals("second")) {
\t\t\tsaveIt();
\t\t}
\t\tafterwards();
\t}
\tvoid firstThing() { }
\tvoid saveIt() { new SaveDialog("x"); }
\tvoid afterwards() { }
}
""")
    assert planted.witness("ij.plugin.Subject", "second", "ij.io.SaveDialog") is not None
    assert planted.witness("ij.plugin.Subject", "first", "ij.io.SaveDialog") is None


def test_a_call_out_of_the_class_is_followed_which_arg_reach_cannot_do(tmp_path):
    """Blindness through a helper, the failure this whole reading exists for.

    `macro_fork.arg_reach` walks self-calls only, so a site one class away is invisible to it —
    which is `Writer.java` naming `SaveDialog` nowhere and reaching it at `FileSaver.java:73`.
    Planted at two hops so the closure, not just the first edge, is what is being asserted.
    """
    root = tmp_path / "ij"
    _plant(root, "io.SaveDialog", "package ij.io;\npublic class SaveDialog {\n"
                                  "\tpublic SaveDialog(String t) { }\n}\n")
    _plant(root, "io.Helper", """package ij.io;
public class Helper {
\tpublic void write() { getPath(); }
\tString getPath() { new SaveDialog("Save as"); return null; }
}
""")
    # `run` is deliberately multi-line: a one-line body is invisible to
    # `macro_fork._method_spans` for a different reason, and this case is about the hop leaving
    # the class, not about where the brace sits.
    _plant(root, "plugin.Subject", """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) {
\t\tnew Helper().write();
\t}
}
""")
    planted = mr.Tree(root)
    path = planted.witness("ij.plugin.Subject", "", "ij.io.SaveDialog")
    assert path is not None
    assert [node for node, _line in path] == [
        ("ij.plugin.Subject", "run"), ("ij.io.Helper", "write"),
        ("ij.io.Helper", "getPath"), ("ij.io.SaveDialog", "<init>")]
    # and `arg_reach`, the tool #166 asked about, sees nothing at all from the same source
    lines = (root / "plugin/Subject.java").read_text(encoding="utf-8").splitlines()
    import macro_fork as mfk

    _guarded, structural = mfk.arg_reach(lines)
    assert structural == {"run"}


def test_a_method_declaration_is_not_a_call(tmp_path):
    """[#190](https://github.com/aseeber/PyFiji/issues/190)'s defect, avoided by construction.

    `macro_fork._SELF_CALL` matches `void showDialog() {` as an unguarded call to `showDialog`,
    which put a *gated* site back in the structural set — the one direction that loses a fork.
    Here the walk never reads a span's own signature line, so the declaration cannot be an edge
    and the guard on the real call is what decides.
    """
    planted = _planted(tmp_path, """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) {
\t\tif (arg.equals("dialog"))
\t\t\tshowDialog();
\t}
\tpublic void showDialog() {
\t\tnew SaveDialog("Save as");
\t}
}
""")
    assert planted.witness("ij.plugin.Subject", "dialog", "ij.io.SaveDialog") is not None
    assert planted.witness("ij.plugin.Subject", "elsewhere", "ij.io.SaveDialog") is None


def test_a_transcribed_hop_seals_the_walk_and_that_is_the_reading_that_is_wrong(tmp_path,
                                                                               monkeypatch):
    """`sealed` stops at PyFiji's boundary, and the boundary is not always sealed.

    Planted rather than measured against the port, because the real answer moves every time a
    module lands. The finding is the *shape*: a transcribed hop that still needs the mechanism
    one call further down deletes a real witness.
    """
    planted = _planted(tmp_path, """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) { saveIt(); }
\tvoid saveIt() { new SaveDialog("Save as"); }
}
""")
    assert planted.witness("ij.plugin.Subject", "", "ij.io.SaveDialog") is not None
    monkeypatch.setattr(mr, "_TRANSCRIBED", {("ij.plugin.Subject", "saveIt"): True})
    assert planted.witness("ij.plugin.Subject", "", "ij.io.SaveDialog", sealed=True) is None


# ----------------------------------------------------------------------- 3. the two ground truths

def test_the_four_citations_150_wrote_by_hand_still_derive(tree):
    """The half that *is* derivable, per row and per hop.

    Not the whole path: BFS may route round a tie, and the citation is the hop — #150 cited
    `FileSaver.java:73`, not the four nodes in front of it.
    """
    by_label = {row["label"]: row for row in mr.rows()}
    for label, (mechanism, hop) in sorted(mr.DERIVES.items()):
        row = by_label[label]
        path = tree.witness(row["klass"], row["arg"], mechanism)
        assert path is not None, label
        assert hop in [node for node, _line in path], (label, mr._spell(path))


def test_the_verdict_contrastadjuster_was_authored_still_cannot_be_derived(tree):
    """The ruling. #150 read `ContrastAdjuster`'s three rows as reaching **zero** modal
    questions, because both sites are `case APPLY` — a button inside a window that has to exist
    first. Every reading here reports a path, and no depth cap separates it from a real gate:
    `Options ▸ Reset... `, which genuinely is gated, sits at the same kind of distance.

    Asserted rather than described, so that the day some future walk *does* reproduce the zero,
    this goes red and someone reads whether it is an advance or a lost edge.
    """
    backs, authored = mr.GROUND_TRUTH["ij.plugin.frame.ContrastAdjuster"]
    assert authored == 0
    rows = [r for r in mr.rows() if r["klass"] == "ij.plugin.frame.ContrastAdjuster"]
    assert len(rows) == backs
    reaching = [r["label"] for r in rows
                if any(site in tree.walk(r["klass"], r["arg"], guards=True)
                       for site in mr.QUESTION_SITES)]
    assert len(reaching) == backs, reaching


def test_the_witness_report_calls_itself_a_candidate_and_prints_its_hop_count(tree):
    """The one place a reader meets a path, so it is the one place the refusal has to be."""
    text = mr.report_witness(tree, "Tiff...")
    assert "CANDIDATE CITATIONS, not verdicts" in text
    assert "FileSaver.getPath" in text
    # three hops to the citation, and a long one to a mechanism nothing about this row wants:
    # the number is what a reader uses, and the tool will not turn it into a threshold.
    assert "   3   ij.io.SaveDialog" in text


def test_an_unknown_label_is_a_named_miss_and_not_an_empty_answer(tree):
    text = mr.report_witness(tree, "Tiff")
    assert "no row labelled" in text
    assert "Tiff..." in text
