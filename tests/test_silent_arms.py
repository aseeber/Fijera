"""`tools/silent_arms.py` -- the oracle for CONTEXT.md's hundred-and-thirteenth caution.

EVERY FIXTURE SPELLS ITS MARKER AT RUN TIME AND NEVER IN THIS FILE'S SOURCE.

`silent_arms.CORPUS` is `src/pyfiji`, so this module is outside the sweep's corpus today and
none of these fixtures can be read as a live claim. That is a fact about the corpus and not a
property of the file, and the corpus is one edit away from being wider -- which is exactly how
`prose_pins` (#241) and `range_citations` (#235) each shipped green and went red on the commit
that landed their test module. So the spelling is deferred through `mark()` below, the idiom
`tests/test_prose_pins.py` established, and the property wanted is that this file **cannot** be
its own hit even if somebody points `tracked()` at the whole tree tomorrow.

Excluding the file from the corpus would be the other fix and it is the wrong one:
`redaction_sweep`'s single forbidden exemption is exempting the sweep from the sweep, because
it stops reading the file nobody else checks.
"""
from __future__ import annotations

import ast
import copy
import functools
import importlib
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

sa = importlib.import_module("silent_arms")

# The per-source scanners (`prose_spans`, `live_calls`, `live_defs`) are memoised inside the
# tool itself on the source text, and each returns a fresh copy, so no test needs a wrapper here.


def _what_an_audit_reads() -> tuple[str, tuple]:
    """The content of every constant and the identity of every helper `audit()` reads.

    Mutable containers (`GATED`, `RULED`, `COLLIDING_ITEMS`) are keyed on their content, so an
    in-place edit misses the cache; callables, paths and patterns are keyed on identity, so a
    swapped helper does too. The strong refs travel beside the key so CPython cannot hand a freed
    object's address to a later swap and alias the entry.
    """
    parts: list = []
    refs: list = []
    for name, v in sorted(vars(sa).items()):
        if name == "audit":
            continue
        if isinstance(v, (dict, list, set, frozenset)):
            items = v.items() if isinstance(v, dict) else v
            parts.append((name, repr(sorted(items, key=repr))))
        elif isinstance(v, (int, str, tuple, pathlib.Path)):
            parts.append((name, repr(v)))
        elif callable(v) or hasattr(v, "pattern"):
            parts.append((name, id(v)))
            refs.append(v)
    return repr(parts), tuple(refs)


def _memoised(real, seen: dict):
    """`real()` over the live corpus, answered on a repeat from a deep copy of the first answer.

    Any call that passes `pairs` goes straight to the real function, so every planted corpus
    still runs the real scan. Every hit is a deep copy, so no test can taint another.
    """
    @functools.wraps(real)
    def wrapper(*args, **kwargs):
        if args or kwargs:
            return real(*args, **kwargs)
        key, refs = _what_an_audit_reads()
        if key not in seen:
            seen[key] = (refs, real())
        return copy.deepcopy(seen[key][1])
    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _audit_the_live_tree_once():
    seen: dict = {}
    patch = pytest.MonkeyPatch()
    patch.setattr(sa, "audit", _memoised(sa.audit, seen))
    yield
    patch.undo()
    seen.clear()


# --------------------------------------------------------------------------------------
# The deferred spellings. Nothing below writes either marker as a literal.
# --------------------------------------------------------------------------------------

def mark(kind: str) -> str:
    """The marker, assembled at run time from the tool's own constant."""
    return {"block": sa.BLOCK_MARKER, "inline": sa.INLINE_MARKER}[kind]


def block_doc(items: list[str], heading: str = "") -> str:
    """A module docstring carrying a block heading and the items it governs."""
    head = mark("block") + (heading or "")
    rule = "=" * len(head)
    body = "\n".join(items)
    return f'"""A module.\n\n{head}\n{rule}\n\n{body}\n"""\n'


def inline_doc(sentence: str) -> str:
    return f'"""A module.\n\n{sentence}\n"""\n'


def pairs(src: str, path: str = "src/pyfiji/ij1/fixture.py"):
    return [(path, src)]


# --------------------------------------------------------------------------------------
# The site model
# --------------------------------------------------------------------------------------

