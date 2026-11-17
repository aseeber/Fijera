"""TRANSCRIPTION — ij/plugin/OverlayCommands.java, the fourteen rows of #288.

Twelve `Image > Overlay` rows, `Edit > Selection > Image to Selection...` and the
`<roipopup>` row `Add to Overlay`, which is not a fourteenth command: the popup's label and
its action command differ (`ImageCanvas.addPopupItem("Add to Overlay", "Add Selection...")`,
`ImageCanvas.java:774` here, `command_survey.py:413`), so building `Add Selection...`
answers both. `Image > Overlay > Labels...` is `ij.plugin.OverlayLabels` and was another
ticket's row until [#318](https://github.com/aseeber/PyFiji/issues/318), which refused it
and took `createOverlay` — the one line of that class this one reaches — home to
`ij1/overlay_labels.py` with it.

~~**Five run and eight refuse**~~ ~~**eight run and five refuse**~~ ~~**nine run and four
refuse**~~ — **ten run and three refuse** since
[#526](https://github.com/aseeber/PyFiji/issues/526), and the split is not the one a reading
of the class from the top would give. Nine of the thirteen arms are three lines or fewer;
what decides them is what each of those lines *reaches* -- a ROI Manager, an `ImageRoi`, a
`RoiProperties` dialog, a `TextWindow`, a centroid, a `Graphics2D`. Of those six
collaborators **four have now arrived**: `ij1/text_window.py` with
[#483](https://github.com/aseeber/PyFiji/issues/483), `ij1/image_roi.py` with #519,
`image_statistics._get_centroid*` with #518 and `pyfiji/raster_painter.py` with #526, and
each freed exactly the rows that were waiting on it and no others.

**`Measure Overlay` is the one of the nine whose arrival cost less than its sentence said,
and the reason is a date.** Its refusal named `ImageStatistics.getCentroid` and read `:86`'s
`IJ.run(imp, "Measure", "")` as the arm behind the guard -- true when it was written, and
[#517](https://github.com/aseeber/PyFiji/issues/517) had built the three-argument `IJ.run`
(`executer.run_with_options`) one ticket earlier without anything here noticing. So the row
arrived with **both** arms buildable where the queue had priced one, and the six modules of
this tree that still say *"PyFiji has no three-argument `IJ.run`"* are each a sentence that
stopped being true on the same day. `docs/wayfinder/measure-overlay.md` §3 lists them.

  add      Add Selection... + <roipopup> Add to Overlay   runs
  image    Add Image...                                   runs    (#519)
  image-roi Image to Selection...                         runs    (#519)
  hide     Hide Overlay                                   runs
  show     Show Overlay                                   runs
  remove   Remove Overlay                                 runs
  toggle   Toggle Overlay                                 runs
  list     List Elements                                  runs    (#519)
  measure  Measure Overlay                                runs    (#518)
  flatten  Flatten                                        runs    (#526)
  from     From ROI Manager                              runs    (#537)
  to       To ROI Manager                                runs    (#537)
  options  Overlay Options...        ij.gui.RoiProperties

THE FINDING: `setOverlay` UN-HIDES, AND `image_plus` SAID IN PROSE THAT IT DOES NOT
==================================================================================
`ImagePlus.setOverlay(Overlay)` is four statements (`ImagePlus.java:3379-3385`) and the
second is `setHideOverlay(false)`. `image_plus.set_overlay` had three of the four and a
docstring asserting the missing one was absent from ij1 -- *"ij1 also clears `hideOverlay`
here? It does not"* -- under a line range, `:3315-3325`, that is the middle of
`flattenImage`. Both halves are corrected in the same commit.

**It could not have been found by reading `Duplicator`, which is the only caller that had
one.** `hideOverlay` had no writer in PyFiji at all: this class holds three of its four
call sites (`hide`, `show`, and `setOverlay` via `add_selection`/`remove`) and `ImagePlus.
toggleOverlay` the fourth, so the field was read on four `Duplicator` doors and set by
nothing, and a `set_overlay` that failed to clear it cleared a flag that was already false.
The oracle that makes it visible is `docs/wayfinder/image-census.pristine.a.tsv`'s
`hideovl` column, which #173 added for exactly the hide/show/toggle trio.

The same correction reaches `ImagePlus.hide`: its `:467` is `setOverlay(overlay2)` and was
transcribed as a field assignment, so ij1's `hide()` un-hides an overlay it puts back and
PyFiji's did not.

THE READING `macro-fork.tsv` ASKED FOR ON `Add Selection...`
============================================================
`docs/wayfinder/macro-fork.tsv:236` records this row's verdict as **`needs a reading`** --
the only one of the class's thirteen with that verdict -- over four sites:
`get-options@:101`, `macro-running@:102`, `get-options@:137`, `macro-running@:137`. Both
its arm columns say `unread`. The reading, taken here:

* **`:102`'s arm is macro-only by construction.** `macroOptions!=null && IJ.macroRunning()
  && macroOptions.indexOf("remove")!=-1` clears the whole overlay; the first two conjuncts
  are false at a click, and the third is a keyword no clicked gesture can supply. So
  `Image > Overlay > Add Selection...` can *remove* an overlay only from a macro.
* **`:137`'s arm is `IJ.altKeyDown() || (IJ.macroRunning() && Macro.getOptions()!=null)`**,
  which is a click **with alt held** or any macro call at all. It opens `RoiProperties`,
  and -- the part that matters for the reference -- it then writes three of `defaultRoi`'s
  fields from whatever came back. So a macro-driven `Add Selection...` moves this class's
  static, and a plain click does not.
* **The reference cannot tell the two arms apart, and that is why the verdict was
  `needs a reading` rather than a cell.** `command_effects.ovlStr`
  (`tools/command_effects.js:1237-1245`) records `size` and then `getType() + ":" + bounds`
  per element -- and every field `RoiProperties` can move on the added ROI is a stroke
  colour, a fill colour, a stroke width or a position. None is watched. The recorded cell
  `img.ovl=1;0:4,4,8,8 > 2;0:4,4,8,8;0:32,32,16,16` (`command-effects.tsv:235`) is therefore
  what **both** arms produce, and `undo=1>7` is `Undo.OVERLAY_ADDITION` on both. PyFiji's
  clicked arm reproduces it; the alt/macro arm runs `RoiProperties("Add to Overlay", roi)`
  (`ij1/roi_properties.py`) and updates `default_roi` from the result.

`Roi.isDrawingTool()` IS `return false;` AND THE REAL BODY IS COMMENTED OUT
==========================================================================
`Roi.java:2323-2326`:

    public boolean isDrawingTool() {
        //return cornerDiameter>0;
        return false;
    }

Two of this class's methods gate their default-stroke block on `!roi.isDrawingTool()`
(`:126`, `:402`), so in 1.54p **the gate is dead and the block always runs** -- including
for a rounded-rectangle ROI, which is the one the commented-out body would have excluded.
Transcribed as the constant it is, cited, rather than as a call to a predicate `ij1/roi.py`
would then have to carry: a method whose only honest body is `return False` is a fact about
this version of ij1, and writing it as a `Roi` method would make it look like a property of
the selection.

WHAT EACH REFUSAL NAMES, AND WHY NONE OF THEM IS `NotBuilt`
===========================================================
The one that is left is `MENU_GAPS`, i.e. `NeedsMechanism` -- *"PyFiji has no {arg} yet"* --
and not `NotBuilt`, for `gel_analyzer`'s reason: the class is transcribed from today, so
*"ij1 answers this row with ij.plugin.OverlayCommands"* would be a lie about it. This section
read *"All four are `MENU_GAPS`"* until
[#537](https://github.com/aseeber/PyFiji/issues/537), which took two of them.

~~* **`ij.gui.ImageRoi`** (`Add Image...`, `Image to Selection...`)~~ — **both run as of
[#519](https://github.com/aseeber/PyFiji/issues/519)**, and what paid them was *not* a `Roi`
subclass. `ij1/image_roi.py` is a module of functions over three new fields on the one value
object, keyed by `roi_decoder.SUBTYPE_IMAGE`, because ADR 0007 §6 declines the subclass tree
and its #152 addendum names `ImageRoi` as the first of the eleven it declines. The ticket
body asked for a subclass and cited that section as planning one; it does not.

  **The refusal had the right class and the wrong reason for the file side.**
  `roi_decoder._REFUSED_SUBTYPE[SUBTYPE_IMAGE]` said *"reads an embedded image, not a
  shape"*, and the embedded image is a **TIFF**: `RoiDecoder.getImageRoi:501` is
  `new Opener().deserialize(bytes)` and `Opener.java:1081-1096` is a `ByteArrayInputStream`,
  a `TiffDecoder` and `TiffDecoder.getTiffInfo`. So the subtype re-files onto
  `Opener.deserialize` rather than closing, and the call under it is
  `command_survey.MECHANISM_NAMES`' own `TiffDecoder.getTiffInfo` —
  [#518](https://github.com/aseeber/PyFiji/issues/518)(d)'s row, one menu away under
  `File > Import > TIFF Virtual Stack...`.
* ~~**`ImagePlus.flatten`** (`Flatten`)~~ **IS PAID** by
  [#526](https://github.com/aseeber/PyFiji/issues/526), and what it cost was not the canvas
  this entry predicted. The canvas is eleven statements (`image_canvas.paint`); what the
  row was really waiting on is a ruling that `Java2D`'s antialiased rasterisation of the
  shape in front of it can be reproduced, and that ruling had to be **measured** rather
  than argued -- `docs/wayfinder/flatten-reference.tsv` commits ij1's own flattened raster
  for twenty selections. The answer is a clean partition: `drawRect`, `fillRect`, an
  axis-aligned `drawLine` and an **odd** `BasicStroke` rasterise byte-identically with
  `KEY_ANTIALIASING` on and off, because Java2D's default `STROKE_NORMALIZE` snaps them
  back onto pixel centres; every curve, every slope and every glyph blends. So a
  rectangle -- which is what ADR 0014's `ovl=1:4,4,8,8` carries and what
  `command-effects.tsv:244` measured -- is exact, and the rest refuses inside the built row
  by the shape it was asked for. `pyfiji/raster_painter.py` holds the table.
* ~~**`ij.plugin.frame.RoiManager`** (`From ROI Manager`, `To ROI Manager`)~~ — **both run
  as of [#537](https://github.com/aseeber/PyFiji/issues/537)**, and the thing this entry
  said about them is what made the pair cheap: it was the one gap of the four with a
  **measured refusal on ij1's own side**, `command-effects.tsv:239` recording
  `From ROI Manager` as `THREW` with the log line *"ROI Manager is not open"*, because the
  reference's Fiji had no manager either. So that row's reference is ij1's own refusal and
  reproducing it needed no window at all; the window is what the *other* two rows needed.
  See `ij1/roi_manager.py`, which is the model and nine methods rather than 2,987 lines.
* **`ij.gui.RoiProperties`** (`Overlay Options...`). A twelve-widget dialog over a ROI's
  stroke, fill, group, name and position, plus -- for this title alone -- four overlay-wide
  checkboxes. `image-census.pristine.a.tsv:245` is its cell and it moves two terms
  neither the dialog's caller nor its ROI carries: `Analyzer.drawLabels(false)` and
  `overlay.drawBackgrounds(true)` (`RoiProperties.java:245-246`). The first is
  `image_census.LEAK_TERM` -- a process-wide static this row sets and `reset()` cannot
  restore, poisoning every row after it in the census walk.

  **[#519](https://github.com/aseeber/PyFiji/issues/519) re-read it and the name survives
  while the reading under it changed.** The dialog is first on the path and absent, so the
  name is right; but the row's *whole measured cell is those two statements*, and the second
  of them is an `Overlay` label property ADR 0007 §6 declines -- which is
  `Image > Overlay > Labels...`' own mechanism, `an overlay's label properties`. So building
  `RoiProperties` whole would leave `drawlabels` and `ovllab` exactly where they are.
  **Two labels, two mechanism names, one ADR decision underneath both**, and the ADR is the
  ruling `ij1/overlay_labels.py` says belongs to the human. That is the kind of claim #493's
  `a displayed ResultsTable` split needed and did not have: a name can be first on a row's
  path and still not be what the row's cell is made of.
* ~~**`OverlayCommands.listRois`** (`List Elements`)~~ — **runs as of #519** — and
  ~~**`ImageStatistics.getCentroid`** (`Measure Overlay`)~~ — **runs as of #518**. These were
  one mechanism -- `a displayed ResultsTable` -- until
  [#493](https://github.com/aseeber/PyFiji/issues/493) built `ResultsTable.show`, and
  **paying it split them rather than freeing them**, which is worth a sentence because the
  two rows had read as one gap since #327. `listRois` (`:425-474`) ends in
  `rt.show("Overlay Elements"+title)` and that statement ran from #493; what was above it
  was sixteen columns of ROI introspection, and #519's whole cost for the row was one
  `Roi` method (`roi.type_as_string`) plus two `ResultsTable` statements a null name
  reaches. **So the split was the right reading and the second half was much the smaller
  one**: the window was 1,100 lines of `TextWindow` and the columns were forty.

  `measure` (`:55-97`) then read as a loop of `IJ.run(imp, "Measure", "")` wanting
  `ij.plugin.filter.Analyzer`'s accumulator, so the row was filed behind the `Analyze ▸
  Measure` row itself and its `ResultsTable.setDefaultHeadings`.
  **[#508](https://github.com/aseeber/PyFiji/issues/508) built that and the row did not
  move**, because on its own recorded precondition the loop **never calls `IJ.run` at
  all**: `roi=32,32,16,16` is an area selection, so `roi0` survives `:66-67`; the one
  overlay element is `4,4,8,8`, whose centroid is inside itself and outside `roi0`; and
  `:83`'s `roi0.contains((int)stats.xCentroid,(int)stats.yCentroid)` is therefore false.
  The guard is the row, and the guard's input was `ImageStatistics.getCentroid` -- the one
  statement of this arm PyFiji could not evaluate, which is why that was the name.
  `empty_cells.py:1094` had the disjoint-rectangle reading before the name did.

  **#518 built the four overrides and the reading held to the digit.** `x_centroid` and
  `y_centroid` come out `8.0` and `8.0` for the `4,4,8,8` element -- `(4+11)*8/2 = 60` per
  row, `60*8/64 = 7.5`, `+0.5` -- and `roi0.contains(8, 8)` on `32,32,16,16` is false. The
  row runs, moves nothing, and reproduces `command-effects.tsv:246` on both specimens.

  Both rows' recorded cells are window cells:
  `wins=Results>Results|Overlay Elements of s.tif` for the first
  (`command-effects.tsv:243`) and `-` for the second (`empty_cells.py:1077`) -- and the
  second's `-` is a row that *ran* and had nothing to show, which is the hardest kind of cell
  to be wrong about cheaply: a build that measured every element would move `rt`, `rtn` and
  `rthead`, and the cell would catch it.

NOT TRANSCRIBED, and each is an absence this module reaches rather than one it skips:

* ~~**`RoiManager.getInstance()` in `hide`, `show` and `ImagePlus.toggleOverlay`**~~ — **two
  of the three are built by [#537](https://github.com/aseeber/PyFiji/issues/537) and the
  three did not fall together.** The entry said *"the day a manager lands these are three
  branches"*, and the day came: `hide:276-277` is whole, because `"show none"` is one of the
  six verbs `roi_manager.RUN_COMMAND_VERBS` executes; `show:284-288` reaches the manager and
  stops on `"show all with labels"`, whose difference from plain `"show all"` is an overlay
  label property ADR 0007 §6 declines; and `ImagePlus.toggleOverlay:3432-3440` is the third
  and is **another class's method**, left where it is because it is the same two verbs
  again and the ruling that would finish it is `Image ▸ Overlay ▸ Labels...`'.
  So one absence named as one thing turned out to be three statements with three different
  answers, which is the shape this module's `a displayed ResultsTable` split had.
* ~~**`ImageCanvas.setShowAllList(null)` in `remove`** (`:295-297`)~~ **IS BUILT** by
  [#526](https://github.com/aseeber/PyFiji/issues/526) and the sentence under it had gone
  false in the same commit. It said `ij1/image_canvas.ImageCanvas` is *"geometry, with no
  show-all list"*, which stopped being true the moment `ImagePlus.flatten` needed
  `:3232`'s `ic2.setShowAllList(ic.getShowAllList())` -- so the field arrived for a
  different row and this one's absence evaporated behind it. `tools/silent_arms.py` is
  what printed it: building `flatten` made this module a live caller of `get_canvas`, which
  put this item in front of the `subject` gate, which is the gate reading its own
  specimen. The list is still `None` on every canvas PyFiji has, because
  `ij.plugin.frame.RoiManager` is the only other writer and is the mechanism two rows of
  this class refuse on; what changed is that the *statement* is now a statement.
* **`Roi.getStroke()`** as a method. `roi.py` records that a zero `stroke_width` *is*
  `getStroke()==null` (`Roi.java:2112-2129`), so `:127` and `:403` read the field.
* ~~**`RoiProperties` inside `add_selection`** (`:138-146`)~~ — now built in
  `ij1/roi_properties.py` and wired into `add_selection`.
* **`PointRoi.crop`** in `measure` (`:73`) -- `NOT_TRANSCRIBED["points"]`, inside the built
  row and behind a guard that needs an overlay element which is a point set. That is the
  second refusal this module keeps *inside* a row that runs, after
  `_delete_after_add`'s composite gate.
* **`imp.draw()`** at `measure`'s `:95` -- made now rather than skipped, and it moves nothing
  because `ui/canvas.py` paints no overlay.
"""
from __future__ import annotations

