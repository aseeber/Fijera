---
status: accepted
date: 2026-07-27
deciders: aseeber
supersedes:
superseded-by:
---

# 13. The search field works and opens ij1's finder; the task monitor stays inert

## Context

[Make Fiji's search field and task monitor actually work](https://github.com/aseeber/PyFiji/issues/15)
was the last open ticket on the map. [ADR 0005](0005-fiji-window-target.md) had made
Fiji's window the target and drawn both widgets Fiji injects into ij1's status bar at
their measured geometry — the 142×26 search field and the 20×20 task monitor — then
deferred making them work, because neither had a substrate: `ij1/menus.py` is
scaffolding, so there was no command table worth searching, and *"PyFiji has no
long-operation machinery: nothing reports progress, so there is nothing to monitor"*.

> **`ij1/menus.py` is no longer scaffolding**, as of
> [#68](https://github.com/aseeber/PyFiji/issues/68): the tree is built from
> `IJ_Props.txt` and the imperative rows of `Menus.addMenuBar`, so the sentence above
> describes the state this ADR was written in and not the current one. The reasoning it
> supports is unchanged, and the conclusion it reached has come true from the other
> direction — see the note under decision 2.

The ticket named four unmeasured things, and measuring them first changed three of the
four questions. `tools/searchbar.js`, `tools/taskmonitor.js` and `tools/startup_line.js`
are the probes; [`search-and-tasks.md`](../wayfinder/search-and-tasks.md) is the whole
of it.

**Fiji's "results popup" is not a popup.** Typing into the field opens a
`javax.swing.JDialog`, **816×339**, titled *Quick Search*, placed directly under the
main window. It holds a `JSplitPane`: a 256 px result `JList` grouped under
`SwingSearchBar$SearchResultHeader` rows beside a 539 px details pane showing
**Menu path / Identifier / Location** with **Run / Help / Source** buttons. For `8-bit`
the list held four headers and three `ModuleSearchResult`s, and the details pane read
`legacy:ij.plugin.Converter("8-bit")`. All of it is
`org.scijava.ui.swing.search`, themed FlatLaf Light.

**The task monitor is inert for everything PyFiji does, and the premise was wrong in
the other direction.** [#32](https://github.com/aseeber/PyFiji/issues/32) had already
built the long-operation machinery the ticket said was missing. What is missing is a
reason to use it: through **6.1 s** of `Gaussian Blur... sigma=8 stack` on a 120-slice
stack, ij1's own 120×20 bar ran `showBar=true` with its `slowX` climbing 0.0042 →
0.9875 in per-slice steps, while the monitor's `getValue()` stayed **0** and
`isIndeterminate()` **false** across all 55 samples, and the `Tasks` window's table
stayed at **0 rows**. Fiji's monitor tracks SciJava `Task`s; a legacy ij1 command never
creates one.

**ij1 has three search surfaces and Fiji takes one shortcut by adding a row.**
`IJ_Props.txt` binds `Find Commands...[l]` to `ij.plugin.CommandFinder` (Ctrl+L) and
`Commands...[L]` to `ij.plugin.frame.Commands` (Ctrl+Shift+L), and `Search...` is
`SimpleCommands("search")`, a macro inside `ij.jar`. In Fiji, keycode **76** belongs to
`Plugins ▸ Utilities ▸ Focus Search Bar`
(`command:net.imagej.legacy.search.FocusSearchBar`), `Commands…` keeps **276**, and
`Find Commands…` is left with `shortcut=none`.

**The field's prompt is not a placeholder, and its face is not ij1's.** `getText()`
returns `Click here to search` with the foreground at `rgb(150,150,150)` and the field
editable, so the prompt is content in a `PlainDocument` that a `FocusListener` clears.
The font is **Segoe UI 12** — FlatLaf's, not ij1's — so this one widget in the status
row is set differently from the label 447 px to its left.

## Decision

**1. The field is in scope and works; the surface it opens is not.** ADR 0005 pulled
both injected widgets into the target, and the map rules ImageJ2's own SciJava UI out
of it. Those meet at this widget, and the boundary falls at the widget: PyFiji's field
carries its measured look and its measured focus behaviour, and what it opens is
**ij1's own `CommandFinder`** — 716 lines of transcribable source in the target's own
codebase, so nothing needs a second theme. `Ctrl+L` focuses the field, as Fiji's
`Focus Search Bar` does, which means a teammate whose muscle memory is `L` gets a
search either way.

**The divergence is stated rather than left to be found: in Fiji the field opens Quick
Search, and here it opens a finder.** `tests/test_search_and_tasks.py` pins it as a
size — the window is `TABLE_WIDTH` wide and not 816×339 — so reproducing Quick Search
later fails a test that says the boundary moved.

> **The other half of `Ctrl+L` landed in
> [#109](https://github.com/aseeber/PyFiji/issues/109), and until it did this decision
> contradicted the menu bar.** `Ctrl+L` focusing the field is only half of what Fiji
> does with keycode 76; the other half is taking it *off*
> `Plugins ▸ Utilities ▸ Find Commands...`, which `SearchBarHacker.nullShortcut` does
> explicitly. PyFiji bound the `QShortcut` here and went on drawing `Ctrl+L` on that
> row, so the row advertised an accelerator that reached this field instead — a label
> that was wrong about PyFiji's own behaviour, not just about Fiji's. Both halves now
> come from the same measured mechanism, `pyfiji.fiji_hooks.add_search_bar`, and it is
> gated on `imagej-legacy` being in the install exactly as the field's own provenance is.

**2. The finder's rows are `executer.COMMANDS`, which is ten.** Every row reaches a
command: two complete (`8-bit`, `Undo`) and eight raise `NotTranscribed` naming the ij1
method they would need. The alternative was `ij1/menus.py`'s 117 labels, rejected twice
over — that table is scaffolding and its own docstring says not to cite it, and
`executer.run` **silently ignores an unknown label** (`:175-177`, reproducing
`runPlugIn` returning null), so 75 of its 85 leaf rows would answer Run by doing
nothing and saying nothing. A finder listing ten commands is smaller than Fiji's; one
listing 117 and running ten is wrong. The table grows when the command layer does.

> **The table did grow, and by the mechanism rather than one submenu at a time.** #68
> ported `Menus.addMenuBar`, so `executer.COMMANDS` is **422** labels — every row of the
> tree that ij1 names a class for, refused by that name. The finder lists 422 and runs 57,
> and the "listing 117 and running ten is wrong" argument is what kept it honest in
> between: the count moved because the *refusals* did, not because rows were listed
> without answers. One silent row is left in the whole menu bar, and
> `tools/command_survey.py` ratchets it.


The four columns, the widths `{170, 150, 170, 30}`, the 640×18 table, the `>`-joined
menu path and the match rule are all transcribed. **The match rule is the part worth
naming**: the query splits on whitespace and *every* word must appear in either the
command name or its menu path, so `type 8` finds `8-bit` on one word each and `8 type`
finds it too. The fourth column is blank on every row, because
`Menus.getJarFileForMenuEntry` has no analogue and a blank column states that where
three columns would hide it.

**3. The task monitor stays inert, and that is the transcription.** Nothing is wired.
An empty 20×20 bar is exactly what a teammate sees in Fiji while a conversion runs, so
lighting it for `executer.do_command`'s thread would make PyFiji **differ** from the
target on the one operation both can do. What ships is the measurement, the measured
colours, and a test that pins the value at 0 *across a real command run with a
control* — the control being that ij1's own progress fired, without which the
assertion proves only that nothing was happening. The click is not reproduced either:
Fiji's opens a 216×304 `Tasks` JFrame over a 2-column table, which is SciJava's Swing
UI and out of scope by the same boundary as the search dialog.

**4. The status line keeps ij1's format with every field true.**

    startup  PyFiji 0.0.1/1.54p; Python 3.10.10 [64-bit]; 10 commands; 0 macros
    click    PyFiji 0.0.1/1.54p; Python 3.10.10 [64-bit]; 15MB of 130980MB (<1%)
    Fiji     (Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit]; 843 commands; 17 macros

Two substitutions. The application's own name replaces ij1's literal `"ImageJ "`, which
is **ADR 0005's window-title divergence appearing a second time** rather than a new
one — Fiji patches `version()` to carry the same `(Fiji Is Just) ` string the title
does. And the runtime clause names Python where ij1 names the JVM, because a blank
there would read as a missing value rather than an absent one. `IJ.freeMemory`'s
formatter is transcribed over numbers `ctypes` supplies from the OS — their values,
ij1's rules, which is ADR 0012's seam again — and `psutil` was rejected on the
fourteenth caution: 15 MB against a stdlib module.

## Consequences

**Three of the ticket's four premises were wrong, and one document was wrong with
them.** The results surface is a dialog rather than a popup; the long-operation
machinery exists and is not what the monitor wants; and the field's font and frame
were not merely unmeasured but *unmeasurable from ij1*, being FlatLaf's. The fourth,
that the command table is too small to search, held.

**Fiji's startup line is captured now, and both earlier reconstructions of it were
wrong.** `fiji-vs-imagej1.md` recorded it as uncapturable because `--run` overwrites
the label before a script can read it, and reconstructed it from measured parts.
`ImageJ.version()` is private, so **calling it by reflection** is the measurement —
and it disagrees with the reconstruction twice: the count is `getPluginCount()`
(**843**) and not `getCommands().size()` (913), which also explains the discrepancy
that doc recorded as unexplained; and the line carries the `(Fiji Is Just) ` prefix
that neither `ImageJ.VERSION` (`1.54p`) nor `IJ.getVersion()` (`2.14.0/1.54p`) has.
I reconstructed it wrongly once in this session too, before reflecting on it. **A
private method is measurable; the values it reads are not the string it returns.**

**Two ij1 defects reproduced.** `IJ.freeMemory`'s unit switches at `10000*1024` bytes
and both branches are integer division, so the figure goes **down** from `9999K` to
`9MB` as the memory rises; and its percentage is computed in Java integer arithmetic
before it is assigned to a `double`, so a true 1.9% reports `1`. Both are asserted.

**45 mutations, all caught — and three of them were caught by changing the code.**

- `menu_paths`' `SUBMENU_ITEMS` branch was **dead**: the table's keys keep their
  trailing `>` (`Type>`), the lookup used the stripped label, and nothing matched. All
  nine `Image ▸ Type` paths came from a second block that special-cased `TYPE_ITEMS`,
  which is why it looked correct. Fixed, the special case deleted, and the function
  asserted through its own contract rather than through the ten commands — which
  cannot reach that branch, and so could not have caught it. #33's lesson recurring
  for the fourth time.
- A `restype = wt.HANDLE` line was **redundant and documented as load-bearing**: the
  callee's `argtypes` already converts the pseudo-handle. A mutation removed it and
  nothing failed. Deleted, with the comment corrected to credit the line that does the
  work.
- A test asserted `hasFocus() or not isActiveWindow()`, which is **true for any
  implementation whatsoever** under a test runner. A mutation that gutted
  `focus_search` sailed through it. Rewritten against `focusWidget()`, which reports
  the window's focus target without needing an active window.

One survivor was a run artifact rather than a gap: `sb: undo reset removed` survived
because the target list omitted `tests/test_undo.py`, which covers that half of the
same handler. Two more were caught only after new tests were added for things nothing
exercised — the Run button, and `current_memory` returning a real figure rather than
the 0 that means "this platform cannot tell".

**What this does not decide.** Whether Fiji's monitor ever moves for anything at all —
measured only that ij1 commands do not register, not that the updater or a Bio-Formats
import leave it alone. Whether the field opens Fiji's dialog on *focus* or on the first
keystroke, which the probe conflated by setting the text programmatically; opening on
a non-empty query is the choice, being the one that cannot surprise. `CommandFinder`'s
LUT rows, its two checkboxes and its Source/Help buttons, all named absences. And the
finder window's own chrome, which has no reference of any kind: ij1's is a `pack()`ed
Swing `JFrame` and nothing has captured what that comes out as.