def test_ast_facts_matches_direct_scans():
    """The one-pass cache answers what the direct walks answered, and a caller cannot poison it.

    `prose_spans`, `live_calls` and `live_defs` are views of one memoised parse. The expected
    values are worked by hand from the source, so a drift in walk order or sort shows up here
    and not only in the corpus census.
    """
    src = ('"""Module doc."""\n'
           "# a comment\n"
           "# block\n"
           "\n"
           "def f(a, b):\n"
           '    """Doc of f."""\n'
           "    return g(a) + g(b)\n"
           "\n"
           "class K:\n"
           "    def m(self, x):\n"
           "        return f(x, 1).strip()\n"
           "\n"
           "class J:\n"
           "    def f(self, q):\n"
           "        pass\n")
    spans = [(0, 1), (1, 3), (5, 6)]
    calls = {"g": (7, 7), "f": (11,), "strip": (11,)}
    # `J.f` is walked after the top-level `f`, so its one argument wins.
    defs = {"f": 1, "m": 1}
    assert sa.prose_spans(src) == spans
    assert sa.live_calls(src) == calls
    assert sa.live_defs(src) == defs
    # Mutating what came back must not reach the next caller.
    sa.prose_spans(src).clear()
    sa.live_calls(src).clear()
    sa.live_defs(src)["f"] = 99
    assert sa.prose_spans(src) == spans
    assert sa.live_calls(src) == calls
    assert sa.live_defs(src) == defs
    # Sites over the same text are the same on every call.
    doc = (inline_doc("`o.alphaBeta()` (`:122`) is a " + mark("inline") + ".") +
           "def f(o):\n"
           "    return o.gamma_three()\n")
    first = sa.sites(pairs(doc))
    assert len(first) == 1
    assert sa.sites(pairs(doc)) == first


def test_a_block_heading_contributes_its_items_and_not_itself():
    """The unit is the item. #195's first draft recorded the heading and lost every call the
    items named, which is what left the `arity` gate without a specimen."""
    src = block_doc([
        "* **`alphaOne()`** (`:1`) -- one.",
        "* **`betaTwo()`** (`:2`) -- two.",
    ], ", each named rather than dropped")
    found = sa.sites(pairs(src))
    assert [s.marker for s in found] == ["block", "block"]
    assert "alphaOne" in found[0].item and "beta" not in found[0].item
    assert "betaTwo" in found[1].item and "alpha" not in found[1].item


def test_a_heading_is_recognised_by_its_colon_as_well_as_its_underline():
    """`color_processor.py:30` ends its marker line with a colon and has no underline. Reading
    only the underline left its four bullets outside every site."""
    lines = ["A module.", "", mark("block") + ", and each is a branch this row does not reach:",
             "", "* **`alphaOne()`** one.", ""]
    assert sa._is_heading(lines, 2)
    lines2 = ["A module.", "", mark("block"), "===============", "", "* **`alphaOne()`** one."]
    assert sa._is_heading(lines2, 2)


def test_a_marker_that_governs_nothing_is_one_site_and_not_a_heading():
    src = inline_doc("The `alphaOne()` call at `:1` is a " + mark("inline") + " here.")
    found = sa.sites(pairs(src))
    assert len(found) == 1
    assert found[0].marker == "inline"


def test_a_block_whose_body_is_prose_yields_that_paragraph_as_one_item():
    """`opener.py:92` is the specimen -- seven absences in a semicolon-separated paragraph.
    It is ONE site because nothing in the text divides it into more."""
    head = mark("block")
    src = ('"""A module.\n\n' + head + "\n" + "=" * len(head) +
           "\n\nThe other 17 formats; the `alphaOne()` conversion; and `betaTwo()`,\n"
           "whose dialog nothing here wires up.\n\"\"\"\n")
    found = sa.sites(pairs(src))
    assert len(found) == 1
    assert "alphaOne" in found[0].item and "betaTwo" in found[0].item


def test_one_item_reached_from_two_headings_is_one_site():
    src = block_doc(["* **`alphaOne()`** one."], ":") + ""
    twice = src.replace('"""A module.', '"""A module.\n\n' + mark("block") + " and also:")
    found = sa.sites(pairs(twice))
    assert len({(s.path, s.lineno, s.marker) for s in found}) == len(found)


def test_an_item_carrying_both_markers_is_not_counted_twice():
    src = block_doc(["* **`alphaOne()`** is a " + mark("inline") + " here."], ":")
    found = sa.sites(pairs(src))
    assert len(found) == 1


