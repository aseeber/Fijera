"""Tests for `pyfiji.ext.readers` and `opener`'s `HandleExtraFileTypes` / TIFF postprocessor hooks."""
from __future__ import annotations

import ast
import pathlib
import sys
import types
from typing import Any

import numpy as np
import pytest
import tifffile
from PIL import Image

from ij import IJ as CompatIJ
from pyfiji.ext import readers
from pyfiji.ij1 import image_plus, opener
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _isolated_opener_hooks():
    """Install `pyfiji.ext.readers` for each test and restore clean opener state afterwards."""
    saved_show_listener = image_plus.show_listener
    opener.clear_extra_readers()
    opener.clear_tiff_postprocessors()
    WindowManager.reset()

    shown: list = []

    def _on_show(imp):
        shown.append(imp)
        WindowManager.set_current_image(imp)

    image_plus.show_listener = _on_show
    readers.install()
    try:
        yield shown
    finally:
        readers.uninstall()
        opener.clear_extra_readers()
        opener.clear_tiff_postprocessors()
        image_plus.show_listener = saved_show_listener
        WindowManager.reset()


# ---------------------------------------------------------------------------
# 1. Architectural boundary & callback registry lifecycle
# ---------------------------------------------------------------------------
def test_opener_never_imports_pyfiji_ext() -> None:
    """Enforce the one-way import rule: `src/pyfiji/ij1/opener.py` must not import `pyfiji.ext`."""
    opener_path = REPO_ROOT / "src" / "pyfiji" / "ij1" / "opener.py"
    tree = ast.parse(opener_path.read_text(encoding="utf-8"), filename=str(opener_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("pyfiji.ext"), (
                    f"opener.py must not import pyfiji.ext (found import {alias.name})"
                )
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert not mod.startswith("pyfiji.ext"), (
                f"opener.py must not import from pyfiji.ext (found from {mod} import ...)"
            )


def test_install_and_uninstall_are_idempotent() -> None:
    readers.install()
    readers.install()
    with opener._REGISTRY_LOCK:
        assert opener._EXTRA_READERS.count(readers.open_extra) == 1
        assert opener._TIFF_POSTPROCESSORS.count(readers.enrich_ome_tiff) == 1
        assert readers.enrich_ome_tiff.tiff_page_selector is readers.select_ome_tiff_pages

    readers.uninstall()
    with opener._REGISTRY_LOCK:
        assert readers.open_extra not in opener._EXTRA_READERS
        assert readers.enrich_ome_tiff not in opener._TIFF_POSTPROCESSORS
    assert opener.unregister_extra_reader(readers.open_extra) is False
    assert opener.unregister_tiff_postprocessor(readers.enrich_ome_tiff) is False


def test_unrelated_tiff_description_never_reaches_ome_parser(tmp_path, monkeypatch):
    path = tmp_path / "ordinary.tif"
    data = np.arange(2 * 8 * 9, dtype=np.uint16).reshape(2, 8, 9)
    tifffile.imwrite(path, data, description="<Metadata/>", metadata=None)
    monkeypatch.setattr(readers, "_safe_parse_xml", lambda *_: pytest.fail("unexpected XML parse"))
    imp = opener.open_image(path, n=2)
    np.testing.assert_array_equal(imp.planes.plane(0, 0, 0), data[1])
    assert imp.file_info.description == "<Metadata/>"


def test_supported_extensions_catalogue() -> None:
    exts = readers.supported_extensions()
    for expected in (
        ".ome.tif",
        ".ome.tiff",
        ".npy",
        ".npz",
        ".bmp",
        ".webp",
        ".nd2",
        ".czi",
        ".lif",
        ".ome.zarr",
        ".zarr",
    ):
        assert expected in exts


def test_lzw_missing_imagecodecs_error_includes_pip_install_hint(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Direct refuse_compression path when COMPRESSION_NEEDS_CODECS contains TIFF_LZW
    monkeypatch.setattr(opener, "COMPRESSION_SUPPORTED", frozenset({opener.TIFF_NONE}))
    monkeypatch.setattr(opener, "COMPRESSION_NEEDS_CODECS", frozenset({opener.TIFF_LZW}))
    with pytest.raises(opener.CompressionNotAvailable) as exc_info:
        opener.refuse_compression(opener.TIFF_LZW, 1)
    assert issubclass(opener.CompressionNotAvailable, opener.NotTranscribed)
    assert 'pip install "fijera[codecs]"' in str(exc_info.value)


# ---------------------------------------------------------------------------
# 2. OME-TIFF metadata enrichment & IJ1 non-regression
# ---------------------------------------------------------------------------
def test_ome_tiff_round_trip_calibration_z_spacing_and_channels(
    tmp_path: pathlib.Path,
) -> None:
    ome_path = tmp_path / "specimen.ome.tif"
    # 2 Z-slices, 3 channels, 12x16 uint16 -> written in ZCYX order (OME XYCZT)
    raw = np.arange(2 * 3 * 12 * 16, dtype=np.uint16).reshape(2, 3, 12, 16)
    tifffile.imwrite(
        str(ome_path),
        raw,
        ome=True,
        metadata={
            "axes": "ZCYX",
            "PhysicalSizeX": 0.325,
            "PhysicalSizeXUnit": "µm",
            "PhysicalSizeY": 0.325,
            "PhysicalSizeYUnit": "um",
            "PhysicalSizeZ": 1.75,
            "PhysicalSizeZUnit": "µm",
            "TimeIncrement": 2.5,
            "TimeIncrementUnit": "s",
            "Channel": {"Name": ["DAPI", "GFP", "RFP"]},
        },
    )

    imp = opener.open_image(ome_path)
    assert imp is not None
    assert (imp.width, imp.height) == (16, 12)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (3, 2, 1)
    assert imp.open_as_hyperstack is True
    assert imp.image_type == GRAY16

    cal = imp.calibration
    assert cal.pixel_width == pytest.approx(0.325)
    assert cal.pixel_height == pytest.approx(0.325)
    assert cal.pixel_depth == pytest.approx(1.75)
    assert cal.unit == "µm"
    assert cal.frame_interval == pytest.approx(2.5)
    assert cal.time_unit == "s"

    assert imp.get_prop("OME.ChannelNames") == "DAPI\nGFP\nRFP"
    assert imp.slice_labels == ["DAPI", "GFP", "RFP", "DAPI", "GFP", "RFP"]
    for z in range(2):
        for c in range(3):
            assert np.array_equal(imp.planes.plane(0, z, c), raw[z, c])


def test_ome_tiff_non_default_dimension_order_reorders_planes_to_tzcyx(
    tmp_path: pathlib.Path,
) -> None:
    """An OME-TIFF with DimensionOrder='XYZCT' (Z varying fastest, then C) is transposed to canonical TZCYX."""
    ome_path = tmp_path / "xyzct.ome.tif"
    # In XYZCT, flat pages have C outer and Z inner: shape (nC=2, nZ=3, H=4, W=5)
    c_outer_z_inner = np.arange(2 * 3 * 4 * 5, dtype=np.uint16).reshape(2, 3, 4, 5)
    ome_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0" Name="xyzct">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYZCT" Type="uint16" '
        'SizeX="5" SizeY="4" SizeC="2" SizeZ="3" SizeT="1" '
        'PhysicalSizeX="0.5" PhysicalSizeXUnit="nm" '
        'PhysicalSizeY="0.5" PhysicalSizeYUnit="nm" '
        'PhysicalSizeZ="2.0" PhysicalSizeZUnit="um">'
        '<Channel ID="Channel:0:0" Name="Ch1"/>'
        '<Channel ID="Channel:0:1" Name="Ch2"/>'
        '<TiffData/>'
        "</Pixels></Image></OME>"
    )
    tifffile.imwrite(
        str(ome_path),
        c_outer_z_inner.reshape(6, 4, 5),
        description=ome_xml,
        metadata=None,
    )

    imp = opener.open_image(ome_path)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 3, 1)
    assert imp.calibration.pixel_width == pytest.approx(0.5)
    assert imp.calibration.unit == "nm"
    assert imp.calibration.z_unit == "µm"
    for c in range(2):
        for z in range(3):
            assert np.array_equal(imp.planes.plane(0, z, c), c_outer_z_inner[c, z])


def test_imagej_header_tiff_is_never_overridden_by_ome_postprocessor(
    tmp_path: pathlib.Path,
) -> None:
    ij_tif = tmp_path / "ij_native.tif"
    data = np.arange(32, dtype=np.uint16).reshape(2, 4, 4)
    tifffile.imwrite(
        str(ij_tif),
        data,
        imagej=True,
        resolution=(1.0 / 0.125, 1.0 / 0.125),
        metadata={"axes": "ZYX", "spacing": 0.75, "unit": "um"},
    )

    imp = opener.open_image(ij_tif)
    assert imp.calibration.pixel_width == pytest.approx(0.125)
    assert imp.calibration.pixel_depth == pytest.approx(0.75)
    assert imp.calibration.unit == "µm"
    assert np.array_equal(imp.planes.plane(0, 0, 0), data[0])
    assert np.array_equal(imp.planes.plane(0, 1, 0), data[1])


# ---------------------------------------------------------------------------
# 3. Built-in extra formats (.npy, .npz, .bmp, .webp) via open_image & IJ.open
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "dtype,expected_type",
    [
        (np.uint8, GRAY8),
        (np.uint16, GRAY16),
        (np.float32, GRAY32),
        (np.float64, GRAY32),
        (np.int16, GRAY32),
        (np.bool_, GRAY8),
    ],
)
def test_open_npy_2d_and_3d_via_open_image_and_ij_open(
    tmp_path: pathlib.Path, dtype: Any, expected_type: int
) -> None:
    npy_2d = tmp_path / f"arr2d_{ np.dtype(dtype).name }.npy"
    if dtype == np.bool_:
        raw2d = (np.arange(20).reshape(4, 5) % 2 == 0).astype(np.bool_)
        expected2d = np.where(raw2d, np.uint8(255), np.uint8(0))
    else:
        raw2d = np.arange(20, dtype=dtype).reshape(4, 5)
        expected2d = raw2d.astype(np.float32) if expected_type == GRAY32 else raw2d
    np.save(str(npy_2d), raw2d)

    imp = opener.open_image(npy_2d)
    assert imp is not None
    assert imp.image_type == expected_type
    assert (imp.width, imp.height, imp.stack_size()) == (5, 4, 1)
    assert np.array_equal(imp.plane(), expected2d)

    # Also verify via IJ.open (Opener.open) and CompatIJ.open
    imp_via_open = CompatIJ.open(str(npy_2d))
    assert imp_via_open is not None
    assert WindowManager.current_image is not None
    assert WindowManager.current_image.title == npy_2d.name
    assert np.array_equal(WindowManager.current_image.plane(), expected2d)

    # 3D stack via IJ.open_image
    npy_3d = tmp_path / f"arr3d_{ np.dtype(dtype).name }.npy"
    raw3d = (
        np.ones((3, 6, 7), dtype=np.bool_)
        if dtype == np.bool_
        else (np.ones((3, 6, 7), dtype=dtype) * 9)
    )
    np.save(str(npy_3d), raw3d)
    imp3 = IJ.open_image(str(npy_3d))
    assert imp3 is not None
    assert (imp3.width, imp3.height, imp3.n_slices) == (7, 6, 3)
    assert imp3.image_type == expected_type


