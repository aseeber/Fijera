"""Tests for Batch 38 B38-5: headless QC report sheets, BIDS sidecar, and CLI `--qc-report`."""
from __future__ import annotations

import base64
import json
import os
import pathlib
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import numpy as np
import pytest
import tifffile

from pyfiji import __main__ as entry, api
from pyfiji.ext import batch, readers, reporting, zarr_writer
from pyfiji.ij1 import analyzer, imagej, macro, opener
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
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


def _parse_png_chunks(raw: bytes) -> list[tuple[bytes, bytes]]:
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    chunks: list[tuple[bytes, bytes]] = []
    while pos < len(raw):
        (length,) = struct.unpack(">I", raw[pos : pos + 4])
        ctype = raw[pos + 4 : pos + 8]
        cdata = raw[pos + 8 : pos + 8 + length]
        (crc_stored,) = struct.unpack(">I", raw[pos + 8 + length : pos + 12 + length])
        crc_calc = zlib.crc32(ctype + cdata) & 0xFFFFFFFF
        assert crc_stored == crc_calc, f"CRC mismatch on chunk {ctype!r}"
        chunks.append((ctype, cdata))
        pos += 12 + length
    assert pos == len(raw)
    return chunks


def test_save_png_rgb_and_grayscale_valid_chunks_and_roundtrip(tmp_path: pathlib.Path) -> None:
    # 1. RGB PNG (color type 2)
    rgb = np.zeros((10, 14, 3), dtype=np.uint8)
    rgb[..., 0] = np.arange(14, dtype=np.uint8)[None, :] * 15
    rgb[..., 1] = np.arange(10, dtype=np.uint8)[:, None] * 20
    rgb[..., 2] = 123

    out_rgb = tmp_path / "nested" / "test_rgb.png"
    ret = reporting.save_png_rgb(rgb, out_rgb)
    assert ret == out_rgb
    raw = out_rgb.read_bytes()
    chunks = _parse_png_chunks(raw)
    assert [c[0] for c in chunks] == [b"IHDR", b"IDAT", b"IEND"]
    width, height, bit_depth, color_type, comp, filt, inter = struct.unpack(">IIBBBBB", chunks[0][1])
    assert (width, height, bit_depth, color_type, comp, filt, inter) == (14, 10, 8, 2, 0, 0, 0)

    decompressed = zlib.decompress(chunks[1][1])
    row_stride = 1 + 14 * 3
    assert len(decompressed) == 10 * row_stride
    rows = np.frombuffer(decompressed, dtype=np.uint8).reshape(10, row_stride)
    assert np.all(rows[:, 0] == 0)
    assert np.array_equal(rows[:, 1:].reshape(10, 14, 3), rgb)

    reopened_rgb = opener.open_image(str(out_rgb))
    try:
        assert reopened_rgb is not None
        assert np.array_equal(api.to_numpy(reopened_rgb), rgb)
    finally:
        if reopened_rgb is not None:
            reopened_rgb.close()

    # 2. Grayscale PNG (color type 0)
    gray = np.arange(8 * 12, dtype=np.uint8).reshape(8, 12)
    out_gray = tmp_path / "test_gray.png"
    reporting.save_png_rgb(gray, out_gray)
    gray_chunks = _parse_png_chunks(out_gray.read_bytes())
    gw, gh, gbd, gct, _, _, _ = struct.unpack(">IIBBBBB", gray_chunks[0][1])
    assert (gw, gh, gbd, gct) == (12, 8, 8, 0)
    reopened_gray = opener.open_image(str(out_gray))
    try:
        assert reopened_gray is not None
        assert np.array_equal(api.to_numpy(reopened_gray), gray)
    finally:
        if reopened_gray is not None:
            reopened_gray.close()


