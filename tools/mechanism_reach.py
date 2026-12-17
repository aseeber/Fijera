"""Whether a row's own arm reaches a mechanism, and the measurement that says no query can tell.

[#166](https://github.com/aseeber/PyFiji/issues/166). Map
[#140](https://github.com/aseeber/PyFiji/issues/140)'s 38-mechanism table ranked mechanisms by
**rows gated**, and [#150](https://github.com/aseeber/PyFiji/issues/150) ruled it a *sketch*: a
per-class scan of ij1's source for a mechanism's name is blind through a helper, counts a
mention as a gate, and over-counts the arm. #166 asked for the derived table that would turn
that ranking into a query, in two halves — a mechanical *transitive* half and an authored
*gating* half.

**There is no transitive half.** "Can this row reach that mechanism" is a **constant function**
over ij1, at every granularity and every depth this tool can measure, and the readings below
are what say so. What survives is the other thing a walk produces: not the verdict but the
**citation** — the shortest call path from the row's own guarded arm to the mechanism's site.

    python tools/mechanism_reach.py                      # the six readings, side by side
    python tools/mechanism_reach.py --witness "Tiff..."  # candidate citations for one row
    python tools/mechanism_reach.py --check              # the calibration, and its refusals
    python tools/mechanism_reach.py --write              # re-derive the calibration

`--check` needs no Fiji and no JVM. With no ij1 source tree at `build/ij1src` it verifies the
committed calibration's shape and digest and says the re-derivation was skipped; with a tree it
re-derives and diffs. Same split as `tools/macro_fork.py`, and for the same reason.

THE RULING, IN ONE SENTENCE
===========================
> **Reachability is a constant, so the gate is authored per row inside the mechanism's own
> ticket; what a query derives is the *citation*, not the verdict.**

WHY THERE IS NO TRANSITIVE HALF: SIX READINGS OF ONE QUESTION
==============================================================
Six instruments, same population — the effect reference's 424 rows, less the two control rows
whose class is `-`, so **422** — and the same seven mechanisms. What each is asked for is how
many rows it can **rule out**, because a reading that rules nothing out has answered nothing:

> **Seven was the count when #166 and #193 took every reading in this docstring, and it is
> eight from [#290](https://github.com/aseeber/PyFiji/issues/290)** — which added
> `ij.gui.ProfilePlot` and left every figure below untouched, because those figures are
> *readings that were taken* rather than properties of the table. The live count is
> `len(SITES)`, which is what the `discrimination` clause prints; every "seven" in the prose
> here dates its sentence rather than describing the tool.

| instrument | what it walks |
| --- | --- |
| `name` | the row's own class file names the mechanism at all — *this is the sketch* |
| `class` | class-to-class mention graph, transitive |
| `method` | per-method call graph from the class's entry methods |
| `guarded` | the same, admitting only the edges this row's argument admits |
| `partial` | `guarded` with this walk's own three completions removed — see below |
| `sealed` | `guarded`, stopping where PyFiji has built the method **and everything it needs** |

**There are no numbers in that table on purpose** — they are the asset, `docs/wayfinder/
mechanism-reach.tsv`, and the default report prints them. Three facts about it are the ruling:

1. **`class` rules out nothing at all — 0 of 422, for every one of the seven.**
2. **`method` rules out 1 and `guarded` rules out 2**, so per-method precision and per-statement
   argument guards together buy two rows out of 422. That is the constant function, measured.
3. **`name` and `guarded` disagree on `ij.io.SaveDialog` by a factor of twenty**, which is #150's
   *"84 and 242 are the same method with two regexes"* reproduced by better instruments.

The cause is structural and it is one number: **ij1's 352 classes hold one strongly-connected
component of 288 with `ij.IJ` inside it**, and all 64 others are singletons. So the class-level
closure of almost any class is almost the whole tree, and a transitive answer is a tautology.
`--check` pins the component's size: if ij1 ever stops being a blob, this ruling is worth
re-reading, and nothing else in the repo would notice. It pins it **twice**, off a component
walk and off `ij.IJ`'s own mutual reachability, because the first draft of that walk answered
193 and only the second reading said so — the same free-control shape `empty_cells` uses, and
the reason it is here is that it fired.

THE `partial` COLUMN, WHICH IS THE FINDING WORTH TAKING AWAY
=============================================================
An earlier draft of this walk had no constructor spans, no one-line method bodies and no
inherited entry methods. It ruled out **up to 55 rows of 422** and read like a working
instrument. Adding those three — 147 constructors, 62 one-line bodies with a call in them, and
the twelve `ij.plugin.frame.*` classes that declare no `run` — took it to **2**.

`partial` is that draft, kept as a reading rather than a paragraph, and what it prices is
general:

> **A static walk's apparent discrimination is a measure of its own incompleteness, not of the
> program's structure.** The more nearly complete the graph, the more exactly constant the
> answer — so a reachability table that *does* discriminate is evidence about the tool.

That is why no amount of further engineering rescues the transitive half, and it is the reason
this tool exists as a measurement rather than as the table #166 asked for.

**With one exception, and [#305](https://github.com/aseeber/PyFiji/issues/305) measured it.**
The claim above is about mechanisms the walk can be blind *about*. `ImageJ.quit` has one
reaching row in the whole population, so `guarded` rules out 421 of 422 and `partial` rules out
the same 421 — the completions buy nothing because there was nothing to buy. `NARROW` names
that shape, and for its members the assertion is `partial == guarded` rather than
`partial > guarded`, which is the stronger of the two claims and not a softening of it. The
sentence to keep is that **a spread taken as `max - min` measures its narrowest member**: two
of this tool's inequalities fired on the commit that added the nineteenth mechanism, and no
edge in the graph had moved.


THE TWO CASES THAT DECIDE IT
=============================
**`File ▸ Save As ▸ Tiff...` is the case the sketch got wrong, and the `guarded` reading gets
it exactly right.** `Writer.java` contains no mention of `SaveDialog`; the walk derives

    Writer.run:22 > FileSaver.saveAsTiff > FileSaver.getPath:87 > SaveDialog:73

and `FileSaver.java:73` is the citation #150 wrote by hand. Four of #150's five hand-authored
citations come back the same way (`Options.reset`, `Hotkeys.removeHotkey`,
`StackEditor.convertStackToImages`). **So the path is derivable.**

**`Image ▸ Adjust ▸ Brightness/Contrast...` is the case no reading can get right.** #150's
authored answer for `ContrastAdjuster` is a flat **zero of three rows**, because both of its
`showMessageWithCancel` sites are `case APPLY` — a button inside a window that has to exist
first. Every instrument here reports a path, at depth 3, and no depth cap separates it from a
real gate: the site is guarded by *state*, not by the argument, and a call graph cannot see
state. **So the verdict is not derivable.** `GROUND_TRUTH` pins both halves of that sentence.

`sealed`, AND WHY IT STOPPED DISCRIMINATING WHEN IT STOPPED BEING WRONG — #193
==============================================================================
A call into code PyFiji has already transcribed cannot gate a row — #150's *"a mention is not a
gate"* as a derived rule rather than an authored one. **The hard part is what "already
transcribed" means**, and getting it wrong is what made this the one reading that appeared to
tell the seven mechanisms apart.

`claim_audit.transcribes` answers for one `def`, and until
[#193](https://github.com/aseeber/PyFiji/issues/193) that was the boundary. It is too weak by
exactly one call: `FileSaver.saveAsTiff` *is* transcribed, and `file_saver.save_as_tiff`'s
no-path arm still raises `NotTranscribed` at `get_path`, naming `ij.io.SaveDialog`. So the walk
sealed on a boundary that is not closed and **deleted the `Tiff...` witness** — the one gap this
map leads with, lost by the opposite error to the name scan's.

`barrier` is the boundary now: transcribed **and** no refusal reachable from the Python side, over
PyFiji's own call graph, with a method whose Python side cannot be resolved counted as a third
answer rather than silently sealed. `tools/port_barrier.py` owns it. The witness comes back
identical to its unsealed form, `FileSaver.java:87` and `SaveDialog.java:73` and all, and
`SEALED_KEEPS` pins that.

**And then the reading stops discriminating.** Sealed at `transcribed`, the seven mechanisms
spread across hundreds of rows; sealed at `barrier`, they spread by about one — the same order as
`method` and `guarded`. Read both off `--delta`. So the §`partial` rule below turns out to have
**no exception**:

> `sealed`'s apparent discrimination was a measure of its own incompleteness, exactly as
> `partial`'s was. The difference is only that `partial`'s incompleteness was in the *graph* and
> `sealed`'s was in the *boundary*, and a boundary is easier to be wrong about because being wrong
> about it looks like a result.

That completes the pattern rather than breaking it: **every narrowing that makes this reading look
useful also makes it wrong, and every correct one makes it a constant.** `check`'s
`discrimination:` clause asserts the flattening as an inequality, so a future boundary that
sharpens the reading again has to argue for itself.

**A second, independent reading agrees, and it caught a row #193 did not know about.**
`executer.MECHANISM_GAPS` is PyFiji telling a user which mechanism a row waits on, written by hand
by whoever built the arm; a row this walk rules out and the port says is waiting is a
contradiction. Of the seventeen live refusals, the old boundary contradicted **two** —
`Tiff...`, which #193 was written for, and `Magic Montage Tools`, which nothing had ever asked.
The new boundary contradicts none, and `check`'s `second-reading:` clause holds it there.

WHY THE PER-ROW COLUMN IS NOT COMMITTED
========================================
Because it is a constant, and **a committed table of 2,000 yes cells reads as coverage.** The
calibration is what goes in the asset — the instrument's own numbers, so the ruling above is a
reading and not a sentence (`CONTEXT.md`'s hundred-and-first caution). The per-row witness is a
**query**, `--witness`, because a citation is only wanted by whoever is authoring that row, and
it is labelled a *candidate* every time it prints.

WHAT THIS BORROWS FROM `macro_fork`, AND WHAT IT DOES NOT
=========================================================
It borrows the **guard vocabulary** — `dispatch_names`, `_arg_test`, `_GUARD_OWNERS` — so the
two tools cannot disagree about what a guard on a row's argument *is*. It does not borrow
`arg_reach`'s walk, which is intra-class by construction (self-calls only) and therefore cannot
see `Writer` reach `FileSaver`: that is the blindness-through-a-helper failure inside the tool
written to answer it, and it is why #166 asked whether `arg_reach` was the engine. It is
neither the engine nor a cautionary tale — it is the vocabulary.

Two open findings against `arg_reach` are **not** reproduced here, and both are recorded rather
than fixed, because fixing another tool's asset from inside this one would mix two causes in one
accounting — #163's, #185's and #190's own reason:

* [#190](https://github.com/aseeber/PyFiji/issues/190) — a method *declaration* matches an
  unguarded self-call. Avoided here by construction: the walk never reads a span's own
  signature line (`ln != lo` below), so a declaration cannot be an edge.
* [#179](https://github.com/aseeber/PyFiji/issues/179) — the basis was decided per *method*, so a
  site in a guarded branch read as structural. Avoided here by construction: guards are tracked
  **per statement** on a brace stack, which is what makes `Options ▸ Conversions...` stop reaching
  `Options.reset`. **Closed on 2026-08-22**, and it moved `macro-fork.tsv`'s own figures rather
  than anything here. One thing it found is worth a reader of *this* file knowing: four line shapes
  are not branch conditions and were being read as guards — a negated test, an assignment's
  right-hand side, a test passed as an argument, and a test in a comment. `_edges` below read its
  guard with `pattern.search`, so it carried all four, plus the first-literal-of-a-disjunction
  reading `macro_fork._guard_tests` fixes — and this paragraph used to end *"here they are still
  harmless in the direction that matters, but a query that ever excluded on one would want
  `_guard_tests`."* **[#306](https://github.com/aseeber/PyFiji/issues/306) is that query
  arriving**, four tickets after the sentence was written: `check`'s `second-reading:` clause
  excludes on a guard, `Hotkeys.java:18` is a disjunction, and `Add Shortcut by Name... ` read as
  unable to reach the very line its refusal names. `_edges` borrows `_guard_tests` now, so all
  five readings are shared with `macro_fork` and none of them is this file's own.

WHAT `--check` ASSERTS, AND WHAT IT CANNOT
===========================================
It asserts **the vocabulary, the calibration and the two ground truths**:

* every mechanism in `command_survey.MECHANISM_NAMES` has a site set here and no site set is
  orphaned, so a mechanism paid or created cannot be quietly missing from this reading;
* every site names a class and method the tree really holds, and ij1's only two ambiguous simple
  names are still the two `_resolve` takes a coin on;
* the giant strongly-connected component is still the size the ruling rests on — twice, once off
  a component walk and once off `ij.IJ`'s own mutual reachability;
* the three completions are still the sizes the `partial` story rests on, and **no row-backing
  class is left without an arm**, because a walk with no seed reads exactly like an answer;
* `class` still rules out nothing and `partial` still rules out more than `guarded`, per
  mechanism — the two headline facts, as assertions rather than as rows in a table;
* the four derivable citations still derive, through the hop each turns on, and
  `ContrastAdjuster` still **disagrees** with its authored zero;
* `sealed` still loses the `Tiff...` witness, which is the measured reason it is not the answer;
* the label is still a key in `command-effects.tsv`, since every join here is on it — one line
  of arithmetic, and [#165](https://github.com/aseeber/PyFiji/issues/165) is why it is not
  assumed;
* the calibration reproduces, so the six readings' numbers are the tool's output and not prose.

It **cannot** assert that a row is gated. Every run says so. There is no query that can: the
`ContrastAdjuster` case is the proof, and it is asserted rather than described so that the day
some future walk *does* reproduce the authored zero, this check goes red and someone reads why.
"""
from __future__ import annotations

import argparse
import collections
import csv
import functools
import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import macro_fork as mf

TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
ASSET = ROOT / "docs" / "wayfinder" / "mechanism-reach.tsv"
#: The committed asset's own digest, so a re-derivation that disagrees with what is on disk is
#: caught before anything reads it. Moved by
#: [#307](https://github.com/aseeber/PyFiji/issues/307), which added the tenth and eleventh
#: mechanisms — `GenericDialog.addSlider` and a processor-level threshold — so the asset went
#: from nine rows to eleven and the digest with it. Re-derive with `--write`, never by hand.
#:
#: Moved again by [#288](https://github.com/aseeber/PyFiji/issues/288), which added the
#: twelfth through fifteenth in one commit — `ij.gui.ImageRoi`, `ImagePlus.flatten`,
#: `ij.plugin.frame.RoiManager` and `ij.gui.RoiProperties`, all of `ij.plugin.
#: OverlayCommands`' eight refusals bar the two that name a `ResultsTable`. Four at once is
#: the largest single move this table has had, and it is what a class whose rows span four
#: absent collaborators costs.
#:
#: Moved by [#517](https://github.com/aseeber/PyFiji/issues/517), which took **three** out
#: and put none in — 42 rows to 39, the second-largest retirement the asset has had after
#: #516's five. One left by landing (`IJ.saveAs`) and two by re-filing
#: (`ij.plugin.JpegWriter`, `ij.plugin.PNG_Writer`), and the re-filings are the first of
#: their kind here. `git diff --numstat` reads **30 48** on the commit: 30 rows rewritten
#: against 48 removed, because the three departures take 48 lines of reading with them while
#: the 39 survivors are **not** all byte-identical — `name` moved for `ImagePlus.flatten`'s
#: row the way a mechanism's reach moves when nothing about the mechanism changed and the
#: labels behind it did. That asymmetry is the one to check on a re-derivation: a retirement
#: alone writes `0 <n>`, and anything else means a survivor's reading moved too.
#:
#: Moved again by [#305](https://github.com/aseeber/PyFiji/issues/305), which added the
#: sixteenth through nineteenth — `ij.gui.ImageWindow.close`, `ij.io.FileOpener`,
#: `ImageJ.quit` and `IJ.selectWindow`, over six of `ij.plugin.Commands`' seven unbuilt rows.
#: Four at once again, and it equals rather than beats #288's move for a reason worth the
#: line: **there four absent collaborators were four subsystems, here they are four methods
#: of one** — lifecycle. So the table's growth rate says nothing about how scattered a class
#: is, which is exactly what `docs/wayfinder/commands-lifecycle.md` §2 is about.
#:
#: Moved again by [#327](https://github.com/aseeber/PyFiji/issues/327), which added the
#: twentieth and twenty-first — `ResultsTable.setDefaultHeadings` and
#: `GenericDialog.addCheckboxGroup`, over three of `ij.plugin.filter.Analyzer`'s five rows.
#: **Two names for a five-row class, and the interesting half is which name is absent**:
#: `ij.process.ImageStatistics`, which PyFiji has no line of and which three other tickets
#: name, is not in `SITES` because no row refuses on it. `Analyze > Measure` stops two
#: methods above it, in a table PyFiji already builds eleven hundred lines of, and a name
#: here with no live refusal is dead vocabulary by this table's own rule.
#:
#: Moved again by [#306](https://github.com/aseeber/PyFiji/issues/306), which added the
#: twenty-second and twenty-third — `a menu bar that gains a row after the build` and
#: `Menus.uninstallPlugin`, over three of `ij.plugin.Hotkeys`' seven rows. **Both are
#: `ij.Menus`, and this is the first time one file has supplied two entries at once**; both
#: went straight into `NARROW`, which is the second thing that had never happened. The reading
#: is that the two are ij1's only run-time writers of a menu, so the walk finds them from
#: nowhere else — a narrow mechanism is not a small one, it is one with few callers.
#: That commit moved the digest **twice**, and the second move is the one worth reading: the two
#: new mechanisms cost one re-derivation, and `_edges` borrowing `macro_fork._guard_tests`
#: (below) cost the other — every reading in the asset, because a guard read as one literal
#: where ij1 wrote two is a lost edge on every arm that has one.
#: Moved again by [#324](https://github.com/aseeber/PyFiji/issues/324), which added the
#: twenty-fourth and twenty-fifth — `ij.process.FHT` and
#: `GridBagLayout's column-growth pass`, over two of `ij.plugin.FFT`'s five rows. **The
#: second is the first entry here whose mechanism has no node in ij1's class graph**, because
#: it is `java.awt.GridBagLayout`'s and AWT is not ij1, so its site set is an admitted
#: substitute rather than the mechanism — read its own note. #290's answer to that
#: situation, leaving the gap in prose, was not available: there the row named a second
#: mechanism with a real site, and here the layout is a row's *only* refusal, so prose could
#: not discharge it.
#:
#: The other three of #324's five rows run, and the reason is
#: `docs/wayfinder/command-effects.tsv:316-323`: two of the three were measured as `THREW`
#: with the same one-line error and the third is four crops and four inserts.
#: `ij.plugin.filter.RankFilters` still holds the best ratio this table has priced — one name
#: over ten rows, #328 — and #324's is two over five. **What is new here is which row was
#: expensive**: the class's `silent` one, which is the opposite of what `--pane tier`'s
#: predicate suggests about a row that moved nothing on either specimen.
#:
#: Moved by [#326](https://github.com/aseeber/PyFiji/issues/326) **with no vocabulary change at
#: all** — 25 mechanisms in and 25 out, and the only lines that differ are twenty-two of the
#: twenty-five `sealed` rows: twenty-one by exactly ten in the same direction (`RoiManager`'s
#: 357/65 -> 347/75 against an unchanged population of 422) and `a displayed ResultsTable` by
#: nine (359/63 -> 350/72). That nine was already the branch's reading against `50f0516`,
#: before #324 landed, so it is not the merge's doing; why one of the ten was already sealed
#: for that one mechanism is a reading owed and not taken here. The three that do not move
#: -- `ImageJ.quit` (1/421), `Menus.uninstallPlugin` (1/421) and `a menu bar that gains a row
#: after the build` (2/420) -- read the same in all four trees. `calibrate`'s docstring is where this is expected: `sealed` asks what
#: PyFiji has built and is computed rather than pinned for that reason.
#:
#: **The ten rows are the same ten for every mechanism that moved by ten, and they are named** in
#: `docs/wayfinder/organizer-rows.md` §5 — nine `ij.plugin.frame.*` rows plus `Threads`, each of
#: which calls `WindowManager.addWindow(this)` in its own constructor (`Channels.java:59` and
#: eight like it; `ThreadLister.java:22` reaches it through `ij.text.TextWindow`). #326 built
#: `WindowManager.add_window`, so all ten walks now stop there before reaching any mechanism
#: site. Worth reading rather than counting: `add_window` omits `Menus.insertWindowMenuItem` in
#: a **comment**, and `barrier` above asks only whether a `NotTranscribed` is reachable — so
#: half of ij1's two statements reads as a whole barrier, and every one of the ten still
#: refuses one call further in. The verdict did not move; only the citation did, which is this
#: file's own ruling about what a query derives.
#:
#: Moved again by [#308](https://github.com/aseeber/PyFiji/issues/308), which added the
#: twenty-sixth and twenty-seventh — `GenericDialog.enableYesNoCancel` and
#: `java.awt.print.PrinterJob`, over both of `ij.plugin.filter.Printer`'s rows. **The second is
#: the fourth member of `NARROW`, and it is the case `NARROW_REACH`'s own note said raising the
#: constant to `2` might one day sweep in.** That note reads *"could in principle sweep in a
#: mechanism that reaches two different arms and so genuinely owes `partial > guarded`"* — and
#: this is exactly such a mechanism, `setup` and `print` being two arms of one class, and it
#: **does not owe it**: `guarded`, `partial` and `sealed` all read 420, so the completions buy
#: nothing here either. The hazard the constant was raised under has now arrived once and not
#: bitten, which is a measurement about that constant and not a licence to raise it again.
#:
#: The other half of the pair is the ordinary case beside it: `enableYesNoCancel` has seven
#: call sites in five files outside `GenericDialog`, one of them in the population, and reads
#: 2/55/65 like every other widget-shaped entry here.
#:
#: Moved again by [#321](https://github.com/aseeber/PyFiji/issues/321), and **it is the first
#: re-derivation on this list that moved a reading of a mechanism it did not add.** Three
#: changes, in the order they were forced:
#:
#: * the twenty-eighth name, `a listener registry`, with four sites in four files — the only
#:   entry here whose row wants every one of them at once;
#: * `ij.text.TextWindow` joins `a non-image top-level window`, which is why that entry's
#:   `name` reading goes 111 -> 118 and its `partial` 367 -> 412: the class is named by seven
#:   more files than the three frames were, and the completions now expand a constructor a
#:   great many rows reach. The node is also `a displayed ResultsTable`'s and the sharing is
#:   ij1's — see that entry;
#: * `super(...)` becomes an edge (`_targets`), which is what the `second-reading:` clause
#:   asked for: two `PlugInFrame` subclasses reach their window on the constructor's first
#:   statement and no other route, and the walk could not see the statement.
#:
#: The `sealed` column for that entry goes 347 -> 357, so the reading got *less*
#: discriminating — which is #166's §4 arriving from the other side. A walk that gains a real
#: edge rules fewer rows out, and this file's whole ruling is that its discrimination is a
#: measure of its own incompleteness.
#:
#: Moved again by [#372](https://github.com/aseeber/PyFiji/issues/372), which added **no
#: mechanism name at all** — the twenty-eight are the twenty-eight — and moved exactly one
#: column: `sealed`'s `reaches` falls by **13 for every one of the 28** and its `ruled_out`
#: rises by 13. Every other reading is unchanged to the row, on an unchanged population.
#:
#: **The fourteen rows that ticket built are measured *not* to be the cause**, which is the
#: half worth writing down. `python tools/port_barrier.py --method LutLoader.run` says
#: `refuses` with **138 refusals behind it** — the nearest two being that class's own
#: `_open_binary_lut` and `_open_text_lut`, and then `OpenDialog._open` and `j_open` — and
#: `--method LutLoader._show_lut` says `refuses` as well. So `sealed` cannot prune a single
#: path through this new class, and a reader who assumed fourteen new built rows must be
#: thirteen ruled-out ones would have the arithmetic nearly right and the mechanism wrong.
#:
#: What the ticket also added is three small methods **other** rows' paths run through:
#: `image_processor.set_color_model` (`ImageProcessor.setColorModel`),
#: `composite_image.set_current_channel_lut` (`CompositeImage.setChannelLut(LUT)`) and
#: `lut.Lut.create_inverted_lut` (`LUT.createInvertedLut`). Each is transcribed with nothing
#: refusing behind it, which is what a barrier is and what `sealed` prunes on. That is a
#: **candidate** cause and it is left as one: this file's own ruling is that the walk derives
#: a citation and not a verdict, and identifying which 13 of the 422 rows moved is a
#: `--witness` per row rather than a reading of this table. The uniformity across all 28
#: mechanisms is the evidence that whatever moved sits *above* the mechanisms rather than
#: beside any of them.
#:
#: **Re-derived by [#331](https://github.com/aseeber/PyFiji/issues/331), and the whole delta
#: is one row.** `method` goes 421 -> 422 and `guarded` 420 -> 421 **uniformly across all 28
#: mechanisms** — ruled_out 1 -> 0 and 2 -> 1 — because `ij.plugin.TextFileReader` had no
#: outgoing edge in the graph at all: its one statement is `new ij.text.TextWindow(...)`,
#: spelled with the package because the class is never imported, and `_NEW` was anchored on
#: an upper-case name straight after `new`. A class with no edges is ruled out of every
#: mechanism by every walk that follows edges, which is why the move is the same number
#: twenty-eight times and why the uniformity means the opposite of what the paragraph above
#: reads it as there: *above* the mechanisms because it is a hole in the graph, not because a
#: barrier moved.
#:
#: Two readings move once: `a non-image top-level window`'s `partial` 412 -> 413 and `sealed`
#: 344 -> 345, the row now reaching the site it names. That is the `second-reading:` clause
#: closing — the port said `File ▸ Import ▸ Text File... ` waits on that window and the walk
#: ruled the row out — and it is the second time that clause has found a missing edge rather
#: than a wrong ruling (#321's `super(` was the first).
#:
#: **Re-derived by [#301](https://github.com/aseeber/PyFiji/issues/301), and the delta has two
#: causes that have to be read apart.** Twelve rows are new — two mechanisms times six
#: readings, `GenericDialog.addTextAreas` and `ij.gui.HistogramWindow` — and that moves no
#: existing number at all. The five rows that *changed* are `_sibling_bases`', the third
#: missing edge the `second-reading:` clause has found after #321's `super(` and #331's
#: package-qualified `new`: a class declared beside another in one `.java` file had no node,
#: so every `var.method()` call on a variable of that type was silently not an edge. Six of
#: ij1's 33 such classes resolve to an in-tree base, and the reading that moves is
#: `GenericDialog.addPanel`'s `sealed` — the row now reaching the site it names, which is
#: exactly the shape #331's paragraph above describes.
#:
#: **`ij.gui.HistogramWindow` joined `NARROW` on the same commit**, derived rather than
#: chosen: ~~`new HistogramWindow(` has three callers in the tree~~ (**two**, measured at
#: [#598](https://github.com/aseeber/PyFiji/issues/598) — `HistogramPlot.java:371` and
#: `Distribution.java:117`) and `guarded` rules out all but one of the 422, so the pin
#: fired in the direction it exists to fire in. That is the first time a member has arrived
#: as a finding on the commit that created the mechanism. **It left at #598 by being paid**,
#: the first member of that tuple to go that way.
#:
#: **Re-derived by [#356](https://github.com/aseeber/PyFiji/issues/356), and this delta has
#: only the first of those two causes.** Six rows are new — one mechanism,
#: `ij.gui.MultiLineLabel`, times six readings — and not one existing row changed, which is
#: what a mechanism arriving *with no new edges* looks like: the class was already in the tree
#: and already reachable, and what was missing was a `SITES` key pointing at it. So this
#: re-derivation is the clean case #301's note had to be read apart from, and the two together
#: are the pair that says which kind of delta a digest change is.
#:
#: **Re-derived by [#380](https://github.com/aseeber/PyFiji/issues/380), and it is #356's kind
#: twice over.** Six rows are new — one mechanism, `java.awt.Robot`, times six readings — and
#: not one existing row changed, measured as `git diff --numstat` on the asset: `6 0`. That is
#: the clean shape again, and here it is *load-bearing* rather than incidental, because the same
#: commit raised `NARROW_REACH` from 2 to 3. A threshold that widens the derived narrow set
#: could in principle have moved a reading of some other mechanism; the unchanged 210 rows are
#: the evidence that it did not, and `NARROW`'s two-way pin is the evidence that it swept in
#: nothing but the mechanism it was raised for.
#:
#: **Re-derived by [#352](https://github.com/aseeber/PyFiji/issues/352), and it is the first
#: delta in this asset's history that is a *subtraction*.** Six rows are gone — one mechanism,
#: `ij.process.FHT`, times six readings — and not one surviving row changed, which is the
#: mirror image of #356's clean case and says the same thing about the walk: the class is
#: still in ij1's tree and still reachable, and what left was a `SITES` key, because the
#: mechanism was **paid**. 35 mechanisms down to 34.
#:
#: The re-derivation costs nothing a Python module could have changed, which is #406's
#: reading: the walk is over `build/ij1src/` and `ij1/fht.py` landing cannot move an edge of
#: it. So `--write` was run here for exactly one reason — to drop the rows whose key no
#: longer exists — and the `0 added, 6 removed` in the ticket's numstat is that claim's
#: evidence.
#:
#: **Re-derived by [#426](https://github.com/aseeber/PyFiji/issues/426), and the whole delta
#: is one reading moving one distance.** 28 rows changed, `git diff --numstat` on the asset
#: reads `28 28`, and **every one of the 28 is a `sealed` row and every one moves by exactly
#: -2**. Nothing was added or removed, so no mechanism joined or left and 36 x 6 is still the
#: shape; 28 of the 36 moved and the other 8 did not.
#:
#: **The direction is the mirror of the entry above that moved `sealed` by +10, and the cause
#: is the same clause.** `sealed` prunes on a barrier — a method transcribed with nothing
#: refusing behind it — so a method that *gains* a refusal stops being one. This ticket added
#: nine refusals, seven of which name `ImageProcessor.drawString`, and two of the 422 rows
#: therefore stopped being pruned for every mechanism that pruned through them. Adding
#: barriers raised the reading there; adding refusals lowers it here.
#:
#: **That `sealed` reads PyFiji at all was measured rather than argued.** The entry above says
#: the walk is over `build/ij1src/` and a Python module landing cannot move an edge of it,
#: which is true of the other five readings and is why they are identical here. `sealed` is
#: the exception, and the witness is a pair of runs rather than a reading of this file: clean
#: `main` re-derives its committed asset with **0 findings**, this branch does not, and the
#: only files that differ between them are PyFiji's own. The uniformity across the 28 is then
#: #331's evidence, unchanged — whatever moved sits *above* the mechanisms, and identifying
#: which 2 of the 422 rows it was is a `--witness` per row rather than a reading of this
#: table.
#: **Re-derived by [#445](https://github.com/aseeber/PyFiji/issues/445), and this one is a
#: *widening* where both entries above were a shift.** `git diff --numstat` on the asset reads
#: `66 66`: **0 added, 0 removed**, so the shape is still 38 x 6 and no mechanism joined or
#: left; 66 of the 228 rows changed, and **every one of the 66 moves `reaches` up and
#: `ruled_out` down by the same amount**, which is the conservation this table owes
#: (`reaches + ruled_out == of_rows`) holding through the change.
#:
#: Two causes, and the second is the larger.
#:
#: **One site set gained two members**, so `java.awt.Graphics2D's own rasterisation` moved on
#: all five of its non-trivial readings at once — `method` 1 -> 422, `guarded` 1 -> 421,
#: `partial` 1 -> 397, `sealed` 1 -> 340, `name` 5 -> 280. That is what naming a method of
#: `ij.process.ImageProcessor` costs: every row that touches a processor reaches it, which is
#: `SITES`' own note saying the site had been *narrower* than the mechanism and is now wider
#: than the rows it blocks. The reading is the one `GenericDialog.addPanel` carries — a site
#: reached without being the whole mechanism — and it is why that member left `NARROW`.
#:
#: **And `Tree._method_spans` stopped losing nodes**, which moved 61 rows across 33 other
#: mechanisms: `partial` +30 on 22 of them and `sealed` +6 on 27, with a tail of ones. Both are
#: the same fact — `ij/process/ImageProcessor.java` went from 84 method nodes to 180, because a
#: `{` inside a `//` comment had been running `drawDot`'s span to the end of the file — and the
#: direction is the safe one: a walk that could not see two thirds of the most-called class in
#: ij1 was **under**-reporting reach, and under-reporting is the direction that hides a gate.
#: `_NOISE`'s note has the measurement and says why the fix is here rather than in
#: `macro_fork`.
#:
#: The uniformity is worth the same reading #426's entry gave its own: +30 on 22 mechanisms and
#: +6 on 27 is one change sitting *above* the mechanisms, not thirty-three separate ones, and
#: identifying which rows moved is a `--witness` per row rather than a reading of this table.
#: **Re-derived by [#378](https://github.com/aseeber/PyFiji/issues/378), and it is the first
#: entry here that is purely a *narrowing*.** `git diff --numstat` on the asset reads `0 12`:
#: **0 added, 12 removed**, so the shape goes 46 x 6 to **44 x 6** and not one of the 264
#: surviving rows changed by a digit. The twelve that left are two mechanisms' six readings
#: each — `GenericDialog.addCheckboxGroup` and `GenericDialog.enableYesNoCancel`, both built
#: for `Analyze ▸ Tools ▸ Scale Bar...` and retired from `command_survey.MECHANISM_NAMES`.
#:
#: Every entry above moved *numbers*: a site set gained a member, or the walk stopped losing
#: nodes, and rows shifted between `reaches` and `ruled_out`. This one moves no number at all,
#: which is what paying a mechanism looks like in this table as opposed to reading one better.
#: The distinction is worth the line because the two are indistinguishable from the digest
#: alone, and a table that only ever grew would have made the difference invisible.
#:
#: `Analyze ▸ Tools ▸ Calibration Bar...` changing hands in the same commit — from the retired
#: widget to `ImagePlus.flatten` — costs this asset **nothing**, and that is the right answer
#: rather than a missed update: what these rows count is which rows *reach* a mechanism's sites
#: in the 1.54p tree, and `CalibrationBar.run:132` reached `ImagePlus.flatten` before anybody
#: filed it there. Where a row is filed is `command_survey`'s reading; what a row reaches is
#: this one's, and the commit that separates them is the commit that proves they are two.
#: **[#493](https://github.com/aseeber/PyFiji/issues/493) is the largest single re-derivation
#: this asset has had**: 44 mechanisms x 6 readings became 48 x 6, one entry retired and five
#: declared, so 30 rows came out and 6 went in. `a displayed ResultsTable` was built, and the
#: five that replaced it are the five stopping points it had been standing in front of. Worth
#: separating from the two shapes above: #451 renamed a mechanism and the rows were identical,
#: #378 retired two and every survivor was byte-identical, and this one **adds** — the first
#: time the asset has grown on a ticket that built something rather than one that found
#: something.
#: **[#494](https://github.com/aseeber/PyFiji/issues/494) is the first re-derivation that only
#: subtracts**: 48 mechanisms x 6 readings became 43 x 6, so 30 rows came out and **none went
#: in**, and every one of the 258 rows that survived is byte-identical. The five that left are
#: `ij.io.ImageWriter`, `ij.io.TextEncoder`, `ij.plugin.BMP_Writer`, `ij.plugin.PNM_Writer` and
#: `ij.plugin.FITS_Writer`, retired from `command_survey.MECHANISM_NAMES` in the same commit
#: because the six `File ▸ Save As` rows behind them run.
#:
#: It completes a set the four entries above had left one short. #451 renamed a mechanism and
#: no row moved; #378 retired two and every survivor was byte-identical; #493 built one and the
#: asset **grew**, because the name that left was standing in front of five that had not been
#: written down. This one builds five and the asset only shrinks — which is what happens when
#: the names that leave were standing in front of *nothing*. Read against #493 it is the
#: sharper of the two readings: an asset that grows on a landing says the queue's vocabulary
#: was hiding stopping points, and one that shrinks says it was not.
#: **[#507](https://github.com/aseeber/PyFiji/issues/507) is 44 x 6 to 46 x 6**: 6 rows out
#: for `ij.gui.MultiLineLabel`, 18 in for `AVI_Reader's RIFF demuxer`, `IJ.saveAs` and
#: `ResultsTable.saveAs`, and **every one of the 258 survivors byte-identical** — the third
#: re-derivation with that property and the first where it is the *point* rather than a
#: by-product. Nothing was built. One label ran, three were re-filed, and the only thing that
#: changed about ij1 is which four methods this table is asked about, so a survivor moving by
#: a digit would have meant the walk had changed under the ticket.
#:
#: Two of the three new readings are worth a sentence because they disagree about how useful
#: a site set is. `AVI_Reader's RIFF demuxer` comes back at `name = 2 / 422` — as narrow as the
#: entry it replaces, and the **same two rows**, because the demuxer and the label widget are
#: two statements of the same method. `IJ.saveAs` arrives at `name = 416 / 422`, the widest
#: `name` reading in the table: 416 of 422 rows mention `ij.IJ` somewhere, which is exactly
#: the over-report its `SITES` comment predicts for a dispatcher and is why the second node,
#: `saveAsTiff`, is there. The same ticket therefore produced this table's narrowest and
#: widest entries, from one pane, on one day — which is the strongest available evidence for
#: #150's own ruling that the 38-row *rows gated* table is a sketch.
#: Moved again by [#508](https://github.com/aseeber/PyFiji/issues/508), which **built**
#: `ResultsTable.setDefaultHeadings` and replaced it with `ij.gui.Plot` and
#: `ImageStatistics.getCentroid` — the two names its three labels left for. 46 mechanisms
#: to 47, and the two new rows sit at opposite ends of the `name` reading (12 of 422 for the
#: plot, 79 for the centroid) while agreeing exactly on `guarded`, which is what two
#: mechanisms gating one row each look like from here.
#: Moved again by [#510](https://github.com/aseeber/PyFiji/issues/510), which **built**
#: `ij.io.FileOpener` and replaced it with `TiffDecoder.getTiffInfo` — one name out, one in,
#: so the table stays at 47 mechanisms and six rows change. The pair is worth reading because
#: the replacement is **above** the retirement in the call graph rather than below it: two of
#: the retired entry's three labels ran, and the third turned out to stop one class earlier
#: than its refusal had claimed. The new entry's `name` reading is **1 of 422** — the
#: narrowest this table has ever produced, narrower than `AVI_Reader's RIFF demuxer`'s two —
#: because `TiffDecoder` is mentioned by exactly one of the 422 rows' classes, which is what a
#: decoder nothing but `ij.io.Opener` and this one plugin calls looks like from here. Its
#: other five readings are the retired entry's unchanged, which is the expected shape: the
#: two sites sit in the same strongly-connected component and the four wide readings cannot
#: tell them apart.
#: **Moved again by [#516](https://github.com/aseeber/PyFiji/issues/516), and this is the
#: largest single retirement the table has had: 47 mechanisms to 42, 30 rows out, 0 in, and
#: every one of the 252 survivors byte-identical.** `git diff --numstat` reads `0 30`, which
#: is the cleanest possible shape for a landing: five names left, nothing was re-filed, and
#: nothing about ij1 moved under the walk.
#:
#: The five are `ResultsTable.createTableFromImage`, `ResultsTable.getTableAsImage`,
#: `Opener.openResultsTable`, `Opener.openTable` — four of #493's five, built — and
#: `ResultsTable.saveAs`, which was never an absence. **Four built and one refuted on one
#: ticket**, and the asset cannot tell those two kinds of exit apart: both are a name
#: disappearing with its six rows. What tells them apart is `command_survey`'s own comment,
#: which says of each why it left, and the distinction matters because the refuted one is
#: the only mechanism this table has ever carried whose site the port **called on every run
#: of the label**. Its own `SITES` comment said so and ranked it anyway.
#:
#: Read against the three readings above, it is the fourth shape: #493 built one and the
#: asset grew (a name hiding stopping points), #494 built five and it only shrank (names
#: hiding nothing), #510 built one and replaced it one notch up (a name in the wrong place),
#: and this one empties a *group* — the four were one English phrase over two classes, and
#: a group dissolving is neither a growth nor a replacement. `simple_commands.MENU_GAPS`'s
#: third emptied line is the same event seen from the port.
#:
#: **[#519](https://github.com/aseeber/PyFiji/issues/519) is the same shape one size down and
#: a fifth thing to read off it: 37 mechanisms from 39, 12 rows out, 0 in, every survivor
#: byte-identical, `git diff --numstat` reading `0 12`.** Two names left, both built —
#: `ij.gui.ImageRoi` and `OverlayCommands.listRois` — and they are the last two of #493's
#: five-way split, so the group that #516 emptied is now empty in the stronger sense that
#: *every* name it ever produced has been paid.
#:
#: What that adds is a reading about the split itself, and it is not flattering to this
#: table. #493 separated `a displayed ResultsTable` into five names on the argument that each
#: was a different stopping point, and it was right: the five rows did not move together.
#: But the *order* the five were paid in ran from largest to smallest and nothing here could
#: have predicted it — `listRois`' six readings looked exactly like the four #516 paid, and
#: it turned out to be one `Roi` method and two `ResultsTable` statements. **A site set
#: records where a gap is and has no term at all for how big it is**, which is why the
#: ranking this file feeds has to be read beside the mechanism's own ticket and never
#: instead of it.
#:
#: **[#525](https://github.com/aseeber/PyFiji/issues/525) is the smallest of these and the
#: first where the departing entry's own measurement argued against it**: 34 mechanisms from
#: 35, 6 rows out, 0 in, every survivor byte-identical, `git diff --numstat` reading `0 6`.
#: One name left — `GenericDialog.addToSameRow`, built — and the comment that left with it
#: had counted ten call sites in the pinned tree and read them as evidence of *narrowness*.
#: They were also, every one of them, calls into `ij.gui.GenericDialog`, which is to say
#: into a class this port had two thousand lines of. The reading this table cannot make is
#: therefore sharper than *"how big is the gap"*: it cannot say whether the gap is on **our
#: side of a seam or theirs**, and a one-member node on a method of a class the port already
#: builds is the shape where that question is worth asking before a ticket is written.
#:
#: **[#527](https://github.com/aseeber/PyFiji/issues/527) is the first swap this asset has
#: recorded: 34 mechanisms, still 34, 6 rows out and 6 rows in, `git diff --numstat` reading
#: `6 6`.** Every entry before it moved the count — #352 and #525 subtracted, #510 replaced
#: one name with another at the same size, #516 and #519 emptied a group. This one takes
#: `a floating paste selection` out and puts `IJ.setAutoThreshold` in, and the two are the
#: *same row's* before and after: `Benchmark` stopped at `Benchmark.java:97` and now stops
#: at `:98`.
#:
#: What that is worth reading is in the two sets of numbers, which disagree about whether
#: anything happened. The old entry read `name 160/262`, `sealed 337/85`; the new one reads
#: `name 405/17`, `sealed 330/92`. So the **name** reading moved by an order of magnitude —
#: *"paste"* is a word 262 of ij1's classes contain and `IJ.setAutoThreshold` is one 17 do —
#: while `sealed`, the reading the ranking actually uses, moved by seven rows. A swap that
#: looks enormous in the cheapest reading and ordinary in the dearest one is the clearest
#: evidence this file has produced for why six readings are kept rather than one, and it is
#: the first time the two have disagreed in **direction of surprise** rather than in degree.
#:
#: The departure itself is a kind this ledger has not had: the mechanism is **still absent**.
#: `ij1/image_plus.py`'s `paste` declines it by name and a click reaches the raise; what
#: ended is the claim that a row of the measured inventory waits on it, because
#: `ImagePlus.java:2970` forks on `IJ.isMacro()` and both committed cells were taken on the
#: other arm. See the retirement note in `SITES`, and `command_survey.MECHANISM_NAMES` for
#: the six kinds of exit this now makes — a count #527 had to derive, because the repo's
#: two running totals of that taxonomy had drifted apart and neither contained the other's
#: last member.
#:
#: **Moved again by [#529](https://github.com/aseeber/PyFiji/issues/529), the second swap in
#: this ledger and the second in three tickets** — six rows out, six in, `git diff --numstat`
#: reading `6 6` for the second time ever after reading it for the first time two commits
#: ago. `a menu bar rebuilt and replaced after the build` leaves with `Help > Refresh Menus`
#: running, and `a plugins directory PyFiji may write into` arrives carrying the row that
#: stayed.
#:
#: **Five of the six readings did not move at all, and that is the finding.** The old entry
#: read `name 83/339`, `class 422/0`, `method 422/0`, `guarded 421/1`, `partial 397/25`,
#: `sealed 330/92`; the new one is identical in every one of those but `partial`, which reads
#: `400/22`. Both sites are methods of `ij.Menus`, so the two cheapest readings — which key on
#: the class — *cannot* tell `updateImageJMenus` from `getPlugInsPath`, and neither can
#: `sealed`. Only `partial`, which follows the argument through a guard, says the two
#: statements are reached by different sets of rows, and it says so by three rows.
#:
#: Read that against the entry above it, which is the exact opposite specimen: #527's swap
#: moved the cheapest reading by an order of magnitude and the dearest by seven rows. **Two
#: consecutive swaps have now disagreed about which readings are sensitive, in opposite
#: directions** — which is a stronger argument for keeping six than either was alone, because
#: a reader who had only #527's would have concluded that `name` is the volatile one and
#: `sealed` the stable one, and this swap moves neither.
#:
#: **[#536](https://github.com/aseeber/PyFiji/issues/536) is the first move of this asset
#: that is not a swap**: `ij.gui.NonBlockingGenericDialog` leaves and nothing arrives, so the
#: file goes 210 data rows to 204 and `git diff --numstat` reads `0 6` where the last two
#: moves read `6 6`. The mechanism was paid in full and its two labels re-filed onto
#: `GenericDialog.addPanel`, an entry already in the vocabulary — a departure with no
#: arrival is what retiring a name costs this file, and it had not happened before because
#: every earlier retirement here replaced one name with another.
#:
#: The six readings it took with it are tabulated in the retirement note in `SITES`, against
#: `GenericDialog.addPanel`'s, which do not move. The short version is the third disagreement
#: in three tickets about which reading is sensitive: `class`, `method` and `guarded` scored
#: the two mechanisms **identically**, `partial` and `sealed` separated them by 3 rows and 2,
#: and `name` separated them by 323 — because no row-backing class in ij1 writes the word
#: `NonBlockingGenericDialog` at all. Three tickets, three different sensitive readings.
#:
#: **[#537](https://github.com/aseeber/PyFiji/issues/537) is the second departure with no
#: arrival and the first move of this asset where a reading moves for *every entry at once*.**
#: `ij.plugin.frame.RoiManager` retires — built, with all three of its labels running — so the
#: file goes 204 data rows to 198 and `git diff --numstat` reads `25 31`: six deletions and
#: **twenty-five rewritten lines, every one of them a `sealed` row**.
#:
#: The entry's own six readings, for the record, were `name 137/285`, `class 422/0`,
#: `method 422/0`, `guarded 421/1`, `partial 397/25`, `sealed 330/92`. The fourth disagreement
#: in four tickets about which reading is sensitive is that **this time none of them is**: the
#: retired entry's `class`, `method`, `guarded` and `partial` are the vocabulary's own
#: unremarkable middle, and `name` at 137 only says that 137 row-backing classes in ij1 write
#: the word `RoiManager` somewhere — which is a fact about how widely used the manager is and
#: not about what the two overlay rows needed.
#:
#: **What moved instead is `sealed`, by exactly `+2` on 25 of the 33 surviving entries and by
#: nothing on the other eight**, and the eight are the ones whose `sealed` reach is already
#: 1, 2 or 3 rows (`ImageJ.quit`, `Menus.uninstallPlugin`, `java.awt.Robot` and five more).
#: That is what a *port-side* landing looks like in a table of ij1 readings: `sealed` is the
#: one reading that asks what PyFiji has built, so building a module moves it everywhere the
#: newly-unsealed rows can walk, and leaves it alone where those rows cannot reach at all.
#:
#: **And the two rows that newly reach are not the three this ticket landed.** Derived against
#: a worktree of the base commit: `Image ▸ Overlay ▸ Hide Overlay` and `Show Overlay`, both of
#: which already **ran** before this ticket. They move because their arms stopped being a sentence
#: about `RoiManager.getInstance()` and became a call into `ij1/roi_manager.py`, so the sealed
#: walk now has somewhere to go from them; `From ROI Manager`, `To ROI Manager` and
#: `ROI Manager...` were reaching under this reading already. A reading that counts how far a
#: walk gets moves for the rows that gained a **callee**, not for the rows that gained an
#: answer — which is the sharpest specimen this ledger has of `sealed` measuring the port and
#: `name` measuring ij1.
#: [#539](https://github.com/aseeber/PyFiji/issues/539) retires `Toolbar.repaintTool`, 33
#: mechanisms to **32**, and `git diff --numstat` reads `24 30`: the entry's six readings
#: deleted and **twenty-four rewritten lines, every one of them a `sealed` row** — the
#: surviving entries' other five readings do not move at all.
#:
#: **And every one of the twenty-four moves by exactly `-1`**, where #537's moved by `+2`.
#: That is this ledger's first *fall*, and the direction is the whole finding: `sealed`
#: stops where PyFiji has built the method and everything it needs, so a landing can seal a
#: node either *below* a row (which opens the walk, #537) or *across* it (which cuts the
#: walk off). Three nodes newly cross the barrier here — `Toolbar.getInstance`,
#: `Toolbar.repaintTool` and `Toolbar.toolIndex` — and they sit on the way out of one row.
#:
#: **The row that left is `Edit ▸ Options ▸ Colors...`, which this ticket never opened.**
#: Derived rather than inferred, by re-running the walk with those three nodes forced
#: outside the barrier, with `ij.macro.Interpreter` as the probe (one of the twenty-four):
#: `was 332, now 331, left ['Colors... @ Edit > Options > Colors...']`, joined none.
#: `ij.plugin.Colors.run` reaches `Toolbar.setForegroundColor` and
#: `setBackgroundColor`, whose bodies are `repaintTool(DROPPER)` and `repaintTool(i)`
#: (`Toolbar.java:945`, `:948`, `:965`). `grep -rn "repaintTool" ij/` gives **thirteen** hits
#: in exactly **two** files — `ij/gui/Toolbar.java` and `ij/gui/RoiDefaultsDialog.java` — so
#: the method has one caller outside its own class and that caller is the row this ticket
#: landed, while every route that *loses* reach goes through the eleven inside `Toolbar`.
#: The row that moves is the row that **calls** the method this ticket built, not the row
#: that waited on it.
#:
#: `Roi Defaults...` — the row that waited on it, and the one that now runs — moves by
#: **zero** under every reading, because its own route to each site never went through
#: `Toolbar` and `RoiDefaultsDialog.dialogItemChanged` does *not* cross the barrier even now
#: (`barrier(("ij.gui.RoiDefaultsDialog", "dialogItemChanged"))` is still false: `sealed`
#: wants *"built, and everything it needs"*, and this method's `get_string_fields` chain
#: does not clear it). #537 recorded *"a landing's `sealed` delta names rows that already
#: ran"*; this is the same sentence with the sign flipped, and the two together say `sealed`
#: is a reading of the **call graph's new boundaries** and never of the ticket's subject.
#: **Moved again by [#538](https://github.com/aseeber/PyFiji/issues/538), and this one is
#: neither a swap nor an arrival: the vocabulary did not move at all.** `a listener registry`
#: keeps its key and loses every one of its four sites, because the ticket **built** them —
#: `IJ.addEventListener`, `Executer.addCommandListener`, `ImagePlus.addImageListener` and
#: `Roi.addRoiListener` are all in the port now — and the row still refusing on that name
#: wants six AWT registries instead. So the asset moves on an entry whose name no instrument
#: can see move, which is the one shape neither #527's swap nor #529's could produce. Four
#: nodes out, two in.
#:
#: **The reading that moves is `name`, by 291 rows**: 420/2 to 129/293, the largest single
#: movement any entry on this list has recorded. That is #527's direction and not #529's —
#: the third swap splits the tie the second one described — and the reason is plain once
#: seen: the old sites were four methods on `ij.IJ`, `ij.Executer`, `ij.ImagePlus` and
#: `ij.gui.Roi`, four of the most-mentioned class names in the tree, so a textual reading
#: said *"reached"* of nearly everything. The new ones are two constructors on two display
#: classes. `class`, `method` and `guarded` do not move; `partial` moves by one row and
#: `sealed` by twelve.
#:
#: **And `sealed` rose by exactly six on twenty-two of the thirty-one other entries**, on
#: unchanged site sets, which is the second thing this landing measured and the one nobody
#: asked for. `sealed` prunes on `claim_audit.transcribes`; #538 transcribed eleven ij1
#: methods across four files, and the arithmetic of that is six fewer rows ruled out
#: **everywhere** rather than on the entry that gained them. A reading whose discrimination
#: is a measure of its own incompleteness (this file's standing ruling) gets *less*
#: discriminating as the port gets more complete, uniformly — which is #372's "13 for every
#: one of the 28" arriving a second time, from a commit that built code rather than one that
#: changed the walk.
#:
#: The other nine entries are the ledger's own control group and they split two ways. Eight
#: do not move at all, and they are the eight #537's entry above already named — `ImageJ.quit`,
#: `Menus.uninstallPlugin`, `java.awt.Robot` and five more, whose `sealed` reach is 1, 2 or 3
#: rows, so there is nothing downstream of them for a newly-unsealed method to be downstream
#: *of*. The ninth is `a non-image top-level window`, which moves by **four** rather than six
#: because its own site set already reached past two of the eleven methods that landed —
#: `tests/test_text_window.py` is where that figure is pinned, and the gap between its four
#: and the common six is the honest measure of how much of this landing that entry had
#: already been counting.
#:
#: **Derived against a worktree of the base commit rather than attributed**, which is the
#: only way to tell a `+6` the landing caused from a `+6` the four commits between this
#: branch and `main` caused: all twenty-six moved rows were read off
#: `git show main:docs/wayfinder/mechanism-reach.tsv` and the re-derived file, key by key.
#:
#: **[#546](https://github.com/aseeber/PyFiji/issues/546) is `0 6` — the first movement in
#: this asset's history that rewrites nothing at all.** 32 entries to 31,
#: `FileSaver.saveAsZip's ZipOutputStream wrap` out, nothing in, and `git diff --numstat`
#: reading six deletions against **zero** modifications. Every retirement before it moved at
#: least one surviving row: #517's read `30 48`, and its own note says why — the two names it
#: retired *re-filed* onto `ImagePlus.flatten`, so that entry's `name` reading grew by the
#: labels it inherited. #549's read `23 29` and rewrote `sealed` on twenty-three of the
#: thirty-one survivors, because landing a `Roi` type unseals methods half the table walks
#: through.
#:
#: Two properties of this entry are what make the difference, and both are visible in the
#: rows that left. Its `sealed` reach was **1** — one row, `ZIP...` — so there was nothing
#: downstream of its site for anybody else's walk to be waiting on, and nothing to unseal.
#: And its label left the queue rather than moving, so no surviving `name` reading could
#: inherit it. A retirement moves this table by however much the retired entry was *between*
#: other entries and their rows, which is a quantity the table already prints as `sealed` and
#: which nothing had read that way before.
#:
#: **[#553](https://github.com/aseeber/PyFiji/issues/553) is `0 6` as well, 29 entries to 28,
#: and it is the test of the sentence above.** That reading said a retirement moves this table
#: by however much the retired entry was *between* other entries and their rows, and offered
#: `sealed == 1` as the quantity. `GenericDialog.addPanel`'s `sealed` reach was **334 of 422**,
#: against #546's 1 — and the asset still came out with zero modified rows. So the rule as
#: written is sufficient and not necessary, and the term it was missing is the one #517
#: supplies from the other side: what rewrites a surviving row is a label **re-filing onto
#: it** or a node **unsealing under it**, and this ticket did neither to anything in the
#: table. Three of the four labels re-filed onto `ij.io.DirectoryChooser` — whose `name`
#: reading is a grep for the class in row-backing sources and so cannot see a refusal
#: sentence change — and the method that got built is a leaf nobody else's walk passes
#: through. A high `sealed` says how many rows a site stands in front of; it says nothing
#: about how many *other sites* stand behind it, and only the second moves this file.
#:
#: The sharpest control on that is one row down in the asset itself:
#: `GenericDialog.addTextAreas` is the **same class**, one statement away in two of the same
#: dialogs, and its six readings come out byte-identical across this commit — `sealed` 333
#: of 422 before and after — so a sibling site in the method that was built does not move
#: either. `addPanel` was a leaf of this walk and not a corridor.
#:
#: **[#561](https://github.com/aseeber/PyFiji/issues/561) is `18 24`, 28 entries to 27, and it
#: ends a run of three consecutive byte-identical landings by doing exactly what the sentence
#: above predicts.** `ij.io.DirectoryChooser` retires — six rows out — and **eighteen
#: surviving rows are rewritten, every one of them a `sealed` reading and every one by
#: exactly −4**: `333 89` becomes `329 93` on thirteen entries, with `a listener registry`
#: (342 → 338), `ij.gui.ImageWindow's replacing constructor` (341 → 337),
#: `an unmeasured Java2D advance` and `java.awt.Graphics2D's own rasterisation` (338 → 334),
#: `an overlay's label properties` (335 → 331) and `a modal message box` (334 → 330) each
#: moving by the same four off their own bases. No other reading of any entry moves at all.
#:
#: That is the **second** of #517's two terms, measured alone for the first time: not a label
#: re-filing onto a surviving entry, but a node **unsealing under** eighteen of them at once.
#: `sealed` prunes on a barrier — a method transcribed with nothing refusing behind it — and
#: this landing put four more rows behind one: `IJ.getDirectory`'s `else` stopped being a
#: `raise` and `ij.io.DirectoryChooser` became a class with no refusal on its built path, so
#: every walk that passes through `ij.IJ` on its way to a mechanism now finds four fewer rows
#: it can reach. The uniformity is the evidence that what moved sits *above* the mechanisms
#: rather than beside any of them, which is #324's reading of its own uniform −13.
#:
#: **And the one entry that gained four labels is not one of the eighteen's exceptions**:
#: `GenericDialog.addTextAreas` goes from 2 labels to 4 and its `name` reading does not move
#: at all, because `name` greps row-backing *sources* for the class and both new labels were
#: already backed by a module that names `ij.gui.GenericDialog`. So a re-file that doubles an
#: entry's label count can leave all six of its readings alone, which is the control #553's
#: paragraph above wanted and could not have: there `addTextAreas` was the untouched sibling,
#: and here it is the entry that *received* the labels and is still untouched.
#:
#: **[#562](https://github.com/aseeber/PyFiji/issues/562) is `0 6`, 27 entries to 26 — six
#: rows out and NOT ONE SURVIVING ROW REWRITTEN**, which is the third time in this asset's
#: history and the second in seven tickets. `GenericDialog.addTextAreas` retires by being
#: built, and the explanation #558 proposed for its three predecessors — *a narrow entry
#: whose sealed reach is 1 stood between nobody and nothing* — is refuted here the same way
#: that ticket refuted it for `addPanel`: this node's `sealed` reach was **329 of 422**, and
#: nothing moved.
#:
#: So the rule #558 left behind holds a second time and in the other direction. **What
#: rewrites a surviving row is a label re-filing onto it or a node unsealing beneath it, and
#: a retirement does neither by itself.** Two labels left the queue entirely and two re-filed
#: onto `ij.macro.Interpreter` — whose six readings are unmoved, because `name` greps
#: row-backing *sources* and `ij1/batch_processor.py` already named the interpreter in a
#: constant. That is the paragraph above's control read from the other side: there an entry
#: *received* two labels and did not move, and here one received two and did not move
#: either, for the same reason both times.
#:
#: Nothing unsealed, which the landing's own shape predicts: four whole-body refusals in
#: `ij1/convolver.py` became transcriptions and all four still read `refuses` to
#: `port_barrier`'s census, because what they reach is the `OpenDialog`/`SaveDialog` seam.
#: A barrier that does not move cannot prune a row.
#:
#: **[#570](https://github.com/aseeber/PyFiji/issues/570) moves it by a deletion and by
#: nothing else.** `ij.gui.ProfilePlot` left the vocabulary, so the asset goes 26 mechanisms
#: to 25 and `git diff --numstat` is `0 6` — six rows out, no row edited. That is the first
#: time this digest has moved on a commit that changed **no surviving entry's reading**:
#: #569's moved every entry's `sealed` by one, #563's held byte-identical five times running.
#: A name retiring and a name's reading changing are two different edits to this table and
#: only one of them is evidence about the port.
#: **[#578](https://github.com/aseeber/PyFiji/issues/578) moves `sealed` on every
#: surviving entry and nothing else**, which is #569's shape with a different sign and a
#: much larger step: `git diff --numstat` is `19 19`, nineteen rows rewritten and no row
#: added or removed, because the vocabulary is flat at 25 and only one reading moved.
#:
#: Seventeen methods **unsealed** on the common entries -- 328/94 to 345/77 -- and the
#: cause is a landing that built eleven modules under one queue label. `sealed` is the
#: strictest reading, *no refusal reachable anywhere below*, so a barrier that stops
#: refusing unseals everything above it; `generic_dialog.layout` is the one that did the
#: work here, since a dialog's geometry sits under a great many rows and its
#: `MultiLineLabel` refusal was the thing under them.
#:
#: **The macro language itself unsealed nothing**, and that is the reading to keep. Eleven
#: new modules, 384 named absences and one row made to run moved this column by zero; one
#: deleted `raise` in a class that was already built moved it by seventeen. What this
#: table measures is the *depth* of a refusal in the call graph and not the size of the
#: work that removed it — the same lesson `port_barrier`'s `REFUSING_DEFS` entry records
#: on the same commit from the opposite side, where four hundred absences cost one site.
#:
#: **[#580](https://github.com/aseeber/PyFiji/issues/580) moves it by a deletion and by
#: nothing else, exactly as #570 did**: `ij.gui.ImageWindow's replacing constructor` leaves
#: the vocabulary, the asset goes 25 mechanisms to 24, and `git diff --numstat` is `0 6` —
#: six rows out, no row edited.
#:
#: That is the second time this digest has moved on a commit that changed **no surviving
#: entry's reading**, and the two instances together say what the shape means. #570's entry
#: called it *a name retiring and a name's reading changing are two different edits to this
#: table*; this one adds the condition under which the first happens alone. The departing
#: entry was seeded on `("ij.gui.ImageWindow", "<init>")` — the only `<init>` seed this
#: table ever had — and an `<init>` seed is reachable from almost everything, so it sealed
#: nothing it was not already sealing through the class's other members. A mechanism whose
#: seed is a constructor cannot unseal anything by leaving.
#: **[#581](https://github.com/aseeber/PyFiji/issues/581) moves it by a deletion and by
#: nothing else, a THIRD consecutive time and a third distinct reason**: `git diff
#: --numstat` is `0 6` again, 24 mechanisms to 23, `TiffDecoder.getTiffInfo` out.
#:
#: Three in a row with the same `0 6` and three different causes is the entry. #570's seed
#: was a class nothing else named; #580's was the table's only `<init>`, which could not
#: unseal by leaving; and this one is a seed on a class **this port never transcribed at
#: all** — ADR 0012 gave `ij.io.TiffDecoder`'s IFD walk to `tifffile`, so the method that
#: paid this mechanism is `opener.get_tiff_info` and
#: `claim_audit.transcribed_classes()["ij.io.TiffDecoder"]` is `None` on both sides of the
#: commit. The seed was always a *reference* into ij1 rather than a pointer at a file here,
#: and a seed of that kind cannot unseal anything by leaving either — for a different
#: reason from #580's, and the pair bracket the two ways a departure can be silent.
#:
#: **The row that paid it is `File ▸ Import ▸ TIFF Virtual Stack...` and the class that
#: actually landed is `ij.VirtualStack`, which has never had an entry here.** That is the
#: `SITES` comment's point made in the digest: a refusal sentence names one mechanism, this
#: table is seeded off those sentences, and a row with two absences in front of it
#: contributes the nearer one. So this asset's vocabulary is a view of *first* absences and
#: the count of mechanisms is a lower bound on the count of things missing.
#:
#: **[#579](https://github.com/aseeber/PyFiji/issues/579) ends the `0 6` run with `1 1` —
#: one row rewritten, no row added or removed, and the vocabulary FLAT at 23.** That is a
#: shape this digest has never recorded: the four landings before it each moved the table by
#: deleting entries or by moving `sealed` across every entry at once, and this one moves a
#: single cell of a single surviving entry.
#:
#: `ij.gui.Plot` keeps its node and its **seed moves** — `<init>` out, `setStyle` in — so
#: `name` goes 12/410 to 13/409 and the other five readings do not move at all. One extra
#: row is ruled out by the loose reading and nothing is ruled out by any of the strict ones,
#: which is what a re-seeding inside a class whose other members are reachable from
#: everywhere looks like.
#:
#: **Why it had to be re-seeded is the finding, and it is about this file.** The `SITES`
#: comment justified the `<init>` seed with *"PyFiji has two constants of it and nothing
#: else, so the class is the absence"*, and
#: [#570](https://github.com/aseeber/PyFiji/issues/570) built 1,565 lines of the class —
#: including that constructor. The justification expired two tickets before the node moved,
#: and nothing could say so: `tools/claim_audit.py` resolves *sentences*, and a `SITES`
#: value is a tuple. So this table can hold a seed on a method the port has **built**, and
#: the only thing that notices is a ticket that opens the file.
#:
#: It also retires this table's last `<init>`. #580's entry said *"a mechanism whose seed is
#: a constructor cannot unseal anything by leaving"*; the `<init>` here goes by being
#: **superseded** rather than by leaving, and the one-row diff is what that distinction
#: looks like from the digest's side.
#:
#: **[#587](https://github.com/aseeber/PyFiji/issues/587) is `0 6` again, straight after
#: #579's `1 1`, and it is the first one where the six deleted rows were written by the
#: landing immediately before it.** `ij.gui.Plot` leaves: 23 mechanisms to 22, no surviving
#: entry rewritten, and the node that goes is the one #579 had just re-seeded.
#:
#: (No running total of `0 6`s. The three entries above each call themselves *the third
#: consecutive* from their own vantage and they cannot all be right; nothing here derives
#: the series, so this one says what it is and which landing it followed.)
#:
#: So the entry two paragraphs up gets its answer inside one ticket. #579 moved the seed
#: from `<init>` to `setStyle` because the justification had expired, and the move was
#: right — `name` went 12/410 to 13/409, one extra row correctly ruled out, and the witness
#: report's citation of this class got six hops longer because the seed got more precise.
#: The whole of that improvement lasted one landing. **That is not an argument against
#: re-seeding**, and it is worth being explicit: a stale seed on a *paid* method reports a
#: reach for an absence that is not there, which is a wrong reading however long it sits,
#: where a precise seed on a mechanism about to land is a correct reading that stops being
#: needed. The two failure modes are not symmetric and only one of them is a defect.
#:
#: And the departure is clean in a way the three before it were not: `setStyle` is a method
#: `ij1/plot.py` now **defines**, so `claim_audit.transcribed_classes()["ij.gui.Plot"]` is
#: `ij1/plot.py` and `transcribes("ij.gui.Plot", "setStyle")` is true on the commit that
#: deletes the seed. #570's, #580's and #581's departures were each silent for a different
#: reason — a class nothing else named, a constructor, a class never transcribed at all —
#: and this is the first where the tree can see what paid it.
#:
#: **[#589](https://github.com/aseeber/PyFiji/issues/589) is `0 6` again — 23 mechanisms to
#: 22, `an unmeasured Java2D advance` out, and NO SURVIVING ROW REWRITTEN.** The number is
#: the same as #570's, #580's and #581's and the cause is a fourth distinct one, which is
#: now the pattern rather than a run of coincidences: a mechanism over one label leaves six
#: rows and disturbs nothing, and *why* it left is invisible here every time.
#:
#: What is new is the **kind of absence that ended**. Every other departure this table has
#: recorded was a class or a method somebody transcribed; this one was a **row of a data
#: file**, and the two methods it was seeded on — `TextRoi.updateBounds` and
#: `TextRoi.stringWidth` — were *already built in this port when the seed was written*.
#: `ij1/text_roi.update_bounds` has run since #60. So the seed was never pointing at
#: missing code, and no reading this table takes could have said so: `sealed`, `name`,
#: `attr` and the rest all ask what a walk of **ij1's** class graph reaches, and a walk of
#: ij1 cannot see that `src/pyfiji/ij1/font_advances.txt` has nineteen sizes rather than
#: twenty.
#:
#: That is worth keeping beside #581's entry, which found the mirror image — a seed on a
#: class this port never transcribed at all. Between them the two say the same thing about
#: this asset from both ends: **a `SITES` seed is a reference into ij1 and carries no claim
#: about PyFiji**, so neither its arrival nor its departure can be checked against what is
#: built here. #579 already found the half of that which bites — a justification that had
#: expired two tickets earlier with nothing able to notice — and this is the half that does
#: not bite and is the same property.
#: **[#597](https://github.com/aseeber/PyFiji/issues/597) is the first landing to move
#: `sealed` and move nothing else**, and it moves it by **24** — `reaches` 345 -> 369,
#: `ruled_out` 77 -> 53, over a `MECHANISMS` vocabulary flat at 21 and with the queue losing
#: exactly one label. Every row above this one describes a mechanism arriving or leaving;
#: this one describes a *reading* getting weaker while the tree got stronger, and the cause
#: is one sentence of this file's own table.
#:
#: `sealed` is *"guarded, stopping where PyFiji has built the method and everything it
#: needs"*. `GenericDialog`'s six `getNext*` readers were exactly that until #597 — built,
#: complete, and with nothing left to descend into — so the walk stopped at them and the 24
#: rows behind them counted as ruled out. Wiring `Recorder.recordOption` into each gave them
#: an outgoing edge into a module with absences in it, so the seal no longer closes there and
#: the walk goes through.
#:
#: **That is `sealed`'s own stated defect read forwards for the first time.** #193 found that
#: *"`sealed`'s apparent discrimination was a measure of its own incompleteness"* — a reading
#: that rules rows out because the port has a hole in its boundary, not because the rows are
#: unreachable. Every reading of that since has been backwards: a boundary got **more**
#: closed and `sealed` ruled out more. Here the boundary got more closed in the ordinary
#: sense — a whole class arrived and a refusal left — and `sealed` ruled out **24 fewer**,
#: because what a built `Recorder` adds to `GenericDialog` is a *call*, and a call is an
#: opening. The reading that was supposed to tighten as the port grows loosened on a landing
#: that grew it, which is the sharpest available statement of why this column is not the
#: answer and `partial` is.
#:
#: **[#598](https://github.com/aseeber/PyFiji/issues/598) is `0 6` a FIFTH time — 21
#: mechanisms to 20, `ij.gui.HistogramWindow` out, and no surviving row rewritten.** Same
#: number, a fifth distinct cause, and this one is the cause the shape was *named* for: a
#: mechanism over one remaining label leaves six rows and disturbs nothing. The four before
#: it each had something unusual about why the entry went (#570's rename, #580's four at
#: once, #581's never-transcribed class, #589's data-file row); this is the ordinary case
#: arriving last, which is what makes `0 6` a property of the asset rather than a run.
#:
#: Its last six readings, for the record this file keeps of what a paid entry looked like:
#: `name` 3/419, `class` 422/0, `method` 2/420, `guarded` 2/420, `partial` 2/420 and
#: `sealed` 2/420 of 422. **Five of the six readings agreed on 2 and the mechanism had two
#: labels**, which is as close to a correct boundary as anything in this table has come —
#: and the one that disagreed is `name`, at 3, which is the word rather than the call:
#: `grep -rln HistogramWindow ij/` answers **nine files** in the pinned tree and
#: `grep -rn "new HistogramWindow" ij/` answers **two lines**, so seven of the nine mention
#: the class without constructing one. So the entry retires having spent its
#: whole life demonstrating the inequality #193's third ground truth states: a correct
#: boundary flattens these readings, and here four of them were already flat.
#:
#: **[#599](https://github.com/aseeber/PyFiji/issues/599) is `0 6` a SIXTH time — 20
#: mechanisms to 19, `java.awt.Robot` out, and no surviving row rewritten.** A sixth
#: consecutive reading of the same two numbers, and the first to arrive from an entry with
#: **three** labels rather than one or two: the shape survives the group size, which none of
#: the five before it could show. The entry above called `0 6` *"a property of the asset
#: rather than a run"* on the strength of five distinct causes; what this adds is that it is
#: not a property of *small* entries either.
#:
#: Its last six readings, for the record this file keeps of what a paid entry looked like:
#: `name` 3/419, `class` 422/0, `method` 3/419, `guarded` 3/419, `partial` 3/419 and
#: `sealed` 3/419 of 422. **Five of the six readings agreed on 3 and the mechanism had three
#: labels** — the same five-of-six shape #598's entry recorded one number lower, and with
#: the agreement arriving for a different reason. There the five agreed because the boundary
#: was correct; here they agree because `ij.plugin.ScreenGrabber` is a **leaf**, so every
#: reading that asks *which rows can reach these two methods* answers *this class's own
#: three* and there is nothing downstream to disagree about. `class` at 422 is the control
#: that says so: the class-level reading rules out nothing, because a class reading is a
#: reading of the strongly-connected component and every site in this table is inside it.
#:
#: And `name` disagreeing at 3 rather than above it is the detail worth keeping, because it
#: is the opposite of #598's: there the word was commoner than the call (nine files naming
#: `HistogramWindow`, two constructing one), and here the word appears in exactly the file
#: that makes the call. `java.awt.Robot` is spelled nowhere in the pinned tree —
#: `ScreenGrabber.java:5` is `import java.awt.*` — so `name` is matching `Robot` in the two
#: `new Robot()` lines and nowhere else. A name reading agreed with a call reading because
#: the name was *rarer* than usual, not because it was more accurate.
#: **[#604](https://github.com/aseeber/PyFiji/issues/604) IS THE FIRST RE-DERIVATION WITH
#: NO MECHANISM LEAVING, AND IT MOVED ONE READING IN FIFTEEN OF THE NINETEEN ENTRIES.**
#: `Plugins ▸ Utilities ▸ Search...` ran, which took `ij.macro.Interpreter` from four
#: labels to three and left the **vocabulary flat at 19** — so for once the `0 6` streak
#: above has nothing to report, because nothing retired. What moved instead is `sealed`,
#: in **14 of the 19** entries — by +5 in thirteen of them and by +4 in the fourteenth
#: (`java.awt.Graphics2D's own rasterisation`, 372 -> 376, which was four short of the
#: 369 the other thirteen started from and so ran out of openings one early). No other
#: reading moved anywhere: `name`, `class`, `method`, `guarded` and `partial` are
#: byte-identical across all nineteen.
#:
#: That is #193's *`sealed`'s apparent discrimination was a measure of its own
#: incompleteness* read forwards for the **second** time, after #597's 345 -> 369, and the
#: second reading is what makes the first one a rule: `sealed` stops where a method is
#: built *and complete*, so a call out of a complete method is an opening, and a landing
#: that adds fifteen built-ins to `ij1/functions.py` adds calls to every graph that can
#: reach the macro language. The column that ought to tighten as the port grows has now
#: loosened on two consecutive landings that grew it, and neither was a defect.
#:
#: **+5 in fifteen entries at once also says what `sealed` is not measuring.** These
#: fifteen mechanisms have nothing to do with each other or with the macro language —
#: `java.awt.print.PrinterJob`, `an overlay's label properties`, `AVI_Reader's RIFF
#: demuxer` — and all of them moved by the same five. A reading that moves identically
#: across unrelated subjects is reporting a property of the *graph* and not of the
#: subjects, which is the honest frame for every `sealed` number in this file: it is a
#: measure of how sealed **PyFiji** is, published once per mechanism.
#:
#: **The five that did not move are the control, and they are the five whose `sealed` is
#: already 1 or 2**: `ImageJ.quit`, `Menus.uninstallPlugin`, `ij.plugin.GifWriter` and
#: `the JVM's own property table` at 1 of 422, and `java.awt.print.PrinterJob` at 2. Their
#: boundary is the mechanism's own and not the port's, so five more openings upstream
#: cannot reach them — where the boundary is tight, this column stops reporting the graph
#: and starts reporting the subject, which is the only state in which a `sealed` number
#: means what its name suggests. Fourteen entries reporting the graph and five reporting
#: themselves, in one asset, is the clearest statement of that split this file has had.
#:
#: **[#605](https://github.com/aseeber/PyFiji/issues/605) re-derived this asset and it
#: came back BYTE-IDENTICAL — the first zero-move re-derivation in its history**, on a
#: landing that took two labels off `ij.macro.Interpreter` and emptied a submenu. The
#: digest below is unchanged and that is the finding rather than a non-event.
#:
#: Every column here is measured over **ij1's** call graph from a seed of ij1 nodes, and
#: #605 added no ij1 node, removed none, and changed nothing about how far
#: `Interpreter.<init>` and `Interpreter.run` reach into ij1's tree. What it changed was
#: PyFiji's reading of where that reach *stood relative to a click* — the `Test` button's
#: listener runs `BatchProcessor.run()` and not `run(String)`'s tail, so the mechanism
#: sits one guard behind a click rather than in front of one. **That distinction has no
#: column in this file and cannot have one**, because both methods are in ij1's graph and
#: this tool does not know which of them PyFiji thought it was looking at.
#:
#: So the entry beside `ij.macro.Interpreter` is as true today as yesterday and two of
#: the rows it was quoted about no longer refuse. A mechanism's reach is a fact about
#: ij1; whether reaching it stops a row is authored in the mechanism's own ticket, which
#: is `--check`'s own closing sentence and ADR 0014's #150 addendum — and this is the
#: first landing where the gap between those two is the *whole* of what happened.
#:
#: **[#606](https://github.com/aseeber/PyFiji/issues/606) ends that at three**, and it ends
#: it with the oldest shape this asset has: `0 6`, a **seventh** consecutive re-derivation
#: in which a whole mechanism leaves and every surviving line is byte-identical. 19 entries
#: fall to 18, six rows go with `ij.plugin.GifWriter`, and not one of the other eighteen
#: entries moves a single reading. The pair with #597 and #604 is what makes it worth
#: writing down: those two moved `sealed` in fifteen of nineteen entries **without** losing
#: a mechanism, because they added ij1 *nodes*; this loses a mechanism and moves nothing,
#: because it added none. A landing that transcribes an existing ij1 class changes PyFiji's
#: side of the boundary and leaves ij1's graph exactly where it was — so the two kinds of
#: motion this file can show are now separated by cause and not merely observed apart.
#: **[#614](https://github.com/aseeber/PyFiji/issues/614) makes it `0 6` an EIGHTH
#: consecutive time**, by the same cause as the seventh: a whole mechanism leaves, every
#: surviving line is byte-identical, and the landing added no ij1 node. 18 entries fall to
#: 17 and `a listener registry`'s six readings go with it.
#:
#: **The entry that left had the widest `sealed` reach in the file** — 380 of 422 rows,
#: where the next widest is `a modal message box` — and that number was never a measure of
#: the mechanism. Its two nodes were `ImageCanvas.<init>` and `ImageWindow.<init>`, which sit
#: on the path from almost every row to a window, so the column was reporting *how many rows
#: touch a window* and calling it *how many rows wait on a listener registry*. The six AWT
#: registries those constructors install have no ij1 declaration to be a node, which is the
#: whole of why the entry had to approximate itself by its first callers.
#:
#: That is the sharpest reading this file has of its own limit, and it is the one #193's
#: *`sealed`'s apparent discrimination was a measure of its own incompleteness* predicts
#: from the other end: here the incompleteness is not PyFiji's boundary but **ij1's graph
#: having no node for the subject at all**. A site set is a reading of ij1's call graph; a
#: mechanism outside ij1 can only ever be approximated in it by whoever calls it first, and
#: the approximation's reach is that caller's.
#:
#: **[#613](https://github.com/aseeber/PyFiji/issues/613) makes it `0 6` a NINTH consecutive
#: time**, by the same cause as the seventh and eighth: 17 entries fall to 16,
#: `IJ.selectWindow`'s six readings go with it, every surviving line is byte-identical, and
#: the landing added no ij1 node. Three in a row on one cause is now longer than the run
#: that established the cause, and the honest reading of that is narrow: it says every
#: landing since #606 has been a transcription of a class ij1 already had, which is what the
#: mechanism queue is *for*, and it says nothing about what the next one will be.
#:
#: **The entry that left is the eighth's complement and the pair is this file's clearest
#: statement about seeding.** #614's `a listener registry` was approximated by its first
#: callers because ij1 had no node for the subject, and its `sealed` read 380 of 422 — *how
#: many rows touch a window*. `IJ.selectWindow` had the opposite problem with the same
#: symptom: ij1 has a node for it, and the entry deliberately seeded **both overloads**, so
#: the column counted every class that selects a window *by title* while the one row behind
#: the name reached it by **id**, through `WindowManager.putBehind`, which nothing else in
#: ij1 calls. Too few nodes to name the subject and too many nodes to name the subject
#: produce the same inflated reading, and in neither case could `--check` tell: the site set
#: is authored, and the only thing that grades it is a reader asking what the row actually
#: stops on.
#:
#: **[#615](https://github.com/aseeber/PyFiji/issues/615) makes it `0 6` a TENTH consecutive
#: time**, by the same cause a fourth time: 16 entries fall to 15, `the toolbar's macro-tool
#: slots`' six readings go with it, every surviving line is byte-identical, and the landing
#: added no ij1 node. That last clause is worth stating precisely here, because this is the
#: first of the four where it is **not** obvious from the diff of the port: #615 wrote 280
#: lines of `ij1/toolbar.py` and a new module, and still added no node — because every one
#: of those lines is a transcription of a method `ij/gui/Toolbar.java` already had, and this
#: file's graph is ij1's. A port growing and this table standing still is the normal state
#: of a transcription campaign, not a coincidence that has now happened four times.
#:
#: **The entry that left is the third in four to be mis-seeded, and in the third distinct
#: way.** #614's was seeded too *narrowly* (no ij1 node for the subject, so its first
#: callers stood in, and `sealed` measured how many rows touch a window); #613's was seeded
#: too *widely* within ij1 (both overloads, where the row reached one); this one was seeded
#: **outside the port's reach entirely** — `("ij.plugin.tool.PlugInTool", "<init>")` is the
#: base class of eleven ij1 tools, and the one label behind the name touched none of them.
#: It reached the slots through `MacroToolRunner`, which is a `PlugInTool` and is the only
#: one this port has a line of. Three causes, one symptom, and `--check` saw none of them.
#:
#: **[#620](https://github.com/aseeber/PyFiji/issues/620) makes it `0 6` an ELEVENTH
#: consecutive time**, by the same cause a fifth time: 15 entries fall to 14, `a modal
#: message box`' six readings go with it, every surviving line is byte-identical, and the
#: landing added no ij1 node -- `ij1/yes_no_cancel_dialog.py` is a transcription of a class
#: `ij/gui/YesNoCancelDialog.java` already had, as is every statement it wired into
#: `IJ.setupDialog`, `NextImageOpener.open` and `Histogram.setupDialog`.
#:
#: **And the entry that left is the fourth in five to be mis-seeded, in a fourth distinct
#: way: a site that was not this mechanism at all.** `("ij.IJ", "showMessageWithCancel")`
#: builds a `GenericDialog`, not a modal message box, and
#: [#167](https://github.com/aseeber/PyFiji/issues/167) established that 286 tickets before
#: this landing -- after which `ij1/ij.py`'s docstring carried the correction and this
#: table did not. The previous three were defensible readings of ij1's graph that turned
#: out to measure the wrong thing; this one was a reading **already contradicted in
#: writing, in this tree**. So the seed to add is not *look harder at the call graph* but
#: *re-read a site set when the thing it names is corrected anywhere*, and there is no
#: instrument here that would have asked.
#:
#: **[#622](https://github.com/aseeber/PyFiji/issues/622) moved it again, and this is the
#: first landing on which a *name* left this table with no label running.**
#: `java.awt.Graphics2D's own rasterisation`'s six lines go, `Java2D's antialiased
#: coverage` gains the label and moves by **one** reading — `sealed` 374 -> 375 — and every
#: other line in the file is byte-identical, `name` at 84 included. That last figure is a
#: choice and is argued at the site set: seeding the arriving row on `LutViewer.run`, the
#: method that literally contains the statement, takes `name` to **417 of 422**, because
#: the name scan cannot tell this mechanism's `run` from every other `PlugIn`'s.
#:
#: And the three nodes that left are the mis-seeding tally's **fifth** entry and its fifth
#: distinct cause: not a wrong site, not a wrong edge and not a contradiction in writing,
#: but *sites that had stopped being absences*. `ImageProcessor.getStringWidth` and
#: `ImageProcessor.drawString` were seeded at #445 and built at #563, and they sat here for
#: the 59 tickets between that landing and this one. `--check` asks whether a site is
#: reachable and never whether it is still missing, so this is a blindness the ratchet has
#: by construction rather than a lapse in it — the pairing worth adding is
#: `claim_audit.transcribes` read over `SITES`, which no clause does today.
#:
#: **[#629](https://github.com/aseeber/PyFiji/issues/629) moved it a third time and the
#: move is a *rename of part of a set*, which this table has not had before.**
#: `Java2D's antialiased coverage`'s six lines are replaced by `ij.gui.TextRoi.drawText`'s
#: six, in alphabetical place; the site set loses `LutViewer.scaledX` because `Show LUT`
#: runs and keeps `ImageCanvas.drawRoi` and `TextRoi.drawText` because `Calibration Bar...`
#: does not. Five of the six readings are byte-identical across the rename —
#: `name` 84, `class` 422, `method` 422, `guarded` 421, `partial` 397 — and **`sealed` goes
#: 375 -> 374**, one row, which is the row that left. A reading that moves by exactly the
#: number of labels freed is the strongest form of this table agreeing with the queue, and
#: it is the second consecutive landing on these two rows where `sealed` moves by one in
#: opposite directions: #622 took it 374 -> 375 by adding a label to the name, and this
#: takes it back by freeing one.
#:
#: **[#631](https://github.com/aseeber/PyFiji/issues/631) moved it a fourth time, and this
#: one is a pure addition — the first since #406 that takes nothing away.** `Control Panel...`
#: runs, so `a non-image top-level window` loses a label; its six readings are
#: **byte-identical** across that, which is the opposite of #629's finding one ticket earlier
#: and is the more informative half of the pair. The reason is in `SITES`: that entry is
#: sited on four ij1 constructors and the row that left was waiting on a fifth window class
#: with **no site of its own** — `TreePanel` is package-private inside `ControlPanel.java`,
#: so no `(class, method)` pair could ever have named it. A reading that does not move when
#: a label leaves is this table saying it never saw that label, and it is the same shape as
#: `claim_audit.transcribed_classes` being unable to credit `LutWindow` at #629: **a class
#: with no `.java` file of its own is invisible to an instrument keyed on class names**, now
#: measured in two instruments for two different ij1 classes.
#:
#: The six lines that arrive are `a preference write`'s, and they are the widest in the
#: table: `name 244`, `class 422`, `method 422`, `guarded 421`, `partial 398`, `sealed 375`.
#: `SITES` says why that is honest rather than sloppy.
#:
#: **[#630](https://github.com/aseeber/PyFiji/issues/630) moved it a fifth time, and it is
#: the first move that is a pure *subtraction*.** `ImageJ.quit`'s six lines go and **every
#: other line in the file is byte-identical** — `git diff --numstat` is `0 6`. Three of the
#: four moves before it added lines and the fourth (#629's) renamed six in place; this one
#: takes six away and touches nothing, which is the shape a retirement should have and had
#: never had here.
#:
#: The six that leave are the narrowest readings this table has ever carried —
#: `name 174`, `class 422`, `method 10`, and `guarded`, `partial` and `sealed` all **1** of
#: 422 — and that last trio is why `NARROW` exists at all (`commands-lifecycle.md` §5).
#:
#: **And the spread they broke does not move when they go, because a later member ties them
#: exactly.** `Menus.uninstallPlugin` reads `guarded` at 1 of 422 too (`Hotkeys.java:117`,
#: and nothing else), so the narrowest reading in this table is unchanged by the departure of
#: the mechanism the exemption was invented for. That is the honest reading of §5's
#: generalisation rather than a repeal of it: the statistic went wrong on its first
#: heterogeneous member, and removing that member buys nothing once a second one has arrived.
#:
#: **[#612](https://github.com/aseeber/PyFiji/issues/612) makes it a pure subtraction a
#: SECOND consecutive time**, and a `0 6` by numstat a twelfth: `ij.macro.Interpreter`'s six
#: lines go — `name 416`, `class 422`, `method 422`, `guarded 421`, `partial 397`,
#: `sealed 374` — and every surviving line is byte-identical. The landing wrote
#: `ij1/colors.py`, twelve macro built-ins, `ImagePlus.setRoi` and the batch-mode image table,
#: about a thousand lines, and moved this table by exactly one deletion, because every one of
#: those lines transcribes a method `ij/macro/Functions.java`, `ij/macro/Interpreter.java`,
#: `ij/plugin/Colors.java` and `ij/ImagePlus.java` already had.
#:
#: **And the entry that leaves is the first to be retired with its sites correct and walked
#: through.** The four mis-seedings above were too narrow (#614), too wide within ij1 (#613),
#: outside the label's reach (#615) and contradicted in writing (#620). This one was seeded
#: right: `Display LUTs` really does reach `Interpreter.run`, at distance five —
#: `SimpleCommands.run > IJ.runMacroFile:44 > Macro_Runner.runMacroFile:177 >
#: Macro_Runner.runMacro:147 > Interpreter.run:164` — and the row still could not run, because
#: the gap was **thirteen statements past the site**, inside a macro file, at a class reached
#: by a command string. **A site set says where a walk passes and never where it halts**, and
#: `sealed` recorded this one at 374 of 422 — among the widest readings the table has carried,
#: for a mechanism that one row was behind. That is a fifth way to be wrong about a mechanism
#: and the first that is not about the seed at all; `--check` saw none of the five.
#:
#: **[#628](https://github.com/aseeber/PyFiji/issues/628) is a `0 6` a THIRTEENTH time and a
#: pure subtraction a third consecutive one**: `an ImageIO encoder`'s six lines go and every
#: surviving line is byte-identical. What that `0` hides is the sixth way to be wrong about a
#: mechanism, and it is the only one of the six this table could have shown and did not —
#: **the entry was measuring two rows and one of them had run at #572**. `PNG_Writer.writeImage`
#: stopped being an absence 56 tickets ago and stayed in the site set, because `--check` asks
#: whether a site is reachable and never whether it is still missing. #622 found exactly this,
#: on exactly the key next to it, 59 tickets after the fact; two consecutive retirements have
#: now each carried a site that had been built, which makes it a property of the derivation
#: rather than two accidents. A reading cannot notice a site that is still *there*.
#:
#: **[#636](https://github.com/aseeber/PyFiji/issues/636) is a `0 6` a FOURTEENTH time and a
#: pure subtraction a fourth consecutive one** — `ij.gui.TextRoi.drawText`'s six lines go and
#: every surviving line is byte-identical, including all six of `ij.gui.RoiProperties`, whose
#: readings are the same `422/422/421/397/374` figures this entry carried. That agreement is
#: the finding rather than scenery: two unrelated mechanisms reading identically at five of
#: six columns is this table saying those five are properties of the **boundary** and not of
#: the mechanism, and that only `name` separated them — 84 for the entry that left against
#: `RoiProperties`' 327, on the same 422 rows.
#:
#: What the `0` hides this time is a **seventh** way to be wrong, and it is the complement of
#: #628's: that entry kept a site that had been built, and this one's two sites were both
#: unbuilt, both reachable and both correct — and the row behind them was blocked by a
#: statement in a module no `(class, method)` pair here names. `calibration_bar.add_text`
#: was placing every label 13 px low, in the **caller that builds the mechanism's argument**.
#: A table of call-graph reach is structurally blind to that: the mechanism was the right
#: name for what was missing and the wrong name for what was first.
#:
#: **[#637](https://github.com/aseeber/PyFiji/issues/637) is a `0 6` a FIFTEENTH time and a
#: pure subtraction a fifth consecutive one** — `AVI_Reader's RIFF demuxer`'s six lines go
#: and every surviving line is byte-identical, over nine mechanisms where there were ten.
#:
#: What the `0` hides this time is an **eighth** way to be wrong, and it is the one this
#: table's own narrow end was pointing straight at for three declarations. `name` was
#: `2 / 422` here — the second-narrowest `name` reading the table has ever carried, behind
#: only `the JVM's own property table`'s 1 — and the sentence that number supports,
#: *almost nothing in ij1 calls `openAndReadHeader`*, was true every time it was written.
#: What it could not say is **which arm of that method a click takes**: `:633`'s
#: `new RandomAccessFile` is the third statement and the first that can throw, and
#: `docs/wayfinder/command-effects.tsv:58` is that throw. So the 1,634-line class this entry
#: was priced at and the three statements the committed cell actually ran are the same
#: `(class, method)` node, and no reading derivable from a call graph separates them. The
#: first four ways to be wrong were about the seed, the fifth about where a walk halts, the
#: sixth about a site already built, the seventh about a caller; the eighth is about
#: **granularity** — a site is a method, and a method is not one thing.
#:
#: That correction is itself the eighth way arriving one level up. The first draft of this
#: paragraph called `2 / 422` *the joint-narrowest figure the table has ever carried*, which
#: is a claim about the whole table read off one row of it; `the JVM's own property table`
#: has read `name 1` since #596 and sat four lines above it in the same file.
#:
#: **[#642](https://github.com/aseeber/PyFiji/issues/642) IS `11 11` BY NUMSTAT AND IT ENDS A
#: RUN OF FIFTEEN**, because it is the first landing in this table's history where a name
#: leaves and a name arrives in the same commit: `a floating paste selection`'s six lines go
#: and `ij.measure.ResultsTable.sort`'s six come, the count stays at nine mechanisms, and the
#: sort order puts the arrival between `ij.gui.RoiProperties` and `java.awt.print.PrinterJob`
#: where the departure sat between `a preference write` and `an overlay's label properties`.
#:
#: **Eleven and not twelve, because five surviving lines moved as well**, and the five are
#: every one of the entries whose `sealed` reading is not already pinned at its floor by a
#: narrow `name`: `a non-image top-level window` 382 -> 390, `a plugins directory PyFiji may
#: write into` 374 -> 383, `a preference write` 375 -> 384, `an overlay's label properties`
#: 376 -> 384 and `ij.gui.RoiProperties` 374 -> 383. Eight or nine more rows reach each, by
#: #597's and #604's rule running in the direction those two ran: `sealed` stops where a
#: method is **built and complete**, and `ImagePlus.trim_processor`, `ImagePlus.set_slice`
#: and `Roi.end_paste` all stopped being complete on this commit. Nothing about any of those
#: five mechanisms changed; what changed is that three methods standing across the walk
#: gained ij1's own statements and with them a reachable refusal.
#:
#: The first draft of this paragraph said *"every other entry's six readings are
#: byte-identical"*, which is what fourteen of the last fifteen landings had made the
#: expected shape, and `tests/test_text_window.py`'s `sealed` pin printed the five that
#: moved. A ledger entry in this file is a claim about the whole asset written from one row
#: of it, and that is the second time in three entries the same habit has produced a wrong
#: sentence.
#:
#: **What the `11 11` hides is a NINTH way to be wrong, and it is about this file's unit
#: rather than about any entry in it.** `a floating paste selection` leaves with **every one
#: of its three sites built** — the first entry ever to do so; #622's and #628's each carried
#: one built site among unbuilt ones, and the three departures before those left with the
#: mechanism still absent. The same frozenset — `Roi.startPaste`, `Roi.endPaste`,
#: `Roi.abortPaste` — has now been read as *absent* (#304), *irrelevant* (#527), *absent
#: again* (#638) and *built* (#642), and **in none of those four readings did it change by a
#: character**. A site set says what a mechanism **is**; it cannot say whether a row needs
#: it, and all four of those tickets were disagreeing about the second question while
#: looking at an answer to the first.
#:
#: The arrival is the narrowest declaration this table has carried: **one site and no
#: overload**, against `IJ.setAutoThreshold`'s two and `a floating paste selection`'s three
#: with a seed. It reads `name 91 / 422`, which is close to the retired entry's 160 and
#: means nothing about the size of what is missing — `ResultsTable.sort` is 48 lines and
#: `Roi`'s three were a canvas gesture.
#: **[#649](https://github.com/aseeber/PyFiji/issues/649) IS `5 11` BY NUMSTAT**, which is
#: six lines leaving and **five surviving `sealed` readings moving by -1 each**. The count
#: falls nine -> eight.
#:
#: **THE FIRST DRAFT OF THIS PARAGRAPH SAID `0 6`, A PURE SUBTRACTION WITH EVERY SURVIVING
#: LINE BYTE-IDENTICAL, AND IT WAS WRITTEN FROM A `--write` TAKEN BEFORE THE LANDING WAS
#: FINISHED.** It reasoned that this ticket transcribed almost no ij1 — `prefs.set_string` is
#: seven statements and `ControlPanel.clear_properties` is four — so nothing could have moved.
#: That reasoning was sound and the premise was stale: the landing went on to build one more
#: statement, `OpenDialog.getDefaultDirectory`'s preference arm, and **that one statement
#: moved five readings**. The claim was committed, in this file and in `docs/map/decisions.md`
#: and in the commit message, before the re-derivation that disproved it.
#:
#: That is #642's own lesson arriving a second time in three landings — *a ledger entry here
#: is a claim about the whole asset written from one row of it* — with one thing added that
#: #642 could not say: the row it was written from was **correct when it was read**. A
#: digest taken mid-landing is not a reading of the landing, and the only safe time to write
#: this paragraph is after the last line of source changes.
#:
#: **The five moves are #642's mechanism in the same direction.** `get_default_directory`
#: was a one-line `return _default_directory` and read `built`; it now calls
#: `prefs.get_string`, which reaches `load_props`, and `sealed` stops where a method is
#: *built and complete*. So one more sealing point stands across the walk and one fewer row
#: reaches each of `a non-image top-level window`, `a plugins directory PyFiji may write
#: into`, `an overlay's label properties`, `ij.gui.RoiProperties` and
#: `ij.measure.ResultsTable.sort`. Nothing about any of those five mechanisms changed, and
#: the method that moved them is in neither `SITES` nor any of their witnesses' last hops.
#:
#: **AND THAT IS THE TENTH WAY A FILING HERE CAN BE WRONG, WHICH IS THE ONE THIS TABLE IS
#: STRUCTURALLY UNABLE TO SEE.** `a preference write` leaves with its single site
#: `("ij.Prefs", "set")` **built before the ticket started** — `ij1/prefs.py` has had
#: `prefs.set` since [#30](https://github.com/aseeber/PyFiji/issues/30), 619 tickets back.
#: The nine ways above are nine ways to get a *site* wrong: the seed, where a walk halts, a
#: site already built, a caller, granularity, a claim read off one row. This one is not
#: about the site at all. The site was right, it was narrow in the only sense that matters
#: (one method, one overload), and the row still could not run — because what stood in front
#: of it was [ADR 0011](../docs/adr/0011-preferences.md) declining to write a file, and a
#: `(class, method)` pair cannot record a **decision**.
#:
#: #628's entry left with one built site among unbuilt ones and #642's left with every site
#: built *by the landing that retired it*. This one left with its site built by a landing
#: 619 tickets earlier, which no column here distinguishes from either. The honest reading
#: is the one `tools/command_survey.py`'s own comment on this entry had already written down
#: and nothing acted on: it was filed as *a decision rather than a thing*, and a queue of
#: things cannot rank a decision. One such entry is left — `a plugins directory PyFiji may
#: write into`, ADR 0022 section 5 — and when it goes it will go the same way.
#:
#: **AND THE TENTH WAY FIRES AGAIN ONE LANDING LATER, ON AN ENTRY THAT LOOKED NOTHING LIKE
#: IT.** [#648](https://github.com/aseeber/PyFiji/issues/648) retires
#: `the JVM's own property table`, whose site — `("ij.plugin.JavaProperties", "doFullDump")`
#: — is **not** built, will not be, and was never going to be: R1 gives PyFiji's dump a
#: different table under a different heading, so `doFullDump` has no counterpart here at
#: all. `a preference write` left with a built site and this one leaves with an unbuilt one,
#: and the two are the same failure — in both, what stood in front of the row was a decision
#: and a `(class, method)` pair cannot record one. So the tenth way is not *a site that was
#: already built*; it is **a site that was never what the row was waiting for**, and the
#: built/unbuilt reading is a coincidence of the two instances rather than the shape.
#:
#: This one also leaves `NARROW` with it, which the entry above did not, and it is that
#: tuple's sixth exit against a comment enumerating five and saying there is no sixth. The
#: reading it takes away is the narrowest this table ever held — `name 1 / 422` — and it was
#: a true measurement of a question nobody had asked. `mechanism-reach.tsv` is `0 6` by
#: numstat a sixteenth time and a pure subtraction a sixth consecutive one; every surviving
#: line is byte-identical, which is the shape #642's ledger paragraph got wrong by claiming
#: it from one row, so it is **asserted** in `tests/test_mechanism_reach.py` rather than
#: read off this one.
#:
#: **[#655](https://github.com/aseeber/PyFiji/issues/655) makes it `0 6` a seventeenth time
#: and a pure subtraction a seventh consecutive one**: `Menus.uninstallPlugin`'s six lines
#: go — `name 83`, `class 422`, `method 7`, `guarded 1`, `partial 1`, `sealed 1` — and every
#: surviving line is byte-identical, asserted rather than claimed. That is seven consecutive
#: landings in which this asset has only ever lost rows, and the reason is #406's: the walk
#: is over `build/ij1src/` and a Python module landing cannot move an edge of it, so the
#: only thing a landing can do here is retire a key. **The `sealed` column is the exception
#: that proves it** — it asks what PyFiji has built — and it did not move either, because
#: the four methods #655 wrote are reached from one row that was already walking through
#: them.
#:
#: **[#647](https://github.com/aseeber/PyFiji/issues/647) makes it `0 6` an eighteenth time
#: and a pure subtraction an eighth consecutive one**: `ij.measure.ResultsTable.sort`'s six
#: lines go — `name 91`, `class 422`, `method 422`, `guarded 421`, `partial 397`,
#: `sealed 384` — and every surviving line is byte-identical, asserted rather than claimed.
#:
#: **THE NARROWEST DECLARATION THIS TABLE EVER HELD HAD THE WIDEST POSSIBLE REACH, AND THE
#: TWO FACTS SIT IN THE SAME SIX LINES.** `command_survey`'s comment on this entry called it
#: *"the narrowest filing this table has ever carried"* and meant the declaration: one
#: `(class, method)` pair, no overload, no seed, one label. Its `method` reading was
#: **422 / 422** — sealing `ResultsTable.sort` itself ruled out not one row — because the
#: method sits inside the 288-member cycle `SCC_SIZE` pins, so every row in the reference can
#: reach it on paper. Only `name` separated anything, at 91. `java.awt.print.PrinterJob` is
#: the opposite shape and is the one member of `NARROW`: a far broader-sounding name, and
#: `method 2 / 422`.
#:
#: So **declaration width and reach are independent**, and this is the cleanest instance of
#: it this file has carried: a reader who priced this mechanism off its `reaches` column
#: would have read it as the most expensive of the six, and what it cost was sixty-seven
#: lines in a class the port already had whole.
#:
#: **AND IT IS THE ELEVENTH WAY A FILING HERE CAN BE WRONG, WHICH IS NOT A WAY OF BEING
#: WRONG ABOUT THE SITE.** Ways one to nine are nine ways to get a site wrong; way ten
#: (#611, #648) is a site that was never what the row was waiting for. This entry's site was
#: right, narrow, unbuilt, and exactly what the row was waiting for — every column here was
#: correct — and the landing still could not be trusted until seventeen tables had been
#: driven through ij1 under `jjs`, because `ComparableEntry.compareTo` is **intransitive**
#: over NaN and `Arrays.sort` answers an unsorted array rather than throwing. So the eleventh
#: way is: **a correct filing prices the transcription and is structurally silent about the
#: evidence the transcription needs.** No column of this table could carry it, at any width,
#: because the property is of a comparator and not of a `(class, method)` pair. The tenth way
#: says a site can be the wrong question; this one says a *right* site can be an incomplete
#: one. `tools/results_table_reference.js`' `sort` group is where the missing half lives.
#:
#: The digest below was taken **after** the last source change of the landing, which is
#: `1e06d2b`'s rule and the thing that commit got wrong: a digest taken mid-landing is not a
#: reading of the landing.
# Batch 2026-11-18 (B6): updated after OverlayCommands.options (`Overlay Options...`) retired `ij.gui.RoiProperties`.
# Batch 2026-11-27 (B22): updated after `Install... ` and `Print...` retired `a plugins directory PyFiji may write into` and `java.awt.print.PrinterJob`.
# Batch 2026-11-27 (B23): updated after `Labels...` (`B23-1` / #650) retired `an overlay's label properties`, leaving 1 mechanism (`a non-image top-level window`).
# PR #660 (#652): updated after `Threads` (`ThreadLister`) retired `a non-image top-level window`, leaving 0 mechanisms.
DIGEST = "2d54c964d710cc3999f39cec5095881acd63bccec7f47e5b2e6081cf3a43f9ab"

