"""What an invariant cell proves, held to the two assets that decide it.

[#144](https://github.com/aseeber/PyFiji/issues/144) asked whether the committed effect
reference records the arm a *user* reaches. `tools/macro_fork.py` is the mechanism and
`tools/macro_fork_arms.js` is the measurement; this is the gate that runs both.

THREE TIERS, AND THE THIRD IS THE ONE THIS TICKET IS ABOUT
==========================================================
1. **The assets agree with themselves** — the partition, the digest, the row identity with
   `command-effects.tsv`. Offline, so it runs anywhere.
2. **The instrument discriminates** — the arg gate, the basis ladder and the family ruling are
   each fired at a planted case, in both directions. A scan whose gate never fires passes tier 1
   for the wrong reason and stays green forever after; the first draft of `arg_reach` did exactly
   that, and a zero in the `arg` column is the only thing that showed it.
3. **The bound is counted, not implied.** A row the tool cannot resolve must land in
   `needs a reading` and be *countable*, per `docs/agents/measuring.md`'s rule that a filter in
   the walk becomes a silence in the output. The `class-level` and `via` bases exist so the
   file-level bound #144 complains about is a **column** rather than a caveat, and the tests
   below pin its size.
"""
from __future__ import annotations

import collections
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import macro_fork as mfk                                          # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent

#: The per-arm answer, and the class-level bound it replaces. 90 rows sit on a class holding an
#: `IJ.setupDialog` site and **78** reach one with their own argument; the twelve that do not are
#: all `ij.plugin.OverlayCommands`, whose site is in `flatten()` and whose other twelve arguments
#: never call it. #144's own body says 90, and says in the same breath that 90 is a file-level
#: bound awaiting the per-arm pass. This is that pass.
SETUP_DIALOG_BOUND = 90
SETUP_DIALOG_ROWS = 78

#: Of the 78, the rows that are invariant **and** ran — the whole population whose evidence the
#: `DOES_STACKS` question can put in doubt. #144 feared "204 rows move back behind several Fiji
#: launches"; the measured answer is seven, and a scheduling decision wants this number and not
#: the bound above it.
AT_RISK = 7

#: The verdicts, pinned. `arms coincide` is legitimately zero: the only `coincide` family is
#: `preview-checkbox`, and every row that has one also builds an ordinary checkbox, so no row
#: reaches a coinciding family alone. A zero that is *explained* is evidence; the same zero
#: unexplained is what hid `arg_reach`'s bug for one draft.
VERDICT_ROWS = {
    "one arm of two": 174,
    "needs a reading": 37,
    "no fork site": 140,
    "arms coincide": 0,
    "refused": 54,
    "not measured": 19,
}


# ----------------------------------------- 1. the assets agree with themselves
def test_the_verdicts_partition_every_row_the_effect_reference_has():
    """Six buckets, summing to 424, keyed row-for-row on `command-effects.tsv`.

    Not a tautology: the rows come from the effect reference and the buckets from a scan of the
    ij1 tree joined to it, so a label the reference spells differently, or a class the scan
    cannot open, lands somewhere the sum can see.
    """
    rows = mfk.load()
    effects = mfk._read_tsv(mfk.EFFECTS)
    assert [r["label"] for r in rows] == [r["label"] for r in effects]
    counts = collections.Counter(r["verdict"] for r in rows)
    assert dict(counts) | {"arms coincide": 0} == VERDICT_ROWS | {"arms coincide": 0}, (
        f"the fork census moved: {dict(counts)}\n"
        f"re-run `python tools/macro_fork.py --write`, read what changed, and update "
        f"VERDICT_ROWS here with the reason")
    assert sum(counts.values()) == len(effects)
    assert set(counts) <= set(mfk.VERDICTS)


def test_macro_fork_check_is_clean():
    """`tools/macro_fork.py --check` is what the ticket's acceptance runs; this is the gate.

    It degrades to shape-and-digest with no ij1 source tree, so this passes on a machine that
    has never fetched one — which is the property that lets a cloud agent run the suite.
    """
    assert mfk.check(argv_quiet=True) == 0


