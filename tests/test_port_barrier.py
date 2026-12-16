"""The barrier over PyFiji's own call graph, held to the three things it claims (#193).

`tools/port_barrier.py` answers *"has PyFiji built this ij1 method **and everything it needs**"*.
[#193](https://github.com/aseeber/PyFiji/issues/193) exists because
[#166](https://github.com/aseeber/PyFiji/issues/166)'s `sealed` reading asked the weaker question —
`claim_audit.transcribes`, which answers for one `def` — and so sealed on `FileSaver.saveAsTiff`,
whose Python side still refuses one call down.

THREE TIERS, AND THE THIRD IS THE ONE THE TICKET TURNS ON
=========================================================
1. **The graph resolves what it says it resolves**, planted per rule: a `self.method`, a call
   through an imported module, an inherited method, a name the package never defines (an external
   leaf), a name it defines many times (the widening), and a `getattr` (the counted third answer).
   Each fired on a planted package, so a rule that stopped working could not pass by being
   subsumed by another.
2. **The refusal predicate is wider than its owner's and agrees with it where they overlap.**
   `claim_audit.refusing_functions` is the owner of what a refusal looks like; this tool needs a
   refusal *inside a branch* too, and the restatement is held to the original module by module.
3. **The third answer is counted rather than silent.** A dispatch the walk cannot follow must not
   read as a barrier — that is the same defect #193 fixed one level up, and a tool that fixed it
   for ij1 while committing it for Python would have learned nothing.
"""
from __future__ import annotations

import contextlib
import functools
import io
import pathlib
import sys
import textwrap

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import claim_audit as ca
import port_barrier as pb


def _memoised_per_graph(real):
    """`real(g)`, answered once per `Graph` object and handed back as a fresh list each time.

    `transcribed_methods` is a verdict walk for every method the port has transcribed -- about
    four minutes over the real tree -- and every `findings()` and `check()` that is not handed
    its `found` derives it again from the same `graph()`. Keyed on the graph itself, with the
    graph held beside its answer so the key cannot be reused by another object: a planted
    `Graph` is a different key and gets its own real walk.
    """
    seen: dict[int, tuple[pb.Graph, list]] = {}

    @functools.wraps(real)
    def wrapper(g=None):
        graph = pb.graph() if g is None else g
        if id(graph) not in seen:
            seen[id(graph)] = (graph, real(graph))
        return list(seen[id(graph)][1])
    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _walk_the_real_graph_once():
    """One loose and one strict `Graph` for the module, and one walk of each.

    `pb.graph` normalises `bool(strict)` before its `lru_cache(maxsize=2)`, so `graph()` and
    `graph(False)` share one slot; `pb.graph.__wrapped__` stays the uncached builder. This fixture
    still pins one object per mode for the module, keyed on the mode alone, so a planted
    `cache_clear` elsewhere cannot make a test rebuild and re-walk the real tree; `Graph` is only
    read here.
    """
    patch = pytest.MonkeyPatch()
    one_per_mode = functools.lru_cache(maxsize=None)(pb.graph.__wrapped__)
    patch.setattr(pb, "graph", lambda strict=False: one_per_mode(bool(strict)))
    patch.setattr(pb, "transcribed_methods", _memoised_per_graph(pb.transcribed_methods))
    yield
    patch.undo()


def _plant(tmp_path: pathlib.Path, **modules: str) -> pb.Graph:
    """A package of planted modules, as `name="source"`, and a `Graph` over it."""
    root = tmp_path / "pyfiji"
    root.mkdir(parents=True, exist_ok=True)
    for name, body in modules.items():
        (root / f"{name}.py").write_text(textwrap.dedent(body), encoding="utf-8")
    return pb.Graph(root)


def _verdict(graph: pb.Graph, module: str, qualname: str) -> str:
    return graph.verdict((f"{module}.py", qualname))


def _tags(found: list[str]) -> set[str]:
    return {line.split(":", 1)[0] for line in found}


# ------------------------------------------------- 1. the graph resolves what it says it resolves

def test_a_refusal_behind_a_self_call_denies_the_barrier(tmp_path):
    """The shape of the whole ticket, planted: `save_as_tiff` -> `get_path` -> refuse.

    `save_as_tiff` is a real transcription. `get_path` is a `def` that is an address. So the
    method is built and the boundary behind it is not closed, which is the case the old boundary
    called sealed.
    """
    g = _plant(tmp_path, file_saver='''
        class FileSaver:
            def save_as_tiff(self, path=None):
                if path is None:
                    path = self.get_path("TIFF")
                return self.encode(path)

            def get_path(self, kind):
                raise NotTranscribed("needs ij.io.SaveDialog")

            def encode(self, path):
                return True
    ''')
    assert _verdict(g, "file_saver", "FileSaver.save_as_tiff") == "refuses"
    assert _verdict(g, "file_saver", "FileSaver.encode") == "built"


def _reference_walk(g: pb.Graph, node: tuple[str, str]) -> tuple[str, tuple[tuple[str, str], ...]]:
    """The walk as it was before the edges were precomputed: `resolve` on every edge, every time."""
    if node not in g.funcs:
        return "unresolved", ()
    order = {node: 0}
    queue = [node]
    opaque = False
    refusals = [(0, node)] if g.funcs[node].refuses else []
    while queue:
        here = queue.pop(0)
        for bucket, payload in g.funcs[here].calls:
            landed, targets = g.resolve(bucket, payload)
            if landed in ("dynamic", "unresolved"):
                opaque = True
            for target in targets:
                if target in order or target not in g.funcs:
                    continue
                order[target] = order[here] + 1
                if g.funcs[target].refuses:
                    refusals.append((order[target], target))
                queue.append(target)
    if refusals:
        return "refuses", tuple(n for _d, n in sorted(refusals))
    return ("unresolved" if opaque else "built"), ()


