"""Pure-offline, zero-Qt contract tests for `run_batch_folder` CSV aggregation & `measure_rois`."""
from __future__ import annotations

import csv
import json
import math
import pathlib
import subprocess
import sys
import warnings

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ext import batch
from pyfiji.ext.segmentation import measure_rois
from pyfiji.ij1 import analyzer, composite_image, macro, roi as roi_module
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus
from pyfiji.ij1.window_manager import WindowManager


class _BlockQt:
    """Meta-path finder forbidding any `PySide6` or `shiboken6` import."""

    def find_spec(self, fullname: str, path=None, target=None):
        if (
            fullname == "PySide6"
            or fullname.startswith("PySide6.")
            or fullname == "shiboken6"
            or fullname.startswith("shiboken6.")
        ):
            raise AssertionError(f"Unexpected Qt import: {fullname}")
        return None


@pytest.fixture(autouse=True)
def _zero_qt_warnings_and_clean_state():
    blocker = _BlockQt()
    sys.meta_path.insert(0, blocker)
    saved_log_listener = IJ.log_listener
    saved_batch_mode = macro.batch_mode
    IJ.log_listener = None
    macro.batch_mode = False
    WindowManager.reset()
    analyzer.set_results_table(None)
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            yield
    finally:
        if blocker in sys.meta_path:
            sys.meta_path.remove(blocker)
        IJ.log_listener = saved_log_listener
        macro.batch_mode = saved_batch_mode
        WindowManager.reset()
        analyzer.set_results_table(None)
        IJ.logs.clear()
        IJ.get_error_message()
        macro.reset_abort()


def _write_tiff(path: pathlib.Path, arr: np.ndarray) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(str(path), arr, photometric="minisblack")
    return path


# --------------------------------------------------------------------------- run_batch_folder CSV aggregation


def test_batch_folder_collects_measure_and_multi_row_results_to_lf_csv(tmp_path):
    in_dir = tmp_path / "inputs"
    nested_dir = in_dir / "sub"
    _write_tiff(in_dir / "a.tif", np.full((6, 6), 10, dtype=np.uint8))
    _write_tiff(in_dir / "b.tif", np.full((6, 6), 30, dtype=np.uint8))
    _write_tiff(nested_dir / "c.tif", np.full((6, 6), 50, dtype=np.uint8))

    csv_out = tmp_path / "exports" / "nested" / "batch_results.csv"

    # 1. Standard `run("Measure");` across 3 synthetic TIFFs (with recursive=True)
    summary = batch.run_batch_folder(
        in_dir,
        eval_code='run("Measure");',
        recursive=True,
        collect_results=True,
        results_csv_path=csv_out,
    )
    assert summary["total"] == 3
    assert summary["succeeded"] == 3
    assert summary["failed"] == 0
    assert summary["results_csv"] == str(csv_out)
    rows = summary["aggregated_results"]
    assert len(rows) == 3
    assert [r["file"] for r in rows] == ["a.tif", "b.tif", "c.tif"]
    assert [r["rel_path"] for r in rows] == ["a.tif", "b.tif", "sub/c.tif"]
    assert [r["row_index"] for r in rows] == [0, 0, 0]
    assert [r["Mean"] for r in rows] == pytest.approx([10.0, 30.0, 50.0])
    assert all(r["Area"] == pytest.approx(36.0) for r in rows)

    # Verify LF-only RFC-4180 CSV and JSON round-trip
    raw_bytes = csv_out.read_bytes()
    assert b"\r\n" not in raw_bytes
    assert raw_bytes.endswith(b"\n")
    with csv_out.open("r", encoding="utf-8", newline="") as fh:
        csv_rows = list(csv.DictReader(fh))
    assert len(csv_rows) == 3
    assert [r["rel_path"] for r in csv_rows] == ["a.tif", "b.tif", "sub/c.tif"]
    assert [float(r["Mean"]) for r in csv_rows] == pytest.approx([10.0, 30.0, 50.0])

    # Global ResultsTable / WindowManager state must not leak
    assert WindowManager.get_image_count() == 0
    assert analyzer.get_counter() == 0
    assert analyzer.get_results_table().size() == 0

    # 2. Multi-row macro setResult including string cells, NaN->None, and union of columns
    eval_multi = (
        'setResult("Tag", 0, "cell_alpha");\n'
        'setResult("Val", 0, 12.5);\n'
        'if (getPixel(0, 0) > 20) {\n'
        '  setResult("Tag", 1, "cell_beta");\n'
        '  setResult("Val", 1, 0.0 / 0.0);\n'
        '  setResult("Extra", 1, 99.0);\n'
        '}\n'
    )
    csv_multi = tmp_path / "exports" / "multi.csv"
    summary2 = batch.run_batch_folder(
        in_dir,
        eval_code=eval_multi,
        recursive=True,
        results_csv_path=csv_multi,
    )
    agg2 = summary2["aggregated_results"]
    # a.tif -> 1 row, b.tif -> 2 rows, sub/c.tif -> 2 rows
    assert len(agg2) == 5
    assert agg2[0]["Tag"] == "cell_alpha"
    assert agg2[1]["row_index"] == 0
    assert agg2[2]["row_index"] == 1
    assert agg2[2]["Tag"] == "cell_beta"
    assert agg2[2]["Val"] is None
    assert agg2[2]["Extra"] == pytest.approx(99.0)
    # Strictly JSON-serializable with allow_nan=False
    json_str = json.dumps(summary2, allow_nan=False)
    assert '"Val": null' in json_str

    raw_multi = csv_multi.read_bytes()
    assert b"\r\n" not in raw_multi
    with csv_multi.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == ["file", "rel_path", "row_index", "Tag", "Val", "Extra"]
        parsed = list(reader)
    assert len(parsed) == 5
    assert parsed[0]["Extra"] == ""
    assert parsed[2]["Val"] == ""
    assert parsed[2]["Tag"] == "cell_beta"
    assert analyzer.get_counter() == 0