def test_the_per_arm_answer_is_seventy_eight_and_the_bound_it_replaces_is_ninety():
    """The ticket's central number, and the twelve rows that separate the two.

    Asserted as a *pair*, because either alone is uninformative: 78 with no 90 beside it looks
    like a measurement of nothing in particular, and 90 alone is the bound #144 was filed to
    replace.
    """
    rows = mfk.load()
    reached = [r for r in rows if "setup-dialog" in r["families"].split("+")]
    owners = {r["klass"] for r in reached}
    on_class = [r for r in rows if r["klass"] in owners]
    assert len(reached) == SETUP_DIALOG_ROWS
    assert len(on_class) == SETUP_DIALOG_BOUND
    dropped = [r for r in on_class if r not in reached]
    assert {r["klass"] for r in dropped} == {"ij.plugin.OverlayCommands"}, (
        f"the twelve rows the arg gate excludes are no longer all OverlayCommands: "
        f"{sorted({r['klass'] for r in dropped})}")
    assert all(r["tier"] == "invariant" for r in dropped)


def test_the_population_the_does_stacks_question_can_cost_is_seven_named_rows():
    """Invariant, ran, and recorded the `flags` arm. The number a schedule needs.

    Named rather than only counted, because the follow-up ticket's scope *is* this list and a
    count would let it be re-derived slightly differently later — which is how a row list
    becomes a re-run of the whole reference.
    """
    at_risk = [r for r in mfk.load()
               if "setup-dialog" in r["families"].split("+")
               and r["tier"] == "invariant" and r["outcome"] == "OK"]
    assert len(at_risk) == AT_RISK
    assert {r["label"] for r in at_risk} == {
        "Remove Outliers...", "Options...", "Reciprocal", "Abs",
        "Show Circular Masks...", "Image Calculator...", "Analyze Particles...",
    }
    # Two of the seven have `setup-dialog` as their only decided fork, so a single-slice
    # specimen settles them outright; the other five also read a checkbox, and a stack-size
    # control does nothing for that.
    assert sum(1 for r in at_risk if r["stack1"] == "removes the fork") == 2


def test_the_two_instances_already_known_are_in_the_table():
    """#144's fifth criterion: the general finding must subsume them, not sit beside them.

    `Set Measurements...` is the `getNextBoolean` family — 24 checkboxes recorded false — and it
    arrives through `addCheckboxGroup`, which fills the same vector. The `Save As` rows are the
    `SaveDialog.isMacro()` family, and they arrive through the **observable**: `Writer`
    constructs no `SaveDialog` itself, so the source scan finds nothing and the recorded
    `<tmp>/o.tif` is what says the `path=` arm was taken.
    """
    rows = {r["label"]: r for r in mfk.load()}
    measurements = rows["Set Measurements..."]
    assert "checkbox-group" in measurements["families"].split("+")
    assert measurements["verdict"] == "one arm of two"
    assert "all unticked" in measurements["reference_arm"]

    tiff = rows["Tiff..."]
    assert tiff["wrote"] == "o.tif"
    assert tiff["verdict"] == "one arm of two"
    assert "path=" in tiff["reference_arm"] and "chosen file" in tiff["click_arm"]


# ----------------------------------------------- 2. the instrument discriminates
def test_the_arg_gate_admits_only_the_argument_its_test_admits():
    """`_admits`, per Java test kind. The looser rule agreed here and would not elsewhere.

    `OverlayCommands` spells `image` and `image-roi` as two `arg.equals` branches, so treating
    every literal as a prefix produced the right answer for the wrong reason. These are the
    cases that separate the two rules.
    """
    assert mfk._admits("equals:image", "image")
    assert not mfk._admits("equals:image", "image-roi")
    assert mfk._admits("startsWith:showdir", "showdir0")
    assert not mfk._admits("startsWith:showdir", "showdi")
    assert mfk._admits("contains:dir", "showdir3")
    assert mfk._admits("equalsIgnoreCase:Fire", "fire")
    assert mfk._admits("equals:", "")


