"""The citation oracle, held to being a check rather than a scan (#182).

`tools/line_citations.py` is the exception [#152](https://github.com/aseeber/PyFiji/issues/152)
said does not exist: a claim about ij1's source that carries its own oracle, because
`add_plug_in_item(file, "Close", ...)  # :131` names a line and a value in the same statement.

Two halves are tested, and the split is `docs/agents/testing-instruments.md`'s:

* **Every `check()` clause has a test that plants a fault only it catches**, asserting the tag
  rather than the exit code, because a test that asserts a non-zero exit cannot tell one clause
  from another. `tags()` below is the whole of that machinery.
* **The derivation gets its own tests**, because no proxy sees a defect there. Each of these was
  a measured false positive before it was a gate -- the body of a compound statement leaking into
  its header, an implicit concatenation read as two literals, java's char quotes, java's own
  escaping, and an anchor taken from prose thirty lines below the first paragraph. Each cost a
  handful of invented disagreements, and one of them (the anchor) hid a real one.

Each ticket's own deliverable is at the foot: #182's is `menus.py`'s citations, all of them,
agreeing, and [#217](https://github.com/aseeber/PyFiji/issues/217)'s is the same question asked of
the eleven functions it corrected -- through the WEAK oracle, because the strong one reaches a small
minority of what those functions claim, which is the finding that ticket is really about.
"""
from __future__ import annotations

import functools
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import line_citations as lc

REPO = pathlib.Path(__file__).resolve().parent.parent

#: What each debted function is pinned at, read off the module so a test cannot disagree with the
#: ratchet it is exercising -- #180's lesson, and #181 had to fix two tests that had typed one.
#: **Empty since #217**, which paid all eight entries off. That is what `PLANTED` below is for:
#: an empty population makes a clause unfireable at the same moment it makes it uninteresting,
#: and the clause is still the thing standing between a future debt and a silent one.
PINNED = {key: count for key, (count, _) in lc.DRIFT_DEBT.items()}

#: A debt for the three `DRIFT_DEBT` clauses to be fired against, so they stay testable while the
#: real dict is empty. Its keys are real functions with real citations, because `_cite` builds a
#: `Cite` from the key and a key naming nothing would test the clause against a fiction.
PLANTED = {"folder_opener.show_dialog": 4, "url_opener.open_sample": 1}


@pytest.fixture
def planted(monkeypatch):
    """`lc.DRIFT_DEBT` holding `PLANTED`, with a reason per entry as the real dict carries."""
    monkeypatch.setattr(lc, "DRIFT_DEBT",
                        {key: (n, "planted by tests/test_line_citations.py")
                         for key, n in PLANTED.items()})
    return PLANTED


def _frozen(value):
    return tuple(sorted(value)) if isinstance(value, (set, frozenset)) else repr(value)


#: Each derivation over the live tree, and the key its answer is a pure function of. A key of
#: `None` is a call with planted inputs, which goes to the real function and is never remembered.
#: `audit` and `citations` read `src/pyfiji` and the vendored java tree: three of this module's
#: tests ask for the same answer again, and `findings()` and `main()` each re-derive it inside.
_LIVE_DERIVATIONS = {
    "audit": lambda *a, **k: None if a or k else (lc.TREE, lc.SRC),
    "citations": lambda *a, **k: None if a or k else (lc.SRC,),
    "nearest_landing": lambda cite, reach=40: (
        tuple((k, _frozen(v)) for k, v in sorted(vars(cite).items())), reach),
    "landings": lambda *a, **k: _landings_key(*a, **k),
}


def _landings_key(a=None, *rest, **kwargs):
    """Keyed only for the clean audit `real()` holds: a planted audit gets `None` and so the
    real function, because `(lc.TREE, lc.SRC)` says nothing about an audit passed in by hand."""
    if rest or kwargs or not isinstance(a, dict):
        return None
    if real.cache_info().currsize == 0 or a.get("all") is not real()[0]:
        return None
    return (lc.TREE, lc.SRC)


