"""Prose that names a list item by its position, and the gates that keep the check honest —
[#216](https://github.com/aseeber/PyFiji/issues/216).

WHY EVERY FIXTURE IS ASSEMBLED AT RUN TIME
==========================================
`bullet_citations` reads every **tracked** file as text and this file is tracked, so a fixture
spelling a citation the way a document would *is one*. `tests/test_prose_pins.py` records what
that costs — eleven fixtures read as live claims on the commit that landed them — and
`tools/range_citations.py` repeated it a ticket later with 14 findings and **not one of them a
real defect in the tree**.

So no source line here puts a position word next to the word it precedes. `cite()` joins the
two at run time and every fixture goes through it; the prose in these docstrings writes the
position **after** the noun (`bullet 3`, never the other way round), which is the same
inversion `tools/bullet_citations.py`'s own docstring uses and for the same reason.

Excluding this path from `tracked()` was the other option and is the one exemption
`tools/redaction_sweep.py` forbids: it would stop the sweep reading the file nobody else
checks. Deferring the spelling is not that.

WHAT THIS FILE IS FOR
=====================
* **each `findings()` clause has a test that plants a fault only it catches**, asserting the
  tag rather than the exit code — `docs/agents/testing-instruments.md`'s house rule.
* **each gate has a test naming the false positive it was measured to remove.** The anchor
  window is not taste: forward-only exists because a symbol citation is a code span four
  characters in front of itself, and the bound is on where evidence may *start* because an
  earlier draft truncated the window between a quotation's two quote marks.
* **three tests read the real tree** — the population floor, the live green, and the
  regression on #181's own defect — and they are named for it.
"""
from __future__ import annotations

import copy
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import bullet_citations as bc

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The real-tree tests each audit the whole corpus, and `main(["--check"])` does it a fourth
#: time through its own `corpus()` call. The wrappers below serve the unpatched live tree from
#: one read and one audit. Strong references to every original global live in this snapshot for
#: the whole session, and a call is served from the memo only while *every* module global still
#: `is` its snapshot value, so a test that patches anything the audit reads bypasses the memo.
_ORIGINAL_GLOBALS = dict(vars(bc))
_ORIGINAL_CORPUS = bc.corpus
_ORIGINAL_AUDIT = bc.audit


def _pristine() -> bool:
    live = vars(bc)
    return all(live.get(k) is v for k, v in _ORIGINAL_GLOBALS.items()
               if k not in ("corpus", "audit"))


@pytest.fixture(scope="module", autouse=True)
def _memoised_live_audit():
    """Read the tracked corpus and audit it once per module, returning copies every time."""
    corpus_memo: list = []
    audit_memo: list = []

    def corpus(root=None):
        if root is not None or not _pristine():
            return _ORIGINAL_CORPUS(root)
        if not corpus_memo:
            corpus_memo.append(_ORIGINAL_CORPUS())
        return list(corpus_memo[0])  # the `(path, str)` tuples are immutable

    def audit(cites=None, pairs=None, root=None, targets=None):
        live = (cites is None and root is None and _pristine()
                and (pairs is None or (corpus_memo and pairs == corpus_memo[0]))
                and (targets is None or (corpus_memo and targets == corpus_memo[0])))
        if not live:
            return _ORIGINAL_AUDIT(cites, pairs, root, targets)
        if not audit_memo:
            audit_memo.append(_ORIGINAL_AUDIT())
        return copy.deepcopy(audit_memo[0])

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(bc, "corpus", corpus)
        mp.setattr(bc, "audit", audit)
        yield

#: The word a position word precedes, never written next to one in this file's source.
NOUN = "bullet"


def cite(position: str, gap: str = " ", plural: bool = False) -> str:
    """A positional citation, joined here rather than in the source above.

    `gap` is what sits between the two words, so a test can hand over the wrap or the emphasis
    `caution_numbers._GAP` allows without this file ever containing one.
    """
    return position + gap + NOUN + ("s" if plural else "")


