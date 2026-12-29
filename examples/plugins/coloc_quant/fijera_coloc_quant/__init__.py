"""NOT A TRANSCRIPTION — cleanroom Dual-Channel Colocalization Quantifier plugin for Fijera.

Computes analytical fluorescence colocalization metrics in pure NumPy over two open images
or two channels of the active multi-channel / RGB image:

  * Pearson's correlation coefficient (r)
  * Manders' split overlap coefficients (M1, M2) and thresholded (tM1, tM2)
  * Li's Intensity Correlation Quotient (ICQ)
  * Evaluated pixel count (N_pixels)
  * Optional 256x256 log-scaled 2D histogram cytofluorogram ImagePlus

Works identically from GUI menu clicks, `IJ.run` / `fijera.api.run` macro options,
drop-in `<imagej>/plugins/coloc_quant/pyfiji.config`, and `pip` `fijera.plugins`
entry points.
"""
from __future__ import annotations

import math
import re

import numpy as np

from fijera import api
from fijera.ij1 import analyzer, macro
from fijera.ij1.generic_dialog import GenericDialog
from fijera.ij1.ij import IJ
from fijera.ij1.image_plus import COLOR_RGB, ImagePlus
from fijera.ij1.window_manager import WindowManager

MENU_PATH = "Plugins>Fijera Examples"
COMMAND_LABEL = "Colocalization Quantifier..."

THRESHOLD_METHODS: tuple[str, ...] = ("None", "Otsu", "Mean")

_ACTIVE_CHANNEL_RE = re.compile(r"^active\s+c(\d+)$", re.IGNORECASE)


def otsu_threshold(values: np.ndarray) -> float:
    """Compute Otsu's threshold on a numeric array using pure NumPy."""
    flat = np.asarray(values, dtype=np.float64).ravel()
    flat = flat[np.isfinite(flat)]
    if flat.size == 0:
        return 0.0
    vmin = float(flat.min())
    vmax = float(flat.max())
    if vmin == vmax:
        return vmin

    counts, bin_edges = np.histogram(flat, bins=256, range=(vmin, vmax))
    counts_f = counts.astype(np.float64)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

    w0 = np.cumsum(counts_f)[:-1]
    w1 = np.cumsum(counts_f[::-1])[::-1][1:]
    cum_sum = np.cumsum(counts_f * bin_centers)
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


def compute_threshold(values: np.ndarray, method: str = "None") -> float:
    """Return a scalar threshold for `values` under `None`, `Otsu`, or `Mean`."""
    norm = (method or "None").strip().lower()
    if norm == "none":
        return 0.0
    flat = np.asarray(values, dtype=np.float64).ravel()
    flat = flat[np.isfinite(flat)]
    if flat.size == 0:
        return 0.0
    if norm == "mean":
        return float(np.mean(flat))
    return otsu_threshold(flat)


