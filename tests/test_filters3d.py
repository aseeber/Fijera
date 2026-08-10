"""PyFiji's five 3D filters against ij1 1.54p's own, cell for cell.

The reference is `docs/wayfinder/filters3d-reference.tsv` — 734 rows measured by
`tools/filters3d_reference.js`, which drives `ij.plugin.Filters3D`,
`ij.process.StackProcessor`, `ij.util.ArrayUtil` and `ij.ImageStack` under the bundled
JRE's `jjs` with **no Fiji running and no file opened**. Findings in
`docs/wayfinder/filters3d.md` (#88).

Three tiers, failing differently on purpose, the arrangement `test_find_maxima.py`,
`test_file_saver.py` and `test_gaussian_blur.py` share:

- **Against the committed reference** — one test per group over every cell, plus a test of
  the reference's own *shape*, because a reference that has quietly lost a column still
  reports that every cell agrees. Runs anywhere: it needs neither Fiji nor anything under
  `build/`, because both sides build the specimens from a recipe and each row carries the
  digest that proves it.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference
  in front of it: that a radius under 1 is the identity, that the edge rule shrinks the
  divisor rather than padding, that the variance squares in float32, and that `size` is
  not the array's length.
- **The named absences** — that the hyperstack arm refuses by name, that the five rows run
  where three neighbouring filters still refuse, and what the sort's NaN ties cannot say.
"""
from __future__ import annotations

import csv
import math
import pathlib
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import filters3d_survey as f3s                                      # noqa: E402

from pyfiji.ij1 import array_util, executer, filters3d               # noqa: E402
from pyfiji.ij1 import image_plus, image_stack, prefs                # noqa: E402
from pyfiji.ij1 import stack_processor                               # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

REF = f3s.read_reference()
GROUPS = sorted({r["group"] for r in REF})

#: Every 32-bit specimen carries an infinity or a NaN, so `invalid value encountered` is
#: expected arithmetic and says nothing. Suppressed at the module level rather than per
#: test, so a *new* warning is still visible in the run.
pytestmark = pytest.mark.filterwarnings("ignore:invalid value encountered")


def _env() -> dict[str, str]:
    """`filters3d-env.tsv` as a dict — what the reference run's own environment was."""
    with f3s.ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def _stack(name: str) -> image_stack.Stack:
    bits = f3s.SPECIMENS[name][0]
    return image_stack.Stack.of(f3s.build(name), image_stack.IMAGE_TYPE[bits])


# ---------------------------------------------------------------------------
# 1. against the committed reference
# ---------------------------------------------------------------------------
def test_the_recipes_still_make_the_voxels_the_reference_measured():
    """`in_md5`, the join between the two languages' specimen builders.

    A filter reference cannot start from a file PyFiji reads: `Filters3D` reads
    `Prefs.getThreads()` and resolving `ij.io.Opener` would load this machine's
    `IJ_Prefs.txt` (#89's correction to `measuring.md` §3). So both sides build from the
    same fill recipe and this column is what says they agree — the check that turns a
    recipe edit into a red digest instead of a silent re-baselining of 734 rows.

    **Both recipes**, volumes and `stats` arrays: the fifteen `ArrayUtil` inputs are
    joined the same way, and leaving them out is how sixty rows would drift unnoticed.
    """
    for name in f3s.SPECIMENS:
        rows = [r for r in REF if r["specimen"] == name]
        assert rows, f"no reference row for {name}"
        assert {r["in_md5"] for r in rows} == {f3s.digest(f3s.build(name))}, name
    for name in f3s.STATS:
        rows = [r for r in REF if r["specimen"] == name]
        assert rows, f"no reference row for stats input {name}"
        assert {r["in_md5"] for r in rows} == {
            f3s.digest(f3s.build_stats(name)[1])}, name