#: `tools/check_sweep.py` reads this (#228). One entry per comparison this `--check` can
#: decline, as `<tag>: <what is not compared, and what would restore it>`. **This one is
#: silent wherever somebody unpacked the tarball**, and that is the measured reason #228 reads
#: the marker off a run instead of gating a declared tag on having fired: `build/ij1src` is
#: gitignored, so a two-way ratchet over this entry would make the sweep's verdict a property
#: of an untracked directory -- which is #180's worktree finding from the other side.
DECLINES = (
    "rederive: the calibration re-derived from ij1 rather than checked against its pinned "
    "digest -- unpack build/ij1src/ij154p.tar.gz",
)

#: Where a click enters the class, and it is `macro_fork.entry_methods`' **signature** test, not
#: a name match — the distinction [#164](https://github.com/aseeber/PyFiji/issues/164) is about.
#: A plain `PlugIn` with a private `showDialog` helper would otherwise get an arm the framework
#: never calls, which is #164's own defect reproduced in the tool written after it.
#:
#: `ENTRY_FALLBACK` is what a class with no matching signature gets: a class can inherit its
#: entry (`extends PlugInFrame` and override nothing that matches), and seeding nothing at all
#: would drop the arm entirely — a **narrowing**, and narrowing is the direction that hides a
#: gate. The fallback is counted rather than silent: `--check` pins how many classes take it.
ENTRY_FALLBACK = ("run", "setup")

