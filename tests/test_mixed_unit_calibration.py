"""Regression tests for mixed-unit spatial calibration across Layer-B modules,
cleanroom `text_reader.tokens`, and pre-launch edge hardening."""
from __future__ import annotations

import pathlib
import warnings

import numpy as np
import pytest
import tifffile

from pyfiji import __main__ as cli_main, api
from pyfiji.ext import (
    bioimaging_plugins,
    colocalization,
    display,
    filaments,
    morphology3d,
    morphometry,
    optics,
    profiling,
    readers,
    reproducibility,
    scripting,
    segmentation,
    single_cell,
    tracking,
    volumes,
    writers,
    zarr_writer,
)
from pyfiji.ij1 import analyzer, measurements, text_reader
from pyfiji.ij1.analyzer import Analyzer
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager


def _mixed_unit_imp3d() -> ImagePlus:
    """Return a 3D stack with X=0.5 µm, Y=500 nm (=0.5 µm), Z=1000 nm (=1.0 µm)."""
    arr = np.zeros((4, 8, 8), dtype=np.uint8)
    arr[1:3, 2:4, 2:4] = 200
    imp = api.from_numpy(arr, axes="ZYX", title="mixed_3d")
    cal = imp.get_local_calibration()
    cal.pixel_width = 0.5
    cal.set_unit("µm")
    cal.pixel_height = 500.0
    cal.set_y_unit("nm")
    cal.pixel_depth = 1000.0
    cal.set_z_unit("nm")
    return imp


def test_set_calibration_clears_stale_axis_units() -> None:
    imp = _mixed_unit_imp3d()
    api.set_calibration(imp, pixel_width=0.5, pixel_height=0.5, pixel_depth=1.0, unit="µm")
    cal = imp.get_local_calibration()
    assert cal.get_x_unit() == "µm"
    assert cal.get_y_unit() == "µm"
    assert cal.get_z_unit() == "µm"
    assert cal.y_unit is None
    assert cal.z_unit is None


def test_volumes_spacing_and_isotropic_mixed_units() -> None:
    imp = _mixed_unit_imp3d()
    assert volumes._calibration_spacing(imp) == pytest.approx((1.0, 0.5, 0.5))

    iso = volumes.make_isotropic_3d(imp)
    assert isinstance(iso, ImagePlus)
    # True ratio dz/dx = 1.0 / 0.5 = 2.0 (NOT 1000/0.5 = 2000!)
    assert iso.n_slices == 8
    assert iso.height == 8
    assert iso.width == 8
    cal = iso.get_local_calibration()
    assert (cal.pixel_depth, cal.pixel_height, cal.pixel_width) == pytest.approx((0.5, 0.5, 0.5))
    assert cal.get_x_unit() == "µm"
    assert cal.get_y_unit() == "µm"
    assert cal.get_z_unit() == "µm"

    dcp = volumes.depth_coded_projection(imp)
    assert isinstance(dcp, ImagePlus)
    dcp_cal = dcp.get_local_calibration()
    assert (dcp_cal.pixel_height, dcp_cal.pixel_width) == pytest.approx((0.5, 0.5))
    assert dcp_cal.get_y_unit() == "µm"

    oblique = volumes.reslice_oblique_3d(
        imp, origin=(2.0, 4.0, 4.0), normal=(1.0, 0.0, 0.0), output_shape=(4, 4), spacing=2.0
    )
    assert isinstance(oblique, ImagePlus)
    ob_cal = oblique.get_local_calibration()
    assert (ob_cal.pixel_height, ob_cal.pixel_width) == pytest.approx((1.0, 1.0))
    assert ob_cal.get_y_unit() == "µm"


