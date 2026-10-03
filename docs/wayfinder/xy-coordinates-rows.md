# `ij.plugin.XYCoordinates` — one row, two writers, and a private static field between them

[#408](https://github.com/aseeber/PyFiji/issues/408). `Analyze ▸ Tools ▸ Save XY
Coordinates...` is `IJ_Props.txt:358` — `tools01="Save XY Coordinates...",ij.plugin.XYCoordinates`.

The instrument is `tools/xy_coordinates_survey.py`, in three commands:

    .venv/Scripts/python.exe tools/xy_coordinates_survey.py --write-synth
    .venv/Scripts/python.exe tools/xy_coordinates_survey.py --measure
    .venv/Scripts/python.exe tools/xy_coordinates_survey.py --compare

**26 cases, 260 graded cells, nothing gated, and every one agrees.**
`docs/wayfinder/xy-coordinates-reference.tsv` is the reference and `-env.tsv` the readings it
was taken under; `src/pyfiji/ij1/xy_coordinates.py` is the port and
`tests/test_xy_coordinates.py` its 34 tests, six of them a mutation pass.

| | before | after |
| --- | --- | --- |
| this row's bucket | `NotBuilt` | **`NeedsMechanism`** on `ij.io.SaveDialog` |
| purpose-built references taken | — | **1**, 26 cases over 8 specimens |
| committed cells asserted | 0 | **260**, 0 gated, all agreeing first run |
| backlog rows | 184 | **184** — `NeedsMechanism` stays in it |
| rows still somebody's to build | 53 | **52** |
| labels on `ij.io.SaveDialog` | 14 | **15** |
| `port_barrier` pins | 233 / 281 / 92 | **234 / 282 / 93** |
| `join_keys` sites / groups / files | 122 / 97 / 58 | **123 / 98 / 59**; `accumulators` held at 25 |
| `fiji_locks` *neither* | 56 | **57** |
| `command_registry` queue rows | 129 | **130** |
| `macros_rows` denominator / `interpreter_hits` | 233 / 31 | **234 / 32** |

---

## 1. The row has two writers and they share nothing but the label

`run(String)` decides at `:28`, before it asks anything, which of two entirely different
files a click produces:

```
    Roi roi = imp.getRoi();                                                    :25
    String options = Macro.getOptions();                                       :26
    boolean legacyMacro = IJ.isMacro() && options!=null                        :27
        && options.contains("background=");
    if (roi!=null && roi.isArea() && !legacyMacro) {                           :28
        saveSelectionCoordinates(imp);                                         :29
        return;                                                                :30
    }
```

They disagree about everything a user can see:

| | full-image door `:32-140` | selection door `:143-172` |
| --- | --- | --- |
| chooser's default extension | `.txt` (`:86`) | `.csv` (`:144`) |
| delimiter | tab, always | `,` or tab, from the **path** (`ResultsTable.java:1369-1370`) |
| header row | none | `X,Y,Value` or `X,Y,Red,Green,Blue` |
| `y` column | flipped by a checkbox, §3 | the image's `y`, never flipped |
| value | `Float.toString` on 32-bit, `(int)` otherwise | a `double` through `ResultsTable`'s formatting |
| the Log | one line per slice | nothing |
| progress | §4 | nothing |
| the selection afterwards | **deleted** (`:46`) | kept |
| a dialog first | yes, seven lines of message | no |

`sel` and `seltxt` in the reference are the same selection through the same door to two path
extensions — 153 bytes either way, one delimiter character apart, different digests.

## 2. Which door a click takes is decided by a private static field

`:27` is one expression asking two different questions:

* `Macro.getOptions()` (`Macro.java:86-95`) returns null unless **the thread's name** starts
  with `Run$_`. It is the question sixteen instruments in this tree ask.
* `IJ.isMacro()` (`IJ.java:440-442`) is `macroRunning || Interpreter.getInstance()!=null`,
  and `macroRunning` is a **private static field** (`IJ.java:69`) that only `IJ.run`,
  `IJ.open` and `IJ.newImage` write (`:324-327`).

So `:26` and `:27` disagree about what *"a macro is running"* means, one line apart. With an
area selection and a `background=` key the row writes:

| | `legacy` | `notlegacy` |
| --- | --- | --- |
| `IJ.macroRunning` | `true` | `false` |
| specimen, selection, options, path | identical | identical |
| bytes | **713** | **153** |
| lines | 98 | 21 |
| first line | `0\t0\t5` | `X\tY\tValue` |
| the selection afterwards | gone | `Rectangle:3,2,5,4` |

`legacy`'s file is byte-identical to `plain`'s — the whole-image dump of a specimen with no
selection at all. So the same click, on the same image, with the same selection and the same
options, produces a 98-line dump of every pixel from a macro and a 21-line table of twenty
pixels from anything else.

This is [#429](https://github.com/aseeber/PyFiji/issues/429)'s finding one class over and
from the opposite side. There the field had to be **set** for a no-window arm to be taken and
the oracle set it by reflection; here it is read to decide which of two files a user gets,
and the oracle sets it on one case and not on the other so the pair can be measured against
each other. `tools/macro_fork.py`'s whole subject is that `IJ.run` and a click are two arms;
this row is the sharpest instance of it in the tree, because the two arms do not differ in a
dialog default — they differ in the *format of the file*.

**Neither half of `:27` can be reached from the user interface.** A click sets neither the
thread name nor the flag, so the legacy arm exists only for a macro that names
`background=` — a key the dialog will happily record but which a person has no way to type
into it. The arm is a compatibility shim for macros written before the selection door
existed, and its cost is that the row's behaviour is not a function of anything on screen.

## 3. The printed `y` is the loop counter on both arms of the checkbox

`:113` and `:118` are a double negation:

```
    for (int i=0; i<height; i++) {                                             :112
        int y = invertY?i:height-1-i;                                          :113
        for (int x=0; x<width; x++) {
            v = ip.getPixelValue(x,y);                                         :115
            ...
                pw.println(x+"\t"+(invertY?y:height-1-y)+"\t"+zstr+v);         :118
```

`invertY` true gives `y = i` and prints `y`; false gives `y = height-1-i` and prints
`height-1-y`, which is `i` again. **The printed coordinate is `i` in both arms**, so the `y`
column of the file is `0, 0, …, height-1` in that order whatever the checkbox says, and what
the checkbox moves is which image row is sampled at each printed coordinate.

Measured on `tall`, whose 25 rows make it legible: `tall` and `tallinv` have the same line
count, their first lines both carry `y=0` and their last lines both carry `y=24`, and their
digests differ. The file for a ticked box over an image is the file for an unticked one over
that image flipped.

The checkbox is labelled *"Invert y coordinates off (0 at top of image)"*, which describes
the outcome correctly. What is worth recording is that the implementation says it twice and
the two cancel — and that one statement in the loop reads `y` itself rather than the printed
value, which is §4.

### 3a. And for an RGB image the background test is a comparison of brightnesses

`:35`'s background and `:115`'s value are both `ip.getPixelValue(x,y)`, which for a
`ColorProcessor` is `r/3 + g/3 + b/3` in float (`ColorProcessor.java:402-413`) — **not** the
packed `0xRRGGBB`. So two different colours with the same brightness are both background, and
`:61` gives an RGB image no background field at all, so there is no way to change it.

`rgbdup` is the specimen built for this: its corner is `(3,3,3)` and its `(2,1)` pixel is
`(9,0,0)`, which are `1+1+1` and `3+0+0`. 24 pixels, 22 written, `corner` recorded as `3.0`.

The mutation pass is what says how narrow the finding's evidence is: replacing
`getPixelValue` with the raw sample moves **five cells and all five are `rgbdup`'s**. `rgb`'s
corner is `(0,0,0)`, whose packed value and whose grey are both zero, so it cannot see the
difference; `selrgb` goes through the other door, which reads the packed int on purpose
(`:162`). One specimen of twenty-four pixels carries the whole of §3a.

## 4. The progress bar runs backwards when the box is ticked

`:130` is the one statement that reads `y` rather than the printed coordinate:

```
        if (slices==1&&y%10==0) IJ.showProgress((double)(height-y)/height);    :130
```

`y` ascends under `invertY` and descends without it, so:

| | `tall` | `tallinv` |
| --- | --- | --- |
| `IJ.showProgress` calls | `0.2, 0.6, 1.0, 1.0` | `1.0, 0.6, 0.2, 1.0` |

**Measured, not read.** `IJ.showProgress` is `if (progressBar!=null) …` (`IJ.java:774-791`)
and `IJ.progressBar` is a private static only `IJ.init` writes, so with no ImageJ instance
every call is a no-op. The oracle installs a `ij.gui.ProgressBar` subclass by reflection
whose `show` appends to a list — overriding only the `(double, boolean)` form, because both
of ij1's others funnel into it, so the fraction recorded is the one ij1 computed and not one
this repo re-derived.

Two more readings come out of the same column:

* **`y%10==0` tests the image row, not the loop counter.** Sixteen of the 26 cases report
  `[1.0, 1.0]` — one call at `y == 0`, where `(height-0)/height` is 1.0 whichever way the
  scan runs, and one from `:138`'s unconditional `showProgress(1.0)`. Every specimen under
  ten rows high therefore tells the bar *finished* twice and nothing else. Every sample image
  ij1 ships is taller than ten rows, which is why this is easy to miss.
* **The stack arm reports a fraction greater than one.** `:132` is
  `IJ.showProgress(z+1, slices)`, and `ProgressBar.show(int,int)` is
  `(abs(currentIndex)+1)/abs(finalIndex)` (`ProgressBar.java:118-126`) — the javadoc asks for
  a zero-based index. A three-slice stack reports `2/3, 3/3, 4/3`, and `show(double,boolean)`
  treats `progress >= 1` as finished (`:82-83`), so the last two slices are both reported as
  done. `stack` and `stackinv` carry it.

## 5. A selection is deleted before a dialog the user can still cancel

```
    imp.deleteRoi();                                                           :46
    ...
    gd.showDialog();                                                           :73
    if (gd.wasCanceled())                                                      :74
        return;                                                                :75
```

Twenty-seven statements separate them, and nothing between `:74` and the end of the method
puts the selection back. So opening this dialog on a line, polyline, point or angle selection
and pressing Cancel costs the selection — the command did nothing else and the image is not
the way it was found.

`ij.plugin.Grid`, two rows away in the same submenu, is the counter-example: it keeps
`gridOnEntry` at `Grid.java:41-43` for exactly this and restores it in its own `wasCanceled`
arm at `:184-192`.

A macro cannot press Cancel, so what the reference measures is the deletion itself: `line`
arrives with a `Straight Line:1,1,8,6` and leaves with `roi.after` null, and its file is
byte-identical to `plain`'s — the selection contributed nothing to the output and was
destroyed anyway. PyFiji's side can reach the cancel arm, and
`tests/test_xy_coordinates.py` drives `read_dialog` to assert the selection is gone before
the dialog is shown at all.

**The area-selection case is not exempt by kindness but by ordering**: `:28` returns at `:30`
before `:46` is reached. Under the legacy arm of §2 it is *not* exempt — `legacy`'s
`roi.after` is null, so a macro carrying `background=` destroys the very selection the other
door would have saved.

## 6. `Float.toString` is the printer, and Java 8 does not always print the shortest

`:118` is `x+"\t"+…+v` with `v` a **float**, so `String.valueOf(float)` decides the bytes of
every 32-bit file. `image_plus.java_float_string` is that conversion, beside
`java_double_string` for the reason that one gives — a `java.lang` primitive a port needs,
kept where its siblings are.

`repr(float(np.float32(v)))` is the wrong spelling and `ij1/convolver.py:908-916` is that
mistake, kept: widening first gives the shortest **double**, so `0.1` prints
`0.10000000149011612`. That module's one reader has only ever been handed `1.0`, where both
spellings agree; changing it would move a module #408 does not measure, so it is named as
residue rather than fixed under cover of this ticket.

**The env table carries 24 bit patterns of ij1's own `Float.toString`, and this port
reproduces 21.** The three it does not are one defect — JDK-4511638, fixed only in JDK 19 and
so live in the Zulu 8 the fidelity target runs on. Java emits one digit more than a
round-trip needs:

| bits | what it is | Java 8 | shortest round-trip |
| --- | --- | --- | --- |
| `00000001` | `Float.MIN_VALUE` | `1.4E-45` | `1.0E-45` |
| `00800000` | `Float.MIN_NORMAL` | `1.17549435E-38` | `1.1754944E-38` |
| `4ceb79a3` | `123456792.0` | `1.23456792E8` | `1.2345679E8` |

Both strings in each row denote the same `float32`, which is what makes this an extra digit
rather than a wrong answer — and it is the same divergence `java_double_string` records at
`Double.MIN_VALUE`.

**And no value any specimen writes reaches it.** All 220 floats the four 32-bit cases print
are reproduced exactly, which is why the reference has no gated cell while three `env.float.*`
cells do. The residue is a closed literal — `xy_coordinates_survey.FLOAT_RESIDUE`, keyed by
bit pattern with the reason beside it — and a fourth disagreement fails `--compare`, so the
excused set cannot grow quietly.

The bit patterns were chosen to straddle the two boundaries Java's format turns on (`1e-3`
and `1e7`, both sampled from either side) and the two ends of the type, rather than sampled
from the specimens. A printer graded only where the specimens landed would be a printer
graded nowhere interesting.

### 6a. Typing the number the dialog is showing is not the same as leaving it

`GenericDialog.getNextNumber` short-circuits when the text is unchanged:

```
        if (theText.equals(originalText)) {                                    :1203
            value = defaultValue;                                              :1204
```

`defaultText` holds `IJ.d2s(defaultValue, digits)` and `defaultValues` holds the **unrounded**
double, so leaving the field alone returns full precision. `f32`'s corner is `0.012345679`
and `:60` gives the field four decimals, so the dialog shows `0.0123` — and a macro that
passes `background=0.0123` hands `getNextNumber` a string *equal to the field's own text*,
takes the shortcut, and gets `0.012345679` back.

| case | options | lines | file |
| --- | --- | --- | --- |
| `f32` | *(none)* | 62 | — |
| `f32typed` | `background=0.0123` | 62 | byte-identical to `f32` |
| `f32typed2` | `background=0.01230` | **63** | the corner is no longer background |

The same number spelled with a trailing zero is a different string, so it parses, and the
file gains a line. A macro cannot ask for the value the dialog is displaying.

## 7. Where the row stops, and the ruling about which gap it names

`ij.io.SaveDialog` is the first thing a click cannot do on **both** doors — `:86` and `:144`
— so the row is `NeedsMechanism` naming it, and the mechanism's queue goes from 14 labels to
15. Twelve of those are `File ▸ Save As`
([#449](https://github.com/aseeber/PyFiji/issues/449)'s eleven and
[#410](https://github.com/aseeber/PyFiji/issues/410)'s one), plus `File ▸ Save` and
`Plugins ▸ Install...`; this is the first from `Analyze`, and the first anywhere whose class
opens the chooser twice.

**The chooser is not the whole of what this row waits on, and `AVI_Writer`'s is.** `:59` is
`gd.addMessage(msg, null, Color.darkGray)` with a seven-line string, and
`GenericDialog.java:794-795` builds an `ij.gui.MultiLineLabel` for a message containing a
newline — a `Canvas` that measures its own lines, so no peer metric answers for it.
`ij1/generic_dialog.py:1879-1886` refuses it, in `layout` rather than in `add_message`
(#167), which is why the macro arm every case here is driven on runs the whole dialog and a
click does not. So on the full-image door a click stops **thirty statements earlier** than
the chooser.

Both are declared entries of `command_survey.MECHANISM_NAMES`, and a refusal sentence must
match exactly one — `ij1/compiler.py:423-426`'s rule, that a sentence naming two makes the
row's queue position depend on the order of that tuple. The ruling is `ij.io.SaveDialog`, on
three counts:

1. it is the gap **neither** door avoids, where the label blocks one of two;
2. it already has fourteen labels where the label has one (`Edit ▸ Options ▸ Compiler...`);
3. a queue that filed this row under the label would understate the chooser and overstate a
   one-row mechanism.

**The cost of that ruling is stated rather than hidden: landing the chooser alone does not
turn this row green.** A click with no selection would still stop at `:59`. That is the
property `MECHANISM_NAMES`' own comment records for four other names,
`ij.gui.MultiLineLabel` among them — landing a mechanism is not the same as landing a row —
and it is recorded here so a reader who pays for the chooser knows what they will get: the
selection door, and not the other one.

### 7a. And there is no seam below the chooser, which is the difference from `AVI_Writer`

`AVI_Writer.writeImage(imp, path, compression, quality)` is `public` and takes the path the
chooser would have produced, so #410's oracle called it directly and `ij1/avi_writer.py`'s
`write_image` answers a caller who never touched a dialog. Here both loops are **inside**
`run` — one inline at `:102-140`, one in a `private` method — so ij1 offers no such door.

`write_coordinates`, `write_selection_coordinates` and `read_dialog` in
`src/pyfiji/ij1/xy_coordinates.py` are module-level functions **this port adds**. The
transcription is line for line and what is new is only that they can be called; the
alternative was to leave 39 statements unreachable and ungraded. `run` calls `read_dialog` in
place, so the statement order a reader follows is unchanged.

That absence is also why the oracle drives the row **whole** rather than a seam below it.
`SaveDialog`'s constructor returns before it builds anything when `isMacro()` answers
(`SaveDialog.java:28-29`, `:57-79`): it reads `Macro.getValue` under the dialog's own title
and then under the literal key `path`, so a `path=` naming a file hands back
`Opener.getDir`/`getName` with no chooser. `GenericDialog` latches the same question in its
constructor and `showDialog` then `dispose()`s instead of `setVisible(true)`. One renamed
thread per case suppresses both.

## 7b. The eleven bytes were the sweep's own session, and the row runs

[#516](https://github.com/aseeber/PyFiji/issues/516). Section 7 above is history as of that
ticket: the chooser landed with
[#482](https://github.com/aseeber/PyFiji/issues/482), the `MultiLineLabel` ruling was
overturned by [#507](https://github.com/aseeber/PyFiji/issues/507), the row was re-filed
onto `ResultsTable.saveAs`, and that name is now retired too. **`Analyze ▸ Tools ▸ Save XY
Coordinates...` runs**, and `ij1/xy_coordinates.py` declares `MENU_ROWS` with an empty
`MENU_GAPS`.

#507 drove the selection door and measured a file **eleven bytes longer** than
`command-effects.tsv:366` records, on both specimens — 2,811 against 2,800 and 3,339 against
3,328 — and concluded that the rendering of the 256 rows disagreed with ij1's. Four things
were wrong with that reading and the first one made the other three invisible.

**The digest was never compared.** `command_effects.js:695-705` is `dfile`, which runs
`MessageDigest.getInstance("SHA-256")` (`:669`) and takes the first four bytes through
`hex8` (`:670-677`). The test guarding the refusal computed a `zlib.crc32` and asserted it
**differed** from those eight characters. No pair of byte strings could have falsified that,
so a refusal stood for a ticket on an assertion that could not fail. `command_survey.dstr`
is the port's own reader of the same construction and had been in the tree the whole time.

**ij1 wrote no heading line, and arithmetic alone says so.** The 16-bit specimen's 256 rows
are uniform — `"XX\tYY\tVVVVV"` plus CRLF, 13 bytes — and 256 × 13 = 3,328, which is the
whole of what the cell records. There is no room in it for a heading, and the 8-bit
specimen's 2,800 decomposes the same way (256 × 8 plus 752 digits).

**A clean ij1 *does* write one, so the port's heading is right as well.** The six
selection-door cases of `docs/wayfinder/xy-coordinates-reference.tsv` were driven under
`jjs` with no Fiji and no preferences, and every one records `first=X,Y,Value` (or
`X,Y,Red,Green,Blue`) against `lines=21` for a 5×4 rectangle. Both readings are true, so the
difference is not between the two ports — it is between two **sessions**.

**The session that differs is the sweep's own, and the row that differed it is row 133.**
`Edit ▸ Options ▸ Input/Output...` is row 133 of `command-effects.tsv`'s 424 and this row is
365 — the file's order is the drive order, which `tools/command_effects.js`'s own `#185`
note fixes by naming `Overlay Options...` as *"row 245 of 424 … so 178 rows inherit it"*.
`Options.java:162` is

    Prefs.dontSaveHeaders = !gd.getNextBoolean();

and the same file's `:505-512` records the pathology that makes it fire: `getNextBoolean`
reads `cb.getState()` and discards it, answering `isMatch(options, key+" ")` against an
options string that is only `path=<W>/o.tif`, so **every checkbox of every dialog in that
run read false**. `!false` is `true`. Nothing in `reset()` can put it back:
`restorePrefs()` restores `Prefs.ijPrefs`, and `Prefs.java:578`'s loader for this bit is
**commented out**, so it is not among the 41 booleans that even the `Prefs.loadOptions()`
repair [#174](https://github.com/aseeber/PyFiji/issues/174) proposed would re-derive. The
290 rows after 133 were all measured with it set; this is the first one where that is
visible.

With it set, `ij1/results_table.save_as` writes **2,800 bytes digesting `44123408`** and
**3,328 digesting `0f014fd6`** — the cell's own values, byte for byte, on both specimens.

### What this says about the queue's evidence

[#507](https://github.com/aseeber/PyFiji/issues/507)'s lesson was that *a name whose own
comment says landing it moves nothing is a name to re-drive*. This one is a notch below it
and is about evidence rather than rules: **a name resting on a measured disagreement is only
as good as the comparison that measured it.** `ResultsTable.saveAs` was the only entry in
`command_survey.MECHANISM_NAMES` whose gap was a claimed disagreement rather than an
absence, the only one whose site the port *called on every run of the row*, and its own
`mechanism_reach.SITES` comment said as much — *"whoever reads this row's columns should
expect them to say nothing useful"*. It was ranked anyway. A refusal whose reason is a
digest is exactly what `tools/claim_audit.py` cannot read, and this is the first time that
blind spot has cost a name.

The citation in the refusal is worth one more line, because it was not decoration and it was
not wrong. The sentence cited `Prefs.java:578` to argue that *both sides write the heading
line*, on the grounds that the loader being commented out leaves `dontSaveHeaders` false.
That is true of a **fresh process** and it is precisely why the leak is permanent: a bit
that is never loaded from the file is a bit nothing can restore once a row has set it. The
citation was right about the line and backwards about what it implied, which is a sharper
failure than an absent citation would have been — `tests/test_command_registry.py`'s
file-membership set had welcomed `Prefs.java` for exactly that sentence and now records the
departure.

## 8. What the reference is

26 cases over 8 specimens. A case is a specimen, a selection, a value for `IJ.macroRunning`
and an options string; what it records is the file on disk in five columns that tile it
(length, md5, line count, first line, last line), plus the Log, the selection left behind, the
progress sequence, and the corner's `getPixelValue` that seeds the dialog's field.

### 8a. The specimens

| name | what it is for |
| --- | --- |
| `g8` | 8-bit, one pixel in eleven equal to the corner — the plain case, and the selection door's subject |
| `g16` | 16-bit over a range no byte holds |
| `f32` | 32-bit whose corner needs more than the four decimals the dialog shows — §6a |
| `f32nan` | a NaN corner and a second NaN inside, so `nanBackground` and `:60`'s cast are both live |
| `rgb` | RGB with a black corner — the five-column line format |
| `rgbdup` | two different colours with one brightness — §3a, and the only specimen that can see it |
| `stk` | three slices, for the `z` column, the per-slice Log and §4's overshoot |
| `tall` | twenty-five rows, so `:130` fires more than once — §4, and the only specimen that grades the direction |

### 8b. The specimens are mirrored, not shared

`tools/xy_coordinates_reference.js` spells each recipe in JavaScript and builds its own
`ImageProcessor`s; `tools/xy_coordinates_survey.py` spells the same arithmetic in Python and
builds its own arrays. `env.pixels.<name>` is a digest of each specimen's own values and
`--compare` diffs all eight before it grades a single cell. #429's rule: a pixel landing one
row down would otherwise read as a disagreement about the writer.

### 8c. Nothing is gated

Every cell is an agreement and none is excused, which is `line_graph_survey`'s position and
not `avi_writer_survey`'s. This row's only absence is the chooser, and both writers return
everything below it. The three excused cells in the landing are in the **env** table and are
a calibration of `Float.toString` rather than of this row — §6.

## 9. The oracle runs beside anything, and the guard is a join rather than a hope

`tools/xy_coordinates_reference.js` is in `fiji_locks`' *neither* bucket, the 57th. What it
cannot do is what every other entry in that bucket does: `java.awt.headless` is
**unavailable**, because `GenericDialog extends java.awt.Dialog` and `java.awt.Window.init`
opens with `GraphicsEnvironment.checkHeadless()` — setting it throws out of `:57` and the row
is never measured at all. #429 wore that belt under its braces and this subject forbids it.

What replaces a guard that cannot be set is a bound on being wrong. Each case runs on its own
`Run$_…` thread and the driver `join`s it with a twenty-second timeout; a thread still alive
when that expires is a thread sitting in a modal `setVisible(true)`, so the driver records
`TIMEOUT`, flushes what it has and calls `Runtime.halt(1)`, which takes the window with it.
The thread also refuses to start the row unless `Macro.getOptions()` is non-null **and**
contains `path=` — the reading `SaveDialog.java:57-79` turns on, stated as a precondition
rather than assumed.

**And the census cell it writes is not the obvious one.** `java.awt.Window.getWindows()`
counts **17** here, one per full-image case, because a `GenericDialog` is a `Window` and a
disposed one stays in that list until it is collected. So the raw count says how many dialogs
the run built and nothing about the screen. `env.windows.open` is `isShowing()` over the same
list and is **0**; `env.windows.constructed` carries the 17 beside it. A guard that had
counted the wrong one would have been red on a run where nothing was shown.

## 10. What is deliberately not here

* **`ij.io.SaveDialog`.** §7's ruling — the row refuses at the door and the mechanism queue
  owns it. This ticket does not build a chooser.
* **`ij.gui.MultiLineLabel`.** Named in the refusal sentence without the prefix
  `MECHANISM_NAMES` keys on, and in `Edit ▸ Options ▸ Compiler...`'s ruling with it. #356
  owns it.
* **A calibrated specimen.** `:126`'s `(int)` cast and `:115`'s `cTable` arm are both
  transcribed and neither is exercised by a pixel here, because the row's own dialog cannot
  set a calibration. The mutation pass reaches the cast through `:60` instead and moves eight
  cells; the pixel-loop arm stays a transcription from JLS §5.1.3 and says so.
* **`ij1/convolver.py:908-916`.** §6's residue: a known-narrow `Float.toString` this ticket
  measured and did not change, because its module is not in this reference.
* **`docs/wayfinder/command-effects.tsv:366`'s two cells.** Both are `OK` with
  `files=o.tif:2800:44123408` and `o.tif:3328:0f014fd6` — ij1 wrote a file on both specimens,
  through the selection door, driven by the harness's own `path=`. PyFiji's click refuses, so
  neither is reproduced. That is the price of §7's ruling and it is the same trade #410 made:
  the cells were out of a click's reach either way, and this way 260 cells of both writers
  are not.
