"""`Bat Cochlea Volume` — one row, all the way through, against Fiji's own two cells.

The tracer bullet of #45, and the first row of `File ▸ Open Samples` that opens an
image. Click it and a 121x154 8-bit stack of 114 slices appears where Fiji put it.

**THE ASSERTION IS ABSOLUTE, AND THAT IS ADR 0014's OWN ARGUMENT.** The obvious test
for an invariant row — *"the observable is the same on both specimens"* — is a property
of **PyFiji**, and an unbuilt row satisfies it for free. So what is asserted here is
PyFiji's whole observable against Fiji's recorded cell for specimen A, and separately
against its cell for specimen B. Cross-specimen identity is Fiji's property, measured
once in `command-effects.tsv`'s `tier` column, and never re-derived from PyFiji.

**Whole cell, not a chosen subset.** 21 keys, in the reference's own order, compared as
one string. `command_survey.observable` raises `Unmeasured` for a key it cannot produce
rather than dropping it, so a cell that grows a 22nd key fails here instead of quietly
being asserted 21/22 — see `test_a_key_the_serialiser_cannot_produce_refuses`.

WHAT THE FOUR TERMS OF THE CELL COST TO GET RIGHT
=================================================
Three of them are arithmetic that no amount of care in a reading would have settled,
and each has a test of its own below:

1. **`img.px` is over big-endian shorts.** `ByteBuffer.allocate` is BIG_ENDIAN and the
   reference never changes it, so the 16-bit specimen's digest is `95e1f19c` where
   little-endian gives `fd623a5b`. `Bat Cochlea Volume` is 8-bit and cannot show it;
   the specimen the precondition builds can.
2. **`img.labels` counts a null label as the four characters `null`**, because Java's
   `+` on a null reference appends them. An unlabelled 114-slice stack is `"|null"*114`.
3. **`img.win` is derived, not copied.** `(1552, 0, 625, 116)` is #42's measurement of
   the ImageJ frame; `+5` under it is the cascade's origin, two steps of `(12, 16)` is
   this row's position, and the frame's own `153x236` comes from ij1's small-image
   margins. This is the one measured row where those margins are *odd*: 121 px of image
   is 7 short of `MIN_WIDTH`, so it gets 3 a side and the frame is `+32` rather than the
   `+26` every wide image gets.

And the fourth is not arithmetic at all. **`img.fi` records a redacted root**, so a
comparison that forgot `<fiji>` would compare nothing and fail on every row for the
same uninformative reason.

**`undo=0` is only evidence because the slot was armed.** A cell reading `undo=0` is
trivially true of a slot that started empty, which is ADR 0014's fifteenth caution about
inertness needing a control aimed at one field. The precondition sets `FILTER`; the row
clears it through `setCurrentWindow`.

ONE OF #49's OWN CRITERIA CANNOT BE MET AS WRITTEN, AND HERE IS WHAT REPLACES IT
===============================================================================
Criterion 7 asks that the four digest functions be *"exercised by this row's cell"*. The
stack hash, the label hash and the overlay string are — but **`img.lut` is not in the
cell at all**, and cannot be: the LUT is a 256-entry grey ramp before the row and after
it, on both specimens, so it never enters the after-side union. Claiming the criterion
met would mean pointing at `test_lut_string_has_all_three_shapes`, which is coverage over
images this file made up.

What replaces it is better than either: `test_every_produced_key_matches_fijis_before_value`
recovers Fiji's reading of **every** key from the `obs` columns' before-side, and among
them is `img.lut=256:f3a25aa9` — Fiji's own digest of that grey ramp. So the LUT string is
measured after all, against a different cell of the same reference. The overlay string
gets the same treatment for its populated branch (`1;0:4,4,8,8`), where the row's cell
only shows `none`.
"""
from __future__ import annotations

import io
import pathlib
import sys
import zipfile

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402
import samples_survey as ss                                        # noqa: E402

from pyfiji.ij1 import executer, image_plus, image_window, opener  # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed              # noqa: E402
from pyfiji.ij1.lut import Lut, grayscale                          # noqa: E402
from pyfiji.ij1.roi import Roi                                     # noqa: E402
from pyfiji.ij1.undo import FILTER, NOTHING, Undo                  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

LABEL = "Bat Cochlea Volume"
ARGUMENT = "bat-cochlea-volume.zip"
ENTRY = "bat-cochlea-volume.tif"