from pyfiji.ij1 import (image_roi, macro, overlay_labels, prefs,
                        roi as roi_module, roi_decoder, roi_manager, undo)
from pyfiji.ij1.ij import IJ, d2s, setup_dialog
from pyfiji.ij1.roi_properties import RoiProperties
from pyfiji.ij1.shortfall import NotTranscribed

#: `OverlayCommands.defaultRoi`, the static at `:18` and its initialiser at `:21-24`:
#:
#:     defaultRoi = new Roi(0, 0, 1, 1);
#:     defaultRoi.setPosition(1); // set stacks positions by default
#:
#: **The comment is the whole of the class's default behaviour on a stack**: `set_position`
#: below asks `defaultRoi.getPosition()!=0` and nothing else, so a 1x1 rectangle nobody ever
#: sees is what decides whether an added selection is pinned to the current slice.
#:
#: Two writers, both refused here and both named where they are: `options()` replaces the
#: whole object (`:415`), and `add_selection`'s alt arm writes three of its fields
#: (`:141-145`). So this holds ij1's initialised value for the life of a PyFiji session,
#: which is what ij1 holds for the life of a session where neither door was opened.
#:
#: A module-level object rather than a class attribute because ij1's is `private static` and
#: a class attribute on `OverlayCommands` would be reachable as `self.default_roi`, which is
#: the one spelling that makes a static look like per-instance state.
default_roi = roi_module.Roi(0, 0, 1, 1)                       # :22
default_roi.set_position(1)                                    # :23


def set_position(imp, roi):
    """OverlayCommands.setPosition, OverlayCommands.java:253-271 — which plane the ROI claims.

        int stackSize = imp.getStackSize();
        if (roi.hasHyperStackPosition() && imp.isHyperStack()) return;
        if (roi.getPosition()>0 && stackSize>1) return;
        boolean setPos = defaultRoi.getPosition()!=0;
        if (setPos && stackSize>1) {
            if (imp.isHyperStack()||imp.isComposite()) {
                boolean compositeMode = imp.isComposite() && ((CompositeImage)imp).getMode()==IJ.COMPOSITE;
                int channel = !compositeMode||imp.getNChannels()==stackSize?imp.getChannel():0;
                if (imp.getNSlices()>1) roi.setPosition(channel, imp.getSlice(), 0);
                else if (imp.getNFrames()>1) roi.setPosition(channel, 0, imp.getFrame());
            } else
                roi.setPosition(imp.getCurrentSlice());
        }

    **`setPos` is read off `defaultRoi` and the whole method is a no-op on a single-plane
    image**, both of which matter for what a reader expects: an added selection on a
    one-slice image carries no position at all, and one on a stack is pinned to the slice it
    was added from unless `Overlay Options...` has cleared the default.

    **The `channel` expression is a double negative and it is not `getChannel()`.**
    `!compositeMode || nChannels==stackSize ? getChannel() : 0` gives **0** -- meaning *every
    channel* -- for exactly one shape: a composite in COMPOSITE mode whose channel count is
    less than its stack size, i.e. a real multi-channel hyperstack being viewed with the
    channels merged. Every other shape pins the channel. A transcription that read it as
    "the current channel" would differ only there, and only on an image PyFiji can build.

    `imp.isComposite()` is `imp.composite` here and `getMode()` is `imp.display_mode`, which
    is `duplicator._composite_mode`'s pair of fields; ADR 0007 made the composite a mode on
    the `ImagePlus` rather than a subclass.

    NOT TRANSCRIBED: nothing. The `nSlices>1`/`nFrames>1` pair has no `else`, so a hyperstack
    with one slice and one frame leaves the position alone -- ij1's own gap, kept.
    """
    stack_size = imp.stack_size()                              # :254
    if roi.hyperstack_position and imp.is_hyperstack():        # :255-256
        return
    if roi.position > 0 and stack_size > 1:                    # :257-258
        return
    set_pos = default_roi.position != 0                        # :259
    if set_pos and stack_size > 1:                             # :260
        if imp.is_hyperstack() or imp.composite:               # :261
            composite_mode = (imp.composite                    # :262
                              and imp.display_mode == COMPOSITE_MODE)
            channel = (imp.position[0] if not composite_mode   # :263
                       or imp.n_channels == stack_size else 0)
            if imp.n_slices > 1:                               # :264-265
                roi.set_position(channel, imp.position[1], 0)
            elif imp.n_frames > 1:                             # :266-267
                roi.set_position(channel, 0, imp.position[2])
        else:                                                  # :268-269
            roi.set_position(imp.current_slice)


#: `IJ.COMPOSITE`, IJ.java's display-mode constant, as `:262` compares against it.
#: `composite_image.COMPOSITE` is the same 1 and is imported lazily there to keep this
#: module's import graph off `CompositeImage`; spelled once, here, so `set_position` reads
#: as ij1's line rather than as a magic number.
COMPOSITE_MODE = 1

