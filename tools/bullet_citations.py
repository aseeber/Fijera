"""Which prose names a bullet by its POSITION, and whether the bullet there still says it —
[#216](https://github.com/aseeber/PyFiji/issues/216).

    python tools/bullet_citations.py                 # the census
    python tools/bullet_citations.py --check         # the ratchet
    python tools/bullet_citations.py --file CONTEXT.md      # one path
    python tools/bullet_citations.py --targets       # every resolved target, with its bullets

WHAT WENT WRONG, AND WHY A COUNT-THE-BULLETS CHECK WOULD NOT HAVE SEEN IT
=========================================================================
[#181](https://github.com/aseeber/PyFiji/issues/181) added a fourth entry to
`executer.ROW_DECLARATIONS`, whose `#:` block is a bulleted list. Five sentences elsewhere
pointed at that block's **bullet 4** and meant `BUILT_LABELS`, which was in position 4 because
there were three of them. All five became wrong on the insertion and **nothing was red**; they
were found by a grep run on a hunch.

#216's own body weighed the obvious instrument and doubted it, correctly: a checker that
verifies *the Nth item exists* **would have caught none of the five**, because a fourth one
did exist. An index into a list that grew is not a dangling pointer, it is a pointer that
resolves to the wrong thing, and this repository spends most of its ratchets on that
difference (`CONTEXT.md`'s account of `caution_numbers.KNOWN_GAPS`: *a dangling pointer is
loud; a wrong one is not*).

**THIS FILE WRITES EVERY POSITION AS `bullet N` AND NEVER AS `Nth bullet`, AND THAT IS NOT
STYLE.** The corpus below is `git ls-files`, this file is in it, and the pattern this tool
hunts is a position word immediately in front of the word — so a docstring explaining the
defect in the defect's own word order **is** one, and would be read as a live citation into a
`§7` that a `.py` file cannot have. `tools/range_citations.py` shipped with exactly that: of
its 14 first findings, one was its own docstring and three were sites its worked examples had
added to the very debts the ticket had pinned. A tool that counts a spelling cannot spell it
while explaining itself; the inverse word order says the same thing and cannot match.
`tools/redaction_sweep.py` writes its terms in halves for the same reason, and
`tests/test_bullet_citations.py` assembles every fixture at run time.

THE RULE, AND WHY IT IS THE SAME ONE THE REPO HAS ALREADY MADE TWICE
====================================================================
**Cite the position and quote the thing.** A citation that carries, beside the ordinal,
something the bullet itself says — a quoted fragment or a backticked name — states two facts
at once, and the second decides the first with no authored table. The ordinal becomes
navigation; the quotation becomes the claim.

That is `tools/line_citations.py`'s argument verbatim, one subject over — *"a citation that
names a line and a value in the SAME statement is the exception, and the oracle is inside the
claim"* — and `tools/prose_pins.py`'s, where the pin's own binding decides the sentence about
it. Neither of those needed a new kind of reasoning and neither does this one.

`src/pyfiji/ij1/browser_launcher.py` was already written this way and is the worked example:

    #: `executer.ROW_DECLARATIONS`' first
    #: bullet: `label -> argument`, the argument being what the props entry carries ...

`label -> argument` is what `MENU_ROWS`' entry opens with. Move that entry and the sentence
goes red; count to it wrongly and the sentence goes red. Nothing else in the tree could have
told you either. **The copy above is checked exactly like the original** — it is in the corpus,
it names the same symbol and quotes the same span, and that is the property to want from a
worked example rather than an exemption for it.

TARGETS: THREE KINDS RESOLVE HERE, ONE CANNOT, AND THE FOURTH IS THE DEFECT
===========================================================================
A citation resolves when the sentence **names** what it is counting inside:

| named as | resolves to | worked site |
| --- | --- | --- |
| `` the <ordinal> caution's `` | that `CONTEXT.md` paragraph's list, via `caution_numbers` | `CONTEXT.md`'s 114th |
| `§N's` | the **citing** document's `## N.` section | `the-stale-count.md` §7 |
| `` `module.SYMBOL`' `` | the `#:` block or docstring that binds the name | `executer.ROW_DECLARATIONS` |
| `#N's`, `the ticket's` | a GitHub issue body — **no offline oracle, ever** | `#172`, bullet 5 |

A ticket body is not reachable from a clone with no network, so those are **counted and named
rather than dropped** — `docs/agents/measuring.md`'s rule that a sweep asserting an absence
owes a count of what it read. They are also the one target this repo does not edit: a closed
issue's list is frozen, which is why the ruling lets them keep the ordinal.

A `§N` **qualified by another document** — `` `image-math.md` §5 ``, `ADR 0007 §6` — is a fifth
kind and is counted rather than resolved, because reading it as a section of the citing
document would be a *silent wrong answer*. See `_ELSEWHERE` for why the guard is built and the
resolution is not.

**And the fourth kind is a citation that names no target at all** — a bare *"bullet 2"* of
nothing in particular, whose reader has to guess which list is meant from where the sentence
sits. That is not resolvable and is not meant to be: `unanchored:` covers it, because the fix
is the same one. Name the item and the ordinal is not needed.

WHY `caution_numbers` IS IMPORTED RATHER THAN RE-SPELLED
========================================================
The ordinal vocabulary, the ordinal *parser*, and the gap that lets a citation wrap across a
`#:` or `>` continuation are all measured things that live in `tools/caution_numbers.py`, and
[#215](https://github.com/aseeber/PyFiji/issues/215) is what the last re-spelling of them
cost — two citations invisible to a census because one file put the two words either side of a
continuation and another hyphenated the join. Copying the pattern here is how the two readers
drift apart; that file's own docstring says so about its own two readers. This module needs
`definitions()` anyway to resolve a caution, so the dependency is real rather than tidy.

**One site in this tree wraps**, and it is `browser_launcher.py:199-200` above — the same
blindness in a different reader, which is the shape #216's body predicted and the reason the
gap is not `\\s+`.

THE GATES, AND WHAT EACH ONE IS MEASURED TO REMOVE
===================================================
1. **The anchor is looked for FORWARD only**, from the end of the word `bullet`. Backwards is
   where the *target* sits, and the target is usually backticked — `` `executer.ROW_DECLARATIONS` ``
   is a code span four characters in front of its own citation, so a symmetric window makes
   every symbol citation its own anchor and the check vacuous.
2. **It stops at the paragraph break**, so a quotation in the next paragraph is not this
   sentence's evidence.
3. **`ANCHOR_REACH` characters**, and the number is the tree's rather than a taste: the
   longest real anchor gap here is the citation of `the-stale-count.md` §7, bullet 3, whose
   quotation lands 88 characters after it because a sentence of explanation sits between them.
   Read the live distribution off the census.
4. **An anchor shorter than `ANCHOR_MIN` is not one.** A three-character code span (`§7`,
   `12`, `IJ`) occurs in half the bullets in this repository, so a short match is a
   coincidence rather than a claim.

WHAT IT CANNOT DO, SAID PLAINLY
================================
It cannot tell whether the citing sentence is *about* the bullet it points at. It can tell
whether the words it quotes are in there. That is strictly weaker than a reader and strictly
stronger than nothing, and it is enough for the whole of #181's defect: a bullet that moved
takes its own words with it.

It also does not resolve `§N` in a document whose sections are unnumbered. Two sites in this
tree cite one, and both turned out to be pointing at nothing at all — see the resolution.
"""
from __future__ import annotations

