"""Which `--check` clauses this repo's own tests can tell apart from being deleted (#180).

Eleven tickets' worth of instruments now gate a committed asset with a `check()` that prints a
list of complaints and exits non-zero. Two mutation passes found the same defect in two different
tools: **a test that asserts a non-zero exit cannot tell one clause from another**, so a planted
fault trips *a* clause and the suite reports success at catching it.
[#156](https://github.com/aseeber/PyFiji/issues/156) found eleven such clauses in
`tools/outside_jvm.py` (28 mutants, 13 killed); [#157](https://github.com/aseeber/PyFiji/issues/157)
found one more in `tools/macro_fork.py`, one ticket later, in a clause it had just written.

This is the standing form of that finding, and it is a **proxy** rather than a mutation harness.

WHY A PROXY, AND WHAT IT IS EXACT ABOUT
---------------------------------------
The question a mutation pass answers for a check clause is: *delete it, does the suite go red?*
The question here is cheaper by a factor of the clause count: **does the clause's append ever
EXECUTE while the tool's own test module runs?**

One direction is a proof rather than an estimate. A clause that never executes cannot be killed
by deleting it -- there is no observation for the deletion to change. So a never-firing clause is
a **guaranteed** mutation survivor, and this tool reports guaranteed survivors, not suspects.

The other direction is not a proof: a clause could fire into a `findings()` list that a test then
ignores. #180 measured that gap and found it empty on the two tools with a known mutation score --
32 mutants over `outside_jvm.py` (17 clauses, all killed) and `macro_fork.py` (15, 13 survived),
against which the proxy agreed **32 times out of 32**, naming exactly the 13 survivors and none of
the 19 kills. It is a gap in the argument all the same, and
`docs/agents/testing-instruments.md` says so.

WHAT THIS DOES NOT SEE, AND IT IS WHY MUTATION IS STILL A PRACTICE
-----------------------------------------------------------------
#157's pass also found five defects that have nothing to do with `check()`: three parameter-parser
branches no specimen exercised, an exclusion that looked redundant and was not, and a regex word
boundary. Those live in the tool's *derivation*, where the failure is a wrong answer rather than an
unaddressable complaint, and **no proxy here would have caught one of the five**. The score is
14 of 14 on check clauses and 0 of 5 on derivation. So this tool replaces the mutation pass for
one half of one function and for nothing else; `docs/agents/testing-instruments.md` carries the
rules the 26 hand-rolled harnesses in `build/` accumulated, because two of the ancestors every one
of them cites -- `mutate37` and `mutate74` -- are already gone from disk.

THE RATCHET, AND WHY IT IS A DEBT RATHER THAN A GATE
---------------------------------------------------
Most clauses never fire today -- `sum(CLAUSE_DEBT.values())` of the swept population, and
BOTH halves of that are read rather than typed, because the denominator here said **429**
while the census reported nearly five hundred (#220). An instrument that reports every one
of them as a failure is a to-do list, and a permanently red instrument is one nobody runs -- which is the failure this tool exists
to prevent. So `CLAUSE_DEBT` pins each tool's count and `check()` goes red only when a count
**grows**: a new clause landed that no test can tell from deletion. A count that *falls* is a
finding too, because an unread pin is how a debt stops being one. Read the live figures off the
report rather than from this paragraph; **this sentence said `five tools are at zero` while
`CLAUSE_DEBT` held nine of them and #196 found it adding the tenth**, which is the same clause
of the same caution the header above already carries about the population count. The tools at
zero are the ones built on a tagged `findings()` with a test per tag, and that is a property
rather than a number: `[t for t, d in CLAUSE_DEBT.items() if d == 0]`.

THE UNIT IS THE PAIR, WHICH IS WHY 21 TOOLS DO NOT GET A SEAM
-------------------------------------------------------------
28 `--check` tools held their complaints inline in `main()` with nothing to enumerate, and #214
ruled which of them are owed a `findings()` seam: **the ones with a `tests/test_<tool>.py` beside
them, 7 of the 28, and no others.** Not the tool, and not the asset it publishes.

The reason is the question at the top of this file. A clause verdict here is *did this append run
while the tool's own test module ran?* -- so with no module there is nothing to run, and a seam
records nothing. That was measured rather than predicted: `NO_TEST_MODULE` held the two tools that
had had a seam and no test module since they were written, they held **7 clauses** between them,
and those seven had returned **no verdict, ever**. A seam on the other 21 would have moved them
from one opaque count into that one.

**Both tuples are empty as of #214's close, and the emptying is what each was for.** The six tools
in `SEAM_OWED` grew a tagged `findings()` with injectable populations and a fault-planting test per
tag; the two in `NO_TEST_MODULE` gained the half actually owed, a test module. All eight came back
at **0 never-firing clauses on the first run**, which is the pattern every tool at zero in
`CLAUSE_DEBT` shares and the only thing that has ever paid this debt down. The residue the ruling
was *about* is untouched: 21 `--check` tools still have neither a seam nor a pair, and for them the
test module is still the half that is owed.

**The alternative worth naming, because it is the one #214's own body proposed**, is *a tool grows
a seam iff some other thing reads its asset* -- derivable, greppable, and parallel to #142's move
of making a ticket a query. It loses on measurement, twice. It selects **25 of the 28**, so it
eliminates three and is a rubber stamp rather than a filter; and **19 of its 25 have no test
module**, so most of what it selects still cannot be swept. Its discriminating half never fires
at all: of 205 committed `docs/wayfinder` assets only **5** are named by no tracked file outside
`tools/`, and not one of the five belongs to an inline tool -- two of them belong to
`cell_reproducibility` and `ij_fixture`, which is the same pair again. And it *excludes*
`fiji_locks`, which publishes no asset and whose `UNMARKED` clause is what makes the lock census
complete for every AFK session that reads it.

`SEAM_OWED` is therefore named and `NO_TEST_FIRST` counted, and they mean different things: a
queue, and a residue whose reason is derived per tool rather than judged. A tool that gains a
test module leaves the count and joins the queue, firing both clauses at once.

    python tools/check_clauses.py                    # the census
    python tools/check_clauses.py --check            # the ratchet
    python tools/check_clauses.py --tool macro_fork  # one pair, every clause named
"""
from __future__ import annotations