@pytest.mark.parametrize("group", GROUPS)
def test_every_cell_agrees_with_ij1(group):
    """One test per group, so a failure names which part of the class moved.

    `pyfiji_row` is `--compare`'s own driver, shared deliberately: two spellings of *how a
    row is driven* is how a suite and its survey come to disagree about what passed.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows, group
    for row in rows:
        got = f3s.pyfiji_row(row)
        for column in f3s.RESULT_COLUMNS:
            assert str(got.get(column)) == str(row[column]), (
                f'{group} {row["specimen"]} {row["door"]} filter={row["filter"]} '
                f'r={row["radx"]}/{row["rady"]}/{row["radz"]} '
                f'threads={row["threads"]} z={row["zmin"]}:{row["zmax"]}: {column}')


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has lost a column still reports that every cell agrees.

    So the shape is pinned: how many rows, which groups, and that the sweeps a
    disagreement would have to hide inside are all present. The radius list is the
    load-bearing one — **0.5 and 1.2 both**, because those two are the whole of the
    `ceil` sizes the box / `1/r²` fills it finding, and neither is reachable from the
    other.
    """
    assert len(REF) == 734
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {"chunk": 54, "create": 12, "kernel": 22, "rgb": 20, "stats": 60,
                      "sweep": 408, "threads": 54, "voxel": 104}

    sweep = [r for r in REF if r["group"] == "sweep"]
    radii = sorted({(float(r["radx"]), float(r["rady"]), float(r["radz"]))
                    for r in sweep})
    assert radii == sorted(f3s.RADII)
    assert (0.5, 0.5, 0.5) in radii, "the radius that builds a 27-cell identity kernel"
    assert (1.0, 1.0, 30.0) in radii, "smFRETanalyzer's own call"
    assert (0.0, 0.0, 3.0) in radii, "and a z-only mean, which is a different filter"
    # Every specimen but `rgb`, which has its own group so that `insize` is a column of
    # rows where it is 0 rather than only of rows where it is not.
    assert {r["specimen"] for r in sweep} == set(f3s.SPECIMENS) - {"rgb"}
    assert {int(r["filter"]) for r in sweep} == {10, 11, 12, 13, 14, 15}, (
        "five statistics plus MAXLOCAL, whose rows are the NULL the door returns")

    # The `kernel` group is the sweep's nine radii plus eleven the sweep cannot reach —
    # 0.1 and 0.9 (both identities), the three single-axis unit radii, 1.2 (radius 1's
    # filter in a 125-cell box), and four anisotropic fans.
    kernel = [r for r in REF if r["group"] == "kernel"]
    assert len(kernel) == 22 and len({(r["radx"], r["rady"], r["radz"])
                                      for r in kernel}) == 22
    # **The two the mutation pass asked for**, without which the float32 square at
    # `StackProcessor.java:227-229` is unobservable — every other radius here has a
    # float32 square exact enough that a float64 one would agree.
    assert {r["radx"] for r in kernel} >= {"1e-30", repr(math.sqrt(3))}

    threads = [r for r in REF if r["group"] == "threads"]
    assert sorted({int(r["threads"]) for r in threads}) == [1, 2, 3, 5, 9, 24], (
        "1 makes dec == depth, 9 makes it 1 on deep8, and 24 leaves 15 threads idle")

    chunk = [r for r in REF if r["group"] == "chunk"]
    assert any(int(r["zmin"]) < 0 for r in chunk), "the zmin<0 clip at :281-282"
    assert any(int(r["zmax"]) > int(r["d"]) for r in chunk), "the zmax>size clip"
    assert any(r["zmin"] == r["zmax"] for r in chunk), "and an empty chunk"

    voxel = [r for r in REF if r["group"] == "voxel"]
    assert {int(r["bits"]) for r in voxel} == {8, 16, 32, 24}
    # 22 decimal values and 4 bit patterns, over four bit depths — and the bit patterns
    # are a separate column because a NaN has no decimal spelling that survives a round
    # trip and `-0.0` shares `0.0`'s.
    assert len({r["value"] for r in voxel} - {"-"}) == 22
    assert {r["valuebits"] for r in voxel} - {"-"} == {
        "7fc0dead", "7f800000", "ff800000", "80000000"}
    # `roundtrip` is the instrument's own witness: Nashorn carried every payload through
    # `float -> JS number -> setVoxel` untouched, so the 32-bit NaN rows are about ij1.
    assert all(r["roundtrip"] == r["valuebits"] for r in voxel)


def test_the_comparison_reads_every_column_the_reference_records():
    """The two column lists, checked against the reference's own header.

    `RESULT_COLUMNS` plus the input and parameter columns has to be the whole header, or a
    column the generator writes is one nothing reads — which is the failure mode this
    file's docstring is about, one level up.
    """
    header = set(REF[0])
    described = set(f3s.RESULT_COLUMNS) | set(f3s.INPUT_COLUMNS) | {
        "group", "door", "filter", "radx", "rady", "radz", "threads", "zmin", "zmax",
        "value", "valuebits", "roundtrip", "note"}
    assert header == described, header.symmetric_difference(described)


def test_the_environment_table_records_the_run_as_preference_free():
    """`ijPrefs` empty **before and after**, which is stronger than a promise.

    #89 measured `Prefs.intelByteOrder` both ways because its reference could not avoid
    loading the file; #87 avoided loading it and recorded the absence; this run needs the
    same absence for a sharper reason. `Prefs.getThreads()` is not decoration here — it is
    the divisor of `dec = ceil(depth/n_cpus)`, so a loaded file would have chunked the
    team's way silently.
    """
    env = _env()
    assert env["prefs.loaded"] == "false"
    assert env["prefs.ijPrefsSizeBefore"] == "0"
    assert env["prefs.ijPrefsSizeAfter"] == "0"
    assert env["prefs.propsSizeBefore"] == env["prefs.propsSizeAfter"] == "0"
    assert env["threads.fieldInit"] == "0", (
        "the static's initialiser, read before anything could cache a value into it")
    assert env["jar"] == "ij-1.54p.jar"
    assert int(env["rows"]) == len(REF)
    assert int(env["rows.threw"]) == 0
    assert int(env["rows.null"]) == 3, "MAXLOCAL through Filters3D.filter, three times"
    assert int(env["specimens"]) == len(f3s.SPECIMENS)
    assert int(env["stats"]) == len(f3s.STATS)


def test_the_thread_count_decides_the_chunking_and_reaches_no_voxel():
    """The `threads` group as the control it is, asserted here rather than only compared.

    `dec = ceil(depth/n_cpus)` moves with the preference and `deep8`'s nine slices give
    `dec` = 9, 5, 3, 2, 1 at 1, 2, 3, 5 and 9 threads — five different partitions of one
    stack. Every one has to produce the same bytes, on three specimens and three
    statistics, or a single-threaded transcription is not licensed.

    And the chunking really does move, which is asserted from the arithmetic rather than
    assumed: the whole point is that a *visible* difference in the partition makes *no*
    difference to the pixels.
    """
    rows = [r for r in REF if r["group"] == "threads"]
    by_case: dict[tuple[str, str], set[str]] = {}
    for row in rows:
        by_case.setdefault((row["specimen"], row["filter"]), set()).add(row["out_md5"])
    assert len(by_case) == 9, "three specimens x three statistics"
    for case, digests in by_case.items():
        assert len(digests) == 1, f"{case} differs across thread counts: {digests}"

    depth = f3s.SPECIMENS["deep8"][1]
    partitions = {tuple(range(0, n * math.ceil(depth / n), math.ceil(depth / n)))
                  for n in (1, 2, 3, 5, 9, 24)}
    assert len(partitions) == 6, (
        "six thread counts, six different chunk partitions of deep8 — so the byte "
        "identity above is a measurement and not a tautology")