@pytest.mark.parametrize("strict", [False, True])
def test_the_precomputed_walk_matches_an_uncached_resolve_walk_node_for_node(tmp_path, strict):
    """Diamonds, a cycle back to the start, two refusals tied at one depth, a by-name widening,
    a `getattr` (opaque), an imported call and a call to a name nothing defines -- on a planted
    package, in both modes. The walk must agree with the reference on the verdict AND on the
    refusing nodes in order, which is what a denied barrier cites."""
    root = tmp_path / "pyfiji"
    root.mkdir()
    (root / "a.py").write_text(textwrap.dedent('''
        class A:
            def start(self):
                self.left()
                self.right()
                self.cyc()

            def left(self):
                self.sink_z()
                self.sink_b()

            def right(self):
                self.sink_b()
                self.sink_z()

            def sink_z(self):
                raise NotTranscribed("needs z")

            def sink_b(self):
                raise NotTranscribed("needs b")

            def cyc(self):
                self.start()

            def dyn(self):
                return getattr(self, "n")()

            def widen(self):
                self.helper()

            def ghost(self):
                return nowhere_defined()

            def clean(self):
                return self.ghost()

        class B:
            def helper(self):
                return 1

        class C:
            def helper(self):
                return 2

        def top():
            raise NotTranscribed("needs top")
    '''), encoding="utf-8")
    (root / "b.py").write_text(textwrap.dedent('''
        from pyfiji import a

        def go():
            a.top()

        def calm():
            return a.A.clean(None)
    '''), encoding="utf-8")
    g = pb.Graph(root, strict=strict)

    verdicts = set()
    for node in g.funcs:
        got = g.walk(node)
        assert got == _reference_walk(g, node), node
        verdicts.add(got[0])
    assert g.walk(("nope.py", "missing")) == ("unresolved", ())
    assert verdicts >= {"refuses", "built", "unresolved"}
    tied = g.walk(("a.py", "A.start"))
    assert tied[1] == (("a.py", "A.sink_b"), ("a.py", "A.sink_z"))   # tie broken by node, not id
    assert g.walk(("a.py", "A.cyc"))[1] == tied[1]                    # the cycle is not recounted
    assert g.walk(("a.py", "A.dyn"))[0] == "unresolved"
    assert g.walk(("b.py", "go"))[1] == (("a.py", "top"),)
    # `by-name` is a widening in the loose graph and an opacity in the strict one
    assert g.walk(("a.py", "A.widen"))[0] == ("unresolved" if strict else "built")


def test_graph_spellings_share_one_cached_loose_graph():
    """`graph()`, `graph(False)` and `graph(strict=False)` are ONE object, and `__wrapped__`
    stays the uncached builder; otherwise `--check` builds and walks the whole tree twice."""
    import importlib.util

    # a private copy of the module, because the autouse fixture has replaced `pb.graph`
    spec = importlib.util.spec_from_file_location("_port_barrier_copy", pb.__file__)
    fresh = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = fresh
    try:
        spec.loader.exec_module(fresh)
        built: list[bool] = []

        class _Probe:
            def __init__(self, strict=False):
                built.append(strict)

        fresh.Graph = _Probe
        loose = fresh.graph()
        assert fresh.graph(False) is loose and fresh.graph(strict=False) is loose
        assert built == [False]
        strict = fresh.graph(True)
        assert fresh.graph(strict=True) is strict and strict is not loose
        assert fresh.graph() is loose                  # two slots: neither evicts the other
        assert built == [False, True]
        uncached = fresh.graph.__wrapped__
        assert not hasattr(uncached, "cache_info")
        assert uncached() is not uncached()
        fresh.graph.cache_clear()
        assert fresh.graph() is not loose
    finally:
        del sys.modules[spec.name]


def test_a_refusal_on_a_branch_is_a_refusal_which_is_where_the_owner_stops(tmp_path):
    """The predicate this tool needs and `refusing_functions` does not have.

    `_refuse_fft` is a real transcription of a real ij1 branch that raises for one input. Its
    whole body is not a refusal, so the owner's predicate does not see it — and a walk that
    could not see it would seal on the method that calls it.
    """
    g = _plant(tmp_path, subject='''
        class Subject:
            def run(self):
                self.maybe(1)

            def maybe(self, n):
                if n > 0:
                    raise NotTranscribed("needs ij.process.FHT")
                return n
    ''')
    assert not g.funcs[("subject.py", "Subject.maybe")].whole_body
    assert g.funcs[("subject.py", "Subject.maybe")].refuses
    assert _verdict(g, "subject", "Subject.run") == "refuses"


def test_a_call_through_an_imported_module_is_followed(tmp_path):
    """Cross-module, which is the direction `macro_fork.arg_reach` cannot go one tool over."""
    g = _plant(
        tmp_path,
        caller='''
            from pyfiji import helper

            class Caller:
                def run(self):
                    return helper.assist()
        ''',
        helper='''
            def assist():
                raise NotTranscribed("needs a modal message box")
        ''')
    assert _verdict(g, "caller", "Caller.run") == "refuses"


