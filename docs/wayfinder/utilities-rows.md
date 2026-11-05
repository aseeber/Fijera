# `Plugins > Utilities`' eight rows, and the eight windows behind them

[#321](https://github.com/aseeber/PyFiji/issues/321)'s findings. One submenu at one tier is
ADR 0014's ticket unit, and this one is eight rows over **eight different ij1 classes**. The
only other submenu ticket that has landed is
[#351](https://github.com/aseeber/PyFiji/issues/351)'s `Process ▸ Binary @ invariant`, whose
four rows were all `ij.plugin.filter.EDM`'s — so this is the first landing where the unit's
own premise, *a submenu's rows need not share a class*, has cost anything. What these eight
share is something else, and it is the finding:

> **Every one of the eight rows ends in a top-level window that is not an image, and PyFiji
> has exactly one of the eight windows.**

| row | class | first absence | verdict | mechanism |
|---|---|---|---|---|
| `Find Commands...` | `ij.plugin.CommandFinder` | none | **runs** | — |
| `Commands...` | `ij.plugin.frame.Commands` | `super("Commands")`, `:32` | refuses | a non-image top-level window |
| `Monitor Memory...` | `ij.plugin.frame.MemoryMonitor` | `super("Memory")`, `:29` | refuses | a non-image top-level window |
| `Control Panel...` | `ij.plugin.ControlPanel` | ~~`newPanel(root)`, `:80-81`~~ none | **runs** ([#631](https://github.com/aseeber/PyFiji/issues/631)) | ~~a non-image top-level window~~, paid |
| `Threads` | `ij.plugin.ThreadLister` | `new TextWindow`, `:22` | refuses | a non-image top-level window |
| `ImageJ Properties` | `ij.plugin.JavaProperties` | `show("java.version")`, `:16` | refuses | `the JVM's own property table` ([#500](https://github.com/aseeber/PyFiji/issues/500); `IJ.getDirectory`'s unbuilt arms until then) |
| `Benchmark` | `ij.plugin.Benchmark` | `rt.sort("Time")`, `:90`, with all 62 operations run | refuses | `ij.measure.ResultsTable.sort` ([#642](https://github.com/aseeber/PyFiji/issues/642); `a floating paste selection` from #638 and #321, `ThresholdToSelection` from #621, `ParticleAnalyzer` from #564, `IJ.setAutoThreshold` from #527) |
| `Monitor Events...` | `ij.plugin.EventListener` | — | **runs** ([#538](https://github.com/aseeber/PyFiji/issues/538)) | ~~a listener registry~~, paid |

**Eight rows, six refusals, one new mechanism name**, and one of the two rows that run was
the one this submenu's own ticket raised the name for. Read the figures off
`.venv/Scripts/python.exe tools/command_survey.py --pane mechanism`; the table above is what
each row's own module declares and `tests/test_utilities_rows.py` derives the tally from the
registry rather than from this file.

## 1. The row that was built already, and had been for months

`Find Commands...` needed a `MENU_ROWS`, a static and a seam. Nothing else.

`ij1/command_finder.py` has been a transcription of `ij.plugin.CommandFinder` since
[#15](https://github.com/aseeber/PyFiji/issues/15) — the row set, the four columns, the match
rule, the ordering — and `ui/command_finder.CommandFinderWindow` has been its window since,
registered with `WindowManager` from `showEvent` since
[#326](https://github.com/aseeber/PyFiji/issues/326). All of it built for **Fiji's search
field**, which ADR 0013 routes to ij1's own finder because SciJava's Quick Search is out of
scope.

Meanwhile the menu row that ij1 answers with that same class said `NotBuilt` — *"ij1 answers
this row with `ij.plugin.CommandFinder`"* — to a user standing in front of a working Command
Finder. `executer.MECHANISM_GAPS`' docstring names that sentence exactly: *"true and useless
once the class is transcribed"*.

**It was the last row anybody would have looked at for it.** Seven of this submenu's eight
rows end in a window PyFiji has not got, so a reader working down the submenu meets seven
refusals and no reason to expect the eighth to be different. What made it visible was going
the other way — asking, for each row, *which window is this* — rather than asking whether the
class was transcribed.

Two details of the row are worth keeping:

* **`run("")` takes the `toFront` arm.** `CommandFinder.run` disposes and rebuilds its frame
  for a non-empty initial search and raises the existing one for an empty one (`:437-443`).
  The props entry is a bare class name, so a click always sends `""` — which is why the module
  keeps ij1's static `frame` and why `ui/command_finder.hideEvent` now clears it. Without that
  clearing the second click would raise a hidden widget and the row would go silent, which is
  the failure ADR 0018 §3 refuses to have.
* **The dispose-and-rebuild arm is a recorded divergence.** PyFiji keeps one widget and
  re-queries it; `ui/command_finder.search` ruled that before this row existed. The two agree
  on what is on screen and differ on whether the object survives.

## 2. The ruling `the-scope-floor.md` §2 left open, and why neither row it named needed it

That document named `ij.plugin.JavaProperties` and `ij.plugin.ThreadLister` as *"the fuzzy
boundary, named rather than ruled"* — both *"print JVM state"*, both with a Python analogue of
different values, so *"that is a **fidelity** question — how faithful must a printed property
list be ... Whoever takes those rows decides it"*.

**Measured, neither row reaches the question.** `JavaProperties` stops on its *first*
statement, `show("java.version")`, which asks `System.getProperty` — an absence this package
had already named three times: `ij._UNBUILT_ARMS` says `IJ.getDirectory`'s `home` arm needs
*"the user.home system property"*, `temp` *"the java.io.tmpdir system property"* and `cwd`
*"the user.dir system property"*. And `ThreadLister` stops at its text window. So the fidelity
question is *below* two refusals rather than a gate on either, and both rows are ordinary
mechanism refusals on mechanisms that were already declared.

Ruled anyway, because the next reader will ask:

> **A JVM fact is a divergence and an unbuilt PyFiji arm is a gap, and a row is filed under
> the gap.**

The divergence half is not new vocabulary. `imagej.version()` answers ij1's
`"Java "+System.getProperty("java.version")` with `"Python 3.10.11"` and gives the reason in
as many words — *"a blank there would read as a missing value rather than an absent one"*
(#15) — and `IJ.max_memory` answers `-Xmx` with the machine's physical memory. So where ij1
names the JVM, PyFiji names the interpreter, **key and value together**, as `version()`
replaced both; and a field with no counterpart at all is dropped rather than blanked.

`thread_lister.print_thread_info` is that last clause, and it is the case the scope floor's
*"an analogue with different values"* does not cover: three of the four fields ij1 prints per
thread are Python's too (`getName`/`name`, `isDaemon`/`daemon`, `isAlive`/`is_alive`), and
`getPriority` **has no counterpart at all** — a CPython thread carries no priority. So the
formatter takes `priority=None` and drops the term, and the divergence is visible in the
output rather than filled with a number nobody measured. `java.lang.ThreadGroup` is the same
one level up, which is why `list_all_threads` is not transcribed at all.

**`ImageJ Properties`' reference cannot be committed to this repository, and that is a
measurement rather than a policy.** `tools/redaction_sweep.py --check` greps every tracked
file for absolute user paths and account names; `JavaProperties.java:52-54` prints
`user.name`, `user.home` and `user.dir`, and `:59` prints `java.class.path`. The one row in
the tree whose whole output is a property dump is the one row whose reference asset this
repo's own ratchet forbids. Said here so that nobody spends a launch finding out.

**This row reached seven of `IJ.getDirectory`'s ten unbuilt arms**, more than any other row
in the tree: `:83-93` calls `IJ.getDir` on eleven titles and seven of them — `home`,
`current`, `cwd`, `temp`, `default`, `image`, `preferences` — were unbuilt.
`java_properties.UNBUILT_ARMS_REACHED` derived that from `ij._UNBUILT_ARMS` *"so it moves the
day an arm is built"*, and [#500](https://github.com/aseeber/PyFiji/issues/500) built all ten: the derivation can now only ever
answer zero, so it is gone and `KEYS_WITH_A_COUNTERPART` replaces it one level down, over the
eighteen `show` keys rather than over the eleven titles.

**What that leaves is the thing that was always the wall and was never the name.** A port can
answer a property it has a counterpart for — three of this row's eighteen do, the three
`IJ.getDirectory` reads — and it still cannot hand back `System.getProperties()`, which is
what `doFullDump` enumerates at `:130` and `:181-189`. `ij1/system_properties.py` is three
names a ticket chose; ij1's table is ~60 the JVM owns. Printing the former under ij1's
`All Java Properties` heading would be a fabricated table wearing a measured one's name, so
the refusal is `the JVM's own property table` and it is **a refusal on a principle rather
than on an absence** — it does not retire the next time a property is added.

That matters more now than it did, because the shortcut is available: `ij.text.TextWindow`
exists, and a `run` that opened a 400x500 window titled `Properties` would reproduce every
term the committed cell records and turn the queue green on this row. The paragraph above
about the redaction sweep is why nothing would ever grade what was in it.

**One correction to that document in passing**: its §2 cites the row as
`Help ▸ ImageJ Properties`. There is no such row. `IJ_Props.txt` `utilities12` is the only
entry that names the class and `command-inventory.tsv:754` has the row at one path,
`Plugins ▸ Utilities ▸ ImageJ Properties`.

## 3. Three cells of one submenu, and none of them is evidence about its class

The generated ticket flagged `Control Panel...` as the one row of the eight that *"moved
nothing on either specimen"*, with the right instruction beside it: *"it is a reading of the
harness's arm, not a proof the row does nothing. Read the cell."* Read, the three cells are
one measurement of the **instrument**:

| row | `command-effects.tsv` | ms | what moved |
|---|---|---|---|
| `Commands...` | `:391` | 44 / 45 | `wins=Results\|Commands` — and **no preference** |
| `Monitor Memory...` | `:394` | 2092 | `prefs=(+.memory.loc=1152,318)` — and **no window** |
| `Control Panel...` | `:389` | 56 / 59 | nothing at all |

* `Commands...` and `Monitor Memory...` are **both** `PlugInFrame` subclasses that call
  `WindowManager.addWindow` and both write preferences in `close()`. They recorded opposite
  halves. The sweep **records before it dismisses**
  ([#210](https://github.com/aseeber/PyFiji/issues/210)), so a window still up at record time
  shows in `wins` and its `close()` writes land after the reading — and `MemoryMonitor`'s
  constructor never returns (`while (!done)`, `MemoryMonitor.java:64-70`), so *that* window had
  to be closed before the reading could be taken at all. The 2092 ms is the same fact from the
  other side: every other row in this submenu is 38–485 ms.
* `Control Panel...` moved nothing because **its window is not `WindowManager`'s**. `wins` is
  `WindowManager.getNonImageTitles()` (`tools/command_effects.js:1518`), which is the list
  `addWindow` fills, and `ControlPanel` never calls it: its only `WindowManager` call in 1092
  lines is `setWindow(getFrame())` at `:953`, from `windowActivated`, and
  `WindowManager.setWindow` assigns `frontWindow`/`frontFrame` and touches no list
  (`WindowManager.java:436-450`). Its preferences are written by `saveProperties` from
  `windowClosing` (`:947-948`), which the dismissal does not reach either.

  **The window is built as of [#631](https://github.com/aseeber/PyFiji/issues/631) and the
  cell is still empty**, which is the strongest form this paragraph can take: the row runs,
  `ui/control_panel.TreePanel` opens, and `WindowManager.get_non_image_titles()` answers with
  nothing — asserted in one test, `tests/test_control_panel.py`'s first. So the reading above
  was not a prediction about an unbuilt row; it was a statement about a registration, and
  paying the window left it true word for word. The row's own refusal sentence said **both**
  things at once and only the first half retired with it.

  And `:80-81` turns out not to be where the row stops on this install either.
  `docs/wayfinder/ij-prefs-fixture.txt:7` is `.Control_Panel.@Main=1212 247 136 402`, so
  `restoreVisiblePanels` (`:79`) builds the panel and `panels` is not empty when `:80` asks —
  the statement every sentence about this row pointed at for 310 tickets is the arm a fresh
  install takes and this one does not.

So the `silent` predicate in `--pane tier` marked this row as the cheap one in the ticket, and
what it had actually found was a window registration. **A row whose cell is empty is a row
whose observable the instrument cannot see, not a row with no observable** — and the pair of
`PlugInFrame` cells above is the control that says so, because those two classes differ from
this one in exactly the registration.

## 4. Two javadocs naming rows that do not exist, and two fields with no writer

Four readings taken while transcribing, each of which a careful reader would otherwise take
again:

* **`ij.plugin.frame.Commands`' javadoc** (`:8`) says *"This plugin implements the
  Plugins>Utiltiees>Recent Commands command"*. The row is `Commands...` (`utilities03`, with an
  `L` shortcut); `Plugins ▸ Utilities ▸ Repeat a Recent Command` is a different row, a
  `fiji.util.Recent_Commands` the install adds, and ADR 0018's repeat-slot addendum is about
  that one.
* **`ij.plugin.Benchmark`'s javadoc** (`:8`) says *"Implements the Plugins/Utilities/Run
  Benchmark command"*. `utilities14` is `"Benchmark"`.
* **`ControlPanel.recurseSubMenu`'s javadoc** (`:102-114`) says leaf nodes *"will only be added
  if there are any commands associated with them, i.e. their labels correspond to keys in the
  hashtable returned by `ij.Menus.getCommands()`"*. The body has no such test (`:115-137`):
  every item that is not `"-"` becomes a leaf. `commands` is read at `:74` and used by the
  *other* tree builder, `populateNode`, which `doRootFromMenus`' own javadoc says it
  *"bypasses"*.
* **`ControlPanel.argLength` and `defaultArg` are declared and never assigned** (`:50`, `:36`).
  So `:91`'s `if(argLength==0)` is always true, `"ImageJ Menus"` at `:90` is dead the statement
  after it is written, and the root node is always called `Control Panel`. `run(String arg)`
  makes that certain: it calls `load()` and drops its argument (`:64-66`).

The tree that method builds **is** transcribed here, because PyFiji has everything it reads —
`menus.get_commands()`, `menus.get_plugins()` and the menu bar itself — and it is keyed on
`MenuItem.getActionCommand()` (`:120`), not on the label. That is
[#169](https://github.com/aseeber/PyFiji/issues/169)'s finding reaching a second reader: the 85
`Help ▸ Examples` rows carry a *filename* there, so this panel's tree spells one
`Plasma_Cloud.js` where the menu bar spells it `Plasma Cloud`.

## 5. `Benchmark` reproduces a 25-million-pixel digest, and runs every one of its 62 operations

`Benchmark.run`'s tenth statement is `imp.copy()` (`:44`), and the effect reference recorded
what it left behind: `clip=5000x5000:16:1e28922d` (`command-effects.tsv:400`).

**As of [#642](https://github.com/aseeber/PyFiji/issues/642) the whole of `run` is
transcribed but `:90`**, and the row stops three statements from the end on
`rt.sort("Time")`. The eleventh statement, `:97`'s `imp.paste()`, was where it stopped from
#321 to #638: `ImagePlus.paste:2970` forks on `IJ.isMacro()`, the first of `run:45-46`'s
three passes takes the `copyBits` arm under the drive's flag, and `:99` and `:101` clear that
flag (`IJ.java:327`) so the second and third take `Roi.startPaste`. Both arms are built now
and the row runs through either, so the fork is a difference in what the image *holds*
between `:97` and `:99` rather than a difference in how far the row gets. See §6 for the
vocabulary swap that cost.

**A SECOND READING THE SAME TICKET TOOK, AND IT NEEDED NO LAUNCH.** `command-effects.tsv:400`
records `rtn=1886`, `rthead= ,` and `rt=7861e6ca` for the system `ResultsTable`.
`7861e6ca` is SHA-256 of `"1\t|2\t|3\t|…|1886\t|"` — `getRowAsString` with row numbers on
and **no columns at all** (`ResultsTable.java:707-731`), which `rthead= ,` says on its own
(`:653-654` appends `" \t"` and then nothing). So the row ends with 1886 rows and zero
columns, and the self-check constant at `Benchmark.java:113` and the measured cell are the
same number by two routes.

That does **not** agree with this repository's own fixture, and the gap is named rather than
papered over: `ij-prefs-fixture.txt:160` is `measurements=19` (`AREA|MEAN|MIN_MAX`), and
`Analyzer.saveResults:556-562` writes four columns for that word — which is what PyFiji
produces, measured. A column-less table needs `Analyzer.getMeasurements()` to have answered
**0** on the install that recorded the cell. Only a launch settles which, and the row cannot
be asserted until it is.

**[#642](https://github.com/aseeber/PyFiji/issues/642) is where that caveat started deciding
something.** It was written under a row that could not run; it is now the reason the row is
held one statement short of running. `ResultsTable.sort(String)` is forty-eight lines and
nothing in the port blocks it — what blocks the *row* is that `rtn=1886` needs the 5000x5000
drive and `rthead= ,` needs the install. Building `sort` would move the label into
`MENU_ROWS` and leave [#150](https://github.com/aseeber/PyFiji/issues/150)'s landing rule
with nothing to assert, so the statement stays absent and the refusal names it exactly.

Run here:

```bash
.venv/Scripts/python.exe -c "import hashlib, numpy as np; \
  from pyfiji.ij1.ij import IJ; from pyfiji.ij1 import image_processor, image_plus; \
  image_processor.set_random_seed(12345); \
  imp = IJ.create_image('Untitled', '16-bit noise', 5000, 5000, 1); imp.copy(); \
  c = image_plus.get_clipboard(); \
  print('%dx%d:%d:%s' % (c.width, c.height, c.bit_depth(), \
    hashlib.sha256(np.asarray(c.planes.array).astype('>u2').tobytes()).hexdigest()[:8]))"
```

It prints `5000x5000:16:1e28922d`. **25,000,000 pixels of `java.util.Random` through
`NewImage.fillNoiseShort`, byte-identical to Fiji's** — which is a great deal of evidence that
`ij1/new_image.py`'s noise fill and `ij1/java_random.py` are right. How it compares in size to
the project's other agreements against `command-effects.tsv` is not claimed: nothing
enumerates them by pixel count, and #353's superlative audit is why that sentence is not
written here.

**It is a hand-run reading and it will go stale.** The image takes ~105 s to generate on this
box, so no test drives it; `tests/test_new_image.py` grades the same fill at reference sizes
and is the oracle. The digest formula is `tools/command_effects.js:1212-1218`'s `stackDigest` —
SHA-256 of the big-endian shorts, first four bytes.

Two smaller readings from the same class:

* **`ops = 62` is six loops** — 3 particle analyses, 3 medians, 12 unsharp masks, 12 Gaussian
  blurs, 18 rotations and 14 scalings. `benchmark.OPERATION_COUNTS` is that table and `OPS` is
  its sum, so the constant ij1 types is derived here.
* **`Benchmark` is the caller that wanted the moving dot.** `showProgress` reports
  `IJ.showProgress(-counter, ops)` (`:123`), and a negative index negates the fraction so the
  bar draws a dot rather than filling (`ProgressBar.java:119-122`).
  `IJ.show_progress_index` flattened that with an `abs()` and its docstring said the arm
  stayed *"because nothing shows a dot"* — a named absence whose stated reason went false the
  moment this class was read. `ij1/progress_bar.show` has handled `progress < 0` since it was
  written, so the flattening was the only thing between the two, and #321 removed it.

## 6. What the seven refusals cost, and why it is one name

Four of the seven land on **a non-image top-level window**, which
`tools/command_survey.py`'s `MECHANISM_NAMES` has declared since the queue existed — and
whose pattern already spelled `ControlPanel` by name, from before any row reached it. Two more
land on mechanisms other tickets declared: `IJ.getDirectory`'s unbuilt arms
([#158](https://github.com/aseeber/PyFiji/issues/158), and `the JVM's own property table`
since [#500](https://github.com/aseeber/PyFiji/issues/500)) and a floating paste selection (#304)
-- the second of which **expired in**
[#527](https://github.com/aseeber/PyFiji/issues/527) and took its name with it. That ticket
built `ImagePlus.paste`'s macro arm, which is the arm `command-effects.tsv:400` was driven
through (`tools/command_effects.js` goes via `IJ.run`, and `IJ.java:324-327` sets
`macroRunning`), so `:97` completes and `Benchmark` stops at `:98` on `IJ.setAutoThreshold`
instead. The retired name was this submenu's one borrowed mechanism that nothing else in the
tree still named, so retiring it cost `MECHANISM_NAMES` an entry and gained it one -- and
**the mechanism itself is not built**: `ij1/image_plus.py` declines the clicked arm by name
and a `do_command` click reaches the refusal.

**AND THE NAME CAME BACK IN [#638](https://github.com/aseeber/PyFiji/issues/638), WHICH IS
THE ONLY RE-ADMISSION `MECHANISM_NAMES` HAS EVER MADE.** The paragraph above is right about
`IJ.java:324-327` setting `macroRunning` and silent about `:327` clearing it again three
statements later. `Benchmark.analyzeParticles` calls `IJ.run(imp, …)` twice, at `:99` and
`:101`, and `Benchmark.run:45-46` calls `analyzeParticles` **three times** -- so the flag
the driver set is gone by the second pass and `:97` lands on `Roi.startPaste` after all.
#527's conclusion was a property of one pass read as a property of the row.

Three re-filings sat between the two entries (`IJ.setAutoThreshold` at #527,
`ParticleAnalyzer` at [#564](https://github.com/aseeber/PyFiji/issues/564),
`ThresholdToSelection` at [#621](https://github.com/aseeber/PyFiji/issues/621)), each one
built by the ticket after it, and each was reading a statement the **first** pass walks
straight past. What found it is driving the row with the loop in place; what no instrument here could
have found it with is a call graph, because `macroRunning` is a field written in a `finally`
and that is not an edge. `IJ.setAutoThreshold` leaves the vocabulary on the same commit, so
this submenu's borrowed-mechanism count is unchanged and the names have swapped back.

**AND THE NAME LEAVES AGAIN IN [#642](https://github.com/aseeber/PyFiji/issues/642), FOR THE
OTHER REASON, WHICH IS WHAT MAKES THE RE-ADMISSION WORTH HAVING HAD.** #527 retired it
because the rows were said to have reached past it, and #638 had to put it back having
measured that they had not. This one retires it because the mechanism is **built**:
`Roi.startPaste`, `updatePaste`, `endPaste`, `abortPaste` and `getPasteMode` are transcribed
from `Roi.java:1741-1783` and `:2293-2298`, `ImagePlus.paste:2988-2989` calls the first, and
ten of ij1's eleven `endPaste`/`abortPaste` call sites are wired in their own statement
positions. The eleventh is `Roi.drawPixels:1491`, which this port writes as a free function
over a `Plane` with no image to pass and which `PlugInFilterRunner.java:56` has already
emptied on every path a click takes.

The same three `(class, method)` pairs in `mechanism_reach.SITES` have now been read as
*absent*, *irrelevant*, *absent again* and *built* without changing by a character. A site
set says what a mechanism **is**; it cannot say whether a row needs it, and all four tickets
that disagreed about this entry were disagreeing about the second question.

**What is left of the paste is one refusal with no label on it.** A floating paste on an
image with a **window** raises inside `Roi.start_paste`, naming `ImageCanvas.java:221`'s
`roi.updatePaste()` on every repaint: `ij1/image_canvas.py`'s `paint` is transcribed only
for `:238-241`'s `imageWidth==0` flattening arm ([#526](https://github.com/aseeber/PyFiji/issues/526))
and `ui/canvas.py`'s `paintEvent` never asks a `Roi` whether it is mid-paste. That refusal is
not in `MECHANISM_NAMES` and cannot be, because the vocabulary's unit is a **label that
refuses** and no label waits on it — `Edit > Paste` has run since #527 under
`gel_analyzer.BUILT_LABELS`' rule and `Benchmark.java:42`'s image is never shown. It is
`tools/silent_arms.py`'s population, not this one's.

`Benchmark` lands on **`ij.measure.ResultsTable.sort`**, which is the fifth name this one row
has been filed under and the first that is a single statement with nothing under it: all 62
of the row's operations run, its results table is built to thirteen rows, and `:91`'s
`rt.show` and `:92`'s status line are the only statements below the refusal. `counter == 62`
is read off the drive, so the claim *"the row stops here"* is a comparison of two
independently produced numbers rather than a reading of ij1's source — which none of the
four filings before it was.

**The one new name was `a listener registry`, for `Monitor Events...`, and
[#538](https://github.com/aseeber/PyFiji/issues/538) paid it on #321's own terms.** #321 named
the gap at the **registry** rather than at the four emitters, on three grounds, and the
landing had to satisfy all three:

* Building the four lists without their publishers would give this row a click that registers
  four objects and hears nothing, for ever. That is
  [#141](https://github.com/aseeber/PyFiji/issues/141)'s eleven-row defect and worse than a
  refusal by ADR 0018 §2's own reading.
* The four interfaces are four (`ij.IJEventListener`, `ij.CommandListener`,
  `ij.ImageListener`, `ij.gui.RoiListener`) and the row waits on all four at once, so naming
  one would price a quarter of the gap.
* `Executer.addCommandListener` is the expensive member and not the cheap one: a listener may
  **rewrite or veto** the command it is handed (`:75-78` returns the command string), so
  `ij1/executer.run` gains a filter above every command in the tree — which it now has, at
  `Executer.java:57-63`'s own position.

So the four registries landed with **eleven of ij1's thirty-eight firing sites**, and every
absent site is absent because *the ij1 method that fires it* is not transcribed here, not the
statement inside it. By bus: `IJEventListener` 2 of 8 (the rest are `Toolbar.setTool2` and the
two colour setters), `CommandListener` 1 of 1, `ImageListener` 6 of 9, `RoiListener` 2 of 20
(the rest are drag and arrow-key handlers on a `PolygonRoi` family this port has none of).
`tests/test_event_listener.py` derives those four totals off the pinned 1.54p tree rather than
restating them.

**The row's own observable is not what grades it**, and that is this label's lasting finding.
`command-effects.tsv:393` is `wins=Results|Log; log=EventListener started`, and `:19`'s log
line is the **last** statement of `run` — so a method that logged and did nothing else would
reproduce the committed cell exactly. The four subscriptions above it have no key in any cell
and no serialiser could grow one, so `tests/test_utilities_rows.py` asserts the registries
beside the line and `tests/test_event_listener.py` grades what they then hear.

**Two of ij1's own arms turned out to be dead, and both are in this class.** `imageSaved`
(`:67-69`) overrides nothing — `ij.ImageListener` declares three methods and has it commented
out at `ImageListener.java:15` — and `ImagePlus.notifyListeners`' `SAVED` arm dispatches only
to an `ij.ImageListenerAdapter`, which `grep -rn "ImageListenerAdapter" ij/` shows has no
subclass anywhere in 1.54p. And `edt()` is a **constant**: `ImagePlus.notifyListeners` runs its
loop inside `EventQueue.invokeLater`, so the four image callbacks are always on the dispatch
thread and `" (not EDT)"` is a string ij1 cannot print. The nine transcribed sentences are
therefore eight the row can ever log.

## 7. What is not done

* **`ij1/__init__.py`'s prose census has no entry for any of the seven new modules, and the
  lapse is far larger than three iterations of progress notes had it.** That docstring opens
  *"One module per ij1 source file, named after it, so any citation resolves to exactly one
  module here"* and then lists them; the progress log has been tracking a handful of missing
  entries by name since #325. Derived instead of counted by hand:

  ```bash
  .venv/Scripts/python.exe -c "import pathlib; init = pathlib.Path('src/pyfiji/ij1/__init__.py').read_text(encoding='utf-8'); \
    mods = sorted(p.stem for p in pathlib.Path('src/pyfiji/ij1').glob('*.py') if p.stem != '__init__'); \
    print(sum((m + '.py') not in init for m in mods), 'of', len(mods))"
  ```

  **51 of 110** with these seven, 44 without them. #351 ruled that adding a line for one
  module would hide the lapse rather than close it, and that ruling is stronger now than when
  it was made: a list nine entries short is a list somebody could top up in a commit, and one
  forty-four short is a document that has stopped describing the package. It wants its own
  ticket, and what a passing ticket can do is make the number derivable, which is what the
  command above is for.
* **`ij1/frame_commands.py` is the first module here to carry a package segment in its name**,
  and the census sentence above is what it bends: `ij/plugin/Commands.java` and
  `ij/plugin/frame/Commands.java` cannot both be `commands.py`, so the newcomer takes
  `frame_` in front. The incumbent's name is left alone because four other files cite it.
  It is *not* the first module whose name is not its file's stem — `ij1/oval_mask.py` is
  `ij/gui/OvalRoi.java`'s `getMask()` and is named for the method — so what is new is the
  reason rather than the shape: a collision between two ij1 files rather than a narrowing to
  one method. The same collision shows up in `tests/test_command_registry.py`'s cited-file set,
  which is keyed on the basename and therefore holds one entry for two ij1 files.
* **`WindowManager`'s non-image list is never cleared between tests**, which
  `tests/test_utilities_rows.py` had to work around: three modules build a
  `CommandFinderWindow` and every one of them is still in the list at the end of the suite, so
  a membership test there has to compare identity rather than titles.
  `tests/conftest.py`'s `_fresh_menu_bar` resets four other pieces of process-wide state and
  not this one.
* **`ij.plugin.filter.Benchmark`** — the class the 512x512 RGB arm delegates to
  (`Benchmark.java:36`) — is not transcribed and has no row of its own, so nothing will raise
  a ticket for it. It is named in `ij1/benchmark.py`'s guard.
