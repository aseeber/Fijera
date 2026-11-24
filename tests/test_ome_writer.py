"""Tests for Layer-B OME-TIFF hyperstack writer (`pyfiji.ext.writers` and `pyfiji.api.save_ome_tiff`)."""
from __future__ import annotations

import builtins
import pathlib
import sys
import xml.etree.ElementTree as ET
from typing import Any

import numpy as np
import pytest
import tifffile

from ij import IJ as CompatIJ
from pyfiji import api, ext
from pyfiji.ext import readers, writers
from pyfiji.ij1 import executer, menus, opener, prefs
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolated_writer_state(tmp_path: pathlib.Path):
    """Snapshot and restore `executer`, `menus`, `opener` hooks, and `WindowManager`."""
    saved_commands = dict(executer.COMMANDS)
    saved_derived = dict(executer.DERIVED_FROM)
    saved_extra = list(opener._EXTRA_READERS)
    saved_post = list(opener._TIFF_POSTPROCESSORS)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    WindowManager.reset()
    try:
        yield
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        executer.DERIVED_FROM.clear()
        executer.DERIVED_FROM.update(saved_derived)
        opener.clear_extra_readers()
        for fn in saved_extra:
            opener.register_extra_reader(fn)
        opener.clear_tiff_postprocessors()
        for fn in saved_post:
            opener.register_tiff_postprocessor(fn)
        WindowManager.reset()


# ---------------------------------------------------------------------------
# 1. 2D grayscale (uint8, uint16, float32) and RGB OME-TIFF round-trips
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "dtype,expected_type",
    [
        (np.uint8, GRAY8),
        (np.uint16, GRAY16),
        (np.float32, GRAY32),
    ],
)
def test_2d_grayscale_ome_tiff_round_trip_and_calibration(
    tmp_path: pathlib.Path,
    dtype: Any,
    expected_type: int,
) -> None:
    if dtype == np.float32:
        arr = (np.arange(12 * 16, dtype=np.float32).reshape(12, 16) * 0.125) - 5.5
    else:
        arr = np.arange(12 * 16, dtype=dtype).reshape(12, 16)

    cal = Calibration()
    cal.pixel_width = 0.325
    cal.pixel_height = 0.325
    cal.set_unit("um")

    imp = api.from_numpy(arr, title=f"plane_{np.dtype(dtype).name}", calibration=cal)
    out = tmp_path / f"plane_{np.dtype(dtype).name}.ome.tif"

    written = api.save_ome_tiff(imp, out)
    assert isinstance(written, pathlib.Path)
    assert written == out
    assert out.is_file()

    with tifffile.TiffFile(str(out)) as tf:
        assert tf.is_ome
        assert tf.ome_metadata is not None
        root = ET.fromstring(tf.ome_metadata)
        pixels = next(e for e in root.iter() if e.tag.endswith("Pixels"))
        assert float(pixels.attrib["PhysicalSizeX"]) == pytest.approx(0.325)
        assert float(pixels.attrib["PhysicalSizeY"]) == pytest.approx(0.325)
        assert pixels.attrib["PhysicalSizeXUnit"] == "µm"
        assert pixels.attrib["PhysicalSizeYUnit"] == "µm"

    reopened = api.open_image(out)
    assert reopened is not None
    assert reopened.image_type == expected_type
    assert (reopened.width, reopened.height) == (16, 12)
    assert (reopened.n_channels, reopened.n_slices, reopened.n_frames) == (1, 1, 1)
    assert np.array_equal(api.to_numpy(reopened), arr)
    assert reopened.calibration.pixel_width == pytest.approx(0.325)
    assert reopened.calibration.pixel_height == pytest.approx(0.325)
    assert reopened.calibration.unit == "µm"