#: Where each mechanism of `command_survey.MECHANISM_NAMES` lives in ij1, as `(class, method)`.
#: `<init>` is a constructor — a real node here rather than a sink, which is one of the three
#: completions the `partial` column prices. It does not matter for these entries, because each of
#: them *is* the mechanism and the walk is only ever asked whether it was reached; it matters a
#: great deal for the classes on the way there.
#:
#: The keys are checked against `MECHANISM_NAMES` in both directions, which is that table's own
#: retirement rule one tool over: a mechanism paid and a mechanism created both go red here.
SITES: dict[str, frozenset[tuple[str, str]]] = {
    # `ij.io.SaveDialog` was the first entry of this table and stood here until
    # [#482](https://github.com/aseeber/PyFiji/issues/482) built the class; its node was
    # `("ij.io.SaveDialog", "<init>")`, both constructors. Retired with its
    # `MECHANISM_NAMES` entry, which is the `vocabulary` clause's second direction and only
    # the **second** subtraction this asset has recorded — #406's was the first, and that one
    # was a rename where this is a payment.
    #
    # The nine below are where the ten `File ▸ Save As` rows stop instead, and **seven of the
    # nine need a substitute node for one reason: ij1 reaches those classes by *name*.**
    # `FileSaver.saveAsGif:361` is `IJ.runPlugIn("ij.plugin.GifWriter", path)`, and five more
    # are the same statement with a different string. A call graph built from source cannot
    # follow a string to a class, so the honest node is the **dispatching statement's own
    # method** — `("ij.io.FileSaver", "saveAsGif")` — which is one-to-one with the mechanism
    # because each `saveAs*` dispatches to exactly one writer and to nothing else.
    #
    # That was found by running it rather than by reasoning: the first spelling here used
    # `("ij.plugin.BMP_Writer", "run")` and the walk answered *"no path on this arm"* for six
    # of the nine, **unsealed**, so the `second-reading` clause fired at a reading that was
    # blind rather than at a port that was wrong. `GridBagLayout's column-growth pass` is the
    # precedent for a substitute and this is the same trade one degree less severe: there the
    # substitute over-reports, here it reports the reachable end of an edge whose far side the
    # tool cannot see.
    #
    # `ij.io.TextEncoder` joins them for a second reason: `saveAsText:592` constructs it
    # directly and then calls `write` on the **local**, which the resolver cannot type — so
    # the constructor is the reachable node and the write is not. `ij.io.ImageWriter` needs
    # none of this, which is why it is the one name of the nine with a node inside its own
    # class and two rows behind it.
    # ~~`ij.plugin.GifWriter` -> `("ij.io.FileSaver", "saveAsGif")`~~ — **left with
    # [#606](https://github.com/aseeber/PyFiji/issues/606)**, which transcribed the class.
    # It was the **last** of the six string-dispatched writer substitutes this paragraph was
    # written for, and it leaves the paragraph standing with one member: `an ImageIO encoder`
    # is `("ij.io.FileSaver", "saveAsJpeg")` and is reached by the same statement shape. So
    # the reading the substitutes bought — *the honest node is the dispatching statement's
    # own method* — has now survived every one of the rows it was invented for and has
    # never once had to be revisited, which is as much as a substitute can be asked for.
    # **Five nodes left together with [#494](https://github.com/aseeber/PyFiji/issues/494)** —
    # `ij.plugin.BMP_Writer`, `ij.plugin.PNM_Writer`, `ij.plugin.FITS_Writer`,
    # `ij.io.TextEncoder` and `ij.io.ImageWriter` — because the six labels they gated now run.
    # `command_survey.MECHANISM_NAMES` lost the same five in the same commit, which is what the
    # `vocabulary` clause asks for in both directions, and its comment carries the reading.
    #
    # **Two more left with [#517](https://github.com/aseeber/PyFiji/issues/517) and neither
    # row ran.** `ij.plugin.JpegWriter` and `ij.plugin.PNG_Writer` were
    # `("ij.io.FileSaver", "saveAsJpeg")` (`FileSaver.java:391`) and
    # `("ij.io.FileSaver", "saveAsPng")` (`:448`) — the two substitute dispatch nodes this
    # table used because ij1 reaches both classes through `IJ.runPlugIn`'s *string*, which a
    # graph built from source cannot follow. Their labels re-filed onto `ImagePlus.flatten`,
    # whose site was already here, so the names went and the rows did not. **This is the
    # first time the vocabulary lost an entry to a re-filing rather than to a landing or a
    # refutation**, and the two readings it leaves are worth separating: the *graph* reading
    # was never wrong — both substitutes really were the only reachable node for their class
    # — and what was wrong was one level up, in which statement of the writer the measured
    # row stops at. A substitute node cannot catch that, because it is a stand-in for a class
    # the walk cannot reach and not for the branch that decides whether the class is reached
    # at all.
    # ~~**A substitute node**, and the second entry of this table to need one. The mechanism
    # is `java.util.zip.ZipOutputStream`, which is the JDK's and has no node in ij1's class
    # graph.~~ — **`FileSaver.saveAsZip's ZipOutputStream wrap` was built and retired at
    # [#546](https://github.com/aseeber/PyFiji/issues/546)**, and it is the first *substitute*
    # node this table has lost to a landing rather than to a re-filing.
    #
    # The two exits read differently and the difference is this table's own subject. A
    # re-filing says the substitute was pointing at the wrong statement; a landing says it was
    # pointing at the right one, because the row ran when that method was transcribed and
    # nothing else moved. So the `saveAsZip` substitute is the one specimen here of a
    # stand-in's claim being *confirmed* — and the comment it replaced predicted exactly that
    # in as many words: *"the walk reaches the mechanism exactly when it reaches the one
    # statement that needs it."*
    # ~~`"a modal message box"`~~ — **retired by
    # [#620](https://github.com/aseeber/PyFiji/issues/620)** with its last label, and its
    # three sites are worth a tombstone because they were not three of a kind:
    #
    #     ("ij.IJ", "showMessageWithCancel"),       # IJ.java:876
    #     ("ij.gui.MessageDialog", "<init>"),       # MessageDialog.java:13
    #     ("ij.gui.YesNoCancelDialog", "<init>"),   # YesNoCancelDialog.java:13,17
    #
    # The third is what `File ▸ Open Next` reached and what the landing built. The second is
    # genuinely absent and genuinely this mechanism, reached only through `IJ.showMessage`'s
    # `ij!=null` arm, which a headless PyFiji does not take. **The first was never this
    # mechanism at all**: `IJ.java:876-881` is `new GenericDialog(title)`, `addMessage`,
    # `showDialog`, `!wasCanceled()` — four statements over a class this port has built
    # since #42 — and [#167](https://github.com/aseeber/PyFiji/issues/167) found exactly
    # that, after which `ij1/ij.py`'s own docstring has said *"**this** one is not that
    # class and never was"*. The site survived the correction by 286 tickets, inflating
    # every reading of this entry, and `--check` could not see it because a site set is
    # authored rather than derived.
    #
    # That makes a fourth distinct way to misstate a site set, after #613's (both overloads
    # where the row reached one), #614's (first callers standing in for a subject ij1's
    # graph has no node for) and #615's (a base class the one label never touches). This
    # one is new in kind: **the site was contradicted in writing, in this tree, by a
    # docstring that has been correct for 286 tickets** — so the defect was not unreachable,
    # it was unread. The seed for it is the question those four share and `--check` does not
    # ask: *does this method still build the class this entry is named after?*
    # ~~`ij.macro.Interpreter`~~, whose two sites were `("ij.macro.Interpreter",
    # "<init>")` and `("ij.macro.Interpreter", "run")` (`Interpreter.java:80,145,167`) —
    # **retired by [#612](https://github.com/aseeber/PyFiji/issues/612)**, which built the
    # last row under the name and did not build either site. Both were honest and both
    # were *upstream* of the gap: `Display LUTs` really does reach `Interpreter.run`, and
    # what stopped it was thirteen statements further in, inside a macro file, at a class
    # the walk cannot get to because the dispatch is a command string.
    #
    # Read beside the `saveAsZip` tombstone above, the pair is this file's two ways of
    # being wrong about a site. There the site stood in for a class ij1 does not contain;
    # here the sites were ij1's own, were reached, and still named nothing the row was
    # waiting for. **A site set says where a walk passes and never where it halts**, and
    # the `sealed` column recorded that as 374 of 422 — the second-widest reading this
    # table ever carried, for a mechanism one row was behind.
    # **`a displayed ResultsTable` was here until
    # [#493](https://github.com/aseeber/PyFiji/issues/493)**, with `ResultsTable.show` and
    # `TextWindow.<init>` as its two sites. Both are built now, so the name is gone from
    # `command_survey.MECHANISM_NAMES` and gone from here — `check`'s first clause is that the
    # two tables have the same keys, so this deletion is not optional once that one is made.
    #
    # The five that replaced it are the five stopping points the one name was standing in
    # front of, and **every one is a single method** where the retired entry needed two sites
    # to say *"the window, however you get there"*. That shape is the evidence the split was
    # real: a mechanism whose site set is one method is one thing to build, and a mechanism
    # whose site set is a constructor plus the method that calls it was a *path*.
    # **Four of the five are gone**, retired with their names by
    # [#516](https://github.com/aseeber/PyFiji/issues/516), which built all four methods:
    # `ResultsTable.createTableFromImage` (`ResultsTable.java:386,409`),
    # `ResultsTable.getTableAsImage` (`:364`), `Opener.openResultsTable` (`Opener.java:1256`)
    # and `Opener.openTable` (`:1269`). `OverlayCommands.listRois` was the one that stayed,
    # and the split read correctly from that distance: the four that were single methods of
    # two classes PyFiji already held whole were four days' work between them, and the one
    # that was sixteen columns of its own was still a mechanism.
    #
    # **All five are gone now.** [#519](https://github.com/aseeber/PyFiji/issues/519) retired
    # the fifth, whose site was `("ij.plugin.OverlayCommands", "listRois")` — and the clause
    # above is the thing it corrects: the sixteen columns were **not** a mechanism. They cost
    # one `Roi` method and two `ResultsTable` statements, where the window under them had
    # cost 1,100 lines of `TextWindow`. So the original five-way split was right about
    # *which* rows were different and wrong about which of the five was the work, and a site
    # set records the shape of a gap and never its size. That is the one reading this table
    # cannot give and the only way to get it is to pay the name.
    # **[#500](https://github.com/aseeber/PyFiji/issues/500) retired
    # `IJ.getDirectory's unbuilt arms`, whose site was `("ij.IJ", "getDirectory")`**, and
    # replaced it with three. Two of the three are its own `else` arm and the class behind
    # it, and the third is not an `IJ.getDirectory` thing at all — it is the property table
    # the arms were standing in front of.
    #
    # The retired site is worth one sentence because of what it was: `ij.IJ.getDirectory`
    # is a method **every** one of the ten arms went through, so the walk's `name`,
    # `guarded` and `sealed` readings were readings of the *dispatcher*, not of any arm.
    # That is why its entry never split the way `a displayed ResultsTable`'s did when it
    # was paid — there was nothing to split: one node, ten answers. A site set over a
    # dispatcher cannot tell its arms apart, and the only thing that could was building
    # them.
    # **`ij.io.DirectoryChooser`'s own site went the same way at
    # [#561](https://github.com/aseeber/PyFiji/issues/561)**, which built the class. It was
    # `{("ij.io.DirectoryChooser", "<init>"), ("ij.io.DirectoryChooser", "getDirectory")}` —
    # the two public methods, the constructor being the dialog — and its readings were the
    # widest `sealed` this asset has carried for a departing entry after
    # `GenericDialog.addPanel`'s. What it measured and what paid it disagree in the way #553
    # first recorded: the site set was over a class that **nothing in PyFiji called**, so
    # `name` read 90 of 422 and `sealed` 333, and the work was two files of 300 lines plus
    # one assignment in `GenericDialog`. A site set records the shape of a gap and never its
    # size, twice over on the same submenu.
    # **`AVI_Reader's RIFF demuxer` was declared here for part of #500 and taken out
    # again**, which no entry above has had happen. Its site was
    # `("ij.plugin.AVI_Reader", "openAndReadHeader")` and the reason it is gone is not a
    # reading of the graph: driving `File > Import > AVI...` showed that a **click** stops
    # nine statements earlier, on a two-line `addMessage` that is an `ij.gui.MultiLineLabel`
    # — a name this table already had — so the row never needed one of its own. A site set
    # cannot see which arm a row takes, and that is the second time #193's closing note has
    # been the operative one on a #500 entry.
    #
    # **The second kind of substitute: no node at all is right, and the stand-in is the
    # enumerates.** `System.getProperties()` is `java.lang`'s, so this is
    # `GridBagLayout's column-growth pass`'s situation exactly — the entry that retired
    # with #502 and whose note argued the case. `doFullDump` is the one ij1 method whose
    # whole body is the enumeration, so it is the closest node the walk has, and the
    # reading it produces is a reading of *that method's reach* rather than of the JVM's.
    # Stated here because the `sealed` column will say something about `JavaProperties`
    # and nothing about `java.lang`.
    #
    # ~~`the JVM's own property table`~~ — **its node went with the vocabulary entry at
    # [#648](https://github.com/aseeber/PyFiji/issues/648)**, and it is the first entry to
    # leave this table with its one site **still unbuilt**. Every departure above went one of
    # three ways: the mechanism was built (`#615`'s, `#622`'s, `#628`'s, `#642`'s), the site
    # turned out to be the wrong arm (`#637`'s), or the name was a stand-in retired with its
    # subject (`#502`'s `GridBagLayout`). This one leaves because the **row** stopped needing
    # the site: `doFullDump` is not transcribed and will not be — R1 gives PyFiji's dump a
    # different table under a different heading, so nothing here is owed to anybody and no
    # ticket is deferred to. (Said that way on purpose: `tools/claim_audit.py` reads the
    # ordinary phrasing for this as an unattributed deferral, and it is right to — a
    # sentence that sounds like *somebody should finish this* with no issue number on it is
    # exactly the shape that census exists to catch, and here there is genuinely nothing to
    # finish.)
    #
    # Its last committed reading was `name 1 / 422`, the narrowest this table has ever held,
    # and that number is now a measurement of something nobody will take again. The sentence
    # it supported — *almost nothing in ij1 calls `doFullDump`* — was true at all four of its
    # declarations and was never the reason the row stopped. **A site set measures how much
    # of ij1 waits on a method, and nothing in it can ask whether the row waiting on it was
    # waiting for the right reason**; #637's granularity finding is the same gap one level
    # coarser, and this is the sharpest case of it the table has produced, because here the
    # reach reading was not merely imprecise but measuring a question the row had never
    # asked.
    # ~~`the toolbar's macro-tool slots`~~ — **its node went with the vocabulary entry at
    # [#615](https://github.com/aseeber/PyFiji/issues/615)**, which built it. The seeds
    # were `("ij.gui.Toolbar", "addTool")` and `("ij.plugin.tool.PlugInTool", "<init>")`,
    # and the second is worth a line on the way out: **it seeded a class this port has
    # never had a line of**, and still has none of, because the row behind the name reached
    # the slots through `MacroToolRunner` — a `PlugInTool` subclass — rather than through
    # any `PlugInTool` of ij1's own. So that seed widened every column of this entry by the
    # whole of `ij.plugin.tool`'s eleven tools, none of which the one label could touch,
    # and `--check` cannot see it for the reason #613 recorded: a site set is authored.
    #
    # Its last committed reading was `name 92 330 422`, `partial 397 25 422` and
    # `sealed 374 48 422` — the inflated one that measurement describes.
    # **`ij.text.TextWindow` is the fourth site as of
    # [#321](https://github.com/aseeber/PyFiji/issues/321)**, and it was the only node in this
    # table that two mechanisms shared: `TextWindow extends Frame` (`TextWindow.java:17`), so
    # it is a non-image top-level window by construction, and it was also
    # `a displayed ResultsTable`'s second site because `ResultsTable.show` is how most rows
    # reach one. Both readings were right and the sharing was ij1's: one class served a table
    # and a text dump, and a row was filed by which of the two it asked for.
    #
    # **The sharing ended with [#493](https://github.com/aseeber/PyFiji/issues/493)**, which
    # built `ResultsTable.show` and retired the other name — so this node is one mechanism's
    # again, and the table has no shared node at all. Worth recording rather than quietly
    # true: the sharing was declared here as a property of ij1's class graph, and what removed
    # it was a port decision and not a reading of ij1, which are the two ways a line in this
    # table can stop being accurate and only one of them means it was wrong.
    #
    # What needed it is `Plugins ▸ Utilities ▸ Threads`, whose whole window is
    # `new TextWindow("Threads", text, 420, 420)` (`ThreadLister.java:22`) and which named this
    # mechanism while this site set could not see the class it opens. `check`'s
    # `second-reading:` clause is what found that — the port said the row was waiting and the
    # `sealed` walk ruled it out — which is the clause working as #193 built it.
    # ~~`"a non-image top-level window"`~~ IS RETIRED BY PR #660
    # ([#652](https://github.com/aseeber/PyFiji/issues/652)), which landed
    # `Plugins > Utilities > Threads` (`ThreadLister`) under ADR 0018 R1 after
    # Batches 15-24 cleared the remaining sharers. `SITES` is now empty (`0`
    # mechanisms remaining in the backlog).
    # ~~`a listener registry`~~ LEFT WITH ITS MECHANISM AT
    # [#614](https://github.com/aseeber/PyFiji/issues/614), and it was **the only entry here
    # whose site set had been replaced outright while the name stayed** — #321 pointed it at
    # ij1's four registries, #538 built all four, and the name survived on `Orthogonal
    # Views`, which meant the six AWT ones. The two nodes it ended on were
    # `ij.gui.ImageCanvas.<init>` and `ij.gui.ImageWindow.<init>`, the ij1 statements that
    # install registries ij1 does not own.
    #
    # The tombstone is here because the thing it demonstrated is a property of this file and
    # not of that one: **a site set is a reading of ij1's call graph, and a mechanism outside
    # ij1 can only ever be approximated in it by its first caller.** Those two constructors
    # were the best nodes available and they were never the subsystem; `command_survey`'s
    # retirement comment is where the whole account is.
    # `Image ▸ Color ▸ Show LUT`, [#335](https://github.com/aseeber/PyFiji/issues/335), and
    # **the one site set here that is deliberately narrower than its mechanism.** What that row
    # waits on is Java2D's rasterisation of a whole off-screen drawing — `drawRect`, 768
    # `drawLine`s, three antialiased `drawString`s — and none of those is an ij1 method, so none
    # of them can be a node. `LookUpTable.drawColorBar` is the single call on the path that ij1
    # itself writes and that takes a `java.awt.Graphics` (`LookUpTable.java:82`), so it is the
    # only thing a walk of ij1's classes can be asked about.
    #
    # The under-reporting is the mirror of `GridBagLayout's column-growth pass` two entries
    # down, where the site is reached by rows the mechanism does not block. Here the site is
    # reached by *fewer* things than the mechanism would block — anything drawing a string into
    # an image is equally stuck and reaches no node here. `command_survey.MECHANISM_NAMES`' own
    # entry says both halves; this comment is the half a reader of the reach numbers needs.
    #
    # **[#445](https://github.com/aseeber/PyFiji/issues/445) is the row that sentence
    # predicted, and it arrived with two nodes.** `Image ▸ Stacks ▸ Label...` is *"anything
    # drawing a string into an image"*, and the reason the paragraph above gave for not naming
    # one — *"none of those is an ij1 method, so none of them can be a node"* — is true of
    # `drawColorBar`'s path and **false of this one**. `ImageProcessor.getStringWidth` and
    # `ImageProcessor.drawString` are ij1's own, they are what `StackLabeler` calls
    # (`dialogItemChanged:158`, `drawLabel:201`, `drawLabel:249`), and they reach the
    # rasteriser through `getStringBounds` (`:1615-1620`) and `drawString2` (`:1439-1467`)
    # respectively — both of which allocate the `BufferedImage` and take the `Graphics2D` that
    # `setupFontMetrics:1402-1414` builds. The walk said so first: with the set at one node it
    # answered `second-reading: 1 row(s) the port says are waiting on a mechanism, which the
    # sealed walk rules out`, which is the disagreement this tool exists to make loud.
    #
    # **`getStringWidth` is here and it is the one a reader would leave out.** It is a
    # *measurement* — the obvious reading is that it costs a font table — and
    # `docs/wayfinder/stack-labeler-rows.md` §2 is the 208-cell count that says otherwise:
    # `:1609-1610` takes the larger of an advance sum and a rasterised glyph's pixel bounds,
    # and the second term wins 10 times, all of them at the default click's font and depth.
    # A site set that named only `drawString` would price that row at the statement it does
    # not reach.
    # ~~`"java.awt.Graphics2D's own rasterisation": {("ij.LookUpTable", "drawColorBar"),
    # ("ij.process.ImageProcessor", "getStringWidth"), ("ij.process.ImageProcessor",
    # "drawString")}`~~ **left this table with its `MECHANISM_NAMES` entry at
    # [#622](https://github.com/aseeber/PyFiji/issues/622)**, and the three nodes went out
    # for three different reasons, which is the thing worth keeping.
    #
    # `drawColorBar` is **built** — `ij1/lut.draw_color_bar`, drawn through
    # `pyfiji/raster_painter.py` under the un-antialiased hint `LutViewer.java:49-51`
    # actually sets. `getStringWidth` and `drawString` had been built since
    # [#563](https://github.com/aseeber/PyFiji/issues/563) landed the glyph atlas, and were
    # still seeded here: a site set that is authored rather than derived can name a method
    # that stopped being an absence two hundred tickets ago, and `--check` cannot see it
    # because its question is about reach and not about whether the node is still missing.
    # Three nodes out, **none in**, and the one row that bought the name moved to
    # `Java2D's antialiased coverage` below rather than running.
    #
    # The paragraphs above are left standing because #445's reading of them is still true
    # of `Image ▸ Stacks ▸ Label...`; what changed is that the row they were written for
    # does not reach any of the three.
    # `Process ▸ Batch`'s two new names, [#340](https://github.com/aseeber/PyFiji/issues/340).
    # Both are ij1 methods with a node in the graph, so neither has the growth pass's problem.
    #
    # **The first over-reports and it is the mildest case of it in this table.**
    # `GenericDialog.addPanel` is reached by every class that puts a component in a dialog —
    # `ChannelArranger`'s thumbnail strip is the one this tree already names — and not all of
    # those rows are blocked by it: `Arrange Channels...` is *built*, because its measured
    # click is a type guard two statements before the dialog. `a menu bar that gains a row
    # after the build` is the precedent for a site reached without being the whole mechanism.
    # ~~`"GenericDialog.addPanel": {("ij.gui.GenericDialog", "addPanel")}`~~ **left this
    # table with its `MECHANISM_NAMES` entry at
    # [#553](https://github.com/aseeber/PyFiji/issues/553)**, which built the method. One
    # node out, none in, and the retirement is the **eighth** for being paid in full — with
    # the lowest ratio of labels freed to labels gated any of the eight has had: one of
    # four, where `ij.io.SaveDialog` freed eighteen of eighteen and
    # `ij.gui.NonBlockingGenericDialog` freed none of three.
    #
    # **The over-reporting the comment above named is the whole explanation of that ratio,
    # and it was named from the wrong end.** It said this site *"is reached by every class
    # that puts a component in a dialog … and not all of those rows are blocked by it"*,
    # with `Arrange Channels...` as the example of a row that reaches the node and is built.
    # True, and the case that mattered was the other one: three rows were blocked by
    # something *below* the node and a walk that stops here cannot see it. A site set on an
    # `add*` method answers *does this row hand the dialog a component*, and what gates
    # three of these four is *can this port build the component's listener* — one call
    # deeper, in a class the site set does not name. `a menu bar that gains a row after the
    # build` is still the precedent; what #553 adds is that a site may over-report by
    # being **too shallow** as well as by being too broad.
    #
    # Its six readings on the commit before it retired are in
    # `docs/wayfinder/mechanism-reach.tsv`'s history and in the table below, where they are
    # the left-hand column of the `NonBlockingGenericDialog` comparison.
    # ~~`ij.gui.NonBlockingGenericDialog`~~ was the entry under this one until
    # [#536](https://github.com/aseeber/PyFiji/issues/536), and its site was the single node
    #
    #     ("ij.gui.NonBlockingGenericDialog", "<init>"),   # NonBlockingGenericDialog.java:15
    #
    # chosen over `GUI.newNonBlockingDialog` because the factory node would have caught every
    # caller of the *two-argument* overload — `GaussianBlur`, `ImageMath`, `Convolver`,
    # `RankFilters` — whose rows #145 proved owe it nothing. That was the right site and it
    # is also why the entry retired the way it did: **a site set of exactly one constructor
    # is a mechanism priced at a constructor**, and both of its rows were stopped by the
    # statement after it. They now read against `GenericDialog.addPanel` above, whose site
    # set this ticket does not touch — so the asset loses six rows and gains none, which is
    # the first time `--write` has moved it in one direction only.
    #
    # The pair is worth keeping side by side for a reason the readings make rather than the
    # prose. The two nodes are **one statement apart** in `BatchProcessor.showDialog` —
    # `:124` constructs the dialog and `:125` puts a panel in it — and the asset's last six
    # readings of them before the retirement were
    #
    #     reading    addPanel        NonBlockingGenericDialog
    #     name       323 / 99        0 / 422
    #     class      422 / 0         422 / 0
    #     method     422 / 0         422 / 0
    #     guarded    421 / 1         421 / 1
    #     partial    397 / 25        400 / 22
    #     sealed     331 / 91        333 / 89
    #
    # Three of the six — `class`, `method` and `guarded` — could not tell the two apart at
    # all, and `partial` and `sealed` separated them by 3 rows and 2. **The one that
    # separated them is the cheapest**, `name`, by 323: no row-backing class in the tree
    # writes `NonBlockingGenericDialog` anywhere, because every caller spells the factory
    # (`GUI.newNonBlockingDialog`) and never the class it returns. That inverts #532's
    # finding, where five of six readings held still and only `partial` moved, and it is
    # the second consecutive swap on which the *sensitive* reading is a different one —
    # which is the standing argument for keeping six rather than picking the best.
    # `Analyze ▸ Gels`' three plot rows, [#290](https://github.com/aseeber/PyFiji/issues/290).
    # **The mechanism those rows name is two things and this is only the first.** The second is
    # `PlotsCanvas` — an `ImageCanvas` subclass whose `mousePressed` accumulates the peak areas
    # `Label Peaks` reads — and it is package-private in `GelAnalyzer.java:507`, so there is no
    # node here to point at: a site set naming it made this reading red on every clause at once
    # (*"no class ij.plugin.PlotsCanvas in the tree"*), which is the honest answer and not a
    # bug. `ij.gui.ImageCanvas.mousePressed` was the available substitute and is deliberately
    # not used: it is reached by every row that can put a selection on an image, so it would
    # price six lines at the whole canvas.
    # ~~`ij.gui.ProfilePlot`~~ was here until
    # [#570](https://github.com/aseeber/PyFiji/issues/570) built it. Its sites were
    #
    #     ("ij.gui.ProfilePlot", "<init>"),      ("ij.gui.ProfilePlot", "getProfile"),
    #
    # and **they were the two members #509 had already shown no Gels row arrives at** — the
    # entry outlived the rows it was sited for by sixty tickets, carrying `Plot Profile` and
    # `Plot XY Profile` instead. What makes its departure worth a note here rather than only
    # in `command_survey`: the two sites were exactly right for the two rows that inherited
    # it, which is luck rather than derivation. A site set is chosen for the rows a name has
    # *when it is declared*, and nothing re-checks it when the rows change.
    # ~~`a floating paste selection`~~ (`Edit ▸ Paste` and `Benchmark`, #304) was here until
    # [#527](https://github.com/aseeber/PyFiji/issues/527), whose three sites were
    #
    #     ("ij.gui.Roi", "startPaste"),   ("ij.gui.Roi", "endPaste"),
    #     ("ij.gui.Roi", "abortPaste"),
    #
    # and which was **the only entry whose sites were methods of a class PyFiji already
    # builds** — the reason the mechanism was named for the state rather than for the class,
    # and the precedent `Menus.installPlugin` below was allowed by. It leaves for a reason
    # none of this file's other departures has: the mechanism is still absent and still
    # declined by name in `ij1/image_plus.py`, and what went away is the *rows*.
    # `ImagePlus.java:2970` forks on `IJ.isMacro()` and both committed cells were driven
    # through `IJ.run`, so both measured the other arm; #527 built that arm and the two
    # labels left — one running, one re-filed below.
    #
    # **The property #304 claimed for this entry was never unique, and #527 measured it
    # rather than re-asserting it.** `endPaste` is transcribed in full (`ij1/roi.py`'s
    # `end_paste`, a proved no-op), and the set *"sites whose method
    # `claim_audit.transcribes` answers true for"* was **nine** before this ticket and is
    # **eight** after, across seven mechanisms —
    # `FileSaver.saveAsZip`, `FileSaver.saveAsGif`, `IJ.selectWindow`,
    # `IJ.showMessageWithCancel`, `TextRoi.updateBounds`, `ImageProcessor.getStringWidth`
    # and `ScreenGrabber`'s two. So this departure takes one member of a set that has eight
    # left, which is the opposite of what the entry's own sentence implied, and
    # `tests/test_clipboard.py` now derives the number so the next reader does not have to
    # take either sentence's word for it.
    #
    # `IJ.setAutoThreshold` does not rejoin it: `ij1/ij.py` has the class and not the
    # method, which is the ordinary shape.
    #
    # **THE ENTRY IS BACK, [#638](https://github.com/aseeber/PyFiji/issues/638), WITH ITS
    # THREE SITES UNCHANGED.** The paragraph above is accurate about `IJ.run` setting
    # `macroRunning` and wrong about how long it stays set: `IJ.java:324-329` clears it three
    # statements from the end, so a row that itself calls `IJ.run(imp, …)` turns the flag
    # off. `Benchmark.analyzeParticles` calls it twice and `Benchmark.run:45-46` calls
    # `analyzeParticles` three times, so the **second** pass reaches `:97` with
    # `IJ.isMacro()` false and lands on `startPaste`.
    #
    # **Nothing in this file could have found that, and the reason is this file's subject.**
    # A site set is a claim about the call graph, and `macroRunning` is a field written in a
    # `finally`. `Benchmark.run -> analyzeParticles -> ImagePlus.paste -> Roi.startPaste` is
    # a path this walk has always reported; what it cannot report is that the path is taken
    # on the second call and not the first. That is the `NOT checked` clause at the bottom of
    # `check` — *whether a row is gated* — arriving for the first time as a **re-admission**
    # rather than as a false positive, and `#150`'s `ContrastAdjuster` precedent is the same
    # blindness in the other direction.
    #
    # So the three sites are restored verbatim and the paragraph above is kept as the
    # history. The *"only entry whose sites were methods of a class PyFiji already builds"*
    # property comes back with them, and the eight-member set the retirement shrank goes back
    # to nine — `tests/test_clipboard.py` derives it, which is why neither number is typed
    # here.
    # ~~`a floating paste selection`~~ IS RETIRED A **SECOND** TIME BY
    # [#642](https://github.com/aseeber/PyFiji/issues/642), with the same three sites:
    #
    #     ("ij.gui.Roi", "startPaste"),   ("ij.gui.Roi", "endPaste"),
    #     ("ij.gui.Roi", "abortPaste"),
    #
    # and this is the **first entry in this file to leave with every one of its sites
    # built** — all three are in `ij1/roi.py` now, with `updatePaste` and `getPasteMode`
    # beside them, so `claim_audit.transcribes` answers true for the whole frozenset. Three
    # of this file's retirements left while the mechanism was still absent (#527's of this
    # very entry, `GridBagLayout`'s, `MultiLineLabel`'s), two left with a site already built
    # (#622, #628) and this one leaves with nothing left to build.
    #
    # **The entry's own history is the finding and it is not about pastes.** #304 declared
    # it; #527 retired it on the ground that the rows had reached past it; #638 put it back
    # verbatim, having measured that they had not; and it leaves now because the sites
    # landed. So the same three `(class, method)` pairs have been read as *absent*,
    # *irrelevant*, *absent again* and *built*, and in none of those four readings did the
    # frozenset change by a character. A site set says what a mechanism **is**. It cannot
    # say whether a row needs it, and the four tickets that disagreed about this entry were
    # every one of them disagreeing about that second question.
    #
    # The property #304 claimed for it — *"the only entry whose sites are methods of a class
    # PyFiji already builds"* — leaves with it, and `tests/test_clipboard.py` derives the
    # set it was a member of rather than typing a count.
    #
    # [#642](https://github.com/aseeber/PyFiji/issues/642)'s entry, `Benchmark`'s successor
    # name and **one site**, which is the narrowest this table can be:
    # `ResultsTable.sort(String)` has a single declaration (`ResultsTable.java:1616`) and no
    # overload, so there is no fork to seed around — the shape `IJ.setAutoThreshold` needed
    # two sites for and `Roi.abortPaste` needed a seed for.
    #
    # **It inherits the retired entry's property and inverts it.** That one's sites were
    # three methods of a class PyFiji already builds and were all absent; this one's is a
    # method of a class PyFiji builds 1,700 lines of and it is the **only** method of that
    # class any live refusal names. So the `name` reading here is a measurement of how
    # narrow a declaration can be before the `(class, method)` unit stops being able to
    # express it, and the answer is that one method is still inside it.
    # ~~`ij.measure.ResultsTable.sort`~~ **RETIRED AT
    # [#647](https://github.com/aseeber/PyFiji/issues/647)**, with its one site:
    #
    #     ("ij.measure.ResultsTable", "sort"),
    #
    # `MECHANISM_NAMES` no longer declares the name — `Benchmark` was its only label and the
    # row runs — so `SITES` loses the key with it and the asset loses six lines.
    #
    # **IT LEAVES WITH ITS SITE BUILT, WHICH IS THE SECOND ENTRY IN THIS FILE TO DO SO**
    # (#642's `a floating paste selection` was the first, three retirements ago). The
    # paragraph above claimed this was the narrowest a declaration in this table can get —
    # one method, no overload, no seed — and that held all the way to the build: what landed
    # is `results_table.ResultsTable.sort` and the `_ComparableEntry` it sorts with, and
    # nothing else moved in `ij1/results_table.py`.
    #
    # **AND THE NARROWNESS TURNED OUT TO BE ABOUT THE WRONG AXIS.** A one-site entry is as
    # narrow as this unit can express, and it still said nothing about the thing that
    # actually had to be settled before the site could be trusted — `ComparableEntry`'s order
    # is intransitive over NaN, and `Arrays.sort` leaves a NaN-interleaved descending column
    # untouched rather than sorting or throwing. That is a property of the *comparator* and
    # not of the `(class, method)` pair, so no reading of this table at any width could have
    # carried it. `tools/results_table_reference.js`' `sort` group is where it lives instead.
    # The `name` reading's measurement stands: one method is still inside the unit.
    # ~~`IJ.setAutoThreshold`~~ (`Plugins ▸ Utilities ▸ Benchmark`,
    # [#527](https://github.com/aseeber/PyFiji/issues/527)) was here until #638, with
    #
    #     ("ij.IJ", "setAutoThreshold"),   ("ij.IJ", "setStackThreshold"),
    #
    # and it goes because `MECHANISM_NAMES` no longer declares the name: `Benchmark` was its
    # only label and the row never stopped there. #555 built `:1502`, which is the arm
    # `Benchmark` takes, and the five paragraphs below — written across four tickets, each
    # explaining why the entry stayed — were all reasoning about statements the row's *first*
    # pass walks straight past. `:1512`'s `setStackThreshold` is still absent and still
    # refused by name in `ij1/threshold_adjuster.py`; no label waits on it, which is
    # `MECHANISM_NAMES`' unit and therefore this table's.
    #
    # **The price it wrote down for its own re-filing was paid by nobody and is now moot.**
    # Three of those paragraphs end by costing a move to `ParticleAnalyzer.analyze` — a
    # `SITES` entry for an overload pair, plus *"a decision about whether a command-string
    # dispatch is an edge"*. #638 is the ticket they were deferring that decision to, and it
    # did not need to take it: the row does not stop in `ParticleAnalyzer` at all.
    # Recorded because a deferred decision that expires is worth as much as one that is
    # taken, and nothing else here would say so.
    # [#527](https://github.com/aseeber/PyFiji/issues/527)
    # — the successor of the entry above, for the row that did not land. Two sites and not
    # one, for `a floating paste selection`'s own reason: `IJ.java:1499-1502` is a fork, and
    # `setStackThreshold` (`:1512`) is the arm a `method` containing `"stack"` takes. It is
    # `private static`, so a walk that reached only it would read as reaching nothing unless
    # it is seeded — the same shape as `abortPaste` in the retired entry, which is why this
    # entry inherits the argument rather than restating it. Neither of `Benchmark`'s two
    # calls passes `"stack"`, so the row itself takes `:1502`; the arm is in the set because
    # the mechanism is the method and not the row.
    # **[#555](https://github.com/aseeber/PyFiji/issues/555) BUILT THE FIRST OF THESE TWO
    # SITES AND THE ENTRY STAYS**, which is the only shape this table has that its own
    # `check` would not let it resolve. `IJ.java:1499-1502` is a fork: `ij.set_auto_threshold`
    # now takes `:1502` whole and still refuses `:1512`'s `setStackThreshold` by name, so one
    # of the two sites is built and one is a wall.
    #
    # `Benchmark` passes `"Default"`, takes the built arm, and moves two statements to
    # `ParticleAnalyzer.analyze` — so the *row* is past this entry and the *mechanism* is
    # half here. Re-pointing it was tried on #555's branch and this tool refused it in one
    # line: `second-reading: ['Benchmark -> ParticleAnalyzer.analyze']`, because
    # `Benchmark.analyzeParticles:101` is `IJ.run(imp, "Analyze Particles...", ...)` and a
    # **command string is not an edge**. The `sealed` walk reads ij1's call graph, the row
    # reaches that class through `Executer`, and no seed in this table can express that.
    #
    # So the price of the re-filing is written down rather than paid: a `MECHANISM_NAMES`
    # swap, a site set for `ParticleAnalyzer.analyze` (`:466` and `:472`, an overload pair
    # this table's `(class, method)` key cannot tell apart), **and** whatever `second-reading`
    # needs to stop ruling the row out — which is a decision about whether a command-string
    # dispatch is an edge, and that is `Plugins > Utilities > Benchmark`'s ticket and not
    # this one.
    # ~~`GenericDialog.addSlider`~~ was here from
    # [#307](https://github.com/aseeber/PyFiji/issues/307) until
    # [#545](https://github.com/aseeber/PyFiji/issues/545) built the method. Its site was
    # `("ij.gui.GenericDialog", "addSlider")`, and the comment beside it was right about why
    # one key covers three overloads and silent about what that key could not say — the same
    # coarseness #548 recorded for `("ij.gui.ShapeRoi", "<init>")`, here on an arity rather
    # than a parameter type, and here it costs nothing because all three overloads landed.
    #
    # **The two entries below are what the retirement bought**, and they are `SITES` seeing
    # something `MECHANISM_NAMES` could not: both are the obstacle a label was *actually*
    # stopped at while its sentence named the slider. Each is a real ij1 method with a node
    # in the graph, so neither has the growth pass's no-site problem.
    #
    # `Process ▸ Math ▸ Gamma...`. `ImageProcessor.gamma` (`:2193`) is a one-line
    # `process(GAMMA, value)`, so the site that matters is `process` — but `process` is
    # package-private and per-subclass, and a walk seeded on four `process` nodes would read
    # every arithmetic row in the tree as waiting on gamma. Seeded on `gamma` alone, which is
    # the public door and the only one `ImageMath.java:105` opens.
    # ~~Retired by being built, [#556](https://github.com/aseeber/PyFiji/issues/556).~~
    #     "ImageProcessor.gamma": frozenset({
    #         ("ij.process.ImageProcessor", "gamma"),           # ImageProcessor.java:2193
    #     }),
    # The narrow-node choice above was right and the `NARROW` tuple is where it is
    # recorded: `grep -rn "\.gamma(" ij/` answers with `ImageMath.java:105` and the
    # declaration and nothing else, so the public door and the only caller are one hop
    # apart and the site set could not have been smaller. That it stayed a one-site entry
    # for its whole eleven-ticket life is the evidence the seeding rule works — the
    # alternative, four per-subclass `process` nodes, would have read every arithmetic row
    # in `Process > Math` as waiting on gamma and the queue would have said 19 where it
    # said 1.
    # `Process ▸ Noise ▸ Remove Outliers...`. **One site, and the first draft had two.**
    # It was keyed on `ij.process.ImageStatistics` with `getStatistics` beside this node,
    # until `claim_audit --check` pointed out that `ij1/image_statistics.py` transcribes
    # that class whole — so the second site named something built and the key named a
    # mechanism that is not absent. The door is what is missing: `ImagePlus.java:1111-1117`,
    # six lines over parts the port already has.
    #
    # Seeding on `getStatistics` would also have been the `addPanel` over-reporting problem
    # at ten times the width, since most of `ij.plugin.filter` reaches it — a mechanism's
    # site set wants the narrowest node that *is* the absence, and here the narrow node and
    # the correct one turned out to be the same node for the same reason.
    # ~~Retired by being built, [#556](https://github.com/aseeber/PyFiji/issues/556).~~
    #     "ImagePlus.getRawStatistics": frozenset({
    #         ("ij.ImagePlus", "getRawStatistics"),             # ImagePlus.java:1111
    #     }),
    # **This entry is why the pair above and below it are worth reading together.** It was
    # the broad control for `NARROW` (`:2085-2086`) -- a getter with callers all over
    # `ij.plugin.filter` in ij1 and exactly one here -- and the landing confirms the
    # asymmetry rather than resolving it: `ij1/image_plus.py` now has the method, its one
    # caller is still `RankFilters.showDialog:129`, and nothing else in this port has grown
    # a reason to call it. So a site set derived from ij1 overstates reach for every getter
    # the port has not yet needed, and the only correction is a landing.
    # ~~`a processor-level threshold`~~ (`Process ▸ Math ▸ NaN Background`, #307) was here
    # until [#518](https://github.com/aseeber/PyFiji/issues/518) **refuted** it. Its sites
    # were
    #
    #     ("ij.process.ImageProcessor", "getMinThreshold"),     # ImageProcessor.java:792
    #     ("ij.process.ImageProcessor", "getMaxThreshold"),     # ImageProcessor.java:797
    #
    # and the entry's own reading — *"the two getters and not `setThreshold`, which is the
    # direction the row needs"* — was exactly right about the direction and could not see the
    # statement above the call. `ImageMath.java:179` latches the pair, so the read happens
    # once, from the processor `ImagePlus.setThreshold` wrote to, and `image_plus`'s field is
    # that value under ADR 0007. The row runs.
    #
    # **This is the first site set retired for naming something that was not missing**, and
    # the asset has now lost entries four ways: the class was built (`ij.io.SaveDialog`), the
    # name was re-scoped, the name named nothing anybody refused on, and this. The fourth is
    # the one a site set is structurally blind to: a seed is a pair of `(class, method)`
    # nodes and says nothing about whether a caller can reach the value by another route.
    # `Image ▸ Overlay ▸ Add Image...` and `Edit ▸ Selection ▸ Image to Selection...`,
    # [#288](https://github.com/aseeber/PyFiji/issues/288). The constructor alone: the two
    # setters below it are what the dialog's opacity and zero-transparent fields reach
    # (`OverlayCommands.java:238-239`), and a walk that reached the class at all reached them,
    # so seeding on three would have said nothing the one says.
    #
    # **Retired by [#519](https://github.com/aseeber/PyFiji/issues/519)**, whose site was
    # `("ij.gui.ImageRoi", "<init>")` — and the one-site seed was the right call for a reason
    # that only shows now that the class is built: the constructor really is the whole of
    # what both rows reach. `setOpacity` is never called on the sweep's macro arm (`:237`'s
    # guard is false) and `setZeroTransparent`'s body is never entered (`:97`'s guard is
    # false), so a three-site seed would have counted two methods no row of the 424 executes.
    # A site set is a claim about *reach* and this one was exactly right about it.
    # ~~`Image ▸ Overlay ▸ Flatten`, same ticket~~ — ~~`"ImagePlus.flatten"` with both
    # `flatten` and `flattenStack` as sites~~ — IS RETIRED BY
    # [#526](https://github.com/aseeber/PyFiji/issues/526), which built `flatten` and named
    # `flattenStack` from inside the built row. The two-member set was right for the reason
    # it gave and the landing is what proves it: `OverlayCommands.flatten` really does pick
    # between them, and the arm it picks on a PyFiji drive is the first, so a one-member set
    # would have read the stack arm's absence as nothing at all.
    #
    # `Analyze ▸ Tools ▸ Calibration Bar...`,
    # [#526](https://github.com/aseeber/PyFiji/issues/526).
    # **One site, and it is a method and not a shape.** The row reaches
    # `ImagePlus.flatten` -- which PyFiji now has -- and stops inside it, at the one element
    # kind of the bar's overlay whose rasterisation #526 measured as blended:
    # `ImageCanvas.drawRoi:420-421` forks a `TextRoi` out to `drawText` and every other
    # element of that overlay is a rectangle or a horizontal line.
    #
    # **Not a second spelling of `java.awt.Graphics2D's own rasterisation`**, and the two
    # site sets say why: that one seeds on `ImageProcessor.drawString` and
    # `LookUpTable.drawColorBar`, which draw *into a processor*, and it is named on the
    # premise that PyFiji has the API and not the pixels. #526 made that premise too wide --
    # `pyfiji/raster_painter.py` reproduces `drawRect`, `fillRect`, an axis-aligned
    # `drawLine` and an odd `BasicStroke` **byte for byte**, measured over twenty selections
    # -- so what is absent is no longer *the rasteriser* but the antialiased **coverage** of
    # the shapes `STROKE_NORMALIZE` does not snap. A row filed under the older name would
    # read as waiting on a thing this port has.
    # **Two sites, and only one of them is reachable by this walk** -- which is a finding
    # about the extractor and is recorded rather than worked around. `drawText` is the
    # statement the row really stops at, and the call that reaches it is
    # `((TextRoi)roi).drawText(g)` (`ImageCanvas.java:419`): a **cast receiver**, which
    # `_targets` cannot resolve to a class any more than it could resolve #321's bare
    # `super(` or #331's package-qualified name. So `drawRoi` is in the set as the nearest
    # node the graph can see, and `drawText` is in it because deleting it would make the set
    # a claim about the fork rather than about the glyph. The `second-reading:` clause is
    # what found this, for the fourth time and in its usual shape: the port said the row was
    # waiting and the walk said it could not get there.
    #
    # **A third site arrived with `Show LUT` at
    # [#622](https://github.com/aseeber/PyFiji/issues/622), and it is the degenerate one.**
    # That row reaches the same missing table by the opposite pair of hints —
    # `LutViewer.java:50` names the greyscale `VALUE_TEXT_ANTIALIAS_ON` and leaves
    # `KEY_ANTIALIASING` at Java2D's OFF, where `flatten` does the reverse — and the
    # statement it stops at is `java.awt.Graphics2D.drawString`, which has **no ij1 node at
    # all** — not a missing edge this time but a missing node, which no extractor could
    # recover because the method is not ij1's. It is seeded anyway rather than omitted,
    # because `--check`'s `second-reading:` clause reads the port's own refusal ruling
    # against this walk and a name whose row the walk cannot reach is a finding: that
    # clause has now fired five times, after #321's bare `super(`, #331's
    # package-qualified name, #315's second door and `drawText`'s cast receiver.
    #
    # **`scaledX` and not `run`, and the difference was measured rather than argued.**
    # `run` is the method that contains the three `drawString`s and is the obvious seed;
    # seeded on it, this mechanism's `name` reading goes **84 -> 417 of 422**, because that
    # reading is a scan for the site's method name and every `PlugIn` in the population
    # declares one called `run`. `scaledX` is private to `LutViewer`, is called only from
    # the polyline loop inside `run` (`:64`, `:67`, `:80`, `:83`, `:95`, `:98`), and `:116`
    # is unconditional below every one of those calls — so reaching it is reaching the
    # glyph, and the name scan stays a measurement of this mechanism instead of a
    # measurement of the word *run*. Both seeds answer one row under `sealed`; only one of
    # them leaves the other five readings worth printing.
    # ~~`Java2D's antialiased coverage`~~ **LEFT THIS TABLE WITH ITS `MECHANISM_NAMES`
    # ENTRY AT [#629](https://github.com/aseeber/PyFiji/issues/629)**, which measured the
    # coverage, and the three nodes split two to one: `LutViewer.scaledX` goes because
    # `Show LUT` runs, and the other two stay — under a new key, because what the surviving
    # label waits on is the **fork** rather than the rasteriser under it.
    #
    # `Analyze ▸ Tools ▸ Calibration Bar...`, the one label.
    # **The site set shrinks by the row that left and keeps the two the row that stayed
    # reaches**, which is the first time a retirement here has been a rename of part of a
    # set rather than a deletion of all of it. `drawRoi` is the fork
    # (`ImageCanvas.java:418-419`) and `drawText` is where it forks to; the seed is both,
    # because a reading of either alone answers the wrong question — `drawRoi` is reached by
    # every row that flattens an overlay and `drawText` is reached by nothing in this port at
    # all, which is `--check`'s `second-reading:` clause firing on a cast receiver for the
    # sixth time.
    # ~~`ij.gui.TextRoi.drawText`~~ IS RETIRED BY
    # [#636](https://github.com/aseeber/PyFiji/issues/636), which built the method:
    #
    #     "ij.gui.TextRoi.drawText": frozenset({
    #         ("ij.gui.ImageCanvas", "drawRoi"),                # ImageCanvas.java:410
    #         ("ij.gui.TextRoi", "drawText"),                   # TextRoi.java:274
    #     }),
    #
    # **Both halves of that seed were right and the entry was still measuring the wrong
    # thing**, which is a fifth shape for this table's blind spot. `drawRoi` was in the set
    # because `drawText` alone reads as unreachable — the `second-reading:` clause on a cast
    # receiver — and both are genuinely on the path. What neither could express is that the
    # *row* had a second absence in front of them, in a module this key does not name:
    # `calibration_bar.add_text` was placing every label `ascent` pixels low. #628 found
    # this set keeping a **built** site for 56 tickets (`PNG_Writer.writeImage`) and #622
    # found the same on the adjacent key; this one is the complement — the set was correct,
    # complete and reachable, and the label behind it was blocked by something no
    # `(class, method)` pair could have held, because the defect was in the **caller that
    # builds the argument** rather than in anything the mechanism calls.
    # ~~`an ImageIO encoder`~~ IS RETIRED BY
    # [#628](https://github.com/aseeber/PyFiji/issues/628), which built
    # `JpegWriter.saveAsJpeg` and the encoder under it:
    #
    #     "an ImageIO encoder": frozenset({
    #         ("ij.plugin.PNG_Writer", "writeImage"),           # PNG_Writer.java:50
    #         ("ij.plugin.JpegWriter", "saveAsJpeg"),           # JpegWriter.java:45
    #     }),
    #
    # and the record is worth keeping for the half of it that was **stale for 56 tickets**.
    # #526 seeded this key with the two methods that reach `javax.imageio`, one per row.
    # `PNG...` ran at #572 and `PNG_Writer.writeImage` stopped being an absence that day —
    # but it stayed in this set, because `--check` asks whether a site is *reachable* and
    # never whether it is still *missing*. That is the same blind spot #622 recorded when it
    # found two of `java.awt.Graphics2D's own rasterisation`'s three sites had been built at
    # #563 and sat here for 59 tickets, and it is the second instance, on the second
    # consecutive key to retire with a built site still named in it.
    #
    # So the honest reading of this key's last 56 tickets is that its `name`, `class` and
    # `method` figures were measuring a two-row mechanism that had been a one-row mechanism
    # since #572, and no reading in `mechanism-reach.tsv` could say so.
    # ~~`ij.plugin.frame.RoiManager`~~ IS RETIRED BY
    # [#537](https://github.com/aseeber/PyFiji/issues/537), which built all four of its
    # sites — `getInstance`, `getInstance2`, `moveRoisToOverlay` and `setOverlay` — and the
    # four-site reading is worth keeping as a record because it was **right about the rows
    # and wrong about the price**. Its comment said *"`<init>` is deliberately not among
    # them... what both rows need is the window's contents"*, and that is exactly what
    # happened: `From ROI Manager`'s committed cell is the `getInstance2()==null` arm and
    # needed no window at all, while `To ROI Manager` reached `setOverlay` through a
    # constructor the site set never named. So a site set chosen to be *about the rows
    # rather than about the class* described the landing correctly and still priced it as
    # four methods of a 2,987-line file.
    # `Image ▸ Overlay ▸ Overlay Options...`, same ticket. `showDialog` and not `<init>`,
    # which is the one place this table's usual instinct is wrong: `RoiProperties`'
    # constructor is four assignments and a title test (`RoiProperties.java:36-52`) and
    # decides nothing, while every widget, every read-back and the `Analyzer.drawLabels`
    # write that is this row's measured cell are inside `showDialog` (`:64-411`). A class
    # whose constructor is free and whose method is the mechanism is the inverse of
    # `ij.io.SaveDialog` above, so the two entries have opposite shapes on purpose.
    # Retired in Batch 6 (B6-7): OverlayCommands.options (`Overlay Options...`) built.
    # "ij.gui.RoiProperties": ("ij.gui.RoiProperties", "showDialog") -> see command_survey history.
    # `Image ▸ Overlay ▸ Labels...`, [#318](https://github.com/aseeber/PyFiji/issues/318).
    # **Both directions, where `a processor-level threshold` above seeds only one** — and the
    # contrast is the reading rather than a difference in taste. That entry says *"the two
    # getters and not `setThreshold`, which is the direction the row needs: a row that only
    # ever wrote the field would not be blocked by its absence"*. This row does both:
    # `OverlayLabels.showDialog:47-52` reads all five to fill six widgets, and
    # `dialogItemChanged:93-100` writes all five back. So a class reaching only the setters
    # really does reach this mechanism, and `ij.plugin.GelAnalyzer` is the specimen —
    # `updateRoiList` calls `drawLabels(true)`, `setLabelColor` and `drawBackgrounds(true)`
    # (`GelAnalyzer.java:253-255`) and reads nothing.
    #
    # `setLabelFont`'s two overloads are one node, which is `GenericDialog.addSlider`'s case;
    # `scalableLabels()` (`:487`) is deliberately out, because it is the sixth property and no
    # widget of this dialog can move it — `:100` calls the one-argument `setLabelFont`, which
    # leaves `scalableLabels` alone (`:405-407`). A site nothing in the row can reach would
    # make a class that touches only *that* field read as waiting on this row's mechanism.
    # ~~`"an overlay's label properties"`~~ IS RETIRED BY Batch 23 (`B23-1` /
    # [#650](https://github.com/aseeber/PyFiji/issues/650)), which transcribed
    # `ij.gui.Overlay` label properties (`getDrawLabels`, `getDrawNames`,
    # `getDrawBackgrounds`, `getLabelColor`, `getLabelFont`, `drawLabels`, `drawNames`,
    # `drawBackgrounds`, `setLabelColor`, `setLabelFont`) under ADR 0007 §6 addendum
    # (Ruling R2) and landed `Image > Overlay > Labels...`. Only
    # `"a non-image top-level window"` remains in `SITES`.
    # ~~`ij.gui.ImageWindow.close`~~ was here from
    # [#305](https://github.com/aseeber/PyFiji/issues/305) until
    # [#501](https://github.com/aseeber/PyFiji/issues/501) built it. Its note said *"the site
    # is `close` alone and naming the class would have priced two windows PyFiji already draws
    # at two rows"*, and the two entries that replace it are the two halves that reading
    # split into: one row needs a different **method of the same class**, and one needs a
    # different **method of the row's own class**.
    #
    # ~~`ij.gui.ImageWindow's replacing constructor`~~, `Image ▸ Hyperstacks ▸ Stack to
    # Hyperstack...`, was here for one ticket — from #501 until
    # [#580](https://github.com/aseeber/PyFiji/issues/580) built it — and it was **the one
    # entry this table ever seeded on `<init>`**. That is the reading worth keeping:
    # `ImageWindow`'s replacing arm (`:107-131`) is reached only by constructing over an
    # image that already has a window, so there was no method name to seed —
    # `HyperStackConverter.java:229` writes `new StackWindow(imp2)` and the arm is inside the
    # superclass constructor it delegates to. Seeding `ij.gui.StackWindow`'s constructor
    # instead would have made every `new StackWindow` in ij1 read as reaching it, which is a
    # great many rows that open an ordinary stack window and reach nothing of the sort.
    #
    # Its departure is the shortest life any entry here has had, and the pair with the
    # `ij.gui.ImageWindow.close` note above is the whole of why: one class, two arms, two
    # entries, two tickets. Nothing replaces it, because what the row waited on is now a
    # method on both of this port's window classes.
    # ~~`ij.io.FileOpener`~~, #305's, retired by
    # [#510](https://github.com/aseeber/PyFiji/issues/510) when the class landed. It was the
    # one entry seeded on **both** a constructor and a method, and the reading behind that is
    # worth keeping even though the seed is gone: `ImagePlus.revert` is
    # `new FileOpener(fi).revertToSaved(this)` on one line (`ImagePlus.java:2317`), so a walk
    # reaching the method reaches the constructor and vice versa, and seeding both said *the
    # row needs the class* rather than one of its methods. That claim was true then and is
    # paid now — `ij1/file_opener.py` is the class.
    #
    # What replaced it for `File ▸ Import ▸ TIFF Virtual Stack...` was one method **above** it
    # rather than below, because building the lower half showed the walk stopping earlier
    # than the refusal claimed. `getTiffInfo` and not `<init>`: `new TiffDecoder(dir, name)`
    # is two assignments (`TiffDecoder.java:82-85`) and every caller in ij1 constructs one
    # before asking it anything, so a constructor seed would read a dozen rows that merely
    # *name* a TIFF as reaching this. The method is where the IFD walk is, and it is the one
    # `FileInfoVirtualStack.java:82` calls.
    #
    # ~~`TiffDecoder.getTiffInfo`~~ retired by
    # [#581](https://github.com/aseeber/PyFiji/issues/581), which paid it and the
    # `ij.VirtualStack` behind it in one commit. **Nothing replaces it**, and the reason is
    # worth one line: the second absence was never seeded here at all, because the row's
    # refusal sentence named only the first and this table is seeded off those sentences.
    # So a mechanism that two absences stood behind was represented in this reading by one
    # of them, and the walk's `sealed` column counted the rows reaching a name that was
    # half the debt. The rule that produced that is the right one — a sentence may name one
    # mechanism — and the consequence is that this table reports *where a named absence is
    # reachable from* and never *whether the name is the whole of what is missing*.
    # `File ▸ Quit`, same ticket. **`quit` and not `run`**, even though `quit`'s whole body is
    # four lines that start a thread and the work is in `ImageJ.run` (`:824-854`): `run` is in
    # `ENTRY_FALLBACK` above, so seeding it would make every class that inherits an entry
    # method read as reaching this mechanism. `quit` is the name `Commands.java:45` calls and
    # it is the only caller of that thread there is.
    # ~~`ImageJ.quit`~~ RETIRED BY [#630](https://github.com/aseeber/PyFiji/issues/630),
    # which built the thread's body (`ij1/imagej.py`'s quit block) and
    # `WindowManager.close_all_windows`, and retired the name from
    # `command_survey.MECHANISM_NAMES` in the same commit — the `vocabulary` clause's two
    # directions, as the three tombstones below it each did.
    #
    # **The seed note above was right about the hazard and the hazard was never the reason
    # this node read 1.** It argued `quit` over `run` because `run` is in `ENTRY_FALLBACK`
    # and would have made every `PlugIn` read as reaching the mechanism — the same
    # measurement #622 took for `LutViewer.run` and got 417 of 422. True, and beside the
    # point here: `quit` has **two** call sites in all of ij1 (`Commands.java:45` and
    # `ImageJApplet.java:40`) and only one of them is a row, so the node read 1 of 422
    # whatever it was seeded with, and `NARROW` below is where that fact lived.
    #
    # It leaves with `partial == guarded` still exact, which is the stronger claim `NARROW`
    # substitutes for the inequality — so the membership and the node go together and
    # neither is a loosening.
    # ~~`Window ▸ Put Behind [tab]`, same ticket. **Both overloads**, for
    # `GenericDialog.addSlider`'s reason: `WindowManager.putBehind` calls the `int` form
    # (`:516`) and the rest of ij1 overwhelmingly calls the `String` one, so a walk seeded on
    # only the `int` would read a class that reaches window selection everywhere as reaching
    # none. The walk is keyed on the method name, so the two overloads are one site — written
    # once, said here.~~
    #
    # ~~`IJ.selectWindow`~~ RETIRED BY [#613](https://github.com/aseeber/PyFiji/issues/613),
    # which built `WindowManager.putBehind`, `setCurrentWindow` and the timeout arm between
    # them, and retired the name from `command_survey.MECHANISM_NAMES` in the same commit —
    # the `vocabulary` clause's two directions, as `ij.process.FHT`'s and
    # `ij.plugin.FITS_Writer`'s tombstones above each did.
    #
    # **Its `sealed` reading was the widest thing in this file that was not about windows,
    # and the note above is why.** Seeding both overloads made every class that selects a
    # window *by title* read as reaching the mechanism one row waited on, and that row
    # reached it by **id**, through a method — `putBehind` — that no other caller in ij1
    # has. The note defended the breadth on the grounds that the narrow seed would
    # under-report, and it was right about that and wrong about what the column then meant:
    # what it measured was *how many rows select a window*, which is #614's finding about
    # `Orthogonal_Views`' six `java.awt.Component` registries arriving from the opposite
    # direction — there the sites were too few to name the subject, here too many — and the
    # pair is the clearest statement this file has that `sealed` is a property of the seed.
    # ~~`Analyze > Measure` and the ROI popup's~~, [#327](https://github.com/aseeber/PyFiji/issues/327).
    # **One method and deliberately not two.** The absence behind that row was the *indexed*
    # column pair — `setDefaultHeadings` writing 38 heading slots and `addValue(int,double)`
    # writing through them — and only the first of the two could be a site here. The walk is
    # keyed on the method name, exactly as `IJ.selectWindow`'s note says, and `addValue` is
    # also the String door every table in ij1 is filled through: seeding on it would report a
    # mechanism reached by nearly every row that touches a table, which is the opposite of
    # what that row waited on. `setDefaultHeadings` has two callers in the whole tree and
    # both are in `Analyzer`.
    #
    # ~~`ResultsTable.setDefaultHeadings`~~ LEFT WITH
    # [#508](https://github.com/aseeber/PyFiji/issues/508), WHICH BUILT IT AND THE INDEXED
    # DOOR BESIDE IT. The reading above held: the two were one absence, and the ticket that
    # paid one paid both in the same file.
    #
    # The two entries below replace it, and they are what its three labels left for. Both
    # are named for a **method** for this entry's own reason — ~~`ij.gui.Plot` is the one
    # exception, because PyFiji has two constants of it and nothing else, so the class *is*
    # the absence.~~
    #
    # **That justification expired with [#570](https://github.com/aseeber/PyFiji/issues/570)
    # and the node did not move for two tickets**, which is this asset's own version of a
    # stale claim: #570 built 1,565 lines of `ij.gui.Plot`, including the constructor this
    # node was seeded on, and retired a *different* entry (`ij.gui.ProfilePlot`) in the same
    # commit — so nothing re-read this one. `tools/claim_audit.py` cannot see it, because a
    # `SITES` value is a tuple and not a sentence.
    #
    # The seed moves to `setStyle` with [#579](https://github.com/aseeber/PyFiji/issues/579),
    # and that is where the entry's one surviving label actually stops:
    # `ZAxisProfiler.java:108` is `plot.setStyle(0, "black, gray, 1, connected")`, and
    # `<init>` at `:105` runs. A constructor seed also could not unseal anything by leaving
    # — #580's entry made that point from the other side when `ij.gui.ImageWindow`'s
    # `<init>` went out — so this is the table's last `<init>` and it goes by being
    # **superseded** rather than by being retired.
    #
    # One method and deliberately not three. `setColor`, `setLineWidth` and `drawLine` are
    # all below `:108` on the arm a click takes, and all three are names ij1 calls from
    # everywhere: seeding on them would report a mechanism reached by nearly every row that
    # touches a plot, which is `IJ.selectWindow`'s and `ResultsTable.addValue`'s warning
    # two entries up. `setStyle` has **three** call sites in the whole 1.54p tree.
    #
    # ~~`ij.gui.Plot`~~ LEFT WITH [#587](https://github.com/aseeber/PyFiji/issues/587),
    # WHICH BUILT `setStyle` AND THE SHAPE IT SELECTS. Its site was
    #
    #     ("ij.gui.Plot", "setStyle"),                          # ZAxisProfiler.java:108
    #
    # and the entry lived **one ticket** under that seed, which is the shortest life any
    # site set here has had. The reading it was re-seeded on was right and that is the
    # finding worth keeping: the `<init>` seed it replaced was reachable from anything that
    # makes a plot, and the method seed was reachable from three call sites — so the one
    # landing this table saw under the precise seed is the one where the honest citation
    # got **six hops longer** (#579 measured `File > Save As > Tiff...` at 8 hops rising to
    # 14) and then the whole entry left. A seed made more precise buys a better reading for
    # exactly as long as the mechanism survives, and precision is cheapest to add on an
    # entry nobody is about to pay.
    # ~~`ImageStatistics.getCentroid`~~ (`Image > Overlay > Measure Overlay`, #508) was here
    # until [#518](https://github.com/aseeber/PyFiji/issues/518) **built it**. Its sites were
    #
    #     ("ij.process.ImageStatistics", "getCentroid"),        # ImageStatistics.java:187
    #     ("ij.process.ByteStatistics", "getCentroid"),         # ByteStatistics.java:88
    #     ("ij.process.ShortStatistics", "getCentroid"),        # ShortStatistics.java:136
    #     ("ij.process.FloatStatistics", "getCentroid"),        # FloatStatistics.java:172
    #
    # and **the four-spelling finding is the part worth keeping**, because it is about this
    # tool rather than about the row: the call is `getCentroid(ip, minThreshold,
    # maxThreshold)` *unqualified* inside each subclass constructor, so the graph resolves
    # it to the class that owns the body and three of the four own one. A seed on the base
    # class alone was reached by **no row of the 422**. #508 found that by filing the entry
    # one spelling short and watching `second-reading` rule the row out, and it is the one
    # case this asset has of a site set being wrong by *inheritance* rather than by
    # overload. `ColorStatistics` was correctly absent — it calls the base's one-argument
    # form (`ColorStatistics.java:31`) and declares no override of its own.
    #
    # The transcription kept the shape: `ij1/image_statistics.py` has four module functions
    # under one `CENTROID` bit, `_get_centroid` being the base that the colour path takes.
    # So the entry was right about the dispatch being four things and the price was one
    # coordinate sum written four times, which is what *"the site is the subclass override
    # and not the `getStatistics` entry point"* bought: the reading was of a method with no
    # caller outside the four constructors, and that stayed true all the way to the build.
    # `Analyze > Set Measurements...`, same ticket, and `GenericDialog.addSlider`'s shape:
    # named for the widget method because `ij.gui.GenericDialog` is a class PyFiji builds
    # most of. **Both overloads are one site**, for `IJ.selectWindow`'s reason — the
    # four-argument form is what `doSetDialog` calls twice (`Analyzer.java:170`, `:180`) and
    # the five-argument one adds column headings nothing in the population uses.
    # ~~`GenericDialog.addCheckboxGroup`~~ left this table with
    # [#378](https://github.com/aseeber/PyFiji/issues/378), and so did
    # ~~`GenericDialog.enableYesNoCancel`~~ below — **the first two sites here retired because
    # the mechanism landed** rather than because a name was re-scoped. `ij.plugin.ScaleBar`'s
    # own dialog is a 3x2 checkbox grid and a `Remove Scale Bar` button, so building that row
    # built both widgets; `command_survey.MECHANISM_NAMES` dropped the names, and a site with
    # no name is an orphan this tool fails on in the direction it is usually read backwards.
    # The four rows that named them now name `GridBagLayout's column-growth pass`, whose site
    # is already here.
    # `Plugins > Shortcuts > Add Shortcut... ` and `Add Shortcut by Name... `,
    # [#306](https://github.com/aseeber/PyFiji/issues/306). **The one entry whose site is a
    # method PyFiji has transcribed in full**, and `a floating paste selection` was the
    # precedent for that being allowed: the mechanism is what the transcription cannot
    # produce, not a line it has not got. **Both halves of that sentence have since
    # expired and the second was never true.** #515 re-keyed this entry off `installPlugin`
    # onto `updateImageJMenus`, which the port does *not* have; and
    # [#527](https://github.com/aseeber/PyFiji/issues/527) derived the set this entry
    # claimed to be alone in — eight sites across seven other mechanisms answer
    # `claim_audit.transcribes` true today, and nine did before it retired
    # `Roi.endPaste`'s. *The one entry* was a hand count that nothing re-read between #306
    # and #527. The paragraph is kept because the argument under it is sound and is the one
    # a future entry would have to make again; the arithmetic in it is not.
    # `menus.install_plugin` writes the `MenuItem`, the
    # `pluginsTable` entry and the accelerator code exactly as `Menus.java:1504-1522` does;
    # `ui/main_window` read the tree before any of it and never reads it again. So this is
    # the site the walk can see, and the mechanism is named for the effect.
    #
    # `installPlugin` alone, and not `Menus.addPlugInItem` beside it: the second is how the
    # bar is *built*, reached by every row there is at startup, and seeding on it would
    # report a mechanism reached by the whole population.
    # **A second door was added by [#315](https://github.com/aseeber/PyFiji/issues/315), and
    # the walk is what found it.** `Help > Refresh Menus` waits on this mechanism and reaches
    # `installPlugin` from nowhere: `ImageJ_Updater.updateMenus` calls `Menus.update
    # ImageJMenus` (`:186`, `:189`), which rebuilds the *whole* bar through `addMenuBar` and
    # never adds a row to a built one. `--check`'s `second-reading` clause reported the
    # disagreement in as many words -- *"1 row(s) the port says are waiting on a mechanism,
    # which the `sealed` walk rules out"* -- which is the pair working in the direction it was
    # built for: a refusal sentence naming a mechanism its row cannot reach is a claim nothing
    # else grades.
    #
    # `updateImageJMenus` and not `addMenuBar`, which is the same distinction the paragraph
    # below draws against `addPlugInItem`: `addMenuBar` is how the bar is built and every row
    # there is reaches it at startup, while `updateImageJMenus` is how it is **re**built and
    # `grep -rn updateImageJMenus ij/` answers with one declaration and three calls in two
    # classes -- `ImageJ_Updater`'s two arms and `PluginInstaller.java:97`. That second caller
    # is `Plugins > Install...`, which is still `NotBuilt` and belongs to
    # [#339](https://github.com/aseeber/PyFiji/issues/339), so this site is narrow today and is
    # expected to answer a second row the day that ticket is taken.
    #
    # **[#515](https://github.com/aseeber/PyFiji/issues/515) built the first door and the
    # entry kept the second**, which is why this set is now one member rather than two.
    # `ui/main_window` became the tree's peer, so `Menus.installPlugin`'s `menu.add(item)`
    # draws a row that binds its key and reaches `Executer`, and the two rows seeded on it
    # run. `updateImageJMenus` is untouched by that — it builds a *different* `MenuBar`, and
    # `menus.showing` asks object identity, so the rebuild is model-only by construction —
    # so the name went with the rows that left and this set re-keys onto the half that
    # stayed. The two rows under it are `Help > Refresh Menus` and, as the paragraph above
    # predicted in as many words, `Plugins > Install...`: *"this site is narrow today and is
    # expected to answer a second row the day that ticket is taken"*. #339 took it, #482 and
    # #500 moved its refusal statement twice without moving the mechanism, and the second
    # row arrived here exactly where the comment said it would.
    #
    # **[#529](https://github.com/aseeber/PyFiji/issues/529) retired that entry one ticket
    # after #515 created it**, and the two rows under it went two ways: `Help > Refresh Menus`
    # runs and `Plugins > Install... ` re-files onto the entry below. So the key is replaced
    # rather than deleted, which is the **second swap** this asset has recorded (#527's `Edit >
    # Paste` was the first) and the first in which the two keys name different *kinds* of
    # thing: `updateImageJMenus` was a method, and what replaces it is a ruling.
    #
    # The retired site is worth one sentence on the way out, because its comment above
    # predicted the wrong half of its own future. It said the site *"is narrow today and is
    # expected to answer a second row the day [#339] is taken"*, and that came true; what it
    # did not say is that the second row would still be here when the first one left. A site
    # set records which rows a mechanism gates and has no term for whether they are gated by
    # the same absence -- #519 found the same shape from the other end, and this is it in a
    # two-member set.
    #
    # `Plugins > Install... `, same ticket. **The site is the read and not the write**:
    # `PluginInstaller.install` asks `Menus.getPlugInsPath()` at `:64`, `:73` and `:86`, and
    # that is the statement all three arms of its destination fork stop at. Siting it on
    # `savePlugin` instead would name the line the ruling is *about* rather than the line a
    # click reaches first, which is the mis-siting #339 found in this table's own prose and
    # fixed by driving the row.
    #
    # **The second entry here whose mechanism is not a thing the port could build**, after
    # `the JVM's own property table`, and the first whose absence is a decision nobody has
    # taken. The walk can still answer the only question it is asked -- does a row reach this
    # statement -- because the statement is ij1's and is right there in `install`.
    # Retired in Batch 22 (`B22-1`): `"a plugins directory PyFiji may write into"` (`Install... `,
    # `ij.Menus.getPlugInsPath`, `Menus.java:1329`) now runs via `PluginInstaller.install`.
    # `Help > Examples > Open as Panel`, [#631](https://github.com/aseeber/PyFiji/issues/631),
    # and it is the **widest** site set this table has — the exact opposite of the entry below
    # it, which `NARROW` is for. `Prefs.set(String,String)` is ij1's one door into the dotted
    # preference namespace and something like half the classes with a dialog walk through it,
    # so `class` and `method` will read in the hundreds where every other entry reads in the
    # ones. That is the honest siting all the same: the row stops at `:189`, the statement is
    # `Prefs.set`, and this table's rule is to site a mechanism where the row reaches it.
    #
    # What the width costs is the second-reading clause's usefulness here and nothing else: a
    # wide site set cannot rule a row *out*, so for this name the walk says little, and the
    # thing that says a great deal is the cell — `prefs=` and nothing else, measured.
    #
    # ~~`"a preference write"`~~ — **gone with [#649](https://github.com/aseeber/PyFiji/issues/649)**,
    # and the departure is this table's sharpest statement about its own blind spot. The
    # entry retired with its one site **already built**: `prefs.set` has been in the port
    # since #30 and `prefs.set_string` — the `(String,String)` overload this line actually
    # cites — was one function. #628's entry left with one built site among unbuilt ones and
    # #642's left with every site built by the landing that retired it; this one left with
    # its site built **before the ticket started**, which no column here can show, because a
    # `(class, method)` pair records where a row reaches a mechanism and never whether the
    # thing in the way was code at all. What was in the way was ADR 0011.
    #
    # It was also the **widest** set this table has held, and the width was correct and
    # useless in the same direction the comment above predicted: `Prefs.set` is read by half
    # of ij1, the walk said nothing, and the cell said everything. It was never in `NARROW`
    # — it is that tuple's opposite — so it left `broad` instead, where `discrimination`
    # reads `max - min` over the members: a mechanism at the top of that range leaving is
    # the one departure that can move the spread without any edge moving, which is #305's
    # finding about `ImageJ.quit` arriving from the other end.
    # ~~`"Menus.uninstallPlugin"`~~ — **gone with
    # [#655](https://github.com/aseeber/PyFiji/issues/655)**, which transcribed the method.
    # Its one site was `("ij.Menus", "uninstallPlugin")`, reached from one caller in the
    # tree — `Hotkeys.removeHotkey` (`:117`) — and it was the narrowest set this table has
    # held, which is why `NARROW` below was seeded on it.
    #
    # **It is the second consecutive departure whose blocker this table could not show, and
    # the first where the site was both unbuilt and not the obstacle.** The entry above
    # retired with its one site built before its ticket started, and said that a
    # `(class, method)` pair never records whether the thing in the way was code. This one
    # is the sharper case: `menus.uninstall_plugin` genuinely did not exist, so the site was
    # honest, and it still was not what the row was waiting for — the sentence that refused
    # named ADR 0007 §7 and the method is fifteen lines of Java that
    # [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 unblocked. A site set that
    # is *correct* and a site set that *explains* are different things, and this table only
    # ever claimed the first.
    #
    # Six rows leave `mechanism-reach.tsv` with it, which is the second pure subtraction of
    # this asset's history after #352's; the surviving entries' `sealed` readings move
    # wherever the landing made a method complete, and that is not a property of this
    # departure but of the same commit's transcriptions.
    # **`ij.process.FHT` HAD A SITE SET HERE FROM #324 UNTIL
    # [#352](https://github.com/aseeber/PyFiji/issues/352) PAID THE MECHANISM.** It was the
    # constructor, both transforms and `getPowerSpectrum` — the last one deliberately, because
    # a walk seeded on the constructor alone would read `Redisplay Power Spectrum`, whose only
    # use of the class is `fht.getPowerSpectrum()` off a property somebody else wrote
    # (`FFT.java:454`), as reaching nothing. Retired with the name, which is the rule the
    # `vocabulary` clause below enforces in both directions: a site set for a mechanism
    # `MECHANISM_NAMES` no longer declares is a reading nothing can be graded against.
    #
    # It is the **first** entry here retired for being *paid* rather than renamed, and the
    # re-derivation it forced is the first *subtraction* this asset has recorded: six rows
    # out, none changed, 35 mechanisms down to 34. #406's reading is why that is the whole
    # delta — the walk is over `build/ij1src/` and a Python module landing cannot move a
    # single edge of it — so the six rows left because their key did, and for no other reason.
    # `Process > FFT > FFT Options...`, same ticket. **The one entry whose mechanism has no
    # node in ij1's class graph at all**, because the absence is `java.awt.GridBagLayout`'s
    # column-growth pass and AWT is not ij1. So this site is a *substitute* and the tool that
    # declares the name says so at length: `GenericDialog.addCheckbox` is reached by every
    # dialog with a checkbox and blocks only the ones with no labelled field beside it, since
    # a label/field pair is the only thing that gives a `GridBagLayout` column a width.
    #
    # #290 rejected exactly this trade -- `ij.gui.ImageCanvas.mousePressed` as a stand-in for
    # a package-private canvas -- and left the second gap in prose. That was available there
    # because the row named a *second* mechanism with a real site; here there is none, and a
    # `MENU_GAPS` sentence naming nothing this table declares fails
    # `command_survey --check`. So the choice was a site that over-reports or a row left
    # `NotBuilt` with its reading unwritten, and the over-report is the honest half of it.
    #
    # `addCheckbox` and not `addMessage`: both are `gridwidth = 2` and either one alone is
    # enough to raise, and the checkbox is the narrower of the two -- a message-only dialog
    # is `IJ.showMessage`'s shape and is already priced under `a modal message box`, whose
    # `MultiLineLabel` gap `tests/test_plugin_filter_runner.py:986-994` reaches first.
    # ~~`"GridBagLayout's column-growth pass"`~~ left this table with
    # [#502](https://github.com/aseeber/PyFiji/issues/502), and it is the **second**
    # subtraction here and the first for a reason that is not *the mechanism landed*:
    # `command_survey.MECHANISM_NAMES` retired the name because no live refusal names it any
    # more, which that table's own comment block argues at length. The entry that leaves is
    # the one this file apologised hardest for -- the substitute site, `addCheckbox`, chosen
    # because `java.awt.GridBagLayout` has no node in ij1's class graph at all -- so the
    # apology goes with it, and the name that arrives in the same commit
    # (`Toolbar.repaintTool`, below) is a real ij1 method with a real body. The
    # re-derivation is six rows out and six rows in, 43 mechanisms both sides.
    # ~~`"Toolbar.repaintTool": frozenset({("ij.gui.Toolbar", "repaintTool")})`~~ left this
    # table with [#539](https://github.com/aseeber/PyFiji/issues/539), the **fourth**
    # subtraction here and the *first* of the four for the ordinary reason -- the mechanism
    # landed and the row runs. The three before it all left because no live refusal named
    # them any more, which is why this one needs no paragraph defending its site: it had the
    # good site, `Toolbar.java:1069` with a real body, and the site is what a reader went and
    # built. The three before it are the table's recurring apology and this is the table
    # working.
    #
    # **It arrived and left on the two ends of the same argument.** It was written in as the
    # growth pass's replacement, in the comment above, on the grounds that *the site is the
    # mechanism rather than a stand-in for it* -- and that held: the row did stop at `:50-51`.
    # What the entry could not say is how big `repaintTool` is, and the answer is three
    # `("C", ROI_COLOR)` tuples becoming `("C", "ROI")` plus a rectangle crossing the
    # `ij1/`-to-`ui/` seam. A reach table ranks *where* a name is reachable from and has no
    # column for what paying it costs; #510's `ij.io.FileOpener` moved a name upward for the
    # same blind spot read the other way round.
    # ~~`"ij.gui.MultiLineLabel"`~~ left this table with
    # [#507](https://github.com/aseeber/PyFiji/issues/507), the **third** subtraction here and
    # the second for the entry above's reason rather than for *the mechanism landed*:
    # `command_survey.MECHANISM_NAMES` retired the name because no live refusal names it any
    # more. Its site was `("ij.gui.MultiLineLabel", "<init>")` and it was, in that table's own
    # words, the growth pass's opposite -- a real ij1 class with a real constructor where the
    # entry above had to borrow `addCheckbox`. So the two retirements are also the two ends of
    # this file's one recurring apology, and **the good site and the bad one turned out to be
    # equally wrong about which arm the row took**, which is the thing worth keeping: a site
    # set answers *where in ij1 is this*, and neither #290's rule nor a perfect node can
    # answer *does any measured arm go there*.
    #
    # Three names arrive in its place, one per re-filed label, and all three are real ij1
    # methods -- no substitute, no apology.
    #
    # **`AVI_Reader's RIFF demuxer` was the first site set this table ever restored and it is
    # now retired for the second and last time.** #500 wrote
    # `("ij.plugin.AVI_Reader", "openAndReadHeader")` in and took it out inside one ticket;
    # #507 put it back; [#637](https://github.com/aseeber/PyFiji/issues/637) built the method
    # and `File > Import > AVI...` runs, so the entry leaves by landing.
    #
    # **THE GRAPH READING WAS RIGHT ALL THREE TIMES AND IT NEVER SAW THE THING THAT MATTERED.**
    # `name = 2 / 422` made this the narrowest entry in the table and the reading behind that
    # number -- *almost nothing in ij1 calls `openAndReadHeader`* -- is true and was true at
    # every one of the three declarations. What a `(class, method)` site set cannot say is
    # which **arm** of the method a click takes, and for this row the committed cell took the
    # one that throws three lines in. So the narrowest site in 422 and the cheapest arm in the
    # file were the same method, and nothing derivable from the call graph distinguishes them.
    # **`IJ.saveAs` was here for one ticket and is gone**, written in by #507 for `File > Save`
    # and retired by landing at [#517](https://github.com/aseeber/PyFiji/issues/517). Its two
    # nodes were `("ij.IJ", "saveAs")` (`IJ.java:2078`) and `("ij.IJ", "saveAsTiff")`
    # (`:2155`), and the second was named because `FileSaver.java:63` enters the first and the
    # arm it takes is a tail call to the second — a one-node set keyed on the dispatcher would
    # have been `ij.IJ.getDirectory`'s mistake above exactly: *one node, sixteen answers*.
    #
    # **That two-node shape is what the landing honoured.** The entry's own comment in
    # `command_survey.MECHANISM_NAMES` had argued that transcribing only the arm the row takes
    # would name a dispatcher after a single outcome, so #517 built all sixteen arms and the
    # re-entry under them, and the name went because every label behind it runs rather than
    # because one did. `name` was 416/422 — the widest this asset has recorded — which is what
    # a dispatcher's site over-reports, and the comment at `NARROW_REACH` says why that number
    # was never evidence about the cost.
    # **`ResultsTable.saveAs` was here for one ticket and is gone**, retired by
    # [#516](https://github.com/aseeber/PyFiji/issues/516). Its site was
    # `("ij.measure.ResultsTable", "saveAs")` (`ResultsTable.java:1360`), and its comment here
    # said the quiet part: it was *"the only entry for which"* the port already reached the
    # sited method, and *"whoever reads this row's columns should expect them to say nothing
    # useful"*. That is this asset describing an entry that should not have been in it -- a
    # mechanism whose site the port calls on every run of the row is not an absence at all --
    # and it survived a ticket only because the eleven bytes were read as a disagreement.
    # They were the sweep's own `Edit > Options > Input/Output...` row, 232 rows upstream,
    # leaving `Prefs.dontSaveHeaders` set behind it.
    # `File > Page Setup...`, [#308](https://github.com/aseeber/PyFiji/issues/308). **Both
    # overloads are one site**, for `IJ.selectWindow`'s reason — the walk is keyed on the
    # method name, and the no-argument form at `GenericDialog.java:1121-1123` is a call to the
    # two-argument one. `Printer.java:48` calls the second.
    #
    # A narrow site by construction rather than by choice: `enableYesNoCancel(String,String)`
    # has seven call sites in five files outside `GenericDialog` itself, and only one of them
    # is in the population. That is `Menus.uninstallPlugin`'s shape, and the reason it is
    # worth stating is the opposite of the entry below — this mechanism's absence is a widget
    # a `GenericDialog` either has or has not got, so a walk that finds the call has found the
    # gap.
    # `File > Print...`, same ticket. **The second entry whose mechanism has no node in ij1's
    # class graph**, after the growth pass above, and the substitute is a different shape:
    # there the site is a *call* that over-reports, here it is the ij1 method whose own body
    # is the subsystem. `ij/plugin/filter/Printer.java` is the only file in the pinned tree
    # that names `java.awt.print` at all, so the class graph's node for `Printer.print` is as
    # close to `PrinterJob` as any walk of ij1 can get.
    #
    # **It over-reports in the other direction from the growth pass and that is worth having
    # said.** `addCheckbox` is reached by rows the mechanism does not block; `Printer.print`
    # is reached by both of this class's rows and by nothing else — `Page Setup...` gets there
    # through `:63-66`'s `Print` button, which is a real edge and an arm the reference never
    # took. So the walk reads two rows where one refuses on it, and the row it adds is the one
    # whose *other* button is this row. `a menu bar that gains a row after the build` is the
    # precedent for a site reached without being the whole mechanism.
    #
    # The walk is keyed on the method name, so `print(ImagePlus)` at `:69` and the `Printable`
    # callback `print(Graphics,PageFormat,int)` at `:83` are one site. That is correct here
    # for once rather than a concession: the callback is what the job calls back, so a row
    # that reaches either has reached the print subsystem.
    # Retired in Batch 22 (`B22-2`): `"java.awt.print.PrinterJob"` (`Print...`,
    # `ij.plugin.filter.Printer.print`, `Printer.java:69,83`) now runs via `ui/printer_qt.py`.
    # ~~`GenericDialog.addToSameRow`~~ stood here from
    # [#314](https://github.com/aseeber/PyFiji/issues/314) to
    # [#525](https://github.com/aseeber/PyFiji/issues/525), a one-member node on
    # `("ij.gui.GenericDialog", "addToSameRow")`. It left with its
    # `command_survey.MECHANISM_NAMES` entry in the same commit, which is what the
    # `vocabulary` clause below asks for in both directions.
    #
    # **Its own comment measured the thing that made it cheap to pay and read it the other
    # way.** It said the flag has *"ten call sites in the whole pinned tree outside
    # `GenericDialog` itself, over six files, and exactly one of them is in a class that
    # backs a row"* -- offered as evidence that the node was *narrow*, i.e. that a walk
    # finding this call had found a dialog that really wants the flag. True, and the same
    # ten calls are the reason the mechanism was never a peer: every one of them is a call
    # **into `ij.gui.GenericDialog`**, so the whole of what any of those six files needs is
    # inside the one class this port had already transcribed. A site set records where a
    # gap is; it cannot say whether the gap is a measurement or an arithmetic, and that is
    # the question #525 found this entry had never been asked.
    #
    # `Analyze > Calibrate...`, [#301](https://github.com/aseeber/PyFiji/issues/301). A real
    # ij1 method, like `addToSameRow` was and unlike the growth pass it sits near in
    # `command_survey.MECHANISM_NAMES`.
    #
    # ~~**Narrow, and narrower than `addToSameRow` was**: `grep -rn addTextAreas ij/` answers
    # with the declaration at `GenericDialog.java:828`, `getNextText`'s two reads, and
    # **three** call sites — `Calibrator.java:98`, `Editor`'s macro-options dialog and
    # `ij.plugin.frame.Fitter`. One of the three is in a class that backs a menu row, which
    # is this one.~~ — the node left with its `MECHANISM_NAMES` entry in
    # [#562](https://github.com/aseeber/PyFiji/issues/562), and **the grep above was wrong
    # by one in the direction that matters**: `BatchProcessor.java:134` is a fourth call
    # site and is in a class that backs **two** rows, so *one of the three is in a class
    # that backs a menu row* was three of four across three classes backing four rows. The
    # miscount is #301's and survived eight tickets of re-reading because the sentence
    # counted *call sites* and the queue counted *labels* — the two were asserted against
    # each other nowhere.
    #
    # Its last six readings, for the record this asset exists to keep:
    # `name` 322/100, `class` 422/0, `method` 422/0, `guarded` 421/1, `partial` 397/25,
    # `sealed` 329/93 of 422 — the widest `sealed` of any entry except
    # `GenericDialog.addPanel`'s, which is the sibling it was retired nine tickets after.
    # `Analyze > Distribution...`, [#301](https://github.com/aseeber/PyFiji/issues/301), and
    # **the site is the constructor because the mechanism is the class**. Every other entry
    # here names a method a row calls; this one names the only thing any caller does with
    # `ij.gui.HistogramWindow` — `new HistogramWindow(...)` at `Distribution.java:117`,
    # `Histogram.java`'s two, and `ContrastAdjuster`'s one. A `<init>` node, which is
    # `ij.io.SaveDialog`'s and `a modal message box`'s shape and for the same reason: the
    # window *is* the work.
    #
    # `command_survey.MECHANISM_NAMES` says why the narrower thing was not named: everything
    # `Distribution` computes below `:107` is one of this constructor's three arguments, so
    # there is no method on the path that is absent by itself.
    #
    # ~~`ij.gui.HistogramWindow`~~ LEFT WITH
    # [#598](https://github.com/aseeber/PyFiji/issues/598), WHICH BUILT THE CONSTRUCTOR ITS
    # SITE NAMED. Its site was
    #
    #     ("ij.gui.HistogramWindow", "<init>"),                 # Distribution.java:117
    #
    # and the four paragraphs above are its own. **The `<init>` seed is the thing to keep**,
    # because it was right for a reason that only became visible when the entry was paid:
    # a `<init>` node collapses *seven* constructors into one, and the two with callers are
    # the two this mechanism's two labels took — `Analyze > Histogram` left at #569 through
    # `:57-72` and `Analyze > Distribution...` leaves here through `:103-107`. A seed on a
    # named method would have been one of those two and would have gone stale when the other
    # row paid; the class-level seed stayed correct across twenty-nine tickets and two
    # different doors.
    #
    # **And it is the entry whose remainder the walk could not have priced.** The sentence
    # the second door carried said the drawing behind it *"differs in three statements"*;
    # #598 measured seven sites across five methods, three of which move pixels. A call
    # graph answers *can this row reach that site* and nothing about how wide the site is —
    # #570's reading, and this is the first retirement where the width was not merely
    # unstated but wrong.
    #
    # **`"java.awt.Robot"` was an entry here from
    # [#380](https://github.com/aseeber/PyFiji/issues/380) to
    # [#599](https://github.com/aseeber/PyFiji/issues/599)**, and it retires with its
    # `command_survey.MECHANISM_NAMES` entry on the commit that built all three of its rows:
    #
    #     "java.awt.Robot": frozenset({
    #         ("ij.plugin.ScreenGrabber", "captureScreen"),     # ScreenGrabber.java:48
    #         ("ij.plugin.ScreenGrabber", "captureImage"),      # ScreenGrabber.java:78
    #     }),
    #
    # It was the third site set here whose mechanism is not an ij1 class, after the growth pass
    # and `java.awt.print.PrinterJob`, and it was resolved the way `PrinterJob` is: the sites
    # are the ij1 methods whose bodies *are* the subsystem, because `java.awt` has no node in
    # the pinned tree (#290's failure mode for a name a walk cannot find).
    #
    # **The two-method seed is what is worth keeping, and it is the mirror of
    # `ij.gui.HistogramWindow`'s `<init>` seed two paragraphs up.** That one collapsed seven
    # constructors into one node and stayed correct across two tickets twenty-nine apart; this
    # one deliberately did *not* collapse, because `run`'s three arms send `""` and `delay` to
    # `captureScreen` and `image` to `captureImage` (`ScreenGrabber.java:16-21`), and a single
    # seed would have left one of the three rows unreached by a walk asked whether the
    # mechanism was hit. Both seeds were chosen for the same question — *which node does every
    # row that needs this pass through* — and the answers went opposite ways on two classes one
    # directory apart. The seed is a reading of the **fork**, not of the class.
    #
    # It paid out **three of three**, the first entry in this table to free its whole group on
    # one ticket from a group larger than two.
    # `Help > About ImageJ...`, [#315](https://github.com/aseeber/PyFiji/issues/315).
    # **Both methods, and the second is the first's only caller** -- `updateBounds` is where the
    # measurement is asked for and `stringWidth` is where it is taken, and neither is reachable
    # from outside `ij.gui.TextRoi`, since both are package-private or private. So this is the
    # first site set whose two nodes are one call apart inside one class, where
    # `ImagePlus.flatten`'s two are siblings and `ScreenGrabber`'s two are alternatives.
    #
    # `stringWidth` alone would have been the tighter reading and is wrong for the walk's
    # purpose: a row reaches the mechanism by constructing a `TextRoi` at all, and every such
    # row lands in `updateBounds` through `init` (`TextRoi.java:112`) whether or not it ever
    # names the measuring method. Seeding on the measurement and not on its caller would read
    # every overlay-building row as reaching nothing.
    #
    # Not seeded on `<init>`, which is this table's usual instinct and is wrong here for
    # `ij.gui.RoiProperties`' reason in reverse: the constructors decide nothing, `init` is a
    # field copy and a `setAntiAlias`, and the number that decides the box is taken two calls
    # below. Whether this lands in `NARROW` below is the calibration's to say.
    # **`"an unmeasured Java2D advance"` was an entry here from
    # [#315](https://github.com/aseeber/PyFiji/issues/315) to
    # [#589](https://github.com/aseeber/PyFiji/issues/589)**, and it retires with its
    # `command_survey.MECHANISM_NAMES` entry on the commit that measured size 45:
    #
    #     "an unmeasured Java2D advance": frozenset({
    #         ("ij.gui.TextRoi", "updateBounds"),               # TextRoi.java:489
    #         ("ij.gui.TextRoi", "stringWidth"),                # TextRoi.java:544
    #     }),
    #
    # **It is the one entry this table lost to an instrument run rather than to a build**,
    # and the pair of methods is why it was worth seeding at all: the comment above argued
    # that seeding on `stringWidth` alone would read every overlay-building row as reaching
    # nothing, and `updateBounds` is what carried the reach. Both are still absent from no
    # module — `ij1/text_roi.update_bounds` runs and always did — so what left is not a
    # transcription but a **row of a table**, which is the only kind of absence this
    # vocabulary has ever named that no class-graph walk could have found.
    # **`"ij.gui.ShapeRoi"` was an entry here from
    # [#367](https://github.com/aseeber/PyFiji/issues/367) to
    # [#548](https://github.com/aseeber/PyFiji/issues/548)**, and it retires with its
    # `command_survey.MECHANISM_NAMES` entry on the commit that built the class:
    #
    #     "ij.gui.ShapeRoi": frozenset({
    #         ("ij.gui.ShapeRoi", "<init>"),                    # ShapeRoi.java:91,100
    #     }),
    #
    # Its own comment is worth keeping for what the retirement did to it. It said the site set
    # names *both* constructors, because `ShapeRoi(Shape)` and `ShapeRoi(Roi)` are the two
    # doors ij1's own tree uses and `ij.plugin.Duplicator.cropRoi:684-687` reaches the second,
    # so *"a site set that saw only the `Shape` door would rule that arm out and say this
    # mechanism gates one row where it gates the arm too"*. **The `<init>` key could not tell
    # the two apart and that is exactly why the entry retires with one of them unbuilt**:
    # `ij1/shape_roi.new` is the `Shape` overload, `roiToShape` and the `Roi` overload are
    # still named absences, and `ij1/duplicator.py:706` still refuses `cropRoi`'s edge clip.
    # A reach table keyed on `(class, method)` has no column for an overload, and here that
    # coarseness and the retirement rule point opposite ways: the walk cannot see that half
    # the node is still missing, and the queue is right anyway, because **no label was on the
    # half that is missing**. The site set is retired by `MECHANISM_NAMES`' rule and not by
    # its own, which is the vocabulary clause doing what it is for.
    # **`"CompositeImage.getActiveChannels"` was written here by
    # [#535](https://github.com/aseeber/PyFiji/issues/535) and removed before it landed**,
    # with its `command_survey.MECHANISM_NAMES` entry and for that entry's reason: the
    # absence is an arm of a row that **runs**, so no label names it, and `check`'s
    # `vocabulary` clause binds this table to that one in both directions. A site set for a
    # mechanism with no mechanism entry is the orphan half of that clause.
    #
    # The site it would have had was a good one -- `("ij.CompositeImage",
    # "getActiveChannels")`, declared at `CompositeImage.java:513-515`, an ij1 node with a
    # real body needing none of the apologies `java.awt.print.PrinterJob` carries -- which is
    # the thing worth recording. **A site can satisfy #290's rule and still not be owed one**,
    # because #290 asks whether a declared name has somewhere in ij1 to point at and never
    # whether the name should have been declared. That is the second time this file has found
    # the quality of a node to be independent of whether the entry belonged (the
    # `MultiLineLabel` retirement above is the first, from the other direction: a perfect node
    # on an entry that was wrong about which arm the row took).
}