def test_all_layer_b_consumers_handle_mixed_units() -> None:
    imp = _mixed_unit_imp3d()

    # 1. api.get_calibration (preserves exact 9-key contract)
    gcal = api.get_calibration(imp)
    assert len(gcal) == 9
    assert (gcal["pixel_width"], gcal["pixel_height"], gcal["pixel_depth"]) == pytest.approx((0.5, 0.5, 1.0))
    assert gcal["unit"] == "µm"

    # 2. optics._resolve_bead_spacing
    ox, oy, oz, ounit = optics._resolve_bead_spacing(imp, 3, None, None)
    assert (ox, oy, oz) == pytest.approx((0.5, 0.5, 1.0))
    assert ounit == "µm"

    # 3. segmentation 3D voxel size & 2D measure_rois
    _, vox_seg = segmentation._to_3d_float_array_and_voxel_size(imp, (1.0, 1.0, 1.0))
    assert vox_seg == pytest.approx((1.0, 0.5, 0.5))
    roi = Roi(2, 2, 2, 2)  # 2x2 px -> 1.0 µm x 1.0 µm = 1.0 µm^2
    rows = segmentation.measure_rois(imp, [roi], slice_z=1)
    assert rows[0]["area"] == pytest.approx(1.0)
    assert rows[0]["centroid_y"] == pytest.approx(1.25)

    # 4. tracking._resolve_voxel_spacing
    assert tracking._resolve_voxel_spacing(imp, use_calibration=True, voxel_size=None) == pytest.approx(
        (1.0, 0.5, 0.5)
    )

    # 5. profiling.line_profile along vertical Y axis (4 pixels -> 2.0 µm, not 2000 µm)
    prof = profiling.line_profile(imp, [(0.0, 2.0), (4.0, 2.0)], slice_z=1)
    assert prof["distance"][-1] == pytest.approx(2.0)

    # 6. morphology3d
    assert morphology3d._voxel_size_from_image_plus(imp) == pytest.approx((1.0, 0.5, 0.5))

    # 7. filaments
    assert filaments._resolve_voxel_size_3d(imp) == pytest.approx((1.0, 0.5, 0.5))

    # 8. morphometry
    _, sp3 = morphometry._extract_array_and_spacing(imp, expected_ndim=3, spacing=None)
    assert sp3 == pytest.approx((1.0, 0.5, 0.5))

    # 9. single_cell
    lbl3 = np.zeros((4, 8, 8), dtype=np.int32)
    lbl3[1:3, 2:4, 2:4] = 1
    _, _, sp_sc, unit_sc = single_cell._resolve_multichannel_planes(
        imp, lbl3.shape, channels=None, channel_names=None, spacing=None
    )
    assert sp_sc == pytest.approx((1.0, 0.5, 0.5))
    assert unit_sc == "µm"

    # 10. reproducibility
    meta = reproducibility.image_metadata(imp)
    assert (
        meta["calibration"]["pixel_width"],
        meta["calibration"]["pixel_height"],
        meta["calibration"]["pixel_depth"],
    ) == pytest.approx((0.5, 0.5, 1.0))
    methods = reproducibility.generate_methods_text(images=[imp])
    assert "0.5x0.5x1 µm" in methods

    # 11. display
    html_out = display.render_image_html(imp)
    assert "0.5 µm&times;500 nm/px" in html_out
    assert "dz=1000 nm" in html_out

    # 12. scripting get_pixel_size / get_voxel_size matches IJ1 raw calibration (Stack.getUnits & Measure parity)
    # and 13. bioimaging_plugins 3D segmentation converts mixed units
    WindowManager.set_current_image(imp)
    try:
        runtime = scripting._MacroRuntime()
        ps_unit, ps_w, ps_h, ps_d = runtime.get_pixel_size()
        assert ps_unit == "µm"
        assert (ps_w, ps_h, ps_d) == pytest.approx((0.5, 500.0, 1000.0))
        vx_w, vx_h, vx_d, vx_unit = runtime.get_voxel_size()
        assert vx_unit == "µm"
        assert (vx_w, vx_h, vx_d) == pytest.approx((0.5, 500.0, 1000.0))

        bioimaging_plugins.SegmentationMorphology3DPlugin().run(
            "method=[Connected Components] threshold=100 connectivity=6 "
            "min_distance=1.0 use_calibration_spacing"
        )
        res_rt = analyzer.get_results_table()
        assert res_rt is not None
        # 2x2x2 cube = 8 voxels * (0.5 * 0.5 * 1.0 µm^3) = 2.0 µm^3
        assert res_rt.get_value("volume", 0) == pytest.approx(2.0)
    finally:
        WindowManager.remove_image(imp)


