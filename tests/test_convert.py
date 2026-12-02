"""`Image ▸ Type ▸ 8-bit` against Fiji's own bytes (#29).

Four tiers, which fail differently on purpose:

  1. **Against the committed reference** — `docs/wayfinder/convert-reference.tsv`,
     what the team's Fiji did to the milestone-1 fixture and to three specimens
     built to discriminate rules the fixture cannot. Needs nothing installed.
  2. **Against the real fixture's bytes** — skips loudly when the folder is not on
     this machine, because it is a private specimen folder no checkout carries.
     `tools/fixture.py` resolves it from `PYFIJI_FIXTURE_DIR` or `fixture.local`.
  3. **Against the synthetic specimens**, which any machine can rebuild, so the
     discriminating cases run everywhere.
  4. **Against arithmetic built in the test** — the formula's own edges, where no
     reference is needed to know the answer.

The reference is Fiji driven through `IJ.run(imp, "8-bit", "")`, so it covers the
whole command and not the arithmetic: the lock, the status text, the `changes`
flag and the post-conversion range are all in it. See `tools/convert_reference.js`.
"""
from __future__ import annotations

import csv
import hashlib
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import convert_survey as cs                                       # noqa: E402

from pyfiji.ij1 import menus, prefs                               # noqa: E402
from pyfiji.ij1.converter import Converter, SUPPORTED_CONVERSIONS  # noqa: E402
from pyfiji.ij1.ij import IJ, Ij, d2s                             # noqa: E402
from pyfiji.ij1.roi import Roi                                    # noqa: E402
from pyfiji.ij1.image_converter import (ImageConverter,           # noqa: E402
                                        UnsupportedConversion)
from pyfiji.ij1.shortfall import NotTranscribed                   # noqa: E402
from pyfiji.ij1.image_plus import GRAY8, GRAY16, ImagePlus, java_round  # noqa: E402
from pyfiji.ij1 import lut as lut_mod                             # noqa: E402
from pyfiji.ij1.lut import Lut                                    # noqa: E402
from pyfiji.ij1.stack_converter import StackConverter             # noqa: E402
from pyfiji.ij1.type_converter import convert_short_to_byte       # noqa: E402
from pyfiji.ij1.undo import NOTHING, Undo  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager               # noqa: E402

REFERENCE = (pathlib.Path(__file__).resolve().parent.parent
             / "docs" / "wayfinder" / "convert-reference.tsv")


def _load():
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


ref = _load()


def by_case():
    out = {}
    for r in ref:
        out.setdefault(r["case"], []).append(r)
    return out


#: The tool's own digest, deliberately **not** a second implementation here. A
#: private copy in the test file is how `convert_survey.md5` goes unchecked — a
#: mutation making it walk columns survived until this line replaced it.
md5 = cs.md5


@pytest.fixture(autouse=True)
def _clean():
    """Every test starts on a fresh world. The singletons are module-level by
    design (#29), so this is the price of that decision and it is one fixture."""
    prefs.reset()
    WindowManager.reset()
    # #33: `Undo` is a module singleton too, and `set_current_image` now empties it,
    # so a slot left behind would make the *next* test's first switch look like the
    # reset under test. `setup(NOTHING, None)` rather than `reset()` because reset
    # refuses for two types (`Undo.java:109-110`).
    Undo.setup(NOTHING, None)
    saved = IJ.status_listener, IJ.log_listener, menus.update_menus_listener
    IJ.statuses.clear()
    IJ.logs.clear()
    IJ.progress.clear()
    # #32's additions. The escape flag especially: it is set by a key press and
    # cleared by `Executer`, so a test that leaves it set would abandon the *next*
    # test's read with no obvious connection between the two.
    IJ.beeps = 0
    IJ.reset_escape()
    yield
    (IJ.status_listener, IJ.log_listener,
     menus.update_menus_listener) = saved


def fixture_planes():
    why = cs.fixture.absent(cs.FIXTURE)
    if why:
        pytest.skip(why)
    import tifffile
    with tifffile.TiffFile(cs.FIXTURE) as tf:
        return [p.asarray() for p in tf.pages]


def run_8bit(planes, scale_range, source="stack"):
    """Drive the whole command, as the reference did."""
    arr = np.stack(planes) if source == "stack" else planes[0][None]
    imp = ImagePlus.from_array("specimen", arr)
    imp.set_display_range(*scale_range)
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    return imp


# --------------------------------------------------- 1. the committed reference

def test_the_reference_covers_both_branches_and_five_range_setups():
    cases = by_case()
    assert len(cases) == 15                # 12 from the fixture, 3 synthetic
    assert {r["source"] for r in ref} == {"stack", "plane1", "plane2"}
    # Both `Converter.convert` branches: `stack_in > 1` takes StackConverter,
    # `== 1` takes ImageConverter's single-image body.
    assert {r["stack_in"] for r in ref} == {"1", "2"}
    setups = {c.split("_", 1)[1] for c in cases if not c.startswith("synth_")}
    assert setups == {"open", "reset", "set_int", "set_frac", "set_nar"}
    assert sum(1 for c in cases if c.startswith("synth_")) == 3
    assert len(ref) == 23                  # one row per (case, plane)


def test_every_reference_row_converted_to_8_bit_and_set_the_changes_flag():
    for r in ref:
        assert r["bitdepth_after"] == "8", r["case"]
        assert r["type_after"] == str(GRAY8), r["case"]
        assert r["changes_after"] == "true", r["case"]


