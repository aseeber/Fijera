"""The registry is built by a walk, and these are the properties that used to be visible.

[#143](https://github.com/aseeber/PyFiji/issues/143) replaced `executer._register_builtins`'
23 inline `register(...)` calls and its fifteen-line sorted import block with a walk over
`pyfiji.ij1` that reads the module-level names in `executer.ROW_DECLARATIONS`. The reason was
merge behaviour, measured with `git log -L`: 27 of `executer.py`'s 45 commits were inside that
one function and 13 inside that one block, so two tickets each adding a row edited the same two
hunks and git's three-way merge conflicted on both, every time.

WHAT A WALK COSTS, AND WHAT THIS FILE BUYS BACK
===============================================
A hand-written list is **readable**: registration order, the one-owner-per-label rule and the
fact that a table is reached at all are all visible by eye. A walk gives up all three. So each
one becomes an assertion here rather than a habit:

* a declaration the walk cannot see fails, which is the shape a list makes impossible;
* `MENU_ROWS` with no `MENU_COMMAND` raises instead of registering nothing;
* two modules claiming one label raises instead of the sort order deciding;
* and nothing registers a label twice with a different answer, which the eye used to do.

**The last one is the acceptance criterion `tools/command_survey.py --check` also holds**, from
the other side: the survey partitions every row of the tree and finds a row registered twice
only as a count that stopped adding up. This finds it as the collision.
"""
from __future__ import annotations

import ast
import pathlib
import re
import sys
import types

import numpy as np
import pytest

from pyfiji.ij1 import executer, menus

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji"

#: Where the walk looks: `pkgutil.iter_modules` over `pyfiji.ij1`, which is that directory's
#: direct children and **not** `__init__.py` (a package is not one of its own submodules) and
#: not any subpackage.
WALKED = SRC / "ij1"


def _declaring_modules():
    """Every file under `src/pyfiji` that assigns one of `ROW_DECLARATIONS` at module level.

    Parsed rather than imported, `tests/test_provenance.py`'s shape, because the question is
    *where a name is written* and importing would only answer where it can be read from.
    """
    found = {}
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            targets = getattr(node, "targets", None) or [getattr(node, "target", None)]
            for target in targets:
                if isinstance(target, ast.Name) and target.id in executer.ROW_DECLARATIONS:
                    found.setdefault(path, set()).add(target.id)
    return found