def test_arg_reach_separates_a_branchs_helper_from_the_whole_class():
    """The synthetic dispatch the first draft of `arg_reach` could not see.

    `run` reaches `common` unconditionally and `only_a`/`only_b` through one argument each. A
    closure seeded at `run` that follows every self-call — which is what the first draft did —
    returns all four as structural and the `arg` basis then never fires. Planted here so the
    regression cannot come back silently.
    """
    lines = [
        "public void run(String arg) {",
        "    common();",
        "    if (arg.equals(\"a\"))",
        "        only_a();",
        "    else if (arg.equals(\"b\"))",
        "        only_b();",
        "}",
        "void common() {",
        "    shared();",
        "}",
        "void shared() {",
        "}",
        "void only_a() {",
        "    deeper();",
        "}",
        "void deeper() {",
        "}",
        "void only_b() {",
        "}",
    ]
    per_arg, structural = mfk.arg_reach(lines)
    assert structural == {"run", "common", "shared"}
    assert per_arg["equals:a"] == {"only_a", "deeper"}, "a helper's helper must inherit the gate"
    assert per_arg["equals:b"] == {"only_b"}
    assert mfk._basis("a", "only_a", per_arg, structural) == "arg"
    assert mfk._basis("b", "only_a", per_arg, structural) == "", (
        "a row whose argument cannot reach the method must be dropped, not called class-level")
    assert mfk._basis("a", "common", per_arg, structural) == "structural"
    assert mfk._basis("a", "nowhere", per_arg, structural) == "class-level"


def test_the_verdict_claims_one_arm_only_on_a_decided_basis():
    """A `class-level` or `via:` site is a lead, and a lead is not a measurement.

    This is the whole difference between this table and the bound it replaces, so it is asserted
    directly on `verdict` rather than inferred from the census.
    """
    decided = [("setup-dialog", "C", 1, "setup", "structural")]
    undecided = [("setup-dialog", "C", 1, "setup", "class-level")]
    behind = [("setup-dialog", "C", 1, "setup", "via")]
    assert mfk.verdict("OK", decided, "-") == "one arm of two"
    assert mfk.verdict("OK", undecided, "-") == "needs a reading"
    assert mfk.verdict("OK", behind, "-") == "needs a reading"
    assert mfk.verdict("OK", [], "-") == "no fork site"
    assert mfk.verdict("OK", [], "o.tif") == "one arm of two", (
        "the observable witnesses the path= arm where no source site does")
    assert mfk.verdict("THREW", decided, "o.tif") == "refused", (
        "a row that refused is not evidence about any arm, whatever it reached")
    assert mfk.verdict("NOT RUN", decided, "o.tif") == "not measured"


def test_a_literal_false_checkbox_is_not_a_fork():
    """`scan_sites` drops `addCheckbox(l, false)` because the macro arm reads false too.

    16 of the tree's 261 `addCheckbox` calls, and counting them would put rows in the fork
    bucket over a checkbox whose answer nobody can disagree about.
    """
    lines = ["void showDialog() {",
             "    gd.addCheckbox(\"kept\", Prefs.blackBackground);",
             "    gd.addCheckbox(\"dropped\", false);",
             "    gd.addCheckbox(\"kept too\", true);",
             "}"]
    def default(i):
        # The same offset `scan_sites` hands it: just past the `.addCheckbox(` it matched.
        return mfk._checkbox_default(lines, i, lines[i].index("addCheckbox(") + len("addCheckbox("))

    assert default(1) == "Prefs.blackBackground"
    assert default(2) == "false"
    assert default(3) == "true"


