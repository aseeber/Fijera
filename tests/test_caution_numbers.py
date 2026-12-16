"""`CONTEXT.md`'s caution numbers, and the gate that reads them.

[#159](https://github.com/aseeber/PyFiji/issues/159). `tools/caution_numbers.py` is the mechanism;
this is what runs it. `tests/test_claim_audit.py`'s three tiers, because the two tools share a
failure mode and it is not the obvious one: **a sweep whose pattern matches nothing passes tier 1
for the wrong reason and stays green forever.**

1. **The tree agrees with itself** — the census matches the file, every citation resolves or is
   admitted with a reason, and the figures this tool's own docstring states are the tool's output.
2. **The instrument works** — the parser is fired at every spelling the file uses *and* at the two
   that broke the hand counts, and `findings()` is fired at planted defects in both directions: a
   new duplicate, a new gap, a new dangling citation, and a census entry that has gone dead.
3. **Nothing dropped out of the walk** — the headings the tool declines to read as definitions, the
   phrases it declines to read as citations, and the files it cannot decode are each *counted*
   rather than silently omitted (`docs/agents/measuring.md`'s rule that a filter in the walk
   becomes a silence in the output).

The sharpest test here is `test_case_is_not_the_axis`. The recorded diagnosis for the 73-against-80
disagreement is case, so the assertion is that folding the case of the whole file changes **no**
number this tool prints — which is only true because nothing is keyed by an ordinal's spelling.

**[#184](https://github.com/aseeber/PyFiji/issues/184) took the live witness out of the tree**, and
two tests here say so rather than going quiet. No ordinal is spelled two ways in `CONTEXT.md` any
more, so folding its case would pass over a file that never had such a pair, and
`test_case_is_not_the_axis` plants the pair itself now. The ambiguous-citation list is empty because
the renumber is done,
which reads identically to it being empty because the query broke, so that test fires the derivation
at a planted duplicate instead of at the tree.

**[#183](https://github.com/aseeber/PyFiji/issues/183) took the second one**, and the same rule
applies: the dangling-citation list is empty because 46 citations were paid off, so
`test_a_citation_of_a_dead_ordinal_is_a_finding_with_nothing_to_admit_it` plants a citation of a
dead ordinal rather than trusting an empty list. It also left a *positive* measurement to hold —
that a bare ticket tag never names the caution its number would — asserted over all fourteen
numbers where the two identifier spaces met.

**[#218](https://github.com/aseeber/PyFiji/issues/218) took the third, and it is the one that took
a test with it.** Converting all 35 tags to the link form empties the population that measurement
was taken over, so `test_a_tag_is_a_ticket_and_never_the_ordinal_it_shares_a_number_with` retires
rather than going quiet, along with the two pins it read. What replaces it is not one assertion but
three, because the conversion moved the hazard rather than removing it: the tag notation is held
empty (`test_the_tag_namespace_is_gone_and_the_link_form_is_checked`), and the link notation states
its number twice, so the two statements are read against each other over all 277 of them. A number
that resolves to the wrong thing is silent; a link that opens the wrong issue is not.
"""
from __future__ import annotations

import dataclasses
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import caution_numbers as cnum

REPO = pathlib.Path(__file__).resolve().parent.parent


def spelled(text: str) -> str:
    """The word `caution`, written `~aution` in this file's source — so a fixture is not a citation.

    `caution_numbers` reads every **tracked** file, and this file is tracked, so a fixture that
    spells a citation the way a document spells it *is* one as far as the walk is concerned.
    That is priced rather than forbidden here, and the price is in `CLAIMS`' own comment: the
    citation totals are deliberately not pinned, because a tool, its test and its findings doc all
    quote the forms as examples and the walk cannot tell a sentence about the notation from a
    sentence using it. So a fixture citing a **defined** ordinal costs nothing.

    [#215](https://github.com/aseeber/PyFiji/issues/215) is the ticket where that stops being true.
    Its whole subject is *how many* citations reach the word across something other than whitespace,
    and a fixture below spelling one of those three forms would be counted in the answer — the file
    would be evidence for its own measurement. `tests/test_prose_pins.py` has `tick()`,
    `tests/test_range_citations.py` and `tests/test_line_citations.py` have `spelled()`, and
    `tools/redaction_sweep.py` spells its search terms in halves *"so this file is not its own first
    hit"*. Excluding this path from `_tracked()` is the fix all of them refuse: exempting the sweep
    from the sweep hides a defect in the file nobody else checks.

    Only the `c` moves, and only at run time: every fixture keeps its shape and every assertion is
    unchanged, because what the reader is handed is identical either way. **Docstrings here keep
    their real spelling on purpose** — the ones that cite are citations, the tool is supposed to
    read them and pass, and silencing them would be testing the sweep by removing its input.
    """
    return text.replace("~aution", "caution")


@pytest.fixture(scope="module")
def audit() -> cnum.Audit:
    return cnum.audit()


# --------------------------------------------------- 1. the tree agrees with itself
def test_the_check_is_green_and_the_census_is_why(audit: cnum.Audit):
    """Every duplicate, gap and dangling citation is admitted with a reason beside it.

    The message is the report, because *"caution_numbers failed"* would send the next person to
    read this test rather than the sentence that dangles.
    """
    assert not cnum.findings(audit), "\n" + cnum.report(audit)


