"""`Analyze ▸ Tools ▸ Scale Bar...`: six rectangles laid out from two surprising numbers (#378).

Five tiers, failing differently on purpose.

- **Against the committed reference** — 4,985 cells over 294 cases, measured by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences. One test per case, so a
  failure names the drive rather than the table.
- **Against the shipped glyph table** — `src/pyfiji/ij1/glyph_ink.txt` is a run-time asset,
  so its shape, its domain and its agreement with `font_advances.txt` are asserted here
  rather than only where it was written.
- **Against nothing at all** — the two defects, each stated as the thing that is *lost*
  rather than as the value that comes back, because a value assertion is what a later
  tidy-up satisfies by accident.
- **Against ij1's source** — the shape of the class: the misspelled family at both its
  sites, the constant inside `updateFrom`, and the default that makes the row reachable.
- **Against the menu** — the row is registered, at the props entry the survey names, and the
  class it registers is this module's.

`tools/scale_bar_survey.py --compare` asks the same question against a live jar and is the
instrument; this file is the ratchet, and it runs on a box with no Fiji because the reference
is committed.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import scale_bar_survey as ss

from pyfiji.ij1 import (
    calibration,
    executer,
    fonts,
    image_plus,
    image_processor,
    roi_decoder,
    scale_bar,
    text_roi,
)
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed

REFERENCE = ss.read_tsv(ss.REFERENCE)
ENV = ss.read_env()
TREE = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" /
        "ImageJ-1.54p" / "ij")
JAVA = TREE / "plugin" / "ScaleBar.java"

#: The reference's rows, gathered into the drives that produced them. A case is what the
#: survey rebuilds; testing per case rather than per row keeps 4,985 assertions to 294 drives.
CASES: dict[tuple, list] = {}
for _row in REFERENCE:
    CASES.setdefault((_row["group"], _row["specimen"], _row["case"]), []).append(_row)
CASE_KEYS = list(CASES)


def java_lines():
    with open(JAVA, encoding="utf-8", newline="") as _fh:
        return _fh.read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


@pytest.fixture(autouse=True)
def _clean():
    """The JVM-lifetime static this row keeps its choices in.

    `sConfig` is written in place by `persistConfiguration`, so a test that did not clear it
    would measure the test before it — which is `hyper_stack_reducer.reset_statics`' reason
    and the same reason the oracle restores it field by field.
    """
    scale_bar.reset_statics()
    text_roi.set_antialiased_text(True)
    yield
    scale_bar.reset_statics()
    text_roi.set_antialiased_text(True)


# --------------------------------------------------------------------------- 1. reference
@pytest.mark.parametrize("key", CASE_KEYS, ids=[f"{g}-{s}-{c}" for g, s, c in CASE_KEYS])
def test_every_measured_cell_of_a_case(key):
    """One drive of PyFiji against every cell ij1 produced for it.

    The survey's `_drive_case` is the single place a case is rebuilt, so this test and
    `--compare` cannot drift into two spellings of the drive — which is #141, #168 and #198's
    shape, each found after a predicate had already been copied.
    """
    group, specimen, case = key
    ours = ss._drive_case(group, None if specimen == "-" else specimen, case)
    for cell in CASES[key]:
        want = ss.unescape(cell["value"])
        got = ours.get(cell["field"], ss.MISSING)
        assert str(got) == want, f"{group}/{specimen}/{case} {cell['field']}"


def test_the_reference_was_measured_on_a_clean_jvm():
    """#89's witness, plus this row's own. Nothing in `ScaleBar` reads a preference — its
    configuration is a JVM static, not a `Prefs` key — so the first assertion cannot fire
    here and is made anyway, because *"this class does not read preferences"* is a reading
    and `prefs.loaded` is a measurement. The second is the hazard this row does have."""
    assert ENV["prefs.loaded"] == "false"
    assert ENV["ij.instance"] == "false"
    assert ENV["rows.threw"] == "0"
    assert ENV["sConfig.restored"] == "true"


def test_the_reference_covers_every_specimen_and_case():
    """A reference that silently lost a case would pass every test above it."""
    assert int(ENV["rows"]) == len(REFERENCE)
    assert int(ENV["specimens"]) == len(ss.SPECIMEN_ORDER)
    assert int(ENV["geomCases"]) == len(ss.GEOM_CASES)
    for group in ("statics", "config", "persist", "digits", "typo", "bytype", "barwidth",
                  "geometry", "overlay"):
        assert any(r["group"] == group for r in REFERENCE), group
    for name in ss.SPECIMEN_ORDER:
        assert any(r["specimen"] == name for r in REFERENCE), name


# ------------------------------------------------------------------ 2. the glyph table
def test_the_ink_table_carries_exactly_the_sizes_the_advance_table_does():
    """The two tables' domains are the same set **on purpose** — `fonts.glyph_ink`'s note.

    A size in one and not the other is a silent hole: `get_string_width` needs both terms,
    so a caller holding half an answer would get a `NotTranscribed` naming whichever table
    was asked second rather than the size that is missing.
    """
    advance_sizes = {size for (_family, _style, size) in fonts._load_advances()}
    ink_sizes = {size for (_style, size, _aa) in fonts._load_ink()}
    assert ink_sizes == advance_sizes


def test_the_ink_table_is_keyed_by_antialiasing_and_the_two_halves_differ():
    """Antialiasing is a key of this table and of no other font table here, and the reason
    it has to be is that the numbers move. At and above 14 they move for **every** code
    point; below, the row is still stored separately because `setAntialiasedText` can turn
    antialiasing on at any size."""
    for size in (14, 18, 24):
        aa = fonts.glyph_ink(size, "BOLD", True)
        no_aa = fonts.glyph_ink(size, "BOLD", False)
        assert aa is not None and no_aa is not None
        differing = sum(1 for a, b in zip(aa[1], no_aa[1], strict=False) if a != b)
        assert differing == 224, f"size {size} moved {differing} of 224"


def test_an_unmeasured_size_is_none_rather_than_the_nearest_one():
    """`advances`' rule, applied to the second table: a caller that treated a missing row as
    the nearest size would be inventing a number Fiji can disagree with."""
    assert fonts.glyph_ink(13, "PLAIN", True) is not None
    assert fonts.glyph_ink(21, "PLAIN", True) is None
    assert fonts.string_pixel_bounds("abc", 21, "PLAIN", True) is None


def test_no_glyph_on_this_face_is_ink_less_not_even_the_space():
    """The `None` entry is the empty-box encoding and **nothing in this table uses it**.

    Asserted rather than assumed because the first draft of `fonts.glyph_ink` claimed the
    opposite in as many words — that a space rasterizes to nothing and so drops out of the
    union. `GlyphVector.getPixelBounds(" ")` is `(-1, 2)` at BOLD 14 antialiased and
    `(0, 1)` without it, so a **trailing** space is a pixel of ink rather than none, and
    `getHLabel`'s unconditional space is therefore load-bearing on an image with no unit
    string. Both halves are checked: the count over the whole table, and the one string
    whose answer the wrong claim would have changed.
    """
    # The row is `(first, horizontal boxes, vertical boxes)` since
    # [#570](https://github.com/aseeber/PyFiji/issues/570), and **both halves carry the same
    # `None`s**: the oracle gates on `r.width == 0` and writes `-` into either column
    # together, so a face with an ink-less glyph would show it in both. Counted over both
    # rather than over the one this test used to read, because the encoding is the claim.
    empties = sum(1 for _key, (_first, boxes, vboxes) in fonts._load_ink().items()
                  for box in list(boxes) + list(vboxes) if box is None)
    assert empties == 0
    first, boxes = fonts.glyph_ink(14, "BOLD", True)
    assert boxes[ord(" ") - first] == (-1, 2)
    assert fonts.glyph_ink(14, "BOLD", False)[1][ord(" ") - first] == (0, 1)
    assert fonts.string_pixel_bounds("12", 14, "BOLD", True) == (0, 17)
    assert fonts.string_pixel_bounds("12 ", 14, "BOLD", True) == (0, 18)


def test_the_width_is_the_larger_of_the_two_rulers_and_the_ink_one_sometimes_wins():
    """`getStringWidth`'s `max`, and the measurement that says it is not decoration.

    If the ink term never won, the advance sum alone would be a faithful transcription and
    `glyph_ink.txt` would not need to exist. It wins on **71** of the 144 combinations this
    row can reach, and this test is what derives that 71 — `fonts`' note,
    `image_processor.get_string_width` and `ij1/scale_bar.py` all cite it and none of them
    computes it. An earlier draft of all four said 33, off a scratch probe that had set a
    font without then calling `setAntialiasedText`, so it measured sizes 9 and 12 in the
    non-antialiased half of a table the row never reads there.
    """
    plane = Plane(np.zeros((8, 8), np.uint8), image_plus.GRAY8)
    won = 0
    for size in ss.TYPO_SIZES:
        for style in ss.TYPO_STYLES:
            for label in ss.LABELS:
                aa = image_processor.antialiased_text(plane, size, True)
                advance = fonts.java_string_bounds_width(label, size, style)
                _left, right = image_processor.get_string_bounds(plane, label, size, style, aa)
                if right > advance:
                    won += 1
                assert (image_processor.get_string_width(plane, label, size, style, aa)
                        == int(max(advance, right)))
    assert won == 71


def test_the_same_label_measures_differently_on_different_images():
    """The finding a reading of `getStringWidth` would miss: the flag is read off the image.

    An 8-bit image at 0..255 and an RGB one get antialiasing; 16-bit, 32-bit and an 8-bit
    image whose display range has been adjusted do not — and the width moves with it.
    """
    byte = Plane(np.zeros((8, 8), np.uint8), image_plus.GRAY8)
    adjusted = Plane(np.zeros((8, 8), np.uint8), image_plus.GRAY8, 10.0, 200.0)
    short = Plane(np.zeros((8, 8), np.uint16), image_plus.GRAY16)
    rgb = Plane(np.zeros((8, 8), np.uint32), image_plus.COLOR_RGB)
    label = "50 µm"
    width = lambda p: image_processor.get_string_width(     # noqa: E731
        p, label, 14, "BOLD", image_processor.antialiased_text(p, 14, True))
    assert width(byte) == 41
    assert width(rgb) == 41
    assert width(short) == 40
    assert width(adjusted) == 40, "an adjusted 8-bit image measures as a 16-bit one"


def test_the_misspelled_family_measures_as_the_right_one():
    """The defect that costs nothing, asserted through the method that would have paid.

    `resolve_family` is `java.awt.Font`'s rule and `SanSerif` lands on `Dialog`; the *tables*
    answer for both because they were measured equal, which is `SANS_EQUIVALENT_FAMILIES`.
    """
    assert fonts.resolve_family("SanSerif") == "Dialog"
    assert fonts.resolve_family("SansSerif") == "SansSerif"
    assert fonts.metrics_em("SanSerif") == fonts.metrics_em("SansSerif")
    for size in ss.TYPO_SIZES:
        assert fonts.advances(size, "BOLD", "SanSerif") == fonts.advances(size, "BOLD")
    assert ENV.get("labels") is not None
    differing = [r for r in REFERENCE if r["field"] == "differing" and r["group"] == "typo"]
    assert [r["value"] for r in differing] == ["0"]


def test_serif_is_refused_by_name_rather_than_measured_as_sans():
    """`Serif` (`Times New Roman`) now carries headless-exact advances & `aa=False` ink in
    `glyph_serif.txt` (distinct from SansSerif), while `aa=True` LCD_HRGB `Serif` and
    unmeasured `Monospaced` still refuse cleanly by name."""
    assert fonts.advances(14, "PLAIN", "Serif") is not None
    assert fonts.advances(14, "PLAIN", "Serif") != fonts.advances(14, "PLAIN", "SansSerif")
    assert fonts.advances(14, "PLAIN", "Monospaced") is None
    imp = ss.image("cal8")
    sb = scale_bar.ScaleBar(imp)
    sb.config.serif_font = True
    # 8-bit size 14 requests antialiased=True LCD_HRGB Serif, which requires headful ClearType
    with pytest.raises(NotTranscribed) as excinfo:
        sb.string_width("1 µm")
    assert "Serif" in str(excinfo.value)
    # 16-bit uses antialiased=False, where headless-exact Serif ink is measured and works
    sb16 = scale_bar.ScaleBar(ss.image("cal16"))
    sb16.config.serif_font = True
    assert sb16.string_width("1 µm") > 0


# --------------------------------------------------------------------------- 3. the defects
def test_the_location_is_the_one_field_a_configuration_cannot_carry():
    """`ScaleBarConfiguration.updateFrom:805` writes `locations[LOWER_RIGHT]` where every
    other line reads the model's field.

    Stated as *fifteen kept and one lost* rather than as *location is Lower Right*, because
    the second is also what a method that copied nothing would produce, and because a second
    field going the same way has to fail here.
    """
    model = ss._mutated_model()
    for made, how in ((model.copy(), "copy constructor"),
                      (_updated_from(model), "updateFrom")):
        kept = [n for n in ss.PY_FIELDS
                if getattr(made, n) == ss.MUTATED[n]]
        lost = [n for n in ss.PY_FIELDS if n not in kept]
        assert lost == ["location"], how
        assert len(kept) == 15, how
        assert made.location == scale_bar.LOCATIONS[scale_bar.LOWER_RIGHT]


def _updated_from(model):
    target = scale_bar.ScaleBarConfiguration()
    target.update_from(model)
    return target


def test_the_choice_does_not_survive_the_dialog_and_the_next_invocation_starts_over():
    """The same defect at the two doors a user meets it through: `persistConfiguration`
    writes the static, and the next `ScaleBar`'s field initialiser reads it back."""
    imp = ss.image("cal8")
    first = scale_bar.ScaleBar(imp)
    first.config.location = scale_bar.LOCATIONS[scale_bar.UPPER_LEFT]
    first.config.color = "Red"
    first.config.font_size = 24
    first.persist_configuration()
    assert scale_bar.STATICS["sConfig"].color == "Red", "colour persists"
    assert scale_bar.STATICS["sConfig"].font_size == 24, "font size persists"
    assert scale_bar.STATICS["sConfig"].location == "Lower Right", "location does not"
    second = scale_bar.ScaleBar(imp)
    assert second.config.color == "Red"
    assert second.config.location == "Lower Right"