def test_the_path_witness_reads_both_specimens():
    """`_wrote` is `obs_a or obs_b`, and today the two never disagree — so this is the only test.

    All 24 rows that name `<tmp>/o.tif` name it on **both** specimens, so a mutant reading only
    `obs_a` produces an identical asset and survives the census. It is still wrong: a writer that
    succeeds on the 8-bit stack and refuses on the 16-bit one — or the reverse — would take the
    `path=` arm on one pass and be scored as taking no arm at all. Planted rather than found,
    because the reference has no such row and a mutation survivor with no test is a decision
    nobody has recorded.
    """
    assert mfk._wrote({"obs_a": "img.px=abc", "obs_b": "img.px=def"}) == "-"
    assert mfk._wrote({"obs_a": "file=<tmp>/o.tif", "obs_b": "-"}) == "o.tif"
    assert mfk._wrote({"obs_a": "-", "obs_b": "file=<tmp>/o.tif"}) == "o.tif", (
        "a row that wrote on the second specimen only still took the path= arm")


def test_no_row_is_backed_by_a_dialog_or_the_runner():
    """Why the `NOT_A_ROWS_CLASS` guard was deleted: it had nothing to suppress.

    A mutation deleting that guard survived, and measuring said why — no row's `klass` is
    `GenericDialog`, `NonBlockingGenericDialog`, `PlugInFilterRunner`, `Macro` or `IJ`, and no
    class hands off to one. A menu row is never backed by a dialog. This is the assertion that
    replaces the guard: if one of those ever *does* back a row, the join would put it in every
    family, and this is where that shows up.
    """
    mechanisms = {"ij.gui.GenericDialog", "ij.gui.NonBlockingGenericDialog",
                  "ij.plugin.filter.PlugInFilterRunner", "ij.Macro", "ij.IJ"}
    named = {r["klass"] for r in mfk.load()}
    assert not (named & mechanisms), (
        f"a row is backed by a mechanism class: {sorted(named & mechanisms)} — the join will put "
        f"it in nearly every family, which is what the deleted NOT_A_ROWS_CLASS guarded against")


def test_the_family_rulings_are_disjoint_and_cover_every_family():
    """`COINCIDE`, `DIFFER` and `UNRULED` are derived from `FAMILIES`, so they cannot disagree.

    The assertion that matters is the third: a family with no ruling would be silently absent
    from all three sets and its rows would then be scored as if it did not exist.
    """
    named = {name for name, _, _, _ in mfk.FAMILIES}
    assert mfk.COINCIDE | mfk.DIFFER | mfk.UNRULED == named
    assert not (mfk.COINCIDE & mfk.DIFFER)
    assert not (mfk.DIFFER & mfk.UNRULED)
    assert not (mfk.COINCIDE & mfk.UNRULED)
    assert set(mfk.SITE_COUNTS) == named, "every family must have a pinned site count"
    assert set(mfk._REFERENCE_ARM) == set(mfk._CLICK_ARM) == mfk.DIFFER


# ------------------------------------------------ 3. the measurement, and the bound
def test_the_measured_arms_are_what_the_ruling_rests_on():
    """`tools/macro_fork_arms.js`' ten cases, and the three that carry the argument.

    The reference's arm is `flags` on a plain stack; the Yes arm is `flags|DOES_STACKS` and is
    reachable through the *same* door by adding `stack` to the options, which is what
    `IJ.setupDialog` itself records when a user answers Yes (`IJ.java:1280-1281`); and a
    composite image in COMPOSITE mode takes the DOES_STACKS arm under the harness's own options
    string, so the fork is three-way and the third arm goes the other way.
    """
    arms = mfk.load_arms()
    assert arms["stack-harness"]["returned"] == "15"
    assert arms["stack-harness"]["does_stacks"] == "false"
    assert arms["stack-opt-stack"]["does_stacks"] == "true"
    assert arms["composite-harness"]["does_stacks"] == "true", (
        "the composite branch sits above the macroOptions test and asks for `slice`, not `stack`")
    assert arms["composite-slice"]["does_stacks"] == "false"
    assert arms["stack-hide"]["returned"] == arms["stack-harness"]["returned"], (
        "hideProcessStackDialog removes the dialog and lands on the arm the reference already "
        "has, so it is a control and not the instrument #144 hoped for")
    assert arms["single-slice"]["returned"] == arms["single-no-options"]["returned"], (
        "below two slices the block is skipped, so the free control holds with and without "
        "options")
    assert all(r["agrees"] == "yes" for r in arms.values()), (
        "every arm was predicted before it was driven; a disagreement means the reading is wrong")