def test_the_chunks_always_cover_the_stack_whatever_the_thread_count():
    """`dec * n_cpus >= depth`, which is why no slice is ever left unfiltered.

    `dec = ceil(depth/n_cpus)` and the loop runs `k < n_cpus`, so the union of
    `[dec*k, dec*(k+1))` covers `[0, dec*n_cpus)` and `filter3D` clips the tail. Checked
    over every depth and thread count that could arise rather than only the reference's,
    because this is the one property the transcription's single-threaded loop depends on.
    """
    for depth in range(1, 40):
        for n_cpus in range(1, 33):
            dec = math.ceil(depth / n_cpus)
            covered = set()
            for k in range(n_cpus):
                covered |= set(range(max(0, dec * k), min(depth, dec * (k + 1))))
            assert covered == set(range(depth)), (depth, n_cpus)


def test_the_call_shape_smfretanalyzer_uses_filters_a_whole_stack():
    """`Filters3D.filter(image.getStack(), Filters3D.MEAN, 1, 1, n)` — the one call site.

    A `Stack` in, a new `Stack` out, the same shape and bit depth, and the input
    untouched. Asserted at the shape rather than at the pixels, which the 408 sweep rows
    do — this is the arity and the ownership, which no reference row states.
    """
    st = _stack("deep8")
    before = f3s.digest(st.volume())
    out = filters3d.filter(st, filters3d.MEAN, 1, 1, 30)
    assert out is not st
    assert (out.size(), out.height, out.width) == (st.size(), st.height, st.width)
    assert out.bit_depth == st.bit_depth == 8
    assert f3s.digest(st.volume()) == before, (
        "the grayscale arm does not touch its input; the RGB one empties it")


def test_the_rgb_arm_empties_the_stack_it_was_given():
    """`splitRGB(stack, false)`, and it is one character from being harmless.

    `inc = keepSource?1:0` keeps `slice` at 1 forever and `deleteSlice(1)` runs once per
    slice, so a public static that looks pure consumes its argument. Every row of the
    reference's `rgb` group records `insize` after the call; this is the same fact stated
    where a reader of `filters3d.py` will look for it.
    """
    st = _stack("rgb")
    assert st.size() == 4
    out = filters3d.filter(st, filters3d.MEAN, 1, 1, 1)
    assert st.size() == 0, "splitRGB(stack, False) deleted every slice"
    assert out.size() == 4 and out.bit_depth == 24


def test_the_five_rows_run_where_three_neighbouring_filters_still_refuse():
    """`Filters3D implements PlugIn`, so no `PlugInFilterRunner` is owed.

    The registration and the mechanism table together, because the interesting claim is
    the *contrast*: `Find Maxima...`, `Save As ▸ Tiff...` and `Gaussian Blur...` all have
    their arithmetic transcribed and all three rows still refuse, and these five do not,
    for a reason that is about the interface and not about the arithmetic.

    The table's *size* used to be asserted here too, and #95 broke it by adding two entries
    that have nothing to do with `Filters3D` — `CONTEXT.md`'s thirty-second caution, on a count
    copied into a file whose subject is something else. **The roster of mechanism names went
    the same way in #143**, for the same reason one step further out: it was frozen here and in
    four other files, so a row learning what it waits on broke five tests whose subject was
    something else. What stays is the part this ticket owns — none of these five rows is in the
    table — and the registration, which now reads the class out of `MENU_COMMAND` where it used
    to be typed in `executer._register_builtins`.
    """
    for label, argument in filters3d.MENU_ROWS.items():
        factory, arg = executer.COMMANDS[label]
        assert factory is filters3d.MENU_COMMAND is filters3d.Filters3D, label
        assert arg == argument, label
        assert label not in executer.MECHANISM_GAPS, label
    assert set(filters3d.MENU_ROWS.values()) == set(filters3d.ARGUMENTS), (
        "every props argument has a dispatch arm and no arm is unreachable")


# ---------------------------------------------------------------------------
# 2. against nothing at all — the rules a reference does not teach
# ---------------------------------------------------------------------------
def test_a_radius_below_one_is_the_identity_and_the_box_is_still_three_wide():
    """The plugin's own FIXME, answered: *"should the x/y radius be 0.5?"*

    `vx = ceil(radx)` sizes the box and `i²/radx² <= 1` fills it, so 0.5 gives a 3x3x3
    box with **one** cell set. 0.9 too. So a 0.5 radius is not a gentler filter than 1 —
    it is no filter at all, and 27 tests per voxel to decide that.
    """
    for radius in (0.1, 0.5, 0.9):
        kernel = stack_processor.create_kernel_ellipsoid(radius, radius, radius)
        assert kernel.shape == (3, 3, 3), radius
        assert kernel.sum() == 1, radius
        assert kernel[1, 1, 1] == 1, radius
    # And a radius of exactly 0 gets there by the other route: `rx2` is set to 0 rather
    # than `1/0`, so `dist` is 0 in a one-cell box.
    zero = stack_processor.create_kernel_ellipsoid(0, 0, 0)
    assert zero.shape == (1, 1, 1) and zero.sum() == 1


def test_a_radius_of_one_point_two_is_radius_ones_filter_in_a_125_cell_box():
    """The gap between the two decisions, at its widest.

    `ceil(1.2)` is 2, so the box is 5x5x5; `1/1.44` admits only `i²+j²+k² <= 1.44`, which
    is the same seven cells radius 1 admits. 118 of the 125 cells can never be accepted
    and are tested per voxel anyway.
    """
    one = stack_processor.create_kernel_ellipsoid(1, 1, 1)
    wide = stack_processor.create_kernel_ellipsoid(1.2, 1.2, 1.2)
    assert one.shape == (3, 3, 3) and one.sum() == 7
    assert wide.shape == (5, 5, 5) and wide.sum() == 7
    assert set(map(tuple, stack_processor.kernel_offsets(one))) == \
        set(map(tuple, stack_processor.kernel_offsets(wide)))


