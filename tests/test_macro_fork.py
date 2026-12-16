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
import contextlib
import copy
import functools
import io
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import macro_fork as mfk

#: The no-argument derivations over the live tree. Each is a function of the vendored ij1 source
#: and of the helper functions in `macro_fork`, and of nothing a pin or a ruling holds -- so a
#: test that moves a PIN and then calls `check()` still needs the live answer, and used to pay for
#: all of them again: a dozen `check()` calls at 30-100 s each were most of this module's runtime.
_LIVE_DERIVATIONS = (
    "scan_sites", "structural_overlap", "no_entry_classes", "empty_inherited_runs",
    "ctor_seed_price", "dispatch_literals", "name_collisions", "in_string_calls",
    "braced_else_guards", "terminal_else_regions", "span_union_price", "guard_shapes",
    "outside_owner_tests", "pass_through_price", "outside_owner_share", "shadowed_fields",
    "build",
)


def _what_a_derivation_reads() -> tuple[tuple[int, ...], tuple]:
    """The identity of every function and path in `macro_fork`, plus strong refs to them.

    A test that swaps a helper (`_walk_spans`, `_dispatch_methods`, `constructor_seed`, ...)
    changes this, so it misses the cache and reaches the real derivation with its swap in place.
    A swapped pin or ruling is not in it, because no derivation reads one. Holding strong refs in
    `seen` prevents CPython from reusing a freed lambda's address for a later swap.
    """
    objs = tuple(v for v in vars(mfk).values()
                 if callable(v) or isinstance(v, pathlib.Path))
    return tuple(id(v) for v in objs), objs


def _memoised(real):
    """`real()`, answering a repeated call from a copy of the first answer.

    Keyed on `_what_a_derivation_reads()`. Every hit is a deep copy, so no test can taint another
    through a result, and a call with arguments goes straight to the real function.
    """
    seen: dict = {}

    @functools.wraps(real)
    def wrapper(*args, **kwargs):
        if args or kwargs:
            return real(*args, **kwargs)
        key, refs = _what_a_derivation_reads()
        if key not in seen:
            seen[key] = (refs, real())
        return copy.deepcopy(seen[key][1])
    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _derive_the_live_tree_once():
    patch = pytest.MonkeyPatch()
    for name in _LIVE_DERIVATIONS:
        patch.setattr(mfk, name, _memoised(getattr(mfk, name)))
    yield
    patch.undo()


REPO = pathlib.Path(__file__).resolve().parent.parent

#: The per-arm answer, and the class-level bound it replaces. 90 rows sit on a class holding an
#: `IJ.setupDialog` site and **76** reach one with their own argument. Twelve of the fourteen that
#: do not are `ij.plugin.OverlayCommands`, whose site is in `flatten()` and whose other twelve
#: arguments never call it. #144's own body says 90, and says in the same breath that 90 is a
#: file-level bound awaiting the per-arm pass. This is that pass.
#: **The other two, and the 78 this figure read until then, are
#: [#179](https://github.com/aseeber/PyFiji/issues/179)'s**: the rows that left are
#: `Rotate 90 Degrees Right` and `Left`, and `ij.plugin.filter.Transformer`'s only
#: `IJ.setupDialog` site is inside `if (arg.equals("fliph") || arg.equals("flipv"))`, and reach
#: used to be decided by the site's *method* rather than by its line. `Flip Vertically` stays,
#: which is the other half of that ticket — a guard kept only its first literal, so fixing the
#: first defect alone would have taken this to 75 and excluded a row ij1 admits.
#: **75 since [#225](https://github.com/aseeber/PyFiji/issues/225)**, and the row that left is
#: `Label`. `ij.plugin.filter.Filler.setup`'s five-branch chain ends in a terminal `else` whose
#: body is the class's only `IJ.setupDialog` call, and that `else` now carries the negation of
#: the literals above it — so `label`, whose branch returns at `:44`/`:46`, reaches no fork at
#: all. `Fill` keeps the site and its basis moves `structural` to `arg`, which is the same site
#: on stronger evidence. This figure has now gone 78 → 76 → 75 and every step was a *narrowing*
#: the tool could justify line by line.
SETUP_DIALOG_BOUND = 90
SETUP_DIALOG_ROWS = 75

#: Of the 76, the rows that are invariant **and** ran — the whole population whose evidence the
#: `DOES_STACKS` question can put in doubt. #144 feared "204 rows move back behind several Fiji
#: launches"; the measured answer is seven, and a scheduling decision wants this number and not
#: the bound above it.
AT_RISK = 7

#: What `guard_shapes` must say, mirrored here so a reader of the tests sees the populations the
#: guard reader's four decisions were taken on. `--check` owns the assertion; this is the copy that
#: makes `test_the_four_shapes_that_are_not_a_branch_condition_yield_no_guard` a statement about
#: ij1 rather than about three planted lines.
#: **287/265 and one `outside_owner` of 23 until
#: [#212](https://github.com/aseeber/PyFiji/issues/212)**, which found the 23 was two populations:
#: 12 tests on the class's own **stored field**, which the statement walk reads now, and 11 on a
#: variable that merely shares a name with an entry method's parameter, which it does not. `tests`
#: and `guards` move with the twelve; nothing else in the dict does.
GUARD_SHAPES = {"tests": 299, "guards": 272, "dropped_negated": 4, "dropped_assignment": 8,
                "dropped_argument": 1, "dropped_comment": 1, "two_tests_and": 2,
                "outside_field": 12, "outside_owner": 11, "refused_negation": 17}

