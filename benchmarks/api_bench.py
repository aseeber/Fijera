"""Pure display-free Python API & I/O benchmark suite for PyFiji.

Benchmarks core non-GUI Python API paths (`pyfiji.api`, `TiffVirtualStack`,
`pyfiji.ext.batch.run_batch_folder`) and Layer-B bioimaging workflows
(`colocalize`, `track_spots`, `deconvolve_rl`, `segment_nuclei`, `stitch_grid`,
`erode_3d`/`analyze_morphology_3d`, `run_pipeline`, `optical_flow_pyramid`/
`flow_kinematics`, `localize_emitters`/`render_superres`, `build_kymograph`/
`structure_tensor_orientation`, `make_isotropic_3d`/`depth_coded_projection`,
`bilateral_filter_2d`/`extended_depth_of_field`, `correct_bleaching`/`compute_dff`/
`deconvolve_calcium_ar1`, `unmix_stains`/`estimate_stain_vectors_macenko`/
`quantify_stain_hscore`, `local_thickness_3d`/`euler_characteristic`/
`fractal_lacunarity`, `train_pixel_classifier`/`predict_pixel_labels`,
`destripe_fourier_2d`/`atrous_decompose_2d`/`compute_phasor`) against deterministic
synthetic images without importing Qt or `PySide6`.

CLI usage::

    python benchmarks/api_bench.py
    python benchmarks/api_bench.py --json
    python benchmarks/api_bench.py --suite all --json
    python benchmarks/api_bench.py --suite bioimaging --json
    python benchmarks/api_bench.py --suite core --json results.json
    python benchmarks/api_bench.py --suite layerb2 --json
    python benchmarks/api_bench.py --suite layerb3 --json
    python benchmarks/api_bench.py --suite perf_targets --json
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import hashlib
import io
import json
import os
import pathlib
import sys
import tempfile
import time
import tracemalloc
from collections.abc import Callable
from typing import Any, TypeVar

import numpy as np
import tifffile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

VALID_SUITES = (
    "default", "core", "bioimaging", "all", "layerb2", "layerb3", "scale", "hotspots", "perf_targets",
)
_Result = TypeVar("_Result")


@dataclasses.dataclass(frozen=True)
class ApiBenchRow:
    name: str
    operation: str
    wall_ms: float
    throughput: str
    peak_kb: float
    detail: str
    passed: bool = True


@dataclasses.dataclass(frozen=True, kw_only=True)
class TiffPerfBenchRow(ApiBenchRow):
    measurements: dict[str, dict[str, float | str]]


def _bench_to_numpy_zero_copy() -> ApiBenchRow:
    """Measure zero-copy `to_numpy` view creation vs `copy=True` on a 16x256x256 uint16 stack."""
    from pyfiji import api

    arr = np.arange(16 * 256 * 256, dtype=np.uint16).reshape(16, 256, 256)
    imp = api.from_numpy(arr, title="stack_2mb")

    # Warm-up
    _ = api.to_numpy(imp, copy=False)

    n_iters = 50
    t0 = time.perf_counter()
    for _ in range(n_iters):
        view = api.to_numpy(imp, copy=False)
    view_ms = ((time.perf_counter() - t0) * 1000.0) / n_iters

    t1 = time.perf_counter()
    for _ in range(n_iters):
        _ = api.to_numpy(imp, copy=True)
    copy_ms = ((time.perf_counter() - t1) * 1000.0) / n_iters

    with _trace_peak() as peak:
        api.to_numpy(imp, copy=False)
    view_kb = peak[0] / 1024.0
    if not np.shares_memory(view, imp.planes.array):
        raise AssertionError("to_numpy(copy=False) did not share memory with ArrayPlanes")

    return ApiBenchRow(
        name="to_numpy_zero_copy",
        operation="api.to_numpy(16x256x256 u16, copy=False)",
        wall_ms=view_ms,
        throughput=f"{(copy_ms / max(view_ms, 1e-6)):.1f}x faster vs copy ({copy_ms:.3f} ms)",
        peak_kb=view_kb,
        detail=f"shares_memory=True, view_peak={view_kb:.1f} KB (2048 KB buffer)",
    )


@contextlib.contextmanager
def _trace_peak():
    """Report peak bytes above the live allocation baseline during this block.

    Reset the process-wide peak while retaining caller-owned allocation traces.
    Only stop tracing when this context started it.
    """
    box: list[int] = [0]
    started_here = not tracemalloc.is_tracing()
    if started_here:
        tracemalloc.start()
    try:
        baseline = tracemalloc.get_traced_memory()[0]
        tracemalloc.reset_peak()
        yield box
    finally:
        if tracemalloc.is_tracing():
            box[0] = max(0, tracemalloc.get_traced_memory()[1] - baseline)
        if started_here and tracemalloc.is_tracing():
            tracemalloc.stop()


def _measure(
    workload: Callable[[], _Result],
    *,
    warmup: bool = False,
    validate: Callable[[_Result], None] | None = None,
) -> tuple[_Result, float, int]:
    """Time one untraced run and measure peak allocation on a separate run.

    tracemalloc has no pause operation. Restarting a caller's trace preserves its
    traceback depth but discards allocation history from before this benchmark.
    """
    depth = tracemalloc.get_traceback_limit() if tracemalloc.is_tracing() else None
    if depth is not None:
        tracemalloc.stop()
    try:
        if warmup:
            workload()
        start = time.perf_counter()
        result = workload()
        wall_ms = (time.perf_counter() - start) * 1000.0
    finally:
        if depth is not None:
            tracemalloc.start(depth)
    if validate is not None:
        validate(result)
    with _trace_peak() as peak:
        mem_result = workload()
    if validate is not None:
        validate(mem_result)
    return result, wall_ms, peak[0]


def _probe_virtual_stack(n_slices: int, slice_index: int, *, h: int = 256, w: int = 256) -> dict[str, Any]:
    """Open an ``n_slices`` TIFF virtually, read one plane, and report deterministic read counts.

    ``planes_read`` is ``TiffVirtualStack.cache_misses`` (physical page decodes, see
    ``virtual_stack.py:306``), so it is independent of timing and of cache hits.
    """
    from pyfiji import api
    from pyfiji.ext.virtual_stack import TiffVirtualStack

    cube = np.zeros((n_slices, h, w), dtype=np.uint16)
    for z in range(n_slices):
        cube[z] = (z * 100) + np.arange(w, dtype=np.uint16)[None, :]
    cube_kb = cube.nbytes / 1024.0

    with tempfile.TemporaryDirectory(prefix="pyfiji_apibench_vs_") as td:
        tif_path = pathlib.Path(td) / f"stack_{n_slices}slices.tif"
        tifffile.imwrite(str(tif_path), cube)
        del cube

        def open_and_read():
            imp = api.open_image(tif_path, virtual=True)
            try:
                open_misses = int(getattr(imp.planes, "cache_misses", 0))
                plane = api.to_numpy(imp, slice_index=slice_index)
                stack = imp.planes
                is_virtual = isinstance(stack, TiffVirtualStack)
                cached_n = len(stack.cached_slices()) if is_virtual else 0
                planes_read = int(stack.cache_misses) if is_virtual else -1
                return is_virtual, cached_n, planes_read, open_misses, plane
            finally:
                if isinstance(imp.planes, TiffVirtualStack):
                    imp.planes.close()

        (is_virtual, cached_n, planes_read, open_misses, plane), v_ms, v_peak = _measure(open_and_read)
        val_ok = int(plane[0, 10]) == ((slice_index - 1) * 100 + 10)

        with _trace_peak() as e_peak:
            api.open_image(tif_path, virtual=False)

    return {
        "wall_ms": v_ms,
        "peak_kb": v_peak / 1024.0,
        "eager_peak_kb": e_peak[0] / 1024.0,
        "cube_kb": cube_kb,
        "planes_total": n_slices,
        "planes_read": planes_read,
        "planes_requested": open_misses + 1,
        "open_reads": open_misses,
        "cached": cached_n,
        "is_virtual": is_virtual,
        "val_ok": val_ok,
    }


def _bench_virtual_stack_memory() -> ApiBenchRow:
    """Measure O(1) `tracemalloc` peak RAM for `open_image(..., virtual=True)` on a 50-slice stack."""
    probe = _probe_virtual_stack(50, 25)
    is_virtual, val_ok = probe["is_virtual"], probe["val_ok"]
    v_peak_kb, e_peak_kb = probe["peak_kb"], probe["eager_peak_kb"]
    if not is_virtual or not val_ok:
        raise AssertionError(f"TiffVirtualStack check failed (is_virtual={is_virtual}, val_ok={val_ok})")
    if probe["planes_read"] != probe["planes_requested"]:
        raise AssertionError(
            f"Virtual stack decoded {probe['planes_read']} of {probe['planes_total']} planes; "
            f"expected exactly {probe['planes_requested']}"
        )
    if v_peak_kb >= e_peak_kb * 0.5:
        raise AssertionError(
            f"Virtual stack peak ({v_peak_kb:.1f} KB) was not O(1) vs eager ({e_peak_kb:.1f} KB)"
        )

    ratio = e_peak_kb / max(v_peak_kb, 1e-6)
    return ApiBenchRow(
        name="tiff_virtual_stack_o1",
        operation="open_image(50x256x256 u16, virtual=True) + slice 25",
        wall_ms=probe["wall_ms"],
        throughput=f"{ratio:.1f}x lower peak RAM vs eager ({e_peak_kb:.0f} KB)",
        peak_kb=v_peak_kb,
        detail=(
            f"50 slices ({probe['cube_kb']:.0f} KB on disk), cached={probe['cached']} slice, "
            f"planes_read={probe['planes_read']}/{probe['planes_total']} "
            f"({probe['open_reads']} at open + 1 requested)"
        ),
    )


def _bench_virtual_stack_scaling() -> list[dict[str, Any]]:
    """Opt-in 8 / 64 / 256-plane virtual-stack scaling rows (one plane requested each)."""
    rows: list[dict[str, Any]] = []
    for n in (8, 64, 256):
        probe = _probe_virtual_stack(n, max(1, n // 2), h=128, w=128)
        if not probe["is_virtual"] or not probe["val_ok"]:
            raise AssertionError(f"scaling probe n={n} failed: {probe}")
        if probe["planes_read"] != probe["planes_requested"]:
            raise AssertionError(f"scaling probe n={n} decoded {probe['planes_read']} planes")
        rows.append(
            {
                "name": f"tiff_virtual_stack_scaling_{n}",
                "planes_total": n,
                "planes_read": probe["planes_read"],
                "wall_ms": probe["wall_ms"],
                "peak_kb": probe["peak_kb"],
            }
        )
    return rows


def _bench_labels_rois_roundtrip() -> ApiBenchRow:
    """Measure `labels_to_rois` -> `rois_to_labels` round-trip speed on 25 synthetic objects."""
    from pyfiji import api

    h, w = 256, 256
    yy, xx = np.mgrid[0:h, 0:w]
    labels = np.zeros((h, w), dtype=np.int32)
    label_id = 1
    for gy in range(5):
        for gx in range(5):
            cx = 26 + gx * 50
            cy = 26 + gy * 50
            mask = (xx - cx) ** 2 + (yy - cy) ** 2 <= 14 ** 2
            labels[mask] = label_id
            label_id += 1

    def workload():
        rois = api.labels_to_rois(labels, add_to_manager=False)
        rebuilt = api.rois_to_labels(rois, (h, w))
        return rois, rebuilt

    (rois, rebuilt), wall_ms, peak_bytes = _measure(workload)

    if len(rois) != 25 or not np.array_equal(labels, rebuilt):
        raise AssertionError(f"labels/rois round-trip mismatch: len={len(rois)}")

    objs_per_sec = len(rois) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="labels_rois_roundtrip",
        operation="labels_to_rois + rois_to_labels (256x256, 25 objects)",
        wall_ms=wall_ms,
        throughput=f"{objs_per_sec:.1f} ROIs/s (round-trip)",
        peak_kb=peak_bytes / 1024.0,
        detail="25/25 exact pixel-identical round-trip",
    )


def _bench_save_ome_tiff() -> ApiBenchRow:
    """Measure `save_ome_tiff` throughput on a 5D (T=2, Z=8, C=2, 128x128) uint16 hyperstack."""
    from pyfiji import api

    rng = np.random.default_rng(2104)
    arr5d = rng.integers(100, 4000, size=(2, 8, 2, 128, 128), dtype=np.uint16)
    imp = api.from_numpy(arr5d, title="hyper_1mb")
    api.set_calibration(imp, pixel_width=0.325, pixel_height=0.325, pixel_depth=1.0, unit="um")
    size_mb = arr5d.nbytes / (1024.0 * 1024.0)

    with tempfile.TemporaryDirectory(prefix="pyfiji_apibench_ome_") as td:
        def workload():
            return api.save_ome_tiff(imp, out_path, channel_names=("DAPI", "GFP"))

        out_path = pathlib.Path(td) / "bench_out.ome.tif"
        t0 = time.perf_counter()
        written = workload()
        wall_ms = (time.perf_counter() - t0) * 1000.0
        file_kb = written.stat().st_size / 1024.0
        out_path = pathlib.Path(td) / "memory.ome.tif"
        with _trace_peak() as peak:
            workload()
        peak_bytes = peak[0]

    mb_s = size_mb / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="save_ome_tiff",
        operation="api.save_ome_tiff(2x8x2x128x128 u16, 1.0 MiB)",
        wall_ms=wall_ms,
        throughput=f"{mb_s:.2f} MiB/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"32 planes written ({file_kb:.1f} KB on disk)",
    )


def _bench_run_batch_folder() -> ApiBenchRow:
    """Measure `run_batch_folder` throughput over 10 synthetic 128x128 8-bit TIFF FOVs."""
    from pyfiji.ext.batch import run_batch_folder

    yy, xx = np.mgrid[0:128, 0:128]
    with tempfile.TemporaryDirectory(prefix="pyfiji_apibench_batch_") as td:
        root = pathlib.Path(td)
        in_dir = root / "in"
        out_dir = root / "out"
        in_dir.mkdir(parents=True, exist_ok=True)
        for k in range(10):
            img = np.full((128, 128), 20, dtype=np.uint8)
            cx, cy = 40 + (k % 5) * 12, 48 + (k // 5) * 28
            img[(xx - cx) ** 2 + (yy - cy) ** 2 <= 14 ** 2] = 210
            tifffile.imwrite(str(in_dir / f"fov_{k:02d}.tif"), img)

        eval_code = (
            'setAutoThreshold("Otsu dark");\n'
            'run("Convert to Mask");\n'
            'run("Measure");\n'
        )
        from pyfiji.ij1 import analyzer, threshold_adjuster, thresholder
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        saved_method = threshold_adjuster.method
        saved_th_method = thresholder._static_method
        saved_th_bg = thresholder._static_background
        saved_meas = analyzer.get_measurements()
        saved_prec = analyzer.get_precision()
        saved_rt = analyzer.get_results_table()
        saved_imgs = list(WindowManager.images)
        saved_curr = WindowManager.current_image
        saved_logs = list(IJ.logs)
        saved_statuses = list(IJ.statuses)

        def workload():
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    summary = run_batch_folder(
                        in_dir,
                        eval_code=eval_code,
                        out_dir=out_dir,
                        continue_on_error=False,
                    )
                if summary["succeeded"] != 10 or summary["failed"] != 0:
                    raise AssertionError(f"run_batch_folder failed: {summary}")
                return summary
            finally:
                threshold_adjuster.method = saved_method
                thresholder._static_method = saved_th_method
                thresholder._static_background = saved_th_bg
                analyzer.set_measurements(saved_meas)
                analyzer.set_precision(saved_prec)
                analyzer.set_results_table(saved_rt)
                WindowManager.reset()
                for im in saved_imgs:
                    WindowManager.add_image(im)
                WindowManager.set_current_image(saved_curr)
                IJ.logs[:] = saved_logs
                IJ.statuses[:] = saved_statuses

        t0 = time.perf_counter()
        summary = workload()
        wall_ms = (time.perf_counter() - t0) * 1000.0
        out_dir = root / "memory"
        with _trace_peak() as peak:
            workload()
        peak_bytes = peak[0]

    fps = 10.0 / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="run_batch_folder",
        operation="run_batch_folder(10x 128x128 TIFF, threshold+mask+measure)",
        wall_ms=wall_ms,
        throughput=f"{fps:.1f} files/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"{summary['succeeded']}/{summary['total']} succeeded",
    )


def _bench_colocalize() -> ApiBenchRow:
    """Measure `api.colocalize` on dual-channel 128x128 synthetic puncta with circular mask."""
    from pyfiji import api

    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w]
    ch1 = np.full((h, w), 10.0, dtype=np.float32)
    ch2 = np.full((h, w), 10.0, dtype=np.float32)
    for i in range(4):
        for j in range(4):
            cy, cx = 20 + i * 28, 20 + j * 28
            spot = np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 3.0 ** 2))
            ch1 += (200.0 * spot).astype(np.float32)
            if not (i == 3 and j == 3):
                ch2 += (180.0 * spot).astype(np.float32)
    mask = ((yy - 64) ** 2 + (xx - 64) ** 2) <= 58 ** 2

    def workload():
        res = api.colocalize(ch1, ch2, mask=mask, costes_randomizations=0)
        return res

    res, wall_ms, peak_bytes = _measure(workload)

    if res.pearson_r <= 0.5 or res.manders_m1 <= 0.0 or res.manders_m2 <= 0.0:
        raise AssertionError(
            f"colocalize produced unexpected metrics: r={res.pearson_r}, m1={res.manders_m1}, m2={res.manders_m2}"
        )

    mpix_s = (ch1.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="colocalize",
        operation="api.colocalize(128x128 dual-channel puncta + mask)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"r={res.pearson_r:.3f}, M1={res.manders_m1:.3f}, M2={res.manders_m2:.3f}",
    )


def _bench_track_spots() -> ApiBenchRow:
    """Measure `api.track_spots` on a synthetic 8x96x96 2D+T moving-spots stack."""
    from pyfiji import api

    n_frames, h, w = 8, 96, 96
    yy, xx = np.mgrid[0:h, 0:w]
    stack = np.full((n_frames, h, w), 5.0, dtype=np.float32)
    starts = ((20, 20), (20, 60), (50, 25), (55, 65), (70, 40))
    for t in range(n_frames):
        for sy, sx in starts:
            cy, cx = sy + t * 1.2, sx + t * 1.4
            stack[t] += (220.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 1.8 ** 2))).astype(
                np.float32
            )

    def workload():
        tracks = api.track_spots(
            stack,
            radius=2.0,
            threshold=20.0,
            max_distance=5.0,
            min_track_length=5,
        )
        return tracks

    tracks, wall_ms, peak_bytes = _measure(workload)

    if len(tracks) != len(starts) or any(len(tr.spots) != n_frames for tr in tracks):
        raise AssertionError(
            f"track_spots mismatch: tracks={len(tracks)}, lengths={[len(tr.spots) for tr in tracks]}"
        )

    fps = n_frames / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="track_spots",
        operation="api.track_spots(8x96x96 2D+T, 5 moving spots)",
        wall_ms=wall_ms,
        throughput=f"{fps:.1f} frames/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"{len(tracks)}/{len(starts)} full {n_frames}-frame tracks",
    )


def _bench_deconvolve_rl() -> ApiBenchRow:
    """Measure `api.deconvolve_rl` (10 iterations) on blurred synthetic 96x96 beads."""
    from pyfiji import api

    h, w = 96, 96
    truth = np.full((h, w), 2.0, dtype=np.float64)
    for cy in (24, 48, 72):
        for cx in (24, 48, 72):
            truth[cy, cx] = 500.0
    psf = api.gaussian_psf((11, 11), 1.5)
    pad = np.zeros((h, w), dtype=np.float64)
    pad[:11, :11] = psf
    pad = np.roll(pad, (-5, -5), axis=(0, 1))
    blurred = np.real(np.fft.ifft2(np.fft.fft2(truth) * np.fft.fft2(pad)))

    def workload():
        deconv = api.deconvolve_rl(blurred, psf, iterations=10)
        return deconv

    deconv, wall_ms, peak_bytes = _measure(workload)

    blur_peak = float(np.max(blurred))
    deconv_peak = float(np.max(deconv))
    if deconv.shape != blurred.shape or deconv_peak <= blur_peak or np.any(deconv < 0.0):
        raise AssertionError(
            f"deconvolve_rl failed: shape={deconv.shape}, peak {blur_peak:.1f} -> {deconv_peak:.1f}"
        )

    iters_s = 10.0 / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="deconvolve_rl",
        operation="api.deconvolve_rl(96x96, 11x11 PSF, 10 iters)",
        wall_ms=wall_ms,
        throughput=f"{iters_s:.1f} iters/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"bead peak {blur_peak:.1f} -> {deconv_peak:.1f}",
    )


def _bench_segment_nuclei() -> ApiBenchRow:
    """Measure `api.segment_nuclei` on 128x128 synthetic touching nuclei."""
    from pyfiji import api

    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.full((h, w), 15.0, dtype=np.float32)
    centers = (
        (32, 32),
        (32, 48),
        (32, 82),
        (32, 98),
        (88, 32),
        (88, 48),
        (88, 82),
        (88, 98),
    )
    for cy, cx in centers:
        img += (220.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 4.5 ** 2))).astype(
            np.float32
        )
    nuclei_u16 = img.astype(np.uint16)

    def workload():
        labels = api.segment_nuclei(nuclei_u16, min_distance=6, sigma=1.0, min_area=20)
        return labels

    labels, wall_ms, peak_bytes = _measure(workload)

    n_labels = int(labels.max())
    if labels.shape != nuclei_u16.shape or n_labels != len(centers):
        raise AssertionError(f"segment_nuclei expected {len(centers)} nuclei, got {n_labels}")

    mpix_s = (nuclei_u16.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="segment_nuclei",
        operation="api.segment_nuclei(128x128 u16, 4 touching pairs)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"{n_labels}/{len(centers)} nuclei separated",
    )


def _bench_stitch_grid() -> ApiBenchRow:
    """Measure `api.stitch_grid` on a 2x2 grid of 80x80 overlapping synthetic tiles."""
    from pyfiji import api

    yy, xx = np.mgrid[0:140, 0:140]
    canvas = np.full((140, 140), 10.0, dtype=np.float32)
    rng = np.random.default_rng(42)
    for _ in range(30):
        cy = float(rng.uniform(12.0, 128.0))
        cx = float(rng.uniform(12.0, 128.0))
        canvas += (180.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 4.0 ** 2))).astype(
            np.float32
        )
    tile_grid = [
        [canvas[0:80, 0:80].copy(), canvas[0:80, 60:140].copy()],
        [canvas[60:140, 0:80].copy(), canvas[60:140, 60:140].copy()],
    ]

    def workload():
        stitched = api.stitch_grid(
            tile_grid,
            overlap=0.25,
            compute_overlap=True,
            blend="linear",
            upsample_factor=4,
        )
        return stitched

    stitched, wall_ms, peak_bytes = _measure(workload)

    if len(stitched.placements) != 4 or stitched.image.shape != (140, 140):
        raise AssertionError(
            f"stitch_grid unexpected result: shape={stitched.image.shape}, placements={len(stitched.placements)}"
        )

    tiles_s = 4.0 / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="stitch_grid",
        operation="api.stitch_grid(2x2 tiles @ 80x80, 25% overlap)",
        wall_ms=wall_ms,
        throughput=f"{tiles_s:.1f} tiles/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"canvas={stitched.image.shape[0]}x{stitched.image.shape[1]}, rms={stitched.rms_residual:.3f}",
    )


def _bench_morphology3d() -> ApiBenchRow:
    """Measure `api.erode_3d` and `api.analyze_morphology_3d` on 24x64x64 3D blobs."""
    from pyfiji import api

    zz, yy, xx = np.mgrid[0:24, 0:64, 0:64]
    labels3d = np.zeros((24, 64, 64), dtype=np.int32)
    blob_centers = ((12, 20, 20), (12, 20, 44), (12, 44, 20), (12, 44, 44))
    for idx, (cz, cy, cx) in enumerate(blob_centers, start=1):
        labels3d[(zz - cz) ** 2 + (yy - cy) ** 2 + (xx - cx) ** 2 <= 6 ** 2] = idx
    mask3d = labels3d > 0
    intensity3d = (mask3d.astype(np.float32) * 100.0) + 5.0

    def workload():
        eroded = api.erode_3d(mask3d, radius=1)
        stats = api.analyze_morphology_3d(labels3d, intensity=intensity3d, voxel_size=(1.0, 0.5, 0.5))
        return eroded, stats

    (eroded, stats), wall_ms, peak_bytes = _measure(workload)

    orig_fg = int(np.count_nonzero(mask3d))
    eroded_fg = int(np.count_nonzero(eroded))
    if eroded.shape != mask3d.shape or eroded_fg >= orig_fg or len(stats) != len(blob_centers):
        raise AssertionError(
            f"morphology3d check failed: eroded={eroded_fg}/{orig_fg}, objects={len(stats)}"
        )

    mvox_s = (mask3d.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="morphology3d",
        operation="api.erode_3d + analyze_morphology_3d (24x64x64, 4 blobs)",
        wall_ms=wall_ms,
        throughput=f"{mvox_s:.2f} MVox/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"{len(stats)} objects, eroded {orig_fg} -> {eroded_fg} vox",
    )


def _bench_pipeline() -> ApiBenchRow:
    """Measure `api.run_pipeline` on a compact synthetic 4-step YAML pipeline in `TemporaryDirectory`."""
    from pyfiji import api

    yy, xx = np.mgrid[0:64, 0:64]
    img = np.full((64, 64), 12.0, dtype=np.float32)
    for cy, cx in ((20, 20), (20, 44), (44, 24), (44, 44)):
        img += (200.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 4.5 ** 2))).astype(
            np.float32
        )
    img_u16 = img.astype(np.uint16)

    with tempfile.TemporaryDirectory(prefix="pyfiji_apibench_pipe_") as td:
        root = pathlib.Path(td)
        in_tif = root / "input.tif"
        out_tif = root / "corrected.tif"
        yaml_path = root / "workflow.yaml"
        tifffile.imwrite(str(in_tif), img_u16)
        yaml_path.write_text(
            "\n".join(
                [
                    "name: bench_pipeline",
                    "variables:",
                    f"  input_path: {in_tif.as_posix()}",
                    f"  output_path: {out_tif.as_posix()}",
                    "steps:",
                    "  - id: load",
                    "    op: open",
                    "    params:",
                    "      path: ${input_path}",
                    "  - id: shade",
                    "    op: shading_correction",
                    "    inputs:",
                    "      image: ${load}",
                    "    params:",
                    "      poly_order: 2",
                    "  - id: seg",
                    "    op: api.segment_nuclei",
                    "    inputs:",
                    "      image: ${shade}",
                    "    params:",
                    "      min_distance: 6",
                    "      min_area: 15",
                    "  - id: write",
                    "    op: save",
                    "    inputs:",
                    "      image: ${shade}",
                    "    params:",
                    "      path: ${output_path}",
                ]
            )
            + "\n",
            encoding="utf-8",
        )

        def workload():
            return api.run_pipeline(yaml_path, variables={"output_path": output_path.as_posix()})

        output_path = out_tif
        t0 = time.perf_counter()
        result = workload()
        wall_ms = (time.perf_counter() - t0) * 1000.0
        out_exists = out_tif.exists() and out_tif.stat().st_size > 0
        output_path = root / "memory.tif"
        with _trace_peak() as peak:
            workload()
        peak_bytes = peak[0]
        seg_labels = result.outputs.get("seg")
        n_seg = int(np.max(seg_labels)) if seg_labels is not None else 0

    if len(result.steps) != 4 or not out_exists or n_seg != 4:
        raise AssertionError(
            f"pipeline failed: steps={len(result.steps)}, out_exists={out_exists}, n_seg={n_seg}"
        )

    steps_s = len(result.steps) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="pipeline",
        operation="api.run_pipeline(4-step YAML: open+shade+segment+save)",
        wall_ms=wall_ms,
        throughput=f"{steps_s:.1f} steps/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"{len(result.steps)} steps, {n_seg} nuclei, TIFF saved",
    )


def _bench_optical_flow() -> ApiBenchRow:
    """Measure `api.optical_flow_pyramid` + `api.flow_kinematics` on synthetic 64x64 frames."""
    from pyfiji import api

    h, w = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    def _tex(y: np.ndarray, x: np.ndarray) -> np.ndarray:
        return (
            50.0
            + 40.0 * np.sin(2.0 * np.pi * x / 16.0) * np.cos(2.0 * np.pi * y / 16.0)
            + 30.0 * np.sin(2.0 * np.pi * (x + y) / 11.0)
        )

    f0 = _tex(yy, xx)
    f1 = _tex(yy - 1.2, xx - 1.8)

    def workload():
        flow = api.optical_flow_pyramid(f0, f1, levels=3, window_radius=3, warp_iters=2)
        kin = api.flow_kinematics(flow, pixel_size=0.25, dt=0.5)
        return flow, kin

    (flow, kin), wall_ms, peak_bytes = _measure(workload)

    if (
        flow.shape != (2, h, w)
        or not np.all(np.isfinite(flow))
        or kin.mean_speed <= 0.0
        or kin.max_speed < kin.mean_speed
    ):
        raise AssertionError(
            f"optical_flow check failed: shape={flow.shape}, mean={kin.mean_speed}, max={kin.max_speed}"
        )

    mpix_s = (f0.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="optical_flow",
        operation="api.optical_flow_pyramid + flow_kinematics (64x64, 3 levels)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"mean_speed={kin.mean_speed:.3f}, max_speed={kin.max_speed:.3f}",
    )


def _bench_smlm_localize() -> ApiBenchRow:
    """Measure `api.localize_emitters` + `api.render_superres` on a synthetic 3x64x64 stack."""
    from pyfiji import api

    n_frames, h, w = 3, 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    stack = np.full((n_frames, h, w), 10.0, dtype=np.float32)
    centers = ((16.2, 16.7), (16.4, 46.3), (46.8, 16.1), (46.1, 46.6))
    for frame_idx in range(n_frames):
        for cy, cx in centers:
            dy = yy - (cy + 0.1 * frame_idx)
            dx = xx - (cx - 0.1 * frame_idx)
            stack[frame_idx] += (300.0 * np.exp(-(dy * dy + dx * dx) / (2.0 * 1.3 ** 2))).astype(
                np.float32
            )

    def workload():
        emitters = api.localize_emitters(
            stack,
            sigma_psf=1.3,
            threshold_factor=3.0,
            fit_radius=3,
            method="lsq",
            pixel_size=0.1,
        )
        sr = api.render_superres(emitters, shape=(128, 128), pixel_size=0.5, mode="gaussian")
        return emitters, sr

    (emitters, sr), wall_ms, peak_bytes = _measure(workload)

    expected_n = n_frames * len(centers)
    sr_peak = float(np.max(sr))
    if len(emitters) != expected_n or sr.shape != (128, 128) or sr.dtype != np.float32 or sr_peak <= 0.0:
        raise AssertionError(
            f"smlm_localize check failed: emitters={len(emitters)}/{expected_n}, sr={sr.shape} {sr.dtype}, peak={sr_peak}"
        )

    locs_s = len(emitters) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="smlm_localize",
        operation="api.localize_emitters + render_superres (3x64x64 -> 128x128)",
        wall_ms=wall_ms,
        throughput=f"{locs_s:.1f} locs/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"{len(emitters)} emitters -> {sr.shape[0]}x{sr.shape[1]} SR, peak={sr_peak:.2f}",
    )


def _bench_kymograph_orientation() -> ApiBenchRow:
    """Measure `api.build_kymograph` + `api.structure_tensor_orientation` on a 16x64x64 stack."""
    from pyfiji import api

    n_frames, h, w = 16, 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    stack = np.full((n_frames, h, w), 5.0, dtype=np.float32)
    for t in range(n_frames):
        cx = 12.0 + t * 2.2
        stack[t] += (200.0 * np.exp(-((yy - 32.0) ** 2 + (xx - cx) ** 2) / (2.0 * 2.0 ** 2))).astype(
            np.float32
        )

    def workload():
        kymo = api.build_kymograph(stack, [(32.0, 6.0), (32.0, 58.0)], line_width=3, step=1.0)
        ori = api.structure_tensor_orientation(kymo, sigma=1.5, gradient_sigma=0.8, degrees=True)
        return kymo, ori

    (kymo, ori), wall_ms, peak_bytes = _measure(workload)

    max_coh = float(np.max(ori.coherency))
    if (
        kymo.ndim != 2
        or kymo.shape[0] != n_frames
        or ori.orientation.shape != kymo.shape
        or max_coh <= 0.5
    ):
        raise AssertionError(
            f"kymograph_orientation check failed: kymo={kymo.shape}, ori={ori.orientation.shape}, max_coh={max_coh}"
        )

    fps = n_frames / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="kymograph_orientation",
        operation="api.build_kymograph + structure_tensor_orientation (16x64x64)",
        wall_ms=wall_ms,
        throughput=f"{fps:.1f} frames/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"kymo={kymo.shape[0]}x{kymo.shape[1]}, max_coherency={max_coh:.3f}",
    )


def _bench_volumes_3d() -> ApiBenchRow:
    """Measure `api.make_isotropic_3d` + `api.depth_coded_projection` on an 8x64x64 stack."""
    from pyfiji import api

    zz, yy, xx = np.mgrid[0:8, 0:64, 0:64].astype(np.float32)
    vol = (
        220.0 * np.exp(-((zz - 2.0) ** 2 / 1.5 + ((yy - 24.0) ** 2 + (xx - 24.0) ** 2) / (2.0 * 5.0 ** 2)))
        + 200.0 * np.exp(-((zz - 5.5) ** 2 / 1.5 + ((yy - 42.0) ** 2 + (xx - 42.0) ** 2) / (2.0 * 5.0 ** 2)))
    ).astype(np.float32)

    def workload():
        iso = api.make_isotropic_3d(vol, voxel_size=(1.0, 0.5, 0.5), target_voxel_size=0.5)
        proj = api.depth_coded_projection(iso, colormap="fire", mode="max")
        return iso, proj

    (iso, proj), wall_ms, peak_bytes = _measure(workload)

    proj_max = int(np.max(proj))
    if iso.shape != (16, 64, 64) or proj.shape != (64, 64, 3) or proj.dtype != np.uint8 or proj_max <= 0:
        raise AssertionError(
            f"volumes_3d check failed: iso={iso.shape}, proj={proj.shape} {proj.dtype}, max={proj_max}"
        )

    mvox_s = (iso.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="volumes_3d",
        operation="api.make_isotropic_3d + depth_coded_projection (8x64x64)",
        wall_ms=wall_ms,
        throughput=f"{mvox_s:.2f} MVox/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"iso={iso.shape[0]}x{iso.shape[1]}x{iso.shape[2]} -> {proj.shape[0]}x{proj.shape[1]} RGB",
    )


def _bench_denoise_edof() -> ApiBenchRow:
    """Measure `api.bilateral_filter_2d` + `api.extended_depth_of_field` on a 6x64x64 focus stack."""
    from pyfiji import api

    rng = np.random.default_rng(4042)
    n_slices, h, w = 6, 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    stack = np.empty((n_slices, h, w), dtype=np.float32)
    for z in range(n_slices):
        sig = 0.5 + abs(z - 2.5) * 1.2
        plane = 20.0 + 180.0 * np.exp(-((yy - 32.0) ** 2 + (xx - 32.0) ** 2) / (2.0 * (8.0 + sig) ** 2))
        stack[z] = (plane + rng.normal(0.0, 4.0, size=(h, w))).astype(np.float32)

    def workload():
        denoised = np.stack(
            [api.bilateral_filter_2d(stack[z], sigma_spatial=1.5, radius=2) for z in range(n_slices)],
            axis=0,
        )
        fused, height_map = api.extended_depth_of_field(denoised, method="laplacian", window_size=5)
        return fused, height_map

    (fused, height_map), wall_ms, peak_bytes = _measure(workload)

    if (
        fused.shape != (h, w)
        or height_map.shape != (h, w)
        or not np.all(np.isfinite(fused))
        or not np.all(np.isfinite(height_map))
    ):
        raise AssertionError(
            f"denoise_edof check failed: fused={fused.shape}, hmap={height_map.shape}"
        )

    mpix_s = (stack.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="denoise_edof",
        operation="api.bilateral_filter_2d + extended_depth_of_field (6x64x64)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=(
            f"fused={fused.shape[0]}x{fused.shape[1]}, "
            f"z_range=[{float(np.min(height_map)):.2f}, {float(np.max(height_map)):.2f}]"
        ),
    )


def _bench_timeseries() -> ApiBenchRow:
    """Measure `correct_bleaching` + `compute_dff` + `deconvolve_calcium_ar1` on synthetic time-series."""
    from pyfiji import api

    rng = np.random.default_rng(4101)
    n_t, h, w = 40, 32, 32
    t = np.arange(n_t, dtype=np.float64)
    decay = 200.0 * np.exp(-t / 30.0) + 30.0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    spatial = 0.6 + 0.4 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2.0 * 8.0 ** 2))
    stack = (decay[:, None, None] * spatial[None, :, :]).astype(np.float32)

    n_rois, n_frames = 4, 120
    gamma_true = 0.88
    traces = np.zeros((n_rois, n_frames), dtype=np.float64)
    for r in range(n_rois):
        spikes = np.zeros(n_frames, dtype=np.float64)
        for sp_t in (20 + r * 3, 55 + r * 2, 90 + r):
            spikes[sp_t] = 1.5
        cal = np.zeros(n_frames, dtype=np.float64)
        for k in range(n_frames):
            cal[k] = (gamma_true * cal[k - 1] if k > 0 else 0.0) + spikes[k]
        traces[r] = 100.0 + 40.0 * cal + rng.normal(0.0, 0.5, size=n_frames)

    def workload():
        bleached = api.correct_bleaching(stack, method="exponential")
        dff_res = api.compute_dff(traces, method="rolling_percentile", window=21, percentile=15.0)
        denoised, inferred = api.deconvolve_calcium_ar1(
            dff_res["dff"], gamma=gamma_true, lam=0.05, max_iter=150
        )
        return bleached, denoised, inferred

    (bleached, denoised, inferred), wall_ms, peak_bytes = _measure(workload)

    after_means = bleached.frame_means_after
    drift_pct = 100.0 * abs(float(after_means[-1] - after_means[0])) / max(float(after_means[0]), 1e-6)
    if drift_pct > 2.0 or denoised.shape != traces.shape or float(np.max(inferred)) <= 0.0:
        raise AssertionError(
            f"timeseries check failed: drift={drift_pct:.2f}%, shape={denoised.shape}, max_s={np.max(inferred)}"
        )

    frames_s = (n_t + n_rois * n_frames) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="timeseries",
        operation="correct_bleaching + compute_dff + deconvolve_calcium_ar1",
        wall_ms=wall_ms,
        throughput=f"{frames_s:.0f} samples/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"bleach drift={drift_pct:.2f}%, {n_rois}x{n_frames} AR(1) deconvolved",
    )


def _bench_pathology() -> ApiBenchRow:
    """Measure `unmix_stains` + `estimate_stain_vectors_macenko` + `quantify_stain_hscore` on 128x128 RGB."""
    from pyfiji import api
    from pyfiji.ext import pathology

    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    # Canonical H-DAB stain vectors (unit normalized)
    v_h = np.array([0.650, 0.704, 0.286], dtype=np.float64)
    v_h /= np.linalg.norm(v_h)
    v_dab = np.array([0.268, 0.570, 0.776], dtype=np.float64)
    v_dab /= np.linalg.norm(v_dab)

    c_h = np.full((h, w), 0.12, dtype=np.float64)
    c_dab = np.full((h, w), 0.03, dtype=np.float64)
    nuclei = np.zeros((h, w), dtype=np.int32)
    centers = ((32, 32, 0.05), (32, 92, 0.25), (92, 32, 0.45), (92, 92, 0.80))
    for idx, (cy, cx, dab_level) in enumerate(centers, start=1):
        mask = (yy - cy) ** 2 + (xx - cx) ** 2 <= 14.0 ** 2
        nuclei[mask] = idx
        c_h[mask] = 0.65
        c_dab[mask] = dab_level

    od = c_h[:, :, None] * v_h[None, None, :] + c_dab[:, :, None] * v_dab[None, None, :]
    rgb = pathology.optical_density_to_rgb(od, white_level=255.0)

    def workload():
        unmixed = api.unmix_stains(rgb, stain="H-DAB", nonneg=True)
        macenko = api.estimate_stain_vectors_macenko(rgb)
        hscore = api.quantify_stain_hscore(rgb, nuclei, stain="H-DAB")
        return unmixed, macenko, hscore

    (unmixed, macenko, hscore), wall_ms, peak_bytes = _measure(workload)

    n_nuclei = len(hscore.cell_labels)
    if (
        unmixed.concentrations.shape != (3, h, w)
        or macenko.shape != (3, 3)
        or n_nuclei != 4
        or not (0.0 <= hscore.h_score <= 300.0)
    ):
        raise AssertionError(
            f"pathology check failed: conc={unmixed.concentrations.shape}, macenko={macenko.shape}, "
            f"n_nuc={n_nuclei}, H={hscore.h_score}"
        )

    mpix_s = (h * w / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="pathology",
        operation="unmix_stains + macenko + quantify_stain_hscore (128x128 RGB)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"H-score={hscore.h_score:.1f}, {n_nuclei} nuclei graded",
    )


def _bench_morphometry() -> ApiBenchRow:
    """Measure `local_thickness_3d` + `euler_characteristic` + `fractal_lacunarity` on 16x32x32 volume."""
    from pyfiji import api

    d, h, w = 16, 32, 32
    zz, yy, xx = np.mgrid[0:d, 0:h, 0:w]
    vol = np.zeros((d, h, w), dtype=bool)
    # Two spheres joined by a bridge + a vertical rod (multi-radius trabecular-like structure)
    vol |= (zz - 8) ** 2 + (yy - 10) ** 2 + (xx - 10) ** 2 <= 5 ** 2
    vol |= (zz - 8) ** 2 + (yy - 22) ** 2 + (xx - 22) ** 2 <= 6 ** 2
    vol |= ((zz - 8) ** 2 + (yy - 16) ** 2 <= 2 ** 2) & (xx >= 8) & (xx <= 24)
    vol |= ((yy - 16) ** 2 + (xx - 16) ** 2 <= 2 ** 2) & (zz >= 2) & (zz <= 14)

    def workload():
        thick = api.local_thickness_3d(vol, spacing=(1.0, 1.0, 1.0))
        chi = api.euler_characteristic(vol)
        frac = api.fractal_lacunarity(vol[8])
        return thick, chi, frac

    (thick, chi, frac), wall_ms, peak_bytes = _measure(workload)

    max_th = float(np.max(thick))
    if thick.shape != vol.shape or max_th <= 0.0 or not np.isfinite(frac.fractal_dimension):
        raise AssertionError(
            f"morphometry check failed: shape={thick.shape}, max_th={max_th}, fd={frac.fractal_dimension}"
        )

    mvox_s = (vol.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="morphometry",
        operation="local_thickness_3d + euler_characteristic + fractal_lacunarity (16x32x32)",
        wall_ms=wall_ms,
        throughput=f"{mvox_s:.2f} MVox/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"max_diam={max_th:.2f}, chi={chi}, FD={frac.fractal_dimension:.2f}",
    )


def _bench_classify() -> ApiBenchRow:
    """Measure `train_pixel_classifier` + `predict_pixel_labels` on a synthetic 64x64 image."""
    from pyfiji import api

    rng = np.random.default_rng(4104)
    h, w = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    gt = np.zeros((h, w), dtype=bool)
    for cy, cx in ((18, 18), (18, 46), (46, 18), (46, 46)):
        gt |= (yy - cy) ** 2 + (xx - cx) ** 2 <= 9.0 ** 2
    img = (np.where(gt, 190.0, 35.0) + rng.normal(0.0, 8.0, size=(h, w))).astype(np.float32)

    scribbles = np.zeros((h, w), dtype=np.int32)
    scribbles[14:22, 14:22] = 2
    scribbles[42:50, 42:50] = 2
    scribbles[2:8, 2:60] = 1
    scribbles[56:62, 2:60] = 1

    def workload():
        model = api.train_pixel_classifier(
            img,
            scribbles,
            sigmas=(1.0, 2.0),
            features=("gaussian", "gradient", "laplacian"),
            n_trees=15,
            max_depth=6,
            seed=42,
        )
        preds = api.predict_pixel_labels(model, img)
        return model, preds

    (model, preds), wall_ms, peak_bytes = _measure(workload)

    acc = float(np.mean((preds == 2) == gt))
    if preds.shape != (h, w) or acc < 0.90:
        raise AssertionError(f"classify check failed: shape={preds.shape}, acc={acc:.3f}")

    kpix_s = (h * w / 1e3) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="classify",
        operation="train_pixel_classifier + predict_pixel_labels (64x64, 15 trees)",
        wall_ms=wall_ms,
        throughput=f"{kpix_s:.1f} kPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"acc={acc:.3f}, trees={len(model.trees)}, feats={len(model.feature_names)}",
    )


def _bench_fourier() -> ApiBenchRow:
    """Measure `destripe_fourier_2d` + `atrous_decompose_2d`/`reconstruct` + `compute_phasor`."""
    from pyfiji import api

    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    clean = 80.0 + 100.0 * np.exp(-((yy - 64.0) ** 2 + (xx - 64.0) ** 2) / (2.0 * 18.0 ** 2))
    stripes = 25.0 * np.sin(2.0 * np.pi * yy / 8.0)
    striped = (clean + stripes).astype(np.float32)

    n_bins = 32
    period_ns = 12.5  # 80 MHz
    t_ns = (np.arange(n_bins, dtype=np.float64) + 0.5) * (period_ns / n_bins)
    decay = np.exp(-t_ns / 2.5)
    flim = np.broadcast_to(decay[:, None, None], (n_bins, 32, 32)).astype(np.float32).copy()

    def workload():
        destriped = api.destripe_fourier_2d(striped, angle_deg=0.0, sigma_perp=3.0, sigma_parallel=0.5)
        details, residual = api.atrous_decompose_2d(clean, scales=3)
        recon = api.atrous_reconstruct_2d(details, residual)
        phasor = api.compute_phasor(flim, frequency_mhz=80.0)
        return destriped, recon, phasor

    (destriped, recon, phasor), wall_ms, peak_bytes = _measure(workload)

    recon_err = float(np.max(np.abs(recon - clean)))
    stripe_before = float(np.std(striped - clean))
    stripe_after = float(np.std(destriped - clean))
    g_mean = float(np.mean(phasor.g))
    s_mean = float(np.mean(phasor.s))
    if recon_err > 1e-10 or stripe_after >= stripe_before * 0.5 or not np.isfinite(g_mean):
        raise AssertionError(
            f"fourier check failed: recon_err={recon_err}, stripe {stripe_before:.2f}->{stripe_after:.2f}"
        )

    mpix_s = ((h * w + flim.size) / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="fourier",
        operation="destripe_fourier_2d + atrous_2d + compute_phasor (128x128 + 32x32x32)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"stripe_sd {stripe_before:.1f}->{stripe_after:.1f}, g={g_mean:.3f}, s={s_mean:.3f}",
    )


def _bench_filaments() -> ApiBenchRow:
    """Measure `trace_filament` along a deterministic bright diagonal ridge on a 64x64 image."""
    from pyfiji import api

    h, w = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    # Ridge along y = x: Gaussian profile on the perpendicular distance.
    dist = np.abs(yy - xx) / np.sqrt(2.0)
    image = (10.0 + 200.0 * np.exp(-(dist**2) / (2.0 * 1.5**2))).astype(np.float32)
    start, end = (6, 6), (57, 57)

    def workload():
        path, cost = api.trace_filament(image, start, end, ridge_sigma=1.0, cost_power=2.0)
        return path, cost

    (path, cost), wall_ms, peak_bytes = _measure(workload)

    path = np.asarray(path)
    off_ridge = float(np.max(np.abs(path[:, 0] - path[:, 1]))) if len(path) else float("inf")
    if len(path) < 2 or not np.isfinite(float(cost)) or off_ridge > 3.0:
        raise AssertionError(
            f"filaments check failed: n={len(path)}, cost={cost}, off_ridge={off_ridge}"
        )

    return ApiBenchRow(
        name="filaments",
        operation="api.trace_filament(64x64 diagonal ridge, ridge_sigma=1.0)",
        wall_ms=wall_ms,
        throughput=f"{(h * w / 1e6) / max(wall_ms / 1000.0, 1e-6):.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"path_len={len(path)}, cost={float(cost):.3f}, max_off_ridge={off_ridge:.1f} px",
    )


def _bench_registration() -> ApiBenchRow:
    """Measure `register_rigid_stack` on a 3-frame synthetic stack with a small angle sweep."""
    from pyfiji import api

    h, w = 48, 48
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    frames = []
    for dy, dx in ((0, 0), (2, -1), (-1, 2)):
        blob = np.exp(-((yy - 24.0 - dy) ** 2 + (xx - 20.0 - dx) ** 2) / (2.0 * 4.0**2))
        blob += 0.6 * np.exp(-((yy - 14.0 - dy) ** 2 + (xx - 32.0 - dx) ** 2) / (2.0 * 3.0**2))
        frames.append(100.0 * blob)
    stack = np.stack(frames).astype(np.float32)

    def workload():
        aligned, transforms = api.register_rigid_stack(
            stack, reference_index=0, angle_range=(-4.0, 4.0), angle_step=2.0
        )
        return aligned, transforms

    (aligned, transforms), wall_ms, peak_bytes = _measure(workload)

    aligned = np.asarray(aligned)
    if aligned.shape != stack.shape or len(transforms) != stack.shape[0]:
        raise AssertionError(
            f"registration check failed: aligned={aligned.shape}, n_transforms={len(transforms)}"
        )
    err_before = float(np.mean(np.abs(stack[1:] - stack[0])))
    err_after = float(np.mean(np.abs(aligned[1:] - aligned[0])))
    if not np.isfinite(err_after) or err_after >= err_before:
        raise AssertionError(f"registration did not reduce error: {err_before:.3f}->{err_after:.3f}")

    mpix_s = (stack.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="registration",
        operation="api.register_rigid_stack(3x48x48, angles -4..4 step 2)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"mean_abs_err {err_before:.3f}->{err_after:.3f}, n_transforms={len(transforms)}",
    )


def _bench_spectral() -> ApiBenchRow:
    """Measure `unmix_spectral` (NNLS) on a 3-channel, 2-fluorophore 32x32 synthetic stack."""
    from pyfiji import api

    h, w = 32, 32
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    a = 100.0 * np.exp(-((yy - 10.0) ** 2 + (xx - 10.0) ** 2) / (2.0 * 5.0**2))
    b = 80.0 * np.exp(-((yy - 22.0) ** 2 + (xx - 22.0) ** 2) / (2.0 * 5.0**2))
    sources = np.stack([a, b])  # (n_fluorophores, H, W)
    mixing = np.array([[0.8, 0.1], [0.15, 0.3], [0.05, 0.6]], dtype=np.float64)  # (n_channels, n_fluors)
    stack = np.tensordot(mixing, sources, axes=([1], [0])).astype(np.float32)  # (3, H, W)

    def workload():
        unmixed, residual = api.unmix_spectral(stack, mixing, method="nnls", n_iter=50)
        return unmixed, residual

    (unmixed, residual), wall_ms, peak_bytes = _measure(workload)

    unmixed = np.asarray(unmixed)
    recovered = float(np.max(np.abs(unmixed - sources.astype(unmixed.dtype)))) if unmixed.shape == sources.shape else float("inf")
    if not np.isfinite(float(residual)) or recovered > 5.0:
        raise AssertionError(
            f"spectral check failed: shape={unmixed.shape}, residual={residual}, max_err={recovered}"
        )

    mpix_s = (stack.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="spectral",
        operation="api.unmix_spectral(3ch x 32x32 -> 2 fluorophores, nnls)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"residual={float(residual):.4g}, max_abs_err={recovered:.3f}",
    )


def _bench_profiling() -> ApiBenchRow:
    """Measure `radial_profile` + `azimuthal_profile` on a 64x64 Gaussian spot."""
    from pyfiji import api

    h, w = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    image = (255.0 * np.exp(-((yy - 32.0) ** 2 + (xx - 32.0) ** 2) / (2.0 * 10.0**2))).astype(
        np.float32
    )
    center = (32.0, 32.0)

    def workload():
        radial = api.radial_profile(image, center=center, max_radius=30.0, bin_width=1.0)
        angles, values = api.azimuthal_profile(image, center=center, r_min=0.0, r_max=20.0, n_bins=36)
        return radial, angles, values

    (radial, angles, values), wall_ms, peak_bytes = _measure(workload)

    profile = np.asarray(radial.profile, dtype=np.float64)
    values = np.asarray(values, dtype=np.float64)
    finite = profile[np.isfinite(profile)]
    if len(finite) < 10 or finite[0] <= finite[-1] or len(angles) != 36 or not np.all(np.isfinite(values)):
        raise AssertionError(
            f"profiling check failed: n_radial={len(finite)}, n_angles={len(angles)}"
        )

    mpix_s = (2 * h * w / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="profiling",
        operation="api.radial_profile + api.azimuthal_profile (64x64 Gaussian)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"radial {finite[0]:.1f}->{finite[-1]:.1f}, azimuthal_sd={float(np.std(values)):.3f}",
    )


def _bench_hyperstack_ops() -> ApiBenchRow:
    """Measure axis-aware 5D `from_numpy` -> `split_channels`/`merge_channels`/`slice_hyperstack`/`project_hyperstack`."""
    from pyfiji import api

    arr = np.arange(2 * 3 * 2 * 16 * 16, dtype=np.uint16).reshape(2, 3, 2, 16, 16)
    def workload():
        imp = api.from_numpy(
            arr,
            title="hyper_b3",
            axes="TCZYX",
            channel_names=["DAPI", "GFP", "RFP"],
            channel_colors=["#00FFFF", "#00FF00", "#FF00FF"],
        )
        chs = api.split_channels(imp)
        merged = api.merge_channels(chs, channel_names=["DAPI", "GFP", "RFP"])
        sliced = api.slice_hyperstack(merged, t=0, z=slice(0, 2))
        proj = api.project_hyperstack(sliced, axis="z", method="max")
        out_cyx = api.to_numpy(proj, axes="CYX")
        return chs, out_cyx

    (chs, out_cyx), wall_ms, peak_bytes = _measure(workload)

    if len(chs) != 3 or out_cyx.shape != (3, 16, 16):
        raise AssertionError(
            f"hyperstack_ops check failed: n_ch={len(chs)}, out_shape={out_cyx.shape}"
        )

    mpix_s = (arr.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="hyperstack_ops",
        operation="from_numpy(2x3x2x16x16 TCZYX) + split/merge/slice/project/to_numpy",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"3 channels split->merged->sliced->maxZ {out_cyx.shape}",
    )


def _bench_ome_zarr_display_roundtrip() -> ApiBenchRow:
    """Measure OME-Zarr v0.5 (`zarr_format=3`) omero display write/inspect/open round-trip."""
    from pyfiji import api

    arr = np.arange(1 * 2 * 2 * 16 * 16, dtype=np.uint16).reshape(1, 2, 2, 16, 16)
    imp = api.from_numpy(arr, title="zarr_disp_b3", axes="TZCYX")
    api.set_channel_display(imp, 0, color="#00FFFF", display_range=(10.0, 1000.0), name="Cyan")
    api.set_channel_display(imp, 1, color="#FF00FF", display_range=(20.0, 2000.0), name="Magenta")

    with tempfile.TemporaryDirectory(prefix="pyfiji_apibench_zarr3_") as td:
        def workload():
            api.save_ome_zarr(imp, store, pyramid_levels=2, zarr_format=3)
            return api.inspect_metadata(store), api.open_image(store, level=0), api.open_image(store, level=1)

        store = pathlib.Path(td) / "disp_b3.ome.zarr"
        t0 = time.perf_counter()
        meta, reopened_l0, reopened_l1 = workload()
        wall_ms = (time.perf_counter() - t0) * 1000.0
        store = pathlib.Path(td) / "memory.ome.zarr"
        with _trace_peak() as peak:
            workload()

    names = ["Cyan", "Magenta"]
    colors = ["#00FFFF", "#FF00FF"]
    ranges = [[10.0, 1000.0], [20.0, 2000.0]]
    if (
        meta.get("zarr_format") != 3
        or meta.get("pyramid_levels") != 2
        or meta.get("channels") != names
        or meta.get("channel_colors") != colors
        or meta.get("channel_ranges") != ranges
    ):
        raise AssertionError(f"OME-Zarr metadata mismatch: {meta}")

    expected_l1 = np.rint(arr.reshape(1, 2, 2, 8, 2, 8, 2).mean(axis=(-3, -1))).astype(arr.dtype)
    for level, reopened, expected in ((0, reopened_l0, arr), (1, reopened_l1, expected_l1)):
        pixels = api.to_numpy(reopened, axes="TZCYX")
        if pixels.dtype != expected.dtype or not np.array_equal(pixels, expected):
            raise AssertionError(f"OME-Zarr level {level} pixel mismatch")
        lut_colors = ["#" + bytes(lut.palette[-1]).hex().upper() for lut in reopened.luts]
        if lut_colors != colors or [[lut.min, lut.max] for lut in reopened.luts] != ranges:
            raise AssertionError(f"OME-Zarr level {level} display LUT mismatch")

    mpix_s = (arr.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="ome_zarr_display_roundtrip",
        operation="set_channel_display + save_ome_zarr(v0.5, L=2) + inspect + open(0,1)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak[0] / 1024.0,
        detail=f"zarr_format=3, levels={meta['pyramid_levels']}, l1={reopened_l1.height}x{reopened_l1.width}",
    )


def _bench_roi_multichannel_quant() -> ApiBenchRow:
    """Measure calibrated `measure_rois` across 3 channels and 4 ROIs."""
    from pyfiji import api

    h, w = 32, 32
    arr = np.arange(3 * h * w, dtype=np.uint16).reshape(3, h, w)
    imp = api.from_numpy(
        arr,
        title="roi_quant_b3",
        axes="CYX",
        calibration={"pixel_width": 0.5, "pixel_height": 0.5, "unit": "um"},
        channel_names=["DAPI", "GFP", "Cy5"],
    )
    labels = np.zeros((h, w), dtype=np.int32)
    labels[4:12, 4:12] = 1
    labels[4:12, 18:26] = 2
    labels[18:26, 4:12] = 3
    labels[18:26, 18:26] = 4
    rois = api.labels_to_rois(labels)

    def workload():
        rows = api.measure_rois(imp, rois)
        return rows

    rows, wall_ms, peak_bytes = _measure(workload)

    if len(rows) != 4 or "DAPI_mean" not in rows[0]:
        raise AssertionError(f"roi_multichannel_quant check failed: rows={rows[:1]}")

    rois_s = len(rows) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="roi_multichannel_quant",
        operation="api.measure_rois(3x32x32 CYX, 4 calibrated ROIs)",
        wall_ms=wall_ms,
        throughput=f"{rois_s:.1f} ROIs/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"{len(rows)} ROIs x 3 channels, unit={rows[0]['unit']}",
    )


def _bench_line_profile_montage() -> ApiBenchRow:
    """Measure `line_profile` + `render_composite_rgb` + `build_channel_montage`."""
    from pyfiji import api

    h, w = 32, 32
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    c0 = 200.0 * np.exp(-((yy - 12.0) ** 2 + (xx - 12.0) ** 2) / (2.0 * 4.0**2))
    c1 = 180.0 * np.exp(-((yy - 20.0) ** 2 + (xx - 20.0) ** 2) / (2.0 * 4.0**2))
    c2 = 160.0 * np.exp(-((yy - 16.0) ** 2 + (xx - 16.0) ** 2) / (2.0 * 3.0**2))
    stack = np.stack([c0, c1, c2]).astype(np.float32)
    imp = api.from_numpy(
        stack,
        title="montage_b3",
        axes="CYX",
        calibration={"pixel_width": 0.25, "pixel_height": 0.25, "unit": "um"},
        channel_names=["C1", "C2", "C3"],
        channel_colors=["#00FFFF", "#00FF00", "#FF00FF"],
    )

    def workload():
        prof = api.line_profile(imp, [(4.0, 4.0), (28.0, 28.0)], line_width=3)
        comp = api.render_composite_rgb(imp)
        montage = api.build_channel_montage(
            imp, include_merge=True, layout="row", gap_px=4, scale_bar_length=2.0
        )
        return prof, comp, montage

    (prof, comp, montage), wall_ms, peak_bytes = _measure(workload)

    if prof["values"].shape[0] != 3 or comp.shape != (h, w, 3) or montage.shape[0] != h:
        raise AssertionError(
            f"line_profile_montage check failed: prof={prof['values'].shape}, montage={montage.shape}"
        )

    mpix_s = (stack.size / 1e6) / max(wall_ms / 1000.0, 1e-6)
    return ApiBenchRow(
        name="line_profile_montage",
        operation="line_profile + render_composite_rgb + build_channel_montage (3x32x32)",
        wall_ms=wall_ms,
        throughput=f"{mpix_s:.2f} MPix/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"profile_pts={prof['distance'].size}, montage={montage.shape}",
    )


def _pyside6_modules() -> set[str]:
    """Return currently loaded `PySide6` module names."""
    return {mod for mod in sys.modules if mod == "PySide6" or mod.startswith("PySide6.")}


def _assert_display_free(qt_before: set[str]) -> bool:
    """Verify no `PySide6` modules were imported during benchmark execution."""
    qt_after = _pyside6_modules()
    newly_imported = qt_after - qt_before
    if newly_imported:
        raise AssertionError(
            f"PySide6 was imported during display-free api_bench.py: {sorted(newly_imported)}"
        )
    if not qt_before and qt_after:
        raise AssertionError("PySide6 was imported during display-free api_bench.py!")
    return not newly_imported


def _run_core_rows() -> list[ApiBenchRow]:
    return [
        _bench_to_numpy_zero_copy(),
        _bench_virtual_stack_memory(),
        _bench_labels_rois_roundtrip(),
        _bench_save_ome_tiff(),
        _bench_run_batch_folder(),
    ]


def _run_bioimaging_rows() -> list[ApiBenchRow]:
    return [
        _bench_colocalize(),
        _bench_track_spots(),
        _bench_deconvolve_rl(),
        _bench_segment_nuclei(),
        _bench_stitch_grid(),
        _bench_morphology3d(),
        _bench_pipeline(),
        _bench_optical_flow(),
        _bench_smlm_localize(),
        _bench_kymograph_orientation(),
        _bench_volumes_3d(),
        _bench_denoise_edof(),
        _bench_timeseries(),
        _bench_pathology(),
        _bench_morphometry(),
        _bench_classify(),
        _bench_fourier(),
    ]


def _run_layerb2_rows() -> list[ApiBenchRow]:
    return [
        _bench_filaments(),
        _bench_registration(),
        _bench_spectral(),
        _bench_profiling(),
    ]


def _run_layerb3_rows() -> list[ApiBenchRow]:
    return [
        _bench_hyperstack_ops(),
        _bench_ome_zarr_display_roundtrip(),
        _bench_roi_multichannel_quant(),
        _bench_line_profile_montage(),
    ]


def run_core_benchmarks() -> dict[str, Any]:
    """Execute the 5 core Python API & I/O benchmarks and confirm PySide6 was never imported."""
    return run_all_benchmarks(suite="core")


def run_bioimaging_benchmarks() -> dict[str, Any]:
    """Execute the 17 Layer-B bioimaging benchmarks and confirm PySide6 was never imported."""
    return run_all_benchmarks(suite="bioimaging")


def run_all_benchmarks(*, suite: str = "default", include_scaling: bool = False) -> dict[str, Any]:
    """Execute PyFiji display-free benchmarks for the requested suite and verify zero PySide6 imports.

    ``include_scaling`` (opt-in) adds a separate ``"scaling_benchmarks"`` key; the 22-row
    ``benchmarks`` contract is untouched.
    """
    payload = _run_all_benchmarks(suite=suite)
    qt_before = _pyside6_modules()
    payload["backend_info"] = _backend_info()
    if include_scaling:
        payload["scaling_benchmarks"] = _bench_virtual_stack_scaling()
    _assert_display_free(qt_before)
    return payload


def _bench_scale_2d(size: int) -> ApiBenchRow:
    """Benchmark 2D `(size, size)` Layer-A kernels (blur, rolling ball, median, EDM, particles)."""
    from pyfiji import api
    from pyfiji.ij1.background_subtracter import rolling_ball_background
    from pyfiji.ij1.edm import EDM
    from pyfiji.ij1.gaussian_blur import GaussianBlur
    from pyfiji.ij1.particle_analyzer import ParticleAnalyzer
    from pyfiji.ij1.rank_filters import RankFilters
    from pyfiji.ij1.results_table import ResultsTable

    rng = np.random.default_rng(100 + size)
    yy, xx = np.mgrid[0:size, 0:size]
    base_f32 = (20.0 + 180.0 * (((yy // 32 + xx // 32) % 2) == 0)).astype(np.float32)
    base_f32 += rng.normal(0.0, 5.0, size=(size, size)).astype(np.float32)
    base_f32 = np.clip(base_f32, 0.0, 255.0).astype(np.float32)

    step = 64 if size <= 1024 else 128
    bin_u8 = np.where(
        (yy % step > step // 4)
        & (yy % step < (3 * step) // 4)
        & (xx % step > step // 4)
        & (xx % step < (3 * step) // 4),
        255,
        0,
    ).astype(np.uint8)
    imp_f32 = api.from_numpy(base_f32.copy(), title=f"scale_{size}_f32")
    imp_u8 = api.from_numpy(bin_u8.copy(), title=f"scale_{size}_u8")

    rf_radius = 2 if size <= 1024 else 1

    def workload():
        # Retain just one tile per result so earlier planes can be released
        # before the next kernel's peak allocation.
        blurred = GaussianBlur().blur_gaussian(
            imp_f32.duplicate().processor(), 1.5
        ).pixels[:step, :step].copy()
        corrected = rolling_ball_background(
            imp_f32.duplicate().processor(), radius=25.0, create_background=False,
            light_background=False, use_paraboloid=False, do_presmooth=True, correct_corners_flag=True,
        ).pixels[:step, :step].copy()
        rf = RankFilters()
        rf.setup("median", imp_u8)
        rf.radius = float(rf_radius)
        median = rf.run(imp_u8.duplicate().processor()).pixels[:step, :step].copy()
        distances = EDM().to_edm(imp_u8.duplicate().processor()).pixels[:step, :step].copy()
        rt = ResultsTable()
        analyzed = ParticleAnalyzer(rt=rt, min_size=16.0).analyze(imp_u8.duplicate())
        return blurred, corrected, median, distances, analyzed, rt

    (blurred, corrected, median, distances, analyzed, rt), wall_ms, peak_bytes = _measure(workload)
    for name, tile in (("blur", blurred), ("rolling ball", corrected)):
        if not np.isfinite(tile).all() or np.array_equal(tile, base_f32[:step, :step]):
            raise AssertionError(f"{name} produced invalid or unchanged pixels")
    # Both median footprints remove exactly the four corners of each square.
    expected = bin_u8[:step, :step].copy()
    corners = [step // 4 + 1, 3 * step // 4 - 1]
    expected[np.ix_(corners, corners)] = 0
    if not np.array_equal(median, expected):
        raise AssertionError("RankFilters median pixel mismatch")
    if distances[step // 2, step // 2] != step // 4 or distances[0, 0] != 0:
        raise AssertionError("EDM square distance mismatch")
    if not analyzed or not rt.size():
        raise AssertionError("particle analysis returned no measurements")

    mpix = (size * size) / 1e6
    mp_per_s = mpix / max(wall_ms / 1000.0, 1e-9)
    return ApiBenchRow(
        name=f"scale_2d_{size}x{size}",
        operation="2D Layer-A kernels (blur/rolling-ball/median/EDM/particles)",
        wall_ms=wall_ms,
        throughput=f"{mp_per_s:.2f} MP/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"{size}x{size} px, particles={rt.size()}",
    )


def _bench_scale_3d_volume() -> ApiBenchRow:
    """Benchmark 3D `64x512x512` gaussian_filter_3d, label_objects_3d, and distance_transform_3d."""
    from pyfiji import api
    from pyfiji.ext.morphology3d import gaussian_filter_3d

    shape = (64, 512, 512)
    rng = np.random.default_rng(303)
    vol_f32 = rng.uniform(0.0, 10.0, size=shape).astype(np.float32)
    mask_u8 = np.zeros(shape, dtype=np.uint8)
    for zc in (16, 32, 48):
        for yc in (128, 256, 384):
            for xc in (128, 256, 384):
                mask_u8[zc - 4 : zc + 5, yc - 8 : yc + 9, xc - 8 : xc + 9] = 255
    vol_f32 += mask_u8.astype(np.float32) * 0.5

    def workload():
        filtered = gaussian_filter_3d(vol_f32, sigma=(1.0, 1.5, 1.5))
        _labels, n_obj = api.label_objects_3d(mask_u8, connectivity=6)
        edt = api.distance_transform_3d(mask_u8, spacing=(2.0, 1.0, 1.0))
        return filtered, n_obj, edt

    (filtered, n_obj, edt), wall_ms, peak_bytes = _measure(workload)

    mvox = (shape[0] * shape[1] * shape[2]) / 1e6
    mvox_s = mvox / max(wall_ms / 1000.0, 1e-9)
    return ApiBenchRow(
        name="scale_3d_64x512x512",
        operation="3D blur + CCL + anisotropic EDT",
        wall_ms=wall_ms,
        throughput=f"{mvox_s:.2f} MVox/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"64x512x512, objects={n_obj}, edt_max={float(edt.max()):.1f}, filtered_shape={tuple(filtered.shape)}",
    )


def _bench_scale_virtual_streaming() -> ApiBenchRow:
    """Benchmark TiffVirtualStack + ZarrVirtualStack lazy access and streaming OME-TIFF export."""
    from pyfiji import api
    from pyfiji.ext.virtual_stack import ZarrVirtualStack, open_virtual_tiff

    vol = np.arange(32 * 512 * 512, dtype=np.uint16).reshape(32, 512, 512)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        tiff_in = tmp_path / "stack_32x512.tif"
        zarr_in = tmp_path / "stack_32x512.ome.zarr"
        ome_out = tmp_path / "streamed_out.ome.tiff"

        tifffile.imwrite(tiff_in, vol)
        api.save_ome_zarr(api.from_numpy(vol, title="zsrc"), zarr_in)

        def workload():
            imp_v_tiff = open_virtual_tiff(tiff_in)
            try:
                imp_v_tiff.set_slice(16)
                imp_v_tiff.processor()
                zv = ZarrVirtualStack(zarr_in, level=0)
                try:
                    zv.get_pixels(16)
                    api.save_ome_tiff(imp_v_tiff, ome_out)
                finally:
                    zv.close()
            finally:
                imp_v_tiff.planes.close()

        t0 = time.perf_counter()
        workload()
        wall_ms = (time.perf_counter() - t0) * 1000.0
        ome_out = tmp_path / "memory.ome.tiff"
        with _trace_peak() as peak:
            workload()
        peak_bytes = peak[0]

        nbytes_mb = vol.nbytes / (1024.0 * 1024.0)
        mb_s = nbytes_mb / max(wall_ms / 1000.0, 1e-9)
        return ApiBenchRow(
            name="scale_virtual_streaming",
            operation="TiffVirtualStack + ZarrVirtualStack + streaming save_ome_tiff",
            wall_ms=wall_ms,
            throughput=f"{mb_s:.2f} MB/s",
            peak_kb=peak_bytes / 1024.0,
            detail=f"32x512x512 uint16 ({nbytes_mb:.1f} MB), out={ome_out.name}",
        )


def _bench_scale_parallel_batch() -> ApiBenchRow:
    """Benchmark parallel `run_batch_folder(..., workers=2)` across 6 synthetic TIFF files."""
    from pyfiji.ext.batch import run_batch_folder

    n_files = 6
    tile = np.arange(512 * 512, dtype=np.uint16).reshape(512, 512)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        in_dir = tmp_path / "in"
        out_dir = tmp_path / "out"
        in_dir.mkdir(parents=True, exist_ok=True)
        for i in range(n_files):
            tifffile.imwrite(in_dir / f"img_{i:02d}.tif", tile)

        def workload():
            return run_batch_folder(
                in_dir,
                eval_code='run("Gaussian Blur...", "sigma=1");',
                out_dir=out_dir,
                output_format="tiff",
                workers=2,
                quiet=True,
            )

        t0 = time.perf_counter()
        summary = workload()
        wall_ms = (time.perf_counter() - t0) * 1000.0
        out_dir = tmp_path / "memory"
        with _trace_peak() as peak:
            mem_summary = workload()
        peak_bytes = peak[0]

        from pyfiji.ij1.gaussian_blur import GaussianBlur
        from pyfiji.ij1.image_plus import GRAY16
        from pyfiji.ij1.image_processor import Plane

        expected = Plane(tile.copy(), GRAY16)
        GaussianBlur().blur_gaussian(expected, 1.0)
        for batch in (summary, mem_summary):
            if batch["succeeded"] != n_files or batch["failed"] != 0:
                raise AssertionError(f"parallel batch failed: {batch}")
            output = tifffile.imread(batch["files"][0]["output_path"])
            if output.dtype != tile.dtype or not np.array_equal(output, expected.pixels):
                raise AssertionError("parallel batch output pixels differ from the direct Gaussian blur")

        files_s = n_files / max(wall_ms / 1000.0, 1e-9)
        return ApiBenchRow(
            name="scale_parallel_batch_w2",
            operation="run_batch_folder(..., workers=2) across 6x 512x512 TIFFs",
            wall_ms=wall_ms,
            throughput=f"{files_s:.2f} files/s",
            peak_kb=peak_bytes / 1024.0,
            detail=f"processed={summary['succeeded']}/{n_files}, workers=2, parent allocation peak",
        )


def _bench_scale_2d_rank_mean() -> ApiBenchRow:
    """Benchmark `RankFilters` `MEAN` (`radius=2.0`) on a `2048x2048` `uint8` image."""
    from pyfiji import api
    from pyfiji.ij1.rank_filters import RankFilters

    size = 2048
    rng = np.random.default_rng(2048)
    u8 = rng.integers(0, 256, size=(size, size), dtype=np.uint8)
    imp = api.from_numpy(u8, title="scale_mean_2048")
    rf = RankFilters()
    rf.setup("mean", imp)
    rf.radius = 2.0

    def workload():
        out_plane = rf.run(imp.duplicate().processor())
        return out_plane

    out_plane, wall_ms, peak_bytes = _measure(workload)
    pixels = out_plane.pixels
    if pixels.shape != u8.shape or pixels.dtype != u8.dtype or np.array_equal(pixels, u8):
        raise AssertionError("RankFilters mean produced invalid or unchanged pixels")
    # Radius 2 uses 21 pixels (a 5x5 window without its corners).
    window = u8[:5, :5].astype(np.int32)
    total = window.sum() - window[::4, ::4].sum()
    if pixels[2, 2] != (total + 10) // 21:
        raise AssertionError("RankFilters mean pixel mismatch")

    mpix = (size * size) / 1e6
    mp_per_s = mpix / max(wall_ms / 1000.0, 1e-9)
    return ApiBenchRow(
        name="scale_2d_rank_mean_2048x2048",
        operation="RankFilters MEAN (radius=2.0, 2048x2048 uint8)",
        wall_ms=wall_ms,
        throughput=f"{mp_per_s:.2f} MP/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"2048x2048 uint8, out_shape={tuple(out_plane.pixels.shape)}",
    )


def _bench_scale_3d_watershed() -> ApiBenchRow:
    """Benchmark `watershed_3d` on sparse `64x512x512` and dense `32x128x128` volumes."""
    from pyfiji import api

    shape_sp = (64, 512, 512)
    mask_sp = np.zeros(shape_sp, dtype=bool)
    for zc in (16, 32, 48):
        for yc in (128, 256, 384):
            for xc in (128, 256, 384):
                mask_sp[zc - 4 : zc + 5, yc - 8 : yc + 9, xc - 8 : xc + 9] = True

    zz, yy, xx = np.ogrid[:32, :128, :128]
    mask_dn = (
        ((zz - 16) ** 2 + (yy - 64) ** 2 + (xx - 52) ** 2 <= 24**2)
        | ((zz - 16) ** 2 + (yy - 64) ** 2 + (xx - 76) ** 2 <= 24**2)
    )

    def workload():
        _, n_sp = api.watershed_3d(mask_sp, min_distance=2.0, connectivity=6)
        _, n_dn = api.watershed_3d(mask_dn, min_distance=3.0, connectivity=6)
        return n_sp, n_dn

    def _check_watershed(counts: tuple[int, int]) -> None:
        if counts != (27, 2):
            raise AssertionError(
                f"watershed_3d object count mismatch: expected (27, 2), got {counts}"
            )

    (n_sp, n_dn), wall_ms, peak_bytes = _measure(workload, validate=_check_watershed)

    total_vox = (mask_sp.size + mask_dn.size) / 1e6
    mvox_s = total_vox / max(wall_ms / 1000.0, 1e-9)
    return ApiBenchRow(
        name="scale_3d_watershed",
        operation="watershed_3d (sparse 64x512x512 + dense 32x128x128)",
        wall_ms=wall_ms,
        throughput=f"{mvox_s:.2f} MVox/s",
        peak_kb=peak_bytes / 1024.0,
        detail=f"sparse_obj={n_sp}, dense_obj={n_dn}",
    )


def _bench_hotspots() -> list[ApiBenchRow]:
    """Realistic-scale hotspot benchmarks covering display, Layer-B cliffs, Layer-A, and macros."""
    from pyfiji import api
    from pyfiji.ext import smlm, spectral, timeseries, tracking, volumes
    from pyfiji.ij1 import (
        composite_image,
        image_math,
        image_plus,
        image_processor,
        interpreter,
        rank_filters,
        slicer,
    )

    rng = np.random.default_rng(7)
    rows: list[ApiBenchRow] = []

    # 1. 3-ch 1024x1024 uint16 CompositeImage SUM render
    stack3 = rng.integers(0, 65536, size=(3, 1024, 1024), dtype=np.uint16)
    imp3 = image_plus.ImagePlus.from_array("comp3", stack3)
    imp3.set_dimensions(3, 1, 1)
    composite_image.set_mode(imp3, composite_image.COMPOSITE)
    colors = ((255, 0, 0), (255, 255, 0), (0, 0, 255))
    for channel, color in enumerate(colors):
        api.set_channel_display(imp3, channel, color=color, display_range=(0.0, 65535.0))
    stack3[:, 0, 0] = (65535, 65535, 0)
    stack3[:, 0, 1] = (16384, 32768, 65535)

    rgb, ms, peak = _measure(lambda: composite_image.update_image(imp3), warmup=True)
    if rgb.shape != stack3.shape[1:] or tuple(rgb[0, :2]) != (0xFFFFFF00, 0xFFC080FF):
        raise AssertionError("composite SUM pixel mismatch")
    rows.append(ApiBenchRow(
        "hotspot_composite_3ch_1024", "composite_image.update_image (3x1024^2 u16 SUM)",
        ms, f"{1000.0 / max(ms, 1e-6):.1f} FPS", peak / 1024.0, "3-ch 16-bit",
    ))

    # 2. 32x512x512 uint16 3D volume projection at 30 deg
    vol = rng.integers(0, 4096, size=(32, 512, 512), dtype=np.uint16)
    vol[:, 0, :] = 123
    vol[:, -1, :] = 234
    proj, ms, peak = _measure(
        lambda: volumes.project_volume_3d(vol, angle_deg=30.0, axis="y", mode="max"), warmup=True,
    )
    # Rotation about Y preserves a uniform Y plane along any ray through the volume.
    if proj.shape != (512, 459) or tuple(proj[[0, -1], 229]) != (123, 234):
        raise AssertionError("volume projection geometry or pixel mismatch")
    rows.append(ApiBenchRow(
        "hotspot_project_volume_3d", "volumes.project_volume_3d (32x512^2 u16, 30 deg)",
        ms, f"{vol.size / max(ms, 1e-6) / 1000:.2f} MVox/s", peak / 1024.0, f"out={proj.shape}",
    ))

    # 3. 3x512x512 spectral NNLS unmixing
    spec_img = rng.random((3, 512, 512), dtype=np.float64) * 100.0
    ref_mat = np.array([[0.9, 0.2, 0.05], [0.1, 0.85, 0.15], [0.05, 0.1, 0.9]], dtype=np.float64)
    (unmixed, rms), ms, peak = _measure(
        lambda: spectral.unmix_spectral(spec_img, ref_mat, method="nnls"), warmup=True,
    )
    # NNLS requires a nonnegative solution and a zero projected gradient.
    recon_error = ref_mat @ unmixed.reshape(3, -1) - spec_img.reshape(3, -1)
    gradient = ref_mat.T @ recon_error
    coefficients = unmixed.reshape(3, -1)
    projected = coefficients - np.maximum(0.0, coefficients - gradient)
    if (
        unmixed.shape != spec_img.shape
        or not np.all(unmixed >= 0)
        or not np.allclose(projected, 0.0, atol=1e-4)
        or not np.isclose(rms, np.sqrt(np.mean(recon_error**2)))
    ):
        raise AssertionError("spectral NNLS solution mismatch")
    rows.append(ApiBenchRow(
        "hotspot_spectral_nnls_512", "spectral.unmix_spectral (3x512^2 nnls)",
        ms, f"{512 * 512 / max(ms, 1e-6) / 1000:.2f} MP/s", peak / 1024.0, "K=3 NNLS",
    ))

    # 4. SMLM superres rendering (500 emitters, sigma_px=35 -> fixed_sigma=3.5 at pixel_size=0.1)
    xs = rng.uniform(4.0, 47.0, size=500)
    ys = rng.uniform(4.0, 47.0, size=500)
    spots_smlm = [
        smlm.Emitter(frame=0, x=float(x), y=float(y), photons=1000.0, background=0.0,
                     sigma_x=1.2, sigma_y=1.2, uncertainty_xy=3.5, snr=20.0)
        for x, y in zip(xs, ys, strict=True)
    ]
    rendered, ms, peak = _measure(
        lambda: smlm.render_superres(
            spots_smlm, shape=(512, 512), pixel_size=0.1, mode="gaussian", fixed_sigma=3.5,
        ),
        warmup=True,
    )
    # Evaluate the normalized separable kernels at one interior pixel.
    center_x, center_y = xs / 0.1, ys / 0.1
    offsets = np.arange(-140, 142)
    def gaussian_sample(centers):
        samples = np.floor(centers)[:, None] + offsets
        weights = np.exp(-0.5 * ((samples - centers[:, None]) / 35)**2)
        return np.exp(-0.5 * ((256 - centers) / 35)**2) / weights.sum(axis=1)

    # Only emitters whose truncated kernels include this pixel contribute.
    within_support = (
        (np.floor(center_x) - 140 <= 256) & (np.ceil(center_x) + 140 >= 256)
        & (np.floor(center_y) - 140 <= 256) & (np.ceil(center_y) + 140 >= 256)
    )
    expected = np.sum(gaussian_sample(center_x)[within_support] * gaussian_sample(center_y)[within_support])
    if rendered.shape != (512, 512) or not np.isclose(rendered[256, 256], expected, rtol=1e-6):
        raise AssertionError("SMLM rendered pixel mismatch")
    rows.append(ApiBenchRow(
        "hotspot_smlm_render", "smlm.render_superres (500 emitters, sigma_px=35)",
        ms, f"{500_000 / max(ms, 1e-6):.0f} emitters/s", peak / 1024.0, "512x512 gaussian",
    ))

    # 5. Sparse LAP tracking with gap closing (400 spots/frame x 10 frames)
    base_xy = rng.uniform(10, 500, size=(400, 2))
    trk_spots = []
    sid = 0
    for f in range(10):
        pos = base_xy + f * np.array([1.2, -0.7]) + rng.normal(0.0, 0.3, size=(400, 2))
        for i in range(400):
            if f == 4 and i % 10 == 0:
                continue
            trk_spots.append(tracking.Spot(id=sid, frame=f, y=float(pos[i, 1]), x=float(pos[i, 0]), intensity=100.0))
            sid += 1
    tracks, ms, peak = _measure(
        lambda: tracking.link_tracks(trk_spots, max_distance=10.0, max_gap_frames=2, max_gap_distance=18.0),
        warmup=True,
    )
    ids = sorted(spot.id for track in tracks for spot in track.spots)
    if ids != list(range(len(trk_spots))) or not any(
        a.frame == 3 and b.frame == 5
        for track in tracks for a, b in zip(track.spots, track.spots[1:], strict=False)
    ):
        raise AssertionError("tracking lost detections or failed to close gaps")
    rows.append(ApiBenchRow(
        "hotspot_link_tracks_400x10", "tracking.link_tracks (400/f x 10f, gap=2)",
        ms, f"{1000 * len(trk_spots) / max(ms, 1e-6):.0f} spots/s", peak / 1024.0, f"tracks={len(tracks)}",
    ))

    # 6. Calcium AR(1) OASIS deconvolution (50 traces x 500 frames)
    traces = np.maximum(0.0, rng.normal(0.0, 0.1, size=(50, 500)))
    for tr_i in range(50):
        traces[tr_i, 50::80] += 3.0
        for t in range(1, 500):
            traces[tr_i, t] += 0.9 * traces[tr_i, t - 1]
    (calcium, spikes), ms, peak = _measure(
        lambda: timeseries.deconvolve_calcium_ar1(traces, gamma=0.9, lam=0.2), warmup=True,
    )
    if (
        calcium.shape != traces.shape
        or spikes.shape != traces.shape
        or not np.all(spikes >= 0.0)
        or not np.allclose(calcium[:, 1:] - 0.9 * calcium[:, :-1], spikes[:, 1:])
        or not np.all(spikes[:, 50::80] > 2.5)
    ):
        raise AssertionError("OASIS reconstruction or spike mismatch")
    rows.append(ApiBenchRow(
        "hotspot_oasis_ar1_50x500", "timeseries.deconvolve_calcium_ar1 (50x500)",
        ms, f"{50_000 / max(ms, 1e-6):.0f} traces/s", peak / 1024.0, "OASIS active-set",
    ))

    # 7. Layer-A orthogonal Slicer reslice (32x512^2 u16)
    imp_vol = image_plus.ImagePlus.from_array("vol32", vol)
    resliced, ms, peak = _measure(lambda: slicer.Slicer().reslice(imp_vol), warmup=True)
    if not np.array_equal(api.to_numpy(resliced, copy=False), vol.transpose(1, 0, 2)):
        raise AssertionError("orthogonal reslice pixel mismatch")
    rows.append(ApiBenchRow(
        "hotspot_slicer_reslice_32x512", "Slicer.reslice (32x512^2 u16)",
        ms, f"{vol.size / max(ms, 1e-6) / 1000:.1f} MVox/s", peak / 1024.0, f"slices={resliced.n_slices}",
    ))

    # 8. Layer-A RankFilters Despeckle / 3x3 median (1024^2 u8)
    u8_1k = rng.integers(0, 256, size=(1024, 1024), dtype=np.uint8)
    p_u8 = image_processor.Plane(u8_1k, image_plus.GRAY8)
    ranked, ms, peak = _measure(lambda: rank_filters.rank(p_u8, 1.0, rank_filters.MEDIAN), warmup=True)
    neighborhoods = np.lib.stride_tricks.sliding_window_view(np.pad(u8_1k, 1, mode="edge"), (3, 3))
    if not np.array_equal(ranked.pixels, np.median(neighborhoods, axis=(-2, -1))):
        raise AssertionError("Despeckle pixel mismatch")
    # rank() supplies contiguous uint8 pixels and a nonempty full-plane ROI.
    use_accel = (
        rank_filters._fijera_accel is not None
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and rank_filters._add_side_sums is rank_filters._ORIG_ADD_SIDE_SUMS
    )
    rows.append(ApiBenchRow(
        "hotspot_rank_despeckle_1024", "RankFilters MEDIAN r=1 / Despeckle (1024^2 u8)",
        ms, f"{u8_1k.size / max(ms, 1e-6) / 1000:.1f} MP/s", peak / 1024.0,
        "backend=fijera_accel" if use_accel else "backend=pure_python",
    ))

    # 9. Layer-A ImageMath.apply_macro branching expression (512^2 u8)
    p_u8_512 = image_processor.Plane(u8_1k[:512, :512], image_plus.GRAY8)
    thresholded, ms, peak = _measure(
        lambda: image_math.ImageMath.apply_macro(p_u8_512, "if (v > 100) v = 255; else v = 0;", False),
        warmup=True,
    )
    if not np.array_equal(thresholded.pixels, np.where(u8_1k[:512, :512] > 100, 255, 0)):
        raise AssertionError("ImageMath threshold pixel mismatch")
    rows.append(ApiBenchRow(
        "hotspot_image_math_if_512", "ImageMath.apply_macro if/else (512^2 u8)",
        ms, f"{512 * 512 / max(ms, 1e-6) / 1000:.1f} MP/s", peak / 1024.0, "vectorized AST/tokens",
    ))

    # 10. Macro engine tight 100k loop
    def run_macro():
        interp = interpreter.Interpreter()
        interp.run("s=0; for (i=0; i<100000; i++) s = s + i;")
        return interp

    interp, ms, peak = _measure(run_macro, warmup=True)
    total = int(interp.get_variable("s"))
    if total != 4999950000:
        raise AssertionError(f"macro sum mismatch: {total}")
    rows.append(ApiBenchRow(
        "hotspot_macro_for_100k", "Interpreter.run tight for(100k)",
        ms, f"{100_000_000 / max(ms, 1e-6):.0f} iter/s", peak / 1024.0, f"s={total}",
    ))

    return rows


def _pixel_digest(pixels: np.ndarray) -> str:
    return hashlib.sha256(pixels.astype("<u2", copy=False).tobytes(order="C")).hexdigest()


def _bench_perf_tiff() -> ApiBenchRow:
    from pyfiji import api
    from pyfiji.ij1 import opener

    rng = np.random.default_rng(413)
    stack = rng.integers(0, 65536, size=(32, 512, 512), dtype=np.uint16)
    expected_plane = _pixel_digest(stack[15])
    expected_stack = _pixel_digest(stack)

    with tempfile.TemporaryDirectory(prefix="pyfiji_perftiff_") as td:
        path = pathlib.Path(td) / "stack.tif"
        tifffile.imwrite(path, stack, photometric="minisblack")
        plane, plane_ms, plane_peak = _measure(lambda: opener.open_image(path, n=16))
        eager, eager_ms, eager_peak = _measure(lambda: api.open_image(path, virtual=False))

    plane_pixels = api.to_numpy(plane, copy=False)
    eager_pixels = api.to_numpy(eager, copy=False)
    for pixels, shape, digest in (
        (plane_pixels, stack.shape[1:], expected_plane),
        (eager_pixels, stack.shape, expected_stack),
    ):
        if pixels.shape != shape or pixels.dtype != np.uint16 or _pixel_digest(pixels) != digest:
            raise AssertionError(f"TIFF pixel digest mismatch for expected shape {shape}")

    return TiffPerfBenchRow(
        name="perf_tiff_single_plane_and_eager",
        operation="TIFF open_image (32x512x512 u16, slice 16 and eager)",
        wall_ms=plane_ms + eager_ms,
        throughput=f"slice {plane_ms:.3f} ms, eager {eager_ms:.3f} ms",
        peak_kb=max(plane_peak, eager_peak) / 1024.0,
        detail=f"slice {plane_peak / 1024.0:.1f} KB, eager {eager_peak / 1024.0:.1f} KB; pixels verified",
        measurements={
            "single_plane": {"wall_ms": plane_ms, "peak_kb": plane_peak / 1024.0, "sha256": expected_plane},
            "eager": {"wall_ms": eager_ms, "peak_kb": eager_peak / 1024.0, "sha256": expected_stack},
        },
    )


# Brute-force nearest exterior lattice points, independently recomputed in
# test_edt_sphere_digest for the 32x256x256 radius-12 sphere.
_EDT_SPHERE_SHA256 = "b2aa04db077df11325bdcd25d59ef3c164ee738136d1a26e2d78d3e79278c9fb"


def _bench_perf_edt() -> ApiBenchRow:
    from unittest.mock import patch

    from pyfiji import api
    from pyfiji.ext import analysis3d

    center = (16, 128, 128)
    z, y, x = np.ogrid[:32, :256, :256]
    mask = (z - center[0])**2 + (y - center[1])**2 + (x - center[2])**2 <= 12**2

    # The optional SciPy loader honors an explicit module block, including warm imports.
    previous = sys.modules.get("scipy.ndimage")
    had_module = "scipy.ndimage" in sys.modules
    sys.modules["scipy.ndimage"] = None
    def _check_edt(arr: np.ndarray) -> None:
        dig = hashlib.sha256(arr.astype("<f4", copy=False).tobytes()).hexdigest()
        if arr.shape != mask.shape or arr.dtype != np.float32 or dig != _EDT_SPHERE_SHA256:
            raise AssertionError(f"NumPy EDT distance digest mismatch: {dig}")

    try:
        edt, wall_ms, peak = _measure(lambda: api.distance_transform_3d(mask), validate=_check_edt)
        digest = hashlib.sha256(edt.astype("<f4", copy=False).tobytes()).hexdigest()

        # The sphere crops to 27 rows and misses the long-line search. Full-width
        # stripes have 64 background rows and an exact distance pattern along Y.
        rows = np.arange(256) % 4
        stripes = np.broadcast_to((rows != 2)[None, :, None], (16, 256, 256))
        with patch.object(analysis3d, "_monotone_edt", wraps=analysis3d._monotone_edt) as search:
            uncropped = api.distance_transform_3d(stripes)
            if not search.called:
                raise AssertionError("uncropped NumPy EDT skipped the monotone search")
        if (
            uncropped.shape != stripes.shape
            or uncropped.dtype != np.float32
            or not np.all(uncropped == np.abs(rows - 2)[None, :, None])
        ):
            raise AssertionError("uncropped NumPy EDT stripe distance mismatch")
    finally:
        if had_module:
            sys.modules["scipy.ndimage"] = previous
        else:
            del sys.modules["scipy.ndimage"]

    return ApiBenchRow(
        "perf_edt_3d_numpy", "NumPy EDT (32x256x256 boolean sphere)", wall_ms,
        f"{mask.size / max(wall_ms, 1e-6) / 1000:.2f} MVox/s", peak / 1024.0,
        f"center={float(edt[center]):.8f}, sha256={digest}, uncropped stripes verified, SciPy blocked",
    )


def _bench_perf_rolling_ball() -> ApiBenchRow:
    from pyfiji.ij1.background_subtracter import rolling_ball_background
    from pyfiji.ij1.image_plus import GRAY16
    from pyfiji.ij1.image_processor import Plane

    y, x = np.ogrid[:1024, :1024]
    image = (1200 + y // 2 + x // 4 + 900 * (((y % 97 - 48)**2 + (x % 101 - 50)**2) <= 9**2)).astype(
        np.uint16
    )

    def workload():
        plane = Plane(image.copy(), GRAY16)
        return rolling_ball_background(
            plane, radius=50.0, create_background=False, light_background=False,
            use_paraboloid=False, do_presmooth=True, correct_corners_flag=True,
        ).pixels

    pixels, wall_ms, peak = _measure(workload)
    digest = _pixel_digest(pixels)
    expected = "8e97f7fbed5a4a3cef6d54d17395c695c845aa08c3767cf5e45eb25d3042f42b"
    if pixels.shape != image.shape or pixels.dtype != image.dtype or digest != expected:
        raise AssertionError(f"rolling-ball pixel digest mismatch: {digest}")

    return ApiBenchRow(
        "perf_rolling_ball_2d", "Rolling ball (1024x1024 u16, radius 50)", wall_ms,
        f"{image.size / max(wall_ms, 1e-6) / 1000:.2f} MP/s", peak / 1024.0, f"sha256={digest}",
    )


def _bench_perf_spatial() -> ApiBenchRow:
    from pyfiji import api

    points = 2.0 * np.indices((50, 80)).reshape(2, -1).T
    radii = np.array([2.0, 4.0, 6.0, 8.0, 10.0])
    bounds = (-1.0, 99.0, -1.0, 159.0)

    def workload():
        nn = api.nearest_neighbor_distances(points)
        k, l_minus_r = api.ripley_k(points, radii, bounds=bounds)
        return nn, k, l_minus_r

    (nn, k, l_minus_r), wall_ms, peak = _measure(workload)
    # Every interior focal point has the same neighbor count for a given radius.
    oy, ox = np.ogrid[-5:6, -5:6]
    offset_distances_sq = 4 * (oy**2 + ox**2)
    neighbor_counts = np.array([np.count_nonzero(offset_distances_sq <= r*r) - 1 for r in radii])
    expected_k = 16000.0 * neighbor_counts / (len(points) - 1)
    expected_l = np.sqrt(expected_k / np.pi) - radii
    if (
        not np.array_equal(nn, np.full(len(points), 2.0))
        or not np.array_equal(k, expected_k)
        or not np.array_equal(l_minus_r, expected_l)
    ):
        raise AssertionError(f"spatial neighbor or Ripley mismatch: K={k}, L-r={l_minus_r}")

    return ApiBenchRow(
        "perf_spatial_ripley_nn", "Nearest neighbor and Ripley K (4000 points, 5 radii)", wall_ms,
        f"{1000 * len(points) / max(wall_ms, 1e-6):.0f} points/s", peak / 1024.0,
        f"NN=2, K={k.tolist()}",
    )


def _run_perf_target_rows() -> list[ApiBenchRow]:
    return [_bench_perf_tiff(), _bench_perf_edt(), _bench_perf_rolling_ball(), _bench_perf_spatial()]


def _backend_info() -> dict[str, bool]:
    from pyfiji.ext._common import scipy_ndimage
    from pyfiji.ij1 import rank_filters

    return {
        "fijera_accel_active": rank_filters._fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1",
        "macro_jit_active": os.environ.get("FIJERA_NO_MACRO_JIT") != "1",
        "scipy_available": scipy_ndimage() is not None,
    }


def _run_scale_rows() -> list[ApiBenchRow]:
    return [
        _bench_scale_2d(1024),
        _bench_scale_2d(2048),
        _bench_scale_2d_rank_mean(),
        _bench_scale_3d_volume(),
        _bench_scale_3d_watershed(),
        _bench_scale_virtual_streaming(),
        _bench_scale_parallel_batch(),
    ]


def _run_all_benchmarks(*, suite: str) -> dict[str, Any]:
    if suite not in VALID_SUITES:
        raise ValueError(f"Unsupported benchmark suite {suite!r}; expected one of {VALID_SUITES}")

    qt_before = _pyside6_modules()

    if suite == "core":
        core_rows = _run_core_rows()
        display_free = _assert_display_free(qt_before)
        core_dicts = [dataclasses.asdict(r) for r in core_rows]
        return {
            "display_free": display_free,
            "suite": "core",
            "total_wall_ms": sum(r.wall_ms for r in core_rows),
            "benchmarks": core_dicts,
        }

    if suite == "layerb2":
        b2_rows = _run_layerb2_rows()
        display_free = _assert_display_free(qt_before)
        return {
            "display_free": display_free,
            "suite": "layerb2",
            "total_wall_ms": sum(r.wall_ms for r in b2_rows),
            "benchmarks": [dataclasses.asdict(r) for r in b2_rows],
        }

    if suite == "layerb3":
        b3_rows = _run_layerb3_rows()
        display_free = _assert_display_free(qt_before)
        return {
            "display_free": display_free,
            "suite": "layerb3",
            "total_wall_ms": sum(r.wall_ms for r in b3_rows),
            "benchmarks": [dataclasses.asdict(r) for r in b3_rows],
        }

    if suite == "scale":
        scale_rows = _run_scale_rows()
        display_free = _assert_display_free(qt_before)
        return {
            "display_free": display_free,
            "suite": "scale",
            "total_wall_ms": sum(r.wall_ms for r in scale_rows),
            "benchmarks": [dataclasses.asdict(r) for r in scale_rows],
        }

    if suite in ("hotspots", "perf_targets"):
        hot_rows = _bench_hotspots() if suite == "hotspots" else _run_perf_target_rows()
        display_free = _assert_display_free(qt_before)
        return {
            "display_free": display_free,
            "suite": suite,
            "total_wall_ms": sum(r.wall_ms for r in hot_rows),
            "benchmarks": [dataclasses.asdict(r) for r in hot_rows],
        }

    if suite == "bioimaging":
        bio_rows = _run_bioimaging_rows()
        display_free = _assert_display_free(qt_before)
        bio_dicts = [dataclasses.asdict(r) for r in bio_rows]
        bio_wall_ms = sum(r.wall_ms for r in bio_rows)
        return {
            "display_free": display_free,
            "suite": "bioimaging",
            "total_wall_ms": bio_wall_ms,
            "bioimaging_wall_ms": bio_wall_ms,
            "benchmarks": bio_dicts,
            "bioimaging_benchmarks": bio_dicts,
        }

    core_rows = _run_core_rows()
    bio_rows = _run_bioimaging_rows()
    display_free = _assert_display_free(qt_before)

    core_dicts = [dataclasses.asdict(r) for r in core_rows]
    bio_dicts = [dataclasses.asdict(r) for r in bio_rows]
    all_dicts = core_dicts + bio_dicts
    core_wall_ms = sum(r.wall_ms for r in core_rows)
    bio_wall_ms = sum(r.wall_ms for r in bio_rows)
    combined_wall_ms = core_wall_ms + bio_wall_ms

    if suite == "all":
        return {
            "display_free": display_free,
            "suite": "all",
            "total_wall_ms": combined_wall_ms,
            "bioimaging_wall_ms": bio_wall_ms,
            "combined_wall_ms": combined_wall_ms,
            "benchmarks": all_dicts,
            "core_benchmarks": core_dicts,
            "bioimaging_benchmarks": bio_dicts,
            "all_benchmarks": all_dicts,
        }

    return {
        "display_free": display_free,
        "suite": "default",
        "total_wall_ms": core_wall_ms,
        "bioimaging_wall_ms": bio_wall_ms,
        "combined_wall_ms": combined_wall_ms,
        "benchmarks": core_dicts,
        "bioimaging_benchmarks": bio_dicts,
        "all_benchmarks": all_dicts,
    }


def _format_rows_table(rows: list[dict[str, Any]]) -> list[str]:
    lines = [
        "| Benchmark | Operation | Wall (ms) | Throughput / Speedup | Peak RAM (KB) | Notes |",
        "| --- | --- | ---: | --- | ---: | --- |",
    ]
    for row in rows:
        lines.append(
            f"| `{row['name']}` | {row['operation']} | {row['wall_ms']:.2f} | "
            f"{row['throughput']} | {row['peak_kb']:.1f} | {row['detail']} |"
        )
    return lines


def _format_scaling_section(rows: list[dict[str, Any]]) -> list[str]:
    lines = [
        "",
        "### Virtual-stack scaling (opt-in `--scaling`)",
        "",
        "| Planes total | Planes read | Wall (ms) | Peak RAM (KB) |",
        "| ---: | ---: | ---: | ---: |",
    ]
    for r in rows:
        lines.append(
            f"| {r['planes_total']} | {r['planes_read']} | {r['wall_ms']:.2f} | {r['peak_kb']:.1f} |"
        )
    return lines


def format_markdown_table(payload: dict[str, Any]) -> str:
    """Format payload as Markdown; appends the scaling section only when it was requested."""
    text = _format_markdown_main(payload)
    scaling = payload.get("scaling_benchmarks")
    if scaling:
        text = "\n".join([text, *_format_scaling_section(scaling)])
    return text


def _format_markdown_main(payload: dict[str, Any]) -> str:
    """Format benchmark payload (core, bioimaging, or both under `default`/`all`) as Markdown."""
    core_rows = payload.get("benchmarks", [])
    bio_rows = payload.get("bioimaging_benchmarks")
    suite = payload.get("suite")

    if bio_rows is not None and suite == "default":
        lines = ["### Core Python API & I/O", ""]
        lines.extend(_format_rows_table(core_rows))
        lines.extend(["", "### Layer-B Bioimaging", ""])
        lines.extend(_format_rows_table(bio_rows))
        total_n = len(core_rows) + len(bio_rows)
        passed = sum(row.get("passed", True) for row in core_rows + bio_rows)
        combined_ms = float(payload.get("combined_wall_ms", payload["total_wall_ms"]))
        bio_ms = float(payload.get("bioimaging_wall_ms", 0.0))
        lines.append("")
        lines.append(
            f"**Display-free (`PySide6` imported = {not payload['display_free']}):** "
            f"{passed}/{total_n} benchmarks passed ({len(core_rows)} core + {len(bio_rows)} bioimaging) | "
            f"Combined wall time: **{combined_ms:.1f} ms** "
            f"(core: {payload['total_wall_ms']:.1f} ms, bioimaging: {bio_ms:.1f} ms)"
        )
        return "\n".join(lines)

    passed = sum(row.get("passed", True) for row in core_rows)
    lines = _format_rows_table(core_rows)
    lines.append("")
    lines.append(
        f"**Display-free (`PySide6` imported = {not payload['display_free']}):** "
        f"{passed}/{len(core_rows)} benchmarks passed | "
        f"Total wall time: **{payload['total_wall_ms']:.1f} ms**"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Pure display-free PyFiji Python API & I/O benchmark suite."
    )
    parser.add_argument(
        "--suite",
        choices=VALID_SUITES,
        default="default",
        help="Suite to run: default (runs all 22, keeps core in 'benchmarks'), core, bioimaging, all, "
        "layerb2 (4 extra Layer-B rows: filaments, registration, spectral, profiling), "
        "layerb3 (4 extra Layer-B rows: hyperstack_ops, ome_zarr_display_roundtrip, "
        "roi_multichannel_quant, line_profile_montage; outside the 22), or "
        "scale (large 2D/3D and streaming), hotspots, or perf_targets (TIFF, EDT, rolling ball, spatial).",
    )
    parser.add_argument(
        "--json",
        nargs="?",
        const="-",
        default=None,
        dest="json_out",
        help="Emit JSON results to stdout (no path) or write to a file path.",
    )
    parser.add_argument(
        "--scaling",
        action="store_true",
        help="Also run the opt-in 8/64/256-plane virtual-stack scaling rows (separate section).",
    )
    args = parser.parse_args(argv)

    payload = run_all_benchmarks(suite=args.suite, include_scaling=args.scaling)
    if args.json_out == "-":
        print(json.dumps(payload, indent=2))
    elif args.json_out:
        pathlib.Path(args.json_out).write_bytes(
            (json.dumps(payload, indent=2) + "\n").encode("utf-8")
        )
        print(format_markdown_table(payload))
    else:
        print(format_markdown_table(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
