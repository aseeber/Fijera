"""Comprehensive tests for Layer-B Python ecosystem interop helpers in `pyfiji.api`."""
from __future__ import annotations

import builtins
import inspect
import subprocess
import sys
import types
from typing import Any

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ij1 import roi as roi_module, roi_manager
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_session():
    WindowManager.reset()
    roi_manager.reset_statics()
    try:
        yield
    finally:
        WindowManager.reset()
        roi_manager.reset_statics()


def _install_mock_xarray(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    """Install a lightweight pure-Python mock `xarray` module for testing without xarray installed."""
    mod = types.ModuleType("xarray")

    class MockDataArray:
        def __init__(
            self,
            data: Any,
            coords: dict[str, Any] | None = None,
            dims: tuple[str, ...] | list[str] | None = None,
            name: str | None = None,
            attrs: dict[str, Any] | None = None,
        ) -> None:
            self.values = np.asarray(data)
            self.data = self.values
            self.dims = tuple(dims) if dims is not None else tuple(
                f"dim_{i}" for i in range(self.values.ndim)
            )
            self.coords = dict(coords) if coords is not None else {}
            self.name = name
            self.attrs = dict(attrs) if attrs is not None else {}

        @property
        def shape(self) -> tuple[int, ...]:
            return self.values.shape

        @property
        def dtype(self) -> np.dtype:
            return self.values.dtype

    mod.DataArray = MockDataArray  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "xarray", mod)
    return mod


# ---------------------------------------------------------------------------
# 1. __all__ & display-free guarantee
# ---------------------------------------------------------------------------
def test_api_all_exports_and_display_free_import() -> None:
    # 169 -> 215 in batch/tiers-1-3 (+46 Tier 1-3 public API exports); 215 -> 216 in batch/scale-perf-capabilities (+apply_tiled); 216 -> 231 in wave1/api-io-formats (+15 curated ext/ exports); 231 -> 233 in wave2/ij-figures-prov (+build_figure_svg, +export_figure); 233 -> 241 in wave3/api-export-polish (+8 Wave 3 exports).
    assert len(api.__all__) == len(_PUBLIC_SIGNATURES) == 247
    assert set(api.__all__) == _PUBLIC_SIGNATURES.keys()
    for name, expected in _PUBLIC_SIGNATURES.items():
        assert str(inspect.signature(getattr(api, name))) == expected, name

    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import pyfiji.api, sys; "
            "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
            "assert not qt, f'Unexpected PySide6: {qt}'",
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 2. get_calibration & set_calibration
# ---------------------------------------------------------------------------
def test_get_and_set_calibration_across_shapes_and_units() -> None:
    # 2D grayscale
    imp_2d = api.from_numpy(np.zeros((10, 12), dtype=np.uint8), title="plane")
    cal_default = api.get_calibration(imp_2d)
    assert cal_default == {
        "pixel_width": 1.0,
        "pixel_height": 1.0,
        "pixel_depth": 1.0,
        "frame_interval": 0.0,
        "unit": "pixel",
        "time_unit": "sec",
        "axes": "YX",
        "scale": (1.0, 1.0),
        "channel_names": ["Channel 1"],
    }

    # Update partial fields via set_calibration; unspecified fields are preserved.
    returned = api.set_calibration(imp_2d, pixel_width=0.325, pixel_height=0.325, unit="um")
    assert returned is imp_2d
    cal_2d = api.get_calibration(imp_2d)
    assert cal_2d["pixel_width"] == pytest.approx(0.325)
    assert cal_2d["pixel_height"] == pytest.approx(0.325)
    assert cal_2d["pixel_depth"] == pytest.approx(1.0)
    assert cal_2d["unit"] == "µm"
    assert cal_2d["axes"] == "YX"
    assert cal_2d["scale"] == pytest.approx((0.325, 0.325))

    # Z-stack -> ZYX
    imp_z = api.from_numpy(np.zeros((4, 8, 10), dtype=np.uint16), title="zstack")
    api.set_calibration(imp_z, pixel_width=0.2, pixel_height=0.25, pixel_depth=1.5, unit="µm")
    cal_z = api.get_calibration(imp_z)
    assert cal_z["axes"] == "ZYX"
    assert cal_z["scale"] == pytest.approx((1.5, 0.25, 0.2))

    # T-stack -> TYX
    imp_t = api.from_numpy(np.zeros((5, 8, 10), dtype=np.uint8), title="tstack")
    imp_t.set_dimensions(1, 1, 5)
    api.set_calibration(imp_t, pixel_width=0.5, pixel_height=0.5, frame_interval=2.0, time_unit="min")
    cal_t = api.get_calibration(imp_t)
    assert cal_t["axes"] == "TYX"
    assert cal_t["time_unit"] == "min"
    assert cal_t["scale"] == pytest.approx((2.0, 0.5, 0.5))

    # C-stack -> CYX
    imp_c = api.from_numpy(np.zeros((3, 8, 10), dtype=np.uint16), title="cstack")
    imp_c.set_dimensions(3, 1, 1)
    api.set_calibration(imp_c, pixel_width=0.4, pixel_height=0.4, channel_names=["DAPI", "GFP", "RFP"])
    cal_c = api.get_calibration(imp_c)
    assert cal_c["axes"] == "CYX"
    assert cal_c["scale"] == pytest.approx((1.0, 0.4, 0.4))
    assert cal_c["channel_names"] == ["DAPI", "GFP", "RFP"]

    # 5D hyperstack -> TZCYX
    imp_5d = api.from_numpy(np.zeros((2, 3, 2, 8, 10), dtype=np.float32), title="hyper")
    api.set_calibration(
        imp_5d,
        pixel_width=0.1,
        pixel_height=0.2,
        pixel_depth=0.5,
        frame_interval=3.0,
        unit="µm",
        time_unit="s",
        channel_names=["C1", "C2"],
    )
    cal_5d = api.get_calibration(imp_5d)
    assert cal_5d["axes"] == "TZCYX"
    assert cal_5d["scale"] == pytest.approx((3.0, 0.5, 1.0, 0.2, 0.1))
    assert cal_5d["channel_names"] == ["C1", "C2"]

    # 2D RGB -> YXS
    imp_rgb = api.from_numpy(np.zeros((8, 10, 3), dtype=np.uint8), title="rgb", rgb=True)
    api.set_calibration(imp_rgb, pixel_width=0.6, pixel_height=0.7, unit="mm")
    cal_rgb = api.get_calibration(imp_rgb)
    assert cal_rgb["axes"] == "YXS"
    assert cal_rgb["scale"] == pytest.approx((0.7, 0.6, 1.0))


@pytest.mark.parametrize("rgb", [False, True])
def test_strided_hyperstack_calibration_survives_interop(monkeypatch, rgb):
    _install_mock_xarray(monkeypatch)
    fields = {
        "pixel_width": 0.25,
        "pixel_height": 0.5,
        "pixel_depth": 2.5,
        "unit": "mm",
        "frame_interval": 7.5,
        "time_unit": "min",
    }
    shape = (2, 3, 2, 4, 5, 3) if rgb else (2, 3, 2, 4, 5)
    raw = np.arange(np.prod(shape)).astype(np.uint8).reshape(shape)[::-1, :, :, ::-1]
    imp = api.from_numpy(raw, rgb=rgb, calibration=Calibration(**fields))
    api.set_calibration(imp, channel_names=["first", "second"])
    data, kwargs, _ = api.to_napari_layer(imp, hyperstack=True)
    assert "translate" not in kwargs
    da = api.to_xarray(imp)
    assert kwargs["scale"] == (7.5, 2.5, 1.0, 0.5, 0.25)
    assert np.shares_memory(data, imp.planes.array)
    assert np.shares_memory(da.values, imp.planes.array)
    np.testing.assert_array_equal(da.coords["T"], [0, 7.5])
    np.testing.assert_array_equal(da.coords["Z"], [0, 2.5, 5])
    for image in (imp, api.from_napari_layer(data, kwargs), api.from_xarray(da)):
        info = api.get_calibration(image)
        assert {key: info[key] for key in fields} == fields
        assert info["channel_names"] == ["first", "second"]
        assert info["axes"] == ("TZCYXS" if rgb else "TZCYX")
        np.testing.assert_array_equal(api.to_numpy(image, hyperstack=True), raw)

    api.set_calibration(imp, origin=(2, -3, 1.25))
    data, kwargs, _ = api.to_napari_layer(imp, hyperstack=True)
    assert kwargs["translate"] == (0, -3.125, 0, 1.5, -0.5)
    cal = api.from_napari_layer(data, kwargs).calibration
    assert (cal.x_origin, cal.y_origin, cal.z_origin) == (2, -3, 1.25)


def test_calibration_edge_cases_and_validation() -> None:
    imp = api.from_numpy(np.zeros((1, 1, 2, 6, 6), dtype=np.uint8), title="labels")
    imp.slice_labels = ["Hoechst", "Alexa488"]
    assert api.get_calibration(imp)["channel_names"] == ["Hoechst", "Alexa488"]

    # Clear calibration to None and confirm get_calibration / set_calibration recover cleanly.
    imp.set_calibration(None)
    assert api.get_calibration(imp)["unit"] == "pixel"
    api.set_calibration(imp, pixel_width=0.5)
    assert imp.calibration is not None
    assert imp.calibration.pixel_width == pytest.approx(0.5)

    # Wrong channel count raises ValueError; empty clears OME.ChannelNames.
    with pytest.raises(ValueError, match="channel_names has 3 entries"):
        api.set_calibration(imp, channel_names=["A", "B", "C"])
    api.set_calibration(imp, channel_names=["DAPI", "FITC"])
    assert api.get_calibration(imp)["channel_names"] == ["DAPI", "FITC"]
    api.set_calibration(imp, channel_names=[])
    assert imp.get_prop("OME.ChannelNames") is None


# ---------------------------------------------------------------------------
# 3. labels_to_rois & rois_to_labels
# ---------------------------------------------------------------------------
def test_labels_to_rois_and_rois_to_labels_round_trip() -> None:
    shape = (24, 30)
    labels = np.zeros(shape, dtype=np.int32)
    # Object 1: rectangle
    labels[2:7, 3:9] = 1
    # Object 2 (non-contiguous ID 4): ring with hole
    labels[10:20, 12:24] = 4
    labels[13:17, 15:21] = 0

    rois = api.labels_to_rois(labels)
    assert len(rois) == 2
    assert [r.name for r in rois] == ["label-1", "label-4"]
    assert rois[0].bounds_rect() == (3, 2, 6, 5)
    assert rois[1].type == roi_module.COMPOSITE

    reconstructed = api.rois_to_labels(rois, shape)
    assert reconstructed.dtype == np.int32
    assert reconstructed.shape == shape
    assert np.array_equal(reconstructed == 1, labels == 1)
    assert np.array_equal(reconstructed == 2, labels == 4)
    assert np.all(reconstructed[labels == 0] == 0)