#: `Roi.lineWidth`, `Roi.java:73`'s `protected static int lineWidth = 1`, read through
#: `Line.getWidth()` (`Line.java:605-607`) at `:129` and `:405`.
#:
#: **1 in every PyFiji session, and 1 in every ij1 session that never moved it.** Its five
#: writers are `Edit > Options > Line Width...` (`Options.java:104`), the `Line Width`
#: adjuster window, `GelAnalyzer:368`, `Roi.abortPaste:1794` and the macro function at
#: `Functions.java:2959` -- and PyFiji has none of them: `ij1/options.py:94` refuses the
#: first by naming `Line.setWidth`, the second is a `PlugInFrame`, `gel_analyzer`'s three
#: plot rows refuse, and there is no interpreter.
#:
#: Held here rather than in `ij1/roi.py` because this module holds its only two readers and
#: a static with no writer in the class that declares it would read as a `Roi` field. The
#: term it gates is `Line.getWidth()>1 && defaultRoi.getStrokeColor()!=null`, so at 1 the
#: whole right-hand disjunct is false and `:129`/`:405` reduce to `strokeColor==null`.
LINE_WIDTH = 1


def _apply_default_stroke(roi):
    """`:126-133`, which is byte-for-byte `:402-409` — the default-stroke block, twice.

        if (!roi.isDrawingTool()) {
            if (roi.getStroke()==null)
                roi.setStrokeWidth(defaultRoi.getStrokeWidth());
            if (roi.getStrokeColor()==null || Line.getWidth()>1&&defaultRoi.getStrokeColor()!=null)
                roi.setStrokeColor(defaultRoi.getStrokeColor());
            if (roi.getFillColor()==null)
                roi.setFillColor(defaultRoi.getFillColor());
        }

    One function for two identical blocks in ij1: `addSelection` and `options` each write it
    out, and the second is inside a refused row, so the sharing costs nothing today and is
    what stops the two drifting when it does not.

    `!roi.isDrawingTool()` is `Roi.java:2323-2326`'s `return false;` -- the module docstring
    has it -- so the block is unconditional. The three inner tests are not: with
    `default_roi` untouched, `getStrokeWidth()` is 0.0, `getStrokeColor()` is None and
    `getFillColor()` is None, so every assignment writes back what was already there and the
    block is invisible in the reference. It is transcribed for the day `Overlay Options...`
    lands, which is the door that makes `default_roi` carry anything else.
    """
    if roi.stroke_width == 0.0:                                # :127, getStroke()==null
        roi.set_stroke_width(default_roi.stroke_width)         # :128
    if (roi.stroke_color is None                               # :129
            or (LINE_WIDTH > 1 and default_roi.stroke_color is not None)):
        roi.stroke_color = default_roi.stroke_color            # :130
    if roi.fill_color is None:                                 # :131
        roi.fill_color = default_roi.fill_color                # :132


def add_selection():
    """OverlayCommands.addSelection, OverlayCommands.java:99-160 — `Image > Overlay > Add
    Selection...`, and the `<roipopup>` row `Add to Overlay`.

    Four outcomes and the reference records the fourth:

      * a macro whose options contain `remove` -> the whole overlay goes (`:102-105`);
      * no selection **and** an overlay -> a two-widget `GenericDialog` offering to remove it
        (`:107-119`);
      * no selection and no overlay -> `IJ.error` (`:120-123`);
      * a selection -> cloned, defaulted, positioned, appended, `Undo.OVERLAY_ADDITION`.

    **`Undo.setup` is the last statement and `imp.setOverlay` the one before it**, which is
    the order the reference's two watched terms come out in: `undo=1>7` and
    `img.ovl=1;0:4,4,8,8 > 2;0:4,4,8,8;0:32,32,16,16` (`command-effects.tsv:235`, both
    specimens). `OVERLAY_ADDITION` is one of the two tags `Undo.reset` refuses to clear
    (`Undo.java:109-110`), so the slot this row leaves behind survives a reset -- which
    `ij1/undo.py` transcribed before any row could produce one.

    **The clone is taken twice and only one copy is used.** `:124` clones the image's ROI and
    `:149` clones *that* into `roiClone`, which is then read by nothing -- ij1's own dead
    local, kept out of the transcription because reproducing an unread variable would be
    reproducing a typo. The first clone is load-bearing: without it the overlay would hold
    the image's live selection and `deleteRoi` below would empty it.

    **`newOverlay` is a name and not a flag.** `:147-148` reads the ROI's name and starts a
    fresh overlay when it is exactly `new-overlay` -- a string a user can only set through
    `Edit > Selection > Properties...`, so the door is another class's row and the test is
    transcribed rather than reachable.

    ~~* **`RoiProperties` at `:138-146`**~~ -- now wired through `ij1/roi_properties.py`
      for both `IJ.altKeyDown()` and macro calls (`IJ.macroRunning()` with
      `macro.get_options() is not None`); writes `stroke_color`, `stroke_width`,
      `fill_color`, and `position` (when slice presence changed) back to `default_roi`.
    ~~* **`roi instanceof ImageRoi` at `:157`**~~ -- `SUBTYPE_IMAGE` is one of the three
      subtypes `roi_decoder` refuses, and `Add Image...`, the only row that makes one,
      refuses too. So no `Roi` reaching here can be one and the disjunct is false rather
      than skipped.~~ **It is live as of
      [#519](https://github.com/aseeber/PyFiji/issues/519)** and `_delete_after_add` now
      asks it: `Edit > Selection > Image to Selection...` installs an `ImageRoi` as the
      image's selection, and `Image > Overlay > Add Selection...` run after it puts that
      selection in the overlay and then **deletes it from the image**. That is a two-row
      gesture no committed cell drives, which is why it is asserted directly in
      `tests/test_overlay_commands.py` rather than read off a reference.
    """
    imp = IJ.get_image()                                       # :100
    if imp is None:
        return
    macro_options = macro.get_options()                        # :101
    if (macro_options is not None and IJ.macro_running()       # :102
            and "remove" in macro_options):
        imp.set_overlay(None)                                  # :103
        return                                                 # :104
    roi = imp.roi                                              # :106
    if roi is None and imp.overlay is not None:                # :107
        _remove_existing_dialog(imp)
        return                                                 # :118
    if roi is None:                                            # :120
        IJ.error("This command requires a selection.")         # :121
        return                                                 # :122
    roi = roi.clone()                                          # :124
    overlay = imp.overlay                                      # :125
    _apply_default_stroke(roi)                                 # :126-133
    set_position(imp, roi)                                     # :134
    has_position = roi.position != 0 or roi.hyperstack_position  # :135
    if IJ.alt_key_down() or (IJ.macro_running()                # :137
                             and macro.get_options() is not None):
        rp = RoiProperties("Add to Overlay", roi)              # :138
        if not rp.show_dialog():                               # :139
            return
        has_position2 = roi.position != 0 or roi.hyperstack_position  # :140
        default_roi.stroke_color = roi.stroke_color            # :141
        default_roi.set_stroke_width(roi.stroke_width)         # :142
        default_roi.set_fill_color(roi.fill_color)             # :143
        if has_position2 != has_position:                      # :144
            default_roi.set_position(1 if has_position2 else 0)  # :145
    name = roi.name                                            # :147
    new_overlay = name is not None and name == "new-overlay"   # :148
    # `:149`'s second clone, `roiClone`, is read by nothing. See the docstring.
    if roi.stroke_color is None and roi.fill_color is None:    # :150
        roi.stroke_color = roi_module.ROI_COLOR                # :151, Roi.getColor()
    if overlay is None or new_overlay:                         # :152
        overlay = overlay_labels.create_overlay()              # :153
    overlay.append(roi)                                        # :154, Overlay.add
    imp.set_overlay(overlay)                                   # :155
    # `:156`'s `brushRoi` and `:157`'s four-way test. See `_delete_after_add`.
    if _delete_after_add(roi):                                 # :157
        imp.delete_roi()                                       # :158
    undo.Undo.setup(undo.OVERLAY_ADDITION, imp)                # :159


def _delete_after_add(roi) -> bool:
    """`:156-157` — whether adding the selection to the overlay also clears it.

        boolean points = roi instanceof PointRoi && ((PolygonRoi)roi).getNCoordinates()>1;
        boolean brushRoi = roi.getType()==Roi.COMPOSITE && Toolbar.getToolId()==Toolbar.OVAL
                           && Toolbar.getBrushSize()>0;
        if (points || (roi instanceof ImageRoi) || (roi instanceof Arrow&&!Prefs.keepArrowSelections) || brushRoi)

    Four disjuncts and PyFiji can answer three of them:

    * **`points`** is a multi-point selection, `type==POINT` with more than one coordinate.
      A single point is *kept*, which is the asymmetry the `getNCoordinates()>1` half is for.
    * **`ImageRoi`** is `roi_decoder.SUBTYPE_IMAGE`, which `image_roi.is_image_roi` spells
      and which `Edit > Selection > Image to Selection...` can leave on the image
      ([#519](https://github.com/aseeber/PyFiji/issues/519)). Until that row ran this
      disjunct was unreachable and this line said so.
    * **`Arrow`** is `SUBTYPE_ARROW` (`roi_decoder.py:203`), which `ij1/roi.py` carries
      because an arrow reports `LINE` and is otherwise indistinguishable from one.
      `prefs.keep_arrow_selections` is the other half and is `False` here for the reason its
      own note gives: ij1's declared value, with `Edit > Options > Arrow Tool...` the only
      writer and PyFiji not building it.
    * **`brushRoi`** is the one that cannot be answered, and it **raises** rather than
      guessing. Its three conjuncts are a `COMPOSITE` ROI, the oval tool selected, and a
      brush size above zero -- and PyFiji's `ij1/toolbar.py` is a painter with no selected
      tool and no brush size, so the last two are unreadable. The first is readable and is
      the gate: for any ROI that is not `COMPOSITE` the conjunction is false whatever the
      toolbar says, so only a composite selection reaches the raise. That is
      `CONTEXT.md`'s hundred-and-thirteenth caution taken at the narrowest place it can be
      taken -- an absence that decides an observable gets a refusal, and one that cannot gets
      the arm named in prose.
    """
    points = roi.type == roi_module.POINT and len(roi.xs) > 1  # :136
    if roi.type == roi_module.COMPOSITE:                       # :156, brushRoi's first term
        raise NotTranscribed(
            "PyFiji has no toolbar selection state for OverlayCommands' brushRoi test "
            "(OverlayCommands.java:156): a COMPOSITE selection is deleted after being added "
            "to the overlay when the oval tool is current and its brush size is above zero, "
            "and ij1/toolbar.py draws the toolbar without holding either. A non-composite "
            "selection cannot satisfy the first conjunct, so this is the only ROI the "
            "absence decides")
    arrow = roi.subtype == roi_decoder.SUBTYPE_ARROW           # :157
    return (points or image_roi.is_image_roi(roi)              # :157
            or (arrow and not prefs.keep_arrow_selections))


