"""The 36 sample images: fetch them once, then verify them anywhere.

    python tools/samples_survey.py --fetch
    python tools/samples_survey.py --check
    python tools/samples_survey.py --check --fiji-dir <a Fiji install>

`Cache Sample Images ` is the one `File ▸ Open Samples` row that puts bytes on disk,
and #48's problem is that its observable is empty — nothing about the running Fiji
changes when you click it except a directory filling up. So the row is evidenced by
its *result*: `--fetch` runs PyFiji's own transcription of `cacheSampleImages`
(`ij/plugin/URLOpener.java:152-183`) and writes
`docs/wayfinder/open-samples-digests.tsv` — label, argument, URL, byte count and
SHA-256 for all 36. Findings in `docs/wayfinder/open-samples.md`.

**Needs the network exactly once.** After `--fetch`, the digest table is committed and
`--check` runs offline against the bytes in `build/`, which git ignores. 63.0 MiB —
measured, 66,067,704 bytes, not the 24.1 MB three tickets claim — against the tracked
content `TRACKED_BYTES` records is why the bytes themselves are not tracked; ADR 0012
refused a 15.1 MB dependency on the same arithmetic, and these are larger than that.
(~~*"several times the repository"*~~, and before that ~~*"eleven times"*~~ at #48's
5.8 MiB. Both were false by [#630](https://github.com/aseeber/PyFiji/issues/630), where
`TRACKED_BYTES` passed 56.6 MB and the ratio reached **1.17**. Dropping the digits at #48
left the *magnitude* in place and it went stale the same way; the two measured figures are
written here and no multiple is.)

NO FIJI ANYWHERE IN HERE, WHICH IS NEW
--------------------------------------
Every other `*_survey.py` in this directory reads back a TSV that a Fiji-side script
wrote. This one has no counterpart in `tools/*_reference.js`, because there is nothing
to measure *inside* Fiji: the names come from PyFiji's own menu tables (#47 put the
submenu on screen), the URLs from the `images.location` preference, and the bytes from
the same public hosts Fiji fetches them from. `--fiji-dir` is the one place a Fiji
enters, and it is a **cross-check** rather than a source — see below.

WHY `--fiji-dir` HAS NO DEFAULT
------------------------------
The team's install left a full `samples/` directory behind when #43's effect reference
clicked this row, so those 36 files are an independent copy of what **ij1's own** row
produced — worth diffing a fresh fetch against, because a file that changed upstream is
much cheaper to find here than later, as an unexplained pixel-digest mismatch in a row
that is otherwise correct.

No default, for two reasons that are not the redaction sweep — `CLAUDE.md` already names
the install root, so the path is no secret. First, a **cross-check source should be named
by whoever runs it**: this pane compares against whatever install you point it at, and a
baked-in path would quietly compare against nothing on any other machine. Second, an
omitted cross-check must not read as a passing one, so with no flag the pane prints *not
run* and says in those words that this is an omission. With the flag, anything short of
36/36 exits non-zero — absences included, which it did not until a review noticed
`return 1 if differ else 0` letting a `0/36` run pass.

`--fetch` DELIBERATELY RE-DOWNLOADS
----------------------------------
`cacheSampleImages` has no existence check, so a second `--fetch` pulls all 63.0 MiB
again. That is ij1's behaviour and ADR 0005 makes it the target. The *test* fixture
tops up only what is missing, using `fetch` below rather than the transcription, and
says so — repairing a build tree is not the same act as clicking the row.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
BUILD = ROOT / "build"
SAMPLES = BUILD / "samples"

MENU = WAYFINDER / "open-samples-menu.tsv"
QUIRKS = WAYFINDER / "open-samples-quirks.tsv"
DIGESTS = WAYFINDER / "open-samples-digests.tsv"
DIGESTS_ENV = WAYFINDER / "open-samples-digests-env.tsv"

COLUMNS = ("label", "argument", "url", "file", "bytes", "sha256")

#: `tools/check_sweep.py` reads this (#228). One entry per comparison this `--check` can
#: decline, as `<tag>: <what is not compared, and what would restore it>`. The run prints
#: `DECLINED <tag>` where it happens, so the sweep reads the omission off the run.
DECLINES = (
    "samples: the install's own samples/ against this table -- pass --fiji-dir",
)

#: The tracked size of this repository, in bytes, and the one place it is written down.
#:
#: **It is a denominator, and it had gone stale in seven places before
#: [#58](https://github.com/aseeber/PyFiji/issues/58) noticed.** Every "committed X because
#: it is nothing against the repository" argument this project has made divides by it —
#: ADR 0012's 261 KB of TIFF specimens, its refusal of 15.1 MB of Pillow, #48's refusal to
#: commit 63.0 MiB of samples, and ADR 0015's nine at 606.2 KiB. #48 measured **5.8 MiB**
#: and seven documents copied the figure; by #58 the tree was **7.67 MiB** and the *derived*
#: multiple ("eleven times the repository") was wrong with it. #60 took it to
#: **8.19 MiB**.
#:
#: So the figure lives here, `tracked_bytes()` re-measures it, and both
#: `tests/test_tracked_size.py` and a **pre-commit hook** fail when the two drift more than
#: `TRACKED_TOLERANCE`. That is `CONTEXT.md`'s thirty-second caution applied to itself: a
#: deferral needs a trigger that fires, and prose next to a number is not one.
#: `tools/tracked_size.py` is the mechanism and the argument for its shape.
#:
#: **And it fired, at [#60](https://github.com/aseeber/PyFiji/issues/60)** — the first time
#: since #58 built it. That ticket's references add ~545 KB (a 4620-row arrow sweep at
#: 218 KB, the 23.7 KB shipped advance table, and four smaller panes), a 6.8% move against a
#: 5% tolerance, and the suite went red on this assertion alone. Worth recording that the
#: trigger worked rather than only that the number changed: nothing else in the run would
#: have noticed, and a stale denominator is what #58 spent a ticket undoing.
#:
#: **It fired again at [#61](https://github.com/aseeber/PyFiji/issues/61)**, at 8.69 MiB —
#: a 6.0% move, mostly prose: a 962-line test file, a 574-line Nashorn probe, a findings
#: document and three small measurement panes. Two things about that second firing are
#: worth more than the number.
#:
#: **It only fired once the new files were *staged*.** `tracked_bytes` reads the **index**
#: (see below), so an untracked file is invisible to it — every full-suite run of #61 was
#: green until `git add`, and the review that found it ran after staging. That is the
#: function working as documented rather than a flaw, but it means *"the suite was green"*
#: is not the same claim before and after staging. Six firings later that observation is
#: what [#117](https://github.com/aseeber/PyFiji/issues/117) turned into a pre-commit hook,
#: which is a moment neither claim can be made at the wrong side of.
#:
#: **And 8.69 MiB is now 7.3× smaller than the 63.0 MiB of samples**, not eleven times.
#: The *derived multiple* is what went stale in seven places before #58; it is not restated
#: in prose anywhere any more, and the numerator and this denominator are pinned by two
#: separate tests rather than the ratio by one — which is why an update here touches one
#: constant and no documents.
#:
#: **#69 moved it 5.4%**, which is over the tolerance below and so failed the suite exactly
#: as designed. `docs/wayfinder/jar-plugins.tsv` is 400-odd lines of jar names and config
#: entries — the committed *listing* that lets three rules about the plugin scan be asserted
#: without the install's 60 MB of third-party jars. That trade is ADR 0017's, and the
#: constant moving is the price being recorded rather than hidden.
#:
#: **#85 and #86 moved it 9.3% between them**, to 10.28 MiB, and it is two reference tables
#: for the same reason as #69's: `find-maxima-reference.tsv` is 1472 rows of ij1's own maxima
#: (307 KB) and `image-calculator-reference.tsv` is 910 rows of its own arithmetic (216 KB).
#: Both buy the same thing — every cell of a command's observable asserted with no Fiji and
#: no third-party bytes in the checkout.
#:
#: Worth recording because of *when* it fired: #85's commit alone was inside the tolerance and
#: the suite was green, and #86's second table crossed it. So this assertion is **cumulative**
#: across tickets and the ticket that trips it is not necessarily the one that should be asked
#: to justify itself.
#:
#: **#104 and #86 moved it 7.6% more**, to 11.07 MiB. #104 committed 2051 insertions
#: including four reference assets, ran a green suite *before* `git add`, and left this
#: assertion **red at `HEAD`** for the whole of the next ticket; #86's transcription pass
#: found it there and fixed it on the way past.
#:
#: What the 7.6% bought, in two parts. #104: `roi-popup.tsv` plus its witness and env panes,
#: the eight rows of the third menu surface and the measurement that settles which image they
#: act on. #86: 260 more reference rows (four image pairs, +62 KB) and about 3,500 lines of
#: transcription and prose for `Process ▸ Image Calculator...` — four blitters, eight
#: conversions, the coercion layer and 59 tests. Neither is specimen bytes; both are text that
#: makes a command's whole observable diffable with no Fiji in the checkout.
#:
#: **#87 and #88 moved it 9.9% between them**, to 12.17 MiB. #87's commit alone was a 6.6%
#: move and left this assertion **red at `HEAD`**; #88's suite run found it there.
#:
#: What the 9.9% bought, in two parts, and neither is specimen bytes. #87: 546 reference rows
#: of ij1's own Gaussian blur (135 KB) plus about 3,200 lines of transcription, prose and
#: tests. #88: 734 rows of its own three-dimensional filters (178 KB) plus about 3,000 more
#: for `Filters3D`, `StackProcessor`, `ArrayUtil` and `ImageStack` — which between them are
#: the five `Process ▸ Filters` rows a click can now run.
#:
#: **#94 moved it 9.8% on its own**, to 13.36 MiB, and it is the first firing a ticket's own
#: session caught rather than the next one's. What the 9.8% bought is
#: two reference tables rather than one: 525 rows of `Image ▸ Duplicate...`'s four windowless
#: doors (169 KB) and 20 of its **modal** door in a second table, because a JVM that has
#: already disposed an AWT dialog is not a clean host for a modal one — plus about 3,000 lines
#: of transcription for `Duplicator`, `Overlay`, `ImageProcessor.crop` and the `Roi` position
#: fields ADR 0007 §6's account was missing.
#:
#: **#93 moved it 6.1%**, to 14.18 MiB, caught by this assertion on its own and in its own
#: ticket, exactly as #61 said it would. 572 KB across thirteen files, and
#: **half of it is one table**: `new-image-reference.tsv` is
#: 281 KB of 934 rows at 44 columns, because `ij.gui.NewImage` is four bit depths times five
#: fills times seven shapes times three slice counts before any of the five `IJ.createImage`
#: doors are asked. The rest is 61 KB of transcription for `NewImage` itself, 70 KB of Nashorn
#: probe, 62 KB of tests, and 19 KB for the two modules a *seedable* noise fill turned out to
#: need — `java_random` and `strict_math`, the latter being fdlibm's `__ieee754_log` because
#: `StrictMath`'s contract names it and Python's `math.log` disagreed on 4 of 132 patterns.
#:
#: **And at #108 it fired for something no single ticket did**, which is new and is a property
#: of a *tolerance* rather than of any ticket. The 14.18 MiB above is exactly `f50cb8a`, and the
#: 5% band was crossed five commits later by an accumulation nobody could have reported:
#:
#:     f50cb8a  14.18 MiB   the recorded figure
#:     4fd29e8  14.20 MiB   +22 KB    0.1%
#:     8313190  14.43 MiB   +236 KB   1.6%
#:     f1ccb8a  14.54 MiB   +114 KB   0.8%
#:     ab2889c  14.82 MiB   +296 KB   2.0%   the largest single move, and still under the band
#:     23e49f9  14.92 MiB   +107 KB   0.7%
#:     #108     14.97 MiB   +52 KB    0.3%   5.55% total, and the suite went red here
#:
#: Every entry above this one names one ticket and its own contribution, which quietly implies
#: the trigger fires on the ticket that caused it. It fires on the ticket that **crosses** it,
#: and after four consecutive single-ticket moves that looked like the same thing. So do not
#: read this figure's history as a list of the expensive tickets: `ab2889c` moved it more than
#: `23e49f9` and neither was reportable alone. The lesson for any tolerance-based ratchet — and
#: `command_survey`'s silent-row count is another — is that the ticket it fires on owes a
#: re-measurement and an attribution, not an explanation.
#:
#: **#115 crossed it and #83 owes the re-measurement**, which is that lesson arriving one ticket
#: later. From the recorded figure to the commit the suite went red on:
#:
#:     d6529c7  14.97 MiB   the recorded figure (#108)
#:     9f98088  14.98 MiB   +5 KB     0.0%
#:     92a7201  15.09 MiB   +120 KB   0.8%
#:     fd6af49  15.15 MiB   +57 KB    0.4%
#:     b5983d1  15.53 MiB   +399 KB   2.5%   the largest single move, and under the band
#:     eecb3ee  15.61 MiB   +90 KB    0.6%
#:     5b1dbe1  15.70 MiB   +89 KB    0.6%
#:     ed01643  15.70 MiB   +7 KB     0.0%   4.90% total, and still green
#:     97dfb92  15.90 MiB   +202 KB   1.3%   6.18%, and this is where it crossed
#:
#: The constant below reads 15.91 rather than 15.90 because it is the **index** at the commit that
#: fixes it, which includes #83's own 18 KB of decision record — the same one-commit offset the
#: 14.97 MiB figure had against `d6529c7`'s tree.
#:
#: What #115's 202 KB bought: `qt-menu-origins.tsv`, 609 readings of where a **shown** `QMenu`
#: actually landed (117 KB) with its env pane, 462 lines of tests that re-derive both placement
#: rules from each row's own state, and the instrument that re-takes the whole round in one
#: command. Not specimen bytes; the first evidence here that the placement code survives a
#: platform window.
#:
#: **#115 is the last firing a note was responsible for.** Its full suite was green because it
#: ran before `git add`, and #83's found this red at `HEAD` one ticket later — the #104 shape
#: exactly. That was the sixth session to report a suite it had run on the wrong side of
#: `git add`, and [#117](https://github.com/aseeber/PyFiji/issues/117) took six for proof
#: that no seventh restatement would have worked either:
#: the check now runs from a **pre-commit hook**, where the index it reads *is* the commit
#: being made. `tools/tracked_size.py` holds the mechanism and argues its shape against the
#: two alternatives; `tests/test_tracked_size.py` fails if this checkout has not installed it.
#:
#: The firings above stay, because a history of them is what makes a ratchet legible. The six
#: paragraphs that asked a session to *"run the suite once more after `git add`"* have gone —
#: a note that has been ignored six times is not documentation, and beside a working check it
#: would be misleading about what enforces what.
#:
#: **#128 crossed it, and the hook caught it rather than a suite one ticket later** — the first
#: firing since #117 moved the check into a pre-commit hook, and the mechanism worked exactly as
#: that ticket argued: the commit was refused, at the moment the index it reads *was* the commit
#: being made, with nothing to notice afterwards. From the recorded figure to the commit that
#: crossed:
#:
#:     e58ad93  15.91 MiB             the recorded figure (#83)
#:     16c48d0  15.92 MiB     +9 KB   0.1%
#:     40fe7d1  15.94 MiB    +14 KB   0.1%
#:     b142020  15.95 MiB    +11 KB   0.2%
#:     c54eb8f  15.97 MiB    +23 KB   0.4%
#:     efdcbc3  16.07 MiB   +103 KB   1.0%   #99, the plugin arm and its fixture install
#:     ee514f3  16.09 MiB    +18 KB   1.1%
#:     984e093  16.09 MiB     +3 KB   1.1%
#:     9ae34b4  16.09 MiB     +0 KB   1.1%
#:     25532b0  16.14 MiB    +42 KB   1.4%   #79, the reference run's 15 outputs digested
#:     548676e  16.15 MiB    +14 KB   1.5%
#:     87c022c  16.16 MiB    +14 KB   1.6%
#:     07f40eb  16.18 MiB    +16 KB   1.7%   #117, this check moving into the hook
#:     4e3985a  16.23 MiB    +52 KB   2.0%
#:     3f7f5e2  16.23 MiB     +1 KB   2.0%
#:     6312ace  16.39 MiB   +159 KB   3.0%   #84, the affine fit measured four ways
#:     9144468  16.42 MiB    +28 KB   3.2%
#:     c7dff48  16.45 MiB    +34 KB   3.4%
#:     011ce4e  16.49 MiB    +44 KB   3.6%   #126, `--compare` and the verdict table
#:     8b27b7d  16.66 MiB   +169 KB   4.7%   the largest single move, and under the band
#:     (#128)   16.72 MiB    +66 KB   5.1%   the driver, its tests, and four decision records
#:
#: **The two biggest moves are both `ResultsTable`-shaped and neither was reportable alone**:
#: `8b27b7d`'s 169 KB is a 914-row measured reference plus the class that answers to it, and
#: `6312ace`'s 159 KB is four candidate fits scored against one another. #128's own 66 KB is
#: the fourth-largest of the twenty and is not why this fired — it is the twentieth commit of a
#: cumulative band, which is the same shape #115 had and the reason this note is an attribution
#: rather than a defence.
#:
#: **That figure was written 51 KB first, and the error is the one this block warns about two
#: paragraphs up.** 51 KB was measured *before this note was staged*, and the note is part of
#: the commit it describes — the documented one-commit offset, quoted wrongly in the act of
#: explaining it. A review caught the stale number and read it as a *rank* error (51 KB would
#: be fifth, behind `4e3985a`'s 52 KB); the rank was right and the measurement was not, which
#: is the worse of the two. Fixing the review's own findings then moved it again, to 66 KB.
#:
#: **The general form, because a one-off correction teaches nothing:** this figure is the only
#: number in the repository that cannot be measured before the change that sets it is complete,
#: so it is the last thing to write and never the first. Anything measured earlier is a figure
#: for a commit that does not exist.
#:
#: **What #128 bought:** `tools/smfret_port_run.py` and 39 tests that pin it to `run.tsv` before
#: any port existed, ADR 0015's #83 addendum closed on both counts, and the eighty-second
#: caution. **What it did not:** a byte of the port, which is committed nowhere — so the growth
#: from here on is the port's *evidence* and never the port.
#:
#: ---------------------------------------------------------------------------------------
#:
#: **Re-measured at 18,420,897 by [#142](https://github.com/aseeber/PyFiji/issues/142), which is
#: the commit that crossed the band and not the commit that caused it.** +884,487 bytes over
#: `da856cb`'s figure — **5.04%** of it — across **21** commits. The hook's own prescription is
#: that what is owed here is the attribution, so: which commits moved it, and by how much.
#:
#: | bytes | commit | what bought them |
#: | --- | --- | --- |
#: | +226,549 | `4e567ea` | #144's `macro-fork.tsv`, a **424-row** derived table with a per-site basis column, plus a ten-arm `jjs` probe and a ten-section findings doc |
#: | +131,261 | `87085de` | the class the census could not see, and the arc size that was not zero |
#: | +88,238 | `1dd63fb` | #145's three lifted filter rows and the `newNonBlockingDialog` reading |
#: | +80,909 | `70681c7` | the claim census, and the third prediction that was wrong |
#: | +56,061 | `df28187` | #141's backlog query and the eleven rows that were counted as working |
#: | +48,652 | `3df2ba5` | the claim rather than the reference made checkable |
#: | +46,080 | `2901391` | the `.h5` writer and the digest that was never a bar |
#: | +41,875 | **this commit** | #142's `--pane tickets`, `the-ticket-unit.md`, three tests, ADR 0014's addendum |
#: | +27,744 | `fe19cdc` | #143's de-funnelled registry |
#: | 12 more | | between 3.9 KB and 23.8 KB each; everything above 3 KB accounts for 879,313 of the 884,487 |
#:
#: **The shape is the one the band exists to show, and it is the third time.** No commit here is
#: extravagant — the largest is a 424-row measured reference, which is exactly the artifact this
#: project trades bytes for — and the ninth-largest is the one that failed the check. That is the
#: same shape #115 and #128 had, and it is why the band is cumulative: a per-commit gate would
#: have passed all 21 of these and never asked the question.
#:
#: **What the attribution actually shows, which a total cannot.** Four of the top five are
#: *derived tables* — `macro-fork.tsv` alone is a quarter of the growth — and a derived table is
#: re-derivable from its tool by construction. So the honest reading is not "the repo grew 5%"
#: but "the repo committed five percent more **measurement**, most of it regenerable". Whether a
#: derived asset should be tracked at all is a real question and it is *not* this note's to
#: answer; it is the question the next crossing should be made to ask, with this table as the
#: prior.
#: **The fourth crossing (#148), and the previous note asked it a question it now has to answer.**
#: 19,442,498 bytes against the 18,420,897 above — +1,021,601, 5.5%. Eight commits, and the
#: attribution:
#:
#: | bytes | commit | what bought them |
#: | --- | --- | --- |
#: | +266,174 | `da3a21e` | #155's re-drive: a 92-row table, its macro lines long-format, two env tables and 52 tests |
#: | +230,603 | **this commit** | #148's 81 authored rulings, the derived table, 34 tests, ADR 0014's addendum |
#: | +155,869 | `292b864` | #154's three `Thresholder` rows and the ADR 0007 term |
#: | +105,690 | `beded33` | #147's `SimpleCommands` — four rows run, twenty refused by name |
#: | +89,267 | `485bcfd` | #149's preferences isolation and the 26 headers |
#: | +81,931 | `c434602` | #160's launch forms |
#: | +57,055 | `617f978` | #161's session-need census |
#: | +35,012 | `923718f` | #162's argument theft |
#:
#: **The question, and it is answerable with a measurement rather than a preference.** The note
#: below asked whether a *derived* asset should be tracked at all, and #148 is the case that makes
#: it concrete: of this commit's 230,603 bytes, **112,433 are `tools/empty_cells.py`** — which holds
#: the 81 hand-authored rulings and must be tracked, because they are the ticket's whole product —
#: and **82,020 are `docs/wayfinder/empty-cells.tsv`**, which `--write` regenerates from that module
#: and whose digest `--check` pins. So the marginal cost of the derived table is 82 KB, or 0.42% of
#: the repository, and it is *duplicated prose*: the `why` and `discharge` columns are the same
#: strings the module carries.
#:
#: **It stays, and the alternative is priced rather than dismissed.** A table of `label, kind, sub,
#: citation` pointing at the module for the prose would be ~12 KB and save 70 KB. What it would cost
#: is the property #141 built the backlog query for: a ticket author gets their row's *discharge*
#: with one grep instead of a tool invocation, and a discharge nobody reads is #141's own finding
#: about a caveat that drifts. 82 KB is the honest price of that, it is written down here, and the
#: **fifth** crossing should re-ask it with this measurement as the prior rather than re-deriving it.
#: **FIFTH CROSSING, AND IT IS THE ONE THE NOTE ABOVE ASKED TO BE RE-ASKED AT.** #185 re-took the
#: effect reference one specimen per launch, which made the tier a join of two tables rather than a
#: column one JVM could compute. The growth is almost entirely those two halves:
#:
#: | bytes | what |
#: | --- | --- |
#: | +470,593 | `docs/wayfinder/command-effects.a.tsv` |
#: | +489,530 | `docs/wayfinder/command-effects.b.tsv` |
#: | +44,162 | `command_effects_join.py`, its tests, and the two per-launch env tables |
#:
#: So 1.01 MB, of which **960 KB is the raw evidence** and 3.6 percentage points of the 9.1% drift
#: had already accumulated before this ticket. The question the note above reserved for this
#: crossing is whether a derived asset should be tracked -- and here the answer inverts, which is
#: why it is worth writing down. `command-effects.tsv` is now the *derived* file and the two halves
#: are the evidence; tracking only the derivation would leave the tier unfalsifiable from the
#: repository, which is the exact defect the reference had when the tier was computed inside a JVM
#: and its inputs were discarded with the run. `command_effects_join.py --check` re-derives all 424
#: rows from the two halves offline and compares them to the committed table, and that check is
#: what the 960 KB buys. #148's 82 KB of duplicated prose bought convenience; this buys
#: falsifiability, and the two are not the same purchase.
#:
#: The halves are not compressible without losing that: `after_all` carries every one of the 44
#: snapshot fields per row because `afterSide`'s union is a function of *both* launches and neither
#: knows the other's half. Writing only the changed fields and treating an unchanged field's
#: after-value as the precondition is unsound in exactly the direction that matters, since the
#: precondition is what a first-invocation-only effect drifts.
#: **RE-MEASURED at 22_303_758 by [#175](https://github.com/aseeber/PyFiji/issues/175), and the
#: band asks for an attribution rather than a justification, so here it is.** The figure was last
#: set at `61215ce`, whose tree was 21_317_228; twelve commits later the index is 22_303_758, so
#: **+986_530 (+4.6%)** and the 5% band fired on the commit that crossed it. Per commit, largest
#: first — `git ls-tree -r -l <rev>` summed, which is the tense the band's own docstring
#: argues against for the live figure and the only tense available for a past one:
#:
#:   +177_478  8452fc7  #174, the options census: instrument, reader, 8 tables, 29 tests
#:   +203_370  this     #175, the menu census: instrument, reader, 8 tables, 30 tests
#:   +141_264  92f4502  #173, the image census
#:   +128_239  2afcf61  #169's registry exclusion and the out-of-JVM raise
#:    +99_339  c08cfd4  #163's walk-that-measured-its-own-blindness
#:    +52_687  5228956  #164's signature reading
#:   +183_153  the remaining seven commits, none over 51 KB
#:
#: **Four of the top five are one shape**: a wayfinder ticket that answers an `instrument gap` by
#: building a census — a `*_census.js`, a `*_census.py`, four committed tables of measured
#: cells and a test module. #173, #174 and #175 are 522_112 bytes between them, over half the
#: growth, and they are consecutive. That is the growth being *structural* rather than
#: incidental: the map has more of those tickets in it, so the band will fire again at roughly
#: this cadence, and the question it raises is whether a census's four tables are the right
#: committed form — not whether any one of them was worth committing. Each is a measurement
#: nothing else in the tree can re-derive without a Fiji launch, which is the same purchase the
#: 960 KB below makes and for the same reason.
#:
#: **RE-MEASURED at 23_581_428 by [#224](https://github.com/aseeber/PyFiji/issues/224)**, and
#: the attribution the band asks for. The figure was last set at `8f41adc`, whose tree was
#: 22_305_731; twenty-one commits later the staged index is 23_581_428, so **+1_275_697
#: (+5.7%)**. Per commit, largest first — `git ls-tree -r -l <rev>` summed:
#:
#:   +176_158  this     #224, the calibrated arm: reference, survey, command module, 2 tests
#:   +174_605  5ba0a65  the fifth door
#:    +94_572  55b44fa  the row was the wrong unit
#:    +90_421  022363f  the write and the read in different JVMs
#:    +89_500  cd43d12  the dismisser that stopped at row 340
#:    +89_230  65fb23c  the key that was a key in one file
#:    +86_530  1f0055b  the population of one
#:    +71_307  7fb534a  the clipboard witness with no reader
#:   +403_374  the remaining thirteen commits, none over 70 KB
#:
#: **The shape has changed since #175 and that is the finding.** That re-measurement found
#: four of its top five were one thing — a wayfinder ticket answering an `instrument gap` by
#: building a census, and three consecutive ones were over half the growth. This band has no
#: such concentration: the largest is 14% of the total, the top eight are 68%, and they are
#: eight *different* kinds of ticket. So the growth is no longer structural in #175's sense
#: and the question it raised — whether a census's four tables are the right committed form —
#: is not the question this one raises. What these commits share is narrower and harder to
#: argue with: each commits a **purpose-built reference** that nothing in the tree can
#: re-derive without a Fiji launch or a `jjs` run against the pinned jar, plus the instrument
#: that produced it. #224's 176 KB is 29 KB of measured table and the rest instrument, reader
#: and tests, which is the ratio the band should expect to keep seeing while the map's
#: remaining rows are built.
#:
#: **RE-MEASURED at 24_775_267 by [#226](https://github.com/aseeber/PyFiji/issues/226)**, with the
#: attribution the band asks for. The figure was last set at `673c5aa`, whose tree was 23_583_370;
#: **58 commits** later the staged index is 24_775_267, so **+1_191_897 (+5.1%)**. Per commit,
#: largest first — `git ls-tree -r -l <rev>` summed, the tense a past tree allows:
#:
#:    +84_912  this     #226, the recursive guard model: 4 derivations, 4 pins, §19, a caution
#:    +69_230  7ce4831  the boundary that sealed a gap which was open
#:    +67_004  f1dacec  #227, six of twelve defaults were claims
#:    +66_438  db63a20  #212, the limit that was two limits
#:    +64_183  b54559a  the whitespace rule that was the measurement's own replace
#:    +64_183  a8d1e6a  a merge of main into the SciJava index branch
#:    +59_920  8dd41ed  two of four tables measure a different thing
#:    +59_710  2ac2d75  the range citation with no oracle
#:   +656_375  the remaining fifty-two commits, none over 56 KB
#:
#: **This band has no shape at all, and that is the finding.** #175's was structural — four of its
#: top five were one kind of ticket and three consecutive ones were over half the growth. #224's was
#: narrower but still nameable: every one of its top eight committed a purpose-built reference no
#: query can re-derive. Here the largest single commit is **7%** and the top five are **30%**, over
#: **58** commits rather than twenty-one. There is no concentration to argue about, so the question
#: those two bands raised — *is this committed form the right one* — has no subject this time.
#:
#: What is new is a **kind** rather than a concentration: twelve of the 58 are the Ralph loop's own
#: harness and prompt, +70_983 between them (**6%**). That is the first growth in this repo's
#: history that is neither a measurement nor an instrument for taking one, and it is the population
#: to watch — an operational harness has no natural ceiling, where a census does. It is small enough
#: now to be worth noting rather than acting on; a band where it is a third would be a different
#: argument.
#:
#: What is NOT in this figure: `hel1.tif` and `smFRETAnalyzer-1.0.0-SNAPSHOT.jar` are untracked on
#: purpose and always have been.
#:
#: **19 commits** later (71cd198 -> the #307 merge, 2026-08-29 -> 2026-09-05) the staged index is
#: 26_036_889, so **+1_261_622 (+5.1%)** against the recorded figure and +1_259_491 against
#: 71cd198's own tree. Per commit, largest first, `git ls-tree -r -l <rev>` summed:
#:
#:   +198_844  this     #307, `ImageMath`: fourteen rows built, three refusals, 17 cells asserted
#:   +131_375  ece23ab  #295, `Zoom`: eight rows and a second window protocol
#:   +122_531  577083d  #304, `Clipboard`: two modules, five rows, the first `ui/` crossing
#:    +90_230  3c891ac  #290, `GelAnalyzer`: three rows run, four refuse by name
#:    +87_893  26ed52a  the ticket's own predicate was 146 of 146
#:    +80_254  009664c  a checker that counted items would have passed all five
#:    +79_344  1734610  #204, the sixth door priced and declined
#:    +74_328  902aaaf  #294, `NewPlugin`: nine rows, all nine refusing by one mechanism
#:    +67_645  e523f37  #285, the red label on every unbuilt row
#:   +327_047  the remaining ten commits, none over 67 KB
#:
#: **This band has a shape again, and it is the opposite of #226's.** That one had no
#: concentration to argue about; here the top four are all **row landings** -- a transcribed
#: class with its tests and its asserted cells -- and the five row tickets in the list
#: (#295, #304, #307, #290, #294) are **617_308 bytes, 49%** of the growth, from the first
#: five nights the campaign loop ran against row tickets. That is the growth this repository
#: exists to produce, and it prices a row: the five landed **47 rows** for 617 KB, about **13 KB
#: a row** including the tests that hold each one to its cell. At that rate the 296 rows still
#: somebody's to build are roughly 3.9 MB, or +15% on today's tree -- three more bands of this
#: width, each of which should look like this one.
#:
#: The loop's own harness -- #283, #284, #309 and the README -- is +55_452 here (**4%**),
#: down from #226's 6% and still the population to watch for the reason given there.
#:
#: **14 commits** later (the #307 merge -> the #351 branch, 2026-09-05 -> 2026-09-07) the staged
#: index is 27_458_609, so **+1_421_720 (+5.5%)** against the recorded figure and +1_419_699
#: against `a5f3959`'s own tree -- the same ~2 KB gap between the index and `git ls-tree` that the
#: band above recorded, and for the same reason. Per commit, largest first,
#: `git ls-tree -r -l <rev>` summed:
#:
#:   +295_326  c259968  #328, `RankFilters`: nine of ten rows run, 459 measured cells asserted
#:   +130_679  this     #351, `EDM`: four rows run, graded by the class's own error bound
#:   +119_656  9c971b0  #326, `WindowOrganizer`: four rows, zero mechanism names
#:   +117_469  41ddb8e  #327, `Analyzer`: five rows at two mechanism names
#:   +114_539  0d372fb  #324, `FFT`: three of five rows never reach the transform
#:   +107_467  fdb7890  #288, `OverlayCommands`: fourteen rows priced at four absent classes
#:   +105_037  486a613  #325, `Profiler`: two rows on one already-declared mechanism
#:    +91_649  56b2921  #308, `Printer`: two rows, two mechanism names
#:    +90_836  25641ba  #302, `RoiDefaultsDialog`: two rows, a dialog missing the fit by 1 px
#:    +81_133  fc34abd  #306, `Hotkeys`: seven rows, three of them not this class's behaviour
#:    +67_635  8a745de  #305, `Commands`: seven refusals on four lifecycle mechanisms
#:    +57_504  2035608  #303, `Animator`: four rows and the first ticket to leave no residue
#:    +35_584  50f0516  #289, four false claims past four documented blind spots
#:     +4_293  2105a02  #313, the merge gate graded a branch cut from a main that had moved
#:       +892  3c68c6b  #350, the emitter's one read of every issue body gets four attempts
#:
#: **This band has the shape the one above it predicted, at twice the concentration.** There the
#: five row landings were 49% of the growth and the finding was that row landings had become the
#: population; here **thirteen of the fifteen entries are row landings and they are
#: +1_414_514, 99.5%** of the band. The loop's own harness is **+5_185, 0.4%** -- #226's 6% and
#: #307's 4% falling to nothing measurable, because the harness was built once and the campaign
#: has been spending its nights on rows since.
#:
#: **The unit that prices this is the landing and not the row**, which is a correction to the
#: entry above. It divided 617_308 by 47 rows and got *"about 13 KB a row"*; two of this band's
#: thirteen landings (#289 and #288 in part) re-verdict rows that were **already** discharged, so
#: a per-row rate here would divide by a number that is not the work. Per landing it is
#: **109 KB**, against the band above's 123 KB over five -- so the projection that matters is
#: over tickets: the queue holds **90** of them, which is roughly 9.8 MB and +36% on today's tree
#: if every one costs what these thirteen did. The rate itself is the thing to watch, not the
#: total: a landing that transcribes a class with its tests and its cells has no reason to get
#: cheaper, and the four bands before this one each said so at a different concentration.
#:
#: **9 commits** later (the #351 landing -> this commit, 2026-09-07 -> 2026-09-14) the staged
#: index is 28_994_404, so **+1_535_795 (+5.6%)** against the recorded figure and +1_530_616
#: against `13956b4`'s own tree -- a ~5 KB gap between the index and `git ls-tree` this time,
#: the same kind as the bands above. Per commit, largest first, `git ls-tree -r -l <rev>` summed:
#:
#:   +404_675  202b96f  #358, `ContrastEnhancer`: one row, two modules, zero mechanism names
#:   +193_053  this     the map's Decisions section, 114 entries, moved out of #140's body
#:   +184_017  03592e8  #321, `Plugins > Utilities`: eight rows, one runs, one mechanism name
#:   +181_964  8770a85  #377, `Resizer`: two rows whose cells share one digest
#:   +169_326  c64091b  #365, `Image > Type`: seven rows, two conversions built
#:   +150_824  b974d06  #372, `LutLoader`: fourteen rows, thirteen palettes graded by digest
#:   +147_890  bf37567  #331, `File > Import`: seven cells, one 224-byte TIFF
#:    +98_066  c2d8e33  #353, `Binner`: one row, the cheap half of it
#:       +801  d882e01  #361, the destination check's read gets four attempts
#:
#: **This band is the one above with one non-row entry in it, and that entry is not growth.**
#: Seven row landings are +1_336_762, 87% of the band, for 40 rows -- about 33 KB a
#: row against the #307 band's 13, because the classes left in the queue carry a whole module
#: and a wayfinder document each whether they back one row or fourteen. The +193_053 is
#: 191 KB of text that already existed, arriving in the tree from an issue body that had
#: reached GitHub's 256 KiB ceiling ([#331](https://github.com/aseeber/PyFiji/issues/331)'s
#: finding); the repository knows nothing it did not know, and the index can now be read by
#: a sweep. The harness is +801 (0.05%).
#:
#: **11 commits** later (the #385 landing -> this commit, 2026-09-14 -> 2026-09-16) the staged
#: index is 30_491_925, so **+1_497_521 (+5.2%)** against the recorded figure and +1_408_912
#: against `a67d2f3`'s own tree — a ~1.8 KB gap between the index and `git ls-tree`, the same
#: kind as every band above. Per commit, largest first, `git ls-tree -r -l <rev>` summed:
#:
#:   +180_397  6930249  #301, `Analyze`: four rows, four classes, four stops, all inside one dialog
#:   +155_072  6dd045c  #316, `Image > Adjust`: two frames and two plain plugins, one frame refuses
#:   +153_102  64814ba  #314, `Edit > Selection`: four classes stopping in four places
#:   +146_686  8d4548f  #388, `StackEditor`: three rows split 2/1 across a window-lifecycle boundary
#:   +142_538  963903a  #335, `Image > Color`: three of six measured reaching a type guard
#:   +135_994  6da047c  #317, `Image > Hyperstacks`: one class, two rows, two buckets
#:   +129_797  22a222e  #393, `SubstackMaker`: two rows the menu draws in two submenus
#:   +103_804  898f2d5  #340, `Process > Batch`: four rows, four statements, three classes
#:   +100_114  6ddaef4  #329, `Analyze > Tools`: three frames stopping at one superclass statement
#:    +84_795  8ed25f6  #333, `HyperStackMaker`: a dialog whose shipped default the harness inverts
#:    +76_613  ef3b2e7  #391, `StackReverser`: two rows that are one click drawn twice
#:
#: **This band is the one above with the last non-row entry gone: eleven of eleven entries are
#: row landings, 100%, and the harness is +0.** #226's 6% fell to #307's 4%, then to #351's
#: 0.4%, then to #385's 0.05%, and now to nothing at all — the harness was built once and every
#: night since has been spent on rows, which is what the sequence of five bands was measuring
#: without any one of them being able to say so.
#:
#: **Per landing it is 128 KB**, against the band above's 33 KB a row over seven landings and
#: the #351 band's 109 KB over thirteen — the unit that entry corrected to, and this band is
#: where the correction earns its keep: several of these eleven discharge a row by refusing it
#: rather than by building it, so the rows that leave the backlog and the rows the landing
#: answered are different counts and neither is the work. The queue holds **82**
#: tickets, which at this rate is roughly 10.5 MB and **+34%** on today's tree. The rate has now
#: risen across three consecutive bands (109 -> 123 -> 128 KB a landing) and the reason is the
#: one #385's entry gave: the classes left carry a module and a wayfinder document each whether
#: they back one row or fourteen, so the cheap landings are the ones already spent.
#:
#: **12 commits** later (2026-09-16 -> 2026-09-18) the staged index is 32_078_747, so
#: **+1_586_822 (+5.2%)** against the recorded figure. Eleven of the twelve are committed and
#: were summed with `git ls-tree -r -l <rev>`; the twelfth is this landing, which is read off
#: the index because it has not been committed yet. Largest first:
#:
#:   +213_899  79372f7  #352, `Process > FFT`: two invariant rows and a 662-line transform
#:   +184_788  dc42b02  #412, `Process > Binary`: nine rows, eighteen cells, no pixel in any
#:   +168_149  (staged) #433, `Process > Shadows`: nine rows, one `convolve3x3`, four arms
#:   +166_798  70cd52e  #319, `Image`: two invariant rows at two widgets nobody had to invent
#:   +144_968  a718daa  #325, the mechanism queue's largest entry, one name over seven frames
#:   +117_956  abea0aa  #330-adjacent, `ij.plugin.Compiler`: the two arms that do not compile
#:   +105_070  e6949e3  #315, `Help`: two rows, one class, two refusal vocabularies
#:   +101_312  1daf978  #332, `Plugins > Utilities`: three capture rows, one door
#:    +93_615  87c3b67  #336, `Image > Stacks > Tools `: two rows measured refusing
#:    +91_682  dc48846  #337, `Image > Stacks`: one row, a guard that counts 2-D images
#:    +77_931  d56790c  #334, `File`: one row, a dialog about the image it is leaving
#:    +71_790  c237a00  #333, `File > Save As`: two writers that never reach a write
#:
#: **Twelve of twelve are row landings and the harness is +0 for a second consecutive band.**
#: The band above was the first to reach 100%; this is the first to *hold* it, which is the
#: claim that entry could not make. Per landing it is **128 KB**, against 128 in the band
#: above and 123 in the one before — so the rate that had risen across three bands
#: (109 -> 123 -> 128) has flattened rather than continued, and the reason is visible in the
#: list: the two largest entries are a transform and a nine-row class, and the seven smallest
#: are one- and two-row tickets whose whole cost is a module and a document.
#:
#: **#433 is the entry worth reading against the per-landing figure**, because it is nine
#: rows for 168 KB — 18.7 KB a row, the cheapest row this band holds and a fifth of the
#: 33 KB the #385 band averaged. Nine rows of one class that differ only in a nine-integer
#: kernel cost one module, one reference and one document however many of them there are. So
#: the 128 KB is a *landing* figure and not a row figure, which is what the #351 entry
#: corrected to and what a band with a nine-row entry in it can finally show: the queue holds
#: **77** tickets, and what that costs depends on how many of them are `Shadows` and how many
#: are `FHT`.
#: **7 landings** later (2026-09-19, all of them one day) the staged index is 33_896_073, so
#: **+1_817_326 (+5.7%)** against the recorded figure. Six are committed and were summed with
#: `git ls-tree -r -l <rev>`; the seventh is this landing, read off the index because it has
#: not been committed yet. Largest first:
#:
#:   +336_142  (staged) #392, `Image > Stacks > Statistics`: one row over a class already here
#:   +303_418  54f96bc  #426, `ij.plugin.filter.Filler`: five rows whose answer is an outline
#:   +303_288  90870ed  #427, `ij.plugin.filter.Filters`: six rows, four ImageProcessor doors
#:   +293_480  297979e  #379, `ij.plugin.Scaler`: one label, two commands, one checkbox
#:   +229_346  104b417  #413, `ij.plugin.filter.Convolver`: one row, a kernel summing to zero
#:   +192_424  6f20ddd  #432, `ij.plugin.filter.SaltAndPepper`: one row, an unseedable draw
#:   +112_664  7773093  #338, `ij.plugin.CommandLister`: one row, a window measured line by line
#:
#: **Seven of seven are row landings, the harness is +0 for a third consecutive band, and the
#: per-landing figure has doubled**: 260 KB against 128 in each of the two bands above. The
#: cause is visible in the column and it is not the code. Five of these seven back **one row
#: each**, and every one of them carries a purpose-built reference table — #392's is 2,570
#: cells and is the largest single entry here while being the smallest by rows. The #385 entry
#: corrected this pin's unit from *rows* to *landings*; this band says the landing unit has a
#: second term under it, which is **reference cells**, and that a one-row class measured widely
#: costs more index than a nine-row class measured narrowly (#433, 168 KB for nine rows, one
#: band up).
#:
#: So the 260 KB is not a rate that has risen; it is the same module-plus-document cost with a
#: bigger table beside it, and the thing to watch is the table. The queue holds **72** tickets
#: — read it off `tests/test_menus.py`'s `TICKETS`, which `command_survey` derives — and at
#: this band's rate that is roughly 18.7 MB and **+55%** on today's tree. That figure is worth
#: less than the one above it: the rate is set by how wide each remaining class has to be
#: measured, and nothing here predicts that.
#: **6 landings** later (2026-09-20, all of them one day) the staged index is 35_620_314, so
#: **+1_724_241 (+5.1%)** against the recorded figure. Five are committed and were summed with
#: `git ls-tree -r -l <rev>`; the sixth is this landing, read off the index because it has not
#: been committed yet. Largest first:
#:
#:   +610_589  3fb4dbb  #411, `ij.plugin.filter.BackgroundSubtracter`: one row, a 6,856-colour sweep
#:   +389_959  2538752  #431, `ij.plugin.filter.Rotator`: one row that stops at a scrollbar
#:   +309_075  e75ad99  #366, `ij.plugin.GaussianBlur3D`: one row through two doors
#:   +226_410  fd33f19  #446, `ij.plugin.filter.Transformer`: four rows, one argument
#:   +125_395  0ea00a3  #449, `ij.plugin.filter.Writer`: ten rows, one missing chooser
#:    +54_140  (staged) #318, `ij.plugin.OverlayLabels`: one row, refused, no reference at all
#:
#: (The six deltas sum to 1_715_568 rather than to 1_724_241, and the 8_673 between them is the
#: gap between the recorded figure and `a77690b`'s committed tree — the band above read its last
#: entry off a staged index, as this one does. Stated rather than quietly reconciled: a figure
#: re-measured from two different snapshots owes the reader the offset.)
#:
#: **Six of six are row landings, the harness is +0 for a fourth consecutive band, and the
#: per-landing figure is 287 KB** against 260 in the band above. But the mean is the wrong
#: statistic for this one, and the entry that says so is the smallest in it.
#:
#: **#318 is 54 KB — a fifth of the band's mean and an eleventh of its largest — and it is the
#: control the band above asked for.** That entry corrected the unit from *rows* to
#: *landings* and then said the landing unit has a second term under it, **reference cells**,
#: on the evidence that a widely-measured one-row class costs more than a narrowly-measured
#: nine-row one. A control for that claim is a landing with **zero** new reference cells, and
#: this is one: an invariant row's evidence is already committed
#: (`docs/wayfinder/command-effects.tsv:245`), the ruling was taken from ij1's source with no
#: launch, and what landed is a module, a test file, one regenerated asset line and an index
#: entry. So the second term is not a correction to the rate — it **is** the rate, and 54 KB
#: is what a landing costs when you subtract it.
#:
#: The queue holds **69** tickets — read it off `tests/test_menus.py`'s `TICKETS`, which
#: `command_survey` derives — and at this band's mean that is roughly 19.8 MB and **+56%** on
#: today's tree. That figure is worth exactly as little as the one above it said: the mean is
#: set by how wide each remaining class has to be measured, this band's own smallest entry is
#: a fifth of it, and nothing here predicts which of the 69 are which.
#: **8 landings** later (2026-09-22, all of them within two days) the staged index is
#: 37_586_246, so **+1_965_932 (+5.5%)** against the recorded figure. Seven are committed and
#: were summed with `git ls-tree -r -l <rev>`; the eighth is this landing, read off the index
#: because it has not been committed yet. Largest first:
#:
#:   +475_273  4dc63ac  #428, `ij.plugin.filter.FractalBoxCounter`: one row, 337 reference rows
#:   +466_837  e191858  #447, `ij.plugin.filter.Translator`: one row that stops at a scrollbar
#:   +358_406  (staged) #368, `ij.plugin.GroupedZProjector`: one row, 1,857 reference cells
#:   +249_189  cc3dfe6  #414, `ij.plugin.filter.FFTFilter`: one row, 293 reference rows
#:   +188_699  3aa4a02  #448, `ij.plugin.filter.UnsharpMask`: one row over an existing blur
#:    +91_163  b9b40cd  #330, `ij.plugin.frame.PasteController`: one row, no reference taken
#:    +78_659  8f4db8d  #339, `ij.plugin.PluginInstaller`: one row, no reference taken
#:    +57_717  2677d79  #451, `ij.plugin.frame.ContrastAdjuster`: three rows, all refused
#:
#: (The eight deltas sum to 1_965_943 rather than to 1_965_932, and the **11** between them is
#: the gap between the recorded figure and `917df4f`'s committed tree — the band above read its
#: last entry off a staged index, as this one does. Stated rather than quietly reconciled, for
#: the third band running: a figure re-measured from two different snapshots owes the reader
#: the offset, and 11 bytes is what carrying one forward costs.)
#:
#: **Eight of eight are row landings, the harness is +0 for a fifth consecutive band, and the
#: per-landing figure is 240 KB** against 287 in the band above. The band above said the mean is
#: the wrong statistic and produced a 54 KB control to prove it; this band produces the other
#: end of the same argument. Its three largest are 475, 467 and 358 KB and its three smallest
#: are 91, 79 and 58 KB — a **spread of eight to one**, and the split is exactly the second term
#: that band named: #428, #447, #368 and #414 each committed a purpose-built reference table
#: (337, 1,994, 1,857 and 293 rows), and #330, #339 and #451 committed **none**. So the mean of
#: this band is not a rate at all; it is the average of two populations, and which population a
#: ticket lands in is decided by whether its row's evidence is a measurement or a ruling.
#:
#: #368 is the entry worth reading twice for a different reason: it is the **largest reference
#: table in the band by cells and the third largest by bytes**, because 1,857 cells of eleven
#: short columns is a smaller file than 337 rows of thirteen wide ones. Cells are the term, and
#: bytes are not a proxy for them either.
#:
#: The queue holds **65** tickets — read it off `tests/test_menus.py`'s `TICKETS`, which
#: `command_survey` derives — and at this band's mean that is roughly 16.0 MB and **+42%** on
#: today's tree. That figure is worth what the two above it said it was: the mean is set by how
#: wide each remaining class has to be measured, this band splits eight to one on exactly that,
#: and nothing here predicts which of the 65 are which.
#: **8 landings** later (2026-09-25, all of them within three days) the staged index is
#: 39_546_611, so **+1_960_365 (+5.2%)** against the recorded figure. Seven are committed and
#: were summed with `git ls-tree -r -l <rev>`; the eighth is this landing, read off the index
#: because it has not been committed yet. Largest first:
#:
#:   +477_302  85eeb13  #374, `ij.plugin.MontageMaker`: one row, and a MODE histogram
#:   +456_096  58e64ca  #376, `ij.plugin.Projector`: one row, three axis arms
#:   +349_082  1897838  #386, `ij.plugin.Slicer`: one row, 764 lines, an unparenthesised mix
#:   +179_152  a482e5c  #409, `ij.plugin.ZAxisProfiler`: one row, a named refusal
#:   +167_881  (staged) #410, `ij.plugin.filter.AVI_Writer`: one row, 34 files written back
#:   +148_897  8ce325e  #387, `ij.plugin.StackCombiner`: one row, 844 reference cells
#:   +104_509  3af3186  #354, `ij.plugin.CalibrationBar`: one row, refused at a widget
#:    +72_526  8421263  #452, `ij.plugin.frame.ThresholdAdjuster`: one row, refused at a window
#:
#: (The eight deltas sum to 1_955_445 rather than to 1_960_365, and the **4_920** between them
#: is the gap between the recorded figure and `213fc39`'s committed tree — the band above read
#: its last entry off a staged index, as this one does. Stated rather than quietly reconciled,
#: for the fourth band running: a figure re-measured from two different snapshots owes the
#: reader the offset.)
#:
#: **Eight of eight are row landings, the harness is +0 for a sixth consecutive band, and the
#: per-landing figure is 245 KB** against 240 in the band above — the first band whose mean has
#: not moved. What has moved is the spread: eight to one there, **six and a half to one** here,
#: and the reason is that the two populations that band named have stopped being two. #452 and
#: #354 commit no purpose-built reference and are still 73 and 105 KB, because a refused row
#: now arrives with a findings document and a hundred tests rather than with a ruling and a
#: paragraph; #387 commits 844 measured cells and is 149 KB. So *measurement or ruling* has
#: become a weaker predictor than it was one band ago, and the band's largest entries are now
#: decided by **how many lines of ij1 the module transcribes** — #374's 400, #376's 900,
#: #386's 764 — rather than by whether a table came with them.
#:
#: **#410 is the entry that says so most cleanly, and it is the median of the band.** Its
#: reference is 34 calls of a file writer, which is the *smallest* row count in the band, and
#: the table is 96 KB because three of its columns are run-length hex of a 4 KiB file. Its
#: module is 631 lines of ij1 transcribed byte for byte. Two terms pulling opposite ways land
#: it in the middle, which is what a mean of one population would not have produced.
#:
#: The queue holds **61** tickets — read it off `tests/test_menus.py`'s `TICKETS`, which
#: `command_survey` derives — and at this band's mean that is roughly 14.9 MB and **+38%** on
#: today's tree. That figure is worth what the three above it said it was, with one term added:
#: the mean is set by how wide each remaining class has to be measured *and* by how much of it
#: has to be transcribed, and nothing here predicts either for the 61.
#: **10 landings** later (2026-09-26, all of them within two days) the staged index is
#: 41_679_781, so **+2_133_170 (+5.4%)** against the recorded figure — the band that finally
#: crossed the tolerance, and [#367](https://github.com/aseeber/PyFiji/issues/367) predicted
#: the crossing in as many words: *green today and one table from red, whoever adds that
#: table*. Nine are committed and were summed with `git ls-tree -r -l <rev>`; the tenth is
#: this landing, read off the index because it has not been committed yet. Largest first:
#:
#:   +573_608  756657c  #367, `ij.plugin.Grid`: one row, 5,097 reference cells
#:   +230_660  11448a1  #355, `ij.plugin.CircularRoiMaker`: one row, 1,261 cells
#:   +186_033  35cb695  #357, `ij.plugin.CompositeConverter`: one row that runs
#:   +186_022  (staged) #389, `ij.plugin.StackPlotter`: one row, 671 cells, a batch-mode drive
#:   +176_455  564d06a  #408, `ij.plugin.XYCoordinates`: one row, two entirely different files
#:   +168_154  86f1859  #430, `ij.plugin.filter.RoiWriter`: one row, refused at a chooser
#:   +156_497  ca242fd  #390, `ij.plugin.StackReducer`: one row that runs, two axes
#:   +153_271  ca4fed7  #450, `ij.plugin.filter.XYWriter`: one row, refused at a chooser
#:   +150_520  e009729  #429, `ij.plugin.filter.LineGraphAnalyzer`: one row, 315 cells
#:   +146_975  26dd00c  #373, `ij.plugin.MeasurementsWriter`: one row, three arms, one chooser
#:
#: (The ten deltas sum to 2_128_195 rather than to 2_133_170, and the **4_975** between them is
#: the gap between the recorded figure and `0e51986`'s committed tree — the band above read its
#: last entry off a staged index, as this one does. Stated rather than quietly reconciled, for
#: the fifth band running.)
#:
#: **And this band's own reading was taken before two more files were staged**, which is the
#: same error one step smaller and is worth writing down because five bands have now made it:
#: the figure above is the index with eighteen of #389's twenty files in it, and the committed
#: tree is **41_684_510 + this paragraph**. The last entry is therefore a **lower bound** on its
#: own delta and so is every *(staged)* line in the four bands above. A band that wants the
#: exact number has to be written after the commit it describes, which no band can be.
#:
#: **Ten of ten are one-row landings, the harness is +0 for a seventh consecutive band, and the
#: per-landing figure is 208 KB** against 245 in the band above. What is worth reading is not
#: the mean but what has happened to the **spread**: eight to one two bands ago, six and a half
#: to one in the band above, and **3.9 to one** here — *and 1.6 to one with #367 removed*, which
#: is by a long way the tightest this figure has ever been.
#:
#: The cause is that the population the two bands above kept splitting on has stopped being two.
#: Those bands separated *measurement from ruling* and then *how many lines of ij1 the module
#: transcribes*; every one of these ten is a **single-row class ticket that commits a
#: purpose-built reference**, because that is now the only shape left in the queue. Nine of them
#: land between 147 and 231 KB whatever their row does — two chooser refusals, two rows that
#: run, a two-file fork, a batch-mode whole-row drive — so neither earlier term separates them
#: any more. The 173 KB floor is what a row ticket costs when the module, the oracle, the
#: survey, the findings document and the test file all arrive together, and none of the ten
#: came in under it.
#:
#: #367 is the outlier and it is a *cell count* and nothing else: 5,097 cells against a band
#: median of about 700. Set beside #368's entry two bands above — *the largest reference table
#: in the band by cells and the third largest by bytes* — the pair says the same thing from both
#: ends. Cells are the term; bytes are a proxy for them only when the columns are the same
#: width, and #367's are.
#:
#: The queue holds **58** tickets — read it off `tests/test_menus.py`'s `TICKETS`, which
#: `command_survey` derives — and at this band's mean that is roughly 12.4 MB and **+30%** on
#: today's tree. That figure is worth more than the three above it were, for the first time: the
#: spread that made those means meaningless has closed, and if the remaining 58 are the shape
#: these ten were, 173 KB is a floor and 231 KB is the ordinary ceiling. What it still does not
#: predict is how many more #367s are in there, and one of those is worth three ordinary rows.
#: **The band crossed at [#407](https://github.com/aseeber/PyFiji/issues/407), and the
#: re-measurement is 41,679,781 -> 43,934,014 (+5.4%).** Seven landings sit between the two
#: figures and the attribution is per commit rather than per band, because the crossing
#: commit is not the one that caused it — `git ls-tree -r -l` on each, summed:
#:
#:     5ed57dbe  41,685,071  #389  StackPlotter          the tree the old figure describes
#:     baa01341  42,145,412  #445  StackLabeler          +460,341
#:     2dd00a2b  42,318,363  #482  SaveDialog            +172,951
#:     8daf8372  42,505,312  #483  TextWindow            +186,949
#:     c17dc81d  42,981,014  #369  Histogram             +475,702
#:     962256f7  43,639,698  #378  ScaleBar              +658,684
#:     (this)    43,934,014  #407  SurfacePlotter        +294,316   <- crosses
#:
#: So **six landings spent 96% of the band and the seventh tripped it**, which is what the
#: note below means by *cumulative*. The 5% ceiling was 43,763,770 and #378 landed 124,072
#: under it.
#:
#: **The per-landing figure is 315 KB against the band above's 208**, and the spread has
#: re-opened: 173 KB at the bottom and 659 at the top, **3.8 to one**, where the previous
#: band closed to 3.9 and read that as the queue having one shape left. It does not. The
#: three largest here are #378 (a run-time font asset beside the row's own reference), #369
#: (a 4,093-cell table) and #445 (a 3,061-cell one), and the term separating them from the
#: other four is the same one #368's entry named two bands ago: **cells, not rows**. #407's
#: own 2,382-cell reference is 99,723 bytes of the 294,316 and its transcription is 60,864 —
#: a module larger than its table, which none of the six above it managed.
#:
#: **The band crossed again at [#508](https://github.com/aseeber/PyFiji/issues/508), and the
#: re-measurement is 43,934,014 -> 46,204,619 (+5.2%).** **Nine** landings sit between the two
#: figures where the band above had seven, and the attribution is per commit for that entry's
#: reason — the crossing commit is not the one that caused it. `git ls-tree -r -l` on each,
#: summed:
#:
#:     539d91b8  43,939,795  #407  SurfacePlotter        the tree the old figure describes
#:     c1ccde13  44,128,056  #491  LUT_Editor            +188,261
#:     176ec58c  44,868,193  #492  Orthogonal_Views      +740,137
#:     505da96d  44,967,418  #496  ResultsTable.show      +99,225
#:     8321420b  45,171,126  #497  frame.Editor          +203,708
#:     369d9e2b  45,502,335  #498  plain-bytes writers   +331,209
#:     c555a35b  45,740,737  #505  MultiLineLabel (1/2)  +238,402
#:     baaae303  45,880,032  #506  IJ.getDirectory       +139,295
#:     aee0e3f3  46,006,649  #503  ImageWindow.close     +126,617
#:     e26a392f  46,082,568  #511  MultiLineLabel (2/2)   +75,919
#:     (this)    46,204,619  #508  setDefaultHeadings    +122,051   <- crosses
#:
#: **THE FIRST ROW DOES NOT MATCH THE CONSTANT ABOVE IT, AND THE 5,781-BYTE GAP IS A PROPERTY
#: OF THIS INSTRUMENT RATHER THAN OF THE TREE.** `tracked_bytes()` reads the **index**, and the
#: hook fires *before* the commit — so the figure a session records is the tree it had staged
#: when the hook refused, and the ledger paragraph it then writes to explain the figure is
#: staged after it. #407's own entry reads 43,934,014 and its commit's tree is 43,939,795: the
#: difference is the paragraph. So **this constant is always one explanation short of the
#: commit that sets it**, by construction, every time, and the error is in the conservative
#: direction — the ratchet fires marginally early. Recorded here rather than repaired, because
#: repairing it means re-deriving at commit time, which `tools/tracked_size.py`'s own docstring
#: rules out in as many words: *"the number would always be right and nothing would ever say so
#: out loud"*.
#:
#: **The per-landing figure is 252 KB against the band above's 315**, and the spread is
#: **9.8 to one** — 75,919 at the bottom and 740,137 at the top — which is wider than the eight
#: to one two bands ago and more than twice the 3.8 the entry above read as *re-opening*. The
#: band above's reading that cells are the term survives at the top (#492's `Orthogonal_Views`
#: is a 1,033-line class with its own reference) and **fails at the bottom**, where the two
#: smallest landings — #511 and this one — are the two that commit **no new reference table at
#: all**. That is a shape this ledger has not had before: a landing whose whole product is a
#: *reading* of references the tree already held. #511 built nothing and spent 75,919 bytes
#: saying so; #508 built a model under an existing class and spent 122,051, of which the one
#: new document is 10,928 and the rest is prose in files that were already here.
#:
#: So the term separating the band is no longer *cells* alone. It is **whether the ticket
#: brings its own oracle**: seven of these nine do and sit between 126 KB and 740 KB; the two
#: that re-read a committed one sit under 125 KB. The queue holds **49** tickets
#: (`tests/test_menus.py`'s `TICKETS`), and at this band's mean that is roughly 12.3 MB and
#: **+27%** on today's tree — but the mean is doing less work than it was, because the
#: population has visibly split in two again.
#: **46,204,619 -> 48,523,574 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, a
#: band of **2,318,955 bytes (2.21 MiB) over nine landings**, and the attribution the ratchet
#: asks for is that **#535 crossed it and did not cause it**. Measured by stashing this
#: ticket's whole diff (`git stash push -u -- src tests tools docs`) and re-running
#: `tools/tracked_size.py --check` against the base commit: a891a58 reads **48,363,303** and
#: 4.7% drift, *inside* the tolerance, and this landing adds **160,271** to make it 5.0% and
#: fire. So 93% of the band predates the commit that reports it — which is the cumulative
#: design working as its docstring says, and is why the thing owed is a re-measurement rather
#: than a justification.
#:
#: **The per-landing figure is 258 KB and the spread widens again, to 12.0 to one** — 61,826 at
#: the bottom and 740,137 at the top. #535 is the new bottom and it is a *third* shape, not the
#: band above's two: it brings no new reference table (so not the seven-oracle group) and it is
#: not a re-reading either (#511's and #508's group), because it **built two windows and 79
#: tests**. What makes it the smallest landing this ledger has recorded is that its whole
#: product is Python and prose — two `ui/` modules, one test file, and corrections to ledgers
#: that were already here — against a mechanism that had been priced, by the entry two bands up,
#: as the kind of thing that costs a reference.
#:
#: So the separating term is narrower than *whether the ticket brings its own oracle*. It is
#: **whether the ticket needs a new oracle**, and #535 did not: `command-effects.tsv:170` and
#: `:391` were committed in #43 and both rows were graded against cells that had been sitting
#: there for four hundred tickets. A landing can pay the queue's largest entry twice over and
#: cost this number less than a ticket that built nothing, which is the first entry here where
#: bytes and queue movement point in opposite directions.
#: **48,523,574 -> 51,230,654 with [#563](https://github.com/aseeber/PyFiji/issues/563)**, a
#: band of **2,707,080 bytes (2.58 MiB) over thirteen landings**, and the attribution the
#: ratchet asks for is the **opposite** of the entry above's. #535 crossed a band it did not
#: cause, 93% of it predating the commit that reported it. This one caused nearly a third of
#: its own: measured off the trees rather than estimated, `HEAD` is **50,386,623** and 3.8%
#: drift, *inside* the tolerance, and this landing adds **844,031** to make it 5.6% and fire.
#: So 1,863,049 (69%) predates it and 844,031 (31%) is this commit's.
#:
#: **And 569,424 of that 844,031 is one file** — `src/pyfiji/ij1/glyph_pixels.txt`, the
#: largest single file any landing in this ledger has added, and 67% of the landing. It is a
#: measured glyph atlas: three coverage levels per pixel of every glyph's ink box, for 224
#: code points at four sizes in two styles with antialiasing on and off. The next four
#: entries together (`drawstring-reference.tsv`, the two `.js` oracles, `text_blend.txt`) are
#: 164,681, and every Python and prose change in the landing — nine files, two of them new —
#: is the remaining **109,926**.
#:
#: **So this is the first entry where the separating term is neither *cells* nor *whether the
#: ticket brings its own oracle*, and both of those readings get it wrong.** The band above
#: concluded the term is *whether the ticket needs a new oracle*; this ticket needed two and
#: took them, and they are not where the bytes went — the two reference tables are
#: **100,918** between them, *under* the 126 KB floor that reading set for an
#: oracle-bringing landing, which on its own would have filed this ticket with #511 and
#: #508 as a landing that re-read what was already here. The bytes are in a **run-time asset**, which is a third category this ledger has
#: not had to name: not a reference the tests diff against, but a table `src/pyfiji` *reads
#: at run time* in order to work at all, like `font_advances.txt` and `glyph_ink.txt` before
#: it.
#:
#: That distinction is worth keeping because it predicts differently. An oracle's size tracks
#: how many cases a ticket graded, and a ticket can always grade fewer. A run-time asset's
#: size tracks **what the port could not compute**, and the only way to shrink it is to find
#: a formula — which is exactly what #18, #378 and #563 each measured and each found there is
#: not one. `glyph_pixels.txt` is already restricted to four of the nineteen sizes its two
#: sibling tables carry, and that restriction is a *refusal* in `fonts.glyph_pixels`: at
#: 569,424 bytes over four sizes it is **142,356 per size** — both styles and both
#: antialiasing settings — so carrying the other fifteen would be about 2.1 MB, four times
#: the whole landing. So the queue's remaining text rows have a
#: byte price attached to them that no other backlog row has, and this is the entry that says
#: so before one of them is taken.
#:
#: **The per-landing figure is 208 KB against the band above's 258**, which is the lowest
#: mean this ledger has recorded, and the spread is **13.7 to one** — the same 61,826 at the
#: bottom and 844,031 at the top. Both ends moved: the mean fell while the top rose, which
#: can only happen when the distribution gets *more* skewed, and it is now one landing
#: carrying 31% of a thirteen-landing band. The queue holds **32** tickets
#: (`tests/test_menus.py`'s `TICKETS`); at this band's **median** rather than its mean that is
#: well under 5 MB, and the mean is now actively misleading, which is what a 13.7-to-one
#: spread means and is why this entry quotes both.
#:
#: **51,230,654 -> 53,913,146 with [#596](https://github.com/aseeber/PyFiji/issues/596)**,
#: +2,682,492 (+5.2%), and the attribution is the point rather than the total: **126,994 of
#: it is this ticket** and the other **2,555,498 came in on main through fifteen squash
#: merges**, which run no local hook, so the drift sat at 4.99% on `f40283f` with nothing to
#: report it. Per merge, read off `git ls-tree -r -l`:
#: `76c7145` +42,701, `2ae5b67` +259,964, `df0b3fc` +151,101, `44693f3` +318,915,
#: `45b7cf7` +457,165, `cee66a9` +436,204, `4cc00d6` +120,446, `b9ecd1d` +129,303,
#: `27b4edb` +75,275, `b76a467` +178,183, `f800a74` +117,197, `17f2cc4` +160,283,
#: `fb284a6` +89,311, `daeefcf` +4,516, `f40283f` +3,543. The two largest, `45b7cf7` and
#: `cee66a9`, are #570's plot profile and #578's macro-language core, 35% of the band
#: between them.
#:
#: **The figure was read off the index twice and the ticket's own two commits are why.** The
#: WIP save that crossed the band recorded 53,898,203 and said *the landing re-reads this
#: for whatever the finished work adds*; the landing re-read it and the finished work added
#: 14,943 more, in eleven stale pins and two corrected sections. A constant whose tense is
#: *the index at commit time* has no other way to be right across a commit pair, which is
#: `tools/tracked_size.py`'s whole argument for being a hook and not a test.
#:
#: **53,913,146 -> 56,652,998 with [#630](https://github.com/aseeber/PyFiji/issues/630)**,
#: +2,739,852 (+5.08%), and the attribution is again the point. **133,089 of it is this
#: ticket** and the other **2,606,763 came in on main through sixteen squash merges**, which
#: run no local hook — so the drift sat just under the band with nothing to report it, exactly
#: as the entry above describes. Per merge, read off `git ls-tree -r -l` at each first-parent
#: commit from `24c181d` (where the entry above was measured) to `e62e336`:
#: `a0baeaa` +184,480, `58a99e9` +134,224, `5931533` +94,251, `94a5d8b` +151,169,
#: `14a2087` +87,132, `1f8584e` +103,915, `986e5c4` +186,518, `f122718` +223,334,
#: `a3e5f75` +89,532, `5a16a5a` +172,891, `c0c2380` +157,874, `68d27a2` +156,714,
#: `867035e` +121,234, `8dbc252` +75,849, `cdcc093` **+518,553**, `e62e336` +149,093.
#:
#: **The largest is 20% of the band on its own and the entry above predicted it by name.**
#: `cdcc093` is [#629](https://github.com/aseeber/PyFiji/issues/629), and what it carries is
#: `src/pyfiji/ij1/glyph_pixels_grey.txt` — a **run-time asset**, the third category this
#: ledger named at #596 precisely because *"a run-time asset's size tracks what the port could
#: not compute"* and *"the queue's remaining text rows have a byte price attached to them that
#: no other backlog row has"*. That paragraph ends *"this is the entry that says so before one
#: of them is taken"*. One was taken, and it cost half a megabyte. The prediction held to the
#: category and to the order of magnitude, which is the most this ledger has ever been able to
#: claim in advance.
#:
#: **AND CROSSING THE BAND FALSIFIED THREE SENTENCES THAT HAD DELIBERATELY AVOIDED A NUMBER.**
#: The entry at #48 removed *"eleven times the repository"* because a derived ratio goes stale
#: whenever either term moves, and three places then wrote the same claim as a **magnitude**
#: instead — *"several times the repository"* here and in `tests/test_cache_samples.py`, and
#: *"an order of magnitude smaller"* in `ij1/url_opener.py`. 66,067,704 against this figure is
#: **1.17**, so all three were false, and the one that was furthest out is the one that
#: avoided digits hardest. Removing the digits solved the staleness of the digits and not of
#: the claim; the three now give both measured figures and no multiple at all.
#:
#: **Re-baselined at the Batch 28 branch cut (off Batch 27 `aa48d24f`)**, after Batches 1–27
#: brought the index to 62.52 MiB (+4.9% over 59,600,673, within 58 KB of the 5.0% ceiling).
#:
#: **Re-baselined at the Batch 40 branch cut (off Batch 39 `116518c1`)**, after Batches 28–39
#: brought the index to 62.45 MiB (+4.7% over 62,522,232, within 164 KB of the 5.0% ceiling).
#:
#: **Re-baselined at the Wave 21 cut (off Wave 20 `e8ba6ab6`)**. Growth from 65,483,684 (Batch
#: 40, `cbf449b9`) to 68,644,078 (`e8ba6ab6`) is +3,160,394 bytes, +4.8%, leaving 113,790 bytes
#: (111 KiB) under the 5.0% ceiling. Attributed: Batches 40–42 and the v0.5.0 Fijera rebrand
#: (`809782fb`–`cbdcabe2`); Waves 0–12 conformance, Layer-B, JOSS and docs (`b3957ae2`); Waves
#: 13–20 (`e8ba6ab6`): the repaired Tier-2 gate, conformance 117/240, portable 108/108, 21
#: Layer-B suites, and ZIP64 and format hardening.
#:
#: **Re-baselined at M1+M2+M3 (`batch/post-tiers13-verify-docs` + `batch/hardening-tiers13` +
#: `batch/scale-perf-capabilities`, 2026-12-27)**. Growth from 68,644,610 reflects
#: `batch/v0.7.0-closeout`, `batch/unattended-r1-r4`, `batch/tiers-1-3` (`33 -> 39` Layer-B
#: modules, `169 -> 215` exports, Stage 28 `404 -> 421`), M1 release-doc sync, M2 hardening
#: (6 degenerate suites, Stage 29 `421 -> 427`), and M3 scale/perf speedups + `apply_tiled`
#: (`215 -> 216` exports, Stage 29 `427 -> 428`).
#:
#: **Re-baselined at Wave 1 (`batch/wave1-improvements`, 2026-12-28)**. Growth from 71,819,030
#: reflects `batch/p0-core-p1-ram-transpiler` (`2dafcf20`) plus Wave 1 Tracks 1–4 (`393 -> 395`
#: modules via `ui/function_finder.py` and `ext/bioimaging_plugins.py`, `216 -> 231` API
#: exports, pyramidal `.svs`/`.qptiff`/`.lsm`/`.ims`/`.h5` readers, lazy imports, Day-1 CLI,
#: blocking CI `mypy`, Stage 30 Tier-1 CI `428 -> 432`, and 4 new `test_wave1_*.py` suites).
#:
#: **Re-baselined at Wave 2 (`batch/wave2-improvements`, 2026-12-28)**. Growth from 72,262,658
#: reflects Wave 2 Tracks 1–4 (`macro_to_python` `240/240` + `macro_to_pipeline_yaml` + SciJava
#: `#@` + Bio-Formats `Ext.*`, Layer-A `EDM`/`MaximumFinder` speedups + `apply_tiled` disk sinks,
#: interactive Canvas/Toolbar/ColorPicker/Recorder tools, `src/ij/` Jython idioms + `src/ij/text.py`
#: + vector SVG figures [`231 -> 233` exports] + `ProvenanceRecorder.to_pipeline_yaml()`, Stage 31
#: Tier-1 CI `432 -> 436`, and 4 new `test_wave2_*.py` suites).
#:
#: **Re-baselined at Wave 3 (`batch/wave3-improvements`, 2026-12-28)**. Growth from 72,769,476
#: reflects Wave 3 Tracks 1–4 (3D nuclei/cytoplasm segmentation + serpentine/3D/stage stitching,
#: chunk-aligned Dask + AnnData spatial + `ext/spatialdata_bridge.py` + `npe2` Napari plugin
#: `ext/napari_npe2.py`/`ext/napari.yaml` [`395 -> 397` modules, `40 -> 42` Layer-B modules,
#: `49 -> 51` display-free modules], `api.py` signature fixes + 8 Wave 3 exports [`233 -> 241`],
#: opt-in parallel non-Qt Tier-2 `batch-gate` sharding + `tests/_helpers.py`, Stage 32 Tier-1 CI
#: `436 -> 440`, and 4 new `test_wave3_*.py` suites).
#:
#: **Re-baselined at `v0.7.0-rc` (`batch/v0.7.0-rc`, 2026-12-28)**. Growth from 73,185,613
#: reflects `v0.7.0` hardening Tracks 1–4 (YAML block scalars in `ext/pipeline.py`, `src/ij/`
#: `outline()`/`skeletonize()`/batch-mode `IJ.open(path, n)`, `17`-file `mypy`+`numpy` CI,
#: `napari.yaml` wheel verification, `AboutBox` `330x270` bare-install fallback & `SUBTYPE_TEXT`
#: overlays, `macro_to_python` `130 -> 240/240` strict `spec.check()` parity [`9,859 -> 9,886`
#: defs], public doc accuracy refresh, Stage 33 Tier-1 CI `440 -> 444` under `-m "not slow"`,
#: and 4 new `test_v070_*.py` suites).
TRACKED_BYTES = 73_285_768
#: 5% — wide enough that an ordinary commit does not fail the suite, narrow enough that a
#: change of the kind #58 made (+8%) does. A *ratio* rather than a byte count, because what
#: the figure is used for is always a ratio.
TRACKED_TOLERANCE = 0.05


def tracked_bytes() -> int | None:
    """The summed size of every blob in the **index**, or None outside a git checkout.

    Three choices here, each of which was wrong first:

    **Not `du` over `git ls-files`.** That measures the *working tree*, where
    `core.autocrlf` has expanded every text file's line endings — it reads 7.09 MiB where
    the blobs are 7.03. A repository-size argument is about what is stored, and a 0.9% gap
    is enough to make a figure look re-measured when it has only been re-derived
    differently.

    **Not `git ls-tree HEAD`.** That is the *previous* commit, so a change that adds bytes
    fails its own tripwire until it lands — which is how this function was written, and the
    test went red on the very commit that documented the new figure. The number a document
    quotes is the tree the reader has, so the index is the right tense.

    **Not `git write-tree`.** It gives the right answer and creates a dangling tree object
    to do it; a measurement should not write to the thing it measures.

    So: `ls-files -s` for the staged blob ids, `cat-file --batch-check` for their sizes.
    None rather than a raise when git is absent, because a source tarball is a legitimate
    way to have this file and the caller's job is to skip, not to fail.
    """
    import subprocess

    def _git(*args: str) -> str | None:
        try:
            out = subprocess.run(["git", "-C", str(ROOT), *args],
                                 capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
        return out.stdout if out.returncode == 0 else None

    listing = _git("ls-files", "-s")
    if not listing:
        return None
    # "<mode> <sha> <stage>\t<path>" — stage is 0 unless a merge is in progress, and a
    # conflicted index would double-count, so anything but stage 0 is a refusal to guess.
    shas = []
    for line in listing.splitlines():
        meta, _, _path = line.partition("\t")
        fields = meta.split()
        if len(fields) != 3 or fields[2] != "0":
            return None
        shas.append(fields[1])
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "cat-file", "--batch-check"],
            input="\n".join(shas) + "\n", capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    total = 0
    for line in out.stdout.split("\n"):
        fields = line.split()
        # "<sha> blob <size>"; a missing object prints "<sha> missing".
        if len(fields) == 3 and fields[1] == "blob" and fields[2].isdigit():
            total += int(fields[2])
    return total or None


def _rows(path: pathlib.Path) -> list[dict[str, str]]:
    """A TSV as dicts, explicit UTF-8 — the writers here and in `*_reference.js` both
    write UTF-8 on purpose, and Python would otherwise read windows-1252."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        return []
    header = lines[0].split("\t")
    out = []
    for line in lines[1:]:
        if not line:
            continue
        cells = line.split("\t")
        cells += [""] * (len(header) - len(cells))
        out.append(dict(zip(header, cells, strict=False)))
    return out