def test_an_inherited_method_is_found_on_the_base_class(tmp_path):
    """`self.method` where the class does not declare it and a base in the module does.

    The same completion `mechanism_reach`'s `ENTRY_FALLBACK` exists for, on the Python side: eight
    `ij.plugin.frame.*` classes do their whole job in an inherited entry, and missing an edge
    *source* narrows, which is the direction that hides a gate.
    """
    g = _plant(tmp_path, subject='''
        class Base:
            def shared(self):
                raise NotTranscribed("needs a non-image top-level window")

        class Child(Base):
            def run(self):
                return self.shared()
    ''')
    assert _verdict(g, "subject", "Child.run") == "refuses"


def test_a_name_the_package_never_defines_is_an_external_leaf_and_not_a_dispatch(tmp_path):
    """`.append`, `.astype`, `.setFont` — stdlib, numpy and Qt cannot raise a refusal.

    This is the larger of the two rules that finish an unresolvable receiver, and getting it wrong
    in the safe direction would still be wrong: every method in the package would read
    `unresolved` and the barrier would never grant, which is a constant dressed as an answer.
    """
    g = _plant(tmp_path, subject='''
        class Subject:
            def run(self):
                out = []
                out.append(self.value.astype("uint8"))
                return "-".join(out)
    ''')
    assert _verdict(g, "subject", "Subject.run") == "built"


def test_a_name_the_package_does_define_resolves_to_every_definition_of_it(tmp_path):
    """The widening, asserted in the direction that matters: it can deny, never grant.

    `thing.finish()` has an unknowable receiver. Two classes declare `finish` and one of them
    refuses, so the barrier is denied — deliberately, because admitting it would seal a boundary
    that may not be closed. `--strict` prices the same call as `unresolved` instead, and either
    way it is not a barrier.
    """
    source = '''
        class Alpha:
            def run(self, thing):
                return thing.finish()

        class Clean:
            def finish(self):
                return True

        class Dirty:
            def finish(self):
                raise NotTranscribed("needs ij.macro.Interpreter")
    '''
    assert _verdict(_plant(tmp_path, subject=source), "subject", "Alpha.run") == "refuses"
    strict = pb.Graph(tmp_path / "pyfiji", strict=True)
    assert _verdict(strict, "subject", "Alpha.run") == "unresolved"


def test_a_dynamic_dispatch_is_the_counted_third_answer_and_never_a_barrier(tmp_path):
    """`getattr(obj, name)()` and `TABLE[key]()` — the two shapes the real tree holds.

    The whole reason this tool has three answers. A dispatch the walk cannot follow is not a
    barrier and is not a refusal either, and folding it into the first is precisely the defect
    #193 fixed in `mechanism_reach`: a filter in the walk becoming a silence in the output.
    """
    g = _plant(tmp_path, writer='''
        RAYS = {}

        class Writer:
            def by_getattr(self, method):
                return getattr(self.saver, method)()

            def by_table(self, key):
                return RAYS[key]()
    ''')
    assert _verdict(g, "writer", "Writer.by_getattr") == "unresolved"
    assert _verdict(g, "writer", "Writer.by_table") == "unresolved"


def test_a_refusal_beats_an_unfollowable_dispatch_because_it_is_the_definite_answer(tmp_path):
    """Both behind one method. `refuses` says the port is incomplete; `unresolved` says only that
    this walk cannot tell, so the first is the one worth reporting."""
    g = _plant(tmp_path, subject='''
        class Subject:
            def run(self, name):
                getattr(self.thing, name)()
                return self.refuse()

            def refuse(self):
                raise NotTranscribed("needs a displayed ResultsTable")
    ''')
    assert _verdict(g, "subject", "Subject.run") == "refuses"


def test_the_walk_reports_every_refusal_behind_a_method_and_not_just_the_first(tmp_path):
    """Two refusals at the same depth, which is `file_saver.save_as_tiff`'s real shape.

    It reaches FHT and `SaveDialog` one call down apiece. A walk that returned whichever the call
    order put first would name one and read as though it were the only one — #150's *"a class
    over-counts the arm"* one level up.
    """
    g = _plant(tmp_path, subject='''
        class Subject:
            def run(self):
                self.first()
                self.second()

            def first(self):
                raise NotTranscribed("needs ij.io.SaveDialog")

            def second(self):
                raise NotTranscribed("needs ij.process.FHT")
    ''')
    verdict, refusals = g.walk(("subject.py", "Subject.run"))
    assert verdict == "refuses"
    assert {q for _m, q in refusals} == {"Subject.first", "Subject.second"}


# ------------------------------------- 2. the refusal predicate, held to its owner and to itself

def test_the_whole_body_predicate_agrees_with_claim_audit_module_by_module():
    """A proxy is worth keeping only while something checks it.

    This tool restates `claim_audit.refusing_functions`' predicate because it needs the answer per
    qualname and that function answers per module in bare names. A restatement nothing compares is
    a second source of truth, which is the drift `join_keys` says the same thing about for its copy
    of `STRUCTURAL`.
    """
    g = pb.graph()
    for module in sorted({fn.module for fn in g.funcs.values()}):
        mine = {fn.qualname.rpartition(".")[2] for fn in g.funcs.values()
                if fn.module == module and fn.whole_body}
        assert mine <= ca.refusing_functions(module), module


def test_the_refusal_predicate_is_strictly_wider_than_its_owners():
    """And it has to be, or it would seal on `file_saver.save_as_tiff` like the old boundary did.

    An inequality rather than a count, so the port landing a module moves it without a re-pin.
    """
    g = pb.graph()
    refusing = [f for f in g.funcs.values() if f.refuses]
    on_a_branch = [f for f in refusing if not f.whole_body]
    assert on_a_branch, "no refusal sits on a branch, so this tool's own predicate is unnecessary"
    assert len(on_a_branch) < len(refusing), "every refusal is on a branch, which would mean the " \
                                            "whole-body shape has gone from the tree"


