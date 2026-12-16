"""Named absences: where a docstring says a call is missing and the code runs on anyway.

`CONTEXT.md`'s hundred-and-thirteenth caution ([#167](https://github.com/aseeber/PyFiji/issues/167))
states the rule this tool is the oracle for, in its own words:

> **A prose absence and a raised refusal are not the same artefact, and only one of them is
> measured.** The habit that follows: an absence named in a docstring owes either a raise that
> cites it or a sentence saying which arm the code takes instead. `maximum_finder` had the
> sentence and the sentence was wrong about its own reason, which is the failure mode a raise
> does not have.

`Find Maxima...` ran the whole time, silently taking one arm of a question it never asked. It was
found by a 27-row hand sweep ([#150](https://github.com/aseeber/PyFiji/issues/150)) and by
nothing else, because a prose absence is not a refusal: `claim_audit` has nothing to audit,
`executer.MECHANISM_GAPS` has nothing to count, and `command_survey --pane mechanism` ranks only
what refuses. Three instruments, one blind spot, and it is the same blind spot in all three.

WHAT #195 ASKED, AND WHY THE PREDICATE IT PROPOSED IS THE WRONG ONE
==================================================================

The ticket proposed a discriminator: *whether the same method both names the call and returns
normally*. It is derivable -- `arms()` derives it both ways, strictly and weakly, and `findings`
keeps it, because a measurement that discriminates nothing today is still the thing that would
speak up if it changed. But it discriminates nothing today, and that is the first finding:

**All 146 named-absence sites are on a path that runs. Not one sits in a scope where every path
raises.** 23 sit in a scope that *can* reach a raise down some branch, which is why both halves
are derived: a scope holding a refusal still hands this reader the silent arm, and reporting
only the weak number would read as though a fifth of the population were covered. The strict
number is 0 and the marker is simply never written on a refusal -- a refusal already has its own
artefact, a `NotTranscribed` raise, and the modules that raise do not also narrate in the same
scope. So *runs rather than raises* partitions the population into itself and the empty set, and
a population question whose answer is **all of them** has to be asked again at a different unit.

The unit it has to be asked at is one layer down from where the ticket looked, and #195's own
first draft got this wrong in a way worth recording: it read a `NOT` + `TRANSCRIBED` **heading**
as the site. But a heading is not an absence, its **items** are: of the 38 block-marker lines,
**21 are headings** governing 86 items between them, and 17 govern nothing and are one site
each -- which is the 103. With only the headings recorded, `polygon_filler.py:94`'s
five-argument `setPolygon` sat outside every window the tool looked through. The `arity` gate
therefore had no specimen, and **the tool's own gate clause is what said so**. #227's rule,
arriving unprompted: the unit is the site.

THE UNIT IS THE SITE AND THE DEFECT IS THE INVERSE ONE
=======================================================

What does discriminate is the polarity `claim_audit` cannot read. That tool asks *you said you
wait on X, but X is built*; its verbs are `waits`/`refuses`/`wants`, present tense, and the
hundred-and-thirty-first caution already recorded that it found four copies of one false sentence
and missed a fifth because *"shows"* is not a verb it reads. **The idiom this tool sweeps for
is not a verb it reads either.** So the mirror defect has never been checked at all:

    a site names an ij1 call as absent, and the same module CALLS that call, live.

`maximum_finder.py:565` said of `` `ip.resetBinaryThreshold()` (`:122`) `` that it was an
absence this module had named, while `:595` called `imp.reset_binary_threshold()` under the
citation `# :122` -- the very line. #195 fixed it. The absence sentence outlived the thing it described, and no ratchet in the tree could
have said so, because every ratchet here reads claims about what is *missing* from PyFiji and
this is a claim about what is missing that is no longer true.

That is the gated clause. The rest of the run is a census, because the honest verdicts are
readings and `stale` is the only one that derives.

**AND IT HAS MISSED ONE, MEASURED — the clause was right and the site did not wear the
convention.** [#289](https://github.com/aseeber/PyFiji/issues/289) found
`simple_commands.installation` carrying the comment *"`isMacintosh` and `isLinux` are not
transcribed -- `ij.py` has `is_windows` alone"* two hundred lines above `show_directory`, which
**calls `IJ.is_linux()`**. That is this clause's sentence word for word, and it went past on two
mechanical counts:

* the site carried **neither marker** -- neither `BLOCK_MARKER` nor `INLINE_MARKER` -- so
  `prose_spans` never clipped it into the corpus at all;
* it spelled the absent calls `` `isMacintosh` `` and `` `isLinux` ``, and `NAMED_CALL` requires
  the argument list because the `arity` gate needs one.

Neither is a defect in this tool and both are worth writing down, because the general form is
the ceiling on every marker-based sweep in this tree: **a convention-driven instrument cannot
see a site that does not wear the convention**, so its population is the sites that opted in and
never the sites that exist. `CORPUS` and `DOMAIN` pin where the marker *is*; nothing can pin
where it is owed. #289 did not widen either -- a rule inferring an absence claim from arbitrary
prose is the shape `claim_audit`'s own docstring records refusing at three widths -- and the
honest note is that every site this run reads is a site that wrote the marker. Read the count
off the run, never off this line.

**AND #289 PAID THE OTHER HALF OF THE HALVES RULE ON THE WAY.** Its first draft of the two
bullets above spelled both markers literally -- here, and in
`src/pyfiji/ij1/simple_commands.py`, which is **inside `CORPUS`**. So the prose describing the
census *joined* it, and the move is measured in both directions: this run read **189** named
absences with that paragraph in the tree and **188** with the two literals replaced by the
symbol names. One site, added by the sentence explaining the number.
`test_neither_marker_is_spelled_in_this_file_or_in_the_tools_source` caught this file's half
immediately; nothing caught the other, because a new site in the transcription tree is exactly
what this tool is built to find and cannot distinguish from a real one. The markers are declared
in halves for the *first* reason and the second is now measured: **a site cannot describe a
sweep in the sweep's own words**, which is `range_citations`' [#235](
https://github.com/aseeber/PyFiji/issues/235) defect in a second tool. Refer to `BLOCK_MARKER`
and `INLINE_MARKER` by name, never by value, in any file under `CORPUS`.

FOUR GATES, AND EACH OWES A SPECIMEN
====================================

The raw join -- *a camel-case call named in the naive window around a marker, whose snake form
is called live in the same module* -- returns **16** candidates over the tree. **One** was a
defect. The other fifteen are the tool's derivation, not its exemption list, and `GATED` pins
how many each gate rejects so a gate that stops rejecting anything goes red:

* **`bounded` (5)** -- the marker's subject is its own bullet item, or its own sentence for an
  inline marker; not a window of lines. `plugin_filter_runner.py:579` writes the inline idiom
  about *"the threshold carry at `:214-222`"*, and a four-line window swept up `setRoi` from
  three lines above, which the marker is not about. A window bounded by lines is bounded on the
  wrong axis -- #216's finding, arriving on a second subject.
* **`corrected` (1)** -- the call is inside a `~~struck~~` span in an item that cites a ticket.
  This tree corrects a sentence by striking it and naming the ticket, so the old wording stays
  readable and stops being a claim; `claim_audit.CORRECTED` reads the same two marks for the
  same reason. Without this gate a sweep reports every correction as the defect it corrects --
  which this one did, **on the very sentence #195 rewrote to fix its own finding**, and that is
  how the gate was found rather than designed.
* **`subject` (8)** -- a list item's subject is its **bolded lead**, `* **<the thing>**`, and
  everything after it is the reason. The reason routinely names calls the item is not about:
  `plugin_filter_runner.py:138`'s subject is *"Escape polling"* and its body says in as many
  words that the reads *"are transcribed"*; `duplicator.py:108`'s is `VirtualStack` and
  `setDisplayRange` is only what `isVirtual()` gates. This is the largest gate and it is the
  one that turns a per-file grep into a per-claim reading.
* **`arity` (0)** -- the prose spells the absent overload's parameter list, and Java overloads
  where Python does not. No live specimen: see `ARITY_NEAR_MISSES`. It also **cannot apply where
  the definition is not local**: `maximum_finder`'s own defect names a method on `ImagePlus`, so
  the module holds the call and not the `def`, and the arity has nothing to be compared against.
  That is a bound rather than a hole -- the other three gates read the prose alone and are the
  reason 15 of 16 are resolved -- but it means the `RULED` residue is where a same-arity overload
  will keep landing, which is exactly what both entries are.

**`RULED` is the residue, and it is a reading rather than a gate** -- pinned by path with its
reason, in the two directions `bullet_citations.RULED` uses. Two entries, both the same shape:
an overload Java distinguishes **by type** at an arity Python cannot see.
`results_table.py:141` names `addValue(int,double)`, the indexed write that can leave a column
hole, against a live `add_value` that is the `addValue(String,double)` append -- and the item
says so itself. They are also why `stale` sitting at zero is not the vacuous pin #226 named:
the derivation must still PRODUCE both candidates for the debt to balance, so an edit that
breaks the join reports `debt paid` rather than going quietly green.

WHAT THIS CANNOT SEE, AND SAYS SO ON EVERY RUN
==============================================

**`exposed` is an upper bound and is printed as one.** A module that names an absence backs rows,
and `claim_audit.module_rows()` gives them; whether the absent call is on any particular row's
path is `mechanism_reach`'s question and not this one. #150 measured that a per-class name scan
is an upper bound and this is the same scan one layer out. The number is still worth a pin,
because **31 of the 47 rows a named-absence module backs are declared in neither
`MECHANISM_GAPS` nor `OPEN_SAMPLES_GAPS`** -- and if a gap entry ever lands for one, that is
progress a ratchet should notice rather than absorb. The 29 modules that name an absence and
back **no** row are counted separately and gated on nothing: a class reached only through
another class is `mechanism_reach`'s subject, and pretending this scan can price it would be
the over-count #195 warned the cheap query would produce.

**Whether the arm sentence is true is a reading and stays one.** #166 ruled that the citation
derives and the verdict does not. It holds here: the rider-phrase census over the live tree is
`rather than` 22, `which` 18, `has no` 11 -- a vocabulary too loose to gate on, and gating on it
would convert a real question into a grep for the word *because*. What derives is that the site
exists, where it sits, what it names, and whether what it names is still absent.
"""
from __future__ import annotations

import argparse
import ast
import collections
import dataclasses
import functools
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

#: Both markers are spelled in halves, `claim_audit._DEFER`'s idiom and `redaction_sweep`'s
#: rule: this file is inside no corpus of its own today, and it must not become its own hit if
#: somebody widens `tracked()` tomorrow. Excluding a file from a sweep is the one exemption
#: `redaction_sweep` forbids, so the property wanted is that the file CANNOT be its own hit.
BLOCK_MARKER = "NOT " + "TRANSCRIBED"

#: The inline form. A module writes it mid-sentence rather than as a heading, and it is the
#: form #167's own case wore.
INLINE_MARKER = "named " + "absence"

#: The corpus. `src/pyfiji` and not the whole tree, and this is a domain rather than an
#: exemption: the marker is a transcription convention, `ij1/__init__.py` defines it, and the
#: measured distribution is 38 block markers over 29 files **all of them under `ij1/`** with
#: zero in `tools/` and zero in `tests/`. `DOMAIN` pins that, so prose migrating out of the
#: transcription tree is visible rather than silently uncounted.
CORPUS = "src/pyfiji"

#: Where the block marker is allowed to live. A hit outside this is not a violation, it is news:
#: either the convention has spread or a document has started quoting it as prose.
DOMAIN = "src/pyfiji/ij1/"

#: A camel-case Java call inside a code span, with the argument list this tool needs for the
#: `arity` gate. The receiver group is optional and discarded -- `ip.resetBinaryThreshold()` and
#: `resetBinaryThreshold()` are the same claim.
NAMED_CALL = re.compile(
    r"`(?:[A-Za-z_][A-Za-z0-9_]*\.)?"
    r"([a-z][A-Za-z0-9]*[A-Z][A-Za-z0-9]*)"
    r"\(([^`)]*)\)")

#: A line that opens a list item, in the two markers this tree writes. Used to bound a block
#: marker's items; the indent is captured so a continuation line is folded into its own item.
ITEM_OPEN = re.compile(r"^(\s*)(?:[*-]|\d+\.)\s+")

#: A section underline. Only **14** of the 38 block-marker lines carry one; `_is_heading` reads
#: a trailing colon with a list under it as the same thing and takes the count to 21, leaving 17
#: markers that govern nothing and are one site each. The block form has to be recognised rather
#: than assumed, and recognising only the underline is what left `color_processor.py:30`'s four
#: bullets outside every site.
UNDERLINE = re.compile(r"^\s*[=~^-]{3,}\s*$")

#: The **bolded lead** of a list item, which this tree writes as `* **<the thing>**` and which
#: is the item's subject. Everything after it is the reason, and the reason routinely names
#: calls the item is not about: `plugin_filter_runner.py:138`'s subject is *"Escape polling"*
#: and its body says in as many words that the reads *"are transcribed"*.
ITEM_LEAD = re.compile(r"^\s*(?:[*-]|\d+\.)\s+\*\*(.+?)\*\*", re.S)

#: A struck correction. `claim_audit.CORRECTED` reads the same two marks for the same reason:
#: this tree corrects a sentence by striking it and naming the ticket, so the old wording stays
#: readable and stops being a claim. A sweep that cannot see the strike reports every correction
#: as the defect it corrects -- which this tool did, on the first sentence #195 itself rewrote.
STRIKE = re.compile(r"~~(.+?)~~", re.S)

#: A ticket number, which a strike must carry to be a correction rather than a deletion. Same
#: bound as `claim_audit.CORRECTED`'s `#\d{1,4}`.
TICKET = re.compile(r"#\d{1,4}")

#: The naive window `bounded` exists to replace: a site's own line and the three under it. It
#: has no other job -- nothing downstream reads it -- and it is pinned here rather than left as
#: a literal so that what the gate is measured against is a stated quantity.
WINDOW = 4

#: A floor rather than a target, `prose_pins.CHECKABLE_FLOOR`'s shape and for its reason: a
#: pattern that silently stops matching leaves every other clause green. #195 derived **146
#: sites over 41 files** at `009664c` -- 103 block sites and 43 inline -- and the floor is set
#: above the LARGER of the two parts (103) on purpose: either marker failing alone leaves the
#: other's count below it, so the clause fires on losing half the population rather than only on
#: losing nearly all of it. **Not** pinned to 146, which would go red on every docstring added.
#:
#: **145 with [#288](https://github.com/aseeber/PyFiji/issues/288)**, and the move is forced
#: rather than chosen: that ticket's module carries eleven block sites, `block` went 116 -> 127,
#: and the invariant above -- *above the larger of the two parts* -- is asserted by
#: `tests/test_silent_arms.py::test_the_population_floor_sits_above_either_marker_alone`, which
#: is what went red. So this number is not a ratchet somebody tightens; it is a derived bound
#: that a growing corpus pushes up, and the test is the derivation. Set above 127 with the same
#: headroom the original had over 103 -- about a sixth -- so an ordinary ticket's docstrings do
#: not move it again.
#: **168 with [#326](https://github.com/aseeber/PyFiji/issues/326)**, forced the same way: that
#: ticket's `window_organizer.py`, with its edits to `hotkeys.py`, `window_manager.py`,
#: `image_plus.py` and `ui/command_finder.py`, took `block` 141 -> 144 and `inline` 47 -> 50,
#: and 144 is one short of 145, so the next docstring anywhere would have moved it. Set above
#: 144 with the same headroom -- about a sixth -- for the same reason. The branch first derived
#: 145 block sites and went red on this clause in the merge gate; the 145th was an item in that
#: module's block describing an arm that IS transcribed and read live, `titlebarHeight`'s Mac
#: test, which was never an absence and now lives only in the function's own docstring.
#: **209 with [#321](https://github.com/aseeber/PyFiji/issues/321)**, forced a third time and by
#: the largest jump this bound has taken: seven new modules, `block` 144 -> 179 and `inline`
#: 50 -> 63, so 179 cleared the old floor by eleven. Set above 179 with the same headroom --
#: about a sixth -- for the third time, and the reason is worth keeping now that it has happened
#: three times: **this number tracks the corpus and not the defect rate**, so a ticket that adds
#: modules moves it and a ticket that adds findings does not. What the clause is for is the
#: *loss* of half the corpus, which no ticket has ever caused.
#: **250 with [#335](https://github.com/aseeber/PyFiji/issues/335)**, forced a fourth time and
#: by a larger jump than #321's: six new modules, `block` 179 -> 215 and `inline` 63 -> 70, so
#: 215 cleared the old floor by six. Set above 215 with the same headroom -- about a sixth --
#: for the fourth time. The previous entry's reading is what this one confirms rather than
#: extends: 36 block sites arrived from six modules and **not one** of them is a finding, which
#: is the third paragraph's sentence measured again -- *this number tracks the corpus and not
#: the defect rate*. The one thing #335 adds is the ratio between the two markers across the
#: five readings this comment records: `block` over `inline` has gone 103/43, 127/47, 144/50,
#: 179/63 and now 215/70 — from about two and a half to about three, drifting one way and
#: never below. So a clause set above the larger part is set above roughly three quarters of
#: the corpus, and the *half*-loss it is written for is comfortably inside its reach.
#: **300 with [#320](https://github.com/aseeber/PyFiji/issues/320)**, forced a fifth time, and
#: by the narrowest margin of the five: `block` 215 -> 257 and `inline` 70 -> 73 over the
#: eleven landings since #335, of which **eight block sites are this ticket's three modules**.
#: Take those eight away and `block` is 249 — *one short* of the old floor, so the corpus had
#: been a single marker item from forcing this bound before the ticket that forced it arrived,
#: which is the third paragraph's sentence again: this number tracks the corpus and not the
#: defect rate, and nothing in those eight is a finding. Set above 257 with the same headroom
#: — about a sixth — for the fifth time. The `block`-over-`inline` ratio across the six
#: readings this comment records is 103/43, 127/47, 144/50, 179/63, 215/70 and now 257/73 —
#: about 2.4 rising to about 3.5, drifting one way and never back, so a clause set above the
#: larger part now sits above more than three quarters of the corpus.
#: **350 with [#330](https://github.com/aseeber/PyFiji/issues/330)**, forced a sixth time and
#: by the *smallest* contribution the forcing ticket has ever made: `block` 257 -> 302 and
#: `inline` 73 -> 87 over the landings since #320, of which **four block sites and two inline
#: ones are this ticket's two modules**. Take those six away and `block` is 298 — *two* short
#: of the old floor, which is #320's own entry happening again one notch tighter: that ticket
#: found the corpus one marker item from forcing the bound, and this one finds it two. Twice
#: running the ticket that trips this clause is not the ticket that filled the corpus, which
#: is the third paragraph's sentence with a mechanism attached: **the bound is forced by
#: whoever arrives after the drift, not by whoever caused it.** Set above 302 with the same
#: headroom — about a sixth — for the sixth time, and nothing in the six new sites is a
#: finding. The `block`-over-`inline` ratio across the seven readings this comment records is
#: 103/43, 127/47, 144/50, 179/63, 215/70, 257/73 and now 302/87 — 2.40, 2.70, 2.88, 2.84,
#: 3.07, 3.52 and now **3.47**, the first reading that did not rise. #335's entry called the
#: drift *"one way and never below"* and #320's repeated it; it has stopped, and the honest
#: reading is that fourteen new inline markers over these landings is what stopped it rather
#: than anything about the corpus changing character. The clause is unaffected either way: set
#: above the larger part, it still sits above three quarters of the corpus.
#: **412 with [#510](https://github.com/aseeber/PyFiji/issues/510)**, forced a seventh time —
#: and the first time the forcing ticket is also the one that caused the overflow, which is
#: what the two entries above said had *not* happened twice running. `block` 302 -> 353 and
#: `inline` 87 -> 120 over the landings since #330, of which **fifteen block sites are this
#: ticket's three new modules** (`file_opener` 7, `image_reader` 5, `import_dialog` 3). Take
#: those fifteen away and `block` is 338 — **twelve under** the old floor, where #320 found
#: the corpus one marker item short of forcing the bound and #330 found it two. So the
#: mechanism those entries named — *the bound is forced by whoever arrives after the drift,
#: not by whoever caused it* — is refuted here by its own instrument on the third try, and the
#: honest reading is narrower than either version: a ticket that adds three whole modules of
#: transcription is large enough to force this bound by itself, and the two before it were
#: not. Nothing in the fifteen is a finding.
#:
#: Set above 353 with the same headroom — about a sixth — for the seventh time. The
#: `block`-over-`inline` ratio across the eight readings this comment records is 103/43,
#: 127/47, 144/50, 179/63, 215/70, 257/73, 302/87 and now 353/120 — 2.40, 2.70, 2.88, 2.84,
#: 3.07, 3.52, 3.47 and now **2.94**, the second reading that did not rise and the first that
#: fell by more than a rounding. #330's entry guessed that fourteen new inline markers were
#: what stopped the climb; thirty-three more have now taken the ratio back below its #320
#: reading, so the drift it called *"one way and never back"* has gone the other way twice
#: and the clause is unaffected either way: set above the larger part, it still sits above
#: three quarters of the corpus.
#:
#: Set above 413 with the same headroom — about a sixth — for the eighth time, at
#: [#606](https://github.com/aseeber/PyFiji/issues/606). The ratio across the nine readings
#: is 103/43, 127/47, 144/50, 179/63, 215/70, 257/73, 302/87, 353/120 and now **413/152** —
#: 2.40, 2.70, 2.88, 2.84, 3.07, 3.52, 3.47, 2.94 and now **2.72**, a second consecutive
#: fall and the lowest reading since #320. Two files arrived with a block marker each and
#: eleven items between them, which is the ordinary way this number moves; what is not
#: ordinary is that the fall is now a trend rather than the reversal #330's entry was
#: hedging about. The clause is unaffected either way: set above the larger part, it still
#: sits above three quarters of the corpus.
POPULATION_FLOOR = 482