def test_save_nifti_normalizes_mixed_units(tmp_path: pathlib.Path) -> None:
    imp = _mixed_unit_imp3d()
    out = writers.save_nifti(imp, tmp_path / "mixed.nii")
    reopened = readers.open_nifti(out)
    cal = reopened.get_local_calibration()
    assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == pytest.approx((0.5, 0.5, 1.0), rel=1e-5)

    # 2D multi-channel (CYX -> 5D NIfTI) with z_unit='pixel' must not raise on inactive Z.
    cyx = api.from_numpy(np.zeros((2, 8, 8), dtype=np.uint8), axes="CYX", title="cyx_2d")
    ccal = cyx.get_local_calibration()
    ccal.pixel_width = 0.5
    ccal.pixel_height = 500.0
    ccal.set_unit("µm")
    ccal.set_y_unit("nm")
    ccal.set_z_unit("pixel")
    ccal.pixel_depth = -2.0  # negative spacing clamped to positive
    out_cyx = writers.save_nifti(cyx, tmp_path / "cyx.nii")
    reopened_cyx = readers.open_nifti(out_cyx)
    rcal = reopened_cyx.get_local_calibration()
    assert (rcal.pixel_width, rcal.pixel_height) == pytest.approx((0.5, 0.5), rel=1e-5)
    assert rcal.pixel_depth >= 0.0

    # Inch / picometer unit codes scale into mm / µm respectively (not unknown unit 0).
    inch_imp = api.from_numpy(np.zeros((4, 8, 8), dtype=np.uint8), axes="ZYX", title="inch_3d")
    ical = inch_imp.get_local_calibration()
    ical.pixel_width = 1.0
    ical.pixel_height = 25.4
    ical.pixel_depth = 2.54
    ical.set_unit("inch")
    ical.set_y_unit("mm")
    ical.set_z_unit("cm")
    reopened_in = readers.open_nifti(writers.save_nifti(inch_imp, tmp_path / "inch.nii"))
    in_cal = reopened_in.get_local_calibration()
    assert in_cal.get_x_unit() == "mm"
    assert (in_cal.pixel_width, in_cal.pixel_height, in_cal.pixel_depth) == pytest.approx(
        (25.4, 25.4, 25.4), rel=1e-5
    )