def test_the_family_both_sites_ask_for_is_the_one_ij1_wrote():
    """The port spells the typo, because a transcription that fixed it would be asserting
    the measurement rather than recording it."""
    assert scale_bar.SANS_FACE == "SanSerif"
    imp = ss.image("cal8")
    sb = scale_bar.ScaleBar(imp)
    assert sb.font_of() == ("SanSerif", "BOLD", 14)


def test_the_default_click_adds_rois_and_touches_no_pixel():
    """`useOverlay` is true by default (`:823`), which is what makes this row reachable
    without a glyph rasterizer — and what a click actually produces is two ROIs."""
    imp = ss.image("cal8")
    before = np.array(imp.plane(), copy=True)
    sb = scale_bar.ScaleBar(imp)
    sb.compute_default_bar_width(False)
    bar = sb.create_scale_bar_overlay()
    assert [r.text is None for r in bar] == [True, False]
    assert all(r.name == scale_bar.SCALE_BAR for r in bar)
    assert bar[1].subtype == roi_decoder.SUBTYPE_TEXT
    assert bar[1].text == "20 µm"
    assert np.array_equal(imp.plane(), before)


def test_draw_overlay_on_processor_8bit_greyscale_and_invlut():
    """8-bit `draw_overlay_on_processor` returns a new `Plane`, uses greyscale Java2D
    antialiasing, writes back through `update_scalebar`, and respects inverted grey LUTs."""
    imp = ss.image("cal8")
    before = np.array(imp.plane(), copy=True)
    sb = scale_bar.ScaleBar(imp)
    sb.config.use_overlay = False
    sb.config.color = "White"
    sb.config.bcolor = "Black"
    sb.compute_default_bar_width(False)
    bar = sb.create_scale_bar_overlay()

    # Frozen Plane contract: draw_overlay_on_processor returns updated Plane without
    # mutating the caller's Plane array.
    proc = imp.processor()
    burned = sb.draw_overlay_on_processor(bar, proc)
    assert np.array_equal(proc.pixels, before)
    assert not np.array_equal(burned.pixels, before)

    sb.update_scalebar(True)
    got = imp.plane()
    assert np.array_equal(got, burned.pixels)
    # Background rect is 0, bar rect is 255, and antialiased glyph pixels take intermediate greys.
    _bg, bar_roi, text_roi_el = bar
    assert np.all(got[bar_roi.y:bar_roi.y + bar_roi.height,
                      bar_roi.x:bar_roi.x + bar_roi.width] == 255)
    t_patch = got[text_roi_el.y:text_roi_el.y + text_roi_el.height,
                  text_roi_el.x:text_roi_el.x + text_roi_el.width]
    assert np.any((t_patch > 0) & (t_patch < 255))
    assert got[0, 0] == before[0, 0]

    # Inverted grey LUT maps white -> index 0 and black -> index 255.
    inv_pal = tuple((255 - i, 255 - i, 255 - i) for i in range(256))
    inv_plane = Plane(np.full((60, 120), 128, dtype=np.uint8),
                      image_plus.GRAY8, palette=inv_pal)
    inv_ov = [
        Roi(x=10, y=10, width=60, height=30, fill_color=(0, 0, 0), name=scale_bar.SCALE_BAR),
        Roi(x=15, y=14, width=50, height=4, fill_color=(255, 255, 255), name=scale_bar.SCALE_BAR),
        scale_bar._text_roi(20, 19, "50um", "SanSerif", "BOLD", 14, stroke=(255, 255, 255)),
    ]
    inv_out = sb.draw_overlay_on_processor(inv_ov, inv_plane).pixels
    assert inv_out[0, 0] == 128
    assert inv_out[11, 11] == 255
    assert inv_out[15, 20] == 0


