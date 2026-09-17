# Two rows, two mechanisms, and neither mechanism was new

`ij.plugin.Profiler` backs two rows — `Analyze ▸ Plot Profile` and `Edit ▸ Options ▸ Plots...` —
and [#325](https://github.com/aseeber/PyFiji/issues/325) is the ticket for both. Both refuse, and
**both refuse on a mechanism another ticket had already declared**: `ij.gui.ProfilePlot` from
[#290](https://github.com/aseeber/PyFiji/issues/290) and `GenericDialog.addCheckboxGroup` from
[#327](https://github.com/aseeber/PyFiji/issues/327). So the class leaves `NotBuilt` entire and
`command_survey.MECHANISM_NAMES` does not gain an entry.

No Fiji was launched and no reference was built. Three committed assets already held everything
either row needed: `command-effects.tsv`'s cell for each, `static-writers.tsv` row 13, and
`tools/empty_cells.py`'s ruling on the `Plots...` cell.

**The finding is not the two refusals.** It is that one of the two mechanisms will not turn its
row green when it lands, and that is measured rather than argued — section 3.

## 1. What the reference said before anything was transcribed

| label | arg | tier | outcome | what the cell holds |
| --- | --- | --- | --- | --- |
| `Plot Profile` | `plot` | specimen-dependent | `OK` | a third image, `Plot of s` at 696x405, on **both** specimens |
| `Plots...` | `set` | invariant | `OK` | **empty** — `after` and `obs` are both `-` |

Both preconditions carry `roi=32,32,16,16`. That single fact settles the first row before PyFiji
is involved: `Profiler.getPlot:33` admits a line, a rectangle or a `RotatedRectRoi`, a rectangle
is the second disjunct, and both cells then record `nwin=2>3`, `front=Plot of s`,
`img.w=64>696`, `img.h=64>405`. **There is no measured arm of `Plot Profile` that misses
`new ProfilePlot`** (`Profiler.java:38`), so the mechanism is on the row's own measured path and
the refusal is a reading of the measurement rather than of the source.

The consequence is worth stating in the same breath, because it inverts the usual position: the
arm PyFiji *can* run is the arm nothing measured. `getPlot:33-37`'s *Line or rectangular
selection required* needs a selection that is neither a line nor a rectangle, and
`command-effects.tsv` has one precondition per row. `ij1/profiler.py` carries the label saying
so, and `tests/test_profiler.py` asserts that guard over all eleven ROI types rather than
against a digest.

## 2. `Roi.isLine` is a range, and `POINT` is why it had to be added

`is_line_or_point` was already in `ij1/roi.py` and its docstring spelled the union out in prose:
*"`isLine()` is `LINE || POLYLINE || FREELINE` plus `ANGLE`"*. So the four types were reachable
and the predicate ij1 actually names at `:33` was not. Reusing the one that was there would have
plotted a **point** selection, because `isLineOrPoint` admits `POINT` (10) and `isLine`
(`Roi.java:2311-2313`) is `type>=LINE && type<=ANGLE` — a range whose upper bound is 8, with 9
unused and 10 outside.

Two things follow that are not obvious from the menu. An **angle tool** selection is a plottable
profile in ij1. And a rotated rectangle is admitted only by the third disjunct — it is a
`PolygonRoi` subclass, so it reports `POLYGON` and the first two disjuncts reject it. PyFiji has
no `RotatedRectRoi`, so that disjunct is a named absence rather than an omission: the missing
term is the whole of what admits the type.

## 3. Paying `addCheckboxGroup` will not make `Plots...` work

`Profiler.doOptions` (`:46-111`) makes sixteen `gd.` calls over `:52-68`, then calls
`addCheckboxGroup(2, 2, …)` at `:71`, and only then shows the dialog at `:73`. So the row stops
at the widget — which is `Analyze ▸ Set Measurements...`' mechanism, declared by #327 and priced
in `analyzer-arms.md` as *"the second-cheapest of the four"*.

**The dialog those sixteen calls build cannot be laid out.**
`ij1/profiler.plot_defaults_dialog` is `:47-68` split out so the geometry can be asserted, and
`generic_dialog.arrange_grid` raises `GridBagLayout's column-growth pass` on it under every
measurer:

| measurer | first spanning cell to overflow | needs | columns give |
| --- | --- | --- | --- |
| ij1's own advances at `Dialog 12` | the `---------- Plot Defaults ---------` message | 166 px | 132 px |
| 7 px per character | the same message | 252 px | 136 px |
| 0 px for every string | `Draw ticks`, on `setInsets(5, 20, 0)`'s left inset | 39 px | 38 px |

The third row is the one that makes this safe to state without a measured dialog geometry — the
same argument #324 made for `FFT Options...`. The *cell* moves with the font and the *verdict*
does not.

So `GenericDialog.addCheckboxGroup` joins `ij.process.FHT` as a name in the mechanism queue
carrying a row that will still refuse after the name is paid. Two of the queue's twenty-five
names now do. (`ij.process.FHT` left the queue with
[#352](https://github.com/aseeber/PyFiji/issues/352), which paid it — and the prediction held
while the reason behind it did not, because the second absence that sentence named had been
built in the meantime. `addCheckboxGroup` is the surviving example and this paragraph's claim
about it is untouched.) A queue whose unit is *rows waiting on a mechanism* cannot say which of them the
mechanism would free; `ij1/profiler.py`'s own refusal sentence says it per row instead, and
`tests/test_profiler.py` is the oracle under it.

### And the cause is a different one from #324's

`arrange_grid`'s docstring explained the two rows that reached it before this one by *"a dialog
with no `addNumericField`, `addStringField` or `addChoice` in it has no single-column cell at all
and both columns come out 0 px wide."* True of `Process ▸ FFT ▸ FFT Options...` and of
`Image ▸ Overlay ▸ Add Selection...`, and **not** why this dialog fails: `Plots...` calls
`addNumericField` five times, both of its columns have real width, and a 33-character message
spanning them still does not fit.

The paragraph now says the cause is sufficient and not necessary, and `tests/test_profiler.py`
asserts both halves — the refusal present, and the stated cause absent. A correction with no
oracle is the next stale sentence; #324's own test is where the count *two rows reach it* was
caught moving to three.

## 4. Twelve widgets, eleven writes, three that survive a restart

Reading `PlotWindow.java` and `ProfilePlot.java` from the top prices every setting on that
dialog. The four owners are worth naming, because no two of them persist the same way:

| widget | field | preference | survives a restart |
| --- | --- | --- | --- |
| Width | `PlotWindow.plotWidth` | `pp.width` | **yes** — read `:108`, written `:781` |
| Height | `PlotWindow.plotHeight` | `pp.height` | **yes** — read `:109`, written `:782` |
| Font size | `PlotWindow.defaultFontSize` | `pp.fontsize` | **yes** — read `:52`, written `:783` |
| Draw ticks | `PlotWindow.noTicks` | `pp.options` bit 5 | no — neither read nor written |
| Auto-close | `PlotWindow.autoClose` | `pp.options` bit 1 | no — **read** `:107`, never written |
| List values | `PlotWindow.listValues` | `pp.options` bit 2 | no — neither read nor written |
| Fixed y-axis scale | *derived from the pair below* | — | no |
| Minimum Y | `ProfilePlot.fixedMin` | — | no — no site of any kind |
| Maximum Y | `ProfilePlot.fixedMax` | — | no — no site of any kind |
| Vertical | `Prefs.verticalProfile` | — | no — no site of any kind |
| Interpolate | `PlotWindow.interpolate` | `pp.options` bit 3 | no — **written** `:785`, never read |
| Live | `Prefs.autoLivePlots` | — | no — no site of any kind |

Three of the twelve widgets round-trip. `pp.options` has six named bits, the static initialiser
masks exactly one of them out of the loaded word (`AUTO_CLOSE`), and `savePreferences` builds a
fresh local word containing exactly one (`INTERPOLATE`) — and they are **different bits**.
Nothing else in `PlotWindow.java` reads or writes either the field or the key.

**That is a place `prefs.Key.persisted` is too coarse, and the property is not wrong about what
it asks.** `persisted` is *"read at startup **and** written on save"*, and `pp.options` has both
ends; what it does not have is a setting that reaches one end from the other.

A bitfield with bits on only one side is **not** new here, and saying otherwise would be the
easy version of this finding: `prefs.Bit.loaded` exists precisely to record bits
`Prefs.loadOptions` no longer reads, and `prefs.INERT_DIFFERENCES` names four of them in
`prefs.options`. What is new is that `pp.options` has bits on only one side **and nothing in
the middle** — `prefs.options` also has bits that round-trip, so a setting can survive it,
and here none can. `prefs.PLOT_OPTIONS`' note carries the arithmetic, and
`tests/test_profiler.py` slices both halves out of `PlotWindow.java` rather than retyping them
and asserts the contrast against `prefs.OPTIONS_BITS`, so an upgrade that connects them turns
that test red.

Two dead locals are the residue of whatever used to persist the y-axis pair:
`savePreferences:779-780` reads `ProfilePlot.getFixedMin()` and `getFixedMax()` into `min` and
`max` and never mentions either again. And `PlotWindow.noGridLines` is a field whose javadoc says
*"To set, use Edit/Options/Plots"* and whose checkbox is commented out at `Profiler.java:58`, so
that instruction has been false for as long as the comment has been there.

## 5. What `:71` costs, stated as the two writes that do not happen

`static-writers.tsv` row 13 and `tools/empty_cells.py`'s ruling measured the `Plots...` cell
independently and agree on the same pair. Under the reference's macro arm, `:86` sets
`PlotWindow.noTicks` false to true and `:96` sets `PlotWindow.interpolate` true to false — both
because `getNextBoolean` discards a checkbox's default under macro options
([#144](https://github.com/aseeber/PyFiji/issues/144)). The cell is empty because no watched
preference key can see a `PlotWindow` static and `PlotWindow.savePreferences` runs only at quit.

`:71` is two statements above `showDialog` and eleven lines above the method's first
assignment — every write in `doOptions` sits below the `wasCanceled` guard at `:74-75` — so
**PyFiji reproduces neither**. That
is the honest cost of this refusal and it is named rather than worked around: a transcription
that skipped `addCheckboxGroup` to reach the writes would be inventing the widget order
`getNextBoolean` reads positionally. `tests/test_profiler.py` asserts all eleven settings
unmoved across the raise, and asserts the two write sites are below the call rather than above
it — on the assignment form, because both fields are also *read* above it to fill the widgets.

## 6. The instance field that looks like a bug

`firstTime` is an instance field (`:9`) and `Executer` builds a new `Profiler` per click, so it
is true on every click a menu can make. `:21` clears it *after* `getPlot()` and before the null
test, which does nothing for a click and everything for the other caller: `Profiler` is a
`PlotMaker`, and `PlotWindow`'s live-plot thread calls `getPlot()` again through that interface.
On those calls the flag is false, so a selection the user has since deleted stops updating the
plot silently instead of raising an error dialog per frame.

A per-click transcription cannot show that, and dropping the field would make the live-plot arm
wrong the day `ij.gui.PlotWindow` lands. `get_source_image` (`:42-44`) is transcribed for the
same reason and is the only member of `PlotMaker` PyFiji can honour today.

## 7. Where the three new modules draw their lines

`ij1/profiler.py` is the whole class. The other two are partial and say so in their first line:

* **`ij1/plot_window.py`** — the ten static fields at `PlotWindow.java:44-64`, the static
  initialiser, and the `defaultFontSize` accessor pair. Not the window: that is 929 lines of
  `ImageWindow` subclass with two popup menus and a background thread, and it is the mechanism
  `Plot Profile` waits on. The four preference-backed fields are lazy, `animator._animation_rate`'s
  shape, because a Python module body runs at import and reading a preference there would serve
  it before `prefs.load` could be called.
* **`ij1/profile_plot.py`** — `fixedMin`, `fixedMax` and their three accessors, plus
  `MIN_WIDTH` and `ASPECT_RATIO`. **Not** `<init>` and **not** `getProfile`, which are exactly
  the two nodes `mechanism_reach.SITES["ij.gui.ProfilePlot"]` points at.

The split is `options.py`'s rule applied one class up: *"writing the value ij1 writes is the
row's job, and having a reader for it is the other row's job."* Both files exist so that the
state lives where ij1 declares it and the mechanism keeps its name — a `plot.py` holding two
constants out of 4440 lines would not, which is why `Plot.MIN_FRAMEWIDTH` and `MIN_FRAMEHEIGHT`
are declared at the one site that reads them, with `generic_dialog.DARK_GRAY` as the precedent.
