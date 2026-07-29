"""#55: one row against a 6118-line class — and 5129 of those lines are a table.

`Cardio (RGB DICOM)` is the whole of `File ▸ Open Samples`' DICOM surface. #51 established
that by opening the two `.dcm.zip` archives instead of reading their names: the other one
holds `ct.dcm.tif`, a big-endian TIFF, and never reaches `ij.plugin.DICOM` at all.

WHAT THE RATIO ACTUALLY IS
==========================
#55 opened with *"one row, against 6118 lines"* — *"the worst evidence-per-line in the
whole submenu"*. Counted rather than quoted, **`DicomDictionary.dict` is lines 989-6117**:
5129 of the 6118 are a **data table**, extracted verbatim as
`ij1/dicom_dictionary.txt` and checked by `tools/dicom_dictionary.py --check`. What is left
is a 978-line decoder, and the row reaches a bounded part of that. So the ratio the ticket
warns about is real and it is about a table, which is the cheapest 84% of a class anybody
will ever transcribe.

THE TWO DIGESTS ARE ONE STRING, TWICE
=====================================
The row's cell carries `img.prop=1:601e0cf6` and `img.labels=822aed5a`, and **both are
digests over `getDicomInfo()`'s output** — the second one prefixed with the title, because
`ImagePlus.getStack` labels a one-slice stack `getTitle()+"\\n"+info` when there is no
`Slice_Label` prop and the comment on that line is literally `// DICOM metadata`
(`ImagePlus.java:1776-1780`). So the tag walk is asserted twice over by two independently
recorded values, and a walk that got one tag's name or value wrong fails both.

`ct.dcm.tif` is a third, unplanned witness to the *format*: it is a TIFF ImageJ saved
**after** opening `ct.dcm`, so its `Info` header is ij1's own `getDicomInfo()` output for a
16-bit monochrome study, and PyFiji already reproduced its digest before this ticket
existed. That is where the two-space `gggg,eeee  ` prefix comes from — `tag2hex` fills a
`char[11]` and never assigns index 10, so every line carries a NUL that
`getDicomInfo` scrubs to a space (`DICOM.java:929-943`, `:762-763`). It is a witness and
not an assertion target: ImageJ 1.48j wrote it, and pinning 1.54p's output against it would
be pinning the wrong version.

WHAT `img.dmax=254` SETTLES
==========================
ADR 0012 established that an RGB image's display range is a fixed `0..255`, from
`ColorProcessor.java:18`'s field initialiser with no `findMinAndMax` behind it. This row
records `0..254`, and §2 below is the resolution: the ADR is right about the *fallback* and
wrong about *fixed*. `ColorProcessor.setMinAndMax` exists (`:161-186`), `DICOM.run` calls it
from the Window Center and Window Width tags (`:144-154`), and it does two things nothing
else in PyFiji had met — it **truncates** its doubles with `(int)` where every other
processor rounds, and it **rewrites the pixels** through a 256-entry table.

`254` is the truncation's own witness: the doubles are `-0.5` and `254.5`, and
`Math.round` would have given `0` and `255`.
"""
from __future__ import annotations

import hashlib
import pathlib
import sys
import zipfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import dicom_dictionary as dd                                        # noqa: E402

from pyfiji.ij1 import color_processor, dicom, executer              # noqa: E402
from pyfiji.ij1 import image_plus, url_opener                        # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

CARDIO = "Cardio (RGB DICOM)"
CT = "CT (16-bit DICOM)"

ROWS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, made automatic for this file — see that fixture."""


@pytest.fixture(scope="session")
def cardio_bytes(cached_sample):
    """`Cardio.dcm` out of the cached archive. Fails by name if the sample is missing."""
    global _CARDIO_PATH
    _CARDIO_PATH = cached_sample(CARDIO)
    with zipfile.ZipFile(_CARDIO_PATH) as z:
        return z.read("Cardio.dcm")


_CARDIO_PATH = None


def _sample_path(label):
    """The cached archive's path, for a test that wants the zip rather than the entry."""
    import samples_survey as ss
    rows = {r["label"]: r for r in ss.read_digests()}
    return ss.SAMPLES / rows[label]["file"]


def _cell(label, which="a"):
    """One row's recorded after-side cell as `{key: value}`."""
    return dict(cs.cell_keys(ROWS[label]["after_a" if which == "a" else "after_b"]))


def _opened(label, which, tmp_path):
    """The precondition, then the row. Returns the image it left in front."""
    cs.precondition(which, tmp_path / which)
    executer.run(label)
    return WindowManager.current_image


# ---------------------------------------------------------------------------
# 1. The ticket: one row, both whole cells
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("which", ["a", "b"])
def test_the_whole_cell_matches_fijis_own(which, tmp_path, cardio_bytes):
    """**The ticket.** Every key of the row's cell, byte for byte, in the reference's order.

    Same bar as #49 and #50: the whole observable string and not a subset, with
    `command_survey.observable` raising `Unmeasured` for anything it cannot produce, so a
    key PyFiji has not built fails by name instead of being quietly dropped.
    """
    cell = ROWS[CARDIO]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert len(keys) == 23, keys
    _opened(CARDIO, which, tmp_path)
    assert cs.observable(keys) == cell


