"""Tests for `pyfiji.ext.virtual_stack` (`TiffVirtualStack`, `open_virtual_tiff`, `api.open_image(virtual=True)`)."""
from __future__ import annotations

import ast
import pathlib
import shutil
import tracemalloc

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ext import readers
from pyfiji.ext.virtual_stack import TiffVirtualStack, open_virtual_tiff
from pyfiji.ij1 import file_info_virtual_stack, opener
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_file_info_virtual_stack_never_imports_pyfiji_ext() -> None:
    """Enforce the one-way import rule on `src/pyfiji/ij1/file_info_virtual_stack.py`."""
    fivs_path = REPO_ROOT / "src" / "pyfiji" / "ij1" / "file_info_virtual_stack.py"
    tree = ast.parse(fivs_path.read_text(encoding="utf-8"), filename=str(fivs_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("pyfiji.ext")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert not mod.startswith("pyfiji.ext")


def test_lazy_40_slice_uint16_multipage_tiff_and_lru_cache(tmp_path: pathlib.Path) -> None:
    """Open a 40-slice 16-bit TIFF lazily via `open_virtual_tiff` and `api.open_image(virtual=True)`."""
    path = tmp_path / "stack40.tif"
    vol = (
        np.arange(40, dtype=np.uint16)[:, None, None] * 100
        + np.arange(16 * 20, dtype=np.uint16).reshape(1, 16, 20)
    )
    tifffile.imwrite(str(path), vol, photometric="minisblack")

    for opener_fn in (
        lambda p: open_virtual_tiff(p, cache_size=4),
        lambda p: api.open_image(p, virtual=True),
    ):
        with opener_fn(path) as imp:
            stack = imp.planes
            assert isinstance(stack, TiffVirtualStack)
            assert imp.is_virtual() is True
            assert stack.is_virtual() is True
            assert (imp.width, imp.height, imp.stack_size()) == (20, 16, 40)
            assert imp.image_type == GRAY16
            assert imp.bit_depth() == 16

            # Random slice jumps (1-based)
            for idx in (1, 15, 30, 2, 40, 15):
                imp.set_slice(idx)
                assert np.array_equal(imp.plane(), vol[idx - 1])
                assert np.array_equal(stack.get_pixels(idx), vol[idx - 1])
                assert np.array_equal(api.to_numpy(imp, slice_index=idx), vol[idx - 1])

            # LRU cache must stay bounded to cache_size=4
            assert len(stack.cached_slices()) <= 4
            # Jumping back to 15 after 40 should hit cache if 15 is still in LRU window
            hits_before = stack.cache_hits
            imp.set_slice(15)
            _ = imp.plane()
            assert stack.cache_hits == hits_before + 1

        assert stack.closed is True


def test_lazy_ome_tiff_dimensions_calibration_and_non_default_order(tmp_path: pathlib.Path) -> None:
    """OME-TIFF (C=2, Z=5, T=3) preserves dimensions, physical calibration, and lazy slice access."""
    ome_path = tmp_path / "hyper.ome.tif"
    # Canonical TZCYX shape (T=3, Z=5, C=2, H=12, W=14)
    vol = np.arange(3 * 5 * 2 * 12 * 14, dtype=np.uint16).reshape(3, 5, 2, 12, 14)
    tifffile.imwrite(
        str(ome_path),
        vol,
        ome=True,
        metadata={
            "axes": "TZCYX",
            "PhysicalSizeX": 0.325,
            "PhysicalSizeXUnit": "µm",
            "PhysicalSizeY": 0.325,
            "PhysicalSizeYUnit": "µm",
            "PhysicalSizeZ": 1.0,
            "PhysicalSizeZUnit": "µm",
            "Channel": {"Name": ["DAPI", "GFP"]},
        },
    )

    with readers.open_virtual_tiff(ome_path, cache_size=4) as imp:
        assert imp.is_virtual() is True
        assert imp.planes.is_virtual() is True
        assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 5, 3)
        assert imp.open_as_hyperstack is True
        assert imp.calibration.pixel_width == pytest.approx(0.325)
        assert imp.calibration.pixel_height == pytest.approx(0.325)
        assert imp.calibration.pixel_depth == pytest.approx(1.0)
        assert imp.calibration.unit == "µm"
        assert imp.get_prop("OME.ChannelNames") == "DAPI\nGFP"

        # Check random (t, z, c) planes and flat slice indices (1, 15, 30, 2)
        for t in (0, 2):
            for z in (0, 3, 4):
                for c in (0, 1):
                    assert np.array_equal(imp.planes.plane(t, z, c), vol[t, z, c])
        for flat_idx in (1, 15, 30, 2):
            c, z, t = imp.position_from_index(flat_idx)
            assert np.array_equal(api.to_numpy(imp, slice_index=flat_idx), vol[t - 1, z - 1, c - 1])

    # Non-default DimensionOrder='XYZCT' (T outer, C middle, Z inner)
    xyzct_path = tmp_path / "xyzct.ome.tif"
    tcz_vol = np.arange(3 * 2 * 5 * 8 * 10, dtype=np.uint16).reshape(3, 2, 5, 8, 10)
    ome_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0" Name="xyzct">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYZCT" Type="uint16" '
        'SizeX="10" SizeY="8" SizeC="2" SizeZ="5" SizeT="3" '
        'PhysicalSizeX="0.325" PhysicalSizeXUnit="um" '
        'PhysicalSizeY="0.325" PhysicalSizeYUnit="um" '
        'PhysicalSizeZ="1.0" PhysicalSizeZUnit="um">'
        '<Channel ID="Channel:0:0" Name="Ch1"/>'
        '<Channel ID="Channel:0:1" Name="Ch2"/>'
        "<TiffData/></Pixels></Image></OME>"
    )
    tifffile.imwrite(str(xyzct_path), tcz_vol.reshape(30, 8, 10), description=ome_xml, metadata=None)

    with api.open_image(xyzct_path, virtual=True) as imp2:
        assert imp2.is_virtual() is True
        assert (imp2.n_channels, imp2.n_slices, imp2.n_frames) == (2, 5, 3)
        assert imp2.calibration.pixel_width == pytest.approx(0.325)
        assert imp2.calibration.pixel_depth == pytest.approx(1.0)
        assert np.array_equal(imp2.planes.plane(2, 4, 1), tcz_vol[2, 1, 4])
        assert np.array_equal(imp2.planes.plane(0, 1, 1), tcz_vol[0, 1, 1])