def read_menu() -> list[dict[str, str]]:
    """#47's measurement: one row per `getItemCount()` index of the live submenu."""
    return _rows(MENU)


def read_digests() -> list[dict[str, str]]:
    return _rows(DIGESTS)


def read_digests_env() -> list[dict[str, str]]:
    """The digest table's own provenance, in the `what/input/result` shape every
    `*-env.tsv` under `docs/wayfinder` uses.

    It exists because of the caution the same ticket added to `CONTEXT.md`: a digest
    table written from the bytes it certifies has agreed with nothing, so **what
    corroborated it has to travel with it** rather than living only in prose. The row
    that matters is `WHAT AGREED WITH THIS TABLE`. A separate file rather than a comment
    line in the table itself, because `_rows` takes line 0 as the header and a `#` line
    would quietly become the column names.
    """
    return _rows(DIGESTS_ENV)


def env(what: str) -> str:
    for row in read_digests_env():
        if row["what"] == what:
            return row["result"]
    raise KeyError(what)


def quirk(what: str) -> str:
    """One scalar out of #47's quirks table, by its `what` column.

    The value column is called `result`, matching every other `*-quirks.tsv` in
    `docs/wayfinder`: a quirk row is *what was asked, with what input, and what came
    back*.
    """
    for row in _rows(QUIRKS):
        if row["what"] == what:
            return row["result"]
    raise KeyError(what)


