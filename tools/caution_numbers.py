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
    **Ninety-third: ...                    58 definitions, ordinals 9-68 / 92-99
    **One hundred and third: ...           34 definitions, ordinals 100-133, spaced not hyphenated

That is 115 headings over 115 distinct ordinals, spanning 9 to 133.

A parser written to the ticket's letter reports 81 of the 115 definitions, spans 9 to 99, and cannot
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

THE NUMBERS HAVE READERS ALL OVER THE TREE, AND 46 OF THEM POINT AT NOTHING
==========================================================================
The count is the smallest thing wrong here. Most of the citations are not in `CONTEXT.md` at all —
they are in ADRs, wayfinder findings docs, `src/`, `tests/` and `tools/`, across a hundred and
fifty files and more, which makes the numbering a repo-wide index rather than one file's tidiness.
The report prints the split and it is deliberately not pinned; see `CLAIMS`. **Five ordinals that
the file defines nowhere are cited 46 times across 35 files**, and one of them — the
*thirty-ninth*, cited **24 times** in ADR 0020, eight findings docs, four modules, five test files
and two tools — is a number the string `thirty-ninth` does not appear anywhere in `CONTEXT.md` to
define. Its citers all agree on the content (*a line can be redundant in the original and still
worth transcribing*), so the caution is real, canonical and unnumbered; the number its readers use
was never assigned. **0 citations resolve to two different cautions each**, and until #184 there
were 18 — every one of them naming one of four ordinals this file defined twice. The clause that
reports them stays, because the population it guards is the one that comes back the moment a
heading takes a number that is already in use.

