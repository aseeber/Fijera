"""What the team's own files are, and what reads them exactly.

Every claim in `docs/wayfinder/slice-readers.md` (#28) that a later ticket could
quietly break. Three tiers, and they fail differently on purpose:

- **Against the committed reference** (`docs/wayfinder/slice-reference.tsv` and
  `slice-quirks.tsv`) -- what the team's Fiji did, recorded once. These run
  anywhere and need neither Fiji nor the 1.6 GB of pixels.
- **Against the files themselves** -- gated on the slice folder, a private specimen
  folder that no checkout carries and that will not exist on another machine.
  `tools/fixture.py` says where it is on a machine that has it; they skip loudly
  rather than pass, because a green tick that measured nothing is worse than a
  skip.
- **Against nothing at all** -- the netpbm header rules, on bytes built here.

The one that matters most is `test_a_little_endian_pgm_read_does_not_match_fiji`.
Every other test would still pass if PyFiji read PGM the wrong way round on a
machine whose files happen to be symmetric; that one cannot.
"""
from __future__ import annotations

import importlib.util
import pathlib

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
REF = ROOT / "docs" / "wayfinder" / "slice-reference.tsv"
QUIRKS = ROOT / "docs" / "wayfinder" / "slice-quirks.tsv"

TIF = "z35250_green_cam0_l12decon.tif"
PGM = "z35250_green_cam0.pgm"


