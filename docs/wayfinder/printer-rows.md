# Two rows, two names, and one row that refuses in two places

`ij.plugin.filter.Printer` backs two rows — `File ▸ Page Setup...` and `File ▸ Print...` — and
[#308](https://github.com/aseeber/PyFiji/issues/308) is the ticket for both. Both refuse, and
**both names are new**: `GenericDialog.enableYesNoCancel` and `java.awt.print.PrinterJob`. Two
names for two rows, where #328 paid one name for ten rows, #324 two for five, and #325 and #302
none for two apiece — and the reason is not that the class is hard. It is 154 lines and every
statement of `pageSetup` is transcribed in `ij1/printer.py`. It is that **nothing else in the
backlog reaches either mechanism**, so neither name could have been declared by an earlier ticket.

No Fiji was launched, nothing was captured and no reference was built. Four committed assets held
everything either row needed: `command-effects.tsv:88-89`, the four `options-census` files,
`outside-the-jvm.tsv:52-53` and `macro-fork.tsv:88`.

**The finding is that `Page Setup...` refuses in two different places and which one you get
depends on whether an image is open.** Both are reachable from the same method and neither is the
other's consequence — section 3.

## 1. What the reference said before anything was transcribed

| label | arg | tier | outcome | what the cell holds |
| --- | --- | --- | --- | --- |
| `Page Setup...` | `setup` | invariant | `OK` | **nothing** — `obs` and `after` are both `-` on both specimens |
| `Print...` | `print` | (not measured) | `NOT RUN` | nothing — `excluded()`, with its reason carried as data |

`Page Setup...` ran on both specimens in 5 ms and 4 ms and **moved no watched key**, which is why
it has an entry in `empty-cells.tsv` under *instrument gap / unwatched subsystem* rather than a
row of before-and-after digests. Its whole product is seven private statics, and section 2 is the
instrument that did see them.

Both of `Page Setup...`' preconditions carry an open image (`img=64x64x17:8bit` and
`img=96x64x16:16bit`) and an area selection (`roi=32,32,16,16`). **That is what decides which of
this row's two refusals it is filed under**, and it is a reading of the measurement rather than of
the source: `Printer.java:47` tests `imp!=null`, and the reference never took the other arm.

`Print...` has no cell at all, and `tools/empty_cells.py` carries `excluded()`'s reason so the
blank can never be read as a measured nothing: *"`IJ.macroRunning()` bypasses the print dialog
(`Printer.java:73`), so this door submits a job a click would let you cancel; and its native save
dialog is not a `java.awt.Window`, so the dismisser cannot see it."* The observed run also never
returned — a print-to-PDF driver's *Save Print Output As* window is the one modal surface the
effect instrument cannot reach. ADR 0014 names it as one of four rows irreducible **for the
instrument**, which `the-scope-floor.md` §5 separates from unbuildable.

## 2. The seven statics are the whole of `Page Setup...`' product

`options-census` measured them by reflection in all four launches, and they are the one place in
this class where a transcription and a measurement can be checked against each other:

| arm | `printer` reading |
| --- | --- |
| before either | `sc=100/bd=0/ct=1/lb=0/ps=0/rt=0/as=0` |
| bare (`pristine`) | `ct=1>0` — `center` alone, true to false |
| armed (`armed`) | `sc=50/bd=1/ct=1/lb=1/ps=1/rt=1/as=1` |

`ij1/printer.py`'s initialisers are `Printer.java:13-19` and they agree with the *before* row
term for term. `fontSize` is an eighth static this row never touches; its three readers are all in
the `Printable` callback.

**`center` is the one that moves on a bare arm**, and `docs/wayfinder/static-writers.tsv:12` is
the finding that follows: ij1 has no reset for it, so the row leaks its history over the 337 rows
the reference's walk visits after it. `reset()` in `ij1/printer.py` is not ij1's and exists for
the tests' sake alone.

**PyFiji writes none of the seven**, and that is not a shortfall to be apologised for: every
assignment in `pageSetup` is below the `wasCanceled` guard at `:50-51`, which is below both
raises. `tests/test_printer.py::test_neither_arm_writes_a_static` is the assertion.

## 3. One row, two refusals, and the widget makes the geometry worse

`pageSetup` reads the current image at `:35`, builds the dialog at `:38-46`, and then:

| state | statement | what stops it |
| --- | --- | --- |
| an image is open | `:47-48` | `gd.enableYesNoCancel(" OK ", "Print")` — PyFiji's `GenericDialog` has no such method |
| no image is open | `:49` | `gd.showDialog()` → `generic_dialog.arrange_grid` cannot place a spanning cell |

Both are live and both are asserted. The row is filed under the first for §1's reason.

**Paying `enableYesNoCancel` would not make this row work.** The dialog it finishes cannot be laid
out at either font PyFiji can measure:

| measurer | first spanning cell to overflow | needs / has |
| --- | --- | --- |
| ij1's own advances, `Dialog 12` | `Center on page` | 124 / 107 px |
| 7 px per character | `Draw border` | 116 / 115 px |
| 0 px for every string | **none — it lays out at 52x199** |  |

The two columns come from one widget: `addNumericField("Scale:", scaling, 0, 3, "%")` gives
column 0 a 48 px `Scale:` label and column 1 a 59 px panel — a `TextField` that
`GenericDialog.java:184` narrows from three columns to one, plus a `" %"` label. Every checkbox
spans both and carries `addCheckbox`'s own 20 px left inset.

**And the widget would make it worse rather than better.** `enableYesNoCancel(String,String)` does
two things (`GenericDialog.java:1140-1144`): `okay.setLabel(yesLabel)` relabels OK from `"  OK  "`
to `" OK "`, and `no = new Button(noLabel)` adds `Print` between OK and Cancel (`:1535`). Measured
at `Dialog 12`:

