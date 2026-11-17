"""TRANSCRIPTION — ij/plugin/Selection.java, *"the commands in the Edit/Selection submenu"*.

1,106 lines and **twenty rows**, which makes it the third-largest class in Fiji's menu bar by
rows backed (`command_survey --pane mechanism`: `URLOpener` 38, `SimpleCommands` 26, this 20).
`run(String)`'s `arg.equals` chain at `:29-84` is twenty-one branches, and **eight** of them are
built here: `"all"` (`Select All`), `"none"` (`Select None`), `"add"` (`Add to Manager`),
`"ellipse"` (`Fit Ellipse`), `"hull"` (`Convex Hull`), `"mask"` (`Create Mask`), `"from"`
(`Create Selection`), and `"inverse"` (`Make Inverse`).

**THE TWO ARMS ARRIVED FOR UNRELATED REASONS AND NEITHER WOULD HAVE BUILT THE OTHER.** #621
came here from `Create Selection`'s own menu row; #612 came here from
`macros/ShowAllLuts.txt:16`, which is `run("Select All")` once per LUT inside a **macro in
another submenu**, so `Image ▸ Color ▸ Display LUTs` could not finish without an arm of this
class. A module can be a dependency of a row that is nowhere near it, and that is why
`MENU_ROWS` below is read as a set of labels rather than as one submenu's worth.

THIRTEEN ARMS STAY UNBUILT WITH NO SENTENCE, WHICH IS ADR 0018 SECTION 3
=======================================================================
`MENU_ROWS` below holds eight labels and `BUILT_LABELS` the same eight. The other thirteen
unbuilt arguments in `UNBUILT_ARGUMENTS` are **not** in `MENU_GAPS`: ADR 0018 §3 is that a
row with no transcription at all refuses as `NotBuilt` and gets no mechanism sentence, because a
sentence is a claim about *where* a walk stopped and nothing here has walked them.
`ij1/rotator.py:489`, `ij1/edm.py:87` and `ij1/straightener.py:23` are three modules that
already name this class for rows of their own and they are unchanged.

WHAT `"all"` COSTS, AND THE ONE STATEMENT OF IT THAT CAN REFUSE
===============================================================
`:40-44` is three calls:

    if (imp.okToDeleteRoi()) { imp.saveRoi(); imp.setRoi(0,0,imp.getWidth(),imp.getHeight()); }

`okToDeleteRoi` and `saveRoi` were built before this module existed
(`image_plus.py`'s own sections); `ImagePlus.setRoi` was **not**, and was a named absence in
`ImagePlus.paste`'s docstring, which had written down its own expiry — *"the day
`ImagePlus.setRoi` is transcribed, these are two of its call sites"*. It is, they are, and
they stay assignments, because switching them would add a `draw()` and a `RoiListener.CREATED`
that #613 ruled on at `hyper_stack_converter:234`.

`okToDeleteRoi` (`:41`) is the one statement of this arm that can still refuse here: it raises
by name for a multi-point selection on an image **with a window**, which a click on
`Select All` can meet and which `macros/ShowAllLuts.txt` cannot.

`"from"` — WHAT THE ROW IS, AND THE THREE WAYS IT ENDS
======================================================
`createSelectionFromMask:650-672` is a four-way fork over the current image:

1. **thresholded** (`ip.isThreshold()`, `:651`) → `ThresholdToSelection` and return. This is
   the arm both ADR 0014 specimens take, because the precondition sets `thr=51-199` and
   `thr=61259-62009`;
2. **not binary** (`:656`) → an `IJ.error` with a four-line message and no selection;
3. **binary** → a threshold is *assumed* from the LUT and `Prefs.blackBackground`, logged, and
   the same plugin run.

**Arm 3's threshold is where ADR 0007 bites and the deviation is declared rather than
smuggled.** `:667` is `ip.setThreshold(threshold, threshold, NO_LUT_UPDATE)` — a write to the
**processor**, which PyFiji does not have — and `:671` reads it straight back. Those two
statements are one here: the pair of numbers goes to `threshold_to_selection.convert` as
arguments. `ij1/threshold_to_selection.py`'s own docstring is the account.

ONE STATEMENT OF ARM 3 IS A LIVE READ WITH ONE ANSWER AND IT IS NOT A REFUSAL
=============================================================================
`:664` is `ip.isInvertedLut()` and `:665-666` is `Prefs.blackBackground`. Both are built here
— `ij1/prefs.py` has the key and `ij1/image_processor.py` has the LUT test — so arm 3 is
transcribed whole. What it cannot be is *checked*: `command-effects.tsv:112` is the only
measured cell this label has and it records arm 1 on both specimens, so arms 2 and 3 run on no
evidence but ij1's source. They are written out because a fork a reader can see is worth more
than an arm that silently does not exist, and this paragraph is where that is said.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import (blitter, image_plus, image_processor, image_statistics,
                        prefs, rank_filters, roi as roi_module, roi_decoder,
                        roi_manager, threshold_to_selection, undo)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `createSelectionFromMask:657-661` — the four lines of `IJ.error`'s message, joined with
#: `\n` as ij1 joins them. Spelled as the literal rather than built, because the only oracle
#: for a message is the source it was copied from and `tests/test_selection_create.py` diffs
#: it against `build/ij1src`.
NOT_A_MASK = ("This command creates a composite selection from\n"
              "a mask (8-bit binary image) or from an image\n"
              "thresholded using Image>Adjust>Threshold\n"
              "The current image is not a mask and has not\n"
              "been thresholded.")

#: The thirteen arguments `run` answers for and this port does not build, as the **words ij1
#: types** rather than as labels. `_refuse` raises on any of them so that a Python caller
#: reaching the class by hand gets the same answer a click gets; a click does not reach them
#: at all, because `MENU_ROWS` names the built labels and `executer.register_menu_rows` files
#: the rest as `NotBuilt`. See the module docstring on why there is no sentence per arm.
#:
#: **This tuple plus `MENU_ROWS`' eight arguments is the chain, and that is asserted rather
#: than counted**: `tests/test_macro_language.py` reads every `arg.equals` literal out of
#: `Selection.java:29-84` and requires the union to be exactly the twenty-one.
UNBUILT_ARGUMENTS = ("restore", "spline", "interpolate", "circle", "toarea",
                     "toline", "properties", "band", "tobox", "rotate",
                     "translate", "enlarge", "rect")


class Selection:
    """Selection, Selection.java:17-1106. `PlugIn` and `Measurements`, twenty rows.

    One instance field in ij1 that this port needs — `imp`, assigned by `run` at `:30` from
    `WindowManager.getCurrentImage()` — and seven statics that belong to arms nobody here
    takes (`bandSize`, `linec`, `fillc`, `lineWidth`, `smooth`, `adjust`, `translateX/Y`).
    The statics are not declared: ADR 0018 §3's rule for an arm with no transcription applies
    to its state as well, and a `lineWidth = 1` with no reader is a claim that the arm exists.
    """

    def __init__(self):
        self.imp = None

    def run(self, arg):
        """`run(String)`, Selection.java:29-84 — the twenty-one-way chain.

        The first three statements are not part of the chain and all three matter:
        `:30` takes the current image, `:31-34` answers `"add"` **before** the null check, and
        `:35-39` is the null check itself — whose own fork (`IJ.isMacro() && arg.equals
        ("none")`) is the one argument that is allowed to do nothing quietly with no image.

        **`"add"` is the only arm tested above the null check**, so
        `Edit ▸ Selection ▸ Add to Manager` reaches `addToRoiManager(null)` on an empty
        desktop where every other argument returns at `:35-39`. ij1 does that because the ROI
        Manager's *Add* is meaningful with no current image; the ordering is the behaviour and
        is kept.

        The eight built arms are in ij1's own chain order — `"add"` at `:31`, `"all"` at `:40`,
        `"none"` at `:45`, `"ellipse"` at `:56`, `"hull"` at `:58`, `"mask"` at `:60`,
        `"from"` at `:62`, `"inverse"` at `:64` — and everything else refuses by argument rather
        than by label, which is `UNBUILT_ARGUMENTS` above.
        """
        # `WindowManager.getCurrentImage()`. A property here rather than a getter, which is
        # #613's ruling on that class: ij1's `currentImage` is a static field and
        # `ij1/window_manager.py` reads it the other way round.
        self.imp = WindowManager.current_image                    # :30
        if arg == "add":                                          # :31
            return self.add_to_roi_manager(self.imp)              # :32-33
        if self.imp is None:                                      # :35
            # `:36-37` — `IJ.noImage()` unless a macro asked for `"none"`. Reached from a
            # click only on an empty desktop, which `command-effects.tsv`'s precondition
            # never is.
            if not (IJ.is_macro() and arg == "none"):             # :36
                IJ.no_image()                                     # :37
            return                                                # :38
        if arg == "all":                                          # :40
            if self.imp.ok_to_delete_roi():                       # :41
                self.imp.save_roi()                               # :42
                self.imp.set_roi_rect(                            # :43
                    0, 0, self.imp.width, self.imp.height)
            return                                                # :44
        if arg == "none":                                         # :45
            if self.imp.ok_to_delete_roi():                       # :46
                self.imp.delete_roi()                             # :47
            return
        if arg == "ellipse":                                      # :56
            return self.create_ellipse(self.imp)                  # :57
        if arg == "hull":                                         # :58
            return self.convex_hull(self.imp)                     # :59
        if arg == "mask":                                         # :60
            return self.create_mask(self.imp)                     # :61
        if arg == "from":                                         # :62
            return self.create_selection_from_mask(self.imp)      # :63
        if arg == "inverse":                                      # :64
            return self.invert(self.imp)                          # :65
        if arg in UNBUILT_ARGUMENTS:                              # :48-83
            _refuse(arg)
        raise NotTranscribed(
            f"ij.plugin.Selection has no {arg!r} argument: Selection.java:29-84 is a chain "
            "of twenty-one and this is none of them")

    def create_ellipse(self, imp):
        """`createEllipse(ImagePlus)`, Selection.java:519-543 — fit a 72-point `EllipseRoi`."""
        if not imp.ok_to_delete_roi():                            # :520
            return
        IJ.show_status("Fitting ellipse")                         # :521
        roi = imp.roi                                             # :522
        if roi is None:                                           # :523
            _no_roi("Fit Ellipse")                                # :524
            return
        if roi.is_line():                                         # :525
            IJ.error("Fit Ellipse", '"Fit Ellipse" does not work with line selections')  # :526
            return
        plane = imp.processor()                                   # :527
        mask = roi_module.get_mask(roi)                           # :528
        stats = image_statistics.get_statistics(                  # :529-530
            plane,
            image_statistics.CENTROID | image_statistics.ELLIPSE,
            None,
            rect=(roi.x, roi.y, roi.width, roi.height),
            mask=mask,
        )
        dx = stats.major * math.cos(stats.angle / 180.0 * math.pi) / 2.0   # :531
        dy = -stats.major * math.sin(stats.angle / 180.0 * math.pi) / 2.0  # :532
        x1 = stats.x_centroid - dx                                # :533
        y1 = stats.y_centroid - dy                                # :534
        x2 = stats.x_centroid + dx                                # :535
        y2 = stats.y_centroid + dy                                # :536
        aspect_ratio = (stats.minor / stats.major) if stats.major != 0.0 else 0.0  # :537
        undo.Undo.setup(undo.ROI, imp)                            # :538
        imp.delete_roi()                                          # :539
        roi2 = _make_ellipse_roi(x1, y1, x2, y2, aspect_ratio)    # :540
        _transfer_properties(roi, roi2)                           # :541
        imp.set_roi(roi2)                                         # :542

    def convex_hull(self, imp):
        """`convexHull(ImagePlus)`, Selection.java:545-560 — convex hull `PolygonRoi`."""
        if not imp.ok_to_delete_roi():                            # :547
            return
        roi = imp.roi                                             # :548
        if roi is None:                                           # :549
            IJ.error("Convex Hull", "Selection required")
            return
        if roi.type == roi_module.LINE:                           # :550
            IJ.error("Convex Hull", "Area selection, point selection, or segmented or free line required")
            return
        hull = roi.get_float_convex_hull()                        # :551
        if hull is not None and len(hull[0]) > 0:                 # :552
            xs, ys = hull
            bx = min(xs)
            by = min(ys)
            bw = max(xs) - bx
            bh = max(ys) - by
            ix, iy, iw, ih = roi_module.int_bounds(bx, by, bw, bh, False)
            undo.Undo.setup(undo.ROI, imp)                        # :553
            imp.delete_roi()                                      # :554
            roi2 = roi_module.Roi(                                # :555
                ix, iy, iw, ih,
                type=roi_module.POLYGON,
                xs=xs,
                ys=ys,
                sub_pixel=True,
                bounds=(bx, by, bw, bh),
            )
            _transfer_properties(roi, roi2)                       # :556
            imp.set_roi(roi2)                                     # :557

    def create_mask(self, imp):
        """`createMask(ImagePlus)`, Selection.java:584-626 — 8-bit `"Mask"` image from ROI/overlay/threshold."""
        roi = imp.roi                                             # :585
        save_inverting_lut = prefs.bit(prefs.USE_INVERTING_LUT_BIT)  # :586
        _write_use_inverting_lut(False)                           # :587
        try:
            is_threshold = imp.min_threshold != image_plus.NO_THRESHOLD
            select_all = (                                        # :588-589
                roi is not None
                and roi.type == roi_module.RECTANGLE
                and roi.width == imp.width
                and roi.height == imp.height
                and is_threshold
            )
            ovl = getattr(imp, "overlay", None)
            has_overlay = bool(ovl) and not is_threshold          # :590
            if not has_overlay and (roi is None or select_all):   # :591-595
                return self.create_mask_from_threshold(imp)
            if roi is None and not ovl:                           # :596-599
                IJ.error("Create Mask", "Selection, overlay or threshold required")
                return
            arr = np.zeros((imp.height, imp.width), dtype=np.uint8)
            plane = image_processor.Plane(arr, image_processor.GRAY8)
            drew_any = False
            if roi is not None:                                   # ImagePlus.createRoiMask
                plane, drew_any = _fill_roi_on_mask(plane, roi)
            elif ovl:
                for ov_roi in ovl:
                    plane, drew = _fill_roi_on_mask(plane, ov_roi)
                    drew_any = drew_any or drew
            if not drew_any:
                IJ.error("Create Mask", "Selection, overlay or threshold required")
                return
            existing = WindowManager.get_image_by_title("Mask")   # :605
            if existing is not None and existing.bit_depth() == 8:  # :608-611
                merged = image_processor.copy_bits(
                    existing.processor(), plane, 0, 0, blitter.OR
                )
                existing.processor().pixels[...] = merged.pixels
                existing.update_and_draw()
            else:
                mask_imp = image_plus.ImagePlus.from_array("Mask", plane.pixels)  # :612
                if not prefs.black_background():                  # :601-602
                    inverted = image_processor.invert_lut(mask_imp.luts[0])
                    mask_imp.luts[0] = inverted
                    mask_imp.color_model = inverted
                mask_imp.set_threshold(                           # :603
                    255.0, 255.0, image_processor.NO_LUT_UPDATE
                )
                _copy_scaled_calibration(imp, mask_imp)           # :616-621
                mask_imp.show()                                   # :622
        finally:
            _write_use_inverting_lut(save_inverting_lut)          # :624

    def create_mask_from_threshold(self, imp):
        """`createMaskFromThreshold(ImagePlus)`, Selection.java:628-648 — 8-bit `"mask"` from threshold."""
        if imp.min_threshold == image_plus.NO_THRESHOLD:          # :630
            IJ.error("Create Mask", "Area selection, overlay or thresholded image required")  # :631
            return
        save_inverting_lut = prefs.bit(prefs.USE_INVERTING_LUT_BIT)
        _write_use_inverting_lut(False)
        try:
            mask_imp = _create_threshold_mask(imp)                # :633
            _copy_scaled_calibration(imp, mask_imp)               # :637-642
            mask_imp.show()                                       # :644
        finally:
            _write_use_inverting_lut(save_inverting_lut)

    def invert(self, imp):
        """`invert(ImagePlus)`, Selection.java:674-683 — invert an area selection."""
        roi = imp.roi                                             # :675
        if roi is None:                                           # :676
            _no_roi("Inverse")                                    # deviates from :677 run("all") per Make Inverse contract
            return
        if not roi.is_area():                                     # :678
            IJ.error("Inverse", "Area selection required")        # :679
            return
        roi2 = roi.get_inverse(imp)                               # :680
        undo.Undo.setup(undo.ROI, imp)                            # :681
        _transfer_properties(roi, roi2)                           # :682
        imp.set_roi(roi2)                                         # :683

    def add_to_roi_manager(self, imp):
        """`addToRoiManager(ImagePlus)`, Selection.java:749-802 — open ROI Manager if needed and add ROI."""
        frame = WindowManager.get_frame(roi_manager.WINDOW_TITLE)  # :752
        rm = getattr(frame, "manager", None) if frame is not None else None
        if rm is None:
            rm = roi_manager.get_instance()
        if rm is None:                                            # :753-754
            from pyfiji.ij1 import executer
            executer.run("ROI Manager...")
            frame = WindowManager.get_frame(roi_manager.WINDOW_TITLE)
            rm = getattr(frame, "manager", None) if frame is not None else None
            if rm is None:
                rm = roi_manager.get_instance()
        if rm is None:                                            # :759-761
            IJ.error("ROI Manager not found")
            return
        if imp is None:                                           # :762
            return
        if imp.roi is None:                                       # :763-764
            return
        rm.run_command("add")                                     # :799

    def create_selection_from_mask(self, imp):
        """`createSelectionFromMask`, Selection.java:650-672 — **the row.**

            ImageProcessor ip = imp.getProcessor();
            if (ip.isThreshold()) { IJ.runPlugIn("…ThresholdToSelection", ""); return; }
            if (!ip.isBinary()) { IJ.error("Create Selection", …); return; }
            int threshold = ip.isInvertedLut()?255:0;
            if (Prefs.blackBackground) threshold = (threshold==255)?0:255;
            ip.setThreshold(threshold, threshold, ImageProcessor.NO_LUT_UPDATE);
            if (!IJ.isMacro()) IJ.log("Create Selection: threshold not set; assumed to be "…);
            IJ.runPlugIn("ij.plugin.filter.ThresholdToSelection", "");

        **The log line at `:669-670` is suppressed under a macro and the drive that measured
        this row is one** — `command_effects.js` runs every label with `macroRunning` set — so
        a cell for arm 3 would record no log either way. Said here because the committed cell
        records arm 1 and a reader could otherwise take the `log=` column's silence for
        evidence about this statement.

        `ip.isThreshold()` is `getMinThreshold() != NO_THRESHOLD` (`ImageProcessor.java:804`),
        which ADR 0007 keeps on the `ImagePlus`; `ip.isBinary()` is `false` on the base
        processor and overridden by `ByteProcessor` to mean *"two values, 0 and 255"*
        (`ByteProcessor.java:1142`), so a 16-bit unthresholded image takes arm 2 — which is
        what the 16-bit specimen would do if its threshold were cleared.
        """
        plane = imp.processor()                               # :651
        if imp.min_threshold != image_plus.NO_THRESHOLD:          # :652, ip.isThreshold()
            return _threshold_to_selection(imp)                   # :653-654
        if not image_processor.is_binary(plane):                  # :656
            IJ.error("Create Selection", NOT_A_MASK)              # :657-661
            return                                                # :662
        threshold = 255 if rank_filters.is_inverted_lut(plane) else 0           # :664
        if prefs.black_background():                              # :665
            threshold = 0 if threshold == 255 else 255            # :666
        # `:667`'s `ip.setThreshold(threshold, threshold, NO_LUT_UPDATE)` and `:671`'s read of
        # it are one statement here; the module docstring's ADR 0007 section is why.
        if not IJ.is_macro():                                     # :668
            IJ.log(f"Create Selection: threshold not set; assumed to be "
                   f"{threshold}-{threshold}")                    # :669-670
        return _threshold_to_selection(imp, threshold, threshold)     # :671


def _threshold_to_selection(imp, min_threshold=None, max_threshold=None):
    """`IJ.runPlugIn("ij.plugin.filter.ThresholdToSelection", "")`, Selection.java:653 and :671.

    `IJ.runPlugIn(String, String)` loads the class, calls `setup(arg, imp)` through
    `PlugInFilterRunner` and then `run(ip)`; `ij1/threshold_to_selection.py`'s NOT TRANSCRIBED
    list says which of the runner's arithmetic is skipped and why none of it changes this row.
    The two call sites differ only in where the threshold comes from — the image's own on
    `:653`, the one `:667` just assumed on `:671` — which is the pair of statements ADR 0007
    collapses into an argument.
    """
    tts = threshold_to_selection.ThresholdToSelection()
    tts.setup("", imp)                                            # PlugInFilterRunner
    if min_threshold is None:
        tts.run(imp.processor())                                  # ThresholdToSelection:27-30
        return
    # Arm 3's assumed threshold, which ij1 writes to the processor at `:667` and reads back
    # here. `ThresholdToSelection.run`'s two statements, with the pair passed instead.
    tts.show_status = True                                        # ThresholdToSelection:28
    roi = tts.convert(imp.processor(), min_threshold, max_threshold)
    if roi is None:
        imp.delete_roi()
    else:
        imp.roi = roi


def _no_roi(command: str) -> None:
    """`noRoi(String)`, Selection.java:1102-1104."""
    IJ.error(command, "This command requires a selection")


def _transfer_properties(roi1, roi2) -> None:
    """`transferProperties(Roi, Roi)`, Selection.java:329-336."""
    if roi1 is None or roi2 is None:
        return
    roi2.stroke_color = roi1.stroke_color
    if roi1.stroke_width > 0:
        roi2.set_stroke_width(roi1.stroke_width)


def _make_ellipse_roi(x1: float, y1: float, x2: float, y2: float, aspect_ratio: float):
    """`new EllipseRoi(x1, y1, x2, y2, aspectRatio)`, EllipseRoi.java:26-85."""
    n = 72
    center_x = (x1 + x2) / 2.0
    center_y = (y1 + y2) / 2.0
    dx = x2 - x1
    dy = y2 - y1
    major_half = math.hypot(dx, dy) / 2.0
    minor_half = major_half * aspect_ratio
    phi = math.atan2(dy, dx)
    cos_phi = math.cos(phi)
    sin_phi = math.sin(phi)
    xs = []
    ys = []
    for i in range(n):
        theta = i * 2.0 * math.pi / n
        xr = major_half * math.cos(theta)
        yr = minor_half * math.sin(theta)
        xs.append(center_x + xr * cos_phi - yr * sin_phi)
        ys.append(center_y + xr * sin_phi + yr * cos_phi)
    # EllipseRoi inherits FloatPolygon.calculateBounds() via PolygonRoi(x, y, n, FREEROI).
    ix = math.floor(min(xs))
    iy = math.floor(min(ys))
    iw = int(max(xs) - ix + 0.5)
    ih = int(max(ys) - iy + 0.5)
    return roi_module.Roi(
        ix, iy, iw, ih,
        type=roi_module.FREEROI,
        xs=tuple(xs),
        ys=tuple(ys),
        sub_pixel=True,
        bounds=None,
        subtype=roi_decoder.SUBTYPE_ELLIPSE,
    )


def _fill_roi_on_mask(plane: image_processor.Plane, r) -> tuple[image_processor.Plane, bool]:
    """Fill an area ROI or draw a line/point ROI onto an 8-bit mask plane with 255."""
    if r is None:
        return plane, False
    if r.is_area():
        mask = roi_module.get_mask(r)
        plane = image_processor.fill(plane, (r.x, r.y, r.width, r.height), 255.0, mask)
        return plane, True
    if r.is_line() or r.type == roi_module.POINT:
        lw = max(1, int(round(r.stroke_width))) if r.stroke_width > 0 else 1
        plane = roi_module.draw_pixels(plane, r, 255.0, line_width=lw)
        return plane, True
    return plane, False


def _copy_scaled_calibration(src_imp, dst_imp) -> None:
    """Copy scaled spatial calibration (pixel width/height and unit) onto mask image."""
    cal = getattr(src_imp, "calibration", None)
    if cal is not None and cal.scaled():
        dst_cal = dst_imp.calibration
        dst_cal.pixel_width = cal.pixel_width
        dst_cal.pixel_height = cal.pixel_height
        dst_cal.set_unit(cal.unit)


def _write_use_inverting_lut(value: bool) -> None:
    """`Prefs.useInvertingLut = value` via packed `prefs.OPTIONS` bit 11."""
    mask = prefs.USE_INVERTING_LUT_BIT.mask
    word = prefs.get(prefs.OPTIONS)
    prefs.set(prefs.OPTIONS, (word | mask) if value else (word & ~mask))


def _create_threshold_mask(imp):
    """`ImagePlus.createThresholdMask()`, ImagePlus.java:1058-1097."""
    t1 = imp.min_threshold
    t2 = imp.max_threshold
    plane = imp.processor()
    data = np.asarray(plane.pixels)
    if data.ndim == 3 and data.shape[2] >= 3:
        # RGB threshold checks luminance or channel; 8-bit/16-bit/32-bit are scalar planes.
        raise NotTranscribed("ImagePlus.createThresholdMask on COLOR_RGB is not transcribed")
    mask_arr = np.where((data >= t1) & (data <= t2), np.uint8(255), np.uint8(0))
    mask_imp = image_plus.ImagePlus.from_array("mask", mask_arr)
    if not prefs.black_background():
        inverted = image_processor.invert_lut(mask_imp.luts[0])
        mask_imp.luts[0] = inverted
        mask_imp.color_model = inverted
    mask_imp.set_threshold(255.0, 255.0, image_processor.NO_LUT_UPDATE)
    return mask_imp


def _refuse(arg):
    """One raiser, so the class door and the row door say the same sentence.

    `commands._refuse`'s contract, with one difference that is ADR 0018 §3's: there is no
    `NOT_TRANSCRIBED` table of sentences here, because thirteen of these arms have no
    transcription and therefore no statement to name. See the module docstring.
    """
    raise NotTranscribed(
        f"PyFiji has no ij.plugin.Selection {arg!r} arm yet: Selection.java:29-84 answers "
        "twenty-one arguments and this port builds 'add' (Add to Manager), 'all' (Select All), "
        "'none' (Select None), 'ellipse' (Fit Ellipse), 'hull' (Convex Hull), 'mask' "
        "(Create Mask), 'from' (Create Selection) and 'inverse' (Make Inverse)")


#: Eight labels of the class's twenty, each with `IJ_Props.txt`'s own argument. The remaining
#: unbuilt entries stay out of `MENU_ROWS` per ADR 0018 §3.
#:
#: `Create Selection` is **not** on `<roipopup>`: that menu's four `Selection` rows are
#: `Add to ROI Manager`, `Fit Spline`, `ROI Properties...` and `Create Mask`
#: (`command_survey --pane backlog`).
MENU_ROWS = {
    "Select All": "all",                              # IJ_Props.txt selection01 · Ctrl+A
    "Select None": "none",                            # IJ_Props.txt selection02
    "Add to Manager": "add",                          # IJ_Props.txt selection04 · t
    "Fit Ellipse": "ellipse",                         # IJ_Props.txt selection07
    "Convex Hull": "hull",                            # IJ_Props.txt selection08
    "Create Mask": "mask",                            # IJ_Props.txt selection10
    "Create Selection": "from",                       # IJ_Props.txt selection11
    "Make Inverse": "inverse",                        # IJ_Props.txt selection12
}
MENU_COMMAND = Selection
BUILT_LABELS = (
    "Select All",
    "Select None",
    "Add to Manager",
    "Fit Ellipse",
    "Convex Hull",
    "Create Mask",
    "Create Selection",
    "Make Inverse",
)