#: Rows whose module names an absence and which no gap table declares. An UPPER BOUND, and
#: printed as one -- see the docstring. 39 of the 55 rows a named-absence module backs; the
#: other 16 are declared. Pinned because the interesting event is it FALLING: a row leaving
#: this set means somebody wrote the gap down, and that is the only way the blind spot #167
#: found gets smaller.
#:
#: **31 -> 39 with [#295](https://github.com/aseeber/PyFiji/issues/295), and all eight are one
#: module's.** `ij1/zoom.py` names four absences -- `waitUntilActivated`, `Recorder.recordCall`,
#: the `PlotCanvas` fork and two `IJ.wait(100)`s -- and registers eight rows, none of which has
#: a `MENU_GAPS` entry because none of them needs one: **every one of the eight runs.** So this
#: is the upper bound being loose rather than a blind spot widening, and it is the first arrival
#: that shows the two apart. All four absences are *arm-level* (a call inside a method), not
#: row-level, which is exactly the distance `exposure`'s docstring says it cannot see and
#: `mechanism_reach` can. A rise is not automatically progress-in-reverse; read which module it
#: came from before treating it as one.
#:
#: **39 -> 42 with [#290](https://github.com/aseeber/PyFiji/issues/290)**, and it is the same
#: shape a second time, from a module that arrived with gaps rather than without them.
#: `ij1/gel_analyzer.py` names three absences -- `invertedLut` (a field ij1 writes and never
#: reads), `IJ.register` (garbage-collection pinning, which has no Python meaning) and
#: `ImagePlus.draw` -- and registers **seven** rows: four are declared in `MENU_GAPS` and land
#: in the other column, and the three that run land here. So the population went 55 -> 62 and
#: the exposure 39 -> 42, which is the arithmetic #295 predicted: only a *built* row can be
#: exposed, because a declared one is declared. Two arrivals now, one with every row built and
#: one with a majority declared, and the upper bound rose in both.
#:
#: **42 -> 47 with [#304](https://github.com/aseeber/PyFiji/issues/304)**, a third arrival and
#: the arithmetic again: `ij1/clipboard.py` names five absences — `ImagePlus.flatten`, the text
#: editor `showSystemClipboard`'s text arm wants, `ij.plugin.filter.Filler`, `ImagePlus.paste`
#: and `Recorder.recordCall` — and registers **six** rows, of which one (`Paste`) is declared in
#: `MENU_GAPS` and lands in the other column. Five built, five exposed.
#:
#: Worth saying about this one rather than only counting it: **two of those five absences sit on
#: an arm of a row that is otherwise built**, which is precisely the shape this bound exists to
#: keep visible. `System Clipboard` runs for an image clipboard and refuses for a text one;
#: `Internal Clipboard` runs for a rectangular selection and refuses for a round one. Neither is
#: a silent arm — both raise, both name what is missing — and the count is an upper bound
#: because nothing here reads whether the arm named is the arm a click takes.
#:
#: **47 -> 52 with [#288](https://github.com/aseeber/PyFiji/issues/288), and the five are the
#: five that RAN.** `ij1/overlay_commands.py` backs thirteen labels and names six absences;
#: eight of the thirteen are `MENU_GAPS` entries and so are *declared*, which is what this
#: pin subtracts. So a class that refused eight of its thirteen rows moved this number by the
#: other five, and reading the delta as *"five new blind rows"* is right — reading it as *"the
#: eight are covered"* would be the mistake the pin exists to prevent, because they are
#: covered by a different instrument (`command_survey --pane mechanism`) and not by silence.
#:
#: One of the six absences is the shape #195's own defect had and the inverse of it:
#: `RoiManager.getInstance()` is named three times over — in `hide`, in `show` and in
#: `ImagePlus.toggleOverlay` — and every one of the three arms *runs*, because a null manager
#: is the state ij1 is in with the window closed. `add_selection`'s composite gate is the one
#: absence in that module that raises instead, and it raises on the one ROI shape where the
#: missing state decides the outcome. Both are in the docstrings; neither is countable here.
#:
#: **52 -> 54 with [#327](https://github.com/aseeber/PyFiji/issues/327), and the arithmetic
#: holds a fifth time**: `ij1/analyzer.py` backs five rows and names eleven absences; three of
#: the five are `MENU_GAPS` entries — two labels, one of them at two paths — so the two that
#: run are the two that arrive here. `Summarize` and `Clear Results`.
#:
#: Worth the line, because it is the cleanest case this pin has had: **both exposed rows
#: complete, and every absence named beside them is on an arm neither of them takes.** The
#: save prompt inside `resetCounter` is unreachable because two of its six conjuncts are false
#: for want of a `TextPanel` and an `ImageJ` instance; `rt.show`'s window half is reached and
#: does nothing; the other nine sit in the two refusing arms. So the upper bound is doing
#: exactly what its docstring says — counting rows that *could* be silent, on a module where
#: the reading says neither is — and `docs/wayfinder/analyzer-arms.md` §3 is that reading.
#: **54 -> 57 with [#324](https://github.com/aseeber/PyFiji/issues/324), and the arithmetic
#: holds a sixth time**: `ij1/fft.py` backs five rows and names four absences; two of the five
#: are `MENU_GAPS` entries, so the three that run are the three that arrive here.
#: `Inverse FFT`, `Redisplay Power Spectrum` and `Swap Quadrants`.
#:
#: Worth the line, because the three sit at three different distances from the absences named
#: beside them and this pin cannot tell them apart. `Swap Quadrants` names none on its own arm
#: at all — the only place its module mentions the transform engine is a paragraph explaining
#: an ij1 line that is *omitted*, `swapQuadrants(ImageStack)`'s dead `new FHT(new
#: FloatProcessor(1, 1))`. `Inverse FFT` names two, on the two special-case branches its
#: measured arm runs past. `Redisplay Power Spectrum` names one **in prose with no raise
#: behind it**, because `setProperty("FHT", ..)` has one writer in the whole of ij1 and it is
#: inside this class's own refusal, so the arm is provably unreachable rather than merely
#: unreached — and a `NotTranscribed` there would be `CONTEXT.md`'s twelfth caution exactly.
#: So the upper bound counts three rows as possibly silent where the reading says one of them
#: has nothing to be silent about; `docs/wayfinder/fft-rows.md` §5 is that reading.
#:
#: **57 -> 61 with [#326](https://github.com/aseeber/PyFiji/issues/326), and the arithmetic
#: holds a seventh time**: `ij1/window_organizer.py` backs four rows -- `Show All`, `Cascade`,
#: `Tile` and `Main Window [enter]` -- names three absences, and all four rows run, so all four
#: arrive here. Each absence is on an arm none of the four takes: `setIJMenuBar` is a field
#: written by two arms and read by nothing on this platform's live path, the unfrozen-plot
#: guard needs a `PlotWindow` no caller can hand it, and `getImagePlus`'s only use is the
#: first. `docs/wayfinder/organizer-rows.md` is that reading. This pin moved in the merge gate
#: rather than in the ticket: the branch shipped with it at 54 and the gate refused it.
#:
#: **61 -> 65 with [#351](https://github.com/aseeber/PyFiji/issues/351), and the arithmetic holds
#: an eighth time**: `ij1/edm.py` backs four rows, names two absences, declares no `MENU_GAPS`,
#: and all four rows run -- `Distance Map`, `Ultimate Points`, `Watershed` and `Voronoi`.
#:
#: Worth the line, because this is the first module on this list whose two absences are both on
#: arms **no input can reach**, and for two different reasons. `Thread.isInterrupted` is
#: `_thread_interrupted`, a function that returns `False` because nothing in PyFiji interrupts a
#: thread, so the arm behind it is unreachable by construction and a test drives it by
#: monkeypatching the test itself. `byteFromFloat` is unreachable in **ij1**: it has no caller in
#: the pinned tree, which is why it is absent here rather than raising. So the exposure this pin
#: counts for these four rows is four rows against zero reachable silence, and it still counts
#: four -- which is the upper bound behaving exactly as its docstring says, an eighth time.
#:
#: What a reader should take from eight consecutive entries all saying *"and every absence is on
#: an arm the rows do not take"* is not that the pin is useless. It is that the pin is measuring
#: **module-level** exposure and the readings are all **row-level**: one module docstring naming
#: one unreachable arm exposes every row that module backs. A pin that rose only when a *reached*
#: arm was named would need the reachability argument this tool's own NOTE says it does not make.
#: **65 -> 66 with [#353](https://github.com/aseeber/PyFiji/issues/353)**, and it is the ninth
#: consecutive entry, so the reading above is due a correction rather than a ninth repetition.
#: `ij1/binner.py` backs one row, names two absences and declares no `MENU_GAPS`, so the row
#: joins the bound — but this time the two absences are on arms the code **raises** on rather
#: than on arms it silently takes: an inverting palette and a multi-channel hyperstack each end
#: in a `NotTranscribed` that names its missing method. That is the *declared* half of what this
#: pin cannot see, and it is why the count rising by one here says nothing worse about the row
#: than that the module has a docstring section. What would deserve the alarm is an absence with
#: no raise behind it, which is the distinction the tool's own NOTE says it does not draw.
#:
#: **66 -> 67 with [#321](https://github.com/aseeber/PyFiji/issues/321)**, and the module is
#: **`ij1/command_finder.py`** rather than any of that ticket's seven new ones: those seven all
#: declare `MENU_GAPS`, so their rows are in `MECHANISM_GAPS` and this pin does not see them.
#: What it sees is the eighth row, `Plugins ▸ Utilities ▸ Find Commands...`, which **runs** —
#: on a module that has named four absences since [#15](https://github.com/aseeber/PyFiji/issues/15)
#: and had no row to expose until now.
#:
#: The four are `Apply LUTs`, `Close window after running command`, the Source/Help/Commands
#: buttons and `JTable`'s keyboard scrolling, and every one of them is a **widget of the
#: window** rather than an arm of the row: the row's whole recorded observable is that the
#: window appears (`command-effects.tsv:390`, `wins=Results|Command Finder`), and a checkbox
#: nobody clicked is not an arm anything took. So this is a tenth consecutive entry of the
#: same shape, and the sharper version of it — the exposure is not a docstring naming an
#: unreachable arm, it is a docstring naming widgets the surface does not have, which no
#: row-level reachability argument can even be asked about.
#:
#: **67 -> 68 with [#358](https://github.com/aseeber/PyFiji/issues/358)**, and it is the
#: ninth consecutive entry with the same account: `ij1/contrast_enhancer.py` backs one row
#: and names one absence, and the absence is `equalize(imp)`'s 32-bit arm — a pixel type
#: `Process ▸ Enhance Contrast...` reaches only when *Equalize histogram* is ticked on a
#: 32-bit image, which is one of eight dialog states on one of four types. The row runs on
#: everything else, and the module declares no `MENU_GAPS` because pricing the whole row at
#: a message box would have been a lie about it (that class's docstring argues it).
#:
#: So the pin rises by one for a row that works, which is what the paragraph above predicts
#: a module-level pin will do. What this entry adds is that the alternative was **available
#: and rejected on the merits**: `MENU_GAPS` would have kept this pin at 65 and put the row
#: in the mechanism queue instead, where it would have read as unbuilt for a dialog it needs
#: on a quarter of its inputs. A rise here is the price of not lying in the other index.
#:
#: **68 -> 82 with [#372](https://github.com/aseeber/PyFiji/issues/372)**, a rise of
#: fourteen — the largest this pin has taken, and every one of the fourteen rows **runs**.
#: `ij1/lut_loader.py` names one absence (`openTextLut`, which needs `ij.plugin.TextReader`)
#: and declares no `MENU_GAPS`, so all fourteen of its rows join the count at once. That is
#: the module-level unit doing exactly what the paragraph above says it does, at a size that
#: makes the point unarguable: **one docstring sentence, fourteen exposed rows**, and the
#: sentence is about a file-length band no menu row's measured cell is in.
#:
#: The reachability argument is the sharpest of the eleven entries here, because it is
#: arithmetic rather than a reading. `openTextLut` is reached only for a file **over 768
#: bytes whose first four bytes are not `ICOL`** (`LutLoader.java:347-348`); the fourteenth
#: row's committed cell is a 224-byte TIFF, and the other thirteen rows never open a file at
#: all. So thirteen of the fourteen newly exposed rows cannot reach the absence that module
#: names *by construction*, and the fourteenth reaches it only for an input the reference
#: does not have. `docs/wayfinder/lut-loader-rows.md` §4 is the partition.
#:
#: This is the entry to read if the pin is ever proposed as a row-level count: at 82 it is
#: 14 rows away from a defect and the tool's own NOTE already says so — *"an upper bound"*.
#:
#: **And writing this entry tripped the sweep on its own source.** The first draft spelled
#: `INLINE_MARKER` literally, three times, and
#: `test_neither_marker_is_spelled_in_this_file_or_in_the_tools_source` caught it — which is
#: `tools/redaction_sweep.py`'s rule arriving here: a tool that greps the tree for a phrase
#: cannot write that phrase in its own explanation. The hyphenated spelling this file already
#: used everywhere else is what it is for.
#:
#: **82 -> 84 with [#377](https://github.com/aseeber/PyFiji/issues/377)**, and the module's
#: block splits rather than pointing one way: `ij1/resizer.py` names four arms, **one of
#: which raises** -- the `ShapeRoi.and` intersection at `Resizer.java:48-64` -- and three of
#: which do not.
#:
#: The three that do not are what #167's caution is about, and each one says which arm the
#: code takes instead: `Scaler.record`'s recorder call returns without a Recorder, the two
#: repaints belong to `ui/`, and the listener trio's job -- keeping the width and height
#: fields in the constrained ratio while the user types -- is done anyway at
#: `Resizer.java:138-143`, after the dialog closes, whatever the field said. So the arm named
#: is *not* the arm taken in all three cases, which is the property this tool checks the
#: subject of and cannot check the verdict of.
#:
#: **And one entry of that block was a false claim until `claim_audit` refused it.** The
#: draft named ij1's image constructor and four methods around it as absences behind
#: `zScale`; all five were already transcribed, and the sentence is now an account of the
#: correction rather than a claim. This pin counted the two rows either way -- a
#: module-level bound cannot see which of its module's sentences is true, which is the
#: sharpest illustration this list has of what the NOTE means by *an upper bound*.
#:
#: **84 -> 85 with [#331](https://github.com/aseeber/PyFiji/issues/331)**, which built three
#: rows and exposed **one**: `Text Image... `, on `ij1/text_reader.py`. Seven modules landed
#: in that ticket and six of them are invisible here — the four gap modules are in
#: `MECHANISM_GAPS`, and `ij1/xy_reader.py` and `ij1/list_virtual_stack.py` name every one of
#: their absences *inside a raise* rather than in a docstring, so this tool's subject test
#: never sees them. That is the pin behaving: a module whose absences are all reachable
#: refusals is not a blind spot.
#:
#: **This entry's first draft was refused by this tool, on a fourth kind of stale.** It
#: listed `IJ.showProgress` among `text_reader`'s not-transcribed calls, and the module calls
#: `show_progress` live at four sites — the absence there is the *bar*, which
#: `ij1/progress_bar.py` already declares. So the sentence named a subject that is present
#: and the `stale` gate said so on the same run that raised this count, which is the pair
#: this tool is for: the count says a module could hide a defect and the gate says whether
#: one of its sentences already is one.
#: **85 -> 87 with [#388](https://github.com/aseeber/PyFiji/issues/388)**, which built two
#: rows and exposed **both** — `Add Slice` and `Delete Slice`, on `ij1/stack_editor.py`. The
#: class's third row is in `MECHANISM_GAPS` and so is invisible here, which is the same
#: arithmetic #331's entry describes from the other side: there six of seven modules were
#: invisible and one row was exposed, here one row of three is invisible and two are exposed.
#:
#: **What the module's four declared gaps actually are is the reading.** Three of them —
#: `convertImagesToStack`, the two repaints, and `ImagePlus.setIJMenuBar` — sit on code that
#: either has no row on this class or is reached only by the row that refuses, so a defect
#: hiding behind them could not reach `Add Slice` or `Delete Slice` at all. The fourth is
#: `convertStackToImages` itself, and it *is* a reachable refusal. So this pin's +2 is, on a
#: reading, entirely upper bound — and the pin still rises, because a module-level bound
#: cannot see which of its module's sentences is on a route, which is what #377's entry above
#: says in as many words.
#: **87 -> 90 with [#335](https://github.com/aseeber/PyFiji/issues/335)**, which built three
#: rows and exposed **all three** — `Split Channels`, `Arrange Channels...` and
#: `Stack to RGB`, on `ij1/channel_splitter.py`, `ij1/channel_arranger.py` and
#: `ij1/rgb_stack_converter.py`. Six modules landed and the other three are invisible for
#: #331's reason: `channels`, `color_picker` and `lut_viewer` are all in `MECHANISM_GAPS`.
#:
#: **One module per exposed row, which this list has not had before** — #331 exposed one row
#: out of seven modules and #388 two rows out of one — and it is the *submenu* unit showing
#: up here the way it shows up in `port_barrier.MODULES`: six rows over six classes means
#: every built row gets a file of its own, so every built row's module is its own bound.
#:
#: **What the three modules' declared gaps are is the reading, and it is #388's again.**
#: `channel_splitter` names `HyperStackReducer` (a reachable refusal), `setIJMenuBar`, two
#: `IJ.isMacOSX()` waits and two calls below its own refusal; `channel_arranger` names the
#: dialog panel (a reachable refusal) and four things under it; `rgb_stack_converter` names
#: the blend (a reachable refusal) and five below it. So in all three the non-refusing
#: entries sit on code the *measured* row cannot reach — every one of those rows stops at a
#: type guard in its first four statements — and the +3 is, on a reading, entirely upper
#: bound. The pin rises anyway, because a module-level bound cannot see which of its
#: module's sentences is on a route.
#: **90 -> 92 with [#370](https://github.com/aseeber/PyFiji/issues/370)**, which built two
#: rows and exposed **both** — `Hyperstack...` and `New Hyperstack...`, on the one module
#: `ij1/hyper_stack_maker.py`. So it is #388's arithmetic without the invisible third: one
#: module, two rows, nothing in `MECHANISM_GAPS`, because neither row refuses.
#:
#: **What the module's declared absence is, is a single one, and it is a reachable refusal.**
#: `label_hyperstack` is the only *not transcribed* subject the module names, and a click
#: that ticks `Label images` reaches it and raises. So both of this pin's new rows sit on a
#: module whose one sentence is not a blind spot at all — the bound is entirely upper here,
#: as it was for #388's two and #335's three, and it rises for the same reason all three
#: times: a module-level bound cannot see which of its module's sentences is on a route.
#:
#: **Three consecutive entries have now said "entirely upper bound, on a reading", and that
#: is worth noticing rather than repeating.** What the three have in common is that the
#: ticket's rows are *measured stopping* somewhere the module's absences are not — at a type
#: guard (#335), at a window boundary (#388), or before a checkbox (this one). The pin would
#: start meaning something different for a ticket whose built row is measured going *past* one
#: of the absences its module declares, and none of those three is.
#:
#: (Phrased that way round deliberately: `INLINE_MARKER` above is what this tool greps for, and
#: `tests/test_silent_arms.py` requires that this file cannot be its own hit. A ledger entry
#: that quoted the marker would put a fixture in the corpus — `prose_pins`' and
#: `range_citations`' defect, one file further in. It cost this entry one draft.)
#: **92 -> 94 with [#314](https://github.com/aseeber/PyFiji/issues/314)**, which built three
#: rows over three modules and exposed **two** of them. `Specify...` and `Straighten...` join;
#: `Scale... ` does not, because `ij1/roi_scaler.py` names its absences in `NotTranscribed`
#: sentences and carries none of the block marker at all. The ticket's fourth module,
#: `ij1/roi_enlarger.py`, carries the marker twice and contributes nothing either — its row is
#: in `MECHANISM_GAPS`, which is the whole of what `declared` subtracts.
#:
#: **So one ticket's four modules split three ways on this pin**, and the split is the useful
#: half: two exposed by prose, one exempt by prose *style*, one exempt by declaring a gap.
#: The middle case is the one to distrust — `roi_scaler` really
#: does name four absent `Roi` subclasses and a centroid, and this bound cannot see them
#: because of how the sentences are written rather than because of where they are.
#:
#: **And the fourth consecutive entry saying "entirely upper bound, on a reading" is *not*
#: what this one says.** The paragraph above predicted the pin would start meaning something
#: different for a ticket whose built row is measured going *past* one of its module's
#: absences, and `Straighten...` is that row: its cell is the type guard at `run:16-19`, and
#: `straightener.SPLINE_ABSENT` sits directly under it on the same path — a line selection
#: reaches it and this one does not. That is still an upper bound for *this* cell, and it is
#: a different kind of one from #335's, #388's and #370's: there the absence sat on an arm no
#: specimen can select, and here it sits on the row's own route one statement past where the
#: specimen stopped.
#: **94 -> 96 with [#391](https://github.com/aseeber/PyFiji/issues/391)**, which built two rows
#: in one module and exposed **both**: `ij1/stack_reverser.py` carries `BLOCK_MARKER` and
#: neither `Reverse` nor `Flip Z` is in `MECHANISM_GAPS`, so the whole of what the module
#: registers joins. One module, one absence, two rows -- the highest rows-per-site this pin has
#: taken in one ticket, because the class answers two menu paths at one argument.
#:
#: **And it is #335's, #388's and #370's kind of upper bound rather than #314's, sharpened.**
#: There the absence sat on an arm no *specimen* selects. Here it sits on an arm **no door in
#: the tree can build an image for**: `flipStack:38`'s `isComposite()` is reachable only with a
#: single-channel composite, because `run:16-18` turns away every hyperstack one method up, and
#: `stack_reverser.COMPOSITE_SETUP_ABSENT` derives over all eight `composite_image.wrap` call
#: sites that none of them produces one. So the two rows this pin counts as exposed are exposed
#: to a branch that cannot currently be entered -- which is the direction this bound is
#: supposed to err in, and the first entry able to say so from a table rather than from a
#: reading of the specimens.
#: **96 -> 99 with [#316](https://github.com/aseeber/PyFiji/issues/316)**, which built three
#: rows over three modules and exposed **all three** — `ij1/canvas_resizer.py`,
#: `ij1/color_thresholder.py` and `ij1/coordinates.py` each carry the block marker and each
#: registers one label that is not in `MECHANISM_GAPS`. The ticket's fourth module,
#: `ij1/line_width_adjuster.py`, carries the marker and contributes nothing, which is
#: #314's `roi_enlarger` exactly: a declared gap is the whole of what `declared` subtracts.
#:
#: **And this is the first entry where the bound is not an upper one on every row it counts.**
#: #335's, #388's, #370's and #391's absences sat on arms no specimen — or, for #391, no
#: image in the tree — can select; #314's sat one statement past where its specimen stopped.
#: `Color Threshold...` is none of those. Its module names `setup(ImagePlus)`, the four
#: colour spaces and the auto-threshold as absent, and the arm that reaches them is **every
#: RGB image**: a user with the row's own subject open walks into it first try. So for one of
#: these three rows the count is not a bound but the thing itself, and for the other two it
#: is a bound again — `Canvas Size...` names only `PlotWindow`'s frozen plot, which nothing
#: in the tree can be, and `Coordinates...` names a `Recorder` bracket `IJ.recording()`
#: keeps shut. One pin, three rows, three different distances from a user, and the number
#: cannot tell them apart. That is what this entry is for.
#:
#: **`stale` fired on the commit, once, and it was right.** `ij1/coordinates.py`'s
#: block-marker section carried a bullet saying `addHelp` *is* transcribed, and the module
#: calls `add_help()` live — which is this clause's sentence exactly. The bullet was true
#: and the section was the wrong place for it; it is now a heading of its own above the
#: list. A claim about what a module **has** cannot live under that marker, because the
#: marker is what makes it a claim about what it lacks.
#:
#: (Phrased without the marker for the reason the `#314` entry above gives, and it cost this
#: entry one draft too: the first version named the section by quoting its heading, which
#: `tests/test_silent_arms.py` reads as this file becoming its own fixture. Two entries in a
#: row have now walked into the same rule while writing *about* that rule.)
#: **99 -> 100 with [#317](https://github.com/aseeber/PyFiji/issues/317)**, and the one row is
#: `Hyperstack to Stack`. Its module carries the block marker — `ij.plugin.HyperStackConverter`
#: leaves four things out, of which `toHyperStack` and the virtual-stack pair are the large
#: ones — and it is the ticket's only label declared outside a gap table, because the other two
#: rows are `MECHANISM_GAPS` entries and `declared` subtracts those.
#:
#: **It is a bound, and the arm is a narrow one.** The absence a click on this row can reach is
#: `convert_hs_to_stack`'s `:311`, and reaching it needs a hyperstack that is **not** composite
#: and **is** on screen — so an ordinary composite takes the built arm and a windowless one
#: takes neither. That is nearer than #391's unreachable branch and further than #316's
#: `Color Threshold...`, which every RGB image walks into first try; the pin still cannot tell
#: the three apart, which is what the entry above it is for.
#:
#: **And this pin is the one that moved when the files were *staged*.** Both new modules were
#: untracked while every ratchet in this ticket ran green, and `git add` is what put them in
#: `git ls-files` and this count at 100. `tools/prose_pins.py` and `tools/range_citations.py`
#: each learned that the hard way about their own test files; this is the same lesson on a
#: third tool and from the other direction — not a fixture read as a claim, but a real module
#: invisible until it was staged. **Stage, then `--check`.**
#: **100 -> 102 with [#393](https://github.com/aseeber/PyFiji/issues/393)**, which built two
#: rows in one module and exposed **both**: `ij1/substack_maker.py` carries the block marker
#: and neither `Make Substack...` nor `Make Subset...` is in `MECHANISM_GAPS`. That is #391's
#: shape exactly — one module, two rows, one argument, because the class answers two menu
#: paths off two bare props entries.
#:
#: **It is the nearest thing to a user this pin has counted, and the module's own two arms
#: are at opposite ends of the range the entries above lay out.** The absence *named here* is
#: `ij.plugin.SubHyperstackMaker`, and `run:37`'s `isHyperStack() || isComposite()` is entered
#: by any hyperstack or any composite — reachable through `IJ.create_hyper_stack`, which is
#: #316's `Color Threshold...` distance rather than #391's unreachable branch, and sharper
#: than either: the row it stops is `Image ▸ Hyperstacks ▸ Make Subset...`, filed under the
#: submenu named for the images it turns away. The module's **other** refusal is nearer still
#: — every windowed click stops in `generic_dialog.layout` on `ij.gui.MultiLineLabel` — and
#: this pin cannot see it at all, because the raise is in another file. So for these two rows
#: the count is an **under**-statement of the exposure and every entry above it is an upper
#: bound on its own. One pin, two directions, and nothing in the number says which.
#: **102 -> 103 with [#320](https://github.com/aseeber/PyFiji/issues/320)**, and its one row
#: is `Plugins ▸ Macros ▸ Install...`. The ticket built three rows and only this one can move
#: the pin: the other two are `MECHANISM_GAPS` entries and `declared` subtracts those, which
#: is #317's and #393's sentence for the third time. What is different here is that the module
#: **gained** the marker with the row rather than having carried it already —
#: `ij1/macro_installer.py` had been in the tree since #65 with one caller at boot and no
#: block at all, because nothing it left out was on any row's path until its own row had a
#: door.
#:
#: **And this is the first entry where the exposure is the row's own dialog.** #316's
#: `Color Threshold...` was the nearest before — every RGB image walks into it — and this is
#: nearer in one way and further in another: the arm is `showDialog`'s bad-extension refusal,
#: which a user reaches by picking a file whose name ends in neither `.txt` nor `.ijm` from a
#: chooser this row opened *for macro files*. So the click that reaches it is a mistake rather
#: than a specimen, and no image can select it. One pin, and it still cannot say which.
#: **103 -> 104 with [#406](https://github.com/aseeber/PyFiji/issues/406)**, and its one row is
#: `Image ▸ Adjust ▸ Line Width... ` — the row that ticket turned green. Every entry above is
#: a row *arriving* in the tree and carrying its module's marker in with it; this one is a row
#: that was already here, sitting in `MECHANISM_GAPS` where `declared` subtracted it, and
#: **crossing into this count by ceasing to refuse**. So the pin rises on a ticket whose whole
#: subject is a row that now works, which is the sharpest statement of what this number is not:
#: it counts rows whose module names an absence and whose own door does not raise, and *a row
#: that starts working satisfies both halves.*
#:
#: The exposure is real and there are two of it, both named in `ij1/line_width_adjuster.py`.
#: The nearer is the **Spline fit checkbox**: `isSplineFit` and `itemStateChanged` both guard
#: on `roi instanceof PolygonRoi`, PyFiji has no such class, and every selection therefore
#: takes the arm that leaves the box clear — which is what ij1 does to a rectangle, so a user
#: sees ij1's own behaviour for a reason that is this port's. The further is `updateRoi`'s
#: second half, which `Roi.getPreviousRoi`'s image identity would reach and which ADR 0007 §6
#: makes unreachable. Neither raises, both are named, and that is exactly the population this
#: tool exists for — #150's hand sweep found `Find Maxima...` in the same state.
#:
#: **104 -> 113 with [#412](https://github.com/aseeber/PyFiji/issues/412)**, nine rows in one
#: move and the largest this pin has taken. `ij1/binary.py` backs all nine `Process ▸ Binary`
#: rows, names three absences, and declares no `MECHANISM_GAPS` at all — so every one of the
#: nine satisfies both halves at once, which is #406's entry above arriving nine times rather
#: than a new shape.
#:
#: **The three absences, and what each costs a click.** `ThresholdAdjuster.update()`
#: (`Binary.java:96`) fires when the *Black background* checkbox flips and is a repaint of a
#: window PyFiji does not have; the comparison that decides whether to fire it *is*
#: transcribed, so what is missing is the repaint and not the condition. The **preview
#: thread** is `plugin_filter_runner`'s standing absence and it is why `KEEP_PREVIEW` is
#: dormant — `Options...` builds its preview checkbox, its dialog listener and its *Do:*
#: choice on any genuinely binary image and nothing drives them. And
#: `ij.setup_dialog`'s *Process all N images?* raises by name, so the one arm of these nine
#: that a **stack** reaches is a refusal rather than an exposure; it is the arm three of
#: #145's rows already stop at.
#:
#: **The exposure is real for one of the three and this pin cannot say which**, which is the
#: caution every entry above repeats. Only the preview one is reachable by a click on an image
#: PyFiji can make: a user who opens `Binary Options` with a binary image in front sees a
#: checkbox that does nothing. The other two need a window that does not exist and a stack that
#: raises first.
#:
#: **113 -> 114 with [#352](https://github.com/aseeber/PyFiji/issues/352), and the one row is
#: `Process ▸ FFT ▸ FFT`** — a row that moved *out* of `MECHANISM_GAPS` and straight into
#: this pin, which is the one transition this tool exists to catch and the first time it has
#: been recorded. Its module named three absences and refused on the first of them, so the row
#: was a declared gap and invisible here; the transform landed, the row was built, and two of
#: the three absences are still named and still unreachable by the arm the row takes —
#: `GUI.showCompositeAdvisory` (a composite image only) and `ColorProcessor.getBrightness`
#: (an RGB one). Both now raise by name rather than being exposed, which is why this is +1 and
#: not +3: what the pin counts is the *row*, once.
#:
#: **Neither of the ticket's own two rows moves it.** `fft_math.py` names no absence at all —
#: `ij.plugin.FFTMath` is transcribed whole — and `fft_custom_filter.py`'s one absence is a
#: `NOT_TRANSCRIBED` sentence behind a `_refuse`, so its row raises rather than running on.
#: That is the shape this pin is supposed to reward and it is worth naming beside the +1.
#:
#: **114 -> 119 with [#426](https://github.com/aseeber/PyFiji/issues/426)**, five rows in one
#: move — `Edit ▸ Clear`, `Edit ▸ Clear Outside`, `Edit ▸ Fill`, `Edit ▸ Draw` and
#: `Analyze ▸ Label`. `ij1/filler.py` backs all five, names five absences of its own and
#: declares no `MECHANISM_GAPS` entry, so each row satisfies both halves at once. That is
#: #412's nine arriving five times rather than a new shape, and the rows belong here rather
#: than in a gap table for the reason #352 recorded from the other direction: a gap entry is
#: for a row that *refuses*, and these five **run**.
#:
#: **What is new is the answer to "which of the five absences is real", and it is `none`.**
#: Every entry above this one names the reachable member and says the pin cannot pick it out;
#: this is the first +N where no member is reachable by any PyFiji gesture at all, for three
#: separate reasons. `setup`'s rotated-text arm (`:207`) and `_clear`'s `TextRoi.clear`
#: (`:328`) need a **text selection**, and PyFiji has no `TextRoi` class — `ij1/text_roi.py`
#: is `update_bounds` and `split_lines` and no more, and `subtype` only ever says a *decoded*
#: selection was one. `_fill`'s `fillValueSet` arm (`:377`), `_label`'s two macro arms and
#: `_draw_particle_labels` (`:446`, `:468`) need a **macro interpreter**, which is the same
#: absence that makes `IJ.isMacro()` false and so makes `Analyze ▸ Label` a refusal in the
#: first place. And `_draw_label` (`:496`) is reached from `_draw` under `IJ.altKeyDown()`
#: and from those macro arms, and **no PyFiji gesture reaches either**.
#:
#: So all five are +1 to a pin whose own docstring calls it an upper bound, and here the bound
#: is loose by five. They are named raises rather than silent arms, which is what the pin is
#: blind to and why the number is the one to read rather than the verdict: a row counted here
#: is a row *worth looking at*, and these five were looked at. Seven of the ticket's nine new
#: refusals name one mechanism — `ImageProcessor.drawString` — so a tree with one rasteriser
#: retires most of this entry at once.
#:
#: **119 -> 120 with [#411](https://github.com/aseeber/PyFiji/issues/411)**, one row —
#: `Process ▸ Subtract Background...`. `ij1/background_subtracter.py` names three absences
#: and declares no `MECHANISM_GAPS` entry, so the row satisfies both halves and joins the
#: bound. Same shape as #426's five, one row at a time. (The marker this file counts is not
#: spelled anywhere in it, which is what `test_neither_marker_is_spelled_in_this_file_or_in
#: _the_tools_source` is for and what this entry's first draft got wrong — the plural of the
#: inline marker contains the marker.)
#:
#: **And this is the first +1 where the three absences the module names are all one *kind*,
#: which is a sharper answer than "which is reachable".** All three are threading and progress:
#: `Thread.currentThread().isInterrupted()` at six sites, the 100 ms sampling `rollBall`
#: reports through, and `IJ.showProgress`. PyFiji runs a filter on the calling thread, so
#: there is no thread to interrupt and the guards cannot be taken by any gesture; and
#: `show_progress` does not refuse at all — it **records** the fraction, and the `npasses`
#: group measures the arithmetic behind it, ij1's own off-by-one included. So one of the
#: three is not an absence in the sense this pin means and the other two are unreachable by
#: construction, which is the bound being loose by one row rather than by one absence.
#:
#: `ij1/java_color.py`, the ticket's other new module, moves this pin by nothing: it names
#: nothing absent and backs no row.
#:
#: **120 -> 121 with [#448](https://github.com/aseeber/PyFiji/issues/448)**, one row —
#: `Process ▸ Filters ▸ Unsharp Mask...`. `ij1/unsharp_mask.py` names three absences and
#: declares no `MECHANISM_GAPS` entry, so the row satisfies both halves. Same shape as #411's
#: directly above, and it is the **second consecutive** entry where the bound is loose for a
#: reason the pin cannot see — but it is loose differently, which is why the line is worth
#: writing.
#:
#: #411's three absences were all one *kind* and all unreachable by construction. These three
#: are three kinds and **not one of them can be reached by this row at all**: the two
#: `isInterrupted()` returns are inside `blurGaussian` and belong to a preview thread this
#: port does not have; `IJ.register` protects two statics from a garbage collector that is not
#: the question here; and `ij.gui.ProgressBar` is named because `set_n_passes` forwards a
#: count to it — a forward this module **transcribes**, so the absence is one frame past the
#: end of anything the row does. So where #411's entry could say *unreachable because nothing
#: can interrupt*, this one says *unreachable because the module does the thing and only the
#: display is missing*, which is the loosest the bound has been on a single row and still a
#: row worth looking at. The module contains no `raise NotTranscribed` of any kind.
#:
#: **121 -> 122 with [#330](https://github.com/aseeber/PyFiji/issues/330)**, one row —
#: `Edit ▸ Paste Control...`. `ij1/paste_controller.py` names four absences and declares no
#: `MECHANISM_GAPS` entry, so the row satisfies both halves. **A third consecutive entry of
#: the same shape**, which is now the thing worth recording rather than the row: #411, #448
#: and this are three landings in a row where a module that refuses *nothing* joins an
#: exposure bound, because the bound's two halves are *names an absence* and *declares no
#: gap*, and a fully-transcribed class satisfies both.
#:
#: The four here are `Recorder.record`, `GUI.scale`, `Prefs`' location family and the instance
#: `Roi.getPasteMode`, and **only the last is a real gap in what this row does**: the first is
#: ruled out for the whole port by `ij1/generic_dialog.py`, the second is a no-op at
#: `Prefs.getGuiScale()==1` under ADR 0001, and the third is a family this class never uses —
#: it declares no `LOC_KEY`, so the absence is named to contrast with the row one menu away
#: that does. `Roi.getPasteMode` is the honest one and it is not reachable from here either:
#: it answers `NOT_PASTING` unless the selection holds a clipboard, and `Edit ▸ Paste` does
#: not run. So the bound is loose by one row for the third time running, and the reading to
#: carry forward is the one #448's entry started: **a row joining this bound is not evidence
#: of a gap, it is evidence that somebody wrote the absences down**, which is the behaviour
#: the tool exists to reward.
#:
#: **122 -> 123 with [#428](https://github.com/aseeber/PyFiji/issues/428)**, one row —
#: `Analyze ▸ Tools ▸ Fractal Box Count...`. `ij1/fractal_box_counter.py` names three absences
#: and declares no `MECHANISM_GAPS` entry, so the row satisfies both halves. **A fourth
#: consecutive entry of the same shape**, and the streak is now longer than the reading #330's
#: entry drew from three of them.
#:
#: **And this one breaks the reading, which is why it is worth a paragraph rather than a line.**
#: #411, #448 and #330 each joined the bound while refusing *nothing* — the module was
#: transcribed whole and every site it marked was unreachable. This module **does** raise:
#: `plot` stops at `ij.gui.Plot` (`:216-220`), which is a real gap in a real arm of a real row,
#: and a click on a binary 8-bit image reaches it. So the bound is not loose here in the way the
#: three before it were, and the honest statement of what it is measuring has to change: a row
#: joins this bound when its module *writes its absences down*, whether or not any of them stops
#: a click. Three of the four absences named here are unreachable (`IJ.register`,
#: `IJ.debugMode`'s guard, `rt.show`'s `TextPanel` half) and the fourth is the one that fires.
#:
#: **The row still belongs in no gap table**, and that is the decision rather than an oversight:
#: `command-effects.tsv:367` is `THREW` on both measured specimens and **neither reaches the
#: refusal** — pass a stops at `isBinary` and pass b at the runner's type check — so a
#: `MECHANISM_GAPS` entry would refuse the click at the door and make both cells unreachable.
#: A row can run its whole measured surface and still hold a raise four methods down.
#:
#: **123 -> 124 with [#414](https://github.com/aseeber/PyFiji/issues/414)**, one row —
#: `Process ▸ FFT ▸ Bandpass Filter...`. `ij1/fft_filter.py` names its absences and declares no
#: `MECHANISM_GAPS` entry, so the row satisfies both halves. **A fifth consecutive entry of the
#: same shape**, and the second in a row that joins while *also* raising — so #428's revised
#: statement, *a row joins this bound when its module writes its absences down, whether or not
#: any of them stops a click*, now has two instances rather than one and the three before it
#: are the exception.
#:
#: **What is new is which absence fires and on what.** #428's raise is a method four calls
#: below the click; this one is `filter:65` and `:137`, two statements of the row's own body,
#: and what decides whether they run is the **pixel type**: a 24-bit image reaches
#: `ColorProcessor.getBrightness` and the other three depths never do. So the bound's looseness
#: here is not a property of the call graph at all — the same click on the same menu item is
#: exposed or not depending on what is in front of it, which no static reading of this module
#: can answer and `command-effects.tsv:320` settles: both measured specimens are 8-bit and
#: 16-bit, both are `OK`, and neither reaches the raise.
#:
#: The module's other two sites are `ip.snapshot()` at `:135` and `:144` (ADR 0007 — `Plane`
#: has no snapshot field and the runner owns the one filters read) and `IJ.debugMode`'s log line
#: at `:161`, neither of which any click can reach. Three sites, two unreachable by
#: construction and one reachable only on a depth no cell measures.
#:
#: **And writing this entry tripped the rule at the top of this file on the first run.** The
#: paragraph above said `INLINE_MARKER`'s value in prose instead of its name, so
#: `tests/test_silent_arms.py` read the tool as one of its own hits — which is the #235 defect
#: this file's header warns about, arriving in the file that warns about it. Refer to both
#: markers by name here. Nowhere else in the tree has to.
#: **124 -> 125 with [#368](https://github.com/aseeber/PyFiji/issues/368)**, one row —
#: `Image ▸ Stacks ▸ Tools  ▸ Grouped Z Project...`. **A sixth consecutive entry of the same
#: shape, and the first whose module writes down no absence of its own.**
#: `ij1/grouped_z_projector.py` holds no `raise NotTranscribed` at all: all four of
#: `GroupedZProjector`'s methods are transcribed and both arms of `run`'s hyperstack test with
#: them. What joins the row to this bound is `ij1/z_projector.py`, one call down — the two
#: absences it can reach are `doHSRGBProjection` and `projectHyperStackRois`, named where ij1
#: makes the calls inside `do_hyper_stack_projection`.
#:
#: So the five entries before it each said *the module that backs the row names something*, and
#: this one says the bound does not require that: it requires an `INLINE_MARKER` sentence that
#: is **reachable**, and reachable spans modules. Writing that in the obvious words spelled the
#: marker literally and made this file its own hit on the first run — the #235 defect the entry
#: below already recorded walking into, arriving a second time in the same paragraph position.
#: #428's raise was four calls below the click and in the row's own
#: file; this one is one call below the click and in another file entirely. Both are exposure
#: by the same definition, which is what makes the bound an upper one.
#:
#: Neither absence can fire on this row's measured cell. `command-effects.tsv:198` is `OK` on
#: both specimens, 8-bit and 16-bit with no overlay, and the two raises need a 24-bit input or
#: an overlay — the same *"exposed or not depending on what is in front of it"* the entry above
#: recorded for a pixel type, arriving a second time for a pixel type **and** a selection.
#: **125 -> 126 with [#374](https://github.com/aseeber/PyFiji/issues/374)**, one row —
#: `Image ▸ Stacks ▸ Make Montage...`. **A seventh consecutive entry of the same shape, and the
#: entry above it read from the other side**: #368's module wrote down no absence of its own and
#: joined this bound through a call one module away; `ij1/montage_maker.py` writes down two of
#: its own and joins it without leaving the file. `drawLabel`'s is `ImageProcessor.drawString`
#: and `run`'s composite arm's is `ImagePlus.getImage`, and both are raised where ij1 makes the
#: call.
#:
#: Neither can fire on this row's measured cell, and the pair of reasons is new to this list.
#: `command-effects.tsv:184` is `OK` on both specimens with `label` unticked, and the label arm
#: needs a **checkbox** somebody ticked where every earlier entry's needed a *pixel type* or a
#: *selection* — `:15`'s shipped `false` and `:91`'s forced one are what keep it off the click.
#: The composite arm needs a `CompositeImage` in front, which is a property of the **window
#: list** and not of the image the row was handed. So the six entries above cover *what is in
#: the image*, and this one covers *what is in the dialog* and *what else is open*: three
#: different kinds of thing deciding one bound, which is the clearest statement this pin has
#: that it is an upper bound and not a count.
#: **126 -> 127 with [#376](https://github.com/aseeber/PyFiji/issues/376)**, one row —
#: `Image ▸ Stacks ▸ 3D Project...`. An eighth consecutive entry of the same shape, and the
#: first whose row joined this bound while the landing beside it did **not**:
#: [#386](https://github.com/aseeber/PyFiji/issues/386) built `ij.plugin.Slicer`, which names
#: three absences of its own, and `Reslice [/]...` is not in this set — every one of them sits
#: behind a guard this tool can see (`!IJ.isMacro()`, or a `getCanvas()==null` return two
#: statements above). `ij1/projector.py`'s two are not: `z_scale`'s raise and
#: `do_hyperstack_projections`' are reachable from `run` with nothing in between that this tool
#: reads as a gate.
#:
#: Neither can fire on this row's measured cell, and the pair of reasons is the one this list
#: has been collecting: `zScale:787`'s three-argument `IJ.run` needs the *Interpolate* checkbox
#: ticked **and** a 16- or 32-bit source, and `:220`'s `toHyperStack` needs a hyperstack with
#: more than one channel. So this row's exposure is decided by *what is in the dialog* and *what
#: is in the image* **at the same time** — two conditions per absence where every earlier entry
#: named one — which is the sharpest thing this pin has yet said about being an upper bound.
#: `docs/wayfinder/projector-reference.tsv` measures both arms and both directions: the 8-bit
#: interpolate case walks past the first raise and the single-channel hyperstack past the
#: second.
#: **127 -> 128 with [#429](https://github.com/aseeber/PyFiji/issues/429)**, one row —
#: `Analyze ▸ Tools ▸ Analyze Line Graph`. A ninth consecutive entry of the same shape, and the
#: first whose absence is reachable on **every** input rather than on a condition: every entry
#: above it named a pixel type, a checkbox, a selection or a window list that decides whether
#: the raise fires, and `ij1/line_graph_analyzer.py`'s single raise fires on any image with a
#: foreground pixel in it. So this one is not an upper bound at all — it is the exposure being
#: exactly what it says.
#:
#: **And it fires on this row's measured cell**, which no entry above it does.
#: `command-effects.tsv:368` is `OK` on both specimens with a plot window up, and PyFiji
#: raises on both. That is stated in `docs/wayfinder/line-graph-rows.md` §1a as the price of
#: the ticket's decision rather than left for this pin to be the only place it appears: the
#: alternative was a `MENU_GAPS` door, which does not reproduce those two cells either and
#: additionally puts 315 graded cells of tracing out of a click's reach.
#:
#: The one arm that is **not** exposed is the row's quiet ending: `:144-145` returns before the
#: plot is named when no foreground pixel is found, so an image with nothing in it finishes
#: normally. `empty` is that specimen and it reads `outcome=NONE` on both sides.
#: **128 -> 129 with [#357](https://github.com/aseeber/PyFiji/issues/357)**, one row —
#: `Image ▸ Color ▸ Make Composite`. A tenth consecutive entry of the same shape, and the
#: first whose absence is decided by **neither the image nor the dialog** but by whether the
#: image has a window at all. `ij1/composite_converter.py`'s two raises are the same
#: sentence (`NEXT_LOCATION_ABSENT`, `ij.gui.ImageWindow.setNextLocation`) at `:33` and
#: `:72-73`, each under ij1's own `loc != None` guard, and both are reachable from `run` with
#: nothing in between that this tool reads as a gate.
#:
#: **It cannot fire on this row's measured cell and it fires on every click in the
#: application**, which is the opposite way round from every entry above. Those name a pixel
#: type, a checkbox, a selection or a window list that has to be *arranged* for the raise to
#: happen; here the raise happens whenever the image is on screen and is skipped exactly
#: where a measurement can be taken — `command-effects.tsv:172` is `OK` on both specimens
#: because a driven Fiji's `getWindow()` answers non-null and `IJ.run` never reaches this
#: port, and `docs/wayfinder/composite-converter-reference.tsv` is `OK` on all 26 drives
#: because a `jjs` JVM has no windows. So this pin is measuring a row whose exposure is a
#: property of *the session* and not of the input, which is the fourth kind of thing to
#: decide this bound and the first that no reference can vary.
#:
#: `docs/wayfinder/composite-converter-rows.md` §6 states it as the price of the ticket's
#: decision rather than leaving this pin to be the only place it appears — the alternative
#: was a `MENU_GAPS` door, which would have refused the two arms that touch no window at all
#: (`:16-23`'s already-a-composite return and `:77-78`'s error) and put 967 graded cells out
#: of a click's reach.
#: **129 -> 130 with [#483](https://github.com/aseeber/PyFiji/issues/483)**, one row —
#: `Plugins ▸ Shortcuts ▸ List Shortcuts` — and it is the **first entry of this pin that rose
#: because a row started working.** Every one of the eleven above it names a module that
#: already ran and an absence inside it; this one is a row that was a `MENU_GAPS` entry an
#: hour ago, so it was outside the population entirely — a refusing row cannot sit in the
#: blind spot, because its door is the entry this tool looks for.
#:
#: That is the pin's own definition read the uncomfortable way: **paying a mechanism moves a
#: row from "refuses, and says why" to "runs, over a module carrying absences of the inline
#: kind nobody has re-read."** `ij1/command_lister.py` carries a block of them — the `ArrayList` copy at
#: `:80-82` and the two `Vector.copyInto` pairs — all of which are Java-to-Python shape and
#: none of which is an arm the row can take. (The block's own heading is `BLOCK_MARKER` and is
#: deliberately **not** spelled here: this file is inside its own corpus, and
#: `tests/test_silent_arms.py` fires on a tool that spells the marker it sweeps for. That
#: assertion caught this paragraph on its first run.) The exposure is real all the same and
#: the tool is right to count it: nothing here checks that claim except a reader, which is
#: what the `NOTE` line calls an upper bound.
#:
#: Expect this number to rise on **every** mechanism ticket that frees a row, and expect the
#: rise to be uninformative on most of them. What would be informative is a landing where it
#: rises by more than the number of labels freed.
#: **130 -> 131 with [#378](https://github.com/aseeber/PyFiji/issues/378)**, one row —
#: `Analyze ▸ Tools ▸ Scale Bar...` — and it is the entry above's shape a **second**
#: consecutive time, arrived at from the other door: #483's row entered this population by
#: having its mechanism paid, and this one enters it by being built from `NotBuilt`. Both were
#: outside the population an hour before the landing, which retires that entry's claim to be
#: the first of its kind and replaces it with a rule — **every row that starts working joins
#: this bound, however it started**. What is this one's own is the **second** absence to fire
#: on the row's measured cell: #429's entry above is the first, and the two get there by
#: opposite routes, which is what this one is worth.
#:
#: `ij1/scale_bar.py` names one absence reachable from `run`: `draw_overlay_on_processor`, the
#: `useOverlay` **off** arm (`ScaleBar.java:614-655`), refused because it rasterizes the label
#: through `ImageProcessor.drawString`. The default configuration has `useOverlay` true
#: (`:785`), so a click builds `Roi`s and never reaches it — which is what the module and
#: `docs/wayfinder/scale-bar-rows.md` §5 measure. But `askUserConfiguration:230-233` replaces
#: the configuration wholesale under `IJ.isMacro()` and forces `useOverlay` false, and
#: `IJ.isMacro()` is `macroRunning || Interpreter.getInstance()!=null`, which
#: `IJ.run(command, options)` sets for the call (`IJ.java:324`). `tools/command_effects.js`
#: drives every row through that door, so `docs/wayfinder/command-effects.tsv:371`'s cell was
#: recorded **on the refused arm**: `img.px` changes on both specimens
#: (`d3ad2131>ef356318` on 8-bit, `95e1f19c>eb06a0c0` on 16-bit), which the overlay arm
#: cannot do.
#:
#: So #429's fires on its measured cell because it fires on *everything* — its raise has no
#: condition at all — and this one fires on its measured cell because the harness and the user
#: take **different arms of one `if`**. The first is an absence with no gate; the second is an
#: absence whose gate the instrument itself flips. Every entry above #429 could say *neither
#: absence can fire on this row's measured cell*, and the reason was always a pixel type, a
#: checkbox, a selection, a window list or a session — something *in front of* the row. This is
#: the first time the reason is the **measuring apparatus**, and it is the blind spot this
#: bound exists to count arriving in the one form no reference table can correct for: the row
#: is `runs` in the partition because the click is transcribed, and the cell beside it in
#: `command-effects.tsv` is not a cell about that arm.
#: **131 -> 132 with [#371](https://github.com/aseeber/PyFiji/issues/371)**, one row —
#: `Image ▸ Color ▸ Edit LUT...` — and it is the rule the entry above wrote down arriving for
#: a third consecutive landing: a row that starts working joins this bound however it started.
#: This one started from `NotBuilt`, the same door #378 came through.
#:
#: What is this one's own is that **its absences cannot fire on the arm the row is graded by,
#: and one of them cannot fire on any arm a click takes either**. `ij1/lut_editor.py` names
#: three: `ColorPanel.paint`'s Graphics2D grid, `ColorChooser`, and the modal message box
#: behind `:22`/`:27`/`:37`. The first two sit behind `run`'s `gd.macro` test, so they are
#: refusals the row *does* raise on a click — visible, not silent. The third is the one worth
#: the line: all three guards are passed by both ADR 0014 specimens, so the sentence naming
#: `IJ.showMessage` is an absence whose arm nothing in the reference set reaches, and this
#: bound counts it exactly as it counts an absence nobody has re-read. That is the bound
#: behaving correctly and being uninformative in the way the entry above predicts — the
#: informative landing is still one where it rises by more than the number of labels freed.
#:
#: **132 -> 133 with [#493](https://github.com/aseeber/PyFiji/issues/493)**, one row --
#: `Plugins > Shortcuts > List Commands` -- and it is a **fourth** consecutive landing of the
#: same rule: a row that starts working joins this bound however it started. This one started
#: from `NeedsMechanism`, which is the third of the three doors, so all three are now attested.
#:
#: And it rose by exactly the number of labels freed, which the entry above calls the
#: uninformative case and is worth one line of why it is uninformative *here*. `ij1/hotkeys.py`
#: names three absences and the freed row can reach none of them: `installHotkey` and
#: `removeHotkey` are the other two rows' methods, and `IJ.register(Hotkeys.class)` at `:28`
#: is a no-op in ij1 too whenever `IJ.getInstance()` is null. So the row joined the blind spot
#: carrying nothing into it -- the bound is an upper bound and this is the arithmetic that
#: makes it one.
#: **133 -> 134 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, **seven** rows
#: started running and the bound moved by **one** — which is the first landing in this ledger
#: where the two numbers disagree by more than the rounding the entry above describes, and the
#: disagreement is the finding rather than the arithmetic.
#:
#: `ij.plugin.frame.Editor` frees six rows of `ij.plugin.NewPlugin` and one of
#: `ij.plugin.Compiler`. Six of the seven land on `ij1/new_plugin.py`, a module that was
#: *already* exposed — `Text Window`, `Macro` and `Macro Tool` still refuse there, so the file
#: has been inside this bound throughout and six more rows on it add nothing this count can
#: see. The seventh is `Edit...` on `ij1/compiler.py`, whose other row `Compiler...` also still
#: refuses; same shape, same nothing. What actually moves the number is the module `ij1/
#: editor.py` itself, which names seven absences and carries no `MENU_GAPS` entry at all.
#:
#: So: **a bound that counts rows per exposed module is insensitive to a landing that frees
#: rows inside modules it was already counting**, and the informative case the entry above
#: wanted — a rise bigger than the labels freed — has an opposite it did not name. Both are
#: uninformative and for opposite reasons, which is worth having written down before a later
#: ticket reads a +1 against a seven-row landing as evidence the landing was small.
#: **134 -> 135 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, one row —
#: `Image ▸ Color ▸ Color Picker...` — and it is the *clean* case the two entries above are
#: both departures from: one label freed, one row entering the bound, on a module that was not
#: in it before and is now. `ij1/color_picker.py` carried a `MECHANISM_GAPS` entry until this
#: ticket, which is what kept it out; it now names five absences and declares no gap, so its
#: one row is counted.
#:
#: **And the five are worth the line, because the informative question this bound exists to
#: ask has an answer here and it is *yes*.** Four of the five cannot fire on the arm the row
#: is graded by — `Prefs.getLocation`/`saveLocation`, the `COLOR_PICKER_CLOSED` notification,
#: `addKeyListener` and `ColorPicker.update()` are all below a click or below a `close()` the
#: reference never reached. The fifth is `Toolbar.setForegroundColor`, which is the whole
#: `ColorCanvas` mouse family, and it cannot fire on the cell either, for the same reason:
#: `command_effects.js` drives `IJ.run` and never moves a pointer. So this row joins the blind
#: spot carrying five absences none of which its own reference could witness — which is
#: #371's arithmetic, and the second time this ledger has been able to say it of every
#: absence in the module rather than of most of them.
#:
#: **135 -> 141 with [#502](https://github.com/aseeber/PyFiji/issues/502), the largest single
#: rise this bound has recorded, and the ticket argued *for* it.** Six labels left
#: `MECHANISM_GAPS` — four because they run and two because they are `an unbuilt arm` — and
#: five of the six sit on modules that go on naming absences, so by this bound's definition
#: their rows join the blind spot. `ij1/fft.py`, `ij1/printer.py`, `ij1/profiler.py`,
#: `ij1/analyzer.py` and `ij1/particle_analyzer.py` are the five; `ij1/hyper_stack_reducer.py`
#: is the sixth and brings two absences of its own with it.
#:
#: **This is the bound doing the job it was built for rather than failing at it.** #502's
#: argument for the four rows that now run is that a row drawn without a mark whose *click*
#: raises in `generic_dialog.arrange_grid` is an exposure, and that an exposure belongs in
#: the instrument that counts exposures and not in a mechanism queue whose published meaning
#: is *one label here is one label that runs the day that mechanism lands*. Moving them is
#: what makes that trade visible: the queue fell by six labels and this rose by six rows, in
#: one commit, which is the first time the two figures have moved by the same number in
#: opposite directions.
#:
#: The informative question — can what each of those modules declares absent fire on the arm
#: its row is graded by? — is answered row by row in
#: `docs/wayfinder/column-growth-rows.md` §6, and the answer is **no** for every one of the
#: six on its committed cell and **yes** for four of them on a human click, which is exactly
#: the asymmetry the number is now carrying.
#:
#: Phrased that way on purpose: `test_neither_marker_is_spelled_in_this_file_or_in_the_tools_source`
#: forbids this file from spelling `INLINE_MARKER`, and the natural wording of that question
#: is the marker in the plural. A concurrent iteration caught the first draft of this very
#: paragraph doing it, which is the self-hit trap `prose_pins` and `range_citations` each
#: walked into and the first time it has been caught *before* the commit rather than by it.
#: **141 -> 145 with [#500](https://github.com/aseeber/PyFiji/issues/500), and this time the
#: rise is exactly the labels freed**, which the entry above could not say of its own six.
#: `Home`, `Image`, `temp` and `Image Sequence... ` left `MECHANISM_GAPS` because they run,
#: and all four sit on modules that go on naming absences — `ij1/simple_commands.py` for the
#: first three and `ij1/stack_writer.py` for the fourth — so by this bound's definition their
#: rows join the blind spot the moment they stop being in the queue.
#:
#: **Four out, four in, with no module arriving or leaving**, where #502's six-for-six
#: involved a module that brought two absences of its own. That makes this the cleanest
#: specimen the bound has of its own arithmetic: the queue fell by four and this rose by
#: four, and nothing else moved. #497's entry is the control in the other direction — seven
#: rows freed and this rose by one, *"because a bound counting rows per exposed module cannot
#: see rows freed inside modules it was already counting"*. Both modules here were already
#: counted too; the difference is that #497's seven were on a module that had **other** rows
#: in the queue holding it out of the exposed set, and these four are not.
#:
#: The informative question — can what each of those modules declares absent fire on the arm
#: its row is graded by? — is **no on every committed cell and yes on one click**, and the
#: one is worth naming because it is the first time this ledger has had a *reachable* answer
#: rather than a structural one:
#:
#: * `ij1/simple_commands.py`'s absences on a `showdir` row are the three `IJ.debugMode` log
#:   lines (`:245`, `:248`, `:255`). `IJ.debugMode` has no writer anywhere in PyFiji, so
#:   nothing can turn them on from a click or a cell. Structurally unreachable.
#: * `ij1/stack_writer.py` names three. Two are the `Recorder` — `gd.setSmartRecording(true)`
#:   at `:210` and `IJ.recording()` at `:228` — and `ij1/recorder.py` refuses the subsystem,
#:   so a user cannot open the window that would make `IJ.recording()` true. Structurally
#:   unreachable again, and both sit *below* `:209`'s preference write, which is the whole of
#:   what the cell records.
#: * The third is `CompositeImage.getLuts` at `:65`, and **it fires**: a click with a
#:   composite hyperstack in front reaches it, where neither reference specimen can because
#:   both are plain stacks. So one of the seven absences behind these four rows is reachable
#:   by a human and by nothing in `docs/wayfinder/`, which is the exposure this number is for.
#:
#: **145 -> 151 with [#501](https://github.com/aseeber/PyFiji/issues/501)**, three rows
#: started running and the bound moved by **six** — which is the *informative* case the #493
#: entry above asked for (a rise bigger than the number of labels freed) arriving for the first
#: time, and its cause is not any of the three rows.
#:
#: Five of the six are `ij1/commands.py` joining the population at all, and it joins on **one
#: sentence**: `close_all`'s docstring names `Prefs.closingAll` as an absence and argues why —
#: its one reader in ij1 is `WindowManager.removeImageWindow:420`, whose two branches this
#: port's reduced registry answers a third way. That one `inline` marker brings all ten of the
#: module's rows into the scan, five declared in `MENU_GAPS` and five not, and **three of those
#: five have run since #15, #43 and #93**: `Undo`, `Open...` and `Image...` entered the blind
#: spot on a commit that did not touch them. §466's *"one docstring sentence, fourteen exposed
#: rows"* is the precedent; what is new is that the sentence was written by the same ticket
#: whose rows the number is being read against, so a reader comparing +6 to three freed labels
#: gets no information about either.
#:
#: The sixth is `Stack to Images` moving from `declared` to `undeclared` — the one row this
#: landing actually put in the blind spot, and it is there because `ij1/stack_editor.py` now
#: declares **no** `MENU_GAPS` at all. §523's entry recorded that module exposing two of three
#: rows when its first two landed; this completes it at three of three, which is what a module
#: whose absences are named and whose gap table is empty looks like when every row it backs
#: works.
#:
#: So both of this ledger's uninformative shapes have now been met by an informative one that
#: is uninformative for a third reason: **the bound moved because a new sentence was written,
#: not because a row changed state.** The three states a landing can put this number in are
#: complete, and none of them is evidence about the landing.
#:
#: **151 -> 152 with [#507](https://github.com/aseeber/PyFiji/issues/507), and this is the
#: one shape the entries above had not produced: a rise of exactly one against a queue that
#: fell by exactly one, with the *same row* on both sides of the trade.** `Compiler...` left
#: `ij1/compiler.py`'s `MENU_GAPS` and entered this bound, because that module keeps a
#: `BLOCK_MARKER` heading for `javac` and so stays in the population whatever its gap table
#: says. The module's other row, `Edit...`, has been in the blind spot since #495 for the same
#: reason, so the module now exposes two of two.
#:
#: (**That sentence says `BLOCK_MARKER` and not the two words it stands for, which is this
#: file's own rule arriving on this file's own ledger.** The first draft wrote the heading out
#: and `tests/test_silent_arms.py`'s two self-reference clauses went red on the same run: the
#: sweep had found its own prose. `:183` spells the marker in halves for exactly this reason
#: and the ledger beside it did not, which is the gap `tools/redaction_sweep.py` names from
#: the other side — a tool that cannot be its own hit still has prose that can.)
#:
#: #502's own entry is the one to read it against. That ticket moved the queue by six and this
#: number by six and called the agreement a first; #507 is the same agreement at one, which is
#: the smallest case and therefore the one that shows what the agreement *is*. It is not a
#: conservation law. It holds here because exactly one label left a gap table on a module that
#: was already in the population and nothing else moved — the same conditions #502 met six
#: times over. The #501 entry above is the counter-example standing two paragraphs up, where
#: three labels moved and the bound moved by six, so a reader who takes this +1/-1 for a rule
#: has the refutation already in front of them.
#:
#: **What the rise costs is real and is this ticket's own subject.** `Compiler...`'s click
#: still cannot draw its dialog — `GridBagLayout`'s column-growth pass is 262 px against 101 —
#: and the row is now drawn with no mark, because the queue counts the arm the reference took
#: and that arm runs. This bound is the only number in the tree that notices, which is what it
#: is for and why #502's trade was argued rather than taken.
#: **153 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, +1 against a queue that
#: also fell by 1 — the same agreement at the same size as #507's, one ticket later, and for
#: the same reason: `Measure` left `analyzer.MENU_GAPS` on a module that carries a
#: `BLOCK_MARKER` heading and therefore stays in the population whatever its gap table says.
#:
#: **The arithmetic here is in *labels* and the queue's backlog is in rows, and this ticket is
#: where the two visibly part.** `Measure` is one label at two paths, so `BACKLOG_ROWS` fell by
#: **two** while this bound rose by **one**: `exposure()` unions `claim_audit.module_rows()`,
#: which is keyed by label, and `<roipopup> > Measure` is the same label as `Analyze > Measure`.
#: A reader taking #502's and #507's +N/-N as a conservation law has the refutation here as
#: well as in the #501 entry below — two different units, agreeing by coincidence at one.
#:
#: What the rise costs is the same thing it cost #507 and is worth restating because the row is
#: the opposite kind: `Analyze ▸ Measure` **runs**, reproduces its measured cell on both
#: specimens, and is now drawn with no mark — while `analyzer.py` goes on naming six absences
#: the row's own arms reach (`measurePoint`, `measureAngle`, `measureLength`,
#: `getRedirectStats`, `addRoiToOverlay`, `ResultsTable.update`). Every one of them is behind a
#: selection type or an option bit the measured arm does not take, which is exactly the
#: condition this bound exists to keep visible: a running row whose module still declines.
#: **158 with [#509](https://github.com/aseeber/PyFiji/issues/509)**, +5 against a queue that
#: fell by **6** — the widest this bound and the queue have ever disagreed, and the first time
#: the disagreement is not the label/row unit split the paragraph above is about. All six
#: labels are one label at one path, so `BACKLOG_ROWS` and this bound were counting the same
#: six things; they differ because **one of the three modules left the population entirely**.
#:
#:     About This Submenu...   simple_commands   module still carries absences   +1
#:     Select Next Lane        gel_analyzer      module still carries absences   +1
#:     Plot Lanes              gel_analyzer      module still carries absences   +1
#:     Re-plot Lanes           gel_analyzer      module still carries absences   +1
#:     Label Peaks             gel_analyzer      module still carries absences   +1
#:     Insert...               stack_inserter    module carries none any more     0
#:
#: `stack_inserter`'s only `BLOCK_MARKER` was the `NOT_TRANSCRIBED_SENTENCE` the refusal was
#: built out of, and paying the mechanism deleted the sentence with the raise — so the module
#: dropped out of `CORPUS`'s named-absence set and took its row's exposure with it. **That is
#: the only way a landing can hold this bound down**, and it is worth naming because it is the
#: shape every entry above predicted would be rare: `simple_commands` has 24 rows against a
#: standing absence list and `gel_analyzer` 7, so a row leaving either of their gap tables
#: *always* costs +1 here, however completely it was paid. A module whose last absence goes
#: with the ticket costs nothing, and `stack_inserter` is the first in this ledger to do it.
#:
#: **`gel_analyzer` is now the sharpest entry this bound has, and it is the shape the bound
#: was built for rather than a strain on it.** Its `MENU_GAPS` is **empty** — all seven rows
#: run — while five arms of `run` still raise `NOT_TRANSCRIBED`, every one of them behind a
#: `plotsCanvas` or a `saveNLanes` that only `plotLanes` writes. So seven labels sit on a
#: module that declines five times and declares nothing, and the only instrument that can see
#: it is this one. #509 found the same class disagreeing with itself in the other direction —
#: `MENU_GAPS` naming `ij.gui.ProfilePlot` for three rows the module's own first paragraph
#: said could not reach it — which is the reason those three rows are in this +5 at all.
#: **159 with [#510](https://github.com/aseeber/PyFiji/issues/510)**, +1 against a queue that
#: fell by **2** — and the +1 is `Revert`'s alone, because the other label that ran left a
#: module with no named-absence site left to expose anything. (Hyphenated, as every line
#: above it is: `INLINE_MARKER` is the two words with a space between them, and this file
#: cannot spell its own marker — see `tests/test_silent_arms.py`'s own property test, which
#: is what caught this paragraph on the commit that wrote it.)
#:
#:     Revert   commands.py   module still carries absences (`save`, `quit`, `tab`, …)   +1
#:     Raw...   raw.py        module carries none any more                                0
#:
#: `raw.py` is the **second** module in this ledger to do what `stack_inserter` did at #509:
#: its only `BLOCK_MARKER` was the `NOT_TRANSCRIBED_SENTENCE` the refusal was built out of,
#: and paying the mechanism deleted the sentence with the raise. The #509 entry called that
#: shape *"rare"* and predicted it would stay rare; two consecutive landings have now produced
#: one each, which is not yet evidence against the prediction and is worth writing down as the
#: thing to watch — both were single-row modules whose whole docstring was about one absence,
#: and that is a population this port has a lot of.
#:
#: **The three modules this ticket *adds* contribute nothing to this bound and that is
#: correct.** `image_reader`, `file_opener` and `import_dialog` all carry named-absence sites — six
#: compressed readers, an RGB48 arm, a URL stream, two virtual-stack arms — and not one of
#: them registers a menu row, so `claim_audit.module_rows()` finds no label to expose. The
#: bound counts *rows at risk*, not absences, and a library module is invisible to it however
#: much it declines. `port_barrier`'s `REFUSING_DEFS` is the instrument that sees those four
#: and it rose by exactly them.
#: **163 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, +4 against a queue that
#: fell by **5**, and it is the first entry in this ledger where the arithmetic is readable
#: in one line: four of the five labels that started running are on `simple_commands.py`, a
#: module that still declines eight arms by name, so each of them joins the bound the moment
#: its own `MENU_GAPS` entry leaves. The fifth is `Save XY Coordinates...` and it adds
#: nothing, because `xy_coordinates.py` has no live block marker left -- the retirement of
#: `ResultsTable.saveAs` took the module's last named-absence site with it, which is `raw.py`'s
#: shape at #510 and `stack_inserter`'s at #509 for the third time in four landings. The #509
#: entry called that shape *"rare"*; three in four is the point at which the prediction has
#: to be read as refuted rather than watched, and the reason is the one that entry already
#: named -- this port has a lot of single-absence modules, and a landing that pays the
#: absence deletes the sentence with the raise.
#:
#:     Results...         simple_commands.py   module declines 8 arms by name   +1
#:     Table...           simple_commands.py   the same module                  +1
#:     Image to Results   simple_commands.py   the same module                  +1
#:     Results to Image   simple_commands.py   the same module                  +1
#:     Save XY Coord...   xy_coordinates.py    module carries none any more      0
#:
#: **What the four are exposed to is worth naming, because this bound is an upper one and
#: here it can be read down.** The eight arms `simple_commands.py` still declines are
#: `display`, `invert`, `search`, `measure`, `fonts`, `interactive`, `opencp` and `magic`,
#: and `run`'s chain (`:21-61`) reaches exactly one of them per argument -- so no path from
#: `import`, `table`, `itor` or `rtoi` touches a declining arm at all. The bound counts the
#: module and cannot count the dispatch, which is what `ROW_EXPOSURE`'s docstring means by
#: an upper bound, and these four are the cleanest example it has: four rows added to a
#: blind spot none of them can reach into.
#:
#: **164 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, +1 against a queue that
#: fell by **1**, and the entry above's arithmetic read out in its simplest possible case.
#: One label started running — `File ▸ Save` — and it sits on `commands.py`, a module that
#: still declines `quit`, `tab` and `startup` by name, so the row joins the bound the moment
#: its own `MENU_GAPS` entry leaves.
#:
#:     Save               commands.py          module declines 3 arms by name   +1
#:
#: **The down-reading the entry above made for `simple_commands.py` is available here too and
#: is the same shape**: `Commands.run`'s chain (`:18-47`) reaches exactly one arm per
#: argument, so no path from `save` touches `quit`, `tab` or `startup`, and the row is
#: exposed to a blind spot it cannot reach into. Two consecutive entries where the bound rose
#: by rows whose own dispatch forbids the exposure is the point at which *upper bound* stops
#: being a hedge in this tool's docstring and starts being the thing it most often measures.
#:
#: **What it would take to read the bound down for real is one query this tool does not
#: have**: whether the module's dispatch can reach a declining arm *from the label's own
#: argument*. That is a per-arm reading where everything here is per-module, and it is the
#: same wall `commands.BUILT_LABELS`' own comment hits from the other side — *"a per-label
#: declaration is not a per-arm one"*. Named rather than built, because an instrument that
#: guessed at the dispatch would turn an honest upper bound into a wrong exact one.
#:
#: **167 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, +3 against a queue that
#: fell by **3** — the first time the two have moved by the same number in the same
#: direction, and the entries above are why that is a coincidence rather than a rule:
#:
#:     Add Image...             overlay_commands.py   module declines 5 labels   +1
#:     Image to Selection...    overlay_commands.py   module declines 5 labels   +1
#:     List Elements            overlay_commands.py   module declines 5 labels   +1
#:
#: All three sit on one module and the module's own `MENU_GAPS` still carries five labels, so
#: each row joins the bound as its entry leaves it — three rows out of the queue and three
#: into the blind spot, on the same file, in the same commit.
#:
#: **And here the down-reading the two entries above made is *not* available**, which is the
#: first time. `Commands.run` and `SimpleCommands.run` reach one arm per argument, so a row
#: could be shown unable to touch a declining arm. `overlay_commands`' five declining labels
#: are not arms of a dispatch at all — they are `MENU_GAPS` entries, refused at the row by
#: `executer`, and `OverlayCommands.run`'s ladder never sees them (its own terminal raise
#: says so: *"the other five refuse at the row rather than here"*). So the exposure is
#: structural: these three rows share a **file** with five refusals and share no code path
#: with any of them, and no per-arm query would help because there is no arm.
#:
#: That is the sharpest statement of what this bound counts that the ledger has produced: it
#: is a *file* relation, and two of the last three entries happened to also have a dispatch
#: that could be read down. Treating that as the general case is what would make the number
#: look wrong the first time it was not.
#:
#: **168 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, +1 against a queue that
#: fell by **2**, and the one row is `overlay_commands.py` again:
#:
#:     Measure Overlay          overlay_commands.py   module declines 4 labels   +1
#:
#: The queue's *other* row, `Process ▸ Math ▸ NaN Background`, moved this number by **zero**,
#: and that is the entry worth having. `image_math.py` names no absence in the shape this
#: tool reads — its refusals live in a `NOT_TRANSCRIBED` dict and a `MENU_GAPS` table, not in
#: a docstring heading — so none of its **nineteen** rows is in this population at all,
#: before or after. A row can leave the mechanism queue and join no blind spot, which every
#: entry above this one happens not to have an example of.
#:
#: **And the ticket measured what putting one there costs, by accident and then on purpose.**
#: `image_math.ImageMath._set_background_to_nan` was first written with a stock
#: *not transcribed: nothing* heading over a sentence naming `resetMinAndMax` — a call the
#: module makes live. That one heading made `image_math.py` a named-absence module and put
#: all nineteen of its rows into the bound: **167 -> 185 for a sentence about something that
#: is present**. The heading came back out and the sentence stayed, as a plain paragraph,
#: with the measurement written into its own docstring.
#:
#: That is the first number this ledger carries for the *sensitivity* of the bound rather
#: than for its value, and it is large: one docstring heading in a nineteen-row module is
#: worth eighteen times one row of real movement. A reader watching this number for progress
#: has to know that, because an 18-point rise and an 18-row regression are the same figure.
#: It is also the second half of #195's own finding arriving from the other side — that
#: ticket found a *stock* heading saying nothing, and this one found a stock heading saying
#: something false.
#:
#: **168 with [#515](https://github.com/aseeber/PyFiji/issues/515) — the first entry in this
#: ledger where the pin does not move at all**, against a queue that fell by 2. Both rows
#: that left are `ij1/hotkeys.py`'s, that module is and stays a named-absence module (its
#: header still declines `removeHotkey`), and its row count is unchanged at seven. What
#: moved is the *other* side of the same population: `exposure['rows']` went 236 -> 234 and
#: `exposure['declared']` 68 -> 66, because a label leaving `MENU_GAPS` leaves the
#: **declared** half, which this pin does not count.
#:
#: That is worth a line because every entry above it reads as though the bound tracks the
#: queue, and it does not: it counts rows on a named-absence module that have *no* gap entry
#: of their own, so a row with one can leave the queue without touching it, and a row with
#: none can join the blind spot without leaving the queue. #518's entry above found the
#: second half of that — a row leaving the queue and joining no blind spot. This is the
#: first half: a row leaving the queue out of a module that is in the population and moving
#: nothing, because it was on the declared side of it the whole time.
#:
#: **168 -> 170 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, +2 against a
#: queue that fell by 2 — and it is the entry above, run backwards on the same arithmetic.
#: `Edit ▸ Selection ▸ Enlarge...` and `Image ▸ Properties...` left `MENU_GAPS`, so
#: `exposure['declared']` went 66 -> 64 while `exposure['rows']` held at **234**: both rows
#: stayed on a named-absence module and simply crossed from the declared half to the
#: undeclared one.
#:
#:     Enlarge...       roi_enlarger.py       still declines DISTANCE_MAP_ABSENT   +1
#:     Properties...    image_properties.py   still declines GLOBAL_CALIBRATION_ABSENT, +1
#:                                            setSmartRecording, the Recorder block
#:
#: **And here the rise is the honest reading rather than a measurement artefact**, which the
#: #518 entry above warns is not always true. Both modules really do still name absences
#: their now-running rows can walk into: `roi_enlarger`'s distance-map routes are reached by
#: any selection that is not a rectangle or an oval, and `image_properties`'
#: `setGlobalCalibration` is reached by ticking *Global*. A row that runs is not a row with
#: no refusal in front of it, and this pin going **up** on a landing is what that sentence
#: looks like as a number.
#:
#: The pair #515 and #525 therefore bound the relationship in both directions: a row can
#: leave the queue and move this by 0 (declared side, module stays), or by +1 (declared
#: side, and the row now sits undeclared on a module that still declines something). Neither
#: is a regression and neither is progress. **This pin is not about the queue**, and it has
#: now been written down three different ways.
#:
#: **[#527](https://github.com/aseeber/PyFiji/issues/527) is 170 -> 171 on one row, and it
#: is the cleanest specimen of that sentence yet**: `Edit > Paste` left `MENU_GAPS` entirely
#: — `ij1/clipboard.py`'s table is now empty — and the row landed on `ij1/clipboard.py`,
#: which still names absences (`Recorder.recordCall`, `Clipboard.java:186`'s three-argument
#: `IJ.run`). So the row crossed from the declared half to the undeclared half of a module
#: that was always going to keep declining something, and `exposure['rows']` held while
#: `declared` fell by one. #515 measured a `0` here and #525 a `+1`; both of those were rows
#: whose module kept a `MENU_GAPS` entry beside them, and this is the first `+1` where the
#: module's gap table emptied in the same commit — the strongest form of the finding,
#: because the queue fell, the module's declared gaps fell to zero, and the blind spot still
#: grew. A reader looking for a pin that tracks the queue has now been refused four times.
#:
#: **[#529](https://github.com/aseeber/PyFiji/issues/529) is 171 -> 172 on one row, and it is
#: the fifth refusal and the second in a row of exactly the entry above's shape**:
#: `Help > Refresh Menus` left `MENU_GAPS`, `ij1/imagej_updater.py`'s table emptied, and the
#: row landed on a module that still names two absences — `IJ.resetClassLoader`
#: (`Menus.java:1711`), which `UPDATE_IMAGEJ_MENUS` carries as the one statement with no
#: counterpart, and the whole of `ImageJ_Updater.java:21-82`, which `executer.NO_FAITHFUL_FORM`
#: rules. So `exposure['declared']` fell by one and `exposure['rows']` held, exactly as #527's
#: did.
#:
#: What this one adds is that the two declared gaps are of **different kinds**, and neither
#: is reachable from the landed row: one is a statement ij1 runs and this port does not want
#: (a JVM classloader), and the other is the *sibling row's* whole path, kept away by
#: `arg.equals("menus")` at `:17`. A row that runs is not a row with no refusal in front of
#: it — #525's sentence — but here it is a row with no refusal *it can reach*, and this gate
#: cannot tell the two apart because it reads which module a row sits on and not which
#: statements that row's argument selects. The honest reading is therefore that this `+1` is
#: an artefact where #525's two were not, and it is recorded as one rather than exempted:
#: `MECHANISM_NAMES`' own fork is the thing that knows the difference, and ADR 0018 §3's
#: per-row ruling is where this class's two rows are separated.
#:
#: **[#528](https://github.com/aseeber/PyFiji/issues/528) is 172 -> 171, the first FALL this
#: ledger has recorded, and the row that fell is not one of the two the ticket landed.**
#: Derived against the base tree rather than attributed: `rows left: ['Results...']`,
#: `rows arrived: []`, `undeclared left: ['Results...']`, `declared` unmoved.
#:
#: `File > Save As > Results...` has **run since #482** and was in this gate's population for
#: the whole of that time, because `ij1/measurements_writer.py` carried a named-absence site
#: beside a row with no `MECHANISM_GAPS` entry: the `:17-26` comment declaring `MeasurementsWriter.
#: save`'s two window arms walked past, under the sentence *"each arm's body is
#: `TextPanel.saveAs(path)`, which `ij1/text_panel.py` names among the eight methods it does
#: not build"*. #528 built that method and the span with it, so the module stops being a
#: named-absence module and the row leaves the blind spot. **The gate found the thing it was
#: built to find**: a declared absence nobody could see from the row, paid two tickets after
#: it was declared, with the row's own count as the evidence.
#:
#: **And the ticket's own two rows move this pin by nothing at all.** `Text File... ` and
#: `Text...` both left `MENU_GAPS`, which is #527's and #529's shape — but neither module is a
#: named-absence module, before or after, so neither row was ever in this population. Four
#: entries above read `0`, `+1`, `+1`, `+1` on landings; this one reads `0` on its landings and
#: `-1` on a row it did not land. A reader who had only the five figures and not the
#: derivations would have attributed the fall to the wrong rows, which is the fifth refusal of
#: *this pin tracks the queue* and the first where the pin and the queue move in **opposite
#: directions on different populations in the same commit**.
#:
#: **172 with [#526](https://github.com/aseeber/PyFiji/issues/526), and the row that joined is
#: the row that ticket LANDED.** `Flatten` left `overlay_commands.MENU_GAPS` and the module
#: still carries items of the kind `INLINE_MARKER` names (spelled by the constant and never
#: written out here, for this file's own reason), so a label that was *declared* — and
#: therefore outside the count — became an *undeclared* row on such a module. That is the
#: entry above read backwards: #515's note says a module whose `MENU_GAPS` empties can raise
#: this pin as an artefact, and here the module's gaps did not empty, the row's did. Four
#: entries now read
#: `+1` on landings, one reads `-1` on a row its ticket did not land, and one reads `0`; the
#: only summary that survives all six is the one this pin was built with — **it counts
#: exposure and not progress**, and a landing moves it in whichever direction the landing's
#: own module was already pointing.
#:
#: **[#537](https://github.com/aseeber/PyFiji/issues/537) is 172 -> 175, this ledger's
#: largest single move and the first where *every* row that joined is a row the ticket
#: landed.** Derived against a worktree of the base commit: `undeclared arrived: ['From ROI
#: Manager', 'ROI Manager...', 'To ROI Manager']`, `undeclared left: []`, and the **upper
#: bound does not move at all**, 233 both sides. That last figure is the reading. All three
#: rows were already in the scan's population — `ij1/overlay_commands.py` has carried items of
#: the kind `INLINE_MARKER` names for twelve tickets (spelled by the constant and never written
#: out here, for this file's own reason) and two of its thirteen rows are these — and what
#: changed is only which
#: side of `declared` they sit on: three `MECHANISM_GAPS` entries emptied because the rows
#: run, so `declared` fell by three and `undeclared` rose by three out of a total that is the
#: same number.
#:
#: **So a +3 here and a -3 in `command_survey`'s queue are the same three rows counted from
#: opposite ends**, which no earlier entry has been able to show because no earlier ticket
#: landed three rows on modules that were already in this scan. The five entries above spent
#: their arguments on *this pin does not track the queue*; this one is the sharpest form of
#: that — it tracks the queue **exactly and with the sign reversed**, for the one commit shape
#: where every landed row was already exposed. The module census does **not** move either —
#: 105 both sides, with `roi_manager` already in it, because that module has carried such
#: items since #329 and a row has never had to run for its module to be scanned. One commit, four
#: figures: `modules` 105 -> 105, `rows` 233 -> 233, `declared` 61 -> 58, `undeclared`
#: 172 -> 175. Only the partition moved, and only a derivation can see that.
#: **175 -> 177 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, two rows, and the
#: +2 is one phenomenon: `Channels Tool...` and `Commands...` both ran, so both left
#: `MECHANISM_GAPS`, and both modules go on naming absences underneath them. `declared` 58 ->
#: 56 and `undeclared` 175 -> 177 out of an unmoved `rows` 233, with the module census
#: unmoved at 105 — the sign-reversed queue again, exactly as the entry above describes, on
#: two rows instead of three.
#:
#: **What is worth recording is what nearly happened to the module census instead.** Both of
#: those files carried `BLOCK_MARKER` at `a891a58`, as the heading of the section listing what
#: each class had left to build, and this ticket rewrote both docstrings and retitled that
#: heading in both — because after the landing the section is no longer about what is *not*
#: transcribed, it is about what is left.
#: `ij1/frame_commands.py` stayed in the corpus anyway, by `INLINE_MARKER` in one phrase of
#: `closed`'s docstring, **and that phrase is about `ij1/benchmark.py`'s filter half rather
#: than about this file at all**. `ij1/channels.py` had no second marker and fell straight out:
#: a file naming a dozen absences — `TrimmedButton`, `HTMLDialog`, every `Recorder` statement,
#: `runMacroFile`, five key listeners, ij1's dead `id` field — left this tool's corpus, and the
#: pin went to **176**, which reads as the ordinary +1 of a single row running. A module
#: silently leaving and a row silently joining cancel to a number that looks like progress.
#:
#: It was caught by deriving the module membership rather than the total, and `channels` now
#: spells `INLINE_MARKER` in as many words with a paragraph saying why — spelled here by its
#: name and not by its value, because this file is forbidden its own markers and that rule is
#: about ledger prose exactly as much as about fixtures. The general form, which
#: is this tool's own subject turned on itself: **corpus membership is a grep, so a docstring
#: edit is a scope edit**, and the one file here whose membership survived its edit survived
#: on a sentence nobody wrote for that purpose. Recorded rather than repaired — a corpus that
#: inferred intent instead of grepping a marker is what #195 built this tool to avoid — but a
#: reader should take the 105 as *files that still say the word* and not as *files with
#: absences in them*.
#: **177 -> 178 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, one row, and it
#: is the ticket's own: `--rows` gives `roi_defaults_dialog 1 Roi Defaults...`, which was not
#: there before, so `declared` 56 -> 55 and `undeclared` 177 -> 178 out of an unmoved `rows`
#: 233, with the module census unmoved at 105 — the sign-reversed queue again, on one row
#: where #537's entry had three and #535's two.
#:
#: **One label and one row, where the module answers two menu paths.** `Roi Defaults...` is on
#: the menu bar and on the ROI popup, and `ImageCanvas.addRoiPopupMenu` passes a null action
#: command so the popup sends the same string — one `MENU_ROWS` key, one row here. Worth
#: saying because the entries above all read a `+n` as *n rows ran*, and this is the first one
#: where a reader counting menu paths would have expected `+2`.
#:
#: **What keeps the module in the corpus is an absence the ticket never touched**:
#: `get_color_name`'s `Colors.colors2` raise, which has been there since #302 and is about a
#: capitalised colour name no caller in this tree passes. The entry above worried that a
#: docstring edit is a scope edit, and this landing rewrote `roi_defaults_dialog`'s docstring
#: heavily — including deleting the sentence that `--check` flagged as *stale* on the first
#: run, which named `getStringFields` as absent beside a live call to it. The module stayed in
#: the corpus through all of that, on a marker in a function the ticket had no reason to open.
#: So the hazard the entry above records is real and the thing that protected this file from
#: it is the same thing that protected `ij1/frame_commands.py`: a second marker, somewhere
#: nobody was editing.
#: **178 -> 179 with [#538](https://github.com/aseeber/PyFiji/issues/538), and the row that
#: joined is again the row that ticket landed** — `Monitor Events...`, off
#: `event_listener.MENU_GAPS` and onto `MENU_ROWS`, on a module that still carries items of
#: the kind `INLINE_MARKER` names. That is the **fifth consecutive** landing to raise this
#: pin by its own row, which is what finally makes the shape a rule rather than four
#: coincidences: the common case for a ticket that pays a mechanism is that the pin goes
#: *up*, and the entries above that read `0` and `-1` are the unusual ones.
#:
#: The reason is structural rather than a habit. A module that refuses a row has a reason
#: written down for every arm it does not build; building the row deletes the *gap entry* and
#: keeps the reasons, because the reasons were never about the row — here they are
#: `Toolbar.setTool`, `Toolbar.setForegroundColor` and `ImageListener.imageSaved`, three
#: things ij1 has that this port does not, all still absent and all still declared. **A pin
#: that counts rows standing beside items of the kind `INLINE_MARKER` names will rise on
#: almost every mechanism landing**, and reading a rise as a regression would make it an
#: argument for leaving those items unwritten.
#:
#: (The marker is named by the constant and never spelled, for this file's own reason —
#: `tests/test_silent_arms.py` caught the first draft of **this paragraph** spelling it, two
#: tickets after it caught #526's. Twice in three landings, in the same file, in prose
#: explaining the sweep: a ledger entry about a corpus is inside that corpus.)
#:
#: **[#548](https://github.com/aseeber/PyFiji/issues/548) is the sixth consecutive mechanism
#: landing and the first in six to leave this pin alone**, which is the counter-example the
#: paragraph above asked for without knowing it. `Grid...` left `grid.MENU_GAPS` for
#: `MENU_ROWS` exactly as the five before it did, and it did **not** join the exposed set —
#: because `ij1/grid.py` left the corpus on the same commit. That module's `BLOCK_MARKER`
#: section existed to say `new ShapeRoi(shape)` was missing; `ij1/shape_roi.py` built it, so
#: the section had nothing to name and was deleted, and a module with neither marker is not a
#: module this sweep looks at.
#:
#: **The structural reason above holds and the exception sharpens it.** A mechanism landing
#: raises this pin when the module's *other* absences outlive the row's, which is the common
#: case; it leaves the pin alone when the row's refusal was the module's only one. `#539`'s
#: `roi_defaults_dialog` is the near miss from the other side — it stayed in the corpus on
#: `get_color_name`'s `Colors.colors2` raise, an absence that ticket never touched — and this
#: one is what the same landing looks like with no second marker to be saved by. So the shape
#: to read is not *"a landing raises this pin"* but *"a landing raises this pin by however
#: many absences the module keeps"*, and zero is a value of that.
#:
#: The first draft of this ticket's edit made the opposite mistake and `--check` printed it:
#: it kept the heading and wrote *"nothing in this class"* under it, which the `arity` gate
#: read as a claim that `drawGrid(Shape)` is absent beside this module's own zero-argument
#: `draw_grid` — the gate's **first live specimen** since #195 pinned it at zero, found in
#: prose written to say the opposite of what the heading says. `GATED["arity"]` is still 0
#: because the fix was to delete the heading rather than to admit the candidate.
#:
#: **[#545](https://github.com/aseeber/PyFiji/issues/545) is `179 -> 181`, two rows for one
#: mechanism, and the first draft of it read `198`.** The two that belong here are the
#: ticket's own — `Rotate... ` and `Make Circular Selection...`, whose modules kept their
#: markers while their rows left `MENU_GAPS`, which is the entry above's shape exactly.
#: `Translate...` is the control and did **not** join: `ij1/translator.py` carries no marker
#: at all, so the same move on the same mechanism on the same commit raises this pin for two
#: of its three landed rows and not the third. *A landing raises this pin by however many
#: absences the module keeps* now has a specimen where the answer differs **between rows of
#: one ticket**.
#:
#: The other **seventeen** were `Process ▸ Math`'s entire built set, and they are this
#: ledger's sharpest warning yet. Nothing about them changed. `ij1/image_math.py` had never
#: carried a marker, and the ticket's rewrite of `NOT_TRANSCRIBED["gamma"]` described two
#: *other* modules' refusals using `INLINE_MARKER`'s own two words — **inside a refusal
#: string rather than a heading**. The module joined the corpus, and nineteen looked for a
#: moment like a plausible cost for a five-label mechanism.
#:
#: (The phrase is described rather than quoted here, and that is this entry's second lesson:
#: a first draft of this paragraph spelled it out and `tests/test_silent_arms.py` failed on
#: **this file**, because the sweep's corpus is a grep and a tool's own ledger is text like
#: any other. `redaction_sweep`'s halves and `claim_audit`'s `"later tick" + "et"` are the
#: two existing answers; a third is to say what the words were for without writing them.)
#:
#: #535's *"corpus membership is a grep, so a docstring edit is a scope edit"* has now fired
#: from a heading (#548), from a block title (#535) and from **the body of a sentence a user
#: can see** — and the third is the dangerous one, because a refusal string is the one kind
#: of prose in this tree written to be read aloud. The fix was *"both refuse by name"*, and
#: the derivation that caught it was a set difference against a stashed clean tree rather
#: than the count.
#: [#547](https://github.com/aseeber/PyFiji/issues/547) is `+1` and it is the plain form of
#: this pin's own definition: `ij1/sync_windows.py` keeps its `NOT`-marked block — the cursor
#: half is still absent — while its row moves out of `MECHANISM_GAPS`, so the module goes on
#: naming an absence and stops declaring one. That is the sixth landing in seven to raise this
#: pin by its own row, and the first where the module's block survived the landing **unchanged
#: in subject**: #526 through #540 each rewrote what was absent, #546 and #548 took their
#: modules out of the corpus altogether, and here the absent thing is the same registry it was
#: before the window landed. Derived as a set difference rather than off the count, which is
#: #545's correction: `"Synchronize Windows" in exposure()["undeclared"]` is the one row, and
#: `ui/sync_windows.py` joins the corpus's file list with **no** marker and no row at all.
#: [#553](https://github.com/aseeber/PyFiji/issues/553) is `+1` by the same plain route and
#: it is the **seventh landing in eight** to raise this pin by its own row:
#: `ij1/scale_dialog.py` goes on naming two absences — `RAW_LENGTH_ABSENT` and the new
#: `GLOBAL_CALIBRATION_ABSENT` — while `Set Scale...` moves out of `MECHANISM_GAPS`, so the
#: module keeps its marked block and stops declaring a gap.
#:
#: (A first draft of that sentence used this sweep's own two-word idiom in the plural and
#: `tests/test_silent_arms.py` failed on **this file**, which is #547's entry three screens
#: up firing again on the ticket after it. The warning is written down, it is written down
#: *here*, and it still caught a fresh draft — so the honest note to leave is that reading
#: the warning is not what stops it; running the test is.)
#:
#: **The derivation is an implication rather than a set difference this time, and it is
#: tighter than one.** A label in `MECHANISM_GAPS` cannot be undeclared, so `Set Scale...`
#: was not in this set before the landing and is in it after
#: (`"Set Scale..." in exposure()["undeclared"]`); the total rose by exactly one; therefore
#: nothing else joined or left. That matters because the same commit rewrote prose in
#: **eight** other modules — the re-aimed refusals of `batch_converter`, `batch_processor`,
#: `calibrator`, `channel_arranger`, `lut_editor`, `image_properties`,
#: `non_blocking_generic_dialog` and `generic_dialog` — which is exactly the shape #545
#: found 17 phantom rows in, and the arithmetic above rules all eight out without reading
#: one of them. The three re-filed labels are still in `MECHANISM_GAPS` and so still
#: declared, which the probe confirms by name.
#: [#554](https://github.com/aseeber/PyFiji/issues/554) is **`+3`**, the largest rise this
#: pin has taken from one landing and the eighth in nine to come from the landing's own
#: rows. `ij1/contrast_adjuster.py` goes on naming absences — three of them now, keyed in
#: `NOT_TRANSCRIBED` — while `Brightness/Contrast...`, `Window/Level...` and
#: `Color Balance...` all move out of `MECHANISM_GAPS` together, so one module's marked
#: block gains three undeclared rows at once.
#:
#: **The implication the entry above used is what derives it, and it is exact at three as
#: it was at one**: a label in `MECHANISM_GAPS` cannot be undeclared, so none of the three
#: was in this set before and all three are after
#: (`"Window/Level..." in exposure()["undeclared"]`, and the same for its two siblings);
#: the total rose by exactly three; therefore nothing else joined or left. The commit also
#: rewrote `ij1/image_plus.py` and added `ui/contrast_adjuster.py`, and the arithmetic rules
#: both out without reading either — `image_plus` backs no menu row, and a `ui/` file is
#: outside this sweep's corpus altogether.
#:
#: What the `+3` adds to the eight entries above is the first evidence about *scale*: every
#: earlier rise was one row, so a reader could not tell whether this pin tracked landings or
#: rows. It tracks rows, and a three-row class raises it by three — which also means the
#: usual reading of a `+1` as *one landing's debt* is a coincidence of how many rows the
#: landings before it freed.
#:
#: **186 -> 187 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, one row, by the
#: same implication at the smallest size the entry above measured the largest of: a label in
#: `MECHANISM_GAPS` cannot be undeclared, `Threshold...` was in it and is not now
#: (`"Threshold..." in exposure()["undeclared"]`), the total rose by exactly one, so nothing
#: else joined or left. Three `+1`s, one `+3`, and the `+3` is still the only entry that could
#: have told the two readings apart.
#:
#: **And the corpus grew by one file without the count noticing**, 160 -> 161 over 492 -> 493
#: absences: `ij1/auto_thresholder.py` now names fifteen algorithms it does not build. That is
#: #556's accident repeated deliberately — a module that registers no menu row adds absences
#: and no exposure — and this time the module is one the landing *was* about, which is the
#: half #556's entry could not show.
#:
#: **187 -> 189 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, two rows, by the
#: plain implication at a size no entry here has taken before — and the two rows are the two
#: that ran. `Measure...` and `Convert...` left `MECHANISM_GAPS`, and both of their modules
#: name absences (`batch_measure.MEASURE_ABSENT`, `batch_converter.CONVERSION_ABSENT`), so
#: both joined this count the moment they stopped refusing. The total rose by exactly two, so
#: nothing else joined or left — and `Macro... `/`Virtual Stack...` are the control: they
#: re-filed onto another mechanism, stayed in the gap table and stayed out of this count,
#: which is the first time a landing has moved two rows **into** this pin and two rows not at
#: all on the same commit.
#:
#: **This is also the first entry where the exposure is what the ticket's write-up is
#: about.** Each of the four `+1`s before it was bookkeeping that followed a landing; here
#: the two new exposures are the honest description of the two rows — `Measure...` opens the
#: chooser, walks the folder, and raises at `IJ.run(imp, "Measure", "")`; `Convert...` lays
#: out its dialog, validates both folders, and raises at `IJ.saveAs`. A pin that rises
#: because a row got further is not the same event as one that rises because a module grew a
#: sentence, and this ledger has no column for the difference.
#:
#: The corpus grew by two files and six absences, 161 -> 163 over 493 -> 499:
#: `ij1/directory_chooser.py` names the macOS arm and `Recorder.recordPath`,
#: `ui/directory_chooser.py` names the approve-button text ij1 draws and this does not, and
#: `ij1/batch_measure.py` and `ij1/batch_processor.py` each gained one.
#:
#: **Both new files were invisible to this tool until they were staged**, which cost a
#: reading and is worth writing down beside #241's and #235's: the corpus is `git ls-files`,
#: an untracked file is not in it, and a count taken before `git add` is a count of the
#: previous tree. `ROW_EXPOSURE` happens not to move between the two readings — an exposure
#: is a *row*, and neither new module registers one — so the pin was right and the sentence
#: underneath it was wrong, which is the same shape #195 found one level down.
#: **189 -> 190 with [#562](https://github.com/aseeber/PyFiji/issues/562), and TWO rows
#: started running to move it by one.** Enumerated rather than subtracted, because the
#: cancellation is the finding:
#:
#:     arrived: Calibrate...
#:     left   : (none)
#:     modules: 104 -> 103, and the one that left is `convolver`
#:
#: `Convolve...` started running too and is **not** exposed, because `ij1/convolver.py` fell
#: out of this sweep's *corpus* on the same commit: the last absence it named was the four
#: refusing button methods' `BUTTONS_ABSENT`, and a module that names none exposes no row.
#: So the landing added one exposed row and removed a whole module's worth of candidates,
#: and the net is `+1`.
#:
#: (The two sentences above are written around `INLINE_MARKER` rather than through it, and
#: the first draft was not: `tests/test_silent_arms.py` refuses to let this file spell its
#: own marker, because a sweep that matched its own ledger would count its prose as the
#: tree's. #241's and #235's lesson, arriving in the one file that already knew it.)
#:
#: **That is a shape this pin has not taken before and it is the one worth watching.** Every
#: previous movement was *rows arriving at a fixed corpus* — #561's `+2` was two rows whose
#: modules kept their absences, and #555's `+1` was one. Here the corpus itself moved, and
#: it moved in the direction that makes the number look better: a module that is *fully*
#: transcribed cannot expose anything, so this pin falls both when somebody declares an
#: absence and when somebody pays the last one in a file. A reader comparing two readings
#: has to ask which, and `modules` is the column that answers it.
#:
#: `ij1/calibrator.py` keeps its absences (`CALIBRATE_ABSENT`, the global-calibration arm,
#: `showPlot`) and loses its `MECHANISM_GAPS` entry, which is exactly the definition of an
#: exposure and is honest: a click on `Calibrate...` runs, and three named things in that
#: file are still not here.
#: **190 -> 191 at [#563](https://github.com/aseeber/PyFiji/issues/563)**, and the rise is
#: the row that landed. `Analyze > Surface Plot...` stopped being a `MECHANISM_GAPS` entry
#: while `ij1/surface_plotter.py` went on naming one absence in prose -- its `stacks` key,
#: `IJ.setupDialog`'s Process-all-images arm -- so the row joins the set this tool calls
#: exposed: a row that runs, on a module this sweep still has a marker in, with nothing in
#: `MECHANISM_GAPS` to say so.
#:
#: **This is the pin behaving exactly as designed and it still reads like a regression**,
#: which is worth writing down once: the number goes **up** when a row starts running, and
#: this tool's own line says *"falling is progress somebody wrote down; rising is a row that
#: joined the blind spot"*. Both are true here. The absence is real, it is written down, no
#: click on either specimen reaches it, and there is now one more row whose prose nothing
#: audits.
#:
#: #562's landing is the control that makes this a rule rather than an anecdote: two rows
#: started running there and the pin moved by one, because `ij1/convolver.py` lost the last
#: marker it had and a module with none exposes no row. One row here, one marker left, +1.
#:
#: **Writing this entry tripped the file's own ratchet**, which earns a line because it is
#: the third time in this tree and the first in a *ledger* rather than in a fixture. The
#: paragraph above originally spelled the inline marker, and
#: `tests/test_silent_arms.py::test_neither_marker_is_spelled_in_this_file_or_in_the_tools_source`
#: caught it -- the property being that this file **cannot** be its own hit, not that it
#: happens to sit outside today's corpus. `prose_pins` (#241) and `range_citations` (#235)
#: each shipped green and went red on the commit that landed their test module; this one
#: went red on a commit that added nothing but prose to the tool. A sweep's own ledger is as
#: much of a hazard as its fixtures, and the ledger is the part that keeps being written.
#:
#: **191 -> 192 at [#571](https://github.com/aseeber/PyFiji/issues/571)**, the plain
#: implication a fourth time: `Image > Stacks > Label...` left `MECHANISM_GAPS`,
#: `ij1/stack_labeler.py` kept its block marker, and the row joined the exposed set. The
#: two absences that remain are honest in the way this tool wants -- `:220`'s overlay arm
#: and `:150`'s font arm are both below the statement the row used to stop at, both need a
#: ticked checkbox, and `showDialog:65-66` clears both on every macro-driven click -- so a
#: click runs and two named things in that file are still not here.
#:
#: **The corpus is FLAT at 501 absences over 161 files across that landing, and it was
#: measured rather than assumed.** `NOT_TRANSCRIBED` went from four keys to two and the
#: sweep's count did not move, because what this tool reads is the **marker block in the
#: prose** and not the dict -- so *a module can pay half its absences without this corpus
#: noticing*, which is the same gap between a convention and a declaration that the header's
#: `bounded` paragraph is about, measured from the other side. `git stash push` of that one
#: file and a second run is the control, and it answered 501/161 both ways.
#:
#: **And the experiment for what would have made this pin FALL got run by accident.** A
#: draft of that module's rewritten docstring replaced the `BLOCK_MARKER` heading with a
#: prose one while leaving both absences in the dict and both raises in the code: the file
#: dropped out of the corpus entirely (501 -> 500 over 161 -> 160), the row stopped being
#: exposed, and this pin read **191** -- a landing that made a row run, reported as no
#: change, with two real absences newly invisible. `check_sweep` caught it as an undeclared
#: red. So the honest statement of what this number counts is: *rows on modules that still
#: spell the marker*, and the cheapest way to make it fall has nothing to do with paying an
#: absence.
#:
#: **192 -> 193 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, a third
#: consecutive rise of one by the same plain implication: `Histogram` left
#: `MECHANISM_GAPS` and `ij1/histogram.py` kept its marker block, so the row joined the
#: exposed set. The corpus moves for the first time in three landings -- **501 -> 504
#: absences over 161 -> 164 files** -- and the arithmetic is worth the line, because it is
#: not what the modules say: `ij1/histogram.py` lost one key, `ij1/histogram_plot.py`
#: arrived with four and `ij1/histogram_window.py` with six, which is +9 by the dicts and
#: +3 by this sweep. What it reads is the **marker block in the prose**, and only
#: `histogram_plot`'s docstring has one -- the other two files join the file count through
#: their refusal dicts and contribute to the absence count only what their prose names.
#:
#: **FLAT at 193 across [#572](https://github.com/aseeber/PyFiji/issues/572)**, which made
#: `File > Save As > PNG...` run, while the corpus moves **504 -> 511 absences over 164 -> 166
#: files**. The hold is the plain reading and not a near miss: `PNG...` is backed by
#: `ij.plugin.filter.Writer`, whose module declares none of its own, and both new files
#: -- `ij1/png_writer.py` and `ij1/png_image_writer.py` -- sit a **level below** the module
#: that backs the row. So a landing can add seven absences and two files to this sweep's
#: corpus and expose no row at all, because what the pin counts is *rows whose backing module
#: still spells the marker*, and neither new module backs a row. Read against the entry above
#: it, the pair bounds the relationship in both directions on consecutive landings: #569 rose
#: without the corpus moving by what its dicts said, and this one leaves the pin alone while
#: the corpus moves by exactly what its two new prose blocks name.
#:
#: **193 -> 194 with [#570](https://github.com/aseeber/PyFiji/issues/570), and the arriving
#: row is one whose module stopped backing a `MECHANISM_GAPS` entry.** `Analyze ▸ Plot
#: Profile` ran, so `profiler.MENU_GAPS` emptied — and `ij1/profiler.py` still spells the
#: marker, because its `doOptions` half still names four absences. A row leaves the queue and
#: joins this blind spot in the same commit, which is the inverse of #563's reading (*this
#: pin rising BECAUSE a row started running*) arriving through the **gaps table** rather than
#: through the corpus: there, a new module carried new prose; here, an old module kept its
#: prose and lost its refusal. Both are the number working.
#:
#: **194 -> 195 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, and it is the
#: entry directly above a **second** time and at its limit: `ij1/hyper_stack_converter.py`
#: stopped declaring `MENU_GAPS` at all, so **both** of its rows are exposed now where one
#: was — and the pin rises by one rather than by two, because `Hyperstack to Stack` has been
#: in this set since #317.
#:
#: **The corpus is FLAT, 542 absences over 174 files on both sides**, and it got there by
#: cancellation rather than by standing still. Two of this module's entries were
#: **built** (`convertStackToHS`, `shuffle`); two arrived in their place —
#: `shuffleVirtual`/`reorderVirtualStack` split out of the bullet that used to carry them
#: beside `shuffle`, and the two new blocks inside `convert_stack_to_hs` naming the Image5D
#: branch and the `Recorder` arm, which were a line of a refusal docstring before and are
#: reachable-arm sentences now — and two left again when the `toHyperStack` bullet and
#: `projector.TO_HYPERSTACK_ABSENT` were both re-pointed off a reason that had expired.
#:
#: The flat number is the one to distrust here, and saying so is the entry. A landing that
#: built two absences, named two more and corrected two sentences that had been wrong since
#: #317 moved this count by **zero**. What it counts is *how many absences the prose names*,
#: which is neither how much is unbuilt nor how much was corrected — the same lesson
#: `port_barrier`'s `REFUSING_DEFS` entry records for #578 (*the pin measures the spelling*),
#: one layer up in the prose rather than in the `raise` sites.
#: **195 -> 196 with [#581](https://github.com/aseeber/PyFiji/issues/581), a THIRD
#: consecutive landing where the arriving row is the row the landing made run.**
#: `file_info_virtual_stack.MENU_GAPS` is gone — `TIFF Virtual Stack...` moved to
#: `MENU_ROWS` — and the module still spells the marker, because its docstring names four
#: absences the row does not reach: the Bio-Formats fallback, `IJ.debugMode`'s three arms,
#: `sliceNumber`, and the three constructors `ImportDialog` uses.
#:
#: Three in a row is enough to call it the rule rather than the shape. **A module that pays
#: its row's mechanism almost always keeps naming the arms the row does not take**, so the
#: default outcome of a successful landing is +1 here — and this pin's own framing
#: (*"falling is progress somebody wrote down; rising is a row that joined the blind
#: spot"*) reads backwards on exactly those landings. #570's entry called it the inverse of
#: #563's; #580's called it the entry above arriving a second time; what the third says is
#: that this is not an inversion at all, it is what the number does when the queue empties.
#:
#: **The corpus moves 542 -> 547 absences over 174 -> 175 files**, and only ONE file is
#: new: `ij1/virtual_stack.py`, naming the half of `ij.VirtualStack` it did not build.
#: `ij1/file_info_virtual_stack.py`'s own marker block is a rewrite rather than an arrival;
#: `ij1/hyper_stack_converter.py` loses one (`reorderVirtualStack`, built) and gains one
#: (the sentence recording why it was built on this commit) and is flat; and the fifth
#: belongs to `ij1/stack_reducer.py`, a file this landing opened only to **correct** it,
#: because its *"PyFiji has no VirtualStack"* stopped being true while the arm it describes
#: stayed dead for a different reason.
#:
#: That fifth is the one worth reading. A landing can add an entry to this corpus in a
#: file it changed **no behaviour in**, because what this sweep counts is *what the prose
#: names* — and re-pointing a stale reason costs one where deleting the sentence would
#: have saved one. Five absences for three hundred lines of transcription is the ratio to
#: keep: a landing that names its leftovers carefully scores higher here than one that
#: does not.
#:
#: (Worded without this sweep's own inline marker, which
#: `test_neither_marker_is_spelled_in_this_file_or_in_the_tools_source` requires and which
#: a first draft of this paragraph broke — the ledger entry that narrates a corpus growing
#: is exactly where that is easiest to do.)
#:
#: **196 -> 197 with [#579](https://github.com/aseeber/PyFiji/issues/579), a FOURTH
#: consecutive landing where the arriving row is the row the landing made run** — and the
#: first of the four where the **corpus falls**: 547 -> 546 over 175 files, with
#: `ij1/stack_plotter.py` rewriting its own block rather than growing it and
#: `ij1/window_organizer.py` going 5 -> 4.
#:
#: That one departure is the entry, because it is a file this landing had no reason to open
#: and the sweep could not have pointed at it. `window_organizer`'s unfrozen-plot bullet
#: said *"PyFiji has no `ij.gui.PlotWindow`"*, which #570 falsified by building one, and it
#: said the guard was unreachable, which is still true — for a reason about `get_window:131`
#: answering `imp.win` rather than about the plot vocabulary. Re-pointing it turned one
#: block into prose that no longer spells a subject this sweep can resolve, so the count
#: falls by one on a **correction**. #581's entry recorded the opposite case in the same
#: breath (*re-pointing a stale reason costs one where deleting the sentence would have
#: saved one*); between them the two say what the number cannot: a moving corpus is prose
#: being rewritten, in either direction, and says nothing about how much is absent.
#:
#: `stack_plotter.MENU_GAPS` is gone — `Plot XY Profile` moved to `MENU_ROWS` — and the
#: module goes on naming absences, because `:24` tests the selection for *not null* and
#: `ProfilePlot`'s three line arms are still missing. So a row that completes for a
#: rectangle is exposed here on account of a selection it would refuse, which is the
#: sharpest form this count's own framing has taken: what the module names is **really**
#: missing, the row **runs**, and the two are compatible because they are about different
#: inputs.
#:
#: (Worded around this sweep's own inline marker, as the paragraph two entries up had to
#: be. #581's entry recorded that trap for the *block* marker and this one walked into it
#: with the *inline* one on the very next landing — because the natural way to write
#: *"the thing the docstring names is real"* is to use the sweep's own two words for it.
#: Run `pytest tests/test_silent_arms.py` after writing an entry here, not just `--check`.)
#:
#: Four in a row settles what #581's entry proposed as the rule. The default outcome of a
#: successful landing is +1 here, and the mechanism is now visible in both halves: the
#: numerator rises because the module leaves `MECHANISM_GAPS`, and the denominator (the
#: corpus) does whatever the prose does, which this time is nothing.
#:
#: **[#586](https://github.com/aseeber/PyFiji/issues/586) is the first +2**, and it is the
#: rule above rather than an exception to it: that landing freed *two* rows, and the second
#: one was in a module its ticket never set out to open. So the per-landing increment is
#: one per row leaving `MECHANISM_GAPS` and not one per ticket — which the four
#: single-row landings before it could not separate. The corpus is flat again at 546 over
#: 175 files, for the third time in four, and this time by a **two-for-two cancellation
#: across exactly two files**: `ij1/functions.py` went 4 -> 6 and `ij1/macro_runner.py`
#: 6 -> 4, because the two bullets that priced the reader became transcriptions and the
#: composite arms of `getLut`/`setLut` took their place. Nothing else in the tree moved,
#: which a total alone cannot say -- measure it per file in a detached worktree, the way
#: #579's entry prescribes.
#:
#: (Worded around this sweep's own inline marker, which is now the **third** consecutive
#: landing to need that. #581 walked into the block one, #579 into the inline one, and
#: this entry's first draft spelled the inline one again in the clause above -- because
#: the only natural noun for the thing this corpus counts is the thing it is called.)
#:
#: **[#587](https://github.com/aseeber/PyFiji/issues/587) ends the run at four, FLAT in
#: both halves — 199 over a corpus of 546 across 175 files — and it ends it by
#: cancellation rather than by being a different kind of landing.**
#: `Image ▸ Stacks ▸ Plot Z-axis Profile` runs, so `ij1/z_axis_profiler.py` leaves
#: `MECHANISM_GAPS` and would have been the fifth consecutive +1; what stops it is that the
#: module's `NOT_TRANSCRIBED` went from two keys to **one** on the same commit, and the key
#: that left took its block with it. One module arrives in the exposed set and one named
#: absence leaves the corpus from the same file.
#:
#: The denominator cancels the same way one file over: `ij1/plot.py` gains a key
#: (`ImageProcessor.drawOval`, the arm a marker wider than one pixel needs) and loses none,
#: and `z_axis_profiler` loses one and gains none. So a landing that built one mechanism,
#: named a new absence inside the class it built, and retired a queue entry moves this pair
#: by exactly zero -- which is the entry two up read in the one direction it had not been:
#: *the corpus does whatever the prose does*, and what the prose did here was swap.
#:
#: **[#588](https://github.com/aseeber/PyFiji/issues/588): 199 -> 200, and the arriving row
#: is the row the landing made run for the fifth time in six landings.**
#: `Analyze ▸ Tools ▸ Curve Fitting...` leaves `MECHANISM_GAPS` and `ij1/fitter.py` keeps on
#: naming absences — `CurveFitter.getPlot`, `doCustomFit`, the three clipboard methods and
#: the `MenuItem` arm that cannot reach them — so the module is exposed the moment the row
#: stops refusing. #587 was the one of the six where it did not happen, and it did not happen
#: there by cancellation rather than by exception, so the rule stands as the entry above
#: states it: **a module that pays its row's mechanism almost always keeps naming the arms
#: the row does not take.**
#:
#: The corpus rises 546 -> 550 over a file count **flat at 175**, on a landing that added a
#: module to `src/pyfiji`: `port_barrier.MODULES` goes 296 -> 297 for `ui/fitter.py` and this
#: denominator does not hear about it, because the four absences the landing names are in
#: `ij1/fitter.py` and `ij1/curve_fitter.py`, both of which were already in the corpus. A new
#: *file* here and a new *module* there are not the same event.
#:
#: **200 -> 201 with [#589](https://github.com/aseeber/PyFiji/issues/589), a FIFTH
#: consecutive landing where the arriving row is the row the landing made run**, over a
#: corpus **flat at 547 across 175 files**. The rule the entry above proposed has now held
#: five times running and the mechanism has not varied once: `ij1/about_box.py` leaves
#: `MECHANISM_GAPS` because `Help ▸ About ImageJ...` runs, and it goes on carrying a
#: sentence this sweep can resolve, so the row moves into the blind spot on the commit that
#: finished it.
#:
#: What this one adds is the **cleanest instance of the compatibility** the entry above
#: called the sharpest form of this count's framing. `stack_plotter`'s case needed an
#: argument — a row that completes for a rectangle and would refuse for a line — and this
#: one needs none: `about_box._refuse` is a guard over a size nobody has measured,
#: `AboutBox` asks for 20 and 45, and `src/pyfiji/ij1/font_advances.txt` has both. So the
#: absence the module names is **real** (an arbitrary size still has no row), the row
#: **runs**, and no input to this row can reach the guard at all. A dead branch kept
#: deliberately is indistinguishable here from a live one, which is the honest statement of
#: what the upper bound is an upper bound on.
#:
#: (Worded around this sweep's own inline marker, which is now three consecutive landings
#: that have had to say so. #589's own ledger sentence in `ij1/about_box.py` spelled
#: `INLINE_MARKER`'s value on the first draft and the fix was to name the constant — the
#: same fix, in the same place, for the third time. Run `pytest tests/test_silent_arms.py`
#: after writing an entry here, not just `--check`.)
#:
#: **201 -> 202 with [#596](https://github.com/aseeber/PyFiji/issues/596), a SIXTH
#: consecutive landing whose arriving row is the row the landing made run**, over a corpus
#: 549 -> 553 across a file count **flat at 175**. Derived and not inferred: the undeclared
#: set was diffed against `HEAD` and the difference is exactly `['Measure Stack...']`, with
#: nothing leaving. Six in a row is now longer than any other streak this pin has had, and
#: the mechanism has still not varied — `ij1/simple_commands.py` goes on carrying sentences
#: this sweep can resolve, and a label of that module leaves `MECHANISM_GAPS` the moment its
#: row runs.
#:
#: **The corpus delta is one file wide and that is new.** Derived the same way: the whole
#: 549 -> 553 is `src/pyfiji/ij1/functions.py` going **6 -> 10**, with every other file in
#: the corpus unmoved and the file count flat at 175. Five landings in a row have now moved
#: this denominator and each spread it over two or three files; this one did not, because a
#: built-in slice is prose about *one class*. Four absences arrive — `Dialog`'s and
#: `Table`'s unbuilt members, seventeen of `saveSettings`' statics and twenty-nine of
#: `setOption`'s arms — and all four are declarations of tables sitting beside built code,
#: which is what a slice of a 8,471-line class looks like from here: **the more of it you
#: build, the more of it you can name as still missing.** A landing can raise this count by
#: doing the work rather than by skipping it, and the denominator has no way to tell.
#:
#: **202 -> 203 with [#597](https://github.com/aseeber/PyFiji/issues/597), a SEVENTH
#: consecutive landing whose arriving row is the row the landing made run**, over a corpus
#: 553 -> 555 across a file count **flat at 175** on a landing that added a module. Derived
#: and not inferred: the undeclared set was diffed against `HEAD` and the difference is
#: exactly `['Record...']`, with nothing leaving.
#:
#: **Seven in a row, and this is the first one whose module is not `ij1/simple_commands.py`.**
#: Every arrival since #571 came from that file, which carries sentences this sweep can
#: resolve for labels that leave `MECHANISM_GAPS` the moment their row runs; this one is
#: `ij1/recorder.py`, a module that had **none of this tool's subject matter in it at all**
#: before this landing, because its whole body was one `raise`. So the mechanism the six
#: entries above describe generalises: what puts a row in this blind spot is not that file,
#: it is a row running on a module whose docstring declares something still missing — and a
#: module acquires such declarations at the moment somebody builds enough of it to see what
#: is still missing. The same reading #596's corpus entry below gives for the denominator,
#: now measured on the numerator.
#:
#: **The file count is flat at 175 and `ui/recorder.py` is why that is worth a sentence.**
#: A new module this sweep finds nothing in does not move it, and this landing added exactly
#: one: a `ui/` window whose every declaration of that kind is next door in `ij1/`, which is
#: ADR 0002's split read through this sweep's corpus. The 553 -> 555 is `ij1/recorder.py`
#: alone, 0 -> 2.
#:
#: (And this paragraph is the **fourth consecutive landing** to have to be written around
#: `INLINE_MARKER`'s own value, as the note above predicted — the fix is the same every
#: time and the reason is the same every time: the paragraph whose subject is the marker is
#: where a writer reaches for it. `pytest tests/test_silent_arms.py` is what says so, and
#: `--check` is not, which is why the note above says to run both.)
#:
#: **203 -> 204 with [#598](https://github.com/aseeber/PyFiji/issues/598), an EIGHTH
#: consecutive landing whose arriving row is the row the landing made run**, over a corpus
#: **flat at 556 across 176 files**. Derived and not inferred, by the same method as the
#: two entries above: the tree was measured, `src/pyfiji` was stashed, the tool was run
#: again, and the difference is exactly one row — `Distribution...`, in
#: `ij1/distribution.py` — with nothing leaving.
#:
#: **This is the first of the eight whose module's declarations were *rewritten* by the
#: landing rather than added to, and the denominator says so by not moving.** Three sites
#: in that module and its two neighbours changed text and none changed count:
#: `distribution.py`'s block went from naming `HistogramWindow` to naming nothing of the
#: class, `histogram_window.py`'s went from one row reaching it to two, and
#: `ui/histogram_window.py`'s corrected a line citation. So a landing can move the
#: numerator by one and leave 556 and 176 exactly where it found them — which is worth a
#: sentence because the five landings before #597 each moved the denominator, and the
#: reading they built from that (*a module acquires declarations when somebody builds
#: enough of it to see what is missing*) predicts this case too: nothing new became
#: visible here, because everything this landing built had already been named.
#:
#: **204 -> 207 with [#599](https://github.com/aseeber/PyFiji/issues/599), a NINTH
#: consecutive landing whose arriving rows are the rows the landing made run — and the
#: first that arrives with THREE at once**, over a corpus **flat at 556 across 176 files**
#: for the second landing running. The three are `Capture Screen`, `Capture Delayed...` and
#: `Capture Image`, all of `ij.plugin.ScreenGrabber`, which stopped at one mechanism and
#: left it together.
#:
#: **The jump of three is what makes this entry worth more than the eight before it**,
#: because it separates two things the one-at-a-time readings could not. This pin counts
#: *rows on a module that still names an absence and has no `MECHANISM_GAPS` entry*, and
#: the eight entries above each moved it by one, which is consistent with *a landing adds
#: a row to the blind spot* and equally consistent with *a landing adds an absence*. Here
#: one module's declarations shrank — `screen_grabber.py`'s own block went from four items
#: to two, and the corpus total did not move because `ui/screen_grabber.py` arrived with
#: two declarations of its own — and the pin still rose by **three**, one per row. So the
#: unit is the row and never the declaration, which is what this pin has always said it was
#: and had not until now been made to demonstrate.
#:
#: (**Fifth** consecutive landing to have to be written around both markers' own values,
#: and the first to walk into *both* of them. The draft of the paragraph above spelled the
#: block marker while describing a block shrinking, and the repair spelled the inline one
#: while describing the same thing one noun over; `tests/test_silent_arms.py` failed on this
#: file twice running. The note four entries up predicted exactly that and named the cause —
#: the paragraph whose subject is a marker is where a writer reaches for it — so the
#: prediction is five for five, and what this landing adds is that the *repair* is subject
#: to it too.)
#:
#: And it rose on a landing where nothing got worse, which is the honest reading of this
#: pin's direction note (*"rising is a row that joined the blind spot"*). Three rows that
#: were answered by the registry are now answered by a module that declines two statements
#: by name — `ImageCanvas.setPaintPending`'s paint queue and the four `GUI.getScreenBounds`
#: overloads this port does not hold — and neither is on the arm any committed cell
#: records. That is the blind spot working as advertised: it is an **upper bound**, and a
#: row entering it is a row somebody should look at, not a row that broke.
#: **[#604](https://github.com/aseeber/PyFiji/issues/604): 207 -> 208, a TENTH consecutive
#: landing whose arriving row is the row the landing made run.** `Search...` was answered
#: by `MECHANISM_GAPS` and is answered by `simple_commands.py` now, and that module names
#: absences — so the row crossed into the blind spot by *running*, which is the ninth and
#: tenth repetitions of a shape this pin has recorded since #569 and the reason its
#: direction note has to be read with the word *bound* in it.
#:
#: The corpus moved **556 -> 557 over 176 files, flat** — one site added to a file that
#: already had several, and the site is worth naming because of what it is:
#: `duplicator.split_lines:253`, a sentence recording that `Tools.split`'s newline branch
#: *had been* one of these until `macros/Search.txt:92` arrived as its first caller.
#: So this landing **retired** an entry by building it and the corpus went **up**,
#: because the prose that explains a retirement is itself a site. That is not a defect in
#: the sweep — the sentence does name an absence and does say which arm the code now
#: takes — but it is the clearest demonstration available that this number counts
#: *sentences about* absences and not absences, and a reader taking it as a debt figure
#: will read a payment as a loan.
#:
#: Which also makes the numerator and denominator loosely coupled in a fourth way: rows
#: alone (#596-#598), rows with a module whose declarations shrank (#599), and here a row
#: and a site that arrived for opposite reasons on one commit.
#:
#: **208 -> 210 with [#605](https://github.com/aseeber/PyFiji/issues/605)**, an
#: **eleventh** consecutive landing whose arriving rows are the rows the landing made
#: run: `Process ▸ Batch ▸ Macro... ` and `Virtual Stack...` left `MECHANISM_GAPS` and
#: are answered by `batch_processor.py`, which names absences. Eleven in a row is now
#: long enough that the shape should be stated as the rule it is — **every row this
#: project makes run joins this blind spot on the commit that frees it**, because a
#: module honest enough to have run a row is a module that wrote down what it skipped.
#: The pin rises on good news and that is not a defect; it is the cost of the bound.
#:
#: **And the corpus FELL for the first time in this pin's history: 557 -> 552 over 176
#: files, flat.** Five sites left one module. `batch_processor`'s block lost
#: `addButtons`, `actionPerformed`'s three arms, `setOKLabel` and `getNextText` — it
#: gained four entries too, so the net is five — and the five that went are the five that
#: were **false or paid**, including the two sentences this landing found wrong about
#: which method the *Test* button calls.
#:
#: (The sentence above originally spelled `BLOCK_MARKER` out, and `tests/test_silent_arms.py`
#: went red on the commit that wrote it — this tool reading its own ledger as a site, which
#: is the property `BLOCK_MARKER`'s halves exist to make impossible and the one the two
#: paragraphs at the top of this file promise. It is recorded rather than quietly fixed:
#: the trap caught the tool's own author in its own docstring, which is the strongest
#: evidence available that excluding a file from its sweep would have hidden it.)
#:
#: That is the exact counterpart of #604's reading, one landing later and in the other
#: direction. There a retirement *added* a site, because the prose explaining it is a
#: site; here a landing **removed** five by deleting prose that had stopped being true.
#: Taken together the two say the thing neither could alone: this number tracks how much
#: a module has written down about itself, which moves with honesty in both directions
#: and with the port's debt in neither. A reader who wants the debt wants
#: `port_barrier.REFUSING_DEFS`, which went **up** on the same commit.
#:
#: **210 -> 211 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, a **twelfth**
#: consecutive landing whose arriving row is the row the landing made run:
#: `Plugins ▸ Macros ▸ Interactive Interpreter...` left `MECHANISM_GAPS` and is answered by
#: `simple_commands.py`, which names four absences still. Twelve in a row, and the rule the
#: entry above stated as a rule has now survived the landing least likely to obey it — a row
#: whose module **lost** one of this tool's inline sites (`interactive`) on the very commit
#: that made it run.
#: The row joins the blind spot anyway, because the module still names four others, which is
#: the sharpest form of what this pin counts: exposure is a property of the *module* a row
#: is answered by and not of the row.
#:
#: **And the corpus ROSE, 552 -> 554 over 176 files, flat** — the opposite of the entry
#: above on a landing of the same kind.
#: `simple_commands.py` lost its longest inline site and gained prose recording why three
#: tickets had been wrong about it; `ij1/editor.py` and `ui/editor.py` each gained sites for
#: the arms that are still refused (`javascript`, the menu half of `ij.macro.Interpreter`)
#: now that a running row reaches them. So a landing that *deleted* a mechanism sentence
#: raised this count by two, and #605's paragraph above is confirmed from the third side:
#: the number tracks how much a module has written down, and a module that has just learned
#: something writes more.
#:
#: (The two paragraphs above spelled `INLINE_MARKER` out, twice, and
#: `tests/test_silent_arms.py` went red on the commit that wrote them —
#: **the same trap #605 fell into one entry up, one marker over**, and caught the same way.
#: Recorded rather than quietly fixed, because that is now two consecutive landings in which
#: the author of this ledger became its own hit while writing the ledger. The halves at
#: `:183` and `:187` are the only reason either was visible; a file exempted from its own
#: sweep would have shipped both. Note the subtlety that got the second one: `INLINE_MARKER`
#: is singular, so the **plural** contains it, and the obvious workaround of pluralising is
#: not one.)
#:
#: **211 -> 212 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, a
#: **thirteenth** consecutive landing whose arriving row is the row the landing made run:
#: `Window ▸ Put Behind [tab]` left `commands.MENU_GAPS`, and `ij1/commands.py` is now the
#: whole of that class's ten rows exposed at once (`--rows` prints `commands 10`).
#: That is the first time a module in this count has reached **all** of its rows, and it is
#: a property of `ij.plugin.Commands` rather than of this landing: eleven arguments, ten
#: menu rows, and the two that still refuse are the two whose absences the module names —
#: so the file keeps naming absences while having no row left outside the blind spot. A
#: module whose last gap lands cannot shrink this number, it can only stop growing it.
#:
#: **The corpus ROSE 565 -> 566 over 178 files, flat**, and the one site is
#: `window_manager.py`'s class-docstring note that the four members #613 added needed no
#: second window list. The entries above have this both ways round by now; what this one
#: adds is the smallest version of it — a landing that deleted a whole mechanism sentence
#: (`commands.NOT_TRANSCRIBED["tab"]`, six lines) and still ended one site **up**, because
#: the sentence it deleted was not one of this tool's sites and the paragraph explaining
#: the deletion is.
#:
#: **212 -> 213 with [#615](https://github.com/aseeber/PyFiji/issues/615)**, a
#: **fourteenth** consecutive landing whose arriving row is the row the landing made run:
#: `Magic Montage Tools` left `simple_commands.MENU_GAPS`, and `--rows` now prints
#: `simple_commands 24` — the whole of that class's rows, every one of them exposed.
#:
#: That is the **second** module to reach all of its rows, one landing after the first
#: (`commands 10`, #613), and the two together say the entry above was right to call it a
#: property of the class rather than of the landing: both are hub classes whose last gaps
#: are being paid one at a time, and a hub with no gap left has every row it backs sitting
#: on a module that still names absences. The number cannot fall for either of them again.
#: What would fall it is `ij1/simple_commands.py` running out of absences to name, and
#: that file names seventeen.
#:
#: **The corpus rose 566 -> 567 over 178 files AND THE ONE SITE THAT ARRIVED IS IN A FILE
#: THE LANDING DID NOT BUILD ANYTHING IN** — measured by diffing `--sites` against a
#: worktree at the previous commit, **per file**, not inferred from the total. Exactly one
#: file moved, `ij1/control_panel.py`, 4 -> 5, and the site is the paragraph correcting that
#: module's `load()` ledger, which names `restoreVisiblePanels()` as the statement the
#: ledger had left out.
#:
#: Everything the landing actually built moved this number by **zero**, and that is the
#: cleanest statement this ledger has of what the two counts are:
#:
#: * the **corpus** counts prose that names a missing call beside code that runs on anyway.
#:   #615 added two modules, 280 lines of `ij1/toolbar.py` and five `raise NotTranscribed`
#:   sites, and a raise is not one of these at all — it is the opposite, a refusal that
#:   stops. (Spelled that way round on purpose: `INLINE_MARKER` is two words and this
#:   ledger cannot say them in a row without becoming its own hit. See the parenthesis
#:   three entries up — that is **three consecutive landings** in which the author of this
#:   ledger has walked into it, #605 on the block marker, #613 on the inline one and #615
#:   on the inline one again. The halves at `:183` and `:187` are the only reason any of
#:   the three was visible, and the lesson the third adds to the first two is that knowing
#:   about the trap is not enough: #613's own paragraph warns about it and #615 read that
#:   warning and did it anyway, because the phrase is the natural English for the thing.)
#:   It deleted a `NOT_TRANSCRIBED` dict entry and that was not a site either. So a landing
#:   can move `REFUSING_DEFS` by five, add two modules, and leave every file it touched at
#:   the count it had.
#: * **`ROW_EXPOSURE` counts rows**, and it moved because one row left `MENU_GAPS`.
#:
#: #605 and #613 had the corpus falling and rising on honesty and read `ROW_EXPOSURE`
#: alongside it; this is the first landing on which the two are visibly independent — the
#: thing that moved `ROW_EXPOSURE` was a *registration*, and the thing that moved the corpus
#: was a reader finding a stale sentence three submenus away from the row that ran.
#:
#: **213 -> 214 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, a **fifteenth**
#: consecutive landing whose arriving row is the row the landing made run: `File ▸ Open Next`
#: left `next_image_opener.MENU_GAPS`, and `--rows` prints `next_image_opener 1 Open Next`.
#: One row, one module, and the module backs nothing else — the plainest instance this
#: streak has had, after two consecutive hub classes reaching all of their rows at once.
#:
#: **The corpus rose 567 -> 573 over 178 -> 179 files, and all six sites are in the new
#: module** — measured per file against the previous commit, every other file byte-flat.
#: That is the first landing in this ledger where the corpus moved **only** where the
#: landing built, and it is the exact complement of #615, where it moved only where the
#: landing did not. The six are `ij.gui.YesNoCancelDialog`'s own absences: `paint`,
#: `GUI.scale`, the six empty `WindowListener` methods, `Prefs.dialogCancelButtonOnRight`,
#: and `IJ.setKeyDown`/`setKeyUp` — a pair with no store at all in this port, which is why
#: `key_released`'s whole body is one of them.
#:
#: **And `ij1/yes_no_cancel_dialog.py` is in `--rows`' *backing no row* list**, so it adds
#: six sites and nothing to this count. #606 found that discriminator from the other side —
#: a row whose class is not its own worker is exposed on a module that is not the one naming
#: the absences — and this is the sharper form of the same fact: the module naming them
#: backs **no** row at all, because a dialog is not a menu item. A mechanism paid as a class
#: raises the corpus and cannot raise this number, whatever it unblocks.
#:
#: **214 -> 215 with [#621](https://github.com/aseeber/PyFiji/issues/621)**, a **sixteenth**
#: consecutive landing whose arriving row is the row the landing made run: `Edit ▸ Selection
#: ▸ Create Selection` left `selection.MENU_GAPS`, and `--rows` prints
#: `selection 1 Create Selection`.
#:
#: **AND IT IS THE FIRST LANDING TO ADD TWO MODULES WHERE ONE RAISES BOTH COUNTS AND THE
#: OTHER RAISES ONLY THE CORPUS.** The entry above states the discriminator as a rule — a
#: mechanism paid as a class raises the corpus and cannot raise this number — on a landing
#: that had one new module to test it against. This one has two, built on the same commit for
#: the same row: `ij1/selection.py` is the row's own backing class and takes this number to
#: 215, while `ij1/threshold_to_selection.py` is the mechanism and prints in `--rows`'
#: *backing no row* list beside `ij1/shape_roi.py`. So the rule's two halves are now
#: separated **within** one landing rather than across two, which is the only arrangement in
#: which neither half can be a property of the ticket.
#:
#: What this number cannot see, and the reason it reads 1 rather than 20: `ij.plugin.Selection`
#: backs twenty rows and nineteen of them are still `NotBuilt` with no sentence, under ADR
#: 0018 §3. A module is exposed per **registered** row, so a class transcribed for one of its
#: arguments arrives here at one-twentieth of its eventual weight. Every hub class in this
#: ledger so far (`commands 10`, `simple_commands 24`) arrived whole and could only stop
#: growing; this is the first that will keep growing for nineteen more landings without a
#: single new absence being named.
#:
#: **The corpus rose 573 -> 579 over 179 -> 181 files, and all six sites are in the three
#: files the landing wrote code in** — measured per file against the previous commit, every
#: other file byte-flat: `selection.py` 0 -> 1, `threshold_to_selection.py` 0 -> 3, and
#: `shape_roi.py` 1 -> 3. That is #620's shape again and not quite its repeat: there all six
#: were in the one new module, and here two are in a file that has existed since #548 and
#: that this landing extended by 582 lines. Between them they say the corpus follows the
#: **lines written**, not the files created — which is what separates both from #615, where
#: it followed neither and moved only in a module the landing built nothing in.
#:
#: **215 -> 216 with [#623](https://github.com/aseeber/PyFiji/issues/623)**, a
#: **seventeenth** consecutive landing whose arriving row is the row the landing made run:
#: `Edit ▸ Options ▸ Fonts...` left `simple_commands.MENU_GAPS`, and `--rows` already
#: printed it among that module's twenty-four.
#:
#: **AND THIS IS THE FIRST ONE WHERE `--rows`' OWN TOTAL DOES NOT MOVE AT ALL.** Measured
#: against the previous commit module by module: `233` before and `233` after, with **every
#: module's row count identical**. The sixteen landings above each brought a row into the
#: exposed set from outside it; this one brought nothing in. `Fonts...` was already one of
#: the 233 — `ij1/simple_commands.py` carries sites of both kinds and has backed that row
#: since #147 — and all that changed is that it stopped having a `MECHANISM_GAPS` entry to be
#: subtracted by. So what moved is the gap between this pin and its own upper bound, and the
#: pin cannot tell a row that **joined** the blind spot from one that was in it all along
#: and stopped being excused. Reading a rise as *a row joined* is right sixteen times out of
#: seventeen, which is about the rate at which a reader stops checking.
#:
#: **The corpus rose 579 -> 586 over 181 -> 182 files**, measured per file against the
#: previous commit, every other file byte-flat: `ij1/text.py` 0 -> 5 and `ij1/text_roi.py`
#: 1 -> 3. Both are files the landing wrote transcription in, which is #620's and #621's
#: shape a third time — and the third is the one that had to be *made* that shape. The first
#: draft took `ij1/roi_defaults_dialog.py` 2 -> 3 by quoting the refusal it had just retired,
#: struck through and whole; the quotation carries the inline marker, so the file stayed in
#: the corpus on a sentence the same commit made false. The entry four above counts three
#: consecutive landings walking into that trap in *this ledger*; this is the first to meet it
#: in the transcription tree, where a strikethrough is the house idiom and does not help —
#: the fix is to paraphrase, and the paraphrase says so.
#:
#: **216 -> 217 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, an
#: **eighteenth** consecutive landing whose arriving row is the row the landing made run:
#: `Image ▸ Color ▸ Show LUT` left `lut_viewer.MENU_GAPS`, and `--rows` already printed it
#: as that module's one row. So this is the **second** consecutive landing where `--rows`'
#: own total does not move — the warning one entry up, that a rise is *a row joined*
#: sixteen times out of seventeen, is now seventeen times out of eighteen and has been
#: wrong on each of the last two. The corpus is **flat at 586 over 182 files**, which is
#: the first landing in four where it does not move at all: the two new modules
#: (`ij1/lut_window.py`, `ui/lut_window.py`) are transcription that declines nothing, so
#: neither carries a site this sweep can see.
#:
#: **And writing that sentence is how this entry met the trap one line below it for a fifth
#: consecutive landing.** The first draft spelled the inline marker to say the two modules
#: have none, which puts `tools/silent_arms.py` into its own corpus on a claim about its own
#: corpus; `tests/test_silent_arms.py`'s *neither file CAN be its own hit* caught it. #605,
#: #613, #615 and #623 are the four before it, and the phrase is still the natural English
#: for the thing — which is the whole reason the property is asserted rather than trusted.
#: **217 -> 218 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, a nineteenth
#: consecutive landing whose arriving row is the row it made run — `Control Panel...`,
#: `--rows` prints `control_panel 1` — and the **third** where `--rows`' own total does not
#: move at all (233 before, 233 after). The row was already in the blind spot and merely
#: stopped being excused, which is #623's entry a second time; what is new is that the
#: published caution now reads right sixteen of nineteen times and wrong on each of the last
#: three, so *a rise means a row joined* has stopped being the common case for this pin.
#:
#: The corpus rose 586 -> **590** over 182 -> **183** files, and all four arriving sites are
#: in the two files the landing wrote: `ij1/control_panel.py` names `IJ.debugMode`'s log
#: lines and the write half of the persistence, `ui/control_panel.py` names the expanded-node
#: restore, the `upIcon` and the `ComponentListener` it does not wire. Every one of those is
#: an arm the code **takes anyway**, which is this tool's own subject and is why the module
#: is in the corpus while the row runs.
#: **218 -> 219 with [#630](https://github.com/aseeber/PyFiji/issues/630)**, a twentieth
#: consecutive landing whose arriving row is the row it made run — `File ▸ Quit`, `--rows`
#: prints `commands 10` where it printed 9 — and the **fourth** where `--rows`' own total
#: does not move at all (233 before, 233 after). So the published caution now reads right
#: sixteen of twenty times and wrong on each of the last four, and the entry above was right
#: that *a rise means a row joined* has stopped being the common case: it has not been the
#: case since #623.
#:
#: The corpus rose 590 -> **594** over 183 -> **184** files, and all four arriving sites are
#: in `ij1/imagej.py`, which had carried none at all. That module was `version()`,
#: `startup_status()` and `to_front()` — transcription that declines nothing — and the quit
#: block names four things it does not do: `Thread.setPriority` (Python threads carry no
#: priority), `IJ.getApplet()` (there is no applet), `Prefs.savePreferences` (ADR 0011) and
#: the geometry `saveWindowLocations` would have stored (the non-image window protocol is
#: `get_title()` and `to_front()`). Every one is an arm the code **takes anyway**, which is
#: this tool's own subject.
#:
#: **And the refusing bucket nearly gained its first member, which is the finding to keep.**
#: `window_manager.close_all_windows` ended on a trailing `raise` in the first draft, and
#: `_always_raises` read the whole method as a scope where *every* path raises — because it
#: walks top-level statements and an `ast.If` with no `else` is not a form it models, so
#: `if imagej.quitting(): return True` is invisible to it. The method returns on every
#: reachable path. That would have been a **false** member of a population #195 measured
#: empty, and it would have printed the `Prefs.closingAll` sentence in that docstring as
#: sitting under a refusal it is not under. The repair was in the transcription rather than
#: here — `window_manager._refuse_second_pass`, the raise moved one frame down, which is the
#: house idiom and has its own reason — but the predicate's blind spot is real and is written
#: down in that function's docstring, where the next reader of a trailing refusal will meet
#: it. `reachable` fell 43 -> 42 with the move, which is the pair working as designed: the
#: weak half followed the raise and the strong half stopped being wrong.
#:
#: **219 -> 221 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, and it is the
#: first landing in this ledger to move the count by **two** — a twenty-first consecutive one
#: whose arriving rows are the rows it made run, and the first where there are two of them.
#: `--rows` prints `selection 2 Create Selection, Select All` and `simple_commands 24`, so one
#: row arrives on each of two modules: `Select All` on `ij1/selection.py` and `Display LUTs`
#: on `ij1/simple_commands.py`.
#:
#: **`--rows`' own total moves by one where this count moves by two, and the gap is the whole
#: of what this pin measures.** 233 -> 234: `selection` goes 1 -> 2 and `simple_commands`
#: stays at 24, because `Display LUTs` did not *arrive* on that module — it moved from its
#: `MENU_GAPS` half to its `MENU_ROWS` half, which `--rows` counts together and this count
#: does not. So a fifth consecutive landing where a rise is not *a row joined the blind spot*;
#: here half of the rise is a row that was already on the module and had a sentence excusing
#: it, which is the same shape #623 found and the first time both halves have appeared at once.
#:
#: **The corpus rose 594 -> 607 over 184 -> 185 files, and one file went DOWN** — measured per
#: file against a worktree at `origin/main`. Up: `ij1/functions.py` 10 -> 18, `ij1/toolbar.py`
#: 0 -> 2 (the new file), `ij1/color_picker.py` 5 -> 6, `ij1/ij.py` 3 -> 4,
#: `ij1/image_plus.py` 12 -> 13, `ij1/selection.py` 1 -> 2. Down: `ij1/window_manager.py`
#: 8 -> **7**, because `WindowManager.getImageCount`'s absence sentence described a count this
#: landing had to build — `:133-139` counts windows, the batch table *and* a temp current
#: image, and `getImage:240` tests it before the batch lookup at `:242`. A corpus that falls
#: on one file while rising on six is what a landing looks like when it pays an absence it did
#: not set out to pay, and nothing in the aggregate figure says so.
#:
#: **THE CORPUS RISES 607 -> 612 OVER 185 -> 186 FILES WITH
#: [#628](https://github.com/aseeber/PyFiji/issues/628) AND THIS COUNT DOES NOT MOVE**, which
#: is the first landing in this ledger's run where the two part company in that direction.
#: `--rows`' own total is flat at 234 as well. All five arriving sites are on one file,
#: `ij1/jpeg_writer.py`, measured per file — `ij1/file_saver.py` holds at 3 and
#: `ij1/png_writer.py` at 2 across a landing that edited both.
#:
#: **The module that carries the sites is not the module the row is registered on**, and that
#: is the whole of the gap. `Jpeg...` is an argument of `ij.plugin.filter.Writer`, so
#: `executer` registers it from `ij1/writer.py`'s `MENU_ROWS`; `ij1/jpeg_writer.py` is
#: `ij.plugin.JpegWriter`, which no menu row names and which `--rows` therefore files under
#: *backing no row*. So five sites arrive on a module whose row exposure is zero and can only
#: ever be zero. `ij1/writer.py` itself carries not one site of either marker and is not in
#: the 186: its refusal sentences are *derived* from `PATH_ARMS` rather than written, which is
#: the arrangement that has let nine arms leave that module without anybody deleting a
#: paragraph, and which also makes it invisible to a sweep that reads prose.
#:
#: That is worth separating from #612's reading. There `Display LUTs` crossed from
#: `MENU_GAPS` to `MENU_ROWS` on `simple_commands` and the count moved because that module
#: carries sites of its own. Here the crossing happens on a module with none and the
#: declarations land on a module with no rows, so a landing can add five and expose nothing.
#: **A rise in the corpus and a rise in this count are not the same event** and this is the
#: first landing to show them apart.
#:
#: **And the first draft of this very paragraph tripped the sweep on its own source**, which
#: is the hazard `test_neither_marker_is_spelled_in_this_file_or_in_the_tools_source` exists
#: for and the third instrument in this tree to meet it after `prose_pins` and
#: `range_citations`. It said *carries no ‹inline marker›* in as many words. A ledger entry
#: about a sweep cannot quote the sweep's own vocabulary, so this one describes the markers
#: and never spells them. **The draft's figures were wrong for a second reason the same
#: staging exposed**: this corpus is `git ls-files`, so an untracked module contributes
#: nothing, and every reading taken before `git add` reported 607 over 185. Green before the
#: commit means nothing here, for the same mechanism as the marker.
#:
#: So the honest reading is the one the entries above kept hedging towards: this pin measures
#: *rows on modules that happen to explain themselves in prose*, and a landing whose modules
#: explain themselves in a table is outside it. A flat reading here is not evidence that
#: nothing was exposed.
#:
#: **221 -> 222 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, a twenty-second
#: consecutive landing whose arriving row is the row it made run: `Calibration Bar...`
#: crosses from `calibration_bar.MENU_GAPS` to its `MENU_ROWS`, and that module carries one
#: site, so `--rows` files it at exactly 1. `--rows`' own total does not move with it — 234
#: before and 234 after, derived by summing the per-module counts rather than read off the
#: entry above — so the published caution is right **seventeen times in twenty-two**, and
#: this is the **fifth** divergence rather than a fifth consecutive one. The first draft of
#: this paragraph wrote both figures the other way, on the reading that the four entries
#: above ran up to this landing; #612 sits between them and is the one landing in the last
#: six where the two totals *did* move together. A streak is a claim about the entries in
#: between, and it is the one kind of claim a ledger of this shape makes easiest to get
#: wrong.
#:
#: The corpus is 612 -> **613 over 186 files, and the one arriving site was written
#: deliberately to be here.** `text_roi.draw_text`'s account of `Roi.nonScalable` is the only
#: thing this landing declared that a sweep can check: it is an ij1 field with no counterpart
#: in this port *and* no producer, so the paragraph says which arm the code takes instead —
#: which is exactly the contract. The three other absences the same docstring names are
#: **raises** (a rotation, a magnification, an unmeasured width), and a raise is checked by
#: the test that drives it rather than by this. That split is the tool's own design working:
#: the sweep is for the things nothing else can see, and a landing that turns four absences
#: into three refusals and one declaration should move this count by one.
#:
#: `--check`'s *can raise* bucket goes 49 -> **50** with it and the *always raises* bucket
#: stays **0**, which is #630's finding holding for a sixth landing: that population has had
#: no live specimen in over 400 tickets, and a new site inside a method with four raises
#: above and below it still does not make one, because `_always_raises` walks top-level
#: statements and a guarded raise is not a form it models.
#:
#: **222 -> 223 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, a twenty-third
#: consecutive landing whose arriving row is the row it made run: `Open as Panel` crosses
#: from `simple_commands.MENU_GAPS` to its `MENU_ROWS`, which is #612's case on the same
#: module. `--rows`' own total is **flat at 234** for the second landing running, so the
#: published caution is right seventeen times in twenty-three and this is the **sixth**
#: divergence — and the two divergences in a row are the first pair this ledger has had.
#:
#: **The corpus falls 613 -> 612 over 186 files, and it is the first fall this count has
#: taken on a landing that made a row run.** Every previous landing of that shape left the
#: corpus flat or raised it, because a row running usually means a new module explaining
#: what it still does not do. Here the arriving row's module *deleted* a sentence —
#: `simple_commands.NOT_TRANSCRIBED["opencp"]`, whose subject was a preference write — and
#: wrote no absence in its place, because there is no absence left to write. A sentence that
#: named a **ruling** leaves nothing behind when the ruling moves, where a sentence that
#: named a missing method usually leaves a narrower one.
#:
#: `--check`'s *can raise* bucket goes 50 -> **47** and the *always raises* bucket stays
#: **0**, which is #630's finding holding for a seventh landing. The three are the two
#: `ij1/control_panel.py` methods whose docstrings used to sit inside a scope with a reachable
#: raise and no longer do (`save_properties`, `record_geometry`) and `open_control_panel`,
#: which stopped calling `refuse`. **A fall of three in that bucket on a landing that added
#: one raise is the clearest reading it has given**: the bucket counts sites *in* a scope
#: that can raise, not raises, so building three methods out of a refusal moves it three
#: times as far as building a fourth into one.
#:
#: **223 -> 224 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, a twenty-fourth
#: consecutive landing whose arriving row is the row it made run: `ImageJ Properties`
#: crosses from `java_properties.MENU_GAPS` to its `MENU_ROWS`, and the entry above's shape
#: repeats exactly one landing later on a different module. `--rows`' own total is **flat at
#: 234** for the third landing running, which is a **seventh** divergence and the first
#: triple — so the published caution is right seventeen times in twenty-four, and three
#: consecutive divergences is now longer than any run of agreements this ledger has recorded
#: since #612.
#:
#: **The corpus falls 612 -> 610 over 186 files**, and it is the first fall of **two** this
#: count has taken. The entry above records the first fall at all and explains it: a
#: sentence naming a **ruling** leaves nothing behind when the ruling moves. Both of these
#: are that again — `java_properties`' refusal paragraph and `system_properties`' *"Do not
#: iterate it"* paragraph were one absence stated twice from two ends, which is exactly what
#: the old `java_properties` docstring claimed about them (*"this module is the same ruling
#: arriving at the reading end"*). So a pair of sentences written as a pair left as a pair,
#: and the count that could not see they were one thing going in could not see it coming out
#: either.
#:
#: `--check`'s *can raise* bucket is **flat at 47** and the *always raises* bucket stays
#: **0**, an eighth landing. Flat is the finding here rather than a non-event: the def that
#: left (`java_properties._refuse`) carried none of this sweep's own marked absences in its
#: docstring, and the two paragraphs that left sat at module level, which is not a scope that
#: raises. A landing can delete a whole-body refusal and both of these buckets will not
#: notice.
#:
#: **224 -> 225 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, and it is
#: the ordinary rise after two landings of falls: `Monitor Memory...` left
#: `MECHANISM_GAPS` and `ij1/memory_monitor.py` kept every absence it marks -- `:55-60`'s
#: three listener installs, `PlotCanvas.update`, `createImage`'s null, the two `DROPPED`
#: entries and the rest. So the module that stopped refusing still marks absences, and
#: its one row is now in the blind spot this count is for.
#:
#: **What makes it worth a line is the contrast with the two falls above.** #649 and
#: #648 each *deleted* a module's absence paragraph, because a sentence naming a ruling
#: leaves nothing narrower behind when the ruling lands. This row also landed on rulings
#: -- two of them -- and its absences are **not** about the rulings: they are AWT
#: statements with no Qt counterpart. A ruling-shaped refusal leaves nothing behind and
#: a ruling-shaped *row* can still leave a dozen things behind, which is the distinction
#: those two entries could not draw from their own evidence.
#:
#: **225 -> 226 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, the same
#: mechanism a second landing running: `Benchmark` left `MECHANISM_GAPS` and
#: `ij1/benchmark.py` keeps every absence it marks — `:35-38`'s delegate arm to
#: `ij.plugin.filter.Benchmark`, which is a class this port has no line of and which the
#: module raises `NotTranscribed` by the name of. So the module that stopped refusing *as a
#: row* still refuses inside one, and its one row is now in the blind spot this count is for.
#:
#: **And it is the clearest specimen this pin has had of why the blind spot is real.** The
#: row runs, `command_survey` partitions it under `runs`, and a 512x512 24-bit current image
#: still sends the click somewhere this port cannot follow — `Benchmark.java:36` delegates to
#: a different class in a different package. Neither specimen of `command-effects.tsv:400`
#: takes that arm (64x64x17 8-bit and 96x64x16 16-bit), so no cell grades it and no refusal
#: names it. That is exactly the shape `ROW_EXPOSURE` counts and exactly the shape nothing
#: else in this tree would report.
#: Batch 2026-11-13 (pilot brief P1): `Select None` now runs and joins the exposed rows, 226 -> 227.
#: Batch 2026-11-15 (B5): `Selection` (+5), `ImageInfo` (+1), `RGBStackConverter` (-1) -> 227 -> 232.
#: Batch 2026-11-18 (B6): `Selection` (+12 bar rows), `OverlayCommands` (+1 `Overlay Options...`) -> 232 -> 245.
#: Batch 2026-11-22 (B11): `Startup Macros...` left `MECHANISM_GAPS` (`B11-1`) and joined exposed rows -> 245 -> 246.
#: Batch 2026-11-27 (B22): `Install... ` (`B22-1`) and `Print...` (`B22-2`) left `MECHANISM_GAPS` and joined exposed rows -> 246 -> 248.
#: PR #660 (#652): `Threads` left `MECHANISM_GAPS` under ADR 0018 R1 and joined exposed rows (`DROPPED` / not-transcribed docstring section) -> 248 -> 249.
#: Batch 2026-12-01 (B27-4): `Straightener` retired `SPLINE_ABSENT` as wide-line straightening landed -> 249 -> 248.
#: Batch 2026-12-03 (B31): `Calibrator` (`CALIBRATE_ABSENT`), `FFTCustomFilter`/`ZAxisProfiler` (`NOT_TRANSCRIBED`), `Filters3D`, `BatchProcessor`/`BatchMeasure`, `ChannelSplitter`, `RoiEnlarger` retired absent pins -> 248 -> 247.
#: Batch 2026-12-04 (B33): `ThresholdAdjuster`, `ContrastAdjuster`, `HistogramPlot`, `GelAnalyzer`, `Analyzer`, `ParticleAnalyzer`, `ProfilePlot`, `StackLabeler`, `SurfacePlotter`, `Clipboard`, `Concatenator`, `FolderOpener` retired named-absence pins -> 247 -> 239 (543 absences over 177 files).
#: Batch 2026-12-05 (B34): `Filler`, `Histogram` (now `{}`), `MontageMaker`, `Selection` retired docstring pins -> 239 -> 238 (537 absences over 174 files).
#: Batch 2026-12-05 (B35): retired 3 net ROW_EXPOSURE pins across `B35-1`..`B35-4` -> 238 -> 235 (529 absences over 170 files).
#: Batch 2026-12-06 (B36): retired 3 net ROW_EXPOSURE pins across `B36-1`..`B36-8` -> 235 -> 232 (507 absences over 166 files).
#: Batch 2026-12-06 (B37): retired 1 net ROW_EXPOSURE pin across `B37-1`..`B37-8` -> 232 -> 231 (501 absences over 164 files).
#: Batch 2026-12-09 (W1-W3): retired 2 net ROW_EXPOSURE pins across waves 0-3 -> 231 -> 229 (500 absences over 163 files).
ROW_EXPOSURE = 229

