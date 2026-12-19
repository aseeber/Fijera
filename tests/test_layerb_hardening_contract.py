"""Zero-Qt, pure-offline contract tests for Layer-B degenerate-input & metadata hardening (`w118-1`)."""
from __future__ import annotations

import csv
import json
import math
import pathlib
import sys
import types
import warnings

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ext import (
    batch,
    profiling,
    readers,
    reporting,
    scripting,
    segmentation,
    volumes,
    writers,
    zarr_writer,
)
from pyfiji.ij1 import macro
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.roi import Roi

# ---------------------------------------------------------------------------
# 1. api.py
# ---------------------------------------------------------------------------


def test_from_numpy_rgb_sanitizes_nan_and_inf_without_warnings() -> None:
    arr = np.array(
        [
            [[np.nan, np.inf, -np.inf], [12.4, 255.9, -5.0]],
        ],
        dtype=np.float64,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        imp = api.from_numpy(arr, rgb=True)
    out = api.to_numpy(imp)
    assert out.dtype == np.uint8
    assert out[0, 0].tolist() == [0, 255, 0]
    assert out[0, 1].tolist() == [12, 255, 0]


@pytest.mark.parametrize(
    "field",
    ["pixel_width", "pixel_height", "pixel_depth", "frame_interval"],
)
@pytest.mark.parametrize(
    "bad_val",
    [True, False, np.bool_(True), np.bool_(False), -1.5, float("nan"), float("inf"), float("-inf"), "abc"],
)
def test_set_calibration_rejects_invalid_scales_atomically(field: str, bad_val: object) -> None:
    imp = api.from_numpy(np.zeros((8, 8), dtype=np.uint8))
    imp.set_calibration(None)
    with pytest.raises(ValueError):
        api.set_calibration(imp, **{field: bad_val})  # type: ignore[arg-type]
    assert imp._calibration is None


@pytest.mark.parametrize("field", ["pixel_width", "pixel_height", "pixel_depth"])
@pytest.mark.parametrize("zero_val", [0, 0.0])
def test_set_calibration_rejects_zero_spatial_scale_but_allows_zero_frame_interval(
    field: str, zero_val: int | float
) -> None:
    imp = api.from_numpy(np.zeros((8, 8), dtype=np.uint8))
    imp.set_calibration(None)
    with pytest.raises(ValueError):
        api.set_calibration(imp, **{field: zero_val})  # type: ignore[arg-type]
    assert imp._calibration is None

    # frame_interval=0.0 is allowed (mirrors volumes._apply_calibration_spec and from_xarray/from_napari_layer).
    api.set_calibration(imp, frame_interval=0.0)
    assert imp.calibration.frame_interval == 0.0


@pytest.mark.parametrize("bad_names", ["GFP", b"GFP"])
def test_set_calibration_rejects_bare_str_or_bytes_channel_names(bad_names: object) -> None:
    imp = api.from_numpy(np.zeros((2, 8, 8), dtype=np.uint8), axes="CYX")
    imp.set_calibration(None)
    with pytest.raises(ValueError, match="str/bytes"):
        api.set_calibration(imp, channel_names=bad_names)  # type: ignore[arg-type]
    assert imp._calibration is None


# ---------------------------------------------------------------------------
# 2. volumes.py
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["max", "mean", "sum"])
def test_depth_coded_projection_all_nan_and_partial_nan(mode: str) -> None:
    all_nan = np.full((3, 4, 5), np.nan, dtype=np.float32)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        out_all = volumes.depth_coded_projection(all_nan, mode=mode)
    assert out_all.shape == (4, 5, 3)
    assert out_all.dtype == np.uint8
    assert np.all(out_all == 0)

    partial = np.array(
        [
            [[np.nan, 10.0], [np.nan, np.inf]],
            [[5.0, np.nan], [np.nan, 20.0]],
        ],
        dtype=np.float64,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        out_part = volumes.depth_coded_projection(partial, mode=mode)
    assert out_part.shape == (2, 2, 3)
    assert out_part.dtype == np.uint8
    # Column (1, 0) is entirely NaN, so it must stay black in every mode.
    assert out_part[1, 0].tolist() == [0, 0, 0]
    # Finite pixels above vmin (5.0) must produce visible output.
    assert int(out_part[0, 1].max()) > 0
    assert int(out_part[1, 1].max()) > 0

    huge = np.array([[[-1e308, 1e308]]], dtype=np.float64)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        out_huge = volumes.depth_coded_projection(huge, mode=mode)
    assert out_huge.dtype == np.uint8
    assert out_huge.shape == (1, 2, 3)
    assert out_huge[0, 0].tolist() == [0, 0, 0]
    assert int(out_huge[0, 1].max()) > 0


@pytest.mark.parametrize("mode", ["max", "mean", "sum"])
def test_depth_coded_projection_huge_finite_span_no_overflow(mode: str) -> None:
    single = np.array([[[0.0, 1e308]]], dtype=np.float64)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        out_single = volumes.depth_coded_projection(single, mode=mode)
    assert out_single.dtype == np.uint8
    assert out_single.shape == (1, 2, 3)
    assert out_single[0, 0].tolist() == [0, 0, 0]
    assert int(out_single[0, 1].max()) > 0

    stack = np.array(
        [
            [[0.0, 1e308], [5e307, 1e308]],
            [[0.0, 5e307], [1e308, 1e308]],
        ],
        dtype=np.float64,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        out_stack = volumes.depth_coded_projection(stack, mode=mode)
    assert out_stack.dtype == np.uint8
    assert out_stack.shape == (2, 2, 3)
    assert out_stack[0, 0].tolist() == [0, 0, 0]
    assert int(out_stack[0, 1].max()) > 0
    assert int(out_stack[1, 0].max()) > 0
    assert int(out_stack[1, 1].max()) > 0


def test_merge_channels_validates_display_ranges_and_np_bool() -> None:
    c0 = np.zeros((4, 4), dtype=np.uint8)
    c1 = np.ones((4, 4), dtype=np.uint8)
    for bad_rng in [
        [(10.0, 5.0), (0.0, 1.0)],
        [(float("nan"), 1.0), (0.0, 1.0)],
        [(0.0, float("inf")), (0.0, 1.0)],
        [(np.bool_(False), np.bool_(True)), (0.0, 1.0)],
        [(False, True), (0.0, 1.0)],
    ]:
        with pytest.raises(ValueError):
            volumes.merge_channels([c0, c1], display_ranges=bad_rng)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        volumes._validate_int_scalar(np.bool_(True), "x")
    with pytest.raises(ValueError):
        volumes._validate_float_scalar(np.bool_(False), "x")
    with pytest.raises(ValueError):
        volumes._validate_order(np.bool_(True))


# ---------------------------------------------------------------------------
# 3. reporting.py
# ---------------------------------------------------------------------------


def test_render_composite_rgb_huge_float64_and_np_bool() -> None:
    plane = np.array([[-1e308, 0.0, 1e308, np.nan]], dtype=np.float64)
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        rgb = reporting.render_composite_rgb(plane, colors=[(255, 255, 255)])
    assert rgb.shape == (1, 4, 3)
    assert rgb.dtype == np.uint8
    assert rgb[0, 0].tolist() == [0, 0, 0]
    assert rgb[0, 2].tolist() == [255, 255, 255]
    assert rgb[0, 3].tolist() == [0, 0, 0]
    # Midpoint 0.0 maps near 128 on [-1e308, 1e308].
    assert 125 <= int(rgb[0, 1, 0]) <= 130

    with pytest.raises(ValueError):
        reporting._validate_int_arg(np.bool_(True), "x")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        reporting._validate_pos_float_arg(np.bool_(True), "x")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        reporting._parse_rgb_color((np.bool_(True), 0, 0))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        reporting.render_composite_rgb(
            np.ones((2, 2), dtype=np.float32),
            display_ranges=[(np.bool_(False), np.bool_(True))],  # type: ignore[list-item]
        )
    with pytest.raises(ValueError):
        reporting.render_composite_rgb(
            np.ones((2, 2), dtype=np.float32),
            percentiles=(np.bool_(False), 99.0),  # type: ignore[arg-type]
        )


def test_build_channel_montage_generator_reuse_and_scale_bar_overflow() -> None:
    arr = np.zeros((2, 8, 8), dtype=np.uint8)
    arr[0, :, :4] = 200
    arr[1, :, 4:] = 180

    ref = reporting.build_channel_montage(
        arr,
        channels=[0, 1],
        colors=["red", "green"],
        display_ranges=[(0.0, 255.0), (0.0, 255.0)],
        include_merge=True,
        gap_px=0,
    )
    gen_out = reporting.build_channel_montage(
        arr,
        channels=(c for c in [0, 1]),
        colors=(c for c in ["red", "green"]),
        display_ranges=(r for r in [(0.0, 255.0), (0.0, 255.0)]),
        include_merge=True,
        gap_px=0,
    )
    np.testing.assert_array_equal(gen_out, ref)

    with pytest.raises(ValueError, match="overflow"):
        reporting.build_channel_montage(
            arr,
            scale_bar_length=1e308,
            pixel_size=1e-308,
        )


# ---------------------------------------------------------------------------
# 4. segmentation.py
# ---------------------------------------------------------------------------


def test_measure_rois_huge_float64_no_warning_and_validation() -> None:
    img = np.full((6, 6), 1e308, dtype=np.float64)
    labels = np.zeros((6, 6), dtype=np.int32)
    labels[1:4, 1:4] = 1
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        rows = segmentation.measure_rois(img, labels)
    assert len(rows) == 1
    assert rows[0]["area_px"] == 9
    assert math.isinf(rows[0]["integrated_density"])

    roi = Roi(0, 0, 2, 2)
    with pytest.raises(ValueError, match="bool"):
        segmentation.measure_rois(img, [roi], pixel_size=(np.bool_(True), 1.0))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="bool"):
        segmentation.measure_rois(img, [roi], pixel_size=(1.0, False))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="str/bytes"):
        segmentation.measure_rois(img, [roi], channel_names="GFP")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="str/bytes"):
        segmentation.measure_rois(img, [roi], channel_names=b"GFP")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 5. profiling.py
