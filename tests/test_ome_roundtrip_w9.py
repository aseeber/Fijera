"""Check Layer-B OME-TIFF exports against raw IFDs and independently parsed OME-XML."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from contextlib import closing
from pathlib import Path

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ij1 import file_info_virtual_stack, opener
from pyfiji.ij1.calibration import Calibration


@pytest.fixture(autouse=True)
def _isolate_reader_hooks(monkeypatch):
    # api.open_image installs Layer-B callbacks in all three registries.
    monkeypatch.setattr(opener, "_EXTRA_READERS", [])
    monkeypatch.setattr(opener, "_TIFF_POSTPROCESSORS", [])
    monkeypatch.setattr(file_info_virtual_stack, "_TIFF_POSTPROCESSORS", [])


def _sentinels(tzc, dtype):
    # For T <= 2, Z <= 4, C <= 3 the first pixel uniquely encodes the
    # coordinates. A non-square spatial ramp also catches flips and transposes.
    nt, nz, nc = tzc
    t, z, c, y, x = np.ogrid[:nt, :nz, :nc, :7, :9]
    values = 96 * t + 24 * z + 8 * c + 9 * y + x
    if dtype == np.uint16:
        values = values * 251 + 1001
    elif dtype == np.float32:
        values = values / 8 - 13.25
    return values.astype(dtype)


def _ifd_coordinates(pixels: ET.Element, n_pages: int):
    """Expand single-file TiffData runs in OME's fastest-axis-first order."""
    order = pixels.attrib["DimensionOrder"]
    assert order.startswith("XY") and sorted(order[2:]) == ["C", "T", "Z"]
    axes = order[2:]
    sizes = tuple(int(pixels.attrib[f"Size{axis}"]) for axis in axes)
    assert np.prod(sizes) == n_pages
    mapping = {}
    for run in pixels.findall("{*}TiffData"):
        ifd = int(run.get("IFD", "0"))
        # With no explicit IFD, the default PlaneCount spans the entire file.
        default_count = 1 if "IFD" in run.attrib else n_pages
        count = int(run.get("PlaneCount", str(default_count)))
        assert 0 <= ifd < ifd + count <= n_pages
        first = tuple(int(run.get(f"First{axis}", "0")) for axis in axes)
        start = np.ravel_multi_index(first, sizes, order="F")
        for offset in range(count):
            assert ifd + offset not in mapping
            coords = np.unravel_index(start + offset, sizes, order="F")
            position = dict(zip(axes, coords, strict=True))
            mapping[ifd + offset] = tuple(position[axis] for axis in "TZC")
    assert set(mapping) == set(range(n_pages))
    assert len(set(mapping.values())) == n_pages
    return mapping


def _pixels(tif: tifffile.TiffFile) -> ET.Element:
    root = ET.fromstring(tif.pages[0].description)
    assert root.tag.endswith("}OME")
    (pixels,) = root.findall("{*}Image/{*}Pixels")
    return pixels


def _check_file(path: Path, expected: np.ndarray, names, compression):
    with tifffile.TiffFile(path) as tif:
        # Read the IFD description and individual samples without asking
        # tifffile's series machinery or PyFiji to reconstruct the stack.
        pixels = _pixels(tif)
        attrs = pixels.attrib
        assert tuple(int(attrs[f"Size{a}"]) for a in "TZCYX") == expected.shape
        assert attrs["Type"] == ("float" if expected.dtype == np.float32 else expected.dtype.name)
        channels = pixels.findall("{*}Channel")
        assert [ch.get("Name") for ch in channels] == names
        assert all(int(ch.get("SamplesPerPixel", "1")) == 1 for ch in channels)
        for axis, value, unit in (("X", 0.125, "µm"), ("Y", 375, "nm"), ("Z", 0.002, "mm")):
            assert float(attrs[f"PhysicalSize{axis}"]) == pytest.approx(value)
            assert attrs[f"PhysicalSize{axis}Unit"] == unit
        assert float(attrs["TimeIncrement"]) == pytest.approx(12.5)
        assert attrs["TimeIncrementUnit"] == "ms"

        mapping = _ifd_coordinates(pixels, len(tif.pages))
        for ifd, tzc in mapping.items():
            page = tif.pages[ifd]
            assert page.samplesperpixel == 1
            assert int(page.compression) in ((8, 32946) if compression else (1,))
            samples = page.asarray()
            assert samples.dtype == expected.dtype
            np.testing.assert_array_equal(
                samples, expected[tzc], err_msg=f"{path.name} IFD {ifd} at {tzc}"
            )


