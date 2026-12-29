"""v0.7.0 release-hardening regression tests for `Help > About ImageJ...` (`ij1/about_box.py`).

Covers both non-legal functional fixes on `v070/aboutbox`:
1. Bare-install `NoAboutResource` fallback: `about_resource()` still raises `NoAboutResource`
   when no `ij-*.jar` is present, while `about_processor()` and `AboutBox.run()` synthesize
   the IJ1 `FALLBACK_SIZE = (55, 45)` scaled `6x` (`330x270`) RGB processor cleanly.
2. Visible text overlays: `overlay_rois()` populates `SUBTYPE_TEXT`, `text`, `text_font`,
   `justification`, and `TEXT_COLOR` while keeping `type == RECTANGLE`, so `img.ovl` keeps
   `0:x,y,w,h` and `ui/canvas.py` paints visible yellow text inside every About box.
"""
from __future__ import annotations

import io
import zipfile

import numpy as np
import pytest
from PIL import Image as PilImage

from pyfiji.ij1 import (
    about_box,
    image_plus,
    image_window,
    macro,
    prefs as prefs_module,
    roi as roi_module,
    roi_decoder,
    text_roi,
)
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture
def isolated_about_state():
    """Restore global IJ1 prefs, batch mode, center flag, and WindowManager state."""
    was_dir = prefs_module._imagej_dir
    was_batch = macro.batch_mode
    was_temp = WindowManager.temp_current_image
    image_window.take_center_on_screen()
    try:
        yield
    finally:
        macro.batch_mode = was_batch
        prefs_module._imagej_dir = was_dir
        image_window.take_center_on_screen()
        WindowManager.set_temp_current_image(was_temp)


def _qimage_rgb_array(qimg) -> np.ndarray:
    """Decode a Qt QImage into an ``(H, W, 3)`` uint8 RGB array without raw buffer views."""
    from PySide6.QtCore import QBuffer, QIODevice

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    assert qimg.save(buf, "BMP"), "QImage.save(BMP) failed"
    raw_bytes = bytes(buf.data())
    buf.close()
    with PilImage.open(io.BytesIO(raw_bytes)) as pil:
        return np.asarray(pil.convert("RGB"), dtype=np.uint8)


def _yellow_mask(rgb: np.ndarray) -> np.ndarray:
    """True for pixels tinted toward `TEXT_COLOR = (255, 255, 80)` (including AA fringes)."""
    r = rgb[..., 0].astype(np.int16)
    g = rgb[..., 1].astype(np.int16)
    b = rgb[..., 2].astype(np.int16)
    return (r >= 80) & (g >= 80) & (r - b >= 40) & (g - b >= 40)


# ---------------------------------------------------------------------------
# 1. Bare-install NoAboutResource contract & 330x270 fallback
# ---------------------------------------------------------------------------


def test_about_resource_still_raises_no_about_resource_when_jar_absent(tmp_path):
    """`about_resource()` keeps raising `NoAboutResource` whenever no ij jar exists."""
    with pytest.raises(about_box.NoAboutResource):
        about_box.about_resource(str(tmp_path))

    jars = tmp_path / "jars"
    jars.mkdir()
    with pytest.raises(about_box.NoAboutResource):
        about_box.about_resource(str(tmp_path))

    # A jar with `about.jpg` but without `ij/ImageJ.class` must not satisfy `about_resource`.
    decoy = jars / "not-ij.jar"
    with zipfile.ZipFile(decoy, "w") as zf:
        zf.writestr(about_box.ABOUT_RESOURCE, b"\xff\xd8\xff\xd9")
    with pytest.raises(about_box.NoAboutResource):
        about_box.about_resource(str(tmp_path))

    with pytest.raises(about_box.NoAboutResource):
        about_box.about_resource("")
    with pytest.raises(about_box.NoAboutResource):
        about_box.about_resource(None)


def test_about_processor_synthesizes_330x270_fallback_when_jar_absent(tmp_path):
    """`about_processor()` catches `NoAboutResource` and returns 55*6 x 45*6 RGB Plane."""
    plane = about_box.about_processor(str(tmp_path))

    expected_w = about_box.FALLBACK_SIZE[0] * about_box.SCALE
    expected_h = about_box.FALLBACK_SIZE[1] * about_box.SCALE
    assert (expected_w, expected_h) == (330, 270)
    assert plane.image_type == image_plus.COLOR_RGB
    assert plane.pixels.dtype == np.uint32
    assert plane.pixels.shape == (expected_h, expected_w)
    assert (plane.width, plane.height) == (330, 270)
    assert np.all((plane.pixels & np.uint32(0x00FFFFFF)) == 0)