def _builtins_function():
    tree = ast.parse((SRC / "ij1" / "executer.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "_register_builtins":
            return node
    pytest.fail("executer._register_builtins has gone; the walk's entry point is unnamed")


# ---------------------------------------------------------------------------
# 1. a declaration the walk cannot see
# ---------------------------------------------------------------------------
def test_every_declaration_in_the_tree_sits_where_the_walk_looks():
    """The failure a hand-written import list cannot have, and a walk can.

    A module that declares `MENU_ROWS` somewhere the walk does not reach is **silent**: it
    looks exactly like a module that declared the rows correctly, and its rows answer nothing.
    Three places are reachable in principle and none is walked — `pyfiji/ui/`, a subpackage of
    `ij1`, and `ij1/__init__.py`, which `pkgutil.iter_modules` does not list because a package
    is not one of its own submodules.

    Asserted over the whole of `src/pyfiji` rather than over a list of command modules, for
    `test_provenance.py`'s reason: a list is a thing a new module escapes by not being on it.
    """
    for path in _declaring_modules():
        assert path.parent == WALKED, (
            f"{path.relative_to(SRC).as_posix()} declares a row table where "
            f"executer.command_modules() does not look, so its rows answer nothing")
        assert path.name != "__init__.py", (
            "pkgutil.iter_modules does not list a package as its own submodule")


def test_the_walk_reaches_the_whole_package():
    """A walk over nothing registers nothing, and every assertion above would still pass.

    So the walk is checked for size and for four modules by name, each a shape the contract has
    to cover: a table derived from another (`converter`), a table that *is* the module's own
    citation (`filters3d`), rows plus a loop that reads the command table (`url_opener`), and a
    module that declares a gap and no rows at all (`writer`).
    """
    walked = {module.__name__.rsplit(".", 1)[-1] for module in executer.command_modules()}
    assert len(walked) > 70, "the walk lost the package"
    assert {"converter", "filters3d", "url_opener", "writer"} <= walked
    assert "__init__" not in walked


def test_the_walk_and_the_directory_agree():
    """Every `.py` beside `executer.py` is imported, which is what makes the walk exhaustive."""
    on_disk = {path.stem for path in WALKED.glob("*.py")} - {"__init__"}
    walked = {module.__name__.rsplit(".", 1)[-1] for module in executer.command_modules()}
    assert walked == on_disk


# ---------------------------------------------------------------------------
# 2. the ways a declaration can be wrong
# ---------------------------------------------------------------------------
def test_menu_rows_without_a_menu_command_raises():
    """The silent failure the walk would otherwise have: rows discovered, none registered.

    A stub module rather than a real one, because the property is about *any* module and there
    is no misdeclared module in the tree to point at — which is the point.
    """
    stub = types.SimpleNamespace(__name__="pyfiji.ij1.stub",
                                 MENU_ROWS={"Stub...": ""})
    with pytest.raises(executer.MisdeclaredRows, match="MENU_ROWS and no MENU_COMMAND"):
        executer._register_module(stub, {}, {})
    assert "Stub..." not in executer.COMMANDS, "and it registered nothing on the way out"


def test_two_modules_cannot_claim_one_label():
    """`register` is a dictionary write, so a second claim used to win silently.

    Which of the two won depended on `command_modules`' sort order, so the symptom would have
    been a row answering the wrong class with nothing anywhere saying so. The message names
    both modules because the fix is in one of them and the reader has to pick.
    """
    first = types.SimpleNamespace(__name__="pyfiji.ij1.first",
                                  MENU_ROWS={"Undo": "undo"}, MENU_COMMAND=object)
    second = types.SimpleNamespace(__name__="pyfiji.ij1.second",
                                   MENU_ROWS={"Undo": "undo"}, MENU_COMMAND=object)
    claimed: dict[str, str] = {}
    executer._register_module(first, claimed, {})
    with pytest.raises(executer.MisdeclaredRows,
                       match=r"pyfiji\.ij1\.second and pyfiji\.ij1\.first"):
        executer._register_module(second, claimed, {})


def test_a_gap_and_a_row_are_the_same_namespace():
    """A label cannot be both a working row and a mechanism gap, and `_claim` is what says so.

    `MECHANISM_GAPS` is process-wide and the walk writes it, so this restores what it perturbs
    — `conftest.py` restores `COMMANDS` after every test and knows nothing about this table.
    """
    gaps = dict(executer.MECHANISM_GAPS)
    try:
        both = types.SimpleNamespace(__name__="pyfiji.ij1.both",
                                     MENU_GAPS={"Both...": "a mechanism"},
                                     MENU_ROWS={"Both...": ""}, MENU_COMMAND=object)
        with pytest.raises(executer.MisdeclaredRows, match="both declare"):
            executer._register_module(both, {}, {})
    finally:
        executer.MECHANISM_GAPS.clear()
        executer.MECHANISM_GAPS.update(gaps)


def test_menu_any_argument_without_a_menu_command_raises():
    """The same silent failure as `MENU_ROWS`', in the declaration that names no label.

    A `MENU_ANY_ARGUMENT` with no command to hand the entry to would fill `ANY_ARGUMENT` with
    `None` and turn every row of that class into a `TypeError` at click time — later, on a
    worker thread, and nowhere near the module that caused it.
    """
    stub = types.SimpleNamespace(__name__="pyfiji.ij1.stub",
                                 MENU_ANY_ARGUMENT="ij.plugin.Stub")
    with pytest.raises(executer.MisdeclaredRows,
                       match="MENU_ANY_ARGUMENT and no MENU_COMMAND"):
        executer._register_module(stub, {}, {})
    assert "ij.plugin.Stub" not in executer.ANY_ARGUMENT


def test_two_modules_cannot_claim_one_ij1_class():
    """`_claim`'s rule for the class namespace, and the failure it prevents is worse.

    Two modules claiming one *label* is one row answering the wrong class. Two claiming one
    dotted name is every install-added row of that class answering the wrong module's command,
    silently, with the sort order deciding which — and no label anywhere to grep for.
    """
    seen = dict(executer.ANY_ARGUMENT)
    try:
        first = types.SimpleNamespace(__name__="pyfiji.ij1.first",
                                      MENU_ANY_ARGUMENT="ij.plugin.Shared", MENU_COMMAND=object)
        second = types.SimpleNamespace(__name__="pyfiji.ij1.second",
                                       MENU_ANY_ARGUMENT="ij.plugin.Shared", MENU_COMMAND=object)
        classes: dict[str, str] = {}
        executer._register_module(first, {}, classes)
        with pytest.raises(executer.MisdeclaredRows, match="a class has one owner"):
            executer._register_module(second, {}, classes)
    finally:
        executer.ANY_ARGUMENT.clear()
        executer.ANY_ARGUMENT.update(seen)


def test_every_declared_class_is_the_declaring_modules_own():
    """The one half of `MENU_ANY_ARGUMENT` that is a proof rather than a claim.

    Whether a command answers *every* argument cannot be derived — #181 measured that no
    predicate over the registry separates `BrowserLauncher` from `ImageMath`, so the totality
    is declared. What **can** be checked is that the declaration names the module's own class,
    and that is the failure mode worth catching: a typo or somebody else's dotted name would
    retarget rows to a command that never transcribed them, and no label would say so.

    The oracle is the module's own provenance line, whose other half `tests/test_provenance.py`
    owns.
    """
    declared = [(module, module.MENU_ANY_ARGUMENT) for module in executer.command_modules()
                if getattr(module, "MENU_ANY_ARGUMENT", None) is not None]
    assert declared, "nothing declares MENU_ANY_ARGUMENT, so this asserts nothing"
    for module, dotted in declared:
        path = WALKED / (module.__name__.rsplit(".", 1)[-1] + ".py")
        doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
        cited = doc.partition("\n")[0].partition(" — ")[2].split(",")[0].strip()
        assert cited.endswith(".java"), f"{path.name} cites no ij1 source to check against"
        assert dotted == cited[: -len(".java")].replace("/", "."), (
            f"{module.__name__} declares {dotted!r} and transcribes {cited!r}")
        assert executer.ANY_ARGUMENT[dotted] is module.MENU_COMMAND


def test_the_argument_split_is_ij1s_and_the_zero_comparison_is_transcribed():
    """`split_entry` is `Executer.java:129-137`, including the line that decides nothing.

    `argStart > 0` reads as arbitrary and is not: `== 0` needs the entry to *begin* with `("`
    and so to name no class, which no command table holds. Transcribed as ij1 spells it, and
    the case is asserted here so that a later reader tightening it to `>= 0` — or loosening it
    — is a red test rather than a judgement call. `pyfiji.plugins.parse_entry` is the second
    caller and gets the same split by construction.
    """
    assert executer.split_entry('ij.plugin.Converter("8-bit")') == ("ij.plugin.Converter",
                                                                    "8-bit")
    assert executer.split_entry("ij.plugin.Commands") == ("ij.plugin.Commands", "")
    # No trailing `")`, so no split at all -- the argument is not scanned for.
    assert executer.split_entry('ij.plugin.X("half') == ('ij.plugin.X("half', "")
    # `argStart == 0`: the entry names nothing, and ij1 keeps it whole rather than yielding an
    # empty class name.
    assert executer.split_entry('("orphan")') == ('("orphan")', "")
    # An argument holding the delimiter splits at the **last** `("`, because `lastIndexOf` is
    # what ij1 uses — so `X("a("b")` yields the class `X("a`, which is nothing. Asserted as the
    # behaviour it is: a port scanning forwards would be *more* useful and less faithful, and
    # ij1's own tables never contain the case.
    assert executer.split_entry('ij.plugin.X("a("b")') == ('ij.plugin.X("a', "b")


def test_the_any_argument_rule_only_ever_converts_a_not_built_row():
    """The half of the rule that *is* a proof: it cannot retarget a row anything else answered.

    Four labels the loop answers some other way, each pointed at a class a module declares
    `MENU_ANY_ARGUMENT` for. If the branch were above any of them in `register_menu_rows` the
    row would start running instead, and for `NO_FAITHFUL_FORM` that would be PyFiji promising
    a form it has ruled impossible.
    """
    klass = next(iter(executer.ANY_ARGUMENT))
    table = menus.get_commands()
    ruled = next(iter(executer.NO_FAITHFUL_FORM))
    declared = "Undo"
    # PR #660 (#652) emptied MECHANISM_GAPS; test `ruled` and `declared` directly when empty.
    if executer.MECHANISM_GAPS:
        gapped = next(iter(executer.MECHANISM_GAPS))
        targets = (ruled, gapped, declared)
        derived = (ruled, gapped)
    else:
        targets = (ruled, declared)
        derived = (ruled,)
    before = {label: executer.COMMANDS[label] for label in targets}
    original = {label: table[label] for label in targets}
    try:
        for label in original:
            table[label] = f'{klass}("planted")'
        executer.register_menu_rows()
        for label, answer in before.items():
            assert executer.COMMANDS[label] == answer, (
                f"{label} was answered by {answer[0].__name__} and the MENU_ANY_ARGUMENT rule "
                f"took it")
        # **And the loop really re-read the two it derives**, so branch *order* is what kept
        # them rather than the guard skipping the row. `declared` is the third case and passes
        # for the other reason: a label a module claimed is absent from `DERIVED_FROM`, so the
        # guard skips it before any branch runs, which is the property #151 built.
        for label in derived:
            assert executer.DERIVED_FROM[label] == f'{klass}("planted")'
        assert declared not in executer.DERIVED_FROM
    finally:
        table.update(original)
        executer.register_menu_rows()


# ---------------------------------------------------------------------------
# 3. what the walk actually registered
# ---------------------------------------------------------------------------
def test_every_declared_row_answers_under_its_own_modules_command():
    """The property the 23 inline calls made visible: label, class and argument on one line.

    Derived from the declarations rather than listed, so a row added tomorrow is covered the
    day its module is written and no count here goes stale.
    """
    claimed = executer._register_command_modules()
    declared = 0
    for module in executer.command_modules():
        rows = getattr(module, "MENU_ROWS", None)
        if rows is None:
            continue
        for label, argument in rows.items():
            factory, arg = executer.COMMANDS[label]
            assert factory is module.MENU_COMMAND, label
            assert arg == argument, label
            assert claimed[label] == module.__name__, label
            declared += 1
    assert declared > 30, "the declarations are being read, not just walked past"
    # **And the claim map is exactly the declarations, both ways.** `COMMANDS` cannot answer
    # *who* registered a row — `NotBuilt` answers hundreds out of one module — so the map is
    # the only report there is, and a row in it that no module declares would mean the walk
    # invented one.
    assert len(claimed) == declared + len(executer.MECHANISM_GAPS)


def test_mechanism_gaps_is_assembled_and_not_typed():
    """Every entry comes out of the module that owns the row's class (#143).

    The dictionary in `executer.py` is `{}` — this is what makes that a fact rather than a
    reading of the source, and it is the assertion that fails if a gap is typed back into
    `executer` where nothing owns it.
    """
    declared = {}
    for module in executer.command_modules():
        declared.update(getattr(module, "MENU_GAPS", None) or {})
    assert declared == executer.MECHANISM_GAPS
    assert declared == {}, "PR #660 (#652) cleared the final MECHANISM_GAPS entry"


def test_the_builtins_function_names_no_row():
    """The ratchet that keeps the funnel shut, and the reason it is a test.

    `_register_builtins` is three calls now. Nothing stops a future ticket adding a 24th
    inline `register("Some Row...", SomeClass)` back into it — nothing except this, which is
    `test_provenance.py`'s own lesson applied to a function body: *a convention holds only
    where something reads it*.

    A string constant is the discriminator because a label is one, and because the function's
    three calls take no arguments at all. Its docstring is excluded, being `body[0]`.
    """
    body = ast.Module(body=_builtins_function().body[1:], type_ignores=[])
    literals = [node.value for node in ast.walk(body)
                if isinstance(node, ast.Constant) and isinstance(node.value, str)]
    assert literals == [], (
        f"_register_builtins names {literals} — a row belongs in its own module's MENU_ROWS, "
        f"which is what #143 was for")
    assert [node.func.id for node in ast.walk(body)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)] == [
        "_register_command_modules", "register_open_samples", "register_menu_rows"], (
        "the three steps, in the order register_open_samples' COMMANDS guard depends on")


# ---------------------------------------------------------------------------
# 4. exactly one source per row
# ---------------------------------------------------------------------------
def test_nothing_registers_a_label_twice_with_a_different_answer(monkeypatch):
    """Criterion 2 of #143, from the inside — `--check`'s partition holds it from the outside.

    Three sources register rows and two of them are loops over a command table, so "one source
    per row" is not something the code says anywhere: it is a property of the guards. Recording
    every `register` call through a whole rebuild is what checks it, and it would have caught
    the shape #47 hit — `Cache Sample Images ` registered by name *and* falling into the sample
    loop, which was fixed by the `label in COMMANDS` guard that is still what keeps it out.
    """
    collisions = []
    seen: dict[str, tuple] = {}
    real = executer.register

    def recording(label, factory, arg=""):
        if label in seen and seen[label] != (factory, arg):
            collisions.append((label, seen[label], (factory, arg)))
        seen[label] = (factory, arg)
        real(label, factory, arg)

    monkeypatch.setattr(executer, "register", recording)
    before = dict(executer.COMMANDS)
    executer.COMMANDS.clear()
    executer._register_builtins()
    assert collisions == []
    assert executer.COMMANDS == before, "rebuilt from nothing, the registry is the same one"


def test_registering_twice_changes_nothing():
    """`_register_builtins` is called again by two test modules and by nothing in `src`.

    Kept as a property because the walk made it a broader claim than it was: the function used
    to re-run 23 idempotent dictionary writes, and now it re-imports 78 modules and re-reads
    every table. `MECHANISM_GAPS` is included, being the one table the walk *writes*.
    """
    before = dict(executer.COMMANDS), dict(executer.MECHANISM_GAPS)
    executer._register_builtins()
    assert (dict(executer.COMMANDS), dict(executer.MECHANISM_GAPS)) == before


# ---------------------------------------------------------------------------
# 5. one label is not one arm — #141
# ---------------------------------------------------------------------------
def _multi_label_modules():
    """Every walked module whose `MENU_ROWS` holds more than one label.

    The set `BUILT_LABELS` is *for*: a module registered under one label answers a click or
    does not, and the class name says which. A module registered under several dispatches on
    the argument, so the class name says nothing about any one row —
    [#141](https://github.com/aseeber/PyFiji/issues/141).
    """
    return [m for m in executer.command_modules()
            if len(getattr(m, "MENU_ROWS", None) or {}) > 1]


def test_every_multi_label_module_declares_which_of_its_arms_are_built():
    """The declaration is **required**, not defaulted, and the failure direction is why.

    A default of *"all of `MENU_ROWS`"* would read a newly-added label as built until somebody
    remembered to say otherwise — silent, and exactly the error `tools/command_survey.py`'s
    `is_built` made for eleven rows across two tickets. Required, a new label is outside
    `BUILT_LABELS` until its author puts it there, and the test below then clicks it and demands
    a refusal. Loud in the direction that matters.

    Four of the six modules declare **every** label they register, and that is not an inert
    entry (ADR 0014's fifteenth caution): the pair with the test below is what makes it a claim,
    because the complement is the set that must raise.
    """
    modules = _multi_label_modules()
    assert len(modules) > 1, "the walk found no multi-label module, so nothing here is checked"
    for module in modules:
        built = getattr(module, "BUILT_LABELS", None)
        assert built is not None, (
            f"{module.__name__} registers {len(module.MENU_ROWS)} labels under one class and "
            f"declares no BUILT_LABELS, so nothing can tell a built arm from an unbuilt one")
        assert set(built) <= set(module.MENU_ROWS), (
            f"{module.__name__}.BUILT_LABELS names "
            f"{sorted(set(built) - set(module.MENU_ROWS))}, which its MENU_ROWS does not")


def test_every_label_outside_built_labels_refuses_by_name():
    """`tests/test_convert.py`'s shape, over every multi-label module rather than one.

    **Clicking, not reading.** A per-arm claim about PyFiji is a claim about what happens on the
    click, and the eleven rows this ticket found were eleven confident readings of a class name.
    Safe to click precisely because the subject is the *refusing* set: an arm that raises cannot
    open a dialog, start ij1's animation loop the way `Start Animation [\\]` does, or reach the
    network the way `Cache Sample Images ` does. The built complement is asserted by each
    module's own ticket, against measured cells.

    **The pin is 13, was 17, and this is the first time it has gone *down*.**
    [#224](https://github.com/aseeber/PyFiji/issues/224) took it from 11 to 17 by adding
    `ij1/options.py` with one of its seven labels built; every move before that was upward
    too, because a module arrives holding more arms than a ticket builds and that is the
    normal shape here. [#303](https://github.com/aseeber/PyFiji/issues/303) built
    `ij.plugin.Animator`'s remaining four arms, so `animator` leaves this set **entirely** —
    the first multi-label module whose `BUILT_LABELS` is all of `MENU_ROWS`.

    Which is worth saying because the assertion one test up gets weaker for that module and
    not stronger: an empty complement is nothing to click, so `animator`'s claim about its
    own arms is now carried by `tests/test_stack_window.py` against measured cells, and the
    four `NotTranscribed` raises still inside those arms are hyperstack branches this test
    could never have reached anyway. It is a pin rather than a `> 0` precisely so that a
    module arriving — or leaving — is a decision somebody wrote down.

    **13 -> 6 with [#365](https://github.com/aseeber/PyFiji/issues/365)**, the second fall and
    the larger one: `ij.plugin.Converter`'s seven remaining `Image ▸ Type` arms are all
    answered, so `converter` leaves this set entirely and `options` is the only multi-label
    module left in it. The same reading as #303's applies -- this test's grip on `converter`
    weakens rather than tightening, and what carries that module's claim instead is
    `tests/test_converter_rows.py` against the recorded cells of all nine rows.

    **And five of the seven left by REFUSING, which is a shape this pin had not seen.** Every
    earlier fall was an arm that started working; these five reach a `StackConverter` guard
    whose `IllegalArgumentException` becomes ij1's own *Supported Conversions* dialog, which is
    exactly what `command-effects.tsv:149` and `:151-154` recorded on both of ADR 0014's
    specimens. So the label is out of the *refusing* set below while a click on it still
    declines -- because the set below is about `NotTranscribed`, PyFiji falling short, and not
    about ij1 declining. ADR 0008's split between the two exception types is what makes that
    distinction expressible at all.

    **6 -> 7 with [#502](https://github.com/aseeber/PyFiji/issues/502)**, and it is the
    first *rise* since #224 and the first of any size that is a re-classification rather
    than a module arriving. `ij1/analyzer.py` gained `Set Measurements...` as a third
    `MENU_ROWS` label outside its two `BUILT_LABELS`: the row was a `MENU_GAPS` entry on
    `GridBagLayout's column-growth pass`, and that pass gates a click where the arm
    `command-effects.tsv:353` records returns at `GenericDialog.java:1509-1512` before
    `pack()` — so what the row is behind is `doSetDialog` itself, which is one `_refuse`
    line of its own class. `an unbuilt arm` is what that is, and this test is the one that
    clicks it.

    So the set is two modules again, and the pin's whole purpose holds: a module arriving,
    leaving, **or a row changing which refusal it is** is a decision somebody wrote down.
    """
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    refusing = [(m.__name__, label) for m in _multi_label_modules()
                for label in m.MENU_ROWS if label not in m.BUILT_LABELS]
    # 7 -> 6 (batch 2026-11-13: P2); 6 -> 0 (batch 2026-11-18: B6-7 built all Options arms).
    assert len(refusing) == 0, f"the per-arm backlog moved: {sorted(refusing)}"
    for name, label in refusing:
        imp = ImagePlus.from_array("s", np.zeros((3, 8, 8), np.uint8))
        WindowManager.set_current_image(imp)
        with pytest.raises(NotTranscribed):
            executer.run(label)
        del name


# ===========================================================================
# The mechanism queue (#150)
# ===========================================================================
# `command_survey.report_mechanism_queue` ranks the mechanisms map #140 has left to pay by
# the rows that refuse **today** rather than by the rows each would eventually gate.
# [#150](https://github.com/aseeber/PyFiji/issues/150) chose that metric after finding all
# three of its own candidates' gated-row counts wrong, and the queue's input is
# `MECHANISM_GAPS` — which is why the assertions live here rather than beside a pane.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402


def _queue_findings(monkeypatch, **attrs):
    """Run the queue under a planted defect and return `(failures, what it printed)`.

    **The failure count alone does not isolate the guard**, which is
    [#155](https://github.com/aseeber/PyFiji/issues/155)'s lesson and then
    [#148](https://github.com/aseeber/PyFiji/issues/148)'s at five times the scale: a test
    that asserts only `failures == 1` passes while the sentence it means to exercise is
    deleted, because some *other* guard in the same pane also fails. Each caller names the
    words it expects.
    """
    for name, value in attrs.items():
        monkeypatch.setattr(cs, name, value)
    printed: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    report = cs.Report()
    cs.report_mechanism_queue(report)
    return report.failures, "\n".join(printed)


def test_every_live_refusal_names_a_declared_mechanism():
    """The queue's vocabulary is closed, and this is the assertion that keeps it honest.

    A ranking built by matching free text with regexes drops an unmatched sentence
    *silently*: the row goes on refusing, the queue simply stops saying what it waits for.
    So `mechanism_named` returning `None` is a finding rather than a skip, and this asserts
    there is none — over the live tables, not over a copy.
    """
    live = cs.live_refusals()
    assert live == {}, "PR #660 (#652) emptied MECHANISM_GAPS; no live refusal remains"
    unnamed = {label: s for label, s in live.items() if cs.mechanism_named(s) is None}
    assert not unnamed, f"{len(unnamed)} refusal(s) name no declared mechanism: {unnamed}"


def test_no_declared_mechanism_is_dead_vocabulary():
    """Every name in `MECHANISM_NAMES` is named by at least one live refusal.

    ADR 0014's fifteenth caution, applied to this vocabulary: an entry nothing matches is an
    entry that could be spelled any way at all and never be contradicted. It also makes the
    queue *track* the queue — when a mechanism is finally paid and its last row leaves
    `MECHANISM_GAPS`, this goes red and the fix is to delete the entry, which is the only
    moment anybody would think to.
    """
    live = cs.live_refusals().values()
    used = {cs.mechanism_named(s) for s in live}
    dead = [name for name, _pattern in cs.MECHANISM_NAMES if name not in used]
    assert not dead, f"{dead} is declared and no live refusal names it"


def test_the_patterns_are_disjoint_over_every_live_refusal():
    """Exactly one pattern matches each refusal, so today's ranking cannot depend on order.

    **And that label lands on `ij.macro.Interpreter` after all, as of
    [#495](https://github.com/aseeber/PyFiji/issues/495)** — not because the tie-break changed
    but because the *sentence* did. That ticket built `ij.plugin.frame.Editor`, so all three
    statements of `SimpleCommands.java:214-218` run and the old sentence became ADR 0018's lie;
    the new one names the interpreter `create` routes `INTERACTIVE_NAME` into, and it matches
    one pattern exactly as the one it replaced did.

    So the reading this test was written to correct turns out to have been right about the
    *destination* and wrong about the *mechanism*: the label does belong on the interpreter,
    and it got there by somebody building the window rather than by an ordering rule. The
    assertion below is kept with the name flipped, because what it pins is that this label's
    bucket is decided by one matching pattern and never by the tuple's order.

    **AND AT [#586](https://github.com/aseeber/PyFiji/issues/586) IT WENT BACK**, by the
    same mechanism in the other direction: that ticket built `ij.macro.Interpreter`, so the
    sentence #495 wrote became the lie its predecessor had been, and the re-read put the
    label on the window again. Two tickets, two names, one label, and neither move was a
    change to the tie-break — **a label whose refusal names two mechanisms migrates to
    whichever one is still absent, and lands on the second only for as long as the first is
    unbuilt.** That is a property of this queue nothing else in it can show, because it
    needs a sentence that names both halves and a pair of tickets that build them in turn.
    The assertion is kept with the name flipped a second time, for the same reason.

    Written because the first draft of `MECHANISM_NAMES`' comment claimed the opposite —
    that `Interactive Interpreter...` needed first-match-wins to land on the window rather
    than on `ij.macro.Interpreter`. It did not, for four hundred tickets: its sentence names *"the Script Editor —
    `ij.plugin.frame.Editor`'s `INTERACTIVE_NAME` window"* and never the interpreter, and
    this test is what said so. The tie-break is still declared and still tested, one test
    down, against a sentence that really does name two.

    **AND THE SPECIMEN IS GONE, AT
    [#607](https://github.com/aseeber/PyFiji/issues/607), WHICH BUILT THE ROW.** The
    three-ticket migration above is kept whole because it is the only evidence this queue
    has for the rule it states, and the assertion that carried it has to be re-pointed: the
    label has no sentence any more. `Fonts...` is the substitute and it is a **weaker**
    specimen by exactly the property that made the original worth having — its sentence
    names one mechanism and always has, so it tests that the mapping is total and not that
    a two-named sentence resolves. That the stronger specimen was retired by the row
    *running* is the right way to lose one, and saying which grip was lost is the point of
    this paragraph: nothing in this file now exercises *migration*, only the tie-break one
    test down and the one-name case here.

    **AND THE SUBSTITUTE IS GONE TOO, AT
    [#623](https://github.com/aseeber/PyFiji/issues/623), WHICH BUILT THAT ROW AS WELL** —
    the second specimen in sixteen tickets to be retired by the thing it stood for running.
    `Open as Panel` is the third, and it is the only label left in this class on that
    mechanism. It is **stronger than `Fonts...` was** and weaker than the original in a
    different place: its sentence spells both *a non-image top-level window* and
    `ControlPanel`, which are two alternatives of **one** pattern, so it exercises the
    alternation inside an entry where `Fonts...` exercised only a single literal — and it
    still cannot show migration, because one pattern matching twice is not two patterns
    matching.

    Worth keeping the count: this assertion has now been re-pointed three times and each
    time by a landing, never by a reading. A test that pins *the mapping is total* has to
    name a live refusal, and a tree whose whole purpose is to retire those will keep taking
    its specimens away.

    **AND THE FOURTH RE-POINTING IS THE FIRST THAT IS NOT A SPECIMEN LEAVING.**
    [#631](https://github.com/aseeber/PyFiji/issues/631) built `ControlPanel`'s window, so
    `Open as Panel` is still a live refusal and its sentence names a **different** mechanism:
    `a preference write`, the two `Prefs.set` calls at `SimpleCommands.java:189-190` standing
    in front of the call that reaches the now-built window. The grip this costs is the one
    the paragraph above bought it for — the sentence no longer spells two alternatives of one
    pattern, so the alternation inside an entry is exercised by nothing here — and the grip
    it gains is new: this is the first time the assertion has had to be re-pointed because a
    label **moved between entries while refusing**, which is the one event the three earlier
    re-pointings could not produce.

    **AND THE FIFTH RE-POINTING TAKES THE LAST SPECIMEN THIS CLASS HAD.**
    [#649](https://github.com/aseeber/PyFiji/issues/649) built `Open as Panel` — not by
    transcribing anything, but because [#646](https://github.com/aseeber/PyFiji/issues/646)'s
    R3 reversed the ADR standing in front of it — so `ij.plugin.SimpleCommands` has **no
    live refusal left at all** and there is nothing in this class to re-point to. The named
    assertion goes and the derived one above it stays, which is the right shape: *the
    mapping is total* is a claim about every live refusal, and naming one was only ever a
    reader's aid against the derived loop passing vacuously.

    Five re-pointings, five landings, and the thing this paragraph can finally say is what
    the count was for: a test that pins a property of a shrinking set by naming a member of
    it is on a clock, and the clock ran out. What replaces the aid is the emptiness check —
    `live` is non-empty, so the loop above is not vacuous — which cannot be retired by any
    row running short of the last one.
    """
    live = cs.live_refusals()
    ambiguous = {label: [name for name, pattern in cs.MECHANISM_NAMES
                         if re.search(pattern, sentence)]
                 for label, sentence in live.items()}
    assert all(len(names) == 1 for names in ambiguous.values()), \
        {k: v for k, v in ambiguous.items() if len(v) != 1}
    assert "Interactive Interpreter..." not in live
    assert "Fonts..." not in live
    assert "Open as Panel" not in live
    assert ambiguous == {}


def test_first_match_wins_when_two_patterns_do_compete(monkeypatch):
    """The tie-break, exercised by a synthetic sentence because no real one reaches it.

    #148's precedent for an inert branch: plant the case rather than leave the branch
    untested, and pin *why* it was inert in the test above. Reordering the tuple has to
    change the answer, or `mechanism_named` is a dictionary lookup wearing a loop.

    **The planted pair was `a modal message box` and `a non-image top-level window` until
    [#620](https://github.com/aseeber/PyFiji/issues/620)** retired the first name, then
    `ij.macro.Interpreter` and the window entry until
    [#612](https://github.com/aseeber/PyFiji/issues/612) retired that one. The replacement is
    whatever is now adjacent to the window entry in the tuple, which keeps the plant where the
    real competition would be: the window entry's pattern is a three-way alternation and the
    other is a dotted name, so a sentence naming both is the shape a real refusal could take.

    **The plant has needed re-pointing on three of the last twelve landings, and that is the
    finding rather than an annoyance.** This test's subject is the *tie-break*, which is a
    property of the loop; its specimen is two members of a tuple that shrinks every time a row
    runs. So the one assertion here that can never go stale is the two `order.index` reads,
    because they name no member — `PARTNER` below is derived from the tuple's own order so the
    next retirement re-points it rather than reddening this file.
    # Batch 23 (`B23-1` / #650): `MECHANISM_NAMES` now holds only `"a non-image top-level window"`,
    # so plant a synthetic second partner to exercise the first-match-wins loop tie-break.
    """
    partner = "synthetic.partner.mechanism"
    window_entry = ("a non-image top-level window", r"non-image top-level window|Script Editor|ControlPanel")
    monkeypatch.setattr(
        cs, "MECHANISM_NAMES",
        (window_entry, (partner, r"synthetic\.partner\.mechanism")),
    )
    order = [name for name, _pattern in cs.MECHANISM_NAMES]
    window = order.index("a non-image top-level window")
    assert order[window + 1] == partner
    both = f"{partner} running inside a non-image top-level window"
    assert cs.mechanism_named(both) == "a non-image top-level window"
    assert order.index("a non-image top-level window") < order.index(partner)
    flipped = tuple(sorted(cs.MECHANISM_NAMES,
                           key=lambda nb: nb[0] != partner))
    assert next(name for name, pattern in flipped if re.search(pattern, both)) \
        == partner


def test_an_undeclared_mechanism_makes_the_pane_red_and_names_the_row(monkeypatch):
    """The guard's own sentence, not just the exit status — see `_queue_findings`.

    The row it names is whichever label `live_refusals()` reports first, so this assertion is
    derived rather than typed: it was `About This Submenu...` until
    [#509](https://github.com/aseeber/PyFiji/issues/509) landed that row, and a test that had
    spelled the label would have gone red for the wrong reason.
    """
    from pyfiji.ij1 import executer as ex
    monkeypatch.setitem(ex.MECHANISM_GAPS, "Threads", "a non-image top-level window")
    failures, printed = _queue_findings(
        monkeypatch, MECHANISM_NAMES=(("ij.io.SaveDialog", r"ij\.io\.SaveDialog"),))
    assert failures == 1
    assert "does not" in printed
    assert any(label in printed for label in cs.live_refusals()), (
        "the guard names a row, and the row is one that is actually refusing")


def test_the_second_live_table_is_read_even_though_it_is_empty_today(monkeypatch):
    """`OPEN_SAMPLES_GAPS` holds nothing, so reading it is currently inert — and must be.

    An empty table is not evidence that it will stay empty, and the failure of *not* reading
    it would be quiet: a sample-image row that started waiting on a mechanism would refuse
    on the click and never appear in the queue. Planted rather than asserted, because the
    only honest way to test an inert branch is to make it non-inert.

    The planted row is counted **against the live total** rather than against a literal, since
    [#305](https://github.com/aseeber/PyFiji/issues/305): `ij.io.SaveDialog` had held exactly
    one real row since this queue existed and then held two. A pinned `2` here was therefore
    measuring the queue's shape rather than the plant, which is not what this test is about;
    `+ 1` is.

    **The mechanism the plant reuses moved at
    [#482](https://github.com/aseeber/PyFiji/issues/482)**, which built `ij.io.SaveDialog` and
    retired the name — so a plant naming it would have been a plant on a name nothing
    declares, and the `before` guard below is exactly the assertion that catches that. It
    caught it. The plant then reused `ij.gui.MultiLineLabel`, which two real rows named, and
    the guard is what makes that substitution safe to make rather than a thing to hope about.

    **It caught it a second time at
    [#507](https://github.com/aseeber/PyFiji/issues/507)**, which retired
    `ij.gui.MultiLineLabel` — not by building it, but by driving its four labels and finding
    that none of them stops there on the arm anything measured. So this guard has now fired
    on both ways a name can leave the vocabulary, two tickets apart, and the second is the
    one worth noting: a plant can be stranded by a mechanism being *paid* or by it being
    *disproved*, and the guard cannot tell them apart, which is exactly why it is a guard and
    not a comment.

    **It caught it a third time at [#545](https://github.com/aseeber/PyFiji/issues/545)**,
    which built `GenericDialog.addSlider` — and the sentence that had just been written here
    is the reason this one is worth recording. It said the plant *"now reuses
    `GenericDialog.addSlider`, the largest entry in the queue at five labels and therefore
    the one least likely to need a third substitution."* The reasoning was sound and the
    premise was wrong in a way nothing could see: **a queue entry's size measures how many
    labels name it, not how hard it is to pay**, and this one turned out to be a `jjs` run
    nobody had made. Five labels bought it the top of the queue and bought it no durability
    at all.

    So the plant moves to `a non-image top-level window` — **17 labels**, derived off
    `live_refusals` rather than remembered — and the honest version of the sentence above is
    that nothing about an entry predicts when it will be paid, which is why the guard exists
    and why its comment should stop making forecasts.
    """
    from pyfiji.ij1 import executer as ex

    reused = "a non-image " + "top-level window"
    monkeypatch.setattr(cs, "MECHANISM_NAMES", ((reused, r"non-image top-level window"),))
    assert ex.OPEN_SAMPLES_GAPS == {}, "no longer empty; this test's premise needs re-reading"
    before = sum(1 for s in cs.live_refusals().values()
                 if cs.mechanism_named(s) == reused)
    monkeypatch.setattr(ex, "OPEN_SAMPLES_GAPS", {"Blobs (25K)": reused})
    live = cs.live_refusals()
    assert live.get("Blobs (25K)") == reused
    assert sum(1 for s in live.values()
               if cs.mechanism_named(s) == reused) == before + 1


def test_the_queue_counts_every_refusal_exactly_once(monkeypatch):
    """The partition, which is what makes the ranking a count rather than a sample.

    **17 where #147 left 21**, and the four that went are `File ▸ Show Folder`'s `ImageJ`,
    `LUTs`, `Macros` and `Plugins` — [#158](https://github.com/aseeber/PyFiji/issues/158) built
    the door they were behind. The other three `Show Folder` rows are still counted: they name
    `IJ.getDirectory`'s unbuilt arms now, which is a different queue and the same row.

    **Back to 21 with [#290](https://github.com/aseeber/PyFiji/issues/290)**, and the four are
    one class's: `ij.plugin.GelAnalyzer`'s `Select Next Lane`, `Plot Lanes`, `Re-plot Lanes` and
    `Label Peaks`. For seventeen tickets this queue held rows from a single module — #147's —
    so *"transcribed and still refusing"* and *"`SimpleCommands`"* had been the same set, and
    that is what a reader of the pane could not tell apart. It is two modules now, which is the
    only reason the mechanism column has ever had to group across classes.

    **22 with [#304](https://github.com/aseeber/PyFiji/issues/304), and the one that joins is a
    queue of one**: `Edit ▸ Paste`, waiting on a floating paste selection. Worth one line here
    because it is the first refusal whose sentence cites a `.java` file **the refusing class is
    not** — `ImagePlus.java`, one ordinary call below `Clipboard.java`, which is where the arm
    actually stops. The `sources` set below is therefore no longer *"the classes with a row in
    the queue"*; it is the files the arms stop in, and those two descriptions came apart on this
    commit. `Clipboard.java` is in it too, from the same sentence's second citation.

    **31 as of [#294](https://github.com/aseeber/PyFiji/issues/294)**, on top of #304's 22, and the nine that arrived
    are all one class's and all one mechanism's: `ij.plugin.NewPlugin`'s rows end in a text
    window, so *a non-image top-level window* goes from 3 rows to 12 and becomes the **largest**
    entry in the queue, ahead of `ij.macro.Interpreter`'s 4. That is the first time this ranking
    has had a clear head, and it is worth reading against `--pane mechanism`'s other table
    rather than alone: 12 is what lands the day the window is built, not what the window gates.

    **34 with [#307](https://github.com/aseeber/PyFiji/issues/307)**, on top of #294's 31, three joining at once
    from `ij.plugin.filter.ImageMath` — and the ticket that added them took **fourteen** rows
    *out* of the backlog, so this queue grew while the thing it is a queue for shrank by the
    largest step it has ever taken. That is the ninety-fourth caution's arithmetic: a class
    being transcribed moves rows into this queue exactly when the arms that are left are the
    ones stopping somewhere else.

    **And they add two mechanisms in one commit, which nothing before has done.** `Gamma...`
    names `GenericDialog.addSlider` and `NaN Background` names a processor-level threshold, so
    `MECHANISM_NAMES` went from nine entries to eleven — where #290 and #304 each added one and
    #158 retired one. The pair is worth a line because neither is a piece of ij1 that PyFiji
    has not reached yet: the first is a widget nobody has built and the second is a field ADR
    0007 chose to keep on the `ImagePlus`. A mechanism can be this project's own decision.

    **42 with [#288](https://github.com/aseeber/PyFiji/issues/288)**, on top of #307's 34, and
    eight join at once from `ij.plugin.OverlayCommands` — the largest single arrival this queue
    has had, ahead of #294's nine only because one of that class's rows shares a label with a
    popup. The same commit took **six** rows out of the backlog, so #307's arithmetic repeats
    with the ratio inverted: there fourteen left and three joined, here six left and eight
    joined, and both are the ninety-fourth caution's point that a class being transcribed moves
    rows into this queue exactly when the arms left over stop somewhere else.

    **And they add four mechanisms in one commit, where #307's two was the previous record.**
    `MECHANISM_NAMES` goes from eleven entries to fifteen: `ij.gui.ImageRoi`,
    `ImagePlus.flatten`, `ij.plugin.frame.RoiManager` and `ij.gui.RoiProperties`. Two of the
    eight rows needed no new name at all — `List Elements` and `Measure Overlay` both end in a
    displayed `ResultsTable`, declared since this queue existed — so eight rows cost four names
    and the queue's *mechanism* count grows more slowly than its row count for the first time.

    **The interesting half is which rows did NOT join.** `Hide Overlay`, `Show Overlay` and
    `Toggle Overlay` each call `RoiManager.getInstance()` and each run, because a null manager
    is the state ij1 is in whenever that window is closed and the arm it then takes is the one
    PyFiji takes. So one absent class blocks two rows of this class and is merely *named* by
    three others, which is a distinction `--pane mechanism` cannot draw and this docstring can.

    **49 with [#305](https://github.com/aseeber/PyFiji/issues/305)**, on top of #288's 42, and
    the seven that join are `ij.plugin.Commands`' whole unbuilt half — every row of one class,
    which no arrival before this has been. It ties #288's four-mechanism record and the
    similarity ends there: #288's four were four subsystems and these four are **four methods
    of one**, so `ij.gui.ImageWindow.close`, `ij.io.FileOpener`, `ImageJ.quit` and
    `IJ.selectWindow` are the first entries in this vocabulary that a reader could group. Two
    of the seven rows needed no new name — `Save` joins `ij.io.SaveDialog`, which had held one
    row since the queue existed, and `Startup Macros...` joins the largest entry there is —
    so the queue's head grows to 13 without a mechanism being added to it.

    **And this is the first arrival that took nothing out of the backlog at all.** #307 moved
    fourteen rows out while three joined here and #288 moved six while eight joined; this one
    moved **zero**, because none of the seven arms is transcribable and the ticket's whole
    product is the naming. The ninety-fourth caution's arithmetic has a zero case, and it is
    what a class blocked entirely below itself looks like from this end.

    **52 with [#327](https://github.com/aseeber/PyFiji/issues/327), and it is the third
    shape: a class that put rows in this queue and took rows out of the backlog on the same
    commit.** `ij.plugin.filter.Analyzer` has five rows; two run, and the other three refuse on
    two names, both of them new. Every arrival before this one was at an end — #305 added seven
    refusals and moved nothing, #328 added one refusal and named nothing, #307 moved fourteen
    out while three joined. This one adds two rows to the queue and moves two out of the
    backlog, which is what a class blocked in *half* of itself looks like from this end.

    **The queue counts rows and the gap table counts labels, and here they part company.**
    Two of the three refusing rows are the same label: `Measure`, drawn at `Analyze > Measure`
    and at `<roipopup> > Measure`, answered by one `MENU_GAPS` entry. `live_refusals()` is
    keyed by label, so it says 52 where the partition in `test_menus.py` says 53 — and that
    test now carries the addend explaining it. Neither number is wrong; they were equal for six
    tickets because no declined label had ever been drawn twice.

    **50 with [#328](https://github.com/aseeber/PyFiji/issues/328), and it is the other zero
    case.** Ten rows of `ij.plugin.filter.RankFilters` arrived and exactly **one** joined this
    queue: `Remove Outliers...`, on `GenericDialog.addSlider`, which #307 had already declared
    for `Process ▸ Math ▸ Gamma...`. So where #305 added seven refusals and four names, this
    added one refusal and **no name at all** — the queue grows by a row and its head does not
    move. Read beside #305's paragraph, the two are the arithmetic's ends: a class blocked
    entirely below itself, and a class blocked in one dialog widget.

    **56 with [#306](https://github.com/aseeber/PyFiji/issues/306), and it is #327's third
    shape at its most lopsided.** `ij.plugin.Hotkeys` has seven rows: **three** leave the
    backlog and **four** join this queue, on two new names and one that has been here since the
    queue existed. So this is the first arrival where the rows that left and the rows that
    joined are the same class in the same commit and neither half is a majority.
    Also the first where a *third* of a class's rows leave by **delegation** rather than by
    transcription: `*Z Project...`, `*Tile` and `*PNG...` are `Executer` under another label,
    so two of the three go on refusing — with their *target* rows' sentences, which are counted
    somewhere else in this queue and not here. A row can leave the backlog and still refuse
    when what refuses is not it.

    **58 with [#324](https://github.com/aseeber/PyFiji/issues/324), and it is #327's third
    shape at its least lopsided.** `ij.plugin.FFT` has five rows: **three** leave the backlog
    and **two** join this queue, on two names, both new. What makes it worth a paragraph is
    not the split but *which* row is on which side. The class's expensive-looking rows are the
    three that left — two of them refuse in ij1 itself, with one error line the reference
    recorded on both specimens, and the third is four crops and four inserts — and the row
    the generated ticket flagged as *silent*, `FFT Options...`, is one of the two that
    joined. It is a dialog whose every widget `ij1/generic_dialog.py` builds, stopped by the
    layout of a dialog with no labelled field in it. A `silent` cell says the harness's arm
    moved nothing and says nothing at all about what the row costs.

    **60 with [#325](https://github.com/aseeber/PyFiji/issues/325), and it is the zero-name
    case at its other extreme.** `ij.plugin.Profiler` has two rows and **both** land here,
    on `ij.gui.ProfilePlot` from #290 and `GenericDialog.addCheckboxGroup` from #327 —
    so the queue grows by two and its head does not move. #328's paragraph above is the
    comparison: one row of ten joined there and two of two here, and neither ticket named a
    mechanism.

    What the ticket found instead is about a *promise* this queue makes rather than about
    its length. `Plots...` will not turn green the day `addCheckboxGroup` lands, because the
    dialog `Profiler.doOptions` builds above that call cannot be laid out under any
    measurer — measured, in `tests/test_profiler.py`, under three. `ij.process.FHT` was
    #324's instance of exactly that, so two names in this table now carry a row that will
    still refuse after the name is paid. A queue whose unit is *rows waiting on a
    mechanism* cannot say which of them the mechanism would actually free, and these two
    are why it is worth saying per row in the module.

    **61 with [#302](https://github.com/aseeber/PyFiji/issues/302), and it is the first
    arrival that moves the queue's *unit* rather than its length.** `ij.gui.RoiDefaultsDialog`
    has two rows — `Edit ▸ Options ▸ Roi Defaults...` and `<roipopup> ▸ Roi Defaults...` — and
    they are **one label**, because `ImageCanvas.addRoiPopupMenu` passes a `null` action
    command and the popup row sends the item's text. So both rows leave `NotBuilt`, both land
    here, and this number goes up by **one**: `live_refusals` is keyed by label and the
    assertion below counts the same keys the pane does. `Analyze ▸ Measure` was already such a
    label, so the pane printed *rows* while counting labels and was undercounting by one before
    this ticket and by two after it. What moved is the wording, in
    `command_survey.report_mechanism_queue`, and `tests/test_roi_defaults.py` pins the set of
    two-path labels so a third arrival is a decision rather than a drift.

    The name it joins is #324's `GridBagLayout's column-growth pass`, its second entry, and
    the row confirms #325's finding about that promise from a third dialog while making it
    **narrower**: this one misses by a single pixel on ij1's own advances (214 against 213)
    where `FFT Options...` missed by 90 and `Plots...` by 34. A mechanism whose queue entries
    include a one-pixel overflow is a mechanism whose price nobody can read off this table.

    **61 still, after [#326](https://github.com/aseeber/PyFiji/issues/326), and the row that
    stopped refusing was never in this queue.** `Window ▸ Tile` was `NotBuilt` and not
    `NeedsMechanism`, so building `ij.plugin.WindowOrganizer` took four rows out of the backlog
    and none out of here — and it silently un-refused `*Tile` one class over, because that row
    is `Executer` under another label and follows whatever its target does. Two of the three
    delegated rows go on refusing became one, with nothing in `ij1/hotkeys.py` edited to make
    it so. That is the sharpest thing the delegation shape has shown: this queue's head is a
    fact about targets, and a delegating row's entry in it belongs to somebody else's ticket.

    **63 with [#308](https://github.com/aseeber/PyFiji/issues/308), and it is #325's
    zero-name case inverted exactly.** `ij.plugin.filter.Printer` has two rows, both land
    here, and **both names are new** — `GenericDialog.enableYesNoCancel` and
    `java.awt.print.PrinterJob`. Two rows and two names, where #305's seven rows cost four,
    #288's eight cost four, #324's five cost two, and #325's and #302's two apiece cost none.
    The reason is not that the class is hard — it is 154 lines and every statement of
    `pageSetup` is transcribed —
    but that **nothing else in ij1 reaches either mechanism from a backlog row**, so neither
    name could have been declared earlier by anybody.

    **And the promise this queue makes is now false on three names, with the third proving
    it on a second arm of its own row.** `Page Setup...` refuses at `enableYesNoCancel`
    (`Printer.java:48`) when an image is open, which is both specimens of the effect
    reference; with no image open it never reaches that call and stops one statement later
    in `generic_dialog.arrange_grid` instead. So paying `enableYesNoCancel` moves this row
    from one refusal to the other, and makes the geometry *worse* — the three-button row it
    would add measures 149 px against the dialog's 107 px of columns where PyFiji's
    two-button row measures 111. `ij.process.FHT` (#324) and `GenericDialog.addCheckboxGroup`
    (#325) needed a second construction to show this; this one needs a second click.

    **70 with [#321](https://github.com/aseeber/PyFiji/issues/321), the largest single arrival
    this queue has had — and it costs one name.** Seven rows, seven ij1 classes, one submenu:
    `Plugins ▸ Utilities`. Four of them land on the name that has been here longest, *a
    non-image top-level window*, because that is what seven of the submenu's eight rows open
    and what four of them open **first**; one lands on `IJ.getDirectory`'s unbuilt arms and one
    on #304's floating paste selection; and the seventh, `Monitor Events...`, is the only new
    name — *a listener registry*.

    Read beside #308's entry, the pair is what this queue's price actually looks like: two
    rows costing two names there, seven rows costing one here, and the difference is not
    difficulty but **whether anything else in ij1 already reached the mechanism from a backlog
    row**. `ij.plugin.filter.Printer` reached two that nothing else did; a submenu full of
    windows reaches one that everything does.

    **74 with [#331](https://github.com/aseeber/PyFiji/issues/331), and it costs no name at
    all.** #325's two rows did the same — its own term in `tests/test_menus.py` says they land
    on *"two mechanisms **neither of which it declared**"* — so what is new here is the size
    rather than the kind. (#302's two are not the precedent: that ticket appears in
    `MECHANISM_NAMES`' own comments, so it declared one.) Four rows out of one submenu,
    `File ▸ Import`, and
    every one of them lands on a name somebody else declared: `Raw...` and
    `TIFF Virtual Stack...` on `ij.io.FileOpener`, which `File ▸ Revert` has named since #305
    and which had exactly one row until now; `Text File... ` on *a non-image top-level
    window*, whose pattern has spelled `ij.text.TextWindow`'s site since #321 added it for
    `Threads`; and `AVI...` on `IJ.getDirectory`'s unbuilt arms, #158's.

    **Two of those four readings have since been disproved by building the thing they named**,
    which is worth keeping beside the claim rather than editing out of it:
    [#507](https://github.com/aseeber/PyFiji/issues/507) drove `AVI...` onto a name of its own,
    and [#510](https://github.com/aseeber/PyFiji/issues/510) built `ij.io.FileOpener`, ran
    `Raw...` and `File ▸ Revert`, and re-filed `TIFF Virtual Stack...` onto
    `TiffDecoder.getTiffInfo` — one call *above* the class, which is where that module's own
    docstring had said the walk stopped since #331. So the submenu that cost the vocabulary
    nothing now owns two names outright, and what the claim was really about — how well a
    refusal written from a reading predicts where the code stops — is three-driven and
    two-wrong.

    Read beside #321's entry, because the two are the same *unit* — a submenu at the invariant
    tier — with the price at each end of its range: eight rows and one new name there, seven
    rows and none here. What separates them is not the classes, which are unrelated in both
    cases, but **where the row stops**: seven of #321's eight stop at a window nothing else in
    the tree had reached from a backlog row, and all four of these stop at a door another row
    was already queued behind. `AVI...` is the sharpest instance in the whole queue — a
    1,634-line reader whose first absence is a one-line directory arm, reached inside a
    `Prefs.get` default argument (`docs/wayfinder/import-rows.md` §5).

    **75 with [#388](https://github.com/aseeber/PyFiji/issues/388): one row, and no new
    name.** `Stack to Images` lands on
    `ij.gui.ImageWindow.close`, which `ij1/commands.py` declared for `File ▸ Close` and
    `File ▸ Close All` at #305 — so a mechanism that had sat at two rows for eighty-three
    tickets now has three, and the third came from a **different class in a different menu**
    that had no reason to know about it.

    That is the fact this queue exists to make visible, and it is visible here from the
    *class* end rather than the submenu end. #321's seven and #331's four are submenus, where
    rows sharing a mechanism is barely a finding — a submenu full of windows waits on a window.
    `ij.plugin.StackEditor` is three rows of one class, and two of them run:
    what puts the third here is not the class but the single line `win.close()` at
    `StackEditor.java:301`. So the queue's grouping cuts across the ticket unit, which is the
    strongest argument the mechanism queue has for existing beside the backlog.

    **78 with [#335](https://github.com/aseeber/PyFiji/issues/335): three rows, one new
    name, and the split is the ticket's finding.** `Image ▸ Color`'s six backlog rows come
    apart into three that run and three that refuse, and the three refusals are **not** one
    kind of thing even though a reading of the submenu's name would make them so:
    `Channels Tool...` and `Color Picker...` are two more of the eighteen rows on
    *a non-image top-level window*, and `Show LUT` waits on something no row in this queue
    had waited on before — `command-effects.tsv:173`'s `img.px=2c623b95` is a 326x188 picture
    drawn entirely by `java.awt.Graphics2D`, so what the row cannot do is rasterise rather
    than compute. Fifteen of the queue's rows record an `img.px` term; this is the one whose
    pixels are a *drawing* and not a transform of the specimen. That is the twenty-ninth name,
    and the argument for it being a name at all is that PyFiji *has* the drawing API
    (`pyfiji/painter.py`) and not the pixels it produces.

    Read beside #388's one row and no name, because the pair prices the same question from
    both ends: a mechanism queue grows a name when a row stops somewhere nothing has stopped
    before, and six rows of one submenu can produce one name while three rows of one class
    produce none.

    **82 with [#340](https://github.com/aseeber/PyFiji/issues/340): four rows, two new names,
    and the four go to three different entries.** `Process ▸ Batch` is a submenu, which the
    paragraph above says is the end where rows sharing a mechanism is barely a finding — and
    these four share nothing. `Measure...` joins `IJ.getDirectory's unbuilt arms`, where
    `ij.plugin.SimpleCommands`' rows already are; `Convert...` opens
    `GenericDialog.addPanel`; and `Macro... ` and `Virtual Stack...` — **one class, two
    labels, one argument apart** — open `ij.gui.NonBlockingGenericDialog` together. So the
    biggest block of rows in this ticket is the one the class explains, and the class is also
    the only place the queue's grouping and the ticket unit agree.

    That second name is worth reading against #335's above, because it is the opposite
    discovery. There a row waited on something nothing had waited on before and the reading
    was new. Here the *mechanism* was already read and ruled on:
    [#145](https://github.com/aseeber/PyFiji/issues/145) lifted three rows out of this queue
    by proving `GUI.newNonBlockingDialog(String,ImagePlus)`'s guard is a preference clear four
    ways over. `BatchProcessor.java:124` calls the **one-argument** overload, whose only test
    is `GraphicsEnvironment.isHeadless()` — so the same class name comes back into the queue
    through a different door, and the ticket that retired it retired the right thing.

    **83 with [#314](https://github.com/aseeber/PyFiji/issues/314): four rows, one new name,
    and it is the *smallest* row that joins.** `Edit ▸ Selection @ invariant`'s four rows are
    four ij1 classes and three of them run, so this is the paragraph above's submenu case
    with the grouping argument turned all the way down: nothing is shared, and the single
    refusal is not the row a reading of the class sizes would pick. `ij.plugin.Straightener`
    is 260 lines of spline interpolation and it *runs* — its measured click reaches a type
    guard seventeen lines in — while `ij.plugin.RoiEnlarger`'s eight lines of rectangle
    arithmetic are the ones nobody can click, because three statements into the dialog in
    front of them the row asks for `GenericDialog.addToSameRow`.

    That thirty-second name is the second entry in the vocabulary named for *where a widget
    goes* rather than for a widget, beside `GridBagLayout's column-growth pass` — and the one
    of that pair whose `mechanism_reach` site is a real ij1 method, since the growth pass has
    to borrow `GenericDialog.addCheckbox`. It is also the second name to arrive by the door
    #340's did: nothing about the mechanism was newly *read* —
    `ij1/generic_dialog.py` has listed `addToSameRow` among its absences since #37 — what
    changed is that a row reached it, which is `command_survey.MECHANISM_NAMES`' own rule
    that a name with no refused row behind it is dead vocabulary.

    **84 with [#316](https://github.com/aseeber/PyFiji/issues/316): four rows, **no** new
    name, and the queue's head grows for the first time since #294 put it there.**
    `Image ▸ Adjust @ invariant`'s four rows are four ij1 classes and three of them run, so
    this is #314's submenu shape again — and the one refusal costs the vocabulary nothing,
    because `a non-image top-level window` already had twenty labels behind it and
    `ij.plugin.frame.LineWidthAdjuster` is a twenty-first of exactly the kind it was named
    for.

    What the arrival is worth reading for is the row that did **not** join it.
    `Color Threshold...` is the same Java superclass — `ij.plugin.frame.PlugInFrame`, whose
    constructor is the command for both — and it is **built**, because
    `ColorThresholder.java:96-98` turns a non-RGB image away with an `IJ.error` two
    statements above `WindowManager.addWindow(this)` and the reference measured exactly that
    on both specimens. So a class hierarchy is not a predicate for this queue: two rows of
    one superclass, in one submenu, on opposite sides of it, told apart by
    `command-effects.tsv:159` against `:162`. That is the sharpest counter-example this
    table has to reading membership off the class, and `docs/wayfinder/adjust-rows.md` §1 is
    where the pair is set out.

    **88 with [#301](https://github.com/aseeber/PyFiji/issues/301): four rows, four
    arrivals, two new names — and it is the first submenu whose rows all stop in one class
    of ij1 that none of them is.** `Analyze @ invariant`'s four are
    `ij.plugin.filter.ParticleAnalyzer` (1244 lines), `Calibrator` (486), `ScaleDialog`
    (209) and `ij.plugin.Distribution` (191), and every one of them refuses inside
    `ij.gui.GenericDialog` or at the window one builds: `addCheckboxGroup`, `addTextAreas`,
    `addPanel` and `new HistogramWindow`. So the largest class in the group gets *least*
    far from its cell, which is #314's finding stated the other way round and the fourth
    ticket running to state it.

    Two of the four widgets were already here — `addCheckboxGroup` from #307 and
    `addPanel` from #335 — so four rows cost two names, which is #340's ratio and not
    #316's nothing. The thirty-third is `GenericDialog.addTextAreas`, the third entry in
    the vocabulary named for a method of the dialog class after `addSlider` and
    `addToSameRow`, and the first of those three named for a **widget PyFiji has never
    measured** rather than for a value or a position: `java.awt.TextArea` has no row in
    `docs/wayfinder/awt-peer-metrics.tsv`. The thirty-fourth is `ij.gui.HistogramWindow`,
    and it is the entry #325 could not have: `ij1/image_statistics.py:119` had listed
    `histYMax` as *"Fields for `ij.gui.HistogramWindow` and
    `ij.plugin.filter.ParticleAnalyzer`, neither of which PyFiji has"* long before a row
    reached it, which is this table's rule from the other side — the absence was read and
    the name waited for a refusal to stand behind it.

    **90 with [#317](https://github.com/aseeber/PyFiji/issues/317): three rows, two arrivals,
    and — for the first time since #316 — no new name at all**, which is what makes it worth
    an entry. `Image ▸ Hyperstacks @ invariant`'s two refusals join queues that were already
    here: `Stack to Hyperstack...` makes `ij.gui.ImageWindow.close` four rows deep, beside
    `File ▸ Close`, `File ▸ Close All` and `Image ▸ Stacks ▸ Stack to Images`, and
    `Reduce Dimensionality...` makes `GridBagLayout's column-growth pass` three, beside
    `Process ▸ FFT ▸ FFT Options...` and `Edit ▸ Options ▸ Roi Defaults...`.

    **And the second of the two is this table's cleanest case of a row refusing with nothing
    of its own missing.** `ij1/hyper_stack_reducer.py` transcribes `ij.plugin.HyperStackReducer`
    **whole** — `run`, `reduce`, the dialog, the listener, the label — and every widget the
    dialog asks for is built; what refuses is `generic_dialog.arrange_grid`, one layer down and
    for every image alike. Every other entry in this queue names something the refusing module
    could not write. This one names something it wrote correctly and cannot place, which is the
    distinction ADR 0018 draws between `NotBuilt` and `NeedsMechanism` taken to its limit.

    **93 with [#329](https://github.com/aseeber/PyFiji/issues/329): three rows, three
    arrivals, no new name — and all three on one entry, which no earlier ticket has done.**
    `Analyze ▸ Tools @ invariant`'s three are `ij.plugin.frame.Fitter` (328 lines),
    `RoiManager` (2,987) and `SyncWindows` (1,208), and each refuses at its constructor's
    `super(title)`, so `a non-image top-level window` goes 21 → **24**. #317's two arrivals
    split across two entries; these three do not split at all.

    **And the thirteenth entry of this vocabulary is now also a menu row's backing class,
    which is the first time that has been true of any of them.**
    `ij.plugin.frame.RoiManager` was declared by #288 for `Image ▸ Overlay ▸ From ROI
    Manager` and `To ROI Manager`; as of this ticket the class's own row is one entry below
    it, waiting on the window it is. Measured against `command-inventory.tsv`'s 609 distinct
    backing classes, exactly one of this table's names is a row's class and that is it. So
    the queue now holds a two-step dependency and has no way to show one — it ranks
    mechanisms and has no edges — and two of its entries cannot be paid in either order.
    `tests/test_analyze_tools_rows.py` derives the intersection;
    `docs/wayfinder/analyze-tools-rows.md` §2.

    The refusal's own sentence therefore may not name its class: `mechanism_named` takes the
    first pattern that matches and these patterns are asserted disjoint, so quoting
    `ij.plugin.frame.RoiManager` would file this row under the entry its own two customers
    use. That is `GenericDialog.SAME_ROW_ABSENT`'s rule with the reason inverted — there a
    row could not quote the mechanism it reaches second, here it may not quote the one it
    **is**.

    **95 with [#320](https://github.com/aseeber/PyFiji/issues/320): three rows, two arrivals,
    no new name — and the two land on two different entries, which is #317's shape rather
    than #329's.** `Plugins ▸ Macros ▸ Record...` makes `a non-image top-level window` 24 → 25
    and `Run...` makes `ij.macro.Interpreter` 5 → 6. The ticket's third row is
    `Plugins ▸ Macros ▸ Install...` and it **runs**, so it reaches this queue not at all.

    **And that third row is why the pair is worth a paragraph.** Every earlier entry here
    counted a ticket's rows and its arrivals as the same ticket's work; this one is the first
    where the row that did *not* arrive is the row whose class the tree already had.
    `ij1/macro_installer.py` has transcribed `install` since #65 with no label registered, so
    the ticket's cheapest row was the one with the most code behind it and the two refusals
    are the ones whose classes nobody had read. `docs/wayfinder/macros-rows.md` §1.

    **94 with [#406](https://github.com/aseeber/PyFiji/issues/406), and it is the first entry
    in this paragraph that goes *down*.** Every number above is a row ticket adding refusals:
    the queue has grown at every landing since it was invented, because a submenu ticket's
    ordinary outcome is to transcribe a class far enough to find out what it needs. This one
    subtracts, and it subtracts from the largest entry — `a non-image top-level window` 25 →
    24 — because #406 built `ij.plugin.frame.PlugInFrame` and `Image ▸ Adjust ▸ Line Width... `
    came back. One label of twenty-five, so the vocabulary entry keeps twenty-four customers
    and `test_no_declared_mechanism_is_dead_vocabulary` is not in play.

    **What the single label buys is the shape of the other twenty-four, and it is not the
    shape #406's body predicted.** That body reads the entry as *"`ij.plugin.frame.PlugInFrame`
    **is** the mechanism for most of the 25"*; derived off the sentences,
    `tests/test_plug_in_frame.py` §5 finds the 24 naming **seven** different window classes,
    with `PlugInFrame` at six and `ij.plugin.frame.Editor` at eight. So one vocabulary name
    covers seven mechanisms — `MECHANISM_NAMES` keys on what *kind* of thing is missing — and
    a ticket that built one of the seven could free only the labels that named it.

    That is what makes this queue the right instrument to watch the claim on: the entry will
    fall in groups of six, eight, three, two, two, two and one as each window class lands, and
    a fall of a different size means a sentence was pointing at the wrong class.
    `docs/wayfinder/non-image-windows.md` §3 is the argument for stopping at one.

    **96 with [#356](https://github.com/aseeber/PyFiji/issues/356), and it is the first entry
    in this paragraph where one class adds two labels to two different entries.** #320's three
    rows split across two entries as well, but one of its three ran; here both rows of
    `ij.plugin.Compiler` refuse, `a non-image top-level window` goes 24 -> 25 and
    `ij.gui.MultiLineLabel` arrives at 1.

    **The new name is the first entry this table has gained for an absence that was already
    written down.** `ij1/generic_dialog.py` has carried `MultiLineLabel` as a named absence
    since [#167](https://github.com/aseeber/PyFiji/issues/167) -- `addMessage` with a newline
    in it builds a `Canvas` that measures its own lines -- and until this row nothing in the
    backlog stopped there. So the vocabulary grew because a *row* arrived at a gap, not
    because a gap was discovered, which is #324's shape one layer earlier: that ticket named
    the growth pass the same way, and this row stops one rule above it.

    **And the promise fails for this label the way it fails for `ij.process.FHT`'s**: landing
    `MultiLineLabel` alone does not turn `Compiler...` green, because the growth pass is
    behind it at 262 px against 101. The refusal's own sentence says so, in words chosen not
    to spell the other entry's pattern -- `test_the_patterns_are_disjoint_over_every_live_refusal`
    is what would catch it if they had been.
    """
    failures, printed = _queue_findings(monkeypatch)
    assert failures == 0
    live = cs.live_refusals()
    counts = [int(line.split()[0]) for line in printed.splitlines()
              if line.strip()[:1].isdigit()]
    # **98 -> 101 with [#380](https://github.com/aseeber/PyFiji/issues/380)**, three labels on
    # one new entry: `ij.plugin.ScreenGrabber`'s whole class answers `java.awt.Robot`, which
    # enters the queue at three rows. The three sentences differ from each other -- what each
    # row does before it reaches `:48` or `:78` is not the same -- and all three match exactly
    # one `MECHANISM_NAMES` pattern, which
    # `test_the_patterns_are_disjoint_over_every_live_refusal` is what checks rather than this.
    # **98 -> 97 with [#352](https://github.com/aseeber/PyFiji/issues/352), and it is the
    # first entry in this docstring where a label leaves this queue by having its mechanism
    # *paid*.** `Process > FFT > FFT` waited on `ij.process.FHT` from #324; that transform
    # landed for two other rows of the same submenu and the label was built in the same
    # commit. Every arrival above is a class being transcribed and leaving its unbuilt arms
    # here; this is the reverse trip, and the name went with it -- `MECHANISM_NAMES` 35 to 34,
    # the first fall that table has recorded. What the row did **not** do is turn green on its
    # own, which the paragraph two above predicted of it for a reason that had itself gone
    # stale: see `docs/wayfinder/fft-invariant-rows.md` §6.
    # **100 -> 102 with [#333](https://github.com/aseeber/PyFiji/issues/333), and it is the
    # first arrival here that lengthens no entry by more than one and creates none.** `File >
    # Save As`'s two invariant rows join two entries that already existed --
    # `IJ.getDirectory's unbuilt arms` and `a non-image top-level window` -- one row each. Every
    # earlier note in this comment is a class arriving with its rows together or a name leaving;
    # this is the queue growing by two rows and zero names, which is what the ranking is *for*:
    # the two mechanisms it makes more valuable are ones somebody else's ticket will pay.
    # **102 -> 103 with [#336](https://github.com/aseeber/PyFiji/issues/336), one row onto one
    # entry that already existed.** `Image > Stacks > Tools  > Insert...` joins `a modal
    # message box`, and it is the *only* one of that ticket's two rows to arrive here: its
    # sibling under the same submenu at the same tier runs, because the arm its own reference
    # measured is `IJ.error` and not `IJ.showMessage`. So a ticket answering two rows added one
    # here -- the first split pair this comment records.
    # **103 -> 104 with [#334](https://github.com/aseeber/PyFiji/issues/334), one row onto the
    # same entry, and it is the first row to reach that entry by a different door.** `a modal
    # message box` has three declared sites (`tools/mechanism_reach.py`) and until now every
    # label behind it named one of them: `IJ.showMessage`, three times over
    # `SimpleCommands.java`, `StackInserter.java` and `GelAnalyzer.java`. `File > Open Next`
    # names `ij.gui.YesNoCancelDialog` instead -- a box with three answers and no default to
    # accept, where the other three are notices with one.
    #
    # So a mechanism entry that looked like one absent widget is two, filed together because
    # both are a raw modal `java.awt.Dialog`. That is the ranking working rather than a
    # mis-filing: whoever pays this entry pays both, and the site list said so before any row
    # arrived to prove it -- the third site had been declared since the table existed with
    # nothing behind it.
    # **101 -> 103 with [#315](https://github.com/aseeber/PyFiji/issues/315)**, two labels
    # split across two entries and one of them new: `Help ▸ About ImageJ...` opens
    # `an unmeasured Java2D advance` at one row, and `Help ▸ Refresh Menus` is a *third* row on
    # `a menu bar that gains a row after the build`, which had carried `Plugins ▸ Shortcuts`'
    # two since this table existed. So one ticket moved the vocabulary and an existing entry at
    # once, which neither #319 nor #380 did.
    # **106 -> 107 with [#413](https://github.com/aseeber/PyFiji/issues/413), one row onto an
    # entry that had exactly one, and it is the first arrival at `GenericDialog.addTextAreas`
    # since that entry existed.** `Process ▸ Filters ▸ Convolve...` stops at
    # `Convolver.java:81` on the same widget `Analyze ▸ Calibrate...` has waited on since
    # #301, and the two classes share nothing else: one is 486 lines of curve fitting behind
    # a two-column editor of measured means, the other is 461 lines of convolution behind a
    # kernel typed into the same editor.
    #
    # It adds nothing to `sources` below, because the sentence is
    # `generic_dialog.GenericDialog.TEXT_AREAS_ABSENT` **itself** rather than a restatement of
    # it — both rows borrow that class's own constant, so both cite `GenericDialog.java` and
    # the widget's description cannot drift between them. That is the entry above's shape a
    # second time (*"one row joined a mechanism without moving a file"*), and the difference
    # is that this one could not have moved a file: two rows quoting one object have one
    # citation between them by construction.
    #
    # A mechanism gating one row is the cheapest kind in this queue to mistake for an
    # incident, and this is the reading that says it was not.
    # **107 -> 108 with [#338](https://github.com/aseeber/PyFiji/issues/338)**, one row onto
    # the queue's **largest** entry, which is the opposite of the two above: #315 moved the
    # vocabulary and an entry at once, #413 arrived at an entry holding exactly one.
    # `Plugins ▸ Shortcuts ▸ List Shortcuts` is a third label on `a non-image top-level
    # window` from a third file, beside `image_info`'s and `thread_lister`'s, and the entry
    # was already the one this queue would pay first.
    #
    # It adds nothing to `sources` below either, and for the **opposite** reason to #413's:
    # that sentence borrowed `GenericDialog`'s own constant, so two rows had one citation by
    # construction. This one cites `CommandLister.java:83` — its **own** class's line, which
    # is the ordinary case the rule was written for — and `CommandLister.java` is a file no
    # sentence in this queue cited before. The count of files moves and the count of
    # *classes with a rule of their own* does not.
    #
    # **108 -> 109 with [#431](https://github.com/aseeber/PyFiji/issues/431)**, and it is
    # #413's shape exactly rather than #338's: `Image ▸ Transform ▸ Rotate... ` is the
    # **second** label on `GenericDialog.addSlider`, beside `Process ▸ Math ▸ Gamma...`, and
    # its sentence is `generic_dialog.GenericDialog.SLIDER_ABSENT` — the dialog's own
    # constant, borrowed the way #413 borrowed `TEXT_AREAS_ABSENT`. So the queue gains a row
    # and `sources` below gains nothing: two rows, one citation, by construction.
    #
    # The two mechanisms that gate a widget now gate two rows each, which is the first time
    # this queue has held a *pair* of pairs — and it is the argument for pricing a mechanism
    # rather than a row: one measured `java.awt.Scrollbar` turns two rows green.
    #
    # **109 -> 119 with [#449](https://github.com/aseeber/PyFiji/issues/449)**, and it is the
    # largest single arrival this queue has ever had — ten labels at once, all on
    # `ij.io.SaveDialog`, which goes from the one row it has held since #106 to eleven and
    # becomes the queue's **second** entry behind `a non-image top-level window`.
    #
    # The ten are `File ▸ Save As`' other `ij.plugin.filter.Writer` rows, and what put them
    # here is a correction rather than a transcription: all eleven arms of `FileSaver` open at
    # `getPath`, so the writer class each of them eventually calls is one statement past a
    # chooser and a click never reaches it. The ten sentences this port shipped named those
    # writers. #338's paragraph is about a row joining the largest entry from a third file;
    # this is ten rows joining a **one-row** entry from the file that entry already cited, so
    # `sources` gains nothing — `FileSaver.java` has been in the set since #305.
    #
    # It is also the clearest case yet for reading this number the way the pane's docstring
    # says to. Ten labels here is **not** ten rows that turn green: behind the chooser each
    # one meets its own encoder, and only `Tiff...` has a built one. `PlugInFilterRunner`'s
    # 105-to-1 is the precedent and this is the same shape measured in advance rather than
    # after the fact — `docs/wayfinder/writer-rows.md` §6.
    #
    # **119 -> 120 with [#318](https://github.com/aseeber/PyFiji/issues/318)**, one label —
    # `Image ▸ Overlay ▸ Labels...` — under a name no entry here had, `an overlay's label
    # properties`. It is the first arrival since #307 whose mechanism is neither a class nor a
    # widget but an **ADR 0007 consequence**, and only the second ever: `a processor-level
    # threshold` is the other, and both are fields this project decided live somewhere ij1 did
    # not put them.
    #
    # It is also the first arrival that makes the queue's own ranking say something about a
    # *submenu*. `Image ▸ Overlay` now holds nine of these 120 across five names, and the two
    # that write the same `Analyzer.drawLabels` static are filed apart on purpose:
    # `Overlay Options...` under `ij.gui.RoiProperties`, because it stops at a dialog, and this
    # one under the properties, because it stops at the values.
    #
    # `sources` gains **two**, and the pair is `About ImageJ...`' shape exactly:
    # `OverlayLabels.java` because the refusing class is the sentence's subject and the
    # sentence has to say which statements read and write the five, and `Overlay.java` because
    # the fields themselves are declared in somebody else's class and a reader who wants to
    # see what is missing has to be sent there. `ImageRoi.java`'s rule does not exempt the
    # second: PyFiji **has** lines of `ij.gui.Overlay` — `ij1/overlay.py` is 280 of them — so
    # there is a file to point at, which is the whole difference.
    #
    # **120 -> 123 with [#451](https://github.com/aseeber/PyFiji/issues/451)**, three labels
    # under a name that was already the queue's largest — `a non-image top-level window` — so
    # the alphabet does not move and the ranking does. It is the largest single arrival this
    # entry has had, and the three are **one window**: `Brightness/Contrast...`,
    # `Window/Level...` and `Color Balance...` are `ij.plugin.frame.ContrastAdjuster` at three
    # arguments, and its `run(String)` re-titles a `java.awt.Dialog` its own constructor has
    # already built. So three labels here are three *rows that turn green together* and not
    # three windows — the inverse of #449's ten, where one chooser turned out to have ten
    # different encoders behind it.
    #
    # `sources` gains **one**, `ContrastAdjuster.java`, and the sentence names
    # `ij.plugin.frame.PlugInDialog` with no line at all. That is #335's rule holding for the
    # third and fourth and fifth time — a row stopping **at** the superclass's call names the
    # class without a number — and `ImageRoi.java`'s reason underneath it: PyFiji has no line
    # of `PlugInDialog` to send a reader to, where `ui/plug_in_frame.py` is 200 lines of the
    # sibling class and is not what these rows extend.
    #
    # **123 -> 124 with [#447](https://github.com/aseeber/PyFiji/issues/447), and `sources`
    # does not move.** `Image > Transform > Translate...` borrows
    # `generic_dialog.GenericDialog.SLIDER_ABSENT` itself rather than copying its words, so the
    # queue gains a row and no citation: two labels, one sentence, one source, by construction
    # — #431's shape exactly, one submenu row along.
    #
    # It is also the arrival that found the ordinal hazard in this queue's neighbourhood.
    # #431's comment in `generic_dialog.py` called `Rotate... ` *the second label* on
    # `GenericDialog.addSlider` when the mechanism already had three, because `Gamma...` and
    # `Remove Outliers...` name that method in sentences of their own. The mechanism's labels
    # and a sentence's labels are two counts; `tests/test_translator.py` asserts both as sets,
    # which is the shape an ordinal cannot have.
    #
    # **124 -> 125 with [#339](https://github.com/aseeber/PyFiji/issues/339), and `sources`
    # gains `PluginInstaller.java`.** `Plugins > Install... ` joins `ij.io.SaveDialog`, which
    # goes from twelve labels to thirteen and stays the queue's second-largest entry behind
    # `a non-image top-level window`. What is worth reading here is *which* entry it joined:
    # #315's residue had this row pre-assigned to `a menu bar that gains a row after the
    # build`, on the true observation that `PluginInstaller.java:97` is that mechanism's third
    # ij1 door. The row never reaches it — `install`'s destination fork falls through to a
    # **second** chooser at `:86`, eleven lines above — so a pre-assignment made from a call
    # graph put the row in the wrong queue, and only driving the fork per filename could tell.
    # `plugin_installer.DESTINATION_SHAPES` is that drive; `docs/wayfinder/install-row.md` is
    # the reading.
    #
    # **125 -> 126 with [#409](https://github.com/aseeber/PyFiji/issues/409), and `sources`
    # gains `ZAxisProfiler.java` while re-citing `Analyzer.java`.**
    # `Image > Stacks > Plot Z-axis Profile` joins
    # `ResultsTable.setDefaultHeadings`, which goes from one label to two — and the second one
    # is from a submenu nobody would have filed under *measurement*. That is the reading worth
    # keeping: the row was expected to name `ij.gui.Plot`, 4,440 lines it constructs at
    # `ZAxisProfiler.java:105`, and the statement that actually stops it is
    # `analyzer.saveResults(stats, roi)` three methods above, whose first line reaches the
    # sparse heading write. The table it writes into is a **local the method discards** —
    # `isPlotMaker` is true on every click, so `showResults` is false and `rt.show` is never
    # called — so the mechanism this row waits on is one whose entire product it throws away,
    # and the queue was ranking without it. `docs/wayfinder/z-axis-profile-rows.md` §1 has the
    # account; the sentence cites `Analyzer.java` rather than `ZAxisProfiler.java` for the
    # reason the paragraph below gives.
    # **126 -> 127 with [#452](https://github.com/aseeber/PyFiji/issues/452)**, one label on
    # the entry that was already the largest. The cited file is `ThresholdAdjuster.java`, the
    # refusing class's own, so the paragraph below is unaffected — this arrival is the plain
    # case, and it is worth saying which ones are: a row whose refusal stops in its own class
    # adds to the queue's size and nothing to the spread of files the queue names.
    # **127 -> 128 with [#354](https://github.com/aseeber/PyFiji/issues/354)**, one label on
    # `GenericDialog.addCheckboxGroup`, which goes from three rows to **four** — and the
    # cited file is `CalibrationBar.java`, the refusing class's own, so this is #452's plain
    # case a second time. What is not plain is the widget: four rows now stop at one
    # `GenericDialog` call and no two of them ask it for the same grid — `addCheckboxGroup(5,
    # 2, ...)` for `Analyze Particles...`, `(2, 2, ...)` for `Plots...` with four labels and
    # `(2, 2, ...)` here with **three**, so the smallest of the four is the one whose grid has
    # an empty cell. An entry that is ranked by row count is not ranked by how much of the
    # widget its rows need.
    # **128 -> 129 with [#410](https://github.com/aseeber/PyFiji/issues/410)**, one label on
    # `ij.io.SaveDialog`, which goes from eleven rows to **twelve** and is now the largest
    # entry in the queue by five. The cited file is `AVI_Writer.java`, the refusing class's
    # own, so this is #452's plain case a third time — and it is the case that shows what the
    # plainness costs a reader. The other eleven are `ij.plugin.filter.Writer` at eleven
    # arguments, so the entry looked like one class's row count; this twelfth is a different
    # class, and the number it moves does not say that the eleven are one `arg.equals` chain
    # and this one is 631 lines whose every byte already agrees with ij1. A queue ranked by
    # row count ranks what a mechanism *unblocks*, not what is behind each row.
    # **129 -> 130 with [#408](https://github.com/aseeber/PyFiji/issues/408)**, one label on
    # `ij.io.SaveDialog`, which goes from twelve rows to **thirteen** and stretches its lead
    # to six. The cited file is `XYCoordinates.java`, the refusing class's own, so this is
    # #452's plain case a fourth time — and it is the first arrival on this entry from
    # **`Analyze`**. The twelve are `ij.plugin.filter.Writer`'s eleven and `AVI_Writer`'s
    # one, all of them `File ▸ Save As`; the entry also holds `File ▸ Save` and
    # `Plugins ▸ Install...`, so it was never one submenu's, and this row is the third place
    # in the tree to reach it and the first outside `File` and `Plugins`. Twelve rows of one
    # submenu read as a submenu waiting on a chooser;
    # `Analyze ▸ Tools ▸ Save XY Coordinates...` says it is the *verb* and not the location.
    #
    # It is also the first row on this entry whose class opens the chooser **twice**, at
    # `:86` and at `:144`, one per door — so the row count still moves by one where the
    # statements behind it moved by two. #410's paragraph above says a queue ranked by row
    # count ranks what a mechanism unblocks rather than what is behind each row; this row is
    # that sentence read the other way, because landing the chooser unblocks **one** of its
    # two doors and `ij1/xy_coordinates.py`'s `NOT_TRANSCRIBED_SENTENCE` says which.
    # **130 -> 131 with [#450](https://github.com/aseeber/PyFiji/issues/450)**, one label on
    # `ij.io.SaveDialog`, which goes from fifteen labels to **sixteen**, thirteen of them
    # `File ▸ Save As`. Those two figures are read off `cs.live_refusals()` by
    # `tests/test_xy_writer.py` and are deliberately not an ordinal continuing the paragraphs
    # above: #410's *"eleven rows to twelve"* counts this submenu and #339's *"twelve labels
    # to thirteen"* counts the entry, so the sequence of numbers in this comment is two
    # series interleaved and a new one added by eye would join whichever the reader guessed.
    # The cited file is `XYWriter.java`, the refusing class's own, so this is #452's
    # plain case a fifth time, and it is the first arrival that is plain twice over: the
    # chooser is the row's *only* gap. #410's row had 631 lines of agreement behind it and
    # #408's had a second mechanism standing in front of the chooser on one of its two doors,
    # and both paragraphs above are about the queue's number saying nothing of either. This
    # one is the control for them — `File ▸ Save As ▸ XY Coordinates...` is sixty-five lines
    # with one fork and nothing else missing, so its `+1` is the whole truth about it, and the
    # two `+1`s above it are the same increment meaning something else.
    #
    # The fourteen are `ij.plugin.filter.Writer`'s eleven, `AVI_Writer`'s one, this one — all
    # `File ▸ Save As` — and `XYCoordinates`' one in `Analyze ▸ Tools`, plus `File ▸ Save` and
    # `Plugins ▸ Install...` on the same entry. Two rows of this queue are now labelled
    # *XY Coordinates* in two different submenus, backed by two unrelated classes, waiting on
    # the same chooser and writing files that share neither a format nor a delimiter.
    # **131 -> 132 with [#430](https://github.com/aseeber/PyFiji/issues/430)**, one label on
    # `ij.io.SaveDialog`, which goes from sixteen labels to **seventeen**, fourteen of them
    # `File ▸ Save As`. Both figures are read off `cs.live_refusals()` by
    # `tests/test_roi_writer.py` and are, again, not an ordinal continuing the paragraphs
    # above — the warning #450 wrote there holds unchanged and is the reason this arrival
    # states two derived numbers instead of one position in a sequence.
    #
    # What this row adds to the four paragraphs above is a reading about the queue's **unit**
    # rather than its size. #410's row had 631 transcribed lines behind its chooser, #408's had
    # a second mechanism in front of it, #450's had sixty-five lines and one fork. This one has
    # 479 lines behind it that were transcribed, measured and green **three hundred tickets
    # ago** — `ij1/roi_encoder.py` is #123 — so the whole of what stood between the label and
    # the file was `:42` and a door. A queue ranked by rows says nothing about that either,
    # and the honest form of the claim is the one #410's paragraph already gives: the number
    # counts what a mechanism would unblock, and never what is behind any one of them.
    #
    # The cited file is `RoiWriter.java`, the refusing class's own, so #452's plain case a
    # sixth time — and the second consecutive one, which is the first time that has happened.
    # **132 -> 133 with [#373](https://github.com/aseeber/PyFiji/issues/373)**, one label on
    # `ij.io.SaveDialog`, which goes from seventeen labels to **eighteen**, fifteen of them
    # `File ▸ Save As`. Both figures are read off `cs.live_refusals()` by
    # `tests/test_measurements_writer.py`, two derived numbers and not a position in a
    # sequence — #450's warning, held for a third arrival running.
    #
    # What this one adds is a reading about **which entry** a row joins, which none of the
    # five paragraphs above had to think about. `MeasurementsWriter.save` reaches
    # `ij.text.TextWindow` at `:18` and `ij.text.TextPanel` at `:21` before it reaches a
    # chooser at `:39`, so the label could have gone to *a non-image top-level window* — the
    # entry with 32 labels that `text_writer`, one props line down, is on. It is here because
    # `TextPanel.saveAs` opens a `SaveDialog` at `TextPanel.java:1022` and another at `:1041`:
    # all three arms end at this mechanism and the window only picks which one. A queue whose
    # unit is *the mechanism a row waits on* has to answer that question per row, and this is
    # the first row in it where two entries were both true and one was nearer.
    #
    # The cited file is `MeasurementsWriter.java`, the refusing class's own, so #452's plain
    # case a seventh time and the third consecutive one.
    #
    # **133 -> 134 with [#355](https://github.com/aseeber/PyFiji/issues/355)**, one label on
    # `GenericDialog.addSlider`, which goes from four labels to **five** over **three**
    # sentences. Both figures are read off `cs.live_refusals()` and
    # `executer.MECHANISM_GAPS` by `tests/test_circular_roi_maker.py`; the sentence/mechanism
    # pair is the one #431 got wrong by treating the smaller as the larger, and the comment in
    # `generic_dialog.py` that named it *"four labels over two sentences"* was itself wrong
    # about the smaller number when #355 measured it.
    #
    # **The cited file is `GenericDialog.java` and the refusing class is
    # `ij.plugin.CircularRoiMaker`**, so this is *not* #452's plain case — it is the borrowed
    # sentence, `rotator`'s and `translator`'s shape, where the refusal object belongs to the
    # widget's class and three rows share it by identity. Three consecutive plain cases end
    # here, and the reason is worth one line: a row that refuses at somebody else's statement
    # cannot cite its own file without saying something false.
    #
    # **134 -> 135 with [#367](https://github.com/aseeber/PyFiji/issues/367)**, one label on a
    # **new** entry: `ij.gui.ShapeRoi`, the first name this vocabulary has taken from `ij.gui`
    # since `ImageRoi` and the first whose absence ADR 0007 §6 did not decide. So this is not
    # the entry above's borrowed sentence and not #452's plain case either -- it is the
    # arrival of a name, which the five paragraphs above have between them seen twice.
    #
    # **The cited file is `Grid.java` and the refusing class is `ij.plugin.Grid`**, which is
    # #452's plain case after all -- the sentence names `Grid.drawGrid:127` and the object it
    # cannot build in the same clause, and the class whose file that is, is the class whose
    # row refuses. What is unusual is one statement earlier: the refusal is reached from
    # `showDialog:182`, above the dialog, so the file a reader is sent to holds both the
    # statement that stops and the statement that already changed the image.
    #
    # **135 -> 136 with [#389](https://github.com/aseeber/PyFiji/issues/389)**, one label on
    # `ij.gui.ProfilePlot`, which goes from three labels to **four** — and it is the cheapest
    # shape this queue has: no entry added, no sentence borrowed, a name #290 paid for and
    # #325 reused. Set beside the paragraph above, the pair is the two ends of what a
    # `NeedsMechanism` landing can cost the vocabulary: #367 had to name `ij.gui.ShapeRoi`
    # and this one names nothing at all.
    #
    # **The cited file is `StackPlotter.java` and the refusing class is
    # `ij.plugin.StackPlotter`**, so #452's plain case an eighth time. What the sentence adds
    # is a *second* line of the same file: `run:65` is the statement that stops and `:58-63`
    # is the `imp.setPosition` one statement above it, so a reader sent to that file finds
    # the refusal and the write the row has already made, in the same loop body. #367's entry
    # above records the same shape one statement apart and across two methods; this is the
    # tightest instance of it in the queue.
    #
    # **136 -> 137 with [#445](https://github.com/aseeber/PyFiji/issues/445)**, one label on
    # `java.awt.Graphics2D's own rasterisation`, which goes from one label to **two** — the
    # second time running that a landing costs the vocabulary nothing, and the first that
    # takes a name *out* of `mechanism_reach.NARROW` by arriving. The paragraph above calls
    # the #389 shape the cheapest this queue has; this one is the same price with a
    # consequence, because a mechanism reached by exactly one label was narrow by
    # construction and a second label is what ends that.
    #
    # **The cited file is `ImageProcessor.java` and the refusing class is
    # `ij.plugin.filter.StackLabeler`**, which is *not* #452's plain case and is the third
    # departure from it. The sentence has to cite the file the arm stops in, and the arm
    # stops in a method of a different class: `dialogItemChanged:158` calls
    # `ip.getStringWidth(...)` and the statement that cannot be transcribed is
    # `ImageProcessor.java:1602-1610`'s `max`. So a reader sent to the cited file finds the
    # rasteriser and not the row — the inverse of the two entries above, where the cited file
    # held both the refusal and the write.
    #
    # **137 -> 132 with [#482](https://github.com/aseeber/PyFiji/issues/482), and it is the
    # first fall this total has recorded that is larger than one.** Every entry above is an
    # arrival. `ij.io.SaveDialog` was built, and the eighteen labels behind it left the queue
    # together: four run, one became `an unbuilt arm`, and thirteen re-entered under other
    # names — ten on nine new encoder entries and three on names this table already had. So a
    # ticket that paid one mechanism moved this number by five, not by eighteen, and the
    # difference between those two figures is the whole of what the queue counts.
    #
    # **132 -> 131 with [#483](https://github.com/aseeber/PyFiji/issues/483)**, one label off
    # `a non-image top-level window` — `Plugins ▸ Shortcuts ▸ List Shortcuts`. A mechanism
    # ticket whose entry holds five labels naming the class it built and which frees one of
    # them, for the reason `tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` derives: the other
    # four each say in their own sentence that the class is not all they wait on.
    #
    # **131 -> 132 with [#369](https://github.com/aseeber/PyFiji/issues/369)**, one label on
    # `ij.gui.HistogramWindow`, which goes from one label to **two** — the third *arrival*
    # running that a landing costs the vocabulary nothing, and the second whose name had
    # exactly one label before it. The two entries between it and #445 are both falls and
    # neither interrupts that run: #482 added nine names while freeing eighteen labels, and
    # #483 above freed one label and added none. It is #445's shape with the consequence removed: that entry took a
    # name *out* of `mechanism_reach.NARROW` by arriving, and this one does not, because the
    # narrowness there is about the **sites** a name is reached through and both labels reach
    # `ij.gui.HistogramWindow` at the same constructor. So a second label ends a
    # one-label narrowness and leaves a one-site narrowness standing, which is the two halves
    # of `NARROW` separating for the first time.
    #
    # **What is new is that the entry named this row in advance.** #301 wrote
    # `ij.gui.HistogramWindow` for `Analyze ▸ Distribution...` and its comment reads
    # *"`Analyze > Histogram` (#369) is the second row on the same name and is not #301's to
    # build"* — so this is the first arrival in this block discharged against a queue position
    # written down by number before anybody took the ticket.
    #
    # **The cited file is `Histogram.java` and the refusing class is `ij.plugin.Histogram`**,
    # so #452's plain case a ninth time — but the sentence cites **three** lines of it rather
    # than one, `:85`, `:143` and `run:80`, because the row reaches this mechanism at two
    # unrelated statements and only the third is a window. A reader sent to the cited file
    # finds the refusal, and above it the read and the write of a public static belonging to
    # the class that is missing.
    #
    # **132 -> 133 with [#407](https://github.com/aseeber/PyFiji/issues/407)**, one label on
    # `java.awt.Graphics2D's own rasterisation`, which goes from two labels to **three**.
    # #445 above was the arrival that took that name out of `mechanism_reach.NARROW`; this
    # one costs the vocabulary and the narrowness both nothing, which is the cheapest
    # arrival shape this queue has and the fourth running.
    #
    # **The cited file is `ImageProcessor.java` and the refusing class is
    # `ij.plugin.SurfacePlotter`**, so #445's departure from #452's plain case a second
    # time and for the same reason: the arm stops in a method of a different class.
    # `drawAndLabelAxis:303` calls `ip2.drawString(s, …)` and the statement that cannot be
    # transcribed is `ImageProcessor.java:1425-1435` into `drawString2` at `:1439-1467`.
    #
    # **What is new is the arm the row's own committed cell describes.**
    # `command-effects.tsv:358` drove this row with every checkbox clear, so `Draw_Axis`
    # was off and no `drawString` was reached — and PyFiji reproduces that cell's 530x585
    # pixels byte for byte on both ADR 0014 specimens while refusing the click. Every
    # other entry in this block refuses a row whose reference it also cannot reproduce.
    #
    # **133 -> 134 with [#375](https://github.com/aseeber/PyFiji/issues/375)**, one label on
    # `a listener registry`, which goes from **one** label to two. That entry is the last in
    # `MECHANISM_NAMES` still holding a single row, so this is the first arrival in the block
    # to end a name's solitude rather than to lengthen a queue that already had one — and
    # `ij1/event_listener.py`'s sentence, written for `Plugins > Utilities > Monitor Events`,
    # turns out to have described a second row exactly: *four* registries there, **seven**
    # here, and neither row can be built until something publishes an ij1 event.
    #
    # **The cited file is `Orthogonal_Views.java` and the refusing class is
    # `ij.plugin.Orthogonal_Views`**, so #452's plain case a tenth time — and the plainest of
    # the ten, because the arm is not a method of another class at all: `addListeners:168-177`
    # is eight statements of the refusing class's own file, reached unconditionally at
    # `run:110`.
    #
    # **What is new is that the sentence says in as many words that paying it is not enough.**
    # `setOverlay:777` is `new ShapeRoi(path)`, reached three times per redraw, so this label
    # will move to `ij.gui.ShapeRoi` rather than leave the queue the day the registries land.
    # `docs/wayfinder/text-window.md`'s corrected rule is what that is an instance of — a
    # group's size is an upper bound and a fall is the number of its sentences that name the
    # class **and nothing else** — and this is the first sentence written to be counted that
    # way on the day it arrived rather than re-read as one four tickets later.
    #
    # **134 -> 133 with [#493](https://github.com/aseeber/PyFiji/issues/493)**, and it is the
    # first entry in this block that is a *departure* rather than an arrival: every line above
    # records a label joining the queue, and this one records `Plugins ▸ Shortcuts ▸ List
    # Commands` leaving it because `ResultsTable.show` was built.
    #
    # **One label left and the queue's alphabet grew by four**, which is the arithmetic a
    # reader of this block would not predict from any line above it. `a displayed ResultsTable`
    # held seven labels; paying it freed one and separated the other six onto six names, four
    # of them new. So a fall of one in this figure came with a rise of four in
    # `len(MECHANISM_NAMES)` — the two numbers move independently and this is the sharpest
    # case of it the queue has had. `tests/test_analyze_tools_rows.py` pins the other one.
    # **133 -> 126 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, the largest
    # single-ticket fall this figure has had and the second departure in this block. Seven
    # labels leave: six rows of `ij.plugin.NewPlugin` and `Plugins ▸ Macros ▸ Edit...`, all of
    # them behind `ij.plugin.frame.Editor`, which is the third of the seven window classes
    # under `a non-image top-level window`.
    #
    # **Seven left the queue and the class's group fell by eight**, which is an arithmetic no
    # line above this one produces. The eighth is `Startup Macros...`, which stopped naming
    # ij1's `Editor` and started naming Fiji's Script Editor -- a *re-filing* inside one
    # mechanism entry, because `MECHANISM_NAMES`' pattern for that entry is an alternation
    # covering both. Its own committed cell is what said the sentence was wrong: `after = -`,
    # no `wins=` term, so no window ever entered `WindowManager`. A label can therefore leave a
    # class's group without leaving this figure, and nothing in this block had recorded that.
    #
    # `len(MECHANISM_NAMES)` is **unmoved at 48**, which is the opposite of #493's entry above
    # and worth the contrast: that ticket fell by one and grew the alphabet by four, this one
    # falls by seven and grows it by none. Everything `ij.plugin.frame.Editor` was standing in
    # front of was either already an entry (`ij.macro.Interpreter`) or below no row at all.
    #
    # **126 -> 120 with [#494](https://github.com/aseeber/PyFiji/issues/494)**, the third
    # departure in this block, and the first whose *alphabet* fell with it: six labels leave
    # `File ▸ Save As` — `Raw Data...`, `LUT...`, `Text Image...`, `PGM...`, `BMP...` and
    # `FITS...` — and `len(MECHANISM_NAMES)` goes **48 -> 43**. Every departure above this
    # one moved the alphabet the other way or not at all: #493 fell by one and grew it by
    # four, #495 fell by seven and left it unmoved. So all three arithmetics a departure can
    # have are now on the record, and the three entries are one screen apart.
    #
    # **Six labels left and five names did**, which is the same many-to-one #482 put into the
    # table nine tickets earlier and this is where it is paid: `Raw Data...` and `LUT...` both
    # named `ij.io.ImageWriter`, a header-less pixel write and a 768-byte palette through one
    # class, so the queue counted two rows against one name and freeing the name freed two
    # rows. `tests/test_writer.py` asserts the mapping is injective now, which is the property
    # that gap closing leaves behind.
    #
    # **What is new is a name that was never the gap.** `ij.io.ImageWriter` has been
    # transcribed whole in this tree since #89. What the two rows behind it actually lacked
    # was a `FileInfo` assembly and a palette flatten, both statements of `ij.io.FileSaver`
    # itself, and the mechanism was named for the class in *front* of those statements
    # because #290's ruling names a mechanism for what a row stops at, and what a reader of
    # the sentence sees is the encoder. That is the rule working and
    # it is also the cost of it: two labels sat in this queue under the name of a file with
    # nothing missing in it, and no instrument here could say so, because the queue grades a
    # sentence's *vocabulary* and never its truth. `docs/wayfinder/plain-writers-rows.md` §6
    # is the argument and #495's two wrong refusal sentences are the precedent it generalises.
    #
    # **The line the ticket drew is a property of the output and not of the class.** Ten
    # encoder entries arrived with #482 and four remained, each said to have a **compression
    # codec** between the pixels and the file. The six that left write bytes a transcription
    # can predict from ij1's source, which is why one reference could grade all six at once —
    # `docs/wayfinder/plain-writers-reference.tsv`, 681 cells over 62 cases, 681 agreeing.
    #
    # **[#517](https://github.com/aseeber/PyFiji/issues/517) measured the other half of that
    # line and two of the four encoder entries went.** Read at the branch rather than at the
    # class name, three of the four stop on `ImagePlus.flatten` before any codec, so two of
    # them re-filed onto that name — the first entries this vocabulary has retired by
    # **re-filing** rather than by a landing or a refutation. The rows did not move; only
    # which mechanism they name did, which is the same blindness this block's own first
    # paragraph is about, found from the other direction.
    #
    # **120 -> 119 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, and
    # `len(MECHANISM_NAMES)` unmoved at 43: `ij.plugin.frame.PlugInDialog` is the fourth of
    # the seven window classes under `a non-image top-level window` to be built, and
    # `Image ▸ Color ▸ Color Picker...` is the one of its six labels that comes back. A
    # departure that declares nothing and retires nothing is the ordinary case and it has not
    # happened since #406 — the three entries above are all extraordinary in one column or
    # the other, which is what made this one worth a line: the queue can fall without the
    # alphabet moving at all.
    #
    # **119 -> 113 with [#502](https://github.com/aseeber/PyFiji/issues/502)**, the fifth
    # departure in this block and the only one that **built nothing**. Six labels leave on a
    # measurement: `GenericDialog.showDialog` returns at `:1509-1512` before `pack()`, so
    # under the options string `tools/command_effects.js` drives every row with, ij1 lays
    # out **none** of the seven dialogs `GridBagLayout's column-growth pass` named. Four of
    # the seven run (`FFT Options...`, `Reduce Dimensionality...`, `Page Setup...`,
    # `Plots...`), two are `an unbuilt arm` (`Set Measurements...`,
    # `Analyze Particles...`), and the seventh, `Roi Defaults...`, moves to
    # `Toolbar.repaintTool` — the wall its own listener hits three statements in, on the arm
    # the cell records.
    #
    # `len(MECHANISM_NAMES)` is **unmoved at 43 and both terms moved**: one name retired and
    # one declared, which is a fourth arithmetic this block had not recorded. #493 fell by
    # one and grew the alphabet by four, #495 fell by seven and left it alone, #494 fell by
    # six and shrank it by five, #499 fell by one and left it alone. A **swap** is what
    # happens when a re-measurement moves one row from a mechanism that gates nothing to the
    # one actually in front of it.
    #
    # **And the entry that retired is the first here to go for naming nothing rather than
    # for being paid.** #378's two left because `ij.plugin.ScaleBar` built them; this one
    # left because `report_mechanism_queue`'s own promise — *one label here is one label
    # that runs the day that mechanism lands* — was false for all seven of its labels at
    # once. Four of the four `_refuse` call sites behind it were standing on statements #378
    # had already built, with their sentences re-aimed at a layout two lines below and the
    # call never moved. `docs/wayfinder/column-growth-rows.md` is the reading;
    # `tools/silent_arms.py`'s `ROW_EXPOSURE` 135 -> 141 is where the cost went.
    #
    # **113 -> 109 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, four labels, and it is
    # the sixth arithmetic this block has recorded: fell by four and the alphabet grew
    # by one. One entry retired for being **paid in full** -- the second ever, after
    # `ij.io.SaveDialog` -- and two declared, of which one took a label that had never
    # belonged to the retired entry at all. So a retirement, a re-filing and a
    # sharpening net to +1 on the alphabet while the queue falls by exactly the rows
    # that run, which is the pair of figures behaving as #482's entry says they should
    # and the #502 entry above says they need not.
    #
    # **106 -> 105 with [#507](https://github.com/aseeber/PyFiji/issues/507)**, one label,
    # and it is the **seventh** arithmetic: fell by one and the alphabet grew by **two**.
    # That is the widest gap between the two figures this block has recorded, and it is the
    # #502 shape pushed to its limit — one entry retired for naming nothing, three declared
    # for the three things its four labels actually stop at, and one of the four running.
    #
    # The entry is `ij.gui.MultiLineLabel` and it is the **second** to go for naming nothing
    # rather than for being paid. The first was `GridBagLayout's column-growth pass` two
    # paragraphs up, and the pair is worth reading as one finding: both were refusals raised
    # in `generic_dialog.layout`, both were walls in front of a **click**, and
    # `GenericDialog.showDialog`'s macro arm (`:1509-1512`) returns above both. So eleven
    # labels across two tickets were queued behind a layout their cells never asked for, and
    # the second seven of them were visible from the first — #502's own ruling names the
    # return statement that disqualifies them.
    #
    # Where the four went: `Compiler...` **runs**, and the other three re-file onto
    # `AVI_Reader's RIFF demuxer`, `IJ.saveAs` and `ResultsTable.saveAs`, each the place its
    # own macro arm actually stops. The last is this table's first entry whose class PyFiji
    # already has whole — the gap is eleven bytes of its output, not its absence.
    #
    # **105 -> 104 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, and the three
    # labels behind one name left it three different ways: `Measure` **runs**,
    # `Plot Z-axis Profile` re-files onto `ij.gui.Plot` one statement further down its own
    # loop, and `Measure Overlay` re-files onto `ImageStatistics.getCentroid` — a mechanism
    # it had been queued *past*, because `OverlayCommands.java:83` guards the `IJ.run(imp,
    # "Measure", "")` its filing was read off and the recorded precondition fails the guard.
    #
    # **104 -> 98 with [#509](https://github.com/aseeber/PyFiji/issues/509)**, six labels at
    # once and the largest fall this figure has had. All six **run**, none re-files, and the
    # six came out from under *two* names rather than one: `a modal message box` 4 -> 1 and
    # `ij.gui.ProfilePlot` 5 -> 2. One method did both, which is the ticket's finding — three
    # of the `ProfilePlot` labels reach `GelAnalyzer.show` before they reach anything that
    # wants a plot, and `gel_analyzer.py`'s own first paragraph had said so for ten tickets
    # while its `MENU_GAPS` said otherwise.
    #
    # **98 -> 96 with [#510](https://github.com/aseeber/PyFiji/issues/510)**, and the three
    # labels behind one name left it three different ways for the second time in three
    # tickets — but with a shape #508's three did not have. `Raw...` and `File ▸ Revert`
    # **run**; `TIFF Virtual Stack...` re-files onto `TiffDecoder.getTiffInfo`, which is the
    # first re-filing in this block to move a label **upwards**. Every other one named a
    # statement further down the same walk — `ij.gui.Plot` one statement lower in its own
    # loop, `ImageStatistics.getCentroid` a mechanism the row had been queued *past*. This
    # one names a call the row reaches **before** the class that was built, because building
    # the lower half is what proved the upper half was where it stopped. A refusal sentence
    # is evidence about the sentence, and that is now true in both directions.
    # **96 -> 91 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, and the five
    # labels left by two routes that this block has not seen combined before: four of them
    # (`Results... `, `Table... `, `Image to Results`, `Results to Image`) were four
    # *different* names under one English phrase and all four were built in one ticket,
    # while the fifth (`Save XY Coordinates...`) left because the name it had carried for
    # one ticket was measured and was not an absence. So the queue lost a whole group and a
    # single refuted row on the same commit, and the two are worth telling apart: the first
    # is the queue working, the second is the queue having been wrong.
    # **91 -> 90 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, one label
    # (`File ▸ Save`) on a built dispatcher — and the smallest movement this block records
    # against the largest movement its *vocabulary* has had in the same commit: three names
    # left and the queue fell by one, because the other two were re-filings rather than
    # landings. **The two counts are not the same quantity** and this is the clearest case of
    # that the block has: a name can leave while every row behind it stays, and a reader
    # taking `MECHANISM_NAMES`' delta as a count of rows freed would be out by two here.
    # **90 -> 87 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, three labels on
    # two names — `Add Image...` and `Image to Selection...` together on `ij.gui.ImageRoi`,
    # and `List Elements` on `OverlayCommands.listRois` — which is the **exact opposite** of
    # the entry above and lands two tickets after it. There the vocabulary fell by three while
    # the queue fell by one; here the queue falls by three while the vocabulary falls by two,
    # and both moves were landings. So neither delta bounds the other in either direction, and
    # the two tickets together are the proof: a name serving two rows frees two when it is
    # paid, a re-filed name frees none, and nothing about the number of names says which
    # happened. `docs/wayfinder/overlay-elements.md` carries the pair.
    # **87 -> 85 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, two labels on
    # two names, and the pair is the first in this block where the two rows left for
    # **different kinds of reason**. `Measure Overlay` left because
    # `ImageStatistics.getCentroid` was built -- the ordinary way. `NaN Background` left
    # because `a processor-level threshold` was **re-read**: nothing new was transcribed
    # under it, `ImageMath.java:179`'s latch says the threshold is read once from the
    # image's own processor, and ADR 0007's merge of the two stores was never a divergence on
    # that path. So one row was paid and one was refuted, and the vocabulary fell by two
    # either way.
    #
    # That makes #518 the **second** ticket to retire a name for naming nothing
    # (`Save XY Coordinates...`'s was the first, #516) and the first to do both in one
    # commit. The distinction matters to a reader of this number: a queue that falls because
    # work was done and a queue that falls because a sentence was wrong are the same
    # arithmetic and opposite evidence about how much is left.
    #
    # **83 with [#515](https://github.com/aseeber/PyFiji/issues/515)**, and the two that left
    # are `Plugins ▸ Shortcuts`' `Add Shortcut... ` and `Add Shortcut by Name... ` — one
    # class, one method, `Hotkeys.installHotkey`, where `byName` is the whole difference.
    # They are the first pair in this block declared **one mechanism in advance** and leaving
    # because the declaration was right: #306 gave the two labels one sentence on the grounds
    # that they *"converge on the same `Menus.installPlugin` call"*, and a reading wrong about
    # that would have landed one and left the other refusing.
    #
    # **The vocabulary does not fall with them**, which is new in this block too. The name
    # they carried — `a menu bar that gains a row after the build` — covered **four** labels
    # across two of ij1's run-time writers of a menu row, and #315 put the second there
    # arguing it *"names the widest form of that mechanism rather than the narrowest"*. #515
    # built the narrow half, so the name retired and `Refresh Menus` and `Install... `
    # re-filed onto `a menu bar rebuilt and replaced after the build`: one entry out, one
    # entry in, `MECHANISM_NAMES` flat. Every other movement this block records has the two
    # numbers falling or rising together.
    #
    # **83 -> 81 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, two labels on
    # one name — `Edit ▸ Selection ▸ Enlarge...` and `Image ▸ Properties...`, both on
    # `GenericDialog.addToSameRow`, both landing. Ordinary arithmetic, and the entry is here
    # for what the *name* did rather than for the count: it left because a ticket re-read its
    # own refusal sentence and found the sentence had priced an **arithmetic** as a
    # **measurement**. The flags are ten statements of `GridBagConstraints` inside
    # `ij.gui.GenericDialog`, a class this port already held two thousand lines of; what was
    # really missing was `arrange_grid` counting its columns with a constant.
    #
    # So this is the third way a name can leave — after *paid* and *named nothing* — and it
    # is neither: the name was real, the rows did wait on it, and it was **mis-priced**. The
    # distinction a reader of this number wants is the one #518's entry drew: work done
    # versus a sentence that was wrong. This is a third column, *work that was cheaper than
    # its own refusal said*, and the only general test for it is whether the absent lines can
    # be cited in ij1. For `addSlider`, `addTextAreas` and `addPanel`, still queued one
    # mechanism over, they cannot — what is missing there is a **peer size** no reading of
    # ij1 produces.
    #
    # **81 -> 80 with [#527](https://github.com/aseeber/PyFiji/issues/527)**, one label --
    # `Edit > Paste` -- and the entry is again about the *name* rather than the count. The
    # vocabulary is flat, as it was for #515, and for the opposite reason: there a name came
    # apart into a half that was built and a half that stayed, and here a name **left while
    # the mechanism it points at is still absent and still reachable**.
    #
    # `a floating paste selection` served two labels, `Paste` and `Benchmark`.
    # `ImagePlus.java:2970` is `if (IJ.isMacro())` and `tools/command_effects.js` drives every
    # row through `IJ.run`, which sets `macroRunning` -- so **both** committed cells measured
    # the arm with no floating selection in it, a plain `copyBits` into the selection.
    # Building that arm made `Paste` run and moved `Benchmark` one statement down, onto
    # `IJ.setAutoThreshold`; nothing is left in `live_refusals()` naming the canvas behaviour,
    # so the entry had to go or this file's *every declared name has a live refusal* clause
    # would have gone red.
    #
    # So this is the **sixth** way a name can leave, after paid, renamed, named-nothing,
    # never-missing and mis-priced: *the rows reached past it*. The first five mean stop
    # looking; this one means it is still there and nothing is asking.
    # `tools/port_barrier.py` is where it keeps being counted -- `ImagePlus.paste`'s clicked
    # arm is a refusing `def`, and a `do_command` click reaches it -- which is why the queue
    # falling here is not a claim that a canvas was built.
    #
    # **And the count had to be derived, because this ledger and the one in
    # `command_survey.MECHANISM_NAMES` had drifted apart.** The #525 entry above says *"the
    # third way a name can leave -- after paid and named nothing"*; that table's own note
    # says *"three kinds of exit were known here ... and this is a fourth"*, naming renaming
    # and never-missing and not mis-priced. **Neither list contains the other's last
    # member**, so both were short and each was written by somebody reading only their own.
    # Five, then, before this one. Two ledgers of the same taxonomy in two files is the
    # arrangement that produced it, and the cheap fix is not to merge them but to name the
    # other one when the number moves -- which both now do.
    #
    # **80 -> 79 with [#529](https://github.com/aseeber/PyFiji/issues/529)**, one label --
    # `Help > Refresh Menus` -- and the vocabulary is flat for the *third* consecutive entry
    # in this block, by a third route. #515's name came apart; #527's left while its mechanism
    # stayed absent; this one is **paid**, and its other row re-files, so one entry goes out
    # and one comes in exactly as #515's did. `a menu bar rebuilt and replaced after the build`
    # therefore arrived and departed inside two tickets, the shortest life any name in that
    # table has had.
    #
    # What a reader of this number should take from it is the *kind* of thing the successor
    # names. `Plugins > Install... ` did not move because every statement of
    # `PluginInstaller.install` now has a counterpart here -- #482 built the chooser, this
    # ticket built the rebuild -- and what is left in front of it is a **decision**: whether
    # PyFiji may write a file into the measured install's `plugins/` folder. So
    # `a plugins directory PyFiji may write into` is the first entry in the queue whose
    # subject nobody can build, only rule on, and a queue of 79 now contains one label that
    # a ticket cannot discharge without a human. That is a fourth column beside #518's two
    # and #525's third: *work that is finished and waiting on a ruling*.
    # **79 -> 77 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, two labels --
    # `File > Import > Text File... ` and `File > Save As > Text...` -- and the vocabulary is
    # flat for the *fourth* consecutive entry, by a fourth route. Both labels named
    # `a non-image top-level window`, the queue's largest entry; neither re-filed and neither
    # retired a name, because twenty other labels still name it. So this is the plainest of
    # the four shapes: rows paid, the name left standing because other rows still want it.
    #
    # **And the two did not wait on what the twenty wait on.** Each of their sentences named
    # something *past* the class -- the fourth constructor, and the two `saveAs` methods below
    # the `instanceof` -- which is the property `tests/test_text_window.py` §6 had already
    # pinned about four of the five labels on that class, and is what made these two the cheap
    # ones. The survivors are the rows whose sentence names the window itself, or a
    # collaborator the window has not got.
    # **76 with [#526](https://github.com/aseeber/PyFiji/issues/526)**: one label left, and
    # it is the only one of the four its retired mechanism gated that ran. The other three
    # re-filed, which is why the queue falls by one where the name fell by four.
    # **73 with [#537](https://github.com/aseeber/PyFiji/issues/537)**: three labels left on
    # one landing, out of **two** entries — `ij.plugin.frame.RoiManager`, which retired
    # whole and held two of them, and `a non-image top-level window`, which keeps nineteen
    # and held the third. The vocabulary falls 34 -> 33, one retired and none declared.
    #
    # So this is the first entry here where the queue falls by *more* than the retired
    # name's own group, and the cause is the shape #329 recorded and nothing had ever had to
    # count: the retired name was itself a menu row's backing class, and that row was filed
    # under the other entry. One landing, two entries, three rows.
    # **71 with [#535](https://github.com/aseeber/PyFiji/issues/535)**: two labels left on one
    # landing, out of **one** entry — `a non-image top-level window`, which keeps seventeen.
    # The vocabulary is flat at 33, none retired and none declared, and the *none declared* is
    # the entry worth reading: the ticket wrote `CompositeImage.getActiveChannels` into
    # `MECHANISM_NAMES`, derived this queue, and found the new entry would have counted zero
    # because the absence lives inside a row that now runs. It came out again.
    #
    # So this is the first entry here where a landing's own finding is a name that **did not**
    # join the vocabulary, and the invariant this assertion states is why it could not: every
    # row of the queue is a live refusal and every live refusal is a row, so a mechanism with
    # no refusing label has no row to be counted in and would make the two sides of this
    # equation disagree about nothing at all.
    # **70 with [#539](https://github.com/aseeber/PyFiji/issues/539)**: one label left, out of
    # one entry, and the entry **retires with it** — `Toolbar.repaintTool` gated exactly this
    # label and no other, so the vocabulary falls 33 -> 32 and the queue falls by the entry's
    # whole group. That is `report_mechanism_queue`'s standing sentence satisfied *exactly*
    # rather than as an upper bound: one label here, one label that runs.
    #
    # Every entry above is one of the other two shapes — a name retired while other rows
    # still wanted it (#526, #537) or rows paid under a name that stays (#528, #535). #537's
    # name also freed every label it gated, so the sentence was exact there too; what is
    # new here is that the group was a **single** label, so the queue's fall and the
    # vocabulary's are one and the same event with no second fact underneath either.
    # **69 with [#538](https://github.com/aseeber/PyFiji/issues/538)**: one label,
    # `Plugins > Utilities > Monitor Events...`, off a mechanism that gated two. The other
    # one did not re-file and did not move — `Orthogonal Views` names the same mechanism and
    # a disjoint set of registries — so this is the one shape #526's entry above could not
    # produce: the name is paid, the queue falls by one, and the vocabulary is flat because
    # the survivor still wants the *name* and no longer wants any of its sites.
    #
    # **It is also the first entry here where a paid name keeps its key**, which matters to
    # this assertion rather than to the queue: the equality holds because the survivor is
    # still a live refusal naming a live `MECHANISM_NAMES` key, and it would have broken on
    # a landing that retired the name while a second row still named it. Nothing in the tree
    # would have caught that — the two halves of this equality are counted from the same
    # table — so what protects it is the rule the retirement note states, that a name leaves
    # only when no label is left naming it.
    # **68 with [#548](https://github.com/aseeber/PyFiji/issues/548)**: one label,
    # `Analyze > Tools > Grid...`, out of a one-label entry that retires with it — the same
    # shape #539 produced two entries above, and the second time the queue's fall and the
    # vocabulary's (32 -> 31) are one event.
    #
    # **What is new is where the name's other readers were.** `ij.gui.ShapeRoi` is named by
    # six sentences in `src/pyfiji/`, five of which survive the landing untouched
    # (`duplicator`'s `cropRoi` edge clip, `resizer`, `roi_scaler`, and `roi.float_polygon`'s
    # two arms) — and not one of them is a `MENU_GAPS` label, so not one of them could keep
    # the entry alive. #538's entry above is the case where a *second refusing label* kept a
    # paid name; this is the case where five refusing **arms** of running rows could not. The
    # equality is what makes those two different: a queue row is a label, and an arm has none.
    #
    # **64 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, a third
    # one-label entry retired by being built, and the one of the three whose name was
    # read by **nothing else in `src/pyfiji/` at all** -- `file_saver._OTHER_FORMATS`
    # held the only spelling and it left with the arm. So the three cases are now a
    # second label keeping a paid name, five refusing arms failing to, and no other
    # reader at all; the equality holds across all three because it counts labels.
    # **64 -> 63 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, one label
    # out and none in: `Analyze > Tools > Synchronize Windows` runs, and the sentence it
    # leaves behind names `ij.gui.ImageCanvas`' mouse registry at a *site* rather than at a
    # label -- so the queue falls by one and the vocabulary does not move, which is #535's
    # rule ("a mechanism name is bought by a label") read from the side where nothing buys.
    # **63 -> 61 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, two labels
    # out and none in, on two entries that both retire -- the first time this equality has
    # been re-read across a *two-entry* landing. It holds for the reason it always does:
    # the sum is over `Counter(mechanism_named(s) for s in live.values())`, so a label that
    # leaves takes its row out of exactly one bucket, and two labels on two buckets is two
    # independent subtractions rather than a case this identity has to handle.
    # **61 -> 60 with [#553](https://github.com/aseeber/PyFiji/issues/553)**, and it is the
    # first fall this equality has seen where **three** labels changed which entry they
    # count under while the total moved by one. `GenericDialog.addPanel` was paid,
    # `Analyze > Set Scale...` runs, and `Convert...`, `Macro... ` and `Virtual Stack...`
    # re-filed onto `ij.io.DirectoryChooser` -- so the queue's *shape* moved by four labels
    # and its *size* by one, which is the difference this assertion exists to keep visible.
    # Every earlier entry in this ledger moved the two by the same amount, including the
    # two-entry landing one line up: #556 is two subtractions and this one is a
    # subtraction and a re-filing, which the sum cannot tell apart and the bucket can.
    # **60 -> 57 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, three labels
    # out, none in, and **the entry they leave keeps sixteen others** -- the largest single
    # fall this ledger has recorded and the first in which every departing label came off one
    # *class*. `Brightness/Contrast...`, `Window/Level...` and `Color Balance...` are
    # `ij.plugin.frame.ContrastAdjuster` at three arguments, so the three subtractions are
    # not independent the way #556's two were: they are one window being built once. The sum
    # cannot tell that apart from three unrelated rows leaving either, which is the same
    # blindness the #553 entry above names from the re-filing side -- and the reason this
    # equality is still worth asserting is that it is the only line that would notice if
    # building one of three arms had silently freed all three.
    # **57 -> 56 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, one label out
    # and none in, and it is the smallest fall this ledger can record — but the entry it comes
    # off is the one the three entries above have been draining, and `Threshold...` was the
    # **last** `ij.plugin.frame.PlugInDialog` label in it. So the sum falls by one, the
    # vocabulary does not move (twelve labels keep the name), and the thing that emptied is a
    # *group* this assertion has no column for. That is the complement of the #554 entry two
    # lines up: there one class freed three labels and the sum could not see the one window;
    # here one label empties one class and the sum cannot see that either. The bucket can, and
    # `tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` is where it is written down.
    # **56 -> 54 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, two labels out
    # and none in, and it is the #553 entry four lines up with the *re-filing* and the
    # *subtraction* at the same size for the first time: two of `ij.io.DirectoryChooser`'s
    # four labels left the queue by running and the other two moved onto
    # `GenericDialog.addTextAreas`, so the shape moved by four labels and the size by two.
    # What is new is where the two that moved **went**: onto an entry two *other* rows were
    # already paying, which took it from 2 labels to 4. Every earlier re-filing in this
    # ledger landed on a name that was either new or the departing rows' own, so this is the
    # first time retiring an entry has made a surviving one larger than the retired one ever
    # was — a fact the sum is blind to in both directions at once.
    # **54 -> 52 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, two labels out
    # and none in — the entry directly above repeated **on the entry it created**: two of
    # `GenericDialog.addTextAreas`' four labels left by running and the other two moved onto
    # `ij.macro.Interpreter`, taking it from 7 to 9. So the shape moved by four labels and
    # the size by two, for a second consecutive landing and on the same two rows.
    #
    # Which is what that entry could not say and this one can: the *same pair of labels* has
    # now been re-filed twice running, so the sum is blind not only to where a re-filing
    # lands but to the fact that a label can be re-filed **again**. Nothing in a count of
    # live refusals distinguishes a row whose reading has moved three times from one nobody
    # has looked at.
    # **52 -> 51 with [#563](https://github.com/aseeber/PyFiji/issues/563)**, the thirteenth
    # arrangement and the first **one-and-none**: one label ran, no label was re-filed, and
    # the vocabulary did not move at all. `java.awt.Graphics2D's own rasterisation` had three
    # labels and keeps two — `Show LUT` and `Label...` — so this is the shape #545 established
    # and the four entries since have each been a variation on: a mechanism paid in full that
    # frees **some** of the labels naming it.
    #
    # **And the reason the other two did not come with it is worth more than the count.**
    # `Label...` is one `drawString` away and nothing else, so it is the cheap one.
    # `Show LUT` is not: its three captions never reach `ij.process.ImageProcessor` at all.
    # `LutViewer.java:36` takes a `Graphics2D` off an AWT `Image` the ImageJ frame made and
    # `:50` sets `KEY_TEXT_ANTIALIASING` to the **greyscale** `VALUE_TEXT_ANTIALIAS_ON`,
    # where every row this ticket paid goes through `Java2.setAntialiasedText`, which is
    # `VALUE_TEXT_ANTIALIAS_LCD_HRGB`. So the entry's three labels were never one
    # mechanism: two rasterisers, two antialiasing modes, and a live ImageJ frame on one of
    # them. The name is still right -- it says *rasterisation* and not a class, which is
    # #335's own decision -- and a queue keyed by name cannot say that the labels under it
    # want different work.
    # **51 -> 50 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, the
    # fourteenth arrangement and the **second consecutive one-and-none**: one label ran,
    # none was re-filed, and the vocabulary did not move, because
    # `java.awt.Graphics2D's own rasterisation` keeps `Show LUT`. Two consecutive is the
    # first repeat of any arrangement since the two-and-twos at #561 and #562.
    #
    # **And the paragraph above was wrong about the price, which is the entry worth
    # reading.** *`Label...` is one `drawString` away and nothing else, so it is the
    # cheap one* -- true of where the row stopped and false of what it cost. The
    # `drawString` had been there since #563 and `getStringWidth` since **#378, one day
    # after `StackLabeler` landed**, so *both* of that row's refusals were already stale
    # when this comment was written; what the ticket actually bought was a fifth size in
    # the glyph atlas (a click draws at 15 px, not at the shipped 18, because
    # `showDialog:50-55` reseeds the size off the selection and the committed cell sets
    # one), `drawLabel:202-219`'s contrast-and-frame block, a defect in
    # `image_processor.color_value`'s transcription of `ShortProcessor.setColor:990`, and
    # `ImagePlus.convertIndexToPosition`.
    #
    # The general form, and it is about this ledger rather than about that row: **a queue
    # entry's age is evidence about the queue and not about the work.** `claim_audit`
    # exempts a claim whose row is in `MECHANISM_GAPS`, so a refusal is only audited once
    # it stops refusing -- which means the cheapest-looking label in any arrangement here
    # is also the one whose sentence has gone longest unread.
    # **50 -> 49 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, the fifteenth
    # arrangement, a **third consecutive one-and-none**, and the first time this ledger has
    # recorded three of anything in a row. `Analyze > Histogram` ran and
    # `ij.gui.HistogramWindow` keeps `Distribution...`, so the vocabulary is flat at 26 for
    # a third consecutive landing as well.
    #
    # **And this one is the sharpest case yet of the sum being blind to the shape**, in a
    # direction the fourteen entries above have not had: the surviving label's sentence was
    # *rewritten to name something else*. #569 built the class, and the one constructor of
    # seven that `Analyze > Histogram` takes -- `:57-71`, which draws nothing, because
    # `HistogramPlot.show:371` hands over a plot that has already drawn itself.
    # `Distribution...` takes `:103`, which makes its own canvas and redraws the whole
    # picture through the window's **duplicate** of `HistogramPlot.java:113-342`. So the
    # name is unchanged, the count is unchanged, the label is unchanged, and what the label
    # is waiting for went from *a window class* to *250 lines of copied drawing inside a
    # class that now exists*. Every earlier entry here could at least see a re-filing as a
    # change of name; a refusal that gets strictly smaller without moving is invisible to
    # both columns.
    #
    # **49 -> 48 with [#572](https://github.com/aseeber/PyFiji/issues/572)**, the sixteenth
    # arrangement, a **fourth consecutive one-and-none**, and the vocabulary flat at 26 for a
    # fourth landing running: `an ImageIO encoder` gated `PNG...` and `Jpeg...`, the first
    # runs and the second is untouched.
    #
    # **And this is the first entry here where a surviving label shows its own name to be
    # unequal to itself.** #569's survivor, one entry up, kept the name while what it waits on
    # got strictly smaller. This one keeps the name while what it waits on is shown to be a
    # different *order* of work: PNG's encoder was four free choices, every one of them
    # measurable in a single `jjs` round -- a deflate level, an IDAT cap, a per-row filter rule
    # and a palette renumbering -- where JPEG's is a DCT, a quantisation table and a **lossy**
    # quality on an `ImageWriteParam`. #526 filed the two together on the bet that a shared
    # statement means a shared difficulty; paying one of them settles that bet against it while
    # leaving the name correct of both. So the three ways a name can mislead are now all on
    # this ledger and all invisible to the count: different *work* under one name (#563),
    # a refusal shrinking under one name (#569), and different *orders* under one name (here).
    #
    # **48 -> 47 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, the seventeenth
    # arrangement, a **one-and-one** -- the first since #563 and the eleventh overall -- and
    # the vocabulary falls 26 -> 25 for the first time in five landings. `ij.gui.ProfilePlot`
    # gated `Plot Profile` and `Plot XY Profile`; the first runs, the second **moved to**
    # `ij.gui.Plot`, and the name retired with the class only half built.
    #
    # **That is a fourth way a name can mislead, and it is the inverse of the three above.**
    # Those are all a surviving label whose name stays correct while what it waits on changes
    # shape. This is a *departing* name whose remaining work is real: `ProfilePlot`'s three
    # line arms are still absent, and the entry left anyway, because the queue's unit is
    # **rows that wait** and both of this one's rows stopped waiting on it -- one by running
    # and one by re-pointing one statement further down. A half-built class frees whichever
    # rows happened to need the built half, and nothing in a ranking by rows can say that the
    # other half is still owed. `profile_plot.NOT_TRANSCRIBED["line"]` is where it is owed
    # from, cited once, by `ij1/z_axis_profiler.py`'s `line` key -- a refusal with no row,
    # which #572's entry in `stack_writer` named as the one shape no oracle here watches.
    # **47 -> 46 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, one label and
    # no vocabulary change, because `ij.macro.Interpreter` keeps eight. What is worth
    # recording here is the *shape of what is left*: those eight each want a different
    # member of `ij.macro.Functions`, so the entry is one name standing in front of nine
    # unrelated built-ins. The queue ranks by labels and cannot see that, which is the same
    # blindness the entry above names for `ij.gui.ProfilePlot` -- a count of rows says
    # nothing about whether the rows want the same thing.
    #
    # **46 -> 45 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, the eighteenth
    # arrangement, a **one-and-one**: the vocabulary falls 25 -> 24 because
    # `ij.gui.ImageWindow's replacing constructor` had exactly one label and it runs.
    #
    # It is the **shortest-lived entry this vocabulary has had** -- #501 put it in and #580
    # took it out -- and read against the four ways a name can mislead recorded above, it is
    # a fifth and the only cheerful one. Those four are all a name saying less than it should
    # about what is left. This is a name that was **exactly right**: one row, one arm, one
    # arm's worth of work, and the entry existed only because #317 had priced that row at
    # `ij.gui.ImageWindow.close` and been wrong by twenty-four statements. A vocabulary entry
    # whose whole life is one ticket is what #148's rule looks like when it fires correctly:
    # the row was invisible under a name that was not quite its own, it got one, and then it
    # ran.
    #
    # **45 -> 44 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, the nineteenth
    # arrangement and a **second consecutive one-and-one**: the vocabulary falls 24 -> 23
    # because `TiffDecoder.getTiffInfo` had exactly one label and `File > Import > TIFF
    # Virtual Stack...` runs.
    #
    # **And it is a SIXTH way a name can mislead, the one the five above leave out.** Those
    # are all about what a surviving or departing name says about the rows behind it. This
    # one is about what a name says about the *work in front of it*:
    # `TiffDecoder.getTiffInfo` was the whole of what this row's refusal named, and it was
    # roughly a fifth of what the row needed -- `ij.VirtualStack` stood behind it and was
    # named only in the module's docstring, because `thread_lister.NOT_TRANSCRIBED_SENTENCE`
    # requires a sentence to name one mechanism and `tests/test_command_registry.py`'s own
    # disjointness test enforces it.
    #
    # So the rule that keeps this queue readable is the rule that made the entry
    # under-report. #556 measured that gap and wrote the price down
    # (`file_info_virtual_stack.py`'s docstring: *"a door onto another door"*), which is the
    # only reason it was visible at all -- and it was visible in **prose**, where nothing
    # grades it. A row with two absences in front of it contributes the nearer one to every
    # instrument here: this count, `command_survey.MECHANISM_NAMES`, and
    # `docs/wayfinder/mechanism-reach.tsv`, whose own entry says the same thing from inside.
    #
    # **44 -> 43 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, the twentieth
    # arrangement, and the FIRST IN FOUR LANDINGS THAT IS NOT A ONE-AND-ONE: the vocabulary
    # is **flat at 23**, because `ij.gui.Plot` had two labels and keeps one.
    #
    # **It is the SIXTH way read from the other end, and the pair is what makes it a rule
    # rather than an incident.** #581's entry is a name that under-reported because a
    # *second class* stood behind it. This one under-reported with no second class at all:
    # `Plot XY Profile` waited on `ij.gui.Plot` for three tickets and what it wanted was
    # `getSize` -- `Plot.java:457-461`, **five lines, four statements** -- plus
    # `getProcessor`, which #570 had already built. Nothing was hidden behind the name; the
    # name simply has no field for *how much*.
    #
    # So a refusal's name is checkable and its **price** is not, and the two failure modes
    # are opposite in size: #578 found a sentence naming the whole of `ij.macro.Interpreter`
    # where the row wanted about half of 11,587 lines, and this one found a sentence naming
    # the whole of 4,440 lines where the row wanted five. Both over-state, for the same
    # reason -- a reader pricing a queued row reaches for the class's own size, because that
    # is the only number the sentence gives them. #579's own body made the error twice: it
    # priced this label at `getSize` *and a span seven lines too wide*, and it priced
    # `Plot Z-axis Profile` as the cheaper landing when that row's one `setStyle` call
    # selects `drawShape` and `fillShape`.
    #
    # **41 -> 40 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, the
    # twenty-first arrangement, a one-and-one: the vocabulary is 23 -> 22 because
    # `ij.gui.Plot`'s last label left and the entry retired with it.
    #
    # **And the ordering sentence immediately above was right about the shape and wrong
    # about the size, which is the third reading of the same thing.** #579 said this row's
    # `setStyle` selects `drawShape` and `fillShape` -- true, and it is also true that the
    # arms it selects are the `CIRCLE`/`CONNECTED_CIRCLES` ones, which are a 3x3 fill and
    # four straight lines. Of `drawShape` and `fillShape`'s ~230 statements the row reaches
    # about fifteen. So the queue entry's *name* was right three times running for this
    # class and its implied price was wrong three times running, in both directions and by
    # up to two orders of magnitude -- #578 over-stated, #579 under-stated at one extreme
    # and over-stated at the other, and the one thing none of them could do is say how much,
    # because the table has no field for it.
    #
    # **40 -> 39 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, one label off
    # `a non-image top-level window` — `Analyze > Tools > Curve Fitting...`, the last of
    # #329's three and the third to leave that entry. The name is **kept**, because eleven
    # other labels still refuse under it, so this is the one-of-many shape rather than the
    # one-and-one the two entries above record. The entry falls 13 -> 12 and
    # `ij.plugin.frame.PlugInFrame` is two of those twelve where it was three;
    # `tests/test_plug_in_frame.py` derives the split.
    #
    # **And #589 is the fourth failure mode, which is none of the three above**: the name
    # was accurate, it was the right size, and it was not the whole of what the row needed.
    # `an unmeasured Java2D advance` priced `Help > About ImageJ...` at one row of
    # `font_advances.txt`, which was exactly right -- and `AboutBox.run` had three more
    # statements below the one it named, one of which (`ImageWindow.centerNextImage`) moves
    # the window's *height*. A refusal sentence names where a row **stops**, so nothing in
    # this vocabulary can carry what is beneath it, however accurate the name is.
    #
    # **38 -> 37 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, and it is the
    # **fifth** shape: the name was accurate, it was the right size, it was the whole of
    # what the row needed, and the row was the *cheapest of four behind one name*.
    # `ij.macro.Interpreter` goes 5 -> 4 because `Measure Stack...`'s macro called ten
    # built-ins where `Search`'s calls twelve and `ShowAllLuts`' twelve — a difference the
    # queue cannot see, because it counts labels and a label has no field for how much of
    # its mechanism it wants. So this is the first entry in this comment where **nothing was
    # wrong with the refusal at all**, which is worth separating from the four above: a
    # queue whose entries are all accurate still cannot be ranked by the thing a ticket
    # needs to know.
    # 37 -> 36 with [#597](https://github.com/aseeber/PyFiji/issues/597).
    #
    # **36 -> 35 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, and it is the
    # **sixth** shape: the name was accurate, it was the right size, it was the whole of
    # what the row needed — and *the sentence under it was wrong about how wide the thing
    # it named is*. `ij.gui.HistogramWindow` priced `Analyze > Distribution...` at a
    # constructor, correctly; the sentence that accompanied it said the drawing behind that
    # constructor *"differs in three statements"* from the one this port already had, and
    # the measured answer is seven sites across five methods, three of which move pixels.
    # The queue was right and the prose beside it was not, which is the fourth entry's
    # finding (*a refusal names where a row stops and has no field for what is beneath it*)
    # arriving in the one form that is worse than silence: a **number** beneath the name
    # that nothing in this tree could check, because it is a claim about ij1.
    #
    # **35 -> 32 with [#599](https://github.com/aseeber/PyFiji/issues/599)**, and it is the
    # **seventh** shape and the largest single fall this line has had outside #494's five:
    # the name was accurate, it was the whole of what three rows needed — and *it was not
    # the whole of what the ticket cost*. `java.awt.Robot` named the statement all three
    # rows of `ij.plugin.ScreenGrabber` stop at, and paying it took **two** seams, because
    # two of the three then need `GUI.getScreenBounds` one statement further down
    # (`ScreenGrabber.java:49`) and nothing in `ij1/` could take a screen measurement.
    # `command_survey.MECHANISM_NAMES`' own retired-entry block records that its argument
    # for naming the Robot rather than the rectangle — *order decides it, the rectangle is
    # below the refusal* — was right about where the rows stopped and silent about half the
    # bill.
    #
    # So the sixth shape and the seventh are the same defect at two scales. There the prose
    # beneath a name was wrong about how wide the named thing is; here the name itself is
    # exactly right and says nothing about what is behind it, which is the fourth entry's
    # finding (*a refusal names where a row stops and has no field for what is beneath it*)
    # with no false sentence to blame it on. A queue cannot be ranked by cost, and this is
    # the clearest instance of that it has: three rows, one name, two seams, one ticket.
    # **32 -> 31 with [#604](https://github.com/aseeber/PyFiji/issues/604)**, one label:
    # `Plugins > Utilities > Search...`, off `ij.macro.Interpreter`, which goes four to
    # three. A one-and-none — the vocabulary holds at 19, because `Display LUTs` and the two
    # `Process > Batch` rows keep the name alive, and the two batch rows want
    # `runBatchMacro` rather than the built-in library this ticket paid. So the eighth shape
    # for this entry is the **plainest** one it has recorded: a name with four labels lost
    # one of them to a ticket raised against exactly that name, with no re-filing, no false
    # sentence, and nothing underneath the one that left.
    # **31 -> 29 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, two labels:
    # `Process > Batch > Macro... ` and `Virtual Stack...`, off `ij.macro.Interpreter`,
    # which goes three to one. A two-and-none — the vocabulary holds at 19 because
    # `Display LUTs` keeps the name — and the **ninth** shape for this entry is the one
    # the eight before it leave no room for: the name is right, nothing underneath it was
    # paid, and the labels left anyway.
    #
    # Every earlier departure from this queue has been a mechanism being built or a
    # sentence being found false about *which class* it named. This is a sentence found
    # false about **where it stood**: `runBatchMacro` is still absent and still named,
    # and it turned out to sit one guard behind a click rather than in front of one. So
    # the queue's own invariant — *a refusal is in the queue if something can execute it*
    # — is not the whole test, because something could execute this one and the thing
    # that could was a button nobody had built. A queue of mechanisms cannot see the
    # difference between an absence that blocks a row and an absence a row walks past.
    # **29 -> 28 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, one label:
    # `Plugins > Macros > Interactive Interpreter...`, off `a non-image top-level window`,
    # which goes eleven to ten. A one-and-none — the vocabulary holds at 19, because ten
    # labels keep that name — and the **tenth** shape for a departure from this queue is
    # #605's read one notch further in. There the false clause was *which method calls the
    # absence*; here it is **which method the absence is** . Four documents named
    # `keyPressed:1135` as the statement that runs a line of the Interactive Interpreter,
    # and `Editor.java:1086-1088` is `keyPressed`, whose whole body is a commented-out
    # line; `:1135` is inside `keyReleased:1126-1137`. Nothing in this tree could have
    # caught that, for the reason #605 gave about its own: every instrument here reads the
    # *name* a sentence spells and none of them opens the Java method to see whether the
    # name is where the line is.
    #
    # And the departure has a second half the nine before it did not. `ij.plugin.frame.Editor`
    # was built at #495 and this label stayed in the queue for 112 tickets afterwards, on
    # three successive readings of where it stood (#495, #578, #586), each of which found
    # the one before it wrong about the wall and none of which found there was no wall. What
    # it cost in the end was `ta.installEventFilter(self)` — `Editor.java:163`, one
    # statement — so the entry held a label for 112 tickets over a line nobody had written
    # and four sentences that said it could not be written yet.
    # **28 -> 27 with [#611](https://github.com/aseeber/PyFiji/issues/611)**, one label:
    # `File > Save As > Gif...`, and the whole of `ij.plugin.GifWriter` with it, so the
    # vocabulary falls 19 -> 18. A one-and-one.
    # **27 -> 26 with [#614](https://github.com/aseeber/PyFiji/issues/614)**, one label:
    # `Image > Stacks > Orthogonal Views`, and `a listener registry` with it — the
    # vocabulary 18 -> 17, a second consecutive one-and-one.
    #
    # The **eleventh** shape, and it is the first departure whose mechanism had **no ij1
    # source of its own**. `addMouseListener` and its five siblings are
    # `java.awt.Component`'s; the two nodes `mechanism_reach.SITES` carried for that entry
    # (`ImageCanvas.<init>`, `ImageWindow.<init>`) were only their first callers, so no walk
    # of ij1's graph could reach the subject and the entry's `sealed` reading of 380 of 422
    # rows was measuring *how many rows touch a window*. What paid it is one module of
    # `AWTEventMulticaster`'s contract and no measurement at all.
    #
    # And it carries the tenth shape forward one notch. #607's false clause was *which
    # method the absence is*; this one's was a clause that had simply **expired**: the
    # refusal's tail said the crosshair wanted `ij.gui.ShapeRoi`, #548 built it 66 tickets
    # earlier, and two tickets after that quoted the tail as a reason the row needed more
    # than its own mechanism. `command_survey.mechanism_named` grades a refusal's **lead**
    # on every run of that tool and grades nothing after it — so a queue entry's name is
    # continuously checked and its explanation is not.
    #
    # **26 -> 25 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, one label:
    # `Window > Put Behind [tab]`, and `IJ.selectWindow` with it — the vocabulary 17 -> 16,
    # a **third** consecutive one-and-one, and the longest run of those this count has had.
    #
    # The **twelfth** shape, and it is the one the eleven above leave no room for: the
    # refusal's sentence was **true in every clause**, lead and tail alike, and the row left
    # anyway. #607's was false about which method the absence is; #614's had a tail that had
    # expired; this one had nothing wrong with it at all. What was wrong was the *reading* of
    # its last clause — *"ij1/window_manager holds that list's image half and no windows"*
    # states a fact about storage and was read as an estimate of work, where the missing
    # piece was a derivation over `ImagePlus.win` rather than a second list.
    #
    # So the eleven shapes before this were all about a sentence being wrong somewhere, and
    # this one says a queue entry can be wholly accurate and still mis-size its row by an
    # order of magnitude. Nothing derived anywhere in this tree can see that, because no
    # instrument has a column for what paying a name costs.
    #
    # **25 -> 24 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, one label:
    # `Image > Stacks > Tools  > Magic Montage Tools`, and `the toolbar's macro-tool slots`
    # with it — the vocabulary 16 -> 15, a **fourth** consecutive one-and-one.
    #
    # The **thirteenth** shape, and it is the first that is about the *entry* rather than
    # about the sentence. #613's was accurate and mis-sized; this one was accurate and
    # correctly sized, and what makes it worth a line is that the entry named **one label
    # for its whole life** — #147 to #615, 468 issue numbers, never gaining or losing one.
    # Every other retirement this count has recorded took a name that gated two labels or
    # seven or eighteen, so this is the only one where
    # `report_mechanism_queue`'s caution — *one label here is one label that runs the day
    # that mechanism lands* — came out **exact** rather than as an upper bound. The entry
    # two above it, `IJ.setAutoThreshold`, is where that caution is false by two statements;
    # the two read together are this count's clearest statement that a queue entry's size
    # and a queue entry's reach are different quantities.
    #
    # **24 -> 23 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, one label:
    # `File > Open Next`, and `a modal message box` with it — the vocabulary 15 -> 14, a
    # **fifth** consecutive one-and-one, which is now the longest run of those this count
    # has had by two.
    #
    # The **fourteenth** shape, and it is the first where the entry's *site set* was the
    # thing that was wrong. #613's entry was accurate and mis-sized, #615's was accurate and
    # correctly sized; this one's lead sentence was accurate, its size was exact for a second
    # time (142 lines of `ij.gui.YesNoCancelDialog`, one label, one landing), and one of its
    # three declared sites — `IJ.showMessageWithCancel` — had been **the wrong class since
    # #167**, 286 tickets earlier, with the correction written into `ij1/ij.py`'s own
    # docstring the whole time. So a queue entry can be right in everything a reader checks
    # and wrong in the one table nobody re-reads, and the three `mechanism_reach.DERIVES`
    # citations that graded themselves green on every run all derived through that very
    # site.
    #
    # **23 -> 22 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, one label:
    # `Edit > Options > Fonts...`. **And the vocabulary does not move**, which ends a run of
    # five consecutive one-and-ones — `a non-image top-level window` still names nine labels,
    # the widest entry in the queue, and this is the first landing in six to take a row off
    # an entry with any slack in it.
    #
    # The **fifteenth** shape, and the first where the entry's *lead* was wrong about the
    # kind of thing the label needed. The four before it each got that right and were wrong
    # about size (#613), about reach (#615), or about a site (#620); this one named *a
    # non-image top-level window* for a row whose window is an `ij.gui.GenericDialog`
    # subclass this port has had since #536 — a class, not a window, and one already in the
    # tree. So an entry can be mis-filed under a mechanism that is not merely paid but was
    # never the right category, and the queue's own arithmetic cannot see that: `Fonts...`
    # counted one against this entry for 476 issue numbers and the thing it was waiting for
    # had arrived 87 of them ago.
    #
    # **22 -> 21 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, one
    # label: `Image > Color > Show LUT`. **And the vocabulary does not move**, one
    # name out and one in -- but it is a one-and-one of a shape this list has not
    # had, and it is the **sixteenth**: the retiring entry's mechanism was *paid*
    # and one of its two labels kept refusing anyway. `Java2D's antialiased
    # coverage` was measured into `src/pyfiji/ij1/glyph_pixels_grey.txt`, `Show LUT`
    # runs on it, and -- struck by #636 --
    # ~~`Calibration Bar...` is waiting on `ij.gui.TextRoi.drawText` behind it~~ (#636),
    # an ij1 method, where the retired name was a rasterisation. The sentence is struck
    # rather than deleted, because what it got *right* is the whole of the sixteenth
    # shape: see [#636](https://github.com/aseeber/PyFiji/issues/636) below for what it
    # got wrong, which is not in it.
    #
    # So the fifteenth shape's lesson arrives inverted. There an entry was wrong
    # about the *kind* of thing the label needed; here the entry was right about the
    # kind, right about the thing, and still not the last wall -- which no amount of
    # re-reading could have shown, because the only way to find it was to build the
    # mechanism and watch `ImagePlus.flatten` return a digest instead of raising.
    #
    # **21 -> 20 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, one label:
    # `Plugins > Utilities > Control Panel...`. **And the vocabulary goes 13 -> 14**, which
    # is the first *widening* on this list since #605 and the **seventeenth** shape: one
    # label ran and a second, `Help > Examples > Open as Panel`, moved off the same entry
    # onto a new name — so `a non-image top-level window` falls by **two** on a landing that
    # built one window, and the queue by one.
    #
    # The shape is a refusal **moving forward past the thing it named**. `opencp`'s sentence
    # said the row waited on `ControlPanel`'s window; the window is built and the row still
    # refuses, on the two `Prefs.set` calls at `SimpleCommands.java:189-190` that stand in
    # front of the call reaching it. Every earlier landing here either paid a mechanism and
    # freed its labels or found the name mis-filed; this one paid the mechanism, freed one
    # label, and found the other label's sentence had been pointing *past* its own next
    # statement the whole time. A refusal sentence names where a reader should look, and
    # nothing in this tree checks that it names the **first** thing in the way.
    #
    # **20 -> 19 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, one label:
    # `File > Quit`. **And the vocabulary goes 14 -> 13**, so this is the plain shape again
    # after #631's widening — one label ran, its entry held no other, and `ImageJ.quit` left
    # `MECHANISM_NAMES` with it.
    #
    # The **eighteenth** shape all the same, and it is the one the entry above was reaching
    # for. #631 found a refusal sentence that named the right class and not the first thing
    # in the way; this one found a sentence whose every *statement* was right and whose
    # *reason* was a ruling applied to a site it was not made for. `IJ.getInstance() is null
    # here` is #493's words, quoted accurately, at a third site #493 did not rule on — and
    # the place that ruling lives (`Ij.get_text_panel`'s docstring) says in as many words
    # that the expression is answered **per site**. So a refusal can be falsified by reading
    # the document it cites, which no landing here had done before and which nothing in this
    # tree asks of a sentence that cites one.
    #
    # **19 -> 18 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, one label:
    # `Image > Color > Display LUTs`, and the vocabulary 13 -> 12 with `ij.macro.Interpreter`
    # going with it — a plain one-and-one, and the **biggest** name this queue has retired.
    #
    # The **nineteenth** shape, and it inverts #613's. That entry was accurate and mis-sized
    # its row by an order of magnitude *upward*. This one's bill was **derived on every run**
    # by `tests/test_macro_language.py`, so it could not go stale; it went 15 -> 12 -> **0**
    # across #586, #596, #604 and this landing; and the row still did not move. What stopped
    # it was `macros/ShowAllLuts.txt:16`'s `run("Select All")` — a menu command the macro
    # *drives*, in another submenu, on a class the sentence never named. **A derived count of
    # what a row calls is not a count of what it runs**, and this is the first shape here
    # where the sentence was wrong about nothing it said. The three entries above are each a
    # refusal that named the wrong thing; this is a refusal that named the right things and
    # was not a complete list, which no instrument in this tree can ask about.
    #
    # **17 -> 16 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, one label:
    # `Analyze > Tools > Calibration Bar...`, and the vocabulary 11 -> 10 with
    # `ij.gui.TextRoi.drawText` going with it — a plain one-and-one.
    #
    # The **twentieth** shape, and it is the sixteenth's sequel read from the other end.
    # That entry (above, #629) recorded a mechanism that was *paid* while one of its labels
    # kept refusing, and re-filed the label one statement deeper. This landing built that
    # statement and found the row had a **second** absence beside it, in a module no entry
    # here has ever named: `calibration_bar.add_text` was placing every label 13 px low,
    # because `TextRoi.java:48-58` is the one constructor of six whose `y` is a baseline and
    # the transcription had read it as a top edge. `about_box.text_roi_bounds` had the same
    # constructor **right** the whole time, four hundred lines away in another module.
    #
    # So four consecutive shapes are now four ways for a refusal sentence to be true and not
    # be the answer: #631's named the right class and not the first statement; #630's quoted
    # a ruling made for another site; #612's named the right things and was not a complete
    # list; and this one named the right *mechanism* while the row's other blocker sat in the
    # caller that builds the mechanism's argument. The common factor is not carelessness —
    # every one of those sentences was written from the source — it is that **a refusal names
    # what a reader should look at, and nothing in this tree derives what is actually first**.
    #
    # **16 -> 15 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, and it is a
    # **fifth** shape that is not about carelessness either: `AVI_Reader's RIFF demuxer`
    # named the right class, the right method and the right absence, and it was wrong about
    # *how much of the row was behind it*. `command-effects.tsv:58` records
    # `openAndReadHeader:633` throwing `FileNotFoundException` three statements in, so the
    # sentence priced 1,634 lines against three. Four of the five above are ways a sentence
    # can point at the wrong thing; this one points at exactly the right thing and has no
    # unit in which to say *how much of it*. A queue of refusals counts sentences, and a
    # sentence is the whole of what it names.
    #
    # **15 -> 14 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, and it is a
    # **sixth** shape and the only one where the sentence was right about everything.
    # `simple_commands.NOT_TRANSCRIBED["opencp"]` named the two `Prefs.set` calls, the table
    # they write into, the method that copies that table to disk and the two keys that are
    # the whole of the row's committed cell; every clause was true the day it was written
    # and true the day it was deleted. The five shapes above are five ways a sentence can be
    # true and not be the answer. This one *was* the answer, and the answer was not a
    # shortfall: `prefs.set` was built at #30 and what held the row was
    # [ADR 0011](../docs/adr/0011-preferences.md) deciding PyFiji would write no preferences
    # file. [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversed it.
    #
    # So the common factor the paragraph above names — *a refusal names what a reader should
    # look at, and nothing derives what is actually first* — has a sixth instance where
    # nothing was first except a decision. The repair is not an instrument: it is that a
    # refusal whose subject is a ruling belongs in front of whoever can change the ruling,
    # and that is what a `wayfinder:grilling` ticket is for.
    #
    # **14 -> 13 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, one label:
    # `Plugins > Utilities > ImageJ Properties`, and the vocabulary 8 -> 7 with
    # `the JVM's own property table` going with it — a plain one-and-one, and **the second
    # consecutive retirement on one of #646's rulings** after #649's R3. Two rows in a row
    # have now left this queue because a human decided something rather than because anything
    # was built, which has never happened here before and is worth saying as a property of
    # the *queue* rather than of either row: a refusal sentence cannot distinguish *nobody
    # has written this* from *nobody has decided this*, and six hundred tickets of counting
    # sentences never surfaced the difference.
    #
    # The **seventh** shape, and it is the sixth's sequel with the blame moved one layer.
    # #649's sentence was right about everything and was waiting on ADR 0011. This one was
    # right about everything *it said* — `doFullDump` really does enumerate
    # `System.getProperties()`, `ij1/system_properties.py` really was a hand-chosen table,
    # and printing one under ij1's `All Java Properties` heading really would have been a
    # fabrication — and the conclusion it drew followed only from holding the **heading**
    # fixed. R1 changes four characters of `JavaProperties.java:183` and the fabrication is
    # gone. So the sixth shape is *a true sentence waiting on a ruling about the port* and
    # the seventh is *a true sentence whose impossibility was a property of the presentation
    # the port chose*, which is narrower and harder: nothing could have derived it, because
    # every site the sentence named was real.
    # **13 -> 12 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, and it is
    # the **eighth** shape a mechanism filing can take: a sentence whose named mechanism
    # was BUILT 251 tickets before the row moved. `ui/plug_in_frame.PlugInFrame` landed
    # at #406 -- the class the sentence named, at the line it named -- and this row went
    # on refusing, because a `MECHANISM_GAPS` entry holds ONE sentence and this one named
    # a window while three other things stood behind it. The seventh shape was *a true
    # sentence whose impossibility was a property of the presentation the port chose*;
    # the eighth is *a true sentence whose named thing arrived and freed nothing*, and
    # no instrument in this tree can see it, because the queue has no column for whether
    # a named mechanism exists yet.
    #
    # **12 -> 11 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, one label and
    # the vocabulary 7 -> 6 with `Menus.uninstallPlugin` going with it. **It is the eighth
    # shape's mirror and the ninth in this list**: the eighth was *a true sentence whose
    # named thing arrived and freed nothing*; this is *a true sentence whose named thing was
    # genuinely absent and was still not what the row was waiting for*. `menus.uninstall_plugin`
    # did not exist, so every clause of the sentence held — and what stood in front of
    # fifteen lines of Java was ADR 0007 §7 leaving persistence undecided, which the same
    # sentence said out loud in its last clause and no instrument reads.
    #
    # **Three of the last four retirements here name one of #646's rulings as the thing
    # that moved them** — #649's R3, #648's R1, and now R3 again. Read off those three
    # entries and claiming nothing about the fourth, which is #657's and is filed under the
    # eighth shape above for a reason of its own. The property the queue has been showing since the
    # sixth shape is now stateable in one line: **this count measures labels, and what it
    # has been counting lately is decisions.** The sixth shape said a refusal cannot
    # distinguish *nobody has written this* from *nobody has decided this*; the ninth adds
    # that the two can be true of one row at once, and that building the code does not tell
    # you which one was load-bearing — only the order does, and the order is in the issue
    # tracker rather than in any file here.
    #
    # **11 -> 10 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, one label and
    # the vocabulary 6 -> 5 with `ij.measure.ResultsTable.sort` going with it. **It is the
    # ordinary shape and that is what makes it worth a line**: no ruling, no decision, no
    # mismatch between the sentence and the obstacle. The name was something ij1 had and
    # PyFiji had not, the row was waiting on exactly it, and sixty-seven lines ran the row.
    #
    # So the paragraph above -- *this count measures labels, and what it has been counting
    # lately is decisions* -- gets its **control**. Four consecutive retirements on #646's
    # clauses is consistent with a count that is merely idle; the fifth is a transcription,
    # the count falls by one in exactly the same way, and the two kinds are now known to be
    # indistinguishable here rather than merely unobserved apart. A control arriving fifth
    # is still a control, and this is the first entry in the list that is not a new shape.
    # **10 -> 9 with Batch 5 (`B5-6`)**: `Show Info...` ran (`ImageInfo`).
    # **9 -> 8 with Batch 6 (`B6-7`)**: `Overlay Options...` ran (`RoiProperties`).
    # **8 -> 4 with Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran.
    # **4 -> 2 with Batch 22 (`B22-1`/`B22-2`)**: `Install... ` and `Print...` ran.
    # **2 -> 1 with Batch 23 (`B23-1` / #650)**: `Labels...` ran, leaving `Threads`.
    # **1 -> 0 with PR #660 (#652)**: `Threads` ran, leaving 0 live refusals.
    assert sum(counts) == len(live) == 0, (
        f"{sum(counts)} rows across the queue for {len(live)} live refusals")
    # The sentence above, derived: the queue is no longer one module's. Every live refusal
    # cites the ij1 file its arm stops in -- which since #304 is not always the refusing
    # class's own file, and the docstring says why. Five classes have a row in the queue and
    # twelve files are cited: `IJ.java` for `SimpleCommands`' `getDirectory` rows,
    # `Editor.java` for every `NewPlugin` row (#294), `ImagePlus.java` for `Edit > Paste` (#304)
    # and again for `Flatten` (#288), `RoiProperties.java` for `Overlay Options...` (#288).
    #
    # **`ImageRoi.java` and `RoiManager.java` are named in three of #288's sentences and are
    # NOT in this set**, and that is the rule working rather than a gap: those sentences cite
    # `OverlayCommands.java` for the line the arm stops at, and name the absent class without a
    # line because there is no line of it to point a reader at -- PyFiji has none of it. A
    # sentence citing `ImageRoi.java:27` would be sending a reader to a constructor nobody here
    # has read.
    #
    # **Sixteen files as of #305**, and its four are the same rule read in the direction that
    # makes it interesting: `Commands.java` is cited by five of that class's seven sentences
    # because five of the arms stop in ij1's *caller* rather than in the callee, and
    # `ImageWindow.java`, `FileSaver.java` and `ImageJ.java` are cited by the ones that stop
    # a line further down. `ImageJ.java` and `ImageWindow.java` are named for their line and
    # `FileOpener.java` is not named at all -- PyFiji has no line of `FileOpener` to point a
    # reader at, which is `ImageRoi.java`'s case above arriving a second time.
    #
    # **Seventeen files as of #328**, and its one is the rule's plainest case: `Remove
    # Outliers...`'s sentence cites `RankFilters.java` three times — `:127` and `:132` for the
    # two sliders and `:128-131` for the statistics behind the second one's bound — and cites
    # nothing else with a line, because `GenericDialog.addSlider` is a method of a class PyFiji
    # builds sixteen hundred lines of and `ij.process.ImageStatistics` is a class it has none
    # of. Both are named in the sentence; neither is given a line. `ImageRoi.java`'s case, for
    # the second and third time.
    #
    # **Nineteen files as of #327**, and its two are the rule read from the *other* side for
    # the first time. `Analyzer.java` is the refusing class's own file, cited by both of its
    # sentences for the lines the arms stop at. `ResultsTable.java` is the new shape: the
    # mechanism `Analyze > Measure` waits on is a **method of a class PyFiji builds eleven
    # hundred lines of**, and it is given a line anyway — `:859-862` — where
    # `GenericDialog.addSlider` and `ImagePlus.flatten` were named without one. The difference
    # is that those two name a *widget* and a *canvas* PyFiji has no version of, and this one
    # names four statements a reader of `ij1/results_table.py` can put side by side with the
    # dense model that cannot run them. A line is owed when the reader has something to
    # compare it to.
    #
    # **Twenty-one files as of #306**, and `Menus.java` is the first file cited by a sentence
    # for a method PyFiji has transcribed *in full*. `ResultsTable.java` above was cited
    # because a reader could compare four statements with a dense model that cannot run them;
    # `Menus.java:1479-1526` is cited because a reader can compare `menus.install_plugin` with
    # it and find **nothing** missing — which is the ruling. So the rule holds and its reason
    # inverts: a line is owed when the reader has something to compare it to, whether the
    # comparison comes out short or level. `Hotkeys.java` is the ordinary case beside it, the
    # refusing class's own file cited for the lines three of its four arms stop at.
    #
    # **Twenty-two files as of #324, and its one arrival is the ordinary case beside a
    # sentence that adds no file at all.** `FFT.java` is the refusing class's own, cited by
    # `FFT`'s sentence for the three lines its arm stops at and for the two the statistics
    # engine sits on. `FFT Options...`' sentence cites `GenericDialog.java:558` — already in
    # this set — for a checkbox's `gridwidth`, and names `java.awt.GridBagLayout`'s
    # column-growth pass with **no** file and no line, because there is no ij1 file to point
    # a reader at: AWT is not ij1. That is `ImageRoi.java`'s rule arriving from a third
    # direction — not *"PyFiji has no line of it"* but *"the pinned tree has no line of it"* —
    # and the two `.py` citations that sentence does carry (`ij1/generic_dialog.py:604-619`)
    # are this regex's complement working as designed: it looks for ij1's files, and the
    # absence here is PyFiji's own.
    #
    # **Twenty-three files as of #325, and its two arrivals cite exactly one file between
    # them.** Both sentences point at `Profiler.java` — the refusing class's own, at
    # `:38` for the constructor and at `:71` for the widget — and neither cites the file
    # of the mechanism it names. `ProfilePlot.java` is absent because the row stops at the
    # constructor and the line worth opening is on the *calling* side; `GenericDialog.java`
    # is already here and is not cited again, because `addCheckboxGroup` is named as a
    # method rather than at a line. So this ticket adds one file for two rows where #305
    # added none for seven and #306 added two for four: the number counts *files a reader
    # can open*, and it moves with what a sentence is written to show rather than with how
    # many rows arrive.
    #
    # **Twenty-four files as of #302, and its one arrival is #324's case repeated exactly.**
    # `RoiDefaultsDialog.java` is the refusing class's own file, cited at `:29-30` — the
    # `setInsets` and the `addMessage` that build the cell the layout cannot place — and the
    # sentence names `GridBagLayout`'s column-growth pass with **no** file and no line, for
    # the reason #324's paragraph gives: the pinned tree has no line of AWT. So the two
    # sentences on that mechanism now cite two different files and neither cites the
    # mechanism, which is the shape of a residue that lives *outside* ij1 — the only one of
    # the 25 names with that property until #308 added the second, below.
    #
    # **Twenty-five files as of #308, and its two rows add one file between them while its two
    # sentences cite three.** `Printer.java` is the refusing class's own, cited by both — at
    # `:48` for the widget and at `:70` for the print job. The other two are already here:
    # `GenericDialog.java:1139-1145` and `:1535` for what `enableYesNoCancel` does, which is
    # the first time this set's usual rule (*the file of the mechanism it names is absent*) has
    # been broken by a sentence with a line to point at — `enableYesNoCancel` is three
    # statements in a class `ij1/generic_dialog.py` transcribes 1700 lines of, so a reader can
    # open them and see what is missing. `Print...`' sentence is the converse and is the second
    # name in the vocabulary whose mechanism lives outside ij1 entirely: it cites
    # `Printer.java` and names `java.awt.print.PrinterJob` with no file, for the reason #324's
    # paragraph gives about AWT.
    #
    # **Twenty-seven files as of [#321](https://github.com/aseeber/PyFiji/issues/321), whose
    # seven rows add two — and one of the two is a collision this set cannot see.**
    # `MemoryMonitor.java` and `PlugInFrame.java` are the arrivals: two of that submenu's rows
    # are `PlugInFrame` subclasses whose constructor *is* their `run`, so both sentences cite
    # the base class at `:12-24` and one also cites its own file at `:29`. The other five cite
    # files already here or none at all — `ThreadLister`, `JavaProperties`, `ControlPanel` and
    # `EventListener` name their line as a bare `:22`, `:16`, `:80-81` and `:15`, because the
    # refusing class is the sentence's subject and naming it twice reads as two files.
    #
    # **And `Commands.java` is now two different ij1 files under one key.** #305's
    # `ij/plugin/Commands.java` and #321's `ij/plugin/frame/Commands.java` are both cited, and
    # this set is keyed on the **basename** — so it holds one entry where a reader has two
    # files to open. Recorded rather than fixed: the regex reads what a sentence writes, and a
    # sentence that spelled the package would be the only one in the queue that did. The same
    # collision is why the transcription is `ij1/frame_commands.py` and not `ij1/commands.py`.
    #
    # **Twenty-nine as of [#331](https://github.com/aseeber/PyFiji/issues/331), whose four rows
    # add two — and both arrivals are files that are not the refusing class's.**
    # `ImportDialog.java` is where `Raw...` stops, two calls past `Raw.java`'s own two lines,
    # and `TextWindow.java` is where `Text File... ` stops, inside the constructor its one
    # statement calls. That is #304's shape — a sentence citing the file its *arm* stops in —
    # arriving twice in one ticket, and it is why this set is worth asserting: a queue keyed on
    # the refusing class would name `Raw.java` and `TextFileReader.java` and point a reader at
    # eighty-five lines that contain nothing missing.
    #
    # The other two cite files already here. `AVI...` names `IJ.java`, because
    # `IJ.getDirectory` is the arm and `AVI_Reader.java`'s own line is spelled as a bare
    # `:513` — the `ThreadLister` convention, the refusing class being the sentence's subject.
    # `TIFF Virtual Stack...` spells no `.java` at all: `FileInfoVirtualStack.open` is named
    # with bare `:115-116`, and the `ij.io.FileOpener` it waits for is the same class
    # `File ▸ Revert`'s sentence names through `ImagePlus.java`.
    #
    # **Both of those sentences are gone as of
    # [#510](https://github.com/aseeber/PyFiji/issues/510)**, which built the class: `Raw...`
    # and `File ▸ Revert` run, so `ImportDialog.java` leaves this set with the only row that
    # cited it, and `TIFF Virtual Stack...`'s replacement still spells no `.java` — it names
    # `FileInfoVirtualStack.init` with bare `:78-82` and cites `ij1/file_info.py`, which is a
    # `.py` and so not this set's business. The arithmetic below is what records the move.
    #
    # **Thirty as of [#388](https://github.com/aseeber/PyFiji/issues/388), whose one row adds
    # none and whose *correction* adds one.** `Stack to Images` cites `ImageWindow.java` and
    # spells its own class's lines as bare `:304-306` and `:303` — the `ThreadLister`
    # convention again, the refusing class being the sentence's subject — so the arrival is
    # neither of those. It is `WindowManager.java`, and it arrives on a **different row**:
    # `Image ▸ Put Behind [tab]` named `IJ.selectWindow` until #388 built that method, and
    # what the row is actually waiting on is one call further down,
    # `WindowManager.setCurrentWindow` at `:31-55`.
    #
    # That is the stale-sentence shape stated from inside this set. A mechanism sentence names
    # the *first* thing missing, so building that thing moves the sentence rather than
    # retiring the row — and the file it cites moves with it. `tools/claim_audit.py` cannot
    # catch this one: it asks whether the named method is absent, and `IJ.selectWindow` was,
    # right up until the commit that corrected the sentence.
    #
    # **Thirty-one as of [#316](https://github.com/aseeber/PyFiji/issues/316)**, and its one
    # is the `ThreadLister` convention's exact opposite: `Line Width... `'s sentence spells
    # `LineWidthAdjuster.java:30` **with** the file even though the refusing class is the
    # sentence's own subject, because the statement it names is `super("Line Width")` and a
    # bare `:30` would point a reader at one word. `MemoryMonitor.java` arrived in this set
    # from #321 with the same sentence shape, which is why the two `PlugInFrame` rows in the
    # queue cite two files and not one.
    #
    # `PlugInFrame.java` was already here — `frame_commands`' sentence cites `:12-24` for the
    # constructor's own four statements — and this arrival does **not** add it a second time,
    # which is what makes the pair worth a line: two sentences, one mechanism, and only one
    # of them gives the superclass a line. `frame_commands` does because the row stops
    # *inside* it; this one does not, because the row stops at the call and the class below
    # is named without a number. `ImageRoi.java`'s rule, read at the granularity of one
    # sentence rather than one class.
    #
    # **And `LineWidthAdjuster.java` left the set with
    # [#406](https://github.com/aseeber/PyFiji/issues/406), which is the first departure this
    # set has had.** The paragraph above is kept whole rather than rewritten, because the two
    # halves of it came apart in exactly the way it predicted: the row's own file goes when
    # the row goes, and `PlugInFrame.java` stays — put there by `frame_commands`' sentence,
    # which stops *inside* the constructor and still refuses. A set that only ever grows
    # cannot show that distinction; one departure does.
    #
    # **Thirty-two as of [#315](https://github.com/aseeber/PyFiji/issues/315)**, whose two
    # rows add **two** files and not three, and the one they do not add is the reading.
    # `About ImageJ...` brings both of its: `AboutBox.java` because the refusing class is the
    # sentence's subject *and* the sentence has to say which statement builds the font, and
    # `TextRoi.java` because the measurement is taken two calls down in somebody else's class
    # -- the `GenericDialog.java` shape, one file for where the row stops and one for what it
    # stops on.
    #
    # `Refresh Menus` adds nothing. Its sentence cites `Menus.java:1705-1714` and that file
    # has been here since `Hotkeys`' two shortcut rows, which wait on the **same mechanism**
    # through the other of its two ij1 doors. So a third row joining a queue entry can leave
    # this set flat while adding a citation, which is the inverse of the `WindowManager.java`
    # entry above: there one row moved its file without changing its mechanism, here one row
    # joined a mechanism without moving a file.
    sources = {name for sentence in live.values()
               for name in re.findall(r"\b(\w+\.java):", sentence)}
    # **`Editor.java` leaves and `Opener.java` arrives with
    # [#495](https://github.com/aseeber/PyFiji/issues/495)**, and the swap is one label's.
    # `Editor.java` had been here since #294, cited by every `NewPlugin` sentence for
    # `:133-135` — the line that feeds `WindowManager` — and by `Compiler`'s `edit` and
    # `errors`. All of those are gone: six rows run, `Edit...` runs, and `errors` is below a
    # `javac` this install cannot reach. What is left citing this ticket's class is nothing,
    # which is the first time a file has left this set by being **built** rather than by a
    # sentence being reworded.
    #
    # `Opener.java:139-141` arrives in `Startup Macros...`' rewritten sentence, and it is the
    # rule's ordinary case read at an unusual site: the arm stops in ij1's *caller* two classes
    # away from the refusing one (`Commands.java:167` -> `IJ.open` -> `Opener`), which is
    # #305's `Commands.java` shape, and the line is owed because a reader can open it and see
    # the `new Editor(path)` the patcher jumps over. The sentence names Fiji's Script Editor
    # with **no** file, for `ImageRoi.java`'s reason: the pinned tree has no line of it.
    # **`Editor.java` returns and `TextPanel.java` arrives with #495**, both out of one
    # sentence: `ij.plugin.TextWriter`'s, which is the only live refusal left naming this
    # ticket's class. It cites `TextPanel.java:1010-1077` and `Editor.java:1315-1344` — the two
    # `saveAs` methods `saveText`'s two arms reach — and both are lines a reader can now open
    # beside a Python file that has the class and not the method, which is #327's
    # `ResultsTable.java` rule exactly. So `Editor.java` leaves this set as a *window* citation
    # and comes back on the same commit as a *writer* citation, which is the sharpest thing
    # this set has said about what a citation is for.
    #
    # **[#507](https://github.com/aseeber/PyFiji/issues/507) is one out and two in, from three
    # re-filed sentences and one row that started running** — and it is the first movement of
    # this set caused by nothing being built.
    #
    # `Compiler.java` **leaves**, the way `FFT.java` and `Editor.java` did except for the
    # reason: `Compiler...`'s was the only live sentence citing it and the row runs now. So a
    # file can leave this set because its row was built (#352), because its mechanism was
    # built (#495), or — new here — because the row turned out never to have been waiting.
    #
    # `AVI_Reader.java` **arrives**, from the same row's sentence being swapped for the one
    # its own module had already written: `AVI_Reader.java:1488-1560`, the demuxer's lines.
    # The old sentence cited `GenericDialog.java` only, so this row sat in the queue for two
    # tickets citing somebody else's file for a statement its class never reaches on the
    # measured arm — this set's rule (*the file where the arm stops*) failing silently, and
    # nothing but driving the row could have caught it.
    #
    # `Prefs.java` **arrives**, and it is the first file here named for a line that is
    # *commented out*: `Save XY Coordinates...`' sentence cites `Prefs.java:578` because that
    # is where `dontSaveHeaders` would be loaded if the loader were live, which is what makes
    # *both sides write the heading line* a reading rather than a guess. `Overlay.java` above
    # is the precedent for a citation that is not a statement an arm stops at; this one goes
    # further, to a statement that never executes, and it earns the line because without it
    # the eleven-byte residue has two explanations instead of one.
    #
    # **[#508](https://github.com/aseeber/PyFiji/issues/508) is one out and four in, and the
    # four arrive from a single sentence** — the largest arrival this set has had, and from a
    # row that did not move.
    #
    # `Analyzer.java` **leaves**, by the #352 route: `Measure`'s sentence cited `:556-704`,
    # the twenty-four indexed writes of `saveResults`, and it was the only live refusal left
    # naming that file. The row runs.
    #
    # `ByteStatistics.java`, `ShortStatistics.java`, `FloatStatistics.java` and
    # `ImageStatistics.java` **arrive**, all four out of `Measure Overlay`'s re-filed
    # sentence, because the mechanism it names — `ImageStatistics.getCentroid` — **is four
    # overrides and a base**, one per pixel type, and a reader checking what the row waits on
    # has to be able to open the one for the specimen in front of them. Every other
    # multi-file sentence in this set cites a *path* (a caller and a callee, two classes
    # apart); this one cites a *dispatch*, which is the first time the rule *the file where
    # the arm stops* has had more than one answer at once and the honest reading is that it
    # has four.
    #
    # **[#509](https://github.com/aseeber/PyFiji/issues/509) is one out and none in**, which
    # no earlier entry here has been. `GelAnalyzer.java` **leaves**: all three of its
    # remaining sentences cited it, and all three rows ran when `IJ.showMessage` landed,
    # because each of them reaches `show` before it reaches the plotter its sentence named.
    # So a file leaves this set without any sentence being rewritten — the rows simply stopped
    # being rows in the queue. `SimpleCommands.java` stays, on twelve other sentences.
    #
    # **[#518](https://github.com/aseeber/PyFiji/issues/518) is four out and none in**, and
    # the four are #508's four: `ByteStatistics.java`, `ShortStatistics.java`,
    # `FloatStatistics.java` and `ImageStatistics.java` all **leave**, because the one
    # sentence that cited them — `Measure Overlay`'s `ImageStatistics.getCentroid` — was
    # paid. They arrived together out of one sentence and they leave together out of the
    # same one, which is the only round trip this set has recorded and is what makes the
    # #508 entry's reading checkable rather than only plausible: a citation of a *dispatch*
    # behaves exactly like a citation of a path, arriving and departing as one.
    #
    # `ImageProcessor.java` **stays**, and that is worth a line because #518 also retired
    # `a processor-level threshold`, whose sentence cited `ImageProcessor.java:792-799`.
    # The file survives on `Edit ▸ Paste`'s and `Remove Outliers...`' sentences — this set's
    # standing rule (*a file leaves when the last sentence citing it goes*) doing the
    # ordinary thing, beside four files doing the unusual one on the same commit.
    #
    # **[#527](https://github.com/aseeber/PyFiji/issues/527) is one out and none in, and the
    # one that leaves is the refusing class's own.** `Clipboard.java` **leaves**: the only
    # sentence citing it was `Edit > Paste`'s, which named `Clipboard.java:83-95` for where
    # the row enters, and the row runs. That is #509's shape — a file going without any
    # sentence being rewritten — but reached the other way round: there three rows ran past
    # the sentence, here one row's sentence was deleted outright because its label joined
    # `MENU_ROWS`.
    #
    # **Nothing arrives, and the name that replaced it is the reason.** `Benchmark`'s
    # sentence re-filed from `a floating paste selection` onto `IJ.setAutoThreshold` and
    # cites `IJ.java:1492-1510` — a file this set has held since `SimpleCommands`'
    # `getDirectory` rows. So a mechanism name can be retired, a successor declared, and the
    # citation set not move at all, which is the complement of #388's `WindowManager.java`
    # entry above: there a corrected sentence added a file without the row moving, and here
    # a replaced sentence adds none while two rows do.
    #
    # `ImagePlus.java` and `ImageProcessor.java` both **stay**, on `Flatten`'s and
    # `Remove Outliers...`' sentences respectively — which is the paragraph directly above
    # being tested one ticket later: it named `Edit > Paste` as one of `ImageProcessor.java`'s
    # two supports, and the file survives the loss of it, so the standing rule held at the
    # smallest margin it has been asked for.
    #
    # **[#526](https://github.com/aseeber/PyFiji/issues/526) is one out and one in**, and the
    # swap is the sharpest form of this set's rule yet. `ImagePlus.java` **leaves**, held by
    # `Flatten`'s sentence one line above, on the smallest margin this set records, and gone
    # the moment that row ran. `ImageCanvas.java` **arrives**, and not because a new row
    # refuses: `Calibration Bar...` re-filed from `ImagePlus.flatten` to the glyph inside it,
    # and the statement that paints that glyph is `ImageCanvas.java:420-421`'s `TextRoi`
    # fork. So **building a method moved a citation inwards** — out of the file holding the
    # method and into the file holding the statement the row now stops at — which is a
    # direction this set had not been moved in. `CalibrationBar.java` does *not* arrive, and
    # that is a test of the rule rather than an accident: the new sentence spells `:371` and
    # `:247` relative to a class it identifies by method, exactly as the old one did.
    # **~~`AboutBox.java`~~ and ~~`TextRoi.java`~~ both leave with
    # [#589](https://github.com/aseeber/PyFiji/issues/589)**, held by the one sentence
    # `about_box.NOT_TRANSCRIBED_SENTENCE` used to be, and they are the **second** pair to
    # span the two ends of one refusal after #580's. The shape is the same and the cause is
    # not: #580's pair were the file holding a method and the file holding its caller, where
    # these two are the file holding the **statement** (`AboutBox.java:46`, which builds the
    # font) and the file holding the **measurement** (`TextRoi.java:544-547`, which consumes
    # it). A refusal that cites both ends of a data flow cites two files, and retiring it
    # drops both at once however far apart they are in ij1's tree.
    # **`Java2.java` arrives with [#622](https://github.com/aseeber/PyFiji/issues/622)**, and
    # it is the first member this set has gained for a file the refusing row **does not
    # execute a line of**. `Show LUT`'s new sentence cites `Java2.java:26` to say what its
    # own hint is *not*: `LutViewer.java:50` names the greyscale `VALUE_TEXT_ANTIALIAS_ON`,
    # `Java2.setAntialiasedText` names `VALUE_TEXT_ANTIALIAS_LCD_HRGB`, and the second is
    # the arm `ij1/glyph_pixels.txt` measured — so a reader who checks only the font and
    # the size concludes the table covers this row. The citation is there to stop that
    # reading, which means this set now holds a file cited as a **contrast** rather than as
    # a location. `LutViewer.java` does not arrive beside it, for #526's own reason: the
    # sentence spells `:116-118` and `:50` against a class it identifies by name.
    #
    # **~~`Java2.java`~~ LEAVES with [#629](https://github.com/aseeber/PyFiji/issues/629)**,
    # seven tickets after it arrived, and it is the shortest stay this set has recorded.
    # The paragraph above is the reason it could be: a file cited as a **contrast** is
    # cited to stop a reader concluding that an existing table covers the row, and the
    # moment the right table exists there is nothing left to contrast with. #629 measured
    # the greyscale arm into `src/pyfiji/ij1/glyph_pixels_grey.txt`, `Show LUT` runs, and
    # its sentence goes with the row.
    #
    # So a contrast citation has a *shorter* half-life than #556's six-lines-over kind,
    # and for a sharper reason: that one prices its own retirement, this one **is** the
    # retirement condition written down. A sentence saying *the table you are thinking of
    # is the wrong one* cannot outlive the right one arriving.
    # **~~`ImageCanvas.java`~~ LEAVES with
    # [#636](https://github.com/aseeber/PyFiji/issues/636)**, 110 issue numbers after #526
    # moved it *inwards*, and the two motions are one claim read twice. #526's paragraph
    # above says building a method moved a citation out of the file holding the method and
    # into the file holding the statement the row then stopped at; this landing built that
    # statement, and the citation leaves the way every other member of this set does -- the
    # last sentence naming the file went with its row. `TextRoi.java` does not arrive to
    # replace it, which is the same test of the rule #526 recorded for `CalibrationBar.java`
    # and the answer is the same: `text_roi.draw_text` refuses `:284`, `:295` and the
    # `CENTER`/`RIGHT` measurement by spelling line numbers against a class it identifies by
    # method, so none of the three puts a file here.
    #
    # So the inward motion #526 found has a **return leg**, and it is worth one line because
    # the two legs are not symmetric: the way in was a row re-filing onto a statement without
    # anything being built, and the way out was that statement being built. A citation can
    # move inwards on a reading and only ever leaves on a landing.
    # ~~`AVI_Reader.java`~~ **left with
    # [#637](https://github.com/aseeber/PyFiji/issues/637)**, by the #352 route — the row
    # runs and its sentence went with it — and it is the shortest stay this set has had
    # against the ledger's own account of the longest-running mistake in it. The #507
    # paragraph above records this file *arriving* because a sentence citing
    # `GenericDialog.java` was swapped for one citing `AVI_Reader.java:1488-1560`, which
    # made the citation right about the file for the first time; 130 issue numbers later the
    # demuxer those lines point at is transcribed and the whole sentence is struck. **Both
    # of this file's movements were caused by the same reading being got right twice**, once
    # about where the arm stops and once about what it stops on, and that is the only member
    # of this set whose arrival and departure share a cause.
    # Batch 22/23: `PluginInstaller.java`, `Printer.java`, `OverlayLabels.java`, and `Overlay.java`
    # left as `Install... `, `Print...`, and `Labels...` ran; `Threads` cites no `.java:line` in
    # its refusal sentence, so `sources` is now empty `set()`.
    assert sources == set([
                       # ~~`SimpleCommands.java`~~ **left with
                       # [#649](https://github.com/aseeber/PyFiji/issues/649)**, and it is
                       # the **first file to leave this set because its class has no live
                       # refusal at all**. Every departure above went on the standing rule —
                       # *a file leaves when the last sentence citing it goes* — with the
                       # class keeping other rows; `ij.plugin.SimpleCommands` had twenty
                       # refusals when #147 raised them and has none, so this is the rule
                       # firing and the class emptying on the same commit.
                       #
                       # It is also the **seed file of this whole set**: it was the first
                       # name in the literal from the day the assertion was written, because
                       # #147's twenty were what made a set worth having. A census that
                       # outlives its seed is the ordinary end for one, and the thing worth
                       # recording is that nothing in this ledger predicted it — every entry
                       # above reasons about which *file* a sentence cites, and none about
                       # whether a class can run out of sentences.
                       # Batch 11 (`B11-1`): `NewPlugin.java` and `Opener.java` left when
                       # `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran.
                       # ~~`Editor.java`~~ **left with
                       # [#607](https://github.com/aseeber/PyFiji/issues/607)**, and it took
                       # a sentence of this ledger with it. The #528 paragraph below says
                       # *"the file is here on `Startup Macros...` and
                       # `Interactive Interpreter...`"* — **it was here on one of them.**
                       # `Startup Macros...`' sentence cites `Opener.java:139-141` and
                       # `Commands.java:167` and spells `new Editor(path)` without a line
                       # number, so it never put this file in the set; when #607 built the
                       # Interactive Interpreter the file went out on the standing rule
                       # (*a file leaves when the last sentence citing it goes*) one
                       # citation earlier than this ledger expected.
                       #
                       # So the #528 entry's reading survives and its arithmetic does not:
                       # `Editor.java` really did outlive every sentence of its **own**
                       # class, and it did so on a single borrowed citation rather than on
                       # two. A count written beside a correct reading is still a count,
                       # and this is the second one this landing found stale in prose that
                       # names its own oracle (`ij1/simple_commands.py`'s heading is the
                       # first).
                       # ~~`TextPanel.java`~~ and ~~`TextWindow.java`~~ **both left with
                       # [#528](https://github.com/aseeber/PyFiji/issues/528)**, and they are
                       # the first *pair* of files to leave this set on one commit for the
                       # #352 reason — their rows run. `Text...`'s sentence cited
                       # `TextPanel.java:1010-1077` and `Editor.java:1315-1344`;
                       # `Text File... `'s cited `TextWindow.java:141-154`. Both rows joined
                       # `MENU_ROWS` and both sentences were deleted outright.
                       #
                       # **`Editor.java` stays, and on nothing of its own.** The file is here
                       # on `Startup Macros...` and `Interactive Interpreter...`, whose
                       # sentences cite it for Fiji's Script Editor and for
                       # `ij.macro.Interpreter` — two names that are not this class's. So the
                       # `Commands.java` reading three paragraphs down (*a file can outlive
                       # every sentence that put it here*) holds a second time, and the pair
                       # beside it is what makes the point sharp: on one commit this set loses
                       # two files whose last citing sentence went and keeps a third whose
                       # last *own* sentence went two tickets ago.
                       # ~~`GenericDialog.java`~~, ~~`Convolver.java`~~ and
                       # ~~`Calibrator.java`~~ **all left with
                       # [#562](https://github.com/aseeber/PyFiji/issues/562)**, three on one
                       # commit and the largest departure this set has recorded — and all
                       # three for the *same* reason, which no earlier multi-file motion
                       # here can say. `GenericDialog.addTextAreas` was cited by four live
                       # sentences and every one of them was the same object, borrowed off
                       # the dialog class by `convolver`, `calibrator` and
                       # `batch_processor`; two of those rows now run and the other two
                       # re-filed onto `ij.macro.Interpreter`, whose sentence cites no file
                       # at all. So one shared constant held three files in this set and all
                       # three went in one edit.
                       #
                       # That is the **opposite** of the `Commands.java` reading two
                       # paragraphs up (*a file can outlive every sentence that put it
                       # here*): a file can also leave while four sentences still exist,
                       # because the four were one. The borrowing those three modules
                       # chose — `MENU_GAPS` holding the dialog class's own object rather
                       # than a copy of its words — is what made the retirement one edit
                       # and what makes this set move by three.
                       #
                       # `GenericDialog.java` has been in this set since the beginning and
                       # is the oldest member to leave.
                       # ~~`ImageMath.java`~~ **left with
                       # [#578](https://github.com/aseeber/PyFiji/issues/578)**, by
                       # the standing rule and in its plainest form:
                       # `image_math.MENU_GAPS` held the file's last citing sentence,
                       # the arm it named was built, and the table emptied. One
                       # module, one sentence, one file.
                       #
                       # It is worth a line anyway for what it is *not*. The three
                       # departures above went together because four sentences were
                       # one borrowed object; `Commands.java` outlived every sentence
                       # that put it here. This is the base case both of those are
                       # exceptions to, and it arrives after both — so the set has now
                       # recorded a file leaving with its last sentence, a file leaving
                       # while four sentences remained, and a file staying with none.
                       # ~~`ImageProcessor.java`~~ **left with
                       # [#571](https://github.com/aseeber/PyFiji/issues/571)**, and it is
                       # the last of this set's members to go by the standing rule (*a file
                       # leaves when the last sentence citing it goes*) having **already
                       # survived that rule twice on the smallest margin it records**. #518
                       # retired `a processor-level threshold` and the file was held by
                       # `Edit > Paste`'s and `Remove Outliers...`' sentences; #527 took
                       # `Edit > Paste` and it was held by `Remove Outliers...` alone; #556
                       # took that, and what held it from then on was `Label...`'s two —
                       # `width` citing `:1602-1610` and `draw` citing `:1425-1435` into
                       # `drawString2`. Both of those sentences are now **deleted**, and the
                       # entry worth reading is why they could be: neither was true when it
                       # was written. `ImageProcessor.getStringWidth` was built at #378 —
                       # *one day after `StackLabeler` landed* — and `drawString` at #563, so
                       # this file has been in this set since #445 on the strength of a
                       # citation to a method the port already had.
                       #
                       # So the standing rule is sound and the thing it was ranging over was
                       # not. A citation set derived from live refusals is exactly as true as
                       # the refusals, and `claim_audit` cannot check a refusal whose row is
                       # in `MECHANISM_GAPS` — which is the one condition every member of
                       # this set satisfies by construction.
                       # ~~`IJ.java`~~ **LEAVES WITH
                       # [#642](https://github.com/aseeber/PyFiji/issues/642), AND IT IS THE
                       # FIRST MEMBER TO LEAVE WITHOUT ITS ROW MOVING.** Every departure
                       # above is a row that ran — #352's route, #509's, #527's, #636's,
                       # #637's. `Benchmark` still refuses; what went is the *sentence*,
                       # re-filed from `a floating paste selection` onto
                       # `ij.measure.ResultsTable.sort` and citing `ResultsTable.java` where
                       # the one before it cited `ImagePlus.java:2970` and `IJ.java:327`.
                       #
                       # So a re-filing can empty this set of a file, which the #527
                       # paragraph above explicitly recorded the *converse* of: there a
                       # mechanism was retired, a successor declared, and the citation set
                       # did not move, *"which is the complement of #388's entry"*. Fifteen
                       # tickets of evidence said a re-filing is citation-neutral and this
                       # one says it is not — the difference is whether the successor's
                       # sentence happens to cite the same file, which is an accident of
                       # which statement the row stops at and not a property of re-filing.
                       # Batch 11 (`B11-1`): `Commands.java` left when `Startup Macros...` ran.
                       # ~~`ResultsTable.java`~~ arrived at #642 from `Benchmark`'s new
                       # sentence citing `:1616-1663` and `:1665-1683`, as the **first file
                       # in this set the port transcribes 1,700 lines of** — which is why
                       # the mechanism was named for the method rather than the class.
                       #
                       # **AND IT LEAVES AT [#647](https://github.com/aseeber/PyFiji/issues/647),
                       # FIVE TICKETS LATER, BY THE #352 ROUTE: THE ROW RAN.** That is the
                       # **shortest stay this set has recorded**, shorter than
                       # `AVI_Reader.java`'s 130 issue numbers which the paragraph above
                       # calls the shortest — corrected here rather than left standing, and
                       # the two are not the same kind of brevity. `AVI_Reader.java` was
                       # short because a long-standing misreading was got right twice; this
                       # one is short because the citation was right the first time and what
                       # it cited was forty-eight lines.
                       #
                       # **So the pair #642 set up is complete and both halves hold.** That
                       # entry's finding was that a re-filing is *not* citation-neutral,
                       # against fifteen tickets of evidence that it is — the file arrived on
                       # a sentence that moved rather than on a row that stopped moving. The
                       # departure is the ordinary kind, so the set has now seen this one
                       # file enter by the exceptional route and leave by the standard one,
                       # which no other member has done.
                       # ~~`ImageWindow.java`~~ and ~~`HyperStackConverter.java`~~ **both
                       # left with [#580](https://github.com/aseeber/PyFiji/issues/580)**,
                       # out of **one** deleted sentence — the second pair to leave together
                       # after #528's, and the first pair where one of the two is the
                       # refusing class's own file and the other is the mechanism's.
                       #
                       # `hyper_stack_converter.WINDOW_REPLACEMENT_ABSENT` cited
                       # `HyperStackConverter.java:229` for where the row enters and
                       # `ImageWindow.java:107-131` for what it enters, and the row runs, so
                       # the sentence is gone and both citations with it. That is #527's
                       # shape — a file going because its label joined `MENU_ROWS` — with
                       # the one difference this set has not had: the departing pair spans
                       # the two **ends** of a single refusal, so the citation set loses the
                       # caller and the callee at once where every earlier departure lost
                       # one or the other.
                       #
                       # **`Interpreter.java` arrives with
                       # [#586](https://github.com/aseeber/PyFiji/issues/586), on the same
                       # commit that loses `Macro_Runner.java`, and neither motion is a row
                       # changing bucket.** The two batch rows' sentence said they wanted
                       # *"the macro engine"* and cited no file at all; the re-read names
                       # `Interpreter.runBatchMacro` and `Interpreter.java:195-205`, because
                       # what those rows want is one entry point of a class this port now
                       # has. So a file joins this set because a refusal got **more
                       # precise**, which is `ImageCanvas.java`'s #526 direction (*building a
                       # method moved a citation inwards*) reached without building anything
                       # in the file cited: there the row re-filed onto a statement, here it
                       # re-filed onto a method of a class whose other methods it already
                       # reaches.
                       #
                       # **~~`Interpreter.java`~~ LEAVES with
                       # [#605](https://github.com/aseeber/PyFiji/issues/605)**, nineteen
                       # tickets later, and the departure is the arrival's exact mirror.
                       # It joined because a refusal got more precise without anything
                       # being built in the file cited; it goes because the two rows
                       # carrying that refusal **started running** without anything being
                       # built in the file cited either. `batch_processor.PROCESSING_ABSENT`
                       # still names `Interpreter.java:195-205`, word for word — it is
                       # simply no longer in `MECHANISM_GAPS`, because the sentence turned
                       # out to stand one guard behind a click rather than in front of one.
                       #
                       # So this set has now gained and lost one file for reasons that are
                       # both about *phrasing and filing* and neither about ij1 or about
                       # this port's coverage of it. That is the sharpest reading it has of
                       # what it measures: the set is of files **cited by live refusals**,
                       # and a file can leave it while every sentence naming it is still
                       # true and still raised.
                       #
                       # **~~`ImageJ.java`~~ LEAVES with
                       # [#630](https://github.com/aseeber/PyFiji/issues/630)**, and it is
                       # the plainest departure this set has recorded since
                       # `RankFilters.java`': `File > Quit`'s sentence cited
                       # `ImageJ.java:700-706` and `:824-854`, that row runs, and no other
                       # sentence in the tree cites the file. What makes it worth a line
                       # beside the plainness is the contrast with the paragraph above it:
                       # `Interpreter.java` left while every sentence naming it was still
                       # true and still raised, and this one leaves with its sentence
                       # **deleted** — the one clause of it that was not a statement of ij1
                       # turned out to be a ruling applied to a site it was not made for.
                       # Two departures, two kinds of *no longer cited*, and only one of
                       # them is about the file.
                       #
                       # **~~`FileSaver.java`~~ LEAVES with
                       # [#628](https://github.com/aseeber/PyFiji/issues/628)**, and it is
                       # the **third** kind of departure this set has now recorded. The
                       # sentence that cited it was `save_as_jpeg`'s, built from
                       # `file_saver._OTHER_FORMATS` and naming `FileSaver.java:388-393` for
                       # the arm the refusal stopped on; that arm runs, and the entry is
                       # deleted. Where `Interpreter.java` left with its sentence still true
                       # and `ImageJ.java` left with its sentence refuted, this one leaves
                       # with its sentence **discharged** — every clause of it was true, it
                       # named the right statement, and somebody paid it. Three departures,
                       # three reasons, and only the middle one was a defect.
                       #
                       # It is also the file that has been in this set the longest of the
                       # three: since #305, which is 323 tickets. A file can be cited by one
                       # sentence for that long and leave in one landing.
                       # ~~`RankFilters.java`~~ **left with
                       # [#556](https://github.com/aseeber/PyFiji/issues/556)**, and it is
                       # the last of #328's citations to go: the sentence that cited it
                       # three times -- `:127`, `:132` and `:128-131` -- was
                       # `Remove Outliers...`', and that row runs. The paragraph a thousand
                       # lines above calls those three citations *"the rule's plainest
                       # case"*, a refusing class citing its own file for the lines its
                       # arms stop at, and the plainest case is also the one that leaves
                       # most cleanly: no other sentence in the tree had ever cited it.
                       # ~~`Hotkeys.java`~~ and ~~`Menus.java`~~ **both left with
                       # [#655](https://github.com/aseeber/PyFiji/issues/655)**, on the
                       # standing rule — the one sentence citing either went with its row —
                       # and they are the **third pair to leave on one commit** after
                       # #528's and #589's. What distinguishes this pair is the #306
                       # paragraph eight hundred lines above, which put `Menus.java` here
                       # as *the first file cited by a sentence for a method PyFiji has
                       # transcribed in full* and called `Hotkeys.java` *the ordinary case
                       # beside it*. Both readings were about `Menus.installPlugin`, which
                       # the sentence cited to say **nothing is missing there** — and the
                       # file leaves on the other method in it, the one that was missing.
                       #
                       # So a file can enter this set to witness an *absence of* a gap and
                       # leave when a different gap in the same file is paid, which is the
                       # sharpest thing a citation census can say about its own unit: the
                       # unit is the file, the claim is about a method, and the two come
                       # apart whenever a class is large enough to hold both.
                       # **[#516](https://github.com/aseeber/PyFiji/issues/516) is two out
                       # and none in**, from five rows leaving the queue across three
                       # files:
                       #
                       # `Opener.java` **stays**, and that is the finding rather than the
                       # omission: `Results... ` and `Table... ` cited it and both rows
                       # run, but `File > Open Next`'s sentence cites
                       # `NextImageOpener.java` *and* this file, so the set cannot see the
                       # two departures at all. A membership set under-reports every exit
                       # that is not the last one, which is the price of keying it on files
                       # rather than on sentences -- stated here because this is the first
                       # commit where two rows left a file and the set did not move.
                       #
                       # `ResultsTable.java` **leaves** by two routes at once, which no file
                       # here has done before: `Image to Results` and `Results to Image` ran
                       # (the #352 route), and `Save XY Coordinates...` turned out never to
                       # have been waiting (the #507 route). One file, two kinds of exit,
                       # one commit.
                       #
                       # `Prefs.java` **leaves**, and the paragraph above that welcomed it
                       # is the one worth re-reading. It arrived because `Save XY
                       # Coordinates...`' sentence cited `Prefs.java:578` -- a line that is
                       # *commented out* -- to argue that **both sides write the heading
                       # line**, and it earned its place on the grounds that *"without it
                       # the eleven-byte residue has two explanations instead of one"*.
                       # There were two explanations, the sentence picked the wrong one, and
                       # the citation was the thing that made the wrong one look settled:
                       # `:578` is commented out, so `dontSaveHeaders` is **not** loaded
                       # from the file -- and that is exactly why `Edit > Options >
                       # Input/Output...`, 232 rows earlier in the same sweep, could set it
                       # and nothing in `reset()` could put it back. The citation was right
                       # about the line and backwards about what it implied. So this set has
                       # now seen a file arrive for a citation that was itself the defect,
                       # which is the sharpest thing it has said about its own rule.

                       # [#318](https://github.com/aseeber/PyFiji/issues/318)'s two, from one
                       # sentence -- see the paragraph above the count. `Overlay.java` is the
                       # first file here named for a **field declaration** rather than for a
                       # statement an arm stops at or a call it stops on, and the reason is
                       # that the mechanism itself is a field: a sentence about five absent
                       # properties has nowhere else to point.
                       # Batch 23 (`B23-1` / #650): `OverlayLabels.java` and `Overlay.java` left when `Labels...` ran.
                       # **`FFT.java` LEFT THIS SET with
                       # [#352](https://github.com/aseeber/PyFiji/issues/352), and it is the
                       # first departure since #158's** -- the paragraph above is written
                       # about exactly this case and had never had an instance of it. `FFT`'s
                       # sentence was the only one citing that file; the transform landed, the
                       # row was built, and the sentence went with it. `FFT Options...`'
                       # sentence stays in the queue and cites `GenericDialog.java:558`, which
                       # is already here from other rows -- so a class can leave this set while
                       # keeping a row in the queue, which is the distinction the
                       # docstring says a count could not show.
                       # ~~`Profiler.java`~~ **left with
                       # [#570](https://github.com/aseeber/PyFiji/issues/570)**, by the #352
                       # reason once more — both of its citing rows ran, which is the first
                       # time a file has left this set with *two* rows rather than one. And
                       # `StackPlotter.java` does **not** arrive in its place, which is the
                       # test of the rule: `Plot XY Profile`'s re-pointed sentence spells
                       # `StackPlotter.run:77` relative to a class it identifies by method,
                       # exactly as #526's `CalibrationBar.java` did not arrive for the same
                       # reason. What the re-pointing *did* move is the leading name, from
                       # `ij.gui.ProfilePlot` to `ij.gui.Plot`, and this set cannot see that
                       # at all.
                       # ~~`RoiDefaultsDialog.java`~~ **left with
                       # [#539](https://github.com/aseeber/PyFiji/issues/539)**, by this set's
                       # first reason again — its one citing row runs — and it is the file
                       # whose entry above — the one headed *"Twenty-four files as of
                       # #302"* — calls it *"the refusing class's own file"*. So the set loses one of the few members that were the subject
                       # of their own sentence rather than the place an arm stopped, which is
                       # the departure that makes the rule plainest: a class's file is in here
                       # because a sentence names it and leaves when that sentence does,
                       # whether or not the class is still in the tree. `ij1/toolbar.py` is
                       # where the paid mechanism landed and `Toolbar.java` was **never** in
                       # this set — the sentence named `RoiDefaultsDialog.java:50-51`, the
                       # call site, not `Toolbar.java:1069`, the body.
                       # Batch 22 (`B22-2`): `Printer.java` left when `Print...` ran.
                       # ~~`MemoryMonitor.java`~~ **left with
                       # [#657](https://github.com/aseeber/PyFiji/issues/657)**, by
                       # this set's first reason -- its one citing row runs -- and it
                       # is the **last file in this set whose own sentence cited
                       # `PlugInFrame.java` as well**. The #535 paragraph just below
                       # records `PlugInFrame.java` leaving on that class's other
                       # row; this file was the survivor of that pair, and what kept
                       # it was not the frame -- the sentence's second clause named a
                       # `while (!done)` loop and a `Graphics2D` plot, and those are
                       # what #657 paid. A citation can outlive the mechanism it
                       # names by 251 tickets, which is the eighth shape of mechanism
                       # filing this file records and the first one this set can see.
                       # ~~`PlugInFrame.java`~~ **left with
                       # [#535](https://github.com/aseeber/PyFiji/issues/535)**, by the same
                       # first reason: its one citing row runs. **And it is the one departure
                       # here that this set predicted in writing.** The #316 paragraph above
                       # says `PlugInFrame.java` *"does not leave with it ... `frame_commands`'
                       # sentence did, and that row still refuses"* -- so the file's whole
                       # membership was one sentence's, said out loud four tickets before that
                       # sentence was deleted. A prediction about a set's membership is
                       # usually only checkable by waiting, and this one waited and was right.
                       #
                       # **Five other refusing modules still name the class and none of them
                       # puts the file here**, which is the convention this set is for:
                       # `fitter` and `memory_monitor` write `ij.plugin.frame.PlugInFrame`
                       # with no citation at all, so a reader needs no file to find the
                       # statement. Only `frame_commands` cited `:12-24`, and only because the
                       # thing it was pointing at -- a constructor's window and focus listener
                       # -- is a span rather than a name.
                       # ~~`ImportDialog.java`~~ **left with
                       # [#510](https://github.com/aseeber/PyFiji/issues/510)**, the way
                       # `Compiler.java` left with #507 and for the first of the three
                       # reasons this set has recorded: its one citing row runs. `Raw...`'s
                       # sentence was the only one naming it, and it named it for exactly the
                       # reason the paragraph above gives — the file where the *arm* stops,
                       # two calls past `Raw.java`'s own two lines. `TIFF Virtual Stack...`'s
                       # replacement sentence brings **no** file in its place: it names
                       # `FileInfoVirtualStack.init` with a bare `:78-82`, the `ThreadLister`
                       # convention, because the refusing class is its own subject.
                       # ~~`TextWindow.java`~~ — left with #528; see the paragraph beside
                       # `Editor.java` above, where both of this commit's departures are read
                       # together.
                       # ~~`WindowManager.java`~~ **left with
                       # [#613](https://github.com/aseeber/PyFiji/issues/613)**, and it is
                       # the exact undoing of #388's arrival three hundred lines up, which
                       # is the only entry in this set to have had both ends recorded.
                       # #388 brought it in by **correcting** a sentence — `Put Behind
                       # [tab]` had named `IJ.selectWindow`, #388 built that, and the
                       # sentence moved one call down to `setCurrentWindow` at `:31-55`
                       # and cited the file for the first time. #613 built *that*, the row
                       # runs, and the sentence is deleted rather than moved again, so the
                       # file goes with it.
                       #
                       # **The pair is this set's cleanest statement of what #388 called
                       # the stale-sentence shape**, and of its limit: a mechanism sentence
                       # names the first thing missing, so building that thing moves the
                       # sentence and its file rather than retiring the row — *until the
                       # move runs out*, which it does when the next thing down is the last
                       # thing. Two landings, one file in and one file out, and nothing
                       # between them could have said which of the two it would be.
                       # ~~`AboutBox.java`~~ and ~~`TextRoi.java`~~ were #315's two,
                       # both `About ImageJ...`'s, and both left with #589 when that row
                       # ran -- see the paragraph above the assertion. `Refresh Menus`
                       # cites `Menus.java`, which its own mechanism's two siblings had
                       # already put here, so neither of #315's rows is in this set now.
                       # **Thirty-three as of
                       # [#335](https://github.com/aseeber/PyFiji/issues/335)**, and all three
                       # of its refusals cite their own class -- the `ThreadLister` convention,
                       # the refusing class being the sentence's subject. `Channels.java` and
                       # `ColorPicker.java` because each of those rows stops on its own
                       # `super(...)`, and `LutViewer.java` because the whole of what that row
                       # cannot do is one span of one method (`:49-119`). **Three rows, three
                       # files, and not one arm stopping in somebody else's class** -- the
                       # opposite of #331's four, and the reason is that a row stopping at
                       # statement one has nowhere else to cite.
                       #
                       # **`ColorPicker.java` LEAVES with
                       # [#499](https://github.com/aseeber/PyFiji/issues/499)**, the second
                       # departure since #158's and the second *by being built* since #495's
                       # `Editor.java`. `Color Picker...`' sentence was the only one citing
                       # it, and it cited it for the `super("CP")` the row stopped at; the
                       # `ij.plugin.frame.PlugInDialog` that call reaches now exists, so the
                       # row runs and the sentence goes with it. `Channels.java` stays, which
                       # is the pair this entry was written about splitting: two rows filed
                       # together at statement one of two classes that share a superclass,
                       # and one superclass frees exactly the one whose *contents* this port
                       # can draw.
                       #
                       # ~~`Channels.java`~~ **left with
                       # [#535](https://github.com/aseeber/PyFiji/issues/535)**, one ticket
                       # after the pair was split, and **the split's stated reason was wrong**.
                       # The paragraph above says the superclass *"frees exactly the one whose
                       # contents this port can draw"*, with the implication that it could not
                       # draw `Channels`'; it could. `Channels.java:83`'s `getNChannels()` has
                       # been in this port since #71, so the checkbox column that sentence
                       # offered as the obstacle was never one, and what separated the two
                       # rows was a ticket rather than a capability. Recorded here rather than
                       # repaired above, because the two paragraphs read together are the
                       # finding: a set that records *why* a member stayed is only as good as
                       # the reason, and this one held an untested reason for one ticket.
                       #
                       # **~~`LutViewer.java`~~ LEAVES with
                       # [#629](https://github.com/aseeber/PyFiji/issues/629)**, and it
                       # is the last of #335's three. All three came in as the
                       # `ThreadLister` convention -- the refusing class being its own
                       # sentence's subject -- and all three leave by their rows running,
                       # 164, 200 and 294 issue numbers apart. What the trio says in
                       # retrospect is that *a row stopping at statement one has nowhere
                       # else to cite* is a statement about the **queue** and not about
                       # the work: two of the three were one superclass away and this one
                       # was a 323 KB table of glyph coverage, and the citation set could
                       # not tell them apart because the citation was identical.
                       # **Thirty-four as of
                       # [#340](https://github.com/aseeber/PyFiji/issues/340)**, whose four
                       # rows add **one**, and it is #304's shape a third time: a sentence
                       # citing the file its *arm* stops in. `Macro... ` and
                       # `Virtual Stack...` both name `GUI.java:273-278` -- the one-argument
                       # `newNonBlockingDialog` -- and spell their own class's line as a bare
                       # `BatchProcessor.showDialog:124`, which is the `ThreadLister`
                       # convention with the subject in the method name instead of the file.
                       #
                       # The other two add nothing. `Measure...` names `IJ.java:1904-1910`
                       # for `getDirectory`'s else arm and its own line as a bare
                       # `BatchMeasure.run:12`; `Convert...` spells **no** `.java` at all,
                       # because `BatchConverter.addPanels`' two `addPanel` calls and the
                       # `showDialog` above them are all in the refusing class and all
                       # written as bare `:132`, `:140` and `:103`.
                       #
                       # So a queue keyed on the refusing class would point a reader at
                       # `BatchProcessor.java`'s 482 lines for a gap that is six lines of
                       # `ij/gui/GUI.java`, which is the argument this set was added to make.
                       #
                       # **~~`GUI.java`~~ left at
                       # [#536](https://github.com/aseeber/PyFiji/issues/536)**, the second
                       # name this set has lost and the first to leave while **both** of its
                       # rows stay in the queue. #406's departure (below) took its row with
                       # it; this one is the rule that entry states, exercised: the six lines
                       # of `GUI.java` were built, the two rows re-filed onto
                       # `GenericDialog.addPanel` one statement later, and their new sentences
                       # spell `BatchProcessor.addPanels` and bare `:282`/`:291`/`:306` — the
                       # `Convert...` convention two lines up, arrived at from the other side.
                       # So the argument this set was added to make is now made by its own
                       # *counter*-example: a gap that really was six lines of another file is
                       # paid, and what is left is the refusing class's own.
                       # **`LineWidthAdjuster.java` was thirty-five as of
                       # [#316](https://github.com/aseeber/PyFiji/issues/316) and is the first
                       # name this set has ever *lost***:
                       # [#406](https://github.com/aseeber/PyFiji/issues/406) built
                       # `ij.plugin.frame.PlugInFrame`, the row runs, and its sentence is gone
                       # with it. Every entry above and below arrived; this is what a
                       # departure looks like, and it is worth a comment rather than a
                       # deletion because three later entries still cite it *by name* for its
                       # rule — #329's three files and #320's `Recorder.java` all spell the
                       # file because the statement they name is a constructor's
                       # `super(title)` and a bare line number would point at one word. The
                       # rule outlives the specimen, so the specimen stays readable here.
                       #
                       # `PlugInFrame.java` does **not** leave with it, and that is the other
                       # half of #316's paragraph coming good: this row named the superclass
                       # without a number, so it never put it in the set —
                       # `frame_commands`' sentence did, and that row still refuses.
                       # **Thirty-six as of
                       # [#301](https://github.com/aseeber/PyFiji/issues/301)**, whose
                       # four rows add **one** — and three of the four add none, which is
                       # the `ThreadLister` convention at its widest yet.
                       # `ParticleAnalyzer.showDialog:360` and `ScaleDialog.run:71` are
                       # bare method-and-line, the refusing class being the sentence's
                       # subject; `Calibrate...` cites `GenericDialog.java:828-858`, which
                       # is already here, because its sentence is the **dialog's** and not
                       # the row's — the one live refusal in this queue whose text belongs
                       # to a module that backs no row.
                       #
                       # `Distribution.java` is the arrival and it is the refusing class's
                       # own, cited at `:117` with the file because the sentence also names
                       # `ij1/image_statistics.py:119` — two files a reader is asked to put
                       # side by side, so neither can be a bare number.
                       #
                       # ~~`Distribution.java`~~ **left with
                       # [#598](https://github.com/aseeber/PyFiji/issues/598)**, which
                       # built the row. It was the refusing class's own file, cited by the
                       # one sentence this queue had for `Analyze ▸ Distribution...`.
                       #
                       # **It leaves together with `HistogramWindow.java` and
                       # `HistogramPlot.java` below, and the three of them are one
                       # sentence's whole citation list** — so this set loses three files
                       # to a single `MENU_GAPS` entry being deleted, which is the largest
                       # departure it has had and the clearest statement of what it counts:
                       # not classes PyFiji is short of, but **files a live refusal points
                       # a reader at**. A sentence that grew two files at #569 to say the
                       # gap had got smaller takes all three with it when the gap closes.
                       # **Thirty-eight as of
                       # [#317](https://github.com/aseeber/PyFiji/issues/317)**, whose
                       # two rows add **two** — the first ticket since #335 where every
                       # refusal brings a file, and unlike #335's three, neither of these is
                       # the `ThreadLister` convention. Each cites its own class **and**
                       # somebody else's, which is what a row stopping one call down looks
                       # like when the statement it stops at is worth pointing at.
                       #
                       # `HyperStackConverter.java:229` names the `new StackWindow(imp2)`
                       # that hands a live window to `ImageWindow.java:107-131`'s replacing
                       # constructor — both files, because the mechanism is the second one's
                       # `:125` and the row is the first one's statement. `ImageWindow.java`
                       # was already here from `File ▸ Close`.
                       #
                       # ~~`HyperStackReducer.java:159-179` is the **span of a dialog that
                       # is entirely built**, cited so a reader can count the two messages
                       # and four boxes against `generic_dialog.arrange_grid`'s refusal. It
                       # is the first entry in this set pointing at ij1 code PyFiji has
                       # transcribed line for line: every other `.java` here marks something
                       # the tree could not write.~~
                       #
                       # **And that was the warning**, read with four tickets' hindsight by
                       # [#502](https://github.com/aseeber/PyFiji/issues/502): a refusal
                       # citing a span the tree had written line for line is a refusal
                       # pointing at something other than the gap, and the gap here turned
                       # out to be nowhere — `run:32-34` returns above the dialog on both
                       # committed specimens, so the row runs and
                       # `HyperStackReducer.java` leaves this set. Nothing in the queue
                       # cites a fully-transcribed span any more, which is the property that
                       # sentence had implicitly claimed was impossible.
                       #
                       # ~~`HyperStackConverter.java`~~ left with #580 — see the pair entry
                       # above, where both of that sentence's citations are recorded.
                       # **Forty-one as of
                       # [#329](https://github.com/aseeber/PyFiji/issues/329)**, whose
                       # three rows add **three** — every one of them the refusing class's
                       # own file, and every one of them spelled with the file rather than
                       # bare. That is `LineWidthAdjuster.java`'s reason three times over:
                       # the statement each sentence names is a constructor's
                       # `super(title)`, and a bare `:42`, `:88` or `:92` would point a
                       # reader at one word.
                       #
                       # **The largest single arrival this set has had**, and the cheapest:
                       # three files, no new mechanism name, and `PlugInFrame.java` — which
                       # all three sentences are *about* — is re-cited by none of them. It
                       # arrived from #321 and the rule that keeps it at one entry is the
                       # same one #316's paragraph above states: a row that stops **at** the
                       # superclass's call names the class without a number, and only a row
                       # stopping **inside** it gives it a line.
                       #
                       # **`RoiManager.java` left with
                       # [#537](https://github.com/aseeber/PyFiji/issues/537)**, and it is the
                       # first departure from this set where the sentence that cited the file
                       # was the refusing class's **own** `super(title)` note. All three of
                       # #329's arrivals were that shape; one of the three has now been paid,
                       # and what paid it is the class being built rather than the citation
                       # being re-pointed, so the file leaves without any other sentence
                       # changing. The two that remained — `Fitter.java` and
                       # `SyncWindows.java` — were the same shape still waiting, which is what
                       # makes this a measurement of the shape rather than of the ticket:
                       # three files arrived together on one argument and they do not leave
                       # together.
                       #
                       # **`SyncWindows.java` leaves with
                       # [#547](https://github.com/aseeber/PyFiji/issues/547)**, by the same
                       # route and for the same reason — the class was built, the sentence
                       # went with it, and no other sentence changed. So the three that
                       # arrived together have now left one at a time across three tickets
                       # and `Fitter.java` is alone on the argument. What the pair of
                       # departures adds to the entry above is that the shape leaves the way
                       # it arrived: a sentence naming its own class's `super(title)` is
                       # retired by building that class and by nothing else.
                       #
                       # **`Fitter.java` leaves with
                       # [#588](https://github.com/aseeber/PyFiji/issues/588)**, the third
                       # and last, by the same route again — and the three-ticket run is now
                       # the whole life of the argument #329 made. Three files arrived on one
                       # sentence-shape in one commit and left on three separate commits, each
                       # time because the class under the `super(title)` was built and for no
                       # other reason. Nothing arrives in its place: `Curve Fitting...` cites
                       # no other ij1 file, and the absences the row still meets are raised
                       # **inside methods of modules whose rows run**, which this set does not
                       # read — `ij1/curve_fitter.py` names `CurveFitter.java:1395-1460` in a
                       # live `NotTranscribed` and `CurveFitter.java` is correctly not here.
                       # **Forty-three as of
                       # [#320](https://github.com/aseeber/PyFiji/issues/320)**, whose
                       # three rows add **two** — one per refusal, and both the refusing
                       # class's own file, which is #335's shape rather than #331's.
                       #
                       # `Recorder.java` is `LineWidthAdjuster.java`'s case exactly: the
                       # statement the sentence names is a constructor's `super("Recorder")`
                       # and a bare `:50` would point a reader at one word, so the file is
                       # spelled even though the refusing class is the sentence's own
                       # subject. `PlugInFrame.java` is re-cited by neither, which keeps the
                       # rule #329's paragraph states — a row stopping **at** the
                       # superclass's call names the class without a number.
                       #
                       # ~~`Macro_Runner.java`~~ was the odd one and the only underscore in
                       # this set, and it **left with
                       # [#586](https://github.com/aseeber/PyFiji/issues/586)**. Its sentence
                       # named `Macro_Runner.runMacro:162` bare — the `ThreadLister`
                       # convention — *and* `Macro_Runner.java:33-39` with the file, because
                       # the two were different places: where the interpreter was constructed
                       # and the row's own arm around it. Both citations went in one
                       # deletion, which is #527's shape (*a file goes because its label
                       # joined `MENU_ROWS`*) with the detail that makes it worth a line:
                       # **the row that freed it is not the row the ticket set out to free.**
                       # The two citations were the two ends of one refusal, as #580's pair
                       # was, and here both ends are in the same file — so the set loses one
                       # name for two spans where that landing lost two names for two.
                       # **Gone with [#597](https://github.com/aseeber/PyFiji/issues/597)**,
                       # which is #527's shape once more: the file leaves because its label
                       # joined `MENU_ROWS`. The two citations the paragraph above describes
                       # went in one deletion and nothing replaced them -- `ij1/recorder.py`
                       # still names four absences and cites `Recorder.java` for each, and
                       # this set cannot see them, because it reads the ij1 files named by
                       # **refusing rows** and this row runs.
                       # **Forty-four as of
                       # [#356](https://github.com/aseeber/PyFiji/issues/356)**, whose
                       # two rows add **one** between them -- both sentences spell
                       # `Compiler.java`, and each also cites a file this set already had.
                       #
                       # `Edit...` names `Compiler.edit:46` bare and `Compiler.java:44-49`
                       # with the file, because the sentence then walks a reader out to
                       # `OpenDialog`'s three-argument constructor at `:219`: two spans of
                       # two classes in one sentence, so neither can be a bare number.
                       # `Compiler...` names `Compiler.java:18-22, :275-276` for the message
                       # and its `addMessage` call, and `GenericDialog.java:794-795` -- here
                       # since #307 -- for the component ij1 builds out of it.
                       #
                       # **The gap the second sentence is about is not in a `.java` file at
                       # all**, which is new: what `Compiler...` waits on is two rules of
                       # `ij1/generic_dialog.py`, one at `layout` and one at
                       # `:702-711`, so the `.java` citations are where ij1 *makes* the
                       # component and the absence is PyFiji's own. `GUI.java`'s argument
                       # (#340) with the direction reversed -- there the refusing class was
                       # the wrong place to look because the gap was six lines of somebody
                       # else's ij1 file; here it is the wrong place to look because the
                       # class is transcribed whole and the gap is in `ij1/`.
                       #
                       # ~~`"Compiler.java"`~~ -- **gone with
                       # [#507](https://github.com/aseeber/PyFiji/issues/507)**, and the
                       # paragraph above is why it had to be: *the gap is in `ij1/`* was
                       # true, and a gap in `ij1/generic_dialog.layout` is a gap on an arm
                       # `GenericDialog.showDialog` returns above under macro options. The
                       # citation was sound, the class reading was sound, and the row was
                       # still filed behind a wall its cell never reached. Struck rather
                       # than deleted because this entry argued its own case better than
                       # any other in the set and was wrong anyway.
                       # **Forty-five as of
                       # [#451](https://github.com/aseeber/PyFiji/issues/451)**, whose
                       # **three** rows add one between them, which is the fewest files per
                       # row this set has ever gained: all three sentences are
                       # `ij.plugin.frame.ContrastAdjuster`'s and cite `ContrastAdjuster.java:16`
                       # for the `extends` and bare `:64`, `:100-246` and `:248-250` for the
                       # rest, because everything each row stops in front of is in the
                       # refusing class. The `ThreadLister` convention, three rows wide.
                       #
                       # `PlugInDialog.java` does **not** join, and that is #335's rule and
                       # not an omission: a row stopping at its superclass's `super(` names
                       # the class without a number, exactly as `Channels.java`' and
                       # `ColorPicker.java`' two rows do above. `PlugInFrame.java` is in this
                       # set because a *built* class's file could be pointed at; there is no
                       # line of `PlugInDialog` in this port to send anyone to.
                       # ~~`"ContrastAdjuster.java"`~~ — **out with
                       # [#554](https://github.com/aseeber/PyFiji/issues/554)**, which built
                       # the window all three of those sentences named. It is the first
                       # departure from this set that takes **three** rows' citations at once,
                       # and the paragraph above is what makes that unsurprising: a file that
                       # arrived as *one* entry for three rows leaves as one. What the pair of
                       # events measures is that this set is keyed on the **file** and the
                       # queue on the **label**, so the same landing moves this by one and the
                       # equality at the top of this test by three — the sharpest available
                       # statement of what each of the two counts.
                       #
                       # `PlugInDialog.java` is unaffected, having never been in; the rule
                       # that kept it out survives all three of its rows leaving.
                       # **Forty-six as of
                       # [#339](https://github.com/aseeber/PyFiji/issues/339)**, whose one
                       # row adds one, the refusing class's own — the `ThreadLister`
                       # convention, with the file spelled rather than bare because the
                       # sentence points at **three** statements of it and the whole of the
                       # ruling is the distance between two of them: the `new SaveDialog` at
                       # `PluginInstaller.java:86`, the fork above it at `:61-91`, and the
                       # `Menus.updateImageJMenus()` at `:97` that the row's other two arms
                       # stop on. A bare `:86` would have made the arithmetic unreadable.
                       #
                       # **`Menus.java` is not re-cited and `SaveDialog.java` never joins**,
                       # and the pair of absences is the rule twice over. The first is #315's
                       # case from the other side: this sentence names the menu rebuild as
                       # the gap it is *not* waiting on, so it spells the call and no file.
                       # The second is `writer.py`'s twelve rows' shape — `ij.io.SaveDialog`
                       # is named as a class with no line, because there is no line of it in
                       # this port to send a reader to.
                       # Batch 22 (`B22-1`): `PluginInstaller.java` left when `Install... ` ran.
                       # **[#409](https://github.com/aseeber/PyFiji/issues/409) adds one file
                       # and re-cites another.** `Image > Stacks > Plot Z-axis Profile`'s
                       # sentence names `ZAxisProfiler.java:252` *and* `Analyzer.java:545-546`,
                       # and `Analyzer.java` was already here (`Analyze > Measure`, #327). Both
                       # are spelled because the distance between them is the ruling: `:252` is
                       # where the click stops and `:545-546` is why. A sentence citing only
                       # the caller would have filed the row under a class this port builds a
                       # great deal of (#290's rule); one citing only the callee would have
                       # lost that the row reaches it once per slice with `showResults` false
                       # and the table discarded.
                       #
                       # ~~`ZAxisProfiler.java`~~ **leaves with
                       # [#587](https://github.com/aseeber/PyFiji/issues/587)**, which made
                       # that row run — the #352 reason, like every departure above it, and
                       # no ordinal because nothing here derives one.
                       #
                       # **What it adds is the other half of the `Analyzer.java` pair.**
                       # The sentence that put this file here cited *both* `:252` and
                       # `Analyzer.java:545-546`, and #508 paid the callee: `Analyzer.java`
                       # stayed, because another row still cites it. Now the caller's row
                       # runs and this file goes, which is the `Commands.java` reading
                       # (*a file can outlive every sentence that put it here*) with its
                       # complement — a file leaves when its **last** citing sentence does,
                       # whatever is still true about the class.
                       #
                       # And what is still true is a lot: `ij1/z_axis_profiler.py` names
                       # `ZAxisProfiler.java:265` in a live `NotTranscribed` on this commit.
                       # It is invisible to this set because it is raised from inside a row
                       # the queue counts as running, so this is a count of *refusing rows'
                       # ij1 files* and not of files the port has unpaid debts in.

                       # **Forty-eight as of
                       # [#452](https://github.com/aseeber/PyFiji/issues/452)**, whose one row
                       # adds one, the refusing class's own — the `ThreadLister` convention, and
                       # the file is spelled rather than bare because the sentence's first
                       # citation is the `extends` at `:18` and a bare number there would point
                       # a reader at a declaration with no statement in it.
                       #
                       # **`PlugInDialog.java` still does not join**, and the sentences that
                       # name it without a number now come from four ij1 classes over six
                       # labels (`Channels`, `ColorPicker`, `ContrastAdjuster`'s three, and
                       # this one). #451's paragraph above gives the rule — there is no line of
                       # `PlugInDialog` in this port to send anyone to — and what this arrival
                       # adds is that the rule has now survived a row whose sentence names the
                       # superclass **twice**, once for the `extends` and once for the
                       # `super("Threshold")` its constructor calls.
                       # ~~`"ThresholdAdjuster.java"`~~ **left with its row at
                       # [#555](https://github.com/aseeber/PyFiji/issues/555)**, and it is the
                       # fourth file to leave this set — the three before it went with
                       # `RoiManager.java` and `SyncWindows.java` at #537/#547 and
                       # `ContrastAdjuster.java` at #554, all four for the same reason: the
                       # refusing class's own file, so the file leaves exactly when its last
                       # row does. **None of the four was ever re-pointed**, which is #406's
                       # six priced edits still being paid at zero.
                       #
                       # And the paragraph below holds unchanged: `PlugInDialog.java` never
                       # joined, so the entry that named it twice has gone without that rule
                       # ever being tested from the other side.
                       # **Fifty-two as of
                       # [#369](https://github.com/aseeber/PyFiji/issues/369) — and the entry
                       # above says forty-eight against a live fifty, so this running total
                       # had drifted by two before this row touched it.** Read it off
                       # `len(sources)`, never off these comments: the assertion is on the
                       # *set*, so a landing can add a file and leave every number in this
                       # block wrong with the test still green. That is `CLAUDE.md`'s
                       # tool-count caution recurring in a test, and the honest correction is
                       # to say so rather than to quietly re-base the figure.
                       #
                       # This row adds **two** — the `About ImageJ...` shape (#315) and
                       # the `Plot Z-axis Profile` shape (#409), one file for where the click
                       # stops and one for what it stops on. What is new is *which* of the two
                       # is the absent class's. `About ImageJ...` cites `TextRoi.java` for a
                       # measurement taken in somebody else's class that PyFiji partly builds;
                       # this sentence cites `HistogramWindow.java:44` for a **public static
                       # field declaration** in a class PyFiji has no line of at all.
                       #
                       # By #288's `ImageRoi.java` rule that should not have a number — *"a
                       # sentence citing `ImageRoi.java:27` would be sending a reader to a
                       # constructor nobody here has read"* — and this one has one anyway,
                       # for the reason #327's `ResultsTable.java` entry gives from the other
                       # direction: **a line is owed when the reader has something to compare
                       # it to.** `:44` declares `nBins`, and `ij1/histogram.py` holds that
                       # field, because `Histogram.java:85` and `:143` are its only reader and
                       # its only writer in the tree. So the reader sent to `:44` can put a
                       # declaration beside the Python that carries it, which is exactly what
                       # `ImageRoi.java:27` had nothing on this side to offer. The rule is
                       # unchanged; the new case is a class PyFiji has none of that still owes
                       # a line, because one field of it lives here.
                       #
                       # ~~`Histogram.java`~~ **left with
                       # [#569](https://github.com/aseeber/PyFiji/issues/569)**: it was cited
                       # three times — `:85`, `:143` and `run:80` — by the one sentence this
                       # queue had for `Analyze ▸ Histogram`, and that row runs.
                       #
                       # **`HistogramPlot.java` arrived on the same commit and no new row
                       # refuses**, which is a direction this set has been moved in once
                       # before (#388's `WindowManager.java`, a corrected sentence) and never
                       # for this reason: `Distribution...`'s sentence was rewritten to name
                       # the class #569 **built**. What that row waits on is no longer *a
                       # window* but `HistogramWindow`'s own duplicate of
                       # `HistogramPlot.java:113-342`, so the refusal got strictly smaller
                       # and this set got one file bigger. A citation can therefore arrive
                       # because something was *finished*, not because something was found
                       # missing — and the queue's own count (49, unchanged by this file)
                       # can see neither half.
                       #
                       # ~~`HistogramWindow.java`~~ and ~~`HistogramPlot.java`~~ **both left
                       # with [#598](https://github.com/aseeber/PyFiji/issues/598)**,
                       # together with `Distribution.java` above — the one sentence that
                       # cited all three is gone and the row runs. **So the paragraph above
                       # has its answer**: a citation that arrived *because something was
                       # finished* left twenty-nine tickets later because the rest of it
                       # was, and the set moved by three on one `MENU_GAPS` deletion. The
                       # #288 `ImageRoi.java` rule it tested — *a line is owed when the
                       # reader has something to compare it to* — held for the whole of
                       # that span and is now moot for these two, because every line they
                       # pointed at is transcribed.
                       # **[#500](https://github.com/aseeber/PyFiji/issues/500)'s two**, and they are the
                       # two halves of one method: `DirectoryChooser.java` for the `else`
                       # arm of `IJ.getDirectory` and `JavaProperties.java` for the dump
                       # that enumerates `System.getProperties()`. Four labels left the
                       # queue and three re-filed; only these two brought a file.
                       #
                       # **`IJ.java` did not leave, and that is the entry worth reading.**
                       # It arrived with #158 for `SimpleCommands`' three `getDirectory`
                       # rows, and all three of those rows run now — but `Measure...` cites
                       # `IJ.java:1904-1910` for the `else` arm and `File > Save`, `Revert`
                       # and `Quit` cite it for their own lines, so the file stays in this
                       # set with none of its original rows behind it. A file can outlive
                       # every sentence that put it here, which no earlier entry has said:
                       # #352's `FFT.java` and #499's `ColorPicker.java` both left because
                       # the *one* sentence citing them went, and the rule those entries
                       # state — a class can leave while keeping a row in the queue — has
                       # its converse here.
                       #
                       # `DirectoryChooser.java` is `ImportDialog.java`'s shape: a sentence
                       # citing the file its *arm* stops in, where the refusing class
                       # (`ij.plugin.BatchMeasure`, 32 lines) is spelled bare as
                       # `BatchMeasure.run:12`. `JavaProperties.java` is the `ThreadLister`
                       # convention — the refusing class is the sentence's own subject —
                       # and it is the first file in this set cited for a method that is
                       # **private and has one caller**, which is why a bare `:181-189`
                       # would have sent a reader looking for a row's statement and found a
                       # helper instead.
                       # ~~`"DirectoryChooser.java"`~~ **left with
                       # [#561](https://github.com/aseeber/PyFiji/issues/561)**, and it is
                       # the shortest-lived member this set has had — in at #500, out at
                       # #561, cited by exactly one sentence for its whole life. It leaves
                       # by `Clipboard.java`'s route (#527): the sentence was deleted
                       # outright because its label joined `MENU_ROWS`.
                       #
                       # **The entry two paragraphs up is what this tests.** `IJ.java` was
                       # pinned as a file that *outlived every sentence that put it here*,
                       # and the live example given was `Measure...` citing
                       # `IJ.java:1904-1910` for the `else` arm. That sentence is gone too
                       # and `IJ.java` **still stays**, now on `File > Save`, `Revert` and
                       # `Quit` alone — so the converse holds a second time and on a
                       # smaller margin, which is the only way that entry could have been
                       # checked without waiting for a file to leave.
                       #
                       # ~~`"JavaProperties.java"`~~ **left with
                       # [#648](https://github.com/aseeber/PyFiji/issues/648)**, by
                       # `Clipboard.java`'s route (#527) — the sentence was deleted outright
                       # because its label joined `MENU_ROWS` — and it takes the entry above
                       # with it, since the sentence citing `:181-189` was the `ThreadLister`
                       # convention's one example here of **a private method with one
                       # caller**. That reading does not survive the file: the surviving
                       # members are all cited for a statement a row executes, and nothing
                       # left in this set points at a helper.
                       #
                       # **And this is the first departure where the cited lines are still
                       # unbuilt.** `:181-189` is `doFullDump` and PyFiji's counterpart is
                       # not a transcription of it — `system_properties.properties()`
                       # enumerates a different table under a different heading, which is
                       # R1. Every earlier departure (#352's, #598's, #636's, #637's) left
                       # because the lines the sentence pointed at were transcribed. This
                       # one leaves because the *row* stopped needing them, which is the
                       # same rule — a file leaves when the last sentence citing it goes —
                       # reached by a route this set has not recorded before.
                       # **[#545](https://github.com/aseeber/PyFiji/issues/545)'s two, and
                       # they arrive on a commit that *pays* a mechanism** — which no pair in
                       # this set has done before. Every arrival here has come from a new
                       # refusal; these two come from an old one being rewritten because its
                       # stated obstacle was built.
                       #
                       # `GenericDialog.TEXT_AREAS_ABSENT` used to claim a missing peer and a
                       # missing cell kind. #545 measured both, so the sentence had to say
                       # what is left instead, and what is left is that building
                       # `addTextAreas` would free **no row** — because both labels on it ask
                       # for `addPanel` two statements later. Saying that is citing
                       # `Calibrator.java:100` and `Convolver.java:83`, which is a refusal
                       # naming where the *next* obstacle is rather than where this one is.
                       #
                       # So this set has a fourth way of gaining a file, and it is the
                       # inverse of the #352 route that removes them: a row's sentence got
                       # **longer** because the mechanism in front of it was paid. Both
                       # classes were already transcribed under their own refusals; what is
                       # new is that `generic_dialog`'s sentence now points at them.
                       # **And both left with
                       # [#562](https://github.com/aseeber/PyFiji/issues/562)**, which built
                       # `addTextAreas` *and* the `addPanel` their citation pointed at — so
                       # the fourth route in and the route out are the same clause read two
                       # tickets apart. #545's rewrite lengthened a sentence to say *the
                       # next obstacle is in those two files*, and the next ticket to touch
                       # the name paid the next obstacle too, which is what deletes the
                       # sentence rather than lengthening it again. A file that enters this
                       # set because a refusal grew to name where the row goes **next** is a
                       # file one ticket from leaving it.
                       # **A third arrives for a different reason**, and it is the one of
                       # #545's three that is not a rewrite: `rank_filters`' refusal re-filed
                       # from `GenericDialog.addSlider` onto `ImagePlus.getRawStatistics`,
                       # and the new sentence has to say where that method is
                       # (`ImagePlus.java:1111-1117`) because what makes the refusal
                       # readable is that it is **six lines over parts the port already
                       # has** -- `setRoi`, `resetRoi` and one `getStatistics` call. A
                       # citation whose job is to show how small the gap is, which is a use
                       # this set has not recorded before.
                       #
                       # ~~`ImagePlus.java`~~ **left again with
                       # [#556](https://github.com/aseeber/PyFiji/issues/556)**, eleven
                       # tickets after it arrived and for the second time in this set's
                       # history -- #526 took it out on `Flatten`'s sentence and #545 put
                       # it back on `Remove Outliers...`'. **So a citation whose job is to
                       # show how small the gap is has a measured half-life now, and it is
                       # short**: the use #545 recorded is, by construction, the use a file
                       # gets when a row is about to run, because a sentence that can say
                       # *six lines over parts the port already has* is a sentence that
                       # prices its own retirement. This set gains those citations and
                       # loses them faster than any other kind.
                       #
                       # **`Selection.java` NEARLY ARRIVED with
                       # [#612](https://github.com/aseeber/PyFiji/issues/612) and the
                       # near-miss is worth a line**, because it is a shape this set has
                       # never had. That ticket's first landing re-pointed `Display LUTs`
                       # onto `ij.plugin.Selection("all")` and cited
                       # `Selection.java:40-44`, which would have been the first file here
                       # put in by a **menu command** rather than by a call: nothing in
                       # `ij.plugin.SimpleCommands` names `ij.plugin.Selection`, and the
                       # only thing joining them is a string inside a macro the jar ships.
                       #
                       # It did not arrive, because the arm turned out to be three
                       # statements and the ticket built it instead — so the row runs and
                       # there is no sentence. The entry stays as a record of the rule it
                       # would have broken: every member of this set is cited by a
                       # sentence pointing at a **call**, and a refusal that pointed at a
                       # command string would be the first that no walk of ij1's call
                       # graph could have found.
                       ]), sources


# ---------------------------------------------------------------------------
# The argument, against the measured menu — #158
# ---------------------------------------------------------------------------

#: The two rows the install deliberately retargets, and the only two entries PyFiji's vendored
#: command table is *expected* to disagree with the measured inventory on.
#:
#: `MenuRefresher.overrideCommands` points both at `sc.fiji.compat` classes, which is recorded in
#: `executer.register_menu_rows`' docstring and is why PyFiji holds ij1's own value: the vendored
#: table is what a launch with no install builds. Named here rather than tolerated as a count, so
#: a third retarget is a finding instead of a number going up.
RETARGETED_BY_THE_INSTALL = {
    "Compile and Run...": ("ij.plugin.Compiler", "sc.fiji.compat.Compile_and_Run"),
    "Memory & Threads...": ("ij.plugin.Memory", "sc.fiji.compat.Memory"),
}


def test_pyfijis_command_table_is_the_measured_menus_entry_for_entry():
    """Every entry PyFiji builds, against `command-inventory.tsv`'s own — 416 of them.

    **This is the check that was missing, and one entry was wrong the whole time.**
    `Help ▸ Dev. Resources...` was registered on `https://wsr.imagej.net/developer/index.html`
    where ij1 builds `IJ.URL2+"/developer/index.html"` (`Menus.java:245`) and `IJ.URL2` is
    `http://imagej.net/ij` (`IJ.java:48`) — and `ij1/ij.py` had the constant right all along.
    Nothing was red because the row was **unbuilt**: no code read its argument, and the label,
    the path and the class were all correct, so every existing assertion passed.

    That is the general shape and it is why this test is per **entry** rather than per count:
    #156's rule for a row that leaves the JVM is that *the argument is the whole of the
    observable*, and an argument nothing reads is an argument nothing checks. Four of these rows
    are exactly that kind ([#158](https://github.com/aseeber/PyFiji/issues/158)), and 412 others
    got the check for free.

    Tier 1 — the vendored floor, no install — so `RETARGETED_BY_THE_INSTALL` is the expected
    disagreement rather than a skip.
    """
    measured = {}
    for row in cs.leaves():
        if row["entry"]:
            measured.setdefault(row["label"], set()).add(row["entry"])
    table = menus.get_commands()
    assert len(table) == 416, "the vendored table's own size, off `IJ_Props.txt` plus the source"

    disagree, absent = {}, []
    for label, entry in sorted(table.items()):
        if label not in measured:
            absent.append(label)
            continue
        if measured[label] != {entry}:
            disagree[label] = (entry, sorted(measured[label]))
    # `Lena (68K)` and `Bridge (174K)` are `Menus.java:275-277`'s two commands with no row at all
    # — ij1 keeps them in the table so a macro can still name them — so the inventory has no
    # leaf for either. `add_menu_bar`'s docstring is where that is recorded.
    assert absent == ["Bridge (174K)", "Lena (68K)"], absent
    assert {l: (ours, theirs[0]) for l, (ours, theirs) in disagree.items()} == \
        RETARGETED_BY_THE_INSTALL, "an entry PyFiji builds that Fiji's own menu does not carry"


# ---------------------------------------------------------------------------
# 8. the whole population an install can add under an `ij.` class — tier 3
# ---------------------------------------------------------------------------
#: ADR 0017 §6's third tier, same constant and spelling as `tests/test_menus.py`'s.
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")

#: The `ij.` entries this install adds to the command table that the vendored floor has not
#: got, and the whole of what `MENU_ANY_ARGUMENT` could ever be asked to answer:
#: five `File ▸ Open Samples` rows and `Plugins ▸ Bio-Formats ▸ Help`
#: ([#181](https://github.com/aseeber/PyFiji/issues/181)).
#:
#: **A count with a reader, which is why it is here and not in prose.** The rule #181 added is
#: a special case on purpose, and the argument for that is this number being six — so a jar
#: that grows a seventh has to be looked at rather than absorbed. `docs/wayfinder/
#: the-install-only-row.md` §6 is the reasoning; this is the ratchet under it.
INSTALL_ONLY_IJ1_ROWS = 6


def test_the_install_adds_six_ij1_rows_and_every_one_of_them_is_answered():
    """Tier 3: the population the fourth declaration serves, bounded rather than described.

    Two readings of the table in one process, which is what `menus.reset_menu_bar()` plus a
    `prefs` reset buys — the same pair `conftest.py` runs after every test, used deliberately
    here. Skips and says why with no install (`tools/fixture.py`'s rule).

    The assertion is not the count alone. Every one of the six must be answered by a **named**
    mechanism — `executer.FIJI_SAMPLE_ROWS` or `ANY_ARGUMENT` — so a seventh row arriving is a
    red test naming the row, and not a number that moved.
    """
    from pyfiji.ij1 import prefs

    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6 needs the running "
                    f"Fiji this project is measured against")
    try:
        # **Both sides read a loaded `prefs`, and that is not a formality.** `IJ_Prefs.txt`
        # carries user-installed hotkeys, which ij1 puts in the command table as
        # `ij.plugin.Hotkeys` rows — three of them on this machine. A `bare` read taken with
        # no prefs at all counts those three as the install's doing, which is a difference in
        # the wrong variable and is how this test first read nine.
        prefs.reset()
        prefs.load()
        menus.reset_menu_bar()
        bare = dict(menus.get_commands())
        menus.reset_menu_bar()
        prefs.reset()
        prefs.set_home_dir(str(FIJI_APP))
        prefs.load()
        with_install = dict(menus.get_commands())
    finally:
        prefs.reset()
        menus.reset_menu_bar()
    only = {label: entry for label, entry in with_install.items()
            if label not in bare and entry.startswith("ij.")}
    assert len(only) == INSTALL_ONLY_IJ1_ROWS, sorted(only)
    unanswered = [label for label, entry in only.items()
                  if label not in executer.FIJI_SAMPLE_ROWS
                  and executer.split_entry(entry)[0] not in executer.ANY_ARGUMENT]
    assert unanswered == [], (
        f"{unanswered} name an ij1 class and nothing answers them: either the class's module "
        f"declares MENU_ANY_ARGUMENT, or the row joins FIJI_SAMPLE_ROWS, or it refuses by name")
    # And the split of the six is the one the ruling rests on: five are a per-row judgement
    # about which arm to take, one is a class answering any argument.
    assert sum(1 for label in only if label in executer.FIJI_SAMPLE_ROWS) == 5