import argparse
import ast
import concurrent.futures
import functools
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import types

#: `tools/check_sweep.py` reads this (#196). Green, and it costs about six minutes:
#: one instrumented child process per swept tool, which is the trade this file's own
#: header prices against a full suite run per clause. That is 77% of the whole sweep,
#: so it is opt-in there rather than skipped — `--slow` runs it, and without
#: `--slow` the row says *not run*, which is an omission and not a pass.
BARE_CHECK = "slow: ~360 s, one instrumented run per swept tool; 77% of the sweep"

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
TESTS = ROOT / "tests"

#: Child pytest processes run at once by `census`. Conservative on purpose: each child is a whole
#: test module, and the box is shared with a running Fiji.
DEFAULT_WORKERS = min(8, os.cpu_count() or 1)

# The seam a complaint is appended in. `findings()` is #156's design -- the list split out of
# `check()` so a test can read it -- and `check()` is where the other tools still hold theirs.
SEAM = ("findings", "check")

# Accumulator names measured across the 45 `--check` tools rather than guessed: `out` (29 tools),
# `bad` (15) and `findings` (11) are every name a complaint list carries here.
ACCUM = ("bad", "findings", "out")

# A clause may be legitimately unfireable -- an informational NOTE, or one needing a resource no
# test has. Mark it in the tool's own source, on the clause's first line or the line above:
#
#     findings.append("NOTE no source tree at ...")   # unfireable: a NOTE, not a complaint
#
# The reason travels with the clause instead of with a line number, so it cannot drift. This is
# where #180's "equivalent mutant" goes: recorded with a reason, not pretended to be killed.
UNFIREABLE = "# unfireable:"

