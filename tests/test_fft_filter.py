"""PyFiji's `Process ▸ FFT ▸ Bandpass Filter...` against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/fft-filter-reference.tsv` — 293 rows measured by
`tools/fft_filter_reference.js`, which drives `ij.plugin.filter.FFTFilter` under the bundled
JRE's `jjs` with **no Fiji running, no file opened and no window shown**. Findings in
`docs/wayfinder/fft-filter-rows.md`
([#414](https://github.com/aseeber/PyFiji/issues/414)).

Four tiers, failing differently on purpose:

- **Against the committed reference** — one test per group over every answerable cell, plus a
  test of the reference's own *shape*, because a reference that has quietly lost a column
  still reports that every cell agrees.
- **Against the row's own measured cell** — `command-effects.tsv:320` was taken off a running
  Fiji before any of this code existed, and it is the destination oracle rather than a
  repetition of the reference: it grades PyFiji's real `Executer`, `PlugInFilterRunner`,
  `GenericDialog` macro fork, `FHT`, filter bank, `ContrastEnhancer` and `Blitter` in one
  click, on both of ADR 0014's specimens.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it: index 0, the pad loop's `1.5`, `Math.round` against banker's rounding, and the
  two shared-module defects that putting pixels through the transform exposed.
- **The named absences** — the 24-bit pair, the two `ip.snapshot()` calls ADR 0007 leaves
  nowhere to put, and the filter window the oracle refuses to measure.
"""
from __future__ import annotations

import pathlib
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import fft_filter_survey as ffs                                      # noqa: E402

from pyfiji.ij1 import executer, fft_custom_filter, fft_filter       # noqa: E402
from pyfiji.ij1 import float_processor, image_plus, image_processor  # noqa: E402
from pyfiji.ij1 import macro, plugin_filter                          # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.image_plus import (COLOR_RGB, GRAY8, GRAY16, GRAY32,  # noqa: E402
                                   NO_THRESHOLD, ImagePlus)
from pyfiji.ij1.image_processor import Plane                         # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
REF = ffs.read_reference()
ENV = ffs.read_env()

IJ1 = REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
JAVA = (IJ1 / "plugin" / "filter" / "FFTFilter.java").read_text(encoding="utf-8")

#: `filter`'s body alone, sliced rather than transcribed for `test_commands.RUN_BODY`'s
#: reason: an upgrade that moves a statement fails here instead of leaving a stale sentence.
FILTER_BODY = JAVA.split("void filter(ImageProcessor ip) {")[1].split(
    "\tvoid showStatus(String msg) {")[0]

#: `filterLargeSmall`'s body, `:225-405`.
BANK_BODY = JAVA.split("int stripesHorVert, double scaleStripes) {")[1].split(
    "\tboolean showBandpassDialog(ImagePlus imp) {")[0]

#: `showBandpassDialog`'s body, `:407-439`.
DIALOG_BODY = JAVA.split("boolean showBandpassDialog(ImagePlus imp) {")[1]

ROWS = {r["label"]: r for r in cs.effects()}
CELL = ROWS["Bandpass Filter..."]


