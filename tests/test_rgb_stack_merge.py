"""PyFiji's `Image ▸ Color ▸ Merge Channels...` against ij1 1.54p's own, cell for cell.

The reference is `docs/wayfinder/rgb-stack-merge-reference.tsv` — 102 rows measured by
`tools/rgb_stack_merge_reference.js`, which drives `ij.plugin.RGBStackMerge`,
`ij.plugin.CompositeConverter`, `ij.CompositeImage` and `ij.process.LUT` under the bundled
JRE's `jjs` with **no Fiji running and no file opened**. Findings in
`docs/wayfinder/rgb-stack-merge.md` (#90).

Three tiers, failing differently on purpose, the arrangement `test_find_maxima.py`,
`test_file_saver.py`, `test_gaussian_blur.py` and `test_filters3d.py` share:

- **Against the committed reference** — one test per group over every cell, plus a test of
  the reference's own *shape*, because a reference that has quietly lost a column still
  reports that every cell agrees. Runs anywhere: it needs neither Fiji nor anything under
  `build/`, because both sides build the specimens from a recipe and each row carries the
  digest that proves it.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference
  in front of it: that a hole in the array moves the position and not the colour, that the
  merge empties the stacks it was given and the size getters then lie, that one coloured
  channel decides every channel's palette, and that the first channel decides the output
  type while the rest are silently rescaled.
- **The named absences** — that four arms refuse by name, that the row runs where three
  neighbouring filters still refuse, and what the reference cannot say about slice labels.
"""
from __future__ import annotations

import csv
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import rgb_stack_merge_survey as rsm                                 # noqa: E402

from pyfiji.ij1 import color_processor, composite_converter          # noqa: E402
from pyfiji.ij1 import composite_image, executer, image_plus         # noqa: E402
from pyfiji.ij1 import image_stack, lut as lut_mod, macro            # noqa: E402
from pyfiji.ij1 import rgb_stack_merge as rgbm                       # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

REF = rsm.read_reference()
GROUPS = sorted({r["group"] for r in REF})


def _env() -> dict[str, str]:
    """`rgb-stack-merge-env.tsv` as a dict — what the reference run's environment was."""
    with rsm.ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def _plane(value, w=5, h=4, dtype=np.uint8) -> np.ndarray:
    return np.full((1, 1, 1, h, w), value, dtype=dtype)


def _image(title, value, w=5, h=4, dtype=np.uint8) -> image_plus.ImagePlus:
    return image_plus.ImagePlus.from_array(title, _plane(value, w, h, dtype))


# ---------------------------------------------------------------------------
# 1. against the committed reference
# ---------------------------------------------------------------------------
def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """`in_md5`, the join between the two languages' specimen builders.

    A merge reference cannot start from a file PyFiji reads: resolving `ij.io.Opener` would
    load this machine's `IJ_Prefs.txt` (#89's correction to `measuring.md` §3), and a TIFF
    also arrives carrying a **display range**, which is one of the things this reference is
    about — `getPixels`' `convertToByte(true)` scales by it and `mergeHyperstacks` copies it
    into every channel's LUT.

    A `merge` or `stacks` row's `in_md5` is one digest per channel **slot**, so the check is
    positional: it has to catch a recipe edit that swapped two specimens as well as one
    that changed a voxel.
    """
    seen = {name: rsm.digest(rsm.build(name)) for name in rsm.SPECIMENS}
    joined = 0
    for row in REF:
        if row["group"] in ("merge", "stacks"):
            recorded = row["in_md5"].split("|")
            slots = [] if row["channels"] == "empty" else row["channels"].split("+")
            for i, name in enumerate(slots):
                if name == "-":
                    continue
                assert seen[name] == recorded[i], (row["group"], row["channels"], name)
                joined += 1
        elif row["specimen"] in seen and row["in_md5"] != "-":
            assert seen[row["specimen"]] == row["in_md5"], row["specimen"]
            joined += 1
    # Every specimen has to be *reached* by the join, or a recipe edit to an unused one is
    # invisible — the same shape as #88's own version of this test.
    assert joined == 135
    reached = {n for row in REF for n in row["channels"].split("+")} | {
        row["specimen"] for row in REF}
    assert set(rsm.SPECIMENS) <= reached


@pytest.mark.parametrize("group", GROUPS)
def test_every_cell_agrees_with_ij1(group):
    """One test per group, so a failure names which part of the class moved.

    `pyfiji_row` is `--compare`'s own driver, shared deliberately: two spellings of *how a
    row is driven* is how a suite and its survey come to disagree about what passed.

    A row ij1 **threw** on is compared on `outcome` alone, because matching a Java
    exception's wording would be measuring the JVM;
    `test_an_rgb_source_in_a_two_channel_merge_is_the_one_row_ij1_throws_on` pins the one
    row that reaches it by name.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows, group
    for row in rows:
        got = rsm.pyfiji_row(row)
        if row["outcome"] == "THREW":
            assert got["outcome"] == "THREW", (row["group"], row["channels"])
            continue
        for column in rsm.RESULT_COLUMNS:
            assert str(got.get(column)) == str(row[column]), (
                f'{group} {row["door"]} {row["channels"]} keep={row["keep"]}: {column}')


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has lost a column still reports that every cell agrees.

    So the shape is pinned: how many rows, which groups, and that the cases a disagreement
    would have to hide inside are all present. Three are load-bearing and named, because
    each is the whole of one finding and none is reachable from the others.
    """
    assert len(REF) == 109
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {"composite": 5, "duplicate": 16, "lut": 13, "merge": 36,
                      "names": 22, "stacks": 17}

    merge = [(r["channels"], r["keep"]) for r in REF if r["group"] == "merge"]
    # smFRETanalyzer's own call, at both `keep` values so the destruction has a control.
    assert ("tgt8+-+src8", "false") in merge, "smFRETanalyzer's one call site"
    assert ("tgt8+-+src8", "true") in merge
    # And the same pair with no hole, which is what makes the colour-at-the-original-index
    # finding a difference between two rows rather than an assertion about one.
    assert ("tgt8+src8", "false") in merge
    # A nine-channel merge, the only case that reaches `CompositeImage`'s COMPOSITE ->
    # COLOR fallback.
    assert any(r["dims"] == "9/1/1" and r["mode"] == "2" for r in REF)
    # An eight-channel one, the only case that reaches `colors[j] == null`.
    assert any(r["dims"] == "8/1/1" for r in REF)

    # The four `null` answers and the one throw, counted rather than found by accident.
    assert len([r for r in REF if r["outcome"] == "NULL"]) == 7
    assert len([r for r in REF if r["outcome"] == "THREW"]) == 1
    # `stacks` drives the `blank` arm at both extremes: one null channel and three.
    stacks = [r["channels"] for r in REF if r["group"] == "stacks"]
    assert "-+-+-" in stacks and "tgt8+-+src8" in stacks
    assert "inv8+tgt8+-" in stacks, "the invert arm, which needs an inverting LUT"

    # **The seven cases appended after the mutation pass**, each the only row that can see
    # one line. Named here rather than counted, because a re-run that dropped one would
    # leave the totals above right and a mutant alive.
    assert ("stk8b+stk8", "true") in merge, "the frames>1 title arm, not slices>1"
    assert ("f32+s16", "true") in merge, "addSlice's range comes off the first slice only"
    titles = [r["channels"] for r in REF if r["group"] == "names"]
    for case in ("cells red,more red,*None*",        # the colour scan's direction
                 "ax red,axgreen,*None*",            # substring(0, index-1)
                 "C1-s,C3-s,*None*",                 # channel==1 && autoFillDisabled
                 "nothing,C2-x,*None*",              # autoFillDisabled being read at all
                 "C1-,a gray b,*None*"):             # colors[3] is "gray", not "white"
        assert case in titles, case


