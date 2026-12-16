"""`CONTEXT.md`'s caution numbers, and every citation of one anywhere in the tree.

    python tools/caution_numbers.py            # the report
    python tools/caution_numbers.py --check    # exit 1 on a new duplicate, gap or dead citation
    python tools/caution_numbers.py --next     # the ordinal a new caution takes, alone on a line

[#159](https://github.com/aseeber/PyFiji/issues/159). `CONTEXT.md` numbers its own entries and
nothing read the numbers, so the count drifted five times before anything looked.
[#142](https://github.com/aseeber/PyFiji/issues/142) found the note wrong **by trying to add the
next number** — it took `eighty-seventh`, which was already taken — and its own hand figures were
stale on the commit that introduced them.
[#147](https://github.com/aseeber/PyFiji/issues/147) re-measured and got a different count from the
same file. Three sessions, three answers, no instrument. This is the instrument.

THE TICKET SAID TWO HEADING SPELLINGS AND THERE ARE THREE
=========================================================
#159's body specifies a parser for *"both heading spellings"* — `**The Nth caution:` and the older
bare `**Nth:`. Measured, the file has a third, and it holds **every caution from the hundredth
on**:

    **The eighty-sixth caution: ...        23 definitions, ordinals 69-91, lowercase
    **Ninety-third: ...                    61 definitions, ordinals 9-68 / 92-99
    **One hundred and third: ...           59 definitions, ordinals 100-158, spaced not hyphenated

That is 143 headings over 143 distinct ordinals, spanning 9 to 158.

A parser written to the ticket's letter reports 84 of the 143 definitions, spans 9 to 99, and cannot
see the hundredth caution onward — including the two written the week the ticket was read. **That
is this note's own defect one turn further out**: a hand count goes stale, and so does a
hand-written *spec* for the thing that replaces it. The ticket is not at fault for it; the third
spelling was authored after the ticket was written, which is exactly the interval a hand figure
cannot survive.

**And this paragraph carried one of its own.** That figure read *86* from the day it was written and
the arithmetic beside it never gave 86: the two frames a two-frame parser can see are the ones whose
ordinal is spelled without a space, and there were 85 of them, not 86. It is pinned now
(`CLAIMS["two_frame"]`), which is the only reason anybody will ever know if it moves again — a
sentence about the cost of hand counts is not exempt from being one.

So the frame and the ordinal are parsed separately. One permissive frame regex finds a bold-open
heading with a colon, and `parse_ordinal` decides whether the words in front of the colon *are* an
ordinal — a real number parser over the English ordinal vocabulary rather than a list of spellings.
A fourth frame costs one alternative; a fourth way of spelling *one hundred and seventh* costs
nothing at all.

CASE IS NOT THE AXIS, AND THE RECORDED DIAGNOSIS IS HALF OF IT
==============================================================
The note in `CONTEXT.md` blames the 73-against-80 disagreement on case: *"a parser that lowercases
before matching sees `Eightieth` and `eightieth` as one definition rather than two."* True, and the
lesson underneath is bigger than case. A set **keyed by the ordinal's spelling** collapses any two
definitions that spell their ordinal identically, and case is only the spelling difference that
happened to be there. This tool keys nothing by spelling: every heading is one `Definition`, they
are grouped by parsed **value**, and the verbatim spelling rides along so the report could show that
the two eightieths differed in case. Under that design `--ignore-case` would not change a single
number, which is the property worth having.

**[#184](https://github.com/aseeber/PyFiji/issues/184) renumbered the pair out of the file, and the
property is the same one.** No ordinal is spelled two ways here any more, so
`test_case_is_not_the_axis` now asserts over a file with no live witness in it — which is why that
test also plants the pair by hand. A property that held because of how the tree looked is not the
property; this one
holds because nothing is keyed by spelling, and it would hold over an empty file.

THE NUMBERS HAVE READERS ALL OVER THE TREE, AND NONE OF THEM POINTS AT NOTHING
=============================================================================
The count is the smallest thing wrong here. Most of the citations are not in `CONTEXT.md` at all —
they are in ADRs, wayfinder findings docs, `src/`, `tests/` and `tools/`, across a hundred and
fifty files and more, which makes the numbering a repo-wide index rather than one file's tidiness.
The report prints the split and it is deliberately not pinned; see `CLAIMS`. **0 citations name an
ordinal this file defines nowhere**, and until [#183](https://github.com/aseeber/PyFiji/issues/183)
there were 46 across 35 files naming five ordinals — the largest of them the *thirty-ninth*, cited
24 times in ADR 0020, eight findings docs, four modules, five test files and two tools while the
string `thirty-ninth` did not appear in `CONTEXT.md` once. **0 citations resolve to two different
cautions each**, and until #184 there were 18 — every one of them naming one of four ordinals this
file defined twice. Both clauses stay: each guards a population that comes back the moment somebody
writes a heading or a citation without running this tool first.

**#183's 46 split 37 to 9 and the halves had opposite repairs, which is what to know before trusting
any dangling-citation list.** Thirty-seven were correct and the *heading* was incomplete: the
thirty-ninth caution, the fortieth caution and the forty-first caution are three paragraphs sitting
between the thirty-eighth and the forty-second, committed between those two commits, and two of the
three were cited by ordinal **in the commit that wrote them** — so the register never skipped those
numbers, three headings were a word short. (Spelled one at a time: a comma-separated list of three
under one plural `cautions` is a form `parse_ordinals` reads as the *last two*, and this sentence
was the tree's only instance of it until it was rewritten — #215's business, and a page about a
hidden citation form must not contain one.) Numbering them moved no citation at all. The other nine
had read a bare parenthesised ticket number as an ordinal; the two paragraphs they meant now carry
the hundred-and-thirty-fourth and the hundred-and-thirty-fifth, from `--next`, and the nine
citations were re-pointed. A list of citations that resolve to nothing says which ones dangle and
never whether the fault is in the citation or in the heading.

**And two of the nine were an off-by-two that had nothing to do with tags.** `image-popup.md` and
`menus.py` both said *forty-first* where their own sentence states the forty-third's claim — *a
props family's grammar belongs to its reader* — and the forty-first is about a folder scan's order,
which neither mentions. Both ordinals resolve now, so nothing but reading the sentence could have
separated them, which is the whole argument for reading all 46 rather than substituting by rule.

**And the 18 was the tool's reach rather than the population, which is worth knowing before
trusting any of these totals.** #184 read 20: `tools/samples_survey.py:288` puts the two words
either side of a `#:` continuation and `tools/write_census.py:410` hyphenates the join, so neither
was a citation to `CITATION` and both are one to a reader. Both were re-pointed by hand and the
pattern was left alone, because widening it was
[#215](https://github.com/aseeber/PyFiji/issues/215)'s ticket; #215 widened it and the next section
is what that cost. A census that cannot see a citation form reports it as *absent*, which is the
direction that does not announce itself.

**And all five line numbers the census carried for those targets were wrong, four by drift and one
because it never pointed at the caution.** Four were four to six lines out, which is what a
hand-written line number does in a file that grows. The fifth was out by 964: `:828` held the
*summary* paragraph that restates the thirty-ninth's claim in a list of one-liners, and the caution
was at `:1788` — the census had found the claim by searching for its words, and the file contains
those words twice. `definitions()` and `tag_lines` derive every position now, which is
`CONTEXT.md`'s hundred-and-twenty-eighth caution — where a claim carries its own subject, the scan
is a check — and the hundred-and-thirty-seventh is the lesson about the restatement.

A GAP IS A DEAD NUMBER
======================
Seven ordinals inside the span are defined nowhere, `git log -S` says none of them ever was, and
**none of them is cited**. So the rule is simpler than the *reserved* it replaces: nothing is ever
numbered into a gap, because `--next` is `max + 1` and never looks for a hole. Two of the seven were
cited until #183 and the citations were re-pointed rather than the ordinals filled — filling one is
how a pointer stops dangling and starts resolving to the wrong thing, and this repository spends
most of its ratchets on that difference. A dangling pointer is loud; a wrong one is not.

WHAT `--check` RATCHETS, IN BOTH DIRECTIONS
==========================================
`KNOWN_GAPS` is a census beside a bound, the shape `claim_audit.TRIAGE_ADMITS` uses: the state is
recorded so a widening shows up in a diff. It fails on a **new** duplicate, gap, or unresolvable
citation — and equally on a census entry that no longer holds, because a list nobody has to edit
when the file changes is the defect one level up. Both directions have fired for
`command_survey.MECHANISM_NAMES` on one commit, which is the precedent.

**There were three of these dicts and there is one, because a census is meant to be spendable.**
#184 renumbered the four ordinals `KNOWN_DUPLICATES` admitted and deleted it rather than emptying
it; #183 re-pointed or resolved every citation `CITED_GAPS` admitted and deleted that. Emptying
either would have left exactly what the paragraph above condemns: a list nobody has to edit. Each
went out through its own dead-entry branch — four findings as the renumber landed, five as the
re-pointing did, which is what a census entry is for on its way out — and each branch was deleted
with the dict rather than left unreachable. So a repeated ordinal and a citation of nothing are both
findings now, with nothing that can excuse either.

FOUR CITATION FORMS, AND ONE OF THEM IS A DIFFERENT NAMESPACE
=============================================================
Measured over every tracked file, and the report has the split. Most citations spell one ordinal in
words. A few conjoin two ordinals under one plural `cautions` (`parse_ordinals`). Two spell the
ordinal in digits — `CONTEXT.md's 31st caution`, in `tools/jdk_decoders.py` and the `.tsv` it
writes. And one uses no ordinal at all: `docs/wayfinder/smfret-calls.md:453`'s *"caution #88 raised
and #90 sharpened"*, which names the **ticket** that produced the caution.

That last one is the file's own early convention read back out: an unnumbered caution carried a
bare parenthesised ticket number, and `tag_lines` derives the population. Read at `d15a989`, which
is the last commit before the convention was retired: **20 numbers carried a tag over 35 sites, and
14 of the 20 were also a defined ordinal, and in not one of the 14 did the tag mean the caution the
ordinal means.** So the two identifier spaces were not merely adjacent; they overlapped on fourteen
numbers and disagreed on every one — which is why `caution #N` is counted and named and never
resolved here, and why #183 read by hand the 45 citations carried by the thirteen numbers that
collided *before* it started. Every one meant the numbered caution. `CONTEXT.md`'s
hundred-and-thirty-sixth: only a hole tells you a reference came out of the wrong space, and a hole
is not where the risk is.

**The fourteenth collision was #183's own doing, and it was recorded rather than tidied.**
Numbering the forty-first put an ordinal on a number a tag already named, so a citation read off
that tag would have resolved instead of dangling. It bought 37 citations that resolve correctly for
one that would have resolved wrongly if anybody wrote it, which is the right trade and still a
trade.

THE HAZARD WAS THE NOTATION AND NOT THE RANGE, SO #218 SPENT THE NOTATION
========================================================================
[#218](https://github.com/aseeber/PyFiji/issues/218) converted all 35 tags to the link form the
rest of the file already used, so `tag_lines` returns nothing and a `BARE TAG` finding holds it
there. Three readings decided it, and each of them is what makes the argument in the other
direction — *the population is closed, so leave it and rely on the ruling* — lose.

**The ruling has no measured effect, because the convention stopped before it was written.** The
last number to gain a tag did so on 2026-08-06 and the hundred-and-thirty-sixth caution was written
on 2026-08-23, seventeen days later; not one tag was added in between or after. So *"nothing has
gone wrong since #183"* is not evidence about #183 at all. A ruling credited with a behaviour that
predates it is the shape a ruling has when nothing is checking it.

**The check option was unbuildable in the tag's notation and is trivial in the link's, and that is
the whole trade.** A number read out of the wrong space *resolves* — there is no observation to
gate on, which is why option 2 in the ticket had nothing to offer. A link states the same fact
twice, as displayed text and as a target, so `LINK DISAGREES` can read one against the other, and
`LINK OFF TARGET` keeps a link from leaving that reading's reach. The hazard is not removed; it is
moved into a space that has an oracle. 242 links in `CONTEXT.md` were measured before the
conversion and every one of them agreed with its own target, so the new clauses start at zero over
a population 277 wide.

**Sharing the range costs nothing once the notation is unambiguous, and the numbers say so
loudly.** Of the 147 numbers `CONTEXT.md` linked before the conversion, 87 are also a defined
ordinal — six times the collision count that made the tag dangerous — and not one of the 87 is a
hazard, because the notation decides which space a reader is in. The hundred-and-thirty-sixth
caution says a shared range is only visible where it leaves a hole; the sharper form is that a
shared *range* is harmless and a shared *shape* is not.

What was spent for it: the 20-and-14 measurement is historical now rather than live, dated above
and reproducible at `d15a989`; #183's test that asserted the two spaces disagree at all fourteen
collisions retires with it; and 32 lines of `CONTEXT.md` grew by the length of a URL apiece, one of
them to 231 characters, because nothing was re-wrapped. Not re-wrapping was the second decision and
it is the smaller one: a reflow moves every line of twenty paragraphs, which buys a tidier source
and costs the property that makes this diff reviewable — fold every `[#N](issues/N)` in both texts
back to its number and they are **byte-identical**, which is a stronger statement than the word
sequence the ticket asked for.

THE GAP HELD THREE MORE FORMS, AND THE HAND COUNT OF THEM WAS STALE IN 83 MINUTES
================================================================================
Those four forms are ways of spelling the **ordinal**. `CITATION` also demanded whitespace
immediately before the word `caution`, and three ways of writing that gap were therefore invisible:
a line break that a comment or a blockquote continues, an emphasis marker wrapped round the
ordinal, and a hyphen where the join should be a space. #215's own body names one of the three,
gives a table of four sites, and says *"the change is one character class"*. It is three forms, and
one character class closes none of them on its own: a hyphen is a **join**, a wrap has to admit the
**marker** the next line carries, and the emphasis markers have to be **peeled**. `_GAP` is the one
expression that does all three and `gap_form` says which each site used; the live split is in the
report, because it moves whenever somebody writes a sentence and this file may not carry a count
that does.

**The historical readings, which is what a count in prose may be** — the past cannot drift, so
these are dated rather than pinned. At `514d0dc` a hand scan in
`docs/wayfinder/the-numbers-and-their-readers.md` read **25 hidden citations over three forms: 8
continuation, 6 hyphenated, 11 emphasis**. `gap_form` reproduces that split exactly when the walk
is run against that tree, which is the only reason the classification here can be called the same
one. At `d15a989` — **the next commit, 83 minutes later, in the same session** — it was 26: that
commit wrote an italicised ordinal at the end of a line in `CONTEXT.md` and a lone `caution` at the
start of the next, adding a site to the very population the sentence beside it had just measured.
So the hand count was wrong before the session that wrote it ended, and **nothing could tell** —
which is this file's own subject arriving one level in. The census that would have caught it was
the census that could not see the form.

**#215's spec was short the same way #159's was, and for the same reason.** It names `#` and `>`.
The tree also continues a line with `#:`, with `//` — two of the tools that cite `CONTEXT.md` are
`.js` and the walk has no suffix filter, so it reads them — and with a bullet's `*`. A
hand-written specification for the thing that replaces a hand count goes stale on the same clock as
the hand count; the ticket is no more at fault for it than #159 was.

**And the widening is bounded, because the other direction invents citations.** `\\s+` crosses a
blank line, so an ordinal ending one paragraph and a `caution` opening the next would read as a
citation. `_WRAP` admits exactly one newline. Nothing in the tree crossed a paragraph that way
under the old pattern either — measured, 0 sites — so the bound moved no count in the direction
that matters and closes the one thing a wider gap could have paid for its 26 with.

Nothing in `CLAIMS` moved: all 26 name an ordinal `CONTEXT.md` defines exactly once, so `dangling`
and `ambiguous` stayed at 0 and only the printed totals grew. That is the outcome the ticket
predicted in one direction and not the other — it expected the pins to move.

**The plural is why the conjoined form was invisible, and it is invisible in both directions.** A
pattern that requires a word boundary after `caution` misses every one of them outright — this
file's own first draft did, and was eight citations short — while one anchored on a bare `caution`
with no boundary matches inside `cautions` and sees only the *second* ordinal, silently dropping
the first. So a hand count of the readers comes out eight citations low, or eight short of a
*different* eight, and one of the hidden halves is a citation of the dangling twenty-sixth.

THE FIGURES WORTH PINNING ARE IN `CLAIMS`, AND THE REST ARE PRINTED
==================================================================
`CONTEXT.md`'s hundred-and-first caution — *a count in prose is unfalsifiable by construction, so
do not write one* — binds this file harder than any other in `tools/`, because a count nothing
reads is its entire subject. Every figure above **whose movement would be a finding** is an entry
in `CLAIMS`: `--check` reports any that has moved, and the test asserts each pinned value still
appears in the prose *in its own sentence*, not merely somewhere in the file. The volatile totals
are printed by the report and not pinned — `CLAIMS`' own comment has why. And a historical reading
is never pinned: *#142 read 73 and #147 read 80* names a session and a reading, and the past cannot
drift.

THE WALK IS EVERY TRACKED FILE, AND THE UNREADABLE ONES ARE COUNTED
===================================================================
Not a suffix list. `claim_audit` measured that `.tsv` adds nothing to a *claim* sweep and it is
right, and it would have lost one citation here — the numbering's readers are wherever somebody
wrote a sentence, including inside a measured asset. `git ls-files` in full costs about a second,
so the walk has no filter to develop a blind spot, and the files that will not decode as UTF-8 are
reported as a number rather than dropped (`docs/agents/measuring.md`'s rule that a filter in the
walk becomes a silence in the output).
"""
from __future__ import annotations

