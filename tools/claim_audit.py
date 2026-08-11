"""Prose that claims a refusal, checked against the code that owns the refusal.

    python tools/claim_audit.py            # the report
    python tools/claim_audit.py --check    # exit 1 on any finding, or a widened triage list

[#124](https://github.com/aseeber/PyFiji/issues/124) asked for a check on **stale issue
references** — a file pointing a reader at a closed ticket for an answer that has already
arrived. It is renamed here, which that ticket invited: *"it is also a different tool from
the one this ticket's title describes, so if it wins, say so and rename."* The subject that
turned out to be checkable is not the reference; it is the **claim**.

WHY SHAPE 3, AND NOT THE OTHER TWO
==================================
#124 offered three shapes and asked for the choice to be argued here.

**1. Call `gh` at check time.** Accurate and always current, and it cannot run in
[#117](https://github.com/aseeber/PyFiji/issues/117)'s pre-commit hook, which is where
every other check in `tools/` already lives. `redaction_sweep`, `command_survey` and
`tracked_size` are offline by construction; the first network call in this directory would
be a new class of failure — a check that is red on a train.

**2. Commit a cached issue-state table.** Offline and hookable, and the cache is a thing
that goes stale, which is the defect this tool exists to catch one level up. #124 saw the
recursion and asked for it to be named rather than discovered. It is worse than it looks:
the cache would need its own freshness ratchet, and a ratchet on a cache of issue state has
no offline way to know it is wrong.

**3. Consult no issue state at all.** What is left is what a file can be checked against
*from inside the tree*, and the measurement said this is enough. Five real findings on the
first run over a tree two sessions had just swept by hand — three in
`docs/wayfinder/smfret-calls.md`, one in `docs/wayfinder/jdk-decoded-rows.md`, one in
`tests/test_open_samples.py` — plus a sixth of a different shape in
`src/pyfiji/ij1/shortfall.py`. None of the six needs a network.

**And the deciding argument is not offline-ness.** An issue's state answers *"has somebody
closed the ticket"*. The defect is *"the code has moved"*, and those are different
questions that agree only by habit. #96's own seven were seven because a human read 120
candidates and asked the second question; a `gh` check would have asked the first and
produced the same 120. The tree is the better oracle **because it is the thing the claim is
about**.

THE RULE, AND WHY IT IS THE ONLY ONE
====================================
> A row cannot be waiting on a mechanism PyFiji has already built.

That is the whole gate. A present-tense *"waits on `X`"* or *"refuses at `X`"* is a claim
with two halves this tree can answer:

- **Has PyFiji transcribed `X`?** `transcribed_classes()` reads it off the package —
  every module here is named after an ij1 source file and cites it in its docstring
  (`ij1/__init__.py`'s rule), so the index is derived rather than kept.
- **Does a live refusal table still name `X`?** `executer.MECHANISM_GAPS` and
  `OPEN_SAMPLES_GAPS` are the owners. A class can be transcribed and a row still not
  wired — that is `MECHANISM_GAPS`' own #95 narrowing, from the class to the arm — so the
  table is asked **first** and the index second.

Both halves true and the sentence is false. That is why there is no allowlist: the day a
row genuinely starts waiting on a built class, `MECHANISM_GAPS` says so and this falls
silent by itself. An exemption list would have to be edited on that day instead, and #124
is a ticket about the edits nobody makes.

WHAT IT DELIBERATELY DOES NOT FLAG, EVERY ONE OF IT MEASURED
============================================================
~4633 sites in 533 files name an issue number, across 132 distinct numbers, and nearly all
of them are correct. #124's design problem in one line: **a check that flags them all
reports thousands of findings and gets switched off, which is worse than no check.**

- **Attribution** — *"which is #90's sharper form"*, *"is #46's own documented
  consequence"*. The dominant idiom in this repo, and pointing at a closed ticket is
  exactly right for it. Never a finding: attribution names no mechanism.
- **Past tense** — *"waited on"*, *"used to"*, *"stopped being true"*. The corrected form
  of every one of #96's seven is past tense, so a rule that flagged it would be telling
  everybody to write the false version.
- **A class PyFiji has not transcribed** — `SaveDialog`, `Selection`,
  `ChannelSplitter.split`. The claim may be old, but nothing in the tree contradicts it.
- **Targets that are not ij1 classes** — `threading.Event` (5 sites, the Marshal),
  `imp.show()`, `notify()`, `SHAPE_ROI_SIZE > 0`. Real waits, wrong subject.
- **Markdown table rows** — `docs/wayfinder/*.md` record what each ticket moved as a
  three-cell row whose left cell names a mechanism (`PlugInFilterRunner`) and whose other
  two give the count before and after. That is ADR 0014 evidence with a date on it, and
  the pipe is what says so. Four false positives, all four this shape, all four excluded
  by one condition. Prose in those same files is swept normally, which is where three of
  the five real findings were.
- **The fixture idiom** — three tests say *"where #69's jar read will produce them"*,
  which #96 recorded as a false-positive cluster because it looks like a deferral and is
  not. Future tense about a fixture, not about work owed. (#124 says five; three survive
  in this tree, and the figure here is the measured one.)

THE RULE THAT WAS MEASURED AND REJECTED
=======================================
The obvious second rule is the **deferral**: a sentence promising that something happens
in a ticket later on. Over this tree that idiom matches **74 sentences, 65 of them naming
no issue number**, and reading them says nearly all are legitimate — they describe **ij1's**
behaviour, not PyFiji's owed work. `duplicator.py`'s sentinel meaning *"no slice has been
added so far"* and `imagej1-ui-inventory.md`'s recorder arm for *"nothing recorded so far"*
are descriptions of the thing being transcribed. A gate there would cry wolf 65 times,
which is how the one real rule gets switched off with it.

So deferrals are **triaged, not gated**: printed as candidates with a ratchet on the count,
which is the shape #124 predicted was achievable and the shape `command_survey --check`
already uses. `TRIAGE_CEILING` and `TRIAGE_ADMITS` below record the bound *and* what it
currently admits, so a silent widening shows up in a diff.

WHAT THIS CANNOT SEE, SAID OUT LOUD
===================================
**One of #96's three false statements does not land in the gate**, and it is not a gap that
a better regex closes. `menus.py` said that nothing read the two plugin directories for
rows so far, and deferred the jar, LUT and macro rows to tickets it did not name. That
sentence names no mechanism, no symbol and no number, so there is no predicate to evaluate
— and **shapes 1 and 2 cannot resolve it either**, because `gh` answers questions about
issue numbers and this sentence has none. It lands in the triage list, where a human reads
it. #124's premise that shape 3 *"would have caught the three"* is two-thirds right, and
this is the third. `tests/test_claim_audit.py` holds all three verbatim and asserts which
pane each lands in, so the split is a measurement rather than a paragraph.

**It never consults issue state.** A reference to a genuinely open ticket and one to a
ticket closed this morning look identical to it. That is the trade the shape was chosen
for, not an oversight, and the report says so every run.

**It reads the tree, not the history.** A claim that was true when written and is false now
is caught; a claim that was never true is caught only if it names a built class.
"""
from __future__ import annotations

