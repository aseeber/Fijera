"""The image data model: dimensions, the index arithmetic, the display range.

ADR 0007 makes two claims that would be expensive to be wrong about, and both are
asserted here rather than believed: that ij1's `getStackIndex` really is a C-order
flat index into (nT, nZ, nC), and that a non-composite display-range set really
does reach every channel the way ij1's single-processor storage does.
"""
import numpy as np
import pytest

from pyfiji.ij1 import prefs
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import (
    COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32,
    ArrayPlanes, FilePlanes, ImagePlus, title_bar, type_for_dtype,
)
from pyfiji.ij1.lut import Lut, grayscale, inverting


@pytest.fixture(autouse=True)
def clean_prefs():
    """Every session-scoped setting back to its default, both ways round: these
    live in a module-level dict, so one test leaking would silently change
    another's display range."""
    prefs.reset()
    yield
    prefs.reset()


def stack(nT=1, nZ=1, nC=1, h=4, w=5, dtype=np.uint16):
    """A 5-D stack whose every plane is filled with its own one-based stack
    index, so a wrong index is visible in the pixels rather than only in a
    number."""
    img = ImagePlus.from_array("s", np.zeros((nT, nZ, nC, h, w), dtype))
    for t in range(1, nT + 1):
        for z in range(1, nZ + 1):
            for c in range(1, nC + 1):
                n = img.stack_index(c, z, t)
                img.planes.array[t - 1, z - 1, c - 1] = n
    return img


# -- the window title (unchanged behaviour, kept under test) ----------------

def test_no_suffix_at_100_percent():
    assert title_bar("cam0_green.tif", 1.0) == "cam0_green.tif"


def test_integral_percentages_get_no_decimal():
    assert title_bar("a.tif", 0.5) == "a.tif (50%)"
    assert title_bar("a.tif", 2.0) == "a.tif (200%)"
    assert title_bar("a.tif", 32) == "a.tif (3200%)"


def test_fractional_percentages_below_100_get_one_decimal():
    assert title_bar("a.tif", 1 / 3) == "a.tif (33.3%)"
    assert title_bar("a.tif", 1 / 72) == "a.tif (1.4%)"


def test_above_100_never_gets_a_decimal_even_when_fractional():
    """`digits = 0 if percent > 100 or integral` — the >100 clause wins, so 150%
    prints bare even though 1.5 is not an integer."""
    assert title_bar("a.tif", 1.5) == "a.tif (150%)"


# -- the index arithmetic, against ij1's own formula ------------------------

def ij1_stack_index(c, z, t, nC, nZ, nT):
    """ImagePlus.getStackIndex, ImagePlus.java:1916-1924, copied verbatim:

        return (frame-1)*nChannels*nSlices + (slice-1)*nChannels + channel;

    Written out here *only* so the derived version can be checked against it.
    Production code does not carry this formula, which is the point of ADR 0007.
    """
    c = min(max(c, 1), nC)
    z = min(max(z, 1), nZ)
    t = min(max(t, 1), nT)
    return (t - 1) * nC * nZ + (z - 1) * nC + c


@pytest.mark.parametrize("nT,nZ,nC", [
    (1, 1, 1), (1, 17, 1), (1, 1, 4), (3, 1, 1),
    (1, 17, 4), (5, 7, 3), (2, 3, 4), (4, 1, 6),
])
def test_derived_stack_index_equals_ij1s_formula_everywhere(nT, nZ, nC):
    """The whole load-bearing claim of the canonical (T,Z,C,Y,X) order. A single
    shape would pass by luck — (1,1,1) makes every formula agree — so this sweeps
    every position of eight shapes including three degenerate ones."""
    img = ImagePlus.from_array("s", np.zeros((nT, nZ, nC, 2, 2), np.uint16))
    for t in range(1, nT + 1):
        for z in range(1, nZ + 1):
            for c in range(1, nC + 1):
                assert img.stack_index(c, z, t) == \
                    ij1_stack_index(c, z, t, nC, nZ, nT)


def test_stack_index_covers_1_to_stack_size_exactly_once():
    """A bijection, not merely agreement: a formula can match ij1's and still
    collide if the shape it indexes into is wrong."""
    img = stack(nT=3, nZ=5, nC=2)
    seen = [img.stack_index(c, z, t)
            for t in range(1, 4) for z in range(1, 6) for c in range(1, 3)]
    assert sorted(seen) == list(range(1, 31))


