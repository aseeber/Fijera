# `Analyze ▸ Tools ▸ Grid...` stopped at a selection class one statement above its own dialog, and the arm that never reached it is the arm that deletes

> **§1 to §10 are [#367](https://github.com/aseeber/PyFiji/issues/367) and are written in the
> present tense of a row that refuses. [#548](https://github.com/aseeber/PyFiji/issues/548)
> built `ij.gui.ShapeRoi` and the row runs; §11 is that landing and is where every figure
> above is re-read.** The earlier sections are kept as they were rather than rewritten,
> because what they record is a *measurement taken at a refusal* and §11.1 is about what that
> measurement turned out to be worth.

[#367](https://github.com/aseeber/PyFiji/issues/367). One row, `Grid...`
(`IJ_Props.txt:366`, `tools09`), backed by `ij.plugin.Grid` — 288 lines, eleven methods, two
statics. The module is `src/pyfiji/ij1/grid.py`; the evidence is
`docs/wayfinder/grid-reference.tsv`, built by `tools/grid_reference.js` under `jjs` with no
Fiji running and diffed by `tools/grid_survey.py --compare`; the tests are
`tests/test_grid.py`. **No Fiji was launched and nothing took the desktop.**

The row is a **`NeedsMechanism`** refusal on `ij.gui.ShapeRoi`. `drawGrid:127` is
`Roi roi = new ShapeRoi(shape)`, and `showDialog:182` reaches it — through the listener —
*one statement above* `:183`'s `gd.showDialog()`. So ij1 has already put a grid on the user's
overlay before the window the user would cancel it from exists, and on one entry state it has
already destroyed what was there.

| | before | after |
| --- | --- | --- |
| rows of this ticket that are answered | 0 of 1 | **1 of 1** — 0 run, 1 `NeedsMechanism` |
| new mechanism names | — | **1** — `ij.gui.ShapeRoi` |
| purpose-built references taken | — | **1** — 5,097 cells over 210 drives |
| cells compared / agreeing / gated | — | **4,227 / 4,227 / 870** |
| backlog rows | 182 | **182** — the row is discharged *in place* |
| `port_barrier` pins | 239 / 285 / 96 | **240 / 286 / 97** |
| `join_keys` sites / groups / files / accumulators | 129 / 104 / 65 / 27 | **130 / 105 / 66 / 29** |
| `fiji_locks` **neither** | 63 | **64** |

---

## 1. The refusal is above the dialog, and `CircularRoiMaker` is the near miss

`showDialog` builds six widgets and then, at `:182`, calls its own listener with a null
event:

    gd.addDialogListener(this);                     // :176
    if (!isMacro) { … centerCheckbox = …; }         // :177-181
    dialogItemChanged(gd, null);                    // :182
    gd.showDialog();                                // :183

`dialogItemChanged` ends in `drawGrid()` (`:241`), which dispatches to a path builder, which
ends in `drawGrid(shape)` — and `:127` is `new ShapeRoi(shape)`. PyFiji has no
`ij.gui.ShapeRoi`; ADR 0007 §6 declined `ij.gui.Overlay` and kept a list of `Roi`, and it did
not decide this. A `ShapeRoi` is a selection with a `java.awt.Shape` inside it, and
`ij1/roi.py` carries its `COMPOSITE` type as a number with nothing behind it.

`ij.plugin.CircularRoiMaker` one submenu over is the same shape and one word different.
`showDialog:36` is an unguarded `drawRoi()` two statements before `:38`'s refusal, so that row
also changes the image before PyFiji can stop — but what it changes is the **selection**, and
`:41-46` puts it back on every arm. This one changes the **overlay**, and `:184-192` puts it
back on one arm of two. §3 is that arm.

### 1a. Where the module's raise sits, and what the census can see of it

`tools/port_barrier.py`'s three pins each move by one, which is the signature four earlier
landings posted for a new module whose row refuses. The reading is not in the totals: the
class's ten transcribed methods split **six `refuses` to four `built`** —

    refuses   run, drawGrid, showDialog, dialogItemChanged
    built     drawLines, drawHorizontalLines, drawCrosses, drawCircles,
              getSettings, saveSettings

— because the raise is eleven methods into the file rather than at its door. The four path
builders return a `Path` and call nothing that raises; the two preference halves are
downstream of nothing. A module is not one verdict.

**The four builders keep ij1's names on purpose.** `claim_audit.transcribes` maps an ij1
method to a `def` by its snake spelling (`claim_audit.py:595`), so a builder called
`lines_path` would have read as a `Grid.drawLines` this port has not built. They were called
that for about an hour and `port_barrier --method Grid.drawLines` answered **absent**; it now
answers **built**.

---

## 2. The reference reproduces what a running Fiji recorded, from a JVM that drew nothing

`docs/wayfinder/command-effects.tsv:374` is this row driven by a real Fiji on ADR 0014's two
specimens, recorded long before this ticket:

| specimen | precondition | after |
| --- | --- | --- |
| a — 64×64×17, 8-bit | `ovl=1:4,4,8,8` | `img.ovl=2;0:4,4,8,8;9:0,0,64,64` |
| b — 96×64×16, 16-bit | `ovl=1:4,4,8,8` | `img.ovl=2;0:4,4,8,8;9:0,0,96,64` |

The `run` group's precondition is that same single ROI and its answer is that same pair, with
the names the running-Fiji spelling does not carry:

    2;0:4,4,8,8:-;9:0,0,64,64:|GRID|
    2;0:4,4,8,8:-;9:0,0,96,64:|GRID|

Type `9` is `Roi.COMPOSITE`, which is what a `ShapeRoi` is and therefore what the refusal is
about. Every number that produced the box is compared: `tileWidth` 7.111…, `xstart` and
`ystart` 4, `linesV` and `linesH` 9, **81 nodes**, and the 36-segment path whose digest PyFiji
reproduces exactly. What is not compared is the object.

---

## 3. `drawGrid`'s null arm chooses between surgery and demolition on a count of everybody's ROIs

**This is the finding.** `:116-125`:

    if (shape==null) {
        Overlay overlay = imp.getOverlay();
        if (overlay!=null) {
            if (overlay.size()>1) {
                overlay.remove(GRID);
                imp.draw();
            } else
                imp.setOverlay(null);
        }
    }

The method is asked to remove *the grid*. Its two arms are `remove(GRID)`, which names what it
removes, and `setOverlay(null)`, which does not — and what chooses between them is
`overlay.size()>1`, a count of every ROI on the image. So an overlay holding exactly one ROI
is nulled whether or not that ROI is a grid.

The `overlay` group drives four entry states through both doors — `drawGrid(null)` alone and a
whole `grid=None` click — on both specimens:

| entry | after | `overlay.null` | `cancel.restorable` |
| --- | --- | --- | --- |
| `empty` — no overlay | null | true | false |
| `one` — one ROI of the user's own | **null** | **true** | **false** |
| `two` — two of the user's own | both kept | false | true |
| `grid` — one ROI, and it is the grid | null | true | false |

**The answer is not monotonic in the number of ROIs.** One of the user's own is destroyed and
two of the user's own survive — and the destroyed case is exactly the precondition §2's
instrument recorded this row against.

### 3a. And Cancel is guarded on the overlay the same statement nulled

`showDialog:184-192`:

    if (gd.wasCanceled()) {
        Overlay overlay = imp.getOverlay();
        if (overlay!=null && gridOnEntry!=null) {
            overlay.remove(GRID); overlay.add(gridOnEntry); imp.draw();
        } else
            drawGrid(null);
        return false;
    }

`cancel.restorable` above is that conjunction, measured after the arm that ran. It is **false**
for the one-ROI entry: `:124` has made the first conjunct false, so the `else` runs
`drawGrid(null)` again, finds a null overlay and does nothing. The row's own undo path is
unreachable exactly where it is needed.

The arm cannot be driven as a *statement* — `gd.wasCanceled()` is false under macro options and
true only behind a shown dialog, which is the `desktop` lock — so what the reference measures
is the precondition the cancel reads. That is what decides the branch, and it is the reading
available without a screen.

### 3b. PyFiji's refusal is smaller than ij1's, and that is the second time in this pair

`grid=None` is **the one path of this row PyFiji can execute end to end**: the null arm builds
no `ShapeRoi` and `draw_grid_shape(None)` returns. A PyFiji click on `Grid...` never gets
there — `MENU_GAPS` answers the label before `Executer` builds the class — so the row that
can destroy an overlay in ij1 destroys nothing here. `ij1/circular_roi_maker.py`'s module
docstring is the first instance of this asymmetry and this is the second, one submenu over.

---

## 4. Six names, five constants, and two of the constants are the same number

`:17-18`:

    private final static int LINES=0, HLINES=1, CROSSES=2, POINTS=3, CIRCLES=4, NONE=4;
    private static String[] types = {"Lines","Horizontal Lines","Crosses","Points","Circles","None"};

Six names, five constants, and `types[NONE]` is `"Circles"`. The `statics` group measures all
of it: `types.length` 6, `CIRCLES` 4, `NONE` 4, `types[CIRCLES]` and `types[NONE]` both
`Circles`.

**Nothing indexes by `NONE`**, so the collision changes no answer. `drawGrid:247-258`
dispatches on five `types[...]` *strings* and lets `"None"` fall to the `else`; a dispatch on
the index would have had to choose between the two names for `4` and would have got one of
them wrong. A table that carried only what the row observes could not say a constant is dead
rather than broken, which is why the `statics` group carries the class's whole declared state
and not only the fields the drives move.

**The `else` is also every string that is not a type at all.** A macro with `grid=Squares`
deletes the grid rather than refusing.

---

## 5. Two readings of the same click, because the macro arm runs the listener twice

`GenericDialog.showDialog:1509-1512` disposes without showing under macro options and
`dispose:1948` calls `finalizeRecording`, which calls the first registered listener once with a
null event. So a scripted click runs `dialogItemChanged` **twice**, and the reference has two
doors for it:

* **`once`** — `dialogItemChanged(gd, null)` invoked exactly once, which is where PyFiji stops.
* **`run`** — `run("")`, the whole row, which is the state a completed macro click leaves.

For fifteen of the seventeen cases the second call writes the numbers the first one did. For
`random` and `both` it does not, because `:231-232` draws two more doubles:

    xstart, ystart   first pair   second pair
    specimen a       5, 5         4, 4

`grid_survey.SECOND_CALL_FIELDS` gates ten cells per affected drive on the `run` group for
that reason, and the `once` group is the ungated reading of the same arithmetic. Four of those
ten — `linesV`, `linesH`, `path.n`, `path.ops` — happen to **agree**, because the two offsets
differ by a pixel and the tile count does not; they are gated anyway, because a cell that
agrees by arithmetic accident is not a cell the port was asked about.

### 5a. The random arm is graded rather than excluded, and the seed is how

`:19` is `private Random random = new Random(System.currentTimeMillis())`, so two `Random
offset` clicks on one image give two different grids and nothing could diff them. Every drive
reseeds that field with **367** through reflection, and the `random` group states the stream
itself — the first four doubles and the two `(int)(nextDouble()*tile)` the row makes of the
first pair — so the seeding is a measurement rather than a premise. `ij1/java_random.py` is
`java.util.Random` bit for bit and answers all four.

---

## 6. The node count is a count of path elements, not of nodes on the image

`:237-238` and `:137`:

    linesV = (int)((width-xstart)/tileWidth)+1;
    linesH = (int)((height-ystart)/tileHeight)+1;
    IJ.showStatus(linesV*linesH+" nodes");

When `width-xstart` is an exact multiple of `tileWidth`, the `+1` puts a whole column at
`x == width` — one pixel outside the image. **`Center grid on image` is what makes it exact**,
because `:228` is `xstart = (int)Math.round((width%tileWidth)/2.0)` and a tile that divides the
width gives a remainder of zero:

| case | tile | `xstart` | `linesV` | nodes | path box |
| --- | --- | --- | --- | --- | --- |
| `area64` — `area=64` | 8.0 | 4 | 8 | **64** | `0,0,64,64` |
| `carea64` — the same, centred | 8.0 | **0** | **9** | **81** | `0,0,64,64` |
| `ccross` — the same, `Crosses` | 8.0 | 0 | 9 | 81 | **`-3,-3,70,70`** |

On a 64-pixel square, `carea64` reports 81 nodes where 64 are on the image, and `ccross` makes
it visible: the three-pixel arms of the off-image row and column put the path's box outside
the image on all four sides.

**The second reading needs no off-image column at all.** `drawHorizontalLines` uses `linesH`
and never `linesV`, and `:237` computes `linesV` whatever the type is — so the node count for a
`Horizontal Lines` grid is a product one of whose factors was never drawn. 81 nodes, 18 path
segments where `Lines` has 36.

---

## 7. Two floors, one `else if`, and a default the row cannot always take

`:211-215`:

    double minArea = (width*height)/50000.0;
    if (type.equals(types[CROSSES]) && minArea<50.0) minArea = 50.0;
    else if (minArea<16) minArea = 16.0;

The `else` makes the two exclusive, so the floor is 50 for crosses and 16 for everything else.
The measured pair is one word of the options string apart, on the same image at the same area:

| case | type | area | tile | nodes |
| --- | --- | --- | --- | --- |
| `lsmall` | Lines | 20.0 | 4.472 | **196** |
| `xsmall` | Crosses | 20.0 | **0.0** | **0** |

The gate at `:216` returns `true` after refusing, so the dialog stays open and `tileWidth` and
the four counts keep whatever they last held — zero, on the first call of a fresh instance.

**And the row's own default is unreachable on a small image.** `:168` is
`(width*pixelWidth*height*pixelHeight)/81.0`, so a 12×12 image asks for 1.78 square units per
point and gets nothing at all: the 9×9 default is refused on any image of fewer than 1,296
pixels.

---

## 8. What is measured, what is gated, and why

`docs/wayfinder/grid-reference.tsv` is **5,097 cells over 210 drives** in seven groups —
`statics`, `dialog`, `once`, `run`, `overlay`, `settings`, `random`. `--compare` reports
**4,227 compared, 4,227 agreeing, 0 disagreeing, 870 gated**.

Every gate is `:127` or below it, except one:

| gated field(s) | statement | cells |
| --- | --- | --: |
| `roi.type`, `roi.float` | `:127`, `new ShapeRoi(shape)` — the refusal itself | 270 |
| `roi.stroke` | `:128`, `setStrokeColor` | 135 |
| `roi.strokeWidth` | `:129-136`, the bold arm | 135 |
| `roi.name` | `:143`, `overlay.add(roi, GRID)` | 135 |
| `overlay` | `:138-144`, the add half of the bookkeeping | 135 |
| ten fields on two states | `:231-232` through `dispose` — §5 | 60 |

**`path.*` and `roi.box` are on the compared side of that line**, and it is worth saying why:
the path is ij1's data and `ij1/grid.py`'s `Path` builds it; the box is
`ShapeRoi.java:92`'s `super(s.getBounds())`, which is `java.awt.geom.Path2D`'s rule rather than
ij1's. The two are joined — what `getShape()` hands back is the path shifted by exactly that
origin (`ShapeRoi.java:93-95`) — so a comparison that could not compute the box could not
compare a single coordinate either.

### 8a. Three things the reference could not take

* **the cancel arm as a statement.** §3a; the precondition stands in for it.
* **`IJ.showStatus`' string.** `IJ.java:462-464` hands it to the `ij.ImageJ` instance and keeps
  no copy, and there is no instance without a main window. The `nodes` cell is `linesV*linesH`
  and the concatenation is graded against the Java source text.
* **the two `Checkbox` handles.** `:177-181` runs only when `!isMacro`, so no driven row
  reaches `getCheckboxes()` and `:209`'s `centerCheckbox.setState(false)` is skipped by ij1's
  own null rather than by PyFiji's shortfall.

### 8b. And one thing the oracle had to ask differently

`Grid.saveSettings` is `Prefs.set("grid.options", …)`, and driving it is one of the seven
groups. Every other `.js` reference in this tree reads `prefs.loaded` off the preference table
at **exit**, which is #89's check — *did this JVM load the team's `IJ_Prefs.txt`*. Here that
reading would have fired on the oracle's own write.

So this one reads `prefs.keysBefore`, which is the question that check was always asking, and
adds `prefs.foreign` as the second half: each case removes the key it wrote in its own
`finally`, and `--measure` refuses a run that left one. Two post-conditions rather than three,
and they are not weaker — they are the same question asked of the moment it can still be
answered. Recorded in `docs/wayfinder/fiji-locks.md` §3 and in `join_keys.KEYED`.

---

## 9. The preference, both ends, and the one setting that does not survive a JVM

`getSettings` reads three of the dialog's four settings out of `.grid.options` and takes the
fourth from `Grid.saveAreaPerPoint`, a `private static double` that starts at `0.0` and never
reaches a file. `showDialog:167`'s `areaPerPoint==0.0` is the test that notices.

**Both ends are behind `!isMacro`** (`:150-151` and `:44-45`), so a scripted click can neither
read the stored settings nor write them back — measured as a `saveAreaPerPoint` that did not
move across the whole `run` group.

**`"None"` is rewritten to `"Lines"` on the way in** (`:267-268`), so a session that ended on
*None* opens the next dialog on *Lines*. That is the one setting this row declines to restore,
and the reason is §1: restoring it would delete the overlay at `:182`, before the dialog
appeared.

**The `"-"` placeholder is load-bearing.** `saveSettings:282-283` writes a dash when no flag is
set, and `Tools.split` is a `StringTokenizer` that drops empty tokens — so without it the
preference would end in `","`, split to **two** fields and fail `:265`'s `length>=3` guard,
losing the colour and the type as well as the flags. Measured at both ends, and the `short`
case is what the failure looks like.

`prefs.GRID_OPTIONS` is the registry entry. Its `parse` is `parse_string` and its timing is
`CALL_SITE`, because `getSettings` is called from `showDialog:151` on every click that is not
scripted — the `.zproject.method` timing rather than `.gel.options`' static-initialiser one.

---

## 10. What this ticket corrected next door, and what is still owed

**`ij1/duplicator.py`'s `Tools.split` citation was another method's line range.** It said
`Tools.java:96-108`, which in the pinned 1.54p tree is the tail of `getMinMax(float[])`; the
two-argument `split` is at `:250-263`. `ij1/overlay.py`'s `duplicate` carried the same shape
until #447 — a docstring citing its neighbour's lines — and this is the second instance.
`ij1/grid.py` is the second caller of that function and is how it was found.

**Three of `Overlay`'s name-keyed methods came off `ij1/overlay.py`'s *what is not here*
list**: `getIndex(String)`, `remove(String)` and `add(Roi,String)`. They are `Overlay`'s
methods and live under the class that owns the name, and the pair `get_index`/`remove_named`
is deliberately **not symmetric** — find one, remove all — which is what `drawGrid:140` relies
on when a macro click calls the listener twice.

**Still owed: the mechanism.** `ij.gui.ShapeRoi` is the 38th name in
`command_survey.MECHANISM_NAMES` and carries this one label. Landing it turns this row green,
which is not true of four other entries in that table — and the reference is what makes that
checkable rather than hopeful: 4,227 cells agree today, and every one of the 870 gated is
`:127` or below.

`ij1/duplicator.py:706` is the class's other reader in this tree, on an **arm** of a built row
rather than on a row of its own, under `UnclippableRoi` and naming `ShapeRoi.and` rather than
the class. That is why it is not a second label on this mechanism, and why
`mechanism_reach.SITES` carries the constructor both of them reach rather than the one door
this row uses.

---

## 11. The mechanism, paid — [#548](https://github.com/aseeber/PyFiji/issues/548)

**The row runs.** `ij1/shape_roi.py` is `ij.gui.ShapeRoi`'s constructor and its accessor,
`Grid.drawGrid:126-144` is nine statements rather than one `_refuse()`, and `Grid...` is in
`MENU_ROWS`. The prediction §10 wrote onto the entry is discharged exactly: one label was on
the name, the label runs, and the name retires from `MECHANISM_NAMES` (32 → 31) and from
`mechanism_reach.SITES` on the same commit.

| | before | after |
| --- | --- | --- |
| this row | `NeedsMechanism` | **`runs`** |
| reference cells compared / agreeing / gated | 4,227 / 4,227 / 870 | **5,037 / 5,037 / 60** |
| `MECHANISM_NAMES`, the mechanism queue | 32, 69 labels | **31, 68 labels** |
| `port_barrier` pins | 271 / 305 / 91 | **272 / 303 / 89** |
| `port_barrier` barrier census | 767 / 803 / 5 | **768 / 802 / 5** — one method, `Rotator.drawGridLines` |
| `silent_arms.ROW_EXPOSURE` | 179 | **179** |
| `BACKLOG_ROWS` / `BACKLOG_GROUPS` / `TICKETS` | 110 / 39 / 41 | **109 / 39 / 40** |
| `mechanism-reach.tsv` (`git diff --numstat`) | — | **23 in, 29 out** |

### 11.1 Eight hundred and ten cells moved and not one was re-measured

`docs/wayfinder/grid-reference.tsv` is byte-for-byte the table #367 took under `jjs`. It has
carried ij1's answer for `roi.type`, `roi.float`, `roi.name`, `roi.stroke`, `roi.strokeWidth`
and `overlay` on every drive since the day it was written, and nothing had ever asked PyFiji
for them. `grid_survey.GATED` lost those six entries and `--compare` answered **5,037
compared, 5,037 agree, 0 disagree**.

That is what a reference taken *at* a refusal is worth: the gate list was the shape of the
absence, so paying the absence is a deletion from a dict and the diff is the test. The one
gate left — `SECOND_CALL`, ten fields on two states — was never about the refusal, and §5 is
still its account: the `once` door runs `dialogItemChanged` once and the `run` door runs it
twice.

**The instrument needed a new cut to keep those two doors apart.** `_drive_prologue` used to
stop between the calls for free, by catching the raise at `:127`. It now replaces
`GenericDialog.show_dialog` with a raiser for the duration of one drive and puts it back —
deleting `Grid.showDialog:183` rather than working around it — and `tests/test_grid.py`
asserts the restoration, because a `show_dialog` left monkeypatched would make every later
test in the process read a dialog that cannot show.

### 11.2 The `GeneralPath` went home, and the absence is what had lodged it in a plugin

`Path` was `ij1/grid.py`'s from #367 to #548, and that module said why in as many words: the
path is ij1's **data** and `ShapeRoi` was the absent **artefact**, so refusing at the
container would have put every coordinate the row computes out of a test's reach. The
reasoning was right and it expires at the landing — ij1's constructor *builds* a
`GeneralPath` (`ShapeRoi.java:95`), so the class that holds one is where it belongs, and a
`shape_roi` importing a path from a plugin would have been the dependency the wrong way
round.

`grid._f32` and `grid._format_float` went with it as `shape_roi.f32` and
`shape_roi.float_text`: public, because two modules read them now and an underscore that
crosses a module boundary has stopped meaning anything.

### 11.3 Landing a type makes three sentences elsewhere false, and only one tool catches them

`roi.COMPOSITE` has been `9` since #54 with nothing behind it, and three places in this tree
said so in passing. All three had to move and they were found by three different means:

* **`claim_audit --check`** found `prefs.GRID_OPTIONS`' note, which said the row that would
  write the key stopped at the class before `saveSettings` could run, and a ledger comment in
  `tests/test_analyze_tools_rows.py`. It then found the **rewrite**, because the first draft
  quoted the old wording — and it found this bullet's first draft too, for quoting it again.
  A quoted claim is still a claim, three times in one ticket.
* **`silent_arms --check`** found the new comment on `roi.draw_pixels`' terminal raise: it
  spelled `INLINE_MARKER`'s value, in a scope every path out of which raises, which is the one
  population that tool had measured as empty. It also found the first live specimen the
  `arity` gate has had since #195 pinned it at zero — a `NOT TRANSCRIBED` heading in
  `ij1/grid.py` reading *"nothing in this class"*, matched against that module's own
  zero-argument `draw_grid`. The fix was to delete the heading, which is honest: nothing of
  `ij.plugin.Grid` is missing.
* **Nothing at all** found `roi.draw_roi`'s *"a `COMPOSITE` selection is refused earlier than
  that, because PyFiji has no `ShapeRoi` to ask"*, which is now false in both halves — the
  class exists and the type reaches the raise. It was found by reading the file.

The raise itself stays, and the reason is sharper than the sentence it replaces:
`ShapeRoi.draw` is `g2d.draw(aTx.createTransformedShape(shape))` and `ShapeRoi.drawPixels`
walks a `PathIterator` **flattened at `this.flatness`**, which is `java.awt.geom`'s
subdivision of a cubic to a declared deviation. A `Circles` grid is nothing but cubics.

### 11.4 Nothing paints it, and that is not this ticket's shortfall

`ui/canvas.py` paints the slice and the drag rectangle and **never reads `imp.overlay`**
(`image_plus.py:2712-2714` says so). So a clicked `Grid...` puts ij1's own `COMPOSITE` ROI on
the image and the user sees no grid — exactly as they see no overlay from any other row that
writes one. The one path that would draw it is `ImagePlus.flatten`, and that is where
`roi.draw_roi`'s refusal is reachable from.

### 11.5 What the landing bought in defects

§3's finding is ij1's and PyFiji now reproduces it. While this row answered `NeedsMechanism`
it could reach neither arm of `drawGrid`, so the overlay destruction measured here was ij1's
alone and §3b called the asymmetry *"in the user's favour"*. It is gone. A refusal is a defect
this port has not inherited yet, and the ticket that pays the mechanism buys the defect with
it — `tests/test_grid.py` drives `grid=None` through `Executer` on the one-ROI entry state and
asserts the user's own ROI is destroyed.

### 11.6 What is still refused, and which rows it would free

`ij1/shape_roi.py` is 338 lines against ij1's 1,212, and the retirement is still correct
because **no label was on the rest of it**:

| absent | named at | what it would free |
| --- | --- | --- |
| `or`/`and`/`xor`/`not`, `unaryOp` (`:193-268`) | `duplicator.py:706`, `resizer.py:247`, `roi_scaler.py:152`, `roi.py:1418-1438` | arms of four rows that **run**; `java.awt.geom.Area`, declined by ADR 0007 §6 |
| `roiToShape`, `ShapeRoi(Roi)` (`:120-133`, `:269-354`) | `duplicator.py:706` | `Duplicator.cropRoi`'s edge clip |
| `getMask`, the `getFloatPolygon` family (`:1034-1061`, `:1110-1199`) | `plugin_filter_runner.py:304`, `polygon_filler.py:55` | a composite selection as a filter mask |
| `draw`, `drawPixels` (`:932-1032`) | `roi.py`'s two raises | `Flatten`, `Edit ▸ Draw` on a composite |
| `makeShapeFromArray`, the `float[]` constructor (`:135-154`, `:355-419`) | `roi_decoder.py:524` | `SUBTYPE`-free composite ROIs out of a `.roi` blob |

**#293 is not moved by this.** Twelve of its `Edit ▸ Selection` rows are filed against
subclasses of the selection class, and the ones that would come here want the boolean
operators — `Selection.java`'s `or`, `and`, `xor`, `not` paths — which are the first row of
the table above. The constructor is not the statement any of them stops on.

### 11.7 The reach table says `-4` on twenty-two entries and `-3` on one

`mechanism_reach --write` drops six rows (`ShapeRoi`'s six readings), adds none, and rewrites
twenty-three. Every rewrite is the **`sealed`** reading and no other: `name`, `class`,
`method`, `guarded` and `partial` move by **zero on all thirty-one entries**. Twenty-two
`sealed` readings fall by exactly 4 and eight do not move at all, which is #539's direction —
a node sealed *across* a walk cuts it off — at four times the size.

The odd one out is `an overlay's label properties`, which falls by **3**. The arithmetic says
what that means without a second walk: four rows lost their only route to the rest of the
queue when `ShapeRoi.<init>` became built, and at that one mechanism one of the four has a
second route that does not pass through it.

**And the `<init>` key could not have told the truth here.** Its own comment said the site set
names *both* constructors so that `Duplicator.cropRoi`'s arm is not ruled out. The `Shape`
overload is built and the `Roi` one is not, the key cannot tell them apart, and the entry
retires anyway — correctly, because the retirement rule is about labels and no label was on
the unbuilt half. A reach table keyed on `(class, method)` has no column for an overload, and
this is the first landing where that coarseness and the retirement rule point opposite ways.

### 11.8 The barrier census moves one method, and it is not the one whose row runs

`port_barrier`'s `built`/`refuses`/`unresolved` goes 767/803/5 → **768/802/5**, derived by
building a `Graph` over `git archive HEAD src/pyfiji` and one over the worktree: `arrived:
[]`, `left: []`, `flipped: [(('Rotator', 'draw_grid_lines'), 'refuses', 'built')]`.

**`Grid.drawGrid` does not move**, and it is the method the ticket rewrote — nine statements
in place of one `_refuse()`. It reads `refuses` either way with **290 refusals behind it**,
nearest `ij1/image_roi.py:335`'s `draw`: the null arm's `self.imp.draw()` is the call, that
walk resolves a call by its bare method name, and `ImagePlus.draw` reaches `ImageRoi.draw`'s
Java2D refusal.

A **cross-class homonym** — #538's `notify_listeners` finding from the other end. There it
moved a method from `built` to `refuses` on one new statement; here it holds a method at
`refuses` across a landing that deleted its only raise. The statement that gates it has been
in `drawGrid`'s null arm since #367 and the refusal it reaches arrived at #519, so **the
method whose row runs is invisible to this census and the method no click reaches is the one
that moved.**

### 11.8a The second site: `Rotator.drawGridLines`

`ij.plugin.Grid` was the only *label* on this mechanism and not the only *statement*.
`Rotator.drawGridLines:113-136` refused with a sentence that named `ij.gui.ShapeRoi` and
nothing else, and the other twenty-three lines of it were never absent — a `GeneralPath` of
`2*lines` segments, four `float` divisions, `setName`, `setStrokeWidth(0)` and
`overlay.add`. It is transcribed here, because **a refusal whose stated obstacle has been
removed is a false red, which is the same defect as a false green read from the other end.**

It frees an arm and no row: `Image ▸ Transform ▸ Rotate... ` stops at
`GenericDialog.addSlider` (#545) long before a preview pass exists to call this, and `run:76`
calls it only on `!gd.wasOKed()`. `docs/wayfinder/rotator-reference.tsv` carries `gridLines`
as a *field* on 68 drives and has no cell for the path, so what grades it is
`Rotator.java:113-136` and `tests/test_rotator.py` reading that file — said plainly rather
than implied, because every other number in this document came out of a measurement.

`roi.float_polygon`'s two sentences and `ij1/orthogonal_views.py`'s *"PyFiji has no
`ij.gui.ShapeRoi`"* paragraph are the other prose this site set made stale; both are
corrected rather than built, because what they name is the **flattener** and `setOverlay:777`
respectively, and neither of those is this landing's.

### 11.9 One figure in `ij1/grid.py` was wrong since #367

Its module docstring said a centred `Crosses` grid on a 64-pixel square has a path box of
`-3,-3,71,71`. `docs/wayfinder/grid-reference.tsv:465` says `-3,-3,70,70`, and so does §6 of
this document. The crosses span `-3` to `67`, which is seventy. A hand-copied number beside a
derived one, and only the derived one was ever graded — which is the whole argument for
deriving them.
