"""NOT A TRANSCRIPTION — cleanroom Batch Multi-Channel Folder Quantifier reference plugin for Fijera.

Iterates matching image files in a folder via `fijera.api.open_image` (supporting TIFF,
OME-TIFF, `.npy`, `.npz`, `.png`, `.bmp`, `.webp`, etc. through `fijera.ext.readers`),
computes per-file/per-channel intensity and foreground-fraction summary statistics using
`fijera.api.to_numpy`, populates a `ResultsTable` via `fijera.api.dicts_to_results`, and
writes a clean UTF-8 CSV file.
"""
from __future__ import annotations

import csv
import fnmatch
import pathlib
import re

import numpy as np

from fijera import api
from fijera.ext import readers
from fijera.ij1 import analyzer, macro
from fijera.ij1.generic_dialog import GenericDialog
from fijera.ij1.ij import IJ
from fijera.ij1.image_plus import COLOR_RGB, ImagePlus

MENU_PATH = "Plugins>Fijera Examples"
COMMAND_LABEL = "Batch Folder Quantifier..."

THRESHOLD_METHODS: tuple[str, ...] = ("Otsu", "Mean", "Median", "Triangle")

IMAGE_EXTENSIONS: tuple[str, ...] = (
    ".ome.tif",
    ".ome.tiff",
    ".tif",
    ".tiff",
    ".npy",
    ".npz",
    ".png",
    ".jpg",
    ".jpeg",
    ".bmp",
    ".dib",
    ".webp",
    ".gif",
    ".pgm",
    ".ppm",
    ".pbm",
    ".fits",
    ".nd2",
    ".czi",
    ".lif",
)

CSV_FIELDNAMES: tuple[str, ...] = (
    "Label",
    "File",
    "Channel",
    "Width",
    "Height",
    "Mean",
    "StdDev",
    "Min",
    "Max",
    "IntegratedInt",
    "Threshold",
    "ForegroundPixels",
    "ForegroundFraction",
    "ForegroundMean",
)


def _otsu_from_hist(counts: np.ndarray, bin_centers: np.ndarray) -> float:
    w0 = np.cumsum(counts)[:-1]
    w1 = np.cumsum(counts[::-1])[::-1][1:]
    cum_sum = np.cumsum(counts * bin_centers)
    total_sum = cum_sum[-1]

    valid = (w0 > 0.0) & (w1 > 0.0)
    if not np.any(valid):
        return float(0.5 * (bin_centers[0] + bin_centers[-1]))

    safe_w0 = np.where(w0 > 0.0, w0, 1.0)
    safe_w1 = np.where(w1 > 0.0, w1, 1.0)
    mean0 = np.where(valid, cum_sum[:-1] / safe_w0, 0.0)
    mean1 = np.where(valid, (total_sum - cum_sum[:-1]) / safe_w1, 0.0)
    between_var = w0 * w1 * (mean0 - mean1) ** 2
    return float(bin_centers[int(np.argmax(between_var))])


def _triangle_from_hist(counts: np.ndarray, bin_centers: np.ndarray) -> float:
    nz = np.nonzero(counts > 0)[0]
    if nz.size < 2:
        return float(bin_centers[0])
    first_nz = int(nz[0])
    last_nz = int(nz[-1])
    peak_idx = int(np.argmax(counts))
    peak_val = float(counts[peak_idx])

    if (last_nz - peak_idx) >= (peak_idx - first_nz):
        end_idx = last_nz
        indices = np.arange(peak_idx, end_idx + 1)
    else:
        end_idx = first_nz
        indices = np.arange(end_idx, peak_idx + 1)

    if indices.size < 2 or end_idx == peak_idx:
        return float(bin_centers[peak_idx])

    dx = float(end_idx - peak_idx)
    dy = float(counts[end_idx] - peak_val)
    norm = float(np.hypot(dx, dy))
    if norm == 0.0:
        return float(bin_centers[peak_idx])

    xs = indices.astype(np.float64)
    ys = counts[indices].astype(np.float64)
    distances = np.abs(dy * (xs - peak_idx) - dx * (ys - peak_val)) / norm
    best = int(indices[int(np.argmax(distances))])
    return float(bin_centers[best])


def compute_auto_threshold(arr: np.ndarray, method: str = "Otsu") -> float:
    """Compute an auto-threshold value on `arr` using pure NumPy."""
    flat = np.asarray(arr, dtype=np.float64).ravel()
    flat = flat[np.isfinite(flat)]
    if flat.size == 0:
        return 0.0
    vmin = float(flat.min())
    vmax = float(flat.max())
    if vmin == vmax:
        return vmin

    norm = (method or "Otsu").strip().lower()
    if norm == "mean":
        return float(np.mean(flat))
    if norm == "median":
        return float(np.median(flat))

    counts, bin_edges = np.histogram(flat, bins=256, range=(vmin, vmax))
    counts_f = counts.astype(np.float64)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

    if norm == "triangle":
        return _triangle_from_hist(counts_f, bin_centers)
    return _otsu_from_hist(counts_f, bin_centers)


def _matches_pattern(filename: str, pattern: str) -> bool:
    """Return True if `filename` matches `pattern` (glob or substring, comma-separated)."""
    raw = (pattern or "*").strip()
    if not raw or raw in ("*", "*.*"):
        return True
    tokens = [tok.strip() for tok in re.split(r"[,;]", raw) if tok.strip()]
    if not tokens:
        return True
    lower_name = filename.lower()
    for tok in tokens:
        lower_tok = tok.lower()
        if lower_tok in ("*", "*.*"):
            return True
        if any(ch in lower_tok for ch in ("*", "?", "[")):
            if fnmatch.fnmatch(lower_name, lower_tok):
                return True
        elif lower_tok in lower_name:
            return True
    return False


