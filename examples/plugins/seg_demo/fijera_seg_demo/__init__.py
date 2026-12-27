"""NOT A TRANSCRIPTION — cleanroom Nuclei / Cell Segmentation reference plugin for PyFiji.

Demonstrates a flagship Python/ML segmentation workflow that runs identically from:
  * GUI menu click (`Plugins > PyFiji Examples > Nuclei Segmentation Demo...`)
  * `IJ.run("Nuclei Segmentation Demo...", "method=otsu min_area=25 add_rois measure")`
  * Headless `--batch` scripts
  * Drop-in `<imagej>/plugins/seg_demo/pyfiji.config` OR `pip install` entry points.
"""
from __future__ import annotations

import collections
import importlib
import math

import numpy as np

from pyfiji import api
from pyfiji.ij1 import analyzer, macro, roi_manager
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus

MENU_PATH = "Plugins>PyFiji Examples"
COMMAND_LABEL = "Nuclei Segmentation Demo..."

METHODS: tuple[str, ...] = (
    "Otsu (NumPy)",
    "Auto (Cellpose if installed)",
    "Auto (scikit-image if installed)",
)


def otsu_threshold(plane: np.ndarray) -> float:
    """Compute Otsu's threshold on a 2D numeric array using pure NumPy."""
    flat = np.asarray(plane, dtype=np.float64).ravel()
    flat = flat[np.isfinite(flat)]
    if flat.size == 0:
        return 0.0
    vmin = float(flat.min())
    vmax = float(flat.max())
    if vmin == vmax:
        return vmin

    counts, bin_edges = np.histogram(flat, bins=256, range=(vmin, vmax))
    counts = counts.astype(np.float64)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

    w0 = np.cumsum(counts)[:-1]
    w1 = np.cumsum(counts[::-1])[::-1][1:]
    cum_sum = np.cumsum(counts * bin_centers)
    total_sum = cum_sum[-1]

    valid = (w0 > 0.0) & (w1 > 0.0)
    if not np.any(valid):
        return 0.5 * (vmin + vmax)

    safe_w0 = np.where(w0 > 0.0, w0, 1.0)
    safe_w1 = np.where(w1 > 0.0, w1, 1.0)
    mean0 = np.where(valid, cum_sum[:-1] / safe_w0, 0.0)
    mean1 = np.where(valid, (total_sum - cum_sum[:-1]) / safe_w1, 0.0)
    between_var = w0 * w1 * (mean0 - mean1) ** 2

    best_idx = int(np.argmax(between_var))
    return float(bin_centers[best_idx])


def connected_components(binary_mask: np.ndarray) -> tuple[np.ndarray, int]:
    """Label 8-connected foreground components in a 2D boolean mask using pure NumPy/Python."""
    mask = np.asarray(binary_mask, dtype=bool)
    if mask.ndim != 2:
        raise ValueError(f"Expected 2D binary mask; got shape {mask.shape}")
    h, w = mask.shape
    labels = np.zeros((h, w), dtype=np.int32)
    ys, xs = np.nonzero(mask)
    current_label = 0
    neighbors = (
        (-1, -1), (-1, 0), (-1, 1),
        (0, -1),           (0, 1),
        (1, -1),  (1, 0),  (1, 1),
    )

    for y0, x0 in zip(ys.tolist(), xs.tolist(), strict=False):
        if labels[y0, x0] != 0:
            continue
        current_label += 1
        labels[y0, x0] = current_label
        queue = collections.deque([(y0, x0)])
        while queue:
            cy, cx = queue.popleft()
            for dy, dx in neighbors:
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and labels[ny, nx] == 0:
                    labels[ny, nx] = current_label
                    queue.append((ny, nx))

    return labels, current_label


def _extract_2d_plane(imp: ImagePlus) -> np.ndarray:
    """Extract a 2D `(H, W)` float64 grayscale array from `imp` via `pyfiji.api.to_numpy`."""
    arr = api.to_numpy(imp)
    if imp.image_type == COLOR_RGB:
        if arr.ndim == 3 and arr.shape[-1] == 3:
            return np.asarray(arr, dtype=np.float64).mean(axis=-1)
        flat_rgb = arr.reshape(-1, imp.height, imp.width, 3)
        idx = max(0, min(imp.current_slice - 1, flat_rgb.shape[0] - 1))
        return np.asarray(flat_rgb[idx], dtype=np.float64).mean(axis=-1)

    if arr.ndim == 2:
        return np.asarray(arr, dtype=np.float64)

    flat = arr.reshape(-1, imp.height, imp.width)
    idx = max(0, min(imp.current_slice - 1, flat.shape[0] - 1))
    return np.asarray(flat[idx], dtype=np.float64)