import argparse
import collections
import functools
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import caution_numbers as cn

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: Counted from the front. `caution_numbers`' own vocabulary, for the reason the docstring
#: gives: one ordinal parser, taught once.
FROM_FRONT = dict(cn._STANDALONE)

#: Counted from the back. The same hazard from the other side — appending a bullet retargets
#: `last` exactly as inserting one retargets `third`. `final` and `penultimate` have **no**
#: specimen in this tree and are here on `caution_numbers.CITATION_DIGITS`' argument: a reader
#: who writes one tomorrow should not have to discover that the two spellings diverged.
FROM_BACK = {"last": -1, "final": -1, "penultimate": -2}

_ANY_POSITION = "|".join(re.escape(w) for w in
                        sorted(set(FROM_FRONT) | set(FROM_BACK), key=len, reverse=True))

#: `<position> bullet`, with `caution_numbers`' wrap-tolerant gap between the two words.
CITE = re.compile(rf"\b(?P<pos>{_ANY_POSITION})(?P<gap>{cn._GAP})bullets?\b", re.I)

#: How far forward an anchor may START. Gate 3 — measured, the tree's longest real gap is 90
#: characters once the wrap is folded out (the citation of `the-stale-count.md` §7, bullet 3,
#: where a sentence of explanation sits between the ordinal and the quotation), and this is
#: the round
#: number above it with room. A wider window buys nothing and costs the check's meaning,
#: because any quotation in reach starts counting as evidence.
#:
#: It bounds the anchor's **start** and not the window's length, which is not a detail: an
#: earlier draft truncated the folded window to this many characters and cut that same
#: quotation in half between its two quote marks, so the site read as carrying no anchor at
#: all. A bound on where evidence may begin is a rule; a bound on how much text the pattern
#: may see is a way to lose the end of it.
ANCHOR_REACH = 120

#: Gate 4. Below this a code span is a coincidence: `§7`, `IJ`, `:88` and `12` are everywhere.
ANCHOR_MIN = 6

#: A quotation, in the forms this tree writes one: straight or curly, bare or wrapped in the
#: emphasis markers a document quotes with. The negated body is what keeps it from spanning
#: two separate quotations.
_QUOTED = re.compile(rf'"(?P<q>[^"]{{{ANCHOR_MIN},}}?)"|“(?P<c>[^”]{{{ANCHOR_MIN},}}?)”')

#: A code span, which is the WEAKER of the two and is why `report` prints the split. A quoted
#: fragment is a deliberate act of copying; a code span next to a citation may be the citing
#: sentence's own subject rather than anything the bullet says. Both are needed —
#: `browser_launcher.py`'s anchor is `` `label -> argument` `` and there is no quotation
#: anywhere near it — so a quotation WINS wherever both are in reach, and only the residue
#: rests on a span.
_SPAN = re.compile(rf"`(?P<s>[^`]{{{ANCHOR_MIN},}}?)`")

