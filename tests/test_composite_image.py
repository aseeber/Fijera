"""#52's six rows — and the divergence they were raised to explain is not in ij1's code.

#51 handed this on as *"a measurement, not a build"*: four of the six left `img.lut` at the
grayscale ramp and two moved it to red, *"for a reason not yet explicable from source"*, and
§4 offered one candidate — that `CompositeImage`'s constructor installs channel 1's LUT when
the stack is channels-only and leaves the processor alone when it carries a z or t axis.

**The candidate is refuted, and the divergence is a property of the six files.** Read out of
the cached bytes with `tifffile`:

* `FluorescentCells.tif` is `PHOTOMETRIC.PALETTE` and carries a **ColorMap tag** whose
  entries are `r = 0..255, g = b = 0`. Its front processor is red before `CompositeImage`
  is constructed, because `FileOpener.createColorModel` (`FileOpener.java:509-514`) hands
  the reader that palette.
* `Rat_Hippocampal_Neuron.tif` is `MINISBLACK` with **no** ColorMap, and is the only one of
  the six whose header says `mode=color`. It carries five per-channel LUTs in its
  `IJMetadata` tag, the first of which is red, and `CompositeImage.updateImage`'s
  non-COMPOSITE arm is the one place that puts a channel's LUT on the front processor:
  `if (mode==COLOR) ip.setLut(cm)` (`CompositeImage.java:231-232`).
* The other four have **neither** a ColorMap nor LUTs, and all four say `mode=composite`.
  COMPOSITE never touches the front processor's colour model — it sets the LUTs on `cip[]`,
  the fresh processors `setup` pulls out of the stack (`:136-141`) — so those four keep the
  grayscale ramp their reader gave them.

**§4 is refuted by *why*, not by *which*.** On these six rows the two accounts agree exactly:
§4 predicts grey for the three that carry z or t, which is what they are. So the refutation
cannot be *"a row came out the other colour"* — an earlier draft of this docstring claimed
that and it was a non-sequitur. It is two things instead, and both are checkable:

* **The gate has no z or t term.** `if (mode!=COMPOSITE)` … `if (mode==COLOR)` never consults
  the stack's shape, so a channels-only COMPOSITE stack with no file palette stays grey —
  which §4 predicts red. `test_only_color_mode_puts_a_channels_lut_on_the_front_processor`
  constructs exactly that.
* **`Fluorescent Cells` is red before the constructor runs**, from a ColorMap tag its reader
  installs, so §4 is wrong about the mechanism there whatever the outcome.

`test_the_two_red_rows_are_red_in_their_own_bytes` measures the two files. The two red rows
being the two channels-only rows is a coincidence of these six.

WHAT THIS TICKET ACTUALLY HAD TO BUILD, WHICH IS NOT WHAT IT EXPECTED
=====================================================================
With the gate neutralised, **five of the six matched every key except `img.win`**, before a
line of this file existed — ADR 0012's reader and #50's seam already carried the LUTs. The
three that missed missed by 22 or 44 px of frame *height*, and that is
`StackWindow.addScrollbars`: a hyperstack gets **one selector per non-degenerate C/Z/T
axis**, where the harness assumed one band for any stack. `Mitosis (5D stack)` has three
selectors and `Confocal Series` and `Organ of Corti (4D stack)` two.

That rule has a gate in front of it, and the gate is `openAsHyperStack` rather than the
dimensions: `addScrollbars` starts from `nSlices = stackSize` and only splits the stack into
axes if the flag is set (`StackWindow.java:55-68`). Two lines set it — `FileOpener`'s
`hyperstack=` header line (`:479-481`) and `CompositeImage`'s own `channels!=stackSize`
(`:95-96`) — and `Fluorescent Cells` shows why both are needed: its header has no
`hyperstack=` line and its channels *equal* its stack size, so neither fires, and it gets
one selector where its `img.dims=3,1,1` would suggest one too. `Confocal Series` has both.

THE SIXTH ROW DOES NOT OPEN, AND #54 IS WHY
===========================================
`HeLa Cells (48-bit RGB)` is the one RGB48 row, and this ticket built that read — but the
row still refuses, on its overlay. #54 decided that a TIFF whose overlay holds a subtype
`roi_decoder` refuses **fails to open** rather than opening without it, and hela-cells' one
overlay ROI is a `TextRoi`. So the row's refusal moves from `RGB48` to the AWT font metrics
[#60](https://github.com/aseeber/PyFiji/issues/60) owns, and #52's *"11 to 17"* criterion
is 11 to 16 with 25 refusing becoming 20.

What is asserted here instead is the **read**, against that row's own recorded cell:
`img.px`, `img.bd`, `img.dims`, `img.w/h/n`, `img.labels` and its display range all come out
of the RGB48 arm and none of them needs the overlay — nine of the cell's twenty-three keys.
`test_every_key_of_helas_cell_is_asserted_or_named` partitions the other fourteen against a
named list, so the shortfall is total rather than a sample.
`test_the_rgb48_read_matches_the_rows_own_cell` is the comparison,
and `938617ba` — the labels digest it has to reproduce — is `dstr("|Red|Green|Blue")`, the
three slice names `FileOpener.java:123-125` hard-codes. `Fluorescent Cells` records the same
digest from its own `Labels` metadata, which is what makes it a shared answer rather than a
number typed in twice.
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
import fiji_rows                                                   # noqa: E402

from pyfiji.ij1 import composite_image, executer, image_window      # noqa: E402
from pyfiji.ij1 import opener, url_opener                           # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed               # noqa: E402
from pyfiji.ij1 import image_plus as image_plus_module              # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                         # noqa: E402
from pyfiji.ij1.lut import Lut, grayscale                           # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                 # noqa: E402

#: The five that open, in the order #52's own §3 table lists them. `HeLa Cells (48-bit RGB)`
#: is the sixth and is handled apart, because its overlay stops the open — see the module
#: docstring.
FIVE = ["Confocal Series", "Mitosis (5D stack)", "Organ of Corti (4D stack)",
        "HeLa Cells (48-bit RGB)", "Fluorescent Cells", "Neuron (5 channels)"]
FIVE.remove("HeLa Cells (48-bit RGB)")

HELA = "HeLa Cells (48-bit RGB)"

ROWS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, made automatic for this file. See that fixture."""