def test_the_display_range_after_a_conversion_is_always_0_to_255():
    """`ByteProcessor` declares `private int min=0, max=255` (:20) and nothing in
    the conversion path touches it, so the converted image shows its full range
    whatever the 16-bit range had been — including the 7..7 of `p1blank`."""
    for r in ref:
        assert (r["dispmin_after"], r["dispmax_after"]) == ("0.0000", "255.0000"), \
            r["case"]


def test_the_stack_scales_every_slice_by_the_displayed_slices_range():
    """StackConverter reads `imp.getProcessor().getMin()` once, before the loop
    (:55-56), and applies it to every slice (:70). So plane 2 is scaled by plane
    1's range, and its own 0..992 never enters into it."""
    cases = by_case()
    stack = {r["plane"]: r for r in cases["stack_open"]}
    assert stack["1"]["scale_max"] == stack["2"]["scale_max"] == "10870.0000"
    assert stack["2"]["in_max"] == "992"          # its own extent, unused


def test_the_broadcast_changes_the_exported_bytes_and_is_not_cosmetic():
    """The same input plane, converted under the stack's range and under its own,
    gives different bytes. This is ADR 0007's broadcast decision being observable
    rather than a modelling preference."""
    cases = by_case()
    under_stack = [r for r in cases["stack_open"] if r["plane"] == "2"][0]
    under_own = cases["plane2_reset"][0]
    assert under_stack["in_md5"] == under_own["in_md5"]      # same input
    assert under_stack["scale_max"] != under_own["scale_max"]
    assert under_stack["out_md5"] != under_own["out_md5"]    # different output


def test_a_fractional_display_range_is_rounded_before_it_reaches_the_formula():
    """10.4..200.6 was asked for; Fiji scaled by 10..201. `ShortProcessor.
    setMinAndMax` applies `Math.round` on the way in (:272-273), so truncating the
    floats instead would scale by 256/191 where ij1 uses 256/192."""
    for case in ("stack_set_frac", "plane2_set_frac"):
        r = by_case()[case][0]
        assert (r["scale_min"], r["scale_max"]) == ("10.0000", "201.0000")
    assert (java_round(10.4), java_round(200.6)) == (10, 201)


def test_the_specimens_discriminate_the_two_open_time_range_rules():
    """`p2max`'s plane 2 has the larger extent, so "slice 1's range" and "the whole
    stack's range" give different answers — and Fiji chose slice 1's. The fixture
    cannot show this, because its plane 1 holds both the global min and max."""
    cases = by_case()
    r = cases["synth_p2max_open"][0]
    assert (r["scale_min"], r["scale_max"]) == ("0.0000", "500.0000")   # slice 1's
    assert r["in_max"] == "500"
    whole_stack_max = max(int(x["in_max"]) for x in cases["synth_p2max_open"])
    assert whole_stack_max == 4000
    assert float(r["scale_max"]) != whole_stack_max


def test_a_uniform_first_slice_does_not_trigger_the_whole_stack_fallback():
    """`FileOpener.openStack:301-303` says it should — *"find stack min and max if
    first slice is blank"* — and on a multi-IFD TIFF it does not, because that
    method is for a contiguous stack (`Opener.java:821-822`). Measured: 7..7."""
    r = by_case()["synth_p1blank_open"][0]
    assert (r["scale_min"], r["scale_max"]) == ("7.0000", "7.0000")
    assert r["in_min"] == r["in_max"] == "7"


# ----------------------------------------------- 2. against the fixture's bytes

def test_pyfiji_matches_fijis_bytes_on_the_fixture_for_every_case():
    planes = fixture_planes()
    checked = 0
    for case, group in by_case().items():
        if case.startswith("synth_"):
            continue
        source = group[0]["source"]
        src = {"plane1": [planes[0]], "plane2": [planes[1]]}.get(source, planes)
        rng = (float(group[0]["scale_min"]), float(group[0]["scale_max"]))
        imp = run_8bit(src, rng, source)
        assert imp.image_type == GRAY8, case
        assert imp.display_range() == (0.0, 255.0), case
        for r in group:
            assert md5(imp.plane(z=int(r["plane"]))) == r["out_md5"], \
                f"{case} plane {r['plane']}"
            checked += 1
    # 5 stack cases x 2 planes + 4 plane1 + 3 plane2.
    assert checked == 17


def test_the_arithmetic_probes_hold_pixel_by_pixel():
    """The digests could agree while a probe disagreed only if the TSV were
    inconsistent with itself; asserting them separately is what makes a failure
    legible — a wrong scale factor names the pixel it went wrong on."""
    planes = fixture_planes()
    for case, group in by_case().items():
        if case.startswith("synth_"):
            continue
        source = group[0]["source"]
        src = {"plane1": [planes[0]], "plane2": [planes[1]]}.get(source, planes)
        rng = (float(group[0]["scale_min"]), float(group[0]["scale_max"]))
        imp = run_8bit(src, rng, source)
        for r in group:
            out = imp.plane(z=int(r["plane"]))
            for probe in r["vprobes"].split(";"):
                if not probe:
                    continue
                xy, vals = probe.split(":")
                x, y = (int(v) for v in xy.split(","))
                vin, vout = (int(v) for v in vals.split("->"))
                assert out[y, x] == vout, f"{case} at {x},{y} (in {vin})"


