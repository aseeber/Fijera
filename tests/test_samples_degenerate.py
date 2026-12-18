"""Pure-offline, zero-Qt degenerate-input suite for ``pyfiji.ext.samples``."""
from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext.samples import list_samples, load_sample, sample_ground_truth

_NAMES = ("blobs", "nuclei", "cells_2ch", "zstack_beads", "timelapse_spots")


@pytest.fixture(scope="module")
def loaded():
    return {n: load_sample(n) for n in _NAMES}


@pytest.fixture(scope="module")
def truths():
    return {n: sample_ground_truth(n) for n in _NAMES}


def test_list_samples_canonical():
    assert list_samples() == _NAMES


@pytest.mark.parametrize(
    "bad", [None, 123, "", "   ", "unknown_sample", "dir/blobs.tif", "blobs.tif.tif"]
)
def test_invalid_names_raise(bad):
    with pytest.raises(ValueError):
        load_sample(bad)
    with pytest.raises(ValueError):
        sample_ground_truth(bad)


def test_blobs_with_paren_suffix_is_unknown():
    # "(1)" is stripped to " 1", which is not an alias.
    with pytest.raises(ValueError):
        sample_ground_truth("Blobs (1)")


@pytest.mark.parametrize(
    ("alias", "expected"),
    [
        ("BLOBS", "blobs"),
        (" blobs ", "blobs"),
        ("blobs.tif", "blobs"),
        ("cells-2ch", "cells_2ch"),
        ("2ch", "cells_2ch"),
        ("nuclei.ome.tiff", "nuclei"),
        ("Z-Stack-Beads", "zstack_beads"),
        ("spots", "timelapse_spots"),
    ],
)
def test_aliases_resolve(alias, expected):
    assert sample_ground_truth(alias)["name"] == expected


def test_load_sample_deterministic_and_isolated():
    a = load_sample("blobs")
    b = load_sample("blobs")
    pa = np.array(a.planes.plane(0, 0, 0))
    pb = np.array(b.planes.plane(0, 0, 0))
    assert pa.tobytes() == pb.tobytes()
    assert a is not b
    snapshot = pb.copy()
    a.planes.plane(0, 0, 0)[...] = 0
    c = load_sample("blobs")
    assert np.array_equal(np.array(c.planes.plane(0, 0, 0)), snapshot)


def test_ground_truth_mutation_does_not_leak():
    t = sample_ground_truth("blobs")
    n_cent = len(t["centroids"])
    t["centroids"].append((0.0, 0.0))
    t["centroids"][0] = (-1.0, -1.0)
    t["calibration"]["unit"] = "XX"
    t["shape"] = None
    t["extra"] = 1
    t2 = sample_ground_truth("blobs")
    assert len(t2["centroids"]) == n_cent
    assert t2["centroids"][0] != (-1.0, -1.0)
    assert t2["calibration"]["unit"] == "µm"
    assert t2["shape"] == (256, 256)
    assert "extra" not in t2


@pytest.mark.parametrize("name", _NAMES)
def test_shape_dtype_cal_match_truth(name, loaded, truths):
    imp, t = loaded[name], truths[name]
    assert tuple(imp.planes.shape) == t["shape"] or (
        tuple(imp.planes.shape)[-2:] == t["shape"]
    )
    assert str(imp.planes.dtype) == t["dtype"]
    assert imp.title == t["title"]
    assert t["calibration"]["unit"] == "µm"
    assert imp.calibration.unit == "µm"
    assert imp.calibration.pixel_width == t["calibration"]["pixel_width"]


def test_exact_planes_shapes(loaded):
    assert tuple(loaded["blobs"].planes.shape) == (1, 1, 1, 256, 256)
    assert tuple(loaded["nuclei"].planes.shape) == (1, 1, 1, 256, 256)
    assert tuple(loaded["cells_2ch"].planes.shape) == (1, 1, 2, 128, 128)
    assert tuple(loaded["zstack_beads"].planes.shape) == (1, 9, 1, 96, 96)
    assert tuple(loaded["timelapse_spots"].planes.shape) == (8, 1, 1, 96, 96)


def test_cells_2ch_composite(loaded, truths):
    imp = loaded["cells_2ch"]
    assert imp.composite
    assert len(imp.luts) == 2
    assert imp.get_prop("OME.ChannelNames") == "DAPI\nGFP"
    assert truths["cells_2ch"]["channel_names"] == ["DAPI", "GFP"]
    assert truths["cells_2ch"]["expected_coloc"] == 6
    assert not np.array_equal(imp.luts[0].palette, imp.luts[1].palette)


def test_zstack_peak_slice(loaded, truths):
    imp, t = loaded["zstack_beads"], truths["zstack_beads"]
    means = [
        float(np.mean(np.asarray(imp.planes.plane(0, z, 0), dtype=np.float64)))
        for z in range(9)
    ]
    assert int(np.argmax(means)) == t["peak_slice_index"] == t["peak_slice"] - 1


def test_timelapse_truth(truths):
    t = truths["timelapse_spots"]
    assert t["frames"] == 8
    assert len(t["expected_count_per_frame"]) == 8
    assert t["time_unit"] == "s"
    for f in t["blinking_off_frames"]:
        assert t["expected_count_per_frame"][f] == 5


@pytest.mark.parametrize(
    ("name", "key"),
    [("blobs", "centroids"), ("nuclei", "centroids"), ("zstack_beads", "bead_centers")],
)
def test_centroids_inside_bounds(name, key, truths):
    t = truths[name]
    h, w = t["shape"][-2:]
    pts = t[key]
    assert len(pts) == t["expected_count"]
    for cy, cx in pts:
        assert 0.0 < cy < h
        assert 0.0 < cx < w


def test_no_saturation_clip(loaded):
    blobs = np.asarray(loaded["blobs"].planes.plane(0, 0, 0))
    nuclei = np.asarray(loaded["nuclei"].planes.plane(0, 0, 0))
    assert blobs.max() < 255
    assert nuclei.max() < 65535


def test_zero_qt_subprocess():
    code = (
        "import sys\n"
        "from pyfiji.ext.samples import list_samples, load_sample\n"
        "assert len(list_samples()) == 5\n"
        "imp = load_sample('blobs')\n"
        "assert imp.planes.shape == (1, 1, 1, 256, 256)\n"
        "bad = [m for m in ('PySide6', 'shiboken6', 'pyfiji.ui') if m in sys.modules]\n"
        "assert not bad, bad\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert res.returncode == 0, res.stderr