def matches(path: pathlib.Path, row: dict[str, str]) -> str | None:
    """`None` if the file is the bytes the row names, else why not.

    One shape rather than three: both `--check` panes and `tests/test_cache_samples.py`
    asked the same question — exists, right length, right digest — and a review found
    the comparison written out three times over.
    """
    if not path.exists():
        return "absent"
    data = path.read_bytes()
    if len(data) != int(row["bytes"]):
        return f"{len(data)} bytes, {row['bytes']} expected"
    if hashlib.sha256(data).hexdigest() != row["sha256"]:
        return "digest differs"
    return None


def fetch(url: str) -> bytes:
    """One file, raising on failure.

    **Not the transcription.** `plugin_installer.download` reports through
    `IJ.error` and returns `None`, which is right for a menu row and useless for a
    fixture that has to say *which* file it could not get and why. This is the repair
    path; `--fetch` below is the faithful one.
    """
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def _pyfiji():
    """`src/` onto the path, once. The tool lives beside the package rather than inside
    it, and both panes below need the transcription."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))


def digest_rows() -> list[dict[str, str]]:
    """The table, built from the bytes now in `build/samples`.

    Ordered by the walk rather than by name, so the file reads in menu order and a
    diff against `open-samples-menu.tsv` lines up.
    """
    _pyfiji()
    from pyfiji.ij1 import url_opener

    out = []
    for label, name in url_opener.sample_image_rows():
        path = SAMPLES / url_opener.sample_file_name(name)
        data = path.read_bytes()
        out.append({"label": label,
                    "argument": name,
                    "url": url_opener.image_url(name),
                    "file": path.name,
                    "bytes": str(len(data)),
                    "sha256": hashlib.sha256(data).hexdigest()})
    return out


def write_digests() -> pathlib.Path:
    rows = digest_rows()
    lines = ["\t".join(COLUMNS)]
    lines += ["\t".join(row[c] for c in COLUMNS) for row in rows]
    DIGESTS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return DIGESTS


def pane_fetch() -> int:
    """Click the row, into the build tree.

    The chdir is the mechanism and it is #46's own documented consequence rather than
    a trick: `Prefs.getImageJDir` reaches `user.dir`, so *launch PyFiji from a
    different working directory and you get a different sample cache*. `prefs.reset`
    afterwards is what makes this a fresh launch rather than a directory change
    mid-session, which ij1 cannot do at all.
    """
    _pyfiji()
    from pyfiji.ij1 import prefs, url_opener

    BUILD.mkdir(parents=True, exist_ok=True)
    os.chdir(BUILD)
    prefs.reset()
    print(f"fetching 36 samples into {SAMPLES.name}/ under the build tree")
    url_opener.URLOpener().run("cache")
    got = sorted(p.name for p in SAMPLES.iterdir()) if SAMPLES.is_dir() else []
    print(f"  {len(got)} files, {sum((SAMPLES / n).stat().st_size for n in got):,} bytes")
    if len(got) != 36:
        print(f"  INCOMPLETE — 36 expected, {len(got)} present")
        return 1
    path = write_digests()
    print(f"  wrote {path.relative_to(ROOT).as_posix()}")
    total = sum(int(r["bytes"]) for r in read_digests())
    if total != int(env("total bytes")):
        print(f"  {DIGESTS_ENV.name} says {env('total bytes')} bytes and this run got "
              f"{total} — the bytes have MOVED UPSTREAM, which is a finding. Update that "
              f"file by hand, including what still corroborates the new digests.")
        return 1
    return 0


def findings(rows: list[dict[str, str]] | None = None,
             samples_dir: pathlib.Path | None = None,
             fiji_dir: str | None = None) -> list[str]:
    """Every complaint `--check` has, each tagged; populations injectable for tests.

    `rows:` the table is not 36 rows; `bytes:` a fetched file is not the row's;
    `install:` `--fiji-dir` has no samples/; `differs:` the install's copy is not the
    row's. **Not complaints, on purpose:** a `build/samples` that was never fetched ("not
    a failure of the table") and no `--fiji-dir` at all (the `DECLINED samples:` line,
    #228 -- an omission the sweep reads, not a failure).
    """
    if rows is None:
        rows = read_digests()
    if samples_dir is None:
        samples_dir = SAMPLES
    bad: list[str] = []
    if len(rows) != 36:
        bad.append("rows: 36 rows expected")
    if samples_dir.is_dir():
        for row in rows:
            if why := matches(samples_dir / row["file"], row):
                bad.append(f"bytes: {row['file']}: {why}")
    if fiji_dir is not None:
        install = pathlib.Path(fiji_dir) / "samples"
        if not install.is_dir():
            bad.append("install: no samples/ under the directory given")
        else:
            for row in rows:
                if why := matches(install / row["file"], row):
                    bad.append(f"differs: {row['file']}: {why}")
    return bad


def _tagged(found: list[str], tag: str) -> list[str]:
    return [f[len(tag) + 2:] for f in found if f.startswith(tag + ": ")]


def pane_check(fiji_dir: str | None) -> int:
    """Verify the table, then optionally the install's own copies."""
    rows = read_digests()
    print(f"digest table: {len(rows)} rows, "
          f"{sum(int(r['bytes']) for r in rows):,} bytes total")
    print(f"  fetched by {env('fetched by')} on {env('fetched on')}")
    agreed = "WHAT AGREED WITH THIS TABLE"
    print(f"  corroborated {env(agreed)} against "
          f"{next(r['input'] for r in read_digests_env() if r['what'] == agreed)}")
    found = findings(rows, SAMPLES, fiji_dir)
    if _tagged(found, "rows"):
        print("  FAIL — 36 rows expected")
        return 1

    print(f"bytes in {SAMPLES.name}/ under the build tree:")
    if not SAMPLES.is_dir():
        print("  not fetched — run --fetch (this is not a failure of the table)")
    else:
        bad = _tagged(found, "bytes")
        print(f"  {len(rows) - len(bad)}/{len(rows)} match")
        for line in bad:
            print(f"  FAIL {line}")
        if bad:
            return 1

    print("cross-check against a Fiji install's own samples/:")
    if fiji_dir is None:
        # The sentence is unchanged and the tag is in front of it: `tools/check_sweep.py` reads
        # `DECLINED <tag>` at the head of a line (#228), and #196 cited this wording as the
        # vocabulary the other declining checks wanted. It keeps it.
        print("  DECLINED samples: not run — pass --fiji-dir to compare "
              "(an omission, not a pass)")
        return 0
    if _tagged(found, "install"):
        print("  FAIL — no samples/ under the directory given")
        return 1
    bad = _tagged(found, "differs")
    print(f"  {len(rows) - len(bad)}/{len(rows)} identical")
    for line in bad:
        print(f"  DIFFERS {line}")
    # **Anything short of all 36 is a failed cross-check, absences included.** This read
    # `return 1 if differ else 0` and let a `0/36 identical` run exit 0, which is exactly
    # the shape this pane exists to refuse: a cross-check that measured nothing must not
    # look like one that agreed.
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fetch", action="store_true",
                        help="download all 36 and rewrite the digest table")
    parser.add_argument("--check", action="store_true",
                        help="verify the table, and the bytes if they are present")
    parser.add_argument("--fiji-dir", default=None,
                        help="a Fiji installation to cross-check samples/ against")
    args = parser.parse_args(argv)
    if args.fetch:
        return pane_fetch()
    if args.check:
        return pane_check(args.fiji_dir)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
