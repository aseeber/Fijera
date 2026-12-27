"""NOT A TRANSCRIPTION — Zero-Qt deterministic smoke tests for all ``fijera.api`` sample datasets."""
from __future__ import annotations

import hashlib
import os
import pathlib
import subprocess
import sys
from typing import Any

import numpy as np
import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

_QT_PREFIXES = ("PySide6", "shiboken6", "pyfiji.ui")


class _BlockQt:
    """Meta-path finder forbidding Qt/UI imports during sample smoke tests."""

    def find_spec(self, fullname: str, path=None, target=None):
        if fullname in _QT_PREFIXES or fullname.startswith(
            tuple(f"{prefix}." for prefix in _QT_PREFIXES)
        ):
            raise AssertionError(f"Unexpected Qt/UI import: {fullname}")
        return None


_top_blocker = _BlockQt()
sys.meta_path.insert(0, _top_blocker)
try:
    from fijera import api
    from fijera.ext.samples import (
        list_samples as ext_list_samples,
        sample_ground_truth,
    )
    from pyfiji.ij1 import analyzer, macro, opener
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager
finally:
    if _top_blocker in sys.meta_path:
        sys.meta_path.remove(_top_blocker)

_CANONICAL_NAMES = (
    "blobs",
    "nuclei",
    "cells_2ch",
    "zstack_beads",
    "timelapse_spots",
)

_SAMPLE_SPECS: dict[str, dict[str, Any]] = {
    "blobs": {
        "title": "blobs.tif",
        "arr_shape": (256, 256),
        "planes_shape": (1, 1, 1, 256, 256),
        "dtype": "uint8",
        "axes": "YX",
        "min_bounds": (0, 20),
        "max_bounds": (200, 254),
        "sha256": "3b27992961d3591a28f0d6d6e6670fa093ab680ea85243adefc3fa00656dcb82",
    },
    "nuclei": {
        "title": "nuclei.tif",
        "arr_shape": (256, 256),
        "planes_shape": (1, 1, 1, 256, 256),
        "dtype": "uint16",
        "axes": "YX",
        "min_bounds": (400, 900),
        "max_bounds": (20000, 65534),
        "sha256": "ea52815244c0ab486621e11cace95906b2e4a9d5e43d601ac197d9ab1da9944a",
    },
    "cells_2ch": {
        "title": "cells_2ch.ome.tif",
        "arr_shape": (2, 128, 128),
        "planes_shape": (1, 1, 2, 128, 128),
        "dtype": "uint16",
        "axes": "CYX",
        "min_bounds": (200, 650),
        "max_bounds": (20000, 65534),
        "sha256": "95465be2614e7267027212e26a37ac5bdc9cc311845c862dca7b7971f9b26614",
    },
    "zstack_beads": {
        "title": "zstack_beads.tif",
        "arr_shape": (9, 96, 96),
        "planes_shape": (1, 9, 1, 96, 96),
        "dtype": "uint16",
        "axes": "ZYX",
        "min_bounds": (200, 450),
        "max_bounds": (20000, 65534),
        "sha256": "1ef98c917d9cbb3863247d2d09d3bc1894d726a5432fc7def15c0bf7b86e349e",
    },
    "timelapse_spots": {
        "title": "timelapse_spots.tif",
        "arr_shape": (8, 96, 96),
        "planes_shape": (8, 1, 1, 96, 96),
        "dtype": "uint8",
        "axes": "TYX",
        "min_bounds": (0, 20),
        "max_bounds": (200, 254),
        "sha256": "d1ad3e9fbb415631ac6b485f051302a19e0e50a22fca46618d9944756a39422e",
    },
}


def _qt_loaded() -> set[str]:
    return {
        m
        for m in sys.modules
        if m in _QT_PREFIXES
        or m.startswith(tuple(f"{prefix}." for prefix in _QT_PREFIXES))
    }


