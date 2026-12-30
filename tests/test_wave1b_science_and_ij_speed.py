"""Zero-Qt Layer-B science bug fixes and src/ij pixel-loop/threshold tests (Wave 1B)."""
from __future__ import annotations

import sys
import types
from typing import Any

import numpy as np
import pytest

import ij
from fijera import api
from pyfiji.ext import analysis3d, morphology3d, spatialdata_bridge, timeseries
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ArrayPlanes, ImagePlus
from pyfiji.ij1.roi import Roi


class _FakeScale:
    def __init__(self, scale: tuple[float, ...], axes: tuple[str, ...]) -> None:
        self.scale = scale
        self.axes = axes


class _FakeTranslation:
    def __init__(self, translation: tuple[float, ...], axes: tuple[str, ...]) -> None:
        self.translation = translation
        self.axes = axes


class _FakeSequence:
    def __init__(self, transformations: list[Any]) -> None:
        self.transformations = transformations


class _FakeCoord:
    def __init__(self, values: Any, attrs: dict[str, Any] | None = None) -> None:
        self.values = np.asarray(values)
        self.attrs = attrs or {}


class _FakeDataArray:
    def __init__(
        self,
        data: np.ndarray,
        dims: tuple[str, ...],
        coords: dict[str, Any] | None = None,
        attrs: dict[str, Any] | None = None,
        name: str | None = None,
    ) -> None:
        self.data = data
        self.values = data
        self.dims = dims
        self.coords = coords or {}
        self.attrs = attrs or {}
        self.name = name


class _FakeSpatialData:
    def __init__(self, images: dict[str, Any]) -> None:
        self.images = images
        self.labels: dict[str, Any] = {}
        self.tables: dict[str, Any] = {}
        self.points: dict[str, Any] = {}
        self.shapes: dict[str, Any] = {}


class TestMultichannelTimeseries:
    def test_correct_bleaching_simple_ratio_and_exponential_are_per_channel(self) -> None:
        n_t, h, w = 25, 8, 8
        t = np.arange(n_t, dtype=np.float64)
        # Channel 0 decays strongly; Channel 1 is flat (no decay)
        ch0 = (1000.0 * np.exp(-0.08 * t))[:, None, None] * np.ones((1, h, w))
        ch1 = np.full((n_t, h, w), 500.0, dtype=np.float64)
        stack4d = np.stack([ch0, ch1], axis=1)  # (T, C=2, H, W)

        res_sr = timeseries.correct_bleaching(stack4d, method="simple_ratio")
        assert res_sr.scale_factors.shape == (n_t, 2)
        np.testing.assert_allclose(res_sr.corrected[:, 0].mean(axis=(1, 2)), 1000.0, rtol=1e-6)
        # Channel 1 must NOT be distorted by Channel 0's decay
        np.testing.assert_allclose(res_sr.corrected[:, 1], 500.0, rtol=1e-6)
        np.testing.assert_allclose(res_sr.scale_factors[:, 1], 1.0, rtol=1e-6)

        res_exp = timeseries.correct_bleaching(stack4d, method="exponential")
        assert res_exp.scale_factors.shape == (n_t, 2)
        assert res_exp.fit_params["ch0_k"] == pytest.approx(0.08, rel=1e-3)
        assert res_exp.fit_params["ch1_k"] == pytest.approx(0.0, abs=1e-6)
        np.testing.assert_allclose(res_exp.corrected[:, 0].mean(axis=(1, 2)), 1000.0, atol=0.5)
        np.testing.assert_allclose(res_exp.corrected[:, 1], 500.0, atol=1e-6)

    def test_deflicker_stack_is_per_channel(self) -> None:
        n_t, h, w = 15, 6, 6
        ch0 = np.full((n_t, h, w), 100.0, dtype=np.float64)
        ch1 = np.full((n_t, h, w), 200.0, dtype=np.float64)
        # Flicker spike ONLY on Channel 0 frame 7
        ch0[7] *= 2.0
        stack4d = np.stack([ch0, ch1], axis=1)

        out_mult = timeseries.deflicker_stack(stack4d, mode="multiplicative", smooth_window=5, robust=True)
        np.testing.assert_allclose(out_mult[:, 0], 100.0, rtol=1e-6)
        np.testing.assert_allclose(out_mult[:, 1], 200.0, rtol=1e-6)

        out_add = timeseries.deflicker_stack(stack4d, mode="additive", smooth_window=5, robust=True)
        np.testing.assert_allclose(out_add[:, 0], 100.0, atol=1e-6)
        np.testing.assert_allclose(out_add[:, 1], 200.0, atol=1e-6)

    def test_extract_roi_traces_channel_kwarg_on_imageplus_and_4d_array(self) -> None:
        n_t, n_c, h, w = 6, 3, 10, 10
        arr5d = np.zeros((n_t, 1, n_c, h, w), dtype=np.float32)
        for c in range(n_c):
            for t in range(n_t):
                arr5d[t, 0, c] = (c + 1) * 100.0 + t
        imp = ImagePlus("mc_t", ArrayPlanes(arr5d))
        roi = Roi(2, 2, 4, 4)

        tr0 = api.extract_roi_traces(imp, [roi], channel=0)
        tr2 = api.extract_roi_traces(imp, [roi], channel=2)
        np.testing.assert_allclose(tr0["raw"][0], 100.0 + np.arange(n_t))
        np.testing.assert_allclose(tr2["raw"][0], 300.0 + np.arange(n_t))

        # 4D (T, C, H, W) numpy array
        arr4d = arr5d[:, 0, :, :, :]
        tr_np1 = api.extract_roi_traces(arr4d, [roi], channel=1)
        np.testing.assert_allclose(tr_np1["raw"][0], 200.0 + np.arange(n_t))

        with pytest.raises(ValueError, match="out of range"):
            api.extract_roi_traces(imp, [roi], channel=3)
        with pytest.raises(ValueError, match="out of range"):
            api.extract_roi_traces(arr4d, [roi], channel=-1)
        with pytest.raises(ValueError, match="integer"):
            api.extract_roi_traces(arr4d, [roi], channel=True)