def test_save_mrc_normalizes_mixed_units_and_refuses_incompatible(tmp_path: pathlib.Path) -> None:
    import struct

    # Mixed µm + nm + mm converts cleanly to Ångströms in MRC2014 cella header.
    imp = _mixed_unit_imp3d()  # shape (4, 8, 8): X=0.5 µm, Y=500 nm (=0.5 µm), Z=1000 nm (=1.0 µm)
    out = writers.save_mrc(imp, tmp_path / "mixed.mrc")
    cella = struct.unpack_from("<3f", out.read_bytes(), 40)
    assert cella == pytest.approx((0.5 * 1e4 * 8, 0.5 * 1e4 * 8, 1.0 * 1e4 * 4), rel=1e-5)

    # Inch, picometer, and kilometer convert accurately instead of silently falling back to 1.0 Å.
    inch_imp = api.from_numpy(np.zeros((2, 4, 4), dtype=np.float32), axes="ZYX", title="in_mrc")
    ical = inch_imp.get_local_calibration()
    ical.pixel_width = 1.0
    ical.pixel_height = 25.4
    ical.pixel_depth = 2.54
    ical.set_unit("inch")
    ical.set_y_unit("mm")
    ical.set_z_unit("cm")
    cella_in = struct.unpack_from("<3f", writers.save_mrc(inch_imp, tmp_path / "in.mrc").read_bytes(), 40)
    assert cella_in == pytest.approx((2.54e8 * 4, 2.54e8 * 4, 2.54e8 * 2), rel=1e-5)

    pm_imp = api.from_numpy(np.zeros((2, 4, 4), dtype=np.float32), axes="ZYX", title="pm_mrc")
    pcal = pm_imp.get_local_calibration()
    pcal.pixel_width = 200.0
    pcal.pixel_height = 200.0
    pcal.pixel_depth = 200.0
    pcal.set_unit("pm")
    cella_pm = struct.unpack_from("<3f", writers.save_mrc(pm_imp, tmp_path / "pm.mrc").read_bytes(), 40)
    assert cella_pm == pytest.approx((2.0 * 4, 2.0 * 4, 2.0 * 2), rel=1e-5)

    # Incompatible mixed units (X='µm', Y='pixel') or unsupported unit (X='furlong') raise ValueError.
    bad_mix = _mixed_unit_imp3d()
    bad_mix.get_local_calibration().set_y_unit("pixel")
    with pytest.raises(ValueError, match="Incompatible spatial units"):
        writers.save_mrc(bad_mix, tmp_path / "bad_mix.mrc")

    bad_unit = api.from_numpy(np.zeros((2, 4, 4), dtype=np.float32), axes="ZYX", title="bad_u")
    bcal = bad_unit.get_local_calibration()
    bcal.pixel_width = 1.0
    bcal.set_unit("furlong")
    with pytest.raises(ValueError, match="Unsupported spatial unit for MRC2014"):
        writers.save_mrc(bad_unit, tmp_path / "bad_unit.mrc")

    # Exact multiply-before-divide avoids 1-ulp drift (500 nm == exact 0.5 µm).
    (dz, dy, dx), unit = volumes._spatial_calibration(_mixed_unit_imp3d().calibration, z_active=True)
    assert (dz, dy, dx, unit) == (1.0, 0.5, 0.5, "µm")


def test_kymograph_space_time_axes_and_explicit_overrides() -> None:
    tl = api.from_numpy(np.ones((4, 8, 8), dtype=np.uint8), axes="TYX", title="tl")
    api.set_calibration(tl, pixel_width=0.5, pixel_height=0.5, unit="um", frame_interval=0.2, time_unit="sec")
    kymo = api.build_kymograph(tl, [(0, 0), (0, 6)])

    # api.get_calibration falls back cleanly on space x time axes (no crash).
    gcal = api.get_calibration(kymo)
    assert len(gcal) == 9
    assert gcal["unit"] == "µm"
    assert gcal["pixel_width"] == pytest.approx(0.5)
    assert gcal["pixel_height"] == pytest.approx(0.2)

    # _MacroRuntime get_pixel_size / get_voxel_size matches kymograph fallback (corpus #229).
    WindowManager.set_current_image(kymo)
    try:
        rt = scripting._MacroRuntime()
        unit, pw, ph, _pd = rt.get_pixel_size()
        assert unit == "µm"
        assert (pw, ph) == pytest.approx((0.5, 0.2))
        vx_w, vx_h, _vx_d, vx_u = rt.get_voxel_size()
        assert vx_u == "µm"
        assert (vx_w, vx_h) == pytest.approx((0.5, 0.2))
    finally:
        WindowManager.remove_image(kymo)

    # Explicit pixel_size / spacing overrides must bypass incompatible ImagePlus.calibration.
    rows = segmentation.measure_rois(kymo, [Roi(0, 0, 2, 2)], pixel_size=(1.0, 1.0), unit="px")
    assert rows[0]["area"] == pytest.approx(4.0)
    _, _, sp_sc, _ = single_cell._resolve_multichannel_planes(
        kymo, (kymo.height, kymo.width), channels=None, channel_names=None, spacing=(1.0, 1.0)
    )
    assert sp_sc == pytest.approx((1.0, 1.0))


