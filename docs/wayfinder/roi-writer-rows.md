# `ij.plugin.filter.RoiWriter` — one row, one chooser, and a save that renames what it saved

[#430](https://github.com/aseeber/PyFiji/issues/430). `File ▸ Save As ▸ Selection...`
(`IJ_Props.txt`'s `save14`), measured by ij1 under `jjs -cp ij-1.54p.jar` with no Fiji
running, no window shown and no preference file read.

    .venv/Scripts/python.exe tools/roi_writer_survey.py --write-synth
    .venv/Scripts/python.exe tools/roi_writer_survey.py --measure
    .venv/Scripts/python.exe tools/roi_writer_survey.py --compare

**24 cases, each saved twice, 308 graded cells over 22 of them, 28 gated over two, and every
ungated cell agrees** — plus **19 selections** mirrored in two groups, geometry and the
thirteen non-outline fields `RoiEncoder` reads, and **5 basenames** put through a real
`ij.io.SaveDialog` to check the one thing the port assumes about the chooser it refuses at.
The reference is `docs/wayfinder/roi-writer-reference.tsv`; the witness cells `--measure`
refuses on and the three env groups are `docs/wayfinder/roi-writer-env.tsv`. The port is
`src/pyfiji/ij1/roi_writer.py` and the tests are `tests/test_roi_writer.py`.

## 1. The row's answer

`NeedsMechanism` on **`ij.io.SaveDialog`**, which now holds **seventeen labels, fourteen of
them `File ▸ Save As`** — `ij.plugin.filter.Writer`'s eleven
([#449](https://github.com/aseeber/PyFiji/issues/449)), `AVI_Writer`'s one
([#410](https://github.com/aseeber/PyFiji/issues/410)), `XYWriter`'s one
([#450](https://github.com/aseeber/PyFiji/issues/450)) and this one, plus `XYCoordinates`' in
`Analyze ▸ Tools` ([#408](https://github.com/aseeber/PyFiji/issues/408)), `File ▸ Save` and
`Plugins ▸ Install...`. Both figures are read off `command_survey.live_refusals()` by
`tests/test_roi_writer.py`; the ordinals in `tests/test_command_registry.py`'s queue comments
count two different things and are not a series this arrival extends.

`saveRoi` is eighteen lines and the chooser is its **fourth** statement:

    Roi roi = imp.getRoi();                                                 :36
    if (roi==null) throw new IllegalArgumentException("ROI required");      :37-38
    String name = roi.getName();                                            :39
    if (name==null) name = imp.getTitle();                                  :40-41
    SaveDialog sd = new SaveDialog("Save Selection...", name, ".roi");      :42

Everything below it is `write_roi`, and **the class under that writer was already here**:
`ij1/roi_encoder.py` is [#123](https://github.com/aseeber/PyFiji/issues/123) and 35 of its
blobs have been graded byte for byte since. So this row's gap was one statement and one
missing *door* — `RoiEncoder`'s only transcribed entry was `saveAsByteArray` (`:65-78`), which
`file_saver` uses to put a blob inside a TIFF tag, and `:47-48` wants a file. `roi_encoder.write`
is `:54-62` and is what this landing added to that module.

**`:37-38` cannot be reached from the menu**, and that is `setup`'s doing: `:21` returns
`DOES_ALL+ROI_REQUIRED+NO_CHANGES`, so `PlugInFilterRunner` answers a selectionless image with
*This command requires a selection* and `run` is never called. The throw is reachable only by
a caller holding the `ImagePlus`, which is the reference's `noroi` case — the one row in the
table ij1 answers by raising.

## 2. The row has no fixed point until the third click

`:49-51` is what the sibling row one props line below has nothing like:

    RoiEncoder re = new RoiEncoder(dir+name);                               :47
    re.write(roi);                                                          :48
    if (name.endsWith(".roi"))                                              :49
        name = name.substring(0, name.length()-4);                          :50
    roi.setName(name);                                                      :51

`RoiEncoder.java:89` is `roiName = roi.getName()`, read at the top of the write. On an unnamed
selection that is `null`, so the blob gets `roiNameSize = 0` and no name tail — and *then* the
selection is named after the file. Save the **same untouched selection to the same path** a
second time and `:89` finds a name, writes it, and the two files disagree:

| case | first save | second save |
| --- | --- | --- |
| `rect` | 128 bytes, no name | 136 bytes, name `rect` |
| `poly` | 140 bytes, no name | 148 bytes, name `poly` |
| `props` | 150 bytes, no name | 160 bytes, name `props` |

Twenty-two of the twenty-three cases that write a file do this. The eight bytes are four
UTF-16 code units plus the two header2 fields that point at them, and the third save agrees
with the second.

**The sharpest case is `named`.** Its selection is already called `spot`. The first file says
`spot` — read back through `roi_decoder`'s own offsets by `tests/test_roi_writer.py` — and the
selection is called `named` afterwards, because that is the filename. Nothing asks. There is
no prompt between `:48` and `:51` and nothing in the class reads the old name again, so **a
name the user gave a selection is replaced by the name of the file it went into, and the file
that records the old one is the one that was just written.**

`:49` is a suffix test and not a filename rule — `endsWith`, so case-sensitive, and
`length()-4`, so positional. Four cases hold the selection at `rect` and vary only the
basename, with `rect` itself as their baseline:

| case | basename | the selection is named |
| --- | --- | --- |
| `rect` | `rect.roi` | `rect` |
| `txtext` | `rect.txt` | `rect.txt` — extension and all |
| `upper` | `rect.ROI` | `rect.ROI` — `endsWith` is not `equalsIgnoreCase` |
| `bare` | `.roi` | the **empty string** |
| `noext` | `selection` | `selection` |

`bare` is the one case in the table whose two saves are byte for byte identical, and the
reason is worth stating: `RoiEncoder.java:90-91` computes `roiNameSize = roiName.length()*2`,
which is 0 for `""` exactly as for `null`. So the row is idempotent on it — while the
selection has still changed, from a name of `null` to a name of `""`, which `:39-40` can tell
apart and the format cannot. It is the only row where `:51`'s effect exists entirely outside
the file.

Under a macro none of this is reached through the chooser's own defaulting:
`SaveDialog.java:28-29` returns before `:31`'s `setExtension`, so `sd.getFileName()` is
`Opener.getName(path)` — the basename, spelled however the caller spelled it.
`env.sdname.<fname>` is five basenames through a real `SaveDialog` saying so, which is the one
group in this reference that measures the mechanism the row refuses at rather than the row.

## 3. Saving a selection past 60000 changes the selection

`RoiEncoder.java:82-83`:

    if (r.width>60000||r.height>60000||r.x>60000||r.y>60000)
        roi.enableSubPixelResolution();

`enableSubPixelResolution` (`Roi.java:2638-2641`) rewrites `bounds` and sets `subPixel` **on
the object it was called on**. So the write mutates its argument, and `huge` — `new
Roi(70000,1,10,10)` — is the one case in the reference where `roi0` and `roi1` differ:

    roi0   Rectangle;70000,1,10,10;false
    roi1   Rectangle;70000,1,10,10;true

The header's box is written anyway and wraps, because `putShort` masks to sixteen bits: `left`
is `70000 & 0xFFFF`, which is **4464**. The four float32s at 18..33 hold `70000.0, 1.0, 10.0,
10.0` and exist only *because* the promotion fired. **The only correct record of where this
selection was is a field the overflow created.**

`ij1/roi_encoder.py` promoted into two locals until this ticket. The bytes were right either
way; what was wrong was everything after the write. Its own 35-blob reference could not see it
— a table of blobs has no cell for *what the selection is afterwards* — and the module comment
called the arm *"unreachable from a decoded Roi"*, which is true and is not the same as
unreachable: `roi_decoder` builds nothing this large, and `File ▸ Save As ▸ Selection...` hands
the encoder whatever a user drew. The mutant *the overflow promotion is a local and not the
selection* moves **2** cells, both of them `huge`'s, and not one byte.

## 4. An area selection cannot carry both colours and a line can

`Roi.setFillColor` (`Roi.java:1984-1988`) is two assignments:

    fillColor = color;
    if (fillColor!=null && (isArea()&&!(this instanceof TextRoi)))
        strokeColor = null;

`fill` and `linefill` are the **same two setters in the same order** — `setStrokeColor` red,
then `setFillColor` blue — on a rectangle and on a line, and they do not leave the same object
behind:

| case | `STROKE_COLOR` (40..43) | `FILL_COLOR` (44..47) |
| --- | --- | --- |
| `fill` | `00000000` | `ff0000ff` |
| `linefill` | `ffff0000` | `ff0000ff` |

`RoiEncoder.java:296-301` writes the two as independent `putInt`s, so the pair is the
measurement that says **those two writes can never both fire for a rectangle** — a fact about
the format that is nowhere in the format. PyFiji's `Roi` is a dataclass and a plain
`roi.fill_color = …` could build the blob ij1 cannot; `Roi.set_fill_color` is the
transcription this row needed, and the mutant that drops its second assignment moves 5 cells,
four of them `fill`'s bytes and one of them the mirror cell that says what went wrong.
`linefill` moves nothing under it, which is what makes the two cases each other's control.

## 5. What is gated, and both gates are #123's rather than this row's

`point` and `polyf` — 28 cells over two rows. Neither refusal was written for this ticket:

* a `PointRoi`'s point type, size and per-point counters (`RoiEncoder.java:229-237`,
  `:447-453`);
* a sub-pixel polygon's second, float copy of every vertex (`:130-144`).

`roi_decoder` reads past all of them, and a writer cannot round-trip what the reader
discarded. ij1 wrote both files — 144 bytes and 164 — and the reference has every byte, so
each cell is a measurement waiting on a mechanism rather than an agreement nobody took.

## 6. What this reference cannot grade, and says so

`:39-41` — `roi.getName()` falling back to `imp.getTitle()` — feeds `SaveDialog`'s
`defaultName` and nothing else, and the macro arm discards `defaultName` before it is used. So
**no case here grades those two statements**, and no column implies otherwise: they are
transcribed as `roi_writer.default_name` and checked against ij1's source and by direct call.

They are not idle. `:51` is what makes the *second* click different from the first on this
line too: after one save a selection has a name, so the chooser it is offered next defaults to
the file it went into and not to the image it came from. That is a claim about a mechanism
PyFiji does not have, stated here rather than asserted anywhere.

One more thing is recorded and not graded. `Roi.setGroup(n>0)` calls
`setStrokeColor(getGroupColor(n))`, which opens `IJ.getDir("luts")+"Glasbey.lut"` and falls
back to `Roi.getColor()` when it is not there (`Roi.java:1891-1892`, `:1901-1918`) — so
**`setGroup` reaches the filesystem**, and under `jjs` with `user.dir` at the repo it never
finds the LUT. `env.groupcolor` is `env.roicolor` in this table, which is the fallback said out
loud, and the `group` specimen overwrites the colour with an explicit green so the byte that
case is about — the group at the end of header2 — is graded against a value no install decides.

## 7. Six mutants, and all six move

| mutant | cells | where |
| --- | --- | --- |
| the rename runs before the write | 60 | 20 rows × the **first** blob's three cells |
| the rename is dropped entirely | 102 | 20 rows × 5, plus `bare`'s 2 |
| the extension is stripped unconditionally | 15 | `txtext`, `upper`, `noext` |
| the extension is never stripped | 90 | the 18 `.roi`-named rows |
| the overflow promotion is a local | 2 | `huge`'s `roi1` and `roi2`, no byte |
| `setFillColor` keeps the stroke colour | 5 | `fill`'s four bytes and one mirror cell |

Three of the six are worth reading past the number.

**The first moves nothing but the first file.** Hoisting `:51` above `:48` leaves the row
ending in the same place, with the same name and the same selection, and changes only what is
on disk after one click. `bare` does not move under it, for §2's reason.

**The third and fourth partition the table exactly.** `:49` is the test and `:50` is the
arithmetic; dropping the test moves the three basenames that do not end in `.roi`, and
dropping the strip moves the eighteen that do. 3 + 18 is the twenty-one rows the whole-statement
deletion moves, with nothing counted twice. `bare` is blind to the third mutant — an
unconditional strip of `.roi` is the same answer the conditional one gives — so the case built
to make `:50` degenerate is also the one that cannot see `:49`.

**The second's smallest number is its most interesting.** Deleting `:49-51` moves five cells on
twenty rows and **two** on `bare`: its names go from `<empty>` to `<null>` and its blobs do not
move at all. That is a row where the rename is observable only in the selection, because the
name it sets is one the format has no way to write down.