import argparse
import ast
import dataclasses
import functools
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO / "src" / "pyfiji"

#: **Spelled in halves so this file is sweepable by its own rules.** `redaction_sweep`'s
#: argument, arriving for the second time and for the same reason: exempting the sweep
#: from the sweep is the one exemption that would hide a defect in the file nobody else
#: checks. This is not hypothetical here — the first run of this tool reported fifteen
#: findings, **ten of them in this file and its test**, which is precisely the evidence
#: that a new file does land in the surface.
_DEFER = "later tick" + "et"
_A_LATER = "is a lat" + "er"
_OPEN_ON = "is open" + " on"

#: The claim, and the tense is half of it. `waits`/`wait`/`waiting` and
#: `refuses`/`refusing` are present; `waited` and `refused` are the corrected form of
#: every one of #96's seven and must pass. An optional article, because a row is written
#: as waiting both on a mechanism and on *a* mechanism — and the backtick is required so
#: that ordinary prose about waiting is not read as a claim about a class.
CLAIM = re.compile(
    r"\b(?:wait|waits|waiting|refuses|refusing)\s+(?:on|at)\s+"
    r"(?:a\s+|an\s+|the\s+)?`([^`\n]{2,60})`")

#: Deferral framing no offline rule can resolve — the triage list, not the gate. Each
#: entry is `(idiom, pattern)`; see the docstring for the 74-sentence measurement that
#: kept these out of `--check`'s exit status.
#:
#: `#N will` requires whitespace after the number on purpose: `#69's jar read will produce
#: them` is the false-positive cluster #96 recorded, and `#69's` is not `#69 `.
TRIAGE = (
    (_DEFER, re.compile(r"\b" + _DEFER, re.IGNORECASE)),
    (_A_LATER, re.compile(r"\bis (?:a )?later\b", re.IGNORECASE)),
    ("waits on #N", re.compile(r"\bwait(?:s|ing)? on\b[^.\n]{0,30}#\d{1,4}", re.IGNORECASE)),
    ("#N's question", re.compile(r"#\d{1,4}[^\n]{0,12}\bquestion\b", re.IGNORECASE)),
    ("#N will", re.compile(r"#\d{1,4}\s+will\b", re.IGNORECASE)),
    (_OPEN_ON, re.compile(r"\bis open on\b", re.IGNORECASE)),
)