class TestXarrayAndSpatialDataMetadata:
    def test_from_xarray_accepts_lowercase_ome_ngff_dims(self, monkeypatch: pytest.MonkeyPatch) -> None:
        fake_xr = types.ModuleType("xarray")
        monkeypatch.setitem(sys.modules, "xarray", fake_xr)

        arr = np.arange(2 * 6 * 8, dtype=np.uint16).reshape(2, 6, 8)
        da = _FakeDataArray(
            arr,
            dims=("c", "y", "x"),
            coords={
                "c": _FakeCoord(["DAPI", "GFP"]),
                "y": _FakeCoord(np.arange(6, dtype=np.float64) * 0.5),
                "x": _FakeCoord(np.arange(8, dtype=np.float64) * 0.25),
            },
            attrs={"unit": "µm"},
            name="ngff_img",
        )
        imp = api.from_xarray(da)
        assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 1, 1)
        assert (imp.height, imp.width) == (6, 8)
        assert imp.calibration.pixel_width == pytest.approx(0.25)
        assert imp.calibration.pixel_height == pytest.approx(0.5)
        assert imp.calibration.unit == "µm"
        assert imp.get_prop("OME.ChannelNames") == "DAPI\nGFP"

        # Duplicate dims after case folding must raise
        bad = _FakeDataArray(np.zeros((2, 2), dtype=np.uint8), dims=("y", "Y"))
        with pytest.raises(ValueError, match="Duplicate xarray dimensions"):
            api.from_xarray(bad)

    def test_reconstruct_image_preserves_unit_channel_names_and_translation(self) -> None:
        arr = np.arange(2 * 3 * 4 * 5, dtype=np.uint16).reshape(2, 3, 4, 5)
        seq = _FakeSequence(
            [
                _FakeScale((2.0, 0.5, 0.25), ("z", "y", "x")),
                _FakeTranslation((10.0, -5.0, 2.5), ("z", "y", "x")),
            ]
        )
        elem = _FakeDataArray(
            arr,
            dims=("c", "z", "y", "x"),
            coords={
                "c": _FakeCoord(["ChA", "ChB"]),
                "x": _FakeCoord(np.arange(5, dtype=np.float64), attrs={"units": "µm"}),
            },
            attrs={"transform": {"global": seq}},
        )
        sdata = _FakeSpatialData(images={"roi1": elem})
        out = spatialdata_bridge.from_spatialdata(sdata)
        imp = out["image"]

        assert (imp.n_channels, imp.n_slices, imp.height, imp.width) == (2, 3, 4, 5)
        assert imp.calibration.pixel_depth == pytest.approx(2.0)
        assert imp.calibration.pixel_height == pytest.approx(0.5)
        assert imp.calibration.pixel_width == pytest.approx(0.25)
        assert imp.calibration.unit == "µm"
        assert imp.calibration.get_x(0.0) == pytest.approx(2.5)
        assert imp.calibration.get_y(0.0) == pytest.approx(-5.0)
        assert imp.calibration.get_z(0.0) == pytest.approx(10.0)
        assert imp.get_prop("OME.ChannelNames") == "ChA\nChB"