def test_the_witness_this_ticket_exists_for_is_denied_its_barrier_for_the_refusal_reason():
    """The witness must be `refuses` — not `unresolved`, which would be right by luck.

    An `unresolved` here would deny the barrier and keep `mechanism_reach.SEALED_KEEPS`'
    witness, so that tool would go green while the reason had gone. The verdict is asserted.

    **The second assertion is gone and its absence is the finding.** It read
    *"`ij.io.SaveDialog` is among the mechanisms behind it"*, and that worked because
    `file_saver.get_path` raised a sentence with the name spelled in it. The ten format arms
    do not: they call `_refuse_format`, which assembles its sentence from `_OTHER_FORMATS` at
    run time, and `_refusal_raises` reads **literals out of the `raise`** — so a mechanism
    named by an interpolation is invisible to this reading by construction, and its own
    docstring says as much.

    ~~*"So `mechanisms_behind` answers `IJ.getDirectory's unbuilt arms` for every one of the
    ten"*~~ — it answered **`ij.io.DirectoryChooser`** by the time that sentence was last
    true, and as of [#561](https://github.com/aseeber/PyFiji/issues/561) it answers
    **nothing at all**.

    **The blindness went from partial to total and the cause is a literal disappearing.** The
    one mechanism this reading could see behind the witness was spelled in
    `ij.get_directory`'s `else`-arm `raise`, as a plain string; #561 built that arm, and the
    refusals now reachable from `FileSaver.saveAsRaw` are of exactly the two kinds
    `_refusal_raises` cannot read — **seam** refusals, which name an installer
    (`ui/save_dialog.install`, `ui/directory_chooser.install`) and no mechanism, and
    **interpolated** ones, where `DirectoryChooser._get_directory_using_file_dialog` reads
    out as the literal `"PyFiji has no  yet"` with its constant gone.

    So the witness still denies the barrier — `barrier()` is asserted and is what
    `mechanism_reach.SEALED_KEEPS` depends on — and the *second* reading had nothing to say
    about why. That was pinned as an empty set rather than dropped, for the reason the
    paragraph above gives: a reading that is blind in a known way is worth pinning as blind,
    and it was blind for two separable reasons instead of one. Either fix would move it:
    give the ten format arms their own `raise` (the consolidation
    [#449](https://github.com/aseeber/PyFiji/issues/449) made on purpose), or spell
    `MAC_FILE_DIALOG_ABSENT` inside its `raise` instead of behind an f-string.

    **IT MOVED, AND NEITHER FIX IS WHAT MOVED IT.**
    [#604](https://github.com/aseeber/PyFiji/issues/604) built fifteen macro built-ins into
    `ij1/functions.py` and this set went from empty to **seven**. The two blindnesses the
    paragraph above names are both still there, untouched; what changed is the *reachable
    set*, through `Graph._by_name`. Six of the fifteen new names already existed in this
    package — `get_directory`, `show_progress`, `split`, `open_as_string`, `show_status`,
    `parse_int` — and `_by_name` answers **every** definition of a loose attribute name, so
    a call `FileSaver.saveAsRaw` already made now also lands on `Functions.get_directory`,
    and from there on `Functions.do_run`, `ij1/executer.py`, and the refusal sentence of
    every menu row in the tree. Proved rather than argued: dropping the fifteen new defs out
    of `by_name` and changing nothing else returns this set to empty, exactly.

    So the seven below are **not** mechanisms behind `saveAsRaw` in any sense a reader would
    mean. They are the macro language's, reached by a name collision, and the fact that the
    set is no longer empty is the opposite of progress: the reading has stopped being blind
    and started being wrong, and this is the pin that says which. `port_barrier --strict` is
    the mode that refuses `_by_name` and returns the narrow answer; the docstring on
    `MODULES` carries the same finding from the barrier census's side, where it flipped 25
    verdicts on the same commit for the same reason.

    Pinned as the seven rather than loosened to *non-empty*, because the next landing that
    widens or narrows a name collision should have to come here and say so.

    **SEVEN -> SIX WITH [#613](https://github.com/aseeber/PyFiji/issues/613), AND IT IS THE
    FIRST TIME THIS SET HAS SHRUNK BY A MECHANISM BEING PAID.** `IJ.selectWindow` leaves
    because `Window ▸ Put Behind [tab]` runs, so the entry is retired from
    `command_survey.MECHANISM_NAMES` and there is no longer a refusal naming it anywhere for
    the walk to reach.

    The paragraph above still holds and this is its control. The set is not shrinking back
    towards the empty reading the two blindnesses produced — the collision through
    `Graph._by_name` is untouched and the other six are still the macro language's, reached
    by a name and not by a path from `saveAsRaw`. What left is one *real* retirement, and the
    six that remain are the same wrong answer one entry shorter. A reader checking this pin
    should ask which of the two causes moved it, and the answer here is the honest one for
    the first time.

    **SIX -> FIVE WITH [#620](https://github.com/aseeber/PyFiji/issues/620), THE SECOND
    MECHANISM-PAID SHRINK AND THE SECOND IN SEVEN LANDINGS.** `a modal message box` leaves
    for `IJ.selectWindow`'s exact reason: `File ▸ Open Next` runs, the entry is retired from
    `command_survey.MECHANISM_NAMES`, and no refusal anywhere names it for the walk to
    reach. Two real retirements in a row, and the pair is what the paragraph above asked a
    reader to check — **neither** of the two blindnesses moved either time, so this set is
    now measurably falling for the right reason and measurably not for the wrong one. The
    five that remain are the same wrong answer two entries shorter, and the collision
    through `Graph._by_name` is exactly where #604 left it.

    **FIVE -> FOUR WITH [#622](https://github.com/aseeber/PyFiji/issues/622), A THIRD
    CONSECUTIVE RETIREMENT AND THE FIRST WITH NO ROW RUNNING.**
    `java.awt.Graphics2D's own rasterisation` leaves `command_survey.MECHANISM_NAMES`
    because the label it held re-filed onto `Java2D's antialiased coverage`, not because
    anything it named got clicked — so this set falls for the *third* time in a row for the
    right reason, and for a third distinct version of that reason. The two before it were
    entries paid by a row running; this one is an entry paid by a row being **re-read**
    after the picture behind it was built. A reader auditing the two blindnesses will find
    both exactly where #604 left them: the `Graph._by_name` collision is untouched and the
    four that remain are the same wrong answer three entries shorter.

    Worth one line because it is the pin's own limit showing: this reading cannot tell a
    name that left because its mechanism landed from one that left because its mechanism
    turned out to be another name. Both look like a smaller set here, and the difference is
    only visible in the queue's label count, which did not move.

    **FOUR -> FIVE WITH [#629](https://github.com/aseeber/PyFiji/issues/629), AND IT IS A
    RISE THAT IS NOT A REGRESSION.** `ij.gui.TextRoi.drawText` arrives because that is where
    `Calibration Bar...` re-filed when the coverage #622 was waiting on got measured —
    `roi.draw_roi` now refuses on the subtype `ImageCanvas.java:418-419` forks, where before
    it drew the label's box in silence. So the set grows by a refusal that **stopped a wrong
    answer** rather than by one that was always there, and the three consecutive falls above
    do not become four.

    That is the paragraph above arriving from its other side. It says this reading cannot
    tell a mechanism landing from a mechanism being renamed; this says it also cannot tell a
    *new* refusal from a *moved* one, and #629 is both at once — `Java2D's antialiased
    coverage` left the vocabulary and `ij.gui.TextRoi.drawText` entered it on the same
    commit, with the queue's label count falling by one. Four of the five remain the same
    wrong answer the collision gives.

    **FIVE -> FOUR WITH [#636](https://github.com/aseeber/PyFiji/issues/636)**, and it is
    the rise above undone by the event the rise was waiting for. `ij.gui.TextRoi.drawText`
    goes because `roi.draw_roi`'s subtype arm stopped refusing and started calling
    `text_roi.draw_text` — so this set is back to four after seven issue numbers, and the
    four are the same four the three consecutive falls left it with.

    **The pair of entries above is now a round trip, and that is the finding.** #629 added a
    refusal that stopped a wrong answer; #636 removed it by giving the right one. Neither
    event is a mechanism landing and neither is a mechanism being renamed, which are the two
    things the two paragraphs above say this reading cannot tell apart — so a third pair
    joins them, and the honest summary is that **every motion this set has recorded in seven
    landings has had a different cause and the set itself distinguishes none of them.** Four
    of the four remain the same wrong answer the collision gives, which has not moved since
    #604 either.
    """
    cls, method, want = pb.WITNESS
    assert pb.barrier(cls, method) == want
    behind = pb.mechanisms_behind(cls, method)
    # **ONE OUT AND ONE IN WITH [#612](https://github.com/aseeber/PyFiji/issues/612), AND
    # NEITHER IS AN EDGE MOVING.** `ij.macro.Interpreter` leaves because the *name* was
    # retired — its last label's row runs — and `the JVM's own property table` arrives
    # because `Functions.get_list`'s `"java.properties"` arm is a new refusal on a path
    # this witness already reached. So the set moves by two and the **graph** behind the
    # witness is the same graph: one mechanism stopped existing and one started being
    # named on a method that was already there, which are the two ways this reading moves
    # without an edge changing.
    # **ONE OUT AND ONE IN WITH [#638](https://github.com/aseeber/PyFiji/issues/638), AND
    # IT IS ONE LABEL'S SENTENCE RE-WORDED.** `IJ.setAutoThreshold` leaves because
    # `Benchmark`'s refusal stopped naming it and `a floating paste selection` arrives
    # because the replacement does — the label is the same label, the path is the same path,
    # the edge is the same edge. That is a **third** pair in a row to move this set with no
    # edge changing, after #612's and #636's, and the purest of the three: #612's was a name
    # retiring and a new refusal appearing, #636's was a refusal being removed, and this one
    # is a single sentence being re-written. An eighth cause, and this reading still
    # distinguishes none of them.
    # **ONE OUT AND NONE IN WITH [#642](https://github.com/aseeber/PyFiji/issues/642), AND
    # IT IS THE FIRST DEPARTURE FROM THIS SET CAUSED BY A MECHANISM BEING BUILT.**
    # `a floating paste selection` leaves because `Roi.startPaste`, `updatePaste`,
    # `endPaste`, `abortPaste` and `getPasteMode` are transcribed and the name left
    # `MECHANISM_NAMES`; `ij.measure.ResultsTable.sort` does **not** arrive to replace it,
    # which is the whole content of this move. `Benchmark`'s sentence is the same label's
    # sentence re-worded for the second time in five tickets, and the entry directly above
    # records the first — where the replacement name sat on the same path and so arrived
    # here. This one does not: this witness reaches `ImagePlus.paste`, and
    # `ResultsTable.sort` is cited by a refusal in `ij1/benchmark.py` that nothing on this
    # path calls.
    #
    # So the eighth cause's closing line — *this reading still distinguishes none of them* —
    # gains a ninth beside it that it **does** distinguish, by arithmetic rather than by
    # kind: a re-filing whose successor is off-path moves this set by `-1` where one whose
    # successor is on-path moves it by `0`. The set is smaller for it and says nothing about
    # which of the two happened, which is the same limit read one level up.
    # **ONE OUT AND NONE IN WITH [#648](https://github.com/aseeber/PyFiji/issues/648), AND
    # IT IS THE FIRST DEPARTURE CAUSED BY A MECHANISM BECOMING UNNECESSARY.**
    # `the JVM's own property table` leaves because #646's R1 let `ImageJ Properties` run —
    # nothing was built, `JavaProperties.doFullDump` is still not transcribed and never will
    # be, and the refusal that named it is simply gone.
    #
    # **The edge this witness actually loses is the other one.** The #612 entry above put
    # this name *in* through `Functions.get_list`'s `"java.properties"` arm, which is on
    # this path, and that arm is **built** by the same ruling: R1 says what the macro
    # function returns, so `functions.get_list` hands back `system_properties.properties()`'
    # keys and raises nothing. So the row left the queue and the refusal on this path was
    # deleted, by one ruling, in one commit — the first time this set has lost a name to
    # two independent causes at once.
    #
    # That makes this a **tenth** cause and the ninth's mirror. The ninth distinguished a
    # re-filing whose successor is off-path (`-1`) from one whose successor is on-path
    # (`0`); this is `-1` with no successor anywhere, and the arithmetic cannot tell it from
    # the off-path re-filing. Checked rather than assumed: the first draft of this paragraph
    # said the macro arm was untouched and only its *name* had gone, which would have been a
    # different cause entirely, and reading `ij1/functions.py` is what said otherwise.
    # **TWO -> ONE WITH Batch 5 (2026-11-15, B5-2/B5-3).** `ij.gui.RoiProperties` leaves
    # because `RoiManager.set_properties` and `ij1/roi_properties.py` are transcribed and the
    # refusal naming `ij.gui.RoiProperties` on `saveAsRaw`'s path is gone.
    # **ONE -> ZERO WITH PR #660 (#652).** `a non-image top-level window` leaves when `Threads` runs.
    assert behind == set(), ("the set of mechanisms this reading can see behind the witness has moved — read "
        "the docstring before repinning, and check whether a NAME collision moved it "
        "rather than a refusal")


