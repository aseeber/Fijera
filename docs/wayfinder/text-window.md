# `ij.text.TextWindow` — a group of five falls by one, and every sentence was right

[#483](https://github.com/aseeber/PyFiji/issues/483). `a non-image top-level window` is
`command_survey`'s largest mechanism entry and has been since the queue was invented;
[#406](https://github.com/aseeber/PyFiji/issues/406) built the first of the **seven window
classes** that one name covers and derived the other six. This ticket builds the second,
`ij.text.TextWindow`, and turns one row green:

    Plugins ▸ Shortcuts ▸ List Shortcuts      ij.plugin.CommandLister("shortcuts")     runs

**No Fiji was launched, no `jjs` was run and no reference was taken**: every figure below
comes off `docs/wayfinder/command-effects.tsv`, `docs/wayfinder/command-lister-reference.tsv`,
`docs/wayfinder/ij-prefs-fixture.txt` and the pinned 1.54p tree under `build/ij1src/`.

The modules are `src/pyfiji/ij1/text_panel.py`, `src/pyfiji/ij1/text_window.py` and
`src/pyfiji/ui/text_window.py`, with one method added to `ui/main_window.py` and a door added
to `tests/conftest.py`; the evidence is `tests/test_text_window.py`.

| | before | after |
| --- | --- | --- |
| mechanism queue, labels | 132 | **131**; `a non-image top-level window` 32 → **31** |
| `ij.text.TextWindow`'s group of the entry | 5 labels | **4** |
| `a displayed ResultsTable` | 7 | **7, unmoved** (retired entirely by #493 — see §7) |
| new mechanism names | — | **0** |
| purpose-built references taken | — | **0** |
| committed cells asserted | — | **2** — one row × two specimens, agreeing first run |
| backlog rows | 178 | **177** |
| `port_barrier` modules / refusing defs / whole-body | 244 / 286 / 95 | **247 / 285 / 94** |
| `port_barrier` `barrier` verdicts, refuses / built / unresolved | 665 / 659 / 4 | **665 / 683 / 4** |
| `docs/wayfinder/mechanism-reach.tsv` | — | **byte-identical; nothing to re-derive** |
| `silent_arms` `ROW_EXPOSURE` | 129 | **130** |

## 1. #406's prediction fails on the first class that could test it, and no sentence was wrong

`docs/wayfinder/non-image-windows.md` §1 derived the entry's seven groups and left a
prediction:

> the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each window class lands, and
> **a fall of a different size means a sentence was pointing at the wrong class**

`ij.text.TextWindow`'s group is five. **The fall is one, and all five sentences name the
right class.** What the prediction assumed is that a group's members wait on *nothing but*
the class they name, and four of the five had already written the opposite into the sentence
a click shows the user:

| label | what its own refusal says besides the class |
| --- | --- |
| `Threads` | *"paying it will not make this row faithful"* — the text above the window is a `java.lang.ThreadGroup` tree, three of whose four per-thread fields are Python's |
| `Show Info...` | *"paying it will not make this row faithful"* — 360 lines reaching eight absent collaborators, five of them ruled permanent |
| `Text...` | names **two** classes, `ij.text.TextWindow` at `:19` and `ij.plugin.frame.Editor` at `:22`; it is `TWO_WINDOWS`, the entry's one exemption |
| `Text File... ` | the window is the whole row — but it is the **fourth** constructor (`TextWindow.java:141-154`), the file one, which this ticket did not build |
| `List Shortcuts` | *"it is the whole of what this row waits on"* |

So the corrected reading, and it is still a testable prediction:

> **A group's size is an upper bound on the fall. The fall is the number of its sentences that
> name the class and nothing else.**

`tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` carries the correction beside the count it
moved, and `tests/test_text_window.py` §6 derives the four out of the live refusals rather
than naming them. #451's addendum qualified §1 from the window side (5 labels over 3 windows)
and #330's from the row side (6 sentences over 9 rows); this is the first from the **arrival**
side, which is the direction the prediction was actually about.

**The pick was a reading, not an estimate.** #483's body nominates *"the cheapest"* and
suggests `Threads` or `Show Info...` because they build their text before the window. The
five sentences had already answered: one says the window finishes the row and four say it
does not. `List Shortcuts` is also the only one of the five whose *content* has a committed
purpose-built reference — `command-lister-reference.tsv`'s `window` group is every line the
window draws as ij1 produced them — so it is the one paying the window makes green line by
line rather than by its title.

## 2. It is not a `PlugInFrame`, and the difference has a reader

`TextWindow.java:17` is `extends Frame` directly. `ui/text_window.py` is therefore not a
subclass of `ui/plug_in_frame.PlugInFrame`, and three statements say why rather than one:

* **`processWindowEvent:292`** is `id==WINDOW_ACTIVATED && !"Log".equals(getTitle())`. So the
  **Log window is the one registered window in ij1 that does not become the front window when
  you click it** — and `WindowManager.getFrontWindow` is what `TextWriter.saveText:18` reads,
  so `File ▸ Save As ▸ Text...` with the Log window in front saves the *previous* front
  window's text. `PlugInFrame.java:45-47` has no such guard.
* **`focusGained` is empty** (`:407-408`) where `PlugInFrame.java:49-51` calls `setWindow`.
  Two AWT events, one answered.
* **`close()` is fifteen lines against two**, and four of its five arms are chosen on the
  window's title.

Inheriting would have meant deleting the guard, which is the wrong direction to spell a
divergence in.

## 3. `close` is a title switch and PyFiji can reach one of its four arms

    :315-322   "Results"   Analyzer.resetCounter(), IJ.setTextPanel(null), three Prefs writes
    :323-330   "Log"       two Prefs writes, IJ.setDebugMode(false), IJ.log("\\Closed"), an event
    :331-332   "Debug"     one Prefs write
    :333-335   else, when the panel holds a ResultsTable — saveContents(), which can refuse
    :337-339   dispose(), WindowManager.removeWindow(this), textPanel.flush()

Only the last three statements are unconditional. Nothing in this port constructs a window
titled `Results`, `Log` or `Debug`, and nothing puts a `ResultsTable` on a `TextPanel`, so the
reachable path is the `else` with `rt` null. The switch is transcribed in full and three arms
are dormant — **the day `ResultsTable.show` lands is the day all three wake at once.**

`textPanel.flush()` is the statement with an afterlife: it nulls the row vector and leaves
`iRowCount` standing, so a closed window's panel answers `getLineCount()` with a number and
`getText()` with `""`. That is ij1's own inconsistency and is transcribed as one.

## 4. The preference file decides this class's geometry, where #406's row it decided nothing

`docs/wayfinder/non-image-windows.md` §8 recorded that `Prefs.getLocation` /
`Prefs.saveLocation` do not exist in this port and that *"it costs this row's cell nothing —
`ij-prefs-fixture.txt` carries no `.line.loc` line"*.

**The fixture carries seven lines for this class** (`:34,36,37,38,142,143,144`):

    .debug.loc=289,147
    .log.height=250   .log.loc=158,96      .log.width=400
    .results.height=751   .results.loc=22,425   .results.width=1323

So `create:123` takes its **first** arm on the team's install for a window titled `Results`
or `Log`: the size and position come out of the preferences file and `GUI.centerOnImageJScreen`
at `:129` is never reached. The `width`/`height` the constructor was called with are discarded
for those two titles. `remembered_geometry` answers `None` for every title, which is right for
`Keyboard Shortcuts` — none of the three — and is a named divergence for the other three.
That is the second reason this row was the cheapest of the five, and
`tests/test_text_window.py` derives it off the fixture rather than naming it.

## 5. `:101`'s `length()-9` leaves the space, and `wins=` is the titles array

`create:97-104` renames the window it is testing:

    if (!isResultsTable && title2.endsWith("(Results)")) {
        title2 = title2.substring(0, title2.length()-9);
        setTitle(title2); textPanel.title = title2;
    }

`"(Results)"` is nine characters and the **separator before it is not counted**, so
`Everything (Results)` is displayed as `Everything ` — with the trailing space, which nothing
anywhere trims. `wins=` is `WindowManager.getNonImageTitles()` joined by `|`, so a committed
cell for any row that goes through the suffix records a title ending in a space.
`ResultsTable.show:1117` is that caller.

Two title tests on one string, four lines apart, and a rewrite between them:
`TextPanel.java:91` asks the panel's own Results question on the **unstripped** title and
`TextWindow.java:103` then overwrites the panel's title field with the stripped one. And
`create`'s *other* three title tests (`:110-118`) read the constructor's **argument**, not
`getTitle()` — so `Foo (Results)` is renamed for the screen and still looks up nothing in the
preferences, while a window actually titled `Results` looks up `results.loc`.

## 6. `getChars` is a walk and not a split, and three of its answers say so

`TextPanel.java:248-289` walks the line looking for tabs and has three answers
`line.split("\t")[column]` does not have:

* an **empty field** — two adjacent tabs — is `null` (`:275-276`), not `""`;
* a column index past the line's last tab is `null` (`:268-269`), and so is the column after a
  **trailing** tab, where a split would say `""`;
* a one-column panel returns the whole line undivided, tabs included (`:257-258`), which is
  why `Threads` and `Info for ...` have no columns.

`getCell` (`:245`) is `new String(getChars(...))`, which **throws a NullPointerException on
all three** — ij1's own, reachable from `TextCanvas.paint`. `ij1/text_panel.get_cell` answers
`None` instead and says so rather than reproducing a Python `TypeError` at a different line.

Two other transcription decisions with measurable consequences: `append` splits on newlines
and `append(ArrayList)` does not, so the constructor `CommandLister` uses cannot be fed a
text; and `String.split` **drops trailing empty fields** where `str.split` keeps them, which
is one blank row per text ending in a newline — that is every text `ThreadLister` and
`ImageInfo` pass. `_split_lines` is the one place this module is not a character-for-character
transcription, and it is written down as such.

## 7. All seven `a displayed ResultsTable` labels are on this class's path and none is freed

#483 asks for each of the seven to be accounted for. They all reach a `TextWindow` through
`ResultsTable.show` (`ResultsTable.java:1117`), so this ticket is on every one of their paths
and sufficient for none of them — `ij1/results_table.show` still stops at `:1092`, transcribing
the model half and declining `:1097-1139` by line number.

| label | what it still needs besides the window |
| --- | --- |
| `List Commands` | `ResultsTable.show`'s non-Results arm, `:1097-1139`, and nothing else |
| `List Elements` | the same arm, and nothing else |
| `Image to Results` | `ResultsTable.createTableFromImage` |
| `Results to Image` | `ResultsTable.getTableAsImage` |
| `Results... ` | `Opener.openResultsTable` |
| `Table... ` | `Opener.openTable` |
| `Measure Overlay` | `Analyze ▸ Measure`, which refuses one method above the statistics |

That arm is `WindowManager.getFrame(title)` plus an `instanceof` reuse test, a five-branch
width computation off the first row's length, the `(Results)` suffix §5 strips again,
`TextPanel.setResultsTable` with a `clone()`, a loop of `appendWithoutUpdate` over
`getRowAsString`, and `scrollToTop`. **Two of the seven need only that**, which makes it the
cheapest next ticket on this class and the one that wakes §3's three dormant arms.

### What [#493](https://github.com/aseeber/PyFiji/issues/493) found when it built that arm

**The table above is wrong in one row and the wrongness is the finding.** #493 built
`ResultsTable.show` end to end and the prediction *"two of the seven need only that"* came out
at one. `List Commands` runs. `List Elements` does not: `OverlayCommands.listRois`
(`:425-474`) is sixteen columns of ROI introspection this port has no line of, and the row's
refusal sentence could not see it because the sentence named the window the method *ends in*
rather than the method it is.

So this section made the same mistake §7 was written to correct, one level down. The corrected
rule above — *a group's size is an upper bound and the fall is the number of its sentences that
name the class and nothing else* — was applied to the sentences and not to the **methods**:
`List Elements`' sentence named the window and nothing else, truthfully, and the row still
needed a method nobody had written down. The rule wants a second clause: **a sentence that
names only the mechanism is evidence about the sentence, not about the row**, and the only way
to be sure is to read the caller.

The entry did not shrink from seven to one either. It **dissolved**: the other six turned out
to be waiting on six different things, four of which had no name, so `MECHANISM_NAMES` went
44 → 48 on a ticket that *paid* a mechanism. `docs/wayfinder/results-table-window.md` is
#493's own record and has the arithmetic.

## 8. A method name nearly dissolved a boundary, and only a positive control saw it

**This section is a near miss, and it is the most useful thing in the ticket.**

`ij.text.TextPanel` is the first class this port has transcribed whose ij1 method names are
the commonest identifiers in Python: `append`, `clear`, `get_text`, `set_title`.
`tools/port_barrier.py` resolves an unqualified call **by name** where it cannot resolve it by
module. This module's first draft split lines with `text.split("\n")`; `_resolve` sent that
bare `split` to `ij1/channel_splitter.split`, which refuses — so `TextPanel.append` read
`refuses`, and from that one verdict **every `.append(` in `src/pyfiji` resolved to a refusing
function**. The census went 665/659/4 → **803/546/3**: *130 methods flipped `built` →
`refuses` and not one of them was a refusal anybody wrote.*

The damage landed on `docs/wayfinder/mechanism-reach.tsv`. `sealed` seals on a **barrier** —
a method transcribed with nothing refusing behind it — and 130 of those had just stopped being
barriers, so the column became identical to `guarded` for **all 46** mechanisms.

**Three of the four loop ratchets stayed green through that, and one went green because of
it.** `mechanism_reach --check` passed: its `discrimination:` clause asserts that a correct
boundary *flattens* this reading, which is exactly what a broken one did. `tools/mechanism_reach.py`
§`sealed` had even predicted the endpoint —

> every narrowing that makes this reading look useful also makes it wrong, and every correct
> one makes it a constant

— so the flattening looked like the tool's own forecast arriving.

**What caught it was a positive control.**
`tests/test_mechanism_reach.py::test_the_sealed_keeps_clause_fires_when_the_boundary_reroutes_the_citation`
reroutes the boundary and requires the `sealed-keeps` clause to fire. A boundary that seals
nothing cannot be rerouted, so the clause that exists to keep the `Raw Data...` witness lost
its specimen and the control went red. That is #226's rule doing precisely what it is for — *a
pin resting at zero needs a positive control, and a gate is only known to work where something
is still walking into it* — and it is the only thing in this tree that noticed.

**The fix is in the transcription and is also the more faithful reading.**
`ij1/text_panel._java_split` is a scan: Java's no-limit `String.split` drops trailing empty
strings where `str.split` keeps them, so the library call was wrong about
`setColumnHeadings("a\t\t")` — one column in ij1, two in Python — independently of any tool.
After it the census is **665/683/4**, `refuses` and `unresolved` unmoved and `built` up by
exactly the 24 methods this class contributes, and `mechanism-reach.tsv` is byte-identical to
its pre-#483 self. `tests/test_text_window.py` §8 pins that census and the near miss;
`tools/port_barrier.py`'s pin block carries the measurement beside the three counts that
moved by one.

**One node answered `unresolved` and that is what kept two entries honest.**
`barrier("TextWindow", "<init>")` is `unresolved`, because `claim_audit` maps the class to
`ij1/text_window.py`, which has no `__init__` — ADR 0002 puts the widget in `ui/`.
`ij.text.TextWindow.<init>` is a `SITES` node under two mechanisms; had it answered `built`,
the `sealed` walk would have cut the graph **at the site** and both entries would have read
*nothing reaches this* — a window that is built reported as a mechanism nobody can get to.
#193's counted third answer is what stopped that, and it is the shape every class this port
splits across `ij1/` and `ui/` will have.

## 9. What this leaves behind

* **Four refusal sentences were rewritten and every one still names the class**, because
  `command_survey`'s entry and `tests/test_plug_in_frame.py`'s grouping both derive off the
  sentence text. What changed in each is the noun `PyFiji has no ...` governs: a
  `java.lang.ThreadGroup` tree, the text for the window, the **fourth** constructor, and —
  for `Text...` — the one of its two classes that is still absent. #406 chose not to re-point
  its six and declared the residue instead; four sentences was cheap enough to correct.
* **`Text...` can now be answered, and the reason it is not has moved one statement.**
  `saveText:19`'s `instanceof` is answerable for the first time; what stops the row is
  `TextPanel.saveAs` — 68 lines ending in a `SaveDialog` and a `ResultsTable.save` fork — and
  not the condition. Transcribing the `else` now would tell a user with a text window in front
  that the command *"requires a TextWindow"*, which is a worse lie than the one that ruling
  was written to avoid.

  **[#495](https://github.com/aseeber/PyFiji/issues/495) answers `:22`'s `instanceof` too**,
  by building `ij.plugin.frame.Editor`, and the row *still* refuses — so this label has now
  outlived both of the window classes its sentence names and is stopped by two writers,
  `TextPanel.saveAs` and `Editor.saveAs`, which are the same file-writing mechanism from two
  directions. It is the sharpest confirmation §1's corrected rule has: a sentence that names
  two classes frees on neither of them, and the one label that made this entry's groups stop
  being a partition is the one label two landings could not move.
* **`Executer.run`'s exception report is a `TextWindow` too** (`Executer.java:85-117`), and
  the comment saying PyFiji has no text window is corrected rather than acted on: the handler
  runs on a command's thread, reaching Qt from it needs `ui/main_window`, and a second failure
  inside the recovery path for a first one is the worst place in the tree to add a thread hop.
  The one observable difference is that ij1's exception report is a window in
  `getNonImageTitles()` and this one is not.
* **The menu bar is twenty-one items over four menus and none is drawn.**
  `ui/text_window.MENU_CENSUS` is the debt list with what each would need; seven of them are
  menu rows elsewhere in the bar that already refuse, and a bar of twenty-one dead items is
  the stub ADR 0021 forbids.
* **`conftest` gained a ninth door.** `text_window.show_listener` is the seam five labels and
  `ResultsTable.show` come through, so a module that builds a `MainWindow` would otherwise
  leave every later test one click away from painting a real window on somebody's desktop.
  #482's own note asked for this in the same commit as the window.
* **The frame still has no icon**, because the application has none —
  `docs/wayfinder/non-image-windows.md` §2, unchanged for the third landing running.
* **`WindowManager.setWindow`'s `Frame` overload is still a named absence**, and now for a
  different reason: a window that could satisfy its `instanceof` test exists, and
  `frontTable` still has no reader because `Analyze ▸ Summarize` is not a row this port
  answers.

### What [#495](https://github.com/aseeber/PyFiji/issues/495) added to §1's correction

§1's corrected rule — *a group's size is an upper bound on the fall, and the fall is the
number of its sentences that name the class and nothing else* — was derived from a group of
five that fell by one. #495 built `ij.plugin.frame.Editor`, whose group was **ten**, and the
fall was **nine**: the one that stayed is the only one whose sentence names a second *class*.
So the rule survives its first double-figure test with no amendment, which is worth recording
because #483's own body offered it as a correction made from a single case. The label that
stayed is `Text...` — this document's §9 entry, the one `TWO_WINDOWS` names — so the one
member of `ij.text.TextWindow`'s group that #483 could not free is also the one member of
`ij.plugin.frame.Editor`'s that #495 could not.

What #495 adds is **two more ways for a group to shrink**, neither of which this document nor
`non-image-windows.md` §1 described, and both of which are a label being **re-filed**:

* `Startup Macros...` is re-filed *inside* the entry. It named this port's `Editor` and its own
  committed cell (`command-effects.tsv:378`) says `after = -` — no window entered
  `WindowManager` at all, because ij1-patcher diverts `IJ.open` to Fiji's Script Editor. The
  evidence was a **cell**.
* `Interactive Interpreter...` is re-filed *out of* the entry, onto `ij.macro.Interpreter`. Its
  sentence named this class too and became false the moment the class arrived; the evidence was
  a **ratchet** — `tests/test_simple_commands.py`'s *"no sentence this module raises names
  something PyFiji transcribes"*.

So the group fell by nine, the entry by eight and the queue by seven, and the two gaps are the
two re-filings. Neither instrument could have found the other's case, which is the reading
`non-image-windows.md`'s #495 addendum ends on and the thing the fourth of the seven should
carry over.

## 10. #528 — the file half of both classes, and a group of ten that finally emptied

[#528](https://github.com/aseeber/PyFiji/issues/528) built the two statements `Text File... `
and `Text...` were stopped at: `TextWindow`'s fourth constructor with `openFile`/`load` under
it, and the two `saveAs` methods behind `TextWriter.saveText`'s `instanceof` tests. Both rows
run, the queue falls 79 → 77, and `MECHANISM_NAMES` is flat at 34 because *a non-image
top-level window* still has twenty labels under it.

### 10.1 The fourth constructor is not `create`, and that is nine statements

The sharpest finding of the ticket is a negative. Three of `ij.text.TextWindow`'s four
constructors end in `create` (`:62`, `:79`, `:45`→`:56`); the fourth (`:141-154`) **does
not**. So a window opened from a text file gets:

| `create` (`:82-133`) | `TextWindow(path, w, h)` (`:141-154`) |
| --- | --- |
| `addMenuBar()` `:105` | — |
| `setFont()` `:106` | — |
| the `(Results)` title fold `:97-104` | — |
| `Prefs.getLocation` geometry `:108-125` | — |
| the ImageJ icon `:87-95` | — |
| `addFocusListener(this)` `:96` | — |
| `new TextPanel(title)` `:75` | `new TextPanel()` `:144` |
| `setSize` before registration | `setSize` between `addWindow` and `setWindow` |

**`File ▸ Save As...` is on every other `TextWindow` in ij1 and is not on this one.** The row
one submenu away that writes a text window to a file cannot be reached from the keyboard of
the window this row opens — which is observable, is ij1's, and is the reason #483 could build
the class and leave this label where it was.

### 10.2 `openFile` returns `true` on a file it could not read

`:230-251` has three exits and only one is a failure:

    :234-235   name==null        false   the chooser was cancelled; :153 disposes the window
    :243-246   the read threw    TRUE    IJ.error(e.getMessage()), and the window stays
    :248-250   it read           true    textPanel.setTitle(name), setTitle(name)

`:248-249` sit *below* the `catch`, so an unreadable file leaves an empty window still titled
`""` — one entry in `WindowManager.getNonImageTitles()` whose title is the empty string. The
`IJ.error` is the **one-argument** overload (`IJ.java:823-829`), which aborts the macro after
logging, so a driven row records both the error and a window.

`ij1/text_window.open_file` returns `(opened, name)` rather than a boolean for exactly this:
`name` is `None` on both arms that do not reach `:248`, so the caller's `if name is not None:
setWindowTitle(name)` *is* the error arm's behaviour rather than something a reader has to
remember.

### 10.3 `BufferedReader.readLine` knows three terminators and `str.splitlines()` knows eleven

`load` (`:266-273`) is a `while (true)` over `readLine()`, whose javadoc terminates a line on
`\n`, `\r` or `\r\n` and nothing else. Python's `str.splitlines()` adds `\v`, `\f`, `\x1c`,
`\x1d`, `\x1e`, `\x85`, U+2028 and U+2029.

**This row is the one place in the port that is pointed at an arbitrary file**, and the
reference cell for it opened a **TIFF** (`command-effects.tsv:52`, `wins=Results>Results|o.tif`)
— whose bytes contain `\x0b` and `\x0c` in quantity. So a `splitlines()` read would have
produced a different row count for the same file than ij1 did. `text_window.read_lines` is the
scan; it is `text_panel._java_split`'s finding on the reading side, and the same rule as
`xy_writer._write_bytes`: never let a Python convenience decide bytes ij1 decided.

### 10.4 One menu row, two writers, and they agree about nothing

`TextWriter.saveText` has two arms that write a file and the files are not the same shape:

| | `TextPanel.saveAs` (`:1010-1075`) | `Editor.saveAs` (`Editor.java:1315-1344`) |
| --- | --- | --- |
| picks a directory from | `OpenDialog.getDefaultDirectory()` | the **title's suffix** — `.txt`/`.ijm` → `Menus.getMacrosPath()`, else `getPlugInsPath()` |
| chooser | `SaveDialog("Save Table"\|"Save as Text", name, ext)` | the **four-argument** `SaveDialog("Save As...", dir, name, null)` |
| writes | `println` over the panel's rows, one trailing tab stripped per row, tabs → commas when the path ends `.csv` | `newLine()` over a `BufferedReader` re-split of `ta.getText()` |
| line endings | the platform's | the platform's, **and the text is normalised to them** |
| side effects | can rename the table *and* the window (`:1028-1034`) | sets `path`, `changes`, the window title and the static `defaultDir` |

The three captions are three strings and **one** macro key: `Macro.getValue` trims a key at
its first space and lower-cases it, so `Save Table`, `Save as Text` and `Save As...` all look
up `save` — which is why `path=` drives whichever arm a row lands in.

### 10.5 `TextPanel.saveAs`' `try` covers the stream and not the write

`:1048-1052` wraps the three stream constructors and stops. `save(pw)` and `pw.close()` are
outside it, so a path that cannot be opened is `IJ.error("Save As>Text", …)` **and
`return true`** — ij1 reports a failure and tells its caller the save succeeded — while a disk
that fills mid-write propagates out. That asymmetry is only transcribable if the writer is an
object of its own, which is why `text_panel._PrintWriter` exists;
`grep -rn "\.save(pw)" ij/` finds one call site in the whole tree, so the parameter costs
nothing.

Two more asymmetries in the same method: `:1019` null-guards `path` and `:1037` does not, so
`saveAs(null)` on a panel with no `ResultsTable` throws; and `saveAsCSV` is live for exactly
two statements (`:1057`, `:1059`), so `save(pw)` called directly always writes tabs.

### 10.6 What the group of ten says about #483's rule

§1's corrected rule — *the fall is the number of sentences that name the class and nothing
else* — bounded `ij.plugin.frame.Editor`'s group at ten and #495 freed nine. #528 frees the
tenth, and it took a third ticket because **the work was under neither class the label names**:
`TextPanel.saveAs` is a method of the panel #483 built and `Editor.saveAs` a method of the
window #495 built, and a sentence that names a class is paid by building the class only when
the class is where the row stops. The rule holds, one level finer: a sentence naming two
classes and two *methods* is paid by the methods.

### 10.7 What this leaves behind

* **`MeasurementsWriter.save`'s declared walk-past is discharged.** `:17-26` was a span
  deliberately not transcribed since #493, under the sentence *"each arm's body is
  `TextPanel.saveAs(path)`, which `ij1/text_panel.py` names among the eight methods it does
  not build"*. Both arms are built; neither fires, because no Results window is up here or in
  the reference, so the row's committed cell does not move. A divergence paid correctly turns
  into unreachable *state* rather than an absent method.
* **`conftest` gained a tenth door and it is the first that reads the disk.**
  `text_window.file_show_listener` is the fourth constructor's seam. A leaked window paints; a
  leaked file door paints *and* reads whatever the last `path=` option pointed at.
* **`_build_plug_in_frame` gained its first `None` guard.** `TextWindow.from_file` is the one
  factory in the tree that can answer nothing, because `:153` disposes a window whose chooser
  was cancelled.
* **`port_barrier`'s `unresolved` column moved for the first time**, 4 → 5 over ten landings.
  `TextPanel.get_text_window`'s only call is `text_window.is_text_window`, a module function
  where ij1 has `instanceof`, so the walk can neither reach a raise through it nor rule one
  out. The module-function blind spot, reached from a direction that lands in the third column
  rather than in `refuses`.
* **`Editor.saveAs` can throw where ij1 throws.** `:1318`'s
  `defaultDir.startsWith(Menus.getPlugInsPath())` is a `NullPointerException` on an install
  with no plugins directory and a `TypeError` here, for the same three conjuncts. Transcribed
  rather than guarded: a guard would be this port inventing an arm.
* **`Prefs.set(DEFAULT_DIR, defaultDir)` (`:1338-1339`) still has no counterpart.**
  `ij1/editor.DEFAULT_DIR_KEY` is declared and not read, which is that module's standing
  ruling on all six of its preference names — unchanged by this ticket and now reached by a
  live statement rather than by a refusal.
* **Two writers still have no `Recorder`.** `TextPanel.saveAs:1064-1071` is three arms writing
  two strings and `Editor.saveAs:1340-1341` is a fourth; PyFiji has no macro recorder, which
  is `open_dialog.get_file_name`'s ruling.