#: The mechanisms the **graph itself** pins to a single row, so that no boundary and no
#: completion can move them. Derived below from the calibration —
#: `guarded` ruling out all but one of `of_rows` — and pinned here so that a second one is a
#: finding rather than a silent exemption. Both directions are checked, which is `SITES`' own
#: rule and `NO_FAITHFUL_FORM`'s.
#:
#: **`ImageJ.quit` is the first, and it arrived with
#: [#305](https://github.com/aseeber/PyFiji/issues/305).** `ij.ImageJ.quit` has one caller in
#: the whole of the population's reach — `Commands.run`'s `quit` arm, which is `File ▸ Quit`
#: itself — so `guarded` rules out 421 of 422 and `partial` rules out the same 421. That is
#: not this walk being complete; it is a mechanism with nothing to be blind about.
#:
#: Two of this tool's inequalities assumed no such mechanism existed and both fired on the
#: commit that added it, which is the reading worth keeping: **`max - min` over a set of
#: mechanisms measures the narrowest member, not the boundary.** The `partial > guarded`
#: clause is repaired by making the claim *sharper* for a narrow mechanism rather than
#: skipping it — `partial == guarded` exactly, asserted — and the `discrimination` clause by
#: taking the spread over the broad ones and saying so in the finding.
#:
#: **[#306](https://github.com/aseeber/PyFiji/issues/306) added the second and third, and they
#: arrived for a different reason from the first.** `ImageJ.quit` is narrow because one row
#: calls it; `Menus.installPlugin` and `Menus.uninstallPlugin` are narrow because the two rows
#: that call them are the *only* rows in ij1 that can — `Plugins ▸ Shortcuts`' own two, since
#: nothing else in the tree adds or removes a menu row at run time. So a third of this tuple is
#: now a submenu rather than a command, and the reading holds: a mechanism whose ij1 callers
#: are countable on one hand is a mechanism this walk has nothing to be blind about.
#: **[#315](https://github.com/aseeber/PyFiji/issues/315) took one back out, and it is the
#: first member this set has ever lost.** `a menu bar that gains a row after the build` stood
#: here on #306's argument above — *"the two rows that call them are the only rows in ij1 that
#: can … nothing else in the tree adds or removes a menu row at run time"* — and that sentence
#: was true of `Menus.installPlugin` and false of the mechanism. `Help ▸ Refresh Menus` also
#: changes the bar at run time, by rebuilding it whole through `Menus.updateImageJMenus`, and
#: so does `Plugins ▸ Install...` at `PluginInstaller.java:97`. Adding the second door to
#: `SITES` is what widened the reach past one row, and the pin fired in the direction it exists
#: to fire in: the calibration stopped deriving the membership on the same run that the
#: `second-reading` clause stopped reporting a row waiting on a mechanism it could not reach.
#:
#: So the removal is not a loosening. It is the tuple recording that a mechanism named for an
#: *effect* had been calibrated against one of the two ij1 methods that produce it, and that
#: the narrowness belonged to the site rather than to the name.
#: **~~`"ImageJ.quit"`~~ left with [#630](https://github.com/aseeber/PyFiji/issues/630), and
#: it is the third member this set has lost and the first to leave by being *paid*.** The two
#: before it went because the narrowness turned out to belong to the site rather than to the
#: name — #445's and #315's shared sentence — and this one goes with the reading unchanged:
#: `grep -rn "\.quit()" ij/` still answers two lines, `Commands.java:45` and
#: `ImageJApplet.java:40`, and only one of them is a row.
#:
#: What it leaves behind is the reason this tuple exists at all. `commands-lifecycle.md` §5 is
#: the account: adding this mechanism turned two of `--check`'s inequalities red without a
#: single edge in ij1's graph moving, because **a spread taken as `max - min` measures its
#: narrowest member**, and `ImageJ.quit` was the narrowest thing this file had ever held at
#: 1 of 422. So the first member is the one the set was invented for, and it is now gone with
#: the generalisation it produced still standing — *a summary statistic over a vocabulary is a
#: claim about the vocabulary's homogeneity, and it goes wrong on the first heterogeneous
#: member rather than degrading.* **Measured on the run this lands, the narrowest reading in
#: the table does not move at all** — `Menus.uninstallPlugin` reads `guarded` at 1 of 422 as
#: well — so the member the exemption was invented for leaves and the exemption is exactly as
#: necessary as it was. A set whose first member's departure changes nothing is a set that
#: stopped being about that member, which is what the second arrival already meant and what
#: nobody had had occasion to check.
NARROW = (
          # ~~`"Menus.uninstallPlugin"`~~ — **retired by
          # [#655](https://github.com/aseeber/PyFiji/issues/655)**, the fifth exit again
          # (the mechanism was built, so the name left `SITES` and the membership went with
          # it) and the **seventh departure**, leaving this tuple with one member for the
          # first time in its history.
          #
          # **What it takes with it is the paragraph above's evidence.** #630's entry closed
          # on *"measured on the run this lands, the narrowest reading in the table does not
          # move at all — `Menus.uninstallPlugin` reads `guarded` at 1 of 422 as well — so
          # the member the exemption was invented for leaves and the exemption is exactly as
          # necessary as it was"*. That was true and it was true **because of this member**:
          # it was the thing tying the minimum. With it gone the tie is gone too, so the
          # spread this tuple exempts is a different number on the run #655 lands and
          # `tests/test_text_window.py`'s per-entry pin is where that is read. A reading
          # that is stable only while two members agree is a reading about the agreement.
          #
          # It was also the second of the three members whose narrowness was a *grep* rather
          # than a reading (`drawColorBar`'s and `HistogramWindow`'s are the others), and
          # that grep never stopped being right: `Hotkeys.java:117` is still the one call
          # site in the tree. Six of the seven departures and this one makes it seven —
          # not one was decided by a count of callers.
          # [#308](https://github.com/aseeber/PyFiji/issues/308)'s, and the fourth. Its site is
          # `ij.plugin.filter.Printer.print`, whose only callers in the tree are that class's
          # own two arms — so `guarded` rules out 420 of 422 and the two rows it leaves are
          # `Print...`, which refuses on it, and `Page Setup...`, which reaches it through the
          # `Print` button at `Printer.java:63-66` on an arm the reference never took. Two arms
          # rather than one branch, which is what `NARROW_REACH`'s note anticipated; `partial`
          # and `sealed` still read 420, so the stronger `partial == guarded` claim holds.
          #
          # [#335](https://github.com/aseeber/PyFiji/issues/335)'s, and the fifth. Narrow by
          # measurement rather than by argument: `grep -rn drawColorBar ij/` answers with
          # exactly two lines, the declaration at `LookUpTable.java:82` and the single call at
          # `LutViewer.java:112`. **One call site in the whole tree**, which ties
          # `Menus.uninstallPlugin` (`Hotkeys.java:117`, and nothing else) and is one fewer
          # than `ImageJ.quit`'s two (`Commands.java:45` and `ImageJApplet.java:40`) — so this
          # is the second member here whose narrowness is a grep rather than a reading, and
          # not a new low. It arrives as a member rather than as a finding because the pin
          # fires in both directions, which is the guard working: the commit that adds a
          # narrow mechanism is the commit that has to say so.
          #
          # **[#445](https://github.com/aseeber/PyFiji/issues/445) took it back out, and it is
          # the second member this set has lost — to #315's argument, repeated.** That entry
          # said the removal *"is the tuple recording that a mechanism named for an effect had
          # been calibrated against one of the two ij1 methods that produce it, and that the
          # narrowness belonged to the site rather than to the name"*. The same sentence holds
          # here word for word, with two methods instead of one: `Image ▸ Stacks ▸ Label...`
          # reaches this rasteriser through `ImageProcessor.getStringWidth` and
          # `ImageProcessor.drawString`, neither of which `drawColorBar`'s grep could see —
          # and the grep was right about `drawColorBar` and wrong about the mechanism, exactly
          # as `Menus.installPlugin`'s was. `SITES`' own entry already predicted this row in as
          # many words: *"anything drawing a string into an image is equally stuck and reaches
          # no node here."*
          #
          # **The pin fired on the same run that `Tree._method_spans` stopped losing the
          # nodes**, which is worth separating from the removal: without that fix the walk had
          # no `ImageProcessor` text method at all and this membership would have survived by
          # blindness. A narrowness that depends on the walk's own gap is not a narrowness.
          # [#301](https://github.com/aseeber/PyFiji/issues/301)'s, and the sixth. **The first
          # member here that arrived as a finding on the commit that created the mechanism**,
          # which is what the paragraph two entries up said the pin was for: `ij.gui.Histogram
          # Window`'s site is its own constructor, ~~`new HistogramWindow(` has three callers in
          # the whole tree — `Distribution.java:117`, `Histogram.java` and
          # `ContrastAdjuster.java`~~ — and `guarded` rules out all but one of the 422, so the
          # calibration derived it into this set on the run that first declared it and the
          # pin fired in the direction it exists to fire in.
          #
          # **The struck clause was wrong in both halves and
          # [#598](https://github.com/aseeber/PyFiji/issues/598) measured it**:
          # `grep -rn "new HistogramWindow" ij/` over the pinned tree answers **two** lines,
          # `HistogramPlot.java:371` and `Distribution.java:117`. `Histogram.java` names the
          # class only to read `HistogramWindow.nBins`, and `ContrastAdjuster.java` does not
          # name it at all — `grep -rln HistogramWindow ij/` lists nine files and that is not
          # one of them. The *conclusion* the clause supported is unaffected, because two
          # callers is narrower than three; what it cost is a sentence repeated into
          # `ij1/histogram_window.py`'s docstring, where it stood until the row was built.
          #
          # It is the third member whose narrowness is a grep rather than a reading, after
          # `Graphics2D`'s one call site and `Menus.uninstallPlugin`'s — and unlike either, the
          # *mechanism* is broad in the obvious sense: a plot window is a whole class, and two
          # menu rows already want one. What is narrow is the **arm**, which is
          # `NARROW_REACH`'s own distinction: `Analyze ▸ Histogram` is a second row on the same
          # name and not yet transcribed, so the graph pins the mechanism to one row today and
          # this membership is the kind that should be expected to lapse.
          #
          # **It lapsed by being paid, which is not how that sentence expected it to go.**
          # ~~`"ij.gui.HistogramWindow"`~~ left this set with
          # [#598](https://github.com/aseeber/PyFiji/issues/598), together with its
          # `MECHANISM_NAMES` entry and its site. The prediction above — *the graph pins the
          # mechanism to one row today and this membership should be expected to lapse* —
          # was about `Analyze > Histogram` arriving as a second row on the same name, and
          # that did happen at [#369](https://github.com/aseeber/PyFiji/issues/369); the
          # membership survived it, because `guarded` still ruled out all but one of the 422
          # on the **arm** this set is about. So the prediction was right about the cause and
          # wrong about the consequence, and the distinction it was drawing — `NARROW_REACH`
          # bounds arms and not rows — is what kept the member in place through the event it
          # named.
          # Retired in Batch 22 (`B22-2`): `"java.awt.print.PrinterJob"` was the last member of
          # `NARROW`, leaving `NARROW` empty `()`. Neither remaining `MECHANISM_NAMES` entry
          # (`"an overlay's label properties"` and `"java.lang.ThreadGroup"`) has a small `of_rows`
          # bounded arm here.
          #
          # **`"java.awt.Robot"` was the seventh member, from
          # [#380](https://github.com/aseeber/PyFiji/issues/380) to
          # [#599](https://github.com/aseeber/PyFiji/issues/599)**, and it is the member that
          # made `NARROW_REACH` what it is: it reached **three** rows where every other member
          # reached one or two, and the constant was raised from 2 to 3 to admit it. The
          # argument for the raise is in `NARROW_REACH`'s own docstring and it stands —
          # `of_rows - guarded` is a row count standing in for an arm count, and ij1 decides
          # how many labels hang off an arm — so the constant is **left at 3** now the member
          # has gone.
          #
          # That is a deliberate choice and not an oversight. Lowering it to 2 would pass
          # today: no surviving member reaches three rows, and the pin below is against the
          # derived set in both directions, so the suite would stay green either way. What it
          # would cost is the one reading this constant exists to make — the next three-row
          # mechanism would be excluded by a threshold nobody re-argued, and the argument for
          # admitting one is already written above it. A bound that tracks the largest member
          # is a bound that measures the members rather than the property.
          # [#482](https://github.com/aseeber/PyFiji/issues/482)'s **eight**, and they are the
          # first arrivals here that say more about this tuple than about themselves.
          #
          # One ticket paid `ij.io.SaveDialog` — eighteen labels, the second-largest name the
          # queue had — and the ten `File ▸ Save As` rows that were behind it came out the
          # other side on nine names, eight of which reach exactly one row. So the largest
          # single movement in this table's history was also the largest addition this set has
          # had, and the two facts are one fact: **a broad mechanism is often a narrow one
          # wearing the name of the thing in front of it.** Eighteen rows looked like one wide
          # gap and were one chooser and nine private encoders.
          #
          # `ij.io.ImageWriter` is the exception and the control: two rows (`Raw Data...` and
          # `LUT...`, a header-less write and a 768-byte palette), so it stays broad, and it is
          # also the one of the nine whose `SITES` node is inside its own class rather than a
          # substitute. Narrowness and reachability turned out to travel together here, which
          # is not a rule and is worth one line in case it happens again.
          #
          # Each is narrow by the same grep `Menus.uninstallPlugin` and `drawColorBar` were:
          # `IJ.runPlugIn("ij.plugin.GifWriter"` and its five siblings have one call site each
          # in the whole tree, `new TextEncoder(` has one, and `saveAsZip`'s stream wrap has
          # nowhere else to be. Unlike `drawColorBar`'s, these greps are over a **string**
          # rather than a symbol — which is the same blindness that made the substitute nodes
          # necessary, read from the other side, and the reason to expect these memberships to
          # be durable: a string nothing else spells cannot gain a second caller by accident.
          #
          # **Eight fell to three at [#494](https://github.com/aseeber/PyFiji/issues/494)**, and
          # the durability sentence directly above is the one this corrects. It was right about
          # what it claimed — none of the five gained a second caller — and wrong about what it
          # implied, which is that these memberships would last. What removed them is the
          # opposite end: the *mechanism* was built and left `SITES` altogether, so
          # `ij.io.TextEncoder`, `ij.plugin.BMP_Writer`, `ij.plugin.FITS_Writer` and
          # `ij.plugin.PNM_Writer` are not narrow any more, they are absent. `NARROW` has now
          # lost members three ways: to a wider reading (#445's `Graphics2D`, #315's
          # `Menus.installPlugin`) and, here, to a landing. A tuple that only ever recorded
          # arrivals and wideners had no entry for the third.
          #
          # **`ij.io.ImageWriter`, the control two paragraphs up, left the same way and was
          # never here**, which is the neatest reading the pair gives: the one of the nine that
          # stayed broad is the one whose class PyFiji already held whole. Its two rows were
          # narrow about the *statements* in front of it and this tuple cannot see statements.
          #
          # **Three fell to two at [#517](https://github.com/aseeber/PyFiji/issues/517), and
          # this is `NARROW`'s fourth way of losing a member.** `ij.plugin.JpegWriter` and
          # `ij.plugin.PNG_Writer` did not become wide and were not built: their labels
          # re-filed onto `ImagePlus.flatten`, so the names left `SITES` and these two left
          # with them. The paragraph above added *a landing* to *a wider reading*; a re-filing
          # is the third exit and the second that removes a member while the row behind it
          # still refuses.
          #
          # **The durability sentence two paragraphs up survives this one intact and is now
          # worth re-reading.** It predicted that a membership resting on a grep over a
          # *string nothing else spells* would not be lost to a second caller, and it was
          # right a second time: `IJ.runPlugIn("ij.plugin.PNG_Writer"` still has exactly one
          # call site. Every way this tuple has lost a member is a way that has nothing to do
          # with how many callers the member has — which is the honest reading of a narrowness
          # pin and the reason it is a pin rather than a prediction.
          #
          # **Two fell to one at [#546](https://github.com/aseeber/PyFiji/issues/546), and
          # that is the fifth way** — a member *built*, which this tuple had never lost one
          # to. `FileSaver.saveAsZip's ZipOutputStream wrap` reached one row through one
          # method and the method is transcribed, so the name went with the label. The
          # sentence above holds for a fifth time with nothing left to hedge: a membership
          # that rests on a grep over a string nothing else spells has now survived a
          # landing, two re-filings and a widening, and has never once been decided by a
          # count of callers.
          #
          # **And one fell to none at [#606](https://github.com/aseeber/PyFiji/issues/606)**,
          # the same fifth way one landing later and leaving this half of the tuple empty:
          # `ij.plugin.GifWriter` was built, so the name left `SITES` and its membership
          # went with it. The sixth exit does not exist, and the pattern the five record is
          # now complete enough to state as one sentence — **every member this tuple has
          # ever lost, it lost at the far end**: the mechanism was re-read, re-filed or
          # built, and not one departure was a change in how many callers the member had.
          # A narrowness pin is a statement about `SITES`' membership, not about ij1's graph.
          # [#493](https://github.com/aseeber/PyFiji/issues/493)'s three, and they arrived the
          # way the entry above says a member should: the pin fired in the direction it exists
          # to fire in, on the commit that declared the mechanisms, and nobody typed them in
          # first.
          #
          # **This is the entry above's sentence happening a second time and in the other
          # direction.** There, one broad name (`ij.io.SaveDialog`, eighteen labels) turned out
          # to be a chooser in front of nine narrow ones. Here one broad name (`a displayed
          # ResultsTable`, seven labels) turned out to be a *window* in front of five, three of
          # which reach exactly one row — so *"a broad mechanism is often a narrow one wearing
          # the name of the thing in front of it"* is no longer one ticket's observation. Two
          # tickets, two different things in front (a dialog and a window), the same shape
          # underneath.
          #
          # Each is narrow by the same grep, and these are over a **symbol** rather than a
          # string, which is `drawColorBar`'s kind and the more durable of the two:
          # `createTableFromImage` has one caller outside its own class
          # (`SimpleCommands.java:172`; `:392` is the overload calling itself),
          # `getTableAsImage` has one (`SimpleCommands.java:183`), and `openResultsTable` has
          # one (`SimpleCommands.java:24`).
          #
          # **`Opener.openTable` and `OverlayCommands.listRois` are the controls** and they are
          # the reason this is three and not five. `openTable` has three callers —
          # `SimpleCommands.java:26`, `Opener.java:149`'s drag-and-drop arm and
          # `Functions.java:7261`'s macro function — and `listRois` has two, its own class's
          # `list()` and `RoiManager.java:1036`. Both stay broad, so the split that retired
          # `a displayed ResultsTable` produced narrow and broad mechanisms in one commit, and
          # the tuple says which by measurement rather than by family resemblance.
          # **All three are gone**, with their mechanisms, on
          # [#516](https://github.com/aseeber/PyFiji/issues/516). They were
          # `Opener.openResultsTable`, `ResultsTable.createTableFromImage` and
          # `ResultsTable.getTableAsImage`, and they are the first members of this tuple to
          # leave because the mechanism was **built** rather than because the reading moved.
          # The paragraph above predicted the shape and not the exit: it argued that a narrow
          # site set means one thing to build, and all three were built in one ticket while
          # `Opener.openTable` and `OverlayCommands.listRois` -- the two controls, broad by
          # the same grep -- did not both go with them. `openTable` did; `listRois` is still
          # queued. So the tuple's claim survives in the direction it was made (narrow
          # predicts cheap) and says nothing in the other (broad does not predict dear), and
          # one ticket is not enough to call either way.
          # [#500](https://github.com/aseeber/PyFiji/issues/500)'s one, and it is the first
          # member whose narrowness is a property of the *substitute* rather than of the
          # mechanism. `the JVM's own property table` is sited on
          # `JavaProperties.doFullDump`, which has exactly one caller in all of 1.54p —
          # `run:130`, its own class's — because the method exists to be called from there
          # and nowhere else.
          #
          # So the graph says *narrow* and the honest reading is *unknowable*:
          # `System.getProperties()` is reached from `java.lang` by every JVM caller there
          # has ever been, and a walk over `build/ij1src/` cannot see one of them. The
          # three-paragraph argument above about strings being more durable than symbols
          # does not apply either — this membership is durable for a third reason, which is
          # that nothing in ij1 will ever gain a second call to a private dump method.
          #
          # Its one sibling from the same ticket is **not** here and is the control:
          # `ij.io.DirectoryChooser`'s constructor is reached from `IJ.getDirectory:1906`
          # and from four other ij1 callers. A third mechanism was declared and withdrawn
          # inside the same ticket — see `SITES` on `AVI_Reader.openAndReadHeader` — so
          # #500 is one narrow and one broad, not the one-in-three its first draft had.
          # (That sibling was **retired at #561** by being built; the comparison is kept
          # because it is what this membership was argued against, and because a control
          # that has since moved is still the control that was used.)
          #
          # **It left at [#648](https://github.com/aseeber/PyFiji/issues/648) and it is a
          # sixth exit, which the entry above says does not exist.** That paragraph's
          # sentence — *every member this tuple has ever lost, it lost at the far end: the
          # mechanism was re-read, re-filed or built* — stays true of the five it was
          # written about and is not true of this one. Nothing was built, nothing was
          # re-read and the name was not re-filed: the **row** stopped needing the site,
          # because R1 gives PyFiji's dump a different table under a different heading. So
          # the sixth way out is *the mechanism became unnecessary*, which is still a
          # statement about `SITES`' membership and not about ij1's graph — the entry's
          # closing claim survives the counter-example to its enumeration.
          # [#545](https://github.com/aseeber/PyFiji/issues/545)'s one, and it is this
          # tuple's first member that arrived **because a different mechanism was paid**.
          # `GenericDialog.addSlider` was broad — five labels, and a site every dialog in
          # the tree can reach — and when it was built, two of its five labels turned out
          # to have been resting on second obstacles that nothing had named. One of them,
          # `ImageProcessor.gamma`, reaches exactly one row.
          #
          # **So *"a broad mechanism is often a narrow one wearing the name of the thing in
          # front of it"* has a third instance and a new shape.** #482's and #493's were a
          # chooser and a window in front of narrow things, found by *paying the front
          # thing*. This one was found by paying the front thing too — but the narrow thing
          # behind it was never a sibling of the broad one, it was a **different row's**
          # obstacle that the broad name had been standing in front of by accident. The
          # first two were decompositions; this is a misattribution corrected.
          #
          # Narrow by the symbol grep `drawColorBar`'s kind: `grep -rn "\.gamma(" ij/`
          # answers with `ImageMath.java:105` and the declaration at
          # `ImageProcessor.java:2193`, so `guarded` rules out every row but `Gamma...`.
          # Its sibling from the same ticket, `ImagePlus.getRawStatistics`, is **not**
          # here and is the control: that getter has callers all over `ij.plugin.filter`.
          #
          # ~~Retired by being built, [#556](https://github.com/aseeber/PyFiji/issues/556),
          # eleven tickets after it arrived — the shortest life any member of this tuple
          # has had.~~ The membership held for every one of them and the reading above is
          # unchanged; what the landing adds is that **the narrow one was also the cheap
          # one**. Three switch arms and a `frozenset` entry, against the broad mechanism
          # in front of it costing a jjs run and 89 rows of peer metrics. That is not a
          # rule this tuple can enforce — nothing here measures effort — but it is the
          # first time a member has left and the two costs could be put beside each other.
          )