def test_draw_overlay_on_processor_16bit_and_32bit_range_remap_and_black_bump():
    """16-bit and 32-bit render into an all-zero 8-bit buffer with black bumped to (1,1,1),
    then remap `p > 0` through `processor.range()` with `(int)Math.round` (and `(float)` on 32-bit)."""
    # 16-bit range 1000..5000: Black (0 -> 1) => round(1 * 4000 / 255 + 1000) = 1016; White (255) => 5000.
    arr16 = np.full((1, 1, 1, 50, 80), 2000, dtype=np.uint16)
    imp16 = image_plus.ImagePlus("p16", arr16, image_type=image_plus.GRAY16)
    imp16.set_display_range(1000.0, 5000.0)
    ov = [
        Roi(x=10, y=10, width=60, height=30, fill_color=(0, 0, 0), name=scale_bar.SCALE_BAR),
        Roi(x=15, y=14, width=50, height=4, fill_color=(255, 255, 255), name=scale_bar.SCALE_BAR),
        scale_bar._text_roi(20, 19, "50um", "SanSerif", "BOLD", 14, stroke=(255, 255, 255)),
    ]
    out16 = scale_bar.ScaleBar(imp16).draw_overlay_on_processor(ov, imp16.processor()).pixels
    assert out16.dtype == np.uint16
    assert out16[0, 0] == 2000
    assert out16[11, 11] == 1016
    assert out16[15, 20] == 5000
    t16 = out16[19:39, 20:65]
    assert np.any((t16 > 1016) & (t16 < 5000))

    # 32-bit range 0.0..1.5: Black (1) => round(1*1.5/255)=0 => 0.0; White (255) => round(1.5)=2 => 2.0.
    arr32 = np.full((1, 1, 1, 50, 80), 0.25, dtype=np.float32)
    imp32 = image_plus.ImagePlus("p32", arr32, image_type=image_plus.GRAY32)
    imp32.set_display_range(0.0, 1.5)
    out32 = scale_bar.ScaleBar(imp32).draw_overlay_on_processor(ov, imp32.processor()).pixels
    assert out32.dtype == np.float32
    assert out32[0, 0] == np.float32(0.25)
    assert out32[11, 11] == np.float32(0.0)
    assert out32[15, 20] == np.float32(2.0)
    assert set(np.unique(out32[19:39, 20:65]).tolist()).issubset({0.0, 1.0, 2.0})