# ---------------------------------------------------------------------------


def test_line_profile_anisotropic_scaling_override_and_fallback() -> None:
    arr = np.arange(100, dtype=np.float32).reshape(10, 10)
    imp = api.from_numpy(arr)
    imp.set_calibration(Calibration(pixel_width=2.0, pixel_height=5.0, unit="µm"))

    res = profiling.line_profile(imp, [(0.0, 0.0), (4.0, 3.0)], step_px=1.0, coord_order="xy")
    # dx = 4 * 2 = 8, dy = 3 * 5 = 15 -> hypot(8, 15) = 17.0
    assert math.isclose(float(res["distance"][-1]), 17.0, rel_tol=1e-6, abs_tol=1e-6)

    # Scalar pixel_size override applies to both axes.
    res_ov = profiling.line_profile(
        imp, [(0.0, 0.0), (4.0, 3.0)], step_px=1.0, pixel_size=3.0, coord_order="xy"
    )
    assert math.isclose(float(res_ov["distance"][-1]), 15.0, rel_tol=1e-6, abs_tol=1e-6)

    # Non-finite / <= 0 pixel_height falls back to pixel_width.
    for bad_py in [0.0, -2.0, float("nan"), float("inf")]:
        imp_bad = api.from_numpy(arr)
        imp_bad.set_calibration(Calibration(pixel_width=2.0, pixel_height=bad_py, unit="µm"))
        res_fb = profiling.line_profile(
            imp_bad, [(0.0, 0.0), (4.0, 3.0)], step_px=1.0, coord_order="xy"
        )
        assert math.isclose(float(res_fb["distance"][-1]), 10.0, rel_tol=1e-6, abs_tol=1e-6)

    with pytest.raises(ValueError):
        profiling._validate_positive_float(np.bool_(True), "x")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        profiling._validate_nonneg_float(np.bool_(False), "x")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 6. readers.py
