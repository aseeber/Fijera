"""The range-citation oracle, held to being a check rather than a scan (#235).

`tools/range_citations.py` answers the question [#235](https://github.com/aseeber/PyFiji/issues/235)
asked: **can a citation naming a line range and no value be given an oracle?**
[#182](https://github.com/aseeber/PyFiji/issues/182) had found the only checkable class -- a line
and a value in one statement -- and a bare range is outside it, which is how
[#220](https://github.com/aseeber/PyFiji/issues/220) shipped one wrong and lost a row.

Three halves, and the split is `docs/agents/testing-instruments.md`'s with one addition:

* **The control runs first.** `test_the_string_that_cost_a_row_is_caught` replays #220's exact
  sentence. An oracle that does not catch the one citation known to be wrong is not an oracle,
  which is `CONTEXT.md`'s hundred-and-forty-eighth caution applied to this module.
* **Every `findings()` clause has a test that plants a fault only it catches**, asserting the tag
  rather than the exit code. `tags()` below is the whole of that machinery.
* **Each gate gets its own test**, because no proxy sees a defect in a derivation. Every one of
  them was a measured false positive before it was a gate: a name from another cell of the same
  TSV row, a dotted name belonging to the other claim in the sentence, an English word read as a
  method, and a brace inside a string literal moving the depth.
"""
from __future__ import annotations

import copy
import functools
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import line_citations as lc
import range_citations as rc

REPO = pathlib.Path(__file__).resolve().parent.parent

needs_tree = pytest.mark.skipif(not rc.TREE.exists(),
                                reason="the vendored ij1 source tree is the only oracle")

#: #220's sentence, as `tools/cause_bounds.py` held it at `8dd41ed` before `bccf116` fixed it.
#: The whole point of this module is that this string was unfalsifiable when it shipped.
CONTROL = ("the arm reaches `captureScreen()`. `image` and `flatten` go to `captureImage()`, "
           "which reads `IJ.getImage()` and constructs no Robot "
           "(ScreenGrabber.java~15-23, ~56-60)")


@pytest.fixture(scope="module", autouse=True)
def _one_live_walk_and_one_live_audit():
    """Share one tracked-file walk and one live audit across the module.

    `rc.findings()`, `rc.main(["--check"])` and `real_audit()` all call `rc.audit()` /
    `rc.citations()` with no arguments, and each of those re-walked ~1,800 tracked files. Only the
    bare default call is memoized -- any argument (a synthetic corpus, a root) goes straight to
    the real function, so no planted fault is ever answered from the cache. The cache is keyed on
    the globals the two functions read: `citations()` reads `ROOT`; `audit()` reads `ROOT` through
    `citations()` and `TREE` through `java()`, so a test that moves `TREE` misses and recomputes.
    `Cite` and `Verdict` are plain mutable classes, so the strong reference stays here and every
    caller gets a deep copy.
    """
    real_citations, real_audit_fn = rc.citations, rc.audit
    held: dict = {}

    def citations(*args, **kwargs):
        if args or kwargs:
            return real_citations(*args, **kwargs)
        key = ("citations", rc.ROOT)
        if key not in held:
            held[key] = real_citations()
        return copy.deepcopy(held[key])

    def audit(*args, **kwargs):
        if args or kwargs:
            return real_audit_fn(*args, **kwargs)
        key = ("audit", rc.TREE, rc.ROOT)
        if key not in held:
            held[key] = real_audit_fn()
        return copy.deepcopy(held[key])

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(rc, "citations", citations)
        mp.setattr(rc, "audit", audit)
        yield
    held.clear()


@functools.lru_cache(maxsize=1)
def _real() -> tuple:
    """One walk of the tracked tree for the whole module -- it is four seconds a time."""
    a = rc.audit()
    return tuple(sorted(a.items()))


def real_audit() -> dict:
    return dict(_real())


def _filler() -> list:
    """One verdict per pinned key, at its pinned count, so a planted fault fires ALONE.

    Without it every synthetic audit reports thirty `DEAD DEBT ENTRY` findings and no test can
    tell one clause from another -- which is the failure this file exists to avoid, arriving
    through the back door. The kind is arbitrary because `findings` reads only the key for a
    debted verdict; it never prints their text.
    """
    out = []
    for key, (count, _why) in rc.CITATION_DEBT.items():
        cite = rc.Cite("build/filler.md", 1, "Filler", [(1, 2)], "", 0, 0)
        out += [rc.Verdict(cite, "METHOD", key, "filler") for _ in range(count)]
    return out