def compute_colocalization(
    ch1: np.ndarray,
    ch2: np.ndarray,
    *,
    threshold_method: str = "None",
    mask: np.ndarray | None = None,
) -> dict[str, float]:
    """Compute exact analytical colocalization metrics in pure NumPy.

    Parameters
    ----------
    ch1, ch2:
        2D numeric arrays of identical shape.
    threshold_method:
        `"None"`, `"Otsu"`, or `"Mean"`. Controls thresholded Manders' `tM1`/`tM2`.
    mask:
        Optional 2D boolean mask restricting evaluation to ROI pixels.
    """
    a1 = np.asarray(ch1, dtype=np.float64)
    a2 = np.asarray(ch2, dtype=np.float64)
    if a1.shape != a2.shape:
        raise ValueError(
            f"Channel shapes must match; got {a1.shape} and {a2.shape}"
        )

    if mask is not None:
        m = np.asarray(mask, dtype=bool)
        if m.shape != a1.shape:
            raise ValueError(
                f"Mask shape {m.shape} does not match channel shape {a1.shape}"
            )
        x = a1[m]
        y = a2[m]
    else:
        x = a1.ravel()
        y = a2.ravel()

    finite = np.isfinite(x) & np.isfinite(y)
    x = x[finite]
    y = y[finite]
    n_pixels = int(x.size)

    if n_pixels == 0:
        return {
            "N_pixels": 0.0,
            "Pearson_r": math.nan,
            "Manders_M1": math.nan,
            "Manders_M2": math.nan,
            "Manders_tM1": math.nan,
            "Manders_tM2": math.nan,
            "Li_ICQ": math.nan,
            "Threshold_1": 0.0,
            "Threshold_2": 0.0,
        }

    # Pearson's correlation coefficient r
    dx = x - float(np.mean(x))
    dy = y - float(np.mean(y))
    ss_x = float(np.dot(dx, dx))
    ss_y = float(np.dot(dy, dy))
    denom = math.sqrt(ss_x * ss_y)
    if denom > 0.0:
        pearson_r = float(np.clip(float(np.dot(dx, dy)) / denom, -1.0, 1.0))
    else:
        pearson_r = math.nan

    # Unthresholded Manders' overlap coefficients M1 and M2
    sum_x = float(np.sum(x))
    sum_y = float(np.sum(y))
    m1 = float(np.sum(x[y > 0.0]) / sum_x) if sum_x != 0.0 else 0.0
    m2 = float(np.sum(y[x > 0.0]) / sum_y) if sum_y != 0.0 else 0.0

    # Thresholded Manders' coefficients tM1 and tM2
    norm_method = (threshold_method or "None").strip().lower()
    if norm_method == "none":
        t1 = 0.0
        t2 = 0.0
        tm1 = m1
        tm2 = m2
    else:
        t1 = compute_threshold(x, threshold_method)
        t2 = compute_threshold(y, threshold_method)
        above1 = x > t1
        above2 = y > t2
        both = above1 & above2
        denom1 = float(np.sum(x[above1]))
        denom2 = float(np.sum(y[above2]))
        tm1 = float(np.sum(x[both]) / denom1) if denom1 != 0.0 else 0.0
        tm2 = float(np.sum(y[both]) / denom2) if denom2 != 0.0 else 0.0

    # Li's Intensity Correlation Quotient (ICQ): fraction of positive PDM minus 0.5
    pdm = dx * dy
    icq = float(np.count_nonzero(pdm > 0.0) / n_pixels - 0.5)

    return {
        "N_pixels": float(n_pixels),
        "Pearson_r": pearson_r,
        "Manders_M1": m1,
        "Manders_M2": m2,
        "Manders_tM1": tm1,
        "Manders_tM2": tm2,
        "Li_ICQ": icq,
        "Threshold_1": float(t1),
        "Threshold_2": float(t2),
    }


def build_cytofluorogram(
    ch1: np.ndarray,
    ch2: np.ndarray,
    *,
    mask: np.ndarray | None = None,
    bins: int = 256,
) -> np.ndarray:
    """Build a `(bins, bins)` `float32` log-scaled 2D intensity histogram.

    Channel 1 maps to the horizontal axis (left to right) and Channel 2 maps to the
    vertical axis (bottom to top), log-scaled via `log1p(count)`.
    """
    a1 = np.asarray(ch1, dtype=np.float64)
    a2 = np.asarray(ch2, dtype=np.float64)
    if mask is not None:
        m = np.asarray(mask, dtype=bool)
        x = a1[m]
        y = a2[m]
    else:
        x = a1.ravel()
        y = a2.ravel()

    finite = np.isfinite(x) & np.isfinite(y)
    x = x[finite]
    y = y[finite]

    if x.size == 0:
        return np.zeros((bins, bins), dtype=np.float32)

    xmin, xmax = float(x.min()), float(x.max())
    ymin, ymax = float(y.min()), float(y.max())
    if xmax <= xmin:
        xmax = xmin + 1.0
    if ymax <= ymin:
        ymax = ymin + 1.0

    hist, _, _ = np.histogram2d(
        y, x, bins=bins, range=[[ymin, ymax], [xmin, xmax]]
    )
    return np.flipud(np.log1p(hist)).astype(np.float32)