class TestAnalysis3DAndMorphology3D:
    def test_measure_objects_3d_no_catastrophic_std_cancellation_and_phys_centroids(self) -> None:
        lbl = np.zeros((4, 4, 4), dtype=np.int32)
        lbl[1:3, 1:3, 1:3] = 1
        inten = np.zeros((4, 4, 4), dtype=np.float64)
        # Huge pedestal 1e9 with tiny +/- 1.0 variation: naive E[X^2] - E[X]^2 loses precision completely!
        patch = np.array(
            [[[1e9 - 1.0, 1e9 + 1.0], [1e9 - 1.0, 1e9 + 1.0]],
             [[1e9 - 1.0, 1e9 + 1.0], [1e9 - 1.0, 1e9 + 1.0]]],
            dtype=np.float64,
        )
        inten[1:3, 1:3, 1:3] = patch

        (row,) = analysis3d.measure_objects_3d(lbl, intensity=inten, spacing=(2.0, 0.5, 0.25), unit="µm")
        assert row["std"] == pytest.approx(1.0, abs=1e-9)
        assert row["mean"] == pytest.approx(1e9, rel=1e-12)
        # Voxel centroids preserved
        assert row["centroid_z"] == pytest.approx(1.5)
        assert row["centroid_y"] == pytest.approx(1.5)
        assert row["centroid_x"] == pytest.approx(1.5)
        # Physical centroids added
        assert row["centroid_phys_z"] == pytest.approx(3.0)
        assert row["centroid_phys_y"] == pytest.approx(0.75)
        assert row["centroid_phys_x"] == pytest.approx(0.375)

    def test_morphology3d_honors_imageplus_calibration_when_voxel_size_omitted(self) -> None:
        lbl = np.zeros((5, 5, 5), dtype=np.uint8)
        lbl[1:3, 1:3, 1:3] = 1  # 2x2x2 cube -> 8 voxels, 8 faces per axis
        imp = ImagePlus("cal3d", ArrayPlanes(lbl[np.newaxis, :, np.newaxis, :, :]), image_type=GRAY8)
        imp.set_calibration(Calibration(pixel_width=0.5, pixel_height=0.25, pixel_depth=2.0, unit="µm"))

        expected_sa = 8.0 * (0.25 * 0.5 + 2.0 * 0.5 + 2.0 * 0.25)
        expected_vol = 8.0 * (2.0 * 0.25 * 0.5)

        sa = morphology3d.surface_area_3d(imp)
        assert sa == {1: pytest.approx(expected_sa)}

        (meas,) = morphology3d.analyze_morphology_3d(imp)
        assert meas.volume == pytest.approx(expected_vol)
        assert meas.surface_area == pytest.approx(expected_sa)

        # Explicit voxel_size overrides ImagePlus calibration
        (meas_override,) = morphology3d.analyze_morphology_3d(imp, voxel_size=(1.0, 1.0, 1.0))
        assert meas_override.volume == pytest.approx(8.0)
        assert meas_override.surface_area == pytest.approx(24.0)