#: How many raw `stale` candidates each gate rejects over the live tree. #226's rule: a pin
#: resting at zero needs a positive control, and a gate is only known to work where something
#: is still walking into it. If one of these falls to zero the gate has no specimen and the
#: clause it protects has quietly become an assertion about nothing.
#:
#: **`subject` went 8 -> 9 with [#288](https://github.com/aseeber/PyFiji/issues/288)**, and
#: the new rejection is the gate's own shape rather than a new one:
#: `overlay_commands.py`'s item on `ij.gui.RoiProperties` names `IJ.altKeyDown()` in its
#: reason and the module calls `alt_key_down()` live. The live call is the *guard the absence
#: sits behind*, which is the largest single family this gate rejects -- an item that says
#: *"this call is missing, and here is the test that keeps PyFiji from reaching it"* names two
#: calls and is about one.
#:
#: **It was briefly 10 in that ticket's own working tree**, and the second candidate went away
#: for a reason worth recording rather than for a rewording: `OverlayCommands.remove`'s
#: `ic.setShowAllList(null)` was first transcribed as `if imp.get_canvas() is not None: pass`,
#: which called the guard live and put its item here. The line went, because a guard whose
#: whole body is absent decides nothing -- so a candidate arriving at this gate was, that once,
#: a reading worth taking rather than a false positive to pin.
#: **`subject` went 9 -> 10 with [#358](https://github.com/aseeber/PyFiji/issues/358)**, and
#: the new rejection is a family this gate had not had a specimen of: a **name collision
#: between two ij1 classes**, not a guard and not an overload of one method.
#: `image_statistics.py:107` names `ImageStatistics.getHistogram()` — a `long[]` reader
#: nothing in PyFiji calls — while the same module transcribes
#: `ImageProcessor.getHistogram()` live as `get_histogram`. Two classes, one method name,
#: different return types and different jobs, so the absence sentence is true and the live
#: call is a different method entirely. The bolded lead names `longHistogram`'s readers,
#: which is what rejects it, and that is the gate doing exactly its job on a sentence no
#: rewording would make less ambiguous — the ambiguity is ij1's.
#:
#: The same edit briefly put a second candidate on `bounded`, from `:104`'s neighbouring
#: bullet: the four-line window reached forward into this sentence and attributed it to
#: `IntProcessor`. It went away when the sentence was corrected — it had said
#: *"`getHistogram()`'s `double[]` overload"*, which is two mistakes about ij1 in one
#: clause (the `double[]` reader is `ImageStatistics.histogram()` at `:296`, and ij1's own
#: field comment calls it `hIstogram()`, a method that does not exist). So one of the two
#: candidates was a false positive to pin and the other was **a factual error this gate
#: found** — which is #226's argument for a positive control arriving from an angle the
#: pin's own docstring does not claim: a gate kept live for its specimens turned out to
#: read prose closely enough to catch a wrong one.
#: **10 -> 9 with [#426](https://github.com/aseeber/PyFiji/issues/426), and the specimen was
#: not lost — it was paid.** `subject`'s tenth was `polygon_filler.py:94`, the bullet naming
#: *"The float arm of `buildEdgeTable`"* as absent; `Edit > Fill` on a wide straight line is
#: `Roi.convertLineToArea`, which needed that arm, so the bullet went and the candidate with
#: it. That is the direction this pin is *supposed* to move in, and it is worth separating
#: from the direction it must not: a gate that stops rejecting because an absence was built
#: is a tree getting better, and one that stops rejecting because a docstring was reworded is
#: this tool going blind. The two are indistinguishable in the number, which is why the
#: entry says which one this was.
#: **`subject` went 9 -> 10 with [#318](https://github.com/aseeber/PyFiji/issues/318)**, and
#: the new rejection is a family this gate had not had a specimen of either: the reason names
#: **the raise that makes the subject unreachable**. `overlay_labels.py:117`'s item is
#: *"`:37-43`, the five copies onto `defaultOverlay`"* and its reason says they sit below
#: `showDialog()` -- which that module transcribes live as `show_dialog`, because
#: `show_dialog` is where the row refuses. So the live call is not the guard the absence sits
#: behind (#288's family) and not a same-named method of another class (#358's); it is the
#: one statement that guarantees the absence can never be reached, and a bullet about an
#: unreachable block has nowhere else to point at what makes it unreachable.
#:
#: Pinned rather than reworded, and the rewording was available: *"below the raise"* would
#: have named no call and slipped the gate. #426's entry is the argument against taking it --
#: a gate that stops rejecting because a docstring was reworded is this tool going blind, and
#: the sentence is more useful naming the method.
#:
#: **`corrected` went 1 -> 2 with [#527](https://github.com/aseeber/PyFiji/issues/527), and
#: it is the first time this gate has been *reached for* rather than found.** The site is
#: `image_plus.py`'s `processor()`, whose four-item `BLOCK_MARKER` list opened with
#: `ip.setRoi(roi.getBounds())` and the reason *"PyFiji has no processor-level ROI"*.
#: (Named by the constant rather than spelled, because this file is inside its own corpus
#: and `tests/test_silent_arms.py` asserts that it cannot be its own hit — the trap #241
#: and #235 both fell into, caught here by the suite rather than by review.)
#: Building `ImagePlus.paste`'s non-rectangular arm made this module a live caller of
#: `image_processor.set_roi`, so the sentence went stale in the one direction this tool
#: exists to print -- and the fix is the strike rather than a deletion, because the
#: statement really is still skipped and only the *reason* was wrong: the rectangle is a
#: parameter in this port, not an absence. That is what the gate is for, and the entry
#: beside it (#358's) was a candidate somebody noticed; this one is a candidate the tool
#: printed and the ticket discharged in the same hour.
#: **`bounded` went 5 -> 6 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, and
#: the new rejection is the gate's own definition arriving from an unusual direction: the
#: item is `show`'s block-marker note about `RoiManager.getInstance()` (the marker is spelled
#: by `BLOCK_MARKER` and never written out here, for this file's own reason), and the
#: `getCanvas()` the window picked up is in the *following* sentence — a contrast with
#: `remove`, which that ticket then built. So the window overran the item, which is exactly
#: what `bounded` is for, and the sentence it overran into is one #526 had to correct for a
#: different reason: it said `remove`'s guard reaches *"a field that canvas has not got"*,
#: and `ImageCanvas.show_all_list` arrived four hundred lines away in the same commit.
#: **The gate rejected a candidate that was pointing at a real defect**, which is worth
#: recording rather than smoothing over: a rejection is a statement about the *marker's
#: scope*, never about the sentence being true.
#:
#: **[#537](https://github.com/aseeber/PyFiji/issues/537) moved both of those gates at once
#: and in opposite directions, `bounded` 6 -> 5 and `corrected` 2 -> 4 — one ticket, three
#: rejections, one module.** All three are `ij1/overlay_commands.py` and all three are the
#: ROI Manager landing underneath sentences written when it was absent:
#:
#:     -1 bounded     `show`'s block marker is gone, so its window has nothing to overrun
#:     +2 corrected   two struck `getInstance()` spans, in the module docstring and `hide`
#:
#: **The fall is this gate's first, and it is the entry directly above being discharged.**
#: #526 recorded that rejection as *the gate rejecting a candidate that was pointing at a
#: real defect*; what resolved it is not a reworded sentence but a **built method** — the
#: marker that hosted the overrun named `RoiManager.getInstance()`, #537 built it, and the
#: marker was deleted with the absence it announced. So a `bounded` rejection can end three
#: ways and this tool has now seen two: a window that was always wrong stays wrong (the four
#: `plugin_filter_runner` and `url_opener` entries, pinned since #195), and a window around
#: an absence disappears when the absence is paid. The third — a sentence reworded to fit
#: its window — is the one #426's entry argues against taking.
#:
#: **The rise is the gate working exactly as #527 reached for it**, twice over, and both
#: times on a sentence whose subject is a *class* rather than a statement: `ij.plugin.frame.
#: RoiManager`'s absence was declared in the module docstring and again in `hide`, and the
#: landing struck both and named the ticket. That is the second time `corrected` has been
#: reached for deliberately and the first time one ticket has reached for it twice — which
#: is the honest reading of why this pin is a count and not a list: three rejections moved,
#: two ways, and the only thing they have in common is the commit.
#: **`corrected` went 4 -> 5 with [#538](https://github.com/aseeber/PyFiji/issues/538)**, and
#: the fifth is the first of the five that is a plain **discharge** rather than a repair:
#: `ij1/color_picker.py`'s bullet for `IJ.notifyEventListeners(COLOR_PICKER_CLOSED)` is
#: struck through because the statement **got built**, where #358's was a note somebody
#: noticed, #527's was a correct absence with a wrong reason and #537's two were a class
#: arriving under sentences written while it was absent. The strike idiom now has three
#: distinct causes sitting in one gate, which is the honest reading of what it marks: *a
#: sentence that was true when written and is not now*. This tool cannot tell the three
#: apart, so the gate's number is a count of corrections made and not of defects avoided.
#: That ticket's own `stale` finding was printed by this tool against the commit that caused
#: it: the module named the notification absent at `:93` and called it live at `:601`.
#: **`corrected` went 5 -> 6 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, and
#: the sixth is a **second** plain discharge — `ij1/profiler.py`'s paragraph naming
#: `setPlotMaker()`, `show()` and the `"Label"` write as unreachable, struck through because
#: `ij.gui.ProfilePlot` and `ij.gui.Plot` landed and `run:24-28` now runs whole. What makes it
#: worth a line rather than a bump is that this tool **printed the `stale` finding first**:
#: the landing called `set_plot_maker()` live at `:283` under a docstring that still named it
#: absent, and the clause caught it inside the session that caused it — the third time that
#: has happened (#538's was the second), and the only evidence this gate's number is anything
#: but a tally.
#: **`subject` went 10 -> 11 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, and
#: the eleventh is the gate's plainest specimen yet: `ij1/gif_writer.py`'s item about the
#: transparency setters leads with `setDispose`, `setFrameRate`, `setQuality` and
#: `setTransparent`, and then *explains* why they are unreachable — *"`Prefs.getTransparentIndex()`
#: supplies `-1`"*. `prefs.get_transparent_index` is a live call of that module (`GifWriter`
#: reads it in its constructor), so the raw candidate fires on a method the sentence names
#: only to say the absence is **conditional on it**. The lead has the subject; the live call
#: is the condition. That is the whole distinction this gate encodes, arriving for once with
#: no ambiguity about which of the two it is.
#:
#: **`subject` went 11 -> 12 with [#621](https://github.com/aseeber/PyFiji/issues/621)**, on
#: `ij1/shape_roi.py:70` — the struck half of a correction whose lead lists seven parser
#: methods and whose successor says four of them landed. `shape_to_roi` is now a live
#: function of that module, so the raw candidate fires on a method the sentence names in
#: order to say it is **no longer** absent. The gate reads the lead and the lead is the
#: subject, which is right; what the specimen adds to the eleven before it is the first case
#: where the sentence is a *historical* one rather than a conditional one, so the gate is
#: now doing two jobs under one name and that is worth a reader's suspicion.
#:
#: **ALL FOUR GATES MOVE ON [#612](https://github.com/aseeber/PyFiji/issues/612)**, which has
#: not happened before, and the cause is one landing writing absence sentences about **arms of
#: methods it was building**. Twelve macro built-ins arrived together with
#: `ImagePlus.setRoi` and `Toolbar.setForegroundColor`, and each one's docstring names the arm
#: it does not take beside the arm it does — which is exactly the population these four gates
#: exist to keep out of the `stale` list.
#:
#: `arity` **0 -> 2, and the gate has live specimens for the first time**; the paragraph below
#: is its own account. `bounded` 5 -> 8, `corrected` 6 -> 7 and `subject` 12 -> 13 are the same
#: shape on the other three rules: `setColor`'s one-argument arm, `setBatchMode`'s `"hide"`
#: arm, `ColorPicker.update`'s body, `getWindow` named as a condition rather than a subject.
#: **No gate rejected a candidate that was pointing at a real defect** — the two that were,
#: in `ij1/ij.py`, this tool printed as `stale` and they were corrected on the same commit.
#:
#: **`arity` 2 -> 3 with [#636](https://github.com/aseeber/PyFiji/issues/636), and the third
#: specimen is a different KIND from the two below it.** Those two are *the port built one
#: overload of a Java method and not another*, which is the population the paragraph under
#: `GATED` works out this gate exists for. This one is a **cross-class name collision**:
#: `text_roi.draw_text`'s account of `Roi.nonScalable` names ij1's two writers of it, and one
#: of them is the macro `setFont(..., "nonscaled")` at `Functions.java:3185-3197` — four
#: arguments in ij1, spelled with two here, against `text_roi.set_font`, which is
#: `TextRoi.setFont` and takes four. Same camel name, same module, two unrelated classes.
#:
#: The gate rejects it and the gate is right: the sentence is true, the method it names is
#: refused where it lives (`functions.py`), and nothing is stale. But the rejection is
#: reached by a route the three gates above it do not model — `bounded`, `corrected` and
#: `subject` all ask about the **prose**, and this one is the first to be decided by the
#: accident that the module writing the sentence happens to define a same-named function for
#: a different ij1 class. So the published warning on this pin (*one that starts rejecting
#: more has begun hiding a defect*) is answered rather than ignored: it rejected one more,
#: the one more was checked by hand against both `Functions.java` and `TextRoi.java`, and it
#: is a true sentence about an absent field. What a reader should take from 3 rather than 2
#: is that the gate's population is **wider than a transcription landing** — a prose edit
#: alone can enter it.
#: **`corrected` 7 -> 9 with [#638](https://github.com/aseeber/PyFiji/issues/638), and both
#: specimens are this landing's own corrections**, which is the first time that gate has
#: grown by two on one commit. `benchmark.py:76` strikes `IJ.setAutoThreshold` because #555
#: built the arm the row takes; `plugin_filter_runner.py:113` strikes `Roi.getMask()` for
#: the polygon family because #638 built it. A struck clause with a ticket number beside it
#: is what this gate is for, and the pair is the population behaving exactly as designed.
#:
#: The published warning (*one that starts rejecting more has begun hiding a defect*) is
#: answered rather than ignored: the two extra rejections were read by hand, both are
#: historical sentences kept as history, and the other three gates did not move at all —
#: `bounded` 8, `subject` 13, `arity` 3. **What is worth a reader's suspicion is the
#: concentration**: a gate that grows only when a landing writes corrections will be at its
#: least discriminating on exactly the commits that change the most prose.
#: **`bounded` 8 -> 9 AND `corrected` 9 -> 10 WITH
#: [#642](https://github.com/aseeber/PyFiji/issues/642), AND THE TWO SPECIMENS ARE THE SAME
#: WORD IN THE SAME FILE TWO LINES APART.** `plugin_filter_runner.py:137` is a struck bullet
#: — `~~roi.endPaste() (:56) — the clipboard, which PyFiji has none of.~~ BUILT AT #642` —
#: and `roi.end_paste` became a live call of that module on the same commit, so the raw
#: candidate fires. The gate reads the strike and the ticket number and calls it `corrected`,
#: which is right. The **other** one is `:135`, the `ip.setLineWidth` bullet above it, which
#: does not spell `endPaste` anywhere in its own text: `WINDOW` runs past the end of that item
#: into this one, catches the word, and `bounded` rejects it for not being in the item.
#:
#: So one edit of one bullet moved two gates, and the pair is the clearest statement this
#: ledger has of what separates them: `corrected` is about an item that **says** the thing is
#: built, and `bounded` is about an item that does not say anything at all because the text
#: belongs to its neighbour. The published warning on these pins (*one that starts rejecting
#: more has begun hiding a defect*) is answered rather than ignored — both extra rejections
#: were read by hand against `Roi.java:1770-1777` and `PlugInFilterRunner.java:56`, the
#: transcription is live at `plugin_filter_runner.py:406-408`, and nothing is stale.
#:
#: **What is worth a reader's suspicion is the overrun.** #638 above noted that `corrected`
#: is least discriminating on the commits that change the most prose; this adds that
#: `bounded`'s population is partly an artefact of where `WINDOW` happens to stop, so a
#: landing that lengthens a bullet can move it without writing a single new absence. The two
#: gates that did not move are `subject` 13 and `arity` 3.
#:
#: **`corrected` 10 -> 9 with [#657](https://github.com/aseeber/PyFiji/issues/657)**,
#: and it is the first fall this gate has taken. The published warning is the other
#: direction (*one that starts rejecting more has begun hiding a defect*) and says
#: nothing about a fall, so it is read here rather than waved through: the candidate
#: that stopped being rejected is `raster_painter._bresenham`'s half-integer paragraph,
#: which said the step was refused and now says it was measured. The item no longer
#: claims the thing is unbuilt, so there is nothing for `corrected` to correct -- the
#: absence left the corpus rather than the gate letting it through.
#:
#: That is the gate working, and it is also the reading #638's entry above asked for:
#: `corrected` is about an item that **says** the thing is built, so an item that stops
#: saying the thing is *unbuilt* leaves by the front door. The three gates that did not
#: move are `bounded` 9, `subject` 13 and `arity` 3.
# Batch 2026-11-15 (B5): `subject` 13 -> 12 (`OverlayCommands.addSelection` / `RoiProperties` landed).
# Batch 2026-11-24 (B17): `bounded` 9 -> 8 (`Functions._drawing_color` retired its absence bullet for `setColor(n)` when 1-arg `setColor(double)` landed in B17-1).
# Batch 2026-11-27 (B23): `subject` 12 -> 11 (`overlay_labels.py` retired its `showDialog()` unreachable-block bullet when `OverlayLabels` landed in B23-1 / #650).
# Batch 2026-11-27 (B25): `bounded` 8 -> 9 (shortening `Functions` docstring `CompositeImage.getChannelLut` bullet at `functions.py:66` in B25-2 lets `WINDOW = 4` reach `imp.getWindow()` in the next bullet at `:68`, per `:2870`).
# Batch 2026-12-03 (B30): `subject` 11 -> 10 (`curve_fitter` / `line_graph_analyzer` / `stack_converter` / `roi_manager` retired absence bullets on landing).
# Batch 2026-12-04 (B33): `bounded` 9 -> 10, `subject` 10 -> 9, `arity` 3 -> 2 (`B33-1..4` retired `stack_labeler`, `threshold_adjuster`, `contrast_adjuster`, `gel_analyzer`, `recorder` bullets).
# Batch 2026-12-05 (B34): `bounded` 10 -> 9, `arity` 2 -> 1 (`Functions.drawString` 4-arg arm and `Filler` / `HistogramWindow` / `Roi.update` bullets retired in B34-1..3).
# Batch v0.5.0: `corrected` 9 -> 10 (`results_table.py:157`'s `addValue(int,double)`/`setHeading` bullet struck citing `#508`, since both landed in `#508`).
GATED = {
    "bounded": 9,
    "subject": 9,
    "corrected": 10,
    "arity": 1,
}

