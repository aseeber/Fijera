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

#153: THREE SUB-SHAPES, AND THE ONE THAT IS MECHANISABLE
=======================================================
[#153](https://github.com/aseeber/PyFiji/issues/153) restored five prose claims that were
true when written and false when found, and asked whether the shape is checkable. It named
three sub-shapes in falling order of hope. **The order was right and the middle one lands.**

**1. A prose count beside a table that has a `len()` — refused, and the refusal is a
measurement.** [#152](https://github.com/aseeber/PyFiji/issues/152) measured the loose form:
132 comment blocks owning a sized collection, 710 numbers disagreeing with `len()`, 2 real.
#153 asks for a tighter one — a number *within a few tokens of the table's name* — so it was
measured at three widths over this tree, each a strict narrowing of the one above it:

    within 40 chars of the name, in any file            198 sites   140 disagree
    ... and in the file that defines the collection      52 sites    40 disagree   0 real
    ... and inside the `#:` block that defines it        16 sites    13 disagree   0 real

The two tighter rows were read line by line; **fifty-three disagreements, not one of them a
defect.** Tightening the scope twelve-fold cuts the noise eleven-fold and moves the true
positives from zero to zero, because the false positives are not distant — they are
*adjacent*. `generic_dialog.PEER_ROW_HEIGHTS` disagrees with `len()` **on its own definition
line** (`{10: 21, ...}`); `animator.BUILT_LABELS`' own block says *"clicks each one"*;
`rgb_stack_merge.MENU_ROWS`' says *"`filters3d.MENU_ROWS`' five"*, which is a different
module's collection of the same name; `simple_commands.NOT_TRANSCRIBED`' says *"the eleven
sites"*, counting call sites and not entries. Locality is not the axis. The number's
**noun** is, and no rule reads nouns — which is `fiji_hooks.py:137`'s union case from #152
generalised, and #152's replacement stands: write *"read it off `len()`"* and stop, and where
a number must be written pin it and check the sites (`tools/class_census.py`'s `CLAIMS`).

So sub-shape 1 does not land, and #153's *"if it lands, point it at `OPEN_SAMPLES_GAPS`
first"* is therefore unspent — correctly, because #152 answered that table by **deleting**
the counts rather than checking them, and a pin is only worth authoring where a number must
be written at all. Both those tables are in `executer.py` beside their own `len()`.

**2. A comment naming the class a row refuses at — this lands, and the pivot is the row.**
#153 proposed reading each module's own `NotTranscribed` messages and flagging a comment
naming a class those messages do not. **That locality does not hold, and #143 is why**: it
moved the reasoning out of `executer.py` and into the modules, and the live cluster this rule
actually found is one row's claim in **five files** — `animator.py`, `calibration.py`,
`opener.py`, `ui/stack_window.py` and `tests/test_stack_window.py` — only one of which raises
anything at all. What holds is the rule above, with the **row** supplying its second half
instead of the class:

> A named row cannot need a mechanism unless a live refusal table says so.

`WANT` is the widened verb, `rows_in_view` finds the row three ways — each a convention this
repo already has rather than a guess about English — and `gapped_rows` is the oracle. Every
step is derived: `MECHANISM_GAPS` is filled from the modules' own `MENU_GAPS` at registration
time, so nothing here is edited when a gap opens or closes.

**3. A superlative over a measured set — refused as prose, and the finding is that the
superlative was never the false half.** *"the only one of the fifty-three that does
anything"* has two halves and only one of them can go stale by counting. #143 already fixed
the ordinal — it reads *"one of the two"* now, and two is what `is_built` says over the
submenu. What was still wrong in three files was the **denominator**: `import-menu.tsv`'s 53
rows are 49 items, three separators and one submenu, so *"of the fifty-three that do
anything"* quantified over a set four of whose members were never eligible. That is the
**third** instance of the same shape in two tickets — #152 found `469` to be 468 classes plus
a module descriptor, and its own first query read 427 rows where the document said 436
because `kind == "item"` dropped nine checkbox leaves. **A count is also a claim about the
population it counted over, and that is the half nobody writes down.** No rule proposed here
can read a denominator out of English, and a rule that could would still need to be told
which set the sentence meant.

#171: THE HOLE WAS NOT IN THE PROSE, AND THE GUARD WAS ON ONE VERB
=================================================================
[#171](https://github.com/aseeber/PyFiji/issues/171) asked whether `MENU_GAPS` should carry a
mechanism a tool can read *beside* the ruling a human reads, because #147 made sixteen of its
seventeen values sentences and nothing can read a class out of a sentence. It offered three
shapes and asked for the choice to be argued here. **The answer is a fourth one, and finding
it took measuring the hole rather than the table.**

**The hole is one class wide.** Of the 28 identifier-shaped tokens inside those sixteen
rulings, exactly two resolve to something `transcribes` answers yes for — and one of those,
IJ.getDirectory, is the class/arm gap #153 already ruled on: sharpen the sentence, not the
rule. So the population is `owed_by_a_prose_ruling()`, and over this tree it is **one** target
on four rows, with **zero** sites in the tree naming it. A redesign of the declaration protocol
was being priced against a hole nothing was falling into.

**And the specimen fails for a different reason than the ticket gives.** A sentence of the
shape *"<row> refuses at <the class its ruling owes>"* was reported, and not because the ruling
is prose: because #153 wired the row gate to `WANT` and left `CLAIM` — the rule that was
already here — with neither the row gate nor `corrected_above`. Measured: that sentence's row
is found by `rows_in_view`'s `label` source and is in `gapped_rows()`, so **the oracle that
exempts it has existed since #153 and was reachable from one verb only.**

So `audit` is now **one loop over both verbs**, differing in a single clause: `WANT` requires a
row and `CLAIM` does not. That asymmetry is the one #153 argued for and it stays — both of
#96's founding specimens name a class and no row, so requiring one on `CLAIM` would silence
the two findings this tool was built for, which `tests/test_claim_audit.py` measures rather
than this paragraph asserting. What `CLAIM` gains is the **exemption** half of each guard: a
claim whose row a live table already carries, and a claim standing under its own correction.
**Three sites over this tree gain the exemption and all three are true** — `writer.py`'s
`Tiff...` sentence and two specimen strings in this file's test, which is worth spelling out
rather than counting: the live population is small because `MECHANISM_GAPS` is small, not
because the shape is rare.

**The general shape, because it is cheaper than the ticket that found it.** A rule with two
branches gets its guards added to the branch somebody is working in. #153 widened the verb,
measured the residue *on the widened verb*, and both guards that residue bought went on that
verb alone — so the older, narrower branch kept judging the two shapes the newer one had
learned to excuse, and nothing said so, because a guard that is missing produces findings and
findings look like the check working.

WHY NOT THE OTHER THREE, AND EACH REFUSAL IS A MEASUREMENT
----------------------------------------------------------
**Parse the ruling.** A regex over those sixteen values pulls out 28 tokens. Eight are
ordinary English words that are **menu-path segments** — File, Folder, Image, Show, Search,
Script, Text, Editor — and two of those eight are also real ij1 class names, so the noise is
not distinguishable from the signal by shape. Two more, IJ and SimpleCommands, come out of the
`(SimpleCommands.java:131-134)` citations that are what make a ruling checkable by a reader.
All 28 land in an **exemption** set, which is the direction where junk silences a finding —
`live_mechanisms`' own last-dot-split defect, one layer up and eight times larger. The citation
that makes a ruling legible to a human is exactly what makes it unparseable, and both halves
of that sentence were #147's finding.

**Structure `MENU_GAPS` as a pair.** Twelve of the seventeen rulings have no class as their
mechanism at all: a modal message box (#194), a system property, a non-image top-level window,
a *system* ResultsTable and its window, an editor window, a toolbar's macro-tool slots. The
machine-readable half would be empty for most rows and, filled, would name the **caller** —
IJ.showMessage for the message box — exempting a class PyFiji has wholly transcribed. That is
the class-as-answer #147 removed, arriving back through a field. Two further reasons it is the
wrong artifact: three of the values are *derived* from `ij._UNBUILT_ARMS` rather than authored,
so a second half would be a second authorship of a sentence that has an owner; and the value
is **user-visible** — `NeedsMechanism` prints it, and `tests/test_menus.py` pins it to a bare
noun phrase for that reason — so a pair splits a field that has a reader.

**Leave it.** Defensible on population and it answers the question by declining it, with one
clause available. What it would have kept whole is `report`'s fourth silence, which is the
residue this ticket does leave: a claim naming only the class, in a file with no rows in view.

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

**The widened rule's own residue, counted.** In its loosest first form — articles and
possessives allowed, `asks for` in the verb list — `WANT` reached 137 sites and **25 passed
the class filters**. All 25 were read by hand, and that read is where the two guards on
`WANT` and the `CORRECTED` condition came from, so it is the measurement rather than a
sample: **7 real defects and 18 in six shapes.**

- **Names no row** (6). *"`rt=2` needs a `ResultsTable`"*, *"which needs
  `ij.plugin.MacroInstaller` and an interpreter"*. The gate's whole precision is here: it
  judges nothing it cannot attach to a row.
- **A part of the class, not the class** (4). *"`CompositeImage`'s display modes"*,
  *"`AutoThresholder`'s seventeen algorithms"*, *"`Opener.openURL`'s **cold** path"* — the
  class/arm gap `MECHANISM_GAPS`' #95 narrowing is about, one level finer than
  `transcribed_classes` answers. Three are excluded by the possessive; the fourth said
  *"wants `AutoThresholder`"* with no possessive at all, and #153 **sharpened the sentence
  instead of the rule** — it names `AutoThresholder.getThreshold` now, which
  `refusing_functions` then answers correctly. That is the trade this file wants: a claim
  that is answerable at the granularity it is written at.
- **Standing under its own correction** (3). See `CORRECTED`. Two are findings documents with
  a `>` addendum; the third corrects itself in the next line.
- **Wrong subject** (2). `tools/*_reference.js` saying *"a `GenericDialog` **this script**
  will not build"* — true of the jjs harness, which owes nothing.
- **An instance, not a mechanism** (1). *"needs **an** `ImagePlus` for its calibration"* is
  an argument at call time. Excluded by the indefinite article.
- **A wrapped sentence boundary** (2). *"the two integers the mask needs"* ending a heading,
  with the next paragraph's first backtick read as its object. `_joined` wraps on purpose —
  two of the original five findings only exist wrapped — so this is the cost of that, not a
  bug in it.

**Five of the seven were gate findings and two were hand reads of that list.** The shipped
regex, with both guards, reaches **90 sites** over this tree: 2 table rows, 1 named by a live
table, 54 not an ij1 class name and 21 naming an untranscribed class, leaving **12 past the
class filters** — 5 standing under their own correction, 7 naming no row, and none a finding,
because #153 fixed them. Three of those twelve are *in this file*, quoting the examples
above, which is the fifteen-findings note at `_DEFER` holding for a third time.

**And the verb is where the residue really is.** `image_math.py`'s docstring carried three
sentences #145 made false and the gate did not see them, because it says *"a click goes
through `PlugInFilterRunner`"* and this rule reads *"wants"* and *"needs"*. What found it was
`docs/wayfinder/image-math.md`'s copy of the same claim, which does say *"needs"* — so the
finding arrived, one file away, in the direction that is useful. Widening to *"goes through"*
was measured and refused: it is how this repo describes **ij1's** control flow, which is
description and not owed work, the same reason the deferral rule below is triaged and not
gated. Two more of #153's defects came the same way — `opener.py`'s *"shows a `GenericDialog`
PyFiji has not got"* and `tiff_writer_reference.js`'s *"is expected to REFUSE"* — both read by
hand off this residue list. **The rule is unusable as a gate at those verbs and was productive
as a one-off sweep**, which is [#152]'s split arriving a second time and is worth stating
rather than glossing.
"""
from __future__ import annotations

import argparse
import ast
import bisect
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
#:
#: **No possessive, added by #153 and measured on that ticket's own corrected text.** *"refuses
#: at `Animator.run`'s `options` branch"* is true and this rule called it false: the object of
#: the sentence is a **branch**, and `transcribed_classes` answers for classes and
#: `refusing_functions` for whole functions. Nothing here can see inside one. It is the same
#: narrowing `WANT` below carries for the same reason, so the two now agree on granularity.
CLAIM = re.compile(
    r"\b(?:wait|waits|waiting|refuses|refusing)\s+(?:on|at)\s+"
    r"(?:a\s+|an\s+|the\s+)?`([^`'\n]{2,60})`(?!')")

#: The verb `CLAIM` does not have, and the one this repo actually writes refusals with.
#: `wants`/`needs` matches **137** sites against `CLAIM`'s thirty, and #153's own specimen
#: is one of them — *"the same `ImagePlus` chosen twice wants `ij.plugin.Duplicator`"*,
#: invisible to `CLAIM` because there is no `on` or `at` after the verb.
#:
#: **No indefinite article, and no possessive**, both measured rather than assumed. The
#: widened verb reaches 25 sites that pass this file's other two filters, and every one of
#: the three the row gate below cannot exclude is one of these two shapes: *"needs **an**
#: `ImagePlus` for its calibration"* is an argument at call time and not a mechanism, and
#: *"`CompositeImage`'s display modes"* asks for a **part** of a class that
#: `transcribed_classes` can only answer for whole. So they are excluded here, where the
#: reason is one clause each, rather than in an allowlist where it would be a name.
WANT = re.compile(
    r"\b(?:want|wants|wanting|need|needs|needing)\s+(?:the\s+)?`([^`'\n]{2,60})`(?!')")

#: How far from the verb a backticked menu label still names the row the claim is about.
#: 300 characters is about four wrapped lines of comment, and it is the measured span of
#: #153's live cluster rather than a round number: the widest gap between label and verb
#: is `animator.py`'s two lines, and widening it to a whole docstring starts collecting
#: the labels a module merely mentions — which is how `transcribed_classes` would have
#: gone wrong for the same reason (see its *"only the module named after it"* rule).
ROW_WINDOW = 300

#: The pre-#143 idiom, and the reason it is worth a second source: a comment block sitting
#: directly above the `register(...)` call for the row it describes. **All five of #153's
#: specimens have this shape and no other** — they were all in `_register_builtins`, which
#: is exactly the arrangement [#143](https://github.com/aseeber/PyFiji/issues/143) moved
#: apart. Kept because the specimens are the historical text and a check that cannot read
#: them is a check tested against nothing.
REGISTER = re.compile(r'^\s*register\(\s*"([^"]*)"')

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
#:
#: **The `waits on #N` idiom went 7 -> 8, and the ticket that moved it is**
#: **[#186](https://github.com/aseeber/PyFiji/issues/186).** `tools/interlaunch.py`'s ruling
#: on `IJ_Prefs.txt` rests on a baseline digest the harness now records and no committed
#: table carries yet, because filling it needs a drive and
#: [#209](https://github.com/aseeber/PyFiji/issues/209) already owns one. The ticket is
#: named in the sentence, so the deferral is as resolvable as this idiom's ever are; what
#: the tool cannot do is read that ticket's state. Second exercise of the census, and the
#: advice above still does not apply to a pattern whose regex already requires the number.
#:
#: **This note is written across two lines on purpose.** The pattern forbids a newline inside
#: its gap, so spelling the idiom and then a real ticket number on one line would make the
#: census a candidate of the very idiom it is a census of. A page about a pattern must not
#: spell one -- which #183 tripped over twice in one session.
#:
#: **Third exercise, and the two new candidates are a REFUSAL to defer rather than a
#: deferral.** #189 raised the same idiom twice -- once in `tools/static_writers.py`'s header
#: and once in ADR 0014 -- in a sentence whose point is that the work does *not* wait: the
#: census's write side needs no reachability, so the two tickets open against `arg_reach`'s
#: soundness do not gate it. The idiom fires on a sentence that says the opposite of what the
#: idiom means, which is the limit of a substring rule and is exactly why this census admits
#: candidates instead of failing on them. Both name their ticket, so both are as resolvable
#: as this idiom ever gets.
#: **Fourth exercise, and it is the plainest one yet: a row waiting on ANOTHER ROW.**
#: [#365](https://github.com/aseeber/PyFiji/issues/365) transcribed
#: `StackConverter.convertToRGBHyperstack`, whose two statements are a type guard and
#: `new ij.plugin.CompositeConverter().run("composite")` — and that second statement is
#: `Image ▸ Color ▸ Make Composite`, an unbuilt row with a ticket of its own. So the
#: sentence says the arm is
#: held up by that ticket, names it, and the class in front of it is fully transcribed.
#: This is the idiom used for exactly what it is for, and the advice at the top still does
#: not apply: the pattern already requires the number, so naming it harder cannot bring the
#: census down. What *would* bring it down is that row landing.
#: **Fifth exercise, and the first where the advice at the top has no target.** #301
#: raised `_DEFER` by three, once in each of `ij1/calibrator.py`,
#: `ij1/particle_analyzer.py` and `ij1/scale_dialog.py`, in the same sentence three
#: times over: each class computes its whole dialog's seed and then stops on a widget,
#: so what is deferred is *building that widget* and the state is left inspectable on a
#: `pending` attribute so whoever does it inherits the arithmetic graded rather than
#: guessed.
#:
#: There is no ticket to name. The four entries above all point at an issue, and the top
#: of this note says naming one is how the census comes down — but a widget
#: `ij.gui.GenericDialog` does not have is tracked by the **mechanism queue**, which is
#: `command_survey.MECHANISM_NAMES` and a count of refusing rows, not by an issue. So
#: this is the case the advice does not cover, and the honest answer is to admit the
#: three and say why rather than to reword three sentences into not tripping a
#: substring.
#:
#: What would bring it down is `GenericDialog.addTextAreas` and `GenericDialog.addPanel`
#: landing, which is two names in that queue and three of these candidates at once.
#: **[#482](https://github.com/aseeber/PyFiji/issues/482) moved two of the six and the
#: ceiling with them, and both moved for the same reason: a landing that retires a mechanism
#: has to say where its rows went.** The two new `waits on #N` and `later ticket` candidates
#: are `plugin_installer`'s corrected ruling, `writer.PATH_ARMS`' ten sentences naming
#: nine encoders, and `docs/wayfinder/save-dialog.md`'s own account of them — every one a
#: genuine deferral to a ticket nobody has raised
#: yet, which is exactly what this census counts and exactly what it cannot resolve.
#:
#: Worth one line because it is the **first** movement here caused by paying a mechanism
#: rather than by naming one: eighteen rows left the queue and two of them arrived in this
#: census on the way out. A ticket that discharges work can raise this number honestly.
#: **62 -> 61 at [#501](https://github.com/aseeber/PyFiji/issues/501), and the ticket did not
#: move it — it found it already there.** The derived census read 61 on the commit before that
#: ticket as well as after, with the per-idiom table printing `waits on #N ... <-- was 12`, so
#: the ceiling had been one too high for at least a landing and the report had been saying so
#: on every run. Measured both sides rather than assumed: the candidate *sets* are identical,
#: element for element, across #501's whole diff.
#:
#: That is this file's own rule arriving on this file's own number. The ceiling exists because
#: *a debt nobody re-reads is a debt that becomes a lie*, and a ceiling that sits one above
#: the tree is the cheapest version of that lie — it admits a candidate nobody can point at,
#: and it does it while `--check` stays green, because the assertion is `<=`. The `<-- was`
#: marker is the instrument that catches it and the only thing it needs is somebody reading it.
#: Lowered here so the next sentence that trips an idiom costs a decision rather than being
#: absorbed.
#: **And 62 again when #501 was merged with main**, because the two landings between its
#: branch point and its merge (#505, #506) added one `waits on #N` candidate between them, which
#: main's own census reads as 62 against main's 62. The lowering was right on the tree it was
#: measured on; the merge is a different tree, and the number is read off it again.
#: **62 -> 63 at [#562](https://github.com/aseeber/PyFiji/issues/562), and the candidate is
#: a deferral this file's own advice says to admit rather than reword.**
#: `generic_dialog.add_text_areas`' docstring records that `:844` attaches a `TextListener`
#: to the **first** text area and `:847-850` attaches none to the second, and ends *"a later
#: ticket that wires text events must wire exactly one of these two"*. There is no ticket to
#: name: nothing in `ui/` delivers a text event to any widget, `ij1/scale_dialog.apply_scale`
#: declares the same absence from the other end, and neither has an issue.
#:
#: What makes it worth the raise rather than a rewording is **which** fact would be lost.
#: The absence is not *text events are missing* — that is already written down twice. It is
#: that the two areas are **not symmetric**, which is one statement of ij1 and is invisible
#: from either existing declaration; a port that wired both would be wrong and no test here
#: could say so. The paragraph above's rule is that a sentence naming a widget the mechanism
#: queue tracks is the case the *name a ticket* advice does not cover, and this is the same
#: case one level down: a sentence naming an asymmetry nothing tracks at all.
#:
#: **The second movement on this commit is in the pane below and not here**, and the pair is
#: worth reading together: `owed_by_a_prose_ruling` went 47 -> 48 by `ij.Macro`, and no
#: sentence was written to do it. `batch_processor.PROCESSING_ABSENT` was a constant no
#: table pointed at and is now two rows' `MENU_GAPS` value, so the loop below started
#: reading a sentence that had been sitting in the tree since #340. That is the docstring's
#: own *"it can move with no sentence being written"* arriving by a third route — not a
#: module transcribing more of a class, but a **table adopting a sentence**.
#: **63 -> 64 at [#564](https://github.com/aseeber/PyFiji/issues/564), and the candidate is
#: a deferral to an *instrument* rather than to a ticket — which is a shape this census has
#: not held before.** `docs/wayfinder/particle-rows.md` §7 and
#: `tests/test_particle_analyzer.py`'s header both close by deferring
#: `particle-reference.tsv` to a session that has the desktop, because that ticket asked for
#: the particle counts to be graded against ij1 under `jjs` and `jjs` lives in the bundled
#: JRE under the team's Fiji — outside the directories that session could read, with no
#: `java` on its path at all.
#:
#: **This paragraph is written around its own idiom and that is deliberate.** The halves at
#: `:321` exist so this file is not its own first hit, and a note *quoting* a candidate
#: sentence defeats them: the first draft did, the per-idiom line read `41 <-- was 40` with
#: the ceiling at 64, and the raise would have been paying for the explanation as well as
#: for the claim. `redaction_sweep`'s rule, arriving on the one file that already knew it.
#:
#: So the deferral is not *somebody should do this work*; it is *this work needs a machine
#: this session was not on*. There is no ticket to name, for the third distinct reason in
#: this note's history: the first was a widget the mechanism queue tracks instead of an
#: issue, the second an asymmetry nothing tracks at all, and this is a **reference the
#: instrument census tracks** — `tools/fiji_locks.py`'s *neither* bucket, one `jjs` run of
#: twenty lines.
#:
#: What makes it worth the raise rather than a rewording is the same test the two before it
#: passed: which fact would be lost. The sentence is not *no reference was taken* — that is
#: said plainly three times. It is **what the three substitutes cannot catch** — a shared
#: error across `Wand`, `PolygonFiller` and `FloodFiller`, which a closure property survives
#: by construction. A rewording that dropped the deferral would leave the residual risk
#: named and nobody holding it.
#: **Two buckets were corrected at [#655](https://github.com/aseeber/PyFiji/issues/655) and
#: the ticket did not cause either.** `_DEFER`'s bucket read 40 against a derived 39 and
#: `#N will` read 2 against a derived 3 on a tree #655 had not touched — measured per file
#: against `HEAD`, which is how a landing tells its own drift from somebody else's. The sum
#: never moved, so `TRIAGE_CEILING` and the test that compares the two stayed green through
#: it: **the ceiling is the ratchet and the census is prose, and prose has no oracle.** One
#: sentence somewhere moved from one idiom to the other and this record did not follow it.
#: That is the thing the `<-- was` column in `--check`'s output exists to print, and it had
#: been printing it for at least a ticket before anybody read it.
#:
#: **And writing that paragraph cost a round of the trap `corrected_above`'s own note
#: describes.** The first draft spelled `_DEFER`'s two words out, this file is in the
#: corpus, and the census it was correcting went straight back to 40 — one over the
#: ceiling, on a sentence whose only subject was the ceiling. The note at `corrected_above`
#: says *the word is changed rather than spelled in halves*, and the fix here is the same
#: one: name the constant. That is the third time this file has caught its own prose and
#: the first where the prose was *about the count it moved*.
_TRIAGE_WHOLE = (
    (0, _DEFER, re.compile(r"\b" + _DEFER, re.IGNORECASE), _DEFER, False),
    (1, _A_LATER, re.compile(r"\bis (?:a )?later\b", re.IGNORECASE), "later", False),
    (2, "waits on #N", re.compile(r"\bwait(?:s|ing)? on\b[^.\n]{0,30}#\d{1,4}", re.IGNORECASE), "wait", True),
    (3, "#N's question", re.compile(r"#\d{1,4}[^\n]{0,12}\bquestion\b", re.IGNORECASE), "question", True),
    (4, "#N will", re.compile(r"#\d{1,4}[^\S\n]+will\b", re.IGNORECASE), "will", True),
    (5, _OPEN_ON, re.compile(r"\bis open on\b", re.IGNORECASE), _OPEN_ON, False),
)

TRIAGE_ADMITS = {
    _DEFER: 39,
    "waits on #N": 12,
    "#N's question": 8,
    _A_LATER: 2,
    "#N will": 3,
    _OPEN_ON: 0,
}
TRIAGE_CEILING = 64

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
    """A sentence the tree contradicts. `module` is the file that makes it false.

    `rows` and `via` are filled whenever `rows_in_view` found a row, which since #171 is
    both verbs — so the report can say *which* row and *which* convention identified it, and a
    reader can disagree with that step on its own. They are empty for the shape that is the
    residue rather than the exception: a claim naming only the class, which `CLAIM` still
    judges on the class alone and `WANT` does not judge at all.
    """
    target: str
    module: str
    rows: tuple[str, ...] = ()
    via: str = ""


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
            source = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if ".java" not in source:
            continue
        stem = _flatten(path.stem)
        if not any(_flatten(cls) == stem for cls in JAVA_CITATION.findall(source)):
            continue
        try:
            doc = ast.get_docstring(ast.parse(source)) or ""
        except SyntaxError:
            continue
        for cls in JAVA_CITATION.findall(doc[:CITATION_HEAD]):
            if _flatten(cls) == stem:
                index.setdefault(cls, _rel(path).removeprefix("src/pyfiji/"))
    return index


@functools.lru_cache(maxsize=512)
def _module_defs(src_dir: str, module: str) -> frozenset[str]:
    body = (pathlib.Path(src_dir) / module).read_text(encoding="utf-8")
    return frozenset(re.findall(r"^\s*def\s+([A-Za-z_][A-Za-z0-9_]*)\b", body, re.M))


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
    name = _snake(method)
    if name not in _module_defs(str(SRC), module):
        return False
    return name not in refusing_functions(module)


@functools.cache
def refusing_functions(module: str) -> frozenset[str]:
    """The functions in a module whose whole body is a refusal — a `def` that is an address.

    **A `def` is not a transcription when all it does is raise**, and this repo writes that
    deliberately: `auto_thresholder.get_threshold` exists so *"that a citation into
    `AutoThresholder` lands somewhere true, and so that the mechanism a threshold row waits
    on has one address"*. Without this, `transcribes` reads the `def` and credits seventeen
    histogram algorithms nobody wrote — which is the *"names transcribed, arithmetic
    refused"* asymmetry `auto_thresholder`'s docstring calls *"the module"*.

    Measured on #153's widened verb: this is what lets *"wants `AutoThresholder`"* be
    answered by naming the method it wants (`AutoThresholder.getThreshold`) rather than by
    an exemption. The granularity lesson is `transcribes`' own, one level down — its
    `TextRoi.updateBounds` case says a class can be transcribed with the method a row waits
    on missing; this says the method can be there and still be the wait.
    """
    try:
        tree = ast.parse((SRC / module).read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError, OSError):
        return frozenset()
    bare: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        stmts = [s for s in node.body
                 if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                         and isinstance(s.value.value, str))]
        if len(stmts) == 1 and isinstance(stmts[0], ast.Raise):
            bare.add(node.name)
    return frozenset(bare)


def live_mechanisms() -> set[str]:
    """Every mechanism a live refusal table names, asked of the running package.

    The tables are the owners; everything else in this repo that names a mechanism is a
    copy, and this tool exists because copies move apart. Both are dictionaries of
    *label → mechanism*, so the values are what a claim would be quoting.

    The raw names go in beside the dotted ones — `MECHANISM_GAPS` says `ij.io.SaveDialog`
    and `file_saver.py`'s prose says `SaveDialog`, and those are the same mechanism.

    **The last-dot split is skipped for a value with a space in it, added by #153.** That
    split was written when every value was a dotted class name; #147 made twenty of the
    twenty-one **sentences** (*"a modal message box for IJ.showMessage
    (SimpleCommands.java:131-134)"*), so it was putting fourteen tokens like `java:131-134)`
    into an *exemption* set — the direction where junk silences a finding rather than raising
    one. A dotted class name has no space and a sentence does, so this needs no parsing.

    It does **not** make the class names inside those sentences exempt, and
    [#171](https://github.com/aseeber/PyFiji/issues/171) refused every way of making it: a
    regex over the values puts eight menu-path words and two citation tokens into an
    *exemption* set, and a second machine-readable field would be empty for twelve of the
    seventeen rulings and would name the caller for the rest. The docstring section above
    holds both measurements. What that ticket found instead is that the exempting oracle was
    already built and wired to one verb, so `audit` reaches it from both now — a true
    *"<row> refuses at <the class its ruling owes>"* stands on the **row**, and the class names
    inside a sentence stay unreadable because that is what they are. The residue is
    `owed_by_a_prose_ruling()`, which is one target over this tree and is printed by `report`
    rather than written down here. (ResultsTable is spelled without backticks throughout this
    file on purpose — with them these paragraphs are their own findings, which is the note at
    `_DEFER` holding again.)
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
            if " " not in mechanism:
                live.add(mechanism.rsplit(".", 1)[-1])
    return live


#: Identifier-shaped, in a `MECHANISM_GAPS` value that is a sentence. Deliberately loose —
#: it is the regex #171 refused, kept because refusing it is a measurement and a measurement
#: needs an instrument. Nothing gates on what this matches; `owed_by_a_prose_ruling` filters
#: it down to what `transcribes` answers for, and that is what the residue is.
PROSE_IDENT = re.compile(r"\b((?:[a-z][A-Za-z0-9_]*\.)*[A-Z][A-Za-z0-9_]*"
                         r"(?:\.[a-z][A-Za-z0-9_]*)?)\b")


def names_pyfiji_transcribes(sentence: str) -> frozenset[str]:
    """The identifier-shaped tokens in **one** prose ruling that `transcribes` answers yes for.

    `owed_by_a_prose_ruling` is this over the two row-keyed tables, and that is the whole of
    the difference. Split out by [#289](https://github.com/aseeber/PyFiji/issues/289), which
    needed the same reading over a corpus those tables do not reach: a refusal sentence raised
    by an arm **no menu row can carry**. `simple_commands`' `install` was one, it named
    `ij.plugin.BrowserLauncher` as absent, `browser_launcher.py:153` transcribes that class in
    full, and no instrument in this tree could see it — every oracle over a refusal sentence
    is keyed by a label. `docs/wayfinder/the-claim-and-the-row.md` §8 predicted the shape and
    could not bound the population; #289 measured it at **18 sentences over 7 modules naming
    10 credited identifiers**, one of them that defect.

    **No behaviour changes here and that is deliberate.** This is the body of the loop below,
    lifted so a per-module test can take the same reading without reimplementing
    `PROSE_IDENT`, `_split_target` and `transcribes` — three parts whose agreement is the
    measurement. Widening the *corpus* is a decision #171 spent a whole ticket refusing
    designs for, so it stays that ticket's to take; what #289 leaves is the function and the
    number.
    """
    owed = set()
    for name in PROSE_IDENT.findall(sentence):
        split = _split_target(name)
        if split is not None and transcribes(*split):
            owed.add(name)
    return frozenset(owed)


@functools.lru_cache(maxsize=1)
def owed_by_a_prose_ruling() -> frozenset[str]:
    """The residue #171 leaves: classes a prose ruling owes and this file cannot see.

    A `MECHANISM_GAPS` value that is a sentence names, somewhere inside it, the thing the row
    is short of. `live_mechanisms` cannot lift it out — see its own note, and the docstring
    section above for why every way of lifting it was refused. So a claim naming one of these
    and **no row** is judged on the class alone and reported, which is the shape #171 chose to
    leave rather than to guess at.

    **This is the count, not a sentence about the count**, which is #152's own prescription and
    the reason this function exists at all: the hole was priced at twelve classes by reading the
    rulings and is one by asking `transcribes`. Everything else those sentences name is either
    not an ij1 class name (`PROSE_IDENT` will happily return the word `Folder`) or a class this
    project has not transcribed, and neither can reach a finding.

    `IJ.getDirectory` is the second member and is **not** this shape: it is the class/arm gap
    #153 ruled on, where the fix is to sharpen the sentence to the arm. It is left in because
    excluding it would need a rule that reads granularity out of English, which is the same
    refusal one level down.

    **Two to five with [#307](https://github.com/aseeber/PyFiji/issues/307)**, which is the
    first time this set has moved and the first evidence that it moves the way it was meant
    to: three names from one ticket's three sentences, for three different reasons — a
    class/arm gap (`GenericDialog.addSlider`), a class named as *where a field lives* rather
    than as what is missing (`ImagePlus`, and ADR 0007 is why), and a refusing class citing its
    own arm's line in ij1's source (`ImageMath`). None is the prose shape #171 turned this on
    for, and `tests/test_claim_audit.py` holds the census with a line on each.

    **And it can move with no sentence being written**, which
    [#325](https://github.com/aseeber/PyFiji/issues/325) measured and which is a property of
    this derivation rather than of any ruling: the loop below asks `transcribes` about the
    names in *today's* tables, so a module that transcribes part of a class puts **every**
    refusal naming that class into this set at once. `ij1/profile_plot.py` holds
    `ij.gui.ProfilePlot`'s two static fields and neither of the members
    `mechanism_reach.SITES` names, and four rulings — three of them another module's —
    joined on that commit without one of them changing. So a reader who finds a name here
    should ask which of the two moved, the sentence or the tree.
    """
    owed: set[str] = set()
    for table in (_executer().MECHANISM_GAPS, _executer().OPEN_SAMPLES_GAPS):
        for mechanism in table.values():
            if " " not in mechanism:
                continue
            owed |= names_pyfiji_transcribes(mechanism)
    return frozenset(owed)


@functools.lru_cache(maxsize=1)
def registered_rows() -> frozenset[str]:
    """Every menu label PyFiji registers, asked of the running package.

    `executer.COMMANDS` is the whole surface — built rows, refusing rows and the ladder
    alike — because the question here is *"does this sentence name a row"*, not *"does
    that row work"*. The second question is `gapped_rows`', and asking them separately is
    what keeps the gate from needing `tools/command_survey.py` and its inventory.
    """
    return frozenset(_executer().COMMANDS)


@functools.lru_cache(maxsize=1)
def gapped_rows() -> frozenset[str]:
    """The rows a live refusal table says are waiting on a mechanism.

    The keys of the same two tables `live_mechanisms` reads the values of, and the pair is
    the whole of the row gate: **a named row cannot need a mechanism unless one of these
    says so.** `MECHANISM_GAPS` is filled during registration from each command module's
    own `MENU_GAPS` (`executer.ROW_DECLARATIONS`), so this is derived from the modules
    rather than from a list here — which is what #143's de-funnelling bought and what a
    copy of it would throw away.
    """
    ex = _executer()
    return frozenset(ex.MECHANISM_GAPS) | frozenset(ex.OPEN_SAMPLES_GAPS)


@functools.lru_cache(maxsize=1)
def module_rows() -> dict[str, frozenset[str]]:
    """Module stem → the labels that module declares, off `MENU_ROWS`.

    **This is the source #153 exists for.** #143 moved each row's reasoning into the module
    that owns the row, so from that ticket onward a claim about a row usually names no
    label at all — it is simply *in* the file whose `MENU_ROWS` names one. `gaussian_blur`'s
    docstring is the case: three false sentences about a mechanism, and the label
    `Gaussian Blur...` is at `:1073`, a thousand lines below the sentence at `:25`.

    Derived, not recorded, for the reason `transcribed_classes` is: a module that adds a row
    tomorrow is covered without an edit here.

    **`MENU_GAPS` is unioned in, and leaving it out was a measured mistake.** A module's
    refusing rows are deliberately *outside* `MENU_ROWS` — `simple_commands` says so at its
    own declaration: *"The rows that this class does not run are not in `MENU_ROWS` at all
    — they are `MENU_GAPS`"*. Without the union, the eight sentences in that file that
    discuss its twenty gaps read as a module with no gapped row, and the gate would judge
    every one of them. With it, they exempt themselves, which is the right bias: this
    file's whole thesis is that a false positive switches a check off and a false negative
    only leaves it where it was.
    """
    out: dict[str, frozenset[str]] = {}
    for mod in _executer().command_modules():
        rows: set[str] = set()
        for attr in ("MENU_ROWS", "MENU_GAPS"):
            declared = getattr(mod, attr, None)
            if isinstance(declared, (dict, tuple, list, set, frozenset)):
                rows |= set(declared)
        if rows:
            out[mod.__name__.rsplit(".", 1)[-1]] = frozenset(rows)
    return out


def rows_in_view(path: pathlib.Path, lines: list[str], flat: str, start: int, end: int,
                 lineno: int) -> tuple[frozenset[str], str]:
    """Which registered rows this sentence is about, and which convention said so.

    Three sources, in falling order of how directly the text names the row. Each is a
    convention this repo already has, so none of them is a heuristic about English:

    - **`label`** — a backticked menu label within `ROW_WINDOW` of the verb. The prose
      idiom, and the one four of #153's five live findings use.
    - **`register`** — the `register("...", ...)` call the comment block sits directly
      above. The pre-#143 idiom, and the shape all five *specimens* have.
    - **`MENU_ROWS`** — the enclosing command module's own declared rows. The post-#143
      idiom, and the reason this ticket says *"the cost is about to multiply"*.

    Returns an empty set when no source finds a row, which is the gate's whole precision:
    a sentence that names no row is not judged here at all.
    """
    labels = registered_rows()
    window = flat[max(0, start - ROW_WINDOW):end + ROW_WINDOW]
    named = frozenset(l for l in re.findall(r"`([^`\n]{2,60})`", window) if l in labels)
    if named:
        return named, "label"

    # The next code line below the comment block. Stopping at the first line that is
    # neither blank nor comment nor docstring continuation, because a `register` call
    # further down than that belongs to a different row.
    for k in range(lineno - 1, min(len(lines), lineno + 30)):
        hit = REGISTER.match(lines[k])
        if hit:
            return (frozenset({hit.group(1)}) if hit.group(1) in labels
                    else frozenset()), "register"
        stripped = lines[k].strip()
        if stripped and not stripped.startswith(("#", '"', "'", "*", ">", ")")):
            break

    own = module_rows().get(path.stem, frozenset()) if path.suffix == ".py" else frozenset()
    return (own & labels), "MENU_ROWS"


#: This repo's *correction idiom*, and the reason the gate has to read it: a findings
#: document is a **record of a moment**, so its stale paragraph is kept and an addendum is
#: put above it. `docs/wayfinder/gaussian-blur.md` says so in as many words — *"Kept as
#: written because the reasoning it records is the reasoning #145 corrected"* — and both it
#: and `docs/wayfinder/image-math.md` were findings of the row gate's first run, which is
#: how this condition got measured rather than guessed. **A check that demanded those be
#: current would be demanding the record be destroyed.** Three markers, all live in the
#: tree: a `>` blockquote (`gaussian-blur.md`), a `~~…~~` strike (ADR 0007 since #152), and
#: a parenthesis naming the ticket (`filters3d.md`). A ticket number is required in all
#: three, so an ordinary quotation is not an exemption.
CORRECTED = re.compile(r"^\s*(?:>|.*~~)")
CORRECTED_LOOKBACK = 8


def corrected_above(lines: list[str], lineno: int) -> bool:
    """Is this claim standing under an addendum, or inside one, that names a newer ticket?

    (*"names a lat" "er ticket"* is what this line said first, and it put a thirty-fourth
    candidate in the triage pane against a ceiling of 52 that summed to 52. That is this
    file's own fifteen-findings note arriving for the third time, so the word is changed
    rather than spelled in halves: `_DEFER`'s split is for the pattern, not for prose.)

    Raw lines rather than the joined text, because `_joined` strips the `>` that is the
    whole signal — the same reason the table-row exclusion above reads `source` and not
    `flat`.

    **The claim's own line is checked too, and that is not a convenience.** A strike quotes
    the sentence it retires — ADR 0007's `~~"~40"~~` is the house form — so a correction
    written in this repo's own style *contains* the false claim verbatim. Every one of #153's
    own four fixes tripped the gate on its own strike before this line existed, which is as
    clean a demonstration as the condition could ask for: the alternative is a correction
    idiom that may not quote what it corrects.
    """
    for k in range(max(0, lineno - 1 - CORRECTED_LOOKBACK), lineno):
        line = lines[k]
        if CORRECTED.match(line) and re.search(r"#\d{1,4}", line):
            return True
    return False


def _executer():
    """`pyfiji.ij1.executer`, with the path set up. See `live_mechanisms`' own note."""
    src = str(REPO / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from pyfiji.ij1 import executer
    return executer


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


def _strip_lead(line: str) -> str:
    s = line.lstrip()
    if not s:
        return ""
    c = s[0]
    if c == "#":
        if len(s) >= 2 and s[1] == ":":
            return s[2:].lstrip()
        if len(s) >= 2 and s[1].isspace():
            return s[1:].lstrip()
        return s
    if c == "*" or c == ">":
        return s[1:].lstrip()
    return s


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
        text = _strip_lead(line)
        flat.append(text)
        owner.extend([n] * (len(text) + 1))                        # +1 for the joiner
    return " ".join(flat), owner


def _joined_spans(lines: list[str]) -> tuple[str, list[int]]:
    """Like `_joined`, storing one end-offset per line instead of a per-character owner list."""
    flat: list[str] = []
    ends: list[int] = []
    pos = 0
    for line in lines:
        text = _strip_lead(line)
        flat.append(text)
        pos += len(text) + 1
        ends.append(pos)
    return " ".join(flat), ends


def _read_norm(path: pathlib.Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").replace("\r\n", "\n")
    except (UnicodeDecodeError, OSError):
        return None


def _read(path: pathlib.Path) -> list[str] | None:
    """The file's lines, or None when it will not decode.

    Splitting on `\\r?\\n` and not `splitlines()`, for the reason `command_survey.read_tsv`
    gives at length: `splitlines()` breaks on every Unicode line boundary, and two
    committed references carry vertical tabs — which would put a reported line number
    several lines away from the sentence.
    """
    norm = _read_norm(path)
    return None if norm is None else norm.split("\n")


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
        norm = _read_norm(path)
        if norm is None:
            unread.append(path)
            continue
        checked += 1
        lines: list[str] | None = None

        has_claim = "wait" in norm or "refus" in norm
        has_want = "want" in norm or "need" in norm
        if "`" in norm and (has_claim or has_want):
            lines = norm.split("\n")
            flat, ends = _joined_spans(lines)
            # **One funnel, and the single clause the two verbs differ in.** They were two loops
            # until #171, and the difference between them was four clauses rather than one: #153
            # widened the verb, measured the residue on the widened verb, and put both guards that
            # residue bought on that verb alone. So the older branch kept judging a claim standing
            # under its own correction and a claim whose row a live table carries — and a missing
            # guard produces findings, which is the direction that looks like the check working.
            # The clause that stays is #153's own precision argument: `WANT` judges nothing it
            # cannot attach to a row, and `CLAIM` judges the class alone, because both of #96's
            # founding specimens name a class and no row.
            checks = []
            if has_claim:
                checks.append((CLAIM, False))
            if has_want:
                checks.append((WANT, True))
            for pattern, needs_a_row in checks:
                for match in pattern.finditer(flat):
                    lineno = bisect.bisect_right(ends, match.start()) + 1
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
                    if corrected_above(lines, lineno):
                        continue
                    rows, via = rows_in_view(path, lines, flat, match.start(), match.end(),
                                             lineno)
                    if rows & gapped_rows():
                        continue
                    if needs_a_row and not rows:
                        continue
                    # Keyword arguments throughout: `Finding` and `Candidate` inherit their first
                    # three fields from `Site`, so positional construction reads correctly and is
                    # wrong — which is what the reintroduction tests caught when the base landed.
                    findings.append(Finding(path=path, lineno=lineno, line=source, target=target,
                                            module=transcribed_classes()[cls],
                                            rows=tuple(sorted(rows)), via=via))

        lower_norm = norm.lower()
        has_hash = "#" in norm
        triage_hits: set[tuple[int, int]] = set()
        for idx, _idiom, pattern, needle, needs_hash in _TRIAGE_WHOLE:
            if (needs_hash and not has_hash) or needle not in lower_norm:
                continue
            prev_pos = 0
            line_no = 1
            for m in pattern.finditer(norm):
                start = m.start()
                line_no += norm.count("\n", prev_pos, start)
                prev_pos = start
                triage_hits.add((line_no, idx))
        if triage_hits:
            if lines is None:
                lines = norm.split("\n")
            for n, idx in sorted(triage_hits):
                triage.append(Candidate(path=path, lineno=n, line=lines[n - 1],
                                        idiom=TRIAGE[idx][0]))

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
            if f.rows:
                shown = ", ".join(f"'{r}'" for r in f.rows[:3])
                more = f" (+{len(f.rows) - 3})" if len(f.rows) > 3 else ""
                out.append(f"      the row is {shown}{more}, found by {f.via} — and "
                           f"MECHANISM_GAPS does not carry it")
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
    # #171's residue, printed rather than written down, and printed even at zero: the whole
    # ticket turned on this population being measured instead of read off the rulings, where
    # it looked twelve times larger. Naming the members and not only the count, because the
    # useful question when it moves is *which* class a ruling started owing.
    owed = sorted(owed_by_a_prose_ruling())
    out.append(f"  {len(owed)} class(es) a prose refusal ruling owes and this tool cannot "
               f"lift out of the\n  sentence, so a claim naming one of them and no row is "
               f"judged on the class alone:")
    out.append(f"    {', '.join(owed) if owed else '(none)'}")

    if result.unread:
        out.append(f"  {len(result.unread)} file(s) matched a text suffix and would not "
                   f"decode as UTF-8, so they were NOT read:")
        for p in result.unread:
            out.append(f"    {_rel(p)}")

    return "\n".join(out)


def findings(result: Audit, ceiling: int | None = None) -> list[str]:
    """What `--check` sets its exit status from, tagged per clause (#214).

    Deliberately *not* `audit()` renamed, and not `report()` either. `audit()` appends
    `Finding` objects rather than strings and `report()` appends twenty lines of prose that
    say nothing about whether the tree is red -- moving either under this name would mint
    dozens of clauses no test could plant, which is `settle_and_sweep.sections()`'s
    precedent. This wraps the two failure predicates `main()` already had and nothing else.

    `ceiling` is an argument so a widened triage list can be planted without editing
    `TRIAGE_CEILING`, the same reason `silent_arms` injects all five of its pins.
    """
    ceiling = TRIAGE_CEILING if ceiling is None else ceiling
    bad: list[str] = []
    for finding in result.findings:
        bad.append(f"contradicted: {finding.where()} says {finding.target} and "
                   f"{finding.module} transcribes it")
    if len(result.triage) > ceiling:
        bad.append(f"widened: {len(result.triage)} triage candidates against a ceiling of "
                   f"{ceiling}. Name the ticket in the sentence, or raise the ceiling in "
                   f"TRIAGE_CEILING and update TRIAGE_ADMITS beside it.")
    return bad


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
    bad = findings(result)
    for line in bad:
        if line.startswith("widened:"):
            print(f"\nTRIAGE {line.upper().split(':', 1)[0]}: {line.split(': ', 1)[1]}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
