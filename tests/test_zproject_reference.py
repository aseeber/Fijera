"""What Fiji's own import and projection did, and what it does not prove.

The reference for milestone 2, from #35. A reference asset nobody diffs against is
not evidence — `toolbar-fiji-609x31.png` sat unused for a whole ticket and the first
session to compare against it found two bugs in ten minutes. So the four TSVs get a
diff harness before anything is built against them.

Three tiers, failing differently on purpose:

- **Against the committed reference** (`docs/wayfinder/zproject-*.tsv`) — what the
  team's Fiji did, recorded once. Runs anywhere, needs neither Fiji nor 419 MB of
  pixels.
- **Against nothing at all** — the rounding rule, on bytes built here. This is the
  tier that catches the mistake a reimplementation actually makes.
- **Against the files themselves** — gated on the slice folder, a private specimen
  folder no checkout carries (`tools/fixture.py` says where it is on a machine that
  has it). Skips loudly rather than passing, because a green tick that measured
  nothing is worse than a skip.

The one that matters most is `test_np_round_diverges_from_ij1s_rounding`. Every
other test here would still pass if PyFiji rounded half to even: the milestone's own
17-slice average cannot tell the two rules apart, because the mean of 17 integers
has a fractional part that is a multiple of 1/17 and so never lands on 0.5. On the
even-count case the same mistake moves 3,078,775 pixels.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import zproject_survey as zs                                       # noqa: E402

REF = zs.read_reference()
SRC = zs.read_source()
PROBES = zs.read_probes()


# ---------------------------------------------------------------------------
# Against the committed reference
# ---------------------------------------------------------------------------

def test_the_import_is_seventeen_slices_of_the_pgm_size():
    assert zs.quirk("imported stackSize") == "17"
    assert zs.quirk("imported dimensions") == "4302x2862 16-bit"
    assert zs.quirk("imported nC,nZ,nT") == "1,17,1"
    assert zs.quirk("imported isHyperStack") == "false"


def test_the_filter_matches_eighteen_files_not_seventeen():
    """The substring is not unambiguous, which the map assumed it was.

    `green_cam0` also matches the deconvolved TIFF, so the import is 17 slices
    because a file was **skipped**, not because the filter selected 17.
    """
    assert zs.quirk("getFilteredList", "filter=green_cam0") == "18 kept"
    assert (zs.quirk("filter matched slices vs files", "filter=green_cam0")
            == "18 files matched, 17 are .pgm")
    assert (zs.quirk("filter matches that are not .pgm", "filter=green_cam0")
            == "z35250_green_cam0_l12decon.tif")


def test_the_odd_file_is_dropped_by_size_and_says_so():
    """`FolderOpener.java:300` is the only record that it happened.

    A PyFiji that reached 17 slices by filtering harder would pass every other
    assertion here and diverge on the next folder, so the log line is the thing to
    match, not the count.
    """
    log = zs.quirk("IJ.getLog after the import")
    assert "z35250_green_cam0_l12decon.tif" in log
    assert "wrong size" in log
    assert "4302x2862 expected" in log and "2048x2048 found" in log


def test_the_sidecars_survive_trimFileList_and_are_dropped_by_the_filter():
    """Nothing excludes `.json` or `.csv` by extension — 71 in, 71 kept."""
    assert zs.quirk("FolderOpener.trimFileList", "71 entries") == "71 kept"
    # Keyed on the redacted spelling, which is what the reference records and what a
    # machine without the folder can still reproduce. See `tools/fixture.py`.
    assert zs.quirk("File.list", zs.REDACTED_FOLDER) == "71 entries"


def test_this_fixture_cannot_catch_a_wrong_sort():
    """Said out loud so no later test claims to have proved the sort.

    Every z value here is five digits, so a numeric sort and a lexical one agree.
    The discriminating triple is what pins `StringSorter.sortNumerically`.
    """
    assert zs.quirk("numeric order == lexical order", "the filtered list") == "true"
    disc = "[z9000_green_cam0.pgm, z10000_green_cam0.pgm, z8000_green_cam0.pgm]"
    assert (zs.quirk("sortNumerically discriminating", disc)
            == "[z8000_green_cam0.pgm, z9000_green_cam0.pgm, z10000_green_cam0.pgm]")
    assert (zs.quirk("Arrays.sort discriminating", disc)
            == "[z10000_green_cam0.pgm, z8000_green_cam0.pgm, z9000_green_cam0.pgm]")


def test_slice_labels_come_back_empty():
    """Measured, not desired — so nobody "fixes" PyFiji into setting them.

    `FolderOpener` passes the opened image's title as the slice label
    (`:304,368`) and it does not survive to `getSliceLabel`. Which means nothing in
    the imported stack names the file a plane came from, and the order has to be
    pinned by digests instead.
    """
    assert zs.quirk("getSliceLabel(1)") == ""
    assert zs.quirk("getShortSliceLabel(1)") == ""
    assert zs.quirk("getSliceLabel(17)") == ""
    assert zs.quirk("imported Slice_Label prop") == "null"
    assert (zs.quirk("Opener.openTempImage title", "z35000_green_cam0.pgm")
            == "z35000_green_cam0.pgm"), "the title exists; it is the label that does not"


def test_the_display_range_is_global_not_slice_ones():
    assert zs.quirk("imported display range") == "244..2966"
    assert (zs.quirk("display range rule", "FolderOpener.java:364-365,387")
            == "global min/max across all slices")


@pytest.mark.parametrize("case,bits", [
    ("AVG", "16"), ("MAX", "16"), ("MIN", "16"),
    ("SUM", "32"), ("SD", "32"), ("MEDIAN", "32"),
])
def test_which_methods_change_the_output_type(case, bits):
    """The corrected premise, pinned.

    Both this ticket's own body and the map said "AVG/SUM/SD change the output type
    (float) where MAX/MIN/MEDIAN keep it". Wrong twice over for a 16-bit input:
    `makeOutputImage` (`ZProjector.java:550-575`) restores the input type for AVG as
    well as MAX and MIN, and `doMedianProjection` converts to float and converts
    back only `if (imp.getBitDepth()==8)`. So AVG keeps 16-bit and MEDIAN does not.
    """
    assert REF[case]["bitDepth"] == bits


@pytest.mark.parametrize("case,prefix", [
    ("AVG", "AVG_"), ("MAX", "MAX_"), ("MIN", "MIN_"),
    ("SUM", "SUM_"), ("SD", "STD_"), ("MEDIAN", "MED_"),
])
def test_the_title_prefixes_including_the_two_that_do_not_match_their_constants(case, prefix):
    """`SD_METHOD` writes `STD_` and `MEDIAN_METHOD` writes `MED_`."""
    assert REF[case]["title"].startswith(prefix)
    assert REF[case]["title"].endswith("zstack_Y65p498_bottom_fine_1000exposures")


def test_a_repeated_projection_is_uniquified_not_replaced():
    """`makeTitle` ends in `WindowManager.makeUniqueName` (`ZProjector.java:616`)."""
    assert REF["AVG@1-2"]["title"].endswith("-1")
    assert REF["MAX@1-2"]["title"].endswith("-1")
    assert REF["AVG"]["title"] == REF["AVG@1-2"]["title"][:-2]


def test_running_the_command_writes_the_method_preference():
    """`ZProjector.java:172` — and this is why the reference script must halt().

    The in-memory value walks 0,1,2,3,4,5 as the six methods run. The team's
    committed `.zproject.method=1` only survives because `halt(0)` bypasses
    `quit()`, which is what would call `Prefs.savePreferences()`.

    The run happens to *end* on 1, because the last case is `MAX@1-2` and Max is 1 —
    which is the team's own value and makes the hazard look smaller than it is. The
    exposure is mid-run: after Median the in-memory value is 5, and a normal exit
    from there writes 5 over a committed 1.
    """
    assert zs.quirk("prefs zproject.method before any projection") == "1"
    assert [REF[k]["prefsAfter"] for k in ("AVG", "MAX", "MIN", "SUM", "SD", "MEDIAN")] \
        == ["0", "1", "2", "3", "4", "5"]
    assert REF["MEDIAN"]["prefsAfter"] == "5", "the value a mid-run save would commit"
    assert zs.quirk("prefs zproject.method at exit") == REF["MAX@1-2"]["prefsAfter"] == "1"


def test_seventeen_source_digests_and_they_are_all_different():
    assert len(SRC) == 17
    assert len(set(SRC)) == 17, "a repeated digest would mean a plane read twice"


# ---------------------------------------------------------------------------
# Against nothing at all — the rounding rule
# ---------------------------------------------------------------------------

def test_a_mean_of_seventeen_integers_never_lands_on_the_rounding_boundary():
    """Why the milestone's own stack proves nothing about rounding.

    The fractional part is a multiple of 1/17, and 0.5 sits exactly between 8/17
    and 9/17. The reference measured the closest approach over 8214 sampled pixels
    and got that same 1/34.
    """
    fracs = {(k % 17) / 17 for k in range(17)}
    assert 0.5 not in fracs
    assert min(abs(f - 0.5) for f in fracs) == pytest.approx(0.5 - 8 / 17)
    assert (float(zs.quirk("closest sampled pixel to the rounding boundary", "|frac-0.5|"))
            == pytest.approx(0.5 - 8 / 17))
    assert zs.quirk("pixels within 0.01 of the AVG rounding boundary",
                    "8214 sampled") == "0"
    # An even count reaches it, which is why the reference carries slices 1-2.
    assert 0.5 in {(k % 2) / 2 for k in range(2)}


def test_np_round_diverges_from_ij1s_rounding():
    """The mistake a reimplementation actually makes.

    ij1 writes `(short)(value+0.5f)` — round half **up**. `np.round` rounds half to
    **even**, so it disagrees on every mean ending in .5, and disagrees in the
    direction that looks like a rounding-mode nicety rather than a bug.
    """
    pair = np.array([[[254, 650, 798, 2924]], [[255, 651, 799, 2925]]], dtype=np.uint16)
    assert list(zs.ij1_avg(pair)[0]) == [255, 651, 799, 2925]
    assert list(zs.f64_avg(pair)[0]) == [255, 651, 799, 2925]
    assert list(zs.banker_avg(pair)[0]) == [254, 650, 798, 2924]


def test_the_probe_rays_show_round_half_up_on_fijis_own_pixels():
    """Four probes where the two-slice mean ends in .5, from the real image."""
    halves = [p for p in PROBES if p["mean2F64"].endswith(".5")]
    assert halves, "no probe reached the rounding boundary"
    for p in halves:
        mean2 = float(p["mean2F64"])
        assert int(p["AVG@1-2"]) == int(mean2 + 0.5), (
            f"({p['x']},{p['y']}) mean {mean2} -> {p['AVG@1-2']}, "
            f"half-to-even would give {int(np.round(mean2))}")


def test_max_is_order_independent_so_only_the_source_list_pins_the_order():
    """Stated as an executable claim, since the whole digest strategy rests on it."""
    planes = np.array([[[7, 1]], [[3, 9]], [[5, 4]]], dtype=np.uint16)
    assert list(planes.max(axis=0)[0]) == list(planes[::-1].max(axis=0)[0])
    assert zs.md5_plane(planes.max(axis=0)) == zs.md5_plane(planes[::-1].max(axis=0))


# ---------------------------------------------------------------------------
# Against the files themselves
# ---------------------------------------------------------------------------

def slice_folder() -> pathlib.Path:
    why = zs.fixture.absent(zs.DEFAULT_FOLDER)
    if why:
        pytest.skip(why)
    return zs.DEFAULT_FOLDER


@pytest.fixture(scope="module")
def planes() -> np.ndarray:
    folder = slice_folder()
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
    from pyfiji.ij1 import pgm_reader
    names = [n for n in zs.slice_files(folder) if n.endswith(".pgm")]
    out = np.empty((len(names), 2862, 4302), dtype=np.uint16)
    for i, name in enumerate(names):
        out[i] = pgm_reader.open_file(folder / name)[0]
    return out


def test_pyfijis_pgm_reader_matches_all_seventeen_source_planes_in_order(planes):
    """The separability claim, made real: a wrong read is now distinct from a
    wrong projection, and this half already passes."""
    assert [zs.md5_plane(p) for p in planes] == SRC


def test_the_max_projection_is_reachable(planes):
    assert zs.md5_plane(planes.max(axis=0)) == REF["MAX"]["planeMd5"]


def test_float64_reaches_the_same_bytes_as_ij1s_float32_on_this_data(planes):
    """Both AVG cases — so the licence to use float64 is measured, not assumed.

    It holds here because no mean comes near the boundary. It is not a general
    licence, and a stack whose slice count makes .5 reachable has to be re-measured.
    """
    for case, sub in (("AVG", planes), ("AVG@1-2", planes[:2])):
        assert zs.md5_plane(zs.ij1_avg(sub)) == REF[case]["planeMd5"]
        assert zs.md5_plane(zs.f64_avg(sub)) == REF[case]["planeMd5"]


def test_half_to_even_would_pass_the_milestones_own_case_and_fail_the_even_one(planes):
    """The trap, quantified: right on all 12.3 M pixels of the stack the milestone
    actually projects, wrong on 3,078,775 of a two-slice average."""
    assert zs.md5_plane(zs.banker_avg(planes)) == REF["AVG"]["planeMd5"]
    wrong = zs.banker_avg(planes[:2])
    assert zs.md5_plane(wrong) != REF["AVG@1-2"]["planeMd5"]
    assert int(np.count_nonzero(wrong != zs.ij1_avg(planes[:2]))) == 3078775
