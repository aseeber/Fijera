"""`Process ▸ FFT`'s two invariant rows, the engine they needed, and its four oracles.

[#352](https://github.com/aseeber/PyFiji/issues/352). The reading is
`docs/wayfinder/fft-invariant-rows.md`.

**The ticket is two rows and the work is a transform.** `FD Math...`
(`ij.plugin.FFTMath`) and `Custom Filter...` (`ij.plugin.filter.FFTCustomFilter`) both rest
on `ij.process.FHT`, 662 lines of Fast Hartley Transform that this port did not have — and
which `ij.plugin.FFT`'s own `FFT` row had been queued behind since
[#324](https://github.com/aseeber/PyFiji/issues/324).

**Four oracles, in ascending order of how little they depend on this reading of the Java.**

1. *The two rows' own cells* (§1). `command-effects.tsv:321-322`. `Custom Filter...` `THREW`
   on both specimens with one log line, and `FD Math...` produced a 16×16 32-bit window whose
   every pixel is `1.0f` — `img.px=8a0d2bb0`, which is **not** the digest of 1024 zero bytes.

2. *A third row's cell, which is a pixel and not an error* (§6). Paying the mechanism let
   `Process ▸ FFT ▸ FFT` be built in the same commit, and its cell is the purpose-built
   reference the transform is otherwise owed: `img.px=132896f8` on specimen a and
   `76962490` on b, two 16×16 8-bit power spectra a running Fiji produced from an 8-bit and
   a 16-bit specimen. Nothing about that digest can be argued with.

3. *A second implementation* (§2). `_dfht3_scalar` below is ij1's three nested loops written
   out literally, sharing no expression with `fht._dfht3_rows`' batched form, and the two are
   compared element for element over every power-of-two length up to 256.

4. *numpy's FFT* (§3). The Hartley identity `H = Re(F) − Im(F)` holds for the 1-D transform
   and for the corrected 2-D one, so `np.fft` grades the arithmetic without reading ij1 at
   all. It is the only oracle here that would still stand if every line of the Java had been
   misread in the same way.

None of this needs a Fiji launch and none of it was taken with one.
"""
from __future__ import annotations

import math
import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                             # noqa: E402

from pyfiji.ij1 import executer, fft, fft_custom_filter, fft_filter     # noqa: E402
from pyfiji.ij1 import fft_math, fht, image_processor, macro            # noqa: E402
from pyfiji.ij1.image_plus import GRAY8, GRAY32, ImagePlus              # noqa: E402
from pyfiji.ij1.ij import IJ                                            # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                     # noqa: E402

IJ1 = pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" / "ImageJ-1.54p"
FHT_JAVA = (IJ1 / "ij" / "process" / "FHT.java").read_text(encoding="utf-8")
MATH_JAVA = (IJ1 / "ij" / "plugin" / "FFTMath.java").read_text(encoding="utf-8")
CUSTOM_JAVA = (IJ1 / "ij" / "plugin" / "filter"
               / "FFTCustomFilter.java").read_text(encoding="utf-8")
FILTER_JAVA = (IJ1 / "ij" / "plugin" / "filter" / "FFTFilter.java").read_text(encoding="utf-8")

EFFECTS = {r["label"]: r for r in cs.effects()}

#: The two backlog paths #352 owns, off the issue body's own marker. Written out rather than
#: re-derived so that a row silently leaving the menu is a failure here too.
OWNED_PATHS = (
    "Process > FFT > Custom Filter...",
    "Process > FFT > FD Math...",
)

#: `test_binary_rows.SUPPRESS`' string and the same reason: a macro options value carrying no
#: key any field's label would match, so every `get_next_*` reads its own default back. Both
#: of these rows build a dialog, so both need it.
SUPPRESS = "pyfiji-suppresses-the-dialog"

pytestmark = pytest.mark.filterwarnings("ignore:invalid value encountered")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the three classes' statics and the macro table.

    `fft_math.reset()` and `fft_custom_filter.reset()` are not ij1's and are the reason this
    file can drive the same row twice: `INDEX1`, `TITLE` and `FILTER_INDEX` are statics a
    dialog writes, and the measured cells are what those statics answer on the **first** click
    of a session. A leak turns the second test's `Result` into `Result-1`.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    fft.reset()
    fft_math.reset()
    fft_custom_filter.reset()


def drive(label, which, directory):
    """One row, clicked, on the reference specimen `which` — `test_binary_rows.drive`'s idiom."""
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_fft_invariant_rows"
    macro.set_options(SUPPRESS)
    try:
        executer.run(label)
    finally:
        macro.set_options(None)


