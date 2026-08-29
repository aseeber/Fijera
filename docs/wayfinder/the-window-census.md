# The window census

[#172](https://github.com/aseeber/PyFiji/issues/172): what the effect reference sees of a window
ij1 did not open. The term and the measurements that fix its shape live in
`tools/window_census.js`'s header, which owns them; `tools/window_census.py --check` holds the
committed tables to the ruling. This document is the part neither can hold — **what the ticket
asked for, what came back, and which of its premises the measurement moved.**

The tables are `docs/wayfinder/window-census.order.tsv` and `window-census.reset.tsv`, with an
env table each. Two arms, seven labels, two passes per label, driven in
`command-effects.tsv`'s own row order.

## 1. What the ticket asked for, and the four answers

| | #172 asked | answer |
| --- | --- | --- |
| the key's shape | `getWindows()` as class + title + `isVisible`, excluding `ij.*` | **corrected on both halves**: filter on `isShowing()`, exclude by registry membership |
| one key or two | a census and an ordering term | **one**. The ordering half is refused, and the refusal is in a column |
| can `reset()` close it | ? | **it can and it must not** |
| the six rows re-driven | six cells | **four cells in the reference's row order**, and the other two are a different kind |

The fifth bullet — `NewPlugin.java:88`'s registration, *"the residue three of these discharges
share"* — is settled in §6, and the answer is the opposite of the premise.

## 2. `getWindows()` never forgets, so `isVisible` as a field is the wrong term

`java.awt.Window.getWindows()` keeps a `dispose()`d top-level window in the array for the life of
the JVM. The two arms measure it against each other on the same walk:

| | array length at the end | of them showing |
| --- | --- | --- |
| `order`, which closes nothing | 8 | 5 |
| `reset`, which disposes before every pass | **22** | **2** |

Same seven labels, same two passes each. The `reset` arm's ten disposals *grew* the array by
fourteen while shrinking the showing set to two. So a census that carries `isVisible` as a field
records every disposal for the rest of the run: it is a monotonic accumulator, and as a column of
a 424-row reference it would differ from itself on every row for a reason that is not the row's.
`isShowing()` is what makes it a diff, and it drops Fiji's two startup frames (`Tasks`, `Console`)
and the Script Editor's `FindAndReplaceDialog` for free — all three exist from startup and none is
ever shown.

## 3. The registry is the exclusion, not the source, and that inversion is the term

`wins` and `nwin` are `WindowManager`'s `nonImageList` (`WindowManager.java:221-231`, filled at
`:294-301`). A window that never registers is invisible to them, and the Script Editor never
registers — which is the whole of why six rows read `OK` with an empty observable.

`ij.*` was the ticket's proposed exclusion and it is the wrong axis, because it is a *guess about
who wrote the class* standing in for a fact about what is already recorded. The right exclusion is
`WindowManager` membership: an image window is `titles`/`front`/`nimg`, a registered non-image
window is `wins`/`nwin`, and what is left is the ticket's own sentence — a window ij1 did not open.

Used that way the registry cannot hide anything, because **failing to register is what puts a
window in view**. Over 30 committed rows across both arms, `wins` reads `none` before and after
every single pass while the census moves fourteen times.

Two more filters, each a measurement rather than a preference. **A list, not a set**: two
`Control Panel...` invocations leave two showing `javax.swing.JFrame[Control Panel]` frames
(`ControlPanel.java:715` builds a new `JFrame` per call, shown at `:738`), and a set reports one
and calls the second invocation inert. **Not a `java.awt.Dialog`**: `dlg` already owns dialogs and
owns them race-free, because the dismisser records what it cancels, whereas a census sampled 60 ms
after the command returns would catch the same dialog mid-cancel — which is `empty-cells.tsv`'s own
`sampling race` sub, reintroduced on purpose.

## 4. Four cells, not six, and the row order is why

Driven in `command-effects.tsv`'s own order — `Text Window` at 4, `Startup Macros...` at 376,
`Control Panel...` at 387, `Macro` at 400, `Macro Tool` at 401, `Show All` at 410,
`Main Window [enter]` at 411:

| order | row | pass 1 | pass 2 |
| --- | --- | --- | --- |
| 4 | `Text Window` | `none` → `DefaultLegacyEditor$1[New_.ijm]` | `-` |
| 376 | `Startup Macros...` | `[New_.ijm]` → `[StartupMacros.fiji.ijm]` | `-` |
| 387 | `Control Panel...` | `+ JFrame[Control Panel]` | `+ JFrame[Control Panel]` |
| 400 | `Macro` | `[StartupMacros.fiji.ijm]` → `[New_.ijm]` | `-` |
| 401 | `Macro Tool` | `-` | `-` |
| 410 | `Show All` | `-` | `-` |
| 411 | `Main Window [enter]` | `-` | `-` |

Three things this says that the ticket's table of six does not.

**Three of the four cells are readings of the walk as much as of the click.** All four editor rows
share one Script Editor, and the reset cannot close it, so `Startup Macros...`' before-value is row
4's residue and `Macro`'s is row 376's. The cell is honest — the window's title really did change,
and a user clicking the row really would see that — but it is not the row's own effect in
isolation, which is what an `invariant` tier is normally read as saying.