**And the 18 was the tool's reach rather than the population, which is worth knowing before
trusting any of these totals.** #184 read 20: `tools/samples_survey.py:281` puts the two words
either side of a `#:` continuation and `tools/write_census.py:410` hyphenates the join, so neither
is a citation to `CITATION` and both are one to a reader.
[#215](https://github.com/aseeber/PyFiji/issues/215) owns the widening and the four other sites it
will move; the two were re-pointed by hand. A census that cannot see a citation form reports it as
*absent*, which is the direction that does not announce itself.

**And the numbering cannot be recovered by counting.** Ordinal 39's target sits at `CONTEXT.md:828`
and ordinal 27's at `:868`, so any scheme that numbers cautions in document order would have to put
39 before 27. No positional rule produces both, which rules out reconstruction from the file and is
why this tool **reports** the dangling citations rather than repairing them.

WHY THE GAPS ARE RESERVED, NOT FREE
===================================
Ten ordinals inside the span are defined nowhere, and `git log -S` says none of them ever was —
they were skipped at authoring time, not deleted. It is tempting to fill them, and it must not be
done: **five of the ten are already cited**, so numbering a caution `twenty-seventh` would silently
retarget two existing citations onto a caution that has nothing to do with what they describe. A
dangling pointer is loud; a pointer that resolves to the wrong thing is the defect this repository
spends most of its ratchets on. `--next` therefore answers with one number — `max + 1` — and the
report labels the gaps *reserved*.

WHAT `--check` RATCHETS, IN BOTH DIRECTIONS
==========================================
`KNOWN_GAPS` and `CITED_GAPS` are a census beside a bound, the shape `claim_audit.TRIAGE_ADMITS`
uses: the state is recorded so a widening shows up in a diff. It fails on a **new** duplicate, gap,
or unresolvable citation — and equally on a census entry that no longer holds, because a list nobody
has to edit when the file changes is the defect one level up. Both directions have fired for
`command_survey.MECHANISM_NAMES` on one commit, which is the precedent.

**There were three, and `KNOWN_DUPLICATES` is gone rather than empty.** #184 renumbered the four
ordinals it admitted, and emptying it would have left exactly what the sentence above condemns: a
list nobody has to edit. Deleted, a repeated ordinal is a finding with nothing that can excuse it,
and the branch that reported a dead entry for it is deleted too rather than left unreachable — it
fired four times as the renumber landed, which is what a census entry is for on its way out.

FOUR CITATION FORMS, AND ONE OF THEM IS A DIFFERENT NAMESPACE
=============================================================
Measured over every tracked file, and the report has the split. Most citations spell one ordinal in
words. A few conjoin two ordinals under one plural `cautions` (`parse_ordinals`). Two spell the
ordinal in digits — `CONTEXT.md's 31st caution`, in `tools/jdk_decoders.py` and the `.tsv` it
writes. And one uses no ordinal at all: `docs/wayfinder/smfret-calls.md:453`'s *"caution #88 raised
and #90 sharpened"*, which names the **ticket** that produced the caution.

That last one is the file's own early convention read back out: the unnumbered cautions carry a
`(#N)` tag, and `(#26)`, `(#27)` and `(#41)` are tags on three of the five dangling ordinals. Two
identifier namespaces, one word, overlapping in the range that matters. `cautions #N` is counted
and named and never resolved, because resolving it would require deciding which namespace it meant.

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
CITATION = re.compile(rf"\b((?:{_ANY_WORD})(?:{_JOIN}(?:{_ANY_WORD})){{0,7}})\s+cautions?\b", re.I)

#: `CONTEXT.md's 31st caution` — two sites, and both resolve.
CITATION_DIGITS = re.compile(r"\b(\d{1,3})(?:st|nd|rd|th)\s+cautions?\b", re.I)

#: `caution #88` — the *ticket* that produced a caution, not an ordinal. Counted, named, never
#: resolved; see the docstring's namespace section.
CITATION_TICKET = re.compile(r"cautions?\s+#(\d{1,4})\b", re.I)

# There is no `KNOWN_DUPLICATES` here, and its absence is the ratchet.
# [#184](https://github.com/aseeber/PyFiji/issues/184) renumbered the capitalised
# `**Eightieth:`-`**Eighty-third:` block onto 129-132 and deleted the census that admitted the four
# it held, so a repeated ordinal is a finding with nothing left to excuse it. Emptying the dict
# would have been the opposite: a list nobody has to edit is how a census stops describing the file,
# which is what its own dead-entry clause existed to catch. See the docstring's ratchet section.

#: Ordinals in the span that are defined nowhere. `git log -S'**Fortieth'` and its siblings say no
#: definition was ever committed for any of them, so these are skips at authoring time and not
#: deletions. **Reserved, not free** — see the docstring. The value is why the ordinal is here.
KNOWN_GAPS = {
    17: "never authored; nothing cites it",
    18: "never authored; nothing cites it",
    23: "never authored; nothing cites it, though `(#23)` tags a caution at :568",
    24: "never authored; nothing cites it, though `(#24)` tags a caution at :593",
    25: "never authored; nothing cites it, though `(#25)` tags a caution at :579",
    26: "never authored; 7 citations, all meaning :854's *a value measured twice can still be "
        "measured once*, which carries the tag `(#26)`",
    27: "never authored; 2 citations, both meaning :868's *nothing executes a comment*, "
        "tag `(#27)`",
    39: "never authored; 24 citations in 20 files, all meaning :828's *a line can be redundant in "
        "the original and still worth transcribing*, which carries no tag at all",
    40: "never authored; 10 citations, all meaning *a condition PyFiji adds needs the same "
        "justification as a divergence*, which is in no paragraph of this file",
    41: "never authored; 3 citations, all meaning *what is read must be read the way the running "
        "Fiji reads it*",
}

#: How many citations each dangling ordinal is admitted to have. A new one is a finding; a
#: disappearing one is a finding too, because it means somebody edited a citation without editing
#: the census, and the next reader cannot tell whether the population shrank or the walk broke.
#:
#: **39 went from 23 to 24 without a citation being written**, which is
#: [#181](https://github.com/aseeber/PyFiji/issues/181) and is a finding about this tool rather
#: than about the tree. `CITATION` scans whole file text and its `\s+` crosses a newline, but not
#: the `#` a continuation line carries — so `plugins.py`'s citation, which had *thirty-ninth* at
#: the end of one comment line and *caution* at the start of the next, was invisible until an
#: unrelated rewrite put the two words together. **Four more are hidden the same way today**
#: (ordinals 12, 14, 28 and 33, in `slice-readers.md`, `image_plus.py`, `new_image_survey.py` and
#: `run_order_tiers.py`), measured but deliberately not fixed here: widening the pattern moves
#: four more counts, and the caution census has a ticket of its own.
CITED_GAPS = {26: 7, 27: 2, 39: 24, 40: 10, 41: 3}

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
    "definitions": {"value": 115, "of": lambda a: len(a.definitions),
                    "in_prose": "81 of the 115 definitions",
                   "says": "caution headings in CONTEXT.md"},
    "two_frame": {"value": 81,
                  "of": lambda a: sum(1 for d in a.definitions if " " not in d.spelling),
                  "in_prose": "81 of the 115 definitions",
                   "says": "definitions whose ordinal is spelled without a space, which is what a "
                           "parser written to #159's two-frame letter can see"},
    "distinct": {"value": 115, "of": lambda a: len(a.by_ordinal),
                 "in_prose": "115 headings over 115 distinct ordinals",
                   "says": "distinct ordinals they define"},
    "highest": {"value": 133, "of": lambda a: a.span[1], "in_prose": "spanning 9 to 133",
                   "says": "the highest ordinal defined"},
    "frame_the_caution": {"value": 23,
                          "of": lambda a: sum(1 for d in a.definitions if d.spelling.islower()),
                          "in_prose": "23 definitions, ordinals 69-91",
                   "says": "definitions in the `**The Nth caution:` frame, which is the "
                                  "only lowercase one"},
    "frame_bare": {"value": 58,
                   "of": lambda a: sum(1 for d in a.definitions
                                       if not d.spelling.islower() and " " not in d.spelling),
                   "in_prose": "58 definitions, ordinals 9-68",
                   "says": "definitions in the bare capitalised `**Nth:` frame"},
    "frame_spelled": {"value": 34,
                      "of": lambda a: sum(1 for d in a.definitions if " " in d.spelling),
                      "in_prose": "34 definitions, ordinals 100-133",
                   "says": "definitions in the spaced `**One hundred and Nth:` frame"},
    "dangling": {"value": 46, "of": lambda a: sum(len(cs) for cs in a.unresolvable.values()),
                 "in_prose": "cited 46 times across 35 files",
                   "says": "citations of an ordinal defined nowhere"},
    "dangling_files": {"value": 35,
                       "of": lambda a: len({c.path for cs in a.unresolvable.values()
                                            for c in cs}),
                       "in_prose": "cited 46 times across 35 files",
                   "says": "files holding one"},
    "ambiguous": {"value": 0, "of": lambda a: sum(len(cs) for cs in a.ambiguous.values()),
                  "in_prose": "**0 citations resolve to two different cautions each**",
                   "says": "citations of an ordinal defined twice"},
}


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
    form: str                                        # "words" or "digits"

    def where(self) -> str:
        return f"{self.path}:{self.line}"


