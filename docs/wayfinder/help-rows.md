# `Help`'s two invariant rows are one class answering twice and one picture that rebuilds, and what stops the second is two numbers of one rectangle

[#315](https://github.com/aseeber/PyFiji/issues/315), the submenu x tier unit over
`Help > About ImageJ...` (`ij.plugin.AboutBox`, `Menus.java:256`) and
`Help > Refresh Menus` (`ij.plugin.ImageJ_Updater("menus")`, `Menus.java:253`).

**No Fiji was launched, no `jjs` was run and no reference was taken**: every figure below
comes off `docs/wayfinder/command-effects.tsv`, the pinned 1.54p tree under `build/ij1src/`,
and this package's own source.

Modules: `src/pyfiji/ij1/about_box.py`, `src/pyfiji/ij1/imagej_updater.py`.
Assertions: `tests/test_help_rows.py`, 32 of them, in seven sections matching the numbered
sections here.

|  | before | after |
| --- | --- | --- |
| rows this ticket answers | 0 of 2 | 2 of 2, both `NeedsMechanism` |
| new mechanism names | — | 1 |
| purpose-built references taken | — | 0 |
| committed cells read | — | 2 |
| backlog rows | 228 | 228 |
| rows still somebody's to build | 125 | 123 |
| tickets | 80 | 80 |
| mechanism queue labels | 101 | 103 |
| `command_survey.MECHANISM_NAMES` | 36 | 37 |
| `mechanism_reach.NARROW` | 7 | 6 |
| `mechanism_reach.NARROW_REACH` | 3 | 3 |
| `port_barrier` modules / refusing / whole-body | 192 / 225 / 65 | 194 / 229 / 67 |

The backlog is unmoved because a row that names a mechanism stays in it; the queue is what
grows, and the undischarged count is the one that reads this ticket.

## 1. One class backs both `Update ImageJ...` and `Refresh Menus`, and they are answered out of different tables

`ij.plugin.ImageJ_Updater` is the only class in the tree whose two rows come from two
refusal vocabularies:

| row | entry | answer |
| --- | --- | --- |
| `Help > Update ImageJ...` | `ij.plugin.ImageJ_Updater` | `NoFaithfulForm`, `executer.NO_FAITHFUL_FORM` |
| `Help > Refresh Menus` | `ij.plugin.ImageJ_Updater("menus")` | `NeedsMechanism`, `imagej_updater.MENU_GAPS` — **and `runs` since [#529](https://github.com/aseeber/PyFiji/issues/529)**, out of `imagej_updater.MENU_ROWS`, which is a third table and the strongest form this pair can take |

`docs/wayfinder/the-scope-floor.md` §2 predicted this pair when it ruled the first of them —
*"`Help ▸ Refresh Menus` is `ImageJ_Updater` at `arg="menus"` → `Menus.updateImageJMenus()`,
touching no jar. **Buildable, and the reason the ruling is per row.**"* — and the prediction
holds in the half that matters and fails in the half it guessed at. Nothing on this row goes
near a jar. It is also not buildable.

**The branch is the first statement of `run`**, `arg.equals("menus")` at
`ImageJ_Updater.java:17`, and it is above every line ADR 0018 §7's ruling speaks about:
`getResource("/ij/IJ.class")` is `:23` and `saveJar(file, jar)` is `:79`. A class-shaped
ruling would have put both rows in one table and there is no table either row could have
shared. `tests/test_help_rows.py` reads all three line numbers off the pinned tree rather
than off this paragraph, so a later edit that moved the fork below either statement goes red.

`tests/test_menus.py`'s `NoFaithfulForm` assertion carried a comment saying `Refresh Menus`
*"stays `NotBuilt`, so a ruling that had been written per class rather than per row would
show up here as 2"*. That number did not move when this ticket took the sibling, which is
the same claim in a sharper form.

## 2. Five of the six statements under `Refresh Menus` were answered and the row refused anyway — until the sixth turned out to be in another method

`updateMenus` (`ImageJ_Updater.java:183-190`) is a two-armed wrapper over one call, and
`Menus.updateImageJMenus` (`Menus.java:1705-1714`) is six statements.
`imagej_updater.UPDATE_IMAGEJ_MENUS` pairs each with what answers it, and the only one with
no counterpart is `IJ.resetClassLoader()` — a JVM classloader this package has no analogue
for and does not want one.

So the reset, the rebuild, the error report, the macro set and the status line all exist.
What does not exist is anywhere for the result to go. **`menus.reset_menu_bar`'s own
docstring is the witness and it was written before this row had a ticket**: the block is
*"what makes a **second** `add_menu_bar` in one process safe, which PyFiji needs and a JVM
gets for free."*

A `Refresh Menus` that called `menus.add_menu_bar()` and returned would therefore be a false
green of the exact kind this repository exists to refuse. Every statement would execute, the
model would genuinely be rebuilt from a rescanned plugins directory, nothing on screen would
change, and the row would report success — because `ui/main_window._build_menus` walks the
bar once and `executer.register_menu_rows()` registers once, both before any click.

**And the committed cell could not tell that apart from a correct run**, which is why the
refusal is decided from the source. See §3.

### Paid by [#529](https://github.com/aseeber/PyFiji/issues/529), and the sixth statement was in the wrong method

The row runs. What it was waiting on is not in `updateImageJMenus` at all: it is
`addMenuBar`'s own last act, `ij.setMenuBar(mbar)` at `Menus.java:270-273`, which ij1 runs on
the **first** build as much as on a rebuild. PyFiji had those four statements spelled inline
at the end of `ui/main_window._build_menus` — as part of a constructor, which a rebuild
cannot call — so the gap was a scope rather than a method. `MainWindow.set_menu_bar` is the
method, `menus.add_menu_bar` ends on it, and `menus.update_imagej_menus` is then six
statements with no machinery.

The paragraph above is left standing because it is still the right reading of what a false
green would have looked like, and `docs/wayfinder/live-menu-bar.md` §5 is the account of what
the build actually was. Two things that section records and this one should not repeat:
`updateImageJMenus` calls none of `_build_menus`' eight mechanisms and neither does PyFiji's,
which is Fiji's measured `cmds 917>812`; and `menus.reset_menu_bar` carried one line that is
not in ij1's `:99-107` block, under a reason about this very row that turned out to be false.

## 3. The cell for `Refresh Menus` grades a branch, and the only column that moved is the clock

`command-effects.tsv`'s row is `-` in `after` and `-` in `obs` on both specimens: of the
twenty-five terms the harness reads, not one moved. That is `--pane tier`'s `silent`
predicate, and here it is also a reading of an `if`.

`updateMenus` logs *"Refresh Menus: N ms"* under `IJ.debugMode` (`ImageJ_Updater.java:187`)
and says nothing otherwise (`:189`), and `IJ.log` opens a `Log` window the harness counts in
`wins` and `titles`. Neither specimen recorded one, so `IJ.debugMode` was false for both
readings and the cell grades the `else`. Both arms of `imagej_updater.update_menus` used to
refuse at the call they share; since #529 both arms **run**, and `IJ.debugMode` is a static
this port does not have, so `run` can only ever reach `:189` — which is the arm both
specimens recorded. The `debug_mode` parameter exists so a test can drive `:186-187` without
inventing the flag, and that test asserts the quiet arm writes no log line at all.

**The durations do not agree and nothing else in the cell does anything**: 8,023 ms on
specimen A against 152,705 ms on specimen B, a factor of nineteen for a row whose observable
effect is nothing at all. The tier is computed from the terms and not from the clock, so a
row can be `invariant` and take two and a half minutes. Recorded because a later reader
timing a PyFiji `Refresh Menus` against *"the reference"* would be comparing against
whichever of the two they happened to read. The assertion is written as an inequality rather
than as the two readings, so a re-reading changes both numbers and keeps the finding.

## 4. `About ImageJ...`'s picture rebuilds bit for bit, out of machinery that was already here

The cell is identical on both specimens and carries a whole image: `img.w=600; img.h=426;
img.bd=24; img.n=1; img.px=3db184a0; img.lut=direct; img.labels=35b210c7`. `img.px` is the
first four bytes of SHA-256 over 255,600 big-endian `int`s
(`tools/command_effects.js:1212-1218`).

`about_box.about_processor` reproduces it exactly, in three calls and no arithmetic of
PyFiji's own:

* `awt_image.create_image` on `about.jpg`, read out of the install's own ij jar;
* `ImagePlus.from_awt_image`;
* `image_processor.resize` to six times each axis at `NONE`.

`docs/wayfinder/jdk-image-decoders.md` is why the first can be trusted rather than merely
observed to agree: OpenJDK 8 bundles IJG libjpeg 6b and both of the JDK's JPEG front doors
load it, so Pillow's decode is the same engine behind a different door. This row is a
seventeenth case of that finding and nobody had to take a reference for it.

The resize is nearest-neighbour because `ImageProcessor.interpolationMethod` is `NONE` at its
declaration (`ImageProcessor.java:95`) and nothing on this path sets it, so
`image_processor.resize`'s default argument is already ij1's.

**The cell also rules out the fallback arm, from arithmetic over two constants.**
`AboutBox.java:40-41` substitutes `new ColorProcessor(55,45)` when `/about.jpg` is not on the
classpath, which is `330x270` at six times. The cell says `600x426`, so the resource was
found on both readings and `100x71` is the shipped picture's size.

The resource is located by what holds `ij/ImageJ.class` and not by a filename, because
`AboutBox.java:30` asks `ij.ImageJ`'s own classloader. The version is in the filename on this
install and nothing may depend on it — `tools/ij_fixture.py`'s note about a version that
moves when the updater runs.

## 5. Five of the seven text boxes land on the recorded rectangle, and the two arms that produce them had never been exercised

`text_roi.update_bounds` has carried `CENTER` and `RIGHT` since it was written, under a
docstring saying *"no specimen in evidence is anything but `LEFT` — where the arm is a bare
`break` and none of this shows. That is the sixteenth caution's exact shape, on a branch
rather than a guard."*

`AboutBox` uses `RIGHT` twice and `CENTER` five times, and the cell records every resulting
rectangle. So this row is the first evidence those two arms have ever had, and it arrives
from a reference taken before either was written. Both check out, including the part a first
draft of that module got wrong: `oldWidth` is **1** and not 0, because the constructor calls
`super(x, y, 1, 1)` at `TextRoi.java:49` and `Roi.java:158` overwrites the zero three lines
after setting it. `RIGHT` at `x=580` with a 276-wide box lands at `580+1-276`, and the cell
says 305.

**The ascent shift is in the constructor and not in `updateBounds`.**
`TextRoi(String,double,double,Font)` (`TextRoi.java:48-58`) is the only one of the six
constructors that moves the box after `init` returns, subtracting `metrics.getAscent()` from
the `y` it gets back. So the `y` `AboutBox` passes is a baseline and the recorded `y` is that
minus the ascent — 60 against 14 at size 45, 105 against 84 at size 20. `setJustification`
then calls `updateBounds` a second time (`TextRoi.java:413`), which recomputes `x`, width and
height and leaves `y` where the shift put it.

The five that reproduce are indices 1, 2, 3, 4 and 6. Index 4 is in that set although
PyFiji's own `text[4]` differs: feeding ij1's string reproduces the recorded box, which
proves the geometry and says nothing about the text.

**One reading is taken *out* of the cell rather than checked against it.** `text[4]` is
`"Java "+System.getProperty("java.version")+" (64-bit)"`, and the harness recorded a
rectangle and never the string. The advance of `Java 1.8.0_322 (64-bit)` at size 20 is
exactly what that box's width implies, so the reference JVM's version is legible from a
rectangle — and it agrees with `docs/agents/measuring.md`'s bundled Zulu 8.0.322.

Index 5 is the one box nothing can rebuild. `text[5]` is `IJ.freeMemory()`, which is a
*machine* reading rather than a JVM one, and the two specimens agreeing about it is a fact
about one run and not about the row.

## 6. What stops the row is two numbers of one rectangle, and the other two are already right

> **Discharged by [#589](https://github.com/aseeber/PyFiji/issues/589).** The size was
> measured, the row runs, and `an unmeasured Java2D advance` has retired from
> `command_survey.MECHANISM_NAMES` and from `mechanism_reach.SITES`. This section is kept
> as it was written because its *prediction* is the finding — see §8.

`AboutBox.java:46` builds `SansSerif PLAIN 45` and `:48` is the first `add(...)`. That
reaches `TextRoi.updateBounds`, which measures the line through `stringWidth`
(`TextRoi.java:544-547`), and `src/pyfiji/ij1/font_advances.txt` had rows at 9 through 20 and
at 24 and none at 45.

It is not an arithmetic gap, and that table's own header is the ruling: *"Java2D grid-fits
its advances through the face's own hinting, so `round(hmtx*size/unitsPerEm)` is wrong for 10
to 64 of these 224 characters at every size in both styles — and the error does not shrink
with size."* An advance is a measurement; the only instrument that takes one is
`tools/roi_bounds_reference.js` under the JVM Fiji bundles; and it holds neither lock, so the
day it is run at 45 this row runs with no code change.

**The price is two numbers of one rectangle rather than a whole box.** `text_roi`'s docstring
divides that module in half — *"one axis is arithmetic over two numbers from a font file, the
other is a measurement"* — and size 45 is where the halves come apart.
`fonts.java_font_metrics(45, "SansSerif")` answers with no table at all, because `metrics_em`
merges `hhea` triples: ascent 46, height 58. So `text[0]`'s box is already known to be
`y = 60 - 46` and `h = 58 + 2`, and the cell records 14 and 60. What the mechanism buys is
`x` and `width`.

That is why the vertical arithmetic is not withheld, and it is why the mechanism is named
`an unmeasured Java2D advance` rather than for a font or for `ij.gui.TextRoi`: naming the
class would price a module that deliberately transcribes one method of a 743-line file, and
that module is not what is absent — it runs, and it answers this row's other six boxes on the
same call. Six of the seven need only what is committed, because `SMALL_FONT` is 20.

## 7. Five smaller readings, all asserted

* **The memory guard drops a line without moving the last box.** `AboutBox.java:59`'s
  `IJ.maxMemory()>0L` leaves six members instead of seven, and `text[6]` lands in the same
  place — because it is placed off `ip.getHeight()-10` and not off the accumulated `y`, so
  the run of 27s stops before it. `ij.max_memory` answers with the machine's physical memory
  here, so seven is the arm PyFiji would take and it is the arm the cell recorded.
* **The status line pluralises unconditionally.** `Menus.java:1713` writes
  *"Menus updated: 1 commands, 1 macros"* for one of each. ADR 0005 reproduces ij1's defects,
  and `ij.free_memory`'s unit switch is the same rule in the other direction.
* **The mechanism `Refresh Menus` joins gained its second ij1 door on this commit, and the
  walk is what found it.** `mechanism_reach --check`'s `second-reading` clause reported *"1
  row(s) the port says are waiting on a mechanism, which the `sealed` walk rules out"*,
  because `a menu bar that gains a row after the build` was sited only on
  `Menus.installPlugin` and this row reaches `Menus.updateImageJMenus` instead.
  `grep -rn updateImageJMenus ij/` gives one declaration and three calls in two classes —
  `ImageJ_Updater`'s two arms and `PluginInstaller.java:97`, which is
  [#339](https://github.com/aseeber/PyFiji/issues/339)'s `Plugins > Install...`.
* **`mechanism_reach.NARROW` lost a member for the first time.** Adding that second door
  widened the mechanism's reach past one row, so the calibration stopped deriving the
  membership on the same run the disagreement above stopped being reported.
  [#306](https://github.com/aseeber/PyFiji/issues/306)'s argument for it was *"the two rows
  that call them are the only rows in ij1 that can"*, which was a true sentence about
  `installPlugin` and a false one about the mechanism. The narrowness belonged to the site.
* **A refusal sentence that itemises what it has already built pays for it.** `Refresh
  Menus`' first sentence listed the five answered statements by name, and `claim_audit` read
  all five as owed a prose ruling — `ij.IJ.error` among them — because that tool cannot tell
  a class named because it is absent from one named because it is present. The sentence now
  refers to `imagej_updater.UPDATE_IMAGEJ_MENUS` instead, which is `image_info`'s rule for
  the same hazard, and the residue fell back by one before any pin was edited.

## 8. #589: the measurement, and the one statement that was not placement

**The size was measured and the row runs.** `45` into `tools/roi_bounds_reference.js`'
`SIZES`, `tools/roi_bounds_survey.py --measure`, and `font_advances.txt` gained two rows
(PLAIN and BOLD). All four numbers of `text[0]`'s rectangle came out right on the first
comparison, and with ij1's own seven strings the **whole** of `img.ovl` reproduces term for
term — `7;0:305,14,276,60;…;0:326,395,265,28`, which is the cell.

**The queue could not have priced this row and this file could.** §6's own prediction was
*"the day it is run at 45 this row runs with no code change"*, and the Work-left bullet
beneath it said the opposite in the same breath — *"that turns `About ImageJ...` from
refusing to one statement further on, not to running"*. Both were written at #315 and the
second was right. `ij1/about_box.py` said it too, under its own heading.

So the knowledge was in the tree three times over, and the one place it could not be was
**`MECHANISM_NAMES`**, which records what a row stops *on* and has no field for what lies
below it. A reader pricing this row off `command_survey --pane mechanism` — which is what a
mechanism ticket reads — saw a one-line measurement and nothing else. That is #570's *"no
field for how much"* from the other side: there the queue overstated a row by naming a
4,440-line class for five lines of work, here it understated one by naming the first
absence and not the remainder.

**Two of the three remaining statements were free and the third was not.** `imp.setOverlay`
wanted a list of `Roi`, which ADR 0007 §6 already makes an overlay; `imp.show()` wanted the
seam #39 built. `ImageWindow.centerNextImage()` is one statement —
`centerOnScreen = true`, `ImageWindow.java:711-713` — and it reads as placement. The static
has **two** readers, eleven lines apart in the class that declares it:

| `ImageWindow.java` | what it does |
|---|---|
| `:142-143` | `GUI.center(this)` — the placement a reader expects |
| `:49` | `textGap = centerOnScreen?0:TEXT_GAP` — **deletes the info-line band** |
| `:145` | `centerOnScreen = false` — unconditional, so the flag is spent by the first window built |

So this row's window is both moved *and* 11 px shorter than the same image's ordinary one,
and it has no subtitle to paint. `frame_size(600, 426)` is 626x**486**; the cell says
`967,229,626,475`. Those eleven pixels are the only evidence anywhere in this tree that the
second reader exists, and a port that had treated `centerNextImage` as a `setLocation`
would have been wrong in a term it was already asserting.

`gui.center` was written at #36 for `GenericDialog` and this is its first image-window
caller, which `ij1/gui.py`'s *"the image window is not one of them in the usual case"* now
says out loud rather than by implication.

**`port_barrier`'s census moves by one row, and the row is the wrong one**: 859/1052/1 ->
859/1053/1, the arrival being `AboutBox.run` reading **`refuses`**. `run` reaches
`overlay_boxes` -> `text_roi_bounds` -> `_refuse`, a guard kept for a size nobody has
measured — and `AboutBox` asks for 20 and 45, both of which the table now has. So the
method that makes the row run is filed on the unfinished side, behind a branch no click can
enter. Third consecutive landing where the paying method does that.

**The flat measurement underneath it is the more useful one.** Before `run` became
`AboutBox.run` the census was *completely* flat — nothing arrived, left or flipped, over a
landing that retired a mechanism and made a row run — because `transcribed_methods` counts
methods **of a class** and `AboutBox`, `TextRoi` and `GUI` were each transcribed here as a
module of free functions. **43 of the 241 credited classes still are**, including
`ByteProcessor` and `ColorProcessor`. `AboutBox` left that set only because
`executer.register` wants a factory it can call. `tools/port_barrier.py`'s own ledger
carries the measurement.

## Work left

* **`text[5]`'s box is reconstructed, not reproduced.** `IJ.freeMemory()` is this process's
  memory and not that one's. The width is recoverable anyway because **every decimal digit
  in Arial shares one advance** (11 px at size 20), so the box depends on the string's
  *length* alone — the recorded 240 says 22 characters. A first draft of the test used the
  live string, passed, and failed on the next run inside the same session when in-use memory
  crossed from two digits to three and the box grew to 251. Both are asserted.
* **`ij1/about_box.py` is a module of free functions, so none of it is in the barrier
  census.** Not a defect of this row; a property of 44 classes, now measured and recorded in
  `tools/port_barrier.py`'s ledger. Whether that column should count module-level `def`s
  credited to a class is a question for whoever owns it.
* **Whether PyFiji's About box should carry ij1's licence line** — `text[6]` is *"ImageJ is
  in the public domain"*, a true sentence about ij1 and a licence claim in an application
  that is not ij1. It is transcribed unchanged and left unruled, and **the reason it was
  free to defer has expired**: the bullet used to end *"it sits three boxes below the
  refusal, so no build turns on it today"*, and since #589 the row runs and the sentence is
  drawn into a window a user can open. It is now a live claim and it is a human's to rule
  on — the same ruling that decided `text[0]` and `text[4]` the other way under ADR 0005.
  `docs/adr/0004-lgpl-compliance.md` is where it would be decided, and
  `tests/test_help_rows.py` asserts the literal so that nobody decides it quietly instead.
* ~~**`a menu bar that gains a row after the build` now carries three rows**, and
  [#339](https://github.com/aseeber/PyFiji/issues/339) will make it four through the second
  door this ticket declared. The mechanism itself is one ticket: a menu bar `ui/main_window`
  can be asked to re-read.~~ **Done by
  [#515](https://github.com/aseeber/PyFiji/issues/515) for half the name and not for this
  row.** It did make four, and the ticket built the *other* three rows' half: a menu
  `ui/main_window` is the peer of, so a row added at run time draws. `Refresh Menus` was
  never one of those — `updateImageJMenus` builds a second `MenuBar` and `menus.showing`
  asks identity — so the name retired and this row re-filed onto `a menu bar rebuilt and
  replaced after the build`. What it owes is in `docs/wayfinder/live-menu-bar.md` §3 and is
  two things rather than one: the adoption, and a ruling on which of `_build_menus`' eight
  mechanisms re-run when the bar is replaced. **Done by
  [#529](https://github.com/aseeber/PyFiji/issues/529)**, which found the adoption was
  `addMenuBar`'s own last statement rather than the rebuild's, and found the second item was
  never a ruling: `docs/wayfinder/menu-census.mr.a.tsv` had already measured Fiji losing 105
  commands and 126 leaves, so the answer is *none of them* and the reading was waiting to be
  read. The successor name retired with the row, one ticket old.
