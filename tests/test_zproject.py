"""`Image ▸ Stacks ▸ Z Project...`: the six projections, the menu rows, the seam (#39).

Four tiers, failing differently on purpose. `tests/test_zproject_reference.py` is the
neighbour and does a different job: it asserts what **Fiji** did, and this file asserts
that **PyFiji does the same thing**. Neither judges the other.

- **Against the committed reference and the files themselves** — the whole command
  driven over the team's own 17 slices, every plane digest diffed against Fiji's. Eight
  cases, all six methods plus the two two-slice ones. Gated on the slice folder and
  skipping *loudly*, because a green tick that measured nothing is worse than a skip.
- **Against nothing at all** — each `RayFunction`'s arithmetic on a stack small enough
  to check by hand, plus the two precision rules a reimplementation gets wrong: the
  float32 accumulator and round-half-up.
- **Against ij1's source** — the shape of the command. The order of `run2`, the guards,
  and the two things this ticket was told the command did and it does not: poll escape,
  and touch the undo slot.
- **Against Fiji's measured window** — the 27 rows of `Image ▸ Stacks`, from
  `docs/wayfinder/stacks-menu.tsv`, through `addSubMenu`'s own prefix derivation.

The `Prefs` write is the thing to be careful with here rather than in Fiji: PyFiji's
`prefs.set` is session-scoped, so a test that ran a projection and did not reset would
hand the next one a method it did not choose. `_clean` below does the resetting.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import fiji_rows                                                     # noqa: E402
import zproject_survey as zs                                         # noqa: E402

from pyfiji.ij1 import executer, image_plus, macro, menus            # noqa: E402
from pyfiji.ij1 import orthogonal_views, prefs                       # noqa: E402
from pyfiji.ij1 import z_projector as zp                             # noqa: E402
from pyfiji.ij1.ij import IJ                                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                          # noqa: E402
from pyfiji.ij1.undo import NOTHING, TYPE_CONVERSION, Undo           # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

REF = zs.read_reference()

#: The eight cases `docs/wayfinder/zproject-reference.tsv` holds, with the menu label
#: each one's Choice carried. The two `@1-2` cases are second runs of AVG and MAX, so
#: their titles are the uniquified ones — which is what makes them a test of
#: `makeUniqueName` as well as of the arithmetic.
CASES = [
    ("AVG", "Average Intensity", 1, 17),
    ("MAX", "Max Intensity", 1, 17),
    ("MIN", "Min Intensity", 1, 17),
    ("SUM", "Sum Slices", 1, 17),
    ("SD", "Standard Deviation", 1, 17),
    ("MEDIAN", "Median", 1, 17),
    ("AVG@1-2", "Average Intensity", 1, 2),
    ("MAX@1-2", "Max Intensity", 1, 2),
]

TITLE = "zstack_Y65p498_bottom_fine_1000exposures"

#: Four rays, each hand-checkable. Written as (slice, y, x) so `RAYS[:, 0]` is a ray.
#:
#:     (7,3,5)  mean 5      max 7  min 3  sum 15  sd 2      median 5
#:     (1,9,4)  mean 4.667  max 9  min 1  sum 14  sd 4.0415 median 4
#:     (2,4,6)  mean 4      max 6  min 2  sum 12  sd 2      median 4
#:     (3,4,5)  mean 4      max 5  min 3  sum 12  sd 1      median 4
RAYS = np.array([[[7, 1], [2, 3]],
                 [[3, 9], [4, 4]],
                 [[5, 4], [6, 5]]], dtype=np.uint16)


def js(x):
    """A Java `double` as Nashorn printed it into the reference TSV.

    `1.0` comes out `1` and `0.5` comes out `0.5`, so a float compared against the
    file's text has to reproduce JS's formatting rather than Python's — the same
    two-liner `tests/test_readers.py` carries, and the same trap
    `docs/agents/measuring.md` records. Without it every integral display range
    mismatches for a formatting reason while nothing is wrong.
    """
    return str(int(x)) if float(x).is_integer() else repr(float(x))


@pytest.fixture(autouse=True)
def _clean():
    """Reset every piece of module state a projection touches.

    Four singletons, and forgetting any one of them makes a later test read this
    one's leavings: `WindowManager`'s image list (which `makeUniqueName` counts),
    `prefs`' session dict (which the method preference is written into),
    `macro`'s thread-keyed options, and `image_plus.show_listener`.
    """
    saved = image_plus.show_listener
    WindowManager.reset()
    prefs.reset()
    prefs.load(None)
    macro.reset()
    Undo.setup(NOTHING, None)
    yield
    image_plus.show_listener = saved
    WindowManager.reset()
    prefs.reset()
    macro.reset()
    Undo.setup(NOTHING, None)


def stack(arr=RAYS, title="t.tif", show=True):
    """A z-stack registered as the current image, with `show` collecting what opens."""
    imp = ImagePlus.from_array(title, arr)
    imp.set_dimensions(1, arr.shape[0], 1)
    WindowManager.set_current_image(imp)
    if show:
        image_plus.show_listener = lambda i: (WindowManager.set_current_image(i),
                                             f"win:{i.title}")[1]
    return imp


def project(method, start=None, stop=None, arr=RAYS, arg=""):
    """Run the whole command under macro options, which is the headless door.

    `GenericDialog`'s non-showing branch reads every field out of the options string
    by label (`ij1/macro.py`), so this drives `run2` end to end — the dialog, the
    queue, the preference write, the projection, the `show` — with no widget anywhere.
    That is the branch #37 transcribed rather than replacing with a hook, and this is
    what it bought.
    """
    imp = WindowManager.current_image
    start = 1 if start is None else start
    stop = imp.stack_size() if stop is None else stop
    macro.set_options(f"start={start} stop={stop} projection=[{method}]")
    p = zp.ZProjector()
    p.run(arg)
    return p


# ---------------------------------------------------------------------------
# Against the committed reference, over the files themselves
# ---------------------------------------------------------------------------

def slice_folder() -> pathlib.Path:
    why = zs.fixture.absent(zs.DEFAULT_FOLDER)
    if why:
        pytest.skip(why)
    return zs.DEFAULT_FOLDER


@pytest.fixture(scope="module")
def source_planes() -> np.ndarray:
    """The 17 slices, read by PyFiji's own PGM reader.

    Not built here as an `ImagePlus`, because a projection consumes 837 MB of
    intermediates and eight of them in one fixture would not fit; each case builds
    its own image over this one array.
    """
    folder = slice_folder()
    from pyfiji.ij1 import pgm_reader
    names = [n for n in zs.slice_files(folder) if n.endswith(".pgm")]
    out = np.empty((len(names), 2862, 4302), dtype=np.uint16)
    for i, name in enumerate(names):
        out[i] = pgm_reader.open_file(folder / name)[0]
    return out


@pytest.fixture
def imported(source_planes):
    """What `File ▸ Import ▸ Image Sequence...` yields, per #35's measurement.

    Standing in for [#41](https://github.com/aseeber/PyFiji/issues/41), which is what
    will actually produce it: 4302x2862x17, 16-bit, `nC,nZ,nT = 1,17,1`, titled after
    the folder, display range 244..2966 — a **global** min/max across all slices and
    not slice 1's. The stand-in is exactly those measured facts and nothing more, so
    the projection is what is under test and not a half-built importer.
    """
    imp = ImagePlus.from_array(TITLE, source_planes)
    imp.set_dimensions(1, 17, 1)
    imp.set_display_range(244, 2966)
    WindowManager.set_current_image(imp)
    image_plus.show_listener = lambda i: (WindowManager.set_current_image(i), "win")[1]
    return imp


def test_every_projection_matches_fijis_own_bytes(imported):
    """The ticket's central assertion: eight cases, byte for byte.

    One test rather than eight parametrised ones because the two `@1-2` cases are
    **second** runs and their titles depend on the first runs still being registered —
    `makeUniqueName` counts open windows, so `AVG_<name>-1` is only correct if
    `AVG_<name>` is already there. Splitting them would either lose that or fake it.

    Every column of the reference is checked, not only the digest: a projection with
    the right pixels under the wrong title or the wrong display range is a projection
    a teammate would notice before they noticed the pixels.
    """
    for key, method, start, stop in CASES:
        WindowManager.set_current_image(imported)
        p = project(method, start, stop)
        out, ref = p.proj_image, REF[key]
        assert out is not None, key
        assert zs.md5_plane(out.plane()) == ref["planeMd5"], f"{key} pixels"
        assert out.title == ref["title"], f"{key} title"
        assert str(out.bit_depth()) == ref["bitDepth"], f"{key} bit depth"
        lo, hi = out.display_range()
        assert js(lo) == ref["dispMin"], f"{key} display min"
        assert js(hi) == ref["dispMax"], f"{key} display max"


def test_the_projection_keeps_the_stacks_calibration_but_not_its_object(imported):
    """`:393-394` — `projImage.setCalibration(imp.getCalibration())`, which clones.

    Sharing it would make an `Image ▸ Properties...` on the projection move the source
    stack's pixel size too, which is a bug with no failing test unless the identity is
    asserted rather than the values.
    """
    imported.calibration.pixel_width = 2.5
    p = project("Max Intensity")
    assert p.proj_image.calibration.pixel_width == 2.5
    assert p.proj_image.calibration is not imported.calibration


def test_the_source_stacks_display_range_is_not_the_projections(imported):
    """244..2966 in, 255..2966 out — `resetMinAndMax` at `:579` is what does it.

    Worth its own test because it is the one line of `makeOutputImage` that is not
    about pixels, and dropping it would leave the projection showing the *stack's*
    range: visibly different on screen, identical in every digest.
    """
    assert imported.display_range() == (244.0, 2966.0)
    p = project("Max Intensity")
    assert p.proj_image.display_range() == (255.0, 2966.0)


# ---------------------------------------------------------------------------
# Against nothing at all — the arithmetic
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("method,expected", [
    ("Average Intensity", [5, 5, 4, 4]),
    ("Max Intensity", [7, 9, 6, 5]),
    ("Min Intensity", [3, 1, 2, 3]),
    ("Sum Slices", [15.0, 14.0, 12.0, 12.0]),
    ("Median", [5.0, 4.0, 4.0, 4.0]),
])
def test_each_method_on_a_stack_you_can_check_by_hand(method, expected):
    """Four rays, worked out in `RAYS`' docstring.

    The AVG entry is the interesting one: ray (1,9,4) has a mean of 4.667, which
    `(short)(v+0.5f)` takes to 5. A truncating cast with no `+0.5f` would give 4 and
    every other value here would still be right.
    """
    stack()
    p = project(method)
    assert p.proj_image.plane().ravel().tolist() == expected


def test_standard_deviation_uses_the_sum_of_squares_form():
    """Ray (1,9,4): mean 4.667, deviations -3.667/4.333/-0.667, sd 4.0415.

    Asserted to float32 precision rather than as a rounded value, because the whole
    point of `StandardDeviation` accumulating in **double** is which digits come out —
    17 squared 16-bit values overflow float32's significand.
    """
    stack()
    p = project("Standard Deviation")
    got = p.proj_image.plane().ravel().tolist()
    assert got[0] == pytest.approx(2.0)
    assert got[1] == pytest.approx(4.041451930999756, abs=0)
    assert p.proj_image.bit_depth() == 32


def test_a_one_slice_range_gives_a_zero_standard_deviation_not_a_nan():
    """`:856`, `:862-863` — `num>1` or all zeros. `sqrt(0/0)` is the alternative."""
    stack()
    p = project("Standard Deviation", start=2, stop=2)
    assert p.proj_image.plane().ravel().tolist() == [0.0, 0.0, 0.0, 0.0]


def test_a_constant_ray_takes_the_stddev_guard_rather_than_producing_a_nan():
    """`:858-861` — `if (stdDev>0.0)`, and a constant ray gives exactly 0.0.

    The sum-of-squares form is the numerically worse of the two textbook forms and
    this guard is what keeps its cancellation from surfacing. Reproduced rather than
    replaced with a two-pass variance, which would not need the guard and would not
    be ij1.
    """
    flat = np.full((3, 1, 2), 30000, dtype=np.uint16)
    stack(flat)
    p = project("Standard Deviation")
    out = p.proj_image.plane()
    assert out.ravel().tolist() == [0.0, 0.0]
    assert not np.isnan(out).any()


def test_the_rounding_is_half_up_and_not_numpys():
    """`(short)(pixels[i]+0.5f)`, `:569` — the mistake a reimplementation makes.

    `np.round` rounds half to **even**, so it disagrees on every value ending in .5
    and disagrees in the direction that reads as a rounding-mode nicety. #35 measured
    what that costs on Fiji's own pixels: nothing on the 17-slice average, 3,078,775
    pixels on a two-slice one.
    """
    halves = np.array([[254.5, 255.5, 256.5, 0.5]], dtype=np.float32)
    assert zp.make_output_plane(halves, zp.SHORT_TYPE).ravel().tolist() \
        == [255, 256, 257, 1]
    assert np.round(halves).ravel().tolist() == [254.0, 256.0, 256.0, 0.0]


def test_the_narrowing_cast_wraps_rather_than_clamping():
    """Java's `(short)` keeps the low 16 bits; a clamp would be a silent improvement.

    Unreachable from AVG, MAX or MIN on a 16-bit stack — each is bounded by the
    input's own range — so this asserts the cast directly. Written down because
    "clamp, surely" is the change someone makes while tidying.
    """
    over = np.array([[65535.4, 65536.0, 65537.0]], dtype=np.float32)
    assert zp.make_output_plane(over, zp.SHORT_TYPE).ravel().tolist() == [65535, 0, 1]
    assert zp.make_output_plane(np.array([[255.4, 256.0]], dtype=np.float32),
                                zp.BYTE_TYPE).ravel().tolist() == [255, 0]


def test_float_output_is_handed_back_untouched():
    """`:571-573` — FLOAT_TYPE builds a `FloatProcessor` over the same array.

    So SUM and SD are never rounded, which is why they are the two methods whose
    digests would survive any change to the rounding rule.
    """
    f = np.array([[1.25, -0.75]], dtype=np.float32)
    assert zp.make_output_plane(f, zp.FLOAT_TYPE) is f


def test_the_average_accumulates_in_float32_and_divides_by_a_float32():
    """`AverageIntensity`, `:709` and `:730` — `float[]` and `float fnum = num`.

    Both dtypes asserted rather than the result, because on any stack small enough to
    read the two precisions agree; what the test can prove is that the arrays are the
    width ij1's are.
    """
    ray = zp.AverageIntensity((2, 2), 3)
    assert ray.f.dtype == np.float32
    ray.project_slice(np.full((2, 2), 5, dtype=np.float32))
    assert ray.f.dtype == np.float32
    ray.post_process()
    assert ray.f.dtype == np.float32


def test_the_fixture_cannot_tell_a_float32_square_from_a_float64_one():
    """CONTEXT.md's sixteenth caution, on this ticket's own reference.

    `StandardDeviation` widens each value to a **double** before squaring (`:835`), and
    every value in the team's 17 slices is at most 2966 — so `v*v` is at most 8.8e6,
    comfortably inside float32's exactly-representable integers (2²⁴ = 16.7e6). All
    eight byte-for-byte cases therefore pass with the squaring done in float32, and
    mutation testing is what showed it: nothing in the suite noticed.

    Three near-identical values near 61,000 do notice. There `v*v` is 3.7e9, float32
    keeps about seven digits of it, and the sum-of-squares form's cancellation turns a
    ~430 absolute error in `sum2` into an answer that is wrong by a factor of nine on
    one ray and **zero** on the other three — because the variance comes out negative
    and takes the guard.
    """
    near = np.array([[[60000, 61000, 62000, 9000]],
                     [[60001, 61000, 62001, 9002]],
                     [[60002, 61003, 62000, 9001]]], dtype=np.uint16)
    stack(near, title="big")
    got = project("Standard Deviation").proj_image.plane().ravel().tolist()
    assert got == pytest.approx([1.0, 1.7320507764816284,
                                 0.5773502588272095, 1.0], abs=1e-6)
    # What float32 squaring would produce, computed here rather than described.
    s = np.zeros(4, np.float64)
    s2 = np.zeros(4, np.float64)
    for plane in near.reshape(3, 4):
        w = plane.astype(np.float32)
        s += w
        s2 += w * w
    var = (3.0 * s2 - s * s) / 3.0
    wrong = np.where(var > 0, np.sqrt(np.maximum(var, 0) / 2.0), 0.0)
    assert wrong.tolist() != got, "this stack cannot discriminate either"
    assert wrong.tolist() == pytest.approx([9.721111220261365, 0.0, 0.0, 0.0])


def test_standard_deviations_running_sums_are_double_where_the_average_is_float():
    """The precision *difference* between two methods of one command, pinned.

    `AverageIntensity` keeps one `float[]`; `StandardDeviation` keeps two `double[]`
    (`:814`, `:821-822`). Reading the module and seeing `np.zeros` twice is what
    would make them accidentally the same.
    """
    sd = zp.StandardDeviation((2, 2), 3)
    assert sd.sum.dtype == np.float64 and sd.sum2.dtype == np.float64
    assert sd.f.dtype == np.float32, "the result is still a float[]"


def test_sum_and_average_share_one_ray_function_and_differ_by_one_call():
    """`getRayFunction`, `:535-536` — one class, two menu answers.

    Sum Slices is an average that was not divided: `doProjection`'s SUM branch
    (`:360-364`) skips `postProcess`. Asserted as the relationship rather than as two
    independent results, because that is the fact that would be lost by giving SUM its
    own accumulator.
    """
    assert zp.RAY_FUNCTIONS[zp.SUM_METHOD] is zp.RAY_FUNCTIONS[zp.AVG_METHOD]
    imp = stack()
    total = project("Sum Slices").proj_image.plane()
    # The projection became the current image, and it has one slice — so a second run
    # without this would be refused with "Stack required". Which is itself the
    # behaviour a teammate meets after any projection.
    WindowManager.set_current_image(imp)
    mean = project("Average Intensity").proj_image.plane()
    assert (total / np.float32(3) + np.float32(0.5)).astype(np.int32).ravel().tolist() \
        == mean.ravel().tolist()


def test_max_and_min_are_seeded_at_the_float_extremes():
    """`:747-748`, `:783-784`. A zero seed would make MIN return 0 everywhere."""
    assert zp.MaxIntensity((1, 1), 1).f[0, 0] == -np.finfo(np.float32).max
    assert zp.MinIntensity((1, 1), 1).f[0, 0] == np.finfo(np.float32).max


def test_the_median_of_an_even_count_averages_the_middle_pair_in_float32():
    """`(a[middle-1] + a[middle])/2f`, `:649` — and the dtype is what it pins.

    `(16777216, 16777218)` is the discriminating pair: their float32 sum rounds to
    33554432 because the spacing there is 4, so the float32 average is 16777216 where
    the float64 one is 16777217. That is what a `.astype(np.float64)` anywhere above
    would change.

    Measured, and it corrects a claim this module first made: `np.median` on a
    **float32** array returns float32 and agrees with ij1 on this pair, so it is a
    legitimate spelling of the same rule and not the trap `np.round` is. The trap is
    the *promotion*, not the function.
    """
    pair = np.array([[[1.0, 16777216.0]], [[2.0, 16777218.0]]], dtype=np.float32)
    assert zp.median_of(pair.copy()).ravel().tolist() == [1.5, 16777216.0]
    assert np.median(pair, axis=0).ravel().tolist() == [1.5, 16777216.0]
    promoted = np.median(pair.astype(np.float64), axis=0)
    assert promoted.ravel().tolist() == [1.5, 16777217.0], "the rule that is wrong"
    odd = np.array([[[7.0]], [[3.0]], [[5.0]]], dtype=np.float32)
    assert zp.median_of(odd).ravel().tolist() == [5.0]


def test_median_of_sorts_in_place_as_arrays_sort_does():
    """`Arrays.sort(a)` mutates the caller's array, and `doMedianProjection` reuses
    one buffer for every pixel (`:627`, `:636`).

    Asserted because an out-of-place sort would be both a divergence and 837 MB of
    one on this fixture — the sort of change that looks like a purity improvement.
    """
    a = np.array([[[3.0]], [[1.0]], [[2.0]]], dtype=np.float32)
    zp.median_of(a)
    assert a.ravel().tolist() == [1.0, 2.0, 3.0]


def test_the_two_title_prefixes_that_do_not_match_their_constants():
    """`SD_METHOD` writes `STD_` and `MEDIAN_METHOD` writes `MED_` (`:612-613`)."""
    assert zp.TITLE_PREFIXES == ("AVG_", "MAX_", "MIN_", "SUM_", "STD_", "MED_")
    assert zp.TITLE_PREFIXES[zp.SD_METHOD] == "STD_"
    assert zp.TITLE_PREFIXES[zp.MEDIAN_METHOD] == "MED_"


@pytest.mark.parametrize("method,bits", [
    ("Average Intensity", 16), ("Max Intensity", 16), ("Min Intensity", 16),
    ("Sum Slices", 32), ("Standard Deviation", 32), ("Median", 32),
])
def test_which_methods_change_a_sixteen_bit_inputs_type(method, bits):
    """The premise both this ticket and the map got wrong at both ends.

    They said *"AVG/SUM/SD change the output type where MAX/MIN/MEDIAN keep it"*.
    `makeOutputImage` restores the input type for **AVG** as well (`:558-574`), and
    **MEDIAN** does not keep it — it converts back only for an 8-bit input
    (`:639-640`).
    """
    stack()
    assert project(method).proj_image.bit_depth() == bits


def test_median_is_the_one_method_whose_output_type_follows_the_input_depth():
    """8-bit in gives 8-bit out; 16-bit in gives 32-bit float out (`:639-640`).

    Which makes it the only asymmetry of its kind in the command, and the reason the
    corrected table has MEDIAN in the float column for this milestone's stack.
    """
    stack(RAYS.astype(np.uint8))
    assert project("Median").proj_image.bit_depth() == 8
    WindowManager.reset()
    stack(RAYS)
    assert project("Median").proj_image.bit_depth() == 32


# ---------------------------------------------------------------------------
# Against ij1's source — the shape of the command
# ---------------------------------------------------------------------------

def test_the_projection_never_polls_the_escape_flag():
    """The ticket's moved premise, made executable.

    #39 inherited *"ADR 0009's thread and escape polling, since `ZProjector` loops
    over slices"*. `escape` and `abort` appear nowhere in `ZProjector.java`'s 869
    lines: a Z projection in Fiji **cannot be cancelled**. So a projection that
    stopped early on Escape would be a divergence, and this test is what says so — it
    presses Escape before running and expects all 17 slices anyway.

    Note it also leaves the flag *set* afterwards, because nothing here consumes it.
    """
    stack()
    IJ.set_escape_pressed()
    assert IJ.escape_pressed() is True
    p = project("Max Intensity")
    assert p.proj_image.plane().ravel().tolist() == [7, 9, 6, 5]
    assert IJ.escape_pressed() is True, "nothing in the projection reads the flag"


def test_showing_the_projection_is_what_empties_the_undo_slot():
    """ADR 0010 expected the command to *say* it cannot be undone. ij1 is quieter.

    `ZProjector` calls neither `Undo.setup` nor `Undo.reset`. What empties the slot is
    `projImage.show()` reaching `WindowManager.setCurrentWindow`, whose `Undo.reset()`
    is `WindowManager.java:48` — the general rule that undo does not survive
    switching windows, not anything this command does.

    Asserted through the *listener*, so the chain is the real one: `show` → the
    listener → `set_current_image` → `Undo.reset`.
    """
    source = stack()
    Undo.setup(TYPE_CONVERSION, source)
    assert Undo.what == TYPE_CONVERSION
    project("Max Intensity")
    assert Undo.what == NOTHING, "the projection's window cleared it"


def test_a_projection_that_is_not_shown_leaves_the_undo_slot_alone():
    """The other half, which is what proves the reset belongs to `show` and not here.

    A non-empty `arg` skips the `show` (`:179`), so nothing reaches
    `setCurrentWindow` and the slot survives. That asymmetry is only visible if both
    directions are asserted.
    """
    source = stack()
    Undo.setup(TYPE_CONVERSION, source)
    p = project("Max Intensity", arg="noshow")
    assert p.proj_image is not None
    assert Undo.what == TYPE_CONVERSION


def test_a_single_image_is_refused_before_the_dialog_is_built():
    """`:144-147` — `IJ.error("Z Project", "Stack required")` and no dialog.

    The order matters: the check is before `buildControlDialog`, so a click on a
    single image never shows a dialog it would then have to take back.
    """
    imp = ImagePlus.from_array("one", np.zeros((2, 2), np.uint16))
    WindowManager.set_current_image(imp)
    IJ.logs.clear()
    p = zp.ZProjector()
    p.run("")
    # `IJ.error` has no listener of its own: it logs, because a dialog PyFiji cannot
    # draw must not become a silently swallowed error (`ij.py`'s own reason).
    assert IJ.logs == ["<<error>> Z Project: Stack required"]
    assert p.proj_image is None


def test_no_image_at_all_calls_no_image_rather_than_failing():
    """`:133-135`. `WindowManager.current_image` is None between windows."""
    IJ.logs.clear()
    zp.ZProjector().run("")
    # **`IJ.noImage` passes a title**, `"No Image"` (`IJ.java:742-748`) — #92 corrected it
    # from a one-argument call, and the title is what makes the notice abort the macro.
    assert IJ.logs == ["<<error>> No Image: There are no images open"]


def test_a_command_built_dialog_finds_a_measurer_without_being_given_one():
    """The gap between #37 and #39, and it was a live bug.

    `show_dialog` lays the grid out before showing it (`GenericDialog.java:1560`), and
    `layout` needs a `measure(text)` callable. Every dialog before this one was built
    by a *test*, which passed its own; `ZProjector.buildControlDialog` names three
    fields and no measuring stick, so a real click raised `ValueError` from inside
    `pack()`. The fallback is the module-level `measurer`, which `ui/generic_dialog`
    installs beside the show listener.
    """
    from pyfiji.ij1 import generic_dialog
    from tests.test_generic_dialog import measure

    imp = stack()
    saved = generic_dialog.measurer
    generic_dialog.measurer = None
    generic_dialog.show_listener = lambda gd: None
    try:
        with pytest.raises(ValueError, match="needs a text measurer"):
            zp.ZProjector().run("")
        generic_dialog.measurer = lambda: measure
        p = zp.ZProjector()
        p.run("")
        assert p.proj_image is not None, "the dialog laid out and was 'shown'"
    finally:
        generic_dialog.measurer = saved
        generic_dialog.show_listener = None
    assert not imp.locked


def measured_dialog():
    """Install the GDI advance table as the module-level measurer, and undo it.

    `tests/test_generic_dialog.measure` is a table of advances measured from GDI, so
    nothing here passes by Qt agreeing with itself — the same reason that file's
    measurer is a table.
    """
    from pyfiji.ij1 import generic_dialog
    from tests.test_generic_dialog import measure
    saved = generic_dialog.measurer
    generic_dialog.measurer = lambda: measure
    return generic_dialog, saved


def test_cancelling_the_dialog_projects_nothing():
    """`:160` — `if (gd.wasCanceled()) return`, before the lock is even taken."""
    imp = stack()
    generic_dialog, saved = measured_dialog()

    def cancel(gd):
        gd.was_canceled = True
    generic_dialog.show_listener = cancel
    try:
        p = zp.ZProjector()
        p.run("")
    finally:
        generic_dialog.show_listener = None
        generic_dialog.measurer = saved
    assert p.proj_image is None
    assert not imp.locked, "the lock is taken after the dialog, not before"


def hyperstack(nC=2, nZ=3, nT=2, title="hyper"):
    """A real hyperstack, with the plane count the dimensions demand.

    `set_dimensions` refuses a product that disagrees with the stack size rather than
    repairing it the way `verifyDimensions` does, so the array is sized from the
    dimensions rather than the other way round.
    """
    n = nC * nZ * nT
    arr = np.arange(n * 4, dtype=np.uint16).reshape(n, 2, 2)
    imp = ImagePlus.from_array(title, arr)
    imp.set_dimensions(nC, nZ, nT)
    WindowManager.set_current_image(imp)
    image_plus.show_listener = lambda i: "win"
    return imp


def test_the_image_is_unlocked_even_when_the_projection_raises():
    """`:186` — and PyFiji's `finally`, which ij1 reaches by falling through.

    ij1's `imp.unlock()` is a plain statement after `doProjection`, so a throw there
    leaves the image locked and `Executer.run`'s handler unlocks the *current* image
    to recover. PyFiji uses a `try/finally` instead, which is nearer the guarantee by
    a shorter route — the same trade ADR 0008 recorded for `Converter`.
    """
    # **A 24-bit stack, and it used to be a hyperstack.** The single-frame hyperstack was
    # the shape whose raise landed after the lock; #368 built `doHyperStackProjection`, so
    # that shape now projects and this test needed a different absence on the far side of
    # `:162`. `doRGBProjection` (`:309-312`) is one, it is inside `doProjection` exactly
    # where the hyperstack raise was, and it is not going anywhere.
    from pyfiji.ij1.image_plus import COLOR_RGB
    imp = ImagePlus.from_array("rgb", np.zeros((3, 2, 2), np.uint8))
    imp.image_type = COLOR_RGB
    imp.set_dimensions(1, 3, 1)
    WindowManager.set_current_image(imp)
    with pytest.raises(NotTranscribed, match="doRGBProjection"):
        project("Max Intensity")
    assert not imp.locked


def test_a_locked_image_is_not_projected():
    """`:162` — `if (!imp.lock()) return`, silently.

    The lock is reentrant, so this needs another thread holding it; a second `lock()`
    on this one would succeed and the test would assert nothing.
    """
    from tests.conftest import lock_held_elsewhere

    imp = stack()
    with lock_held_elsewhere(imp):
        p = project("Max Intensity")
    assert p.proj_image is None


def test_the_dialog_carries_the_three_fields_zprojector_adds():
    """`buildControlDialog`, `:293-301` — and no checkbox for a plain stack.

    The dialog #37 measured against Fiji: two numeric fields then a Choice, in that
    order, because `GenericDialog`'s queue is positional and swapping the two
    `addNumericField` calls would silently swap start and stop.
    """
    imp = stack()
    p = zp.ZProjector()
    p.imp = imp
    p.set_default_bounds()
    gd = p.build_control_dialog(p.start_slice, p.stop_slice)
    assert [c.kind for c in gd.cells] == ["Label", "TextField", "Label", "TextField",
                                         "Label", "Choice"]
    assert [c.text for c in gd.cells if c.kind == "Label"] \
        == ["Start slice:", "Stop slice:", "Projection type"]
    assert [c.text for c in gd.cells if c.kind == "TextField"] == ["1", "3"]
    assert gd.choice[0].items == list(zp.METHODS)


def test_the_choice_opens_on_the_teams_own_preference():
    """`:27` and `:297` — `.zproject.method` is 1 in the team's file, so **Max**.

    ADR 0011's whole point: a PyFiji reading nothing would offer Average here. The
    third assertion is what makes the first two evidence rather than coincidence —
    the default really does follow the file.
    """
    imp = stack()
    assert prefs.get(prefs.ZPROJECT_METHOD) == 1.0, "the committed fixture value"
    p = zp.ZProjector()
    assert p.method == zp.MAX_METHOD
    p.imp = imp
    p.set_default_bounds()
    gd = p.build_control_dialog(1, 3)
    assert gd.choice[0].selected == zp.MAX_METHOD
    assert gd.choice[0].items[gd.choice[0].selected] == "Max Intensity"

    prefs.set(prefs.ZPROJECT_METHOD, 5.0)
    assert zp.ZProjector().method == zp.MEDIAN_METHOD


def test_running_the_command_writes_the_method_preference():
    """`:174` — on **every** run, and the first key any PyFiji command writes.

    Which is why `timing=CALL_SITE`: the field is an instance initialiser, so a
    second projection in one session opens on the first one's answer rather than on
    the file's.
    """
    stack()
    project("Min Intensity")
    assert prefs.get(prefs.ZPROJECT_METHOD) == float(zp.MIN_METHOD)
    assert zp.ZProjector().method == zp.MIN_METHOD, "the next dialog opens on Min"


def test_the_preference_write_stays_in_the_session_and_never_reaches_the_file():
    """The declared divergence, asserted so it cannot drift into a real write.

    ij1 would commit this on quit; ADR 0011 rules writing out, so PyFiji never
    overwrites the team's committed `.zproject.method=1`. #35 found that Fiji's own
    exposure here is real — a normal exit mid-sweep writes 5 over their 1 — so the
    divergence is in the safe direction and is still a divergence.
    """
    stack()
    project("Sum Slices")
    assert prefs.get(prefs.ZPROJECT_METHOD) == 3.0
    assert prefs.file_value(".zproject.method") == "1", "the file is untouched"


def test_the_method_key_is_dotted_and_the_only_one_that_is():
    """`Prefs.get(key,double)` reads `ijPrefs` under `"."+key` (`Prefs.java:276`).

    So this key is invisible to `getInt`/`getColor` and cannot see `IJ_Props.txt` at
    all. The second assertion is the interesting one: every other key in the registry
    is undotted, so this is the first to exercise the split at all.
    """
    assert prefs.ZPROJECT_METHOD.dotted is True
    assert prefs.ZPROJECT_METHOD.persisted is True
    others = [k for k in (prefs.ROICOLOR, prefs.MENU_SIZE, prefs.FPS,
                          prefs.GUI_SCALE, prefs.DEFAULT_16BIT_RANGE)]
    assert not any(k.dotted for k in others)


def test_out_of_range_slice_numbers_are_ignored_rather_than_clamped():
    """`setStartSlice`/`setStopSlice`, `:110-120` — the field keeps its old value.

    Not a clamp: a user who asks for slice 0 gets 1 because 1 is what
    `setDefaultBounds` left there, and one who asks for 99 of 3 gets 3 for the same
    reason. The distinction is only visible when the previous value is not the bound.
    """
    imp = stack()
    p = zp.ZProjector()
    p.set_image(imp)
    p.set_start_slice(2)
    p.set_start_slice(0)                 # ignored, so 2 survives
    assert p.start_slice == 2
    p.set_stop_slice(99)                 # ignored, so 3 survives
    assert p.stop_slice == 3


def test_the_range_is_read_before_the_choice_because_the_queue_is_positional():
    """`:167-173`, and `GenericDialog`'s five per-kind counters.

    A start of 2 and a stop of 2 is one slice, so the projection is that slice
    unchanged — which is what makes the range readable from the result.
    """
    stack()
    p = project("Max Intensity", start=2, stop=2)
    assert (p.start_slice, p.stop_slice) == (2, 2)
    assert p.proj_image.plane().ravel().tolist() == [3, 9, 4, 4]


def test_a_second_projection_by_the_same_method_is_uniquified():
    """`makeUniqueName`, `:615` — and the suffix goes **before** the extension.

    `MAX_t.tif` then `MAX_t-1.tif`, not `MAX_t.tif-1`: `getUniqueName` splits off a
    final dot group under six characters (`WindowManager.java:366-368`) and inserts the
    dash in front of it. The third is `-2` rather than `-1-1`, because an existing `-N`
    is stripped before retrying (`:374-375`).

    The measured reference's titles have no suffix inside them —
    `MAX_zstack_..._1000exposures-1` — because the folder that names them has no dot,
    which is exactly why the extension rule needs a title that does.
    """
    imp = stack()
    titles = []
    for _ in range(3):
        WindowManager.set_current_image(imp)
        titles.append(project("Max Intensity").proj_image.title)
    assert titles == ["MAX_t.tif", "MAX_t-1.tif", "MAX_t-2.tif"]


def test_the_extension_rule_needs_a_short_non_final_dot_group():
    """`:366` — `lastDot!=-1 && len-lastDot<6 && lastDot!=len-1`, all three clauses.

    So `.tif` is an extension, a trailing dot is not, and a dot six or more from the
    end is part of the name. The last case is the one a `.rfind(".")` alone would get
    wrong, and PyFiji's own fixture folder is a title with no dot at all.

    **`.tiff` is the case that pins the boundary at 6 rather than 5** — `len-lastDot`
    is exactly 5 there, so a `< 5` would treat the extension as part of the name.
    `.tif` alone cannot tell the two apart, which is what mutation testing showed.
    """
    for name in ("a.tif", "a.tiff", "a.", "a.longextension", "plain"):
        WindowManager.set_current_image(
            ImagePlus.from_array(name, np.zeros((2, 2), np.uint16)))
    assert WindowManager.make_unique_name("a.tif") == "a-1.tif"
    assert WindowManager.make_unique_name("a.tiff") == "a-1.tiff", "5 is inside 6"
    assert WindowManager.make_unique_name("a.") == "a.-1", "a trailing dot is not one"
    assert WindowManager.make_unique_name("a.longextension") == "a.longextension-1"
    assert WindowManager.make_unique_name("plain") == "plain-1"
    assert WindowManager.make_unique_name("never opened") == "never opened"


def test_an_existing_dash_number_is_replaced_unless_it_starts_with_zero():
    """`:374-375` — four clauses, and the `!= '0'` one is the strange one.

    `x-1` retries as `x-1, x-2, …` because the `-1` is stripped first. But `x-01`
    keeps its suffix and becomes `x-01-1`, because a leading zero means ij1 does not
    read the group as one of its own counters — someone's filename, not a previous
    uniquifying pass. Without that clause `x-01` would collapse to `x-1`, silently
    renaming a file the user named.
    """
    for name in ("x-1", "x-01", "x-1-1"):
        WindowManager.set_current_image(
            ImagePlus.from_array(name, np.zeros((2, 2), np.uint16)))
    assert WindowManager.make_unique_name("x-1") == "x-2", "the -1 is stripped"
    assert WindowManager.make_unique_name("x-01") == "x-01-1", "a leading zero is not"
    # And the dash has to be within three characters of the end (`:375`), so a longer
    # group is part of the name: `-1234` stays.
    WindowManager.set_current_image(
        ImagePlus.from_array("y-1234", np.zeros((2, 2), np.uint16)))
    assert WindowManager.make_unique_name("y-1234") == "y-1234-1"


def test_an_unshown_image_does_not_make_a_name_taken():
    """`isDuplicateName` walks the **window** list (`WindowManager.java:328-339`).

    So building a projection without showing it leaves the name free, which is why
    `Z Project...` can produce `MAX_t.tif` twice when neither was displayed.
    """
    stack(show=False)
    image_plus.show_listener = lambda i: "win"     # shows nothing, registers nothing
    first = project("Max Intensity").proj_image.title
    WindowManager.set_current_image(WindowManager.images[0])
    second = project("Max Intensity").proj_image.title
    assert first == second == "MAX_t.tif"


def test_both_hyperstack_shapes_now_project_rather_than_refusing():
    """Two shapes, one arm — and it used to be one raise, and before that two.

    `buildControlDialog` adds the `All time frames` checkbox only when **both**
    `nFrames>1` and `nSlices>1` (`:298`), so 2c x 3z x 2t builds one and
    2c x 3z x 1t does not. Until #40 that difference decided *which* absence you met:
    the multi-frame shape raised in `GenericDialog.add_checkbox` before the lock, and
    the single-frame one got as far as the projection. #40 built the checkbox, so both
    shapes reached `doHyperStackProjection` and stopped there —
    [#368](https://github.com/aseeber/PyFiji/issues/368) built *that*, for a row in
    another submenu, so both shapes now project.

    Kept as two cases rather than collapsed to one, because the branch in `:298` is
    still live and a regression that reads a checkbox the dialog never added would
    show up here as an off-by-one in the *numeric* queue rather than as an error. The
    **shapes of the two answers are the difference**: `:443` is
    `setDimensions(channels, 1, frames)`, so the z axis collapses and the t axis does
    not.
    """
    hyperstack(nC=2, nZ=3, nT=2)
    p = project("Max Intensity", start=1, stop=3)
    assert p.proj_image is not None
    # **One frame, not two**, and the checkbox is why: a macro ticks it by its bare key
    # being present, so an options string without `all` reads `false` (`:175-176`) and
    # `:419-420` collapses the frame range to `imp.getFrame()`. The dialog a person sees
    # has it ticked; the scripted default is the other arm.
    assert p.proj_image.dimensions()[2:] == (2, 1, 1)
    assert p.proj_image.composite is True                     # `:445`, channels > 1

    WindowManager.reset()
    hyperstack(nC=2, nZ=3, nT=2)
    macro.set_options("start=1 stop=3 projection=[Max Intensity] all")
    p = zp.ZProjector()
    p.run("")
    assert p.proj_image.dimensions()[2:] == (2, 1, 2)
    # `:450-451` — more than one frame survives, so the window would need its own axis.
    assert p.proj_image.open_as_hyperstack is True

    WindowManager.reset()
    hyperstack(nC=2, nZ=3, nT=1)
    p = project("Max Intensity", start=1, stop=3)
    assert p.proj_image.dimensions()[2:] == (2, 1, 1)
    assert p.proj_image.open_as_hyperstack is False


def test_the_all_time_frames_checkbox_is_read_where_ij1_reads_it():
    """`:175-176` — and it is the first time a *command* reads a checkbox at all.

    The read is conditional on the same test the dialog built it under, so the
    positional queues stay aligned. Driven through the macro branch, where a checkbox
    is ticked by its **bare key being present** (`isMatch`) and not by `all=true`:
    `all` here is `Macro.trimKey("All time frames")`.
    """
    hyperstack(nC=2, nZ=3, nT=2)
    p = zp.ZProjector()
    p.imp = WindowManager.current_image
    # `is_hyperstack` is set by `setDefaultBounds` (`:217`), not by `setImage` — and
    # `buildControlDialog` gates the checkbox on it, so a test that only set the image
    # would get a dialog with no checkbox and prove nothing.
    p.set_default_bounds()
    assert p.is_hyperstack is True
    gd = p.build_control_dialog(1, 3)
    assert [c.kind for c in gd.cells if c.kind == "Checkbox"] == ["Checkbox"]

    def read_back(options):
        macro.set_options(options)
        d = p.build_control_dialog(1, 3)
        d.show_dialog()                  # the non-showing branch: no widget anywhere
        d.get_next_number()
        d.get_next_number()
        d.get_next_choice_index()
        return d.get_next_boolean()

    assert read_back("start=1 stop=3 projection=[Max Intensity] all") is True
    assert read_back("start=1 stop=3 projection=[Max Intensity]") is False
    # And the trap, pinned: **both** `=` spellings come back clear, because the lookup
    # is for `all` followed by a *space* and `all=` is neither. So `all=true` reads as
    # the opposite of what it says — which is why omitting the key is the only way to
    # mean False, and why a hand-written option string is a hazard here.
    assert read_back("start=1 stop=3 projection=[Max Intensity] all=true") is False
    assert read_back("start=1 stop=3 projection=[Max Intensity] all=false") is False
    # The bare key ticks even as the *last* option, and only because
    # `Macro.getOptions` pads with a space (`Macro.java:90`) — `all ` could not
    # otherwise match a string ending in `all`.
    assert read_back("projection=[Max Intensity] start=1 stop=3 all") is True


def test_the_teams_own_folder_imported_whole_projects_channel_by_channel():
    """#38 recorded this as reachable; here is the shape, asserted.

    17 z x 4 channels x 1 frame is what the fixture folder is without a channel filter,
    and `is_hyperstack` is true for it — so `Z Project...` on it took the arm #38 named
    and #368 built. Four projections of 17 planes each, reassembled as four channels.

    **The stop slice is 17 and not 68**, which is the whole trap of this arm: the two
    numbers the dialog carries are *z* indices for a hyperstack (`setDefaultBounds`,
    `:222-227`) and *stack* indices for anything else, and `:435-436` multiplies them up.
    A caller passing the stack size here indexes past the end of the stack — which is
    what ij1 does too, and is why `setDefaultBounds` and not `setImage` is what `run2`
    calls.
    """
    imp = hyperstack(nC=4, nZ=17, nT=1, title="all_channels")
    assert imp.is_hyperstack() is True
    p = project("Max Intensity", start=1, stop=17)
    assert p.proj_image.dimensions()[2:] == (4, 1, 1)
    assert p.proj_image.composite is True
    # The channels stay apart: channel 1's projection is the max over channel 1's own 17
    # planes and nothing else, which is the claim `increment = channels` (`:429`) makes.
    source = imp.planes.array
    for c in range(4):
        assert np.array_equal(p.proj_image.plane(c + 1, 1, 1), source[0, :, c].max(axis=0))


def test_an_all_channel_stack_is_not_treated_as_a_hyperstack():
    """`simpleComposite`, `:218-220` — `channels==stackSize` turns `isHyperstack` off.

    So a 3-channel single-slice image projects as a plain stack of three. Which is
    exactly the case that would otherwise hit the raise above, and the branch that
    makes `set_default_bounds` more than two assignments.
    """
    imp = stack()
    imp.set_dimensions(3, 1, 1)
    p = zp.ZProjector()
    p.imp = imp
    p.set_default_bounds()
    assert p.simple_composite is True
    assert p.is_hyperstack is False
    assert (p.start_slice, p.stop_slice) == (1, 3)


def test_an_rgb_stack_raises_rather_than_projecting_its_bytes():
    """`:309-312` — 24-bit takes `doRGBProjection`, a different algorithm entirely."""
    from pyfiji.ij1.image_plus import COLOR_RGB
    imp = ImagePlus.from_array("rgb", np.zeros((3, 2, 2), np.uint8))
    imp.image_type = COLOR_RGB
    imp.set_dimensions(1, 3, 1)
    WindowManager.set_current_image(imp)
    with pytest.raises(NotTranscribed, match="doRGBProjection"):
        project("Max Intensity")


def test_a_float_stacks_average_raises_because_it_is_a_fourth_precision_regime():
    """`:313-316` — `doAverageFloatProjection` accumulates in **double** and skips NaN.

    Only AVG diverts; the same float stack's MAX goes through the ordinary path, which
    is what makes this a branch on the *method* and not on the type.
    """
    stack(np.zeros((3, 2, 2), np.float32), title="f32")
    with pytest.raises(NotTranscribed, match="doAverageFloatProjection"):
        project("Average Intensity")
    WindowManager.reset()
    stack(np.arange(12, dtype=np.float32).reshape(3, 2, 2), title="f32")
    assert project("Max Intensity").proj_image.plane().ravel().tolist() \
        == [8.0, 9.0, 10.0, 11.0]


def test_an_inverting_lut_asks_the_user_first_and_both_answers_are_the_rows():
    """`:150-153` — `IJ.showMessageWithCancel`, and **both sides of its answer**.

    This raised `NotTranscribed` until [#194](https://github.com/aseeber/PyFiji/issues/194).
    The call is four lines over a `GenericDialog`
    ([#167](https://github.com/aseeber/PyFiji/issues/167)) and was never a mechanism, so
    what the check is *worth* is the thing left to test: OK and the projection runs to
    completion, Cancel and `:152` returns out of `run2` before `setDefaultBounds`. That is
    a `return`, not a skipped warning, and nothing but a spy can tell the two apart — the
    warning has no other observable.

    **Driven through the row**, because the arms differ by what the *command* does rather
    than by what the dialog answers, and the OK arm is asserted on projected pixels so an
    early return would fail it. `docs/wayfinder/message-box.tsv`'s `ZProjection box` row is
    the measured half of the same claim; the `ZProjection message label` row beside it is
    the windowed arm, which is still refused and is asserted in
    `tests/test_plugin_filter_runner.py` where all three of ij1's messages are compared.
    """
    from pyfiji.ij1 import lut

    # The control first, on its own stack, because the arm under test replaces the current
    # image and `:150-153` gates the *warning* and nothing else: an OK has to leave the
    # pixels exactly where an ordinary LUT leaves them.
    stack()
    plain = project("Max Intensity").proj_image.plane().ravel().tolist()

    def inverting_stack():
        """A fresh one per arm. The OK arm *shows* its projection, and `stack`'s show
        listener makes that the current image — so a second run would project a
        single-slice image with an ordinary LUT and never reach `:150` at all."""
        imp = stack()
        # `:150` reads `getProcessor().isInvertedLut()`, so the palette that decides
        # this is the **front processor's** and not channel 1's — #52 separated the two,
        # and this used to assign `imp.luts[0]`.
        imp.color_model = lut.inverting()
        assert imp.color_model.is_inverted(), "the branch under test is reached at all"

    asked = []
    real = IJ.show_message_with_cancel

    def answer(ok):
        def spy(title, message):
            asked.append((title, message))
            return ok
        return spy

    inverting_stack()
    IJ.show_message_with_cancel = answer(True)                  # `:151` false
    try:
        projected = project("Max Intensity")
    finally:
        IJ.show_message_with_cancel = real
    assert projected.proj_image is not None, "the row proceeds, which is what OK means"
    assert projected.proj_image.plane().ravel().tolist() == plain

    inverting_stack()
    IJ.show_message_with_cancel = answer(False)                 # `:151` true, `:152` returns
    try:
        cancelled = project("Max Intensity")
    finally:
        IJ.show_message_with_cancel = real
    assert cancelled.proj_image is None, "`:152` is a return out of run2"

    # The title is ij1's own and is **neither** the row's label nor the `"Z Project"` this
    # method's `IJ.error` uses eight lines up. Both asks, so a spy that saw one right title
    # and one wrong one cannot pass.
    assert asked == [("ZProjection", zp.LUT_MESSAGE)] * 2

    # Two newlines, which is what sends the dialog to `ij.gui.MultiLineLabel` and is the
    # whole of what this row still owes. #194 was raised calling this message single-line.
    assert zp.LUT_MESSAGE.count("\n") == 2


def test_an_out_of_range_method_falls_back_to_average():
    """`:307-308` — `if (method<AVG || method>MEDIAN) method = AVG`.

    Reachable through the preference: a hand-edited `.zproject.method=9` would
    otherwise index past `TITLE_PREFIXES` and `RAY_FUNCTIONS`.
    """
    stack()
    p = zp.ZProjector()
    p.imp = WindowManager.current_image
    p.method = 9
    p.set_default_bounds()
    p.do_projection()
    assert p.method == zp.AVG_METHOD
    assert p.proj_image.title == "AVG_t.tif"


def test_the_status_line_counts_slices_the_way_ij1_writes_it():
    """`:352` — `"ZProjection " + color + ": " + n + "/" + stopSlice`.

    The space before the colon is the empty `color` field, and it is on screen. The
    progress reaches exactly 1.0 on the last slice, which is why `doProjection` needs
    no final `showProgress(1,1)` for this path where the median one does.
    """
    stack()
    IJ.statuses.clear()
    IJ.progress.clear()
    project("Max Intensity")
    assert "ZProjection : 1/3" in IJ.statuses
    assert "ZProjection : 3/3" in IJ.statuses
    # `showProgress(n-start, stop-start)` is `(2,2)` on the last of three slices, and
    # `ProgressBar.show(int,int)` is `(abs(current)+1)/abs(final)` — so the last
    # report is 3/2, not 1.0. ij1's own arithmetic: anything >= 1 erases the bar
    # (`progress_bar.show`), so overshooting is how the +1 form finishes.
    assert IJ.progress[-1] >= 1.0
    assert IJ.progress[0] == pytest.approx(0.5), "(0+1)/2 on the first slice"


def test_a_one_slice_range_erases_the_bar_rather_than_dividing_by_zero():
    """`ProgressBar.java:123-124` — `if (finalIndex == 0) progress = -1`.

    `start == stop` makes `showProgress(0, 0)`, which is an ordinary thing for a user
    to ask for and which raised `ZeroDivisionError` in `ij.show_progress_index` until
    #39 reached it. `-1` is `progress_bar.show`'s finished state, so the bar is erased
    rather than filled.
    """
    stack()
    IJ.progress.clear()
    p = project("Max Intensity", start=2, stop=2)
    assert p.proj_image.plane().ravel().tolist() == [3, 9, 4, 4]
    assert IJ.progress == [-1.0]


def test_the_median_reports_progress_around_the_sort_not_per_row():
    """`:630-632` — `inc = max(height/30, 1)`, so about thirty updates.

    PyFiji does the sort in one call, so the row loop is emitted around it rather than
    inside it. The count is what is observable and the count is reproduced; said out
    loud because a reader will look for the row loop and not find one.
    """
    stack()
    IJ.progress.clear()
    project("Median")
    assert len(IJ.progress) >= 2
    assert IJ.progress[-1] >= 1.0, "showProgress(1,1) is 2.0 — see the note above"


# ---------------------------------------------------------------------------
# The menu rows — against Fiji's own measured submenu
# ---------------------------------------------------------------------------

MEASURED = [tuple(line.split("\t")) for line in
            (pathlib.Path(__file__).resolve().parent.parent
             / "docs" / "wayfinder" / "stacks-menu.tsv")
            .read_text(encoding="utf-8").splitlines()[1:]]


def test_the_stacks_submenu_has_fijis_twenty_seven_rows_in_fijis_order(app):
    """`docs/wayfinder/stacks-menu.tsv`, measured from the running Fiji (#36), against a
    `MainWindow` built on this desktop's install.

    27 where `IJ_Props.txt` has 17: the seventeen, then two submenus ij1 adds in code
    (`Menus.java:178-179`), then a separator and seven rows **Fiji** installs. ADR
    0005 makes Fiji's window the target, so 27 is the number.

    Fiji's eight are a separator, six rows out of five different plugin jars and the
    `View5D` submenu out of `plugins/View5D_-2.5.0.jar`, so a bare tree has nineteen — ADR
    0017 §4. (This sentence named two jars until #236 read the install's manifest and
    counted five; the test below is where that attribution is asserted rather than typed.)

    **This docstring used to end by calling itself "a measurement rather than a table
    asserting itself", and for exactly the eight rows it names that was backwards.**
    [#197](https://github.com/aseeber/PyFiji/issues/197) measured it: 19 of the 27
    comparisons were real, and mutating TSV rows 20-27 left the test green because
    `fiji_rows.install` had replayed those eight out of the file being compared against.
    Rows 1-19 turned it red. Since [#236](https://github.com/aseeber/PyFiji/issues/236) the
    eight come from the install's own jars through `install_jar_plugins`, so all 27 are a
    comparison and mutating any of them is red.

    A row's label no longer carries its accelerator, so the comparison is against the
    label Fiji renders and the shortcut is asserted separately below.
    """
    fiji_rows.needs_install()
    fiji_rows.build()
    live, want = fiji_rows.against_the_install("Image > Stacks")
    assert live == want
    assert len(fiji_rows.measured("Image > Stacks")) == 27
    # And row by row against the second reading of the same file, which carries the kind
    # column — so a separator is asserted as a separator rather than as the string `"-"`.
    for (idx, kind, label, _shortcut, _key, _value), row in zip(MEASURED, live):
        if kind == "separator":
            assert row == "-", idx
            continue
        assert row == label, f"row {idx}: {row!r} != {label!r}"


def test_the_three_bracket_rows_and_only_one_of_them_loses_its_bracket():
    """The parser reproduces all three from `addPluginItem`'s rule, with no
    special case.

    `Orthogonal Views[H]` → `H` is a letter, so the code parses, the bracket is
    stripped and the uppercase means Ctrl+Shift. `[>]` and `[/]` are not letters, so
    `convertShortcutToCode` returns 0 and the bracket **stays in the label**
    (`:529-537`). A uniform strip would render two rows wrong, and the measurement is
    what says which two.
    """
    rows = {i.label: i for i in menus.find_menu("Image > Stacks").items}
    ortho = rows["Orthogonal Views"]
    assert (ortho.shortcut, ortho.shift) == (72, True), "H, uppercase, so Ctrl+Shift+H"
    for label in ("Next Slice [>]", "Previous Slice [<]"):
        assert rows[label].shortcut == 0, "not a letter, so the bracket stays in the label"
    assert "Reslice [/]..." in rows, "no trailing ] at all, so no bracket handling"


def test_the_submenu_prefix_is_derived_and_the_underscore_is_load_bearing():
    """`addSubMenu`, `Menus.java:469-473` — lowercase, truncate at the first *space*.

    `Image ▸ Stacks ▸ Tools_` reads `tools_01`-`tools_12` and `Analyze ▸ Tools` reads
    `tools01`-`tools09`. Two different submenus off one apparent prefix, and stripping
    the underscore would put nine analysis rows inside `Image ▸ Stacks`.
    """
    assert menus.submenu_key("Stacks") == "stacks"
    assert menus.submenu_key("Tools_") == "tools_"
    assert menus.submenu_key("Tools") == "tools"
    assert menus.submenu_key("Lookup Tables") == "lookup"
    # `index>0` and not `>=0` (`:472`), so a **leading** space is kept rather than
    # truncating the key to nothing. Contrived as a submenu name and it is ij1's rule,
    # and it is the only thing that separates the two comparisons.
    assert menus.submenu_key(" Tools") == " tools"
    tools = [lab for lab, _t, _s, _c in menus.props_rows("Tools_")]
    assert tools[0] == "Combine..." and len(tools) == 12
    assert "Save XY Coordinates..." not in tools, "that is Analyze ▸ Tools"


def test_the_props_loop_stops_at_the_first_missing_index():
    """`:477-478`. `IJ_Props.txt` numbers without gaps and a gap truncates."""
    assert len(menus.props_rows("Stacks")) == 17
    assert menus.props_rows("Nosuchmenu") == []


def test_the_bare_dash_row_is_a_separator():
    """`stacks06` is `-`, caught by `addSubMenu` itself (`:481-482`).

    Two spellings exist and both are handled: a bare `-` here and a quoted `"-"` in
    `addPluginItem` (`:518-522`), which is the form a `plugin<NN>` row uses.
    """
    assert menus.props_rows("Stacks")[5] == ("-", "", False, "")
    assert menus.parse_plugin_item('"-"') == ("-", "", False, "")


def test_z_project_is_the_one_row_with_no_argument():
    """`stacks12` is a bare class name; sixteen of the seventeen carry one or none."""
    commands = menus.props_commands("Stacks")
    assert commands["Z Project..."] == "ij.plugin.ZProjector"
    assert commands["Add Slice"] == 'ij.plugin.StackEditor("add")'
    assert executer.COMMANDS["Z Project..."] == (zp.ZProjector, "")


def test_every_props_row_answers_a_click_and_names_a_class_when_it_cannot_run():
    """The decision this ticket made: named refusal, not silence and not ten modules.

    `Executer.run` silently ignores an unknown label, so a registered-but-unbuilt row
    is the only way a click can *say* anything. #15 refused silence for exactly this
    reason.

    **The specimen was `Add Slice` until
    [#388](https://github.com/aseeber/PyFiji/issues/388) built it, and `Images to Stack`
    until [#337](https://github.com/aseeber/PyFiji/issues/337) built that**, and both
    substitutions are the property working rather than a repair: this assertion is about
    `NotBuilt` still answering *some* row of this submenu, and the specimen is whichever row
    has not been built yet. Two moves in two tickets is what a submenu being worked through
    looks like, and the day the last one goes this assertion has no specimen left — which is
    the Destination, and is when this test should be deleted rather than re-pointed.

    **And `Make Montage...` until [#374](https://github.com/aseeber/PyFiji/issues/374) built
    that** — a third substitution in three tickets, which is where the docstring above stopped
    being a prediction and became a treadmill. So the rule for picking the specimen changed with
    it: *take the row that will be last*, not the one nearest the row that just went.

    ~~*`Plot Z-axis Profile` is that row*~~ until
    [#409](https://github.com/aseeber/PyFiji/issues/409), **and the way it stopped being that
    row is the correction worth keeping.** It was chosen for `ij.gui.Plot` — 4,440 lines its
    `:105` constructs — on the reading that the other four needed "only transcription or a
    mechanism already named". That reading was of the *last* statement rather than of the
    first one that stops: `getZAxisProfile:252` is `analyzer.saveResults(stats, roi)`, whose
    first line reaches `ResultsTable.setDefaultHeadings`, and the row is a `NeedsMechanism` on
    that name three methods above the plot. **A distance measured to the wrong statement is
    not a distance**, and the rule the docstring above states survives it unchanged: pick for
    distance, but read the class to the first refusal rather than to the deepest one.

    ~~*`Orthogonal Views` is the row now*~~ until
    [#375](https://github.com/aseeber/PyFiji/issues/375), **and it is the last one: this
    submenu has no `NotBuilt` row left.** That is the outcome the paragraphs above kept
    predicting — *"the day the last one goes this assertion has no specimen left"* — so the
    specimen assertion is gone rather than re-pointed, and what stands in its place is the
    claim it was a proxy for.

    `Image ▸ Stacks` is where `executer.NotBuilt` was invented (#39, for 26 of 27 rows), so
    it is the submenu whose emptying means the most: every row of it now runs or names a
    mechanism, and **no row of it names a class**. The five that still refuse are five
    different mechanisms, which is a backlog and not a silence.

    The loop above is the half that never moved: **every** row of the submenu answers a
    click, whichever outcome it answers with.
    """
    for label in menus.props_commands("Stacks"):
        assert label in executer.COMMANDS, label
    # The replacement for the specimen, and it is the stronger claim in both directions: a
    # row that fell back to `NotBuilt` would fail here, and so would a row that stopped being
    # registered at all (the loop above).
    not_built = sorted(label for label in menus.props_commands("Stacks")
                       if executer.COMMANDS[label][0].__name__ == "NotBuilt")
    assert not_built == [], not_built
    # `Orthogonal Views` is where the last `NotBuilt` went, and **it stopped refusing at all
    # at [#614](https://github.com/aseeber/PyFiji/issues/614)**. This used to assert that a
    # click raised `NotTranscribed` matching `a listener registry`; the row runs now and the
    # mechanism is retired, so the assertion is the other way round. The claim it was making
    # — that the label answers a click with something other than its own class — is the one
    # above (`not_built == []`), and what is added here is that this submenu's last
    # `NeedsMechanism` left too: `ij.plugin.Orthogonal_Views` is 1,033 lines whose product is
    # windows rather than pixels, and `run:110` registered the object with eight registries
    # six of which were `java.awt`'s.
    assert executer.COMMANDS["Orthogonal Views"][0] is orthogonal_views.Orthogonal_Views
    assert executer.is_built(executer.COMMANDS["Orthogonal Views"][0], "Orthogonal Views")
    # And the row that stopped being the specimen, so the substitution is asserted rather
    # than only narrated: it answers a click too, with a mechanism and not with its class.
    #
    # **It answers with `ij.gui.Plot` again as of
    # [#508](https://github.com/aseeber/PyFiji/issues/508)**, which built
    # `ResultsTable.setDefaultHeadings` and let both profile loops run to the end. So the
    # paragraph above — *a distance measured to the wrong statement is not a distance* —
    # keeps its correction and loses its example: #409's reading of the *first* refusal was
    # right, the first refusal has been paid, and the row is back on the 4,440-line class it
    # was originally picked for. The rule survives both ways round, which is more than it had
    # when this comment was written.
    #
    # ~~`with pytest.raises(NotTranscribed, match=r"ij\.gui\.Plot")`~~ — **it runs**, as of
    # [#587](https://github.com/aseeber/PyFiji/issues/587), so what is asserted is that it is
    # not in the mechanism queue either. The row this file picked as its *furthest* specimen
    # in #39's submenu is the one that has now been paid three times over, and the whole
    # arc is the test's own rule read at full length: a distance to a class is not a
    # distance, and a distance to the first refusing statement is one measurement per
    # ticket rather than a prediction.
    #
    # ~~**One row of this submenu is left in the queue**~~, as of
    # [#596](https://github.com/aseeber/PyFiji/issues/596), which ran `Measure Stack...` off
    # `ij.macro.Interpreter`. Five when #409 wrote the paragraph, two after #587, one after
    # #596 — and **none** as of [#614](https://github.com/aseeber/PyFiji/issues/614), which
    # ran `Orthogonal Views`.
    #
    # The clause that paragraph said to keep when it emptied is the one left standing: *a
    # submenu with no refusing row must answer `[]` here, not go unasserted.* So
    # `Image ▸ Stacks` is the second submenu in this tree with nothing in either bucket —
    # no `NotBuilt` and no `NeedsMechanism` — which is #39's own submenu, the one that
    # bucket was invented for over 26 of its 27 rows.
    outcome, _detail = executer.COMMANDS["Plot Z-axis Profile"]
    assert outcome.__name__ not in ("NotBuilt", "NeedsMechanism")
    queued = sorted(label for label in menus.props_commands("Stacks")
                    if executer.COMMANDS[label][0] is executer.NeedsMechanism)
    assert queued == [], queued


def test_the_animator_rows_keep_their_own_registration_rather_than_a_refusal():
    """Registered last and only into gaps, so the better message wins.

    (~~*"`Set Slice...` names the unbuilt branch of `Animator.run`; `NotBuilt` could only
    name the class. Two of the six actually run"*~~ until
    [#303](https://github.com/aseeber/PyFiji/issues/303), which built the other four.) The
    registration order is what this asserts and it still matters for the same reason: the
    gap table would have filed all six under `NotBuilt`, which names a class, and the
    module's own entry names the method — so the rule *"only into gaps"* is what let a
    per-argument answer outrank a per-class one while four of the six were still unbuilt.
    """
    factory, arg = executer.COMMANDS["Set Slice..."]
    from pyfiji.ij1.animator import Animator
    assert (factory, arg) == (Animator, "set")
    assert executer.COMMANDS["Next Slice [>]"][0] is Animator


def test_fijis_own_rows_name_the_class_the_jar_declares_rather_than_staying_silent(app):
    """**This test used to assert the opposite, and the replay is what made it true.**

    Until [#236](https://github.com/aseeber/PyFiji/issues/236) it read *"Fiji's seven
    `Image ▸ Stacks` rows have no props value, so there is no class to name and inventing
    one would be worse than silence"*, and asserted `label not in executer.COMMANDS` for
    six of them. That was a property of `fiji_rows.install`, which appended a label and
    wrote a command-table entry only where the *measurement* had one — and the measurement's
    `entry` column is empty for all six.

    The install has an entry for every one of them, out of `Stack_Manipulation-2.1.2.jar`'s
    own `plugins.config`, so `install_jar_plugins` registers them and `register_menu_rows`
    files them under `NotIj1` — ADR 0018's third class, the entry's namespace and not the
    fact that a jar produced the row. So the silence was the replay's, not Fiji's, and what
    is asserted now is the refusal that names both the class and the jar it came from.

    **The jar in the message is read off the install's own manifest, not typed here.** That
    is what caught the sentence one test up: it had said for two years that these rows come
    from `Stack_Manipulation-2.1.2.jar` and `View5D_-2.5.0.jar`, and they come from **five**
    jars — `Radial Reslice` and `Dynamic Reslice` out of `Fiji_Plugins-3.1.3.jar`,
    `Reslice Z` out of `VIB_-3.0.4.jar`, and one each from `Series_Labeler-2.0.1.jar` and
    `Time_Stamper-2.1.0.jar`. Nothing could have contradicted it while the rows were
    replayed, because a replayed row names no jar at all.
    """
    fiji_rows.needs_install()
    fiji_rows.build()
    rows = menus.menu_rows("Image > Stacks")
    supplier = fiji_rows.suppliers("Image > Stacks")
    for label in ("Radial Reslice", "Dynamic Reslice", "Series Labeler",
                  "Kalman Stack Filter", "Time Stamper", "Reslice Z"):
        assert label in rows
        assert executer.COMMANDS[label][0] is executer.NotIj1, label
        with pytest.raises(NotTranscribed, match=re.escape(supplier[label])):
            executer.run(label)
    assert len(set(supplier.values())) == 5, sorted(set(supplier.values()))


def test_the_nested_submenus_carry_their_own_props_rows():
    """`Menus.java:177-178` — `Animation ` and `Tools `, with the trailing space.

    The space comes from `name.replace('_', ' ')` (`:471`), which is the mechanism
    producing exactly the load-bearing trailing space `ij1/menus.py`'s docstring warns
    about rather than a typo.
    """
    assert menus.menu_rows("Image > Stacks > Animation ") == [
        "Start Animation [\\]", "Stop Animation", "Animation Options..."]
    # The prefix is derived from the name `getMenu` was asked for, underscore and all —
    # `Image>Stacks>Animation_` at `Menus.java:178` — while the title on screen is
    # `name.replace('_', ' ')`. So the cache key keeps the underscore and the row does not.
    assert menus.submenu_key("Animation_") == "animation_"
    assert len(menus.menu_rows("Image > Stacks > Tools ")) == 12
    # `View5D` is a Fiji plugin's own submenu, so it is absent rather than hollow: the
    # `(contents)` placeholder is gone with the table that produced it (#68).
    assert menus.find_menu("Image > Stacks > View5D") is None
