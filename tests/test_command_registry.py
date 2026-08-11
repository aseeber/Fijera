"""The registry is built by a walk, and these are the properties that used to be visible.

[#143](https://github.com/aseeber/PyFiji/issues/143) replaced `executer._register_builtins`'
23 inline `register(...)` calls and its fifteen-line sorted import block with a walk over
`pyfiji.ij1` that reads three module-level names — `executer.ROW_DECLARATIONS`. The reason was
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
import types

import numpy as np
import pytest

from pyfiji.ij1 import executer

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
# 2. the two ways a declaration can be wrong
# ---------------------------------------------------------------------------
def test_menu_rows_without_a_menu_command_raises():
    """The silent failure the walk would otherwise have: rows discovered, none registered.

    A stub module rather than a real one, because the property is about *any* module and there
    is no misdeclared module in the tree to point at — which is the point.
    """
    stub = types.SimpleNamespace(__name__="pyfiji.ij1.stub",
                                 MENU_ROWS={"Stub...": ""})
    with pytest.raises(executer.MisdeclaredRows, match="MENU_ROWS and no MENU_COMMAND"):
        executer._register_module(stub, {})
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
    executer._register_module(first, claimed)
    with pytest.raises(executer.MisdeclaredRows,
                       match=r"pyfiji\.ij1\.second and pyfiji\.ij1\.first"):
        executer._register_module(second, claimed)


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
            executer._register_module(both, {})
    finally:
        executer.MECHANISM_GAPS.clear()
        executer.MECHANISM_GAPS.update(gaps)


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
    assert declared, "the four rows whose arm is built and whose mechanism is not"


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
    """
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    refusing = [(m.__name__, label) for m in _multi_label_modules()
                for label in m.MENU_ROWS if label not in m.BUILT_LABELS]
    assert len(refusing) == 11, f"the per-arm backlog moved: {sorted(refusing)}"
    for name, label in refusing:
        imp = ImagePlus.from_array("s", np.zeros((3, 8, 8), np.uint8))
        WindowManager.set_current_image(imp)
        with pytest.raises(NotTranscribed):
            executer.run(label)
        del name
