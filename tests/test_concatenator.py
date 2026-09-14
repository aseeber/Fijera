"""PyFiji's `Image ▸ Stacks ▸ Tools  ▸ Concatenate...` against ij1 1.54p's own, cell for cell.

The reference is `docs/wayfinder/concatenator-reference.tsv` — 123 rows measured by
`tools/concatenator_reference.js`, which drives `ij.plugin.Concatenator` under the bundled
JRE's `jjs` with **no Fiji running and no file opened**. Findings in
`docs/wayfinder/concatenator.md` (#91).

Three tiers, failing differently on purpose, the arrangement `test_find_maxima.py`,
`test_file_saver.py`, `test_gaussian_blur.py`, `test_filters3d.py` and
`test_rgb_stack_merge.py` share:

- **Against the committed reference** — one test per group over every cell, plus a test of
  the reference's own *shape*, because a reference that has quietly lost a column still
  reports that every cell agrees. Runs anywhere: it needs neither Fiji nor anything under
  `build/`, because both sides build the specimens from a recipe and each row carries the
  digest that proves it.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it: that two single planes come back as a two-*frame* hyperstack, that the two
  paths destroy their sources differently, that `isDuplicated` scans forward where #90's
  scans back, that the `Image Titles` property has a stale tail, and that the display-range
  line is a pixel edit on an RGB result.
- **The pair contract and the named absences** — what `smFRETAnalyzer.loadMasks` will find
  when it reads slice 1 and slice 2 back, and the one method that is not transcribed.
"""
from __future__ import annotations

import csv
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import concatenator_survey as cs                                     # noqa: E402

from pyfiji.ij1 import composite_image, concatenator, executer       # noqa: E402
from pyfiji.ij1 import image_plus, image_stack                       # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402

REF = cs.read_reference()
GROUPS = sorted({r["group"] for r in REF})


def _env() -> dict[str, str]:
    """`concatenator-env.tsv` as a dict — what the reference run's environment was."""
    with cs.ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def _image(title, value, w=5, h=4, d=1, dtype=np.uint8) -> image_plus.ImagePlus:
    volume = np.full((1, d, 1, h, w), value, dtype=dtype)
    return image_plus.ImagePlus.from_array(title, volume)


@pytest.fixture
def dialog_state(sample_row_state):
    """What a test that drives the **row** has to put back, and it is three kinds of thing.

    `sample_row_state` (in `conftest.py`) restores `image_plus.show_listener` and resets the
    window manager, because `run(arg)` ends in `newImp.show()`. This adds the two the dialog
    itself moves:

    * **the macro options**, which are thread-local and would leak into the next test's
      `GenericDialog` as a set of fields it never declared;
    * **`all_option`, `keep_option` and `im4D_option`**, which are what the *next* dialog
      opens on (`Concatenator.java:23-29`). Leaving them is not hypothetical — the `fields`
      group reads all three back, so a dialog test that ticked "Keep" would make a reference
      row fail in whatever order pytest happened to choose.
    """
    from pyfiji.ij1 import image_plus as ip_mod
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    saved = (concatenator._all_option, concatenator._keep_option,
             concatenator._im4d_option)
    shown: list = []
    ip_mod.show_listener = shown.append
    yield shown
    macro.set_options(None)
    (concatenator._all_option, concatenator._keep_option,
     concatenator._im4d_option) = saved
    for imp in list(WindowManager.images):
        WindowManager.remove_image(imp)


# ---------------------------------------------------------------------------
# 1. against the committed reference
# ---------------------------------------------------------------------------
def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """`in_md5`, the join between the two languages' specimen builders.

    A concatenation reference cannot start from a file PyFiji reads: resolving
    `ij.io.Opener` would load this machine's `IJ_Prefs.txt` (#89's correction to
    `measuring.md` §3), and a TIFF also arrives carrying a **display range** and a
    **calibration**, both of which this reference is about — `createHypervol` takes both off
    the first image and pushes the range onto the result.

    A row's `in_md5` is one digest per image **slot**, so the check is positional: it has to
    catch a recipe edit that swapped two specimens as well as one that changed a voxel.
    """
    seen = {name: cs.digest(cs.build(name)) for name in cs.SPECIMENS}
    joined = 0
    for row in REF:
        if row["in_md5"] == "-" or row["images"] in ("empty", "-"):
            continue
        if row["group"] == "dup":
            assert seen["msk1"] == row["in_md5"], row["images"]
            joined += 1
            continue
        recorded = row["in_md5"].split("|")
        for i, name in enumerate(row["images"].split("+")):
            if name == "-":
                continue
            assert seen[name] == recorded[i], (row["group"], row["images"], name)
            joined += 1
    assert joined == 205
    # Every specimen has to be *reached* by the join, or a recipe edit to an unused one is
    # invisible — the same shape #88 and #90 use.
    reached = {n for row in REF for n in row["images"].split("+")}
    assert set(cs.SPECIMENS) <= reached


@pytest.mark.parametrize("group", GROUPS)
def test_every_cell_agrees_with_ij1(group):
    """One test per group, so a failure names which part of the class moved.

    `pyfiji_row` is `--compare`'s own driver, shared deliberately: two spellings of *how a
    row is driven* is how a suite and its survey come to disagree about what passed.

    A row ij1 **threw** on is compared on `outcome` alone, because matching a Java
    exception's wording would be measuring the JVM;
    `test_an_empty_array_is_the_one_row_ij1_throws_on` pins the one row that reaches it.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows, group
    for row in rows:
        got = cs.pyfiji_row(row)
        if row["outcome"] == "THREW":
            assert got["outcome"] == "THREW", (row["group"], row["images"])
            continue
        for column in cs.RESULT_COLUMNS:
            assert str(got.get(column)) == str(row[column]), (
                row["group"], row["door"], row["images"], row["keep"], column)


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has quietly lost a column still reports "every cell agrees".

    `measuring.md` §3's rule from #87, and the counts are the assertion: seven groups whose
    sizes are what say each door was driven, and a header that is exactly the two column
    lists the survey declares.
    """
    assert len(REF) == 123
    counts: dict[str, int] = {}
    for row in REF:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
    assert counts == {"concat": 50, "pair": 7, "static": 6, "hyper": 15, "im4d": 4,
                      "dup": 15, "maxdim": 11, "fields": 15}
    with cs.REFERENCE.open(encoding="utf-8", newline="") as fh:
        header = next(csv.reader(fh, delimiter="\t"))
    assert header == list(cs.INPUT_COLUMNS) + list(cs.RESULT_COLUMNS) + ["note"]
    outcomes = {r["outcome"] for r in REF}
    assert outcomes == {"OK", "NULL", "THREW"}
    # Five `NULL`s and one `THREW`: two null-entry arrays, three dimension mismatches,
    # and the empty array. Named here so a case that stops refusing is loud.
    assert sum(1 for r in REF if r["outcome"] == "NULL") == 5
    assert sum(1 for r in REF if r["outcome"] == "THREW") == 1