def test_the_smfret_kernel_is_a_z_line_with_four_arms_and_not_a_z_only_mean():
    """`(1, 1, 30)` against `(0, 0, 30)`, which the ticket conflated.

    At `radz=30`, `k²/900 <= 1 - (i²+j²)` admits the four in-plane arms only at `k=0`,
    because `1 - k²/900 < 1` everywhere else. So the kernel is the 61-voxel z line plus
    a plus at the centre slice: **65** cells, not 61 and not 549.
    """
    kernel = stack_processor.create_kernel_ellipsoid(1, 1, 30)
    assert kernel.shape == (61, 3, 3)
    assert kernel.size == 549
    assert kernel.sum() == 65
    assert kernel[30].sum() == 5, "the centre slice is the six-neighbour plus in 2-D"
    assert all(kernel[k].sum() == 1 for k in range(61) if k != 30)
    z_only = stack_processor.create_kernel_ellipsoid(0, 0, 30)
    assert z_only.sum() == 61 and z_only.shape == (61, 1, 1)


def test_the_edge_rule_shrinks_the_divisor_rather_than_padding_the_samples():
    """`getNeighborhood` appends only in-bounds voxels and `setSize(index)` follows.

    So the first frame of a movie is averaged over fewer frames than the middle, and
    every `scipy.ndimage` padding mode is a different filter: `nearest`, `reflect` and
    `wrap` all keep the divisor and change the samples.

    Checked on `two8`, where **every** voxel is a z-edge voxel, against the mean computed
    by hand from the shrunken neighbourhood.
    """
    volume = f3s.build("two8").astype(np.float64)
    st = _stack("two8")
    out = filters3d.filter(st, filters3d.MEAN, 0, 0, 1, threads=1)
    for z in (0, 1):
        for y in range(st.height):
            for x in range(st.width):
                samples = [volume[zz, y, x] for zz in (z - 1, z, z + 1)
                           if 0 <= zz < 2]
                assert len(samples) == 2, "no voxel of a two-slice stack has three"
                want = int(math.floor(sum(samples) / len(samples) + 0.5))
                assert out.get_voxel(x, y, z) == want, (x, y, z)


def test_the_variance_squares_in_float32_and_a_float64_one_is_a_different_number():
    """`total2 += values[i]*values[i]` is a **float** multiply (`ArrayUtil.java:135`).

    At 1e7 a float32 square is wrong by about 1e7 while `total*total/size` is exact, so
    the difference of the two is dominated by that error and comes back **negative** for
    three samples whose true variance is 1/3. A transcription that squared in float64 is
    more accurate and disagrees with ij1 by six orders of magnitude.
    """
    values = np.array([1e7, 1e7 + 1, 1e7], dtype=np.float32)
    got = array_util.get_variance(values.reshape(-1, 1), np.array([3]))[0]
    assert got < -1e6, got

    total = np.float64(values[0]) + np.float64(values[1]) + np.float64(values[2])
    wide = sum(np.float64(v) * np.float64(v) for v in values)
    stable = (wide - total * total / 3) / 2
    assert 0.3 < stable < 0.4, "the float64 square gives the true answer"
    assert abs(got - stable) > 1e6, "and it is not ij1's"


def test_size_is_not_the_arrays_length_and_the_sort_branch_depends_on_it():
    """`ArrayUtil` keeps `size` beside the array, and `getNeighborhood` makes them differ.

    Every statistic reads the first `size` entries and ignores the tail — so a 999 parked
    past the end changes nothing — and `sort()` takes its copying branch (`:76-83`),
    which leaves that tail where it was.
    """
    tab = array_util.ArrayUtil(np.array([10.0, 20.0, 30.0, 999.0, -999.0],
                                        dtype=np.float32))
    tab.set_size(3)
    assert tab.get_mean() == 20.0
    assert tab.get_maximum() == 30.0
    assert tab.get_minimum() == 10.0
    assert tab.median_sort() == 20.0
    # The head is sorted; the tail is untouched, which is the branch and not a detail.
    assert list(tab.values) == [10.0, 20.0, 30.0, 999.0, -999.0]

    unsorted = array_util.ArrayUtil(np.array([30.0, 10.0, 20.0, 999.0], dtype=np.float32))
    unsorted.set_size(3)
    assert unsorted.median_sort() == 20.0
    assert list(unsorted.values) == [10.0, 20.0, 30.0, 999.0]


def test_the_minimum_is_seeded_from_index_zero_so_a_nan_there_wins():
    """`double min = values[0]` and then `values[i] < min`, which NaN always fails.

    Both halves, because they are the same line read twice: a NaN at index 0 is never
    replaced, and a NaN anywhere else never replaces anything. `nanfirst` and `nanmid`
    are the reference rows; this is the rule they pin.
    """
    payload = struct.unpack("<f", struct.pack("<I", 0x7FC0DEAD))[0]
    first = np.array([payload, 1.0, 2.0, 3.0], dtype=np.float32).reshape(-1, 1)
    mid = np.array([1.0, payload, 2.0, 3.0], dtype=np.float32).reshape(-1, 1)
    size = np.array([4])
    assert math.isnan(array_util.get_minimum(first, size)[0])
    assert math.isnan(array_util.get_maximum(first, size)[0])
    assert array_util.get_minimum(mid, size)[0] == 1.0
    assert array_util.get_maximum(mid, size)[0] == 3.0
    # And the payload survives the widening to double, so it is the *sample* that is
    # returned rather than a fresh NaN.
    assert np.float32(array_util.get_minimum(first, size)[0]).view(np.uint32) == 0x7FC0DEAD


def test_the_sort_puts_negative_zero_before_zero_and_every_nan_last():
    """`Arrays.sort(float[])` is a **total** order, not a `<` order.

    `-0.0 < 0.0` and NaN last, whatever its sign — which `Float.compare`'s
    canonicalisation gives and a plain comparison sort does not. The `zeros` reference row
    is a median of `[-0.0, 0.0, -0.0]` that comes back **-0.0**, and it is the only thing
    that separates the two.
    """
    tab = array_util.ArrayUtil(np.array([-0.0, 0.0, -0.0], dtype=np.float32))
    answer = tab.median_sort()
    assert np.float64(answer).view(np.uint64) == 0x8000000000000000, "-0.0, not 0.0"
    assert [np.float32(v).view(np.uint32) for v in tab.values] == [
        0x80000000, 0x80000000, 0x00000000]

    payload = struct.unpack("<f", struct.pack("<I", 0x7FC0DEAD))[0]
    negative_nan = struct.unpack("<f", struct.pack("<I", 0xFFC00000))[0]
    both = array_util.ArrayUtil(np.array([payload, 5.0, negative_nan, 1.0],
                                        dtype=np.float32))
    both.median_sort()
    assert [np.float32(v).view(np.uint32) for v in both.values[:2]] == [
        0x3F800000, 0x40A00000], "1.0 then 5.0, with both NaNs past them"