def tags(a, **kw) -> set[str]:
    """The tag of each HARD finding — what a reader greps for, and what a test asserts.

    The `NOTE` is dropped here because it fires on every run by design and `main` keeps it out
    of the exit code, so leaving it in would put one constant member in every expected set and
    make each of them read as though it were two clauses. It is asserted on its own, in
    `test_a_ticket_body_is_counted_rather_than_dropped`, which is what keeps its deletion
    killable.
    """
    return {f.split(":", 1)[0].split(" ", 1)[0]
            for f in bc.findings(a, **kw) if not f.startswith("NOTE")}


def audit(prose, targets=None, root=None, path="docs/synthetic.md"):
    """One synthetic corpus audited. `prose` is a string or `[(path, text)]`."""
    pairs = [(path, prose)] if isinstance(prose, str) else list(prose)
    return bc.audit(pairs=pairs, targets=(list(targets) if targets is not None else pairs),
                    root=root)


def context(tmp_path, body: str) -> pathlib.Path:
    """A `CONTEXT.md` under `tmp_path`, so a caution target resolves without the real file."""
    (tmp_path / "CONTEXT.md").write_text(body, encoding="utf-8")
    return tmp_path


LIST = ("* **Alpha holds the first claim.** and some more words about alpha\n"
        "* **Beta holds the second claim.** and some more words about beta\n"
        "* **Gamma holds the third claim.** and some more words about gamma\n")


# ---------------------------------------------------------------- reading the list itself
def test_a_marker_at_column_zero_opens_an_item():
    items, lists = bc.bullets_in(LIST.split("\n"))
    assert len(items) == 3 and lists == 1
    assert items[0].startswith("**Alpha")


def test_an_indented_line_continues_the_item_it_follows():
    """A wrapped item is ONE string. An anchor quotation is routinely split across two lines,
    and searching line by line would miss every one of them."""
    items, _ = bc.bullets_in(["* one two", "  three four", "* five"])
    assert items == ["one two three four", "five"]


def test_a_blank_line_does_not_end_a_list():
    items, lists = bc.bullets_in(["* one", "", "* two"])
    assert items == ["one", "two"] and lists == 1


def test_an_unindented_paragraph_ends_the_list():
    items, lists = bc.bullets_in(["* one", "prose again", "* two"])
    assert items == ["one", "two"] and lists == 2, "two lists, not one long one"


def test_a_python_attribute_comment_marker_is_peeled():
    """A `#:` block and a document paragraph have to read alike, because
    `executer.ROW_DECLARATIONS` is the one and `CONTEXT.md`'s cautions are the other."""
    items, _ = bc.bullets_in(["#: * one", "#:   still one", "#: * two"])
    assert items == ["one still one", "two"]


def test_a_blockquote_marker_is_peeled():
    items, _ = bc.bullets_in(["> * one", "> * two"])
    assert items == ["one", "two"]


def test_a_position_counts_from_the_front_or_from_the_back():
    resolved = bc.Resolved(["a", "b", "c"], 1)
    assert resolved.nth(1) == "a" and resolved.nth(3) == "c"
    assert resolved.nth(-1) == "c" and resolved.nth(-2) == "b"
    assert resolved.nth(4) is None and resolved.nth(-4) is None


# -------------------------------------------------------------------- naming the target
def test_a_caution_ordinal_names_a_context_paragraph():
    assert bc.target_of("the hundred-and-fourteenth caution's ") == ("caution", "114")


def test_the_longest_ordinal_suffix_wins_and_it_decides_the_number():
    """`and` carries no value to `parse_ordinal`, so the SHORT suffix of
    *hundred-and-fourteenth* parses as 14 and the long one as 114. Taking the first hit rather
    than the longest cites a different caution and resolves, which is the failure this
    repository spends its ratchets on."""
    assert bc._ordinal_before("This is the hundred-and-fourteenth") == 114
    assert bc._ordinal_before("the fourteenth") == 14


def test_prose_in_front_of_the_ordinal_does_not_swallow_it():
    """`search` finds the LEFTMOST match, so a single lazy pattern over
    *"labels do. This is the hundred-and-fourteenth caution's"* hands `parse_ordinals` a
    sentence and gets nothing back. That site is live in `CONTEXT.md`."""
    assert bc.target_of("labels do. This is the hundred-and-fourteenth caution's ") \
        == ("caution", "114")


def test_a_section_sign_names_a_numbered_section():
    assert bc.target_of("§7's ") == ("section", "7")