class TestSrcIjFastPixelAndThresholdSync:
    def test_getpixelvalue_and_getf_match_plane_values_across_types(self) -> None:
        # 8-bit, 16-bit with calibration table, 32-bit float, and RGB
        u8 = np.arange(16, dtype=np.uint8).reshape(4, 4)
        imp8 = ij.ImagePlus("u8", u8)
        ip8 = imp8.getProcessor()
        assert ip8.getPixelValue(2, 1) == pytest.approx(6.0)
        assert ip8.getPixelValue(-1, 0) == 0.0
        assert ip8.getPixelValue(4, 0) == 0.0

        # RGB brightness matches ColorProcessor (r/3 + g/3 + b/3) in float32
        rgb = np.zeros((1, 1, 1, 2, 2), dtype=np.uint32)
        rgb[0, 0, 0, 0, 0] = (0xFF << 24) | (85 << 16) | (86 << 8) | 86
        rgb[0, 0, 0, 1, 1] = (0xFF << 24) | (255 << 16) | (0 << 8) | 0
        imp_rgb = ij.ImagePlus(ImagePlus("rgb", ArrayPlanes(rgb), COLOR_RGB))
        ip_rgb = imp_rgb.getProcessor()
        expected_00 = float(np.float32(85 * (1.0 / 3.0) + 86 * (1.0 / 3.0) + 86 * (1.0 / 3.0)))
        assert ip_rgb.getPixelValue(0, 0) == expected_00
        assert ip_rgb.getf(0, 0) == expected_00
        assert ip_rgb.getf(1, 1) == pytest.approx(85.0)
        assert ip_rgb.getPixelValue(5, 5) == 0.0

        # Calibrated 16-bit with c_table
        from dataclasses import replace

        u16 = np.array([[0, 10], [20, 30]], dtype=np.uint16)
        imp16 = ij.ImagePlus(ImagePlus("u16", ArrayPlanes(u16[None, None, None, :, :]), GRAY16))
        ip16 = imp16.getProcessor()
        ip16._inner = replace(
            ip16._inner,
            c_table=np.arange(65536, dtype=np.float64) * 2.5 + 1.0,
        )
        assert ip16.getPixelValue(1, 0) == pytest.approx(26.0)

    def test_threshold_stays_synced_between_imageplus_and_processor(self) -> None:
        arr = np.arange(100, dtype=np.uint8).reshape(10, 10)
        imp = ij.ImagePlus("thresh_sync", arr)
        ip = imp.getProcessor()
        assert not ip.isThreshold()

        ij.IJ.setThreshold(imp, 20, 75)
        assert ip.isThreshold()
        assert ip.getMinThreshold() == pytest.approx(20.0)
        assert ip.getMaxThreshold() == pytest.approx(75.0)

        mask = ip.createMask()
        assert int(np.sum(mask._inner.pixels > 0)) == 56

        ij.IJ.resetThreshold(imp)
        assert not ip.isThreshold()
        assert not imp.isThreshold()

        # Standalone processor threshold pushed on setProcessor
        bp = ij.process.ByteProcessor(4, 4)
        bp.setThreshold(10, 50)
        imp.setProcessor(bp)
        assert imp.isThreshold()
        assert imp.getProcessor().getMinThreshold() == pytest.approx(10.0)
        assert imp.getProcessor().getMaxThreshold() == pytest.approx(50.0)


def test_spatialdata_transform_sequence_composes_affine_order():
    """`Scale(2) o Translation(10)` must scale the prior translation (`2*x + 20`), not overwrite it."""
    from pyfiji.ext.spatialdata_bridge import _collect_sd_transform_maps

    # Sequence([Translation(5, 10), Scale(2, 2)]) -> y_phys = 2*(y+5) = 2y+10, x_phys = 2*(x+10) = 2x+20
    tr_t_then_s = {
        "transformations": [
            {"axes": ("y", "x"), "translation": (5.0, 10.0)},
            {"axes": ("y", "x"), "scale": (2.0, 2.0)},
        ]
    }
    sc1: dict[str, float] = {}
    tr1: dict[str, float] = {}
    _collect_sd_transform_maps(tr_t_then_s, sc1, tr1)
    assert sc1 == {"y": 2.0, "x": 2.0}
    assert tr1 == {"y": 10.0, "x": 20.0}

    # Reverse order: Sequence([Scale(2, 2), Translation(5, 10)]) -> 2y+5, 2x+10
    tr_s_then_t = {
        "transformations": [
            {"axes": ("y", "x"), "scale": (2.0, 2.0)},
            {"axes": ("y", "x"), "translation": (5.0, 10.0)},
        ]
    }
    sc2: dict[str, float] = {}
    tr2: dict[str, float] = {}
    _collect_sd_transform_maps(tr_s_then_t, sc2, tr2)
    assert sc2 == {"y": 2.0, "x": 2.0}
    assert tr2 == {"y": 5.0, "x": 10.0}

    # Chained scales & translations accumulate multiplicatively / additively
    tr_chain = {
        "transformations": [
            {"axes": ("x",), "scale": (2.0,)},
            {"axes": ("x",), "translation": (3.0,)},
            {"axes": ("x",), "scale": (4.0,)},
            {"axes": ("x",), "translation": (1.0,)},
        ]
    }
    sc3: dict[str, float] = {}
    tr3: dict[str, float] = {}
    _collect_sd_transform_maps(tr_chain, sc3, tr3)
    assert sc3 == {"x": 8.0}
    assert tr3 == {"x": 13.0}