**`Macro Tool` gets no cell at all**, because `Macro` ran one row earlier and left the selected tab
titled `New_.ijm`, which is what this row's tab is titled too. From a clean precondition it reads
`[*New_.ijm]` — the Script Editor's modified-buffer star, earned by the 615-byte
`macros/Circle_Tool.txt` template that `Text Window` and `Macro` do not load. So the discrimination
exists and it is **one character wide**. That is why the row's `kind` moved from `instrument gap`
to `run-order artefact`: with the gap closed the cell is still empty, and the cause that survives
is the shared window.

**`Control Panel...` is the only one of the six that is not first-invocation-only**, because
`ControlPanel` is nobody's singleton. It is also the row that forces the census to be a list.

## 5. The reset can close a Script Editor it did not open, and it must not

The `reset` arm disposes every showing unregistered window before every pass. Ten disposals, **none
stalled**, no dialog raised, and the census returns to `none` every time — so the mechanical answer
to the ticket's third bullet — *"whether `reset()` can close a Script Editor it did not open"* — is
yes, and `closeEverything` could be extended to reach these windows even though
`getAllNonImageWindows()` never lists them.

It must not be, and one row says why:

| `Startup Macros...` | the census reads |
| --- | --- |
| editor alive (`order` arm) | `DefaultLegacyEditor$1[StartupMacros.fiji.ijm]` |
| editor disposed first (`reset` arm) | `DefaultLegacyEditor$1[*New_.ijm]` |

