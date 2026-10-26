"""#45's other ten rows, each against Fiji's own two cells — and the gate that decides six.

#49 proved the machinery on `Bat Cochlea Volume`, the one row with no branches. Every row
here was chosen because it has one, and after this **every row of `File ▸ Open Samples`
that can open, opens**: eleven images and twenty-five named refusals, with nothing left
answering a click silently.

**Sixteen and twenty since #52**, which built `CompositeImage` and the RGB48 read: the six
rows this file's §7 used to watch refuse are five that open — asserted in
`tests/test_composite_image.py`, not here — and one that stops at its overlay instead. What
§7 keeps is the half that was never about refusing: which images ij1 wraps, and the
conjunction that decides it.

Same bar as #49 and it is worth restating rather than assumed: the **whole** observable
string, both cells, in the reference's own key order, with
`command_survey.observable` raising `Unmeasured` for anything it cannot produce. Nothing
subset, and nothing compared against PyFiji's own consistency — cross-specimen identity is
Fiji's property, read off the `tier` column and never re-derived here.

WHAT THE TEN COST, AND WHAT THEY DID NOT
========================================
**Seven of the ten matched on the first run**, before a line of this file existed. That is
not luck and it is the finding worth recording: #49's seam plus ADR 0012's TIFF reader
already carried four plain 8-bit stacks at four sizes, a single 16-bit image, two 24-bit
RGB stacks and a fifty-*frame* stack — including their calibration, their display ranges
and their derived window frames. What #50 actually had to build was three things:

1. **`img.prop`** — three rows carry an `Info` string in their TIFF header and the key is
   in their cell, so `command_survey` had to grow a twenty-eighth produced key or three
   whole cells could not be compared at all. See `prop_string`.
2. **The `CompositeImage` gate, on the description rather than on the channel count.** It
   used to test `n_channels > 1` alone, which is not ij1's condition and refuses a file ij1
   opens. `test_the_gate_needs_the_description_and_not_just_the_count` is the one that
   would have caught it.
3. **RGB48, refused by name instead of by ValueError.** `HeLa Cells (48-bit RGB)` used to
   die inside `ArrayPlanes` with *"expected a 2-D plane … got 4 dimensions"* — a true
   sentence about the wrong subject.

THE ONE PIECE OF ARITHMETIC THAT IS NEW
=======================================
`M51 Galaxy (16-bits)` is the only **single image** among the eleven, and its frame is
`+60` tall where every stack's is `+82`. The 22 between them is the slider band —
`SELECTOR_HEIGHT + VGAP` — and the point of
`test_m51s_window_is_sixty_taller_because_it_has_no_slider_band` is that nothing here knows
the row's name: the band comes from `stack_size() > 1`, which is the same test
`ImagePlus.show` uses to pick `StackWindow` over `ImageWindow`.

Everything else about the frame was already closed by #49 against five measured cases. The
ten add five more and one of them is the contrast #49 could not draw: `Bat Cochlea Volume`
is 121 px wide and gets `+32`, and all ten of these are at least 128 and get `+26`.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402
import fiji_rows                                                   # noqa: E402

from pyfiji.ij1 import composite_image, executer, image_window      # noqa: E402
from pyfiji.ij1 import opener, url_opener                           # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed              # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

#: The ten, in the order #50's own table lists them. Held as labels alone: everything else
#: a test needs — the argument, the cells, the tier — comes out of the command table or the
#: reference, so a row cannot be described here in a way that disagrees with either.
TEN = ["Bat Cochlea Renderings", "MRI Stack", "T1 Head Renderings",
       "Malaria Sporozoites (9.2MB)", "M51 Galaxy (16-bits)", "T1 Head (16-bits)",
       "Fly Brain", "First-instar brain (6.3MB)", "Sintered Alumina (2.6MB)",
       "Tracks for TrackMate (807K)"]

ROWS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, made automatic for this file.

    Shared with `test_bat_cochlea_volume.py`; see that fixture for what it restores. A
    `conftest` fixture cannot be autouse without running for the whole suite, so opting in
    is a line here.
    """


@pytest.fixture(scope="session")
def cached_ten(cached_sample):
    """All ten samples in the build tree, verified once for the session.

    **Fails by name, never skips** — `cached_sample`'s own rule. Session-scoped because
    the ten come to 21 MB and re-digesting them per test would dominate the run.
    """
    return [cached_sample(label) for label in TEN]


@pytest.fixture
def ran(request, tmp_path, cached_ten):
    """`(label, which)` -> the precondition for that specimen, then that row.

    The precondition is re-established per case rather than shared, which is what ADR 0014
    does between rows: it is stateful — two windows, a selection, an overlay, a threshold,
    an armed undo slot — and a row that inherited another row's leftovers would be measured
    against a state Fiji never had.
    """
    label, which = request.param
    _opened(label, which, tmp_path)
    return label, which


def _row_cases():
    """The 20 `(label, specimen)` pairs, named so a failure reads as one row and one cell."""
    return [pytest.param((label, which), id=f"{label}-{which}")
            for label in TEN for which in ("a", "b")]


def _opened(label, which, tmp_path):
    """Precondition, then the row, then the image it left in front. For non-`ran` tests."""
    cs.precondition(which, tmp_path / which)
    executer.run(label)
    return WindowManager.current_image


def _cell(label, which="a"):
    """One row's recorded after-side cell as `{key: value}`, for reading one key out.

    The whole-cell comparison above deliberately keeps the cell **ordered** — that is what
    makes it a comparison of the whole thing — so this is the other view, used only where a
    test needs one field of Fiji's answer to hold a derivation against.
    """
    return dict(cs.cell_keys(ROWS[label]["after_a" if which == "a" else "after_b"]))