# ---------------------------------------------------------------------------


def test_parse_positive_float_and_tiff_bad_spacing(tmp_path: pathlib.Path) -> None:
    assert readers._parse_positive_float("inf") is None
    assert readers._parse_positive_float("-inf") is None
    assert readers._parse_positive_float("nan") is None
    assert readers._parse_positive_float(True) is None
    assert readers._parse_positive_float(np.bool_(True)) is None
    assert readers._parse_positive_float("0.5") == 0.5

    for bad_spacing in ["inf", "nan", "not-a-number"]:
        p = tmp_path / f"bad_{bad_spacing.replace('-', '_')}.tif"
        tifffile.imwrite(
            str(p),
            np.zeros((2, 4, 4), dtype=np.uint8),
            imagej=True,
            metadata={"spacing": bad_spacing, "unit": "um"},
        )
        meta = readers.inspect_metadata(p)
        pz = meta.get("pixel_size_z")
        assert pz is None or math.isfinite(pz)


def _write_v3_group(store: pathlib.Path, attrs: object, child_path: str | None = "0") -> None:
    store.mkdir(parents=True, exist_ok=True)
    (store / "zarr.json").write_text(
        json.dumps({"zarr_format": 3, "node_type": "group", "attributes": attrs}),
        encoding="utf-8",
    )
    if child_path is not None:
        arr_dir = store.joinpath(*child_path.split("/"))
        arr_dir.mkdir(parents=True, exist_ok=True)
        (arr_dir / "zarr.json").write_text(
            json.dumps(
                {
                    "zarr_format": 3,
                    "node_type": "array",
                    "shape": [4, 4],
                    "data_type": "uint8",
                    "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": [4, 4]}},
                    "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
                    "fill_value": 0,
                    "codecs": [{"name": "bytes", "configuration": {"endian": "little"}}],
                }
            ),
            encoding="utf-8",
        )


