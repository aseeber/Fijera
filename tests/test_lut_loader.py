"""One class, fourteen rows, and thirteen committed palette digests — #372.

`ij.plugin.LutLoader` backs thirteen `Image ▸ Lookup Tables` rows and
`File ▸ Import ▸ LUT... `, and nothing else. `docs/wayfinder/command-effects.tsv:248-261`
recorded each of the thirteen `OK` on both of ADR 0014's specimens with a **sha256 over
the whole 768-byte palette**, taken off a running Fiji before PyFiji held a line of the
class — so `test_the_whole_cell_matches_fijis_own` is 26 cells against a measurement that
cannot move to fit. All 26 agreed on the first run.

Findings: `docs/wayfinder/lut-loader-rows.md`.

THE FOURTEENTH ROW IS GRADED WITHOUT PRODUCING EITHER OF ITS KEYS
=================================================================
`command-effects.tsv:50`'s cell is `wins=Results|Log; log=LUT Reader: ...` and PyFiji
produces neither key (`command_survey.PRODUCED`), so `cs.observable` raises `Unmeasured`
for it rather than comparing 0 fields out of 2. What is asserted instead is the term
itself: `test_the_recorded_log_is_this_modules_own_message` derives the whole recorded
`log=` value from `lut_loader.ERROR_BODY` by applying the harness's own two transforms
(`command_effects.js:652-664`'s path rewrite and `:1599`'s newline escape), and
`test_the_harness_file_is_this_writers_own_tiff` rebuilds the 224-byte `o.tif` the
harness answered its file dialog with — from the recipe at `command_effects.js:1970-1974`
through PyFiji's own `FileSaver` — byte for byte. So the row is driven on the same bytes
Fiji was given, with nothing out of `build/` involved.

WHAT `Grays` PROVES BY SAYING NOTHING
=====================================
Its cell is one term, `img.thr=none`, and the absent `img.lut` is the sharpest assertion
in the table: the palette this row installs is **byte-identical** to the ramp both
specimens already carried. `test_grays_moves_no_palette_and_the_cell_says_so_by_omission`
asserts it from both ends, because a silent key is also what an unread one looks like.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (composite_image, executer, image_plus as image_plus_module,  # noqa: E402
                        image_processor, image_stack, lut as lut_module, lut_loader,
                        macro, open_dialog)
from pyfiji.ij1.file_saver import FileSaver                        # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import (COLOR_RGB, GRAY8, GRAY16,       # noqa: E402
                                   ImagePlus)
from pyfiji.ij1.lut import SIZE, Lut                               # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

ROWS = {r["label"]: r for r in cs.effects()}

IMPORT_LABEL = "LUT... "

#: The thirteen `Image ▸ Lookup Tables` rows, which is `MENU_ROWS` less the import one.
PALETTE_LABELS = tuple(label for label in lut_loader.MENU_ROWS if label != IMPORT_LABEL)

#: `command_effects.js:1970-1974` — the 8x8 image the harness answers every file dialog
#: with. `oi.set(x, y, x*8+y)` on a `ByteProcessor(8, 8)`, so column `x` row `y`.
O_TIF_PIXELS = np.array([[x * 8 + y for x in range(8)] for y in range(8)], dtype=np.uint8)

#: Measured, and *derived* rather than copied: `test_the_harness_file_is_this_writers_own_tiff`
#: rebuilds the file and reads this off it. 768 bytes of ij1 TIFF header would put the
#: length over the raw-LUT gate; 224 puts it under every gate `_open_lut` has.
O_TIF_BYTES = 224


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the macro table and the thread name.

    The thread name goes back for `tests/test_binner.py`'s reason: `macro.get_options`
    gates on it (`Macro.java:86-95`), and a leaked `Run$_` name makes a *later* file's
    dialog take the macro fork.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    # The file dialog's door, `conftest.sample_row_state`'s reason for the image one:
    # process-wide, and a leaked listener answers a *later* file's dialog.
    open_dialog.show_listener = None


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns the front `ImagePlus`."""
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    return WindowManager.current_image


@pytest.fixture
def ran(request, tmp_path):
    """One specimen's precondition, then one row, on the arm the reference drove.

    Parametrised as `(label, specimen)`. The options string carries no key the row reads,
    which is `command_effects.js`'s own way of suppressing a dialog and what makes this
    the *macro* arm of `docs/wayfinder/the-macro-fork.md` — these thirteen rows have no
    dialog at all, so it changes only `IJ.isMacro()`.
    """
    label, which = request.param
    cs.precondition(which, tmp_path / which)
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_lut_loader"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    return label, which


def both_specimens(labels=PALETTE_LABELS):
    """`(label, specimen)` for every row and both specimens — 26 pairs for the thirteen."""
    return [(label, which) for label in labels for which in ("a", "b")]


def digest(palette):
    """`command_survey.lut_string`'s value for a bare palette, without an image.

    Read through the tool rather than re-implemented, so a change to the reference's
    hashing cannot make this file agree with itself while disagreeing with the table.
    """
    imp = ImagePlus("d", np.zeros((1, 1), np.uint8))
    imp.color_model = Lut(palette)
    return cs.lut_string(imp)