def test_the_fixture_opens_at_the_range_fiji_opens_it_at():
    """PyFiji's own `Opener` rule, not a pinned value: `opener.set_open_display_range`
    against what Fiji recorded."""
    from pyfiji.ij1.opener import open_image
    why = cs.fixture.absent(cs.FIXTURE)
    if why:
        pytest.skip(why)
    imp = open_image(cs.FIXTURE)
    r = by_case()["stack_open"][0]
    assert imp.display_range() == (float(r["scale_min"]), float(r["scale_max"]))
    assert imp.stack_size() == 2 and imp.n_slices == 2
    assert imp.bit_depth() == 16


def test_the_opener_reads_both_pages_where_imread_would_return_one():
    """#28's hazard, asserted on the reader rather than on the survey tool: the
    fixture's pages each carry their own shape, so tifffile sees two series and
    `imread()` returns series 0 alone."""
    import tifffile
    from pyfiji.ij1.opener import read_tiff_planes
    why = cs.fixture.absent(cs.FIXTURE)
    if why:
        pytest.skip(why)
    assert len(read_tiff_planes(cs.FIXTURE)) == 2
    assert tifffile.imread(cs.FIXTURE).shape == (2048, 2048)     # one plane


# ------------------------------------------------- 3. the synthetic specimens

@pytest.mark.parametrize("name", sorted(cs.SPECIMENS))
def test_pyfiji_matches_fiji_on_each_discriminating_specimen(name):
    group = by_case()[f"synth_{name}_open"]
    planes = list(cs.SPECIMENS[name]())
    rng = (float(group[0]["scale_min"]), float(group[0]["scale_max"]))
    imp = run_8bit(planes, rng)
    for r in group:
        assert md5(imp.plane(z=int(r["plane"]))) == r["out_md5"], \
            f"{name} plane {r['plane']}"


@pytest.mark.parametrize("name", sorted(cs.SPECIMENS))
def test_the_open_time_range_rule_matches_fiji_on_each_specimen(name):
    """`cs.open_display_range` is slice 1's extent with no fallback. Run against all
    three specimens, one of which would expose a fallback if there were one."""
    r = by_case()[f"synth_{name}_open"][0]
    imp = ImagePlus.from_array("x", np.stack(cs.SPECIMENS[name]()))
    cs.open_display_range(imp)
    assert imp.display_range() == (float(r["scale_min"]), float(r["scale_max"]))


# --------------------------------------------- 4. the formula's own edges

def test_the_scale_factor_is_256_over_range_plus_one():
    """`256.0/(max-min+1)`. With min=0, max=255 the factor is exactly 1, so an
    8-bit-valued 16-bit image passes through unchanged — which `255.0/(max-min)`
    would not manage."""
    a = np.arange(256, dtype=np.uint16).reshape(16, 16)
    assert np.array_equal(convert_short_to_byte(a, 0, 255), a.astype(np.uint8))


def test_the_plus_one_is_load_bearing():
    """Swept over the whole range rather than sampled, because a sample is how
    this passes by accident: `[0, 500, 1000]` agrees under both formulas, while
    369 of the 1001 values in 0..1000 do not. On the fixture's own 0..10870 range
    the two disagree on 5284 values."""
    hi = 10870                                   # the fixture's own display max
    a = np.arange(hi + 1, dtype=np.uint16)[None, :]
    right = convert_short_to_byte(a, 0, hi)
    wrong = np.clip((a.astype(np.float64) * 255.0 / hi + 0.5).astype(np.int64),
                    0, 255).astype(np.uint8)
    assert int((right != wrong).sum()) == 5284


def test_rounding_is_half_up_and_not_bankers():
    """`(int)(v*scale+0.5)`. With scale exactly 0.5, an input of 1 gives 1.0 -> 1
    and an input of 3 gives 2.0 -> 2; `numpy.round` would send 0.5 to 0 and 1.5 to
    2. CONTEXT.md's ninth caution is this, three times over."""
    assert java_round(2.5) == 3 and java_round(3.5) == 4
    assert round(2.5) == 2                       # Python's, for contrast
    a = np.array([[1, 3, 5, 7]], dtype=np.uint16)
    got = convert_short_to_byte(a, 0, 511)       # scale = 256/512 = 0.5
    assert list(got[0]) == [1, 2, 3, 4]          # 0.5->1, 1.5->2, 2.5->3, 3.5->4


def test_the_low_clamp_happens_before_the_multiply_and_the_high_one_after():
    a = np.array([[0, 50, 100, 4000]], dtype=np.uint16)
    got = convert_short_to_byte(a, 100, 200)
    assert got[0][0] == 0 and got[0][1] == 0     # below min, clamped pre-scale
    assert got[0][3] == 255                      # far above, clamped post-scale


def _both_clamps_after(a, lo, hi):
    """The tempting simplification: one `clip(0, 255)` at the end."""
    scale = 256.0 / (hi - lo + 1)
    v = ((a.astype(np.int64) - lo) * scale + 0.5).astype(np.int64)
    return np.clip(v, 0, 255).astype(np.uint8)


def test_collapsing_the_two_clamps_agrees_for_every_range_a_user_can_set():
    """So the split is *not* justified by ordinary pixels, and saying it is would
    be a claim the code does not support. Swept over six ranges including the
    fixture's own and the `p1blank` degenerate 7..7."""
    a = np.arange(4001, dtype=np.uint16)[None, :]
    for lo, hi in [(0, 10870), (0, 1000), (100, 500), (7, 7), (500, 3000),
                   (0, 255)]:
        assert np.array_equal(convert_short_to_byte(a, lo, hi),
                              _both_clamps_after(a, lo, hi)), (lo, hi)


