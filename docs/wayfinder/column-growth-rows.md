# `GridBagLayout's column-growth pass`: seven labels, and ij1 lays out none of them

[#502](https://github.com/aseeber/PyFiji/issues/502). No Fiji was launched, no lock was
taken, and nothing in `build/` was re-derived except
[`mechanism-reach.tsv`](mechanism-reach.tsv).

The ticket asked *whether ij1 lays any of them out on the arm the reference took*. The
answer is **no, for all seven**, and that single fact is worth more than the layout pass it
was asked about: a mechanism entry that gated seven labels gated **no committed cell**, and
four of the seven were refusing at a `_refuse` call standing on a statement that works.

---

## 0. The ruling, in one paragraph

`GenericDialog.showDialog()` under macro options is `dispose(); return;`
(`GenericDialog.java:1509-1512`), and `src/pyfiji/ij1/generic_dialog.py:2135-2137` is that
arm transcribed. `tools/command_effects.js:2334` drives **every** row through
`IJ.run(label, options)` with `OPTIONS = "path=" + W + "/o.tif"` (`:517`), which sets the
thread's macro options — so no cell in `command-effects.tsv` was ever taken on a path that
calls `pack()`. The growth pass is a wall in front of a **click**. It is a real wall,
`arrange_grid`'s six-dialog reading is unchanged, and it is not what any of these seven rows
was waiting on.

`report_mechanism_queue`'s published meaning is the test, in its own words: *one label here
is one label that runs the day that mechanism lands*. For all seven, that number was zero.

---

## 1. What was measured, and how

Each of the seven labels was registered to its real command and driven through
`executer.run(label)` on a `Run$_`-named thread with `macro.set_options("path=<tmp>/o.tif",
thread)` — the two-argument form, because the one-argument form treats `""` as *no macro*
(`ij1/macro.py:130-152`, `Macro.java:97-112`) and the sweep's own string is not empty.
`command_survey.precondition` staged both ADR 0014 specimens first. Where a row refused, the
module's own `_refuse` was then silenced and the row re-driven, to find what is actually
behind it.

| label | where its macro arm stops | verdict |
|---|---|---|
| `FFT Options...` | nowhere — runs to `FFT.run:56` | **runs** |
| `Reduce Dimensionality...` | `HyperStackReducer.run:34`, ij1's own guard | **runs** |
| `Page Setup...` | `_refuse("setup")` on `:48` → removed, then `:50-66` untranscribed | **runs** (transcribed here) |
| `Plots...` | `_refuse("set")` on `:69-71` → removed, then `:73-111` untranscribed | **runs** (transcribed here) |
| `Set Measurements...` | `_refuse("set")`; `doSetDialog:149-231` is one line | `an unbuilt arm` |
| `Analyze Particles...` | `showDialog:360`, then `ANALYSIS_ABSENT` in `run(ip)` | `an unbuilt arm` |
| `Roi Defaults...` | ~~`dialogItemChanged:50-51`, the toolbar repaint~~ nowhere — runs to `:69` | ~~`Toolbar.repaintTool`~~ **runs** (#539, §10) |

---

## 2. The four `_refuse` sites #378 left standing

[#378](https://github.com/aseeber/PyFiji/issues/378) built
`GenericDialog.addCheckboxGroup` and `GenericDialog.enableYesNoCancel` — the first two names
`MECHANISM_NAMES` retired for being paid — and re-aimed four refusal sentences at the layout
below them. **It did not move the four `_refuse` calls.** Each went on raising at the
statement the retired widget had been:

    ij1/printer.py:406            `_refuse("setup")`  stood on `:48`, enableYesNoCancel
    ij1/profiler.py:326           `_refuse("set")`    stood on `:69-71`, addCheckboxGroup
    ij1/analyzer.py:694           `_refuse("set")`    stands in for the whole method
    ij1/particle_analyzer.py:479  the raise           stands on `:360`, addCheckboxGroup

Two of them are the sharp cases, because the statement under the refusal is built *and* the
reason given for it is unreachable. `Printer.pageSetup` is the sharper of the two: lifting
the refusal ran the method straight through `enableYesNoCancel` and `showDialog` into an
`AssertionError` the module had written as a guard against the impossible —

    "Printer.pageSetup reached :50 with a laid-out dialog: GenericDialog has gained
     enableYesNoCancel or arrange_grid has gained the growth pass"

— whose premise was false. It had reached `:50` with **no** laid-out dialog, because the
macro arm never asks for one. A guard whose condition cannot distinguish the event it is
about from the event that actually happens is a guard pointing at the wrong thing, and this
one was two statements from a transcription nobody had written.

---

## 3. The two that needed nothing at all

**`FFT Options...`** is the plainest finding in the ticket: `fft.NOT_TRANSCRIBED["options"]`
had **no caller**. `grep -n '_refuse("options")' src/pyfiji/ij1/fft.py` returns nothing. The
sentence's only reader was `MENU_GAPS`, so the row refused because the registry was told to
and for no other reason. `FFT.show_dialog` is `:485-524` whole; under macro options the six
`getNextBoolean`s read a string with none of their keys in it, `i_do_fft` is false, and `run`
returns at `:56`. That **is** `command-effects.tsv:319`, `-` on both specimens.

**`Reduce Dimensionality...`** refuses above the dialog, in ij1:

    if (!imp.isHyperStack() && imp.getNChannels()==1) {
        IJ.error("Reducer", "HyperStack required");
        return;                                        // :34
    }

and `showDialog` is at `:44`. Both committed specimens are plain z-stacks. The dialog is
still one `arrange_grid` cannot lay out — 34 px against 0 under a zero-width measurer, from
the insets alone — and that costs a **click on a hyperstack**, which is not what `MENU_GAPS`
records.

`tests/test_hyperstack_rows.py`'s cell assertion was also strengthened on the way past: it
had driven `HyperStackReducer().run("")` directly, because the registry refused above the
guard, and it now goes through `executer.run` and checks all three terms the cell carries —
the log line, `macro.aborted()`, and the `threw=java.lang.RuntimeException: Macro canceled`
the cell records. `wins=Results>Results|Log` stays unasserted and unreproducible: `IJ.error`
appends to `IJ.logs` and PyFiji has no Log *window* (`ui/main_window.py:881-885`).

---

## 4. The two tails that were never written

`Printer.pageSetup:50-66` and `Profiler.doOptions:73-111` are statics being written and
nothing else. Both are transcribed here.

**`Printer.pageSetup:50-66`** is nine statements. The one worth reading is `:57-60`'s
`else`: a dialog with no `Selection only` checkbox writes `printSelection = false` rather
than leaving the static alone, so `Page Setup...` on an image with no area selection
**clears** a setting an earlier click made. `:63-66`'s `print(imp)` is guarded by
`!gd.wasOKed()`, and `wasOKed()` is `wasOKed || macro` (`GenericDialog.java:1183-1185`), so
the macro arm never takes it — `java.awt.print.PrinterJob` stays one call away on the arm
nobody measured, which is exactly what `outside-the-jvm.tsv:52` said.

**`Profiler.doOptions:73-111`** is eleven settings, and three of them are clamped in three
different places: `w` and `h` against `Plot.MIN_FRAMEWIDTH`/`MIN_FRAMEHEIGHT` into locals
(`:78-79`), and `fontSize` not here at all —
`PlotWindow.setDefaultFontSize` applies its own floor of 9 (`:921`). So a `Width:` of 1
leaves 160 in the static and a `Font size:` of 1 leaves 9, by two different routes, and the
route a reader expects to be this method's is the one that is not.

`invalidNumber()` guards **three** writes and not the other eight (`:81-84`), so a `Width:`
that will not parse leaves width, height and font size alone while every checkbox below
still takes effect.

Both rows' cells are `-`, so neither is graded by a digest: the oracle is the statics, and
for `Plots...` the two ij1 was *measured* moving — `PlotWindow.noTicks` at `:86` and
`PlotWindow.interpolate` at `:96`, recorded in `static-writers.tsv` row 13 from a running
Fiji — are now reproduced. Nine of the eleven do not move, which is why the cell being empty
is consistent with the row doing its whole job and why `static-writers.tsv` was the only
thing that could ever have said so.

Three setters were added to `ij1/plot_window.py` (`set_plot_width`, `set_plot_height`,
`set_auto_close`). ij1 has none — `Profiler` assigns the public statics directly — and they
exist here for one reason: the fields are private because they are lazy, and a caller
writing `_plot_width` without the load would satisfy `_loaded`'s `is None` test and strand
`_plot_height`, `_default_font_size` and `_auto_close` *unread for the life of the process*.
`set_default_font_size` already had to call `_loaded()` for the same reason.

---

## 5. The three that stay, and the three different reasons

**`Set Measurements...`** and **`Analyze Particles...`** are `an unbuilt arm`:
`executer.MECHANISM_GAPS`' own rule is *a label lands here when its own arm is built and a
mechanism is the only thing left*, and for both the arm is not built. `doSetDialog:149-231`
is one `_refuse` line; `ParticleAnalyzer.showDialog` stops at `:360` and `run(ip)` refuses on
`ANALYSIS_ABSENT` below that. `ij1/particle_analyzer.py` declares `BUILT_LABELS = ()`,
which is `ij1/avi_writer.py:853-861`'s shape and is required: `executer.is_built` answers
`True` for a one-label module without it, and the row would read as running — #141's eleven
rows exactly.

> **[#564](https://github.com/aseeber/PyFiji/issues/564) built the second of those two**, so
> `Analyze Particles...` is `runs` and `ANALYSIS_ABSENT` is retired. It becomes the
> **eleventh** dialog in `generic_dialog.arrange_grid`'s own list rather than leaving this
> document: the 5×2 grid still overflows its columns, so a *click* reaches the raise and the
> macro arm the cell was measured on returns above it. That is this document's ruling
> applied to a row it was written about — *the growth pass is a wall in front of a click* —
> and the first time one of these seven has moved to `runs` **while still reaching the
> raise**. `particle-rows.md` §5 carries the three measurers' figures.

**`Roi Defaults...`** ~~is the one that keeps a mechanism~~ *was* the one that kept a
mechanism, until [#539](https://github.com/aseeber/PyFiji/issues/539) built
`Toolbar.repaintTool` — §10. The paragraph below is the state it was filed in, and it is the
sharp case. Its two
arms hit two different walls: a click cannot draw the dialog (`arrange_grid`'s fourth, over
by one pixel on ij1's own advances), and the macro arm reaches `dialogItemChanged`, whose
third statement is `Toolbar.repaintTool(POINT)` and `(WAND)` (`RoiDefaultsDialog.java:50-51`).
`MENU_GAPS` holds one sentence and the queue's own definition decides which: landing the
growth pass leaves this row where it is, and landing the toolbar repaint lets its measured
arm finish.

**And this row must keep a registry refusal**, which is why it could not simply be
re-measured and released. `GenericDialog.notifyListeners` catches a listener's exception,
beeps and logs it (`GenericDialog.java:1859-1863`) — transcribed, because a modal dialog over
the input is worse than a logged error. So without the `MENU_GAPS` entry the click
*succeeds*: it writes `Roi.defaultColor`, logs an error nobody reads, and leaves the stroke
width, the group and the group names unwritten. A row that under-performs silently is worse
than one that refuses (ADR 0018 §2).

---

## 6. What the ruling cost, counted where it is counted

`tools/silent_arms.py`'s `ROW_EXPOSURE` is *rows on a named-absence module with no entry in
`MECHANISM_GAPS` or `OPEN_SAMPLES_GAPS`* — the bound on rows drawn without a mark whose click
might raise. It goes **135 → 141**, the largest rise it has recorded, and the ticket argued
for it: the queue fell by six labels and this rose by six rows, in one commit, which is the
first time the two figures have moved by the same number in opposite directions.

That trade is the whole of the disagreement with #324, which ruled the other way in as many
words (`ij1/fft.py`'s header carries the overturned paragraph). Three things decided it:

1. **The tree never held the rule.** `Image ▸ Overlay ▸ Add Selection...` reaches the
   identical `arrange_grid` raise and is in `overlay_commands.BUILT_LABELS`
   ([#288](https://github.com/aseeber/PyFiji/issues/288)); `Image ▸ Stacks ▸ Reslice [/]...`
   reaches it and **runs**, in [#386](https://github.com/aseeber/PyFiji/issues/386)'s own
   words — *"the human click is stopped one module away by `generic_dialog.layout`'s
   GridBagLayout column-growth refusal"*. Three rows, one wall, two verdicts, and the
   deciding fact was which ticket wrote a sentence down.
2. **The bucket said something false.** See §0.
3. **The exposure has its own instrument.** Hiding it in a queue that means something else
   measures nothing; `ROW_EXPOSURE` measures it.

The informative question that bound exists to ask — *can what a module declares absent fire
on the arm its row is graded by?* — is **no** for all six departing rows on their committed
cells, and **yes** for four of them on a human click. That asymmetry is what the number now
carries. (The question is phrased around the marker rather than with it:
`tools/silent_arms.py` may not spell its own `INLINE_MARKER`, and a concurrent iteration
caught the first draft of its `ROW_EXPOSURE` paragraph doing exactly that — the self-hit trap
`prose_pins` and `range_citations` each walked into, caught here before the commit rather
than by it.)

---

## 7. The vocabulary: a swap, which is a fifth shape

`command_survey.MECHANISM_NAMES` holds at **43** with both terms moving:
`GridBagLayout's column-growth pass` retired, `Toolbar.repaintTool` declared.

It is the first name this table has retired for **naming nothing**. #378's two left because
the mechanism landed, which is the opposite event and the only kind the retirement rule
anticipated. Nothing was built for this one.

`docs/wayfinder/mechanism-reach.tsv` is re-derived at 43 × 6, **six rows out and six in**,
every one of the surviving 252 byte-identical — the first re-derivation of that asset that is
a swap rather than a rename, a retirement, a growth or a shrink. The two readings are worth
putting side by side:

    GridBagLayout's column-growth pass   name 322/100   guarded 421/1   sealed 368/54
    Toolbar.repaintTool                  name  92/330   guarded 421/1   sealed 337/85

The `name` reading **inverts**, and that is the substitution the retired entry was apologised
for being. Its site was `GenericDialog.addCheckbox`, chosen because `java.awt.GridBagLayout`
has no node in ij1's class graph at all — so the *word* `GridBagLayout` appears in 100 of 422
files while the method it stood in for appears in none. The arriving one is a real
`ij.gui.Toolbar` method. The entry that reads as broader is the one whose site is honest.

---

## 8. The figures

| figure | before | after |
|---|---|---|
| mechanism queue (labels) | 119 | **113** |
| `len(MECHANISM_NAMES)` | 43 | 43 (one out, one in) |
| `runs` | 262 | **266** |
| `NeedsMechanism` | 121 | **115** |
| `an unbuilt arm` | 7 | **9** |
| `BACKLOG_ROWS` | 160 | **156** |
| `BACKLOG_GROUPS` | 51 | **50** (`Process > FFT @ invariant`) |
| `TICKETS` / `_BY_CLASS` / `_BY_SUBMENU` | 52 / 31 / 21 | **51 / 30 / 21** |
| `silent_arms.ROW_EXPOSURE` | 135 | **141** |
| `mechanism-reach.tsv` | 43 × 6 | 43 × 6, 6 out 6 in |
| `port_barrier` | unmoved | unmoved |

`TICKETS_BY_SUBMENU` is unmoved a **twentieth** consecutive time. The one class ticket that
leaves does so by **dissolving**: `ij.plugin.filter.Printer` had two backlog rows at two
tiers and ADR 0014:141's spanning clause keyed it by class; `Page Setup...` runs now, the
clause stops applying, and `Print...` falls into the `File` submenu ticket that was already
there. Nothing was discharged — a row that still needs `java.awt.print.PrinterJob` is in
exactly the state it was in, under a different key.

`port_barrier`'s three pins do not move, which is the arithmetic a reader would not predict:
four rows started running and the number of `raise NotTranscribed` sites in the tree is
unchanged. Two of the four needed no code at all, and the two tails that were written
replaced a `_refuse` each with statements — one refusal out and one refusal's worth of
transcription in, twice, netting zero.

---

## 9. What this leaves for somebody

* **`Set Measurements...` is one method from running.** `Analyzer.doSetDialog:149-231` has
  no mechanism in it — `tests/test_analyzer.py` already asserts that every call it makes is
  one `ij1/generic_dialog.py` has, and `WindowManager.get_id_list`/`get_image` were built for
  it. What is missing is the transcription, `setOptions(gd)` included. Its cell is `-`, so
  the oracle would be `Analyzer.systemMeasurements` and the precision field.
* **`Analyze Particles...` is not**, and `ANALYSIS_ABSENT` says why in full.
* **`ANALYSIS_ABSENT`'s own comment is now half-stale.** It says it is not a declared
  mechanism because *"no click reaches it, because the dialog in `setup` refuses first"* —
  still true, and the reason it gives has changed shape: the dialog refuses at `showDialog`
  rather than at a queue entry. Worth a sentence from whoever builds `showDialog`'s tail.
* **The four dialogs a click still cannot draw are unchanged**, and closing that wants a
  measured dialog geometry no committed reference has. `arrange_grid`'s docstring is the
  list and the three measurers are in `tests/test_{fft,profiler,printer,roi_defaults}.py`.
  It is now a ticket about **drawing dialogs** and not about any row's cell, which is the
  honest form of it.

---

## 10. The seventh row, paid — [#539](https://github.com/aseeber/PyFiji/issues/539)

`Roi Defaults...` **runs.** It was the one of #502's seven labels that kept a registry
refusal, and §5 above is where the argument for keeping it is written: without one, a click
writes `Roi.defaultColor`, `notifyListeners` swallows the raise into a log line nobody reads,
and the row reports success with three of four settings unwritten. That argument held for
exactly as long as the listener raised.

**What `Toolbar.repaintTool` turned out to be.** The refusal sentence described the obstacle
as *"`ui/toolbar.py` repaints the whole strip from `paintEvent` with no per-tool region for a
repaint to name"*. That sentence is still true of `paintEvent` and was never the obstacle:
Qt clips a paint to the region it schedules, so a whole-strip painter under a one-button clip
writes one button. The missing thing was the **request**, and the sentence was looking at the
painter. The price:

    ij1/toolbar.py   three ("C", ROI_COLOR) tuples -> ("C", "ROI"), resolved in `_icon`
                     beside ("C", "FG") and ("C", None), which have been sentinels since
                     the dropper was drawn
                     `tool_index`, ij1's `toolIndex` switch (Toolbar.java:1084-1103)
                     `repaint_listener` / `get_instance` / `repaint_tool`
    ui/toolbar.py    `repaint_button`, one `self.update(QRect(...))`, installed in the
                     constructor where ij1 does `instance = this` (Toolbar.java:142)

`roi.set_color`'s docstring had predicted that shape in as many words since #302 — *"what is
wanted is `("C", "ROI")` beside them plus a repaint hook, and not a rebuild of the tables"* —
and the only thing this landing adds to the prediction is the clip.

**The divergence that is left.** ij1 paints *immediately*, on a `Graphics` AWT hands out for
a live component at any moment; Qt schedules. Same pixels, different instant, and nothing in
this port can observe the difference — `tests/test_toolbar_vs_fiji.py` grades the strip and
not the moment it was drawn.

**The row's one unbuilt arm.** `dialogItemChanged:58`'s `Roi.setDefaultGroup` sets a colour
as well as a number (`Roi.java:1814`), and `getGroupColor` above group 0 is the Glasbey LUT
out of the install's `luts/` directory — declared absent since #302 and still declined, now
on ADR 0017's line alone. It is unreachable from the row's own defaults: `default_group`
starts at 0 and `:57`'s `group != currentGroup` sends an unchanged group down the rename arm,
which is the arm the committed cell was measured on and the arm a click takes.

**And `:63` reads the widget, so a macro cannot rename a group through this row at all.**
`nameField.getText()`, not `getNextString`; `showDialog` under macro options is `dispose()`
and nothing else (`GenericDialog.java:1509-1512`), so no options string ever reaches a
`TextField`. `docs/wayfinder/empty-cells.tsv`'s asked-for re-drive for this row —
*"`group=1 name=foo`"* — would therefore not have written a name, and that is a correction to
a re-drive nobody has run rather than to one somebody has.

### The figures

| pin | before | after | why |
|---|---|---|---|
| mechanism queue | 71 | 70 | one label |
| `MECHANISM_NAMES` | 33 | 32 | `Toolbar.repaintTool` retired, **because the mechanism landed** |
| `mechanism-reach.tsv` | 33 × 6 | 32 × 6 | `24 30` — six rows out, twenty-four `sealed` rewrites |
| `port_barrier.REFUSING_DEFS` | 306 | 305 | one inline raise left; `MODULES` and `WHOLE_BODY_REFUSALS` hold |
| barrier census | 760 / 802 | 760 / 802 | **unmoved**, on a commit that makes a row run |
| `silent_arms.ROW_EXPOSURE` | 177 | 178 | the ticket's own row joined the blind spot |
| `BACKLOG_ROWS` | 113 | 111 | one label, two paths |
| `BACKLOG_GROUPS` | 39 | 39 | both keys keep rows (15 → 14, 4 → 3) |
| `TICKETS` | 42 | 41 | `('class', 'ij.gui.RoiDefaultsDialog')` empties |

Every one of the backlog figures was **derived** by putting the row back — `MECHANISM_GAPS`
and `COMMANDS` restored in memory and the backlog re-queried — rather than attributed.

The `sealed` reading is the one worth reading twice. All twenty-four surviving entries move
by exactly **-1**, where #537's moved by `+2`, and the row that leaves is
`Edit > Options > Colors...` — a row this ticket never opened. `ij.plugin.Colors.run` reaches
`Toolbar.setForegroundColor` and `setBackgroundColor`, whose bodies call `repaintTool`
(`Toolbar.java:945`, `:948`, `:965`), and a `sealed` walk stops where PyFiji has built the
method. So building `repaintTool` sealed a route *out of* a row rather than opening one into
it: the row that moves is the row that **calls** the method, not the row that waited on it.
