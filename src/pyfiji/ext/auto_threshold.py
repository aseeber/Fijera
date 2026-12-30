"""NOT A TRANSCRIPTION — cleanroom Layer-B implementation of Fiji's Image > Adjust > Auto Threshold built on public-domain ij1.auto_thresholder.

ImageJ 1.x ships all seventeen public-domain histogram thresholding algorithms in
`ij.process.AutoThresholder` (`src/pyfiji/ij1/auto_thresholder.py`), while the menu command
`Image ▸ Adjust ▸ Auto Threshold` in a Fiji distribution is an external plugin wrapper that
presents a `GenericDialog` over those seventeen methods (plus `"Try all"`), applies optional
black/white bin masking, and either sets the threshold range or binarises the active image or
stack.

This module provides a pure-Python cleanroom implementation of that command using ImageJ 1.x's
`GenericDialog`, `auto_thresholder`, `ImagePlus`, `ImageStack`, `IJ`, and `executer` seams.
Calling `install()` registers `"Auto Threshold"` into `executer.COMMANDS` so macro calls such
as `IJ.run("Auto Threshold", "method=Otsu white")` (Workflow 1.4) and interactive dialog runs
execute directly.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import auto_thresholder, image_processor, image_stack, macro, undo
from pyfiji.ij1.generic_dialog import GenericDialog, is_match
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.image_processor import NO_LUT_UPDATE, RED_LUT

#: Dialog choice items: `"Try all"` followed by the seventeen `AutoThresholder.Method` names
#: in declaration order.
METHODS: tuple[str, ...] = ("Try all", *auto_thresholder.METHODS)

#: Session-sticky defaults for interactive dialog invocations (macro calls read from the
#: options string without mutating these defaults).
_default_method: str = "Default"
_default_ignore_black: bool = False
_default_ignore_white: bool = False
_default_white: bool = True
_default_set_threshold: bool = False
_default_show: bool = False
_default_stack: bool = False
_default_use_stack_histogram: bool = False


def _slice_plane(imp: ImagePlus, slice_index: int | None = None) -> np.ndarray:
    """Return the mutable 2D numpy array for `slice_index` (1-based) or the current plane."""
    if slice_index is not None and imp.stack_size() > 1:
        stk = image_stack.stack_of(imp)
        return np.asarray(stk.get_pixels(slice_index))
    return imp.plane()


def _plane_uint8(imp: ImagePlus, slice_index: int | None = None) -> np.ndarray:
    """Return a 2D `uint8` array of `imp` (at `slice_index` if given) for 256-bin histogram
    computation."""
    raw = _slice_plane(imp, slice_index)
    if imp.image_type == GRAY8 or raw.dtype == np.uint8:
        return raw.astype(np.uint8, copy=False)
    if slice_index is None:
        return np.asarray(image_processor.convert_to_byte(imp.processor(), True).pixels,
                          dtype=np.uint8)
    lo, hi = imp.display_range()
    span = float(hi - lo) if hi > lo else 1.0
    scaled = np.clip((raw.astype(np.float64) - lo) * (255.0 / span), 0.0, 255.0)
    return np.floor(scaled + 0.5).astype(np.uint8)


def _roi_pixels(imp: ImagePlus, arr: np.ndarray) -> np.ndarray:
    """Restrict `arr` to the active area ROI bounding box when present."""
    roi = imp.roi
    if roi is not None and roi.is_area():
        x, y, w, h = roi.bounds_rect()
        H, W = arr.shape[:2]
        x0 = max(0, int(x))
        y0 = max(0, int(y))
        x1 = min(W, int(x + w))
        y1 = min(H, int(y + h))
        if x1 > x0 and y1 > y0:
            return arr[y0:y1, x0:x1]
    return arr


def compute_histogram(
    imp: ImagePlus,
    *,
    ignore_black: bool = False,
    ignore_white: bool = False,
    use_stack_histogram: bool = False,
    slice_index: int | None = None,
) -> list[int]:
    """Compute a 256-bin histogram for `imp` (or stack-wide when `use_stack_histogram` is
    True), zeroing bin 0 when `ignore_black` is True and bin 255 when `ignore_white` is True.
    """
    if use_stack_histogram and imp.stack_size() > 1:
        counts = np.zeros(256, dtype=np.int64)
        for s in range(1, imp.stack_size() + 1):
            plane = _roi_pixels(imp, _plane_uint8(imp, s))
            counts += np.bincount(plane.ravel(), minlength=256)[:256]
        hist = [int(v) for v in counts]
    else:
        plane = _roi_pixels(imp, _plane_uint8(imp, slice_index))
        counts = np.bincount(plane.ravel(), minlength=256)[:256]
        hist = [int(v) for v in counts]
    if ignore_black and hist:
        hist[0] = 0
    if ignore_white and hist:
        hist[-1] = 0
    return hist


def _threshold_bounds(threshold: int, white: bool) -> tuple[float, float]:
    """Return `(lower, upper)` 8-bit threshold bounds for `threshold` and object polarity."""
    t = max(0, min(255, int(threshold)))
    if white:
        lower = float(min(t + 1, 255))
        upper = 255.0
    else:
        lower = 0.0
        upper = float(t)
    return lower, upper


def _binarize_plane(plane_u8: np.ndarray, threshold: int, white: bool) -> np.ndarray:
    """Binarise a 2D `uint8` plane to `0` and `255` according to `threshold` and `white`."""
    if white:
        mask = plane_u8 > threshold
    else:
        mask = plane_u8 <= threshold
    return np.where(mask, 255, 0).astype(np.uint8)


class AutoThreshold:
    """Cleanroom Layer-B implementation of `Image ▸ Adjust ▸ Auto Threshold`."""

    def run(self, arg: str = "") -> None:
        global _default_method, _default_ignore_black, _default_ignore_white
        global _default_white, _default_set_threshold, _default_show
        global _default_stack, _default_use_stack_histogram

        imp = IJ.get_image()
        if imp is None:
            return
        if imp.image_type == COLOR_RGB:
            IJ.error("Auto Threshold", "RGB images are not supported.")
            return

        gd = GenericDialog("Auto Threshold")
        gd.add_choice("Method:", METHODS, _default_method)
        gd.add_checkbox("Ignore_black", _default_ignore_black)
        gd.add_checkbox("Ignore_white", _default_ignore_white)
        gd.add_checkbox("White objects on black background", _default_white)
        gd.add_checkbox("Set_Threshold instead of Threshold (single images)",
                        _default_set_threshold)
        gd.add_checkbox("Show threshold values in log window", _default_show)
        gd.add_checkbox("Stack", _default_stack)
        gd.add_checkbox("Use_stack_histogram", _default_use_stack_histogram)
        gd.show_dialog()
        if gd.was_canceled:
            return

        method = gd.get_next_choice()
        ignore_black = gd.get_next_boolean()
        ignore_white = gd.get_next_boolean()
        white = gd.get_next_boolean()
        set_threshold = gd.get_next_boolean()
        show = gd.get_next_boolean()
        do_stack = gd.get_next_boolean()
        use_stack_histogram = gd.get_next_boolean()

        # Accept the Fiji plugin's macro spellings alongside the IJ1 method
        # name and our existing Set_Threshold checkbox.
        if method == "MinError(I)":
            method = "MinError"
        opts = macro.get_options()
        if opts is not None:
            set_threshold = set_threshold or is_match(opts, "setthreshold ")
            if "process_stack" in opts.lower():
                do_stack = True

        if not IJ.is_macro():
            _default_method = method
            _default_ignore_black = ignore_black
            _default_ignore_white = ignore_white
            _default_white = white
            _default_set_threshold = set_threshold
            _default_show = show
            _default_stack = do_stack
            _default_use_stack_histogram = use_stack_histogram

        if method not in METHODS:
            IJ.error("Auto Threshold", f'Unknown method: "{method}"')
            return

        if method == "Try all":
            self._run_try_all(
                imp,
                ignore_black=ignore_black,
                ignore_white=ignore_white,
                white=white,
                show=show,
            )
            return

        n_slices = imp.stack_size()
        if n_slices > 1 and (do_stack or use_stack_histogram):
            undo.Undo.reset()
            shared_hist = (
                compute_histogram(
                    imp,
                    ignore_black=ignore_black,
                    ignore_white=ignore_white,
                    use_stack_histogram=True,
                )
                if use_stack_histogram
                else None
            )
            shared_t = (
                auto_thresholder.get_threshold(method, list(shared_hist))
                if shared_hist is not None
                else None
            )
            if show and shared_t is not None:
                IJ.log(f"{method} threshold: {shared_t}")

            last_t = 0
            for s in range(1, n_slices + 1):
                if shared_t is not None:
                    t = shared_t
                else:
                    h = compute_histogram(
                        imp,
                        ignore_black=ignore_black,
                        ignore_white=ignore_white,
                        slice_index=s,
                    )
                    t = auto_thresholder.get_threshold(method, h)
                    if show:
                        IJ.log(f"{method} threshold (slice {s}): {t}")
                last_t = t
                plane_u8 = _plane_uint8(imp, s)
                binary = _binarize_plane(plane_u8, t, white)
                target = _slice_plane(imp, s)
                target[...] = binary
            lower, upper = _threshold_bounds(last_t, white)
            imp.set_threshold(lower, upper, NO_LUT_UPDATE)
            imp.repaint_window()
            return

        # Single image (or current slice of a stack when `stack` is not checked)
        hist = compute_histogram(
            imp,
            ignore_black=ignore_black,
            ignore_white=ignore_white,
        )
        t = auto_thresholder.get_threshold(method, hist)
        if show:
            IJ.log(f"{method} threshold: {t}")

        lower, upper = _threshold_bounds(t, white)
        if set_threshold:
            if imp.image_type == GRAY8:
                imp.set_threshold(lower, upper, RED_LUT)
            else:
                imp.scale_and_set_threshold(lower, upper, RED_LUT)
            imp.repaint_window()
            return

        undo.Undo.setup(undo.TRANSFORM, imp)
        plane_u8 = _plane_uint8(imp)
        binary = _binarize_plane(plane_u8, t, white)
        target = _slice_plane(imp)
        target[...] = binary
        imp.set_threshold(lower, upper, NO_LUT_UPDATE)
        imp.repaint_window()

    def _run_try_all(
        self,
        imp: ImagePlus,
        *,
        ignore_black: bool,
        ignore_white: bool,
        white: bool,
        show: bool,
    ) -> ImagePlus:
        """Evaluate all 17 `AutoThresholder` methods on the current plane and open a 17-slice
        comparison stack titled `"Try all"`."""
        hist = compute_histogram(
            imp,
            ignore_black=ignore_black,
            ignore_white=ignore_white,
        )
        plane_u8 = _plane_uint8(imp)
        slices = []
        labels = []
        default_t = 0
        for m in auto_thresholder.METHODS:
            t = auto_thresholder.get_threshold(m, list(hist))
            if m == "Default":
                default_t = t
            if show:
                IJ.log(f"{m} threshold: {t}")
            slices.append(_binarize_plane(plane_u8, t, white))
            labels.append(f"{m} ({t})")
        lower, upper = _threshold_bounds(default_t, white)
        imp.set_threshold(lower, upper, RED_LUT)
        out = ImagePlus("Try all", np.stack(slices, axis=0))
        out.slice_labels = labels
        out.show()
        return out


def install(menus=None) -> None:
    """Register `"Auto Threshold"` into `executer.COMMANDS` (overriding any `NotIj1` refusal
    derived from Fiji's menu table).

    When `menus` is supplied (`MainWindow` menu build), only register if `"Auto Threshold"` is
    present on the menu bar (`menus.get_commands()`), so a bare IJ1 menu bar (without `--ijpath`)
    gains neither an invented row nor an unshown registration. When `menus is None` (headless /
    CLI / workflow installation), register unconditionally.
    """
    if menus is not None and hasattr(menus, "get_commands"):
        cmds = menus.get_commands()
        if not isinstance(cmds, dict) or "Auto Threshold" not in cmds:
            return
    from pyfiji.ij1 import executer

    executer.DERIVED_FROM.pop("Auto Threshold", None)
    executer.register("Auto Threshold", AutoThreshold, "")