def _remove_existing_dialog(imp):
    """`:107-119` — no selection, but an overlay: offer to remove it.

        GenericDialog gd = new GenericDialog("No Selection");
        gd.addMessage("\"Overlay>Add\" requires a selection.");
        gd.setInsets(15, 40, 0);
        gd.addCheckbox("Remove existing overlay", false);
        gd.showDialog();
        if (gd.wasCanceled()) return;
        if (gd.getNextBoolean()) {
            Undo.setup(Undo.OVERLAY, imp);
            imp.setOverlay(null);
        }

    **The tag is `OVERLAY` and not `OVERLAY_ADDITION`**, which is the same pair `remove`
    below uses and the opposite of the one the successful add uses. ADR 0010's table counts
    five sites for the pair and four of them are in this class.

    `setInsets(15, 40, 0)` is transcribed because a `GenericDialog`'s insets decide its
    layout and `dialogpos` is a measured surface here; the message's escaped quotes are
    ij1's own.

    Not a refusal: no selection with an overlay present is a state a click reaches, and this
    dialog is ij1's answer to it. The row is still built.
    """
    from pyfiji.ij1.generic_dialog import GenericDialog

    gd = GenericDialog("No Selection")                         # :108
    gd.add_message("\"Overlay>Add\" requires a selection.")    # :109
    gd.set_insets(15, 40, 0)                                   # :110
    gd.add_checkbox("Remove existing overlay", False)          # :111
    gd.show_dialog()                                           # :112
    if gd.was_canceled:                                        # :113
        return
    if gd.get_next_boolean():                                  # :114
        undo.Undo.setup(undo.OVERLAY, imp)                     # :115
        imp.set_overlay(None)                                  # :116


def hide():
    """OverlayCommands.hide, OverlayCommands.java:273-278 — `Image > Overlay > Hide Overlay`.

        ImagePlus imp = IJ.getImage();
        imp.setHideOverlay(true);
        RoiManager rm = RoiManager.getInstance();
        if (rm!=null) rm.runCommand("show none");

    `docs/wayfinder/image-census.pristine.a.tsv:235` is the whole assertion: `hideovl 0>1`
    and nothing else moves, on an image that has an overlay and a selection. The armed arm
    (`image-census.armed.a.tsv:235`) is `1>1` -- a second Hide moves nothing, which is what
    separates this row from `Toggle Overlay` and is why `image_census.HIDE_TRIO` exists.

    `command-effects.tsv:237` records this row as moving nothing at all, and that is a gap in
    that reference rather than a disagreement: `hideOverlay` is not one of its watched keys.
    #173 added the four keys that see it.

    ~~NOT TRANSCRIBED: `RoiManager.getInstance()` at `:276-277`~~ — **built by
    [#537](https://github.com/aseeber/PyFiji/issues/537)**, and it is the only one of this
    module's three `getInstance()` sites that landed whole, because `"show none"` is one of
    the six verbs `roi_manager.RUN_COMMAND_VERBS` executes where `show`'s
    `"show all with labels"` is not. So a user who has the manager's *Show All* ticked and
    hides the overlay now sees the manager's ROIs go with it.
    """
    imp = IJ.get_image()                                       # :274
    if imp is None:
        return
    imp.set_hide_overlay(True)                                 # :275
    rm = roi_manager.get_instance()                            # :276
    if rm is not None:                                         # :277
        rm.run_command("show none")


def show():
    """OverlayCommands.show, OverlayCommands.java:280-290 — `Image > Overlay > Show Overlay`.

        imp.setHideOverlay(false);
        if (imp.getOverlay()==null) {
            RoiManager rm = RoiManager.getInstance();
            if (rm!=null && rm.getCount()>1) {
                if (!IJ.isMacro()) rm.toFront();
                rm.runCommand("show all with labels");
            }
        }

    **The `getOverlay()==null` arm is the ROI Manager's and this row's cell is the other
    one.** With an overlay present ij1 stops after the first statement, which is what both
    census arms record: pristine `hideovl 0>0` (a `false` written over a `false`, so the row
    moves nothing at all) and armed `1>0`.

    `docs/wayfinder/the-sixth-door.tsv` reads all thirteen of this class's rows against
    `:280-288` and finds `:286`'s `!IJ.isMacro()` guard unreached by any of them -- the
    manager is never open under the harness, so `rm!=null` fails one line earlier.

    **The arm is built down to one statement as of
    [#537](https://github.com/aseeber/PyFiji/issues/537)** and the statement is
    `"show all with labels"`, which `roi_manager._RUN_COMMAND_LADDER` refuses because the
    difference between it and plain `"show all"` is an `Overlay` label property ADR 0007 §6
    declines. So this row reaches the manager, raises its window to the front, and stops on
    the verb — reachable only with the manager open, more than one ROI in it and no overlay
    on the image, which is a state no committed cell has and a user can make in four clicks.

    **The `getOverlay()==null` test at `:283` is kept where `remove`'s `getCanvas()!=null` is
    not**, and the difference is what each guard asks about: this one asks about the image's own
    overlay, which PyFiji has entirely, so the branch was a live reading with an absent body
    until the manager landed under it. ~~`remove`'s asks whether a canvas exists in order to
    reach a field that canvas has not got~~, which was the contrast this sentence was built on
    and which stopped being a contrast when
    [#526](https://github.com/aseeber/PyFiji/issues/526) gave `ImageCanvas` the field for
    `ImagePlus.flatten`'s sake: `remove:295-297` is transcribed whole now, so **both** guards
    are live readings with bodies. ~~The only asymmetry left is that this one's body is still
    absent~~ — #537 paid it down to the verb above, so this sentence has watched its own
    subject go from *no body* to *a body with one statement missing* in two tickets, and what
    is left of the asymmetry is one string in a ladder.
    """
    imp = IJ.get_image()                                       # :281
    if imp is None:
        return
    imp.set_hide_overlay(False)                                # :282
    if imp.overlay is None:                                    # :283
        rm = roi_manager.get_instance()                        # :284
        if rm is not None and rm.get_count() > 1:              # :285
            if not IJ.is_macro():                              # :286
                rm.to_front()
            rm.run_command("show all with labels")             # :287


def remove():
    """OverlayCommands.remove, OverlayCommands.java:292-301 — `Image > Overlay > Remove Overlay`.

        ImagePlus imp = WindowManager.getCurrentImage();
        if (imp!=null) {
            ImageCanvas ic = imp.getCanvas();
            if (ic!=null) ic.setShowAllList(null);
            Undo.setup(Undo.OVERLAY, imp);
            imp.setOverlay(null);
        }

    **`WindowManager.getCurrentImage()` and not `IJ.getImage()`**, so this is one of the two
    rows of the class that is silent with nothing open rather than showing *"There are no
    images open"*. `options` is the other. Transcribed as ij1 wrote it: the two getters
    differ in exactly that dialog and `IJ.getImage`'s own docstring records why the
    difference is observable.

    `command-effects.tsv:241` is the cell: `undo=1>10` and `img.ovl=1;0:4,4,8,8>none`, both
    specimens. Tag 10 is `Undo.OVERLAY`, and it is set **before** the overlay is cleared --
    the order matters because `Undo.setup` records the image and not the overlay, so a
    reversed pair would still pass this cell and fail a future undo.

    ~~NOT TRANSCRIBED: **`:295-297` entire — the guard as well as its body.**~~ **Built by
    [#526](https://github.com/aseeber/PyFiji/issues/526)**, which gave `ImageCanvas` a
    `show_all_list` for `ImagePlus.flatten:3230` and in doing so retired this absence
    sideways — the field arrived for another row and this one stopped needing anything. The
    old sentence's reasoning was sound and its premise expired: *"`ij1/image_canvas.
    ImageCanvas` has no such field"* was true when it was written and false four hundred
    lines later in the same commit. `show`'s `getOverlay()==null` guard was named here as
    the opposite case and stays exactly as it was.

    ~~*"The list is `None` on every canvas this port can produce, since `ij.plugin.frame.
    RoiManager` is its only other writer and is what `From ROI Manager` and `To ROI Manager`
    refuse on"*~~ was true for eleven tickets and is false as of
    [#537](https://github.com/aseeber/PyFiji/issues/537), which built the manager:
    `RoiManager._set_overlay:2805` writes the field and `to_roi_manager` below reaches it, so
    `:297` now clears something a user can have put there. The sentence ended *"the day a
    manager lands, this row needs no change"* and that half held — the statement is the one
    it always was and only its reachability moved.
    """
    from pyfiji.ij1.window_manager import WindowManager

    imp = WindowManager.current_image                          # :293
    if imp is not None:                                        # :294
        ic = imp.get_canvas()                                  # :295
        if ic is not None:                                     # :296
            ic.show_all_list = None                            # :297
        undo.Undo.setup(undo.OVERLAY, imp)                     # :298
        imp.set_overlay(None)                                  # :299


def toggle():
    """OverlayCommands.toggle, OverlayCommands.java:303-307 — `Image > Overlay > Toggle Overlay`.

        ImagePlus imp = IJ.getImage();
        if (imp!=null) imp.toggleOverlay();

    Three lines, and all of the behaviour is `ImagePlus.toggleOverlay`
    (`ImagePlus.java:3428-3444`), which this ticket transcribed with the row.

    **The `imp!=null` test after `IJ.getImage()` is ij1's and is not redundant here**: PyFiji
    diverges from `IJ.getImage` by returning `None` where ij1 exits the JVM, so every caller
    in this module carries the same guard and this one is ij1's own.

    Both census arms move: pristine `hideovl 0>1`, armed `1>0`. `image_census.BOTH_ARMS`
    holds this row for that reason and its ruling asked for the second reading by name --
    *"a second toggle in the same JVM gives 1->0"*.
    """
    imp = IJ.get_image()                                       # :304
    if imp is not None:                                        # :305
        imp.toggle_overlay()                                   # :306


#: `OverlayCommands.opacity`, the static at `:17` — `private static int opacity = 100`, a
#: **percentage** where `ImageRoi.opacity` is a fraction. `addImage` seeds its numeric field
#: with it and writes it back from the dialog (`:202`, `:212`), so one `Add Image...` sets
#: the default for the next in the same session.
#:
#: Held as a module-level name for `default_roi`'s reason: ij1's is `private static` and a
#: class attribute would make a session-wide default look like per-instance state.
opacity = 100                                                  # :17

#: `OverlayCommands.zeroTransparent`, the static at `:19` — Java's default-initialised
#: `false`, the `Zero transparent` checkbox's remembered value. Same pairing as `opacity`
#: above: `:203` seeds, `:213` writes back.
zero_transparent = False                                       # :19


#: `:473`'s own literal, the window title's stem. Held in a name because `list_rois` cites
#: `:473` for a statement that also carries the `title` concatenation, and
#: `tools/line_citations.py` reads a cited statement's string literals against the ij1 line
#: it names: `rt.show("Overlay Elements"+title)` writes this stem there and `" of "` at
#: `:472` is a different line's literal. It is also what
#: `tests/test_overlay_commands.py` grades the committed `wins` cell against, so the window
#: title is derived from the source rather than spelled twice.
OVERLAY_ELEMENTS = "Overlay Elements"