# ---------------------------------------------- 3. the third answer, counted rather than silent

def test_every_transcribed_method_gets_one_of_the_four_verdicts():
    assert {v for _c, _m, v in pb.transcribed_methods()} <= set(pb.VERDICTS)


def test_the_unresolved_bucket_is_not_empty_on_the_real_tree():
    """An empty third answer means the walk stopped counting, which is the failure to avoid.

    The real tree has dynamic dispatch in it — `writer.py` picks a `FileSaver` method by name.
    If this bucket ever empties, either that is gone or the walk has stopped seeing it, and the
    second is indistinguishable from a silent barrier without this assertion.
    """
    verdicts = [v for _c, _m, v in pb.transcribed_methods()]
    assert "unresolved" in verdicts
    assert "built" in verdicts, "nothing is a barrier at all, so the reading has no content"


def test_the_census_partitions_every_call_and_names_no_bucket_it_did_not_declare():
    tally = pb.census()
    assert set(tally) <= set(pb.BUCKETS)
    assert sum(tally.values()) > 0


def test_strict_moves_the_widening_into_the_third_answer_and_nowhere_else():
    """`--strict` prices the name fallback: the same calls, refused rather than resolved.

    The four structural buckets and the external leaf must not move — if they did, `--strict`
    would be a different walk rather than the same walk with one rule withheld, and the difference
    between the two runs would not be the price of that rule.
    """
    loose, strict = pb.census(), pb.Graph(strict=True)
    tight = {}
    for fn in strict.funcs.values():
        for bucket, payload in fn.calls:
            landed = strict.resolve(bucket, payload)[0]
            tight[landed] = tight.get(landed, 0) + 1
    for bucket in pb.BUCKETS[:5]:
        assert loose.get(bucket, 0) == tight.get(bucket, 0), bucket
    assert loose.get("by-name", 0) == tight.get("unresolved", 0)
    assert "by-name" not in tight