# Never-firing clauses per tool, measured 2026-08-22 by this tool. A count that GROWS is the
# finding; a count that falls is a pin to lower. The tools AT zero are the ones built on a
# tagged `findings()` with a test per tag, which is the whole of what pays this debt down --
# and that is a property, not a number: `[t for t, x in CLAUSE_DEBT.items() if x == 0]`. This
# comment said `four` while the dict held ten, which is the header's own stale-sentence
# clause happening again eighty lines below where it is stated (#220).
#
# **Measured where `build/ij1src` is present.** A clause behind `if TREE.exists()` reads
# differently without it, and #161 measured that only 3 of 25 Fiji-side instruments reproduce
# their table off a machine with no Fiji. So a sandbox reading these pins will disagree, and the
# disagreement is the environment rather than a regression.
CLAUSE_DEBT = {
    # 0 from the first run, and it took one added test to get there: `check_clauses
    # --tool cause_bounds` named the `newimage` clause's absent-row branch as a
    # GUARANTEED survivor before any test reached it (#220).
    # 0 from the first run, and the seam was built before the clauses were: all seven of
    # `bullet_citations`' tags have a fixture that plants a fault only that tag catches, and
    # the two-directional debt pair is plantable because `findings()` takes its `debt` as an
    # argument -- its one live entry is a file no test may write to (#216).
    # The eight #214 left owed, all 0 from the first run of their seam. Six grew a
    # `findings()` with injectable populations, and two -- `cell_reproducibility` and
    # `ij_fixture` -- had had a seam since they were written and gained the half that was
    # actually owed, a test module. `tracked_size` carries one clause because `--check` has
    # one failure predicate: an unmeasurable tree is not an oversized one, so that branch
    # exits 0 and is no complaint at all.
    # 0 from Wave 56 (batch/next-56-57): 5/5 clauses fire via synthetic-fault tests.
    "affine_fit_survey": 0,
    "bridge_rows": 0,
    "bullet_citations": 0,
    # 0 from Wave 42.3 (batch/next-42-43): 7/7 clauses fire via synthetic-fault tests.
    "canvas_pixels_survey": 0,
    "cause_bounds": 0,
    "cell_reproducibility": 0,
    "caution_numbers": 0,
    "check_clauses": 0,
    "check_sweep": 0,
    "claim_audit": 0,
    "class_census": 0,
    # 0 from the first run of a new tool (#211). Twenty-one clauses with a fault-planting test
    # each and one `NOTE` marked unfireable. One of the twenty-one had to be **re-derived** to
    # get there: the `arms` clause first compared ij1's own branch ladder against the authored
    # `RULINGS`, so it fired beside every plant into that dict and could not be told from
    # `unruled` or `spare`. Joined to the committed table's args instead, it is a clause about
    # ij1 rather than about the ruling, and the two plants are clean.
    "clipboard_fidelity": 0,
    "command_effects_join": 0,
    # 0 from Wave 78 (batch/next-78-81): 6/6 clauses fire via offline tests in test_command_survey.py.
    "command_survey": 0,
    # 0 from Wave 56 (batch/next-56-57): 4/4 clauses fire via synthetic-fault tests.
    "dialogpos_survey": 0,
    # 0 from Wave 42.1 (batch/next-42-43): 7/7 clauses fire via synthetic-fault tests.
    "dicom_dictionary": 0,
    # 1 -> 0 in Wave 46.1 (batch/next-46-47): fixed :1978 tautology (set(counts) - set(OUTCOMES)) + synthetic-fault test.
    "empty_cells": 0,
    # 0 from the first run, and it is the tool #214 converted to show what the ruling costs:
    # three complaints that were three `print`s and an `int` counter in `main()`, so this proxy
    # read ZERO clauses here and any one of the three was deletable with all 29 tests green.
    # `UNMEASURED` had no test at all. The three populations had to become injectable before any
    # clause could be planted alone -- all three are silent over the real tree, which is the same
    # shape `scijava_index` and `prose_pins` record, in the other direction: there a synthetic
    # corpus tripped everything, here the real one trips nothing.
    "fiji_locks": 0,
    # 0 from Wave 67 (batch/next-66-69): 3/3 clauses fire via offline tests in test_hdf5_writer_survey.py.
    "hdf5_writer_survey": 0,
    "ij_fixture": 0,
    # 40 -> 0 in Wave 31.2 (batch/next-31-32): synthetic-fault tests in test_image_census.py fire all 40 clauses.
    "image_census": 0,
    # 0 from Wave 42.3 (batch/next-42-43): 4/4 clauses fire via synthetic-fault tests.
    "import_survey": 0,
    # 0 from Wave 56 (batch/next-56-57): 4/4 clauses fire via synthetic-fault tests.
    "install_drift": 0,
    "interlaunch": 0,
    # 0 from Wave 56 (batch/next-56-57): 4/4 clauses fire via synthetic-fault tests.
    "jar_plugins": 0,
    "jdk_decoders": 0,
    "join_keys": 0,
    # 0 from Wave 110 (batch/desktop-dx-tier2): 4/4 clauses fire via offline tests in test_launch_forms.py (Batch AO).
    "launch_forms": 0,
    "line_citations": 0,
    "macro_flag_reach": 0,
    # 12 until [#225](https://github.com/aseeber/PyFiji/issues/225), which added two clauses
    # (`TERMINAL_ELSE`, `SPAN_UNION`) with a fault-planting test each and gave `OVERLAP` the one
    # it had never had. That last is the load-bearing half: the number #225's entire finding is
    # about was asserted by a clause nothing could tell from being deleted.
    # 11 -> 0 in Wave 32.2 (batch/next-31-32): synthetic-fault tests in test_macro_fork.py fire all 28 fireable clauses (+1 unfireable).
    "macro_fork": 0,
    # 30 until [#193](https://github.com/aseeber/PyFiji/issues/193), which added eight clauses,
    # gave seven of them a test that plants a fault only that one catches, marked the eighth
    # unfireable with its reason, and split `check` into a `findings` seam so a test could read
    # which clause fired at all. The fall is the pin's own rule working: a count that grows is
    # the finding and one that falls is a pin to lower.
    #
    # **27 -> 26 with [#352](https://github.com/aseeber/PyFiji/issues/352), and that ticket
    # edited no test of this tool.** What it did edit is the tree the tool reads: it retired
    # `ij.process.FHT` from `command_survey.MECHANISM_NAMES`, retired `SITES`' key with it --
    # which this tool's own `vocabulary` clause is what *required* -- and re-derived
    # `docs/wayfinder/mechanism-reach.tsv` and its `DIGEST`. So one clause that no test could
    # previously tell from being deleted now can, and the cause is a changed asset rather than
    # a new assertion.
    #
    # **Which clause it is was not identified, and saying so is cheaper than guessing.** The
    # reading that would settle it is `tools/check_clauses.py --tool mechanism_reach` run
    # against this commit's parent and against this commit, diffed on the `NEVER FIRES` column;
    # each run is about five minutes and #352's session had a 31-minute suite in flight. The
    # pin is lowered on the tool's own derivation, which is what it is for -- a count that grows
    # is the finding and one that falls is a pin to lower -- and the attribution is owed to
    # whoever next touches this entry.
    #
    # **26 -> 27 with [#333](https://github.com/aseeber/PyFiji/issues/333), which is the reading
    # above being taken and coming back with NO clause having moved.** That ticket touched this
    # entry, so it owed the attribution, and it ran exactly the diff the paragraph asks for:
    #
    #     --tool mechanism_reach at 1daf978 (#352's parent):  38 clauses, 27 + 1 unfireable
    #     --tool mechanism_reach at 79372f7 (#352 itself):    38 clauses, 27 + 1 unfireable
    #     --tool mechanism_reach on #333's branch:            38 clauses, 27 + 1 unfireable
    #
    # The three verdict columns are **identical, clause for clause**. So the fall #352 recorded
    # happened on neither side of its own commit: the pin went to 26 against a tree that read 27,
    # and `--check` has been red on `main` from that merge until this one. The number here is the
    # one all three runs measure, and the entry is restored rather than raised -- #333 built two
    # modules that add two rows to `MECHANISM_GAPS`, which this tool's `second-reading` clause
    # reads, and the with/without diff over those two modules is empty as well.
    #
    # **The lesson is the one #352's own paragraph was written to prevent, arriving one entry
    # later.** A pin lowered without the reading that would attribute the fall is a number nobody
    # measured, and here it was wrong in the direction that turns a ratchet red for every ticket
    # behind it. A count that falls is a pin to lower *once somebody has watched it fall*.
    # 27 -> 0 in Wave 31.3 (batch/next-31-32): synthetic-fault tests in test_mechanism_reach.py fire all 37 fireable clauses (+1 unfireable).
    "mechanism_reach": 0,
    # 45 -> 0 in Wave 32.1 (batch/next-31-32): synthetic-fault tests in test_menu_census.py fire all 45 clauses.
    "menu_census": 0,
    # 0 from Wave 118 (brief/w118-2): 4/4 clauses fire via offline tests in test_menupopup.py.
    "menupopup": 0,
    # 0 from Wave 71 (batch/next-70-73): 3/3 clauses fire via offline tests in test_menutree.py.
    "menutree": 0,
    # 0 from Wave 110 (batch/desktop-dx-tier2): 16/16 clauses fire via offline tests in test_native_filedialog.py (Batch AO).
    "native_filedialog": 0,
    # 58 -> 0 in Wave 31.1 (batch/next-31-32): synthetic-fault tests in test_options_census.py fire all 58 clauses.
    "options_census": 0,
    "outside_jvm": 0,
    # 0 from the first run of a new tool, after the same treatment #193 gave `mechanism_reach`:
    # eleven clauses, ten with a fault-planting test, one import guard marked unfireable.
    "port_barrier": 0,
    # 0 from Wave 56 (batch/next-56-57): 5/5 clauses fire via synthetic-fault tests.
    "prefs_isolation": 0,
    # 0 from the first run of a new tool (#241). Three clauses, all three tagged and firing:
    # `stale`, `population` and a `NOTE`. The floor the `population` clause reads had to
    # become **injectable** before either of the other two could be planted alone -- a
    # synthetic corpus is always under an absolute floor over the real tree, which is the
    # lesson `scijava_index` below records in the other direction.
    "prose_pins": 0,
    # 2 -> 0 in Wave 2A: pure offline findings() seam + synthetic-fault tests in test_qt_origins.py
    # fire all 4 clauses (RED_ON_PURPOSE remains for #201 live-install expiry).
    "qt_origins": 0,
    # 0 from the first run (#235). Its verdict KINDS -- OFF THE END, SITE, METHOD, REFUSAL and,
    # since #230, NO SUCH MEMBER -- share one append, so this proxy counts them as one clause
    # and cannot tell them apart; `tests/test_range_citations.py` plants a fault per kind and
    # asserts the kind, which is a finer grain than the seam has. A fifth kind therefore costs
    # this pin nothing and owes a test there instead, which is where #230 paid it.
    "range_citations": 0,
    # 9 -> 0 in Wave 26.3 (batch/next-25-26): all 9 check() clauses now fire via synthetic-fault tests.
    "recorded_defaults": 0,
    # 0 from Wave 42.1 (batch/next-42-43): 2/2 clauses fire via synthetic-fault tests.
    "redaction_sweep": 0,
    # 0 from Wave 42.3 (batch/next-42-43): 4/4 clauses fire via synthetic-fault tests.
    "roi_bounds_survey": 0,
    "run_order_tiers": 0,
    "sampled_cells": 0,
    # 0 from Wave 42.2 (batch/next-42-43): 4/4 clauses fire via synthetic-fault tests.
    "samples_survey": 0,
    # 0 from the first run, and one clause got there the hard way: `collides` was
    # **unreachable** in the first draft, because `declarations()` deduplicated before the
    # `Counter` that guards against duplicates ever saw one — #156's defect inside the clause
    # written to guard against it. Moving the dedup to `menu_paths` made it fireable, and two
    # absolute counts over the team's install (`SPELLINGS`, `DISAMBIGUATED`) had to become
    # injectable before any *other* clause could be planted alone: a synthetic fixture trips
    # both whatever it is testing. #199.
    "scijava_index": 0,
    # 0 from Wave 60 (batch/next-60-61): 3/3 clauses fire via synthetic in-memory tests in test_session_witness.py.
    "session_witness": 0,
    # 44 and 18 until [#213](https://github.com/aseeber/PyFiji/issues/213), which is the largest
    # fall this pin has recorded and the first one taken on a tool that was not being changed for
    # another reason. Both are `findings()` seams with a tagged clause and a fault-planting test
    # per tag; `unreset_channel` had to have its complaint list SPLIT out of `check()` first, and
    # its report generator renamed to `sections()`, because `findings()` was the name of the prose.
    # The two were chosen over the bigger three because #186, #187 and #209 all turn on what they
    # say -- and they are the pair this file's own RED_ON_PURPOSE note is about, which is the other
    # reason: a clause that fires from the environment and a clause that fires from a test are
    # indistinguishable to this proxy until some test fires it on purpose.
    "settle_and_sweep": 0,
    # 0 from the first run. All ten of `silent_arms`' tags have a fixture that plants a fault
    # only that tag catches, and all five pins -- the floor, the row exposure, the per-gate
    # census, the `RULED` debt and `COLLIDING_ITEMS` -- are injectable arguments to `findings()`
    # for the reason recorded here against `scijava_index`: a figure taken over the real tree
    # trips on any synthetic fixture, so without that every other clause is untestable alone.
    # The gate census is the one worth noticing -- it pins what each gate REJECTS rather than
    # what survives it, which is how #195's own site model was found to be one layer too high
    # (#195).
    "silent_arms": 0,
    # 0 from Wave 42.1 (batch/next-42-43): 13/13 clauses fire via synthetic-fault tests.
    "stackwindow_survey": 0,
    "static_writers": 0,
    "tracked_size": 0,
    "unreset_channel": 0,
    # 0 from Wave 42.2 (batch/next-42-43): 2/2 clauses fire via synthetic-fault tests.
    "url_open_survey": 0,
    # 17 -> 0 in Wave 31.2 (batch/next-31-32): synthetic-fault tests in test_window_census.py fire all 17 clauses.
    "window_census": 0,
    # 25 -> 0 in Wave 32.2 (batch/next-31-32): synthetic-fault tests in test_write_census.py fire all 35 clauses.
    "write_census": 0,
    # 0 from Wave 58 (batch/next-58-59): 5/5 clauses fire via synthetic-fault tests.
    "zproject_survey": 0,
}