def cell(label, key, specimen):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    for part in EFFECTS[label][f"after_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


def float_plane(pixels):
    """A 32-bit `Plane` over `pixels`, which is what an `FHT` is built from."""
    return image_processor.Plane(np.asarray(pixels, dtype=np.float32), GRAY32)


# ===========================================================================
# 1. The two rows: eighteen characters of log on one, and a uniform 1.0 on the other
# ===========================================================================

@pytest.mark.parametrize("which", ["a", "b"])
def test_custom_filter_stops_on_a_static_that_defaults_to_the_front_window(which, tmp_path):
    """`command-effects.tsv:321` — `THREW`, one log line, both specimens.

    `filterIndex` is a static initialised to **1** (`FFTCustomFilter.java:16`) and the
    harness's window order is `[second, s.tif]` with `s.tif` frontmost, so `wList[1]` **is**
    the image being filtered and `:158`'s identity test fires on the first click of a fresh
    session. Nothing in that path reads a pixel, which is why the 8-bit and the 16-bit
    specimen cannot disagree and why the tier is `invariant`.
    """
    drive("Custom Filter...", which, tmp_path)
    assert EFFECTS["Custom Filter..."][f"outcome_{which}"] == "THREW"
    logged = cell("Custom Filter...", "log", which)
    assert logged == "FFT: The filter cannot be the same as the image being filtered. \\n "
    assert IJ.logs == [
        "<<error>> FFT: The filter cannot be the same as the image being filtered."]
    assert macro.aborted(), "a titled IJ.error aborts the macro -- ij.py's error, #351"
    assert "The filter cannot be the same as the image being filtered." in CUSTOM_JAVA


@pytest.mark.parametrize("which", ["a", "b"])
def test_fd_math_produces_one_window_and_every_pixel_of_it_is_one(which, tmp_path):
    """`command-effects.tsv:322` — `OK`, and **the same cell on both specimens**.

    Four separate facts land on this one digest and each is asserted:

    * the dialog's power-of-two filter leaves `second` at index 0 on both arms, so both
      compute the same thing from the same blank 16×16 image;
    * the macro fork answers *Do inverse transform* **false**, so the window is a power
      spectrum rather than a correlation;
    * `getPowerSpectrum`'s log scaling floors at 1 rather than 0 on an all-zero spectrum;
    * `8a0d2bb0` is the digest of 256 big-endian `1.0f`, and `5f70bf18` — asserted here as
      the near miss — is the digest of the same 1024 bytes all zero.
    """
    drive("FD Math...", which, tmp_path)
    result = WindowManager.get_image_by_title("Result")
    assert result is not None
    assert (result.width, result.height, result.bit_depth(), result.stack_size()) \
        == (16, 16, 32, 1)
    assert cs.stack_digest(result) == cell("FD Math...", "img.px", which) == "8a0d2bb0"
    assert np.all(result.plane() == np.float32(1))
    assert cs.stack_digest(result) != _digest_of(np.zeros((16, 16), np.float32)), (
        "an all-zero spectrum is what a transcription without the r<0 guard would give")
    assert result.display_range() == (1.0, 1.0) == (
        float(cell("FD Math...", "img.dmin", which)),
        float(cell("FD Math...", "img.dmax", which)))
    assert IJ.logs == [] and not macro.aborted()


def _digest_of(pixels):
    """The harness's `stackDigest` over one plane, for a comparison that needs no window."""
    return cs.stack_digest(ImagePlus.from_array("throwaway", pixels))


@pytest.mark.parametrize("which", ["a", "b"])
def test_the_two_rows_agree_across_specimens_because_neither_reads_a_pixel(which, tmp_path):
    """The tier claim itself: both cells are byte-identical between the two specimens.

    `invariant` is a property of the *reference*, and this is the assertion that says what
    produces it here — a static in one row and a size filter in the other, neither of which
    is a pixel. The two `after_` strings are compared whole rather than term by term, so a
    term that started differing would fail here rather than in the row's own test.

    **`obs_` is deliberately *not* compared** and the reason is the distinction the tier rests
    on: `after_` is the state the row left behind and `obs_` is the *delta* from the
    precondition, so two different specimens reaching one identical outcome have identical
    `after_` strings and different `obs_` ones. The assertion below is that the difference
    lives entirely on the left of every `>` — the before halves — which is what "the row
    ignored its input" means when it is stated precisely.
    """
    for label in ("Custom Filter...", "FD Math..."):
        row = EFFECTS[label]
        assert row["tier"] == "invariant"
        assert row["after_a"] == row["after_b"]
        afters_a = [term.partition(">")[2] for term in row["obs_a"].split("; ")]
        afters_b = [term.partition(">")[2] for term in row["obs_b"].split("; ")]
        assert afters_a == afters_b
    del which, tmp_path


def test_both_rows_are_registered_at_the_paths_the_inventory_gives_them():
    """`OWNED_PATHS` against the survey, and both labels out of the backlog.

    The ticket's own acceptance criterion, asserted here as well as by
    `.claude/ralph/destination_check.py`: a row can be built and still be filed at a path
    PyFiji does not draw.
    """
    ours, commands = cs.pyfiji_rows()
    rows = {r["path"]: r for r in ours}
    for path in OWNED_PATHS:
        assert path in rows, f"{path} is not a row PyFiji draws"
        assert cs.classify_row(rows[path], commands) == "runs"
    assert executer.COMMANDS["FD Math..."][0] is fft_math.FFTMath
    assert executer.COMMANDS["Custom Filter..."][0] is fft_custom_filter.FFTCustomFilter


# ===========================================================================
# 2. The transform against a second implementation, and the tables against the Java
# ===========================================================================

def _dfht3_scalar(x, base, inverse, max_n, c_tab, s_tab, bitrev):
    """`FHT.dfht3`, FHT.java:278-350, as ij1's three nested scalar loops.

    **The §2 oracle.** `fht._dfht3_rows` reshapes `gpNum` and the row index into array axes
    and keeps only `bfNum` as a loop; this one keeps all three and indexes `x` one element at
    a time. The two share no expression, so a vectorisation slip — an axis one wide, a stride
    read off the wrong shape, a write that aliases a read — shows up as a disagreement rather
    than as a plausible number.

    Written from the Java rather than from the module, which is the whole point, and the
    arithmetic is done in `np.float32` throughout because Java's is: `float*float + float*float`
    rounds three times and a float64 expression narrowed at the end rounds once.
    """
    f = np.float32
    n_log2 = int(np.log2(max_n))
    tmp = [x[base + bitrev[i]] for i in range(max_n)]
    for i in range(max_n):
        x[base + i] = tmp[i]
    gp_size = 2
    num_gps = max_n // 4
    for gp_num in range(num_gps):
        ad1 = gp_num * 4
        ad2 = ad1 + 1
        ad3 = ad1 + gp_size
        ad4 = ad2 + gp_size
        rt1 = f(x[base + ad1] + x[base + ad2])
        rt2 = f(x[base + ad1] - x[base + ad2])
        rt3 = f(x[base + ad3] + x[base + ad4])
        rt4 = f(x[base + ad3] - x[base + ad4])
        x[base + ad1] = f(rt1 + rt3)
        x[base + ad2] = f(rt2 + rt4)
        x[base + ad3] = f(rt1 - rt3)
        x[base + ad4] = f(rt2 - rt4)
    if n_log2 > 2:
        gp_size = 4
        num_bfs = 2
        num_gps = num_gps // 2
        for _stage in range(2, n_log2):
            for gp_num in range(num_gps):
                ad0 = gp_num * gp_size * 2
                ad1 = ad0
                ad2 = ad1 + gp_size
                ad3 = ad1 + gp_size // 2
                ad4 = ad3 + gp_size
                rt1 = x[base + ad1]
                x[base + ad1] = f(x[base + ad1] + x[base + ad2])
                x[base + ad2] = f(rt1 - x[base + ad2])
                rt1 = x[base + ad3]
                x[base + ad3] = f(x[base + ad3] + x[base + ad4])
                x[base + ad4] = f(rt1 - x[base + ad4])
                for bf_num in range(1, num_bfs):
                    ad1 = bf_num + ad0
                    ad2 = ad1 + gp_size
                    ad3 = gp_size - bf_num + ad0
                    ad4 = ad3 + gp_size
                    cs_ad = bf_num * num_gps
                    rt1 = f(f(x[base + ad2] * c_tab[cs_ad]) + f(x[base + ad4] * s_tab[cs_ad]))
                    rt2 = f(f(x[base + ad4] * c_tab[cs_ad]) - f(x[base + ad2] * s_tab[cs_ad]))
                    x[base + ad2] = f(x[base + ad1] - rt1)
                    x[base + ad1] = f(x[base + ad1] + rt1)
                    x[base + ad4] = f(x[base + ad3] + rt2)
                    x[base + ad3] = f(x[base + ad3] - rt2)
            gp_size *= 2
            num_bfs *= 2
            num_gps = num_gps // 2
    if inverse:
        for i in range(max_n):
            x[base + i] = f(x[base + i] / f(max_n))


@pytest.mark.parametrize("max_n", [4, 8, 16, 32, 64, 128, 256])
@pytest.mark.parametrize("inverse", [False, True])
def test_the_batched_butterflies_agree_with_the_scalar_loops_bit_for_bit(max_n, inverse):
    """§2's oracle, over every power-of-two length the tables are built for.

    `pytest.approx` would be the wrong assertion here and `array_equal` is the right one: both
    forms are the same operations in the same order on the same float32 values, so they agree
    **exactly** or one of them is not ij1's.
    """
    rng = np.random.default_rng(max_n)
    engine = fht.FHT(float_plane(np.zeros((max_n, max_n), np.float32)))
    engine.initialize_tables(max_n)
    data = rng.standard_normal(max_n).astype(np.float32)
    mine = data.copy()
    engine.dfht3(mine, 0, inverse, max_n)
    theirs = data.astype(np.float32).copy()
    _dfht3_scalar(theirs, 0, inverse, max_n, engine.C, engine.S, engine.bitrev)
    assert np.array_equal(mine, theirs)


@pytest.mark.parametrize("max_n", [4, 16, 64, 256])
def test_the_sine_and_cosine_tables_are_the_accumulated_angle_and_a_quarter_turn_long(max_n):
    """`makeSinCosTables`, FHT.java:211-222, re-derived from the Java's own text.

    Two claims, and the second is the one a reader would get wrong. The table is `maxN/4`
    long, because `dfht3` only ever indexes it with `bfNum*numGps`; and the angle is
    **accumulated** (`theta += dTheta`) rather than multiplied, which disagrees with `i*dTheta`
    in the last double bits before the `(float)` narrowing.

    The narrowing is also what makes this comparable at all across two `Math.cos`
    implementations that are each allowed to be a ulp out — see `ij1/fht.py`'s header, which
    says plainly that no reference ran ij1's own table.
    """
    assert "theta += dTheta;" in FHT_JAVA
    assert "int n = maxN/4;" in FHT_JAVA
    engine = fht.FHT(float_plane(np.zeros((max_n, max_n), np.float32)))
    engine.initialize_tables(max_n)
    assert engine.C.shape == engine.S.shape == (max_n // 4,)
    theta, d_theta = 0.0, 2.0 * math.pi / max_n
    for i in range(max_n // 4):
        assert engine.C[i] == np.float32(math.cos(theta))
        assert engine.S[i] == np.float32(math.sin(theta))
        theta += d_theta


@pytest.mark.parametrize("max_n", [4, 8, 16, 64, 256, 1024])
def test_the_bit_reverse_table_is_a_permutation_and_its_last_iteration_never_fires(max_n):
    """`makeBitReverseTable`/`bitRevX`, FHT.java:224-229 and :386-392.

    `bitRevX`'s loop bound is `<=`, so `i` reaches `bitlen` and the shift distance becomes -1
    — which Java masks to 31 and Python would refuse. It never fires, because every argument
    is below `maxN` and so has bit `bitlen` clear, and that is asserted rather than assumed:
    the table is a permutation of `0..maxN-1`, which a sign-bit write would destroy.
    """
    assert "for (int i=0; i<=bitlen; i++)" in FHT_JAVA
    engine = fht.FHT(float_plane(np.zeros((max_n, max_n), np.float32)))
    engine.initialize_tables(max_n)
    assert sorted(engine.bitrev.tolist()) == list(range(max_n))
    assert engine.bitrev[0] == 0 and engine.bitrev[1] == max_n // 2


def test_power_of_2_size_and_is_power_of_2_are_two_spellings_of_one_rule():
    """`powerOf2Size:58-61` writes `isPowerOf2`'s loop out a second time.

    ij1 has the two and they cannot disagree; `ij1/fht.py` has one and this is the assertion
    that says the collapse is safe. `1` is the boundary the loop decides oddly — it starts at
    2 and never runs — and it is swept along with everything else.
    """
    for width in range(1, 1025):
        loop_i = 2
        while loop_i < width:
            loop_i *= 2
        assert fht.is_power_of_2(width) == (loop_i == width)
        engine = fht.FHT(float_plane(np.zeros((3, width), np.float32)))
        assert engine.power_of_2_size() == (loop_i == width and width == 3)


# ===========================================================================
# 3. The transform against numpy, which does not read the Java at all
# ===========================================================================

@pytest.mark.parametrize("n", [4, 8, 16, 64, 256])
def test_the_one_dimensional_transform_is_the_discrete_hartley_transform(n):
    """`H[k] = Re(F[k]) − Im(F[k])`, with `F` numpy's unnormalised DFT.

    The strongest statement available about the arithmetic without a running Fiji, because it
    is true of the *definition* rather than of ij1's factorisation: any correct FHT satisfies
    it and no incorrect one does. The tolerance is relative to the transform's own scale,
    which grows with `n` because the output is unnormalised — `dfht3`'s own docstring says the
    amplitudes come back multiplied by the array length.
    """
    rng = np.random.default_rng(n + 1)
    x = rng.standard_normal(n).astype(np.float32)
    engine = fht.FHT(float_plane(np.zeros((n, n), np.float32)))
    got = x.copy()
    engine.transform_1d(got)
    spectrum = np.fft.fft(x.astype(np.float64))
    expected = spectrum.real - spectrum.imag
    assert np.abs(got - expected).max() < 1e-4 * max(1.0, np.abs(expected).max())


@pytest.mark.parametrize("n", [4, 8, 16, 32, 64])
def test_the_two_dimensional_transform_is_bracewells_and_not_the_separable_one(n):
    """The correction at `:247-261` is the difference and this is what it is worth.

    `rc2DFHT`'s first four steps give the **separable** transform — a 1-D Hartley down the
    rows and then down the columns — which is *not* the 2-D Hartley transform. Bracewell's
    correction folds each cell against its three mirror partners and turns one into the other.

    Both are asserted: the shipped transform matches `Re(F) − Im(F)` of numpy's 2-D FFT, and
    the separable transform — computed here from numpy alone — does **not**, so the test
    would fail if the correction were dropped rather than passing on a rounding tolerance.
    """
    rng = np.random.default_rng(n + 2)
    a = rng.integers(0, 256, (n, n)).astype(np.float32)
    engine = fht.FHT(float_plane(a))
    engine.transform()
    spectrum = np.fft.fft2(a.astype(np.float64))
    expected = spectrum.real - spectrum.imag
    scale = np.abs(expected).max()
    assert np.abs(engine.plane.pixels - expected).max() < 1e-5 * scale

    rows = np.fft.fft(a.astype(np.float64), axis=1)
    separable = np.fft.fft(rows.real - rows.imag, axis=0)
    separable = separable.real - separable.imag
    assert np.abs(separable - expected).max() > 1e-3 * scale, (
        "if these agreed, the correction loop would have nothing to do and this file's "
        "grading of it would be vacuous")


@pytest.mark.parametrize("n", [8, 32])
def test_the_inverse_transform_undoes_the_forward_one(n):
    """`dfht3`'s `inverse` arm is one division by `maxN` per element, twice over.

    So a round trip scales by `maxN²` and then divides by it, and the image comes back — to
    float32 precision, which is what the tolerance is for rather than an approximation of the
    algorithm.
    """
    rng = np.random.default_rng(n + 3)
    a = rng.integers(0, 256, (n, n)).astype(np.float32)
    engine = fht.FHT(float_plane(a))
    engine.transform()
    assert engine.is_frequency_domain
    engine.inverse_transform()
    assert not engine.is_frequency_domain
    assert np.abs(engine.plane.pixels - a).max() < 1e-3 * max(1.0, float(a.max()))


@pytest.mark.parametrize("n", [8, 16])
def test_the_complex_transform_is_the_fourier_transform_with_the_quadrants_swapped(n):
    """`getComplexTransform:472-488`, against numpy — and the swap is part of the claim.

    `FHTreal`/`FHTimag` are the even and odd parts of the Hartley transform, which are the
    real and imaginary parts of the Fourier transform up to the sign ij1 chose; both slices
    are then quadrant-swapped in place, so the origin ends up in the middle. Undoing that
    swap here is what lets the comparison be against `np.fft.fft2` directly.
    """
    rng = np.random.default_rng(n + 4)
    a = rng.integers(0, 256, (n, n)).astype(np.float32)
    engine = fht.FHT(float_plane(a))
    engine.transform()
    stack = engine.get_complex_transform()
    re_plane = image_processor.Plane(stack.get_pixels(1).copy(), GRAY32)
    im_plane = image_processor.Plane(stack.get_pixels(2).copy(), GRAY32)
    fft.swap_quadrants(re_plane)
    fft.swap_quadrants(im_plane)
    spectrum = np.fft.fft2(a.astype(np.float64))
    scale = np.abs(spectrum).max()
    assert np.abs(re_plane.pixels - spectrum.real).max() < 1e-5 * scale
    assert np.abs(im_plane.pixels - spectrum.imag).max() < 1e-5 * scale


def test_a_convolution_with_a_delta_returns_the_image_it_convolved():
    """`FFTMath`'s `Convolve` arm, end to end, against a property no reading can fake.

    Convolving an image with a unit impulse at the origin is the identity, so
    `multiply` + `inverseTransform` + `swapQuadrants` has to return the input — rolled by half
    the image, because `doMath:140` swaps the quadrants of the *result* and a delta at `(0,0)`
    puts the identity's origin at a corner.

    This exercises `FHT.multiply`'s even/odd split, which is the one piece of frequency-domain
    arithmetic neither the digest in §1 nor the spectra in §3 reach: `FD Math...`' measured
    click multiplies zeros by zeros.
    """
    rng = np.random.default_rng(99)
    a = rng.integers(0, 256, (32, 32)).astype(np.float32)
    delta = np.zeros((32, 32), np.float32)
    delta[0, 0] = 1.0
    h1 = fht.FHT(float_plane(a))
    h2 = fht.FHT(float_plane(delta))
    h1.transform()
    h2.transform()
    result = h1.multiply(h2)
    result.inverse_transform()
    result.swap_quadrants()
    rolled = np.roll(np.roll(a.astype(np.float64), 16, axis=0), 16, axis=1)
    assert np.abs(result.plane.pixels - rolled).max() < 1e-3 * float(a.max())


def test_divide_drops_the_halves_multiply_keeps_and_the_two_are_still_inverses():
    """`divide:607-629` has no `/2` on its even and odd parts and `multiply:580-601` has one.

    The asymmetry is ij1's and it is not a bug: `mag` is `|H2|²` without the same factor, so
    the halves cancel. The proof that the transcription kept the cancellation is that dividing
    a product by one of its factors returns the other — which a spurious `/2` on either side
    would scale by 2 or by ½.
    """
    assert "h2e = (h2[r*maxN+c] + h2[rowMod*maxN+colMod]);" in FHT_JAVA
    assert "h2e = (h2[r * maxN + c] + h2[rowMod * maxN + colMod]) / 2;" in FHT_JAVA
    rng = np.random.default_rng(101)
    a = rng.integers(1, 256, (16, 16)).astype(np.float32)
    b = rng.integers(1, 256, (16, 16)).astype(np.float32)
    ha, hb = fht.FHT(float_plane(a)), fht.FHT(float_plane(b))
    ha.transform()
    hb.transform()
    product = ha.multiply(hb)
    quotient = product.divide(hb)
    scale = float(np.abs(ha.plane.pixels).max())
    assert np.abs(quotient.plane.pixels - ha.plane.pixels).max() < 1e-4 * scale


# ===========================================================================
# 4. `getPowerSpectrum`'s three degeneracies, which is the whole of `FD Math...`' cell
# ===========================================================================

def test_float_min_value_is_the_smallest_positive_float_and_that_decides_the_row():
    """`:407` seeds `max` with `Float.MIN_VALUE`, which is 1.4E-45 and not the most negative.

    On an all-zero spectrum `min` becomes 0 and `max` stays at that seed, so `log(max)` is
    finite, `log(min)` is −Infinity, `max−min` is +Infinity, the `>50` guard replaces `min`,
    and every pixel's `log(0)−min` is −Infinity — not NaN, so it is the **`r<0`** arm that
    catches it, not the `isNaN` one. `(byte)(0f+1f)` is 1.

    Four things could each have turned that 1 into a 0 and the assertions below fix all four:
    the seed's sign, the `>50` guard, the `r<0` disjunct, and the `+1f` floor.
    """
    assert "float max = Float.MIN_VALUE;" in FHT_JAVA
    assert "if (Float.isNaN(min) || max-min>50)" in FHT_JAVA
    assert "if (Float.isNaN(r) || r<0)" in FHT_JAVA
    assert "ps[base+col] = (byte)(r+1f);" in FHT_JAVA
    assert float(np.nextafter(np.float32(0), np.float32(1))) == 1.401298464324817e-45

    engine = fht.FHT(float_plane(np.zeros((16, 16), np.float32)))
    engine.transform()
    ps = engine.get_power_spectrum()
    assert ps.image_type == GRAY8
    assert np.all(ps.pixels == 1), "a spectrum with no positive entry scales to a uniform 1"


def test_the_power_spectrum_is_the_log_of_the_raw_one_and_stays_inside_one_to_two_fifty_four():
    """The scaling's range, and the relation between the two spectrum methods.

    `getRawPowerSpectrum` is `fht2ps` and nothing else; `getPowerSpectrum` is the same values
    log-scaled into 1..254 **and quadrant-swapped**, which the raw one is not (`FFT.doForward
    Transform:254` swaps it separately). Both halves are checked, the second by swapping the
    8-bit result back and comparing the *order* of the values rather than their magnitudes —
    a monotone map is all the log scaling promises.
    """
    rng = np.random.default_rng(7)
    a = rng.integers(0, 256, (32, 32)).astype(np.float32)
    engine = fht.FHT(float_plane(a))
    engine.transform()
    raw = engine.get_raw_power_spectrum()
    scaled = engine.get_power_spectrum()
    assert raw.image_type == GRAY32 and scaled.image_type == GRAY8
    assert scaled.pixels.min() >= 1 and scaled.pixels.max() <= 254
    unswapped = image_processor.Plane(scaled.pixels.copy(), GRAY8)
    fft.swap_quadrants(unswapped)
    order_raw = np.argsort(raw.pixels, axis=None, kind="stable")
    assert np.all(np.diff(unswapped.pixels.ravel()[order_raw].astype(int)) >= 0), (
        "the log scaling is monotone, so sorting by the raw spectrum sorts the scaled one")


def test_the_raw_spectrum_is_the_squared_fourier_magnitude():
    """`fht2ps:460-467` — `(H(u,v)² + H(−u,−v)²)/2`, which is `|F(u,v)|²` for a real input.

    numpy again, and it is what makes the log-scaled spectrum's digest in §1 and §6 a test of
    the *scaling* rather than of the transform: the arithmetic under it is checked here
    against a definition instead.
    """
    rng = np.random.default_rng(8)
    a = rng.integers(0, 256, (16, 16)).astype(np.float32)
    engine = fht.FHT(float_plane(a))
    engine.transform()
    raw = engine.get_raw_power_spectrum()
    spectrum = np.fft.fft2(a.astype(np.float64))
    expected = np.abs(spectrum) ** 2
    assert np.abs(raw.pixels - expected).max() < 1e-4 * expected.max()


def test_the_spectrum_methods_refuse_a_space_domain_image():
    """`:402-403`, `:450-451`, `:473-474` — three copies of one guard, one exception each."""
    engine = fht.FHT(float_plane(np.zeros((8, 8), np.float32)))
    assert not engine.is_frequency_domain
    for method in (engine.get_power_spectrum, engine.get_raw_power_spectrum,
                   engine.get_complex_transform):
        with pytest.raises(ValueError, match="Frequency domain image required"):
            method()


def test_a_non_square_or_odd_sized_image_refuses_to_transform():
    """`transform(boolean)`'s guard at `:192-193`, which is `IllegalArgumentException`.

    `image_statistics.get_statistics`' mapping is followed — `ValueError` is Python's
    caller-passed-nonsense exception — and the message keeps ij1's own wording so a reader
    grepping either tree finds both.
    """
    for shape in ((8, 12), (6, 6), (1, 1)):
        engine = fht.FHT(float_plane(np.zeros(shape, np.float32)))
        with pytest.raises(ValueError, match="not power of 2 size or not square"):
            engine.transform()


# ===========================================================================
# 5. The two dialogs, their statics, and the property the harness read as `null`
# ===========================================================================

def test_fd_maths_read_back_order_agrees_with_its_add_order():
    """`:62-66` adds Image1, Operation, Image2, Result, inverse; `:71-75` reads the same order.

    `GenericDialog` hands choices back in add-order, so the two agree — and they agree by
    construction rather than by luck, which is why the pair is pinned: an editor reordering
    the widgets to put the two image choices together would silently swap `index1` with
    `operation`.
    """
    adds = re.findall(r"gd\.add(Choice|StringField|Checkbox)\(\"([^\"]*)\"", MATH_JAVA)
    assert [label for _kind, label in adds] == [
        "Image1: ", "Operation:", "Image2: ", "Result:", "Do inverse transform"]
    reads = re.findall(r"= gd\.getNext(\w+)\(\);", MATH_JAVA)
    assert reads == ["ChoiceIndex", "ChoiceIndex", "ChoiceIndex", "String", "Boolean"]


def test_the_fht_property_is_an_object_so_the_harness_read_it_as_null():
    """`:149` puts an `FHT` under the `"FHT"` key and the cell's digest is of `FHT=null`.

    `command_effects.js:1763-1773` reads properties back with `java.util.Properties.get
    Property`, which answers null for a value that is not a `String`. So the cell's
    `1:cfb33168` says *one property, whose value did not render* — and recomputing the digest
    here rather than quoting it is what makes that reading checkable.
    """
    import hashlib
    assert cell("FD Math...", "img.prop", "a") == cell("FD Math...", "img.prop", "b")
    count, _, digest = cell("FD Math...", "img.prop", "a").partition(":")
    assert count == "1"
    assert hashlib.sha256(b"FHT=null\n").hexdigest()[:8] == digest


@pytest.mark.parametrize("which", ["a", "b"])
def test_fd_math_hangs_its_own_transform_on_the_window_it_opens(which, tmp_path):
    """The other half of the property: what PyFiji actually stores is an `fht.FHT`.

    ij1 stores the object so that a second `FD Math...`, an `Inverse FFT` or a
    `Redisplay Power Spectrum` can pick the frequency-domain image up again without
    transforming it twice — `doMath:84` and `:92` are the readers. That door is open here too,
    and it is the reason `fft.FFT.run`'s `instanceof` test stopped being vacuous in #352.
    """
    drive("FD Math...", which, tmp_path)
    result = WindowManager.get_image_by_title("Result")
    assert sorted(result.get_properties()) == ["FHT"]
    assert isinstance(result.get_property("FHT"), fht.FHT)
    assert result.get_property("FHT").quadrant_swap_needed is True   # :148


def test_custom_filters_dialog_grows_a_widget_on_a_stack():
    """`:148-149` and `:155-156` — *Process entire stack* exists only when `stackSize>1`.

    A dialog whose widget count depends on the image, which is rare enough in this tree to be
    worth pinning: both of the reference's specimens are stacks, so both measured arms drew
    two widgets and the cell cannot show the one-widget form.
    """
    assert "if (stackSize>1)\n\t\t\tgd.addCheckbox(\"Process entire stack\"" in CUSTOM_JAVA
    assert "if (stackSize>1)\n\t\t\tprocessStack = gd.getNextBoolean();" in CUSTOM_JAVA


def test_the_statics_that_decide_both_measured_cells_start_where_ij1_starts_them():
    """`FFTMath:15-19` and `FFTCustomFilter:16,20`, against the module's own initialisers.

    The cells in §1 are what these answer on a **first** click, so a transcription that
    started `filterIndex` at 0 or `index1` at 1 would produce two different rows that both
    looked plausible. `reset()` in each module is what keeps this file from being the thing
    that breaks it.
    """
    assert "private static int filterIndex = 1;" in CUSTOM_JAVA
    assert "private static boolean processStack;" in CUSTOM_JAVA
    assert "private static boolean doInverse = true;" in MATH_JAVA
    assert "private static String title = \"Result\";" in MATH_JAVA
    assert (fft_custom_filter.FILTER_INDEX, fft_custom_filter.PROCESS_STACK) == (1, False)
    assert (fft_math.INDEX1, fft_math.INDEX2, fft_math.OPERATION) == (0, 0, 0)
    assert (fft_math.DO_INVERSE, fft_math.TITLE) == (True, "Result")


# ===========================================================================
# 6. The third row the mechanism freed, and the purpose-built reference it brought
# ===========================================================================

@pytest.mark.parametrize("which", ["a", "b"])
def test_the_fft_row_is_the_transforms_measured_oracle(which, tmp_path):
    """`command-effects.tsv:316` — **a pixel a running Fiji produced, on both specimens.**

    #352 owns two rows and this is a third, and it is here rather than in `test_fft.py`'s own
    section for one reason: it is the only committed measurement of `ij.process.FHT`'s output
    that exists anywhere in this repository. `docs/wayfinder/fft-invariant-rows.md` §6 is the
    argument for why that made building the row part of this ticket rather than a separate
    one; this is the assertion that says it paid.

    The two specimens differ in pixel type and not in geometry — both preconditions carry
    `roi=32,32,16,16`, so both crop to 16×16 and `pad` takes its early return — so the pair
    grades `FHT.__init__`'s `convertToFloat` as well as the transform.
    """
    drive("FFT", which, tmp_path)
    out = WindowManager.get_image_by_title("FFT of s.tif")
    assert out is not None
    assert (out.width, out.height, out.bit_depth(), out.stack_size()) == (16, 16, 8, 1)
    assert cs.stack_digest(out) == cell("FFT", "img.px", which)
    assert cs.stack_digest(out) == ("132896f8" if which == "a" else "76962490")
    assert IJ.logs == [] and not macro.aborted()


def test_the_engines_arrival_emptied_the_mechanism_queues_entry_for_it():
    """`ij.process.FHT` was a `MECHANISM_NAMES` entry over one row and is neither now.

    Both directions, because a half-done retirement is the shape that rots: the vocabulary no
    longer declares the name, `fft.MENU_GAPS` no longer files the row, and the row classifies
    as `runs`. `tools/mechanism_reach.py`'s `SITES` lost the same key on the same commit and
    its own `vocabulary` clause is what would have caught a mismatch.
    """
    assert not any(name == "ij.process.FHT" for name, _p in cs.MECHANISM_NAMES)
    # **And the module declares no `MENU_GAPS` at all since
    # [#502](https://github.com/aseeber/PyFiji/issues/502)**, which freed the other label on
    # that table without building anything: `FFT Options...`' sentence had **no caller** --
    # nothing in `ij1/fft.py` ever wrote `_refuse("options")` -- so the row refused because
    # the registry was told to. Read through `getattr` rather than by deleting the
    # assertion, because an absent table is a count of zero and the half-done retirement
    # this test is about is exactly what a deleted assertion cannot see.
    assert "FFT" not in getattr(fft, "MENU_GAPS", {})
    assert "FFT Options..." not in getattr(fft, "MENU_GAPS", {})
    ours, commands = cs.pyfiji_rows()
    rows = {r["path"]: r for r in ours}
    assert cs.classify_row(rows["Process > FFT > FFT"], commands) == "runs"


def test_the_forward_arm_pads_only_what_is_not_already_a_square_power_of_two():
    """`pad:331-356`, both arms — and the measured cell takes the early return.

    The fill value is the whole image's **mean**, so a padded border fades into the picture's
    own average; `originalWidth`/`originalHeight` then double as the flag
    `doInverseTransform:211` reads to decide whether to crop back.
    """
    subject = fft.FFT()
    subject.imp = ImagePlus.from_array("sq", np.zeros((16, 16), np.uint8))
    square = image_processor.Plane(np.full((16, 16), 7, np.uint8), GRAY8)
    assert subject.pad(square) is square and subject.padded is False

    oblong = image_processor.Plane(np.full((10, 20), 8, np.uint8), GRAY8)
    padded = subject.pad(oblong)
    assert (padded.width, padded.height) == (32, 32) and subject.padded is True
    assert padded.pixels[0, 0] == 8 and padded.pixels[31, 31] == 8, (
        "the border is filled with the source's mean, which for a constant image is itself")
    assert (subject.original_width, subject.original_height) == (20, 10)


# ===========================================================================
# 7. `tileMirror`, and the two flips that had no home until this ticket
# ===========================================================================

def test_tile_mirror_reflects_rather_than_pads():
    """`FFTFilter.tileMirror:159-211`, the property the four loops exist for.

    The output is even about each edge of the inserted original, so the periodic continuation
    an FFT assumes is continuous. Checked at the seam rather than by reimplementing the tiling:
    the column just left of the insertion point must equal the column just right of it, and the
    same one row up and down.
    """
    src = image_processor.Plane(
        np.arange(6 * 8, dtype=np.uint8).reshape(6, 8) + 1, GRAY8)
    out = fft_filter.FFTFilter().tile_mirror(src, 32, 32, 12, 13)
    assert (out.width, out.height) == (32, 32)
    assert np.array_equal(out.pixels[13:19, 12:20], src.pixels)
    assert np.array_equal(out.pixels[13:19, 11], src.pixels[:, 0])
    assert np.array_equal(out.pixels[12, 12:20], src.pixels[0, :])


def test_tile_mirror_refuses_an_origin_outside_the_output_and_aborts_the_macro():
    """`:162-164`'s guard, and its `IJ.error` takes **one** argument.

    The one-argument overload aborts the macro itself (`ij.py`'s `error`, #351), so a caller
    that hands this an out-of-bounds origin does not get the `null` the signature promises.
    Both halves are asserted, which is the only way the `return None` is distinguishable from
    the abort.
    """
    assert 'IJ.error("Image to be tiled is out of bounds.");' in FILTER_JAVA
    src = image_processor.Plane(np.zeros((4, 4), np.uint8), GRAY8)
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_fft_invariant_rows"
    assert fft_filter.FFTFilter().tile_mirror(src, 16, 16, 16, 0) is None
    assert IJ.logs == ["<<error>> Image to be tiled is out of bounds."]
    assert macro.aborted()


def test_flip_vertical_is_four_identical_overrides_and_flip_horizontal_is_one_method():
    """The finding that made both of them one function each here.

    `flipVertical` is abstract in `ImageProcessor` and written out four times, identically
    except for the declared type of the temporary; `flipHorizontal` is a single concrete
    method that moves every pixel through `getPixel`/`putPixel` as an `int`. The four bodies
    are compared to each other after the type name is stripped, so a future ij1 that changed
    one of them would fail here rather than silently diverge.
    """
    bodies = []
    for name, temp in (("ByteProcessor", "byte"), ("ShortProcessor", "short"),
                       ("FloatProcessor", "float"), ("ColorProcessor", "int")):
        text = (IJ1 / "ij" / "process" / f"{name}.java").read_text(encoding="utf-8")
        body = text.split("public void flipVertical() {", 1)[1].split("\n\t}", 1)[0]
        bodies.append(body.replace(f"{temp} tmp;", "TYPE tmp;"))
    assert len(set(bodies)) == 1, "four overrides, one body"
    assert "public abstract void flipVertical();" in (
        IJ1 / "ij" / "process" / "ImageProcessor.java").read_text(encoding="utf-8")


@pytest.mark.parametrize("shape", [(5, 8), (8, 5), (7, 7), (4, 4)])
def test_the_flips_are_reflections_and_an_odd_middle_stays_put(shape):
    """Both flips against numpy's own reversal, including the odd-size middle line.

    `roiHeight/2` and `roiWidth/2` are integer divisions, so an odd-sized image keeps its
    middle row and column exactly where they were — which for a reflection is the same answer
    `[::-1]` gives, and that agreement is the assertion.
    """
    rng = np.random.default_rng(shape[0] * 31 + shape[1])
    a = rng.integers(0, 256, shape).astype(np.uint8)
    plane = image_processor.Plane(a.copy(), GRAY8)
    image_processor.flip_vertical(plane)
    assert np.array_equal(plane.pixels, a[::-1])
    plane = image_processor.Plane(a.copy(), GRAY8)
    image_processor.flip_horizontal(plane)
    assert np.array_equal(plane.pixels, a[:, ::-1])


def test_flip_horizontal_canonicalises_a_nan_and_flip_vertical_does_not():
    """`FloatProcessor.getPixel` is `Float.floatToIntBits`, which collapses every NaN to one.

    So the two flips disagree about a negative NaN, and only on the columns actually swapped.
    ij1's, not this port's, and reproduced rather than smoothed over — the odd-width middle
    column is what makes the difference observable rather than theoretical.
    """
    assert "return Float.floatToIntBits(pixels[y*width+x]);" in (
        IJ1 / "ij" / "process" / "FloatProcessor.java").read_text(encoding="utf-8")
    negative_nan = np.array([-np.nan], dtype=np.float32)
    a = np.tile(negative_nan, (1, 3)).astype(np.float32)
    plane = float_plane(a.copy())
    image_processor.flip_vertical(plane)
    assert np.all(np.signbit(plane.pixels)), "a vertical flip moves the raw float"
    plane = float_plane(a.copy())
    image_processor.flip_horizontal(plane)
    assert not np.signbit(plane.pixels[0, 0]) and not np.signbit(plane.pixels[0, 2])
    assert np.signbit(plane.pixels[0, 1]), "the middle column of an odd width is not swapped"


# ===========================================================================
# 8. `Custom Filter...`'s unmeasured arm, which no cell reaches
# ===========================================================================

def _filtered(subject_pixels, filter_pixels):
    """One `Custom Filter...` click with a purpose-built filter image, through the registry."""
    for imp in list(WindowManager.images):
        WindowManager.remove_image(imp)
    fft_custom_filter.reset()
    subject = ImagePlus.from_array("subject", subject_pixels)
    subject.show()
    ImagePlus.from_array("flt", filter_pixels).show()
    WindowManager.set_current_image(subject)
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_fft_invariant_rows"
    macro.set_options(SUPPRESS)
    try:
        executer.run("Custom Filter...")
    finally:
        macro.set_options(None)
    assert IJ.logs == [] and not macro.aborted()
    return subject.plane().copy()


def test_an_all_pass_filter_is_the_identity_and_a_low_pass_one_is_not(tmp_path):
    """The arm the reference never reached, graded on a property instead of a cell.

    An 8-bit filter of 255 everywhere multiplies every frequency by `255/255.0`, so the round
    trip — mirror, transform, multiply, inverse, crop, `convertToByte(true)` — must return the
    image unchanged. A centred disc keeps only the low frequencies, so it must reduce the
    standard deviation of white noise. Both are stated as properties a truncated
    implementation fails: dropping the inverse transform breaks the first, and dropping
    `customFilter`'s quadrant swap breaks the second.
    """
    cs.precondition("a", tmp_path)
    rng = np.random.default_rng(5)
    noise = rng.integers(0, 256, (40, 48)).astype(np.uint8)
    size = 128
    yy, xx = np.mgrid[0:size, 0:size]
    disc = ((((yy - size // 2) ** 2 + (xx - size // 2) ** 2) < 64) * 255).astype(np.uint8)

    assert np.array_equal(_filtered(noise.copy(), np.full((64, 64), 255, np.uint8)), noise)
    blurred = _filtered(noise.copy(), disc)
    assert not np.array_equal(blurred, noise)
    assert blurred.std() < 0.7 * noise.std()


def test_the_rgb_arm_refuses_by_name_rather_than_guessing_a_brightness(tmp_path):
    """`newFHT:98-102` is `ColorProcessor.getBrightness`, which this port does not have.

    A refusal **inside** a built row, which is `animator._hyperstack_fog`'s position and
    `executer.is_built`'s rule: the label runs, and a shape PyFiji cannot show raises by name.
    The sentence is graded against the same pair named from the other end of the submenu.
    """
    from pyfiji.ij1 import shortfall
    assert "ColorProcessor.getBrightness" in fft_custom_filter.NOT_TRANSCRIBED["rgb"]
    assert "ColorProcessor.getBrightness" in fft.NOT_TRANSCRIBED["rgb"]
    cs.precondition("a", tmp_path)
    for imp in list(WindowManager.images):
        WindowManager.remove_image(imp)
    from pyfiji.ij1.image_plus import COLOR_RGB
    rgb = ImagePlus.from_array("rgb", np.zeros((8, 8), np.uint32), image_type=COLOR_RGB)
    subject = fft_custom_filter.FFTCustomFilter()
    subject.imp = rgb
    with pytest.raises(shortfall.NotTranscribed, match="ColorProcessor.getBrightness"):
        subject.new_fht(rgb.processor())
