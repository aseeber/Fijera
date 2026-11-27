"""`ij.plugin.filter.Transformer`, its two `ImageProcessor` doors and its `StackProcessor` pair,
graded against `docs/wayfinder/transformer-reference.tsv`
([#446](https://github.com/aseeber/PyFiji/issues/446)).

Three kinds of test, and the order is the argument:

  * **The reference reads back.** Its shape, its env table, and the uniqueness of its case
    key — #444's lesson, that a key answering two cases is a hole with no symptom.
  * **Every finding is read *off* the table** rather than written down beside it. A test that
    asserted `zUnit == "cm"` from memory would still pass if the table said `mm`; these ask
    the table and then assert what the answer has to be, so the two cannot drift.
  * **The port's own claims**, where ij1 has nothing to compare against: the refusal, the
    registry, and the algebra of four rotations.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
if str(REPO / "tools") not in sys.path:
    sys.path.insert(0, str(REPO / "tools"))

import transformer_survey as survey                                  # noqa: E402

from pyfiji.ij1 import (executer, image_processor, image_stack, macro,  # noqa: E402
                        plugin_filter, shortfall, stack_processor, transformer)
from pyfiji.ij1.image_plus import (COLOR_RGB, GRAY8, GRAY16, GRAY32,  # noqa: E402
                                   ImagePlus)

#: Read once. Every count below is derived from this list rather than typed twice.
ROWS = survey.read_reference()
ENV = survey.read_env()

GROUPS = ("rotate", "roi", "nan", "range", "setup", "origin", "units", "stack")


def cells(**where):
    """Every reference row whose columns match — the one accessor the findings share."""
    out = []
    for row in ROWS:
        if all(row[k] == v for k, v in where.items()):
            out.append(row)
    return out


def value(field, **where):
    """Exactly one cell's value, or a failure naming what was asked for."""
    found = cells(field=field, **where)
    assert len(found) == 1, f"{field} {where} matched {len(found)} cells, not 1"
    return found[0]["value"]


# --------------------------------------------------------------------- the reference
def test_the_reference_is_what_the_oracle_said_it_was():
    """The three env counters, and `rows` agreeing with the table's own length.

    `rows.threw` is the one `--measure` refuses on: the oracle catches a failed case into an
    `outcome` cell and keeps going, so a table can be short without the process failing.
    """
    assert int(ENV["rows"]) == len(ROWS) == 738
    assert ENV["rows.threw"] == "0"
    assert ENV["rows.raised"] == "0"
    assert int(ENV["rows.ok"]) == 122


def test_the_run_measured_ij1_and_not_this_machine():
    """#89's two negative env facts, which are the whole warrant for the table.

    `prefs.loaded` false says no `IJ_Prefs.txt` reached the JVM, so nothing here is this
    install's preference; `ij.instance` false says no Fiji was running.
    """
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.foreign"] == "-"
    assert ENV["ij.instance"] == "false"
    assert ENV["jar"] == "ij-1.54p.jar"


def test_every_case_key_is_unique_so_one_drive_grades_one_case():
    """#444's ratchet, in this survey's spelling.

    `case_answers` memoises on `case_key`, so two cases sharing a key would be answered by
    **one** drive — and they would agree, because they are the same drive. The symptom is
    nothing at all, which is why this is asserted rather than watched for.
    """
    per_key: dict[tuple, list[str]] = {}
    for row in ROWS:
        per_key.setdefault(survey.case_key(row), []).append(row["field"])
    assert len(per_key) == 122
    for key, fields in per_key.items():
        assert len(fields) == len(set(fields)), f"{key} answers {fields} twice"


def test_the_eight_groups_partition_the_table():
    counted = {}
    for row in ROWS:
        counted[row["group"]] = counted.get(row["group"], 0) + 1
    assert set(counted) == set(GROUPS)
    assert counted == {"rotate": 192, "roi": 120, "nan": 12, "range": 72,
                       "setup": 60, "origin": 128, "units": 70, "stack": 84}
    assert sum(counted.values()) == len(ROWS)


def test_pyfiji_agrees_with_every_cell():
    """`--compare`, as a test. The oracle's 738 answers against this port's 738.

    This is the ticket's own oracle and the slowest test in the file; everything below it
    asks *which* cell said what, and this asks whether any of them disagree.
    """
    survey._CASES.clear()
    try:
        assert survey.compare() == 0
    finally:
        survey._CASES.clear()