@pytest.fixture(scope="session")
def cached_six(cached_sample):
    """All six samples in the build tree, verified once for the session.

    **Fails by name, never skips** — `cached_sample`'s own rule. The six come to 60 MB, of
    which `Spindly-GFP.zip` alone is 34, so re-digesting them per test would be most of the
    suite's runtime.
    """
    return [cached_sample(label) for label in FIVE + [HELA]]


@pytest.fixture
def ran(request, tmp_path, cached_six):
    """`(label, which)` -> the precondition for that specimen, then that row."""
    label, which = request.param
    cs.precondition(which, tmp_path / which)
    executer.run(label)
    return label, which


def _row_cases():
    return [pytest.param((label, which), id=f"{label}-{which}")
            for label in FIVE for which in ("a", "b")]


def _cell(label, which="a"):
    """One row's recorded after-side cell as `{key: value}`, for reading one key out."""
    return dict(cs.cell_keys(ROWS[label]["after_a" if which == "a" else "after_b"]))


def _sample_bytes(label):
    """The one TIFF inside a row's cached zip, or the cached TIFF itself."""
    path = pathlib.Path("build/samples") / ROWS[label]["arg"]
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            return z.read(z.namelist()[0])
    return path.read_bytes()



#: The one snapshot field the harness does not control, so no cell assertion here may rest on it.
#: `sysclip` digests the **OS clipboard**, and #185's re-take caught it moving *mid-row* on
#: `Neuron (5 channels)`: the two launches recorded two different text digests for a row that never
#: touches a clipboard, which put the field in `afterSide`'s union and made the row read
#: `specimen-dependent`. `run_order_tiers.UNCONTROLLED` names the same field for the same reason and
#: `cell_reproducibility.CENSUS` classes the family; this is that ruling applied at a third reader.
#:
#: Dropped rather than tolerated, because the claim these tests make is about a composite image's
#: keys and a clipboard digest is not one of them -- and tolerating it would mean the assertions
#: pass or fail on what else is running on the desktop.
UNCONTROLLED = ("sysclip",)


def _controlled(cell):
    """`cell` with the uncontrolled fields removed, in the reference's own order."""
    kept = [(k, v) for k, v in cs.cell_keys(cell) if k not in UNCONTROLLED]
    return kept, "; ".join(f"{k}={v}" for k, v in kept)