def add_image(create_image_roi):
    """OverlayCommands.addImage, OverlayCommands.java:162-251 — **one method, two rows**.

    `Image > Overlay > Add Image...` is `addImage(false)` and
    `Edit > Selection > Image to Selection...` is `addImage(true)`, which is why this class
    has thirteen rows and twelve bodies. The flag decides three things and nothing else: the
    dialog's title and whether it offers X and Y (`:189`, `:195-201`), whether an all-zero
    origin is re-centred (`:231-234`), and whether the `ImageRoi` becomes the image's
    **selection** or an **overlay element** (`:240-250`).

    BOTH CELLS, AND THEY ARE OPPOSITE SHAPES
    ========================================
    `command-effects.tsv:236` (`Add Image...`) is `undo=1>7;
    img.ovl=1;0:4,4,8,8>2;0:4,4,8,8;0:32,32,16,16` on **both** specimens, which is
    `Add Selection...`'s cell to the character — the added element is a 16x16 box at 32,32
    either way, because the sweep's second window is a 16x16 `second` and the precondition's
    selection is `32,32,16,16`, so `:176-179` puts the image exactly where the rectangle was.

    `command-effects.tsv:125` (`Image to Selection...`) is `-` on both: the row replaces a
    `32,32,16,16` rectangle with an `ImageRoi` that is also `32,32,16,16` and also reports
    `getType()==RECTANGLE`, so the reference's `img.roi` key — type and bounds — cannot see
    the substitution at all. `roi.type_as_string` is the method that *can*, and nothing in
    `command_effects.js` calls it; `image-census.pristine.a.tsv:123` is the cell that
    records what was installed (`ImageRoi/name=second/stroke=0xff000000`).

    **So one row's whole observable is inside `command_survey.PRODUCED` and the other's is
    the empty cell**, and the pair is worth more than either: a build that forgot to install
    the selection passes the second and a build that installed it into the overlay instead
    fails the first.

    WHAT THE MACRO ARM PINS, AND WHY IT IS THE ARM THE REFERENCE TOOK
    ================================================================
    `:190-193` is `if (IJ.isMacro()) { opacity = 100; zeroTransparent = false; }`, and the
    effect sweep gives every row a non-empty options string (`command_effects.js:517`), so
    both cells were taken with the two statics pinned. That makes `:237`'s `opacity!=100`
    **false** and `:239`'s `setZeroTransparent(false)` a call whose guard is false — which
    is the whole of why these rows land while `ImageRoi`'s alpha compositing and its
    `DirectColorModel` walk stay refused. `docs/wayfinder/macro-fork.tsv` is where that kind
    of claim lives; this arm is a **click**'s too for everything but those two statics,
    because `GenericDialog`'s readers fall back to each widget's own value when the options
    string has no key for it.

    NOT TRANSCRIBED: one statement, and it is the port's standing shape rather than this
    method's.

    * **`imp.setRoi(roi)` at `:241` is the field write.** ij1's
      `ImagePlus.setRoi(Roi,boolean)` (`:2048-2090`) is thirty lines: a recorder callback, an
      `Arrow`-under-construction early return, a defensive clone for a ROI that belongs to
      another image, a zero-size `deleteRoi`, and `ip.setMask(null)`. `ij1/image_plus.py` has
      no `set_roi` at all — `gel_analyzer.py` is where that was written down — so every
      caller in the port assigns the field, and the one of the thirty lines this row could
      reach is the zero-size test, which a 16x16 `ImageRoi` cannot fail.

    TRANSCRIBED AND UNREACHABLE, which is a different list: `IJ.error` at `:224` and `:228`
    (*"cannot be the same as"*, *"cannot be larger than"*) and the `imp.getID()==wList[0]`
    index choice at `:186`. The sweep's two windows are 64x64 (or 96x64) and 16x16 and there
    are exactly two of them, so the `:181-185` branch wins and neither error fires.
    """
    from pyfiji.ij1.generic_dialog import GenericDialog         # noqa: PLC0415
    from pyfiji.ij1.window_manager import WindowManager         # noqa: PLC0415

    global opacity, zero_transparent

    imp = IJ.get_image()                                       # :163
    if imp is None:
        return
    w_list = WindowManager.get_id_list()                       # :164
    if w_list is None or len(w_list) < 2:                      # :165
        # ij1 passes the literal `"Add Image..."` on all three of this method's error
        # titles, `Create Image ROI` included (`:166`, `:224`, `:228`), so the constant
        # below is not reused here — a row reached through `Edit > Selection` really does
        # name the other menu in its own error box.
        IJ.error("Add Image...",                               # :166
                 "The command requires at least two open images.")
        return                                                 # :167
    titles = [(imp2.title if imp2 is not None else "")         # :169-173
              for imp2 in (WindowManager.get_image(i) for i in w_list)]
    x = y = 0                                                  # :174
    roi = imp.roi                                              # :175
    if roi is not None and roi.is_area():                      # :176
        x, y, _w, _h = roi.bounds_rect()                       # :177-178
    index = 0                                                  # :180
    if len(w_list) == 2:                                       # :181
        i1 = WindowManager.get_image(w_list[0])                # :182
        i2 = WindowManager.get_image(w_list[1])                # :183
        if i2.width < i1.width and i2.height < i1.height:      # :184
            index = 1                                          # :185
    elif imp.id == w_list[0]:                                  # :186
        index = 1                                              # :187

    title = CREATE_IMAGE_ROI if create_image_roi else ADD_IMAGE   # :189
    if IJ.is_macro():                                          # :190
        opacity = 100                                          # :191
        zero_transparent = False                               # :192
    gd = GenericDialog(title)                                  # :194
    if create_image_roi:                                       # :195
        gd.add_choice("Image:", titles, titles[index])         # :196
    else:
        gd.add_choice("Image to add:", titles, titles[index])  # :198
        gd.add_numeric_field("X location:", x, 0)              # :199
        gd.add_numeric_field("Y location:", y, 0)              # :200
    gd.add_numeric_field("Opacity (0-100%):", opacity, 0)      # :202
    gd.add_checkbox("Zero transparent", zero_transparent)      # :203
    gd.show_dialog()                                           # :204
    if gd.was_canceled:                                        # :205
        return                                                 # :206
    index = gd.get_next_choice_index()                         # :207
    if not create_image_roi:                                   # :208
        x = int(gd.get_next_number())                          # :209
        y = int(gd.get_next_number())                          # :210
    opacity = int(gd.get_next_number())                        # :212
    zero_transparent = gd.get_next_boolean()                   # :213

    overlay_image = WindowManager.get_image(w_list[index])     # :214
    if len(w_list) == 2:                                       # :215
        i1 = WindowManager.get_image(w_list[0])                # :216
        i2 = WindowManager.get_image(w_list[1])                # :217
        if i2.width < i1.width and i2.height < i1.height:      # :218
            imp = i1                                           # :219
            overlay_image = i2                                 # :220
    if overlay_image is imp:                                   # :223
        IJ.error("Add Image...",                               # :224
                 "Image to be added cannot be the same as\n\"" + imp.title + "\".")
        return                                                 # :225
    if overlay_image.width > imp.width and overlay_image.height > imp.height:   # :227
        IJ.error("Add Image...",                               # :228
                 "Image to be added cannnot be larger than\n\"" + imp.title + "\".")
        return                                                 # :229
    if create_image_roi and x == 0 and y == 0:                 # :231
        x = imp.width // 2 - overlay_image.width // 2          # :232
        y = imp.height // 2 - overlay_image.height // 2        # :233

    roi = image_roi.new(x, y, overlay_image.processor())       # :235
    roi.name = overlay_image.short_title()                     # :236, Roi.setName
    if opacity != 100:                                         # :237
        image_roi.set_opacity(roi, opacity / 100.0)            # :238
    image_roi.set_zero_transparent(roi, zero_transparent)      # :239
    if create_image_roi:                                       # :240
        imp.roi = roi                                          # :241, ImagePlus.setRoi
    else:
        set_position(imp, roi)                                 # :243
        overlay_list = imp.overlay                             # :244
        if overlay_list is None:                               # :245
            overlay_list = overlay_labels.create_overlay()     # :246
        overlay_list.append(roi)                               # :247, Overlay.add
        imp.set_overlay(overlay_list)                          # :248
        undo.Undo.setup(undo.OVERLAY_ADDITION, imp)            # :249


#: `:189`'s two literals, the dialog title either row gets. Named rather than inline for
#: `OVERLAY_ELEMENTS`' reason — `:189` is a single conditional expression carrying both, and
#: `tools/dialog_titles` and `line_citations` read a cited statement's strings against the
#: line it names.
ADD_IMAGE = "Add Image..."
CREATE_IMAGE_ROI = "Create Image ROI"


def list_():
    """OverlayCommands.list, OverlayCommands.java:418-423 — `Image > Overlay > List Elements`.

        ImagePlus imp = IJ.getImage();
        Overlay overlay = imp.getOverlay();
        if (overlay!=null)
            listRois(overlay.toArray());

    **`overlay.toArray()` is the identity here**, because ADR 0007 §6 makes an image's
    overlay a plain list of `Roi` and `Overlay.toArray` (`Overlay.java:154-157`) is
    `list.toArray(new Roi[list.size()])` — a copy of the backing `ArrayList`. The copy is not
    load-bearing: `list_rois` below reads the array and writes nothing back.

    **An image with no overlay reaches `listRois` not at all**, so the row opens no window —
    which is the one arm the effect reference could not have recorded, since ADR 0014's
    precondition gives every specimen `ovl=1:4,4,8,8`.

    Named `list_` for Python's builtin, which is the one name in this module that is not
    ij1's; `MENU_ROWS` keeps ij1's `"list"` argument and `run` dispatches on that.
    """
    imp = IJ.get_image()                                       # :419
    if imp is None:
        return
    overlay = imp.overlay                                      # :420
    if overlay is not None:                                    # :421
        list_rois(overlay)                                     # :422