def test_the_clamp_order_decides_the_pixels_once_the_range_is_reversed():
    """And here it earns its place. `max < min` makes `scale` negative, and
    `ShortProcessor.setMinAndMax` does **not** guard against it — `ByteProcessor`'s
    returns early instead (`ByteProcessor.java:434-435`), so this is an asymmetry
    between the two processors and not dead input."""
    a = np.arange(4001, dtype=np.uint16)[None, :]
    right = convert_short_to_byte(a, 100, 50)
    collapsed = _both_clamps_after(a, 100, 50)
    assert int((right != collapsed).sum()) == 4000
    # ij1's order: everything at or below `min` is clamped to 0 first, so a
    # negative scale can only ever be applied to values above it.
    assert right[0][0] == 0 and right[0][50] == 0


def test_a_fractional_range_set_through_the_command_reaches_the_formula_rounded():
    """The reference records the range *after* `Math.round`, so pinning a test to
    `scale_min`/`scale_max` asks PyFiji to round nothing. This one asks for
    10.4..200.6 and compares against Fiji's `set_frac` bytes, which is the only way
    the rounding is on the path being measured."""
    planes = fixture_planes()
    group = by_case()["stack_set_frac"]
    imp = ImagePlus.from_array("specimen", np.stack(planes))
    imp.set_display_range(10.4, 200.6)
    assert imp.display_range() == (10.0, 201.0)
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    for r in group:
        assert md5(imp.plane(z=int(r["plane"]))) == r["out_md5"], r["plane"]


def test_a_fractional_range_rounds_on_a_specimen_too_so_it_runs_everywhere():
    """The test above needs the private specimen folder. This one needs
    nothing, and pins the same rule: 10.4..200.6 must scale by 256/192, which is
    what an unrounded 10.4..200.6 would not do."""
    a = np.arange(4001, dtype=np.uint16)[None, :]
    imp = ImagePlus.from_array("s", a)
    imp.set_display_range(10.4, 200.6)
    lo, hi = imp.display_range()
    assert (lo, hi) == (10.0, 201.0)
    rounded = convert_short_to_byte(a, lo, hi)
    unrounded = convert_short_to_byte(a, 10.4, 200.6)   # 256/191, not 256/192
    assert not np.array_equal(rounded, unrounded)


def test_the_digest_follows_row_major_order_which_is_ij1s():
    """`md5` is the tool's, shared with the reference script. What is load-bearing
    is `tobytes()`'s **C order**, which is ij1's own: a reader handing back an
    axis-swapped plane must digest differently rather than silently matching."""
    a = np.arange(12, dtype=np.uint8).reshape(3, 4)
    assert md5(a) != hashlib.md5(a.tobytes(order="F")).hexdigest()
    assert md5(a) == hashlib.md5(a.tobytes()).hexdigest()
    assert md5(a.T) != md5(a)


def test_a_zero_width_display_range_scales_by_256_rather_than_dividing_by_zero():
    """The `p1blank` specimen opens at 7..7, so this is a reachable state and not a
    hypothetical: `256.0/(7-7+1)` is 256, so everything above the min saturates."""
    a = np.array([[0, 6, 7, 8, 4000]], dtype=np.uint16)
    got = convert_short_to_byte(a, 7, 7)
    assert list(got[0]) == [0, 0, 0, 255, 255]


def test_the_conversion_is_the_same_arithmetic_the_screen_already_used():
    """`TypeConverter.convertShortToByte` and `ShortProcessor.create8BitImage` are
    the same seven lines (`TypeConverter.java:53-63`, `ShortProcessor.java:125-145`),
    so converting exports exactly the bytes that were on screen. Asserted so that
    if either drifts upstream the suite says which."""
    from pyfiji.ij1 import short_processor
    rng = np.random.default_rng(11)
    a = rng.integers(0, 4000, (64, 64)).astype(np.uint16)
    for lo, hi in [(0, 4000), (100, 500), (7, 7), (0, 255), (10, 201)]:
        assert np.array_equal(convert_short_to_byte(a, lo, hi),
                              short_processor.to_display(a, lo, hi)), (lo, hi)


def test_not_scaling_truncates_instead_of_rescaling():
    """`doScaling=False`, `TypeConverter.java:64-72`. Unreachable from the menu in
    1.54p — the load is commented out at `ImageConverter.java:14` — but
    `setDoScaling` is public and macros call it."""
    a = np.array([[0, 200, 255, 256, 65535]], dtype=np.uint16)
    assert list(convert_short_to_byte(a, 0, 1000, do_scaling=False)[0]) == \
        [0, 200, 255, 255, 255]


# ---------------------------------------------- the command's own side effects

def test_the_command_shows_the_status_text_fiji_shows():
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    assert "Converting to 8-bit..." in IJ.statuses


def test_a_locked_image_is_not_converted_and_says_so():
    """`Converter.run:32-33`. The log line is ij1's exact text, and the image is
    left 16-bit — a conversion that silently proceeded would be the bug.

    **The lock has to be held by another thread**, which this test did not do before
    #32 and could not, there being only one. `Converter.run` calls the reentrant
    `imp.lock()` (`Converter.java:32`), so a same-thread hold returns True and Fiji
    converts — the old setup asserted a refusal ij1 does not give.
    """
    from conftest import lock_held_elsewhere

    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    with lock_held_elsewhere(imp):
        Converter().run("8-bit")
    assert imp.image_type == GRAY16
    assert any("<<Converter: image is locked" in m for m in IJ.logs)


