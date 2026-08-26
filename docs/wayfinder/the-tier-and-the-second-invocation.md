# The tier and the second invocation: nine tiers that were not about the specimens, and what the re-take did to them

Findings from two tickets on map [#140](https://github.com/aseeber/PyFiji/issues/140), because they
are one investigation: [Four rows are tiered specimen-dependent by run order, not by the
specimens](https://github.com/aseeber/PyFiji/issues/163) found the population offline and ruled the
fix structural; [The reference's pass b is a second invocation, so re-take it one specimen per
launch](https://github.com/aseeber/PyFiji/issues/185) took the two launches and is §11 onward. One
document rather than two, because the second half is unreadable without the first and the first is
half-answered without the second.

Read `tools/run_order_tiers.py`, `tools/command_effects_join.py` and their tests; this is the part
that belongs in none of them. Figures are those tools' output at #185's commit — run
`python tools/run_order_tiers.py` for the live ones, or read them off
`command_survey.py --pane tier`, which is where they print beside the tier they are about.

**#163 took no launch at all**, which was the first thing worth saying about it: the whole
population was found in the committed reference. **#185 took four**, two of which it lost to a stall
§12 explains, and the diff between the two references is its deliverable rather than a side effect.

## 1. What the ticket asked, and the premise that did not survive being measured

#163 asked which of **four** rows are tiered `specimen-dependent` by run order rather than by the
specimens, and said the fix "is not local" — that re-tiering needs `reset()` to restore a plugin's
own statics, which nothing bounded can do.

Both halves moved:

| | the ticket | measured |
| --- | --- | --- |
| rows whose tier is not about the specimens | 4 | **9**, plus 1 whose tier stands over a contaminated cell |
| the fix | change `reset()` to know plugins' statics | **one missing branch**, which needs to know nothing |
| how to find them | re-drive in Fiji | offline, from the committed table |

**The four were the size of [#155](https://github.com/aseeber/PyFiji/issues/155)'s re-drive plan,
not a property of the reference.** That plan was 92 rows of 424, and every one of the five this
ticket adds — `Threshold...`, `Channels Tool...`, `Color Picker...`, `New Hyperstack...`,
`Measure...` — sits outside it, as does `Make Composite`. That is the honest answer to #163's own
fourth criterion: the population was never ten, and the reason the number was four is a scope and
not a finding.

## 2. The 2×2, and why the control cannot supply the tier

The two axes are the specimen and the invocation count. Three of the four cells exist:

| | first invocation | second invocation |
| --- | --- | --- |
| specimen a | `after_a` | `again_after` (#155, four rows) |
| specimen b | **never measured** | `after_b` |

`after_a` against `after_b` — the comparison the tier is computed from — moves along **both** axes.
That is the confound, and #155 found it. But `again_after` against `after_b` does not fix it: it
holds the invocation count still at *second*, and a second invocation is a state a click on a fresh
Fiji never has. The cell a tier needs is **(specimen b, first invocation)** and no launch has taken
it.

> **A control that isolates a cause does not hand you the corrected reading.**

So this ticket reports that a tier is **not licensed by the specimens** and never that the corrected
tier is `invariant`. Where both passes moved something, `would_agree` does the arithmetic — strike the
first-invocation terms, see whether the cells agree — and says out loud that it is arithmetic on
contaminated cells. For most of the census not even that is available: where one pass moved nothing
at all, there is no cell to strike a term from, and `would_agree` is `None`.

**One row is the exception, and its measurement was already committed.** `New Hyperstack...` is
`specimen-dependent` in `command-effects.tsv` and `invariant` in `recorded-defaults.tsv` — the same
row, two launches, two tiers, and the specimens never changed. #155 recorded its `wins=` term as a
control miss and did not notice the tier had moved with it. **The one measured correction this
ticket has was sitting unread in an asset the ticket's own instrument produced.**

## 3. The precondition, harvested from the table, and the harvest is its own oracle

Telling a first-invocation term from a real effect needs the precondition's value for each field per
specimen, and the reference carries no such column. It carries two independent witnesses of it in
every row:

* a pass whose `obs` is `-` moved nothing, so **every** after-value it reports is the precondition's;
* for a field a pass did move, `obs`'s `field=before>after` gives the before-side.

Every field is read tens of times over the 424 rows, and `precondition()` **raises** when two
readings disagree — so the harvest is an assertion, not a convenience. `img.px` alone is read 159
times for specimen a. It fired twice while being written and both were real:

* **`img.fi` disagreed because `<tmp>` contains a `>`.** Splitting `field=before>after` on the first
  `>` truncated the value to `<tmp`. The four redaction tokens are guarded across the split, and the
  test asserts it on the field that found it. A reference that redacts paths with angle brackets and
  separates a diff with an angle bracket has one hazard, not two.
* **`prefs` disagreed because the two columns speak two vocabularies.** `obs` carries the digest
  pair and `afterSide` carries the *delta* (`command_effects.js:1156-1157`). Its after-space
  precondition is `-`, spelled rather than harvested.

## 4. The union rescues one false difference and re-admits another

`command_effects.js`'s header is explicit that a **before**-value belongs to the precondition and not
to the effect (`:105`), and `afterSide` compares the after-value of every field *either* pass touched
so that "did not move" and "moved to the value it already held" stop reading as a difference
(`:1142-1147`). Both are right.

A field nonetheless enters that union because **some** pass moved it, and its value is then read on a
pass that did not. On the three `ContrastAdjuster` rows pass a clears the threshold and pass b does
nothing at all, so the union holds `img.thr` and the two after-values are `51-199` against
`61259-62009` — each specimen's own precondition, on a field neither of the compared passes wrote.

> **A machine built to remove one false difference can re-admit it from a third place.** The union is
> contributed by a pass that is not one of the two being read.

That is why this is not a one-line check. The test is on the **pass**, not on the field: a pass whose
whole observable is `-` moved nothing, so nothing it disagrees about is evidence. Where both passes
moved something, every differing term that is not a first-invocation one is a real effect difference
and the tier stands.

And the harvest is what makes that legible rather than argued: `precondition_terms` names, per row,
the differing fields whose value on the inert pass *is* that specimen's precondition — so the report
says of `Brightness/Contrast...` that `undo` and `img.thr` differ only because the inert pass reports
what it was handed. Without it the harvest would be an assertion about the table and nothing else,
which is how it started: #163's mutation pass caught it, because deleting the one line that spells
`prefs`'s vocabulary into the harvest moved no number.

## 5. The direction is the whole discrimination

`wins`, `prefs` and `dlg` name a window, a preference key and a dialog. None can hold a pixel, a
dimension or a range, so a disagreement in one of them is not about the specimens by construction.
**That alone is not enough**, and `Salt and Pepper` is why: its two passes disagree on `wins` because
pass **b** opened the Log window with *"requires an image of type 8-bit grayscale"*, which the 16-bit
specimen earned. That is the tier working exactly as ADR 0014 intends.

Pass a is the first invocation, so a window, key or dialog present on the **a** side and absent on the
b side is a thing the first invocation created and the second found already there. One on the b side
cannot be that, whatever it is. `a_side_extra` is that test, and it is worth exactly **four rows**:
`Combine...`, `Salt and Pepper`, `Swap Quadrants` (all three of which gain `wins=Results|Log` on pass
b, where the 16-bit specimen earned an error) and `Capture Delayed...`. A direction-blind screen
flags those four and this one does not.

It is also the only test in the module that is not symmetric, and that is a property of the
*harness*, not of the tier: if the reference drove b then a, the direction would invert with it.
`STRUCTURAL`'s membership test lives inside `a_side_extra` for the same reason — it was duplicated in
the caller, and #163's mutation pass showed the duplication made the set inert.

## 6. The mechanism, read in ij1's own source, and it is not what was priced

`closeEverything` tests `w instanceof PlugInFrame` (`tools/command_effects.js:1311`). Every one of
these classes extends **`PlugInDialog extends java.awt.Dialog`**
(`ij/plugin/frame/PlugInDialog.java:9`), so they fall to the `else` branch and are `dispose()`d.
`dispose()` does not fire `windowClosing`, `PlugInDialog.windowClosed` is empty (`:56`), and
`windowClosing` is the only caller of `close()` (`:32-38`) — which is the only writer of
`instance = null` (`ContrastAdjuster.java:1160-1162`, `Channels.java:303-305`). So the singleton
static survives the precondition, and the next invocation takes `instance.toFront(); return;`
(`ContrastAdjuster.java:83-84`, `Channels.java:54-56`) and moves nothing.

> **"The precondition cannot know every plugin's internals" was a description of a bug, not of a
> limit.** Calling the class's own `close()` clears the static, so nothing has to know which statics
> exist — one branch, for every `PlugInDialog` there will ever be.

Two things the table shows that only the source explains, and both were already in the committed
cells:

* **`Brightness/Contrast...`, `Window/Level...` and `Color Balance...` are three modes of one
  singleton.** Each opens on its own pass a only because the
  `!instance.getTitle().equals(getTitle())` arm closes the stale one first (`:78-82`) — which is also
  why the second pass of each returns instead: same row, same title.
* **`Channels` reappears across rows** because ij1 itself nulls `instance`, closes and reconstructs
  the dialog when the channel count changes (`Channels.java:132-143`). That is why
  `Channels Tool...`, `Make Composite` and `New Hyperstack...` each record it opening.

**`Point Tool...` is the other mechanism and it has no bounded fix.** `restorePrefs` removes every key
the startup snapshot lacks and rewrites the ones it has (`:765-779`), so the preference *map* is
restored — but ij1's static copies of those values are not, which `command-effects-env.tsv` already
said out loud. The row writes `.point.size` and `.point.type` on its first invocation and on its
second finds its own statics already holding what the dialog would set. There is no general way to
reset every plugin's cached copy of a preference.

**And `Measure...` is neither.** Both passes threw the same `Macro canceled` and only pass a's
`JDialog[Choose a Folder]` was caught by the dismisser's 120 ms sweep (`:696-701`). Not about the
specimens, not about run order. `CAUSES` names all three, because the fix differs per cause and a
census that merged them would price the repair wrong.

## 7. `Image Calculator...` — attributed, and its own bug report was wrong

#155 recorded this row as its one unattributable control miss: *"the row moved nothing here where the
reference recorded a full calculation into `second`"*.

**The reference recorded no calculation.** `5341e6b2` is the *untouched* digest of the 16×16 `second`
window that the precondition creates: `Close` and `Put Behind [tab]` both front it without touching a
pixel and report exactly that value. And `Image Calculator...`'s committed cell agrees with
`Put Behind [tab]`'s on **all 17 shared fields on both passes**, while Put Behind carries one field
*more* (`undo`). The whole committed observable is one call —
`WindowManager.setCurrentWindow(img1.getWindow())` at `ij/plugin/ImageCalculator.java:249-251`,
reached only when `createWindow` is false — and both operands default to `second`, which is all-zero,
so `Add` is a no-op.

So the re-drive's `obs_a` of `-` does not mean a calculation failed. It means the **front did not
change**, a one-call difference. And the mechanism is named: four of the class's five decision
variables — `title1`, `title2`, `operator`, `createWindow` (`:23-27`) — are private statics rewritten
at the end of every run (`:68-73`), so the row is run-history-dependent by construction.

**What is not pinned is the pass that flipped**, and the reason is worth stating because it is a rule
rather than a shortfall: those statics are private and no column holds them, so the reference cannot
say what the dialog resolved `Image1:` to on any given pass. What would settle it is exactly
`docs/agents/measuring.md`'s existing rule arriving from the other side — *a reference row that
depends on ambient state needs that state as a column, per row* — with "ambient state" reading
**a private static of the plugin under test**.

## 8. What was decided, and the arms not taken

Two rulings, both the human's, both recorded in ADR 0014 beside its #155 addendum:

* **No launch for this ticket.** The screen, its `--check`, and the reason printed where
  `command_survey --pane tier` prints the tier — because #141's rule is that a caveat nothing reads
  drifts, and the tier is what a ticket author reads.
* **`reset()` changes, and the change is structural: one specimen per JVM.** Identical row order in
  both launches, so every pass is its row's first invocation *by construction*, cross-row
  contamination lands identically on both passes and cancels in the comparison, and the two rows no
  bounded reset can reach are fixed by the same stroke. The `PlugInDialog` branch goes in anyway. The
  tier moves out of `command_effects.js` and into a Python reader joining the two tables — a second
  implementation of nothing rather than the only implementation of something.
  [#185](https://github.com/aseeber/PyFiji/issues/185) owns it, and its cost is that all 424 cells
  are re-measured.

The arm not taken and its price: **the branch alone** would have been one launch and a citable bug
fix, and it would have left `command-effects.tsv` with two provenances — most rows under the old
precondition, a handful under the new — which is the condition every ratchet here exists to prevent.
And the re-take buys something the census cannot: **the diff against the current table is itself the
measurement of the population at risk**, over 424 rows rather than 92 or 10.

## 9. The mutation pass, which found more than the review did

35 mutants over `tools/run_order_tiers.py`. First run **26 killed, 9 survived** — the worst first
run of the five per-ticket passes so far, and every survivor was worth the reading:

* **Two guards were doubled, and the duplication made one of them inert.** `classify` tested
  `k in STRUCTURAL` and `a_side_extra` dispatched on the same keys, so *widening* `STRUCTURAL` to a
  field with no branch moved no number: the set could stop meaning what its name and its docstring
  say without anything going red. The membership test now lives in `a_side_extra` alone, and
  `A_SIDE_PROBES` — one value pair per structural field, its keys asserted equal to `STRUCTURAL` —
  holds the set and the branches together. **A guard written twice is not checked twice; it is a
  second place for the two to disagree.**
* **The precondition harvest was decoration.** Rewriting `classify` to test the *pass* rather than
  the field left `pre` unread in the function it was passed to — three sections of argument and a
  self-checking two-way harvest, contributing nothing to a verdict. The pass caught it as two
  survivors at once (deleting the `prefs` vocabulary line, and harvesting a pass that did not return
  OK), which is what a survivor pair usually means: not two thin tests but one unused input.
  `precondition_terms` makes it load-bearing and, better, makes the union hole visible per row
  instead of asserted in a paragraph.
* **`would_agree` was printed and never asserted**, so computing it without striking the
  first-invocation terms survived. It is now pinned per row rather than per count, because the claim
  worth keeping is *which* rows the arithmetic can reach — three of the ten, and `New Hyperstack...`
  is the one with a measurement to check it against.
* **Two directions of `a_side_extra` were unexercised**: a dialog present on *both* passes with
  different values, and a preference delta on both. Both are real distinctions — two different
  dialogs is a difference in what the command did — and neither appears in the committed table, so
  they are asserted rather than deleted.
* **`findings`' `UNNAMED CAUSE` branch was asserted by nothing**, because the tier-1 test reads
  `CAUSES` and `KNOWN` directly. That is the same shape #159 found in its own `CLAIM MOVED` branch,
  one tool over: **two readers of one table is not two checks of it.**
* **The control filter looked redundant and is not.** Both controls are `invariant` today, so the
  tier filter alone excludes them; a planted specimen-dependent control is what makes the name filter
  a check rather than a comment.

Two of the nine were bad mutants rather than holes — one edited a docstring's citation and one added
an unused key — and both were rewritten and then killed.

Second run: **34 of 35, and the survivor is equivalent.** `a_side_extra`'s final `return False` is
unreachable while `A_SIDE_PROBES` holds, because that assertion *is* "every structural key has a
branch above". It stays, with the reason in a comment so the next reader does not delete it hunting a
hole: a structural field added without a branch must read False rather than crash. That is
`CONTEXT.md`'s twelfth caution, and it is the third declared equivalent in five passes — data for
[#180](https://github.com/aseeber/PyFiji/issues/180), which is still the human's.

## 10. The floor, the ceiling, and the direction neither can see

`command_survey.pane_tier` already carried a **floor**: a row that rewrote the same image's pixels
cannot be invariant, so the check may promote a row to `specimen-dependent` and never demote one.
This ticket adds the **ceiling** on the same axis: it may say a `specimen-dependent` tier is
unlicensed and never that an `invariant` one is wrong. Two predicates over the same observable,
pushing from opposite sides, and neither needs a launch.

**Both are blind in the same direction.** A row whose first-invocation effect an *earlier* row had
already spent shows nothing on either pass, agrees with itself, and is tiered `invariant` over a cell
that **understates** what a click does. `recorded_defaults.CONTROL_MISSES` holds four measured
instances — the `GelAnalyzer` rows, empty in the reference and carrying a `MessageDialog` in a JVM
where a different set of rows ran first. One invocation order is one reading, and #185's two launches
do not fix this either: they make the contamination *symmetric*, which is what a tier needs, and
leave the cell as understated as it was.

`CONTEXT.md`'s hundred-and-eighth caution is the general form.

## 11. The re-take, and the diff is the finding

[#185](https://github.com/aseeber/PyFiji/issues/185) executed the ruling: `PYFIJI_CEF_SPECIMEN=a|b`,
two launches, 424 rows each, identical row order, and `tools/command_effects_join.py` writing the
same 17 columns the instrument used to write itself. The whole point of keeping the columns is
visible in one command — `git diff docs/wayfinder/command-effects.tsv` is the measurement and
nothing else.

| | rows |
| --- | --- |
| identical in tier, both cells and both outcomes | **398** |
| tier moved | 12 |
| cell moved, tier held | 14 |
| a per-pass outcome moved | 1 |
| of the 26 that moved, attributable to the **design** | **15** |

**398 of 424, and the 15 is the number this ticket earned.** The sweep was taken twice — see §16 —
so the rows that moved because a *run* moved can be subtracted from the rows that moved because the
*design* did. Without that subtraction, 11 rows would have read as consequences of one specimen per
launch, and the noise rows and the screen captures among them would have been believed.

### The census: nine of ten settled, and the tenth is the interesting one

| row | old tier | new tier | what it was |
| --- | --- | --- | --- |
| `Point Tool...` | specimen-dependent | **invariant** | the static preference cache |
| `Brightness/Contrast...` | specimen-dependent | **invariant** | the singleton dialog |
| `Window/Level...` | specimen-dependent | **invariant** | the singleton dialog |
| `New Hyperstack...` | specimen-dependent | **invariant** | the singleton dialog |
| `Threshold...` | specimen-dependent | **invariant** | the singleton dialog, plus a union residual |
| `Channels Tool...` | specimen-dependent | **invariant** | read as the singleton, measured as the poll |
| `Color Picker...` | specimen-dependent | **invariant** | read as the singleton, measured as the poll |
| `Measure...` | specimen-dependent | **invariant** | the dismisser's poll |
| `Make Composite` | specimen-dependent | specimen-dependent | tier stood; cell cleaned, as predicted |
| `Color Balance...` | specimen-dependent | specimen-dependent | **a coin — see below** |

`Point Tool...` is worth singling out because #163 priced its mechanism as having **no bounded
fix**: a plugin's private static copy of a preference, which `restorePrefs` cannot reach. One
specimen per launch fixed it without knowing anything about `PointToolOptions`. That is the general
argument for a structural repair over a targeted one, arriving as a measurement.

**And `Color Balance...` did not settle because it cannot.** It corrected on the first of the two
runs and not on the second, with nothing changed in between. The only field its two launches
disagree on is `dlg`, and whether a 120 ms sweep catches a dialog is not a measurement — so the row
stays in `KNOWN` under `the dismisser's poll`, and its entry says that the flakiness *is* the
finding. §2 refused to state the corrected tier because the cell it needed had never been measured;
this row is the reason that refusal was not merely cautious. A module that had guessed would have
been wrong about it in both directions.

Two rows were also **re-attributed** on the way. `Channels Tool...` and `Color Picker...` were read
as the singleton dialog; the first run measured them as the poll instead, and the second licensed
both. A census corrected by driving it rather than by re-reading it.

### `New Hyperstack...`: a prediction, checked

The strongest single check on the whole re-take cost nothing to run, because it was already
committed. `docs/wayfinder/recorded-defaults.tsv` re-tiered this row `invariant` in a JVM where
nothing had opened the Channels tool — a different instrument, a different day, a different
technique — and §2 noted that nobody had read the cell. The re-taken reference now says `invariant`
too. Neither table was changed to make them agree; the reference was re-driven and moved on its own.
`tests/test_run_order_tiers.py` asserts it, and it used to assert the disagreement.

### Two cells that were wrong, and #156 had derived both digests already

Neither is on #163's census, and both are #156's rows.

`Edit ▸ Copy to System` recorded `-` on both old passes and was one of `empty_cells`' 81. It was
empty for the wrong reason: the OS clipboard already held what the row was about to write, so the
write moved nothing. Given a clipboard it had not already written to, the row's real observable
appears — and the digest is `3cbc0a77`, the value ADR 0014:813 derived by reading
`Clipboard.java:126-133` and re-running the harness's own `stackDigest`. Specimen b's is `ef51ed10`,
which #156 also derived. **Both measured, both exactly as predicted.**

`File ▸ New ▸ System Clipboard`'s cell was *full* and held pixels the row did not produce. In launch
a the clipboard held text, so the row opened an empty Clipboard window and nothing else — which
proves the old cell's image was never this row's work. §14 is what happened in launch b.

`outside_jvm.py` carried a ratchet #156 wrote to go red the moment a re-drive proved this, with the
instruction *"retire CONTAMINATED rather than re-pinning it"*. It fired on the first run of
`--check` after the join. The retirement keeps the prediction and its evidence in a `LANDED` record
with four live clauses, because a correction that landed is the strongest thing this module has and
deleting it would leave the derivation unwitnessed.

### The rest of the 26, and why the second run is what made them attributable

11 of the 26 are in `cell_reproducibility.tsv` — they move between two runs of the *same* design, so
their old-to-new difference is not evidence about anything #185 changed. §16 is that measurement.
The 15 that remain:

- **The census, ten rows.** Above.
- **A channel outside the JVM (1).** `System Clipboard`. §14.
- **Four rows whose cell gained or lost a term.** `8-bit`'s pixels differ on specimen b with the
  input digest, the display range in and out, and the whole precondition byte-identical:
  `Conversions...` runs 15 rows earlier and writes `ImageConverter.doScaling`, a **private static**
  (`:15`) that `restorePrefs` cannot reach, and its own cell is `-` so the write is invisible. That
  is the mechanism `run_order_tiers` calls the static preference cache, and
  `docs/agents/measuring.md`'s rule from §2 prescribed the fix in advance: *a reference row whose
  plugin keeps its decision in a private static needs that static as a column, per pass.* The rule
  written for #163 is what would have caught this. `Add Slice` gained `img.pos`, a cleaner cell;
  `Neuron (5 channels)` gained `sysclip` because the OS clipboard moved *mid-row*, which is the
  clipboard again at a third door; and `Select Next Lane` lost its tier to the modal in §15.

### The precondition did not move, and that is what licenses all of the above

420 rows on each specimen report a byte-identical precondition string, and the two runs agree on
both. So nothing here is precondition drift: every difference is either the change #185 made, a
property of the row, or the new confound §14 names.
## 12. Three handovers nobody was reading, and the launch that swept nothing

None of this is about the tier. All of it came out of needing to tell one launch which specimen it
was driving — a second environment variable, on a path that already carried one.

**`fiji_locks.launch` built the child environment and never passed it.** `subprocess.run` was
called with `cwd=` and `timeout=` and no `env=`, so `PYFIJI_RUN_DIR` reached no instrument for as
long as the variable had existed. Every Fiji-side sweep took its fallback: for this instrument
that is the shared `build/cef` path, which is the exact thing
[#61](https://github.com/aseeber/PyFiji/issues/61) introduced the run directory to retire. So
#61's *second* defence — the one whose whole purpose was to make a lost lock harmless — was never
armed, while this file's own configuration block described it in the present tense and map #140's
Notes said the run directory *"is the whole of the reason"* to go through the launcher.

Nothing failed. No table was wrong. The lock had been doing all the work alone, and a broken
handover and a working one produce identical output, because the fallback is deliberate, dull and
correct. Two things follow that are worth more than the one-line fix:

- **The canonical path is the least cross-checked one.** Three places in this repo launch Fiji with
  an environment. `prefs_isolation.py:145` and `launch_forms.py:160` both pass `env=`; the one that
  dropped it is the shared wrapper every docstring names. Its callers had stopped reading it.
- **Fixing it broke the resume, which is how the old reference was finishable at all.** A sweep too
  long for one launch resumes by reading its own table back, and a directory keyed on the launching
  pid gives the next launch a different one. The 424-row reference was completed across two
  launches *because* `PYFIJI_RUN_DIR` was not reaching it. So `--launch` now takes `--run-dir`, and
  sharing a directory across launches is something a caller asks for by name instead of getting by
  accident.

**A mode selected by the presence of a file never turns itself off.** The instrument takes a
re-drive branch when `build/rd155/redrive.txt` exists, and that path sits outside the run
directory, so #155's plan was still there three days later. The re-take's first launch entered the
re-drive, found all 92 rows already driven, skipped every one, halted, and swept nothing — with
nothing in the log that reads as wrong. It cost a launch, and the only reason it was caught is
that a table which should have appeared did not. The two modes are distinguishable now that a
sweep names its specimen, so a plan plus a specimen is a refusal.

**And the unbounded call was in the callee.** The `PlugInDialog` branch — §6's fix, and the one the
ticket mandated — closes a window through ij1's own `close()`. Two launches then sat idle until
they were killed: no exception, no timeout, and a log whose last line was a row that had
*succeeded*. `closeEverything` runs inside `reset`, which is outside the per-command timeout, so
there was nothing to end it. Three candidates, none of them ours: `Window.dispose()` off the EDT is
itself an `EventQueue.invokeAndWait`; `ContrastAdjuster.close()` and `ThresholdAdjuster.close()`
end in a `synchronized(this) { notify(); }` handshake with the plugin's own worker thread; and
`ColorPicker.close()` notifies every `IJEventListener` this install has registered.

It is **intermittent**, which is why reading did not find it: both unbounded launches died on the
reset that follows `Channels Tool...`, and the first launch with a bound in place walked straight
past that row and caught `ContrastAdjuster[B&C]` three rows earlier instead. Same class of window,
different instance — so the diagnosis is the class, and the fix cannot be knowledge of the callee.
`closeBounded` runs the close on a daemon thread with a bounded join, abandons the thread if it
does not return, drops the window from `WindowManager` so the next snapshot does not count it, and
**records the row and the window it happened on**. Named rather than counted, because an abandoned
close leaves its singleton uncleared: the next row starts dirtier, and two launches stalling in
different places are *asymmetrically* contaminated — which is the one thing one specimen per launch
was introduced to remove. The env table carries both lists so a reader can compare them.
## 13. What two launches do not fix, said before anyone quotes the new table

**The direction #163 named is still open and the re-take does not touch it.** A row whose
first-invocation effect an *earlier* row had already spent does nothing on either launch. Its two
cells agree, its tier is honest, and its cell **understates what a click does**.
`recorded_defaults.CONTROL_MISSES`'s four `GelAnalyzer` rows are measured instances: empty in the
reference, and carrying a `MessageDialog[Gel Analyzer]` in a JVM where a different set of rows ran
first. Two symmetric launches make that contamination cancel *in the tier*, which is what a tier
needs, and leave the cell exactly as understated as it was. `run_order_tiers.py` closes with the
same sentence, because the tool is where a reader meets the tier.

**One invocation order is still one reading.** The row order is identical across the two launches by
construction, and that is what makes the comparison valid — but it is one order out of 422!, and
nothing here says what a different one would measure. The cheapest experiment nobody has run is a
third launch of one specimen in a *shuffled* order: rows whose cell moves are rows whose cell
depends on history, and that population has never been bounded. It is a launch, not an argument.

**And there is a new residual, which is measured rather than reasoned.** `closeBounded` abandons a
window whose own `close()` does not return inside its budget, and an abandoned close leaves that
plugin's singleton uncleared — so the row *after* it starts from a dirtier precondition than the
reset promises. The env table names every instance with the row it happened on, per launch, for one
reason: two launches stalling in the same places are symmetrically contaminated and the tier
survives, and two launches stalling in different places are **asymmetrically** contaminated, which
is precisely the condition one specimen per launch was introduced to remove. So the two lists are
part of the reference's evidence and not a footnote about reliability. Compare them before quoting
a tier on a row that appears in either.
## 14. One specimen per launch removes one confound and installs another, and the clipboard proves it

This is the finding the diff bought that nobody asked it for, and it is the exact mirror of §2.

#163's confound was *inside* one JVM: two passes, two invocation counts. The fix gives each specimen
its own launch. But the two launches run **one after the other on one desktop**, and there is
nothing between them — `reset()` runs between rows, not between launches. So any channel that
outlives a JVM now carries launch a's leavings into launch b, and it carries them **one way only**:
a never sees b, b always sees a.

`File ▸ New ▸ System Clipboard` and `Edit ▸ Copy to System` are the measured pair, and they are
[#156](https://github.com/aseeber/PyFiji/issues/156)'s own two rows.

| | old reference (one JVM) | re-take, launch a | re-take, launch b |
| --- | --- | --- | --- |
| `System Clipboard` | a 16x16 24-bit image, **on both passes** | `wins=Results>Results\|Clipboard` | a 16x16 24-bit image |
| `Copy to System` | `-`, **on both passes** | `sysclip=text:df8a414f>image:16x16:3cbc0a77` | `sysclip=image:16x16:3cbc0a77>image:16x16:ef51ed10` |

Read it in three parts.

**The re-take fixed a full cell that held the wrong thing.** ADR 0014's #156 section says
`System Clipboard`'s cell *"is full and holds the other specimen's pixels, because a channel
outside the JVM carried state between two rows"*. In launch a the clipboard held **text** — so the
row opened an empty Clipboard window and nothing else, and the image that used to be in that cell
is provably not this row's work.

**And it fixed an empty cell that was empty for the wrong reason.** `Copy to System` recorded `-` on
both old passes, and it is one of `empty_cells.py`'s population. It was empty because the clipboard
*already held* what the row was about to write — so the write moved nothing. Given a clipboard it
had not already written to, the row's real observable appears, and its digest is **`3cbc0a77`**:
the exact value ADR 0014:813 derived by reading `Clipboard.java:126-133` and re-running the
harness's own `stackDigest`. A source-read claim, measured.

**But the channel is not fixed, and the tier now pays for it.** Launch b's `System Clipboard` opened
the image that launch **a's** `Copy to System` had just left on the clipboard. So the row's two
halves differ, and the row reads `specimen-dependent` for a reason that is neither specimen — where
the old reference read `invariant` because both passes saw the same stale image. One wrong tier
traded for another, in the opposite direction. `Copy to System` itself comes out right, because both
launches wrote and each wrote its own crop.

**The generalisation is the useful part, and it is not about the clipboard.** *Giving each arm its
own process removes every confound the process holds and none that the machine holds.* The OS
clipboard is one; the sample cache under `Fiji.app/samples/`, `IJ_Prefs.txt`, and any file a row
leaves in a shared directory are others, and a launch-ordered leak is worse than a row-ordered one
because it is **asymmetric by construction** — the first launch can never see the second's.

The bounded repair is available and it is not a list of plugin internals: `reset()` should
*normalise* the channels it cannot clear — put a known value on the system clipboard rather than
leaving whatever is there — so both launches start from the same one. That is a change to the
precondition, so it costs another re-take, which is why it is a ticket and not a paragraph here.
## 15. Five rows stopped returning, and they are the rows §2 said it could not see

`ADR 0014`'s #163 section names its own blind spot: a row whose first-invocation effect an *earlier*
row had already spent shows nothing on either pass, agrees with itself, and is tiered `invariant`
over a cell that understates what a click does. It names four measured instances — the `GelAnalyzer`
family, from `recorded_defaults.CONTROL_MISSES`, whose cells are empty in the reference and carry a
`MessageDialog[Gel Analyzer]` in a JVM where a different set of rows ran first.

**The re-take is a JVM where a different set of rows ran first, and they stopped returning.**

| row | old | re-take, sweep 1 | re-take, sweep 2 |
| --- | --- | --- | --- |
| `Select Next Lane` | `OK`, 4924 ms | `TIMED OUT`, 305 s | `TIMED OUT`, 305 s |
| `Plot Lanes` | `OK`, 778 ms | `TIMED OUT`, 305 s | `OK` |
| `Re-plot Lanes` | `OK`, 832 ms | `TIMED OUT`, 305 s | `OK` |
| `Label Peaks` | `OK`, 790 ms | `TIMED OUT`, 305 s | `OK` |

Their **cells are identical throughout** — `-` on both specimens, all three times. So nothing about
what they change has moved; what moved is the label on the unknown, and for three of the four it
moved *back*. `OK` with an empty cell claims *the command did nothing*. `TIMED OUT` with an empty
cell says *the instrument could not measure it*. The second is a better-labelled unknown and it is
not a fix — and the fact that the label is a **coin** is the sharper finding, which is why
`cell_reproducibility.CENSUS` carries the three flaky siblings under `a modal the dismisser may not
see` while `empty_cells.OUTCOMES` carries a `TIMED OUT` bucket for the one that landed there.

`Insert...` is the fifth instance and the one that makes the mechanism legible rather than
conjectural. Its old cell records `dlg=MessageDialog[Stack Inserter]` — the dismisser *saw and
dismissed* that dialog. In the re-take the row times out and records `dlg=-`. **Same dialog, once
caught and now unseen.** So the dismisser's blind spot is not about which dialogs exist; it is about
when they can be seen.

The reading, and it is a hypothesis: `IJ.showMessage` constructs a **modal** `MessageDialog(ij, ...)`
(`IJ.java:811`), and `IJ.redirectErrorMessages(true)` — which the harness sets per command — covers
`IJ.error` and not `IJ.showMessage`. A modal constructed off the EDT blocks its calling thread, and
if its peer never finishes being realised because the EDT is occupied, `isShowing()` stays false —
which is the whole of `sweepDialogs`' predicate. The thread died on interrupt, which fits a modal's
`wait()`. That is the shape of an answer. It needs one launch with a one-row `only.txt` to settle,
and that is the ticket rather than this document.

Three things follow that are worth more than the diagnosis.

**A dismisser is load-bearing for every row, so its blind spot is not a detail.** 424 rows are
drivable only because a daemon cancels dialogs, and `docs/agents/measuring.md`'s modal-dialog recipe
is what every other Fiji-side instrument copies. A dialog it cannot see costs the full per-command
timeout and returns a cell that looks like *nothing happened*.

**The blind spot is intermittent, which is why reading did not find it.** `Insert...` proves the same
dialog can be caught in one run and missed in another, and §12's `ContrastAdjuster` stall is the same
family: two launches died on the reset after `Channels Tool...` and the first launch with a bound in
place walked past that row and stalled three rows earlier instead.

**And it is the honest form of §2's blind spot rather than an escape from it.** The four rows were
always understated; the old reference said so in a cell that read as a measurement, and the new one
says so in an outcome that reads as a failure. Nothing about the click got measured either way.

## 16. The sweep was taken twice, and the second run is what made the first readable

The first run lost three rows to a transient `imagej.net` outage. `Cache Sample Images ` spent 308 s
on connect timeouts; `URL...` and `ZIP...` recorded failures instead of fetches. `URL...` is the
**one cold network cell in the whole reference** and `tests/test_import_url.py` is built on it, so
the choice was to accept three degraded cells or take the sweep again. The network came back, so it
was taken again, and the second run is what is committed — all three rows `OK`.

**The second run then paid for itself twice over, because it is a control nothing else could be.**
Comparing the new reference to the old moves the design *and* the run at once, which is §2's own
confound one level up. Two runs of one design holds the design fixed:

| | rows |
| --- | --- |
| reproduce their observable across two sweeps of specimen a | **406** |
| do not | **18** |

`tools/cell_reproducibility.py` is that census, and every one of the 18 carries a class — the
network, a file the row wrote, a channel outside the JVM, unseeded pseudo-randomness, the desktop, a
modal the dismisser may not see, a race in the harness, and one row that does not terminate. Each is
a property of what the row *reaches* rather than a reading of its code, which is the difference
between this and a source scan. Three of them were legible only because they happened twice:

- **`Jpeg...` left `o.tif.temp` on one run and `o.tif` on the other**, so even the filename in a
  `files` digest is a race.
- **`Home` came back `sysclip=…>ERR:IllegalStateException`**: reading the Windows clipboard can lose
  a race with whatever else holds it, so a row whose whole point is that its effect leaves the JVM
  acquired an observable that is a reading of the desktop.
- **`Orthogonal Views` fronted YZ on one run and XZ on the other**, which changes *which dimension
  the snapshot reads* — so the difference surfaces as `img.w` against `img.h` and looks exactly like
  a measurement of the specimen.

**Subtracting the census is what makes the headline diff attributable.** 26 rows moved between the
old reference and the new; 11 are in this census, so the design moved 15. Without the second run
those 11 would have read as consequences of one specimen per launch — and the noise rows and the
screen captures among them would have been *believed*, because they carry pixel digests and pixel
digests are what this project trusts most.

**The census is a floor and says so.** Two runs bound the population from below: a row whose cell
moves one run in ten reads as stable here. A row absent from it is
not certified stable, only not caught yet — which is the same shape as §13's admission and needs
saying in the same breath.

**And something bounds it from above now, which this paragraph said nothing did.**
[#220](https://github.com/aseeber/PyFiji/issues/220) built the ceiling: eight per-cause
candidate populations, each derived from a committed table or from the pinned tree, each
narrowed by a predicate over the arm. `tools/cause_bounds.py`. Four of the eight keep exactly
the rows this census caught and nothing more, and the whole in-scope answer to *what two runs
missed* is three rows -- two of which were already sitting measured, in
`docs/wayfinder/unreset-channel.tsv` and in this reference's own `TIMED OUT` column. So the
floor and the ceiling are close, and what stood between them was a join rather than a sweep.

**And the committed evidence is a digest, deliberately.** The first run's table is 470 KB and its
only job is to answer one question per row, so what is committed is that answer — a fingerprint per
label plus the differing rows' observable in full. `--check` recomputes the fingerprint from the
committed reference, so both halves of the claim are falsifiable at about 5% of the bytes. #148's
82 KB of duplicated prose bought convenience; this buys falsifiability, and they are not the same
purchase.