# --------------------------------------------------------------------- the findings
def test_flip_vertical_is_the_only_door_that_keeps_a_nan_payload():
    """The `nan` group, read off the table.

    `rotateRight`, `rotateLeft` and `flipHorizontal` are written in terms of
    `getPixel`/`putPixel`, which for a `FloatProcessor` is
    `Float.floatToIntBits`/`intBitsToFloat` (`:302-307`, `:383-386`) — and that pair collapses
    every NaN to `0x7fc00000`. `flipVertical` is four overrides on the pixel arrays
    themselves and moves the bits untouched.

    The two infinities and the negative zero are in the same cell and survive **all four**,
    which is what makes this a finding about NaN rather than about the detour in general.
    """
    payload = "7fc0dead"
    keeps, canonicalises = [], []
    for row in cells(group="nan", field="bits_out"):
        assert payload in value("bits_in", group="nan", door=row["door"])
        (keeps if payload in row["value"] else canonicalises).append(row["door"])
        # The infinities and the signed zero ride through every door.
        for pattern in ("7f800000", "ff800000", "80000000"):
            assert pattern in row["value"], f"{row['door']} lost {pattern}"
        assert "7fc00000" in row["value"] or payload in row["value"]
    assert keeps == ["flipVertical"]
    assert sorted(canonicalises) == ["flipHorizontal", "rotateLeft", "rotateRight"]


def test_the_rotations_ignore_the_selection_and_the_flips_do_not():
    """The `roi` group — `ImageProcessor.java:1673-1674` against `:1662`.

    `rotateRight` sizes its output from `width`/`height` and `flipHorizontal` loops over
    `roiWidth/2`, so one row of `Image ▸ Transform` is bounded by a selection and the row
    beside it is not. Two observables say so and they are independent: the **output's
    dimensions** (transposed for the rotations, unchanged for the flips) and the rectangle
    the output then reports.
    """
    for specimen in survey.SPECIMEN_ORDER:
        bits, h, w, _fills = survey.SPECIMENS[specimen]
        for door in ("rotateRight", "rotateLeft"):
            where = dict(group="roi", specimen=specimen, door=door)
            assert (value("out_w", **where), value("out_h", **where)) == (str(h), str(w))
            # A fresh processor reports the whole of itself: the rectangle was never copied.
            assert value("roiAfter", **where) == survey._java_rectangle((0, 0, h, w))
        for door in ("flipHorizontal", "flipVertical"):
            where = dict(group="roi", specimen=specimen, door=door)
            assert (value("out_w", **where), value("out_h", **where)) == (str(w), str(h))
            assert value("roiAfter", **where) == survey._java_rectangle(
                survey.ROI_RECTS[specimen])


def test_a_stack_flip_reflects_the_origin_once_per_slice_so_the_parity_is_the_answer():
    """The `origin` group, and the ticket's headline.

    `Transformer.run:33-34` is inside the per-slice `run(ip)`, and `x -> w-1-x` is its own
    inverse, so a flip of an **odd**-slice stack ends with the calibration origin reflected
    and an **even** one ends with it where it started — while every slice's pixels flip
    either way. Nothing in the class notices; `firstSlice` exists and `run` does not read it.

    The specimen is 24 wide and 18 tall with the origin at `(5, 3)`, so a reflected `xOrigin`
    is `23-5 = 18` and a reflected `yOrigin` is `17-3 = 14`.
    """
    reflected_x, reflected_y, start_x, start_y = "18.0", "14.0", "5.0", "3.0"
    for n in (1, 2, 3, 4):
        odd = n % 2 == 1
        where = dict(group="origin", arg="fliph", slices=str(n))
        assert value("calls", **where) == str(n)
        assert value("xOrigin", **where) == (reflected_x if odd else start_x)
        assert value("yOrigin", **where) == start_y
        where = dict(group="origin", arg="flipv", slices=str(n))
        assert value("yOrigin", **where) == (reflected_y if odd else start_y)
        assert value("xOrigin", **where) == start_x