def test_the_environment_table_records_the_run_as_preference_free():
    """`Concatenator` mentions `Prefs` nowhere, and the env table is how that is *said*.

    #87's discipline rather than #89's: where #89 recorded which ambient value it took, this
    records that the run never acquired one — `ijPrefs` empty **before and after**, checked
    across every class the specimens travel through (`ImageStack.create` routes to
    `NewImage`, whose five static field initialisers are `Prefs.getInt` calls).

    `recorder.scriptMode` is the other half, and it is why `concatenate`'s `:124-129` is
    unreachable rather than skipped.
    """
    env = _env()
    assert env["prefs.ijPrefsSizeBefore"] == "0"
    assert env["prefs.ijPrefsSizeAfter"] == "0"
    assert env["prefs.propsSizeBefore"] == env["prefs.propsSizeAfter"] == "0"
    assert env["prefs.loaded"] == "false"
    assert env["recorder.scriptMode"] == "false"
    assert env["ij.instance"] == "null"
    assert env["jar"] == "ij-1.54p.jar"
    assert int(env["rows"]) == len(REF)
    assert int(env["specimens"]) == len(cs.SPECIMENS)


# ---------------------------------------------------------------------------
# 2. against nothing at all
# ---------------------------------------------------------------------------
def test_the_two_masks_come_back_as_a_two_frame_hyperstack():
    """**The pair contract**, and the shape is the part the ticket did not ask about.

    `smFRETSpotFinder` concatenates the overlap mask and the background mask and saves the
    result; `smFRETAnalyzer.loadMasks` reads slice 1 and slice 2 back out by index. What it
    gets is a stack of two planes whose **`getNSlices()` is 1** and whose `getNFrames()` is
    2, with `openAsHyperStack` set — because `createHypervol` re-cuts the result at
    `:201-202` and `stackSize` is the *first* image's slice count.

    So an index into the stack finds both masks and a `setSlice`/`getNSlices` reading does
    not. Asserted on all three numbers rather than on the pixel order alone, because the
    pixel order is the half a reimplementation gets right by accident.
    """
    a, b = _image("overlap mask", 10), _image("background mask", 90)
    out = concatenator.Concatenator().concatenate_two(a, b, False)
    assert out.stack_size() == 2
    assert (out.n_channels, out.n_slices, out.n_frames) == (1, 1, 2)
    assert out.open_as_hyperstack is True
    stack = image_stack.stack_of(out)
    assert stack.size() == 2
    assert stack.get_pixels(1)[0, 0] == 10, "slice 1 is the first argument"
    assert stack.get_pixels(2)[0, 0] == 90, "slice 2 is the second"
    assert out.title == "Untitled"


def test_setim5d_false_is_the_only_thing_that_stops_the_recut():
    """`im4D`'s field initialiser is **true** (`:28`), and `setIm5D` is its one other writer.

    Same two masks, same pixels, a different shape — `1/2/1` and not a hyperstack. This is
    what says the hyperstack above is a decision rather than an artefact of the pixel layout,
    and it is the only door to `:200-203`'s `else`.
    """
    a, b = _image("overlap mask", 10), _image("background mask", 90)
    conc = concatenator.Concatenator()
    conc.set_im5d(False)
    out = conc.concatenate([a, b], False)
    assert (out.n_channels, out.n_slices, out.n_frames) == (1, 2, 1)
    assert out.open_as_hyperstack is False
    assert out.stack_size() == 2
    # And the static moved with the instance field, which is what a later dialog opens on.
    assert concatenator._im4d_option is False
    concatenator.Concatenator().set_im5d(True)
    assert concatenator._im4d_option is True


def test_the_plain_path_empties_its_sources_and_the_getters_then_lie():
    """`concat(..., dup=false)` deletes from the front (`:218`), once per plane.

    Third instance of #88's caution — a method that consumes the object you handed it — and
    #90's sharper form: `getStackSize()` answers **1** for an emptied stack, because
    `if (slices<=0) slices = 1` (`ImagePlus.java:1243`). So a three-slice source goes 3 -> 1
    and `getStack().size()` is the only reading that says 0.

    `keep=True` is the control, and it is what says the deletion is bookkeeping rather than
    arithmetic: the concatenated pixels are identical either way.
    """
    a = _image("movie.tif", 20, d=3)
    b = _image("third.tif", 60, d=3)
    eaten = concatenator.Concatenator().concatenate([a, b], False)
    assert image_stack.stack_of(a).size() == 0
    assert image_stack.stack_of(b).size() == 0
    assert a.stack_size() == 1, "the clamp, not the truth"
    assert b.stack_size() == 1
    assert a.changes is False and b.changes is False

    c = _image("movie.tif", 20, d=3)
    d = _image("third.tif", 60, d=3)
    kept = concatenator.Concatenator().concatenate([c, d], True)
    assert image_stack.stack_of(c).size() == 3
    assert image_stack.stack_of(d).size() == 3
    assert cs.digest(image_stack.stack_of(kept).volume()) == \
        cs.digest(image_stack.stack_of(eaten).volume())


def test_the_hyperstack_path_deletes_nothing_and_closes_instead():
    """`concatenateHyperstacks` has no `deleteSlice` at all — `keep` only chooses a copy.

    So with `keep = false` the concatenated stack **shares** the sources' pixel arrays and
    the sources are `close()`d (`:307-311`) with their stacks intact. The contrast with the
    plain path is the whole point: one class, two paths, two ways of getting rid of the same
    image, and a caller cannot tell which it will get without looking at `images[0]`.
    """
    a = _image("twochan", 100, d=6, w=4, h=3)
    a.set_dimensions(2, 3, 1)
    b = _image("twochan two", 200, d=6, w=4, h=3)
    b.set_dimensions(2, 3, 1)
    out = concatenator.Concatenator().concatenate([a, b], False)
    assert image_stack.stack_of(a).size() == 6, "not emptied"
    assert image_stack.stack_of(b).size() == 6
    assert a.changes is False and b.changes is False
    assert out.composite is True
    assert (out.n_channels, out.n_slices, out.n_frames) == (2, 6, 1)


