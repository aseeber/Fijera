# `Image ▸ Stacks ▸ Tools `'s two invariant rows

> **OVERTURNED IN PART BY [#509](https://github.com/aseeber/PyFiji/issues/509), 2026-10-02.**
> `Insert...` **runs**. This page's finding — *"the split is one line of ij1"* — was right
> about there being one line and wrong about which: the line is `IJ.java:816`'s
> `else System.out.println(msg)`, which `IJ.showMessage` has and `ij.gui.MessageDialog`'s
> constructor cannot have. §1's ruling that **`IJ.error` is not a stand-in for
> `IJ.showMessage`** is untouched and is now the reason the notice had to be *built* rather
> than redirected. §2's four-refusals-one-title reading is untouched and is stronger, because
> each arm now emits a different line. Everything below is left as written;
> `docs/wayfinder/the-headless-message-box.md` is the correction.

[#336](https://github.com/aseeber/PyFiji/issues/336). Two rows, two classes, and **two
answers** — which is the first time a pair of this shape has split.

| row | class | measured arm | answer |
| --- | --- | --- | --- |
| `Insert...` | `ij.plugin.StackInserter` | `run:57`, `IJ.showMessage` | ~~`NeedsMechanism`, *a modal message box*~~ **runs** (#509) |
| `Montage to Stack...` | `ij.plugin.StackMaker` | `run:25`, `IJ.error` | **runs** |

`src/pyfiji/ij1/stack_inserter.py` and `src/pyfiji/ij1/stack_maker.py` are the modules;
`tests/test_stacks_tools_rows.py` is the evidence. No Fiji was launched, no `jjs` was run and
no purpose-built reference was taken — an invariant row's evidence is already committed in
`docs/wayfinder/command-effects.tsv`.

## 1. Both rows were measured refusing, and ij1 wrote both refusals

Neither cell is the command doing its work. `StackMaker` returns one statement in because the
image is a stack and the command wants a montage; `StackInserter` returns because its dialog's
two choices came back pointing at the same window. **Both are ij1's own guards, reached under
ADR 0014's precondition**, and the whole of this ticket's finding is that PyFiji can speak one
of them and not the other:

```java
IJ.error("This command requires a montage");                    StackMaker.java:25
IJ.showMessage("Stack Inserter", "The source and ...");         StackInserter.java:57
```

`IJ.error` is a stored message, a log line and a `Macro.abort`, and `ij1/ij.py` has all three
(`error`, `IJ.java:816`-equivalent, with the one-argument overload's own abort at
`IJ.java:823-829` read correctly since [#351](https://github.com/aseeber/PyFiji/issues/351)).
`IJ.showMessage` is `ij.gui.MessageDialog`, a raw modal `java.awt.Dialog`, and `ij.py`'s
`show_message_with_cancel` docstring ruled in [#167](https://github.com/aseeber/PyFiji/issues/167)
that it *"genuinely has no stand-in here"*.

`ij1/gel_analyzer.py` had already ruled out the obvious substitution and it is worth repeating
where a second row meets it: **`IJ.error` is not a stand-in for `IJ.showMessage`.** `error`
records, logs and aborts the running macro; `showMessage` does none of those, and its callers
carry on. A row that cancelled its caller's macro in order to deliver a notice ij1 delivers
without one would be a different application.

So the declaration follows the arm the reference measured — `gel_analyzer.py`'s rule — and the
two rows land on opposite sides of it. Same submenu, same tier, same shape of refusal, and the
split is one line of ij1.

## 2. `StackInserter` has four refusals and one title, and the cell records the title

`docs/wayfinder/command-effects.tsv:199`, both specimens, 149 ms and 158 ms:

```
outcome=OK   dlg=MessageDialog[Stack Inserter]
```

Every other term is `-`. That single term is the whole of the row's evidence, and
`IJ.showMessage("Stack Inserter", ...)` is written **four** times in `StackInserter.run`:

| line | message |
| --- | --- |
| `:19` | `No windows are open.` |
| `:23` | `At least two windows must be open.` |
| `:53` | `The source and destination must be the same type.` |
| `:57` | `The source and destination must be different.` |

One title, four sentences, and the dismisser records the class and the title (`MessageDialog[…]`
— `docs/wayfinder/command-effects.md` §"Dialogs"). **So the cell names the class's refusal
vocabulary and cannot say which sentence it spoke.** `tests/test_stacks_tools_rows.py` derives
that table from the pinned tree rather than trusting this one, and asserts both halves: one
title, four distinct messages.

That matters because a module is obliged to say where it stops. A `MENU_GAPS` sentence naming
`:19` would have been consistent with the cell and wrong.

### The three facts that pick the arm

The specimen decides it, and none of the three is in the cell:

1. **The precondition opens two image windows.** `tools/command_effects.js:2198-2203` shows
   `new ImagePlus("second", new ByteProcessor(16, 16))` and *then* the specimen, so
   `WindowManager.getIDList()` is length two and both early returns — `wList==null` at `:18`,
   `wList.length==1` at `:22` — are false. The `wins=2` in the committed precondition string
   (`command_effects.js:2251`) is those two windows.
2. **Both choices default to the same one.** `index1` and `index2` are statics that start at
   zero (`StackInserter.java:12-13`), `addChoice` is handed `titles[index1]` and
   `titles[index2]` (`:37-38`), and under macro options `getNextChoiceIndex` answers with the
   default's index. The always-on dismisser never sees this dialog: `GenericDialog.show` calls
   `dispose()` under macro options and every `getNext*` reads the options string.
3. **`second` is registered first**, so index 0 is the same window on both specimens.

Fact 3 is why the cell is *invariant*: the row's answer does not depend on the specimen because
the specimen is never one of the two things chosen. `imp1.getType()!=imp2.getType()` (`:52`) is
therefore false — one image compared with itself — and `imp1==imp2` (`:56`) is true.

**PyFiji reaches `:57` and the test drives it there.** `command_survey.precondition` is this
repo's transcription of the same `reset`, second window and all, so
`test_on_the_reference_precondition_the_row_reaches_the_last_arm` runs every statement of
`run` — the id list, two titles, four widgets, the dialog's macro arm, two choices read back,
two numbers, the type comparison — and asserts the refusal names `:57`. Nothing but a refusal
at the last of the four arms passes it.

## 3. What is built behind the refusing row

All of it except the notice. `StackInserter.insert` (`:63-76`) is transcribed whole, and its
one interesting line is the size-mismatch policy:

```java
ip1 = stack1.getProcessor(i<=size1?i:size1);                    StackInserter.java:70
```

**The destination's depth is what the loop counts and the source repeats its last slice.** A
one-slice source is pasted into every slice of a fifty-slice destination, and a source deeper
than the destination has its tail ignored. That is the line a reading would get wrong, and
`test_a_shorter_source_repeats_its_last_slice` is where it is graded.

`ip2.insert(ip1, x, y)` returns a new `Plane` here where ij1 mutates in place, so ij1's
`:72`-`:73` pair becomes one assignment and one store; nothing observes the difference, because
ij1's own next line puts the pixels back into the stack. The final `setStack(null, stack2)`
(`:75`) is not a no-op — it re-reads the slice count, resets the threshold and re-packs the
window, which is how a paste into slices the viewer is not looking at becomes visible.

## 4. Two statements of `StackMaker` that nothing in 1.54p can reach

Both are transcribed and both are named, because a port that quietly dropped either would be
asserting something about ij1 that no test could tell from its absence.

### The macro alias rewrite writes to a local nothing reads

```java
String options = Macro.getOptions();                            StackMaker.java:28
if (options!=null) {
    options = options.replace("images_per_row=", "columns=");   StackMaker.java:30
    options = options.replace("images_per_column=", "rows=");   StackMaker.java:31
}
```

`String.replace` returns a new string, the result is assigned back to the local, and the local
is never read again — the dialog below reads the **thread's** options string through
`GenericDialog.showDialog`, not this one. `ij.plugin.SubstackMaker` does the same rewrite one
row away and calls `Macro.setOptions` (`SubstackMaker.java:145-147`), which is what makes this
readable as a slip rather than as a style.

**Its consequence is that `images_per_row=` and `images_per_column=` are dead macro keys in
1.54p**: `run("Montage to Stack...", "images_per_row=4")` gets the dialog's default columns.
`test_the_dead_alias_keys_are_dead_here_too` drives exactly that, and
`test_the_macro_alias_rewrite_is_a_write_to_a_local_nothing_reads` grades the reading from the
source side — `Macro.setOptions` absent here and present there, and no reader of the local
after `:32`.

### `getProperty("yMontage")` reads a key nothing writes

```java
columns = info("xMontage", imp, 2);                             StackMaker.java:33
rows = info("yMontage", imp, 2);                                StackMaker.java:34
String montageHeight = (String)imp.getProperty("yMontage");     StackMaker.java:35
```

`ij.plugin.MontageMaker` puts both counts into the `Info` **string**
(`MontageMaker.java:244`), which is where `:33-34`'s `getStringProperty` already finds them.
The quoted literal `"yMontage"` occurs twice in the whole of `ij/`, and both occurrences are
the two lines above that *read* it.

**So the class asks for the row count twice and the second ask — the one that would silently
override the first — has no answerer in the pinned tree.** That is a grep, not a reading:
`test_nothing_in_1_54p_writes_the_property_the_row_reads_at_line_35` re-derives the site list
from `build/ij1src`, because a count in prose about ij1 has no oracle unless the count is a
grep.

`int stackSize = rows*columns;` (`:62`) is a third dead statement — a local nothing reads. It
is named rather than written: an unused local has no expression in Python at all, and writing
one would be inventing a statement to stand for a Java statement that does nothing.

## 5. Two members of other classes came with the running row

Neither is a mechanism, and neither was chosen for being cheap.

### `ImagePlus.getStringProperty` (`ImagePlus.java:1441-1460`)

Three sources, in order: a DICOM tag, the **current slice's** label, then the `Info` string.
The middle one is why the method is not a lookup — on a stack the answer depends on which
slice is showing.

**Two of the three are statically unreachable from `StackMaker`.** `isDicomTag` wants a
nine-character key with a comma at index 4 and `xMontage` is eight; the slice-label arm wants
`getStackSize()>1`, which is the condition `run:24-26` has just returned on. So the class that
paid for the method reaches exactly one of its three arms, and the other two are graded on
images built for the purpose.

The DICOM arm is **refused by name**. `ij.util.DicomTools` is a class this port has no line
of, and `ij1/folder_opener.py` already refuses another of its members (`DicomTools.sort`) — so
this follows `ij1/dicom.py`'s own stated rule for what it left out: *the row does not reach it
and nothing else in PyFiji's evidence does either*.

`findKey` (`ImagePlus.java:1506-1516`) came with it, and its guard is the part worth reading.
ij1's javadoc is *"words merely ending with 'key' don't qualify"*, and what implements that is
a **one-character** letter-or-digit test rather than a word boundary: `MyxMontage=1` does not
match `xMontage=` and neither does `4xMontage=`, but `-xMontage=` does. All three are
parametrised cases of `test_the_three_spellings_and_the_one_character_guard`.

### `StackProcessor.crop` (`StackProcessor.java:137-152`)

Fourteen lines over primitives this port already had, and `StackMaker.makeStack` is its
**only** caller in the pinned tree —
`test_stack_maker_is_the_only_caller_of_stack_processor_crop_in_1_54p` derives that by finding
every `new StackProcessor(` and asking which of those variables is then sent `.crop(`. It is
`resize`'s loop with a different middle and the same two consequences: it empties the stack it
was given one slice at a time, always reading slice 1, and the labels therefore come out in
order.

One difference between the two methods is real and is not a tidy-up: **`crop` never reads
`this.ip`**, so each slice's own processor carries its own palette and display range, where
`resize` gives every slice slice 1's.

## 6. What is still owed, and what this does not claim

* **`Insert...` is not answered, it is queued.** It joins `a modal message box`, which is a
  name `command_survey.MECHANISM_NAMES` already declared and which
  `tools/mechanism_reach.py`'s `SITES` already sites at `ij.gui.MessageDialog.<init>`. The day
  that mechanism lands, the row turns green without this module changing — which is what
  `NeedsMechanism` is for, and it is why the backlog falls by one here and not by two.
* **`Montage to Stack...`'s own arithmetic has no committed cell.** Both reference specimens
  are stacks, so both cells are `:25` and the montage is never cut. What grades `makeStack`
  and the border arm is `tests/test_stacks_tools_rows.py` §8 against ij1's source, on images
  built there — ADR 0014's tier-1 bar, and the same arrangement
  `tests/test_substack_maker.py` §4-§7 uses for the same reason.
* **The integer division is ij1's.** `width = ip.getWidth()/columns` twice (`:63-64`) drops
  the remainder from the right and the bottom: a 10-pixel-wide montage of three columns gives
  three 3-pixel tiles and loses the last column. Neither a warning nor a rounding, and not
  repaired here.

---

## 7. The submenu grew a third answered row and a third class, and neither is this ticket's

[#389](https://github.com/aseeber/PyFiji/issues/389) answered `Plot XY Profile` —
`ij.plugin.StackPlotter`, the specimen-dependent row this document did not cover, because
[#336](https://github.com/aseeber/PyFiji/issues/336) was the **invariant** tier and this one
is not. Derived from `executer.COMMANDS` rather than listed:

| label | class | tier | today |
| --- | --- | --- | --- |
| `Insert...` | `ij.plugin.StackInserter` | invariant | `NeedsMechanism`, *a modal message box* |
| `Montage to Stack...` | `ij.plugin.StackMaker` | invariant | runs |
| `Plot XY Profile` | `ij.plugin.StackPlotter` | specimen-dependent | ~~`NeedsMechanism`, `ij.gui.ProfilePlot`~~ **runs** ([#579](https://github.com/aseeber/PyFiji/issues/579)) |

So the submenu is **answered whole**, and its three rows ~~reach two distinct mechanisms~~
reach one: `Plot XY Profile` runs as of
[#579](https://github.com/aseeber/PyFiji/issues/579), which built `Plot.getSize` —
`Plot.java:457-461`, five lines — and the submenu's one remaining mechanism is
`Insert...`'s modal message box. That also empties
`Image > Stacks > Tools  @ specimen-dependent` from the backlog, which is `BACKLOG_GROUPS`
30 → 29 in `tests/test_menus.py`: this submenu's other unbuilt rows are at the other tier.

§1's reading holds across the third row and gains the cell it was missing. That section argues
that `IJ.error` is speakable here and `IJ.showMessage` is not, because *error records, logs and
aborts the running macro*, and it argues it from `ij1/ij.py`'s source. `StackPlotter` has two
`IJ.error` arms and `docs/wayfinder/stack-plotter-rows.md` §1 **measures** the abort on both —
`Macro.abort` read by reflection out of a JVM with no Fiji in it. The third leg of §1's
three-part claim had no committed cell anywhere in this document until then.