def test_a_rotation_is_called_once_whatever_the_stack_holds():
    """The other half of the `origin` group, and it is `NO_CHANGES` that decides it.

    `setup:24` returns no `DOES_STACKS`, so the runner calls `run` exactly once and the
    origin transform at `:50-64` is applied exactly once — where the flips' is applied once
    per slice. Both rows are in `Image ▸ Transform` and they disagree about what a stack is.
    """
    for arg, x_after, y_after in (("right", "14.0", "5.0"), ("left", "3.0", "18.0")):
        for n in (1, 2, 3, 4):
            where = dict(group="origin", arg=arg, slices=str(n))
            assert value("calls", **where) == "1"
            assert value("xOrigin", **where) == x_after
            assert value("yOrigin", **where) == y_after
            # And the whole stack turned, not only the slice `run` was handed.
            assert value("stackSize", **where) == str(n)
            assert (value("w", **where), value("h", **where)) == ("18", "24")


def test_a_quarter_turn_renames_the_axis_it_turns_about():
    """The `units` group. Two lines of `Calibration` decide it and `Transformer` cannot see it.

    `run:72` is `cal.setXUnit(cal.getYUnit())`, and `setXUnit:107-110` is `setUnit(unit)` —
    it writes the one `unit` field, which `getZUnit:159-161` falls back to when `zunit` is
    null. So an image calibrated `mm` in x, `cm` in y and nothing in z reports a **z** unit of
    `cm` after a rotation that touched neither.

    The image with a z unit of its own is the control: the fallback is not taken and `µm`
    survives. (`µ` and not `u` because `sanitizeUnit:126-134` rewrites it on the way in.)
    """
    for arg in ("right", "left"):
        swapped = dict(group="units", arg=arg, state="mm/cm/-")
        assert (value("xUnit", **swapped), value("yUnit", **swapped)) == ("cm", "mm")
        assert value("zUnit", **swapped) == "cm"                 # and it was `mm`
        anchored = dict(group="units", arg=arg, state="mm/cm/um")
        assert (value("xUnit", **anchored), value("yUnit", **anchored)) == ("cm", "mm")
        assert value("zUnit", **anchored) == "µm"


def test_the_pixel_sizes_swap_unconditionally_and_the_units_only_sometimes():
    """`run:67-69` against `:70-74` — four statements, one of them guarded.

    Three of the five calibrations here have one unit between x and y, so `:70`'s test is
    false and the units do not move; `pixelWidth`/`pixelHeight` swap in all five. A reader
    who expected the four statements to travel together would be wrong about most of them.
    """
    unmoved = 0
    for state in ("pixel/-/-", "mm/mm/-", "mm/cm/-", "mm/cm/um", "mm/empty/-"):
        where = dict(group="units", arg="right", state=state)
        assert value("pixelWidth", **where) == "4.0"             # was 0.25
        assert value("pixelHeight", **where) == "0.25"           # was 4.0
        if value("xUnit", **where) == value("yUnit", **where):
            unmoved += 1
    assert unmoved == 3


def test_a_rotation_discards_an_rgb_display_range_and_keeps_every_other_types():
    """The `range` group — `createProcessor`'s three rules, at their sharpest.

    `ColorProcessor.createProcessor:98-102` is a bare `new ColorProcessor(w,h)`: no colour
    model and no `setMinAndMax`. `ShortProcessor:185` and `FloatProcessor:238` call it
    unconditionally and `ByteProcessor:139-140` under `baseCM!=null`. So the one type whose
    90-degree rotation **loses** the display range it had is RGB, and the cell that says so
    is the pair `srcMin=3.0` beside `min=0.0`.
    """
    for specimen in survey.SPECIMEN_ORDER:
        where = dict(group="range", specimen=specimen, state="set")
        assert (value("srcMin", **where), value("srcMax", **where)) == ("3.0", "7.0")
        if specimen == "rgb":
            assert (value("min", **where), value("max", **where)) == ("0.0", "255.0")
            assert value("lut", **where) == "direct"
        else:
            assert (value("min", **where), value("max", **where)) == ("3.0", "7.0")