def test_draw_overlay_on_processor_dispatches_16_and_32_bit_to_helper(monkeypatch):
    """`ScaleBar.java:614-655` branches on 24-bit, 8-bit, else 16/32-bit (`_draw_16_32_overlay`)."""
    dispatched = []
    real_helper = scale_bar._draw_16_32_overlay

    def spy_helper(overlay, processor):
        dispatched.append((processor.image_type, len(overlay)))
        return real_helper(overlay, processor)

    monkeypatch.setattr(scale_bar, "_draw_16_32_overlay", spy_helper)
    ov = [Roi(x=2, y=2, width=10, height=3, fill_color=(255, 255, 255), name=scale_bar.SCALE_BAR)]

    for image_type, dtype in ((image_plus.GRAY16, np.uint16), (image_plus.GRAY32, np.float32)):
        arr = np.zeros((1, 1, 1, 16, 24), dtype=dtype)
        imp = image_plus.ImagePlus("p", arr, image_type=image_type)
        out = scale_bar.ScaleBar(imp).draw_overlay_on_processor(ov, imp.processor())
        assert out.image_type == image_type
        assert out.pixels.dtype == dtype

    assert dispatched == [(image_plus.GRAY16, 1), (image_plus.GRAY32, 1)]


def test_draw_overlay_on_processor_rgb_lcd_text_and_background():
    """24-bit RGB uses LCD subpixel text blending (`text_blend.txt`) and opaque `0xFF000000` alpha."""
    arr = np.full((1, 1, 1, 60, 100), 0xFF204060, dtype=np.uint32)
    imp = image_plus.ImagePlus("rgb", arr, image_type=image_plus.COLOR_RGB)
    ov = [
        Roi(x=10, y=10, width=80, height=40, fill_color=(0, 0, 0), name=scale_bar.SCALE_BAR),
        Roi(x=20, y=14, width=60, height=4, fill_color=(255, 255, 255), name=scale_bar.SCALE_BAR),
        scale_bar._text_roi(25, 20, "50um", "SanSerif", "BOLD", 14, stroke=(255, 255, 255)),
    ]
    out = scale_bar.ScaleBar(imp).draw_overlay_on_processor(ov, imp.processor()).pixels
    assert out.dtype == np.uint32
    assert out[0, 0] == 0xFF204060
    assert out[11, 11] == 0xFF000000
    assert out[15, 25] == 0xFFFFFFFF
    patch = out[20:42, 25:80]
    r = (patch >> 16) & 0xFF
    g = (patch >> 8) & 0xFF
    b = patch & 0xFF
    # LCD subpixel rendering produces pixels with non-equal R/G/B channels on glyph edges.
    assert np.any((r != g) | (g != b))
    assert np.all((patch >> 24) == 0xFF)


