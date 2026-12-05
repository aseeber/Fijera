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

THE ROW RUNS, AND THE MECHANISM IT WAITED ON WAS SIX STATEMENTS OF THE JDK
==========================================================================

`run:110` is `addListeners(canvas)`, and `addListeners:168-177` is eight statements that
subscribe this one object to **eight** registries — the count read `seven` here until
[#538](https://github.com/aseeber/PyFiji/issues/538), which had to count them to know which
it had paid; the class implements twelve interfaces (`:21-22`) and subscribes to eight of
them, and neither number is seven:

    canvas.addMouseListener(this);          canvas.addMouseMotionListener(this);
    canvas.addKeyListener(this);            win.addWindowListener(this);
    win.addMouseWheelListener(this);        win.addFocusListener(this);
    ImagePlus.addImageListener(this);       Executer.addCommandListener(this);

**#538 built the bottom row and [#614](https://github.com/aseeber/PyFiji/issues/614) built
the other six, 76 tickets apart, and the split was never arbitrary.**
`ImagePlus.addImageListener` and `Executer.addCommandListener` are ij1's own registries, on
ij1 classes this port transcribes, and they are in `ij1/image_plus.py` and
`ij1/executer.py`. The six above them have **no ij1 source at all**: they are
`java.awt.Component`'s and `java.awt.Window`'s, which `ImageCanvas.<init>:105-107` and
`ImageWindow.<init>:95-101` are merely the first callers of. That is why the mechanism name
outlived its own sites — `mechanism_reach.SITES` recorded the two ij1 constructors because
those are the only nodes an ij1 call graph has for it, and the thing that was missing was
one directory further out than any of them. **A mechanism whose body is the JDK's costs a
reading of the JDK**, and `ij1/awt_listener.py` is six `add` methods, six `remove`s and one
call chain, all of it `AWTEventMulticaster.add`'s two lines read carefully.

**The class's own first sentence is why the registries were not decoration.** ij1's javadoc
opens *"This plugin projects **dynamically** orthogonal XZ and YZ views of a stack"*, and the
dynamism is the eight subscriptions: `mouseDragged` moves the crosshair, `mouseWheelMoved`
steps it, `imageUpdated` re-reads the display range, `commandExecuting` intercepts `In`, `Out`
and `Flip Vertically` before ij1 runs them, and `windowActivated`/`focusGained`/`focusLost`
keep the three windows stuck together. All eight are served now; serving two of eight would
have been [#141](https://github.com/aseeber/PyFiji/issues/141)'s eleven-row defect for the
other six, which is why the row refused for 76 tickets rather than running deaf.

**AND THE SECOND MECHANISM HAD BEEN PAID FOR 66 TICKETS BEFORE ANYBODY CAME BACK.**
`setOverlay:777` is `Roi roi = new ShapeRoi(path)`, and the refusal's last clause said *"one
statement further on the crosshair wants a selection class this port has no line of"*.
`ij1/shape_roi.new` **is** that constructor, built at
[#548](https://github.com/aseeber/PyFiji/issues/548) for `Analyze ▸ Tools ▸ Grid...` and
reached from here by the same `GeneralPath` of straight segments the crosshairs are. The
clause was true when it was written, stayed in the sentence after it stopped being true, and
was read by two tickets that quoted it as a reason this row would need more than its own
mechanism. It needed exactly its own mechanism. The lesson is narrower than *refusals go
stale*: a refusal's **lead** is checked by `command_survey.mechanism_named` on every run, and
every clause after it is checked by nothing.

WHAT THE REFERENCE GRADES, AND WHAT THE ROW NOW INSTALLS
=========================================================

Everything on the far side of `:110`: the four `createProcessors` arms, the three view
builders, `updateViews`' two resizes and two titles, `calibrate`'s eighteen cells and
`drawCross`'s path. `docs/wayfinder/orthogonal-views-reference.tsv` grades all of it against
ij1 1.54p under `jjs`, method by method — including the two arms `Edit ▸ Options ▸ DICOM...`
would flip, which no dialog in this port can reach (`ij1/options.py:109-110` is the
declaration that the dialog itself is absent).

**`updateViews` is two Python methods and the reference is why.** `update_views` returns a
`Views` record and `install_views` puts it on the two output images; the first is what the
oracle can call with no window in existence on either side, and that door predates this
landing by 239 tickets. `exec` calls the two in ij1's order, so a click reaches every
statement of `:246-315` once.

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
higher. The refusal therefore named the registry and described the selection class without
spelling it, and this docstring spelled it instead — the queue's number is a count of rows a
mechanism turns green **the day it lands**, and landing `ShapeRoi` alone would have turned
this row green on nothing.

**[#548](https://github.com/aseeber/PyFiji/issues/548) landed `ShapeRoi` alone and this row
did not move**, which is that argument discharged rather than merely stated. `Grid...` was
the only label on the name, it ran, the entry retired, and this row's position in the queue
was exactly where it had been — so the ordering hazard the section was written about never
had to be tested, and the thing it was protecting (a count of rows a mechanism turns green)
held to the row. The queue then fell by one for this row and by one for `a listener
registry`, both on #614, which is the same arithmetic from the other end.

WHAT IS DECLARED AND NOT PAID
==============================

`:121-125`'s
`setColorModel` on the two projections, an ADR 0007 seam `ui/canvas.py` names from the other
side; `:126-128`'s worker thread, whose absence `run` argues from Qt's own rule about
widgets; `updateCrosses:812`'s `ImagePlus.getLocationAsString:2823-2842`, the one cell of
the reference that stays gated; `:634`'s `setResizable(true)`, which restores a state
nothing here set. The eleven static/instance accessors at `:945-1020` (`getImage`,
`getImageID`, `getImageIDs`, `stop`, `start`, `isOrthoViewsImage`, `getInstance`,
`getCrossLoc`, `setCrossLoc`, `getXZImage`, `getYZImage`) are transcribed on
`Orthogonal_Views`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from pyfiji.ij1 import (awt_listener, composite_image, image_plus, image_processor,
                        image_stack, shape_roi, window_manager)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_processor import Plane

#: `:56` — the overlay name all three crosshairs are added under, and the one `dispose:586`
#: removes. A `final static String` of the class, so it is the class's own spelling and not a
#: convention this module chose.
#:
#: **`NOT_TRANSCRIBED_SENTENCE` and `_refuse` used to stand here** and are gone with
#: [#614](https://github.com/aseeber/PyFiji/issues/614), because the row runs. What the
#: sentence recorded that is worth keeping is in this module's docstring: which six of the
#: eight registries were missing, which ticket paid which half, and the clause about
#: `ShapeRoi` that had been false for 66 tickets. What is *not* kept is the claim it made
#: about `ui/canvas.py` — *"paints and routes no event at all"* — which that file's five
#: `QWidget` overrides had already made wrong when it was written: they routed every event
#: to the canvas's own arithmetic and to nothing else, and the gap was the registry and not
#: the routing.
CROSS = "|OV|"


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


def _path_of(segments):
    """`drawCross`'s four segments as the `GeneralPath` `setOverlay:777` is handed.

    `draw_cross` returns a tuple of `("M"|"L", x, y)` because
    `docs/wayfinder/orthogonal-views-reference.tsv`'s `crosses` group grades the segments
    as text, and ij1's `drawCross(ImagePlus, Point, GeneralPath)` writes *into* a path the
    caller made. So one of the two has to be the adapter and this is it: four tuples into
    four `moveTo`/`lineTo` calls on `shape_roi.Path`, whose `segments` list is the same
    three-element shape.

    `shape_roi.Path.move_to` narrows through `float32` again, which `draw_cross._f32` has
    already done — idempotent, and spelled as the two calls rather than by assigning the
    list, so a reader sees a `GeneralPath` being built where ij1 builds one.
    """
    path = shape_roi.Path()
    for kind, x, y in segments:
        if kind == "M":
            path.move_to(x, y)
        else:
            path.line_to(x, y)
    return path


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

    #: `:32` — `private static boolean sticky=true`, and **no writer in 1.54p**. `grep -rn
    #: "sticky" ij/` over the pinned tree answers with this declaration and the five
    #: `arrangeWindows(sticky)` call sites, so the argument is a constant true and the
    #: `firstTime` block at `:340-349` always runs on the first arrangement. A class
    #: attribute rather than a module constant because ij1 makes it a static field, which
    #: is what `port_barrier` and a reader diffing the two files both look for.
    sticky = True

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
        #: `:25`, `:24`, `:30` — the image, its window and its canvas, all three set by
        #: `run:60`/`:108`/`:109`. `exec:730-731` returns at once on a null canvas, which is
        #: the guard that makes an instance built by `orthogonal_views_survey._instance`
        #: safe to drive method by method.
        self.imp = None
        self.win = None
        self.canvas = None
        #: `:35` — the two output images, `run:86`/`:89`'s carriers.
        self.yz_image = None
        self.xz_image = None
        #: `:27` — `getStack`'s answer, cached; `exec:739`/`:745` nulls it when a
        #: hyperstack's channel, frame or composite mode has moved under it.
        self.image_stack = None
        #: `:48` — the crosshair, in image coordinates, as a two-element **list**: ij1's
        #: `Point` is mutable and four methods write through it. `run:115`/`:117` sets it.
        self.cross_loc = None
        #: `:44` — the XY canvas's magnification as `run:111` read it. ij1 declares it with
        #: an initialiser of 1.0 and then shadows it with a local inside
        #: `updateMagnification:214`, so the field is written once and read never; kept
        #: because `port_barrier` counts the field and because a reader of `:214` should be
        #: able to find the thing it is not reading.
        self.magnification = 1.0
        #: `:42` — the XY window's origin as `arrangeWindows` last saw it, which is what
        #: makes that method a no-op until the window moves. **Also written by
        #: `commandExecuting:878`**, with the *crosshair's* coordinates rather than the
        #: window's — one pair of fields carrying two unrelated quantities, in ij1's own
        #: source, which is why the next zoom re-arranges the windows.
        self.xy_x = 0
        self.xy_y = 0
        #: `:51` — the XY source rectangle at the last press, `mousePressed:653`.
        self.starting_src_rect = None
        #: `:29` — the hyperstack position `getStack` cached, so `exec:734-747` can tell
        #: whether the stack it is holding is still the right one.
        self.current_channel = 0
        self.current_frame = 0
        self.current_mode = 0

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
        rebuild ij1's menu bar when they open. ~~*"It is a flag on the image and the images
        do not exist here, so it is named rather than set"*~~ — they exist as of
        [#614](https://github.com/aseeber/PyFiji/issues/614)'s `run:86`/`:89`, and both
        writes are made. The flag was already false on this desktop before either call:
        `Prefs.java:170` is `setIJMenuBar = IJ.isMacOSX()`, so the statement is a plug-in
        declining a pause Windows never takes.

        **The two `setCalibration` calls (`:200`, `:209`) are made too, and the pair is
        still returned.** The return is what `docs/wayfinder/orthogonal-views-reference.tsv`'s
        `calibrate` group grades, 576 cells over eight specimens, and it predates the images
        by 239 tickets; keeping it costs one statement and loses nothing, where replacing it
        with a read off `yz_image` would have made the comparison depend on `install_views`.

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
        self.cal_yz, self.cal_xz = cal_yz, cal_xz
        # No null guard, because ij1 has none: `run:86`/`:89` make both carriers twenty
        # statements before `:119` calls this, and the one other door into this method is
        # `orthogonal_views_survey._instance`, which sets the same two fields `run` does.
        self.yz_image.set_calibration(cal_yz)                     # :200
        self.yz_image.set_ij_menu_bar(False)                      # :201
        self.xz_image.set_calibration(cal_xz)                     # :209
        self.xz_image.set_ij_menu_bar(False)                      # :210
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

        **The two `setOverlay` calls are here as of
        [#614](https://github.com/aseeber/PyFiji/issues/614)** (`:794-797`, `:808-811`), so
        this method now does what ij1's does: compute the point, build the path, and hang a
        `ShapeRoi` on the output image under the name `CROSS`. They were absent while the
        selection class was, and `ij.gui.ShapeRoi` has been built since
        [#548](https://github.com/aseeber/PyFiji/issues/548) — which is the answer to the
        clause this row's old refusal ended on, *"the crosshair wants a selection class
        this port has no line of"*. It had a line of it for 66 tickets.

        `:812`'s `IJ.showStatus(imp.getLocationAsString(crossLoc.x, crossLoc.y))` is still
        absent: `ImagePlus.getLocationAsString:2823-2842` has no spelling here, and it is
        the one cell of `docs/wayfinder/orthogonal-views-reference.tsv` that stays gated
        after this landing.

        Returns `(xz_point, yz_point)`; the XY image's own cross is `(x, y)` and is `exec:760`.
        """
        zlice = slice_no - 1                                      # :788
        zcoord = _java_round(arat * zlice)                        # :789
        if self.flip_xz:                                          # :790
            zcoord = _java_round(arat * (n_slices - zlice))       # :791
        xz_point = (x, zcoord)                                    # :793
        path = self.draw_cross(self.xz_image.width,               # :794-795
                               self.xz_image.height, xz_point)
        if not self.done:                                         # :796
            self.set_overlay(self.xz_image, path)                 # :797
        if self.rotate_yz:                                        # :798
            if self.flip_xz:                                      # :799
                zcoord = _java_round(brat * (n_slices - zlice))   # :800
            else:
                zcoord = _java_round(brat * zlice)                # :802
            yz_point = (y, zcoord)                                # :803
        else:
            zcoord = _java_round(arat * zlice)                    # :805
            yz_point = (zcoord, y)                                # :806
        path = self.draw_cross(self.yz_image.width,               # :808-809
                               self.yz_image.height, yz_point)
        if not self.done:                                         # :810
            self.set_overlay(self.yz_image, path)                 # :811
        # `:812` — see the docstring.
        return xz_point, yz_point

    def set_overlay(self, imp, path):
        """setOverlay, `:773-783` — the crosshair as a named `ShapeRoi` on an overlay.

            Roi roi = new ShapeRoi(path);
            roi.setStrokeColor(color);
            roi.setStroke(new BasicStroke(1));
            overlay.remove(CROSS);
            overlay.add(roi, CROSS);

        **The name is what makes it removable**, which is the whole design of `dispose:586`:
        the plug-in takes its own cross off and leaves whatever else the user had on the
        image. `ij1/grid.py` is the other class in this tree that uses the same idiom, and
        `overlay.remove_named`'s docstring is where the plural matters.

        `:774-776` reads the overlay and makes one if there is none — which **cannot fire
        for the XY image**, because `exec:762-763` has already put an empty `Overlay` there
        one statement above the call; it is live for the two derived images, where
        `updateCrosses` reaches this with nothing installed. Both arms are transcribed.

        `setStroke(new BasicStroke(1))` is a stroke width of 1.0, which is also `Roi`'s own
        default — so the statement changes nothing today and is written because the day
        `Edit ▸ Options ▸ Line Width` reaches a plug-in's roi it would.
        """
        from pyfiji.ij1 import overlay as overlay_mod

        marks = imp.overlay                                       # :774
        if marks is None:                                         # :775
            marks = []                                            # :776
        mark = shape_roi.new(_path_of(path))                      # :777
        mark.stroke_color = self.color                            # :778
        mark.stroke_width = 1.0                                   # :779
        overlay_mod.remove_named(marks, CROSS)                    # :780
        overlay_mod.add_named(marks, mark, CROSS)                 # :781
        imp.set_overlay(marks)                                    # :782

    # -- the windows --------------------------------------------------------

    def install_views(self, views: Views) -> None:
        """`updateViews`' other half — `:258`/`:283`'s installs and `:290-313`'s two shows.

            xz_image.setProcessor("XZ "+p.y, sfp1);      // :258 and :261
            yz_image.setProcessor(title+p.x, sfp2);      // :283 and :286
            calibrate();                                 // :289
            if (yz_image.getWindow()==null) {
                yz_image.show();                         // :291
                ImageCanvas ic = yz_image.getCanvas();
                ic.addKeyListener(this);                 // :293
                ic.addMouseListener(this);               // :294
                ic.addMouseMotionListener(this);         // :295
                ic.setCustomRoi(true);                   // :296
                yzID = yz_image.getID();                 // :297
            } else { … ic.setCustomRoi(true); }          // :299-300

        **A second Python method for one ij1 method, and the split is the reference's.**
        `update_views` returns a `Views` record because
        `docs/wayfinder/orthogonal-views-reference.tsv`'s `views` group — 2624 cells over
        eight specimens — grades the two processors and the two calibrations as *values*,
        reached by invoking the method with no window in existence on either side. That
        door predates this landing by 239 tickets and still works; what it cannot do is
        show anything. So the arithmetic stays where the reference can call it and the
        installs are here, and `exec` calls the two in ij1's order.

        **`:293-295` is the second `addListeners`, and it is why the mechanism's name was
        never only about `run:110`.** One object subscribes to three registries on each
        derived canvas as those canvases appear, which is what lets `mouseDragged:662-685`
        tell which of three windows a drag came from — the three `e.getSource().equals(...)`
        tests. The XZ and YZ canvases get key, mouse and mouse-motion and **no wheel
        listener**, though `dispose:604`/`:618` removes one from each *window*; that pair of
        no-ops is ij1's and is transcribed as such.

        `:297`/`:309` cache the two IDs in the statics `run:82`/`:87` read back, so a second
        click on a different stack of the same height reuses the windows rather than opening
        two more.

        **WHICH OF THE TWO ENDS UP FRONT IS THE WINDOW MANAGER'S ANSWER AND NOT IJ1'S**, and
        it is the one term of `command-effects.tsv:186` this port does not reproduce. YZ is
        shown at `:291` and XZ at `:303`, each through `WindowManager.addImageWindow:316`'s
        `setCurrentWindow(win)`, so after this method ij1's `currentWindow` is **XZ** — and
        the committed cell records `front=YZ 32` on specimen a and `front=YZ 48` on b. The
        rest of the cell agrees with that: `img.w`, `img.title`, `img.px`, `img.ovl`,
        `img.fi` and `img.win` are all the YZ image's, and all six are asserted here.

        The evidence that the difference is downstream of ij1 is in the committed table
        itself. `Stack to Images` opens **seventeen** windows through the same
        `addImageWindow` and records the **last** as front; this row opens two and records
        the **first**. The one statement between them is `arrangeWindows:341`'s
        `imp.getWindow().toFront()` on a *third* window, which on Windows is a request the
        window manager may refuse and which re-orders the `WINDOW_ACTIVATED` events that
        `ImageWindow.focusGained:598` and `windowActivated:610` turn back into
        `setCurrentWindow`. This harness has no activation at all — a shown window is
        current until the next one is shown — so it ends on XZ.

        **What would settle it**: one driven run with `IJ.debugMode` on, which makes
        `ImageWindow.java:603` log `windowActivated: <title>` for every activation, read in
        order. That needs the `desktop` lock, and `docs/agents/measuring.md` is the rule.
        """
        self.xz_image.set_processor(views.xz_title, views.xz.pixels,   # :258, :261
                                    views.xz.image_type)
        self.yz_image.set_processor(views.yz_title, views.yz.pixels,   # :283, :286
                                    views.yz.image_type)
        # `:289`'s `calibrate()` already ran inside `update_views`, which is where ij1 has
        # it; `install_views` is everything after it.
        if self.yz_image.get_window() is None:                    # :290
            self.yz_image.show()                                  # :291
            canvas = self.yz_image.get_canvas()                   # :292
            canvas.add_key_listener(self)                         # :293
            canvas.add_mouse_listener(self)                       # :294
            canvas.add_mouse_motion_listener(self)                # :295
            canvas.set_custom_roi(True)                           # :296
            Orthogonal_Views.yz_id = self.yz_image.id             # :297
        else:
            canvas = self.yz_image.get_window().get_canvas()      # :299
            canvas.set_custom_roi(True)                           # :300
        if self.xz_image.get_window() is None:                    # :302
            self.xz_image.show()                                  # :303
            canvas = self.xz_image.get_canvas()                   # :304
            canvas.add_key_listener(self)                         # :305
            canvas.add_mouse_listener(self)                       # :306
            canvas.add_mouse_motion_listener(self)                # :307
            canvas.set_custom_roi(True)                           # :308
            Orthogonal_Views.xz_id = self.xz_image.id             # :309
        else:
            canvas = self.xz_image.get_window().get_canvas()      # :311
            canvas.set_custom_roi(True)                           # :312

    def arrange_windows(self, sticky):
        """arrangeWindows, `:317-351` — YZ to the right of XY, XZ below it.

            if ((xyX!=loc.x)||(xyY!=loc.y)) { … }

        **The whole method is inside that test**, so it is a no-op from the second call
        until the XY window moves. That is the only reason it is cheap enough to call from
        `windowActivated`, `focusGained`, `focusLost` and every `exec`.

        **And the first call does not always run**, which is `:42`'s initialisers read
        carefully: `xyX` and `xyY` start at **0**, so a source window whose origin is
        literally `(0, 0)` compares equal on the first pass and the method does nothing —
        no arrangement, and no `:346` `setSlice(nSlices/2)`, so the first view is a section
        through slice 1 rather than through the middle of the stack. That is ij1's and is
        transcribed as written. Nothing a user does produces it (`ImageWindow`'s cascade
        starts beside the main window), and a test that opens a window with `show=False`
        does — which is how it was found.

        `command-effects.tsv:186` is this method's cell: ADR 0014's XY window is at
        `1564,137` and is 170 wide on specimen a, so `:331`'s
        `yzWin.setLocation(xyX+xyWin.getWidth(), xyY)` puts the YZ window at `1734,137` —
        which is the `img.win=1734,137,153,124` the reference recorded, origin for origin.

        **The two 2500 ms spin-waits (`:325-329`, `:333-337`) are the thread showing
        through** and have no counterpart here. They exist because ij1's `exec` runs on the
        worker thread while `show()` hands the window to AWT's dispatch thread, so the
        window may not exist yet; `install_views` above calls `show()` on this thread and
        `get_window()` is non-null when it returns. Transcribed as the two reads the loops
        settle on, and the absence is `run`'s thread paragraph rather than a second one.

        `:340-349`'s `firstTime` block raises the XY window and sends it to the middle slice
        — which is what makes the first view a section through the centre of the stack
        rather than through slice 1. `sliceSet` is written only by `setCrossLoc:1006`, an
        API method no row reaches, so the `!sliceSet` term is true on every click.
        """
        xy_win = self.imp.get_window()                            # :318
        if xy_win is None:                                        # :319
            return
        loc = xy_win.bounds()                                     # :320
        if self.xy_x != loc[0] or self.xy_y != loc[1]:            # :321
            self.xy_x = loc[0]                                    # :322
            self.xy_y = loc[1]                                    # :323
            yz_win = self.yz_image.get_window()                   # :324-329
            if yz_win is not None:                                # :330
                yz_win.set_location(self.xy_x + loc[2], self.xy_y)   # :331
            xz_win = self.xz_image.get_window()                   # :332-337
            if xz_win is not None:                                # :338
                xz_win.set_location(self.xy_x, self.xy_y + loc[3])   # :339
            if self.first_time:                                   # :340
                self.imp.get_window().to_front()                  # :341
                if not self.slice_set and self.imp.current_slice == 1:   # :342
                    if self.hyperstack:                           # :343
                        self.imp.set_position(self.imp.position[0],   # :344
                                              self.imp.n_slices // 2,
                                              self.imp.position[2])
                    else:
                        self.imp.set_slice(self.imp.n_slices // 2)   # :346
                self.first_time = False                           # :348

    def update_magnification(self, x, y):
        """updateMagnification, `:213-244` — zoom the two views to the XY window's scale.

            while (xz_mag<magnification) { xz_ic.zoomIn(xz_ic.screenX(x), …); … }
            while (xz_mag>magnification) { xz_ic.zoomOut(…); … }

        Two `while` loops per view, walking `ImageCanvas`' 23-rung ladder one rung at a time
        until the derived canvas reads the same magnification as the source's. **Neither
        loop runs on either ADR 0014 specimen**: the precondition's `mag=1`, both derived
        windows open at 1.0 through `image_window.initial_mag`, and `1.0 < 1.0` is false in
        both directions — so the cell this row is graded by cannot tell a correct
        transcription from an empty method. It is written out anyway, and `arat`'s two
        readings are why it is worth the lines: `:221`'s `zcoord` and `:235`'s are the same
        expression computed twice with `flipXZ` consulted only the first time, so a flipped
        XZ view zooms about a row the YZ view does not.

        `magnification` is a **local** here (`:214`, `win.getCanvas().getMagnification()`)
        and shadows the field `run:111` wrote; the field is never read. Spelled as ij1 has
        it, which is why the name appears twice in this class and means two things.

        The two early returns (`:217`, `:232`) are for a view whose window has gone, which
        `dispose` is the only producer of.
        """
        magnification = self.win.get_canvas().get_magnification()   # :214
        z = self.imp.current_slice - 1                            # :215
        xz_win = self.xz_image.get_window()                       # :216
        if xz_win is None:                                        # :217
            return
        xz_ic = xz_win.get_canvas()                               # :218
        xz_mag = xz_ic.get_magnification()                        # :219
        arat = self.az / self.ax                                  # :220
        # `(int)` and not `Math.round`, unlike `updateCrosses:789` — two methods computing
        # the same quantity two different ways, in ij1's own source, which is why neither
        # can be factored into the other.
        zcoord = int(arat * z)                                    # :221
        if self.flip_xz:                                          # :222
            zcoord = int(arat * (self.imp.n_slices - z))
        while xz_mag < magnification:                             # :223
            xz_ic.zoom_in(xz_ic.screen_x(x), xz_ic.screen_y(zcoord))   # :224
            xz_mag = xz_ic.get_magnification()                    # :225
        while xz_mag > magnification:                             # :227
            xz_ic.zoom_out(xz_ic.screen_x(x), xz_ic.screen_y(zcoord))   # :228
            xz_mag = xz_ic.get_magnification()                    # :229
        yz_win = self.yz_image.get_window()                       # :231
        if yz_win is None:                                        # :232
            return
        yz_ic = yz_win.get_canvas()                               # :233
        yz_mag = yz_ic.get_magnification()                        # :234
        zcoord = int(arat * z)                                    # :235
        while yz_mag < magnification:                             # :236
            yz_ic.zoom_in(yz_ic.screen_x(zcoord), yz_ic.screen_y(y))   # :237
            yz_mag = yz_ic.get_magnification()                    # :238
        while yz_mag > magnification:                             # :240
            yz_ic.zoom_out(yz_ic.screen_x(zcoord), yz_ic.screen_y(y))   # :241
            yz_mag = yz_ic.get_magnification()                    # :242

    # -- the loop -----------------------------------------------------------

    def get_stack(self):
        """getStack, `:134-166` — `imp.getStack()` for a stack, a rebuild for a hyperstack.

        The `else` at `:164-165` is the whole of what a plain stack takes, and the
        hyperstack arm (`:135-163`) reads one Z column out of a five-dimensional image,
        blending composite channels via `composite_image.update_image` under
        `IJ.COMPOSITE` or extracting single-channel slices otherwise.
        """
        if self.imp.is_hyperstack():                              # :135
            slices = self.imp.n_slices                            # :136
            c, z, t = self.imp.position                           # :137-139
            mode = self.imp.display_mode if self.imp.composite else -1  # :140
            self.rgb = mode == composite_image.COMPOSITE          # :141
            cm = (None if self.rgb
                  else self.imp.get_color_model().palette)        # :142
            if cm is not None and self.fp1 is not None and self.fp1.bit_depth != 24:  # :143
                self.fp1.palette = cm                             # :144
                if self.fp2 is not None:
                    self.fp2.palette = cm                         # :145
            stack = image_stack.stack_of(self.imp)                # :147
            stack2 = image_stack.Stack(self.imp.width, self.imp.height, None)  # :148
            for i in range(1, slices + 1):                        # :149
                if self.rgb:                                      # :150
                    self.imp.set_position(c, i, t)                # :151
                    stack2.add_slice_processor(                   # :152
                        Plane(composite_image.update_image(self.imp),
                              image_plus.COLOR_RGB)
                    )
                else:                                             # :153
                    index = self.imp.stack_index(c, i, t)         # :154
                    stack2.add_slice_processor(stack.get_processor(index))  # :155
            if self.rgb:                                          # :158
                self.imp.set_position(c, z, t)                    # :159
            self.current_channel = c                              # :160
            self.current_frame = t                                # :161
            self.current_mode = mode                              # :162
            return stack2                                         # :163
        return image_stack.stack_of(self.imp)                     # :165

    def update(self):
        """update, `:724-727` — `synchronized void update() { notify(); }`, and the loop.

        Two ij1 methods in one, and `run`'s docstring is where the reason is: `exec` is on
        a worker thread there and on the caller's here, because its first observable act is
        `yz_image.show()` and Qt will not build a widget off the GUI thread. So this is
        `notify()` **and** `run:1028-1029`'s `if (!done) exec();` — the two statements that
        are always one hop apart in ij1 — and the `done` test is kept because `dispose:581`
        sets the flag before it notifies and every caller below is a listener that
        `dispose` may have just unsubscribed.

        Nine callers, which is what makes this the class's hub: `run:129`, `mouseDragged
        :687`, `keyPressed:832`, `imageUpdated:858`, `commandExecuting:879`/`:889`,
        `adjustmentValueChanged:923`, `mouseWheelMoved:932` and `setCrossLoc:1011`.

        **One of the nine re-enters, and the nesting is a second-order effect of the same
        fusion.** `arrangeWindows:346` calls `imp.setSlice`, which fires `imageUpdated`,
        which calls this. In ij1 that notification is delivered by
        `EventQueue.invokeLater` (`ij1/event_listener.py` §2 is where that is measured), so
        it reaches the worker **after** `exec` has returned and wakes a second, sequential
        pass; here `notify_listeners` is synchronous, so the second pass is **nested**
        inside the first. Both run `exec` exactly twice and leave the same state, because
        the second pass finds both windows already shown and
        `arrangeWindows:321`'s origin test already satisfied — so every statement it
        repeats is idempotent. Named rather than guarded: a re-entrancy flag would be a
        statement ij1 has not got, protecting against a recursion two levels deep whose
        result both sides agree on.
        """
        if not self.done:                                         # :1028
            self.exec()                                           # :1029

    def exec(self):
        """exec, `:729-771` — clamp the crosshair, rebuild both views, draw three crosses.

        ij1's name, `exec` being a built-in function in Python and not a keyword, so there
        is nothing to rename and `port_barrier.transcribed_methods` finds it where it finds
        ij1's.

        `:730-731`'s `if (canvas==null) return;` is the guard that makes every method of
        this class safe to drive field-by-field from `orthogonal_views_survey._instance`,
        which sets no canvas.

        **The clamp at `:754-757` writes through `crossLoc`**, so a crosshair dragged off
        the image stays clamped after the drag rather than being clamped for the redraw
        alone — which is why `cross_loc` is a list here and `Point` is mutable there.

        `:766`'s `canvas.setCustomRoi(true)` is set on **every** redraw and not once at
        startup, because `ImageCanvas.setOverlay:1540` clears the flag whenever an overlay
        is set to null; a row that set it once would lose the guard the first time anything
        cleared the image's overlay.
        """
        if self.canvas is None:                                   # :730
            return                                                # :731
        width = self.imp.width                                    # :732
        height = self.imp.height                                  # :733
        if self.hyperstack:                                       # :734
            mode = composite_image.COMPOSITE                      # :735
            if self.imp.composite:                                # :736
                mode = self.imp.display_mode                      # :737
                if mode != self.current_mode:                     # :738
                    self.image_stack = None                       # :739
            if self.image_stack is not None:                      # :741
                c, _z, t = self.imp.position                      # :742-743
                if ((mode != composite_image.COMPOSITE and c != self.current_channel)
                        or t != self.current_frame):              # :744
                    self.image_stack = None                       # :745
        if self.image_stack is None:                              # :749
            self.image_stack = self.get_stack()                   # :750
        stack = self.image_stack                                  # :748
        arat = self.az / self.ax                                  # :751
        brat = self.az / self.ay                                  # :752
        p = self.cross_loc                                        # :753
        if p[1] >= height:                                        # :754
            p[1] = height - 1
        if p[0] >= width:                                         # :755
            p[0] = width - 1
        if p[0] < 0:                                              # :756
            p[0] = 0
        if p[1] < 0:                                              # :757
            p[1] = 0
        views = self.update_views(p, stack)                       # :758
        self.install_views(views)                                 # :758, the other half
        path = self.draw_cross(width, height, p)                  # :759-760
        if not self.done:                                         # :761
            if self.imp.overlay is None:                          # :762
                self.imp.set_overlay([])                          # :763
            self.set_overlay(self.imp, path)                      # :764
        self.canvas.set_custom_roi(True)                          # :766
        self.update_crosses(p[0], p[1], arat, brat,               # :767
                            n_slices=self.imp.n_slices,
                            slice_no=self.imp.current_slice)
        if self.sync_zoom:                                        # :768
            self.update_magnification(p[0], p[1])
        self.arrange_windows(Orthogonal_Views.sticky)             # :769
        self.initialized = True                                   # :770

    # -- the registries -----------------------------------------------------

    def add_listeners(self, canvas):
        """addListeners, `:168-177` — **the eight statements this row waited 293 tickets on**.

            canvas.addMouseListener(this);          :169
            canvas.addMouseMotionListener(this);    :170
            canvas.addKeyListener(this);            :171
            win.addWindowListener (this);           :172
            win.addMouseWheelListener(this);        :173
            win.addFocusListener(this);             :174
            ImagePlus.addImageListener(this);       :175
            Executer.addCommandListener(this);      :176

        Two halves and they landed 76 tickets apart.
        [#538](https://github.com/aseeber/PyFiji/issues/538) built `:175-176`, the two
        registries ij1 owns, which are in `ij1/image_plus.py` and `ij1/executer.py` and
        reached here through `ij1/event_listener.py`'s subscribe helpers;
        [#614](https://github.com/aseeber/PyFiji/issues/614) built `:169-174`, which are
        `java.awt.Component`'s and `java.awt.Window`'s and are
        `ij1/awt_listener.ListenerRegistries`.

        **`win` is the field and not the argument**, which is the one thing about this
        method a reader has to notice: `:172-174` registers on `this.win` while `:169-171`
        registers on whatever canvas was passed. `run:108-109` sets both one statement
        apart, so they agree on the only call ij1 makes — and `updateViews:293-295` is the
        *second* caller of three of these six, on a canvas that is not this one.
        """
        from pyfiji.ij1 import executer

        canvas.add_mouse_listener(self)                           # :169
        canvas.add_mouse_motion_listener(self)                    # :170
        canvas.add_key_listener(self)                             # :171
        self.win.add_window_listener(self)                        # :172
        self.win.add_mouse_wheel_listener(self)                   # :173
        self.win.add_focus_listener(self)                         # :174
        image_plus.add_image_listener(self)                       # :175
        executer.add_command_listener(self)                       # :176

    def dispose(self):
        """dispose, `:579-640` — unsubscribe from eight registries and close two windows.

        **Called from four places and three of them are listeners it is about to
        unsubscribe**: `run:67`/`:70` (a second click), `keyPressed:822` (Escape),
        `windowClosing:906` and `imageClosed:847`. That is the case
        `awt_listener.ListenerRegistries.dispatch` copies the registry for — property 5 of
        that module's docstring — and it is not hypothetical here.

        `:580-583`'s `synchronized { done = true; notify(); }` is the flag and the wake.
        The wake is what stops ij1's worker thread; with `update` fused there is nothing to
        wake, so the flag is set and the `notify` is the thread paragraph's. The flag
        matters on its own: `exec:761`, `updateCrosses:796`/`:810` and `windowClosing:905`
        all read it, and it is what keeps a half-disposed instance from drawing a cross on
        an image it has just closed.

        `:584-593` removes the cross from the XY image and leaves everything else the user
        had — `overlay.size()==0` nulls the overlay, otherwise `imp.draw()` repaints it. The
        `setCustomRoi(true)` at `:589` is **ij1's own bug and is transcribed as written**:
        every other reset in this method passes false, and this one re-arms the guard on the
        image the plug-in is letting go of, so a disposed XY canvas keeps ignoring presses
        for as long as it has an overlay. `:599` sets it false two statements later on the
        same canvas, so the damage is undone by a path that only runs when `canvas!=null` —
        which it always is after `run:109`.

        `:634`'s `win.setResizable(true)` has no counterpart: nothing in this class ever
        made the window non-resizable, so it restores a state it did not change, and
        `ui/image_window.ImageWindow` has no resizable flag to restore.
        """
        from pyfiji.ij1 import executer, overlay as overlay_mod

        self.done = True                                          # :581
        marks = self.imp.overlay                                  # :584
        if marks is not None:                                     # :585
            overlay_mod.remove_named(marks, CROSS)                # :586
            ic = self.imp.get_canvas()                            # :587
            if ic is not None:                                    # :588
                ic.set_custom_roi(True)                           # :589, see the docstring
            if len(marks) == 0:                                   # :590
                self.imp.set_overlay(None)                        # :591
            else:
                self.imp.draw()                                   # :593
        if self.canvas is not None:                               # :595
            self.canvas.remove_mouse_listener(self)               # :596
            self.canvas.remove_mouse_motion_listener(self)        # :597
            self.canvas.remove_key_listener(self)                 # :598
            self.canvas.set_custom_roi(False)                     # :599
        self.xz_image.set_overlay(None)                           # :601
        win1 = self.xz_image.get_window()                         # :602
        if win1 is not None:                                      # :603
            win1.remove_mouse_wheel_listener(self)                # :604
            ic = win1.get_canvas()                                # :605
            if ic is not None:                                    # :606
                ic.remove_key_listener(self)                      # :607
                ic.remove_mouse_listener(self)                    # :608
                ic.remove_mouse_motion_listener(self)             # :609
                ic.set_custom_roi(False)                          # :610
        self.xz_image.changes = False                             # :613
        self.xz_image.close()                                     # :614
        self.yz_image.set_overlay(None)                           # :615
        win2 = self.yz_image.get_window()                         # :616
        if win2 is not None:                                      # :617
            win2.remove_mouse_wheel_listener(self)                # :618
            ic = win2.get_canvas()                                # :619
            if ic is not None:                                    # :620
                ic.remove_key_listener(self)                      # :621
                ic.remove_mouse_listener(self)                    # :622
                ic.remove_mouse_motion_listener(self)             # :623
                ic.set_custom_roi(False)                          # :624
        self.yz_image.changes = False                             # :627
        self.yz_image.close()                                     # :628
        image_plus.remove_image_listener(self)                    # :629
        executer.remove_command_listener(self)                    # :630
        self.win.remove_window_listener(self)                     # :631
        self.win.remove_mouse_wheel_listener(self)                # :632
        self.win.remove_focus_listener(self)                      # :633
        # `:634` — `win.setResizable(true)`. See the docstring.
        Orthogonal_Views.instance = None                          # :635
        Orthogonal_Views.previous_id = self.imp.id                # :636
        Orthogonal_Views.previous_x = self.cross_loc[0]           # :637
        Orthogonal_Views.previous_y = self.cross_loc[1]           # :638
        self.image_stack = None                                   # :639

    # -- the row ------------------------------------------------------------

    def run(self, arg):
        """run, `:59-132` — thirty statements, and **the row runs as of #614**.

            win = imp.getWindow();
            canvas = win.getCanvas();
            addListeners(canvas);          // :110 -- where this row stopped for 293 tickets
            magnification = canvas.getMagnification();
            ...
            thread = new Thread(this, "Orthogonal Views");
            thread.start();
            IJ.wait(100);
            update();

        Both of the row's own refusals to the user are here — `:79`'s *"This command
        requires a stack…"* and `:105`'s *"Z spacing … is too large."* — because a row that
        stopped before reproducing ij1's own error messages would be answering a different
        question from the one the user asked.

        **The `instance!=null` block (`:65-77`) is live now and used to be dead.** `:90` is
        what sets `instance` and `:90` was below the old refusal, so the static could never
        become non-null and the whole branch was transcribed-but-unreachable. It is what a
        *second* click on this row does — on the same image it disposes, on a different
        stack it disposes and starts again, on a non-stack it raises the existing window —
        and `tests/test_orthogonal_views.py` §7 drives all three.

        **`:126-128`'s thread is declared and not started**, which is the one statement of
        this method that is not transcribed as written:

            thread = new Thread(this, "Orthogonal Views");   // :126
            thread.start();                                  // :127
            IJ.wait(100);                                    // :128

        ij1 puts `exec` on a worker because AWT must not block its dispatch thread, and
        `update()` is `notify()` — the Runnable at `:1022-1031` is a `wait()` loop that calls
        `exec` whenever it is woken. **`exec`'s own work makes that impossible here and the
        reason is measurable**: `updateViews:291` is `yz_image.show()`, which in this port
        reaches `image_plus.show_listener` and builds a `QWidget`, and Qt forbids creating a
        widget off the GUI thread. `executer` does start real threads for commands and
        marshals back (`ui/command_thread.marshal`), so the machinery exists and the cost of
        using it here would be a marshal per `show`, per `repaint` and per `setLocation` —
        on a method whose every caller is already a Qt handler. So `update()` below is
        `notify()` and the loop body fused, `exec` runs on the caller, and the state a cell
        can see is identical; what is lost is `:128`'s 100 ms and the `ms` column, which no
        test here grades. The Runnable loop is **not** written: a loop nothing starts is the
        shape [#607](https://github.com/aseeber/PyFiji/issues/607) found two defects inside,
        and a declared absence is cheaper than five statements no reader can check.
        """
        from pyfiji.ij1 import macro

        self.imp = imp = IJ.get_image()                           # :60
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
            if imp is Orthogonal_Views.instance.imp:              # :66
                Orthogonal_Views.instance.dispose()               # :67
                return                                            # :68
            elif is_stack:                                        # :69
                Orthogonal_Views.instance.dispose()               # :70
                if IJ.is_macro():                                 # :71
                    # `IJ.wait(1000)` — a second for AWT to finish closing the two windows
                    # `dispose` just asked to close, which a macro would otherwise race.
                    # `dispose` here closes them synchronously, so the wait is transcribed
                    # as the call it is and `ij1/ij.py`'s `wait` is `time.sleep`.
                    IJ.wait(1000)
            else:
                win = (Orthogonal_Views.instance.imp.get_window() # :73
                       if Orthogonal_Views.instance.imp is not None else None)
                if win is not None:                               # :74
                    win.to_front()
                return                                            # :75
        if not is_stack:                                          # :78
            IJ.error("Orthogonal Views",                          # :79
                     "This command requires a stack, or a hyperstack with Z>1.")
            return                                                # :80
        yz_image = window_manager.WindowManager.get_image(Orthogonal_Views.yz_id)   # :82
        self.rgb = imp.bit_depth() == 24 or self.hyperstack       # :83
        yz_bit_depth = 24 if self.hyperstack else imp.bit_depth()  # :84
        if (yz_image is None or yz_image.height != imp.height     # :85
                or yz_image.bit_depth() != yz_bit_depth):
            # `:86`, and ~~*"an `ImagePlus` with no processor, which ADR 0007's image cannot
            # be"*~~ — that reading expired when
            # [#526](https://github.com/aseeber/PyFiji/issues/526) built
            # `ImagePlus.createImagePlus` for `flatten`, whose whole point is a carrier
            # whose `getWidth()` is 0. So the two outputs are made here, as ij1 makes them,
            # and `install_views` fills them at the statement ij1 fills them at
            # (`:258`/`:283`'s `setProcessor`). `update_views` still returns a `Views`
            # record, because that is what the reference grades and what `install_views`
            # consumes. With both static IDs at 0 the first disjunct is always true on a
            # first click, and `:297`/`:309` are what make a second one find a window.
            yz_image = imp.create_image_plus()                    # :86
        xz_image = window_manager.WindowManager.get_image(Orthogonal_Views.xz_id)   # :87
        if (xz_image is None or xz_image.width != imp.width       # :88
                or xz_image.bit_depth() != yz_bit_depth):
            xz_image = imp.create_image_plus()                    # :89
        self.yz_image, self.xz_image = yz_image, xz_image
        Orthogonal_Views.instance = self                          # :90
        mode = imp.display_mode if imp.composite else -1          # :91
        if mode == composite_image.COMPOSITE:                     # :92
            plane = Plane(composite_image.update_image(imp),
                          image_plus.COLOR_RGB)
        else:
            plane = imp.processor()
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
        # `ij1/image_canvas.py:204` — so the line after them was a fact about `addListeners`
        # and not about the window. ij1 stores both on the instance; they are stored here
        # too, because `dispose:595-634` reads them and `addListeners` reads `win` off the
        # field rather than off its own argument.
        self.win = imp.get_window()                               # :108
        self.canvas = self.win.get_canvas() if self.win is not None else None   # :109
        self.add_listeners(self.canvas)                           # :110
        self.magnification = self.canvas.get_magnification()      # :111
        imp.delete_roi()                                          # :112
        r = self.canvas.get_src_rect()                            # :113
        if imp.id == Orthogonal_Views.previous_id:                # :114
            self.cross_loc = [Orthogonal_Views.previous_x,        # :115
                              Orthogonal_Views.previous_y]
        else:
            # Integer division on both terms, which is `Rectangle.width/2` in Java and is
            # the same answer for a non-negative width. A list rather than a tuple because
            # ij1's `Point` is mutable and four statements write through it:
            # `exec:754-757`'s clamp, `mouseDragged`'s three arms, `keyPressed`'s four
            # nudges and `setCrossLoc`.
            self.cross_loc = [r[0] + r[2] // 2, r[1] + r[3] // 2]   # :117
        self.image_stack = self.get_stack()                       # :118
        self.calibrate()                                          # :119
        if self.create_processors(self.image_stack):              # :120
            # `:121-125` — `ip.isColorLut() || ip.isInvertedLut()` copies the source's
            # `ColorModel` onto both projections. **Not transcribed and named here**: ADR
            # 0007 keeps the palette on the `ImagePlus` rather than on the plane, so there
            # is no `setColorModel` on a `Plane` to call; the two output images take the
            # source's LUT at `install_views` through `set_processor`'s own type, which is
            # the same answer for a ramp and a different one for `blobs.gif`'s inverting
            # LUT. `ui/canvas.py`'s own palette gap is the same ADR 0007 seam and is named
            # in that module's docstring.
            # `:126-128`'s thread — see this method's docstring.
            self.update()                                         # :129
        else:
            self.dispose()                                        # :131

    # -- the listener bodies ------------------------------------------------
    # Twenty-six callbacks over ten interfaces, `:642-943`. **Thirteen of them are
    # empty in ij1** and are written out here anyway: an interface with a hole in it is
    # not an interface, `awt_listener.ListenerRegistries.dispatch` calls the name it is
    # given, and a reader diffing this file against `Orthogonal_Views.java` should find
    # thirteen `pass` statements where ij1 has thirteen `{}`. The count is derived by
    # `tests/test_orthogonal_views.py` off the pinned source, never by eye.

    def mouse_clicked(self, e):
        """mouseClicked, `:642-643` — empty. And **nothing in this port can call it**:
        AWT synthesises a click on the release and Qt has no such event, which is
        `ui/awt_events.DISAGREEMENTS["mouseClicked"]`. The body being empty is why that
        entry is a declaration rather than a defect."""

    def mouse_entered(self, e):
        """mouseEntered, `:645-646` — empty."""

    def mouse_exited(self, e):
        """mouseExited, `:648-649` — empty."""

    def mouse_pressed(self, e):
        """mousePressed, `:651-655` — **snapshot the XY source rectangle, then drag.**

            ImageCanvas xyCanvas = imp.getCanvas();
            startingSrcRect = (Rectangle)xyCanvas.getSrcRect().clone();
            mouseDragged(e);

        The canvas is read off the **image** and not off `e.getSource()`, so a press on
        either derived view also re-snapshots the XY rectangle — which is what makes
        `mouseReleased`'s test *did the user scroll the XY image* answer no for a drag that
        started anywhere else.

        `clone()` is why `list(...)` is here: `get_src_rect` returns the canvas's own
        mutable list (`image_canvas.ImageCanvas.src_rect`'s note) and a reference would
        track every later pan, leaving `mouseReleased` comparing a rectangle with itself.
        """
        xy_canvas = self.imp.get_canvas()                         # :652
        self.starting_src_rect = list(xy_canvas.get_src_rect())   # :653
        self.mouse_dragged(e)                                     # :654

    def mouse_dragged(self, e):
        """mouseDragged, `:657-688` — **the crosshair follows whichever canvas was dragged.**

            if (IJ.spaceBarDown()) return;
            if (e.getSource().equals(canvas)) crossLoc = canvas.getCursorLoc();
            else if (e.getSource().equals(xz_image.getCanvas())) { … }
            else if (e.getSource().equals(yz_image.getCanvas())) { … }
            update();

        Three sources, one listener object, and `install_views:293-295` is what put it on
        the other two canvases. `Object.equals` on an `ImageCanvas` is reference identity —
        the class overrides neither `equals` nor `hashCode` — so the three tests are `is`.

        **`crossLoc` is replaced on the XY arm and written through on the other two**
        (`:661` against `:663`/`:674`), which is ij1's own asymmetry: a drag on the source
        moves both coordinates and a drag on a derived view moves one and changes the
        *slice*. `getCursorLoc()` is the canvas's own `xMouse`/`yMouse`, which
        `ui/canvas.py:_moved` wrote one handler earlier — so the event's own `getX()` is
        never read on any of the three arms.

        `IJ.spaceBarDown()` is false for every gesture this port can make
        (`ij1/ij.py`'s own note), so `:658`'s pan guard is a live read with one answer.

        The hyperstack arms (`:667-668`, `:682-683`) are `setPosition`, which exists here;
        they are unreachable while `get_stack` refuses on a hyperstack and are transcribed
        rather than refused, because the refusal is one method away and naming it twice
        would put two sentences on one absence.
        """
        if IJ.space_bar_down():                                   # :658
            return                                                # :659
        if e.source is self.canvas:                               # :660
            self.cross_loc = list(self.canvas.get_cursor_loc())   # :661
        elif e.source is self.xz_image.get_canvas():              # :662
            self.cross_loc[0] = self.xz_image.get_canvas().get_cursor_loc()[0]   # :663
            pos = self.xz_image.get_canvas().get_cursor_loc()[1]  # :664
            self._set_slice_from(pos)                             # :665-670
        elif e.source is self.yz_image.get_canvas():              # :671
            if self.rotate_yz:                                    # :673
                self.cross_loc[1] = self.yz_image.get_canvas().get_cursor_loc()[0]   # :674
                pos = self.yz_image.get_canvas().get_cursor_loc()[1]   # :675
            else:
                self.cross_loc[1] = self.yz_image.get_canvas().get_cursor_loc()[1]   # :677
                pos = self.yz_image.get_canvas().get_cursor_loc()[0]   # :678
            self._set_slice_from(pos)                             # :680-685
        self.update()                                             # :687

    def _set_slice_from(self, pos):
        """`:665-670` and `:680-685`, which are the same five statements twice.

            int z = (int)Math.round(pos/az);
            int slice = flipXZ?imp.getNSlices()-z:z+1;
            if (hyperstack) imp.setPosition(imp.getChannel(), slice, imp.getFrame());
            else imp.setSlice(slice);

        **PyFiji's own method, and ij1's duplication is why.** The two copies are
        character-identical in `Orthogonal_Views.java`; writing them twice here would make
        `port_barrier` count two methods ij1 does not have and would double every later
        correction. Named with a leading underscore so `claim_audit` and `port_barrier` do
        not look for an ij1 method of this name — the convention `ij1/grid.py`'s helpers
        already use.

        `imp.setSlice` clamps out of range itself (`ImagePlus.java:1480-1489`), which is
        what keeps a drag past the end of an XZ view from asking for slice 0.
        """
        z = _java_round(pos / self.az)                            # :665
        slice_no = (self.imp.n_slices - z) if self.flip_xz else (z + 1)   # :666
        if self.hyperstack:                                       # :667
            self.imp.set_position(self.imp.position[0], slice_no,  # :668
                                  self.imp.position[2])
        else:
            self.imp.set_slice(slice_no)                          # :670

    def mouse_released(self, e):
        """mouseReleased, `:690-722` — **scroll the two views by however far XY scrolled.**

            if (srcRect.x!=startingSrcRect.x || srcRect.y!=startingSrcRect.y) { … }

        The whole body is inside that test, so a release that did not follow a pan does
        nothing. `dy` moves the YZ view and `dx` moves the XZ one, each clamped to its own
        image.

        **`:703` is a defect in ij1 and is transcribed as written.** The `rotateYZ` arm
        tests `yzSrcRect.x > yz_image.getWidth()-yzSrcRect.width` and then assigns
        `yzSrcRect.**y**` — the one line of this method where the two coordinates are
        mixed, so a rotated YZ view scrolled past its right edge jumps vertically instead
        of stopping. `rotateYZ` is false unless `Edit ▸ Options ▸ DICOM...` set it, which
        is a dialog this port names absent, so no click here reaches it.

        `repaint()` on both (`:711`, `:720`) is the caller's in this port, exactly as
        `image_canvas.ImageCanvas`'s docstring says of every `repaint` in that class;
        `ImagePlus.draw` is the seam and is called instead.

        **`getSrcRect()` is read two different ways here and ij1 cannot tell them apart.**
        `:692` only compares, and `:697`/`:714` **write through** the rectangle they are
        handed — ij1's `getSrcRect` returns the canvas's own `Rectangle` field, so
        `yzSrcRect.y += dy` scrolls the view. PyFiji's `get_src_rect` returns a 4-tuple
        copy (`image_canvas.ImageCanvas`'s own note is why the field is a list and the
        accessor is not), so the three writing sites reach `canvas.src_rect` and the
        comparing one keeps the accessor. Getting that backwards is a scroll that silently
        does nothing, and the only thing that catches it is driving the pair of events.
        """
        ic = self.imp.get_canvas()                                # :691
        src_rect = ic.get_src_rect()                              # :692
        if (src_rect[0] == self.starting_src_rect[0]              # :693
                and src_rect[1] == self.starting_src_rect[1]):
            return
        dy = src_rect[1] - self.starting_src_rect[1]              # :695
        yzic = self.yz_image.get_canvas()                         # :696
        yz_src = yzic.src_rect                                    # :697, the field
        if self.rotate_yz:                                        # :698
            yz_src[0] += dy                                       # :699
            if yz_src[0] < 0:                                     # :700
                yz_src[0] = 0                                     # :701
            if yz_src[0] > self.yz_image.width - yz_src[2]:       # :702
                yz_src[1] = self.yz_image.width - yz_src[2]       # :703, see the docstring
        else:
            yz_src[1] += dy                                       # :705
            if yz_src[1] < 0:                                     # :706
                yz_src[1] = 0                                     # :707
            if yz_src[1] > self.yz_image.height - yz_src[3]:      # :708
                yz_src[1] = self.yz_image.height - yz_src[3]      # :709
        self.yz_image.draw()                                      # :711
        dx = src_rect[0] - self.starting_src_rect[0]              # :712
        xzic = self.xz_image.get_canvas()                         # :713
        xz_src = xzic.src_rect                                    # :714, the field
        xz_src[0] += dx                                           # :715
        if xz_src[0] < 0:                                         # :716
            xz_src[0] = 0                                         # :717
        if xz_src[0] > self.xz_image.width - xz_src[2]:           # :718
            xz_src[0] = self.xz_image.width - xz_src[2]           # :719
        self.xz_image.draw()                                      # :720

    def mouse_moved(self, e):
        """mouseMoved, `:815-816` — empty, and the reason it is declared is
        `ui/awt_events.DISAGREEMENTS["move split"]`: Qt delivers one move event and this
        class's two motion callbacks do opposite amounts of work, so dispatching the wrong
        one would move the crosshair under a pointer with no button held."""

    def key_pressed(self, e):
        """keyPressed, `:818-834` — Escape disposes, shift-arrow nudges the crosshair.

            if (key==KeyEvent.VK_ESCAPE) { IJ.beep(); dispose(); }
            else if (IJ.shiftKeyDown()) { switch (key) { … } update(); }

        **The shift arm cannot fire in this port** and the read is live rather than
        inlined: `IJ.shiftKeyDown()` is false for every gesture here because
        `IJ.setKeyDown` has no caller — `ij1/ij.py:shift_key_down`'s own note, and the one
        place to fill in on the day `ImageJ.keyPressed:1111` arrives. The arm is written
        out so that day is one line of wiring and not a transcription.

        The `default: return;` at `:830` is why a shifted key that is not an arrow leaves
        without calling `update()` — a `break` would have redrawn for every shifted key.

        `VK_ESCAPE` arrives through `ui/awt_events.VK_FOR_QT`, which is the entry
        `DISAGREEMENTS` marks *changes an answer*: `Qt.Key_Escape` is `0x01000000` and
        `VK_ESCAPE` is 27, so a port comparing Qt's number against AWT's constant would
        never dispose.
        """
        key = e.key_code                                          # :819
        if key == awt_listener.VK_ESCAPE:                         # :820
            IJ.beep()                                             # :821
            self.dispose()                                        # :822
        elif IJ.shift_key_down():                                 # :823
            width, height = self.imp.width, self.imp.height       # :824
            if key == awt_listener.VK_LEFT:                       # :826
                self.cross_loc[0] -= 1
                if self.cross_loc[0] < 0:
                    self.cross_loc[0] = 0
            elif key == awt_listener.VK_RIGHT:                    # :827
                self.cross_loc[0] += 1
                if self.cross_loc[0] >= width:
                    self.cross_loc[0] = width - 1
            elif key == awt_listener.VK_UP:                       # :828
                self.cross_loc[1] -= 1
                if self.cross_loc[1] < 0:
                    self.cross_loc[1] = 0
            elif key == awt_listener.VK_DOWN:                     # :829
                self.cross_loc[1] += 1
                if self.cross_loc[1] >= height:
                    self.cross_loc[1] = height - 1
            else:
                return                                            # :830
            self.update()                                         # :832

    def key_released(self, e):
        """keyReleased, `:836-837` — empty."""

    def key_typed(self, e):
        """keyTyped, `:839-840` — empty, and nothing in this port dispatches it; see
        `ui/awt_events.DISAGREEMENTS["keyTyped"]`."""

    def action_performed(self, ev):
        """actionPerformed, `:842-843` — empty, and **the class subscribes to no
        `ActionListener` registry at all**: `addListeners:168-177` has no `addActionListener`
        and neither does `updateViews`. One of the eleven interfaces `:21-22` declares that
        nothing can ever call."""

    def image_closed(self, imp):
        """imageClosed, `:845-848` — any image closing tears the views down.

        **Any image, not this one.** The callback takes the image that closed and does not
        look at it, so closing an unrelated window while orthogonal views are open disposes
        them. That is ij1's behaviour and it is one `if` away from the obvious alternative;
        transcribed as written, and `dispose:614`/`:628` closing the two derived images is
        what makes the `!done` guard load-bearing rather than defensive — without it the
        first close would re-enter `dispose` twice."""
        if not self.done:                                         # :846
            self.dispose()                                        # :847

    def image_opened(self, imp):
        """imageOpened, `:850-851` — empty. **And it fires during this row's own run**:
        `install_views:291`/`:303` shows two images and `ImagePlus.show:535`'s
        `notifyListeners(OPENED)` reaches every subscriber, including this one, while
        `exec` is part way through. Empty is what keeps that harmless."""

    def image_updated(self, imp):
        """imageUpdated, `:853-860` — re-read the display range and redraw.

            if (imp==this.imp) { min = ip.getMin(); max = ip.getMax(); update(); }

        **The identity test is what stops this recursing**: `install_views` calls
        `setProcessor` on both derived images, `ImagePlus.setProcessor:778` fires
        `notifyListeners(UPDATED)`, and this listener is subscribed — so without `:854` a
        redraw would call `update()` twice per `exec` and `update()` calls `exec`. One `==`
        between a working row and a stack overflow, and it is ij1's."""
        if imp is self.imp:                                       # :854
            plane = imp.processor()                               # :855
            self.minimum, self.maximum = plane.range()            # :856-857
            self.update()                                         # :858

    def command_executing(self, command):
        """commandExecuting, `:862-895` — intercept two zooms and one flip.

            if (command.equals("In")||command.equals("Out")) { … return null; }
            else if (command.equals("Flip Vertically") && xz_image!=null) { … }
            else return command;

        A `CommandListener` returning `null` **swallows the command** (`Executer.java:57`'s
        chain), which is how `Image ▸ Zoom ▸ In [+]` over the XY image zooms about the
        crosshair instead of about the pointer: this handles it and the row never runs.

        `:878`'s `xyX=crossLoc.x; xyY=crossLoc.y;` writes the *crosshair* into the pair of
        fields `arrangeWindows:321` compares against the *window's origin* — one pair of
        fields carrying two unrelated quantities, so the next arrangement is guaranteed to
        think the window moved. Transcribed as written; `__init__`'s note on `xy_x` is the
        other half of it.

        `:882`'s `syncZoom = false` is permanent: zoom either derived view once and the two
        never follow the source's magnification again for the life of the instance.
        """
        from pyfiji.ij1.window_manager import WindowManager

        if command in ("In", "Out"):                              # :863
            cimp = WindowManager.current_image                    # :864
            if cimp is None:                                      # :865
                return command
            if cimp is self.imp:                                  # :866
                ic = self.imp.get_canvas()                        # :867
                if ic is None:                                    # :868
                    return None
                x = ic.screen_x(self.cross_loc[0])                # :869
                y = ic.screen_y(self.cross_loc[1])                # :870
                if command == "In":                               # :871
                    ic.zoom_in(x, y)                              # :872
                    if ic.get_magnification() <= 1.0:             # :873
                        self.imp.repaint_window()
                else:
                    ic.zoom_out(x, y)                             # :875
                    if ic.get_magnification() < 1.0:              # :876
                        self.imp.repaint_window()
                self.xy_x = self.cross_loc[0]                     # :878
                self.xy_y = self.cross_loc[1]
                self.update()                                     # :879
                return None                                       # :880
            elif cimp is self.xz_image or cimp is self.yz_image:  # :881
                self.sync_zoom = False                            # :882
                return command                                    # :883
            else:
                return command                                    # :885
        elif command == "Flip Vertically" and self.xz_image is not None:   # :886
            if self.xz_image is WindowManager.current_image:      # :887
                self.flip_xz = not self.flip_xz                   # :888
                self.update()                                     # :889
                return None                                       # :890
            else:
                return command                                    # :892
        else:
            return command                                        # :894

    def window_activated(self, e):
        """windowActivated, `:897-899` — `arrangeWindows(sticky)`, and nothing else."""
        self.arrange_windows(Orthogonal_Views.sticky)             # :898

    def window_closed(self, e):
        """windowClosed, `:901-902` — empty, and `ui/awt_events` dispatches no such event:
        AWT fires it after `dispose()` and Qt spells that `destroyed()`."""

    def window_closing(self, e):
        """windowClosing, `:904-907` — the title-bar X on the XY window tears the views down.

        **This is the case `awt_listener.dispatch`'s registry copy exists for**: the body
        calls `dispose`, which unsubscribes this object from the very registry being walked,
        and an implementation iterating the live list would skip or repeat whatever came
        after it. AWT gets the same guarantee from the multicaster being an immutable tree.
        """
        if not self.done:                                         # :905
            self.dispose()                                        # :906

    def window_deactivated(self, e):
        """windowDeactivated, `:909-910` — empty."""

    def window_deiconified(self, e):
        """windowDeiconified, `:912-914` — `arrangeWindows(sticky)`. Restoring the XY window
        from the taskbar brings the two views back beside it, because the origin the
        arrangement compares against has not moved and the two views have."""
        self.arrange_windows(Orthogonal_Views.sticky)             # :913

    def window_iconified(self, e):
        """windowIconified, `:916-917` — empty, which is why minimising the XY window leaves
        the two derived ones on screen."""

    def window_opened(self, e):
        """windowOpened, `:919-920` — empty, and not dispatched here; see
        `ui/awt_events.DISAGREEMENTS["windowOpened and windowClosed"]`."""

    def adjustment_value_changed(self, e):
        """adjustmentValueChanged, `:922-924` — `update()`, on any scrollbar move.

        **Subscribed to nothing.** `addListeners` has no `addAdjustmentListener` and
        neither does `updateViews`, so this is the second of the eleven interfaces at
        `:21-22` that nothing can call — `actionPerformed` being the first. What it *would*
        have been is the stack slider: moving it changes the slice and the two views are a
        function of the slice. ij1 gets that redraw from `imageUpdated` instead, which is
        subscribed and which `ImagePlus.setSlice` reaches.
        """
        self.update()                                             # :923

    def mouse_wheel_moved(self, e):
        """mouseWheelMoved, `:926-933` — a notch over a derived **window** moves the cross.

            if (e.getSource().equals(xz_image.getWindow())) crossLoc.y += e.getWheelRotation();
            else if (e.getSource().equals(yz_image.getWindow())) crossLoc.x += …;

        **The sources are windows, where `mouseDragged`'s are canvases** — because
        `addMouseWheelListener` was called on `win` (`:173`) and `addMouseListener` on the
        canvas (`:169`). AWT retargets a wheel event to the ancestor that has the listener,
        which is why a flick over a canvas arrives with the window as its source;
        `ui/canvas.py:wheelEvent` names that walk and makes it.

        **AND BOTH ARMS ARE UNREACHABLE IN IJ1 1.54p.** This object is registered as a
        `MouseWheelListener` on exactly one window — `addListeners:173`'s `win`, the **XY**
        window — and the two tests here are for the XZ and YZ windows, which nothing ever
        subscribes it to: `updateViews:293-295` and `:305-307` add key, mouse and
        mouse-motion listeners to the two derived **canvases** and no wheel listener to
        anything. So a notch over the source image reaches `:932`'s bare `update()` and a
        notch over either derived window reaches this method not at all. The matching
        evidence is in the teardown: `dispose:604` and `:618` call
        `removeMouseWheelListener` on the two derived windows, which are two no-ops on
        subscriptions that were never made, and `awt_listener.remove_mouse_wheel_listener`
        is transcribed as the free no-op AWT's `remove(null, l)` is for exactly this.

        Transcribed as written, because the arms are ij1's and a reader comparing the two
        files should find them. `tests/test_awt_listener.py` asserts the *unreachability*
        rather than the behaviour — the derived windows' wheel registries are empty after a
        click, and a notch over the source moves nothing.

        **No clamp here** — `exec:754-757` is the clamp, one `update()` later, so the field
        would be briefly out of range and never drawn that way.

        AWT's rotation is positive toward the user and Qt's delta is positive the other
        way; `ui/awt_events.wheel_event` is where the sign is turned round, and it is one
        of the three entries `DISAGREEMENTS` marks *changes an answer*.
        """
        if e.source is self.xz_image.get_window():                # :927
            self.cross_loc[1] += e.wheel_rotation                 # :928
        elif e.source is self.yz_image.get_window():              # :929
            self.cross_loc[0] += e.wheel_rotation                 # :930
        self.update()                                             # :932

    def focus_gained(self, e):
        """focusGained, `:935-939` — pull focus back to the XY canvas, then arrange.

            ImageCanvas ic = imp.getCanvas();
            if (ic!=null) canvas.requestFocus();

        **The test and the call are about different objects**, which is ij1's own: `ic` is
        read off the image and then thrown away, and the request goes to the field. They are
        the same canvas on every path that reaches here, so the line is a null check written
        against the wrong variable rather than a bug with an observable.

        `requestFocus()` has no counterpart: `ui/canvas.Canvas` sets no focus policy and
        cannot take focus, which is the divergence `ui/image_window.keyPressEvent` names —
        in this port the window holds the keys and dispatches them to the canvas's registry,
        so there is nothing for this statement to fix.
        """
        ic = self.imp.get_canvas()                                # :936
        if ic is not None:                                        # :937
            # `canvas.requestFocus()` — no counterpart, and the `if` is kept because the
            # read above is a real call and the guard is ij1's. See the docstring.
            pass
        self.arrange_windows(Orthogonal_Views.sticky)             # :938

    def focus_lost(self, e):
        """focusLost, `:941-943` — `arrangeWindows(sticky)`."""
        self.arrange_windows(Orthogonal_Views.sticky)             # :942

    @staticmethod
    def get_image():
        """`Orthogonal_Views.getImage()`, Orthogonal_Views.java:945-950."""
        if Orthogonal_Views.instance is not None:                 # :946
            return Orthogonal_Views.instance.imp                  # :947
        return None                                               # :949

    @staticmethod
    def get_image_id() -> int:
        """`Orthogonal_Views.getImageID()`, Orthogonal_Views.java:952-955."""
        img = Orthogonal_Views.get_image()                        # :953
        return img.id if img is not None else 0                   # :954

    @staticmethod
    def get_image_ids() -> list[int]:
        """`Orthogonal_Views.getImageIDs()`, Orthogonal_Views.java:958-967."""
        ids = [0, 0, 0]                                           # :959
        inst = Orthogonal_Views.get_instance()                    # :960
        if inst is None:                                          # :961
            return ids                                            # :962
        ids[0] = inst.imp.id if inst.imp is not None else 0       # :963
        ids[1] = inst.yz_image.id if inst.yz_image is not None else 0  # :964
        ids[2] = inst.xz_image.id if inst.xz_image is not None else 0  # :965
        return ids                                                # :966

    @staticmethod
    def stop() -> None:
        """`Orthogonal_Views.stop()`, Orthogonal_Views.java:969-972."""
        if Orthogonal_Views.instance is not None:                 # :970
            Orthogonal_Views.instance.dispose()                   # :971

    @staticmethod
    def start() -> None:
        """`Orthogonal_Views.start()`, Orthogonal_Views.java:974-977."""
        if Orthogonal_Views.instance is None:                     # :975
            IJ.run("Orthogonal Views")                            # :976

    @staticmethod
    def is_ortho_views_image(imp) -> bool:
        """`Orthogonal_Views.isOrthoViewsImage(ImagePlus)`, Orthogonal_Views.java:979-984."""
        inst = Orthogonal_Views.instance
        if imp is None or inst is None:                           # :980
            return False                                          # :981
        return imp is inst.imp or imp is inst.xz_image or imp is inst.yz_image  # :983

    @staticmethod
    def get_instance():
        """`Orthogonal_Views.getInstance()`, Orthogonal_Views.java:986-988."""
        return Orthogonal_Views.instance                          # :987

    def get_cross_loc(self) -> list[int]:
        """`Orthogonal_Views.getCrossLoc()`, Orthogonal_Views.java:990-996."""
        return [
            int(self.cross_loc[0]),                               # :992
            int(self.cross_loc[1]),                               # :993
            int(self.imp.current_slice) - 1,                      # :994
        ]

    def set_cross_loc(self, x: int, y: int, z: int) -> None:
        """`Orthogonal_Views.setCrossLoc(int, int, int)`, Orthogonal_Views.java:998-1012."""
        self.cross_loc = [int(x), int(y)]                         # :999
        slc = int(z) + 1                                          # :1000
        if slc != self.imp.current_slice:                         # :1001
            if self.hyperstack:                                   # :1002
                self.imp.set_position(
                    self.imp.position[0], slc, self.imp.position[2]
                )                                                 # :1003
            else:                                                 # :1004
                self.imp.set_slice(slc)                           # :1005
            self.slice_set = True                                 # :1006
        if self.initialized:                                      # :1008-1011
            self.update()

    def get_xz_image(self):
        """`Orthogonal_Views.getXZImage()`, Orthogonal_Views.java:1014-1016."""
        return self.xz_image                                      # :1015

    def get_yz_image(self):
        """`Orthogonal_Views.getYZImage()`, Orthogonal_Views.java:1018-1020."""
        return self.yz_image                                      # :1019


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one row, and **no `MENU_GAPS`** as of
#: [#614](https://github.com/aseeber/PyFiji/issues/614). `executer._register_module`'s
#: invariant is *"no module declares a label in both"*, so a module whose row has started
#: running moves the label across rather than keeping a sentence beside it; the mechanism
#: this row waited on is retired from `command_survey.MECHANISM_NAMES` on the same commit.
#:
#: The props entry is a bare class name, so the argument is empty and `run("")` is the live
#: path.
#:
#: **The label carries no `[H]`.** `IJ_Props.txt:157` is
#: `stacks11="Orthogonal Views[H]",ij.plugin.Orthogonal_Views`, and `Menus.addPlugInItem`
#: strips the bracketed shortcut before the label is registered — `ij1/menus.py:46` is the
#: note, and `Ctrl+Shift+H` is what the bracket becomes.
MENU_ROWS = {
    # IJ_Props.txt:157, stacks11
    "Orthogonal Views": "",
}
MENU_COMMAND = Orthogonal_Views

#: The row, because it is built. A label in `MENU_ROWS` and not here classifies as
#: `an unbuilt arm` and stays in the backlog (`command_survey.classify_row`).
BUILT_LABELS = tuple(MENU_ROWS)