def test_a_backticked_dotted_name_names_a_symbol():
    assert bc.target_of("`executer.ROW_DECLARATIONS`' ") == ("symbol",
                                                             "executer.ROW_DECLARATIONS")


def test_a_section_of_another_document_is_a_different_kind_and_is_not_resolved():
    """Reading `` `image-math.md` §5 `` as a section of the CITING document is a silent wrong
    answer, which is worse than no answer. The guard is built and the resolution is not; there
    is no live specimen, so this fixture is what exercises the branch at all."""
    assert bc.target_of("`image-math.md` §5's ") == ("elsewhere", "image-math.md")
    assert bc.target_of("ADR 0007 §6's ") == ("elsewhere", "ADR 0007")
    assert bc.target_of("§6's ") == ("section", "6")


def test_a_section_of_another_document_is_counted_and_not_complained_about():
    doc = "## 5. Here\n\n" + LIST + "\n"
    a = audit(doc + "`image-math.md` §5's " + cite("first") + ' — "Alpha holds the first claim"\n')
    assert len(a["elsewhere"]) == 1 and not a["checked"]
    assert tags(a, floor=0, debt={}) == set(), "counted, and never a finding"


def test_a_ticket_number_names_a_body_this_repo_cannot_open():
    assert bc.target_of("#172's ") == ("ticket", "172")
    assert bc.target_of("the ticket's ") == ("ticket", "?")


def test_ordinary_prose_names_no_target():
    assert bc.target_of("and the answer to the ") is None


def test_the_target_is_read_across_a_wrap(tmp_path):
    """`CONTEXT.md:4235-4236` ends one line with the ordinal and opens the next with
    `caution's`, so reading the citation's own line alone loses the target three words in
    front of it. The previous line is folded in unconditionally."""
    body = "**One hundred and third: a heading.**\n\n" + LIST
    text = ("a sentence running to the end of the hundred and third\n"
            "caution's " + cite("second") + " here\n")
    a = audit(text, root=context(tmp_path, body))
    assert [c.named for c in a["all"]] == ["caution 103"]


def test_the_citation_itself_is_read_across_a_wrap(tmp_path):
    """The other direction, and it is `browser_launcher.py:199-200`: the position word ends a
    `#:` line and the noun opens the next."""
    text = "#: `synthetic.THING`' " + cite("first", gap="\n#: ") + ": `label -> argument`\n"
    module = "#: * `label -> argument` is the first entry\n#: * and a second\nTHING = ()\n"
    a = audit([("src/a.py", text)], targets=[("src/synthetic.py", module)])
    assert len(a["checked"]) == 1 and not a["moved"]


# ------------------------------------------------------------------- resolving the target
def test_a_caution_resolves_to_its_own_paragraph_and_stops_at_the_next(tmp_path):
    body = ("**One hundred and third: first heading.**\n\n" + LIST
            + "\n**One hundred and fourth: second heading.**\n\n* **Delta.** elsewhere\n")
    block = bc._caution_block(103, context(tmp_path, body))
    items, _ = bc.bullets_in(block)
    assert len(items) == 3 and "Delta" not in " ".join(items)


def test_a_numbered_section_resolves_within_its_own_document():
    doc = "## 6. Other\n\n* **Wrong.** no\n\n## 7. Right\n\n" + LIST + "\n## 8. After\n"
    block = bc._section_block(doc, 7)
    items, _ = bc.bullets_in(block)
    assert len(items) == 3 and "Wrong" not in " ".join(items)


def test_a_symbol_resolves_to_the_attribute_comment_above_its_binding():
    module = "#: * `ONE` is one\n#: * `TWO` is two\nTHING = ('a',)\n"
    block = bc._symbol_block("m.THING", {"src/m.py": module})
    assert bc.bullets_in(block)[0] == ["`ONE` is one", "`TWO` is two"]


def test_a_symbol_bound_in_two_modules_resolves_to_neither():
    """Two bindings make the citation ambiguous, and a tool that picked one of them would be
    inventing the answer — `prose_pins`' collision rule, one subject over."""
    both = {"src/a.py": "#: * one\nTHING = ()\n", "src/b.py": "#: * two\nTHING = ()\n"}
    assert bc._symbol_block("THING", both) is None