def test_the_censuses_are_alive(audit: cnum.Audit):
    """A census entry that no longer describes the file is the defect one level up.

    `command_survey.MECHANISM_NAMES` had both of its ratchets fire on one commit, which is the
    precedent: a paid mechanism could not be quietly kept and a new one could not be quietly
    introduced. Same here, and the direction that matters is the one nobody remembers to check.
    """
    assert not audit.duplicates, (
        f"an ordinal is defined twice and there is no census to admit it: "
        f"{ {o: [d.where() for d in ds] for o, ds in audit.duplicates.items()} }")
    assert not audit.unresolvable, (
        f"a citation names an ordinal this file defines nowhere and there is no census to admit "
        f"it: { {o: [c.where() for c in cs] for o, cs in audit.unresolvable.items()} }. #183 paid "
        f"off 46 and nine of them meant a caution their ordinal never named, so read the sentence")
    assert set(audit.gaps) == set(cnum.KNOWN_GAPS)


def test_every_figure_this_tool_writes_down_is_its_own_output(audit: cnum.Audit):
    """`CONTEXT.md`'s hundred-and-first caution, applied to the tool that serves it.

    Both directions. A pinned value that has moved is caught by `--check`; a pinned value whose
    sentence has gone is caught here, because a pin nobody has to edit when the prose changes is a
    count nothing reads wearing a different hat.

    **The pin is the phrase, not the number**, which is #152's exception applied to this file: a
    bare `str(value) in docstring` passes for the wrong reason, and did — `88` was satisfied by the
    `caution #88` two sections away, so the pin was green while the docstring said nothing about 88
    distinct ordinals at all. A claim naming a value *inside its own sentence* carries its own
    oracle; a loose number in a long docstring does not.
    """
    prose = re.sub(r"\s+", " ", cnum.__doc__ or "")
    for name, claim in cnum.CLAIMS.items():
        live = claim["of"](audit)
        assert live == claim["value"], (
            f"{name} ({claim['says']}) is {live}, pinned {claim['value']}")
        assert str(claim["value"]) in claim["in_prose"], f"{name}'s phrase omits its own number"
        assert claim["in_prose"] in prose, (
            f"{name} is pinned at {claim['value']} and the docstring no longer says "
            f"*{claim['in_prose']}* — delete the pin or restore the sentence")


def test_the_three_frames_account_for_every_definition(audit: cnum.Audit):
    """No definition uses a frame the docstring does not name.

    This is the assertion the ticket's *"both heading spellings"* would have failed: the spaced
    `**One hundred and Nth:` frame holds every caution from the hundredth on, and a reader who
    trusted a two-frame spec would have counted 85 and stopped at the ninety-ninth.
    """
    lowercase = [d for d in audit.definitions if d.spelling.islower()]
    spaced = [d for d in audit.definitions if " " in d.spelling]
    bare = [d for d in audit.definitions if not d.spelling.islower() and " " not in d.spelling]
    assert len(lowercase) + len(spaced) + len(bare) == len(audit.definitions)
    assert lowercase and spaced and bare, "a frame has emptied out; the docstring names three"
    assert max(d.ordinal for d in spaced) == audit.span[1], (
        "the highest caution is no longer in the spaced frame — check which frame a new one used")


def test_a_gap_is_a_dead_number_and_next_is_the_only_free_ordinal(audit: cnum.Audit):
    """`--next` answers with one number, and it is never one of the gaps.

    Two of the seven were cited until [#183](https://github.com/aseeber/PyFiji/issues/183), and it
    re-pointed the citations rather than filling the ordinals: filling one is how a pointer stops
    dangling and starts resolving to the wrong thing. A dangling pointer is loud; a wrong one is
    not, which is the hundred-and-thirty-sixth caution.
    """
    assert audit.next_ordinal == audit.span[1] + 1
    assert audit.next_ordinal not in audit.gaps
    assert not set(audit.gaps) & set(audit.by_ordinal), "a gap is defined; it is not a gap"
    assert all(cnum.KNOWN_GAPS[g] for g in audit.gaps), (
        "a dead ordinal with no reason beside it")


def test_nothing_is_ambiguous_and_the_oracle_still_works_when_something_is(audit: cnum.Audit):
    """The renumber job's oracle has to be complete, or it is not an oracle.

    #159 ruled renumbering the 80-83 block out of scope and asked this tool to be what tells
    anybody doing it whether they succeeded; [#184](https://github.com/aseeber/PyFiji/issues/184)
    did it, so the live answer is **nothing**. The derivation is therefore fired at a planted
    duplicate instead of at the tree — a list that is empty because the job is done and a list that
    is empty because the query broke read exactly alike, and this is the difference.

    81 is planted rather than a free ordinal because the point is the *citations*: the 81st still
    has three, and every one of them has to arrive on the list. #184 read seven there and moved
    four of them onto the 130th.
    """
    assert not audit.ambiguous, "an ordinal resolves to two cautions again"

    twin = cnum.Definition(81, "Eighty-first", 9999)
    planted = dataclasses.replace(audit, definitions=[*audit.definitions, twin])
    assert set(planted.ambiguous) == {81}
    assert {(c.path, c.line) for c in planted.ambiguous[81]} == \
        {(c.path, c.line) for c in audit.citations if c.ordinal == 81}
    assert len(planted.ambiguous[81]) == 3, "a planted duplicate must gather every citer, not one"