def test_the_arms_reference_says_it_loaded_no_preferences():
    """`ijPrefs` empty on both sides, so the arms are ij1's and not this install's.

    #89's correction: resolving `ij.io.Opener` loads `IJ_Prefs.txt`, and two samples say whether
    a file was loaded but not by what — so the probe takes them before and after and the check
    reads both. `IJ.hideProcessStackDialog` is a preference in a running Fiji, which is exactly
    why a probe that had loaded one could not be trusted about the `stack-hide` case.
    """
    env = [ln for ln in mfk.ARMS.read_text(encoding="utf-8").splitlines() if ln.startswith("#")]
    assert len(env) == 1
    assert "prefs_ijPrefs_before=0\tprefs_ijPrefs_after=0" in env[0]
    assert "thread=Run$_arms" in env[0], (
        "Macro.getOptions gates on the thread's NAME (Macro.java:86-95), so a probe on `main` "
        "measures the null-options arm in every case while looking like it set options")
    assert "getOptions_trailing_space=[stack ]:indexOf('stack ')=0" in env[0], (
        "Macro.getOptions appends a space (Macro.java:93), which is what lets an options string "
        "ending in `stack` satisfy indexOf('stack ')")


def test_the_unresolved_bound_is_counted_rather_than_implied():
    """`class-level` and `via` sites, and the rows that rest on nothing better.

    measuring.md: a filter in the walk becomes a silence in the output, and a later reader takes
    it for a measurement. So the two undecidable bases are printed per site and the rows they
    leave undecided are their own verdict. Pinned here so the bound cannot grow quietly.
    """
    rows = mfk.load()
    basis = collections.Counter()
    for row in rows:
        if row["sites"] != "-":
            for part in row["sites"].split("|"):
                basis[part.split(":", 1)[0]] += 1
    assert set(basis) <= set(mfk.BASES)
    assert basis["structural"] == 585
    assert basis["arg"] == 81, "a zero here is how the first draft's closure bug stayed invisible"
    assert basis["class-level"] == 27
    assert basis["via"] == 125
    unread = [r for r in rows if r["verdict"] == "needs a reading"]
    assert len(unread) == VERDICT_ROWS["needs a reading"]
    assert all(r["sites"] != "-" for r in unread), (
        "a row with no site at all is `no fork site`, a decided answer, not an unread one")


def test_the_two_unruled_families_are_published_with_their_sites():
    """74 `Macro.getOptions()` sites and 43 `IJ.macroRunning()`, each its own reading.

    A tool that folded them into either verdict would be claiming a completeness it has not
    earned — CONTEXT.md's caution that a count beside a claim is only coverage if something
    reads the count, which #141 wrote and this ticket is downstream of.
    """
    assert mfk.UNRULED == {"get-options", "macro-running"}
    assert mfk.SITE_COUNTS["get-options"] == 74
    assert mfk.SITE_COUNTS["macro-running"] == 43
    rows = mfk.load()
    unruled_only = [r for r in rows
                    if r["families"] != "-"
                    and set(r["families"].split("+")) <= mfk.UNRULED | mfk.COINCIDE
                    and r["outcome"] == "OK" and r["wrote"] == "-"]
    assert unruled_only, "some row must reach only unruled families, or the bucket is untested"
    assert {r["verdict"] for r in unruled_only} == {"needs a reading"}


@pytest.mark.parametrize("family", sorted(mfk.DIFFER))
def test_every_differing_family_states_both_arms_in_a_readers_words(family):
    """A family whose two arms are not both spelled out is a fork nobody can act on."""
    assert mfk._REFERENCE_ARM[family].strip()
    assert mfk._CLICK_ARM[family].strip()
    assert mfk._REFERENCE_ARM[family] != mfk._CLICK_ARM[family]