# A red test module makes every clause verdict unsound -- a failure can abort the run before a
# clause is reached, and #180 hit exactly that: `settle_and_sweep` and `unreset_channel` each read
# one clause hotter in a worktree missing their `build/` artifacts than in the real tree. So a red
# module is a finding, and a module red ON PURPOSE is named here rather than skipped, because a
# silenced reference is how a measurement expires unnoticed.
RED_ON_PURPOSE = {
    "qt_origins": "#201: a driven geometry reference predates a jar that entered plugins/",
}

# Tools with a seam but no `test_<tool>.py` beside them, so no module whose passing could address
# a clause. Derived by `residue()`; pinned by name so a new one is visible.
#
# **Empty since [#214](https://github.com/aseeber/PyFiji/issues/214) was closed out**, and the
# emptying is the measurement the paragraph above asked for rather than a relaxation: the two
# tools that had held a seam and no module since they were written -- `cell_reproducibility`
# (6 clauses) and `ij_fixture` (1) -- got one each, and all seven returned a verdict on the
# first run. A new entry here is a new tool that grew a seam before a pair.
NO_TEST_MODULE: tuple[str, ...] = ()

# Tools taking `--check` with no `findings()`/`check()` seam at all -- their complaints are inline
# in `main()`, so there is nothing here to enumerate. This was ONE count of 28 until
# [#214](https://github.com/aseeber/PyFiji/issues/214), and one count cannot say which of the two
# states a tool is in: *owed a seam* or *not yet reachable at all*. The question that separates
# them is the one this whole tool is built on -- a clause verdict is `did this append run while
# `tests/test_<tool>.py` ran?`, so with no test module beside it there is nothing to run and a
# seam records nothing. `pairs()` says the same thing in code: the unit is the PAIR.
#
# So: a tool with a test module and no seam is a queue entry, named. A tool with neither is
# blocked on the test module, which is the half that is actually owed, and counted.
#
# **Measured, not predicted**: `NO_TEST_MODULE` below held the two tools that had had a seam
# and no test module since they were written. They hold 7 enumerable clauses between them
# (`cell_reproducibility` 6, `ij_fixture` 1) and had contributed **zero** clause verdicts, ever.
# That is exactly what a seam bought without a module, and it is why the other 21 do not get one.
# Both have a pair since #214's close, all seven clauses fire, and the tuple is empty -- the
# ruling held, and what it ruled out is still ruled out.
# **The queue is empty, and that is what #214 was for.** All six tools named here grew a
# `findings()` seam with a tagged clause and a fault-planting test per tag, and all six came
# back at zero on the first run. Two of them are the shape #214's own body predicted would be
# the expensive part: `claim_audit` already had a `report()` whose twenty prose `out.append`
# lines and an `audit()` appending `Finding` OBJECTS both sat one rename away from this seam,
# and renaming either would have minted dozens of clauses nothing could plant --
# `settle_and_sweep.sections()`'s precedent, taken again rather than re-argued.
SEAM_OWED: tuple[str, ...] = ()