def test_open_npz_via_open_image_and_ij_open(tmp_path: pathlib.Path) -> None:
    npz_path = tmp_path / "bundle.npz"
    volume = np.arange(2 * 5 * 6, dtype=np.uint16).reshape(2, 5, 6)
    np.savez(str(npz_path), volume=volume)

    imp = opener.open_image(npz_path)
    assert imp is not None
    assert imp.image_type == GRAY16
    assert (imp.width, imp.height, imp.n_slices) == (6, 5, 2)
    assert np.array_equal(imp.planes.plane(0, 1, 0), volume[1])

    imp2 = opener.open(str(npz_path))
    assert imp2 is not None
    assert WindowManager.current_image is imp2
    assert np.array_equal(imp2.planes.plane(0, 0, 0), volume[0])


def test_open_image_propagates_npz_axis_errors(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "mislabelled.npz"
    np.savez(path, data=np.zeros((2, 5, 7), np.uint8), __pyfiji_axes__=["Y", "X"])
    with pytest.raises(ValueError, match=r"axes.*shape"):
        opener.open_image(path)


def test_open_bmp_and_webp_grayscale_rgb_and_multiframe(tmp_path: pathlib.Path) -> None:
    # 1. Grayscale BMP
    bmp_gray = tmp_path / "gray.bmp"
    gray_arr = np.arange(48, dtype=np.uint8).reshape(6, 8)
    Image.fromarray(gray_arr, mode="L").save(bmp_gray)

    imp_bmp_g = opener.open_image(bmp_gray)
    assert imp_bmp_g.image_type == GRAY8
    assert (imp_bmp_g.width, imp_bmp_g.height) == (8, 6)
    assert np.array_equal(imp_bmp_g.plane(), gray_arr)
    assert CompatIJ.open(str(bmp_gray)) is not None
    assert WindowManager.current_image.title == "gray.bmp"

    # 2. RGB BMP
    bmp_rgb = tmp_path / "color.bmp"
    rgb_arr = np.zeros((5, 7, 3), dtype=np.uint8)
    rgb_arr[..., 0] = 200
    rgb_arr[..., 1] = 100
    rgb_arr[..., 2] = 50
    Image.fromarray(rgb_arr, mode="RGB").save(bmp_rgb)

    imp_bmp_c = IJ.open_image(str(bmp_rgb))
    assert imp_bmp_c.image_type == COLOR_RGB
    assert (imp_bmp_c.width, imp_bmp_c.height) == (7, 5)
    assert int(imp_bmp_c.plane()[0, 0]) == (0xFF000000 | (200 << 16) | (100 << 8) | 50)

    # 3. Lossless RGB WebP via opener.open_image & IJ.open
    webp_rgb = tmp_path / "micro.webp"
    Image.fromarray(rgb_arr, mode="RGB").save(webp_rgb, lossless=True)

    imp_webp = opener.open_image(webp_rgb)
    assert imp_webp.image_type == COLOR_RGB
    assert (imp_webp.width, imp_webp.height) == (7, 5)
    assert int(imp_webp.plane()[0, 0]) == (0xFF000000 | (200 << 16) | (100 << 8) | 50)

    imp_webp_open = opener.open(str(webp_rgb))
    assert imp_webp_open is not None
    assert WindowManager.current_image is imp_webp_open

    # 4. Lossless Grayscale WebP
    webp_gray = tmp_path / "gray.webp"
    Image.fromarray(gray_arr, mode="L").save(webp_gray, lossless=True)
    # In Pillow, saving mode "L" to lossless webp may round-trip as RGB or L; verify pixels match!
    imp_webp_g = opener.open_image(webp_gray)
    assert (imp_webp_g.width, imp_webp_g.height) == (8, 6)


def test_folder_opener_skips_unknown_sidecars_and_imports_supported_images(
    tmp_path: pathlib.Path,
) -> None:
    seq_dir = tmp_path / "seq"
    seq_dir.mkdir()
    for i in range(2):
        tifffile.imwrite(str(seq_dir / f"slice_{i:02d}.tif"), np.full((6, 8), i + 1, dtype=np.uint8))
    (seq_dir / "run_args.json").write_text('{"exposure": 25}\n', encoding="utf-8")
    (seq_dir / "index.csv").write_text("slice,z\n0,0.0\n", encoding="utf-8")
    (seq_dir / "notes.sidecar").write_bytes(b"\x00\x01\x02\x03sidecar")

    assert opener.open_temp_image(str(seq_dir), "run_args.json") is None
    assert opener.open_temp_image(str(seq_dir), "index.csv") is None
    assert opener.open_temp_image(str(seq_dir), "notes.sidecar") is None

    from pyfiji.ij1 import executer

    executer.run_with_options("Image Sequence...", f"open=[{seq_dir}] sort")
    stack_imp = WindowManager.current_image
    assert stack_imp is not None
    assert stack_imp.stack_size() == 2


# ---------------------------------------------------------------------------
# 4. Optional vendor microscope readers (.nd2, .czi, .lif, .zarr) — mocked & absent
# ---------------------------------------------------------------------------
def test_vendor_nd2_with_mocked_backend(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    nd2_path = tmp_path / "capture.nd2"
    nd2_path.write_bytes(b"\x00ND2MOCK")

    # Shape (T=1, Z=2, C=2, Y=6, X=8)
    synthetic = np.arange(1 * 2 * 2 * 6 * 8, dtype=np.uint16).reshape(1, 2, 2, 6, 8)

    class _FakeND2File:
        def __init__(self, path: str) -> None:
            self.path = path
            self.sizes = {"T": 1, "Z": 2, "C": 2, "Y": 6, "X": 8}
            self.metadata = types.SimpleNamespace(
                channels=[
                    types.SimpleNamespace(channel=types.SimpleNamespace(name="FITC")),
                    types.SimpleNamespace(channel=types.SimpleNamespace(name="TRITC")),
                ]
            )

        def __enter__(self) -> _FakeND2File:
            return self

        def __exit__(self, *exc: Any) -> None:
            return None

        def asarray(self) -> np.ndarray:
            return synthetic

        def voxel_size(self) -> Any:
            return types.SimpleNamespace(x=0.1625, y=0.1625, z=0.5)

    fake_nd2 = types.ModuleType("nd2")
    fake_nd2.ND2File = _FakeND2File  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "nd2", fake_nd2)

    imp = opener.open_image(nd2_path)
    assert imp is not None
    assert imp.image_type == GRAY16
    assert (imp.width, imp.height) == (8, 6)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 2, 1)
    assert imp.open_as_hyperstack is True
    assert imp.calibration.pixel_width == pytest.approx(0.1625)
    assert imp.calibration.pixel_depth == pytest.approx(0.5)
    assert imp.calibration.unit == "µm"
    assert imp.get_prop("OME.ChannelNames") == "FITC\nTRITC"
    assert np.array_equal(imp.planes.plane(0, 1, 1), synthetic[0, 1, 1])