# ---------------------------------------------------------------- the check, clause by clause

def test_check_is_green_and_says_what_it_will_not_assert():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = pb.check()
    text = out.getvalue()
    assert code == 0, text
    assert "NOT checked, and not checkable here: whether reaching a mechanism stops a row" in text


def test_the_witness_clause_fires_alone_when_the_barrier_stops_being_denied(monkeypatch):
    monkeypatch.setattr(pb, "WITNESS", ("FileSaver", "saveAsTiff", "built"))
    found = pb.findings()
    assert _tags(found) == {"witness"}, found


def test_the_population_clauses_fire_alone_and_each_names_its_own_pin(monkeypatch):
    for pin, tag in (("MODULES", "modules"), ("REFUSING_DEFS", "refusing"),
                     ("WHOLE_BODY_REFUSALS", "wholebody-count")):
        monkeypatch.setattr(pb, pin, getattr(pb, pin) + 1)
        found = pb.findings()
        assert _tags(found) == {tag}, (pin, found)
        monkeypatch.undo()


def test_the_real_tree_keeps_every_qt_signal_out_of_the_transcription_layer():
    """The docstring's claim, as an assertion rather than a sentence.

    A `.connect` under `ij1/` would put a dispatch this walk cannot follow directly behind a
    boundary `mechanism_reach` may seal on, and the `unresolved` bucket would grow for a reason
    nothing in that tool could name.
    """
    assert pb.qt_signals_in_transcription(pb.graph()) == []