import argparse
import bisect
import collections
import dataclasses
import pathlib
import re
import subprocess

REPO = pathlib.Path(__file__).resolve().parent.parent
CONTEXT = REPO / "CONTEXT.md"

#: Ordinals that stand alone. `hundredth` is here rather than in `_PREFIX` because *one hundredth*
#: is a whole ordinal and *one hundred* is not.
_STANDALONE = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
    "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13,
    "fourteenth": 14, "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "thirtieth": 30, "fortieth": 40, "fiftieth": 50,
    "sixtieth": 60, "seventieth": 70, "eightieth": 80, "ninetieth": 90, "hundredth": 100,
}

#: Tens that only ever precede a unit: `ninety-ninth`, never `ninety` alone.
_PREFIX = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
           "eighty": 80, "ninety": 90}

#: Words that carry no value: the article, and the two joiners the hundreds use. `one` is dropped
#: rather than valued because *One hundredth* and *hundredth* are the same ordinal and this file
#: writes both.
_IGNORED = {"the", "one", "and"}

_VOCABULARY = set(_STANDALONE) | set(_PREFIX) | _IGNORED | {"hundred"}


def parse_ordinal(phrase: str) -> int | None:
    """`"One hundred and third"` -> 103. `None` when the words are not one ordinal.

    Case-insensitive on purpose. Two headings that spell one ordinal differently — `Eightieth`
    against `eightieth`, which this file held until #184 — are told apart by being two
    `Definition`s at two lines, never by their case. See the docstring above.
    """
    words = [w for w in re.split(r"[\s\-‑–]+", phrase.strip().lower()) if w]
    words = [w for w in words if w not in _IGNORED]
    base = 0
    if words[:1] == ["hundred"]:
        base, words = 100, words[1:]
    if len(words) == 2 and words[0] in _PREFIX and _STANDALONE.get(words[1], 99) < 10:
        return base + _PREFIX[words[0]] + _STANDALONE[words[1]]
    if len(words) == 1 and words[0] in _STANDALONE:
        value = _STANDALONE[words[0]]
        if base and value >= 100:                       # "one hundred hundredth"
            return None
        return base + value
    return None