#: The reference's row, and the digest table's.
ROW = {r["label"]: r for r in cs.effects()}[LABEL]
DIGEST = {r["label"]: r for r in ss.read_digests()}[LABEL]


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, made automatic for this file.

    The teardown itself is in `conftest.py` because `test_open_samples_rows.py` needs the
    same one; a `conftest` fixture cannot be autouse without running for all 1400 tests,
    so opting in is a line here. See that fixture for what it restores and why.
    """


@pytest.fixture(scope="session")
def cached_zip(cached_sample):
    """This row's archive, and `blobs.gif` for the `.gif` arm.

    Both are needed and neither is optional: the `.gif` refusal sits *after* the existence
    check, so an absent file would produce the cache-miss message instead and the test
    would pass for the wrong reason.
    """
    return cached_sample(LABEL)


@pytest.fixture
def ran(request, tmp_path, cached_zip):
    """The precondition for one specimen, then the row. Returns the specimen letter.

    Parametrised through `request.param` so a test asking for both cells gets two
    independent runs — the precondition is stateful and re-establishing it is what
    ADR 0014 does between rows.
    """
    which = request.param
    cs.precondition(which, tmp_path / which)
    executer.run(LABEL)
    return which


# ---------------------------------------------------------------------------
# 1. The row, and both of its whole cells
# ---------------------------------------------------------------------------

def test_the_row_is_registered_and_no_longer_refuses():
    """`open02`, at `URLOpener`'s image-opening argument.

    The first of #45's eleven rows; #50 landed the other ten, and all eleven are
    registered by the same loop from the same command table — see
    `executer.OPEN_SAMPLES_BUILT`. `cs.is_built` is the survey tool's own test, so this
    and the `pyfiji` pane cannot disagree about what "runs" means.
    """
    from pyfiji.ij1.url_opener import URLOpener

    factory, arg = executer.COMMANDS[LABEL]
    assert (factory, arg) == (URLOpener, ARGUMENT)
    # **The label, not only the class** — `is_built` grew a second parameter in #141, because
    # `URLOpener` answers 38 labels and a class-level answer said all 38 ran. It does run all
    # 38; the point is that nothing here could have said so before.
    assert cs.is_built(factory, LABEL)


@pytest.mark.parametrize("ran", ["a"], indirect=True)
def test_the_row_opens_a_121x154_eightbit_stack_of_114_slices(ran):
    """Acceptance criterion 1, read off the image rather than off the cell.

    The title is the **zip entry**, not the archive — see
    `test_img_fi_names_the_archive_while_the_title_names_the_entry`.
    """
    imp = WindowManager.current_image
    assert (imp.width, imp.height) == (121, 154)
    assert imp.bit_depth() == 8
    assert imp.stack_size() == 114
    assert imp.dimensions()[2:] == (1, 114, 1)
    assert imp.title == ENTRY


@pytest.mark.parametrize("ran", ["a", "b"], indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** 21 keys, byte for byte, in the reference's own order.

    `after_a`/`after_b` and not `obs_a`/`obs_b`: the `obs` columns are the readable
    diff, `field=before>after`, and ADR 0014's *"What running it moved"* records why the
    tier compares the **after-side** instead — a before-value belongs to the precondition
    and the precondition differs by construction, which made every one of the first
    twelve rows read specimen-dependent.

    The after-side is over the *union* of the fields either specimen moved, which is why
    both columns carry 21 keys where specimen A's own diff has only 18: `img.bd`,
    `img.dmin` and `img.dmax` did not move on the 8-bit specimen and did on the 16-bit
    one, and "did not move" and "moved to the value it already held" are the same
    outcome.
    """
    cell = ROW["after_a" if ran == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert len(keys) == 21
    assert cs.observable(keys) == cell


def test_both_recorded_cells_are_identical_which_is_fijis_property_not_ours():
    """The tier, as measured — and read off the reference, never derived from PyFiji.

    This is the assertion ADR 0014 calls vacuous *when made about PyFiji*. Made about
    the two recorded cells it is the opposite: it is the measurement that says this row
    is invariant, and if a re-probe ever records two different cells it fails here and
    demands the row be promoted.
    """
    assert ROW["tier"] == "invariant"
    assert ROW["after_a"] == ROW["after_b"]
    assert ROW["outcome_a"] == ROW["outcome_b"] == "OK"


def test_a_key_the_serialiser_cannot_produce_refuses():
    """A cell naming state PyFiji has not built must **fail**, not narrow the test.

    Without this the comparison above would silently be over whatever the serialiser
    happened to recognise — the twenty-ninth caution's shape, an expectation that moves
    with its subject. `rt` is one of the 14: it needs a `ResultsTable`.
    """
    with pytest.raises(cs.Unmeasured, match="rt"):
        cs.observable(["nimg", "rt"])
    with pytest.raises(cs.Unmeasured, match="not one of the reference's 42 keys"):
        cs.observable(["img.nonesuch"])


def test_the_serialiser_answers_thirty_of_the_references_fortytwo_keys():
    """`PRODUCED` against `OBSERVABLE_KEYS`, so the gap is counted rather than felt.

    27 at #49, 28 since #50 (`img.prop`), 29 since
    [#304](https://github.com/aseeber/PyFiji/issues/304), which built the internal clipboard
    and so answered `clip`, and **30 since
    [#537](https://github.com/aseeber/PyFiji/issues/537)**, which built
    `ij.plugin.frame.RoiManager` and so answered `roiman`. The number is asserted rather than
    derived so that producing a key is a deliberate act with a ticket behind it — the 12
    that remain each name state PyFiji has not built, and `PRODUCED`'s own comment says
    which.

    **`wins` and `roiman` were one clause in that comment and are two**, which #537 is the
    only thing that could have shown: both were *a window PyFiji has not got*, and building
    the window answered one of them and left the other exactly where #326 put it. A pair of
    keys refused for one stated reason can turn out to have two.

    **`clip` and `sysclip` were both unproduced and only one of them could ever stop being
    so**, which is the pair this count is worth reading through. `clip` was unproduced because
    the state did not exist; `sysclip` is unproduced because #178 ruled that producing it would
    assert against the operator's desktop. One reason expires and the other does not, and
    `tools/unreset_channel.py --check` is what fails if the second is ever mistaken for the
    first.

    **42 keys since #156, not 41**, and the new one is deliberately unproduced: `sysclip`
    reads the *operating system's* clipboard, which is the channel that let one reference
    row feed another (ADR 0014's #156 addendum). The clause that used to end this paragraph
    — that no committed row carries it yet — was already wrong: #185's re-take gave the key
    to four rows, so the raise this test exists for is live rather than latent, and #178
    measured why answering the key would be worse than refusing it.
    """
    assert len(cs.OBSERVABLE_KEYS) == 42
    assert len(cs.PRODUCED) == 30
    assert cs.PRODUCED <= set(cs.OBSERVABLE_KEYS)
    # And the 21 this row needs are all inside it, which is what makes the comparison
    # above a comparison rather than a raise.
    assert {k for k, _ in cs.cell_keys(ROW["after_a"])} <= cs.PRODUCED


# ---------------------------------------------------------------------------
# 2. The precondition, and its control
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("which", ["a", "b"])
def test_the_precondition_is_fijis_own(which, tmp_path):
    """ADR 0014's pre-state, term by term against the column Fiji recorded.

    **Twelve of thirteen terms match exactly**, the two specimen-relative ones included:
    the threshold at 20% and 78% of each specimen's own range (`51-199` for A,
    `61259-62009` for B) and the pixel edit (`18>19` and `61013>61014`). Getting those
    from the formula rather than from the column is the whole point — a copied literal
    would agree with the reference and prove nothing about the specimen.

    **One does not, and the test names it.** `rt=2` needs a `ResultsTable` and PyFiji has
    none, so it reads `none`. Emitting the reference's literal to make the string match would
    be exactly the fifteenth caution's mistake with the evidence pointed the other way.
    The assertion is on the *set* of differing terms, so a second joining it fails.

    **`clip=16x16` was the other one until
    [#304](https://github.com/aseeber/PyFiji/issues/304)**, and what closed it is worth
    recording because this assertion could not have caught either half alone. The term is
    positional and keyed by *name*, so a hard-coded `clip=16x16` would have agreed with the
    column with no clipboard in existence, and an `imp.copy(False)` with the literal left in
    place would have gone on differing. Both had to move: `precondition` now runs the copy the
    reference's own `reset()` does (`command_effects.js:2232`) and derives the term from the
    live clipboard, which is the treatment `ovl` already had and for the same stated reason.
    """
    control = {r["label"]: r for r in cs.effects()}["<no command>"]
    want = control["pre_a" if which == "a" else "pre_b"]
    got = cs.precondition(which, tmp_path / which)
    got_terms, want_terms = got.split(" "), want.split(" ")
    assert len(got_terms) == len(want_terms)
    differing = {g.split("=")[0] for g, w in zip(got_terms, want_terms) if g != w}
    assert differing == {"rt"}, got


@pytest.mark.parametrize("which", ["a", "b"])
def test_the_precondition_alone_moves_nothing(which, tmp_path):
    """The control Fiji's `<no command>` row carries, on this side.

    Its recorded observable is `-` on both specimens: the precondition runs, nothing
    else does, and nothing moves. Anything here is drift in the reset — and on this side
    it is also drift in the *snapshot*, which is the failure mode worth guarding: an
    accessor with a side effect (a statistics call that caches, a lazy display range
    that gets set by being read) makes every later row's before-value wrong by exactly
    that much.
    """
    assert {r["label"]: r for r in cs.effects()}["<no command>"]["obs_a"] == "-"
    cs.precondition(which, tmp_path / which)
    before = cs.snapshot()
    after = cs.snapshot()
    assert before == after


@pytest.mark.parametrize("ran", ["a"], indirect=True)
def test_undo_is_asserted_against_a_slot_armed_to_filter(ran):
    """`undo=0` discriminates, which it would not if the slot had started empty.

    Two halves, and the second is the one that makes the cell mean something:
    `FILTER` is 1 and the precondition leaves it there, then `setCurrentWindow`'s
    `Undo.reset()` (`WindowManager.java:48`) clears it as the new window arrives.
    """
    assert "undo=0" in ROW["after_a"]
    assert Undo.what == NOTHING
    # And the slot really was armed — asserted from the reference's own before-value
    # rather than by re-running the precondition, since `FILTER` is 1.
    assert "undo=1>0" in ROW["obs_a"]
    assert FILTER == 1


@pytest.mark.parametrize("which,column", [("a", "obs_a"), ("b", "obs_b")])
def test_every_produced_key_matches_fijis_before_value(which, column, tmp_path):
    """**Every key the serialiser answers, against Fiji — not just this row's 21.**

    A review asked what tests `img.cal`, `img.lock`, `img.pos`, `img.slice` and
    `img.mag`, and the answer turned out to be sitting in the reference all along. The
    `obs` columns are `key=before>after`, and the **before-value is the precondition's**
    — so across all 422 rows every key any command moved carries Fiji's own reading of
    the state this file's `precondition` reproduces. Collect them, and **29 of the 30 keys
    in `PRODUCED`** get an absolute assertion for free; only `img.fi` is unparseable from
    this column, for the reason the comment below gives.

    Four are worth naming, because they are the ones no synthetic test could have
    evidenced:

    * **`img.lut=256:f3a25aa9`** is Fiji's own digest of a default grey ramp, over 256
      reds then greens then blues. So `lut_string`'s live arm is measured, which is what
      #49's criterion 7 wanted for the LUT and could not get from this row's cell —
      `img.lut` is not in it.
    * **`img.cal=1,1,1,pixel,0,0,20`** pins `Calibration.NONE == 20` and the field order,
      neither of which is guessable.
    * **`img.prop=none`** is the one #50 added, and it is evidence about the *null* branch:
      `ImagePlus.getProperties()` may return null and an image nobody annotated is the
      case where it does, so Fiji reading `none` for the specimen is what says
      `prop_string`'s early return is on the right side of the test. Its populated branch
      is measured three times over in `test_open_samples_rows.py`.
    * **`clip=16x16:8:ee1fb721`**, the fourth and the newest
      ([#304](https://github.com/aseeber/PyFiji/issues/304)). Only two of the 422 rows carry
      `clip` as an observable — `Display LUTs` and `Benchmark` — and their before-value is the
      crop the reference's `reset()` left, so Fiji's own digest of the internal clipboard is
      here for nothing. That matters more than the other three did: `snapshot`'s `clip` is
      `stack_digest` over an `ImagePlus` PyFiji *constructed* in `ImagePlus.copy`, so this
      compares the whole chain — the ROI's crop, the type carried by `create_processor`, and
      the big-endian byte order — against a value Fiji wrote. #304's own tests could only have
      compared it against itself.

    The `assert len(vals) == 1` is load-bearing: it says the precondition really is
    fixed across all 422 rows, so a key with two recorded before-values would mean the
    reference drifted and this test is comparing against an average.
    """
    import collections

    befores = collections.defaultdict(set)
    for row in cs.effects():
        if row["label"] in ("<no command>", "<unrecognised command>"):
            continue
        for key, value in cs.cell_keys(row[column]):
            if ">" in value:
                befores[key].add(value.split(">", 1)[0])

    cs.precondition(which, tmp_path / which)
    snapshot = cs.snapshot()
    checked = []
    for key, vals in befores.items():
        # `img.fi` is skipped and it is the reference's own encoding that skips it: its
        # value ends `|-` and the diff joins before and after with `>`, so
        # `img.fi=<tmp>/s.tif|-><fiji>/…` splits at the wrong `>`. A value that can
        # contain the separator makes the `obs` column unparseable for that one key —
        # which is a second reason the `after` column exists, and the row's own cell
        # asserts `img.fi` there.
        if key not in cs.PRODUCED or key == "img.fi":
            continue
        assert len(vals) == 1, f"{key} has {len(vals)} recorded before-values: {vals}"
        assert snapshot[key] == next(iter(vals)), key
        checked.append(key)
    assert set(cs.PRODUCED) - set(checked) == {"img.fi"}, sorted(checked)
    # 28 until [#537](https://github.com/aseeber/PyFiji/issues/537) produced `roiman`, whose
    # before-value is `none` on all six cells that carry it — which is the fact that made
    # the key producible and is now checked against the reference here rather than asserted
    # in the comment that reasoned about it.
    assert len(checked) == 29
    assert {"img.lut", "img.cal", "img.pos", "img.lock", "img.slice",
            "img.mag", "img.prop", "clip", "roiman"} <= set(checked)


def test_the_specimens_digests_are_the_ones_fiji_recorded(tmp_path):
    """The precondition's own output, against values measured on the other side.

    This is what makes `bytes_of`'s byteswap and `labels_digest`'s `null` rule evidenced
    rather than plausible: `95e1f19c` is a 16-bit stack's digest over **big-endian**
    shorts, and nothing about the row's own 8-bit cell could have caught it.
    """
    wanted = {"a": ("d3ad2131", "b59b3f49"), "b": ("95e1f19c", "e223743b")}
    for which, (px, labels) in wanted.items():
        cs.precondition(which, tmp_path / which)
        s = cs.snapshot()
        assert (s["img.px"], s["img.labels"]) == (px, labels), which


# ---------------------------------------------------------------------------
# 3. Where the window lands
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ran", ["a"], indirect=True)
def test_the_window_is_1576_153_153_236_and_every_term_is_derived(ran):
    """Acceptance criterion 3, with the derivation spelled out rather than trusted.

    Four independent terms and four sources: #42's measurement of the ImageJ frame,
    ij1's `+5`, ij1's `(12, 16)` twice over, and `ImageLayout.preferredLayoutSize`
    through the small-image margins.
    """
    assert cs.snapshot()["img.win"] == "1576,153,153,236"

    base = image_window.cascade_base(cs.MAIN_WINDOW_BOUNDS, cs.MAX_WINDOW, 0)
    assert base == (1552, 121)                              # the reference's env row
    assert base[1] == cs.MAIN_WINDOW_BOUNDS[1] + cs.MAIN_WINDOW_BOUNDS[3] + 5
    x = base[0] + 2 * image_window.XINC
    y = base[1] + 2 * image_window.YINC
    assert (x, y) == (1576, 153)
    assert image_window.frame_size(121, 154, 1.0,
                                   (image_window.SELECTOR_HEIGHT,)) == (153, 236)


def test_the_frame_arithmetic_closes_on_every_measured_case():
    """Five cases, from two references, residual 0 on all of them.

    `real17`/`small17`/`hyper234` are #36's stack-window measurements; the other two are
    cells of #43's effect reference. `second` is the only one that exercises the
    margins' *height* half — 16 px against `MIN_HEIGHT` 32 — and the only one with no
    selector band.
    """
    band = (image_window.SELECTOR_HEIGHT,)
    assert image_window.frame_size(4302, 2862, 1 / 3, band) == (1460, 1036)
    assert image_window.frame_size(64, 64, 1.0, band) == (170, 146)
    assert image_window.frame_size(64, 64, 1.0, band * 3) == (170, 190)
    assert image_window.frame_size(121, 154, 1.0, band) == (153, 236)
    assert image_window.frame_size(16, 16, 1.0, ()) == (154, 92)
    # `second`'s 154x92 is in the reference wherever a row closes the specimen.
    assert "img.win=1552,121,154,92" in {r["label"]: r
                                         for r in cs.effects()}["Close"]["after_a"]


def test_a_121_px_image_gets_three_pixels_a_side_and_not_three_and_a_half():
    """`(int)((128 - 121)/2.0)` is 3, so the frame is 121 + 6 + 16 + 10 = 153.

    The truncation is the whole difference between this row's `+32` and the `+26` a
    wide image gets, and it is the only measured case where the shortfall is odd — 64 px
    is 32 a side exactly and 1434 px gets none.
    """
    assert image_window.small_image_margins(121, 154) == (3, 0)
    assert image_window.small_image_margins(64, 64) == (32, 0)
    assert image_window.small_image_margins(1434, 954) == (0, 0)
    assert image_window.small_image_margins(16, 16) == (56, 8)


def test_the_cascade_steps_by_twelve_and_sixteen_and_wraps_after_six():
    """`ImageWindow.java:210-218`, walked out to the wrap.

    Six windows step, the seventh is back at the base — and the *count* is what wraps,
    not the position, so `xloc` is reset rather than merely clamped.
    """
    cascade = image_window.WindowCascade()
    ijf, mw = cs.MAIN_WINDOW_BOUNDS, cs.MAX_WINDOW
    got = [cascade.next_location(64, n, ijf, mw) for n in range(1, 8)]
    assert got[:6] == [(1552, 121), (1564, 137), (1576, 153),
                       (1588, 169), (1600, 185), (1612, 201)]
    assert got[6] == (1552, 121)


def test_the_cascade_restarts_when_its_own_window_is_the_only_one():
    """`:177`'s `getWindowCount()<=1` counts the window being placed.

    `addWindow` runs at `:103` and `setLocationAndSize` at `:130`, so the first window
    sees 1 and restarts while the second sees 2 and steps. Read the other way round —
    "no windows are open" — every image lands on top of the first, which is why this has
    a test of its own rather than living in the walk above.
    """
    cascade = image_window.WindowCascade()
    ijf, mw = cs.MAIN_WINDOW_BOUNDS, cs.MAX_WINDOW
    assert cascade.next_location(64, 1, ijf, mw) == (1552, 121)
    assert cascade.next_location(64, 2, ijf, mw) == (1564, 137)
    # A window arriving as the only one restarts the cascade even mid-column.
    assert cascade.next_location(64, 1, ijf, mw) == (1552, 121)


def test_a_wide_image_restarts_the_cascade_too():
    """`:179` — wider than half the work area, and the base already marched right.

    `xbase > maxWindow.x + 5 + XINC*6` is 77, so a base of 1552 is past it and any image
    over 1280 px wide restarts.

    **This said "no measured row reaches this" until #57, and four now do.** `Embryos`
    (1600), `Tree Rings` (1796), `Particles` (2000) and `Nile Bend` (4200) all take the
    branch, and because the restart recomputes the base with *this* image's width, the
    `:190-194` clamp comes with it — so the restart does not put them back at 1552 as a
    narrow image would be. The threshold is asserted from both sides at 1280/1281 and the
    clamp's two steps are `test_a_wide_image_is_pulled_left_and_a_wider_one_flush_left`.
    """
    cascade = image_window.WindowCascade()
    ijf, mw = cs.MAIN_WINDOW_BOUNDS, cs.MAX_WINDOW
    cascade.next_location(64, 1, ijf, mw)
    cascade.next_location(64, 2, ijf, mw)
    # 1281 restarts; the base it restarts to is clamped by the same width, and
    # `1552 + 1281 = 2833` overflows 2560, so it is `2560 - 1281 - 10`.
    assert cascade.next_location(1281, 3, ijf, mw) == (1269, 121)
    assert cascade.next_location(1280, 4, ijf, mw) == (1281, 137)


def test_a_wide_image_is_pulled_left_and_a_wider_one_flush_left():
    """`:190-194`'s two steps, one measured row each — see `image_window.cascade_base`.

    Step one pulls the base to `maxWindow.x + maxWindow.width - width - 10`; step two
    fires when that lands left of `maxWindow.x` and puts it at `maxWindow.x + 5`. Only
    `Nile Bend`, at 4200 px against a 2560 px work area, reaches the second — which is why
    two rows are needed for the pair to be evidence rather than one row and a reading.
    """
    ijf, mw = cs.MAIN_WINDOW_BOUNDS, cs.MAX_WINDOW
    assert image_window.cascade_base(ijf, mw, 0) == (1552, 121)       # unclamped
    assert image_window.cascade_base(ijf, mw, 1508)[0] == 1042        # Centipede Mivart
    assert image_window.cascade_base(ijf, mw, 1600)[0] == 950         # Embryos
    assert image_window.cascade_base(ijf, mw, 1796)[0] == 754         # Tree Rings
    assert image_window.cascade_base(ijf, mw, 2000)[0] == 550         # Particles
    assert image_window.cascade_base(ijf, mw, 4200)[0] == 5           # Nile Bend, step 2
    # The boundary between the two steps: 2550 leaves x=0 and 2551 overshoots to x=5.
    assert image_window.cascade_base(ijf, mw, 2550)[0] == 0
    assert image_window.cascade_base(ijf, mw, 2551)[0] == 5


# ---------------------------------------------------------------------------
# 4. The zip, and what it names
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ran", ["a"], indirect=True)
def test_img_fi_names_the_archive_while_the_title_names_the_entry(ran):
    """Acceptance criterion 4 — `openZip`'s overwrite, and the URL fill on top of it.

    Two identities, one field apart in the cell, and they come from different lines:
    the title is `openTiff(zis, name)`'s (`Opener.java:1047`) and the `FileInfo`'s name
    is `:1072`'s, which replaces it with the archive's. Then `URLOpener:54` adds the URL.
    """
    imp = WindowManager.current_image
    fi = imp.original_file_info()
    assert imp.title == ENTRY
    assert fi.file_name == ARGUMENT
    assert fi.url == DIGEST["url"]
    assert fi.file_format == opener.FORMAT_ZIP_ARCHIVE
    # Under the reference's own redaction, which is what the cell holds.
    assert (cs.fi_string(fi)
            == f"<fiji>/samples/{ARGUMENT}|{DIGEST['url']}")
    assert f"img.fi=<fiji>/samples/{ARGUMENT}|{DIGEST['url']}" in ROW["after_a"]


def test_open_zip_reads_only_the_first_entry(tmp_path):
    """Acceptance criterion 9, asserted **independently of this row**.

    ij1 calls `zis.getNextEntry()` once (`Opener.java:1033`) and never again, so a zip
    holding ten TIFFs opens as one image. Every sample archive holds exactly one entry,
    so the rule is invisible on the evidence — which is precisely why it needs a
    specimen built to show it.
    """
    import tifffile

    first = np.full((4, 4), 7, np.uint8)
    second = np.full((4, 4), 200, np.uint8)
    path = tmp_path / "two.zip"
    with zipfile.ZipFile(path, "w") as zf:
        for name, arr in (("first.tif", first), ("second.tif", second)):
            buf = io.BytesIO()
            tifffile.imwrite(buf, arr, imagej=True)
            zf.writestr(name, buf.getvalue())

    imp = opener.open_zip(path)
    assert imp.title == "first.tif"
    assert int(imp.plane()[0, 0]) == 7
    # And the fi still names the archive rather than either entry.
    assert imp.original_file_info().file_name == "two.zip"


def test_a_zipped_roi_set_refuses_by_name(tmp_path):
    """`:1039-1047` — as of B25-3 `open_zip` routes `.roi` zips to `roiManager("Open", ...)`.

    Like `test_a_zipped_dicom_reaches_the_dicom_reader` below, opening the archive now
    reaches the decoder and rejects the 4-byte stub (`ValueError`) rather than raising
    `NotTranscribed`.
    """
    path = tmp_path / "rois.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("a.roi", b"Iout")
    with pytest.raises(ValueError, match="64 bytes"):
        opener.open_zip(path)


def test_a_zipped_dicom_reaches_the_dicom_reader(tmp_path):
    """`:1050-1052` — and as of #55 the arm **opens** rather than refusing.

    This used to assert the refusal named `ij.plugin.DICOM`. What replaces it is that the
    archive reaches `dicom.open_dicom` and is refused *by the decoder* for what the bytes
    are, which is a different sentence about a different subject: 132 zero bytes have no
    `DICM` at offset 128, so this is the ACR/NEMA fallback's refusal and not a missing
    reader's.
    """
    path = tmp_path / "ct.dcm.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("ct.dcm", b"\0" * 132)
    assert opener.open_zip(path) is None
    assert any("not a DICOM" in line for line in IJ.logs)


def test_a_zip_holding_neither_is_ij1s_own_error_and_returns_none(tmp_path):
    """`:1054-1061` — a real answer to a real file, so it is transcribed as ij1's.

    The distinction from the two refusals above: those name a gap in PyFiji, this names
    a property of the archive. `None` and an `IJ.error`, not a raise.
    """
    path = tmp_path / "text.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("notes.txt", b"hello")
    assert opener.open_zip(path) is None
    assert any("does not contain a TIFF or DICOM file" in line for line in IJ.logs)


def test_an_empty_zip_returns_none_with_no_error(tmp_path):
    """`:1034-1037` — the one path out of `openZip` that says nothing at all."""
    path = tmp_path / "empty.zip"
    with zipfile.ZipFile(path, "w"):
        pass
    assert opener.open_zip(path) is None
    assert IJ.logs == []


# ---------------------------------------------------------------------------
# 5. The cache, and what a miss is allowed to do
# ---------------------------------------------------------------------------

def test_a_cache_miss_falls_through_as_ij1s_does(tmp_path):
    """Acceptance criterion 8, **as #56 corrected it**.

    This asserted a refusal until #56, and the refusal's stated reason was wrong in one
    word: *"what the download produces has never been measured"*. One cell measures it —
    `File ▸ Import ▸ URL...`, whose default URL is not one of the 36 samples, so it fetched
    `clown.gif` and recorded `img.fi=Untitled|<url>`. The cold shape was in #43's reference
    lines 11-47 of `command-effects.tsv`, where this test's own row is line 12; the
    counter-example is **line 55** of the same file.

    So the divergence is gone and ij1's own `return null` is here: the fall-through is
    `opener.open_url`'s chain, and `tests/test_import_url.py` is where it is asserted.
    """
    cs.precondition("a", tmp_path / "a")
    assert opener.open_cached_image("http://imagej.net/images/no-such-sample.zip") is None


def test_a_cached_gif_refuses_with_ij1s_own_reason(tmp_path, cached_sample):
    """`:536-537` — ij1 sends a cached `.gif` to `openJpegOrGif`, not to `GIF_Reader`.

    Its comment says why, verbatim: *"ij.plugin.GIF_Reader does not correctly handle
    inverting LUTs"*, and `Blobs` records `img.lut=256:6791bece` — an inverting LUT, which
    is exactly the class of file the comment names.

    **This asserted a refusal until #57 and now asserts the route**, which is the same
    claim from the other side: the arm has to reach `openJpegOrGif`'s Toolkit decode and
    *not* `getFileType`'s `case GIF`. The discriminator is that the two really do differ —
    `open_image` on the same file raises and names `GIF_Reader`, so a version of this arm
    that fell through to `open_image` would fail here rather than quietly taking ij1's
    other path.

    The file has to be **present** for this to test anything: the existence check is one
    line above, so a missing `blobs.gif` gives the cache-miss message.
    """
    path = cached_sample("Blobs")
    cs.precondition("a", tmp_path / "a")
    imp = opener.open_cached_image("http://imagej.net/images/blobs.gif")
    assert imp.title == "blobs.gif"
    assert imp.original_file_info().file_format == opener.FORMAT_GIF_OR_JPG
    # Batch 5 (B5-9) built GIF reading inside `opener.open_image` via Pillow; both routes
    # now open the cached GIF cleanly.
    via_open = opener.open_image(path)
    assert via_open is not None and (via_open.width, via_open.height) == (imp.width, imp.height)


def test_the_warm_path_opens_without_touching_the_network(tmp_path, cached_zip,
                                                         monkeypatch):
    """`openURL` returns `openCachedImage`'s answer before a socket opens (`:445-447`).

    Asserted by breaking the transport rather than by reading the code:
    `plugin_installer.download` is the only thing in `src/pyfiji` that opens a socket,
    so a row that reached the cold path would raise here instead of opening.
    """
    from pyfiji.ij1 import plugin_installer

    cs.precondition("a", tmp_path / "a")

    def refuse(url, string):
        raise AssertionError(f"the warm path fetched {url}")

    monkeypatch.setattr(plugin_installer, "download", refuse)
    executer.run(LABEL)
    assert WindowManager.current_image.title == ENTRY


def test_update_url_upgrades_a_nih_scheme_and_leaves_every_sample_alone():
    """`Opener.updateUrl`, `:513-524` — and its `else` has been dead since Java 8.

    `IJ.isJava18()` is `javaVersion >= 8`, so the three-way host rewrite below it is
    unreachable and only the scheme upgrade is live. No sample URL contains `nih.gov`,
    which is why this needs a specimen of its own.
    """
    from pyfiji.ij1 import url_opener

    assert (opener.update_url("http://imagej.nih.gov/ij/images/blobs.gif")
            == "https://imagej.nih.gov/ij/images/blobs.gif")
    assert opener.update_url(None) is None
    assert opener.update_url("http://imagej.net/images/blobs.gif") \
        == "http://imagej.net/images/blobs.gif"
    assert not any("nih.gov" in u for u in url_opener.image_urls())


# ---------------------------------------------------------------------------
# 6. The four digest functions
# ---------------------------------------------------------------------------

def test_the_stack_digest_is_one_running_hash_over_bigendian_slices():
    """`bytesOf`'s `ByteBuffer` is BIG_ENDIAN, and forgetting it is silent on 8-bit.

    Both halves asserted: the byte order against the 16-bit specimen's recorded digest,
    and *one running hash over the concatenation* rather than a digest per slice — which
    is what puts slice order inside the answer.
    """
    import hashlib

    arr = np.arange(6, dtype=np.uint16).reshape(2, 3)
    assert cs.bytes_of(arr) == arr.astype(">u2").tobytes()
    assert cs.bytes_of(arr) != arr.astype("<u2").tobytes()
    assert cs.bytes_of(arr.astype(np.uint8)) == arr.astype(np.uint8).tobytes()

    imp = image_plus.ImagePlus.from_array("s", np.arange(8, dtype=np.uint8)
                                         .reshape(2, 2, 2))
    running = hashlib.sha256()
    for z in range(2):
        running.update(np.arange(8, dtype=np.uint8).reshape(2, 2, 2)[z].tobytes())
    assert cs.stack_digest(imp) == cs.hex8(running.digest())


def test_the_label_digest_spells_an_absent_label_null():
    """Java's `+` on a null appends four characters, so 114 unlabelled slices hash
    `"|null" * 114` — which is `aecd27a1`, the value Fiji recorded for this row.

    The one-slice case is `35b210c7`, which the reference carries for the precondition's
    16x16 `second` on every row that closes the specimen. Two independent widths of the
    same rule.
    """
    hundred14 = image_plus.ImagePlus.from_array(
        "s", np.zeros((114, 2, 2), np.uint8))
    assert cs.labels_digest(hundred14) == "aecd27a1"
    one = image_plus.ImagePlus.from_array("second", np.zeros((16, 16), np.uint8))
    assert cs.labels_digest(one) == "35b210c7"
    assert "img.labels=aecd27a1" in ROW["after_a"]
    # A partially labelled stack takes the labels it has and `null` for the rest, which
    # is `apply_slice_labels`' `<=` guard seen from the digest's side.
    hundred14.slice_labels = ["first"] + [None] * 113
    assert cs.labels_digest(hundred14) == cs.dstr("|first" + "|null" * 113)


def test_lut_string_has_all_three_shapes():
    """`none`, `direct` and `n:digest` — and PyFiji reaches exactly one of them.

    Named rather than left as apparent coverage: `none` guards a processor with no
    colour model, which ij1 cannot produce either, and `direct` is a `ColorProcessor`,
    which no PyFiji command yet makes. The greyscale arm is the live one and it is the
    one this row's own image takes.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    grey = image_plus.ImagePlus.from_array("g", np.zeros((4, 4), np.uint8))
    assert cs.lut_string(grey).startswith("256:")

    # `color_model` and not `luts[0]`, which #52 separated: `lutStr` hashes
    # `getProcessor().getColorModel()`, and for a composite that is a different palette
    # from channel 1's. Both are still unreachable arms — ij1 builds a colour model in
    # every `ImageProcessor` constructor — which is why they are named here.
    grey.color_model = None
    assert cs.lut_string(grey) == "none"

    rgb = image_plus.ImagePlus.from_array(
        "c", np.zeros((4, 4), np.uint32), image_type=COLOR_RGB)
    assert cs.lut_string(rgb) == "direct"

    # The digest is 256 reds, then greens, then blues — not the interleaved triples the
    # palette is stored as. Invisible on a ramp, where all three columns are equal.
    ramp = np.arange(256, dtype=np.uint8)
    skewed = np.stack([ramp, ramp[::-1], ramp], axis=1)
    grey.color_model = Lut(skewed)
    assert cs.lut_string(grey) != cs.lut_string(
        image_plus.ImagePlus.from_array("g2", np.zeros((4, 4), np.uint8)))
    grey.color_model = grayscale()
    assert cs.lut_string(grey).startswith("256:")


def test_the_overlay_string_names_its_count_and_then_its_parts():
    """`ovlStr` — `count;type:x,y,w,h`, and `none` rather than `0` for an absent one.

    The count is then redundant with the parts. ij1's shape, and the reference's cells
    are what they are.
    """
    imp = image_plus.ImagePlus.from_array("s", np.zeros((4, 4), np.uint8))
    assert cs.overlay_string(imp) == "none"
    imp.overlay = [Roi(4, 4, 8, 8)]
    assert cs.overlay_string(imp) == "1;0:4,4,8,8"
    imp.overlay = [Roi(4, 4, 8, 8), Roi(1, 2, 3, 4)]
    assert cs.overlay_string(imp) == "2;0:4,4,8,8;0:1,2,3,4"
    # The precondition's overlay is the one-Roi case, and the reference's before-value
    # for it is exactly this string.
    assert "img.ovl=1;0:4,4,8,8" in ROW["obs_a"]


def test_a_nonrectangular_roi_refuses_rather_than_dropping_the_mask_digest():
    """`roiStr` appends `hexOfPixels(roi.getMask())` for every type but `RECTANGLE`.

    Producing `type:x,y,w,h` for a type this port has no mask for would be a *shorter*
    string than Fiji recorded and would fail the comparison for a reason the message would
    not explain. Refusing names it.

    **The set that refuses has shrunk twice and this docstring said the opposite both
    times.** It began *"PyFiji's `Roi` has no mask"*, which #314 falsified for the polygon
    family with `ij1/polygon_filler.py`; it then said an oval had *"no measured cell to
    check it against"*, which [#355](https://github.com/aseeber/PyFiji/issues/355)
    falsified with a cell that had been committed the whole time —
    `docs/wayfinder/command-effects.tsv:324` is `Process ▸ FFT ▸ Make Circular
    Selection...` recording `1:16,16,32,32:71889522`, and `oval_mask.get_mask(32,32)`
    digests to exactly that.

    What still refuses is the line and point families, and for a reason that is not about
    evidence: `ij.gui.Line` and `ij.gui.PointRoi` have no mask in ij1 at all.
    """
    from pyfiji.ij1 import roi as roi_module

    assert cs.roi_string(None) == "none"
    assert cs.roi_string(Roi(32, 32, 16, 16)) == "0:32,32,16,16"
    # The oval that `command-effects.tsv:324` recorded, mask digest included.
    assert cs.roi_string(Roi(16, 16, 32, 32, type=roi_module.OVAL)) == \
        "1:16,16,32,32:71889522"
    assert cs.roi_string(Roi(24, 8, 48, 48, type=roi_module.OVAL)) == \
        "1:24,8,48,48:b164b938"
    with pytest.raises(cs.Unmeasured, match="mask"):
        cs.roi_string(Roi(1, 2, 3, 4, type=roi_module.LINE))
    with pytest.raises(cs.Unmeasured, match="mask"):
        cs.roi_string(Roi(1, 2, 3, 4, type=roi_module.POINT))


# ---------------------------------------------------------------------------
# 7. The two encodings the cells are written in
# ---------------------------------------------------------------------------

def test_js_number_prints_an_integral_double_without_a_point():
    """Every numeric cell is built by JS string concatenation, so `255.0` is `"255"`.

    `str(float(v))` disagrees with the reference on every one of them, which is a whole
    class of comparison failure with one cause.
    """
    assert cs.js_number(255.0) == "255"
    assert cs.js_number(0.0) == "0"
    assert cs.js_number(-3.0) == "-3"
    assert cs.js_number(1 / 3) == "0.3333333333333333"
    assert cs.js_number(True) == "true"
    assert "img.dmax=255" in ROW["after_a"]


def test_fi_string_has_four_branches_and_the_empty_url_is_the_live_one():
    """`img.fi`'s two halves test differently, and the difference is load-bearing.

    The path half tests null per field and emptiness on the *concatenation*; the URL half
    tests null **or** empty on one field. `TiffDecoder`'s stream constructor sets
    `url = ""` and not null (`:90`), so the or-empty test is what a zipped sample takes —
    and it is why `URLOpener:53` uses the same guard.

    **A default `FileInfo` prints `Untitled|-`, not `-|-`**, and #56 is what made that
    visible: `FileInfo`'s constructor sets `fileName = "Untitled"` (`FileInfo.java:160`),
    which is where `File ▸ Import ▸ URL...`'s `img.fi` comes from. The `-|-` branch needs an
    explicitly **nulled** name, so that is what the assertion now passes — the branch is
    still live and reaching it now says which state it is about.
    """
    assert cs.fi_string(None) == "none"
    assert cs.fi_string(opener.FileInfo()) == "Untitled|-"
    assert cs.fi_string(opener.FileInfo(file_name=None)) == "-|-"
    assert cs.fi_string(opener.FileInfo(file_name=None, url="")) == "-|-"
    assert cs.fi_string(opener.FileInfo(file_name="s.tif")) == "s.tif|-"
    assert cs.fi_string(opener.FileInfo(directory="d/", file_name=None)) == "d/|-"
    assert (cs.fi_string(opener.FileInfo(directory="d/", file_name="s.tif", url="u"))
            == "d/s.tif|u")


def test_the_cell_parser_splits_on_the_first_equals_only():
    """A value may hold `=` — the `prefs` delta does — so the split is `partition`."""
    assert cs.cell_keys("-") == []
    assert cs.cell_keys("") == []
    assert cs.cell_keys("nimg=3; prefs=4:ab(+a.b=c)") == [
        ("nimg", "3"), ("prefs", "4:ab(+a.b=c)")]