@pytest.mark.parametrize("compression", [None, "deflate"])
def test_virtual_stack_supports_8bit_16bit_32bit_rgb_and_compression(
    tmp_path: pathlib.Path, compression: str | None
) -> None:
    """Support 8-bit, 16-bit, 32-bit float, and RGB multi-page TIFFs (uncompressed & compressed)."""
    # 1. uint8
    u8 = np.arange(5 * 8 * 10, dtype=np.uint8).reshape(5, 8, 10)
    p8 = tmp_path / f"u8_{compression}.tif"
    tifffile.imwrite(str(p8), u8, compression=compression, photometric="minisblack")
    with open_virtual_tiff(p8) as imp8:
        assert imp8.image_type == GRAY8
        assert np.array_equal(api.to_numpy(imp8), u8)

    # 2. float32
    f32 = (np.arange(4 * 8 * 10, dtype=np.float32) * 0.25).reshape(4, 8, 10)
    p32 = tmp_path / f"f32_{compression}.tif"
    tifffile.imwrite(str(p32), f32, compression=compression, photometric="minisblack")
    with open_virtual_tiff(p32) as imp32:
        assert imp32.image_type == GRAY32
        assert np.allclose(api.to_numpy(imp32), f32)

    # 3. RGB (N, H, W, 3)
    rgb = np.zeros((3, 6, 8, 3), dtype=np.uint8)
    for idx in range(3):
        rgb[idx, ..., 0] = 20 + idx * 30
        rgb[idx, ..., 1] = 80
        rgb[idx, ..., 2] = 200 - idx * 20
    prgb = tmp_path / f"rgb_{compression}.tif"
    tifffile.imwrite(str(prgb), rgb, compression=compression, photometric="rgb")
    with open_virtual_tiff(prgb) as imprgb:
        assert imprgb.image_type == COLOR_RGB
        assert imprgb.bit_depth() == 24
        assert np.array_equal(api.to_numpy(imprgb, slice_index=2), rgb[1])
        assert np.array_equal(api.to_numpy(imprgb), rgb)