#: A bold-open heading with a colon, at the start of a line, optionally inside a blockquote (the
#: numbering note's own corrections are quoted, and a correction can define a caution). `The` and a
#: trailing `caution` are peeled here because they are the frame; everything between them goes to
#: `parse_ordinal`, which is the only thing that decides whether this is a definition at all.
#:
#: `re.I` on the frame keywords as well as the ordinal, so that folding the case of the entire file
#: moves no number this tool prints — the property `test_case_is_not_the_axis` asserts, and the one
#: the two hand counts did not have.
#:
#: The leading `^` is **redundant with `HEADING.match`**, which anchors at position 0 anyway. Both
#: stay: #159's mutation pass turned each of them off in turn and neither moved a number, which is
#: `CONTEXT.md`'s twelfth caution — a surviving mutant can mean the line does nothing rather than
#: that a test is missing. Belt and braces on the thing this file's whole subject depends on, and
#: recorded here so the next reader does not delete one of them looking for a hole.
HEADING = re.compile(r"^(?:>\s*)?\*\*(?:The\s+)?([A-Za-z][A-Za-z \-]{0,44}?)(?:\s+caution)?\s*:",
                     re.I)

def parse_ordinals(phrase: str) -> list[int]:
    """`"twelfth and forty-second"` -> `[12, 42]`. `[]` when any part is not an ordinal.

    **A fourth citation form, and both hand parsers missed it in both directions.** Four sites
    share one `caution` between two ordinals — *"`CONTEXT.md`'s twelfth and forty-second
    caution"*. A regex anchored on the word `caution` sees the second ordinal and silently drops
    the first, so #142's and #147's readings each undercounted the *readers* by four while
    counting the same four sites once. One of the hidden four cites the dangling twenty-sixth.

    The single-ordinal case is tried first because `and` does two jobs: it joins two ordinals here
    and it is *inside* one in `One hundred and first`.
    """
    single = parse_ordinal(phrase)
    if single is not None:
        return [single]
    parts = [p for p in re.split(r"\s+and\s+|\s*,\s*", phrase.strip()) if p]
    if len(parts) < 2:
        return []
    values = [parse_ordinal(p) for p in parts]
    return [] if any(v is None for v in values) else [v for v in values if v is not None]