@dataclasses.dataclass
class Audit:
    definitions: list[Definition]
    rejected: list[tuple[int, str]]                  # bold-open headings that are not ordinals
    citations: list[Citation]
    ticket_form: list[tuple[str, int, str]]          # `caution #N`, a different namespace
    unparsed: collections.Counter                    # `<words> caution` that is not an ordinal
    files_read: int
    undecodable: list[str]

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
    def unresolvable(self) -> dict[int, list[Citation]]:
        """Citations whose ordinal this file defines nowhere."""
        defined = set(self.by_ordinal)
        out: dict[int, list[Citation]] = collections.defaultdict(list)
        for c in self.citations:
            if c.ordinal not in defined:
                out[c.ordinal].append(c)
        return dict(sorted(out.items()))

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
        is_context = pathlib.Path(rel).name == "CONTEXT.md"
        starts = [0]
        for line in text.splitlines(keepends=True):
            starts.append(starts[-1] + len(line))

        def line_of(offset: int) -> int:
            lo, hi = 0, len(starts) - 1
            while lo < hi - 1:
                mid = (lo + hi) // 2
                if starts[mid] <= offset:
                    lo = mid
                else:
                    hi = mid
            return lo + 1

        for m in CITATION.finditer(text):
            ordinals = parse_ordinals(m.group(1))
            line = line_of(m.start())
            if not ordinals:
                unparsed[re.sub(r"\s+", " ", m.group(1).strip().lower())] += 1
                continue
            if is_context and line in definition_lines:
                continue                              # the heading is the definition, not a reader
            form = "words" if len(ordinals) == 1 else "conjoined"
            for ordinal in ordinals:
                cites.append(Citation(ordinal, rel, line, m.group(1), form))
        for m in CITATION_DIGITS.finditer(text):
            cites.append(Citation(int(m.group(1)), rel, line_of(m.start()), m.group(0), "digits"))
        for m in CITATION_TICKET.finditer(text):
            ticket_form.append((rel, line_of(m.start()), m.group(0)))

    return Audit(defs, rejected, cites, ticket_form, unparsed, read, undecodable)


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
                   f"deliberate, check what the {CITED_GAPS.get(ordinal, 0)} citation(s) of it "
                   f"now "
                   f"resolve to before deleting the entry.")
    for ordinal, cs in a.unresolvable.items():
        admitted = CITED_GAPS.get(ordinal)
        if admitted is None:
            out.append(f"CITATION TO NOTHING: {len(cs)} site(s) cite the {ordinal} caution and "
                       f"`CONTEXT.md` defines no such ordinal: "
                       f"{', '.join(c.where() for c in cs[:4])}"
                       f"{' ...' if len(cs) > 4 else ''}")
        elif len(cs) != admitted:
            out.append(f"CITATION COUNT MOVED: {ordinal} is cited {len(cs)} time(s), "
                       f"CITED_GAPS admits {admitted}. Update the census with what moved.")
    for ordinal in sorted(set(CITED_GAPS) - set(a.unresolvable)):
        out.append(f"DEAD CENSUS: CITED_GAPS admits {ordinal}, which nothing cites any more.")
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
        f"  The next ordinal a caution may take is {a.next_ordinal}. The gaps are RESERVED, not "
        f"free — {len(CITED_GAPS)} of them are already cited.",
        "",
        f"Citations, over {a.files_read} tracked file(s) that decoded as UTF-8:",
        f"  {len(a.citations)} by ordinal, in {len({c.path for c in a.citations})} file(s) — "
        f"{sum(1 for c in a.citations if c.form == 'digits')} spelled in digits and "
        f"{sum(1 for c in a.citations if c.form == 'conjoined')} sharing the word `caution` with "
        f"another ordinal.",
        f"  {len(a.ticket_form)} name a ticket instead (`caution #N`) and are not resolved here.",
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
        out.append("")
        out.append("Ordinals in the span that nothing defines:")
        for ordinal in a.gaps:
            cited = len(a.unresolvable.get(ordinal, []))
            mark = f"cited {cited}x" if cited else "uncited"
            why = KNOWN_GAPS.get(ordinal, "NOT IN THE CENSUS")
            out.append(f"  {ordinal:4d}  {mark:10s}  {why}")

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
        out.append(f"No findings: no ordinal is defined twice, every gap and dangling citation is "
                   f"in the census above with a reason beside it, and the {len(CLAIMS)} figures "
                   f"this tool's own docstring states all hold.")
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
