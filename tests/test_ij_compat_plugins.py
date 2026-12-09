"""Contract tests for ``ij.plugin`` and ``ij.plugin.filter``, the Jython-script shims.

The oracle is ``pyfiji.ij1`` itself: every shim call must produce exactly what the
corresponding ``pyfiji.ij1`` call produces, and the constants must be the same
objects. Two further contracts are asserted here because scripts depend on them:
the shims take wrapped ``ij.*`` objects and raw ``pyfiji.ij1`` objects alike, and
importing either module must not drag in PySide6.
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import analyzer as _ij1_analyzer
from pyfiji.ij1 import background_subtracter as _ij1_bs
from pyfiji.ij1 import channel_splitter as _ij1_cs
from pyfiji.ij1 import convolver as _ij1_convolver
from pyfiji.ij1 import edm as _ij1_edm
from pyfiji.ij1 import gaussian_blur as _ij1_gb
from pyfiji.ij1 import image_calculator as _ij1_calc
from pyfiji.ij1 import image_plus as _ij1_ip
from pyfiji.ij1 import maximum_finder as _ij1_mf
from pyfiji.ij1 import particle_analyzer as _ij1_pa
from pyfiji.ij1 import plugin_filter as _ij1_pf
from pyfiji.ij1 import rank_filters as _ij1_rank
from pyfiji.ij1 import results_table as _ij1_rt
from pyfiji.ij1 import z_projector as _ij1_zp

import ij.plugin
import ij.plugin.filter
from ij import ImagePlus
from ij._wrap import unwrap
from ij.measure import Measurements, ResultsTable
from ij.plugin import (
    ChannelSplitter,
    Concatenator,
    Duplicator,
    FolderOpener,
    HyperStackConverter,
    ImageCalculator,
    MontageMaker,
    PlugIn,
    RGBStackMerge,
    ZProjector,
)
from ij.plugin.filter import (
    EDM,
    Analyzer,
    BackgroundSubtracter,
    Convolver,
    GaussianBlur,
    MaximumFinder,
    ParticleAnalyzer,
    PlugInFilter,
    RankFilters,
)

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _square_plane():
    """An 8x8 GRAY8 plane with a 3x3 block of 255 at (2, 2)."""
    arr = np.zeros((8, 8), dtype=np.uint8)
    arr[2:5, 2:5] = 255
    return _ij1_ip.ImagePlus.from_array("square", arr).processor()


def _mask_imp():
    """A 32x32 GRAY8 image with two disjoint 255 squares, thresholded at 128."""
    arr = np.zeros((32, 32), dtype=np.uint8)
    arr[4:14, 4:14] = 255
    arr[20:25, 20:25] = 255
    imp = _ij1_ip.ImagePlus.from_array("mask", arr)
    imp.set_threshold(128, 255, 0)
    return imp


def _stack_imp(n: int = 4):
    """An ``n``-slice 6x6 GRAY8 stack whose slice ``k`` is filled with ``10 * (k + 1)``."""
    arr = np.stack([np.full((6, 6), 10 * (k + 1), dtype=np.uint8) for k in range(n)])
    imp = _ij1_ip.ImagePlus.from_array("stack", arr)
    imp.set_dimensions(1, n, 1)
    return imp


# ---------------------------------------------------------------------------
# 1. The modules import, and they import no GUI toolkit
# ---------------------------------------------------------------------------

def test_plugin_package_keeps_frame_and_filter_accessible() -> None:
    assert ij.plugin.frame.RoiManager is not None
    assert ij.plugin.filter.PlugInFilter is PlugInFilter
    assert "frame" in ij.plugin.__all__
    assert "filter" in ij.plugin.__all__


def test_modules_start_with_the_not_a_transcription_banner() -> None:
    for name in ("src/ij/plugin/__init__.py", "src/ij/plugin/filter.py"):
        text = (_REPO_ROOT / name).read_text(encoding="utf-8")
        assert text.startswith('"""NOT A TRANSCRIPTION — '), name