def _write_v2_group(store: pathlib.Path, attrs: object, child_path: str | None = "0") -> None:
    store.mkdir(parents=True, exist_ok=True)
    (store / ".zgroup").write_text(json.dumps({"zarr_format": 2}), encoding="utf-8")
    (store / ".zattrs").write_text(json.dumps(attrs), encoding="utf-8")
    if child_path is not None:
        arr_dir = store.joinpath(*child_path.split("/"))
        arr_dir.mkdir(parents=True, exist_ok=True)
        (arr_dir / ".zarray").write_text(
            json.dumps(
                {
                    "zarr_format": 2,
                    "shape": [4, 4],
                    "chunks": [4, 4],
                    "dtype": "|u1",
                    "compressor": None,
                    "filters": None,
                    "fill_value": 0,
                    "order": "C",
                }
            ),
            encoding="utf-8",
        )


def test_ngff_malformed_json_raises_value_error(tmp_path: pathlib.Path) -> None:
    # _extract_ngff_metadata malformed structures
    for bad_attrs in [
        [],
        {"multiscales": [None]},
        {"multiscales": [{"datasets": "nope"}]},
        {"multiscales": [{"datasets": [{"path": "0"}], "axes": "xy"}]},
        {
            "multiscales": [
                {
                    "axes": [{"name": "y"}, {"name": "x"}],
                    "datasets": [{"path": "0", "coordinateTransformations": "bad"}],
                }
            ]
        },
        {
            "multiscales": [
                {
                    "axes": [{"name": "y"}, {"name": "x"}],
                    "datasets": [
                        {
                            "path": "0",
                            "coordinateTransformations": [{"type": "scale", "scale": "bad"}],
                        }
                    ],
                }
            ]
        },
    ]:
        with pytest.raises(ValueError):
            readers._extract_ngff_metadata(bad_attrs)  # type: ignore[arg-type]

    # Non-dict root_meta / missing shape / data_type / dtype in v3 and v2 stores
    v3_list = tmp_path / "v3_list.ome.zarr"
    v3_list.mkdir()
    (v3_list / "zarr.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        readers._open_pure_zarr(v3_list, 0)
    with pytest.raises(ValueError):
        readers._inspect_zarr_metadata(v3_list)

    v3_missing = tmp_path / "v3_missing.ome.zarr"
    v3_missing.mkdir()
    (v3_missing / "zarr.json").write_text(
        json.dumps({"zarr_format": 3, "node_type": "array"}), encoding="utf-8"
    )
    with pytest.raises(ValueError):
        readers._open_pure_zarr(v3_missing, 0)
    with pytest.raises(ValueError):
        readers._inspect_zarr_metadata(v3_missing)

    for label, extra in [
        ("grid_empty", {"chunk_grid": {}}),
        ("grid_bad", {"chunk_grid": "bad"}),
        (
            "enc_bad",
            {
                "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": [4, 4]}},
                "chunk_key_encoding": "bad",
            },
        ),
        (
            "enc_cfg_bad",
            {
                "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": [4, 4]}},
                "chunk_key_encoding": {"name": "default", "configuration": "bad"},
            },
        ),
    ]:
        bad_v3 = tmp_path / f"v3_{label}.ome.zarr"
        bad_v3.mkdir()
        payload = {"zarr_format": 3, "node_type": "array", "shape": [4, 4], "data_type": "uint8"}
        payload.update(extra)
        (bad_v3 / "zarr.json").write_text(json.dumps(payload), encoding="utf-8")
        with pytest.raises(ValueError):
            readers._open_pure_zarr(bad_v3, 0)

    v2_list = tmp_path / "v2_list.ome.zarr"
    v2_list.mkdir()
    (v2_list / ".zgroup").write_text("{}", encoding="utf-8")
    (v2_list / ".zattrs").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        readers._open_pure_zarr(v2_list, 0)
    with pytest.raises(ValueError):
        readers._inspect_zarr_metadata(v2_list)

    v2_missing = tmp_path / "v2_missing.ome.zarr"
    v2_missing.mkdir()
    (v2_missing / ".zarray").write_text(json.dumps({"zarr_format": 2}), encoding="utf-8")
    with pytest.raises(ValueError):
        readers._open_pure_zarr(v2_missing, 0)
    with pytest.raises(ValueError):
        readers._inspect_zarr_metadata(v2_missing)


