"""LGPLv3 §4(c) About notice, licence files, and OSS release hygiene checks."""
from __future__ import annotations

import pathlib

import numpy as np
import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QLabel                               # noqa: E402

from pyfiji.ij1 import about_box, image_plus, image_window as ij_iw, roi  # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                        # noqa: E402
from pyfiji.ui import command_thread                               # noqa: E402
from pyfiji.ui.image_window import ImageWindow, _licenses_dir      # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clean_marshal(app):
    command_thread._marshal = None
    yield
    command_thread._marshal = None


def _make_about_image():
    """Build an About ImageJ ImagePlus (600x426 RGB + 7-member overlay) without Fiji."""
    rng = np.random.default_rng(42)
    pixels = rng.integers(0, 0xFFFFFF, size=(426, 600), dtype=np.uint32) | np.uint32(0xFF000000)
    imp = ImagePlus("About ImageJ", pixels, image_plus.COLOR_RGB)
    boxes = tuple((i, (10 + i * 20, 14 + i * 25, 120, 22)) for i in range(about_box.LINES))
    imp.set_overlay(about_box.overlay_rois(boxes))
    return imp, pixels.copy(), list(imp.overlay)


def test_about_image_window_shows_lgpl_notice_without_mutating_image(app):
    """ADR 0004 §4(c): About ImageJ window displays Qt LGPLv3 copyright & license pointers."""
    imp, orig_pixels, orig_overlay = _make_about_image()
    ij_iw.center_next_image()
    try:
        win = ImageWindow(app, imp)
    finally:
        # Ensure global static is clean even if constructor failed.
        ij_iw.take_center_on_screen()

    assert win.about_notice is not None
    assert isinstance(win.about_notice, QLabel)
    assert win.about_notice.objectName() == "aboutNoticeFooter"
    assert not win.about_notice.isHidden()
    assert win.about_notice.isVisibleTo(win)

    text = win.about_notice.text()
    assert "Copyright © The Qt Company Ltd and other contributors" in text
    assert "LGPLv3" in text
    for rel in ("licenses/NOTICE.md", "licenses/LGPL-3.0.txt", "licenses/GPL-3.0.txt"):
        assert rel in text
    resolved = _licenses_dir()
    assert resolved.is_dir()
    assert str(resolved) in text
    assert "independent open-source project" in text.lower()
    assert "not affiliated" in text.lower()
    assert "ImageJ" in text and "Fiji" in text

    # Positioned cleanly below the canvas and accounted for in window height / bounds.
    assert win.about_notice.y() >= win.canvas.y() + win.canvas.height()
    assert win.height() >= win.about_notice.y() + win.about_notice.height()
    assert win.bounds()[3] == win.height()

    # Pixels and 7-member overlay on imp are untouched.
    assert np.array_equal(imp.plane(), orig_pixels)
    assert imp.overlay is not None
    assert len(imp.overlay) == about_box.LINES == len(orig_overlay)
    for got_roi, expected_roi in zip(imp.overlay, orig_overlay):
        assert (got_roi.x, got_roi.y, got_roi.width, got_roi.height, got_roi.type) == (
            expected_roi.x, expected_roi.y, expected_roi.width, expected_roi.height,
            expected_roi.type,
        )
        assert isinstance(got_roi, roi.Roi)


def test_normal_image_window_does_not_show_about_notice_footer(app):
    """Ordinary ImageWindows must not attach the About ImageJ notice footer."""
    pixels = np.zeros((64, 64), dtype=np.uint8)
    imp = ImagePlus("blobs.tif", pixels)
    win = ImageWindow(app, imp)

    assert win.about_notice is None
    assert win.findChild(QLabel, "aboutNoticeFooter") is None
    for child in win.findChildren(QLabel):
        assert "The Qt Company" not in child.text()
        assert "LGPLv3" not in child.text()


@pytest.mark.parametrize("relpath", [
    "LICENSE",
    "licenses/NOTICE.md",
    "licenses/LGPL-3.0.txt",
    "licenses/GPL-3.0.txt",
])
def test_license_and_notice_files_exist_and_are_non_empty(relpath):
    """Required MIT, LGPLv3, GPLv3, and NOTICE files ship in the repository."""
    path = ROOT / relpath
    assert path.is_file(), f"missing {relpath}"
    assert path.stat().st_size > 0, f"empty {relpath}"


def test_readme_and_contributing_include_non_affiliation_and_cleanroom_policy():
    """README.md and CONTRIBUTING.md state non-affiliation, two layers, and cleanroom rules."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")

    for name, doc in (("README.md", readme), ("CONTRIBUTING.md", contributing)):
        lower = doc.lower()
        assert "not affiliated" in lower, f"{name} missing non-affiliation notice"
        assert "imagej" in lower and "fiji" in lower, f"{name} missing ImageJ/Fiji reference"
        assert "cleanroom" in lower, f"{name} missing cleanroom policy"
        assert "gpl" in lower, f"{name} missing GPL policy note"

    # README covers two-layer positioning, quickstart, and CONTRIBUTING link.
    assert "Layer A" in readme and "Layer B" in readme
    assert "pyfiji.api" in readme and "to_numpy" in readme and "from_numpy" in readme
    assert "pyfiji[codecs,formats]" in readme
    assert "entry_points" in readme
    assert "CONTRIBUTING.md" in readme

    # CONTRIBUTING covers setup, provenance, two-tier gates, and Layer-B contributions.
    assert "test_provenance.py" in contributing
    assert "fast-gate" in contributing
    assert "batch-gate" in contributing
    assert "NOT A TRANSCRIPTION" in contributing