| button row | width | over the 107 px of columns by |
| --- | --- | --- |
| PyFiji's `"  OK  "` + `Cancel` | 111 px | 4 |
| ij1's `" OK "` + `Print` + `Cancel` | 149 px | 42 |

So the button panel is over the line whichever row it gets — and **that is the cell
`arrange_grid`'s own struck-through sentence chose as its example**: *"Nothing measured reaches
that — the button panel is 111 px inside a 226 px span."* #324 struck the first half; this row
strikes the example, on the very next dialog.

### The zero measurer is the boundary of a claim three files were making

`Page Setup...` is the **fifth** row to reach `arrange_grid`'s raise and the first whose dialog a
zero-width measurer places. The other four:

| row | under a zero measurer |
| --- | --- |
| `Image ▸ Overlay ▸ Add Selection...` (#288) | refuses — a `Label` needing 34 px over two 0 px columns |
| `Process ▸ FFT ▸ FFT Options...` (#324) | refuses — the same shape |
| `Edit ▸ Options ▸ Plots...` (#325) | refuses — `Draw ticks` on a 20 px left inset, 39 against 38 |
| `Edit ▸ Options ▸ Roi Defaults...` (#302) | refuses — a `Label` needing 64 px over 42 |

Each of those tickets wrote *"the verdict does not depend on the measurer"*. That was a claim about
four dialogs and not about the raise, and it stops here: the four all have a spanning cell carried
over the line by an inset or by a zero-width column, and this one has neither — strings are the
whole of its overflow. #302's one-pixel margin was the warning; this is the row that spends it.
The honest form is now *four dialogs refuse under every measurer and a fifth refuses under the two
that measure text*.

`tests/test_printer.py::test_the_other_four_rows_still_refuse_under_the_zero_measurer` builds all
four from their own modules, so the superlative is checked against the population rather than
asserted about it.

## 4. The `Print` button on one row's dialog is the other row

`:63-66` is `if (!gd.wasOKed() && imp!=null) { this.imp = imp; print(imp); }`. So this class's two
mechanisms are one call apart, and `outside-the-jvm.tsv:52` is the reading that says the reference
never crossed it: `wasOKed()` is `return wasOKed || macro` (`GenericDialog.java:1183-1185`), so the
macro door OKs the dialog and the printer is never touched on the measured arm.

That edge is also why `mechanism_reach` reads **two** rows for `java.awt.print.PrinterJob` rather
than one, and why it is the fourth member of that tool's `NARROW` — the first to arrive as two
*arms* rather than one branch with two labels. It does not owe `partial > guarded`: all three
readings are 420 of 422.

`:72` is worth a glance for what it says about the class's history: `//pj.pageDialog(pj.defaultPage());`,
ij1's own commented-out call to the *page* dialog from inside the *print* row. Somebody decided
this class would have two menu entries rather than one dialog with a Print button, and left both
routes in.

## 5. Why `Print...` is a mechanism and not a ruling

`the-scope-floor.md` §2 settled this before this ticket existed, and its answer is *buildable*:
*"`filter/Printer` (`File ▸ Print...`) is buildable. `QPrinter` exists."* §5 separates it from the
thing it is easily confused with — one of ADR 0014's four rows the effect reference cannot drive,
which is a property of the instrument. So `executer.NO_FAITHFUL_FORM` is the wrong table and
`MECHANISM_GAPS` is the right one.

`java.awt.print` is named by exactly one class in the pinned 1.54p tree and it is this one, which
is `the-scope-floor.md` §2's grep re-run on its own. That makes the name the **second** in the
vocabulary whose mechanism is not ij1's, after `GridBagLayout's column-growth pass` — and
`mechanism_reach.SITES` sites the two in opposite directions. There the substitute is a *call*
(`GenericDialog.addCheckbox`) reached by dialogs the mechanism does not block; here it is the ij1
method whose own body is the subsystem (`Printer.print`), reached by this class's two rows and by
nothing else.

## 6. What #308 left behind

* **The `Printable` callback (`:82-152`) is not transcribed**, and it is two steps below the
  refusal. Whoever builds it needs ~~`ImagePlus.flatten` (`:89`, a declared mechanism since
  #288)~~ — built by [#526](https://github.com/aseeber/PyFiji/issues/526) and the row did not
  move, which is what *two steps below the refusal* means when it comes true — an
  `ij.plugin.ImageProperties` (`:117-119`, which has no module here), and a
  `java.awt.PageFormat` — the same AWT absence as the job.
* **`:92-94` is an indentation bug and it is ij1's.** `ip = ip.crop()` is *not* inside the
  `if (printSelection && roi!=null && roi.isArea())` above it, so `Print...` crops on every image
  with an area selection whether or not *Selection only* is ticked. Written down so that whoever
  builds the callback copies the behaviour rather than the indentation;
  `tests/test_printer.py::test_the_indentation_bug_is_ij1s_and_is_written_down` reads it out of
  ij1's source rather than out of a sentence.
* **`GenericDialog.wasOKed` is a named absence.** It is one line and it is below both raises, so
  building it would be a line that does nothing while its name claims a mechanism.
* **`transcribes` cannot see a method PyFiji renamed.** `ij1/printer.py` calls `print(ImagePlus)`
  `print_image`, because ij1's two `print` overloads have no Python spelling and the name is a
  builtin besides — so `claim_audit.owed_by_a_prose_ruling` gains `Printer.pageSetup` and not
  `Printer.print`, although both are cited the same way in the two sentences.
  `tests/test_claim_audit.py`'s census is where that is recorded, as one measured instance and no
  claim about how many others there are.
