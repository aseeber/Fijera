# The last silent row was never waiting on an interpreter

[#113](https://github.com/aseeber/PyFiji/issues/113) asked what
`Process ▸ Repeat Command` should do, on the premise this repo had carried since
[#70](https://github.com/aseeber/PyFiji/issues/70): that the row is answered by
`Executer.runCommand`'s `repeatingCommand` rung, and therefore that clearing the map's last
silent row needed a macro interpreter — a mechanism nothing on this map was going to build.

**The premise was wrong, and the row needed one module-level name and four lines.** It is
answered by the *click constructor*, which tests the label before any command-table lookup
happens:

```java
Executer(String cmd, ImagePlus imp) {
    if (cmd.startsWith("Repeat")) {          // :37
        command = previousCommand;           // :38
        IJ.setKeyUp(KeyEvent.VK_SHIFT);      // :39
        repeatingCommand = true;             // :40
    } else {
        command = cmd;                       // :42
        if (!(cmd.equals("Undo")||cmd.equals("Close")))
            previousCommand = cmd;           // :43-44
    }
    ...
```

So a click **re-dispatches the previous label through the ordinary table**. The ladder's rung
is a different case entirely: it is reached only when the slot holds something no table entry
can answer, and the one thing in all of ij1 that puts such a value there is the Script
Editor's *Assign to Repeat Command*, which stores macro **source**
(`Editor.java:792`, `setAsRepeatCommand`'s only ij1 caller). Two mechanisms behind one row,
and only the second wants an interpreter.

`command_survey --pane pyfiji --ijpath` now reports **0 rows that answer a click with nothing
at all**, `SILENT_ROW_RATCHET` is **0**, and every clause of map
[#64](https://github.com/aseeber/PyFiji/issues/64)'s Destination is met.

## 1. The instrument: read the resolution, cancel the click

`docs/wayfinder/repeat-command-fiji.tsv` and `repeat-command-ij1.tsv`, both written by
`tools/repeat_reference.js`. An `ij.CommandListener` runs at the top of `Executer.run`
(`:57-62`), is handed the command about to be dispatched, and **cancels it by returning
null** (`:60`). So the probe reads exactly what a click resolves to and nothing happens.

Three cases exist only because of that:

- **`IJ.run("Repeat Command")` is measurable.** It reaches the other constructor
  (`IJ.java:325`), which has no repeat branch, so it falls through the ladder to
  `IJ.error("Unrecognized command: …")` — a **modal dialog on a live instance**, which is a
  hung AFK launch. Cancelled before it opens, the divergence between the two doors is one
  row of a table.
- **A label nothing can claim is a usable control.** `previousCommand` is written before any
  lookup, so `PyFiji 113 probe no such command` becomes the thing to be repeated — a value
  no Fiji command could have produced, which every later case is then read against.
- **`setKeyUp(VK_SHIFT)` is separable from the click's own key handling**, because `run`'s
  own `setKeyUp(ALL_KEYS)` is at `:70-72`, *after* the dispatch a cancelled command never
  reaches.

The one thing a listener cannot see is a case that never reaches `run`, and that is the
reading in case `A_fresh`: with an empty slot `command` is null and `run` returns at `:55-56`
**before** the listeners. Silence is the measurement there, which is why the control exists —
otherwise a broken probe and an empty slot look identical.

## 2. Thirteen cases, and stock ij1 agrees with Fiji on all of them

| case | door | asked | slot before | resolves to |
| --- | --- | --- | --- | --- |
| `A_fresh` | `IJ.doCommand` | `Repeat Command` | empty | **nothing at all** — no dispatch |
| `B_control` | `IJ.doCommand` | *the probe label* | empty | itself, and the slot records it |
| `C_repeat` | `IJ.doCommand` | `Repeat Command` | the probe | **the probe** |
| `D_repeat_again` | `IJ.doCommand` | `Repeat Command` | the probe | the probe — idempotent |
| `E_recent_prefix` | `IJ.doCommand` | `Repeat a Recent Command` | the probe | **the probe** |
| `F_prefix_bare` | `IJ.doCommand` | `Repeat` | the probe | the probe |
| `G_prefix_case` | `IJ.doCommand` | `repeat command` | the probe | itself — case-sensitive |
| `H_undo` | `IJ.doCommand` | `Undo` | the probe | itself; **slot unmoved** |
| `I_close` | `IJ.doCommand` | `Close` | the probe | itself; slot unmoved |
| `J_run_repeat` | `IJ.run` | `Repeat Command` | the probe | **itself** — no repeat on this door |
| `K_run_plain` | `IJ.run` | `Colors...` | the probe | itself; **slot unmoved** |
| `L_macro_text` | `IJ.doCommand` | `Repeat Command` | macro source | **the macro source** |
| `M_witness` | `actionPerformed` | `Repeat Command` | the probe | the probe |

Every `verdict` cell reads `AS READ` — `expected` holds the source read taken *before* the
launch, so the column is the JVM answering the reading rather than restating it.

**The two references differ in exactly three cells**, and each is a construction difference:
Fiji supplies the `Repeat a Recent Command` row, Fiji's `Recent_Commands` installs the
`CommandListener` already in the chain, and a headless JVM has no instance for `M_witness`.
Every one of the thirteen resolutions is identical to the character — so **Fiji changes
nothing about this mechanism**, which is worth having measured, because Fiji owns the class
behind the row's twin and could plausibly have patched it. Both passes come from one script,
so the comparison is of two JVMs and not of two scripts;
`test_the_two_flavours_differ_in_exactly_three_named_cells` fails on a fourth difference.

The stock pass cost nothing: nothing in the probe shows a window, so
`jjs -cp jars/ij-1.54p.jar tools/repeat_reference.js` runs it in a second. It also caught two
mistakes before the Fiji launch was spent — an exclusion case whose expectation named the
control after an earlier case had legitimately moved the slot, and a `MenuItem` with no
parent, which `actionPerformed` would compare against `Menus.getOpenRecentMenu()` and, were
that ever null, hand to `RecentOpener` as a **filename**.

## 3. Three things that follow, and one is about a different row

**`startsWith` is a prefix, so `Plugins ▸ Utilities ▸ Repeat a Recent Command` repeats too**
— and Fiji's own Recent Commands dialog is therefore unreachable from its own menu row. That
row is a jar row whose command-table entry is `fiji.util.Recent_Commands`, added by
`Fiji_Plugins-3.1.3.jar`'s `plugins.config` long after ij1's constructor was written, and a
click never looks at it.

PyFiji keeps the entry, because ij1 keeps its: `IJ.run("Repeat a Recent Command")` still
reaches the class on both. The entry is **dead to the click, not deleted** — so faithful
transcription of four lines fixed both doors at once and left the registry alone. What moved
is the *classification*: `command_survey`'s partition gained a ninth outcome, **the repeat
slot**, holding two rows, and `NotIj1` went 435 → 434.

**The slot is a record of clicks, not of commands.** Only the threaded constructor writes it,
and `IJ.run` reaches the other one, so a macro can neither be repeated nor change what
repeats (`K_run_plain`). Nor can a `<popup>` row, which goes through
`MacroInstaller.actionPerformed` with no `Executer` in the path at all — which is why
`classify_row` asks the surface before it asks the prefix.

**Nothing here reads an install**, which is the reason this row could be the last one closed:
every other rung of the ladder consults a folder or the preferences file, and this one
consults one module-level name. `test_the_repeat_slot_needs_no_install_at_all` asserts it by
making all four install-backed rungs raise.

## 4. What is still owed, and it is one arm

`LADDER_GAPS["repeat"]` names the macro interpreter, and that gap is real. It is reachable
only through `set_as_repeat_command` with a non-label value — i.e. through a Script Editor,
which [#13](https://github.com/aseeber/PyFiji/issues/13) holds. So the arm is transcribed,
refused by name, and unreachable from any gesture PyFiji offers.

`IJ.setKeyUp(VK_SHIFT)` at `:39` is **named rather than built**, `CONTEXT.md`'s twelfth
caution: PyFiji builds no modifier state, so there is nothing to clear and the arm it
protects — a shift-click opening a macro instead of running it (`:148-149`) — is unreachable
through PyFiji's own arguments. The reference measures that it is the *branch* and not the
click which clears it: `IJ.shiftKeyDown()` stays true across a non-repeat click and goes false
across a repeat.

## 5. The measure

**32 mutants, 0 survived, 0 not applied** (`build/mutate113.py`), in two passes. The first
four are the four ways the prefix test can be wrong while still answering `Repeat Command`;
mutants 14-15 and 20-22 are the *order* — both `answers` and `classify_row` must ask the
prefix before the table, and `classify_row` the surface before either — written as `and`-guards
against the table rather than as moved lines, because a mutant that merely reorders is the one
a single-row test cannot kill.

Two lessons from the first pass, both recorded in the harness:

- **Two rungs of the same ladder can want the same mechanism**, and then the refusal *message*
  cannot tell you which one answered. `is_macro_command(cmd) and not repeating` survived a
  version of the ordering test that matched on the message alone; what kills it is asking
  whether the rungs *between* the two were consulted, so `lut_exists` records and rung 1
  winning means it was never asked.
- **Weakening a passing assertion is not a mutant.** `assert differing == …` → `>=` cannot
  fail, so it survived by construction and said nothing. A test mutant has to break the
  **expectation**: drop a flavour difference, or tell every case to expect an empty slot.

And the line-ending rule this repo keeps relearning is **per file, not per directory**:
`tools/menupopup.py` is CRLF and `tools/command_survey.py` is LF; `fiji_menubar.py` is CRLF
and `ij1/executer.py` is LF. Four mutants read as PATTERN NOT FOUND on the first pass for
exactly that, after a harness header that said the split was per directory.