# ---------------------------------------------------------------------------
# 1. The ticket: five rows, ten whole cells
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ran", _row_cases(), indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket.** Every key of every cell, byte for byte, in the reference's order.

    Same bar as #49 and #50: `after_a`/`after_b` rather than the `obs` diff columns, the
    whole ordered string, and `command_survey.observable` raising `Unmeasured` for anything
    it cannot produce rather than dropping it.
    """
    label, which = ran
    cell = ROWS[label]["after_a" if which == "a" else "after_b"]
    pairs, controlled = _controlled(cell)
    keys = [key for key, _ in pairs]
    assert 23 <= len(keys) <= 24, keys
    assert cs.observable(keys) == controlled


@pytest.mark.parametrize("label", FIVE + [HELA])
def test_every_key_of_every_cell_is_one_the_serialiser_produces(label):
    """The precondition for the test above — that nothing raises `Unmeasured`.

    Includes `HeLa Cells (48-bit RGB)`, whose row does not open: every key of its cell is
    still one PyFiji *can* serialise, which is what makes the read assertable in halves.
    """
    for column in ("after_a", "after_b"):
        keys = {key for key, _ in _controlled(ROWS[label][column])[0]}
        assert keys <= cs.PRODUCED, sorted(keys - cs.PRODUCED)


@pytest.mark.parametrize("label", FIVE + [HELA])
def test_both_recorded_cells_are_identical_which_is_fijis_property_not_ours(label):
    """The tier, read off the reference and never derived from PyFiji. See ADR 0014.

    The **cells** are compared with the uncontrolled fields removed and the *tier* is not, which is
    the honest split: `Neuron (5 channels)` reads `specimen-dependent` in the committed reference
    because the OS clipboard moved under it mid-row, and that is a fact about the reference worth
    leaving visible rather than asserting away. What this test is for is that the two cells agree on
    everything the harness controls -- so it says that, and names the row where the two claims come
    apart.
    """
    row = ROWS[label]
    assert _controlled(row["after_a"])[1] == _controlled(row["after_b"])[1]
    assert row["outcome_a"] == row["outcome_b"] == "OK"
    if label == "Neuron (5 channels)":
        assert row["tier"] == "specimen-dependent", (
            "if this row's tier has recovered, the clipboard stopped moving under the sweep and "
            "UNCONTROLLED above can be re-argued")
    else:
        assert row["tier"] == "invariant"


# ---------------------------------------------------------------------------
# 2. §4 refuted: the divergence is in the files
# ---------------------------------------------------------------------------

def test_the_two_red_rows_are_red_in_their_own_bytes(cached_six):
    """**The refutation.** Neither red LUT is `CompositeImage`'s doing.

    One comes from a ColorMap tag the reader installs and the other from the file's own
    per-channel LUTs, and the digest they both have to produce is the reference's
    `256:42d2067b` — Fiji's own hash of 256 reds then 256 zeroes then 256 zeroes. Computed
    here from the bytes rather than asserted against `lut_string`, so the claim is about
    the *files* and not about PyFiji agreeing with itself.
    """
    import tifffile

    red = Lut(np.stack([np.arange(256, dtype=np.uint8),
                        np.zeros(256, np.uint8), np.zeros(256, np.uint8)], axis=1))
    assert cs.lut_string(_with_lut(red)) == _cell("Fluorescent Cells")["img.lut"]
    assert _cell("Neuron (5 channels)")["img.lut"] == "256:42d2067b"

    # `Fluorescent Cells` — the palette is in the ColorMap tag, so the file is red before
    # any wrap. tifffile hands back 16-bit entries; `TiffDecoder.getColorMap` takes the
    # high byte of each (`read_header`'s `>> 8`).
    with tifffile.TiffFile(io.BytesIO(_sample_bytes("Fluorescent Cells"))) as tf:
        page = tf.pages[0]
        assert str(page.photometric).endswith("PALETTE")
        colormap = (np.asarray(page.colormap).T >> 8).astype(np.uint8)[:256]
        assert cs.lut_string(_with_lut(Lut(colormap))) == "256:42d2067b"

    # `Neuron (5 channels)` — no ColorMap at all; five LUTs in the IJMetadata tag, and
    # `mode=color` is what puts the first of them on the front processor.
    with tifffile.TiffFile(io.BytesIO(_sample_bytes("Neuron (5 channels)"))) as tf:
        page = tf.pages[0]
        assert str(page.photometric).endswith("MINISBLACK")
        assert page.tags.get("ColorMap") is None
        luts = page.tags["IJMetadata"].value["LUTs"]
        assert len(luts) == 5
        assert cs.lut_string(_with_lut(Lut(np.asarray(luts[0]).T))) == "256:42d2067b"
        assert "mode=color" in str(page.tags["ImageDescription"].value)


def test_the_four_grey_rows_carry_neither_a_palette_nor_luts(cached_six):
    """The other half of the refutation: the four that stayed grey had nothing to install.

    And their cells say so by **omitting** `img.lut` rather than holding the ramp's digest
    — the reference's `after` column is the union of the fields either pass moved, and a
    row that ends on the ramp its specimen already had moved nothing.
    """
    import tifffile

    grey = ["Confocal Series", "Mitosis (5D stack)", "Organ of Corti (4D stack)", HELA]
    for label in grey:
        with tifffile.TiffFile(io.BytesIO(_sample_bytes(label))) as tf:
            page = tf.pages[0]
            assert page.tags.get("ColorMap") is None, label
            meta = page.tags["IJMetadata"].value
            assert "LUTs" not in meta, label
            assert "mode=composite" in str(page.tags["ImageDescription"].value), label
        assert "img.lut" not in _cell(label), label
        assert "img.lut" not in _cell(label, "b"), label

    # ...and the ramp's own digest is the one the *specimen* carried, which is what the
    # `obs` column's `before` side records. So emitting it would fail the comparison while
    # being the right palette — criterion 7.
    assert cs.lut_string(_with_lut(grayscale())) == "256:f3a25aa9"
    assert "img.lut=256:f3a25aa9>" in ROWS["Fluorescent Cells"]["obs_a"]


def _with_lut(lut):
    """A 1x1 image carrying one LUT, so `lut_string` can be asked about a palette alone."""
    imp = ImagePlus.from_array("l", np.zeros((1, 1), np.uint8), luts=[lut])
    return imp


# ---------------------------------------------------------------------------
# 3. StackWindow.addScrollbars — the arithmetic the three tall rows needed
# ---------------------------------------------------------------------------

def test_one_selector_per_non_degenerate_axis_once_the_hyperstack_gate_is_open():
    """StackWindow.java:73-110 — c, then z, then t, each only if longer than 1."""
    axes = image_window.scrollbar_axes(
        stack_size=50, n_channels=2, n_slices=25, n_frames=1,
        open_as_hyperstack=True, composite=True)
    assert axes == (("c", "c", 2), ("z", "z", 25))
    assert image_window.scrollbar_axes(
        stack_size=510, n_channels=2, n_slices=5, n_frames=51,
        open_as_hyperstack=True, composite=True) == (
            ("c", "c", 2), ("z", "z", 5), ("t", "t", 51))


def test_the_gate_is_open_as_hyperstack_and_not_the_dimensions():
    """`:55-58` — `nSlices = stackSize` first, and the split only happens if the flag is set.

    So an image whose `getDimensions()` says `(2, 25, 1)` but which was not opened as a
    hyperstack gets **one** selector of 50, not two. No `File ▸ Open Samples` row is shaped
    that way — all three multi-axis rows carry `hyperstack=true` — which is exactly why it
    has to be a constructed case.
    """
    assert image_window.scrollbar_axes(
        stack_size=50, n_channels=2, n_slices=25, n_frames=1,
        open_as_hyperstack=False, composite=True) == (("z", "t", 50),)


def test_a_channels_only_composite_gets_one_selector_labelled_c():
    """`Fluorescent Cells`' own case, and the reason `:85` exists.

    Neither line that sets `openAsHyperStack` fires for it — its header has no
    `hyperstack=` line and `channels==stackSize` — so the gate is shut and `nSlices`
    stays 3. The z selector's label would be `'t'` by `:84`'s ternary, and `:85`
    overrides it to `'c'` for exactly this shape: `stackSize==dim[2] && imp.isComposite()`.
    """
    assert image_window.scrollbar_axes(
        stack_size=3, n_channels=3, n_slices=1, n_frames=1,
        open_as_hyperstack=False, composite=True) == (("z", "c", 3),)
    # Not composite, same shape: the override does not fire and the letter is `'t'`.
    assert image_window.scrollbar_axes(
        stack_size=3, n_channels=3, n_slices=1, n_frames=1,
        open_as_hyperstack=False, composite=False) == (("z", "t", 3),)


def test_the_two_further_gates_do_not_change_the_selector_set():
    """`:66-67` — two more assignments to `hyperStack`, and **neither reaches the bars**.

        if (nSlices==stackSize) hyperStack = false;
        if (nChannels*nSlices*nFrames!=stackSize) hyperStack = false;

    This test asserted the opposite first and the code corrected it, which is the finding
    worth keeping: both lines run *after* `:61-65` has already assigned `nChannels`,
    `nSlices` and `nFrames`, so the selectors are built from the values the gate let
    through and turning the flag off afterwards cannot take one away.

    So a triple that does not multiply out still gets its per-axis bars — `(3, 4, 1)` over
    50 planes gives a `c` bar and a `z` bar, not one bar of 50. It cannot arise on a real
    image (`getDimensions` repairs the triple through `verifyDimensions`, and PyFiji's
    shape cannot contradict its data at all), which is exactly why it has to be
    constructed to be pinned.
    """
    # `:66`'s shape — dimensions (1, 50, 1) with the flag set — is caught earlier, by
    # `:59-60`, so it does collapse to one bar. For the reason, not for this line.
    assert image_window.scrollbar_axes(
        stack_size=50, n_channels=1, n_slices=50, n_frames=1,
        open_as_hyperstack=True, composite=False) == (("z", "t", 50),)
    # `:67`'s shape survives the line that names it.
    assert image_window.scrollbar_axes(
        stack_size=50, n_channels=3, n_slices=4, n_frames=1,
        open_as_hyperstack=True, composite=False) == (("c", "c", 3), ("z", "z", 4))


def test_the_first_gate_decides_which_bar_a_frame_stack_gets():
    """`:59-60` again, on the shape where it changes the **slot** rather than the count.

    Dimensions `(1, 1, 50)` with the flag set: `nDimensions` is 3 and `dim[2]` is 1 against
    a `nSlices` still holding 50, so the gate shuts and the stack comes out as `nSlices`.
    The bar is therefore `zSelector` — labelled `'t'` by `:84`'s ternary — and **not**
    `tSelector`, which is what it would be if the gate had let the dimensions through.

    One bar either way, so a count-only assertion cannot see this; the slot is what
    `ui/stack_window.py` uses to decide `sliceSelector` (`:97`, set on the z path alone).
    A mutation dropping the gate survived until this test existed.
    """
    assert image_window.scrollbar_axes(
        stack_size=50, n_channels=1, n_slices=1, n_frames=50,
        open_as_hyperstack=True, composite=False) == (("z", "t", 50),)
    # Four live axes instead of three, and the gate no longer applies: the same 50 frames
    # alongside two channels really do get a `t` bar.
    assert image_window.scrollbar_axes(
        stack_size=100, n_channels=2, n_slices=1, n_frames=50,
        open_as_hyperstack=True, composite=False) == (("c", "c", 2), ("t", "t", 50))


def test_a_plain_stack_still_gets_exactly_one_band():
    """The eleven rows #49 and #50 closed, unchanged — the regression this could break."""
    assert image_window.scrollbar_axes(
        stack_size=17, n_channels=1, n_slices=17, n_frames=1,
        open_as_hyperstack=False, composite=False) == (("z", "t", 17),)
    assert image_window.scrollbar_axes(
        stack_size=1, n_channels=1, n_slices=1, n_frames=1,
        open_as_hyperstack=False, composite=False) == ()