def test_a_function_docstring_is_a_symbols_block_too():
    module = 'def thing():\n    """Head.\n\n    * one item\n    * two item\n    """\n'
    block = bc._symbol_block("m.thing", {"src/m.py": module})
    assert bc.bullets_in(block)[0] == ["one item", "two item"]


# ------------------------------------------------------------------------- finding the anchor
def test_a_quotation_after_the_citation_is_the_anchor():
    found = bc.anchor_after('x ' + cite("second") + ' — "the beta claim" — y', 12)
    assert found and found[0] == "the beta claim" and found[2] == "quotation"


def test_a_quotation_beats_a_code_span_even_when_the_span_is_nearer():
    """A code span may be the citing sentence's own subject rather than anything the item
    says; a quotation is a deliberate act of copying. Both are needed —
    `browser_launcher.py`'s only anchor is a code span — so the stronger one wins."""
    found = bc.anchor_after('here `some_symbol` and then "the real quotation" ends', 0)
    assert found[0] == "the real quotation" and found[2] == "quotation"


def test_a_short_code_span_is_a_coincidence_and_not_an_anchor():
    """`§7`, `IJ` and `:88` occur in half the items in this repository."""
    assert bc.anchor_after(" `§7` and nothing else at all here", 0) is None


def test_the_anchor_is_looked_for_forward_only():
    """Backwards is where the TARGET sits, and a symbol target is a code span four characters
    in front of its own citation. A symmetric window makes every symbol citation its own
    anchor and the check vacuous."""
    text = "`executer.ROW_DECLARATIONS`' " + cite("first") + " and no evidence follows it"
    assert bc.anchor_after(text, text.index(NOUN) + len(NOUN)) is None


def test_a_quotation_in_the_next_paragraph_is_not_this_sentences_evidence():
    text = cite("first") + " here.\n\nAnd separately, \"a quotation over there\".\n"
    assert bc.anchor_after(text, text.index(NOUN) + len(NOUN)) is None


def test_a_quotation_that_wraps_across_a_line_is_still_one():
    """This repository wraps at about 96 characters and quotes freely, so most quotations
    cross a line. A pattern that refuses to cross one reads that as no evidence at all and
    falls through to whatever code span comes next — a real anchor replaced by a coincidence.
    `affine-fit.md:281` is the live site."""
    text = cite("second") + ' — *"neither can change a sampled\n> pixel"* — is wrong'
    found = bc.anchor_after(text, text.index(NOUN) + len(NOUN))
    assert found and found[0] == "neither can change a sampled pixel"


def test_the_reach_bounds_where_the_anchor_starts_and_not_how_much_text_is_read():
    """An earlier draft truncated the folded window to `ANCHOR_REACH` characters and cut a
    real quotation in half between its two quote marks, so the site read as carrying no
    anchor. The bound is on where evidence may begin."""
    filler = "x" * (bc.ANCHOR_REACH - 4)
    text = cite("first") + " " + filler + ' "a quotation that runs well past the bound" end'
    found = bc.anchor_after(text, text.index(NOUN) + len(NOUN))
    assert found and found[0] == "a quotation that runs well past the bound"


def test_an_anchor_beyond_the_reach_is_not_one():
    filler = "x" * (bc.ANCHOR_REACH + 20)
    text = cite("first") + " " + filler + ' "too far away to be evidence" end'
    assert bc.anchor_after(text, text.index(NOUN) + len(NOUN)) is None


def test_case_and_emphasis_are_not_disagreements():
    """An item opens with a capital and a sentence quoting a fragment of it mid-clause
    lowercases the first letter, so `rgb-stack-merge.md` §12's anchor differs from its own
    source in exactly one character."""
    assert bc._normalise("**The Fourth Rename**") == bc._normalise("the fourth rename")


# ------------------------------------------------------------------------------ the clauses
def planted(kind, tmp_path=None):
    """One synthetic corpus per clause, so each is plantable alone."""
    doc = "## 7. Right\n\n" + LIST + "\n"
    if kind == "holds":
        return audit(doc + "§7's " + cite("second") + ' — "Beta holds the second claim" — ok\n')
    if kind == "moved":
        return audit(doc + "§7's " + cite("third") + ' — "Beta holds the second claim" — no\n')
    if kind == "nowhere":
        return audit(doc + "§7's " + cite("third") + ' — "a phrase in no item at all" — no\n')
    if kind == "unresolved":
        return audit(doc + "§9's " + cite("first") + ' — "Alpha holds the first claim" — no\n')
    if kind == "unanchored":
        return audit(doc + "§7's " + cite("second") + " and nothing quoted anywhere near\n")
    raise AssertionError(kind)


