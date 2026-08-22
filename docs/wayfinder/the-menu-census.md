# The menu census: two rows that rebuild the surface, and the branch a click takes

[#175](https://github.com/aseeber/PyFiji/issues/175). `Help ▸ Refresh Menus` and
`Image ▸ Stacks ▸ Tools  ▸ Magic Montage Tools` are both ruled `instrument gap` in
`docs/wayfinder/empty-cells.tsv`, and both write a surface no watched key reads. The instrument
is `tools/menu_census.js`; `python tools/menu_census.py --check` holds four committed tables to
the ruling below and `--rows` / `--terms` print it.

```
python tools/fiji_locks.py --launch tools/menu_census.js --env PYFIJI_MC_RUN=rm --env PYFIJI_MC_SPECIMEN=a
   (and rm/b, mr/a, mr/b)
python tools/menu_census.py --check
```

`OK: 4 launches, 7 positions, 14 terms; 12 of 14 invariant across specimens; Refresh Menus loses
105 commands and 126 leaves; 11 terms leak into 1806 cells and restoreStatics() puts all of them
back`

## 1. The first question: neither read is needed

The ticket asked whether the native `MN_GETHMENU` label read can happen inside the harness's own
launch, or whether it needs `tools/menutree.py`'s separate pass. **Neither.**

ij1's menu bar is a `java.awt.MenuBar` (`Menus.java:859`), and on Windows AWT builds the real
`HMENU` *from* that object. The direction of the data flow settles it: the native side cannot
carry a label the Java side does not have. So the label-path digest is a walk over
`getMenuCount()` / `getMenu(i)` / `getItemCount()` / `getItem(j).getLabel()` — ordinary Java,
inside the same launch, no Win32 binding, and the `desktop` lock is not involved because nothing
is shown and no pointer is grabbed. `MN_GETHMENU` is technique 4's answer to a **geometry**
question, item rectangles, which `MenuBar` really does not expose; that is what
[#110](https://github.com/aseeber/PyFiji/issues/110) and
[#111](https://github.com/aseeber/PyFiji/issues/111) needed it for.

And the reading **joins** to one this repo already owns. `pyfiji.fiji_menubar.LABEL_WIDTHS` holds
eight top-level items measured off the running Fiji's real `HMENU` by `tools/native_menubar.py`;
`menu_census.py --check` asserts the Java-side top-level labels equal them, in every row of every
table. Two surfaces joined with no launch — measuring.md's #111 lesson, that a reference you
already own is cheaper than a launch and a measured column with no reader is an unspent asset.

### The trap is the defensive fix, not the naive walk

`Menus.addMenuBar` sends `Help` through `mbar.setHelpMenu(result)` and every other top-level menu
through `mbar.add(result)` (`Menus.java:859-863`). That reads exactly like a menu
`getMenuCount()` will not count — so the first draft of this instrument walked `getMenuCount()`
**and then** `getHelpMenu()`, precisely to avoid omitting the menu `Refresh Menus` lives in.

That is the bug. `java.awt.MenuBar.setHelpMenu(m)` calls `add(m)` itself when `m` is not already
parented, so the help menu **is** one of the counted menus and the extra walk counts it twice.
The dry run printed `File|Edit|Image|Process|Analyze|Plugins|Window|Help|Help` and nine top-level
menus where the bar has eight. Measured, not read — a three-line `jjs` probe on a bare `MenuBar`
answers `getMenuCount() == 3` for two `add`s and one `setHelpMenu`, and `2` when the help menu was
added first.

The instrument keeps the second walk, guarded on object identity, so the field reads `8+0` today
and would read `8+1` on a build of AWT where `setHelpMenu` stopped adding. **A defensive read that
cannot say whether it fired is not defensive.**

## 2. The second question: the leak, and why the two rows are not symmetric

`reset()` undoes neither surface. 11 of the 14 terms differ from the control after the walk, in
both orders and both specimens. Only three never move: `barlabels`, `tool` and `frame`.

The run-order answer is the **asymmetry**, and it is arithmetic off the corpus rather than a
judgement. A term first moved by row *i* contaminates `423 − i` later cells.

| | corpus index | terms it moves | reach per term | cells |
| --- | --- | --- | --- | --- |
| `Magic Montage Tools` | 198 | 8 | 225 | 1,800 |
| `Refresh Menus` | 421 | 6 (3 of them shared) | 2 | 6 |

**1,806 cells**, against [#174](https://github.com/aseeber/PyFiji/issues/174)'s 1,034 and
[#173](https://github.com/aseeber/PyFiji/issues/173)'s 178. So:

* **`Refresh Menus` stays where it is.** At index 421 of 424 it is already almost last, and its
  leak is nearly free where it sits. If either of its terms becomes a key, the run order needs no
  change at all — which is a cheaper answer than the ticket expected.
* **`Magic Montage Tools` needs the real repair**, because 225 rows follow it.

### `Refresh Menus` is the other row's repair, and it arrives 222 rows late

This is what the `mr` order is for. Driven **after** `Magic Montage Tools`, `Refresh Menus`
re-installs the startup macro set (`Menus.java:1710`) and puts **four of the five** surfaces the
other row wrote back to the control's exact reading: `tools`, `macros`, `popup`, `shortcuts`. The
`mr` sentinel leaks 7 terms where `rm`'s leaks 11, and the difference is exactly those four.

It does not repair the fifth. `menutool` comes back to the control's three popups **plus an
orphan**: `Toolbar.resetTools` (`:1851-1860`) calls `menus[i].removeAll()` without nulling
`menus[i]`, so slot 20 keeps an empty `PopupMenu` belonging to a tool that no longer has a menu.

And it is 222 rows too late to be of any use to the walk. The repair has to be code.

## 3. The repair, and the third instance of one lesson

`restoreStatics()` returns every one of the 14 terms to the control's reading in all four
launches, residue **0**. It is two halves:

* **Every non-final static of `ij.Menus` and `ij.plugin.MacroInstaller`, enumerated by
  reflection** rather than by hand, because `addMenuBar` reassigns a dozen of them and a written
  list would go stale. Plus `Frame.setMenuBar` — the bar is a static *and* a property of the
  frame, and writing one without the other leaves a state no launch ever starts in.
* **The contents of every Map or Collection among them, refilled IN PLACE**, and the same for
  `Toolbar`'s four arrays and the `PopupMenu` objects inside them.

That second half is the lesson, and it is now the **third** instance in this repo:

| what | who mutates it in place | who found it |
| --- | --- | --- |
| `Menus.pluginsPrefs` | `savePreferences` / `installPlugins` close over the Vector | #174, by reading |
| `Menus.getShortcuts()` | `MacroInstaller.addShortcut` puts into the live table | #175, by residue |
| `Toolbar.menus[i]` | `Toolbar.resetTools` empties the popups | #175, by residue |

**A restore that writes references undoes assignment and nothing else.** In both of this
session's cases the reference-only restore looked complete and the `<reset+restore>` row read a
residue — `shortcuts` in one draft, `menutool` in the next. Neither was found by reading the
source. `CONTEXT.md`'s hundred-and-twenty-first caution is this, and the operational half is that
the control/sentinel/restore trio has to be in the same launch as the leak, or the residue is
invisible.

## 4. `Magic Montage Tools` against its three predictions

One exact, one confirmed, one half right.

**Exact — a replaced popup carrying the set's own command list.** `popup` 13 items → 25, and the
25 are `MagicMontageTools.txt`'s own `commands` array: 18 labels and 7 separators, through
`MacroInstaller.installPopupMenu` (`:306-320`), which does `popup.removeAll()` on the live static
so already-open image canvases keep the object and get the new items.

**Confirmed — `tool` unchanged**, `0:rectangle` on both sides. Both doors are shut:
`MacroInstaller:179-180` needs the current tool to be `>= CUSTOM1`, and `Toolbar.addTool`'s
Action-Tool branch needs `tool == current`.

**Half right — "seven new tool slots".** Seven macro tools *are* installed, but
`addMacroTool(name, mi, 0)` calls `resetTools()` first (`Toolbar.java:1826-1830`), so they
**replace** the Fiji startup set's six: slots 15–20 are overwritten and only slot 21 is new. The
loop is `i < getNumTools()-1`, so `"More Tools"` at 22 survives, and the filled count goes
`n7` → `n8` rather than 7 → 14. `nExtraTools` stays 0, so the button row never grows, no
`IJ.getInstance().pack()` runs, and `frame` holds at `625x116` — which the prediction, read
literally, would have implied moving.

**And two surfaces no discharge named.** `menutool`: the three Fiji startup *menu* tools' own
popups (20, 19 and 52 items) are emptied in place, and a 25-item one appears at slot 20.
`shortcuts`: `getShortcuts()` gains F1–F5 (57 → 62) **and** `getMacroShortcuts()` goes 1 → 0,
dropping the startup set's `j` (`Save As JPEG...`). `macros` is worse than "items added" too:
`resetMenu` truncates `Plugins ▸ Macros` to `MACROS_MENU_COMMANDS = 7` first, so the five Fiji
startup-set items below it are **lost** as well as nine gained, 12 → 16.

## 5. `Refresh Menus` makes this Fiji smaller, and answers OK

The discharge guessed that diffing the bar would catch "Fiji's patched `runAfterRefreshMenus()`
re-adding the SciJava rows". It catches the opposite, and the opposite is a defect:

| | before | after |
| --- | --- | --- |
| menu bar submenus | 108 | 95 |
| menu bar leaves | 1144 | 1018 |
| `Menus.getCommands()` | 917 | **812** |
| `Window` menu items | 10 | 6 |

**105 commands and 126 menu leaves are gone until the next restart.** `ij1-patcher` rewrites
`Menus.updateImageJMenus` to append `ij.IJ._hooks.runAfterRefreshMenus()`, and
`DefaultLegacyHooks` implements that by iterating SciJava `LegacyPostRefreshMenus` plugins — of
which **no jar in this install declares one**. All 548 jars under `<fiji>/jars` and
`<fiji>/plugins` were scanned for a `META-INF/json/org.scijava.plugin.Plugin` entry naming it;
zero. So the hook exists, runs, and re-adds nothing, and whatever `Menus.addMenuBar` could not
find in `plugins/` stays gone.

The `Window` menu row is separately worth having: after the rebuild it no longer lists windows
that are **on screen**. `second`, `s.tif` and `Console` all vanish from it while their windows
stay open.

The row's outcome is `OK`, its `ms` is 373–548 across four launches — not the 3228/1377 the
ruling recorded — and it opens a **modal box titled `Message`** that the committed reference
records as `dlg=-`. The one-argument `IJ.showMessage(msg)` form that produces that title has no
caller on this path inside ij1, so the box is Fiji's. Reported to
[#187](https://github.com/aseeber/PyFiji/issues/187) rather than ruled here.

## 6. A whole-bar digest is specimen-dependent by construction

ij1 writes each open image's **size** into its `Window`-menu label, so the same specimen reads
`s.tif 68K` on rung a and `s.tif 192K` on rung b. Every other column of these tables is invariant
across specimens; `menubar` and `winmenu` are not, for that one reason.

So the census carries **both** forms, and the pair is the finding rather than the prose:
`menubar` over the whole bar, and `menubarx` with the `Window` menu's contents replaced by their
count. `menubarx` is invariant. **A `menubar` key in the first form would tier all 424 rows
`specimen-dependent`** — the exact defect [#163](https://github.com/aseeber/PyFiji/issues/163) and
[#185](https://github.com/aseeber/PyFiji/issues/185) are about — and it would do it silently,
because the digest looks like a digest either way. `File ▸ Open Recent` is excluded the same way,
and for a second reason: fifteen absolute paths are a redaction leak as well as a reading of the
operator.

## 7. The finding with the widest reach: the command layer is not the click

`IJ.run(String, String)` sets `IJ.macroRunning = true` around the `Executer` and clears it after
(`IJ.java:324-327`). A user's click does not go that way: `ImageJ.actionPerformed` builds an
`Executer` and starts it, and `Executer.run()` (`:54-84`) never touches the flag.

`MacroInstaller.install()` reads exactly that flag at `:112` —
`autoRunCount==0 && !openingStartupMacrosInEditor && !IJ.isMacro()`. So on the **click** path the
startup macro set's `AutoRun` program is parked in `autoRunPgm` / `autoRunAddress` /
`autoRunName` for a later `MacroInstaller.autoRun()` that only `ImageJ`'s constructor ever calls,
and on the **harness's** path it is not parked at all.

Measured both ways in the same launch, four launches out of four:

```
first / second (IJ.run)          macroinst  gen1/unarmed/AutoRun > gen2/unarmed/AutoRun
click          (new Executer)    macroinst  gen1/unarmed/AutoRun > gen4/ARMED/AutoRun
```

One row, one label, two arms, and the difference is three statics no key watches. It also happens
to be why this row does **not** re-run Fiji's `macros/AutoRun/` chain — which reaches
`plugins/Scripts/Plugins/AutoRun/Check_Required_Update_Sites.js`, so a row that did re-run it
would be a row that touches the network.

**And the population is not one row.** `IJ.isMacro()` / `IJ.macroRunning()` are read at **175
sites over 71 files** of the pinned ij1 source outside `IJ.java` itself, and **132 of the 424
corpus rows** are backed by one of those files. That is an upper bound — a mention is not a gate,
[#150](https://github.com/aseeber/PyFiji/issues/150)'s rule — but every one of the 424 reference
rows was driven with the flag **true**, so any `!IJ.isMacro()` branch in ij1 is a branch the whole
reference took one side of, and it is not the side a user gets. The sites are not obscure:
`NonBlockingGenericDialog:24,26`, `GUI:161`, `ImageWindow` in six places, `ImagePlus` in nine.
That is windows, dialogs and positions.

## 8. What this does not settle

* **Which of the 132 rows actually reach a flag read.** The count is a class-level upper bound;
  turning it into a population is a signature question of the kind
  [#164](https://github.com/aseeber/PyFiji/issues/164) settled for reachability, and it has its
  own ticket.
* **Why the committed reference records `dlg=-` and 8023 ms for `Refresh Menus`** where four fresh
  launches record a `Message` box and 373–548 ms. Two candidates — a dismisser that could not see
  it, or an install that has changed since (the jar
  [#170](https://github.com/aseeber/PyFiji/issues/170) found entered `plugins/` on 2026-08-01) —
  and this session picked neither. #187 has it.
* **What the `Message` box says.** The dismisser records titles, not bodies, and clicking it is
  what let the walk finish. Widening it to capture the body is a change to the dismisser, not to
  this census.
* **Whether `menubarx` is the right form for a key.** It is the invariant one, which is
  necessary and not sufficient; whether ij1's two counts alone would do, without any digest, is
  [#202](https://github.com/aseeber/PyFiji/issues/202)'s call.
* **The shift arm's window.** `Toolbar.showCode` opens an ij1 `Editor` that **does** register with
  `WindowManager` (`winmenu` gains `Editor`), unlike the Script Editor
  [#172](https://github.com/aseeber/PyFiji/issues/172) measured. One data point, not a rule about
  which editor Fiji substitutes where.