def _load():
    spec = importlib.util.spec_from_file_location(
        "slice_survey", TOOLS / "slice_survey.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ss = _load()
ref = ss.read_reference(REF)


def quirks() -> list[tuple[str, str, str]]:
    lines = QUIRKS.read_text(encoding="utf-8").splitlines()[1:]
    return [tuple(([*ln.split("\t"), "", ""])[:3]) for ln in lines if ln.strip()]


def quirk(what: str, inp: str = "") -> str:
    hits = [r for (w, i, r) in quirks() if w == what and i == inp]
    assert hits, f"no {what!r}/{inp!r} row in slice-quirks.tsv"
    return hits[0]


def slice_dir() -> pathlib.Path:
    why = ss.fixture.absent(ss.DEFAULT_SLICE)
    if why:
        pytest.skip(why)
    return ss.DEFAULT_SLICE


# ----------------------------------------------- what the team's Fiji recorded

def test_the_reference_covers_every_file_in_the_slice():
    assert len(ref) == 71
    exts = {}
    for name in ref:
        exts[pathlib.Path(name).suffix.lower()] = \
            exts.get(pathlib.Path(name).suffix.lower(), 0) + 1
    assert exts == {".pgm": 68, ".tif": 1, ".json": 1, ".csv": 1}


def test_every_image_is_opened_by_ij1s_own_layer():
    """The whole slice is layer 1, which is what makes it a transcription job.

    #5 found four layers -- `Opener` itself, `HandleExtraFileTypes`, Bio-Formats,
    then SciJava -- and only the first is ij1's. If any file here reported a type
    of `custom` or `unknown` it would have gone to a Fiji plugin or to Bio-Formats,
    and the map's hard constraint would be in play.
    """
    images = {n: r for n, r in ref.items() if r["planeMd5"]}
    assert len(images) == 69, "68 PGM and one TIFF open as images"
    assert {r["typeName"] for r in images.values()} == {"pgm", "tif"}


def test_the_two_non_images_are_recognised_and_not_opened_as_images():
    assert ref["run_args.json"]["typeName"] == "txt"
    assert not ref["run_args.json"]["planeMd5"]
    # `raw` is what ij1 *prints*; the type it actually returned is TABLE=18.
    # See test_openers_type_names_are_one_short_of_its_own_constants.
    assert ref["zstack_index.csv"]["fileType"] == "18"
    assert not ref["zstack_index.csv"]["planeMd5"]


def test_milestone_ones_fixture_is_a_two_slice_stack_not_one_image():
    """`first-milestones.md` calls milestone 1 "open a 16-bit image". This file is
    two 2048x2048 planes, and ij1 opens it as a two-slice stack -- so the fixture
    exercises `ImageConverter`'s stack branch, not its single-image one."""
    r = ref[TIF]
    assert (r["stackSize"], r["nZ"], r["nC"], r["nT"]) == ("2", "2", "1", "1")
    assert len(r["planeMd5"]) == 2


def test_the_fixtures_two_planes_are_different_images():
    """Not a thumbnail and not a duplicate -- so dropping one loses real data."""
    a, b = ref[TIF]["planeMd5"]
    assert a != b


def test_the_display_range_on_open_is_one_range_for_the_whole_stack():
    """0..10870 is plane 1's own min..max, and plane 2's is 0..992.

    ij1 opens with `resetMinAndMax` on the *current* plane and one display range
    covers the stack, which is the behaviour ADR 0007 reproduces by broadcasting.
    A per-plane range would have recorded two.
    """
    assert (ref[TIF]["dispMin"], ref[TIF]["dispMax"]) == ("0", "10870")


def test_no_file_in_the_slice_carries_spatial_calibration():
    """So the survey's calibration column is vacuous *here*, and saying a reader
    "recovers the calibration" of these files would be saying nothing."""
    for name, r in ref.items():
        if not r["planeMd5"]:
            continue
        assert (r["pixelWidth"], r["pixelHeight"], r["pixelDepth"]) == \
            ("1", "1", "1"), name
        assert r["calFunction"] == "20", f"{name}: Calibration.NONE"


def test_the_tiffs_unit_is_a_space_where_the_pgms_is_pixel():
    """`TiffDecoder.java:480-481` -- ResolutionUnit=1 (NONE) sets the unit to a
    single space, not to ij1's default "pixel". A PyFiji that defaulted both to
    "pixel" would differ in the Show Info dump and the status bar."""
    assert ref[TIF]["unit"] == " "
    assert ref[PGM]["unit"] == "pixel"


def test_no_file_opens_with_an_inverted_lut():
    """`Prefs.useInvertingLut` inverts both the LUT and the pixels after a
    conversion, so this is the fact that keeps it out of milestone 1's pixels."""
    assert {r["invertedLut"] for r in ref.values() if r["planeMd5"]} == {"false"}


# ------------------------------------------------------- ij1's own rough edges

def test_openers_type_names_are_one_short_of_its_own_constants():
    """`Opener.java:30-34`. The constants carry the comment "don't forget to also
    update 'types'"; `types` is missing "avi", so every name from AVI upward is
    off by one and `types[RAW]` is out of bounds."""
    assert quirk("Opener.types.length") == "19"
    assert quirk("Opener constant count") == "20"
    assert quirk("Opener.types[i]", "16 AVI") == "ojj"
    assert quirk("Opener.types[i]", "17 OJJ") == "table"
    assert quirk("Opener.types[i]", "18 TABLE") == "raw"
    assert quirk("Opener.types[i]", "19 RAW") == "THROWS ArrayIndexOutOfBoundsException"


def test_getFileFormat_is_wrong_or_fatal_for_every_type_from_avi_upward():
    """The public API, not an internal: `Opener.getFileFormat(path)` is what a
    macro calls. It is also what `Opener.java:333` logs in Debug Mode, so the
    off-by-one is user-visible rather than latent."""
    assert quirk("Opener.getFileFormat", "probe.avi") == \
        "getFileType=16 getFileFormat=ojj"
    assert quirk("Opener.getFileFormat", "probe.csv") == \
        "getFileType=18 getFileFormat=raw"
    assert quirk("Opener.getFileFormat", "probe.raw") == \
        "getFileType=19 getFileFormat=THROWS ArrayIndexOutOfBoundsException"


def test_the_index_csv_opens_as_a_table_whose_header_is_the_comment_line():
    """ij1 has no `#` comment convention for tables, so the run's provenance line
    becomes the column headings and the real header becomes row 0, padded with 18
    NaN columns."""
    assert quirk("ResultsTable.open", "zstack_index.csv") == \
        "rows=69 lastColumn=29"
    assert quirk("ResultsTable headings", "zstack_index.csv").startswith(
        "# instrument")
    assert quirk("ResultsTable row 0", "zstack_index.csv").startswith("z_dac")


def test_a_sequence_import_keeps_the_sidecars_and_survives_them_anyway():
    """`FolderOpener.trimFileList` excludes `.txt` and thirteen others but neither
    `.json` nor `.csv`, and `sortNumerically` puts `run_args.json` first. It works
    regardless, because the dimension-establishing loop (`FolderOpener.java:199`)
    scans until `openTempImage` returns non-null rather than trusting `list[0]`.
    So this is robust by construction, not by luck -- which is the part a
    reimplementation could get wrong while still passing on this folder."""
    assert quirk("FolderOpener.excludedFileType", "run_args.json") == "false"
    assert quirk("FolderOpener.excludedFileType", "zstack_index.csv") == "false"
    assert quirk("FolderOpener.excludedFileType", "notes.txt") == "true"
    assert quirk("FolderOpener.trimFileList", "10 names") == "kept=10"
    assert quirk("StringSorter.sortNumerically[0]") == "run_args.json"
    assert quirk("FolderOpener.open", "the replica folder") == "4x3x8 16-bit"


# ------------------------------------------------------- against the real bytes

def test_the_hand_rolled_pgm_reader_matches_fijis_bytes_exactly():
    """Twenty lines of numpy, no dependency, byte-identical to `PGM_Reader`."""
    a = ss.read_pnm_by_hand(slice_dir() / PGM)[0]["planes"][0]
    assert str(a.dtype) == "uint16"
    assert ss.md5(a) == ref[PGM]["planeMd5"][0]


def test_a_little_endian_pgm_read_does_not_match_fiji():
    """The mutation every other test in this file would survive.

    netpbm stores 16-bit samples most-significant-byte first and ij1 agrees
    (`PGM_Reader.java:283`, commented `//big endian`). Read the other way round
    the pixels are still plausible -- 254 becomes 65024 -- so nothing crashes and
    nothing looks obviously wrong on screen.
    """
    d = slice_dir()
    raw = (d / PGM).read_bytes()
    wrong = np.frombuffer(raw[19:], dtype="<u2").reshape(2862, 4302)
    assert ss.md5(wrong) != ref[PGM]["planeMd5"][0]
    right = np.frombuffer(raw[19:], dtype=">u2").reshape(2862, 4302)
    assert ss.md5(right.astype("<u2")) == ref[PGM]["planeMd5"][0]


def test_pillow_reads_the_pgms_values_but_not_its_width():
    """Mode `I` is int32, so Pillow's array is twice ij1's `short[]`. The values
    are exact and the digest is not, which is why the survey reports `content`
    both natively and after the cast."""
    rows = ss.read_pillow(slice_dir() / PGM)
    a = rows[0]["planes"][0]
    assert str(a.dtype) == "int32", "if this changes, drop the cast"
    assert ss.md5(a) != ref[PGM]["planeMd5"][0]
    assert ss.md5(a.astype("<u2")) == ref[PGM]["planeMd5"][0]


def test_tifffile_imread_returns_one_plane_of_the_fixtures_two():
    """The documented shortfall, on the team's own file rather than in principle.

    #5 found this against a Bio-Formats-written specimen and warned it would
    matter; here it is on the fixture milestone 1 names. `imread()` gives a
    complete-looking (2048, 2048) and drops half the data, because each page
    carries its own shape and tifffile therefore sees two *series*.
    """
    tifffile = pytest.importorskip("tifffile")
    arr = tifffile.imread(slice_dir() / TIF)
    assert arr.shape == (2048, 2048), "one plane, and it looks like the whole file"
    assert ss.md5(arr) == ref[TIF]["planeMd5"][0]
    with tifffile.TiffFile(slice_dir() / TIF) as t:
        assert len(t.pages) == 2 and len(t.series) == 2


def test_tifffile_per_page_and_pillow_both_match_fijis_two_planes():
    d = slice_dir()
    for rows in (ss.read_tifffile(d / TIF), ss.read_pillow(d / TIF)):
        for row in rows:
            if row.get("expected_short") or "planes" not in row:
                continue
            v = ss.verdict(row["planes"], ref[TIF])
            assert v["content_cast"] == "2/2", f"{row['reader']}: {v}"
            assert v["order"] == "2/2", f"{row['reader']}: {v}"


def test_the_instruments_own_record_agrees_with_the_read():
    """A third reference, neither Fiji's nor Python's: `zstack_index.csv` carries
    the acquisition tool's own mean and max per file."""
    d = slice_dir()
    rec = ss.instrument_record(d)
    assert len(rec) == 68
    for name in sorted(rec)[:4]:
        a = ss.read_pnm_by_hand(d / name)[0]["planes"][0]
        assert abs(float(a.mean()) - rec[name]["mean"]) < 0.005, name
        assert int(a.max()) == rec[name]["max"], name


def test_fijis_display_range_is_the_planes_own_min_and_max():
    """Not autoscale. `FileOpener.java:133` calls `resetMinAndMax()`, so the range
    an image opens with is the data's true extent -- which is what a 16-to-8-bit
    conversion then scales by."""
    d = slice_dir()
    a = ss.read_pnm_by_hand(d / PGM)[0]["planes"][0]
    assert (str(int(a.min())), str(int(a.max()))) == \
        (ref[PGM]["dispMin"], ref[PGM]["dispMax"])


# ------------------------------------------------- the comparison's own honesty

def test_one_plane_returned_twice_is_not_two_planes_of_content():
    """The multiset must be *consumed*, or a reader stuck on plane 1 scores a
    perfect read. #5's survey learned this; the claim does not carry over just
    because the shape of the table does."""
    a = np.arange(4, dtype="<u2").reshape(2, 2)
    b = (a + 100).astype("<u2")
    two = {"bitDepth": "16", "planeMd5": [ss.md5(a), ss.md5(b)]}
    assert ss.verdict([a, b], two)["content"] == "2/2"
    stuck = ss.verdict([a, a], two)
    assert stuck["planes"] == "2/2", "it did return two planes"
    assert stuck["content"] == "1/2", "but only one of them is a reference plane"


def test_the_digest_follows_row_major_order_which_is_ij1s():
    """A transposed array must digest differently and a Fortran-ordered copy of
    the same pixels must digest the same -- the digest tracks the logical order,
    not the storage. `ascontiguousarray` is not what buys this; `tobytes()`'s C
    order is, and switching that to Fortran order is what this catches."""
    a = np.arange(6, dtype="<u2").reshape(2, 3)
    assert ss.md5(a.T) != ss.md5(a), "different pixels in each position"
    assert ss.md5(np.asfortranarray(a)) == ss.md5(a), "same pixels, same digest"


# -------------------------------------------------- the netpbm rules, on bytes

def _pgm(body: bytes, w=2, h=2, maxval=65535, magic=b"P5") -> bytes:
    return magic + b"\n%d %d\n%d\n" % (w, h, maxval) + body


def test_a_comment_between_any_two_header_tokens_is_tolerated():
    """netpbm allows `#` to end-of-line anywhere in the header, and ij1 handles it
    with `StreamTokenizer.commentChar('#')`. A reader that assumed a fixed
    19-byte header would read the comment as pixels."""
    body = np.arange(4, dtype=">u2").tobytes()
    plain = _pgm(body)
    commented = b"P5\n# written by the microscope\n2 2\n# and again\n65535\n" + body
    a = ss.read_pnm_by_hand(_write(plain))[0]["planes"][0]
    b = ss.read_pnm_by_hand(_write(commented))[0]["planes"][0]
    assert np.array_equal(a, b)
    assert a.tolist() == [[0, 1], [2, 3]]


def test_the_maxval_rescale_asymmetry_is_reported_rather_than_applied():
    """ij1 rescales an 8-bit PGM by `maxval` (`PGM_Reader.java:146`) and does *not*
    rescale a 16-bit one (`:114-125`). Reproducing that asymmetry is a decision;
    this pins that the survey reports `maxval` so the decision has a number, and
    that nothing here silently rescales."""
    body = np.array([0, 100, 200, 300], dtype=">u2").tobytes()
    row = ss.read_pnm_by_hand(_write(_pgm(body, maxval=4095)))[0]
    assert row["maxval"] == 4095
    assert row["planes"][0].tolist() == [[0, 100], [200, 300]], "unscaled"


def test_an_eight_bit_pgm_comes_back_as_bytes():
    row = ss.read_pnm_by_hand(_write(_pgm(bytes([0, 1, 2, 3]), maxval=255)))[0]
    assert str(row["planes"][0].dtype) == "uint8"
    assert row["maxval"] == 255


_TMP: list[pathlib.Path] = []


def _write(data: bytes) -> pathlib.Path:
    import tempfile
    p = pathlib.Path(tempfile.mkdtemp()) / "probe.pgm"
    p.write_bytes(data)
    _TMP.append(p)
    return p