#: `<ordinal> caution` in prose. The alternation is built from the vocabulary above so the citation
#: reader and the definition reader cannot drift apart — adding a word teaches both. The window is
#: eight words rather than four so a conjoined citation arrives whole; every word in it has to be
#: vocabulary, which is what keeps ordinary prose out.
_ANY_WORD = "|".join(sorted(_VOCABULARY, key=len, reverse=True))
_JOIN = r"[\s\-‑–,]"                        # the separators `parse_ordinal` also splits on

#: Whitespace that is not a line break, so a gap can be bounded to **one** newline.
_H = r"[^\S\n]"

#: What may sit between the ordinal and the word on the same line: horizontal whitespace, the
#: emphasis and code-span markers a document wraps an ordinal in, and the hyphen that makes the
#: two words one token.
_SEP = rf"(?:{_H}|[*_`\-‑–])"

#: What a continued line carries at its head — a Python comment, this repo's `#:` attribute
#: comment, a JavaScript comment (two of the tools that cite `CONTEXT.md` are `.js` and the walk
#: reads them), a blockquote, a bullet. Optional: an ordinary wrapped line carries nothing.
_MARKER = r"(?:\#:?|//|>|\*)"

#: Exactly one line break and the marker that continues it. One, on purpose: `\s+` crosses a blank
#: line, and an ordinal at the end of one paragraph followed by `caution` at the start of the next
#: is two sentences, not a citation. Nothing in the tree crossed a paragraph this way when #215
#: measured, so bounding it moved no count and closed the direction that would invent citations.
_WRAP = rf"\n{_H}*{_MARKER}?"

#: The whole gap: same-line separators with at most one wrap inside, and never empty.
_GAP = rf"(?:{_SEP}+(?:{_WRAP}{_SEP}*)?|{_WRAP}{_SEP}*)"

CITATION = re.compile(
    rf"\b((?:{_ANY_WORD})(?:{_JOIN}(?:{_ANY_WORD})){{0,7}})(?P<gap>{_GAP})cautions?\b", re.I)

#: `CONTEXT.md's 31st caution` — two sites, and both resolve. Same gap: #215 measured 0 digit
#: citations in any of the three forms and widened this anyway, because a reader who writes one
#: tomorrow should not have to discover that the two patterns diverged.
CITATION_DIGITS = re.compile(rf"\b(\d{{1,3}})(?:st|nd|rd|th)(?P<gap>{_GAP})cautions?\b", re.I)

#: The four forms in the order `gap_form` decides them, and the report prints the split.
GAP_FORMS = ("plain", "continuation", "emphasis", "hyphenated")


def gap_form(gap: str) -> str:
    """Which of the four ways a citation reached the word `caution`. `"plain"` is whitespace.

    The other three were invisible to this tool until #215, and the order here is the one that
    reproduces the reading `docs/wayfinder/the-numbers-and-their-readers.md` took by hand at
    `514d0dc`: a wrap whose next line carries a comment, a blockquote or a bullet is a
    **continuation** even though the emphasis markers may also be present, and a wrap with no
    marker after it is the emphasis form finishing a line. The marker has to be **after** the
    newline for this to be a continuation — `*ordinal*` at the end of a line is emphasis that
    happens to wrap, and the tree holds two of those.
    """
    if re.fullmatch(r"\s+", gap):
        return "plain"
    if re.search(rf"\n{_H}*{_MARKER}", gap):
        return "continuation"
    if re.search(r"[\-‑–]", gap):
        return "hyphenated"
    return "emphasis"


#: `caution #88` — the *ticket* that produced a caution, not an ordinal. Counted, named, never
#: resolved; see the docstring's namespace section.
CITATION_TICKET = re.compile(r"cautions?\s+#(\d{1,4})\b", re.I)

#: Fast anchor shared by `CITATION`, `CITATION_DIGITS` and `CITATION_TICKET` under `re.I`.
#: Uses `re.I` (never `str.lower()`) so case folding matches the full patterns identically.
_CAUTION_WORD = re.compile(r"cautions?\b", re.I)


def _caution_windows(text: str) -> list[tuple[int, int]]:
    """Non-overlapping `[lo, hi)` slices covering every possible `CITATION`/`CITATION_DIGITS` match.

    Every match ends at `cautions?\\b` (`re.I`). Skipping any immediately preceding whitespace
    (covering unbounded `\\s+` gaps such as the pre-#215 pattern in tests) and stepping back ten
    newlines covers `_JOIN` (up to seven newlines) plus `_WRAP` (at most one newline), so every
    match starts inside `[lo, hi)`.
    """
    windows: list[tuple[int, int]] = []
    for cm in _CAUTION_WORD.finditer(text):
        pos = cm.start()
        while pos > 0 and text[pos - 1].isspace():
            pos -= 1
        for _ in range(10):
            nl = text.rfind("\n", 0, pos)
            if nl < 0:
                pos = 0
                break
            pos = nl
        else:
            pos += 1
        hi = cm.end()
        if windows and pos <= windows[-1][1]:
            windows[-1] = (windows[-1][0], hi)
        else:
            windows.append((pos, hi))
    return windows

# There is no `KNOWN_DUPLICATES` here, and its absence is the ratchet.
# [#184](https://github.com/aseeber/PyFiji/issues/184) renumbered the capitalised
# `**Eightieth:`-`**Eighty-third:` block onto 129-132 and deleted the census that admitted the four
# it held, so a repeated ordinal is a finding with nothing left to excuse it. Emptying the dict
# would have been the opposite: a list nobody has to edit is how a census stops describing the file,
# which is what its own dead-entry clause existed to catch. See the docstring's ratchet section.