def test_build_qc_montage_grid_geometry_projections_and_normalization() -> None:
    arr_2d = np.arange(8 * 8, dtype=np.uint16).reshape(8, 8) * 500
    arr_rgb = np.zeros((20, 30, 3), dtype=np.uint8)
    arr_rgb[..., 0] = 250
    arr_3d = np.zeros((3, 16, 16), dtype=np.float32)
    arr_3d[1, 4:12, 4:12] = 10.0
    arr_5d = np.zeros((2, 2, 2, 12, 12), dtype=np.uint8)
    arr_5d[1, 1, 0, :, :] = 200
    imp_gray = api.from_numpy(np.arange(2 * 10 * 10, dtype=np.uint8).reshape(2, 10, 10), title="stack")
    rgb_imp_arr = np.full((6, 6, 3), 90, dtype=np.uint8)
    rgb_imp_arr[0, 0] = [10, 200, 30]
    imp_rgb = api.from_numpy(rgb_imp_arr, title="rgb_imp", rgb=True)

    # 6 items with cols=3 -> 2 rows x 3 cols
    montage = reporting.build_qc_montage(
        [arr_2d, arr_rgb, arr_3d, arr_5d, imp_gray, imp_rgb],
        cols=3,
        tile_size=32,
        pad=4,
        normalize=True,
        bg=24,
    )
    assert montage.dtype == np.uint8
    assert montage.shape == (2 * 32 + 3 * 4, 3 * 32 + 4 * 4, 3)
    # Outer padding border matches [bg, bg, bg]
    assert np.all(montage[:4, :, :] == 24)
    assert np.all(montage[:, :4, :] == 24)
    # Tile (0, 0) stretched 0..255
    tile0 = montage[4:36, 4:36]
    assert int(tile0.min()) == 0
    assert int(tile0.max()) == 255
    # Tile (0, 2) from arr_3d has max-intensity projected center bright
    tile2 = montage[4:36, 4 + 2 * 36 : 4 + 2 * 36 + 32]
    assert int(tile2[16, 16, 0]) == 255
    assert int(tile2[0, 0, 0]) == 0

    # Auto cols for 5 items -> ceil(sqrt(5)) = 3 cols, 2 rows, trailing 6th slot is bg
    auto_m = reporting.build_qc_montage(
        [np.full((4, 4), 100, dtype=np.uint8) for _ in range(5)],
        tile_size=16,
        pad=2,
        normalize=False,
        bg=17,
    )
    assert auto_m.shape == (2 * 16 + 3 * 2, 3 * 16 + 4 * 2, 3)
    # Trailing unused cell (row 1, col 2) stays [bg, bg, bg]
    y_unused = 2 + 1 * (16 + 2)
    x_unused = 2 + 2 * (16 + 2)
    assert np.all(auto_m[y_unused : y_unused + 16, x_unused : x_unused + 16] == 17)

    with pytest.raises(ValueError, match="at least one image"):
        reporting.build_qc_montage([])


def test_build_histogram_svg_valid_xml_and_escaping() -> None:
    arr = np.linspace(0.0, 100.0, 64, dtype=np.float32).reshape(8, 8)
    svg = reporting.build_histogram_svg(
        arr,
        bins=16,
        width=300,
        height=120,
        title='Sample <A&B> "1"',
    )
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert root.attrib["width"] == "300"
    assert root.attrib["height"] == "120"
    rects = [el for el in root.iter() if el.tag.endswith("rect")]
    assert len(rects) >= 2  # background + histogram bars
    text_blob = " ".join(el.text or "" for el in root.iter() if el.text)
    assert "Sample <A&B>" in text_blob
    assert "min=" in text_blob and "max=" in text_blob and "mean=" in text_blob

    # Constant & all-NaN edge cases still produce valid XML
    const_svg = reporting.build_histogram_svg(np.full((4, 4), 42, dtype=np.uint8))
    ET.fromstring(const_svg)
    nan_svg = reporting.build_histogram_svg(np.full((4, 4), np.nan, dtype=np.float32))
    assert "No finite pixels" in ET.fromstring(nan_svg).itertext() or "No finite pixels" in nan_svg


def test_build_bids_sidecar_from_imageplus_and_inspect_metadata(tmp_path: pathlib.Path) -> None:
    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.5
    cal.pixel_depth = 1.5
    cal.frame_interval = 2.0
    cal.set_unit("µm")
    cal.set_time_unit("s")
    imp = api.from_numpy(
        np.zeros((1, 3, 2, 16, 20), dtype=np.uint16),
        title="bids_cell",
        calibration=cal,
    )
    api.set_calibration(imp, channel_names=["DAPI", "GFP"])

    sidecar_imp = reporting.build_bids_sidecar(imp, extra={"Modality": "SPIM"})
    assert sidecar_imp["Title"] == "bids_cell"
    assert sidecar_imp["ImageShape"] == [1, 3, 2, 16, 20]
    assert sidecar_imp["Dtype"] == "uint16"
    assert sidecar_imp["PixelSize"] == [0.25, 0.5, 1.5]
    assert sidecar_imp["PixelSizeUnits"] == "um"
    assert sidecar_imp["FrameInterval"] == pytest.approx(2.0)
    assert sidecar_imp["Channels"] == ["DAPI", "GFP"]
    assert sidecar_imp["Modality"] == "SPIM"
    json.dumps(sidecar_imp)

    zarr_dir = tmp_path / "bids_test.ome.zarr"
    zarr_writer.save_ome_zarr(imp, zarr_dir, pyramid_levels=2, zarr_format=3, channel_names=["DAPI", "GFP"])
    meta = readers.inspect_metadata(zarr_dir)
    sidecar_meta = reporting.build_bids_sidecar(meta)
    assert sidecar_meta["Title"] == "bids_test.ome.zarr"
    assert sidecar_meta["Dtype"] == "uint16"
    assert sidecar_meta["PixelSize"] == [0.25, 0.5, 1.5]
    assert sidecar_meta["PixelSizeUnits"] == "um"
    assert sidecar_meta["Channels"] == ["DAPI", "GFP"]
    assert sidecar_meta["Format"] == "OME-ZARR"
    assert sidecar_meta["PyramidLevels"] == 2
    json.dumps(sidecar_meta)