def list_rois(rois):
    """OverlayCommands.listRois, OverlayCommands.java:425-474 — sixteen columns per element.

    A `ResultsTable` built from scratch, one row per non-null ROI, shown in a window titled
    for the current image. `docs/wayfinder/command-effects.tsv:243` is the cell and it is a
    **window** cell on both specimens: `wins=Results>Results|Overlay Elements of s.tif`, with
    no other key moving. The sixteen columns are not watched by that reference at all, which
    is why `docs/wayfinder/overlay-elements.md` grades them against ij1's source statement by
    statement instead.

    **`rt.show` at `:473` is the statement
    [#493](https://github.com/aseeber/PyFiji/issues/493) built** and it is the non-Results
    arm: the title is never `"Results"`, so `ResultsTable.show` looks the title up on the
    window registry and builds a `TextWindow` itself (`results_table.show`'s own account of
    the two arms). The row refused on *a displayed ResultsTable* until #493 and on
    `OverlayCommands.listRois` after it, because paying the window left sixteen columns of
    ROI introspection standing — see this module's header.

    FIVE THINGS IN THE LOOP THAT A READER WOULD GUESS WRONG
    ======================================================
    * **`showRowNumbers(true)` before any value** (`:428`), so the table carries the leading
      `" ,"` heading column. `ResultsTable.show` would set it anyway for an unset table
      (`:1074-1075`), and setting it here is what makes it survive a later `setPrecision`.
    * **The row index is `i`, not a running counter** (`:445`), and `i` walks the *array*.
      So a null element does not merely contribute no row — it leaves `Index` discontinuous,
      and `setValue(column, row, …)` with `row>counter` throws (`results_table._set_value`,
      `:576`). ij1 has the same hole; an overlay with a null in the middle is a state only
      `Overlay.remove` leaves and PyFiji's list has no null to leave.
    * **`Group` is a string and `0` becomes `"none"`** (`:438-440`), so that column is text
      for every ROI in a default overlay and a number for a grouped one. `Color` and `Fill`
      are `Colors.colorToString`, which answers the lower-case `"none"` for a null colour —
      three different columns spelling absence the same way, and none of them empty.
    * **`LWidth` is `IJ.d2s(strokeWidth, digits)` with `digits` chosen per ROI** (`:436-437`):
      zero decimals for an integral width and one for anything else, so a table of widths
      `0`, `1.5`, `2` renders `0`, `1.5`, `2` and not `0.0`, `1.5`, `2.0`. It is a **string**
      column for that reason — a float column would have one precision for the whole of it.
    * **`X` and `Y` are the bounding box's origin for nine of the eleven types** (`:457-459`)
      and the other two answer something else: a `PointRoi` gives its *rounded float* bounds
      (`:450-452`), which differs from `r.x` on a sub-pixel point, and an `Arrow` gives the
      **second** endpoint of its line (`:453-456`) — the tip, not the tail, not the box.

    * **The `Name` column shows the four characters `null` for an unnamed ROI**, which is not
      a guess: `getName()` is null, Java picks `setValue`'s `(String,int,String)` overload
      off the argument's *declared type* rather than its value, that overload stores the null
      in the parallel string list (`ResultsTable.java:607-625`), `getValueAsString` returns
      it unchanged (`:818`) and `sb.append` spells a null reference `null` (`:727`).
      `results_table.set_value` and `get_row_as_string` both gained the arm with this row —
      see their own notes — because `List Elements` on the recorded precondition's unnamed
      `4,4,8,8` rectangle is the first caller in the tree that can produce one.

    NOT TRANSCRIBED: nothing; all sixteen columns are here.
    """
    from pyfiji.ij1 import color_picker, results_table          # noqa: PLC0415
    from pyfiji.ij1.image_plus import java_round                # noqa: PLC0415
    from pyfiji.ij1.window_manager import WindowManager         # noqa: PLC0415

    imp = WindowManager.current_image                          # :426
    rt = results_table.ResultsTable()                          # :427
    rt.show_row_numbers(True)                                  # :428
    for i, roi in enumerate(rois):                             # :429
        if roi is None:                                        # :430-431
            continue
        r = roi.bounds_rect()                                  # :432
        color = color_picker.color_to_string(roi.stroke_color)  # :433
        fill = color_picker.color_to_string(roi.fill_color)    # :434
        stroke_width = roi.stroke_width                        # :435
        digits = 0 if stroke_width == int(stroke_width) else 1  # :436
        s_width = d2s(stroke_width, digits)                    # :437
        group = str(roi.group)                                 # :438
        if group == "0":                                       # :439-440
            group = "none"
        position = roi.position                                # :441
        c = roi.c_position()                                   # :442
        z = roi.z_position()                                   # :443
        t = roi.t_position()                                   # :444
        rt.set_value("Index", i, i)                            # :445
        rt.set_value("Name", i, roi.name)                      # :446
        rt.set_value("Type", i, roi.type_as_string())          # :447
        rt.set_value("Group", i, group)                        # :448
        if roi.type == roi_module.POINT:                       # :449
            bounds = roi.float_bounds()                        # :450
            rt.set_value("X", i, java_round(bounds[0]))        # :451
            rt.set_value("Y", i, java_round(bounds[1]))        # :452
        elif roi.subtype == roi_decoder.SUBTYPE_ARROW:         # :453
            # `Line.getPoints()` (Line.java:476-481) is a two-point `Polygon` of
            # `(int)Math.round` of each end, and `[1]` is the **second** — an arrow's tip.
            _, _, x2d, y2d = roi_module.line_ends(roi)         # :454
            rt.set_value("X", i, java_round(x2d))              # :455
            rt.set_value("Y", i, java_round(y2d))              # :456
        else:
            rt.set_value("X", i, r[0])                         # :458
            rt.set_value("Y", i, r[1])                         # :459
        rt.set_value("Width", i, r[2])                         # :461
        rt.set_value("Height", i, r[3])                        # :462
        rt.set_value("Points", i, roi.size())                  # :463
        rt.set_value("Color", i, color)                        # :464
        rt.set_value("Fill", i, fill)                          # :465
        rt.set_value("LWidth", i, s_width)                     # :466
        rt.set_value("Pos", i, position)                       # :467
        rt.set_value("C", i, c)                                # :468
        rt.set_value("Z", i, z)                                # :469
        rt.set_value("T", i, t)                                # :470
    title = f" of {imp.title}" if imp is not None else ""      # :472
    rt.show(OVERLAY_ELEMENTS + title)                          # :473


#: `java.awt.Color.cyan`, which `measure` paints a *measured* overlay element with at `:85`.
#: `(0, 255, 255)` is `java.awt.Color`'s own static and this port spells a colour as an RGB
#: triple (`image_roi.BLACK`'s arrangement); there is no `ij.util.Colors` here and this is the
#: only site in the class that names a literal colour.
CYAN = (0, 255, 255)

#: `IJ.wait(3000)` at `:92` — three seconds of the cyan fill being visible before `:93-94`
#: takes it off again. A constant rather than a literal because it is the whole of what the
#: `!IJ.isMacro()` arm costs, and because `docs/wayfinder/measure-overlay.md` reads the
#: reference's `ms_a=0` as the evidence that the recorded run did **not** take it.
FLASH_MILLIS = 3000


def _java_int(value) -> int:
    """`(int)` on one `double` — `float_processor.java_int`'s scalar door.

    That function takes and returns arrays, because every other caller in this tree is a
    pixel loop; `measure` casts two scalars and needs the same three arms, NaN to zero most
    of all.
    """
    from pyfiji.ij1 import float_processor                     # noqa: PLC0415

    return int(float_processor.java_int(value))


def measure():
    """OverlayCommands.measure, OverlayCommands.java:55-97 — `Image > Overlay > Measure
    Overlay`, and **a row whose whole cell is a guard answering false**
    ([#518](https://github.com/aseeber/PyFiji/issues/518)).

    `docs/wayfinder/command-effects.tsv:246` is `-` on both specimens with `ms_a=0` and
    `ms_b=1`, and both halves of that are load-bearing:

      * `-` is `:83`'s containment test rejecting the overlay's only element. `roi0` is the
        precondition's `32,32,16,16` rectangle, which `isArea()` so it survives `:66-67`; the
        one overlay element is `4,4,8,8`, whose `CENTROID` statistics come out
        `xCentroid=yCentroid=8.0`; and `roi0.contains(8,8)` is false because the two
        rectangles are disjoint by construction. So `IJ.run(imp,"Measure","")` at `:86` never
        runs and `rt`/`rtn`/`rthead` never move.
      * **`ms=0` is the evidence that `IJ.isMacro()` was true in the recorded run**, which is
        the only thing that keeps `:92`'s `IJ.wait(3000)` out of the cell. A run that reached
        it could not have come back in a millisecond. `macro_fork` files this row `no fork
        site` because no arm of it changes a watched key; that verdict and this reading agree
        and are about different questions.

        **The click door is not `executer.run`.** That function is `IJ.run(String)` and sets
        `macroRunning` for its duration (`IJ.java:324-327`), so both of this tree's usual
        drivers take `:91`'s macro arm. `Executer(label).run()` is the synchronous core a
        click reaches through `do_command`, and it sets nothing — which is what
        `tests/test_overlay_commands.py` drives the flash arm with.

    [#508](https://github.com/aseeber/PyFiji/issues/508) built `Analyze ▸ Measure` and
    **this row did not move**, because the guard above is upstream of it — which is how the
    row came to be filed on `ImageStatistics.getCentroid` rather than on the measurement.
    #518 built those four overrides (`image_statistics._get_centroid*`) and the guard is now
    evaluated rather than refused.

    THE MEASURING ARM IS BUILT TOO, AND IT IS NOT THE ARM THE REFERENCE TOOK
    =======================================================================
    `:86`'s `IJ.run(imp, "Measure", "")` is the **three-argument** `IJ.run(ImagePlus, String,
    String)`, which six modules of this tree still name as absent and which
    [#517](https://github.com/aseeber/PyFiji/issues/517) built as
    `executer.run_with_options(label, options, imp)`. So an overlay element whose centroid
    *does* fall inside the selection appends a row here, exactly as ij1 does — asserted in
    `tests/test_overlay_commands.py` by moving the element rather than by finding a reference
    cell, because `empty_cells.py:1094` records that **no cell exists for that arm**.

    NOT TRANSCRIBED, and both are behind ij1's own guards:

    * **`PointRoi.crop(roi0)`** at `:73`, the point arm. Reached only when an overlay element
      is a `PointRoi` *and* there is an area selection; ADR 0007 §6 declines the subclass tree
      and `ij1/roi.py` has the `POINT` type constant and no `crop`. The precondition's one
      element is a rectangle, so the disjunct is false rather than skipped — `add_selection`'s
      `_delete_after_add` is the same shape one method up.
    * **`imp.draw()`** at `:95`. `image_plus.draw` exists and is a repaint request;
      `ui/canvas.py` paints no overlay at all (`overlay_labels.py`'s reading), so the
      statement is made and there is nothing on a screen for it to move.

    **`ImageStatistics.getStatistics(ip, CENTROID, null)` is not
    `ImagePlus.getStatistics(CENTROID)`**, and the two differ in both arguments this port
    passes explicitly. ij1's call hands over `null` for the calibration where
    `image_plus.get_statistics` hands over the image's, and it reads the mask off the
    processor — which `ImagePlus.getProcessor` has just left **null**, because
    `ip.setRoi(Rectangle)` keeps a mask only while the sizes still match
    (`ImageProcessor.java:878-879`). So the rectangle here is the element's bounds and the
    mask is `None`, which is why a non-rectangular overlay element is measured by its
    *bounding box* on this path. `_centroid_grid`'s docstring is the other end of the same
    sentence.
    """
    from pyfiji.ij1 import executer, image_statistics, measurements    # noqa: PLC0415

    imp = IJ.get_image()                                       # :56
    if imp is None:                                            # :57-58
        return
    overlay = imp.overlay                                      # :59
    if overlay is None:                                        # :60-63
        IJ.error("Overlay required")                           # :61
        return                                                 # :62
    roi0 = imp.roi                                             # :64
    roi1 = roi0                                                # :65
    if roi0 is not None and not roi0.is_area():                # :66-67
        roi0 = None
    is_points = False                                          # :68
    for i in range(len(overlay)):                              # :69, overlay.size()
        roi = overlay[i].clone()                               # :70, overlay.get(i)
        if roi0 is not None and roi.type == roi_module.POINT:  # :71
            # `:72-75`. `isPoints` is set before the raise because a reader should see which
            # statement of ij1's the walk stopped at, not the one before it.
            is_points = True                                   # :72
            raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED['points']} yet")  # :73
        imp.roi = roi                                          # :77, imp.setRoi(roi)
        stats = None                                           # :78
        if roi0 is not None:                                   # :79
            # `:80`'s `imp.getProcessor()`, whose own `:972-975` sets the processor's
            # rectangle to the selection's bounds **when the selection is an area** and
            # resets it to the whole plane when it is not. Spelled here because `Plane`
            # carries no rectangle and `image_plus.processor` names that as untranscribed.
            rect = roi.bounds_rect() if roi.is_area() else None
            stats = image_statistics.get_statistics(           # :81
                imp.processor(), measurements.CENTROID, None, rect, None)
        # `(int)stats.xCentroid` is Java's narrowing cast and not Python's `int()`: an
        # overlay element that clips to nothing gives `count==0`, a NaN centroid, and
        # `(int)NaN == 0` where `int(float("nan"))` raises. `float_processor.java_int` is
        # that cast and the arm is reachable — an element wholly outside the image.
        if stats is None or roi0.contains(_java_int(stats.x_centroid),  # :83
                                          _java_int(stats.y_centroid)):
            if stats is not None:                              # :84
                roi.set_fill_color(CYAN)                       # :85
            executer.run_with_options("Measure", "", imp)      # :86
    imp.roi = roi1                                             # :90
    if roi0 is not None and not IJ.is_macro() and not is_points:       # :91
        IJ.wait(FLASH_MILLIS)                                  # :92
        for element in overlay:                                # :93-94
            element.set_fill_color(None)
        imp.draw()                                             # :95


