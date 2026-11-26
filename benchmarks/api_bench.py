"""Pure display-free Python API & I/O benchmark suite for PyFiji.

Benchmarks core non-GUI Python API paths (`pyfiji.api`, `TiffVirtualStack`,
`pyfiji.ext.batch.run_batch_folder`) against deterministic synthetic images in
temporary directories, without importing Qt or `PySide6`.

CLI usage::

    python benchmarks/api_bench.py
    python benchmarks/api_bench.py --json
    python benchmarks/api_bench.py --json results.json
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


def run_all_benchmarks() -> dict[str, Any]:
    """Execute all Python API & I/O benchmarks and confirm PySide6 was never imported."""
    rows = [
        _bench_to_numpy_zero_copy(),
        _bench_virtual_stack_memory(),
        _bench_labels_rois_roundtrip(),
        _bench_save_ome_tiff(),
        _bench_run_batch_folder(),
    ]
    qt_imported = any(
        mod == "PySide6" or mod.startswith("PySide6.")
        for mod in sys.modules
    )
    if qt_imported:
        raise AssertionError("PySide6 was imported during display-free api_bench.py!")

    return {
        "display_free": not qt_imported,
        "total_wall_ms": sum(r.wall_ms for r in rows),
        "benchmarks": [dataclasses.asdict(r) for r in rows],
    }


def format_markdown_table(payload: dict[str, Any]) -> str:
    lines = [
        "| Benchmark | Operation | Wall (ms) | Throughput / Speedup | Peak RAM (KB) | Notes |",
        "| --- | --- | ---: | --- | ---: | --- |",
    ]
    for row in payload["benchmarks"]:
        lines.append(
            f"| `{row['name']}` | {row['operation']} | {row['wall_ms']:.2f} | "
            f"{row['throughput']} | {row['peak_kb']:.1f} | {row['detail']} |"
        )
    lines.append("")
    lines.append(
        f"**Display-free (`PySide6` imported = {not payload['display_free']}):** "
        f"{len(payload['benchmarks'])}/{len(payload['benchmarks'])} benchmarks passed | "
        f"Total wall time: **{payload['total_wall_ms']:.1f} ms**"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Pure display-free PyFiji Python API & I/O benchmark suite."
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

    payload = run_all_benchmarks()
    if args.json_out == "-":
        print(json.dumps(payload, indent=2))
    elif args.json_out:
        pathlib.Path(args.json_out).write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(format_markdown_table(payload))
    else:
        print(format_markdown_table(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
