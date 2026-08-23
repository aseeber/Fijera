# ij1 builds the image popup twice, and Fiji shows the second one

[#72](https://github.com/aseeber/PyFiji/issues/72) asked for one surface and found two
builders, a second popup, and the reason a popup row cannot borrow the menu bar's click
path. The ticket's own first half was void before it started — [#65](https://github.com/aseeber/PyFiji/issues/65)
had shown the rows are not props-driven — and what replaced it is sharper than either
version.

## Two builders, four statements apart

```java
Menus m = new Menus(this, applet);
String err2 = m.addMenuBar();
m.installPopupMenu(this);            // ImageJ.java:164   ← props, 11 rows
...
m.installStartupMacroSet();          // ImageJ.java:193   ← macro file, 13 rows
```

`Menus.installPopupMenu` (`:1189-1208`) reads `IJ_Props.txt`'s `popup01`-`popup11` and
`MacroInstaller.installPopupMenu` (`:306-323`) opens with `popup.removeAll()`. Both are
transcribed, in that order, and PyFiji shows what Fiji shows for the same reason Fiji shows
it: the install's `StartupMacros.fiji.ijm` declares a `Popup Menu`, so the props rows live
for four statements and never reach a screen.

    props popup:   Show Info... · Properties... · Rename... · Measure · Histogram ·
                   Duplicate Image... · Original Scale · - · Record... ·
                   Find Commands... · Capture Screen
    macro popup:   Help... · Rename... · Duplicate... · Original Scale ·
                   Paste Control... · - · Record... · Capture Screen  ·
                   Monitor Memory... · Find Commands... · Control Panel... ·
                   Startup Macros... · Search...

The second list is byte-identical to `command-inventory.tsv`'s twelve `<popup>` rows plus
its separator, trailing space included.

## The props family is read by a method of its own

[#68](https://github.com/aseeber/PyFiji/issues/68) asserted `props_rows("popup") ==
[("-", "", False, "")]` and wrote that *"ten of the eleven would produce no row"*. That is
**true of `addPluginItem`'s grammar and false of ij1's popup.** `installPopupMenu` never
reaches `addPluginItem`: it takes `Prefs.getString`'s value *whole* as the label, so
`popup01=Show Info...` is a row called `Show Info...` and all eleven entries produce rows.
Every other props family goes through `addSubMenu` → `addPluginItem`, which needs a comma
and returns at `:524-525` without one; this family is shaped for its own reader, which is
presumably why `MacroInstaller` was given a different one.

Both assertions now sit in the same test, `test_the_props_popup_family_is_read_by_a_method_of_its_own`,
because the earlier sentence is the one most likely to be misread. Generalised as
`CONTEXT.md`'s forty-third caution: **a props family's grammar belongs to its reader, and
`props_rows` is only one of two readers.**

**One props row names a command Fiji has nowhere.** `popup06=Duplicate Image...` — ij1
renamed the command to `Duplicate...` and never edited the file, so that label is in no menu
and no command table, and ij1 answers it with *"Unrecognized command"*. A dead row inside
dead data, left exactly as the file spells it.

## Why a popup row cannot take the menu bar's path

Every row `MacroInstaller` builds carries **the installer** as its listener, not `ij` — the
witness #65 measured per row. So a click goes to `MacroInstaller.actionPerformed`
(`:549-563`) and starts a `MacroRunner` on the file's own `macro "Popup Menu"` block with
the label as `getArgument()`. Fiji's block is four lines: a `showMessage` for `Help...` and
`run(cmd)` for everything else.

The tempting shortcut is to send the label to `do_command` instead, since `run(cmd)` gets
there eventually. **One row proves that wrong.** `IJ.run` opens with `command =
convert(command)` (`IJ.java:322`), and that 30-entry rename table holds

```java
commandTable.put("Capture Screen ", "Capture Screen");     // IJ.java:361
```

— an entry written *for this popup*, because the macro file's label carries a trailing space
and the menu bar's does not. A menu click is `new Executer(cmd, imp)` (`ImageJ.java:383`)
and never calls `convert`. So the two paths are not interchangeable, and the row that
distinguishes them is the seventh one down. All twelve named rows therefore answer with
`NeedsMechanism("macro interpreter")` — `Rename...` included, which *has* a table entry and
never reaches it. `IJ.convert`'s table is a named absence and arrives with `IJ.run`.

## The trigger is a mask, not `isPopupTrigger`

```java
if (toolID!=Toolbar.MAGNIFIER && (e.isPopupTrigger()
        ||(!IJ.isMacintosh()&&(flags&Event.META_MASK)!=0))) {   // ImageCanvas.java:1128
```

`Event.META_MASK` is `4` and so is `InputEvent.BUTTON3_MASK`: the same bit under two names,
which is how a *right button* satisfies a test that reads as a modifier key. That matters
because the JDK sets `isPopupTrigger()` on Windows for the **release** event only, so a
handler in `mousePressed` would never see it — what a teammate's right click actually
reaches is the mask. Both arms are transcribed; `popup_trigger` defaults false.

The **magnifier** is the one tool with no popup, because it has its own use for button 3
(a right click zooms out). PyFiji's toolbar held only the strip *index* — the magnifier is
index 9 and `Toolbar.MAGNIFIER` is 11 — so `Toolbar.toolID`'s switch is transcribed as
`toolbar.tool_id`, the first thing outside the strip to need ij1's id space.

`disablePopupMenu` (`:1305`) is **named and not built**: its only writer in all of ij1 is
`Functions.java:4717`, the `setOption("DisablePopupMenu", …)` macro function, so a flag
PyFiji could never set would be a guard that cannot change an answer.

## Where Windows puts a popup raised at a point

The third placement rule, beside `dropdown_origin` (#25) and `submenu_origin` (#23).
Measured on Fiji's own popup, four launches of `tools/menupopup.py --origin`; the rows are
`menupopup-origin.tsv` and the popup is 153x223 on a 2560x1440 monitor throughout.

| case | asked for | landed at | what it pins |
| --- | --- | --- | --- |
| interior | `1752,150` | `1752,150` | delta 0,0 |
| interior | `821,470` | `821,470` | again, other quadrant, `at` **negative** |
| `edge` | `2540,1420` | `2407,1197` | x clamp (2560−153), y flip (1420−223) |
| `corner` | `-8,8` | `0,8` | x clamp at the other edge; y untouched |

Stated in **window** coordinates like `dropdown_origin` and unlike `submenu_origin`: *the
popup's window top-left is the point.* The finding is that the two axes then run out
differently — **x clamps** into the monitor, **y flips** about the point. Not about the
monitor's bottom, which is where `dropdown_origin`'s third fallback goes. A clamp and a flip
are indistinguishable until the popup is bigger than the gap, so only the corner case
separates them.

The second interior point is what makes the first a rule: one delta of zero could be a
coincidence of that point, and asking through a **negative** component-relative x
(`at = -731,470` on a frame at x=1552) also settles that AWT's component-to-screen
conversion is a plain addition rather than anything clamped to the origin component's bounds
— which matters, because ij1 hands `handlePopupMenu` a point inside a canvas.

Not claimed: whether the y test is `<=` or `<` at the exact edge (one witness, not a
boundary), and the *neither fits* branch, which needs a popup taller than the monitor and is
therefore unreachable once `scrolled_popup_height` has clamped it.

## The second popup, and the third door — both built, in #104

`handlePopupMenu` prefers a **ROI popup** whenever a selection exists and the click is
inside it: eight hard-coded rows from `addRoiPopupMenu` (`:1801-1816`), three carrying an
action command their label is not. When this section was written they were *"in no inventory
this repo has"*; they have one now — `roi-popup.tsv`, and
[`roi-popup.md`](roi-popup.md) is the findings.

Three sentences of the above are corrected there and are worth carrying back:

- **The long click is scheduled in `mousePressed`** (`:1243-1269`), not in `mouseReleased`
  — which is where it is *cancelled* (`:1600-1602`), and that cancel is what makes it long.
  The line range above was `:1231-1270` and the method name was wrong in the same breath as
  *"on press"*.
- **The eight rows act on the front image and not on the canvas that was clicked**, because
  `item.getParent()==Menus.getPopupMenu()` is false for a popup that is a different object.
  Measured with a control rather than deduced.
- **They add eight leaves and no commands**: every one of the eight is a second door onto a
  bar row this repo already builds.

## What the survey now grades, and the one asymmetry on this surface

`command_survey` walks the popup beside the bar, so its twelve rows come under both
ratchets — no label Fiji lacks, no silent row — while `menus.menu_bar().leaves()` is
untouched and the 519 floor and the 1053 + 12 split mean what they always did.

**And it grades a third surface since #104**, on which there is no such asymmetry: the ROI
popup is hard-coded ij1 source with no props line and no fallback, so its eight rows are the
same at every tier and graded on every run. `reference_leaves()` is the union of all three
and `leaves()` is still the two whose walk carries provenance; see
[`roi-popup.md`](roi-popup.md) §5 for why those stay apart.

**But it grades the *image* popup only when the popup is Fiji's.** This is the one surface where the
bare floor is not a *subset* of Fiji's tree: with no install PyFiji shows ij1's props popup,
whose ten labels Fiji draws nowhere — five exist at another path and `Duplicate Image...` at
none. Grading those against Fiji's would report ij1's own fallback as five misplaced rows
and one invention. The pane says which popup it saw, every run, because a check that
silently skipped would read as agreement. `--ijpath` is new here and is what makes the
graded state reachable at all: with `--ijpath C:/Utility/Fiji.app` the popup's twelve rows
land at Fiji's own paths and the silent count stays at one.