# --------------------------------------------------- 2. the instrument works
@pytest.mark.parametrize("phrase,expected", [
    ("Ninth", 9),                              # the bare capitalised frame's first
    ("Twelfth", 12),
    ("Twenty-first", 21),
    ("eighty-sixth", 86),                      # `**The Nth caution:`, lowercase
    ("ninetieth", 90),
    ("Ninety-ninth", 99),
    ("One hundredth", 100),                    # the spaced frame
    ("One hundred and first", 101),
    ("One hundred and sixth", 106),
    ("hundred-and-sixth", 106),                # the same ordinal, hyphenated, as prose spells it
    ("The sixteenth", 16),                     # the article is peeled by the frame, not the parser
    ("eightieth", 80),                         # the lowercase frame's, and the only one left:
    ("One hundred and thirty-third", 133),     # #184 renumbered its capitalised twin away
])
def test_the_parser_reads_every_spelling_the_file_uses(phrase: str, expected: int):
    assert cnum.parse_ordinal(phrase) == expected


@pytest.mark.parametrize("phrase", ["So the habit is", "And the honest half", "hundred", "one",
                                    "the", "third instance answers a second question", "Sample",
                                    "twenty", "ninety", "One hundred hundredth"])
def test_the_parser_refuses_what_is_not_one_ordinal(phrase: str):
    """The last three were added by the mutation pass, and each is a real distinction.

    `twenty` and `ninety` are in `_PREFIX` and not in `_STANDALONE` on purpose: *the twentieth
    caution* is English and the same phrase without its `-eth` is not, so a tens word standing
    alone is not an ordinal.
    And `One hundred hundredth` is the guard that stops a base of 100 from being added to a
    value of 100 — the answer would be 200, which is worse than a refusal.
    """
    assert cnum.parse_ordinal(phrase) is None


def test_the_conjoined_citation_yields_two_ordinals_and_the_plural_is_why_it_hid():
    """*"`CONTEXT.md`'s twelfth and forty-second cautions"* is two readers, not one.

    Four sites in the tree spell it this way, and the word is **plural**. A pattern anchored on
    `caution\\b` misses them outright — this tool's own first draft did, and reported 392 citations
    where there are 400 — and one anchored on a bare `caution` sees only the second ordinal. Both
    readings are wrong in different directions, which is why the plural is asserted here and not
    left to the tree.
    """
    assert cnum.parse_ordinals("twelfth and forty-second") == [12, 42]
    assert cnum.parse_ordinals("twenty-sixth and twenty-eighth") == [26, 28]
    assert cnum.parse_ordinals("One hundred and first") == [101], "the joiner is inside this one"
    assert cnum.parse_ordinals("second and Fiji") == []

    planted = REPO / "docs" / "wayfinder" / "duplicate.md"          # a real conjoined site
    a = cnum.audit([str(planted.relative_to(REPO)).replace("\\", "/")])
    conjoined = [c for c in a.citations if c.form == "conjoined"]
    assert sorted(c.ordinal for c in conjoined) == [12, 42]


#: One fixture per way of reaching the word, with the `c` deferred by `spelled`. Every marker the
#: tree actually uses is here — a bare `#`, this repo's `#:`, a JavaScript `//` (two of the tools
#: that cite `CONTEXT.md` are `.js`), a blockquote's `>` and a bullet's `*` — because #215's body
#: names two of the five and the other three are what made its table of four a table of eight.
GAP_FIXTURES = [
    ("plain",        "the twelfth ~aution says so", 12),
    ("plain",        "the twelfth\n~aution says so", 12),        # a wrap with nothing continuing it
    ("continuation", "    # the twelfth\n    # ~aution says so", 12),
    ("continuation", "#: the twelfth\n#: ~aution says so", 12),
    ("continuation", "// the twelfth\n// ~aution says so", 12),
    ("continuation", "> the twelfth\n> ~aution says so", 12),
    ("continuation", "* the twelfth\n* ~aution says so", 12),
    ("continuation", "    # the twelfth**\n    # ~aution says so", 12),   # both, and the wrap wins
    ("emphasis",     "the **twelfth** ~aution says so", 12),
    ("emphasis",     "the *twelfth*\n~aution says so", 12),      # emphasis finishing a line
    ("emphasis",     "the `twelfth` ~aution says so", 12),
    ("hyphenated",   "the twelfth-~aution shape", 12),
    ("hyphenated",   "the hundred-and-thirty-second-~aution shape", 132),
]


@pytest.mark.parametrize("form,fixture,ordinal", GAP_FIXTURES,
                         ids=[f"{f}-{i}" for i, (f, _t, _o) in enumerate(GAP_FIXTURES)])
def test_the_gap_reads_every_form_the_census_could_not_see(form: str, fixture: str, ordinal: int):
    """Three of these four forms were absent from the census until #215, and none was rare.

    The failure direction is the quiet one. A citation the pattern cannot match is not reported as
    unreadable, it is reported as *not there* — so the renumber oracle reads complete while it is
    short, and the count in a findings doc that says how short goes stale with nothing to catch it.
    """
    m = cnum.CITATION.search(spelled(fixture))
    assert m, f"the {form} form is invisible again"
    assert cnum.parse_ordinals(m.group(1)) == [ordinal]
    assert cnum.gap_form(m.group("gap")) == form


@pytest.mark.parametrize("form,fixture", [
    ("plain", "CONTEXT.md's 31st ~aution"),
    ("continuation", "    # CONTEXT.md's 31st\n    # ~aution"),
    ("emphasis", "CONTEXT.md's **31st** ~aution"),
    ("hyphenated", "CONTEXT.md's 31st-~aution shape"),
])
def test_the_digit_form_has_the_same_gap_as_the_word_form(form: str, fixture: str):
    """`CITATION_DIGITS` had the identical hole and **0 sites in it**, so this is the forward half.

    #215 measured no digit citation in any of the three forms and widened the pattern anyway. The
    reason is that the two patterns diverging is a defect nobody would find: the next person to
    hyphenate a digit citation would not get a finding, they would get a silence, and the census
    would be short by one with a green check beside it.
    """
    m = cnum.CITATION_DIGITS.search(spelled(fixture))
    assert m and m.group(1) == "31"
    assert cnum.gap_form(m.group("gap")) == form


