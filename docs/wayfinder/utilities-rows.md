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
| `ImageJ Properties` | `ij.plugin.JavaProperties` | ~~`show("java.version")`, `:16`~~ none | **runs** ([#648](https://github.com/aseeber/PyFiji/issues/648), §8) | ~~`the JVM's own property table`~~ ([#500](https://github.com/aseeber/PyFiji/issues/500); `IJ.getDirectory`'s unbuilt arms until then), retired by R1 |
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

> **§8 retires the refusal this section argues for, and the paragraph above is why it could
> be retired honestly.** [#646](https://github.com/aseeber/PyFiji/issues/646)'s R1 does not
> make PyFiji able to hand back `System.getProperties()` — it never will — it changes the
> **heading** the dump is printed under, which is the thing the sentence *"a fabricated table
> wearing a measured one's name"* identifies as doing the wearing. The shortcut this
> paragraph warns against is still a shortcut; what #648 built is the other thing, an
> eighty-line report of facts about this process with a shape a test can grade.
>
> The clause that did not survive is *"it does not retire the next time a property is
> added"*. True, and it retired on something that was not a property being added.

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

### 3.1 `Monitor Memory...` runs, and its cell is half arithmetic ([#657](https://github.com/aseeber/PyFiji/issues/657))

The row lands on **two** of [#646](https://github.com/aseeber/PyFiji/issues/646)'s rulings,
which no other row in the tree has needed: **R1** for the plotted figure and **R3** for
`.memory.loc`. The paragraph above stands word for word — the 2092 ms is still the harness,
the empty `wins=` is still the dismissal — and what this section adds is what the cell's one
term turns out to be made of.

**`1152,318` is `gui.center` and nothing else.** `MemoryMonitor.java:47` is
`GUI.centerOnImageJScreen(this)`, which is `center(win, IJ.getInstance())` against the work
area; feed it AWT's packed frame on ADR 0001's desktop and the committed value falls out:

    left = 0 + max(0, (2560 - 256) // 2) = 1152
    top  = 0 + max(0, (1392 - 120) // 4) =  318

where `2560x1392` is `availableGeometry()` and `getMaxWindowBounds()` both (§`gui
.screen_bounds`) and `256x120` is the 250x90 canvas plus a non-resizable Win32 frame. So the
only number in this cell is a function this port has had since
[#36](https://github.com/aseeber/PyFiji/issues/36), and what the row had to supply was the
**writing**. The `/4` is what makes the derivation a check rather than a coincidence: a top
bias, a `/3` and a `/2` all centre horizontally and not one of them produces 318.

**The port writes a different pair and that is the honest divergence.** Qt's decorations are
not Win32 AWT's, so PyFiji's frame goes through the same two divisions and lands elsewhere.
`tests/test_memory_monitor.py` §5 asserts both halves separately — the literal against
`gui.center(AWT_FRAME, WORK_AREA)`, the port's own against `gui.center` of its own frame —
because a test that asserted `1152,318` of this port would be asserting AWT's title bar, and
one that asserted only that a key appeared would not notice a port that wrote `0,0`.

**And the thing that was actually in the way was none of the three this file named.** The
refusal sentence named a `PlugInFrame`, and `ui/plug_in_frame.PlugInFrame` was built at
[#406](https://github.com/aseeber/PyFiji/issues/406), 251 tickets before the row moved. The
module docstring's three remaining obstacles were a `Graphics2D` plot, a `min`-priority
thread and a `close()` that writes a preference, and each was paid by something that is not a
transcription of `MemoryMonitor`:

| named obstacle | what paid it |
|---|---|
| the `Graphics2D` plot | `raster_painter.RasterPainter`, built at #526 — and its one unmeasured case, the half-integer Bresenham step, measured here by five new `java2d/off/drawLine-tie*` specimens |
| the `min`-priority thread | #646's ruling: a `QTimer` on the GUI thread at ij1's 50 ms, under ADR 0009 |
| `.memory.loc` | ADR 0022, which superseded ADR 0011's *"No PyFiji file either"* under R3 |

So the row was gated by a rasteriser's rounding rule, a threading decision and a filesystem
decision, and the one thing its own refusal named had been sitting built underneath it for
251 tickets. **A `MECHANISM_GAPS` entry holds one sentence, and this one named the obstacle
that went away first.**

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

**As of [#647](https://github.com/aseeber/PyFiji/issues/647) the whole of `run` is
transcribed and the row runs**, with one of the cell's five terms asserted and the other
four discharged by name — §5.1 below. ~~As of
[#642](https://github.com/aseeber/PyFiji/issues/642) the whole of `run` is transcribed but
`:90`, and the row stops three statements from the end on `rt.sort("Time")`.~~ The eleventh
statement, `:97`'s `imp.paste()`, was where it stopped from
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
something.** It was written under a row that could not run; it became the reason the row was
held one statement short of running. `ResultsTable.sort(String)` is forty-eight lines and
nothing in the port blocked it — what blocked the *row* is that `rtn=1886` needs the
5000x5000 drive and `rthead= ,` needs the install. ~~Building `sort` would move the label
into `MENU_ROWS` and leave [#150](https://github.com/aseeber/PyFiji/issues/150)'s landing
rule with nothing to assert, so the statement stays absent and the refusal names it
exactly.~~ **That last sentence is where #642 was wrong and #647 is why** — see §5.1.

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

### 5.1 `Benchmark` runs, one of its five cell terms is asserted, and four are discharged

[#647](https://github.com/aseeber/PyFiji/issues/647) built `ResultsTable.sort(String)`
(`ResultsTable.java:1613-1663`) and its private `ComparableEntry` (`:1665-1683`), wired
`run:90-92`, and moved the label from `MENU_GAPS` to `MENU_ROWS`. `Plugins > Utilities` now
has **seven** running rows of eight and `Threads` is the last.

**WHAT #642's HOLD WAS RIGHT AND WRONG ABOUT.** Four of its five clauses still hold and have
not moved: `rtn=1886` and `rt=7861e6ca` are the *system* table after three particle analyses
of a 5000x5000 image, `clip=5000x5000:16:1e28922d` is the same drive, and `rthead= ,`
contradicts `ij-prefs-fixture.txt:160`. The fifth clause — *"leave #150's landing rule with
nothing to assert"* — does not. #150's rule asks for *one row that refused before, running,
with its cell asserted*, and [ADR 0014](../adr/0014-evidence-tiers.md):1464-1470 is the
five-term discharge vocabulary that exists because a cell can carry a term no test can reach.
This cell has five terms and exactly one is about `ij/plugin/Benchmark.java`:
`wins=Benchmark Results`, which `obs_a`'s `wins=Results>Benchmark Results` names as the
window the row opens and which `:91`'s `rt.show` produces at any `size`. The other four are
discharged under ADR 0014's third discharge, *the row's other terms*, named rather than left
unmentioned. `Reduce Dimensionality...` (`tests/test_hyperstack_rows.py:431-433`) and
`Capture Screen` (`screen-grabber-rows.md` §15) are the two rows that landed this way before
it.

**THE SORT ORDER IS MEASURED AND NOT READ.** `tools/results_table_reference.js` grew a
seventh group, `sort`, appended after `edge` and never inserted: **seventeen tables driven
through ij1 under `jjs` with no Fiji running**, recorded whole before and after as
`getRowAsString` renderings — 370 rows, `0` deletions by `git diff --numstat`.
`tests/test_results_table_reference.py` replays every one against
`results_table.ResultsTable.sort` and all seventeen agree. Four of them answer questions the
forty-eight lines cannot:

* **A NaN makes the sort a silent no-op.** `ComparableEntry.compareTo` ends in a bare
  `<`/`>` pair (`:1681`), so a numeric NaN compares **equal to everything**; a column of NaNs
  alternating with strictly *descending* numbers reads to `Arrays.sort` as one
  already-ascending run and comes back **exactly as it went in**, with no exception, at ten
  rows (`nanmix`) and at forty (`nanbig`) — past `MIN_MERGE`, so past the merge path where
  `java.util.ComparableTimSort`'s contract check lives. The comparator is intransitive and
  TimSort does not notice.
* **`emptycol` throws a `NullPointerException` from `:1636`**, not `:1619`'s
  `IllegalArgumentException`: `getColumnIndex` finds a slot `setDefaultHeadings` named and
  nothing filled, and `columns[col][i]` dereferences null. `renamed` is the same two
  statements in the other order and is a *different table* — `setDefaultHeadings` after a
  column exists renames slot 0 over the top (`:858-863`) and the sort succeeds.
* **`unicode` separates `String.compareTo` from Python's `<`.** Java orders U+1F600 *below*
  U+E000, because it compares UTF-16 code units and the supplementary character's first unit
  is `\ud83d`; Python compares code points and would put it above.
  `folder_opener.compare_to` is the comparator this port already had for exactly that, and
  `sort` calls it.
* **`"NaN"` written as a string is not a string to `isStr`** and `"NaN "` is (`nanstring`),
  because `:1671`'s third conjunct is `equals` and not `trim().equals()`. That is also what
  makes `:1625`'s padding indistinguishable from a numeric NaN by design.

**AND THE ROW HAD A DEFECT IN A STATEMENT NOBODY COULD REACH.** `run:84` and `:92` are
`IJ.d2s(time,1)` and `ij1/benchmark.py` called `ResultsTable.d2s`, whose small-value arm
sends anything below `1/10^places` exponential — so a run of 0.05 s rendered `5.000E-2` where
ij1 writes `0.1`. The committed cell's two passes are 14766 ms and 14566 ms and could never
have shown it; `tests/test_utilities_rows.py` drives the row at `size = 8`, where the elapsed
time is under 0.1 s **every time**. A statement held three tickets behind a refusal was also,
for three tickets, calling the wrong function.

**The other caller that was waiting.** ij1 has three callers of `ResultsTable.sort(String)`:
`Benchmark.java:90`, `Functions.java:7551`'s `Table.sort` macro member, and
`TextPanel.java:1207`'s `Table > Sort...`. The second is built here too — six statements, all
of which this port already had — and leaves `Functions.TABLE_MEMBERS_ABSENT` for
`TABLE_MEMBERS`, 29 absent members to 28. The third is not: it wants
`getOrCreateResultsTable`, which `ij1/text_panel.py`'s header names absent.

**What would overturn the discharge**: a launch that settles `rthead` on the install that
recorded the cell, or a drive that can afford 5000x5000. Either makes three more terms
assertable and neither makes this landing wrong.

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

## 8. `ImageJ Properties` runs, and the thing it was waiting for was four characters

[#648](https://github.com/aseeber/PyFiji/issues/648), writing
[#646](https://github.com/aseeber/PyFiji/issues/646)'s **R1** into the tree as
[ADR 0018](../adr/0018-refusal-classes.md)'s #648 addendum. §2 above is the half of this
ruling [#321](https://github.com/aseeber/PyFiji/issues/321) could make; this is the half it
could not, and it retires that section's own refusal.

### 8.1 The refusal was accurate and was refusing the wrong layer

§2 ends on *"a refusal on a principle rather than on an absence — it does not retire the next
time a property is added"*. Both clauses are true and it retired anyway, because the
principle was about the **heading**. `doFullDump:183` is `list.add("All Java Properties")`,
and §2's own phrasing names the heading as the thing doing the wearing: *"a fabricated table
wearing a measured one's name"*. R1 changes it to `All Python Properties`, the table
underneath is this process's, and there is nothing left to be fabricating.

So a refusal can name a real impossibility, cite the right method and the right line, be
right about every clause for 327 tickets — and still be refusing a property of the
**presentation the port chose to hold fixed** rather than anything about ij1. That is the
**ninth** distinct way this tree has recorded for a mechanism filing to be wrong, after
#637's granularity, and it is the narrowest: `mechanism_reach` sited the name on
`JavaProperties.doFullDump` and read `name 1 / 422`, the narrowest reading that table has
ever carried, and every one of those sites is still there and still unbuilt today.

### 8.2 What R1 classifies, 11 / 4 / 3, and the two splits that are readings

`ij1/system_properties.py` holds the three classes and `tests/test_utilities_rows.py
::test_r1_is_graded_from_both_ends` grades them in both directions — every one of `run`'s
eighteen keys in exactly one class, and no class holding a name `run` does not show.

| kept (11) | renamed (4) | dropped (3) |
|---|---|---|
| `os.name`, `os.version`, `os.arch` | `java.version` → `python.version` | `mrj.version` |
| `file.separator`, `path.separator` | `java.vendor` → `python.implementation` | `java.compiler` |
| `user.name`, `user.home`, `user.dir` | `java.home` → `python.home` | `java.ext.dirs` |
| `user.country`, `file.encoding` | `java.class.path` → `python.path` | |
| `java.io.tmpdir` | | |

Two of those placements are readings rather than mechanics.

**`java.io.tmpdir` keeps its Java name while `java.home` and `java.class.path` do not.** R1
renames a *runtime-identity* fact, and a temporary directory is the operating system's: the
`java.` prefix there is a spelling accident of the JVM's property namespace, where on a home
directory and a class path it is the claim itself. `file.separator` and `path.separator`
keep theirs for the same reason and are the easy end of the same rule.

**`file.encoding` is `locale.getpreferredencoding(False)` and not `sys.getdefaultencoding()`**
— the name-shaped answer is the wrong fact. `sys.getdefaultencoding()` is fixed at `utf-8` on
every CPython 3 and describes `str`; Java's `file.encoding` is the charset an
`InputStreamReader` uses by default, which is the platform's I/O encoding. Measured here:
`cp1252` against a `sys.getdefaultencoding()` of `utf-8`, so the two differ and the obvious
answer is the one that would have been wrong.

Two `IJ.` lines of `:73-81` are outside the three classes, because the block prints method
names rather than property keys, and they get their own pair in `ij1/java_properties.py`:
`IJ.javaVersion` → `IJ.pythonVersion` (`RUNTIME_LINE_RENAMES`) and `IJ.isJava18()` dropped
(`RUNTIME_LINES_DROPPED`). The drop is the sharper of the two: `isJava18` is
`javaVersion >= 8`, a **capability gate** whose purpose is to ask whether a Java API is
present, and PyFiji branches on no Python version boundary — a renamed line would have had to
invent the question before it could answer it.

**The rename's value is a string where ij1's is an int, and that is the rename being honest.**
`IJ.javaVersion()` returns `8`, `11`, `17`: a *major* version, because every Java API gate is
a major-version gate. Python's gates are on minor versions, so `3` would distinguish nothing
and `sys.version_info.minor` would be a number under a name that does not say which 3 it is
minor to.

### 8.3 One kept name's accessor is being withdrawn, and it is kept anyway

`user.country` is one field of the JVM's `Locale.getDefault()`, fixed at JVM start. CPython
exposes the territory only through `locale.getdefaultlocale()`, deprecated in 3.11 and
scheduled for removal. The non-deprecated `locale.getlocale(LC_CTYPE)` answers a *platform*
locale name — measured `English_United States` here — with no territory component, and
`locale.normalize` leaves that string unchanged (also measured; its alias table is keyed
lowercase).

R1's drop clause is for a fact with **no analogue**, not for one whose accessor is awkward, so
the fact is kept: `system_properties._user_country` uses the deprecated call under a
`catch_warnings` and answers `None` the day it is gone — which is `System.getProperty`'s own
null, so `show` omits the line exactly as ij1 does for a property a JVM has not got. **A
graceful absence is available here because ij1's own method has one**, which is not true of
every field R1 will meet.

### 8.4 What had to be built underneath, and the three preferences that are printed and not obeyed

Nothing about the ruling, and nine small things about the port:

* `ij.get_version` and `ij.get_full_version`. **Fiji patches `IJ.getVersion()`** — it reads
  `2.14.0/1.54p` on the fidelity target where stock ij1 reads `1.54p`, measured by
  `tools/startup_line.js` and recorded in `imagej.version`'s docstring — so PyFiji keeps
  Fiji's shape with its own name in Fiji's slot, `0.0.1/1.54p`. `ImageJ.BUILD` is the empty
  string in 1.54p (`imagej.IJ_BUILD`), so `getFullVersion`'s first arm fires and both
  programs answer a `99` sentinel.
* `IJ.is_64_bit`, which is a **substring test on `os.arch`** (`IJ.java:1230-1234`) and not a
  pointer-width question. `imagej.version()` and `about_box.about_text` keep their
  `sys.maxsize > 2**32` and are not collapsed into it, because a 32-bit interpreter on an
  `AMD64` kernel makes the two disagree and each is asking its own question correctly.
* `prefs.custom_prefs_path`, which is `getPrefsDir`'s **first two rungs only**:
  `Prefs.preferencesPath` is assigned at `:418` and `:427` and the home-directory rung
  (`:430-438`) leaves it null, so a session reading `~/.imagej/IJ_Prefs.txt` omits the
  `*Custom preferences*` line. `prefs_path()` answers all three rungs and is the wrong
  function for this line.
* Four `Bit`s — `ONE_HUNDRED_PERCENT`, `BLACK_CANVAS`, `REQUIRE_CONTROL`, `NO_POINT_LABELS` —
  and two plain module bools, `point_auto_measure` and `point_auto_next_slice`.
* `gui.screen_device_bounds`, a third screen seam beside the two rectangles, because
  `listMonitors` walks `GraphicsEnvironment.getScreenDevices()` and **`ij.gui.GUI` never
  enumerates**.

**Three of the thirteen `Prefs` fields this window prints are printed and not obeyed**, and
each `Bit`'s note says so at the line: `open100Percent` and `blackCanvas` have no reader in
`ui/image_window`, and `requireControlKey` has no bare-letter accelerator arm to close
because PyFiji's shortcuts are Qt's (ADR 0002). That is stated rather than hidden, because a
reader of the Properties window would otherwise take the line as evidence the behaviour is
wired. The window reports the preference, which is what ij1's window does; whether a
preference changes anything is the row that reads it, and this row reads none of them.

**`NO_POINT_LABELS` is the block's one unloaded bit** — saved at `Prefs.java:611`, never
loaded — so ticking *Label points* changes this session and the next session reads `false`
again. ij1's defect, reproduced (ADR 0005), and it is `ANTIALIASED_TOOLS`' trap inverted:
there the declaration is `true` and the file bit is clear, here the declaration is `false`.

### 8.5 Fourteen lines over thirteen fields, and the other things only reading says

* **`:108` and `:110` both print `Prefs.useInvertingLut`**, with `intelByteOrder` between
  them. Reproduced rather than tidied: a port that printed thirteen lines would differ from
  ij1 in a way a user can see.
* **`:64-66` are three dead locals** — `userDir`, `userHome`, `osName`, read from
  `System.getProperty` and used by no statement below them. Not transcribed, named in
  `ij1/java_properties.py` so a reader diffing the two files finds the bullet.
* **`listMonitors`' `bounds2` is the previous rectangle and not a set** (`:149`), so A, B, A
  survives as three entries and A, A, B as two; the cap drops the eleventh silently; and
  **`n>1` means one screen prints nothing at all**, not even `Monitor1:`. All three are
  driven in `test_list_monitors_compares_with_the_previous_only_and_is_silent_on_one_screen`.
* **`:51`'s blank line is outside the applet arm** and is kept although `:42-50` is not.
* `System.gc()` at `:129` is declined for `about_box.py:128`'s reason, which makes this the
  second site and so the rule rather than the exception.

### 8.6 What the row's own constraint costs the evidence

§2's redaction paragraph still holds and now decides the test rather than the refusal: four of
this window's lines carry an absolute user path and `tools/redaction_sweep.py --check` greps
every tracked file for those. So **not one value is asserted**. What is graded is the shape —
the key order, the two-space indent against the heading's none, the five blank-line positions,
the eleven `IJ.getDir` lines in `GET_DIR_TITLES`' order, the absence of every dropped name,
and the window's title and size against `command-effects.tsv:398`'s
`wins=Results|Properties`. The committed cell records the title and nothing else, which is
why that is enough and also why it would not have been enough to stop a stub — #150's landing
rule is satisfied by the cell, and the eighty-line shape is what satisfies this document.

### 8.7 What moved

The mechanism queue **14 → 13** and the vocabulary **8 → 7**, a plain one-and-one, and the
**second consecutive retirement on one of #646's rulings** after #649's R3. Two rows in a row
have left that queue because somebody decided something rather than because anything was
built, which has never happened here before: a refusal sentence cannot distinguish *nobody has
written this* from *nobody has decided this*.

`mechanism-reach.tsv` is `0 6` by numstat a sixteenth time, a pure subtraction a sixth
consecutive one, with every surviving line byte-identical — and the departing entry leaves
`NARROW` with it, which is that tuple's **sixth** exit against a comment in
`tools/mechanism_reach.py` enumerating five and saying there is no sixth. `BACKLOG_ROWS`
**52 → 51** with `BACKLOG_GROUPS` **flat at 17**, because `Plugins ▸ Utilities @ invariant`
still holds three rows — which is what separates this from #649's landing, where the group
and the submenu emptied together, and is the first evidence that the thirteenth cause is
independent of the group count. The barrier census **921/1314/1 over 2236 → 927/1314/1 over
2242**, six arrivals all `built`, one departure, **nothing flipped**, and `refuses` flat
across the whole landing. `port_barrier`'s pin trio **315/352/81 → 315/351/80** on one def.
`silent_arms`' `ROW_EXPOSURE` **223 → 224** with its corpus **612 → 610** — the first fall of
two that count has taken, and both sentences were one absence stated from two ends, which the
old `java_properties` docstring said in as many words.

## 9. `Threads` runs, and the mechanism it named had been built for it and had not freed it

[#652](https://github.com/aseeber/PyFiji/issues/652), the **second** row to apply
[#646](https://github.com/aseeber/PyFiji/issues/646)'s **R1** and the one the ruling's *drop*
clause was written against: [ADR 0018](../adr/0018-refusal-classes.md)'s #648 addendum names
`Thread.getPriority` and the `ThreadGroup` tree in the ruling itself. §2 above is where
[#321](https://github.com/aseeber/PyFiji/issues/321) made the half of this ruling it could, over
this very class; §8 is #648 making the other half; this is that half applied back to the row it
was quoted from.

### 9.1 The mechanism arrived, the row did not move, and nothing could say so

`Threads`' refusal named two absences and the queue keys off the first:

> `java.lang.ThreadGroup` tree to fill the non-image top-level window `ij.text.TextWindow` with —
> #483 built the window … and this sentence said before it landed that paying it would not make
> the row faithful

[#483](https://github.com/aseeber/PyFiji/issues/483) built `ij.text.TextWindow`. The row went on
refusing. The sentence had **predicted** that, in those words, and was right — and the queue could
not hold the prediction, because a mechanism entry is a name and a pattern, and a sentence keeps
matching its pattern after the thing it names has arrived. `tests/test_editor.py` files this as a
**sixth** way to lose a label from `a non-image top-level window`: the first way is *the window was
built*, and this is the same event observed a long interval later, with a decision in between.

What the second absence was, measured rather than argued: a `ThreadGroup` is a JVM construct and
CPython has no grouping of threads at all, so it was never payable. **A refusal waiting on an
unpayable absence is a refusal waiting on a ruling**, and that is the shape R1 exists to end.
#649's R3 and #648's R1 are the two entries before this one that left on a ruling; this is the
third in three commits, and `tests/test_command_registry.py` files it as the **eighth** shape a
mechanism filing can take — a sentence naming two absences, one payable and one not, where paying
the first moved nothing.

### 9.2 What R1 classifies here, 3 / 0 / 4, and the empty middle is the reading

`ij1/thread_lister.py`'s `KEPT`, `RENAMED_IS_EMPTY` and `DROPPED`, graded from both ends by
`tests/test_utilities_rows.py::test_r1s_classification_of_this_row_is_graded_from_both_ends`:

| class | n | members |
| --- | --- | --- |
| kept | 3 | `Thread.getName`, `Thread.isDaemon`, `Thread.isAlive` |
| renamed | 0 | — |
| dropped | 4 | `Thread.getPriority`, `ThreadGroup.getName`, `ThreadGroup.getMaxPriority`, `ThreadGroup.enumerate` |

**The empty middle class is structural and not an omission.** R1's rename clause is for facts the
runtime states about *itself* — a Java version, a VM vendor, a class path — and `ThreadLister`
prints none: a thread's name, daemon flag and liveness are the same fact in both runtimes under
the same name. `java_properties` renames four of eighteen because four of its keys are the JVM
describing itself. So a row can apply R1 and populate two of its three classes, and which two is
decided by whether the row prints anything about the runtime at all. The empty set is declared
with its reason, so the line can only be removed by a ticket that finds a rename here and
says why.

**The kept three are a table of thunks, not a list of names**, for `system_properties.KEPT`'s
reason: the mapping from `Thread.getName` to `t.name` is the claim, and a name on its own cannot
be graded against the thing it names. `running_threads()` is built out of that table, so the
classification and the tuples the formatter is handed cannot drift.

### 9.3 Dropping a structure costs the output three things, and all three are visible

ij1's text is a tree. PyFiji's is a list, and the difference is three separate losses:

* **The group header lines.** ij1 opens `Thread Group: system  Max Priority: 10` and a blank line,
  and carries one such pair per group.
* **The indentation.** Every thread line in ij1 is indented four spaces per enclosing group — never
  zero, because `listAllThreads:89` always calls `list_group` with the root. Here it is `""`,
  because the thing it counted is gone.
* **The ordering.** ij1's is group-major; this is `threading.enumerate()`'s, which is `_active`'s
  dict order — insertion by thread identifier, main thread first.

The two alternatives were both rejected as the fabrication R1's drop clause forbids: inventing a
single root group to print a header for, and indenting everything four spaces so the output *looks*
like ij1's. Neither corresponds to anything this runtime has.

**`list_group` is kept and has no caller.** It is nineteen lines of ij1 transcribed, and deleting
it would make this port's account of `ThreadLister.java` stop at `:48` — the reading that the group
line is *dropped* is only legible beside the thing that would have drawn it.

### 9.4 The enumeration is not the structure renamed, and the error runs the other way

`threading.enumerate()` replaces `ThreadGroup.enumerate` as the source of threads, and the two
answer different questions in opposite directions:

* ij1 climbs to the **root** group, so it reports every thread the JVM has — `Reference Handler`,
  `Finalizer`, `Signal Dispatcher`, the `ForkJoinPool` workers, AWT's `EventQueue`.
* `threading.enumerate()` is `list(_active.values()) + list(_limbo.values())`, a registry
  `threading` fills from `Thread.start()` and `current_thread()`. **A thread started by a C
  extension is not in it** until it calls into Python and acquires a dummy, so PySide6's own
  workers can be missing.

So the window **under**-reports where ij1 **over**-reports, and `DROPPED`'s entry says so rather
than leaving a reader to take the one for a translation of the other.

**And CPython's own docstring is wrong about this in a way that reaches one line of output.**
`threading.enumerate.__doc__` says the list *"excludes … threads that have not yet been started"*;
the code returns `_limbo` as well, and a thread in `_limbo` answers `is_alive()` **false**, because
`self._started` is not set until the bootstrap runs. So `:47`'s `" Not Alive"` suffix *is* reachable
from this row, in a window no test can open deterministically. The formatter keeps both of `:43`'s
and `:47`'s arms and they are graded over explicit arguments, which is the only oracle a race has.
`None` is not reachable: `enumerate()` holds a lock and yields objects, where ij1's array is sized
from an estimate and padded.

### 9.5 The fourth `TextWindow` constructor to land, and it is the one with twelve callers

`:22` is `new TextWindow("Threads", caw.toString(), 420, 420)` — the **four-argument `String`**
constructor (`TextWindow.java:44-46`), which delegates to the five-argument `String` one
(`:56-63`). #483 built the `ArrayList` overload and
[#528](https://github.com/aseeber/PyFiji/issues/528) the path one; this is the third seam, and
`grep -rn "new TextWindow(" ij/` says it is much the largest: **20 sites, 15 of which reach it** —
12 through `:44-46` and 3 directly — against 3 for the `ArrayList` form and 2 for the path form.
`Show Info...`, `Executer`'s and `IJ`'s exception windows, `ResultsTable.show`'s non-Results arm
and `NewPlugin`'s table all arrive through it.

**The difference between the two five-argument constructors is one statement and it is a split.**
`:61` is `textPanel.append(text)`, which splits on newlines; `:78` is `append(ArrayList)`, which
does not. `ij1/text_panel.append_rows` is `TextPanel.java:199-206` lifted to module level so that
both callers run the same three statements, and `ij1/text_window.open_string_window` is where the
split happens for the window. That it happens one layer above ij1's is the `show_listener` seam
and not a divergence in the result: `append(String)` and `append(ArrayList)` end in the same
`appendWithoutUpdate` loop and set `unsavedLines` the same way, so the panel is identical.

**It matters by exactly one row.** `list_all_threads()` ends every line in `"\n"`, and Java's
`split` drops trailing empty fields where Python's does not — so a port that handed the lines over
as a list would show a blank last row ij1 has not got. `open_window`'s docstring had said in as
many words that `open_window(title, headings, text.split("\n"), ...)` *"would be wrong"*; this is
the ticket that needed the right one.

### 9.6 What the cell can see, and what it cannot

`command-effects.tsv:399` is `wins=Results|Threads` on both specimens, 38 ms and 42 ms —
invariant-tier, one key, and **not one character of the text**. The landing-rule test derives the
delta off the reference's own `obs` term (`wins=Results>Results|Threads`) the way §8's does, and
asserts the window's shape rather than its content.

**The content can never be committed as a reference and the reason is not #648's.** §8.6 records
that `ImageJ Properties` cannot have one because four of its lines carry an absolute user path and
`tools/redaction_sweep.py --check` forbids that. A thread list carries no path at all —
`redaction_sweep` has nothing to say about it — and it still cannot have one, because the list is
*this process's* and no two runs of the suite agree. `tests/test_gel_analyzer.py` files the two as
two positions on the same span: *ungradable because the content is not reproducible* beside
*ungradable because this repository forbids committing it*, with the same one-key cell and nothing
in the membership test able to tell them apart.

What is asserted instead: every line is a `print_thread_info` line at indent `""`, the row count
equals `len(running_threads())`, no line carries `Priority:` or `Thread Group:` or a leading space,
the main thread is in it, and the headings are `""` — which is `:45`'s argument and the
single-column no-headings panel `text_panel.NO_HEADINGS_COLUMNS` describes.

### 9.7 What moved (integrated in v0.4.0 after Batches 15-24)

This row landed on top of the post-Batch-24 backlog (`Release v0.4.0`, committing PR `#660` rebased
on `main`), retiring the **final** `NeedsMechanism` entry in `command_survey.MECHANISM_NAMES`:
`a non-image top-level window` (`1 -> 0` remaining backlog entries, `419 -> 420` running menu rows).

### 9.8 What is not done

* **`list_group` has no caller** and is kept on purpose (§9.3). The day a PyFiji thread-grouping
  concept exists, R1's drop clause stops applying to it and this function is what the row would
  reach.
* **`:23-24`'s empty catch is not reproduced.** In ij1 a failure in either the walk or the window
  loses the row silently; the old reason was that it would swallow this module's refusal sentence,
  and the new one is `CONTEXT.md`'s standing caution about swallowing exceptions.
* **`:27-33`'s alt-key arm** — `SwingUtilities.invokeLater` scheduling `((Object)null).toString()`
  to *"cause an exception on the EDT"*. Unreachable twice over: `IJ.alt_key_down()` is permanently
  false for every PyFiji gesture and PyFiji has no EDT.
* **`IJ.getApplet()!=null` (`:16-17`)** is a named absence rather than a transcribed branch.
* **`TextWindow.create:110-122`'s remembered geometry** is unchanged by this row: `Threads` is none
  of the three titles that read a location out of the preferences file, so `:126-130`'s arm is the
  one ij1 took on the desktop the reference was measured on. `ij1/text_window.py`'s own docstring
  is where that absence is written up.