# The residue, counted rather than named because the names move as surveys are added and the
# reason is derived per tool rather than judged: no `tests/test_<tool>.py` exists. A reader can
# check any one of them with a single `ls`. This is *not* "ruled safe" -- it is "not reachable
# yet", and a tool that gains a test module leaves this count and appears in SEAM_OWED, which
# fires both clauses at once.
# 21 -> 13 in Wave 42 (batch/next-42-43): 8 pure-offline tools gained findings() seams and
# fault-planting test_<tool>.py pairs at CLAUSE_DEBT == 0 (43 new clauses, 0 never).
# 13 -> 8 in Wave 56 (batch/next-56-57): 5 pure-offline tools (affine_fit_survey, dialogpos_survey,
# install_drift, jar_plugins, prefs_isolation) gained findings() seams and test_<tool>.py pairs at
# CLAUSE_DEBT == 0 (22 new clauses, 0 never).
# 8 -> 7 in Wave 58 (batch/next-58-59): zproject_survey gained findings() seam and offline PGM tests
# at CLAUSE_DEBT == 0 (5 new clauses, 0 never; check() and read_reference() untouched for join_keys).
# 7 -> 6 in Wave 60 (batch/next-60-61): session_witness gained findings() seam and worktree-safe
# synthetic in-memory tests at CLAUSE_DEBT == 0 (3 new clauses, 0 never).
# 6 -> 5 in Wave 67 (batch/next-66-69): hdf5_writer_survey made h5py lazy and gained findings()
# seam + offline tests at CLAUSE_DEBT == 0 (3 new clauses, 0 never).
# 5 -> 4 in Wave 71 (batch/next-70-73): menutree gained findings() seam and offline tests in
# test_menutree.py at CLAUSE_DEBT == 0 (3 new clauses, 0 never).
# 4 -> 3 in Wave 78 (batch/next-78-81): command_survey renamed headline_findings() -> findings()
# and gained offline tests in test_command_survey.py at CLAUSE_DEBT == 0 (6 new clauses, 0 never).
# 3 -> 1 in Batch AO (batch/desktop-dx-tier2, Wave 110): `launch_forms` and `native_filedialog` moved
# into the sweep (each gained a findings() seam and a test module).
# 1 -> 0 in Wave 118 (brief/w118-2): `menupopup` gained a findings() seam and offline tests in
# test_menupopup.py at CLAUSE_DEBT == 0 (4 new clauses, 0 never).
NO_TEST_FIRST = 0


class Clause:
    """One complaint a tool's check seam can append."""

    def __init__(self, tool: str, seam: str, line: int, text: str, unfireable: str = ""):
        self.tool = tool
        self.seam = seam
        self.line = line
        self.text = text
        self.unfireable = unfireable

    @property
    def tag(self) -> str:
        """The clause's addressable name: the constant text before the first colon, if any."""
        head = self.text.split(":", 1)[0].strip()
        return head if head and len(head) <= 32 and "\n" not in head else ""

    def __repr__(self) -> str:
        return f"<{self.tool}.{self.seam}:{self.line} {self.text[:40]!r}>"