@pytest.mark.parametrize("label,selectors", [
    ("Confocal Series", 2), ("Mitosis (5D stack)", 3),
    ("Organ of Corti (4D stack)", 2), ("Fluorescent Cells", 1),
    ("Neuron (5 channels)", 1)])
def test_each_rows_frame_height_is_its_own_selector_count(label, selectors, tmp_path,
                                                          cached_six):
    """The three tall rows, tied to the count rather than to the recorded number.

    `img.win`'s height is `frame_size`'s, and the band is `Σ(SELECTOR_HEIGHT + VGAP)` — so a
    row with three selectors is 44 taller than the same image with one. Asserted as the
    *difference* against a one-band frame, which is what makes this about the count: the
    absolute numbers are already covered by the whole-cell comparison above.
    """
    cs.precondition("a", tmp_path / "a")
    executer.run(label)
    imp = WindowManager.current_image
    axes = image_window.scrollbar_axes(
        imp.stack_size(), imp.n_channels, imp.n_slices, imp.n_frames,
        imp.open_as_hyperstack, imp.composite)
    assert len(axes) == selectors
    recorded = _cell(label)["img.win"].split(",")
    one_band = image_window.frame_size(imp.width, imp.height, 1.0,
                                       (image_window.SELECTOR_HEIGHT,))
    extra = (selectors - 1) * (image_window.SELECTOR_HEIGHT + image_window.VGAP)
    assert int(recorded[3]) == one_band[1] + extra


# ---------------------------------------------------------------------------
# 4. CompositeImage itself
# ---------------------------------------------------------------------------

def _stack(n_planes, channels, slices, frames, dtype=np.uint8):
    arr = (np.arange(n_planes * 4) % 256).astype(dtype).reshape(n_planes, 2, 2)
    imp = ImagePlus.from_array("s", arr)
    imp.set_dimensions(channels, slices, frames)
    return imp


def test_an_out_of_range_mode_becomes_color():
    """`:43-45` — `if (mode<COMPOSITE || mode>GRAYSCALE) mode = COLOR`.

    So `TRANSPARENT` (4), which `:12`'s own comment says is unimplemented, silently
    becomes COLOR rather than raising — and so does 0 and anything else.
    """
    for asked in (0, composite_image.TRANSPARENT, 99, -1):
        imp = composite_image.wrap(_stack(2, 2, 1, 1), asked)
        assert imp.display_mode == composite_image.COLOR, asked
    for asked in (composite_image.COMPOSITE, composite_image.COLOR,
                  composite_image.GRAYSCALE):
        imp = composite_image.wrap(_stack(2, 2, 1, 1), asked)
        assert imp.display_mode == asked


def test_composite_mode_falls_back_to_color_above_eight_channels():
    """`:60-61` — `if (mode==COMPOSITE && channels>MAX_CHANNELS) this.mode = COLOR`.

    Nine channels cannot be blended, so ij1 shows one at a time instead. **COLOR, not
    GRAYSCALE**, which matters: COLOR is the arm that puts a channel's LUT on the front
    processor, so a nine-channel stack asked for COMPOSITE comes up coloured.
    """
    nine = _stack(9, 9, 1, 1)
    assert composite_image.MAX_CHANNELS == 8
    imp = composite_image.wrap(nine, composite_image.COMPOSITE)
    assert imp.display_mode == composite_image.COLOR
    eight = composite_image.wrap(_stack(8, 8, 1, 1),
                                          composite_image.COMPOSITE)
    assert eight.display_mode == composite_image.COMPOSITE