def flatten():
    """OverlayCommands.flatten, OverlayCommands.java:309-346 — `Image ▸ Overlay ▸ Flatten`.

    Four exits and one of them is the row: a point selection on a stack short-circuits at
    `:312-317`, an RGB image with nothing on it is an error box, `DOES_STACKS` goes to
    `flattenStack`, and everything else is `imp.flatten()` renamed, shown, and recorded.

    **The measured cell is the last of the four** and its specimen is a 17-slice stack
    driven under macro options, so `IJ.setupDialog`'s `macroOptions!=null` arm at
    `IJ.java:1262-1266` returns the flags unchanged -- `DOES_STACKS` is not set, the stack
    arm is not taken, and `ImagePlus.flatten`'s own `crop("whole-slice")` is what reduces
    the 17 planes to one. `docs/wayfinder/command-effects.tsv:244` records exactly that:
    `img.n=17>1` in, `img.n=1` out, `img.bd=8>24`, and a third window called `s-1.tif`
    rather than `Flat_s.tif`, because `:341` renames it through
    `WindowManager.getUniqueName`.

    `flattenStack` (`:349-351`) is the arm a **click** on a stack takes, and it is
    `ImagePlus.flattenStack` -- a second method, not this one's loop. It is named and not
    built: `setup_dialog` refuses one statement earlier for a click on a stack anyway, so
    the arm is unreachable from either door PyFiji has.

    `Recorder.recordCall` (`:343-344`) is not transcribed; PyFiji has no macro recorder,
    which eight other modules also record.
    """
    from pyfiji.ij1 import plugin_filter
    from pyfiji.ij1.window_manager import WindowManager         # noqa: PLC0415

    imp = IJ.get_image()                                       # :310
    if imp is None:
        return
    roi = imp.roi                                              # :311
    if imp.stack_size() > 1 and roi is not None and roi.type == roi_module.POINT:
        _show_flattened(imp)                                   # :313-316
        return                                                 # :316
    overlay = imp.overlay                                      # :318
    roi_manager_overlay = None                                 # :319
    ic = imp.get_canvas()                                      # :320
    if ic is not None:                                         # :321-322
        roi_manager_overlay = ic.show_all_list
    if (imp.bit_depth() == 24 and not overlay and imp.roi is None       # :323
            and roi_manager_overlay is None and not imp.composite
            and not IJ.macro_running()):
        IJ.error("Flatten",                                    # :324
                 "Overlay or selection required to flatten RGB image")
        return                                                 # :325
    flags = setup_dialog(imp, 0)                               # :327
    if flags == plugin_filter.DONE:                            # :328-329
        return
    if (flags & plugin_filter.DOES_STACKS) and not (imp.composite and not overlay):
        if not overlay and roi_manager_overlay is None and not imp.composite:
            IJ.error("Flatten", "Overlay or multi-channel image required")   # :333
            return                                             # :334
        raise NotTranscribed(                                  # :336
            "ImagePlus.flattenStack (ImagePlus.java:3252-3283) walks the stack and writes "
            "the flattened planes back into the image it was given, where flatten() "
            "returns a new one -- a second method and not a loop over the first, which is "
            "why mechanism_reach.SITES seeds ImagePlus.flatten with both. Unreachable "
            "from either PyFiji door: a click on a stack stops in IJ.setup_dialog one "
            "statement earlier, and a macro drive takes the macroOptions arm that never "
            "sets DOES_STACKS")
    _show_flattened(imp)                                       # :339-342


def _show_flattened(imp):
    """`:313-315` and `:339-342`, which are the same three statements twice.

    ij1 spells them out in both arms; here they are one function because the duplication
    is the only difference and a second copy is a second place for the rename to drift.
    """
    from pyfiji.ij1.window_manager import WindowManager         # noqa: PLC0415

    imp2 = imp.flatten()                                       # :339
    imp2.set_title(WindowManager.get_unique_name(imp.title))   # :340
    imp2.show()                                                # :341


def from_roi_manager():
    """OverlayCommands.fromRoiManager, OverlayCommands.java:354-368 — `Image > Overlay >
    From ROI Manager`.

        ImagePlus imp = IJ.getImage();
        RoiManager rm = RoiManager.getInstance2();
        if (rm==null) { IJ.error("ROI Manager is not open"); return; }
        Roi[] rois = rm.getRoisAsArray();
        if (rois.length==0) { IJ.error("ROI Manager is empty"); return; }
        rm.moveRoisToOverlay(imp);
        imp.deleteRoi();

    **The committed cell is the first error arm and not the move**
    (`command-effects.tsv:239`, `THREW` on both specimens with
    `log=(Fiji Is Just) ImageJ: ROI Manager is not open` and
    `threw=java.lang.RuntimeException: Macro canceled`). `tools/command_effects.js` opens no
    manager before driving this row, so `getInstance2()` is null and ij1 answers its own
    refusal — which is why this row's reference is reproducible without a window at all, and
    why a reader who priced it by `moveRoisToOverlay` priced the arm the sweep never took.
    [#518](https://github.com/aseeber/PyFiji/issues/518) re-read the cell and found the same
    thing; what #537 adds is the other three statements.

    **`IJ.error` with one argument aborts whatever is running**, which is the `threw` term:
    `IJ.java:823-829`'s wrapper calls the two-argument body and then `Macro.abort()` itself.
    `ij1/ij.py`'s `error` docstring is where that reading was corrected, and this is one of
    the sites it was corrected against.

    The two errors are **not** the same shape as `RoiManager.error:2050-2054`, which puts up
    a `MessageDialog` parented on the manager; these are `IJ.error`'s, parented on the main
    window, and ij1 spells them differently here on purpose.
    """
    imp = IJ.get_image()                                        # :355
    if imp is None:
        # `IJ.getImage()` exits the JVM in ij1 where PyFiji answers `None`, so every caller
        # in this module carries this guard; see `toggle`.
        return
    rm = roi_manager.get_instance2()                            # :356
    if rm is None:                                              # :357
        IJ.error("ROI Manager is not open")                     # :358
        return                                                  # :359
    rois = rm.get_rois_as_array()                               # :361
    if len(rois) == 0:                                          # :362
        IJ.error("ROI Manager is empty")                        # :363
        return                                                  # :364
    rm.move_rois_to_overlay(imp)                                # :366
    imp.delete_roi()                                            # :367


def to_roi_manager():
    """OverlayCommands.toRoiManager, OverlayCommands.java:370-384 — `Image > Overlay > To
    ROI Manager`, and it **opens the window** when there is none.

        ImagePlus imp = IJ.getImage();
        Overlay overlay = imp.getOverlay();
        if (overlay==null) { IJ.error("Overlay required"); return; }
        RoiManager rm = RoiManager.getInstance2();
        if (rm==null) rm = new RoiManager();
        if (overlay.size()>=4 && overlay.get(3).getPosition()!=0)
            Prefs.showAllSliceOnly = true;
        rm.setOverlay(overlay);
        imp.setOverlay(null);

    `command-effects.tsv:240` is the cell and three of its keys move:

        roiman=none>1; img.roi=0:32,32,16,16>none; img.ovl=1;0:4,4,8,8>none

    `roiman` is the manager's count, so the window went up and took the overlay's one ROI.
    **`img.roi` is the surprise**: nothing in this method touches the selection, and what
    deletes it is three calls down — `RoiManager.setOverlay:2912`'s `setEditMode(null,true)`
    reaches `showAll(LABELS)` reaches `imp.deleteRoi()` at `RoiManager.java:2003`. `img.ovl`
    is the last statement here.

    **`new RoiManager()` is a constructor and PyFiji's door is `run`**, so `:378-379` is two
    statements rather than one; `roi_manager.get_roi_manager` is the same pair under ij1's
    own name and is not what this row calls, because ij1 does not call it either.

    `Prefs.showAllSliceOnly` (`:381`) is a named absence: `ij1/prefs.py` has no such key, and
    the guard that writes it reads `overlay.get(3)`, so an overlay of fewer than four ROIs
    never reaches it. The reference's overlay has one.
    """
    imp = IJ.get_image()                                        # :371
    if imp is None:
        return
    overlay = imp.overlay                                       # :372
    if overlay is None:                                         # :373
        IJ.error("Overlay required")                            # :374
        return                                                  # :375
    rm = roi_manager.get_instance2()                            # :377
    if rm is None:                                              # :378
        rm = roi_manager.RoiManager()                           # :379
        rm.run("")
    if len(overlay) >= 4 and overlay[3].position != 0:          # :380
        raise NotTranscribed(                                   # :381
            "PyFiji has no Prefs.showAllSliceOnly, the preference To ROI Manager sets when "
            "the overlay it is handed carries per-slice positions (OverlayCommands.java:381) "
            "yet")
    rm.set_overlay(overlay)                                     # :382
    imp.set_overlay(None)                                       # :383


class OverlayCommands:
    """`ij.plugin.OverlayCommands`, the `PlugIn` — OverlayCommands.java:16-53."""

    def run(self, arg):
        """OverlayCommands.run, OverlayCommands.java:26-53 — thirteen arms, nine built.

        **The ladder has no `else`**, so an argument none of the thirteen matches does
        nothing at all in ij1 -- the shape `clipboard.Clipboard.run` found on `spaste`. Here
        the terminal raise names it, because every unbuilt argument refuses at the row
        (`MENU_GAPS`) and so cannot reach this method: a fourteenth argument arriving here
        would be a registry defect and not an ij1 behaviour.

        **The count in the first line has been wrong once** and is derived rather than
        counted now: `test_the_built_arms_are_the_ladders_arms_minus_MENU_GAPS` reads the
        ladder out of the pinned source and compares it with `MENU_ROWS` and `MENU_GAPS`. It
        said *five* from #288 until [#518](https://github.com/aseeber/PyFiji/issues/518),
        and #493 and #519 had each added arms without moving it -- a number in a docstring
        with nothing deriving it, which is `CLAUDE.md`'s own warning arriving inside this
        module.

        `image` and `image-roi` are two arms into one method (`addImage(false)` and
        `addImage(true)`), which is why the class has thirteen rows and twelve bodies.
        """
        if arg == "add":                                       # :27-28
            add_selection()
        elif arg == "image":                                   # :29-30
            add_image(False)
        elif arg == "image-roi":                               # :31-32
            add_image(True)
        elif arg == "list":                                    # :47-48
            list_()
        elif arg == "hide":                                    # :35-36
            hide()
        elif arg == "show":                                    # :37-38
            show()
        elif arg == "remove":                                  # :39-40
            remove()
        elif arg == "toggle":                                  # :41-42
            toggle()
        elif arg == "measure":                                 # :49-50
            measure()
        # `:33-34`, and this comment read `:43-44` from #519 until
        # [#537](https://github.com/aseeber/PyFiji/issues/537) — which are `from`'s lines, two
        # arms below. Nothing could tell: the ladder's keys are the arguments and a
        # mis-pointed comment changes no behaviour and no test, which is `MENU_ROWS`'
        # `overlay09` note three screens down. What found it is that the arm it was pointing
        # at got built and the two citations collided.
        elif arg == "flatten":                                 # :33-34
            flatten()
        elif arg == "from":                                    # :43-44
            from_roi_manager()
        elif arg == "to":                                      # :45-46
            to_roi_manager()
        else:
            raise NotTranscribed(
                f"ij.plugin.OverlayCommands has no built arm for {arg!r}. ij1's ladder "
                f"(OverlayCommands.java:26-53) tests thirteen arguments and PyFiji builds "
                f"ten; the other three refuse at the row rather than here, so this raise "
                f"is reachable only from an argument ij1 has no arm for either -- and ij1's "
                f"ladder has no else, so its answer to one is silence")