def test_the_same_two_stacks_get_two_different_shapes_from_the_two_paths():
    """`1/3/2` from `createHypervol` and `1/6/1` from `concatenateHyperstacks`.

    The plain path re-cuts by the first image's slice count; the hyperstack path joins along
    z when `slices>1 && frames==1` and reports the **sum** as `slices2`. Same pixels, same
    order, two answers about what the axes are — which is why the reference drives both
    doors over the same specimens.
    """
    def pair():
        return _image("movie.tif", 20, d=3, w=4, h=3), _image("third.tif", 60, d=3, w=4, h=3)

    a, b = pair()
    plain = concatenator.Concatenator().concatenate([a, b], True)
    c, d = pair()
    hyper = concatenator.Concatenator().concatenate_hyperstacks([c, d], "Cat", True)
    assert (plain.n_channels, plain.n_slices, plain.n_frames) == (1, 3, 2)
    assert (hyper.n_channels, hyper.n_slices, hyper.n_frames) == (1, 6, 1)
    assert plain.open_as_hyperstack is True
    assert hyper.open_as_hyperstack is False, "channels>1 is required at :303-304"
    assert cs.digest(image_stack.stack_of(plain).volume()) == \
        cs.digest(image_stack.stack_of(hyper).volume())
    assert plain.title == "Untitled" and hyper.title == "Cat"


def test_is_duplicated_scans_forward_where_rgbstackmerges_scans_back():
    """`i > index` here, `i < index` there — two private predicates, opposite answers.

    `[a, a, a]` answers **true, true, false**, so the *last* occurrence is the one whose
    slices get eaten and every earlier one is duplicated. `RGBStackMerge.isDuplicate` on the
    same array answers false, true, true. Both are asserted here, in one test, because the
    pair is the finding and a test of either alone reads as an arbitrary convention.
    """
    from pyfiji.ij1 import rgb_stack_merge

    a, b = _image("a", 10), _image("b", 20)
    assert [concatenator.is_duplicated(a, i, [a, a, a]) for i in range(3)] == \
        [True, True, False]
    assert [rgb_stack_merge.is_duplicate(i, [a, a, a]) for i in range(3)] == \
        [False, True, True]
    # `index >= length - 1` is an early false, so a one-element array answers false at 0.
    assert concatenator.is_duplicated(a, 0, [a]) is False
    # Identity, not pixels: a fresh build of the same recipe is not a duplicate.
    assert concatenator.is_duplicated(a, 0, [a, _image("a", 10)]) is False
    assert concatenator.is_duplicated(a, 0, [a, b, a]) is True
    assert concatenator.is_duplicated(b, 1, [a, b, a]) is False


def test_the_repeat_that_is_duplicated_is_the_first_and_the_one_consumed_is_the_last():
    """The consequence of the scan direction, at the level a caller can see.

    One image passed twice with `keep=false`: the concatenation has two slices of it and the
    image is left emptied **once**. If the scan ran the other way the first occurrence would
    be deleted from and the second would read a stack that no longer had a slice 1.
    """
    a = _image("overlap mask", 10)
    out = concatenator.Concatenator().concatenate([a, a], False)
    assert out.stack_size() == 2
    stack = image_stack.stack_of(out)
    assert stack.get_pixels(1)[0, 0] == 10 and stack.get_pixels(2)[0, 0] == 10
    assert image_stack.stack_of(a).size() == 0


def test_the_image_titles_property_keeps_a_stale_tail():
    """One array, two indices — the mirror of #90's compaction, the other way round.

    `IJ.log` names `imageTitles[i]` at the **original** index (`:176`) while
    `imageTitles[count]` writes at the **compacted** one (`:184`), so an omitted image leaves
    whatever `concatenate` put in the tail. `[msk1, s16, msk2]` therefore reports
    `background mask` twice, and the second one is the entry nobody overwrote.
    """
    a = _image("overlap mask", 10)
    wrong = _image("sixteen", 1000, w=7, h=6, dtype=np.uint16)
    b = _image("background mask", 90)
    IJ.logs.clear()
    out = concatenator.Concatenator().concatenate([a, wrong, b], False)
    assert out.get_property("Image Titles") == [
        "overlap mask", "background mask", "background mask"]
    assert out.get_property("Number of Stacks") == 2
    assert IJ.logs == ["Omitting sixteen - image type not matched"]
    assert out.stack_size() == 2
    # And the omitted image is left untouched — `continue` happens before the concatenation.
    assert image_stack.stack_of(wrong).size() == 1


def test_an_omitted_image_has_still_cleared_the_hyperstack_flag_on_its_way_out():
    """`:172-174` runs **before** `:175-178`'s `continue`, and the order is the finding.

    `unequalSizes` is computed and applied for every non-null image, so a three-slice stack
    of the wrong *type* clears `im4D` and is then omitted. The result is one slice long and
    is **not** a hyperstack — a shape decided by an image that contributed no pixels.
    """
    a = _image("overlap mask", 10)
    wrong = _image("sixteen", 1000, d=3, w=7, h=6, dtype=np.uint16)
    out = concatenator.Concatenator().concatenate([a, wrong], False)
    assert out.stack_size() == 1
    assert out.open_as_hyperstack is False
    assert (out.n_channels, out.n_slices, out.n_frames) == (1, 1, 1)
    # The control: the same pair with matching types keeps the flag.
    c = _image("overlap mask", 10)
    d = _image("background mask", 90)
    assert concatenator.Concatenator().concatenate([c, d], False).open_as_hyperstack


def test_find_max_dimensions_skips_an_image_of_the_wrong_type():
    """A **bigger** second image of another type does not enlarge the canvas (`:483-484`).

    And a bigger *first* one does, because it is the one that sets `dataType`. Both orders,
    plus the null skip and the empty array's `0x0`, because each is a different line.
    """
    small = _image("overlap mask", 10)
    big16 = _image("sixteen", 1000, w=7, h=6, dtype=np.uint16)
    big8 = _image("bigger", 44, w=7, h=6)

    conc = concatenator.Concatenator()
    conc.find_max_dimensions([small, big16])
    assert (conc.max_width, conc.max_height) == (5, 4), "the 16-bit one is skipped"
    conc.find_max_dimensions([big16, small])
    assert (conc.max_width, conc.max_height) == (7, 6), "now the 8-bit one is"
    conc.find_max_dimensions([small, big8])
    assert (conc.max_width, conc.max_height) == (7, 6)
    conc.find_max_dimensions([None, small])
    assert (conc.max_width, conc.max_height) == (5, 4)
    conc.find_max_dimensions([])
    assert (conc.max_width, conc.max_height) == (0, 0)


def test_a_smaller_slice_is_centred_and_not_pasted_at_the_origin():
    """`concat` pads with `(maxWidth-w)/2` (`:222`) where `ImageStack.addSlice` pads at 0,0.

    Two paddings for one situation, one call apart (`ImageStack.java:110-113`), and the
    corner pixel is what separates them: 0 for the centred insert, the slice's own value for
    the other. Java's integer division truncates, so a difference of 3 offsets by 1.
    """
    small = _image("overlap mask", 10)          # 5x4
    big = _image("bigger", 44, w=7, h=6)
    out = concatenator.Concatenator().concatenate([small, big], False)
    slice1 = image_stack.stack_of(out).get_pixels(1)
    assert slice1.shape == (6, 7)
    assert slice1[0, 0] == 0, "the border a centred insert leaves"
    assert slice1[1, 1] == 10, "and (1, 1) is where the 5x4 plane starts"
    assert slice1[4, 5] == 10 and slice1[5, 6] == 0
    assert image_stack.stack_of(out).get_pixels(2)[0, 0] == 44