def test_the_dimension_arithmetic_collapses_z_and_t_when_channels_is_the_whole_stack():
    """`:68-71`, and it is two conditions reaching one assignment.

        if (channels==stackSize || channels*z*t!=stackSize)
            setDimensions(channels, stackSize/channels, 1);
        else
            setDimensions(channels, z, t);

    The first disjunct is the channels-only case and the second is a repair — a triple
    that does not multiply out is replaced rather than trusted, which is ADR 0007's
    *"repaired invariant"* in the one place PyFiji still has to reproduce it.
    """
    # channels == stackSize: z and t collapse to 1 whatever they claimed.
    imp = composite_image.wrap(_stack(3, 3, 1, 1), composite_image.COMPOSITE)
    assert imp.dimensions()[2:] == (3, 1, 1)
    # A triple that multiplies out is kept.
    imp = composite_image.wrap(_stack(50, 2, 25, 1), composite_image.COMPOSITE)
    assert imp.dimensions()[2:] == (2, 25, 1)
    imp = composite_image.wrap(_stack(510, 2, 5, 51), composite_image.COMPOSITE)
    assert imp.dimensions()[2:] == (2, 5, 51)


def test_a_stack_size_that_is_not_a_multiple_of_the_channels_raises():
    """`:66-67` — `throw new IllegalArgumentException("stacksize not multiple of channels")`.

    Not a silent repair: the arithmetic above cannot divide, so ij1 gives up. PyFiji
    raises `ValueError`, which is what `ImagePlus.set_dimensions` already raises for the
    same class of contradiction.
    """
    imp = _stack(7, 1, 7, 1)
    imp.set_dimensions(1, 7, 1)
    with pytest.raises(ValueError, match="not multiple of channels"):
        composite_image.wrap(imp, composite_image.COMPOSITE, channels=2)


def test_open_as_hyperstack_is_set_only_when_channels_is_not_the_whole_stack():
    """`:96-97` — `if (channels!=stackSize) setOpenAsHyperStack(true)`.

    The line that makes `Confocal Series` a hyperstack and leaves `Fluorescent Cells` a
    plain three-slice stack, which is what decides each one's selector count.
    """
    assert composite_image.wrap(
        _stack(50, 2, 25, 1), composite_image.COMPOSITE).open_as_hyperstack
    assert not composite_image.wrap(
        _stack(3, 3, 1, 1), composite_image.COMPOSITE).open_as_hyperstack


def test_setup_luts_defaults_to_ij1s_eight_colours_in_order():
    """`:15` and `:158-161` — `createLutFromColor(colors[i])` when the file has no LUTs.

        colors = {red, green, blue, white, cyan, magenta, yellow, white}

    **Seven distinct colours in eight slots** — entry 3 and entry 7 are both white — and a
    ninth channel or beyond gets a clone of white too (`:154`, `:162-163`). Each LUT is the
    colour's own ramp: `r = i*red/255` and so on, which for pure red is `0..255, 0, 0`.
    """
    assert composite_image.COLORS == ((255, 0, 0), (0, 255, 0), (0, 0, 255),
                                      (255, 255, 255), (0, 255, 255), (255, 0, 255),
                                      (255, 255, 0), (255, 255, 255))
    red = composite_image.lut_from_color((255, 0, 0))
    assert cs.lut_string(_with_lut(red)) == "256:42d2067b"
    assert list(red.palette[:, 0]) == list(range(256))
    assert not red.palette[:, 1].any() and not red.palette[:, 2].any()
    # `:154` — above MAX_CHANNELS every LUT is white, and the count is what decides it.
    imp = composite_image.wrap(_stack(9, 9, 1, 1), composite_image.COLOR)
    assert (imp.luts[8].palette == composite_image.lut_from_color(
        (255, 255, 255)).palette).all()


def test_only_color_mode_puts_a_channels_lut_on_the_front_processor():
    """`:224-241` — the whole of why four rows stayed grey.

        if (mode!=COMPOSITE) {
            ...
            if (mode==COLOR) ip.setLut(cm);

    COMPOSITE never reaches the branch at all, and GRAYSCALE reaches it and skips the
    `setLut` — so both leave the processor's palette exactly as the reader left it. Only
    COLOR moves it, and that is the single line separating `Neuron (5 channels)` from the
    four grey rows.

    **And the method it is in only runs when there is something to draw**, which #94 added:
    `updateImage()` is reached from `CompositeImage.getImage()` (`:100-104`) and
    `updateAndDraw`, both of which want a canvas. So the window is part of the condition, not
    scenery — `Neuron` was measured in a *running* Fiji with the row's window open, and
    #94's `cmp8` specimen is the same mode with no window and answers the ramp. Asserted on
    both sides of that now; the version before #94 wrapped and read with no window at all,
    which asserted the rule under a state ij1's line cannot reach.
    """
    for mode, moved in ((composite_image.COMPOSITE, False),
                        (composite_image.GRAYSCALE, False),
                        (composite_image.COLOR, True)):
        imp = _stack(3, 3, 1, 1)
        composite_image.wrap(imp, mode)
        assert cs.lut_string(imp) == "256:f3a25aa9", ("never shown, so the ramp "
                                                      f"whatever the mode: {mode}")
        imp.win = object()                     # `win!=null`, which is all the line needs
        assert (cs.lut_string(imp) == "256:42d2067b") is moved, mode
        assert (cs.lut_string(imp) == "256:f3a25aa9") is not moved, mode