def test_batch_folder_collect_results_defaults_and_empty_csv(tmp_path):
    in_dir = tmp_path / "in"
    _write_tiff(in_dir / "only.tif", np.zeros((4, 4), dtype=np.uint8))

    # Default collect_results=False, results_csv_path=None
    s_default = batch.run_batch_folder(in_dir, eval_code='run("Invert");')
    assert s_default["aggregated_results"] == []
    assert s_default["results_csv"] is None

    # 0 rows with results_csv_path still writes header-only LF CSV
    empty_csv = tmp_path / "empty.csv"
    s_empty = batch.run_batch_folder(
        in_dir,
        eval_code='run("Invert");',
        results_csv_path=empty_csv,
    )
    assert s_empty["aggregated_results"] == []
    assert s_empty["results_csv"] == str(empty_csv)
    assert empty_csv.read_bytes() == b"file,rel_path,row_index\n"


# --------------------------------------------------------------------------- measure_rois


def test_measure_rois_multichannel_imageplus_labels_and_rois(tmp_path):
    # C=2, Z=2, T=2 ImagePlus wrapped as CompositeImage with Calibration + channel names
    # Shape of ArrayPlanes: (T, Z, C, H, W)
    data = np.zeros((2, 2, 2, 24, 28), dtype=np.float32)
    # Target plane (t=1, z=1): distinct intensities per channel
    data[1, 1, 0, 2:6, 3:8] = np.array(
        [
            [10, 10, 10, 10, 10],
            [20, 20, 20, 20, 20],
            [30, 30, 30, 30, 30],
            [40, 40, 40, 40, 40],
        ],
        dtype=np.float32,
    )
    data[1, 1, 1, :, :] = 5.0
    data[1, 1, 1, 2:6, 3:8] = 100.0

    # Oval region around (x=14..22, y=10..18)
    data[1, 1, 0, 10:18, 14:22] = 7.0
    data[1, 1, 1, 10:18, 14:22] = 21.0

    cal = Calibration(pixel_width=0.5, pixel_height=0.25, unit="um")
    imp = ImagePlus("mc", ArrayPlanes(data), calibration=cal)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    api.set_calibration(imp, channel_names=["DAPI (405)", "GFP"])

    # Set unrelated global state to verify measure_rois never touches WindowManager or Analyzer
    other = api.from_numpy(np.ones((4, 4), dtype=np.uint8), title="other")
    WindowManager.set_current_image(other)
    rt = analyzer.get_results_table()
    rt.increment_counter()
    rt.add_value("Keep", 42.0)

    # 1. Integer label map with non-contiguous label IDs (2 and 5)
    labels = np.zeros((24, 28), dtype=np.int32)
    labels[2:6, 3:8] = 2
    labels[10:18, 14:22] = 5

    csv_labels = tmp_path / "out" / "labels.csv"
    rows_lbl = measure_rois(imp, labels, slice_z=1, frame_t=1, csv_path=csv_labels)
    assert len(rows_lbl) == 2

    r2, r5 = rows_lbl[0], rows_lbl[1]
    assert r2["roi_id"] == 2 and r2["name"] == "Label_2"
    assert r2["area_px"] == 20
    assert r2["area"] == pytest.approx(20 * 0.5 * 0.25)
    assert r2["centroid_x_px"] == pytest.approx(5.0)  # mean(3,4,5,6,7)
    assert r2["centroid_y_px"] == pytest.approx(3.5)  # mean(2,3,4,5)
    assert r2["centroid_x"] == pytest.approx(5.0 * 0.5)
    assert r2["centroid_y"] == pytest.approx(3.5 * 0.25)
    assert (r2["bbox_x"], r2["bbox_y"], r2["bbox_w"], r2["bbox_h"]) == (3, 2, 5, 4)
    assert r2["unit"] == "um"
    assert r2["DAPI_405_mean"] == pytest.approx(25.0)
    assert r2["DAPI_405_median"] == pytest.approx(25.0)
    assert r2["DAPI_405_min"] == pytest.approx(10.0)
    assert r2["DAPI_405_max"] == pytest.approx(40.0)
    assert r2["DAPI_405_std"] == pytest.approx(float(np.std([10.0, 20.0, 30.0, 40.0])))
    assert r2["DAPI_405_integrated_density"] == pytest.approx(500.0 * 0.5 * 0.25)
    assert r2["GFP_mean"] == pytest.approx(100.0)
    assert r2["GFP_std"] == pytest.approx(0.0)
    assert "mean" not in r2  # multi-channel omits flat summary keys

    assert r5["roi_id"] == 5 and r5["name"] == "Label_5"
    assert r5["DAPI_405_mean"] == pytest.approx(7.0)
    assert r5["GFP_mean"] == pytest.approx(21.0)

    # Verify LF CSV output
    raw_csv = csv_labels.read_bytes()
    assert b"\r\n" not in raw_csv
    with csv_labels.open("r", encoding="utf-8", newline="") as fh:
        parsed_lbl = list(csv.DictReader(fh))
    assert len(parsed_lbl) == 2
    assert parsed_lbl[0]["name"] == "Label_2"

    # 2. IJ1 Roi objects: Rectangle, OvalRoi, PolygonRoi
    rect = roi_module.Roi(3, 2, 5, 4, type=roi_module.RECTANGLE, name="rect_box")
    oval = roi_module.Roi(14, 10, 8, 8, type=roi_module.OVAL, name="oval_cell")
    poly = roi_module.Roi(
        14,
        10,
        8,
        8,
        type=roi_module.POLYGON,
        xs=(14, 21, 21, 14),
        ys=(10, 10, 17, 17),
        name="poly_box",
    )
    rows_rois = measure_rois(imp, [rect, oval, poly], slice_z=1, frame_t=1)
    assert len(rows_rois) == 3
    assert rows_rois[0]["roi_id"] == 1 and rows_rois[0]["name"] == "rect_box"
    assert rows_rois[0]["area_px"] == 20
    assert rows_rois[0]["DAPI_405_mean"] == pytest.approx(25.0)
    assert rows_rois[0]["GFP_integrated_density"] == pytest.approx(2000.0 * 0.5 * 0.25)

    # Oval & Polygon masks must match api.roi_to_mask exactly
    oval_mask = api.roi_to_mask(oval, (24, 28))
    poly_mask = api.roi_to_mask(poly, (24, 28))
    assert rows_rois[1]["area_px"] == int(np.count_nonzero(oval_mask))
    assert rows_rois[2]["area_px"] == int(np.count_nonzero(poly_mask))
    assert rows_rois[1]["DAPI_405_mean"] == pytest.approx(7.0)
    assert rows_rois[2]["GFP_mean"] == pytest.approx(21.0)

    # Single-channel selection emits both channel-prefixed AND flat keys
    rows_single = measure_rois(imp, [rect], channels=[1], slice_z=1, frame_t=1)
    assert rows_single[0]["GFP_mean"] == pytest.approx(100.0)
    assert rows_single[0]["mean"] == pytest.approx(100.0)
    assert rows_single[0]["median"] == pytest.approx(100.0)
    assert rows_single[0]["integrated_density"] == pytest.approx(2000.0 * 0.5 * 0.25)

    # Global state remained completely untouched
    assert WindowManager.current_image is other
    assert analyzer.get_counter() == 1
    assert analyzer.get_results_table().get_value("Keep", 0) == pytest.approx(42.0)


