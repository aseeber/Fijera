# Which of the 25 launch instruments actually need the launch — #161

**[Which of the 25 launch instruments actually need the
launch](https://github.com/aseeber/PyFiji/issues/161)** followed
[#160](https://github.com/aseeber/PyFiji/issues/160), which re-took three Fiji-side instruments under
`jjs` and found all three reproduced their committed tables byte for byte. The hope was that the
`fiji-session` queue was much shorter than the census says, and that a sandbox agent could therefore
do more than map #140 allows.

**Measured, the hope is wrong: the queue is shorter by three, or by four if you count generously.**
`tools/session_witness.py --sweep` runs every Fiji-side instrument without the session its header
books; the reading is `docs/wayfinder/session-need.tsv`, and `tools/fiji_locks.py --census` now
prints it beside the declared lock.

Twenty-nine instruments book the session (§5 is why that is 29 and not 27). Three of them are Python
and cannot be handed to a JVM; one is #149's own two-technique probe. That leaves **25 asked the
question**:

| outcome | instruments | |
| --- | --: | --- |
| `differs` | 13 | it ran, and the reading changed |
| `threw` | 7 | it could not run at all |
| **`reproduced`** | **3** | identical — the session was not needed |
| `partial` | 2 | *some* of its tables reproduced |
| `records-both` | 1 | the probe that answers under both |
| `not-a-script` | 3 | Python: `menutree.py`, `prefs_isolation.py`, `launch_forms.py` |

**And a fourth is a hair's breadth away.** `undo_reference.js` reads `differs` on a difference of
**one line** — its own header, `# ij1 1.54p -- Edit > Undo, measured` against the committed
`# ij1 2.14.0/1.54p`. Everything it actually measures about `Edit ▸ Undo` is identical. So the session
contributed a version string to a comment and nothing else, and the honest count is **21 of the 25
needed the session for their substance**, not 22. That distinction only exists because the sweep
records the *kind* of each difference (§4), and it is the difference between "the session changed the
reading" and "the reading recorded that it had one".

## 1. Taking the session away, and every outcome is an answer

| outcome | what it means |
| --- | --- |
| `reproduced` | the committed table came back identical — the session was not needed |
| `differs` | it ran and the reading changed — the committed table is a session's |
| `partial` | *some* of its tables reproduced — the need is per table, not per instrument |
| `threw` | it could not run at all: a null `Menus.getMenuBar()`, a `Java.type` for a Fiji class |
| `timed-out` | it is waiting for something a session would have given it |
| `not-a-script` | Python — `menutree.py` drives the menu API with a `Robot`, the other two launch |
| `records-both` | `prefs_isolation.js`, #149's own two-technique probe |

`threw` is worth dwelling on, because it is the *cheapest* answer and the most conclusive: an
instrument that dies on line 43 with `null has no such function "getComponents"` is an instrument
saying, in the JVM's own words, that it needs the session its header books. That is a **measured**
census entry where before there was a header comment — which `fiji_locks.needs_session`'s own
docstring had already named as a weakness, in advance of anything measuring it.

**The two censuses are kept apart on purpose.** `needs_session()` still reads what the author wrote;
`measured_need()` reads what a JVM found. A census that quietly preferred either would hide the
disagreement, and the disagreement is the only new information.

## 2. `partial` is the outcome the ticket did not anticipate

`import_reference.js` reproduced **2 of its 5** tables and `zproject_reference.js` **1 of 4**. So
"does this instrument need a session" is the wrong shape of question for at least two of them: part
of what they measure is ij1's and part is Fiji's, in one file, and a lock is per process. Neither the
declared census nor a naive sweep can express that; the committed table records it per instrument
with the tables named, which is the most the current unit allows.

## 3. Two instruments write straight into `docs/wayfinder/`

`open_dialog_reference.js` sets `OUT = REPO + '/docs/wayfinder/'` and `menutree.py` names its **nine**
geometry tables there. **Any re-run of either overwrites committed evidence in place** — no scratch
directory, no diff step, and nothing in the output to notice it happened. `menutree.py` is the worse
of the two: it is the `--drive` instrument that needs a real Fiji and a `Robot`, so a botched re-run
silently replaces nine committed geometry tables with whatever the pointer did that time.

Found by building the sweep rather than by reading, and the sweep is now the thing that cannot do
it: `repoint` redirects that spelling into `build/<stem>-jjs/`, `sweep_one` refuses any instrument
whose patched source still names the committed directory, and every committed file is digested
between instruments so a run that changed one stops instead of reporting.

## 4. Three bugs in the sweep, and the third would have confirmed the hypothesis

Each was invisible from the outside — the sweep ran clean and produced a plausible table every time.

* **A guard that read comments.** Twenty-two of these headers name their findings doc under
  `docs/wayfinder/`, so a refusal test on the raw source refused **eleven** instruments on the
  strength of a sentence — including all three #160 had already measured as reproducing.
* **Re-pointing an input.** The first draft moved every `build/...` path an instrument named to a
  `-jjs` twin, to disturb nothing. `build/convert-synth` is where `convert_reference.js` keeps
  synthetic *specimens*: moving it took the inputs away, the instrument produced a shorter table, and
  the sweep reported `differs` for an instrument known to be identical. **A path an instrument names
  is not necessarily a path it writes**, and `build/` is gitignored scratch that costs nothing to
  overwrite — so nothing is moved for its own protection now.
* **Matching the last launch's leftovers.** With `build/` left alone, the output search finds
  whatever is in it — including the previous *launch*'s tables, which of course match the committed
  ones. Without the mtime filter every instrument would have read `reproduced`.

The third is the one to keep. It would not have produced a wrong number in a noticeable direction —
it would have produced **exactly the result the ticket was hoping for**, 26 of 26 needing no session,
and the finding would have been celebrated rather than checked. #160's ninety-sixth caution said a
fix that lands beside three others is not a measurement; this is its sibling: **a measurement that
can only come out one way is not a measurement, and the way to tell is to ask what it would look
like if the instrument under test did nothing at all.**

## 5. The census's population rule excluded two of its own launchers

Asking every session instrument to be swept meant enumerating them, and enumerating them found that
`fiji_locks.instruments()` was **not** enumerating all of them. Its rule was *every `tools/*.js`, plus
the `*.py` files named in `DESKTOP`* — a deliberate choice with a stated reason (most of `tools/*.py`
is a `--compare` half that touches neither lock, and listing 45 of them to say "none" would bury the
ones that matter).

The trouble is which files that rule leaves out. `prefs_isolation.py` and `launch_forms.py` each take
`Lock("fiji-session")` and launch Fiji — they are the most session-bound things in `tools/` — and
neither was in the census, because the rule listed the files somebody had typed into `DESKTOP` rather
than asking which files take a lock. **Both were written by the two tickets that built the lock**
([#149](https://github.com/aseeber/PyFiji/issues/149),
[#160](https://github.com/aseeber/PyFiji/issues/160)), which is how a population rule ends up
excluding exactly the thing it was written to describe: each ticket added a launcher and neither
thought to ask whether the census it had just extended could see it.

Derived now — a `tools/*.py` whose source says `Lock(` or `launch(` is in, whoever wrote it — and the
session set goes from 27 to **29**. `fiji_locks.py` is excluded by name, because it is not a holder of
the lock, it *is* the lock, and it names both by definition. That exclusion is the one piece of typed
data in the rule and there is only one of it.

## 6. An instrument stripped of its Fiji can still reach the desktop

`open_dialog_reference.js` under `jjs` gets as far as showing a **modal native file dialog**, which
owns the screen until the timeout expires. So the sweep holds the `desktop` lock — not
`fiji-session`, because nothing here launches Fiji. The two locks being a set rather than a partition
is #149's finding; this is the first time something needed the second one without the first.

## 6. What was ruled, and what was not

The three that reproduced — `convert_reference.js`, `slice_reference.js`, `tiff_reference.js` —
**keep their locks and their headers.** Moving a header from `--launch` to `jjs` would re-attribute a
committed table to a technique it was not taken with, which is [ADR
0015](../adr/0015-evidence-for-another-implementation.md)'s business and not a scheduler's. What the
measurement buys is the other direction: `fiji_locks.declared_but_not_needed()` lists them, so a
queue can skip them without anyone re-reading a header.

And the reading is about the **committed specimens**, not the instruments for all time.
`slice_reference.js` is the standing example: its header argues it must run in Fiji because
`HandleExtraFileTypes` and Bio-Formats are Fiji's, and for these files neither layer is reached. A
different file would reach them. The lock is a precaution that these specimens do not exercise, which
is a true thing to say about a precaution and not a reason to remove it.

**Map #140's "a cloud or sandbox agent can do exactly half a ticket" is confirmed rather than
corrected.** Three instruments out of twenty-six is not a fan-out.

## 7. Verification

```
python tools/session_witness.py --check
python tools/fiji_locks.py --check
python -m pytest tests/test_session_need.py
```

Tiered as ADR 0017 asks: **derived** (the sweep walks the census, so a new Fiji-side instrument lands
in `unmeasured_sessions()` the day it is added), **fixture** (`repoint`, `live_lines` and
`difference_kind` against inputs built in the test — all three were wrong first, and each now has the
input that would catch the wrongness), and **reference** (the committed table). The sweep itself is
not re-run in the suite: it is 26 JVMs and one of them sits on a modal dialog until its timeout.
`--sweep` is the re-measurement, and it is cheap enough to run by hand.
