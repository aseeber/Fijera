# The mechanism was two doors, one of them waits, and the row nobody read was wrong

Findings from [One detached-process launcher for Show Folder's 7 rows and BrowserLauncher's
5](https://github.com/aseeber/PyFiji/issues/158), on map
[#140](https://github.com/aseeber/PyFiji/issues/140). The second mechanism on
[#150](https://github.com/aseeber/PyFiji/issues/150)'s queue, and the first one whose *name* did not
survive being built.

Read `src/pyfiji/ij1/outside.py`, `src/pyfiji/ij1/browser_launcher.py` and
`tests/test_outside.py`; this is the part that belongs in none of them.

## 1. What landed

| | before | after |
| --- | --- | --- |
| the backlog | 360 | **352** |
| rows that run (`--pane pyfiji`) | 62 | **70** |
| `NotBuilt` | 330 | **326** |
| `NeedsMechanism` | 21 | **17** |
| `MECHANISM_GAPS` entries this class owns | 20 | **16** |
| mechanisms on the queue | 7 | **7** |
| tests | 4661 | **4689** |

Eight rows is the largest drop `test_menus.BACKLOG_ROWS` has recorded, and the reason is the
distinction ADR 0014 draws between a class ticket and a mechanism ticket, seen for the first time
from the backlog's side: **a class ticket takes its own rows out of `NotBuilt` and leaves most of
them refusing; a mechanism ticket takes rows out of the backlog across every class queued behind
it.** Two classes with nothing else in common were freed by one 200-line module.

The queue is still seven mechanisms long. One was retired and one was created — see §4.

## 2. Neither half of the ticket's title is what ij1 does

> *"One mechanism that spawns a detached process and does not wait, serving 12 rows in two
> classes."*

**It is two doors, and #156 had already measured both** one ticket earlier, in the document that
named them (`the-door-and-the-argument.md` §2):

* The seven `File ▸ Show Folder` rows **spawn nothing.** `Runtime.exec(["xdg-open", path])` at
  `SimpleCommands.java:249` is inside `if (IJ.isLinux())` (`:247`); the arm this project's platform
  takes is `Desktop.getDesktop().open(dir)` at `:256-257`, and on a folder Explorer already shows
  it focuses the existing window and starts no process at all.
* The five `BrowserLauncher` rows **wait on purpose.** `openURL` spawns `rundll32` at `:95` and
  blocks on `process.waitFor()` at `:98-100`, with ij1's own reason in a comment above it — *"This
  avoids a memory leak on some versions of Java on Windows"*.

So `waits` is a **field of each handoff, read off the arm that asks**, and not a property of the
facility. A launcher that promised not to wait would have to diverge from ij1 on five of its twelve
rows to keep the promise.

**And waiting is not blocking the UI**, which is the ticket's third clause answered rather than
obeyed: ADR 0009 transcribes ij1's split, every menu click goes through the *threaded* entry point,
and ij1's own `GenericDialog.showHelp` reaches `BrowserLauncher.open` on a `MacroRunner` thread. The
150 ms is paid on a worker in both implementations. Measured: `rundll32
url.dll,FileProtocolHandler` on an unregistered scheme exits **0** after **149.5 ms**, opening
nothing — and 149 ms is exactly what `command-effects.tsv` records as those five rows' `ms_b`. The
cell's timing column was the wait all along.

### Where the ticket's wording came from, and it is the sharper half

`empty-cells.tsv`'s discharge for these rows asks for *"the argument vector and the no-wait
property"*. The **evidence** column of the same cell, four fields along, says *"then
waitFor/exitValue (:98-100)"* and *"blocks on it (:98-100)"*.

**One cell, two fields, opposite claims — and the ticket was written from the prescription.** Three
discharges carried it; all three are corrected in this commit, and the correction says which field
was already right. That is `CONTEXT.md`'s hundred-and-fifth caution.

## 3. The row nobody read was wrong, and being unbuilt is why

`Help ▸ Dev. Resources...` was registered on `https://wsr.imagej.net/developer/index.html`. ij1
builds it as `IJ.URL2+"/developer/index.html"` (`Menus.java:245`) and `IJ.URL2` is
**`http://imagej.net/ij`** (`IJ.java:48`). Different host, different scheme, different path — and
the citation beside it, `IJ.java:99`, names a line that holds nothing of the kind.

**Three places in this repo had it right and the one that decided behaviour had it wrong.**
`ij1/ij.py`'s `URL2` constant, with the correct line. `command-inventory.tsv`, measured off Fiji's
own menu. `empty-cells.tsv`'s discharge comment, which spells the correct URL in the margin.
`menus.py` wrote the string out from a reading, and `menus.py` is the command table.

**Nothing was red, and the reason is the shape of the defect.** The row was `NotBuilt`, so its
argument was read by no code at all: the label was right, the path was right, the class was right,
and every existing assertion passed. #156's rule for a row that leaves the JVM is that *the
argument is the whole of the observable* — so the one row-level fact these rows have was, for this
one, unasserted and wrong at the same time.

The check that catches it is PyFiji's own command table against the measured inventory, **entry for
entry**: 416 labels, 411 identical, 2 that the install deliberately retargets
(`MenuRefresher.overrideCommands`, named), and this one. It is per entry and not a count, which is
#157's lesson arriving one ticket later. 412 other rows got the check for free.

## 4. The queue retired a mechanism and created one, and the arithmetic behind it was an upper bound

`MECHANISM_NAMES` — the closed vocabulary `--pane mechanism` ranks by — lost `a detached-process
launcher` and gained `IJ.getDirectory's unbuilt arms`. Both halves of its own pair of ratchets went
red on the same commit, which is what they were built for: a paid mechanism cannot be quietly kept
(`test_no_declared_mechanism_is_dead_vocabulary`) and a new one cannot be quietly introduced
(`test_every_live_refusal_names_a_declared_mechanism`).

**Four rows left the table where seven were behind the door.** #147 wrote that paying #158 *"would
leave thirteen of these twenty exactly where they are"*, and that sentence is **true**: thirteen
did stay. It is not the number a reader takes from it. Three of the seven were behind **two**
mechanisms — the launcher *and* an `IJ.getDirectory` arm — and a table keyed by label counts a row
once, so they changed queue rather than leaving.

> **A mechanism's rows-gated figure is an upper bound on what paying it frees.**

That matters past this class, because rows-gated is the metric #150 ranked all 38 mechanisms by, and
because the same three rows were the ones whose refusal had been *true and misleading*: they named
the launcher, which they needed, and not the directory arm, which they needed as well. They name the
arm now, and the sentence is read out of `ij._UNBUILT_ARMS` rather than composed a second time.

## 5. Which rows work is a property of the launch

The four `File ▸ Show Folder` rows whose folder `IJ.getDirectory` can name give **three** different
outcomes with no install, measured: `imagej` resolves to the repo root and reaches the door; `luts`
names a folder that is not there and stops at `:233-236`; `macros` and `plugins` return `null` and
stop four lines earlier at `:229-231`, a *different* `IJ.error("Folder not found: ")`. Under
`-ijpath C:\Utility\Fiji.app` all four resolve and all four hand the door a folder.

All four **run** either way. An error ij1 would also produce on the same directory is a faithful
outcome, not a shortfall — which is ADR 0017's *"PyFiji's menu length is now a property of the
launch"* reaching the rows' behaviour rather than their count. `tests/test_outside.py` holds both
halves in one test, because either alone is a weaker claim.

## 6. The third caller predated the door

`ui/generic_dialog._help_clicked` has been calling `QDesktopServices.openUrl` since #40, with a
docstring saying it was *"the same handoff"* as `BrowserLauncher.open`. It was a stand-in for a
class PyFiji did not have; it has it now, so the call is ij1's own and its test asserts ij1's
command line instead of a URL handed to Qt. Two spellings of one handoff is what a mechanism ticket
exists to stop, and this was the one that got there first.

## 7. The mutation pass, and all four survivors were one hole

25 mutants over the new code, first run **21 killed**. All four survivors were real and all four
were the *same* hole in different clothes: **an arm the suite never drives**.

* **`_perform` itself**, both doors. Replacing `os.startfile` with `subprocess.Popen` in the
  desktop arm survived every other assertion, because `conftest._no_launch_off_this_suite` swaps
  `PERFORM` out and nothing reaches the real one. That is not a hole the suite can close by running
  it — the effect *is* a window on somebody's desktop — so what is asserted now is the **call**,
  which for this door is also the claim: `Desktop.open` on Windows is `ShellExecute` with the
  `open` verb and `os.startfile` is `ShellExecuteW` with the same verb.
* **`showDirectory`'s Linux arm**, twice. Handing `xdg-open` the `File` instead of the `path`, and
  dropping the `return` at `:250`, both survived — the arm runs on no platform this suite runs on,
  and `outside.py`'s own test plants a vector directly so it cannot see which vector *this* arm
  builds. Both are now driven with `IJ.is_linux()` forced true, and the assertion is the trailing
  separator: `xdg-open` gets the string and `Desktop.open` gets the `File`, one line apart.
* **The `image` row's extra clause.** Dropping *"cannot tell an unsaved image from a missing
  folder"* survived, because the existing assertions ask the sentence to name `IJ.getDirectory` and
  the arm, and it still did. What the clause carries is why the arm matters *here* — `:224-228`'s
  two error arms — and without it the refusal reads as a missing folder.

Second run: **25 mutants, 25 killed, 0 equivalent.** The generalisable part is the pattern rather
than the four fixes: **every survivor was a branch whose platform or performer the suite replaces
by design.** A pass that only mutates the code the suite happens to run cannot find those, and the
question of whether that pattern is cheap to detect statically is
[#180](https://github.com/aseeber/PyFiji/issues/180)'s — this is its third data point, and the
first where no survivor was equivalent.

## 8. What is measured and not fixed here

**`menus.py`'s `add_menu_bar` citations drift, and the drift is one mistake propagated.** Of its 58
`add_plug_in_item(…, "<label>", …)  # :NNN` comments, **55 name a line that does not hold the label
the call passes** — 39 off by one and 16 by two. The three that land are the three before the
`Show Folder` submenu; the first wrong one is that submenu's own loop, cited `:123-129` where the
seven rows are `:122-128`, and every citation after it inherits the error. **The check is one line**
— the cited line has to contain the label the call passes — which is [#152](https://github.com/aseeber/PyFiji/issues/152)'s
*"there is no general check"* meeting its exception: a claim that names a line *and* a value in one
statement is falsifiable where a count in prose is not. [#182](https://github.com/aseeber/PyFiji/issues/182)
owns the sweep and the check. Not fixed piecemeal here, because half a file agreeing is worse than
none of it.

**The fifth `BrowserLauncher` row.** `Plugins ▸ Bio-Formats ▸ Help` comes from a jar's
`plugins.config` naming an `ij.` class, so its argument belongs to the install and no module can
declare it. `register_menu_rows` answers it `NotBuilt` and there is no rule that runs an `ij.` entry
whose class PyFiji owns — [#181](https://github.com/aseeber/PyFiji/issues/181). It is the row that
makes `ij.plugin.BrowserLauncher @ all tiers` a ticket, and only under `--ijpath`: #142's own unit
produces a different queue depending on whether an install is read.

**A URL holding a space breaks ij1's own handoff.** `Runtime.exec(String)` tokenises with a
`StringTokenizer`, measured under `jjs`, so `rundll32 url.dll,FileProtocolHandler http://x/a b.html`
arrives as four arguments and the tail is dropped. None of the five URLs ij1's menu carries has a
space, so nothing is wrong today; the transcription reproduces the tokenizer rather than fixing it,
and the test plants the case.

**`os.name` cannot be reproduced.** Java 8 on this Windows 11 box says **"Windows 10"**, measured
under the bundled JRE; Python's `platform.release()` says `"11"`. The only test ij1 makes of it is a
`"Windows 2000"` prefix (`BrowserLauncher.java:93`), false for both, so the divergence is declared
and cannot reach an outcome. The branch is transcribed and driven anyway.

**Whether the machine honours the request.** #156 ruled it unobservable and this ticket inherits the
ruling. `rundll32` exits 0 whether or not a browser opened, measured, so even the child's status
carries nothing.