@pytest.mark.filterwarnings("ignore:overflow encountered")
def test_the_even_median_is_a_float32_add_and_a_float32_multiply():
    """`0.5f * (values[size/2-1] + values[size/2])`, widened to double only on the way out.

    So it is not the float64 mean of the middle pair, and a specimen where the pair's sum
    overflows float32 is where the two part company.
    """
    big = np.float32(3.0e38)
    tab = array_util.ArrayUtil(np.array([big, big], dtype=np.float32))
    assert math.isinf(tab.median_sort()), (
        "the float32 sum overflows before the 0.5 can halve it")
    wide = (np.float64(big) + np.float64(big)) * 0.5
    assert math.isfinite(wide), "where a float64 pair mean is finite"


def test_the_variance_output_is_always_32_bit_whatever_went_in():
    """`ImageStack.create(w, h, d, 32)` at `Filters3D.java:92`, and only for VAR.

    The other four keep `stackorig.getBitDepth()`. So a variance of an 8-bit movie is a
    float stack — which is what lets `getVariance`'s negative answers survive at all,
    since `setVoxel`'s 32-bit arm has no clamp.
    """
    for which, want in ((filters3d.MEAN, 8), (filters3d.MEDIAN, 8), (filters3d.MIN, 8),
                        (filters3d.MAX, 8), (filters3d.VAR, 32)):
        out = filters3d.filter(_stack("plain8"), which, 1, 1, 1, threads=1)
        assert out.bit_depth == want, which


def test_the_public_static_returns_none_for_the_sixth_filter():
    """`Filters3D.filter`'s `if` at `:90` lists five, `filter3D`'s switch has six.

    So `MAXLOCAL` is reachable one layer down and not through the door — `res` is never
    assigned and ij1 returns a bare `null`, which is three reference rows and would be a
    `NullPointerException` in `setStack` one line later.
    """
    assert filters3d.filter(_stack("plain8"), filters3d.MAXLOCAL, 1, 1, 1) is None
    assert filters3d.MAXLOCAL not in filters3d.FILTERS
    assert stack_processor.FILTER_MAXLOCAL in stack_processor.STATISTICS
    # And it computes, through the layer that has the arm.
    st = _stack("plain8")
    out = image_stack.create(st.width, st.height, st.size(), 8)
    stack_processor.StackProcessor(st).filter3D(out, 1, 1, 1, 0, st.size(),
                                                stack_processor.FILTER_MAXLOCAL)
    assert out.volume().max() > 0, "some voxel is a local maximum"


def test_a_new_rgb_stacks_first_slice_is_opaque_and_the_rest_are_not():
    """`ImageStack.create` fills slice 1 from a processor and the rest with zeros.

    `NewImage.createStack` copies the first slice's pixels forward only
    `if (fill==FILL_WHITE||fill==FILL_RAMP)` (`NewImage.java:104-105`), and
    `ImageStack.create` asks for `FILL_BLACK`. For 8, 16 and 32 bits black *is* zero and
    the asymmetry is invisible; RGB black is `0xff000000`, so it is not.
    """
    rgb = image_stack.create(3, 2, 3, 24)
    assert (rgb.get_pixels(1) == 0xFF000000).all()
    assert (rgb.get_pixels(2) == 0).all()
    assert (rgb.get_pixels(3) == 0).all()
    for bits in (8, 16, 32):
        plain = image_stack.create(3, 2, 3, bits)
        assert (plain.volume() == 0).all(), bits


def test_create_reports_a_range_it_scanned_for_two_bit_depths_and_a_sentinel_for_two():
    """`ImagePlus.getStack`'s `update(ip)` against `create`'s own two lines.

    8- and 24-bit stacks arrive with `0`/`255` — `ByteProcessor`'s and
    `ColorProcessor`'s field initialisers, copied by `update`, never scanned. 16- and
    32-bit stacks then have both overwritten with `Double.MAX_VALUE`/`0.0`
    (`ImageStack.java:655-658`). One method, two answers.
    """
    for bits in (8, 24):
        st = image_stack.create(4, 3, 2, bits)
        assert (st.dmin, st.dmax) == (0.0, 255.0), bits
    for bits in (16, 32):
        st = image_stack.create(4, 3, 2, bits)
        assert (st.dmin, st.dmax) == (image_stack.DOUBLE_MAX, 0.0), bits


def test_the_coercion_clamps_before_rounding_and_the_two_arms_disagree_at_255_5():
    """One input, two arms, two answers — the clamp order made visible.

    255.5 into an 8-bit stack is clamped to 255 first and then `(byte)(255+0.5)` is 255.
    Into a 16-bit stack nothing clamps and `(short)(255.5+0.5)` is **256**. And NaN takes
    neither clamp on either arm, so `(int)(NaN+0.5)` is 0 rather than the 255 a
    `nan_to_num`-then-clip would give.
    """
    assert image_stack.coerce(255.5, 8) == 255
    assert image_stack.coerce(255.5, 16) == 256
    assert image_stack.coerce(254.5, 8) == 255 and image_stack.coerce(254.49, 8) == 254
    assert image_stack.coerce(127.5, 8) == 128, "+0.5 then truncate, not round-half-even"
    assert image_stack.coerce(float("nan"), 8) == 0
    assert image_stack.coerce(float("nan"), 16) == 0
    assert image_stack.coerce(float("inf"), 8) == 255
    assert image_stack.coerce(float("-inf"), 8) == 0
    # 32-bit has no clamp at all, which is what lets a negative variance reach a pixel.
    assert image_stack.coerce(-1e9, 32) == np.float32(-1e9)
    assert math.isnan(float(image_stack.coerce(float("nan"), 32)))
    # And 24-bit truncates toward zero and saturates, with no clamp in front of it.
    assert image_stack.coerce(float("inf"), 24) == 0x7FFFFFFF
    assert image_stack.coerce(float("-inf"), 24) == 0x80000000