def test_stack_index_clamps_rather_than_raising():
    """ImagePlus.java:1917-1922 pulls each coordinate into range silently, so an
    out-of-range channel is the first plane and not an error."""
    img = stack(nZ=3)
    assert img.stack_index(99, 2, 99) == img.stack_index(1, 2, 1)
    assert img.stack_index(0, 0, 0) == 1


def test_position_from_index_raises_where_stack_index_clamped():
    """The asymmetry is ij1's: convertIndexToPosition throws
    (ImagePlus.java:1949-1950) where getStackIndex clamps."""
    img = stack(nZ=3)
    assert img.position_from_index(2) == (1, 2, 1)
    with pytest.raises(ValueError):
        img.position_from_index(0)
    with pytest.raises(ValueError):
        img.position_from_index(4)


def test_index_and_position_round_trip():
    img = stack(nT=2, nZ=3, nC=4)
    for n in range(1, img.stack_size() + 1):
        assert img.stack_index(*img.position_from_index(n)) == n


def test_the_plane_reached_is_the_plane_indexed():
    """Pixels rather than arithmetic: each plane holds its own stack index."""
    img = stack(nT=2, nZ=3, nC=4)
    for n in range(1, 25):
        c, z, t = img.position_from_index(n)
        assert img.plane(c, z, t)[0, 0] == n


# -- dimensions -------------------------------------------------------------

def test_dimensions_order_is_ij1s_w_h_c_z_t():
    img = ImagePlus.from_array("s", np.zeros((7, 5, 3, 11, 13), np.uint16))
    assert img.dimensions() == (13, 11, 3, 5, 7)


def test_n_dimensions_counts_only_axes_longer_than_one():
    """ImagePlus.java:1301-1308 — so a 5-D array can be a 2-D image."""
    assert ImagePlus.from_array("s", np.zeros((1, 1, 1, 4, 4),
                                             np.uint16)).n_dimensions() == 2
    assert ImagePlus.from_array("s", np.zeros((1, 17, 1, 4, 4),
                                             np.uint16)).n_dimensions() == 3
    assert ImagePlus.from_array("s", np.zeros((1, 17, 4, 4, 4),
                                             np.uint16)).n_dimensions() == 4
    assert ImagePlus.from_array("s", np.zeros((5, 17, 4, 4, 4),
                                             np.uint16)).n_dimensions() == 5


def test_is_hyperstack_is_more_than_three_dimensions():
    assert not ImagePlus.from_array("s", np.zeros((1, 17, 1, 4, 4),
                                                 np.uint16)).is_hyperstack()
    assert ImagePlus.from_array("s", np.zeros((1, 17, 2, 4, 4),
                                              np.uint16)).is_hyperstack()


def test_a_bare_3d_array_becomes_a_z_stack_not_a_time_series():
    """ij1's own rule for an unlabelled stack: nSlices=stackSize, nChannels=1,
    nFrames=1 (ImagePlus.java:1358-1362)."""
    img = ImagePlus.from_array("s", np.zeros((17, 4, 5), np.uint16))
    assert img.dimensions() == (5, 4, 1, 17, 1)


def test_the_shape_cannot_contradict_the_stack_size():
    """The reason ADR 0007 exists, stated as an absence: ij1 needs
    verifyDimensions because c*z*t can disagree with stackSize. Here the shape is
    the source's own, so there is no repair path to test — only the invariant."""
    img = stack(nT=2, nZ=3, nC=4)
    assert img.stack_size() == 24 == img.planes.shape[0] * img.planes.shape[1] \
        * img.planes.shape[2]
    assert not hasattr(img, "verify_dimensions")


# -- image type and bit depth ----------------------------------------------

def test_uint8_cannot_distinguish_gray8_from_color_256():
    """The reason an explicit type tag exists beside the dtype."""
    assert type_for_dtype(np.uint8) == GRAY8
    img = ImagePlus.from_array("s", np.zeros((4, 4), np.uint8),
                               image_type=COLOR_256)
    assert img.image_type == COLOR_256
    assert img.bit_depth() == 8


def test_rgb_reports_24_bits_while_backed_by_32():
    """ImagePlus.java:1394-1395 — not dtype.itemsize * 8."""
    img = ImagePlus.from_array("s", np.zeros((4, 4), np.uint32),
                               image_type=COLOR_RGB)
    assert img.bit_depth() == 24
    assert img.planes.dtype == np.uint32