def test_every_key_of_the_cell_is_one_the_serialiser_produces():
    """The precondition for the test above — that nothing raises `Unmeasured`."""
    for column in ("after_a", "after_b"):
        keys = {key for key, _ in cs.cell_keys(ROWS[CARDIO][column])}
        assert keys <= cs.PRODUCED, sorted(keys - cs.PRODUCED)


def test_both_recorded_cells_are_identical_which_is_fijis_property_not_ours():
    """The tier, read off the reference and never derived from PyFiji."""
    row = ROWS[CARDIO]
    assert row["tier"] == "invariant"
    assert row["after_a"] == row["after_b"]
    assert row["outcome_a"] == row["outcome_b"] == "OK"


def test_the_row_no_longer_names_a_missing_decoder():
    """`executer.OPEN_SAMPLES_GAPS` loses its DICOM entry, and the count moves with it."""
    assert CARDIO not in executer.OPEN_SAMPLES_GAPS
    assert "DICOM" not in " ".join(executer.OPEN_SAMPLES_GAPS.values())


# ---------------------------------------------------------------------------
# 2. `img.dmax=254` against ADR 0012's fixed `0..255`
# ---------------------------------------------------------------------------
# The ticket asked for this before anything was written, and it is cheap: one of the two
# documents is wrong. Both are, slightly — the ADR overreached from "no autoscale" to
# "fixed", and the row is the specimen that separates a truncation from a rounding.

def test_an_rgb_images_range_is_a_fallback_and_not_a_fixed_value(cardio_bytes):
    """ADR 0012's `0..255` is what an **unset** RGB range falls back to, and no more.

    `ColorProcessor.java:18` is `protected int min=0, max=255` with no `findMinAndMax`
    behind it, so nothing in the *reader* moves it — which is all the ADR measured, because
    nothing could open an RGB file with a window/level before. `setMinAndMax` (`:161-186`)
    stores what it is given like any other processor.
    """
    imp = dicom.open_dicom(cardio_bytes, "Cardio.dcm")
    assert imp.image_type == image_plus.COLOR_RGB
    assert imp.display_range() == (0.0, 254.0)

    fresh = image_plus.ImagePlus.from_array("x", imp.planes.array.copy(),
                                            image_type=image_plus.COLOR_RGB)
    assert fresh.display_range() == (0.0, 255.0)


def test_color_processor_truncates_its_range_where_every_other_rounds():
    """`254` and not `255`, which is the whole content of this row's `img.dmax`.

    `ColorProcessor.setMinAndMax` is `this.min = (int)min; this.max = (int)max` (`:168-169`)
    where `ByteProcessor.java:436-437` and `ShortProcessor.java:272-273` are both
    `(int)Math.round(...)`. The window tags give `-0.5` and `254.5`, so rounding would
    record `0..255` and be indistinguishable from the fallback — which is exactly why this
    row is evidence at all.
    """
    imp = image_plus.ImagePlus.from_array("x", _rgb_plane(), image_type=image_plus.COLOR_RGB)
    color_processor.set_min_and_max(imp, -0.5, 254.5)
    assert imp.display_range() == (0.0, 254.0)

    eight = image_plus.ImagePlus.from_array("y", _gray_plane())
    eight.set_display_range(-0.5, 254.5)
    assert eight.display_range() == (0.0, 255.0)


def test_the_window_table_is_the_identity_here_which_is_why_img_px_cannot_witness_it():
    """`setMinAndMax` **rewrites the pixels**, and on this file the table is the identity.

    `v = (int)(256.0*(i-min)/(max-min))` with the *doubles* in the divisor and the
    *truncated* min in the numerator (`:170-171`) is `(int)(256.0*i/255.0)`, which is `i`
    for every `i` in `0..254` and clamps `255` to `255`. So `img.px` agrees with a plain
    planar de-interleave and says nothing about the window — stating that is what stops the
    pixel digest being read as evidence for a step it cannot see.
    """
    table = color_processor.ramp(-0.5, 254.5)
    assert list(table) == list(range(256))


def test_a_window_that_is_not_the_identity_does_reach_the_pixels():
    """The control for the test above: the rewrite is real, it just cancels here.

    The table is asserted entry by entry rather than only *"something moved"*, because both
    halves of `v = i - this.min` then `256.0*v/(max-min)` are separately wrong-able and the
    row's own window has `min == 0`, which hides the first one entirely.
    """
    table = color_processor.ramp(64.0, 192.0)
    assert [int(table[i]) for i in (0, 63, 64, 65, 128, 191, 192, 255)] == \
           [0, 0, 0, 2, 128, 254, 255, 255]
    assert int(table[100]) == int(256.0 * (100 - 64) / 128.0)

    imp = image_plus.ImagePlus.from_array("x", _rgb_plane(), image_type=image_plus.COLOR_RGB)
    before = imp.planes.array.copy()
    color_processor.set_min_and_max(imp, 64.0, 192.0)
    assert not (imp.planes.array == before).all()
    assert imp.display_range() == (64.0, 192.0)


