"""TRANSCRIPTION — ij/plugin/Orthogonal_Views.java, and `Image ▸ Stacks ▸ Orthogonal Views`.

A thousand and thirty-three lines of ij1, **fifty-three** method declarations under fifty-two
names — `run` is two of them, once for `PlugIn` and once for `Runnable` — and **twenty-six**
of those are listener callbacks the class exists to receive. The row stops on the statement
that subscribes to them, eight statements before the stack it would project is read. (Both
counts are derived by `tests/test_orthogonal_views.py::
test_the_class_is_mostly_callbacks_and_the_row_refuses_before_any_of_them_can_fire`, never
hand-counted.) For
[#375](https://github.com/aseeber/PyFiji/issues/375); findings in
`docs/wayfinder/orthogonal-views-rows.md`.

    run(arg)                   twenty statements, and the last two are the window   :59-132
    getStack()                 one arm per hyperstack, and this row reaches one    :134-166
    addListeners(canvas)       **seven registries in eight lines**                 :168-177
    calibrate()                twelve unconditional writes, and two forks          :179-211
    createProcessors(is)       four `instanceof` arms, each forked on rotateYZ     :357-404
    updateXZView(p, is)        one `System.arraycopy` per slice, four typed arms   :406-465
    updateYZView(p, is)        the rotateYZ arm, reversed in z and then flipped    :467-516
    updateZYView(p, is)        the other one, which never reads flipXZ at all      :518-565
    updateViews(p, is)         two resizes, two setProcessors, and the display     :246-315
    drawCross(imp, p, path)    two moveTo/lineTo pairs                             :568-577
    setOverlay(imp, path)      `new ShapeRoi(path)` — the **second** mechanism     :773-783
    updateCrosses(x,y,a,b)     the same cross on three images, at three origins    :785-813
    exec()                     the worker thread's body, and the only caller of    :729-771
                               updateViews
    arrangeWindows(sticky)     two 2.5-second waits and a setSlice                 :317-351
    updateMagnification(x,y)   two zoom loops per output canvas                    :213-244
    dispose()                  the mirror of addListeners, plus two closes         :579-640

THE REFUSAL IS A LISTENER REGISTRY AND IT IS REACHED BEFORE THE FIRST PIXEL
===========================================================================

`run:110` is `addListeners(canvas)`, and `addListeners:168-177` is eight statements that
subscribe this one object to **eight** registries — the count read `seven` here and in
`NOT_TRANSCRIBED_SENTENCE` until [#538](https://github.com/aseeber/PyFiji/issues/538), which
had to count them to know which it had paid; the class implements twelve interfaces
(`:21-22`) and subscribes to eight of them, and neither number is seven:

    canvas.addMouseListener(this);          canvas.addMouseMotionListener(this);
    canvas.addKeyListener(this);            win.addWindowListener(this);
    win.addMouseWheelListener(this);        win.addFocusListener(this);
    ImagePlus.addImageListener(this);       Executer.addCommandListener(this);

**#538 built the bottom row and nothing else, and that is the useful split rather than an
arbitrary one.** `ImagePlus.addImageListener` and `Executer.addCommandListener` are ij1's own
registries, on ij1 classes this port transcribes; the six above them are
`java.awt.Component`'s and `java.awt.Window`'s, installed on ij1's side by
`ImageCanvas.<init>:105-107` and `ImageWindow.<init>:95-101` and delivered by AWT's event
loop. So this row still refuses on `a listener registry` and the registries it waits on are a
disjoint set from the ones it waited on before: **a mechanism name can outlive every one of
its sites**, which is what `mechanism_reach.SITES` records for this entry.

**The class's own first sentence is why the registries are not decoration.** ij1's javadoc
opens *"This plugin projects **dynamically** orthogonal XZ and YZ views of a stack"*, and the
dynamism is the eight subscriptions: `mouseDragged` moves the crosshair, `mouseWheelMoved`
steps it, `imageUpdated` re-reads the display range, `commandExecuting` intercepts `In`, `Out`
and `Flip Vertically` before ij1 runs them, and `windowActivated`/`focusGained`/`focusLost`
keep the three windows stuck together. Two of those eight can now be served and six cannot;
a click that registered one object eight times and heard two of them would still be #141's
eleven-row defect for the six, which is why the row refuses rather than runs deaf.

**Paying it alone would not make this row faithful**, and that is said here rather than left
to be discovered by whoever pays it. `setOverlay:777` is `Roi roi = new ShapeRoi(path)`, and
that statement **stopped being a second mechanism** at
[#548](https://github.com/aseeber/PyFiji/issues/548): `ij1/shape_roi.new` is that
constructor, built for `Analyze ▸ Tools ▸ Grid...` and reached from here by the same
`GeneralPath` of straight segments the crosshairs are. This paragraph said *"PyFiji has no
`ij.gui.ShapeRoi`"* until then and the sentence is kept, corrected, rather than deleted,
because what it predicted is what happened in reverse: a second mechanism this row would
have had to pay was paid by a different row before this one was taken. What is left of it is
`roi.draw_roi`'s COMPOSITE arm, which nothing on this row's path reaches — `ui/canvas.py`
paints no overlay at all. `docs/wayfinder/text-window.md`'s corrected rule still applies: a
mechanism group's size is an upper bound, and this label names the registry *and nothing
else* only in the sense that the registry is the statement a click reaches first.

WHAT IS TRANSCRIBED, AND WHY IT IS THE WHOLE OF THE ROW'S PRODUCT
==================================================================

Everything on the far side of `:110`: the four `createProcessors` arms, the three view
builders, `updateViews`' two resizes and two titles, `calibrate`'s eighteen cells and
`drawCross`'s path. `docs/wayfinder/orthogonal-views-reference.tsv` grades all of it against
ij1 1.54p under `jjs`, method by method — including the two arms `Edit ▸ Options ▸ DICOM...`
would flip, which no dialog in this port can reach (`ij1/options.py:109-110` is the
declaration that the dialog itself is absent).

`ax`, `ay` and `az` ARE THE PORT'S OWN DIVISION, AND ONE SPECIMEN SAYS SO
=========================================================================

`run:101-103` is `ax=1.0; ay=caly/calx; az=calz/calx`, and those three statements sit above
the refusal — so PyFiji computes them and ij1, under `jjs`, cannot be made to. The reference
carries `az` as an **input column** rather than as a cell, and the check that the two
divisions agree is a transcription check named as one in
`tests/test_orthogonal_views.py::test_az_is_the_ports_own_division_against_the_references_input`.

It is not a formality. The `aniso` specimen is `pixelDepth=1.2`, `pixelWidth=0.4`, and
`1.2/0.4` in IEEE-754 double is **2.9999999999999996**, not 3.0 — so `Math.round(13*az)` is
computed off a number a reader would have written down as an integer. Both languages divide
the same way and the cell agrees; what would have been wrong is a transcription that
simplified the ratio.

`ij.gui.ShapeRoi` WAS NOT WHAT THIS ROW WAS FILED UNDER, AND THE REASON WAS RIGHT
==================================================================================

`command_survey.mechanism_named` matches `MECHANISM_NAMES` in tuple order and returns the
first hit, so a sentence naming both would have filed this row under whichever entry sat
higher. `NOT_TRANSCRIBED_SENTENCE` therefore named the registry and described the selection
class without spelling it, and this docstring spelled it instead — the queue's number is a
count of rows a mechanism turns green **the day it lands**, and landing `ShapeRoi` alone
would have turned this row green on nothing.

**[#548](https://github.com/aseeber/PyFiji/issues/548) landed `ShapeRoi` alone and this row
did not move**, which is that argument discharged rather than merely stated. `Grid...` was
the only label on the name, it ran, the entry retired, and this row's position in the queue
is exactly where it was — so the ordering hazard the section was written about never had to
be tested, and the thing it was protecting (a count of rows a mechanism turns green) held
to the row.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from pyfiji.ij1 import image_plus, image_processor, window_manager
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.shortfall import NotTranscribed

#: The mechanism this row waits on. One sentence, `profiler.NOT_TRANSCRIBED`'s rule, and
#: `a listener registry` leads it because that is what `command_survey.MECHANISM_NAMES`
#: matches on — a sentence that buried the phrase would drop the row out of the mechanism
#: queue silently, which is `ij1/grid.py`'s note one submenu over.
#:
#: The second clause is deliberate and is not a second mechanism *name*: `ij.gui.ShapeRoi` is
#: spelled in this module's docstring and in `docs/wayfinder/orthogonal-views-rows.md` §6, so
#: a reader meets it, and it is kept out of the sentence so the queue's count stays a count of
#: rows one mechanism would turn green. Read the number of labels on either name off
#: `command_survey --pane mechanism`, never off a comment.
#:
#: **A third thing is kept out of it as of [#538](https://github.com/aseeber/PyFiji/issues/538),
#: and `tools/claim_audit.py` is why.** The first draft of this sentence named the two
#: registries that ticket **built** (`ImagePlus.addImageListener :175`,
#: `Executer.addCommandListener :176`) and the two ij1 constructors that install the six it
#: did not (`ImageCanvas.<init>:105-107`, `ImageWindow.<init>:95-101`), to say plainly which
#: half had been paid. All four are classes or methods this port transcribes, so all four
#: landed in that tool's residue — the bucket for *a prose refusal naming something PyFiji
#: already has*. The rule it is enforcing is the right one and the sentence was the wrong
#: place for the detail: a refusal says what is missing, and which neighbours exist belongs
#: in this module's docstring and in `mechanism_reach.SITES`' comment, where both now are.
NOT_TRANSCRIBED_SENTENCE = (
    "a listener registry — Orthogonal_Views.addListeners:168-177 subscribes one object to "
    "eight of them in eight statements, and the six PyFiji still has none of are the AWT "
    "ones (addMouseListener :169, addMouseMotionListener :170, addKeyListener :171, "
    "addWindowListener :172, addMouseWheelListener :173, addFocusListener :174), where "
    "ui/canvas.py paints and routes no event at all, so run:110 is still where a click "
    "stops, eight statements above the getStack that would feed it; "
    "the eight are what makes this row the dynamic view its own javadoc calls it, and one "
    "statement further on the crosshair wants a selection class this port has no line of, so "
    "the registries are where a click stops and not the whole of what the row needs; every "
    "pixel it would have produced is transcribed below and graded whole by "
    "docs/wayfinder/orthogonal-views-reference.tsv")

#: `:56` — the overlay name all three crosshairs are added under, and the one `dispose:586`
#: removes. A `final static String` of the class, so it is the class's own spelling and not a
#: convention this module chose.
CROSS = "|OV|"


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `grid._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`, which wraps it
    in *"PyFiji has no … yet"*, and a second spelling inside a method body is how the two
    drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def _f32(value: float) -> float:
    """One `double` through a `float`, which is what every coordinate of a `GeneralPath` is.

    `GeneralPath` is `Path2D.Float`, so `moveTo(double,double)` narrows on the way in;
    `drawCross:571-572` has already narrowed once, `float x = p.x`. `ij1/grid.py` and
    `ij1/arrow.py` carry the same helper for the same reason.
    """
    return float(np.float32(value))


def _java_round(value: float) -> int:
    """`Math.round(double)`, which is `floor(x + 0.5)` and **not** Python's `round`.

    Python rounds half to even, so `round(0.5)` is 0 where Java's is 1 — and this row asks
    the question at `:252`, `:269` and `:275`, each time on `something * az`. `image_canvas.
    java_round` is the same two lines for the same reason; it is spelled again here rather
    than imported because that one is a canvas fact and this one is a resize fact, and the
    shared home for it is a tidy-up nobody has taken.

    `Math.round` also answers `0` for NaN and clamps to `Long.MIN/MAX_VALUE`; neither is
    reachable from this row, whose argument is a dimension times a finite ratio.
    """
    return int(math.floor(value + 0.5))


def _set_pixels(plane: Plane, flat: np.ndarray) -> Plane:
    """`ImageProcessor.setPixels(Object)` — **the array changes and the shape does not.**

    The three builders below each allocate a one-dimensional array of exactly
    `width*height` and hand it over; ij1's processors keep their declared `width` and
    `height` and reinterpret the new pixels against them. PyFiji's `Plane` carries its shape
    *in* the array, so the reshape has to be written down, and writing it down is what makes
    the divergence measurable rather than accidental.

    It is measurable, and it is measured. `createProcessors` shapes `fp2` as `(height, zb)`
    under `rotateYZ` and `(zb, height)` otherwise, and both builders write `ds*height`
    values whichever shape they are handed — so driving `updateZYView` against the *rotated*
    processor produces a transposed projection rather than an error, and
    `docs/wayfinder/orthogonal-views-reference.tsv`'s `zy` group has 64 such cells. No click
    reaches them: `updateViews:264-267` picks the builder off the same flag
    `createProcessors` shaped the processor off. They are in the table because a reader
    checking whether the two forks can disagree should find the answer measured.
    """
    return plane.like(flat.reshape(plane.pixels.shape))


@dataclass(frozen=True)
class Views:
    """What `updateViews` installs on the two output images — the row's whole product.

    Four of the six fields are what `setProcessor(title, ip)` is handed (`:258`/`:261` and
    `:283`/`:286`); the other two are what `calibrate()` writes one statement later (`:289`).
    A record rather than two mutated `ImagePlus`es because ij1's two outputs do not exist in
    PyFiji until something shows them, and the statement that would — `:291`'s `show()` —
    is on the far side of this row's refusal.
    """

    xz_title: str
    xz: Plane
    yz_title: str
    yz: Plane
    cal_yz: object
    cal_xz: object


class Orthogonal_Views:                                           # noqa: N801
    """Orthogonal_Views, `:21-1033` — a `PlugIn` and **ten listener interfaces**.

    The spelling is ij1's, underscore and all, for `macro_runner.Macro_Runner`'s reason: the
    class-name census in `tools/claim_audit.py` and `tools/port_barrier.py` matches simple
    names, so an `OrthogonalViews` here would make every method of this module invisible to
    both. **And the methods are methods for the same reason**, which is `ij1/grid.py`'s
    shape: ij1 keeps `createProcessors`, the three view builders, `calibrate`, `drawCross`
    and `updateCrosses` on the instance, reading `fp1`, `fp2`, `az`, `rotateYZ` and `flipXZ`
    off it — so a module of free functions would be both a looser transcription and
    invisible to `port_barrier.transcribed_methods`, which is keyed on the class.

    The class implements `MouseListener`, `MouseMotionListener`, `KeyListener`,
    `ActionListener`, `ImageListener`, `WindowListener`, `AdjustmentListener`,
    `MouseWheelListener`, `FocusListener`, `CommandListener` **and** `Runnable` — eleven
    interfaces on one object, which is the shape of the refusal: `addListeners` is where ten
    of the eleven are handed out, and `Runnable` is the eleventh because `exec` runs on a
    thread of its own that `update()`'s `notify()` wakes.

    **Every field the methods below read is set by the caller rather than by `run`**, because
    `run` refuses at `:110` and the statements that would have set them are `:118-124`. That
    is the same door `tools/orthogonal_views_reference.js` uses on ij1's side — it sets the
    fields by reflection and invokes each method by name — so the two sides of every cell in
    the reference are reached the same way.
    """

    #: `:33` — the IDs of the last XZ and YZ windows, so a second run recycles them. Both
    #: stay 0 here: `WindowManager.get_image(0)` answers `None`, which is `:85`/`:88`'s first
    #: disjunct and the arm a first click takes.
    xz_id = 0
    yz_id = 0

    #: `:34` — the one live instance, so a second click on an image that already has views
    #: disposes them (`:66-68`). Never written, because `:90` is below the refusal.
    instance = None

    #: `:50` — where the crosshair was on the image this row last ran against.
    previous_id = 0
    previous_x = 0
    previous_y = 0

    def __init__(self):
        #: `:39-40` — `Prefs.rotateYZ` and `Prefs.flipXZ`, field initialisers, so a click
        #: reads them before `run` starts. **Both are absent from PyFiji's `Prefs`** and are
        #: taken here as the value ij1's own `Prefs` reports with no preferences file
        #: loaded — `docs/wayfinder/orthogonal-views-env.tsv` records both as measured, so
        #: the pair is a cell rather than an assumption. The dialog that writes them is
        #: `Edit ▸ Options ▸ DICOM...`, which `ij1/options.py:109-110` already names absent.
        self.rotate_yz = False                                    # :39
        self.flip_xz = False                                      # :40
        #: `:45` — `Roi.getColor()`, the stroke every crosshair is drawn in. Read at
        #: construction, so a later `Edit ▸ Options ▸ Colors...` does not move an open
        #: view's crosshair.
        from pyfiji.ij1 import roi as roi_mod

        self.color = roi_mod.get_color()                          # :45
        self.hyperstack = False                                   # :28
        self.rgb = False                                          # :26
        self.sync_zoom = True                                     # :47
        self.first_time = True                                    # :49
        self.done = False                                         # :52
        self.initialized = False                                  # :53
        self.slice_set = False                                    # :54
        #: `:38`, and `:101-103` is where `run` computes them. `ax` is the literal 1.0 and
        #: the other two are the caller's until then.
        self.ax = 1.0
        self.ay = 1.0
        self.az = 1.0
        #: `:37` and `:43` — the two projections and the three calibrations, `None` until
        #: `createProcessors` and `calibrate` fill them.
        self.fp1 = None
        self.fp2 = None
        self.cal = None
        self.cal_xz = None
        self.cal_yz = None
        #: `:46` — `ip.getMin()`/`getMax()` off the source, `:93-94`.
        self.minimum = 0.0
        self.maximum = 255.0

    # -- the pixels ---------------------------------------------------------

    def create_processors(self, stack) -> bool:
        """createProcessors, `:357-404` — the two blank projections, and **both ratios are 1.0**.

            double arat=1.0;//az/ax;
            double brat=1.0;//az/ay;
            int za=(int)(ds*arat);
            int zb=(int)(ds*brat);

        ij1's own source carries the live value and the commented-out one on the same line,
        so `za` and `zb` are the stack's **depth** whatever the calibration says. That
        matters because it is the one place a reader expects `az` and does not find it: the
        calibration reaches a dimension only at `updateViews`' two resizes, which is why a
        `pixelDepth` of 2.5 leaves these two processors the same size as a `pixelDepth` of 1
        and makes the output five times as tall.

        The four arms differ in the constructor alone. `fp1` is always `(width, za)`; `fp2`
        is `(height, zb)` under `rotateYZ` and `(zb, height)` otherwise — the transpose that
        `updateYZView` and `updateZYView` fill from either side.

        Returns **false** for a processor of no known class, which is `:403` and the arm
        `run:131` answers with `dispose()`; `fp1` and `fp2` are left as they were.
        """
        plane = stack.get_processor(1)                            # :358
        width = stack.width                                       # :359
        height = stack.height                                     # :360
        ds = stack.size()                                         # :361
        za = int(ds * 1.0)                                        # :362, :364
        zb = int(ds * 1.0)                                        # :363, :365
        kind = plane.image_type
        # `instanceof` in ij1's own order — Float, Byte, Short, Color (`:367`, `:376`,
        # `:385`, `:394`). The order cannot matter, because the four classes are siblings; it
        # is kept so a reader diffing this against the source is not asked to hold a
        # permutation in their head.
        if kind not in (image_plus.GRAY32, image_plus.GRAY8, image_plus.COLOR_256,
                        image_plus.GRAY16, image_plus.COLOR_RGB):
            return False                                          # :403
        dtype = image_plus.DTYPE[kind]
        self.fp1 = Plane(np.zeros((za, width), dtype=dtype), kind)   # :368/:377/:386/:395
        if self.rotate_yz:                                        # :369/:378/:387/:396
            self.fp2 = Plane(np.zeros((zb, height), dtype=dtype), kind)   # :370/:379/…
        else:
            self.fp2 = Plane(np.zeros((height, zb), dtype=dtype), kind)   # :372/:381/…
        return True

    def update_xz_view(self, p, stack) -> None:
        """updateXZView, `:406-465` — row `p.y` of every slice, stacked in z.

            for (int i=0; i<size; i++) {
                Object pixels=is.getPixels(i+1);
                if (flipXZ) System.arraycopy(pixels, width*y, newpix, width*(size-i-1), width);
                else        System.arraycopy(pixels, width*y, newpix, width*i, width);
            }

        Four arms, one per array type, and the bodies are identical past the `new` — so this
        is one gather in PyFiji and not four. `flipXZ` writes the slices bottom-up, which is
        the whole of the difference between the two arms.

        **`setPixels` and not a new processor** (`:422`), so `fp1` keeps the size
        `createProcessors` gave it and the array has to match; a stack whose depth had
        changed under this call would throw in ij1 as well.
        """
        width = stack.width                                       # :407
        size = stack.size()                                       # :408
        y = p[1]                                                  # :411
        flat = np.empty(width * size, dtype=self.fp1.pixels.dtype)
        for i in range(size):                                     # :415/:428/:441/:454
            at = width * (size - i - 1) if self.flip_xz else width * i   # :417-420
            flat[at:at + width] = stack.get_pixels(i + 1)[y]      # :416, offset width*y
        self.fp1 = _set_pixels(self.fp1, flat)                    # :422

    def update_zy_view(self, p, stack) -> None:
        """updateZYView, `:518-565` — column `p.x` of every slice, laid out left to right.

            for (int i=0;i<ds; i++) {
                pixels = is.getPixels(i+1);
                for (int y=0;y<height;y++) newpix[i + y*ds] = pixels[x + y*width];
            }

        The `rotateYZ == false` arm, which is the shipped default. **It never reads `flipXZ`**
        — the only one of the three builders that does not — so a specimen's two flip arms
        must produce identical pixels, and the reference drives both rather than asserting it.
        """
        height = stack.height                                     # :520
        ds = stack.size()                                         # :521
        x = p[0]                                                  # :523
        flat = np.empty(ds * height, dtype=self.fp2.pixels.dtype)
        for i in range(ds):                                       # :527/:537/:547/:557
            flat[i::ds] = stack.get_pixels(i + 1)[:, x]           # :530/:540/:550/:560
        self.fp2 = _set_pixels(self.fp2, flat)

    def update_yz_view(self, p, stack) -> None:
        """updateYZView, `:467-516` — the `rotateYZ` arm, and **two reversals that cancel**.

            for (int i=0;i<ds; i++) {
                pixels = is.getPixels(i+1);
                for (int j=0;j<height;j++) newpix[(ds-i-1)*height + j] = pixels[x + j*width];
            }
            ...
            if (!flipXZ) fp2.flipVertical();

        The gather writes slice `i` into row `ds-i-1`, so the volume arrives upside down in z;
        the tail then flips it back **unless** `flipXZ`, which is the opposite polarity from
        `updateXZView`, where `flipXZ` is what *causes* the reversal. Both spellings produce
        the same pair of outcomes and neither is redundant, because `flipVertical` is a second
        pass over the array and `updateXZView`'s index arithmetic is not.

        `flipVertical` is `ImageProcessor.flipVertical` over the processor's **roi**, and
        `fp2` never carries one, so `image_processor.flip_vertical`'s whole-plane arm is the
        one reached.
        """
        height = stack.height                                     # :469
        ds = stack.size()                                         # :470
        x = p[0]                                                  # :472
        flat = np.empty(ds * height, dtype=self.fp2.pixels.dtype)
        for i in range(ds):                                       # :476/:486/:496/:506
            at = (ds - i - 1) * height                            # :479/:489/:499/:509
            flat[at:at + height] = stack.get_pixels(i + 1)[:, x]
        self.fp2 = _set_pixels(self.fp2, flat)
        if not self.flip_xz:                                      # :513
            self.fp2 = image_processor.flip_vertical(self.fp2)    # :514

    # -- the calibration ----------------------------------------------------

    def calibrate(self):
        """calibrate, `:179-211` — two `Calibration` copies and **twelve unconditional writes**.

        `cal_yz` and `cal_xz` are made at `run:96-97` as `cal.copy()`, so every field this
        method does not touch is the source image's. What it touches is the three units —
        rotated one place round for YZ, and X/Z/Y for XZ — and one pixel size per axis.

        **`o_depth/az` is `pixelDepth / (pixelDepth/pixelWidth)`**, which is `pixelWidth` for
        every specimen and is *not* an identity Java guarantees: two doubles divided and then
        divided back can miss by an ulp. It is transcribed as the two divisions ij1 writes
        rather than simplified, and the reference measures the result — `aniso`, whose `az`
        is `2.9999999999999996`, is the specimen that would have caught a simplification.

        `setIJMenuBar(false)` on both (`:201`, `:210`) is why the two output windows do not
        rebuild ij1's menu bar when they open. It is a flag on the **image** and the images do
        not exist here, so it is named rather than set — `orthogonal_views_survey._cal_cells`
        writes the constant and `docs/wayfinder/orthogonal-views-rows.md` §10 is the gate.

        Makes its own copies of `self.cal` on every call, where ij1 copies once at `:96-97`
        and mutates in place. The difference is invisible to every caller — `exec` calls this
        once per redraw off a `cal` nothing else writes — and it is the ADR 0007 spelling.
        """
        cal_yz = self.cal.copy()                                  # :97
        cal_xz = self.cal.copy()                                  # :96
        xunit = self.cal.get_x_unit()                             # :180
        yunit = self.cal.get_y_unit()                             # :181
        zunit = self.cal.get_z_unit()                             # :182
        o_depth = self.cal.pixel_depth                            # :183
        o_height = self.cal.pixel_height                          # :184
        o_width = self.cal.pixel_width                            # :185
        cal_yz.set_x_unit(zunit)                                  # :186
        cal_yz.set_y_unit(yunit)                                  # :187
        cal_yz.set_z_unit(xunit)                                  # :188
        if self.rotate_yz:                                        # :189
            cal_yz.pixel_height = o_depth / self.az               # :190
            cal_yz.pixel_width = o_height                         # :191
            cal_yz.set_x_unit(yunit)                              # :192
            cal_yz.set_y_unit(zunit)                              # :193
        else:
            cal_yz.pixel_width = o_depth / self.az                # :195
            cal_yz.pixel_height = o_height                        # :196
        if self.flip_xz:                                          # :198
            cal_yz.set_invert_y(True)                             # :199
        cal_xz.set_x_unit(xunit)                                  # :202
        cal_xz.set_y_unit(zunit)                                  # :203
        cal_xz.set_z_unit(yunit)                                  # :204
        cal_xz.pixel_width = o_width                              # :205
        cal_xz.pixel_height = o_depth / self.az                   # :206
        if self.flip_xz:                                          # :207
            cal_xz.set_invert_y(True)                             # :208
        self.cal_yz, self.cal_xz = cal_yz, cal_xz                 # :200, :209
        return cal_yz, cal_xz

    # -- the product --------------------------------------------------------

    def update_views(self, p, stack) -> Views:
        """updateViews, `:246-315` — build, resize, title, install, calibrate.

            int height2 = (int)Math.round(fp1.getHeight()*az);
            if (height2<1) height2=1;
            if (width2!=fp1.getWidth()||height2!=fp1.getHeight()) {
                fp1.setInterpolate(true);
                ImageProcessor sfp1=fp1.resize(width2, height2);
                if (!rgb) sfp1.setMinAndMax(min, max);
                xz_image.setProcessor("XZ "+p.y, sfp1);
            } else { ... }

        **`az` reaches a dimension here and nowhere else** — `createProcessors` is hard 1.0 —
        so an uncalibrated stack takes the `else` on both halves and no resample happens at
        all. The `width2` half of the XZ test is `fp1.getWidth()` compared with itself
        (`:251`), so it is never the term that fires; the YZ half is the mirror, scaling width
        and testing height against itself, unless `rotateYZ` swaps them at `:273-278`.

        **The title carries the crosshair, and which coordinate depends on the arm**:
        `XZ <p.y>` always, and `YZ <p.x>` or `ZY <p.x>` — `:272` initialises the string to
        `"YZ "` and `:277` overwrites it under `rotateYZ`. That is the whole of how the two
        output windows are named, and `command-effects.tsv:186` recorded `YZ 32` and `XZ 32`
        on ADR 0014's specimen a for exactly this reason.

        `setMinAndMax(min, max)` is skipped for an RGB source (`:257`/`:260`, `:282`/`:285`),
        where `min`/`max` were read off a `ColorProcessor` whose range is the field
        initialisers' `0..255` and means nothing.

        The three statements past the install — `calibrate()`, `yz_image.show()`, the listener
        adds — are `:289`, `:291` and `:293`; the first is here and the other two are the
        refusal's own territory, which is why this returns a record rather than showing
        anything.
        """
        self.update_xz_view(p, stack)                             # :248
        width2 = self.fp1.width                                   # :251
        height2 = _java_round(self.fp1.height * self.az)          # :252
        if height2 < 1:                                           # :253
            height2 = 1
        if width2 != self.fp1.width or height2 != self.fp1.height:   # :254
            # `setInterpolate(true)` is BILINEAR (`ImageProcessor.java:520-523`); ADR 0007
            # makes it a parameter of `resize` rather than a field of the plane, which is the
            # note `Plane.create_processor` carries.
            xz = image_processor.resize(self.fp1, width2, height2,   # :255-256
                                        method=image_processor.BILINEAR)
            if not self.rgb:                                      # :257
                xz = image_processor.set_min_and_max(xz, self.minimum, self.maximum)
        else:
            xz = self.fp1
            if not self.rgb:                                      # :260
                xz = image_processor.set_min_and_max(xz, self.minimum, self.maximum)
        xz_title = f"XZ {p[1]}"                                   # :258/:261

        if self.rotate_yz:                                        # :264
            self.update_yz_view(p, stack)                         # :265
        else:
            self.update_zy_view(p, stack)                         # :267
        width2 = _java_round(self.fp2.width * self.az)            # :269
        if width2 < 1:                                            # :270
            width2 = 1
        height2 = self.fp2.height                                 # :271
        title = "YZ "                                             # :272
        if self.rotate_yz:                                        # :273
            width2 = self.fp2.width                               # :274
            height2 = _java_round(self.fp2.height * self.az)      # :275
            if height2 < 1:                                       # :276
                height2 = 1
            title = "ZY "                                         # :277
        if width2 != self.fp2.width or height2 != self.fp2.height:   # :279
            yz = image_processor.resize(self.fp2, width2, height2,   # :280-281
                                        method=image_processor.BILINEAR)
            if not self.rgb:                                      # :282
                yz = image_processor.set_min_and_max(yz, self.minimum, self.maximum)
        else:
            yz = self.fp2
            if not self.rgb:                                      # :285
                yz = image_processor.set_min_and_max(yz, self.minimum, self.maximum)
        yz_title = f"{title}{p[0]}"                               # :283/:286

        cal_yz, cal_xz = self.calibrate()                         # :289
        return Views(xz_title, xz, yz_title, yz, cal_yz, cal_xz)

    # -- the crosshair ------------------------------------------------------

    def draw_cross(self, width: int, height: int, p):
        """drawCross, `:568-577` — two `moveTo`/`lineTo` pairs, and nothing else.

            path.moveTo(0f, y);   path.lineTo(width, y);
            path.moveTo(x, 0f);   path.lineTo(x, height);

        A full-width horizontal and a full-height vertical, so the path's integer bounds are
        always `(0, 0, width, height)` — which is what `command-effects.tsv:186` recorded as
        `img.ovl=1;9:0,0,17,64` for the YZ image of ADR 0014's specimen a, type 9 being
        `Roi.COMPOSITE` and the box being the whole image.

        Takes the two dimensions rather than an `ImagePlus`, because ij1 reads exactly
        `imp.getWidth()` and `imp.getHeight()` off its argument (`:569-570`) — and stays a
        method rather than becoming a function because ij1 keeps it on the instance, which is
        what `port_barrier.transcribed_methods` counts. It reads no field, and that is the
        finding a reader of `setOverlay:777` needs: the *colour* comes from `:45`'s field and
        the *geometry* from the arguments alone.

        Returned as a tuple of `("M"|"L", x, y)` with every coordinate through `float32`:
        `GeneralPath` is `Path2D.Float` and `:571-572` narrows `p.x`/`p.y` on the way in.
        """
        x = _f32(p[0])                                            # :571
        y = _f32(p[1])                                            # :572
        return (("M", _f32(0.0), y),                              # :573
                ("L", _f32(width), y),                            # :574
                ("M", x, _f32(0.0)),                              # :575
                ("L", x, _f32(height)))                           # :576

    def update_crosses(self, x: int, y: int, arat: float, brat: float, *,
                       n_slices: int, slice_no: int):
        """updateCrosses' three crosshair origins, `:785-807` — **and `:791` is off by a slice**.

            int zlice=imp.getSlice()-1;
            int zcoord=(int)Math.round(arat*zlice);
            if (flipXZ) zcoord = (int)Math.round(arat*(z-zlice));

        `z` is `imp.getNSlices()` and `zlice` is the zero-based index, so the unflipped arm
        runs `0 .. arat*(n-1)` and the flipped one runs `arat*n .. arat*1`. They are not
        reflections of each other: the flipped cross on slice 1 of a 17-slice stack sits at
        **17**, one row past the bottom of a 17-row XZ view. One `-1` apart, in ij1's own
        source, and measured rather than argued about —
        `docs/wayfinder/orthogonal-views-rows.md` §5 is the table.

        The YZ arm forks again (`:798-806`): under `rotateYZ` the cross is `(y, zcoord)` with
        `zcoord` recomputed off **`brat`** — the only place `ay` reaches a coordinate — and
        otherwise it is `(zcoord, y)` off `arat`, recomputed at `:805` from the *unflipped*
        formula whatever `flipXZ` says. So a flipped ZY view draws its crosshair where an
        unflipped one would, which is `:805` overwriting `:790-791`'s answer.

        **The slice comes in as a keyword and is not read off an image**, because `:787-788`
        is `imp.getNSlices()` and `imp.getSlice()` and this port's `run` refuses before either
        can be held. `:812`'s `IJ.showStatus(imp.getLocationAsString(...))` is the tail of
        this method and is the one cell of the reference PyFiji has no spelling for.

        Returns `(xz_point, yz_point)`; the XY image's own cross is `(x, y)` and is `exec:760`.
        """
        zlice = slice_no - 1                                      # :788
        zcoord = _java_round(arat * zlice)                        # :789
        if self.flip_xz:                                          # :790
            zcoord = _java_round(arat * (n_slices - zlice))       # :791
        xz_point = (x, zcoord)                                    # :793
        if self.rotate_yz:                                        # :798
            if self.flip_xz:                                      # :799
                zcoord = _java_round(brat * (n_slices - zlice))   # :800
            else:
                zcoord = _java_round(brat * zlice)                # :802
            yz_point = (y, zcoord)                                # :803
        else:
            zcoord = _java_round(arat * zlice)                    # :805
            yz_point = (zcoord, y)                                # :806
        return xz_point, yz_point

    # -- the row ------------------------------------------------------------

    def run(self, arg):
        """run, `:59-132` — twenty statements, and the twentieth is the refusal.

            imp = IJ.getImage();
            boolean isStack = imp.getStackSize()>1;
            ...
            win = imp.getWindow();
            canvas = win.getCanvas();
            addListeners(canvas);          // :110 -- PyFiji stops here

        Everything above the last line is here, including both of the row's own refusals to
        the user — `:79`'s *"This command requires a stack…"* and `:105`'s *"Z spacing … is
        too large."* — because a row that refused before reproducing ij1's own error messages
        would be answering a different question from the one the user asked.

        The `instance!=null` block (`:65-77`) is transcribed and is dead in this port for a
        reason worth naming: `:90` is what sets `instance`, and `:90` is below the refusal, so
        the static can never become non-null. Kept rather than deleted, because the branch is
        the whole of what a *second* click on this row does and a reader looking for it should
        find it where ij1 put it.
        """
        imp = IJ.get_image()                                      # :60
        if imp is None:
            # `IJ.getImage()` with nothing open is `IJ.noImage(); System.exit(0)`
            # (`IJ.java:1810-1811`); `ij1/ij.py:1134-1158` declares the divergence and
            # returns `None`, so every caller in this port tests for it.
            return
        is_stack = imp.stack_size() > 1                           # :61
        self.hyperstack = imp.is_hyperstack()                     # :62
        if (self.hyperstack or imp.composite) and imp.n_slices <= 1:   # :63
            is_stack = False                                      # :64
        if Orthogonal_Views.instance is not None:                 # :65
            _refuse()                                             # :66-76, see the docstring
        if not is_stack:                                          # :78
            IJ.error("Orthogonal Views",                          # :79
                     "This command requires a stack, or a hyperstack with Z>1.")
            return                                                # :80
        yz_image = window_manager.WindowManager.get_image(Orthogonal_Views.yz_id)   # :82
        self.rgb = imp.bit_depth() == 24 or self.hyperstack       # :83
        yz_bit_depth = 24 if self.hyperstack else imp.bit_depth()  # :84
        if (yz_image is None or yz_image.height != imp.height     # :85
                or yz_image.bit_depth() != yz_bit_depth):
            # `:86` is `imp.createImagePlus()` — an `ImagePlus` with **no processor**, which
            # ADR 0007's image cannot be: PyFiji's pixels are the image. The two outputs are
            # therefore the `Views` record `update_views` returns, built at the statement ij1
            # fills them at (`:258`/`:283`'s `setProcessor`), and the recycling test above is
            # transcribed rather than dropped because it is what decides *whether* a fresh one
            # is made. With both static IDs at 0 the first disjunct is always true.
            yz_image = None                                       # :86
        xz_image = window_manager.WindowManager.get_image(Orthogonal_Views.xz_id)   # :87
        if (xz_image is None or xz_image.width != imp.width       # :88
                or xz_image.bit_depth() != yz_bit_depth):
            xz_image = None                                       # :89
        # `:90` — `instance = this`. Left unwritten on purpose; see the docstring.
        if imp.composite:                                         # :91-92
            # `:92`'s COMPOSITE arm is `new ColorProcessor(imp.getImage())` — the *drawn*
            # image, and ~~`ImagePlus.flatten`'s mechanism by another door~~: #526 built
            # `flatten` and this arm did not move, because what it needs is one door
            # further in. `ImagePlus.display_argb` resolves a single plane's palette; a
            # COMPOSITE's `getImage()` is `CompositeImage.updateImage`'s per-channel blend
            # (`CompositeImage.java:226-262`), which `composite_image`'s docstring names
            # and which `rgb_stack_merge` names from its own call site.
            raise NotTranscribed(
                "CompositeImage.updateImage's channel blend "
                "(CompositeImage.java:226-262) — Orthogonal_Views:92 reads the composite's "
                "drawn image as new ColorProcessor(imp.getImage()) to take its display "
                "range from, and for a COMPOSITE that image is the blend of every "
                "displayed channel rather than one plane through one palette")
        plane = imp.processor()                                   # :92, the other arm
        self.minimum, self.maximum = plane.range()                # :93-94
        self.cal = imp.calibration                                # :95
        self.cal_xz = self.cal.copy()                             # :96
        self.cal_yz = self.cal.copy()                             # :97
        calx = self.cal.pixel_width                               # :98
        caly = self.cal.pixel_height                              # :99
        calz = self.cal.pixel_depth                               # :100
        self.ax = 1.0                                             # :101
        self.ay = caly / calx                                     # :102
        self.az = calz / calx                                     # :103
        if self.az > 100:                                         # :104
            # `(int)az` truncates toward zero, which for this row's positive ratio is
            # `math.floor` — spelled as the cast because a negative `pixelDepth` would part
            # the two and ij1's `Calibration` does not forbid one.
            IJ.error(f"Z spacing ({int(self.az)}) is too large.")  # :105
            return                                                # :106
        # `:108-109`. Both are methods PyFiji has — `ij1/image_window.py:817` and
        # `ij1/image_canvas.py:204` — so the refusal on the next line is a fact about
        # `addListeners` and not about the window. ij1 stores both on the instance; they are
        # stored here too, because `dispose:595-634` is the only reader and `dispose` is on
        # the far side of the same mechanism.
        self.win = imp.get_window()                               # :108
        self.canvas = self.win.get_canvas() if self.win is not None else None   # :109
        self.yz_image, self.xz_image = yz_image, xz_image         # :82-89's two outputs
        _refuse()                                                 # :110


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: **No `MENU_ROWS` and no `MENU_COMMAND`**, which is `ij1/grid.py`'s shape and
#: `executer._register_module`'s invariant requires it: *"no module declares a label in both"*.
#: A module whose row waits on a mechanism registers the gap and nothing else, and
#: `register_menu_rows` answers the label with `NeedsMechanism` off `MECHANISM_GAPS` before it
#: reaches the `NotBuilt` branch.
#:
#: **The label carries no `[H]`.** `IJ_Props.txt:157` is
#: `stacks11="Orthogonal Views[H]",ij.plugin.Orthogonal_Views`, and `Menus.addPlugInItem`
#: strips the bracketed shortcut before the label is registered — `ij1/menus.py:46` is the
#: note, and `Ctrl+Shift+H` is what the bracket becomes.
MENU_GAPS = {
    # IJ_Props.txt:157, stacks11
    "Orthogonal Views": NOT_TRANSCRIBED_SENTENCE,
}
