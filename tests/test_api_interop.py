"""Comprehensive tests for Layer-B Python ecosystem interop helpers in `pyfiji.api`."""
from __future__ import annotations

import builtins
import subprocess
import sys
import types
from typing import Any

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ij1 import roi as roi_module, roi_manager
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32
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
    expected = {
        "get_calibration",
        "set_calibration",
        "labels_to_rois",
        "rois_to_labels",
        "to_napari_layer",
        "from_napari_layer",
        "to_xarray",
        "from_xarray",
    }
    assert expected.issubset(set(api.__all__))
    for name in expected:
        assert callable(getattr(api, name))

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