def test_a_padded_slice_keeps_the_label_of_what_went_into_it():
    """`:213` reads the label **before** `:220-223` swaps the processor for a bigger one.

    So the label travels with the pixels rather than with the canvas. This is the assertion
    that made `Stack` grow a label store at all (#91) — #90 named the absence at
    `mergeHyperstacks`' loop because nothing in its reference read one back.
    """
    labelled = _image("movie.tif", 20, d=3, w=4, h=3)
    labelled.slice_labels = ["one", "two", "three"]
    big = _image("bigger", 44, w=7, h=6)
    out = concatenator.Concatenator().concatenate([labelled, big], False)
    stack = image_stack.stack_of(out)
    assert stack.labels == ["one", "two", "three", None]
    assert stack.get_pixels(1).shape == (6, 7), "and they were padded on the way"
    assert stack.get_pixels(1)[0, 0] == 0


def test_the_display_range_line_is_a_pixel_edit_on_an_rgb_result():
    """`:199` is `getProcessor().setMinAndMax(min, max)` — the **processor's** method.

    On every other type that sets a display window. On a `ColorProcessor` it builds a
    256-entry table and applies it, and `applyTable` writes `0xff000000 + …` — so **slice
    1's alpha bytes are forced opaque** and every later slice keeps whatever it had. This is
    the row where PyFiji and ij1 first disagreed, and the asymmetry between the slices is
    what says the cause is the *front* processor rather than the concatenation.

    The table itself is the identity at 0..255, which is the only range this path arrives
    with — see `color_processor.set_min_and_max`.
    """
    a = image_plus.ImagePlus.from_array(
        "rgb one", np.full((1, 1, 1, 4, 5), 0x00FFFFFF, dtype=np.uint32))
    b = image_plus.ImagePlus.from_array(
        "rgb two", np.full((1, 1, 1, 4, 5), 0x00102030, dtype=np.uint32))
    out = concatenator.Concatenator().concatenate([a, b], False)
    stack = image_stack.stack_of(out)
    assert stack.get_pixels(1)[0, 0] == 0xFFFFFFFF, "alpha forced on the front slice"
    assert stack.get_pixels(2)[0, 0] == 0x00102030, "and untouched on the next"
    assert out.bit_depth() == 24


def test_the_calibration_is_the_first_images_on_one_path_and_conditional_on_the_other():
    """`:195` takes it unconditionally; `:252-256` drops it unless every source agrees.

    Two rules for one field in one class, and the second is the one a reading skips. The
    plain path also **copies** rather than sharing (`ImagePlus.setCalibration`), which
    matters because the source it came from has just been hidden.
    """
    a = _image("calibrated", 17)
    a.calibration.pixel_width = 0.5
    a.calibration.pixel_height = 0.25
    a.calibration.set_unit("micron")
    b = _image("overlap mask", 10)
    out = concatenator.Concatenator().concatenate([a, b], True)
    assert (out.calibration.pixel_width, out.calibration.pixel_height) == (0.5, 0.25)
    assert out.calibration.unit == "micron"
    assert out.calibration is not a.calibration, "setCalibration copies"

    # The other order: the first image is uncalibrated, and nothing checks the second.
    c = _image("overlap mask", 10)
    d = _image("calibrated", 17)
    d.calibration.pixel_width = 0.5
    plain = concatenator.Concatenator().concatenate([c, d], True)
    assert plain.calibration.pixel_width == 1.0

    # And the hyperstack path, where disagreement drops it altogether.
    e = _image("twochan", 100, d=6, w=4, h=3)
    e.set_dimensions(2, 3, 1)
    e.calibration.pixel_width = 0.5
    f = _image("twochan two", 200, d=6, w=4, h=3)
    f.set_dimensions(2, 3, 1)
    hyper = concatenator.Concatenator().concatenate_hyperstacks([e, f], "Cat", True)
    assert hyper.calibration.pixel_width == 1.0, "keepCalibration went false"


def test_the_display_mode_of_a_concatenated_composite_comes_from_images_zero():
    """`mode = 0` (`:297`) is what a plain multi-channel first image gives, and it means COLOR.

    `CompositeImage`'s constructor clamps an out-of-range mode to COLOR (`:45-46`) where
    `setMode` refuses one silently (`:518-519`) — two spellings of one validation with
    opposite answers. `copyLuts` then declines to change it, because the source is not a
    composite (`CompositeImage.java:604-605`). So the reverse order of the same pair gives a
    different display mode, which is what says the answer comes from `images[0]`.
    """
    def two_channel(title, value, composite):
        imp = _image(title, value, d=4, w=4, h=3)
        imp.set_dimensions(2, 2, 1)
        if composite:
            imp = composite_image.wrap(imp, composite_image.COMPOSITE)
            composite_image.set_channel_lut(
                imp, composite_image.lut_from_color(composite_image.COLORS[4]), 1)
        return imp

    out = concatenator.Concatenator().concatenate(
        [two_channel("composite", 150, True), two_channel("plain", 250, False)], True)
    assert out.display_mode == composite_image.COMPOSITE
    assert composite_image.has_custom_luts(out) is True
    reversed_ = concatenator.Concatenator().concatenate(
        [two_channel("plain", 250, False), two_channel("composite", 150, True)], True)
    assert reversed_.display_mode == composite_image.COLOR
    assert composite_image.has_custom_luts(reversed_) is False


def test_an_unranged_colour_lut_answers_zero_and_not_the_types_default():
    """ij1's `LUT.min`/`max` are plain doubles with no flag beside them (`LUT.java:11`).

    `ImageProcessor.setLut` reads `min!=0.0||max!=0.0` as "a range was set" while
    `getDisplayRangeMin` returns the raw field — so a composite whose channel 1 came from
    `createLutFromColor` reports **0/0** rather than falling back to the pixel type's
    default. `copyLuts` is what carries it onto a concatenation, and PyFiji spelled unset as
    `None` until #91.
    """
    lut = composite_image.lut_from_color(composite_image.COLORS[4])
    assert (lut.min, lut.max) == (0.0, 0.0)
    assert lut.is_set is True, "ij1 has no unset state here"
    imp = _image("composite", 150, d=4, w=4, h=3)
    imp.set_dimensions(2, 2, 1)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    composite_image.set_channel_lut(imp, lut, 1)
    assert imp.display_range() == (0.0, 0.0)