def test_importing_ij_plugin_does_not_import_pyside6(tmp_path: pathlib.Path) -> None:
    """A script importing the plugin shims must not pay for, or require, a GUI toolkit."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONPATH")}
    env["PYTHONPATH"] = str(_REPO_ROOT / "src")
    env["HOME"] = str(tmp_path)
    env["USERPROFILE"] = str(tmp_path)
    code = (
        "import sys\n"
        "import ij.plugin, ij.plugin.filter\n"
        "from ij.plugin import Duplicator, ZProjector\n"
        "from ij.plugin.filter import ParticleAnalyzer, GaussianBlur\n"
        "assert not [m for m in sys.modules if m.split('.')[0] == 'PySide6'], "
        "sorted(m for m in sys.modules if m.split('.')[0] == 'PySide6')\n"
        "print('clean')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(tmp_path), env=env, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip().endswith("clean")


# ---------------------------------------------------------------------------
# 2. Constants are the ij1 bindings, not copies
# ---------------------------------------------------------------------------

def test_pluginfilter_flags_match_pyfiji() -> None:
    assert PlugInFilter.DOES_8G == _ij1_pf.DOES_8G == 1
    assert PlugInFilter.DOES_8C == _ij1_pf.DOES_8C == 2
    assert PlugInFilter.DOES_16 == _ij1_pf.DOES_16 == 4
    assert PlugInFilter.DOES_32 == _ij1_pf.DOES_32 == 8
    assert PlugInFilter.DOES_RGB == _ij1_pf.DOES_RGB == 16
    assert PlugInFilter.DOES_ALL == _ij1_pf.DOES_ALL == 31
    assert PlugInFilter.DOES_STACKS == _ij1_pf.DOES_STACKS == 32
    assert PlugInFilter.SUPPORTS_MASKING == _ij1_pf.SUPPORTS_MASKING == 64
    assert PlugInFilter.NO_CHANGES == _ij1_pf.NO_CHANGES == 128
    assert PlugInFilter.NO_IMAGE_REQUIRED == _ij1_pf.NO_IMAGE_REQUIRED == 512
    assert PlugInFilter.ROI_REQUIRED == _ij1_pf.ROI_REQUIRED == 1024
    assert PlugInFilter.STACK_REQUIRED == _ij1_pf.STACK_REQUIRED == 2048
    assert PlugInFilter.DONE == _ij1_pf.DONE == 4096
    assert PlugInFilter.PARALLELIZE_STACKS == _ij1_pf.PARALLELIZE_STACKS == 32768
    assert PlugInFilter.FINAL_PROCESSING == _ij1_pf.FINAL_PROCESSING == 65536
    assert PlugInFilter.KEEP_THRESHOLD == _ij1_pf.KEEP_THRESHOLD == 131072
    assert PlugInFilter.PARALLELIZE_IMAGES == _ij1_pf.PARALLELIZE_IMAGES == 262144


def test_particle_analyzer_option_bits_match_pyfiji() -> None:
    for name in ("SHOW_RESULTS", "SHOW_SUMMARY", "SHOW_OUTLINES", "EXCLUDE_EDGE_PARTICLES",
                 "SHOW_ROI_MASKS", "SHOW_PROGRESS", "CLEAR_WORKSHEET", "RECORD_STARTS",
                 "DISPLAY_SUMMARY", "SHOW_NONE", "INCLUDE_HOLES", "ADD_TO_MANAGER",
                 "SHOW_MASKS", "FOUR_CONNECTED", "IN_SITU_SHOW", "SHOW_OVERLAY_OUTLINES",
                 "SHOW_OVERLAY_MASKS", "COMPOSITE_ROIS", "OVERLAY",
                 "NOTHING", "OUTLINES", "BARE_OUTLINES", "ELLIPSES", "MASKS", "ROI_MASKS",
                 "OVERLAY_OUTLINES", "OVERLAY_MASKS"):
        assert getattr(ParticleAnalyzer, name) == getattr(_ij1_pa, name), name
    assert ParticleAnalyzer.SHOW_NONE == 512
    assert ParticleAnalyzer.ADD_TO_MANAGER == 2048
    assert ParticleAnalyzer.OVERLAY_MASKS == 7


def test_analyzer_and_particle_analyzer_carry_the_measurements_flags() -> None:
    """ImageJ has both classes implement ``Measurements``; so do the shims."""
    assert issubclass(Analyzer, Measurements)
    assert issubclass(ParticleAnalyzer, Measurements)
    assert Analyzer.AREA == Measurements.AREA == 1
    assert ParticleAnalyzer.CENTROID == Measurements.CENTROID == 32


def test_rank_filter_and_maximum_finder_constants_match_pyfiji() -> None:
    assert (RankFilters.MEAN, RankFilters.MIN, RankFilters.MAX) == (0, 1, 2)
    assert (RankFilters.VARIANCE, RankFilters.MEDIAN, RankFilters.OUTLIERS) == (3, 4, 5)
    assert (RankFilters.DESPECKLE, RankFilters.REMOVE_NAN) == (6, 7)
    assert (RankFilters.OPEN, RankFilters.CLOSE, RankFilters.TOP_HAT) == (8, 9, 10)
    assert RankFilters.BRIGHT_OUTLIERS == _ij1_rank.BRIGHT_OUTLIERS == 0
    assert RankFilters.DARK_OUTLIERS == _ij1_rank.DARK_OUTLIERS == 1
    assert MaximumFinder.SINGLE_POINTS == _ij1_mf.SINGLE_POINTS == 0
    assert MaximumFinder.IN_TOLERANCE == _ij1_mf.IN_TOLERANCE == 1
    assert MaximumFinder.SEGMENTED == _ij1_mf.SEGMENTED == 2
    assert MaximumFinder.POINT_SELECTION == _ij1_mf.POINT_SELECTION == 3
    assert MaximumFinder.LIST == _ij1_mf.LIST == 4
    assert MaximumFinder.COUNT == _ij1_mf.COUNT == 5


def test_zprojector_method_constants_match_pyfiji() -> None:
    assert ZProjector.AVG_METHOD == _ij1_zp.AVG_METHOD == 0
    assert ZProjector.MAX_METHOD == _ij1_zp.MAX_METHOD == 1
    assert ZProjector.MIN_METHOD == _ij1_zp.MIN_METHOD == 2
    assert ZProjector.SUM_METHOD == _ij1_zp.SUM_METHOD == 3
    assert ZProjector.SD_METHOD == _ij1_zp.SD_METHOD == 4
    assert ZProjector.MEDIAN_METHOD == _ij1_zp.MEDIAN_METHOD == 5


def test_plugin_interfaces_are_overridable_stubs() -> None:
    with pytest.raises(NotImplementedError):
        PlugIn().run("")
    with pytest.raises(NotImplementedError):
        PlugInFilter().run(None)
    assert PlugInFilter().setup("", None) == PlugInFilter.DONE


# ---------------------------------------------------------------------------
# 3. The filters produce exactly what pyfiji.ij1 produces
# ---------------------------------------------------------------------------

def test_gaussian_blur_matches_pyfiji_and_softens_the_block() -> None:
    expected = _ij1_gb.GaussianBlur().blur_gaussian(_square_plane(), 1.0)
    got = GaussianBlur().blurGaussian(_square_plane(), 1.0)
    assert np.array_equal(np.asarray(got.pixels), np.asarray(expected.pixels))
    assert int(np.asarray(got.pixels).max()) == 199
    assert int(np.asarray(got.pixels)[0, 0]) == 1


def test_rank_filters_median_matches_pyfiji() -> None:
    expected = _ij1_rank.rank(_square_plane(), 1.0, _ij1_rank.MEDIAN)
    got = RankFilters().rank(_square_plane(), 1.0, RankFilters.MEDIAN)
    assert np.array_equal(np.asarray(got.pixels), np.asarray(expected.pixels))
    assert int(np.asarray(got.pixels).max()) == 255


def test_edm_to_edm_matches_pyfiji() -> None:
    expected = _ij1_edm.EDM().to_edm(_square_plane())
    got = EDM().toEDM(_square_plane())
    assert np.array_equal(np.asarray(got.pixels), np.asarray(expected.pixels))
    assert int(np.asarray(got.pixels).max()) == 2


def test_edm_make_float_edm_returns_a_gray32_plane() -> None:
    plane = _square_plane()
    got = EDM().makeFloatEDM(plane, 0, False)
    assert got.image_type == _ij1_ip.GRAY32
    assert np.asarray(got.pixels).dtype == np.float32
    expected = _ij1_edm.EDM().make_float_edm(_square_plane().pixels, 0, False)
    assert np.array_equal(np.asarray(got.pixels), np.asarray(expected))


def test_maximum_finder_finds_the_single_block_maximum() -> None:
    got = MaximumFinder().findMaxima(
        _square_plane(), 10.0, 0, MaximumFinder.SINGLE_POINTS, False, False
    )
    pixels = np.asarray(got.pixels)
    assert got.image_type == _ij1_ip.GRAY8
    assert int((pixels == 255).sum()) == 1
    assert pixels[3, 3] == 255


def test_maximum_finder_accepts_the_leading_strict_flag() -> None:
    """ImageJ 1.54's eight-argument door adds ``strict`` before ``threshold``."""
    lenient = MaximumFinder().findMaxima(
        _square_plane(), 10.0, False, _ij1_mf.NO_THRESHOLD,
        MaximumFinder.SINGLE_POINTS, False, False,
    )
    plain = MaximumFinder().findMaxima(
        _square_plane(), 10.0, _ij1_mf.NO_THRESHOLD, MaximumFinder.SINGLE_POINTS,
    )
    assert np.array_equal(np.asarray(lenient.pixels), np.asarray(plain.pixels))


