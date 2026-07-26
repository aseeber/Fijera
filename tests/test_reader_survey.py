"""The reader survey's comparison logic, and the claims it makes about Fiji.

Asserted here: **the comparison that produced a false finding**. The survey's
first draft compared planes as an ordered sequence and scored `bioio` 6/30 on an
ImageJ hyperstack, which looks exactly like a Z<->C transposition; it was not one
-- bioio returns TCZYX where the file is TZCYX and every plane is correctly
placed. So `verdict` splits the question in two, and these tests pin the split:
`content` must be blind to order and `order` must not be. See
`docs/wayfinder/pure-python-readers.md` section 7 (#5).

Also asserted: the RGB collapse only fires when the samples agree, since
Bio-Formats' AVI writer stores greyscale as RGB and a real colour image must not
be flattened to its red channel and scored as a match.

The rows that need Fiji -- the dispatch-chain counts, the coverage join -- skip
loudly when `C:/Utility/Fiji.app` is absent, the same way the reference-pixel
tests do. They are claims about one install, and a machine without it should say
so rather than pass.
"""
from __future__ import annotations

import importlib.util
import pathlib

import numpy as np
import pytest

TOOLS = pathlib.Path(__file__).resolve().parent.parent / "tools"
FIJI = pathlib.Path(r"C:\Utility\Fiji.app")