def test_bids_sidecar_converts_mixed_ome_units_from_image_and_metadata(tmp_path):
    path = tmp_path / "mixed.ome.tif"
    tifffile.imwrite(
        path, np.zeros((2, 4, 5), np.uint16), photometric="minisblack",
        metadata={
            "axes": "ZYX", "PhysicalSizeX": 0.125, "PhysicalSizeY": 0.375,
            "PhysicalSizeZ": 2.5, "PhysicalSizeZUnit": "nm",
        },
    )
    meta = readers.inspect_metadata(path)
    with closing(api.open_image(path)) as imp:
        for source in (imp, meta):
            sidecar = reporting.bids_sidecar(source)
            assert sidecar["PixelSize"] == pytest.approx([0.125, 0.375, 0.0025])
            assert sidecar["PixelSizeUnits"] == "um"


@pytest.mark.parametrize("suffix", [".ome.zarr", ".npz", ".tif"])
def test_bids_sidecar_preserves_per_axis_calibration_from_other_readers(tmp_path, suffix):
    path = tmp_path / f"mixed{suffix}"
    data = np.zeros((2, 4, 5), np.uint16)
    if suffix == ".ome.zarr":
        cal = Calibration()
        cal.pixel_width, cal.pixel_height, cal.pixel_depth = 0.125, 375.0, 0.002
        cal.set_unit("µm")
        cal.set_y_unit("nm")
        cal.set_z_unit("mm")
        with closing(api.from_numpy(data, calibration=cal)) as imp:
            zarr_writer.save_ome_zarr(imp, path)
    elif suffix == ".npz":
        np.savez(path, data=data, __pyfiji_pixel_sizes__=[0.125, 375, 0.002],
                 __pyfiji_units__=["um", "nm", "mm"])
    else:
        tifffile.imwrite(
            path, data, imagej=True, resolution=(8, 1 / 375),
            metadata={"axes": "ZYX", "unit": "um", "yunit": "nm", "spacing": 0.002, "zunit": "mm"},
        )
    meta = readers.inspect_metadata(path)
    assert meta["voxel_units"] == {"x": "µm", "y": "nm", "z": "mm"}
    sidecar = reporting.build_bids_sidecar(meta)
    assert sidecar["PixelSizeUnits"] == "um"
    assert sidecar["PixelSize"] == pytest.approx([0.125, 0.375, 2.0])


def test_bids_sidecar_converts_both_axes_to_x_even_with_a_different_summary_unit():
    meta = {
        "unit": "µm",
        "voxel_size": {"x": 0.5, "y": 0.375, "z": 2.5},
        "voxel_units": {"x": "cm", "y": "μm", "z": "nm"},
    }
    sidecar = reporting.build_bids_sidecar(meta)
    assert sidecar["PixelSizeUnits"] == "cm"
    assert sidecar["PixelSize"] == pytest.approx([0.5, 3.75e-5, 2.5e-7])


@pytest.mark.parametrize("unit", ["pixel", "custom"])
def test_bids_sidecar_rejects_incompatible_axis_units(unit):
    cal = Calibration()
    cal.set_unit("µm")
    cal.set_y_unit(unit)
    meta = {"unit": "µm", "voxel_size": {"x": 1, "y": 1}, "voxel_units": {"y": unit}}
    with closing(api.from_numpy(np.zeros((4, 5), np.uint8), calibration=cal)) as imp:
        for source in (imp, meta):
            with pytest.raises(ValueError, match=rf"Y.*{unit}.*um"):
                reporting.build_bids_sidecar(source)


def test_export_qc_report_standalone_html_escaping_and_bids_sidecar(tmp_path: pathlib.Path) -> None:
    imp1 = api.from_numpy(np.arange(64, dtype=np.uint8).reshape(8, 8), title="tile_one")
    api.set_calibration(imp1, pixel_width=0.5, pixel_height=0.5, unit="um")
    arr2 = np.zeros((10, 12, 3), dtype=np.uint8)
    arr2[..., 1] = 200

    out_html = tmp_path / "reports" / "qc_sheet.html"
    written = reporting.export_qc_report(
        [("<script>alert(1)</script> & tile1", imp1), ("rgb_tile", arr2)],
        out_html,
        title='QC <Report> & "Sheet"',
        include_montage=True,
        include_histograms=True,
        include_bids_json=True,
    )
    assert written == out_html
    assert out_html.is_file()

    content = out_html.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in content
    assert "<script>alert(1)</script>" not in content
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; tile1" in content
    assert "QC &lt;Report&gt; &amp; &quot;Sheet&quot;" in content
    assert "<svg " in content

    # Embedded base64 PNG montage decodes to a valid PNG
    m = re.search(r'src="data:image/png;base64,([A-Za-z0-9+/=]+)"', content)
    assert m is not None
    png_bytes = base64.b64decode(m.group(1))
    chunks = _parse_png_chunks(png_bytes)
    assert chunks[0][0] == b"IHDR"

    # Sibling .bids.json written
    sidecar_path = out_html.with_suffix(".bids.json")
    assert sidecar_path.is_file()
    sidecar_data = json.loads(sidecar_path.read_text(encoding="utf-8"))
    assert sidecar_data["PixelSize"] == [0.5, 0.5]
    assert sidecar_data["PixelSizeUnits"] == "um"
    assert len(sidecar_data["Images"]) == 2

    # Single ImagePlus + include_bids_json=True writes top-level BIDS sidecar without "Images" list
    single_html = tmp_path / "single_qc.html"
    reporting.export_qc_report(
        imp1,
        single_html,
        include_montage=False,
        include_histograms=False,
        include_bids_json=True,
    )
    single_text = single_html.read_text(encoding="utf-8")
    assert "data:image/png;base64," not in single_text
    assert "<svg " not in single_text
    assert "tile_one" in single_text
    single_bids = json.loads(single_html.with_suffix(".bids.json").read_text(encoding="utf-8"))
    assert single_bids["ImageShape"] == [1, 1, 1, 8, 8]
    assert "Images" not in single_bids

    with pytest.raises(TypeError):
        reporting.build_bids_sidecar("not_an_image")