@pytest.mark.parametrize("fixture", [
    "the twelfth\n\n~aution is a different paragraph",
    "    # the twelfth\n    #\n    # ~aution is a different paragraph",
    "the twelfth.\n~aution: a new sentence that opens with the word",
    "the twelfth\ndoes something here, so\n~aution is two lines away",
])
def test_a_paragraph_boundary_is_not_a_gap(fixture: str):
    """The direction a widening pays for its findings with: inventing citations.

    `\\s+` crosses a blank line, so the first fixture matched **before** #215 as well — nothing in
    the tree was written that way, which is why nobody knew. `_WRAP` admits exactly one newline, so
    an ordinal ending one paragraph and a `~aution` opening the next is two sentences again. The
    third fixture is the one a reader would write, and the full stop is what separates it; the
    fourth is the same boundary without any punctuation at all.
    """
    assert not cnum.CITATION.search(spelled(fixture)), (
        "a gap that swallows a paragraph turns two sentences into a citation, and a wrong pointer "
        "is quieter than a missing one")


def test_the_gap_may_not_be_empty():
    """The mutation pass's one survivor, and the tree could never have been its witness.

    Relaxing `_SEP+` to `_SEP*` lets the gap match nothing at all, so an ordinal typed hard up
    against the word resolves — ordinal 1 from `one`, ordinal 12 from `twelfth`. Measured over
    `git ls-files`, that mutant gains **0 matches** — nobody has written the typo — which is
    exactly why the suite stayed green with it live and why the fixture has to make the claim
    the tree cannot. #159's own note has the other half of this: a surviving mutant can mean the
    line does nothing *or* that nothing checks it, and only reading it tells you which.

    **This docstring's first draft spelled the example out and the ratchet caught it**, which is
    the sharpest case of the hazard `spelled()` exists for: the example was a citation of an
    ordinal `CONTEXT.md` does not define, so a paragraph about an invisible citation form landed
    a *dangling* one. Ordinals are named in digits above for that reason.
    """
    assert not cnum.CITATION.search(spelled("one~aution")), "an empty gap is not a citation"
    assert not cnum.CITATION.search(spelled("the twelfth~aution"))
    assert not cnum.CITATION_DIGITS.search(spelled("CONTEXT.md's 31st~aution"))
    assert cnum.CITATION.search(spelled("the twelfth ~aution")), "and the control still matches"


def test_the_widening_lost_nothing_the_old_pattern_could_see(audit: cnum.Audit):
    """The bound on `_WRAP` narrows as well as widens, so the narrowing is measured over the tree.

    #215's whole argument is that an unseen citation reads as absent. A widening that quietly drops
    one while gaining twenty-six would be the same defect wearing the ticket's own clothes, so the
    pre-#215 pattern is rebuilt here **from the module's own vocabulary** — it cannot drift from
    `CITATION` — and every match it finds has to still be found at the same offset.
    """
    before = re.compile(
        rf"\b((?:{cnum._ANY_WORD})(?:{cnum._JOIN}(?:{cnum._ANY_WORD})){{0,7}})\s+cautions?\b",
        re.I)
    before_digits = re.compile(r"\b(\d{1,3})(?:st|nd|rd|th)\s+cautions?\b", re.I)
    # Every pattern above ends in `cautions?\b` under `re.I`; `_caution_windows` uses the same
    # engine and flag (never `str.lower()`, which folds Turkish `İ`/`ı` differently) and steps back
    # past any unbounded `\s+` gap plus ten newlines, covering both `old` and `new` exactly.
    checked = 0
    for rel in cnum._tracked():
        try:
            text = (REPO / rel).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        checked += 1
        windows = cnum._caution_windows(text)
        if not windows:
            continue
        for old, new in ((before, cnum.CITATION), (before_digits, cnum.CITATION_DIGITS)):
            now = {m.start() for lo, hi in windows for m in new.finditer(text, lo, hi)}
            for lo, hi in windows:
                for m in old.finditer(text, lo, hi):
                    assert m.start() in now, (
                        f"{rel}:{text[:m.start()].count(chr(10)) + 1} was a citation before #215 and "
                        f"is not one now: {m.group(0)!r}")
    assert checked == audit.files_read


def test_every_citation_the_census_could_not_see_is_a_live_reader(audit: cnum.Audit):
    """26 arrived at once and **none of them moved a pin**, which is not what the ticket expected.

    #215 predicted that widening would move `CLAIMS` and named `dangling` — a form the census
    cannot see could perfectly well be citing a dead ordinal, and that is the shape of the nine
    citations #183 paid off. Measured, every one of them names an ordinal `CONTEXT.md` defines
    exactly once, so the pins held and only the printed totals grew. Asserted here rather than
    stated, because *it happened to be true this time* is worth nothing next time.
    """
    hidden = audit.once_hidden
    assert hidden, "no citation reaches the word across anything but whitespace — has `_GAP` gone?"
    assert sum(len(cs) for cs in audit.by_gap.values()) == len(audit.citations)
    dead = [c.where() for c in hidden if c.ordinal in audit.unresolvable]
    twice = [c.where() for c in hidden if c.ordinal in audit.ambiguous]
    assert not dead and not twice, (
        f"a citation this census could not see before #215 does not resolve: {dead + twice}. It "
        f"was a defect for as long as the form was invisible and nobody could have known")