@pytest.mark.parametrize(
    "bad_ds_path",
    [123, "", "   ", ".", "../escape", "s0/../../escape", "s0\\..\\escape", "/etc/passwd", "C:\\Windows\\System32"],
)
def test_ngff_path_traversal_rejected_across_all_paths(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    bad_ds_path: object,
) -> None:
    attrs = {"multiscales": [{"datasets": [{"path": bad_ds_path}]}]}

    v3_store = tmp_path / "bad_v3.ome.zarr"
    _write_v3_group(v3_store, attrs, child_path=None)
    with pytest.raises(ValueError):
        readers._open_pure_zarr(v3_store, 0)
    with pytest.raises(ValueError):
        readers._inspect_zarr_metadata(v3_store)

    v2_store = tmp_path / "bad_v2.ome.zarr"
    _write_v2_group(v2_store, attrs, child_path=None)
    with pytest.raises(ValueError):
        readers._open_pure_zarr(v2_store, 0)
    with pytest.raises(ValueError):
        readers._inspect_zarr_metadata(v2_store)

    # Fallback open_zarr path (with mocked `zarr` module) must also reject bad_ds_path.
    fake_zarr = types.ModuleType("zarr")

    class _FakeRoot:
        def __init__(self) -> None:
            self.attrs = attrs

        def __getitem__(self, key: str) -> np.ndarray:
            raise AssertionError(f"must not index root[{key!r}]")

    fake_zarr.open = lambda *_a, **_kw: _FakeRoot()  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zarr", fake_zarr)
    dummy_store = tmp_path / "fallback.ome.zarr"
    dummy_store.mkdir()
    with pytest.raises(ValueError):
        readers.open_zarr(dummy_store, level=0)


@pytest.mark.parametrize("good_ds_path", ["0", "1", "s0/data"])
def test_ngff_safe_relative_dataset_paths_allowed(
    tmp_path: pathlib.Path, good_ds_path: str
) -> None:
    attrs = {
        "multiscales": [
            {
                "axes": [{"name": "y"}, {"name": "x"}],
                "datasets": [{"path": good_ds_path}],
            }
        ]
    }
    v3_store = tmp_path / f"ok_v3_{good_ds_path.replace('/', '_')}.ome.zarr"
    _write_v3_group(v3_store, attrs, child_path=good_ds_path)
    imp3 = readers._open_pure_zarr(v3_store, 0)
    assert imp3 is not None and imp3.width == 4 and imp3.height == 4
    meta3 = readers._inspect_zarr_metadata(v3_store)
    assert meta3["shape"] == [4, 4]

    v2_store = tmp_path / f"ok_v2_{good_ds_path.replace('/', '_')}.ome.zarr"
    _write_v2_group(v2_store, attrs, child_path=good_ds_path)
    imp2 = readers._open_pure_zarr(v2_store, 0)
    assert imp2 is not None and imp2.width == 4 and imp2.height == 4
    meta2 = readers._inspect_zarr_metadata(v2_store)
    assert meta2["shape"] == [4, 4]


# ---------------------------------------------------------------------------
# 7. writers.py & zarr_writer.py
# ---------------------------------------------------------------------------