def test_a_file_that_carries_its_own_luts_beats_the_defaults(cached_six):
    """`:156-160` — `createLutFromBytes(channelLuts[i])`, and `customLuts = true`.

    `Neuron (5 channels)`' **fourth** LUT is cyan where `COLORS[3]` is white, so the file's
    table and ij1's defaults really do differ and the file's wins. That difference is
    invisible in `img.lut`, which only ever sees channel 1 — both tables are red there —
    so it is asserted on the channel that separates them, against the LUT read out of the
    file rather than one written here.
    """
    import tifffile

    with tifffile.TiffFile(io.BytesIO(_sample_bytes("Neuron (5 channels)"))) as tf:
        header = opener.read_header(tf, tf.pages[0])
    cyan = header.channel_luts[3]
    assert not (cyan == composite_image.lut_from_color((255, 255, 255)).palette).all()
    imp = _stack(5, 5, 1, 1, dtype=np.uint16)
    composite_image.wrap(imp, composite_image.COLOR,
                                   channel_luts=header.channel_luts)
    assert (imp.luts[3].palette == cyan).all()
    assert (imp.luts[0].palette == header.channel_luts[0]).all()
    assert (imp.luts[0].palette
            == composite_image.lut_from_color((255, 0, 0)).palette).all()


def test_a_channel_lut_of_the_wrong_length_is_white_not_the_channels_colour():
    """`:477-478` — and the two failures land on **different** answers.

        if (bytes==null || bytes.length!=768)
            return createLutFromColor(Color.white);

    A `channelLuts` entry that is null or not 768 bytes gives **white**, where an index
    past `channelLuts.length` falls through to `COLORS[i]` (`:161-162`). So a file with a
    truncated LUT for channel 1 shows it grey and a file with no LUTs at all shows it red
    — the same shortfall, two answers, and ij1's.
    """
    imp = _stack(2, 2, 1, 1)
    white = composite_image.lut_from_color((255, 255, 255)).palette
    composite_image.wrap(imp, composite_image.COLOR,
                                   channel_luts=(None, np.zeros((3, 3), np.uint8)))
    assert (imp.luts[0].palette == white).all()
    assert (imp.luts[1].palette == white).all()
    # No `channelLuts` at all, same image: red then green.
    plain = composite_image.wrap(_stack(2, 2, 1, 1), composite_image.COLOR)
    assert (plain.luts[0].palette
            == composite_image.lut_from_color((255, 0, 0)).palette).all()
    assert (plain.luts[1].palette
            == composite_image.lut_from_color((0, 255, 0)).palette).all()


def test_the_readers_own_gate_has_four_conjuncts_and_needs_all_of_them():
    """`Opener.makeComposite`, `Opener.java:1102-1104` — the third wrap site.

        boolean composite = c>1 && fi.description!=null
                            && fi.description.indexOf("mode=")!=-1;
        if (c>1 && (imp.getOpenAsHyperStack()||composite) && !imp.isComposite()
                && imp.getType()!=ImagePlus.COLOR_RGB)

    **Not `URLOpener`'s gate**, and the difference is two clauses in each direction: this
    one *also* wraps a file whose header said `hyperstack=true` without naming a mode, and
    refuses a packed RGB one or one already wrapped. `opener.set_calibration` used to set
    `composite` for any multi-channel image, which is neither rule; a mutation reducing
    this back to the channel count survived until this test existed.
    """
    def two_channel(**fi):
        imp = ImagePlus.from_array("t", np.zeros((2, 4, 4), np.uint16))
        imp.set_dimensions(2, 1, 1)
        return imp, opener.FileInfo(**fi)

    # Neither disjunct: a multi-channel file with no `mode=` and no hyperstack flag is
    # left plain, channels and all.
    imp, fi = two_channel(description="ImageJ=1.54p")
    assert not opener.make_composite(imp, fi).composite
    imp, fi = two_channel()                     # no description at all
    assert not opener.make_composite(imp, fi).composite
    # Either disjunct alone is enough.
    imp, fi = two_channel(description="ImageJ=1.54p; mode=composite")
    assert opener.make_composite(imp, fi).composite
    imp, fi = two_channel(description="ImageJ=1.54p")
    imp.open_as_hyperstack = True
    wrapped = opener.make_composite(imp, fi)
    assert wrapped.composite
    # ...and with no mode named, `:1105`'s default stands: COLOR, not COMPOSITE.
    assert wrapped.display_mode == composite_image.COLOR
    # `!imp.isComposite()` — a second call does not re-wrap, which is what keeps
    # `FileOpener`'s RGB48 wrap from being overwritten by this one.
    again = opener.make_composite(wrapped, fi)
    assert again.display_mode == composite_image.COLOR
    # `getType()!=COLOR_RGB` — a packed RGB image is never a composite here.
    rgb = ImagePlus.from_array("r", np.zeros((2, 4, 4), np.uint32),
                               image_type=image_plus_module.COLOR_RGB)
    rgb.set_dimensions(2, 1, 1)
    assert not opener.make_composite(
        rgb, opener.FileInfo(description="ImageJ=1.54p; mode=composite")).composite
    # One channel: the count term, doing its own half.
    single = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    assert not opener.make_composite(
        single, opener.FileInfo(description="ImageJ=1.54p; mode=composite")).composite


# ---------------------------------------------------------------------------
# 5. FileOpener's RGB48 read
# ---------------------------------------------------------------------------

def _hela_read():
    """`hela-cells.tif` through the RGB48 arm alone, stopping short of its overlay.

    **The row cannot be opened**, so this is the seam instead: `opener.rgb48_channels` is
    the transcription of `FileOpener.java:116-137` and everything below it — the labels,
    the dimensions, the wrap — is the same three lines `_open_tiff` runs. Going through
    `open_tiff_stream` would raise on the `TextRoi` (#54) before returning anything, which
    is the row's real behaviour and the reason this is a function and not a fixture.
    """
    import tifffile

    with tifffile.TiffFile(io.BytesIO(_sample_bytes(HELA))) as tf:
        page = tf.pages[0]
        header = opener.read_header(tf, page)
        planes, labels = opener.rgb48_channels(page.asarray(),
                                               header.samples_per_pixel)
    imp = ImagePlus.from_array("hela-cells.tif", planes)
    imp.slice_labels = list(labels)
    imp.set_dimensions(len(labels), 1, 1)                          # :131
    return imp, header