def test_the_report_names_every_site_the_hand_reads_had_to_find(audit: cnum.Audit):
    """The six sites two tickets found by tripping over them, now derived instead.

    Four are #215's own table and two are the pair
    [#184](https://github.com/aseeber/PyFiji/issues/184) re-pointed by hand while leaving the
    pattern alone. Every one of them had to be discovered by a
    human noticing a sentence; the assertion is that the report now contains them without anybody
    reading a file, which is the difference between a census and a recollection.
    """
    text = cnum.report(audit)
    for c in audit.once_hidden:
        assert c.where() in text, f"{c.where()} is in the census and not in the report"
    found = {c.path for c in audit.once_hidden}
    for named in ("docs/wayfinder/slice-readers.md", "src/pyfiji/ij1/image_plus.py",
                  "tools/new_image_survey.py", "tools/run_order_tiers.py",
                  "tools/samples_survey.py", "tools/write_census.py"):
        assert named in found, (
            f"{named} carried a citation #215 or #184 found by hand and the census no longer sees "
            f"it. If the sentence was rewritten, say so here; if the pattern narrowed, that is the "
            f"defect #215 exists to stop")


def test_the_definition_reader_is_line_anchored_and_reads_a_blockquote():
    """The numbering note's own corrections are quoted, and a correction can define a caution.

    The `>` prefix is therefore part of the frame. And the anchor is the start of a line, because
    every reference in this file's prose — *"the sixteenth caution says"* — would otherwise be read
    as a definition.
    """
    text = spelled(
        "**Ninth: a definition.**\n"
        "> **The tenth ~aution: quoted, and still a definition.**\n"
        "The eleventh ~aution says something, which is a reference and not a heading.\n"
        "**One hundred and twelfth: the spaced frame.**\n"
        "**So the habit is: not an ordinal at all.**\n")
    defs, rejected = cnum.definitions(text)
    assert [d.ordinal for d in defs] == [9, 10, 112]
    assert [phrase for _line, phrase in rejected] == ["So the habit is"]


def _planted(a: cnum.Audit, **changes) -> cnum.Audit:
    return dataclasses.replace(a, **changes)


def test_a_new_duplicate_is_a_finding(audit: cnum.Audit):
    extra = cnum.Definition(95, "Ninety-fifth", 9999)
    problems = cnum.findings(_planted(audit, definitions=[*audit.definitions, extra]))
    assert any("NEW DUPLICATE: 95" in p for p in problems)
    assert any(f"{audit.next_ordinal} is next" in p for p in problems), (
        "the finding has to say where to go instead")


def test_a_new_gap_is_a_finding(audit: cnum.Audit):
    kept = [d for d in audit.definitions if d.ordinal != 95]
    problems = cnum.findings(_planted(audit, definitions=kept))
    assert any("NEW GAP: nothing defines 95" in p for p in problems)


def test_a_new_dangling_citation_is_a_finding(audit: cnum.Audit):
    planted = cnum.Citation(38, "docs/invented.md", 1, "thirty-eighth", "words")
    kept = [d for d in audit.definitions if d.ordinal != 38]
    problems = cnum.findings(_planted(audit, definitions=kept,
                                      citations=[*audit.citations, planted]))
    assert any("CITATION TO NOTHING" in p and "38" in p for p in problems)


def test_a_citation_of_a_dead_ordinal_is_a_finding_with_nothing_to_admit_it(audit: cnum.Audit):
    """A citation of a gap is a defect now, and there is no count that can make it acceptable.

    This test used to read its expected number off `CITED_GAPS` — the census
    [#183](https://github.com/aseeber/PyFiji/issues/183) deleted. It replaced *what is the admitted
    count* with *is there one at all*, which is the only question left: filling a gap is how a
    pointer stops dangling and starts resolving to the wrong caution.
    """
    planted = cnum.Citation(26, "docs/invented.md", 1, "twenty-sixth", "words")
    problems = cnum.findings(_planted(audit, citations=[*audit.citations, planted]))
    assert any("CITATION TO NOTHING" in p and "the 26 caution" in p for p in problems)
    assert any("Read the sentence, not the number." in p for p in problems), (
        "the finding has to say what the repair is, because the number is what misled the citer")


def test_a_dead_census_entry_is_a_finding_too(audit: cnum.Audit):
    """The direction a ratchet usually forgets: the file was fixed and the list was not."""
    filled = [*audit.definitions, cnum.Definition(26, "Twenty-sixth", 9999)]
    problems = cnum.findings(_planted(audit, definitions=filled))
    assert any("DEAD CENSUS" in p and "KNOWN_GAPS still reserves 26" in p for p in problems)
    assert any("check what every citation of it now resolves to" in p for p in problems), (
        "filling a dead ordinal has to warn about what its citations start resolving to")

    # There is no second or third direction to fire here any more. `KNOWN_DUPLICATES` and
    # `CITED_GAPS` each had a dead-entry clause, and #184 and #183 deleted the census rather than
    # emptying it, so each clause went with its dict — an empty dict leaves a branch that can never
    # fire and a list nobody has to edit, which is the defect one level up.
    for gone in ("KNOWN_DUPLICATES", "CITED_GAPS"):
        assert not hasattr(cnum, gone), (
            f"{gone} is back; a repeated ordinal and a citation of nothing are both meant to be "
            f"findings with nothing that can admit them")