def _pixel_sha256(arr: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def _reset_ij1_state() -> None:
    opener.clear_extra_readers()
    opener.clear_tiff_postprocessors()
    WindowManager.reset()
    IJ.cleanup()
    IJ.logs.clear()
    analyzer.get_results_table().reset()
    macro.reset_abort()
    macro.set_options(None)


@pytest.fixture(autouse=True)
def _isolated_zero_qt_session():
    before_qt = _qt_loaded()
    blocker = _BlockQt()
    sys.meta_path.insert(0, blocker)
    _reset_ij1_state()
    try:
        yield
        after_qt = _qt_loaded()
        assert after_qt == before_qt, (
            f"Unexpected Qt modules loaded: {sorted(after_qt - before_qt)}"
        )
    finally:
        if blocker in sys.meta_path:
            sys.meta_path.remove(blocker)
        _reset_ij1_state()


@pytest.fixture(scope="module")
def _loaded_samples() -> dict[str, tuple[Any, dict[str, Any], np.ndarray]]:
    loaded: dict[str, tuple[Any, dict[str, Any], np.ndarray]] = {}
    for name in _CANONICAL_NAMES:
        imp = api.sample_image(name)
        gt = sample_ground_truth(name)
        arr = api.to_numpy(imp)
        loaded[name] = (imp, gt, arr)
    return loaded


def test_list_samples_matches_canonical_set() -> None:
    names = api.list_samples()
    assert names == _CANONICAL_NAMES
    assert ext_list_samples() == names
    assert set(_SAMPLE_SPECS) == set(names)


@pytest.mark.parametrize("name", _CANONICAL_NAMES)
def test_sample_deterministic_pixels_bounds_and_ground_truth(
    name: str,
    _loaded_samples: dict[str, tuple[Any, dict[str, Any], np.ndarray]],
) -> None:
    spec = _SAMPLE_SPECS[name]
    imp, gt, arr = _loaded_samples[name]
    imp_repeat = api.sample_image(name)

    assert imp is not imp_repeat
    assert imp.title == gt["title"] == spec["title"]
    assert tuple(imp.planes.shape) == spec["planes_shape"]

    arr_repeat = api.to_numpy(imp_repeat)
    assert arr.shape == spec["arr_shape"]
    assert str(arr.dtype) == gt["dtype"] == spec["dtype"]
    assert np.isfinite(arr).all()

    lo_min, hi_min = spec["min_bounds"]
    lo_max, hi_max = spec["max_bounds"]
    assert lo_min <= int(arr.min()) <= hi_min
    assert lo_max <= int(arr.max()) <= hi_max

    digest = _pixel_sha256(arr)
    assert digest == spec["sha256"]
    assert _pixel_sha256(arr_repeat) == digest

    assert gt["name"] == name
    assert gt["axes"] == spec["axes"]
    cal = api.get_calibration(imp)
    gt_cal = gt["calibration"]
    assert cal["unit"] == gt_cal["unit"] == "µm"
    assert cal["pixel_width"] == pytest.approx(gt_cal["pixel_width"])
    assert cal["pixel_height"] == pytest.approx(gt_cal["pixel_height"])
    assert cal["pixel_depth"] == pytest.approx(gt_cal["pixel_depth"])
    assert cal["frame_interval"] == pytest.approx(gt_cal["frame_interval"])

    if name == "blobs":
        assert gt["dark_background"] is True
        assert gt["expected_count"] == 20
        assert len(gt["centroids"]) == 20
        assert float(arr.max()) > gt["foreground_peak_min"]
        assert float(np.percentile(arr, 10)) < 25.0
    elif name == "nuclei":
        assert gt["expected_count"] == 16
        assert gt["distinct_nuclei"] == 16
        assert len(gt["centroids"]) == 16
    elif name == "cells_2ch":
        assert gt["channels"] == 2
        assert gt["channel_names"] == ["DAPI", "GFP"]
        assert gt["expected_count"] == 9
        assert gt["expected_coloc"] == 6
        assert imp.composite is True
        assert imp.get_prop("OME.ChannelNames") == "DAPI\nGFP"
        assert float(arr[0].max()) > float(np.median(arr[0])) * 10.0
        assert float(arr[1].max()) > float(np.median(arr[1])) * 10.0
    elif name == "zstack_beads":
        assert gt["slices"] == 9
        assert gt["peak_slice"] == 5
        assert gt["peak_slice_index"] == 4
        assert gt["expected_count"] == 8
        assert len(gt["bead_centers"]) == 8
        slice_means = arr.mean(axis=(1, 2))
        assert int(np.argmax(slice_means)) == gt["peak_slice_index"]
    elif name == "timelapse_spots":
        assert gt["frames"] == 8
        assert gt["frame_interval"] == pytest.approx(2.0)
        assert gt["time_unit"] == "s"
        assert gt["blinking_off_frames"] == [2, 5]
        assert gt["expected_count_per_frame"] == [6, 6, 5, 6, 6, 5, 6, 6]
        frame_means = arr.mean(axis=(1, 2))
        off = set(gt["blinking_off_frames"])
        on_min = min(float(frame_means[i]) for i in range(8) if i not in off)
        for i in off:
            assert float(frame_means[i]) < on_min


def test_offline_nuclei_api_pipeline_smoke(
    _loaded_samples: dict[str, tuple[Any, dict[str, Any], np.ndarray]],
) -> None:
    nuc, gt, _ = _loaded_samples["nuclei"]
    px_w = float(gt["calibration"]["pixel_width"])

    labels = api.segment_nuclei(nuc)
    assert labels.shape == (256, 256)
    assert np.issubdtype(labels.dtype, np.integer)
    assert int(labels.max()) == gt["expected_count"] == 16

    rois = api.labels_to_rois(labels)
    assert len(rois) == gt["expected_count"]

    rows = api.measure_rois(nuc, rois)
    assert len(rows) == gt["expected_count"]
    for row in rows:
        assert row["area"] > 0.0
        assert row["mean"] > 1000.0
        assert row["unit"] == gt["calibration"]["unit"]
        assert 0.0 < row["centroid_x"] < 256 * px_w
        assert 0.0 < row["centroid_y"] < 256 * px_w

    methods = api.generate_methods_text(
        images=nuc,
        steps=["segment_nuclei", "labels_to_rois", "measure_rois"],
    )
    assert "Fijera" in methods
    assert "nuclei.tif" in methods
    assert "segment_nuclei" in methods
    assert "labels_to_rois" in methods
    assert "measure_rois" in methods
    assert "QUAREP-LiMi" in methods


def test_sample_images_smoke_subprocess_zero_qt() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC_ROOT)
    probe = (
        "import sys; "
        "from fijera import api; "
        "assert api.list_samples() == ('blobs', 'nuclei', 'cells_2ch', 'zstack_beads', 'timelapse_spots'); "
        "nuc = api.sample_image('nuclei'); "
        "crop = api.from_numpy(api.to_numpy(nuc)[:96, :96], title='nuclei.tif'); "
        "labels = api.segment_nuclei(crop); "
        "rois = api.labels_to_rois(labels); "
        "rows = api.measure_rois(crop, rois); "
        "assert len(rows) >= 1; "
        "txt = api.generate_methods_text(images=crop, steps=['segment_nuclei', 'labels_to_rois', 'measure_rois']); "
        "assert 'nuclei.tif' in txt; "
        "qt = [m for m in sys.modules if m in ('PySide6', 'shiboken6', 'pyfiji.ui') or m.startswith(('PySide6.', 'shiboken6.', 'pyfiji.ui.'))]; "
        "assert not qt, f'Unexpected Qt modules loaded: {qt}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