#: `arity` **had no live specimen for its whole life and has two as of
#: [#612](https://github.com/aseeber/PyFiji/issues/612)**. The paragraph below was written
#: about a gate pinned at zero — *"one edit of another module away from being live"* — and
#: that edit arrived as a ticket that built `ImageProcessor.drawString`'s three-argument
#: arm and `ImagePlus.setRoi` while naming their four-argument and processor-level
#: namesakes absent. The near misses below are kept: they are still near misses, they are
#: still what tells a reader the gate is two rules deep, and the live pair does not replace
#: them because `subject` rejects both of those one gate earlier.
#:
#: **What the two live specimens add is the thing the fixture could not say**: the gate's
#: real population is *a port that has built one overload of a Java method and not
#: another*, and nothing produces that except a transcription landing. A gate with no
#: specimen for 400 tickets is not a gate nobody needs; it is a gate whose population the
#: campaign had not reached.
#:
#: **It was one citation until [#426](https://github.com/aseeber/PyFiji/issues/426) and that
#: was a defect of its own.** The named near miss was `polygon_filler.py:94` — the bullet
#: calling the float arm of `buildEdgeTable` absent — and #426 **built** that arm, so the
#: bullet went, the candidate went, and `test_the_arity_near_miss_still_exists...` failed for
#: the best possible reason. A reader's aid pinned to one site is a reader's aid that dies the
#: first time the tree improves at that site.
#:
#: So it is two now, and both are **measured** rather than argued: each one's live function
#: really does take a different number of arguments than the item spells, so each really
#: would be rejected here if `subject` did not reject it one gate earlier.
#:
#:     image_statistics.py:107   getHistogram()   spelled 0 args, get_histogram takes 3
#:     maximum_finder.py:175     findMaxima(...)  spelled 2 args, find_maxima takes 10
#: **`:107` -> `:115` with [#392](https://github.com/aseeber/PyFiji/issues/392)**, and the
#: bullet is the same bullet: that ticket added a paragraph to `image_statistics.py`'s header
#: about which of the two `LIMIT` paths still refuses, and eight lines above a pinned line
#: number move it. Pinning a reader's aid by `path:line` costs exactly this maintenance and
#: buys the assertion below, which walks the candidate all the way down; the #426 entry above
#: records the other way such a pin dies, which is the site being improved out of existence.
#:
#: **`:115` -> `:127` with [#518](https://github.com/aseeber/PyFiji/issues/518)**, the same
#: bullet a second time and twelve lines this time: that ticket paid `CENTROID` and added a
#: paragraph to the same header about the option word being the price. **Two moves, both
#: from a header paragraph above the bullet, and neither from anything about the bullet** —
#: which is the maintenance the entry above priced, now with a second data point and a
#: direction. The sentence this aid points at has not changed since it was written; what
#: changes is how much prose sits above it, and that grows with every ticket that touches
#: the module. A pin by `path:line` into a file whose header is a ledger will move on most
#: landings in that file, and the assertion below is worth it only because it walks the
#: candidate all the way down rather than matching the line's text.
#: **`maximum_finder.py:175` -> `:157` (batch 2026-11-14, B3-5)**: transcribing
#: `LIST` and `COUNT` updated the header prose above the static-array bullet, shifting
#: that bullet up 18 lines.
#: **`image_statistics.py:127` -> `:125` (batch 2026-12-03, B31-2)**: shortening the `cTable`
#: bullet above `longHistogram` shifted that bullet up 2 lines.
#: **`maximum_finder.py:157` -> `:141` (batch 2026-12-03, B32-1 & closeout)**: retiring the
#: `saveRoi`/`useMinThreshold`/`invert` bullet above static arrays shifted that bullet up 16 lines.
ARITY_NEAR_MISSES = ("src/pyfiji/ij1/image_statistics.py:125",
                     "src/pyfiji/ij1/maximum_finder.py:141")