def _const_prefix(node: ast.AST) -> str:
    """The literal text at the front of an appended string -- what a reader could grep for."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        out = []
        for part in node.values:
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                out.append(part.value)
            else:
                break
        return "".join(out)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _const_prefix(node.left)
    return ""


def _is_append(node: ast.AST) -> bool:
    return (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Attribute)
            and node.value.func.attr == "append"
            and isinstance(node.value.func.value, ast.Name)
            and node.value.func.value.id in ACCUM
            and len(node.value.args) == 1 and not node.value.keywords)


def clauses(tool: str) -> list[Clause]:
    """Every complaint `tool`'s check seam can append, in source order."""
    return clauses_in((TOOLS / f"{tool}.py").read_text(encoding="utf-8"), tool)


def clauses_in(src: str, tool: str = "<source>") -> list[Clause]:
    """The same reading, off a string, so a test can plant a clause shape rather than find one."""
    return list(_clauses_in_cached(src, tool))


@functools.lru_cache(maxsize=256)
def _clauses_in_cached(src: str, tool: str) -> tuple[Clause, ...]:
    """Keyed on the text itself, so a planted edit never meets a stale parse."""
    lines = src.splitlines()
    found: list[Clause] = []
    for fn in (n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef)):
        if fn.name not in SEAM:
            continue
        for node in ast.walk(fn):
            if not _is_append(node):
                continue
            # The marker sits on the clause's own line, on its last line, or anywhere in the
            # contiguous comment block above it -- walked rather than probed at a fixed offset,
            # because a reason worth writing is usually longer than one line.
            why = ""
            probes = [node.lineno - 1, node.end_lineno - 1]
            back = node.lineno - 2
            while 0 <= back < len(lines) and lines[back].lstrip().startswith("#"):
                probes.append(back)
                back -= 1
            for probe in probes:
                if 0 <= probe < len(lines) and UNFIREABLE in lines[probe]:
                    why = lines[probe].split(UNFIREABLE, 1)[1].strip()
                    break
            found.append(Clause(tool, fn.name, node.lineno,
                                _const_prefix(node.value.args[0]).strip(), why))
    return tuple(sorted(found, key=lambda c: c.line))


def instrumented(tool: str, sink: str = "_CC_FIRE") -> types.CodeType:
    """The tool, compiled with every check clause reporting that it ran.

    An AST rewrite rather than `sys.settrace`, because tracing is a line event on every frame of
    the process: `tests/test_mechanism_reach.py` runs in 73 s and took **981 s** under a tracer,
    13.4x, which is the difference between a sweep somebody runs and one nobody does. The rewrite
    wraps the appended expression in a call that records the line and returns it unchanged, so the
    complaint text, the list and the exit code are all exactly what they were.
    """
    path = TOOLS / f"{tool}.py"
    return rewrite(path.read_text(encoding="utf-8"), str(path), sink)


def rewrite(src: str, filename: str = "<source>", sink: str = "_CC_FIRE") -> types.CodeType:
    """The rewrite itself, off a string, so a test can watch one clause fire and one not."""
    tree = ast.parse(src, filename=filename)
    for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        if fn.name not in SEAM:
            continue
        for node in ast.walk(fn):
            if not _is_append(node):
                continue
            node.value.args[0] = ast.Call(
                func=ast.Name(id=sink, ctx=ast.Load()),
                args=[ast.Constant(value=node.lineno), node.value.args[0]], keywords=[])
    ast.fix_missing_locations(tree)
    return compile(tree, filename, "exec")


def _fire_in_process(tool: str, testmod: str) -> tuple[set[int], int]:
    """Run one test module against an instrumented `tool`. Returns (lines fired, pytest exit).

    The tool is seeded into `sys.modules` before pytest imports it, so the test module's own
    `import <tool>` gets the instrumented one without the test knowing.
    """
    import pytest

    fired_lines: set[int] = set()

    def sink(line, value):
        fired_lines.add(line)
        return value

    path = TOOLS / f"{tool}.py"
    module = types.ModuleType(tool)
    module.__file__ = str(path)
    module.__dict__["_CC_FIRE"] = sink
    sys.path.insert(0, str(TOOLS))
    # Registered BEFORE the exec, not after: `@dataclass` resolves its own annotations through
    # `sys.modules[cls.__module__]`, so a module still executing is a module not yet there, and
    # `tools/run_order_tiers.py` dies on its first `Verdict`.
    sys.modules[tool] = module
    exec(instrumented(tool), module.__dict__)
    # Give each child its own `--basetemp` (without overriding `%TEMP%`, which tools such
    # as `interlaunch` inspect directly) so parallel workers cannot race in pytest's shared
    # `pytest-of-<user>` cleanup under `-W error` on Windows.
    with tempfile.TemporaryDirectory(prefix="pf-cc-", ignore_cleanup_errors=True) as tmpdir:
        basetemp = str(pathlib.Path(tmpdir) / "bt")
        code = pytest.main([
            str(ROOT / testmod), "-q", "--no-header", "-p", "no:cacheprovider",
            "--basetemp", basetemp,
        ])
    return fired_lines, int(code)


def fired(tool: str) -> tuple[set[int], int]:
    """(lines that fired, pytest exit) for `tool` against `tests/test_<tool>.py`.

    A subprocess per pair, so one module's import-time state cannot leak into the next and a
    module that hard-exits cannot take the sweep with it.
    """
    out = subprocess.run(
        [sys.executable, str(pathlib.Path(__file__).resolve()), "--fire", tool],
        capture_output=True, encoding="utf-8", errors="replace", cwd=str(ROOT))
    for line in reversed(out.stdout.splitlines()):
        if line.startswith("{") and "fired" in line:
            got = json.loads(line)
            return set(got["fired"]), got["exit"]
    raise RuntimeError(f"{tool}: no verdict from the child\n{out.stdout[-2000:]}\n"
                       f"{out.stderr[-2000:]}")