def _list_open_titles() -> list[str]:
    titles: list[str] = list(WindowManager.get_image_titles())
    active = api.active_image()
    if active is not None and active.title not in titles:
        titles.insert(0, active.title)
    return titles


def _find_open_image(title: str) -> ImagePlus | None:
    imp = WindowManager.get_image_by_title(title)
    if imp is not None:
        return imp
    active = api.active_image()
    if active is not None and active.title == title:
        return active
    for candidate in WindowManager.images:
        if candidate is not None and candidate.title == title:
            return candidate
    return None


def _extract_current_2d_plane(imp: ImagePlus) -> np.ndarray:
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


def _extract_active_channel(
    imp: ImagePlus, channel_1based: int
) -> np.ndarray | None:
    c_idx = channel_1based - 1
    if c_idx < 0:
        return None

    if imp.image_type == COLOR_RGB:
        if c_idx >= 3:
            return None
        arr = api.to_numpy(imp)
        if arr.ndim == 3 and arr.shape[-1] == 3:
            return np.asarray(arr[..., c_idx], dtype=np.float64)
        flat_rgb = arr.reshape(-1, imp.height, imp.width, 3)
        idx = max(0, min(imp.current_slice - 1, flat_rgb.shape[0] - 1))
        return np.asarray(flat_rgb[idx, ..., c_idx], dtype=np.float64)

    if imp.n_channels >= channel_1based:
        _, cur_z, cur_t = imp.position_from_index(imp.current_slice)
        arr5d = api.to_numpy(imp, hyperstack=True)
        return np.asarray(
            arr5d[cur_t - 1, cur_z - 1, c_idx], dtype=np.float64
        )

    arr = api.to_numpy(imp)
    if arr.ndim == 3 and c_idx < arr.shape[0]:
        return np.asarray(arr[c_idx], dtype=np.float64)
    if arr.ndim == 2 and c_idx == 0:
        return np.asarray(arr, dtype=np.float64)
    return None


def _resolve_channel(
    spec: str,
) -> tuple[np.ndarray, ImagePlus, str] | None:
    """Resolve an image title or `'Active C<k>'` into `(plane, ImagePlus, label)`."""
    cleaned = (spec or "").strip()
    match = _ACTIVE_CHANNEL_RE.match(cleaned)
    if match:
        ch_num = int(match.group(1))
        active = api.active_image()
        if active is None:
            return None
        plane = _extract_active_channel(active, ch_num)
        if plane is None:
            return None
        return plane, active, f"{active.title}:C{ch_num}"

    imp = _find_open_image(cleaned)
    if imp is None:
        return None
    return _extract_current_2d_plane(imp), imp, imp.title