def spelled(text: str) -> str:
    """A citation's colon, written `~` in this file's source — so this file is not its own hit.

    `range_citations` reads every **tracked** file as text, and this file is tracked, so a
    fixture spelling `Name.java~14-24` the way a document spells it *is* a citation as far as
    the sweep is concerned. Shipped that way and it cost the ticket: `--check` reported 14
    findings of which **ten were in this file** and one in the tool, and zero were real
    defects in the tree. The test asserting *"the real tree fires nothing"* failed because the
    real tree contained these fixtures.

    Second time this repo has built the same trap. `prose_pins` did it in
    [#241](https://github.com/aseeber/PyFiji/issues/241) and fixed it with `tick()`;
    `tools/redaction_sweep.py` spells its search terms in halves *"so this file is not its own
    first hit"*, and `tools/claim_audit.py` writes its own idiom as `"later tick" + "et"`.
    Excluding this path from the corpus is the fix all three refuse: exempting the sweep from
    the sweep hides a defect in the file nobody else checks.

    `CITE` needs `.java:` against a digit, so breaking that one adjacency is enough. The
    fixtures keep their shape and their assertions are unchanged; only the colon moves to run
    time. Docstrings that cite *correctly* keep their real colon on purpose — the tool is
    supposed to read them and pass, and silencing them would be testing the sweep by removing
    its input.
    """
    return text.replace("~", ":")


def audit_of(text: str, path: str = "build/probe.md") -> dict:
    """The audit of one synthetic line, with the debt satisfied so only the plant speaks."""
    a = rc.audit(rc.citations(corpus=[(path, spelled(text))]))
    a["method"] = list(a["method"]) + _filler()
    return a


def tags(a: dict | None = None) -> set[str]:
    """Each finding's addressable name: the text before its first colon."""
    return {f.split(":", 1)[0].strip() for f in rc.findings(a)}


# ------------------------------------------------------------------------------- the control

@needs_tree
def test_the_string_that_cost_a_row_is_caught_by_the_refusal_clause():
    """#220 wrote *"constructs no Robot (ScreenGrabber.java~15-23, ~56-60)"* and dropped
    `Capture Image` from the desktop cause on it. `captureImage()` is `:57-87` and constructs one
    at `:78`, so the cited range stops eighteen lines short of the thing being denied.

    The clause has to read the **enclosing method** and not the range: a check confined to
    `:56-60` finds no `Robot` there and agrees with the mistake.
    """
    assert tags(audit_of(CONTROL, "build/replay-220.py")) == {"REFUSAL"}


@needs_tree
def test_the_control_is_caught_by_the_span_it_stopped_short_of_and_not_by_the_other():
    """`:15-23` is inside `run`, which really does construct no `Robot`. The verdict comes from
    `:56-60` alone, so the clause is not passing by accident on a sentence with two spans."""
    only_run = CONTROL.replace(", ~56-60", "")
    assert tags(audit_of(only_run, "build/replay-220.py")) == set()
    verdicts = rc.audit(rc.citations(corpus=[("build/replay-220.py", spelled(CONTROL))]))["refusal"]
    assert len(verdicts) == 1
    assert "captureImage is :57-87" in verdicts[0].detail
    assert "at [78]" in verdicts[0].detail


# ------------------------------------------------------------------- the clauses, one by one

@needs_tree
def test_the_real_tree_fires_nothing_so_every_clause_below_is_the_planted_fault():
    """The baseline. A red baseline makes every planted fault look caught, which is the first
    rule in `docs/agents/testing-instruments.md` and the one that bit #180."""
    assert rc.findings() == []
    assert rc.main(["--check"]) == 0


@needs_tree
def test_a_span_past_the_end_of_the_file_fires_off_the_end():
    assert tags(audit_of("(`ScreenGrabber.java~900-910`)")) == {"OFF THE END"}


@needs_tree
def test_a_span_that_ends_before_it_starts_fires_off_the_end_too():
    """The other half of the cheapest check, and it needs no file at all to be wrong."""
    assert tags(audit_of("(`ScreenGrabber.java~60-40`)")) == {"OFF THE END"}