# ---------------------------------------------------------------------------
# 1. The ticket: ten rows, twenty whole cells
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ran", _row_cases(), indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** Every key of every cell, byte for byte, in the reference's order.

    `after_a`/`after_b` and not `obs_a`/`obs_b`, for the reason ADR 0014's *"What running
    it moved"* gives and #49's own test spells out: the `obs` columns are the readable diff
    `field=before>after`, and a before-value belongs to the precondition, which differs
    between the specimens by construction.

    The key counts differ per row and that is the interesting part — 21 for a plain stack,
    22 once calibration or a property digest joins, 25 for `T1 Head (16-bits)` (which also
    moves `img.slice` and `img.pos`) and 26 for `Fly Brain` (which moves `img.lut` too,
    being the only RGB row that also jumps slice). The count is asserted against the cell
    itself rather than a literal, so the assertion is *"all of it"* and cannot quietly
    become *"the ones we recognised"*.
    """
    label, which = ran
    cell = ROWS[label]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert 21 <= len(keys) <= 26, keys
    assert cs.observable(keys) == cell


@pytest.mark.parametrize("label", TEN)
def test_every_key_of_every_cell_is_one_the_serialiser_produces(label):
    """The precondition for the test above — that nothing raises `Unmeasured`.

    Separated out so a cell that grows a key PyFiji has not built fails *here*, naming the
    key, rather than inside a whole-cell comparison whose message is a 600-character diff.
    `img.prop` was exactly this case before #50 produced it.
    """
    for column in ("after_a", "after_b"):
        keys = {key for key, _ in cs.cell_keys(ROWS[label][column])}
        assert keys <= cs.PRODUCED, sorted(keys - cs.PRODUCED)


@pytest.mark.parametrize("label", TEN)
def test_both_recorded_cells_are_identical_which_is_fijis_property_not_ours(label):
    """The tier, read off the reference and never derived from PyFiji.

    ADR 0014 calls this assertion vacuous *when made about PyFiji* — an unbuilt row passes
    it. Made about the two **recorded** cells it is the measurement that says the row is
    invariant, and a re-probe that ever recorded two different cells would fail here and
    demand the row be promoted rather than silently weakening the test above.
    """
    row = ROWS[label]
    assert row["tier"] == "invariant"
    assert row["after_a"] == row["after_b"]
    assert row["outcome_a"] == row["outcome_b"] == "OK"


# ---------------------------------------------------------------------------
# 2. The registry: eleven built, twenty-five refusing, nothing silent
# ---------------------------------------------------------------------------

def test_all_eleven_rows_are_registered_from_the_command_table():
    """Criterion 9's first half, and the reason the argument is not written down twice.

    `_register_builtins` reads each argument out of the same command table the refusals'
    class name comes from, so this checks the *loop* rather than a literal list: a label in
    `OPEN_SAMPLES_BUILT` gets `URLOpener` at whatever `sample_name` found. A hand-written
    argument could have pointed a row at a different sample under the right label, which is
    the one kind of drift no assertion about the registration alone could see — so the
    arguments are checked against the reference's `arg` column, which is what Fiji itself
    ran.
    """
    from pyfiji.ij1.url_opener import URLOpener

    # Sixteen since #52 — the eleven of #45's scope plus its five composites — eighteen
    # since #55, whose two are the `.dcm.zip` rows, thirty-four since #57, which built every
    # row the JDK decodes, and **all thirty-six since #60**, whose two carry the overlays.
    # The loop is what this checks, so the count is the one thing written down — and it is
    # now the same number as the submenu's own row count, which the next test asserts from
    # the other side.
    assert len(executer.OPEN_SAMPLES_BUILT) == 36
    for label in executer.OPEN_SAMPLES_BUILT:
        factory, arg = executer.COMMANDS[label]
        assert factory is URLOpener, label
        # Per label as of #141. These 36 are the case that keeps `BUILT_LABELS` scoped to
        # `MENU_ROWS`: they are registered by `executer.register_open_samples`' loop over the
        # command table, so naming them in a tuple would be the typed list ADR 0014:147 forbids,
        # and `is_built`'s `label not in rows` fallthrough is where that is written down.
        assert cs.is_built(factory, label), label
        assert arg == ROWS[label]["arg"], label


def test_built_and_refusing_partition_all_thirtysix_sample_rows(app):
    """Criterion 9's second half: **nothing is left over**.

    The two sets are the only thing standing between a row and a silent no-op, so the
    property that matters is not their sizes but that they are disjoint and exhaustive over
    the submenu's own 36 names. `NotBuilt` is therefore unreachable through this submenu —
    asserted rather than asserted-about, since the loop still has that arm and a row Fiji
    adds tomorrow would land in it.

    **Since #60 one side of the partition is empty**, which does not weaken the claim: the
    exhaustiveness is still what is asserted, and it is now asserted against a `BUILT` set
    that has to cover all 36 on its own. A row Fiji adds tomorrow fails here whichever arm
    it lands in.
    """
    # Six of the 36 are Fiji's — five from `plugins/Samples_-2.0.3.jar` and
    # `plugins/TopoJ_-2.0.1.jar` and one through `fiji_hooks`' class-path sweep — so a bare
    # tree has 30 (ADR 0017 §4), and #68 took the list of them out of `ij1/menus.py`. Since
    # #236 `tests/fiji_rows.py` builds a window against the install rather than replaying
    # the measurement, so the partition is over the rows Fiji's own jars supply.
    fiji_rows.needs_install()
    fiji_rows.build()
    labels = {label for label, _name in url_opener.sample_image_rows()}
    assert len(labels) == 36
    assert not executer.OPEN_SAMPLES_BUILT & set(executer.OPEN_SAMPLES_GAPS)
    assert executer.OPEN_SAMPLES_BUILT | set(executer.OPEN_SAMPLES_GAPS) == labels
    assert executer.OPEN_SAMPLES_GAPS == {}


def test_the_survey_tool_reports_all_thirtyseven_running_and_none_refusing(capsys):
    """Criterion 9's third half — **out of the tool's own mouth**, not recomputed here.

        42 rows: 37 run, 0 refuse by name, 5 answer with nothing

    #50 asks that *"the survey tool reports twelve registered rows and twenty-five named
    refusals under this path"*, and until this ticket it reported no such thing: the closest
    was a global `runs 30`, which cannot say whether one submenu is finished. So the pane
    gained the line, and this asserts the line rather than the arithmetic behind it —
    otherwise the criterion would be met by a test and not by the tool.

    Nineteen and not eighteen: `Cache Sample Images ` runs too and opens no image, which is
    #48's row and the reason `url_opener`'s docstring has a section about evidence without
    an observable. The five that answer with nothing are ij1's own macro rows, whose
    command-table entry names a `.ijm` file rather than a class.

    It read 12 and 25 until #52, 17 and 20 until #55, 19 and 18 until #57 and 35 and 2
    until #60, and the line moving with the registry rather than being edited to match is
    the property: the tool counts `OPEN_SAMPLES_BUILT` and `OPEN_SAMPLES_GAPS`, so a ticket
    that builds rows without moving them between the two sets fails here.
    """
    cs.pane_pyfiji(cs.Report())
    printed = capsys.readouterr().out
    # **31 and not 42 without an install**, and the eleven missing are the six jar rows
    # plus the five `.ijm` scripts — ADR 0017 §4, and #68's deletion of the table that
    # stood in for them. What the tool asserts is unchanged: the three outcomes partition
    # whatever the submenu holds.
    assert "31 rows: 31 run, 0 refuse by name, 0 answer with nothing" in printed
    # And the tool's numbers are the registry's, which is what makes the line evidence
    # about PyFiji rather than a sentence in a tool.
    assert len(executer.OPEN_SAMPLES_BUILT | {"Cache Sample Images "}) == 37
    assert executer.OPEN_SAMPLES_GAPS == {}


def test_the_four_absolute_urls_skip_the_images_location_preference(monkeypatch):
    """Criterion 7 — `imageURL`'s `indexOf("://")>0` arm, on the four rows that take it.

        return urlOrName.indexOf("://")>0 ? urlOrName : Prefs.getImagesURL()+urlOrName;

    Four of the ten carry a whole URL rather than a name. The test that they are not glued
    onto the preference is made by **moving the preference**: with `getImagesURL` pointed
    somewhere impossible, a row that concatenated would produce that host and a row that
    did not is untouched. Asserting `image_url(u) == u` alone would pass against a
    preference that happened to be empty, which is the shape of an expectation that moves
    with its subject.

    `images.location` is read out of `IJ_Props.txt` rather than persisted, so the seam is
    `prefs.get_images_url` — the function `image_url` actually calls — and not a key.
    """
    from pyfiji.ij1 import prefs

    absolute = [label for label in TEN if "://" in ROWS[label]["arg"]]
    assert len(absolute) == 4
    monkeypatch.setattr(prefs, "get_images_url", lambda: "http://nowhere.invalid/")
    for label in absolute:
        url = ROWS[label]["arg"]
        assert url_opener.image_url(url) == url
    # And the other six go the other way, which is what makes the test a discrimination.
    for label in TEN:
        if "://" not in ROWS[label]["arg"]:
            assert url_opener.image_url(ROWS[label]["arg"]).startswith(
                "http://nowhere.invalid/")


# ---------------------------------------------------------------------------
# 3. The single image, and the frame arithmetic it distinguishes
# ---------------------------------------------------------------------------

def test_m51_is_the_only_single_image_among_the_eleven(tmp_path):
    """Read off the cells, so the premise the next test rests on is measured.

    `img.n=1` on exactly one row of the ten, and `Bat Cochlea Volume` is a 114-slice stack —
    so one of eleven. Without this the frame test below would be asserting a branch nothing
    in scope takes, and would keep passing if a later re-probe changed which row that was.
    """
    singles = [label for label in TEN if _cell(label)["img.n"] == "1"]
    assert singles == ["M51 Galaxy (16-bits)"]
    assert _cell(singles[0])["img.dims"] == "1,1,1"
    assert _cell("Bat Cochlea Volume")["img.n"] == "114"
    # And PyFiji really opens it as one plane, which is the fact the frame arithmetic keys
    # off — a reference-only assertion here would leave that untested.
    assert _opened(singles[0], "a", tmp_path).stack_size() == 1


def test_m51s_window_is_sixty_taller_because_it_has_no_slider_band(tmp_path):
    """Criterion 2 — the single-image frame, **derived from the stack size**.

    `frame_size(320, 510)` with no selectors is 510 + 60; with one it is 510 + 82. The 22
    between them is `slider_height((SELECTOR_HEIGHT,))` — the band plus its VGAP — and
    every term of the 60 is `ImageLayout.preferredLayoutSize`'s: `2*VGAP` plus the frame's
    own `31 + 8`, with `textGap` added by `getInsets` and taken straight back out because
    `window_height` already counts it.

    **Nothing here mentions the row.** The band is chosen by `stack_size() > 1`, which is
    the same test `ImagePlus.show` uses to pick `StackWindow` over `ImageWindow` — so the
    two cases are one derivation with a different argument, not a special case for M51.
    That is the difference between this passing and this passing *for a reason*.
    """
    band = (image_window.SELECTOR_HEIGHT,)
    single = image_window.frame_size(320, 510, 1.0, ())
    stacked = image_window.frame_size(320, 510, 1.0, band)
    assert single == (346, 570)                       # what Fiji recorded for M51
    assert stacked[1] - single[1] == image_window.slider_height(band) == 22
    assert single[1] - 510 == 60
    assert stacked[1] - 510 == 82

    # And the row really takes the first branch, through the harness's own `show`.
    imp = _opened("M51 Galaxy (16-bits)", "a", tmp_path)
    assert imp.stack_size() == 1
    assert imp.win.bounds() == (1576, 153, 346, 570)


@pytest.mark.parametrize("label", TEN)
def test_the_frame_closes_on_every_one_of_the_ten(label, tmp_path):
    """Each row's `img.win`, from `place_window` rather than from the cell.

    Ten more cases for arithmetic #49 closed against five, and they are worth having
    because they span the width term: 128 px (`Tracks`, exactly `MIN_WIDTH`, so no margin)
    up to 320 (`M51`). All ten get `+26` of frame width where `Bat Cochlea Volume`'s 121 px
    gets `+32` — see `test_only_a_narrow_image_gets_the_small_image_margin`.

    The position is the cascade's third step and identical on all ten, which is itself a
    finding: the precondition opens two windows before the row, so `1552 + 2*12` and
    `121 + 2*16` is `1576,153` for every row in the reference.
    """
    imp = _opened(label, "a", tmp_path)
    want = _cell(label)["img.win"]
    assert ",".join(str(v) for v in imp.win.bounds()) == want
    band = (image_window.SELECTOR_HEIGHT,) if imp.stack_size() > 1 else ()
    assert image_window.frame_size(imp.width, imp.height, 1.0, band) == imp.win.bounds()[2:]


def test_only_a_narrow_image_gets_the_small_image_margin():
    """The `+32`/`+26` contrast #49 asserted from one side and #50 can assert from both.

        extraWidth = (int)((MIN_WIDTH - imp.getWidth()*mag)/2.0);

    121 px is 7 short of `MIN_WIDTH` and `(int)` truncates, so `Bat Cochlea Volume` gets 3
    a side and a `+32` frame. All ten rows here are at least 128, so all ten get 0 and
    `+26` — including `Tracks for TrackMate (807K)` at exactly 128, which is the boundary
    and the case an off-by-one would move.
    """
    assert image_window.small_image_margins(121, 154) == (3, 0)
    assert image_window.small_image_margins(128, 128) == (0, 0)
    assert image_window.frame_size(121, 154, 1.0, ())[0] - 121 == 32
    for label in TEN:
        cell = _cell(label)
        w, frame_w = int(cell["img.w"]), int(cell["img.win"].split(",")[2])
        assert w >= image_window.MIN_WIDTH, label
        assert frame_w - w == 26, label


# ---------------------------------------------------------------------------
# 4. The mid-stack jump, the frames, and the renamed entry
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("label,slices,middle", [("Fly Brain", 57, 28),
                                                ("T1 Head (16-bits)", 129, 64)])
def test_two_rows_open_at_the_middle_slice_from_nslices_over_two(label, slices, middle,
                                                                 tmp_path):
    """Criterion 3 — `URLOpener.java:58-60`, and the division is the point.

        String title = imp.getTitle();
        if (title!=null && (title.startsWith("flybrain") || title.startsWith("t1-head")))
            imp.setSlice(imp.getStackSize()/2);

    **Integer division, and both stacks are odd**, which is what makes 28 of 57 and 64 of
    129 evidence rather than coincidence: Java's `/` truncates, so the "middle" of 57 is 28
    and not 29. `middle` is derived here — `slices // 2` — and then checked against the
    literal the reference recorded, so this fails if either the arithmetic or the reading
    drifts.

    The guard is on the **title prefix**, which is the zip entry's name and not the row's
    label: `flybrain.tif` and `t1-head.tif` both start with what ij1 tests for.
    """
    assert slices // 2 == middle
    imp = _opened(label, "a", tmp_path)
    assert imp.stack_size() == slices
    assert imp.current_slice == middle
    cell = _cell(label)
    assert cell["img.slice"] == str(middle)
    assert cell["img.pos"] == f"1,{middle},1"


def test_the_other_eight_rows_do_not_take_the_jump(tmp_path):
    """The negative half, without which the branch above could be unconditional.

    Two halves, and the second is live. Read off the reference first: `img.slice` appears in
    a cell only when the row moved it, and only two of the ten did — and the title-prefix
    test lines up with that exactly, which is what says the guard is on the prefix rather
    than on something else the two rows share. The eight that do not jump are stacks of 27 to
    300 slices, so they are not silent for want of somewhere to jump to.

    Then the live half, on the longest of the eight: `Malaria Sporozoites` has 300 slices
    and opens on **slice 1**. Without it this whole test would be a statement about the
    reference and none about PyFiji, and an `imp.set_slice(n // 2)` with the guard dropped
    would pass it.
    """
    jumped = [label for label in TEN if "img.slice" in _cell(label)]
    assert sorted(jumped) == ["Fly Brain", "T1 Head (16-bits)"]
    for label in TEN:
        title = _cell(label)["img.title"]
        assert title.startswith(("flybrain", "t1-head")) == (label in jumped), label
    imp = _opened("Malaria Sporozoites (9.2MB)", "a", tmp_path)
    assert imp.stack_size() == 300
    assert imp.current_slice == 1
    assert not imp.title.startswith(("flybrain", "t1-head"))


def test_tracks_opens_fifty_frames_and_not_fifty_slices(tmp_path):
    """Criterion 4 — `dims=1,1,50`, which comes from the header and not from the count.

    `FakeTracks.tif` has 50 pages and its ImageJ description says `frames=50`, so
    `FileOpener.setCalibration`'s dimension block (`:467-482`) puts them on the *t* axis.
    A reader that assumed pages are slices would produce `1,50,1` — the same 50-slice stack
    on screen, the same digest, and a wrong cell in one field.

    The product test is ij1's own guard and is what makes the three keys safe to trust:
    `channels*slices*frames == stackSize` or the header is ignored entirely.
    """
    imp = _opened("Tracks for TrackMate (807K)", "a", tmp_path)
    assert imp.stack_size() == 50
    assert imp.dimensions()[2:] == (1, 1, 50)
    assert _cell("Tracks for TrackMate (807K)")["img.dims"] == "1,1,50"
    # And it is the **only** row whose planes are frames, so `1,1,50` is a choice the
    # reader made about this header rather than something every 50-page stack would get.
    # The other nine put their planes on z, which is where a reader with no `frames=`
    # handling would have put these fifty too.
    assert [label for label in TEN
            if _cell(label)["img.dims"].split(",")[2] != "1"] == [
        "Tracks for TrackMate (807K)"]


def test_sintered_alumina_is_titled_by_its_entry_and_named_by_its_archive(tmp_path):
    """Criterion 5 — the zip-entry rule at its least guessable.

        img.title = TopoJSample_Sintered_Alumina.tif    the entry, from openTiff(zis, name)
        img.fi    = …/Sintered_Alumina.tif.zip          the archive, from :1069-1076

    Every zipped sample has these two identities and on the other fifteen they agree up to
    the extension, so this is the one row where a reader that used the archive's name for
    the title would look right everywhere else. `openZip` reads
    `zis.getNextEntry().getName()` for the title and then overwrites the `FileInfo`'s name
    with the archive's, four lines apart.
    """
    imp = _opened("Sintered Alumina (2.6MB)", "a", tmp_path)
    assert imp.title == "TopoJSample_Sintered_Alumina.tif"
    fi = imp.original_file_info()
    assert fi.file_name == "Sintered_Alumina.tif.zip"
    assert fi.file_format == opener.FORMAT_ZIP_ARCHIVE
    # And the archive really does hold a differently-named entry, so the two identities
    # are not the same string arriving twice.
    assert not fi.file_name.startswith(imp.title.split(".")[0])


# ---------------------------------------------------------------------------
# 5. Calibration, and the unit that changes on the way in
# ---------------------------------------------------------------------------

def test_six_of_the_ten_carry_calibration_and_all_six_match(tmp_path):
    """Criterion 6 — all seven fields of `img.cal`, on each of the six.

        pixelWidth, pixelHeight, pixelDepth, unit, fps, frameInterval, getFunction()

    **`fps` comes before `frameInterval`** in the reference's field order, which the
    ticket's prose has the other way round and the JavaScript settles: `Malaria
    Sporozoites` records `7.000007000007` in field five and a zero in field six, and
    `Tracks` is the only row with both non-zero, so the two are separable on the evidence
    rather than by reading.

    The pixel sizes are `1.0/(num/den)` over the resolution tag — two divisions, not one,
    for the reason `opener._reciprocal` gives — which is why `T1 Head`'s 666666/1000000
    reports `1.5000015000015001` and not `1.5`.
    """
    calibrated = [label for label in TEN
                  if "img.cal" in _cell(label)]
    assert len(calibrated) == 6
    for label in calibrated:
        imp = _opened(label, "a", tmp_path)
        want = _cell(label)["img.cal"]
        assert cs.cal_string(imp.calibration) == want, label
    # Two of the seven fields are only exercised by one row each, so name them.
    tracks = _cell("Tracks for TrackMate (807K)")["img.cal"]
    assert tracks.split(",")[4:6] == ["1", "1"]          # fps and frameInterval both live
    malaria = _cell("Malaria Sporozoites (9.2MB)")["img.cal"]
    assert malaria.split(",")[4:6] == ["7.000007000007", "0"]


def test_um_becomes_the_micro_sign_and_micron_is_left_alone(tmp_path):
    """`Calibration.sanitizeUnit`, and the asymmetry is the whole test.

    `unit=um` in a TIFF header opens calibrated in **µm** — the string on disk and the
    string on screen differ — while `unit=micron` is passed through untouched. Two of the
    ten rows sit on either side of that: `Fly Brain` and `Sintered Alumina` are written
    `um` and read `µm`, and `First-instar brain` is written `micron` and stays `micron`.

    Without the second row the rule would look like *"normalise anything micrometre-ish"*,
    which is what a reimplementation invents. Asserted through the cells, so the evidence
    is Fiji's own reading and not this file's opinion of `sanitizeUnit`.
    """
    assert opener._sanitize_unit("um") == "µm"
    assert opener._sanitize_unit("micron") == "micron"
    assert opener._sanitize_unit("") == "pixel"
    units = {label: _cell(label).get("img.cal", ",,,-")
             .split(",")[3] for label in TEN}
    assert units["Fly Brain"] == "µm"
    assert units["Sintered Alumina (2.6MB)"] == "µm"
    assert units["First-instar brain (6.3MB)"] == "micron"
    assert units["Tracks for TrackMate (807K)"] == "pixel"
    # And the live calibration agrees with the cell, on the row whose header says `um`.
    imp = _opened("Fly Brain", "a", tmp_path)
    assert imp.calibration.unit == "µm"


def test_the_display_range_is_the_headers_where_there_is_one_and_the_pixels_where_not(
        tmp_path):
    """`FileOpener.java:453-461` against `Opener.java:905-911`, on three 16-bit rows.

    Two paths reach `img.dmin`/`img.dmax` and the ten carry one row for each:

    * `T1 Head (16-bits)` (`min=3.0 max=521.0`) and `Sintered Alumina` (`0.0`/`4095.0`)
      have the range in their ImageJ description, and the header **wins over** the
      autoscale that ran first.
    * `M51 Galaxy (16-bits)` has no such lines, so its `0..10106` is slice 1's own extent
      — and it being a single-image file means slice 1 *is* the stack.

    The guard is on **both** values being zero (`!(min==0&&max==0)`), so a legitimate 0..0
    image cannot be told from an absent header and keeps the autoscale. `Sintered Alumina`
    is the row that shows the guard is not `min!=0`: its recorded minimum is 0.

    **Both halves are asserted against a live open**, not just read off the reference: the
    header rows must come back at the header's range, and `M51`'s must come back at its own
    pixels' extent, which is checked by computing that extent here. Reading the TSV alone
    would restate Fiji's answer without asking PyFiji anything.
    """
    for label, want in [("T1 Head (16-bits)", (3.0, 521.0)),
                        ("Sintered Alumina (2.6MB)", (0.0, 4095.0)),
                        ("M51 Galaxy (16-bits)", (0.0, 10106.0))]:
        imp = _opened(label, "a", tmp_path)
        assert imp.display_range() == want, label
        assert (_cell(label)["img.dmin"], _cell(label)["img.dmax"]) == (
            cs.js_number(want[0]), cs.js_number(want[1])), label
        # And the two paths really are different paths, told apart by the header: the two
        # above name their range in the description, `M51` does not and gets its pixels'.
        header_range = (imp.original_file_info().description or "").count("min=")
        assert header_range == (0 if label.startswith("M51") else 1), label
    # `M51`'s 0..10106 is slice 1's own extent — computed, so this is a derivation and not
    # a second reading of the same cell.
    plane = imp.planes.plane(0, 0, 0)
    assert (float(plane.min()), float(plane.max())) == (0.0, 10106.0)

    # The eight 8-bit and RGB rows all end at 0..255, which is the processor's fixed range
    # and not a measurement — named so the three above are not read as three of ten.
    for label in TEN:
        if _cell(label)["img.bd"] in ("8", "24"):
            assert (_cell(label)["img.dmin"], _cell(label)["img.dmax"]) == ("0", "255")


# ---------------------------------------------------------------------------
# 6. `img.prop`, the twenty-eighth produced key
# ---------------------------------------------------------------------------

def test_three_rows_carry_an_info_digest_and_the_other_seven_carry_none(tmp_path):
    """`img.prop`, on both sides of its null branch.

    Three of the ten have an `Info` string in their TIFF metadata and
    `FileOpener.java:290-291` puts it in the property map, so their cell reads
    `1:<digest>`. The other seven leave `ImagePlus.getProperties()` null — *"May return
    null"*, `ImagePlus.java:1673` — and their key never enters the after-side union at all,
    because the precondition's specimen reads `none` too and *"did not move"* is what the
    union tests.

    The digests were reproduced from the cached bytes before `prop_string` was written,
    which is what makes the formula the reference's rather than merely plausible.
    """
    with_info = [label for label in TEN
                 if "img.prop" in _cell(label)]
    assert sorted(with_info) == ["Fly Brain", "T1 Head (16-bits)", "T1 Head Renderings"]
    for label in with_info:
        imp = _opened(label, "a", tmp_path)
        want = _cell(label)["img.prop"]
        assert want.startswith("1:"), want
        assert cs.prop_string(imp) == want, label
        assert imp.info is not None
    for label in TEN:
        if label not in with_info:
            assert cs.prop_string(_opened(label, "a", tmp_path)) == "none", label


def test_prop_string_hashes_the_properties_map_and_not_the_setprop_one():
    """The two maps ij1 has, and `getProperties()` returns only the first.

    `setProp` writes `imageProperties` — the string map that survives a TIFF save and that
    `Slice_Label` lives in (`ImagePlus.java:908`, `:1525-1533`) — while `getProperties()`
    returns `properties` (`:1674`). So `img.prop` is blind to every `setProp` key, and a
    serialiser that folded PyFiji's `slice_label_prop` in would make all three rows above
    wrong while looking more thorough.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    imp = ImagePlus.from_array("p", np.zeros((4, 4), np.uint8))
    assert cs.prop_string(imp) == "none"
    imp.slice_label_prop = "Slice_Label=1"
    assert cs.prop_string(imp) == "none"
    imp.info = "hello"
    # The trailing newline is ij1's — `b += ks[i] + "=" + value + "\n"` — so the digest is
    # over a line and not over a bare `key=value`.
    assert cs.prop_string(imp) == "1:" + cs.dstr("Info=hello\n")


# ---------------------------------------------------------------------------
# 7. The CompositeImage gate — which wraps now, and used to refuse
# ---------------------------------------------------------------------------
# #52 built `CompositeImage`, so `url_opener.refuse_composite` is `wrap_composite` and the
# six rows it stopped are five that open plus one that stops further on, at its overlay.
# What survives from #50 is the part that was never about refusing: **which** images ij1
# wraps, and the conjunction that decides it. `tests/test_composite_image.py` is where the
# five rows and the modes are.


def test_the_gate_needs_the_description_and_not_just_the_count():
    """**The one that would have caught the old gate.** `URLOpener.java:44`, both halves.

        else if (imp.getNChannels()>1 && fi!=null && fi.description!=null
                 && fi.description.indexOf("mode=")!=-1)

    A multi-channel image whose ImageJ description has no `mode=` line is shown as a
    **plain** `ImagePlus`, channels and all. An earlier transcription tested
    `n_channels > 1` alone, so it would have wrapped such a file — and no
    `File ▸ Open Samples` row is shaped that way, which is exactly why this has to be a
    constructed case rather than a row.

    Four inputs, and each one flips a single term of ij1's conjunction: no FileInfo, a
    FileInfo with no description, a description without `mode=`, and one with it. Asserted
    on `composite` now rather than on a raise, which is the same conjunction reporting a
    different outcome — and a stronger assertion, because a wrap that happened for the
    wrong reason is visible where a refusal that happened for the wrong reason was not.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    def multichannel(description, with_fi=True):
        imp = ImagePlus.from_array("m", np.zeros((2, 4, 4), np.uint8))
        imp.set_dimensions(2, 1, 1)
        assert imp.n_channels == 2
        if with_fi:
            imp.file_info = opener.FileInfo(file_name="m.tif", description=description)
        return imp

    # Only the fourth wraps. The other three are ij1 opening a plain multi-channel image.
    for imp in (multichannel(None, with_fi=False), multichannel(None),
                multichannel("ImageJ=1.54p\nchannels=2\n")):
        assert not url_opener.wrap_composite("m", imp).composite
    wrapped = url_opener.wrap_composite(
        "m", multichannel("ImageJ=1.54p\nchannels=2\nmode=composite\n"))
    assert wrapped.composite and wrapped.display_mode == composite_image.COMPOSITE
    # And a single-channel image with `mode=` in its description is not wrapped either,
    # which is the count term doing its own half of the work.
    single = ImagePlus.from_array("s", np.zeros((4, 4), np.uint8))
    single.file_info = opener.FileInfo(description="ImageJ=1.54p\nmode=composite\n")
    assert not url_opener.wrap_composite("s", single).composite


def test_the_gate_reads_mode_anywhere_in_the_description_not_only_on_its_own_line():
    """`indexOf`, which is a substring test and not a line test.

    So a description whose only `mode=` sits inside another value's text still wraps, and
    the mode it comes out with is `COLOR` — the default at `:45` — because neither
    `mode=composite` nor `mode=gray` matched. #50 had a helper (`mode_line`) that found the
    line so a refusal message could quote it; with nothing to refuse, the substring rule is
    what is left and it is asserted directly.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    imp = ImagePlus.from_array("m", np.zeros((2, 4, 4), np.uint8))
    imp.set_dimensions(2, 1, 1)
    imp.file_info = opener.FileInfo(
        description="ImageJ=1.44o\nchannels=2\ninfo=see mode=x\n")
    wrapped = url_opener.wrap_composite("m", imp)
    assert wrapped.composite and wrapped.display_mode == composite_image.COLOR
    # `mode=gray` and not `mode=grayscale`: the substring ij1 tests is the shorter one.
    assert composite_image.mode_for("a\nmode=gray\nb") == composite_image.GRAYSCALE
    assert composite_image.mode_for("a\nmode=grayscale\nb") == composite_image.GRAYSCALE
    # A bare `mode` line does not match, because the substring carries the equals sign.
    assert composite_image.mode_for("channels=2\nmode\n") == composite_image.COLOR


def test_the_two_arms_disagree_about_the_default_mode_and_that_is_reachable():
    """`URLOpener.java:45` starts at COLOR; `FileOpener.java:138` starts at COMPOSITE.

    So a 48-bit RGB TIFF with no `mode=` line is **blended** and a multi-channel greyscale
    one with no `mode=` line is not — and `URLOpener`'s RGB48 arm goes further, hard-coding
    `IJ.COMPOSITE` at `:43` rather than consulting the description at all. That last one is
    reachable rather than theoretical: `FileOpener` honoured `mode=color` one layer down,
    `ImagePlus(String)`'s copy list dropped the wrap, and this arm re-wraps as COMPOSITE.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    assert composite_image.mode_for(None) == composite_image.COLOR
    assert composite_image.rgb48_mode_for(None) == composite_image.COMPOSITE
    # **And the substring differs too, not only the default** — `URLOpener:46` tests
    # `mode=composite` while `FileOpener:137` tests `mode=color`, so the two are mirror
    # images rather than one function with two defaults. A draft that shared one helper got
    # `mode=color` wrong on the RGB48 side: no `mode=composite` and no `mode=gray` matched,
    # so it returned its COMPOSITE default where ij1 returns COLOR.
    for desc, on_rgb48, on_sample in (
            ("ImageJ=1.46i\nmode=color\n", composite_image.COLOR, composite_image.COLOR),
            ("ImageJ=1.46i\nmode=composite\n", composite_image.COMPOSITE,
             composite_image.COMPOSITE),
            ("ImageJ=1.46i\nmode=gray\n", composite_image.GRAYSCALE,
             composite_image.GRAYSCALE),
            ("ImageJ=1.46i\nchannels=3\n", composite_image.COMPOSITE,
             composite_image.COLOR)):
        assert composite_image.rgb48_mode_for(desc) == on_rgb48, desc
        assert composite_image.mode_for(desc) == on_sample, desc
    imp = ImagePlus.from_array("h", np.zeros((3, 4, 4), np.uint16))
    imp.set_dimensions(3, 1, 1)
    imp.file_info = opener.FileInfo(file_name="hela-cells.tif",
                                    file_type=IJ1_FILE_TYPES["RGB48"],
                                    description="ImageJ=1.46i\nchannels=3\nmode=color\n")
    wrapped = url_opener.wrap_composite("hela-cells.zip", imp)
    assert wrapped.display_mode == composite_image.COMPOSITE     # :43, not `mode=color`


def test_the_rgb48_arm_ignores_the_channel_count_where_the_second_arm_needs_it():
    """`:42` versus `:44`, the asymmetry that makes them an `if`/`elif`.

    An RGB48 `FileInfo` is wrapped whether or not `nChannels` is 1; the second arm needs
    more than one channel *and* a `mode=`. So a single-channel image with an RGB48 file
    type still becomes a composite — which is what `FileOpener`'s arm always produces, and
    would be an odd state to arrive in any other way.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    imp = ImagePlus.from_array("h", np.zeros((4, 4), np.uint16))
    assert imp.n_channels == 1
    imp.file_info = opener.FileInfo(file_name="hela-cells.tif",
                                    file_type=IJ1_FILE_TYPES["RGB48"])
    assert url_opener.wrap_composite("hela-cells.zip", imp).composite
    # Any other file type falls through to the second arm, which this single channel then
    # fails — so it is left plain.
    imp2 = ImagePlus.from_array("h", np.zeros((4, 4), np.uint16))
    imp2.file_info = opener.FileInfo(file_name="h.tif",
                                     file_type=IJ1_FILE_TYPES["GRAY16_UNSIGNED"])
    assert not url_opener.wrap_composite("h.tif", imp2).composite


def test_the_48bit_rgb_row_stopped_twice_and_now_opens_through_both_doors(
        tmp_path, cached_sample):
    """The row's two refusals, in the order they were retired.

    `hela-cells.tif` is one page with three 16-bit samples per pixel, so `TiffDecoder`'s
    SamplesPerPixel arm upgrades `GRAY16_UNSIGNED` to `RGB48`. **#52** built
    `opener.rgb48_channels` and the read stopped one level further on, at the **overlay**,
    whose single ROI is a `TextRoi` — so the message had to stop saying RGB48, which is what
    this test used to assert. **#60** built `TextRoi.updateBounds` and there is nothing left
    to stop at.

    Still asserted through **both doors**, the reader and the row, and that is what the two
    refusals taught: they agreed on a sentence that became wrong, and a test checking only
    one door would have let the other keep it. The same argument applies to an open — the
    two doors have to produce the same overlay, or one of them is reading a different file.
    """
    path = cached_sample("HeLa Cells (48-bit RGB)")
    cs.precondition("a", tmp_path / "a")
    want = _cell("HeLa Cells (48-bit RGB)")["img.ovl"]
    for door in (lambda: opener.open_zip(path),
                 lambda: url_opener.open_sample("hela-cells.zip")):
        assert cs.overlay_string(door()) == want


#: `ij/io/FileInfo.java`'s `fileType` numbers, **typed out from the Java** rather than
#: imported from `opener`. That is the whole point of the table: a test that wrote
#: `opener.TYPE_GRAY16_UNSIGNED` on both sides would compare the module against itself and
#: pass whatever the number was — which is exactly how `TYPE_GRAY16_UNSIGNED = 1` survived
#: into a review, when `FileInfo.java:18` says 2 and 1 is `GRAY16_SIGNED`. `CONTEXT.md`'s
#: twenty-eighth and hundred-and-thirty-fourth cautions, in one place.
IJ1_FILE_TYPES = {"GRAY8": 0, "GRAY16_SIGNED": 1, "GRAY16_UNSIGNED": 2,
                  "GRAY32_INT": 3, "GRAY32_FLOAT": 4, "COLOR8": 5, "RGB": 6,
                  "RGB_PLANAR": 7, "BITMAP": 8, "ARGB": 9, "BGR": 10,
                  "GRAY32_UNSIGNED": 11, "RGB48": 12, "GRAY12_UNSIGNED": 13,
                  "GRAY24_UNSIGNED": 14, "BARG": 15, "GRAY64_FLOAT": 16,
                  "RGB48_PLANAR": 17, "ABGR": 18, "CMYK": 19, "GRAY10_UNSIGNED": 20}


def test_every_transcribed_file_type_number_is_the_one_fileinfo_declares():
    """The constants, against the Java — because the module cannot be its own witness.

    Ten of `FileInfo`'s twenty-one `fileType` values are transcribed in `opener`, and a
    wrong number there is invisible: nothing in PyFiji compares `fi.file_type` to Fiji, so
    it would only surface when a later ticket asked ij1 a question about it. This is the
    only assertion in the suite that can catch it, and `IJ1_FILE_TYPES` above is why —
    every number on the right-hand side was read off `FileInfo.java`, not imported.
    """
    transcribed = {name for name in IJ1_FILE_TYPES if hasattr(opener, f"TYPE_{name}")}
    for name in transcribed:
        assert getattr(opener, f"TYPE_{name}") == IJ1_FILE_TYPES[name], name
    # Ten of the twenty-one, so this is a comparison and not an empty loop. `TYPE_NAMES` is
    # `getFileType`'s own table and shares the prefix by accident, which is why the scan is
    # over `IJ1_FILE_TYPES`' names rather than over everything called `TYPE_*`.
    assert len(transcribed) == 10, sorted(transcribed)
    assert len(IJ1_FILE_TYPES) == 21
    # The specific off-by-one this exists for: the two 16-bit types are adjacent numbers
    # and the unsigned one is the larger.
    assert opener.TYPE_GRAY16_UNSIGNED == opener.TYPE_GRAY16_SIGNED + 1 == 2


def test_the_file_type_upgrades_from_three_tags_in_ij1s_own_order():
    """`_file_type` — BitsPerSample decides, then SamplesPerPixel and SampleFormat upgrade.

    The IFD is walked in tag order (258, 277, 339), so each later tag rewrites what an
    earlier one chose — which is why ij1's RGB48 test reads `fileType==GRAY16_UNSIGNED`
    rather than `bitsPerSample==16`, and its float test `==GRAY32_INT` rather than
    `bitsPerSample==32`.

    **The 32-bit rows are the ones a review had to find.** A first attempt sent everything
    but 16 bits to `GRAY8`, so a float TIFF — which ADR 0012's reader opens — recorded a
    type meaning 8-bit grey. Expected values come from `IJ1_FILE_TYPES`, so this test
    cannot agree with a wrong constant.
    """
    class Page:
        """The three tags `_file_type` reads, and nothing else — tifffile's own names."""

        def __init__(self, bits, spp=1, fmt=1):
            self.bitspersample = bits
            self.samplesperpixel = spp
            self.sampleformat = fmt

    T = IJ1_FILE_TYPES
    assert opener._file_type(Page(8)) == T["GRAY8"]
    assert opener._file_type(Page(16)) == T["GRAY16_UNSIGNED"]
    assert opener._file_type(Page(32)) == T["GRAY32_INT"]
    assert opener._file_type(Page(1)) == T["BITMAP"]
    assert opener._file_type(Page(12)) == T["GRAY12_UNSIGNED"]
    assert opener._file_type(Page(10)) == T["GRAY10_UNSIGNED"]
    # SamplesPerPixel upgrades, and only from the two bases ij1 tests.
    assert opener._file_type(Page(8, spp=3)) == T["RGB"]
    assert opener._file_type(Page(16, spp=3)) == T["RGB48"]
    assert opener._file_type(Page(32, spp=3)) == T["GRAY32_INT"]        # no arm for it
    # SampleFormat upgrades after that: 3 is IEEE float, 2 is signed.
    assert opener._file_type(Page(32, fmt=3)) == T["GRAY32_FLOAT"]
    assert opener._file_type(Page(16, fmt=2)) == T["GRAY16_SIGNED"]
    assert opener._file_type(Page(8, fmt=3)) == T["GRAY8"]              # no arm for it
    # ij1 errors for any other BitsPerSample; this raises rather than defaulting.
    with pytest.raises(NotTranscribed, match="Unsupported BitsPerSample"):
        opener._file_type(Page(4))

    # `refuse_file_type` used to sit here, refusing RGB48 on the header alone. #52 read it
    # instead, so what the type now decides is *which arm* `_open_tiff` takes — which the
    # composite tests assert against `hela-cells.tif`'s own recorded cell.
    assert T["RGB48"] == opener.TYPE_RGB48
    assert not hasattr(opener, "refuse_file_type")


def test_the_file_info_carries_the_raw_description_and_the_file_type(tmp_path):
    """The two fields the gate reads, on a row that reaches it and one that does not.

    `description` is the **whole** tag-270 string and not `TiffHeader.props`, because ij1
    tests it with `indexOf` against the text. And `TiffDecoder` leaves it null for a
    description under seven characters (`:206-207`), which is the same bound
    `imagej_props` uses and the reason both guards exist.
    """
    imp = _opened("Fly Brain", "a", tmp_path)
    fi = imp.original_file_info()
    assert fi.description.startswith("ImageJ=1.43d\n")
    assert "mode=" not in fi.description          # so the row opens rather than refusing
    assert fi.file_type == opener.TYPE_RGB        # 24-bit RGB, spp 3 at 8 bits
    assert imp.n_channels == 1                    # and the count term is False as well

    header = opener.TiffHeader()
    assert header.description is None
    assert header.file_type == opener.TYPE_GRAY8


# ---------------------------------------------------------------------------
# 8. The two RGB rows, whose LUT key reads `direct`
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("label", ["Fly Brain", "First-instar brain (6.3MB)"])
def test_the_rgb_rows_report_a_direct_lut_and_a_packed_digest(label, tmp_path):
    """`lutStr`'s second shape, which #49 had no row for.

        if (!(cm instanceof IndexColorModel)) return "direct";

    A `ColorProcessor` carries its colour in the pixels, so there is no palette to hash.
    Both rows are `bd=24` and both record `img.lut=direct`, which is the first measured
    evidence for that arm — #49 could only reach it through an image the test made up.

    And `img.px` for them is over **packed 32-bit ints**, big-endian, with alpha forced to
    0xFF (`color_processor.pack_rgb`). That is four bytes per pixel where the file holds three, so the
    digest would differ from any per-channel hash — it matching is what says the packing is
    ij1's.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    cell = _cell(label)
    assert cell["img.lut"] == "direct"
    assert cell["img.bd"] == "24"
    imp = _opened(label, "a", tmp_path)
    assert imp.image_type == COLOR_RGB
    assert cs.lut_string(imp) == "direct"
    assert cs.stack_digest(imp) == cell["img.px"]
    assert imp.planes.plane(0, 0, 0).dtype == np.uint32
    assert int(imp.planes.plane(0, 0, 0)[0, 0]) >> 24 == 0xFF


# ---------------------------------------------------------------------------
# 9. `CT (16-bit DICOM)` is a TIFF, and was never waiting on DICOM (#51)
# ---------------------------------------------------------------------------
# Found while scoping #51's hand-off, by opening the two `.dcm.zip` archives instead of
# reading their names. #45 classified both DICOM rows off the argument's extension —
# `executer.OPEN_SAMPLES_GAPS`' own comment calls that derivation out as the thing not to
# do — and for one of the two the extension lies about the bytes.

def test_the_ct_row_holds_a_tiff_and_the_cardio_row_holds_a_dicom(cached_sample):
    """One `.dcm.zip` is a DICOM and the other is a big-endian TIFF.

    `ct.dcm.zip` holds a single entry named `ct.dcm.tif` whose first four bytes are
    `MM\0*` — ij1's own big-endian TIFF magic (`TiffDecoder.java`, and PyFiji's
    `get_file_type_bytes`). Whoever built that sample converted it and kept `.dcm` in the
    filename. `cardio.dcm.zip` really is one: `DICM` at offset 128, which is where the
    standard puts it and where `Opener.getFileType` looks.

    So the gap for `CT (16-bit DICOM)` was **not** a DICOM decoder, and saying so was a
    false statement about the file — the row resolves through `openZip` → `openTiff`, the
    same path as the nine `.zip` rows #45 built.

    **Both rows are built as of #55** and neither is in `OPEN_SAMPLES_GAPS` any more, so
    what this keeps is the half that was never about refusing: which archive holds what.
    That is the fact the misclassification turned on, and it is worth a test of its own
    precisely because the *name* still says DICOM on both rows and always will.
    """
    import zipfile

    with zipfile.ZipFile(cached_sample("CT (16-bit DICOM)")) as z:
        assert z.namelist() == ["ct.dcm.tif"]
        assert z.read("ct.dcm.tif")[:4] == b"MM\x00*"

    with zipfile.ZipFile(cached_sample("Cardio (RGB DICOM)")) as z:
        assert z.namelist() == ["Cardio.dcm"]
        assert z.read("Cardio.dcm")[128:132] == b"DICM"

    assert not {"CT (16-bit DICOM)", "Cardio (RGB DICOM)"} & set(executer.OPEN_SAMPLES_GAPS)
    assert {"CT (16-bit DICOM)", "Cardio (RGB DICOM)"} <= executer.OPEN_SAMPLES_BUILT


def test_the_ct_rows_last_two_keys_were_reader_work_and_are_closed(cached_sample, tmp_path):
    """**21 of 23, then all 23** — and the two were the things #55 predicted they were.

    This test used to assert `sorted(differing) == ["img.cal", "img.labels"]`, which is the
    same shape as the precondition's *"eleven of thirteen terms and names the other two"*:
    naming the shortfall is what makes it evidence rather than an impression, and it fails
    the moment somebody builds one of the two without the other. Both are built now, so the
    assertion inverts to the whole cell and keeps the two derivations that were in doubt:

    * **`img.cal`'s seventh field** — `getFunction()`. The file carries `cf=0`, `c0=-32768.0`,
      `c1=1.0`, `vunit=Gray Value`: verbatim `Calibration.setSigned16BitCalibration()`
      (`Calibration.java:495-500`), applied by ImageJ 1.48j because the DICOM header says
      `Pixel Representation: 1`. **Not** its Rescale Intercept and Slope, which are -1024 and
      1 — so a reader that took those would produce a plausible wrong answer.
      `FileOpener.setCalibration:415-427` is what reads the description's block instead.
    * **`img.labels`** — and this one was **not** what the ticket said. #55 predicted *"the
      metadata's `Labels` is `["ct.dcm"]`, a slice label on a single-image TIFF; PyFiji
      leaves it unset"*, and applying it would have been wrong twice over: ij1 puts a lone
      label in the `Slice_Label` **prop** rather than on the stack (`FileOpener.java:162-163`
      versus `openStack`'s `:285-288`, separated by an early return at `:72-73`), and then
      `ImagePlus(String)`'s copy list **drops** the prop (`ImagePlus.java:135-158`). So the
      label Fiji records is the one `getStack()` derives — `title + "\\n" + Info` — whose
      first line is `ct.dcm.tif` where the file's stored label says `ct.dcm`. Four characters,
      two mechanisms, and only a running Fiji settled it
      (`docs/wayfinder/dicom-reference.tsv`).
    """
    cached_sample("CT (16-bit DICOM)")
    cell = ROWS["CT (16-bit DICOM)"]["after_a"]
    keys = [key for key, _ in cs.cell_keys(cell)]

    cs.precondition("a", tmp_path / "a")
    imp = url_opener.open_sample("ct.dcm.zip")

    assert cs.observable(keys) == cell
    assert dict(cs.cell_keys(cell))["img.cal"].split(",")[-1] == "0"   # STRAIGHT_LINE
    assert imp.calibration.coefficients == (-32768.0, 1.0)
    assert imp.slice_label_prop is None
    assert imp.slice_label(1).startswith("ct.dcm.tif\n")