class ColocalizationQuantifier:
    """Fijera PlugIn computing dual-channel fluorescence colocalization metrics."""

    def run(self, arg: str = "") -> None:
        titles = _list_open_titles()
        active = api.active_image()
        if not titles and active is None:
            IJ.error("Colocalization Quantifier", "No image open.")
            return

        ch1_choices = list(titles)
        if "Active C1" not in ch1_choices:
            ch1_choices.append("Active C1")
        ch2_choices = list(titles)
        if "Active C2" not in ch2_choices:
            ch2_choices.append("Active C2")

        active_is_multichannel = active is not None and (
            active.n_channels >= 2
            or active.image_type == COLOR_RGB
            or (len(titles) == 1 and active.n_slices >= 2)
        )
        if active_is_multichannel:
            default_ch1 = "Active C1"
            default_ch2 = "Active C2"
        elif len(titles) >= 2:
            default_ch1 = titles[0]
            default_ch2 = titles[1]
        else:
            default_ch1 = "Active C1"
            default_ch2 = "Active C2"

        injected_options = False
        if arg and arg.strip() and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("Colocalization Quantifier")
            gd.add_choice("Channel_1:", tuple(ch1_choices), default_ch1)
            gd.add_choice("Channel_2:", tuple(ch2_choices), default_ch2)
            gd.add_choice(
                "Threshold_method:",
                THRESHOLD_METHODS,
                THRESHOLD_METHODS[0],
            )
            gd.add_checkbox("Use_ROI", False)
            gd.add_checkbox("Show_cytofluorogram", False)
            gd.show_dialog()
            if gd.was_canceled:
                return

            ch1_spec = (gd.get_next_choice() or default_ch1).strip()
            ch2_spec = (gd.get_next_choice() or default_ch2).strip()
            threshold_method = (
                gd.get_next_choice() or THRESHOLD_METHODS[0]
            ).strip()
            use_roi = bool(gd.get_next_boolean())
            show_cyto = bool(gd.get_next_boolean())
        finally:
            if injected_options:
                macro.set_options(None)

        resolved1 = _resolve_channel(ch1_spec)
        if resolved1 is None:
            IJ.error(
                "Colocalization Quantifier",
                f"Could not resolve Channel 1: {ch1_spec!r}.",
            )
            return
        resolved2 = _resolve_channel(ch2_spec)
        if resolved2 is None:
            IJ.error(
                "Colocalization Quantifier",
                f"Could not resolve Channel 2: {ch2_spec!r}.",
            )
            return

        plane1, imp1, label1 = resolved1
        plane2, imp2, label2 = resolved2

        if plane1.shape != plane2.shape:
            IJ.error(
                "Colocalization Quantifier",
                f"Channel dimensions differ: {plane1.shape} vs {plane2.shape}.",
            )
            return

        mask: np.ndarray | None = None
        if use_roi:
            roi = imp1.roi or imp2.roi or (active.roi if active is not None else None)
            if roi is not None:
                mask = api.roi_to_mask(roi, plane1.shape)

        metrics = compute_colocalization(
            plane1,
            plane2,
            threshold_method=threshold_method,
            mask=mask,
        )

        row: dict[str, float | str] = {
            "Label": f"{label1} vs {label2}",
            "Channel_1": label1,
            "Channel_2": label2,
            "Threshold_Method": threshold_method,
            "Threshold_1": metrics["Threshold_1"],
            "Threshold_2": metrics["Threshold_2"],
            "N_pixels": metrics["N_pixels"],
            "Pearson_r": metrics["Pearson_r"],
            "Manders_M1": metrics["Manders_M1"],
            "Manders_M2": metrics["Manders_M2"],
            "Manders_tM1": metrics["Manders_tM1"],
            "Manders_tM2": metrics["Manders_tM2"],
            "Li_ICQ": metrics["Li_ICQ"],
        }

        rt = api.dicts_to_results([row], title="Results", show=True)
        analyzer.set_results_table(rt)

        if show_cyto:
            cyto = build_cytofluorogram(plane1, plane2, mask=mask, bins=256)
            cyto_imp = api.from_numpy(
                cyto,
                title=f"Cytofluorogram ({label1} vs {label2})",
                show=True,
            )
            if WindowManager.get_image_by_title(cyto_imp.title) is None:
                WindowManager.set_current_image(cyto_imp)

        IJ.show_status(
            f"Colocalization: r={metrics['Pearson_r']:.4f}, "
            f"M1={metrics['Manders_M1']:.4f}, M2={metrics['Manders_M2']:.4f}, "
            f"ICQ={metrics['Li_ICQ']:.4f} (N={int(metrics['N_pixels'])})"
        )


def get_plugins() -> list[dict[str, object]]:
    """Return `fijera.plugins` entry-point descriptors for `ColocalizationQuantifier`."""
    return [
        {
            "menu": MENU_PATH,
            "label": COMMAND_LABEL,
            "command": ColocalizationQuantifier,
            "arg": "",
        }
    ]


def register_pyfiji_plugin(menus) -> list[dict[str, object]]:
    """Entry-point hook compatible with `fijera.ext.entry_points`."""
    return get_plugins()