def test_a_citation_whose_quotation_is_in_the_item_it_names_is_green():
    a = planted("holds")
    assert len(a["checked"]) == 1 and not a["moved"]
    assert tags(a, floor=0, debt={}) == set()


def test_a_citation_counting_to_the_wrong_item_fires_moved_and_says_which_one():
    a = planted("moved")
    assert tags(a, floor=0, debt={}) == {"moved"}
    assert a["moved"][0].elsewhere == 2
    assert "it is bullet 2 of that list" in bc.findings(a, floor=0, debt={})[0]


def test_a_quotation_in_no_item_of_the_list_fires_moved_with_no_second_home():
    a = planted("nowhere")
    assert tags(a, floor=0, debt={}) == {"moved"}
    assert a["moved"][0].elsewhere is None
    assert "holds it nowhere" in bc.findings(a, floor=0, debt={})[0]


def test_a_target_that_resolves_to_no_list_fires_unresolved_alone():
    a = planted("unresolved")
    assert tags(a, floor=0, debt={}) == {"unresolved"}


def test_a_citation_quoting_nothing_fires_unanchored_alone():
    a = planted("unanchored")
    assert tags(a, floor=0, debt={}) == {"unanchored"}


def test_the_resolution_is_reported_before_the_anchor_so_a_dangling_target_is_not_hidden():
    """Both halves are wrong here. Reversed, `unanchored:` reported and stopped — which is how
    the two sites #216 found pointing at a section that does not exist survived a green run of
    an earlier draft."""
    a = audit("## 7. Right\n\n" + LIST + "\n§9's " + cite("first") + " with nothing quoted\n")
    assert tags(a, floor=0, debt={}) == {"unresolved"}


def test_a_ruled_file_is_excluded_from_every_hard_clause_and_pinned_in_both_directions():
    a = planted("moved")
    debt = {"docs/synthetic.md": (1, "ruled by a test")}
    assert tags(a, floor=0, debt=debt) == set(), "the finding is spent against the pin"
    assert tags(a, floor=0, debt={"docs/synthetic.md": (2, "ruled")}) == {"debt"}
    assert "debt paid" in " ".join(bc.findings(a, floor=0,
                                               debt={"docs/synthetic.md": (2, "r")}))


def test_a_debt_that_grows_is_a_finding_too():
    a = audit("## 7. Right\n\n" + LIST + "\n"
              + "§7's " + cite("third") + ' — "Beta holds the second claim" — no\n'
              + "§7's " + cite("first") + ' — "Gamma holds the third claim" — no\n')
    out = bc.findings(a, floor=0, debt={"docs/synthetic.md": (1, "ruled")})
    assert tags(a, floor=0, debt={"docs/synthetic.md": (1, "ruled")}) == {"debt"}
    assert any(f.startswith("debt grew") for f in out)


def test_a_dead_pin_over_a_file_with_nothing_owed_fires_debt_paid():
    """An unread pin is how a debt stops being one — `line_citations.DRIFT_DEBT`'s rule."""
    a = planted("holds")
    assert tags(a, floor=0, debt={"docs/synthetic.md": (1, "ruled")}) == {"debt"}


def test_the_population_floor_catches_a_pattern_that_has_stopped_matching():
    """A regex edit that silently stops matching leaves every other clause green."""
    a = planted("holds")
    assert "population" in tags(a, floor=99, debt={})


def test_a_ticket_body_is_counted_rather_than_dropped():
    """`measuring.md`'s rule that a sweep asserting an absence owes a count of what it read.
    A GitHub issue is not reachable from a clone with no network, so the NOTE is the whole of
    what can be said — and it is never in the exit code."""
    a = audit("#172's " + cite("last") + ' — "some quotation from it" — settled\n')
    assert len(a["ticket"]) == 1 and not a["checked"]
    note = [f for f in bc.findings(a, floor=0, debt={}) if f.startswith("NOTE")]
    assert note and "NOTE 1 citation(s) point into a GitHub issue body" in note[0]
    assert "all 1 are anchored" in note[0]