def _copied(val):
    """One level of container copied, which is as deep as any test can reach: the `Cite` and
    `Verdict` objects inside are read by every test and written by none."""
    if isinstance(val, dict):
        return {k: list(v) if isinstance(v, list) else v for k, v in val.items()}
    if isinstance(val, list):
        return list(val)
    return val


def _memoised(real, key):
    """`real`, answering a repeated call from a copy of the first answer.

    Every hit is a fresh container, so no test can taint another by appending to a result, and
    a call whose `key` is `None` is passed straight through.
    """
    seen: dict = {}

    @functools.wraps(real)
    def wrapper(*args, **kwargs):
        k = key(*args, **kwargs)
        if k is None:
            return real(*args, **kwargs)
        if k not in seen:
            seen[k] = real(*args, **kwargs)
        return _copied(seen[k])
    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _derive_the_live_tree_once():
    patch = pytest.MonkeyPatch()
    for name, key in _LIVE_DERIVATIONS.items():
        patch.setattr(lc, name, _memoised(getattr(lc, name), key))
    yield
    patch.undo()


needs_tree = pytest.mark.skipif(not lc.TREE.exists(),
                                reason="the vendored ij1 source tree is the only oracle")


@functools.lru_cache(maxsize=1)
def real() -> tuple:
    """One walk of `src/pyfiji` for the whole module -- six of them was most of its runtime."""
    a = lc.audit()
    return tuple(a[k] for k in sorted(a))


def audit() -> dict:
    return dict(zip(sorted(("all", "checked", "drift", "no_anchor", "no_call", "no_oracle",
                            "no_tree")), real(), strict=False))


def tags(a=None) -> set[str]:
    """Each finding's addressable name: the text before its first colon."""
    return {f.split(":", 1)[0].strip() for f in lc.findings(a)}


def _cite(key: str, anchor: str = "Menus.java", a: int = 1, b: int | None = None) -> lc.Cite:
    module, func = key.split(".", 1)
    return lc.Cite(REPO / "src" / "pyfiji" / "ij1" / f"{module}.py", func, anchor,
                   10, a, b if b is not None else a, ["Close"], {"add_plug_in_item"})


def _audit(drift: dict[str, int], no_tree: list[lc.Cite] | None = None) -> dict:
    """A synthetic audit holding exactly the drift asked for, so one clause can be fired alone."""
    verdicts = [lc.Verdict(_cite(key), [("Close", [130])])
                for key, n in drift.items() for _ in range(n)]
    out = {k: [] for k in ("all", "checked", "no_anchor", "no_call", "no_oracle")}
    out["drift"] = verdicts
    out["no_tree"] = list(no_tree or ())
    out["checked"] = [v.cite for v in verdicts]
    return out


# ----------------------------------------------------------------- the check clauses, one by one

@needs_tree
def test_the_real_tree_fires_nothing_so_every_clause_below_is_the_planted_fault():
    """The baseline. A red baseline makes every planted fault look caught, which is the first
    rule in `docs/agents/testing-instruments.md` and the one that bit #180."""
    assert lc.findings() == []
    assert lc.main(["--check"]) == 0


def test_a_citation_outside_every_debted_function_fires_drift_and_nothing_else(planted):
    assert tags(_audit({**planted, "menus.add_menu_bar": 1})) == {"DRIFT"}


def test_a_debted_function_gaining_one_citation_fires_debt_grew(planted):
    key = "folder_opener.show_dialog"
    assert tags(_audit({**planted, key: planted[key] + 1})) == {"DEBT GREW"}


def test_a_debted_function_losing_one_fires_debt_paid_because_an_unread_pin_is_not_a_debt(planted):
    key = "folder_opener.show_dialog"
    assert planted[key] > 1, "this test needs a debt that can fall without reaching zero"
    assert tags(_audit({**planted, key: planted[key] - 1})) == {"DEBT PAID"}


def test_a_debted_function_that_agrees_entirely_fires_dead_debt_entry_rather_than_passing(planted):
    key = "url_opener.open_sample"
    assert tags(_audit({k: v for k, v in planted.items() if k != key})) == {"DEAD DEBT ENTRY"}