def test_the_rgb48_read_matches_the_rows_own_cell(cached_six):
    """`FileOpener.java:116-137` against `HeLa Cells (48-bit RGB)`' recorded numbers.

    `img.px` is the whole point: three interleaved 16-bit samples per pixel have to
    de-interleave into three *channels* in canonical order, and Fiji's `7c7d4c79` is what
    says the order is right rather than merely plausible. Putting the same three planes in
    as **slices** would give the identical digest and the wrong `img.dims`, so both are
    asserted — the digest alone cannot tell the two apart.
    """
    cell = _cell(HELA)
    imp, header = _hela_read()
    assert imp.dimensions()[2:] == (3, 1, 1)
    assert f"{imp.n_channels},{imp.n_slices},{imp.n_frames}" == cell["img.dims"]
    assert f"{imp.width}" == cell["img.w"] and f"{imp.height}" == cell["img.h"]
    assert f"{imp.bit_depth()}" == cell["img.bd"]
    assert f"{imp.stack_size()}" == cell["img.n"]
    assert cs.stack_digest(imp) == cell["img.px"]
    # And the display range Fiji shows is channel 1's saved one, not the data's extent —
    # `setupLuts` (`CompositeImage.java:165-167`) over `fi.displayRanges[0..1]`.
    assert header.display_ranges[:2] == (float(cell["img.dmin"]),
                                        float(cell["img.dmax"]))
    assert (float(imp.planes.array.min()), float(imp.planes.array.max())) \
        != header.display_ranges[:2]


#: Every key of `HeLa Cells (48-bit RGB)`' cell that the reader seam **cannot** answer, with
#: the reason. Not a sample and not a shrug: `test_every_key_of_helas_cell_is_asserted_or_named`
#: below partitions the cell against it, so a key that quietly stops being asserted fails.
HELA_WAITS = {
    # `img.ovl` is the row's actual blocker — a `TextRoi` whose bounds AWT re-measures (#60).
    "img.ovl": "#60, TextRoi bounds from AWT font metrics",
    # The other five are downstream of the row *opening*: they are about the application's
    # state after a click, not about the file, so no reader-level seam can produce them.
    "nimg": "the row does not open, so no window arrives",
    "nwin": "the row does not open",
    "titles": "the row does not open",
    "front": "the row does not open",
    "undo": "the row does not open",
    "img.win": "the row does not open, so nothing is placed",
    "img.mag": "the row does not open",
    "img.title": "set by `show`, which the row does not reach",
    "img.chg": "set by `show`",
    "img.slice": "set by `show`",
    "img.pos": "set by `show`",
    "img.lock": "set by `show`",
    "img.roi": "cleared by the new front image, which never arrives",
    "img.thr": "cleared by the new front image",
    # These three the reader *does* fill, but `_hela_read` stops before them — see its
    # docstring: reproducing `set_calibration` and the FileInfo copy in a test would be
    # duplicating three lines of `_open_tiff` rather than exercising them.
    "img.cal": "`set_calibration`, which runs after the point `_hela_read` stops",
    "img.prop": "`imp.info`, set after that point",
    "img.fi": "`imp.file_info`, the last line of the read",
}


def test_every_key_of_helas_cell_is_asserted_or_named(cached_six):
    """The row's cell, partitioned — **nothing is silently unasserted**.

    #52 asks for *"every key except `img.ovl`"*, and that is not what this can deliver: the
    row does not open, so fourteen of its twenty-three keys are about an application state a
    reader seam cannot reach. This makes the shortfall total rather than a sample — every key
    is either compared against Fiji's value by the test above or in `HELA_WAITS` with a
    reason, and a key that drifts out of the first set without joining the second fails here.

    `img.lut` is worth naming: #52's body says *"only `img.lut` and `img.ovl` wait"*, and the
    key is **not in this cell at all**. The row ends on the grayscale ramp its specimen
    already carried, so the reference omits it — which is criterion 7 seen from the other
    side.
    """
    cell = _cell(HELA)
    asserted = {"img.px", "img.bd", "img.dims", "img.w", "img.h", "img.n", "img.labels",
                "img.dmin", "img.dmax"}
    keys = set(cell)
    assert "img.lut" not in keys
    assert asserted <= keys, sorted(asserted - keys)
    assert keys - asserted == set(HELA_WAITS) & keys, sorted(
        (keys - asserted) ^ (set(HELA_WAITS) & keys))
    assert len(keys) == 23
    # And the nine really are compared, not merely listed here: the same call the test above
    # makes, over the same seam.
    imp, header = _hela_read()
    assert cs.stack_digest(imp) == cell["img.px"]


def test_the_three_slices_are_named_red_green_blue_not_the_files_own_label(cached_six):
    """`:122-124` versus `:285-288`, which is a real fork and hela-cells sits on it.

    The RGB48 arm hard-codes `Red`/`Green`/`Blue`, and it lives in `FileOpener.open` —
    **not** in `openStack`, where `:285-288` would have applied the header's own
    `sliceLabels`. hela-cells carries exactly **one** label, `"Red"`, so the path taken
    decides between `|Red|Green|Blue` and `|Red|null|null`; and `:167-168`'s single-label
    arm puts that one label in the `Slice_Label` *prop*, which `img.prop` cannot see
    because `getProperties()` returns the other map.

    `Fluorescent Cells` records the **same** labels digest from its own `Labels` metadata,
    through the other branch entirely — which is what makes `938617ba` a shared answer
    rather than a number typed in twice.
    """
    imp, header = _hela_read()
    assert header.slice_labels == ("Red",)
    assert imp.slice_labels == ["Red", "Green", "Blue"]
    assert cs.labels_digest(imp) == _cell(HELA)["img.labels"] == cs.dstr(
        "|Red|Green|Blue")
    assert _cell("Fluorescent Cells")["img.labels"] == cs.dstr("|Red|Green|Blue")