def test_measure_rois_color_rgb_and_numpy_arrays():
    # Packed COLOR_RGB ImagePlus -> R, G, B channels
    rgb_packed = np.zeros((10, 12), dtype=np.uint32)
    # 0xFFRRGGBB: R=100, G=150, B=200 inside [2:5, 3:7]
    rgb_packed[2:5, 3:7] = (0xFF << 24) | (100 << 16) | (150 << 8) | 200
    imp_rgb = ImagePlus("rgb", ArrayPlanes(rgb_packed), image_type=COLOR_RGB)
    rect = roi_module.Roi(3, 2, 4, 3, type=roi_module.RECTANGLE)
    rows_rgb = measure_rois(
        imp_rgb,
        [rect],
        pixel_size=(2.0, 3.0),
        unit="mm",
    )
    assert len(rows_rgb) == 1
    r0 = rows_rgb[0]
    assert r0["unit"] == "mm"
    assert r0["area"] == pytest.approx(12 * 2.0 * 3.0)
    assert r0["R_mean"] == pytest.approx(100.0)
    assert r0["G_mean"] == pytest.approx(150.0)
    assert r0["B_mean"] == pytest.approx(200.0)
    assert r0["R_integrated_density"] == pytest.approx(1200.0 * 2.0 * 3.0)

    # 2D and 3D numpy arrays with default ch0 / ch1 keys
    arr2d = np.arange(20.0).reshape(4, 5)
    lbl2d = np.zeros((4, 5), dtype=np.int32)
    lbl2d[1:3, 1:4] = 1
    res2d = measure_rois(arr2d, lbl2d)
    assert res2d[0]["ch0_mean"] == pytest.approx(res2d[0]["mean"])
    assert res2d[0]["mean"] == pytest.approx(float(np.mean(arr2d[1:3, 1:4])))

    arr3d = np.stack([arr2d, arr2d + 10.0], axis=0)
    res3d = measure_rois(arr3d, lbl2d)
    assert res3d[0]["ch0_mean"] == pytest.approx(res2d[0]["mean"])
    assert res3d[0]["ch1_mean"] == pytest.approx(res2d[0]["mean"] + 10.0)