def test_an_inverted_range_returns_before_touching_anything():
    """`if (max<min) return` — `ColorProcessor.java:166`, the method's only guard.

    Without it the table divides by a negative span and `applyTable` rewrites every pixel
    through it, so the guard is the difference between a no-op and a scrambled image.
    """
    imp = image_plus.ImagePlus.from_array("x", _rgb_plane(), image_type=image_plus.COLOR_RGB)
    before = imp.planes.array.copy()
    color_processor.set_min_and_max(imp, 200.0, 100.0)
    assert (imp.planes.array == before).all()
    assert imp.display_range() == (0.0, 255.0)          # still the fallback


def test_a_zero_width_window_is_not_applied_at_all(cardio_bytes):
    """`if (dd.windowWidth>0.0)` — `DICOM.java:144`, strictly greater.

    A study with Window Width `0` keeps the `ColorProcessor` fallback, which is what makes
    `_after_backslash` load-bearing: taking the *first* of `0\\255` would land here and the
    row's `img.dmax` would read 255. Both mistakes produce the same wrong number, so this
    separates them.
    """
    header = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm").get_file_info()
    header.window_width = 0.0
    imp = dicom.open_header(header, cardio_bytes)
    assert imp.display_range() == (0.0, 255.0)


# ---------------------------------------------------------------------------
# 3. The dictionary: 5126 entries, and 84% of the class
# ---------------------------------------------------------------------------

def test_the_committed_table_is_the_whole_of_ij1s_builtin_dictionary():
    """5126 entries, split at 8/9 exactly as `getDictionary()` does.

    `p.put(dict[i].substring(0,8), dict[i].substring(9))` — a positional split and not a
    parse, which is why this asset is **not** read with `prefs.parse_properties`. That
    parser belongs to ij1's *other* route, the `DICOM_Dictionary.txt` override at
    `DICOM.java:300-312`, which really does go through `Properties.load`.
    """
    assert dd.problems(dd.load()) == []
    table = dicom.builtin_dictionary()
    assert len(table) == 5126
    assert table["00280010"] == "USRows"
    # `OB`, not `OW` — the table's VR for Pixel Data is the byte form, which is what puts
    # the tag in `getLength`'s 32-bit arm. It matters: an implicit-VR Pixel Data tag takes
    # its VR from here (`:806-807`).
    assert table["7FE00010"] == "OBPixel Data"
    assert table["FFFEE000"] == "DLItem"
    # `DL` is not one of `DicomDecoder`'s VR constants at all, so a tag whose dictionary VR
    # is `DL` would fall to `getHeaderInfo`'s `default:` skip — except that all three `DL`
    # entries are the `FFFE` delimiters, which return before the switch.
    assert {row[9:11] for row in dd.load() if row[9:11] == "DL"} == {"DL"}
    assert sum(row[9:11] == "DL" for row in dd.load()) == 3


def test_eighty_eight_keys_hold_a_literal_x_and_can_never_be_looked_up():
    """The repeating-group entries (`6000xx00`, `50xx0000`) are dead by construction.

    `dictionary.get(key)` is an exact `Properties` lookup against an eight-hex-digit key,
    so an entry whose key contains the letter `x` cannot match any real tag. Recorded
    rather than removed: they are in ij1's table and a tag in one of those groups prints
    `---:` in Fiji too.
    """
    assert sum("x" in row[:8] for row in dd.load()) == 88
    assert dicom.tag_name(0x60000010) is None


def test_the_dictionary_is_a_data_table_and_not_the_decoder():
    """The ratio #55 was scoped against, counted.

    The ticket called one row against 6118 lines *"the worst evidence-per-line in the whole
    submenu"*. It is one row against **978** lines of decoder plus a table, and the table
    costs a positional split.
    """
    assert len(dd.load()) == 5126
    # The **entries**, `:990-6115` — the array declaration and the closing `};` hold none, and
    # a span that included them made the headline number two lines too generous.
    assert dicom.DICTIONARY_LINES == (990, 6115)
    lo, hi = dicom.DICTIONARY_LINES
    assert hi - lo + 1 == 5126


# ---------------------------------------------------------------------------
# 4. The tag walk and the two digests it produces
# ---------------------------------------------------------------------------

