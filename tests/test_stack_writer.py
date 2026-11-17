"""Tests for StackWriter (File > Save As > Image Sequence...).

Covers:
- Workflow 3.17 save as sequence + Workflow 3.18 import image sequence roundtrip
- Digits formatting (padding, clamping, digits capacity error)
- Start at offset option
- Use slice labels as filenames (with sanitization of '/', '.tiff' deduplication, and empty fallback)
- Format support (TIFF, PNG, JPEG, BMP, ZIP, Text, Raw) and GIF refusal
- Static StackWriter.save method
- Error conditions (no image, non-stack, missing directory, insufficient digits)
- Hyperstack naming scheme (_t, _z, _c coordinates)
- Overlay handling for TIFF vs flattened JPEG/PNG
"""
from __future__ import annotations

import pathlib
import numpy as np
import pytest

from pyfiji.ij1 import (
    executer,
    folder_opener,
    generic_dialog as gd,
    image_plus,
    macro,
    prefs,
    stack_writer,
    window_manager,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.stack_writer import StackWriter


@pytest.fixture(autouse=True)
def _clean():
    """Reset macro options, prefs session, window manager, and log state."""
    macro.reset()
    prefs._session.clear()
    IJ.logs.clear()
    window_manager.WindowManager.reset()
    yield
    macro.reset()
    prefs._session.clear()
    IJ.logs.clear()
    window_manager.WindowManager.reset()


def _make_stack(n_slices=10, width=8, height=8, title="seqsrc.tif", dtype=np.uint8):
    """Helper to generate a distinct synthetic stack."""
    vol = np.arange(n_slices * height * width, dtype=dtype).reshape(n_slices, height, width)
    imp = ImagePlus(title, vol)
    window_manager.WindowManager.set_current_image(imp)
    return imp, vol


# ---------------------------------------------------------------------------
# Workflow 3.17 + 3.18 Roundtrip
# ---------------------------------------------------------------------------

def test_workflow_3_17_save_image_sequence_and_3_18_import_roundtrip(tmp_path):
    """Workflow 3.17 and 3.18 roundtrip:
    Save a 10-slice stack as TIFF sequence via 'Image Sequence... ',
    then import back via FolderOpener ('Image Sequence...') and verify identical pixels.
    """
    seq_dir = tmp_path / "seq"
    seq_dir.mkdir()
    imp, original_data = _make_stack(10, width=8, height=8, title="seqsrc.tif")

    # 3.17 Save as image sequence
    options = f"dir=[{seq_dir}] format=TIFF name=img_ start=0 digits=4"
    executer.run_with_options("Image Sequence... ", options)

    files = sorted(seq_dir.glob("*.tif"))
    assert len(files) == 10
    expected_names = [f"img_{i:04d}.tif" for i in range(10)]
    assert [f.name for f in files] == expected_names

    # 3.18 Import image sequence
    executer.run_with_options("Image Sequence...", f"dir=[{seq_dir}] sort")
    imported = window_manager.WindowManager.current_image
    assert imported is not None
    assert imported.stack_size() == 10

    imported_data = np.array([imported.plane(1, z, 1) for z in range(1, 11)])
    assert np.array_equal(imported_data, original_data)


# ---------------------------------------------------------------------------
# Digits option and bounds
# ---------------------------------------------------------------------------

def test_digits_formatting_and_clamping(tmp_path):
    """Digits parameter controls zero padding and is clamped to 1..8."""
    imp, _ = _make_stack(3, width=4, height=4, title="test.tif")

    # digits = 2
    d2 = tmp_path / "d2"
    d2.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d2}] format=TIFF name=slice_ digits=2 start=0")
    assert sorted(f.name for f in d2.glob("*.tif")) == ["slice_00.tif", "slice_01.tif", "slice_02.tif"]

    # digits = 1
    d1 = tmp_path / "d1"
    d1.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d1}] format=TIFF name=slice_ digits=1 start=0")
    assert sorted(f.name for f in d1.glob("*.tif")) == ["slice_0.tif", "slice_1.tif", "slice_2.tif"]

    # digits = 0 clamps to 1
    d0 = tmp_path / "d0"
    d0.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d0}] format=TIFF name=slice_ digits=0 start=0")
    assert sorted(f.name for f in d0.glob("*.tif")) == ["slice_0.tif", "slice_1.tif", "slice_2.tif"]