def test_the_static_run_overloads_all_pass_keep_false():
    """Six overloads at `:63-96`, and `keep` is a literal `false` in every one.

    So any caller of that API gets its inputs emptied — which is the one thing worth taking
    from reading all six together, and the reason `smFRETSpotFinder`'s direct
    `concatenate(imp1, imp2, false)` arrives at the same place.
    """
    a, b, c = _image("a", 10), _image("b", 20), _image("c", 30)
    out = concatenator.run(a, b, c)
    assert out.stack_size() == 3
    for src in (a, b, c):
        assert image_stack.stack_of(src).size() == 0
    # The array overload is the same function, and a single sequence is how it is reached.
    d, e = _image("d", 40), _image("e", 50)
    assert concatenator.run([d, e]).stack_size() == 2
    assert image_stack.stack_of(d).size() == 0


def test_a_one_image_array_concatenates_and_only_the_dialog_refuses():
    """The minimum-of-two guard is `showDialog`'s (`:412-415`), not the array door's.

    So `concatenate([imp], false)` produces a one-slice stack, re-cut `1/1/1` and flagged a
    hyperstack — while a click that selects one image is told to *"Please select at least 2
    images"*. Two doors, one class, two answers about the same array.
    """
    a = _image("overlap mask", 10)
    out = concatenator.Concatenator().concatenate([a], False)
    assert out.stack_size() == 1
    assert (out.n_channels, out.n_slices, out.n_frames) == (1, 1, 1)
    assert out.open_as_hyperstack is True
    assert out.get_property("Number of Stacks") == 1


def test_a_null_entry_is_an_error_after_the_titles_loop_has_already_run():
    """`:110-115` rejects a null and returns — but not before filling every earlier slot.

    So the rejection is a partial build abandoned rather than a precondition check, and the
    `IJ.error` is the only trace. Both positions, because the front one leaves nothing filled
    and the back one leaves one.
    """
    a = _image("overlap mask", 10)
    IJ.logs.clear()
    assert concatenator.Concatenator().concatenate([a, None], False) is None
    assert IJ.logs == [
        "<<error>> Concatenator: Null ImagePlus passed to concatenate(...) method"]
    IJ.logs.clear()
    assert concatenator.Concatenator().concatenate([None, a], False) is None
    assert len(IJ.logs) == 1
    assert image_stack.stack_of(a).size() == 1, "and nothing was consumed"


def test_an_empty_array_is_the_one_row_ij1_throws_on():
    """`imp0 = images[0]` at `:119` with nothing guarding it.

    ij1 answers `ArrayIndexOutOfBoundsException`; PyFiji answers `IndexError`. The reference
    records `THREW` and `--compare` matches on the outcome alone, because matching the
    wording would be measuring the JVM — so this is where the one row that reaches it is
    pinned by name.
    """
    with pytest.raises(IndexError):
        concatenator.Concatenator().concatenate([], False)
    threw = [r for r in REF if r["outcome"] == "THREW"]
    assert len(threw) == 1
    assert threw[0]["images"] == "empty"
    assert threw[0]["answer"] == "java.lang.ArrayIndexOutOfBoundsException"


def test_the_properties_map_is_null_until_someone_sets_one():
    """`Stacks Properties` counts a state, and the state is *null versus empty*.

    `createHypervol` puts every source's `getProperties()` into the result's array (`:183`,
    `:197`), and ij1's `properties` field is null until the first `setProperty` — so a source
    nobody gave a property leaves a null slot. `setProperty(key, null)` **allocates before it
    tests** (`ImagePlus.java:1665-1668`), so setting `Info` to null is how an image acquires
    an *empty* map, which is a third state the array can hold.
    """
    plain = _image("overlap mask", 10)
    assert plain.get_properties() is None
    with_info = _image("with info", 66)
    with_info.info = "Concatenator=yes"
    assert with_info.get_properties() == {"Info": "Concatenator=yes"}

    out = concatenator.Concatenator().concatenate([with_info, plain], True)
    stacks = out.get_property("Stacks Properties")
    assert len(stacks) == 2
    assert stacks[0] == {"Info": "Concatenator=yes"} and stacks[1] is None
    assert out.info == "Concatenator=yes", "copied off images[0] at :131"

    # The other order: `setProperty("Info", null)` removes the key and leaves the map.
    other = concatenator.Concatenator().concatenate(
        [_image("overlap mask", 10), _image("with info", 66)], True)
    assert other.info is None
    assert other.get_properties() is not None


def test_a_macro_options_string_is_the_only_headless_door_into_the_dialog(dialog_state):
    """The row is driven end to end, which is what says `show_dialog` is transcribed at all.

    `GenericDialog.show_dialog` reads its fields out of the options string under a macro
    (`:1509-1512`), and `Concatenator` rewrites `maxEntries` from however many consecutive
    `imageN=` keys that string has (`:327-335`) — so the number of Choices the dialog builds
    is decided by the macro rather than by the window list.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    a, b = _image("first", 10), _image("second", 90)
    for imp in (a, b):
        WindowManager.add_image(imp)
    try:
        macro.set_options("image1=first image2=second title=joined")
        conc = concatenator.Concatenator()
        conc.run("")
        assert conc.max_entries == 2, "two consecutive imageN= keys"
        assert conc.newtitle == "joined"
        assert conc.new_imp is not None
        assert conc.new_imp.title == "joined"
        assert conc.new_imp.stack_size() == 2
    finally:
        macro.set_options(None)
        for imp in list(WindowManager.images):
            WindowManager.remove_image(imp)


def test_the_stack_key_rewrite_replaces_every_occurrence_and_not_just_the_keys(
        dialog_state):
    """`options.replaceAll("stack", "image")` (`:326`) is over the **whole** string.

    So a title containing the letters `stack` is rewritten too, and the guard that lets it
    run is only that both `stack1` and `stack2` appear. Asserted on the rewritten options
    rather than on the outcome, because the outcome of a mangled title is a title nobody
    asked for and not an error.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    a, b = _image("first", 10), _image("second", 90)
    for imp in (a, b):
        WindowManager.add_image(imp)
    try:
        macro.set_options("stack1=first stack2=second title=mystack")
        conc = concatenator.Concatenator()
        conc.run("")
        # `rstrip` because `GenericDialog`'s macro branch leaves its own trailing
        # separators behind; the rewrite is what is under test, not the padding.
        assert macro.get_options().rstrip() == \
            "image1=first image2=second title=myimage"
        assert conc.newtitle == "myimage", "the title went through the rewrite"
    finally:
        macro.set_options(None)
        for imp in list(WindowManager.images):
            WindowManager.remove_image(imp)