def test_the_header_reads_what_the_tags_say(cardio_bytes):
    """The eight tags that decide the image, read off the file and not assumed."""
    header = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm").get_file_info()
    assert header.width == 1000 and header.height == 1000
    assert header.samples_per_pixel == 3
    assert header.photometric_interpretation.startswith("RGB")
    assert header.planar_configuration == 1
    # The literal, not the constant: `header.file_type == dicom.RGB_PLANAR` passes whatever
    # the constant is, and `FileInfo.java` puts `RGB_PLANAR` at 7 with `BITMAP` at 8 — so a
    # one-off would send these pixels through a one-bit unpack.
    assert header.file_type == dicom.RGB_PLANAR == 7
    assert dicom.RGB == 6 and dicom.COLOR8 == 5 and dicom.GRAY32_UNSIGNED == 11
    assert header.offset == 2352
    assert header.n_images == 1
    assert (header.window_center, header.window_width) == (127.0, 255.0)
    assert (header.rescale_intercept, header.rescale_slope) == (0.0, 1.0)


def test_a_multivalued_window_tag_keeps_the_last_value_not_the_first(cardio_bytes):
    """`0028,1050` is `0\\127` and `0028,1051` is `0\\255`, and ij1 takes what is **after**
    the backslash.

        int index = center.indexOf('\\\\');
        if (index!=-1) center = center.substring(index+1);      // :659-661

    Taking the first value gives `windowWidth = 0`, which fails `if (dd.windowWidth>0.0)`
    (`:144`) — so the whole window/level step would not run and `img.dmax` would be 255.
    One `substring` decides this row's `254`.
    """
    header = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm").get_file_info()
    assert header.window_center == 127.0        # `0\127`, not 0
    assert header.window_width == 255.0         # `0\255`, not 0
    assert header.info.find("Window Center: 127") > 0
    assert header.info.find("Window Width: 255") > 0


def test_the_info_string_is_byte_identical_to_fijis_own_dump(cardio_bytes):
    """The strongest form available: not a digest, the text.

    `docs/wayfinder/cardio-info.txt` is what Fiji's `getProperty("Info")` returned for this
    file, written by `tools/dicom_reference.js`. 4616 characters, 101 lines. A digest can only
    say *wrong somewhere*; this says **where**, which is the difference between a fixable
    failure and an afternoon.

    It is also the reason the two-space `gggg,eeee  ` prefix and the `Sequence: ` lines'
    missing `>` are transcribed rather than guessed — both are visible here.
    """
    info = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm").get_file_info().info
    want = (pathlib.Path(__file__).resolve().parent.parent
            / "docs" / "wayfinder" / "cardio-info.txt").read_text(encoding="utf-8")
    assert info == want
    assert len(info) == 4616 and info.count("\n") == 101


def test_the_info_string_reproduces_both_of_the_rows_digests(cardio_bytes):
    """One string, two independently recorded digests — see the module docstring.

    `img.prop` is `1:` plus `dstr(path("Info=" + info + "\\n"))` and `img.labels` is
    `dstr(path("|" + title + "\\n" + info))`. They share no arithmetic beyond the string
    itself, so agreeing with both is a much stronger statement than agreeing with either.

    **`path()` is not optional here and forgetting it is silent.** It rewrites every
    backslash to a forward slash (`command_effects.js:381`), and a DICOM header is full of
    them — `Image Type: DERIVED\\SECONDARY`, `Patient Position: LHP\\FLA`. Without the
    rewrite both digests miss for a reason that looks like a decoder bug.
    """
    cell = _cell(CARDIO)
    info = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm").get_file_info().info
    assert "\\" in info                                # the rewrite has something to do
    assert cs.dstr(cs.redact(f"Info={info}\n")) == cell["img.prop"].split(":")[1]
    assert cs.dstr(cs.redact("|Cardio.dcm\n" + info)) == cell["img.labels"]


def test_every_info_line_carries_the_two_space_prefix_tag2hex_leaves(cardio_bytes):
    """`gggg,eeee` then **two** spaces, and the second one is a scrubbed NUL.

    `tag2hex` allocates `char[11]`, sets index 4 to `,` and index 9 to a space, and fills
    8 down to 0 — leaving index 10 at `\\0` forever (`:929-943`). `getDicomInfo` then maps
    every character below `' '` except `\\n` to a space (`:762-763`), so the NUL arrives as
    the second space. Nobody would write this rule down from intent; `ct.dcm.tif`'s saved
    `Info` is where it was read off.
    """
    info = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm").get_file_info().info
    lines = info.split("\n")[:-1]
    assert lines, info[:200]
    for line in lines:
        assert line[4] == "," and line[9:11] == "  ", repr(line[:20])
    assert "\x00" not in info