# --------------------------------------------------------------------------------------
# #195's own predicate, and both halves of it
# --------------------------------------------------------------------------------------

def test_the_strict_and_weak_raise_predicates_disagree_and_both_are_derived():
    """A scope holding a refusal down one branch still hands THIS reader the silent arm.
    Reporting only the weak number would read as though those sites were covered."""
    body = ast.parse(
        "def f(x):\n"
        "    if x:\n"
        "        raise ValueError('no')\n"
        "    return 1\n").body[0]
    assert sa._reaches_raise(body) is True
    assert sa._always_raises(body.body) is False

    both = ast.parse(
        "def f(x):\n"
        "    if x:\n"
        "        raise ValueError('a')\n"
        "    else:\n"
        "        raise ValueError('b')\n").body[0]
    assert sa._always_raises(both.body) is True


def test_a_nested_scope_is_not_its_parents_refusal():
    node = ast.parse(
        "def outer():\n"
        "    def inner():\n"
        "        raise ValueError('no')\n"
        "    return inner\n").body[0]
    assert sa._reaches_raise(node) is False


def test_the_live_tree_has_no_site_where_every_path_raises():
    """#195's headline: the ticket's proposed discriminator partitions the population into
    itself and the empty set. If this ever fails, the finding has changed and the caution's
    two artefacts have met."""
    a = sa.audit()
    assert a["arms"]["refusing"] == []
    assert len(a["arms"]["reachable"]) > 0, "the weak half must still have specimens"


# --------------------------------------------------------------------------------------
# The four gates. Each is planted so that ONLY it rejects the candidate.
# --------------------------------------------------------------------------------------

def _one(src: str):
    a = sa.audit(pairs(src))
    assert len(a["stale"]) == 1, [c.gate for c in a["stale"]]
    return a["stale"][0]


def test_bounded_rejects_a_call_the_marker_is_not_about():
    """`plugin_filter_runner.py:579` -- a four-line window swept up a call three lines above
    that the marker is not about. The window was bounded on the wrong axis."""
    src = ('"""A module.\n\n'
           "The `betaTwo()` carry is a " + mark("inline") + ".\n\n"
           "The `alphaOne()` branch is worth naming for its own reasons.\n"
           '"""\n'
           "def f(o):\n"
           "    return o.alpha_one()\n")
    c = _one(src)
    assert c.gate == "bounded"
    assert c.call == "alphaOne"


def test_corrected_rejects_a_call_inside_a_struck_span_that_cites_a_ticket():
    """The gate #195 found by running the tool over its own correction."""
    src = ('"""A module.\n\n'
           "~~*\"`alphaOne()` is a " + mark("inline") + "\"*~~ -- it is not, #167 built it.\n"
           '"""\n'
           "def f(o):\n"
           "    return o.alpha_one()\n")
    c = _one(src)
    assert c.gate == "corrected"


def test_a_strike_without_a_ticket_is_a_deletion_and_does_not_excuse_the_claim():
    """A struck sentence naming no ticket is somebody removing words, not correcting a
    reading. `claim_audit.CORRECTED` wants the same two marks together."""
    src = ('"""A module.\n\n'
           "~~*\"`alphaOne()` is a " + mark("inline") + "\"*~~ -- it is not.\n"
           '"""\n'
           "def f(o):\n"
           "    return o.alpha_one()\n")
    assert _one(src).gate == ""


def test_subject_rejects_a_call_that_is_only_the_items_reason():
    """`plugin_filter_runner.py:138`'s lead is *"Escape polling"* and its body says the reads
    ARE transcribed. The bolded lead is the claim; the rest is why."""
    src = (block_doc(["* **Escape polling.** `alphaOne()` is read at `:161`.\n"
                      "  The reads are transcribed."], ":") +
           "def f(o):\n"
           "    return o.alpha_one()\n")
    c = _one(src)
    assert c.gate == "subject"


def test_subject_does_not_fire_when_the_call_IS_the_bolded_lead():
    src = (block_doc(["* **`alphaOne()`** (`:1`) -- the thing itself."], ":") +
           "def f(o):\n"
           "    return o.alpha_one()\n")
    assert _one(src).gate == ""


def test_subject_does_not_fire_on_an_item_with_no_bolded_lead():
    """An item that names its subject without bolding it must not become unfalsifiable."""
    src = (block_doc(["* `alphaOne()` (`:1`), which nothing here calls."], ":") +
           "def f(o):\n"
           "    return o.alpha_one()\n")
    assert _one(src).gate == ""