def test_the_environment_table_records_the_run_as_preference_free():
    """The env table's job here is to say the run *never acquired* an ambient value.

    #89's rule is a measured **pair** (what the preference was, before and after); #87's is
    stronger — the run does not read the file at all and proves it. This subject reads no
    preference on any path, so the pair is `0`/`0` and that is the whole claim.

    The reach is what makes it non-trivial: #88's rule extends the static-initialiser check
    to every class the *specimens* travel through, and these go through `ImageStack.create`
    → `NewImage`, whose five static field initialisers are `Prefs.getInt` calls.
    """
    env = _env()
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.ijPrefsSizeBefore"] == "0"
    assert env["prefs.ijPrefsSizeAfter"] == "0"
    assert env["prefs.loaded"] == "false"
    assert env["rows"] == str(len(REF))
    assert int(env["rows.ok"]) + int(env["rows.null"]) + int(env["rows.threw"]) == len(REF)
    assert env["specimens"] == str(len(rsm.SPECIMENS))


# ---------------------------------------------------------------------------
# 2. against nothing at all — the rules a reimplementation gets wrong
# ---------------------------------------------------------------------------
def test_the_call_shape_smfretanalyzer_uses_is_a_hole_in_the_middle():
    """`RGBStackMerge.mergeChannels(new ImagePlus[]{target, null, source}, false)`.

    The plugin's own call, driven as the plugin makes it: three slots, the middle one null,
    `keep=false`. Two channels out, red and **blue** — and the whole point is the blue.
    """
    target, source = _image("target", 10), _image("transformed source", 200)
    merged = rgbm.merge_channels([target, None, source], False)
    assert merged is not None
    assert merged.n_channels == 2 and merged.stack_size() == 2
    assert merged.composite and merged.display_mode == composite_image.COMPOSITE
    red = composite_image.lut_from_color(composite_image.COLORS[0])
    blue = composite_image.lut_from_color(composite_image.COLORS[2])
    assert np.array_equal(merged.luts[0].palette, red.palette)
    assert np.array_equal(merged.luts[1].palette, blue.palette), (
        "channel 2 of the result takes defaultColors[2], not defaultColors[1]")


def test_the_hole_moves_the_position_and_not_the_colour():
    """`images2[j] = images[i]` against `colors[j] = defaultColors[i]` (`:276-278`).

    One loop, two indices, and the reference has the pair of rows that separates them. This
    is that pair as a single assertion: the *pixels* of `[a, null, b]` and `[a, b]` are
    identical and their **channel 2 palettes are not**.
    """
    def merged(channels):
        return rgbm.merge_channels(channels, True)

    with_hole = merged([_image("a", 10), None, _image("b", 200)])
    without = merged([_image("a", 10), _image("b", 200)])
    assert np.array_equal(image_stack.stack_of(with_hole).volume(),
                          image_stack.stack_of(without).volume())
    assert not np.array_equal(with_hole.luts[1].palette, without.luts[1].palette)
    # And two holes skip two indices at once — channel 2 becomes `defaultColors[3]`, white.
    two_holes = merged([_image("a", 10), None, None, _image("b", 200)])
    white = composite_image.lut_from_color(composite_image.COLORS[3])
    assert np.array_equal(two_holes.luts[1].palette, white.palette)


def test_fewer_than_two_channels_is_a_null_rather_than_an_error():
    """`if (channels<2) return null` (`:269`) — and it is not an empty image either.

    A Java caller then dereferences it, which is what `Filters3D.filterHyperstack` would do
    at `:136`. Four shapes reach it and all four answer the same way.
    """
    one = _image("only", 10)
    assert rgbm.merge_channels([one], False) is None
    assert rgbm.merge_channels([None, one], False) is None
    assert rgbm.merge_channels([None, None], False) is None
    assert rgbm.merge_channels([], False) is None
    # And nothing was consumed on the way out: the count happens before the stacks do.
    assert image_stack.stack_of(one).size() == 1


def test_the_merge_empties_the_stacks_it_was_given_and_the_getters_then_lie():
    """`stacks[c].deleteSlice(1)` per plane when `keep` is false (`:308-309`).

    The second instance of #88's *"a public static can consume the object you handed it"*,
    and sharper than the first because two ij1 getters go on answering as if nothing had
    happened: `getStackSize()` clamps `stack.size()<=0` up to **1**
    (`ImagePlus.java:1243`). So a three-slice source comes back from a merge reporting a
    stack size of 1, and `getStack().size()` is the only reading that says 0.

    smFRETanalyzer passes `keep=false`, so this is what happens to its two inputs.
    """
    volume = np.arange(3 * 4 * 5, dtype=np.uint8).reshape(1, 3, 1, 4, 5)
    a = image_plus.ImagePlus.from_array("C1-movie", volume)
    b = image_plus.ImagePlus.from_array("C2-movie", volume.copy())
    assert a.stack_size() == 3 and b.stack_size() == 3
    merged = rgbm.merge_channels([a, b], False)
    assert merged.stack_size() == 6
    assert image_stack.stack_of(a).size() == 0, "the stack is empty"
    assert image_stack.stack_of(b).size() == 0
    assert a.stack_size() == 1, "and getStackSize() says 1, not 0 and not 3"
    assert b.stack_size() == 1
    # `keep=True` is the control, and it duplicates the processors instead.
    c = image_plus.ImagePlus.from_array("C1-movie", volume.copy())
    d = image_plus.ImagePlus.from_array("C2-movie", volume.copy())
    rgbm.merge_channels([c, d], True)
    assert image_stack.stack_of(c).size() == 3 and c.stack_size() == 3