def test_no_function_is_both_corrected_and_debted():
    """#217's second criterion, stated so that it survives the next debt rather than forbidding
    one. A function corrected **in full** cannot still owe a pin: if one appears in both, either
    the correction was partial -- the half-converted state this debt exists to prevent -- or the
    pin was not paid in the same commit. `PINNED` stays read off the module rather than typed,
    which is what keeps this an assertion about the tool and not about this file."""
    assert set(lc.CORRECTED) & set(lc.DRIFT_DEBT) == set()
    assert set(PLANTED) <= set(lc.CORRECTED), "plant against functions somebody has judged"


def test_an_anchor_the_tree_has_not_got_fires_unknown_anchor():
    """The direction that matters: a bare citation against a file nobody can open is
    unfalsifiable, which is the condition this tool exists to end rather than to inherit."""
    ghost = _cite("menus.add_menu_bar", anchor="Menoos.java")
    assert tags(_audit(PINNED, no_tree=[ghost])) == {"UNKNOWN ANCHOR"}


def test_without_the_tree_the_only_finding_is_a_note_and_the_check_still_passes(monkeypatch):
    """The unfireable clause, fired. Without the tree there is no oracle, so refusing loudly
    would make the instrument red in every clone -- it says so instead, and `--check` exits 0."""
    monkeypatch.setattr(lc, "TREE", REPO / "build" / "no-such-tree")
    # `lc._java` is keyed by file name alone, so one left over from the live-tree test above would
    # answer for the tree that is not there and send `audit()` through every verdict again (~14 s).
    # Empty, it has no tree to read: every citation is `no_tree`, which is the state under test.
    monkeypatch.setattr(lc, "_java", {})
    assert tags() == {"NOTE"}
    assert lc.findings()[0].startswith("NOTE:")
    assert lc.main(["--check"]) == 0


# --------------------------------------------------------------------------------- the derivation

def spelled(text: str) -> str:
    """A `<Class>.java` citation's colon, written `~` in this file's source (#230).

    Nothing in `line_citations` reads these fixtures' ranges -- `_anchor_of` wants the
    `<Name>.java` and stops -- but `tools/range_citations.py` sweeps every TRACKED file for
    exactly `<Class>.java:<digits>`, and this file is tracked, so each fixture below was a live
    citation in that module's corpus. Two of them were claims: `CommandFinder.f` and `Menus.g`.

    They passed `NO SUCH MEMBER` by ACCIDENT. `CommandFinder.java` happens to write `File f` at
    :232, and `Menus.java` happens to write "e.g." in three javadocs -- so `\\bg\\b` matches a
    comment, and reworded, that clause would have gone red on a fixture belonging to another
    module. `range_citations.spelled` is the same helper for the same reason; `prose_pins`
    ([#241](https://github.com/aseeber/PyFiji/issues/241)) has `tick()`, and
    `tools/redaction_sweep.py` spells its search terms in halves *"so this file is not its own
    first hit"*. Excluding the path from the corpus is the fix all of them refuse.

    Only the colon moves, and only at run time: every fixture keeps its shape and every
    assertion below is unchanged, because what `line_citations` reads is identical either way.
    """
    return text.replace("~", ":")