def test_the_signals_clause_can_be_fired_by_a_signal_in_the_transcription_layer(tmp_path):
    """And the derivation fires when one is planted, which the real tree cannot show.

    A clause nothing can fire is a guaranteed mutation survivor: there is no observation for a
    deletion to change. So the planted case is what makes the green above mean anything.
    """
    g = _plant(tmp_path, window='''
        class Window:
            def wire(self):
                self.button.clicked.connect(self.on_click)

            def on_click(self):
                return True
    ''')
    assert pb.qt_signals_in_transcription(g, layer="window") == ["window.py"]
    assert pb.qt_signals_in_transcription(g, layer="ij1/") == []


# --------------------------------------- every clause, fired: the seven that were survivors
#
# `check_clauses --tool port_barrier` scored 11 clauses, 4 firing and **7 guaranteed mutation
# survivors** on the first run — each fires only on a tree this package does not have. A planted
# `Graph` is such a tree, which is why `findings` takes one. The pins are aligned to the plant in
# `_only`, so the clause under test is the only one that *can* fire.


def _nested(tmp_path: pathlib.Path, **modules: str) -> pb.Graph:
    """Like `_plant`, but the key's `__` becomes a directory: `ij1__window` -> `ij1/window.py`."""
    root = tmp_path / "pyfiji"
    for name, body in modules.items():
        path = root / (name.replace("__", "/") + ".py")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(body), encoding="utf-8")
    return pb.Graph(root)


def _only(monkeypatch, g: pb.Graph, *, owner: bool = True) -> None:
    """Silence every clause a *planted* graph would trip anyway, so one clause is left to test.

    The population pins and the witness are about `src/pyfiji` and a plant is not it, so all four
    would fire on any plant and drown the clause under test. `owner=False` leaves the whole-body
    comparison live for the one test that is about it — a plant is outside `src/pyfiji`, so
    `claim_audit.refusing_functions` credits it nothing and every name disagrees.
    """
    refusing = [f for f in g.funcs.values() if f.refuses]
    monkeypatch.setattr(pb, "MODULES", len(g.modules))
    monkeypatch.setattr(pb, "REFUSING_DEFS", len(refusing))
    monkeypatch.setattr(pb, "WHOLE_BODY_REFUSALS", len([f for f in refusing if f.whole_body]))
    monkeypatch.setattr(pb, "WITNESS", ("Nothing", "atAll", "absent"))
    monkeypatch.setattr(pb, "_classes", lambda: {"Nothing": "nothing.py"})
    if owner:
        whole: dict[str, set[str]] = {}
        for fn in g.funcs.values():
            if fn.whole_body:
                whole.setdefault(fn.module, set()).add(fn.qualname.rpartition(".")[2])
        monkeypatch.setattr(ca, "refusing_functions",
                            lambda module: frozenset(whole.get(module, ())))


def _clean(**extra):
    """A plant that trips none of the remaining clauses on its own.

    One whole-body refusal *and* one on a branch, so `wider:` stays quiet; a `getattr`, so a
    verdict list derived from it holds an `unresolved` and `counted:` stays quiet too.
    """
    return dict(subject='''
        class Subject:
            def refuse(self):
                raise NotTranscribed("needs ij.io.SaveDialog")

            def maybe(self, n):
                if n > 0:
                    raise NotTranscribed("needs ij.process.FHT")
                return n

            def dispatch(self, name):
                return getattr(self.thing, name)()
    ''', **extra)


#: A verdict list that trips neither `vocabulary:` nor `counted:`, for the tests about the others.
QUIET = [("FileSaver", "saveAsTiff", "refuses"), ("Subject", "dispatch", "unresolved")]


def test_the_whole_body_clause_fires_when_this_tools_predicate_outruns_its_owner(tmp_path,
                                                                                monkeypatch):
    """The proxy held to its owner. A planted module is not under `src/pyfiji`, so
    `claim_audit.refusing_functions` credits it nothing and every disagreement is this tool's."""
    g = _plant(tmp_path, **_clean())
    _only(monkeypatch, g, owner=False)
    found = pb.findings(g, found=QUIET)
    assert _tags(found) == {"whole-body"}, found
    assert "refuse" in found[0]


def test_the_wider_clause_fires_when_no_refusal_sits_on_a_branch_any_more(tmp_path, monkeypatch):
    """If every refusal is whole-body, this tool's wider predicate has no reason to exist.

    That would be a real finding rather than a tidy-up: the whole argument for the wider read is
    `file_saver.save_as_tiff`, a transcription that refuses on a branch.
    """
    g = _plant(tmp_path, subject='''
        class Subject:
            def refuse(self):
                raise NotTranscribed("needs ij.io.SaveDialog")
    ''')
    _only(monkeypatch, g)
    found = pb.findings(g, found=QUIET)
    assert _tags(found) == {"wider"}, found