def test_one_coloured_channel_leaves_every_other_channel_on_the_grey_ramp():
    """`allGrayLuts` is scanned over **all** the channels and gates **each** (`:321-332`).

    So the palette decision is not per channel at all. Two merges, one specimen apart:

        both channels grey   -> red and green
        one channel cyan     -> cyan and **the grey ramp**, not cyan and green

    Measured, and it is the coupling a per-channel reading misses.
    """
    grey_a, grey_b = _image("a", 10), _image("b", 200)
    both_grey = rgbm.merge_channels([grey_a, grey_b], True)
    red = composite_image.lut_from_color(composite_image.COLORS[0])
    green = composite_image.lut_from_color(composite_image.COLORS[1])
    assert np.array_equal(both_grey.luts[0].palette, red.palette)
    assert np.array_equal(both_grey.luts[1].palette, green.palette)

    coloured = _image("cyan channel", 40)
    coloured.color_model = composite_image.lut_from_color(composite_image.COLORS[4])
    with_colour = rgbm.merge_channels([coloured, _image("b", 200)], True)
    assert np.array_equal(with_colour.luts[0].palette, coloured.color_model.palette)
    assert np.array_equal(with_colour.luts[1].palette, lut_mod.grayscale().palette), (
        "channel 2 keeps its own grey ramp rather than being coloured green")


def test_an_inverting_lut_is_destroyed_where_a_colour_lut_is_preserved():
    """`isColorLut` and `isInvertedLut` are **different rules**, and the pair proves it.

    An inverting grey ramp is grey at every entry, so `isColorLut()` is false, so
    `allGrayLuts` stays true, so the channel is **recoloured** and the inversion is lost.
    A cyan ramp is not grey, so it is kept. One test rather than two, because the finding
    is the contrast and not either half.
    """
    inverting = _image("inverted red", 10)
    inverting.color_model = lut_mod.inverting()
    assert inverting.color_model.is_inverted()
    assert not rgbm._is_color_lut(inverting)
    merged = rgbm.merge_channels([inverting, _image("b", 200)], True)
    red = composite_image.lut_from_color(composite_image.COLORS[0])
    assert np.array_equal(merged.luts[0].palette, red.palette)
    assert not merged.luts[0].is_inverted(), "the inversion did not survive"


def test_a_channel_past_the_default_colours_keeps_its_own_palette():
    """`colors = new Color[channels]` filled only `if (i<defaultColors.length)` (`:277-278`).

    So channel 8 has no default colour, `colors[c] is None` fails `:332`, and the `else`
    hands it the **source's** palette. Reachable only through the static door, since the
    dialog offers seven Choices — which is why the reference has one row for it and the
    dialog's `MAX_CHANNELS` is a different number from `CompositeImage`'s.
    """
    assert rgbm.MAX_CHANNELS == 7 and composite_image.MAX_CHANNELS == 8
    eight = [_image(f"c{i}", i * 10) for i in range(8)]
    merged = rgbm.merge_channels(eight, True)
    assert merged.n_channels == 8
    yellow = composite_image.lut_from_color(composite_image.COLORS[6])
    assert np.array_equal(merged.luts[6].palette, yellow.palette)
    assert np.array_equal(merged.luts[7].palette, lut_mod.grayscale().palette), (
        "channel 8 is past defaultColors, so it keeps the source's grey ramp")
    # And nine drops the mode from COMPOSITE to COLOR (`CompositeImage.java:66-67`).
    nine = [_image(f"c{i}", i * 10) for i in range(9)]
    assert rgbm.merge_channels(nine, True).display_mode == composite_image.COLOR


def test_the_first_channel_decides_the_type_and_the_rest_are_rescaled():
    """`ImageStack.addSlice(String, ImageProcessor)`'s `convertType` (`:129-141`).

    The static door has **no** bit-depth check — that guard is the row's `:153-156` — so a
    mixed merge succeeds and the first slice's depth wins. Every later channel is
    `convertToByte(true)`/`convertToShort(true)`'d through **its own** display range, and
    the channel's LUT still carries the range it had, so the merged image can describe
    pixels that no longer exist.

    Measured: a 16-bit 1000 against a 0..65535 range arrives as 4.
    """
    eight = _image("C1-8bit", 10)
    sixteen = image_plus.ImagePlus.from_array(
        "C2-16bit", _plane(1000, dtype=np.uint16))
    sixteen.set_display_range(0, 65535)
    merged = rgbm.merge_channels([eight, sixteen], True)
    assert merged.bit_depth() == 8, "the first channel decided"
    volume = image_stack.stack_of(merged).volume()
    assert volume[0, 0, 0] == 10
    assert volume[1, 0, 0] == 4, "1000 of 65535 scaled into a byte"
    assert merged.luts[1].max == 65535.0, "and the LUT still says 0..65535"
    # Swapping them swaps which channel is destroyed, which is what makes the rule about
    # order rather than about depth.
    other = rgbm.merge_channels(
        [image_plus.ImagePlus.from_array("C1-16bit", _plane(1000, dtype=np.uint16)),
         _image("C2-8bit", 10)], True)
    assert other.bit_depth() == 16