def test_writers_and_zarr_writer_nonfinite_cal_bool_and_mkdir_order(
    tmp_path: pathlib.Path,
) -> None:
    imp = api.from_numpy(np.zeros((4, 4), dtype=np.uint8))
    imp.set_calibration(
        Calibration(
            pixel_width=float("inf"),
            pixel_height=float("nan"),
            pixel_depth=float("inf"),
            frame_interval=float("nan"),
            unit="µm",
        )
    )
    ome_meta = writers._build_ome_metadata(imp, "YX")
    for key in ("PhysicalSizeX", "PhysicalSizeY", "PhysicalSizeZ", "TimeIncrement"):
        assert key not in ome_meta

    ngff_ms, _ = zarr_writer.build_ome_ngff_metadata(imp, levels=1)
    assert ngff_ms["datasets"][0]["coordinateTransformations"][0]["scale"] == [1.0, 1.0]

    # Validation failure must NOT create missing parent directories.
    bad_out = tmp_path / "never_created" / "sub" / "bad.ome.tif"
    with pytest.raises(ValueError):
        writers.save_ome_tiff(imp, bad_out, channel_names=["A", "B"])
    assert not bad_out.parent.exists()

    # Valid save creates missing parent directories.
    good_out = tmp_path / "created" / "nested" / "ok.ome.tif"
    writers.save_ome_tiff(imp, good_out)
    assert good_out.is_file()

    # bool / np.bool_ rejections
    with pytest.raises(ValueError):
        writers.set_channel_display(imp, 0, display_range=(np.bool_(False), 10.0))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        zarr_writer.build_ome_ngff_metadata(imp, levels=True)
    with pytest.raises(ValueError):
        zarr_writer.build_ome_ngff_metadata(imp, levels=np.bool_(True))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        zarr_writer.build_ome_ngff_metadata(imp, zarr_format=np.bool_(True))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        zarr_writer.save_ome_zarr(imp, tmp_path / "x.ome.zarr", pyramid_levels=True)
    with pytest.raises(ValueError):
        zarr_writer.save_ome_zarr(imp, tmp_path / "x.ome.zarr", levels=np.bool_(True))  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 8. batch.py
# ---------------------------------------------------------------------------


def test_batch_bool_options_and_no_stale_results_on_error(tmp_path: pathlib.Path) -> None:
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    for name in ("a_good.tif", "b_fail.tif"):
        tifffile.imwrite(str(in_dir / name), np.full((6, 6), 42, dtype=np.uint8))

    with pytest.raises(ValueError):
        batch.run_batch_folder(in_dir, eval_code=";", pyramid_levels=True)
    with pytest.raises(ValueError):
        batch.run_batch_folder(in_dir, eval_code=";", zarr_format=np.bool_(True))  # type: ignore[arg-type]

    # Second file writes a ResultsTable row then throws; that stale row must NOT be harvested.
    script = tmp_path / "measure_then_fail.py"
    script.write_text(
        "from pyfiji.ij1 import analyzer\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = WindowManager.current_image\n"
        "rt = analyzer.get_results_table()\n"
        "rt.increment_counter()\n"
        "rt.add_value('Val', 123.0)\n"
        "if 'b_fail' in imp.title:\n"
        "    raise RuntimeError('boom')\n",
        encoding="utf-8",
    )
    csv_path = tmp_path / "results.csv"
    summary = batch.run_batch_folder(
        in_dir,
        script_path=script,
        collect_results=True,
        results_csv_path=csv_path,
    )
    assert summary["succeeded"] == 1
    assert summary["failed"] == 1
    assert len(summary["aggregated_results"]) == 1
    assert summary["aggregated_results"][0]["file"] == "a_good.tif"
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1
    assert rows[0]["file"] == "a_good.tif"


# ---------------------------------------------------------------------------
# 9. scripting.ShimGenericDialog
# ---------------------------------------------------------------------------


def test_shim_generic_dialog_was_canceled_and_was_oked() -> None:
    gd = GenericDialog("Test")
    shim = scripting.ShimGenericDialog(gd)

    assert shim.wasCanceled() is False
    assert shim.wasOKed() is False

    gd.was_oked = True
    assert shim.wasOKed() is True

    gd_macro = GenericDialog("MacroTest")
    gd_macro.macro = True
    assert scripting.ShimGenericDialog(gd_macro).wasOKed() is True

    gd_cancel = GenericDialog("CancelTest")
    gd_cancel.was_canceled = True
    shim_cancel = scripting.ShimGenericDialog(gd_cancel)
    macro.reset_abort()
    try:
        assert shim_cancel.wasCanceled() is True
        assert macro.aborted() is True
    finally:
        macro.reset_abort()