@pytest.fixture(autouse=True)
def _clean():
    """This class's ten statics and the macro thread's name, both restored.

    `fft_filter.reset()` is not ij1's and is #222's shape: every one of them is `static`, so a
    test that left `doScalingDia` false would hand the next one a class that does not
    autoscale. The thread name goes back too — `macro.get_options` gates on it
    (`Macro.java:86-95`) and a leaked `Run$_` name makes a *later* file's dialog test take the
    macro fork.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    fft_filter.reset()


def cell_term(key, specimen):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    for part in CELL[f"after_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


# ===========================================================================
# 1. Against the committed reference
# ===========================================================================

def test_the_reference_is_the_shape_this_file_expects():
    """A reference that has quietly lost a column still reports that every cell agrees.

    Six groups, and the two counts that are not free: `filter` is 208 rows because a rectangle
    is **skipped** for a specimen it does not fit inside rather than clipped — `ip.setRoi`
    clips, and a clipped rectangle would be a different measurement wearing the name of the
    one asked for — and `bank` is 32 because four transform sizes cross eight parameter sets.

    `rows.threw` is zero, which is the one thing that separates this table from
    `unsharp-mask-reference.tsv`, where five throws are the evidence: no arm of this class
    throws on purpose.
    """
    assert list(REF[0]) == list(ffs.COLUMNS)
    counts = {}
    for row in REF:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
    assert counts == {"statics": 22, "bank": 32, "tile": 18, "filter": 208,
                      "scale": 8, "guard": 5}
    assert len(REF) == 293
    assert {r["outcome"] for r in REF} == {"OK"}
    assert ENV["rows"] == "293"
    assert ENV["rows.threw"] == "0"
    assert ENV["prefs.loaded"] == "false", "#89 — the run must not have read IJ_Prefs.txt"
    assert ENV["ij.instance"] == "null", "no Fiji was constructed"
    assert ENV["displayFilter.set"] == "false", (
        "the oracle must never leave the static that opens a window set — see §4")


@pytest.mark.parametrize("group", ["statics", "bank", "tile", "filter", "scale", "guard"])
def test_every_answerable_cell_of_the_group_agrees_with_ij1(group):
    """Every result cell of one group, PyFiji against the committed reference.

    `RESULT_COLUMNS` is the answer half of the table; the input half — `params`, `roi`,
    `maxN`, `bits` — is what `--compare` drives PyFiji *through* rather than compares. A row
    PyFiji refuses is counted here rather than skipped, so a refusal appearing where one did
    not is a failure of this test as well as of the one below it.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows, group
    refused = 0
    for row in rows:
        ours = ffs.DOORS[group](row)
        if ours.get("outcome") == "REFUSED":
            refused += 1
            continue
        for column in ffs.RESULT_COLUMNS:
            if column in ours:
                assert row[column] == str(ours[column]), (
                    f"{group}/{row['specimen']}/{row['params']}/{row['arg']} {column}")
    assert refused == (40 if group == "filter" else 0)


def test_the_only_rows_pyfiji_refuses_are_the_24_bit_ones_and_there_are_forty():
    """Forty of 208 `filter` rows, and **every one of them is the `rgb` specimen**.

    That is the shape the refusal claims: the absence is a pixel type and not an argument, so
    it partitions the table by specimen and by nothing else. Eight parameter sets by five
    rectangles is forty, so the refusal is also *complete* on that specimen — a transcription
    that refused only on the arm it happened to test would show here as a smaller number.

    ij1 answered every one of the forty, so what is missing is priced rather than assumed.
    """
    refused = [r for r in REF if r["group"] == "filter"
               and ffs.DOORS["filter"](r).get("outcome") == "REFUSED"]
    assert len(refused) == 40
    assert {r["specimen"] for r in refused} == {"rgb"}
    assert len({r["params"] for r in refused}) == 8
    assert len({r["arg"] for r in refused}) == 5
    assert {r["outcome"] for r in refused} == {"OK"}


def test_the_class_declares_seven_methods_and_the_old_tuple_named_three_it_never_had():
    """The `statics/method` rows are `getDeclaredMethods()`, and they retire a hand-written list.

    `ij1/fft_filter.py` carried `NOT_TRANSCRIBED_HERE` from
    [#352](https://github.com/aseeber/PyFiji/issues/352) until this ticket: a six-name tuple of
    what the file had *not* transcribed. Three of the six — `showDialog`, `setSignedDouble` and
    `makeFilter` — are not methods of this class at all, and it missed `filter`, `showStatus`
    and `showBandpassDialog`, which are three of the four it was supposed to be about.

    Nothing read it, so nothing could say. That is the failure mode CLAUDE.md's own running
    total keeps recording one level up — *a number is only as fresh as the thing that last
    produced it* — and the repair is the same one: derive it. `ffs.METHOD_MAP` is now the
    claim, the reference is what it is checked against, and this test is the reader.
    """
    declared = sorted(r["arg"] for r in REF
                      if r["group"] == "statics" and r["door"] == "method")
    assert declared == ["filter", "filterLargeSmall", "run", "setup", "showBandpassDialog",
                        "showStatus", "tileMirror"]
    assert sorted(ffs.METHOD_MAP) == declared
    for java_name, attr in ffs.METHOD_MAP.items():
        assert hasattr(fft_filter.FFTFilter, attr), java_name
    for phantom in ("showDialog", "setSignedDouble", "makeFilter"):
        assert phantom not in declared
        assert f" {phantom}(" not in JAVA, (
            f"{phantom} was named as untranscribed and the class has no such method")
    assert not hasattr(fft_filter, "NOT_TRANSCRIBED_HERE")


# ===========================================================================
# 2. Against the row's own measured cell
# ===========================================================================