#: The five rows a click runs, `label -> argument`. Every label is an `IJ_Props.txt` value
#: with its accelerator stripped by `Menus`: `overlay01` is `"Add Selection...[b]"` and the
#: command-table key has no bracket, which is `clipboard.MENU_ROWS`' note on `[V]`.
#:
#: `<roipopup> > Add to Overlay` is **not** a sixth entry. A popup item's label is not its
#: command -- `ImageCanvas.addPopupItem("Add to Overlay", "Add Selection...")` -- so the row
#: is answered by the entry above it, which `tests/test_main_window.py:414-425` already
#: asserts in both directions.
MENU_ROWS = {
    "Add Selection...": "add",                                 # overlay01, Ctrl+B
    "Add Image...": "image",                                   # overlay02
    "Hide Overlay": "hide",                                    # overlay03
    "Show Overlay": "show",                                    # overlay04
    "Remove Overlay": "remove",                                # overlay07
    "Toggle Overlay": "toggle",                                # overlay08
    # `overlay09` and not `overlay10`, which is `Flatten[F]`. #519 wrote the wrong key here
    # and nothing could tell: the comment is a pointer into `IJ_Props.txt` and the dict's own
    # keys are the labels, so a mis-pointed comment changes no behaviour and no test.
    "List Elements": "list",                                   # overlay09
    "Measure Overlay": "measure",                              # overlay12
    # `overlay10`, and the bracket is the accelerator `Menus` strips: `IJ_Props.txt` spells
    # it `Flatten[F]`, so the command-table key is the bare word.
    "Flatten": "flatten",                                      # overlay10, Ctrl+Shift+F
    # `Edit > Selection > Image to Selection...`, which is this class's one row outside
    # `Image > Overlay` and the second door into `add_image`.
    "Image to Selection...": "image-roi",
    # The two [#537](https://github.com/aseeber/PyFiji/issues/537) moved out of `MENU_GAPS`.
    # They are the only pair in this table whose argument reaches **another class's window**,
    # which is why their mechanism was `ij.plugin.frame.RoiManager` and not a method of this
    # one, and why they left together: one entry, two rows, and the bet #288 made on them
    # being one thing settled the way `ij.gui.ImageRoi`'s did.
    "From ROI Manager": "from",                                # overlay05
    "To ROI Manager": "to",                                    # overlay06
}

MENU_COMMAND = OverlayCommands

#: All five of `MENU_ROWS`, for `clipboard.BUILT_LABELS`' reason: the rows this class does
#: not run are in `MENU_GAPS` and not in `MENU_ROWS`, so there is nothing to exclude.
#:
#: **`Add Selection...` carries two refusals inside it and is still built** -- the alt arm's
#: `RoiProperties` and `_delete_after_add`'s composite gate. The rule
#: `executer.ROW_DECLARATIONS` states is that what puts a label here is that the click the
#: reference recorded completes, and it does: `command-effects.tsv:235`'s selection is a
#: rectangle, so neither refusal is on its path.
#: **`From ROI Manager`'s cell is an error and the label is still here**
#: ([#537](https://github.com/aseeber/PyFiji/issues/537)), which is the sharpest case that
#: rule has had: `command-effects.tsv:239` is `THREW`, and what threw is `IJ.error("ROI
#: Manager is not open")` aborting the macro the sweep drove the row with. The click
#: completes — it logs and returns — so the label belongs here, and a row whose reference is
#: ij1's own refusal is a row that runs.
BUILT_LABELS = ("Add Selection...", "Add Image...", "Hide Overlay", "Show Overlay",
                "Remove Overlay", "Toggle Overlay", "List Elements", "Measure Overlay",
                "Image to Selection...", "Flatten", "From ROI Manager", "To ROI Manager")

#: What each unbuilt thing is, `key -> mechanism`, and **it is not one entry per row**: two
#: of the three keys below are arms *inside* built rows and only `options` reaches
#: `MENU_GAPS`. Bare noun phrases, because
#: `NeedsMechanism.run` says *"PyFiji has no {arg} yet"* around them; indirected through
#: `NOT_TRANSCRIBED` so the click and any future macro door say the same words, which is
#: `simple_commands.MENU_GAPS`' arrangement. (It read `gel_analyzer.MENU_GAPS` until
#: [#509](https://github.com/aseeber/PyFiji/issues/509) emptied that table -- all seven of
#: its rows run -- while the arrangement it named survives there as `NOT_TRANSCRIBED`
#: alone, read by five arms and by no label.)
NOT_TRANSCRIBED = {
    # ~~`flatten`~~ IS RETIRED BY [#526](https://github.com/aseeber/PyFiji/issues/526). It
    # said *"ImagePlus.flatten, which paints the displayed image, its overlay and its
    # selection into an ARGB buffer through a flatteningCanvas (ImagePlus.java:3219-3237)"*,
    # and every clause of that was right about what was missing and wrong about what it
    # cost: the canvas is `image_canvas.paint`, eleven statements, and the expensive half
    # was deciding which shapes Java2D's antialiased rasteriser can be reproduced for. See
    # the module docstring's entry and `pyfiji/raster_painter.py`.
    # ~~`from`~~ AND ~~`to`~~ ARE RETIRED BY
    # [#537](https://github.com/aseeber/PyFiji/issues/537), **by building the window**, and
    # they are the first pair in this table to leave on one landing. They said
    # *"ij.plugin.frame.RoiManager, whose stored ROIs Image > Overlay > From ROI Manager
    # moves onto the image"* and *"...which Image > Overlay > To ROI Manager creates if
    # absent and hands the whole overlay to"*, and both were right about the class and one
    # notch off about the price: what the two rows needed was a list, two checkboxes and
    # nine of that class's hundred-odd methods, not 2,987 lines. `from`'s sentence also
    # recorded the thing that made it cheapest of the three — ij1 answers the row with
    # *"ROI Manager is not open"* whenever the window is closed, which is the whole of
    # `command-effects.tsv:239` — and that half of it was exactly right.
    # Both said *a displayed ResultsTable* until
    # [#493](https://github.com/aseeber/PyFiji/issues/493) built `ResultsTable.show`, and the
    # two rows did **not** fall together: the window was the whole of what `measure` was
    # waiting on besides its own row, and `list` has sixteen columns of its own above it.
    # **No class name appears in this sentence and that is deliberate**: three of the sixteen
    # columns are read through classes PyFiji already builds, and `claim_audit`'s rule is that
    # a refusal naming a built class is a claim the code has retired. `event_listener`'s
    # precedent applies -- name the *method*, which is what the row waits on.
    "list": ("OverlayCommands.listRois, the sixteen columns Image > Overlay > List Elements "
             "reads off each overlay ROI -- its type as a string, its stroke and fill as "
             "colour names, its group, its size and its four positions, with two selection "
             "kinds answering X and Y differently from the bounding rectangle "
             "(OverlayCommands.java:425-474). The window it shows them in is built: "
             "rt.show(\"Overlay Elements\"+title) at :473 is ResultsTable.show's non-Results "
             "arm, which #493 landed"),
    # ~~`measure`~~ named `ImageStatistics.getCentroid` from
    # [#508](https://github.com/aseeber/PyFiji/issues/508) until
    # [#518](https://github.com/aseeber/PyFiji/issues/518) built it. The four overrides are
    # `image_statistics._get_centroid`, `_get_centroid_byte`, `_get_centroid_short` and
    # `_get_centroid_float`, and the sentence's own reading survived the landing exactly:
    # `:83` is the whole of the row's cell, the centroid is its input, and the row's measured
    # `-` is that guard answering false. The one thing it did not say is what the *other* arm
    # costs, and the answer is nothing -- `:86`'s three-argument `IJ.run` was built by #517
    # two tickets earlier, so paying the centroid paid the arm the reference never took as
    # well.
    #
    # **What replaced it is not this row's mechanism**: `points` below is inside the built
    # row, behind a guard ij1's own precondition makes false, which is the same shape
    # `_delete_after_add`'s composite gate keeps and not a `MENU_GAPS` entry.
    "points": ("PointRoi.crop, which measure() calls at OverlayCommands.java:73 to clip an "
               "overlay point set to the area selection before measuring it "
               "(PointRoi.java:990-999). ADR 0007 section 6 declines the Roi subclass "
               "tree, so ij1/roi.py has the POINT type constant and no crop; the arm is "
               "reached only by an overlay element that is a point set with an area "
               "selection in place, which no recorded precondition has"),
    # **The name stays `ij.gui.RoiProperties` and the sentence says what the name does not**
    # ([#519](https://github.com/aseeber/PyFiji/issues/519)): the dialog is first on the path
    # and is genuinely 456 lines, but *paying it alone would not move this row's cell*, and
    # the measurement says so. `image-census.pristine.a.tsv`'s `Overlay Options...` row moves
    # exactly two terms -- `drawlabels 1>0` and `ovllab lnb>lnB` -- and they are
    # `Analyzer.drawLabels(false)` and `overlay.drawBackgrounds(true)` at
    # `RoiProperties.java:245-246`. The first is `analyzer.draw_labels`, which PyFiji has;
    # the second is one of the five properties ADR 0007 section 6 declines, which is
    # `Image > Overlay > Labels...`' mechanism one row down this table.
    #
    # So **two labels, two mechanism names, one ADR decision underneath both**, and that is a
    # fact about the queue rather than about either row: a reader ranking
    # `ij.gui.RoiProperties` by its line count would price a dialog and buy a cell that does
    # not move. `overlay_labels.py` is where the ruling the human owes belongs.
    "options": ("ij.gui.RoiProperties, the stroke, fill, group, name and position dialog "
                "that Image > Overlay > Overlay Options... opens over this class's "
                "defaultRoi (OverlayCommands.java:413). Its Overlay Options title adds four "
                "overlay-wide checkboxes, and the two statements that decide the row's "
                "measured cell are behind them: Analyzer.drawLabels(false) and "
                "overlay.drawBackgrounds(true) at RoiProperties.java:245-246. The second is "
                "an overlay label property ADR 0007 section 6 declines, so building this "
                "dialog would leave the cell where it is -- see ij1/overlay_labels.py"),
}

#: **One row, where #288 left three and #519 left three.** The two that went are the pair
#: [#537](https://github.com/aseeber/PyFiji/issues/537) built, and what is left is the one
#: whose mechanism is a dialog rather than a window — see `NOT_TRANSCRIBED["options"]` and
#: the reading above it about why paying it would move no cell.
MENU_GAPS = {
    "Overlay Options...": NOT_TRANSCRIBED["options"],
}