def pairs() -> list[str]:
    """The population: a `--check` tool with a check seam and a test module beside it.

    Derived from the tree rather than listed, so a new instrument joins the sweep by existing.
    """
    out = []
    for path in sorted(TOOLS.glob("*.py")):
        src = path.read_text(encoding="utf-8")
        if '"--check"' not in src or not (TESTS / f"test_{path.stem}.py").exists():
            continue
        if clauses(path.stem):
            out.append(path.stem)
    return out


def residue() -> dict[str, list[str]]:
    """What the sweep does not cover, named rather than implied."""
    seam, no_test, inline = [], [], []
    for path in sorted(TOOLS.glob("*.py")):
        src = path.read_text(encoding="utf-8")
        if '"--check"' not in src:
            continue
        if not clauses(path.stem):
            inline.append(path.stem)
            continue
        seam.append(path.stem)
        if not (TESTS / f"test_{path.stem}.py").exists():
            no_test.append(path.stem)
    # The inline half, split by the question that decides whether a seam would be observed at
    # all (#214). Derived per tool, so neither list is a judgement somebody has to re-take.
    owed = [t for t in inline if (TESTS / f"test_{t}.py").exists()]
    return {"seam": seam, "no_test_module": no_test, "inline_check": inline,
            "seam_owed": owed, "no_test_first": [t for t in inline if t not in owed]}


#: Measured approximate wall-clock durations (seconds) for the heaviest swept tool test
#: modules so parallel `census()` dispatches true stragglers first rather than relying on
#: test file byte size alone.
TOOL_DURATION_WEIGHTS: dict[str, float] = {
    "mechanism_reach": 38.0,
    "join_keys": 30.0,
    "silent_arms": 28.0,
    "command_survey": 28.0,
    "macro_fork": 25.0,
    "empty_cells": 22.0,
    "options_census": 22.0,
    "prose_pins": 18.0,
    "static_writers": 18.0,
    "claim_audit": 18.0,
    "line_citations": 15.0,
    "port_barrier": 12.0,
    "image_census": 12.0,
    "menu_census": 12.0,
    "write_census": 12.0,
    "window_census": 12.0,
    "qt_origins": 10.0,
    "recorded_defaults": 8.0,
    "cause_bounds": 7.0,
    "session_witness": 6.0,
    "bullet_citations": 6.0,
    "clipboard_fidelity": 5.0,
    "scijava_index": 5.0,
    "settle_and_sweep": 5.0,
    "unreset_channel": 5.0,
    "outside_jvm": 5.0,
    "stackwindow_survey": 4.0,
}


def heaviest_first(
    target: list[str],
    weights: dict[str, float] | None = None,
) -> list[str]:
    """Submission order: duration weight desc, then `test_<tool>.py` size desc, name asc.

    Only the order work is *handed out* in; `census` rebuilds the verdicts in `target` order.
    """
    wmap = TOOL_DURATION_WEIGHTS if weights is None else weights

    def key(tool: str) -> tuple[float, int, str]:
        dur = float(wmap.get(tool, 0.0))
        path = TESTS / f"test_{tool}.py"
        sz = path.stat().st_size if path.exists() else 0
        return (-dur, -sz, tool)

    return sorted(target, key=key)


def census(tools: list[str] | None = None, workers: int | None = None) -> dict[str, dict]:
    """Per tool: its clauses, which fired, and whether its module was green while they did.

    `workers` child processes run at once (default `DEFAULT_WORKERS`). Each child is read-only and
    independent, and `executor.map` hands the verdicts back in `target` order, so the result is
    the same dict whatever the width.
    """
    target = list(tools or pairs())
    w = DEFAULT_WORKERS if workers is None else int(workers)
    if w < 1:
        raise ValueError(f"workers must be >= 1, got {w}")
    if w > 1 and len(target) > 1:
        order = heaviest_first(target)
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(w, len(target))) as pool:
            done = dict(zip(order, pool.map(fired, order), strict=True))
        verdicts = [done[tool] for tool in target]
    else:
        verdicts = [fired(tool) for tool in target]
    out = {}
    for tool, (hot, code) in zip(target, verdicts, strict=True):
        found = clauses(tool)
        out[tool] = {
            "clauses": found,
            "fired": sorted(hot),
            "never": [c for c in found if c.line not in hot and not c.unfireable],
            "unfireable": [c for c in found if c.unfireable],
            "exit": code,
        }
    return out


def findings(seen: dict[str, dict] | None = None) -> list[str]:
    """Every clause's complaint, tagged, so a test can assert *which* one fired.

    This tool obeys its own finding: each string opens with its tag, and
    `tests/test_check_clauses.py` plants a fault only one of them catches -- which is why
    `check_clauses` needs no exemption from its own sweep.
    """
    bad: list[str] = []
    got = residue()

    # 1. the population is derived from the tree, and its two exclusions are pinned by name
    if tuple(sorted(got["no_test_module"])) != tuple(sorted(NO_TEST_MODULE)):
        bad.append(f"no-test: tools with a check seam and no test module are "
                   f"{sorted(got['no_test_module'])}, pinned at {sorted(NO_TEST_MODULE)}")
    if tuple(sorted(got["seam_owed"])) != tuple(sorted(SEAM_OWED)):
        bad.append(f"owed: --check tools with a test module and their complaints still inline "
                   f"in main() are {sorted(got['seam_owed'])}, pinned at {sorted(SEAM_OWED)}")
    if len(got["no_test_first"]) != NO_TEST_FIRST:
        bad.append(f"no-seam: {len(got['no_test_first'])} --check tools have neither a seam nor "
                   f"a test module, pinned at {NO_TEST_FIRST} -- a seam alone would not be swept, "
                   f"so the test module is the half that is owed")
    covered = set(pairs())
    missing = sorted(covered - set(CLAUSE_DEBT))
    spare = sorted(set(CLAUSE_DEBT) - covered)
    if missing:
        bad.append(f"unpinned: swept tools with no debt pinned: {missing}")
    if spare:
        bad.append(f"stale-pin: debt pinned for tools no longer swept: {spare}")

    # 2. the ratchet, per tool. A count that FALLS is a pin to lower rather than a pass, because
    #    an unread pin is how a debt stops being one.
    seen = census() if seen is None else seen
    for tool in sorted(seen):
        want = CLAUSE_DEBT.get(tool)
        if want is None:
            continue
        got_n = len(seen[tool]["never"])
        if got_n > want:
            bad.append(f"grew: {tool} has {got_n} clauses no test can tell from deletion, "
                       f"pinned at {want} -- they are at "
                       f"{[c.line for c in seen[tool]['never']][:8]}")
        elif got_n < want:
            bad.append(f"paid: {tool} is down to {got_n} never-firing clauses from {want}; "
                       f"lower the pin in CLAUSE_DEBT")

    # 3. a red module makes its own clause verdict unsound, so it is a finding and not a footnote
    for tool in sorted(seen):
        if seen[tool]["exit"] == 0 or tool in RED_ON_PURPOSE:
            continue
        bad.append(f"red: tests/test_{tool}.py exits {seen[tool]['exit']}, so its clause "
                   f"verdicts are unsound -- a failure can abort the run before a clause")
    for tool, why in sorted(RED_ON_PURPOSE.items()):
        if tool in seen and seen[tool]["exit"] == 0:
            bad.append(f"green-again: tests/test_{tool}.py passes now, and it is listed as red "
                       f"on purpose ({why}); drop it from RED_ON_PURPOSE")
    return bad