def test_export_qc_report_from_batch_summary_without_images_and_downsample_resize(tmp_path: pathlib.Path) -> None:
    # Area-averaging downsample from 64x64 to 16x16
    big = np.full((64, 64), 100, dtype=np.uint8)
    big[:32, :32] = 200
    down = reporting.build_qc_montage([big], tile_size=16, pad=0, normalize=False)
    assert down.shape == (16, 16, 3)
    assert int(down[0, 0, 0]) == 200
    assert int(down[15, 15, 0]) == 100

    in_dir = tmp_path / "sum_in"
    out_dir = tmp_path / "sum_out"
    in_dir.mkdir()
    tifffile.imwrite(str(in_dir / "x.tif"), np.arange(8 * 8, dtype=np.uint8).reshape(8, 8), photometric="minisblack")
    summary = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="tiff")

    summary_html = tmp_path / "summary_only.html"
    reporting.export_qc_report(summary, summary_html)
    summary_text = summary_html.read_text(encoding="utf-8")
    assert "data:image/png;base64," in summary_text
    assert "<svg " in summary_text
    assert "x.tif" in summary_text


def test_batch_folder_and_cli_qc_report_end_to_end_without_pyside6(tmp_path: pathlib.Path) -> None:
    in_dir = tmp_path / "batch_in"
    out_dir = tmp_path / "batch_out"
    in_dir.mkdir()
    tifffile.imwrite(str(in_dir / "a.tif"), np.full((12, 16), 20, dtype=np.uint8), photometric="minisblack")
    tifffile.imwrite(str(in_dir / "b.tif"), np.arange(12 * 16, dtype=np.uint16).reshape(12, 16), photometric="minisblack")

    # 1. dry-run must NOT write qc_report
    dry_qc = tmp_path / "dry_qc.html"
    dry_summary = batch.run_batch_folder(
        in_dir,
        out_dir=out_dir,
        output_format="tiff",
        dry_run=True,
        qc_report_path=dry_qc,
    )
    assert dry_summary["dry_run"] is True
    assert "qc_report" not in dry_summary
    assert not dry_qc.exists()

    zarr_dir = tmp_path / "sample.ome.zarr"
    imp_z = api.from_numpy(np.arange(2 * 8 * 8, dtype=np.uint16).reshape(2, 8, 8), title="z_qc")
    zarr_writer.save_ome_zarr(imp_z, zarr_dir, pyramid_levels=2, zarr_format=3)
    inspect_qc = tmp_path / "cli_inspect_qc.html"
    batch_qc = tmp_path / "cli_batch_qc.html"
    probe = (
        "import sys\n"
        "import pyfiji.ext.reporting\n"
        "from pyfiji.__main__ import main\n"
        f"rc1 = main(['--inspect', {str(in_dir / 'a.tif')!r}, '--qc-report', {str(tmp_path / 'probe_insp.html')!r}])\n"
        "assert rc1 == 0, rc1\n"
        f"rc2 = main(['--no-prefs', '--batch-folder', {str(in_dir)!r}, '--eval', 'run(\"Invert\");', '--qc-report', {str(tmp_path / 'probe_batch.html')!r}, '--json'])\n"
        "assert rc2 == 0, rc2\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
        "assert 'matplotlib' not in sys.modules\n"
    )
    # The three CLI runs write to distinct report files and only read in_dir / zarr_dir.
    proc_batch, proc_inspect, proc_probe = _run_cli_concurrently(
        [
            # 2. CLI --batch-folder ... --qc-report ... --json
            [
                sys.executable, "-m", "pyfiji", "--no-prefs",
                "--batch-folder", str(in_dir),
                "--eval", 'run("Invert");',
                "--qc-report", str(batch_qc),
                "--json",
            ],
            # 3. CLI --inspect ... --qc-report ... on OME-Zarr
            [
                sys.executable, "-m", "pyfiji",
                "--inspect", str(zarr_dir),
                "--qc-report", str(inspect_qc),
                "--json",
            ],
            # 5. Zero PySide6 / PIL / matplotlib imports for reporting + CLI --qc-report
            [sys.executable, "-c", probe],
        ],
        [60, 60, 60],
    )
    assert proc_batch.returncode == 0, proc_batch.stderr
    batch_payload = json.loads(proc_batch.stdout)
    assert batch_payload["succeeded"] == 2
    assert batch_payload["qc_report"] == str(batch_qc)
    assert batch_qc.is_file()
    batch_html = batch_qc.read_text(encoding="utf-8")
    assert "data:image/png;base64," in batch_html
    assert "<svg " in batch_html
    assert "a.tif" in batch_html and "b.tif" in batch_html

    assert proc_inspect.returncode == 0, proc_inspect.stderr
    inspect_payload = json.loads(proc_inspect.stdout)
    assert inspect_payload["format"] == "OME-ZARR"
    assert inspect_qc.is_file()
    inspect_html = inspect_qc.read_text(encoding="utf-8")
    assert "data:image/png;base64," in inspect_html
    assert "<svg " in inspect_html
    assert "OME-ZARR" in inspect_html

    # 4. --qc-report without --batch-folder or --inspect fails cleanly
    with pytest.raises(SystemExit) as exc_bad:
        entry.main(["--qc-report", str(tmp_path / "bad.html")])
    assert exc_bad.value.code == 2

    assert proc_probe.returncode == 0, proc_probe.stderr or proc_probe.stdout


