# Twenty-five launch-produced references, and a launch line that ran nothing — #160

**[Twenty-five launch-produced references, and a launch line that ran
nothing](https://github.com/aseeber/PyFiji/issues/160)** asked how 25 committed reference tables
were produced, given [#149](https://github.com/aseeber/PyFiji/issues/149)'s finding that the launch
command line their instruments' headers record does not run the script.

**The answer is that the line runs the script, #149's finding was wrong, and every one of the 25
tables is sound.** Read `tools/launch_forms.py` and `tools/session_witness.py`; the readings are
`docs/wayfinder/launch-forms.tsv` and `docs/wayfinder/session-witness.tsv`. This is the part that
belongs in neither.

## 1. Ask the launcher, not the launch: `--dry-run` costs two seconds and answers it

The launcher prints the `javaw` command line it would run and exits. So its argument handling is
measurable without a JVM, which makes the whole question cheap — and which nothing had done, in
either ticket, before spending four launches on it.

Six forms, and the five that name a script produce **one** java command line:

```
net.imagej.launcher.ClassLauncher -ijjarpath jars -ijjarpath plugins net.imagej.Main --run <script>
```

| form | separator | flag | java command line |
| --- | --- | --- | --- |
| recorded (26 headers) | before the flag | yes | the line above |
| corrected (#149) | none | yes | **the same** |
| separator inside | between them | yes | the same |
| separator only | before `--run` | no | the same |
| neither | none | no | the same |
| no script | — | yes | `net.imagej.Main`, no arguments |

Two readings fall out of that table, and the second is the one worth keeping:

* **The separator is dropped.** `--` is not an end-of-options marker here; the launcher discards it
  and keeps parsing. So `-- --allow-multiple --run x.js` and `--allow-multiple --run x.js` are the
  same command, and #149's §2 — including the sentence in `measuring.md` that replaced it — was a
  correction to something that was not wrong.
* **`--allow-multiple` never reaches the JVM, in any form.** The launcher's own help says it means
  *do not reuse existing ImageJ instance*; the java command line has no trace of it, and no system
  property carries it. On this install the flag is decoration, and what keeps a second Fiji off a
  shared output path is `fiji_locks.py`'s pid lock and nothing else. That is a stronger reason for
  the lock than the one it was built with.

## 2. Then launch both anyway, because a dry run is an intention

Two things a printed command line cannot show: whether the arguments are handed to an
already-running instance instead, and whether the warning #149 read as fatal appears on a
*successful* run. Both forms were launched at `prefs_isolation.js` from `F:/PyFiji`:

| | recorded | corrected |
| --- | --- | --- |
| ran the script | **yes** | **yes** |
| cells in the reading | 17 | 17 |
| `ij_instance` | true | true |
| `prefs_dir` | `<home>\.imagej` | `<home>\.imagej` |
| `[WARNING] Ignoring invalid argument: --run` | **absent** | **absent** |
| `[ERROR] Could not connect to existing ImageJ instance` | **present** | **present** |
| stale stubs present beforehand | 1 | 1 |

Both `prefs_dir` values are the cell #149's own `repo`/`launch` row committed, so this is not merely
*a* reading — it is the same reading, from the form #149 condemned.

**And the stub error is not a failure.** Both launches were taken with a stale stub present — the
exact condition #149's first failure hit — printed the connect error, and ran the script. So the
sentence that reads like the end of a launch is a stack trace in the middle of a successful one.

## 3. What the four launches were actually spent on

The stack trace names the mechanism, and it is not the one either ticket assumed:

```
org.scijava.console.DefaultConsoleService.processArgs
  net.imagej.legacy.SingleInstanceArgument.supports(:99, :208)
    net.imagej.legacy.SingleInstance.sendArguments(:163, :198)
      java.rmi.ConnectException: Connection refused
```

`SingleInstanceArgument` is a `ConsoleArgument` **handler**, and its `supports()` call *sends the
arguments away over RMI before deciding whether it supports them*. A failed send — a stub whose
owner is dead — lets the next handler have them, and the script runs. A **successful** send hands
the work to the other Fiji, and this JVM starts an interactive window with nothing to do: a launch
that takes four minutes and leaves an empty output directory.

That is the reading for #149's launches 1 and 2, and it is a property of *another Fiji being up*,
not of an argument's spelling. It is deliberately not reproduced here — doing so means holding one
Fiji open while launching another, which is #61's measurement that §8 of `fiji-locks.md` declines
for the same reason. The two remaining failures have committed causes, both of them script bugs
#149 found and fixed in the same sequence: `arguments` is undefined under `--run` (a
`ReferenceError` on line one, before the output file is opened) and an empty `PYFIJI_RUN_DIR` made
the output path drive-relative.

**So four launches, three causes, and the one change that got the credit was the one that changed
nothing.** Three fixes and a fourth edit went in together and the sequence ended green; nothing
distinguished which of them mattered, and the edit with the tidiest story took it. A fix that lands
beside three others is not a measurement — it is a coincidence with an explanation attached.

## 4. Every committed table classified, and three kinds of witness are not one kind

`session_witness.py` classifies all **63** committed tables the 27 `fiji-session` instruments name:

| verdict | tables | what it rests on |
| --- | --: | --- |
| `session-source` | 42 | the instrument dereferences something only a session supplies |
| `session-cell` | 14 | the table holds a value only a running Fiji produces |
| `technique-free` | 6 | a `jjs` re-take reproduces the committed bytes |
| `records-both` | 1 | `prefs-isolation.tsv`, where the technique *is* the subject |

The three are not equally strong and the tool says which is which, because a provenance argument
that hides its own weakest step is the failure this ticket exists to correct. `session-cell` reads
the evidence. `session-source` reads the code — a judgement, and the largest class. `technique-free`
is the only one that settles the question by **removing** it, and it is the one to reach for:

* **The version cell is the cheapest session witness.** `IJ.getVersion()` answers `2.14.0/1.54p`
  only once imagej-legacy has patched ij1; bare ij1 answers `1.54p`. This repo's own tables carry
  both spellings, so the discriminator was already committed in both directions.
* **A bare `1.54p` is not the converse, and calling it one is a false positive that reached the
  first draft.** ij1 writes `ImageJ=1.54p` into the `ImageDescription` of every TIFF it saves,
  under Fiji as much as under `jjs`, so `tiff-descriptions.txt` carried it and read as evidence of a
  `jjs` run. A witness has to be a value the two techniques *disagree* on, and a version string
  that ij1 writes about itself is not one.
* **`fi.intelByteOrder` is not a witness either**, which is worth recording because #89's
  byte-order finding is exactly the risk this ticket was chasing. The team's preferences leave bit
  13 clear and ij1's own field default is clear, so both techniques answer `false` and the cell
  cannot tell them apart. The value that would move is a value nothing here records.
* **`foreign_class` is a measurement, not a pattern.** `jjs` carries exactly one jar, so an
  instrument that calls `Java.type("org.scijava.command.CommandService")` could not have run that
  way — the load throws before any output file is opened. The check reads `ij-1.54p.jar`'s own entry
  list, so it cannot drift from the jar.

## 5. The five tables with no witness, and what re-measuring them said

Five tables from three instruments carried nothing in either the evidence or the code. Rather than
rule on them, all three were re-run under `jjs -cp ij-1.54p.jar` with their output paths re-pointed
— 1.2 s, 2.7 s and 8.4 s — and **every one reproduced the committed table**:

| table | under `jjs` |
| --- | --- |
| `tiff-reference.tsv`, `tiff-descriptions.txt` | identical (187 rows) |
| `convert-reference.tsv` | identical |
| `slice-reference.tsv`, `slice-quirks.tsv` | identical |
| `slice-showinfo.txt` | identical, modulo this repo's own `<fixture>` redaction |

So the answer for the third class is not "it probably came from a session" but **the reading does
not depend on the technique at all**, and `--retake` re-establishes that in thirteen seconds.

**One of the three books a launch it does not need.** `slice_reference.js`'s header explains at
length that it must run in Fiji because two of the four candidate layers — `HandleExtraFileTypes`
and Bio-Formats — are Fiji's rather than ij1's. Measured, the committed reading is byte-identical
under bare ij1: for *these* specimens neither Fiji layer is reached, and the table says so in its
own `reader` column (`FileInfo.fileFormat=8` throughout). The requirement is a sound precaution
against a specimen that would reach them and a description of nothing that happened. Left in the
`fiji-session` census on purpose — the next specimen may differ, and the lock costs a queue rather
than a reading — but the claim is now measured rather than assumed, which is #145's finding
recurring: *a stated requirement nobody tried to do without.*

## 6. The launcher had not drifted, and nothing would have noticed if it had

`ImageJ-win64.exe` and `imagej-launcher-6.0.2.jar` are both dated **2022-09-13**, and this repo's
first commit is **2026-07-24**. So the launcher predates every measurement in it by four years and
cannot have changed under one — which kills the install-drift explanation with a date rather than an
argument.

But that date came from a file modification time nobody recorded. **Nothing in this repo held the
launcher's identity**, so a swap under 27 instruments' feet would have been invisible while every
launch-produced table quietly changed meaning — and `tools/install_drift.py`, whose whole subject is
"what the install has that the measurement never saw", was watching jars and LUTs and not the
program that decides whether a script runs at all. It now carries a third mechanism: the launcher's
size, digest and jar, against the manifest `launch_forms.py` writes.

Not a row gain or loss like the other two, and reported separately for that reason. A drifted
launcher does not add a menu row; it invalidates a technique.

## 7. Verification

```
python tools/launch_forms.py --check
python tools/session_witness.py --check
python tools/install_drift.py --ijpath C:/Utility/Fiji.app --check
python -m pytest tests/test_launch_provenance.py
```

42 tests at ADR 0017's three tiers: **derived** (the classification walks the census and
`docs/wayfinder/`, so a new session instrument or a new table fails on the day it is added, and
`foreign_class` is measured against the jar), **fixture** (both new checks against inputs built in
the test, each in both directions — a `launcher_drift` that cannot say *yes* to a swapped launcher
would leave the gap §6 describes exactly where it was), and **reference** (the committed
`launch-forms.tsv`, whose `parse` arm `--check` re-takes in seconds with no JVM and whose `live` arm
costs two Fijis and is asserted; and the six `technique-free` tables, which `--retake` re-measures
in thirteen seconds inside the suite, because a verdict that rests on a measurement taken once and
never repeated is the shape of the finding this ticket had to correct).

**The mutation pass found the same defect a third time.** Twenty-two hand mutants, eighteen dead at
once, and the **four survivors were all `assert x == []` against a check the repo currently
satisfies** — the walk that must name an unresolved instrument, the `compare` that must name a
missing row, the carry-forward that must keep the expensive arm, and the re-take comparison that
must say *no* to a table that differs. #147 found this shape, #149 found it again, and here it is
in a third ticket's tools. Each was fixed with a positive control rather than a weaker assertion,
and the fourth needed a seam: `same_reading` split out of the walk so a test can hand it a table
that disagrees, which is what #149 had to do to `is_raw_launch_line` for the same reason. Final
**22/22 killed**.

That this keeps happening is itself the finding. A check written to confirm a clean repo has no
failing case to write a test against, so the test that gets written is the one that passes — and it
would pass with the check deleted. **The rule that falls out: any check whose output is a list of
findings owes a test that makes the list non-empty**, and if the production repo cannot produce
one, the seam is in the wrong place.

The comparison in `--retake` is per line rather than per byte, and that is not laziness: this repo
is developed with `core.autocrlf=true`, so the committed `slice-showinfo.txt` checks out with CRLF
while the instrument writes LF. `.gitattributes` records the same hazard for the ij fixture and
`IJ_Props.txt` and reaches the opposite remedy, because there the bytes are the subject and here the
text is. A byte comparison would have failed on every fresh clone.
