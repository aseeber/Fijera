# Two empty cells, and why one of them emptied eighty-four others — #177

**[Two empty cells whose term already works, found in the instrument's own earlier
runs](https://github.com/aseeber/PyFiji/issues/177).** Two rows of
`docs/wayfinder/command-effects.tsv` record nothing while the term that would hold their effect
works demonstrably elsewhere in the same run. The two answers turn out to be different, and only
one of them is about the two rows.

```
python tools/settle_and_sweep.py --check
  ok    the sweep thread parks in Window.doDispose, the fix returns the sighting without losing one,
        and the two cells are a sampling race and 84 unattended rows -- not the two causes #148 named
```

`tools/settle_and_sweep.py`, `docs/wayfinder/settle-and-sweep.tsv`,
`docs/wayfinder/settle-and-sweep-env.tsv`, `tools/command_effects.js` under
`PYFIJI_CEF_SWEEPCHECK=1`.

## 1. `Edit ▸ Options ▸ Fonts...` — a sampling race, and 60 ms was short by a factor of five

`SimpleCommands.showFonts` (`:64-69`) is three statements: build a `Runnable`, `new Thread(...)`,
`start()`. So the command returns in **0–3 ms** and the row's whole effect happens afterwards, on a
thread the harness never joins — and one that is not named `Run$_*`, so `Macro.getOptions()` is null
on it and `Text.java:49`'s `newNonBlockingDialog` really puts a window up, after enumerating every
system font family (`:50`).

Measured, six drives over two runs: the window arrives **179–298 ms** after the command returns.
The settle was `drainEdt(); sleep(60); drainEdt()`. So the cell was a coin flip, and the flips are
in the record: of six full-walk readings of this reference on this box, **two** caught the dialog
(`build/cef185`'s b-half and `build/wc176b`'s a-half) and **four** recorded `-`.

**The cell is the `dlg=` term and not the `wins=` one, which is where #148's prescription was
wrong.** That ruling asked for `wins=Results>Results|Fonts`, read off
`build/cef/run2-prefsdrift.tsv`. That reading is real and it is an artefact of the design
[#185](https://github.com/aseeber/PyFiji/issues/185) replaced: in a single JVM driving pass a then
pass b, the window pass **a** started is still up when pass **b** snapshots, and `ij.plugin.Text`'s
static `gd` then sends pass b down `gd.toFront()` instead of the constructor. One specimen per
launch drives the row once, the static is null by construction, and the dismisser cancels the
dialog before any snapshot can see it — so what survives into the cell is the *sighting*, exactly
as it is for the seven other tool-window rows (`Brightness/Contrast...`, `Window/Level...`,
`Color Balance...`, `Threshold...`, `Channels Tool...`, `Color Picker...`, `Insert...`).

Two clauses of that discharge are therefore retired rather than met: nulling `Text.gd` is
unnecessary under two launches, and the `wins` term is a **coin flip in its own right** — 2 of 6
drives, both of them a second or third invocation in one JVM, which two launches never produce.
The prediction for a re-take is `dlg=NonBlockingGenericDialog[Fonts]`, possibly beside a `wins`
term, because the dismisser destroys the window while ij1's registry can keep the title.

## 2. `Help ▸ About Plugins ▸ About This Submenu...` — the dismisser had stopped 81 rows earlier

This row's arm is one `IJ.showMessage`, which builds a modal `MessageDialog` and blocks in its
`show()` until something answers it (`IJ.java:804-818`, `MessageDialog.java:48`). Nothing answers
it, because **the dismisser is not running any more.**

`Window.dispose()` off the EDT is an `EventQueue.invokeAndWait` (`Window.doDispose`,
`Window.java:1210`). The sweep's no-button branch called it on the sweep thread, and on the walk's
one Swing `JFileChooser` — `Process ▸ Batch ▸ Measure...`, corpus row **340** — that wait does not
come back. Asked the JVM where the thread went:

```
state=WAITING   java.lang.Object.wait(Native Method)
              < java.awt.EventQueue.invokeAndWait(EventQueue.java:1343)
              < java.awt.Window.doDispose(Window.java:1210)
              < java.awt.Dialog.doDispose(Dialog.java:1198)
              < java.awt.Window.dispose(Window.java:1147)
```

It is still there at the end of the launch. **So the last 84 rows of every launch ran with nothing
answering a dialog**, and the record agrees exactly: in **all five** full-walk readings of this
reference the last row that carries a `dlg=` term is row 340 itself — `Measure...`,
`dlg=JDialog[Choose a Folder]`, the sighting that killed the sweep.

That one fact explains a spread of readings that had been three separate puzzles:

| row | corpus | what the reference records |
| --- | --- | --- |
| `Select Next Lane` | 359 | `TIMED OUT` at 305 s on both specimens |
| `Plot Lanes` | 360 | `OK` at **73,044** and **99,577** ms |
| `Refresh Menus` | 422 | `OK` at 8,023 ms and 152,705 ms, `dlg=-`; a third run timed out |
| `About This Submenu...` | 423 | `OK` at 2,164 and 1,320 ms, `dlg=-` |

None of those is a slow command. Each is a modal box released by accident, at whatever moment
something else happened to dispose it — which is why the same row reads 8 s, 152 s and never in
three runs of one design.

**It is the sweep and not the row, and the table says so rather than arguing it.** The verbatim arm
drives a *second* box after the chooser — `Image ▸ Stacks ▸ Tools ▸ Insert...`, which every
committed half answers at row 198 — and it times out too. A ruling that named this row's own code
would have to explain that one as well.

**And it is not the mechanism [#187](https://github.com/aseeber/PyFiji/issues/187) proposed.** That
ticket's reading is a dialog whose peer is never realised, so `isShowing()` stays false and the
dismisser's predicate misses it. Measured, the box *is* showing: the settle samples a state triple
of *non-image windows / showing `java.awt.Dialog`s / sightings*, and the unattended rows read
**`0/1/0`** — one modal box on screen, nothing that has seen it. #187's remaining questions are
real; its hypothesis is not the cause here.

## 3. The settle rule, stated once for the whole harness

> **After a command, wait until the three things that can still move have stopped moving — the
> non-image window *count*, the number of showing `java.awt.Dialog`s, and the dismisser's sighting
> count — for `SETTLE_STABLE` consecutive samples at `SETTLE_INTERVAL_MS`, bounded by
> `SETTLE_DEADLINE_MS`, draining the EDT on every sample.**

Three choices in that sentence are the measurement rather than taste:

* **A count, never a title.** `Monitor Memory...` updates its window's title forever; a rule that
  sampled titles would burn its whole ceiling on that row and call the run non-quiet.
* **The sighting count is a term.** On this harness a window that appears is usually *destroyed by
  the dismisser* before any snapshot could see it, so the window count goes up and back down and
  reads as quiet. The sighting count only ever rises, so a dialog that came and went is visible to
  the rule that has to wait for it.
* **Bounded.** A row that never quiets costs 3 s, not the launch. 0 of the 20 driven rows reached
  the ceiling.

Priced, because it runs on all 424 rows: a row that spawns nothing settles in **139–144 ms over 4
samples** against 60 ms before — about **+33 s per launch**. `Fonts...` settles in 199–262 ms over
5–6 samples and catches its window every time.

## 4. What the fix does not lose, and what it changes

`hideDialog` now posts `setVisible(false)`/`dispose()` to the EDT, which is what `click` already
did and for the same reason. The **defect is kept**, reachable from the sweep-check mode alone,
because a fix whose before-state cannot be re-run is a fix nobody can re-measure.

* **It does not lose a dialog it used to catch.** `Insert...` and `Brightness/Contrast...` are
  driven under the fix in the same launch and both record theirs. That pair is the assertion, not
  the hope: the dismisser is load-bearing for 424 rows.
* **It changes at least one cell beyond the two.** Under the fix the `ContrastAdjuster` window is
  still registered when the snapshot is taken (`wins=none>B&C`), where the old path had destroyed
  it on the sweep thread first. So this is a change to the instrument, and a re-take is a re-take
  of everything.
* **`Refresh Menus` records `dlg=MessageDialog[Message]` at 379 ms** — which joins
  [#175](https://github.com/aseeber/PyFiji/issues/175)'s four launches of `tools/menu_census.js`
  (373–548 ms, a box titled `Message`) to this census for the first time, and answers the first of
  the two candidates that ticket's comment on #187 left open.

## 5. What this does not settle

* **The re-take.** The committed halves were all taken with the defect live, so
  `command_effects.js` is now **ahead of its table** — the shape
  [#163](https://github.com/aseeber/PyFiji/issues/163) used when it ruled a cause and left the
  re-take to #185. Two launches, and the diff has to be read against the churn a re-take has
  anyway: `cell_reproducibility.py` counts 18 rows whose cell does not reproduce at all, and
  #176's third reading of #185's design found 17 rows differing from the committed half with 10
  already in that census. Twenty tools and eighteen test modules read this table.
* **The four `GelAnalyzer` rows.** All four are ruled `instrument gap / sampling race` in
  `empty-cells.tsv`, on cells taken 19 rows downstream of the park. The sweep check drives them
  with **no image open**, so they refuse in 0–55 ms without reaching the arm that shows their box:
  that is reported, not ruled.
* **Twenty-six of the seventy-nine `empty-cells.tsv` rulings** were authored over a cell taken
  after the park. `python tools/settle_and_sweep.py --downstream` lists them. Nothing here says
  they are wrong; what it says is that a third of that table's evidence has a common, named,
  now-fixed defect behind it.
* **Why the `invokeAndWait` never returns.** The frame is measured and the rule follows from it —
  a sweep thread may not hand itself to the EDT it exists to unblock. Which queue the invocation
  event is waiting on is not read here, and naming a candidate in a document is how a candidate
  becomes a finding.
* ~~**The other four sweeps.** … None of their committed tables can have hit this: a box with an
  `OK` button takes the click branch, and every dialog those four recorded has one.~~ **Both halves
  of that sentence were false and [#210](https://github.com/aseeber/PyFiji/issues/210) measured
  them so; §6 replaces it.** The four are fixed and `settle_and_sweep.SIBLING_SWEEPS` is **0**.

## 6. The four other sweeps, and an argument that was true of nothing — #210

The bullet above is struck rather than deleted, because what it got wrong is more useful than what
it would have got right.

```
python tools/settle_and_sweep.py --siblings
  the four siblings: 142 committed rows over 14 tables, 8 sightings, 0 rows after a last sighting
  findButton, normalised: 1 spelling(s) over 5 sweeps (4 before #210); ij1's OK button is '  OK  '
```

**Three of the four had recorded no dialog at all** — `image_census.js`, `options_census.js` and
`window_census.js`, 114 rows over ten committed tables, not one `dlg` cell. *Every dialog those
four recorded has an OK button* was a claim about a set with four members, and the claim's own
scope was where the mistake lived. That is [#170](https://github.com/aseeber/PyFiji/issues/170)'s
shape once more: an absence had licensed somebody to stop looking.

**And the fourth's eight sightings all went down the no-button branch.** ij1's OK button is
`"  OK  "` — four spaces, and `settle_and_sweep.ok_label()` reads them out of
`docs/wayfinder/stackwin-widgets.tsv`, where `stackwindow_reference.js:529` wrote
`"<" + comp.getLabel() + ">"` for two different dialogs. `menu_census.js` compared
`String(getLabel()).toLowerCase()` to `"ok"` **untrimmed**, so it could not match. A
`MessageDialog` is a box whose only answer *is* OK. So `findButton` returned null eight times of
eight, on `Help ▸ Refresh Menus` in all four menu-census tables, and the sweep disposed on its own
thread every time.

It returned every time too — the rows read `OK` at 348–548 ms, where a park would have left them
unanswered — and that is a measurement about eight boxes rather than a property of the branch. Why
`Dialog.doDispose` comes back for an AWT `MessageDialog` and does not for the walk's Swing
`JFileChooser` is the question §5 already declines to answer from a document.

### What actually makes their evidence sound

A property of the instruments, not of the dialogs they happened to meet:

> **Each of them records a dialog's descriptor *before* it dismisses it.** So a sweep that parks
> leaves its fingerprint in the very cell it parks on — and a committed table with no sighting is a
> table whose sweep entered neither dispose branch.

`settle_and_sweep.findings()`' `record-first` clause asserts that order over all five sources,
because every argument here is of the form *the table would have said so*. On top of it,
`sibling_sightings()` derives the number this ticket exists to put beside the absence: **0 rows of
any committed table follow that table's last sighting**, against 84 for the reference. The four
sighted tables each have their last sighting in their last row; the ten silent tables have theirs
for the stronger reason.

### The derivation was pointed at the old tree before it was trusted

`sibling_sweeps()` no longer reads `sweepDialogs`' own body; it walks the sweep's closure one hop
and matches `EventQueue.invokeLater(function () {…})` blocks by brace depth. **When a pin's
derivation changes under it, the pin stops being evidence about the same question** — so the new
one was run over `HEAD:tools/*.js`, before the fix, and reads `(live, edt, flagged) = (2, 0, 0)`
for each of the four (the `FileDialog` branch and the no-button one) against `(0, 1, 1)` for the
harness, whose kept defect sits behind `var HIDE_ON_SWEEP_THREAD = false`. That is #177's
`SIBLING_SWEEPS = 4`, reproduced. The same pass reads **4 distinct spellings of `findButton`** over
the five sweeps, which is where the figure below comes from.

### Two things a document could not have found

* **Five copies of one recipe had drifted into four spellings of `findButton`** — the harness
  trimmed and reached a `javax.swing.JButton`; `options_census.js` trimmed and reached only a
  `java.awt.Button`; `menu_census.js` did neither; `image_census.js` and `window_census.js` read
  `getLabel`/`getText` off any component at all and did not trim. #210's ruling on sharing is the
  repo's existing one — **copy with a citation, because five Nashorn scripts have no import
  mechanism and `docs/agents/measuring.md`'s recipe is the shared thing** — with the part that was
  missing added: `button_matchers()` normalises all five and fails when any of them drifts again.
* **`recorded-defaults.tsv` is not understated by `recordPass`'s missing settle.** That was the
  ticket's one place where a fix would owe a re-drive. `recordPass` assigns `out.dlg` once and
  nothing in the file ever reads it, and `RD_HEADER` has no `dlg` column for it to reach. The six
  rows of that table which do carry a `dlg=` term carry it in `obs_a`/`obs_b` — the *drive* pass,
  through `measure()`, which settles first. The record pass's sighting was never under-sampled
  evidence. It was never written down.

**No classified cell in the fourteen committed tables can move under either fix, and no re-take is
owed.** Three of the four met no dialog, so neither branch ever ran in them; the fourth's `dlg` cell
is written *before* the dismissal on either path, and `IJ.showMessage` returns void, so the row has
no answer to carry back. The one column the two paths could differ in is `ms`, which is run-variant
in any re-take anyway. `MessageDialog.actionPerformed`'s own body is not read here — the evidence is
`imagej1-ui-inventory.md:1167` and the eight rows that returned `OK` under the *dispose* path, which
is the riskier of the two.

`menu_census.js`'s `describe` is deliberately left alone for a different reason: it reports a title
where the harness reports `class[title]`, and bringing it into line would turn `[Message]` into
`MessageDialog[Message]` in eight committed cells. The class comes from the join instead —
`settle-and-sweep.tsv`'s fixed arm records `MessageDialog[Message]` for the same row.