def test_a_tag_the_dictionary_does_not_name_prints_three_dashes(cardio_bytes):
    """`if (value!=null && id==null && !value.equals("")) return "---: "+value;` — `:910-911`.

    **Cardio reaches this arm zero times**, which is worth asserting rather than assuming
    either way: every one of its 101 tags is in the table. So the arm is exercised on a
    synthetic tag instead, and the row is the control that says the *other* branch is what
    produced all 101 lines.

    `ct.dcm.tif`'s saved `Info` is full of `---:` lines — GE private groups — so the arm is
    live on real files. That string is not asserted against here: ImageJ 1.48j wrote it, and
    pinning 1.54p's output to it would pin the wrong version.

    The `!value.equals("")` half is the other half of the rule: a nameless tag with an empty
    value contributes **no line at all**, so a file's line count is not its tag count.
    """
    info = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm").get_file_info().info
    assert "---: " not in info
    assert info.count("\n") == 101

    d = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm")
    d.vr = dicom.VR["LO"]
    d.element_length = 0
    # 0009,0010 is a private creator tag and is not in the table.
    assert dicom.tag_name(0x00090010) is None
    d.location = 0
    d.raw = b"GEMS"
    d.element_length = 4
    assert d.get_header_info(0x00090010, None) == "---: GEMS"
    d.location = 0
    d.element_length = 0
    assert d.get_header_info(0x00090010, None) is None


# ---------------------------------------------------------------------------
# 4b. Rules `Cardio.dcm` cannot exercise, asserted against the source
# ---------------------------------------------------------------------------
# Every one of these was a **mutation survivor**: the arithmetic is transcribed and the one
# specimen cannot tell it from a wrong version, because its own values happen to agree. Same
# tier as `test_readers.py`'s PGM branches — read out of `DICOM.java` rather than measured,
# which is the honest rung for a rule with no file behind it (`docs/agents/measuring.md` §2).

def test_getlengths_reserved_byte_test_is_or_and_not_and():
    """`if ( (b2 == 0) || (b3 == 0) ) return getInt();` — `:473`.

    The standard reserves **both** bytes as zero, so `&&` is the natural reading and the
    wrong one: ij1 accepts a 32-bit explicit VR when *either* is zero. Deliberate looseness
    in a decoder that has to guess, and unobservable on any well-formed file — both bytes are
    zero in `Cardio.dcm`, so the two versions agree on all 101 of its tags.

    Here `OB` is followed by `00 07`, which `||` reads as explicit-32 (length from the next
    four bytes) and `&&` would read as implicit (length from all four).
    """
    # tag 0009,0010, VR `OB`, reserved bytes 00 07, then a 32-bit length of 4.
    raw = bytes(128) + b"DICM" + b"\x09\x00\x10\x00" + b"OB" + b"\x00\x07" \
        + b"\x04\x00\x00\x00" + b"abcd"
    d = dicom.DicomDecoder(raw, "x.dcm")
    d.location = 132
    tag = d.get_next_tag()
    assert tag == 0x00090010
    assert d.vr == dicom.VR["OB"]            # `||` kept it explicit
    assert d.element_length == 4             # ...so the length is the next four bytes


def test_a_thirteen_byte_element_becomes_ten_unless_a_tag_sat_at_an_odd_offset():
    """*"hack needed to read some GE files"* — `:502-503`, and it fires on honest 13s too.

        if (elementLength==13 && !oddLocations) elementLength = 10;

    No tag in `Cardio.dcm` is 13 bytes long, so the hack is invisible there. `ct.dcm` came
    out of a GE scanner, which is why the hack exists at all.
    """
    raw = bytes(128) + b"DICM" + b"\x08\x00\x60\x00" + b"CS" + b"\x0d\x00" + b"x" * 13
    d = dicom.DicomDecoder(raw, "x.dcm")
    d.location = 132
    d.get_next_tag()
    assert d.element_length == 10                     # 13 -> 10

    odd = dicom.DicomDecoder(raw, "x.dcm")
    odd.location = 132
    odd.odd_locations = True
    odd.get_next_tag()
    assert odd.element_length == 13                   # the guard suppresses the hack


def test_an_implicit_vr_tag_takes_its_type_from_the_dictionary():
    """`vr = (id.charAt(0)<<8) + id.charAt(1)` **before** `id = id.substring(2)` — `:799-801`.

    This is why the table is needed to *read* values and not only to name them: a file
    written with implicit VR carries no type bytes, so the only source is the dictionary. The
    order matters — stripping the name first would read the type off the name's first two
    letters.

    `Cardio.dcm` is explicit VR throughout, so nothing in the row exercises it.
    """
    d = dicom.DicomDecoder(bytes(200), "x.dcm")
    d.vr = dicom.IMPLICIT_VR
    d.element_length = 2
    d.location = 0
    d.raw = b"\x04\x00"
    # 0028,0010 is `US` in the table (`Rows`), so the value reads as one short and not as
    # two characters of text.
    assert d.get_header_info(0x00280010, None) == "Rows: 4"
    assert d.vr == dicom.VR["US"]