def test_arity_rejects_an_overload_python_cannot_wear():
    """`polygon_filler.py:94`'s five-argument `setPolygon` against a live three-argument one.
    The gate has NO live specimen -- `subject` reaches that site first -- so this fixture is
    its whole positive control, which `ARITY_NEAR_MISSES` says out loud."""
    src = (block_doc(["* **`alphaBeta(a, b, c, d, e)`** (`:1`) -- the float arm."], ":") +
           "def alpha_beta(x, y, z):\n"
           "    return x\n"
           "def f():\n"
           "    return alpha_beta(1, 2, 3)\n")
    c = _one(src)
    assert c.gate == "arity"
    assert c.args == 5


def test_arity_does_not_fire_when_the_arities_agree():
    src = (block_doc(["* **`alphaBeta(a, b, c)`** (`:1`) -- the arm."], ":") +
           "def alpha_beta(x, y, z):\n"
           "    return x\n"
           "def f():\n"
           "    return alpha_beta(1, 2, 3)\n")
    assert _one(src).gate == ""


def test_self_is_dropped_before_the_arities_are_compared():
    src = (block_doc(["* **`alphaBeta(a, b)`** (`:1`) -- the arm."], ":") +
           "class K:\n"
           "    def alpha_beta(self, x, y):\n"
           "        return x\n"
           "def f(k):\n"
           "    return k.alpha_beta(1, 2)\n")
    assert _one(src).gate == ""


def test_a_call_with_no_arguments_counts_zero_rather_than_one():
    assert sa._args_in("") == 0
    assert sa._args_in("a") == 1
    assert sa._args_in("a, b") == 2
    assert sa._args_in("f(a, b), c") == 2, "a nested comma is not a separator"


def test_the_gate_order_is_bounded_then_corrected_then_subject_then_arity():
    """A candidate eligible for two gates is attributed to the earlier one, so `GATED`'s
    census partitions the raw candidates rather than double-counting them."""
    a = sa.audit()
    assert sum(a["gated"].values()) + len(a["live"]) == len(a["stale"])


# --------------------------------------------------------------------------------------
# The defect the tool exists to print
# --------------------------------------------------------------------------------------

def test_a_named_absence_whose_call_the_module_makes_live_is_reported():
    """`maximum_finder.py:565`, the defect #195 was built on: #167 built
    `reset_binary_threshold` and the docstring went on calling it absent for a whole ticket."""
    src = (inline_doc("`o.alphaBeta()` (`:122`) is a " + mark("inline") + "; the flag is read "
                      "off the wrapper instead.") +
           "def f(o):\n"
           "    return o.alpha_beta()\n")
    a = sa.audit(pairs(src))
    assert len(a["live"]) == 1
    out = sa.findings(a, debt={}, gated={}, exposed=len(a["exposure"]["undeclared"]), floor=0)
    assert any(f.startswith("stale:") for f in out)


def test_the_absence_the_module_does_not_call_is_silent():
    src = (inline_doc("`o.alphaBeta()` (`:122`) is a " + mark("inline") + ".") +
           "def f(o):\n"
           "    return o.gamma_three()\n")
    assert sa.audit(pairs(src))["stale"] == []


def test_the_live_tree_reports_no_stale_absence_outside_the_two_ruled_readings():
    a = sa.audit()
    assert sorted({c.site.path for c in a["live"]}) == sorted(sa.RULED)


def test_maximum_finder_no_longer_calls_a_built_method_absent():
    """The fix, asserted where it lives rather than only through the sweep."""
    text = open(ROOT / "src" / "pyfiji" / "ij1" / "maximum_finder.py",
                   encoding="utf-8").read()
    where = text.index("`ip.resetBinaryThreshold()`")
    around = text[max(where - 300, 0):where + 700]
    assert "~~" in around, "the old sentence must be struck rather than deleted"
    assert "issues/195" in around, "the correction must name the ticket that took it"
    assert "reset_binary_threshold()" in text, "the call is still made"


# --------------------------------------------------------------------------------------
# Every clause, planted so that only it fires
# --------------------------------------------------------------------------------------

