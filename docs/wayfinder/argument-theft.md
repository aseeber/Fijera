# A launch beside an operator's own Fiji loses its arguments — #162

**[A launch beside an operator's own Fiji loses its
arguments](https://github.com/aseeber/PyFiji/issues/162)** asked whether a `--launch` taken while
another Fiji is up has its arguments taken away by that Fiji, and whether `fiji_locks.py --launch`
should refuse.

**Measured, it does not, and the reason closes the gap the ticket named.** Read
`tools/launch_forms.py`'s `held` arm; the reading is `docs/wayfinder/launch-forms.tsv`.

## 1. The mechanism, and why it looked like a real hazard

[#160](https://github.com/aseeber/PyFiji/issues/160) read this off a stack trace:

```
org.scijava.console.DefaultConsoleService.processArgs
  net.imagej.legacy.SingleInstanceArgument.supports(:99, :208)
    net.imagej.legacy.SingleInstance.sendArguments(:163, :198)
```

`SingleInstanceArgument` is a `ConsoleArgument` **handler** whose `supports()` call *sends the
arguments over RMI before deciding whether it supports them*. Two measured facts made the hazard
plausible: `--allow-multiple` never reaches the JVM in any argument form, so nothing in the launch
suppresses the attempt; and the address comes from `%TEMP%\ImageJ-<user>-<n>.stub`, which every
instrument's `Runtime.halt(0)` leaves behind. If a **reachable** instance answered, the arguments
would leave and this JVM would sit there with a window and nothing to do.

## 2. Two conditions, and neither loses anything

One Fiji started with no `--run` and left up for 75 s, then one `--launch` of `prefs_isolation.js`
taken from a second directory. Each directory holds its own planted `IJ_Prefs.txt` whose marker names
it, so the probe's own `marker` cell says **whose preferences the reading used** — #149 built that
door and this arm only had to walk through it twice. And **where** the output lands is the second
discriminator: our launch always sets `PYFIJI_RUN_DIR`, so a reading that appeared at
`prefs_isolation.js`'s no-run-dir fallback would have been written by a JVM that never had it.

| | stale stub present | every stub shelved |
| --- | --- | --- |
| ran in our run directory | **yes** | **yes** |
| ran at the fallback path | no | no |
| `marker` (whose preferences) | `launcher` | `launcher` |
| `cwd` | our launcher directory | our launcher directory |
| `ij_instance` | true | true |
| stubs **the holder** wrote | **0** | **0** |
| stubs **the launch** wrote | 0 | **1** |
| `Could not connect to existing ImageJ instance` | yes | **no** |
| elapsed | 10 s | 7 s |

**Nothing was taken.** The launch ran in its own JVM, from its own directory, with its own
preferences, in both conditions — and in seconds, not the minutes a hijacked launch would take.

## 3. Why: an interactive Fiji never advertises itself

The bottom two rows are the answer, and the second condition is what makes them evidence rather than
coincidence. With **every stub moved aside**, so the name was completely free for 75 s:

* the interactive holder wrote **no stub**;
* the `--run` launch wrote **one**.

So only a `--run` launch registers itself as a single-instance listener. An interactive Fiji — the one
an operator opens — never does, whether or not the name is free, so there is nothing for
`sendArguments` to reach. `halt(0)` then leaves the launch's stub behind, which is where every stale
one on this desktop came from.

**That is exactly the population `fiji_locks`' pid lock already serialises.** So the ticket's sharpest
claim — *"the pid lock does not cover this: it stops a second `--launch`, which is two of ours, and
says nothing about a Fiji an operator started from the desktop"* — is true as stated and empty in
effect. The lock does not need to see the operator's Fiji, because the operator's Fiji cannot be the
other end of the handoff.

**And the error message names a file, not a rival.**
`[ERROR] Could not connect to existing ImageJ instance` appeared in the condition with a stale stub
and **not** in the condition without one — with a Fiji up and running in both. So that sentence has
never meant *another Fiji is interfering*; it means *a leftover file points nowhere*. That is precisely
what [#149](https://github.com/aseeber/PyFiji/issues/149) read it as, and the reason four launches went
looking for the wrong defect.

So the ticket's sharpest claim — *"the pid lock does not cover this: it stops a second `--launch`,
which is two of ours, and says nothing about a Fiji an operator started from the desktop"* — is true
as stated and empty in effect. The lock does not need to see the operator's Fiji, because the
operator's Fiji cannot be the other end of the handoff.

## 4. The decision: a note, not a refusal

`fiji_locks.other_fiji()` prints a note naming the mechanism and what was measured; `--launch` and
`--check` both emit it, and `--check` treats it as a note rather than a finding — the same treatment
`stale_stubs()` gets, for the same reason.

Refusing was the other candidate and it is the wrong one. It would block a legitimate launch for a
hazard this configuration does not have, on the strength of a `tasklist` reading rather than a pid
this repo wrote — a false positive with no recourse, in a repo whose lock is careful to name the pid
holding it. What the note *does* buy is the other thing an operator wants: two Fiji windows will be on
screen, so anything that captures the screen is desktop work whatever produced it.

## 5. `ImageJ-win64.exe` hosts the JVM in its own process

Two Fijis up at once showed as two `ImageJ-win64.exe` at ~855 MB each and **no `javaw` at all**. So
the `--dry-run` line #160 read, which begins `javaw …`, describes what the launcher *would* spawn and
not what it does: the launcher loads `jvm.dll` in-process. Two consequences worth keeping —
`taskkill /T /F` on the launcher's pid is sufficient because there is no grandchild, and
`_imagej_running()`'s image-name check is reading the right process rather than a wrapper.

## 6. Two ways the scaffolding nearly ate the answer

Neither is about Fiji, and both cost a measurement.

* **A precondition built on a guess.** The first draft polled for a **new** stub as its readiness
  signal and gave up after 240 s. An interactive Fiji does not write one, so the arm never ran — and
  the failure arrived as a timeout, which reads like *the experiment could not be done* rather than
  *the readiness signal was wrong*. It is an observation now (`stubs_from_holder`), not a precondition.

  Worse, the timeout came with a tidy explanation to hand: the stale stub is marked read-only, so
  surely a new Fiji could not overwrite it. **That explanation is even true** —
  `stubs_from_launch` is 0 with the stub present and 1 with it shelved, so the read-only bit really
  does block a rewrite. It was still the wrong answer to the question asked, because the holder was
  never going to write a stub whether the name was free or not. A true statement that explains the
  wrong thing is the most expensive kind of mistake available here, and the only reason it did not
  stick was running the second condition — which existed to ask *what would this look like if the
  read-only bit were not there at all*.
* **A cleanup that can raise.** The stub-shelving context manager restored in a `finally`, hit a
  read-only file, and threw — discarding the `no-stub` reading it had just spent two Fijis on, after
  the measurement had succeeded. **A `finally` that can fail will throw away the result it was
  protecting.** It never raises now; it reports.

Both are the same error at different heights: the machinery around a measurement is not the
measurement, and when the machinery fails it fails *as if* the measurement had.

## 7. What is still not measured, and is now narrower

A launch taken while **another `--run` launch** is genuinely listening. That is two of ours, the pid
lock refuses it by pid, and reproducing it means defeating the lock on purpose. `fiji-locks.md` §8
declines #61's corrupted-table experiment for the same reason and that ruling stands. The difference
after this ticket is that the unmeasured case is one the repo's own machinery prevents, rather than
one an operator could walk into.

## 8. Verification

```
python tools/launch_forms.py --check
python tools/fiji_locks.py --check
python -m pytest tests/test_launch_provenance.py
```

`--held` is the re-measurement: two Fijis and two 75-second settles, about four minutes, and it holds
both locks for the duration because two Fiji windows are on screen. `~/.imagej/IJ_Prefs.txt` is
digested either side of every launch and was byte-identical throughout — the held Fiji runs from its
own directory with its own planted preferences and is **killed** rather than allowed to quit, because
an interactive Fiji rewrites preferences on a clean exit and none of the operator's belongings are
this ticket's to touch.

Mutation pass: **10 mutants, 10 killed**, after `read_reading` was split out of the walk so a test
could hand it both files, the wrong one, or neither — the fourth time in this line of tickets that a
survivor was really a seam in the wrong place.

**Two mutants are deliberately not in that set, and naming them is the point.** Hardcoding `held()`'s
own reporting lines — `ran_there`, `stubs_from_launch` — changes only what a *re-run* would write, and
nothing re-runs the arm: it costs two Fijis. The committed table is asserted instead, which is the
trade `--live` already makes and the precedent `fiji-locks.md` §8 sets. **A mutant no test can reach is
a gap to write down, not a test to invent**; padding the suite to reach it would have bought a number
and no confidence.