def test_background_subtracter_matches_pyfiji() -> None:
    expected = _ij1_bs.rolling_ball_background(
        _square_plane(), 5.0, False, False, False, True, True
    )
    got = BackgroundSubtracter().rollingBallBackground(_square_plane(), 5.0)
    assert np.array_equal(np.asarray(got.pixels), np.asarray(expected.pixels))


def test_convolver_identity_kernel_is_a_no_op() -> None:
    kernel = [0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0]
    conv = Convolver()
    conv.setNormalize(False)
    got = conv.convolve(_square_plane(), kernel, 3, 3)
    assert np.array_equal(np.asarray(got.pixels), np.asarray(_square_plane().pixels))
    assert Convolver.getScale(kernel) == _ij1_convolver.get_scale(kernel) == 1.0


# ---------------------------------------------------------------------------
# 4. Analyzer and ParticleAnalyzer
# ---------------------------------------------------------------------------

def test_particle_analyzer_counts_two_particles_and_measures_their_area() -> None:
    rt = ResultsTable()
    pa = ParticleAnalyzer(ParticleAnalyzer.SHOW_NONE, Measurements.AREA, rt, 0.0, 1e9)
    assert pa.analyze(_mask_imp()) is True
    assert rt.size() == 2
    assert rt.getValue("Area", 0) == pytest.approx(100.0)
    assert rt.getValue("Area", 1) == pytest.approx(25.0)