def test_a_32_bit_rotation_freezes_a_range_it_had_to_scan_for():
    """`FloatProcessor.createProcessor:238`'s `getMin()` is a **scan** when the range is unset.

    The f32 specimen carries both infinities, and `findMinAndMax` skips NaN and not those —
    so the output's range is `-Infinity..Infinity` and the source's, read back afterwards, is
    the same pair, because the rotation is what materialised it. #411's finding about
    `snapshot()` from a second direction: a getter that caches is a statement.
    """
    where = dict(group="range", specimen="f32", state="unset")
    assert (value("min", **where), value("max", **where)) == ("-Infinity", "Infinity")
    assert (value("srcMin", **where), value("srcMax", **where)) == ("-Infinity", "Infinity")


def test_an_inverted_lut_rides_across_a_rotation_and_rgb_has_no_table_to_ride():
    """`createProcessor` passes `getColorModel()` to three of the four constructors.

    `inv8` is the specimen that can tell: its output reports `isInvertedLut()` true through
    every door, and its LUT digest differs from `b8`'s — the same pixels under a different
    table. RGB's is a `DirectColorModel` with no table at all.
    """
    for door in ("rotateRight", "rotateLeft", "flipHorizontal", "flipVertical"):
        assert value("invertedLut", group="rotate", specimen="inv8", door=door) == "true"
        assert value("invertedLut", group="rotate", specimen="b8", door=door) == "false"
        assert (value("lut", group="rotate", specimen="inv8", door=door)
                != value("lut", group="rotate", specimen="b8", door=door))
        assert value("lut", group="rotate", specimen="rgb", door=door) == "direct"


def test_the_stack_rotation_empties_the_stack_it_was_given():
    """`StackProcessor.java:163`'s `stack.deleteSlice(1)`, and ij1 says so at `:103-105`.

    *"To reduce memory requirements, the orginal stack is deleted as the new stack is
    created."* — so a caller that wanted to keep its input had to hand over a duplicate, and
    `Transformer.run:66` does not, because `setStack` replaces it two statements later. The
    labels come out in order precisely **because** the loop always reads slice 1.
    """
    for specimen in survey.SPECIMEN_ORDER:
        _bits, h, w, _fills = survey.SPECIMENS[specimen]
        for door in ("rotateRight", "rotateLeft"):
            where = dict(group="stack", specimen=specimen, door=door)
            assert value("srcSizeAfter", **where) == "0"
            assert value("outSize", **where) == "3"
            assert value("labels", **where) == "alpha,beta,gamma"
            assert (value("out_w", **where), value("out_h", **where)) == (str(h), str(w))


def test_the_else_at_setup_23_catches_every_argument_that_is_not_a_flip():
    """The `setup` group's sixth argument.

    `:21`'s test names `fliph` and `flipv`; everything else takes `:24`'s flag word,
    including a string no props row spells. That argument then falls off the end of `run`,
    which has three `if`s and no `else` either — so an unknown argument is a silent no-op
    with `NO_CHANGES` set. `notanarg` is in the table so the claim is a cell.
    """
    rotate_flags = str(transformer.ROTATE_FLAGS)
    for state in ("null", "single", "stack/opts-stack", "stack/opts-plain"):
        for arg in ("right", "left", "notanarg"):
            assert value("flags", group="setup", arg=arg, state=state) == rotate_flags


def test_setup_dialog_decides_the_flips_flag_word_and_only_on_a_stack():
    """`IJ.setupDialog:1250-1295`, three arms and no window.

    A null image and a single slice return the flags untouched (`:1251-1254`, `:1256`); a
    macro options string adds `DOES_STACKS` iff it contains `"stack "` (`:1262-1267`). The
    fourth arm is the `YesNoCancelDialog` and nothing here reaches it, which is what keeps
    this oracle out of the `desktop` lock.
    """
    plain = str(transformer.FLIP_FLAGS)
    stacks = str(transformer.FLIP_FLAGS + plugin_filter.DOES_STACKS)
    for arg in ("fliph", "flipv"):
        assert value("flags", group="setup", arg=arg, state="null") == plain
        assert value("flags", group="setup", arg=arg, state="single") == plain
        assert value("flags", group="setup", arg=arg, state="stack/opts-plain") == plain
        assert value("flags", group="setup", arg=arg, state="stack/opts-stack") == stacks