def _clean(**kw):
    """A findings() call over the real tree with every injectable pin at its true value."""
    a = sa.audit()
    base = dict(a=a, floor=sa.POPULATION_FLOOR, debt=sa.RULED, gated=sa.GATED,
                exposed=len(a["exposure"]["undeclared"]),
                colliding=sa.COLLIDING_ITEMS)
    base.update(kw)
    return sa.findings(**base)


def test_the_real_tree_fires_nothing_but_the_note():
    hard = [f for f in _clean() if not f.startswith("NOTE")]
    assert hard == [], hard


def test_clause_stale_fires():
    src = (inline_doc("`o.alphaBeta()` is a " + mark("inline") + ".") +
           "def f(o):\n    return o.alpha_beta()\n")
    a = sa.audit(pairs(src))
    out = sa.findings(a, floor=0, debt={}, gated={},
                      exposed=len(a["exposure"]["undeclared"]))
    assert any(f.startswith("stale:") for f in out)


def test_clause_debt_grew_fires():
    src = (inline_doc("`o.alphaBeta()` is a " + mark("inline") + ".") +
           "def f(o):\n    return o.alpha_beta()\n")
    a = sa.audit(pairs(src))
    out = sa.findings(a, floor=0,
                      debt={"src/pyfiji/ij1/fixture.py": (0, "planted")},
                      gated={},
                      exposed=len(a["exposure"]["undeclared"]))
    assert any(f.startswith("debt grew:") for f in out)


def test_clause_debt_paid_fires():
    out = _clean(debt=dict(sa.RULED, **{"src/pyfiji/ij1/nothing.py": (1, "planted")}))
    assert any(f.startswith("debt paid:") for f in out)


def test_clause_gate_fires():
    out = _clean(gated=dict(sa.GATED, subject=sa.GATED["subject"] + 1))
    assert any(f.startswith("gate:") for f in out)


def test_clause_refuses_fires():
    src = (inline_doc("x") +
           "def f(o):\n"
           '    """`o.alphaBeta()` is a ' + mark("inline") + '."""\n'
           "    raise ValueError('no')\n")
    a = sa.audit(pairs(src))
    assert len(a["arms"]["refusing"]) == 1
    out = sa.findings(a, floor=0, debt={}, gated={},
                      exposed=len(a["exposure"]["undeclared"]))
    assert any(f.startswith("refuses:") for f in out)


def test_clause_domain_fires():
    src = block_doc(["* **`alphaOne()`** one."], ":")
    a = sa.audit([("src/pyfiji/ui/fixture.py", src)])
    out = sa.findings(a, floor=0, debt={}, gated={},
                      exposed=len(a["exposure"]["undeclared"]))
    assert any(f.startswith("domain:") for f in out)


def test_clause_domain_is_silent_inside_the_domain():
    src = block_doc(["* **`alphaOne()`** one."], ":")
    a = sa.audit([("src/pyfiji/ij1/fixture.py", src)])
    assert a["arms"]["outside_domain"] == []


def test_clause_collide_fires_in_both_directions():
    assert any(f.startswith("collide:") for f in _clean(colliding={}))
    assert any(f.startswith("collide:") for f in
               _clean(colliding=dict(sa.COLLIDING_ITEMS, **{"src/pyfiji/ij1/wand.py": 2})))


def test_the_colliding_pin_is_derived_and_still_has_its_specimen():
    """A pin on a residue is only worth having while something is still walking into it.
    `ij1/__init__.py`'s column-aligned index is a third list form beside the bullet and the
    sentence, and it is named rather than built because the error runs the safe way."""
    got = sa.collide()
    assert got == sa.COLLIDING_ITEMS, got
    assert sum(got.values()) > 0, "the pin has no specimen and asserts nothing"


def test_a_collision_is_two_sites_and_not_one():
    """Precision lost, not coverage: both claims are still counted."""
    a = sa.audit()
    colliding = sum(a["arms"]["colliding"].values())
    assert colliding < len(a["sites"])
    inits = [s for s in a["sites"] if s.path == "src/pyfiji/ij1/__init__.py"]
    assert len(inits) >= sa.COLLIDING_ITEMS["src/pyfiji/ij1/__init__.py"]
    assert len({s.lineno for s in inits}) == len(inits), "each is its own line"


def test_clause_exposed_fires():
    assert any(f.startswith("exposed:") for f in _clean(exposed=sa.ROW_EXPOSURE + 1))