# ---------------------------------------------------------------------------
# 3. the named absences
# ---------------------------------------------------------------------------
def test_the_row_runs_and_nothing_about_it_refuses_by_name():
    """`Concatenator implements PlugIn`, so ADR 0008's protocol fits and no runner is owed.

    The first of the ten rows built since #86 that raises **nothing** on any click: #87's and
    #89's waited on `PlugInFilterRunner` when this was written and #106 has since built it, so
    both now wait on a dialog instead — `MECHANISM_GAPS` is the live answer and this sentence
    deliberately does not restate it. #88's refuses a multi-channel hyperstack, #90's has four
    arms that name a class.

    This test used to re-assert `len(MECHANISM_GAPS) == 3`, which is not a fact this ticket
    owns and which #95 broke by adding two entries that have nothing to do with `Concatenator`.
    `CONTEXT.md`'s thirty-second caution is exactly that: a count copied into a file whose
    subject is something else goes stale on somebody else's work. The count lives in
    `test_menus.py`'s partition, where it is read off `len()` once.
    """
    factory, argument = executer.COMMANDS["Concatenate..."]
    assert factory is concatenator.Concatenator
    assert argument == ""
    assert "Concatenate..." not in executer.MECHANISM_GAPS
    # One raiser in the whole module, and nothing calls it.
    assert issubclass(concatenator.NotTranscribed, RuntimeError)
    with pytest.raises(concatenator.NotTranscribed, match="itemStateChanged"):
        concatenator.Concatenator().item_state_changed(True)


def test_the_item_listener_wiring_is_omitted_because_it_cannot_change_a_result(
        dialog_state):
    """The case for skipping `:372-380` rather than refusing it, asserted at the read loop.

    Both states `itemStateChanged` maintains are ones the selection loop ignores: with
    All-open ticked the loop uses `i` and never reads a Choice (`:398-399`), and without it
    the loop **breaks at the first `-- None --`** (`:405`) so a Choice after one is never read
    either. So a dialog that never disabled anything selects exactly the same images.

    Driven through macro options with a `-- None --` in the middle, which is the only door
    that can put one there without a screen.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    a, b, c = _image("first", 10), _image("second", 90), _image("third", 30)
    for imp in (a, b, c):
        WindowManager.add_image(imp)
    try:
        # `image3` names the sentinel, so the loop breaks there and `third` is not read —
        # exactly what a disabled Choice would have produced.
        macro.set_options(
            f"image1=first image2=second image3=[{concatenator.NONE}] title=two")
        conc = concatenator.Concatenator()
        conc.run("")
        assert [i.title for i in conc.images] == ["first", "second"]
        assert conc.new_imp.stack_size() == 2
    finally:
        macro.set_options(None)
        for imp in list(WindowManager.images):
            WindowManager.remove_image(imp)


def test_the_no_argument_run_takes_the_other_path_and_nothing_in_ij1_calls_it(
        dialog_state):
    """`run()` calls `createHypervol` directly (`:58`), skipping the dispatch at `:120`.

    So a multi-channel first image comes back as a plain z-stack through this door and as a
    composite through `concatenate` — one class, two methods called `run`, two shapes. It is
    an API for other plugins; nothing in the ij1 tree calls it, which is why the divergence
    has never been anybody's bug.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    def two_channel(title, value):
        imp = _image(title, value, d=4, w=4, h=3)
        imp.set_dimensions(2, 2, 1)
        return imp

    a, b = two_channel("first", 100), two_channel("second", 200)
    for imp in (a, b):
        WindowManager.add_image(imp)
    try:
        macro.set_options("image1=first image2=second title=T keep open")
        plain = concatenator.Concatenator().run_dialog()
        assert plain.composite is False
        assert (plain.n_channels, plain.n_slices, plain.n_frames) == (1, 2, 4)
        macro.set_options("image1=first image2=second title=T keep open")
        conc = concatenator.Concatenator()
        conc.run("")
        assert conc.new_imp.composite is True
        assert (conc.new_imp.n_channels, conc.new_imp.n_slices,
                conc.new_imp.n_frames) == (2, 4, 1)
    finally:
        macro.set_options(None)
        for imp in list(WindowManager.images):
            WindowManager.remove_image(imp)