def test_a_lock_this_thread_already_holds_does_not_stop_the_conversion():
    """The other half, and it is Fiji's behaviour rather than a nicety.

    `Converter.run`'s `imp.lock()` is the reentrant one, so a command reached while
    this thread already holds the image proceeds. Asserted so that "a locked image is
    not converted" cannot quietly become "a lock always refuses" — which is what the
    test above was really checking until it was given a second thread.
    """
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    imp.lock()
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    assert imp.image_type == GRAY8
    assert not any("is locked" in m for m in IJ.logs)


def test_the_command_unlocks_even_when_the_conversion_raises():
    """Not ij1's structure — ij1 unlocks on the normal path only (`:29-30`) and
    relies on `convert` catching. PyFiji uses `finally`, because a
    `NotTranscribed` escaping with the lock held would wedge the image for the
    rest of the session with no way to clear it from the UI."""
    imp = ImagePlus.from_array("s", np.zeros((3, 4, 4), np.uint8))
    imp.slice_labels = ["Hue", "Saturation", "Brightness"]
    WindowManager.set_current_image(imp)
    # `Converter().run("RGB Color")` on an 8-bit HSB stack hits the still-refused
    # `ColorProcessor.setHSB` arm, exercising `finally: imp.unlock()`.
    with pytest.raises(NotTranscribed, match="setHSB"):
        Converter().run("RGB Color")
    assert not imp.locked


def test_a_selection_survives_the_type_change():
    """`Converter.convert` deletes the ROI at :50 and restores it at :141-142.

    **The selection was a four-tuple stand-in until
    [#538](https://github.com/aseeber/PyFiji/issues/538)**, and it had to become a real
    `Roi`: `ImagePlus.delete_roi` now announces the deletion on the `RoiListener` bus
    (`ImagePlus.java:2198-2199`), and a tuple has no `notify_listeners`. ij1's `roi` field is
    a `Roi` on every path, so the stand-in was standing for something the type system of the
    port had never been asked about — and the first statement to ask found it. The identity
    check is what this test is for either way, so it is asserted with `is`.
    """
    imp = ImagePlus.from_array("s", np.zeros((8, 8), np.uint16))
    selection = Roi(x=1, y=2, width=3, height=4)
    imp.roi = selection
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    assert imp.roi is selection
    assert imp.image_type == GRAY8


def test_an_unknown_label_leaves_the_image_and_the_changes_flag_alone():
    """`:123-126` — a label the command does not implement restores `changes` and
    returns, with no error dialog. A different exit from `:132-140`."""
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    conv = Converter()
    conv.imp = imp
    conv.convert("Not A Real Label")
    assert imp.changes is False
    assert imp.image_type == GRAY16
    assert not any("Supported Conversions" in m for m in IJ.logs)


def test_an_unsupported_conversion_restores_changes_and_shows_the_list(monkeypatch):
    """`:132-140`, in ij1's order: the dialog, then a blank status, then `changes`
    back, then `updateMenus`.

    The exception is injected, because **no image type can reach it via the 8-bit
    label**: ij1 supports 8-bit from all five types, so `unsupportedConversion` is
    unreachable from this row and only labels like `16-bit` (which
    `convertToGray16` rejects for `COLOR_256`) can trigger it. Injecting is what
    lets the handler be tested without pretending an unsupported 8-bit conversion
    exists — an RGB image raises `NotTranscribed` here, which is a different claim.
    """
    class Raiser:
        def __init__(self, imp):
            pass

        def convert_to_gray8(self):
            raise UnsupportedConversion("injected")

    monkeypatch.setattr("pyfiji.ij1.converter.ImageConverter", Raiser)
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    conv = Converter()
    conv.imp = imp
    conv.convert("8-bit")
    assert imp.changes is False
    assert any("Supported Conversions" in m for m in IJ.logs)
    assert IJ.statuses[-1] == ""
    assert "16-bit -> 8-bit*" in SUPPORTED_CONVERSIONS


def test_an_rgb_image_converts_rather_than_reporting_an_unsupported_conversion():
    """ij1 converts RGB to 8-bit grayscale, so saying "unsupported" would be a fidelity
    lie that looks like faithfulness — the distinction `NotTranscribed`/
    `UnsupportedConversion` exists for exactly this.

    **Built by #57**, which needed it for the three grey `Nf3` JPEGs
    `Opener.convertGrayJpegTo8Bits` collapses. It raised `NotTranscribed` until then, and
    the two arms *below* `COLOR_RGB` in ij1's chain (`:42-49`) still do — see
    `test_an_eight_bit_image_still_refuses_because_ij1_rebuilds_it_from_the_screen`.
    """
    rgb = np.full((4, 4), 0xFF204060, np.uint32)   # COLOR_RGB, r=0x20 g=0x40 b=0x60
    imp = ImagePlus.from_array("s", rgb)
    ImageConverter(imp).convert_to_gray8()
    assert imp.image_type == GRAY8
    # (0x20 + 0x40 + 0x60)/3 = 0x40 exactly, so the weighted loop is checkable by hand.
    assert imp.plane().tolist() == [[0x40] * 4] * 4
    assert imp.display_range() == (0.0, 255.0)
    # `:117`'s `cm = null`: the converted processor has no colour model and synthesises
    # the grey ramp, which is why the three real rows record no `img.lut` at all.
    assert imp.color_model.palette.tolist() == Lut().palette.tolist()
    assert not issubclass(NotTranscribed, UnsupportedConversion)