def test_bit_depths_of_the_five_types():
    assert [ImagePlus.from_array("s", np.zeros((2, 2), np.uint8)).bit_depth(),
            ImagePlus.from_array("s", np.zeros((2, 2), np.uint16)).bit_depth(),
            ImagePlus.from_array("s", np.zeros((2, 2), np.float32)).bit_depth(),
            ] == [8, 16, 32]
    assert ImagePlus.from_array("s", np.zeros((2, 2), np.uint8),
                                image_type=COLOR_256).bit_depth() == 8


def test_a_declared_type_must_match_the_dtype():
    with pytest.raises(ValueError):
        ImagePlus.from_array("s", np.zeros((4, 4), np.uint8),
                             image_type=GRAY16)


def test_an_unsupported_dtype_is_refused_rather_than_guessed():
    with pytest.raises(ValueError):
        type_for_dtype(np.int8)


# -- the display range, and the broadcast ----------------------------------

def test_a_non_composite_set_reaches_every_channel():
    """ij1 stores one range on one processor and swaps pixel arrays through it,
    so scrolling from channel 1 to channel 2 keeps the range. Reproduced by
    broadcasting rather than by sharing an object."""
    img = stack(nC=3)
    img.set_display_range(100, 200)
    assert [(l.min, l.max) for l in img.luts] == [(100.0, 200.0)] * 3
    img.set_position(2, 1, 1)
    assert img.display_range() == (100.0, 200.0)


def test_a_composite_set_reaches_only_the_current_channel():
    """CompositeImage.java:26's per-channel lut[] — the only thing in ij1 that
    makes the range per channel."""
    img = stack(nC=3)
    img.composite = True
    img.set_position(2, 1, 1)
    img.set_display_range(100, 200)
    assert (img.luts[1].min, img.luts[1].max) == (100.0, 200.0)
    assert not img.luts[0].is_set and not img.luts[2].is_set


def test_setting_zero_zero_means_reset_not_an_empty_range():
    """ShortProcessor.java:268-271 intercepts (0,0) before storing. A model that
    stored it would leave the image displaying nothing."""
    img = stack(nZ=2)
    img.set_display_range(100, 200)
    img.set_display_range(0, 0)
    lo, hi = img.display_range()
    assert (lo, hi) != (0.0, 0.0)
    assert (lo, hi) == (float(img.plane().min()), float(img.plane().max()))


def test_an_unset_range_falls_back_to_the_current_plane_only():
    """ShortProcessor.getMin -> findMinAndMax walks one processor's pixels, which
    is the *current* plane and not the whole stack. A stack-wide fallback would
    be a different display on the same data."""
    arr = np.zeros((1, 2, 1, 2, 2), np.uint16)
    arr[0, 0] = 10
    arr[0, 1] = 1000
    img = ImagePlus.from_array("s", arr)
    assert img.display_range() == (10.0, 10.0)
    img.set_slice(2)
    assert img.display_range() == (1000.0, 1000.0)


def test_reset_prefers_the_per_image_default_range():
    """First branch of ImagePlus.java:3157-3164."""
    img = stack()
    img.set_default_display_range(7, 9)
    img.reset_display_range()
    assert img.display_range() == (7.0, 9.0)


def test_reset_uses_the_session_16bit_range_when_one_is_set():
    """Second branch. Session-scoped and defaulting to 0, so this is the path a
    teammate reaches only by visiting Edit > Options > Appearance."""
    img = stack(dtype=np.uint16)
    prefs.set(prefs.DEFAULT_16BIT_RANGE, 12)
    img.reset_display_range()
    assert img.display_range() == (0.0, 4095.0)


def test_the_16bit_range_is_refused_for_a_signed_image():
    """ImagePlus.java:3160's `!getCalibration().isSigned16Bit()` — 0..2**n-1
    would be the wrong half of a signed range."""
    cal = Calibration()
    cal.set_signed_16bit()
    img = ImagePlus("s", ArrayPlanes(np.full((4, 4), 300, np.uint16)),
                    calibration=cal)
    prefs.set(prefs.DEFAULT_16BIT_RANGE, 12)
    img.reset_display_range()
    assert img.display_range() == (300.0, 300.0)