`Commands.openStartupMacros` is `IJ.open` on that file (`Commands.java:149-167`). With the editor
alive, the click opens the file and the census says so. With the editor disposed, the same click
leaves a *dirty untitled* buffer. **The dispose does not merely change the row's observable, it
changes what the row does** — Fiji's editor is a singleton whose tab model outlives the frame it
was showing in. A reset that did this would put the row before's residue into the row after's cell,
which is the class of defect [#163](https://github.com/aseeber/PyFiji/issues/163) and
[#185](https://github.com/aseeber/PyFiji/issues/185) were spent removing.

So the four editor rows keep their run-order dependence, and it is recorded rather than reset away.

## 6. The ordering key, refused, and the refusal is a column

`Window ▸ Main Window [enter]`'s whole effect is `ij.toFront()` (`WindowOrganizer.java:165-169`),
and #172 asked for a second term to see it: `KeyboardFocusManager.getActiveWindow()`'s class and
title, or the order of `getWindows()`. **Neither sees it.**

With the specimen genuinely active and the main window genuinely behind it, `Main Window [enter]`
and `Show All` were each driven twice, in both arms, and every one of these read identically before
and after every pass: `getActiveWindow()`, `getFocusedWindow()`, per-window `isVisible`,
`isShowing`, `isActive`, `isFocused`, the array's length, and the array's **order**. The
`focus_before` and `focus_after` columns carry it, so the refusal is falsifiable from the committed
tables rather than from a session's log — and `window_census.py --check` fails if either row ever
moves one.

The array's order is **creation order, not z-order**: over 22 windows in one launch no index ever
permuted and every new window appended at the end. So `Window.toFront()` is a request to the native
window manager and the JVM has no accessor that reports the answer. That puts `Main Window [enter]`
in `empty-cells.tsv`'s `outside the JVM` sub, beside `BrowserLauncher`'s five rows and
`SimpleCommands`' seven — a reclassification from `unwatched channel`, which had promised a term
that does not exist. The discharge's claim that *"that single term also gives `Window ▸ Show All`,
`Cascade` and `Tile` cells they currently lack"* is refuted for `Show All` in a row of the same
table.

## 7. `NewPlugin.java:88` never runs, and nine of nine rows follow from one rewritten body

Three discharges shared a residue: `NewPlugin.java:88` constructs an ij1 `Editor` whose
`Editor.java:133-135` is `WindowManager.addWindow(this)` in the **constructor**, so the
registration `wins` watches happens before `:100` hands over to the call ij1-patcher replaces —
and yet `wins` does not move. The reading on offer was that a before/after snapshot is blind to a
registration the row then undoes.

It is not blind. A daemon sampling both registries every 2 ms for the length of every call, in both
arms, saw `wins` non-empty on **no row** — the `wins_seen` column, `-` in all 30 rows. Over roughly
two hundred samples per call the ij1 `Editor` is never registered, so it is never constructed.

The mechanism is in the patcher's own bytecode. `net/imagej/patcher/LegacyExtensions.class` carries,
as a string literal beside `ij.plugin.NewPlugin` and `public void createMacro(java.lang.String
name)`, the whole replacement body of that method:

```java
if ($1.endsWith(".txt")) {  $1 = $1.substring(0, $1.length() - 3) + "ijm";}
if ($1.endsWith(".ijm") && ij.IJ._hooks.createInEditor($1, $2)) return;
int options = (monospaced ? Editor.MONOSPACED : 0) | (menuBar ? Editor.MENU_BAR : 0);
new ij.plugin.frame.Editor(rows, columns, 0, options).create($1, $2);
```

The `.ijm` arm **returns before `new Editor(...)`**. So `:88` is not a line that runs and whose
effect is hidden; it is a line the patched class does not have.

And the same three lines explain all nine `ij.plugin.NewPlugin` rows of the committed reference
without a new measurement, which is map #140's [#164](https://github.com/aseeber/PyFiji/issues/164)
predicate — when a reading and a launch answer the same question, join them and refuse on
disagreement:

| arg | ij1's name (`NewPlugin.java:27-63`) | after the `.txt` rewrite | committed `wins` |
| --- | --- | --- | --- |
| `text` | `Untitled.txt` | `Untitled.ijm` | does not move |
| `macro` | `Macro.ijm` | `Macro.ijm` | does not move |
| `macro-tool` | `Circle_Tool.txt` | `Circle_Tool.ijm` | does not move |
| `javascript` | `Script.js` | `Script.js` | `Script.js` |
| `plugin` | `My_Plugin.src` | `My_Plugin.src` | `My_Plugin.java` |
| `filter` | `Filter_Plugin.src` | `Filter_Plugin.src` | `Filter_Plugin.java` |
| `frame` | `Plugin_Frame.src` | `Plugin_Frame.src` | `Plugin_Frame.java` |
| `plugin-tool` | `Prototype_Tool.src` | `Prototype_Tool.src` | `Prototype_Tool.java` |
| `text+dialog` | the dialog's default | `Untitled` | `Untitled` |

Nine of nine: the three whose name ends `.ijm` after the rewrite lose their window to Fiji's Script
Editor and register nothing; the six that do not, register normally. `window_census.py --check`
holds that join, and `text+dialog` is excluded from the derivation because its name comes from a
dialog rather than from a source constant — deriving its input from the committed cell would be a
check reading its own answer.

## 8. Why the term is not a 43rd key of `command_effects.js`, and what that costs

The ticket asked for *"a 42nd key"*. `KEYS` is already **42** — `sysclip` was the forty-second, and
[#156](https://github.com/aseeber/PyFiji/issues/156) added it in the same ticket that wrote these
discharges, so the figure was stale the day it was typed. The term would be the 43rd.

It is not one today, and the reason is mechanical rather than a matter of taste. `KEYS` is not only
a list of what to read: it is the **anchor** `command_effects_join.py`'s `_decompose` parses every
committed `after_all` cell with, key by key, marker by marker. A 43rd entry makes `--check` refuse
on all 424 rows of the committed halves, and that strictness is what #163's ambiguity refusal
bought. `cell_reproducibility.py`'s census digests `command-effects.a.tsv`'s `outcome + obs` per
label, so re-taking the halves changes the fingerprint of every row the key moves — and its
`run_one_digest` column records a **first run** that is not committed, so it cannot be re-derived
from one new launch. `command_survey.py`'s `OBSERVABLE_KEYS` is a third copy, ratcheted at 42 by
`tests/test_bat_cochlea_volume.py`.

So the key costs **three launches** — specimen a, specimen a again, specimen b — and
[#202](https://github.com/aseeber/PyFiji/issues/202) owns it. The term was wired into the harness
and driven over 16 rows first, to prove it works there rather than only in its own instrument:
`Text Window`, `Startup Macros...` and `Control Panel...` each gained a cell in the reference's own
`obs` encoding, **both controls read `unreg=none`** — so the harness's own footprint leaves no
unregistered window — and the five ordinary image rows driven beside them (`Invert`, `Select All`,
`Duplicate...`, `Multiply...`, `Gaussian Blur...`) moved it on none, which is the cost check that
matters: the key adds no redundant term to a row that opens or closes an image. Then it was
reverted, because a committed measurement taken with a patch that no longer exists is not
reproducible, and `tools/window_census.js` is where the term lives until #202 moves it.

**What that leaves unmeasured, said out loud:** how many of the 424 rows the term reaches. The
sixteen driven say three of sixteen, and the class census says the nine `NewPlugin` rows, the ten
`Commands` rows and the one `ControlPanel` row are where to look — but the population is a figure
only the re-take can produce, and #202 names it as a deliverable rather than guessing it here.

## 9. And two damaged em dashes, because this is where they were

Sweeping every tracked file for the double-encoded shape `docs/agents/issue-tracker.md` names — a
UTF-8 sequence decoded as windows-1252 and re-encoded — found **4 sites over 2 files**, one shape,
and the two files are a generator and its output: `tools/empty_cells.py`'s `Cache Sample Images `
ruling and the two rows `--write` copies into `empty-cells.tsv`. Repaired through a counted
substitution table with the ASCII skeleton and the non-ASCII run count asserted either side, as
that document prescribes, and the whole tree is clean again.

It is worth one line in the tracker doc, and it has one now: **a write-once artifact cannot acquire
this defect, and it can inherit it.** `empty-cells.tsv` is written once from `--write` and never
read back, which is exactly the property that was supposed to make it safe; the damage was in the
Python that authors it.