@pytest.mark.parametrize("which", ["a", "b"])
def test_the_row_reproduces_every_watched_term_of_its_measured_cell(which, tmp_path):
    """`command-effects.tsv:320`, driven through PyFiji's own machine rather than re-derived.

    This is the destination oracle and it is not a second reading of the reference. The
    reference measures `filter(ImageProcessor)` by reflection with the statics set by hand;
    this drives a **click** — `Executer` → `PlugInFilterRunner` → `setup` → `GenericDialog`'s
    macro fork → `run` → the transform → `ContrastEnhancer` → `copyBits` → the write-back —
    and grades it against eight hex characters a running Fiji recorded before any of this
    code existed.

    **The options string is what picks the arm**, and it is the one
    `tools/command_effects.js` gives every row: `path=<tmp>/o.tif`. `getNextBoolean` reads
    `isMatch(options, key+" ")` and discards the widget's state
    (`GenericDialog.java:1340-1354`), so **every checkbox of that run read false** — the cell
    is the `doScaling`-off arm, which is the reference's `noscale` parameter set, and the
    three numeric fields took their widget defaults. A test that drove the recorded options
    string from `recorded-macros.tsv` instead would be grading a different arm and would
    disagree by a whole autoscale.

    The two specimens are not a repetition: `a` is 8-bit and takes `convertToByte`, `b` is
    16-bit and takes `convertToShort`, and only `b` can move a display range, because a
    `ByteProcessor`'s is the 0..255 field initialiser whatever its pixels are.
    """
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    imp = WindowManager.current_image
    before = cs.stack_digest(imp)
    assert CELL[f"obs_{which}"].startswith(f"img.") and before in CELL[f"obs_{which}"]

    threading.current_thread().name = "Run$_test_fft_filter"
    macro.set_options(f"path={directory}/o.tif")
    executer.Executer("Bandpass Filter...").run()
    macro.set_options(None)

    out = WindowManager.current_image
    assert IJ.logs == [], "the row runs and says nothing"
    assert cs.stack_digest(out) == cell_term("img.px", which)
    assert cs.stack_digest(out) != before, "the row moved pixels"
    assert out.min_threshold == NO_THRESHOLD, (
        "img.thr=…>none — ip.resetMinAndMax() at :147 is the only statement on this row "
        "that can clear it, and it did not until #414")
    assert cell_term("img.thr", which) == "none"
    if which == "b":
        assert out.display_range() == (float(cell_term("img.dmin", "b")),
                                       float(cell_term("img.dmax", "b")))
    else:
        # `ByteProcessor.resetMinAndMax` is `setMinAndMax(0,255)` and no scan.
        assert out.display_range() == (0.0, 255.0)
        assert cell_term("img.dmin", "a") == "0" and cell_term("img.dmax", "a") == "255"