@needs_tree
def test_a_name_at_a_line_that_does_not_write_it_fires_site():
    """`captureScreen` is called at :21 and declared at :45; :20 is the `else` above the call."""
    assert tags(audit_of("`ScreenGrabber.java~14-24` (captureScreen at :20)")) == {"SITE"}


@needs_tree
def test_the_same_claim_on_the_right_line_fires_nothing():
    assert tags(audit_of("`ScreenGrabber.java~14-24` (captureScreen at :21)")) == set()


@needs_tree
def test_a_range_outside_the_method_it_names_fires_method():
    """`captureImage` is :57-87, so a citation of `run`'s lines beside that name disagrees."""
    assert tags(audit_of("`ScreenGrabber.captureImage`, `ScreenGrabber.java~14-24`")) == {"METHOD"}


@needs_tree
def test_a_range_pointing_into_the_method_it_names_fires_nothing():
    """Overlap, not containment -- `:60-70` is a fragment of `captureImage` and the repo cites
    fragments all the time. The strong reading is refused in `UNDERIVABLE` and measured there."""
    assert tags(audit_of("`ScreenGrabber.captureImage`, `ScreenGrabber.java~60-70`")) == set()


@needs_tree
def test_a_debt_that_grew_fires_debt_grew():
    key = "Menus.addPlugInItem@443-447"
    a = {k: [] for k in rc.BUCKETS}
    cite = rc.Cite("build/filler.md", 1, "Menus", [(443, 447)], "", 0, 0)
    a["method"] = [*_filler(), rc.Verdict(cite, "METHOD", key, "one more site")]
    assert tags(a) == {"DEBT GREW"}


@needs_tree
def test_a_debt_that_fell_without_reaching_zero_fires_debt_paid():
    key = "ImageJ.itemStateChanged@343-352"
    assert rc.CITATION_DEBT[key][0] > 1, "this test needs a debt that can fall and stay nonzero"
    a = {k: [] for k in rc.BUCKETS}
    a["method"] = [v for v in _filler() if v.key != key]
    cite = rc.Cite("build/filler.md", 1, "ImageJ", [(343, 352)], "", 0, 0)
    a["method"].append(rc.Verdict(cite, "METHOD", key, "one site left"))
    assert tags(a) == {"DEBT PAID"}


@needs_tree
def test_a_debt_that_disagrees_nowhere_fires_dead_debt_entry_rather_than_passing():
    """An unread pin is how a debt stops being one, so a corrected citation is a finding until
    somebody deletes its entry."""
    key = "Tools.int2hex@17-25"
    a = {k: [] for k in rc.BUCKETS}
    a["method"] = [v for v in _filler() if v.key != key]
    assert tags(a) == {"DEAD DEBT ENTRY"}


def test_without_the_tree_the_only_finding_is_a_note_and_the_check_still_passes(monkeypatch):
    """The unfireable clause, fired. Without the vendored tree there is no oracle, so refusing
    loudly would make the instrument red in every clone -- it says so instead and exits 0."""
    monkeypatch.setattr(rc, "TREE", REPO / "build" / "no-such-tree")
    # `_cache` and `_index` are the module's only two caches. Swapping them through `monkeypatch`
    # forgets the parsed tree for this test and hands the already-parsed one back on undo, where
    # `_reset_cache()` made every later test parse the Java tree again.
    monkeypatch.setattr(rc, "_cache", {})
    monkeypatch.setattr(rc, "_index", None)
    assert tags() == {"NOTE"}
    assert rc.findings()[0].startswith("NOTE:")
    assert rc.main(["--check"]) == 0


# -------------------------------------------------------------------------------- the gates

@needs_tree
def test_a_tsv_rows_other_column_does_not_lend_its_name_to_this_citation():
    """Gate 1, and it is the difference between an instrument and a to-do list. A TSV row is one
    physical line holding a dozen rulings; without the split, `empty-cells.tsv`'s
    `IJ.java~1868-1869` collected an `error at :230` belonging to `SimpleCommands`."""
    joined = ("`ScreenGrabber.java:14-24`\tsomething else entirely\t"
              "`Menus.java:100-200` (captureScreen at :20)")
    assert tags(audit_of(joined)) == set()


@needs_tree
def test_a_semicolon_ends_a_statement_the_way_a_tab_does():
    assert tags(audit_of("`ScreenGrabber.java~14-24`; captureScreen at :20")) == set()