#: A line break and whatever continues it, folded to one space before the anchor search. This
#: repository wraps at about 96 characters and quotes freely, so most quotations cross a line:
#: `affine-fit.md:281`'s *"Neither can change a sampled pixel"* breaks after `sampled` and
#: continues behind a `>`. A pattern that refuses to cross a newline reads that as no
#: quotation at all and falls through to whatever code span comes next — which is how a real
#: anchor gets replaced by a coincidence.
_UNWRAP = re.compile(r"[^\S\n]*\n[^\S\n]*(?:#:?|//|>|\*(?!\*))?[^\S\n]*")

#: A floor rather than a target, the shape `prose_pins.CHECKABLE_FLOOR` uses: a pattern edit
#: that silently stops matching leaves every other clause green. #216 derived **19 over 14
#: files** at `71cd198` and left 18 over 12 (three citations rewritten out of the population,
#: two added by this file); the floor sits well under both and moves only when the corpus
#: really shrinks. **Not** pinned to the exact figure, which would go red on every document
#: added.
POPULATION_FLOOR = 10

#: The kinds a target can be, in the order `target_of` tries them. `ticket` is last because
#: `#N` is the loosest pattern of the five and a caution or a section names itself first.
KINDS = ("caution", "section", "elsewhere", "symbol", "ticket")

#: Which kinds this repo resolves. `ticket` cannot be resolved by anything offline; `elsewhere`
#: could be and deliberately is not — see `_ELSEWHERE`.
RESOLVABLE = ("caution", "section", "symbol")


def tracked(root: pathlib.Path | None = None) -> list[str]:
    """Every tracked path — the population is the repo's own, as `prose_pins` has it."""
    out = subprocess.run(["git", "ls-files"], capture_output=True, cwd=str(root or ROOT))
    return [f for f in out.stdout.decode("utf-8").split("\n") if f.strip()]


def corpus(root: pathlib.Path | None = None) -> list[tuple[str, str]]:
    """`[(path, text)]` over every tracked file that decodes as UTF-8."""
    root = root or ROOT
    out = []
    for rel in tracked(root):
        try:
            with open(os.path.join(str(root), rel), encoding="utf-8") as fh:
                out.append((rel, fh.read()))
        except (UnicodeDecodeError, OSError):
            continue
    return out


# --------------------------------------------------------------------- reading the bullets
#: What a line may carry in front of a list marker and still be prose this repo wrote: a `#:`
#: attribute comment, a plain `#` comment, a blockquote, or nothing.
_PREFIX = re.compile(r"^(?:#:?|>)?[^\S\n]?")

#: A top-level list item. Indentation is what separates an item from its continuation, so the
#: marker has to sit at column 0 of the *unprefixed* line.
_ITEM = re.compile(r"^[*\-][^\S\n]+(?P<body>\S.*)$")


def _unprefix(line: str) -> str:
    """One `#:`/`#`/`>` marker peeled, so a docstring bullet and a document bullet read alike."""
    return _PREFIX.sub("", line, count=1)


def bullets_in(block: list[str]) -> tuple[list[str], int]:
    """The top-level list items of a block, and how many separate lists they came from.

    An item is a `*` or `-` at column 0 of the unprefixed line; it runs until the next such
    marker or until an unindented non-blank line, which is where the list ends and prose
    starts again. Continuation lines are joined with a space so a wrapped bullet is one
    string — an anchor quotation is routinely split across two lines and searching line by
    line would miss every one of them.

    The **list count** is returned rather than swallowed: a block holding two lists makes an
    ordinal genuinely ambiguous, and a tool that silently concatenated them would answer
    confidently about a question with two answers. `report` names every citation counting
    inside one, and there are **none** in this tree — the first that appears is evidence that a
    `§N` is too coarse a target.
    """
    items: list[list[str]] = []
    lists, in_list = 0, False
    for raw in block:
        line = _unprefix(raw)
        m = _ITEM.match(line)
        if m:
            if not in_list:
                lists += 1
                in_list = True
            items.append([m.group("body").strip()])
            continue
        if not line.strip():
            continue                                    # a blank line does not end a list
        if line[:1].isspace() and items and in_list:
            items[-1].append(line.strip())              # an indented continuation
            continue
        in_list = False
    return [" ".join(part) for part in items], lists


@functools.lru_cache(maxsize=8)
def _caution_index(text: str) -> tuple[tuple[str, ...], tuple[tuple[int, int], ...]]:
    """Parse `CONTEXT.md` caution definitions once per file contents."""
    defs, _ = cn.definitions(text)
    return tuple(text.split("\n")), tuple((d.ordinal, d.line) for d in defs)


def _caution_block(ordinal: int, root: pathlib.Path | None = None) -> list[str] | None:
    """`CONTEXT.md`'s paragraph for one caution ordinal, ending where the next one opens."""
    path = (root or ROOT) / "CONTEXT.md"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    lines, defs = _caution_index(text)
    here = [line for ord_, line in defs if ord_ == ordinal]
    if len(here) != 1:                     # 0 is a dangling citation, 2 is a duplicate heading
        return None
    starts = sorted(line for _ord, line in defs)
    after = [s for s in starts if s > here[0]]
    return list(lines[here[0] - 1:(after[0] - 1 if after else len(lines))])