#: The bound, and what it admits — both, because a ratchet without a census is a number
#: nobody can argue with. Measured 2026-08-09 over `git ls-files`; the sum is asserted
#: against `TRIAGE_CEILING` in `tests/test_claim_audit.py` so the two cannot drift apart.
#:
#: These are **candidates**, not defects. The right way to bring the ceiling down is to
#: name the ticket in the sentence, which turns an unresolvable deferral into one the next
#: reader can look up — not to loosen a pattern.
#:
#: **`#N's question` went 7 -> 8 with #147, and that advice does not apply to this pattern.**
#: The regex *requires* a `#\d`, so every candidate it finds has already named its ticket;
#: naming one harder cannot bring the count down. #147's addition is
#: `tests/test_simple_commands.py` recording that the empty-cell question
#: [#148](https://github.com/aseeber/PyFiji/issues/148) asks needs five answers rather than
#: one, which is a sibling decision ticket being fed evidence and is the shape this repository
#: wants. So the bound moves and the reason is here — which is the whole point of keeping the
#: census beside the number, and the first time it has been exercised.
TRIAGE_ADMITS = {
    _DEFER: 33,
    "waits on #N": 7,
    "#N's question": 8,
    _A_LATER: 2,
    "#N will": 2,
    _OPEN_ON: 0,
}
TRIAGE_CEILING = 52

#: Extensions worth reading: `.md` is where three of the five findings were, and `.py`
#: docstrings are where the other two were.
#:
#: **Narrower than `redaction_sweep`'s, and measured rather than assumed.** A leak can
#: hide in any byte, so that sweep is right to read `.tsv`, `.txt` and `.csv` too. A
#: *claim* needs prose, and a measured cell is not prose — including this tree's 138
#: tracked `.tsv`/`.csv` files adds 31,575 lines to the walk and yields **zero** findings
#: and **zero** triage candidates. The first draft of this comment asserted a different
#: number from memory and was wrong, which is this ticket's own subject arriving in its
#: own file.
TEXT_SUFFIXES = {".py", ".js", ".md"}

#: `<Class>.java` in a module's docstring head. The citation convention is
#: `ij1/__init__.py`'s rule and predates this tool by a hundred modules, which is why the
#: index can be derived rather than kept: nothing here has to be edited when a class lands.
JAVA_CITATION = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\.java\b")