@needs_tree
def test_a_tab_ends_a_statement_where_nothing_else_would():
    """A tab is in `ADJACENT`, so without the split the dotted name in the previous **column**
    reads as sitting immediately beside this citation. The mutation pass found this survivor:
    the TSV test above is also killed by the `at :N` gate, and this one is not."""
    assert tags(audit_of("`ScreenGrabber.captureImage`\t`ScreenGrabber.java~14-24`")) == set()
    assert tags(audit_of("`ScreenGrabber.captureImage` `ScreenGrabber.java~14-24`")) == {"METHOD"}


@needs_tree
def test_a_dotted_name_the_sentence_carries_for_another_claim_is_not_this_citations():
    """Gate 2. *"(`IJ.java:554-561`), and `IJ.getLog()` additionally requires..."* is a sentence
    with two claims and one citation, and admitting it costs 51 disagreements for 267 claims."""
    apart = "`ScreenGrabber.java:14-24`, and `ScreenGrabber.captureImage` additionally requires"
    assert tags(audit_of(apart)) == set()


@needs_tree
def test_backticks_and_brackets_do_not_break_adjacency():
    """The gate has to admit the idiom it was written for -- the repo writes the name in
    backticks, a comma, then the citation in backticks and brackets."""
    assert tags(audit_of("(`ScreenGrabber.captureImage`, `ScreenGrabber.java~14-24`)")) \
        == {"METHOD"}


@needs_tree
def test_an_english_word_is_not_a_method_even_where_the_shape_fits():
    """Gate 3. The first pass read `dir at :156`, `arm at :2987` and `so at :2956` as claims,
    because the shape is right and only the tree can say the word is not a name."""
    assert tags(audit_of("`ScreenGrabber.java~14-24` (the arm at :20)")) == set()


@needs_tree
def test_a_span_off_the_end_is_one_finding_and_not_three():
    """Gate 4. A span past the end cannot be inside anything, so letting `METHOD` see it too
    would make one wrong citation look like a cluster."""
    a = audit_of("`ScreenGrabber.captureImage`, `ScreenGrabber.java~900-910`")
    assert tags(a) == {"OFF THE END"}
    raw = rc.audit(rc.citations(corpus=[("build/probe.md", spelled(
                                         "`ScreenGrabber.captureImage`, "
                                         "`ScreenGrabber.java~900-910`"))]))
    assert len(raw["off_end"]) == 1 and not raw["method"] and not raw["site"]


@needs_tree
def test_a_name_the_anchor_has_no_member_of_fires_no_such_member():
    """Clause 5, and the fault it plants is #230's own: a range that is RIGHT beside a method
    name that does not exist. `ScreenGrabber.java~57-87` really is `captureImage`, so every
    span clause here agrees -- the only thing wrong is the name, which is why no span oracle,
    however good, can be the one that catches it."""
    a = audit_of("`ScreenGrabber.captureBitmap`, `ScreenGrabber.java~57-87`")
    assert tags(a) == {"NO SUCH MEMBER"}


@needs_tree
def test_the_correction_that_paid_this_clause_off_is_the_name_and_not_the_span():
    """`prefs.py` cited the right lines under a name `Prefs.java` has never declared, and the
    correction moved the name alone. Both halves are asserted: the invented name fires, and the
    real one is a `METHOD` claim that passes -- so correcting it turned an unfalsifiable
    citation into a checked one rather than into a silent one."""
    real, invented = "getCustomPropsPath", "getPropertiesPath"
    src = rc.java("Prefs.java")
    assert real in src.methods and invented not in src.methods
    assert not src.writes(invented), "the clause fires only where the word is absent entirely"
    assert tags(audit_of(f"`Prefs.{invented}`, `Prefs.java~740-742`")) == {"NO SUCH MEMBER"}
    assert tags(audit_of(f"`Prefs.{real}`, `Prefs.java~740-742`")) == set()


@needs_tree
def test_a_name_the_file_writes_but_does_not_declare_is_refused_rather_than_reported():
    """The gate that keeps clause 5 worth having. `Menus.pluginsPrefs` is a real FIELD, and
    brace-walking sees methods only -- so a check that asked `is this a declared method` would
    invent eleven findings for one true one. `writes` reads the RAW text, comments included,
    because ij1's javadoc names its own fields and that is evidence enough to stay quiet."""
    src = rc.java("Menus.java")
    assert "pluginsPrefs" not in src.methods and src.writes("pluginsPrefs")
    assert tags(audit_of("`Menus.pluginsPrefs`, `Menus.java~1529-1543`")) == set()


