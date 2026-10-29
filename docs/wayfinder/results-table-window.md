# `ResultsTable.show`, both arms — and what a broad mechanism was standing in front of

[#493](https://github.com/aseeber/PyFiji/issues/493). `ij.measure.ResultsTable.show(String)`
(`ResultsTable.java:1065-1140`) was PyFiji's clearest **silent partial**: thirteen lines of
model writes, then two comments where forty lines of window should be. Seven menu labels
refused on the mechanism named for that hole — `a displayed ResultsTable` — and
[#483](https://github.com/aseeber/PyFiji/issues/483) had already built every class underneath
it. This ticket wrote the missing forty lines.

The modules are `src/pyfiji/ij1/results_table.py` (the method and `clone`),
`src/pyfiji/ij1/ij.py` (the `textPanel` static and its four accessors) and
`src/pyfiji/ui/text_window.py` (three repaints and `saveContents`), with
`src/pyfiji/ij1/text_window.py` gaining the `instanceof` predicate and
`src/pyfiji/ij1/hotkeys.py` losing a refusal. The evidence is `tests/test_text_window.py` §7-§8,
`tests/test_hotkeys.py` §4, `tests/test_analyzer.py` and `tests/test_measurements_writer.py`.

| | before | after |
| --- | --- | --- |
| mechanism queue, labels | 134 | **133** |
| `a displayed ResultsTable` | 7 labels | **retired — the name is gone** |
| `MECHANISM_NAMES` | 44 | **48** (one retired, five declared) |
| `mechanism_reach.SITES` | 44 | **48**; asset 30 rows out, 6 in |
| `mechanism_reach.NARROW` | 13 | **16** |
| labels that **run** | 247 | **248** |
| backlog rows | 175 | **174** |
| `port_barrier` modules / refusing defs / whole-body | 253 / 297 / 98 | **unmoved** |
| `port_barrier` verdicts, built / refuses / unresolved | 713 / 687 / 4 | **713 / 688 / 4** |
| `silent_arms` `ROW_EXPOSURE` | 132 | **133** |
| `claim_audit` `TRIAGE_CEILING` | 62 | **unmoved** |
| purpose-built references taken | — | **0** |
| committed cells asserted | — | **1** — `command-effects.tsv:385`, two specimens agreeing |

No launch, no lock. The reference is the committed cells.

## 1. The finding: paying a broad mechanism separated six rows rather than freeing them

`a displayed ResultsTable` held seven labels. The natural prediction — #483 wrote it into
`docs/wayfinder/text-window.md` §7 and into the table this ticket renamed to
`tests/test_text_window.WENT_TO` — was that two
of them needed *only* the window arm and would fall together.

**One fell.** `Plugins ▸ Shortcuts ▸ List Commands` runs: `Hotkeys.listCommands` is
`commands_table().show("Commands")` and `commands_table` was already built. The other six went
to **six different names**, four of which did not exist:

| label | went to | declared by |
| --- | --- | --- |
| `List Commands` | **runs** | — |
| `List Elements` | `OverlayCommands.listRois` | #493 |
| `Image to Results` | `ResultsTable.createTableFromImage` | #493 |
| `Results to Image` | `ResultsTable.getTableAsImage` | #493 |
| `Results... ` | `Opener.openResultsTable` | #493 |
| `Table... ` | `Opener.openTable` | #493 |
| `Measure Overlay` | `ResultsTable.setDefaultHeadings` | #327, already declared |

So the queue fell by one and its alphabet grew by four, which is an arithmetic no earlier
landing has produced. `tests/test_command_registry.py` and `tests/test_analyze_tools_rows.py`
pin the two figures separately for exactly this reason: they move independently, and this is
the sharpest case of it.

**The second-largest name went the other way and the pair is the lesson.**
[#482](https://github.com/aseeber/PyFiji/issues/482) paid `ij.io.SaveDialog` and eighteen
labels came out on nine names, eight of which reach exactly one row —
`mechanism_reach.NARROW` records that as *"a broad mechanism is often a narrow one wearing the
name of the thing in front of it"*. Here the thing in front was a **window** rather than a
dialog, and three of the five new names are narrow too. Two tickets, two different things in
front, the same shape underneath.

### Why #483's prediction missed by one, and what the rule needs

`docs/wayfinder/text-window.md` §7 had already corrected one version of this: *a group's size
is an upper bound and the fall is the number of its sentences that name the class **and nothing
else***. Applied to these seven that rule answers two, because `List Elements`' sentence named
the window and nothing else — **truthfully**. `OverlayCommands.listRois` is sixteen columns of
ROI introspection (`OverlayCommands.java:425-474`: `getTypeAsString`, two `Colors.colorToString`
calls, the group, the size, four positions, and `PointRoi` and `Arrow` each answering X and Y
differently), and this port has no line of it.

The rule needs a second clause: **a sentence that names only the mechanism is evidence about
the sentence, not about the row.** The only way to price a row is to read its caller.

## 2. `ij!=null` means two different things in ij1, and this port answers it two ways

`IJ.getTextPanel` (`IJ.java:730-733`) is

    if (textPanel==null && ij!=null) showResults();
    return textPanel;

and PyFiji has no `ij.ImageJ` at all — `ij1/commands.py` established that reading for
`File ▸ Quit`. Taken literally, `getTextPanel` would answer null forever and the Results window
could never open.

It is not one question. At **this** site the conjunct asks *"is there an application to hang a
window off"*: nothing else in `showResults` needs an `ImageJ`, because `new TextWindow(...)`
does not. PyFiji's answer to that question is `text_window.show_listener`, which
`ui/main_window` installs and `tests/conftest._no_leaked_text_window_door` takes back out. At
`Analyzer.resetCounter:945` and `TextWindow.saveContents:350` the same expression is one
conjunct of a save prompt, beside `ij.quitting()` and a `YesNoCancelDialog` this port had no
form for until [#620](https://github.com/aseeber/PyFiji/issues/620) built one; there the
literal null is the whole reading and the arm is unreachable **whatever can be drawn**,
which is why building the form moved neither site and is the point of having written the
expression as two readings rather than one helper.

So `Ij._has_application` is the first reading and `ij1/analyzer.reset_counter`'s prose is the
second, and `Ij.get_text_panel`'s docstring is where the difference is argued. A port that took
the literal null here would never open a Results window; one that took this reading there would
claim a prompt it cannot draw.

### It made one model write window-gated, and that was invisible before

`:1095-1096`'s `Analyzer.setUnsavedMeasurements(true)` sits **after** `:1084`'s
`if (tp==null) return`. The old transcription made it unconditionally, with a docstring arguing
that PyFiji-with-no-window was not the same state as ij1-with-no-`ImageJ`. That was right while
nothing could open a window and is wrong now: doorless, PyFiji is in exactly ij1's `ij==null`
state and takes exactly that return.

`title`, `showRowNumbers(true)` and `isResultsTable` are written at `:1070-1076`, above the
return, so they are still unconditional. **One statement of `show`'s model half is window-gated
and the other three are not**, and nothing in this repository stated where that boundary fell.
`tests/test_analyzer.py` has both halves.

## 3. Three ij1 arms this woke, and one divergence it leaves

Building `show` put a `ResultsTable` on a `TextPanel` for the first time
(`:1124`, `tp.setResultsTable`), and a window titled `Results` on the registry. Both are
preconditions of arms `ui/text_window.close` had transcribed as dormant:

* **`close:315`'s `Results` arm** is live: `Analyzer.resetCounter()` (which cannot return false
  here) and `IJ.setTextPanel(null)` at `:318`, which is what makes the *next*
  `IJ.getTextPanel()` build a new window instead of appending into a closed one.
* **`close:333`'s `else`** now reaches `saveContents` on every window `show` built. Five
  conjuncts guard its dialog and this port falsifies three; the statement with the effect is
  outside the `if` — `textPanel.rt.reset()` at `:361`, so closing such a window empties the
  table the panel holds. For the non-Results arm that table is a `clone()`, which is the whole
  reason `cloneNeeded` exists.
* **`TextPanel.unsavedLines` decides whether the prompt is even considered**, and
  `appendWithoutUpdate` is the one append that leaves it alone — so a window `show` redrew
  reports zero unsaved lines however many rows it holds. ij1 offers to save a *typed-into*
  Results window, not a redrawn one.

**The divergence it leaves is `File ▸ Save As ▸ Results...`.** `IJ.isResultsWindow()` can now be
true, so `MeasurementsWriter.save`'s two window arms (`:17-20`, `:21-26`) stopped being
statically false — and both end in `TextPanel.saveAs`, one of the eight `TextPanel` methods
`ij1/text_panel.py` names and does not build. With a Results window up, ij1 saves the *panel's*
lines and PyFiji falls through to `:28` and saves the *table*: the same file for a table nothing
has edited in the window, a different one for a table something has. It is recorded as a named
absence rather than raised, because raising would refuse a row whose committed cell runs. That
row's window arms are the follow-up this ticket did not take.

## 4. `show`'s two arms are not two ways to open a window

`"Results"` (`:1082-1096`) never names a window: it asks `IJ.getTextPanel()` for a *panel*, and
ij1's accessor builds the window as a side effect if there is not one. Everything else
(`:1097-1122`) looks the title up on the registry and builds a `TextWindow` itself. The Results
window is a singleton reached by a static field; every other table window is reached by title.

Three consequences worth having written down:

* **`newWindow` is computed twice and means two different things.** In the Results arm (`:1085`)
  it is read *before* `IJ.setColumnHeadings` clears the panel; in the other (`:1122`) it is read
  *after* `setColumnHeadings` has, so it is true for every freshly built window and every reused
  one alike. Only `scrollToTop` reads it, so the asymmetry decides whether a reader's scroll
  position survives a redraw — and it survives exactly in the case ij1 checked first.
* **The one-row fast path (`:1086-1091`) is the append this class does 99 times in 100.** A
  `Measure` adding one row re-enters, finds the panel exactly one line behind with unchanged
  headings and `getResultsTable()==this`, and appends a single string. That is why a hundred
  measurements do not redraw a hundred tables.
* **`cloneNeeded` is true only for a window this call built.** A window already open keeps the
  live table; a new one gets a copy. §3's `rt.reset()` is where that is spent.

`clone` itself (`:1408-1439`) is `super.clone()` plus four deepened fields, and **`keep[]` and
`decimalPlaces[]` are not among them** — they stay aliased between the copy and the original, so
`setDecimalPlaces` on either moves both. A dormant ij1 aliasing bug, transcribed rather than
fixed: a port that quietly deepened it would answer a later `Table ▸ Set Decimal Places`
differently from ij1 with nothing to say why.

## 5. The model/view split put three repaints on the wrong side of ij1's line

`tp.updateDisplay()` (`:1130`), `tp.scrollToTop()` (`:1132`) and `tp.setColumnHeadings()`
(`:1121`) are `TextPanel` methods in ij1 because ij1's panel *is* the widget. `ij1/text_panel.py`
puts `tc` — the canvas — in `ui/text_window.py` in as many words, so a caller holding only the
panel has no way to ask for a repaint.

So `show` holds the **window** as well as the panel and calls the three there, and `IJ` gains
`get_results_window()` — not an ij1 method, and found the way ij1 finds that frame when it wants
it (`IJ.renameResults:645`, `TextWindow.java:333`): a registry lookup on the title. That is the
one structural divergence in the method.

`ui/text_window._sync_columns` is the statement ij1 does not need: its canvas re-reads
`iColCount` and `sColHead` on every paint, so a repaint after `setColumnHeadings` redraws the
new columns by construction, and a `QTableWidget` holds its column count as widget state. The
non-Results arm builds the window with `""` headings (`:1117`) and gives it the real ones two
statements later, which is the caller that needed it.

## 6. `instanceof TextWindow`, as a protocol test

`:1100`'s `frame instanceof TextWindow` cannot be an `isinstance` here: the class is in `ui/` and
`ij1/` does not import `ui/`. `text_window.is_text_window` is the test the registry already
suggests — `window_manager.py` says the registered-window protocol is `get_title()` and
`to_front()`, and this adds the third member the arm needs, `get_text_panel`.

It is not weaker than ij1's. `grep -rn "TextPanel getTextPanel" ij/` finds two declarations and
one of them is a static on `IJ`, which no registry holds. Among *frames*, a `getTextPanel` is a
`TextWindow` in both languages. What it admits that `instanceof` would not is a test double,
which is the point.

## 7. The census moved by two methods and neither is a refusal anybody wrote

`ResultsTable.clone` is new and `built`. `ResultsTable.show` was `built` and now reads
`refuses` — **nothing in it raises**; it calls `getRowAsString` once per row, and
`ResultsTable.get_row_as_string` has read `refuses` since before this ticket, with 279 refusals
behind it, off a bare `split` that `port_barrier`'s name fallback sends to
`ChannelSplitter.split`.

So #483's own finding arrives a **third** time and from a third direction: #483 watched the
fallback flip 130 methods at once, #375 watched it flip two inside one class, and here it flips a
method that calls one of its own class's. The net on `built` is zero — 713 in and 713 out — which
is the shape most likely to read as *nothing happened*. `tests/test_text_window.py` §8 pins both
figures and now names all three methods, so the equality has a witness.

## 8. `mechanism_reach`: the largest re-derivation this asset has had, and three narrow members

30 rows out and 6 in — one entry retired, five declared. Two figures moved that a reader would
not predict:

* **`flat` 13 → 16.** Three of the five new entries seal nothing:
  `createTableFromImage`, `getTableAsImage` and `openResultsTable` each read `(1, 421)` under
  both `sealed` and `guarded`, because one row reaches them and there is no call graph between
  the row and the method for a boundary to cut. A mechanism one row reaches is a mechanism
  `sealed` cannot discriminate on.
* **`a non-image top-level window`'s `sealed` 360 → 362 with its site set unmoved.** `sealed`
  stops at PyFiji's *own* barrier, and building `ResultsTable.show` let two rows reach past it
  to a window class that entry names. A landing can move a mechanism's numbers here without
  touching that mechanism at all.

`NARROW` gained the same three and **not** the other two, which is the control: `Opener.openTable`
has three callers (`SimpleCommands.java:26`, `Opener.java:149`'s drag-and-drop arm,
`Functions.java:7261`'s macro function) and `OverlayCommands.listRois` has two (its own `list()`
and `RoiManager.java:1036`). One commit produced narrow and broad mechanisms out of one name, and
the tuple says which by measurement.

`ij.text.TextWindow` was the only node two mechanisms shared; the sharing ended here, and the
table has no shared node at all. Worth recording rather than quietly true: what removed it was a
port decision and not a reading of ij1, which are the two ways a line in that table can stop
being accurate and only one of them means it was wrong.

## 9. The landed row

`Plugins ▸ Shortcuts ▸ List Commands`, `command-effects.tsv:385`. The whole of what a running
ij1 did is one non-image window appearing — `wins=Results>Results|Commands` on both ADR 0014
specimens, every other observable unmoved — which is what made it the cheapest of the seven.

PyFiji's window comes out at **460 × 500**: `chars` is `max(len(row 0), len(headings))` = 36,
`width = 100 + 360` inside both clamps, no row-number column, and 363 rows past both height
thresholds with `width > 300`. The table is 363 rows × 2 columns, `Command` and `Plugin`, graded
against `menus.get_commands()` rather than against the cell — `wins=` is
`WindowManager.getNonImageTitles()` joined by `|` and says nothing about content.

`tests/test_hotkeys.py` asserts the cell (deriving the gained title from the `before>after`
delta) and the join separately.