def _is_supported_image_file(path: pathlib.Path, out_csv: pathlib.Path) -> bool:
    if not path.is_file():
        return False
    try:
        if path.resolve() == out_csv.resolve():
            return False
    except OSError:
        pass
    lower = path.name.lower()
    return lower.endswith(IMAGE_EXTENSIONS)


def _extract_channels(imp: ImagePlus) -> list[np.ndarray]:
    """Extract per-channel pixel arrays from `imp` via `fijera.api.to_numpy`."""
    if imp.image_type == COLOR_RGB:
        rgb = api.to_numpy(imp)
        return [np.asarray(rgb[..., c], dtype=np.float64) for c in range(3)]

    if imp.n_channels > 1:
        arr5d = api.to_numpy(imp, hyperstack=True)
        return [
            np.asarray(arr5d[:, :, c, :, :], dtype=np.float64)
            for c in range(imp.n_channels)
        ]

    arr = api.to_numpy(imp)
    if arr.ndim == 2:
        return [np.asarray(arr, dtype=np.float64)]
    if arr.ndim == 3:
        return [np.asarray(arr[c], dtype=np.float64) for c in range(arr.shape[0])]

    arr5d = api.to_numpy(imp, hyperstack=True)
    return [
        np.asarray(arr5d[:, :, c, :, :], dtype=np.float64)
        for c in range(arr5d.shape[2])
    ]


class BatchFolderQuantifier:
    """Fijera PlugIn quantifying multi-channel image folders into a ResultsTable and CSV."""

    def run(self, arg: str = "") -> None:
        readers.install()

        injected_options = False
        if arg and "=" in arg and macro.get_options() is None:
            macro.set_options(arg)
            injected_options = True

        try:
            gd = GenericDialog("Batch Folder Quantifier")
            gd.add_directory_field("Input_folder:", "")
            gd.add_file_field("Output_CSV:", "")
            gd.add_string_field("File_pattern:", "*", 20)
            gd.add_choice(
                "Auto_threshold_method:",
                THRESHOLD_METHODS,
                THRESHOLD_METHODS[0],
            )
            gd.show_dialog()
            if gd.was_canceled:
                return

            input_folder = (gd.get_next_string() or "").strip()
            output_csv = (gd.get_next_string() or "").strip()
            file_pattern = (gd.get_next_string() or "*").strip() or "*"
            threshold_method = (
                gd.get_next_choice() or THRESHOLD_METHODS[0]
            ).strip()
        finally:
            if injected_options:
                macro.set_options(None)

        if not input_folder:
            IJ.error("Batch Folder Quantifier", "No input folder specified.")
            return

        in_dir = pathlib.Path(input_folder)
        if not in_dir.is_dir():
            IJ.error(
                "Batch Folder Quantifier",
                f"Input folder does not exist: {input_folder}",
            )
            return

        out_path = (
            pathlib.Path(output_csv)
            if output_csv
            else (in_dir / "batch_quant_results.csv")
        )

        candidates = [
            entry
            for entry in sorted(in_dir.iterdir(), key=lambda p: p.name)
            if _is_supported_image_file(entry, out_path)
            and _matches_pattern(entry.name, file_pattern)
        ]

        rows: list[dict[str, float | str]] = []
        for idx, file_path in enumerate(candidates):
            IJ.show_progress_index(idx, max(len(candidates), 1))
            try:
                imp = api.open_image(file_path)
            except Exception as exc:
                IJ.log(
                    f"Batch Folder Quantifier: skipping {file_path.name} ({exc})"
                )
                continue
            if imp is None:
                continue

            channels = _extract_channels(imp)
            for ch_idx, ch_arr in enumerate(channels, start=1):
                thresh = compute_auto_threshold(ch_arr, threshold_method)
                fg_mask = ch_arr > thresh
                fg_pixels = int(np.count_nonzero(fg_mask))
                total_pixels = int(ch_arr.size)
                fg_fraction = (
                    float(fg_pixels / total_pixels) if total_pixels > 0 else 0.0
                )
                fg_mean = (
                    float(np.mean(ch_arr[fg_mask])) if fg_pixels > 0 else 0.0
                )

                rows.append(
                    {
                        "Label": f"{file_path.name}:C{ch_idx}",
                        "File": file_path.name,
                        "Channel": float(ch_idx),
                        "Width": float(imp.width),
                        "Height": float(imp.height),
                        "Mean": float(np.mean(ch_arr)),
                        "StdDev": float(np.std(ch_arr)),
                        "Min": float(np.min(ch_arr)),
                        "Max": float(np.max(ch_arr)),
                        "IntegratedInt": float(np.sum(ch_arr)),
                        "Threshold": float(thresh),
                        "ForegroundPixels": float(fg_pixels),
                        "ForegroundFraction": float(fg_fraction),
                        "ForegroundMean": float(fg_mean),
                    }
                )

        IJ.show_progress(1.0)

        rt = api.dicts_to_results(rows, title="Results", show=True)
        analyzer.set_results_table(rt)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(
                fh,
                fieldnames=list(CSV_FIELDNAMES),
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(rows)

        IJ.show_status(
            f"Quantified {len(candidates)} file(s), {len(rows)} channel(s) -> {out_path.name}"
        )


def get_plugins() -> list[dict[str, object]]:
    """Return `fijera.plugins` entry-point descriptors for `BatchFolderQuantifier`."""
    return [
        {
            "menu": MENU_PATH,
            "label": COMMAND_LABEL,
            "command": BatchFolderQuantifier,
            "arg": "",
        }
    ]


def register_pyfiji_plugin(menus) -> list[dict[str, object]]:
    """Entry-point hook compatible with `fijera.ext.entry_points`."""
    return get_plugins()
