"""Zero-Qt contract & degenerate-input suite for axis-aware 2D–5D hyperstack ops in `pyfiji.ext.volumes`."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np
import pytest
import tifffile

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


class BlockQt:
    """Meta-path finder that forbids importing `PySide6` in zero-Qt contract tests."""

    def find_spec(self, fullname: str, path=None, target=None):
        if fullname == "PySide6" or fullname.startswith("PySide6."):
            raise AssertionError(f"Unexpected PySide6 import: {fullname}")
        return None


_import_blocker = BlockQt()
sys.meta_path.insert(0, _import_blocker)
try:
    from pyfiji.ext import volumes
    from pyfiji.ij1 import composite_image
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32
finally:
    if _import_blocker in sys.meta_path:
        sys.meta_path.remove(_import_blocker)


@pytest.fixture(autouse=True)
def _block_qt_meta_path():
    before_qt = {m for m in sys.modules if m == "PySide6" or m.startswith("PySide6.")}
    blocker = BlockQt()
    sys.meta_path.insert(0, blocker)
    try:
        yield
        after_qt = {m for m in sys.modules if m == "PySide6" or m.startswith("PySide6.")}
        assert after_qt == before_qt, f"Unexpected PySide6 modules loaded: {sorted(after_qt - before_qt)}"
    finally:
        if blocker in sys.meta_path:
            sys.meta_path.remove(blocker)


def test_cleared_env_subprocess_has_no_pyside6() -> None:
    """Importing and exercising `pyfiji.ext.volumes` in a cleared-env subprocess loads zero Qt."""
    clean_env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in ("SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "HOME")
    }
    code = (
        "import sys; "
        f"sys.path.insert(0, {str(SRC_ROOT)!r}); "
        "from pyfiji.ext import volumes; "
        "arr = __import__('numpy').arange(24, dtype='uint8').reshape(2, 3, 4); "
        "imp = volumes.numpy_to_image_axes(arr, axes='CYX', channel_colors=['red', 'green']); "
        "assert len(volumes.split_channels(imp)) == 2; "
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]; "
        "assert not qt and 'PySide6' not in sys.modules, qt"
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-c", code],
        env=clean_env,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 1. Axis-aware NumPy <-> ImagePlus round-trips
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("axes", "shape", "expected_5d"),
    [
        ("TCZYX", (2, 3, 4, 5, 6), (2, 4, 3, 5, 6)),
        ("TZCYX", (2, 4, 3, 5, 6), (2, 4, 3, 5, 6)),
        ("CZYX", (3, 4, 5, 6), (1, 4, 3, 5, 6)),
        ("TZYX", (2, 4, 5, 6), (2, 4, 1, 5, 6)),
        ("TCYX", (2, 3, 5, 6), (2, 1, 3, 5, 6)),
        ("ZCYX", (4, 3, 5, 6), (1, 4, 3, 5, 6)),
        ("ZYX", (4, 5, 6), (1, 4, 1, 5, 6)),
        ("CYX", (3, 5, 6), (1, 1, 3, 5, 6)),
        ("TYX", (2, 5, 6), (2, 1, 1, 5, 6)),
        ("YXC", (5, 6, 3), (1, 1, 3, 5, 6)),
        ("YX", (5, 6), (1, 1, 1, 5, 6)),
    ],
)
def test_numpy_image_axes_round_trip(
    axes: str,
    shape: tuple[int, ...],
    expected_5d: tuple[int, int, int, int, int],
) -> None:
    arr = np.arange(int(np.prod(shape)), dtype=np.uint16).reshape(shape)
    imp = volumes.numpy_to_image_axes(arr, title="rt", axes=axes.lower())
    assert imp.planes.shape == expected_5d
    assert imp.image_type == GRAY16
    if imp.n_channels > 1 and (imp.n_slices > 1 or imp.n_frames > 1):
        assert imp.open_as_hyperstack is True

    back = volumes.image_to_numpy_axes(imp, axes=axes)
    assert back.shape == shape
    assert back.dtype == np.uint16
    np.testing.assert_array_equal(back, arr)

    back_copy = volumes.image_to_numpy_axes(imp, axes=axes, copy=True)
    assert back_copy.flags["C_CONTIGUOUS"]
    assert not np.shares_memory(back_copy, imp.planes.array)
    np.testing.assert_array_equal(back_copy, arr)


def test_default_axes_none_matches_api_views_and_rgb() -> None:
    # 2D zero-copy view when copy=False
    arr2d = np.arange(12, dtype=np.uint8).reshape(3, 4)
    imp2d = volumes.numpy_to_image_axes(arr2d)
    view2d = volumes.image_to_numpy_axes(imp2d, copy=False)
    assert view2d.shape == (3, 4)
    assert np.shares_memory(view2d, imp2d.planes.array)
    copy2d = volumes.image_to_numpy_axes(imp2d, copy=True)
    assert not np.shares_memory(copy2d, imp2d.planes.array)
    np.testing.assert_array_equal(copy2d, arr2d)

    # 2D via explicit axes="YX" copy=False is also a view
    view_ax = volumes.image_to_numpy_axes(imp2d, axes="yx", copy=False)
    assert view_ax.shape == (3, 4)
    assert np.shares_memory(view_ax, imp2d.planes.array)

    # 3D Z-stack and 5D hyperstack defaults + slice_index + hyperstack=True
    arr3d = np.arange(24, dtype=np.float32).reshape(2, 3, 4)
    imp3d = volumes.numpy_to_image_axes(arr3d)
    assert imp3d.planes.shape == (1, 2, 1, 3, 4)
    assert volumes.image_to_numpy_axes(imp3d).shape == (2, 3, 4)
    assert volumes.image_to_numpy_axes(imp3d, hyperstack=True).shape == (1, 2, 1, 3, 4)
    np.testing.assert_array_equal(volumes.image_to_numpy_axes(imp3d, slice_index=2), arr3d[1])

    # COLOR_RGB: YXC, CYX, TCZYX, axes=None (3D, 4D stack, 6D hyperstack)
    rgb_f = np.array(
        [[[10.2, 20.6, 30.0, 128.0], [40.0, 50.0, 60.0, 255.0]],
         [[70.0, 80.0, 90.0, 0.0], [100.0, 110.0, 120.0, 64.0]]],
        dtype=np.float32,
    )  # RGBA float32 -> clips/rounds & drops alpha
    imp_rgb = volumes.numpy_to_image_axes(rgb_f, rgb=True, axes="YXC")
    assert imp_rgb.image_type == COLOR_RGB
    assert imp_rgb.planes.shape == (1, 1, 1, 2, 2)
    yxc = volumes.image_to_numpy_axes(imp_rgb, axes="YXC")
    assert yxc.dtype == np.uint8 and yxc.shape == (2, 2, 3)
    np.testing.assert_array_equal(yxc, np.rint(rgb_f[..., :3]).astype(np.uint8))
    cyx = volumes.image_to_numpy_axes(imp_rgb, axes="CYX")
    assert cyx.shape == (3, 2, 2)
    np.testing.assert_array_equal(cyx, np.moveaxis(yxc, -1, 0))
    tczyx = volumes.image_to_numpy_axes(imp_rgb, axes="TCZYX")
    assert tczyx.shape == (1, 3, 1, 2, 2)
    assert volumes.image_to_numpy_axes(imp_rgb, hyperstack=True).shape == (1, 1, 1, 2, 2, 3)

    # 4D RGB stack (N, H, W, 3) with axes=None
    rgb_stack = np.arange(2 * 3 * 4 * 3, dtype=np.uint8).reshape(2, 3, 4, 3)
    imp_rgb_s = volumes.numpy_to_image_axes(rgb_stack, rgb=True)
    assert imp_rgb_s.image_type == COLOR_RGB
    assert imp_rgb_s.planes.shape == (1, 2, 1, 3, 4)
    np.testing.assert_array_equal(volumes.image_to_numpy_axes(imp_rgb_s), rgb_stack)


def test_numpy_to_image_axes_calibration_names_and_colors() -> None:
    arr = np.arange(2 * 3 * 2 * 4 * 5, dtype=np.uint8).reshape(2, 3, 2, 4, 5)
    cal_dict = {
        "pixel_width": 0.25,
        "pixel_height": 0.5,
        "pixel_depth": 1.5,
        "frame_interval": 2.0,
        "unit": "um",
        "time_unit": "min",
    }
    imp = volumes.numpy_to_image_axes(
        arr,
        title="cal_multi",
        axes="TCZYX",
        calibration=cal_dict,
        channel_names=["DAPI", "GFP", "RFP"],
        channel_colors=["cyan", "#00ff00", (255, 128, 0)],
    )
    assert imp.composite is True
    assert imp.display_mode == composite_image.COMPOSITE
    assert imp.open_as_hyperstack is True
    assert imp.custom_luts is True
    assert imp.calibration.pixel_width == pytest.approx(0.25)
    assert imp.calibration.pixel_depth == pytest.approx(1.5)
    assert imp.calibration.frame_interval == pytest.approx(2.0)
    assert imp.calibration.unit == "µm"
    assert imp.calibration.time_unit == "min"
    assert imp.get_prop("OME.ChannelNames") == "DAPI\nGFP\nRFP"
    np.testing.assert_array_equal(imp.luts[0].palette[255], [0, 255, 255])
    np.testing.assert_array_equal(imp.luts[1].palette[255], [0, 255, 0])
    np.testing.assert_array_equal(imp.luts[2].palette[255], [255, 128, 0])

    # >8 channels clamps COMPOSITE -> COLOR in wrap(), yet custom LUTs survive!
    arr10 = np.ones((10, 2, 2), dtype=np.uint8)
    imp10 = volumes.numpy_to_image_axes(
        arr10,
        axes="CYX",
        channel_colors=["red", "green", "blue", "cyan", "magenta", "yellow", "white", "gray", "#112233", (10, 20, 30)],
    )
    assert imp10.composite is True
    assert imp10.display_mode == composite_image.COLOR
    assert len(imp10.luts) == 10
    np.testing.assert_array_equal(imp10.luts[8].palette[255], [0x11, 0x22, 0x33])
    np.testing.assert_array_equal(imp10.luts[9].palette[255], [10, 20, 30])


# ---------------------------------------------------------------------------
# 2. split_channels & merge_channels round-trip
# ---------------------------------------------------------------------------


def test_split_and_merge_channels_preserves_calibration_luts_and_names() -> None:
    arr = np.arange(2 * 3 * 2 * 4 * 4, dtype=np.uint16).reshape(2, 3, 2, 4, 4)
    cal = Calibration(
        pixel_width=0.3,
        pixel_height=0.4,
        pixel_depth=1.2,
        frame_interval=5.0,
        time_unit="s",
    )
    cal.set_unit("um")
    imp = volumes.numpy_to_image_axes(
        arr,
        title="Dual",
        axes="TZCYX",
        calibration=cal,
        channel_names=["DAPI", "FITC"],
        channel_colors=["cyan", "magenta"],
    )
    imp.luts[0].min, imp.luts[0].max = 10.0, 200.0
    imp.luts[1].min, imp.luts[1].max = 20.0, 400.0

    channels = volumes.split_channels(imp)
    assert len(channels) == 2
    assert [ch.title for ch in channels] == ["Dual - DAPI", "Dual - FITC"]
    for idx, ch in enumerate(channels):
        assert ch.planes.shape == (2, 3, 1, 4, 4)
        assert ch.composite is False
        assert ch.display_mode is None
        assert len(ch.luts) == 1
        assert ch.luts[0].min == imp.luts[idx].min
        assert ch.luts[0].max == imp.luts[idx].max
        assert ch._color_model is not ch.luts[0]
        np.testing.assert_array_equal(ch._color_model.palette, ch.luts[0].palette)
        assert (ch._color_model.min, ch._color_model.max) == (ch.luts[0].min, ch.luts[0].max)
        assert ch.calibration is not imp.calibration
        assert ch.calibration.pixel_width == pytest.approx(0.3)
        assert ch.calibration.frame_interval == pytest.approx(5.0)
        assert len(ch.slice_labels) == 2 * 3

    assert channels[0].get_prop("OME.ChannelNames") == "DAPI"
    assert channels[1].get_prop("OME.ChannelNames") == "FITC"

    merged = volumes.merge_channels(channels, mode="color", title="ReMerged")
    assert merged.composite is True
    assert merged.display_mode == composite_image.COLOR
    assert merged.planes.shape == (2, 3, 2, 4, 4)
    assert merged.get_prop("OME.ChannelNames") == "DAPI\nFITC"
    np.testing.assert_array_equal(merged.luts[0].palette, imp.luts[0].palette)
    np.testing.assert_array_equal(merged.luts[1].palette, imp.luts[1].palette)
    assert (merged.luts[0].min, merged.luts[0].max) == (10.0, 200.0)
    assert (merged.luts[1].min, merged.luts[1].max) == (20.0, 400.0)
    np.testing.assert_array_equal(
        volumes.image_to_numpy_axes(merged, axes="TZCYX"), arr
    )


def test_split_color_rgb_and_merge_mixed_arrays() -> None:
    rgb = np.zeros((2, 3, 4, 3), dtype=np.uint8)
    rgb[..., 0] = 11
    rgb[..., 1] = 22
    rgb[..., 2] = 33
    imp_rgb = volumes.numpy_to_image_axes(rgb, title="RGBStack", rgb=True, axes="ZYXC")
    parts = volumes.split_channels(imp_rgb)
    assert len(parts) == 3
    assert [p.title for p in parts] == [
        "RGBStack - red",
        "RGBStack - green",
        "RGBStack - blue",
    ]
    assert all(p.image_type == GRAY8 and p.planes.shape == (1, 2, 1, 3, 4) for p in parts)
    assert int(parts[0].planes.array.max()) == 11
    assert int(parts[1].planes.array.max()) == 22
    assert int(parts[2].planes.array.max()) == 33

    # Merge mixed array dtypes (uint8 + uint16 -> uint16) with explicit colors & ranges
    a8 = np.full((3, 4), 5, dtype=np.uint8)
    a16 = np.full((3, 4), 300, dtype=np.uint16)
    merged = volumes.merge_channels(
        [a8, a16],
        colors=["yellow", "blue"],
        display_ranges=[(0.0, 100.0), (50.0, 500.0)],
        channel_names=["A", "B"],
        mode="grayscale",
    )
    assert merged.image_type == GRAY16
    assert merged.display_mode == composite_image.GRAYSCALE
    assert (merged.luts[0].min, merged.luts[0].max) == (0.0, 100.0)
    assert (merged.luts[1].min, merged.luts[1].max) == (50.0, 500.0)
    assert merged.get_prop("OME.ChannelNames") == "A\nB"


# ---------------------------------------------------------------------------
# 3. slice_hyperstack
# ---------------------------------------------------------------------------


def test_slice_hyperstack_strided_calibration_and_channel_metadata() -> None:
    arr = np.arange(4 * 5 * 3 * 2 * 2, dtype=np.uint8).reshape(4, 5, 3, 2, 2)
    imp = volumes.numpy_to_image_axes(
        arr,
        title="Hyper",
        axes="TZCYX",
        calibration={"pixel_depth": 0.5, "frame_interval": 2.5},
        channel_names=["Ch0", "Ch1", "Ch2"],
        channel_colors=["red", "green", "blue"],
    )
    imp.luts[0].min, imp.luts[0].max = 1.0, 10.0
    imp.luts[2].min, imp.luts[2].max = 3.0, 30.0

    # Strided Z and T + sequence channel reordering [2, 0]
    sub = volumes.slice_hyperstack(imp, c=[2, 0], z=slice(0, 5, 2), t=slice(None, None, -2))
    assert sub.planes.shape == (2, 3, 2, 2, 2)
    assert sub.composite is True
    assert sub.display_mode == composite_image.COMPOSITE
    assert sub.calibration.pixel_depth == pytest.approx(1.0)  # 0.5 * 2
    assert sub.calibration.frame_interval == pytest.approx(5.0)  # 2.5 * 2
    assert sub.get_prop("OME.ChannelNames") == "Ch2\nCh0"
    assert (sub.luts[0].min, sub.luts[0].max) == (3.0, 30.0)
    assert (sub.luts[1].min, sub.luts[1].max) == (1.0, 10.0)
    np.testing.assert_array_equal(sub.luts[0].palette, imp.luts[2].palette)
    np.testing.assert_array_equal(
        sub.planes.array, arr[::-2, 0:5:2, :, :, :][:, :, [2, 0], :, :]
    )

    # Reducing to single channel resets composite/display_mode and keeps LUT
    one = volumes.slice_hyperstack(imp, c=-2, z=-1, t=1, copy=False)
    assert one.planes.shape == (1, 1, 1, 2, 2)
    assert np.shares_memory(one.planes.array, imp.planes.array)
    assert one.composite is False
    assert one.display_mode is None
    assert len(one.luts) == 1
    assert one._color_model is not one.luts[0]
    np.testing.assert_array_equal(one._color_model.palette, one.luts[0].palette)
    assert (one._color_model.min, one._color_model.max) == (one.luts[0].min, one.luts[0].max)
    np.testing.assert_array_equal(one.luts[0].palette, imp.luts[1].palette)
    assert one.get_prop("OME.ChannelNames") == "Ch1"
    assert one.slice_labels == ["Ch1"]


@pytest.mark.parametrize(
    ("selection", "indices", "interval"),
    [
        ([0, 2, 4], [0, 2, 4], 5.0),
        ([4, 2, 0], [4, 2, 0], 5.0),
        ([-1, -3, -5], [4, 2, 0], 5.0),
        ([2], [2], 2.5),
        (slice(2, 3, 4), [2], 2.5),
    ],
)
def test_temporal_stride_uses_selected_frames(selection, indices, interval):
    data = np.arange(5 * 2 * 3, dtype=np.uint8).reshape(5, 2, 3)
    imp = volumes.numpy_to_image_axes(data, axes="TYX", calibration={"frame_interval": 2.5})
    sub = volumes.slice_hyperstack(imp, t=selection)
    np.testing.assert_array_equal(sub.planes.array[:, 0, 0], data[indices])
    assert sub.calibration.frame_interval == interval
    assert imp.calibration.frame_interval == 2.5


@pytest.mark.parametrize("indices", [[0, 1, 4], [0, 0, 2], [2, 2], [1, 2, 1]])
def test_irregular_temporal_selection_requires_uncalibrated_time(indices):
    data = np.arange(5 * 2 * 3, dtype=np.uint8).reshape(5, 2, 3)
    imp = volumes.numpy_to_image_axes(data, axes="TYX")
    sub = volumes.slice_hyperstack(imp, t=indices)
    np.testing.assert_array_equal(sub.planes.array[:, 0, 0], data[indices])
    assert sub.calibration.frame_interval == 0
    imp.calibration.frame_interval = 2.5
    with pytest.raises(ValueError, match="Calibrated T selection requires a uniform nonzero stride"):
        volumes.slice_hyperstack(imp, t=indices)


def test_slice_rich_ome_metadata_reindexes_exported_planes(tmp_path: pathlib.Path) -> None:
    from pyfiji import api

    names = ["DAPI", "GFP", "Red"]
    fluors = ["DAPI", "EGFP", "mCherry"]
    data = np.arange(3 * 4 * 3 * 6 * 8, dtype=np.uint16).reshape(3, 4, 3, 6, 8)
    imp = volumes.numpy_to_image_axes(data, axes="TZCYX", channel_names=names)
    channels = [{"Name": name, "Fluor": fluor} for name, fluor in zip(names, fluors, strict=True)]
    planes = [
        {"TheT": t, "TheZ": z, "TheC": c, "DeltaT": 10 * t + z + 0.25 * c, "DeltaTUnit": "s"}
        for t, z, c in np.ndindex(data.shape[:3])
    ]
    imp.set_prop("OME.Channels", json.dumps(channels))
    imp.set_prop("OME.Planes", json.dumps(planes[::-1]))
    ts, zs, cs = [2, 0], [3, 1], [2, 0, 2]
    sub = volumes.slice_hyperstack(imp, c=cs, z=zs, t=slice(None, None, -2))
    np.testing.assert_array_equal(sub.planes.array, data[np.ix_(ts, zs, cs)])
    assert json.loads(sub.get_prop("OME.Channels")) == [channels[c] for c in cs]
    path = tmp_path / "selection.ome.tif"
    api.save_ome_tiff(sub, path)
    with tifffile.TiffFile(path) as tif:
        root = ET.fromstring(tif.pages[0].description)
    exported = root.findall(".//{*}Channel")
    assert [ch.get("Name") for ch in exported] == [names[c] for c in cs]
    assert [ch.get("Fluor") for ch in exported] == [fluors[c] for c in cs]
    records = root.findall(".//{*}Plane")
    assert len(records) == sub.stack_size()
    assert all(p.get("DeltaTUnit") == "s" for p in records)
    assert {
        tuple(int(p.attrib[f"The{a}"]) for a in "TZC"): float(p.attrib["DeltaT"])
        for p in records
    } == {
        (t, z, c): 10 * ts[t] + zs[z] + 0.25 * cs[c]
        for t, z, c in np.ndindex(sub.planes.shape[:3])
    }
    assert json.loads(imp.get_prop("OME.Planes")) == planes[::-1]
    assert json.loads(imp.get_prop("OME.Channels")) == channels


def test_slice_ome_sparse_planes_and_malformed_properties() -> None:
    imp = volumes.numpy_to_image_axes(np.zeros((2, 6, 8), np.uint8), axes="CYX")
    imp.set_prop("OME.Channels", '[{"Fluor": "DAPI"}, {"Fluor": "EGFP"}]')
    imp.set_prop("OME.Planes", '[{"TheC": 1, "DeltaT": 0.26}, {"TheC": 0}, null, {"TheZ": []}]')
    sub = volumes.slice_hyperstack(imp, c=1)
    assert json.loads(sub.get_prop("OME.Channels")) == [{"Fluor": "EGFP"}]
    assert json.loads(sub.get_prop("OME.Planes")) == [
        {"TheC": 0, "TheZ": 0, "TheT": 0, "DeltaT": 0.26}
    ]
    imp.set_prop("OME.Channels", "bad JSON")
    imp.set_prop("OME.Planes", "{}")
    sub = volumes.slice_hyperstack(imp, c=1)
    assert sub.get_prop("OME.Channels") is None
    assert sub.get_prop("OME.Planes") is None


# ---------------------------------------------------------------------------
# 4. project_hyperstack
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("axis", ["z", "T"])
@pytest.mark.parametrize(
    ("method", "expected_dtype"),
    [
        ("max", np.uint16),
        ("min", np.uint16),
        ("mean", np.float32),
        ("sum", np.float32),
        ("std", np.float32),
        ("median", np.float32),
    ],
)
def test_project_hyperstack_all_methods_and_axes(
    axis: str, method: str, expected_dtype: type[np.generic]
) -> None:
    arr = np.arange(3 * 4 * 2 * 2 * 2, dtype=np.uint16).reshape(3, 4, 2, 2, 2) + 1
    imp = volumes.numpy_to_image_axes(
        arr,
        title="Proj",
        axes="TZCYX",
        calibration={"pixel_width": 0.5, "pixel_depth": 2.0, "frame_interval": 3.0},
        channel_names=["C0", "C1"],
        channel_colors=["cyan", "yellow"],
    )
    out = volumes.project_hyperstack(imp, axis=axis, method=method, start=1, stop=3)
    assert out.planes.dtype == expected_dtype
    assert out.composite is True
    assert out.display_mode == composite_image.COMPOSITE
    assert out.get_prop("OME.ChannelNames") == "C0\nC1"
    assert out.calibration.pixel_width == pytest.approx(0.5)
    assert out.calibration.pixel_depth == pytest.approx(2.0)
    assert out.calibration.frame_interval == pytest.approx(3.0)
    np.testing.assert_array_equal(out.luts[0].palette, imp.luts[0].palette)

    ax_idx = 1 if axis.lower() == "z" else 0
    sl = arr[:, 1:3] if ax_idx == 1 else arr[1:3, :]
    fn = getattr(np, method)
    expected = fn(sl, axis=ax_idx, keepdims=True).astype(expected_dtype)
    np.testing.assert_allclose(out.planes.array, expected)


def test_project_hyperstack_nan_inf_no_runtime_warnings() -> None:
    arr = np.array(
        [
            [[[[1.0, np.nan], [np.inf, 2.0]]]],
            [[[[3.0, np.nan], [4.0, -np.inf]]]],
        ],
        dtype=np.float32,
    )  # (T=2, Z=1, C=1, H=2, W=2)
    imp = volumes.numpy_to_image_axes(arr, axes="TZCYX")
    for method in ("max", "min", "mean", "sum", "std", "median"):
        proj = volumes.project_hyperstack(imp, axis="t", method=method)
        assert proj.planes.shape == (1, 1, 1, 2, 2)
        assert proj.image_type == GRAY32
        val_finite = float(proj.planes.array[0, 0, 0, 0, 0])
        assert np.isfinite(val_finite)
        val_all_nan = float(proj.planes.array[0, 0, 0, 0, 1])
        if method == "sum":
            assert val_all_nan == 0.0
        else:
            assert np.isnan(val_all_nan)


# ---------------------------------------------------------------------------
# 5. Degenerate & validation error contracts
# ---------------------------------------------------------------------------


def test_degenerate_and_invalid_inputs() -> None:
    # 4D without axes=
    with pytest.raises(ValueError, match="axes="):
        volumes.numpy_to_image_axes(np.zeros((2, 2, 3, 4), dtype=np.uint8))

    # Duplicate size-1 axis label caught explicitly
    with pytest.raises(ValueError, match="Duplicate"):
        volumes.numpy_to_image_axes(np.zeros((1, 4, 4), dtype=np.uint8), axes="YYX")

    # Missing Y/X or invalid rgb sample size
    with pytest.raises(ValueError, match="'Y' and 'X'"):
        volumes.numpy_to_image_axes(np.zeros((2, 3, 4), dtype=np.uint8), axes="TZC")
    with pytest.raises(ValueError, match="size 3 or 4"):
        volumes.numpy_to_image_axes(np.zeros((4, 4, 1), dtype=np.uint8), rgb=True, axes="YXS")

    # Omitting non-singleton axis (including COLOR_RGB C=3 when omitting C)
    imp_z = volumes.numpy_to_image_axes(np.zeros((2, 3, 4), dtype=np.uint8), axes="ZYX")
    with pytest.raises(ValueError, match="Cannot omit axis 'Z'"):
        volumes.image_to_numpy_axes(imp_z, axes="YX")
    imp_rgb = volumes.numpy_to_image_axes(np.zeros((3, 4, 3), dtype=np.uint8), rgb=True)
    with pytest.raises(ValueError, match="Cannot omit axis 'C'"):
        volumes.image_to_numpy_axes(imp_rgb, axes="YX")

    # merge_channels errors
    with pytest.raises(ValueError, match="empty"):
        volumes.merge_channels([])
    with pytest.raises(ValueError, match="mode"):
        volumes.merge_channels([np.zeros((3, 3), dtype=np.uint8)], mode="bad")
    with pytest.raises(ValueError, match="shape"):
        volumes.merge_channels([np.zeros((3, 3), dtype=np.uint8), np.zeros((3, 4), dtype=np.uint8)])
    multi = volumes.numpy_to_image_axes(np.zeros((2, 3, 3), dtype=np.uint8), axes="CYX")
    with pytest.raises(ValueError, match="split_channels"):
        volumes.merge_channels([multi])
    with pytest.raises(ValueError, match="split_channels"):
        volumes.merge_channels([imp_rgb])

    # slice_hyperstack bounds, empty, and bool rejection
    with pytest.raises(IndexError):
        volumes.slice_hyperstack(imp_z, z=5)
    with pytest.raises(IndexError):
        volumes.slice_hyperstack(imp_z, z=[0, -5])
    with pytest.raises(ValueError, match="selected 0"):
        volumes.slice_hyperstack(imp_z, z=slice(2, 2))
    with pytest.raises(ValueError, match="empty"):
        volumes.slice_hyperstack(imp_z, z=[])
    with pytest.raises(ValueError, match="boolean"):
        volumes.slice_hyperstack(imp_z, z=True)
    with pytest.raises(ValueError, match="boolean"):
        volumes.slice_hyperstack(imp_z, z=[False])
    with pytest.raises(ValueError, match="boolean"):
        volumes.slice_hyperstack(imp_z, z=np.array([True, False]))

    # project_hyperstack invalid axis / method / empty range / bool range
    with pytest.raises(ValueError, match="axis"):
        volumes.project_hyperstack(imp_z, axis="x")
    with pytest.raises(ValueError, match="method"):
        volumes.project_hyperstack(imp_z, method="mode")
    with pytest.raises(ValueError, match="Empty projection"):
        volumes.project_hyperstack(imp_z, start=1, stop=1)
    with pytest.raises(ValueError, match="integer"):
        volumes.project_hyperstack(imp_z, start=True)


def test_project_rgb_and_lf_bytes() -> None:
    rgb = np.arange(2 * 2 * 3 * 3, dtype=np.uint8).reshape(2, 2, 3, 3)
    imp_rgb = volumes.numpy_to_image_axes(rgb, title="rgbz", rgb=True, axes="ZYXC")
    p_max = volumes.project_hyperstack(imp_rgb, axis="z", method="max")
    assert p_max.image_type == COLOR_RGB
    np.testing.assert_array_equal(volumes.image_to_numpy_axes(p_max, axes="YXC"), rgb.max(axis=0))
    p_sum = volumes.project_hyperstack(imp_rgb, axis="z", method="sum")
    assert p_sum.image_type == GRAY32

    for rel in ("src/pyfiji/ext/volumes.py", "tests/test_hyperstack_ops_contract.py"):
        assert b"\r\n" not in (REPO_ROOT / rel).read_bytes(), f"CRLF bytes found in {rel}"


def test_split_then_merge_channels_preserves_ome_channels_and_planes() -> None:
    """split_channels -> merge_channels must retain fluorophores and plane timestamps for all channels."""
    import json

    arr = np.stack(
        [np.full((4, 4), 10, dtype=np.uint16), np.full((4, 4), 20, dtype=np.uint16)],
        axis=0,
    )
    imp = volumes.numpy_to_image_axes(arr, axes="CYX")
    imp.set_prop("OME.ChannelNames", "DAPI\nGFP")
    imp.set_prop("OME.Channels", json.dumps([{"Fluor": "DAPI"}, {"Fluor": "EGFP"}]))
    imp.set_prop(
        "OME.Planes",
        json.dumps([{"TheC": 0, "TheZ": 0, "TheT": 0, "DeltaT": 0.0}, {"TheC": 1, "TheZ": 0, "TheT": 0, "DeltaT": 0.26}]),
    )
    parts = volumes.split_channels(imp)
    merged = volumes.merge_channels(parts)
    ch_meta = json.loads(merged.get_prop("OME.Channels"))
    pl_meta = json.loads(merged.get_prop("OME.Planes"))
    assert [c.get("Fluor") for c in ch_meta] == ["DAPI", "EGFP"]
    assert {(p["TheC"], p["DeltaT"]) for p in pl_meta} == {(0, 0.0), (1, 0.26)}