# -- the two 8-bit arms, `:42-49` ------------------------------------------------------
#
# Reached first at [#131](https://github.com/aseeber/PyFiji/issues/131): smFRETanalyzer's
# channel mapper hands `convertToGray8` an image that is **already 8-bit** — the QC image's
# red channel — and the whole of what that call does is decided by `isPseudoColorLut()`.


def _random_palette(seed=0):
    """A palette whose steps are large enough that ij1's statistic calls it real colour.

    Not a made-up threshold: `isPseudoColorLut` is `stdDev < 20` over the 768 successive
    channel differences, and a uniform random palette's differences have a standard
    deviation near 104. Seeded, because a test that is 1-in-however-many flaky is worse
    than one that measures nothing.
    """
    return np.random.default_rng(seed).integers(0, 256, size=(256, 3), dtype=np.uint8)


def test_the_default_grey_ramp_reads_as_pseudo_colour_which_is_the_whole_surprise():
    """`ImageProcessor.isPseudoColorLut`, `:351-383` — and the name is misleading.

    The statistic is the standard deviation of the **768 successive differences** across
    the palette's three channels, and a grey ramp's differences are 255 ones and a zero:
    `stdDev` is 0.0624, comfortably under the rule's 20. So the plainest possible LUT
    answers *yes*, and `convertToGray8` on an 8-bit grey image takes the arm that swaps the
    palette rather than the arm that rebuilds pixels from the screen.

    That is the fact the whole ticket turns on. Read the other way round — a grey ramp is
    not pseudo colour, obviously — the QC image's red channel goes through
    `new ColorProcessor(imp.getImage())` and PyFiji owes an AWT rendering layer it does not
    have. Measured before anything was written, rather than assumed either way.
    """
    assert Lut().is_pseudo_color()
    assert Lut(_random_palette()).is_pseudo_color() is False


def test_a_palette_of_fewer_than_256_entries_is_not_pseudo_colour():
    """`:357-359` — `mapSize!=256` returns **False** before the statistic runs.

    `centipede-mivart.png`'s 2-entry palette is the specimen #57 found for short palettes,
    and it lands here: a two-entry LUT cannot be judged by a 768-difference standard
    deviation, so ij1 does not try.
    """
    assert Lut(np.array([[0, 0, 0], [255, 255, 255]], np.uint8)).is_pseudo_color() is False


def test_a_thresholded_image_is_pseudo_colour_whatever_its_palette_says():
    """`:355-356` — the threshold gate returns **True** before `mapSize` is even read.

    So a thresholded image never reaches the `ColorProcessor` arm, whatever LUT it carries.
    Nothing in PyFiji sets a threshold yet (`ImagePlus.is_threshold`'s docstring), which is
    exactly why the gate is transcribed rather than folded away: the day
    `Image ▸ Adjust ▸ Threshold` lands, an untranscribed gate would silently change which
    arm every 8-bit conversion takes.
    """
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint8))
    imp.luts = [Lut(_random_palette())]
    imp.color_model = Lut(_random_palette())
    assert imp.is_pseudo_color_lut() is False
    imp.min_threshold = 10.0
    assert imp.is_pseudo_color_lut() is True


def test_an_eight_bit_grey_image_keeps_every_pixel_and_only_its_palette_is_replaced():
    """`:42-45` — `setColorModel(createGrayscaleColorModel(invertedLut))`, then a redraw.

    No pixel is read and none is written: the arm is a **display** change that ij1 spells
    inside a conversion. That is why `affine-fit.md` §3 could call the QC image's red
    channel a control that "reproduces trivially" — it is not that the arithmetic happens
    to be the identity, it is that there is no arithmetic.
    """
    pixels = np.arange(16, dtype=np.uint8).reshape(4, 4)
    imp = ImagePlus.from_array("s", pixels.copy())
    ImageConverter(imp).convert_to_gray8()
    assert imp.plane().tolist() == pixels.tolist()
    assert imp.image_type == GRAY8
    assert imp.color_model.palette.tolist() == Lut().palette.tolist()


def test_an_inverting_lut_is_replaced_by_an_inverted_ramp_and_not_by_the_plain_one():
    """`:43-44` — `invertedLut` is read **first** and handed to the grayscale model.

    `createGrayscaleColorModel(true)` is white-to-black, so an inverting image stays
    inverting across the conversion. Dropping the argument would give a plain ramp, which
    displays the same pixels the other way up — a divergence no pixel digest would catch.
    """
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint8))
    imp.color_model = lut_mod.inverting()
    assert imp.is_inverted_lut()
    ImageConverter(imp).convert_to_gray8()
    assert imp.color_model.palette.tolist() == lut_mod.inverting().palette.tolist()
    assert imp.is_inverted_lut()


def test_a_real_colour_palette_still_refuses_because_ij1_rebuilds_it_from_the_screen():
    """`:46-48`, the `else` — and the refusal names why it matters.

    ij1 rebuilds a `ColorProcessor` from `imp.getImage()` — the **displayed** 8-bit image
    — so with a display range of 50..200 the ramp is baked into the pixels. Splitting this
    off from the RGB arm was #57's, and the split is what stops "8-bit to 8-bit is a
    no-op" from looking true.

    **The specimen changed at #131** and the refusal did not. This used to be reached by a
    default 8-bit image, on the reading that a grey ramp is not pseudo colour; measured, it
    is, so the arm below now needs a palette ij1 genuinely calls colour.
    """
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint8))
    imp.color_model = Lut(_random_palette())
    ImageConverter(imp).convert_to_gray8()
    assert imp.image_type == GRAY8
    assert imp.color_model.is_grayscale()