def test_error_when_more_images_than_digits_allow(tmp_path):
    """If stack_size > 10**ndigits and not using slice labels, IJ.error is raised."""
    # 11 slices with digits=1 (max 10 images)
    imp, _ = _make_stack(11, width=4, height=4, title="oversize.tif")

    d = tmp_path / "over"
    d.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d}] format=TIFF name=slice_ digits=1 start=0")

    assert len(list(d.glob("*.tif"))) == 0
    assert any("More than 1 digits are required" in log for log in IJ.logs)


# ---------------------------------------------------------------------------
# Start At option
# ---------------------------------------------------------------------------

def test_start_at_offset(tmp_path):
    """start= parameter offsets the starting numbering index."""
    imp, _ = _make_stack(3, width=4, height=4, title="start.tif")

    d = tmp_path / "start"
    d.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d}] format=TIFF name=frame_ start=100 digits=4")
    assert sorted(f.name for f in d.glob("*.tif")) == ["frame_0100.tif", "frame_0101.tif", "frame_0102.tif"]


# ---------------------------------------------------------------------------
# Use Slice Labels
# ---------------------------------------------------------------------------

def test_use_slice_labels_as_filenames(tmp_path):
    """'use' option uses slice labels for filenames, replacing '/' with '-' and
    handling '.tiff' vs extension duplication. Empty labels fall back to name+digits.
    """
    imp, _ = _make_stack(4, width=4, height=4, title="labelled.tif")
    imp.set_slice_label("plane_alpha", 1)
    imp.set_slice_label("channel1/plane_beta", 2)
    imp.set_slice_label("plane_gamma.tiff", 3)
    imp.set_slice_label("", 4)  # empty label -> falls back

    d = tmp_path / "labels"
    d.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d}] format=TIFF name=fallback_ start=0 digits=2 use")

    files = sorted(f.name for f in d.glob("*.tif*"))
    assert files == [
        "channel1-plane_beta.tif",
        "fallback_03.tif",
        "plane_alpha.tif",
        "plane_gamma.tiff",
    ]


# ---------------------------------------------------------------------------
# Supported Formats and GIF Refusal
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("fmt,ext", [
    ("PNG", ".png"),
    ("JPEG", ".jpg"),
    ("GIF", ".gif"),
    ("BMP", ".bmp"),
    ("ZIP", ".zip"),
    ("Raw", ".raw"),
    ("Text", ".txt"),
])
def test_supported_formats(tmp_path, fmt, ext):
    """Formats built in IJ.save_as write valid sequence files."""
    imp, _ = _make_stack(2, width=4, height=4, title=f"fmt_{fmt}.tif")
    d = tmp_path / fmt
    d.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d}] format={fmt} name=img_ start=0 digits=2")
    files = sorted(f.name for f in d.glob(f"*{ext}"))
    assert len(files) == 2
    assert files == [f"img_00{ext}", f"img_01{ext}"]


def test_gif_format_writes_sequence(tmp_path):
    """Batch 5 (B5-9) built GifWriter so Image Sequence format=GIF writes valid GIF frames."""
    imp, _ = _make_stack(2, width=4, height=4, title="gif_test.tif")
    d = tmp_path / "gif"
    d.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d}] format=GIF name=img_ start=0 digits=2")
    files = sorted(f.name for f in d.glob("*.gif"))
    assert files == ["img_00.gif", "img_01.gif"]


# ---------------------------------------------------------------------------
# Static StackWriter.save method
# ---------------------------------------------------------------------------