def test_optics_resolve_bead_spacing_all_units_and_incompatible_z() -> None:
    imp = api.from_numpy(np.zeros((5, 8, 8), dtype=np.uint8), axes="ZYX", title="beads")
    cal = imp.get_local_calibration()
    cal.pixel_width = 0.1
    cal.pixel_height = 100.0
    cal.pixel_depth = 500.0
    cal.set_unit("um")
    cal.set_y_unit("NM")
    cal.set_z_unit("A")  # 500 Å = 0.05 µm
    ox, oy, oz, unit = optics._resolve_bead_spacing(imp, 3, None, None)
    assert (ox, oy, oz) == pytest.approx((0.1, 0.1, 0.05))
    assert unit == "µm"

    # Non-finite spacing falls back cleanly instead of passing +inf as µm.
    cal.pixel_width = float("inf")
    assert optics._resolve_bead_spacing(imp, 3, None, None)[3] == "pixel"

    # Incompatible Z unit on 3D stack must refuse rather than claiming pixels are µm.
    cal.pixel_width = 0.1
    cal.pixel_depth = 2.0
    cal.set_z_unit("pixel")
    with pytest.raises(ValueError, match="Incompatible spatial units"):
        optics._resolve_bead_spacing(imp, 3, None, None)
    # On 2D, inactive z_unit does not fail.
    ox2, oy2, oz2, unit2 = optics._resolve_bead_spacing(imp, 2, None, None)
    assert (ox2, oy2, oz2) == pytest.approx((0.1, 0.1, 0.1))
    assert unit2 == "µm"


def test_ome_zarr_unit_alias_roundtrip_pm_km_inch_px(tmp_path: pathlib.Path) -> None:
    imp = api.from_numpy(np.zeros((8, 8), dtype=np.uint8), title="pm_mix")
    cal = imp.get_local_calibration()
    cal.pixel_width = 0.5
    cal.set_unit("um")
    cal.pixel_height = 500_000.0
    cal.set_y_unit("pm")
    zp = tmp_path / "pm.ome.zarr"
    zarr_writer.save_ome_zarr(imp, zp)
    reopened = api.open_image(zp)
    gcal = api.get_calibration(reopened)
    assert gcal["unit"] == "µm"
    assert (gcal["pixel_width"], gcal["pixel_height"]) == pytest.approx((0.5, 0.5))

    # Case-insensitive and plural/abbrev aliases normalize consistently.
    assert readers._normalize_unit("NM") == "nm"
    assert readers._normalize_unit("MM") == "mm"
    assert readers._normalize_unit("INCH") == "inch"
    assert readers._normalize_unit("inches") == "inch"
    assert readers._normalize_unit("px") == "pixel"
    assert readers._normalize_unit("kilometer") == "km"
    assert readers._normalize_unit("picometer") == "pm"


def test_incompatible_mixed_units_refused_in_layer_b_and_layer_a_keeps_ij1_parity() -> None:
    imp = _mixed_unit_imp3d()
    imp.get_local_calibration().set_y_unit("pixel")
    with pytest.raises(ValueError, match="Incompatible spatial units"):
        volumes._calibration_spacing(imp)

    # Layer-A Analyzer.measure matches ImageJ 1.54p ImageStatistics.java:174-175 (no yunit conversion).
    imp2 = _mixed_unit_imp3d()
    imp2.set_roi(Roi(0, 0, 2, 2))
    rt = ResultsTable()
    Analyzer(imp2, measurements.AREA, rt).measure()
    assert rt.get_value("Area", 0) == pytest.approx(2 * 0.5 * 2 * 500.0)


