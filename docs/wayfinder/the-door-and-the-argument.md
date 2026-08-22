# The door and the argument

[#156](https://github.com/aseeber/PyFiji/issues/156): can the 12 `NO INSTRUMENT` rows be measured
at all, and what does the instrument cost. The rules and their measurements live in
`tools/outside_jvm.py`'s docstring and in [ADR 0014](../adr/0014-evidence-tiers.md)'s #156
addendum, which own them. This document is the part a tool cannot hold: **what was tried, what it
cost, and the row the ticket was not looking for.**

## 1. What the answer is, in one table

| the ticket asked | the answer |
| --- | --- |
| is a spawned process observable from the harness? | **no**, and the reason is the JDK's API, not this desktop |
| does the instrument belong in `command_effects.js` or beside it? | **beside it** — the population is a query over ij1, and the argument is not a cell at all |
| what are the 12 rows' tiers once measured; does the column move? | **not for the 12**, and **yes for a 15th row nobody flagged** |
| if no instrument is worth it, what do the rows close on? | the argument they hand the boundary, resolved at build time, plus a citation |

The ticket ordered its own bullets by how likely each was to be cheap, and the order was
backwards: the last bullet — *"if the answer is that no instrument is worth it"* — is the one that
landed.

## 2. The capture, refused, and measured rather than argued

Eight of `empty-cells.tsv`'s discharges asked for the same thing: *"sample the process table (or a
`ProcessBuilder`-level shim) around the row and record the child's argument vector."* Three things
were tried.

**A Nashorn `SecurityManager` cannot exist.** `Java.extend(java.lang.SecurityManager)` dies with
`ClassCircularityError: java/lang/invoke/MethodHandle` — installing the manager makes loading
Nashorn's own adapter re-enter `checkPermission`. That looked like the end of the route and it was
not, which is why it is written down.

**A real one is buildable with no `javac`, and Javassist is already in Fiji's jars.**
`javassist-3.30.2-GA.jar` compiles and loads a `SecurityManager` subclass from a string, so
`measuring.md`:479's *"the bundled JDK is a JRE"* does **not** block this. Armed over the two calls
these rows make, denying so that nothing is spawned:

```
checkExec(cmd=rundll32)
checkPermission(java.awt.AWTPermission | name=showWindowWithoutWarningBanner)
checkPermission(java.awt.AWTPermission | name=accessClipboard)
```

**The URL is absent and so is the folder.** `Runtime.exec(String)` hands `checkExec` only
`cmdarray[0]`, and `Desktop.open` throws on an AWT permission naming no file — it never even
reaches the `FilePermission("<<ALL FILES>>","execute")` check that a reading of the JDK would
predict. **The JVM's only hook is a detector, not an identifier.**

**And the process census is worse than it looks, in the one place it should be best.**
`BrowserLauncher.openURL` blocks on `process.waitFor()` (`:99`), so `rundll32` is born and dead
inside the row's ~150 ms; a sampling census would be racing the thing it measures, which is
`measuring.md`'s *sample a change with a control* hazard. And for the seven `Show Folder` rows there
is nothing to sample at all: on Windows they leave through `Desktop.open` (`SimpleCommands.java:257`
— the `Runtime.exec` at `:249` is inside `if (IJ.isLinux())`), and `Desktop.open` on a folder
Explorer already shows **focuses the existing window and spawns no process**. So the row a census
handles best is the one it races, and the seven it would be built for are invisible to it.

## 3. Why the argument must not be a cell either

The obvious fallback is to record the resolved string. `IJ.getDir` (`IJ.java:1865-1913`) is public
and pure, so the seven folders are one call each and the five URLs are the `arg` column with
`IJ.URL2` substituted for the empty one. It would take no launch and no desktop.

**It is still the wrong asset.** `IJ.getDir("plugins")`, `"luts"` and `"imagej"` resolve through
`Menus.getPlugInsPath()` and `Prefs.getImageJDir()` — constants of *this install* — and `"temp"`
and `"home"` are constants of *this machine*. A committed cell holding them is
`menu-geometry.tsv`'s expiry hazard exactly ([#110](https://github.com/aseeber/PyFiji/issues/110)):
it goes stale when the install moves and reads as *PyFiji opens the wrong folder*. So the rule
resolves the argument **at build time from the accessor the row itself calls**, and the reference
records only that the row crossed and by which door.

## 4. Sub-shape three of the ticket: the tier, and where it actually moved