#: The verdicts, pinned. `arms coincide` is legitimately zero: the only `coincide` family is
#: `preview-checkbox`, and every row that has one also builds an ordinary checkbox, so no row
#: reaches a coinciding family alone. A zero that is *explained* is evidence; the same zero
#: unexplained is what hid `arg_reach`'s bug for one draft.
#: **#185's re-take moved three of the six, and only one direction is interesting.**
#: `not measured` grew by six -- five rows whose outcome became `TIMED OUT` and one whose tier
#: emptied -- because this census reads the reference's `outcome` and `tier` columns, and a row
#: with neither is not a measurement of an arm. Those six came out of `one arm of two` (four of
#: them) and `no fork site` (two), which is why the other three buckets did not move at all.
#: Nothing about any row's *fork* changed: the same `addCheckbox` sites are in the same places.
#: What changed is how many rows the reference can still speak for.
#: **#164 moved three more, and no row gained a claim.** `one arm of two` lost 15 -- nine to
#: `needs a reading`, which is the tool admitting it cannot resolve a site it used to attribute, and
#: six to `no fork site`, which is *stronger* evidence: those rows reach no fork at all, so their
#: invariant cell is unconditional rather than one arm of two. `refused` and `not measured` did not
#: move, because a row that never reached its own body is not evidence about an arm either way --
#: five of them had a site dropped and kept their verdict.
#: **#179 moved two rows, and only two, in the direction that says more.** `Rotate 90 Degrees
#: Right` and `Left` left `one arm of two` for `no fork site`: with the `setup-dialog` site on
#: `Transformer:22` charged to the branch that holds it, those two reach no fork at all, so their
#: invariant cells are *unconditional* rather than one arm of two. 35 attributions went away and 8
#: changed basis for 33 rows, and 31 of the 33 kept their verdict — which is why `BASIS_COUNTS`
#: exists and why this dict alone cannot be the gate.
#: **#225 moved one row, in the same direction #179's two went.** `Label` left `one arm of two`
#: for `no fork site`: `ij.plugin.filter.Filler.setup`'s only `IJ.setupDialog` site is in the
#: terminal `else` of its dispatch chain, which now carries the negation of the four literals
#: above it, and `label` is one of them. Seven attributions moved and six of them changed only a
#: basis — which is again why this dict alone cannot be the gate.
VERDICT_ROWS = {
    "one arm of two": 155,
    "needs a reading": 46,
    "no fork site": 149,
    "arms coincide": 0,
    "refused": 54,
    "not measured": 20,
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


def test_the_per_arm_answer_is_seventy_six_and_the_bound_it_replaces_is_ninety():
    """The ticket's central number, and the fourteen rows that separate the two.

    Asserted as a *pair*, because either alone is uninformative: 76 with no 90 beside it looks
    like a measurement of nothing in particular, and 90 alone is the bound #144 was filed to
    replace.

    The fifteen are three different exclusions, and keeping them apart is what says each one
    happened. Twelve are `ij.plugin.OverlayCommands`, whose site is in `flatten()` — a **method**
    no other argument reaches. Two are `ij.plugin.filter.Transformer`, whose site is in `setup`,
    which every row of the class reaches, inside a **branch** two of them fail; those two are
    #179's. One is `ij.plugin.filter.Filler`, whose site is in `setup`'s terminal `else`, and it
    is #225's: the branch is guarded by nothing a positive test can spell, so the exclusion needed
    the **negation** of the chain above it. Three shapes, one column, and the third is the only
    one this file could not express until #225.
    """
    rows = mfk.load()
    reached = [r for r in rows if "setup-dialog" in r["families"].split("+")]
    owners = {r["klass"] for r in reached}
    on_class = [r for r in rows if r["klass"] in owners]
    assert len(reached) == SETUP_DIALOG_ROWS
    assert len(on_class) == SETUP_DIALOG_BOUND
    dropped = [r for r in on_class if r not in reached]
    by_method = [r for r in dropped if r["klass"] == "ij.plugin.OverlayCommands"]
    by_branch = [r for r in dropped if r["klass"] == "ij.plugin.filter.Transformer"]
    by_negation = [r for r in dropped if r["klass"] == "ij.plugin.filter.Filler"]
    assert len(by_method) + len(by_branch) + len(by_negation) == len(dropped) == 15, (
        f"the rows the arg gate excludes are no longer OverlayCommands plus Transformer plus "
        f"Filler: {sorted({r['klass'] for r in dropped})}")
    assert len(by_method) == 12 and all(r["tier"] == "invariant" for r in by_method)
    assert {r["label"] for r in by_branch} == {"Rotate 90 Degrees Right", "Rotate 90 Degrees Left"}
    assert {r["label"] for r in by_negation} == {"Label"}
    assert all(r["verdict"] == "no fork site" for r in by_branch + by_negation), (
        "a row excluded from the only fork site its class holds reaches no fork at all, which is "
        "a stronger reading of its invariant cell rather than a weaker one")
    # And the row the negation keeps, which is the direction that matters: `Filler.setup:49`
    # tests `fill` behind two non-argument conjuncts, so `_sole_test` refuses it as a chain link
    # and the `else` still admits `fill`. Reading it as a link would drop this row from a line
    # ij1 runs for it whenever the selection is not a point.
    fill = next(r for r in rows if r["label"] == "Fill" and r["klass"] == "ij.plugin.filter.Filler")
    assert "arg:setup-dialog@Filler.setup:53" in fill["sites"], (
        "negating a guard that admits too many refuses too many, and a refused row loses a site "
        "it reaches — the one direction in this file that hides a fork")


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
    assert mfk._method_basis("a", "only_a", per_arg, structural) == "arg"
    assert mfk._method_basis("b", "only_a", per_arg, structural) == "", (
        "a row whose argument cannot reach the method must be dropped, not called class-level")
    assert mfk._method_basis("a", "common", per_arg, structural) == "structural"
    assert mfk._method_basis("a", "nowhere", per_arg, structural) == "class-level"


def test_a_fork_site_in_a_guarded_branch_of_an_entry_method_belongs_to_that_branch():
    """#179's first defect, planted: the specimen the committed walk could not see.

    `setup(String, ImagePlus)` is the framework's own signature, so every row of the class reaches
    the method — and two of the three sites here are inside branches that one argument each
    admits. A basis read off the method calls all three `structural` and charges every row with
    every one of them; a basis read off the **line** charges the guarded two to their branch and
    leaves the third, which no test gates, structural for everybody.
    """
    lines = [
        "public int setup(String arg, ImagePlus imp) {",              # 1
        "    IJ.register(Filler.class);",                             # 2
        "    if (arg.equals(\"clear\"))",                             # 3
        "        return IJ.setupDialog(imp, DOES_ALL);",              # 4  <- guarded by clear
        "    else if (arg.equals(\"draw\")) {",                       # 5
        "        gd.addCheckbox(\"only draw\", true);",                # 6  <- guarded by draw
        "    }",                                                      # 7
        "    return IJ.setupDialog(imp, DOES_ALL+NO_UNDO);",          # 8  <- gated by nothing
        "}",                                                          # 9
    ]
    r = mfk.reach(lines)
    assert mfk.entry_methods(lines) == frozenset({"setup"})
    assert r.structural == {"setup"}
    assert r.guard_at == {3: "equals:clear", 4: "equals:clear",
                          5: "equals:draw", 6: "equals:draw", 7: "equals:draw"}, (
        "the guard must cover the lines of its own branch and stop at the closing brace")
    assert 8 not in r.guard_at, "the last `else` of a chain is gated by nothing"

    assert mfk._basis("clear", "setup", 4, r) == "arg", (
        "a site the argument lets the row reach is reached BECAUSE of the argument, so its basis "
        "is `arg` — the reclassification a partition of rows cannot see")
    assert mfk._basis("draw", "setup", 4, r) == ""
    assert mfk._basis("draw", "setup", 6, r) == "arg"
    assert mfk._basis("clear", "setup", 6, r) == ""
    for arg in ("clear", "draw", "fill", ""):
        assert mfk._basis(arg, "setup", 8, r) == "structural", (
            "a statement in an entry method that no test on the argument gates is reached by "
            "every row the class backs, which is the claim `structural` makes")
    # And the method-level answer, unchanged, is what the site-level one is built on: `setup` is
    # structural whatever the argument, which is exactly why the method alone cannot answer.
    assert mfk._method_basis("draw", "setup", r.per_arg, r.structural) == "structural"


def test_a_guard_line_holding_several_literals_admits_any_of_them():
    """#179's second defect, planted: `pattern.search` kept the first literal and dropped the rest.

    Invisible while reach was per method — a guard only ever widened a *helper's* reach, and every
    helper in the tree is reached by some arm — and a false **exclusion** the moment a guard
    decides a statement. So the two defects are one ticket: fixing the first alone would have read
    `flipv` as unable to reach a line ij1 admits it to.
    """
    pattern = mfk._arg_test({"arg"})
    assert mfk._guard_tests('if (arg.equals("fliph") || arg.equals("flipv"))', pattern) == (
        "equals:fliph", "equals:flipv")
    guard = mfk._ALTERNATIVE.join(("equals:fliph", "equals:flipv"))
    assert mfk._admits(guard, "fliph") and mfk._admits(guard, "flipv")
    assert not mfk._admits(guard, "right")
    # A conjunction on the line is treated the same way, and in this tree that is exact rather
    # than merely safe: both `&&` lines parenthesise their pair. `ij.plugin.filter.Filler:24`.
    assert mfk._guard_tests(
        'if (isTextRoi && (arg.equals("draw") || arg.equals("fill")) && angle!=0.0) {',
        pattern) == ("equals:draw", "equals:fill")
    assert mfk.GUARD_SHAPES["two_tests_and"] == 2, (
        "union is admits-ANY; a line joining two tests with a top-level `&&` would want "
        "admits-ALL, and the decision to ignore that rests on this population being the two "
        "parenthesised lines in Filler")


def test_the_four_shapes_that_are_not_a_branch_condition_yield_no_guard():
    """A negation, an assignment, an argument and a comment. Each drops to *no* guard.

    Every one of them was harmless while a site's basis came from its method, and every one is a
    wrong exclusion once the basis comes from the line — which is why they land in this ticket and
    not in one of their own. None of the four moves a committed cell today: the fix added **zero**
    attributions. They are here because the population that matters is the lines a fork site could
    land on, and `GUARD_SHAPES` counts thirteen of those.

    The direction is the argument for all four. A dropped guard leaves the branch **open**, so a
    shape nobody has read widens reach — and widening cannot hide a fork, while narrowing can.
    """
    pattern = mfk._arg_test({"arg"})
    assert mfk._guard_tests('if (arg.equals("clear"))', pattern) == ("equals:clear",)

    # 1. negated, three spellings, all of them in ij1. `URLOpener:27` is the sharpest: its guard
    #    read as admitting the empty argument ALONE where ij1 admits every argument but it.
    assert mfk._guard_tests('if (!urlOrName.equals(""))',
                            mfk._arg_test({"urlOrName"})) == ()
    assert mfk._guard_tests('if (arg!=null && !arg.equals(""))', pattern) == ()
    assert mfk._guard_tests('if (!(IJ.isMacro()&&arg.equals("none")))', pattern) == (), (
        "the `!` is on a group two terms wide (`ij.plugin.Selection:36`), so the walk asks "
        "whether any open parenthesis was negated and not what sits next door")
    # …while a `!=` inside the condition is not a negation of the test.
    assert mfk._guard_tests('if (arg!=null && arg.equals("color"))', pattern) == ("equals:color",)

    # 2. an assignment's right-hand side. `ij.plugin.Resizer:26`. The branch is the `if (crop)`
    #    further down, on a local this walk does not follow, so the assignment gates nothing.
    assert mfk._guard_tests('boolean crop = arg.equals("crop");', pattern) == ()
    assert mfk._guard_tests('convertToMask = arg.equals("mask");', pattern) == ()

    # 3. a test passed as an argument. `ij.plugin.LutLoader:64`, and the drop is a widening: the
    #    call is unconditional, so reading the flag as a gate charged `showLut` to the one row
    #    whose argument is empty and dropped it from every other.
    assert mfk._guard_tests('showLut(fi, arg.equals(""));', pattern) == ()
    lines = ["public void run(String arg) {",
             "    showLut(fi, arg.equals(\"\"));",
             "}",
             "void showLut(FileInfo fi, boolean all) {",
             "    gd.addCheckbox(\"planted\", true);",
             "}"]
    r = mfk.reach(lines)
    assert r.per_arg == {}, "a flag is not a gate"
    assert "showLut" in r.structural
    assert mfk._basis("Fire", "showLut", 5, r) == "structural"

    # 4. a whole-line comment. `ij.plugin.filter.ImageMath:49`. Tested as a whole line and not as
    #    a strip at the first `//`, because 17 lines of this tree carry `//` inside a test literal.
    assert mfk._guard_tests('//if (imp!=null && !arg.equals("macro"))', pattern) == ()
    assert mfk._guard_tests('if (code.startsWith("// include "))',
                            mfk._arg_test({"code"})) == ("startsWith:// include ",), (
        "a strip at the first `//` would cut this literal in half; `ij.plugin.frame.Editor:524`")


def test_the_accept_rule_is_asked_of_the_statement_and_not_of_the_neighbour():
    """`ij.plugin.Macro_Runner:56`: an assignment's *second* term sits behind a `||`.

    So the question has to be asked once for the line, from its first test, or a disjunction on an
    assignment yields a guard from a statement that gates nothing — the same false exclusion as the
    other four, reached by reading the character next door instead of the statement.
    """
    pattern = mfk._arg_test({"name"})
    assert mfk._guard_tests(
        'boolean fullPath = name.startsWith("/") || name.startsWith("x") || n==1;',
        pattern) == (), "the whole line is an assignment, first term and second alike"
    assert mfk._guard_tests(
        'if (name.startsWith("/") || name.startsWith("x"))', pattern) == (
            "startsWith:/", "startsWith:x"), "the same two terms in a condition are a guard"


def test_prefix_negation_comes_off_before_the_statement_is_read():
    """Which of the two readings stopped a line decides where it lands in the census.

    `_statement_stem` strips the `!` because negation is an operator on the test and not a statement
    context. `Concatenator:45` is then an **assignment** whose right-hand side happens to be
    negated, and `Animator:31` a **condition** whose term happens to be — and `guard_shapes` counts
    them under those two different readings. Both are dropped either way; a census that put them
    both under one heading would make one of `_guard_tests`' four sentences unfalsifiable.
    """
    assert mfk._statement_stem('macro = !arg.equals("");', len('macro = !')) == "macro ="
    assert mfk._statement_stem('if (a && !arg.equals("x"))', len('if (a && !')) == "if (a &&"
    assert not mfk._is_condition('macro = !arg.equals("");', len('macro = !'))
    assert mfk._is_condition('if (a && !arg.equals("x"))', len('if (a && !'))
    # …and a continuation line that begins with the test is a condition: the operator is above it.
    assert mfk._is_condition('        arg.equals("x")) {', 8)


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_transformer_carries_both_defects_and_is_read_off_the_tree():
    """The ticket's specimen, off ij1 rather than planted, which is the assertion that counts.

    `Transformer.setup:22` is `return IJ.setupDialog(imp, DOES_ALL+NO_UNDO)` under
    `if (arg.equals("fliph") || arg.equals("flipv"))`, and the class backs four rows. One line
    holds both defects: the site is in an entry method (so all four reached it) and its guard has
    two literals (so a first-literal reading would have dropped `flipv` once the first defect was
    fixed).
    """
    lines = (mfk.TREE / "plugin" / "filter" / "Transformer.java").read_text(
        encoding="utf-8").splitlines()
    r = mfk.reach(lines)
    assert mfk.entry_methods(lines) >= {"setup"}
    assert "setup" in r.structural
    assert r.guard_at[22] == "equals:fliph||equals:flipv"
    assert mfk._basis("fliph", "setup", 22, r) == "arg"
    assert mfk._basis("flipv", "setup", 22, r) == "arg", (
        "the second literal of the guard, which is the whole of the ticket's second defect")
    assert mfk._basis("right", "setup", 22, r) == ""
    assert mfk._basis("left", "setup", 22, r) == ""
    rows = {r0["label"]: r0 for r0 in mfk.load()}
    assert "setup-dialog" in rows["Flip Vertically"]["families"].split("+")
    assert rows["Rotate 90 Degrees Right"]["families"] == "-"
    assert rows["Rotate 90 Degrees Right"]["verdict"] == "no fork site"


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_no_line_is_guarded_by_two_owners_at_once():
    """`Reach.guard_at` is one dict for the whole class, so a line written twice would be decided
    by dict order. It is not written twice, and this measures that rather than branching on it.

    **It was a measurement and it is now a proof, and both are worth having.** Until
    [#225](https://github.com/aseeber/PyFiji/issues/225) the walk read `_methods`' union of a
    name's overloads, and five of the 155 row-backing classes had two guard-owner spans that
    overlapped — `ContrastAdjuster`'s `run` covers 1030 lines and swallows its own `setup`. No
    line was live under a guard in both, which is why nothing broke, but nothing said it could
    not be. `_walk_spans` is one span per signature and `_method_spans` resumes after the brace
    that closes each, so the spans are pairwise disjoint and a collision is now impossible. The
    five chances are still counted, because that is the number that says which of the two
    statements this test is making.
    """
    overlapping, disjoint, conflicts, agree = 0, 0, [], 0
    classes = sorted({r["klass"] for r in mfk.load() if r["klass"] != "-"})
    for klass in classes:
        path = mfk.TREE / (klass[len("ij."):].replace(".", "/") + ".java")
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        params, stored = mfk.dispatch_names(lines)
        spans = mfk._methods(lines)
        union_owners = sorted((n, spans[n]) for n in (mfk._GUARD_OWNERS & set(spans)))
        for i, (_, (lo_a, hi_a)) in enumerate(union_owners):
            for _, (lo_b, hi_b) in union_owners[i + 1:]:
                if lo_a <= hi_b and lo_b <= hi_a:
                    overlapping += 1
        occurrences = mfk._walk_spans(lines)
        for i, (_, lo_a, hi_a) in enumerate(occurrences):
            for _, lo_b, hi_b in occurrences[i + 1:]:
                assert not (lo_a <= hi_b and lo_b <= hi_a), (klass, lo_a, lo_b)
                disjoint += 1
        # The walk, per occurrence, by the same rules `reach` uses — re-derived here rather than
        # read off `_guard_walk`, so this is a second reading and not a restatement. Its union
        # must be exactly what `reach` returned for the whole class.
        union: dict[int, str] = {}
        every = mfk._arg_test(set().union(*params.values(), stored)
                              if (params or stored) else set())
        for owner, lo, hi in occurrences:
            # Every span since #212, and a non-owner is read against the stored field alone —
            # `_outside_pattern`. A `None` pattern yields no guard on any line, so skipping it and
            # walking it are the same answer.
            pattern = (mfk._arg_test(params.get(owner, set()) | stored)
                       if owner in mfk._GUARD_OWNERS
                       else mfk._outside_pattern(lines, lo, hi, stored, "field", every))
            if pattern is None:
                continue
            guard, guard_depth, depth = None, 0, 0
            chain, chain_depth = [], 0
            for k in range(lo, min(hi, len(lines))):
                here = mfk._line_depth(lines[k], depth)
                opens = mfk._branch_opener(lines[k])
                test = mfk._guard_tests(lines[k], pattern)
                opened = bool(test)
                if test:
                    spend = list(test) if mfk._sole_test(lines[k], pattern) else []
                    if opens == "else if" and chain and chain_depth == here:
                        chain = chain + spend
                    else:
                        chain, chain_depth = spend, here
                    # `here`, not `depth`, since #226 — a guard closes at the depth its own branch
                    # keyword sits at. On `} else if (cond) {` the two differ by one and the guard
                    # used to vanish on the body's second line.
                    guard, guard_depth = mfk._ALTERNATIVE.join(test), here
                elif opens == "else" and chain and chain_depth == here:
                    guard = mfk._NEGATION + mfk._ALTERNATIVE.join(chain)
                    guard_depth, chain, opened = here, [], True
                elif opens is not None and chain_depth == here:
                    chain = []
                if guard is not None:
                    if union.get(k + 1, guard) != guard:
                        conflicts.append((klass, k + 1, union[k + 1], guard))
                    union[k + 1] = guard
                after = depth + lines[k].count("{") - lines[k].count("}")
                if guard is not None and after <= guard_depth and not opened:
                    guard = None
                depth = after
        assert union == mfk.reach(lines).guard_at, klass
        agree += 1
    assert overlapping == 5, f"the collision this test is about had {overlapping} chances, not 5"
    assert disjoint > 10_000, "the disjointness is asserted per pair; this says the pairs are there"
    assert not conflicts, conflicts[:5]
    assert agree >= 150


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_no_test_literal_in_the_tree_contains_the_alternative_separator():
    """A guard with several literals is one string joined by `_ALTERNATIVE`, and `_admits` splits
    it back. That is safe only while no literal contains the separator, and this is where that is
    measured rather than assumed — over the whole tree and not only the row-backing classes,
    because `scan_handoffs` can bring any class's line into a row's `sites` cell.
    """
    pattern = re.compile(r'\.\s*(?:equals|equalsIgnoreCase|startsWith|contains)\s*\(\s*"([^"]*)"')
    carrying = [(path.name, m.group(1))
                for path in mfk.TREE.rglob("*.java")
                for m in pattern.finditer(path.read_text(encoding="utf-8", errors="replace"))
                if mfk._ALTERNATIVE in m.group(1)]
    assert not carrying, carrying[:5]


def test_arg_reach_is_reachs_method_level_two_thirds():
    """The two entry points cannot disagree, because one is the other's first two fields.

    `arg_reach` is kept for the callers that ask about a *method* — `tools/mechanism_reach.py` and
    two other test modules — and a caller asking about a **site** needs `reach` and `_basis`. This
    is what says the split is a split and not a fork.
    """
    lines = ["public void run(String arg) {",
             "    if (arg.equals(\"a\"))",
             "        only_a();",
             "    common();",
             "}",
             "void only_a() {", "}",
             "void common() {", "}"]
    r = mfk.reach(lines)
    assert mfk.arg_reach(lines) == (r.per_arg, r.structural)
    assert isinstance(r, mfk.Reach) and len(r) == 3


def test_check_reports_the_guard_readers_census_moving():
    """`GUARD_SHAPES`, fired at a fault only `--check` can catch, like `BASIS_COUNTS` before it.

    The four readings in `_guard_tests` are decisions about *shapes*, each taken on a measured
    population of lines. A population that moves is a decision to re-take — most of all
    `two_tests_and`, whose growth is the one direction that could want admits-ALL — and nothing
    in the asset can show it, because a dropped guard leaves no trace in a cell.
    """
    if not mfk.TREE.exists():
        pytest.skip("no ij1 source tree; measuring.md §2")
    assert mfk.guard_shapes() == mfk.GUARD_SHAPES == GUARD_SHAPES
    original = dict(mfk.GUARD_SHAPES)
    try:
        mfk.GUARD_SHAPES = original | {"two_tests_and": original["two_tests_and"] + 1}
        assert mfk.check(argv_quiet=True) == 1
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            mfk.check()
        assert "GUARD_SHAPES pins" in printed.getvalue()
    finally:
        mfk.GUARD_SHAPES = original
    assert mfk.check(argv_quiet=True) == 0


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_census_and_the_walk_ask_the_same_question_of_a_conditions_purity():
    """`guard_shapes` reads with the class-wide pattern and `reach` with the owner's own.

    That difference is what makes the census a census of **lines**, and it is harmless only while
    the two agree — a condition testing one entry method's parameter and another's would read as
    pure for the census and be refused by the walk, and `refused_negation` would then be a count
    of something nobody computes. Measured over all 265 guard lines inside a guard owner: zero
    disagreements. Asserted rather than remembered, because that is a fact about ij1's habits and
    a re-fetched tree can change it.

    **The claim is now only about the lines inside a guard owner**, which is
    [#212](https://github.com/aseeber/PyFiji/issues/212)'s doing and is the point: the class-wide
    pattern is exactly what cannot tell a stored field from a parameter that shares its name, so
    outside an owner the census reads the walk's own pattern and there is nothing to disagree.
    Both halves are counted here and their sum is `guards`, so a line moving from one reading to
    the other cannot go unnoticed.
    """
    disagree, checked, outside = [], 0, 0
    for klass, lines in mfk._row_backing(mfk.TREE):
        params, stored = mfk.dispatch_names(lines)
        every = mfk._arg_test(set().union(*params.values(), stored) if params or stored else set())
        if every is None:
            continue
        owner_of: dict[int, str] = {}
        for owner, lo, hi in mfk._walk_spans(lines):
            for k in range(lo, min(hi, len(lines))):
                owner_of.setdefault(k, owner)
        read_with = {k: pattern
                     for k, _, pattern, read, _ in mfk._outside_reading(lines, stored, every)
                     if read}
        for k, line in enumerate(lines):
            owner = owner_of.get(k)
            if owner not in mfk._GUARD_OWNERS:
                outside += bool(k in read_with and mfk._guard_tests(line, read_with[k]))
                continue
            if not mfk._guard_tests(line, every):
                continue
            checked += 1
            own = mfk._arg_test(params.get(owner, set()) | stored)
            if mfk._sole_test(line, every) != mfk._sole_test(line, own):
                disagree.append((klass, k + 1, line.strip()))
    assert (checked, outside) == (265, 7), (
        f"the census counts {checked} guard lines with the class-wide pattern and {outside} with "
        f"the walk's own; only the first half is what this test compares two readings of")
    assert checked + outside == mfk.GUARD_SHAPES["guards"], (
        f"this walks the same lines `guard_shapes` counts as guards; it saw {checked + outside}")
    assert not disagree, disagree[:5]


def test_show_dialog_is_an_entry_point_only_at_the_interfaces_own_signature():
    """#164's gate, planted in both directions, which is the acceptance criterion.

    `PlugInFilterRunner:61-63` calls `showDialog` behind `instanceof ExtendedPlugInFilter`, so the
    name alone earns nothing. Both snippets declare `showDialog` and call it from `run` under one
    argument each; the only difference is the **signature**, and it has to be the whole difference —
    a gate that fired on the class declaration would say nothing about the second snippet, which
    has no class declaration at all, and a gate that fired on nothing would leave the first one
    structural. That was the state of this file for two tickets.
    """
    def plugin():                                   # a plain PlugIn: showDialog() is a helper
        return ["public void run(String arg) {",
                "    if (arg.equals(\"options\"))",
                "        showDialog();",
                "    body();",
                "}",
                "boolean showDialog() {",
                "    ticked();",
                "    return true;",
                "}",
                "void ticked() {", "}",
                "void body() {", "}"]

    def epif():                                     # the interface's own signature, verbatim
        return ["public int setup(String arg, ImagePlus imp) {",
                "    return flags;",
                "}",
                "public int showDialog(ImagePlus imp, String command, PlugInFilterRunner pfr) {",
                "    ticked();",
                "    return flags;",
                "}",
                "void ticked() {", "}"]

    assert mfk.entry_methods(plugin()) == frozenset({"run"})
    per_arg, structural = mfk.arg_reach(plugin())
    assert structural == {"run", "body"}, "a guarded helper is not reached by every row"
    assert per_arg["equals:options"] == {"showDialog", "ticked"}
    assert mfk._method_basis("options", "ticked", per_arg, structural) == "arg"
    assert mfk._method_basis("other", "ticked", per_arg, structural) == "", (
        "the row whose argument fails the guard must be dropped, which is the whole of #164")

    assert mfk.entry_methods(epif()) == frozenset({"setup", "showDialog"})
    per_arg, structural = mfk.arg_reach(epif())
    assert structural == {"setup", "showDialog", "ticked"}, (
        "an ExtendedPlugInFilter's showDialog is called unconditionally and must stay structural")
    assert mfk._method_basis("anything", "ticked", per_arg, structural) == "structural"


def test_setup_is_an_entry_point_only_for_a_plug_in_filter():
    """The same collision on a second name, which a per-class `ExtendedPlugInFilter` check misses.

    `PlugInFilterRunner:48` calls `setup(arg, imp)` on a `PlugInFilter`. `ij.plugin.Clipboard`
    implements `PlugIn` and declares `setup()` as a private helper, and five more row-backing
    classes do the same — 6 classes over 13 rows, `ij.plugin.frame.ThresholdAdjuster` among them,
    and it is the row that moved. So the fix is one rule about signatures rather than one exception
    for `showDialog`, and this is the case that says why.
    """
    lines = ["public void run(String arg) {",
             "    if (arg.equals(\"copy\"))",
             "        setup();",
             "}",
             "void setup() {",
             "    helper();",
             "}",
             "void helper() {", "}"]
    assert mfk.entry_methods(lines) == frozenset({"run"}), "setup() takes no String, ImagePlus"
    per_arg, structural = mfk.arg_reach(lines)
    assert structural == {"run"}
    assert per_arg["equals:copy"] == {"setup", "helper"}

    real = mfk.TREE / "plugin" / "Clipboard.java"
    if real.exists():
        source = real.read_text(encoding="utf-8", errors="replace").splitlines()
        assert mfk.entry_methods(source) == frozenset({"run"}), (
            "ij.plugin.Clipboard implements PlugIn, not PlugInFilter, so its setup() is a helper")


def test_a_declaration_calls_nothing_and_a_one_line_body_still_calls():
    """[#190](https://github.com/aseeber/PyFiji/issues/190)'s predicate, fired in both directions.

    `_SELF_CALL` cannot tell a call from a declaration — in `showDialog();` and in
    `public void showDialog() {` alike the name is preceded by a space rather than a dot. The
    predicate that separates them is `_signature`, and the reason it is safe is a fact about Java
    rather than a heuristic: a method signature cannot contain a call, and `_signature` demands the
    line *end* in `{` and hold no `;`.

    The third case is the residue and it is asserted rather than described: a one-line body is not
    a `_signature` match, so it keeps both of its edges — the real call, and its own name read as
    a call to itself. `tools/mechanism_reach.py` counts 258 such declarations in the tree with 62
    calling out, and none of them reaches a fork site.
    """
    assert mfk._self_calls("        showDialog();") == {"showDialog"}
    assert mfk._self_calls("    public void showDialog() {") == set()
    assert mfk._self_calls("    void showDialog(ImagePlus imp, String cmd) {") == set()
    # the residue: `f` is the declaration and `g` the call, and only the second is a real edge
    assert mfk._self_calls("    void f() { g(); }") == {"f", "g"}
    # a dotted call is somebody else's method and was never in scope
    assert mfk._self_calls("        ed.open(dir, name);") == set()


def test_every_declaration_edge_in_the_tree_is_the_line_s_own_name():
    """The shape claim behind `_self_calls`: 537 edges over 29 classes, all one mistake.

    The fix is one predicate rather than a list of exceptions **because the defect has exactly one
    shape** — and that is a measurement, not a reading. Over the 155 row-backing classes every
    self-call found on a signature line is the name that line declares; not one is some other
    method's name appearing in a parameter list or a `throws` clause. Were the split otherwise,
    skipping the whole line would be dropping real edges to catch spurious ones.

    The same census over the **whole** tree is what makes a narrower fix — drop only the declared
    name and keep the rest of the line — an *equivalent* mutant rather than a weaker one: 7477
    signature lines, none holding a second lowercase name. A mutation pass names it as a survivor,
    and it survives because Java says so, so it is recorded here instead of chased.
    """
    if not mfk.TREE.exists():
        pytest.skip("no ij1 source tree; see docs/agents/measuring.md §2")
    klasses = sorted({r["klass"] for r in mfk._read_tsv(mfk.EFFECTS) if r["klass"] != "-"})
    edges = 0
    classes = set()
    foreign = []
    for klass in klasses:
        path = mfk.TREE / (klass[len("ij."):].replace(".", "/") + ".java")
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        names = set(mfk._methods(lines))
        for owner, (lo, hi) in mfk._methods(lines).items():
            for k in range(lo, min(hi, len(lines))):
                found = mfk._signature(lines[k])
                if not found:
                    continue
                spurious = ({m.group("name") for m in mfk._SELF_CALL.finditer(lines[k])}
                            & names) - {owner}
                edges += len(spurious)
                if spurious:
                    classes.add(klass)
                foreign += [(klass, k + 1, n) for n in spurious if n != found.group("name")]
    assert not foreign, f"a signature line holds a name it does not declare: {foreign[:5]}"
    everywhere = [(path.name, k + 1, sorted(other))
                  for path in mfk.TREE.rglob("*.java")
                  for k, line in enumerate(
                      path.read_text(encoding="utf-8", errors="replace").splitlines())
                  for found in [mfk._signature(line)] if found
                  for other in [{m.group("name") for m in mfk._SELF_CALL.finditer(line)}
                                - {found.group("name")}] if other]
    assert not everywhere, (
        f"a signature line outside the row-backing classes holds a second name, so dropping only "
        f"the declared one is no longer equivalent: {everywhere[:5]}")
    # And the closures those edges used to widen, so the price comparison has a baseline that
    # cannot drift: 862 before #190's fix, 812 after it, 786 after #225 took the union span and
    # the terminal `else` together, and **868 since
    # [#226](https://github.com/aseeber/PyFiji/issues/226)** took the constructor seed, over the
    # same 155 classes.
    #
    # **The two halves of #226 move this figure in opposite directions and both are measured
    # here.** With the seed still out, the guard-closing fix takes it 786 -> 781: more lines carry
    # a guard, so fewer edges are free and the structural set *shrinks*. The constructor seed then
    # takes 781 -> 868, because the ctor and everything it reaches join the closure for all 155
    # classes rather than the twelve with no entry method. That the second is +87 while
    # `CTOR_SEED_PRICE` is 0 is the whole point of the ticket: none of the 87 holds a fork site
    # any row can reach, which is what makes the seed sound to take.
    #
    # **#190's counterfactual is still checkable and still right.** Taking the terminal `else`
    # back out, so the per-signature walk is the only change, puts this at 885; restoring the
    # union span alone puts it at 939. Neither restoration alone reproduces the 945 both together
    # give, which is the same masking shape as `BASIS_COUNTS` one level down in the closure — and
    # it is asserted under the *shipped* seed, so all four figures are one comparison.
    def summed(**kw):
        return sum(len(mfk.reach(
            (mfk.TREE / (k[len("ij."):].replace(".", "/") + ".java")).read_text(
                encoding="utf-8", errors="replace").splitlines(), **kw).structural)
            for k in klasses
            if (mfk.TREE / (k[len("ij."):].replace(".", "/") + ".java")).exists())

    assert summed() == 868, (
        f"summed |structural| is {summed()}, and the price comparison above rests on 868. "
        f"Re-read `_methods`, `_walk_spans` and `constructor_seed` before repinning it")
    assert summed(closing="entered") == 884, (
        "the pre-#226 guard closing, under the shipped seed: a guard that vanishes on a braced "
        "branch body's second line leaves 16 more methods free across the tree")
    seedless = sum(len(mfk.reach(
        (mfk.TREE / (k[len("ij."):].replace(".", "/") + ".java")).read_text(
            encoding="utf-8", errors="replace").splitlines(), mfk.entry_methods(
                (mfk.TREE / (k[len("ij."):].replace(".", "/") + ".java")).read_text(
                    encoding="utf-8", errors="replace").splitlines())).structural)
        for k in klasses
        if (mfk.TREE / (k[len("ij."):].replace(".", "/") + ".java")).exists())
    assert seedless == 781, (
        f"with the constructor seed out and the guard fix in, this is {seedless} and not 781 — "
        f"the two halves of #226 are separable and this is the half that shrinks the closure")
    was_spans, was_else = mfk._walk_spans, mfk._branch_opener
    union = lambda ls: [(n, lo, hi) for n, (lo, hi) in mfk._methods(ls).items()]  # noqa: E731
    try:
        mfk._branch_opener = lambda line: None
        assert summed() == 885, "#190 priced the per-signature walk alone; taking the terminal "\
                                "`else` back out must land on this exactly, or that price was "\
                                "never checked against anything"
        mfk._walk_spans = union
        assert summed() == 945, "with both defects restored this is the pre-#225 shape"
        mfk._branch_opener = was_else
        assert summed() == 939, "the terminal `else` alone, which #190 never priced"
    finally:
        mfk._walk_spans, mfk._branch_opener = was_spans, was_else
    assert summed() == 868, "the restore, checked rather than assumed"
    assert (edges, len(classes)) == (537, 29), (
        f"the declaration-edge census moved: {edges} edges over {len(classes)} classes. "
        f"It is not a ratchet on the fix -- `_self_calls` already removes all of them -- but on "
        f"the claim that the defect has one shape, which is why the fix is one predicate")


def test_the_pair_that_discriminates_the_declaration_edge():
    """`Compiler` loses the edge and `Concatenator` keeps it, both against the real tree.

    A suppression that removed every edge would pass any one-sided test, so the pair is the whole
    assertion. `ij.plugin.Compiler` declares `run(String arg)` at `:31` and `run()` at `:318`, so
    `_methods` unions them into `:31-322` and `public void showDialog() {` at `:268` falls inside
    it — a declaration read as an unguarded call, which put a site gated by `equals:options` back
    into the structural set. `ij.plugin.Concatenator` calls `showDialog()` for real and unguarded
    at `:46`, so it must keep exactly what `Compiler` loses.
    """
    if not mfk.TREE.exists():
        pytest.skip("no ij1 source tree; see docs/agents/measuring.md §2")
    compiler = (mfk.TREE / "plugin" / "Compiler.java").read_text(
        encoding="utf-8", errors="replace").splitlines()
    _per_arg, structural = mfk.arg_reach(compiler)
    assert "showDialog" not in structural, (
        "Compiler.showDialog is reached only under equals:options")
    assert {"edit", "accept"}.isdisjoint(structural), (
        "the same union span holds two more declarations, and they go with it")
    assert mfk.reach(compiler).per_arg["equals:options"] >= {"showDialog"}, (
        "the site does not vanish -- it moves to the argument that reaches it")

    concat = (mfk.TREE / "plugin" / "Concatenator.java").read_text(
        encoding="utf-8", errors="replace").splitlines()
    assert "showDialog" in mfk.arg_reach(concat)[1], (
        "Concatenator.run(String) calls showDialog() unguarded at :46, so it is genuinely "
        "structural and a fix that took this too would be narrowing, which hides a fork")


def test_the_two_defects_that_masked_each_other_are_both_gone_and_either_alone_brings_it_back():
    """`OVERLAP` is 1, and the two defects that kept it at 2 are asserted by restoring them.

    This is the test [#225](https://github.com/aseeber/PyFiji/issues/225) said should stop passing
    for the right reason, and the right reason is that its subject has been fixed. What it
    asserted before was the *shape* of the masking against a planted class; what it asserts now is
    the property whose loss would resurrect it, which needs the pair put back one at a time —
    `_walk_spans` and `_branch_opener` are named functions rather than inlined so that it can be.

    `ij.plugin.filter.Printer.print` is genuinely called both ways and stays. `Compiler.open` was
    reached without a guard twice over: the terminal `else` of the argument chain (`run:36` falls
    to `compileAndRun`, which calls `open` at `:52`) and the overload collapse (`edit()`'s body sat
    inside `run`'s union span and calls `open` at `:45`). Restoring either alone puts the site back
    in `structural`, which is why removing either alone moved nothing and why a programme pricing a
    defect by what its removal moves would have discharged both. `CONTEXT.md`'s
    hundred-and-forty-fourth caution, asserted rather than recounted.
    """
    helper = ["void helper() {", "    new OpenDialog(msg, dir, name);", "}"]
    chain = ["public void run(String arg) {",
             "    if (arg.equals(\"edit\"))",
             "        edit();",
             "    else",
             "        helper();",
             "}"]
    swallowed = ["void edit() {", "    helper();", "}"]
    # A second `run`, so the two occurrences have a body between them and `_methods` unions the
    # three into one span. It calls nothing the site is behind: this fixture is about the *span*,
    # and a tail that reached `helper` itself would make the answer true for the wrong reason —
    # which is what the pre-#225 version of this test did, harmlessly, while both were broken.
    tail = ["public void run() {", "    other();", "}", "void other() {", "}"]
    both = chain + swallowed + helper + tail

    per_arg, structural = mfk.arg_reach(both)
    assert "helper" not in structural, "the answer #225 landed, and it is the true one"
    assert per_arg["equals:edit"] >= {"edit", "helper"}, "reached through the guarded branch"
    assert per_arg[mfk._NEGATION + "equals:edit"] >= {"helper"}, (
        "and through the terminal `else`, whose guard is the negation of the chain above it")

    was_spans, was_else = mfk._walk_spans, mfk._branch_opener
    try:
        mfk._walk_spans = lambda ls: [(n, lo, hi) for n, (lo, hi) in mfk._methods(ls).items()]
        assert "helper" in mfk.arg_reach(both)[1], (
            "put the overload collapse back and `edit()`'s body is walked as `run`'s, unguarded, "
            "so the site is structural again however well the terminal `else` is read")
        mfk._walk_spans = was_spans
        mfk._branch_opener = lambda line: None
        assert "helper" in mfk.arg_reach(both)[1], (
            "put the terminal `else` back to being ungated and the site is structural again "
            "however narrowly the spans are walked -- the other half of the same masking")
    finally:
        mfk._walk_spans, mfk._branch_opener = was_spans, was_else
    assert "helper" not in mfk.arg_reach(both)[1], "the restore, checked rather than assumed"


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_compiler_site_is_the_real_specimen_and_the_overlap_clause_fires():
    """The planted pair above, read off the tree it was found in, and the clause that pins it.

    `check()`'s `OVERLAP` clause had no fault-planting test before #225 — one of the twelve
    `tools/check_clauses.py` records against this module — which is worth saying plainly: the
    number this ticket's whole finding is about was asserted by a clause nothing could tell from
    being deleted.
    """
    compiler = (mfk.TREE / "plugin" / "Compiler.java").read_text(
        encoding="utf-8", errors="replace").splitlines()
    r = mfk.reach(compiler)
    assert "open" not in r.structural, "reached under two guards, neither of them nothing"
    assert r.per_arg["equals:edit"] >= {"edit", "open"}
    assert r.per_arg[mfk._NEGATION + "equals:edit||equals:options"] >= {"compileAndRun", "open"}
    assert mfk._basis("edit", "open", 219, r) == "arg"
    assert mfk._basis("options", "open", 219, r) == "", (
        "`options` is spent by the chain, so the terminal `else` refuses it and the row does not "
        "reach the dialog at all")
    # 2/1/1 until [#226](https://github.com/aseeber/PyFiji/issues/226), which is the one commit
    # where this dict growing is not the defect its own docstring warns about. The eight arrivals
    # are `ij.plugin.filter.Analyzer.resetCounter`, called from `setup:104` under
    # `} else if (arg.equals("clear")) {` and from `reset:305` under nothing. The guarded call is
    # the new reading — `:102`'s braceless `if (IJ.macroRunning())` used to close the branch guard,
    # so `:104` read as free and the method was structural *only*. Both readings are true, so
    # `structural` still wins in `_basis` and the asset is byte-identical.
    assert mfk.structural_overlap()[:3] == (10, 3, 2)
    both = {(k, m) for k, m, _ in [("ij.plugin.filter.Printer", "print", 73),
                                   ("ij.plugin.filter.Analyzer", "resetCounter", 943),
                                   ("ij.plugin.filter.Analyzer", "resetCounter", 946)]}
    assert len(both) == 2, "two classes, and the second one is what #226 added"

    original = dict(mfk.OVERLAP)
    try:
        mfk.OVERLAP = original | {"attributions": original["attributions"] + 2}
        assert mfk.check(argv_quiet=True) == 1
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            mfk.check()
        assert "OVERLAP pins" in printed.getvalue()
    finally:
        mfk.OVERLAP = original
    assert mfk.check(argv_quiet=True) == 0


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_two_populations_the_pair_acts_on_are_derived_and_their_clauses_fire():
    """`TERMINAL_ELSE` and `SPAN_UNION`: #225's acceptance asked for readings, not lists.

    The negation is the one guard in this file that **takes reach away**, so a region nobody has
    ruled on is the single shape here that can hide a fork rather than invent one. `SPAN_UNION` is
    the other direction — the road back, priced the way #191 prices the constructor seed, so that
    the day the tree stops declaring a method between two overloads the check says the union
    would now be free instead of a comment going on saying it is not.
    """
    regions = mfk.terminal_else_regions()
    assert {"regions": len(regions),
            "calling_out": sum(1 for r in regions if r.calls),
            "classes": len({r.klass for r in regions})} == mfk.TERMINAL_ELSE == {
        "regions": 12, "calling_out": 5, "classes": 11}
    named = {f"{r.klass}.{r.method}:{r.at}": r.negates for r in regions}
    assert named["ij.plugin.Compiler.run:36"] == "not:equals:edit||equals:options"
    # `calling_out` was 4 until [#226](https://github.com/aseeber/PyFiji/issues/226) fixed the
    # depth a guard closes at. `Transformer.run:56` is a braced `} else {` whose call is on the
    # body's SECOND line, so the region used to end before reaching it and the census reported a
    # region that calls nothing. The region count did not move with it, which is what says no new
    # negation was invented — only that an existing one now covers the lines it always governed.
    calls = {f"{r.klass}.{r.method}:{r.at}": r.calls for r in regions}
    assert calls["ij.plugin.filter.Transformer.run:56"] == ("rotateOverlay",), (
        "`:58`'s rotateOverlay(-90) is inside the `else` of `:47`'s `arg.equals(\"right\")`, so "
        "under `:44`'s `right || left` it belongs to `Rotate 90 Degrees Left` and to no other row")
    assert named["ij.plugin.filter.Filler.setup:52"] == (
        "not:equals:clear||equals:draw||equals:label||equals:outside"), (
        "`fill` is missing from this on purpose: `:49` tests it behind two non-argument "
        "conjuncts, so `_sole_test` refuses the link and the `else` goes on admitting it")
    assert mfk.span_union_price() == mfk.SPAN_UNION == {
        "swallowings": 544, "methods": 376, "classes": 28, "lines": 11814}

    for name, key, bump in (("TERMINAL_ELSE", "regions", 1), ("SPAN_UNION", "methods", 1)):
        original = dict(getattr(mfk, name))
        try:
            setattr(mfk, name, original | {key: original[key] + bump})
            assert mfk.check(argv_quiet=True) == 1
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                mfk.check()
            assert f"{name} pins" in printed.getvalue()
        finally:
            setattr(mfk, name, original)
    assert mfk.check(argv_quiet=True) == 0


def test_the_negation_is_a_guard_shape_and_admits_the_complement():
    """`_NEGATION` round-trips through `_admits`, and it is the one guard whose sense is ALL.

    De Morgan is the whole argument for it being a prefix rather than a second combinator, so it
    is asserted rather than asserted-about: `not(a || b)` must be `!a && !b` for every argument,
    and the empty literal — which is how ij1 spells *no argument* — must not be a special case.
    """
    guard = mfk._NEGATION + "equals:edit" + mfk._ALTERNATIVE + "equals:options"
    assert not mfk._admits(guard, "edit") and not mfk._admits(guard, "options")
    assert mfk._admits(guard, "") and mfk._admits(guard, "editor") and mfk._admits(guard, "x")
    for arg in ("", "edit", "options", "editor", "opt", "x"):
        assert mfk._admits(guard, arg) is not mfk._admits(guard[len(mfk._NEGATION):], arg)
    # no un-negated guard can be read as one: a guard always begins with a test kind
    assert not mfk._ALTERNATIVE.join(("equals:not", "startsWith:not:")).startswith(mfk._NEGATION)
    assert mfk._admits("equals:not:x", "not:x"), "a literal may hold the prefix; a head may not"


def test_a_chain_link_that_tests_more_than_the_argument_is_not_spent():
    """Both directions of `_sole_test`, planted, because this is the reading that can narrow.

    The first is the one #225 was told to watch for and the one its own first draft got wrong:
    a guard read as a chain link when it tests something else as well puts a literal into the
    negation that the `else` does not in fact exclude, and the row loses a site ij1 gives it.
    The second is the ordinary case, and without it the refusal could be a refusal of everything.
    """
    def chain(link):
        return ["public void run(String arg) {",
                "    if (arg.equals(\"a\"))",
                "        onlyA();",
                f"    else if ({link})",
                "        maybeB();",
                "    else",
                "        rest();",
                "}",
                "void onlyA() {", "}", "void maybeB() {", "}", "void rest() {", "}"]

    loose = mfk.arg_reach(chain("ready && arg.equals(\"b\")"))[0]
    assert "rest" in loose[mfk._NEGATION + "equals:a"], (
        "the link is refused, so the `else` negates `a` alone and still admits `b`")
    assert not any(mfk._NEGATION + "equals:a||equals:b" == g for g in loose), (
        "spending a link whose condition has a second conjunct drops `b` from a branch it "
        "reaches whenever that conjunct is false")
    assert mfk._admits(mfk._NEGATION + "equals:a", "b")

    tight = mfk.arg_reach(chain("arg.equals(\"b\") || arg.equals(\"c\")"))[0]
    assert "rest" in tight[mfk._NEGATION + "equals:a||equals:b||equals:c"], (
        "a link that is nothing but argument tests is spent, however many literals it holds")
    assert not mfk._admits(mfk._NEGATION + "equals:a||equals:b||equals:c", "c")


def test_the_signature_gate_agrees_with_the_interface_over_the_whole_tree():
    """The proxy stays checked: `implements ExtendedPlugInFilter` and the signature must agree.

    #164 chose the signature on soundness and cost — per method, no tree-wide `extends` closure, and
    a closure that missed a link would *narrow* reach, which is the direction that lets a fork hide.
    It is a defensible choice only while the two answers coincide, and they did on all 155
    row-backing classes when it was made. This is what says so next time.
    """
    if not mfk.TREE.exists():
        pytest.skip("no ij1 source tree; see docs/agents/measuring.md §2")
    # `interface` as well as `class`, because `ExtendedPlugInFilter extends PlugInFilter` is the
    # hop that makes an EPIF a PlugInFilter — and a walk that stopped at `class` would answer
    # `False` for every `setup` in the tree, which is a green-looking test asserting nothing.
    declaration = re.compile(
        r"^[ \t]*(?:public\s+|final\s+|abstract\s+)*(?:class|interface)\s+(?P<name>\w+)"
        r"(?:\s*<[^>]*>)?"
        r"(?:\s+extends\s+(?P<ext>[\w.]+(?:\s*<[^>]*>)?))?"
        r"(?:\s+implements\s+(?P<impl>[\w.,<>\s]+?))?\s*\{")
    supers: dict[str, list[str]] = {}
    for path in mfk.TREE.rglob("*.java"):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            found = declaration.match(line)
            if found and found.group("name") == path.stem:
                ext, impl = found.group("ext"), found.group("impl") or ""
                supers[path.stem] = [n.split("<")[0].split(".")[-1].strip()
                                     for n in ([ext] if ext else []) + impl.split(",")
                                     if n and n.strip()]
                break

    def ancestors(name, seen=None):
        # `seen.add` before the `supers` lookup: a supertype whose own file the walk did not match
        # is still a supertype. Guarding the add on membership is what made the first draft of this
        # test answer `PlugInFilter not in ancestors(AVI_Writer)` and fail on a true reading.
        seen = set() if seen is None else seen
        if name in seen:
            return seen
        seen.add(name)
        for parent in supers.get(name, ()):
            ancestors(parent, seen)
        return seen

    checked = 0
    for klass in sorted({r["klass"] for r in mfk.load() if r["klass"] != "-"}):
        path = mfk.TREE / (klass[len("ij."):].replace(".", "/") + ".java")
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        names = set(mfk._methods(lines))
        entries = mfk.entry_methods(lines)
        inherits = ancestors(klass.rsplit(".", 1)[1])
        for name, interface in (("showDialog", "ExtendedPlugInFilter"), ("setup", "PlugInFilter")):
            if name not in names:
                continue
            checked += 1
            assert (name in entries) == (interface in inherits), (
                f"{klass}.{name}: the signature says entry-point={name in entries} and "
                f"`implements {interface}` says {interface in inherits} — one of the two readings "
                f"is now wrong, and macro_fork._FRAMEWORK_SIGNATURES rests on them agreeing")
    # Exactly 100 (name, class) pairs today: 61 classes declare `showDialog` and 39 declare `setup`.
    # A floor rather than an equality, because a bumped ij1 adding a class is not a finding — but
    # shrinkage is, since the assertion inside the loop is the whole test and a loop that stops
    # running passes silently. That asymmetry is `SITE_COUNTS`' rule pointed at a population.
    assert checked >= 100, f"only {checked} (name, class) pairs reached the assertion"


def test_the_arg_gate_reads_the_dispatch_parameters_own_name():
    """The same dispatch chain under two parameter names must produce the same gate.

    `ij.plugin.Commands` spells it `run(String cmd)` (`Commands.java:17`), and a hardcoded
    `arg` finds no gate there at all — the specimen [#157](https://github.com/aseeber/PyFiji/issues/157)
    was filed on. Planted in both spellings, so the assertion is that the *name* does not
    matter rather than that one particular name works.
    """
    def chain(var):
        return [f"public void run(String {var}) {{",
                f"    if ({var}.equals(\"close\"))",
                "        close();",
                f"    else if ({var}.equals(\"save\"))",
                "        save();",
                "}",
                "void close() {", "}",
                "void save() {", "}"]

    assert mfk.arg_reach(chain("cmd")) == mfk.arg_reach(chain("arg"))
    per_arg, structural = mfk.arg_reach(chain("cmd"))
    assert structural == {"run"}
    assert per_arg == {"equals:close": {"close"}, "equals:save": {"save"}}


def test_the_dispatch_name_follows_the_string_field_the_parameter_is_stored_in():
    """The `ImageMath` shape: taken in `setup`, stored in a field, dispatched in `showDialog`.

    Reading only the scanned method's own signature would drop this gate and widen nineteen
    rows — the opposite of the direction #157 exists to close, and the reason the fix is two
    rules rather than one.
    """
    lines = [
        "public class X implements ExtendedPlugInFilter {",
        "    private String arg;",
        "    public int setup(String arg, ImagePlus imp) {",
        "        this.arg = arg;",
        "        return flags;",
        "    }",
        "    public int showDialog(ImagePlus imp, String command, PlugInFilterRunner pfr) {",
        "        if (arg.equals(\"add\"))",
        "            getValue();",
        "        else if (arg.equals(\"and\"))",
        "            getBinaryValue();",
        "        return DONE;",
        "    }",
        "    void getValue() {",
        "    }",
        "    void getBinaryValue() {",
        "    }",
        "}",
    ]
    params, stored = mfk.dispatch_names(lines)
    assert params == {"setup": {"arg"}}
    assert stored == {"arg"}, "the field the parameter is stored in is a dispatch name too"
    per_arg, structural = mfk.arg_reach(lines)
    assert per_arg["equals:add"] == {"getValue"}
    assert per_arg["equals:and"] == {"getBinaryValue"}
    assert "getValue" not in structural


def test_a_local_of_the_same_shape_is_not_a_dispatch_name():
    """A spurious gate *narrows* reach, which is the direction that can hide a fork.

    So the stored-in rule requires a `String` **field** declared at class level. `String path =
    arg;` inside a method body is a local and must not become a gate for the whole class.
    """
    lines = [
        "public class X implements PlugIn {",
        "    public void run(String arg) {",
        "        String path = arg;",
        "        common();",
        "    }",
        "    void common() {",
        "    }",
        "}",
    ]
    params, stored = mfk.dispatch_names(lines)
    assert params == {"run": {"arg"}}
    assert stored == set()


def test_show_dialogs_string_parameter_is_the_command_label_and_never_the_argument():
    """`PlugInFilterRunner` keeps `command` and `arg` as two constructor parameters (`:44-46`)
    and hands `showDialog` the **label** (`:63`), so a gate read off it would test a menu label
    against the `arg` column and admit nothing at all. `showDialog` stays an entry point and
    contributes no dispatch name.
    """
    lines = [
        "public int showDialog(ImagePlus imp, String command, PlugInFilterRunner pfr) {",
        "    if (command.equals(\"Smooth\"))",
        "        smooth();",
        "    return flags;",
        "}",
        "void smooth() {",
        "}",
    ]
    params, stored = mfk.dispatch_names(lines)
    assert (params, stored) == ({}, set())
    per_arg, structural = mfk.arg_reach(lines)
    assert per_arg == {}
    assert structural == {"showDialog", "smooth"}


def test_two_entry_methods_with_different_parameter_names_both_gate():
    """The acceptance criterion's awkward case, and ij1 has it.

    `ij.plugin.ImageCalculator` declares both `run(String arg)` and `run(String operation)`, so
    one name per class is not enough — and a class can take the argument in `run` and in
    `setup` under two spellings.
    """
    lines = [
        "public void run(String cmd) {",
        "    if (cmd.equals(\"a\"))",
        "        only_a();",
        "}",
        "public int setup(String arg, ImagePlus imp) {",
        "    if (arg.equals(\"b\"))",
        "        only_b();",
        "    return 0;",
        "}",
        "void only_a() {",
        "}",
        "void only_b() {",
        "}",
    ]
    params, _ = mfk.dispatch_names(lines)
    assert params == {"run": {"cmd"}, "setup": {"arg"}}
    per_arg, structural = mfk.arg_reach(lines)
    assert per_arg == {"equals:a": {"only_a"}, "equals:b": {"only_b"}}
    assert structural == {"run", "setup"}


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_commands_is_gated_against_the_real_tree():
    """#157's specimen read off ij1 rather than planted, which is the assertion that counts.

    Before the fix `arg_reach` returned **eight** structural methods and an **empty** per-arg
    map for this class — the whole of it reached by all ten of its rows. `closeAll` is the one
    of the eight that holds a fork site, which is why the asset moved on ten rows and one site.
    """
    lines = (mfk.TREE / "plugin" / "Commands.java").read_text(encoding="utf-8").splitlines()
    per_arg, structural = mfk.arg_reach(lines)
    assert structural == {"run"}, (
        "run() is the only method no argument gates; the other eight are each in one branch")
    assert per_arg["equals:close-all"] == {"closeAll"}
    assert mfk._method_basis("close-all", "closeAll", per_arg, structural) == "arg"
    assert mfk._method_basis("save", "closeAll", per_arg, structural) == "", (
        "the other nine rows must be dropped from closeAll's site, not called class-level")


def test_the_first_string_parameter_is_the_only_one_that_can_be_the_argument():
    """`_first_string_param`, per shape ij1 actually writes. Each line is a survived mutant.

    33 classes declare `run(ImageProcessor ip)` and one declares `showDialog(String[] versions)`;
    accepting the first parameter whatever its type, or the last instead of the first, changes no
    committed cell today and would the moment ij1 grew one call.
    """
    assert mfk._first_string_param("String arg") == "arg"
    assert mfk._first_string_param("String cmd, ImagePlus imp") == "cmd"
    assert mfk._first_string_param("final String arg") == "arg", "final says nothing about type"
    assert mfk._first_string_param("ImageProcessor ip") is None
    assert mfk._first_string_param("String[] versions") is None
    assert mfk._first_string_param("ImagePlus... args") is None
    assert mfk._first_string_param("") is None
    assert mfk._first_string_param("ImagePlus imp, String command") is None, (
        "only the first parameter can be the plugin argument, and this one is the label")


def test_show_dialog_contributes_no_dispatch_name_even_when_its_first_parameter_is_a_string():
    """`ij.plugin.Filters3D` declares `showDialog(String name)` (`:51`), so the exclusion of
    `showDialog` from `_DISPATCH_ENTRIES` is not made redundant by the first-parameter rule.

    Planted because the mutation pass put `showDialog` back into `_DISPATCH_ENTRIES` and nothing
    noticed: every `ExtendedPlugInFilter.showDialog` takes `ImagePlus` first, so that form alone
    cannot separate the two rules.
    """
    lines = [
        "public void run(String arg) {",
        "    showDialog(arg);",
        "}",
        "boolean showDialog(String name) {",
        "    if (name.equals(\"only-here\"))",
        "        planted();",
        "    return true;",
        "}",
        "void planted() {",
        "}",
    ]
    params, stored = mfk.dispatch_names(lines)
    assert params == {"run": {"arg"}}, "showDialog's own parameter is not the plugin argument"
    assert stored == set()
    per_arg, structural = mfk.arg_reach(lines)
    assert per_arg == {}, "a gate read off showDialog's parameter would narrow on the wrong name"
    assert "planted" in structural


def test_a_variable_whose_name_merely_ends_in_the_dispatch_name_is_not_a_gate():
    """The `\\b` in `_arg_test`. A spurious gate *narrows* reach, and narrowing hides forks."""
    lines = [
        "public void run(String arg) {",
        "    String myarg = arg + \"x\";",
        "    if (myarg.equals(\"a\"))",
        "        only_a();",
        "    common();",
        "}",
        "void only_a() {",
        "}",
        "void common() {",
        "}",
    ]
    per_arg, structural = mfk.arg_reach(lines)
    assert per_arg == {}, "`myarg` is not `arg`"
    assert structural == {"run", "only_a", "common"}


def test_check_reports_the_basis_counts_moving_and_not_only_the_digest():
    """The clause #157 added, fired at a fault only it can catch.

    The mutation pass deleted this clause and every test stayed green, because the suite asserts
    the same four numbers off the asset directly — which proves the *numbers*, not that `--check`
    would ever say so. `CONTEXT.md`'s hundred-and-fourth caution is about exactly this gap.
    """
    original = dict(mfk.BASIS_COUNTS)
    try:
        mfk.BASIS_COUNTS = original | {"structural": original["structural"] + 1}
        assert mfk.check(argv_quiet=True) == 1
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            mfk.check()
        assert "BASIS_COUNTS pins" in printed.getvalue()
    finally:
        mfk.BASIS_COUNTS = original
    assert mfk.check(argv_quiet=True) == 0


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

    The figures are `mfk.BASIS_COUNTS` rather than literals, because [#157](https://github.com/aseeber/PyFiji/issues/157)
    made `--check` assert the same four numbers: two copies of a count is how the count in prose
    stops matching the count in code, which is `CONTEXT.md`'s hundred-and-first caution.
    `structural` was 585 and `arg` 81 until #157 read the dispatch variable's name off the
    signature; the ten `ij.plugin.Commands` rows that moved are the whole of the difference. It was
    575/82 until #164 read the *entry point* off the signature too, and 58 attributions went away
    entirely rather than changing basis — a site nine `NewPlugin` rows were charged with is now
    charged to one, which is a table that says less and means it. And 504/94 until #179 read the
    guard at a site's **line**: 35 more attributions gone and 8 reclassified `structural` to `arg`,
    which is the movement two rows' worth of verdict change would otherwise have hidden.

    461/102 until [#190](https://github.com/aseeber/PyFiji/issues/190) stopped reading a method
    **declaration** as a call to itself. Two attributions, one class, and **no row changed
    verdict** — so this assertion is the only one in the repo that saw the fix, which is what the
    docstring above means by *counted rather than implied*. The other 535 of the 537 spurious
    edges changed nothing at all, because a spurious edge only shows where it lands on a site.

    And 459/103 until [#225](https://github.com/aseeber/PyFiji/issues/225) gave the terminal
    `else` of a dispatch chain a guard and stopped the walk reading a name's overloads as one
    span. Seven attributions, two classes, one row's verdict — and the two halves are **not**
    symmetric, which is the finding, because the ticket predicted they would be. The `else` alone
    moves five, all `Filler.setup:53`; the collapse alone moves **zero**; together they move
    seven, because the last two are `Compiler.open:219` and it is reached by both.
    """
    rows = mfk.load()
    basis = collections.Counter()
    for row in rows:
        if row["sites"] != "-":
            for part in row["sites"].split("|"):
                basis[part.split(":", 1)[0]] += 1
    assert set(basis) <= set(mfk.BASES)
    assert dict(basis) == mfk.BASIS_COUNTS == {
        "structural": 452, "arg": 105, "class-level": 28, "via": 125}, (
        "a zero in `arg` is how the first draft's closure bug stayed invisible, and 585/81 is "
        "what a dispatch gate hardcoded to the name `arg` produced")
    # `via` is the one basis #164 could not touch, and that is the assertion: a hand-off's own
    # arg-gate is unresolved either way, so a fix to the *entry* set must leave it exactly alone.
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


def test_a_constructor_is_already_a_span_and_is_still_not_an_entry_point():
    """The premise [#191](https://github.com/aseeber/PyFiji/issues/191) was written on, tested.

    The ticket says `_SIGNATURE` *"cannot match one — a constructor has no return type"*. It can:
    the modifier group is optional, so the engine reads `public` as the return type and the class
    name as the method name. What a constructor is not is an **entry point**, and the two are
    separate decisions — which is the distinction the ticket's own costing collapsed.

    The one shape that genuinely is invisible is a constructor with no access modifier, because
    then there is no word in front of the name at all. Both directions are here so a future
    `_SIGNATURE` alternative cannot be added on the strength of the wrong premise.
    """
    assert mfk._signature("    public RoiManager() {").group("name") == "RoiManager"
    assert mfk._signature("    private Foo(int a) {").group("name") == "Foo"
    assert mfk._signature("    protected Foo() throws IOException {").group("name") == "Foo"
    assert mfk._signature("\tRoiManager() {") is None, (
        "a modifier-less constructor is the one shape with no word for the return type to eat")

    lines = [
        "public class Gui extends PlugInFrame {",
        "    public Gui() {",
        "        showWindow();",
        "    }",
        "    void showWindow() {",
        "    }",
        "}",
    ]
    assert "Gui" in mfk._methods(lines), "the constructor is a span"
    assert mfk.entry_methods(lines) == frozenset(), "and it is not an entry point"
    assert mfk._enclosing(lines, 2) == ("Gui", 2), "so `_enclosing` names it already"


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_classes_with_no_framework_entry_method_are_derived_not_listed():
    """#191's first acceptance criterion: a thirteenth is a red check, not a silent omission.

    The query is one line and it is the tool's, so this asserts the shape of what it returns
    rather than a list of names. Two facts the ticket got wrong are asserted the right way round:
    the superclass count is **two** and not one — nine of the twelve extend `PlugInFrame`, three
    extend `PlugInDialog` — and the twelve are the twelve `needs a reading`/`no fork site`/
    `refused` rows rather than a hand-kept table.
    """
    found = mfk.no_entry_classes()
    assert len(found) == mfk.NO_ENTRY["classes"] == 12
    assert all(k.startswith("ij.plugin.frame.") for k in found), sorted(found)
    supers = collections.Counter(found.values())
    assert dict(supers) == {"PlugInFrame": 9, "PlugInDialog": 3}, dict(supers)
    assert len(supers) == mfk.NO_ENTRY["supers"]

    rows = [r for r in mfk.load() if r["klass"] in found]
    assert len(rows) == mfk.NO_ENTRY["rows"] == 12
    assert {r["klass"] for r in rows} == set(found), (
        "each of the twelve backs exactly one row, which is why a fifth basis for them would "
        "carry no per-row information at all")
    with_a_site = {r["klass"] for r in rows if r["sites"] != "-"}
    assert len(with_a_site) == mfk.NO_ENTRY["with_a_site"] == 4
    assert {r["verdict"] for r in rows if r["klass"] in with_a_site} == {"needs a reading"}, (
        "#191's third decision: `needs a reading` is the resting state for these four, and it is "
        "deliberately weaker than the truth, which is that the row reaches no site at all")


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_inherited_run_is_read_from_the_tree_rather_than_asserted():
    """#191's fourth decision: *"`PlugInFrame.run(String arg)` is `{}`"* was a reading of one file.

    Every one of the twelve rows' verdicts rests on it, so it is the output of something now.
    Both superclasses are checked, because the reading is what found that there are two.
    """
    runs = mfk.empty_inherited_runs()
    assert set(runs) == set(mfk.no_entry_classes().values())
    assert runs["PlugInFrame"] == (27, True)
    assert runs["PlugInDialog"] == (29, True)

    body = (mfk.TREE / "plugin/frame/PlugInFrame.java").read_text(
        encoding="utf-8", errors="replace").splitlines()[27:28]
    assert [ln.strip() for ln in body] == ["}"], (
        "the emptiness is one line of source, and this is the line")


def test_the_constructor_seed_is_taken_because_the_closure_resolves_the_literal():
    """#191's first decision, reversed by [#226](https://github.com/aseeber/PyFiji/issues/226).

    `Gui`'s constructor is the framework's unconditional call, so seeding the closure there is
    right in principle. What it used to cost is the closure: `showWindow` calls
    `runCommand("show all")` with a **literal**, and `runCommand` is a second dispatcher with
    `run(String arg)`'s exact shape that `_GUARD_OWNERS` does not hold — so no guard was computed
    inside it and every branch's helper was a free edge. The checkbox in `delete` was then charged
    to a row that clicks a menu item and gets a window.

    The guard model is recursive now: `_dispatch_methods` finds `runCommand`, and the literal at
    the call site gates its branches exactly as the row's argument gates `run`'s. So the seed is
    taken, and this fixture asserts **both** arms — the branch the literal names is reached, the
    one it does not is not, and a call passing a variable still reaches everything.

    `ij.plugin.frame.RoiManager` is this specimen at scale and `ctor_seed_price` is its size.
    """
    lines = [
        "public class Gui extends PlugInFrame {",
        "    public Gui() {",
        "        showWindow();",
        "    }",
        "    void showWindow() {",
        "        runCommand(\"show all\");",
        "    }",
        "    public boolean runCommand(String cmd) {",
        "        if (cmd.equals(\"show all\")) {",
        "            showAll();",
        # Two statements in this branch on purpose: the guard-closing defect bites on a braced
        # branch body's SECOND line, so a one-line body cannot exercise it and the pair below
        # would read as one cause rather than two. `RoiManager.runCommand` is braced like this.
        "        } else if (cmd.equals(\"delete\")) {",
        "            IJ.log(\"deleting\");",
        "            delete();",
        "        }",
        "        return true;",
        "    }",
        "    void showAll() {",
        "    }",
        "    void delete() {",
        "        gd.addCheckbox(\"Delete all\", false);",
        "    }",
        "}",
    ]
    site, showall_site = 20, 18
    r = mfk.reach(lines)
    assert mfk.constructor_seed(lines) == frozenset({"Gui"}), "the seed is the class's own name"
    assert {"Gui", "showWindow", "runCommand", "showAll"} <= r.structural, (
        "the arm the literal names IS reached, which is the half of this that must not be lost: "
        "gating a dispatcher is a narrowing and a narrowing is what hides a fork")
    assert mfk._basis("", "showAll", showall_site, r) == "structural"
    assert "delete" not in r.structural, (
        "and the arm it does not name is not: `runCommand(\"show all\")` cannot reach the "
        "`equals:delete` branch, so the checkbox in `delete` is charged to nobody")
    assert mfk._basis("", "delete", site, r) == "class-level", (
        "`class-level` and not `structural` — the tool declines to claim the row reaches it, "
        "which is the bound this table publishes rather than the claim #191 declined")

    # The pre-#226 reading, restored one flag at a time, so each cause is a fault only its own
    # fix catches. `GUARD_CLOSINGS`' second entry alone puts the false claim straight back.
    stale = mfk.reach(lines, closing="entered")
    assert mfk._basis("", "delete", site, stale) == "structural", (
        "with the guard closing at the depth the line is entered with, `} else if (…) {` loses "
        "its guard on the body's second line and both branches are free edges again")

    # And the other direction for the literal rule: a call passing a **variable** resolves nothing
    # and must keep every edge, because narrowing on an argument nobody can read hides a fork.
    variable = [ln.replace('runCommand("show all");', "runCommand(cmd);")
                if 'runCommand("show all")' in ln else ln for ln in lines]
    variable[4] = "    void showWindow(String cmd) {"
    loose = mfk.reach(variable)
    assert {"showAll", "delete"} <= loose.structural, (
        "no literal at the call site, so no branch can be excluded and both helpers stay reached")


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_price_of_the_constructor_seed_is_pinned_so_the_reason_can_expire():
    """#191 declined a change on a number, so the number is a ratchet — caution 145.

    **14 until [#225](https://github.com/aseeber/PyFiji/issues/225), 11 until
    [#226](https://github.com/aseeber/PyFiji/issues/226), and 0 now**, which is the value #191
    named as the one that would make the seed takeable. The seed is taken; the pin is kept, and it
    now compares the two seed *readings* rather than the shipped one against a counterfactual, so
    it still goes red on the event the argument turns on.

    **The three causes were in series on one path, and that is the finding — the ticket predicted
    they were independent.** `RoiManager()` calls `showWindow:102`, which calls
    `add("Center", scrollPane):132` — `java.awt.Container.add`, not this class's — which reaches
    `addRoi:352`, `updateShowAll:424`, `setOverlay:2026` and `runCommand("show all"):2913`. This
    asserts each cause's contribution separately, because a fix measured only in combination is a
    fix nobody can attribute:

    * the **collision** moves 0 in every one of the four pairs, which by `CONTEXT.md`'s
      hundred-and-forty-fourth caution is a latent cause and not a discharge — two other paths out
      of `showWindow` reach the same place;
    * the **literal** alone takes 6 to 2;
    * the **guard closing** alone takes 6 to 6, and *with* the literal takes 2 to 0, because
      `runCommand`'s branches are braced and the two leftovers arrive through branch bodies that
      read as unguarded.

    That last pair is `ij.plugin.Compiler.open`'s shape one level up: each measures zero without
    the other and neither alone is enough.
    """
    price = mfk.ctor_seed_price()
    assert price == mfk.CTOR_SEED_PRICE == {"attributions": 0, "rows": 0, "classes": 0}
    moved = [r["label"] for r in mfk.load() if r["klass"] == "ij.plugin.frame.RoiManager"]
    assert moved == ["ROI Manager..."], moved

    lines = (mfk.TREE / "plugin/frame/RoiManager.java").read_text(
        encoding="utf-8", errors="replace").splitlines()
    assert mfk.entry_methods(lines) == frozenset(), "no framework signature; the ctor is the path"
    assert mfk.constructor_seed(lines) == frozenset({"RoiManager"})
    holds = {method for entries in mfk.scan_sites().values()
             for klass, _, method in entries if klass == "ij.plugin.frame.RoiManager"}
    handlers = {"delete", "open", "saveOne", "saveMultiple", "multiMeasure", "removePositions"}
    assert handlers <= holds and "runCommand" not in holds

    def ctor_reaches(*, guard: bool, literal: bool, collision: bool) -> set[str]:
        """The fork-site methods the constructor's closure reaches, with each fix on or off."""
        real_dispatch, real_inherited = mfk._dispatch_methods, mfk._inherited_call
        try:
            if not literal:
                mfk._dispatch_methods = lambda ls: {}
            if not collision:
                mfk._inherited_call = lambda n, lit, ov: False
            found = mfk.reach(lines, mfk.constructor_seed(lines),
                              closing="statement" if guard else "entered")
        finally:
            mfk._dispatch_methods, mfk._inherited_call = real_dispatch, real_inherited
        return holds & found.structural

    assert ctor_reaches(guard=True, literal=True, collision=True) == set(), (
        "all three, and the constructor reaches no fork site at all — which is what makes the "
        "seed sound to take and `CTOR_SEED_PRICE` zero")
    assert ctor_reaches(guard=False, literal=False, collision=False) == handlers, (
        "none of the three, which is the pre-#226 reading and #225's committed 6")
    assert ctor_reaches(guard=False, literal=False, collision=True) == handlers, (
        "the collision alone moves NOTHING, exactly as the ticket predicted — two other paths "
        "out of `showWindow` reach `runCommand`, so its zero is a latent cause and not a "
        "discharge (caution 144)")
    assert ctor_reaches(guard=True, literal=False, collision=True) == handlers, (
        "and the guard closing alone moves nothing either: without the recursive guard there is "
        "no branch inside `runCommand` for a tighter guard to gate")
    assert ctor_reaches(guard=False, literal=True, collision=True) == {"saveOne", "saveMultiple"}, (
        "the literal alone takes 6 to 2 and NOT to the 0 the ticket predicted: the two that "
        "survive arrive through `runCommand(String cmd, String name)`'s braced `save` branch, "
        "which the pre-#226 guard closing reads as unguarded")
    assert ctor_reaches(guard=True, literal=True, collision=False) == set(), (
        "and the collision is not needed for the zero, which is why it is taken on its own "
        "evidence — a sound oracle over a pinned population — rather than on this number")


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_a_thirteenth_class_with_no_entry_method():
    """#191's clause, fired at a fault only it catches — `docs/agents/testing-instruments.md`.

    A clause whose only witness is the exit code cannot be told from deletion, and
    `tools/check_clauses.py --tool macro_fork` is what says so. The green side is
    `test_macro_fork_check_is_clean`; this side plants the fault and reads the complaint.
    """
    original = dict(mfk.NO_ENTRY)
    try:
        mfk.NO_ENTRY = original | {"classes": original["classes"] + 1}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            assert mfk.check() == 1
        assert "NO_ENTRY pins" in printed.getvalue()
    finally:
        mfk.NO_ENTRY = original


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_an_inherited_run_that_has_stopped_being_empty():
    """The clause that guards the reading twelve verdicts rest on, fired.

    Planted by making the reading itself answer differently, because no pin can plant this one:
    the fault it exists for is a bumped ij1 tree giving `PlugInFrame.run` a body.
    """
    original = mfk.empty_inherited_runs
    try:
        mfk.empty_inherited_runs = lambda *a, **k: {"PlugInFrame": (27, False)}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            assert mfk.check() == 1
        assert "its body is not empty" in printed.getvalue()
    finally:
        mfk.empty_inherited_runs = original


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_the_constructor_seeds_price_reaching_zero():
    """The pin, fired in the direction that matters — caution 145.

    **The interesting direction inverted with [#226](https://github.com/aseeber/PyFiji/issues/226).**
    While the seed was out, the signal worth catching was the price falling to *zero*, because that
    is what made the seed takeable. It fell, the seed was taken, and the signal worth catching is
    now the price coming back **up**: the shipped reading charges a row for whatever the
    constructor reaches, so a non-zero price is the tool claiming a click runs code it does not.
    Planted that way round on purpose, and this is the same clause pointed the other way rather
    than a new one.
    """
    original = dict(mfk.CTOR_SEED_PRICE)
    try:
        mfk.CTOR_SEED_PRICE = {"attributions": 3, "rows": 1, "classes": 1}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            assert mfk.check() == 1
        assert "CTOR_SEED_PRICE pins" in printed.getvalue()
    finally:
        mfk.CTOR_SEED_PRICE = original


def test_the_superclass_reading_is_the_files_own_class_and_not_the_first_extends():
    """#191's mutation survivor, planted: an outer class that extends nothing.

    Dropping the `name == the file's stem` check survives the whole suite against this tree,
    because every class the reading runs on declares an `extends` of its own and Java puts the
    outer declaration first. The case it would get wrong is here instead of being hoped about.
    """
    lines = [
        "public class Outer implements PlugIn {",
        "    class Inner extends PlugInFrame {",
        "    }",
        "}",
    ]
    assert mfk._superclass(lines, "Outer") == "", (
        "an outer class that extends nothing must not answer with its inner class's superclass")
    assert mfk._superclass(lines, "Inner") == "PlugInFrame"
    assert mfk._superclass(["public class Roi extends ij.gui.Shape {"], "Roi") == "Shape", (
        "a qualified superclass comes back as its simple name")


def test_the_empty_body_reading_answers_false_when_there_is_a_body():
    """#191's other mutation survivor: `return True` passed every test in the module.

    No superclass in this tree has a non-empty `run(String)`, so the reading's `False` answer has
    no witness in the real tree at all and one is planted. The off-by-one is asserted from the
    other side: the span's last line is the closing brace and must not count as a statement.
    """
    empty = ["void run(String arg) {", "}"]
    assert mfk._method_spans(empty)[0] == ("run", "String arg", 1, 2)
    assert mfk._empty_body(empty, 1, 2) is True

    blank = ["void run(String arg) {", "   ", "\t", "}"]
    assert mfk._empty_body(blank, 1, 4) is True, "whitespace is not a statement"

    full = ["void run(String arg) {", "    IJ.log(arg);", "}"]
    assert mfk._empty_body(full, 1, 3) is False


# --------------------------- 4. the limit that was two limits (#212)
#: A class that takes the row's argument in `setup`, stores it in a field, and dispatches on the
#: field in a method the framework calls unconditionally but whose guards this file does not own.
#: `ij.plugin.filter.ImageMath` is this shape and holds twelve of the tree's dispatch tests there.
#: Both bases a non-owner method can carry are here, because the narrowing lands on each
#: differently: `prepare` is reached from `setup` with no test between, so it is `structural`;
#: `dialogItemChanged` is called by the framework and by nothing in the class, so it is
#: `class-level` — which is what `ij.plugin.filter.ImageMath`'s own is.
_STORED_FIELD_DISPATCH = [
    "public class Planted implements ExtendedPlugInFilter {",              # 1
    "    private String arg;",                                             # 2
    "    public int setup(String arg, ImagePlus imp) {",                   # 3
    "        this.arg = arg;",                                             # 4
    "        prepare();",                                                  # 5
    "        return flags;",                                               # 6
    "    }",                                                               # 7
    "    private void prepare() {",                                        # 8
    '        if (arg.equals("add")) {',                                    # 9
    '            gd.addCheckbox("only add", true);',                       # 10 <- guarded by add
    '        } else if (arg.equals("mul")) {',                             # 11
    '            gd.addCheckbox("only mul", true);',                       # 12 <- guarded by mul
    "        }",                                                           # 13
    '        gd.addCheckbox("always", true);',                             # 14 <- gated by nothing
    "    }",                                                               # 15
    "    public boolean dialogItemChanged(GenericDialog gd, AWTEvent e) {",  # 16
    '        if (arg.equals("gamma"))',                                    # 17
    '            gd.addCheckbox("only gamma", true);',                     # 18 <- guarded by gamma
    "        return true;",                                                # 19
    "    }",                                                               # 20
    "}",                                                                   # 21
]


def test_a_fork_site_in_a_guarded_branch_of_a_non_owner_method_belongs_to_that_branch():
    """#212, planted, in **both** directions — which is the acceptance criterion, because this
    change narrows and a narrowing that is wrong hides a fork rather than inventing one.

    Neither `prepare` nor `dialogItemChanged` is in `_GUARD_OWNERS` and neither becomes one: that
    set decides the **call graph**, where a name the framework does not call must not have its
    edges split. What #212 widened is the statement walk, and what it reads there is the
    **field** — `setup` stored the argument at `:4`, and a field is one variable in every method
    of the class, so there is no call site to resolve and nothing to get wrong.
    """
    r = mfk.reach(_STORED_FIELD_DISPATCH)
    assert mfk.dispatch_names(_STORED_FIELD_DISPATCH) == ({"setup": {"arg"}}, {"arg"})
    assert r.guard_at == {9: "equals:add", 10: "equals:add",
                          11: "equals:mul", 12: "equals:mul", 13: "equals:mul",
                          17: "equals:gamma", 18: "equals:gamma"}, (
        "the guard covers its own branch and stops at the brace that closes it, exactly as it "
        "does inside a guard owner")
    # `:13` is that closing brace and it joined this dict in
    # [#226](https://github.com/aseeber/PyFiji/issues/226). A plain `if`'s closing brace has always
    # carried its guard — the walk clears the guard *after* yielding the line — and `} else if`
    # now does too, which is the consistency the fix buys.
    #
    # **This fixture does not exercise the live end of that defect and it is worth saying so.**
    # `mul`'s branch body is one line, and the guard used to vanish on a braced body's *second*
    # line, so the only cell #226 moved here is a `}` no site can sit on. The live end is planted
    # in `test_a_braced_branch_keeps_its_guard_past_the_first_statement`.
    stale = mfk.reach(_STORED_FIELD_DISPATCH, closing="entered")
    assert set(stale.guard_at) == set(r.guard_at) - {13}, (
        "one line of difference, and it is the closing brace")

    # The narrowing direction, on both bases: a row the guard refuses no longer reaches the
    # statement, even though it reaches the method.
    assert mfk._basis("mul", "prepare", 10, r) == ""
    assert mfk._basis("add", "prepare", 12, r) == ""
    assert mfk._basis("add", "dialogItemChanged", 18, r) == ""
    # …and the direction that says the change has not simply deleted the region: a row the guard
    # ADMITS still reaches it, on the stronger `arg` basis where the method was `structural`, and
    # on the unchanged `class-level` where the method was only ever a bound.
    assert mfk._basis("add", "prepare", 10, r) == "arg"
    assert mfk._basis("mul", "prepare", 12, r) == "arg"
    assert mfk._basis("gamma", "dialogItemChanged", 18, r) == "class-level"
    for arg in ("add", "mul", "gamma"):
        assert mfk._basis(arg, "prepare", 14, r) == "structural", (
            "a statement no test on the argument gates is still reached by every row the class "
            "backs — the widening half must survive the narrowing one")

    # And the call graph is untouched, which is the whole reason `_GUARD_OWNERS` still exists.
    was = mfk.reach(_STORED_FIELD_DISPATCH, outside="none")
    assert (r.structural, r.per_arg) == (was.structural, was.per_arg)
    assert "prepare" in r.structural and "dialogItemChanged" not in r.structural


def test_the_pre_212_reading_puts_the_hole_back():
    """`OUTSIDE_READINGS` keeps the old reading so a test can restore it, the way `_walk_spans`
    keeps #225's collapse. A change nothing can tell from a deletion is not a change.
    """
    was = mfk.reach(_STORED_FIELD_DISPATCH, outside="none")
    assert was.guard_at == {}, "before #212 no guard was computed outside a guard owner at all"
    for arg in ("add", "mul", "gamma"):
        assert mfk._basis(arg, "prepare", 10, was) == "structural", (
            "which is the defect: a site in `add`'s branch read as reached by every row of the "
            "class, including those whose argument the branch refuses")
        assert mfk._basis(arg, "dialogItemChanged", 18, was) == "class-level", (
            "and on the other basis the same hole is a bound that says nothing, where the "
            "argument decides it")


def test_a_parameter_that_merely_shares_a_name_is_not_the_rows_argument():
    """The other eleven, and why the walk stays out of them.

    `run`'s parameter is called `arg`; so is the helper's, and they are different variables. The
    class-wide pattern `guard_shapes` reads with cannot tell them apart, which is how one number
    covered two populations for three tickets.
    """
    lines = [
        "public void run(String arg) {",                              # 1
        '    if (arg.startsWith("showdir"))',                         # 2
        '        helper(arg.replace("showdir", ""));',                # 3
        "}",                                                          # 4
        "private void helper(String arg) {",                          # 5
        '    if (arg.equals("image")) {',                             # 6
        '        gd.addCheckbox("planted", true);',                   # 7
        "    }",                                                      # 8
        "}",                                                          # 9
    ]
    r = mfk.reach(lines)
    assert mfk.dispatch_names(lines) == ({"run": {"arg"}}, set()), "no field, so nothing to read"
    assert 6 not in r.guard_at and 7 not in r.guard_at
    assert mfk._basis("showdirImage", "helper", 7, r) == "arg", (
        "the row still reaches the site through `run`'s own branch, on the method-level answer — "
        "which is what makes reading line 6 a NARROWING and the direction that can hide a fork")

    # The counterfactual, and it is wrong here: `helper`'s `arg` is the row's argument with
    # `showdir` struck out, so `equals:image` refuses the very row ij1 sends into the branch.
    wider = mfk.reach(lines, outside="name")
    assert wider.guard_at[7] == "equals:image"
    assert mfk._basis("showdirImage", "helper", 7, wider) == "", (
        "which is `ij.plugin.SimpleCommands.showDirectory`, and the callee reassigns the "
        "parameter at :221 besides, so the name holds a third value again")


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_twenty_three_were_two_populations_and_the_split_is_derived():
    """#179 reported one number and called it *the limit*. It was 12 + 11.

    Derived rather than quoted, which is the acceptance criterion and is also what found the
    defect: a count cannot say that twelve of its members are a field and eleven are somebody
    else's parameter.
    """
    tests = mfk.outside_owner_tests()
    read = [t for t in tests if t.read]
    residue = [t for t in tests if not t.read]
    assert sum(len(t.tests) for t in read) == mfk.GUARD_SHAPES["outside_field"] == 12
    assert sum(len(t.tests) for t in residue) == mfk.GUARD_SHAPES["outside_owner"] == 11
    assert sum(len(t.tests) for t in tests) == 23, "which is the number #179 left"

    assert {(t.klass, t.method) for t in read} == {
        ("ij.plugin.filter.ImageMath", "dialogItemChanged")}, (
        "every one of the twelve is the one method that dispatches on a stored field outside an "
        "entry point — `ImageMath` takes the argument in `setup` and reads it at :480-495")
    assert {t.at for t in read} == {480, 485, 487, 489, 491, 493, 495}

    # And the walk really does read them: the guard is live on the branch lines of that method.
    lines = (mfk.TREE / "plugin/filter/ImageMath.java").read_text(
        encoding="utf-8", errors="replace").splitlines()
    guard_at = mfk.reach(lines).guard_at
    assert guard_at[485] == mfk._ALTERNATIVE.join(("equals:add", "equals:sub", "equals:set"))
    assert guard_at[489] == mfk._ALTERNATIVE.join(("equals:and", "equals:or", "equals:xor"))

    # The purest of the eleven, and the one no reading of any kind could want.
    colors = [t for t in residue if t.klass == "ij.plugin.Colors"]
    assert [(t.method, t.at, t.tests) for t in colors] == [("getColors", 271, ("equals:None",))]
    assert (mfk.TREE / "plugin/Colors.java").read_text(
        encoding="utf-8", errors="replace").splitlines()[269].strip() == (
        "for (String arg: moreColors) {"), (
        "`arg` there is a loop variable of a static varargs helper, so it is not the row's "
        "argument under any reading at all")
    assert {t.why for t in residue} == {mfk._WHY_NAME}


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_every_residue_method_is_ruled_and_every_ruling_names_a_residue_method():
    """A count is what #212 replaced, so the residue owes a reading per method rather than a total.

    Both directions, because both are `--check` clauses: an unruled entry is a reading nobody has
    done, and a ruling naming a method that has left the residue is a ruling about a line nobody
    can find.
    """
    residue = {f"{t.klass}.{t.method}" for t in mfk.outside_owner_tests() if not t.read}
    assert residue == set(mfk.NAME_SCOPE_RULINGS)
    assert len(residue) == 8, "eleven tests over eight methods in seven classes"
    assert len({key.rsplit(".", 1)[0] for key in residue}) == 7
    assert all(len(text.strip()) > 60 for text in mfk.NAME_SCOPE_RULINGS.values()), (
        "a ruling that does not say which variable it is, is the count again")


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_price_of_reading_a_helpers_parameter_is_right_once_and_wrong_twice():
    """The road #212 declined, priced — `CTOR_SEED_PRICE`'s idiom, caution 145.

    The number alone would say *one attribution, take it*. What makes it a decision is that the
    one it moves is **correct** and the reading it rests on is already false twice in the same
    tree, at no cost only because those two classes hold no fork site. So this asserts which
    attribution moves, and that reaching zero is not the signal to take the road.
    """
    assert mfk.pass_through_price() == mfk.PASS_THROUGH_PRICE == {
        "attributions": 1, "rows": 1, "classes": 1}

    lines = (mfk.TREE / "plugin/MeasurementsWriter.java").read_text(
        encoding="utf-8", errors="replace").splitlines()
    assert lines[12].strip() == "save(path);", "run's only call, and it passes the argument whole"
    assert lines[37].strip() == 'if (path.equals("")) {'
    now, wider = mfk.reach(lines), mfk.reach(lines, outside="name")
    assert mfk._basis("", "save", 39, now) == "structural"
    assert mfk._basis("", "save", 39, wider) == "arg", (
        "the same claim on better evidence — which is why the price is a decision and not an "
        "argument")
    assert [r["label"] for r in mfk.load()
            if r["klass"] == "ij.plugin.MeasurementsWriter"] == ["Results..."]


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_region_the_walk_widened_into_is_a_third_of_the_table():
    """Why a change that moves no attribution is not decoration.

    `docs/agents/measuring.md`: count how many specimens exercise the branch, and if the answer is
    zero the branch is decoration. The branch here is *a fork site under a dispatch test in a
    non-owner method* and the tree has none — but the region it lives in carries 200 of the 585
    decided attributions, so what kept the old reading correct was a fact about where ij1 puts its
    tests and not a property of the walk.
    """
    share = mfk.outside_owner_share()
    assert share == mfk.OUTSIDE_SHARE == {"sites": 222, "attributions": 200}
    assert share["sites"] * 2 < sum(mfk.SITE_COUNTS.values())
    decided = sum(v for k, v in mfk.BASIS_COUNTS.items() if k != "via")
    assert 0.3 < share["attributions"] / decided < 0.4


def test_the_stored_field_is_not_read_where_a_method_declares_its_own():
    """`_shadows`, planted — and `SHADOWED_FIELDS` is what says the branch has real inputs.

    `ij.plugin.AVI_Reader` stores the row's argument in a field called `path` and then takes a
    `String path` **parameter** in five other methods. Reading the field's pattern there would
    test a different variable and refuse rows from a site ij1 admits them to, which is the
    narrowing direction. No line in this tree is both shadowed and a test, so `_WHY_SHADOW` has no
    witness in the tree and gets one here.
    """
    lines = [
        "public class Planted implements PlugIn {",                   # 1
        "    private String path;",                                   # 2
        "    public void run(String path) {",                         # 3
        "        this.path = path;",                                  # 4
        '        readIt("other.avi");',                               # 5
        "    }",                                                      # 6
        "    private void readIt(String path) {",                     # 7
        '        if (path.equals("other.avi")) {',                    # 8
        '            gd.addCheckbox("planted", true);',               # 9
        "        }",                                                  # 10
        "    }",                                                      # 11
        "}",                                                          # 12
    ]
    assert mfk.dispatch_names(lines) == ({"run": {"path"}}, {"path"})
    assert mfk._shadows(lines, 7, 11, "path") is True
    assert mfk._shadows(lines, 3, 6, "path") is True, (
        "a guard owner's own parameter shadows the field it is about to assign, and holds the "
        "same value; the walk reads that method against its parameter anyway")
    r = mfk.reach(lines)
    assert 8 not in r.guard_at, (
        "the field is not visible in `readIt`, so there is no guard there to compute")
    assert mfk._basis("something-else", "readIt", 9, r) == "structural", (
        "and the row keeps the site, which is the widening direction and the safe one")

    # A local declaration hides the field just as a parameter does.
    local = [*lines[:6], "    private void readIt() {", '        String path = "other.avi";', '        if (path.equals("other.avi")) {', '            gd.addCheckbox("planted", true);', "        }", "    }", "}"]
    assert mfk._shadows(local, 7, 12, "path") is True
    assert mfk.reach(local).guard_at == {}


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_shadowed_population_is_avi_reader_and_is_derived():
    """Five spans in one class, and a guard owner's own `setup(String arg, …)` is not one."""
    assert mfk.shadowed_fields() == mfk.SHADOWED_FIELDS == {"spans": 5, "classes": 1}
    lines = (mfk.TREE / "plugin/AVI_Reader.java").read_text(
        encoding="utf-8", errors="replace").splitlines()
    _, stored = mfk.dispatch_names(lines)
    assert stored == {"path"}
    shadowed = sorted(name for name, lo, hi in mfk._walk_spans(lines)
                      if name not in mfk._GUARD_OWNERS and mfk._shadows(lines, lo, hi, "path"))
    assert shadowed == ["open", "open", "openAndReadHeader", "openVirtual", "readAVI"]


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_a_residue_method_with_no_ruling():
    """Clause: an unruled entry in `outside_owner`'s residue. Fired at a planted fault."""
    original = dict(mfk.NAME_SCOPE_RULINGS)
    try:
        mfk.NAME_SCOPE_RULINGS = {k: v for k, v in original.items()
                                  if k != "ij.plugin.Colors.getColors"}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            assert mfk.check() == 1
        assert "NAME_SCOPE_RULINGS has no ruling for it" in printed.getvalue()
        assert "ij.plugin.Colors.getColors" in printed.getvalue()
    finally:
        mfk.NAME_SCOPE_RULINGS = original
    assert mfk.check(argv_quiet=True) == 0


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_a_ruling_for_a_method_that_has_left_the_residue():
    """Clause: the other direction, which is the one a paid-off residue would trip."""
    original = dict(mfk.NAME_SCOPE_RULINGS)
    try:
        mfk.NAME_SCOPE_RULINGS = original | {"ij.plugin.Gone.helper": "a ruling about nothing"}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            assert mfk.check() == 1
        assert "is no longer in `outside_owner`'s residue" in printed.getvalue()
    finally:
        mfk.NAME_SCOPE_RULINGS = original
    assert mfk.check(argv_quiet=True) == 0


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_the_pass_through_price_moving():
    """Clause: the declined road's price, so the reason cannot expire in silence — caution 145."""
    original = dict(mfk.PASS_THROUGH_PRICE)
    try:
        mfk.PASS_THROUGH_PRICE = original | {"attributions": 0}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            assert mfk.check() == 1
        assert "PASS_THROUGH_PRICE pins" in printed.getvalue()
        assert "Reaching zero does NOT make it takeable" in printed.getvalue()
    finally:
        mfk.PASS_THROUGH_PRICE = original
    assert mfk.check(argv_quiet=True) == 0


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_the_non_owner_share_moving():
    """Clause: the size of the region the statement walk covers outside a guard owner."""
    original = dict(mfk.OUTSIDE_SHARE)
    try:
        mfk.OUTSIDE_SHARE = original | {"attributions": original["attributions"] + 1}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            assert mfk.check() == 1
        assert "OUTSIDE_SHARE pins" in printed.getvalue()
    finally:
        mfk.OUTSIDE_SHARE = original
    assert mfk.check(argv_quiet=True) == 0


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_a_new_method_shadowing_the_stored_field():
    """Clause: `_shadows`' population, which is where a guard would be read off the wrong
    variable if the walk stopped keeping out of it."""
    original = dict(mfk.SHADOWED_FIELDS)
    try:
        mfk.SHADOWED_FIELDS = original | {"spans": original["spans"] + 1}
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            assert mfk.check() == 1
        assert "SHADOWED_FIELDS pins" in printed.getvalue()
    finally:
        mfk.SHADOWED_FIELDS = original
    assert mfk.check(argv_quiet=True) == 0


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_outside_report_names_all_twenty_three_with_the_ruling_beside_each():
    """`--outside`, which is the half of #212 a pin cannot carry.

    The number this replaces was 23 and it was two populations; no count could have said so, and
    a reader who can see `Colors.getColors:271` beside `equals:None` can see it in one line.
    """
    text = mfk.report_outside(mfk.outside_owner_tests())
    assert "23 tests on 17 lines" in text
    assert "ij.plugin.filter.ImageMath.dialogItemChanged:485   equals:add equals:sub equals:set" \
        in text
    for key, ruling in mfk.NAME_SCOPE_RULINGS.items():
        assert key in text and ruling in text
    assert "UNRULED" not in text
    assert mfk.main(["--outside"]) == 0


def test_a_braced_branch_keeps_its_guard_past_the_first_statement():
    """#226's guard-closing fix, planted in **both** directions.

    `} else if (cond) {` closes the previous link and opens its own on one line, so the net brace
    delta is zero. Closing a guard at the depth the *line* is entered with therefore cleared it on
    the branch body's **second** statement — the first survived only because the branch line sets
    `opened`. The fix reads the depth the branch keyword itself sits at, which `_line_depth`
    already computes and the chain bookkeeping has used since #225.

    A lost guard reads as an unguarded line, so the defect **widens**: it cannot hide a fork, it
    invents reach. Both arms are asserted, because a fix that merely deleted the region would pass
    the first and fail the second.
    """
    lines = [
        "public class Planted implements PlugIn {",               # 1
        "    public void run(String arg) {",                      # 2
        '        if (arg.equals("one")) {',                       # 3
        "            first();",                                   # 4
        "            second();",                                  # 5
        '        } else if (arg.equals("two")) {',                # 6
        "            third();",                                   # 7
        "            fourth();",                                  # 8
        "        }",                                              # 9
        "    }",                                                  # 10
        "    void first() {",                                     # 11
        "    }",                                                  # 12
        "    void second() {",                                    # 13
        "    }",                                                  # 14
        "    void third() {",                                     # 15
        "    }",                                                  # 16
        "    void fourth() {",                                    # 17
        '        gd.addCheckbox("only two", true);',              # 18
        "    }",                                                  # 19
        "}",                                                      # 20
    ]
    r = mfk.reach(lines)
    assert r.guard_at == {3: "equals:one", 4: "equals:one", 5: "equals:one",
                          6: "equals:two", 7: "equals:two", 8: "equals:two",
                          9: "equals:two"}, (
        "every line of each branch body carries its own guard, and the leading `if` and the "
        "`} else if` are read the same way — which is the whole of the fix")
    assert r.per_arg["equals:two"] == {"third", "fourth"}, (
        "and the call graph agrees: `fourth` is `two`'s and nobody else's")
    assert r.structural == {"run"}, "neither branch's helper is free"

    stale = mfk.reach(lines, closing="entered")
    assert 8 not in stale.guard_at, (
        "the defect: `fourth()` on the braced branch body's second line reads as gated by nothing")
    assert "fourth" in stale.structural, (
        "which is what it costs — a helper of ONE branch read as reached by every row of the "
        "class, and `_basis` then calls the site `structural`")
    assert mfk._basis("one", "fourth", 18, stale) == "structural"
    assert mfk._basis("one", "fourth", 18, r) == "", (
        "against the fix, where `one` provably does not reach `two`'s helper")

    # The other direction, so the fix is not simply a wider guard: the FIRST branch's statements
    # stay `one`'s, and an unbraced link still covers exactly its own single statement.
    assert mfk._basis("two", "second", 13, r) == ""
    unbraced = [
        "public class Planted implements PlugIn {",
        "    public void run(String arg) {",
        '        if (arg.equals("one"))',
        "            first();",
        "        second();",
        "    }",
        "    void first() {",
        "    }",
        "    void second() {",
        "    }",
        "}",
    ]
    assert mfk.reach(unbraced).guard_at == {3: "equals:one", 4: "equals:one"}, (
        "an unbraced link governs its one statement and stops, exactly as before — `:5` is "
        "outside the branch and must stay unguarded")
    assert mfk.reach(unbraced).structural == {"run", "second"}


def test_a_name_inside_a_string_literal_is_not_a_call():
    """#226's smallest rule and its largest population, planted in both directions.

    `_SELF_CALL` refuses a preceding word character or a dot, and a quote is neither, so
    `Recorder.recordString("run(\\"Invert\\");")` read as an edge to this class's `run`. 21 edges
    over 8 of the 155 row-backing classes. A spurious edge widens, so refusing it narrows — and
    it narrows exactly where Java would not compile a call, which is what makes it an oracle.
    """
    quoted = '        Recorder.recordString("run(\\"Invert\\");");'
    assert mfk._self_calls(quoted) == set(), "the name is inside the literal, so it is text"
    assert mfk._self_calls('        run("Invert");') == {"run"}, (
        "and the same spelling outside a literal is still a call, which is the other direction")
    assert mfk._self_calls('        log("x"); run("Invert");') == {"log", "run"}, (
        "a literal earlier on the line does not swallow a real call after it")

    # `_literal_calls` needs the mask too, and the fixture for it is NOT the line above: a Java
    # string escapes its inner quotes, so `run(\"Invert\")` puts a backslash where `_LITERAL_CALL`
    # wants a quote and the pattern never matches it under either reading. The shape that DOES
    # match is the tree's own -- `ij.plugin.frame.ContrastAdjuster:1081`, where the name is
    # followed immediately by the literal's own closing quote. A mutation pass is what said so:
    # the first fixture here left the mask unexercised and the mutant survived.
    spliced = '        Recorder.recordString("setMinAndMax("+d2s(min)+", "+x);'
    assert [m.group("name") for m in mfk._LITERAL_CALL.finditer(spliced)] == ["setMinAndMax"], (
        "the pattern does match it, which is what makes the mask load-bearing rather than decor")
    assert mfk._literal_calls(spliced) == {}, (
        "and the mask refuses it, so `dispatch_literals()` cannot count a literal nobody passes")
    assert mfk._literal_calls('        runCommand("show all");') == {
        "runCommand": frozenset({"show all"})}, "while a real one still yields its literal"

    lines = [
        "public class Planted implements PlugIn {",
        "    public void run(String arg) {",
        '        Recorder.recordString("helper();");',
        "    }",
        "    void helper() {",
        '        gd.addCheckbox("x", true);',
        "    }",
        "}",
    ]
    assert "helper" not in mfk.reach(lines).structural, (
        "a helper named only inside a string is not reached, so its checkbox is charged to nobody")
    live = [ln.replace('Recorder.recordString("helper();");', "helper();") for ln in lines]
    assert "helper" in mfk.reach(live).structural, "and the real call still reaches it"


def test_an_inherited_name_is_refused_only_where_no_overload_can_take_the_literal():
    """#226's collision rule, planted in both directions — and the direction matters more here
    than anywhere else in this file, because refusing a real self-call **narrows** reach.

    `RoiManager.showWindow:132`'s `add("Center", scrollPane)` is `java.awt.Container.add(String,
    Component)`; the class declares `add(boolean, boolean)`, `add(Roi, int)` and
    `add(ImagePlus, Roi, int)`. Arity does not discriminate it — two of the three take two
    arguments, as the call does. A string literal's type is spelled rather than inferred, so if no
    declared overload can accept one first, Java is not calling this class's method.
    """
    overloads = {"add": [("boolean", "boolean"), ("Roi", "int"), ("ImagePlus", "Roi", "int")]}
    assert mfk._inherited_call("add", True, overloads) is True
    assert mfk._inherited_call("add", False, overloads) is False, (
        "no literal, no ruling — the rule fires only where the argument's type is spelled")
    assert mfk._inherited_call("add", True, {"add": [("String", "Component")]}) is False, (
        "a declared overload that CAN take it, so the call is this class's own and survives")
    assert mfk._inherited_call("add", True, {"add": [("Object",)]}) is False, (
        "a widening conversion counts: `Object` accepts a String and the rule declines to fire")
    assert mfk._inherited_call("add", True, {"add": [("String...",)]}) is False, "varargs likewise"
    assert mfk._inherited_call("add", True, {"add": [()]}) is True, (
        "a no-argument overload cannot accept a literal either, so it does not save the name")
    assert mfk._inherited_call("add", True, {}) is False, (
        "a name this class does not declare at all was never a self-call, so there is nothing "
        "to refuse")

    lines = [
        "public class Planted extends PlugInFrame {",
        "    public Planted() {",
        '        add("Center", panel);',
        "    }",
        "    void add(Roi roi, int n) {",
        '        gd.addCheckbox("x", true);',
        "    }",
        "}",
    ]
    assert "add" not in mfk.reach(lines).structural, (
        "the inherited call is not an edge, so the constructor does not reach this class's `add`")
    kept = [ln.replace('add("Center", panel);', "add(roi, 1);") for ln in lines]
    assert "add" in mfk.reach(kept).structural, (
        "and a real self-call to the declared overload survives, which is the direction a wrong "
        "rule would break silently")


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_three_populations_the_recursive_guard_acts_on_are_derived():
    """#226's four pins, each read off the tree and each with its clause fired.

    Derived rather than listed, which is what makes a re-fetched ij1 tree that grows one of them a
    finding instead of a silent widening. The membership is asserted and not only the totals: #227
    found a ticket whose total agreed with its own table while the members did not.
    """
    literals = mfk.dispatch_literals()
    assert {"edges": len(literals), "classes": len({e.klass for e in literals}),
            "owner": sum(e.owner for e in literals)} == mfk.DISPATCH_LITERALS == {
        "edges": 10, "classes": 5, "owner": 2}
    named = {f"{e.klass}.{e.caller}:{e.at}": (e.callee, e.literal) for e in literals}
    assert named["ij.plugin.frame.RoiManager.setOverlay:2913"] == ("runCommand", "show all"), (
        "the load-bearing one, and the whole reason the constructor seed was refused")
    assert {k for k, (callee, _) in named.items() if callee == "run"} == {
        "ij.plugin.Commands.closeImage:144", "ij.plugin.Selection.invert:677"}, (
        "the two that enter a guard owner, where the rule WIDENS: `edges()` already held a guard "
        "owner to its free edges, so the branch the literal names was missing")

    collisions = mfk.name_collisions()
    assert {"edges": len(collisions),
            "classes": len({c[0] for c in collisions})} == mfk.NAME_COLLISIONS == {
        "edges": 2, "classes": 1}
    assert [(m, n) for _, m, n, _ in collisions] == [("showWindow", 132), ("showWindow", 149)], (
        "both of `RoiManager.showWindow`'s `java.awt.Container.add` calls, and nothing else — "
        "`ContrastAdjuster:1081` left this population when `_self_calls` stopped reading a name "
        "inside a string literal, which is what measuring before ruling found")

    in_string = mfk.in_string_calls()
    assert {"edges": len(in_string),
            "classes": len({c[0] for c in in_string})} == mfk.IN_STRING_CALLS == {
        "edges": 21, "classes": 8}
    assert ("ij.plugin.frame.ContrastAdjuster", "recordSetMinAndMax", 1081, "setMinAndMax") \
        in in_string, "the one the collision oracle would have caught for the wrong reason"

    assert mfk.braced_else_guards() == mfk.BRACED_ELSE_GUARDS == {"lines": 71, "classes": 11}

    for name, key, bump in (("DISPATCH_LITERALS", "edges", 1), ("NAME_COLLISIONS", "edges", 1),
                            ("IN_STRING_CALLS", "edges", 1), ("BRACED_ELSE_GUARDS", "lines", 1)):
        original = dict(getattr(mfk, name))
        try:
            setattr(mfk, name, original | {key: original[key] + bump})
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                assert mfk.check() == 1
            assert f"{name} pins" in printed.getvalue()
        finally:
            setattr(mfk, name, original)
    assert mfk.check(argv_quiet=True) == 0


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_files_own_class_is_the_name_the_constructor_seed_uses():
    """`constructor_seed` reads the first class declaration; the seed is only sound while that is
    the file's own public class. Measured over all 155 rather than assumed."""
    checked = 0
    for klass in sorted({r["klass"] for r in mfk._read_tsv(mfk.EFFECTS) if r["klass"] != "-"}):
        path = mfk.TREE / (klass[len("ij."):].replace(".", "/") + ".java")
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        assert mfk._own_class(lines) == path.stem, klass
        checked += 1
    assert checked == 155
    # `ij.plugin.Compiler` is the shape that would break it: a second top-level class further down
    # the same file, declaring its own constructor under its own name.
    compiler = (mfk.TREE / "plugin" / "Compiler.java").read_text(
        encoding="utf-8", errors="replace").splitlines()
    assert mfk._own_class(compiler) == "Compiler"
    assert mfk.constructor_seed(compiler) <= {"Compiler"}
    # The seed names a method the class DECLARES, and a class with no constructor seeds nothing.
    # `reach` intersects the seed with its own spans anyway, so this is belt and braces — which is
    # exactly why it needs an assertion of its own: a mutation pass scored it as unreachable until
    # this line existed.
    assert mfk.constructor_seed([
        "public class Planted implements PlugIn {",
        "    public void run(String arg) {",
        "    }",
        "}",
    ]) == frozenset(), "no constructor declared, so there is no unconditional path to seed"


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_the_seed_price_contrasts_the_two_readings_rather_than_one_with_itself():
    """The positive control `CTOR_SEED_PRICE` needs now that it rests at zero.

    A pin at 0 is only worth having while something can tell *0 because the readings agree* from
    *0 because the function compares a reading with itself*. The second is the vacuous-clause
    failure this repo calls a false green, and `--check` cannot see it: both spellings exit 0.

    So the control seeds a method that demonstrably **does** hold fork sites and asserts the price
    moves. `delete` holds `RoiManager:562`'s `YesNoCancelDialog`, and seeding there is a lie about
    ij1 — which is the point: a function that contrasts two readings must report a difference when
    it is handed one.
    """
    real = mfk.constructor_seed
    try:
        mfk.constructor_seed = lambda lines: frozenset({"delete"}) & set(mfk._methods(lines))
        forced = mfk.ctor_seed_price()
    finally:
        mfk.constructor_seed = real
    assert forced["attributions"] > 0 and forced["classes"] > 0, (
        f"seeding a method that holds fork sites moved {forced}, so `ctor_seed_price` is not "
        f"contrasting the seedless reading against the seeded one at all")
    assert mfk.ctor_seed_price() == mfk.CTOR_SEED_PRICE == {
        "attributions": 0, "rows": 0, "classes": 0}, "and the real seed still costs nothing"


# ------------------------------------------- the shape-and-digest clauses of `check()`, each fired
def _printed_by_check(capsys) -> tuple[int, str]:
    capsys.readouterr()
    rc = mfk.check()
    return rc, capsys.readouterr().out


def _no_tree(monkeypatch):
    """Keep `check()` off the slow derivations: a swapped Path misses the memo, so absent TREE."""
    monkeypatch.setattr(mfk, "TREE", mfk.ROOT / "build" / "nope")


def test_check_reports_an_effects_reference_with_a_row_fewer(monkeypatch, tmp_path, capsys):
    lines = mfk.EFFECTS.read_bytes().split(b"\n")
    del lines[-2]
    short = tmp_path / "command-effects.tsv"
    short.write_bytes(b"\n".join(lines))
    monkeypatch.setattr(mfk, "EFFECTS", short)
    _no_tree(monkeypatch)
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert "asset has " in out and "command-effects.tsv has " in out


def test_check_reports_effects_labels_out_of_order(monkeypatch, tmp_path, capsys):
    lines = mfk.EFFECTS.read_bytes().split(b"\n")
    lines[1], lines[2] = lines[2], lines[1]
    swapped = tmp_path / "command-effects.tsv"
    swapped.write_bytes(b"\n".join(lines))
    monkeypatch.setattr(mfk, "EFFECTS", swapped)
    _no_tree(monkeypatch)
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert "asset labels are not command-effects.tsv's labels, in order" in out


def test_check_reports_verdicts_outside_the_partition(monkeypatch, capsys):
    monkeypatch.setattr(mfk, "VERDICTS", ())
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert "verdicts outside the partition:" in out
    assert "the verdict buckets do not partition the rows" in out


def test_check_reports_an_arm_case_the_reference_lacks(monkeypatch, capsys):
    monkeypatch.setattr(mfk, "ARMS_EXPECTED",
                        dict(mfk.ARMS_EXPECTED, **{"no-such-case": ("1", "false")}))
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert "macro-fork-arms.tsv has no case 'no-such-case'" in out


def test_check_reports_an_arm_that_measured_something_else(monkeypatch, capsys):
    monkeypatch.setattr(mfk, "ARMS_EXPECTED",
                        dict(mfk.ARMS_EXPECTED, **{"stack-harness": ("999", "false")}))
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert "arm stack-harness: measured returned=15 does_stacks=false, expected 999/false" in out


def _arms_with(tmp_path, old: bytes, new: bytes):
    data = mfk.ARMS.read_bytes()
    assert old in data
    edited = tmp_path / "macro-fork-arms.tsv"
    edited.write_bytes(data.replace(old, new))
    return edited


def test_check_reports_arms_whose_probe_predicted_wrongly(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(mfk, "ARMS", _arms_with(tmp_path, b"disagreements=0", b"disagreements=1"))
    _no_tree(monkeypatch)
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert "env row does not say disagreements=0" in out


def test_check_reports_arms_measured_against_a_preference_file(monkeypatch, tmp_path, capsys):
    edited = _arms_with(tmp_path, b"prefs_ijPrefs_after=0", b"prefs_ijPrefs_after=3")
    monkeypatch.setattr(mfk, "ARMS", edited)
    _no_tree(monkeypatch)
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert "env row no longer reports ijPrefs empty on both sides" in out


def test_check_reports_an_asset_digest_that_moved(monkeypatch, capsys):
    monkeypatch.setattr(mfk, "DIGEST", "0" * 64)
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert f"!= pinned {'0' * 64}" in out


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_a_family_whose_site_count_moved(monkeypatch, capsys):
    monkeypatch.setattr(mfk, "SITE_COUNTS", dict(mfk.SITE_COUNTS, checkbox=1))
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert "checkbox: tree has 245 sites, SITE_COUNTS pins 1" in out


@pytest.mark.skipif(not mfk.TREE.exists(), reason="no ij1 source tree; measuring.md §2")
def test_check_reports_a_rederivation_that_does_not_reproduce_the_asset(monkeypatch, capsys):
    monkeypatch.setattr(mfk, "COLUMNS", tuple(c for c in mfk.COLUMNS if c != "wrote"))
    rc, out = _printed_by_check(capsys)
    assert rc == 1
    assert "re-deriving from build/ij1src does not reproduce the asset" in out


def test_cached_self_calls_returns_fresh_sets_and_edges_fast_path_matches():
    """`_self_calls` returns fresh mutable sets and `_edges_on` fast paths preserve semantics."""
    line = '    helper(); Recorder.recordString("hidden()");'
    first = mfk._self_calls(line)
    assert first == {"helper"}
    first.add("mutated")
    assert mfk._self_calls(line) == {"helper"}
    assert mfk._edges_on("    plain_call();", {"plain_call"}, {}, {}) == {"plain_call"}
    assert mfk._edges_on("    x = 1;", {"plain_call"}, {}, {}) == set()
    assert list(mfk._guard_walk(["a", "b", "c"], 0, 3, None)) == [
        (0, None, None), (1, None, None), (2, None, None)
    ]