#: Sites whose item text the boundary rules could not separate, pinned by file with the shape
#: that beats them. `ij1/__init__.py` is a **column-aligned index**: a module name at column 4
#: and its description indented under it, with no blank line between entries, so a paragraph
#: walk folds the whole table and four entries carrying the inline idiom come back with one
#: item between them. It is a third list form beside the bullet and the sentence, and it is
#: named rather than built because the error runs in the SAFE direction -- a too-wide item makes
#: `bounded` more permissive, so a real defect there would still be printed. What is lost is
#: precision, not coverage. Building `_column_entry` is what would fix it, and the pin is what
#: says whether anybody needs to.
#:
#: **4 -> 5 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, and it is the first
#: movement this pin has had: one module arrives in that index (`image_roi.py`) and its entry
#: carries the inline idiom, so the paragraph walk folds a fifth one into the table's single
#: item. Nothing about the boundary rules changed and no new shape appeared -- which is what
#: the pin is for, and is why it reads as a **5** here rather than as a finding. The answer to
#: *does anybody need `_column_entry`* is now "it costs one line of this file per module added
#: to a 59-entry hand-written index", which is the honest price and is still not urgent.
COLLIDING_ITEMS = {"src/pyfiji/ij1/__init__.py": 5}

#: A candidate the derivation cannot rule on, named with the reading that settles it, in the two
#: directions `bullet_citations.RULED` uses: growing is a new uncorrected site, shrinking is a
#: fix whose pin nobody moved.
#: **THE FIRST MEMBER OF THIS TABLE EVER PAID, [#638](https://github.com/aseeber/PyFiji/issues/638).**
#: It was `src/pyfiji/ij1/plugin_filter_runner.py`, pinned at 1 since #195, with the ruling
#:
#:     the absence is scoped to `Roi.getMask()` FOR THE POLYGON FAMILY and the live
#:     `get_mask()` is `oval_mask.get_mask`, serving the oval arm the same item says was
#:     built; `mask_of` raises `NotTranscribed` for the family the sentence names
#:
#: — every clause of which was true, and whose subject stopped existing when `roi.get_mask`
#: landed. The debt is 0 and the entry goes; `--check`'s *debt paid* message is what caught
#: it, which is the half of this table's contract that had never fired. Its published
#: warning reads *"shrinking is a fix whose pin nobody moved"*, and that is exactly the
#: shape — except that the fix was not in this file and not in the sentence. The two
#: remaining entries are both **name collisions** rather than scoped absences, so this
#: table is now homogeneous in a way it was not: the only kind of ruling left in it is
#: *Python cannot tell these two methods apart*.
#: **Both remaining entries retired on `batch/v0.5.0`:**
#: - `src/pyfiji/ij1/results_table.py`: both `addValue(int,double)` and `setHeading` landed in
#:   `#508`; `:157`'s bullet is struck citing `#508` so `corrected` takes it (`9 -> 10`).
#: - `src/pyfiji/ij1/image_plus.py`: `:4795`'s `cRoi.setImage(this)` comment was a
#:   cross-class homonym false positive (`Roi.setImage` vs `Calibration.set_image`) and now
#:   uses `roi.py:311`'s ADR 0007 §6 wording without `BLOCK_MARKER`.
RULED: dict[str, tuple[int, str]] = {}