def _qc_sample_images() -> list[tuple[str, np.ndarray]]:
    rng = np.random.default_rng(7)
    return [
        ("gray16", rng.integers(0, 60000, size=(300, 200), dtype=np.uint16)),
        ("gray8", rng.integers(10, 200, size=(150, 260), dtype=np.uint8)),
        ("float", rng.random((90, 90)).astype(np.float32) * 5.0),
        ("rgb", rng.integers(0, 255, size=(140, 140, 3), dtype=np.uint8)),
        ("stack", rng.integers(0, 4000, size=(3, 64, 80), dtype=np.uint16)),
    ]


def test_qc_preview_matches_full_resolution_path_exactly(tmp_path: pathlib.Path) -> None:
    items = _qc_sample_images()
    previews = [reporting.make_qc_preview(arr, label=name) for name, arr in items]

    for (name, arr), prev in zip(items, previews, strict=True):
        proj = reporting._project_to_2d_or_rgb(arr)
        assert prev.label == name
        assert prev.stats == reporting._compute_stats(proj)
        assert reporting._compute_stats(prev) == prev.stats
        assert prev.hist_svg == reporting.build_histogram_svg(proj, title=name)
        assert reporting.build_histogram_svg(prev) == prev.hist_svg
        expected_tile = reporting._resize_rgb(reporting._to_uint8_rgb(proj, normalize=True), 128, 128)
        assert np.array_equal(prev.thumbnail_rgb_u8, expected_tile)

    # Montage tiles are the stored thumbnails verbatim (no second stretch / resize).
    full = reporting.build_qc_montage([(name, arr) for name, arr in items])
    compact = reporting.build_qc_montage(previews)
    assert np.array_equal(full, compact)
    mixed = reporting.build_qc_montage([items[0], previews[1], *previews[2:]])
    assert np.array_equal(full, mixed)

    # The exported report is identical apart from the generation timestamp. The batch path
    # always handed export_qc_report the projected array, so that is the reference.
    stamp = re.compile(r"&middot; [0-9: \-]+ UTC")
    projected = [(name, reporting._project_to_2d_or_rgb(arr)) for name, arr in items]
    full_html = reporting.export_qc_report(projected, tmp_path / "full.html").read_text(encoding="utf-8")
    compact_html = reporting.export_qc_report(previews, tmp_path / "compact.html").read_text(encoding="utf-8")
    assert stamp.sub("", full_html) == stamp.sub("", compact_html)


def test_qc_preview_sidecar_and_tile_size_passthrough() -> None:
    arr = np.arange(40 * 50, dtype=np.uint16).reshape(40, 50)
    prev = reporting.make_qc_preview(arr, label="s", tile_size=(16, 24))
    assert prev.thumbnail_rgb_u8.shape == (16, 24, 3)
    assert prev.thumbnail_rgb_u8.dtype == np.uint8
    side = reporting.build_bids_sidecar(prev, extra={"Label": "s"})
    assert side["Label"] == "s"
    assert side["ImageShape"] == [40, 50]
    assert reporting.build_bids_sidecar(prev)["Software"] == "Fijera"
    # Montage resamples the stored thumbnail without re-stretching its values.
    tile = reporting.build_qc_montage([prev], tile_size=(16, 24), pad=0)
    assert np.array_equal(tile, prev.thumbnail_rgb_u8)


def test_qc_preview_retained_memory_is_bounded_for_large_images() -> None:
    # Build a few 4096x4096 previews, then scale the per-item retention to 100 items.
    n_built, n_items = 3, 100
    previews = []
    for shift in range(n_built):
        big = np.zeros((4096, 4096), dtype=np.uint16)
        big[:: 7 + shift, ::5] = 40000
        previews.append(reporting.make_qc_preview(big, label="big"))
        del big

    per_item = 0
    for prev in previews:
        thumb = prev.thumbnail_rgb_u8
        assert thumb.dtype == np.uint8 and thumb.ndim == 3 and thumb.shape[2] == 3
        assert thumb.shape[0] <= 128 and thumb.shape[1] <= 128
        assert thumb.base is None or thumb.base.nbytes <= 128 * 128 * 3
        per_item = max(per_item, thumb.nbytes + len(prev.hist_svg.encode("utf-8")))
    full_res_bytes = n_items * 4096 * 4096 * 2  # ~3.13 GiB held by the old path
    assert per_item * n_items < 16 * 1024 * 1024
    assert per_item * n_items * 100 < full_res_bytes


