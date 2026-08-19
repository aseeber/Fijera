# The tier and the second invocation: nine measured tiers that are not about the specimens

Findings from [Four rows are tiered specimen-dependent by run order, not by the
specimens](https://github.com/aseeber/PyFiji/issues/163), on map
[#140](https://github.com/aseeber/PyFiji/issues/140).

Read `tools/run_order_tiers.py` and `tests/test_run_order_tiers.py`; this is the part that belongs
in neither. Every figure below is that tool's output at this ticket's commit — run
`python tools/run_order_tiers.py` for the live ones, or read them off
`command_survey.py --pane tier`, which is where they print beside the tier they are about. **No
launch was taken for this ticket**, which is the first thing worth saying about it: the whole
population was found in the committed reference.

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
