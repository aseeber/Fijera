"""Pure display-free Python API & I/O benchmark suite for PyFiji.

Benchmarks core non-GUI Python API paths (`pyfiji.api`, `TiffVirtualStack`,
`pyfiji.ext.batch.run_batch_folder`) and Layer-B bioimaging workflows
(`colocalize`, `track_spots`, `deconvolve_rl`, `segment_nuclei`, `stitch_grid`,
`erode_3d`/`analyze_morphology_3d`, `run_pipeline`) against deterministic
synthetic images without importing Qt or `PySide6`.

CLI usage::

    python benchmarks/api_bench.py
    python benchmarks/api_bench.py --json
    python benchmarks/api_bench.py --suite all --json
    python benchmarks/api_bench.py --suite bioimaging --json
    python benchmarks/api_bench.py --suite core --json results.json
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import io
import json
import pathlib
import sys
import tempfile
import time
import tracemalloc
from typing import Any

import numpy as np
import tifffile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

VALID_SUITES = ("default", "core", "bioimaging", "all")


@dataclasses.dataclass(frozen=True)
class ApiBenchRow:
    name: str
    operation: str
    wall_ms: float
    throughput: str
    peak_kb: float
    detail: str


def _bench_to_numpy_zero_copy() -> ApiBenchRow:
    """Measure zero-copy `to_numpy` view creation vs `copy=True` on a 16x256x256 uint16 stack."""
    from pyfiji import api

    arr = np.arange(16 * 256 * 256, dtype=np.uint16).reshape(16, 256, 256)
    imp = api.from_numpy(arr, title="stack_2mb")

    # Warm-up
    _ = api.to_numpy(imp, copy=False)

    n_iters = 50
    t0 = time.perf_counter()
    shared = False
    for _ in range(n_iters):
        view = api.to_numpy(imp, copy=False)
        shared = np.shares_memory(view, imp.planes.array)
    view_ms = ((time.perf_counter() - t0) * 1000.0) / n_iters

    tracemalloc.start()
    _ = api.to_numpy(imp, copy=False)
    _, view_peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    t1 = time.perf_counter()
    for _ in range(n_iters):
        _ = api.to_numpy(imp, copy=True)
    copy_ms = ((time.perf_counter() - t1) * 1000.0) / n_iters

    view_kb = view_peak_bytes / 1024.0
    if not shared:
        raise AssertionError("to_numpy(copy=False) did not share memory with ArrayPlanes")

    return ApiBenchRow(
        name="to_numpy_zero_copy",
        operation="api.to_numpy(16x256x256 u16, copy=False)",
        wall_ms=view_ms,
        throughput=f"{(copy_ms / max(view_ms, 1e-6)):.1f}x faster vs copy ({copy_ms:.3f} ms)",
        peak_kb=view_kb,
        detail=f"shares_memory=True, view_peak={view_kb:.1f} KB (2048 KB buffer)",
    )


def _bench_virtual_stack_memory() -> ApiBenchRow:
    """Measure O(1) `tracemalloc` peak RAM for `open_image(..., virtual=True)` on a 50-slice stack."""
    from pyfiji import api
    from pyfiji.ext.virtual_stack import TiffVirtualStack

    n_slices, h, w = 50, 256, 256
    cube = np.zeros((n_slices, h, w), dtype=np.uint16)
    for z in range(n_slices):
        cube[z] = (z * 100) + np.arange(w, dtype=np.uint16)[None, :]
    cube_kb = cube.nbytes / 1024.0

    with tempfile.TemporaryDirectory(prefix="pyfiji_apibench_vs_") as td:
        tif_path = pathlib.Path(td) / "stack_50slices.tif"
        tifffile.imwrite(str(tif_path), cube)
        del cube

        # Measure virtual open + single-plane read
        tracemalloc.start()
        t0 = time.perf_counter()
        v_imp = api.open_image(tif_path, virtual=True)
        plane = api.to_numpy(v_imp, slice_index=25)
        v_ms = (time.perf_counter() - t0) * 1000.0
        _, v_peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        is_virtual = isinstance(v_imp.planes, TiffVirtualStack)
        cached_n = len(v_imp.planes.cached_slices())
        val_ok = int(plane[0, 10]) == (24 * 100 + 10)
        v_imp.planes.close()

        # Measure eager open for comparison
        tracemalloc.start()
        e_imp = api.open_image(tif_path, virtual=False)
        _, e_peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        del e_imp

    v_peak_kb = v_peak_bytes / 1024.0
    e_peak_kb = e_peak_bytes / 1024.0
    if not is_virtual or not val_ok:
        raise AssertionError(f"TiffVirtualStack check failed (is_virtual={is_virtual}, val_ok={val_ok})")
    if v_peak_kb >= e_peak_kb * 0.5:
        raise AssertionError(
            f"Virtual stack peak ({v_peak_kb:.1f} KB) was not O(1) vs eager ({e_peak_kb:.1f} KB)"
        )

    ratio = e_peak_kb / max(v_peak_kb, 1e-6)
    return ApiBenchRow(
        name="tiff_virtual_stack_o1",
        operation="open_image(50x256x256 u16, virtual=True) + slice 25",
        wall_ms=v_ms,
        throughput=f"{ratio:.1f}x lower peak RAM vs eager ({e_peak_kb:.0f} KB)",
        peak_kb=v_peak_kb,
        detail=f"50 slices ({cube_kb:.0f} KB on disk), cached={cached_n} slice",
    )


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

    tracemalloc.start()
    t0 = time.perf_counter()
    rois = api.labels_to_rois(labels, add_to_manager=False)
    rebuilt = api.rois_to_labels(rois, (h, w))
    wall_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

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
        out_path = pathlib.Path(td) / "bench_out.ome.tif"
        tracemalloc.start()
        t0 = time.perf_counter()
        written = api.save_ome_tiff(imp, out_path, channel_names=("DAPI", "GFP"))
        wall_ms = (time.perf_counter() - t0) * 1000.0
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        file_kb = written.stat().st_size / 1024.0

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
        tracemalloc.start()
        t0 = time.perf_counter()
        with contextlib.redirect_stdout(io.StringIO()):
            summary = run_batch_folder(
                in_dir,
                eval_code=eval_code,
                out_dir=out_dir,
                continue_on_error=False,
            )
        wall_ms = (time.perf_counter() - t0) * 1000.0
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

    if summary["succeeded"] != 10 or summary["failed"] != 0:
        raise AssertionError(f"run_batch_folder failed: {summary}")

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

    tracemalloc.start()
    t0 = time.perf_counter()
    res = api.colocalize(ch1, ch2, mask=mask, costes_randomizations=0)
    wall_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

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

    tracemalloc.start()
    t0 = time.perf_counter()
    tracks = api.track_spots(
        stack,
        radius=2.0,
        threshold=20.0,
        max_distance=5.0,
        min_track_length=5,
    )
    wall_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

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

    tracemalloc.start()
    t0 = time.perf_counter()
    deconv = api.deconvolve_rl(blurred, psf, iterations=10)
    wall_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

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

    tracemalloc.start()
    t0 = time.perf_counter()
    labels = api.segment_nuclei(nuclei_u16, min_distance=6, sigma=1.0, min_area=20)
    wall_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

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

    tracemalloc.start()
    t0 = time.perf_counter()
    stitched = api.stitch_grid(
        tile_grid,
        overlap=0.25,
        compute_overlap=True,
        blend="linear",
        upsample_factor=4,
    )
    wall_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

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

    tracemalloc.start()
    t0 = time.perf_counter()
    eroded = api.erode_3d(mask3d, radius=1)
    stats = api.analyze_morphology_3d(labels3d, intensity=intensity3d, voxel_size=(1.0, 0.5, 0.5))
    wall_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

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

        tracemalloc.start()
        t0 = time.perf_counter()
        result = api.run_pipeline(yaml_path)
        wall_ms = (time.perf_counter() - t0) * 1000.0
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        out_exists = out_tif.exists() and out_tif.stat().st_size > 0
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
    ]


def run_core_benchmarks() -> dict[str, Any]:
    """Execute the 5 core Python API & I/O benchmarks and confirm PySide6 was never imported."""
    return run_all_benchmarks(suite="core")


def run_bioimaging_benchmarks() -> dict[str, Any]:
    """Execute the 7 Layer-B bioimaging benchmarks and confirm PySide6 was never imported."""
    return run_all_benchmarks(suite="bioimaging")


def run_all_benchmarks(*, suite: str = "default") -> dict[str, Any]:
    """Execute PyFiji display-free benchmarks for the requested suite and verify zero PySide6 imports."""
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


def format_markdown_table(payload: dict[str, Any]) -> str:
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
        combined_ms = float(payload.get("combined_wall_ms", payload["total_wall_ms"]))
        bio_ms = float(payload.get("bioimaging_wall_ms", 0.0))
        lines.append("")
        lines.append(
            f"**Display-free (`PySide6` imported = {not payload['display_free']}):** "
            f"{total_n}/{total_n} benchmarks passed ({len(core_rows)} core + {len(bio_rows)} bioimaging) | "
            f"Combined wall time: **{combined_ms:.1f} ms** "
            f"(core: {payload['total_wall_ms']:.1f} ms, bioimaging: {bio_ms:.1f} ms)"
        )
        return "\n".join(lines)

    lines = _format_rows_table(core_rows)
    lines.append("")
    lines.append(
        f"**Display-free (`PySide6` imported = {not payload['display_free']}):** "
        f"{len(core_rows)}/{len(core_rows)} benchmarks passed | "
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
        help="Suite to run: default (runs all 12, keeps core in 'benchmarks'), core, bioimaging, or all.",
    )
    parser.add_argument(
        "--json",
        nargs="?",
        const="-",
        default=None,
        dest="json_out",
        help="Emit JSON results to stdout (no path) or write to a file path.",
    )
    args = parser.parse_args(argv)

    payload = run_all_benchmarks(suite=args.suite)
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