#: How many rows a mechanism may reach and still count as narrow. **The unit is the arm, not
#: the row**, and this constant is where the difference shows: it was `1` from
#: [#305](https://github.com/aseeber/PyFiji/issues/305), when every narrow mechanism had one of
#: each, and [#306](https://github.com/aseeber/PyFiji/issues/306) needed `2` because
#: `Hotkeys.java:18` is `arg.equals("install") || arg.equals("install2")` — **one** branch
#: calling `installHotkey` **once**, which the effect reference happens to carry two labels for.
#: A mechanism the graph pins to one arm cannot move whatever the completions do, and how many
#: menu rows ij1 hangs off that arm is not the graph's business.
#:
#: Raising it by one could in principle sweep in a mechanism that reaches two *different* arms
#: and so genuinely owes `partial > guarded`. Nothing is taken on trust: `NARROW` above is
#: pinned in both directions against the derived set, so a fourth member is a finding on the
#: commit that creates it rather than a silent exemption.
#:
#: **The fourth member arrived with [#308](https://github.com/aseeber/PyFiji/issues/308) and it
#: is that case exactly** — `java.awt.print.PrinterJob`, reached by `Printer`'s `setup` arm and
#: by its `print` arm, two different arms and not one branch with two labels. It does **not**
#: owe `partial > guarded`: all three of `guarded`, `partial` and `sealed` read 420, so the
#: completions bought nothing there and the stronger equality holds. The paragraph above is
#: left standing rather than rewritten, because what it names is still the hazard; what has
#: changed is that the hazard has now been met once and measured, and one instance is not a
#: reason to raise the constant again.
#:
#: **[#380](https://github.com/aseeber/PyFiji/issues/380) met it a second time and raised it to
#: `3`, and the paragraph above is the reason this needed arguing rather than typing.**
#: `java.awt.Robot` is reached by `ij.plugin.ScreenGrabber`'s `captureScreen` and `captureImage`
#: — two different arms again, and this time with **three** menu rows hung off them, because
#: `run`'s `""` and `delay` arms share `captureScreen` (`ScreenGrabber.java:16-21`). So the
#: reading the constant bounds moved from 2 to 3 without the *arm* count moving at all, which is
#: the clearest case yet of the distinction the first paragraph draws: `of_rows - guarded` is a
#: row count standing in for an arm count, and ij1 decides how many labels hang off an arm.
#:
#: It does **not** owe `partial > guarded` either: `partial == guarded` exactly, so the
#: completions buy nothing here and the stronger equality holds for a second two-arm member.
#: The hazard has now been met **twice** and bitten neither time. That is still not a licence —
#: the guard that makes raising this safe is unchanged and is the one that fired on this commit:
#: `NARROW` is pinned in both directions against the derived set, so a member swept in by the
#: raise is a finding rather than a silent exemption, and nothing else was swept in.
NARROW_REACH = 3

#: The two site classes #150 read by hand when it measured *"a class over-counts the arm"* — a
#: modal **question**, as against the `IJ.error`/`IJ.showMessage` notice its second failure mode
#: is about. Kept separate from `SITES["a modal message box"]` so `GROUND_TRUTH` compares against
#: the same site set #150 did, rather than against a wider one that would make the comparison
#: unfalsifiable by construction.
QUESTION_SITES = frozenset({("ij.IJ", "showMessageWithCancel"), ("ij.gui.MessageDialog", "<init>")})

#: `class -> (rows it backs, rows #150's authored per-arm reading says reach a modal question)`,
#: transcribed from `docs/wayfinder/the-mechanism-queue.md` §3. This is the only authored
#: judgement in this tool and it is **not** this tool's judgement: it is the calibration, and the
#: interesting entry is the zero.
GROUND_TRUTH: dict[str, tuple[int, int]] = {
    "ij.plugin.Options": (7, 1),                     # only reset(), arg=="reset"
    "ij.plugin.Hotkeys": (7, 1),                     # removeHotkey, and only if *Remove all*
    "ij.plugin.frame.ContrastAdjuster": (3, 0),      # both sites are `case APPLY`
    "ij.plugin.StackEditor": (3, 1),                 # convertStackToImages, above 30 slices
    "ij.plugin.frame.Commands": (1, 0),              # a PlugInFrame; the question is in the window
}

#: The witnesses that must keep deriving, `label -> (mechanism, the hop the citation turns on)`.
#: Four of #150's five hand-written citations, re-derived -- **one since
#: [#620](https://github.com/aseeber/PyFiji/issues/620)**; see the tombstone below for what
#: happened to the other three and why it is the clearest evidence this landing produced.
#: `--check` asserts the *hop*, not the whole path, because BFS may legitimately route round a
#: tie and the hop is what the citation is.
DERIVES: dict[str, tuple[str, tuple[str, str]]] = {
    # **`Tiff...`/`ij.io.SaveDialog` stood here from #150 to
    # [#482](https://github.com/aseeber/PyFiji/issues/482)**, deriving through
    # `("ij.io.FileSaver", "getPath")`. The mechanism is built and the row runs, so the
    # citation has nothing left to derive; ~~`Gif...` inherits the slot because it is the same
    # hop one method over — `FileSaver.saveAsGif` is where the eleven-armed `Writer` chain
    # sends it, and what lies past it is the encoder rather than the chooser.~~
    #
    # **`Gif...` left at [#606](https://github.com/aseeber/PyFiji/issues/606), and this slot
    # is empty for the second time.** Both occupants were `File ▸ Save As` rows one method
    # apart on the same chain, both were retired by a landing rather than by a re-filing, and
    # the submenu has no third: `Jpeg...` is the one label left refusing there and its site is
    # `("ij.io.FileSaver", "saveAsJpeg")` — the dispatcher, so its own witness would end *at*
    # the barrier and derive nothing, which is `SEALED_KEEPS`' recorded reason for rejecting
    # `Gif...` as a witness and is the same disqualification one column over.
    # **All three of the entries that stood here cited `a modal message box`, and all three
    # derived through the one site that was never that mechanism** --
    # `IJ.showMessageWithCancel`, which builds a `GenericDialog`
    # ([#167](https://github.com/aseeber/PyFiji/issues/167), 286 tickets before the name
    # retired at [#620](https://github.com/aseeber/PyFiji/issues/620)). That is the
    # sharpest confirmation of the mis-seeding available: the three citations this file
    # grades on every run were each *correct about the hop* and each wrong about what the
    # hop led to, and nothing went red for 286 tickets because a witness only has to find
    # **a** path to **a** declared site.
    #
    # `Reset... ` survives, re-pointed off `--witness` rather than typed: its six-hop path
    # to `a non-image top-level window` passes `("ij.plugin.Options", "reset")` -- the same
    # hop #150 wrote by hand, with a different destination two nodes further on
    # (`IJ.log:88 > TextWindow.<init>:557`). So the citation is unchanged in the part
    # `--check` asserts.
    #
    # The other two are **deleted and not re-pointed**, because `--witness` says their
    # shortest paths to every surviving mechanism route *round* their hops:
    # `Remove Shortcut...` reaches a window in two hops through `Executer.run:26` and
    # `Stack to Images` in four through `IJ.getImage:17`, neither touching
    # `Hotkeys.removeHotkey` or `StackEditor.convertStackToImages`. Pinning a hop BFS does
    # not take would be pinning a tie-break, which is the thing this dict's own docstring
    # says it must not do.
    # ~~`"Reset... "`~~ LEFT WITH `"a non-image top-level window"` WHEN PR #660
    # ([#652](https://github.com/aseeber/PyFiji/issues/652)) RETIRED THE FINAL
    # MECHANISM FROM `SITES`, leaving `DERIVES` empty as well.
}