def report(seen: dict[str, dict] | None = None) -> str:
    seen = census() if seen is None else seen
    out = ["CHECK CLAUSES: what this repo's tests can tell from a deletion (#180)", ""]
    out.append("  A clause whose append never runs during its own tool's tests is a GUARANTEED")
    out.append("  mutation survivor -- deleting it changes nothing the suite observes.")
    out.append("")
    out.append(f"  {'tool'!s:<24} {'clauses'!s:7} {'fire'!s:6} {'never'!s:6} {'pinned'!s:6}")
    total = never = 0
    for tool in sorted(seen, key=lambda t: (-len(seen[t]["never"]), t)):
        found, nev = seen[tool]["clauses"], seen[tool]["never"]
        total += len(found)
        never += len(nev)
        moved = "" if len(nev) == CLAUSE_DEBT.get(tool) else "  <-- moved"
        out.append(f"  {tool!s:<24} {len(found):7d} {len(found) - len(nev) - len(seen[tool]['unfireable']):6d} {len(nev):6d} {CLAUSE_DEBT.get(tool, '-')!s:6}{moved}")
    out.append(f"  {''!s:<24} {total:7d} {total - never:6d} {never:6d}")
    out.append("")
    got = residue()
    out.append("  NOT SWEPT, and named rather than implied:")
    out.append(f"    {len(got['inline_check'])} --check tools hold their complaints inline in main(), so there is no seam")
    out.append(f"      {len(got['seam_owed'])} of those have a test module beside them and are OWED a seam (#214): {', '.join(got['seam_owed']) or '(none)'}")
    out.append(f"      the other {len(got['no_test_first'])} have no test module, so a seam would move them onto the row")
    out.append("      below rather than into the sweep -- there the test module is the half owed")
    if got["no_test_module"]:
        out.append(f"    {', '.join(got['no_test_module'])} have a seam and no test_<tool>.py beside it, so between them their {sum(len(clauses(t)) for t in got['no_test_module'])}")
        out.append("      clauses have returned no verdict at all -- what a seam buys without a pair")
    else:
        out.append("    no tool has a seam without a test_<tool>.py beside it (#214), so every")
        out.append("      clause in this tree has returned a verdict at least once")
    out.append("")
    out.append("  WHAT THIS CANNOT SEE: a clause that fires into a findings() list a test then")
    out.append("    ignores. #180 measured that gap against 32 real mutants and found it empty --")
    out.append("    32 agreements out of 32 -- but that is an argument and not a proof.")
    out.append("  AND: nothing here sees a defect in a tool's DERIVATION. #157's pass found five")
    out.append("    and this proxy would have caught none of them, so mutation is still a")
    out.append("    practice; docs/agents/testing-instruments.md is where its rules live.")
    return "\n".join(out)


def check(quiet: bool = False, workers: int | None = None) -> int:
    seen = census(workers=workers)
    bad = findings(seen)
    if not quiet:
        print(report(seen))
        print()
        for line in bad:
            print(f"  FAIL  {line}")
        if not bad:
            print("  ok    population derived, every tool's debt at its pin, every module green")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="ratchet on CLAUSE_DEBT")
    ap.add_argument("--tool", help="one pair, with every clause named")
    ap.add_argument("--fire", help=argparse.SUPPRESS)      # the child process of fired()
    ap.add_argument("--workers", type=int, default=None,
                    help="parallel child processes (default: min(4, cpu_count))")
    args = ap.parse_args(argv)
    if args.workers is not None and args.workers < 1:
        ap.error("--workers must be >= 1")

    if args.fire:
        hot, code = _fire_in_process(args.fire, f"tests/test_{args.fire}.py")
        print(json.dumps({"fired": sorted(hot), "exit": code}))
        return 0
    if args.tool:
        seen = census([args.tool])
        hot = set(seen[args.tool]["fired"])
        print(report(seen))
        print()
        for c in seen[args.tool]["clauses"]:
            state = ("unfireable" if c.unfireable else
                     "fires" if c.line in hot else "NEVER FIRES")
            print(f"  {c.seam}:{c.line:<6d} {state!s:<12} {c.tag or '(untagged)'!s:<16} {c.text[:42]}")
        return 0
    if args.check:
        return check(workers=args.workers)
    print(report(census(workers=args.workers)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