def test_measure_rois_degenerate_inputs_and_warnings(tmp_path):
    arr = np.ones((2, 8, 8), dtype=np.float64)
    arr[0, :, :] = np.nan
    arr[1, 0:2, 0:2] = np.inf
    arr[1, 2:4, 2:4] = 12.0

    # All-NaN ROI + partial-Inf ROI (zero RuntimeWarning!)
    r_nan = roi_module.Roi(0, 0, 2, 2, type=roi_module.RECTANGLE, name="all_nonfinite")
    r_part = roi_module.Roi(0, 0, 4, 4, type=roi_module.RECTANGLE, name="partial")
    r_oob = roi_module.Roi(50, 50, 4, 4, type=roi_module.RECTANGLE, name="oob")

    rows = measure_rois(arr, [r_nan, r_part, r_oob])
    assert len(rows) == 3

    # r_nan: all pixels non-finite on ch0 and ch1
    assert rows[0]["area_px"] == 4
    for ch in ("ch0", "ch1"):
        for m in ("mean", "std", "min", "max", "median", "integrated_density"):
            assert math.isnan(rows[0][f"{ch}_{m}"])

    # r_part: ch0 all NaN, ch1 has 4 finite pixels (value 12.0) and 4 non-finite (Inf/1)
    assert math.isnan(rows[1]["ch0_mean"])
    assert rows[1]["ch1_min"] == pytest.approx(1.0)
    assert rows[1]["ch1_max"] == pytest.approx(12.0)

    # r_oob: completely outside image -> area_px == 0, centroids nan, bbox 0, stats nan
    assert rows[2]["area_px"] == 0
    assert rows[2]["area"] == 0.0
    assert math.isnan(rows[2]["centroid_x_px"])
    assert math.isnan(rows[2]["centroid_y_px"])
    assert math.isnan(rows[2]["centroid_x"])
    assert math.isnan(rows[2]["centroid_y"])
    assert (rows[2]["bbox_x"], rows[2]["bbox_y"], rows[2]["bbox_w"], rows[2]["bbox_h"]) == (0, 0, 0, 0)
    assert math.isnan(rows[2]["ch0_mean"])

    # Empty ROI sequence and all-zero label map return [] and write header-only LF CSV
    empty_csv = tmp_path / "empty_rois.csv"
    assert measure_rois(arr, [], channel_names=["A", "B"], csv_path=empty_csv) == []
    hdr_bytes = empty_csv.read_bytes()
    assert b"\r\n" not in hdr_bytes
    assert hdr_bytes.decode("utf-8").startswith("roi_id,name,area_px,")
    assert "A_mean,A_std" in hdr_bytes.decode("utf-8")

    assert measure_rois(arr, np.zeros((8, 8), dtype=np.int32)) == []

    # Validation errors
    with pytest.raises(IndexError):
        measure_rois(arr, [], channels=[5])
    with pytest.raises(IndexError):
        measure_rois(arr, [], slice_z=1)
    with pytest.raises(IndexError):
        measure_rois(arr, [], frame_t=1)
    with pytest.raises(ValueError):
        measure_rois(arr, [], channels=[])
    with pytest.raises(ValueError):
        measure_rois(arr, np.zeros((4, 4), dtype=np.int32))
    with pytest.raises(ValueError):
        measure_rois(arr, [], pixel_size=(-1.0, 1.0))
    with pytest.raises(ValueError):
        measure_rois(arr, [], channel_names=["only_one", "two", "three"])


def test_batch_and_segmentation_zero_qt_subprocess():
    code = (
        "import sys, numpy as np\n"
        "from pyfiji.ext import batch, segmentation\n"
        "from pyfiji.ij1.roi import Roi, RECTANGLE\n"
        "res = segmentation.measure_rois(np.ones((4, 4)), [Roi(0, 0, 2, 2, type=RECTANGLE)])\n"
        "assert len(res) == 1 and res[0]['mean'] == 1.0\n"
        "for m in ('PySide6', 'shiboken6', 'pyfiji.ui'):\n"
        "    assert m not in sys.modules, m\n"
        "print('ok')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert proc.stdout.strip() == "ok"