@pytest.mark.parametrize("compression", [None, "deflate"])
@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.float32])
@pytest.mark.parametrize(
    "tzc",
    [(1, 1, 1), (1, 4, 1), (1, 1, 3), (2, 1, 1), (2, 4, 3)],
    ids=["2D", "Z", "C", "T", "CZT"],
)
def test_ome_tiff_roundtrip(tmp_path: Path, tzc, dtype, compression):
    expected = _sentinels(tzc, dtype)
    nt, nz, nc = tzc
    # Only Z stacks can be expressed with a bare third dimension.
    source = expected
    if nt == nc == 1:
        source = expected[0, :, 0] if nz > 1 else expected[0, 0, 0]
    cal = Calibration()
    cal.pixel_width, cal.pixel_height, cal.pixel_depth = 0.125, 375, 0.002
    cal.set_unit("um")
    cal.set_y_unit("nm")
    cal.set_z_unit("mm")
    cal.frame_interval = 12.5
    cal.set_time_unit("milliseconds")
    imp = api.from_numpy(source.copy(), calibration=cal)
    names = ["DAPI", "GFP & YFP", "α-tubulin"][:nc]
    original = tmp_path / "original.ome.tif"
    api.save_ome_tiff(imp, original, compression=compression, channel_names=names)
    _check_file(original, expected, names, compression)

    for virtual in (False, True):
        resaved = tmp_path / ("virtual.ome.tif" if virtual else "eager.ome.tif")
        with closing(api.open_image(original, virtual=virtual)) as reopened:
            assert reopened.planes.is_virtual() is virtual
            assert (reopened.n_frames, reopened.n_slices, reopened.n_channels) == tzc
            assert reopened.get_prop("OME.ChannelNames") == "\n".join(names)
            restored = reopened.calibration
            spacing = restored.pixel_width, restored.pixel_height, restored.pixel_depth
            units = restored.unit, restored.get_y_unit(), restored.get_z_unit()
            assert spacing == pytest.approx((0.125, 375, 0.002))
            assert units == ("µm", "nm", "mm")
            assert restored.frame_interval == pytest.approx(12.5)
            assert restored.time_unit == "ms"
            for index in np.ndindex(tzc):
                plane = reopened.planes.plane(*index)
                assert plane.dtype == expected.dtype
                np.testing.assert_array_equal(plane, expected[index])
            # Inherit the channel names and calibration from the reader.
            api.save_ome_tiff(reopened, resaved, compression=compression)
        _check_file(resaved, expected, names, compression)


@pytest.mark.parametrize(
    "explicit, prop, expected",
    [
        (["Red", "Green"], "A\nB", ["Red", "Green"]),
        (None, "A\nB", ["A", "B"]),
        (None, None, ["DAPI", "GFP"]),
    ],
    ids=["explicit", "property", "repeating-labels"],
)
def test_channel_name_precedence(tmp_path: Path, explicit, prop, expected):
    # Readers usually set both the property and labels to identical names.
    # Give them distinct values here so one cannot mask loss of the other.
    imp = api.from_numpy(_sentinels((2, 3, 2), np.uint8))
    imp.slice_labels = ["DAPI", "GFP"] * 6
    imp.set_prop("OME.ChannelNames", prop)
    path = tmp_path / "channels.ome.tif"
    api.save_ome_tiff(imp, path, channel_names=explicit)
    with tifffile.TiffFile(path) as tif:
        assert [ch.get("Name") for ch in _pixels(tif).findall("{*}Channel")] == expected