def test_particle_analyzer_takes_a_wrapped_imageplus_and_a_raw_one_alike() -> None:
    raw = _mask_imp()
    rt_raw = ResultsTable()
    ParticleAnalyzer(ParticleAnalyzer.SHOW_NONE, Measurements.AREA, rt_raw, 0.0, 1e9).analyze(raw)
    wrapped = ImagePlus(_mask_imp())
    rt_wrapped = ResultsTable()
    ParticleAnalyzer(
        ParticleAnalyzer.SHOW_NONE, Measurements.AREA, rt_wrapped, 0.0, 1e9
    ).analyze(wrapped)
    assert rt_raw.size() == rt_wrapped.size() == 2
    assert rt_raw.getValue("Area", 0) == rt_wrapped.getValue("Area", 0)


def test_particle_analyzer_default_constructor_is_imagejs_no_argument_one() -> None:
    """``ParticleAnalyzer()`` must not decode a ``showChoice``; ``options=0`` must."""
    assert unwrap(ParticleAnalyzer()).called_by_plugin is False
    assert unwrap(ParticleAnalyzer(0)).called_by_plugin is True


def test_analyzer_measure_fills_the_results_table() -> None:
    imp = _ij1_ip.ImagePlus.from_array("flat", np.full((16, 16), 123, dtype=np.uint8))
    rt = ResultsTable()
    Analyzer(imp, Measurements.MEAN | Measurements.MIN_MAX, rt).measure()
    assert rt.size() == 1
    assert rt.getValue("Mean", 0) == pytest.approx(123.0)
    assert rt.getValue("Min", 0) == pytest.approx(123.0)
    assert rt.getValue("Max", 0) == pytest.approx(123.0)