def test_the_16bit_range_does_not_apply_to_8_bit_images():
    img = ImagePlus.from_array("s", np.full((4, 4), 7, np.uint8))
    prefs.set(prefs.DEFAULT_16BIT_RANGE, 12)
    img.reset_display_range()
    # Not 0..4095, which is what the 16-bit range would have given.
    assert img.display_range() != (0.0, 4095.0)
    # And 0..255 rather than the data's own 7..7: the third branch is per pixel
    # type, and `ByteProcessor.resetMinAndMax` is `setMinAndMax(0, 255)`
    # (ByteProcessor.java:476-478) where ShortProcessor's scans the data. This
    # assertion read (7.0, 7.0) until #29, which is the value the shared
    # data-scanning path produced; every `dispmax_after` in
    # docs/wayfinder/convert-reference.tsv says 255, so Fiji settles it.
    assert img.display_range() == (0.0, 255.0)


def test_an_8_bit_reset_ignores_the_data_entirely():
    """`ByteProcessor.resetMinAndMax` never looks at the pixels, so two 8-bit
    images with wildly different content reset to the same range. Separated from
    the test above because that one is about a *preference* not applying and this
    one is about the branch being per-type."""
    dark = ImagePlus.from_array("d", np.full((4, 4), 3, np.uint8))
    bright = ImagePlus.from_array("b", np.full((4, 4), 200, np.uint8))
    dark.reset_display_range()
    bright.reset_display_range()
    assert dark.display_range() == bright.display_range() == (0.0, 255.0)


def test_reset_falls_back_to_the_true_data_range_not_autos_histogram_walk():
    """Third branch is `resetMinAndMax` — the plane's real min and max, which is
    NOT contrast_adjuster.auto_range. Auto's histogram walk is the B&C button;
    opening an image does this. Conflating them changes what a 16->8-bit
    conversion exports, because the conversion scales by the display range."""
    from pyfiji.ij1.contrast_adjuster import auto_range
    arr = np.full((100, 100), 500, np.uint16)
    arr.flat[:1000] = np.linspace(1000, 2000, 1000).astype(np.uint16)
    img = ImagePlus.from_array("s", arr)
    img.reset_display_range()
    assert img.display_range() == (500.0, 2000.0)
    assert auto_range(arr) != img.display_range(), \
        "if these agreed the test would prove nothing"


def test_the_display_range_survives_a_slice_change():
    """ij1's setSlice swaps pixels into the existing processor, so the range
    carries over. Here it never lived on the plane."""
    img = stack(nZ=5)
    img.set_display_range(11, 22)
    img.set_slice(4)
    assert img.display_range() == (11.0, 22.0)


# -- LUTs -------------------------------------------------------------------

def test_one_lut_per_channel_by_default():
    img = stack(nC=3)
    assert len(img.luts) == 3
    assert all(not l.is_set for l in img.luts)


def test_a_wrong_number_of_luts_is_refused():
    with pytest.raises(ValueError):
        ImagePlus("s", ArrayPlanes(np.zeros((1, 1, 3, 2, 2), np.uint16)),
                  luts=[grayscale(), grayscale()])


def test_grayscale_is_not_inverted_and_inverting_is():
    assert not grayscale().is_inverted()
    assert inverting().is_inverted()


def test_inverted_lut_is_any_ascending_step_not_the_endpoints():
    """ImageProcessor.java:299-319 sums R+G+B and looks for one ascending step,
    so a palette whose endpoints descend can still be 'not inverted'."""
    pal = np.zeros((256, 3), np.uint8)
    pal[:, 0] = np.arange(255, -1, -1)      # descending overall
    pal[100, 0] = 200                       # one step up at 100
    assert not Lut(pal).is_inverted()


def test_entry_255_is_never_examined():
    """`for (int i=1; i<255; i++)` — a flat palette that rises only at the last
    entry reads as inverted. Transcribed, not fixed."""
    pal = np.zeros((256, 3), np.uint8)
    pal[255, 0] = 255
    assert Lut(pal).is_inverted()