def test_the_merge_forces_the_alpha_byte_and_the_blur_does_not():
    """Two RGB filters in one menu, two answers about the same byte.

    `ColorProcessor.setRGB` writes `0xff000000` unconditionally
    (`ColorProcessor.java:578`), so a `Mean 3D...` of an RGB stack loses an alpha of 0.
    `Gaussian Blur...` keeps it, because `ColorProcessor.setPixels` writes one channel at
    a time through `resetMask`. The contrast is the finding; #87's own test asserts the
    other half.
    """
    volume = f3s.build("rgb")
    assert (volume == 0x00FFFFFF).any(), "the specimen has an alpha-0 voxel"
    out = filters3d.filter(_stack("rgb"), filters3d.MEAN, 0, 0, 0, threads=1)
    packed = out.volume()
    assert (packed >> 24 == 0xFF).all(), "every merged voxel is opaque"
    # And with a zero radius the *colour* is untouched, so the alpha is the only change.
    assert (packed & 0x00FFFFFF).tolist() == (volume & 0x00FFFFFF).tolist()


def test_a_radius_underflows_its_own_square_and_widens_the_kernel():
    """`r2 = radx*radx` is a **float** multiply, and 1e-30's square is not a float32.

    It underflows to zero, so the `r2 != 0` guard fires on a radius that is *not* zero and
    `dist` loses that axis entirely — while `ceil(1e-30)` is still 1. An infinitesimal
    radius therefore gives a 3x3x3 kernel with **all 27 cells set**, which is a wider
    filter than radius 1's seven.

    The mutation pass asked for this row and for sqrt(3) below: the sweep's nine radii all
    have float32 squares exact enough that a float64 square would agree with every one, so
    without these two the cast at `:227-229` was unobservable.
    """
    tiny = stack_processor.create_kernel_ellipsoid(1e-30, 1e-30, 1e-30)
    assert tiny.shape == (3, 3, 3) and tiny.sum() == 27
    assert np.float32(1e-30) * np.float32(1e-30) == 0.0, "the square, not the radius"
    assert np.float64(1e-30) * np.float64(1e-30) != 0.0, "and float64 would not underflow"
    # The guard's *value* in the zero arm is unobservable, because `i*i` is 0 whenever
    # `vx` is 0 — what matters is that it is not `1/0`, which in ij1 would make `dist` a
    # NaN and empty the kernel.
    assert stack_processor.create_kernel_ellipsoid(0, 0, 0).sum() == 1


def test_the_radius_is_squared_in_float32_and_sqrt_three_is_where_it_shows():
    """float32's sqrt(3) squares **up** to exactly 3, so the inner cube's corners land inside.

    27 cells where the *exact* square of the same float32 radius gives 19: the eight cells
    the difference admits are the corners of the inner cube, where `i² + j² + k²` is
    exactly 3. One cast, eight cells, and one of only two radii in the reference that can
    see it.
    """
    narrowed = np.float32(math.sqrt(3))                 # what the dialog stores
    rounded = float(np.float32(narrowed) * np.float32(narrowed))
    exact = float(np.float64(narrowed) * np.float64(narrowed))
    assert rounded == 3.0, "the float32 product rounds up to exactly 3"
    assert exact < 3.0, "where the exact product of the same float32 is below it"
    kernel = stack_processor.create_kernel_ellipsoid(narrowed, narrowed, narrowed)
    assert kernel.shape == (5, 5, 5)
    assert kernel.sum() == 27, "and 19 if the square were computed in float64"
    # The eight cells the rounding admits are the corners of the inner cube, where
    # `i² + j² + k²` is exactly 3 and so `dist` is exactly 1.
    assert kernel[1, 1, 1] == kernel[3, 3, 3] == 1


def test_a_composite_with_slices_as_well_as_channels_is_not_refused():
    """`imp.isComposite() && imp.getNChannels()==imp.getStackSize()` — the exact test.

    A composite whose every slice is a channel is refused outright (`:40-43`); a composite
    with slices *as well as* channels goes on to `filterHyperstack`, where the
    multi-channel arm refuses **by name** instead. Two different refusals for two different
    reasons, and `isComposite()` alone would collapse them.

    Driven through `run`, because `:40-43` is `run`'s own line — the dialog goes through
    the macro-options branch so that the click path is walked whole.
    """
    from pyfiji.ij1 import macro
    volume = np.zeros((1, 2, 2, 4, 5), dtype=np.uint8)
    imp = image_plus.ImagePlus.from_array("comp4d", volume, composite=True)
    imp.set_dimensions(2, 2, 1)
    assert imp.composite and imp.n_channels == 2 and imp.stack_size() == 4
    before = len(IJ.logs)
    original = list(filters3d._radius)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    macro.set_options("x=1 y=1 z=1")
    try:
        with pytest.raises(filters3d.NotTranscribed) as excinfo:
            filters3d.Filters3D().run("mean")
    finally:
        macro.reset()
        filters3d._radius[:] = original
        WindowManager.set_current_image(None)
        WindowManager.remove_image(imp)
    assert "ChannelSplitter.split" in str(excinfo.value)
    assert not any("Composite color images not supported" in line
                   for line in IJ.logs[before:]), (
        "the refusal at :40-43 is the exact test, not isComposite() alone")