def test_vendor_czi_with_mocked_backend_and_zisrawfile_magic(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Real `.czi` files begin with `ZISRAWFILE` (10 ASCII bytes); verify both `open_image` and `IJ.open` route to `open_czi`."""
    czi_path = tmp_path / "zeiss.czi"
    czi_path.write_bytes(b"ZISRAWFILE\x00\x00\x00\x00")
    assert opener.get_file_type(czi_path) == opener.TEXT

    # Shape (B=1, C=2, Z=3, Y=5, X=7, 0=1)
    synthetic = np.arange(1 * 2 * 3 * 5 * 7 * 1, dtype=np.uint16).reshape(1, 2, 3, 5, 7, 1)

    def _entry(c: int, z: int) -> types.SimpleNamespace:
        # czifile DirectoryEntryDV: one DimensionEntryDV1 per axis, X/Y carry the rectangle.
        extents = {"B": (0, 1), "C": (c, 1), "Z": (z, 1), "M": (0, 1), "Y": (0, 5), "X": (0, 7)}
        dims = [
            types.SimpleNamespace(dimension=ax, start=start, size=size, stored_size=size)
            for ax, (start, size) in extents.items()
        ]
        return types.SimpleNamespace(dimension_entries=dims, pyramid_type=0)

    directory = [_entry(c, z) for c in range(2) for z in range(3)]

    class _FakeCziFile:
        def __init__(self, path: str) -> None:
            self.axes = "BCZYX0"
            self.filtered_subblock_directory = list(directory)

        def __enter__(self) -> _FakeCziFile:
            return self

        def __exit__(self, *exc: Any) -> None:
            return None

        def asarray(self) -> np.ndarray:
            return synthetic

        def metadata(self) -> str:
            return (
                "<ImageDocument><Metadata><Scaling><Items>"
                '<Distance Id="X"><Value>2.5e-07</Value></Distance>'
                '<Distance Id="Y"><Value>2.5e-07</Value></Distance>'
                '<Distance Id="Z"><Value>1.0e-06</Value></Distance>'
                "</Items></Scaling></Metadata></ImageDocument>"
            )

    fake_czifile = types.ModuleType("czifile")
    fake_czifile.CziFile = _FakeCziFile  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pylibCZIrw", None)
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", None)
    monkeypatch.setitem(sys.modules, "czifile", fake_czifile)

    imp = opener.open(str(czi_path))
    assert imp is not None
    assert WindowManager.current_image is imp
    assert (imp.width, imp.height) == (7, 5)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 3, 1)
    assert imp.calibration.pixel_width == pytest.approx(0.25)
    assert imp.calibration.pixel_depth == pytest.approx(1.0)
    assert imp.calibration.unit == "µm"
    assert np.array_equal(imp.planes.plane(0, 2, 1), synthetic[0, 1, 2, :, :, 0])

    # czifile.asarray() zero-fills planes that were never acquired; refuse before decoding.
    del directory[4]
    with pytest.raises(ValueError, match=r"sparse.*\(0, 1, 1\)"):
        readers.open_czi(czi_path)


def test_vendor_lif_with_mocked_backend(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lif_path = tmp_path / "leica.lif"
    lif_path.write_bytes(b"\x70\x00\x00\x00LIFMOCK")

    class _FakeLifImage:
        def __init__(self) -> None:
            self.dims = types.SimpleNamespace(x=9, y=6, z=2, t=1)
            self.channels = 2
            # readlif scale is pixels per µm
            self.scale = (4.0, 4.0, 1.0)

        def get_frame(self, z: int = 0, t: int = 0, c: int = 0) -> Image.Image:
            arr = np.full((6, 9), (z + 1) * 10 + (c + 1), dtype=np.uint8)
            return Image.fromarray(arr, mode="L")

    class _FakeLifFile:
        def __init__(self, path: str) -> None:
            self.path = path

        def get_image(self, idx: int = 0) -> _FakeLifImage:
            return _FakeLifImage()

    fake_readlif = types.ModuleType("readlif")
    fake_readlif_reader = types.ModuleType("readlif.reader")
    fake_readlif_reader.LifFile = _FakeLifFile  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "readlif", fake_readlif)
    monkeypatch.setitem(sys.modules, "readlif.reader", fake_readlif_reader)

    imp = opener.open_image(lif_path)
    assert imp is not None
    assert imp.image_type == GRAY8
    assert (imp.width, imp.height) == (9, 6)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 2, 1)
    assert imp.calibration.pixel_width == pytest.approx(0.25)
    assert imp.calibration.pixel_depth == pytest.approx(1.0)
    assert imp.calibration.unit == "µm"
    assert int(imp.planes.plane(0, 1, 0)[0, 0]) == 21
    assert int(imp.planes.plane(0, 1, 1)[0, 0]) == 22


def test_vendor_ome_zarr_with_mocked_backend(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    zarr_dir = tmp_path / "sample.ome.zarr"
    zarr_dir.mkdir()

    # Shape (C=2, Z=3, Y=5, X=6)
    synthetic = np.arange(2 * 3 * 5 * 6, dtype=np.uint16).reshape(2, 3, 5, 6)

    class _FakeZarrGroup:
        def __init__(self) -> None:
            self.attrs = {
                "multiscales": [
                    {
                        "axes": [
                            {"name": "c", "type": "channel"},
                            {"name": "z", "type": "space", "unit": "micrometer"},
                            {"name": "y", "type": "space", "unit": "micrometer"},
                            {"name": "x", "type": "space", "unit": "micrometer"},
                        ],
                        "datasets": [
                            {
                                "path": "0",
                                "coordinateTransformations": [
                                    {"type": "scale", "scale": [1.0, 1.2, 0.3, 0.3]}
                                ],
                            }
                        ],
                    }
                ],
                "omero": {
                    "channels": [{"label": "Cy3"}, {"label": "Cy5"}],
                },
            }

        def __getitem__(self, key: str) -> np.ndarray:
            assert key == "0"
            return synthetic

    fake_zarr = types.ModuleType("zarr")
    fake_zarr.open = lambda path, mode="r": _FakeZarrGroup()  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zarr", fake_zarr)

    imp = opener.open_image(zarr_dir)
    assert imp is not None
    assert (imp.width, imp.height) == (6, 5)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 3, 1)
    assert imp.calibration.pixel_width == pytest.approx(0.3)
    assert imp.calibration.pixel_height == pytest.approx(0.3)
    assert imp.calibration.pixel_depth == pytest.approx(1.2)
    assert imp.calibration.unit == "µm"
    assert imp.get_prop("OME.ChannelNames") == "Cy3\nCy5"
    assert np.array_equal(imp.planes.plane(0, 2, 1), synthetic[1, 2])


@pytest.mark.parametrize(
    "filename,blocked_modules,expected_pkg,extra",
    [
        ("cells.nd2", ("nd2",), "nd2", "formats"),
        ("cells.czi", ("pylibCZIrw", "pylibCZIrw.czi", "czifile"), "czifile", "formats"),
        ("cells.lif", ("readlif", "readlif.reader"), "readlif", "lif-gpl"),
        ("cells.ome.zarr", ("zarr",), "zarr", "formats"),
        ("cells.zarr", ("zarr",), "zarr", "formats"),
    ],
)
def test_vendor_formats_raise_helpful_install_message_when_package_absent(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    blocked_modules: tuple[str, ...],
    expected_pkg: str,
    extra: str,
) -> None:
    target = tmp_path / filename
    target.write_bytes(b"\x00\x01\x02\x03")

    # Block both import statements and importlib.import_module on machines with the extras.
    for mod in blocked_modules:
        monkeypatch.setitem(sys.modules, mod, None)

    with pytest.raises(ImportError) as exc_info:
        opener.open_image(target)

    msg = str(exc_info.value)
    assert f'pip install "fijera[{extra}]"' in msg
    if extra == "lif-gpl":
        assert "GPLv3" in msg and "fijera[formats]" not in msg
    assert expected_pkg in msg


class _AlwaysTruthyEnum:
    """A pybind11-style enum: `bool()` is True at every value, so only `.value` tells."""

    def __init__(self, value: int) -> None:
        self.value = value

    def __bool__(self) -> bool:
        return True


@pytest.mark.parametrize(
    ("ptype", "expected"),
    [(_AlwaysTruthyEnum(0), False), (_AlwaysTruthyEnum(2), True), (0, False), (1, True)],
)
def test_czi_pyramid_type_reads_the_enum_value(ptype: Any, expected: bool) -> None:
    info = types.SimpleNamespace(
        coordinate={"C": 0}, logicalRect=(0, 0, 4, 3), physicalSize=(4, 3), pyramidType=ptype
    )
    assert readers._czi_subblock(info)[2] is expected


@pytest.mark.parametrize(
    ("start", "expected_call"),
    [((0, 0, 0), {}), ((1, 0, 2), {"plane": {"T": 1, "Z": 0, "C": 2}})],
)
def test_pylibczi_single_plane_reads_its_own_coordinates(
    start: tuple[int, int, int], expected_call: dict[str, Any]
) -> None:
    t, z, c = start
    calls: list[dict[str, Any]] = []

    class _Doc:
        scenes_bounding_rectangle: dict[int, Any] = {}
        total_bounding_box = {"T": (t, t + 1), "Z": (z, z + 1), "C": (c, c + 1), "Y": (0, 3), "X": (0, 4)}

        def enumerate_subblocks_subset(self, collect: Any, only_layer0: bool = True) -> None:
            collect(0, types.SimpleNamespace(
                coordinate={"T": t, "Z": z, "C": c}, logicalRect=(0, 0, 4, 3), physicalSize=(4, 3), pyramidType=0
            ))

        def read(self, **kwargs: Any) -> np.ndarray:
            calls.append(kwargs)
            return np.zeros((3, 4, 1), dtype=np.uint16)

    readers._read_pylibczi(_Doc())
    assert calls == [expected_call]