def test_the_title_has_three_arms_and_only_one_of_them_is_a_substring():
    """`:313-317` — `substring(3)`, `"Merged"` or `"Composite"`, in that order.

        if (title.startsWith("C1-")) title = title.substring(3);
        else title = frames>1?"Merged":"Composite";

    So the frame count decides only when the first channel's title does not start `C1-`,
    and all three arms are reachable. `"Merged"` needed a case appended to the reference
    after its first run, because every original case either started `C1-` or had one frame.
    """
    a, b = _image("C1-movie.tif", 10), _image("C2-movie.tif", 200)
    assert rgbm.merge_channels([a, b], True).title == "movie.tif"
    assert rgbm.merge_channels([_image("plain", 10), _image("other", 200)],
                               True).title == "Composite"
    # **`startsWith("C1-")` and not `startsWith("C1")`**, which only a title starting `C1`
    # without the hyphen can tell apart — and `substring(3)` of one of those would cut into
    # the name rather than off the prefix. No reference row carries such a title, so the
    # mutation pass is what asked for this line.
    assert rgbm.merge_channels([_image("C1x-cells", 10), _image("b", 200)],
                               True).title == "Composite"
    frames = np.arange(6 * 3 * 4, dtype=np.uint8).reshape(2, 3, 1, 3, 4)
    two_frames = [image_plus.ImagePlus.from_array(f"F{i}", frames.copy())
                  for i in range(2)]
    for imp in two_frames:
        imp.set_dimensions(1, 3, 2)
    assert rgbm.merge_channels(two_frames, True).title == "Merged"


def test_the_merged_image_is_a_hyperstack_even_when_it_has_one_plane():
    """`imp2.setOpenAsHyperStack(true)` at `:340` is **unconditional**.

    `CompositeImage`'s own constructor sets it only when `channels != stackSize`
    (`CompositeImage.java:95-96`), and `mergeHyperstacks` then sets it anyway — so a
    two-channel single-plane merge comes back a hyperstack, which a saved TIFF says out
    loud. Measured on every one of the 30 `merge` rows that produced an image.
    """
    merged = rgbm.merge_channels([_image("a", 10), _image("b", 200)], True)
    assert merged.n_channels == merged.stack_size() == 2
    assert merged.open_as_hyperstack, "unconditional at :340"
    # The contrast, one layer down: the wrap alone would have left it false.
    plain = image_plus.ImagePlus.from_array(
        "two", np.stack([_plane(1)[0, 0, 0], _plane(2)[0, 0, 0]]).reshape(1, 1, 2, 4, 5))
    composite_image.wrap(plain, composite_image.COMPOSITE, channels=2)
    assert not plain.open_as_hyperstack


def test_the_channels_interleave_within_each_frame_and_slice():
    """`for t { for z { for c` (`:298-300`) — `t` outermost and the channel innermost.

    So a merge of two 3-slice, 2-frame hyperstacks is `c1z1t1, c2z1t1, c1z2t1, ...`, which
    is `getStackIndex`'s order and the only arrangement `setDimensions(channels, slices,
    frames)` then reads correctly. A loop nested the other way gives the same slice *count*
    and a scrambled stack, which is why the two hyperstack specimens carry a distinct value
    per plane.
    """
    left = np.arange(1, 7, dtype=np.uint8).repeat(12).reshape(2, 3, 1, 3, 4)
    right = (left + 100).astype(np.uint8)
    a = image_plus.ImagePlus.from_array("C1-h", left)
    b = image_plus.ImagePlus.from_array("C2-h", right)
    for imp in (a, b):
        imp.set_dimensions(1, 3, 2)
    merged = rgbm.merge_channels([a, b], True)
    assert (merged.n_channels, merged.n_slices, merged.n_frames) == (2, 3, 2)
    flat = image_stack.stack_of(merged).volume()[:, 0, 0]
    assert list(flat) == [1, 101, 2, 102, 3, 103, 4, 104, 5, 105, 6, 106]


def test_is_duplicate_scans_backwards_and_compares_identity():
    """`isDuplicate`, `:344-351` — `i < index`, and `==`.

    Two things a digest cannot tell you: the **first** occurrence of a repeated image is
    never a duplicate, and two images with identical pixels are not duplicates of each
    other. Sixteen reference rows, and this is the pair of cases that separates them.
    """
    a, b = _image("a", 10), _image("b", 200)
    same_pixels = _image("a", 10)
    assert [rgbm.is_duplicate(i, [a, a, a]) for i in range(3)] == [False, True, True]
    assert [rgbm.is_duplicate(i, [a, b, a]) for i in range(3)] == [False, False, True]
    assert [rgbm.is_duplicate(i, [a, same_pixels]) for i in range(2)] == [False, False]
    assert np.array_equal(image_stack.stack_of(a).volume(),
                          image_stack.stack_of(same_pixels).volume()), (
        "identical pixels, and still not duplicates")


def test_the_null_channels_of_one_merge_share_one_blank_array():
    """`blank = new byte[w*h]` once per `mergeStacks` call (`:372`), returned by `getPixels`.

    So every null channel of one merge aliases **one** array. Nothing writes through it,
    which is what makes the sharing unobservable in the pixels — so it is asserted at the
    seam instead, by handing `get_pixels` a null stack twice and checking the same object
    comes back. `Filters3D.filterRGB` can never reach the arm at all.
    """
    merge = rgbm.RGBStackMerge()
    blank = np.zeros((4, 5), dtype=np.uint8)
    assert rgbm.get_pixels(None, 1, 0, blank) is blank
    assert rgbm.get_pixels(None, 1, 2, blank) is blank
    # And three nulls give an all-black opaque RGB stack, which is the arm's purest reading.
    out = merge.merge_stacks(5, 4, 1, None, None, None, True)
    assert out.bit_depth == 24
    assert np.all(out.volume() == 0xFF000000)


def test_the_invert_arm_is_the_plain_complement_despite_how_it_reads():
    """`(byte)(255-pixels2[i]&255)` (`:446`), which binds as `(255 - signed) & 255`.

    `511 - v` is congruent to `255 - v` modulo 256, so the sign extension cancels out at
    every input and the answer is the plain complement — asserted over all 256 rather than
    on a sample, because the whole question is whether some input differs.

    And the **copy** at `:443-444` is the load-bearing line, not the arithmetic: the byte
    arm of `getPixels` hands back the source's own array, so inverting in place would
    invert the caller's image.
    """
    every = np.arange(256, dtype=np.uint8)
    assert np.array_equal(rgbm.invert(every), 255 - every)
    source = np.arange(256, dtype=np.uint8)
    out = rgbm.invert(source)
    assert out is not source and np.array_equal(source, every), "the source is untouched"