def test_a_macro_gets_a_plain_z_stack_unless_it_names_open(dialog_state):
    """`Open as 4D_image` keys as **`open`**, and a macro that omits it clears `im4D`.

    `Macro.trimKey` cuts a label at its first space (`Macro.java:159-168`), so the checkbox
    at `:371` answers to `open` — and `getNextBoolean`'s macro branch reads a bare key's
    *presence*, never a default. So the field initialiser's **true** (`:28`) and the static's
    (`:29`) both go unread under a macro, and a macro concatenation is a plain z-stack where a
    click's default is a two-frame hyperstack.

    That is #90's macro divergence in a second class: same row, same images, a different
    pixel *shape* depending on which door drove it. Nothing in the reference could say so —
    it never drove the dialog.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    for imp in (_image("first", 10), _image("second", 90)):
        WindowManager.add_image(imp)
    macro.set_options("image1=first image2=second title=T keep")
    without = concatenator.Concatenator()
    without.run("")
    assert (without.new_imp.n_channels, without.new_imp.n_slices,
            without.new_imp.n_frames) == (1, 2, 1)
    assert without.new_imp.open_as_hyperstack is False
    assert without.im4d is False

    macro.set_options("image1=first image2=second title=T keep open")
    with_open = concatenator.Concatenator()
    with_open.run("")
    assert (with_open.new_imp.n_channels, with_open.new_imp.n_slices,
            with_open.new_imp.n_frames) == (1, 1, 2)
    assert with_open.new_imp.open_as_hyperstack is True


def test_hide_and_close_are_a_pair_and_the_two_paths_use_one_each():
    """`createHypervol` hides (`:187`); `concatenateHyperstacks` closes (`:310`).

    The visible difference is the overlay: `hide` reads it, closes the window and puts it
    back (`ImagePlus.java:463-467`), so an overlay survives a hide and not a close. For an
    image nobody showed both arms are near-empty, which is the case every reference row
    reaches — asserted here so the pair is recorded rather than assumed.
    """
    from pyfiji.ij1.window_manager import WindowManager

    hidden = _image("a", 10)
    hidden.overlay = ["marker"]
    hidden.hide()
    assert hidden.overlay == ["marker"], "no window, so :457-461 returns at once"

    closed = _image("b", 20)
    WindowManager.add_image(closed)
    WindowManager.set_current_image(closed)
    closed.close()
    assert list(WindowManager.images) == []
    assert WindowManager.current_image is None


def test_the_recorder_block_is_unreachable_rather_than_skipped():
    """`Recorder.scriptMode()` is false with no Recorder frame — measured, not assumed.

    So `:124-129` is dead on this path, and the transcription keeps the branch with the flag
    as a named constant so that a future recorder lands on a raiser rather than on silence.
    `concatenator-env.tsv` is the measurement.
    """
    assert concatenator._RECORDER_SCRIPT_MODE is False
    assert _env()["recorder.scriptMode"] == "false"
    assert concatenator._INTERPRETER_BATCH_MODE is False


def test_the_field_initialisers_the_static_door_can_never_change():
    """The `fields` group, read back through PyFiji rather than through the reference.

    `max`'s `Float.MAX_VALUE` widened into a `double` is the one worth having: it prints
    `3.4028234663852886e+38` and not `1.7976931348623157e+308`, so a transcription that
    reached for the wrong constant would be caught here and nowhere else — nothing reads the
    field before `:167` overwrites it.
    """
    conc = concatenator.Concatenator()
    assert conc.plugin_name == "Concatenator"
    assert conc.max_entries == 18
    assert conc.newtitle == "Untitled"
    assert conc.im4d is True
    assert (conc.min, conc.max) == (0.0, concatenator.FLOAT_MAX)
    assert conc.max == np.float32(np.finfo(np.float32).max).item()
    assert concatenator.NONE == "-- None --"
    assert concatenator.NONE != "*None*", "RGBStackMerge's sentinel, one menu away"
    for row in (r for r in REF if r["group"] == "fields"):
        assert cs.pyfiji_row(row)["answer"] == row["answer"], row["specimen"]


# ---------------------------------------------------------------------------
# 4. what the mutation pass asked for
# ---------------------------------------------------------------------------
def test_the_two_paths_use_hide_and_close_and_the_window_list_is_what_shows_it():
    """`hide()` on a windowless image **returns**; `close()` removes it from the manager.

    For an image nobody showed those look like the same no-op, which is what every reference
    row sees — so the mutation pass swapped them and survived twice. The difference is
    visible the moment the sources are *listed*: `hide` leaves them there (`win==null` is an
    immediate return, `ImagePlus.java:457-461`) and `close` takes them out (`:478-479`, and
    `removeBatchModeImage`'s reach). So the plain path leaves its consumed sources in the
    window list and the hyperstack path does not — one class, two paths, and the list is the
    witness.
    """
    from pyfiji.ij1.window_manager import WindowManager

    try:
        a, b = _image("overlap mask", 10), _image("background mask", 90)
        for imp in (a, b):
            WindowManager.add_image(imp)
        concatenator.Concatenator().concatenate([a, b], False)
        assert list(WindowManager.images) == [a, b], "createHypervol hides, so they stay"

        c = _image("twochan", 100, d=6, w=4, h=3)
        c.set_dimensions(2, 3, 1)
        d = _image("twochan two", 200, d=6, w=4, h=3)
        d.set_dimensions(2, 3, 1)
        for imp in (c, d):
            WindowManager.add_image(imp)
        concatenator.Concatenator().concatenate([c, d], False)
        assert c not in WindowManager.images, "concatenateHyperstacks closes"
        assert d not in WindowManager.images
    finally:
        for imp in list(WindowManager.images):
            WindowManager.remove_image(imp)


def test_a_plugin_argument_with_no_macro_options_reaches_ij1s_own_null_dereference():
    """`macro` is seeded from the **argument** (`:45`), and `:324` then dereferences.

        macro = !arg.equals("");                     // :45
        ...
        if (macro) {
            String options = Macro.getOptions();     // :324
            if (options.contains("stack1") ...       // :325 — NPE when options is null

    So a plugin that calls `run("Something")` outside a macro gets a `NullPointerException`
    from ij1 — and PyFiji a `TypeError` from the same line, which is the same refusal in the
    language's own spelling. Asserted because the OR at `:319` is what makes it reachable at
    all: an assignment there would have let the argument's `true` be overwritten by the
    absent options and the whole branch skipped.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    try:
        for imp in (_image("first", 10), _image("second", 90)):
            WindowManager.add_image(imp)
        macro.set_options(None)
        with pytest.raises(TypeError):
            concatenator.Concatenator().run("called from another plugin")
    finally:
        for imp in list(WindowManager.images):
            WindowManager.remove_image(imp)


def test_the_sentinel_stops_the_selection_loop_rather_than_skipping_one_entry(dialog_state):
    """`break`, not `continue` (`:405`) — so a `-- None --` ends the selection.

    Four keys and three windows, with the sentinel third: `break` selects two images and
    `continue` would go on to select the fourth key's as well. That is what makes the
    item-listener wiring cosmetic (see `show_dialog`), so the two facts are one test apart.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    for imp in (_image("first", 10), _image("second", 90), _image("third", 30)):
        WindowManager.add_image(imp)
    macro.set_options(f"image1=first image2=second image3=[{concatenator.NONE}] "
                      f"image4=third title=two")
    conc = concatenator.Concatenator()
    conc.run("")
    assert conc.max_entries == 4, "four consecutive imageN= keys"
    assert [i.title for i in conc.images] == ["first", "second"]
    assert conc.new_imp.stack_size() == 2


def test_the_dialog_refuses_one_selection_where_the_array_door_accepts_one(dialog_state):
    """`if (count<2)` (`:412-415`), and it is the guard `concatenate([imp], false)` has not.

    A macro naming one image rewrites `maxEntries` to 1, so the loop reads one Choice and
    stops — and the count check then refuses with the plugin's own message. The array door
    concatenates the same one image happily, which
    `test_a_one_image_array_concatenates_and_only_the_dialog_refuses` is the other half of.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    for imp in (_image("first", 10), _image("second", 90)):
        WindowManager.add_image(imp)
    macro.set_options("image1=first title=one")
    IJ.logs.clear()
    conc = concatenator.Concatenator()
    conc.run("")
    assert conc.new_imp is None, "run returns without concatenating"
    assert IJ.logs == ["<<error>> Concatenator: Please select at least 2 images"]


def test_both_label_doors_are_quiet_out_of_range_and_one_of_them_should_not_be():
    """`ImageStack.java:263-264` is `return null`; `:297-299` throws and PyFiji does not.

    Nothing in `Concatenator` reads or writes out of range, so only a test can say which way
    each goes — and this one said it backwards until
    [#388](https://github.com/aseeber/PyFiji/issues/388). It read *"`:254` guards where
    `:264` throws"* and pinned a `raise IndexError` on the **getter**, which the pinned 1.54p
    tree does not have anywhere: `getSliceLabel` returns `null` (`:262-267`, and its javadoc
    at `:257-261` says so) and `setSliceLabel` is the one that throws `outOfRange`
    (`:296-300`), alongside `addSlice(String, ImageProcessor, int)` at `:148-149` and
    `deleteSlice` at `:164-165`. One class, four bounds checks, three of them a throw — and
    the confident wrong reading put the throw on the one that is not.

    The getter is corrected. **The setter's divergence is left standing and is asserted here
    as a divergence**, because `tests/test_simple_commands.py` and `tests/test_new_image.py`
    both write past the end of a one-slice image and require the silence, and
    `ij.plugin.SimpleCommands`' `Remove Slice Labels` is the row whose evidence would have to
    move with it. Every caller in the tree writes in range, which is why nothing has ever
    observed it.
    """
    stack = image_stack.stack_of(_image("a", 10, d=2))
    stack.set_slice_label("kept", 1)
    # ij1 raises `IllegalArgumentException` on both of these (`:297-299`). The divergence
    # is declared in `image_stack.Stack.set_slice_label` and is asserted rather than hidden.
    stack.set_slice_label("dropped", 9)
    stack.set_slice_label("dropped", 0)
    assert stack.labels == ["kept", None]
    assert stack.get_slice_label(1) == "kept"
    assert stack.get_slice_label(3) is None             # :263-264
    assert stack.get_slice_label(0) is None


def test_set_mode_refuses_an_out_of_range_mode_where_the_constructor_clamps_it():
    """`:518-519` returns; `:45-46` assigns COLOR. One validation, two answers.

    `concatenateHyperstacks` reaches the constructor's arm with `mode = 0` (`:297`), which is
    why the clamp is the one that matters there — and `copy_luts` reaches `set_mode` with a
    real mode always, so the refusal is unreachable from the row and only a test can pin it.
    """
    imp = _image("composite", 150, d=4, w=4, h=3)
    imp.set_dimensions(2, 2, 1)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    assert imp.display_mode == composite_image.COMPOSITE
    composite_image.set_mode(imp, 0)
    assert imp.display_mode == composite_image.COMPOSITE, "refused, not clamped"
    composite_image.set_mode(imp, 99)
    assert imp.display_mode == composite_image.COMPOSITE
    # And the constructor's arm, which is what the row reaches.
    other = _image("plain", 250, d=4, w=4, h=3)
    other.set_dimensions(2, 2, 1)
    assert composite_image.wrap(other, 0).display_mode == composite_image.COLOR


def test_the_hyperstack_path_leaves_the_result_with_an_empty_properties_map():
    """`setProperty("Info", null)` allocates **before** it tests (`ImagePlus.java:1665-1668`).

    `concatenateHyperstacks` writes no properties, so `concatenate`'s `:130-131` is the first
    `setProperty` the result ever sees — and with a first image that has no `Info` that call
    is `(key, null)`, which leaves an **empty** map rather than a null one. Null against
    empty is a state `getProperties()` can return and the reference's `stacksprops` column
    records, so getting the allocation order wrong is visible one call later.
    """
    a = _image("twochan", 100, d=6, w=4, h=3)
    a.set_dimensions(2, 3, 1)
    b = _image("twochan two", 200, d=6, w=4, h=3)
    b.set_dimensions(2, 3, 1)
    out = concatenator.Concatenator().concatenate([a, b], True)
    assert out.get_property("Number of Stacks") is None, "the hyperstack path writes none"
    assert out.get_properties() == {}, "empty, not null"
    assert out.info is None


def test_the_property_slots_are_compacted_so_the_hole_is_at_the_end():
    """`propertyArr[count]` (`:183`), the same compaction the titles take.

    Two `Info` carriers with an omitted image between them: the filled slots are 0 and 1 and
    the null is at 2. Writing at the original index would have put the null in the middle,
    which is the same length and the same count — so the reference records the **pattern**
    and this test reads it back through PyFiji.
    """
    a = _image("with info", 66)
    a.info = "Concatenator=yes"
    wrong = _image("sixteen", 1000, w=7, h=6, dtype=np.uint16)
    b = _image("more info", 88)
    b.info = "Second=yes"
    out = concatenator.Concatenator().concatenate([a, wrong, b], True)
    slots = out.get_property("Stacks Properties")
    assert [s is not None for s in slots] == [True, True, False]
    assert slots[0] == {"Info": "Concatenator=yes"}
    assert slots[1] == {"Info": "Second=yes"}


def test_the_omit_log_reads_the_titles_array_and_can_never_see_the_compaction():
    """`imageTitles[i]` at `:176` against `imageTitles[count]` at `:184` — and `count <= i`.

    The mutation pass swapped the log's `imageTitles[i]` for the image's own title and
    survived, which is the pass confirming a proof rather than finding a gap: `count`
    increments at most once per `i`, so at iteration `i` the write has only ever reached
    index `i-1`. The log therefore always still reads `ims[i].getTitle()`, and the two
    indices differ **only** in the `Image Titles` property.

    Asserted as the invariant rather than as an output, because there is no input that can
    distinguish the two spellings — which is `CONTEXT.md`'s thirty-ninth caution.
    """
    a = _image("with info", 66)
    w1 = _image("sixteen", 1000, w=7, h=6, dtype=np.uint16)
    b = _image("more info", 88)
    w2 = _image("float", 1.0, dtype=np.float32)
    IJ.logs.clear()
    out = concatenator.Concatenator().concatenate([a, w1, b, w2], True)
    assert IJ.logs == ["Omitting sixteen - image type not matched",
                       "Omitting float - image type not matched"]
    assert out.get_property("Image Titles") == [
        "with info", "more info", "more info", "float"]


def test_copy_luts_leaves_the_front_processors_palette_alone():
    """`copyLuts` (`:602-621`) touches `lut[]`, `mode` and `customLuts` — and not `ip`.

    So a concatenated composite's front processor still carries the **grey ramp** its stack
    gave it, whatever palettes came across from `images[0]`. Measured on the reference's
    composite rows before the `palette` column had to exclude them (ij1 answers the grey ramp
    there because nothing has drawn; PyFiji's `color_model` getter derives the COLOR case from
    `luts[c]` eagerly, which is #52's split) — so the fact lives here instead, where the
    COMPOSITE arm returns the stored value and the two agree.

    #91's first draft assigned `color_model` here on a guess, and the column is what caught
    it; the mutation pass then put the line back and survived, which is why this test exists.
    """
    from pyfiji.ij1 import lut as lut_mod

    def two_channel(title, value, cyan):
        imp = _image(title, value, d=4, w=4, h=3)
        imp.set_dimensions(2, 2, 1)
        imp = composite_image.wrap(imp, composite_image.COMPOSITE)
        if cyan:
            composite_image.set_channel_lut(
                imp, composite_image.lut_from_color(composite_image.COLORS[4]), 1)
        return imp

    grey = cs.digest(lut_mod.grayscale().get_bytes())
    cyan = cs.digest(
        composite_image.lut_from_color(composite_image.COLORS[4]).get_bytes())
    out = concatenator.Concatenator().concatenate(
        [two_channel("composite", 150, True), two_channel("plain", 250, False)], True)
    assert out.display_mode == composite_image.COMPOSITE, "so the getter returns the store"
    assert cs.digest(out.color_model.get_bytes()) == grey, \
        "the stack's ramp, not channel 1's cyan"
    assert cs.digest(out.luts[0].get_bytes()) == cyan, "which did come across"
    assert grey != cyan, "and the two are distinguishable, which is the whole assertion"