def test_about_box_run_succeeds_cleanly_on_bare_install(tmp_path, isolated_about_state):
    """`AboutBox.run()` succeeds without Fiji jars, producing a 330x270 image + text overlay."""
    prefs_module._imagej_dir = str(tmp_path)
    macro.batch_mode = True

    imp = about_box.AboutBox().run()

    assert imp.title == "About ImageJ"
    assert (imp.width, imp.height) == (330, 270)
    assert imp.image_type == image_plus.COLOR_RGB
    assert WindowManager.current_image is imp
    assert image_window.take_center_on_screen() is True
    assert imp.overlay is not None
    assert len(imp.overlay) == about_box.LINES
    for r in imp.overlay:
        assert r.type == roi_module.RECTANGLE
        assert r.subtype == roi_decoder.SUBTYPE_TEXT
        assert isinstance(r.text, str) and len(r.text) > 0
        assert r.stroke_color == about_box.TEXT_COLOR
        assert r.text_font is not None


def test_about_box_uses_ij_jar_picture_when_present(tmp_path, isolated_about_state):
    """When an ij jar with `ij/ImageJ.class` and `about.jpg` exists, `6x` scaling applies."""
    jars = tmp_path / "jars"
    jars.mkdir()
    jpeg_buf = io.BytesIO()
    PilImage.new("RGB", (100, 71), color=(16, 32, 48)).save(jpeg_buf, format="JPEG")
    with zipfile.ZipFile(jars / "ij-synthetic.jar", "w") as zf:
        zf.writestr(about_box.IJ_MARKER_ENTRY, b"\xca\xfe\xba\xbe")
        zf.writestr(about_box.ABOUT_RESOURCE, jpeg_buf.getvalue())

    raw = about_box.about_resource(str(tmp_path))
    assert raw[:2] == b"\xff\xd8"

    prefs_module._imagej_dir = str(tmp_path)
    macro.batch_mode = True
    imp = about_box.AboutBox().run()

    assert (imp.width, imp.height) == (600, 426)
    assert imp.image_type == image_plus.COLOR_RGB
    assert imp.overlay is not None
    assert len(imp.overlay) == about_box.LINES


# ---------------------------------------------------------------------------
# 2. overlay_rois() SUBTYPE_TEXT contract & owner sign-off boundary
# ---------------------------------------------------------------------------


def test_overlay_rois_builds_subtype_text_with_rectangle_type_and_exact_geometry():
    """`overlay_rois()` sets `SUBTYPE_TEXT`, `text`, `text_font`, `justification`, `TEXT_COLOR`."""
    text = about_box.current_text()
    plan = about_box.overlay_plan(600, 426, max_memory=1)
    boxes = about_box.overlay_boxes(text, plan)

    for rois in (
        about_box.overlay_rois(boxes, text, plan),
        about_box.overlay_rois(boxes),
    ):
        assert len(rois) == about_box.LINES == len(boxes)
        for r, (index, bounds), (_p_idx, _px, _pb, size, just) in zip(
            rois, boxes, plan, strict=True
        ):
            assert isinstance(r, roi_module.Roi)
            assert r.type == roi_module.RECTANGLE
            assert r.subtype == roi_decoder.SUBTYPE_TEXT
            assert r.bounds_rect() == bounds
            assert r.text == text[index] and len(r.text) > 0
            assert r.text_font == (
                text_roi.DEFAULT_FAMILY,
                text_roi.DEFAULT_STYLE,
                size,
            )
            assert r.justification == just
            assert r.stroke_color == about_box.TEXT_COLOR

    # `overlay_string` keeps `0:x,y,w,h` spelling for every member.
    ovl_str = about_box.overlay_string(boxes)
    parts = ovl_str.split(";")
    assert parts[0] == "7"
    assert all(part.startswith("0:") for part in parts[1:])


def test_overlay_rois_handles_six_line_zero_memory_plan():
    """When `max_memory == 0`, line 5 is omitted and line 6 keeps its text and RIGHT alignment."""
    text = about_box.current_text()
    plan = about_box.overlay_plan(600, 426, max_memory=0)
    boxes = about_box.overlay_boxes(text, plan)
    rois = about_box.overlay_rois(boxes, text, plan)

    assert len(rois) == about_box.LINES - 1
    assert rois[-1].text == "ImageJ is in the public domain"
    assert rois[-1].justification == text_roi.RIGHT
    assert rois[-1].text_font == (
        text_roi.DEFAULT_FAMILY,
        text_roi.DEFAULT_STYLE,
        about_box.SMALL_FONT,
    )
    assert rois[-1].subtype == roi_decoder.SUBTYPE_TEXT
    assert rois[-1].type == roi_module.RECTANGLE