def test_update_scalebar_stack_preview_and_label_all_writeback():
    """`preview_only=True` updates only the active slice without collapsing the stack;
    `preview_only=False` (`label_all=True`) burns into every slice."""
    arr = np.zeros((1, 3, 1, 120, 160), dtype=np.uint8)
    imp = image_plus.ImagePlus("stk", arr, image_type=image_plus.GRAY8)
    imp.calibration = calibration.Calibration(pixel_width=1.0, pixel_height=1.0, unit="um")
    imp.set_position(1, 2, 1)

    sb = scale_bar.ScaleBar(imp)
    sb.config.use_overlay = False
    sb.config.h_bar_width = 50.0
    sb.update_scalebar(preview_only=True)

    assert imp.n_slices == 3
    assert np.all(imp.plane(1, 1, 1) == 0)
    assert np.any(imp.plane(1, 2, 1) == 255)
    assert np.all(imp.plane(1, 3, 1) == 0)

    sb.config.label_all = True
    sb.update_scalebar(preview_only=False)
    for z in range(1, 4):
        assert np.any(imp.plane(1, z, 1) == 255)


def test_preview_toggle_burned_to_overlay_restores_snapshot():
    """Dialog preview workflow: macro/unchecked `use_overlay=False` burns pixels, then toggling
    `use_overlay=True` calls `remove_scalebar()` to restore `snapshot_pixels` and adds overlay ROIs."""
    imp = ss.image("cal8")
    original = np.array(imp.plane(), copy=True)
    sb = scale_bar.ScaleBar(imp)
    _, sb.snapshot_pixels = image_processor.snapshot(imp.processor())
    sb.compute_default_bar_width(False)

    sb.config.use_overlay = False
    sb.update_scalebar(True)
    assert not np.array_equal(imp.plane(), original)
    assert imp.overlay in (None, [])

    sb.config.use_overlay = True
    sb.update_scalebar(True)
    assert np.array_equal(imp.plane(), original)
    assert imp.overlay is not None and len(imp.overlay) == 2