def test_file_info_virtual_stack_ome_hook_via_readers_install(tmp_path: pathlib.Path) -> None:
    """`readers.install()` wires OME calibration into `FileInfoVirtualStack` without violating Layer A."""
    ome_path = tmp_path / "fivs_ome.ome.tif"
    vol = np.arange(2 * 3 * 6 * 8, dtype=np.uint16).reshape(2, 3, 6, 8)
    tifffile.imwrite(
        str(ome_path),
        vol,
        ome=True,
        metadata={
            "axes": "ZCYX",
            "PhysicalSizeX": 0.5,
            "PhysicalSizeXUnit": "µm",
            "PhysicalSizeY": 0.5,
            "PhysicalSizeYUnit": "µm",
            "PhysicalSizeZ": 2.0,
            "PhysicalSizeZUnit": "µm",
        },
    )

    readers.install()
    try:
        stack = file_info_virtual_stack.FileInfoVirtualStack()
        stack.init(str(tmp_path), ome_path.name)
        imp = stack.open()
        assert imp.planes.is_virtual() is True
        assert (imp.n_channels, imp.n_slices, imp.n_frames) == (3, 2, 1)
        assert imp.calibration.pixel_width == pytest.approx(0.5)
        assert imp.calibration.pixel_depth == pytest.approx(2.0)
        assert imp.calibration.unit == "µm"
    finally:
        readers.uninstall()
        file_info_virtual_stack.clear_tiff_postprocessors()
        opener.clear_tiff_postprocessors()


def test_peak_memory_tracemalloc_o1_lazy_and_windows_file_handle_cleanup(tmp_path: pathlib.Path) -> None:
    """Opening + reading 5 slices of a ~50 MB 100-slice stack stays O(1) in memory and closes cleanly."""
    sub_dir = tmp_path / "large_cube"
    sub_dir.mkdir()
    tif_path = sub_dir / "cube100.tif"

    n_slices, h, w = 100, 512, 512  # 100 * 512 * 512 * 2 = 52,428,800 bytes (~50 MB)
    plane_template = np.arange(h * w, dtype=np.uint16).reshape(h, w)
    with tifffile.TiffWriter(str(tif_path)) as tw:
        for i in range(n_slices):
            tw.write((plane_template + i).astype(np.uint16), photometric="minisblack", contiguous=True)

    disk_bytes = tif_path.stat().st_size
    assert disk_bytes >= 50 * 1024 * 1024

    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        with open_virtual_tiff(tif_path, cache_size=4) as imp:
            assert imp.stack_size() == 100
            for idx in (1, 25, 50, 75, 100):
                sl = api.to_numpy(imp, slice_index=idx)
                assert sl.shape == (h, w)
                assert int(sl[0, 0]) == idx - 1
            assert len(imp.planes.cached_slices()) <= 4
        current_bytes, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    # Peak Python allocation must be far below the 50 MB full cube (at most ~12 MB)
    assert peak_bytes < 12 * 1024 * 1024, f"peak allocation too high: {peak_bytes / (1024 * 1024):.2f} MB"
    assert current_bytes < 4 * 1024 * 1024

    # Verify Windows file handle is completely released: deleting the directory must succeed.
    shutil.rmtree(sub_dir)
    assert not sub_dir.exists()