def test_2d_rgb_ome_tiff_round_trip_and_calibration(tmp_path: pathlib.Path) -> None:
    rgb = np.zeros((10, 14, 3), dtype=np.uint8)
    rgb[..., 0] = np.arange(14, dtype=np.uint8)[None, :] * 10
    rgb[..., 1] = np.arange(10, dtype=np.uint8)[:, None] * 20
    rgb[..., 2] = 180

    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.6
    cal.set_unit("µm")

    imp = api.from_numpy(rgb, title="rgb_2d", rgb=True, calibration=cal)
    out = tmp_path / "rgb_2d.ome.tif"

    written = api.save_ome_tiff(imp, out)
    assert written == out

    reopened = api.open_image(out)
    assert reopened is not None
    assert reopened.image_type == COLOR_RGB
    assert (reopened.width, reopened.height) == (14, 10)
    assert np.array_equal(api.to_numpy(reopened), rgb)
    assert reopened.calibration.pixel_width == pytest.approx(0.5)
    assert reopened.calibration.pixel_height == pytest.approx(0.6)
    assert reopened.calibration.unit == "µm"


def test_3d_z_stack_ome_tiff_round_trip(tmp_path: pathlib.Path) -> None:
    vol = np.arange(4 * 12 * 16, dtype=np.uint16).reshape(4, 12, 16)
    cal = Calibration()
    cal.pixel_width = 0.2
    cal.pixel_height = 0.2
    cal.pixel_depth = 1.25
    cal.set_unit("µm")

    imp = api.from_numpy(vol, title="zstack", calibration=cal)
    out = tmp_path / "zstack.ome.tif"
    api.save_ome_tiff(imp, out)

    reopened = api.open_image(out)
    assert (reopened.n_channels, reopened.n_slices, reopened.n_frames) == (1, 4, 1)
    assert np.array_equal(api.to_numpy(reopened), vol)
    assert reopened.calibration.pixel_width == pytest.approx(0.2)
    assert reopened.calibration.pixel_depth == pytest.approx(1.25)
    assert reopened.calibration.unit == "µm"


# ---------------------------------------------------------------------------
# 2. 5D multi-channel hyperstack round-trip (eager + virtual + VirtualImagePlus resave)
# ---------------------------------------------------------------------------
def test_5d_hyperstack_ome_tiff_round_trip_eager_virtual_and_resave(
    tmp_path: pathlib.Path,
) -> None:
    """Save `(T=2, Z=3, C=2, Y=32, X=40)` uint16 hyperstack and reopen both eagerly and virtually."""
    cube = np.arange(2 * 3 * 2 * 32 * 40, dtype=np.uint16).reshape(2, 3, 2, 32, 40)

    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.25
    cal.pixel_depth = 1.5
    cal.set_unit("µm")
    cal.frame_interval = 4.5
    cal.set_time_unit("s")

    imp = api.from_numpy(cube, title="hyper5d", calibration=cal)
    out = tmp_path / "hyper5d.ome.tif"

    written = api.save_ome_tiff(imp, out, channel_names=["DAPI", "GFP"])
    assert written == out

    # 1. Reopen eagerly via `api.open_image(path)`
    eager = api.open_image(out)
    assert eager is not None
    assert eager.image_type == GRAY16
    assert (eager.width, eager.height) == (40, 32)
    assert (eager.n_channels, eager.n_slices, eager.n_frames) == (2, 3, 2)
    assert eager.open_as_hyperstack is True
    assert eager.calibration.pixel_width == pytest.approx(0.25)
    assert eager.calibration.pixel_height == pytest.approx(0.25)
    assert eager.calibration.pixel_depth == pytest.approx(1.5)
    assert eager.calibration.unit == "µm"
    assert eager.calibration.frame_interval == pytest.approx(4.5)
    assert eager.calibration.time_unit == "s"
    assert eager.get_prop("OME.ChannelNames") == "DAPI\nGFP"
    assert np.array_equal(api.to_numpy(eager, hyperstack=True), cube)

    # 2. Reopen lazily via `api.open_image(path, virtual=True)`
    resaved = tmp_path / "hyper5d_from_virtual.ome.tif"
    with api.open_image(out, virtual=True) as virt:
        assert virt.is_virtual() is True
        assert (virt.width, virt.height) == (40, 32)
        assert (virt.n_channels, virt.n_slices, virt.n_frames) == (2, 3, 2)
        assert virt.open_as_hyperstack is True
        assert virt.calibration.pixel_width == pytest.approx(0.25)
        assert virt.calibration.pixel_height == pytest.approx(0.25)
        assert virt.calibration.pixel_depth == pytest.approx(1.5)
        assert virt.calibration.unit == "µm"
        assert virt.calibration.frame_interval == pytest.approx(4.5)
        assert virt.calibration.time_unit == "s"
        assert virt.get_prop("OME.ChannelNames") == "DAPI\nGFP"
        for t in range(2):
            for z in range(3):
                for c in range(2):
                    assert np.array_equal(virt.planes.plane(t, z, c), cube[t, z, c])

        # 3. Save a `VirtualImagePlus` directly (inheriting OME.ChannelNames automatically)
        api.save_ome_tiff(virt, resaved)

    reloaded = api.open_image(resaved)
    assert (reloaded.n_channels, reloaded.n_slices, reloaded.n_frames) == (2, 3, 2)
    assert reloaded.calibration.pixel_width == pytest.approx(0.25)
    assert reloaded.calibration.pixel_depth == pytest.approx(1.5)
    assert reloaded.calibration.unit == "µm"
    assert reloaded.get_prop("OME.ChannelNames") == "DAPI\nGFP"
    assert np.array_equal(api.to_numpy(reloaded, hyperstack=True), cube)