@needs_tree
def test_a_citations_own_java_is_not_read_as_a_member_of_the_next_ones_class():
    """Gate 6. A TSV row is one physical line, so two citations share a segment and the first
    one's `<Anchor>.java` sits immediately beside the second -- 23 sites, and clause 5 would
    have called every one of them an invented member called `java`."""
    two = "`Menus.java~443-447` and `Menus.java~1529-1543`"
    cite = rc.citations(corpus=[("build/probe.md", spelled(two))])[0]
    assert rc._dotted(cite) == []
    assert tags(audit_of(two)) == set()


@needs_tree
def test_an_at_claim_never_counts_from_a_citation_that_follows_it():
    """Gate 5. `Menus.java~100-200` sits between the anchor and the `at :20`, so the claim
    belongs to `Menus` -- and `Menus` does not write `captureScreen`, so nothing is checked."""
    run_on = "`ScreenGrabber.java:14-24` and `Menus.java:100-200` captureScreen at :20"
    assert tags(audit_of(run_on)) == set()


# --------------------------------------------------------------------------- the derivation

def test_a_brace_inside_a_string_does_not_open_a_method():
    """`strip_java` is why the walker can be trusted. ij1 writes `"{"` and `"/*"` as data, and a
    depth counter that reads them moves the extent of every method after them."""
    src = rc.Java('class A {\n void f() {\n  String s = "} void g() {";\n }\n}\n')
    assert set(src.methods) == {"f"}
    assert src.methods["f"] == [(2, 4)]


def test_a_line_comment_neither_declares_a_method_nor_writes_a_name():
    """`//` is the half a block-comment test does not reach, and both halves of blanking it
    matter: an unblanked `}` in a comment closes the enclosing method early, and an unblanked
    call is an occurrence. Added because the mutation pass (#235) found this one survivor."""
    src = rc.Java("class A {\n void f() {\n  // g(); and a stray } brace\n  bar();\n }\n}\n")
    assert src.methods == {"f": [(2, 5)]}
    assert src.occurrences("g") == []


def test_the_enclosing_method_is_the_innermost_one_and_not_the_widest():
    """The `REFUSAL` clause asks what the code AT the cited lines does, so an anonymous class's
    `run` is the answer and the method holding it is not. ij1 nests exactly this way."""
    src = rc.Java("class A {\n void outer() {\n  Runnable r = new Runnable() {\n"
                  "   public void run() {\n    boom();\n   }\n  };\n }\n}\n")
    assert src.enclosing(5, 5) == ("run", 4, 6)


def test_a_name_written_only_in_a_comment_is_not_an_occurrence():
    """The difference between `captureImage()` the call and `captureImage()` the word in the
    javadoc above it, which is exactly the line #220's citation landed on."""
    src = rc.Java("class A {\n /** calls foo() */\n void f() {\n  bar();\n }\n}\n")
    assert src.occurrences("foo") == []
    assert src.occurrences("bar") == [4]


def test_an_if_is_not_a_method_called_if():
    """#223's finding, and `static_writers._method_start` says the same at length: reusing a
    declaration regex over `Thresholder.java` yields 23 "methods", four of them called `f`,
    because `if (` and `for (` satisfy the shape."""
    src = rc.Java("class A {\n void f() {\n  if (x) {\n   y();\n  }\n  for (;;) {\n  }\n }\n}\n")
    assert set(src.methods) == {"f"}


def test_an_extent_opens_at_the_declarations_line_and_not_at_its_brace():
    """A signature that wraps would otherwise begin one line late, and this repo cites the
    declaration line."""
    src = rc.Java("class A {\n void f(int a,\n        int b) {\n  g();\n }\n}\n")
    assert src.methods["f"] == [(2, 5)]


def test_overloads_are_separate_extents_and_a_span_may_land_in_either():
    src = rc.Java("class A {\n void f() {\n }\n void f(int a) {\n }\n}\n")
    assert src.methods["f"] == [(2, 3), (4, 5)]