def test_cleanroom_text_reader_tokens_and_edge_cases() -> None:
    sample = " +1.5,-2.5\r\n3\r4\r\r\n\n\x80word\u2019end "
    got = list(text_reader.tokens(sample))
    assert got == [
        (text_reader.TT_WORD, "+1.5"),
        (text_reader.TT_WORD, "-2.5"),
        (text_reader.TT_EOL, None),
        (text_reader.TT_WORD, "3"),
        (text_reader.TT_EOL, None),
        (text_reader.TT_WORD, "4"),
        (text_reader.TT_EOL, None),
        (text_reader.TT_EOL, None),
        (text_reader.TT_EOL, None),
        (text_reader.TT_WORD, "word\u2019end"),
    ]
    assert not hasattr(text_reader, "_NEED_CHAR")
    assert not hasattr(text_reader, "_SKIP_LF")

    # Exhaustive 0..256 code-point partition matching TextReader.java:102-109.
    for code in range(257):
        ch = chr(code)
        toks = list(text_reader.tokens(ch))
        if ch in ("\r", "\n"):
            assert toks == [(text_reader.TT_EOL, None)], f"code {code}"
        elif code == 43 or (45 <= code <= 127) or code >= 256:
            assert toks == [(text_reader.TT_WORD, ch)], f"code {code}"
        else:
            assert toks == [], f"code {code}"


def test_colocalization_inf_emits_no_runtime_warning() -> None:
    x = np.array([[0.0, 1.0, np.inf], [1.0, 2.0, 3.0]], dtype=np.float64)
    y = np.array([[0.0, 2.0, 3.0], [2.0, 4.0, 6.0]], dtype=np.float64)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        r = colocalization.pearson_r(x, y)
        costes = colocalization.costes_threshold(x, y)
        full = colocalization.colocalize(x, y, costes_randomizations=0)
    assert r == 0.0
    assert costes is not None
    assert full is not None
    assert not [w for w in caught if issubclass(w.category, RuntimeWarning)]