def test_a_fourth_sample_never_reaches_the_rgb48_arm_here():
    """`:125-128`'s `Gray` channel is unreachable, and the reason is one tag upstream.

    `FileOpener` adds a fourth slice named `Gray` when `fi.samplesPerPixel==4`, and that
    file type can only arrive from `TiffDecoder.java:460-465` — the `spp 4` branch whose
    own comment is `//assume cmyk` and which `opener._file_type` deliberately does not
    transcribe. So a four-sample 16-bit TIFF is `GRAY16_UNSIGNED` here, not `RGB48`, and
    the `Gray` arm has no case to reach it through.

    Asserted rather than left implicit, because the alternative reading — that the arm was
    simply forgotten — is the one a reader would take. `_image_type` then refuses the page
    on its shape, which is the failure a caller sees.
    """
    import tifffile

    arr = (np.arange(4 * 4 * 4, dtype=np.uint16).reshape(4, 4, 4) * 300)
    buf = io.BytesIO()
    tifffile.imwrite(buf, arr, photometric="rgb", extrasamples=["unspecified"])
    with tifffile.TiffFile(io.BytesIO(buf.getvalue())) as tf:
        page = tf.pages[0]
        assert int(page.samplesperpixel) == 4
        assert opener._file_type(page) == opener.TYPE_GRAY16_UNSIGNED
        assert opener._file_type(page) != opener.TYPE_RGB48
        # And the guard inside the arm, in case a later ticket teaches `_file_type` the
        # `spp 4` branch without teaching this one the `Gray` channel: it refuses by name
        # rather than silently reading three of the four samples.
        with pytest.raises(NotTranscribed, match="Gray channel"):
            opener.rgb48_channels(page.asarray(), 4)


def test_an_rgb48_tiff_with_no_overlay_opens_as_three_channels():
    """`FileOpener.java:131`'s `setDimensions(nChannels, 1, 1)`, through the real reader.

    `hela-cells.tif` cannot reach this — its overlay stops the open — so the assertion
    that the samples become **channels** and not slices goes through a constructed TIFF
    instead. Both claims are needed and neither implies the other: the digest test above
    would pass with the planes stacked as slices (same pixels, same order), and this would
    pass with the channels de-interleaved backwards.
    """
    import tifffile

    arr = (np.arange(3 * 5 * 4, dtype=np.uint16).reshape(3, 5, 4) * 700)
    buf = io.BytesIO()
    tifffile.imwrite(buf, np.moveaxis(arr, 0, -1), photometric="rgb")
    imp = opener.open_tiff_stream(io.BytesIO(buf.getvalue()), "rgb48.tif")
    assert imp.dimensions()[2:] == (3, 1, 1)
    assert imp.slice_labels == ["Red", "Green", "Blue"]
    assert imp.bit_depth() == 16
    # And the wrap `FileOpener.java:138-142` does unconditionally, with **its** default
    # mode rather than `URLOpener`'s: no `mode=` line, so COMPOSITE.
    assert imp.composite and imp.display_mode == composite_image.COMPOSITE
    # `:143-151` — no saved ranges, so all three channels take the reader's own extent over
    # every sample it read, not each channel's own.
    lo, hi = float(arr.min()), float(arr.max())
    assert [(l.min, l.max) for l in imp.luts] == [(lo, hi)] * 3


# ---------------------------------------------------------------------------
# 6. The registry
# ---------------------------------------------------------------------------

def test_the_five_composites_are_among_the_built_and_so_is_hela_now(app):
    """#52's criterion 8, which said 11 to **16** and 25 to **20**.

    **The totals have moved three times since and this file does not own them.** #55 built
    both `.dcm.zip` rows (18 and 18), #57 the sixteen the JDK decodes (34 and 2), and #60
    the last two (36 and 0), so the literals below are the partition's *shape* rather than
    its size: what this file owns is that its own five are built. The exhaustive count
    lives in `test_open_samples_rows.py`, once.

    `HeLa Cells (48-bit RGB)` used to be asserted **out** of the built set here, and the
    test's name said so. It is in now — #52 gave it its pixels and #60 its overlay — and
    renaming rather than deleting keeps the pair legible: this file built the half that was
    a `CompositeImage`, and a different ticket built the half that was a `TextRoi`.
    """
    # Six of the 36 rows come from an install, so the tree has 30 without one — ADR 0017
    # §4, and `tests/fiji_rows.py` builds a `MainWindow` against this desktop's install
    # rather than replaying them (#236), so the rows are the install's own.
    fiji_rows.needs_install()
    fiji_rows.build()
    labels = {label for label, _name in url_opener.sample_image_rows()}
    assert len(labels) == 36
    assert not executer.OPEN_SAMPLES_BUILT & set(executer.OPEN_SAMPLES_GAPS)
    assert executer.OPEN_SAMPLES_BUILT | set(executer.OPEN_SAMPLES_GAPS) == labels
    assert set(FIVE) <= executer.OPEN_SAMPLES_BUILT
    assert HELA in executer.OPEN_SAMPLES_BUILT


def test_hela_stopped_at_its_overlay_and_no_longer_stops_at_all(tmp_path, cached_six):
    """The row's reason moved twice, and the second move ended it.

    #52 built RGB48, so a refusal naming it became false and the message was corrected to
    name the overlay instead — which is what this test used to assert. #60 built the
    overlay, so there is no refusal left to inspect and the row opens.

    What is worth keeping is the *shape* of the claim: `img.px` is the RGB48 half this file
    built and `img.ovl` is the `TextRoi` half #60 built, so asserting both here is how a
    regression in either one reads as this row rather than as a decoder.

    **There is no `img.lut` key on this row** — it does not move one, which is why the cell
    is 24 keys and not 25 — so the composite half is evidenced by the pixels. Reading a key
    the cell does not carry would be a `KeyError` here rather than a weaker assertion, which
    is how this line got written correctly on the second attempt.
    """
    assert HELA not in executer.OPEN_SAMPLES_GAPS
    cs.precondition("a", tmp_path / "a")     # or the open would be the cache's
    imp = url_opener.open_sample(ROWS[HELA]["arg"])
    cell = _cell(HELA)
    assert "img.lut" not in cell
    assert cs.overlay_string(imp) == cell["img.ovl"]
    assert cs.stack_digest(imp) == cell["img.px"]