# ---------------------------------------------------------------------------
# 3. Compression (`zlib`/`deflate`, `lzw` missing-codecs message, invalid args)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("codec", ["zlib", "deflate"])
def test_deflate_compression_round_trip(tmp_path: pathlib.Path, codec: str) -> None:
    cube = np.zeros((2, 2, 2, 16, 20), dtype=np.uint16)
    for t in range(2):
        for z in range(2):
            for c in range(2):
                cube[t, z, c] = (t + 1) * 1000 + (z + 1) * 100 + (c + 1) * 10

    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.pixel_depth = 2.0
    cal.set_unit("µm")
    imp = api.from_numpy(cube, title="compressed", calibration=cal)

    out = tmp_path / f"comp_{codec}.ome.tif"
    api.save_ome_tiff(imp, out, compression=codec, channel_names=["ChA", "ChB"])

    with tifffile.TiffFile(str(out)) as tf:
        assert tf.is_ome
        # TIFF compression tag 8 (ADOBE_DEFLATE) or 32946 (DEFLATE)
        assert int(tf.pages[0].compression) in (8, 32946)

    eager = api.open_image(out)
    assert (eager.n_channels, eager.n_slices, eager.n_frames) == (2, 2, 2)
    assert np.array_equal(api.to_numpy(eager, hyperstack=True), cube)
    assert eager.calibration.pixel_width == pytest.approx(0.5)
    assert eager.calibration.pixel_depth == pytest.approx(2.0)
    assert eager.get_prop("OME.ChannelNames") == "ChA\nChB"

    with api.open_image(out, virtual=True) as virt:
        assert np.array_equal(api.to_numpy(virt, hyperstack=True), cube)