def test_pixel_spacing_is_row_spacing_then_column_spacing():
    """`getSpatialScale`, `:958-970` — the **first** value is the height.

        if (i>0) { yscale = s2d(scale.substring(0, i)); xscale = s2d(scale.substring(i+1)); }
        if (xscale!=0.0 && yscale!=0.0) { ...; fi.unit = "mm"; }

    `Cardio.dcm` carries **no** Pixel Spacing tag, so neither the order nor the guards are
    observable from the row. `ct.dcm`'s does — `0.545455\\0.596847`, and the recorded
    `img.cal` for that row reads `0.5968…,0.5454…`, x then y — which is the corroboration
    that y is parsed first and the pair is *not* stored in tag order.
    """
    h = dicom.DicomHeader()
    dicom._spatial_scale(h, "0.545455\\0.596847 ")
    assert (h.pixel_width, h.pixel_height) == (0.596847, 0.545455)
    assert h.unit == "mm"

    # `i>0`, not `i!=-1`: a leading backslash is ignored rather than read as an empty y.
    lead = dicom.DicomHeader()
    dicom._spatial_scale(lead, "\\0.5")
    assert (lead.pixel_width, lead.pixel_height, lead.unit) == (1.0, 1.0, None)

    # Either value zero leaves all three alone, unit included — which switches
    # `FileOpener.setCalibration`'s whole spatial block off (`FileOpener.java:398`).
    half = dicom.DicomHeader()
    dicom._spatial_scale(half, "0\\0.5")
    assert (half.pixel_width, half.pixel_height, half.unit) == (1.0, 1.0, None)


def test_the_dicoms_own_fileinfo_names_the_entry_before_openzip_overwrites_it(cardio_bytes):
    """`setFileInfo(fi)` at `:162`, *"needed for revert"* — and `openZip` then renames it.

    Asserted at `open_dicom`, because by the time the row's `img.fi` is recorded
    `Opener.openZip:1072-1075` has replaced the name with the archive's. Both halves matter:
    the FileInfo has to **exist** (or `openZip`'s `fi!=null` guard skips the fixup and the
    cell reads `-|<url>`) and it has to name the entry (or a direct `.dcm` open reports
    nothing).
    """
    imp = dicom.open_dicom(cardio_bytes, "Cardio.dcm")
    fi = imp.original_file_info()
    assert fi is not None
    assert fi.file_name == "Cardio.dcm"
    assert fi.file_format == 6                    # FileInfo.DICOM, FileInfo.java:83
    assert fi.directory is None                   # a stream, so `:532-535` never set it


def test_the_measured_reference_is_diffed_against_and_not_merely_cited():
    """`docs/agents/measuring.md`: *"A reference asset nobody diffs against is not evidence."*

    `dicom-reference.tsv` cost a Fiji launch and settled the one rule no source reading could
    (§4 of `dicom.md`), so the numbers in it have to be *asserted* rather than quoted in a
    docstring. What PyFiji can reproduce, it reproduces here; the columns it cannot — the ij1
    class name, and the prop lengths on the `Opener` door PyFiji has no equivalent of — are
    read and checked for shape so a regenerated file that lost them fails too.
    """
    rows = {}
    path = (pathlib.Path(__file__).resolve().parent.parent
            / "docs" / "wayfinder" / "dicom-reference.tsv")
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0].split("\t") == ["row", "field", "value"]
    for line in lines[1:]:
        row, field, value = line.split("\t", 2)
        rows[(row, field)] = value

    # The row this ticket built, through the door `File ▸ Open Samples` uses.
    menu = f"{CARDIO} [menu]"
    assert rows[(menu, "title")] == "Cardio.dcm"
    assert rows[(menu, "dmin")] == "0" and rows[(menu, "dmax")] == "254"
    assert rows[(menu, "propSliceLabel isNull")] == "true"
    assert rows[(menu, "info len")] == "4616"
    assert rows[(menu, "sliceLabel(1) len")] == "4627"          # 11 + 4616
    assert rows[(menu, "sliceLabel(1) head40")].startswith("Cardio.dcm ")

    # ...and the same row through `Opener`, which is where the class name differs.
    assert rows[(CARDIO, "class")] == "ij.plugin.DICOM"
    assert rows[(menu, "class")] == "ij.ImagePlus"
    assert rows[(CARDIO, "fi fileType")] == str(dicom.RGB_PLANAR)
    assert rows[(CARDIO, "fi offset")] == "2352"
    assert rows[(CARDIO, "type")] == "4"                        # ImagePlus.COLOR_RGB
    assert rows[(CARDIO, "bitDepth")] == "24"

    # The CT row is the whole point of the two-door block: the prop exists on one and not
    # the other, and the derived label differs from the stored one by exactly `.tif`.
    assert rows[(CT, "propSliceLabel isNull")] == "false"
    assert rows[(f"{CT} [menu]", "propSliceLabel isNull")] == "true"
    assert rows[(CT, "sliceLabel(1) len")] == "4977"
    assert rows[(f"{CT} [menu]", "sliceLabel(1) len")] == "4981"      # + len(".tif")
    assert rows[(CT, "sliceLabel(1) head40")].startswith("ct.dcm 0002,0000")
    assert rows[(f"{CT} [menu]", "sliceLabel(1) head40")].startswith("ct.dcm.tif 0002,0000")

    assert rows[("env", "ij version")].startswith("1.54p")