def test_zarr_v3_stricter_codec_and_key_encoding_validation(tmp_path: pathlib.Path) -> None:
    imp = api.from_numpy(np.zeros((4, 4), dtype=np.uint8), title="t")
    bad_docs = {
        "transpose_missing_order": (
            '{"zarr_format":3,"node_type":"array","shape":[4],"data_type":"uint8",'
            '"chunk_grid":{"name":"regular","configuration":{"chunk_shape":[4]}},'
            '"chunk_key_encoding":{"name":"default"},'
            '"codecs":[{"name":"transpose"},{"name":"bytes"}],"fill_value":0}'
        ),
        "gzip_bad_level": (
            '{"zarr_format":3,"node_type":"array","shape":[4],"data_type":"uint8",'
            '"chunk_grid":{"name":"regular","configuration":{"chunk_shape":[4]}},'
            '"chunk_key_encoding":{"name":"default"},'
            '"codecs":[{"name":"bytes"},{"name":"gzip","configuration":{"level":99}}],"fill_value":0}'
        ),
        "zstd_too_low": (
            '{"zarr_format":3,"node_type":"array","shape":[4],"data_type":"uint8",'
            '"chunk_grid":{"name":"regular","configuration":{"chunk_shape":[4]}},'
            '"chunk_key_encoding":{"name":"default"},'
            '"codecs":[{"name":"bytes"},{"name":"zstd","configuration":{"level":-131073}}],"fill_value":0}'
        ),
        "zstd_too_high": (
            '{"zarr_format":3,"node_type":"array","shape":[4],"data_type":"uint8",'
            '"chunk_grid":{"name":"regular","configuration":{"chunk_shape":[4]}},'
            '"chunk_key_encoding":{"name":"default"},'
            '"codecs":[{"name":"bytes"},{"name":"zstd","configuration":{"level":23}}],"fill_value":0}'
        ),
        "zstd_bool_level": (
            '{"zarr_format":3,"node_type":"array","shape":[4],"data_type":"uint8",'
            '"chunk_grid":{"name":"regular","configuration":{"chunk_shape":[4]}},'
            '"chunk_key_encoding":{"name":"default"},'
            '"codecs":[{"name":"bytes"},{"name":"zstd","configuration":{"level":true}}],"fill_value":0}'
        ),
        "bad_separator_default": (
            '{"zarr_format":3,"node_type":"array","shape":[4],"data_type":"uint8",'
            '"chunk_grid":{"name":"regular","configuration":{"chunk_shape":[4]}},'
            '"chunk_key_encoding":{"name":"default","configuration":{"separator":"banana"}},'
            '"codecs":[{"name":"bytes"}],"fill_value":0}'
        ),
        "bad_separator_v2": (
            '{"zarr_format":3,"node_type":"array","shape":[4],"data_type":"uint8",'
            '"chunk_grid":{"name":"regular","configuration":{"chunk_shape":[4]}},'
            '"chunk_key_encoding":{"name":"v2","configuration":{"separator":":"}},'
            '"codecs":[{"name":"bytes"}],"fill_value":0}'
        ),
        "extra_key_encoding_field": (
            '{"zarr_format":3,"node_type":"array","shape":[4],"data_type":"uint8",'
            '"chunk_grid":{"name":"regular","configuration":{"chunk_shape":[4]}},'
            '"chunk_key_encoding":{"name":"default","configuration":{"separator":"/","extra":1}},'
            '"codecs":[{"name":"bytes"}],"fill_value":0}'
        ),
    }
    for name, body in bad_docs.items():
        d = tmp_path / name
        d.mkdir()
        (d / "zarr.json").write_text(body, encoding="utf-8")
        (d / "notes.txt").write_text("keep", encoding="utf-8")
        with pytest.raises(ValueError, match="non-Zarr"):
            zarr_writer.save_ome_zarr(imp, d, overwrite=True)
        assert (d / "notes.txt").read_text(encoding="utf-8") == "keep"

    # Boundary valid zstd levels (-131072 and 22) pass _valid_v3_codecs.
    assert zarr_writer._valid_v3_codecs(
        [{"name": "bytes"}, {"name": "zstd", "configuration": {"level": -131072}}], 1
    )
    assert zarr_writer._valid_v3_codecs(
        [{"name": "bytes"}, {"name": "zstd", "configuration": {"level": 22}}], 1
    )


def test_format_inspect_text_strips_blank_resunit_none_marker(tmp_path: pathlib.Path) -> None:
    p = tmp_path / "none_unit.ome.tif"
    ome_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0" Name="none_unit">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYZCT" Type="uint8" '
        'SizeX="4" SizeY="4" SizeZ="1" SizeC="1" SizeT="1">'
        "<TiffData/>"
        "</Pixels></Image></OME>"
    )
    tifffile.imwrite(
        p,
        np.zeros((4, 4), dtype=np.uint8),
        description=ome_xml,
        resolution=(1.0, 1.0),
        resolutionunit=tifffile.RESUNIT.NONE,
    )
    meta = readers.inspect_metadata(p)
    text = cli_main.format_inspect_text(meta)
    assert "(unit:  )" not in text
    assert "(unit: -)" in text

    # display.render_image_html also avoids blank whitespace-only unit badges.
    blank_imp = api.from_numpy(np.zeros((4, 4), dtype=np.uint8), title="blank_u")
    bcal = blank_imp.get_local_calibration()
    bcal.pixel_width = 2.0
    bcal.pixel_height = 2.0
    bcal.set_unit(" ")
    html_out = display.render_image_html(blank_imp)
    assert "2&times;2 px/px" in html_out
    assert "  /px" not in html_out