def test_lzw_without_imagecodecs_raises_clear_install_hint(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imp = api.from_numpy(np.zeros((8, 8), dtype=np.uint8), title="lzw_test")
    out = tmp_path / "lzw_test.ome.tif"

    real_import = builtins.__import__

    def _block_imagecodecs(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "imagecodecs" or name.startswith("imagecodecs."):
            raise ImportError("No module named 'imagecodecs'")
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(sys.modules, "imagecodecs", raising=False)
    monkeypatch.setattr(builtins, "__import__", _block_imagecodecs)

    with pytest.raises(ImportError) as exc_info:
        api.save_ome_tiff(imp, out, compression="lzw")

    msg = str(exc_info.value)
    assert 'pip install "pyfiji[codecs]"' in msg
    assert "imagecodecs" in msg


def test_validation_errors_for_bad_compression_and_channel_count(tmp_path: pathlib.Path) -> None:
    imp = api.from_numpy(np.zeros((1, 2, 2, 8, 8), dtype=np.uint16), title="val")

    with pytest.raises(ValueError, match="Unsupported OME-TIFF compression"):
        api.save_ome_tiff(imp, tmp_path / "bad.ome.tif", compression="jpeg2000")

    with pytest.raises(ValueError, match="channel_names has 3 entries, expected 2"):
        api.save_ome_tiff(imp, tmp_path / "bad2.ome.tif", channel_names=["A", "B", "C"])


# ---------------------------------------------------------------------------
# 4. `OmeTiffWriter` macro execution and bare-install `invented == 0` guard
# ---------------------------------------------------------------------------
def test_ome_tiff_writer_macro_execution_via_ij_run(tmp_path: pathlib.Path) -> None:
    """`IJ.run(imp, "OME-TIFF...", "save=... compression=...")` writes a valid OME-TIFF."""
    ext.install(menus=None, entry_points_provider=lambda _g: [])
    assert writers.COMMAND_LABEL in executer.COMMANDS

    cube = np.arange(1 * 2 * 2 * 10 * 12, dtype=np.uint16).reshape(1, 2, 2, 10, 12)
    cal = Calibration()
    cal.pixel_width = 0.4
    cal.pixel_height = 0.4
    cal.pixel_depth = 1.0
    cal.set_unit("µm")
    imp = api.from_numpy(cube, title="macro_hyper", calibration=cal)
    imp.set_prop("OME.ChannelNames", "Hoechst\nAlexa488")

    out = tmp_path / "macro saved.ome.tif"
    CompatIJ.run(imp, "OME-TIFF...", f"save=[{out}] compression=Deflate")
    assert out.is_file()

    with tifffile.TiffFile(str(out)) as tf:
        assert tf.is_ome
        assert int(tf.pages[0].compression) in (8, 32946)

    reopened = api.open_image(out)
    assert (reopened.n_channels, reopened.n_slices, reopened.n_frames) == (2, 2, 1)
    assert np.array_equal(api.to_numpy(reopened, hyperstack=True), cube)
    assert reopened.calibration.pixel_width == pytest.approx(0.4)
    assert reopened.calibration.pixel_depth == pytest.approx(1.0)
    assert reopened.get_prop("OME.ChannelNames") == "Hoechst\nAlexa488"


def test_bare_install_preserves_zero_invented_rows_and_fiji_menu_registers() -> None:
    """Bare `install(menus)` adds 0 invented rows; a menu bar carrying `OME-TIFF...` registers it."""
    before_cmds = dict(menus.get_commands())
    before_exec = dict(executer.COMMANDS)
    assert writers.COMMAND_LABEL not in before_cmds

    installed = ext.install(menus, entry_points_provider=lambda _g: [])
    assert installed == []
    assert menus.get_commands() == before_cmds
    assert executer.COMMANDS == before_exec

    writers.install(menus=menus)
    assert menus.get_commands() == before_cmds
    assert executer.COMMANDS == before_exec

    # When a menu bar (e.g. Fiji `--ijpath`) already declares "OME-TIFF...", install registers it.
    class _FakeFijiMenus:
        def get_commands(self) -> dict[str, str]:
            return {writers.COMMAND_LABEL: "loci.plugins.LociExporter"}

    writers.install(menus=_FakeFijiMenus())
    assert writers.COMMAND_LABEL in executer.COMMANDS
    factory, arg = executer.COMMANDS[writers.COMMAND_LABEL]
    assert factory is writers.OmeTiffWriter
    assert arg == ""
