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
import io
import pathlib
import re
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
VERDICT_ROWS = {
    "one arm of two": 158,
    "needs a reading": 46,
    "no fork site": 146,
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
    assert mfk._basis("options", "ticked", per_arg, structural) == "arg"
    assert mfk._basis("other", "ticked", per_arg, structural) == "", (
        "the row whose argument fails the guard must be dropped, which is the whole of #164")

    assert mfk.entry_methods(epif()) == frozenset({"setup", "showDialog"})
    per_arg, structural = mfk.arg_reach(epif())
    assert structural == {"setup", "showDialog", "ticked"}, (
        "an ExtendedPlugInFilter's showDialog is called unconditionally and must stay structural")
    assert mfk._basis("anything", "ticked", per_arg, structural) == "structural"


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
    assert mfk._basis("close-all", "closeAll", per_arg, structural) == "arg"
    assert mfk._basis("save", "closeAll", per_arg, structural) == "", (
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
    charged to one, which is a table that says less and means it.
    """
    rows = mfk.load()
    basis = collections.Counter()
    for row in rows:
        if row["sites"] != "-":
            for part in row["sites"].split("|"):
                basis[part.split(":", 1)[0]] += 1
    assert set(basis) <= set(mfk.BASES)
    assert dict(basis) == mfk.BASIS_COUNTS == {
        "structural": 504, "arg": 94, "class-level": 28, "via": 125}, (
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