def test_the_dialog_narrows_each_radius_to_float32_before_storing_it():
    """`xradius = (float) gd.getNextNumber()` (`Filters3D.java:60-62`).

    The cast is **here**, before the kernel builder ever sees the number, so a radius typed
    as 2.7 is float32 2.7 and `createKernelEllipsoid`'s float multiply squares *that*. A
    transcription that stored the float64 value would square a different number.

    Driven through the macro-options branch, which is the one door a headless suite has
    into a `GenericDialog`: `show_dialog` disposes under options and `get_next_number`
    reads the options string by label key.
    """
    from pyfiji.ij1 import macro
    original = list(filters3d._radius)
    macro.set_options("x=2.7 y=0.1 z=30")
    try:
        assert filters3d.Filters3D().show_dialog("3D Mean") is True
        assert filters3d._radius[0] == float(np.float32(2.7)) != 2.7
        assert filters3d._radius[1] == float(np.float32(0.1)) != 0.1
        assert filters3d._radius[2] == 30.0
    finally:
        macro.reset()
        filters3d._radius[:] = original


def test_the_three_radii_persist_across_runs_and_across_the_five_rows():
    """`private static float xradius = 2, yradius = 2, zradius = 2` (`Filters3D.java:17`).

    Static, so a user who filters with z=30 and then opens `Median 3D...` is offered 30 —
    and **not** a preference, so it resets when Fiji restarts. Nothing writes it to
    `IJ_Prefs.txt`; `savePreferences` has no line for it.
    """
    assert filters3d._radius == [2.0, 2.0, 2.0], "ij1's field initialisers"
    original = list(filters3d._radius)
    try:
        filters3d._radius[:] = [1.0, 1.0, 30.0]
        assert filters3d._radius == [1.0, 1.0, 30.0]
    finally:
        filters3d._radius[:] = original
    assert "xradius" not in prefs.file_keys()
    assert not any(k.endswith("radius") for k in prefs.file_keys())


def test_get_threads_turns_a_stored_zero_into_this_machines_core_count():
    """Prefs.getThreads, Prefs.java:690-699 — and the default is not a value.

        if (threads<1 || threads>processors) threads = processors;

    So a stored 0, a stored 99 on an 8-core box, and no key at all all give the core
    count, and only a value in `1..processors` survives. The team's file has no `threads`
    key, because `savePreferences` writes it only `if (threads>1)`.
    """
    import os
    processors = os.cpu_count() or 1
    prefs.reset()
    try:
        assert prefs.get_threads() == processors, "no key, so the core count"
        prefs.set(prefs.THREADS, 1)
        assert prefs.get_threads() == 1
        prefs.set(prefs.THREADS, processors + 1000)
        assert prefs.get_threads() == processors, "above the core count is rejected"
        prefs.set(prefs.THREADS, 0)
        assert prefs.get_threads() == processors
    finally:
        prefs.reset()


def test_the_row_band_split_cannot_move_a_voxel():
    """PyFiji's own memory bound, checked against itself.

    `filter3D` processes rows in bands so that `nb x height x width x 4` bytes never all
    exist at once — 68 MB for the smFRET kernel on a 512x512 frame and 3.2 TB on the
    4302x2862 fixture. Each pixel's answer comes from the *input* stack, so the split
    cannot matter; this is the same argument ij1's z-chunking rests on, one axis over, and
    it deserves the same measurement rather than the same assurance.
    """
    original = stack_processor.BAND_BYTES
    digests = set()
    try:
        for band_bytes in (1, 64, 4096, original):
            stack_processor.BAND_BYTES = band_bytes
            out = filters3d.filter(_stack("f32"), filters3d.VAR, 1, 1, 2, threads=1)
            digests.add(f3s.digest(out.volume()))
    finally:
        stack_processor.BAND_BYTES = original
    assert len(digests) == 1, digests


# ---------------------------------------------------------------------------
# 3. the named absences
# ---------------------------------------------------------------------------
def test_the_hyperstack_arm_refuses_by_name_and_names_one_class():
    """ADR 0008: a transcription that guesses is worse than one that stops.

    **The refusal named two classes and now names one.** #88 wrote it as
    `ChannelSplitter.split` *and* `RGBStackMerge.mergeHyperstacks`; #90 built the second, so
    the message has to have stopped naming it — a refusal that goes on citing a class the
    repo has is the shape `executer.MECHANISM_GAPS`' docstring calls out, and it sends a
    reader looking for a transcription that already exists. So this asserts the *narrowing*
    and not merely that a refusal happened: `merge_channels` is importable and callable, and
    what is left is the splitter.

    The two decisions this file *can* make are still made: five dimensions is an error, and
    a single-channel hyperstack is `filter` on the whole stack.
    """
    from pyfiji.ij1 import rgb_stack_merge
    # Four dimensions, not five: `filter_hyperstack`'s own first test is
    # `getNDimensions()>4`, so a c/z/t stack with all three above 1 takes *that* branch and
    # never reaches the merge.
    imp = image_plus.ImagePlus.from_array(
        "hyper", np.zeros((1, 3, 2, 4, 5), dtype=np.uint8))
    imp.set_dimensions(2, 3, 1)
    assert imp.n_dimensions() == 4 and imp.n_channels == 2 and imp.is_hyperstack()
    with pytest.raises(filters3d.NotTranscribed) as excinfo:
        filters3d.filter_hyperstack(imp, filters3d.MEAN, 1, 1, 1)
    message = str(excinfo.value)
    assert "ChannelSplitter.split" in message and "HyperStackReducer" in message
    assert "Filters3D.java:129-137" in message
    # The half that is no longer missing, checked by *calling* it rather than by reading the
    # message: `mergeChannels(channels, false)` at `Filters3D.java:135` is exactly this.
    two = [image_plus.ImagePlus.from_array(
        f"c{i}", np.full((1, 1, 1, 4, 5), i, dtype=np.uint8)) for i in (1, 2)]
    merged = rgb_stack_merge.merge_channels(two, False)
    assert merged is not None and merged.n_channels == 2

    # And the five-dimensional arm, which is the decision this file *can* make.
    five = image_plus.ImagePlus.from_array(
        "5d", np.zeros((2, 3, 2, 4, 5), dtype=np.uint8))
    five.set_dimensions(2, 3, 2)
    assert five.n_dimensions() == 5
    before = len(IJ.logs)
    filters3d.filter_hyperstack(five, filters3d.MEAN, 1, 1, 1)
    assert any("5D hyperstacks" in line for line in IJ.logs[before:])


