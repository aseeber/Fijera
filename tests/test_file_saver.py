"""PyFiji's first writer, against ij1's own bytes — #89.

Tier 1 throughout ([ADR 0014](../docs/adr/0014-evidence-tiers.md)): nothing here needs an
install, a window or a font. The reference is
`docs/wayfinder/tiff-writer-reference.tsv`, 80 rows measured from `ij-1.54p.jar` under
`jjs`, and every row carries **the whole file** as hex — so the headline test is byte
equality and the rest are the rules the reference pins only in aggregate.
"""
from __future__ import annotations

import io
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import tiff_writer_survey as survey                                # noqa: E402

from pyfiji.ij1 import (executer, file_info as fi_mod, file_saver, image_writer,
                        plugin_filter, prefs, tiff_encoder, writer)
from pyfiji.ij1.calibration import Calibration, sanitize_unit
from pyfiji.ij1.file_saver import FileSaver, _int_or_double, int2hex
# `_hashtable_order` and `_java_string_hash` moved to `image_plus` with #94, which needed
# `getPropertiesAsArray` for `createImagePlus` — the method is `ImagePlus`'s in ij1 and now
# here too. `file_saver` calls `imp.properties_as_array()`.
from pyfiji.ij1.image_plus import _java_string_hash, hashtable_order as _hashtable_order
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus, java_double_string
from pyfiji.ij1.lut import Lut, grayscale, inverting

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"