def test_the_committed_info_dump_and_the_reference_agree_on_its_length():
    """The two assets are one measurement, so a partial regeneration must fail.

    `cardio-info.txt` is the string and `dicom-reference.tsv`'s `info len` is its length. They
    were written by the same launch and nothing keeps them in step except this.
    """
    root = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
    info = (root / "cardio-info.txt").read_text(encoding="utf-8")
    tsv = (root / "dicom-reference.tsv").read_text(encoding="utf-8")
    assert f"{CARDIO} [menu]\tinfo len\t{len(info)}" in tsv


def test_a_dictionary_file_in_the_imagej_directory_replaces_the_built_in_table(
        tmp_path, monkeypatch):
    """`DICOM.java:296-318` — the override route, and it uses the **other** parser.

        path = Prefs.getImageJDir()+"DICOM_Dictionary.txt";
        ... dictionary = new Properties(); dictionary.load(is);

    Both of ij1's routes to one table, exercised. The built-in array is split by *position*
    (`getDictionary`) and the override file goes through `Properties.load`, so it unescapes —
    `prefs.parse_properties` is ADR 0011's transcription of that same parser.

    The team's install has no such file, which is what makes the built-in table the one that
    produced the reference. That was checked before the digests were trusted, and this is what
    keeps the branch from being unexercised code with a citation on it.
    """
    from pyfiji.ij1 import prefs

    override = tmp_path / "DICOM_Dictionary.txt"
    override.write_text("00280010=USMy Rows\n7FE00010=OBMy Pixels\n", encoding="utf-8")
    monkeypatch.setattr(prefs, "imagej_dir", lambda: str(tmp_path) + "/")
    dicom.reset_dictionary()
    try:
        table = dicom.dictionary()
        assert len(table) == 2                       # all 5126 replaced, not merged
        assert table["00280010"] == "USMy Rows"
        assert dicom.tag_name(0x00280010) == "My Rows"
    finally:
        dicom.reset_dictionary()
    # `monkeypatch.undo()` explicitly, before the last assertion: the fixture's own teardown
    # runs *after* the test body, so without this the built-in route is still overridden and
    # the check below would be asserting the override a second time.
    monkeypatch.undo()
    assert len(dicom.dictionary()) == 5126           # ...and the built-in table is back
    assert dicom.tag_name(0x00280010) == "Rows"


# ---------------------------------------------------------------------------
# 5. What the row does not reach, refused by name
# ---------------------------------------------------------------------------
# Every arm below is one this row does not exercise, so none of it is evidenced. #55 asked
# for them "refused by name, in the house style" rather than left ambiguous — and a refusal
# that names the ij1 line is a ticket somebody can pick up.

@pytest.mark.parametrize("syntax,why", [
    ("1.2.840.10008.1.2.4.50", "JPEG baseline"),
    ("1.2.840.10008.1.2.5", "RLE lossless"),
])
def test_a_compressed_transfer_syntax_is_refused_the_way_ij1_refuses_it(syntax, why):
    """ij1 throws on `1.2.4` or `1.2.5` anywhere in the UID (`:592-596`) — *"ImageJ cannot
    open compressed DICOM images"*. So this is not a PyFiji shortfall and the message says
    so: it is ij1's own refusal, reproduced.
    """
    with pytest.raises(dicom.CompressedDicom) as exc:
        dicom.check_transfer_syntax(syntax)
    assert syntax in str(exc.value)


@pytest.mark.parametrize("attr,value,fragment", [
    ("file_type", dicom.GRAY16_UNSIGNED, "16-bit"),
    ("n_images", 12, "multi-frame"),
])
def test_the_arms_this_row_does_not_reach_refuse_by_name(cardio_bytes, attr, value, fragment):
    """A greyscale study and a multi-frame study both stop with the ij1 line named.

    Neither is a defect: `Cardio (RGB DICOM)` is the only DICOM in PyFiji's evidence, and a
    16-bit window/level involves `ShortProcessor`'s scaling, the signed-16-bit calibration
    and `convertToUnsigned` — three arms with nothing to be faithful to.
    """
    header = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm").get_file_info()
    setattr(header, attr, value)
    with pytest.raises(dicom.NotTranscribed) as exc:
        dicom.open_header(header, b"")
    assert fragment in str(exc.value)


def test_an_interleaved_rgb_dicom_is_refused_because_nothing_measures_it(cardio_bytes):
    """`planarConfiguration==0` is the other half of a two-line fork (`:732-736`).

    Refused rather than built, on the same rule that kept RGB48's four-sample arm out of
    #52: the fork is two lines and the de-interleave is three, but no file in evidence takes
    it, so building it would be a guess wearing a citation.
    """
    header = dicom.DicomDecoder(cardio_bytes, "Cardio.dcm").get_file_info()
    header.file_type = dicom.RGB
    with pytest.raises(dicom.NotTranscribed) as exc:
        dicom.open_header(header, b"")
    assert "planar" in str(exc.value).lower()