def test_no_image_open_reports_it_rather_than_raising():
    Converter().run("8-bit")
    assert any("no images open" in m for m in IJ.logs)


def test_the_title_is_set_again_after_converting():
    """`:31` — the same string back, for the Window menu's size column. Observable
    only as the repaint it triggers, which is what is asserted."""
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    seen = []
    imp.repaint_listener = seen.append
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    assert len(seen) >= 2          # repaintWindow at :144, then setTitle at :31


def test_updating_the_menus_moves_the_check_mark_to_the_new_type():
    got = []
    menus.update_menus_listener = got.append
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    assert menus.update_menus() == "16-bit"
    Converter().run("8-bit")
    assert got[-1] == "8-bit"


def test_no_image_leaves_every_type_row_unchecked():
    """`Menus.java:1236-1247` clears all nine and returns. Not a fallback to
    8-bit, which is what a `dict.get` with a default would have produced."""
    assert menus.checked_type_label() is None
    assert len(menus.TYPE_ITEMS) == 9


def test_the_stack_status_text_says_8_bits_where_the_command_said_8_bit():
    """Two user-visible strings that differ by one letter: `Converter.convert:46`
    builds "Converting to 8-bit..." and `StackConverter:74` shows
    "Converting to 8-bits: i/n". Both are reproduced verbatim."""
    imp = ImagePlus.from_array("s", np.zeros((2, 4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    assert "Converting to 8-bit..." in IJ.statuses
    assert any(s.startswith("Converting to 8-bits: ") for s in IJ.statuses)


def test_the_current_slice_survives_a_stack_conversion():
    """`StackConverter:28, 89` — `setSlice(currentSlice)` at the end, so the user is
    left looking at the slice they were on."""
    imp = ImagePlus.from_array("s", np.zeros((3, 4, 4), np.uint16))
    imp.set_slice(2)
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    assert imp.current_slice == 2
    assert imp.image_type == GRAY8


def test_a_single_image_conversion_does_not_take_the_stack_branch():
    """`ImageConverter.convertToGray8:25-28` delegates and returns *before* the
    inverting-LUT postlude at `:51-54`, so the two branches differ by more than
    the loop. With the preference on, a single image takes the inverting-LUT
    postlude and a stack does not."""
    prefs.set(prefs.USE_INVERTING_LUT, True)
    one = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    ImageConverter(one).convert_to_gray8()
    assert one.image_type == GRAY8
    assert one.is_inverted_lut()

    many = ImagePlus.from_array("s", np.zeros((2, 4, 4), np.uint16))
    ImageConverter(many).convert_to_gray8()   # no invert: the postlude is skipped
    assert many.image_type == GRAY8
    assert not many.is_inverted_lut()


def test_stackconverter_refuses_a_single_image():
    """`StackConverter`'s constructor throws "Stack required" (:19-20)."""
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    with pytest.raises(UnsupportedConversion):
        StackConverter(imp)


def test_progress_is_reported_about_twenty_times_however_long_the_stack():
    """`inc = nSlices/20`, integer division, floored at 1 (:57-58), then one final
    `showProgress(1.0)` from `StackConverter:90`.

    The count is 21 and not 22: `Converter.convert`'s own `showProgress(1.0)` sits
    **inside** the single-image branch (`:127`), so a stack does not get it. That
    off-by-one is the reason this test counts rather than merely checking the last
    value."""
    imp = ImagePlus.from_array("s", np.zeros((40, 4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    assert len(IJ.progress) == 21
    assert len([p for p in IJ.progress if p < 1.0]) == 19   # i=40 reports 1.0
    assert IJ.progress[-1] == 1.0


def test_a_short_stack_still_reports_progress_every_slice():
    """`if (inc<1) inc = 1` — a 3-slice stack reports 3 times, not zero."""
    imp = ImagePlus.from_array("s", np.zeros((3, 4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    assert len(IJ.progress) == 4          # 3 in the loop, 1 final


def test_the_singletons_are_swappable_which_is_what_the_seam_is_for():
    """#29's decision: `IJ` is an instance behind a module name, so a command's
    world can be replaced without a Qt event loop or a global reset."""
    import pyfiji.ij1.ij as ij_mod
    real, fake = ij_mod.IJ, Ij()
    try:
        ij_mod.IJ = fake
        fake.show_status("hello")
        assert fake.statuses == ["hello"]
        assert "hello" not in real.statuses
    finally:
        ij_mod.IJ = real


def test_d2s_rounds_two_ways_and_the_decimal_count_is_which():
    """ij1 rounds two different ways and `decimalPlaces` picks.

    **This test asserted the opposite until
    [#431](https://github.com/aseeber/PyFiji/issues/431)**, on a docstring that cited
    `IJ.java:113-117` to claim `df[0]` was built *"with no `setRoundingMode`"*. `:124` —
    seven lines past the end of the cited range — is
    `df[0].setRoundingMode(RoundingMode.HALF_UP);`, and only `df[0]` gets it. A citation
    whose range stops early reads as checked; what caught this one was a measurement,
    `rotator-reference.tsv`'s `slider` group driving `addSlider("Width:", 0, 10, 2.5)`
    through ij1 and getting `"3"`.

    So at **zero** decimals `d2s` is HALF_UP, which agrees with `Math.round` on positive
    ties and **disagrees on negative ones**: HALF_UP is away from zero and `Math.round` is
    `floor(x+0.5)`. That is the pair this test exists to keep apart, and it is now a
    sharper pair than the one it replaced.

    At one to nine decimals `df[1..9]` keep Java's HALF_EVEN default, which is also
    Python's. Only exactly-representable halves are asserted — 2.345 is not 2.345 in a
    double, and the two languages' formatters may differ in the last digit there.
    """
    assert (d2s(0.5, 0), d2s(1.5, 0), d2s(2.5, 0)) == ("1", "2", "3")     # HALF_UP, :124
    assert d2s(-2.5, 0) == "-3"                          # away from zero
    assert (java_round(0.5), java_round(1.5), java_round(2.5)) == (1, 2, 3)
    assert java_round(-2.5) == -2                        # floor(x+0.5) — the disagreement
    assert d2s(1.25, 1) == "1.2"                         # df[1], still HALF_EVEN
    assert d2s(0.25, 1) == "0.2"


def test_the_executer_looks_a_command_up_by_its_menu_label():
    """The label *is* the key (`Executer.java:130-150`), and an unregistered label
    is a silent no-op — which `ij1/menus.py`'s many unbacked rows depend on."""
    from pyfiji.ij1 import executer
    assert "8-bit" in executer.COMMANDS
    assert executer.run("No Such Command") is None
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    executer.run("8-bit")
    assert imp.image_type == GRAY8


def test_every_type_row_is_registered_and_none_of_the_nine_is_unbuilt_now():
    """**This test's whole subject left with [#365](https://github.com/aseeber/PyFiji/issues/365).**

    It asserted that the seven unbuilt labels raise with the ij1 method named — `32-bit` was
    the example until #92 built it and `16-bit` after that — and the reason it names its own
    history is the trap it was written about: *a test whose subject can leave without the test
    noticing.* All seven have now left. `converter.BUILT_LABELS == converter.LABELS`, and what
    is left to assert here is the half that does not depend on which labels are built: every
    row of `Image ▸ Type` is **registered**, which is ADR 0018's rule that a row says why
    rather than doing nothing.

    The evidence for the nine rows themselves is `tests/test_converter_rows.py`, which grades
    each against its recorded cell. This is deliberately not a copy of that: two files
    asserting one fact is how they drift.
    """
    from pyfiji.ij1 import executer
    from pyfiji.ij1.converter import BUILT_LABELS, LABELS
    for label in menus.TYPE_ITEMS:
        assert label in executer.COMMANDS, label
    assert BUILT_LABELS == LABELS
    imp = ImagePlus.from_array("s", np.zeros((4, 4), np.uint16))
    WindowManager.set_current_image(imp)
    # `16-bit` was the example of an unbuilt row and is now a conversion: a 16-bit image
    # returns at `StackConverter.java:126-127`/`ImageConverter.java:59-60` with its pixels
    # intact, which is the arm this file's specimen reaches.
    executer.run("16-bit")
    assert imp.image_type == GRAY16


# -- the 32-bit arm, `:36` through `TypeConverter.convertFloatToByte` ------------------

@pytest.mark.parametrize("specimen", ["f32", "f32r"])
def test_a_single_32bit_image_converts_to_8bit_as_the_calibrate_reference_records(specimen):
    """`ImageConverter.java:36` on a `FloatProcessor`, which is `convertFloatToByte`
    (`TypeConverter.java:76-89`). The oracle is `calibrate-reference.tsv`'s `ic` rows with
    `calib` 0 — the value that reaches this arm; `calib` 1 goes to `convertAndCalibrate`.
    `f32` has no range set (scanned, -12.25..1.5); `f32r` has -5.5..20.25 set, and the two
    digests differ because the set range is what the bytes are scaled through.
    """
    import calibrate_survey as cal
    from pyfiji.ij1.image_converter import get_do_scaling

    row = next(r for r in cal.read_reference()
               if (r["group"], r["specimen"], r["calib"]) == ("ic", specimen, "0"))
    imp = cal.make_image(specimen)
    got_in = cal.in_cells(imp)
    assert {k: got_in[k] for k in cal.COMPARED_IN} == {k: row[k] for k in cal.COMPARED_IN}
    ImageConverter(imp).convert_to_gray8()
    got = cal.cells(imp)
    got["scaling_out"] = "true" if get_do_scaling() else "false"
    assert {k: got[k] for k in cal.COMPARED} == {k: row[k] for k in cal.COMPARED}
    assert imp.image_type == int(row["type"]) == GRAY8
    assert got["range"] == "0000000000000000,406fe00000000000"      # 0..255


def test_a_32bit_display_range_is_what_the_8bit_bytes_are_scaled_through():
    """`create8BitImage` (`FloatProcessor.java:211-212`, via `TypeConverter.java:77-81`):
    the display minimum goes to 0, the maximum to 255, outside values clamp, and the
    8-bit result's range is 0..255 (`ByteProcessor.java:20`)."""
    pixels = np.array([[-10.0, 0.0, 50.0, 100.0, 200.0]], np.float32)
    imp = ImagePlus.from_array("s", pixels)
    imp.set_display_range(0.0, 100.0)
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    assert imp.image_type == GRAY8
    out = imp.plane().tolist()[0]
    assert out[0] == 0 and out[1] == 0
    assert out[3] == 255 and out[4] == 255
    assert 0 < out[2] < 255
    assert imp.display_range() == (0.0, 255.0)