#: How far into a docstring a citation still counts as *this module's* subject. Past the
#: head a module cites the classes it interoperates with, and vouching for those is how
#: the index would start calling other people's work built.
CITATION_HEAD = 1500


@dataclasses.dataclass(frozen=True)
class Site:
    """Where a sentence is, in the one spelling a reader can click."""
    path: pathlib.Path
    lineno: int
    line: str

    def where(self) -> str:
        return f"{_rel(self.path)}:{self.lineno}"


@dataclasses.dataclass(frozen=True)
class Finding(Site):
    """A sentence the tree contradicts. `module` is the file that makes it false."""
    target: str
    module: str


@dataclasses.dataclass(frozen=True)
class Candidate(Site):
    """A deferral no offline rule can resolve. Counted, printed, and never a failure."""
    idiom: str


@dataclasses.dataclass(frozen=True)
class Audit:
    findings: list[Finding]
    triage: list[Candidate]
    unread: list[pathlib.Path]
    checked: int


def _rel(path: pathlib.Path) -> str:
    try:
        return path.relative_to(REPO).as_posix()
    except ValueError:
        return path.as_posix()


def _flatten(name: str) -> str:
    """`PlugInFilterRunner` and `plugin_filter_runner` are the same name here.

    No case convention maps one to the other — ij1 spells it `PlugIn` and PyFiji spells
    it `plugin`, and `URLOpener` against `url_opener` breaks the other direction. Dropping
    everything that is not a letter or digit is the only rule that holds for both, and it
    is a comparison rather than a conversion so it never has to be right about which
    spelling is canonical.
    """
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _snake(name: str) -> str:
    """`updateBounds` → `update_bounds`, for finding a method in a transcribed module."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


@functools.lru_cache(maxsize=1)
def transcribed_classes() -> dict[str, str]:
    """Every ij1 class PyFiji has transcribed, mapped to the module that did it.

    Cached because it parses every module in the package and both `transcribes` and
    `audit` ask for it per claim site — 0.2 s a call against a 0.3 s audit, so uncached it
    was thirteen times the work for an answer that cannot change inside one run.

    Derived from the package, not recorded here, so it cannot go stale — which matters
    more than usual in a tool whose subject is things going stale.

    **A class is only credited to the module named after it.** `roi_encoder.py` cites
    `RoiEncoder`, `FileSaver` and `Roi` in its docstring head and transcribes one of them;
    without the name match the index would let any module vouch for every class it merely
    mentions, and a mention is how this repo cites its *neighbours*.
    """
    index: dict[str, str] = {}
    for path in sorted(SRC.rglob("*.py")):
        try:
            doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8"))) or ""
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        stem = _flatten(path.stem)
        for cls in JAVA_CITATION.findall(doc[:CITATION_HEAD]):
            if _flatten(cls) == stem:
                index.setdefault(cls, _rel(path).removeprefix("src/pyfiji/"))
    return index


def transcribes(cls: str, method: str | None) -> bool:
    """Has PyFiji built this, at the granularity the claim was made at?

    The class alone is not enough when the claim names a method: a module can be
    transcribed with the one method a row waits on still missing, which is ADR 0018's own
    `NotBuilt`-versus-`NeedsMechanism` distinction. `TextRoi.updateBounds` is the case
    that forced this — `text_roi.py` has existed since #58 and a class-level index would
    have called the claim false three tickets before it became false.
    """
    module = transcribed_classes().get(cls)
    if module is None:
        return False
    if method is None:
        return True
    body = (SRC / module).read_text(encoding="utf-8")
    return re.search(rf"^\s*def\s+{re.escape(_snake(method))}\b", body, re.M) is not None


def live_mechanisms() -> set[str]:
    """Every mechanism a live refusal table names, asked of the running package.

    The tables are the owners; everything else in this repo that names a mechanism is a
    copy, and this tool exists because copies move apart. Both are dictionaries of
    *label → mechanism*, so the values are what a claim would be quoting.

    The raw names go in beside the dotted ones — `MECHANISM_GAPS` says `ij.io.SaveDialog`
    and `file_saver.py`'s prose says `SaveDialog`, and those are the same mechanism.
    """
    # Imported here and not at module scope: the path has to be set up first, and a
    # tool that fails to load because the package does not import is a tool that cannot
    # report why. `tracked_size.py` guards its own insert the same way.
    src = str(REPO / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from pyfiji.ij1 import executer

    live: set[str] = set()
    for table in (executer.MECHANISM_GAPS, executer.OPEN_SAMPLES_GAPS):
        for mechanism in table.values():
            live.add(mechanism)
            live.add(mechanism.rsplit(".", 1)[-1])
    return live


def _split_target(target: str) -> tuple[str, str | None] | None:
    """`ij.io.SaveDialog` → `("SaveDialog", None)`; `TextRoi.updateBounds` → the pair.

    Returns None for a target that is not an ij1 class name at all — `threading.Event`,
    `imp.show()`, `SHAPE_ROI_SIZE > 0`, `notify()`. Those are real waits on the wrong
    subject: nine of this tree's thirty claim sites, and every one of them correct.
    """
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", target):
        return None
    parts = target.split(".")
    if len(parts) >= 2 and parts[-1][:1].islower() and parts[-2][:1].isupper():
        cls, method = parts[-2], parts[-1]
    else:
        cls, method = parts[-1], None
    return (cls, method) if cls[:1].isupper() else None


def _joined(lines: list[str]) -> tuple[str, list[int]]:
    """The file as one string, with a line number for every character.

    Two of the five real findings wrap: `smfret-calls.md` breaks after *"refuses at"* and
    `jdk-decoded-rows.md` after *"wait on"*, so a line-at-a-time sweep sees neither. The
    per-character map is what lets a match over the joined text still report the line the
    **verb** is on, which is the sentence a reader has to fix.

    Leading `#:` / `#` / `*` / `>` are dropped because a wrapped claim in a comment, a
    bullet or a blockquote carries one; `#` only when a space or colon follows it, so
    `#69` at the start of a continuation line stays an issue number.
    """
    flat: list[str] = []
    owner: list[int] = []
    for n, line in enumerate(lines, 1):
        text = re.sub(r"^\s*(?:#:|#(?=\s)|\*|>)?\s*", "", line)
        flat.append(text)
        owner.extend([n] * (len(text) + 1))                        # +1 for the joiner
    return " ".join(flat), owner


def _read(path: pathlib.Path) -> list[str] | None:
    """The file's lines, or None when it will not decode.

    Splitting on `\\r?\\n` and not `splitlines()`, for the reason `command_survey.read_tsv`
    gives at length: `splitlines()` breaks on every Unicode line boundary, and two
    committed references carry vertical tabs — which would put a reported line number
    several lines away from the sentence.
    """
    try:
        return re.split(r"\r?\n", path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, OSError):
        return None


def tracked() -> list[pathlib.Path]:
    """Every file that would go into a commit — tracked, plus untracked and not ignored.

    `redaction_sweep.tracked`'s surface and its argument: plain `ls-files` sees only what
    is already committed, so a brand-new file carrying a false claim passes right up until
    the moment it stops mattering. `-z` because a repo may hold a path with a space.
    """
    out = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others",
         "--exclude-standard"],
        capture_output=True, check=True).stdout
    return [REPO / n for n in out.decode("utf-8").split("\0") if n]


def audit(paths: list[pathlib.Path] | None = None) -> Audit:
    """The two panes in one walk: what the tree contradicts, and what it cannot judge."""
    live = live_mechanisms()
    findings: list[Finding] = []
    triage: list[Candidate] = []
    unread: list[pathlib.Path] = []
    checked = 0

    for path in (tracked() if paths is None else paths):
        if path.suffix.lower() not in TEXT_SUFFIXES or not path.exists():
            continue
        lines = _read(path)
        if lines is None:
            unread.append(path)
            continue
        checked += 1

        flat, owner = _joined(lines)
        for match in CLAIM.finditer(flat):
            lineno = owner[match.start()]
            source = lines[lineno - 1]
            # ADR 0014 evidence with a date on it. See the docstring's four false
            # positives, and note the test that keeps prose in the same file swept.
            if source.lstrip().startswith("|"):
                continue
            target = match.group(1)
            if target in live:
                continue
            split = _split_target(target)
            if split is None:
                continue
            cls, method = split
            if not transcribes(cls, method):
                continue
            # Keyword arguments throughout: `Finding` and `Candidate` inherit their first
            # three fields from `Site`, so positional construction reads correctly and is
            # wrong — which is what the reintroduction tests caught when the base landed.
            findings.append(Finding(path=path, lineno=lineno, line=source,
                                    target=target, module=transcribed_classes()[cls]))

        for n, line in enumerate(lines, 1):
            for idiom, pattern in TRIAGE:
                if pattern.search(line):
                    triage.append(Candidate(path=path, lineno=n, line=line, idiom=idiom))

    return Audit(findings, triage, unread, checked)


def report(result: Audit) -> str:
    """Both panes and all three silences, in one shape.

    The same text above and below a failure, so the pane can be run *for the census* by a
    ticket that has just written a deferral and wants to know what it cost — `report`'s
    argument in `tools/tracked_size.py`, and the reason a check that says nothing until it
    fails can only ever be an accusation.
    """
    out = [f"read {result.checked} file(s) for claims about PyFiji's own refusals",
           "  the rule: a row cannot be waiting on a mechanism PyFiji has already built"]

    if result.findings:
        out.append(f"\n{len(result.findings)} finding(s) — the tree contradicts these:")
        for f in result.findings:
            out.append(f"  {f.where()}  claims a wait on `{f.target}`")
            out.append(f"      but {f.module} transcribes it, and no live refusal table "
                       f"names it")
            out.append(f"      {f.line.strip()[:110]}")
        out.append("  Fix by re-pointing the claim at what the row waits on now — or, "
                   "usually better,\n  by deleting the restatement: "
                   "`executer.MECHANISM_GAPS` is the live answer and a\n  second copy of "
                   "it is the thing that went wrong here.")
    else:
        out.append("\nno committed file claims a refusal the code has retired")

    # The three silences. Named rather than left out: measuring.md's rule that a filter
    # in the walk becomes a silence in the output, and a later reader takes the silence
    # for a measurement.
    out.append("\nWHAT THIS CANNOT SEE")
    out.append(f"  {len(result.triage)} deferral(s) no offline rule can resolve "
               f"(ceiling {TRIAGE_CEILING}) — candidates, not defects:")
    for idiom, _pattern in TRIAGE:
        here = sum(1 for t in result.triage if t.idiom == idiom)
        admitted = TRIAGE_ADMITS.get(idiom, 0)
        moved = "" if here == admitted else f"  <-- was {admitted}"
        out.append(f"    {here:4d}  {idiom}{moved}")
    out.append("  It never consults issue state, so a reference to a genuinely open "
               "ticket and one to\n  a ticket closed this morning look identical to it. "
               "That is the trade, not an oversight —\n  the argument is in this file's "
               "docstring.")

    if result.unread:
        out.append(f"  {len(result.unread)} file(s) matched a text suffix and would not "
                   f"decode as UTF-8, so they were NOT read:")
        for p in result.unread:
            out.append(f"    {_rel(p)}")

    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="set the exit status from the findings and the triage ceiling")
    ap.add_argument("--path", type=pathlib.Path, action="append",
                    help="audit only these files (repeatable); defaults to git ls-files")
    args = ap.parse_args(argv)

    result = audit(args.path)
    print(report(result))

    if not args.check:
        return 0
    if result.findings:
        return 1
    if len(result.triage) > TRIAGE_CEILING:
        print(f"\nTRIAGE WIDENED: {len(result.triage)} candidates against a ceiling of "
              f"{TRIAGE_CEILING}. Name the ticket in the sentence, or raise the ceiling "
              f"here and update TRIAGE_ADMITS beside it.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