def test_a_file_without_dicm_at_offset_128_is_refused_and_not_guessed():
    """ij1 falls back to an ACR/NEMA read at offset 0 (`:561-570`). PyFiji does not.

    The fallback needs an implicit-VR walk with no meta group to establish endianness, and
    `dicmFound` then changes which error the caller reports. One row, `DICM` at 128, so the
    fallback has no specimen.
    """
    with pytest.raises(dicom.NotTranscribed) as exc:
        dicom.DicomDecoder(b"\x08\x00\x00\x00" + b"\x00" * 400, "x.dcm").get_file_info()
    assert "ACR/NEMA" in str(exc.value)


# ---------------------------------------------------------------------------
# 6. `CT (16-bit DICOM)`'s two remaining keys
# ---------------------------------------------------------------------------
# #55 said these must be built here or raised as their own ticket, and "the row does not
# stay filed under a 6118-line class it does not touch". Both are reader work: the
# description's calibration-function block, and a one-slice stack's label.

@pytest.mark.parametrize("which", ["a", "b"])
def test_the_ct_rows_whole_cell_now_matches_too(which, tmp_path, cached_sample):
    """From 21 of 23 keys to all of them, without touching a line of DICOM.

    `test_open_samples_rows.py`'s §9 recorded the two that missed; this replaces the
    shortfall with the whole cell, which is what makes the row *built* rather than *nearly*.
    """
    cached_sample(CT)
    cell = ROWS[CT]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    cs.precondition(which, tmp_path / which)
    url_opener.open_sample("ct.dcm.zip")
    assert cs.observable(keys) == cell


def test_the_signed_sixteen_bit_calibration_comes_from_cf_and_not_from_rescale(
        cached_sample, tmp_path):
    """`cf=0`, `c0=-32768.0`, `c1=1.0`, `vunit=Gray Value` — the description's own block.

    Not the DICOM header's Rescale Intercept and Slope, which say `-1024` and `1`:
    ImageJ 1.48j applied `Calibration.setSigned16BitCalibration` (`Calibration.java:495-500`)
    because `Pixel Representation` is 1, then saved the coefficients into the TIFF. So what
    PyFiji has to read is `FileOpener.setCalibration:415-427`, and the DICOM header this
    row's `Info` still carries is a red herring.
    """
    cached_sample(CT)
    cs.precondition("a", tmp_path / "a")     # points `IJ.getDirectory("imagej")` at build/
    imp = url_opener.open_sample("ct.dcm.zip")
    cal = imp.calibration
    assert cal.function == 0                       # Calibration.STRAIGHT_LINE
    assert cal.coefficients == (-32768.0, 1.0)
    assert cal.value_unit == "Gray Value"
    assert _cell(CT)["img.cal"].split(",")[-1] == "0"


def test_a_one_slice_stacks_label_is_the_prop_then_the_title_and_info(
        cached_sample, tmp_path):
    """`ImagePlus.getStack`'s three-way rule, `:1776-1780`, which no earlier row reached.

    A `Slice_Label` prop wins; failing that an `Info` property makes the label
    `title + "\\n" + info`; failing both the slice is unlabelled and hashes as `null`.
    Both DICOM rows take a different arm of it, which is why the rule had to be transcribed
    rather than special-cased.
    """
    imp = image_plus.ImagePlus.from_array("t", _gray_plane())
    assert imp.slice_label(1) is None

    imp.info = "a=1\n"
    assert imp.slice_label(1) == "t\na=1\n"

    imp.slice_label_prop = "won"
    assert imp.slice_label(1) == "won"

    # ...and the row itself takes the **second** arm, because `ImagePlus(String)`'s copy list
    # dropped the prop the TIFF stored. Measured, not reasoned: `dicom-reference.tsv`'s
    # `[menu]` block has `propSliceLabel isNull true` where its `Opener` block has 4977.
    cached_sample(CT)
    cs.precondition("a", tmp_path / "a")
    ct = url_opener.open_sample("ct.dcm.zip")
    assert ct.slice_label_prop is None
    assert ct.slice_label(1) == f"ct.dcm.tif\n{ct.info}"


def test_a_multi_slice_stack_still_reads_its_own_labels():
    """The control: the one-slice rule is `if (stack==null)` and must not reach a stack."""
    imp = image_plus.ImagePlus.from_array("t", _gray_plane(n=3))
    imp.info = "a=1\n"
    imp.slice_labels = ("one", None, "three")
    assert [imp.slice_label(i) for i in (1, 2, 3)] == ["one", None, "three"]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _rgb_plane(w=4, h=4):
    import numpy as np
    ramp = (np.arange(w * h) % 256).astype(np.uint32)
    return (0xFF000000 | (ramp << 16) | (ramp << 8) | ramp).reshape(h, w)


def _gray_plane(w=4, h=4, n=1):
    import numpy as np
    arr = (np.arange(n * w * h) % 256).astype(np.uint8).reshape(n, h, w)
    return arr if n > 1 else arr[0]


def _sha(b):
    return hashlib.sha256(b).hexdigest()