def _one(tmp_path, source: str) -> list[lc.Cite]:
    with open(tmp_path / "probe.py", "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write(spelled(source))
    return lc.citations(tmp_path)


def test_a_compound_statements_body_does_not_leak_into_its_header(tmp_path):
    """`if path is None:  # :223` spans its whole body. Reading the body's literals as the
    header's claim was worth dozens of invented disagreements on its own."""
    cites = _one(tmp_path, '''"""`X.f`, `Menus.java~1-9`."""


def f(path):
    if path is None:                                             # :223
        show_status("Folder not found: ")                        # :224
''')
    by_line = {c.a: c for c in cites}
    assert by_line[223].literals == []
    assert by_line[224].literals == ["Folder not found: "]


def test_a_for_loops_header_keeps_every_label_in_its_tuple(tmp_path):
    """The other direction, and it is why own lines are a set rather than one line: the
    `Show Folder` loop carries seven labels on the four lines of its own header."""
    cites = _one(tmp_path, '''"""`X.f`, `Menus.java~1-9`."""


def f(menu):
    for label, arg in (("Image", "showdirImage"),                # :122-128
                       ("Plugins", "showdirPlugins")):
        add_plug_in_item(menu, label, arg)
''')
    assert len(cites) == 1
    assert "Image" in cites[0].literals and "Plugins" in cites[0].literals


def test_a_nested_functions_citations_belong_to_it_and_are_not_read_twice(tmp_path):
    """`command_finder.command_paths` holds an inner `parse`, and its two citations were read
    once against each function's anchor. Two anchors for one citation is two verdicts, and the
    outer one is against a file that has nothing to do with it."""
    cites = _one(tmp_path, '''"""`X`, `Menus.java~1-9`."""


def outer(menu):
    """`CommandFinder.f`, `CommandFinder.java~100-120`."""

    def parse(item):
        """`Menus.g`, `Menus.java~391-394`."""
        add_plug_in_item(item, "Close")                           # :391
    parse(menu)
''')
    assert [(c.func, c.anchor) for c in cites] == [("parse", "Menus.java")]


def test_implicit_concatenation_is_one_literal_and_an_f_strings_pieces_are_none(tmp_path):
    """ij1 writes a long argument on one line; a transcription splits it across two with implicit
    concatenation, and the halves are not literals. Where the split is an f-string there is no
    literal at all, which is the honest answer -- a prefix would report the right line as silent."""
    cites = _one(tmp_path, '''"""`X.f`, `Menus.java~1-9`."""


def f(menu, url):
    add_plug_in_item(menu, "Macro Functions...",
                     "ij.plugin.BrowserLauncher"
                     \'("https://wsr.imagej.net/x.html")\',
                     0, False)                                   # :246
    add_plug_in_item(menu, "Dev. Resources...",
                     "ij.plugin.BrowserLauncher"
                     f\'("{url}/developer/index.html")\',
                     0, False)                                   # :245
''')
    joined = {c.a: c.literals for c in cites}
    assert 'ij.plugin.BrowserLauncher("https://wsr.imagej.net/x.html")' in joined[246]
    assert "ij.plugin.BrowserLauncher" not in joined[246]
    assert joined[245] == ["Dev. Resources..."]


def test_java_writes_a_char_in_single_quotes_and_escapes_its_own_backslash():
    """Three forms, and every one of them was a false positive first. `replace("_", " ")`
    transcribes `replace('_', ' ')`; `endsWith("\\\\")` holds a one-character string; and
    `startsWith("\\"")` holds one quote."""
    assert lc.java_forms("_") == ['"_"', "'_'"]
    assert lc.java_forms("\\") == ['"\\\\"', "'\\\\'"]
    assert lc.java_forms('"') == ['"\\""', '\'"\'']
    assert lc.java_forms("Close") == ['"Close"']
    src = ["name = name.replace('_', ' ');", "if (s.startsWith(\"\\\"\")) {",
           "if (directory.endsWith(\"\\\\\"))"]
    assert lc.occurrences(src, "_") == [1]
    assert lc.occurrences(src, '"') == [2]
    assert lc.occurrences(src, "\\") == [3]


def test_the_anchor_comes_from_the_first_paragraph_only(tmp_path):
    """The gate that was hiding a real disagreement rather than inventing one: `open_url_image`
    opens with a bare `:83-103` and names `Opener.java` thirty lines down, so every citation in it
    was being checked against the wrong file -- and the wrong file's answers looked like drift."""
    assert lc._anchor_of(spelled("`X.f`, `Menus.java~1-9`.\n\nSee `Opener.java~84`.")) \
        == "Menus.java"
    assert lc._anchor_of(spelled("`:83-103` -- the fifth arm.\n\nSee `Opener.java~84`.")) is None
    cites = _one(tmp_path, '''"""`URLOpener`, `URLOpener.java~1-9`."""


def f(url):
    """`:83-103` -- the fifth arm.

    Compare `Opener.java~98`, which is a different method.
    """
    show_status("Opening: " + url)                               # :84
''')
    assert [c.anchor for c in cites] == ["URLOpener.java"]


@needs_tree
def test_the_call_gate_keeps_pyfijis_own_vocabulary_out():
    """`self.refuse("fonts")  # :66` passes a literal ij1 writes in a different method. Without
    this gate every refusal helper in `simple_commands.py` read as a wrong citation."""
    src = lc.java("Menus.java")
    assert lc.calls_ij1(src, {"add_plug_in_item"})
    assert lc.calls_ij1(src, {"get_menu"})
    assert not lc.calls_ij1(src, {"refuse"})
    assert not lc.calls_ij1(src, set())


@needs_tree
def test_the_weaker_name_oracle_is_a_report_and_says_where_it_cannot_answer():
    """`nearest_landing` is the loose one, and the population it is for is the next ticket's.
    Asserted here only in the two directions that make it readable: it answers 0 for a citation
    the literal oracle has already confirmed, and None where the statement calls nothing."""
    a = audit()
    confirmed = next(c for c in a["checked"] if c.path.name == "menus.py")
    assert lc.nearest_landing(confirmed) == 0
    assert lc.nearest_landing(lc.Cite(REPO / "src" / "pyfiji" / "ij1" / "menus.py", "f",
                                      "Menus.java", 1, 1, 1, [], set())) is None


def test_the_three_shapes_are_told_apart_by_how_the_landings_move_not_by_how_big_they_are():
    """§5's reading, derived (#217). Each fixture is the shape's own mechanism written out:
    a copy of the file moves every citation by the same amount, counting forward from the
    previous comment slips one line at a time, and a collision on `get(` moves one row alone."""
    def shape(*landings):
        return lc.shape_of(list(enumerate(landings)))

    assert shape(None, 0, 0) is None
    assert shape(-19, -19, None) == "CONSTANT"
    assert shape(-19, -19, 0) == "MIXED", "one agreeing citation refutes the copy and is not "\
                                          "itself a reading -- go and look, which is what "\
                                          "`menus.add_item` cost from #182 to #217"
    assert shape(0, 1, 2) == "RUN"
    assert shape(-1, -1, 0, 0, -1) == "RUN", "#182's drift recovers and slips again"
    assert shape(0, 8, 8, 8) == "MIXED", "counting forward does not jump eight lines"
    assert shape(0, 0, 36, None) == "LONE"
    assert shape(1, 3, 2, 0) == "MIXED"


@needs_tree
def test_the_residue_is_partitioned_before_it_is_totalled_so_a_collision_is_not_a_defect():
    """#217's third criterion. The weak oracle's total mixes real slips with collisions, and a
    reader who quotes it has counted them together. Every function it lands elsewhere gets a
    shape, the shapes account for the total exactly, and the report prints the split."""
    import io as _io
    a = audit()
    per = lc.shift_shapes(a)
    assert set(per) == set(lc.SHAPES)
    moved = {key for rows in per.values() for key, _ in rows}
    every = {key for key, rows in lc.landings(a).items() if any(s for _, s in rows)}
    assert moved == every, "a function that moved and has no shape is a partition that lies"
    buf = _io.StringIO()
    lc.print_shifts(a, out=buf)
    text = buf.getvalue()
    total = sum(len([s for _, s in rows if s]) for shape in lc.SHAPES for _, rows in per[shape])
    assert f"{len(moved)} function(s) hold a citation the name oracle lands elsewhere" in text
    assert f"{total} citation(s) in all" in text
    for shape in lc.SHAPES:
        n = sum(len([s for _, s in rows if s]) for _, rows in per[shape])
        assert f"  {shape}: {len(per[shape])} function(s), {n} citation(s)" in text


@needs_tree
def test_landings_keep_file_order_because_a_histogram_has_thrown_it_away():
    """The reason `landings` exists rather than the `Counter` `print_shifts` used to build: every
    shape in §5 is about how a function's citations move relative to each other, and a histogram
    cannot tell `0, 1, 2` from `2, 1, 0`."""
    a = audit()
    rows = lc.landings(a)["menus.add_menu_bar"]
    assert rows == sorted(rows, key=lambda r: r[0])
    assert len(rows) > 50, "the widest citation set in the tree, and every one of them lands"
    assert all(s in (0, None) for _, s in rows), [r for r in rows if r[1] not in (0, None)]


# ------------------------------------------------------------------- what the ticket was scoped to

@needs_tree
def test_every_citation_in_the_functions_217_corrected_lands_where_it_says():
    """#217's deliverable, and it is the WEAK oracle because the strong one reaches a small
    minority of the citations these functions carry -- the module docstring has the ratio. Every
    one of them was judged by hand against the pinned tree; what that buys is that none of them
    lands elsewhere, which is a property the tool can still re-derive after the reading is
    forgotten.

    Not a `findings()` clause and deliberately so: #217 left *"widening the oracle"* out of scope,
    and a gate over the whole tree would fail on the lone collisions `--shifts` reports. Asserted
    here, where its population is the functions somebody has actually read."""
    a = audit()
    rows = lc.landings(a)
    for key in lc.CORRECTED:
        assert key in rows, f"{key} is recorded as corrected and holds no citation"
        elsewhere = [r for r in rows[key] if r[1]]
        assert elsewhere == [], f"{key} still lands elsewhere: {elsewhere}"
        drifted = [v for v in a["drift"] if lc._key(v.cite) == key]
        assert drifted == [], [v.cite.where for v in drifted]


@needs_tree
def test_every_citation_in_menus_py_agrees_with_the_line_it_names():
    """#182's deliverable. `Menus.addMenuBar` held 88 disagreements over three runs -- the head
    correct, one line late from the `Show Folder` loop, two late from the `IJ.isMacOSX()` branch --
    and `Menus.addSubMenu` a fourth run of its own. The count is read off the audit rather than
    typed, because the figure that matters is that it is zero."""
    a = audit()
    drifted = [v for v in a["drift"] if v.cite.path.name == "menus.py"]
    assert drifted == [], [v.cite.where for v in drifted]
    checked = [c for c in a["checked"] if c.path.name == "menus.py"]
    assert len(checked) > 200, "menus.py is the widest population and it must stay checked"


@needs_tree
def test_the_population_is_printed_on_every_run_rather_than_implied():
    """ADR-level habit and this ticket's third criterion: a report that says *"the citations"*
    cannot be read against anything. So the report names the checked count, the disagreement
    count, and every bucket a citation can fall out of."""
    import io as _io
    buf = _io.StringIO()
    a = audit()
    lc.report(a, out=buf)
    text = buf.getvalue()
    assert f"{len(a['checked'])} checked" in text
    assert f"{len(a['drift'])} disagreeing" in text
    for bucket in ("no anchor", "not in the tree", "calling nothing ij1 calls",
                   "no literal ij1 writes"):
        assert bucket in text.replace("whose function and module name no .java", "no anchor")


def test_single_pass_file_cites_separates_nested_functions_and_compound_calls():
    """Nested functions own their own citations and compound headers do not swallow body calls."""
    src = (
        '"""Module anchor: Outer.java."""\n'
        'def outer(x):\n'
        '    """Inner.java."""\n'
        '    def inner():\n'
        '        """Sub.java."""\n'
        '        return run_sub("sub_lit")  # :10\n'
        '    if check_cond("cond_lit"):  # :20\n'
        '        body_call("body_lit")  # :30\n'
        '    return f"skip_{x}" + "kept"  # :40\n'
    )
    rows = lc._file_cites(src)
    by_fn = {(fn, line): (anchor, have, calls) for fn, anchor, line, _a, _b, have, calls in rows}
    assert by_fn[("outer", 7)] == ("Inner.java", ("cond_lit",), frozenset({"check_cond"}))
    assert by_fn[("outer", 8)] == ("Inner.java", ("body_lit",), frozenset({"body_call"}))
    assert by_fn[("outer", 9)] == ("Inner.java", ("kept",), frozenset())
    assert by_fn[("inner", 6)] == ("Sub.java", ("sub_lit",), frozenset({"run_sub"}))
    assert len(rows) == 4