def test_a_moved_claim_is_a_finding(audit: cnum.Audit, monkeypatch: pytest.MonkeyPatch):
    """Added by the mutation pass, and it was the only real hole it found in the ratchets.

    `test_every_figure_this_tool_writes_down_is_its_own_output` reads `CLAIMS` directly, so
    deleting the `CLAIM MOVED` branch from `findings()` left the suite green — `--check` would
    have stopped reporting a stale docstring while the test that reads the same table kept
    passing. Two readers of one table is not two checks of it.
    """
    moved = dict(cnum.CLAIMS)
    moved["definitions"] = {**moved["definitions"], "value": moved["definitions"]["value"] + 1}
    monkeypatch.setattr(cnum, "CLAIMS", moved)
    problems = cnum.findings(audit)
    assert any("CLAIM MOVED: definitions" in p for p in problems)
    assert any("Correct both, or delete the sentence" in p for p in problems)


def test_a_forward_citation_is_a_finding(audit: cnum.Audit):
    planted = cnum.Citation(199, "docs/invented.md", 1, "hundred and ninety-ninth", "words")
    problems = cnum.findings(_planted(audit, citations=[*audit.citations, planted]))
    assert any("FORWARD CITATION" in p for p in problems)


def test_case_is_not_the_axis(audit: cnum.Audit):
    """Fold the case of the whole file and not one number moves.

    The recorded diagnosis for the 73-against-80 disagreement is that a parser lowercased before
    matching. That is true and it is half of it: the defect is a set **keyed by the ordinal's
    spelling**, and case was only the spelling difference that happened to be there. Nothing here
    is keyed by spelling, so this holds — and it is the property that makes the count reproducible
    rather than the case-sensitivity the ticket asked for.

    **The witness is planted now, because #184 renumbered the live one out of the file.** No ordinal
    is spelled two ways in `CONTEXT.md` any more, so folding its case is a weaker test than it was:
    it would pass over a file with no such pair in it at all. The pair is therefore asserted
    directly, which is the assertion the tree used to make on this test's behalf.
    """
    assert cnum.parse_ordinal("Eightieth") == cnum.parse_ordinal("eightieth") == 80
    two = cnum.definitions("**Eightieth: a heading.**\n**eightieth: another one.**\n")[0]
    assert [d.ordinal for d in two] == [80, 80], "two spellings, two definitions, one value"

    text = (REPO / "CONTEXT.md").read_text(encoding="utf-8")
    for fold in (str.lower, str.upper):
        defs, _rejected = cnum.definitions(fold(text))
        assert len(defs) == len(audit.definitions)
        assert sorted(d.ordinal for d in defs) == sorted(d.ordinal for d in audit.definitions)


# --------------------------------------------------- 3. nothing dropped out of the walk
def test_every_heading_the_tool_declines_is_counted_and_none_of_them_is_an_ordinal(
        audit: cnum.Audit):
    """A dropped candidate must be a number in the output, not an omission.

    And the stronger half: each rejected heading is re-offered to the parser here, so a definition
    the frame reads and the parser refuses cannot hide inside the rejected pile.
    """
    assert audit.rejected, "no heading was rejected at all — has the frame stopped matching?"
    for line, phrase in audit.rejected:
        assert cnum.parse_ordinal(phrase) is None, f"CONTEXT.md:{line} `{phrase}` is an ordinal"


def test_every_phrase_the_citation_reader_declines_is_counted_and_is_not_a_citation(
        audit: cnum.Audit):
    """`and` joined the set in [#215](https://github.com/aseeber/PyFiji/issues/215), and was read.

    Widening the gap lets an article or a joiner reach the word across an emphasis marker, so
    `docs/wayfinder/the-numbers-and-their-readers.md`'s own sentence about the hidden forms —
    which names the word in italics — now matches the shape and parses to nothing. It is the same
    class as the `the` and the `one` already here: a bare vocabulary word standing next to the
    word, counted as noise rather than dropped.
    """
    for phrase in audit.unparsed:
        assert cnum.parse_ordinals(phrase) == [], f"`{phrase}` resolves and was counted as noise"
    assert set(audit.unparsed) <= {"the", "one", "and", "and the"}, (
        f"a new shape of unresolvable phrase: {sorted(set(audit.unparsed))} — read it before "
        f"widening this set, because a phrase counted as noise is a reader nobody sees")


def test_the_files_that_will_not_decode_are_reported_rather_than_dropped(audit: cnum.Audit):
    """Binary assets, and the count is in the report.

    `claim_audit` reads three suffixes and measured that as enough for a *claim*; the numbering's
    readers are wherever somebody wrote a sentence, including one inside a committed `.tsv`, so
    this walk has no suffix filter and the undecodable files are a number instead of a silence.
    """
    assert audit.files_read > 500, (
        f"only {audit.files_read} files read — is `git ls-files` working?")
    assert audit.undecodable, "no binary asset failed to decode — is the walk still unfiltered?"
    assert f"{len(audit.undecodable)} tracked file(s) would not decode" in cnum.report(audit)
    assert all(not (REPO / rel).suffix == ".md" for rel in audit.undecodable)


def test_the_ticket_form_is_counted_and_never_resolved(audit: cnum.Audit):
    """`cautions #88` names the ticket that produced a caution, which is the other namespace.

    It is the file's own early convention read back out: an unnumbered caution *carried* a bare
    parenthesised ticket number, and 14 of the 20 numbers tagged that way were also a defined
    ordinal. Resolving it would mean deciding which namespace the writer meant, so the tool counts
    it and stops — and that is unchanged by
    [#218](https://github.com/aseeber/PyFiji/issues/218), which emptied the tag notation and left
    this one alone. The eight sites spell the ticket *after* the word, where the numbering's own
    citations spell the ordinal before it, so the shape decides the space here without a link
    having to.
    """
    assert audit.ticket_form
    for path, _line, verbatim in audit.ticket_form:
        assert "#" in verbatim
        assert not any(c.path == path and c.verbatim == verbatim for c in audit.citations)
    assert "name a ticket instead" in cnum.report(audit)