# --- w54-3: bit-exact parity of the pure-NumPy fast paths against the original formulas ---


def _ref_to_uint8_rgb(arr: np.ndarray, *, normalize: bool) -> np.ndarray:
    """The pre-w54-3 `_to_uint8_rgb`: repeat to 3 channels first, float64 + isfinite always."""
    if arr.ndim == 2:
        rgb = np.repeat(arr[..., None], 3, axis=2)
    elif arr.ndim == 3 and arr.shape[2] == 3:
        rgb = arr
    else:
        rgb = np.repeat(arr, 3, axis=2)
    if not normalize:
        if rgb.dtype == np.uint8:
            return rgb.copy()
        if rgb.dtype == np.bool_:
            return np.where(rgb, np.uint8(255), np.uint8(0))
        if rgb.dtype == np.uint16:
            scaled = np.rint(rgb.astype(np.float64) * (255.0 / 65535.0))
            return np.clip(scaled, 0.0, 255.0).astype(np.uint8)
        arr_f = rgb.astype(np.float64, copy=False)
        finite = arr_f[np.isfinite(arr_f)]
        if finite.size > 0 and float(np.min(finite)) >= 0.0 and float(np.max(finite)) <= 1.0 and np.issubdtype(rgb.dtype, np.floating):
            arr_f = arr_f * 255.0
        clean = np.where(np.isfinite(arr_f), arr_f, 0.0)
        return np.clip(np.rint(clean), 0.0, 255.0).astype(np.uint8)
    if rgb.dtype == np.bool_:
        return np.where(rgb, np.uint8(255), np.uint8(0))
    arr_f = rgb.astype(np.float64, copy=False)
    finite_mask = np.isfinite(arr_f)
    if not np.any(finite_mask):
        return np.zeros(rgb.shape, dtype=np.uint8)
    finite_vals = arr_f[finite_mask]
    vmin = float(np.min(finite_vals))
    vmax = float(np.max(finite_vals))
    if vmax <= vmin:
        if vmin == 0.0:
            fill = np.uint8(0)
        elif np.issubdtype(rgb.dtype, np.integer) and 0.0 <= vmin <= 255.0:
            fill = np.uint8(round(vmin))
        else:
            fill = np.uint8(128)
        return np.where(finite_mask, fill, np.uint8(0)).astype(np.uint8)
    norm = (arr_f - vmin) * (255.0 / (vmax - vmin))
    clean = np.where(finite_mask, norm, 0.0)
    return np.clip(np.rint(clean), 0.0, 255.0).astype(np.uint8)


def _ref_resize_axis(arr: np.ndarray, target_size: int, axis: int) -> np.ndarray:
    src_size = arr.shape[axis]
    if src_size == target_size:
        return arr
    if src_size > target_size:
        edges = np.linspace(0, src_size, target_size + 1, dtype=np.intp)
        starts = edges[:-1]
        counts = edges[1:] - starts
        summed = np.add.reduceat(arr, starts, axis=axis)
        shape = [1] * arr.ndim
        shape[axis] = target_size
        return summed / counts.reshape(shape)
    idx = (np.arange(target_size, dtype=np.intp) * src_size) // target_size
    return np.take(arr, idx, axis=axis)


def _ref_resize_rgb(rgb: np.ndarray, target_h: int, target_w: int) -> np.ndarray:
    h, w, _ = rgb.shape
    if h == target_h and w == target_w:
        return rgb
    work = rgb.astype(np.float64, copy=False) if (h > target_h or w > target_w) else rgb
    work = _ref_resize_axis(work, target_h, axis=0)
    work = _ref_resize_axis(work, target_w, axis=1)
    if work.dtype == np.uint8:
        return work
    return np.clip(np.rint(work), 0.0, 255.0).astype(np.uint8)


def _ref_stats(arr: np.ndarray) -> dict[str, float | None]:
    arr_f = arr.astype(np.float64, copy=False)
    finite = arr_f[np.isfinite(arr_f)]
    if finite.size == 0:
        return {"min": None, "max": None, "mean": None, "std": None}
    return {
        "min": float(np.min(finite)),
        "max": float(np.max(finite)),
        "mean": float(np.mean(finite)),
        "std": float(np.std(finite)),
    }