def _segment_plane(plane: np.ndarray, method: str) -> np.ndarray:
    """Return a 2D integer label array `(H, W)` using the selected segmentation method."""
    norm = (method or "").strip().lower()

    if "cellpose" in norm:
        try:
            cp_models = importlib.import_module("cellpose.models")
            model_cls = getattr(cp_models, "CellposeModel", None) or getattr(
                cp_models, "Cellpose", None
            )
            if model_cls is None:
                raise ImportError("cellpose.models has no CellposeModel")
            model = model_cls(model_type="nuclei")
            eval_out = model.eval(plane, diameter=None, channels=[0, 0])
            masks = eval_out[0]
            return np.asarray(masks, dtype=np.int32)
        except Exception as exc:
            IJ.log(
                "Nuclei Segmentation Demo: Cellpose unavailable "
                f"({exc}); install with `pip install cellpose`. "
                "Falling back to Otsu (NumPy)."
            )

    elif "scikit" in norm or "skimage" in norm:
        try:
            sk_filters = importlib.import_module("skimage.filters")
            sk_measure = importlib.import_module("skimage.measure")
            thresh = float(sk_filters.threshold_otsu(plane))
            labeled = sk_measure.label(plane > thresh)
            return np.asarray(labeled, dtype=np.int32)
        except Exception as exc:
            IJ.log(
                "Nuclei Segmentation Demo: scikit-image unavailable "
                f"({exc}); install with `pip install scikit-image`. "
                "Falling back to Otsu (NumPy)."
            )

    thresh = otsu_threshold(plane)
    labels, _ = connected_components(plane > thresh)
    return labels


class NucleiSegmentationDemo:
    """PyFiji PlugIn performing nuclei/cell segmentation, ROI conversion, and measurement."""

    def run(self, arg: str = "") -> None:
        imp = api.active_image()
        if imp is None:
            IJ.error("Nuclei Segmentation Demo", "No image open.")
            return

        injected_options = False
        if arg and "=" in arg and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("Nuclei Segmentation Demo")
            gd.add_choice("Method:", METHODS, METHODS[0])
            gd.add_numeric_field("Min_area (px):", 25, 0)
            gd.add_checkbox("Add_ROIs to Manager", True)
            gd.add_checkbox("Measure to Results", True)
            gd.show_dialog()
            if gd.was_canceled:
                return

            method = gd.get_next_choice()
            raw_min_area = gd.get_next_number()
            min_area = (
                max(1, int(round(raw_min_area)))
                if not math.isnan(raw_min_area)
                else 25
            )
            add_rois = bool(gd.get_next_boolean())
            measure = bool(gd.get_next_boolean())
        finally:
            if injected_options:
                macro.set_options(None)

        plane = _extract_2d_plane(imp)
        labels = _segment_plane(plane, method)

        max_label = int(labels.max()) if labels.size > 0 else 0
        detected_rois = []
        rows: list[dict[str, float | str]] = []

        for label_id in range(1, max_label + 1):
            obj_mask = labels == label_id
            area = int(np.count_nonzero(obj_mask))
            if area < min_area:
                continue

            roi = api.mask_to_roi(obj_mask)
            if roi is None:
                continue

            obj_idx = len(detected_rois) + 1
            roi.name = f"Nucleus_{obj_idx}"
            detected_rois.append(roi)

            vals = plane[obj_mask]
            ys, xs = np.nonzero(obj_mask)
            rows.append(
                {
                    "Label": f"{imp.title}:{roi.name}",
                    "Area": float(area),
                    "Mean": float(np.mean(vals)),
                    "Min": float(np.min(vals)),
                    "Max": float(np.max(vals)),
                    "CentroidX": float(np.mean(xs)),
                    "CentroidY": float(np.mean(ys)),
                }
            )

        if add_rois:
            rm = roi_manager.get_roi_manager()
            for r in detected_rois:
                rm.add_roi(r.clone())

        imp.set_overlay([r.clone() for r in detected_rois])

        if measure:
            rt = api.dicts_to_results(rows, title="Results", show=True)
            analyzer.set_results_table(rt)

        IJ.show_status(f"Segmented {len(detected_rois)} objects")


def get_plugins() -> list[dict[str, object]]:
    """Return `pyfiji.plugins` entry-point descriptors for `NucleiSegmentationDemo`."""
    return [
        {
            "menu": MENU_PATH,
            "label": COMMAND_LABEL,
            "command": NucleiSegmentationDemo,
            "arg": "",
        }
    ]


def register_pyfiji_plugin(menus) -> list[dict[str, object]]:
    """Entry-point hook compatible with `pyfiji.ext.entry_points`."""
    return get_plugins()