def test_labels_to_rois_add_to_manager_and_validation() -> None:
    labels = np.zeros((16, 16), dtype=np.uint16)
    labels[2:5, 2:5] = 1
    labels[9:13, 8:12] = 2

    rois = api.labels_to_rois(labels, add_to_manager=True)
    assert len(rois) == 2
    rm = roi_manager.get_instance()
    assert rm is not None
    assert rm.window is None  # Strictly headless: never creates/shows a Qt window.
    assert rm.get_count() == 2
    assert rm.list_model == ["label-1", "label-2"]
    assert [r.name for r in rm.get_rois_as_array()] == ["label-1", "label-2"]

    # Empty / all-zero labels -> empty list
    assert api.labels_to_rois(np.zeros((8, 8), dtype=np.int32)) == []

    # Invalid inputs
    with pytest.raises(ValueError, match="2-D"):
        api.labels_to_rois(np.zeros((2, 4, 4), dtype=np.int32))
    with pytest.raises(ValueError, match="integer dtype"):
        api.labels_to_rois(np.zeros((4, 4), dtype=np.float32))
    with pytest.raises(ValueError, match="integer dtype"):
        api.labels_to_rois(np.zeros((4, 4), dtype=bool))
    with pytest.raises(ValueError, match="2-tuple"):
        api.rois_to_labels([], (4, 5, 6))  # type: ignore[arg-type]


def test_rois_to_labels_handles_mixed_roi_types_and_none() -> None:
    r1 = Roi(x=1, y=1, width=4, height=3, type=roi_module.RECTANGLE)
    r2 = Roi(x=8, y=5, width=6, height=6, type=roi_module.OVAL)
    out = api.rois_to_labels([r1, None, r2], (14, 16))
    assert out.dtype == np.int32
    assert np.all(out[1:4, 1:5] == 1)
    assert np.any(out == 3)
    assert not np.any(out == 2)


# ---------------------------------------------------------------------------
# 4. to_napari_layer & from_napari_layer
# ---------------------------------------------------------------------------
def test_napari_layer_round_trip_2d_rgb_and_hyperstack() -> None:
    # 1. 2D 16-bit image with explicit contrast limits & calibration
    raw16 = np.arange(8 * 10, dtype=np.uint16).reshape(8, 10) * 10
    imp16 = api.from_numpy(raw16, title="nuclei")
    api.set_calibration(imp16, pixel_width=0.25, pixel_height=0.35, unit="µm")
    imp16.set_display_range(50, 700)

    data, kwargs, layer_type = api.to_napari_layer(imp16)
    assert layer_type == "image"
    assert np.array_equal(data, raw16)
    assert kwargs["name"] == "nuclei"
    assert kwargs["rgb"] is False
    assert kwargs["scale"] == pytest.approx((0.35, 0.25))
    assert kwargs["contrast_limits"] == pytest.approx((50.0, 700.0))
    assert "channel_axis" not in kwargs
    assert kwargs["metadata"]["unit"] == "µm"
    assert kwargs["metadata"]["channel_names"] == ["Channel 1"]

    imp16_back = api.from_napari_layer(data, kwargs)
    assert imp16_back.title == "nuclei"
    assert imp16_back.image_type == GRAY16
    assert imp16_back.calibration.pixel_width == pytest.approx(0.25)
    assert imp16_back.calibration.pixel_height == pytest.approx(0.35)
    assert imp16_back.calibration.unit == "µm"
    assert imp16_back.display_range() == pytest.approx((50.0, 700.0))

    # 2. 2D RGB: scale excludes trailing RGB axis
    rgb = np.zeros((6, 9, 3), dtype=np.uint8)
    rgb[..., 0] = 40
    rgb[..., 1] = 180
    imp_rgb = api.from_numpy(rgb, title="histology", rgb=True)
    api.set_calibration(imp_rgb, pixel_width=0.5, pixel_height=0.5, unit="mm")

    rgb_data, rgb_kwargs, rgb_type = api.to_napari_layer(imp_rgb)
    assert rgb_type == "image"
    assert rgb_data.shape == (6, 9, 3)
    assert rgb_kwargs["rgb"] is True
    assert rgb_kwargs["scale"] == pytest.approx((0.5, 0.5))
    assert len(rgb_kwargs["scale"]) == rgb_data.ndim - 1
    assert "channel_axis" not in rgb_kwargs

    imp_rgb_back = api.from_napari_layer(rgb_data, rgb_kwargs)
    assert imp_rgb_back.image_type == COLOR_RGB
    assert np.array_equal(api.to_numpy(imp_rgb_back), rgb)
    assert imp_rgb_back.calibration.unit == "mm"

    # 3. Multi-channel stack (C=3, H, W) -> channel_axis=0
    c_stack = np.arange(3 * 6 * 8, dtype=np.uint8).reshape(3, 6, 8)
    imp_c = api.from_numpy(c_stack, title="cstack")
    imp_c.set_dimensions(3, 1, 1)
    api.set_calibration(imp_c, pixel_width=0.4, pixel_height=0.4, channel_names=["R", "G", "B"])
    c_data, c_kwargs, _ = api.to_napari_layer(imp_c)
    assert c_data.shape == (3, 6, 8)
    assert c_kwargs["channel_axis"] == 0
    assert c_kwargs["scale"] == pytest.approx((1.0, 0.4, 0.4))

    imp_c_back = api.from_napari_layer(c_data, c_kwargs)
    assert (imp_c_back.n_channels, imp_c_back.n_slices, imp_c_back.n_frames) == (3, 1, 1)
    assert api.get_calibration(imp_c_back)["channel_names"] == ["R", "G", "B"]

    # 4. 5D hyperstack -> hyperstack=True has channel_axis=2 & 5-tuple scale; hyperstack=False flattens
    hyper = np.arange(2 * 3 * 2 * 6 * 8, dtype=np.float32).reshape(2, 3, 2, 6, 8)
    imp_h = api.from_numpy(hyper, title="hyper5d")
    api.set_calibration(
        imp_h,
        pixel_width=0.2,
        pixel_height=0.2,
        pixel_depth=1.0,
        frame_interval=5.0,
        unit="µm",
        time_unit="s",
        channel_names=["DAPI", "GFP"],
    )
    h_data, h_kwargs, _ = api.to_napari_layer(imp_h, hyperstack=True)
    assert h_data.shape == (2, 3, 2, 6, 8)
    assert h_kwargs["channel_axis"] == 2
    assert h_kwargs["scale"] == pytest.approx((5.0, 1.0, 1.0, 0.2, 0.2))

    imp_h_back = api.from_napari_layer(h_data, h_kwargs)
    assert (imp_h_back.n_frames, imp_h_back.n_slices, imp_h_back.n_channels) == (2, 3, 2)
    assert np.array_equal(api.to_numpy(imp_h_back, hyperstack=True), hyper)
    assert api.get_calibration(imp_h_back)["frame_interval"] == pytest.approx(5.0)
    assert api.get_calibration(imp_h_back)["channel_names"] == ["DAPI", "GFP"]

    flat_data, flat_kwargs, _ = api.to_napari_layer(imp_h, hyperstack=False)
    assert flat_data.shape == (12, 6, 8)
    assert len(flat_kwargs["scale"]) == 3
    assert "channel_axis" not in flat_kwargs


def test_napari_layer_constant_image_omits_contrast_limits_and_flat_metadata() -> None:
    imp_const = api.from_numpy(np.zeros((6, 6), dtype=np.float32), title="const")
    _, kwargs, _ = api.to_napari_layer(imp_const)
    assert "contrast_limits" not in kwargs

    # Flat metadata dict + explicit title override + 4D (Z, C, Y, X)
    vol_4d = np.ones((3, 2, 6, 8), dtype=np.uint16)
    imp_4d = api.from_napari_layer(
        vol_4d,
        {
            "name": "ignored",
            "scale": (1.25, 1.0, 0.3, 0.3),
            "channel_axis": 1,
            "unit": "µm",
            "channel_names": ["Ch1", "Ch2"],
        },
        title="explicit_title",
    )
    assert imp_4d.title == "explicit_title"
    assert (imp_4d.n_frames, imp_4d.n_slices, imp_4d.n_channels) == (1, 3, 2)
    assert imp_4d.calibration.pixel_depth == pytest.approx(1.25)
    assert imp_4d.calibration.pixel_width == pytest.approx(0.3)
    assert api.get_calibration(imp_4d)["channel_names"] == ["Ch1", "Ch2"]