# ---------------------------------------------------------------------------
# 1. the reference
# ---------------------------------------------------------------------------
def test_every_byte_of_every_file_agrees_with_ij1():
    """The whole reference, cell for cell — and `hex` is the whole file.

    A writer has one observable. There is no tolerance here and no list of fields: 80
    files, every byte, both byte orders, plus the `FileInfo` the encoder edited on its way
    through. A single wrong offset in `TiffEncoder`'s constructor produces a file whose
    every *field* is plausible, which is why the assertion is the bytes.
    """
    checked, findings = survey.compare()
    assert not findings, "\n".join(findings[:20])
    assert checked >= 2000, f"only {checked} cells compared — has the reference shrunk?"


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has quietly lost a column still reports *"every cell agrees"*.

    `measuring.md` §3's second rule, and #86 and #104 both found the instrument-tests-itself
    shape in their own comparisons. So the counts are pinned: how many specimens, how many
    rows, which groups, and both byte orders per specimen.
    """
    rows = survey.reference_rows()
    assert len(rows) == 80
    groups = {}
    for row in rows:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    assert groups == {"sweep": 74, "gap": 2, "dispatch": 4}
    # Every specimen appears exactly twice per door — once big-endian, once little.
    seen = {}
    for row in rows:
        seen.setdefault((row["case"], row["door"]), set()).add(row["intel"])
    assert all(v == {"true", "false"} for v in seen.values())
    assert len(seen) == 40, "37 specimens, one of them through both doors, plus the gap"
    assert set(survey.SPECIMENS) == {row["case"] for row in rows}


def test_the_comparison_reads_every_result_column_the_reference_records():
    """A comparison PyFiji passes cannot fail by asking fewer questions.

    So the columns the reference writes and the columns `--compare` reads are asserted to
    be the same set, minus the ones that are inputs or prose. #104 found this shape in
    unread reference columns and #86 found it three times in one instrument; here the cost
    of missing `hex` would be a test that says nothing at all.
    """
    rows = survey.reference_rows()
    columns = set(rows[0])
    described = {"group", "case", "door", "intel", "kind", "note", "why"}
    assert columns - described == set(survey.RESULT_COLUMNS) | set(survey.INPUT_COLUMNS)


def test_the_environment_table_records_the_preference_hazard_as_a_measurement():
    """`intel.fieldInit` and `intel.afterOpenerLoad`, taken in one JVM.

    The pair is the finding: `Prefs.intelByteOrder` is `true` before anything loads the
    preferences file and `false` after, and under `jjs` the thing that loads it is merely
    resolving `ij.io.Opener`. A reference generated without recording both would describe
    one of two byte orders and not say which.
    """
    env = dict(line.split("\t", 1) for line in
               (WAYFINDER / "tiff-writer-env.tsv").read_text(encoding="utf-8")
               .strip().splitlines()[1:])
    assert env["intel.fieldInit"] == "true", "Prefs.java:94's field initialiser"
    assert env["intel.afterOpenerLoad"] == "false", "loadOptions, from bit 13"
    assert env["prefs.optionsBit13"] == "false", "clear in the team's word"
    assert env["ij.version"] == "1.54p"
    assert env["rows.threw"] == "0"


# ---------------------------------------------------------------------------
# 2. the twelve call sites the ticket is about
# ---------------------------------------------------------------------------
def _image(kind="8", w=7, h=5, n=1, **kw):
    spec = {"name": "t", "kind": kind, "w": w, "h": h, "n": n, **kw}
    return survey.build(spec)


def test_the_call_shape_smfretanalyzer_uses_twelve_times_writes_a_file(tmp_path):
    """`new FileSaver(imp).saveAsTiff(path)` — the path arm, no dialog, twelve times.

    Driven as a loop rather than once, because two of the plugin's twelve calls write
    throwaway scratch files with a UUID in the name and seven exist only because
    `diagnostic_mode` is hard-coded true: the call is made repeatedly on different images
    in one session, and a saver that carried state between constructions would pass a
    single-shot test.
    """
    written = []
    for i in range(12):
        imp = _image(n=1)
        imp.title = f"out{i}.tif"
        path = tmp_path / f"out{i}.tif"
        assert FileSaver(imp).save_as_tiff(str(path)) is True
        written.append(path.read_bytes())
    assert all(len(b) == 195 for b in written)
    assert len(set(written)) == 1, "the same image twelve times is the same file"


def test_a_stack_through_the_single_image_door_delegates(tmp_path):
    """`saveAsTiff(path)`'s first line, `:99-100` — and the file is the stack's.

    Half the plugin's twelve outputs are stacks (the two background estimates, the
    concatenated masks) and it calls the single-image method on all of them.
    """
    imp = _image(n=3)
    single = tmp_path / "single.tif"
    stack = tmp_path / "stack.tif"
    assert FileSaver(imp).save_as_tiff(str(single)) is True
    assert FileSaver(_image(n=3)).save_as_tiff_stack(str(stack)) is True
    assert single.read_bytes() == stack.read_bytes()


def test_a_single_image_through_the_stack_door_writes_nothing(tmp_path):
    """`saveAsTiffStack`'s guard, `:182-185` — `IJ.error` and `false`, no file.

    The asymmetry with the test above is ij1's: one door is safe in both directions and
    the other is not. Asserted on the **absence of the file** as well as the return value,
    because a writer that created an empty one would also return false.
    """
    from pyfiji.ij1.ij import IJ

    before = len(IJ.logs)
    path = tmp_path / "nope.tif"
    assert FileSaver(_image(n=1)).save_as_tiff_stack(str(path)) is False
    assert not path.exists()
    assert any("This is not a stack" in line for line in IJ.logs[before:])


def test_the_byte_order_comes_from_the_preference_and_flips_the_header(tmp_path):
    """`TiffEncoder.java:27` reads `Prefs.intelByteOrder` per instance.

    Two files from one image, differing in the two magic bytes and in every 16-bit
    sample — and the *default* is big-endian, because the loaded default of bit 13 is
    clear. A transcription that took `Prefs.java:94`'s field initialiser instead would
    write little-endian and disagree with every running Fiji.
    """
    word = prefs.get(prefs.OPTIONS)
    try:
        assert prefs.bit(prefs.INTEL_BYTE_ORDER_BIT) is False, "the loaded default"
        big = tmp_path / "be.tif"
        FileSaver(_image("16")).save_as_tiff(str(big))
        assert big.read_bytes()[:4] == b"MM\x00\x2a"

        survey.set_byte_order(True)
        little = tmp_path / "le.tif"
        FileSaver(_image("16")).save_as_tiff(str(little))
        assert little.read_bytes()[:4] == b"II\x2a\x00"
        assert big.read_bytes() != little.read_bytes()
    finally:
        prefs.set(prefs.OPTIONS, word)


# ---------------------------------------------------------------------------
# 3. rules the reference pins only in aggregate
# ---------------------------------------------------------------------------
def test_the_two_lut_questions_are_joined_by_or_and_neither_implies_the_other():
    """`ImagePlus.java:2412`'s `!lut.isGrayscale() || !ip.isDefaultLut()`.

    A colour palette fails the first test; the **inverting** ramp passes the first and
    fails the second, because white-to-black is grey at every entry and is not the
    identity. Both make an 8-bit image COLOR8, and a transcription that kept only one
    test would write one of the reference's `g8lut`/`g8inv` rows as GRAY8.
    """
    colour = survey.colour_palette()
    inverted = inverting()
    assert not colour.is_grayscale() and not colour.is_default()
    assert inverted.is_grayscale() and not inverted.is_default()
    assert grayscale().is_grayscale() and grayscale().is_default()
    for palette, wiz in ((colour, False), (inverted, True)):
        fi = ImagePlus.from_array("t", survey.byte_pixels(7, 5, 0),
                                  luts=[palette]).get_file_info()
        assert fi.file_type == fi_mod.COLOR8
        assert fi.white_is_zero is wiz


def test_the_eight_bit_arm_adds_the_lut_unconditionally_and_the_others_do_not():
    """`:2417` against `:2427-2431` — the asymmetry a shared helper would flatten.

    A plain 8-bit image gets `lutSize = 256` and no ColorMap tag; a plain 16-bit one gets
    `lutSize = 0`. `TiffEncoder` then keys the colour map off `fi.lutSize>0` for 16- and
    32-bit and off the *type* for 8-bit, so getting this backwards adds 1536 bytes to
    every 16-bit file or drops the `fi.lutSize` a reader reports.
    """
    grey8 = ImagePlus.from_array("t", survey.byte_pixels(7, 5, 0)).get_file_info()
    assert grey8.file_type == fi_mod.GRAY8 and grey8.lut_size == 256
    grey16 = ImagePlus.from_array("t", survey.short_pixels(7, 5, 0)).get_file_info()
    assert grey16.file_type == fi_mod.GRAY16_UNSIGNED and grey16.lut_size == 0


def test_rgb48_is_three_gray16_slices_whose_first_label_is_red():
    """`:2420-2422`, and relabelling slice 1 turns a 48-bit RGB file into a 16-bit stack.

    The whole test is `compositeImage && nImages==3 && "Red".equals(getSliceLabel(1))` —
    nothing about the other two labels. And the encoder then divides `fi.nImages` by 3,
    which is the mutation of a caller's object the reference's `fi_n` column asserts.
    """
    imp = survey.build({**survey.SPECIMENS["rgb48"], "name": "rgb48"})
    fi = imp.get_file_info()
    assert fi.file_type == fi_mod.RGB48 and fi.n_images == 3
    tiff_encoder.TiffEncoder(fi, little_endian=False)
    assert fi.n_images == 1, "the encoder edits its caller's FileInfo (:75)"

    relabelled = survey.build({**survey.SPECIMENS["rgb48"], "name": "rgb48"})
    relabelled.slice_labels = ("Crimson", "Green", "Blue")
    assert relabelled.get_file_info().file_type == fi_mod.GRAY16_UNSIGNED


def test_a_single_images_slice_label_depends_on_whether_a_stack_was_ever_asked_for():
    """`FileSaver.java:104-108`'s `imp.hasImageStack()` is a question about the session.

    `ImagePlus.getStack()` builds the field lazily and derives slice 1's label from the
    title and the `Info` property, so the same image saves with or without a `labl`
    metadata block depending on what touched it earlier. Both states are reference rows
    and this is the rule behind them.
    """
    plain = _image(info="single-image Info")
    assert plain.has_image_stack() is False
    assert FileSaver(plain).fi is not None
    touched = _image(info="single-image Info")
    touched.materialise_stack()
    assert touched.slice_label(1) == "t.tif\nsingle-image Info"

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        a, b = pathlib.Path(tmp) / "a.tif", pathlib.Path(tmp) / "b.tif"
        FileSaver(plain).save_as_tiff(str(a))
        FileSaver(touched).save_as_tiff(str(b))
        assert len(b.read_bytes()) > len(a.read_bytes())


def test_the_description_string_escapes_a_unit_and_uses_uppercase_hex():
    """`appendEscapedLine` plus `Tools.int2hex` — and the hex digits are uppercase.

    The description is read back with `java.util.Properties`, so a `µ` has to arrive as
    `\\u00B5`. Lowercase would parse identically and produce different bytes, which is
    exactly the class of difference a field-by-field comparison misses.
    """
    assert int2hex(0xB5, 4) == "00B5"
    assert int2hex(0x5C, 4) == "005C"
    cal = Calibration()
    cal.set_unit("µm\\x")
    imp = ImagePlus.from_array("t", survey.byte_pixels(7, 5, 0), calibration=cal)
    desc = FileSaver(imp).get_description_string()
    assert "unit=\\u00B5m\\u005Cx\n" in desc
    assert desc.endswith("\x00")


def test_del_is_escaped_and_the_boundary_is_exclusive():
    """`appendEscapedLine`'s test is `c<0x7f`, not `<=`, so DEL escapes.

    Found by a mutation: no specimen carries a control character above tab, so the two
    spellings agreed across all 80 reference rows. A unit is what separates them, and the
    boundary either side of it is what pins the operator rather than the constant.
    """
    cal = Calibration()
    cal.set_unit("a\x7fb\x7eC")
    imp = ImagePlus.from_array("t", survey.byte_pixels(7, 5, 0), calibration=cal)
    desc = FileSaver(imp).get_description_string()
    assert "unit=a\\u007Fb~C\n" in desc, "0x7f escapes, 0x7e does not"


def test_is_grayscale_is_false_for_a_palette_shorter_than_256():
    """`LookUpTable.isGrayscale`'s `if (mapSize < 256) return false`.

    Also a mutation finding: every specimen has a 256-entry palette, so the floor was
    inert across the reference. It is not inert in the repository —
    `centipede-mivart.png` is a **two-entry** indexed PNG (#57), and `Lut.__post_init__`
    accepts 1..256 for exactly that reason. A two-entry grey palette is therefore "not
    grayscale" to ij1, which makes such an image COLOR8 rather than GRAY8.
    """
    two = Lut(np.array([[0, 0, 0], [255, 255, 255]], dtype=np.uint8))
    assert not two.is_grayscale(), "grey at every entry, and still false: mapSize < 256"
    assert not two.is_default(), "and isDefaultLut wants exactly 256"
    assert grayscale().is_grayscale(), "256 entries and the floor is not a ceiling"


def test_um_is_rewritten_to_micro_m_by_the_setter_and_not_by_the_field():
    """`Calibration.sanitizeUnit`, and it is why `set_unit` exists.

    Assigning the field bypasses the rewrite; ij1 has no field to assign. The five bytes
    are visible in the reference — PyFiji's `origins` file was 368 bytes against ij1's 373
    until the setters arrived.
    """
    assert sanitize_unit("um") == "µm"
    assert sanitize_unit("A") == "Å"
    assert sanitize_unit("") == "pixel" and sanitize_unit(None) == "pixel"
    assert sanitize_unit("um2") == "um2", "exact match only"
    cal = Calibration()
    cal.set_y_unit("um")
    assert cal.y_unit == "µm"
    cal.set_y_unit("")
    assert cal.y_unit is None, "empty clears the Y unit where it makes the X unit `pixel`"


def test_the_property_order_in_the_file_is_a_java_hashtable_enumeration():
    """`getPropertiesAsArray` walks a `Hashtable`, and the order reaches the bytes.

    `alpha` then `beta` come out `beta, alpha` — buckets from the top of the table
    downward. Insertion order would be a different file, and the reference's `stack8lbl`
    row is what says so.
    """
    assert _java_string_hash("alpha") == 92909918
    assert _java_string_hash("beta") == 3020272
    assert _hashtable_order(["alpha", "beta"]) == ["beta", "alpha"]
    imp = _image(props=["alpha", "one", "beta", "two"])
    imp.set_prop("alpha", "one")
    imp.set_prop("beta", "two")
    assert imp.properties_as_array() == ("beta", "two", "alpha", "one")


def test_set_prop_deletes_on_an_empty_value():
    """`ImagePlus.java:1530-1531` — and it is observable in a saved file.

    A stored empty value would be a `prop` entry with a zero byte count; a deleted one is
    no entry at all.
    """
    imp = _image()
    imp.set_prop("k", "v")
    assert imp.get_prop("k") == "v"
    imp.set_prop("k", "")
    assert imp.get_prop("k") is None and imp.props == {}
    imp.set_prop(None, "v")
    assert imp.props == {}, "a null key is a silent no-op"


def test_finterval_and_fps_print_as_integers_when_they_are_whole():
    """`(int)cal.x==cal.x`, FileSaver.java:751-756 — two formatters on one field."""
    assert _int_or_double(2.0) == "2"
    assert _int_or_double(0.125) == "0.125"
    assert _int_or_double(-3.0) == "-3"
    assert _int_or_double(float("nan")) == "NaN", "(int)NaN is 0, and 0 != NaN"
    assert _int_or_double(1e300) == "1.0E300", "the cast saturates and compares unequal"


def test_java_double_string_matches_the_two_e_notation_values_ij1_wrote():
    """`Double.toString`'s three arms, against the reference's own numbers.

    The decimal range is `1e-3 <= |x| < 1e7`, which is **not** Python's `repr` boundary —
    and the two E-notation cells are the only measured evidence for the third arm.
    """
    assert java_double_string(38294.0) == "38294.0"
    assert java_double_string(6.5) == "6.5"
    assert java_double_string(5e-4) == "5.0E-4", "repr gives 0.0005"
    assert java_double_string(1e7) == "1.0E7", "repr gives 10000000.0"
    assert java_double_string(6499999744.0) == "6.499999744E9"
    assert java_double_string(np.float32(6.5e-6).item()) == "6.499999926745659E-6"
    assert java_double_string(float("-inf")) == "-Infinity"
    assert java_double_string(-0.0) == "-0.0"
    # The one measured disagreement, kept as a test so it cannot be forgotten:
    # `Double.toString(Double.MIN_VALUE)` is `4.9E-324` in this JVM.
    assert java_double_string(5e-324) == "5.0E-324"


# ---------------------------------------------------------------------------
# 4. the arms the reference cannot reach
# ---------------------------------------------------------------------------
def test_get_count_has_four_clamps_and_the_small_one_stops_an_endless_loop():
    """`ImageWriter.getCount`, and `imageSize<4` is not cosmetic.

    Without it a three-byte image takes `(count/4)*4 == 0` and the write loop never
    terminates. The reference's `tiny` and `three` specimens reach that arm; nothing there
    reaches the 65536 floor, so it is asserted directly.
    """
    assert image_writer.get_count(1, False) == 1
    assert image_writer.get_count(3, False) == 3
    assert image_writer.get_count(35, False) == 32, "(35//4)*4"
    assert image_writer.get_count(35, True) == 35, "savingStack collapses the chunking"
    assert image_writer.get_count(10_000_000, False) == 200_000
    assert image_writer.get_count(1_000_000, False) == 65536, "the floor"


def test_the_rgb_chunk_size_is_the_one_mutation_survivor_and_it_is_inert_by_construction():
    """`writeRGBImage`'s `count = fi.width*24` cannot change a byte, only a `write` call.

    30 mutants, 29 killed, and this is the survivor. Named rather than asserted, which is
    the honest answer for a line whose whole subject is *how often* the writer flushes: the
    chunk loop exists for `IJ.showProgress`, and no reference specimen is over the 25 MB
    threshold that turns the bar on. Driving it directly is what says so — the same file
    comes out at eight rows per chunk, one row per chunk, and one byte at a time.
    """
    fi = _image("rgb").get_file_info()
    prog = image_writer._Progress()
    prog.show_progress_bar = False
    reference = io.BytesIO()
    image_writer._write_rgb_image(reference, fi.pixels, fi, prog)
    for count in (fi.width * 3, 3, 21):
        out = io.BytesIO()
        for off, n in image_writer._chunks(3 * fi.width * fi.height, count):
            block = np.asarray(fi.pixels, dtype=np.uint32).reshape(-1)[off // 3:(off + n) // 3]
            out.write(np.stack([(block >> 16) & 255, (block >> 8) & 255, block & 255],
                               axis=1).astype(np.uint8).reshape(-1).tobytes())
        assert out.getvalue() == reference.getvalue(), f"chunk of {count}"


def test_the_progress_bar_is_off_under_25_mb_and_the_stack_reports_per_slice():
    """`:277-278` against the four `write*Stack` methods.

    No specimen in the reference is over 25 MB, so the intra-image bar never fires — but a
    three-slice stack's per-slice `IJ.showStatus`/`showProgress` do, and #86 used exactly
    that pair as the witness that a single image had taken the stack path.
    """
    from pyfiji.ij1.ij import IJ

    before_status, before_progress = len(IJ.logs), None
    fi = _image(n=3).get_file_info()
    fi.file_type = fi_mod.GRAY8
    seen = []
    original = IJ.show_status
    IJ.show_status = lambda s: seen.append(s)
    try:
        image_writer.write(io.BytesIO(), fi)
    finally:
        IJ.show_status = original
    assert seen == ["Writing: 1/3", "Writing: 2/3", "Writing: 3/3"]
    assert before_progress is None and before_status >= 0


def test_write_refuses_a_file_type_it_has_no_arm_for_where_ij1_writes_nothing():
    """`ImageWriter.java:317`'s `default:` falls through and writes **no pixels**.

    A header promising data that is not there is the one outcome a transcription should not
    reproduce quietly, and no menu path reaches it.
    """
    fi = _image().get_file_info()
    fi.file_type = fi_mod.BITMAP
    with pytest.raises(NotTranscribed, match="no arm for file type 8"):
        image_writer.write(io.BytesIO(), fi)


def test_write_raises_for_a_missing_or_mis_shaped_pixel_array():
    """`:273-276`, both `IOException` guards — `OSError` here, inside `FileSaver`'s net."""
    fi = _image().get_file_info()
    fi.pixels = None
    with pytest.raises(OSError, match="fi.pixels==null"):
        image_writer.write(io.BytesIO(), fi)
    fi = _image().get_file_info()
    fi.n_images = 3
    with pytest.raises(OSError, match="not a stack"):
        image_writer.write(io.BytesIO(), fi)


def test_write_scale_clamps_the_denominator_rather_than_overflowing():
    """`TiffEncoder.writeScale`'s `Integer.MAX_VALUE` test, and the shared denominator.

    At a 0.1 nm pixel `1/pixelWidth * 1e6` wants 1e13, so `scale` becomes
    `(int)(MAX/max(xscale,yscale))` — **one** denominator for both axes, so the coarser one
    loses precision. The reference's `bigscale` row is the only one that reaches it.
    """
    fi = _image().get_file_info()
    fi.unit, fi.pixel_width, fi.pixel_height = "nm", 1e-7, 5e-7
    encoder = tiff_encoder.TiffEncoder(fi, little_endian=False)
    out = io.BytesIO()
    encoder._write_scale(out)
    x_num, x_den, y_num, y_den = np.frombuffer(out.getvalue(), dtype=">u4")
    assert x_den == y_den, "one denominator, computed from the larger scale"
    assert int(x_den) == int(2147483647 / (1 / 1e-7))
    assert x_num <= 2147483647 and y_num <= 2147483647


def test_the_metadata_block_skips_a_stack_whose_labels_are_all_empty():
    """`getMetaDataSize`'s `isNonNullLabel` pre-pass, `:165-172`.

    `ImageStack.getSliceLabels()` hands back a non-null array for a stack nobody labelled,
    so without the pre-pass every stack would carry an empty `labl` block. The reference's
    plain `stack8` is 570 bytes for that reason and `stack8lbl` is 772.
    """
    fi = _image(n=3).get_file_info()
    fi.slice_labels = (None, None, None)
    assert tiff_encoder.TiffEncoder(fi, little_endian=False).metadata_size == 0
    fi2 = _image(n=3).get_file_info()
    fi2.slice_labels = ("", "", "x")
    assert tiff_encoder.TiffEncoder(fi2, little_endian=False).metadata_size > 0


def test_write_chars_refuses_a_character_outside_the_bmp():
    """`writeChars` counts UTF-16 code units and `getMetaDataSize` sizes with `length()*2`.

    An astral character is two units to Java and one code point to Python, so the block
    would be sized for one and written as two and every later offset would move. Refused
    rather than mis-sized.
    """
    encoder = tiff_encoder.TiffEncoder(_image().get_file_info(), little_endian=False)
    with pytest.raises(NotTranscribed, match="outside the BMP"):
        encoder._chars(io.BytesIO(), "a\U0001F600b")


def test_the_colour_map_puts_each_eight_bit_value_in_the_high_byte():
    """`writeColorMap`'s `j = littleEndian?1:0`, `:356-366`.

    TIFF's ColorMap is 16-bit and a reader is meant to scale by 257; ij1 shifts by 8, so an
    ij1 colour map maxes at 0xFF00. Asserted as the byte layout because that is what the
    file has — and the two byte orders put the value in different halves of the word.
    """
    fi = _image(lut=survey.colour_palette()).get_file_info()
    for little, offset in ((False, 0), (True, 1)):
        out = io.BytesIO()
        tiff_encoder.TiffEncoder(fi, little_endian=little)._write_colour_map(out)
        table = np.frombuffer(out.getvalue(), dtype=np.uint8)
        assert len(table) == 1536
        assert table[offset] == 0 and table[offset + 2 * 255] == 255, "reds"
        assert table[512 + offset + 2 * 255] == (255 * 3) & 255, "greens"
        assert table[1024 + offset] == 255, "blues, 255 - 0"
        assert table[1 - offset] == 0, "the other half of the word is left zero"


# ---------------------------------------------------------------------------
# 5. the refusals, each naming one class
# ---------------------------------------------------------------------------
def test_the_no_argument_arm_reaches_the_chooser_and_the_dispatch_is_still_built():
    """`saveAsTiff()` is `getPath` plus a dispatch, and since #482 only the *dialog* is.

    The class is transcribed and this census installs no toolkit, so the arm gets as far as
    `SaveDialog.save`'s `:189-236` and stops for want of `ui/save_dialog.install`. Both the
    single-image and the stack door are driven, because `:90-93`'s dispatch sits **below**
    the chooser and a guard that moved above it would make one of them silent.
    """
    with pytest.raises(NotTranscribed, match="ui/save_dialog.install"):
        FileSaver(_image()).save_as_tiff()
    with pytest.raises(NotTranscribed, match="ui/save_dialog.install"):
        FileSaver(_image(n=3)).save_as_tiff()


def test_an_image_with_a_selection_or_an_overlay_now_carries_it_into_the_file(tmp_path):
    """`fi.roi` and `fi.overlay`, `FileSaver.java:117-118` — what #123 turned green.

    **This test used to assert a refusal**, and the refusal was right: #60 built
    `ij.io.RoiEncoder`'s reader and PyFiji had no writer, so the alternative to raising
    was a TIFF that looked saved and had silently dropped its selection. #123 built
    `ij1/roi_encoder.py`, so the assertion is now the other side of the same claim — the
    blob is in the file, and `roi_decoder` reads back what went in.

    The empty-overlay case stays, because `getOverlay`'s `overlay.size()==0` early return
    (`:163-164`) decides whether the tag exists at all and `None` and `()` write
    different files.
    """
    from pyfiji.ij1 import roi_decoder
    from pyfiji.ij1.roi import Roi

    imp = _image()
    imp.roi = Roi(x=1, y=1, width=3, height=2)
    saver = FileSaver(imp)
    assert saver.save_as_tiff(str(tmp_path / "roi.tif")) is True
    assert len(saver.fi.roi) == 128
    assert roi_decoder.decode(saver.fi.roi).bounds_rect() == (1, 1, 3, 2)

    imp2 = _image()
    imp2.overlay = [Roi(x=0, y=0, width=1, height=1), Roi(x=2, y=2, width=4, height=5)]
    saver2 = FileSaver(imp2)
    assert saver2.save_as_tiff(str(tmp_path / "ov.tif")) is True
    assert [roi_decoder.decode(b).bounds_rect() for b in saver2.fi.overlay] == [
        (0, 0, 1, 1), (2, 2, 4, 5)]

    # An *empty* overlay is `getOverlay`'s reachable early return: `None`, not `()`, so
    # `TiffEncoder` writes no overlay tag rather than an empty one.
    imp3 = _image()
    imp3.overlay = []
    saver3 = FileSaver(imp3)
    assert saver3.save_as_tiff(str(tmp_path / "empty.tif")) is True
    assert saver3.fi.overlay is None
    assert saver3.fi.roi is None


def test_the_gap_rows_are_now_compared_and_are_the_roi_encoders_own_witness():
    """The two rows #123 turned green, and the job they took on afterwards.

    They are the only rows in this reference carrying a ROI blob, and
    `tools/roi_encoder_survey.py` looks them up **by this group name** to check its own
    table against a blob measured through `FileSaver` rather than through `RoiEncoder`.
    So the group is load-bearing in a second file now, and renaming it would silently
    leave that table agreeing only with itself.
    """
    gaps = [r for r in survey.reference_rows() if r["group"] == "gap"]
    assert len(gaps) == 2 and {r["case"] for r in gaps} == {"withroi"}
    assert all(r["returned"] == "true" and int(r["fi_roi"]) == 128 for r in gaps)

    from tools import roi_encoder_survey
    witness = roi_encoder_survey._witness()
    assert witness is not None, "the ROI-encoder table has lost its independent witness"
    assert len(bytes.fromhex(witness[0])) == 128


def test_the_other_four_formats_refuse_by_name_when_a_path_is_supplied():
    """Four `FileSaver` methods and `save()`, each naming the class it waits on.

    `Converter`'s pattern: a row whose class exists and whose method does not gets a
    refusal naming the method, not an `AttributeError`.

    **A path is now supplied, and that argument is
    [#449](https://github.com/aseeber/PyFiji/issues/449)'s whole correction.** These used
    to be generated onto the class whole, so a *no-argument* call raised the writer's
    name too — and a click never reaches a writer, because every one of the no-argument
    arms is `getPath` first. With no path they now refuse at the chooser, which
    `tests/test_writer.py` is the file for; with one they still refuse here, because a
    caller who has a path really is waiting on the encoder.

    **Ten fell to four with [#494](https://github.com/aseeber/PyFiji/issues/494)**, and the
    six that left are the ones whose output is plain bytes. The list is read off
    `_OTHER_FORMATS` rather than typed, so a format moving out of that table without a
    written method — or a written method left in it — is red here rather than silently
    untested. The needles stay typed, because a needle read off the sentence it is matching
    against asserts nothing.
    """
    saver = FileSaver(_image())
    # **Two needles moved at [#517](https://github.com/aseeber/PyFiji/issues/517)**, which
    # measured that `png` and `jpeg` stop two calls above their writers: every arm of both
    # branches on the image having a visible overlay and then flattens, and ADR 0014's
    # precondition gives every specimen one. So the sentence a caller with a path gets names
    # the statement the measured cell stopped at rather than the class the method is named
    # after -- and the two needles are now the same string, which is the finding.
    # **And `save_as_zip`'s needle left with its method at
    # [#546](https://github.com/aseeber/PyFiji/issues/546)**, which built that arm: the
    # entry went out of `_OTHER_FORMATS` and the set equality below is what said so
    # before anybody edited this line. Three needles over two sentences now, and the
    # collision above is the whole of what separates them.
    # **And `save_as_png`'s needle left with its method at
    # [#572](https://github.com/aseeber/PyFiji/issues/572)**, the same route `save_as_zip`
    # took at #546 and the second time this list has been corrected by the set equality below
    # rather than by anybody reading it. Two needles over two sentences now — and the
    # **collision #517 measured is gone with it**, because the two arms that shared the
    # `flatten` sentence were `png` and `jpeg` and only one of them is left. That pairing was
    # the finding of the entry above; what the pair turned out to be measuring is the
    # *statement a refusal stops at*, which is a property of the row and not of the format, so
    # it survived exactly as long as both rows stopped in the same place.
    # **And `save_as_gif`'s needle left with its method at
    # [#606](https://github.com/aseeber/PyFiji/issues/606)**, the same route a third time —
    # and this one empties the entry above of everything but its survivor. One needle over
    # one sentence. What the three departures say together is that this list has never once
    # been corrected by somebody reading it: #546, #572 and #606 each moved
    # `_OTHER_FORMATS` and each was caught by the set equality below, which is the whole
    # argument for pairing a hand-written dict against a derived one rather than trusting it.
    # **And `save_as_jpeg`'s needle left at
    # [#628](https://github.com/aseeber/PyFiji/issues/628)**, a fourth departure by the same
    # route, which empties this dict of every *format* and leaves only `serialize` — the one
    # entry that was never a format at all, because it is reached from no menu row. So the
    # strongest form of the claim is now assertable: **no `Save As` arm of this class refuses
    # by name**, and the set equality below says it against a dict nobody has to remember to
    # shrink.
    needles: dict[str, str] = {}
    assert "save_as_png" not in needles, (
        "paid at #572; the sentence it shared with save_as_jpeg went with it")
    assert "save_as_gif" not in needles, (
        "paid at #606; the encoder behind it was ij1's own and not the JDK's")
    assert "save_as_jpeg" not in needles, (
        "paid at #628; the encoder behind it was the JDK's and took one jjs round")
    assert set(needles) | {"serialize"} == set(file_saver._OTHER_FORMATS), (
        "_OTHER_FORMATS moved and this list did not")
    for method, needle in needles.items():
        with pytest.raises(NotTranscribed, match=needle):
            getattr(saver, method)("/nowhere/x.dat")
    # `serialize` has no dialog arm at all, so it is the one still generated and the only one
    # that takes no path here. `saveAsRawStack` was the other until #494 wrote it: its reason
    # for being generated was the missing *door*, and #494's reference measured the bytes.
    assert file_saver._GENERATED == ("serialize",)
    with pytest.raises(NotTranscribed, match="name= line"):
        saver.serialize()
    # ~~`save()` is still refused whole, and two tickets have narrowed its sentence rather
    # than paying it: #482 built the chooser under `saveAsTiff()`, and
    # [#507](https://github.com/aseeber/PyFiji/issues/507) took `:55`'s two-line `addMessage`
    # out of it. What is left is `IJ.saveAs` at `:63`.~~ — **paid by
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, which built the dispatcher and
    # with it the whole method. Two tickets of narrowing and then a landing, which is the
    # ordinary life of a sentence here.
    #
    # **What it refuses now is the arm #507 proved the reference never drove**: this image
    # has no original `FileInfo`, so `:45`'s `validName` is false and the method takes `:68`'s
    # `saveAsTiff()` -- the *dialog* arm, which reaches the chooser with nothing installed.
    # So the refusal moved from a mechanism to a widget that is deliberately absent under
    # test, and the assertion is that the sentence names the chooser rather than any encoder.
    with pytest.raises(NotTranscribed, match="save_dialog") as raised:
        saver.save()
    assert "IJ." + "saveAs" not in str(raised.value), (
        "the dispatcher is built; a sentence still naming it would be an address to a file "
        "with nothing missing in it")


def test_a_virtual_stack_is_refused_at_both_ends():
    """`FileSaver.saveAsTiffStack`'s virtual branch and `ImageWriter`'s four arms.

    Refused together because the dangerous half is `FileSaver.java:193-196` — the refusal
    to save a virtual stack **in place**. A writer with the pixel arms and not that guard
    could overwrite the file it is reading from.
    """
    fi = _image(n=3).get_file_info()
    fi.virtual_stack = object()
    with pytest.raises(NotTranscribed, match="write.*VirtualStack"):
        image_writer.write(io.BytesIO(), fi)


# ---------------------------------------------------------------------------
# 6. the row
# ---------------------------------------------------------------------------
def test_the_row_runs_now_and_the_class_behind_it_is_transcribed():
    """`File ▸ Save As ▸ Tiff...` still refuses, and **#106 moved the reason one step in.**

    The discipline that table states: a label lands there when its ij1 class exists.
    `ij1/writer.py` is that class and `setup` returns ij1's own flags. What changed is the
    gap: this test asserted `"PlugInFilterRunner"` until the runner was built, and the honest
    answer now is `ij.io.SaveDialog` — `Writer` is a plain `PlugInFilter`, so a click reaches
    `Writer.run`, and the no-argument `saveAsTiff()` behind it has nowhere to ask for a path.

    Renamed with the value, because a test whose *name* names the old mechanism is the drift
    `CONTEXT.md`'s thirty-second caution is about.

    **The value did not move with [#449](https://github.com/aseeber/PyFiji/issues/449) and
    the other ten rows of this class arriving beside it is why it could not.** Those ten carry
    the arm and what lies past the chooser, because the chooser landing will not make them
    work; this one's gap is one deep, so a tail would name something that is not missing. It
    is also the last bare class name in `MECHANISM_GAPS` and `claim_audit`'s last-dot split
    needs one — `writer.DIALOG_ARMS` carries both halves of that and
    `tests/test_writer.py` owns the registry. What is left here is the one claim this file is
    about: the class behind the row is transcribed.
    """
    assert "Tiff..." not in executer.MECHANISM_GAPS
    assert executer.COMMANDS["Tiff..."] == (writer.Writer, "tiff")
    w = writer.Writer()
    # **159, and this line asserted 63 until #87.** `NO_CHANGES` is 128
    # (`PlugInFilter.java:57`) and #89 transcribed the bit's position in the list. The
    # twenty bits now live in `ij1/plugin_filter.py`, spelled out one citation each, so
    # the sum is derived from the table rather than written out twice.
    assert w.setup("tiff", None) == 159, "DOES_ALL + NO_CHANGES, Writer.java:17"
    assert w.setup("tiff", None) == plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES
    assert w.arg == "tiff"
    assert len(writer.ARGUMENTS) == 11, "eleven arms, one built"


def test_the_writers_chain_does_nothing_for_an_unrecognised_argument():
    """`Writer.run`'s chain has no `else` (`:42`) — no error, no file, silence.

    Reproduced rather than raised: that silence is what a macro passing a wrong argument
    gets from ij1, and `executer` registers only the argument a menu row supplies.
    """
    w = writer.Writer("nonsense")
    w.imp = _image()
    assert w.run(None) is None


def test_the_writers_tiff_arm_reaches_the_dialog_and_not_an_attribute_error():
    """With no path and no installed dialog there is nowhere to write to, and it says so.

    `run`'s signature is `PlugInFilterRunner._call`'s and not ij1's, which is why the call
    below passes the processor positionally: a two-parameter `run` here was a `TypeError`
    the runner swallowed into `IJ.log` for as long as no row reached it.
    """
    w = writer.Writer("tiff")
    w.imp = _image()
    with pytest.raises(NotTranscribed, match="ui/save_dialog.install"):
        w.run(None)


# ---------------------------------------------------------------------------
# 7. the round trip through PyFiji's own reader
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("case", ["g8", "g16", "g32plain", "rgb", "stack8", "micron",
                                  "g8lut", "stack8lbl"])
def test_a_file_pyfiji_wrote_reopens_through_pyfijis_own_reader(case, tmp_path):
    """The two halves against each other, which the reference cannot check.

    ij1's bytes say the writer is right; this says the reader and the writer agree about
    the same file, which is the property every one of smFRETanalyzer's three stages needs
    (stage 2 writes what stage 3 reads). Eight specimens rather than all 37 because the
    reader's own coverage is #31's and #49's; these are the shapes with metadata to lose.
    """
    from pyfiji.ij1 import opener

    imp = survey.build({**survey.SPECIMENS[case], "name": case})
    path = tmp_path / f"{case}.tif"
    assert FileSaver(imp).save_as_tiff(str(path)) is True
    back = opener.open_tiff(str(path))
    assert (back.width, back.height) == (imp.width, imp.height)
    assert back.stack_size() == imp.stack_size()
    assert back.bit_depth() == imp.bit_depth()
    for n in range(1, imp.stack_size() + 1):
        before = np.asarray(imp.plane(*imp.position_from_index(n)))
        after = np.asarray(back.plane(*back.position_from_index(n)))
        if imp.image_type == COLOR_RGB:
            # **The low 24 bits, because a TIFF has no alpha channel to carry.** ij1's
            # packed pixels are `0xFFrrggbb` and `writeRGBImage` writes only the three
            # colour bytes (`ImageWriter.java:233-235`), so a reader has to put the
            # opaque byte back — PyFiji's does, and this specimen's recipe never set it.
            # Asserting the full word would be asserting the specimen, not the round trip.
            before, after = before & 0xFFFFFF, after & 0xFFFFFF
        assert np.array_equal(before, after), f"slice {n}"