#: Ordinals in the span that are defined nowhere. `git log -S'**Fortieth'` and its siblings say no
#: definition was ever committed for any of them, so these are skips at authoring time and not
#: deletions. The value is why the ordinal is here.
#:
#: **All seven are uncited, and there were ten.**
#: [#183](https://github.com/aseeber/PyFiji/issues/183) found that three of them — 39, 40, 41 — were
#: cautions whose author had numbered them in *prose*, in the same commit, and never in the heading,
#: so they are defined now and gone from this dict. The other two, 26 and 27, were never those
#: ordinals: the paragraphs their 9 citations meant carried a **ticket** tag on 26 and on 27, and
#: they are the hundred-and-thirty-fourth and hundred-and-thirty-fifth cautions now. A gap here
#: is therefore a dead number and stays one, and `ticket_links` derives the position rather than
#: this dict recording it — every one of the five line numbers it used to carry had gone stale, four
#: of them by four to six lines and one by 964. (`tag_lines` derived it until #218 emptied that
#: population; the report reads the link on the same number now, which is a wider set — 17 is a gap
#: no tag ever named and there is a link on it.)
KNOWN_GAPS = {
    17: "never authored; nothing cites it, and it was the one gap no tag named before #218",
    18: "never authored; nothing cites it, though a tag named ticket 18 here before #218",
    23: "never authored; nothing cites it, though a tag named ticket 23 here before #218",
    24: "never authored; nothing cites it, though a tag named ticket 24 here before #218",
    25: "never authored; nothing cites it, though a tag named ticket 25 here before #218",
    26: "never authored; the 7 citations that read the ticket tag on 26 as an ordinal name the "
        "hundred-and-thirty-fourth now, which is the caution they meant (#183)",
    27: "never authored; the 2 citations that read the ticket tag on 27 as an ordinal name the "
        "hundred-and-thirty-fifth now (#183)",
}

#: A bare `(#N)` in `CONTEXT.md`, which was the file's early convention for **the ticket a caution
#: came out of** — never the caution's own number. Not a markdown link: `[#26](…)` is a reference
#: like any other and is not a tag.
#:
#: The population is **empty** since [#218](https://github.com/aseeber/PyFiji/issues/218), and the
#: pattern stays because the emptiness is the ratchet — `BARE TAG` in `findings()`. Same shape as
#: the two deleted censuses above: what is gone is the *admission*, not the detector.
TICKET_TAG = re.compile(r"\((#\d+(?:,\s*#\d+)*)\)")

#: The form that replaced it, and the one the rest of the file already used: a markdown link whose
#: text is the number and whose target is that issue. `[^)]*` crosses a newline on purpose — nine
#: links in the tree wrap their URL onto the next line, and a walk that cannot see a form reports
#: it as absent (`docs/agents/measuring.md`).
TICKET_LINK = re.compile(r"\[#(\d+)\]\((?P<target>[^)]*)\)")

#: What a ticket link is allowed to point at, matched **whole**. Measured over `CONTEXT.md`'s 242
#: links before #218 converted the tags: every one is exactly this, and none disagreed with its own
#: text. So the clause that reads `[#N]` against its target has a floor under it — a link that
#: pointed somewhere else would otherwise be a link the disagreement check silently skips. Whole
#: rather than anywhere-inside, because `…/issues/41/comments` and another repository's issue 41
#: both contain this and are both a decision somebody has to make rather than a match.
ISSUE_URL = re.compile(r"https://github\.com/aseeber/(?:PyFiji|Fijera)/issues/(\d+)")

#: Every live population figure this file's docstring states, pinned to an expression over the
#: audit. `class_census.CLAIMS`' shape, and it is here because of the caution this tool serves:
#: *a count in prose is unfalsifiable by construction*, and a file whose whole subject is a count
#: nothing reads may not write one. `--check` reports any that has moved and
#: `tests/test_caution_numbers.py` asserts each value appears in the docstring, so a pin that has
#: stopped describing the prose is a failure too.
#:
#: **Pin the figures whose movement is a finding, and nothing else.** The first draft pinned the
#: citation totals too, and staging this ticket's own three files moved five of them at once —
#: because a tool, its test and its findings doc all *quote* the citation forms as examples, and
#: the walk cannot tell a sentence about the notation from a sentence using it. A total that moves
#: because somebody wrote a sentence is not a finding, and a check that goes red for that reason is
#: a check somebody switches off (`claim_audit`'s own argument). What moves meaningfully is here:
#: the definitions, the frames, and the two populations a reader can be harmed by. For the totals,
#: read them off the report — which is what the hundred-and-first caution asks for anyway.
#:
#: A historical figure is never pinned. *"#142 read 73 and #147 read 80"* names a session and a
#: reading, and the past does not move.
CLAIMS: dict[str, dict] = {
    "definitions": {"value": 143, "of": lambda a: len(a.definitions),
                    "in_prose": "84 of the 143 definitions",
                   "says": "caution headings in CONTEXT.md"},
    "two_frame": {"value": 84,
                  "of": lambda a: sum(1 for d in a.definitions if " " not in d.spelling),
                  "in_prose": "84 of the 143 definitions",
                   "says": "definitions whose ordinal is spelled without a space, which is what a "
                           "parser written to #159's two-frame letter can see"},
    "distinct": {"value": 143, "of": lambda a: len(a.by_ordinal),
                 "in_prose": "143 headings over 143 distinct ordinals",
                   "says": "distinct ordinals they define"},
    "highest": {"value": 158, "of": lambda a: a.span[1], "in_prose": "spanning 9 to 158",
                   "says": "the highest ordinal defined"},
    "frame_the_caution": {"value": 23,
                          "of": lambda a: sum(1 for d in a.definitions if d.spelling.islower()),
                          "in_prose": "23 definitions, ordinals 69-91",
                   "says": "definitions in the `**The Nth caution:` frame, which is the "
                                  "only lowercase one"},
    "frame_bare": {"value": 61,
                   "of": lambda a: sum(1 for d in a.definitions
                                       if not d.spelling.islower() and " " not in d.spelling),
                   "in_prose": "61 definitions, ordinals 9-68",
                   "says": "definitions in the bare capitalised `**Nth:` frame"},
    "frame_spelled": {"value": 59,
                      "of": lambda a: sum(1 for d in a.definitions if " " in d.spelling),
                      "in_prose": "59 definitions, ordinals 100-158",
                   "says": "definitions in the spaced `**One hundred and Nth:` frame"},
    "dangling": {"value": 0, "of": lambda a: sum(len(cs) for cs in a.unresolvable.values()),
                 "in_prose": "**0 citations name an ordinal this file defines nowhere**",
                   "says": "citations of an ordinal defined nowhere"},
    "ambiguous": {"value": 0, "of": lambda a: sum(len(cs) for cs in a.ambiguous.values()),
                  "in_prose": "**0 citations resolve to two different cautions each**",
                   "says": "citations of an ordinal defined twice"},
}
# There is no `tag_numbers` or `tag_collisions` here, and their absence is two ratchets rather
# than a gap. #218 emptied the population both pinned — 20 numbers over 35 sites, 14 of them a
# defined ordinal — so a pin on either would be a pin on a constant zero, which is what a
# `findings()` clause is for. `BARE TAG` and `LINK DISAGREES` carry it now, and the reading the
# two pins held is historical: dated in the docstring, never re-derived. See the docstring's
# namespace section, and `test_the_tag_namespace_is_gone_and_the_link_form_is_checked`.


