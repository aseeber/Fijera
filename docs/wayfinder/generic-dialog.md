# `GenericDialog`, and what makes the ZProjection dialog 226×128

Findings from [Build GenericDialog and the field kinds ZProjection needs](https://github.com/aseeber/PyFiji/issues/37).
Two references, independent of each other, and a layout that reproduces Fiji's own
dialog to the pixel from three `add*` calls.

## What is asserted, and what cannot be

**Every component's box is Fiji's own** — nine of nine, plus the 226×128 client, the
262×187 frame and the `41,18,18,18` insets, all from
[`stackwin-widgets.tsv`](stackwin-widgets.tsv) and
[`stackwin-geometry.tsv`](stackwin-geometry.tsv).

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
sizes; heights are values at `Dialog 12`, which
[`font-faces.md`](font-faces.md)`:143` resolves to **Arial at 12 px** and which is the
only size a dialog can have (`GenericDialog` takes the ImageJ frame's font,
`GenericDialog.java:107-108`, and ADR 0001 pins `gui.scale` at 1.0).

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
labels and `WEST`-anchored fields, no weights and no fill, because `GenericDialog` sets
neither. Every measured coordinate follows:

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

## Absences, each named at its site

`add_checkbox` (the metric is measured, the queue and `getNextBoolean` are not);
`addNumericField`'s `units` panel; `GridBagLayout`'s column-growth pass, which no measured
dialog reaches and which **raises** rather than guessing a distribution rule;
`GUI.centerOnImageJScreen`, whose measured position is `1149,301` — an x that is exactly
`(2560-262)//2` on the monitor at the desktop origin and a y that is not the screen
centre, so the *rule* is unmeasured; sliders, radio buttons, text areas, string fields,
checkbox groups and the `PlugInFilter` preview machinery.
