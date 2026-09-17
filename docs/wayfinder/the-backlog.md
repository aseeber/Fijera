# The backlog is 370 rows in 77 groups, and eleven of them were counted as working

Findings from [The backlog as a query, and the two counts it rests on](https://github.com/aseeber/PyFiji/issues/141),
the first ticket of [map #140](https://github.com/aseeber/PyFiji/issues/140)'s long tail.

[ADR 0014](../adr/0014-evidence-tiers.md):147 promised in July that a command ticket's scope
would be *"a query against the reference rather than a list somebody typed"*. No such query
existed. What the promise cost is measurable: while map #140 was being charted, **four
independent reconstructions of the same backlog from the same two committed TSVs produced 72, 74,
75 and 78 groups.** #141's own body predicted 75.

The measured answer is **77**.

---

## 1. The query, and where it lives

`tools/command_survey.py --pane backlog`, the eighth pane. It walks PyFiji's own `QMenuBar` the
way every other pane does, keeps the rows whose click does not do their job, and keys each one on
ADR 0014's ticket unit — **`(parent submenu, measured tier)`**, with the tier read off
`command-effects.tsv`'s own `tier` column rather than from any list inside the tool.

| | |
| --- | --- |
| backlog rows | **370** |
| groups | **77** |
| largest group | 21 (`Edit ▸ Selection @ invariant`) |
| distinct ij1 classes | 148 |
| rows whose observable is empty on both specimens | 78 |

The tier split, and the two names that are not tiers:

| tier | rows |
| --- | --- |
| `invariant` | 210 |
| `specimen-dependent` | 151 |
| `(no reference row)` | 5 — **every one of the five was spurious, see §9** |
| `(not measured)` | 4 |

Those last two are separate strings on purpose. A row with no reference line was never driven by
the sweep; a row with a line and an empty `tier` was driven and could not be tiered, and
`command-effects.tsv`'s `outcome` column says which. A blank in column two would have read as a
submenu called nothing and sorted to the top of the queue.

`--check` asserts the groups **partition** the backlog, in `report_partition`'s shape. That is not
a tautology: the rows come from `classify_row` walking a widget tree and the keys come from the
effect reference's `tier` column, so the two sides are built by different walks over different
references. A label the reference spells differently — a trailing space dropped, which ij1 uses to
disambiguate nine commands — would tier that row `(no reference row)` and land it in a group of
one, which the sum cannot see and the key comparison can.

Column one is the group key, printed by one function (`group_key`) so that
`--pane backlog | grep 'Image > Type @'` is how a ticket gets its own rows out. A key printed one
way in the group table and another beside the rows would make that grep miss, which is the shape
of failure this pane exists to remove.

## 2. Eleven rows read as running and raise when clicked

`command_survey.is_built` took a factory and returned `factory.__name__ not in REFUSALS`. A
refusal *is* registered exactly like a command — that is the point of [ADR
0008](../adr/0008-command-layer.md)'s registry — so the class was the natural discriminator, and
it is the wrong one for a class registered under several labels.

Two ij1 classes dispatch a menu argument into a branch PyFiji has not transcribed:

| class | labels | built | raises |
| --- | --- | --- | --- |
| `ij.plugin.Converter` (`Converter.java:38-41`) | 9 `Image ▸ Type` | `8-bit` (#59), `32-bit` (#92) | **7** |
| `ij.plugin.Animator` (`Animator.java:44-81`) | 6 `Image ▸ Stacks` | `start`, `stop` | **4** |

> **The table above is #141's state and has moved twice since**, in both directions, which is
> what the bucket it created is for. [#224](https://github.com/aseeber/PyFiji/issues/224) added a
> third class — `ij.plugin.Options`, six of seven labels — taking eleven rows to seventeen, and
> [#303](https://github.com/aseeber/PyFiji/issues/303) built `Animator`'s four and took it to
> **thirteen**, the first fall. So `Animator` is off this table entirely and two classes are on
> it. The live figure is `tests/test_menus.py`'s `UNBUILT_ARMS`, derived beside the pin from the
> declarations themselves; this section is the incident, not the count.

**Measured by clicking, not by reading.** All eleven were driven through `executer.run` with an
image in front and all eleven raised `NotTranscribed` naming the ij1 method. The reason that
matters is that the eleven were *created* by a confident reading of a class name, so a second
reading is not evidence.

Each of the eleven is exactly one row, so:

| | before | after |
| --- | --- | --- |
| `runs` (rows) | 66 | **55** |
| `Image`, running | 19 | **8** |
| the backlog | 359 | **370** |

The `Image` column is the whole of the movement: all eleven rows are `Image ▸ Type` and
`Image ▸ Stacks`. #141's body predicted `runs` 63 → 52 and `Image` 19 → 8, written before
[#145](https://github.com/aseeber/PyFiji/issues/145) lifted three `Process` rows — so the
**arithmetic** was right and both absolute numbers were three low, which is the thirty-second
caution's shape and the reason this table is measured here rather than retyped from the ticket.

## 3. Why nothing caught it, which is the finding

The docstring knew. It said, in capitals, *"AND IT OVERSTATES, FOR ONE CLASS, BY SEVEN ROWS"*,
named `converter.BUILT_LABELS` as counting the overstatement, and invoked
[`measuring.md`](../agents/measuring.md)'s rule about a walk that drops something: **say what was
dropped where the output is consumed.**

That is the right rule and the wrong application of it. The count sat in a docstring pointing at
a tuple **no code read**, in a file the reader of the count never opens. `Animator` then landed
and did the same thing under six more labels, and nobody edited the sentence — so the claim was
stale as well as under-scoped, and the survey went on reporting rows as working for four tickets.

`tools/claim_audit.py` could not help. It walks 390 files for a **refusal** claim that names a
mechanism PyFiji has built — [#145](https://github.com/aseeber/PyFiji/issues/145)'s
hundred-and-thirty-first caution — and a **count** is not a sentence with a subject it can
resolve. So:

> **A count printed beside a claim is only coverage if something reads the count.** Nothing audits
> a number. `CONTEXT.md`'s hundred-and-thirty-second caution, and the sibling of ADR 0014's
> fifteenth (*an inert entry that looks like coverage*).

## 4. The fix, and why the declaration is required rather than defaulted

Every module of `pyfiji.ij1` whose `MENU_ROWS` holds more than one label declares
`BUILT_LABELS` — the subset a click actually runs — and `is_built` asks it, keyed on the label
the lookup succeeded on. Six modules, two of which already had the tuple:

| module | labels | `BUILT_LABELS` |
| --- | --- | --- |
| `converter` | 9 | 2 |
| `animator` | 6 | 2 |
| `filters3d` | 5 | 5 |
| `commands` | 3 | 3 |
| `image_math` | 2 | 2 |
| `url_opener` | 2 | 2 |

`executer.ROW_DECLARATIONS`' `BUILT_LABELS` paragraph is the contract. It is deliberately **not** in that
tuple: `ROW_DECLARATIONS` is what the registration walk reads, and `BUILT_LABELS` changes no
registration — every label is registered either way, which is ADR 0018's rule that a row says why
rather than doing nothing.

**Required, not defaulted, and the failure direction is the whole argument.** A default of *"all
of `MENU_ROWS`"* would read a newly added label as built until somebody remembered otherwise —
silent, and exactly what happened. Required, a new label is outside the tuple until its author
puts it there, and `test_every_label_outside_built_labels_refuses_by_name` then **clicks** it and
demands a refusal. Four of the six tuples name every label their module registers and so look
inert; the pair with the clicking test is what makes them claims rather than decoration. *Choose
the spelling whose failure is loud, not the one whose common case is shorter.*

Clicking the complement is safe precisely because it is the **refusing** set: an arm that raises
cannot open a dialog, start ij1's animation loop the way `Start Animation [\]` does, or reach the
network the way `Cache Sample Images ` does. The built complement is asserted by each module's own
ticket, against measured cells.

### Two scope decisions inside it

**`BUILT_LABELS` governs `MENU_ROWS` and nothing else.** `url_opener` registers two labels that
way and **36** more through `executer.register_open_samples`' loop over the command table. All 36
run, and naming them here would be a typed list of 36 where ADR 0014:147 asks for a query — the
loop *is* the query. `is_built`'s `label not in rows` fallthrough is where that is written down,
and a mutant that drops it puts all 36 in the backlog.

**A per-label declaration is not a per-arm one, and `commands` is where that shows.**
`Commands.new` refuses `ij.plugin.HyperStackMaker` when Alt is held and `Commands.open` refuses
`openMultiple` under `Prefs.useJFileChooser`, both under labels this tuple names as built. Neither
is reachable from a PyFiji click — `IJ.alt_key_down()` is false for every gesture there is and the
preference reads false — so nothing is hidden. What is true is that a mechanism whose queue is
arms of *that* shape would need a different instrument, and `url_opener`'s four `URL...` arms (a
`/`-terminated URL, a web page, a text file, a jar) are the same case.

## 5. The backlog has two shapes

`an unbuilt arm` is the survey's **tenth** partition bucket, and deliberately not a fourth refusal
class beside `NotBuilt`, `NeedsMechanism` and `NotIj1`. Those three name classes in `executer`;
this names a row whose class is registered, transcribed, and raising from inside its own
argument's branch — which no class name can express, because the class name is the name of
something PyFiji *has*.

| bucket | rows | what the work is |
| --- | --- | --- |
| `NotBuilt` | 358 | a class nobody has read |
| `an unbuilt arm` | 11 | one more branch of a class already here, with its tests and its cells |
| `NeedsMechanism` | 1 | `Tiff...` on `ij.io.SaveDialog` |
| `NotIj1` | 0 | — |

> **`NeedsMechanism` is the bucket that grew, and by
> [#324](https://github.com/aseeber/PyFiji/issues/324) it holds 58 rows on 25 mechanisms** —
> read the live pair off `tools/command_survey.py --pane mechanism`, which derives both; this
> section is the incident. What #324 adds to the *shape* this table is about is a seventh kind
> of residue beside the six this section has named, and it is the first of the seven that is
> not in ij1 at all. `Process ▸ FFT ▸ FFT Options...`
> is a dialog whose every widget `ij1/generic_dialog.py` builds and whose every answer it
> reads back; what stops it is `java.awt.GridBagLayout`'s column-growth pass, because ij1
> gives every widget `gridwidth = 2` except a label/field pair and this dialog has no field.
> So a reader looking for the gap in `FFT.java` will not find it, and a reader looking in
> `GenericDialog.java` will not either — it is in `arrange_grid`, one directory over, whose
> own comment had said *"nothing measured reaches that"*. `Image ▸ Overlay ▸ Add Selection...`
> had been reaching it since #288 on a row this table counts as running.
>
> **60 rows on 25 mechanisms with [#325](https://github.com/aseeber/PyFiji/issues/325), and it
> adds a *second* row of the seventh kind while sharpening what that kind is.**
> `Edit ▸ Options ▸ Plots...` reaches the same `arrange_grid` refusal — but it calls
> `addNumericField` five times, so both of its columns have real width and the explanation
> above (*"this dialog has no field"*) is not why it fails. A 33-character message spanning two
> fielded columns needs 166 px where they give 132; with every string measured at zero it is
> `setInsets(5, 20, 0)`'s left inset, 39 px against 38. So the zero-width case was one way in
> rather than the way in, and the residue is *the layout* rather than *the missing field*.
>
> That row's own gap, though, is one widget earlier: it stops at
> `GenericDialog.addCheckboxGroup`, which is where the queue's unit shows its limit. **This
> queue counts rows waiting on a mechanism and cannot say which of them the mechanism would
> free** — `Plots...` will still refuse the day that widget lands, exactly as #324's
> `ij.process.FHT` leaves `Process ▸ FFT ▸ FFT` one `getStats()` short. Two of the 25 names now
> carry such a row, and both say so per row in the module rather than in the count.
> ([#352](https://github.com/aseeber/PyFiji/issues/352) settled the FFT half and not the way
> the sentence expected: the `getStats()` had been built by #327 and #329 in the meantime, so
> the row was one *transcription* short rather than one mechanism short, and it was built in
> the commit that paid the transform. The name then had no row refusing on it and left the
> vocabulary. `Plots...` is unaffected and is still the live example.)
> `docs/wayfinder/profiler-rows.md` §3.
>
> **61 labels on 25 mechanisms with [#302](https://github.com/aseeber/PyFiji/issues/302), and
> the unit in that sentence is the finding.** `Edit ▸ Options ▸ Roi Defaults...` is the seventh
> kind's *third* row and the column-growth pass's *second* queue entry, which are different
> numbers because `Edit ▸ Options ▸ Plots...` is filed under the widget it waits on and not
> under the layout behind it. It also refuses **by one pixel** — 214 px against 213 on ij1's own
> advances, where #324's row was 90 against 0 and #325's 166 against 132 — so *"the verdict
> does not depend on the measurer"* is true for a third time and is a much weaker claim than
> it was the first two: widen the dialog's 15-column `Name:` field by one column and it fits
> at `Dialog 12` while still failing a crude and a zero measurer.
>
> And the queue's own total says `labels` now rather than `rows`, because this row is a label
> at **two** paths — the menu bar's and the ROI popup's. `Analyze ▸ Measure` already was one,
> so the pane's promise (*one row here is one row that runs the day that mechanism lands*) was
> undercounting by one before this ticket and undercounts by two after it;
> `report_mechanism_queue`'s docstring is the account and
> `tests/test_roi_defaults.py` pins which labels they are. Counting rows there means grading a
> projection of `classify_row`, so the wording moved and the derivation did not.
>
> **63 labels on 27 mechanisms with [#308](https://github.com/aseeber/PyFiji/issues/308), and
> the seventh kind's *fourth* row is the one that shows the kind has a boundary.**
> `File ▸ Page Setup...` reaches the same `arrange_grid` refusal as the three above — and it is
> the first of the four whose dialog a **zero-width measurer lays out**, at 52x199. So *"the
> verdict does not depend on the measurer"* was a claim about four dialogs rather than about the
> raise, and #302's one-pixel margin was the warning rather than the floor. What overflows here
> is `Center on page` at 124 px against 107, on two columns that come entirely from
> `addNumericField("Scale:", scaling, 0, 3, "%")` — a six-character label and a field that
> `GenericDialog.java:184` narrows to one column.
>
> **And this row's own gap is one statement earlier *only sometimes*, which no earlier residue
> here has been.** `Printer.pageSetup` reads the current image at `:35`; with one open it stops
> at `gd.enableYesNoCancel(" OK ", "Print")` (`:48`) and with none open it never reaches that
> call at all. Both specimens of the effect reference carry an image, so the row is filed under
> the widget — and the queue's limit is sharper here than at #325's row, because paying that
> widget moves the row from one refusal to the other **and makes the geometry worse**: ij1's
> three-button row for this dialog is 149 px where PyFiji's two-button row is 111, against the
> same 107 px of columns. Three of the 27 names now carry a row that still refuses after the
> name is paid, and this is the first where the evidence is a second arm of the row itself.
>
> The other name, `java.awt.print.PrinterJob`, is the seventh kind's **opposite**: not a residue
> a reader would look for in the wrong file, but a row whose whole body is a subsystem outside
> the JVM. `docs/wayfinder/the-scope-floor.md` §2 had already ruled it *buildable* — `QPrinter`
> exists — and §5 separates that from the effect reference declining to drive it, so it is a
> mechanism rather than a `NoFaithfulForm` ruling. `docs/wayfinder/printer-rows.md`.

Folding the eleven into `NotBuilt` would make the total right and the **shape** invisible, which
is the error being corrected rather than a nicety: the two are different amounts of work, and the
cheaper one is the one a queue should be able to see.

## 6. What the query says that a reading did not: one class spans fourteen groups

`ij.plugin.SimpleCommands` backs **24 backlog rows in 12 submenus and 14 groups**. No other class
is close — the next spans 5. The largest *group* in the queue is 21 rows; the largest *class* is
scattered across fourteen of them, so a ticket that took the biggest group would transcribe a
fraction of one file and leave thirteen groups holding the rest.

ADR 0014:144 already recorded *"`SimpleCommands`' 26 rows lie in 13 submenus"* and the inventory
confirms it exactly; the difference between 13 submenus and 14 groups is the tier split, and
between 26 rows and 24 is two rows that already run.

That is [SimpleCommands as one owned module, ahead of any submenu ticket](https://github.com/aseeber/PyFiji/issues/147)'s
justification arriving as data rather than as a memory. The pane prints, for every group, which
other groups hold one of its classes: **61 of the 77 groups share a class with another**, and the
list is not truncated — a cap here would read as *"these are the overlaps"* when it meant *"these
are the first few"*, and the whole pane exists because a partial reading of this data was believed
four times.

Two hub-shaped clusters are worth naming because a ticket will hit them:

- **The `SimpleCommands` cluster**: `Edit ▸ Options`, `File ▸ Import`, `File ▸ Show Folder`,
  `Help ▸ Examples`, `Help ▸ About Plugins`, `Image`, `Image ▸ Color`, `Image ▸ Stacks`,
  `Image ▸ Stacks ▸ Tools `, `Image ▸ Transform`, `Plugins ▸ Macros`, `Plugins ▸ Utilities` —
  thirteen or fourteen groups that appear unrelated on the submenu graph and share one file.
- **The selection cluster**: `Edit ▸ Selection` at both tiers, `Image ▸ Overlay` at both, and the
  ROI popup, on `ij.plugin.Selection` and `ij.plugin.OverlayCommands`.

And this is only the **`klass`** graph. [#146](https://github.com/aseeber/PyFiji/issues/146)
measured that `klass` is the class the *menu* names and that 121 of the 424 rows hand the work to
another one, so resolving hand-off targets may merge groups this table still shows as distinct.
That resolution is [The ticket unit: one submenu at one tier, or one
class](https://github.com/aseeber/PyFiji/issues/142)'s, which now has a computed table to decide
against.

## 7. Verification

- **4231 passed, 5 skipped**, up from 4227: two new tests in `tests/test_command_registry.py`
  and two in `tests/test_menus.py`, plus the ratchets that moved.
- **14 mutants over the new decisions: 13 killed, 1 survivor triaged as equivalent.** The
  survivor is `is_built(entry[0], command)` versus `row["label"]`: 103 of the 527 rows draw a
  label that is not their action command — the 15 `Open Recent` paths and the 85
  `Help ▸ Examples` rungs among them — and not one of the 103 is in the command table at all, so
  both spellings produce identical output. `command` is kept because it is the key `register` was
  given; the equivalence is named in the code rather than asserted, which is `CONTEXT.md`'s
  thirty-ninth caution.
  - The mutation pass is also what **corrected** that line: it was `row["label"]` first, and
    tracing why the mutant survived is what showed that `command` is the right key.
- `claim_audit`, `command_survey`, `redaction_sweep`, `tracked_size` all `--check` exit 0.

## 8. What this does not decide

- **Which unit the long tail is ticketed in.** 77 groups is what the submenu-at-a-tier unit
  yields; whether that is the unit is [#142](https://github.com/aseeber/PyFiji/issues/142)'s, and
  §6 is the evidence it was missing.
- **Which group is first.** The queue is ranked by size, which is not the same as ranked by value.
- **The 78 rows the reference saw move nothing.** Each is either a true no-op or a gap in the
  instrument, and `pane_tier` has said so since #43. The backlog pane carries the flag per row so
  a group can be seen to be cheaper than its size suggests; it does not resolve one of them.
- **Whether a per-*gesture* arm is ever a ticket's subject.** §4 names the four that exist and
  shows the instrument cannot key on them. Nothing needs it yet.

## 9. The `(no reference row)` line of §1's table was spurious, all five of it (#165)

From [backlog_rows joins the reference on label, so three popup rows read as having no reference
row](https://github.com/aseeber/PyFiji/issues/165). §1's tier table has one line nothing backs,
and it is the line that makes the strongest claim: `(no reference row)` reads as *"nobody has ever
driven this row"*, against `(not measured)`'s *"driven, and the outcome column says why it could
not be tiered"*. `CONTEXT.md`'s fifteenth caution is that the two absences are different facts.

**Three of the five were the ROI popup and were never true.** `backlog_rows` joined both
references on the row's own **label**, and a popup item's label is not its command's label:
`ImageCanvas.addRoiPopupMenu` writes `addPopupItem("Add to Overlay", "Add Selection...")`, so the
label a user reads and the command `Executer` receives are two different strings. All three
commands were measured, and two of the three had moved something —
`roi-popup.tsv`'s `at_path` column has held the join since #104.

**The other two were the scope floor and left with [#151](https://github.com/aseeber/PyFiji/issues/151).**
`Edit ▸ Options ▸ Memory & Threads...` and `Plugins ▸ Compile and Run...` are the two rows
`IJ_Props.txt` gives `ij.plugin.*` classes and the install retargets to `sc.fiji.compat`, so they
are the plugin arm's and not this map's. The reference genuinely has no line for either, which is
why they were the honest half of the five — and they are out of the population rather than in it.

So the count is **0**, and `--check` now asserts the ROI popup's join is *total* rather than
letting a row fall back to a path no reference has. Two figures here move with it and one does not:

| | #141 | #165 |
| --- | --- | --- |
| groups | 77 | **71** (73 after #151, 72 after #158) |
| `(no reference row)` rows | 5 | **0** |
| backlog rows | 370 | 352 — **unchanged by #165** |

The last line is the shape of this cause and the only one of the five ways `BACKLOG_GROUPS` has
moved with that signature: **no row left the backlog.** Three rows changed tier and the group they
were keyed under stopped existing, so a queue line disappeared without any work being done — and
it was the one line in the queue no session could have picked up, since it named no class.

**And the same join was silently wrong on twelve more rows**, which is the half worth keeping a
ratchet on. `Plugins ▸ Utilities ▸ Search...`, `Plugins ▸ New ▸ Plugin` and ten like them took
their `klass`, `arg` and `iface` from the *other* row of a label pair — the inventory holds 32
labels at more than one path, 42 rows in all, `Sphere` at five of them. It cost nothing, and a
thirteenth pair that was two different commands would have put a wrong class in the ticket queue
with nothing to notice it — so `test_the_label_join_is_still_wrong_on_twelve_rows_and_now_costs_four`
asserts the classes agree rather than asserting the count.

**It stopped costing nothing at [#169](https://github.com/aseeber/PyFiji/issues/169), which is
what that ratchet was for.** `command_survey.kind_of` reads the key a click *sends* now —
`getActionCommand()`, which for the 85 `Help ▸ Examples` rows is a filename — and `action` is
the one column the inventory did not copy off the other row's label. So the four still agree
on `klass`, `arg` and `iface` and no longer agree on whether there is ij1 source behind the
row. The eight `<popup>` twins still agree on everything, because they really are one command
at two paths.

**But the twelve are two kinds of inert, and only eight of them are inert for a good reason.**
Eight are a menu-bar row and its `<popup>` twin — genuinely one command at two paths, so the
agreement is a fact about Fiji. The other four are `Plugins ▸ New ▸ Plugin` and its three
siblings, and they agree because the *asset* made the same mistake: `command-inventory.tsv`'s
`entry` column is `Menus.getCommands().get(label)`, so `Help ▸ Examples ▸ Java ▸ Plugin` — whose
action command is the filename `My_Plugin.java` and which has no table entry at all — carries
`ij.plugin.NewPlugin("plugin")` and the props key `new_05 Plugin,...` borrowed off the other row's
label. Two files, one defect, and the second one's agreement is what made the first one's look
harmless. That is [#169](https://github.com/aseeber/PyFiji/issues/169), whose population is
**six** rows rather than the two it names: these four plus the two `Plasma Cloud` rungs it found.
The split is asserted so the four stop counting as evidence of harmlessness once #169 lands.

**The general form is cheap and this repo can run it anywhere:** a join key is not a key because
it is unique in the file you tested it on. The label is unique in `command-effects.tsv` — 424
labels for 424 rows — and is not in `command-inventory.tsv` beside it, and one function joined
both on it. `len(set(keys)) == len(rows)` per file per key costs nothing and is what the population
study above had to be done by hand to find.
