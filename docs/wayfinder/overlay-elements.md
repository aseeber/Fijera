# `Image ▸ Overlay`'s last three transcribable rows, and a count nothing records

[#519](https://github.com/aseeber/PyFiji/issues/519). Three labels left the mechanism queue
— `Add Image...`, `Edit ▸ Selection ▸ Image to Selection...` and `List Elements` — on two
mechanism names, `ij.gui.ImageRoi` and `OverlayCommands.listRois`. Two labels stayed, and
the finding is about *them*: the measurement says the two that remain are one architectural
decision apart rather than two mechanisms apart.

    label                   arg         was                           now
    Add Image...            image       ij.gui.ImageRoi               runs
    Image to Selection...   image-roi   ij.gui.ImageRoi               runs
    List Elements           list        OverlayCommands.listRois      runs
    ---- and the two that stay ----
    Measure Overlay         measure     ImageStatistics.getCentroid   unchanged (#518a)
    Overlay Options...      options     ij.gui.RoiProperties          unchanged, re-read

## The split that was right about the rows and wrong about the size

[#493](https://github.com/aseeber/PyFiji/issues/493) built `ResultsTable.show` and dissolved
the mechanism `a displayed ResultsTable` into six names. Its reading of this class was that
`List Elements` and `Measure Overlay` were **not** one gap, which was correct — they still
are not — and that what was left under `listRois` was *"sixteen columns of ROI
introspection this module has none of"*, which was also correct as a description.

What neither that ticket nor `mechanism_reach`'s six readings could say is **how big the
sixteen columns were**. They are:

* `Roi.getTypeAsString` (`Roi.java:2333-2359`), a switch whose five `instanceof` arms are
  five `roi_decoder` subtypes — `roi.type_as_string`, one method;
* two `ResultsTable` statements a **null ROI name** reaches, and nothing else;
* `Colors.colorToString`, `IJ.d2s`, `ResultsTable.setValue`, `showRowNumbers` and `show`,
  all of which PyFiji already had.

So of the five names #493 produced, the last to be paid was the smallest, and the order they
were paid in ran from largest to smallest with nothing recording it. `mechanism_reach`'s
`SITES` entry for `listRois` was one method; the four #516 paid were one method each; the
six readings were indistinguishable. **A site set says where a gap is and has no term at all
for how big it is.** That is written into `mechanism_reach.DIGEST`'s ledger rather than only
here, because the ranking that file feeds is where a reader would be misled by it.

## `ImageRoi` is a subtype, not a subclass, and the ticket body said otherwise

#519's body asked for *"`ImageRoi` built as a `Roi` subclass"* and cited ADR 0007 §6 as
listing it *"among the planned subclasses"*. **The ADR says the opposite.** Its #152
addendum is a `super_class` walk over `ij-1.54p.jar` finding eleven `Roi` subclasses, of
which `ImageRoi` is the first named, and the decision it supports is to decline the tree
entire: a PyFiji `Roi` is a value object carrying a `type` constant and a `subtype` word.

Built the ADR's way, `ij1/image_roi.py` is a module of functions over three new fields —
`processor`, `opacity`, `zero_transparent` — plus `angle`, which ij1 declares twice
(`ImageRoi.java:15` and `TextRoi.java:32`) and which the value object already carried for
the second, since no `Roi` can be both. All four are keyed by `roi_decoder.SUBTYPE_IMAGE`.
That is not the smaller thing: every site in the tree
that asks *is this an `ImageRoi`* was **already written as a subtype test**, because the
decoder and the encoder had refused the subtype since #123 —

    Roi.getTypeAsString        :2352-2353   instanceof ImageRoi   -> SUBTYPE_IMAGE
    OverlayCommands:402        the fourth   instanceof ImageRoi   -> image_roi.is_image_roi
    roi_decoder                _REFUSED_SUBTYPE[SUBTYPE_IMAGE]
    roi_encoder                _REFUSED_SUBTYPE[SUBTYPE_IMAGE]

— and a Python subclass would have left all four reading a field they do not read.

## The two cells are opposite shapes and the pair is the evidence

`Add Image...` (`command-effects.tsv:236`) is
`undo=1>7; img.ovl=1;0:4,4,8,8>2;0:4,4,8,8;0:32,32,16,16` on both specimens, **character for
character `Add Selection...`'s** (`:235`). That is not a coincidence and it is not a defect
in the reference: `command_survey.precondition`'s second window is a 16×16 `second` and its
selection is `32,32,16,16`, so `OverlayCommands.java:176-179` puts the added image exactly
where the rectangle was, and `getType()` is `RECTANGLE` for both.

`Image to Selection...` (`:125`) is `-` on both — the row replaces that rectangle with an
`ImageRoi` of the same box and the same reported type, so the `img.roi` key cannot see the
substitution at all. The census can: `image-census.pristine.a.tsv` records the selection's
**class name** beside its box, and its `roi` column moves

    0:32,32,16,16/Roi/name=null/…/stroke=null  >  0:32,32,16,16/ImageRoi/name=second/…/stroke=0xff000000

with the census's own note saying why the other reference is blind — *"installs an ImageRoi
typed RECTANGLE (ImageRoi.java:27-28), so roi0 is blind"*. **This is the one row of the
class with two committed references that disagree about whether anything happened, and both
are right**: one watches `getType()`, the other watches `getClass().getSimpleName()`.

The pair is worth more than either half. A build that forgot to install the selection passes
the empty cell; a build that put the image in the overlay instead passes nothing.

## What the macro arm pins, and why both rows land while the compositing does not

`OverlayCommands.addImage:190-193` is `if (IJ.isMacro()) { opacity = 100; zeroTransparent =
false; }`, and the effect sweep gives every row a non-empty options string
(`command_effects.js:517`). So both cells were taken with the two statics pinned, which makes

* `:237`'s `opacity!=100` **false** — `ImageRoi.setOpacity`'s `AlphaComposite` is never built;
* `:239`'s `setZeroTransparent(false)` reach `ImageRoi.java:97`'s guard **false** — the
  `DirectColorModel` walk is never entered.

Both are refused in `ij1/image_roi.py` behind ij1's own guards, and that is the honest
shape rather than a carve-out: the guards are transcribed, the bodies are named, and on
every path either row takes neither guard is true. `port_barrier`'s ledger records the
consequence, which is that this landing added **four refusing `def`s while three rows
started running**, and that two of the four sit at lines no row reaches.

## The file side does not close, and the reason is not this class

`roi_decoder` refused `SUBTYPE_IMAGE` as *"reads an embedded image, not a shape"*. The
embedded image is a **TIFF**: `RoiDecoder.getImageRoi:501` is `new
Opener().deserialize(bytes)`, and `Opener.java:1081-1096` wraps the array in a
`ByteArrayInputStream`, builds a `TiffDecoder` over it, calls **`getTiffInfo`** and opens
`info[0]` through `FileOpener` — which [#510](https://github.com/aseeber/PyFiji/issues/510)
built. `TiffDecoder.getTiffInfo` is `command_survey.MECHANISM_NAMES`' own entry, gating
`File ▸ Import ▸ TIFF Virtual Stack...`, and is
[#518](https://github.com/aseeber/PyFiji/issues/518)(d)'s row.

So the subtype **re-files onto `Opener.deserialize`** rather than closing. The same move on
the way out: `roi_encoder`'s entry re-aims onto `FileSaver.serialize`, the byte-array writer
that is `deserialize`'s pair and the one `FileSaver` door `ij1/file_saver.py` has no writer
for. Both tables stopped naming a class the port has, which is `claim_audit`'s rule, and
both now name the call under it.

## The ruling that is the human's, with the scope the ticket had one row short

#519 was told not to decide ADR 0007 §6 and did not. What it did take is the measurement,
and the measurement moves the scope:

**`Image ▸ Overlay ▸ Overlay Options...` is gated by the same ADR decision as
`Image ▸ Overlay ▸ Labels...`.** It is filed behind `ij.gui.RoiProperties`, a 456-line
dialog genuinely first on its path, and the name stays — but its *whole measured cell* is
two statements below that dialog. `image-census.pristine.a.tsv`'s row moves `drawlabels 1>0`
and `ovllab lnb>lnB` and nothing else, and those are

    RoiProperties.java:245   Analyzer.drawLabels(labels)      -> analyzer.draw_labels, which PyFiji has
    RoiProperties.java:246   overlay.drawBackgrounds(true)    -> one of ADR 0007 §6's five

inside an `if (overlay!=null)` that ADR 0014's precondition always satisfies. **Building
`RoiProperties` whole would leave both terms where they are.** `ij1/overlay_labels.py`
carries the priced account of what moving §6 would involve; nothing here recommends it, and
the row keeps refusing by its current name.

That is a shape worth naming on its own: **a mechanism can be first on a row's path, be
genuinely absent, and still not be what the row's cell is made of.** #493's split needed
exactly that distinction and did not have it.