@dataclasses.dataclass(frozen=True)
class Site:
    """One site: where the absence is, what it sits inside, and the text it is about."""

    path: str
    lineno: int
    marker: str          # "block" | "inline"
    scope: str           # "module" | "class" | "func"
    scope_name: str
    refuses: bool        # does EVERY path out of the enclosing scope raise?
    reachable: bool      # can ANY path out of it raise?
    item: str            # the marker's own bullet item or sentence, folded to one line

    @property
    def where(self) -> str:
        return f"{self.path}:{self.lineno}"


@dataclasses.dataclass(frozen=True)
class Stale:
    """An absence naming a call the same module makes live."""

    site: Site
    call: str            # the camel-case name as the prose spells it
    snake: str
    args: int            # arguments the prose gives it
    live: tuple[int, ...]  # line numbers of the live calls
    gate: str            # "" when nothing rejected it


def tracked(root: pathlib.Path | None = None) -> list[str]:
    """Every tracked `.py` under `CORPUS`, git's order."""
    root = ROOT if root is None else root
    out = subprocess.run(["git", "ls-files", CORPUS], cwd=str(root),
                         capture_output=True, text=True, check=True).stdout.split("\n")
    return [p.strip() for p in out if p.strip().endswith(".py")]


def corpus(root: pathlib.Path | None = None) -> list[tuple[str, str]]:
    """`(path, source)` for the whole corpus, decoded as UTF-8."""
    root = ROOT if root is None else root
    pairs = []
    for rel in tracked(root):
        with open(os.path.join(str(root), rel), encoding="utf-8") as fh:
            pairs.append((rel, fh.read()))
    return pairs