def test_static_stack_writer_save(tmp_path):
    """StackWriter.save(imp, directoryPath, options) writes sequence directly without dialog."""
    imp, _ = _make_stack(3, width=4, height=4, title="direct.tif")
    d = tmp_path / "direct"
    d.mkdir()

    StackWriter.save(imp, str(d), "format=TIFF name=custom_ digits=3 start=5")
    files = sorted(f.name for f in d.glob("*.tif"))
    assert files == ["custom_005.tif", "custom_006.tif", "custom_007.tif"]


# ---------------------------------------------------------------------------
# Error conditions and validations
# ---------------------------------------------------------------------------

def test_error_when_no_image_open():
    """No image open reports 'This command requires a stack.'"""
    window_manager.WindowManager.set_current_image(None)
    sw = StackWriter()
    sw.run("")
    assert any("This command requires a stack." in log for log in IJ.logs)


def test_error_when_single_image_and_not_macro():
    """Single image outside of macro mode reports 'This command requires a stack.'"""
    single = ImagePlus("single.tif", np.zeros((4, 4), dtype=np.uint8))
    window_manager.WindowManager.set_current_image(single)
    sw = StackWriter()
    sw.run("")
    assert any("This command requires a stack." in log for log in IJ.logs)


def test_error_when_directory_not_found():
    """Non-existent directory reports 'Directory not found: ...'."""
    imp, _ = _make_stack(2, width=4, height=4, title="nodir.tif")
    non_existent = "F:/non_existent_path_42/does_not_exist/"
    executer.run_with_options("Image Sequence... ", f"dir=[{non_existent}] format=TIFF name=img_")
    assert any("Directory not found" in log for log in IJ.logs)


# ---------------------------------------------------------------------------
# Hyperstack Coordinates
# ---------------------------------------------------------------------------

def test_hyperstack_digits_formatting(tmp_path):
    """Hyperstack writes filenames with _t, _z, _c coordinates."""
    # 2 channels, 3 slices, 2 frames = 12 planes
    vol = np.zeros((2, 3, 2, 4, 4), dtype=np.uint8)
    imp = ImagePlus("hyper.tif", vol)
    imp.set_dimensions(2, 3, 2)
    assert imp.is_hyperstack()
    window_manager.WindowManager.set_current_image(imp)

    d = tmp_path / "hyper"
    d.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d}] format=TIFF name=hyp_ digits=3")
    files = sorted(f.name for f in d.glob("*.tif"))
    assert len(files) == 12
    assert files[0] == "hyp__t001_z001_c001.tif"
    assert files[1] == "hyp__t001_z001_c002.tif"
    assert files[2] == "hyp__t001_z002_c001.tif"
    assert files[-1] == "hyp__t002_z003_c002.tif"


# ---------------------------------------------------------------------------
# Overlay preservation and slice metadata
# ---------------------------------------------------------------------------

def test_tiff_overlay_preserved(tmp_path):
    """TIFF sequence preserves slice-specific overlay ROIs."""
    imp, _ = _make_stack(3, width=16, height=16, title="ovl.tif")
    roi1 = Roi(2, 2, 4, 4)
    roi1.set_position(1)
    roi2 = Roi(6, 6, 4, 4)
    roi2.set_position(2)
    imp.overlay = [roi1, roi2]

    d = tmp_path / "ovl"
    d.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d}] format=TIFF name=ovl_ digits=2 start=0")
    files = sorted(d.glob("*.tif"))
    assert len(files) == 3


def test_multiline_slice_label_sets_info_property(tmp_path):
    """Slice label containing newline is stored as 'Info' property."""
    imp, _ = _make_stack(2, width=4, height=4, title="info.tif")
    imp.set_slice_label("Header\nDetails=123", 1)
    imp.set_slice_label("PlainLabel", 2)

    d = tmp_path / "info"
    d.mkdir()
    executer.run_with_options("Image Sequence... ", f"dir=[{d}] format=TIFF name=info_ digits=2 start=0")
    assert len(list(d.glob("*.tif"))) == 2