def _parity_images() -> list[tuple[str, np.ndarray]]:
    rng = np.random.default_rng(54)
    f32 = rng.random((48, 64)).astype(np.float32) * 9.0
    f32_nan = f32.copy()
    f32_nan[3, 5] = np.nan
    f32_nan[7, 9] = np.inf
    f32_nan[11, 2] = -np.inf
    unit = rng.random((48, 64)).astype(np.float32)
    unit_nan = unit.copy()
    unit_nan[0, 0] = np.nan
    return [
        ("u8", rng.integers(0, 256, size=(48, 64), dtype=np.uint8)),
        ("u8_narrow", rng.integers(20, 90, size=(65, 33), dtype=np.uint8)),
        ("u16", rng.integers(0, 65536, size=(64, 48), dtype=np.uint16)),
        ("i16", rng.integers(-3000, 3000, size=(48, 64), dtype=np.int16)),
        ("i8", rng.integers(-128, 128, size=(48, 64), dtype=np.int8)),
        ("i32", rng.integers(-(2**30), 2**30, size=(48, 64), dtype=np.int32)),
        ("f32", f32),
        ("f32_nonfinite", f32_nan),
        ("f32_unit", unit),
        ("f32_unit_nan", unit_nan),
        ("f32_all_nan", np.full((48, 64), np.nan, dtype=np.float32)),
        ("bool", rng.integers(0, 2, size=(48, 64)).astype(np.bool_)),
        ("bool_all_true", np.ones((16, 16), dtype=np.bool_)),
        ("const0_u8", np.zeros((16, 16), dtype=np.uint8)),
        ("const42_u8", np.full((16, 16), 42, dtype=np.uint8)),
        ("const5000_u16", np.full((16, 16), 5000, dtype=np.uint16)),
        ("const7_f32", np.full((16, 16), 7.0, dtype=np.float32)),
        ("rgb", rng.integers(0, 256, size=(48, 64, 3), dtype=np.uint8)),
        ("rgb_u16", rng.integers(0, 65536, size=(48, 64, 3), dtype=np.uint16)),
        ("gray_hw1", rng.integers(0, 4000, size=(48, 64, 1), dtype=np.uint16)),
        ("gray_hw1_f32", f32_nan[..., None].copy()),
    ]


@pytest.mark.parametrize("normalize", [True, False])
def test_to_uint8_rgb_matches_original_formulas_bit_exactly(normalize: bool) -> None:
    for name, arr in _parity_images():
        expected = _ref_to_uint8_rgb(arr, normalize=normalize)
        got = reporting._to_uint8_rgb(arr, normalize=normalize)
        assert got.dtype == np.uint8 and got.shape == expected.shape, name
        assert np.array_equal(got, expected), name
        compact = reporting._to_uint8_rgb(arr, normalize=normalize, expand_rgb=False)
        assert compact.dtype == np.uint8, name
        if arr.ndim == 3 and arr.shape[2] == 3:
            assert np.array_equal(compact, expected), name
        else:
            assert compact.shape == arr.shape[:2], name
            assert np.array_equal(np.repeat(compact[..., None], 3, axis=2), expected), name
    # The uint8 pass-through is a copy, never a view of the caller's array.
    src = np.arange(16, dtype=np.uint8).reshape(4, 4)
    assert not np.shares_memory(reporting._to_uint8_rgb(src, normalize=False, expand_rgb=False), src)
    assert not np.shares_memory(reporting._to_uint8_rgb(np.dstack([src] * 3), normalize=False), src)
    with pytest.raises(ValueError, match="Expected 2D"):
        reporting._to_uint8_rgb(np.zeros((4, 4, 2), dtype=np.uint8), normalize=True)


@pytest.mark.parametrize(("src", "dst"), [(64, 16), (48, 12), (65, 16), (16, 16), (10, 25), (4096, 128)])
@pytest.mark.parametrize("axis", [0, 1])
@pytest.mark.parametrize("ndim", [2, 3])
def test_resize_axis_matches_reduceat_reference_bit_exactly(src: int, dst: int, axis: int, ndim: int) -> None:
    rng = np.random.default_rng(src * 31 + dst)
    shape = [37, 41, 3][:ndim]
    shape[axis] = src
    arr_u8 = rng.integers(0, 256, size=tuple(shape), dtype=np.uint8)
    arr_f64 = rng.random(tuple(shape)) * 255.0
    got_f = reporting._resize_axis(arr_f64, dst, axis)
    exp_f = _ref_resize_axis(arr_f64, dst, axis)
    assert got_f.dtype == exp_f.dtype and np.array_equal(got_f, exp_f)
    # uint8 is summed in float64 (never modulo 256), matching the float64 reference.
    got_u = reporting._resize_axis(arr_u8, dst, axis)
    exp_u = _ref_resize_axis(arr_u8.astype(np.float64), dst, axis) if src > dst else _ref_resize_axis(arr_u8, dst, axis)
    assert got_u.dtype == exp_u.dtype and np.array_equal(got_u, exp_u)