# --------------------------------------------------------------------- the port's own
@pytest.mark.parametrize("image_type,pixels", [
    (GRAY8, np.arange(6, dtype=np.uint8).reshape(2, 3)),
    (GRAY16, np.arange(6, dtype=np.uint16).reshape(2, 3) * 4000),
    (GRAY32, np.arange(6, dtype=np.float32).reshape(2, 3) / 3.0),
    (COLOR_RGB, np.arange(6, dtype=np.uint32).reshape(2, 3) * 0x010203),
])
def test_four_quarter_turns_are_the_identity_and_two_are_each_others_inverse(
        image_type, pixels):
    """The algebra, which ij1 has no cell for and which a transposition bug breaks first.

    `rotateRight` twice is a half turn and four times is the picture back — and
    `rotateLeft(rotateRight(x))` is `x`. Asserted over the pixel arrays rather than the
    digests because a wrong *axis* and a wrong *direction* fail this differently.
    """
    start = image_processor.Plane(pixels, image_type)
    once = image_processor.rotate_right(start)
    assert (once.width, once.height) == (start.height, start.width)
    back = image_processor.rotate_left(once)
    assert np.array_equal(back.pixels, start.pixels)
    turned = start
    for _ in range(4):
        turned = image_processor.rotate_right(turned)
    assert np.array_equal(turned.pixels, start.pixels)
    assert (turned.width, turned.height) == (start.width, start.height)


def test_rotate_right_and_rotate_left_disagree_on_every_corner_of_a_plain_ramp():
    """A rotation and its mirror agree on the centre of an odd square and nowhere else.

    The discriminator a digest cannot give you: a transcription that reversed the wrong axis
    would still transpose, still change the dimensions, and still be its own inverse — it
    would only be the *other* rotation. So the two are asserted against each other.
    """
    ramp = np.arange(9, dtype=np.uint8).reshape(3, 3)
    plane = image_processor.Plane(ramp, GRAY8)
    right = image_processor.rotate_right(plane).pixels
    left = image_processor.rotate_left(plane).pixels
    assert np.array_equal(right, np.array([[6, 3, 0], [7, 4, 1], [8, 5, 2]], np.uint8))
    assert np.array_equal(left, np.array([[2, 5, 8], [1, 4, 7], [0, 3, 6]], np.uint8))
    assert int(right[1, 1]) == int(left[1, 1]) == 4
    differing = int((right != left).sum())
    assert differing == 8, "only the centre of a 3x3 is shared"


def test_rotating_does_not_write_through_to_the_plane_it_was_given():
    """`createProcessor` makes a new array; `flipHorizontal` does not.

    The pair is the whole difference in how the two kinds of row reach the image: a flip's
    pixels are already in the `ImagePlus` when `run` returns, and a rotation's are in a stack
    the plugin then installs. A rotation that aliased its input would corrupt the source
    half way through `StackProcessor.rotate_90_degrees`'s loop.
    """
    pixels = np.arange(6, dtype=np.uint8).reshape(2, 3)
    plane = image_processor.Plane(pixels.copy(), GRAY8)
    out = image_processor.rotate_right(plane)
    out.pixels[0, 0] = 99
    assert np.array_equal(plane.pixels, pixels)
    flipped = image_processor.flip_horizontal(
        image_processor.Plane(pixels.copy(), GRAY8), None)
    assert flipped.pixels is not pixels
    assert not np.array_equal(flipped.pixels, pixels)