def test_analyzer_statics_round_trip_through_pyfiji() -> None:
    before = _ij1_analyzer.get_measurements()
    before_precision = _ij1_analyzer.get_precision()
    try:
        Analyzer.setMeasurements(Measurements.AREA | Measurements.PERIMETER)
        assert Analyzer.getMeasurements() == _ij1_analyzer.get_measurements()
        assert Analyzer.getMeasurements() == Measurements.AREA | Measurements.PERIMETER
        Analyzer.setPrecision(5)
        assert Analyzer.getPrecision() == _ij1_analyzer.get_precision() == 5
        table = _ij1_rt.ResultsTable()
        Analyzer.setResultsTable(table)
        assert unwrap(Analyzer.getResultsTable()) is table
    finally:
        _ij1_analyzer.set_measurements(before)
        _ij1_analyzer.set_precision(before_precision)
        _ij1_analyzer.set_results_table(None)


# ---------------------------------------------------------------------------
# 5. ij.plugin's stack and image classes
# ---------------------------------------------------------------------------

def test_duplicator_run_returns_a_wrapped_imageplus() -> None:
    imp = ImagePlus(_stack_imp())
    dup = Duplicator().run(imp)
    assert isinstance(dup, ImagePlus)
    assert dup.getWidth() == 6 and dup.getStackSize() == 4
    assert unwrap(dup) is not unwrap(imp)


def test_duplicator_run_with_a_slice_range() -> None:
    dup = Duplicator().run(_stack_imp(), 2, 3)
    assert dup.getStackSize() == 2
    assert int(np.asarray(unwrap(dup).processor().pixels).flat[0]) == 20


def test_zprojector_static_run_averages_the_stack() -> None:
    proj = ZProjector.run(_stack_imp(), "avg")
    assert isinstance(proj, ImagePlus)
    assert int(np.asarray(unwrap(proj).processor().pixels).flat[0]) == 25  # (10+20+30+40)/4


def test_zprojector_static_run_honours_method_and_range() -> None:
    assert int(np.asarray(
        unwrap(ZProjector.run(_stack_imp(), "max")).processor().pixels).flat[0]) == 40
    assert int(np.asarray(
        unwrap(ZProjector.run(_stack_imp(), "min")).processor().pixels).flat[0]) == 10
    assert int(np.asarray(
        unwrap(ZProjector.run(_stack_imp(), "avg", 1, 2)).processor().pixels).flat[0]) == 15


def test_zprojector_static_run_rejects_an_unknown_method() -> None:
    with pytest.raises(ValueError, match="Invalid projection method"):
        ZProjector.run(_stack_imp(), "mode")


def test_zprojector_instance_api_matches_the_static_door() -> None:
    zp = ZProjector(_stack_imp())
    zp.setMethod(ZProjector.MAX_METHOD)
    zp.setStartSlice(1)
    zp.setStopSlice(4)
    zp.doProjection()
    got = zp.getProjection()
    assert isinstance(got, ImagePlus)
    assert int(np.asarray(unwrap(got).processor().pixels).flat[0]) == 40