def test_the_merged_alpha_byte_is_always_opaque():
    """`setRGB` writes `0xff000000` unconditionally (`ColorProcessor.java:578`).

    So an RGB merge is opaque whatever the sources were — the same byte `Gaussian Blur...`
    keeps, because `ColorProcessor.setPixels` writes one channel at a time through
    `resetMask`. Two RGB paths in one menu, two answers, and #87's suite asserts the other
    half.
    """
    packed = color_processor.set_rgb(np.zeros((2, 2), np.uint8),
                                     np.zeros((2, 2), np.uint8),
                                     np.zeros((2, 2), np.uint8))
    assert np.all(packed == 0xFF000000)
    # And `getRGB` is where it is dropped: three channels out of four.
    plane = image_stack.Stack.of(
        np.full((1, 2, 2), 0x00FFFFFF, dtype=np.uint32),
        image_plus.COLOR_RGB).get_processor(1)
    assert len(color_processor.get_rgb(plane)) == 3
    assert np.all(color_processor.get_channel(plane, 4) == 0), "getChannel(4) can see it"


def test_the_choice_defaults_are_seven_answers_with_one_shared_state():
    """`getInitialNames` calls `getName(1..7)` against one `firstChannelName` (`:221-226`).

    Five of the six behaviours the reference measures, in the order they surprise:

    * the scans run **backwards**, so the last matching C1 title wins — and *which* one
      wins decides what all six other channels may match;
    * a C1 title shorter than three characters returns `*None*` and does **not** disable
      autofill, because `name` was found;
    * exactly three characters is allowed, and `substring(3)` of `"C1-"` is `""` — a filter
      that matches everything;
    * the colour scan is case-sensitive, and channel 1 finding nothing disables all six;
    * a title that *is* the colour word leaves `firstChannelName` null, so the rest are
      unfiltered.

    Driven through `get_initial_names` because the state is what is under test: seven
    separate `get_name` calls on seven fresh instances would answer differently.
    """
    def names(*titles):
        return rgbm.RGBStackMerge().get_initial_names(list(titles))

    # Backwards: `C1-b.tif` wins, so `firstChannelName` is `b.tif` and C2-b.tif matches.
    assert names("C1-a.tif", "C1-b.tif", "C2-b.tif", rgbm.NONE)[:2] == [
        "C1-b.tif", "C2-b.tif"]
    # Too short: `*None*` for channel 1, and channel 2 still works.
    assert names("C1", "C2-x", rgbm.NONE)[:2] == [rgbm.NONE, "C2-x"]
    # Exactly three, so the filter is the empty string.
    assert names("C1-", "C2-", rgbm.NONE)[:2] == ["C1-", "C2-"]
    # Case-sensitive, and channel 1's failure is contagious.
    assert names("cells RED", "cells GREEN", rgbm.NONE) == [rgbm.NONE] * 7
    # A colour word at index 0 leaves the filter unset; one at index > 0 sets it.
    assert names("red", "green", "blue", rgbm.NONE)[:3] == ["red", "green", "blue"]
    assert names("C1-cells", "C2-other", rgbm.NONE)[:2] == ["C1-cells", rgbm.NONE]
    # smFRETanalyzer's own two titles match neither scan, so a click offers nothing.
    assert names("target", "transformed source", rgbm.NONE) == [rgbm.NONE] * 7


def test_make_composite_consumes_a_stack_and_spares_a_single_plane():
    """`CompositeConverter.makeComposite`, and the asymmetry is the finding.

    A one-plane RGB image goes through `CompositeImage`'s own constructor and survives; a
    stack goes through `convertRGBToComposite`, which walks it deleting slice 1. One call,
    two answers about whether the argument is still usable — measured, `srcsizes` 1 against
    0.
    """
    single = image_plus.ImagePlus.from_array(
        "one", np.full((1, 1, 1, 4, 5), 0xFF0A14C8, dtype=np.uint32))
    out = composite_converter.make_composite(single)
    assert out.n_channels == 3 and not out.open_as_hyperstack
    assert image_stack.stack_of(single).size() == 1, "the single-plane arm spares it"

    stack = image_plus.ImagePlus.from_array(
        "two", np.full((1, 2, 1, 4, 5), 0xFF0A14C8, dtype=np.uint32))
    out2 = composite_converter.make_composite(stack)
    assert (out2.n_channels, out2.n_slices) == (3, 2) and out2.open_as_hyperstack
    assert image_stack.stack_of(stack).size() == 0, "and the stack arm consumes it"

    # `null` for every other depth, which a Java caller then dereferences.
    for dtype, kind in ((np.uint8, "8-bit"), (np.uint16, "16-bit"),
                        (np.float32, "32-bit")):
        assert composite_converter.make_composite(
            image_plus.ImagePlus.from_array(kind, _plane(1, dtype=dtype))) is None, kind


def test_the_stack_cache_is_what_makes_the_destruction_observable():
    """`ImagePlus.getStack`'s `this.stack = s` (`:1783`), and why the adapter caches.

    A first draft of `image_stack.stack_of` rebuilt the view on every call — which is the
    obvious thing for an ADR 0007 adapter to do and would have made the deletion land on a
    throwaway. This is the property that draft did not have.
    """
    imp = _image("a", 10)
    first = image_stack.stack_of(imp)
    assert image_stack.stack_of(imp) is first, "one view, cached like ij1's"
    first.delete_slice(1)
    assert image_stack.stack_of(imp).size() == 0, "and the damage sticks"
    # **Both of ij1's assignments clear it**, `setStack` (`:838`) and `setProcessor`
    # (`:765`) — and the second needed the mutation pass to ask for, because no #90 path
    # replaces a single plane on an image whose stack has been materialised.
    image_stack.set_stack(imp, image_stack.Stack.of(
        np.zeros((1, 4, 5), np.uint8), image_plus.GRAY8))
    assert image_stack.stack_of(imp).size() == 1
    image_stack.stack_of(imp).delete_slice(1)
    imp.set_processor(None, np.zeros((4, 5), np.uint8))
    assert image_stack.stack_of(imp).size() == 1, "setProcessor clears the cache too"