@dataclasses.dataclass(frozen=True)
class Definition:
    """One numbered caution heading."""
    ordinal: int
    spelling: str                                    # verbatim, so the report can show the case
    line: int

    def where(self) -> str:
        return f"CONTEXT.md:{self.line}"


@dataclasses.dataclass(frozen=True)
class Citation:
    """One sentence somewhere in the tree pointing at a caution by number."""
    ordinal: int
    path: str
    line: int
    verbatim: str
    form: str                                        # "words", "conjoined" or "digits"
    gap: str = "plain"                               # how it reached the word — see `gap_form`

    def where(self) -> str:
        return f"{self.path}:{self.line}"


@dataclasses.dataclass(frozen=True)
class Link:
    """One `[#N](…)` in `CONTEXT.md`: the number it displays and what it actually points at."""
    named: int                                       # the number between the brackets
    target: str                                      # the URL, with any wrap folded out
    line: int

    @property
    def points_at(self) -> int | None:
        """The issue the target names, or `None` when the target is not one of this repo's."""
        m = ISSUE_URL.fullmatch(self.target)
        return int(m.group(1)) if m else None

    def agrees(self) -> bool:
        return self.points_at == self.named

    def where(self) -> str:
        return f"CONTEXT.md:{self.line}"


@dataclasses.dataclass
class Audit:
    definitions: list[Definition]
    rejected: list[tuple[int, str]]                  # bold-open headings that are not ordinals
    citations: list[Citation]
    ticket_form: list[tuple[str, int, str]]          # `caution #N`, a different namespace
    unparsed: collections.Counter                    # `<words> caution` that is not an ordinal
    files_read: int
    undecodable: list[str]
    tags: dict[int, list[int]] = dataclasses.field(default_factory=dict)
    links: list[Link] = dataclasses.field(default_factory=list)

    @property
    def by_ordinal(self) -> dict[int, list[Definition]]:
        out: dict[int, list[Definition]] = collections.defaultdict(list)
        for d in self.definitions:
            out[d.ordinal].append(d)
        return dict(sorted(out.items()))

    @property
    def span(self) -> tuple[int, int]:
        ordinals = [d.ordinal for d in self.definitions]
        return (min(ordinals), max(ordinals)) if ordinals else (0, 0)

    @property
    def duplicates(self) -> dict[int, list[Definition]]:
        return {o: ds for o, ds in self.by_ordinal.items() if len(ds) > 1}

    @property
    def gaps(self) -> list[int]:
        lo, hi = self.span
        defined = set(self.by_ordinal)
        return [n for n in range(lo, hi + 1) if n not in defined]

    @property
    def next_ordinal(self) -> int:
        return self.span[1] + 1

    @property
    def by_gap(self) -> dict[str, list[Citation]]:
        """Citations grouped by how they reach the word `caution`, in `GAP_FORMS` order.

        Three of the four keys were empty by construction until #215 — not because nothing
        wrote them, but because `CITATION` wanted whitespace immediately before the word and
        a hyphen, an emphasis marker and a comment marker are not whitespace.
        """
        out: dict[str, list[Citation]] = {f: [] for f in GAP_FORMS}
        for c in self.citations:
            out.setdefault(c.gap, []).append(c)
        return out

    @property
    def once_hidden(self) -> list[Citation]:
        """Every citation in one of the three forms this census could not see before #215."""
        return [c for c in self.citations if c.gap != "plain"]

    @property
    def unresolvable(self) -> dict[int, list[Citation]]:
        """Citations whose ordinal this file defines nowhere."""
        defined = set(self.by_ordinal)
        out: dict[int, list[Citation]] = collections.defaultdict(list)
        for c in self.citations:
            if c.ordinal not in defined:
                out[c.ordinal].append(c)
        return dict(sorted(out.items()))

    @property
    def linked(self) -> dict[int, list[Link]]:
        """Ticket links by the number they display, so the gap block can point at one."""
        out: dict[int, list[Link]] = collections.defaultdict(list)
        for link in self.links:
            out[link.named].append(link)
        return dict(sorted(out.items()))

    @property
    def disagreeing(self) -> list[Link]:
        """Links whose text and target name different issues — the hazard #218 traded up to."""
        return [link for link in self.links if link.points_at is not None and not link.agrees()]

    @property
    def off_target(self) -> list[Link]:
        """Links pointing somewhere other than this repo's issues, which `disagreeing` cannot read."""
        return [link for link in self.links if link.points_at is None]

    @property
    def ambiguous(self) -> dict[int, list[Citation]]:
        """Citations whose ordinal this file defines more than once."""
        dupes = set(self.duplicates)
        out: dict[int, list[Citation]] = collections.defaultdict(list)
        for c in self.citations:
            if c.ordinal in dupes:
                out[c.ordinal].append(c)
        return dict(sorted(out.items()))


def definitions(text: str | None = None) -> tuple[list[Definition], list[tuple[int, str]]]:
    """Every numbered caution heading in `CONTEXT.md`, plus the headings that are not ordinals.

    The second half of the return is not decoration. A bold-open heading this tool declines to
    read as a definition is a candidate it dropped, and the count belongs in the report.
    """
    if text is None:
        text = CONTEXT.read_text(encoding="utf-8")
    found: list[Definition] = []
    rejected: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        m = HEADING.match(line)
        if not m:
            continue
        phrase = m.group(1)
        ordinal = parse_ordinal(phrase)
        if ordinal is None:
            rejected.append((number, phrase))
        else:
            found.append(Definition(ordinal, phrase, number))
    return found, rejected