`showdirImage` is the one of the seven whose argument is not an install constant.
`IJ.getDir("image")` reads the front image's `FileInfo.directory` (`IJ.java:1893-1898`), so it is
state-dependent — and it reads `invariant` only because **both specimens were saved to the same
`<tmp>/s.tif`**. Its other two arms, `IJ.noImage()` and `IJ.error("No file is associated with
front image")` (`SimpleCommands.java:224-231`), are unmeasured. That is
[#155](https://github.com/aseeber/PyFiji/issues/155)'s *"a cell that depends on run history rather
than on the specimens"* met from a third direction.

The other eleven stay invariant, and correctly.

## 5. The row the ticket was not looking for

**`File ▸ New ▸ System Clipboard` reads the operating system's clipboard.** `Clipboard.java:99`
takes `Toolkit.getSystemClipboard()`, `:116` reads its contents, `:133` shows the result as a new
image. Its sibling `Edit ▸ Copy to System` **writes** the same clipboard at `:106` with every
`Throwable` swallowed at `:107`. `reset()` calls `ImagePlus.resetClipboard()`
(`command_effects.js:1288`) — ij1's *internal* clipboard, the watched `clip` key — and cannot clear
Windows'. So one row of the run feeds another through a channel outside the JVM that the harness
neither watches nor resets.

Both cells record `img.px=…>ef51ed10`, and that digest appears **nowhere else in the 424 rows**.
Reproducing `Clipboard.getTransferData` (`:157-173`) through `showSystemClipboard`'s
`TYPE_INT_RGB` path (`:126-133`) and the harness's own `stackDigest`, with the system clipboard
neither read nor written:

| candidate | digest |
| --- | --- |
| target, both `showsys` cells | `ef51ed10` |
| flat 16×16 black → RGB | `89f67314` |
| specimen **A**'s 16×16 crop → RGB | `3cbc0a77` |
| specimen **B**'s crop at display 60000..65535 → RGB | **`ef51ed10`** |

**Specimen A's cell holds specimen B's pixels.** The model reproduces B's committed reading bit for
bit, which is the control that makes A's `3cbc0a77` a reading rather than a guess — `measuring.md`'s
*make the model reproduce the existing reference before believing where it says the specimen will
be*. The crops cannot coincide honestly: both specimens are gradients
(`command_effects.js:1171-1199`), A's crop spans about 120 grey levels and B's about ten.

**The tier is `invariant` because of the contamination**, and `invariant` is the tier that means no
new measurement is needed and the evidence is already committed. Corrected, the row is
**specimen-dependent**. A correct PyFiji would fail this assertion — or pass it by hardcoding a
photograph of somebody's clipboard.

**Both existing audits were blind, and for the same reason.** `empty_cells.py`'s population is rows
with an *empty* cell and this cell is **full**; `noInstrument` names two classes by hand and
`Clipboard` is not one of them. **A populated cell is what an audit trusts**, which makes this the
sharpest instance of the fifteenth caution the reference has produced — one level past
[#148](https://github.com/aseeber/PyFiji/issues/148)'s, which was about a cell that was empty.

The correction is a **ratchet that is expected to go red**: `outside_jvm.py --check` asserts the
reference still records `invariant` and `ef51ed10`, so it fails the moment the re-drive lands and
the answer is to retire the correction, not to re-pin it.

## 6. The query ADR 0014 demanded, and the finding is that it disagrees both ways

:675 asked for *"a query beside it, not a re-read"*. `tools/outside_jvm.py` is that query, and it
reads **ij1** rather than the rows: four device doors and the network, each one named API, over 352
`.java` files. **93 candidate rows over 9 classes**, narrowed by a recorded per-arm ruling to
**16**, of which 2 are `excluded()`, leaving **14**.

| class | rows | door | crosses | what decides |
| --- | --- | --- | --- | --- |
| `URLOpener` | 38 | network | 0 | `:128` needs a URL with no image extension; the samples open images through `Opener` |
| `SimpleCommands` | 24 | desktop | 7 | `arg.startsWith("showdir")` at `:55`; the `exec` at `:249` is Linux-only |
| `LutLoader` | 14 | network | 0 | `:366` is guarded by `isURL`, false for all 14 |
| `Clipboard` | 6 | clipboard | **2** | `scopy` writes `:106`, `showsys` reads `:116`; the other four use ij1's own |
| `BrowserLauncher` | 5 | process | 5 | one method, `:95` |
| `Printer` | 2 | printer | 1 | `print(imp)` needs `!gd.wasOKed()` at `:63`; the crossing row is excluded |
| `ImageJ_Updater` | 2 | network | 1 | the empty argument only; the crossing row is excluded |
| `PluginInstaller` | 1 | network | 0 | THREW at the filename check before `:163` |
| `Fitter` | 1 | clipboard | 0 | `:291` is the window's Copy action, not the click arm |

**The useful result is not that the query agrees. It is that it disagrees in both directions.**

| | the query | the authored ruling |
| --- | --- | --- |
| `File ▸ New ▸ System Clipboard` | **has it** | never flagged |
| `Cache Sample Images ` | cannot see it | **has it** |

The second is not a defect in either. That row's door is a **write outside the working directory**,
and a filesystem destination is a runtime value: every writer in ij1 greps alike, and what differs
is where it points. So there is a **fifth door with no pattern**, and it is declared with a standing
instance rather than left looking covered. `--check` pins both disagreements, so a third goes red.

**A flag needs a query beside it, and the query needs the flag beside it.** That is the honest form
of :675's lesson and it is stronger than :675 had it.

## 7. What this ticket was carrying that its body never said

`empty-cells.tsv` names #156 in **39 discharges**, and only 12 of them are the rows this ticket's
body is about. The other 27 had accumulated onto it as the owner of every instrument widening
[#148](https://github.com/aseeber/PyFiji/issues/148) wanted:

| rows | the term asked for |
| --- | --- |
| 12 | the argument vector — this ticket's question |
| 6 | a non-ij1 window / focus / live-window census |
| 4 | overlay keys — `img.hide`, label state |
| 3 | the roi digest widened |
| 3 | an options-statics digest |
| 11 | ten one-off terms: printer statics, `getScaleToFit`, `getAnimate`, a menubar digest, `pluginsPrefs`, measurement options, the sample cache, macro-tool surfaces, a thread join, a `dlg=` re-drive |

Each of those wants a re-drive of its own rows, so they are launches and not readings. They are now
their own tickets. **The general shape is worth naming: a ticket number written into an asset as a
discharge is an assignment nobody reviewed, and an asset can hand a ticket ten times its body.**

## 8. Two of ADR 0014's own line citations were stale, and one in five places

Found while amending the record, and it is the same defect class this effort keeps
finding. `:180-183` — which :675 quotes as where `NO INSTRUMENT` is defined — is **blank**;
the definition is at `:117-123`. And `ADR 0014:135`, quoted as the evidence bar, is the
*periodic plumbing sweep*; the bar is at `:144-145`. That second citation had been copied
into `tools/command_survey.py`, `tests/test_simple_commands.py`,
`docs/wayfinder/the-ticket-unit.md`, ADR 0014:473 and **#156's own body** — five sites, one
wrong number, which is [#152](https://github.com/aseeber/PyFiji/issues/152)'s `Roi` finding
arriving in a self-citation.

One detail is worth keeping because it is a method rather than a fix: `:180-183` and
`:117-123` are **the same width**, so swapping them moved no line below. That mattered,
because the #156 addendum cites `:675` by number — and a correction that shifts the line it
is quoted by would be the defect it is fixing.

## 9. What this does not settle

* **Whether a `reaches` ruling is right.** 93 → 16 is authored, exactly as `empty_cells.py`'s
  `kind` is, and `--check` prints so on every run.
* **The sixth door's population.** A write outside the working directory has no pattern, so
  `Cache Sample Images ` is a standing instance and not a bound. Nothing here says how many more
  rows write somewhere nobody watches.
* ~~**`showsys`'s corrected cell.** `3cbc0a77` is a prediction from a validated model and is
  deliberately **not** written into the measured reference; the re-drive owns it.~~
  **[#185](https://github.com/aseeber/PyFiji/issues/185)'s re-take is that re-drive and it
  measured both digests** — on the row next door. They belong to `Edit ▸ Copy to System`,
  whose old cell was empty *because the clipboard already held what it was about to write*;
  `showsys` never had a cell of its own to correct, because it reads whatever is there.
  `tools/outside_jvm.LANDED`.
* ~~**`sysclip` is unexercised.** No committed row carries the key.~~ **Four do**, and
  [#178](https://github.com/aseeber/PyFiji/issues/178) found that the key had been on every
  snapshotting row of both halves the whole time, in `after_all`, where the joined table's
  union drops it because the union is *what a row moved* — so the one row that only **reads**
  the channel is the row that cannot show it. The `Unmeasured` raise this bullet describes as
  future behaviour is therefore live: `Neuron (5 channels)`, `Home`, `Copy to System` and
  `Start Animation [\]` all carry it. `tools/unreset_channel.py`,
  `docs/wayfinder/the-unreset-channel.md`.
* **The depth-one scan is unusable and that was measured too.** Following one helper hop takes the
  population from 93 to **155 of 424** rows, which is #150's *a mention is not a gate* in a third
  place. It is not what the tool uses.