def test_a_stacks_slice_carries_the_images_palette_and_range():
    """`getProcessor`'s `cm` and its guarded `setMinAndMax` (`ImageStack.java:316-330`).

    #88 left both out on the grounds that nothing on its path read them; `mergeStacks` reads
    the first, through `isInvertedLut()` on slice 1. The range's guard is
    `min != Double.MAX_VALUE`, so a stack from `create` at 16 bits passes nothing and the
    processor scans — and a `ColorProcessor` is excluded from both.
    """
    imp = _image("inv", 10)
    imp.color_model = lut_mod.inverting()
    plane = image_stack.stack_of(imp).get_processor(1)
    assert plane.palette is not None and lut_mod.Lut(plane.palette).is_inverted()

    fresh = image_stack.create(4, 3, 2, 16)
    assert fresh.dmin == image_stack.DOUBLE_MAX
    assert image_stack.create(4, 3, 2, 16).get_processor(1).dmin is None, (
        "min == Double.MAX_VALUE, so the processor is told nothing and scans")
    # A `create`d RGB stack has no palette either way, so the null has to be asserted
    # against a stack that **does** carry one: `stack_of` copies the image's colour model
    # across, and the grey ramp is not `None`.
    rgb_image = image_plus.ImagePlus.from_array(
        "rgb", np.zeros((1, 1, 1, 4, 5), dtype=np.uint32))
    rgb_stack = image_stack.stack_of(rgb_image)
    assert rgb_stack.palette is not None, "the stack carries the image's ramp"
    assert rgb_stack.get_processor(1).palette is None, (
        "and a ColorProcessor is still given null (`ImageStack.java:323`)")


# ---------------------------------------------------------------------------
# 3. the named absences
# ---------------------------------------------------------------------------
def test_the_row_runs_where_three_neighbouring_filters_still_refuse():
    """`RGBStackMerge implements PlugIn`, so ADR 0008's protocol fits and no runner is owed.

    That is the whole difference from `Tiff...` (#89) and `Gaussian Blur...` (#87), whose
    arithmetic is *also* built and whose rows still refuse: both are `PlugInFilter`s. The
    contrast is about an interface and not about pixels. It named `Find Maxima...` (#85) as a
    third until #106 wired it — the first `PlugInFilter` row a click can run, and the reason
    the interface is the difference rather than the whole story.

    **Two frozen restatements have left this docstring, both for the same reason.**
    `len(MECHANISM_GAPS) == 3` was asserted here and #95 broke it by adding `Multiply...` and
    `Divide...`; `set(MECHANISM_GAPS.values())` replaced it and #143 took that out too. A
    count or a roster copied into a file whose subject is something else is `CONTEXT.md`'s
    thirty-second caution — the number lives in `test_menus.py`'s partition, read off `len()`
    once.
    """
    executer._register_builtins()
    factory, arg = executer.COMMANDS["Merge Channels..."]
    assert factory is rgbm.MENU_COMMAND is rgbm.RGBStackMerge
    assert arg == "", "the props value is a bare class name — color02"
    assert "Merge Channels..." not in executer.MECHANISM_GAPS


def test_one_arm_refuses_by_name_and_it_names_its_own_class():
    """ADR 0008: a transcription that guesses is worse than one that stops.

    There were **two** arms reachable without a screen and now there is one, because #94 built
    `ij.plugin.Duplicator` and the duplicate arm at `:287` was a single line —
    `test_the_same_window_twice_duplicates_it_and_the_copy_is_what_gets_eaten` below is the
    replacement. What is left:

        mergeUsingRGBProjection      `ZProjector.doRGBProjection`, which `z_projector`
                                     already refuses by name

    Asserted by driving it, not by reading the source: a refusal nothing reaches is a refusal
    nobody has checked. The `flatten` arm is the other and needs a click with four RGB
    channels; the **macro arm is not among them**, because it turned out to be four lines —
    see `test_a_click_merges_two_channels_end_to_end`.
    """
    a = _image("a", 10)
    with pytest.raises(rgbm.NotTranscribed) as proj:
        rgbm.RGBStackMerge().merge_using_rgb_projection([a], True)
    assert "doRGBProjection" in str(proj.value)


def test_the_same_window_twice_duplicates_it_and_the_copy_is_what_gets_eaten():
    """`:286-288`, live as of #94 — and the copy matters more than the copying.

        if (isDuplicate(i,images)) imp2 = imp2.duplicate();
        stacks[i] = imp2.getStack();

    `:288` takes the **duplicate's** stack, and `keep=false` then destroys as it goes — one
    slice off the front of each source per plane written (`:308-309`). So the two channels get
    two independent stacks and each starts at plane 1.

    **The pixels are what prove it.** A two-plane source picked twice comes back
    `[10, 10, 200, 200]` in `(c,z)` order — both channels read plane 1, then both read plane 2.
    Sharing one stack would have had channel 2's first bite land on plane **2**, because channel
    1 deleted plane 1 a line earlier, and then run off the end. So the duplicate is not a
    politeness: without it this call reads the wrong planes and then throws.

    **No reference row reaches this arm**, and that is the instrument rather than the class:
    both survey and generator build a fresh `ImagePlus` per slot, and `isDuplicate` is
    *identity* (`:344-351`), not pixels. So eight of the reference's recipes repeat a channel
    name and none of them repeats an object. The aliasing here is deliberate for that reason —
    it is the only door onto the line.
    """
    volume = np.zeros((1, 2, 1, 4, 5), dtype=np.uint8)
    volume[0, 0], volume[0, 1] = 10, 200
    a = image_plus.ImagePlus.from_array("a", volume)
    out = rgbm.RGBStackMerge().merge_hyperstacks([a, a], False)
    assert (out.n_channels, out.n_slices, out.n_frames) == (2, 2, 1)
    planes = image_stack.stack_of(out).volume()
    assert [int(planes[z][0][0]) for z in range(planes.shape[0])] == [10, 10, 200, 200]
    # `isDuplicate` scans **backwards**, so slot 0 is never the duplicate: it eats the source's
    # own stack and slot 1 eats the copy's. Both end empty here, and which one was eaten is
    # exactly what the plane order above distinguishes.
    assert image_stack.stack_of(a).size() == 0
    assert [rgbm.is_duplicate(i, [a, a]) for i in range(2)] == [False, True]