def test_draw_overlay_on_processor_partial_refusals():
    """Unsupported font sizes, vertical rotated labels, and non-greyscale 8-bit LUTs
    raise `NotTranscribed`, while measured sizes (incl. 24), general RGB inks, custom
    greyscale 8-bit LUTs, and vertical bars with `hide_text=True` succeed."""
    # Font size outside measured greyscale atlas (e.g. 13).
    imp = ss.image("cal8")
    sb = scale_bar.ScaleBar(imp)
    sb.config.use_overlay = False
    sb.config.font_size = 13
    sb.compute_default_bar_width(False)
    with pytest.raises(NotTranscribed):
        sb.update_scalebar(True)

    # Size 24 is now measured in glyph_pixels_grey.txt and burns cleanly on 8-bit.
    sb24 = scale_bar.ScaleBar(ss.image("cal8"))
    sb24.config.use_overlay = False
    sb24.config.font_size = 24
    sb24.compute_default_bar_width(False)
    sb24.update_scalebar(True)
    assert np.any(sb24.imp.plane() == 255)

    # Vertical rotated label (`angle == 90.0`) now burns cleanly on 8-bit via
    # headless-exact `glyph_rotated_grey.txt`.
    sb_vert = scale_bar.ScaleBar(ss.image("cal8"))
    sb_vert.config.use_overlay = False
    sb_vert.config.show_horizontal = False
    sb_vert.config.show_vertical = True
    sb_vert.compute_default_bar_width(False)
    sb_vert.update_scalebar(True)
    with_text_px = sb_vert.imp.plane().copy()
    assert np.any(with_text_px == 255)

    # Vertical bar without text burns strictly fewer bright pixels than with text.
    sb_vert_notext = scale_bar.ScaleBar(ss.image("cal8"))
    sb_vert_notext.config.use_overlay = False
    sb_vert_notext.config.show_horizontal = False
    sb_vert_notext.config.show_vertical = True
    sb_vert_notext.config.hide_text = True
    sb_vert_notext.compute_default_bar_width(False)
    sb_vert_notext.update_scalebar(True)
    assert int(np.sum(with_text_px == 255)) > int(np.sum(sb_vert_notext.imp.plane() == 255))

    # Non-cardinal rotated TextRoi (e.g. 45 deg) and opaque RGB rotated TextRoi (#612)
    # still raise `NotTranscribed`.
    sb_rgb_vert = scale_bar.ScaleBar(
        image_plus.ImagePlus(
            "rgb_v", np.zeros((1, 1, 1, 120, 120), dtype=np.uint32),
            image_type=image_plus.COLOR_RGB,
        )
    )
    sb_rgb_vert.imp.calibration = calibration.Calibration(1.0, 1.0, unit="um")
    sb_rgb_vert.config.use_overlay = False
    sb_rgb_vert.config.show_horizontal = False
    sb_rgb_vert.config.show_vertical = True
    sb_rgb_vert.compute_default_bar_width(False)
    with pytest.raises(NotTranscribed, match="rotated"):
        sb_rgb_vert.update_scalebar(True)

    # General 24-bit RGB text inks (corner AND intermediate like Gray=(128,128,128)) now burn
    # via OpenJDK 8u322 DrawGlyphListLCD gamma=1.4 MUL8 (`fonts.text_blend_channel`).
    rgb_imp = image_plus.ImagePlus(
        "rgb", np.zeros((1, 1, 1, 80, 120), dtype=np.uint32), image_type=image_plus.COLOR_RGB)
    rgb_imp.calibration = calibration.Calibration(1.0, 1.0, unit="um")
    for color_name in ("Red", "Gray"):
        sb_rgb = scale_bar.ScaleBar(rgb_imp.duplicate())
        sb_rgb.config.use_overlay = False
        sb_rgb.config.color = color_name
        sb_rgb.compute_default_bar_width(False)
        sb_rgb.update_scalebar(True)
        assert np.any(sb_rgb.imp.plane() != 0), f"{color_name} burns on RGB"

    # Non-greyscale RGB text ink on default and inverted greyscale 8-bit LUTs now burns
    # bit-exactly via BT.601 luminance + initInverseGrayLut; non-greyscale color LUTs
    # (e.g. Fire) still refuse cleanly (`ByteIndexed` dithering).
    sb_col8 = scale_bar.ScaleBar(ss.image("cal8"))
    sb_col8.config.use_overlay = False
    sb_col8.config.color = "Red"
    sb_col8.compute_default_bar_width(False)
    sb_col8.update_scalebar(True)
    assert np.any(sb_col8.imp.plane() == 77)  # BT.601 lum(255, 0, 0) == 77

    inv_pal = tuple((255 - i, 255 - i, 255 - i) for i in range(256))
    inv_plane = Plane(np.zeros((80, 120), dtype=np.uint8),
                      image_plus.GRAY8, palette=inv_pal)
    inv_out = sb_col8.draw_overlay_on_processor(
        [Roi(x=10, y=10, width=20, height=4, fill_color=(255, 0, 0),
             name=scale_bar.SCALE_BAR)],
        inv_plane)
    assert int(inv_out.pixels[10, 10]) == 255 - 77

    fire_pal = tuple((min(255, i * 2), max(0, min(255, (i - 80) * 2)),
                      max(0, min(255, (i - 160) * 3))) for i in range(256))
    fire_plane = Plane(np.zeros((80, 120), dtype=np.uint8),
                       image_plus.COLOR_256, palette=fire_pal)
    with pytest.raises(NotTranscribed, match="ByteIndexed"):
        sb_col8.draw_overlay_on_processor(
            [Roi(x=10, y=10, width=20, height=4, fill_color=(255, 0, 0),
                 name=scale_bar.SCALE_BAR)],
            fire_plane)


