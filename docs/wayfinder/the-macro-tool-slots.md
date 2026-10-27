# The toolbar's macro-tool slots — #615

**[Benchmark, Control Panel and Magic Montage Tools](https://github.com/aseeber/PyFiji/issues/615).**
`Image > Stacks > Tools  > Magic Montage Tools` runs on both ADR 0014 specimens;
`the toolbar's macro-tool slots` leaves `command_survey.MECHANISM_NAMES`; `Benchmark` and
`Control Panel...` are accounted for and still refuse, each with a sentence that is true
now and was not before.

Read `src/pyfiji/ij1/toolbar.py`, `src/pyfiji/ij1/macro_installer.py` and
`tests/test_simple_commands.py`. This is the part that does not belong in any of them.

No launch, no desktop lock, no capture, no `jjs`.

## 1. The entry that named one label for its whole life

`the toolbar's macro-tool slots` was written into `MECHANISM_NAMES` by
[#147](https://github.com/aseeber/PyFiji/issues/147) and paid here, 468 issue numbers later.
In between it gated **one** label — `Magic Montage Tools` — and never gained or lost one.
Every other retirement this table has had took a name that gated two rows, or seven, or
eighteen.

That makes it the only clean measurement of a sentence the queue's own pane prints as a
caution: *one label here is one label that runs the day that mechanism lands*. For
`IJ.setAutoThreshold` that is false by two statements (§4). Here it was exact, because
there was nothing else behind the name.

**The refusal was accurate in both of its conjuncts and said nothing about which one cost.**
`simple_commands.NOT_TRANSCRIBED["magic"]` read

> MacroInstaller.installFromIJJar and the toolbar's macro-tool slots (SimpleCommands.java:203-211)

and both names were right. `openFromIJJar` is one method over a resource tree
`src/pyfiji/ij1/macros/` already had — PyFiji's jar is that package, which is the same
reading `Macro_Runner.runMacroFromIJJar` has used since #586. The second conjunct is
`names`/`icons`/`tools`/`menus`, `addTool`'s slot search and name/icon split, `installMenu`,
`resetTools`, `isValidTool`, `setTool`, `installStartupMacrosTools` and both overloads of
`addMacroTool`. A refusal naming two mechanisms is priced by the queue at one label either
way, and `mechanism_reach.SITES` had the same blind spot from the other side (§6).

## 2. The row

`command-effects.tsv:200` is `-` and `-`, `OK` at 46 ms on both specimens, and that is
**all it can ever say**: `SimpleCommands.java:211`'s `catch (Exception e) {}` is empty, so a
cell of `-` is what a failed install leaves too. The slots are the only witness.

What a click does, measured:

| | before | after |
| --- | --- | --- |
| custom slots filled (`names[15..21]`) | 6 of 7, seeded | **7 of 7** |
| `Plugins > Macros` rows | 7 | **16** |
| `Menus.macroNames` | 0 | **18** |
| image popup rows | 11, props-built | **25** |
| slots with a "more modes" triangle | 3 | **1** |
| `Toolbar.getToolId()` | `RECTANGLE` | `RECTANGLE` |

Seven tools and exactly seven custom slots, `CUSTOM1`..`CUSTOM7`, which is why `addTool`'s
strip-growth arm (`:1755-1764`) is unreachable from this row and is refused rather than
half-written: the arithmetic without `IJ.getInstance().pack()` would draw eight buttons into
a 609 px strip.

Eighteen declarations become **nine** menu rows, not ten, and the missing one is §3.

### The oracle is not the `command-effects` cell

`docs/wayfinder/menu-census.mr.a.tsv` holds this row **driven through a real Fiji**, by
[#175](https://github.com/aseeber/PyFiji/issues/175), and its `tools` column is ij1's own
`names[]` array read out either side of the click:

```
n7/x0/of23/15:Developer Menu Tool|…|22:"More Tools" menu (switch toolsets or add tools)
  >
n8/x0/of23/15:Auto Montage Action Tool|16:Select Panels Tool|17:Montage Shuffler Tool|
             18:Annotation Tool|19:Montage Sync Tool|20:Magic Montage Menu Tool|
             21:Magic Montage Help Action Tool|22:"More Tools" menu (…)
```

`tests/test_simple_commands.py` reproduces that string **term for term** —
`test_the_seven_slots_reproduce_the_driven_census_name_for_name` — and three more of the
five surfaces #175 measured:

| column | measured | reproduced |
| --- | --- | --- |
| `tools` | `n7/x0/of23/…` → `n8/x0/of23/…` | **both halves, name for name** |
| `macros` | `12:…` → `16:Install...\|…\|Change Montage Layout` | **the sixteen labels, in order** |
| `shortcuts` | `57/1/74` → `62/0` | **the five: F1–F5, keyed by code** |
| `tool` / `frame` | `0:rectangle` → same, `625x116` → same | **unchanged, and `x0` is why** |
| `menutool` | `15:20\|16:19\|17:52` → `15:0\|16:0\|17:0\|20:25` | **`20:25` only** — §10 |

Three terms of that first cell are findings rather than bookkeeping. **`x0`** says the strip
never grew, which is why `addTool`'s `:1755-1764` arm is refused rather than half-written.
**`n8`** counts the More-Tools slot at 22, which survives because `resetTools`' bound is
`getNumTools()-1` *exclusive* — and `Toolbar.java:143-144` is why there is anything in it to
leave, a constructor assignment this port did not have until #615 and could not have
reproduced the count without. And the **`before`** half is Fiji's six seeded tools, which is
what `toolbar.seed_slots` stands in for.

The reference carries a **second** row for this label, `pos=arm`, driven with
*"shift DOWN: Toolbar.showCode"* — and its `tools` cell reads `n7` on both sides. So the
shift arm installs nothing, measured, and this port's inability to enter it (nothing writes
`IJ.setKeyDown`) costs the slots exactly nothing. The test asserts that too, because it is
the only evidence either way for an arm that is unreachable here.

## 3. `Annotation Tool Options` is excluded three times and this port had two of them

`macro "Annotation Tool Options"` is in `MagicMontageTools.txt:177` and is none of the three
things a macro can be:

* **not a tool** — `isTool` (`MacroInstaller.java:102`) wants a hyphen *and* the word
  `Tool`, and this name has no hyphen;
* **not counted in `nMacros`** — `:103`'s `!name.contains("Tool Options")`;
* **not a `Plugins > Macros` row** — `:155`'s
  `else if (!(name.contains("Tool Options") && isPluginsMacrosMenu))`.

`ij1/macro_installer.install` had the first two and not the third, since #65. Nothing could
see it, because **no file this port had ever installed declared such a macro**: ij1's own
`StartupMacros.txt` has none and Fiji's `StartupMacros.fiji.ijm` has none.

Beside it, the same arm had `resetMenu` hoisted **above** both row branches where ij1 calls
it **inside** each (`:138`, `:156`). The difference is a file whose only non-tool macros are
`Tool Options` ones: ij1 takes neither branch and leaves the previous file's rows standing,
and this port would have cleared the menu. Both corrected here.

## 4. `Benchmark`'s filing is correct and the sentence under it was not

The ticket's premise was that `Benchmark` is misfiled on `IJ.setAutoThreshold` because it
passes `"Default"`, the arm [#555](https://github.com/aseeber/PyFiji/issues/555) built.
**The refusal sentence already says that, in full**, and names where the click now stops.
What is filed in `MECHANISM_NAMES` is the sentence's *lead*, because
`command_survey.mechanism_named` matches the first pattern it finds and has no opinion about
the rest of the paragraph — #614's finding — and the lead is `IJ.setAutoThreshold` because
that is the method the sentence is about.

Re-pointing it is still impossible for the reason #555 measured and #564 confirmed:
`Benchmark.analyzeParticles:101` reaches `ParticleAnalyzer` through
`IJ.run(imp, "Analyze Particles...", …)`, and **a command string is not an edge in ij1's call
graph**, so `mechanism_reach --check` refuses the `SITES` node in one line.

**What was wrong is one clause of `particle_analyzer.NOT_TRANSCRIBED["composite"]`**, and it
was wrong twice:

> … and it needs the ShapeRoi ADR 0007 section 6 leaves out

`ij1/shape_roi.py` has existed since [#548](https://github.com/aseeber/PyFiji/issues/548), so
the class is not left out; and ADR 0007 §6 does not contain the string `ShapeRoi` at all —
the eleven-subclass exclusion is at `:117` and `:177`, and what §6 declines by name is
`java.awt.geom.Area`.

The sharper half is that **#548 wrote the rule this sentence breaks and corrected five others
by it**: *a refusal that names a class rather than a statement goes stale the day the class
lands; one that names the statement does not.* This one was not among the five, so it went
stale on the commit that wrote the rule and stayed stale for 67 tickets. The successor names
statements: `ThresholdToSelection.getRoi:411-415` ends `new ShapeRoi(path).trySimplify()`,
and `trySimplify` is one of the seven parser methods `shape_roi.py:88-91` declines — so
building `ShapeRoi` **did not and could not** unblock the arm. Above it, `getRoi:233-416` is
180 lines of raster outline tracing with no counterpart here.

And the row would not run if the arm were paid: `Benchmark.run` is 62 counted operations on
a 5000x5000 16-bit image, ij1 itself takes 14,766 ms, and the cell checks `rtn=1886`
exactly — `Benchmark.java:113`'s own self-check constant.

## 5. `Control Panel...` still refuses, and its ledger was wrong in two directions

`ij1/control_panel.py`'s opening sentence said *"three of `load()`'s six statements are
transcribed here"* over a table listing **four** `built` rows, and `load()` has **seven**
statements: `:79`'s `restoreVisiblePanels()` is in that module's own *WHAT IS NOT
TRANSCRIBED* section and was in no line of the ledger.

One sentence wrong about its own table, the table wrong about `load`, and the two errors
pointing in opposite directions — which is why neither looked like a slip.
`tests/test_utilities_rows.py:550` has said *"`load`'s four transcribed statements run, and
the fifth refuses"* throughout. The pin was right and the prose was not, for 252 tickets, and
[#607](https://github.com/aseeber/PyFiji/issues/607)'s issue body repeated the *three*.

The mechanism is unchanged: `TreePanel` is two thirds of a 1,092-line file, a `JFrame` over a
`JTree` built from the menus, and `a non-image top-level window` keeps the label.

## 6. Three mechanism entries in a row were mis-seeded, in three different ways

`mechanism_reach.SITES` seeded this entry with `("ij.gui.Toolbar", "addTool")` and
`("ij.plugin.tool.PlugInTool", "<init>")`. The second is the base class of eleven ij1 tools —
`ArrowTool`, `BrushTool`, `OverlayBrushTool`, `PixelInspectionTool` and the rest — and **the
one label behind this name touched none of them**. It reached the slots through
`MacroToolRunner`, which is a `PlugInTool` and is the only one this port has a line of. So
the entry's columns were widened by the whole of `ij.plugin.tool` and its last committed
reading, `name 92 330 422` and `sealed 374 48 422`, is that inflation.

Read with the two before it:

| ticket | entry | mis-seeding | symptom |
| --- | --- | --- | --- |
| #614 | a listener registry | too **narrow** — ij1 had no node, so first callers stood in | `sealed` measured how many rows touch a window |
| #613 | `IJ.selectWindow` | too **wide within ij1** — both overloads, where the row reached one | counted every class selecting a window by title |
| #615 | the toolbar's macro-tool slots | **outside the port's reach** — a base class with eleven subclasses, none of them reachable | counted every class that constructs any tool |

Three causes, one symptom, and `--check` saw none of them: a site set is authored, and the
only thing that grades it is a reader asking what the row actually stops on.

## 7. `tool_id` was off by one for nine slots and nothing could ask

`ij1/toolbar.tool_id`'s custom arm was `index + 3`, lifted from `Toolbar.java:1122`. ij1's
`toolID(int x)` reads an index taken **after** `:1107` has subtracted the 9 px gap, so ij1's
first custom slot is index 12 and `12+3` is `CUSTOM1`. `tool_at` here does the gap arithmetic
the other way — it adds `buttonWidth-gapSize` back, which is what makes a custom slot's index
the *drawing* index `button_x` and `draw_toolbar` use — so the first custom slot is index 13,
and `13+3` was `CUSTOM2`. Every custom slot answered one id high; the More-Tools slot
answered 23, which is `getNumTools()` and not a tool.

**The old docstring stated the defect as a feature**: *"`default: return index + 3`, which
lands `CUSTOM1 = 15` on index 12"* — a true sentence about ij1, beside a function nothing
ever called with 12, because `tool_at` cannot return it (12 is the gap and the answer there
is `None`). The arm's one caller was `ui/canvas.py`'s three
`tool_id(self.win.app.toolbar.current)` reads, which matter only after a click on a custom
slot, and no test had clicked one.

It was found by `ui/toolbar.Toolbar.current` becoming a property over `Toolbar.current`,
which makes the round trip `tool_index(tool_id(i)) == i` load-bearing. It is false for
exactly nine indices.

`tests/test_toolbar.py::test_tool_id_agrees_with_ij1s_own_method_over_every_slot_on_the_strip`
is the oracle, and it is a comparison against **ij1's method** rather than against a list of
twenty ids: `_ij1_tool_id` is `toolID` written out with `:1107`'s gap subtraction included,
and the test drives both functions from the same screen x. A pinned list would have been
assertion against yesterday's output, which is #14's ruling one file over.

A note on `_TOOL_IDS` said the two switches *are not* each other's inverse. They are not, in
ij1, because they speak different index spaces. PyFiji has one index space, so here they
agree — and the note was reporting the defect rather than a property of ij1.

## 8. ij1 ships a macro file with an unbalanced parenthesis and swallows it

`MagicMontageTools.txt:17-22` is

```
var commands = newArray("Copy", "Paste","-", …, "Copy to System"));
```

— one `(` and two `)`. It is **not** an error in 1.54p, and finding out why decides whether
this row's popups exist at all. `Interpreter.doVar` (`:1308-1325`) reads the token after the
array, finds it is not a comma, calls `putTokenBack()` and breaks; `saveGlobals2`'s switch
(`:218-226`) has an **empty `default:`**, so the token it put back is read once more and
discarded. Both `newMenu` calls at `:24-25` therefore run, and `pgm.getMenus()` holds twenty-
five rows under two names.

That matters because `macro_installer.menu_declarations` is a scan where ij1 has an
interpreter, and this file is the first one installed here that names its array through a
**variable** rather than inline. A scan reading only the inline form would have dropped both
menus, left the image popup on its eleven props rows and the Menu Tool's slot without its
triangle — and the committed cell would still have been `-`. One level of indirection is now
resolved and declared; two are not, and a `var` whose right-hand side is not a literal
`newArray` is still refused whole.

## 9. `installFile`'s one statement, and why Fiji's toolbar is not StartupMacros'

`toolbar.restore_tools` read its file and called `install` directly for 550 tickets. ij1's
`Toolbar.installStartupMacros:1628` calls `MacroInstaller.installFile`, whose `:249-250` is

```java
if (isStartupMacros && !Toolbar.installStartupMacrosTools()) installTools = false;
```

and `installStartupMacrosTools` (`Toolbar.java:2101-2104`) answers **false** on any install
whose `toolbar.tool00` preference names a tool. The measured install's does —
`fiji_toolset.MACRO_TOOLS` records `Developer Menu Tool` in slot 13 — so Fiji's startup set
installs its *menu rows* and not its tools, and `installStartupTools` puts the preferences'
tools in afterwards.

Indistinguishable while the toolbar block was unwritten, and not afterwards: without that
statement, installing Fiji's startup set would have sent its four `… Built-in Tool` macros
into `installBuiltinTool`'s refusal. The row that revealed it is in another submenu entirely.

## 10. Declared and not paid

* **`Toolbar.setPrefs`** (`:1884-1900`), the `toolbar.tool0N` write that is the **single**-
  tool overload's last statement. It is reached by `installSingleTool` and by `install`'s
  `toolCount==1` branch, so a one-tool macro file gets its slot, its icon and its popup and
  then the session cannot remember it. `Magic Montage Tools` has seven tools and takes the
  set overload, which never calls it. PyFiji writes no preferences (ADR 0011) and
  `ij1/prefs.py` has no string-keyed setter at all — `Prefs.set` takes a `Key` from an
  audited registry — so paying this is a prefs-registry ticket and not a toolbar one.
* **`Toolbar.installBuiltinTool`** (`:2022-2076`), eleven `ij.plugin.tool.*` classes.
* **`Toolbar.setTool2`** (`:870-903`): a `Graphics2D` redraw of two buttons,
  `Recorder.record("setTool", name)` and `IJ.notifyEventListeners(TOOL_CHANGED)`.
  `set_current` is the assignment alone, which is what a click on the strip uses.
* **`addTool`'s strip-growth arm** (`:1755-1764`) and `IJ.getInstance().pack()`.
* **`ij.macro.MacroRunner`**, which both `MacroToolRunner` delegations need. A click on an
  installed slot refuses by that name. Not a `MENU_GAPS` entry, because no click of the row
  reaches it — #599's shape, and the fourth row of this class to carry one.
* **`macroStarts`**, the token address each macro's body begins at. `macro_names` scans text
  where ij1 walks a token array, so there is no address to start a runner at.
* **`seed_slots`' `has_menu`**, which stays a measurement. Deriving it means shipping
  `/macros/DeveloperMenuTool.txt`, `StacksMenuTool.txt` and `LUTMenuTool.txt` (634, 663 and
  554 bytes) the way `MagicMontageTools.txt` is shipped — and that still would not finish
  it, because `Pencil Tool` and `Paintbrush Tool` are `ij.plugin.tool.BrushTool` and
  `installStartupTools` reads seven preferences this port does not write.
* **`install:207-209`**, `IJ.showStatus(nMacros + " macros installed")`, and `:184-187`'s
  `instance` static, and `:188-190`'s shortcuts-in-use notice whose argument `add_shortcut`
  returns on rather than collecting, and `:191-206`'s anonymous-name fallback.
* **`MenuItem.enabled`** has one writer (`installMenu`'s `*` prefix) and
  `MagicMontageTools.txt` spells no `*`, so the arm is transcribed and undriven.

## 11. What moved

All read off the tools, not off this page.

| | before | after |
| --- | --- | --- |
| mechanism queue, labels | 25 | **24** |
| `MECHANISM_NAMES` | 16 | **15** |
| `mechanism-reach.tsv` | 16 entries | **15**, `0 6` a tenth time, every surviving line byte-identical |
| `port_barrier` | 877/1220/1 over 2098 | **883/1230/1 over 2114** — 16 arrived, none left, none flipped |
| `MODULES` | 303 | **304** |
| `REFUSING_DEFS` | 334 | **339** |
| `WHOLE_BODY_REFUSALS` | 81 | **83** |
| `silent_arms` corpus | 566 over 178 files | **567 over 178** — one file moved, and not one the landing built in |
| `silent_arms.ROW_EXPOSURE` | 212 | **213** |
| `BACKLOG_ROWS` | 65 | **64** |
| `BACKLOG_GROUPS` | 23 | **22** |
| `TICKETS` | 19 | **19** |
| rival `(submenu, tier)` census | (23, 15) | **(22, 12)** |
| `claim_audit` residue | 25 classes | **25** |
| `check_sweep` population | 60 | **60** |

Three readings are worth a sentence each.

**`port_barrier` moved by sixteen and none of the sixteen is the mechanism.** All sixteen
belong to `MacroInstaller` and `MacroToolRunner`; the ~280 lines of `ij1/toolbar.py` that
*are* the macro-tool slots are invisible to that census, because `transcribed_methods`
requires a Python **class** named after the ij1 class and `ij1/toolbar.py` is a module of free
functions. `--method Toolbar.add_tool` answers `refuses` with 318 refusals behind it. So the
tool's population and its resolver disagree about what has been transcribed, and the
disagreement is exactly the set of ij1 classes this port answered with free functions.

**Everything `silent_arms` could see about this landing moved by zero.** Measured per file
against a worktree at the previous commit: two new modules, 280 lines of `ij1/toolbar.py` and
five `raise NotTranscribed` sites moved the corpus not at all, because a raise is not a named
absence — it is the opposite. The **one** file that moved is `ij1/control_panel.py`, 4 → 5, on
the paragraph correcting §5's ledger, in a submenu this landing built nothing in. And
`ROW_EXPOSURE` moved for a third reason again, a *registration*. The first landing on which
the two numbers are visibly independent.

**`claim_audit`'s residue is flat**, and that is a property of the name: the sentence that
left spelled a noun phrase rather than a class, so there was nothing for the residue to lose.

`simple_commands` now has **all 24** of its rows exposed in `silent_arms --rows`, one landing
after `commands 10` became the first module to reach all of its rows. Both are hub classes
whose last gaps are being paid one at a time; neither number can fall again.

And `ij.plugin.SimpleCommands` — 14 backlog groups and 91 of the graph's 147 shared-class
group pairs when #147 measured it — **is no longer a maximal-span class**. It falls to three
groups against `ij.plugin.Selection`'s four. One landing after the two tied, which is as long
as a tie between a class being drained and a class standing still was ever going to last.