def recorded(label, key, specimen="a"):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    for part in ROWS[label][f"after_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


def harness_log(text):
    """`command_effects.js:1597-1601` — what the reference does to the Log's whole text.

        var f = path(String(t)).replace(/[\\r\\n]+/g, " \\\\n ");

    Only the newline escape is here; the path rewrite (`:652-664`) is spelled by the
    caller, which passes `<tmp>` in place of the working directory it would have
    collapsed.
    """
    return re.sub(r"[\r\n]+", " \\\\n ", text)


# ===========================================================================
# 1. The fourteen rows, and the registry
# ===========================================================================

def test_this_class_owns_fourteen_rows_and_every_one_reads_as_built():
    """Fourteen labels, one class, `is_built` true for each — off the live registry.

    `command_survey.classify_row` files a row as `runs` on its **registration** alone
    (#141's finding, and `executer.is_built`'s docstring), so this is necessary and
    nowhere near sufficient; every test below it is the sufficiency.
    """
    assert len(lut_loader.MENU_ROWS) == 14
    assert lut_loader.BUILT_LABELS == tuple(lut_loader.MENU_ROWS)
    for label, argument in lut_loader.MENU_ROWS.items():
        factory, registered = executer.COMMANDS[label]
        assert factory is lut_loader.LutLoader, label
        assert registered == argument, label
        assert executer.is_built(factory, label), label


def test_the_arguments_are_the_measured_inventorys_own():
    """Every row's argument is the `arg` column `command_effects.js` drove it with.

    The reference ran `IJ.run(label, options)`, so its `arg` column is the command
    table's entry as the install holds it — which is where `MENU_ROWS`' values have to
    come from. `Invert LUT`'s `invert` is the one `run` answers before it looks a palette
    up, and `3-3-2 RGB`'s argument carries its own spacing and case.
    """
    for label, argument in lut_loader.MENU_ROWS.items():
        assert ROWS[label]["arg"] == argument, label
        assert ROWS[label]["klass"] == "ij.plugin.LutLoader", label


def test_the_thirty_six_lut_files_are_still_the_ladders_and_not_this_modules():
    """`Menus.addLuts` adds a `MenuItem` and no table entry, so those rows are the rung's.

    `docs/wayfinder/luts-listing.tsv` is the install's `luts/` directory and none of its
    36 labels is claimed here — they reach `executer.else_branch`'s `lut` rung and refuse
    by the mechanism it names. Asserted because a `MENU_ROWS` that swept them in would
    have turned 36 refusals into 36 rows this class cannot answer.
    """
    listing = (pathlib.Path(__file__).resolve().parent.parent
               / "docs" / "wayfinder" / "luts-listing.tsv")
    labels = [line.split("\t")[1].strip()
              for line in listing.read_text(encoding="utf-8").splitlines()
              if line and not line.startswith("#") and not line.startswith("filename")]
    assert len(labels) == 36
    assert not set(labels) & set(lut_loader.MENU_ROWS)
    # Batch 20 (`B20-2`): the `lut` ladder rung now runs via `Executer.load_lut` /
    # `LutLoader` rather than refusing via `LADDER_GAPS["lut"]`.
    assert "lut" not in executer.LADDER_GAPS


# ===========================================================================
# 2. The thirteen cells, both specimens — the ticket
# ===========================================================================

@pytest.mark.parametrize("ran", both_specimens(), indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** 26 cells, byte for byte, in the reference's own order.

    `after_a`/`after_b` and not `obs_a`/`obs_b`: the `obs` columns are the readable diff
    and a before-value belongs to the precondition, which differs by construction — ADR
    0014's *What running it moved* is the after-side for that reason.

    Twelve of the thirteen carry two terms and `Grays` carries one, which is §4 below.
    """
    label, which = ran
    cell = ROWS[label][f"after_{which}"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys in (["img.lut", "img.thr"], ["img.thr"]), keys
    assert cs.observable(keys) == cell


@pytest.mark.parametrize("ran", both_specimens(), indirect=True)
def test_no_row_logs_anything_or_aborts(ran):
    """Thirteen palettes, no log line and no abort — and neither cell has a `log` term.

    Asserted from both ends because a `log` key PyFiji failed to produce would look the
    same as a row that wrote nothing: `IJ.error` here appends to `IJ.logs`, so a refusal
    inside `showLut` would be visible.
    """
    label, which = ran
    assert IJ.logs == []
    assert not macro.aborted()
    assert recorded(label, "log", which) is None


@pytest.mark.parametrize("ran", both_specimens(), indirect=True)
def test_no_pixel_moves_and_the_cell_says_so_by_omission(ran):
    """`img.px` is in neither column: a palette is a display change and not a conversion.

    The 8-bit specimen's `d3ad2131` and the 16-bit one's `95e1f19c` are the digests the
    precondition left, and both survive the row. That is what separates these thirteen
    rows from `Apply LUT` (`command-effects.tsv:249`), whose cell moves `img.px` because
    it bakes the ramp into the bytes.
    """
    label, which = ran
    assert recorded(label, "img.px", which) is None
    imp = WindowManager.current_image
    assert cs.stack_digest(imp) == ("d3ad2131" if which == "a" else "95e1f19c")


@pytest.mark.parametrize("ran", both_specimens(), indirect=True)
def test_the_display_range_rides_across_and_the_16_bit_specimen_is_why(ran):
    """No cell carries `img.dmin`/`img.dmax`, and specimen b started at 60000..65535.

    ADR 0007 keeps the range **on** the `Lut` beside the palette, so installing a bare
    `Lut(palette)` would have reset it — `image_processor.set_color_model` carries it,
    and this is the measurement that says it must. On specimen a the range is the 8-bit
    fallback (`ByteProcessor.java:20`), so only b can see the difference.
    """
    label, which = ran
    assert recorded(label, "img.dmin", which) is None
    assert recorded(label, "img.dmax", which) is None
    imp = WindowManager.current_image
    expected = (0.0, 255.0) if which == "a" else (60000.0, 65535.0)
    assert imp.display_range() == expected


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_specimen_carries_fijis_own_palette_before_any_row_runs(staged):
    """`256:f3a25aa9` is the grey ramp both specimens start on — the `obs` before-side.

    Without this, a matching after-digest could be two errors cancelling: a wrong
    palette installed over a wrong starting one.
    """
    assert cs.lut_string(staged) == "256:f3a25aa9"
    assert staged.min_threshold != -808080.0, "the precondition sets a threshold"


# ===========================================================================
# 3. The thirteen palettes, against the recorded digests
# ===========================================================================

def test_every_built_in_palette_reproduces_the_recorded_digest():
    """Thirteen palettes, thirteen `img.lut` values, read straight off the table.

    This is `test_the_whole_cell_matches_fijis_own` with the image taken away: the row
    could match its cell by installing the right palette *or* by leaving the wrong one
    where the digest happened to agree, and `Grays` is exactly the row where those two
    are indistinguishable from the cell alone.
    """
    for label, argument in lut_loader.MENU_ROWS.items():
        if label in (IMPORT_LABEL, "Invert LUT"):
            continue
        fi = lut_loader.get_built_in_lut(argument)
        assert fi.file_name == argument, label
        assert fi.lut_size == SIZE
        want = recorded(label, "img.lut") or "256:f3a25aa9"    # `Grays` moves nothing
        assert digest(fi.palette) == want, label


def test_an_unknown_name_answers_a_null_file_name_and_a_black_palette():
    """`getBuiltInLut`'s `fi.fileName==null` is the *answer channel* (`:74`, `:107`).

    `run` reads it to decide between the built-in door and the file dialog, so a name
    that missed has to come back as a `FileInfo` rather than as `None` — and its palette
    is the 768 zero bytes `:70-72` allocated.
    """
    fi = lut_loader.get_built_in_lut("no such lut")
    assert fi.file_name is None
    assert not fi.palette.any()
    assert lut_loader.get_built_in_lut(None).file_name is None


def test_the_two_name_rewrites_are_for_get_lut_and_not_for_a_click():
    """`:77-78` maps `3-3-2 rgb` and `red/green`, which no menu argument spells.

    `get_lut` lower-cases first (`:28`), so those two are the shapes a *label* arrives in
    once it has been through `toLowerCase` — the menu's own arguments are `3-3-2 RGB` and
    `redgreen` and skip the rewrites entirely.
    """
    assert lut_loader.get_built_in_lut("3-3-2 rgb").file_name == "3-3-2 RGB"
    assert lut_loader.get_built_in_lut("red/green").file_name == "redgreen"
    assert lut_loader.MENU_ROWS["3-3-2 RGB"] == "3-3-2 RGB"
    assert lut_loader.MENU_ROWS["Red/Green"] == "redgreen"


def test_the_six_primary_rows_are_one_function_at_six_masks():
    """`primaryColor(4|2|1|3|5|6)` — the mask is `(red, green, blue) = (4, 2, 1)`.

    Asserted as the mask rather than as six digests, because the digests are already
    asserted above and what a reader needs here is *why* `Cyan` is 3.
    """
    masks = {"Red": 4, "Green": 2, "Blue": 1, "Cyan": 3, "Magenta": 5, "Yellow": 6}
    ramp = np.arange(SIZE, dtype=np.uint8)
    for label, mask in masks.items():
        palette = np.zeros((SIZE, 3), np.uint8)
        assert lut_loader.primary_color(mask, palette) == SIZE
        for channel, bit in enumerate((4, 2, 1)):
            want = ramp if mask & bit else np.zeros(SIZE, np.uint8)
            assert np.array_equal(palette[:, channel], want), (label, channel)
        assert digest(palette) == recorded(label, "img.lut")


def test_red_greens_top_half_wraps_because_the_byte_cast_does():
    """`greens[i] = (byte)(i*2)` for `i>=128` restarts at 0 — LutLoader.java:271.

    A clamp would give the top half a solid 255 green, and it would be the obvious thing
    to write. `256:5866f9ce` is what says otherwise, and this is the property behind that
    digest: entry 128 is black-green and entry 255 is 254.
    """
    palette = np.zeros((SIZE, 3), np.uint8)
    assert lut_loader.red_green(palette) == SIZE
    assert palette[127].tolist() == [254, 0, 0]
    assert palette[128].tolist() == [0, 0, 0]
    assert palette[255].tolist() == [0, 254, 0]
    assert not palette[:, 2].any(), "blue is never written"


def test_rgb332_is_the_indexs_own_bits_and_the_shift_needs_more_than_a_byte():
    """`(i&0xe0)`, `((i<<3)&0xe0)`, `((i<<6)&0xc0)` — three, three and two bits.

    The shift is on an `int` in ij1, so the dtype the arithmetic runs in is the finding:
    in `uint8` the bits the mask is about to keep are gone before it is applied. Entry
    255 is what separates them — `(255<<6)&0xc0` is 0xc0, and 0 in eight bits.
    """
    palette = np.zeros((SIZE, 3), np.uint8)
    assert lut_loader.rgb332(palette) == SIZE
    assert palette[255].tolist() == [0xE0, 0xE0, 0xC0]
    # The masks are applied *after* the shift, so the low bits of the index reach only
    # the channels whose mask is still over them: entry 1 lights blue alone and entry 4
    # green alone, and neither touches red until the index reaches 32.
    assert palette[1].tolist() == [0, 0, 0x40]
    assert palette[4].tolist() == [0, 0x20, 0]
    assert palette[32].tolist() == [0x20, 0, 0]
    assert digest(palette) == recorded("3-3-2 RGB", "img.lut")


def test_interpolate_stretches_32_entries_and_ends_flat():
    """`i2 = i1+1; if (i2==nColors) i2 = nColors-1;` — the last block reads twice.

    So the palette does not extrapolate past its last control point: entries 248..255 of
    `fire` all sit on the 32nd. Asserted on a ramp of known control points as well as on
    `fire`, because the flat tail of `fire` is 255 anyway and would hide the clamp.
    """
    palette = np.zeros((SIZE, 3), np.uint8)
    palette[:4, 0] = (0, 8, 16, 24)
    lut_loader.interpolate(palette, 4)
    assert palette[0, 0] == 0
    # `scale` is 4/256, so entry 63 is `fraction` 0.984 of the way from control point 0
    # to 1 — 7.875 truncated — and entry 64 lands on control point 1 exactly.
    assert palette[63, 0] == 7
    assert palette[64, 0] == 8
    # From entry 192 on, `i1` is 3 and `i2` is clamped back to 3, so every remaining
    # entry is the last control point rather than an extrapolation past it.
    assert palette[192, 0] == 24
    assert palette[255, 0] == 24, "the last block reads control point 3 twice"


def test_interpolate_truncates_where_a_rewrite_would_round():
    """`(byte)((1.0-fraction)*r[i1] + fraction*r[i2])` — a `(byte)` cast, not a round.

    A `+0.5` here would move entries of both 32-entry palettes, and `fire`'s digest is
    what catches it. Driven directly on two control points whose midpoints are .5 exactly.
    """
    palette = np.zeros((SIZE, 3), np.uint8)
    palette[:2, 0] = (0, 255)
    lut_loader.interpolate(palette, 2)
    # `scale` is 2/256, so entry 128 is fraction 0.0 of control point 1 and entry 127 is
    # 127*0.0078125 - 0 = 0.9921875 of the way from 0 to 255 — 253.0 truncated.
    assert palette[127, 0] == 253
    assert palette[128, 0] == 255


def test_spectrum_is_the_jdks_hue_wheel_and_double_precision_would_have_done_too():
    """`Color.getHSBColor(i/255f, 1f, 1f)` — and **the precision changes no entry here.**

    `_hsb_to_rgb` is written in `np.float32` because that is what `Color.HSBtoRGB` runs
    in, and this test is the measurement that says so is *faithfulness rather than a
    byte*: recomputing the same wheel in double precision agrees on all 256 entries, so
    the digest `256:a9c443c5` cannot tell the two apart.

    Written this way round because the first draft of this file claimed the opposite —
    *"single precision, and two entries say so"* — with nothing measured behind it. With
    `saturation` and `brightness` both `1f` the six cases collapse to `p=0`, `q=1-f`,
    `t=f`, and the only rounding left is `(int)(x*255f+0.5f)` on values that are exact
    multiples of a 255th; there is no ulp for the two precisions to disagree over. A
    palette built from a *non-unit* saturation would be a different question and this
    class never asks it.
    """
    palette = np.zeros((SIZE, 3), np.uint8)
    assert lut_loader.spectrum(palette) == SIZE
    assert palette[0].tolist() == [255, 0, 0]
    assert palette[255].tolist() == [255, 0, 0], "hue 1.0 wraps to red"
    assert palette[42].tolist() == [255, 252, 0]

    def double_precision(i):
        hue = i / 255.0
        h = (hue - np.floor(hue)) * 6.0
        f = h - np.floor(h)
        full, p = 255, 0
        q, t = int((1.0 - f) * 255.0 + 0.5), int(f * 255.0 + 0.5)
        return {0: (full, t, p), 1: (q, full, p), 2: (p, full, t),
                3: (p, q, full), 4: (t, p, full), 5: (full, p, q)}[int(h)]

    doubles = np.array([double_precision(i) for i in range(SIZE)], np.uint8)
    assert np.array_equal(doubles, palette)
    assert digest(doubles) == recorded("Spectrum", "img.lut")


# ===========================================================================
# 4. What `Grays` proves by saying nothing
# ===========================================================================

@pytest.mark.parametrize("ran", both_specimens(["Grays"]), indirect=True)
def test_grays_moves_no_palette_and_the_cell_says_so_by_omission(ran):
    """One term in the cell, and the missing one is the assertion.

    A silent key is also what an unread key looks like, so both ends are asserted: the
    table has no `img.lut` for this row, and the live palette after it is the same
    `256:f3a25aa9` the specimen started on.
    """
    _label, which = ran
    assert recorded("Grays", "img.lut", which) is None
    assert recorded("Grays", "img.thr", which) == "none"
    assert cs.lut_string(WindowManager.current_image) == "256:f3a25aa9"


def test_grays_is_the_same_768_bytes_as_the_default_ramp_by_a_different_route():
    """`lut.grayscale()` and `LutLoader.grays` are one palette and two doors.

    The equality is the *finding* rather than the implementation — this module runs ij1's
    loop and does not call `lut.grayscale()`, so if the two ever disagreed this test
    would say which.
    """
    palette = np.zeros((SIZE, 3), np.uint8)
    assert lut_loader.grays(palette) == SIZE
    assert np.array_equal(palette, lut_module.grayscale().palette)


# ===========================================================================
# 5. The threshold, and where it is cleared
# ===========================================================================

def test_installing_a_colour_model_is_what_clears_the_threshold():
    """`minThreshold = NO_THRESHOLD`, ImageProcessor.java:196 — the fifth statement.

    All thirteen cells carry `img.thr=none` and no row in this class touches a threshold,
    so the clear has to come from `setColorModel` or from nowhere. Driven on the method
    itself, so the rows' cells are not the only evidence for a line inside another module.
    """
    imp = ImagePlus("t", np.zeros((4, 4), np.uint8))
    imp.set_threshold(51, 199, image_processor.NO_LUT_UPDATE)
    assert imp.min_threshold == 51
    image_processor.set_color_model(imp, Lut(np.zeros((SIZE, 3), np.uint8)))
    assert imp.min_threshold == -808080.0
    assert imp.max_threshold == -808080.0


def test_set_colour_model_writes_both_stores_and_keeps_each_channels_range():
    """ADR 0007 §2's pair: `color_model` is what the canvas draws, `luts[c]` what is saved.

    `thresholder` and `new_image` write both by hand; this is the same pair in one place.
    The range is read back per channel because `_store_range`'s targets are per channel,
    and a single-store implementation would pass the palette half of this test.
    """
    imp = ImagePlus("t", np.zeros((4, 4), np.uint16), GRAY16)
    imp.set_display_range(60000, 65535)
    fire = lut_loader.get_built_in_lut("fire").palette
    image_processor.set_color_model(imp, Lut(fire))
    assert np.array_equal(imp.color_model.palette, fire)
    assert np.array_equal(imp.luts[0].palette, fire)
    assert (imp.luts[0].min, imp.luts[0].max) == (60000.0, 65535.0)
    assert imp.display_range() == (60000.0, 65535.0)


@pytest.mark.parametrize("ran", both_specimens(["Fire"]), indirect=True)
def test_a_stack_gets_the_palette_on_its_stack_object_too(ran):
    """`if (imp.getStackSize()>1) imp.getStack().setColorModel(cm)` — LutLoader.java:139-140.

    Both specimens are stacks, so this line runs on the arm the reference drove. ADR 0007
    makes the `Stack` a cached view (`image_stack.stack_of`), and the palette on it is
    what `image_of` hands to a new image built out of it — so a stale one is observable
    one command later even though no cell here can see it.
    """
    _label, which = ran
    imp = WindowManager.current_image
    assert imp.stack_size() > 1
    fire = lut_loader.get_built_in_lut("fire").palette
    assert np.array_equal(image_stack.stack_of(imp).palette, fire), which


# ===========================================================================
# 6. `Invert LUT`
# ===========================================================================

@pytest.mark.parametrize("ran", both_specimens(["Invert LUT"]), indirect=True)
def test_invert_lut_reverses_the_ramp_and_keeps_the_range(ran):
    """`256:6791bece` is the descending ramp, and `ip.invertLut` puts the range back.

    `ImageProcessor.invertLut` reads `getMin()`/`getMax()` before installing and writes
    them after (`:242-244`), which is the pair of lines a reader takes for decoration.
    Specimen b is where they matter: 60000..65535 across an inversion.
    """
    _label, which = ran
    imp = WindowManager.current_image
    assert cs.lut_string(imp) == "256:6791bece"
    assert np.array_equal(imp.color_model.palette,
                          lut_module.inverting().palette)
    if which == "b":
        assert imp.display_range() == (60000.0, 65535.0)


def test_invert_lut_with_no_image_is_no_image_and_not_an_error():
    """`if (imp==null) {IJ.noImage(); return;}` — LutLoader.java:164-165.

    **The one arm of this class that refuses without a message of its own**, and it still
    aborts: `IJ.noImage` is `error("No Image", msg)` with a title (`IJ.java:742-748`), and
    a title is what `IJ.error`'s `abortMacro` reads. `showLut` takes the *other* door for
    the same state — no image in front is its `createImage` arm (`:147`) rather than a
    refusal — so the two methods disagree about what an empty desktop means, which is
    §9's subject.
    """
    WindowManager.set_current_image(None)
    IJ.logs.clear()
    executer.run("Invert LUT")
    # `IJ.noImage` is `error("No Image", "There are no images open")` (IJ.java:1489), so
    # it *is* an error one level down — what it is not is this class's own message, and
    # the title is the channel a caller reads it back on.
    assert IJ.logs == ["<<error>> No Image: There are no images open"]
    assert IJ.get_error_message() == "There are no images open"


def test_the_composite_arm_inverts_the_channel_lut_and_the_range_survives():
    """`ci.setChannelLut(lut.createInvertedLut())` — LutLoader.java:172-174.

    Two mechanisms for one outcome, and this is the second: `create_inverted_lut` drops
    the range (`LUT.java:63-80` uses the three-argument constructor) and
    `setChannelLut(LUT)` puts the old min/max back (`CompositeImage.java:645-649`). So a
    composite comes out with the same display window as a plain image would, by a route
    that loses it in the middle.
    """
    imp = ImagePlus("c", np.zeros((2, 4, 4), np.uint8))
    imp.set_dimensions(2, 1, 1)
    composite_image.wrap(imp, composite_image.COLOR)
    composite_image.set_channel_lut(imp, lut_module.grayscale(), 1)
    imp.set_display_range(10, 200)
    WindowManager.set_current_image(imp)
    executer.run("Invert LUT")
    assert np.array_equal(imp.luts[0].palette, lut_module.inverting().palette)
    assert (imp.luts[0].min, imp.luts[0].max) == (10.0, 200.0)


def test_create_inverted_lut_drops_the_range_where_invert_lut_carries_it():
    """The two methods differ by exactly that, and nothing else — `lut.py` against
    `image_processor.py`.

    Written as one assertion over both, because the pair is only readable together: a
    reader who finds either alone will assume it is the only inversion in the tree.
    """
    ramp = Lut(lut_module.grayscale().palette, 10.0, 200.0)
    dropped = ramp.create_inverted_lut()
    carried = image_processor.invert_lut(ramp)
    assert np.array_equal(dropped.palette, carried.palette)
    assert (dropped.min, dropped.max) == (None, None)
    assert (carried.min, carried.max) == (10.0, 200.0)


# ===========================================================================
# 7. `File ▸ Import ▸ LUT... ` — the fourteenth row
# ===========================================================================

def test_the_harness_file_is_this_writers_own_tiff(tmp_path):
    """`command_effects.js:1970-1974`'s `o.tif`, rebuilt through PyFiji's `FileSaver`.

    224 bytes, and the number is what the whole of §7 turns on — every gate in
    `_open_lut` is a comparison against a file length. Deriving it from the recipe rather
    than reading it off `build/cef/pristine/o.tif` is what makes it survive a checkout
    with no `build/` in it, and the two agreed byte for byte when this was written:
    `sha256` prefix `ff14f723` for both.
    """
    path = tmp_path / "o.tif"
    assert FileSaver(ImagePlus("o", O_TIF_PIXELS)).save_as_tiff(str(path))
    assert path.stat().st_size == O_TIF_BYTES
    assert lut_loader._file_length(str(path)) == O_TIF_BYTES


def test_the_recorded_log_is_this_modules_own_message(tmp_path):
    """**The fourteenth row's cell**, term by term, without producing either of its keys.

    `command-effects.tsv:50` records `wins` and `log` and PyFiji produces neither
    (`command_survey.PRODUCED`), so `cs.observable` raises for this row rather than
    comparing nothing. What can be compared is the term itself: the recorded value is
    `path(IJ.getLog())` with every newline run turned into ` \\n `
    (`command_effects.js:1599`), and both transforms are applied here to the message
    `_error` writes. The `<tmp>` in the recorded value is the harness's own collapse of
    its working directory (`:652-656`).
    """
    path = tmp_path / "o.tif"
    FileSaver(ImagePlus("o", O_TIF_PIXELS)).save_as_tiff(str(path))
    loader = lut_loader.LutLoader()
    loader._error("<tmp>/o.tif")
    assert len(IJ.logs) == 1
    # `IJ.log(title2 + ": " + msg)` (IJ.java:846) is what the redirect writes; the
    # `<<error>>` marker is PyFiji's own and `ij.py`'s `IJ.error` says why.
    line = IJ.logs[0].replace("<<error>> ", "", 1)
    assert line == f"{lut_loader.ERROR_TITLE}: {lut_loader.ERROR_BODY}<tmp>/o.tif"
    # `IJ.getLog()` returns the window's whole text, so every line is terminated —
    # which is the trailing ` \n ` of the recorded value.
    assert harness_log(line + "\n") == recorded(IMPORT_LABEL, "log")
    assert harness_log(line + "\n") == recorded(IMPORT_LABEL, "log", "b")


def test_the_import_rows_cell_cannot_be_compared_whole_and_that_is_the_honest_reading():
    """Its two keys are `wins` and `log`, and neither is in `PRODUCED`.

    Asserted rather than worked around: `Unmeasured` is raised where a comparison would
    otherwise silently cover 0 fields out of 2, and this is the test that says the
    fourteenth row is graded by §7 rather than by §2.
    """
    keys = [key for key, _ in cs.cell_keys(ROWS[IMPORT_LABEL]["after_a"])]
    assert keys == ["wins", "log"]
    assert not set(keys) & cs.PRODUCED
    with pytest.raises(cs.Unmeasured):
        cs.observable(keys)


@pytest.mark.parametrize("length,arm", [
    (0, "raw"),                # an empty file, and a URL, whose length is never read
    (100, "no-arm"),           # under every gate
    (O_TIF_BYTES, "no-arm"),   # the harness's own file
    (767, "no-arm"),
    (768, "raw"),
    (970, "raw"),
    (1000, "nih-then-text"),
    (10001, "too-long"),
])
def test_the_size_gates_partition_the_file_length(tmp_path, length, arm):
    """`openLut`'s four conditions, LutLoader.java:333-350 — **read as a partition**.

    This is the module docstring's finding and the reason the fourteenth row costs no
    mechanism: a file between 1 and 767 bytes enters no parse arm at all, so it is
    refused by `:349-350` without being opened. The 224-byte `o.tif` the reference
    answered its dialog with is in that band, which is why `openTextLut` — the one arm
    this module refused until [#331](https://github.com/aseeber/PyFiji/issues/331) — was
    never on the measured path either way.

    The other three bands:

    * **`raw`** is 0, 768 or 970 bytes, and it *succeeds*. `openBinaryLut` returns 256
      whatever it managed to read (`:392`), so an **empty file loads as an all-black
      LUT with no error at all** — the one outcome in this partition a reader would not
      predict, and ij1's.
    * **`nih-then-text`** is over 768 bytes and not starting with `ICOL`, which is where
      ij1 stops guessing at binary and reads the file as text.
    * **`too-long`** is over 10000 bytes and is refused before any arm (`:336-339`), so
      a 20 kB text LUT never reaches the reader either.
    """
    path = tmp_path / "f.lut"
    path.write_bytes(b"\x00" * length)
    loader = lut_loader.LutLoader()
    fi = lut_loader.get_built_in_lut(None)
    fi.directory = str(tmp_path)
    fi.file_name = "f.lut"
    if arm == "nih-then-text":
        # **This branch asserted a raise until #331 built the arm**, and what it asserts now
        # is that the band's *outcome* has become `no-arm`'s while its *path* has not: 1000
        # NUL bytes enter `openTextLut`, and NUL is a whitespace character under
        # `TextReader`'s syntax table (`text_reader._syntax_table`, `TextReader.java:105`),
        # so the walk finds no word at all, `width*lines==0` returns null (`:61-62`) and
        # `openTextLut` answers 0 (`:399-400`). Two arms declined instead of one and the log
        # line is the same one.
        #
        # The input that discriminates the two paths is a *real* text palette, which
        # `tests/test_import_rows.py` §7 drives through this method — the band could not be
        # given one here without changing what the parametrisation above is a partition of.
        assert loader._open_lut(fi) is False
        assert len(IJ.logs) == 1 and lut_loader.ERROR_TITLE in IJ.logs[0]
        return
    if arm == "raw":
        assert loader._open_lut(fi) is True
        assert IJ.logs == []
        assert not fi.palette.any(), "768 zero bytes, or none read at all"
        return
    assert loader._open_lut(fi) is False
    assert len(IJ.logs) == 1
    assert lut_loader.ERROR_TITLE in IJ.logs[0]


def test_a_file_that_is_not_there_is_the_io_arm_and_the_other_title(tmp_path):
    """`File.length()` is 0 for a missing path, so it takes the **raw** arm and throws.

    Two things a reader has to hold at once: the size gate lets it through (0 is in
    `:345`'s set) and the `FileInputStream` then fails, which is `:351-353`'s catch —
    `IJ.error("LUT Loader", ""+e)`, a **different title** from `error()`'s *LUT Reader*
    and the only thing `noerror:` silences. So a missing file and a 300-byte file are
    refused by two different lines with two different titles.
    """
    loader = lut_loader.LutLoader()
    fi = lut_loader.get_built_in_lut(None)
    fi.directory = str(tmp_path)
    fi.file_name = "absent.lut"
    assert loader._open_lut(fi) is False
    assert len(IJ.logs) == 1
    assert "LUT Loader" in IJ.logs[0]
    assert lut_loader.ERROR_TITLE not in IJ.logs[0]
    IJ.logs.clear()
    loader.suppress_errors = True
    assert loader._open_lut(fi) is False
    assert IJ.logs == [], "`noerror:` silences this arm and no other"


def test_a_768_byte_raw_lut_loads_and_the_row_installs_it(tmp_path, staged):
    """The arm the row exists for: 768 bytes, three planar channels, no header.

    `command-effects.tsv` has no cell for this because the harness answered every dialog
    with a TIFF — so the assertion is that the palette arriving on the image is the
    file's own bytes, and `Fire`'s 768 bytes are what it is driven with.
    """
    fire = lut_loader.get_built_in_lut("fire").palette
    path = tmp_path / "fire.lut"
    path.write_bytes(bytes(Lut(fire).get_bytes()))
    assert path.stat().st_size == 768
    threading.current_thread().name = "Run$_test_lut_loader"
    macro.set_options("path=" + path.as_posix())
    executer.run(IMPORT_LABEL)
    assert IJ.logs == []
    assert cs.lut_string(WindowManager.current_image) == recorded("Fire", "img.lut")
    assert staged.get_prop(lut_module.NAME_KEY) == "fire", "saveLUTName strips .lut"


def test_an_nih_image_lut_is_read_through_its_header_and_interpolated(tmp_path, staged):
    """`openBinaryLut(fi, false, false)` — `ICOL`, then 32 bytes, then `nColors` triples.

    Driven at 32 colours so `interpolate` runs on the way out (`:389-390`), which is the
    same stretch `fire` and `ice` get and the reason a 32-entry NIH LUT is legal. Five of
    the header's six fields are read and dropped; the file below fills them with values a
    transcription that used them would get visibly wrong.
    """
    body = bytes(range(32)) * 3
    header = (lut_loader.NIH_MAGIC.to_bytes(4, "big")
              + (7).to_bytes(2, "big")            # version, dropped
              + (32).to_bytes(2, "big")           # nColors, the one that is read
              + (11).to_bytes(2, "big")           # start, dropped
              + (222).to_bytes(2, "big")          # end, dropped
              + b"\x01" * 20)                     # fill1, fill2, filler — dropped
    path = tmp_path / "nih.lut"
    # Padded to 970, which is the length a real NIH Image LUT has and the reason
    # `RAW_LENGTHS` carries that number: the gate at `:343` wants **over** 768 before it
    # will try the header at all, and everything past what `nColors` asks for is ignored.
    path.write_bytes((header + body).ljust(970, b"\x7f"))
    assert path.stat().st_size == 970
    loader = lut_loader.LutLoader()
    fi = lut_loader.get_built_in_lut(None)
    fi.directory = str(tmp_path)
    fi.file_name = "nih.lut"
    assert loader._open_lut(fi) is True
    stretched = np.zeros((SIZE, 3), np.uint8)
    stretched[:32] = np.stack([np.arange(32, dtype=np.uint8)] * 3, axis=1)
    lut_loader.interpolate(stretched, 32)
    assert np.array_equal(fi.palette, stretched)
    assert IJ.logs == []


def test_a_file_starting_with_icol_but_short_is_a_lut_with_a_black_tail(tmp_path):
    """`openBinaryLut` returns 256 whatever it read — LutLoader.java:392.

    So a truncated NIH LUT is not an error: the tail of each channel keeps the zeros the
    caller allocated and `size==256` passes. ij1's, and transcribed rather than tidied,
    because the alternative is an error nobody measured.
    """
    header = (lut_loader.NIH_MAGIC.to_bytes(4, "big") + (0).to_bytes(2, "big")
              + (256).to_bytes(2, "big") + b"\x00" * 24)
    path = tmp_path / "short.lut"
    path.write_bytes(header + b"\xff" * 100)
    loader = lut_loader.LutLoader()
    fi = lut_loader.get_built_in_lut(None)
    fi.directory = str(tmp_path)
    fi.file_name = "short.lut"
    fi.url = ""
    # 132 bytes, so `_open_lut`'s gates would refuse it before the NIH arm was reached —
    # the method is driven directly, which is the only way to see its own return.
    assert path.stat().st_size == 132
    assert loader._open_binary_lut(fi, False, False) == SIZE
    assert fi.palette[:100, 0].all(), "the 100 bytes went into reds"
    assert not fi.palette[100:, 0].any()
    assert not fi.palette[:, 1].any(), "and the other two channels got nothing"
    assert not fi.palette[:, 2].any()


def test_the_import_row_aborts_where_the_harnesss_arm_did_not(tmp_path, staged):
    """**A declared divergence, and the reference's `OK` is the other side of it.**

    `IJ.error`'s redirect arm cancels the abort when the title contains `Open` or
    `Reader` (`IJ.java:845-849`) — *LUT Reader* does — and the harness sets
    `redirectErrorMessages(true)` before every command
    (`command_effects.js:2333`), which is why `outcome_a` is `OK` rather than `THREW`
    for a row that refused. That arm is **not** transcribed (`ij.py`'s `IJ.error`), and
    without the redirect ij1 shows a modal dialog and aborts — which is what a click
    gets and what PyFiji does here.
    """
    path = tmp_path / "o.tif"
    FileSaver(ImagePlus("o", O_TIF_PIXELS)).save_as_tiff(str(path))
    threading.current_thread().name = "Run$_test_lut_loader"
    macro.set_options("path=" + path.as_posix())
    executer.run(IMPORT_LABEL)
    assert ROWS[IMPORT_LABEL]["outcome_a"] == "OK"
    assert macro.aborted(), "PyFiji takes the click arm, which aborts"
    assert cs.lut_string(staged) == "256:f3a25aa9", "and no palette was installed"


def test_a_cancelled_dialog_leaves_everything_alone(staged):
    """`if (fi.fileName==null) return;` — LutLoader.java:61-62.

    A cancel is only reachable through the **widget** arm, which is worth knowing before
    reading the fourteenth row's cell: with macro options set and no `path=` key,
    `OpenDialog` falls through to `open` (`OpenDialog.java:159-188`) and shows a real
    dialog rather than treating a missing key as a cancel. So the harness could not have
    measured this arm at all, and the seam it is driven through here is
    `open_dialog.show_listener` — the same door `ui/` installs.
    """
    open_dialog.show_listener = lambda title, path, file_name: None
    executer.run(IMPORT_LABEL)
    assert IJ.logs == []
    assert cs.lut_string(staged) == "256:f3a25aa9"
    assert staged.get_prop(lut_module.NAME_KEY) is None


def test_the_url_arm_refuses_by_name():
    """`new URL(fi.url+fi.fileName).openStream()` — LutLoader.java:366.

    Reached only by `openLut(String)` on a path containing `://`, which no menu row
    passes: `run` builds its `FileInfo` through the dialog and never sets `url`. Named
    rather than guessed at, because a network read inside a transcription is a different
    kind of thing from a file read.
    """
    fi = lut_loader.get_built_in_lut(None)
    fi.url = "https://example.invalid/"
    fi.file_name = "x.lut"
    with pytest.raises(NotTranscribed) as raised:
        lut_loader.LutLoader()._open_lut(fi)
    assert "openBinaryLut" in str(raised.value)


# ===========================================================================
# 8. The arms `showLut` refuses, and the two it does not
# ===========================================================================

def test_an_rgb_image_refuses_with_ij1s_own_typo(staged):
    """`IJ.error("LUTs cannot be assiged to RGB Images.")` — LutLoader.java:116.

    The misspelling is ij1's and it is copied. `getProcessor().getNChannels()!=1` is the
    test, which is 3 for a `ColorProcessor` and 1 for every other
    (`ColorProcessor.java:1419`) — so this is *"is the image RGB"* written as a channel
    count, and `invertLut` writes the same question the other way round (`==3`, `:166`).
    """
    rgb = ImagePlus("rgb", np.zeros((4, 4), np.uint32), COLOR_RGB)
    WindowManager.set_current_image(rgb)
    executer.run("Fire")
    assert IJ.logs == ["<<error>> LUTs cannot be assiged to RGB Images."]
    IJ.logs.clear()
    executer.run("Invert LUT")
    assert IJ.logs == ["<<error>> RGB images do not use LUTs"]


def test_a_grayscale_composite_switches_to_colour_and_every_channel_gets_the_palette():
    """LutLoader.java:117-127 — the one arm where a palette lands on more than one channel.

    `cimp.setMode(IJ.COLOR)` first, then a walk over the channels with `setC` because
    `setChannelColorModel` writes whichever is current, then the saved channel is put
    back. Neither specimen is a composite, so this arm is graded by the source and by
    the two methods it goes through.
    """
    imp = ImagePlus("c", np.zeros((3, 4, 4), np.uint8))
    imp.set_dimensions(3, 1, 1)
    composite_image.wrap(imp, composite_image.GRAYSCALE)
    imp.set_position(2, 1, 1)
    WindowManager.set_current_image(imp)
    executer.run("Fire")
    fire = lut_loader.get_built_in_lut("fire").palette
    assert imp.display_mode == composite_image.COLOR
    for channel in range(3):
        assert np.array_equal(imp.luts[channel].palette, fire), channel
    assert imp.position[0] == 2, "saveC is put back at :126"


def test_a_colour_composite_gets_the_palette_on_the_current_channel_alone():
    """LutLoader.java:131-132 — `setChannelColorModel` and no loop.

    The difference from the GRAYSCALE arm above is the whole reason both exist, and it is
    asserted by the channel that does *not* move.
    """
    imp = ImagePlus("c", np.zeros((2, 4, 4), np.uint8))
    imp.set_dimensions(2, 1, 1)
    composite_image.wrap(imp, composite_image.COLOR)
    composite_image.set_channel_lut(imp, lut_module.grayscale(), 1)
    composite_image.set_channel_lut(imp, lut_module.grayscale(), 2)
    imp.set_position(2, 1, 1)
    WindowManager.set_current_image(imp)
    executer.run("Ice")
    ice = lut_loader.get_built_in_lut("ice").palette
    assert np.array_equal(imp.luts[1].palette, ice)
    assert np.array_equal(imp.luts[0].palette, lut_module.grayscale().palette)


def test_set_channel_colour_model_keeps_the_channels_range_where_the_other_overload_does_not():
    """`CompositeImage.setChannelLut(LUT)` at `:645-649` against `(LUT, int)` at `:668`.

    Two methods one line apart, and only one of them reads the old min/max out and puts
    them back. #372 needed the first and the tree only had the second.
    """
    imp = ImagePlus("c", np.zeros((2, 4, 4), np.uint8))
    imp.set_dimensions(2, 1, 1)
    composite_image.wrap(imp, composite_image.COLOR)
    imp.set_position(1, 1, 1)
    imp.set_display_range(10, 200)
    fire = lut_loader.get_built_in_lut("fire").palette
    composite_image.set_channel_color_model(imp, Lut(fire))
    assert np.array_equal(imp.luts[0].palette, fire)
    assert (imp.luts[0].min, imp.luts[0].max) == (10.0, 200.0)
    composite_image.set_channel_lut(imp, Lut(fire, 0.0, 0.0), 1)
    assert (imp.luts[0].min, imp.luts[0].max) == (0.0, 0.0)


# ===========================================================================
# 9. The no-image door, and the 256x32 sheet
# ===========================================================================

def test_with_no_image_open_a_built_in_row_opens_the_palette_as_an_image():
    """`createImage(fi, true)` — LutLoader.java:417-423, through `showLut`'s `:147`.

    256 wide, 32 tall, every row the identity ramp, titled after the **argument** rather
    than the label — so clicking `Fire` with nothing open leaves a window called `fire`.
    `Image ▸ Color ▸ Display LUTs` records the same 256x32 shape in a committed cell
    (`command-effects.tsv:174`, `clip=256x32:8:dc404a61`), which is where those
    dimensions can be read off a measurement rather than off this source.
    """
    WindowManager.set_current_image(None)
    # `ImagePlus.show` needs a window door and says so; the one line of a real
    # `ImageWindow` this arm depends on is `WindowManager.setCurrentWindow`
    # (`ImageWindow.java:103`), which is what makes the new image the current one.
    image_plus_module.show_listener = lambda opened: (
        WindowManager.set_current_image(opened) or None)
    executer.run("Fire")
    imp = WindowManager.current_image
    assert imp is not None
    assert (imp.title, imp.width, imp.height) == ("fire", 256, 32)
    assert imp.image_type == GRAY8
    assert np.array_equal(imp.plane()[0], np.arange(256, dtype=np.uint8))
    assert np.array_equal(imp.plane()[31], np.arange(256, dtype=np.uint8))
    assert cs.lut_string(imp) == recorded("Fire", "img.lut")


def test_the_sheet_is_the_static_any_caller_can_build():
    """`createImage(IndexColorModel)` is `public static` since 1.43t — LutLoader.java:446.

    It has no row of its own and one caller inside this class, and it is transcribed
    because `Display LUTs` is the row that will want it — a macro today, and the second
    caller the day that row is built.
    """
    fire = lut_loader.get_built_in_lut("fire").palette
    plane = lut_loader.create_image(Lut(fire))
    assert (plane.width, plane.height) == (256, 32)
    assert np.array_equal(plane.palette, fire)
    assert plane.pixels.dtype == np.uint8


# ===========================================================================
# 10. `saveLUTName`, and the store no cell can see
# ===========================================================================

@pytest.mark.parametrize("ran", both_specimens(["Fire", "Grays"]), indirect=True)
def test_the_palette_name_is_stored_except_for_grays_which_clears_it(ran):
    """`saveLUTName`, LutLoader.java:150-160 — and `grays` is the absence of a LUT.

    `ImagePlus.setProp` with a null value *removes* the entry (`:1530-1531`), so the two
    branches are one call with different arguments. **No committed cell can see this**:
    `img.prop` digests `getProperties()` and this writes `imageProperties`, a different
    store — `command_survey.prop_string`'s own docstring is about the pair.
    """
    label, which = ran
    imp = WindowManager.current_image
    assert recorded(label, "img.prop", which) is None
    if label == "Grays":
        assert imp.get_prop(lut_module.NAME_KEY) is None
    else:
        assert imp.get_prop(lut_module.NAME_KEY) == "fire"


def test_the_name_key_is_not_what_its_field_name_suggests():
    """`LUT.nameKey` is `"CurrentLUT"`, LUT.java:10 — a string a reader would guess wrong.

    Pinned because it is what a saved TIFF carries: a wrong key here would write a
    property ij1 never reads and drop the one it does.
    """
    assert lut_module.NAME_KEY == "CurrentLUT"


# ===========================================================================
# 11. `getLut`, the public static
# ===========================================================================

def test_get_lut_answers_a_built_in_by_any_case():
    """`getBuiltInLut(name.toLowerCase())` — LutLoader.java:28, and the two rewrites.

    This is the door `IJ.getLuts` uses and the one `roi.get_group_color` names; a label
    arrives here as menu text rather than as an argument, so `3-3-2 RGB` has to survive
    the lower-casing and come back.
    """
    for name in ("Fire", "fire", "FIRE"):
        assert np.array_equal(lut_loader.get_lut(name).palette,
                              lut_loader.get_built_in_lut("fire").palette)
    assert np.array_equal(lut_loader.get_lut("3-3-2 RGB").palette,
                          lut_loader.get_built_in_lut("3-3-2 RGB").palette)
    assert lut_loader.get_lut(None) is None


def test_get_lut_tries_the_underscore_spelling_second(monkeypatch, tmp_path):
    """`:31-36` — `name.lut`, then `name.replaceAll(" ","_")+".lut"`.

    The install's own `luts/` carries both shapes (`docs/wayfinder/luts-listing.tsv`:
    `Green Fire Blue.lut` with spaces, `blue_orange_icb.lut` with underscores), so a
    caller holding the drawn *label* needs both spellings tried. Asserted positively —
    only the underscore file exists here — because a test that watched two misses could
    not tell a second attempt from a repeated first one.
    """
    monkeypatch.setattr(lut_loader.ij_module, "get_directory",
                        lambda title: str(tmp_path) + "/")
    fire = lut_loader.get_built_in_lut("fire").palette
    (tmp_path / "Green_Fire_Blue.lut").write_bytes(bytes(Lut(fire).get_bytes()))
    assert np.array_equal(lut_loader.get_lut("Green Fire Blue").palette, fire)


def test_a_missing_lut_file_is_silent_because_noerror_covers_that_arm(monkeypatch):
    """`noerror:` silences the `IOException` arm (`:352`) and **not** `error(path)`.

    Which sounds like a partial silence and is a total one *for a missing file*: a path
    that does not exist has length 0, takes the raw arm, and fails on the open — the
    silenced line. `error(path)` is reachable only for a file that is *there* and
    unparseable. That is what `Roi.getGroupColor`'s *"LUT not found"* handling relies
    on (`roi.get_group_color`), and it is why a wrong `luts` directory produces no log
    line at all rather than two.
    """
    monkeypatch.setattr(lut_loader.ij_module, "get_directory",
                        lambda title: "/no/such/dir/")
    assert lut_loader.get_lut("Green Fire Blue") is None
    assert IJ.logs == []


def test_get_lut_with_no_install_looks_for_a_path_beginning_null(monkeypatch):
    """`IJ.getDir("luts")+name+".lut"` where the directory is null — Java's own concat.

    `ij.get_directory("luts")` answers `None` when `Prefs.imagej_dir` cannot be found
    (`IJ.java:1874`), and Java writes a null reference into a string as the four
    characters `null` rather than throwing. Reproduced because the observable is which
    path the log line names.
    """
    monkeypatch.setattr(lut_loader.ij_module, "get_directory", lambda title: None)
    calls = []
    monkeypatch.setattr(lut_loader, "_file_length",
                        lambda path: calls.append(path) or 0)
    assert lut_loader.get_lut("Fire2") is None
    assert calls == ["nullFire2.lut", "nullFire2.lut"]


def test_open_stream_reads_768_bytes_and_checks_nothing(tmp_path):
    """`open(InputStream)`, LutLoader.java:433-443 — no length test, no interpolation.

    *"Since 1.43t"*, and it is not `openBinaryLut`'s raw arm: a short stream leaves the
    tail of each channel at zero and there is no error path at all. Transcribed with the
    same silence, and this is the test that says the silence is deliberate.
    """
    fire = lut_loader.get_built_in_lut("fire").palette
    path = tmp_path / "fire.lut"
    path.write_bytes(bytes(Lut(fire).get_bytes()))
    assert np.array_equal(lut_loader.open_path(str(path)).palette, fire)
    short = tmp_path / "short.lut"
    short.write_bytes(b"\xff" * 10)
    palette = lut_loader.open_stream(short.open("rb")).palette
    assert palette[:10, 0].all()
    assert not palette[10:, 0].any()
    assert not palette[:, 1].any(), "the second channel got nothing"