def _scopes(tree: ast.AST) -> list[tuple[str, str, int, int, ast.AST]]:
    """Every class and function scope as `(kind, dotted name, first line, last line, node)`."""
    out: list[tuple[str, str, int, int, ast.AST]] = []

    def walk(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                kind = "class" if isinstance(child, ast.ClassDef) else "func"
                name = prefix + child.name
                out.append((kind, name, child.lineno,
                            child.end_lineno or child.lineno, child))
                walk(child, name + ".")

    walk(tree, "")
    return out


def _reaches_raise(node: ast.AST) -> bool:
    """Can ANY path out of this scope raise? Nested scopes excluded -- they are their own sites.

    The weak half of the pair. `claim_audit.refusing_functions` is deliberately not reused for
    either half: that helper wants a body of exactly one `raise` after the docstring, which over
    these 40 modules matches **nothing** -- 0 of 40, and 0 of the 11 that back rows -- because a
    module that narrates an absence has too much code around its refusal to qualify. #227's rule
    about reusing a derivation applies: a helper that is ratcheted, tested and pinned still owes
    a check against the population you point it at, and reusing this one would have reported
    every site as silent for a reason that has nothing to do with the site.
    """
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(child, ast.Raise):
            return True
        if _reaches_raise(child):
            return True
    return False


def _always_raises(body: list[ast.stmt]) -> bool:
    """Does EVERY path out of this body raise? The strong half.

    This is the predicate the caution's dichotomy actually needs -- *a raise that cites it*
    means the reader is refused, not that a refusal exists somewhere down a branch they will
    not take. Both halves are derived and both are pinned, because the pair is the finding: a
    scope can reach a refusal and still hand this reader the silent arm, and picking one number
    would hide exactly that.
    """
    for st in body:
        if isinstance(st, ast.Raise):
            return True
        if isinstance(st, ast.Return):
            return False
        if isinstance(st, ast.If) and st.orelse:
            if _always_raises(st.body) and _always_raises(st.orelse):
                return True
        if isinstance(st, ast.Try):
            if _always_raises(st.body) and all(_always_raises(h.body) for h in st.handlers):
                return True
        if isinstance(st, (ast.With, ast.AsyncWith)) and _always_raises(st.body):
            return True
    return False


def _fold(lines: list[str]) -> str:
    """Join wrapped prose to one line, the way `bullet_citations` folds a citation."""
    return re.sub(r"\s+", " ", " ".join(ln.strip() for ln in lines)).strip()


@functools.lru_cache(maxsize=512)
def _ast_facts(src: str) -> tuple[
    tuple[tuple[int, int], ...],
    tuple[tuple[str, tuple[int, ...]], ...],
    tuple[tuple[str, int], ...],
    tuple[tuple[str, str, int, int, bool, bool], ...],
]:
    """Parse `src` once and derive immutable `(doc_spans, calls, defs, scope_facts)`.

    One parse and one walk per source, memoised on the text itself, so the three scanners and
    the site census share a single pass over each file instead of each re-parsing it.
    """
    tree = ast.parse(src)
    doc_spans: list[tuple[int, int]] = []
    call_map: dict[str, list[int]] = collections.defaultdict(list)
    def_map: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                doc_spans.append((body[0].lineno - 1, body[0].end_lineno or body[0].lineno))
        if isinstance(node, ast.Call):
            f = node.func
            name = getattr(f, "attr", None) or getattr(f, "id", None)
            if name:
                call_map[name].append(node.lineno)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = [a.arg for a in node.args.posonlyargs + node.args.args]
            if args and args[0] in ("self", "cls"):
                args = args[1:]
            def_map[node.name] = len(args)
    scope_facts = tuple(
        (sk, name, lo, hi,
         sk == "func" and _always_raises(list(getattr(node, "body", []))),
         sk == "func" and _reaches_raise(node))
        for sk, name, lo, hi, node in _scopes(tree)
    )
    calls = tuple((k, tuple(sorted(v))) for k, v in call_map.items())
    defs = tuple(def_map.items())
    return tuple(doc_spans), calls, defs, scope_facts


@functools.lru_cache(maxsize=512)
def _prose_spans_cached(src: str) -> tuple[tuple[int, int], ...]:
    """Docstring and comment-block spans for `src`, sorted, as an immutable tuple."""
    out: list[tuple[int, int]] = list(_ast_facts(src)[0])
    lines = src.split("\n")
    run: int | None = None
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("#"):
            run = i if run is None else run
        elif run is not None:
            out.append((run, i))
            run = None
    if run is not None:
        out.append((run, len(lines)))
    return tuple(sorted(out))


def prose_spans(src: str) -> list[tuple[int, int]]:
    """Every run of prose, as 0-based `[lo, hi)` line ranges: docstrings and comment blocks.

    Every walk in this module is clipped to one of these. Without it a bullet at the end of a
    docstring runs past the closing quotes and swallows the `def` under it, which puts a LIVE
    call inside the item that is supposed to say the call is absent -- a defect that reads as
    the tool working and is exactly backwards.
    """
    return list(_prose_spans_cached(src))


def _span_of(spans: list[tuple[int, int]], i: int, total: int) -> tuple[int, int]:
    """The prose run line `i` sits in, or the whole file if it sits in none."""
    for lo, hi in spans:
        if lo <= i < hi:
            return lo, hi
    return 0, total


def _bullet_at(lines: list[str], j: int, limit: int | None = None) -> tuple[int, int] | None:
    """The extent of the list item opening at line `j`, or `None` if none opens there."""
    limit = len(lines) if limit is None else limit
    m = ITEM_OPEN.match(lines[j])
    if not m:
        return None
    indent = len(m.group(1))
    end = j + 1
    while end < limit:
        nx = lines[end]
        if not nx.strip():
            # A blank line ends the item only if the list does not continue under it.
            look = end + 1
            while look < limit and not lines[look].strip():
                look += 1
            m2 = ITEM_OPEN.match(lines[look]) if look < limit else None
            if m2 and len(m2.group(1)) > indent:
                end = look
                continue
            break
        m2 = ITEM_OPEN.match(nx)
        if m2 and len(m2.group(1)) <= indent:
            break
        end += 1
    return j, end


def _sentence_of(lines: list[str], idx: int, marker: str,
                 bounds: tuple[int, int] | None = None) -> str:
    """The marker's own sentence, from the previous sentence end to the next.

    A window of lines is bounded on the wrong axis, which is how a four-line read attributed
    `plugin_filter_runner.py:576`'s `setRoi` to a marker three lines below that is about the
    threshold carry instead. #216 found the same shape from the other side -- a bound on how
    much text the pattern may see, where what was wanted was a bound on where evidence begins.
    """
    lo, hi = (0, len(lines)) if bounds is None else bounds
    start = idx
    while start > lo and lines[start - 1].strip():
        start -= 1
    end = idx + 1
    while end < hi and lines[end].strip():
        end += 1
    para = _fold(lines[start:end])
    where = para.find(marker)
    if where < 0:
        return para
    left = max((para.rfind(s, 0, where) for s in (". ", "! ", "? ")), default=-1)
    right = min((r for r in (para.find(s, where) for s in (". ", "! ", "? ")) if r >= 0),
                default=-1)
    return para[left + 2 if left >= 0 else 0: right + 1 if right >= 0 else len(para)].strip()


def _is_heading(lines: list[str], idx: int, bounds: tuple[int, int] | None = None) -> bool:
    """Does this block marker govern items below it, rather than being one sentence?

    Two spellings, both live: an **underline** (14 of the 38) and a **colon** ending the marker
    line with a list under it -- `color_processor.py:30`'s *"and each is a branch this row does
    not reach:"*. #195's first draft recognised only the underline, and the four bullets under
    that colon were therefore not sites; the tool's own `bounded` gate reported the heading and
    said nothing about the items, which is the failure the gate exists to make visible rather
    than a case it handles.
    """
    limit = len(lines) if bounds is None else bounds[1]
    line = lines[idx].rstrip()
    if idx + 1 < limit and UNDERLINE.match(lines[idx + 1]):
        return True
    if not line.endswith(":"):
        return False
    j = idx + 1
    while j < limit and not lines[j].strip():
        j += 1
    return j < limit and bool(ITEM_OPEN.match(lines[j]))


def _block_items(lines: list[str], idx: int,
                 bounds: tuple[int, int] | None = None) -> list[tuple[int, str]]:
    """The items a block heading governs, as `(lineno, folded text)`.

    A heading is a marker on one line under an underline, and **the absences are its items,
    not the heading**. #195's first draft recorded the heading and nothing else, which put
    `polygon_filler.py:94`'s five-argument `setPolygon` outside every window the tool looked
    through -- so the `arity` gate had no specimen, and the tool's own gate clause is what said
    so. The unit is the site (#227), one layer down from where it first looked.

    A heading whose body is prose rather than a list -- `opener.py:92` is the specimen, a
    semicolon-separated paragraph of seven absences -- yields that paragraph as one item. It
    is one site because nothing in the text divides it into more.
    """
    limit = len(lines) if bounds is None else bounds[1]
    out: list[tuple[int, str]] = []
    j = idx + 1
    if j < limit and UNDERLINE.match(lines[j]):
        j += 1
    while j < limit and not lines[j].strip():
        j += 1
    first_para: list[str] | None = None
    para_at = j
    while j < limit:
        line = lines[j]
        span = _bullet_at(lines, j, limit)
        if span:
            lo, hi = span
            out.append((lo + 1, _fold(lines[lo:hi])))
            j = hi
            continue
        if not line.strip():
            # The heading's FIRST body element is what it governs. `opener.py:92` opens with a
            # semicolon-separated paragraph of seven absences and then, two paragraphs later,
            # carries a list introduced as *"Two ij1 defects met on the way and deliberately
            # not reproduced"* -- a different subject under the same heading. Walking past the
            # paragraph to reach that list read two non-absences as absences AND dropped the
            # seven that were there, which is the worst of both and looked like 150 sites.
            if out or first_para:
                break
            j += 1
            para_at = j
            continue
        if not out:
            if first_para is None:
                first_para = []
                para_at = j
            first_para.append(line)
        j += 1
    if out:
        return out
    if first_para:
        return [(para_at + 1, _fold(first_para))]
    return [(idx + 1, _fold([lines[idx]]))]


def sites(pairs: list[tuple[str, str]] | None = None) -> list[Site]:
    """Every absence the corpus names, with its scope and its subject.

    A block heading contributes one site per item it governs; an inline marker contributes one
    site, its own sentence. A block heading whose items also carry the inline idiom would be
    counted twice, so an item that already arrived through its heading is not re-emitted.
    """
    pairs = corpus() if pairs is None else pairs
    out: list[Site] = []
    for rel, src in pairs:
        if BLOCK_MARKER not in src and INLINE_MARKER not in src:
            continue
        lines = src.split("\n")
        scope_facts = _ast_facts(src)[3]
        spans = prose_spans(src)

        def bounds(i: int, spans=spans, lines=lines) -> tuple[int, int]:
            return _span_of(spans, i, len(lines))

        def at(lineno: int, scope_facts=scope_facts) -> tuple[str, str, bool, bool]:
            best = None
            for fact in scope_facts:
                lo, hi = fact[2], fact[3]
                if lo <= lineno <= hi and (best is None or lo > best[2]):
                    best = fact
            if best is None:
                return "module", "", False, False
            return best[0], best[1], best[4], best[5]

        claimed: set[int] = set()
        for i, line in enumerate(lines):
            if BLOCK_MARKER not in line:
                continue
            b = bounds(i)
            items = (_block_items(lines, i, b) if _is_heading(lines, i, b)
                     else [(i + 1, _sentence_of(lines, i, BLOCK_MARKER, b))])
            for lineno, text in items:
                claimed.add(lineno)
                sk, name, refuses, reachable = at(lineno)
                out.append(Site(path=rel, lineno=lineno, marker="block", scope=sk,
                                scope_name=name, refuses=refuses, reachable=reachable,
                                item=text))
        for i, line in enumerate(lines):
            if INLINE_MARKER not in line or (i + 1) in claimed:
                continue
            b = bounds(i)
            span = _bullet_at(lines, i, b[1]) or next(
                (s for j in range(i - 1, max(i - 12, b[0] - 1), -1)
                 if lines[j].strip() and (s := _bullet_at(lines, j, b[1])) and s[1] > i), None)
            text = _fold(lines[span[0]:span[1]]) if span else _sentence_of(
                lines, i, INLINE_MARKER, b)
            sk, name, refuses, reachable = at(i + 1)
            out.append(Site(path=rel, lineno=i + 1, marker="inline", scope=sk,
                            scope_name=name, refuses=refuses, reachable=reachable,
                            item=text))
    # Two headings can govern one item -- a block whose closing item is followed by a second
    # marker line reaches it from both -- and the same item must not be two sites.
    #
    # The wording here is deliberate and `bullet_citations` is why: this comment said *"whose
    # l-a-s-t bullet"* until the commit that landed this file, at which point it entered that
    # tool's `git ls-files` corpus and was read as an unanchored citation counting from the end
    # of a list. It is prose about source structure and not a citation, and the tool cannot tell
    # -- so the sentence moves rather than the sweep, which is `redaction_sweep`'s rule that the
    # one exemption never worth taking is the sweep's own file.
    seen: set[tuple[str, int, str]] = set()
    out = [s for s in out if not ((s.path, s.lineno, s.marker) in seen
                                  or seen.add((s.path, s.lineno, s.marker)))]
    return sorted(out, key=lambda s: (s.path, s.lineno, s.marker))


def _snake(camel: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", camel).lower()


def live_calls(src: str) -> dict[str, tuple[int, ...]]:
    """snake name -> the lines it is CALLED on, prose excluded.

    An `ast.Call` is by construction not inside a docstring or a comment, so the prose/live
    split needs no separate line map: the AST is the filter.
    """
    return dict(_ast_facts(src)[1])


def live_defs(src: str) -> dict[str, int]:
    """snake name -> its positional parameter count, `self`/`cls` dropped."""
    return dict(_ast_facts(src)[2])


def _args_in(spelled: str) -> int:
    """How many arguments the prose gives a call. `` `fill()` `` is zero, not one."""
    spelled = spelled.strip()
    if not spelled:
        return 0
    depth, n = 0, 1
    for ch in spelled:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            n += 1
    return n


def stale(pairs: list[tuple[str, str]] | None = None,
          found: list[Site] | None = None) -> list[Stale]:
    """Every raw candidate, each carrying the gate that rejected it (or `""` if none did).

    Returned WITH the rejects rather than filtered, because `GATED` pins how many each gate
    catches and a gate with no specimen is a clause asserting nothing.
    """
    pairs = corpus() if pairs is None else pairs
    found = sites(pairs) if found is None else found
    by_path: dict[str, str] = dict(pairs)
    calls: dict[str, dict[str, tuple[int, ...]]] = {}
    defs: dict[str, dict[str, int]] = {}
    spans: dict[str, list[tuple[int, int]]] = {}
    lines_by_path: dict[str, list[str]] = {}
    out: list[Stale] = []
    for site in found:
        src = by_path.get(site.path)
        if src is None:
            continue
        if site.path not in calls:
            calls[site.path] = live_calls(src)
            defs[site.path] = live_defs(src)
        # The NAIVE window -- the site's line and the three under it -- so `bounded` has a
        # specimen to reject rather than never seeing one. This is the window #195's first probe
        # used, and comparing it against `site.item` is the whole content of that gate. It is
        # deliberately not the paragraph: inside a block, every item's paragraph is the whole
        # block, so a paragraph window would attribute each item's calls to all of them and the
        # gate's census would measure the block's length instead of the gate.
        if site.path not in lines_by_path:
            lines_by_path[site.path] = src.split("\n")
        lines = lines_by_path[site.path]
        i = site.lineno - 1
        if site.path not in spans:
            spans[site.path] = prose_spans(src)
        window = _fold(lines[i:min(i + WINDOW, _span_of(spans[site.path], i, len(lines))[1])])
        for m in NAMED_CALL.finditer(window):
            camel, spelled = m.group(1), m.group(2)
            sn = _snake(camel)
            live = calls[site.path].get(sn)
            if not live:
                continue
            lead = ITEM_LEAD.match(site.item)
            struck = TICKET.search(site.item) and any(
                camel in s.group(1) for s in STRIKE.finditer(site.item))
            gate = ""
            if camel not in site.item:
                gate = "bounded"
            elif struck:
                gate = "corrected"
            elif lead and camel not in lead.group(1):
                gate = "subject"
            elif sn in defs[site.path] and defs[site.path][sn] != _args_in(spelled):
                gate = "arity"
            out.append(Stale(site=site, call=camel, snake=sn, args=_args_in(spelled),
                             live=live, gate=gate))
    # One item may spell the same call three times -- `Roi.getMask()`, `PolygonRoi.getMask()`,
    # `ShapeRoi.getMask()` at `plugin_filter_runner.py:108` -- and that is one claim.
    seen: set[tuple[str, int, str]] = set()
    return [c for c in out if not ((c.site.path, c.site.lineno, c.call) in seen
                                   or seen.add((c.site.path, c.site.lineno, c.call)))]


def arms(found: list[Site] | None = None) -> dict:
    """#195's own predicate, kept because a measurement that discriminates nothing still speaks.

    Returns the census by marker, by scope kind, and by whether the enclosing scope can reach a
    refusal at all. `refuses` is the interesting column and it has been empty since the tree had
    the marker: a module either raises or narrates, never both in one scope.
    """
    found = sites() if found is None else found
    return {
        "all": found,
        "by_marker": collections.Counter(s.marker for s in found),
        "by_scope": collections.Counter(s.scope for s in found),
        "refusing": [s for s in found if s.refuses],
        "reachable": [s for s in found if s.reachable],
        "outside_domain": [s for s in found
                           if s.marker == "block" and not s.path.startswith(DOMAIN)],
        "colliding": collide(found),
        "files": sorted({s.path for s in found}),
    }


def collide(found: list[Site] | None = None) -> dict[str, int]:
    """Files where two sites came back with the SAME item text, per file.

    A boundary rule that cannot separate two claims has not lost them -- both are still sites --
    but it has stopped being able to say which call each one is about, which is what every gate
    downstream reads. Derived rather than assumed absent, because the shape that beats it
    (`COLLIDING_ITEMS`) is a list form this tree writes and could write again.
    """
    found = sites() if found is None else found
    seen: dict[tuple[str, str], int] = collections.Counter(
        (s.path, s.item) for s in found)
    out: collections.Counter = collections.Counter()
    for (path, _), n in seen.items():
        if n > 1:
            out[path] += n
    return dict(out)


def _executer():
    import pyfiji.ij1.executer as ex
    return ex


def exposure(found: list[Site] | None = None) -> dict:
    """The rows a named-absence module backs, and which of them a gap table already declares.

    An UPPER BOUND. `claim_audit.module_rows()` maps a module stem to the rows it registers;
    whether the absent call is on a given row's path is `mechanism_reach`'s question. #150
    measured that a per-class name scan is an upper bound and this is that scan one layer out.
    """
    import claim_audit as ca
    found = sites() if found is None else found
    stems = {pathlib.PurePosixPath(s.path).stem for s in found}
    mr = ca.module_rows()
    gapped = ca.gapped_rows()
    rows: set[str] = set()
    modules: dict[str, frozenset[str]] = {}
    for stem in sorted(stems):
        got = mr.get(stem)
        if got:
            modules[stem] = got
            rows |= set(got)
    return {
        "modules": modules,
        "rows": rows,
        "declared": rows & gapped,
        "undeclared": rows - gapped,
        "silent_modules": sorted(set(stems) - set(modules)),
    }


def audit(pairs: list[tuple[str, str]] | None = None) -> dict:
    """The one funnel. Every verb reads this and nothing derives twice."""
    pairs = corpus() if pairs is None else pairs
    found = sites(pairs)
    cand = stale(pairs, found)
    return {
        "sites": found,
        "arms": arms(found),
        "stale": cand,
        "live": [c for c in cand if not c.gate],
        "gated": collections.Counter(c.gate for c in cand if c.gate),
        "exposure": exposure(found),
    }


def findings(a: dict | None = None, floor: int | None = None,
             debt: dict | None = None, gated: dict | None = None,
             exposed: int | None = None, colliding: dict | None = None) -> list[str]:
    """Everything `--check` fails on, tagged so a test can plant a fault only one of them catches.

    `floor`, `debt`, `gated` and `exposed` are injectable for `check_clauses.CLAUSE_DEBT`'s
    reason, recorded there against `scijava_index`: a figure taken over the real tree trips on
    any synthetic fixture, so every other clause becomes untestable alone until it can be passed
    in.
    """
    a = audit() if a is None else a
    floor = POPULATION_FLOOR if floor is None else floor
    ruled = RULED if debt is None else debt
    gates = GATED if gated is None else gated
    want_rows = ROW_EXPOSURE if exposed is None else exposed
    collided = COLLIDING_ITEMS if colliding is None else colliding
    out: list[str] = []

    got_collide = a["arms"]["colliding"]
    for path in sorted(set(got_collide) | set(collided)):
        want, got = collided.get(path, 0), got_collide.get(path, 0)
        if want != got:
            out.append(
                f"collide: {path} has {got} site(s) sharing an item text against a pinned "
                f"{want}. Two claims the boundary rules cannot separate are still two sites, "
                f"but every gate downstream reads the item -- so this is precision lost, in "
                f"the safe direction, and the pin is what says whether anybody needs it back.")

    owed = collections.Counter(c.site.path for c in a["live"])
    for c in a["live"]:
        if c.site.path in ruled:
            continue
        at = ", ".join(str(n) for n in c.live[:3])
        out.append(
            f"stale: {c.site.where} names `{c.call}()` as absent, and this module calls "
            f"`{c.snake}()` live at {at}. An absence sentence that outlived the thing it "
            f"described reads as a refusal nobody owes -- correct the sentence or say which "
            f"overload is still missing.")

    for path, (want, why) in sorted(ruled.items()):
        got = owed.get(path, 0)
        if got > want:
            out.append(f"debt grew: {path} owes {got} site(s) against a pinned {want} "
                       f"({why}). A new one landed in a file nobody has corrected.")
        elif got < want:
            out.append(f"debt paid: {path} owes {got} against a pinned {want} ({why}). If the "
                       f"sentence was corrected, correct the pin in the same commit -- and if "
                       f"it was not, the join has stopped producing a candidate it produced.")

    for gate, want in sorted(gates.items()):
        got = a["gated"].get(gate, 0)
        if got != want:
            out.append(
                f"gate: `{gate}` rejected {got} candidate(s) against a pinned {want}. A gate "
                f"with no specimen is a clause asserting nothing, and one that starts "
                f"rejecting more has begun hiding a defect this tool exists to print.")

    for s in a["arms"]["refusing"]:
        out.append(
            f"refuses: {s.where} narrates an absence inside `{s.scope_name}`, and EVERY path "
            f"out of that scope raises. #195 measured this population EMPTY -- which is why the "
            f"ticket's own predicate discriminates nothing. If it has changed, the caution's two "
            f"artefacts have met in one scope and somebody should say which one the reader gets.")

    for s in a["arms"]["outside_domain"]:
        out.append(
            f"domain: {s.where} writes the block marker outside `{DOMAIN}`, where #195 measured "
            f"all 38 of them. Either the transcription convention has spread or a document has "
            f"started quoting it, and the two want different treatment.")

    got_rows = len(a["exposure"]["undeclared"])
    if got_rows != want_rows:
        out.append(
            f"exposed: {got_rows} row(s) sit on a named-absence module with no entry in "
            f"MECHANISM_GAPS or OPEN_SAMPLES_GAPS, against a pinned {want_rows}. Falling is "
            f"progress somebody wrote down; rising is a row that joined the blind spot.")

    if len(a["sites"]) < floor:
        out.append(
            f"population: only {len(a['sites'])} {INLINE_MARKER}(s) were found, under the floor "
            f"of {floor} -- a marker that has stopped matching leaves every other clause green.")

    # Always appended, and `main` keeps it out of the exit code on purpose: whether an arm
    # sentence is TRUE is #166's verdict half and does not derive. This is the count
    # `measuring.md` asks of a sweep that asserts an absence. NOT `unfireable` -- it fires on
    # every run and a test kills its deletion.
    out.append(
        f"NOTE {len(a['sites'])} {INLINE_MARKER}(s) over "
        f"{len(a['arms']['files'])} file(s); this run checked that each one's subject is still "
        f"absent and read none of them for whether the arm it names is the arm taken. "
        f"{len(a['arms']['refusing'])} sit in a scope that always raises and "
        f"{len(a['arms']['reachable'])} in one that can; "
        f"{len(a['exposure']['rows'])} row(s) are exposed, an upper bound.")
    return out


def report(a: dict, out=None) -> None:
    out = sys.stdout if out is None else out

    def say(s=""):
        out.write(s + "\n")

    arm = a["arms"]
    say(f"{len(a['sites'])} {INLINE_MARKER}(s) over {len(arm['files'])} file(s) in {CORPUS}")
    say("  by marker: " + ", ".join(f"{k} {v}" for k, v in sorted(arm["by_marker"].items())))
    say("  by scope:  " + ", ".join(f"{k} {v}" for k, v in sorted(arm["by_scope"].items())))
    say(f"  in a scope where every path raises: {len(arm['refusing'])}   "
        f"where some path can:  {len(arm['reachable'])}")
    say(f"  sharing an item text with another site: {sum(arm['colliding'].values())} "
        f"in {len(arm['colliding'])} file(s)")
    say()
    ex = a["exposure"]
    say(f"rows backed by a named-absence module: {len(ex['rows'])} "
        f"(an upper bound -- see the docstring)")
    say(f"  declared in a gap table: {len(ex['declared'])}")
    say(f"  declared nowhere:        {len(ex['undeclared'])}")
    say(f"  modules naming an absence that back no row: {len(ex['silent_modules'])}")
    say()
    say(f"stale candidates: {len(a['stale'])} raw, {len(a['live'])} past every gate")
    for c in a["stale"]:
        mark = c.gate or "LIVE"
        say(f"  [{mark:>7}] {c.site.where} `{c.call}({c.args} arg)` vs live "
            f"`{c.snake}()` at {c.live[0]}")


def _survivable_output() -> None:
    """Let a lens print the corpus's own characters into a redirected stdout.

    This box's default encoding is cp1252 and the prose being quoted is not: `--sites` prints
    an item verbatim, and `executer`'s menu paths carry the `>` separator ij1 draws as U+25B8.
    Printing to a terminal worked and printing to a file raised `UnicodeEncodeError` from
    inside `print`, which is the worst version -- the lens looked fine until somebody captured
    it. `errors="replace"` is `check_clauses`' choice for the same problem from the other side,
    reading a child's output rather than writing one's own.
    """
    for stream in (sys.stdout, sys.stderr):
        enc = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if enc and enc != "utf8":
            try:
                stream.reconfigure(errors="replace")
            except (AttributeError, ValueError):  # not a reconfigurable text stream
                pass


def main(argv=None) -> int:
    _survivable_output()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="the ratchet")
    ap.add_argument("--sites", action="store_true",
                    help="every site, with its scope and its subject")
    ap.add_argument("--rows", action="store_true",
                    help="the exposed rows, per module")
    args = ap.parse_args(argv)

    a = audit()

    if args.check:
        bad = findings(a)
        hard = [f for f in bad if not f.startswith("NOTE")]
        for line in bad:
            print(line, file=sys.stdout if line.startswith("NOTE") else sys.stderr)
        if hard:
            print("\n  An absence named in a docstring owes either a raise that cites it or a\n"
                  "  sentence saying which arm the code takes instead -- and the sentence has\n"
                  "  to still be true. See this tool's docstring and CONTEXT.md's caution.",
                  file=sys.stderr)
            return 1
        print(f"ok    {len(a['sites'])} {INLINE_MARKER}(s), {len(a['stale'])} still absent where the module could call them")
        return 0

    if args.sites:
        for s in a["sites"]:
            arm = "raises" if s.refuses else ("can-raise" if s.reachable else "runs")
            print(f"{s.where}\t{s.marker}\t{s.scope}\t{s.scope_name or '-'}\t"
                  f"{arm}\t{s.item[:96]}")
        return 0

    if args.rows:
        ex = a["exposure"]
        for stem, rows in sorted(ex["modules"].items()):
            print(f"{stem}\t{len(rows)}\t" + ", ".join(sorted(rows)))
        print("\nbacking no row: " + ", ".join(ex["silent_modules"]))
        return 0

    report(a)
    for line in findings(a):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