def test_clause_population_fires():
    assert any(f.startswith("population:") for f in _clean(floor=10_000))


def test_clause_note_is_always_appended_and_stays_out_of_the_exit_code():
    """Deleting the NOTE must be visible. It is the count `measuring.md` asks of a sweep that
    asserts an absence -- here, that no site was read for whether its arm sentence is TRUE."""
    out = _clean()
    notes = [f for f in out if f.startswith("NOTE")]
    assert len(notes) == 1
    assert "read none of them" in notes[0]
    assert sa.main(["--check"]) == 0


# --------------------------------------------------------------------------------------
# The pins, re-derived rather than restated
# --------------------------------------------------------------------------------------

def test_every_pin_matches_what_the_shipped_derivation_says():
    a = sa.audit()
    assert dict(a["gated"]) == {k: v for k, v in sa.GATED.items() if v}
    assert len(a["exposure"]["undeclared"]) == sa.ROW_EXPOSURE
    assert len(a["sites"]) >= sa.POPULATION_FLOOR


def test_the_population_floor_sits_above_either_marker_alone():
    """So the clause fires on losing HALF the population, not only on losing nearly all."""
    a = sa.audit()
    by = a["arms"]["by_marker"]
    assert sa.POPULATION_FLOOR > max(by.values())
    assert sa.POPULATION_FLOOR < len(a["sites"])


def test_the_arity_near_misses_still_exist_and_are_still_taken_by_the_earlier_gate():
    """A named near miss is what stands in for the specimen `arity` has not got. If an item's
    bolded lead ever changes, this gate becomes live and the pin must move.

    **Two of them as of [#426](https://github.com/aseeber/PyFiji/issues/426), and the reason
    is that one was not enough.** The single citation was `polygon_filler.py:94`, the bullet
    calling the float arm of `buildEdgeTable` absent, and that ticket built the arm — so the
    bullet went, the candidate went, and this test failed because the *tree got better*. A
    reader's aid pinned to one site dies the first time somebody improves that site, which is
    the one kind of edit it should survive.

    Both are asserted all the way down: the site still produces a candidate, `subject` still
    takes it, and the live function's arity really does differ from the spelled one — so
    `arity` would be the gate if `subject` were not there, which is the whole claim the pin
    at zero rests on.

    **The gate stopped being at zero with
    [#612](https://github.com/aseeber/PyFiji/issues/612)** and these two near misses stay,
    which is the arrangement the entry above was written against without expecting it.
    That ticket gave `arity` its first live specimens in 400 tickets — a four-argument
    `drawString` and a processor-level `setRoi`, each named absent beside a built
    three-argument namesake the same ticket wrote — so the clause this test protects is no
    longer resting on a pin at zero at all. The near misses are still asserted all the way
    down because what they document is different: that the gate sits *behind* `subject`,
    and therefore that a pin on `arity` alone could never have told the two apart.

    **A third specimen with [#636](https://github.com/aseeber/PyFiji/issues/636), and it is
    a different KIND from #612's two.** Those two are *the port built one overload of a Java
    method and not the other*. This one is a **cross-class name collision**:
    `text_roi.draw_text`'s account of `Roi.nonScalable` names ij1's two writers of it, and
    one is the macro `setFont(..., "nonscaled")` at `Functions.java:7148-7149` — four
    arguments in ij1, spelled with two in the sentence — while the module writing the
    sentence happens to define `set_font`, which is `TextRoi.setFont` and takes four. Same
    camel name, same module, two unrelated ij1 classes. The gate rejects it and is right:
    the method it names is refused where it lives, in `ij1/functions.py`.

    What that adds to the two near misses below is a population boundary neither of them
    shows. They document that `arity` sits *behind* `subject`; this one documents that
    `arity`'s population is **wider than a transcription landing** — a pure prose edit, in a
    file that built nothing of the colliding name, can enter it.
    """
    assert len(sa.ARITY_NEAR_MISSES) == 2
    stale = sa.audit()["stale"]
    for near in sa.ARITY_NEAR_MISSES:
        path, lineno = near.rsplit(":", 1)
        hit = [c for c in stale
               if c.site.path == path and c.site.lineno == int(lineno)]
        assert hit, f"{near} no longer produces a candidate"
        assert hit[0].gate == "subject", near
        defs = _def_arities(path)
        assert hit[0].snake in defs, near
        assert defs[hit[0].snake] != hit[0].args, (
            f"{near} spells the same arity the live def takes, so `arity` would not have "
            f"caught it either and it is no longer a near miss")
    # Batch 33 (`B33-4`) retired `text_roi.draw_text`'s `Functions.setFont(..., "nonscaled")`
    # cross-class collision, moving `GATED["arity"]` from 3 to 2.
    # Batch 34 (`B34-3`) retired `Functions.drawString`'s 4-arg absence bullet, moving
    # `GATED["arity"]` from 2 to 1.
    assert sa.GATED["arity"] == 1