def test_a_lut_holds_one_to_256_entries_of_three_bytes():
    """**Up to 256, and `LUT.java:19-22` is why it is not exactly 256.**

    `LUT(byte[],byte[],byte[])` requires 256 (`:15-17`), but the second constructor
    documents *"'size' must be less than or equal to 256"* — and `ImageProcessor.cm` is a
    plain `IndexColorModel` of whatever size the file's palette holds. This asserted
    exactly 256 until #57, which was stricter than ij1 and unobservable until a row
    carried a short palette: `centipede-mivart.png` is 2-entry indexed and Fiji records
    its `img.lut` as `2:47e37c66`.
    """
    assert len(Lut(np.zeros((2, 3), np.uint8)).palette) == 2
    assert len(Lut(np.zeros((256, 3), np.uint8)).palette) == 256
    for bad in ((0, 3), (257, 3), (256, 4)):
        with pytest.raises(ValueError):
            Lut(np.zeros(bad, np.uint8))


# -- plane sources ----------------------------------------------------------

def test_array_planes_hands_back_a_view_not_a_copy():
    """What keeps the canvas cheap: writing through the plane reaches the
    source."""
    arr = np.zeros((1, 2, 1, 4, 4), np.uint16)
    planes = ArrayPlanes(arr)
    planes.plane(0, 1, 0)[2, 3] = 42
    assert arr[0, 1, 0, 2, 3] == 42


def test_array_planes_refuses_4d():
    with pytest.raises(ValueError):
        ArrayPlanes(np.zeros((2, 3, 4, 5), np.uint16))


def test_file_planes_addresses_paths_by_the_canonical_stack_index():
    """A folder of single-plane files is addressable without an index table,
    because path i is the plane whose one-based stack index is i+1."""
    read = {f"p{i}": np.full((2, 2), i, np.uint16) for i in range(6)}
    planes = FilePlanes([f"p{i}" for i in range(6)], (1, 3, 2, 2, 2),
                        np.uint16, read.__getitem__)
    img = ImagePlus("s", planes)
    for n in range(1, 7):
        c, z, t = img.position_from_index(n)
        assert img.plane(c, z, t)[0, 0] == n - 1


def test_file_planes_checks_the_path_count():
    with pytest.raises(ValueError):
        FilePlanes(["a", "b"], (1, 3, 1, 2, 2), np.uint16, lambda p: None)


def test_file_planes_rejects_a_plane_of_the_wrong_shape():
    planes = FilePlanes(["a"], (1, 1, 1, 4, 4), np.uint16,
                        lambda p: np.zeros((2, 2), np.uint16))
    with pytest.raises(ValueError):
        planes.plane(0, 0, 0)


# -- lock and changes -------------------------------------------------------

def test_lock_refuses_a_second_holder():
    """What Converter.run tests before giving up with
    `<<Converter: image is locked>>` — and it takes **another thread**.

    This test asserted `img.lock()` twice on one thread until #32, which is a
    nested lock and succeeds. The assertion needed a second thread all along; there
    simply was not one, so the mistake could not show.
    """
    from conftest import lock_held_elsewhere

    img = stack()
    with lock_held_elsewhere(img):
        assert img.lock() is False
        assert img.is_locked_by_another_thread() is True
    assert img.lock() is True
    # **And False while *this* thread holds it**, which is the half that separates
    # `isLockedByAnotherThread` from `isLocked` (`ImagePlus.java:242-249`). A mutation
    # returning plain `_locked` survived until this line existed: with the lock held
    # elsewhere, both answers are True.
    assert img.locked is True
    assert img.is_locked_by_another_thread() is False


def test_the_same_thread_may_lock_again_and_the_first_unlock_does_not_release():
    """ImagePlus.java:199-201 and :229-230 — the counter, which is the whole point.

    A command that locks and calls another that locks must not deadlock, and the
    inner `unlock` must not free the image under the outer one. Both halves are
    asserted, because a `lock` that merely returned True without counting would pass
    the first and fail the second.
    """
    img = stack()
    assert img.lock() is True
    assert img.lock() is True          # nested, not refused
    img.unlock()
    assert img.locked is True          # the outer hold survives
    img.unlock()
    assert img.locked is False


def test_locking_greys_the_stack_sliders_and_unlocking_restores_them():
    """`((StackWindow)win).setSlidersEnabled(...)`, ImagePlus.java:216-217, :235-236.

    A visible effect of locking, not bookkeeping — and it fires on the *outer*
    lock/unlock only, so a nested pair does not flicker the sliders.
    """
    img = stack()
    seen = []
    img.sliders_enabled_listener = seen.append
    img.lock()
    img.lock()
    assert seen == [False]
    img.unlock()
    assert seen == [False]
    img.unlock()
    assert seen == [False, True]


def test_changes_starts_false():
    assert stack().changes is False