def _load():
    spec = importlib.util.spec_from_file_location(
        "reader_survey", TOOLS / "reader_survey.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rs = _load()


def _tagged(t=2, z=5, c=3):
    """A stack whose every plane carries its own (t, z, c) in its pixels."""
    a = np.zeros((t, z, c, 48, 64), "<u2")
    for it in range(t):
        for iz in range(z):
            for ic in range(c):
                a[it, iz, ic] = 100 * it + 10 * iz + ic
    return a


# --------------------------------------------------------- the false finding

def test_content_is_blind_to_axis_order_and_order_is_not():
    """The exact case that produced a false finding about bioio."""
    src = _tagged().reshape(-1, 48, 64)                    # TZCYX, the file
    as_bioio = _tagged().transpose(0, 2, 1, 3, 4)          # TCZYX, what bioio gives
    v = rs.verdict(as_bioio, "ref", src)
    assert v["planes"] == "30/30"
    assert v["content"] == "30/30", "every plane is present; only the order moved"
    assert v["order"] != "exact", "and the order genuinely differs, so say so"
    # The specific number that made the transposition hypothesis look right.
    assert v["order"] == "6/30"


def test_the_same_stack_in_the_files_own_order_is_exact_on_all_three():
    src = _tagged().reshape(-1, 48, 64)
    v = rs.verdict(src, "ref", src)
    assert (v["planes"], v["content"], v["order"]) == ("30/30", "30/30", "exact")


def test_a_reader_returning_half_the_file_is_not_reported_as_exact():
    """tifffile.asarray() with no series argument does exactly this."""
    src = np.concatenate([_tagged(), _tagged() + 1000]).reshape(-1, 48, 64)
    v = rs.verdict(src[:30], "ref", src)
    assert v["planes"] == "30/60"
    assert v["order"] != "exact", "30 of 60 planes is not an exact read"


def test_one_plane_returned_thirty_times_is_not_thirty_planes_of_content():
    """The multiset must be consumed, or a stuck reader scores a perfect read."""
    src = _tagged().reshape(-1, 48, 64)
    stuck = np.repeat(src[:1], 30, axis=0)
    v = rs.verdict(stuck, "ref", src)
    assert v["planes"] == "30/30", "it did return thirty planes"
    assert v["content"] == "1/30", "but only one of them is a source plane"


def test_a_reader_that_widens_the_dtype_is_not_reported_as_exact():
    src = _tagged().reshape(-1, 48, 64)
    v = rs.verdict(src.astype("<f4"), "ref", src)
    assert "dtype" in v["content"], f"dtype must reach the verdict, got {v}"
    assert v["order"] == "-"


def test_wrong_pixels_are_caught_even_when_the_shape_is_right():
    src = _tagged().reshape(-1, 48, 64)
    corrupt = src.copy()
    corrupt[7, 0, 0] += 1               # one pixel, one plane
    v = rs.verdict(corrupt, "ref", src)
    assert v["content"] == "29/30", "the altered plane must not count as content"


# ------------------------------------------------------------- RGB collapse

def test_greyscale_stored_as_rgb_collapses_because_the_samples_agree():
    """Bio-Formats' AVIWriter stores a greyscale plane as three equal samples."""
    grey = _tagged(t=1, z=5, c=1).reshape(-1, 48, 64)
    rgb = np.repeat(grey[..., None], 3, axis=-1)
    out = rs.to_planes(rgb)
    assert out is not None and out.shape == (5, 48, 64)
    assert np.array_equal(out, grey)


def test_a_real_colour_image_is_refused_rather_than_flattened():
    rgb = np.zeros((5, 48, 64, 3), "u1")
    rgb[..., 0] = 10
    rgb[..., 1] = 20                    # channels disagree: a real colour image
    assert rs.to_planes(rgb) is None, "flattening this would score a false match"


def test_a_trailing_three_that_is_not_a_sample_axis_is_left_alone():
    """(t, y, x) with x == 3 must not be mistaken for RGB."""
    a = np.zeros((3, 48, 64), "u1")
    out = rs.to_planes(a)
    assert out is not None and out.shape == (3, 48, 64)


def test_an_unrelated_shape_is_reported_rather_than_reshaped():
    assert rs.to_planes(np.zeros((7, 7), "u1")) is None


# ------------------------------------------------- the claims about the install

def test_the_coverage_table_classifies_only_readers_that_exist():
    reg = rs._registry()
    if reg is None:
        pytest.skip(f"no Bio-Formats jar under {FIJI}")
    unknown = sorted(set(rs.COVERAGE) - set(reg))
    assert not unknown, f"COVERAGE names readers this registry lacks: {unknown}"


def test_a_reader_the_table_does_not_name_counts_as_uncovered():
    """The default is the safety property: an upgrade must lower the percentage."""
    buckets = rs.classify(["TiffDelegateReader", "SomeReaderInventedIn2027"])
    assert buckets["full"] == ["TiffDelegateReader"]
    assert buckets["none"] == ["SomeReaderInventedIn2027"], (
        "an unnamed reader must land in `none`, never be absorbed as covered")


def test_bio_formats_is_third_in_line_and_the_registry_is_the_installed_one():
    reg = rs._registry()
    if reg is None:
        pytest.skip(f"no Bio-Formats jar under {FIJI}")
    assert len(reg) == 177, "Bio-Formats 7.0.0's registry, as Fiji 2.14.0 ships it"
    # The layer that runs *before* it, and the call that reaches it.
    heft = FIJI / "plugins" / "IO_-4.2.1.jar"
    if not heft.exists():
        pytest.skip(f"no {heft.name}")
    import zipfile
    blob = zipfile.ZipFile(heft).read("HandleExtraFileTypes.class")
    assert b"loci.plugins.LociImporter" in blob, (
        "HandleExtraFileTypes reaches Bio-Formats by runPlugIn name")
    assert b"sc.fiji.io.Nrrd_Reader" in blob, (
        "and dispatches to Fiji's own readers first")


def test_every_ij1_pixel_format_has_a_named_pure_python_path():
    """Layer 1 is the common case, so a gap there would be the real risk."""
    reg = rs._registry()
    if reg is None:
        pytest.skip(f"no Bio-Formats jar under {FIJI}")
    # The Bio-Formats reader for each format ij1 recognises itself and reads as
    # pixels. LUT, ROI, RAW, TABLE and the text types are excluded: they are not
    # images, or are an ij1 transcription rather than a reader.
    ij1_pixel_formats = ["TiffDelegateReader", "DicomReader", "FitsReader",
                         "PGMReader", "JPEGReader", "GIFReader", "APNGReader",
                         "BMPReader", "AVIReader", "ZipReader"]
    missing = [c for c in ij1_pixel_formats
               if rs.COVERAGE.get(c, (None, "none"))[1] == "none"]
    assert not missing, f"no pure-Python path for an ij1-native format: {missing}"


def test_the_jvm_bridges_the_constraint_rules_out_are_named():
    """The map's hard constraint is checkable, so it is checked by name."""
    for bridge in ("scyjava", "jpype1", "jgo"):
        assert bridge in rs.JVM_BRIDGES, (
            f"{bridge} is what bioio-bioformats pulls in; the survey must flag it")
