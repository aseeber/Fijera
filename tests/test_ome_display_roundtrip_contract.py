"""Contract tests for lossless OME-Zarr (`omero`) & OME-TIFF (`Channel.Color`) display round-trips."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ext import readers, writers, zarr_writer
from pyfiji.ext.virtual_stack import open_virtual_tiff
from pyfiji.ij1 import composite_image, opener
from pyfiji.ij1.file_info import FileInfo
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut, inverting

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _peak_rgb(lut: Lut) -> tuple[int, int, int]:
    pal = np.asarray(lut.palette, dtype=np.uint8)
    top = pal[-1, :3]
    if int(top.sum()) > 0:
        return (int(top[0]), int(top[1]), int(top[2]))
    bottom = pal[0, :3]
    return (int(bottom[0]), int(bottom[1]), int(bottom[2]))


def _make_multichannel_imp(
    *,
    n_t: int = 1,
    n_z: int = 2,
    n_c: int = 3,
    h: int = 8,
    w: int = 8,
) -> ImagePlus:
    cube = np.arange(n_t * n_z * n_c * h * w, dtype=np.uint16).reshape(n_t, n_z, n_c, h, w)
    return api.from_numpy(cube, title="multi_display")


# ---------------------------------------------------------------------------
# 1. OME-Zarr v0.4 (zarr_format=2) & v0.5 (zarr_format=3, pyramid level 0 & 1)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("zarr_format", [2, 3])
def test_ome_zarr_omero_display_roundtrip_v2_and_v3(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    zarr_format: int,
) -> None:
    # Ensure pure-Python stdlib Zarr path runs with zero `zarr` dependency.
    monkeypatch.setitem(sys.modules, "zarr", None)

    imp = _make_multichannel_imp(n_t=1, n_z=2, n_c=3, h=8, w=8)
    writers.set_channel_display(imp, 0, color="#00FFFF", display_range=(10.0, 120.0), name="CyanCh")
    writers.set_channel_display(imp, 1, color="FF00FF", display_range=(25.0, 240.0), name="MagCh")
    writers.set_channel_display(imp, 2, color=(255, 255, 0), display_range=(40.0, 360.0), name="YelCh")
    assert imp.composite is True
    assert imp.display_mode == composite_image.COMPOSITE

    store = tmp_path / f"disp_v{zarr_format}.ome.zarr"
    zarr_writer.save_ome_zarr(imp, store, pyramid_levels=2, zarr_format=zarr_format)

    for level, exp_hw in ((0, (8, 8)), (1, (4, 4))):
        reopened = readers.open_zarr(store, level=level)
        assert reopened.composite is True
        assert reopened.display_mode == composite_image.COMPOSITE
        assert (reopened.n_channels, reopened.n_slices, reopened.n_frames) == (3, 2, 1)
        assert (reopened.height, reopened.width) == exp_hw
        assert reopened.get_prop("OME.ChannelNames") == "CyanCh\nMagCh\nYelCh"
        assert _peak_rgb(reopened.luts[0]) == (0, 255, 255)
        assert _peak_rgb(reopened.luts[1]) == (255, 0, 255)
        assert _peak_rgb(reopened.luts[2]) == (255, 255, 0)
        assert (reopened.luts[0].min, reopened.luts[0].max) == (10.0, 120.0)
        assert (reopened.luts[1].min, reopened.luts[1].max) == (25.0, 240.0)
        assert (reopened.luts[2].min, reopened.luts[2].max) == (40.0, 360.0)
        assert reopened.active_channels[:3] == [True, True, True]

    meta = readers.inspect_metadata(store)
    assert meta["channel_colors"] == ["#00FFFF", "#FF00FF", "#FFFF00"]
    assert meta["channel_ranges"] == [[10.0, 120.0], [25.0, 240.0], [40.0, 360.0]]
    json.dumps(meta)


def test_ome_zarr_rdefs_greyscale_active_flags_inverted_and_single_channel(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "zarr", None)

    # Multi-channel with greyscale rdefs, selective active flags, and inverted channel.
    imp = _make_multichannel_imp(n_t=1, n_z=1, n_c=2, h=6, w=6)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    imp.luts = [
        composite_image.lut_from_color((0, 255, 255)).create_inverted_lut(),
        composite_image.lut_from_color((255, 0, 255)),
    ]
    imp.luts[0].min, imp.luts[0].max = 5.0, 50.0
    imp.luts[1].min, imp.luts[1].max = 15.0, 150.0
    imp.active_channels = [True, False] + [False] * 6

    store = tmp_path / "grey_active.ome.zarr"
    zarr_writer.save_ome_zarr(imp, store, zarr_format=2, channel_names=["InvCyan", "Mag"])

    # Patch rdefs.model = "greyscale" in .zattrs (OME-NGFF v0.4) to verify reader handling.
    attrs_path = store / ".zattrs"
    attrs = json.loads(attrs_path.read_text(encoding="utf-8"))
    attrs["omero"]["rdefs"] = {"model": "greyscale"}
    attrs_path.write_text(json.dumps(attrs), encoding="utf-8")

    reopened = readers.open_zarr(store)
    assert reopened.composite is True
    assert reopened.display_mode == composite_image.GRAYSCALE
    assert reopened.active_channels[:2] == [True, False]
    assert reopened.luts[0].is_inverted() is True
    assert _peak_rgb(reopened.luts[0]) == (0, 255, 255)
    assert (reopened.luts[0].min, reopened.luts[0].max) == (5.0, 50.0)
    assert _peak_rgb(reopened.luts[1]) == (255, 0, 255)

    # Single-channel custom LUT + window updates both imp.luts and imp._color_model.
    single = api.from_numpy(np.arange(64, dtype=np.uint16).reshape(8, 8), title="single")
    writers.set_channel_display(single, 0, color="#00FFFF", display_range=(12.0, 48.0), name="SingleCyan")
    single_store = tmp_path / "single.ome.zarr"
    zarr_writer.save_ome_zarr(single, single_store, zarr_format=3)

    reopened_single = readers.open_zarr(single_store)
    assert reopened_single.composite is False
    assert _peak_rgb(reopened_single.luts[0]) == (0, 255, 255)
    assert _peak_rgb(reopened_single._color_model) == (0, 255, 255)
    assert (reopened_single.luts[0].min, reopened_single.luts[0].max) == (12.0, 48.0)
    assert (reopened_single._color_model.min, reopened_single._color_model.max) == (12.0, 48.0)
    assert reopened_single.get_prop("OME.ChannelNames") == "SingleCyan"


# ---------------------------------------------------------------------------
# 2. OME-TIFF Channel["Color"] round-trips (eager + open_virtual_tiff)
# ---------------------------------------------------------------------------
def test_ome_tiff_channel_color_roundtrip_eager_and_virtual(tmp_path: pathlib.Path) -> None:
    imp = _make_multichannel_imp(n_t=1, n_z=2, n_c=3, h=8, w=8)
    writers.set_channel_display(imp, 0, color="#00FFFF", display_range=(10.0, 100.0), name="Cyan")
    writers.set_channel_display(imp, 1, color="#FF00FF", display_range=(20.0, 200.0), name="Magenta")
    writers.set_channel_display(imp, 2, color="#FFFF00", display_range=(30.0, 300.0), name="Yellow")

    ome_path = tmp_path / "colored.ome.tif"
    writers.save_ome_tiff(imp, ome_path)

    with tifffile.TiffFile(str(ome_path)) as tf:
        root = ET.fromstring(tf.ome_metadata)
        colors_attr = [el.attrib.get("Color") for el in root.iter() if el.tag.endswith("Channel")]
        assert colors_attr == ["16777215", "-16711681", "-65281"]

    eager = api.open_image(ome_path)
    assert eager.composite is True
    assert eager.display_mode == composite_image.COMPOSITE
    assert eager.get_prop("OME.ChannelNames") == "Cyan\nMagenta\nYellow"
    assert _peak_rgb(eager.luts[0]) == (0, 255, 255)
    assert _peak_rgb(eager.luts[1]) == (255, 0, 255)
    assert _peak_rgb(eager.luts[2]) == (255, 255, 0)

    with open_virtual_tiff(ome_path) as virt:
        assert virt.is_virtual() is True
        assert virt.composite is True
        assert virt.display_mode == composite_image.COMPOSITE
        assert virt.get_prop("OME.ChannelNames") == "Cyan\nMagenta\nYellow"
        assert _peak_rgb(virt.luts[0]) == (0, 255, 255)
        assert _peak_rgb(virt.luts[1]) == (255, 0, 255)
        assert _peak_rgb(virt.luts[2]) == (255, 255, 0)

    meta = readers.inspect_metadata(ome_path)
    assert meta["channel_colors"] == ["#00FFFF", "#FF00FF", "#FFFF00"]
    json.dumps(meta)


def test_ome_tiff_unnamed_custom_luts_single_channel_and_inverted_encoding(
    tmp_path: pathlib.Path,
) -> None:
    # Multi-channel with custom LUTs and NO channel names still emits <Channel Color="..."/>.
    imp = _make_multichannel_imp(n_t=1, n_z=1, n_c=2, h=6, w=6)
    writers.set_channel_display(imp, 0, color=(0, 255, 255))
    writers.set_channel_display(imp, 1, color=(255, 255, 0))
    assert imp.get_prop("OME.ChannelNames") is None

    unnamed_path = tmp_path / "unnamed_colors.ome.tif"
    writers.save_ome_tiff(imp, unnamed_path)
    with open_virtual_tiff(unnamed_path) as virt:
        assert virt.composite is True
        assert _peak_rgb(virt.luts[0]) == (0, 255, 255)
        assert _peak_rgb(virt.luts[1]) == (255, 255, 0)

    # Single-channel custom LUT round-trip preserves luts[0] and _color_model.
    single = api.from_numpy(np.arange(36, dtype=np.uint8).reshape(6, 6), title="s1")
    writers.set_channel_display(single, 0, color="#FF00FF")
    single_path = tmp_path / "single_mag.ome.tif"
    writers.save_ome_tiff(single, single_path)
    reopened = api.open_image(single_path)
    assert reopened.composite is False
    assert _peak_rgb(reopened.luts[0]) == (255, 0, 255)
    assert _peak_rgb(reopened._color_model) == (255, 0, 255)

    # Inverted LUT falls back to pal[0] / argmax rather than (0, 0, 0).
    inv_imp = ImagePlus.from_array(
        "inv", np.zeros((4, 4), dtype=np.uint8), image_type=GRAY8, luts=[inverting()]
    )
    assert writers._extract_channel_ome_colors(inv_imp) == [-1]

    # Bell-curve LUT (both pal[0] and pal[-1] == 0) uses argmax(sum).
    bell = np.zeros((256, 3), dtype=np.uint8)
    bell[128] = [0, 200, 100]
    bell_imp = ImagePlus.from_array(
        "bell", np.zeros((4, 4), dtype=np.uint8), image_type=GRAY8, luts=[Lut(bell)]
    )
    expected_u32 = (0 << 24) | (200 << 16) | (100 << 8) | 0xFF
    assert writers._extract_channel_ome_colors(bell_imp) == [expected_u32]


def test_enrich_ome_tiff_respects_existing_imagej_channel_luts() -> None:
    arr = np.zeros((1, 1, 2, 4, 4), dtype=np.uint16)
    imp = ImagePlus("ij_luts", ArrayPlanes(arr), image_type=GRAY16)
    green_lut = composite_image.lut_from_color((0, 255, 0))
    imp.file_info = FileInfo(channel_luts=(green_lut.palette.copy(),))
    imp.luts = [green_lut, composite_image.lut_from_color((255, 0, 0))]

    ome_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0"><Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint16" '
        'SizeX="4" SizeY="4" SizeC="2" SizeZ="1" SizeT="1">'
        '<Channel ID="Channel:0:0" Color="16777215"/>'
        '<Channel ID="Channel:0:1" Color="-16711681"/>'
        "</Pixels></Image></OME>"
    )
    out = readers.enrich_ome_tiff(imp, None, ome_xml)
    assert out is imp
    # Must NOT overwrite pre-loaded FileInfo.channel_luts.
    assert _peak_rgb(out.luts[0]) == (0, 255, 0)
    assert _peak_rgb(out.luts[1]) == (255, 0, 0)


# ---------------------------------------------------------------------------
# 3. `set_channel_display` validation & malformed `omero` JSON defenses
# ---------------------------------------------------------------------------
def test_set_channel_display_validation_and_zero_zero_range() -> None:
    imp = _make_multichannel_imp(n_t=1, n_z=1, n_c=2, h=4, w=4)

    with pytest.raises(IndexError):
        writers.set_channel_display(imp, -1, color="#00FFFF")
    with pytest.raises(IndexError):
        writers.set_channel_display(imp, 2, color="#00FFFF")
    with pytest.raises(ValueError):
        writers.set_channel_display(imp, True, color="#00FFFF")

    for bad_color in ("", "#12", "#GGGGGG", "not-a-color", (256, 0, 0), (-1, 0, 0), (0, 255), (True, 0, 0), 123):
        with pytest.raises(ValueError):
            writers.set_channel_display(imp, 0, color=bad_color)  # type: ignore[arg-type]

    for bad_range in ((100.0, 10.0), (float("nan"), 10.0), (0.0, float("inf")), (True, 10.0), (1.0,)):
        with pytest.raises(ValueError):
            writers.set_channel_display(imp, 0, display_range=bad_range)  # type: ignore[arg-type]

    # Single-channel (0.0, 0.0) display_range must NOT trigger ImagePlus reset_min_and_max().
    s16 = api.from_numpy(np.arange(16, dtype=np.uint16).reshape(4, 4) + 50, title="s16")
    writers.set_channel_display(s16, 0, color="#00FFFF", display_range=(0.0, 0.0))
    assert (s16.luts[0].min, s16.luts[0].max) == (0.0, 0.0)
    assert (s16._color_model.min, s16._color_model.max) == (0.0, 0.0)

    # COLOR_RGB rejects per-channel LUT color.
    rgb = api.from_numpy(np.zeros((4, 4, 3), dtype=np.uint8), title="rgb", rgb=True)
    assert rgb.image_type == COLOR_RGB
    with pytest.raises(ValueError):
        writers.set_channel_display(rgb, 0, color="#FF0000")


def test_malformed_omero_metadata_is_handled_defensively(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "zarr", None)

    assert readers._extract_ngff_omero_metadata("bad") is None  # type: ignore[arg-type]
    assert readers._extract_ngff_omero_metadata({"omero": "bad"}) is None

    parsed = readers._extract_ngff_omero_metadata(
        {
            "omero": {
                "rdefs": {"model": 123},
                "channels": [
                    "not-a-dict",
                    {
                        "label": "  ",
                        "color": "ZZZZZZ",
                        "window": {"start": 50.0, "end": 10.0, "min": 0.0, "max": 255.0},
                        "active": "yes",
                        "inverted": 1,
                    },
                    {
                        "label": "Valid",
                        "color": "#00ff00",
                        "window": {"start": "nan", "end": 100.0},
                        "active": False,
                        "inverted": True,
                    },
                ],
            }
        }
    )
    assert parsed is not None
    assert parsed["model"] is None
    assert parsed["channels"][0]["rgb"] is None
    # start > end falls back to (min, max) = (0.0, 255.0)
    assert parsed["channels"][1]["display_range"] == (0.0, 255.0)
    assert parsed["channels"][1]["active"] is None
    assert parsed["channels"][1]["inverted"] is False
    assert parsed["channels"][2]["color"] == "00FF00"
    assert parsed["channels"][2]["display_range"] is None
    assert parsed["channels"][2]["active"] is False
    assert parsed["channels"][2]["inverted"] is True

    # Open an OME-Zarr store with malformed omero JSON cleanly without crashing.
    imp = _make_multichannel_imp(n_t=1, n_z=1, n_c=2, h=4, w=4)
    store = tmp_path / "malformed.ome.zarr"
    zarr_writer.save_ome_zarr(imp, store, zarr_format=2)
    attrs_path = store / ".zattrs"
    attrs = json.loads(attrs_path.read_text(encoding="utf-8"))
    attrs["omero"] = {
        "channels": [
            {"color": "bad", "window": {"start": "NaN", "end": "inf"}},
            None,
        ],
        "rdefs": "bad",
    }
    attrs_path.write_text(json.dumps(attrs), encoding="utf-8")

    reopened = readers.open_zarr(store)
    assert reopened.composite is True
    assert reopened.n_channels == 2


# ---------------------------------------------------------------------------
# 4. Zero-Qt subprocess + BlockQt guard
# ---------------------------------------------------------------------------
def test_zero_qt_and_zero_zarr_package_subprocess() -> None:
    probe = f"""
import sys
sys.path.insert(0, {str(REPO_ROOT / 'src')!r})
qt_requests = []

class BlockQt:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'PySide6' or fullname.startswith('PySide6.'):
            qt_requests.append(fullname)
            raise AssertionError(f'Unexpected PySide6 import: {{fullname}}')

sys.meta_path.insert(0, BlockQt())
import numpy as np
from pyfiji import api
from pyfiji.ext import readers, writers, zarr_writer
from pyfiji.ext.virtual_stack import open_virtual_tiff

imp = api.from_numpy(np.arange(16, dtype=np.uint16).reshape(1, 1, 2, 2, 4), title='zq')
writers.set_channel_display(imp, 0, color='#00FFFF', display_range=(1.0, 10.0), name='C0')
writers.set_channel_display(imp, 1, color='#FF00FF', display_range=(2.0, 20.0), name='C1')
assert imp.composite is True
assert not qt_requests
bad = [m for m in sys.modules if m == 'PySide6' or m.startswith(('PySide6.', 'shiboken6', 'pyfiji.ui'))]
assert not bad, bad
"""
    res = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", "-c", probe],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, res.stderr or res.stdout