def test_the_row_runs_through_the_props_table_and_adds_no_menu_item():
    """One label, one class, no argument — and the label is `IJ_Props.txt`'s, not a new item.

    `fft06="Bandpass Filter...",ij.plugin.filter.FFTFilter` is already in the props file this
    port ships, so `menus.py` was putting the row on screen while `ij1/fft_filter.py` held one
    public method and declared nothing. That is what makes this a *backlog* row rather than a
    missing menu entry, and it is why `MENU_ROWS` here adds a command and not an item.
    """
    props = (REPO / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'fft06="Bandpass Filter...",ij.plugin.filter.FFTFilter' in props
    assert fft_filter.MENU_ROWS == {"Bandpass Filter...": ""}
    assert fft_filter.MENU_COMMAND is fft_filter.FFTFilter
    assert not hasattr(fft_filter, "MENU_GAPS"), (
        "the refusal is a pixel type inside a row that runs, not a door")
    entry = executer.COMMANDS["Bandpass Filter..."]
    assert entry[0] is fft_filter.FFTFilter
    assert executer.is_built(entry[0], "Bandpass Filter...")


# ===========================================================================
# 3. Against nothing at all
# ===========================================================================

def test_index_zero_is_never_written_so_a_flat_region_survives_the_bank_untouched():
    """The loops start at 1 and no meeting point is 0, so the mean passes through.

    Asserted twice over, because either alone would be weak. First on ij1's text: every index
    `filterLargeSmall` writes is `col`, `backcol`, `row`, `backrow`, `maxN/2` or `rowmid` or a
    sum of two of them, and the two loop variables start at 1 — so a flat array, whose whole
    transform is one coefficient at index 0, comes back bit-identical. Second by driving it: a
    delta at index 0 over zeros is a fixed point of the bank at every size and every parameter
    set the reference carries.

    That is what makes thirteen rows of the reference's `filter` group `out_md5 == in_md5` and
    what decides which: with `doScaling` **off** a flat region round-trips exactly, and with it
    **on** it does not, because `ContrastEnhancer.stretchHistogram` is handed a zero-width
    range and the narrowing then divides by it.
    """
    assert "for (int j=1; j<maxN/2; j++)" in BANK_BODY
    assert "for (col=1; col<maxN/2; col++)" in BANK_BODY
    assert "fht[0]" not in BANK_BODY and "filter[0]" not in BANK_BODY

    for max_n in ffs.BANK_SIZES:
        for name, p in ffs.PARAMS.items():
            a = np.zeros((max_n, max_n), dtype=np.float32)
            a[0, 0] = np.float32(-24.75)
            plane = Plane(a, GRAY32)
            fft_filter.FFTFilter().filter_large_small(
                plane, 2.0 * p[0] / max_n, 2.0 * p[1] / max_n, p[2],
                (100.0 - p[3]) / 100.0)
            assert plane.pixels[0, 0] == np.float32(-24.75), (max_n, name)
            assert np.count_nonzero(plane.pixels) == 1, (max_n, name)

    unchanged = [r for r in REF if r["group"] == "filter" and r["out_md5"] == r["in_md5"]]
    assert len(unchanged) == 13
    assert {r["params"] for r in unchanged if r["specimen"] != "f32"} == {"noscale"}


def test_the_pad_is_the_smallest_power_of_two_strictly_under_1_5_times_the_longest_side():
    """`int i=2; while(i<1.5*maxN) i *= 2;` — and the comparison is against a `double`.

    So a longest side exactly 2/3 of a power of two still doubles: `maxN` of 32 gives 64 and
    not 48-rounded-up-to-64-by-luck. Swept against the rule written out here rather than
    imported from the module, and cross-checked against the `maxN` column the reference
    recorded for every `filter` row — which is the one place the two derivations meet.
    """
    assert "while(i<1.5 * maxN) i *= 2;" in FILTER_BODY

    def pad(max_n):
        i = 2
        while i < 1.5 * max_n:
            i *= 2
        return i

    # 22 and 43 are the two that say the comparison is against a `double`: 1.5*22 is 33 and
    # 1.5*43 is 64.5, so both step past a power of two the integer arithmetic would have
    # stopped at.
    assert [pad(n) for n in (1, 2, 3, 4, 5, 8, 16, 17, 21, 22, 32, 40, 43)] == [
        2, 4, 8, 8, 8, 16, 32, 32, 32, 64, 64, 64, 128]
    for row in REF:
        if row["group"] != "filter":
            continue
        x, y, w, h = (int(v) for v in row["roi"].split(","))
        assert pad(max(w, h)) == int(row["maxN"]), row["roi"]


def test_the_insertion_point_is_java_rounding_and_not_bankers_rounding():
    """`Math.round((i - roiRect.width)/2.0)` is `floor(x+0.5)`; Python's `round` is not.

    They disagree on every odd difference, which is exactly what an odd-sided selection
    produces: `odd16` is 17x9, pads to 32, and `(32-17)/2.0` is 7.5 — Java answers 8 and
    `round` answers 8 as well, but `(32-9)/2.0` is 11.5, where Java answers 12 and `round`
    answers 12... and `(8-5)/2.0` is 1.5, where Java answers 2 and `round` answers 2. The pair
    that separates them is the one `tiny8` reaches: 5 wide in an 8 pad is 1.5 and 3 high is
    2.5, and `round(2.5)` is **2** where Java's is **3**.

    Asserted against the `tile` group's own insertion points, which the reference recorded as
    ij1 computed them, so this is a measurement and not a re-derivation.
    """
    assert "(int) Math.round( (i - roiRect.width) / 2.0 )" in FILTER_BODY
    assert round(2.5) == 2, "Python's round is banker's — this is the trap"

    def java_round(x):
        import math

        return int(math.floor(x + 0.5))

    assert java_round(2.5) == 3 and java_round(1.5) == 2
    centres = {r["specimen"]: r["note"] for r in REF
               if r["group"] == "tile" and r["arg"] == "centre"}
    for name, note in centres.items():
        bits = dict(p.split("=") for p in note.split())
        size, w, h = int(bits["size"]), ffs.SPECIMENS[name][1], ffs.SPECIMENS[name][2]
        assert int(bits["x"]) == java_round((size - w) / 2.0), name
        assert int(bits["y"]) == java_round((size - h) / 2.0), name
    assert centres["tiny8"] == "size=8 x=2 y=3", (
        "3 and not 2: (8-3)/2.0 is 2.5 and Java rounds it up")


def test_find_min_and_max_keeps_the_signed_zero_java_keeps_and_numpy_does_not():
    """`if (value>max) max = value;` is strict, so the **first** of two equal maxima survives.

    `+0.0 > -0.0` is false in Java, so a scan that meets `-0.0` first ends with `max = -0.0`;
    `numpy.ndarray.max` has no such rule and answered `+0.0`. Found by this ticket's `bank`
    group — the `tol100` parameter set multiplies a mixed-sign array by zero at every index but
    one, so the whole array is signed zeros and ij1 reported `-0.0` at all four transform sizes.

    Fixed in `float_processor.find_min_and_max` by taking `finite[argmax]` rather than
    `finite.max()`: numpy returns the **first** index attaining the maximum and reaches it by
    the same `>`. The four reference rows are what grade it; this test is what says which line
    they are about.
    """
    a = np.array([-24.75, -0.0, 0.0, -0.0], dtype=np.float32)
    lo, hi = float_processor.find_min_and_max(a)
    assert np.signbit(hi) and hi == 0.0, "the first zero met was -0.0 and it wins"
    assert lo == -24.75
    # The other order, to say the rule is *first wins* rather than *negative wins*.
    b = np.array([-24.75, 0.0, -0.0], dtype=np.float32)
    assert not np.signbit(float_processor.find_min_and_max(b)[1])
    # And the four rows that measured it.
    tol100 = [r for r in REF if r["group"] == "bank" and r["params"] == "tol100"]
    assert len(tol100) == 4
    assert {r["range"].split("|")[1] for r in tol100} == {"8000000000000000"}


def test_reset_min_and_max_clears_the_threshold_on_three_types_and_not_on_rgb():
    """The three overrides clear it, the fourth does not exist — and the row is the evidence.

    `ShortProcessor:282-286` and `FloatProcessor:138-142` end `resetThreshold()` outright;
    `ByteProcessor:476-478` reaches it through `setMinAndMax(0,255)`, whose last statement is
    `minThreshold = NO_THRESHOLD`. `ColorProcessor` does not override `resetMinAndMax` at all
    and the base body is empty, so a colour image keeps whatever it had.

    `ImagePlus.reset_min_and_max` cleared the range and not the threshold until #414, which is
    invisible to every other caller in this tree and visible on this row: `img.thr` is a
    watched term of `command-effects.tsv:320` on both specimens.
    """
    from pyfiji.ij1.image_processor import NO_LUT_UPDATE

    for kind, dtype in ((GRAY8, np.uint8), (GRAY16, np.uint16), (GRAY32, np.float32)):
        imp = ImagePlus.from_array("t", np.zeros((4, 4), dtype=dtype), image_type=kind)
        imp.set_threshold(10, 20, NO_LUT_UPDATE)
        assert imp.min_threshold == 10.0
        imp.reset_min_and_max()
        assert imp.min_threshold == NO_THRESHOLD, kind
    # The field is written directly for the colour arm, because `setThreshold` on an RGB image
    # does not set one (`ImageProcessor.java:510`'s `if (this instanceof ColorProcessor)
    # return;`, which `ImagePlus.set_threshold` transcribes) — and the subject here is
    # `reset_min_and_max`, so the state it is asked to leave alone has to be arranged rather
    # than produced by a door that refuses to produce it.
    rgb = ImagePlus.from_array("t", np.zeros((4, 4), dtype=np.uint32),
                               image_type=COLOR_RGB)
    rgb.min_threshold, rgb.max_threshold = 10.0, 20.0
    rgb.reset_min_and_max()
    assert rgb.min_threshold == 10.0, "ColorProcessor has no override and the base is empty"


def test_the_roi_is_the_subject_and_a_selection_is_a_different_transform():
    """`Rectangle roiRect = ip2.getRoi()` at `:67`, and eight things follow from it.

    A filter on a selection is not the same filter masked: `maxN`, the pad, both band
    fractions, the insertion point and the origin `copyBits` writes back to are all computed
    from that rectangle. Which is why the class asks for no `SUPPORTS_MASKING` and would be
    wrong to — the runner's mask arm puts back the pixels *outside* the shape, and here
    nothing outside the rectangle was ever read.

    Driven rather than argued: the same specimen under two rectangles of different size gives
    two different pad sizes, and the pixels outside each rectangle are untouched.
    """
    assert "Rectangle roiRect = ip2.getRoi();" in FILTER_BODY
    assert "ip.copyBits(ip2, roiRect.x, roiRect.y, Blitter.COPY);" in FILTER_BODY

    before = ffs.build("edge8")
    seen = {}
    for name in ("full", "inner", "small"):
        rect = ffs.ROIS[name] or (0, 0, 32, 24)
        plane = Plane(before.copy(), GRAY8)
        f = fft_filter.FFTFilter()
        f.imp = ImagePlus.from_array("edge8", plane.pixels, image_type=GRAY8)
        f.slice, f.stack_size = 1, 1
        out = f.filter(plane, roi=rect)
        x, y, w, h = rect
        outside = np.ones(out.pixels.shape, dtype=bool)
        outside[y:y + h, x:x + w] = False
        assert np.array_equal(out.pixels[outside], before[outside]), name
        seen[name] = {r["maxN"] for r in REF if r["group"] == "filter"
                      and r["specimen"] == "edge8" and r["arg"] == name}
    assert seen == {"full": {"64"}, "inner": {"32"}, "small": {"8"}}


def test_saturate_separates_nothing_on_this_specimen_set_and_the_scale_group_says_why():
    """A parameter that never changes an output cannot be shown to be reached by that table.

    `default` and `nosat` agree on **every** one of the 26 specimen-and-rectangle keys of the
    `filter` group. That is a fact about bandpass output, which is smooth, and not about the
    call — so the `scale` group drives `ContrastEnhancer.stretchHistogram` on an input with an
    outlier in it, where the two thresholds land on different histogram bins.

    It separates at three of four transform sizes and not at the fourth, and the fourth is the
    sharper half: `getMinAndMax` computes `threshold = (int)(pixelCount*saturated/200.0)`, and
    64 pixels over 200 is **0** in integer arithmetic — so on an 8x8 input `saturated=1.0` and
    `saturated=0.0` are the same request. A specimen set of small images alone would have
    reported the parameter as dead.
    """
    keys = {}
    for row in REF:
        if row["group"] == "filter":
            keys.setdefault((row["specimen"], row["arg"]), {})[row["params"]] = row["out_md5"]
    assert len(keys) == 26
    assert all(v["default"] == v["nosat"] for v in keys.values())
    assert sum(1 for v in keys.values() if v["default"] == v["noscale"]) == 10

    scale = {}
    for row in REF:
        if row["group"] == "scale":
            scale.setdefault(row["maxN"], {})[row["arg"]] = row["range"]
    assert scale["8"]["saturate"] == scale["8"]["plain"], "64/200 is 0"
    for size in ("16", "32", "64"):
        assert scale[size]["saturate"] != scale[size]["plain"], size


def test_the_two_status_messages_differ_from_the_sibling_class_by_one_clause():
    """`if (stackSize>1 && processStack)` here; `FFTCustomFilter.showStatus` tests only the first.

    So a one-slice-at-a-time click on a stack says different things in the two classes: this
    one keeps the pipeline message and that one replaces it with a counter. Two classes, one
    submenu, one word of difference, and it is the kind a transcription copies across by
    accident.
    """
    assert "if (stackSize>1 && processStack)" in JAVA
    subject = fft_filter.FFTFilter()
    subject.stack_size, subject.slice = 17, 3
    IJ.statuses.clear()
    subject._show_status("Inverse transform")
    assert IJ.statuses[-1] == "Inverse transform", (
        "processStack is false, so the message survives")
    fft_filter.PROCESS_STACK = True
    subject._show_status("Inverse transform")
    assert IJ.statuses[-1] == "FFT Filter: 3/17"
    other = fft_custom_filter.FFTCustomFilter()
    other.stack_size, other.slice = 17, 3
    other._show_status("Filtering")
    assert IJ.statuses[-1] == "FFT: 3/17", "the sibling needs no processStack to switch"


# ===========================================================================
# 4. The named absences
# ===========================================================================

@pytest.mark.parametrize("roi", ["full", "inner"])
def test_the_24_bit_arm_refuses_by_name_and_names_both_of_its_sites(roi):
    """`ColorProcessor.getBrightness` at `:65` and `setBrightness` at `:137`, one sentence.

    The refusal is a mechanism and not a door: the label is built, three of the four depths
    run, and what is missing is a pair of methods on another class. Inventing either would
    decide the colour model's brightness definition from this row rather than from the class
    that owns it, which is `gel_analyzer.NOT_TRANSCRIBED`'s contract.

    `fft_custom_filter` names the same absence at *its* two line numbers, and the two entries
    are deliberately separate: one absence reached through two classes is two citations.
    """
    plane = Plane(ffs.build("rgb"), COLOR_RGB)
    f = fft_filter.FFTFilter()
    f.imp = ImagePlus.from_array("rgb", plane.pixels, image_type=COLOR_RGB)
    f.slice, f.stack_size = 1, 1
    with pytest.raises(NotTranscribed, match="getBrightness"):
        f.filter(plane, roi=ffs.ROIS[roi])
    sentence = fft_filter.NOT_TRANSCRIBED["brightness"]
    assert "filter:65" in sentence and "filter:137" in sentence
    assert sentence != fft_custom_filter.NOT_TRANSCRIBED["rgb"]
    assert not hasattr(image_processor, "get_brightness")


def test_the_two_snapshots_are_named_rather_than_stubbed():
    """`ip.snapshot()` at `:135` and `:144`, and exactly one runs on every arm.

    `:135` is the 24-bit path and `:144` the other three, so a click takes one copy whatever
    the depth. Both are ij1 filling the *processor's* own snapshot buffer for `Edit ▸ Undo`;
    ADR 0007 made `Plane` a frozen value with no such field, and `plugin_filter_runner`
    threads a snapshot through `run(plane, *, roi, mask, snapshot)` only for the filters that
    read one. This class reads neither, so there is nothing here to fill and the absence is
    named in the module header rather than stubbed.

    **And the copy the runner takes is not the copy ij1's two lines make**, which is the part
    worth driving rather than arguing. The flag word has no `SNAPSHOT` and no
    `SUPPORTS_MASKING`, so `_process_one_image:647-651` takes none — but `_one_slice:510-516`
    takes one anyway, because `NO_CHANGES` is clear and undo is enabled, and hands it to the
    filter as the `snapshot` keyword. So the array does arrive, this class drops it, and in
    ij1 `:144` would have **overwritten** the runner's buffer with an identical copy one
    moment later. `Undo.setup(FILTER, imp)` at `:523` is what either of them is for, and the
    measured cell's precondition says `undo=FILTER` on both specimens.
    """
    assert FILTER_BODY.count("ip.snapshot();") == 2
    assert fft_filter.FFTFilter().setup("", None) == plugin_filter.DONE
    seen = []

    class Recorder(fft_filter.FFTFilter):
        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            seen.append((roi, mask, snapshot))
            return super().run(plane, roi=roi, mask=mask, snapshot=snapshot)

    from pyfiji.ij1 import plugin_filter_runner as pfr

    imp = image_plus.ImagePlus.from_array("s", ffs.build("edge8").copy())
    WindowManager.reset()
    WindowManager.set_temp_current_image(imp)
    threading.current_thread().name = "Run$_test_fft_filter"
    macro.set_options("path=nowhere/o.tif")
    try:
        pfr.PlugInFilterRunner(Recorder(), "Bandpass Filter...", "")
    finally:
        macro.set_options(None)
        WindowManager.set_temp_current_image(None)
    assert len(seen) == 1
    roi, mask, snapshot = seen[0]
    assert roi == (0, 0, 32, 24), "the whole image, because the specimen has no selection"
    assert mask is None, "no SUPPORTS_MASKING, so the runner puts nothing back outside"
    assert snapshot is not None, "the undo copy arrives and this class does not read it"
    assert np.array_equal(snapshot.reshape(24, 32), ffs.build("edge8")), (
        "and it is the pre-filter pixels, which is what Undo.setup(FILTER) wants")
    # The flag word is taken from the reference rather than from a `setup` call, because
    # `setup` reaches the dialog two statements after the guard.
    flags = {r["arg"]: int(r["value"]) for r in REF
             if r["group"] == "statics" and r["door"] == "flags"}
    assert flags["processStack=false"] & plugin_filter.SNAPSHOT == 0
    assert flags["processStack=false"] & plugin_filter.SUPPORTS_MASKING == 0


def test_display_filter_is_guarded_on_slice_one_and_shows_the_filter_and_not_the_transform():
    """`:400-404`, the branch the oracle refuses to measure because it opens a window.

    Two things about it are readable without running it and both are asserted: the guard is
    `displayFilter && slice==1`, so a stack shows **one** filter window and not one per slice;
    and what it shows is the `filter` array — the accumulated multiplier, which
    `filterLargeSmall` maintains in step and otherwise never reads — rather than the
    transform.

    Driven here with `show` recorded rather than performed, which is the one thing
    `tools/fft_filter_reference.js` will not do: a reference that put a window on somebody's
    desktop would leave `fiji-locks.md`'s *neither* bucket, and that bucket is the whole basis
    of running it unattended. So this branch is the one place in the row where the test is the
    evidence and the reference is deliberately silent.
    """
    assert "if (displayFilter && slice==1) {" in BANK_BODY
    assert 'new ImagePlus("Filter", f).show();' in BANK_BODY
    shown = []
    original = image_plus.ImagePlus.show
    image_plus.ImagePlus.show = lambda self, status_message="": shown.append(self)
    try:
        for slice_number, expected in ((1, 1), (2, 0)):
            shown.clear()
            fft_filter.DISPLAY_FILTER = True
            subject = fft_filter.FFTFilter()
            subject.slice = slice_number
            plane = Plane(ffs.bank_input(16), GRAY32)
            subject.filter_large_small(plane, 2.0 * 40 / 16, 2.0 * 3 / 16, 0, 0.95)
            assert len(shown) == expected, slice_number
            if expected:
                assert shown[0].title == "Filter"
                # The multiplier, not the transform: every value is in 0..1 and the
                # transform's are not.
                pixels = shown[0].processor().pixels
                assert pixels.min() >= 0.0 and pixels.max() <= 1.0
                assert not np.array_equal(pixels, plane.pixels)
    finally:
        image_plus.ImagePlus.show = original


def test_setup_refuses_a_frequency_domain_image_and_the_property_has_one_writer():
    """`:45-49`, the mirror of `FFTMath.doMath`'s guard: that one wants an `FHT` and this refuses one.

    The `guard` group measured the predicate rather than the call, because `setup` reaches the
    dialog two statements later. What it recorded is that a fresh `ImagePlus` carries no `FHT`
    property and one that has been given one does — and the only writer of that property in the
    pinned tree is `FFT.doForwardTransform:290`, so no image PyFiji can produce carries one
    unless `Process ▸ FFT ▸ FFT` made it.
    """
    from pyfiji.ij1 import fht as fht_module

    guard = {r["arg"]: r["value"] for r in REF
             if r["group"] == "guard" and r["door"] == "getProperty"}
    assert guard == {"before": "null", "after": "set"}
    imp = ImagePlus.from_array("t", np.zeros((8, 8), dtype=np.uint8))
    assert imp.get_property("FHT") is None
    imp.set_property("FHT", fht_module.FHT(Plane(np.zeros((8, 8), np.float32), GRAY32)))
    IJ.logs.clear()
    assert fft_filter.FFTFilter().setup("", imp) == plugin_filter.DONE
    assert IJ.logs == ["<<error>> FFT Filter: Spatial domain image required"]
    writers = (IJ1 / "plugin" / "FFT.java").read_text(encoding="utf-8")
    assert writers.count('setProperty("FHT"') == 1


def test_the_statics_outlive_the_click_and_reset_puts_all_ten_back():
    """#222's shape on an eleventh class, and this one has ten of them.

    Every field the dialog writes is `static`, so the second click of a session gets whatever
    the first one typed — which is exactly what `recorded-defaults.tsv` caught for this row:
    its specimen-`b` options string has no `autoscale` and no `saturate` in it, because the
    generic-options run on specimen `a` had already left both false.

    `reset()` is not ij1's and needs none there: a fresh JVM is a fresh set of class
    initialisers. A test process is not fresh.
    """
    fft_filter.FILTER_LARGE_DIA = 7.0
    fft_filter.DO_SCALING_DIA = False
    fft_filter.CHOICE_INDEX = 2
    fft_filter.CHOICE_DIA = fft_filter.CHOICES[2]
    fft_filter.PROCESS_STACK = True
    fft_filter.reset()
    fields = {r["arg"]: r["value"] for r in REF
              if r["group"] == "statics" and r["door"] == "field"}
    assert len(fields) == 10
    for name in fields:
        assert ffs.pyfiji_statics({"door": "field", "arg": name})["value"] == fields[name]
    # `filterIndex` is in that ten and is read nowhere in the class — the one dead static.
    assert JAVA.count("filterIndex") == 1
    assert fft_filter.FILTER_INDEX == 1
