"""Tests for B37-7: pure-Python multiscale OME-Zarr v0.4 & v0.5, inspect_metadata, and batch CLI."""
from __future__ import annotations

import json
import os
import pathlib
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
import tifffile
from PIL import Image

from pyfiji import __main__ as entry, api
from pyfiji.ext import batch, readers, zarr_writer
from pyfiji.ij1 import analyzer, fits_writer, imagej, macro
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, GRAY32
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _worktree_env() -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC_ROOT)
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


def _run_cli_concurrently(
    argvs: list[list[str]], timeouts: list[int]
) -> list[subprocess.CompletedProcess[str]]:
    """Run independent CLI subprocesses at once, each with its own env snapshot."""
    with ThreadPoolExecutor(max_workers=min(4, len(argvs))) as pool:
        futures = [
            pool.submit(
                subprocess.run,
                argv,
                cwd=str(REPO_ROOT),
                env=_worktree_env(),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            for argv, timeout in zip(argvs, timeouts, strict=True)
        ]
        return [f.result() for f in futures]


@pytest.fixture(autouse=True)
def _clean_state() -> None:
    saved_log_listener = IJ.log_listener
    saved_batch_mode = macro.batch_mode
    saved_exit = imagej.exit_when_quitting
    IJ.log_listener = None
    macro.batch_mode = False
    imagej.exit_when_quitting = False
    WindowManager.reset()
    analyzer.set_results_table(None)
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    try:
        yield
    finally:
        IJ.log_listener = saved_log_listener
        macro.batch_mode = saved_batch_mode
        imagej.exit_when_quitting = saved_exit
        WindowManager.reset()
        analyzer.set_results_table(None)
        IJ.logs.clear()
        IJ.get_error_message()
        macro.reset_abort()


def _write_minimal_dicom(path: pathlib.Path, rows: int = 8, cols: int = 10) -> pathlib.Path:
    """Create a minimal explicit-VR little-endian 16-bit DICOM file."""
    buf = bytearray(b"\x00" * 128 + b"DICM")

    def _add_tag(group: int, elem: int, vr: str, payload: bytes) -> None:
        if len(payload) % 2:
            payload += b"\x00"
        buf.extend(struct.pack("<HH", group, elem))
        buf.extend(vr.encode("ascii"))
        if vr in ("OB", "OW", "SQ", "UN", "UT"):
            buf.extend(struct.pack("<HI", 0, len(payload)))
        else:
            buf.extend(struct.pack("<H", len(payload)))
        buf.extend(payload)

    _add_tag(0x0008, 0x0060, "CS", b"CT")
    _add_tag(0x0028, 0x0002, "US", struct.pack("<H", 1))
    _add_tag(0x0028, 0x0004, "CS", b"MONOCHROME2 ")
    _add_tag(0x0028, 0x0010, "US", struct.pack("<H", rows))
    _add_tag(0x0028, 0x0011, "US", struct.pack("<H", cols))
    _add_tag(0x0028, 0x0030, "DS", b"0.5\\0.25")
    _add_tag(0x0028, 0x0100, "US", struct.pack("<H", 16))
    _add_tag(0x0028, 0x0103, "US", struct.pack("<H", 0))
    pixels = np.arange(rows * cols, dtype="<u2").tobytes()
    _add_tag(0x7FE0, 0x0010, "OW", pixels)
    path.write_bytes(bytes(buf))
    return path


def _write_minimal_avi(path: pathlib.Path, width: int = 8, height: int = 6, frames: int = 3) -> pathlib.Path:
    """Create a minimal uncompressed 8-bit grayscale AVI file."""
    frame_size = width * height
    frame_chunks = b"".join(
        b"00db" + struct.pack("<I", frame_size) + bytes([10 + i] * frame_size)
        for i in range(frames)
    )
    movi_payload = b"movi" + frame_chunks
    movi_list = b"LIST" + struct.pack("<I", len(movi_payload)) + movi_payload

    avih_data = struct.pack(
        "<14I",
        40000,  # dwMicroSecPerFrame (25 fps)
        0,
        0,
        0,
        frames,
        0,
        1,
        frame_size,
        width,
        height,
        0,
        0,
        0,
        0,
    )
    avih = b"avih" + struct.pack("<I", len(avih_data)) + avih_data

    strh_data = struct.pack(
        "<4s4sIHHIIIIIIII4h",
        b"vids",
        b"DIB ",
        0,
        0,
        0,
        0,
        1,
        25,
        0,
        frames,
        frame_size,
        0,
        0,
        0,
        0,
        width,
        height,
    )
    strh = b"strh" + struct.pack("<I", len(strh_data)) + strh_data

    bi_data = struct.pack(
        "<IiiHHIIiiII",
        40,
        width,
        height,
        1,
        8,
        0,
        frame_size,
        0,
        0,
        0,
        0,
    )
    strf = b"strf" + struct.pack("<I", len(bi_data)) + bi_data
    strl_payload = b"strl" + strh + strf
    strl_list = b"LIST" + struct.pack("<I", len(strl_payload)) + strl_payload
    hdrl_payload = b"hdrl" + avih + strl_list
    hdrl_list = b"LIST" + struct.pack("<I", len(hdrl_payload)) + hdrl_payload

    riff_payload = b"AVI " + hdrl_list + movi_list
    path.write_bytes(b"RIFF" + struct.pack("<I", len(riff_payload)) + riff_payload)
    return path


# ---------------------------------------------------------------------------
# 1. Pure-Python OME-Zarr v0.4 (zarr_format=2) & v0.5 (zarr_format=3)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("zarr_format,expected_ver", [(2, "0.4"), (3, "0.5")])
@pytest.mark.parametrize("downsample_mode", ["mean", "max"])
def test_pure_python_multiscale_ome_zarr_write_and_read_levels(
    tmp_path: pathlib.Path,
    zarr_format: int,
    expected_ver: str,
    downsample_mode: str,
) -> None:
    # 5D uint16 hyperstack: (T=2, Z=2, C=2, Y=8, X=12)
    cube = np.arange(2 * 2 * 2 * 8 * 12, dtype=np.uint16).reshape(2, 2, 2, 8, 12)
    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.5
    cal.pixel_depth = 1.5
    cal.frame_interval = 2.0
    cal.set_unit("µm")
    cal.set_time_unit("sec")
    imp = api.from_numpy(cube, title="hyper_pyr", calibration=cal)

    out = tmp_path / f"pyr_v{zarr_format}_{downsample_mode}.ome.zarr"
    written = zarr_writer.save_ome_zarr(
        imp,
        out,
        pyramid_levels=3,
        downsample_mode=downsample_mode,
        zarr_format=zarr_format,
        chunks=(1, 1, 1, 4, 6),
        channel_names=["DAPI", "GFP"],
    )
    assert written == out

    if zarr_format == 2:
        assert (out / ".zgroup").is_file()
        assert (out / ".zattrs").is_file()
        assert (out / "0" / ".zarray").is_file()
        assert (out / "1" / ".zarray").is_file()
        assert (out / "2" / ".zarray").is_file()
        assert (out / "0" / "0.0.0.0.0").is_file()
        attrs = json.loads((out / ".zattrs").read_text(encoding="utf-8"))
        ms = attrs["multiscales"][0]
        omero = attrs["omero"]
    else:
        assert (out / "zarr.json").is_file()
        root_doc = json.loads((out / "zarr.json").read_text(encoding="utf-8"))
        assert root_doc["zarr_format"] == 3
        assert root_doc["node_type"] == "group"
        ome_doc = root_doc["attributes"]["ome"]
        assert ome_doc["version"] == "0.5"
        ms = ome_doc["multiscales"][0]
        omero = ome_doc["omero"]
        arr0_doc = json.loads((out / "0" / "zarr.json").read_text(encoding="utf-8"))
        assert arr0_doc["zarr_format"] == 3
        assert arr0_doc["node_type"] == "array"
        assert arr0_doc["chunk_key_encoding"]["name"] == "default"
        assert (out / "0" / "c" / "0" / "0" / "0" / "0" / "0").is_file()
        assert (out / "1" / "zarr.json").is_file()
        assert (out / "2" / "zarr.json").is_file()

    assert ms["version"] == expected_ver
    assert [d["path"] for d in ms["datasets"]] == ["0", "1", "2"]
    assert ms["datasets"][0]["coordinateTransformations"][0]["scale"] == [2.0, 1.0, 1.5, 0.5, 0.25]
    assert ms["datasets"][1]["coordinateTransformations"][0]["scale"] == [2.0, 1.0, 1.5, 1.0, 0.5]
    assert ms["datasets"][2]["coordinateTransformations"][0]["scale"] == [2.0, 1.0, 1.5, 2.0, 1.0]
    assert [c["label"] for c in omero["channels"]] == ["DAPI", "GFP"]

    # Read back at level 0, 1, 2 without external `zarr` package
    imp0 = readers.open_zarr(out, level=0)
    assert (imp0.n_frames, imp0.n_slices, imp0.n_channels, imp0.height, imp0.width) == (2, 2, 2, 8, 12)
    assert np.array_equal(api.to_numpy(imp0, hyperstack=True), cube)
    assert imp0.calibration.pixel_width == pytest.approx(0.25)
    assert imp0.calibration.pixel_height == pytest.approx(0.5)
    assert imp0.calibration.pixel_depth == pytest.approx(1.5)
    assert imp0.get_prop("OME.ChannelNames") == "DAPI\nGFP"

    imp1 = readers.open_zarr(out, level=1)
    assert (imp1.n_frames, imp1.n_slices, imp1.n_channels, imp1.height, imp1.width) == (2, 2, 2, 4, 6)
    assert imp1.calibration.pixel_width == pytest.approx(0.5)
    assert imp1.calibration.pixel_height == pytest.approx(1.0)
    arr1 = api.to_numpy(imp1, hyperstack=True)
    block = cube[0, 0, 0, 0:2, 0:2]
    expected_val = int(block.max()) if downsample_mode == "max" else int(np.rint(block.mean()))
    assert int(arr1[0, 0, 0, 0, 0]) == expected_val

    imp2 = readers.open_zarr(out, level=2)
    assert (imp2.n_frames, imp2.n_slices, imp2.n_channels, imp2.height, imp2.width) == (2, 2, 2, 2, 3)
    assert imp2.calibration.pixel_width == pytest.approx(1.0)
    assert imp2.calibration.pixel_height == pytest.approx(2.0)

    with pytest.raises(ValueError, match="out of range"):
        readers.open_zarr(out, level=3)


def test_pure_python_zarr_float32_rgb_and_virtual_streaming(tmp_path: pathlib.Path) -> None:
    # Float32 with max downsampling and edge-padded chunks
    arr_f32 = np.linspace(-1.0, 5.0, 6 * 10, dtype=np.float32).reshape(6, 10)
    imp_f32 = api.from_numpy(arr_f32, title="f32_plane")
    out_f32 = tmp_path / "f32_v3.ome.zarr"
    zarr_writer.save_ome_zarr(
        imp_f32,
        out_f32,
        pyramid_levels=2,
        downsample_mode="max",
        zarr_format=3,
        chunks=(4, 4),
    )
    reopened_f32 = readers.open_zarr(out_f32, level=0)
    assert reopened_f32.image_type == GRAY32
    assert np.allclose(api.to_numpy(reopened_f32), arr_f32)
    reopened_f32_l1 = readers.open_zarr(out_f32, level=1)
    assert (reopened_f32_l1.height, reopened_f32_l1.width) == (3, 5)
    assert api.to_numpy(reopened_f32_l1)[0, 0] == pytest.approx(float(arr_f32[0:2, 0:2].max()))

    # VirtualImagePlus streaming directly to pure-Python Zarr v3
    cube = np.arange(2 * 2 * 6 * 8, dtype=np.uint8).reshape(2, 2, 6, 8)
    imp_src = api.from_numpy(cube.reshape(2, 2, 1, 6, 8), title="virt_src")
    tif_path = tmp_path / "virt_src.ome.tif"
    api.save_ome_tiff(imp_src, tif_path)
    zarr_virt = tmp_path / "virt_v3.ome.zarr"
    with api.open_image(tif_path, virtual=True) as virt:
        assert virt.is_virtual() is True
        zarr_writer.save_ome_zarr(virt, zarr_virt, pyramid_levels=2, zarr_format=3)
    reopened_virt = readers.open_zarr(zarr_virt, level=0)
    assert reopened_virt.image_type == GRAY8
    assert np.array_equal(api.to_numpy(reopened_virt, hyperstack=True), cube.reshape(2, 2, 1, 6, 8))

    # RGB v0.4 write & read
    rgb = np.zeros((6, 8, 3), dtype=np.uint8)
    rgb[..., 0] = 30
    rgb[..., 1] = 140
    rgb[..., 2] = 240
    imp_rgb = api.from_numpy(rgb, title="rgb_img", rgb=True)
    out_rgb = tmp_path / "rgb_v2.ome.zarr"
    zarr_writer.save_ome_zarr(imp_rgb, out_rgb, pyramid_levels=2, zarr_format=2)
    reopened_rgb = readers.open_zarr(out_rgb, level=1)
    assert (reopened_rgb.n_channels, reopened_rgb.height, reopened_rgb.width) == (3, 3, 4)


@pytest.mark.parametrize("downsample_mode", ["mean", "max"])
@pytest.mark.parametrize("kind", ["odd_2d", "rgb", "tczyx"])
def test_v3_dimension_names_match_axes_at_every_level(
    tmp_path: pathlib.Path,
    kind: str,
    downsample_mode: str,
) -> None:
    if kind == "odd_2d":
        imp = api.from_numpy(np.arange(9 * 13, dtype=np.uint16).reshape(9, 13), title="odd")
        expected_axes = ["y", "x"]
    elif kind == "rgb":
        rgb = np.zeros((7, 9, 3), dtype=np.uint8)
        rgb[..., 1] = 99
        imp = api.from_numpy(rgb, title="rgb", rgb=True)
        expected_axes = ["c", "y", "x"]
    else:
        imp = api.from_numpy(np.ones((2, 2, 2, 7, 9), dtype=np.uint8), title="tczyx")
        expected_axes = ["t", "c", "z", "y", "x"]

    out = tmp_path / f"{kind}_{downsample_mode}.ome.zarr"
    zarr_writer.save_ome_zarr(
        imp, out, pyramid_levels=3, downsample_mode=downsample_mode, zarr_format=3
    )

    root_doc = json.loads((out / "zarr.json").read_text(encoding="utf-8"))
    ms = root_doc["attributes"]["ome"]["multiscales"][0]
    assert [a["name"] for a in ms["axes"]] == expected_axes
    assert len(ms["datasets"]) == 3
    for lvl in range(3):
        doc = json.loads((out / str(lvl) / "zarr.json").read_text(encoding="utf-8"))
        assert doc["dimension_names"] == expected_axes
        assert len(doc["shape"]) == len(expected_axes)


def test_save_ome_zarr_staging_is_hidden_from_batch_and_cleaned(tmp_path: pathlib.Path) -> None:
    assert batch._is_hidden_or_temp(pathlib.Path(zarr_writer._STAGING_PREFIX + "abc123"))

    out = tmp_path / "existing.ome.zarr"
    out.mkdir()
    (out / "zarr.json").write_text('{"zarr_format": 3, "node_type": "group"}', encoding="utf-8")
    (out / "sentinel.txt").write_text("previous file", encoding="utf-8")
    imp = api.from_numpy(np.arange(35, dtype=np.uint8).reshape(5, 7), title="partial")

    def boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("interrupted")

    original = zarr_writer._downsample_2x_array
    zarr_writer._downsample_2x_array = boom  # type: ignore[assignment]
    try:
        with pytest.raises(RuntimeError, match="interrupted"):
            zarr_writer.save_ome_zarr(imp, out, pyramid_levels=2, zarr_format=3)
    finally:
        zarr_writer._downsample_2x_array = original  # type: ignore[assignment]

    assert (out / "sentinel.txt").read_text(encoding="utf-8") == "previous file"
    assert [p.name for p in tmp_path.iterdir()] == ["existing.ome.zarr"]


def test_save_ome_zarr_validates_new_kwargs(tmp_path: pathlib.Path) -> None:
    imp = api.from_numpy(np.zeros((4, 4), dtype=np.uint8), title="val")
    with pytest.raises(ValueError, match="zarr_format"):
        zarr_writer.save_ome_zarr(imp, tmp_path / "bad_fmt.ome.zarr", zarr_format=99)
    with pytest.raises(ValueError, match="downsample_mode"):
        zarr_writer.save_ome_zarr(imp, tmp_path / "bad_ds.ome.zarr", downsample_mode="median")
    with pytest.raises(ValueError, match="levels"):
        zarr_writer.save_ome_zarr(imp, tmp_path / "bad_lvl.ome.zarr", pyramid_levels=0)


# ---------------------------------------------------------------------------
# 2. Unified `inspect_metadata` & `--inspect [--json]`
# ---------------------------------------------------------------------------
def test_inspect_metadata_across_all_supported_formats(tmp_path: pathlib.Path) -> None:
    # 1. OME-TIFF
    ome_path = tmp_path / "sample.ome.tif"
    cal = Calibration()
    cal.pixel_width = 0.325
    cal.pixel_height = 0.325
    cal.pixel_depth = 1.5
    cal.frame_interval = 2.0
    cal.set_unit("µm")
    cal.set_time_unit("s")
    cube = np.zeros((1, 2, 2, 12, 16), dtype=np.uint16)
    imp_ome = api.from_numpy(cube, title="ome_sample", calibration=cal)
    api.save_ome_tiff(imp_ome, ome_path, channel_names=["DAPI", "GFP"])

    m_ome = readers.inspect_metadata(ome_path)
    assert m_ome["format"] == "OME-TIFF"
    assert m_ome["dtype"] == "uint16"
    assert m_ome["dims"] == {"x": 16, "y": 12, "z": 2, "c": 2, "t": 1}
    assert m_ome["voxel_size"]["x"] == pytest.approx(0.325)
    assert m_ome["voxel_size"]["z"] == pytest.approx(1.5)
    assert m_ome["unit"] == "µm"
    assert m_ome["channels"] == ["DAPI", "GFP"]
    assert m_ome["pyramid_levels"] == 1
    assert m_ome["ome_zarr_version"] is None
    json.dumps(m_ome)

    # 2. Plain TIFF
    tif_path = tmp_path / "plain.tif"
    tifffile.imwrite(str(tif_path), np.zeros((10, 14), dtype=np.uint8), photometric="minisblack")
    m_tif = readers.inspect_metadata(tif_path)
    assert m_tif["format"] == "TIFF"
    assert m_tif["shape"] == [10, 14]
    assert m_tif["dtype"] == "uint8"

    # 3. OME-Zarr v0.4 & v0.5
    z_v2 = tmp_path / "v04.ome.zarr"
    z_v3 = tmp_path / "v05.ome.zarr"
    zarr_writer.save_ome_zarr(imp_ome, z_v2, pyramid_levels=3, zarr_format=2, channel_names=["DAPI", "GFP"])
    zarr_writer.save_ome_zarr(imp_ome, z_v3, pyramid_levels=3, zarr_format=3, channel_names=["DAPI", "GFP"])

    m_z2 = readers.inspect_metadata(z_v2)
    assert m_z2["format"] == "OME-ZARR"
    assert m_z2["ome_zarr_version"] == "0.4"
    assert m_z2["zarr_format"] == 2
    assert m_z2["pyramid_levels"] == 3
    assert m_z2["channels"] == ["DAPI", "GFP"]
    assert m_z2["voxel_size"]["x"] == pytest.approx(0.325)

    m_z3 = readers.inspect_metadata(z_v3)
    assert m_z3["format"] == "OME-ZARR"
    assert m_z3["ome_zarr_version"] == "0.5"
    assert m_z3["zarr_format"] == 3
    assert m_z3["pyramid_levels"] == 3
    assert m_z3["channels"] == ["DAPI", "GFP"]
    assert m_z3["dims"] == {"x": 16, "y": 12, "z": 2, "c": 2, "t": 1}

    # 4. PNG & JPEG
    png_path = tmp_path / "img.png"
    jpg_path = tmp_path / "img.jpg"
    Image.fromarray(np.zeros((12, 20, 3), dtype=np.uint8), mode="RGB").save(png_path)
    Image.fromarray(np.zeros((14, 18), dtype=np.uint8), mode="L").save(jpg_path)

    m_png = readers.inspect_metadata(png_path)
    assert m_png["format"] == "PNG"
    assert m_png["shape"] == [12, 20, 3]
    assert m_png["dims"]["x"] == 20 and m_png["dims"]["y"] == 12 and m_png["dims"]["c"] == 3

    m_jpg = readers.inspect_metadata(jpg_path)
    assert m_jpg["format"] == "JPEG"
    assert m_jpg["shape"] == [14, 18]
    assert m_jpg["dims"]["x"] == 18 and m_jpg["dims"]["y"] == 14

    # 5. AVI
    avi_path = _write_minimal_avi(tmp_path / "movie.avi", width=8, height=6, frames=4)
    m_avi = readers.inspect_metadata(avi_path)
    assert m_avi["format"] == "AVI"
    assert m_avi["dims"] == {"x": 8, "y": 6, "z": 1, "c": 1, "t": 4}
    assert m_avi["dtype"] == "uint8"
    assert m_avi["voxel_size"]["t"] == pytest.approx(0.04)

    # 6. DICOM
    dcm_path = _write_minimal_dicom(tmp_path / "slice.dcm", rows=8, cols=10)
    m_dcm = readers.inspect_metadata(dcm_path)
    assert m_dcm["format"] == "DICOM"
    assert m_dcm["dims"]["x"] == 10 and m_dcm["dims"]["y"] == 8
    assert m_dcm["dtype"] == "uint16"
    assert m_dcm["unit"] == "mm"

    # 7. FITS
    fits_path = tmp_path / "astro.fits"
    imp_fits = api.from_numpy(np.arange(48, dtype=np.uint16).reshape(6, 8), title="astro")
    fits_writer.FitsWriter().run(imp_fits, str(fits_path))
    m_fits = readers.inspect_metadata(fits_path)
    assert m_fits["format"] == "FITS"
    assert m_fits["shape"] == [6, 8]
    assert m_fits["dims"]["x"] == 8 and m_fits["dims"]["y"] == 6
    assert m_fits["dtype"] == "uint16"


def test_cli_inspect_human_and_json_without_pyside6(tmp_path: pathlib.Path, capsys) -> None:
    imp = api.from_numpy(np.arange(2 * 8 * 8, dtype=np.uint16).reshape(2, 8, 8), title="z_cli")
    zarr_dir = tmp_path / "cli_inspect.ome.zarr"
    zarr_writer.save_ome_zarr(imp, zarr_dir, pyramid_levels=2, zarr_format=3)

    rc_text = entry.main(["--inspect", str(zarr_dir)])
    assert rc_text == 0
    out_text = capsys.readouterr().out
    assert "OME-ZARR" in out_text
    assert "Pyramid levels: 2" in out_text
    assert "OME-Zarr: v0.5" in out_text

    rc_json = entry.main(["--inspect", str(zarr_dir), "--json"])
    assert rc_json == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["format"] == "OME-ZARR"
    assert payload["ome_zarr_version"] == "0.5"
    assert payload["pyramid_levels"] == 2

    rc_missing = entry.main(["--inspect", str(tmp_path / "missing.tif")])
    assert rc_missing == 1
    assert "does not exist" in capsys.readouterr().err

    probe = (
        "import sys, json\n"
        "from pyfiji.__main__ import main\n"
        f"rc = main(['--inspect', {str(zarr_dir)!r}, '--json'])\n"
        "assert rc == 0, rc\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# Conversion destinations
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("suffix", [".ome.zarr", ".ome.tif", ".tif", ".png", ".jpeg", ".nii.gz", ".mrc", ".nrrd"])
def test_convert_requires_explicit_overwrite(tmp_path, suffix, capsys):
    source = tmp_path / "input.tif"
    tifffile.imwrite(source, np.full((8, 8), 7, dtype=np.uint8))
    dest = tmp_path / ("result" + suffix)
    args = ["--convert", str(source), "-o", str(dest), "--json"]
    assert entry.main(args) == 0
    capsys.readouterr()
    sentinel = dest / "sentinel.txt" if dest.is_dir() else dest
    sentinel.write_bytes(b"prior")

    assert entry.main(args) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["error"] == f"Destination already exists: {dest}. Pass --overwrite to replace it."
    assert sentinel.read_bytes() == b"prior"
    assert entry.main([*args, "--overwrite"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    if suffix == ".ome.zarr":
        assert not sentinel.exists() and batch._target_is_complete(dest)
    else:
        assert dest.read_bytes() != b"prior" and dest.stat().st_size > 0
    assert set(tmp_path.iterdir()) == {source, dest}


@pytest.mark.parametrize("suffix", [".ome.zarr", ".png"])
def test_convert_overwrite_refuses_unrelated_directory(tmp_path, suffix, capsys):
    source = tmp_path / "input.tif"
    tifffile.imwrite(source, np.zeros((8, 8), dtype=np.uint8))
    dest = tmp_path / ("result" + suffix)
    dest.mkdir()
    (dest / "notes.txt").write_bytes(b"keep")
    assert entry.main(["--convert", str(source), "-o", str(dest), "--overwrite", "--json"]) == 1
    assert not json.loads(capsys.readouterr().out)["ok"]
    assert (dest / "notes.txt").read_bytes() == b"keep"
    assert set(tmp_path.iterdir()) == {source, dest}


@pytest.mark.parametrize("failure", ["error", "silent", "truncated"])
def test_failed_convert_overwrite_preserves_file(tmp_path, monkeypatch, capsys, failure):
    source, dest = tmp_path / "input.tif", tmp_path / "result.tif"
    tifffile.imwrite(source, np.zeros((8, 8), dtype=np.uint8))
    tifffile.imwrite(dest, np.full((8, 8), 99, dtype=np.uint8))
    before = dest.read_bytes()

    def fail_save(imp, fmt, path):
        if failure != "silent":
            pathlib.Path(path).write_bytes(b"junk")
        if failure == "error":
            raise OSError("disk full")

    monkeypatch.setattr(IJ, "save_as", fail_save)
    assert entry.main(["--convert", str(source), "-o", str(dest), "--overwrite", "--json"]) == 1
    assert not json.loads(capsys.readouterr().out)["ok"]
    assert dest.read_bytes() == before
    assert set(tmp_path.iterdir()) == {source, dest}


# ---------------------------------------------------------------------------
# 3. Batch CLI & API: --dry-run, --resume, --report, --pyramid-levels, --zarr-format
# ---------------------------------------------------------------------------
def test_batch_folder_dry_run_resume_report_and_ome_zarr_export(tmp_path: pathlib.Path) -> None:
    in_dir = tmp_path / "inputs"
    out_dir = tmp_path / "zarr_out"
    report_file = tmp_path / "reports" / "batch_report.json"
    in_dir.mkdir()

    for idx in range(2):
        arr = np.full((8, 12), (idx + 1) * 10, dtype=np.uint8)
        tifffile.imwrite(str(in_dir / f"img_{idx}.tif"), arr, photometric="minisblack")

    # 1. Dry-run plans outputs without creating out_dir or writing any stores.
    dry_summary = batch.run_batch_folder(
        in_dir,
        out_dir=out_dir,
        output_format="ome-zarr",
        pyramid_levels=3,
        zarr_format=3,
        dry_run=True,
    )
    assert dry_summary["dry_run"] is True
    assert dry_summary["total"] == 2
    assert dry_summary["planned"] == 2
    assert dry_summary["succeeded"] == 0
    assert dry_summary["failed"] == 0
    assert not out_dir.exists()
    assert [e["status"] for e in dry_summary["files"]] == ["planned", "planned"]
    assert dry_summary["files"][0]["output_path"].endswith("img_0.ome.zarr")

    # 2. Pre-create img_0.ome.zarr and run with resume=True + report_path.
    pre_existing = out_dir / "img_0.ome.zarr"
    pre_imp = api.from_numpy(np.full((8, 12), 99, dtype=np.uint8), title="existing")
    zarr_writer.save_ome_zarr(pre_imp, pre_existing, pyramid_levels=3, zarr_format=3)

    resumed_summary = batch.run_batch_folder(
        in_dir,
        out_dir=out_dir,
        output_format="ome-zarr",
        pyramid_levels=3,
        zarr_format=3,
        resume=True,
        report_path=report_file,
    )
    assert resumed_summary["total"] == 2
    assert resumed_summary["skipped"] == 1
    assert resumed_summary["succeeded"] == 1
    assert resumed_summary["failed"] == 0
    assert [e["status"] for e in resumed_summary["files"]] == ["skipped", "ok"]
    assert report_file.is_file()
    report_data = json.loads(report_file.read_text(encoding="utf-8"))
    assert report_data["skipped"] == 1
    assert report_data["succeeded"] == 1

    # img_0 was preserved untouched (still 99), while img_1 was written as 3-level v0.5 OME-Zarr!
    reopened_0 = readers.open_zarr(pre_existing, level=0)
    assert int(api.to_numpy(reopened_0)[0, 0]) == 99
    meta_1 = readers.inspect_metadata(out_dir / "img_1.ome.zarr")
    assert meta_1["format"] == "OME-ZARR"
    assert meta_1["ome_zarr_version"] == "0.5"
    assert meta_1["pyramid_levels"] == 3


def test_cli_subprocess_batch_dry_run_resume_report_zarr_flags_zero_pyside6(tmp_path: pathlib.Path) -> None:
    in_dir = tmp_path / "cli_in"
    out_dir = tmp_path / "cli_out"
    report_path = tmp_path / "cli_report.json"
    in_dir.mkdir()
    tifffile.imwrite(str(in_dir / "a.tif"), np.full((8, 8), 20, dtype=np.uint8), photometric="minisblack")
    tifffile.imwrite(str(in_dir / "b.tif"), np.full((8, 8), 40, dtype=np.uint8), photometric="minisblack")

    # --dry-run via subprocess CLI
    dry_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyfiji",
            "--no-prefs",
            "--batch-folder",
            str(in_dir),
            "--out-dir",
            str(out_dir),
            "--output-format",
            "ome-zarr",
            "--pyramid-levels",
            "2",
            "--zarr-format",
            "3",
            "--dry-run",
            "--json",
        ],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert dry_proc.returncode == 0, dry_proc.stderr
    dry_json = json.loads(dry_proc.stdout)
    assert dry_json["planned"] == 2
    assert not out_dir.exists()

    # Full run with --eval, --output-format ome-zarr, --pyramid-levels 2, --zarr-format 3, --report
    run_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyfiji",
            "--no-prefs",
            "--batch-folder",
            str(in_dir),
            "--out-dir",
            str(out_dir),
            "--eval",
            'run("Invert");',
            "--output-format",
            "ome-zarr",
            "--pyramid-levels",
            "2",
            "--zarr-format",
            "3",
            "--report",
            str(report_path),
            "--json",
        ],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert run_proc.returncode == 0, run_proc.stderr
    run_json = json.loads(run_proc.stdout)
    assert run_json["succeeded"] == 2
    assert report_path.is_file()

    # Verify Invert ran and 2-level v0.5 OME-Zarr was written
    reopened_a = readers.open_zarr(out_dir / "a.ome.zarr", level=0)
    assert int(api.to_numpy(reopened_a)[0, 0]) == 235
    assert readers.inspect_metadata(out_dir / "a.ome.zarr")["pyramid_levels"] == 2
    assert readers.inspect_metadata(out_dir / "a.ome.zarr")["ome_zarr_version"] == "0.5"

    # --resume skips both existing outputs, and the zero-PySide6 probe resumes the same
    # complete stores (read-only: nothing is rewritten), so the two run concurrently.
    probe = (
        "import sys\n"
        "from pyfiji.__main__ import main\n"
        f"rc = main(['--no-prefs', '--batch-folder', {str(in_dir)!r}, '--out-dir', {str(out_dir)!r}, '--output-format', 'ome-zarr', '--resume', '--json'])\n"
        "assert rc == 0, rc\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    resume_proc, qt_proc = _run_cli_concurrently(
        [
            [
                sys.executable, "-m", "pyfiji", "--no-prefs",
                "--batch-folder", str(in_dir),
                "--out-dir", str(out_dir),
                "--output-format", "ome-zarr",
                "--resume",
                "--json",
            ],
            [sys.executable, "-c", probe],
        ],
        [60, 60],
    )
    assert resume_proc.returncode == 0, resume_proc.stderr
    resume_json = json.loads(resume_proc.stdout)
    assert resume_json["skipped"] == 2
    assert resume_json["succeeded"] == 0

    # Zero PySide6 imports check for new CLI flags
    assert qt_proc.returncode == 0, qt_proc.stderr or qt_proc.stdout