#: `## 7. Title` — the numbered section form every `docs/wayfinder` document uses. A document
#: whose `##` headings carry no number cannot be cited this way, and two sites tried; see the
#: module docstring.
_NUMBERED_HEADING = re.compile(r"^##[^\S\n]+(?P<n>\d+)\.")


def _section_block(text: str, number: int) -> list[str] | None:
    """One `## N.` section of a document, up to the next `##` at the same level."""
    lines = text.split("\n")
    heads = [i for i, line in enumerate(lines) if line.startswith("## ")]
    for i in heads:
        m = _NUMBERED_HEADING.match(lines[i])
        if m and int(m.group("n")) == number:
            after = [k for k in heads if k > i]
            return lines[i:(after[0] if after else len(lines))]
    return None


#: `NAME = ` or `NAME: <type> = ` at column 0 — a module-level binding, which is what a
#: `` `module.SYMBOL` `` citation names. Anything indented belongs to a class or a function and
#: is not what the citing sentence means by *the symbol*.
_BINDING = re.compile(r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*(?::[^=\n]+)?=")

#: A `def`/`class` of the same name, whose docstring is where its bullets are.
_DEFINITION = re.compile(r"^(?:def|class)\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)\b")


def _symbol_block(dotted: str, files: dict[str, str]) -> list[str] | None:
    """The `#:` block above a module-level binding, or a `def`/`class`'s docstring.

    `files` is `{path: text}` so the walk is done once per run rather than once per citation.
    A dotted name restricts the search to `<module>.py`; a bare one has to be unique in the
    tree, because two modules binding the same name make the citation ambiguous and a tool
    that picked one of them would be inventing the answer.
    """
    parts = dotted.split(".")
    name = parts[-1]
    module = parts[-2] if len(parts) > 1 else None
    found = []
    for rel, text in files.items():
        if not rel.endswith(".py"):
            continue
        if module and pathlib.PurePosixPath(rel).stem != module:
            continue
        lines = text.split("\n")
        for i, line in enumerate(lines):
            m = _BINDING.match(line)
            if m and m.group("name") == name:
                lo = i
                while lo > 0 and lines[lo - 1].startswith("#:"):
                    lo -= 1
                if lo < i:
                    found.append(lines[lo:i])
                continue
            d = _DEFINITION.match(line)
            if d and d.group("name") == name:
                found.append(_docstring_lines(lines, i))
    return found[0] if len(found) == 1 else None


def _docstring_lines(lines: list[str], start: int) -> list[str]:
    """The body of the docstring opening under `lines[start]`, quotes stripped and DEDENTED.

    Dedented by the opening quote's own column, because `bullets_in` decides an item by its
    marker sitting at column 0 and a docstring's list is indented by however deep the `def`
    is. Without it a function's list reads as no list at all, which is a silent `unresolved:`
    on every symbol citation into one.
    """
    for i in range(start + 1, min(start + 6, len(lines))):
        stripped = lines[i].lstrip()
        if stripped.startswith(('"""', "'''")):
            quote = stripped[:3]
            indent = len(lines[i]) - len(stripped)
            body = [stripped[3:]]
            if body[0].rstrip().endswith(quote):
                return [body[0].rstrip()[:-3]]
            for j in range(i + 1, len(lines)):
                if lines[j].strip().startswith(quote):
                    break
                body.append(lines[j][indent:] if lines[j][:indent].isspace()
                            else lines[j].lstrip())
            return body
        if stripped:
            return []
    return []


# ------------------------------------------------------------------- reading the citations
#: `caution('s)?` immediately in front of the position word. The words before it are handed to
#: `parse_ordinals`, which is the only thing that decides whether they are an ordinal — the
#: same division of labour `caution_numbers.HEADING` makes between a frame and a number.
_CAUTION_BEFORE = re.compile(r"(?P<words>[A-Za-z][A-Za-z0-9 \-‐-―]{0,60})"
                             r"\s+cautions?(?:'s|’s|'|’)?\s*$", re.I)

#: The separators `parse_ordinal` splits an ordinal on, so a candidate is tokenised the way the
#: parser will read it.
_ORD_SPLIT = re.compile(r"[\s\-‑–]+")

#: How many words in front of `caution` may be part of its ordinal. Eight, the window
#: `caution_numbers.CITATION` measured — *One hundred and forty-sixth* is five with the article.
_ORD_WORDS = 8


def _ordinal_before(words: str) -> int | None:
    """The ordinal at the end of a phrase, or None — LONGEST suffix that parses, not shortest.

    `search` finds the leftmost match and a lazy quantifier only minimises inside it, so a
    single pattern reads *"This is the hundred-and-fourteenth"* as one phrase and
    `parse_ordinals` rejects the lot. Walking suffixes from the right and keeping the longest
    that parses is what tells `hundred-and-fourteenth` from the `fourteenth` inside it: `and`
    is in `caution_numbers._IGNORED`, so the short suffix parses **as 14** and the long one as
    114, and taking the first hit would silently cite the wrong caution.
    """
    tokens = [t for t in _ORD_SPLIT.split(words.strip()) if t]
    best = None
    for k in range(1, min(_ORD_WORDS, len(tokens)) + 1):
        values = cn.parse_ordinals(" ".join(tokens[-k:]))
        if len(values) == 1:
            best = values[0]
    return best
_SECTION_BEFORE = re.compile(r"§\s*(?P<n>\d+)(?:'s|')?\s*$")

#: A `§N` **qualified by another document** — `` `image-math.md` §5 ``, `ADR 0007 §6`, both of
#: which this tree writes. Reading one as a section of the CITING document is a silent wrong
#: answer, which is worse than no answer and is the thing this tool exists to end, so it is
#: given its own kind and counted rather than resolved. Resolving it is buildable — the corpus
#: is already in hand — and there is **no specimen**: every `§N` beside a position word here
#: names the document it sits in. A branch no specimen exercises is decoration
#: (`docs/agents/measuring.md`), so what is built is the guard, and
#: `tests/test_bullet_citations.py` plants the case rather than waiting for one.
_ELSEWHERE = re.compile(r"(?:`[^`\n]+\.md`|\b[\w.-]+\.md\b|\bADR\s+\d{4}\b)[^\n§]{0,20}$",
                        re.I)
_SYMBOL_BEFORE = re.compile(r"`(?P<name>[A-Za-z_][A-Za-z0-9_.]*)`(?:'s|')\s*$")
_TICKET_BEFORE = re.compile(r"(?:#(?P<n>\d+)|the ticket)(?:'s|')?\s*$", re.I)

#: What may sit between the target and the position word without breaking the bond: the
#: possessive already eaten above, plus the emphasis markers a document wraps an ordinal in.
#: `’` is the curly apostrophe, which this tree writes in a handful of places.
_TAIL = re.compile(r"[\s*_’]+$")


def target_of(before: str) -> tuple[str, str] | None:
    """What the text in front of a position word says the list belongs to, or None.

    `before` is everything on the citation's own line up to the position word, with the wrap
    already folded out. Tried in `KINDS` order.
    """
    text = _TAIL.sub("", before)
    m = _CAUTION_BEFORE.search(text)
    if m:
        value = _ordinal_before(m.group("words"))
        if value is not None:
            return "caution", str(value)
    m = _SECTION_BEFORE.search(text)
    if m:
        qualifier = _ELSEWHERE.search(text[:m.start()])
        if qualifier:
            return "elsewhere", qualifier.group(0).strip().strip("`")
        return "section", m.group("n")
    m = _SYMBOL_BEFORE.search(text)
    if m:
        return "symbol", m.group("name")
    m = _TICKET_BEFORE.search(text)
    if m:
        return "ticket", m.group("n") or "?"
    return None


def anchor_after(text: str, end: int) -> tuple[str, int, str] | None:
    """The first quotation or code span within reach after a citation: `(text, distance, kind)`.

    Gates 1 to 4 of the module docstring, in one place. Forward only, stopping at the
    paragraph break, `ANCHOR_REACH` characters after the fold, and never shorter than
    `ANCHOR_MIN`. A quotation beats a code span at any distance, for the reason `_SPAN`
    records.
    """
    window = text[end:end + ANCHOR_REACH * 8]
    para = re.search(r"\n[^\S\n]*\n", window)
    if para:
        window = window[:para.start()]
    folded = _UNWRAP.sub(" ", window)
    for pattern, groups, kind in ((_QUOTED, ("q", "c"), "quotation"),
                                  (_SPAN, ("s",), "code span")):
        for m in pattern.finditer(folded):
            value = next((m.group(g) for g in groups if m.group(g)), None)
            if value and m.start() <= ANCHOR_REACH:
                return value, m.start(), kind
    return None


class Citation:
    """One positional bullet citation, and everything a verdict on it needs."""

    def __init__(self, path, line, position, kind, target, anchor, distance, verbatim,
                 evidence=None):
        self.path, self.line = path, line
        self.position = position                 # 1-based, or negative counting from the end
        self.kind, self.target = kind, target    # None, None where the sentence names nothing
        self.anchor, self.distance = anchor, distance
        self.evidence = evidence                 # "quotation" or "code span" -- see `_SPAN`
        self.verbatim = verbatim

    @property
    def where(self) -> str:
        return f"{self.path}:{self.line}"

    @property
    def named(self) -> str:
        return "(unnamed)" if not self.kind else f"{self.kind} {self.target}"

    @property
    def ordinal(self) -> str:
        return f"#{self.position}" if self.position > 0 else f"#{self.position} from the end"

    def __repr__(self) -> str:
        return f"<{self.where} {self.ordinal} of {self.named}>"


def _fold(line: str, nxt: str) -> str:
    """One wrapped line joined to its continuation, the continuation's marker peeled.

    The same fold `caution_numbers._GAP` allows between the two words of a citation, applied
    to the text its **target** is read out of. Two sites in this tree need it and they wrap in
    opposite directions: `browser_launcher.py:199-200` ends a `#:` line with `first` and opens
    the next with `bullet`, and `CONTEXT.md:4235-4236` ends one with `the
    hundred-and-fourteenth` and opens the next with `caution's third bullet`.
    """
    return line + " " + re.sub(r"^[^\S\n]*(?:#:?|//|>|\*)?[^\S\n]*", "", nxt)


def citations(pairs: list[tuple[str, str]] | None = None,
              root: pathlib.Path | None = None) -> list[Citation]:
    """Every positional bullet citation in the corpus, in file then line order."""
    pairs = corpus(root) if pairs is None else pairs
    out = []
    for path, text in pairs:
        if "bullet" not in text.lower():
            continue
        lines: list[str] | None = None
        line_no = 1
        prev_pos = 0
        for m in CITE.finditer(text):
            if lines is None:
                lines = text.split("\n")
            start = m.start()
            line_no += text.count("\n", prev_pos, start)
            prev_pos = start
            head = lines[line_no - 1]
            column = start - (text.rfind("\n", 0, start) + 1)
            # The PREVIOUS line is folded in unconditionally, because the target wraps as
            # readily as the citation does and in the other direction: `CONTEXT.md:4235-4236`
            # ends one line with `the hundred-and-fourteenth` and opens the next with
            # `caution's` followed by the position word, so reading the citation's own line
            # alone loses the ordinal three words in front of it. Every target pattern anchors
            # at `$`, so a line of unrelated prose in front costs nothing. (Spelled that way
            # round on purpose -- quoting the two words in their real order here would make
            # this comment a citation into a `.py` file with no numbered sections.)
            before = _fold(lines[line_no - 2], head[:column]) if line_no > 1 else head[:column]
            word = m.group("pos").lower()
            position = FROM_FRONT.get(word) or FROM_BACK[word]
            found = target_of(before)
            kind, target = found if found else (None, None)
            anchor = anchor_after(text, m.end())
            out.append(Citation(path, line_no, position, kind, target,
                                anchor[0] if anchor else None,
                                anchor[1] if anchor else None,
                                m.group(0).replace("\n", " "),
                                anchor[2] if anchor else None))
    return out


# --------------------------------------------------------------------------- the resolution
class Resolved:
    """A target's bullets, or the reason there are none."""

    def __init__(self, items, lists, why=None):
        self.items, self.lists, self.why = items, lists, why

    def nth(self, position: int) -> str | None:
        """The bullet a position names, counting from either end. None when out of range."""
        if not self.items:
            return None
        index = position - 1 if position > 0 else len(self.items) + position
        return self.items[index] if 0 <= index < len(self.items) else None


def resolve(cite: Citation, files: dict[str, str],
            root: pathlib.Path | None = None) -> Resolved | None:
    """The bullets a citation points at, or None where this repo cannot reach them."""
    if cite.kind not in RESOLVABLE:
        return None                        # a ticket body, another document's §N, or nothing
    if cite.kind == "caution":
        block = _caution_block(int(cite.target), root)
        if block is None:
            return Resolved([], 0, f"CONTEXT.md defines no {cite.target}th caution")
    elif cite.kind == "section":
        block = _section_block(files.get(cite.path, ""), int(cite.target))
        if block is None:
            return Resolved([], 0, f"{cite.path} has no numbered section {cite.target}")
    elif cite.kind == "symbol":
        block = _symbol_block(cite.target, files)
        if block is None:
            return Resolved([], 0, f"no unique module-level `{cite.target}` in the tree")
    else:
        return None                                  # a ticket body, or nothing named at all
    items, lists = bullets_in(block)
    if not items:
        return Resolved([], lists, "the block it names holds no bulleted list")
    return Resolved(items, lists)


def _normalise(text: str) -> str:
    """Whitespace collapsed, emphasis dropped, case folded — the three ways a faithful
    quotation differs from its source without disagreeing with it.

    A bullet is stored joined with single spaces; an anchor quoted out of it may have been
    re-wrapped, and it routinely picks up or loses a `*` at a word boundary because the citing
    sentence bolds a phrase the bullet does not. **Case is the third and it is the one that
    bites**: a bullet opens with a capital and a sentence quoting a fragment of it mid-clause
    lowercases the first letter, so `rgb-stack-merge.md` §12's anchor differs from its bullet
    in exactly one character. Backticks are kept — a code span is part of the words.
    """
    return re.sub(r"\s+", " ", text.replace("*", "").replace("_", "")).strip().casefold()


class Verdict:
    """One citation checked against the bullets it names."""

    def __init__(self, cite: Citation, resolved: Resolved, holds: bool, elsewhere: int | None):
        self.cite, self.resolved = cite, resolved
        self.holds, self.elsewhere = holds, elsewhere


def audit(cites: list[Citation] | None = None, pairs=None,
          root: pathlib.Path | None = None, targets=None) -> dict:
    """Partition the citations, and of the checked ones name those whose anchor is elsewhere.

    `pairs` is the prose read for citations; `targets` is the corpus the **resolvers** see, and
    they are two arguments because `--file` needs to narrow the first without narrowing the
    second. Narrowing both makes `--file` a different check: every `` `module.SYMBOL` ``
    citation stops resolving, because the module binding it is not the file being read, and
    the tool reports a whole class of dangling pointers that the same run over the whole tree
    calls green.
    """
    pairs = corpus(root) if pairs is None else pairs
    files = dict(corpus(root) if targets is None else targets)
    cites = citations(pairs, root) if cites is None else cites
    out: dict[str, list] = {k: [] for k in
                            ("checked", "moved", "unanchored", "unresolved", "ticket",
                             "elsewhere", "unnamed")}
    out["all"] = cites
    out["multi"] = []
    for cite in cites:
        # The resolution comes FIRST and the anchor second, so a citation that is both
        # unanchored and dangling reports the dangling half too. Reversed, `unanchored:` hid
        # the two sites #216 found pointing at a section that does not exist -- a tool that
        # reports the cheaper defect and stops is how the expensive one survives a green run.
        resolved = resolve(cite, files, root)
        if resolved is not None and resolved.why:
            out["unresolved"].append((cite, resolved))
            continue
        if not cite.anchor:
            out["unanchored"].append(cite)
            continue
        if resolved is None:
            out[cite.kind if cite.kind in ("ticket", "elsewhere") else "unnamed"].append(cite)
            continue
        if resolved.lists > 1:
            out["multi"].append((cite, resolved))
        want = _normalise(cite.anchor)
        here = resolved.nth(cite.position)
        holds = bool(here) and want in _normalise(here)
        elsewhere = None
        if not holds:
            for i, item in enumerate(resolved.items, 1):
                if want in _normalise(item):
                    elsewhere = i
                    break
        out["checked"].append(cite)
        if not holds:
            out["moved"].append(Verdict(cite, resolved, holds, elsewhere))
    return out


# Files holding a citation this tree has RULED rather than corrected, and how many. Keyed by
# path rather than by line, because a line number goes stale on the first paragraph inserted
# above it and a debt that moves on its own is not a debt.
#
# The shape is `line_citations.DRIFT_DEBT`'s and so is the reason: an uncorrected citation is a
# DEBT and not a licence, so the count moves in both directions -- red when it grows, and red
# when it falls, because an unread pin is how a debt stops being one.
#
# **One entry, and it is the file that tells the agent to apply this rule.**
# `.claude/ralph/PROMPT.md` points at bullet 4 of its own four-item list in the word order
# this file may not write, which is correct today (the list and the sentence landed in one
# commit, #269) and unanchored, so an
# insertion above it retargets the sentence silently. #216 could not correct it: the Ralph
# harness refuses an edit to its own prompt at the **permission layer**, to the one process
# that would ever be reading this line. That is the same mechanism as the desktop refusal and
# it is working as intended -- so the citation is named here rather than routed around, and the
# `agent-decides` review queue is where a human takes it. Excluding `.claude/` from `tracked()`
# was the other option and is `redaction_sweep`'s one forbidden exemption: the sweep would stop
# reading the file nobody else checks.
RULED: dict[str, tuple[int, str]] = {
    ".claude/ralph/PROMPT.md": (
        1, "the loop's own prompt, which the harness refuses to let the loop edit (#216)"),
}


def findings(a: dict | None = None, floor: int | None = None,
             debt: dict | None = None) -> list[str]:
    """Everything `--check` fails on, tagged so a test can plant a fault only one of them
    catches.

    `floor` and `debt` are injectable for the reason `check_clauses.CLAUSE_DEBT` records
    against `scijava_index`: a figure taken over the real tree trips on any synthetic fixture,
    so every other clause becomes untestable alone until it can be passed in. `debt` also
    carries the two-directional pair, which cannot be planted at all while the only live entry
    is a file no test may write to.
    """
    a = audit() if a is None else a
    floor = POPULATION_FLOOR if floor is None else floor
    ruled = RULED if debt is None else debt
    out = []
    owed = collections.Counter(
        [v.cite.path for v in a["moved"]]
        + [c.path for c, _ in a["unresolved"]] + [c.path for c in a["unanchored"]])
    for verdict in a["moved"]:
        if verdict.cite.path in ruled:
            continue
        cite = verdict.cite
        found = (f"it is bullet {verdict.elsewhere} of that list" if verdict.elsewhere
                 else "that list holds it nowhere")
        out.append(f"moved: {cite.where} points at bullet {cite.ordinal} of {cite.named} and "
                   f"quotes {cite.anchor[:48]!r}, but {found}. Either the citation counted to "
                   f"the wrong bullet or the bullet it meant has gone.")
    for cite, resolved in a["unresolved"]:
        if cite.path in ruled:
            continue
        out.append(f"unresolved: {cite.where} counts to bullet {cite.ordinal} of "
                   f"{cite.named}, and {resolved.why}. A position inside a list nobody can "
                   f"open is unfalsifiable, which is what this tool exists to end.")
    for cite in a["unanchored"]:
        if cite.path in ruled:
            continue
        out.append(f"unanchored: {cite.where} points at bullet {cite.ordinal} of "
                   f"{cite.named} and quotes nothing from it, so an insertion above it "
                   f"retargets the sentence in silence. Quote the bullet, or name it and "
                   f"drop the ordinal.")
    for path, (want, why) in sorted(ruled.items()):
        got = owed.get(path, 0)
        if got > want:
            out.append(f"debt grew: {path} owes {got} citation(s) against a pinned {want} "
                       f"({why}). A new one landed in a file nobody has corrected.")
        elif got < want:
            out.append(f"debt paid: {path} owes {got} against a pinned {want} ({why}). If the "
                       f"citation was corrected, correct the pin in the same commit.")
    if len(a["all"]) < floor:
        out.append(f"population: only {len(a['all'])} positional bullet citation(s) were "
                   f"found, under the floor of {floor} -- a pattern that has stopped matching "
                   f"leaves every other clause green")
    # Always appended, and `main` keeps it out of the exit code on purpose: a ticket body has
    # no offline oracle and never will, so this is the count `measuring.md` asks of a sweep
    # that asserts an absence. NOT `unfireable` -- it fires on every run and
    # `test_a_ticket_body_is_counted_rather_than_dropped` kills its deletion.
    unchecked = len(a["ticket"]) + len(a["elsewhere"]) + len(a["unnamed"])
    out.append(f"NOTE {len(a['ticket'])} citation(s) point into a GitHub issue body, "
               f"{len(a['elsewhere'])} into a section of another document and "
               f"{len(a['unnamed'])} name no target at all, so this run opened none of them; "
               f"all {unchecked} are anchored")
    return out


def report(a: dict, out=None) -> None:
    out = sys.stdout if out is None else out

    def say(s=""):
        out.write(s + "\n")

    kinds = collections.Counter(c.named.split(" ")[0] for c in a["all"])
    say(f"{len(a['all'])} positional bullet citation(s) over {len({c.path for c in a['all']})} file(s)")
    say("  by target: " + ", ".join(f"{kind} {n}" for kind, n in sorted(kinds.items())))
    say(f"  {len(a['checked'])} checked -- anchored, and the target resolves in this tree")
    say(f"  {len(a['moved'])} ANCHORED AT THE WRONG BULLET")
    say(f"  {len(a['unresolved'])} naming a target that resolves to no list")
    say(f"  {len(a['unanchored'])} quoting nothing from the bullet, so nothing can check them")
    say(f"  {len(a['ticket'])} pointing into a ticket body, which has no offline oracle")
    say(f"  {len(a['elsewhere'])} naming a section of ANOTHER document, which is not resolved here (see `_ELSEWHERE`)")
    say(f"  {len(a['unnamed'])} anchored but naming no target, so this tool cannot find the list")
    say()
    for verdict in a["moved"]:
        say(f"  {verdict.cite.where}")
        say(f"    bullet {verdict.cite.ordinal} of {verdict.cite.named}")
        say(f"    quotes {verdict.cite.anchor[:70]!r}")
        say(f"    which is {(f'bullet {verdict.elsewhere}' if verdict.elsewhere else 'in no bullet of that list')}")
        say()
    if a["multi"]:
        say(f"{len(a['multi'])} citation(s) count inside a block holding MORE THAN ONE list, where an ordinal")
        say("has two readings and this tool takes the items in document order:")
        for cite, resolved in a["multi"]:
            say(f"  {cite.where!s:<44} {resolved.lists} lists, {len(resolved.items)} items")
        say()
    reach = [c.distance for c in a["all"] if c.distance is not None]
    if reach:
        evidence = collections.Counter(c.evidence for c in a["all"] if c.evidence)
        say(f"anchor distance: {min(reach)}..{max(reach)} characters, against a reach of {ANCHOR_REACH}")
        say("anchor evidence: " + ", ".join(f"{kind} {n}" for kind, n in sorted(evidence.items()))
            + " -- a code span is the weaker of the two, see `_SPAN`")


def print_targets(a: dict, files: dict[str, str], out=None) -> None:
    """Every resolvable citation with the bullet it lands on — the reading `--check` gates."""
    out = sys.stdout if out is None else out
    for cite in a["all"]:
        resolved = resolve(cite, files)
        if resolved is None:
            print(f"{cite.where!s:<46} {cite.named!s:<22} ticket body, no oracle", file=out)
            continue
        here = resolved.nth(cite.position)
        print(f"{cite.where!s:<46} {cite.named!s:<22} {(here[:70] if here else resolved.why or 'out of range')}",
              file=out)
        if cite.anchor:
            print(f"{''!s:<46}   quotes {cite.anchor[:60]!r}", file=out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="the ratchet")
    ap.add_argument("--file", help="restrict the prose to one tracked path")
    ap.add_argument("--targets", action="store_true",
                    help="every citation with the bullet it resolves to")
    args = ap.parse_args(argv)

    whole = corpus()
    pairs = whole
    if args.file:
        pairs = [(p, t) for p, t in whole if p == args.file] or \
                [(args.file, open(os.path.join(str(ROOT), args.file),
                                     encoding="utf-8").read())]
    a = audit(pairs=pairs, targets=whole + [p for p in pairs if p not in whole])

    if args.check:
        bad = findings(a)
        hard = [f for f in bad if not f.startswith("NOTE")]
        for line in bad:
            print(line, file=sys.stdout if line.startswith("NOTE") else sys.stderr)
        if hard:
            print("\n  Cite the position and quote the thing: an ordinal alone retargets when\n"
                  "  a bullet is inserted above it, and nothing goes red. See this tool's\n"
                  "  docstring and CONTEXT.md's caution.", file=sys.stderr)
            return 1
        print(f"ok    {len(a['all'])} citation(s), {len(a['checked'])} checked against the bullet they name")
        return 0

    if args.targets:
        print_targets(a, dict(whole))
        return 0

    report(a)
    # `--file` is a lens and not a run: the floor and the debt are both statements about the
    # WHOLE tree, so a narrowed corpus makes each of them say something false. Suppressed
    # rather than left to be read past.
    for line in findings(a, floor=0, debt={}) if args.file else findings(a):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