def test_about_box_branding_and_public_domain_strings_unchanged():
    """ADR 0005 Fijera addendum: `Fijera` branding is shown and `text[6]` literal is preserved."""
    text = about_box.current_text()
    assert text[0].startswith("Fijera ")
    assert text[6] == "ImageJ is in the public domain"


# ---------------------------------------------------------------------------
# 3. Hidden Canvas rendering produces visible yellow text pixels
# ---------------------------------------------------------------------------


@pytest.mark.qt
def test_about_canvas_renders_visible_yellow_text_inside_all_seven_boxes(
    app, isolated_about_state
):
    """Rendering the 600x426 About overlay on a hidden Canvas paints yellow text glyphs."""
    pytest.importorskip("PySide6")
    from pyfiji.ui import command_thread
    from pyfiji.ui.image_window import ImageWindow

    command_thread._marshal = None
    try:
        pixels = np.full((426, 600), np.uint32(0xFF000000), dtype=np.uint32)
        imp = ImagePlus("About ImageJ", pixels, image_plus.COLOR_RGB)
        text = about_box.current_text()
        plan = about_box.overlay_plan(600, 426, max_memory=1)
        boxes = about_box.overlay_boxes(text, plan)
        imp.set_overlay(about_box.overlay_rois(boxes, text, plan))

        image_window.center_next_image()
        win = ImageWindow(app, imp)
        win.canvas.fit(600, 426)

        qimg = win.canvas.render_to_image(dpr=1.0)
        assert (qimg.width(), qimg.height()) == (600, 426)
        rgb = _qimage_rgb_array(qimg)
        yellow = _yellow_mask(rgb)

        for index, (x, y, w, h) in boxes:
            x0, y0 = max(0, x), max(0, y)
            x1, y1 = min(600, x + w), min(426, y + h)
            box_yellow = int(yellow[y0:y1, x0:x1].sum())
            assert box_yellow > 0, f"no yellow text pixels rendered in box {index}: {(x, y, w, h)}"

            # Interior pixels (inset by 2 px from all four box edges) prove glyphs were
            # painted rather than an empty 1 px rectangle outline.
            ix0, iy0 = min(x1, x0 + 2), min(y1, y0 + 2)
            ix1, iy1 = max(ix0, x1 - 2), max(iy0, y1 - 2)
            interior_yellow = int(yellow[iy0:iy1, ix0:ix1].sum())
            assert interior_yellow > 0, (
                f"box {index} painted no interior yellow text pixels (empty rectangle?): "
                f"{(x, y, w, h)}"
            )
    finally:
        image_window.take_center_on_screen()
        command_thread._marshal = None


@pytest.mark.qt
def test_about_bare_install_fallback_renders_visible_yellow_text_on_canvas(
    app, tmp_path, isolated_about_state
):
    """End-to-end bare-install `AboutBox.run()` renders yellow text on a 330x270 Canvas."""
    pytest.importorskip("PySide6")
    from pyfiji.ui import command_thread
    from pyfiji.ui.image_window import ImageWindow

    command_thread._marshal = None
    try:
        prefs_module._imagej_dir = str(tmp_path)
        macro.batch_mode = True
        imp = about_box.AboutBox().run()
        assert (imp.width, imp.height) == (330, 270)

        win = ImageWindow(app, imp)
        win.canvas.fit(imp.width, imp.height)

        qimg = win.canvas.render_to_image(dpr=1.0)
        assert (qimg.width(), qimg.height()) == (330, 270)
        rgb = _qimage_rgb_array(qimg)
        yellow = _yellow_mask(rgb)

        # Visible yellow text pixels across the fallback canvas and specifically inside
        # line 6 (`"ImageJ is in the public domain"`), whose box lies fully inside 330x270.
        assert int(yellow.sum()) > 0
        last_roi = imp.overlay[-1]
        lx, ly, lw, lh = last_roi.bounds_rect()
        ix0, iy0 = max(0, lx + 2), max(0, ly + 2)
        ix1, iy1 = min(330, lx + lw - 2), min(270, ly + lh - 2)
        assert int(yellow[iy0:iy1, ix0:ix1].sum()) > 0
    finally:
        image_window.take_center_on_screen()
        command_thread._marshal = None