def test_channel_splitter_splits_and_fetches_a_channel() -> None:
    imp = _stack_imp(3)
    imp.set_dimensions(3, 1, 1)
    parts = ChannelSplitter.split(imp)
    assert len(parts) == 3
    assert all(isinstance(p, ImagePlus) for p in parts)
    # ImageJ's getChannel returns an ImageStack, not an ImagePlus.
    expected = _ij1_cs.get_channel(imp, 2)
    got = ChannelSplitter.getChannel(imp, 2)
    assert type(got) is type(expected)
    assert got.size() == expected.size() == 1


def test_rgb_stack_merge_merges_three_channels() -> None:
    def flat(title, value):
        return _ij1_ip.ImagePlus.from_array(title, np.full((6, 6), value, dtype=np.uint8))

    images = [flat("r", 200), flat("g", 100), flat("b", 50)]
    merged = RGBStackMerge.mergeChannels(images, True)
    assert isinstance(merged, ImagePlus)
    assert merged.getWidth() == 6


def test_image_calculator_add_matches_pyfiji() -> None:
    a = _ij1_ip.ImagePlus.from_array("a", np.full((6, 6), 20, dtype=np.uint8))
    b = _ij1_ip.ImagePlus.from_array("b", np.full((6, 6), 30, dtype=np.uint8))
    got = ImageCalculator.run(a, b, "Add create")
    expected = _ij1_calc.run(
        _ij1_ip.ImagePlus.from_array("a", np.full((6, 6), 20, dtype=np.uint8)),
        _ij1_ip.ImagePlus.from_array("b", np.full((6, 6), 30, dtype=np.uint8)),
        "Add create",
    )
    assert isinstance(got, ImagePlus)
    assert int(np.asarray(unwrap(got).processor().pixels).flat[0]) == 50
    assert np.array_equal(
        np.asarray(unwrap(got).processor().pixels), np.asarray(expected.processor().pixels)
    )


def test_image_calculator_accepts_the_legacy_operation_first_order() -> None:
    a = _ij1_ip.ImagePlus.from_array("a", np.full((6, 6), 20, dtype=np.uint8))
    b = _ij1_ip.ImagePlus.from_array("b", np.full((6, 6), 5, dtype=np.uint8))
    got = ImageCalculator.run("Subtract create", a, b)
    assert int(np.asarray(unwrap(got).processor().pixels).flat[0]) == 15


def test_image_calculator_rejects_a_wrong_argument_count() -> None:
    with pytest.raises(TypeError):
        ImageCalculator.run(_stack_imp(), _stack_imp())


def test_concatenator_joins_two_stacks() -> None:
    joined = Concatenator.run(_stack_imp(2), _stack_imp(3))
    assert isinstance(joined, ImagePlus)
    assert joined.getStackSize() == 5


def test_concatenator_instance_concatenate_keeps_sources() -> None:
    parts = [_stack_imp(2), _stack_imp(2)]
    joined = Concatenator().concatenate(parts, True)
    assert joined.getStackSize() == 4


def test_hyperstack_converter_sets_the_dimensions() -> None:
    imp = _stack_imp(6)
    got = HyperStackConverter.toHyperStack(imp, 2, 3, 1)
    assert isinstance(got, ImagePlus)
    assert (got.getNChannels(), got.getNSlices(), got.getNFrames()) == (2, 3, 1)


def test_montage_maker_lays_the_stack_out_in_a_grid() -> None:
    montage = MontageMaker().makeMontage2(_stack_imp(4), 2, 2, 1.0, 1, 4, 1, 0, False)
    assert isinstance(montage, ImagePlus)
    assert (montage.getWidth(), montage.getHeight()) == (12, 12)
    pixels = np.asarray(unwrap(montage).processor().pixels)
    assert int(pixels[0, 0]) == 10
    assert int(pixels[0, 6]) == 20
    assert int(pixels[6, 0]) == 30
    assert int(pixels[6, 6]) == 40


def test_folder_opener_open_is_a_static_two_argument_door() -> None:
    import inspect

    sig = inspect.signature(FolderOpener.open)
    assert list(sig.parameters) == ["path", "options"]
    assert isinstance(inspect.getattr_static(FolderOpener, "open"), staticmethod)