def test_a_macro_click_gives_a_flat_rgb_image_and_not_a_composite(sample_row_state):
    """The row, driven the way a headless suite can drive one — and the answer surprised.

    `:55` forces `createComposite = keep = ignoreLuts = false` for a macro run, so
    `(createComposite && !isRGB)` is false, `mergeHyperstacks` is false, and the dispatch
    falls to the **third** arm: `mergeStacks(w, h, d, stacks[0..2], keep)` and a 24-bit
    `ImagePlus` titled `RGB`. So the same row gives a **composite** to a click with its
    default checkbox and a **flat RGB image** to a macro, and nothing in the reference could
    have said so — it never drove the dialog.

    Two more things this is the only test of. `Macro.trimKey` keys the Choice `C1 (red):` as
    **`c1`** (`Macro.java:159-168`), which is exactly why `:56-59` rewrites the four visible
    words into `c1=`..`c4=` — a macro naming `red=` would set nothing. And a multi-word
    title needs `[brackets]`, because the options string is space-separated: `c3=transformed
    source` selects an image called `transformed`, which is to say none.

    `sample_row_state` is what restores `show_listener`, because `:208` shows the result.
    """
    from pyfiji.ij1 import image_plus as ip_mod
    shown: list = []
    ip_mod.show_listener = shown.append
    target, source = _image("target", 10), _image("transformed source", 200)
    for imp in (target, source):
        WindowManager.add_image(imp)
    WindowManager.set_current_image(target)
    # `c1=` and `c3=`, so the hole is in green — smFRETanalyzer's own shape, arrived at
    # through the dialog instead of through the static.
    macro.set_options("c1=target c3=[transformed source]")
    try:
        # `run(arg)` is `void` in ij1 and returns nothing here, so the result is the one
        # `mergeStacks()` returns; the two-line `run` is walked by the next test.
        merged = rgbm.RGBStackMerge().merge_stacks_dialog()
    finally:
        macro.reset()
    assert merged is not None and shown == [merged], ":208 shows the result"
    assert merged.title == "RGB" and merged.bit_depth() == 24
    assert not merged.composite, "the macro arm forced Create-composite off"
    # **Red 10, green 0, blue 200** — the green channel is `getPixels`' shared `blank`, and
    # the alpha is `setRGB`'s unconditional `0xff`.
    volume = image_stack.stack_of(merged).volume()
    assert int(volume[0, 0, 0]) == 0xFF0A00C8
    # `keep` was forced false too, so both sources were consumed *and* closed (`:209-215`).
    assert image_stack.stack_of(target).size() == 0
    assert image_stack.stack_of(source).size() == 0
    assert list(WindowManager.images) == [], ":213 closes every source"
    # And a macro run leaves the dialog's own defaults where they were (`:85-89`).
    assert rgbm._static_create_composite is True
    assert rgbm._static_keep is False


def test_a_macro_click_with_one_channel_still_produces_an_rgb_image(sample_row_state):
    """One channel is `null` from the **static** and an image from the **row**.

    `mergeHyperstacks` returns null below two channels (`:269`), and a click never reaches
    it under a macro: `createComposite` is false, so the third arm runs `mergeStacks` with
    two null channels and produces a red-only RGB image. The static's `null` and the row's
    answer are eleven lines apart and they disagree — which is why `:187`'s
    `if (imp2==null) return` is only reachable from a **click**, where the checkbox is on.

    Driven through `run(arg)` here, which is
    `imp = WindowManager.getCurrentImage(); mergeStacks();` — so this is the one test that
    walks the two lines a click actually enters by.
    """
    from pyfiji.ij1 import image_plus as ip_mod
    shown: list = []
    ip_mod.show_listener = shown.append
    only = _image("solo", 10)
    WindowManager.add_image(only)
    WindowManager.set_current_image(only)
    macro.set_options("c1=solo")
    try:
        assert rgbm.RGBStackMerge().run("") is None, "ij1's run is void"
    finally:
        macro.reset()
    assert len(shown) == 1 and shown[0].title == "RGB"
    volume = image_stack.stack_of(shown[0]).volume()
    assert int(volume[0, 0, 0]) == 0xFF0A0000, "red only, green and blue blank"


def test_the_sentinel_default_is_what_keeps_an_unnamed_channel_empty(sample_row_state):
    """`gd.addChoice(..., macro?none:names[i])` (`:64-70`) — and the default is load-bearing.

    `Macro.getValue(options, label, defaultItem)` returns the **default** when the key is
    absent, and `getNextChoiceIndex` then leaves the widget on it
    (`GenericDialog.java:1414`). So under a macro the autofilled names would become
    *selections* rather than suggestions: a macro naming only `c1=` would silently pick up
    whatever `getInitialNames` guessed for C2 from the open windows' titles.

    The specimens are what make that visible, and the earlier macro test's cannot: `C1-x`
    and `C2-x` are titles `getName`'s first scan **does** match, where `target` and
    `transformed source` match neither. So this is the case where the sentinel is the only
    thing standing between a one-channel merge and a two-channel one.
    """
    from pyfiji.ij1 import image_plus as ip_mod
    shown: list = []
    ip_mod.show_listener = shown.append
    one, two = _image("C1-x", 10), _image("C2-x", 200)
    for imp in (one, two):
        WindowManager.add_image(imp)
    WindowManager.set_current_image(one)
    # Autofill *would* offer both: asserted first, so the test says what it is guarding
    # against rather than only that the guard held.
    assert rgbm.RGBStackMerge().get_initial_names(
        ["C1-x", "C2-x", rgbm.NONE])[:2] == ["C1-x", "C2-x"]
    macro.set_options("c1=C1-x")
    try:
        merged = rgbm.RGBStackMerge().merge_stacks_dialog()
    finally:
        macro.reset()
    volume = image_stack.stack_of(merged).volume()
    assert int(volume[0, 0, 0]) == 0xFF0A0000, "red only — C2 stayed at *None*"
    assert image_stack.stack_of(two).size() == 1, "and C2-x was never touched"