def test_a_single_channel_hyperstack_is_filtered_whole_rather_than_refused():
    """`:124-128`, the shortcut — one channel, so there is nothing to split or merge."""
    volume = np.arange(2 * 3 * 4 * 5, dtype=np.uint8).reshape(2, 3, 1, 4, 5)
    imp = image_plus.ImagePlus.from_array("single", volume)
    imp.set_dimensions(1, 3, 2)
    assert imp.is_hyperstack() and imp.n_channels == 1
    filters3d.filter_hyperstack(imp, filters3d.MEAN, 0, 0, 0)
    # A zero radius is the identity, so the shortcut is asserted on the *shape* surviving
    # the round trip rather than on new numbers.
    assert imp.dimensions() == (5, 4, 1, 3, 2)
    assert f3s.digest(imp.planes.array) == f3s.digest(volume)


def test_the_composite_refusal_comes_before_the_dialog():
    """`:40-43`, and it is the exact test rather than `isComposite()` alone.

    A composite whose channel count equals its stack size is refused; a composite with
    slices *as well as* channels goes on to `filterHyperstack`. Asserted through `run`,
    because the ordering — refuse, then ask for radii — is what a user notices.
    """
    volume = np.zeros((1, 1, 3, 4, 5), dtype=np.uint8)
    imp = image_plus.ImagePlus.from_array("comp", volume, composite=True)
    imp.set_dimensions(3, 1, 1)
    assert imp.n_channels == imp.stack_size() == 3
    before = len(IJ.logs)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    try:
        filters3d.Filters3D().run("mean")
    finally:
        WindowManager.set_current_image(None)
        WindowManager.remove_image(imp)
    assert any("Composite color images not supported" in line
               for line in IJ.logs[before:])


def test_an_unknown_argument_returns_before_touching_an_image():
    """`:37-38` — the `else` of the six-way chain is a bare `return`.

    So `IJ.run("Mean 3D...", ...)` with a typo'd argument is silent rather than an error,
    and `IJ.getImage()` at `:39` is never reached. Asserted with **no** image open, which
    is what makes the ordering visible: reaching `:39` would log *"There are no images
    open."*
    """
    before = len(IJ.logs)
    filters3d.Filters3D().run("mode")
    assert IJ.logs[before:] == [], "no error, because the chain returned first"


def test_the_dialog_title_is_not_the_menu_label():
    """`Mean 3D...` opens a dialog headed `3D Mean`, and the words are reversed.

    Two tables rather than one for that reason: `ARGUMENTS` carries `run`'s dialog titles
    and `ROWS` carries `IJ_Props.txt`'s menu labels, and deriving either from the other
    would be a pun on the word order that `Minimum 3D...`/`3D Minimum` happens to allow.
    """
    for label, argument in filters3d.MENU_ROWS.items():
        title, _which = filters3d.ARGUMENTS[argument]
        assert title != label
        assert title.startswith("3D ") and label.endswith(" 3D...")


def test_what_the_sorts_nan_ties_cannot_say():
    """The one residue, recorded rather than claimed to agree.

    Java's `DualPivotQuicksort.sort(float[])` moves NaNs to the end by **swapping** them
    with the last non-NaN element, so the relative order of two NaNs is the swap loop's
    and not their original order. PyFiji's sort is stable, which is a *choice* where ij1
    has a mechanism.

    It is unobservable unless one voxel's neighbourhood holds two NaNs *and* the median
    index lands among them — and no reference row does, which is what this asserts. When a
    specimen that does is added, this test is what says the answer is unmeasured.
    """
    for row in REF:
        if row["group"] == "sweep" and int(row["filter"]) == filters3d.MEDIAN:
            assert int(row["payloads"]) <= 1, (
                f'{row["specimen"]} has a median output with two NaN payloads, so the '
                f"sort's NaN tie is now observable — see filters3d.md §7")


def test_the_absent_default_leaves_the_output_slice_untouched():
    """`filter3D`'s switch has no `default:` (`StackProcessor.java:293-311`).

    So an unrecognised filter constant runs every loop and writes nothing: the output keeps
    whatever `ImageStack.create` put in it. Unreachable from `Filters3D.filter`, whose own
    `if` admits five, and reproduced as the same silence because `filter3D` is public.
    """
    st = _stack("plain8")
    out = image_stack.create(st.width, st.height, st.size(), 8)
    before = f3s.digest(out.volume())
    stack_processor.StackProcessor(st).filter3D(out, 1, 1, 1, 0, st.size(), 99)
    assert f3s.digest(out.volume()) == before
    assert 99 not in stack_processor.STATISTICS


def test_the_progress_bar_finishes_early_when_there_are_many_threads():
    """`if (zmin==0) IJ.showProgress(z+1, zmax)` — the chunk's own `zmax`.

    So only the first chunk reports, and it reports against its own end. At 24 threads on
    a 240-slice stack the bar fills after ten slices and then stops for the rest of the
    filter. That is what a user sees, so it is reproduced rather than corrected.
    """
    st = _stack("deep8")
    calls: list[tuple[int, int]] = []
    original = IJ.show_progress_index
    try:
        IJ.show_progress_index = lambda a, b: calls.append((a, b))
        filters3d.filter(st, filters3d.MEAN, 0, 0, 0, threads=3)
    finally:
        IJ.show_progress_index = original
    # depth 9 at 3 threads is dec == 3, so chunk 0 is slices 0..2 and reports 1/3, 2/3, 3/3.
    assert calls == [(1, 3), (2, 3), (3, 3)], (
        "nine slices filtered, three progress calls, and the last one says 'done'")