@pytest.mark.parametrize(
    ("hw", "tile"),
    [((64, 48), (16, 12)), ((65, 33), (16, 16)), ((16, 16), (16, 16)), ((10, 7), (25, 20)), ((64, 10), (16, 25)), ((10, 64), (25, 16))],
)
def test_resize_rgb_matches_original_formulas_bit_exactly(hw: tuple[int, int], tile: tuple[int, int]) -> None:
    rng = np.random.default_rng(hw[0] * 100 + hw[1])
    rgb = rng.integers(0, 256, size=(*hw, 3), dtype=np.uint8)
    expected = _ref_resize_rgb(rgb, *tile)
    got = reporting._resize_rgb(rgb, *tile)
    assert got.dtype == np.uint8 and np.array_equal(got, expected)
    gray = rgb[..., 0].copy()
    got_gray = reporting._resize_rgb(gray, *tile)
    assert got_gray.shape == (*tile, 3) and got_gray.dtype == np.uint8
    assert np.array_equal(got_gray, _ref_resize_rgb(np.repeat(gray[..., None], 3, axis=2), *tile))


def test_compute_stats_and_histogram_match_float64_path_bit_exactly() -> None:
    rng = np.random.default_rng(99)
    cases: list[tuple[str, np.ndarray]] = [(name, arr) for name, arr in _parity_images() if arr.ndim == 2 or arr.shape[2] == 1]
    big = rng.integers(0, 65536, size=(300, 301), dtype=np.uint16)  # > 8192 elements
    cases += [
        ("u16_big", big),
        ("i16_big", (big.astype(np.int32) - 30000).astype(np.int16)),
        ("u8_big", rng.integers(0, 256, size=(200, 257), dtype=np.uint8)),
        ("bool_big", rng.integers(0, 2, size=(200, 257)).astype(np.bool_)),
        ("u16_noncontig", big[::2, ::3]),
        ("u16_transposed", big.T),
        ("u16_last3", rng.integers(0, 65536, size=(2, 1, 1, 60, 70, 4), dtype=np.uint16)[0, 0, 0, ..., :3]),
        ("u8_last3", rng.integers(0, 256, size=(90, 90, 4), dtype=np.uint8)[..., :3]),
    ]
    for name, arr in cases:
        ref = _ref_stats(arr)
        got = reporting._compute_stats(arr)
        assert {k: got[k] for k in ref} == ref, name
        assert got["dtype"] == arr.dtype.name and got["shape"] == list(arr.shape), name
        for bins in (16, 64):
            fast_svg = reporting.build_histogram_svg(arr, bins=bins, title="t")
            assert fast_svg == reporting.build_histogram_svg(arr.astype(np.float64), bins=bins, title="t"), (name, bins)
    assert reporting._compute_stats(np.zeros((0, 4), dtype=np.uint16))["min"] is None


def test_make_qc_preview_and_montage_match_original_pipeline_bit_exactly() -> None:
    items = _parity_images()
    for tile in (128, (16, 12), 48):
        th, tw = (tile, tile) if isinstance(tile, int) else tile
        for name, arr in items:
            proj = reporting._project_to_2d_or_rgb(arr)
            prev = reporting.make_qc_preview(arr, label=name, tile_size=tile)
            expected = _ref_resize_rgb(_ref_to_uint8_rgb(proj, normalize=True), th, tw)
            assert prev.thumbnail_rgb_u8.shape == (th, tw, 3), name
            assert np.array_equal(prev.thumbnail_rgb_u8, expected), name
            assert not prev.thumbnail_rgb_u8.flags.writeable
            ref = _ref_stats(proj)
            assert {k: prev.stats[k] for k in ref} == ref, name
        for normalize in (True, False):
            montage = reporting.build_qc_montage([arr for _, arr in items], tile_size=tile, normalize=normalize, pad=2)
            n_cols = int(np.ceil(np.sqrt(len(items))))
            for idx, (_, arr) in enumerate(items):
                proj = reporting._project_to_2d_or_rgb(arr)
                expected = _ref_resize_rgb(_ref_to_uint8_rgb(proj, normalize=normalize), th, tw)
                row, col = divmod(idx, n_cols)
                y0, x0 = 2 + row * (th + 2), 2 + col * (tw + 2)
                assert np.array_equal(montage[y0 : y0 + th, x0 : x0 + tw], expected), (tile, normalize, idx)


def test_make_qc_preview_4k_uint16_is_fast_and_exact() -> None:
    import time

    rng = np.random.default_rng(4096)
    big = rng.integers(0, 65536, size=(4096, 4096), dtype=np.uint16)
    start = time.perf_counter()
    prev = reporting.make_qc_preview(big, label="4k")
    elapsed = time.perf_counter() - start
    # Pre-w54-3 this took ~4.6 s; the generous bound only guards against a regression to it,
    # with extra headroom on shared CI runners.
    limit_s = 3.5 if os.environ.get("CI") else 2.0
    assert elapsed < limit_s, elapsed
    assert prev.thumbnail_rgb_u8.shape == (128, 128, 3)
    ref = _ref_stats(big)
    assert {k: prev.stats[k] for k in ref} == ref
    # The slow reference pipeline is only run on a quarter-size crop (factor 16) to stay cheap.
    crop = big[:2048, :2048]
    crop_prev = reporting.make_qc_preview(crop, label="crop")
    assert np.array_equal(crop_prev.thumbnail_rgb_u8, _ref_resize_rgb(_ref_to_uint8_rgb(crop, normalize=True), 128, 128))