def _def_arities(path):
    """`name -> positional-plus-keyword-only count` for every `def` in one file.

    The same count `silent_arms`' own gate compares against, spelled here rather than
    imported so the test can fail when the tool's idea of an arity drifts from Python's.
    """
    import ast
    import pathlib

    root = pathlib.Path(__file__).resolve().parent.parent
    tree = ast.parse(open(root / path, encoding="utf-8").read())
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.setdefault(node.name, len(node.args.args) + len(node.args.kwonlyargs))
    return out


def test_every_ruled_entry_still_produces_the_candidate_it_excuses():
    """#226's rule. `stale` rests at zero, so the pin is vacuous unless the derivation must
    still PRODUCE these for the debt to balance."""
    live = {c.site.path for c in sa.audit()["live"]}
    for path, (want, why) in sa.RULED.items():
        assert path in live, f"{path} stopped producing a candidate; the join may have broken"
        assert want == 1 and "#195" in why


# --------------------------------------------------------------------------------------
# The corpus, and the self-sweep property
# --------------------------------------------------------------------------------------

def test_the_corpus_is_derived_from_git_rather_than_listed():
    files = sa.tracked()
    assert len(files) > 80
    assert all(f.startswith(sa.CORPUS) and f.endswith(".py") for f in files)


def test_neither_marker_is_spelled_in_this_file_or_in_the_tools_source():
    """The property is that neither file CAN be its own hit, which is stronger than being
    outside today's corpus. `prose_pins` and `range_citations` each shipped green and went red
    on the commit that landed their test module."""
    for rel in ("tests/test_silent_arms.py", "tools/silent_arms.py"):
        text = open(ROOT / rel, encoding="utf-8").read()
        assert sa.BLOCK_MARKER not in text, f"{rel} spells the block marker literally"
        assert sa.INLINE_MARKER not in text, f"{rel} spells the inline marker literally"


#: Measured, not assumed. `tools/` holds ZERO block markers; `tests/` holds four over these two
#: files, which quote the ij1 convention in their own prose. They are named rather than counted
#: because the corpus boundary is load-bearing: `silent_arms.CORPUS` is `src/pyfiji`, and if it
#: ever widened these two would be read as live claims about modules that do not exist. That is
#: the same trap `prose_pins` and `range_citations` each walked into, arriving early enough to
#: be a pin instead of a red run.
MARKER_OUTSIDE_THE_DOMAIN = (
    "tests/test_file_field.py",
    "tests/test_plugin_filter_runner.py",
)


def test_the_marker_outside_the_corpus_is_pinned_by_name_rather_than_assumed_absent():
    out = subprocess.run(["git", "ls-files", "tools", "tests"], cwd=str(ROOT),
                         capture_output=True, text=True, check=True).stdout.split()
    hits = []
    for rel in out:
        if not rel.endswith(".py"):
            continue
        try:
            text = open(ROOT / rel, encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        if sa.BLOCK_MARKER in text:
            hits.append(rel.replace("\\", "/"))
    assert sorted(hits) == sorted(MARKER_OUTSIDE_THE_DOMAIN), hits
    assert not [h for h in hits if h.startswith("tools/")], \
        "a tool writing the marker would be read the day the corpus widens"
    assert "tests/test_silent_arms.py" not in hits


# --------------------------------------------------------------------------------------
# The CLI
# --------------------------------------------------------------------------------------

@pytest.mark.parametrize("flag", ["--sites", "--rows"])
def test_each_lens_runs_and_prints(flag, capsys):
    assert sa.main([flag]) == 0
    assert capsys.readouterr().out.strip()


def test_the_bare_run_reports_and_exits_zero(capsys):
    assert sa.main([]) == 0
    out = capsys.readouterr().out
    assert "upper bound" in out
    assert "stale candidates" in out