def test_the_signals_clause_fires_on_a_qt_signal_inside_the_transcription_layer(tmp_path,
                                                                               monkeypatch):
    g = _nested(tmp_path, **_clean(ij1__window='''
        class Window:
            def wire(self):
                self.button.clicked.connect(self.on_click)

            def on_click(self):
                return True
    '''))
    _only(monkeypatch, g)
    found = pb.findings(g, found=QUIET)
    assert _tags(found) == {"signals"}, found
    assert "ij1/window.py" in found[0]


def test_the_vocabulary_clause_fires_on_a_verdict_outside_the_four(tmp_path, monkeypatch):
    g = _plant(tmp_path, **_clean())
    _only(monkeypatch, g)
    found = pb.findings(g, found=[*QUIET, ("FileSaver", "saveAsTiff", "probably")])
    assert _tags(found) == {"vocabulary"}, found
    assert "probably" in found[0]


def test_the_counted_clause_fires_when_the_third_answer_empties(tmp_path, monkeypatch):
    """An empty `unresolved` bucket is either a change in the port or a walk that stopped
    counting, and the second is the silent-barrier defect #193 was written to fix."""
    g = _plant(tmp_path, **_clean())
    _only(monkeypatch, g)
    found = pb.findings(g, found=[("FileSaver", "saveAsTiff", "built")])
    assert _tags(found) == {"counted"}, found


def test_the_witness_clause_fires_when_the_class_leaves_the_transcription_index(monkeypatch):
    """`FileSaver` uncredited means the row map #140 leads with has no barrier to be denied."""
    monkeypatch.setattr(pb, "_classes", dict)
    found = [line for line in pb.findings() if line.startswith("witness:")]
    assert found
    assert "no longer credits" in found[0]


# ------------------------------------------- gaps the mutation pass found, closed by these three
#
# #193's pass ran 27 single-edit mutants and five survived. Two were equivalent (identical verdict
# distribution on the real tree, and the reason is recorded in `port_barrier.py` beside each).
# These three are the ones that were detectable and asserted nowhere -- each mutant MOVED the real
# tree's verdicts and no test or clause saw it, which is exactly #157's finding: the proxy scores
# `check()` clauses and a derivation defect is invisible to it.


def test_a_bare_call_to_a_function_imported_from_another_module_is_followed(tmp_path):
    """`from pyfiji.helper import assist` then `assist()` -- the `name:imported` bucket.

    Distinct from `test_a_call_through_an_imported_module_is_followed`, which covers
    `helper.assist()` and lands in `attr:imported`. Turning this bucket into an external leaf moved
    three methods' verdicts on the real tree and every test still passed.
    """
    g = _plant(
        tmp_path,
        caller='''
            from pyfiji.helper import assist

            class Caller:
                def run(self):
                    return assist()
        ''',
        helper='''
            def assist():
                raise NotTranscribed("needs ij.io.SaveDialog")
        ''')
    assert _verdict(g, "caller", "Caller.run") == "refuses"


def test_a_constructor_call_is_followed_into_dunder_init(tmp_path):
    """`Refuser()` is a call to `Refuser.__init__`, and a `ij.plugin.frame.*` does its whole job
    there.

    `mechanism_reach` makes `<init>` a real node for the same reason on the ij1 side -- a
    constructor that is a sink loses every edge out of it. Disabling `_class_init` moved four
    methods from `refuses` to `unresolved` and nothing noticed.
    """
    g = _plant(tmp_path, subject='''
        class Maker:
            def build(self):
                return Refuser().go()

        class Refuser:
            def __init__(self):
                raise NotTranscribed("needs a non-image top-level window")
    ''')
    assert _verdict(g, "subject", "Maker.build") == "refuses"


def test_reverse_bfs_verdict_and_pruned_walk_match_naive_bfs(tmp_path):
    """O(1) reverse-BFS `verdict` and pruned `walk` match an unpruned forward BFS on every node."""
    import collections

    g = _plant(tmp_path, graph='''
        class Demo:
            def clean(self):
                return self.helper()

            def helper(self):
                return 1

            def opaque_entry(self, name):
                self.clean()
                return getattr(self, name)()

            def refuses_and_opaque(self, name):
                self.opaque_entry(name)
                return self.branch_a()

            def branch_a(self):
                self.clean()
                self.ref_b()
                self.ref_a()

            def cycle_to_ref(self):
                return self.cycle_peer()

            def cycle_peer(self):
                if False:
                    return self.cycle_to_ref()
                return self.ref_a()

            def ref_a(self):
                raise NotTranscribed("needs alpha")

            def ref_b(self):
                raise NotTranscribed("needs beta")
    ''')

    def naive_walk(node):
        start = g._node_to_id[node]
        order = {start: 0}
        q = collections.deque([start])
        opaque = False
        refusals = []
        if g._is_refusing[start]:
            refusals.append((0, node))
        while q:
            here = q.popleft()
            if g._has_opaque[here]:
                opaque = True
            depth = order[here] + 1
            for target in g._adj[here]:
                if target in order:
                    continue
                order[target] = depth
                if g._is_refusing[target]:
                    refusals.append((depth, g._id_to_node[target]))
                q.append(target)
        if refusals:
            return "refuses", tuple(n for _d, n in sorted(refusals))
        return ("unresolved" if opaque else "built"), ()

    for node in g.funcs:
        expected_v, expected_refs = naive_walk(node)
        assert g.verdict(node) == expected_v, node
        assert g.walk(node) == (expected_v, expected_refs), node
    assert g.verdict(("missing.py", "Nope")) == "unresolved"
    assert g.walk(("missing.py", "Nope")) == ("unresolved", ())