@needs_tree
def test_the_walker_agrees_with_the_file_the_ticket_turns_on():
    """`ScreenGrabber` is the whole ticket, so its extents are pinned rather than inferred: if
    the walker moved, the control above would pass for the wrong reason."""
    src = rc.java("ScreenGrabber.java")
    assert src.methods == {"run": [(14, 24)], "captureDelayed": [(26, 41)],
                           "captureScreen": [(45, 54)], "captureImage": [(57, 87)]}
    assert src.occurrences("Robot") == [48, 78]
    assert src.enclosing(56, 60) == ("captureImage", 57, 87)


@needs_tree
def test_a_single_line_citation_is_not_this_modules_population():
    """`Menus.java:131` carries no range, so there is nothing here to check and
    `line_citations` may own it."""
    assert rc.citations(corpus=[("build/probe.md", "`Menus.java:131` says so")]) == []


def test_the_two_citation_populations_do_not_intersect():
    """`line_citations`' rule 1: a citation naming its own file *"carries its anchor and is not
    this tool's business."* This asserts the disjointness rather than trusting the sentence --
    a bare `# :131` is invisible here, and an anchored range is invisible there."""
    bare = "x = f('Close')  # :131\n"
    assert rc.citations(corpus=[("build/probe.py", bare)]) == []
    assert rc.CITE.search(spelled("`Menus.java~443-447`"))
    assert not lc.CITE.search(spelled("`Menus.java~443-447`"))


@needs_tree
def test_the_population_is_printed_on_every_run_rather_than_implied():
    """A count nobody prints is a count nobody reads -- this module's own header quotes figures
    and the report is where they are derived."""
    import io as _io
    buf = _io.StringIO()
    rc.report(real_audit(), out=buf)
    assert "range citation(s) over" in buf.getvalue()
    assert "claim(s) reached by an oracle" in buf.getvalue()


@needs_tree
def test_the_size_of_the_unreached_class_is_derived_and_not_estimated():
    """#230's first acceptance criterion. The claim count cannot say it -- one citation can
    carry several claims and most carry none -- so the partition is per citation and every
    citation is in exactly one part."""
    import io as _io
    a = real_audit()
    parts = len(a["silent"]) + len(a["no_tree"]) + len(a["off_end"])
    assert parts < len(a["all"]), "some citation must reach an oracle or there is no instrument"
    assert len(a["silent"]) > len(a["all"]) // 2, "the unreached class is the majority; if that " \
        "stopped being true the sentence quoting it needs re-reading"
    buf = _io.StringIO()
    rc.report(a, out=buf)
    assert "carry no claim any clause can read" in buf.getvalue()


def _cluster_of(pairs: list[tuple[str, int]]) -> dict:
    """One synthetic (document, class) cluster: `[(method name, the line it is cited at)]`."""
    verdicts = []
    for name, at in pairs:
        cite = rc.Cite("build/probe.md", 1, "ScreenGrabber", [(at, at + 5)], "", 0, 0)
        verdicts.append(rc.Verdict(cite, "METHOD", f"ScreenGrabber.{name}@{at}", ""))
    return rc.clusters({"method": verdicts})[0]


@needs_tree
def test_one_alternate_copy_shifts_methods_and_never_reorders_them():
    """The whole of `--clusters`' oracle, planted on a file whose extents are pinned above, so
    the assertion is about the RULE and not about today's tree.

    `captureDelayed` is :26 and `captureScreen` is :45. Cite them at :5 and :15 and the deltas
    are +21 and +30 -- different, but in the file's own order, which is what any single copy
    with a block inserted above would produce. Cite them the other way round and the deltas are
    the ones no copy explains: the two methods would have had to swap places.
    """
    same = _cluster_of([("captureDelayed", 5), ("captureScreen", 15)])
    assert same["deltas"] == [21, 30] and same["inversions"] == 0
    assert "one alternate copy remains possible" in same["verdict"]
    swapped = _cluster_of([("captureScreen", 5), ("captureDelayed", 15)])
    assert swapped["inversions"] == 1 and "NOT ONE COPY" in swapped["verdict"]


@needs_tree
def test_a_cluster_whose_delta_never_changes_is_named_as_the_constant_it_is():
    """The shape #182 and `CITATION_DEBT` both describe in prose. `run` is :14 and
    `captureDelayed` is :26; cited ten lines early apiece, the deltas are one number."""
    flat = _cluster_of([("run", 4), ("captureDelayed", 16)])
    assert flat["deltas"] == [10, 10]
    assert flat["verdict"] == "ONE COPY, CONSTANT SHIFT of +10"