def test_the_fourth_rename_is_what_takes_a_macro_merge_to_the_flatten_arm(
        sample_row_state):
    """`gray=` -> `c4=` (`:59`) is the last of the four, and it changes the dispatch.

    And it turns out to reach the `flatten` refusal, which changes how exotic that refusal
    is. `fourOrMoreChannelRGB` is set only when a channel past C3 is filled **while
    Create-composite was off** (`:164-169`) — and `:55` forces it off for every macro run.
    So `IJ.run("Merge Channels...", "c1=a c2=b c3=c c4=d")` is an ordinary macro line that
    lands on `imp2.flatten()` (`:202-207`), not an edge case: the flatten arm is a macro's
    **normal** four-channel outcome and a click's rare one.

    Dropping the fourth rename leaves C4 unfilled, so `fourOrMoreChannelRGB` stays false and
    nothing raises — which is what makes this a test of that one line rather than of the
    refusal.
    """
    from pyfiji.ij1 import image_plus as ip_mod
    ip_mod.show_listener = lambda imp: None
    names = ("red one", "green one", "blue one", "grey one")
    for i, title in enumerate(names):
        WindowManager.add_image(_image(title, 10 + i * 40))
    WindowManager.set_current_image(WindowManager.images[0])
    macro.set_options("c1=[red one] c2=[green one] c3=[blue one] gray=[grey one]")
    try:
        with pytest.raises(rgbm.NotTranscribed) as flat:
            rgbm.RGBStackMerge().merge_stacks_dialog()
    finally:
        macro.reset()
    assert "flatten" in str(flat.value)
    assert "RGBStackMerge.java:202-207" in str(flat.value)


def test_a_click_with_nothing_open_says_so_from_the_plugins_own_line():
    """`:36-38`, and **not** `IJ.getImage`.

    `run(arg)` has no null check — `imp` is read only by `merge_using_rgb_projection` — so
    the message a click with nothing open produces is `mergeStacks`' own
    *"No images are open."* rather than `IJ.noImage`'s. One word apart, and different lines.
    """
    assert WindowManager.current_image is None
    before = len(IJ.logs)
    assert rgbm.RGBStackMerge().run("") is None
    assert any("No images are open." in line for line in IJ.logs[before:])


def test_the_progress_divisor_decides_how_often_the_bar_moves():
    """`inc = d/10; if (inc<1) inc = 1` (`:368-369`), then `if ((i%inc)==0)` (`:395`).

    The only thing this reaches is `IJ.showProgress`, which no reference column records —
    so it is asserted at the call count instead, which is what the mutation pass asked for:
    a mutant that moved the floor from 1 to 2 changed nothing any of the 109 rows could see.

    A one-slice merge reports at `i=1` **and** at `1.0` on the way out, so two calls; a
    twenty-slice one reports every second slice plus the final, so eleven.
    """
    merge = rgbm.RGBStackMerge()
    calls: list[float] = []
    original = IJ.show_progress
    try:
        IJ.show_progress = calls.append
        red = image_stack.stack_of(_image("r", 10))
        merge.merge_stacks(5, 4, 1, red, None, None, True)
        assert len(calls) == 2, "i=1 and the closing 1.0"
        calls.clear()
        deep = image_stack.Stack.of(np.zeros((20, 4, 5), np.uint8), image_plus.GRAY8)
        merge.merge_stacks(5, 4, 20, deep, None, None, True)
        assert len(calls) == 11, "every second slice of twenty, plus the closing 1.0"
        assert calls[-1] == 1.0
    finally:
        IJ.show_progress = original


def test_the_slice_labels_the_merge_copies_now_land_and_the_reference_cannot_see_it():
    """`:302` reads a label and `:305` writes it — the residue #90 named and #91 closed.

    This test used to assert the **absence**: ADR 0007 kept one label per `ImagePlus` and
    none per stack slice, so the copy was dropped and no reference row read one back. #91
    built the store, because `Concatenator` reads *and* writes labels on both of its
    concatenation paths and its reference has a `labels` column with real answers in it.

    Both halves are asserted, and the second is the one worth keeping: the copy lands, and
    **#90's reference still cannot see it** — every specimen there is built by
    `ImageStack.create` and carries no label — so the change is provably inert for all 109
    of its rows. A test that only checked the copy would not have said that.
    """
    a, b = _image("a", 10), _image("b", 20)
    a.slice_labels = ["left"]
    b.slice_labels = ["right"]
    out = rgbm.merge_channels([a, None, b], False)
    # `t`, `z`, `c` — one (t, z) and two channels, so the merged order is the array's.
    assert image_stack.stack_of(out).labels == ["left", "right"]
    assert out.slice_labels == ["left", "right"]

    assert "label" not in rsm.RESULT_COLUMNS
    assert not any("label" in column for column in rsm.INPUT_COLUMNS)
    plain = image_stack.stack_of(_image("a", 10))
    assert plain.labels == [None], "nothing #90 measures carries one"


def test_an_rgb_source_in_a_two_channel_merge_is_the_one_row_ij1_throws_on():
    """`CompositeImage`'s `"RGB stacks not supported"` (`CompositeImage.java:54-55`).

    A merge whose first channel is RGB produces a stack whose derived bit depth is 24, and
    the wrap then refuses it for having more than one slice. So the one `THREW` row of the
    reference is a real ij1 refusal rather than a broken case — and PyFiji has to reach the
    same wall, which is the arm `composite_image.wrap` did not have until #90 made it
    reachable.
    """
    rgb = image_plus.ImagePlus.from_array(
        "RGB blue", np.full((1, 1, 1, 4, 5), 0xFF0A14C8, dtype=np.uint32))
    with pytest.raises(ValueError, match="RGB stacks not supported"):
        rgbm.merge_channels([rgb, _image("a", 10)], True)
    threw = [r for r in REF if r["outcome"] == "THREW"]
    assert len(threw) == 1 and threw[0]["channels"] == "rgb+tgt8"


def test_merge_channels_finds_batch_mode_images_via_get_id_list():
    """`mergeStacks` (`:35`) reads `WindowManager.getIDList()`, so batch-mode images are visible."""
    WindowManager.reset()
    IJ.logs.clear()
    was_batch = macro.batch_mode
    macro.batch_mode = True
    try:
        for title, val in (("r.tif", 10), ("g.tif", 20), ("b.tif", 30)):
            _image(title, val).show()
        assert list(WindowManager.images) == []
        executer.run_with_options("Merge Channels...", "c1=r.tif c2=g.tif c3=b.tif create keep")
        merged = WindowManager.current_image
        assert merged is not None
        assert merged.n_channels == 3
        assert not any("No images are open." in line for line in IJ.logs)
    finally:
        macro.batch_mode = was_batch
        WindowManager.reset()
        IJ.logs.clear()