def test_an_anchored_citation_naming_no_target_is_counted_and_not_complained_about():
    a = audit("The " + cite("fifth") + ' — *"a quotation from wherever it is"* — settled\n')
    assert len(a["unnamed"]) == 1
    assert tags(a, floor=0, debt={}) == set()


def test_a_position_counted_from_the_back_is_checked_like_any_other():
    a = audit("## 7. Right\n\n" + LIST + '\n§7\'s ' + cite("last")
              + ' — "Gamma holds the third claim" — ok\n')
    assert len(a["checked"]) == 1 and not a["moved"]


def test_the_plural_spelling_is_read():
    a = audit("## 7. Right\n\n" + LIST + "\n§7's two last " + cite("second", plural=True)
              + " and nothing quoted\n")
    assert len(a["all"]) == 1


# -------------------------------------------------------------------------- the real tree
def test_the_real_tree_fires_nothing(capsys):
    """The live green, end to end through `main` — the seam and the wiring, because
    `docs/agents/testing-instruments.md` records that `bad = []` and `return 0` in `main`
    survive every test of the seam alone."""
    assert bc.main(["--check"]) == 0


def test_the_real_tree_carries_more_citations_than_the_floor():
    a = bc.audit()
    assert len(a["all"]) >= bc.POPULATION_FLOOR
    assert a["checked"], "a run that checks nothing is a run with no oracle"


def test_the_one_ruled_file_is_the_loops_own_prompt_and_it_still_owes_one():
    """The single live `RULED` entry. It is the file the Ralph harness refuses to let the loop
    edit, so the debt cannot be paid by the process that reads it — and if somebody with the
    permission pays it, `debt paid` says so."""
    assert set(bc.RULED) == {".claude/ralph/PROMPT.md"}
    a = bc.audit()
    owed = [c for c in a["unanchored"] if c.path == ".claude/ralph/PROMPT.md"]
    assert len(owed) == bc.RULED[".claude/ralph/PROMPT.md"][0]


def test_the_defect_181_left_behind_is_the_one_this_tool_checks():
    """`browser_launcher.py` cites `executer.ROW_DECLARATIONS` by position and quotes
    `label -> argument`, which is what that block's first entry opens with. This is the site
    #181's five were rewritten away from, kept as the live specimen."""
    a = bc.audit()
    here = [c for c in a["checked"]
            if c.path == "src/pyfiji/ij1/browser_launcher.py"]
    assert len(here) == 1
    assert here[0].kind == "symbol" and here[0].target == "executer.ROW_DECLARATIONS"
    assert here[0].anchor == "label -> argument"


def test_this_test_module_cannot_be_its_own_hit():
    """The property, asserted rather than remembered: every fixture above is joined at run
    time, so the file's own bytes contain no citation for the sweep to find. This is the
    check `tests/test_prose_pins.py` did not have until the commit that landed it put eleven
    fixtures into the corpus at once."""
    rel = "tests/test_bullet_citations.py"
    text = open(ROOT / rel, encoding="utf-8").read()
    assert list(bc.CITE.finditer(text)) == []


@pytest.mark.parametrize("path", sorted(bc.RULED))
def test_every_ruled_path_is_still_in_the_tree(path):
    """A pin naming a file nobody can find is a ruling about nothing."""
    assert (ROOT / path).exists()


def test_prefilter_and_incremental_line_numbers_handle_case_and_multi_hits():
    """Prefilter handles uppercase hits and incremental line tracking matches direct counting."""
    word = "BUL" + "LET"
    text = (
        "plain intro\n"
        "§3's FIR" + f"ST {word} quotes \"alpha beta\".\n"
        "middle line\n"
        "another line\n"
        "§3's la" + f"st {word.lower()}s quotes \"gamma delta\".\n"
    )
    found = bc.citations(pairs=[("none.md", "no hit here"), ("a.md", text)])
    assert [(c.path, c.line, c.position) for c in found] == [("a.md", 2, 1), ("a.md", 5, -1)]
    assert [c.anchor for c in found] == ["alpha beta", "gamma delta"]