def test_the_overlay_arm_refuses_by_name_and_nothing_without_an_overlay_reaches_it():
    """`rotateOverlay:79-90` — Batch 24 (`B24-3`) retired the `NotTranscribed` refusal.

    `setup:19-20` leaves the field null when `imp.getOverlay()` is null and `:80` tests it,
    so a specimen without an overlay walks through the call. With a live `Overlay`,
    `rotate_overlay` now delegates to `Overlay.rotate` (`Overlay.java:355-368`) and
    `Overlay.translate` (`Overlay.java:196-199`, via `translate_double`) and installs
    the rotated overlay on `imp`.
    """
    from pyfiji.ij1 import overlay as overlay_module
    from pyfiji.ij1 import roi as roi_module

    plugin = transformer.Transformer()
    plugin.overlay = None
    plugin.rotate_overlay(90)                       # the taken arm: nothing happens
    assert plugin.first_slice is False              # `:89`, cleared on every call
    plugin.first_slice = True
    plugin.overlay = []                             # an overlay with no ROIs is the same
    plugin.rotate_overlay(90)
    assert plugin.first_slice is False

    # Batch 24 (`B24-3`): with a populated Overlay on a square image, rotate_overlay runs cleanly.
    imp = ImagePlus.from_array("sq.tif", np.zeros((20, 20), dtype=np.uint8))
    line = roi_module.Roi(4, 6, 12, 0, type=roi_module.LINE, bounds=(4.0, 6.0, 16.0, 6.0))
    ovl = overlay_module.Overlay(line)
    imp.set_overlay(ovl)
    plugin = transformer.Transformer()
    plugin.setup("right", imp)
    plugin.rotate_overlay(90)
    assert plugin.first_slice is False
    assert imp.overlay is not None and len(imp.overlay) == 1
    assert roi_module.line_ends(imp.overlay[0]) == pytest.approx((14.0, 4.0, 14.0, 16.0), abs=1e-4)


def test_first_slice_is_dead_because_the_rotating_arms_never_get_does_stacks():
    """The module docstring's claim about `:14`, as an assertion over the flag words.

    `firstSlice` guards a once-per-image overlay turn, and only `rotateOverlay` reads it —
    which only the rotating arms call, and those return a flag word with no `DOES_STACKS` in
    it. So the runner calls `run` once and `false` is unreachable at `:80`.
    """
    assert transformer.ROTATE_FLAGS & plugin_filter.DOES_STACKS == 0
    assert transformer.ROTATE_FLAGS & plugin_filter.NO_CHANGES
    assert transformer.FLIP_FLAGS & plugin_filter.NO_CHANGES == 0
    # And `setup` hands the flips' word to `IJ.setupDialog`, which is the only thing that
    # can add `DOES_STACKS` — to the two arms that do not call `rotateOverlay`.
    for arg in ("right", "left", "notanarg"):
        assert transformer.Transformer().setup(arg, None) == transformer.ROTATE_FLAGS


def test_the_four_rows_are_registered_and_every_one_of_them_is_built():
    """What moves these rows out of `NotBuilt`, asserted at the registry rather than at a pin.

    `executer.is_built` reads `BUILT_LABELS` off the module, and a label in `MENU_ROWS` and
    not in it classifies as `an unbuilt arm` — still in the backlog. All four are here.
    """
    assert set(transformer.MENU_ROWS) == {
        "Flip Horizontally", "Flip Vertically",
        "Rotate 90 Degrees Right", "Rotate 90 Degrees Left"}
    assert transformer.BUILT_LABELS == tuple(transformer.MENU_ROWS)
    for label, arg in transformer.MENU_ROWS.items():
        factory, registered = executer.COMMANDS[label]
        assert factory is transformer.Transformer
        assert registered == arg
        assert executer.is_built(factory, label) is True


