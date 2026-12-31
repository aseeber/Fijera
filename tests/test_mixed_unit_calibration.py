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

    # 12. scripting get_pixel_size / get_voxel_size & 13. bioimaging_plugins 3D segmentation
    WindowManager.set_current_image(imp)
    try:
        runtime = scripting._MacroRuntime()
        ps_unit, ps_w, ps_h, ps_d = runtime.get_pixel_size()
        assert ps_unit == "µm"
        assert (ps_w, ps_h, ps_d) == pytest.approx((0.5, 0.5, 1.0))
        vx_w, vx_h, vx_d, vx_unit = runtime.get_voxel_size()
        assert vx_unit == "µm"
        assert (vx_w, vx_h, vx_d) == pytest.approx((0.5, 0.5, 1.0))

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


def test_colocalization_inf_emits_no_runtime_warning() -> None:
    x = np.array([[0.0, 1.0, np.inf]], dtype=np.float64)
    y = np.array([[0.0, 2.0, 3.0]], dtype=np.float64)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        r = colocalization.pearson_r(x, y)
    assert r == 0.0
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
        "bad_separator": (
            '{"zarr_format":3,"node_type":"array","shape":[4],"data_type":"uint8",'
            '"chunk_grid":{"name":"regular","configuration":{"chunk_shape":[4]}},'
            '"chunk_key_encoding":{"name":"default","configuration":{"separator":"banana"}},'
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


def test_format_inspect_text_strips_blank_resunit_none_marker(tmp_path: pathlib.Path) -> None:
    p = tmp_path / "none_unit.tif"
    tifffile.imwrite(
        p,
        np.zeros((4, 4), dtype=np.uint8),
        resolution=(1.0, 1.0),
        resolutionunit=tifffile.RESUNIT.NONE,
    )
    meta = {
        "path": str(p),
        "format": "TIFF",
        "shape": [4, 4],
        "axes": "YX",
        "dtype": "uint8",
        "dims": {"x": 4, "y": 4, "z": 1, "c": 1, "t": 1},
        "voxel_size": {"x": 1.0, "y": 1.0},
        "voxel_units": {"x": " ", "y": " "},
        "unit": " ",
    }
    text = cli_main.format_inspect_text(meta)
    assert "(unit: -)" in text
    assert "(unit:  )" not in text