def test_a_bar_at_a_selection_with_no_selection_draws_nothing_rather_than_erroring():
    """`MissingRoiException` is ij1's own control flow (`:583-585`), so this is the row
    working and not the row refusing."""
    imp = ss.image("cal8")
    sb = scale_bar.ScaleBar(imp)
    sb.compute_default_bar_width(False)
    sb.config.location = scale_bar.LOCATIONS[scale_bar.AT_SELECTION]
    sb.user_roi_exists = False
    sb.update_scalebar(True)
    assert imp.overlay in (None, [])


def test_the_centring_divisions_truncate_toward_zero():
    """Java's `/`, which Python's `//` is not — and the numerator goes negative whenever the
    label is wider than the bar it labels, which is `_jdiv`'s whole account."""
    assert scale_bar._jdiv(-3, 2) == -1
    assert scale_bar._jdiv(3, 2) == 1
    assert scale_bar._jdiv(-4, 2) == -2
    assert (-3) // 2 == -2, "Python floors, which is the operator this row cannot use"


def test_the_two_irregular_inputs_to_round_are_the_ones_java_does_not_raise_on():
    """`Utils.round` is `pow(10, floor(log10(x)+1e-8))`, which Java answers for 0 and for a
    negative and Python raises on. Both are reachable — a zero-size image and a negative
    calibration."""
    assert scale_bar.round_bar(0.0) == 0.0
    assert scale_bar.round_bar(-1.0) != scale_bar.round_bar(-1.0)      # NaN
    assert scale_bar.round_bar(80.0) == 50.0


def test_get_text_is_not_the_string_that_was_stored():
    """`TextRoi.getText` rejoins the split array with a newline after every line, the last
    included — and the tokenizer dropped the empties on the way in."""
    assert text_roi.get_text("20 pixels") == "20 pixels\n"
    assert text_roi.get_text("a\n\nb") == "a\nb\n"


def test_the_plural_units_are_two_methods_because_y_has_a_field_of_its_own():
    """`getXUnits` and `getYUnits` agree until an image has a Y unit, and a scale bar on such
    an image carries two different units."""
    cal = calibration.Calibration()
    cal.set_unit("micron")
    assert cal.get_x_units() == "microns"
    assert cal.get_y_units() == "microns"
    cal.set_y_unit("mm")
    assert cal.get_x_units() == "microns"
    assert cal.get_y_units() == "mm"
    assert calibration.plural_form("inch") == "inches"
    assert calibration.plural_form("mm") == "mm"