def test_the_props_file_is_where_the_four_arguments_come_from():
    """The `MENU_ROWS` values, against `IJ_Props.txt` itself — not against a copy of it.

    `transform03` between them is `Flip Z` and `ij.plugin.StackReverser`, so this class's
    rows are not contiguous in the props file. That is why the dict is spelled in the file's
    order and why this test reads the file rather than trusting the comment beside each.
    """
    props = (REPO / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    for label, arg in transformer.MENU_ROWS.items():
        assert f'"{label}",ij.plugin.filter.Transformer("{arg}")' in props
    assert '"Flip Z",ij.plugin.StackReverser' in props


def test_a_flip_of_a_selection_leaves_the_calibration_origin_alone():
    """`run:33`'s four-term guard, which no reference cell covers.

    The oracle's `origin` group flips whole images, because that is what the runner hands a
    filter with no selection. The guard's other side is here: a rectangle that is not the
    whole picture fails `r.width==ip.getWidth()` and the origin does not move, while the
    pixels inside it still do.
    """
    imp = survey._stack_image("b8", 1)
    imp.calibration.x_origin = 5.0
    before = np.array(imp.plane(1, 1, 1), copy=True)
    plugin = transformer.Transformer()
    plugin.setup("fliph", imp)
    plugin.run(imp.processor(), roi=(3, 2, 14, 11))
    assert imp.calibration.x_origin == 5.0
    inner = (slice(2, 13), slice(3, 17))
    assert not np.array_equal(imp.plane(1, 1, 1)[inner], before[inner])
    # And outside the rectangle nothing moved at all.
    assert np.array_equal(imp.plane(1, 1, 1)[0:2, :], before[0:2, :])


def test_the_stack_processor_pair_delegate_to_one_package_private_method():
    """`StackProcessor.java:178-184` — two public doors, one boolean, no other difference.

    Asserted by driving both and comparing against the `ImageProcessor` doors applied slice
    by slice, which is what `rotate90Degrees`'s loop is. The `macro.is_batch_mode` gate at
    `:170-174` is the one thing that is *not* shared with `resize` and `crop`, so it is
    exercised both ways.
    """
    volume = np.arange(3 * 4 * 5, dtype=np.uint8).reshape(3, 4, 5)
    for clockwise, door in ((True, image_processor.rotate_right),
                            (False, image_processor.rotate_left)):
        for batch in (False, True):
            macro.batch_mode = batch
            try:
                source = image_stack.Stack.of(volume.copy(), GRAY8)
                sp = stack_processor.StackProcessor(source)
                out = (sp.rotate_right() if clockwise else sp.rotate_left())
            finally:
                macro.batch_mode = False
            assert out.size() == 3
            assert source.size() == 0, "the input is emptied, StackProcessor.java:163"
            for n in range(1, 4):
                want = door(image_processor.Plane(volume[n - 1], GRAY8))
                assert np.array_equal(out.get_pixels(n), want.pixels)


def test_a_rotation_replaces_the_images_stack_and_swaps_its_dimensions():
    """The whole row, end to end, on a three-slice stack — the shape a click produces.

    `run:66`'s `imp.setStack(null, s2)` through `image_stack.set_stack`: the slice count is
    kept, the dimensions are swapped, and the labels ride across. This is the one test that
    asks the `ImagePlus` rather than the `Stack`.
    """
    imp = survey._stack_image("b8", 3, ["alpha", "beta", "gamma"])
    before = np.array(imp.plane(1, 1, 1), copy=True)
    plugin = transformer.Transformer()
    assert plugin.setup("right", imp) == transformer.ROTATE_FLAGS
    assert plugin.run(imp.processor()) is None, "NO_CHANGES, so the runner writes nothing"
    assert (imp.width, imp.height) == (18, 24)
    assert imp.stack_size() == 3
    assert imp.slice_labels == ["alpha", "beta", "gamma"]
    want = image_processor.rotate_right(image_processor.Plane(before, GRAY8))
    assert np.array_equal(imp.plane(1, 1, 1), want.pixels)


def test_a_flip_returns_its_plane_and_a_rotation_returns_nothing():
    """`plugin_filter_runner`'s contract, on the one class that takes both sides of it.

    `None` and `NO_CHANGES` have to agree or the runner raises — so this is the assertion
    that the two flag words above are not merely different numbers but the right two.
    """
    imp = survey._stack_image("b8", 1)
    plugin = transformer.Transformer()
    plugin.setup("fliph", imp)
    assert plugin.run(imp.processor()) is not None
    rotator = transformer.Transformer()
    rotator.setup("left", imp)
    assert rotator.run(imp.processor()) is None
    stray = transformer.Transformer()
    stray.setup("notanarg", imp)
    assert stray.run(imp.processor()) is None, "run has no else either"


def test_an_unknown_argument_changes_nothing_at_all():
    """The silent no-op, as pixels rather than as a return value.

    `setup:23`'s `else` hands `notanarg` the rotating flag word and `run`'s three `if`s all
    miss, so the image is untouched — dimensions, stack size and pixels alike. A
    transcription that fell through to the rotating arm would transpose it.
    """
    imp = survey._stack_image("b8", 2, ["one", "two"])
    before = np.array(imp.plane(1, 1, 1), copy=True)
    plugin = transformer.Transformer()
    plugin.setup("notanarg", imp)
    plugin.run(imp.processor())
    assert (imp.width, imp.height) == (24, 18)
    assert imp.stack_size() == 2
    assert np.array_equal(imp.plane(1, 1, 1), before)