def tag_lines(text: str | None = None) -> dict[int, list[int]]:
    """Every bare `(#N)` tag in `CONTEXT.md`, by the number it names. **Empty since #218.**

    Two identifier spaces shared this file's numbers and this was the other one: a bare
    parenthesised hash naming the **ticket** a caution came out of. The reading, taken at
    `d15a989` and never re-derived because the past does not move: 20 numbers over 35 sites, and
    14 of the 20 were also a defined ordinal — `(#88)` sat on *the precision regime can change
    between two lines of one loop body* while the eighty-eighth caution is about an error budget
    being per sample, and the two spaces named a different caution at every number where they met.
    [#218](https://github.com/aseeber/PyFiji/issues/218) converted all 35 to the link form, so this
    returns nothing and `findings()` fails if it ever does not.

    **This docstring is why the emptiness had to be a clause rather than a pin.** It said
    *seventeen* and *eleven* from the commit that wrote it — `d15a989`, the same commit that wrote
    the hundred-and-thirty-sixth caution — while the file held 20 and 14, and nothing could see it:
    `CLAIMS` is asserted against the **module** docstring, so a figure in a function's docstring in
    the same file sits outside every reader the tool has. A pinning rule that names one docstring
    is a rule with a blind spot the size of the rest of the file.
    """
    if text is None:
        text = CONTEXT.read_text(encoding="utf-8")
    out: dict[int, list[int]] = collections.defaultdict(list)
    for number, line in enumerate(text.splitlines(), start=1):
        for m in TICKET_TAG.finditer(line):
            for named in re.findall(r"#(\d+)", m.group(1)):
                out[int(named)].append(number)
    return dict(sorted(out.items()))


def _fold_wrap(raw: str) -> str:
    """A link target with a wrap folded out: the whitespace, and the marker a continued line carries.

    Nine links in this tree break the URL across a line, and three of the nine put a comment marker
    at the head of the continuation. Folding is what lets `ISSUE_URL` be matched **whole**: without
    it the anchor would have to be loosened instead, and a loosened anchor accepts the two targets
    that are supposed to be a decision. `_MARKER` is shared with the citation reader so the two
    cannot drift on what continues a line.
    """
    return re.sub(rf"\s+(?:{_MARKER}\s*)?", "", raw)


def ticket_links(text: str | None = None) -> list[Link]:
    """Every `[#N](…)` in `CONTEXT.md`, with what it points at, in document order.

    The form that replaced the tag, and the one the file already used 242 times before #218 added
    35 more. It carries its own oracle where the tag carried none: the number a reader sees and the
    issue the link opens are two statements of one fact, so they can disagree, so a check can say
    when they do. That is the whole trade #218 made — the hazard is not removed, it is moved into a
    space that has an oracle.
    """
    if text is None:
        text = CONTEXT.read_text(encoding="utf-8")
    out: list[Link] = []
    starts = [0]
    for line in text.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    for m in TICKET_LINK.finditer(text):
        line = bisect.bisect_right(starts, m.start())
        out.append(Link(int(m.group(1)), _fold_wrap(m.group("target")), line))
    return out


def _tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True,
                         check=True, encoding="utf-8").stdout
    return [p for p in out.splitlines() if p]


def audit(paths: list[str] | None = None) -> Audit:
    """Read the definitions out of `CONTEXT.md` and the citations out of the whole tree."""
    defs, rejected = definitions()
    definition_lines = {d.line for d in defs}

    cites: list[Citation] = []
    ticket_form: list[tuple[str, int, str]] = []
    unparsed: collections.Counter = collections.Counter()
    undecodable: list[str] = []
    read = 0

    for rel in paths if paths is not None else _tracked():
        try:
            text = (REPO / rel).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            undecodable.append(rel)
            continue
        read += 1
        windows = _caution_windows(text)
        if not windows:
            continue
        is_context = pathlib.Path(rel).name == "CONTEXT.md"
        starts = [0]
        for line in text.splitlines(keepends=True):
            starts.append(starts[-1] + len(line))

        for lo, hi in windows:
            for m in CITATION.finditer(text, lo, hi):
                ordinals = parse_ordinals(m.group(1))
                line = bisect.bisect_right(starts, m.start())
                if not ordinals:
                    unparsed[re.sub(r"\s+", " ", m.group(1).strip().lower())] += 1
                    continue
                if is_context and line in definition_lines:
                    continue                              # the heading is the definition, not a reader
                form = "words" if len(ordinals) == 1 else "conjoined"
                gap = gap_form(m.group("gap"))
                for ordinal in ordinals:
                    cites.append(Citation(ordinal, rel, line, m.group(1), form, gap))
            for m in CITATION_DIGITS.finditer(text, lo, hi):
                cites.append(Citation(int(m.group(1)), rel, bisect.bisect_right(starts, m.start()),
                                      m.group(0), "digits", gap_form(m.group("gap"))))
        for m in CITATION_TICKET.finditer(text):
            ticket_form.append((rel, bisect.bisect_right(starts, m.start()), m.group(0)))

    return Audit(defs, rejected, cites, ticket_form, unparsed, read, undecodable,
                 tag_lines(), ticket_links())


def findings(a: Audit) -> list[str]:
    """Everything `--check` fails on, in the order a reader wants it."""
    out: list[str] = []
    for ordinal, ds in a.duplicates.items():
        out.append(f"NEW DUPLICATE: {ordinal} is defined at "
                   f"{', '.join(d.where() for d in ds)}. One of them wants a free ordinal "
                   f"({a.next_ordinal} is next), and there is no census to admit it into — #184 "
                   f"paid off the last four and the citations cost 20 readings.")
    for ordinal in a.gaps:
        if ordinal not in KNOWN_GAPS:
            out.append(f"NEW GAP: nothing defines {ordinal} and the span covers it. Numbering is "
                       f"consecutive from the ninth by convention, so this is a skipped ordinal.")
    for ordinal in sorted(set(KNOWN_GAPS) - set(a.gaps)):
        out.append(f"DEAD CENSUS: KNOWN_GAPS still reserves {ordinal}, which is now defined at "
                   f"{', '.join(d.where() for d in a.by_ordinal.get(ordinal, []))}. If that was "
                   f"deliberate, check what every citation of it now resolves to before deleting "
                   f"the entry.")
    for ordinal, cs in a.unresolvable.items():
        out.append(f"CITATION TO NOTHING: {len(cs)} site(s) cite the {ordinal} caution and "
                   f"`CONTEXT.md` defines no such ordinal: "
                   f"{', '.join(c.where() for c in cs[:4])}"
                   f"{' ...' if len(cs) > 4 else ''}. There is no census to admit it into — #183 "
                   f"paid off the last 46, and nine of them meant a caution the ordinal never "
                   f"named. Read the sentence, not the number.")
    for ordinal, lines in sorted(a.tags.items()):
        out.append(f"BARE TAG: `CONTEXT.md` names ticket {ordinal} as a bare parenthesised number "
                   f"at {', '.join(f':{line}' for line in lines)}, which is the notation the "
                   f"caution numbering uses. #218 converted the last 35 of these to the link form "
                   f"precisely so a reader could not take one for an ordinal; write "
                   f"[#{ordinal}](https://github.com/aseeber/PyFiji/issues/{ordinal}) instead.")
    for link in a.disagreeing:
        out.append(f"LINK DISAGREES: {link.where()} shows #{link.named} and opens issue "
                   f"{link.points_at}. One of the two is a typo and the rendered page shows the "
                   f"one that is not checked anywhere else.")
    for link in a.off_target:
        out.append(f"LINK OFF TARGET: {link.where()} shows #{link.named} and points at "
                   f"`{link.target}`, which is not one of this repo's issues — so the "
                   f"text-against-target reading cannot be taken for it. Every one of the 242 "
                   f"links here before #218 was an issue URL; widen this deliberately or fix the "
                   f"link.")
    forward = [c for c in a.citations if c.ordinal > a.span[1]]
    if forward:
        out.append(f"FORWARD CITATION: {len(forward)} site(s) cite an ordinal above the highest "
                   f"defined ({a.span[1]}): {', '.join(c.where() for c in forward[:4])}")
    for name, claim in CLAIMS.items():
        live = claim["of"](a)
        if live != claim["value"]:
            out.append(f"CLAIM MOVED: {name} ({claim['says']}) is {live}, and this file's "
                       f"docstring says {claim['value']}. Correct both, or delete the sentence.")
    return out