# ---------------------------------------------------------------------------
# 5. to_xarray & from_xarray (missing-package error + mock xarray round-trip)
# ---------------------------------------------------------------------------
def test_xarray_missing_raises_actionable_import_error(monkeypatch: pytest.MonkeyPatch) -> None:
    real_import = builtins.__import__

    def _block_xarray(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "xarray" or name.startswith("xarray."):
            raise ImportError("No module named 'xarray'")
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(sys.modules, "xarray", raising=False)
    monkeypatch.setattr(builtins, "__import__", _block_xarray)

    imp = api.from_numpy(np.zeros((4, 4), dtype=np.uint8), title="no_xr")
    with pytest.raises(ImportError, match="pip install xarray"):
        api.to_xarray(imp)
    with pytest.raises(ImportError, match="pip install xarray"):
        api.from_xarray(object())


def test_to_xarray_and_from_xarray_round_trip_with_mock_xarray(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    xr = _install_mock_xarray(monkeypatch)

    # 1. 5D hyperstack
    cube = np.arange(2 * 3 * 2 * 4 * 5, dtype=np.uint16).reshape(2, 3, 2, 4, 5)
    imp = api.from_numpy(cube, title="xr_hyper")
    api.set_calibration(
        imp,
        pixel_width=0.5,
        pixel_height=0.25,
        pixel_depth=2.0,
        frame_interval=10.0,
        unit="µm",
        time_unit="s",
        channel_names=["DAPI", "GFP"],
    )

    da = api.to_xarray(imp, hyperstack=True)
    assert da.dims == ("T", "Z", "C", "Y", "X")
    assert da.shape == (2, 3, 2, 4, 5)
    assert np.allclose(da.coords["T"], [0.0, 10.0])
    assert np.allclose(da.coords["Z"], [0.0, 2.0, 4.0])
    assert da.coords["C"] == ["DAPI", "GFP"]
    assert np.allclose(da.coords["Y"], [0.0, 0.25, 0.5, 0.75])
    assert np.allclose(da.coords["X"], [0.0, 0.5, 1.0, 1.5, 2.0])
    assert da.attrs["unit"] == "µm"
    assert da.attrs["time_unit"] == "s"
    assert da.attrs["title"] == "xr_hyper"
    assert "pyfiji_calibration" in da.attrs

    imp_back = api.from_xarray(da)
    assert imp_back.title == "xr_hyper"
    assert imp_back.image_type == GRAY16
    assert np.array_equal(api.to_numpy(imp_back, hyperstack=True), cube)
    cal_back = api.get_calibration(imp_back)
    assert cal_back["pixel_width"] == pytest.approx(0.5)
    assert cal_back["pixel_height"] == pytest.approx(0.25)
    assert cal_back["pixel_depth"] == pytest.approx(2.0)
    assert cal_back["frame_interval"] == pytest.approx(10.0)
    assert cal_back["unit"] == "µm"
    assert cal_back["time_unit"] == "s"
    assert cal_back["channel_names"] == ["DAPI", "GFP"]

    # 2. Squeezed 2D (hyperstack=False) and 2D RGB
    imp_2d = api.from_numpy(np.arange(12, dtype=np.float32).reshape(3, 4), title="plane2d")
    api.set_calibration(imp_2d, pixel_width=0.1, pixel_height=0.2, unit="mm")
    da_2d = api.to_xarray(imp_2d, hyperstack=False)
    assert da_2d.dims == ("Y", "X")
    assert da_2d.shape == (3, 4)
    imp_2d_back = api.from_xarray(da_2d, title="renamed")
    assert imp_2d_back.title == "renamed"
    assert imp_2d_back.image_type == GRAY32
    assert np.allclose(api.to_numpy(imp_2d_back), api.to_numpy(imp_2d))
    assert imp_2d_back.calibration.unit == "mm"

    rgb = np.full((4, 5, 3), 77, dtype=np.uint8)
    imp_rgb = api.from_numpy(rgb, title="rgb_xr", rgb=True)
    da_rgb = api.to_xarray(imp_rgb, hyperstack=False)
    assert da_rgb.dims == ("Y", "X", "S")
    assert da_rgb.coords["S"] == ["R", "G", "B"]
    imp_rgb_back = api.from_xarray(da_rgb)
    assert imp_rgb_back.image_type == COLOR_RGB
    assert np.array_equal(api.to_numpy(imp_rgb_back), rgb)

    # 3. External DataArray with transposed dims & coordinate-only calibration (no pyfiji_calibration)
    ext_da = xr.DataArray(
        np.arange(3 * 4 * 2, dtype=np.uint8).reshape(3, 4, 2),
        dims=("Y", "X", "C"),
        coords={
            "Y": np.array([0.0, 0.5, 1.0]),
            "X": np.array([0.0, 0.25, 0.5, 0.75]),
            "C": ["Cy3", "Cy5"],
        },
        attrs={"unit": "µm"},
        name="external_da",
    )
    ext_imp = api.from_xarray(ext_da)
    assert ext_imp.title == "external_da"
    assert (ext_imp.n_frames, ext_imp.n_slices, ext_imp.n_channels, ext_imp.height, ext_imp.width) == (
        1,
        1,
        2,
        3,
        4,
    )
    assert ext_imp.calibration.pixel_height == pytest.approx(0.5)
    assert ext_imp.calibration.pixel_width == pytest.approx(0.25)
    assert api.get_calibration(ext_imp)["channel_names"] == ["Cy3", "Cy5"]

    # 4. Invalid dims raise ValueError
    bad_da = xr.DataArray(np.zeros((2, 3), dtype=np.uint8), dims=("A", "B"))
    with pytest.raises(ValueError, match="Unsupported xarray dimensions"):
        api.from_xarray(bad_da)


# Public API at batch/boost-waves-1-4 (247 exports). Keep the baseline independent of the module under test.
# Each value is str(inspect.signature(...)), including defaults and annotations.
_PUBLIC_SIGNATURES = {
    "OpticalQCResult": "(fwhm_xy: 'tuple[float, float]', fwhm_z: 'float | None', asymmetry: 'float', tilt_deg: 'float', abbe_lateral_expected: 'float', abbe_axial_expected: 'float | None', abbe_ratio_xy: 'float', abbe_ratio_z: 'float | None', n_beads: 'int', psf: 'np.ndarray', unit: 'str') -> None",
    "ProvenanceRecorder": "(title: 'str' = 'Fijera Analysis', *, steps: 'Iterable[str | Mapping[str, Any]] | None' = None, report_path: 'str | os.PathLike[str] | None' = None, methods_path: 'str | os.PathLike[str] | None' = None, clock: 'Callable[[], datetime.datetime] | None' = None) -> 'None'",
    "active_image": "() -> 'ImagePlus | None'",
    "airy_psf": "(shape: 'tuple[int, ...]', *, wavelength_nm: 'float' = 520.0, na: 'float' = 1.4, pixel_size_nm: 'float' = 65.0, z_step_nm: 'float | None' = None, ri: 'float' = 1.515) -> 'np.ndarray'",
    "analyze_morphology_3d": "(labels: 'np.ndarray | ImagePlus', intensity: 'np.ndarray | ImagePlus | None' = None, *, voxel_size: 'tuple[float, ...] | list[float] | None' = None)",
    "analyze_objects_3d": "(mask: 'ImagePlus | np.ndarray', intensity: 'ImagePlus | np.ndarray | None' = None, *, watershed: 'bool' = False, min_distance: 'float' = 2.0, connectivity: 'int | None' = None, spacing: 'tuple[float, ...] | None' = None, unit: 'str | None' = None, origin: 'tuple[float, ...] | None' = None, is_labels: 'bool' = False, show: 'bool' = False) -> 'tuple[np.ndarray, list[dict[str, Any]]]'",
    "analyze_skeleton": "(skeleton_mask: 'np.ndarray | ImagePlus', *, pixel_size: 'float' = 1.0, voxel_size: 'tuple[float, float, float] | None' = None)",
    "anisotropic_diffusion_2d": "(image: 'np.ndarray | ImagePlus', *, n_iter: 'int' = 15, kappa: 'float' = 20.0, gamma: 'float' = 0.15, option: 'int' = 1) -> 'np.ndarray | ImagePlus'",
    "anisotropy_mil": "(mask: 'np.ndarray | ImagePlus', *, spacing: 'tuple[float, ...] | list[float] | float | None' = None, n_orientations: 'int' = 26) -> 'dict[str, Any]'",
    "anscombe_denoise": "(image: 'np.ndarray | ImagePlus', *, gain: 'float' = 1.0, read_noise: 'float' = 0.0, baseline: 'float' = 0.0, method: 'str' = 'nlm', h: 'float' = 1.0, sigma_spatial: 'float' = 1.5) -> 'np.ndarray | ImagePlus'",
    "apply_chromatic_correction": "(data: 'ImagePlus | np.ndarray | Sequence[Any]', transform: 'Mapping[str, Any]', *, channels: 'Sequence[int] | None' = None) -> 'Any'",
    "apply_shift": "(arr: 'np.ndarray | ImagePlus', shift: 'tuple[float, ...]', border_mode: 'str' = 'constant', fill_value: 'float' = 0.0) -> 'np.ndarray'",
    "apply_tiled": "(image: 'np.ndarray | ImagePlus', fn: 'Callable[[np.ndarray], np.ndarray]', *, tile_size: 'int | Sequence[int]' = 512, overlap: 'int | Sequence[int]' = 32, blend: 'str' = 'crop', dtype: 'Any' = None, out_path: 'str | os.PathLike[str] | None' = None, zarr_format: 'int' = 2, pyramid_levels: 'int' = 1, downsample_mode: 'str' = 'mean', chunks: 'tuple[int, ...] | None' = None, shards: 'tuple[int, ...] | None' = None) -> 'np.ndarray | ImagePlus | pathlib.Path'",
    "assign_spots_to_cells": "(spots: 'Sequence[Any] | np.ndarray', cell_labels: 'ImagePlus | np.ndarray', *, nuclei_labels: 'ImagePlus | np.ndarray | None' = None, max_distance: 'float' = 0.0) -> 'list[dict[str, Any]]'",
    "atrous_decompose_2d": "(image: 'np.ndarray | ImagePlus', *, scales: 'int' = 4) -> 'tuple[list[np.ndarray], np.ndarray]'",
    "atrous_reconstruct_2d": "(details: 'Sequence[np.ndarray]', residual: 'np.ndarray') -> 'np.ndarray'",
    "azimuthal_profile": "(image: 'np.ndarray | ImagePlus', *, center: 'tuple[float, float] | None' = None, r_min: 'float' = 0.0, r_max: 'float | None' = None, n_bins: 'int' = 36, degrees: 'bool' = True) -> 'tuple[np.ndarray, np.ndarray]'",
    "bandpass_filter_2d": "(image: 'np.ndarray | ImagePlus', *, filter_large: 'float' = 40.0, filter_small: 'float' = 3.0, suppress_stripes: 'str' = 'none', tolerance_pct: 'float' = 5.0, autoscale: 'bool' = True, pad_mode: 'str' = 'reflect') -> 'np.ndarray | ImagePlus'",
    "batch_process": "(input_dir: 'str | os.PathLike[str]', *, macro_path: 'str | os.PathLike[str] | None' = None, eval_code: 'str | None' = None, script_path: 'str | os.PathLike[str] | None' = None, run_command: 'str | None' = None, macro_arg: 'str | None' = None, pattern: 'str' = '*.tif*', recursive: 'bool' = False, out_dir: 'str | os.PathLike[str] | None' = None, output_format: 'str | None' = None, pyramid_levels: 'int' = 1, zarr_format: 'int' = 2, downsample_mode: 'str' = 'mean', virtual: 'bool' = False, continue_on_error: 'bool' = True, write_summary: 'bool' = False, report_path: 'str | os.PathLike[str] | None' = None, qc_report_path: 'str | os.PathLike[str] | None' = None, dry_run: 'bool' = False, resume: 'bool' = False, collect_results: 'bool' = False, results_csv_path: 'str | os.PathLike[str] | None' = None, workers: 'int | str' = 1, max_tasks_per_child: 'int | None' = None, limit: 'int | None' = None, pipeline_path: 'str | os.PathLike[str] | None' = None, pipeline_vars: 'Mapping[str, Any] | None' = None, fn: 'Callable[..., Any] | None' = None, params: 'Mapping[str, Any] | None' = None, methods_path: 'str | os.PathLike[str] | None' = None, quarep_report_path: 'str | os.PathLike[str] | None' = None, progress: 'bool | Callable[[int, int, pathlib.Path, str], None]' = False, quiet: 'bool' = False, env_vars: 'Mapping[str, str] | None' = None) -> 'dict[str, Any]'",
    "bilateral_filter_2d": "(image: 'np.ndarray | ImagePlus', *, sigma_spatial: 'float' = 2.0, sigma_range: 'float | None' = None, radius: 'int | None' = None) -> 'np.ndarray | ImagePlus'",
    "blend_tiles": "(tiles: 'Any', positions: 'Any', *, blend: 'str' = 'linear', fill_value: 'float' = 0.0) -> 'np.ndarray'",
    "build_channel_montage": "(imp: 'ImagePlus | np.ndarray', *, include_merge: 'bool' = True, split_grayscale: 'bool' = False, layout: 'str' = 'row', gap_px: 'int' = 4, gap_color: 'tuple[int, int, int]' = (255, 255, 255), scale_bar_length: 'float | None' = None, pixel_size: 'float | None' = None, scale_bar_height_px: 'int' = 4, scale_bar_margin_px: 'int' = 12, scale_bar_color: 'tuple[int, int, int]' = (255, 255, 255), **render_kwargs: 'Any') -> 'np.ndarray'",
    "build_figure_svg": "(imp: 'ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]]', *, include_merge: 'bool' = True, split_grayscale: 'bool' = False, layout: 'str' = 'row', panel_width_px: 'int' = 256, gap_px: 'int' = 12, margin_px: 'int' = 16, background: 'str | tuple[int, int, int]' = '#ffffff', text_color: 'str | tuple[int, int, int]' = '#111111', font_family: 'str' = 'Arial, Helvetica, sans-serif', panel_labels: 'Sequence[str] | bool | None' = True, channel_titles: 'Sequence[str] | bool | None' = True, title: 'str | None' = None, scale_bar_length: 'float | None' = None, pixel_size: 'float | None' = None, scale_bar_unit: 'str | None' = None, scale_bar_color: 'str | tuple[int, int, int]' = '#ffffff', scale_bar_height_px: 'float' = 4.0, scale_bar_panel: 'int' = -1, inset_roi: 'Any | None' = None, inset_panel: 'int' = -1, inset_zoom: 'float' = 2.5, inset_color: 'str | tuple[int, int, int]' = '#ffd166', colorbar: 'bool | str' = False, colorbar_label: 'str | None' = None, colorbar_range: 'tuple[float, float] | None' = None, colorbar_color: 'str | tuple[int, int, int] | None' = None, channels: 'Sequence[int] | None' = None, colors: 'Sequence[str | tuple[int, int, int]] | None' = None, display_ranges: 'Sequence[tuple[float, float]] | None' = None, percentiles: 'tuple[float, float] | None' = None, z_projection: 'str | None' = None, slice_z: 'int' = 0, frame_t: 'int' = 0) -> 'str'",
    "build_kymograph": "(stack: 'np.ndarray | ImagePlus', points: 'Sequence[tuple[float, float]] | np.ndarray | Roi', *, line_width: 'int' = 1, step: 'float' = 1.0, summary: 'str' = 'mean', coord_order: 'str' = 'yx') -> 'np.ndarray | ImagePlus'",
    "build_plate_heatmap_svg": "(well_values: 'Mapping[str, float]', *, rows: 'int' = 8, cols: 'int' = 12, title: 'str' = 'Plate Heatmap', width: 'int' = 480, height: 'int' = 320) -> 'str'",
    "build_qc_montage": "(images: 'Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]]', *, cols: 'int | None' = None, tile_size: 'int | tuple[int, int]' = 128, pad: 'int' = 4, normalize: 'bool' = True, bg: 'int' = 24) -> 'np.ndarray'",
    "calibrate_astigmatism": "(bead_stack: 'np.ndarray | ImagePlus', z_positions: 'Sequence[float] | np.ndarray', *, sigma_psf: 'float' = 1.3, fit_radius: 'int' = 4, method: 'str' = 'lsq', threshold: 'float | None' = None, threshold_factor: 'float' = 4.0, gain: 'float' = 1.0, offset: 'float' = 0.0, z_unit: 'str' = 'nm', fit_higher_order: 'bool' = True)",
    "calibrate_chromatic_shift": "(reference_ch: 'ImagePlus | np.ndarray', moving_ch: 'ImagePlus | np.ndarray', *, model: 'str' = 'affine', threshold: 'float | None' = None, max_pair_distance: 'float' = 10.0) -> 'dict[str, Any]'",
    "clark_evans_index": "(points: 'np.ndarray', *, bounds: 'tuple[float, float, float, float]') -> 'float'",
    "classifier_from_json": "(source: 'str | pathlib.Path')",
    "classifier_to_json": "(model: 'Any', path: 'str | pathlib.Path | None' = None) -> 'str'",
    "classify_track_motion": "(track: 'Any', *, dt: 'float' = 1.0, pixel_size: 'float' = 1.0, dim: 'int' = 2) -> 'dict[str, Any]'",
    "clear_border_3d": "(labels_or_mask: 'np.ndarray | ImagePlus', *, buffer_size: 'int' = 0) -> 'np.ndarray | ImagePlus'",
    "closing_3d": "(volume: 'np.ndarray | ImagePlus', selem: 'np.ndarray | None' = None, *, radius: 'int' = 1, iterations: 'int' = 1) -> 'np.ndarray | ImagePlus'",
    "colocalize": "(ch1: 'ImagePlus | np.ndarray', ch2: 'ImagePlus | np.ndarray', *, mask: 'Any' = None, roi: 'Roi | None' = None, threshold1: 'float | None' = None, threshold2: 'float | None' = None, costes_randomizations: 'int' = 0, psf_radius: 'int | Sequence[int]' = 3, seed: 'int' = 0, joint_threshold: 'bool' = False)",
    "colocalize_by_label": "(ch1: 'ImagePlus | np.ndarray', ch2: 'ImagePlus | np.ndarray', labels: 'ImagePlus | np.ndarray', *, threshold1: 'float' = 0.0, threshold2: 'float' = 0.0) -> 'list[dict[str, Any]]'",
    "compare_conditions": "(rows: 'Sequence[Mapping[str, Any]]', *, value_col: 'str', condition_col: 'str' = 'condition', control: 'str | None' = None, replicate_col: 'str | None' = None, method: 'str' = 'welch', correction: 'str' = 'bh') -> 'list[dict[str, Any]]'",
    "compose_ortho_view": "(volume: 'np.ndarray | ImagePlus', *, position: 'tuple[int, int, int] | None' = None, gap: 'int' = 4, crosshair: 'bool' = True, isotropic: 'bool' = True, voxel_size: 'tuple[float, float, float] | None' = None, gap_value: 'float' = 0.0) -> 'np.ndarray | ImagePlus'",
    "compute_dff": "(traces: 'np.ndarray | Sequence[float]', *, method: 'str' = 'rolling_percentile', window: 'int' = 31, percentile: 'float' = 15.0, baseline_frames: 'slice | int | Sequence[int] | np.ndarray | None' = None, smooth_f0_window: 'int' = 0, eps: 'float' = 1e-09, return_zscore: 'bool' = False) -> 'dict[str, np.ndarray]'",
    "compute_fret_efficiency": "(channel_a: 'np.ndarray | ImagePlus', channel_b: 'np.ndarray | ImagePlus', *, mode: 'str' = 'acceptor_photobleaching', g_factor: 'float' = 1.0, mask: 'Any' = None, epsilon: 'float' = 1e-09) -> 'tuple[np.ndarray, dict[str, float]]'",
    "compute_fret_ratio": "(donor: 'np.ndarray | ImagePlus', acceptor: 'np.ndarray | ImagePlus', *, mask: 'Any' = None, background_donor: 'float' = 0.0, background_acceptor: 'float' = 0.0, epsilon: 'float' = 1e-09) -> 'tuple[np.ndarray, dict[str, float]]'",
    "compute_msd": "(track: 'Any', max_lag: 'int | None' = None, dt: 'float' = 1.0, pixel_size: 'float' = 1.0) -> 'tuple[np.ndarray, np.ndarray]'",
    "compute_phasor": "(stack: 'np.ndarray | ImagePlus', *, harmonic: 'int' = 1, frequency_mhz: 'float | None' = 80.0, calibration_phase_rad: 'float' = 0.0, calibration_mod: 'float' = 1.0, background: 'float | np.ndarray' = 0.0, min_intensity: 'float' = 0.0, axis: 'int' = 0)",
    "correct_bleaching": "(data: 'ImagePlus | np.ndarray', *, method: 'str' = 'exponential', offset: 'float' = 0.0, background: 'float' = 0.0, clip: 'bool' = True)",
    "correct_bleedthrough": "(donor: 'np.ndarray | ImagePlus', acceptor: 'np.ndarray | ImagePlus', fret: 'np.ndarray | ImagePlus', *, donor_bt: 'float', acceptor_bt: 'float') -> 'np.ndarray'",
    "correct_shading_basic": "(stack: 'np.ndarray | ImagePlus', *, estimate_darkfield: 'bool' = False, smoothness_flatfield: 'float | None' = None, smoothness_darkfield: 'float | None' = None, working_size: 'int' = 128, max_reweight_iter: 'int' = 10, tolerance: 'float' = 0.001, preserve_mean: 'bool' = False)",
    "correct_smlm_drift": "(emitters: 'Sequence[Any]', *, n_bins: 'int' = 5, pixel_size_hist: 'float' = 0.25, max_shift: 'float' = 10.0) -> 'tuple[list[Any], np.ndarray]'",
    "correct_z_attenuation": "(imp: 'ImagePlus | np.ndarray', *, method: 'str' = 'exponential', reference_slice: 'int' = 0) -> 'ImagePlus | np.ndarray'",
    "correlate_traces": "(traces: 'np.ndarray | Sequence[float] | Sequence[Sequence[float]]', *, max_lag: 'int' = 0, demean: 'bool' = True) -> 'dict[str, np.ndarray]'",
    "costes_significance": "(ch1: 'ImagePlus | np.ndarray', ch2: 'ImagePlus | np.ndarray', psf_radius: 'int | Sequence[int]' = 3, n_randomizations: 'int' = 50, mask: 'Any' = None, seed: 'int' = 0) -> 'float'",
    "costes_threshold": "(ch1: 'ImagePlus | np.ndarray', ch2: 'ImagePlus | np.ndarray', mask: 'Any' = None) -> 'tuple[float, float, float, float]'",
    "cytofluorogram": "(ch1: 'ImagePlus | np.ndarray', ch2: 'ImagePlus | np.ndarray', bins: 'int | tuple[int, int]' = 256, mask: 'Any' = None) -> 'tuple[np.ndarray, np.ndarray, np.ndarray]'",
    "debug_macro": "(code_or_path: 'str | os.PathLike[str]', arg: 'str' = '', *, mode: 'str | int' = 'trace', breakpoints: 'Iterable[int] | None' = None, watch: 'Iterable[str] | None' = None, commands: 'Iterable[Any] | None' = None, step_callback: 'Callable[..., Any] | None' = None, max_steps: 'int | None' = None) -> 'dict[str, Any]'",
    "deconvolve_calcium_ar1": "(traces: 'np.ndarray | Sequence[float]', *, gamma: 'float | None' = None, decay_tau_frames: 'float | None' = None, lam: 'float' = 0.1, max_iter: 'int' = 200, nonneg: 'bool' = True) -> 'tuple[np.ndarray, np.ndarray]'",
    "deconvolve_hyperstack": "(imp: 'ImagePlus', psfs: 'np.ndarray | Sequence[np.ndarray] | Mapping[int, np.ndarray]', *, method: 'str' = 'rl', iterations: 'int' = 15, balance: 'float' = 0.01, **kwargs: 'Any') -> 'ImagePlus'",
    "deconvolve_rl": "(image: 'np.ndarray | ImagePlus', psf: 'np.ndarray', *, iterations: 'int' = 15, damping: 'float' = 0.0, tv_weight: 'float' = 0.0, clip_nonneg: 'bool' = True, boundary: 'str' = 'reflect') -> 'np.ndarray | ImagePlus'",
    "deconvolve_wiener": "(image: 'np.ndarray | ImagePlus', psf: 'np.ndarray', *, balance: 'float' = 0.01, boundary: 'str' = 'reflect') -> 'np.ndarray | ImagePlus'",
    "deflicker_stack": "(data: 'ImagePlus | np.ndarray', *, mode: 'str' = 'multiplicative', smooth_window: 'int' = 5, robust: 'bool' = True) -> 'np.ndarray | ImagePlus'",
    "depth_coded_projection": "(volume: 'np.ndarray | ImagePlus', *, colormap: 'str' = 'fire', mode: 'str' = 'max') -> 'np.ndarray | ImagePlus'",
    "destripe_fourier_2d": "(image: 'np.ndarray | ImagePlus', *, angle_deg: 'float' = 0.0, sigma_perp: 'float' = 3.0, sigma_parallel: 'float' = 0.5, dc_protect: 'float' = 2.0, pad_mode: 'str' = 'reflect') -> 'np.ndarray | ImagePlus'",
    "detect_spots": "(image: 'np.ndarray | ImagePlus', *, radius: 'float' = 2.0, threshold: 'float' = 0.0, method: 'str' = 'log', subpixel: 'bool' = True, min_separation: 'float | None' = None, is_3d: 'bool' = False, channel: 'int | None' = None, use_calibration: 'bool' = True, voxel_size: 'tuple[float, float, float] | None' = None)",
    "detect_transients": "(traces: 'np.ndarray | Sequence[float]', *, onset_sigma: 'float' = 3.0, offset_sigma: 'float' = 1.0, min_duration: 'int' = 2, min_separation: 'int' = 2, frame_rate_hz: 'float' = 1.0)",
    "dicts_to_results": "(rows: 'Iterable[Mapping[str, object]]', title: 'str' = 'Results', show: 'bool' = False) -> 'ResultsTable'",
    "dilate_3d": "(volume: 'np.ndarray | ImagePlus', selem: 'np.ndarray | None' = None, *, radius: 'int' = 1, iterations: 'int' = 1) -> 'np.ndarray | ImagePlus'",
    "directionality_histogram": "(image_or_field: 'np.ndarray | ImagePlus | Any', *, n_bins: 'int' = 90, sigma: 'float' = 1.5, weight_by_coherency: 'bool' = True)",
    "distance_transform_3d": "(mask: 'ImagePlus | np.ndarray', spacing: 'tuple[float, ...] | None' = None) -> 'np.ndarray'",
    "erode_3d": "(volume: 'np.ndarray | ImagePlus', selem: 'np.ndarray | None' = None, *, radius: 'int' = 1, iterations: 'int' = 1) -> 'np.ndarray | ImagePlus'",
    "estimate_kymograph_velocities": "(kymograph: 'np.ndarray | ImagePlus', *, pixel_size: 'float' = 1.0, frame_interval: 'float' = 1.0, sigma: 'float' = 1.2, coherency_threshold: 'float' = 0.3)",
    "estimate_psf_from_beads": "(image: 'ImagePlus | np.ndarray', *, wavelength_nm: 'float' = 520.0, na: 'float' = 1.4, ri: 'float' = 1.515, bead_diameter_um: 'float' = 0.1, patch_radius: 'tuple[int, ...] | int' = 7, threshold: 'float | None' = None, pixel_size_um: 'float | None' = None, z_step_um: 'float | None' = None) -> 'OpticalQCResult'",
    "estimate_rigid_transform": "(reference: 'Any', moving: 'Any', *, angle_range: 'tuple[float, float]' = (-30.0, 30.0), angle_step: 'float' = 1.0, refine: 'bool' = True) -> 'tuple[float, float, float, np.ndarray]'",
    "estimate_shading": "(stack_or_image: 'np.ndarray | ImagePlus', *, poly_order: 'int | None' = 2, darkfield: 'np.ndarray | float | int | None' = None, percentile: 'float | None' = None) -> 'tuple[np.ndarray, np.ndarray]'",
    "estimate_shift": "(reference: 'ImagePlus | np.ndarray', moving: 'ImagePlus | np.ndarray', upsample_factor: 'int' = 10) -> 'tuple[float, ...]'",
    "estimate_stain_vectors_macenko": "(image: 'np.ndarray | ImagePlus', *, white_level: 'float' = 255.0, od_threshold: 'float' = 0.15, alpha: 'float' = 1.0) -> 'np.ndarray'",
    "euler_characteristic": "(mask: 'np.ndarray | ImagePlus', *, connectivity: 'int | None' = None) -> 'int'",
    "expand_labels": "(labels: 'ImagePlus | np.ndarray', *, distance: 'float' = 5.0, mask: 'ImagePlus | np.ndarray | None' = None) -> 'np.ndarray'",
    "export_figure": "(imp: 'ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]]', path: 'str | os.PathLike[str]', *, format: 'str | None' = None, **figure_kwargs: 'Any') -> 'pathlib.Path'",
    "export_qc_report": "(images_or_summary: 'ImagePlus | np.ndarray | Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]] | Mapping[str, Any]', output_path: 'str | os.PathLike[str]', *, title: 'str' = 'Fijera QC Report', include_montage: 'bool' = True, include_histograms: 'bool' = True, include_bids_json: 'bool' = False, images: 'Sequence[ImagePlus | np.ndarray | tuple[str, ImagePlus | np.ndarray]] | None' = None, metadata: 'Mapping[str, Any] | None' = None, plate_values: 'Mapping[str, float] | None' = None) -> 'pathlib.Path'",
    "export_report": "(path: 'str | os.PathLike[str]', *, images: 'Iterable[ImagePlus] | ImagePlus | None' = None, extra: 'Mapping[str, Any] | None' = None, clock: 'Callable[[], datetime.datetime] | None' = None) -> 'pathlib.Path'",
    "export_trackmate_xml": "(tracks: 'list[Any]', path: 'str | os.PathLike[str]', *, pixel_size: 'float' = 1.0, dt: 'float' = 1.0, space_units: 'str' = 'pixel', time_units: 'str' = 'frame') -> 'pathlib.Path'",
    "export_tracks_csv": "(tracks: 'list[Any]', path: 'str | os.PathLike[str]') -> 'pathlib.Path'",
    "extended_depth_of_field": "(stack: 'np.ndarray | ImagePlus', *, method: 'str' = 'laplacian', window_size: 'int' = 5, temperature: 'float | None' = None, smooth_height_sigma: 'float' = 1.0) -> 'tuple[np.ndarray | ImagePlus, np.ndarray]'",
    "extract_ortho_slices": "(volume: 'np.ndarray | ImagePlus', *, position: 'tuple[int, int, int] | None' = None, isotropic: 'bool' = False, voxel_size: 'tuple[float, float, float] | None' = None)",
    "extract_pixel_features_2d": "(image: 'ImagePlus | np.ndarray', *, sigmas: 'Sequence[float]' = (1.0, 2.0, 4.0), features: 'Sequence[str]' = ('gaussian', 'gradient', 'laplacian', 'dog', 'hessian', 'structure')) -> 'tuple[np.ndarray, tuple[str, ...]]'",
    "extract_pixel_features_3d": "(volume: 'ImagePlus | np.ndarray', *, sigmas: 'Sequence[float]' = (1.0, 2.0), features: 'Sequence[str]' = ('gaussian', 'gradient', 'laplacian', 'dog', 'hessian', 'structure')) -> 'tuple[np.ndarray, tuple[str, ...]]'",
    "extract_roi_traces": "(data: 'ImagePlus | np.ndarray', rois: 'Sequence[Roi] | np.ndarray', *, neuropil_radius: 'int' = 0, neuropil_gap: 'int' = 2, neuropil_factor: 'float' = 0.7, statistic: 'str' = 'mean', channel: 'int | None' = None) -> 'dict[str, np.ndarray]'",
    "fill_holes_3d": "(mask: 'np.ndarray | ImagePlus', *, connectivity: 'int' = 6) -> 'np.ndarray | ImagePlus'",
    "fit_dose_response_4pl": "(doses: 'Sequence[float] | np.ndarray', responses: 'Sequence[float] | np.ndarray') -> 'dict[str, Any]'",
    "fit_exponential_decay": "(times: 'Sequence[float] | np.ndarray', intensities: 'Sequence[float] | np.ndarray', *, components: 'int' = 1)",
    "fit_frap_recovery": "(times: 'Sequence[float] | np.ndarray', intensities: 'Sequence[float] | np.ndarray', *, pre_bleach: 'float | None' = None)",
    "fit_gaussian_emitter_2d": "(patch: 'np.ndarray', *, initial_sigma: 'float' = 1.3, method: 'str' = 'lsq', pixel_size: 'float' = 1.0, gain: 'float' = 1.0, offset: 'float' = 0.0, max_iter: 'int' = 30, frame: 'int' = 0)",
    "fit_msd": "(lags: 'np.ndarray | Sequence[float]', msd: 'np.ndarray | Sequence[float]', *, dim: 'int' = 2, max_lag_fraction: 'float' = 0.5) -> 'dict[str, Any]'",
    "flow_kinematics": "(flow: 'np.ndarray', *, pixel_size: 'float | tuple[float, float]' = 1.0, dt: 'float' = 1.0)",
    "format_citation": "(*, style: 'str' = 'bibtex', cff_path: 'str | os.PathLike[str] | None' = None) -> 'str'",
    "fourier_ring_correlation": "(source_a: 'Sequence[Any] | np.ndarray', source_b: 'Sequence[Any] | np.ndarray | None' = None, *, pixel_size: 'float' = 0.1, shape: 'tuple[int, int] | None' = None, threshold: 'float | str' = '1/7', seed: 'int' = 0)",
    "fractal_lacunarity": "(mask: 'np.ndarray | ImagePlus', *, box_sizes: 'Sequence[int] | np.ndarray | None' = None, min_box: 'int' = 2, max_box: 'int | None' = None, num_scales: 'int' = 8)",
    "frangi_vesselness": "(image: 'np.ndarray | ImagePlus', *, sigmas: 'float | Sequence[float]' = (1.0, 2.0, 3.0), alpha: 'float' = 0.5, beta: 'float' = 0.5, gamma: 'float | None' = None, black_ridges: 'bool' = False) -> 'np.ndarray | ImagePlus'",
    "from_anndata": "(adata: 'Any', *, include_spatial: 'bool' = True) -> 'list[dict[str, Any]]'",
    "from_dask": "(array: 'Any', title: 'str' = 'dask', *, axes: 'str | None' = None, calibration: 'Mapping[str, Any] | None' = None) -> 'ImagePlus'",
    "from_dataframe": "(df: 'Any', *, title: 'str' = 'Results') -> 'ResultsTable'",
    "from_napari_layer": "(data: 'Any', metadata: 'Mapping[str, Any] | None' = None, *, layer_type: 'str' = 'image', title: 'str | None' = None) -> 'Any'",
    "from_numpy": "(arr, title: 'str' = 'Untitled', *, rgb: 'bool' = False, axes: 'str | None' = None, calibration=None, channel_names: 'Sequence[str | None] | None' = None, channel_colors: 'Sequence[str | tuple[int, int, int]] | None' = None, show: 'bool' = False) -> 'ImagePlus'",
    "from_spatialdata": "(sdata: 'Any', *, image_key: 'str | None' = None, labels_key: 'str | None' = None, table_key: 'str | None' = None) -> 'dict[str, Any]'",
    "from_xarray": "(da: 'Any', *, title: 'str | None' = None) -> 'ImagePlus'",
    "gabor_filter_bank_2d": "(image: 'np.ndarray | ImagePlus', *, orientations: 'int' = 8, wavelengths: 'Sequence[float]' = (4.0, 8.0, 16.0), aspect_ratio: 'float' = 0.5, bandwidth: 'float' = 1.0) -> 'dict[str, np.ndarray]'",
    "gaussian_filter_3d": "(volume: 'np.ndarray | ImagePlus', sigma: 'float | int | tuple[float, ...] | list[float]') -> 'np.ndarray | ImagePlus'",
    "gaussian_psf": "(shape: 'tuple[int, ...]', sigma: 'float | tuple[float, ...] | list[float]') -> 'np.ndarray'",
    "generate_methods_text": "(*, images: 'Iterable[ImagePlus] | ImagePlus | None' = None, steps: 'Iterable[str | Mapping[str, Any]] | None' = None, extra: 'Mapping[str, Any] | None' = None, clock: 'Any' = None) -> 'str'",
    "geojson_to_rois": "(geojson_or_path: 'Mapping[str, Any] | str | os.PathLike[str]') -> 'list[Roi]'",
    "get_calibration": "(imp: 'ImagePlus') -> 'dict[str, Any]'",
    "glcm_features": "(image: 'ImagePlus | np.ndarray', *, distances: 'Sequence[int]' = (1,), angles: 'Sequence[float]' = (0.0, 45.0, 90.0, 135.0), levels: 'int' = 32, symmetric: 'bool' = True, mask: 'ImagePlus | np.ndarray | None' = None) -> 'dict[str, float]'",
    "import_trackmate_xml": "(path: 'str | os.PathLike[str]') -> 'tuple[list[Any], dict[str, Any]]'",
    "inspect_metadata": "(path: 'str | os.PathLike[str]') -> 'dict[str, Any]'",
    "label_objects_3d": "(mask: 'ImagePlus | np.ndarray', connectivity: 'int' = 26) -> 'tuple[np.ndarray, int]'",
    "labels_to_geojson": "(labels: 'np.ndarray | ImagePlus', *, properties: 'Mapping[int, Mapping[str, Any]] | None' = None, object_type: 'str' = 'cell', classification: 'str | Mapping[str, Any] | None' = None, simplify_tolerance: 'float' = 0.0) -> 'dict[str, Any]'",
    "labels_to_rois": "(labels: 'np.ndarray', *, add_to_manager: 'bool' = False) -> 'list[Roi]'",
    "li_icq": "(ch1: 'ImagePlus | np.ndarray', ch2: 'ImagePlus | np.ndarray', mask: 'Any' = None) -> 'float'",
    "line_profile": "(image: 'ImagePlus | np.ndarray', line: 'Roi | Sequence[tuple[float, float]]', *, line_width: 'int' = 1, step_px: 'float' = 1.0, coord_order: 'str' = 'yx', channels: 'Sequence[int] | None' = None, slice_z: 'int' = 0, frame_t: 'int' = 0, pixel_size: 'float | None' = None, unit: 'str | None' = None) -> 'dict[str, Any]'",
    "link_tracks": "(spots: 'list[Any]', *, max_distance: 'float' = 10.0, max_gap_frames: 'int' = 0, max_gap_distance: 'float | None' = None, min_track_length: 'int' = 1, allow_splits: 'bool' = False, allow_merges: 'bool' = False, max_split_distance: 'float | None' = None, max_merge_distance: 'float | None' = None, spacing: 'tuple[float, float, float] | None' = None)",
    "list_samples": "() -> 'tuple[str, ...]'",
    "list_scenes": "(path: 'str | os.PathLike[str]') -> 'list[dict[str, Any]]'",
    "load_cellpose_seg": "(path: 'str | os.PathLike[str]') -> 'dict[str, Any]'",
    "load_pipeline": "(path_or_dict: 'str | os.PathLike[str] | Mapping[str, Any]') -> 'dict[str, Any]'",
    "load_rois": "(path: 'str | os.PathLike[str]') -> 'list[Roi]'",
    "local_thickness_2d": "(mask: 'np.ndarray | ImagePlus', *, spacing: 'tuple[float, float] | list[float] | float | None' = None, min_radius: 'float' = 0.0) -> 'np.ndarray'",
    "local_thickness_3d": "(volume: 'np.ndarray | ImagePlus', *, spacing: 'tuple[float, float, float] | list[float] | float | None' = None, min_radius: 'float' = 0.0) -> 'np.ndarray'",
    "localize_emitters": "(data: 'np.ndarray | ImagePlus', *, sigma_psf: 'float' = 1.3, threshold: 'float | None' = None, threshold_factor: 'float' = 3.0, fit_radius: 'int' = 3, method: 'str' = 'lsq', pixel_size: 'float | None' = None, gain: 'float' = 1.0, offset: 'float' = 0.0) -> 'list[Any]'",
    "localize_emitters_3d": "(data: 'np.ndarray | ImagePlus', calibration: 'Any', *, sigma_psf: 'float' = 1.3, threshold: 'float | None' = None, threshold_factor: 'float' = 3.0, fit_radius: 'int' = 4, method: 'str' = 'lsq', pixel_size: 'float | None' = None, gain: 'float' = 1.0, offset: 'float' = 0.0, max_z_residual: 'float | None' = None) -> 'list[Any]'",
    "macro_to_python": "(macro_code: 'str') -> 'str'",
    "make_isotropic_3d": "(volume: 'np.ndarray | ImagePlus', *, voxel_size: 'tuple[float, float, float] | None' = None, target_voxel_size: 'float | None' = None, order: 'int' = 1) -> 'np.ndarray | ImagePlus'",
    "manders_coefficients": "(ch1: 'ImagePlus | np.ndarray', ch2: 'ImagePlus | np.ndarray', threshold1: 'float' = 0.0, threshold2: 'float' = 0.0, mask: 'Any' = None, *, joint_threshold: 'bool' = False) -> 'tuple[float, float]'",
    "mask_to_roi": "(mask) -> 'Roi | None'",
    "measure_nuc_cyto_ratio": "(signal_image: 'ImagePlus | np.ndarray', nuclei_labels: 'ImagePlus | np.ndarray', cytoplasm_labels: 'ImagePlus | np.ndarray', *, background: 'float' = 0.0) -> 'list[dict[str, float]]'",
    "measure_objects": "(image: 'ImagePlus | np.ndarray', labels: 'ImagePlus | np.ndarray', *, channels: 'Sequence[int] | None' = None, channel_names: 'Sequence[str] | None' = None, background_method: 'str | None' = None, background_radius: 'float' = 50.0, radial_shells: 'int' = 0, measure_neighbors: 'bool' = True, spacing: 'tuple[float, ...] | None' = None, as_dataframe: 'bool' = False, as_anndata: 'bool' = False) -> 'list[dict[str, Any]] | Any'",
    "measure_objects_3d": "(labels: 'np.ndarray | ImagePlus', intensity: 'np.ndarray | ImagePlus | None' = None, spacing: 'tuple[float, ...] | None' = None, unit: 'str | None' = None, origin: 'tuple[float, ...] | None' = None) -> 'list[dict[str, Any]]'",
    "measure_rois": "(image: 'ImagePlus | np.ndarray', rois_or_labels: 'Sequence[roi_module.Roi] | np.ndarray', *, channels: 'Sequence[int] | None' = None, slice_z: 'int' = 0, frame_t: 'int' = 0, pixel_size: 'tuple[float, float] | None' = None, unit: 'str | None' = None, channel_names: 'Sequence[str] | None' = None, csv_path: 'str | os.PathLike[str] | None' = None) -> 'list[dict[str, Any]]'",
    "median_filter_3d": "(volume: 'np.ndarray | ImagePlus', size: 'int | tuple[int, ...] | list[int]' = 3) -> 'np.ndarray | ImagePlus'",
    "merge_blinking_emitters": "(emitters: 'Sequence[Any]', *, max_distance: 'float' = 1.0, max_off_frames: 'int' = 1) -> 'list[Any]'",
    "merge_channels": "(channels: 'Sequence[ImagePlus | np.ndarray]', *, channel_names: 'Sequence[str | None] | None' = None, colors: 'Sequence[str | tuple[int, int, int]] | None' = None, display_ranges: 'Sequence[tuple[float, float]] | None' = None, mode: 'str' = 'composite', title: 'str' = 'Merged') -> 'ImagePlus'",
    "nearest_neighbor_distances": "(points: 'np.ndarray') -> 'np.ndarray'",
    "non_local_means_2d": "(image: 'np.ndarray | ImagePlus', *, patch_radius: 'int' = 2, search_radius: 'int' = 5, h: 'float | None' = None, sigma: 'float' = 0.0) -> 'np.ndarray | ImagePlus'",
    "normalize_color_reinhard": "(source: 'np.ndarray | ImagePlus', reference: 'np.ndarray | ImagePlus', *, mask: 'np.ndarray | ImagePlus | tuple[Any, Any] | None' = None, return_image_plus: 'bool' = False) -> 'np.ndarray | ImagePlus'",
    "normalize_stain_macenko": "(source: 'np.ndarray | ImagePlus', *, reference: 'np.ndarray | ImagePlus | None' = None, target_vectors: 'np.ndarray | Sequence[Sequence[float]] | None' = None, white_level: 'float' = 255.0, od_threshold: 'float' = 0.15, alpha: 'float' = 1.0, return_image_plus: 'bool' = False) -> 'np.ndarray | ImagePlus'",
    "object_colocalize": "(labels_a: 'ImagePlus | np.ndarray', labels_b: 'ImagePlus | np.ndarray', *, max_distance: 'float' = 5.0, n_permutations: 'int' = 0, seed: 'int' = 0, bounds: 'tuple[float, ...] | None' = None) -> 'dict[str, Any]'",
    "open_image": "(path: 'str | os.PathLike[str]', *, virtual: 'bool' = False, level: 'int' = 0, scene: 'int | str | None' = None, position: 'int | str | None' = None) -> 'ImagePlus'",
    "open_ome_zarr_labels": "(zarr_path: 'str | os.PathLike[str]', *, name: 'str | None' = None, level: 'int' = 0) -> 'tuple[np.ndarray, dict[str, Any]]'",
    "open_ome_zarr_plate": "(path: 'str | os.PathLike[str]', *, row: 'str | None' = None, column: 'str | None' = None, field: 'int | str' = 0, level: 'int' = 0) -> 'dict[str, ImagePlus] | ImagePlus'",
    "opening_3d": "(volume: 'np.ndarray | ImagePlus', selem: 'np.ndarray | None' = None, *, radius: 'int' = 1, iterations: 'int' = 1) -> 'np.ndarray | ImagePlus'",
    "optical_density_to_rgb": "(od: 'np.ndarray', *, white_level: 'float' = 255.0, dtype: 'str | np.dtype' = 'uint8') -> 'np.ndarray'",
    "optical_flow_hs": "(frame0: 'np.ndarray | ImagePlus', frame1: 'np.ndarray | ImagePlus', *, alpha: 'float' = 1.0, n_iter: 'int' = 100, tol: 'float' = 0.0001, sigma: 'float' = 1.0) -> 'np.ndarray'",
    "optical_flow_lk": "(frame0: 'np.ndarray | ImagePlus', frame1: 'np.ndarray | ImagePlus', *, window_radius: 'int' = 4, sigma: 'float' = 1.0, tau: 'float' = 0.0001) -> 'np.ndarray'",
    "optical_flow_pyramid": "(frame0: 'np.ndarray | ImagePlus', frame1: 'np.ndarray | ImagePlus', *, method: 'str' = 'lk', levels: 'int' = 3, window_radius: 'int' = 4, alpha: 'float' = 1.0, n_iter: 'int' = 50, warp_iters: 'int' = 3, sigma: 'float' = 1.0) -> 'np.ndarray'",
    "order_tiles_grid": "(tiles: 'Sequence[Any]', rows: 'int', cols: 'int', *, order: 'str' = 'row_by_row', start: 'str' = 'top_left') -> 'list[list[Any]]'",
    "parse_plate_metadata": "(paths_or_names: 'Sequence[str | os.PathLike[str]]', *, pattern: 'str | None' = None, well_map: 'Mapping[str, Mapping[str, Any]] | None' = None) -> 'list[dict[str, Any]]'",
    "pearson_r": "(ch1: 'ImagePlus | np.ndarray', ch2: 'ImagePlus | np.ndarray', mask: 'Any' = None) -> 'float'",
    "piv_flow": "(frame0: 'np.ndarray | ImagePlus', frame1: 'np.ndarray | ImagePlus', *, block_size: 'int' = 16, overlap: 'int' = 8, search_radius: 'int | None' = None, upsample: 'bool' = True)",
    "predict_object_classes": "(model: 'Any', table_or_rows: 'ResultsTable | Sequence[Mapping[str, Any]]', *, return_probabilities: 'bool' = False) -> 'np.ndarray | tuple[np.ndarray, np.ndarray]'",
    "predict_pixel_labels": "(model: 'Any', image: 'ImagePlus | np.ndarray', *, min_confidence: 'float' = 0.0) -> 'np.ndarray'",
    "predict_pixel_probabilities": "(model: 'Any', image: 'ImagePlus | np.ndarray', *, batch_rows: 'int | None' = None) -> 'np.ndarray'",
    "project_hyperstack": "(imp: 'ImagePlus', *, axis: 'str' = 'z', method: 'str' = 'max', start: 'int | None' = None, stop: 'int | None' = None) -> 'ImagePlus'",
    "project_volume_3d": "(volume: 'np.ndarray | ImagePlus', *, angle_deg: 'float' = 0.0, axis: 'str' = 'y', mode: 'str' = 'max', voxel_size: 'tuple[float, float, float] | None' = None, order: 'int' = 1) -> 'np.ndarray | ImagePlus'",
    "quantify_stain_hscore": "(image: 'np.ndarray | ImagePlus', nuclei_labels: 'np.ndarray | ImagePlus', *, stain: 'str' = 'H-DAB', target_stain_index: 'int' = 1, thresholds: 'tuple[float, float, float] | Sequence[float]' = (0.15, 0.35, 0.6), stain_matrix: 'np.ndarray | Sequence[Sequence[float]] | None' = None, white_level: 'float' = 255.0)",
    "radial_profile": "(image: 'np.ndarray | ImagePlus', *, center: 'tuple[float, float] | None' = None, max_radius: 'float | None' = None, bin_width: 'float' = 1.0, pixel_size: 'float' = 1.0, statistic: 'str' = 'mean')",
    "read_swc": "(path: 'str | os.PathLike[str]', *, strict: 'bool' = True)",
    "reconstruct_stain_rgb": "(stain_concentration: 'np.ndarray', stain_vector: 'np.ndarray | Sequence[float]', *, white_level: 'float' = 255.0) -> 'np.ndarray'",
    "record_provenance": "(title: 'str' = 'Fijera Analysis', *, steps: 'Iterable[str | Mapping[str, Any]] | None' = None, report_path: 'str | os.PathLike[str] | None' = None, methods_path: 'str | os.PathLike[str] | None' = None) -> 'Any'",
    "register_elastic_stack": "(stack: 'np.ndarray | ImagePlus', *, reference_index: 'int' = 0, method: 'str' = 'lk', levels: 'int' = 3, window_radius: 'int' = 4, alpha: 'float' = 1.0, mode: 'str' = 'reference') -> 'tuple[np.ndarray | ImagePlus, np.ndarray]'",
    "register_python_extensions": "(funcs: 'Mapping[str, Any] | None' = None, *, plugin_name: 'str' = 'PythonExtensions', aliases: 'Sequence[str]' = ('Python', 'Fijera', 'fijera', 'PyFiji', 'pyfiji', 'PythonExtension'))",
    "register_rigid_stack": "(stack: 'Any', *, reference_index: 'int' = 0, angle_range: 'tuple[float, float]' = (-20.0, 20.0), angle_step: 'float' = 1.0) -> 'tuple[Any, list[tuple[float, float, float]]]'",
    "register_stack": "(imp: 'ImagePlus', reference: 'str' = 'first', channel: 'int' = 1, upsample_factor: 'int' = 10, mode: 'str' = 'translation', *, show: 'bool' = False) -> 'tuple[ImagePlus, list[tuple[float, float]]]'",
    "register_volume_timelapse": "(imp: 'ImagePlus', *, reference: 'str' = 'first', channel: 'int' = 1, upsample_factor: 'int' = 10) -> 'tuple[ImagePlus, list[tuple[float, float, float]]]'",
    "relate_objects": "(parent_labels: 'ImagePlus | np.ndarray', child_labels: 'ImagePlus | np.ndarray', *, min_overlap: 'float' = 0.5) -> 'dict[str, Any]'",
    "render_composite_rgb": "(imp: 'ImagePlus | np.ndarray', *, channels: 'Sequence[int] | None' = None, colors: 'Sequence[str | tuple[int, int, int]] | None' = None, display_ranges: 'Sequence[tuple[float, float]] | None' = None, percentiles: 'tuple[float, float] | None' = None, z_projection: 'str | None' = None, slice_z: 'int' = 0, frame_t: 'int' = 0) -> 'np.ndarray'",
    "render_superres": "(emitters: 'Sequence[Any]', *, shape: 'tuple[int, int] | None' = None, pixel_size: 'float' = 0.1, mode: 'str' = 'gaussian', fixed_sigma: 'float | None' = None) -> 'np.ndarray'",
    "render_tracks_rgb": "(imp: 'ImagePlus | np.ndarray', tracks: 'Sequence[Any]', *, frame_t: 'int | None' = None, tail_length: 'int | None' = None) -> 'np.ndarray'",
    "resample_volume_3d": "(volume: 'np.ndarray | ImagePlus', *, scale_factors: 'tuple[float, float, float] | None' = None, output_shape: 'tuple[int, int, int] | None' = None, target_spacing: 'tuple[float, float, float] | None' = None, order: 'int' = 1, mode: 'str' = 'edge', cval: 'float' = 0.0) -> 'np.ndarray | ImagePlus'",
    "reslice_oblique_3d": "(volume: 'np.ndarray | ImagePlus', *, origin: 'tuple[float, float, float]', normal: 'tuple[float, float, float]', output_shape: 'tuple[int, int]' = (64, 64), spacing: 'float' = 1.0, up_hint: 'tuple[float, float, float] | None' = None, order: 'int' = 1, cval: 'float' = 0.0) -> 'np.ndarray | ImagePlus'",
    "results_to_dicts": "(rt: 'ResultsTable | None' = None) -> 'list[dict[str, float | str | None]]'",
    "retrieve_phase_tie": "(below_focus: 'np.ndarray | ImagePlus', in_focus: 'np.ndarray | ImagePlus', above_focus: 'np.ndarray | ImagePlus', *, dz: 'float', wavelength_um: 'float' = 0.55, pixel_size_um: 'float' = 0.5, regularization: 'float' = 0.01, min_intensity: 'float' = 0.001) -> 'np.ndarray'",
    "rgb_to_optical_density": "(image: 'np.ndarray | ImagePlus', *, white_level: 'float' = 255.0, eps: 'float' = 1.0) -> 'np.ndarray'",
    "ripley_k": "(points: 'np.ndarray', radii: 'Sequence[float] | np.ndarray', *, bounds: 'tuple[float, float, float, float]') -> 'tuple[np.ndarray, np.ndarray]'",
    "ripley_k_cross": "(points_a: 'np.ndarray', points_b: 'np.ndarray', radii: 'Sequence[float] | np.ndarray', *, bounds: 'tuple[float, float, float, float]') -> 'tuple[np.ndarray, np.ndarray]'",
    "roi_to_mask": "(roi: 'Roi | None', shape: 'tuple[int, int]') -> 'np.ndarray'",
    "rois_to_geojson": "(rois: 'Any', *, properties: 'Sequence[Mapping[str, Any]] | None' = None, object_type: 'str' = 'annotation', classification: 'str | Mapping[str, Any] | None' = None) -> 'dict[str, Any]'",
    "rois_to_labels": "(rois: 'Iterable[Roi | None]', shape: 'tuple[int, int]') -> 'np.ndarray'",
    "run": "(command: 'str', options: 'str' = '', imp: 'ImagePlus | None' = None)",
    "run_fiji_python": "(code: 'str', *, arg: 'str' = '', extra_globals: 'Mapping[str, Any] | None' = None, params: 'Mapping[str, Any] | None' = None) -> 'dict[str, Any]'",
    "run_macro": "(code_or_path: 'str | os.PathLike[str]', arg: 'str' = '', *, strict: 'bool' = True) -> 'dict[str, Any]'",
    "run_pipeline": "(spec: 'str | os.PathLike[str] | Mapping[str, Any]', *, variables: 'Mapping[str, Any] | None' = None, dry_run: 'bool' = False, report_path: 'str | os.PathLike[str] | None' = None, methods_path: 'str | os.PathLike[str] | None' = None, quarep_report_path: 'str | os.PathLike[str] | None' = None, release_intermediates: 'bool' = False)",
    "sample_image": "(name: 'str', *, show: 'bool' = False) -> 'ImagePlus'",
    "save_mrc": "(imp_or_arr: 'ImagePlus | np.ndarray', path: 'str | os.PathLike[str]') -> 'pathlib.Path'",
    "save_nifti": "(imp_or_arr: 'ImagePlus | np.ndarray', path: 'str | os.PathLike[str]', *, compress: 'bool | None' = None) -> 'pathlib.Path'",
    "save_nrrd": "(imp_or_arr: 'ImagePlus | np.ndarray', path: 'str | os.PathLike[str]', *, encoding: 'str' = 'raw') -> 'pathlib.Path'",
    "save_numpy": "(imp_or_arr: 'ImagePlus | np.ndarray', path: 'str | os.PathLike[str]', *, compressed: 'bool' = False) -> 'pathlib.Path'",
    "save_ome_tiff": "(imp: 'ImagePlus', path: 'str | os.PathLike[str]', *, compression: 'str | None' = None, channel_names: 'Iterable[str | None] | None' = None) -> 'pathlib.Path'",
    "save_ome_zarr": "(imp: 'ImagePlus', path: 'str | os.PathLike[str]', *, levels: 'int | None' = None, pyramid_levels: 'int | None' = None, chunks: 'tuple[int, ...] | None' = None, shards: 'tuple[int, ...] | None' = None, channel_names: 'Sequence[str] | None' = None, downsample_mode: 'str' = 'mean', zarr_format: 'int' = 2, overwrite: 'bool' = True) -> 'pathlib.Path'",
    "save_ome_zarr_labels": "(labels: 'np.ndarray | ImagePlus', zarr_path: 'str | os.PathLike[str]', *, name: 'str' = 'labels', colors: 'Mapping[int, tuple[int, ...] | Sequence[int] | str] | None' = None, properties: 'Sequence[Mapping[str, Any]] | Mapping[int, Mapping[str, Any]] | None' = None, zarr_format: 'int | None' = None, pyramid_levels: 'int' = 1, overwrite: 'bool' = True) -> 'pathlib.Path'",
    "save_ome_zarr_plate": "(wells: 'Mapping[tuple[str, str] | str, Sequence[ImagePlus] | Mapping[str | int, ImagePlus] | ImagePlus]', path: 'str | os.PathLike[str]', *, plate_name: 'str' = 'plate', zarr_format: 'int' = 2, pyramid_levels: 'int' = 1, overwrite: 'bool' = True) -> 'pathlib.Path'",
    "save_rois": "(rois: 'Roi | Iterable[Roi | None]', path: 'str | os.PathLike[str]') -> 'pathlib.Path'",
    "segment_cytoplasm": "(nuclei_labels: 'ImagePlus | np.ndarray', cyto_image: 'ImagePlus | np.ndarray | None' = None, *, max_radius: 'float' = 15.0, threshold: 'float | None' = None, method: 'str' = 'voronoi') -> 'tuple[np.ndarray, np.ndarray]'",
    "segment_cytoplasm_3d": "(volume: 'ImagePlus | np.ndarray', nuclei_labels: 'np.ndarray', *, threshold: 'float | None' = None, sigma: 'float | tuple[float, float, float]' = 1.0, voxel_size: 'tuple[float, float, float]' = (1.0, 1.0, 1.0), max_distance: 'float | None' = None, min_volume: 'int' = 20) -> 'np.ndarray'",
    "segment_nuclei": "(image: 'ImagePlus | np.ndarray', *, min_distance: 'int' = 5, threshold: 'float | None' = None, sigma: 'float' = 1.0, min_area: 'int' = 10, max_area: 'int | None' = None) -> 'np.ndarray'",
    "segment_nuclei_3d": "(volume: 'ImagePlus | np.ndarray', *, min_distance: 'int' = 5, threshold: 'float | None' = None, sigma: 'float | tuple[float, float, float]' = 1.0, voxel_size: 'tuple[float, float, float]' = (1.0, 1.0, 1.0), min_volume: 'int' = 20, max_volume: 'int | None' = None) -> 'np.ndarray'",
    "segment_tissue_foreground": "(image: 'np.ndarray | ImagePlus', *, saturation_min: 'float' = 0.05, brightness_max: 'float' = 235.0, min_od: 'float' = 0.05, min_area: 'int' = 64) -> 'np.ndarray'",
    "select_phasor_region": "(phasor: 'Any', *, center_g: 'float', center_s: 'float', radius: 'float') -> 'np.ndarray'",
    "session_info": "(*, clock: 'Callable[[], datetime.datetime] | None' = None) -> 'dict[str, Any]'",
    "set_calibration": "(imp: 'ImagePlus', *, pixel_width: 'float | None' = None, pixel_height: 'float | None' = None, pixel_depth: 'float | None' = None, frame_interval: 'float | None' = None, unit: 'str | None' = None, time_unit: 'str | None' = None, value_unit: 'str | None' = None, origin: 'tuple[float, ...] | None' = None, channel_names: 'Iterable[str | None] | None' = None) -> 'ImagePlus'",
    "set_channel_display": "(imp: 'ImagePlus', channel: 'int', *, color: 'str | tuple[int, int, int] | None' = None, display_range: 'tuple[float, float] | None' = None, name: 'str | None' = None) -> 'ImagePlus'",
    "shading_correction": "(image: 'np.ndarray | ImagePlus', *, flatfield: 'np.ndarray | None' = None, darkfield: 'np.ndarray | float | int | None' = None, poly_order: 'int | None' = 2, preserve_mean: 'bool' = True) -> 'np.ndarray | ImagePlus'",
    "sholl_analysis": "(mask: 'np.ndarray | ImagePlus', *, origin: 'tuple[float, ...] | list[float] | None' = None, r_min: 'float | None' = None, r_max: 'float | None' = None, r_step: 'float' = 2.0, soma_radius: 'float' = 0.0, spacing: 'tuple[float, ...] | list[float] | float | None' = None)",
    "show_notebook": "(imp: 'Any', *, interactive: 'bool' = False, max_width: 'int' = 512) -> 'Any'",
    "show_overlay": "(imp: 'ImagePlus', rois_or_labels: 'Any', *, color: 'tuple[int, int, int] | None' = (255, 255, 0), stroke_width: 'float | None' = 1.0, clear: 'bool' = False) -> 'ImagePlus'",
    "skeletonize_2d": "(binary_mask: 'np.ndarray | ImagePlus') -> 'np.ndarray'",
    "skeletonize_3d": "(binary_mask: 'np.ndarray | ImagePlus') -> 'np.ndarray'",
    "slice_hyperstack": "(imp: 'ImagePlus', *, c: 'int | slice | Sequence[int] | None' = None, z: 'int | slice | Sequence[int] | None' = None, t: 'int | slice | Sequence[int] | None' = None, copy: 'bool' = True) -> 'ImagePlus'",
    "sphericity_3d": "(volume: 'float', surface_area: 'float') -> 'float'",
    "split_channels": "(imp: 'ImagePlus') -> 'list[ImagePlus]'",
    "ssmd": "(positive_controls: 'Sequence[float] | np.ndarray', negative_controls: 'Sequence[float] | np.ndarray', *, robust: 'bool' = False) -> 'float'",
    "stitch_grid": "(tile_grid: 'Sequence[Sequence[Any]]', *, overlap: 'float' = 0.15, compute_overlap: 'bool' = True, blend: 'str' = 'linear', upsample_factor: 'int' = 4)",
    "stitch_stage_positions": "(tiles: 'Sequence[ImagePlus | np.ndarray]', positions: 'Sequence[tuple[float, ...]]', *, pixel_size: 'float | tuple[float, ...]' = 1.0, refine: 'bool' = True, max_shift: 'int | None' = None, blend: 'str' = 'linear', fill_value: 'float' = 0.0) -> 'Any'",
    "structure_tensor_orientation": "(data: 'np.ndarray | ImagePlus', *, sigma: 'float' = 1.5, gradient_sigma: 'float' = 0.5, degrees: 'bool' = False)",
    "summarize_replicates": "(rows: 'Sequence[Mapping[str, Any]]', *, value_col: 'str', replicate_col: 'str' = 'replicate', condition_col: 'str' = 'condition') -> 'dict[str, Any]'",
    "surface_area_3d": "(mask_or_labels: 'np.ndarray | ImagePlus', *, voxel_size: 'tuple[float, ...] | list[float] | None' = None) -> 'float | dict[int, float]'",
    "to_anndata": "(rows: 'Sequence[Mapping[str, Any]]', *, feature_cols: 'Sequence[str] | None' = None, obs_cols: 'Sequence[str] | None' = None, exclude_spatial_from_x: 'bool' = False) -> 'Any'",
    "to_dask": "(imp: 'ImagePlus', *, chunks: 'str | tuple[int, ...]' = 'auto', hyperstack: 'bool' = True) -> 'Any'",
    "to_dataframe": "(rt: 'ResultsTable | None' = None)",
    "to_napari_layer": "(obj: 'Any', *, layer_type: 'str | None' = None, hyperstack: 'bool' = False, lazy: 'bool' = False, **kwargs: 'Any') -> 'tuple[Any, dict[str, Any], str]'",
    "to_numpy": "(imp: 'ImagePlus', *, copy: 'bool' = False, hyperstack: 'bool' = False, slice_index: 'int | None' = None, axes: 'str | None' = None) -> 'np.ndarray'",
    "to_spatialdata": "(image: 'ImagePlus | np.ndarray', *, labels: 'np.ndarray | ImagePlus | None' = None, table: 'Any' = None, points: 'Any' = None, shapes: 'Any' = None, name: 'str' = 'image', as_dict: 'bool' = False) -> 'Any'",
    "to_xarray": "(imp: 'ImagePlus', *, hyperstack: 'bool' = True, lazy: 'bool' = False)",
    "tophat_3d": "(volume: 'np.ndarray | ImagePlus', selem: 'np.ndarray | None' = None, *, radius: 'int' = 1) -> 'np.ndarray | ImagePlus'",
    "trabecular_metrics": "(volume: 'np.ndarray | ImagePlus', *, spacing: 'tuple[float, float, float] | list[float] | float | None' = None, roi_mask: 'np.ndarray | None' = None)",
    "trace_filament": "(image: 'np.ndarray | ImagePlus', start: 'tuple[int, int] | tuple[int, int, int]', end: 'tuple[int, int] | tuple[int, int, int]', *, ridge_sigma: 'float' = 1.5, cost_power: 'float' = 2.0, voxel_size: 'tuple[float, float, float] | None' = None) -> 'tuple[np.ndarray, float]'",
    "track_spots": "(image: 'np.ndarray | ImagePlus', *, radius: 'float' = 2.0, threshold: 'float' = 0.0, method: 'str' = 'log', max_distance: 'float' = 10.0, max_gap_frames: 'int' = 0, min_track_length: 'int' = 2, subpixel: 'bool' = True, is_3d: 'bool' = False, channel: 'int | None' = None, use_calibration: 'bool' = True, voxel_size: 'tuple[float, float, float] | None' = None, allow_splits: 'bool' = False, allow_merges: 'bool' = False, max_split_distance: 'float | None' = None, max_merge_distance: 'float | None' = None, max_gap_distance: 'float | None' = None, spacing: 'tuple[float, ...] | None' = None)",
    "tracks_to_results_table": "(tracks: 'list[Any]', rt: 'ResultsTable | None' = None) -> 'ResultsTable'",
    "tracks_to_rois": "(tracks: 'Sequence[Any]', *, color_by: 'str' = 'track') -> 'list[Roi]'",
    "train_object_classifier": "(table_or_rows: 'ResultsTable | Sequence[Mapping[str, Any]]', labels: 'Sequence[Any] | np.ndarray', *, feature_columns: 'Sequence[str] | None' = None, n_trees: 'int' = 30, max_depth: 'int' = 6, min_samples_leaf: 'int' = 2, seed: 'int' = 42)",
    "train_pixel_classifier": "(image: 'ImagePlus | np.ndarray', labels: 'ImagePlus | np.ndarray | Mapping[str | int, Any]', *, sigmas: 'Sequence[float]' = (1.0, 2.0, 4.0), features: 'Sequence[str]' = ('gaussian', 'gradient', 'laplacian', 'dog', 'hessian', 'structure'), n_trees: 'int' = 25, max_depth: 'int' = 8, min_samples_leaf: 'int' = 5, max_samples_per_class: 'int | None' = 2000, class_names: 'Sequence[str] | Mapping[int, str] | None' = None, seed: 'int' = 42)",
    "tubeness_filter": "(image: 'np.ndarray | ImagePlus', *, sigma: 'float' = 2.0) -> 'np.ndarray | ImagePlus'",
    "unmix_spectral": "(stack: 'np.ndarray | ImagePlus', mixing_matrix: 'Any', *, method: 'str' = 'nnls', background: 'Any' = None, n_iter: 'int' = 200) -> 'tuple[np.ndarray | ImagePlus, float]'",
    "unmix_stains": "(image: 'np.ndarray | ImagePlus', *, stain: 'str' = 'H&E', stain_matrix: 'np.ndarray | Sequence[Sequence[float]] | None' = None, white_level: 'float' = 255.0, nonneg: 'bool' = False)",
    "validate_pipeline": "(spec: 'str | os.PathLike[str] | Mapping[str, Any]', *, variables: 'Mapping[str, Any] | None' = None) -> 'list[str]'",
    "warp_affine_2d": "(image: 'ImagePlus | np.ndarray', matrix: 'Any', *, output_shape: 'tuple[int, int] | None' = None, order: 'int' = 1, cval: 'float' = 0.0) -> 'ImagePlus | np.ndarray'",
    "warp_flow_2d": "(image: 'np.ndarray | ImagePlus', flow: 'np.ndarray', *, order: 'int' = 1, mode: 'str' = 'edge', cval: 'float' = 0.0) -> 'np.ndarray | ImagePlus'",
    "watershed_3d": "(mask: 'ImagePlus | np.ndarray', min_distance: 'float' = 2.0, spacing: 'tuple[float, ...] | None' = None, connectivity: 'int' = 6) -> 'tuple[np.ndarray, int]'",
    "wavelet_denoise_2d": "(image: 'np.ndarray | ImagePlus', *, scales: 'int' = 4, k_sigma: 'float' = 3.0, mode: 'str' = 'soft', preserve_scales: 'Sequence[int] | None' = None) -> 'np.ndarray | ImagePlus'",
    "write_swc": "(data: 'Any', path: 'str | os.PathLike[str]', *, structure_type: 'int' = 3, default_radius: 'float' = 1.0, voxel_size: 'tuple[float, float, float]' = (1.0, 1.0, 1.0), header: 'Sequence[str] | None' = None) -> 'pathlib.Path'",
    "z_prime_factor": "(positive_controls: 'Sequence[float] | np.ndarray', negative_controls: 'Sequence[float] | np.ndarray', *, robust: 'bool' = False) -> 'float'",
}
