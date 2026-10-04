# `GenericDialog`, and what makes the ZProjection dialog 226×128

Findings from [Build GenericDialog and the field kinds ZProjection needs](https://github.com/aseeber/PyFiji/issues/37)
and [Add the GenericDialog field kinds FolderOpener's dialog needs](https://github.com/aseeber/PyFiji/issues/40).
Two references, independent of each other, and a layout that reproduces both of Fiji's
own milestone-2 dialogs to the pixel from their own `add*` calls.

## What is asserted, and what cannot be

**Every component's box is Fiji's own** — nine of nine for ZProjection and **27 of 27
for Import Image Sequence**, plus the 226×128 and 550×376 clients, the 262×187 and
586×435 frames and the `41,18,18,18` insets, all from
[`stackwin-widgets.tsv`](stackwin-widgets.tsv) and
[`stackwin-geometry.tsv`](stackwin-geometry.tsv). Every `GridBagConstraints` field is
asserted too — `gridx`, `gridy`, `gridwidth`, `anchor`, `fill` and all four insets —
which the reference carries per component and which is what makes the *arithmetic*
checkable rather than only its result.

**What is not matched, and cannot be from the evidence available:** where the glyphs sit
inside those boxes, and the borders. These are AWT components with **native Win32 peers**,
so [`zprojection-dialog-fiji-262x187.png`](zprojection-dialog-fiji-262x187.png) is a
review asset for eyes rather than a diff target — a `QLineEdit`'s frame is Qt's and an AWT
`TextField`'s is Windows' 3-D sunken edge, and no reference here settles the difference.
Said plainly because *"the dialog matches Fiji"* would be a claim outrunning its evidence.

## The peer model

Measured by [`tools/awt_dialog_peers.js`](../../tools/awt_dialog_peers.js) under the
bundled JRE — no Fiji running, `IJ_Prefs.txt` never touched — and committed as
[`awt-peer-metrics.tsv`](awt-peer-metrics.tsv). Widths are rules across the swept font
sizes; the heights below are the values at `Dialog 12`, which
[`font-faces.md`](font-faces.md)`:143` resolves to **Arial at 12 px** and which is the
only size a **dialog** can have (`GenericDialog` takes the ImageJ frame's font,
`GenericDialog.java:107-108`, and ADR 0001 pins `gui.scale` at 1.0).

A *component inside it* can still have another, and one does: `addMessage(text, font,
color)` (§ *The second dialog*). So the heights are kept as the sweep's whole table
rather than as these single values — 21, 22, 23, 24, **24**, 25, 27 over 10–16 px, which
repeats and then jumps two and therefore cannot be interpolated.

| kind | preferred width | height at `Dialog 12` |
| --- | --- | --- |
| `Label` | GDI advance **+ 14** | 23 |
| `Button` | GDI advance **+ 14** | 23 |
| `TextField` | `charWidth('0')·columns` **+ 24** — the *text* does not enter it | 23 |
| `Choice` | longest item's advance **+ 28** — the item *count* does not enter it | 21 / **22** |
| `Checkbox` | GDI advance **+ 19** — five more than a `Label`, which is the box | 23 |
| button `Panel` | `Σw + hgap·(n + 1)` — the gap lands at **both ends** too | 23 |
| bare `java.awt.Dialog` insets | — | `31,8,8,8` |

Three of those rows would have been written down wrong from the single specimen the real
dialog provides.

**`TextField` is `charWidth('0')`-based, not `7`-based.** One measured field (`columns=4`,
52 px) cannot tell the two apart, because `charWidth('0')` *is* 7 at 12 px. The sweep can:
`charWidth('0')` runs 6,6,7,7,8,8,9 over 10–16 px and the width tracks it at every one, so
a literal 7 is wrong at four of the seven. A mutation to `7 * columns` survived the
12 px tests and is killed by the sweep-driven one.

**The `Label` pad is 14 at every size, and the 10 px reading that said 13 was the
measuring stick.** The peers size themselves from **GDI's** advances; the sweep subtracted
Java2D's `FontMetrics.stringWidth`, which differs by one pixel at exactly 10 px. Against
GDI the pad is uniform. This is CONTEXT.md's twenty-first caution — when a measurement is
a difference, both terms need provenance.

**The `Choice` has two heights and they have different jobs.** It reports
`getPreferredSize().height == 21` and occupies `getBounds().height == 22`, measured on the
same component with `setLayout(null)` and no layout manager involved — so the **peer**
adds the row, not the layout. 21 is what positions it: the measured `y=104` in a 23 px row
is `103 + (23-21)//2`, and 22 would give 103. 22 is what covers the screen. Using either
for both gets something wrong.

## The layout

`GridBagLayout` reduced to the case ij1's `add*` calls build — two columns, `EAST`-anchored
labels and `WEST`-anchored fields, and **no weights at all**, because `GenericDialog` sets
`weightx`/`weighty` nowhere. `fill` it does set, on exactly one kind: see
§ *The second dialog*, since no ZProjection row has one. Every measured coordinate of this
dialog follows:

```
column 0 = max(71, 71, 94) = 94        column 1 = max(52, 52, 132) = 132
                                       client width = 226   ✓ measured

rows  = 5+23+3 = 31 | 0+23+3 = 26 | 5+23+5 = 33 | 15+23+0 = 38
                                       client height = 128  ✓ measured

labels anchored EAST: x = 112 - w  ->  41, 41, 18            ✓ measured
fields anchored WEST: x = 112                                ✓ measured
button panel, span 2, EAST: x = 18 + 226 - 111 = 133         ✓ measured
frame = client + getInsets() = 226+36 x 128+59 = 262x187     ✓ measured
```

Two things the arithmetic exposes that reading alone would not.

**The two slice labels are both 71 px by coincidence, not by column.** `"Start slice:"`
and `"Stop slice:"` are *both* 57 px in Arial. Reading their equality as a `GridBagLayout`
column effect — every label the width of the longest — is the available mistake, and
`"Projection type"` at 94 in the same column is what refutes it.

**A column takes its widest cell, and this dialog cannot show that.** Its widest label and
its widest field are both **last** in their column, so "last wins" and "widest wins"
coincide. A mutation to the former passed every assertion until a dialog whose longest
label comes first was added.

## The ticket's own premise that moved

The ticket recorded `gridwidth=REMAINDER` *"on the full-width rows"*. The ZProjection
dialog has **none**: its button panel is `gridwidth=2`, because `showDialog` writes
`addToSameRowCalled ? REMAINDER : 2` (`GenericDialog.java:1551`) and nothing called
`addToSameRow`. `REMAINDER` is `0`, and it appears on **four rows of the
Import-Image-Sequence dialog and no row of this one** — so it belongs to
[#40](https://github.com/aseeber/PyFiji/issues/40). Inconsequential here (in a two-column
grid, `REMAINDER` from `gridx=0` spans the same two columns) and load-bearing there, where
it sits on *field* rows at column 1 and decides whether the field widens its column.

**And the parenthesis above stopped being true with
[#525](https://github.com/aseeber/PyFiji/issues/525)**: *"in a two-column grid, `REMAINDER`
from `gridx=0` spans the same two columns"* holds only while the grid is two columns wide.
`Image ▸ Properties...` calls `addToSameRow` three times and so needs **four**, and its
button row takes the `REMAINDER` arm of `:1551` — the first dialog in this project to take
either. `generic_dialog.column_count` is the derivation; [`same-row.md`](same-row.md) is the
reading.

## Modality

ADR 0009 left this open as *"where the AWT-to-Qt difference will be sharpest"*. It is
sharp — AWT's `Dialog.setVisible(true)` starts a nested event pump **on the calling
thread**, and Qt forbids touching a widget off the GUI thread — but it needed no new
mechanism. `show_dialog` emits on the Marshal and waits on a `threading.Event`, and
`AutoConnection` makes one code path serve both of ADR 0009's entry points:

| entry point | delivery | what happens |
| --- | --- | --- |
| `executer.do_command` (every menu click) | queued | emit returns at once, worker blocks on the Event, GUI thread runs `exec()` |
| `executer.run` (`IJ.run`, the suite) | **direct** | `exec()` opens its nested loop *inside* the emit; the Event is set before the wait |

Measured, not reasoned: the probe recorded `exec()` returning *before* the emit on the GUI
thread and after it on a worker. So ADR 0009's refusal to force `QueuedConnection` turns
out to have been load-bearing for a case it was not written for.

The modal run is factored behind `ui/generic_dialog.run_modal` **so the suite can drive
the whole hop without showing a window** — `exec()` shows one and waits for a person, so a
test reaching it hangs rather than fails. That is the third time this repo has met that
failure mode and the second time the fix was upstream in the tests rather than a timeout
in the runner.

## The macro half

`showDialog` has two branches, and the second is why field order and label text are
load-bearing: under a macro it disposes without showing and every `getNext*` reads its
value out of the recorded options string **by the field's label** (`:1509-1512`,
`:1195-1198`). `ij1/macro.py` transcribes the protocol — `Macro.getValue`'s three quoting
forms and its not-preceded-by-a-letter rule, `trimKey`, and a **thread-keyed** options
table — and the branch stays live, exercised by the suite, so it is not dead code with a
comment claiming a mechanism.

What stays absent, named rather than stubbed: the interpreter that would write that string,
and the `Recorder` that would record one.

Two details worth carrying to #40:

- **`trimKey` truncates to the first word**, so `"Start slice:"` is `start` and
  `"Starting image:"` is `starting` — they do **not** collide, which is narrower than it
  looks. A real collision (`"Start frame:"`) gets `start_0` from `saveLabel`'s uniquifier.
- **`getValue` lower-cases the key it looks for and never the options string**, so a
  hand-written `Start=7` does not answer a lookup of `start`. Harmless in ij1, where
  `Recorder` writes keys through the same `trimKey`; a live hazard for PyFiji, whose option
  strings are hand-written.

## The second dialog, and what one dialog could not tell you (#40)

`FolderOpener`'s Import Image Sequence dialog is **27 components in seven classes** from
eleven `add*` calls, and it is worth more than its size suggests: it discriminates four
rules the ZProjection dialog leaves coincident.

| rule | ZProjection says | Import says |
| --- | --- | --- |
| a column's width | widest and last coincide — both its widest cells are last | **widest wins**: `Count:` at 50 and the Dir panel at 500 are neither last |
| `TextField` columns | one field, `columns=4` | `Count:` 6 → **66** and `Start:` 6 → **52**, four rows apart |
| `FlowLayout` alignment | one `CENTER` panel at its preferred width | two more `LEFT` panels — still at preferred width, so still coincident |
| peer height | one font, 23 px | two fonts: **21** at `IJ.font10`, 23 at `Dialog 12` |

**`columns -= 2` is `addNumericField`'s alone** (`:184`). `addStringField` does not
narrow itself, so the same 6 asked for by two methods four rows apart draws 66 px and
52 px. One specimen of each kind could not have separated the rules; this dialog carries
both, and it is what a mutation making the string field narrow itself dies on.

**`fill = HORIZONTAL` is the only thing in the layout that widens a component.**
`addMessage` sets it and restores `NONE` immediately (`:805`, `:815`), so a dialog with
no message never sees a non-`NONE` fill — which is why #37 reproduced a whole dialog
without implementing it. The measured hint labels are 495 px: `550 - 55` of left inset,
against about 110 px of text.

**A component can carry its own font, and the peers are shorter there.** `IJ.font10` is
`SansSerif 10`, and the sweep gives a `Label` 21 px at 10 against 23 at 12. Two pixels
a row, four pixels of dialog height, and the client height is asserted exactly — so one
number for both would have failed. The height table is *not* interpolatable:
21, 22, 23, 24, **24**, 25, 27 repeats and then jumps two.

**`setInsets` owns three of the twelve rows** (`FolderOpener.java:577`, `:579`, `:583`).
It is a one-shot flag consumed by the next `add*` (`:1153-1157`) and it has **no right
inset** — `getInsets` returns 0 there whatever the `add*` would have used, which is why
every custom-inset row in the reference ends `,0`.

**`addDirectoryField` reparents its own field.** `addStringField` adds a `Label` and a
`TextField`; then `panel.add(text)` *moves* the field into a `FlowLayout(LEFT,0,0)`
panel beside a `Browse` button and copies the field's constraints onto the panel
(`:344-348`). In AWT that is a real move — a `Component` has one parent — so the
dialog's children are `Label, Panel` and the directory lives one level down. That cost a
bug: `ui/`'s read-back walked `gd.cells` flat and would have kept the remembered path
however the user changed it, on the one field the command is about.

**The field's width comes from the stored path**, clamped to `[25, 60]` columns
(`:329-331`). So the measured 444 px field is the *upper* clamp and says only that the
team's remembered directory is longer than 60 characters — and `586×435` is a fact about
their `IJ_Prefs.txt`, not about the dialog. A short path gives a narrower window.

**`ij.gui.TrimmedButton` is an ordinary `Button` here.** Its whole purpose is
`getPreferredSize() = getMinimumSize() - trim`, and the trim at its one call site is
`IJ.isMacOSX()?10:0` (`:342`) — zero on the branch ADR 0001 pins. `"Browse"`'s GDI
advance is 42 and the button is 56, which is the `Label`/`Button` pad again.

## The three premises this ticket moved

**`addHelp` makes no network call.** The ticket recorded *"a network call PyFiji has
never made, to a host it has never contacted"*. `showHelp` runs
`new MacroRunner("call('ij.plugin.BrowserLauncher.open', '<url>');")` (`:1917-1929`),
and `BrowserLauncher.openURL` hands the URL to the OS shell to open in the user's
**default browser**. ij1 opens no socket and neither does PyFiji:
`QDesktopServices.openUrl` is the same handoff. The decision was therefore about
outward reach, not about HTTP — and it is still PyFiji's first, so it is named at its
site. The `<html>` arm, which builds an `ij.gui.HTMLDialog` instead of launching
anything, is refused by name.

**The Browse chooser is Swing's, and it is not an OS surface.** The ticket said *"a file
dialog is an OS surface … `ij1` uses AWT's"*. `DirectoryChooser` sends **macOS** to
`java.awt.FileDialog` and everything else to **`javax.swing.JFileChooser`** under
`Java2.setSystemLookAndFeel()`, in `DIRECTORIES_ONLY` mode with its approve button
relabelled `"Select"` (`DirectoryChooser.java:19-30`, `:36-64`). On the Windows branch
ij1 shows a Java widget wearing the Windows theme, not the shell's folder picker. So
Qt's `QFileDialog` against ij1's is Qt's widget against Swing's, with neither being the
platform's — a declared divergence with no reference to settle it, worded the same way
as an AWT `TextField`'s border.

**The drag-and-drop hint points at a feature that is not the dialog's.**
`tf.setDropTarget(null); new DropTarget(tf, new TextDropTarget(tf))` is inside
`addStringField` (`:308-309`), so **all three** of this dialog's string fields accept a
dropped path and neither numeric field does. The drop sets the field's text, appending
`/` only when the path is an existing **directory** (`:2012-2013`). It belongs to #37's
widget; the hint label just happens to describe it.

## `getNextBoolean` is not like the other four

Every other kind reads its macro value through `Macro.getValue`. A checkbox is ticked by
its **bare key being present**, through `isMatch` (`:1348-1350`, `:1355-1382`) — and the
consequence is a live hazard rather than a curiosity:

- `sort` ticks it. **`sort=true` does not**, and neither does `sort=false`: the lookup is
  for `sort` followed by a *space*, and `sort=` is neither. Both `=` spellings come back
  clear, so `all=true` reads as the opposite of what it says. **Omitting the key is the
  only way to mean False.** Harmless in ij1, where `Recorder` writes checkbox keys bare;
  a real trap for PyFiji, whose option strings are hand-written — the same shape as the
  `getValue` lower-casing hazard below.
- A bracketed literal is skipped, so `title=[a sort b]` does not tick `sort`. The
  *space* is what reaches that check: `title=[sort b]` is already excluded by the word
  boundary, which is why a mutation removing the bracket state machine survived until a
  case with a space inside the brackets was added.
- `i > 1`, not `i > 0` (`:1370`), so the "not preceded by `=`" guard is **not applied at
  index 1**. An options string beginning `= ` therefore ticks the checkbox that follows.
  ij1's own off-by-one, asserted rather than fixed.
- A bare key at the very **end** of the string ticks only because `Macro.getOptions`
  appends a space (`Macro.java:90`). A rule that looks local to `isMatch` and depends on
  one two files away.

## What the `---` in the Count field actually is

`showDialog` lists the remembered directory to count what is in it (`:570-575`). The
team's no longer exists, so `File.list()` returns null and `countStr` keeps its initial
literal `"---"`. Three lines later `Tools.parseDouble("---")` is NaN, so `nFiles` is
**never assigned** and the import defaults to the whole list. The field that looks like a
broken readout is the *default behaviour*; a `0` there would import nothing and look
tidier.

`trimFileList` returns **null and not an empty list** when nothing survives (`:753`), so
an existing folder holding only `.txt` files reads the same `---` as a missing one. Two
different facts arriving as one string.

## Absences, each named at its site

~~`GridBagLayout`'s column-growth pass, which neither measured dialog reaches~~ — **two
menu rows reach it, and [#324](https://github.com/aseeber/PyFiji/issues/324) is where that
was found. ij1 gives every widget `gridwidth = 2` except a label/field pair
(`GenericDialog.java:558` for a checkbox), so a dialog with no `addNumericField`,
`addStringField` or `addChoice` has no single-column cell at all and both columns come out
0 px wide: `Process ▸ FFT ▸ FFT Options...` (one message, six checkboxes, 90 px needed) and
`Image ▸ Overlay ▸ Add Selection...`' no-selection dialog (one message, one checkbox, 279 px
needed), which has been reaching it since [#288](https://github.com/aseeber/PyFiji/issues/288)
on a row `overlay_commands.BUILT_LABELS` still names. The first is
`command_survey.MECHANISM_NAMES`' `GridBagLayout's column-growth pass` from #324 and is the
only backlog row declared against it; closing the gap wants a **measured** dialog geometry,
and every dialog [`dialog-position.md`](dialog-position.md) measures has fields in it** —
and which **raises** rather than guessing a distribution rule; ~~`GUI.centerOnImageJScreen`, whose
measured position is `1149,301` — an x that is exactly `(2560-262)//2` on the monitor at the
desktop origin and a y that is not the screen centre, so the *rule* is unmeasured~~ —
**settled by [#42](https://github.com/aseeber/PyFiji/issues/42): the vertical divisor is
`4`, not `2`, so `301` is `(1392-187)/4` and the y was never trying to be the centre. See
[`dialog-position.md`](dialog-position.md)**; ~~`addToSameRow`, and therefore every
`c.insets.left` mutation only it can observe~~ — **built by
[#525](https://github.com/aseeber/PyFiji/issues/525)**, together with the column count
`arrange_grid` had been assuming; see [`same-row.md`](same-row.md);
`MultiLineLabel`, for an `addMessage` whose text has a newline — a `Canvas` whose height is
its own line count rather than a peer's; ~~`enableYesNoCancel`'s `No` button~~ (#378);
`setEchoChar`; sliders, radio buttons, text areas, ~~checkbox groups~~ (#378), image panels,
`addButton`, `addImageChoice`.

**`addPreviewCheckbox` and the listener chain left this list in
[#106](https://github.com/aseeber/PyFiji/issues/106).** `addPreviewCheckbox` (both overloads,
which differ by more than the label — the one-argument form declines on a composite in
COMPOSITE mode), `getPreviewCheckbox`, `isPreviewActive`, `previewRunning`,
`addDialogListener`, `notifyListeners`, `getMessage`, and `dispose`/`finalizeRecording` are
all transcribed. What is still absent is the background **thread** the preview would run on,
which belongs to `PlugInFilterRunner` and is named there.

Two of those carry findings rather than widgets.
[`plugin-filter-runner.md`](plugin-filter-runner.md) §9 has the sharp one: `dispose()` calls
`finalizeRecording()`, which calls the **first** dialog listener — so `dialogItemChanged` runs
**twice** on every path, and `MaximumFinder` needs both calls to get its output type right,
because `:161` reads a static that `:169` is about to overwrite. A method whose javadoc is
about the macro recorder decides which image a click produces.

`add_checkbox`, `addStringField`, `addDirectoryField`, `addMessage`, `addHelp` and
`addNumericField`'s `units` panel **were on this list and are now built** (#40), and
`addFileField` **left it with [#103](https://github.com/aseeber/PyFiji/issues/103)** — four
lines, of which one is the only difference from `addDirectoryField`, plus the `"file"` arm
of `BrowseButtonListener`, which turns out to move three `OpenDialog` statics where the
`"dir"` arm carefully moves none. See [`file-field.md`](file-field.md). The two
`showHelp` arms are split: the browser handoff works, the `<html>`/`HTMLDialog` arm refuses
by name.