# --------------------------------------------------------------------------- 4. the source
def test_the_misspelled_family_is_at_both_sites_in_the_pinned_tree():
    """If ij1 ever fixes the typo this fails, and the module docstring's whole first section
    stops being about the shipped source."""
    assert 'String face = config.serifFont?"Serif":"SanSerif";' == java_line(296)
    assert 'String font = config.serifFont?"Serif":"SanSerif";' == java_line(424)
    assert sum(1 for line in java_lines() if '"SanSerif"' in line) == 2


def test_update_from_writes_a_constant_where_its_neighbours_read_the_model():
    """The statement the second defect is."""
    assert java_line(805) == "this.location = locations[LOWER_RIGHT];"
    # The same statement at `:779` is the no-argument constructor's and is **correct** there,
    # which is why the defect is one line and not two — and why the test names both.
    assert java_line(779) == "this.location = locations[LOWER_RIGHT];"
    # `:798-813` is the whole assignment block — sixteen `this.<field> = …` statements for
    # the sixteen fields, of which fifteen read the model.
    body = [java_line(n) for n in range(798, 814)]
    assert len([line for line in body if line.startswith("this.")]) == 16
    from_model = [line for line in body if "model." in line]
    assert len(from_model) == 15, "fifteen lines read the model and one does not"
    assert [line for line in body if "model." not in line] == [
        "this.location = locations[LOWER_RIGHT];"]


def test_the_default_that_makes_the_row_reachable_is_in_the_source():
    """`useOverlay = true` at `:787`, and the macro arm that turns it off at `:232`."""
    assert java_line(785) == "this.useOverlay = true;"
    assert java_line(233) == "config.useOverlay = false;"


def test_get_string_width_takes_the_max_of_two_rulers_in_the_pinned_tree():
    """The statement `glyph_ink.txt` exists for, in `ImageProcessor` rather than here."""
    with open(TREE / "process" / "ImageProcessor.java",
              encoding="utf-8", newline="") as _fh:
        ip = _fh.read().splitlines()
    assert "Rectangle2D rect = getStringBounds(s);" == ip[1607].strip()
    assert ip[1608].strip().startswith("return (int)Math.max(")
    assert "rect.getX()+rect.getWidth()" in ip[1608]
    assert "gv.getPixelBounds" in ip[1617]


# --------------------------------------------------------------------------- 5. the menu
def test_the_row_is_registered_at_the_props_entry_the_survey_names():
    assert scale_bar.MENU_ROWS == {"Scale Bar...": ""}
    assert scale_bar.MENU_COMMAND is scale_bar.ScaleBar
    with open(pathlib.Path(executer.__file__).with_name("IJ_Props.txt"),
              encoding="utf-8", newline="") as _fh:
        props = _fh.read()
    assert 'tools06="Scale Bar...",ij.plugin.ScaleBar' in props


def test_a_click_reaches_this_module_and_is_not_a_refusal():
    factory = executer.COMMANDS.get("Scale Bar...")
    assert factory is not None
    assert factory[0] is scale_bar.ScaleBar
    assert executer.is_built(factory[0], "Scale Bar...")


def test_the_dialog_is_the_one_ij1_builds_and_it_lays_out():
    """Seven fields, six boxes in a 3x2 grid and — only when a bar is already there — a third
    button. `arrange_grid` refuses a dialog whose spanning cell overflows its columns, so
    *that it lays out at all* is the assertion."""
    imp = ss.image("cal8")
    sb = scale_bar.ScaleBar(imp)
    sb.compute_default_bar_width(False)
    d = sb.bar_dialog("µm", "µm", False)
    assert len(d.checkbox) == 6
    assert [c.text for c in d.checkbox] == list(scale_bar.CHECKBOX_LABELS)
    assert d.no_label is None
    panel = [c for c in d.cells if c.kind == "Panel" and c.grid is not None]
    assert len(panel) == 1 and panel[0].grid == (3, 2, 6, 0)
    width, height = d.layout(measure=lambda t: fonts.java_string_bounds_width(t, 12))
    assert width > 0 and height > 0

    sb.previous_scale_bar = [Roi(x=0, y=0, width=1, height=1)]
    d2 = sb.bar_dialog("µm", "µm", True)
    assert d2.no_label == "Remove Scale Bar"
    assert d2.ok_label == "OK"
    assert len(d2.checkbox) == 7, "Label all slices, on a stack"
    # `_add_buttons` is `showDialog`'s (`GenericDialog.java:1515-1553`) and not the
    # constructor's, so the row is asked for directly rather than read off `cells`.
    buttons = d2._add_buttons()
    assert [b.text for b in buttons.children] == ["OK", "Remove Scale Bar", "Cancel"]