#: The row whose witness the `sealed` reading **keeps**, and the mechanism it keeps it for. Named
#: rather than counted: the count drifts with every module the port lands, and this pair does not.
#:
#: **This retires `SEALED_LOSES`, which is what stood here until
#: [#193](https://github.com/aseeber/PyFiji/issues/193)**, and the retirement is the ticket. That
#: pin asserted the *shape of a failure* — the `Tiff...` witness must exist under `guarded` and
#: must vanish under `sealed` — because sealing at `claim_audit.transcribes` sealed on
#: `FileSaver.saveAsTiff`, whose Python side still refuses one call down. `barrier` seals over
#: PyFiji's own call graph instead, so the witness survives, and what was pinned as a known defect
#: is now pinned as the thing that must keep working. Same pair, opposite sense; a stale exemption
#: outliving its reason is `check_clauses`' own `RED_ON_PURPOSE` caution one tool over.
#: **And the clause below predicted its own successor.** It ended *"either `port_barrier` now
#: calls `FileSaver.saveAsTiff` a barrier, or the port has built `ij.io.SaveDialog` and this
#: pin retires with `SEALED_KEEPS`"* — and
#: [#482](https://github.com/aseeber/PyFiji/issues/482) built it. The pair moves rather than
#: the pin being deleted, because the *shape* #193 pinned is still here and is still the only
#: thing that tells the two boundaries apart: a row whose witness passes **through** a
#: `FileSaver` method the port transcribes and refuses one call below. `saveAsTiff` was that
#: method until its refusal was paid; `saveAsRaw` is it now.
#:
#: **`Gif...` was tried first and does not work, which is a reading of the substitute nodes.**
#: `ij.plugin.GifWriter`'s site *is* `("ij.io.FileSaver", "saveAsGif")` — the dispatcher, because
#: ij1 reaches that class by string — so the witness is two hops and its last hop is the
#: barrier itself. A walk may **enter** a barrier node; what it may not do is pass through one.
#: So sealing the method cannot delete a witness that ends there, and the pin would have been
#: green under exactly the defect it exists to catch. `ij.io.ImageWriter` was the one of #482's
#: nine names whose node is inside its own class, so its witness had a hop *past* `FileSaver`
#: and the clause had something to lose.
#:
#: **And it moved a second time, at [#494](https://github.com/aseeber/PyFiji/issues/494)**,
#: which built `FileSaver.saveAsRaw` and retired `ij.io.ImageWriter` from `SITES` — so the
#: pair above stopped naming a mechanism this map holds and `--check` raised `KeyError`
#: rather than reporting a finding. That is the pin doing its job in the loudest way it has:
#: a `SEALED_KEEPS` naming a retired mechanism cannot be silently green.
#:
#: **What is new is that the successor is not in `File ▸ Save As` at all, and could not be.**
#: The four encoder entries that outlived #494 — `GifWriter`, `JpegWriter`, `PNG_Writer` and
#: the `saveAsZip` wrap — every one of them a dispatcher node, which is the `Gif...` case
#: above and green under the defect. The submenu that supplied this pin twice has no third
#: candidate, because the property it needs is a *site inside its own class* and the four that
#: are left are all reached by string.
#:
#: So the pair is `File ▸ Close All` and `ij.gui.ImageWindow.close`, and it is the same shape
#: one class over: the witness is
#: `Commands.run > Commands.closeAll:31 > ImagePlus.close:125 > ImageWindow.close:476`, and
#: `ij.ImagePlus.close` is the method the port transcribes and still refuses below —
#: `port_barrier` calls it `refuses`. `transcribed` seals there and deletes the witness;
#: `barrier` does not, and the site is one hop *past* it, inside `ij.gui.ImageWindow`.
#:
#: **`Close` was tried first and is rejected for a reason worth keeping, because it is the
#: `Gif...` paragraph above arriving from the opposite side.** That row's witness is five
#: hops rather than four, through `Commands.closeImage`, and sealing `ImagePlus.close` does
#: **not** delete it: the walk finds a sixteen-hop route out of `closeImage` through
#: `Recorder.record` into the macro interpreter and back out at `Functions.close`. So the
#: defect this pin exists to catch would, on that row, *replace* the witness rather than
#: remove it — the clause still fires, on its other branch, and a fixture proving it has to
#: seal two methods and by doing so moves the discrimination reading it must not touch. A
#: pin wants the row where the fault has one consequence, not the row where it has two.
#: `Close All` reaches the site directly from `closeAll` and has no second route.
#:
#: The successor clause, stated the way its two predecessors were: either `port_barrier` comes
#: to call `ImagePlus.close` a barrier — which happens the day `ij.gui.ImageWindow.close` is
#: built and every refusal below that `def` is paid — or the row runs. Both retire this pair,
#: and the eleven other candidates the same probe found are where the next one is read off.
#:
#: **AND IT MOVED A THIRD TIME, AT [#501](https://github.com/aseeber/PyFiji/issues/501), WHICH
#: IS THE FIRST TIME THE STATED CLAUSE IS WHAT RETIRED IT.** #482's pair left because the
#: mechanism was renamed and #494's because the mechanism was retired from `SITES`; this one
#: left the way the paragraph above said it would — the method was built, `File ▸ Close All`
#: **runs**, and `ij.gui.ImageWindow.close` is no longer a `MECHANISM_NAMES` entry. Both of the
#: two exits the clause named happened at once, which is not something the sentence
#: anticipated: it offered them as alternatives.
#:
#: So the pair is `Process ▸ FFT ▸ Make Circular Selection...` and
#: `GenericDialog.addSlider`, and the shape is the one all three predecessors had — the
#: witness is
#: `CircularRoiMaker.run > CircularRoiMaker.showDialog:28 > GenericDialog.addSlider:38`,
#: `ij.plugin.CircularRoiMaker.showDialog` is the method the port transcribes and still
#: refuses below (`port_barrier` calls it `refuses`), and the site is one hop *past* it,
#: inside `ij.gui.GenericDialog` — a class this port builds a great deal of, which is the
#: property that made `ij.gui.ImageWindow` a good host and makes this one one too: sealing at
#: `transcribed` has something to lose.
#:
#: **THE SELECTION RULE GAINED A FOURTH CONDITION AND IT COMES FROM THE FIXTURE, NOT THE
#: CLAUSE.** `Image ▸ Overlay ▸ Add Selection...` and `ij.gui.RoiProperties` satisfies
#: everything the clause asks and was written in before the tests were run. It fails
#: `tests/test_mechanism_reach.test_both_readings_catch_the_regression_independently`, whose
#: whole argument is that one planted fault trips `sealed-keeps` **and** the second reading —
#: two clauses sharing no input but the tree. That only happens when the pinned row is itself
#: a **live refusal naming the pinned mechanism**, and `Add Selection...` is not: the queue
#: files `Overlay Options...` under `ij.gui.RoiProperties` and files `Add Selection...`
#: elsewhere. `Overlay Options...` in turn fails the discrimination, because its witness runs
#: through `OverlayCommands.options`, which `transcribed` does not seal on.
#:
#: So the rejection reasons are now four, and the fourth is the sharpest: after `Gif...`'s
#: dispatcher node, `Close`'s second route, and **being the mechanism's own row is not the
#: property**, there is *and being the mechanism's own row is not enough either* — the pin
#: needs a row that is both the queue's and the walk's, because the value of the pin is that
#: two independent readings converge on it.
#:
#: Chosen from **8** pairs the probe found under the full shape: the row a live refusal whose
#: `mechanism_named` is the pinned mechanism, a witness of seven hops or fewer, sealed and
#: unsealed identical under `barrier`, deleted under `transcribed`, and deleted by sealing the
#: single hop before the site — that last condition being what lets the fixture plant one node
#: rather than two, which is why `Close` was rejected in the first place. The unconstrained
#: probe finds 390, so the *"eleven other candidates"* the line above records was a narrower
#: query and not a count of what exists.
#:
#: ~~*"The clause retires when `GenericDialog.addSlider` is built or when
#: `CircularRoiMaker.showDialog`'s refusals are paid."*~~ —
#: [#545](https://github.com/aseeber/PyFiji/issues/545) did **both at once**, and the clause
#: did **not** retire: it was re-homed, which the note had not allowed for. The pin's value
#: is that two independent readings — the queue's and the walk's — converge on one row, and
#: that property belongs to no particular row. `Remove Outliers...` has it today for exactly
#: the reason `Make Circular Selection...` had it before: it is a live refusal whose
#: `mechanism_named` is the pinned mechanism and whose witness survives the boundary.
#:
#: **So the retirement condition was written one level too specific**, and the general form
#: is the one to carry: this clause retires when no live refusal's row reaches its own
#: mechanism through a witness the seal preserves **by two hops or more** — which is a
#: property of the queue being empty, not of any entry in it.
#:
#: The *"or more"* is #545's own correction and it cost a re-pin. `Remove Outliers...` on
#: `ImagePlus.getRawStatistics` was the obvious successor — a live refusal naming its own
#: mechanism, exactly the convergence this pin is for — and it is **unusable**, because its
#: witness is `RankFilters.showDialog > ImagePlus.getRawStatistics:129`, a **single hop**.
#: `tests/test_mechanism_reach.py`'s plant seals the node one hop before the site, and when
#: the row's entry point *is* that node there is nothing between the two to plant on: the
#: walk starts there regardless and the sealed reading keeps the witness. So the pin needs a
#: property the four earlier hosts all had by accident and no note had ever stated — **a
#: witness long enough to have a middle.**
#:
#: `Remove Shortcut...` on `Menus.uninstallPlugin` was the fifth host, chosen from **12**
#: pairs an exhaustive probe found under the full shape (every live refusal whose row
#: reaches its own declared mechanism, witness of two hops or more, sealed and unsealed
#: identical, the hop before the site not already a barrier, and planting a barrier there
#: deleting the sealed witness). Its witness was
#: `Hotkeys.run > Hotkeys.removeHotkey:21 > Menus.uninstallPlugin:117`, and the mechanism was
#: one of `NARROW`'s oldest members — one call site in the whole tree — so the plant had
#: nowhere to route around to. The probe is `build/`-scratch rather than committed, and the
#: 12 was a measurement of *that day's* queue: it was 8 at #193 and 390 unconstrained.
#:
#: **`Show Info...` on `a non-image top-level window` is the sixth**, moved by
#: [#655](https://github.com/aseeber/PyFiji/issues/655), which built `Menus.uninstallPlugin`
#: and the row with it. That is the **second** move caused by the host's *row* being built
#: rather than by its method being paid — #545's was the first — and the two are not the
#: same event seen twice: #545's row ran because somebody else's mechanism landed under it,
#: and this row ran because the pinned mechanism itself did. The clause's general
#: retirement condition two paragraphs up is what survived both, and it is still not met:
#: the queue has eleven live refusals and seven of them reach their own mechanism.
#:
#: Re-run on the day it moved, the same exhaustive probe finds **7** pairs with a witness of
#: two hops or more and exactly **2** that also lose the sealed witness when a barrier is
#: planted one hop before the site: this pair and `Overlay Options...` on
#: `ij.gui.RoiProperties`. The second is the one this note *rejected* when
#: [#501](https://github.com/aseeber/PyFiji/issues/501) chose the fourth host — *"fails the
#: discrimination, because its witness runs through `OverlayCommands.options`, which
#: `transcribed` does not seal on"* — and it now passes the plant, so what that sentence
#: recorded was a measurement of that day's tree and not a property of the row. It is still not
#: chosen, for a reason the earlier note never had to state: **its mechanism carries one
#: label and this one carries six**, so a pin hosted there is one landing from moving again,
#: and every move of this plant has cost two files and a paragraph.
#:
#: Its witness is `ImageInfo.run > ImageInfo.showInfo:23 > Editor.<init>:527`, which has the
#: middle #545 discovered the plant needs. The hop planted on is `ImageInfo.showInfo`, and
#: it differs from all five earlier hosts in one way worth naming: `claim_audit.transcribes`
#: says the port does **not** have that method, where the first four hosts were methods it
#: did. The plant is unaffected — it simulates `barrier` answering `True`, and a node the
#: port has no line of is exactly a node a boundary bug could wrongly seal — but the
#: *plausibility* argument #193 wrote for the first host does not transfer, and this is
#: where that is said rather than left for a reader to assume it still holds.
#: **`Startup Macros...` on `a non-image top-level window` is the seventh**, moved by
#: Batch 2026-11-15 (`B5-6`), which built `ImageInfo` (`Show Info...`) so `Show Info...`
#: left the queue while `Startup Macros...`'s witness
#: (`Commands.run > Commands.openStartupMacros:47 > IJ.open:167 > Opener.open:1959 > Editor.<init>:140`)
#: satisfies all requirements and stops cleanly when `Commands.openStartupMacros` is sealed.
#: **`Install... ` on `a plugins directory PyFiji may write into` is the eighth**, moved by
#: Batch 11 (`B11-1`), which built `Commands.openStartupMacros` so `Startup Macros...` left
#: `live_refusals()` while `Install... `'s witness (`PluginInstaller.run > PluginInstaller.install > Menus.getPlugInsPath`)
#: is the sole surviving live refusal with a middle hop.
# Retired in Batch 22 (`B22-1`): `"Install... "` ran, and neither remaining live refusal
# (`Labels...` -> `OverlayLabels.run > Overlay.drawBackgrounds:40`, `Threads` -> `ThreadLister.run > TextWindow.<init>:22`)
# reaches its own mechanism by two hops or more under the seal, so `SEALED_KEEPS` is `None`.
SEALED_KEEPS = None

#: The size of ij1's giant strongly-connected component, and the class whose membership in it is
#: why the class-level reading is a tautology. Pinned so that a tree which stops being a blob
#: makes this ruling worth re-reading — and checked against a **free control**, `ij.IJ`'s own
#: forward-and-backward reachability, which is the same set by definition and needs none of the
#: component walk's machinery. The control is here because it fired: the first walk answered 193.
SCC_SIZE = 288
SCC_MEMBER = "ij.IJ"

#: The two class simple names ij1 uses twice. `_resolve` takes the first in sorted order, which
#: is a coin — and it is inert for this reading because both members of both pairs are in the
#: giant component and neither is a mechanism site. Asserted, so a third collision is a finding
#: rather than a silent coin.
AMBIGUOUS = ("Benchmark", "Commands")

READINGS = ("name", "class", "method", "guarded", "partial", "sealed")

#: The three completions the `partial` reading removes, sized. They are what took the walk's
#: apparent discrimination from 55 rows of 422 to 2, and pinning them is what makes that story
#: a reading rather than an anecdote: a tree that grew a fourth kind of invisible edge source
#: would move `partial` and nobody would know which of the two numbers had changed.
CONSTRUCTORS = 147          # classes with a constructor span, which `_SIGNATURE` alone misnames
ONE_LINERS = 62             # methods whose whole body is on the signature line *and* call out
ENTRY_INEXACT = 12          # row-backing classes with no signature-matching entry, all PlugInFrames
ENTRY_FROM_BASE = 8         # of those, the ones declaring no `run`/`setup` at all -- the silent set


# --------------------------------------------------------------------------- the tree

def _classes(tree: pathlib.Path = TREE) -> dict[str, pathlib.Path]:
    return {"ij." + p.relative_to(tree).with_suffix("").as_posix().replace("/", "."): p
            for p in sorted(tree.rglob("*.java"))}


class Tree:
    """ij1's source, indexed three ways: by class, by simple name, and as two call graphs.

    Built once and passed around, because every reading below wants a different projection of
    the same scan and re-reading 352 files per reading was the first draft's whole runtime.
    """

    #: `new Foo(` and `new pkg.Foo(`, and the package prefix is the edge
    #: [#331](https://github.com/aseeber/PyFiji/issues/331) added. `ij.plugin.TextFileReader`
    #: is the whole reason: its one statement is `new ij.text.TextWindow(arg,400,450)` — the
    #: class is never imported, so it is spelled qualified — and a pattern anchored on
    #: `[A-Z]` immediately after `new` saw no call at all. The `check`'s `second-reading:`
    #: clause is what found it, exactly as it found #321's missing `super(` edge: the port
    #: said `File ▸ Import ▸ Text File... ` waits on a non-image top-level window and the
    #: `sealed` walk ruled the row out, on the row whose *only* route is that statement.
    #:
    #: The prefix is optional and unanchored on package depth, and the capture is still the
    #: **simple** name, because `_resolve` keys on that — so `new ij.text.TextWindow(` and
    #: `new TextWindow(` resolve to one node and no new ambiguity is introduced. It widens
    #: reach, which is this walk's safe direction (see `_edges`' closing paragraph).
    _NEWCALL = re.compile(
        r"\bnew\s+(?:[a-z]\w*\s*\.\s*)*([A-Z]\w*)\s*\([^;]*?\)\s*\.\s*(\w+)\s*\(")
    _NEW = re.compile(r"\bnew\s+(?:[a-z]\w*\s*\.\s*)*([A-Z]\w*)\s*\(")
    _STATIC = re.compile(r"\b([A-Z]\w*)\s*\.\s*(\w+)\s*\(")
    _SELF = re.compile(r"(?<![\w.])([a-z]\w*)\s*\(")
    _DECL = re.compile(r"\b([A-Z]\w*)\s+([a-z]\w*)\s*[=;,)]")
    _VARCALL = re.compile(r"\b([a-z]\w*)\s*\.\s*(\w+)\s*\(")
    _WORD = re.compile(r"\b[A-Z]\w*\b")
    #: A method whose whole body is on its signature line. `macro_fork._signature` requires the
    #: line to **end** in `{` and so matches none of them — 258 in the tree, 62 with a call in
    #: the body. Missing them loses an edge *source*, which narrows reach, and narrowing is the
    #: direction that hides a gate, so they are spans here rather than a documented gap.
    _ONE_LINE = re.compile(
        r"^\s*(?:public|protected|private)?\s*(?:static\s+)?(?:final\s+)?(?:synchronized\s+)?"
        r"(?:[\w<>\[\].,]+ )+(?P<name>\w+)\s*\((?P<args>[^)]*)\)\s*(?:throws [\w, ]+)?"
        r"\{(?P<body>.*)\}\s*$")
    #: A constructor. `macro_fork._SIGNATURE` needs a return type in front of the name and so
    #: matches none of them, which would make every `new Foo(` a **sink** — and a
    #: `ij.plugin.frame.*` does its whole job in its constructor, so eight row-backing classes
    #: would have had no arm at all. Named `<init>`, which is what `new Foo(` already resolves to.
    _CTOR = re.compile(r"^\s*(?:public|protected|private)?\s*(?P<name>[A-Z]\w*)\s*"
                       r"\((?P<args>[^)]*)\)\s*(?:throws [\w, ]+)?\{")
    #: `class X extends Y`, for the entry a subclass inherits rather than declares.
    _EXTENDS = re.compile(r"\bclass\s+(?P<name>\w+)\s+extends\s+(?P<base>[\w.]+)")

    def __init__(self, tree: pathlib.Path = TREE) -> None:
        self.paths = _classes(tree)
        self.lines = {c: p.read_text(encoding="utf-8", errors="replace").splitlines()
                      for c, p in self.paths.items()}
        self.by_simple: dict[str, list[str]] = collections.defaultdict(list)
        for c in self.paths:
            self.by_simple[c.rsplit(".", 1)[1]].append(c)
        self.spans = {c: self._spans(c, l) for c, l in self.lines.items()}
        self.own = {c: {s[0] for s in spans} for c, spans in self.spans.items()}
        #: The nodes the `partial` reading cannot expand: a constructor and a method whose body
        #: is on its signature line. Both are edge *sources* an earlier draft of this walk simply
        #: did not have, and the `partial` column exists to price what having them is worth.
        self.completions = {(c, s[0]) for c, spans in self.spans.items() for s in spans
                            if s[0] == "<init>" or s[4] is not None}
        self.sibling_base = self._sibling_bases()
        self.base = self._bases()
        self.mentions = self._mentions()
        self.edges = self._edges()
        #: Per-`Tree` memos of the two pure readings of this tree that every `calibrate` repeats
        #: per row. Instance state, so a planted `Tree` never inherits the real tree's answers.
        self._class_reach_cache: dict[str, frozenset[str]] = {}
        self._class_text_cache: dict[str, str] = {}

    #: A top-level class declared *beside* another in the same file. `_classes` is one class
    #: per `.java` path, so these have no node at all and `_resolve` answers `None` for them —
    #: which silently drops every `var.method()` edge whose variable is declared with one.
    _SIBLING = re.compile(
        r"^(?:final\s+|abstract\s+)?class\s+(?P<name>\w+)(?:\s+extends\s+(?P<base>[\w.]+))?")

    def _sibling_bases(self) -> dict[str, str]:
        """`simple name -> the in-tree class it extends`, for a class with no file of its own.

        **The third edge this walk was blind to, and the third found by `check`'s
        `second-reading:` clause** — after #321's missing `super(` and #331's package-qualified
        `new`. ~~The specimen below is history as of
        [#553](https://github.com/aseeber/PyFiji/issues/553)~~, which built that method and
        retired the entry; the **edge** this map adds is live and is what the paragraph is
        for. [#301](https://github.com/aseeber/PyFiji/issues/301) is the ticket: the port said
        `Analyze ▸ Set Scale...` waits on `GenericDialog.addPanel` and the `sealed` walk ruled
        the row out, because `ScaleDialog.java:66` declares its dialog as
        `SetScaleDialog gd = new SetScaleDialog(...)` — a `GenericDialog` subclass declared at
        `:134` of the same file — and `_resolve("SetScaleDialog")` answered `None`, so
        `gd.addPanel(...)` five lines later was not an edge at all.

        **What this map says is plain Java and nothing more**: a call on a variable of type `S`
        where `S extends B` is a call to `B`'s method unless `S` overrides it, and an override
        is a method `S` declares. Resolving the *type* to `B` therefore reaches every inherited
        method correctly and misroutes only an override — to the method it overrides, which is
        the same node a caller of the base would reach. It **widens** reach, which is this
        walk's safe direction (see `_edges`' closing paragraph).

        There are **33** such classes in the pinned tree and only **14** declare an `extends`;
        of those, eight extend `java.awt` or `java.util` classes that are not in ij1 and so
        resolve to nothing. The six that land are `SetScaleDialog -> GenericDialog`,
        `LutWindow -> ImageWindow`, `ColorGenerator -> ColorProcessor`,
        `PlotsCanvas -> ImageCanvas`, `Plots -> ImagePlus` and `PixelInspector -> PlugInFrame`.

        **Two of those six are `ij.plugin.PlotsCanvas` and `Plots`**, which
        [#290](https://github.com/aseeber/PyFiji/issues/290) named as the reason
        `Analyze ▸ Gels`' second gap could not become a mechanism entry: *"package-private in
        `GelAnalyzer.java:507`, so `mechanism_reach.SITES` has no node in ij1's class graph to
        point at."* That ruling is untouched — this map gives the classes no node, it resolves a
        *variable's declared type* to the base — but the edges a walk loses on the way past them
        are back, which is the half #290 could not have.
        """
        out: dict[str, str] = {}
        for klass, lines in self.lines.items():
            simple = klass.rsplit(".", 1)[1]
            for line in lines:
                m = self._SIBLING.match(line)
                if m is None or m.group("name") == simple or m.group("base") is None:
                    continue
                if m.group("name") in self.by_simple:
                    # A file of its own exists under this simple name; `_resolve` answers
                    # already and this map must not shadow it.
                    continue
                found = self.by_simple.get(m.group("base").rsplit(".", 1)[-1])
                if found and sorted(found)[0] != klass:
                    out[m.group("name")] = sorted(found)[0]
        return out

    def _bases(self) -> dict[str, str]:
        """`class -> the in-tree class it extends`, for an entry a subclass inherits."""
        out: dict[str, str] = {}
        for klass, lines in self.lines.items():
            simple = klass.rsplit(".", 1)[1]
            for line in lines:
                m = self._EXTENDS.match(line) or self._EXTENDS.search(line)
                if m and m.group("name") == simple:
                    base = self._resolve(m.group("base").rsplit(".", 1)[-1])
                    if base and base != klass:
                        out[klass] = base
                    break
        return out

    #: A `//` comment, a `"..."` and a `'...'`, removed before a brace is counted.
    #:
    #: **The third extension to `macro_fork._method_spans`, and the one with a measured
    #: price.** That function counts `line.count("{") - line.count("}")` on raw text
    #: (`macro_fork.py:1392`), so **one `{` inside a `//` comment makes a method's span run to
    #: the end of the file** and every signature after it is skipped — `_method_spans` advances
    #: `i = j + 1`, past them all.
    #:
    #: `ij/process/ImageProcessor.java:1373` is that line:
    #:
    #:     //if (xcenter<clipXMin || ycenter<clipYMin || xcenter>clipXMax || ycenter>clipYMax ) {
    #:
    #: so `drawDot` (`:1369`) spanned `1369-2980` and `ImageProcessor` had **84** of its methods
    #: as nodes instead of ~300. `setFont`, `drawString`, `getStringBounds` and `getStringWidth`
    #: were all inside the runaway, which is how
    #: [#445](https://github.com/aseeber/PyFiji/issues/445) found it: the `second-reading:`
    #: clause said the sealed walk ruled out a row that names `java.awt.Graphics2D's own
    #: rasterisation` and reaches it through two `ImageProcessor` methods, and the walk was
    #: right that it had no node to reach.
    #:
    #: **Fixed here and not in `macro_fork`**, for the reason the two extensions below give and
    #: one more: that function is the unit sixteen of `macro_fork`'s own figures are pinned on,
    #: and widening it is that instrument's ticket rather than this one's. What is fixed here is
    #: this walk's *node set*, and narrowing a node set is the direction that hides a gate —
    #: `_ONE_LINE`'s note, applied to a larger loss.
    #:
    #: **It is a lexer and not a parser, and the limits are worth stating.** A `//` inside a
    #: string literal is handled (literals go first); a `/* ... */` spanning lines is not, and
    #: neither is an escaped quote. Neither appears with an unbalanced brace in the pinned tree,
    #: which is a fact about 1.54p and not a property of the regex.
    _NOISE = re.compile(r'"(?:[^"\\]|\\.)*"' r"|'(?:[^'\\]|\\.)*'" r"|//.*$")

    @classmethod
    def _method_spans(cls, lines: list[str]) -> list[tuple[str, str, int, int]]:
        """`macro_fork._method_spans` with the brace counter reading code rather than text.

        Same signature detection, same `(name, args, first, last)` shape, same one-entry-per-
        occurrence rule — see `_NOISE` for what changed and what it cost.
        """
        stripped = [cls._NOISE.sub("", line) for line in lines]
        out: list[tuple[str, str, int, int]] = []
        i = 0
        while i < len(lines):
            m = mf._signature(lines[i])
            if not m or m.group("name") in mf._NOT_A_METHOD:
                i += 1
                continue
            depth, j = 0, i
            while j < len(lines):
                depth += stripped[j].count("{") - stripped[j].count("}")
                if depth == 0 and j > i:
                    break
                j += 1
            out.append((m.group("name"), m.group("args"), i + 1, j + 1))
            i = j + 1
        return out

    def _spans(self, klass: str, lines: list[str]
               ) -> list[tuple[str, str, int, int, str | None]]:
        """`(name, params, first line, last line, inline body)` per method occurrence.

        `macro_fork._method_spans` for the ordinary ones, plus two kinds it cannot see: the
        one-line declarations (its `_signature` needs the line to *end* in `{`) and the
        constructors (it needs a return type in front of the name). The fifth element is the
        text between the braces for a one-liner and `None` otherwise, which is what tells
        `_edges` whether to read the signature line for calls: for a normal span it never does
        (that is [#190](https://github.com/aseeber/PyFiji/issues/190)'s defect) and for a
        one-liner the signature line is the whole method.
        """
        simple = klass.rsplit(".", 1)[1]
        # `macro_fork._SIGNATURE` *does* match `public Foo() {` -- by reading `public` as the
        # return type and `Foo` as the name -- so a constructor already arrives as a span called
        # by the class's own simple name. Renaming it to `<init>` is what makes `new Foo(` land
        # on a real node instead of a sink; `_CTOR` below then only has to catch the
        # package-private ones (`Foo() {`), which have no modifier for that regex to mistake.
        out: list[tuple[str, str, int, int, str | None]] = [
            ("<init>" if name == simple else name, args, lo, hi, None)
            for name, args, lo, hi in self._method_spans(lines)]
        taken = {lo for _n, _a, lo, _h, _b in out}
        for i, line in enumerate(lines, start=1):
            if i in taken or ";" in line.split("{")[0]:
                continue
            one = self._ONE_LINE.match(line.rstrip())
            if one and one.group("name") not in mf._NOT_A_METHOD:
                out.append((one.group("name"), one.group("args"), i, i, one.group("body")))
                taken.add(i)
                continue
            ctor = self._CTOR.match(line)
            if ctor and ctor.group("name") == simple:
                depth, j = 0, i - 1
                while j < len(lines):
                    depth += lines[j].count("{") - lines[j].count("}")
                    if depth == 0 and j > i - 1:
                        break
                    j += 1
                out.append(("<init>", ctor.group("args"), i, j + 1, None))
                taken.add(i)
        return sorted(out, key=lambda s: (s[2], s[0]))

    def entries(self, klass: str) -> list[tuple[str, str]]:
        """The nodes a click can enter `klass` at.

        Three, in the order the framework runs them, and the middle one is the finding:

        * the class's **constructor**, always, because `IJ.runUserPlugIn` instantiates before
          it calls anything (`IJ.java:216`) — and a `ij.plugin.frame.*` builds its whole window
          there;
        * the entry methods `macro_fork.entry_methods` matches by **signature**, which is
          [#164](https://github.com/aseeber/PyFiji/issues/164)'s distinction: a plain `PlugIn`
          with a private `showDialog` helper must not be given an arm the framework never calls;
        * failing those, the entry it **inherits** — eight `PlugInFrame` subclasses declare no
          `run` at all, so seeding nothing would have given their rows no arm and made every
          mechanism read as unreachable for the wrong reason. A filter in the walk becomes a
          silence in the output, which `docs/agents/measuring.md` forbids by name.
        """
        if klass not in self.lines:
            return []
        found = [(klass, "<init>")] if "<init>" in self.own[klass] else []
        exact = sorted(mf.entry_methods(self.lines[klass]))
        if exact:
            return found + [(klass, n) for n in exact]
        own = [n for n in ENTRY_FALLBACK if n in self.own[klass]]
        if own:
            return found + [(klass, n) for n in own]
        base = self.base.get(klass)
        inherited = [n for n in self.entries(base) if n[1] != "<init>"] if base else []
        return found + inherited

    # ---- the two graphs

    def _resolve(self, simple: str) -> str | None:
        found = self.by_simple.get(simple)
        if found:
            return sorted(found)[0]
        # A class declared beside another in one file has no node; its *base* does, and a
        # call on a variable of that type reaches the base's method unless the class
        # overrides it. `_sibling_bases` is the argument and the census.
        return getattr(self, "sibling_base", {}).get(simple)

    def _mentions(self) -> dict[str, set[str]]:
        """`class -> the classes it names anywhere`. The widest possible reading, on purpose.

        This is the `class` reading's graph, and its job is to be as generous as any scan
        could be: if even *this* rules pairs out, the ruling would be wrong. It rules out
        seven of 994.
        """
        out: dict[str, set[str]] = {}
        for c, lines in self.lines.items():
            hit: set[str] = set()
            for word in {w for line in lines for w in self._WORD.findall(line)}:
                for target in self.by_simple.get(word, ()):
                    if target != c:
                        hit.add(target)
            out[c] = hit
        return out

    def _edges(self) -> dict[tuple[str, str], dict[tuple[tuple[str, str], str | None], int]]:
        """`(class, method) -> {((target class, target method), guard): line}`.

        The guard is **every** `kind:literal` test on the row's own argument that is active
        **at that line**, as one guard's alternatives, from `macro_fork`'s vocabulary — or
        `None` for a call no argument gates. Per statement and not per method, which is the
        half [#179](https://github.com/aseeber/PyFiji/issues/179) is about; a signature line
        is never read for calls, which is the half
        [#190](https://github.com/aseeber/PyFiji/issues/190) is.

        **`macro_fork._guard_tests` and not `pattern.search`, since
        [#306](https://github.com/aseeber/PyFiji/issues/306)**, and the module docstring's
        §`sealed` note is where that change was predicted: reading only the *first* literal of
        a disjunction *"is still harmless in the direction that matters — a guard only narrows
        a candidate list this tool publishes as saturated — but a query that ever excludes on
        one would want `_guard_tests`."* `check`'s `second-reading:` clause is exactly such a
        query, and it fired: `Hotkeys.java:18` is
        `arg.equals("install") || arg.equals("install2")`, so `Add Shortcut by Name... ` read
        as unable to reach a line ij1 admits it to, and the port's ruling for that row read as
        contradicted by a walk that had lost the edge. One guard admitting either alternative
        is what ij1 does; `_guard_tests` is `macro_fork`'s answer to the same question and
        borrowing it is what keeps the two tools from disagreeing about what a guard *is*.

        The borrowed reading also **drops** four line shapes that are not branch conditions — a
        negated test, an assignment's right-hand side, a test passed as an argument, and one
        inside a comment. Dropping a guard makes its call free, so that direction widens reach
        and cannot hide a gate, which is this walk's standing rule for a reading it is unsure
        of.

        The local-type reading is deliberately loose in one direction: a `Type name` anywhere
        in the file types `name.method(` everywhere in it, so a shadowed local can invent an
        edge. An invented edge **widens** reach and this tool's whole finding is that reach is
        already saturated, so the looseness costs nothing it has not already lost — and
        `--witness` prints the path, so a wrong hop is visible rather than baked into a count.
        """
        out: dict[tuple[str, str], dict[tuple[tuple[str, str], str | None], int]] = \
            collections.defaultdict(dict)
        for klass, lines in self.lines.items():
            params, stored = mf.dispatch_names(lines)
            types: dict[str, str] = {}
            for line in lines:
                for m in self._DECL.finditer(line):
                    target = self._resolve(m.group(1))
                    if target:
                        types.setdefault(m.group(2), target)
            for name, _params, lo, hi, inline in self.spans[klass]:
                node = (klass, name)
                pattern = (mf._arg_test(params.get(name, set()) | stored)
                           if name in mf._GUARD_OWNERS else None)
                active: tuple[str, ...] | None = None
                mode: tuple[str, int] | None = None
                depth = 0
                for k in range(lo - 1, min(hi, len(lines))):
                    line, lineno = lines[k], k + 1
                    body = inline if inline is not None and lineno == lo else line
                    test = mf._guard_tests(body, pattern)
                    if test:
                        active = test
                    if lineno != lo or inline is not None:
                        for target in self._targets(klass, body, types):
                            out[node].setdefault((target, active), lineno)
                    depth += line.count("{") - line.count("}")
                    if test:
                        # A braced branch lives while its block is open; a braceless one covers
                        # exactly the next line. `} else if (...) {` nets zero braces and still
                        # opens a block, so the test is the brace's *presence*, not the net.
                        mode = ("brace", depth) if "{" in line else ("lines", 1)
                    elif mode is not None and mode[0] == "brace":
                        if depth < mode[1]:
                            active, mode = None, None
                    elif mode is not None:
                        mode = ("lines", mode[1] - 1)
                        if mode[1] <= 0:
                            active, mode = None, None
        return dict(out)

    _SUPER = re.compile(r"\bsuper\s*\(")

    def _targets(self, klass: str, line: str, types: dict[str, str]) -> set[tuple[str, str]]:
        found: set[tuple[str, str]] = set()
        # `super(...)` -> the base class's constructor, and it is the edge
        # [#321](https://github.com/aseeber/PyFiji/issues/321) added. Every other target shape
        # here is a call this file *spells* — `new Foo(`, `Foo.bar(`, `bar(`, `var.bar(` — and a
        # `super(` names no class at all, so a walk reading only those loses the one hop a
        # `ij.plugin.frame.*` subclass depends on: `PlugInFrame`'s constructor is where the
        # window is, and `Commands()` and `MemoryMonitor()` reach it on their first statement.
        #
        # **The `check`'s `second-reading:` clause is what found the loss.** Two rows the port
        # says wait on `a non-image top-level window` were ruled out by the `sealed` walk,
        # because the only routes it could see went through `WindowManager.addWindow` — a
        # barrier PyFiji transcribes — while the route ij1 actually takes is one statement long
        # and was not in the graph. `PlugInFrame` has no `super(` of its own to follow, so the
        # edge stops where the hierarchy leaves ij1.
        #
        # It **widens** reach, which is this walk's safe direction (see `_edges`' closing
        # paragraph), and the `partial` column already prices constructors as nodes it cannot
        # expand — this is what makes the ones it does have reachable.
        if self._SUPER.search(line):
            base = self.base.get(klass)
            if base:
                found.add((base, "<init>"))
        for m in self._NEWCALL.finditer(line):
            target = self._resolve(m.group(1))
            if target:
                found.add((target, m.group(2)))
        for m in self._NEW.finditer(line):
            target = self._resolve(m.group(1))
            if target:
                found.add((target, "<init>"))
        for m in self._STATIC.finditer(line):
            target = self._resolve(m.group(1))
            if target:
                found.add((target, m.group(2)))
        for m in self._SELF.finditer(line):
            if m.group(1) in self.own[klass]:
                found.add((klass, m.group(1)))
        for m in self._VARCALL.finditer(line):
            target = types.get(m.group(1))
            if target:
                found.add((target, m.group(2)))
        return found

    # ---- the walks

    def named_by(self, klass: str, mechanism: str) -> bool:
        """The sketch's reading: does the row's own class file name the mechanism at all?

        Both halves of a site count — the class's simple name and the method's — because the
        sketch scanned for a mechanism's *name*, and `IJ.showMessageWithCancel` is named by its
        method while `new SaveDialog(` is named by its class.
        """
        text = self._class_text_cache.get(klass)
        if text is None:
            text = self._class_text_cache[klass] = "\n".join(self.lines.get(klass, ()))
        for site, method in SITES[mechanism]:
            simple = site.rsplit(".", 1)[1]
            if simple != klass.rsplit(".", 1)[1] and re.search(rf"\b{simple}\b", text):
                return True
            if method != "<init>" and re.search(rf"\b{method}\s*\(", text):
                return True
        return False

    def class_reach(self, klass: str) -> set[str]:
        cached = self._class_reach_cache.get(klass)
        if cached is None:
            seen, stack = {klass}, [klass]
            while stack:
                for nxt in self.mentions.get(stack.pop(), ()):
                    if nxt not in seen:
                        seen.add(nxt)
                        stack.append(nxt)
            cached = self._class_reach_cache[klass] = frozenset(seen)
        return set(cached)

    def walk(self, klass: str, arg: str, *, guards: bool, sealed: bool = False,
             partial: bool = False, boundary=None
             ) -> dict[tuple[str, str], tuple[int, tuple[str, str] | None, int]]:
        """`node -> (distance, previous node, the line the call is on)` from this row's arm.

        A node the walk may **reach but not transit** is recorded and not enqueued, which is how
        both `sealed` and `partial` are expressed: a boundary is a place the walk stops, not a
        place it goes blind.

        `boundary` is the predicate `sealed` seals on, defaulting to `barrier` — #193's, over
        PyFiji's own call graph. It is a parameter rather than a constant for one reason: `--delta`
        passes `transcribed`, the boundary this reading used to have, and a comparison that had to
        edit the walk to make it would not be a comparison.

        **The default is resolved here and not in `_walk`, and that is a cache-key bug rather than
        a style.** `_walk` is memoised, so a `boundary=None` key would name whatever `barrier` was
        bound to on the *first* call and answer every later one from it. It cost a real failure:
        #193's clause test monkeypatches `barrier` to plant its fault, and against the cached
        `None` key it read the previous test's answer and reported the clause as not firing. A
        memo keyed on a defaulted callable is keyed on nothing.
        """
        # A parameter the walk never reads must not be part of its key: `arg` is read only by a
        # guard test and `boundary` only when sealed, so the unguarded and unsealed readings
        # share one walk per arm instead of one per row and per planted boundary.
        return self._walk(klass, arg if guards else "", guards, sealed, partial,
                          (boundary or barrier) if sealed else None)

    @functools.cache  # noqa: B019 -- the memo is per-run; the walker dies with the process
    def _walk(self, klass: str, arg: str, guards: bool, sealed: bool, partial: bool, boundary
              ) -> dict[tuple[str, str], tuple[int, tuple[str, str] | None, int]]:
        """`walk`'s memo. Positional on purpose — one spelling per key.

        Cached because `witness` asks per mechanism and the walk does not depend on which one:
        seven mechanisms over one arm was seven identical walks, and #193's two new `check`
        clauses walk the whole population twice more, which made the redundancy the dominant cost
        (a minute against a quarter of one). The returned dict is read and never mutated by any
        caller here, and the key includes `self`, so a planted `Tree` cannot inherit the real
        tree's answers.
        """
        seeds = ([(klass, n) for n in (*ENTRY_FALLBACK, "showDialog",)
                  if n in self.own.get(klass, ())] if partial else self.entries(klass))
        dist: dict[tuple[str, str], tuple[int, tuple[str, str] | None, int]] = \
            {s: (0, None, 0) for s in seeds}
        ids, nodes, guarded, plain, completion = self._flat()
        # The same breadth-first walk over small ints: `seen` and `depth` are indexed by node id
        # and `dist` is still keyed, filled and ordered by the original `(class, method)` tuples.
        # A seed with no id has no edge in or out, so it is recorded above and never expanded.
        table = guarded if guards else plain
        seen = bytearray(len(nodes))
        depth = [0] * len(nodes)
        queue = collections.deque()
        for s in dist:
            sid = ids.get(s)
            if sid is not None and not seen[sid]:
                seen[sid] = 1
                queue.append(sid)
        popleft, append = queue.popleft, queue.append
        verdicts: dict = {}  # guard -> admits(guard, arg), for this walk's one `arg`
        while queue:
            current = popleft()
            node = nodes[current]
            reached = depth[current] + 1
            for edge in table[current]:
                target = edge[0]
                if seen[target]:
                    continue
                if guards:
                    guard = edge[1]
                    if guard is not None:
                        ok = verdicts.get(guard)
                        if ok is None:
                            ok = verdicts[guard] = admits(guard, arg)
                        if not ok:
                            continue
                seen[target] = 1
                name = nodes[target]
                dist[name] = (reached, node, edge[-1])
                if partial and completion[target]:
                    continue
                if sealed and boundary(name):
                    continue
                depth[target] = reached
                append(target)
        return dist

    def _flat(self):
        """`edges` as ints, built once per `Tree` for `_walk`: `(ids, nodes, guarded, plain,
        completion)`.

        `guarded[i]` is `((target id, guard, line), ...)` in `edges`' own insertion order and
        `plain[i]` is `((target id, line), ...)` with a repeated target dropped at its second
        spelling — the unguarded walk takes the first key it meets for a target and skips the rest,
        so dropping them early is the same walk. `edges`, `own`, `completions` and `mentions` stay
        as they were for every other reader; this is a second spelling of two of them, and it is
        read only after `__init__` has finished with both.
        """
        flat = self.__dict__.get("_flat_cache")
        if flat is None:
            ids: dict[tuple[str, str], int] = {}
            nodes: list[tuple[str, str]] = []
            for source, out in self.edges.items():
                for node in (source, *(target for target, _guard in out)):
                    if node not in ids:
                        ids[node] = len(nodes)
                        nodes.append(node)
            for node in self.completions:
                if node not in ids:
                    ids[node] = len(nodes)
                    nodes.append(node)
            guarded: list[tuple] = [()] * len(nodes)
            plain: list[tuple] = [()] * len(nodes)
            for source, out in self.edges.items():
                guarded[ids[source]] = tuple(
                    (ids[target], guard, lineno) for (target, guard), lineno in out.items())
                first: dict[int, int] = {}
                for (target, _guard), lineno in out.items():
                    first.setdefault(ids[target], lineno)
                plain[ids[source]] = tuple(first.items())
            completion = bytearray(len(nodes))
            for node in self.completions:
                completion[ids[node]] = 1
            flat = self._flat_cache = (ids, nodes, guarded, plain, completion)
        return flat

    def witness(self, klass: str, arg: str, mechanism: str, *, guards: bool = True,
                sealed: bool = False, partial: bool = False, boundary=None
                ) -> list[tuple[tuple[str, str], int]] | None:
        """The shortest call path from this row's arm to a site of `mechanism`, or `None`.

        **A candidate citation, never a verdict.** The path is real — every hop is a call on
        the line it names — and whether reaching the site *stops the row* is the authored half
        this tool cannot supply.
        """
        dist = self.walk(klass, arg, guards=guards, sealed=sealed, partial=partial,
                         boundary=boundary)
        hit = min(((dist[s][0], s) for s in sorted(SITES[mechanism]) if s in dist), default=None)
        if hit is None:
            return None
        out: list[tuple[tuple[str, str], int]] = []
        node: tuple[str, str] | None = hit[1]
        while node is not None:
            _d, prev, lineno = dist[node]
            out.append((node, lineno))
            node = prev
        return list(reversed(out))

    def scc(self) -> list[list[str]]:
        """The strongly-connected components of the mention graph, largest first."""
        order: list[str] = []
        seen: set[str] = set()
        for start in sorted(self.mentions):
            if start in seen:
                continue
            seen.add(start)
            stack = [(start, iter(sorted(self.mentions[start])))]
            while stack:
                node, walker = stack[-1]
                for nxt in walker:
                    if nxt not in seen:
                        seen.add(nxt)
                        stack.append((nxt, iter(sorted(self.mentions.get(nxt, ())))))
                        break
                else:
                    order.append(stack.pop()[0])
        back: dict[str, set[str]] = collections.defaultdict(set)
        for src, targets in self.mentions.items():
            for target in targets:
                back[target].add(src)
        placed: set[str] = set()
        out: list[list[str]] = []
        for start in reversed(order):
            if start in placed:
                continue
            group, stack = [], [start]
            placed.add(start)
            while stack:
                node = stack.pop()
                group.append(node)
                for nxt in sorted(back.get(node, ())):
                    if nxt not in placed:
                        placed.add(nxt)
                        stack.append(nxt)
            out.append(sorted(group))
        return sorted(out, key=len, reverse=True)