def tag(*numbers: int) -> str:
    """A bare ticket tag, assembled at run time so this file cannot become its own fixture.

    `tag_lines` reads one named file — `CONTEXT.md` — so a tag spelled here is invisible to it
    today, and that is exactly the reason to defer the spelling rather than the reason not to.
    `prose_pins` and `range_citations` were both green until the commit that put their test file
    inside `git ls-files`, and a sweep's corpus is a decision somebody can widen later. Same move
    as `spelled()` above: what the reader is handed is identical either way.
    """
    inner = ", ".join("#" + str(n) for n in numbers)
    return "(" + inner + ")"


def link(named: int, target: int | str | None = None) -> str:
    """A ticket link, assembled the same way and for the same reason.

    `target=None` means *agrees with its own text*, which is what all 277 of `CONTEXT.md`'s do.
    """
    if target is None:
        target = named
    url = (target if isinstance(target, str)
           else f"https://github.com/aseeber/PyFiji/issues/{target:d}")
    return "[" + "#" + str(named) + "](" + url + ")"


def test_the_tag_namespace_is_gone_and_the_link_form_is_checked(audit: cnum.Audit):
    """[#218](https://github.com/aseeber/PyFiji/issues/218) spent the notation to buy an oracle.

    This replaces `test_a_tag_is_a_ticket_and_never_the_ordinal_it_shares_a_number_with`, which
    asserted that the two identifier spaces named a different caution at all fourteen numbers where
    they met. That measurement is **historical** now — 20 numbers over 35 sites, 14 of them a
    defined ordinal, read at `d15a989` — because #218 converted every tag to the link form and
    there is nothing left to measure it over. The retirement is deliberate: the old test's own
    failure message said to retire it with `tag_numbers` and `tag_collisions` rather than delete
    the assertion, and all three went in one commit.

    What holds the file in the new state is not a pin but two clauses, and the direction that
    matters is the one an empty list cannot tell you: `tag_lines` is empty *because the job is
    done*, which reads identically to empty because `TICKET_TAG` broke. So the derivation is fired
    at a planted tag as well as at the tree.
    """
    assert not audit.tags, (
        f"a bare ticket tag is back in CONTEXT.md at {audit.tags} — #218 emptied that notation so "
        f"a reader could not take one for a caution ordinal, and there is no census to admit one")
    assert cnum.tag_lines("nothing tagged here at all\n") == {}

    planted = f"**And a claim that came out of two tickets {tag(41, 90)}.** Some prose.\n"
    assert cnum.tag_lines(planted) == {41: [1], 90: [1]}, (
        "the tag reader stopped seeing a tag, which is how this clause goes quiet without failing")
    problems = cnum.findings(_planted(audit, tags=cnum.tag_lines(planted)))
    assert any("BARE TAG" in p and "ticket 41" in p for p in problems)
    assert any("BARE TAG" in p and "ticket 90" in p for p in problems)


def test_every_link_in_context_agrees_with_the_issue_it_opens(audit: cnum.Audit):
    """The oracle the conversion bought, over the population it now has to cover.

    A tag stated the ticket's number once and could only be *read* wrongly. A link states it twice
    — as the text a reader sees and as the URL the page opens — so the two can disagree and a check
    can say when they do. #218 hand-wrote 35 of these, which is 35 chances to transpose a digit,
    and this is what makes that safe rather than hopeful.
    """
    assert len(audit.links) > 250, (
        f"only {len(audit.links)} ticket links found — has TICKET_LINK stopped matching?")
    assert not audit.disagreeing, (
        f"a link shows one number and opens another: "
        f"{[(x.where(), x.named, x.points_at) for x in audit.disagreeing]}")
    assert not audit.off_target, (
        f"a ticket link points outside this repo's issues: "
        f"{[(x.where(), x.target) for x in audit.off_target]}")


def test_a_link_that_disagrees_with_its_own_target_is_a_finding(audit: cnum.Audit):
    """Fired at a planted transposition, because the tree holds none — that is the point of it."""
    bad = cnum.Link(41, "https://github.com/aseeber/PyFiji/issues/14", 9999)
    problems = cnum.findings(_planted(audit, links=[*audit.links, bad]))
    assert any("LINK DISAGREES" in p and "#41" in p and "14" in p for p in problems)

    read = cnum.ticket_links(f"a claim {link(41, 14)} and its issue.\n")
    assert [(x.named, x.points_at) for x in read] == [(41, 14)], (
        "the reader has to recover both numbers, or the comparison has nothing to compare")


def test_a_link_out_of_the_issue_space_is_a_finding_rather_than_a_link_nobody_reads(
        audit: cnum.Audit):
    """The floor under the clause above: a target it cannot parse must be loud, not skipped.

    `disagreeing` compares two numbers, so a link whose target holds no issue number is a link it
    silently passes. Measured before the conversion: all 242 of `CONTEXT.md`'s links were this
    repo's issue URLs, so the reading has no exception to carry and a new one is a decision.
    """
    elsewhere = cnum.ticket_links("see {}\n".format(link(41, "https://example.invalid/41")))
    assert [x.points_at for x in elsewhere] == [None]
    problems = cnum.findings(_planted(audit, links=audit.links + elsewhere))
    assert any("LINK OFF TARGET" in p and "#41" in p for p in problems)
    assert not any("LINK DISAGREES" in p for p in problems), (
        "an unparseable target must not also be reported as a disagreement; it is the other clause")