@needs_tree
def test_the_cluster_reading_refutes_one_copy_where_the_methods_are_out_of_order():
    """The fourth reading #230 listed, and the answer corrected this module's own prose. `Menus`
    in `menus.py` keeps the alternate-copy reading -- its deltas run +8, +8, +74, +75, -25 and
    the methods are in the file's own order. `ImagePlus` in `image_plus.py` loses it: no single
    copy of a file puts two of its methods the other way round."""
    by = {(c["path"], c["anchor"]): c for c in rc.clusters(real_audit())}
    menus = by[("src/pyfiji/ij1/menus.py", "Menus")]
    assert menus["inversions"] == 0
    assert [n for n, _ca, _lo in menus["rows"]][:2] == ["addPlugInItem", "addCheckboxItem"]
    assert menus["deltas"][:2] == [8, 8], "the constant pair the debt's prose quotes"
    plus = by[("src/pyfiji/ij1/image_plus.py", "ImagePlus")]
    assert plus["inversions"] > 0 and "NOT ONE COPY" in plus["verdict"]


@needs_tree
def test_the_cluster_report_names_every_disagreement_it_groups():
    """A reading nobody prints is a reading nobody has. Every `METHOD` disagreement has to
    appear in exactly one cluster, or the verdict is over a subset and says so nowhere."""
    import io as _io
    a = real_audit()
    grouped = sum(len(c["rows"]) for c in rc.clusters(a))
    assert grouped == sum(len(v.cite.spans) for v in a["method"])
    buf = _io.StringIO()
    rc.print_clusters(a, out=buf)
    assert "cannot be one alternate copy of the file" in buf.getvalue()


@needs_tree
def test_every_underivable_reading_is_named_with_a_reason():
    """`cause_bounds.UNDERIVABLE`'s habit: a reading this module refuses is recorded rather than
    dropped, so a reason that stops being true stops being invisible."""
    import io as _io
    buf = _io.StringIO()
    rc.print_loose(real_audit(), out=buf)
    text = buf.getvalue()
    assert len(rc.UNDERIVABLE) == 6
    for name, _why in rc.UNDERIVABLE:
        assert name in text
    assert "FALSE GREEN" in text


@needs_tree
def test_the_debt_is_read_from_the_tree_and_not_from_the_dict():
    """Both directions of the pin need the count to be derived. If `audit` stopped finding the
    thirty, `findings` would report thirty dead entries -- so a green check is evidence the
    derivation still runs, which is #168's failure mode from the other side."""
    a = real_audit()
    keys = {v.key for v in a["off_end"] + a["site"] + a["method"] + a["refusal"]}
    assert keys == set(rc.CITATION_DEBT)


@needs_tree
def test_the_one_pinned_citation_that_is_right_says_so():
    """#235's obligation was to rule each flagged citation rather than pin it. Twenty-nine are
    wrong; this one cites the call site and the oracle is what is short."""
    count, why = rc.CITATION_DEBT["Opener.allSameSizeAndType@818-819"]
    assert count == 1
    assert "RIGHT, and the oracle is short" in why
    assert sum("RIGHT" in w for _n, w in rc.CITATION_DEBT.values()) == 1


def test_regex_strip_java_and_line_index_match_reference_edges():
    """Tokenized `strip_java` and vectorized `_line_index` match char-by-char semantics."""
    sample = (
        'String s = "/* not a comment */ \\" { }"; // line comment with "unclosed\n'
        "/* multi-line\n"
        ' * comment with "quote" and { }\n'
        " */\n"
        "char c = '\\'';\n"
        "void f() { int x = 1; }\n"
        "/* unclosed comment\n"
        "still inside"
    )
    bare = rc.strip_java(sample)
    assert len(bare) == len(sample)
    assert [i for i, ch in enumerate(bare) if ch == "\n"] == [
        i for i, ch in enumerate(sample) if ch == "\n"
    ]
    assert bare.count("{") == 1 and bare.count("}") == 1
    j = rc.Java(sample)
    assert j.methods == {"f": [(6, 6)]}
    expected_idx, ln = [], 1
    for ch in bare:
        expected_idx.append(ln)
        if ch == "\n":
            ln += 1
    expected_idx.append(ln)
    assert j._line_of == expected_idx