def _reach(graph: dict[str, set[str]], seed: str) -> set[str]:
    """Everything `seed` reaches in `graph`. Used on the *reversed* mention graph, for the
    free control on `SCC_SIZE`; `Tree.class_reach` is the forward half."""
    seen, stack = {seed}, [seed]
    while stack:
        for nxt in graph.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def admits(guard, arg: str) -> bool:
    """Whether a guard lets a row with argument `arg` through.

    An unguarded call admits every row. The four kinds are `macro_fork._ARG_TEST_TAIL`'s, and
    an unknown kind admits — widening, which is the direction that cannot hide a gate.

    **A guard is a tuple of alternatives and any one of them admits**
    ([#306](https://github.com/aseeber/PyFiji/issues/306)), because
    `arg.equals("install") || arg.equals("install2")` is one branch condition and not two.
    A single `kind:literal` string is still accepted so that a caller — or a test — can ask
    about one alternative on its own; `_edges` never produces one.
    """
    if guard is None:
        return True
    if not isinstance(guard, str):
        return any(_admits_one(one, arg) for one in guard)
    return _admits_one(guard, arg)


def _admits_one(guard: str, arg: str) -> bool:
    """One `kind:literal` alternative of a guard, against one row's argument."""
    kind, _, literal = guard.partition(":")
    if kind == "equals":
        return literal == arg
    if kind == "equalsIgnoreCase":
        return literal.lower() == arg.lower()
    if kind == "startsWith":
        return arg.startswith(literal)
    if kind == "contains":
        return literal in arg
    return True


_TRANSCRIBED: dict[tuple[str, str], bool] = {}


def transcribed(node: tuple[str, str]) -> bool:
    """Has PyFiji built this ij1 method, other than as a refusal?

    `claim_audit.transcribes` is the owner of that question — it indexes the class off the
    module named after it and excludes a `def` whose whole body is a refusal. Imported lazily
    because it parses every module under `src/pyfiji`, which the other four readings do not
    need and `--check` should not pay for when the tree is absent.

    **This is the boundary `sealed` used until [#193](https://github.com/aseeber/PyFiji/issues/193)
    and it is the wrong one**, kept because `--delta` prices the replacement against it. It answers
    for one `def` and `sealed` needs *"built, and everything it needs"* — which is why it sealed on
    `FileSaver.saveAsTiff` and deleted the witness this map leads with. `barrier` below is the
    boundary now; this one has no caller but the delta.
    """
    if node not in _TRANSCRIBED:
        import claim_audit as ca

        klass, method = node
        _TRANSCRIBED[node] = ca.transcribes(klass.rsplit(".", 1)[1],
                                            None if method == "<init>" else method)
    return _TRANSCRIBED[node]


_BARRIER: dict[tuple[str, str], bool] = {}


def barrier(node: tuple[str, str]) -> bool:
    """Has PyFiji built this ij1 method **and everything it needs**? — #193's boundary.

    `tools/port_barrier.py` owns it and its docstring is the ruling. The short of it: a
    transcribed method is a barrier only if no `NotTranscribed` is reachable from the
    corresponding Python function, over PyFiji's own call graph, and a method whose Python side
    cannot be resolved is a **counted** third answer rather than a silent barrier.

    A boundary is a place the walk stops. `transcribed` above stops at places that are not
    closed; this stops only where the port really does answer, so the `Tiff...` witness survives.
    """
    built = _BARRIER.get(node)
    if built is None:
        import port_barrier as pb

        klass, method = node
        built = _BARRIER[node] = pb.barrier(klass.rsplit(".", 1)[1], method) == "built"
    return built


# --------------------------------------------------------------------------- the population

def rows(effects: pathlib.Path = EFFECTS) -> list[dict[str, str]]:
    """The 424 rows of the effect reference, every one with a class and an argument.

    The same population `macro_fork` reads, so the two tools' arm readings are comparable, and
    it needs no PyFiji boot — this tool is a reading of ij1, not of the port.
    """
    with effects.open(encoding="utf-8", newline="") as handle:
        return [row for row in csv.DictReader(handle, delimiter="\t")
                if not row["label"].startswith("#")]


# --------------------------------------------------------------------------- the readings

def calibrate(tree: Tree, population: list[dict[str, str]] | None = None
              ) -> list[dict[str, str]]:
    """One line per `(mechanism, reading)`: how many rows reach it, and how many are ruled out.

    The `sealed` reading is computed and **not** pinned by `--check`: it asks what PyFiji has
    built, so its number moves every time the port lands a module, and a ratchet that fires for
    someone else's reason teaches a session to re-pin without reading. What is pinned about
    `sealed` are the three things that do not drift — `SEALED_KEEPS`, the second reading against
    the port's own refusal rulings, and the inequality saying this reading is flatter than the
    boundary #193 replaced.
    """
    population = rows() if population is None else population
    known = {r["klass"] for r in population if r["klass"] in tree.paths}
    closure = {k: tree.class_reach(k) for k in sorted(known)}
    out: list[dict[str, str]] = []
    mechanisms = sorted(SITES)
    eligible_rows = [r for r in population if r["klass"] in tree.paths]
    # The walk does not depend on the mechanism, so it is read once per `(row, reading)` and
    # asked every mechanism's sites, rather than once per `(mechanism, reading, row)`. A
    # mechanism is reached iff any of its sites is in the walk, which is `witness`'s own `hit`.
    walked: dict[str, dict[str, int]] = {m: {} for m in mechanisms}
    if mechanisms:
        for reading in READINGS:
            if reading in ("name", "class"):
                continue
            reaches = dict.fromkeys(mechanisms, 0)
            for row in eligible_rows:
                dist = tree.walk(row["klass"], row["arg"], guards=reading != "method",
                                 sealed=reading == "sealed", partial=reading == "partial")
                for mechanism in mechanisms:
                    if any(site in dist for site in SITES[mechanism]):
                        reaches[mechanism] += 1
            for mechanism in mechanisms:
                walked[mechanism][reading] = reaches[mechanism]
    for mechanism in mechanisms:
        owners = {site for site, _ in SITES[mechanism]}
        counts: dict[str, int] = {}
        for reading in READINGS:
            if reading == "name":
                counts[reading] = sum(bool(tree.named_by(r["klass"], mechanism))
                                      for r in eligible_rows)
            elif reading == "class":
                counts[reading] = sum(bool(closure[r["klass"]] & owners) for r in eligible_rows)
            else:
                counts[reading] = walked[mechanism][reading]
        eligible = len(eligible_rows)
        for reading in READINGS:
            out.append({"mechanism": mechanism, "reading": reading,
                        "reaches": str(counts[reading]),
                        "ruled_out": str(eligible - counts[reading]),
                        "of_rows": str(eligible)})
    return out


def render(calibration: list[dict[str, str]]) -> str:
    header = ["mechanism", "reading", "reaches", "ruled_out", "of_rows"]
    lines = ["\t".join(header)]
    lines += ["\t".join(row[k] for k in header) for row in calibration]
    return "\n".join(lines) + "\n"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load(path: pathlib.Path = ASSET) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


# --------------------------------------------------------------------------- the reports

def _spell(path: list[tuple[tuple[str, str], int]]) -> str:
    return " > ".join(f"{klass.rsplit('.', 1)[1]}.{method}"
                      + (f":{lineno}" if lineno else "")
                      for (klass, method), lineno in path)


def report(calibration: list[dict[str, str]]) -> str:
    out = ["== mechanism reach: six readings of one question, and none of them is a measurement =="]
    width = max(len(m) for m in SITES)
    out.append(f"\n  {'mechanism':{width}}  " + "  ".join(f"{r:>8}" for r in READINGS)
               + f"     (rows ruled out, of {calibration[0]['of_rows']})")
    per = collections.defaultdict(dict)
    for row in calibration:
        per[row["mechanism"]][row["reading"]] = row["ruled_out"]
    for mechanism in sorted(per):
        out.append(f"  {mechanism:{width}}  "
                   + "  ".join(f"{per[mechanism][r]:>8}" for r in READINGS))
    out.append("\n  a reading that rules nothing out has answered nothing. `class` is the whole "
               "tree because ij1")
    out.append(f"  has one strongly-connected component of {SCC_SIZE} classes with "
               f"{SCC_MEMBER} inside it.")
    out.append("\n  NOT a verdict, and no query can be one: `ContrastAdjuster` backs three rows, "
               "#150 read its")
    out.append("  authored answer as zero, and every reading here reports a path at depth three.")
    return "\n".join(out)


def delta(tree: Tree, population: list[dict[str, str]] | None = None
          ) -> list[dict[str, object]]:
    """What #193's boundary changed, per mechanism and per row.

    Both walks over the same population: `transcribed`, the boundary `sealed` had, against
    `barrier`, the boundary it has. A row **gains** when the old boundary sealed on a method whose
    Python side still refuses -- which is the defect -- and **loses** when the new one seals on a
    method the old one did not credit, which cannot happen and is asserted rather than assumed.
    """
    population = rows() if population is None else population
    out: list[dict[str, object]] = []
    for mechanism in sorted(SITES):
        gained, lost = [], []
        for row in population:
            klass, arg = row["klass"], row["arg"]
            if klass not in tree.paths:
                continue
            was = tree.witness(klass, arg, mechanism, sealed=True, boundary=transcribed)
            now = tree.witness(klass, arg, mechanism, sealed=True, boundary=barrier)
            if was is None and now is not None:
                gained.append(row["label"])
            elif was is not None and now is None:
                lost.append(row["label"])
        out.append({"mechanism": mechanism, "gained": gained, "lost": lost})
    return out


def report_delta(tree: Tree, population: list[dict[str, str]] | None = None) -> str:
    """#157's criterion, for #157's reason: the delta named before the calibration moves."""
    population = rows() if population is None else population
    moved = delta(tree, population)
    out = ["== what #193's boundary changed in the `sealed` reading ==", "",
           "  `transcribed` sealed at any ij1 method PyFiji has a `def` for. `barrier` seals only",
           "  where nothing behind that `def` refuses. So rows are **gained**: a boundary that was",
           "  not closed stops closing the walk early.", ""]
    width = max((len(str(m["mechanism"])) for m in moved), default=0)
    for row in moved:
        gained, lost = row["gained"], row["lost"]                # type: ignore[index]
        out.append(f"  {row['mechanism']!s:<{width}}  +{len(gained):<4} "
                   f"{'-' + str(len(lost)) if lost else '  '}")
    out.append("")
    for row in moved:
        gained = row["gained"]                                    # type: ignore[index]
        if not gained:
            continue
        out.append(f"  {row['mechanism']} gains {len(gained)}:")
        shown = sorted(gained)
        out += [f"    {name!r}" for name in shown[:12]]
        if len(shown) > 12:
            out.append(f"    ... and {len(shown) - 12} more")
    losses = [(row["mechanism"], row["lost"]) for row in moved if row["lost"]]
    if losses:
        out += ["", "  AND SOMETHING WAS LOST, which the derivation says cannot happen -- a barrier",
                "  that is stricter than `transcribed` can only ever seal in fewer places:"]
        for mechanism, lost in losses:
            out.append(f"    {mechanism}: {sorted(lost)}")       # type: ignore[arg-type]
    else:
        out += ["", "  Nothing lost, in either direction of the reading: the new boundary is a "
                "subset of the old one,",
                "  so no row can stop reaching a mechanism it reached before."]
    return "\n".join(out)


def report_witness(tree: Tree, label: str) -> str:
    """One row's candidate citation per mechanism, with the hop count in front of each.

    The hop count is printed because it is the only thing that separates a citation from a
    tautology, and printing it is as far as this tool will go: `Tiff...` reaches
    `ij.io.SaveDialog` in three hops through `FileSaver.getPath` and the toolbar's macro-tool
    slots in fourteen through `CurveFitter` and the macro interpreter. A reader can see which
    is which; **no threshold can**, which is why there is no threshold here. #150's
    `ContrastAdjuster` sits at three.
    """
    matches = [r for r in rows() if r["label"] == label]
    if not matches:
        near = sorted(r["label"] for r in rows() if label.strip().lower() in r["label"].lower())
        return (f"no row labelled {label!r} in the effect reference"
                + (f"; did you mean {near[:6]}?" if near else ""))
    row = matches[0]
    out = [f"== {row['label']!r} -- {row['klass']}({row['arg']!r}), tier {row['tier']} ==",
           "",
           "  CANDIDATE CITATIONS, not verdicts. Every hop is a call on the line it names;",
           "  whether reaching the site stops this row is authored, per row, and this tool",
           "  cannot supply it. See the module docstring's ContrastAdjuster case for why.",
           "  The number is hops. Read it: three through the row's own helper is a citation,",
           "  fourteen through the macro interpreter is the tautology this tool is about."]
    lost = []
    for mechanism in sorted(SITES):
        path = tree.witness(row["klass"], row["arg"], mechanism)
        if path is None:
            out.append(f"\n   -   {mechanism}")
            out.append("       no path on this arm")
            continue
        if tree.witness(row["klass"], row["arg"], mechanism, sealed=True) is None:
            lost.append(mechanism)
        out.append(f"\n  {len(path) - 1:>2}   {mechanism}")
        out.append(f"       {_spell(path)}")
    if lost:
        out.append(f"\n  the `sealed` reading loses {len(lost)} of these witnesses "
                   f"({', '.join(sorted(lost))}),")
        out.append("  because every hop on the way is a **barrier**: transcribed, and nothing "
                   "behind it refuses.")
        out.append("  `python tools/port_barrier.py --method <Class>.<method>` says which, and "
                   "why.")
    else:
        out.append("\n  the `sealed` reading keeps every one of these, so nothing on any of these "
                   "arms is a")
        out.append("  barrier -- each has a refusal, or a dispatch `port_barrier` cannot follow, "
                   "behind it.")
    return "\n".join(out)


# --------------------------------------------------------------------------- the check

def findings(tree: Tree | None = None) -> tuple[list[str], bool]:
    """Every complaint, and whether the calibration was re-derived.

    Split out of `check` by [#193](https://github.com/aseeber/PyFiji/issues/193), which added
    three clauses and needed them readable by a test rather than inferable from an exit code.
    Only the split is new: the clauses below are #166's, unchanged, and
    [#214](https://github.com/aseeber/PyFiji/issues/214) is the ticket for tagging them -- most
    still open with prose rather than a tag, so `check_clauses` reports them untagged and it is
    right to.
    """
    findings: list[str] = []
    import command_survey as cs

    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    for missing in sorted(declared - set(SITES)):
        findings.append(f"MECHANISM_NAMES declares {missing!r} and SITES gives it no site in ij1, "
                        f"so this reading is silently blind to it")
    for orphan in sorted(set(SITES) - declared):
        findings.append(f"SITES names {orphan!r}, which MECHANISM_NAMES no longer declares -- "
                        f"the mechanism was paid or renamed; retire the site set with it")

    population = rows()
    # The label is a key **in this file** -- 424 labels for 424 rows, because it measures a
    # command and carries its paths as a column -- which is why `by_label` below is safe here
    # and would not be over `command-inventory.tsv`. [#165](
    # https://github.com/aseeber/PyFiji/issues/165) is the ticket that found that asymmetry the
    # hard way and [#192](https://github.com/aseeber/PyFiji/issues/192) owns the sweep; one line
    # of arithmetic is the whole cost of not repeating it. `Reset... ` and `Reset...` are two
    # rows on two classes, so the check is not academic.
    if len({r["label"] for r in population}) != len(population):
        repeated = sorted(l for l, n in collections.Counter(
            r["label"] for r in population).items() if n > 1)
        findings.append(f"the label is not a key in the effect reference any more: {repeated} -- "
                        f"every join in this tool is on it")
    if not TREE.exists():
        if not ASSET.exists():
            findings.append(f"no tree at {TREE.relative_to(ROOT).as_posix()} and no asset at "
                            f"{ASSET.relative_to(ROOT).as_posix()}; nothing to check")
        else:
            text = ASSET.read_text(encoding="utf-8")
            if digest(text) != DIGEST:
                findings.append(f"asset digest {digest(text)} != pinned {DIGEST}")
            if len(load()) != len(SITES) * len(READINGS):
                findings.append(f"the calibration has {len(load())} lines, expected "
                                f"{len(SITES) * len(READINGS)}")
        return findings, False

    tree = Tree() if tree is None else tree

    # ---- every site is a place the tree really has
    for mechanism, sites in sorted(SITES.items()):
        for klass, method in sorted(sites):
            if klass not in tree.paths:
                findings.append(f"{mechanism!r}: no class {klass} in the tree")
            elif method != "<init>" and method not in tree.own[klass]:
                findings.append(f"{mechanism!r}: {klass} declares no method {method!r}")

    ambiguous = tuple(sorted(k for k, v in tree.by_simple.items() if len(v) > 1))
    if ambiguous != AMBIGUOUS:
        findings.append(f"ij1's ambiguous simple names are {ambiguous}, AMBIGUOUS pins "
                        f"{AMBIGUOUS} -- `_resolve` takes a coin on each, so a new one needs "
                        f"reading before it is pinned")

    # ---- the blob, which is the whole of why the `class` reading is a tautology
    components = tree.scc()
    if not components or len(components[0]) != SCC_SIZE:
        findings.append(f"the giant strongly-connected component is "
                        f"{len(components[0]) if components else 0} classes, SCC_SIZE pins "
                        f"{SCC_SIZE} -- if ij1 has stopped being a blob, re-read the ruling")
    elif SCC_MEMBER not in components[0]:
        findings.append(f"{SCC_MEMBER} is no longer in the giant component; the ruling rests on "
                        f"it being the hub every reading transits")
    back: dict[str, set[str]] = collections.defaultdict(set)
    for src, targets in tree.mentions.items():
        for target in targets:
            back[target].add(src)
    control = tree.class_reach(SCC_MEMBER) & _reach(back, SCC_MEMBER)
    if components and control != set(components[0]):
        findings.append(f"the free control disagrees with the component walk: "
                        f"{SCC_MEMBER}'s mutual reachability is {len(control)} classes and the "
                        f"walk's giant component is {len(components[0])}. They are the same set "
                        f"by definition, so one of the two walks is wrong -- this control exists "
                        f"because the first draft of the other one was")

    # ---- the citations that must keep deriving (#150 wrote four; #620 left one)
    by_label = {r["label"]: r for r in population}
    for label, (mechanism, hop) in sorted(DERIVES.items()):
        row = by_label.get(label)
        if row is None:
            findings.append(f"DERIVES names {label!r}, which the effect reference no longer holds")
            continue
        path = tree.witness(row["klass"], row["arg"], mechanism)
        if path is None:
            findings.append(f"{label!r} no longer reaches {mechanism!r} on its own arm; #150 "
                            f"cited it by hand and the walk agreed -- read which is wrong now")
        elif hop not in [node for node, _line in path]:
            findings.append(f"{label!r} reaches {mechanism!r} without passing "
                            f"{hop[0]}.{hop[1]}, which is the hop the citation turns on: "
                            f"{_spell(path)}")

    # ---- and the one that must keep disagreeing
    for klass, (backs, authored) in sorted(GROUND_TRUTH.items()):
        mine = [r for r in population if r["klass"] == klass]
        if len(mine) != backs:
            findings.append(f"{klass} backs {len(mine)} reference rows, GROUND_TRUTH pins {backs}")
        reaching = 0
        for row in mine:
            dist = tree.walk(row["klass"], row["arg"], guards=True)
            reaching += any(site in dist for site in QUESTION_SITES)
        if klass == "ij.plugin.frame.ContrastAdjuster" and reaching == authored:
            findings.append(f"{klass}: the walk now reproduces #150's authored {authored} of "
                            f"{backs}. That is the claim this tool rests on failing -- a "
                            f"reachability reading is not supposed to be able to. Read why "
                            f"before repinning: it is either a real advance or a lost edge")

    # ---- the sealed reading keeps the witness this map leads with (#193, retiring SEALED_LOSES)
    if SEALED_KEEPS is not None:
        label, mechanism = SEALED_KEEPS
        row = by_label.get(label)
        if row is None:
            findings.append(f"sealed-keeps: SEALED_KEEPS names {label!r}, which the effect reference "
                         f"no longer holds")
        else:
            open_path = tree.witness(row["klass"], row["arg"], mechanism)
            shut = tree.witness(row["klass"], row["arg"], mechanism, sealed=True)
            if open_path is None:
                findings.append(f"sealed-keeps: {label!r} no longer reaches {mechanism!r} even "
                             f"unsealed, so the witness this pin is about has gone for another "
                             f"reason -- read `--witness {label!r}` before touching the boundary")
            elif shut is None:
                findings.append(f"sealed-keeps: the `sealed` reading has gone back to losing {label!r}'"
                             f"s {mechanism!r} witness. #193's boundary seals over PyFiji's own "
                             f"call graph so that it does not; either `port_barrier` now calls a "
                             f"node on that witness a barrier -- the hop before the site is the "
                             f"one to read, `--witness {label!r}` spells the whole path -- or the "
                             f"port has built {mechanism!r} and this pin moves to another host, "
                             f"as it did at #545 and #655. The two names this sentence carried "
                             f"until #655 were `FileSaver.saveAsTiff` and `ij.io.SaveDialog`, "
                             f"which were the first host's and had been wrong for four moves")
            elif _spell(shut) != _spell(open_path):
                findings.append(f"sealed-keeps: {label!r}'s sealed witness is {_spell(shut)} and its "
                             f"unsealed one is {_spell(open_path)}. #193 measured them identical -- "
                             f"a boundary that reroutes the citation is not the same claim")

    # ---- #193's second, independent reading: PyFiji's own refusals against this walk
    #
    # The two share no input but the port's tree. `sealed` says *"this row's arm cannot reach that
    # mechanism, because the port answers everything on the way"*; `MECHANISM_GAPS` is PyFiji
    # telling a user *"this row waits on that mechanism"*, written by hand by whoever built the
    # arm. A row the walk rules out and the port says is waiting is a contradiction, and it is the
    # finding whichever of the two is wrong.
    #
    # Under the boundary #193 replaced, **two** of the seventeen contradicted: `Tiff...` and
    # `Magic Montage Tools`. The ticket knew about the first. Nothing had ever asked the second.
    try:
        live = cs.live_refusals()
    except Exception as problem:                                 # pragma: no cover - boot guard
        # unfireable: the boot guard, and named rather than left for a future reader to rediscover.
        # `live_refusals` boots `pyfiji.ij1.executer`, and every test that reaches this line has
        # already imported `command_survey` at module scope and booted it. It is a guard rather than
        # a bare call because a traceback here would land where a finding belongs -- `check_sweep`
        # reads a traceback as nobody's declaration -- and `check_clauses` calls it a guaranteed
        # survivor, correctly. `port_barrier`'s import guard is the same shape for the same reason.
        findings.append(f"second-reading: `command_survey.live_refusals` will not boot, so the "
                     f"port's own refusal rulings cannot be read against this walk: {problem}")
        live = {}
    contradicted, unnamed = [], []
    for gap_label, sentence in sorted(live.items()):
        named = cs.mechanism_named(sentence)
        if named is None:
            unnamed.append(gap_label)
            continue
        row = by_label.get(gap_label)
        if row is None or row["klass"] not in tree.paths or named not in SITES:
            continue
        if tree.witness(row["klass"], row["arg"], named, sealed=True) is None:
            contradicted.append((gap_label, named))
    if contradicted:
        findings.append(f"second-reading: {len(contradicted)} row(s) the port says are waiting on a "
                     f"mechanism, which the `sealed` walk rules out: "
                     f"{[f'{l} -> {m}' for l, m in contradicted]}. One of the two is wrong and "
                     f"the disagreement is the finding -- #193 left this at zero of "
                     f"{len(live)}")
    if unnamed:
        findings.append(f"second-reading: {len(unnamed)} live refusal(s) name a mechanism "
                     f"`MECHANISM_NAMES` does not declare, so this reading cannot see them: "
                     f"{unnamed}")

    # ---- and the ruling #193 turned into a rule with no exception
    #
    # #166's §4: *a static walk's apparent discrimination is a measure of its own incompleteness*.
    # `sealed` was the one reading that escaped it, and #193 measured the escape as the defect: a
    # boundary that sealed where the port still refuses. Sealed correctly, `sealed` spreads across
    # the mechanisms by about as much as `guarded` does, and sealed at `transcribed` it
    # spreads by hundreds. Asserted as an **inequality** rather than a count, like
    # `partial > guarded` next door, so it survives the port landing a module.
    #
    # **Over `SITES` minus `NARROW`, and [#305](https://github.com/aseeber/PyFiji/issues/305) is
    # why.** `max - min` cannot tell a boundary that sharpens the reading from a mechanism that
    # was never broad: the barrier reading is 358 rows for fifteen of the nineteen and 359, 361,
    # 362 for three more, and `ImageJ.quit`'s **1** drags `min` down by 357 without a single
    # edge having moved. Measured, both boundaries, in the ticket's comment. Excluding it is not
    # a weakening: `NARROW` is pinned by name and re-derived from the calibration below, so a
    # second narrow mechanism is a finding rather than a silent exemption.
    broad = sorted(set(SITES) - set(NARROW))
    # Batch 23 (`B23-1` / #650): a spread across broad mechanisms (`max - min`) is identically
    # 0 for every boundary once fewer than two broad mechanisms remain (`len(broad) < 2`), so
    # gate the spread inequality on having at least two broad mechanisms to compare.
    if len(broad) >= 2:
        reach = {}
        for boundary in (transcribed, barrier):
            per = []
            for mechanism in broad:
                per.append(sum(1 for r in population if r["klass"] in tree.paths
                               and tree.witness(r["klass"], r["arg"], mechanism, sealed=True,
                                                boundary=boundary) is not None))
            reach[boundary] = max(per) - min(per)
        if reach[barrier] >= reach[transcribed]:
            findings.append(f"discrimination: sealing at the barrier spreads the {len(broad)} "
                         f"broad mechanisms by "
                         f"{reach[barrier]} rows and sealing at `transcribed` by "
                         f"{reach[transcribed]}. #193's whole result is that the discrimination was "
                         f"the incompleteness: fixing the boundary should *flatten* the reading, "
                         f"not sharpen it. Read which boundary moved")


    # ---- the three completions, so `partial` has a documented cause
    ctors = sum(1 for spans in tree.spans.values() if any(s[0] == "<init>" for s in spans))
    if ctors != CONSTRUCTORS:
        findings.append(f"{ctors} classes have a constructor span, CONSTRUCTORS pins "
                        f"{CONSTRUCTORS}")
    inline = sum(1 for spans in tree.spans.values() for s in spans
                 if s[4] is not None and "(" in s[4])
    if inline != ONE_LINERS:
        findings.append(f"{inline} one-line method bodies call out, ONE_LINERS pins {ONE_LINERS}")
    inexact = {r["klass"] for r in population if r["klass"] in tree.lines
               and not mf.entry_methods(tree.lines[r["klass"]])}
    if len(inexact) != ENTRY_INEXACT:
        findings.append(f"{len(inexact)} row-backing classes have no signature-matching entry, "
                        f"ENTRY_INEXACT pins {ENTRY_INEXACT}: {sorted(inexact)}")
    from_base = {k for k in inexact if not any(n in tree.own[k] for n in ENTRY_FALLBACK)}
    if len(from_base) != ENTRY_FROM_BASE:
        findings.append(f"{len(from_base)} row-backing classes declare no `run` or `setup` at all "
                        f"and take the inherited entry, ENTRY_FROM_BASE pins {ENTRY_FROM_BASE}: "
                        f"{sorted(from_base)}")
    if not all(k.startswith("ij.plugin.frame.") for k in inexact):
        findings.append(f"a class outside `ij.plugin.frame` now has no signature-matching entry: "
                        f"{sorted(k for k in inexact if not k.startswith('ij.plugin.frame.'))} -- "
                        f"the fallback was reasoned about for PlugInFrames only")
    unseeded = sorted({r["klass"] for r in population
                       if r["klass"] in tree.lines and not tree.entries(r["klass"])})
    if unseeded:
        findings.append(f"{len(unseeded)} row-backing class(es) get no seed at all, so every "
                        f"mechanism reads as unreachable for them for the wrong reason -- a "
                        f"filter in the walk has become a silence in the output: {unseeded}")

    # ---- the calibration reproduces
    calibration = calibrate(tree, population)
    fresh = render(calibration)
    by_reading: dict[str, dict[str, int]] = collections.defaultdict(dict)
    for row in calibration:
        by_reading[row["reading"]][row["mechanism"]] = int(row["ruled_out"])
    if set(by_reading.get("class", {}).values()) - {0}:
        findings.append(f"the `class` reading now rules something out: "
                        f"{ {m: n for m, n in by_reading['class'].items() if n} } -- the ruling "
                        f"that there is no transitive half rests on it ruling out nothing")
    #: Both of these `{}` defaults are CLAIMS, and `join_keys.MISSES` holds the reason and the
    #: pin (#227). A missing `partial` empties `worse`; a missing `guarded` answers 0 for every
    #: mechanism so nothing is ever `<=` it and `worse` is empty for the second reason. Either
    #: way the clause below goes quiet and the run reads as though the comparison HELD. Unlike
    #: the `class` reading three lines up, whose empty default makes its clause fire, these two
    #: are caught today only by the re-derivation clause further down -- a different subject.
    #
    # **Split by `NARROW` since #305**, because the two halves are different claims and only one
    # of them is #166's. A broad mechanism must move: an incomplete walk looks more
    # discriminating than a complete one, so `partial` rules out strictly more. A mechanism the
    # graph pins to its own row cannot move, and asserting `partial == guarded` for it is a
    # *stronger* statement than the inequality was -- it says the completions bought exactly
    # nothing there, which is why the exemption is safe.
    of_rows = max((int(row["of_rows"]) for row in calibration), default=0)
    narrow = {m for m in SITES
              if by_reading.get("guarded", {}).get(m, 0) >= of_rows - NARROW_REACH}
    if narrow != set(NARROW):
        findings.append(f"NARROW pins {sorted(NARROW)} and the calibration derives "
                        f"{sorted(narrow)} -- a mechanism the graph pins to a single row is "
                        f"exempt from two of this tool's inequalities, so the set is pinned in "
                        f"both directions and this is the direction that fired")
    worse = {m for m, n in by_reading.get("partial", {}).items()
             if m not in narrow and n <= by_reading.get("guarded", {}).get(m, 0)}
    if worse:
        findings.append(f"the `partial` reading no longer rules out more than `guarded` on "
                        f"{sorted(worse)} -- the finding is that an *incomplete* walk looks more "
                        f"discriminating than a complete one, and that is what these two columns "
                        f"are for")
    unmoved = {m for m in narrow
               if by_reading.get("partial", {}).get(m) != by_reading.get("guarded", {}).get(m)}
    if unmoved:
        findings.append(f"{sorted(unmoved)} is NARROW -- pinned to a single row, so the walk's "
                        f"three completions must buy exactly nothing there -- and `partial` and "
                        f"`guarded` now disagree. Either the mechanism stopped being narrow or a "
                        f"completion started reaching it, and both are readings")
    if ASSET.exists():
        text = ASSET.read_text(encoding="utf-8")
        if digest(text) != DIGEST:
            findings.append(f"asset digest {digest(text)} != pinned {DIGEST}; re-run "
                            f"tools/mechanism_reach.py --write and commit both")
        if fresh != text:
            findings.append("re-deriving the calibration does not reproduce the committed asset")
    else:
        findings.append(f"no asset at {ASSET.relative_to(ROOT).as_posix()}; run --write")

    return findings, True


def check(quiet: bool = False) -> int:
    """The calibration, the vocabulary and the two ground truths -- and its refusal to rule."""
    found, rederived = findings()
    if not quiet:
        _say(found, rederived=rederived)
    return 1 if found else 0


def _say(findings: list[str], *, rederived: bool) -> None:
    for finding in findings:
        print(finding)
    print(f"\n{len(findings)} finding(s)")
    print("checked the vocabulary, the sites, the blob, the citation that derives and the "
          "one that does not,")
    print("the calibration's digest, and #193's three: the witness `sealed` must keep, the port's "
          "own refusal")
    print("rulings read against this walk, and the inequality saying a correct boundary flattens "
          "this reading.")
    if not rederived:
        # **Its own line, at the start of a line, tagged** (#228). This sentence used to be
        # appended to the tail of the paragraph above, where neither a reader nor a sweep
        # would find it -- and it fires only where `build/ij1src` is absent, so on a box that
        # unpacked the tarball it is invisible in both places at once. That pair is the whole
        # argument for reading the omission off the **run** rather than off a table.
        print("DECLINED rederive: no ij1 source tree at "
              f"{TREE.relative_to(ROOT).as_posix()}, so the calibration was checked against "
              "its pinned digest and not re-derived; unpack build/ij1src/ij154p.tar.gz")
    print("NOT checked, and not checkable by any query: whether a row is *gated*. #150 read "
          "ContrastAdjuster's")
    print("three rows as reaching nothing and every reading here reports a path -- the site is "
          "guarded by state,")
    print("and a call graph cannot see state. The verdict is authored inside the mechanism's own "
          "ticket.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--witness", metavar="LABEL",
                        help="candidate citations for one row of the effect reference")
    parser.add_argument("--check", action="store_true",
                        help="vocabulary, sites, the blob, the ground truths, the digest")
    parser.add_argument("--delta", action="store_true",
                        help="what #193's boundary changed in `sealed`, per mechanism and row")
    parser.add_argument("--write", action="store_true", help="re-derive the calibration")
    args = parser.parse_args(argv)

    if args.check:
        return check()
    if not TREE.exists():
        if args.witness or args.write or args.delta:
            print(f"no ij1 source tree at {TREE.relative_to(ROOT).as_posix()}; unpack "
                  f"build/ij1src/ij154p.tar.gz -- the same tree tools/macro_fork.py --write and "
                  f"tools/dicom_dictionary.py --write want, and it is untracked on purpose")
            return 1
        print(report(load()))
        return 0
    tree = Tree()
    if args.write:
        text = render(calibrate(tree))
        ASSET.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {ASSET.relative_to(ROOT).as_posix()}: "
              f"{len(SITES)} mechanisms x {len(READINGS)} readings")
        print(f"digest {digest(text)}")
        return 0
    if args.delta:
        print(report_delta(tree))
        return 0
    if args.witness:
        print(report_witness(tree, args.witness))
        return 0
    print(report(calibrate(tree)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