def report(a: Audit) -> str:
    lo, hi = a.span
    dupes = sum(len(ds) - 1 for ds in a.duplicates.values())
    out = [
        f"CONTEXT.md defines {len(a.definitions)} caution headings over "
        f"{len(a.by_ordinal)} distinct ordinals, spanning {lo} to {hi}.",
        f"  {dupes} definition(s) repeat an ordinal; {len(a.gaps)} ordinal(s) in the span are "
        f"defined nowhere.",
        f"  The next ordinal a caution may take is {a.next_ordinal}, and a gap is a DEAD number: "
        f"nothing cites one, and nothing is numbered into one.",
        "",
        f"Citations, over {a.files_read} tracked file(s) that decoded as UTF-8:",
        f"  {len(a.citations)} by ordinal, in {len({c.path for c in a.citations})} file(s) — "
        f"{sum(1 for c in a.citations if c.form == 'digits')} spelled in digits and "
        f"{sum(1 for c in a.citations if c.form == 'conjoined')} sharing the word `caution` with "
        f"another ordinal.",
        f"  {len(a.ticket_form)} name a ticket instead (`caution #N`) and are not resolved here.",
        f"  The other identifier space over the same range: {len(a.links)} ticket link(s) in "
        f"CONTEXT.md on {len(a.linked)} number(s), {len(set(a.linked) & set(a.by_ordinal))} of "
        f"which are also a defined ordinal — and none of that is a hazard, because the notation "
        f"says which space. {sum(len(v) for v in a.tags.values())} bare tag(s) remain, which is "
        f"the count #218 emptied and the count `findings()` holds at zero.",
        f"  {len(a.once_hidden)} reach the word across something other than whitespace and were "
        f"invisible to this census until #215 — "
        + ", ".join(f"{len(a.by_gap[f])} {f}" for f in GAP_FORMS if f != "plain") + ".",
    ]
    if a.undecodable:
        out.append(f"  {len(a.undecodable)} tracked file(s) would not decode as UTF-8 and were "
                   f"NOT read — binary assets, listed with --verbose.")
    if a.unparsed:
        out.append(f"  {sum(a.unparsed.values())} phrase(s) matched the citation shape and are "
                   f"not ordinals ({', '.join(sorted(a.unparsed)[:3])}...), so they are not "
                   f"citations.")
    if a.rejected:
        out.append(f"  {len(a.rejected)} bold heading(s) in CONTEXT.md have a colon and no "
                   f"ordinal, "
                   f"so they are not definitions.")

    if a.duplicates:
        out.append("")
        out.append("Ordinals defined more than once — there is no census that can admit one:")
        for ordinal, ds in a.duplicates.items():
            out.append(f"  {ordinal}: " + ", ".join(f"{d.where()} (`{d.spelling}`)" for d in ds))
            out.append(f"      one of them wants {a.next_ordinal}; read every citation of "
                       f"{ordinal} before moving either, because each one meant one of the two")

    if a.gaps:
        linked = a.linked
        out.append("")
        out.append("Ordinals in the span that nothing defines — dead numbers, and a link on the "
                   "same number is a ticket:")
        for ordinal in a.gaps:
            cited = len(a.unresolvable.get(ordinal, []))
            mark = f"cited {cited}x" if cited else "uncited"
            why = KNOWN_GAPS.get(ordinal, "NOT IN THE CENSUS")
            out.append(f"  {ordinal:4d}  {mark:10s}  {why}")
            where = linked.get(ordinal)
            if where:
                out.append(f"        {' ':10s}  a ticket link names {ordinal} at "
                           f"{', '.join(f':{link.line}' for link in where)}, which is the other "
                           f"identifier space and says so in its own notation")

    if a.once_hidden:
        out.append("")
        out.append("Citations that do not reach the word `caution` across whitespace. Every one is "
                   "a reader, and")
        out.append("none of them was in this census before #215 — a form the walk cannot see is "
                   "reported as absent:")
        for c in sorted(a.once_hidden, key=lambda c: (c.gap, c.path, c.line)):
            out.append(f"  {c.gap:12s}  {c.where()}  ->  the {c.ordinal} caution")

    if a.unresolvable:
        out.append("")
        out.append("Citations of an ordinal this file defines nowhere:")
        for ordinal, cs in a.unresolvable.items():
            out.append(f"  the {ordinal} caution — {len(cs)} citation(s) in "
                       f"{len({c.path for c in cs})} file(s):")
            for c in cs:
                out.append(f"      {c.where()}")

    if a.ambiguous:
        out.append("")
        out.append("Citations of an ordinal this file defines twice — each resolves to two "
                   "different cautions,")
        out.append("and this list is a renumber's oracle and not its instructions: it says which "
                   "citations are")
        out.append("ambiguous and never which of the two each one meant. #184 read 20 by hand:")
        for ordinal, cs in a.ambiguous.items():
            out.append(f"  the {ordinal} caution — {len(cs)} citation(s): "
                       + ", ".join(c.where() for c in cs))

    problems = findings(a)
    out.append("")
    if problems:
        out.append(f"{len(problems)} finding(s):")
        out.extend("  " + p for p in problems)
    else:
        out.append(f"No findings: no ordinal is defined twice, no citation names an ordinal this "
                   f"file defines nowhere, every gap is in the census above with a reason beside "
                   f"it, and the {len(CLAIMS)} figures this tool's own docstring states all hold.")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="exit 1 on a new duplicate, gap, dangling citation, or a dead census "
                         "entry")
    ap.add_argument("--next", action="store_true",
                    help="print the ordinal a new caution takes, alone, and nothing else")
    ap.add_argument("--verbose", action="store_true",
                    help="also list the files that would not decode and the rejected headings")
    args = ap.parse_args(argv)

    a = audit()
    if args.next:
        print(a.next_ordinal)
        return 0

    print(report(a))
    if args.verbose:
        if a.undecodable:
            print("\nTracked files that would not decode as UTF-8:")
            for rel in a.undecodable:
                print(f"  {rel}")
        if a.rejected:
            print("\nBold headings with a colon that are not ordinals:")
            for line, phrase in a.rejected:
                print(f"  CONTEXT.md:{line}  `{phrase}`")

    return 1 if args.check and findings(a) else 0


if __name__ == "__main__":
    raise SystemExit(main())