def test_the_link_reader_sees_a_url_that_wrapped_onto_the_next_line():
    """Nine links in this tree wrap their URL, and a form the walk cannot see is reported absent.

    None of the nine is in `CONTEXT.md`, so this is a form the corpus does not currently hold —
    which is why it is planted. #215 is the precedent this file already carries: three citation
    forms were reported as *absent* for months because the pattern demanded whitespace, and the
    census that would have caught it was the census that could not see it.
    """
    wrapped = "a claim [" + "#166" + "](\n  https://github.com/aseeber/PyFiji/issues/166)\n"
    read = cnum.ticket_links(wrapped)
    assert [(x.named, x.points_at, x.line) for x in read] == [(166, 166, 1)]
    assert read[0].agrees()

    marked = "  #: see [" + "#113" + "](\n    #: https://github.com/aseeber/PyFiji/issues/113)\n"
    assert [x.points_at for x in cnum.ticket_links(marked)] == [113], (
        "three of the nine wrapped links put a comment marker on the continuation")


def test_the_line_a_link_is_reported_on_is_the_line_it_starts_on():
    """One assertion, because an off-by-one here sends a reader to the wrong paragraph.

    The first link starts at offset 0 of the text and the second at offset 0 of a line, which are
    the two positions a `<=`-against-`<` slip reads differently; a link in mid-line reads the same
    either way and would have hidden it.
    """
    text = link(9) + " opens it.\n\nmid-line " + link(10) + " here.\n" + link(11) + " again.\n"
    assert [(x.named, x.line) for x in cnum.ticket_links(text)] == [(9, 1), (10, 3), (11, 4)]


def test_a_target_that_is_not_this_repos_issue_is_a_decision_and_not_a_match():
    """The near misses the corpus holds none of, planted as one fixture rather than five tests.

    #219's rule: a scan is a pile of narrowings and the corpus decides which of them anything can
    see. `CONTEXT.md` holds 277 links and every one is the plain form, so `ISSUE_URL`'s whole-match
    and `_fold_wrap`'s marker are both individually deletable against the tree with the module
    green. These are the near misses that make them load-bearing.
    """
    plain = "https://github.com/aseeber/PyFiji/issues/41"
    corpus = {
        "trailing space inside the parens": (plain + "  ", 41),
        "renamed repository's issue 41": ("https://github.com/aseeber/Fijera/issues/41", 41),
        "another repository's issue 41": ("https://github.com/torvalds/linux/issues/41", None),
        "a sub-resource of the issue": (plain + "/comments", None),
        "an anchor onto one comment": (plain + "#issuecomment-1", None),
        "a pull request of the same number": (
            "https://github.com/aseeber/PyFiji/pull/41", None),
        "http rather than https": ("http://github.com/aseeber/PyFiji/issues/41", None),
    }
    for why, (target, expected) in corpus.items():
        read = cnum.ticket_links("see " + link(41, target) + "\n")
        assert len(read) == 1, why
        assert read[0].points_at == expected, why

    ordinary = "[" + "41" + "](" + plain + ") is a link whose text is a number, not a ticket"
    assert cnum.ticket_links(ordinary + "\n") == [], (
        "the `#` is what makes a link a ticket link; without it this reader would count every "
        "numbered link label in the file and the population would move for a reason that is not "
        "a ticket")


def test_the_audit_carries_the_tag_reading_rather_than_re_deriving_it(
        monkeypatch: pytest.MonkeyPatch):
    """The wiring between `tag_lines` and `findings()`, which an empty tree cannot exercise.

    `audit.tags` is empty and `tag_lines()` returns empty, so replacing the call with a literal
    `{}` changes nothing anything observes — a mutation survivor of exactly the shape #180 calls
    guaranteed, arriving through the *wiring* rather than through a clause. The plant is a fake
    reader, so the assertion is that the audit carries whatever the reader said.
    """
    monkeypatch.setattr(cnum, "tag_lines", lambda text=None: {41: [7], 90: [7, 9]})
    a = cnum.audit(paths=["CONTEXT.md"])
    assert a.tags == {41: [7], 90: [7, 9]}
    assert any("BARE TAG" in p and "ticket 90" in p and ":7, :9" in p for p in cnum.findings(a))


def test_caution_windows_matches_full_text_finditer():
    """Windowed scans return the exact same match set as full-text `finditer`."""
    synthetic = (
        "intro\n"
        + spelled("one\nhundred\nand\nthirty\nfifth\n#: ~aution\n")
        + "spacer\n" * 15
        + spelled("99th\n\n\n\n\n\n\n\n\n\n\n\n~aution\n")
        + spelled("twelfth\n*and*\nforty-second *~autions*\n")
        + "Turkish \u0130 edge "
        + spelled("31st ~aution and ~aution #88\n")
    )
    before = re.compile(
        rf"\b((?:{cnum._ANY_WORD})(?:{cnum._JOIN}(?:{cnum._ANY_WORD})){{0,7}})\s+cautions?\b",
        re.I)
    before_digits = re.compile(r"\b(\d{1,3})(?:st|nd|rd|th)\s+cautions?\b", re.I)

    for text in (synthetic, cnum.CONTEXT.read_text(encoding="utf-8")):
        windows = cnum._caution_windows(text)
        for pat in (cnum.CITATION, cnum.CITATION_DIGITS, before, before_digits):
            full = [(m.start(), m.end(), m.group(1)) for m in pat.finditer(text)]
            win = [(m.start(), m.end(), m.group(1))
                   for lo, hi in windows for m in pat.finditer(text, lo, hi)]
            assert win == full
