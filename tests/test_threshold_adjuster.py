"""`Image ▸ Adjust ▸ Threshold...` — [#452](https://github.com/aseeber/PyFiji/issues/452) and
[#555](https://github.com/aseeber/PyFiji/issues/555), which made the row run.

Four kinds of evidence, and none of them is a reading somebody typed:

* **the committed cell** (`docs/wayfinder/command-effects.tsv:158`), which is where the finding
  starts and where #555 ends: one click moves the 8-bit specimen's threshold to `98-255` and
  leaves the 16-bit one's alone, and §7 drives both;
* **the pinned 1.54p tree**, which is where the reason is — the five statements in four files
  that make `ThresholdAdjuster.java:452-453` answer differently for a `ByteProcessor` and a
  `ShortProcessor` that were thresholded the same way;
* **the reference instrument's own specimen recipe** (`tools/command_effects.js:1922-1933`),
  which §7 rebuilds rather than approximating with a blank stack — because `98` is a number
  the histogram of those pixels produces and a blank image's histogram does not;
* **the registry**, which is where the answer lands: `Threshold...` out of `MECHANISM_GAPS`
  and into `COMMANDS`, and `ij.plugin.frame.PlugInDialog`'s group of the queue's largest entry
  emptied.

`build/ij1src` is gitignored, so the tree-reading tests **skip** rather than pass when it is
not unpacked — `tests/test_compiler_rows.py`'s `needs_tree` idiom, and for its reason.

**No Fiji was launched and no `jjs` was run.** The one purpose-built reference this row could
have taken is the colour-model comparison itself, and it did not need taking: `command-effects.tsv:158`
already records the two answers, and the tree records why. §2 is that argument written as
assertions, so a future reader disagreeing with it has something to run.
"""
from __future__ import annotations

import pathlib
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import (auto_thresholder, binary, executer, prefs,   # noqa: E402
                        threshold_adjuster, undo)
from pyfiji.ij1 import results_table                                 # noqa: E402
from pyfiji.ij1 import thresholder as thresholder_module             # noqa: E402
from pyfiji.ij1 import ij as ij_module                               # noqa: E402
from pyfiji.ij1.image_plus import (ImagePlus, NO_THRESHOLD,          # noqa: E402
                                   java_round_to_int)
from pyfiji.ij1.image_processor import NO_LUT_UPDATE                 # noqa: E402
from pyfiji.ij1.roi import Roi                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

needs_tree = pytest.mark.skipif(not IJ1.exists(),
                                reason="build/ij1src is not unpacked")

#: The one label this ticket owns, exactly as `IJ_Props.txt:124` spells it once the `[T]`
#: shortcut is parsed out.
LABEL = "Threshold..."
PATH = "Image > Adjust > " + LABEL

#: The mechanism this row used to name — spelled in halves so that this file is not its own
#: first hit when a sweep looks for a live refusal string, `tests/test_contrast_adjuster.py`'s
#: rule and `tools/redaction_sweep`'s argument for it.
MECHANISM = "a non-image top-level " + "window"

EFFECTS = {r["label"]: r for r in cs.effects()}

#: The two per-specimen files. `command-effects.tsv` carries the *changed* terms per specimen;
#: these carry the whole recorded state, which is where a term that did **not** change — the
#: palette digest — can be read.
PER_SPECIMEN = {half: {r["label"]: r
                       for r in cs.read_tsv(f"command-effects.{half}.tsv")}
                for half in ("a", "b")}


def java(name):
    """One file of the pinned tree, split into lines so a citation can be indexed 1-based."""
    return (IJ1 / name).read_text(encoding="utf-8", errors="replace").split("\n")


def line(name, n):
    return java(name)[n - 1]


@pytest.fixture(autouse=True)
def _restore_static():
    """`threshold_adjuster.method` is ij1's `static String method` (`:39`) and `set_method`
    writes it, so a test that set it would hand the next one a poisoned class — which is the
    defect §4 is about, and leaking it would make §4 pass for the wrong reason.

    `mode` is the other static and `instance` is a window that outlives a test, so this is
    also `tests/test_contrast_adjuster.py`'s `_empty_registry`: reset **before** as well as
    after, because §7 starts from an empty desktop.
    """
    saved = threshold_adjuster.method
    # `runThresholdCommand` (`:860-861`) writes **another module's** two statics, so a test
    # that drives `Apply` hands the next file a `Thresholder` whose background is `Dark`.
    # `tests/test_thresholder.py::test_the_dialog_is_ij1s_own_seven_fields_in_ij1s_order`
    # found that as an order flake within an hour of this file being written, which is the
    # argument for restoring them here rather than there: the leak is this file's.
    saved_thresholder = (thresholder_module._static_method,
                         thresholder_module._static_background)
    WindowManager.reset()
    threshold_adjuster.instance = None
    threshold_adjuster.mode = threshold_adjuster.RED
    prefs.reset()
    yield
    if threshold_adjuster.instance is not None:
        threshold_adjuster.instance.close()
    WindowManager.reset()
    threshold_adjuster.instance = None
    threshold_adjuster.mode = threshold_adjuster.RED
    threshold_adjuster.method = saved
    (thresholder_module._static_method,
     thresholder_module._static_background) = saved_thresholder
    prefs.reset()


@pytest.fixture
def listening(app):
    """Install the door for one test, as `ui/main_window` installs it for a session.

    Takes no argument, `tests/test_channels.py`'s shape rather than
    `tests/test_contrast_adjuster.py`'s — this class is one menu row.
    """
    from pyfiji.ui.threshold_adjuster import ThresholdAdjusterWindow

    threshold_adjuster.show_listener = ThresholdAdjusterWindow
    try:
        yield
    finally:
        threshold_adjuster.show_listener = None


def specimen(bits=8):
    """ADR 0014's specimen, **pixels included** — `tools/command_effects.js:1922-1951`.

    Every other suite in this tree builds its specimen with `image_stack.create`, which is
    `IJ.createImage` and therefore all zeros, and says so: *"the pixels are not the reference's
    (nothing here grades a pixel)"*. This row grades one. `img.thr=51-199>98-255` is
    `threshold+1` where `threshold` is `Default`'s answer for the histogram of the roi, so the
    pixels **are** the term — a blank 8-bit image answers 128 through `bilevel` and a blank
    one's roi answers nothing at all.

    So the two recipes are transcribed from the instrument, including the four pixels patched
    into slice 1 (`:1929`) and the one `:2227-2229` increments after the threshold is set. The
    roi, the overlay and the undo slot are the reference's `pre_` columns.
    """
    if bits == 8:
        arr = np.zeros((17, 64, 64), dtype=np.uint8)
        z, y, x = np.indices(arr.shape)
        arr[:] = (x * 4 + y * 7 + (z + 1) * 11) % 256              # :1928
        arr[0, 0, 0], arr[0, 0, 1] = 0, 255                        # :1929
        arr[0, 0, 2], arr[0, 0, 3] = 127, 128
    else:
        arr = np.zeros((16, 64, 96), dtype=np.uint16)
        z, y, x = np.indices(arr.shape)
        arr[:] = np.where(z == 0,                                  # :1944-1946
                          61000 + ((x * 5 + y * 13) % 2000),
                          60000 + ((x * 5 + y * 13 + (z + 1) * 29) % 5536))
    imp = ImagePlus("s.tif", arr)
    imp.roi = Roi(32, 32, 16, 16)                                  # :2217
    if bits == 8:
        imp.set_threshold(51, 199, NO_LUT_UPDATE)                  # :2221
        imp.plane()[1, 0] = (int(imp.plane()[1, 0]) + 1) % 256     # :2227-2229
    else:
        imp.set_threshold(61259, 62009, NO_LUT_UPDATE)
        imp.plane()[1, 0] = (int(imp.plane()[1, 0]) + 1) % 65536
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    undo.Undo.what = undo.FILTER                                   # :2226
    undo.Undo.image_id = imp.id
    return imp


# ===========================================================================
# 1. The row: one label, one class, and the partition moves
# ===========================================================================

def test_the_row_no_longer_declares_a_gap_and_declares_a_command():
    """The partition's move: `NeedsMechanism` -> `runs`, once.

    `executer._register_module` reads `MENU_GAPS` first and `MENU_ROWS` second and `_claim`
    refuses a label declared twice, so this is also the assertion that the old table is gone
    rather than shadowed.

    `docs/wayfinder/non-image-windows.md` §1 predicted that the queue's largest entry *"will
    fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each window class lands"*. This is the `1`,
    and it is the first member of that table whose class-sized group and label-sized group are
    the same number — so it is the one fall the prediction could not be loose about.
    """
    assert not hasattr(threshold_adjuster, "MENU_GAPS")
    assert not hasattr(threshold_adjuster, "NOT_TRANSCRIBED_SENTENCE"), (
        "the gaps-era sentence; `NOT_TRANSCRIBED` is the running row's three arms")
    assert LABEL not in executer.MECHANISM_GAPS
    factory, arg = executer.COMMANDS[LABEL]
    assert factory is threshold_adjuster.ThresholdAdjuster
    assert arg == threshold_adjuster.MENU_ROWS[LABEL] == ""
    assert executer.is_built(factory, LABEL)
    assert LABEL not in cs.live_refusals()
    ours, commands = cs.pyfiji_rows()
    shown = [r for r in ours if r["path"] == PATH]
    assert len(shown) == 1
    assert cs.classify_row(shown[0], commands) == "runs"


def test_the_entry_this_row_left_keeps_its_name_and_loses_its_last_PlugInDialog():
    """No name retires, and the `ij.plugin.frame.PlugInDialog` group empties.

    Both halves derived: the entry is still named by other labels' sentences, and no surviving
    refusal in the tree names this class. `tests/test_plug_in_frame.py` carries the counts;
    what is asserted here is the *shape*, which is what a count without it would not explain.
    """
    live = cs.live_refusals()
    still = [sentence for sentence in live.values()
             if cs.mechanism_named(sentence) == MECHANISM]
    assert still, "the entry keeps other labels; this landing retires no vocabulary"
    dialog = "ij.plugin.frame." + "PlugInDialog"
    assert not [sentence for sentence in still if dialog in sentence]


def test_the_three_surviving_refusals_are_read_off_the_module_and_buy_no_vocabulary():
    """`NOT_TRANSCRIBED`'s three arms, `contrast_adjuster`'s shape.

    A mechanism entry would mean a label waiting on one of them, and none is: all three sit
    **inside** a row that runs. `test_no_sentence_is_spelled_in_this_file` is the guard that
    keeps this assertion from being a copy of the sentences.
    """
    assert set(threshold_adjuster.NOT_TRANSCRIBED) == {"stack", "nan", "method"}
    for arm, sentence in threshold_adjuster.NOT_TRANSCRIBED.items():
        with pytest.raises(NotTranscribed) as raised:
            threshold_adjuster._refuse(arm)
        assert sentence in str(raised.value), arm
        assert cs.mechanism_named(sentence) is None, arm


def test_no_sentence_is_spelled_in_this_file():
    """This file reads the sentences off the module; it must not contain one.

    `tools/prose_pins` and `tools/claim_audit` both sweep `git ls-files`, so a fixture that
    spelled a refusal would be read as a live claim — #241's and #235's defect, twice. The
    The window is **48** characters rather than `tests/test_contrast_adjuster.py`'s 24, and
    the widening is a reading rather than a weakening: these three sentences name Python
    identifiers this file legitimately calls (`auto_thresholder.get_threshold`,
    `ChannelSplitter.getChannel`), so a 24-character run catches a call and not a copy. 48 is
    longer than any identifier in them and shorter than any clause.
    """
    text = pathlib.Path(__file__).read_text(encoding="utf-8")
    for sentence in threshold_adjuster.NOT_TRANSCRIBED.values():
        longest = max(len(word) for word in sentence.split())
        assert longest < 48, "the window has to be wider than any identifier in the sentence"
        for start in range(0, len(sentence) - 48):
            assert sentence[start:start + 48] not in text, sentence[start:start + 48]


# ===========================================================================
# 2. The committed cell, and the one statement that decides it
# ===========================================================================

def test_the_cell_moves_the_8_bit_threshold_and_not_the_16_bit_one():
    """`command-effects.tsv:158`, both specimens. This is the whole ticket in one assertion.

    Specimen a is 8-bit and its `img.thr` term moves; specimen b is 16-bit and carries no
    `img.thr` term at all, which in this file's grammar means *unchanged*. Both specimens
    arrived with a threshold set the same way, which is what makes the asymmetry a finding
    rather than a difference in the inputs.
    """
    row = EFFECTS[LABEL]
    assert row["klass"] == "ij.plugin.frame.ThresholdAdjuster"
    assert row["tier"] == "specimen-dependent"
    assert "img.thr=51-199>98-255" in row["obs_a"]
    assert "img.thr" not in row["obs_b"]
    # The threshold both specimens arrive with, and the one they leave with.
    assert "thr=51-199" in row["pre_a"] and "thr=61259-62009" in row["pre_b"]
    assert "img.thr=98-255" in row["after_a"]
    assert "img.thr=61259-62009" in row["after_b"]
    # The window is the other half of both cells, and it is the same half on each.
    for obs in (row["obs_a"], row["obs_b"]):
        assert "dlg=ThresholdAdjuster[Threshold]" in obs
        assert "Threshold" in obs.split("wins=")[1]


def test_both_specimens_are_thresholded_the_same_way_by_the_instrument():
    """`tools/command_effects.js:2221` — `NO_LUT_UPDATE`, on an image opened from a TIFF.

    Read off the instrument rather than assumed, because every statement in §2 rests on it:
    it is the LUT-update mode that decides whether `baseCM` is forked, and it is the *open*
    that decides whether the model it is forked from is the shared static one.
    """
    src = (ROOT / "tools" / "command_effects.js").read_text(
        encoding="utf-8").split("\n")
    assert src[2221 - 1].strip() == \
        "ip.setThreshold(lo, hi, ImageProcessor.NO_LUT_UPDATE);"
    assert src[2201 - 1].strip() == 'var imp = IJ.openImage(W + "/s.tif");'


@needs_tree
def test_the_deciding_statement_is_a_colour_model_comparison_ij1_doubts():
    """`ThresholdAdjuster.java:452-453`, including the comment ij1 left on it.

    `//does not work???` is the only self-doubting comment in the file, and it is attached to
    the statement the two halves of the cell disagree about.
    """
    assert "boolean isThreshold = minThreshold != ImageProcessor.NO_THRESHOLD" \
        in line("plugin/frame/ThresholdAdjuster.java", 452)
    got = line("plugin/frame/ThresholdAdjuster.java", 453)
    assert "ip.getCurrentColorModel() != ip.getColorModel();" in got
    assert got.rstrip().endswith("//does not work???")
    # The true arm is a round trip and the false arm replaces the threshold.
    assert "autoSetLevels(imp);" in line("plugin/frame/ThresholdAdjuster.java", 470)
    assert "scaleUpAndSet(ip, minThreshold, maxThreshold);" \
        in line("plugin/frame/ThresholdAdjuster.java", 474)


@needs_tree
def test_the_comparison_reads_baseCM_and_not_the_threshold():
    """`ImageProcessor.java:159`/`:163` against `:180` — the two accessors are not a pair.

    `getColorModel` returns `baseCM` when it is set and `getCurrentColorModel` always returns
    `cm`, so `a != b` is *"has this processor's LUT been forked"* and never *"is a threshold
    set"*. The docstring above `:159` says as much in ij1's own words.
    """
    ip = "process/ImageProcessor.java"
    assert "public ColorModel getColorModel() {" in line(ip, 159)
    assert "return baseCM;" in line(ip, 163)
    assert "public ColorModel getCurrentColorModel() {" in line(ip, 180)
    assert "return cm;" in line(ip, 182)


@needs_tree
def test_only_the_byte_processor_inherits_the_NO_LUT_UPDATE_early_return():
    """The five statements in four files, and the missing one is the finding.

    `ImageProcessor.setThreshold` returns on `NO_LUT_UPDATE` **above** the `baseCM = cm` that
    forks the model; `ByteProcessor` reaches that body through `super`. `ShortProcessor` and
    `FloatProcessor` override the method and neither override contains the early return, so
    both fork on a call ij1's own base class treats as a no-op.
    """
    ip, bp = "process/ImageProcessor.java", "process/ByteProcessor.java"
    sp, fp = "process/ShortProcessor.java", "process/FloatProcessor.java"
    assert "if (lutUpdate==NO_LUT_UPDATE)" in line(ip, 521)
    assert line(ip, 522).strip() == "return;"
    assert "baseCM = cm;" in line(ip, 526)
    assert "public void setThreshold(" in line(bp, 480)
    assert "super.setThreshold(minThreshold, maxThreshold, lutUpdate);" in line(bp, 481)

    for name, decl, fork, default in ((sp, 1130, 1148, 1157), (fp, 1061, 1076, 1085)):
        assert "public void setThreshold(" in line(name, decl)
        assert "baseCM = cm;" in line(name, fork)
        assert "cm = getDefaultColorModel();" in line(name, default)
        body = java(name)[decl - 1:default]
        assert not [ln for ln in body if "NO_LUT_UPDATE" in ln], name


@needs_tree
def test_an_opened_tiff_does_not_share_the_static_default_colour_model():
    """The other half of the identity comparison, and without it §2 proves nothing.

    `:1157` installs the shared static `defaultColorModel` as `cm` while `baseCM` keeps what
    the processor had. That is a *difference* only if what it had was a different object —
    and `FileOpener` gives every opened image a freshly constructed one, content-identical to
    the static (`command-effects.tsv:158` records the same `img.lut` digest for both
    specimens) and not the same object.
    """
    assert "public ColorModel createColorModel(FileInfo fi) {" \
        in line("io/FileOpener.java", 509)
    assert "return LookUpTable.createGrayscaleColorModel(fi.whiteIsZero);" \
        in line("io/FileOpener.java", 513)
    assert "public static ColorModel createGrayscaleColorModel(boolean invert) {" \
        in line("LookUpTable.java", 118)
    assert "new IndexColorModel(8, 256, rLUT, gLUT, bLUT)" in line("LookUpTable.java", 135)
    assert "defaultColorModel = new IndexColorModel(8, 256, r, g, b);" \
        in line("process/ImageProcessor.java", 2678)
    # `command-effects.tsv`'s `after_` columns are the *changed* terms; the whole state is in
    # the per-specimen files beside it, which is where the palette digest lives.
    a_lut = re.search(r"img\.lut=(\S+?);", PER_SPECIMEN["a"][LABEL]["after_all"]).group(1)
    b_lut = re.search(r"img\.lut=(\S+?);", PER_SPECIMEN["b"][LABEL]["after_all"]).group(1)
    assert a_lut.startswith("256:")
    assert a_lut == b_lut


@needs_tree
def test_an_auto_threshold_on_16_bit_could_not_have_left_62009_in_place():
    """`ImageProcessor.java:763-765` — the corroboration, and it is one line of Java.

    `scaleAndSetThreshold` sends an upper slider level of exactly 255 to 65535 on a 16-bit
    image rather than to the display maximum. A dark-background auto threshold produces
    `upper=255` (`:663`), so had specimen b taken `autoSetLevels` its upper bound would have
    become 65535 and the cell would carry an `img.thr` term. It does not.
    """
    ip = "process/ImageProcessor.java"
    assert "if (upper==255.0) {" in line(ip, 763)
    assert "if (bitDepth==16)" in line(ip, 764)
    assert "upper = 65535;" in line(ip, 765)
    assert "{lower=threshold+(addOne?1:0); upper=tmax;}" in line(ip, 663)
    assert "img.thr" not in EFFECTS[LABEL]["obs_b"]


# ===========================================================================
# 3. `is_threshold`, `scale_down`, `scale_up`, `d2s` — the arithmetic above the window
# ===========================================================================

def test_is_threshold_is_an_identity_comparison_and_not_an_equality_one():
    """`:453`'s `!=` on two references is Java's identity test, so this is `is not`.

    The measured specimens are the case that tells the two apart: two 256-entry grey ramps
    with the same contents and different identities. An equality test answers *false* where
    ij1 answers *true*, which would flip the arm `setup` takes on every 16-bit image.
    """
    ramp = tuple(range(256))
    one, other = list(ramp), list(ramp)
    assert one == other and one is not other
    assert threshold_adjuster.is_threshold(51.0, one, other) is True
    assert threshold_adjuster.is_threshold(51.0, one, one) is False


def test_is_threshold_needs_both_conjuncts():
    """`minThreshold != NO_THRESHOLD` is the first and the colour models are the second."""
    a, b = object(), object()
    assert threshold_adjuster.is_threshold(51.0, a, b) is True
    assert threshold_adjuster.is_threshold(NO_THRESHOLD, a, b) is False
    assert threshold_adjuster.is_threshold(NO_THRESHOLD, a, a) is False


def test_scale_down_is_the_identity_on_a_byte_processor():
    """`:569-570`. The 8-bit arm returns the level untouched, sliders and pixels being the
    same coordinate — which is why specimen a's `51` and `199` are also slider positions."""
    assert threshold_adjuster.scale_down(51.0, 0.0, 255.0, True) == 51.0
    assert threshold_adjuster.scale_down(199.0, 7.0, 9.0, True) == 199.0


def test_scale_down_and_scale_up_round_trip_specimen_b():
    """`:574` against `:587`, on the numbers the reference actually holds.

    `command-effects.tsv:158`'s specimen b is a 16-bit image at display range 60000..65535
    carrying a 61259-62009 threshold. The arm `setup` takes for it is `scaleDown` then
    `scaleUpAndSet`, and this is why that arm leaves no trace in the cell.
    """
    lo_raw, hi_raw, dmin, dmax = 61259.0, 62009.0, 60000.0, 65535.0
    lo = threshold_adjuster.scale_down(lo_raw, dmin, dmax, False)
    hi = threshold_adjuster.scale_down(hi_raw, dmin, dmax, False)
    assert 0.0 < lo < hi < 255.0
    assert round(threshold_adjuster.scale_up(lo, dmin, dmax)) == lo_raw
    assert round(threshold_adjuster.scale_up(hi, dmin, dmax)) == hi_raw


def test_scale_down_clamps_at_both_ends_and_surrenders_on_a_flat_range():
    """`:575`, `:576` and `:579` — three arms, and the third is a sentinel rather than a clamp."""
    assert threshold_adjuster.scale_down(-5.0, 0.0, 100.0, False) == 0.0
    assert threshold_adjuster.scale_down(500.0, 0.0, 100.0, False) == 255.0
    assert threshold_adjuster.scale_down(50.0, 9.0, 9.0, False) == NO_THRESHOLD
    assert threshold_adjuster.scale_up(50.0, 9.0, 9.0) == NO_THRESHOLD


def test_scale_up_has_no_byte_arm_because_it_does_not_need_one():
    """`:583-590` against `:568-580` — the asymmetry is ij1's and is transcribed, not levelled.

    An 8-bit processor reports 0 and 255, which makes the general formula the identity by
    arithmetic. A transcription that added the missing branch would agree here and hide the
    fact that the two functions are not mirror images in the source.
    """
    for level in (0.0, 51.0, 199.0, 255.0):
        assert threshold_adjuster.scale_up(level, 0.0, 255.0) == level


def test_d2s_spends_digits_on_small_numbers_and_takes_one_back_from_a_minus_sign():
    """`:674-678`, one assertion per rung, compared against the formatter rather than against
    a typed string — so the test says *which precision* was chosen and stays true if
    `ResultsTable.d2s` is ever corrected."""
    assert threshold_adjuster.d2s(1234.5) == results_table.d2s(1234.5, 2)
    assert threshold_adjuster.d2s(50.5) == results_table.d2s(50.5, 3)
    assert threshold_adjuster.d2s(5.5) == results_table.d2s(5.5, 4)
    # `:677` — a negative number in the 4-digit rung drops back to 3, and that is a fourth
    # statement rather than a wider test on `:676`.
    assert threshold_adjuster.d2s(-5.5) == results_table.d2s(-5.5, 3)
    assert results_table.d2s(-5.5, 3) != results_table.d2s(-5.5, 4)


def test_d2s_hands_a_million_to_the_scientific_arm():
    """`:678`'s ternary, and the two arms have to disagree or the branch is decoration."""
    assert threshold_adjuster.d2s(2e6) == ij_module.d2s(2e6, -2)
    assert ij_module.d2s(2e6, -2) != results_table.d2s(2e6, 2)
    assert threshold_adjuster.d2s(999999.0) == results_table.d2s(999999.0, 2)


# ===========================================================================
# 4. `setMethod` compares its argument with itself
# ===========================================================================

@needs_tree
def test_the_validity_loop_compares_the_parameter_with_the_parameter():
    """`ThresholdAdjuster.java:998`. The statement, read out of the tree rather than described.

    Both sides of `startsWith` are the parameter, so the loop over `methodNames` — declared at
    `:997` and never dereferenced inside the body — cannot reject anything.
    """
    f = "plugin/frame/ThresholdAdjuster.java"
    assert "for (int i=0; i<methodNames.length; i++) {" in line(f, 997)
    assert line(f, 998).strip() == \
        "if (thresholdingMethod.startsWith(thresholdingMethod)) {"
    assert "methodNames[i]" not in line(f, 998)


def test_set_method_accepts_a_name_that_is_not_one_of_the_seventeen():
    """The consequence, in this port. A membership test would reject `Bogus`; ij1 does not.

    `METHOD_NAMES` is `auto_thresholder.get_methods()` and is asserted here to be the list the
    vacuous loop walks, so the test says *what was not checked* and not merely *that nothing
    was*.
    """
    assert threshold_adjuster.METHOD_NAMES == auto_thresholder.get_methods()
    assert "Bogus" not in threshold_adjuster.METHOD_NAMES
    threshold_adjuster.set_method("Bogus")
    assert threshold_adjuster.get_method() == "Bogus"


def test_set_method_keeps_the_first_word_only():
    """`:1005-1007` — the truncation that `IJ.setAutoThreshold` relies on, and the `>0` in it.

    A leading space means `indexOf` returns 0, `index>0` is false and the whole string
    survives; the boundary is ij1's and a `>=0` would empty the field instead.
    """
    threshold_adjuster.set_method("Otsu dark 16-bit stack")
    assert threshold_adjuster.get_method() == "Otsu"
    threshold_adjuster.set_method(" leading")
    assert threshold_adjuster.get_method() == " leading"


def test_set_method_ignores_none_and_leaves_the_static_alone():
    """`:994-995`, the one argument ij1 does reject."""
    threshold_adjuster.set_method("Huang")
    threshold_adjuster.set_method(None)
    assert threshold_adjuster.get_method() == "Huang"


def test_the_default_method_is_read_off_auto_thresholder_rather_than_typed():
    """`:31` and `:39` — `method = methodNames[DEFAULT]`, the same string twice in the tree and
    once here."""
    assert threshold_adjuster.DEFAULT == 0
    assert threshold_adjuster.METHOD_NAMES[threshold_adjuster.DEFAULT] == "Default"
    assert threshold_adjuster.method == "Default"


@needs_tree
def test_IJ_hands_over_the_option_string_after_swallowing_the_exception():
    """`IJ.java:1502`, `:1504` and `:1508` — the order is the finding.

    The call that would have rejected an invalid name throws into a `catch` that logs and
    continues, and the assignment to this class's static happens afterwards regardless. So the
    two are not guarded by each other.
    """
    f = "IJ.java"
    assert "ip.setAutoThreshold(method);" in line(f, 1502)
    assert "log(e.getMessage());" in line(f, 1504)
    assert "ThresholdAdjuster.setMethod(method);" in line(f, 1508)
    assert 'throw new IllegalArgumentException("Invalid method' \
        in line("process/ImageProcessor.java", 623)
    assert "return ThresholdAdjuster.getMethod();" in line("macro/Functions.java", 1713)


# ===========================================================================
# 5. The class's shape: a `run` that is not the row's, and a superclass ij1 misnames
# ===========================================================================

@needs_tree
def test_the_only_run_in_the_class_is_runnables():
    """`:873` is `public void run()`; `PlugIn`'s entry is `run(String)` and is not overridden.

    Derived by scanning the class's own span rather than asserted at one line, because the
    claim is an absence: *no* `run(String)` anywhere in it. The one it inherits is
    `PlugInDialog.java:29-30`, an empty pair of braces.
    """
    f = "plugin/frame/ThresholdAdjuster.java"
    body = java(f)[18 - 1:1037]
    runs = [ln.strip() for ln in body if re.search(r"\brun\s*\(", ln)]
    assert "public void run() {" in runs
    assert not [ln for ln in runs if re.match(r"(public |)void run\s*\(\s*String", ln)]
    assert "public void run(String arg) {" in line("plugin/frame/PlugInDialog.java", 29)
    assert line("plugin/frame/PlugInDialog.java", 30).strip() == "}"


@needs_tree
def test_the_class_extends_PlugInDialog_and_ij1s_own_comment_says_PlugInFrame():
    """`:18` against `:932`, and `ij1/binary.py` used to repeat the comment.

    Since #406 built `ui/plug_in_frame.PlugInFrame` the two superclasses are no longer
    interchangeable in this port: a row filed under `PlugInFrame` would read as buildable.
    """
    f = "plugin/frame/ThresholdAdjuster.java"
    assert "public class ThresholdAdjuster extends PlugInDialog" in line(f, 18)
    assert line(f, 932).strip() == "/** Overrides close() in PlugInFrame. */"
    assert "public void close() {" in line("plugin/frame/PlugInDialog.java", 41)
    assert "PlugInDialog" in binary.__doc__
    assert "is a `PlugInFrame` PyFiji does not have" not in binary.__doc__


@needs_tree
def test_the_two_threshold_rows_of_this_submenu_have_the_same_guard_negated():
    """`ThresholdAdjuster.java:76` against `ColorThresholder.java:96` — one `!`, two buckets.

    That difference was why one row was `MENU_ROWS` and the other `MENU_GAPS` until #555;
    both are `MENU_ROWS` now, and the guard is still the measurement
    `docs/wayfinder/adjust-rows.md` §1 makes for the submenu's other pair — a 24-bit click
    gets an error box from one and a window from the other.
    """
    mine = line("plugin/frame/ThresholdAdjuster.java", 76)
    theirs = line("plugin/frame/ColorThresholder.java", 96)
    assert "getBitDepth()==24" in mine
    assert "getBitDepth()!=24" in theirs
    assert threshold_adjuster.RGB_BIT_DEPTH == 24
    from pyfiji.ij1 import color_thresholder
    assert color_thresholder.RGB_BIT_DEPTH == threshold_adjuster.RGB_BIT_DEPTH
    assert "Color Threshold..." in color_thresholder.MENU_ROWS
    assert LABEL in threshold_adjuster.MENU_ROWS


@needs_tree
def test_the_constants_are_the_sources_strings():
    """The declared surface, each against the line it came from — `memory_monitor.SIZE`'s
    reason for declaring it at all, and this is what makes the declaration checkable.

    The error message is reassembled from `:78-84`'s Java literals rather than compared to a
    typed copy, because that is the direction a transcription error runs in.
    """
    f = "plugin/frame/ThresholdAdjuster.java"
    assert 'super("Threshold");' in line(f, 74)
    assert threshold_adjuster.WINDOW_TITLE == "Threshold"
    assert '"Threshold Adjuster",' in line(f, 77)
    assert threshold_adjuster.ERROR_TITLE == "Threshold Adjuster"

    literals = []
    for n in range(78, 85):
        literals += re.findall(r'"((?:[^"\\]|\\.)*)"', line(f, n))
    rebuilt = "".join(literals).replace("\\n", "\n")
    assert threshold_adjuster.ERROR_MESSAGE == rebuilt

    assert 'static final String[] modes = {"Red","B&W", "Over/Under"};' in line(f, 28)
    assert threshold_adjuster.MODES == ("Red", "B&W", "Over/Under")
    assert (threshold_adjuster.RED, threshold_adjuster.BLACK_AND_WHITE,
            threshold_adjuster.OVER_UNDER) == (0, 1, 2)
    assert "int RED=0, BLACK_AND_WHITE=1, OVER_UNDER=2;" in line(f, 27)
    assert "int sliderRange = 256;" in line(f, 46)
    assert threshold_adjuster.SLIDER_RANGE == 256
    assert "static final double defaultMinThreshold = 0;" in line(f, 29)
    assert "static final double defaultMaxThreshold = 255;" in line(f, 30)
    assert (threshold_adjuster.DEFAULT_MIN_THRESHOLD,
            threshold_adjuster.DEFAULT_MAX_THRESHOLD) == (0.0, 255.0)
    assert threshold_adjuster.instance is None
    assert "static ThresholdAdjuster instance;" in line(f, 36)


@needs_tree
def test_the_six_preference_keys_are_the_six_close_writes():
    """`:21-26` declare them and `:937-942` are the only writes — so the tuple is complete in
    both directions, which a list of five would not have been.

    `ij1/prefs.py` carries none of them, and after #555 that is a **divergence rather than an
    absence** — the window exists now and declines to write `IJ_Prefs.txt` under ADR 0011. The
    tail of this test is what makes the divergence checked instead of declared: each key's
    value in the person's own preferences file is compared against the default
    `ui/threshold_adjuster` uses in its place, and the five agree.
    """
    f = "plugin/frame/ThresholdAdjuster.java"
    declared = {}
    for n in range(21, 27):
        name, value = re.search(r'String (\w+) = "([^"]+)"', line(f, n)).groups()
        declared[name] = value
    assert declared == {
        "LOC_KEY": "threshold.loc", "MODE_KEY": "threshold.mode",
        "DARK_BACKGROUND": "threshold.dark", "NO_RESET": "threshold.no-reset",
        "RAW_VALUES": "threshold.raw", "SIXTEEN_BIT": "threshold.16-bit"}
    ours = {name: getattr(threshold_adjuster, name) for name in declared}
    assert ours == declared
    # `close()`'s six consecutive writes, `:937-942` — one per declared key and no seventh,
    # which is what makes the tuple complete in both directions rather than merely long enough.
    written = java(f)[937 - 1:942]
    assert len(written) == 6
    for name in declared:
        assert len([ln for ln in written if name in ln]) == 1, name
    assert "Prefs.saveLocation(LOC_KEY, getLocation());" in written[0]
    assert all("Prefs.set(" in ln for ln in written[1:])

    prefs_src = (ROOT / "src" / "pyfiji" / "ij1" / "prefs.py").read_text(encoding="utf-8")
    audit = (ROOT / "docs" / "wayfinder" / "ij-prefs-audit.md").read_text(encoding="utf-8")
    fixture = (ROOT / "docs" / "wayfinder" / "ij-prefs-fixture.txt").read_text(
        encoding="utf-8")
    for value in declared.values():
        assert value not in prefs_src, value
        # Five of the six are in the person's own preferences file and the sixth is not.
        assert (("." + value + "=") in fixture) == (value != "threshold.16-bit"), value
        assert (("`." + value + "`") in audit) == (value != "threshold.16-bit"), value


def test_the_five_defaults_this_window_uses_are_the_five_values_the_fixture_carries():
    """The divergence, measured — `ui/threshold_adjuster`'s fifth docstring section.

    No `Key`, so the window reads ij1's **defaults**; the person's `IJ_Prefs.txt` is in
    `docs/wayfinder/ij-prefs-fixture.txt`; and the row's cell was measured on an install
    holding that file. The claim is that the two agree for all five behaviour keys, which is
    why `"Default dark no-reset"` is the option string both compose — and `.threshold.dark`
    is the one that could have gone either way, because its default is **another preference**
    (`:211`, `Prefs.blackBackground`) rather than a literal.

    Checked rather than stated: if somebody's file disagrees, this says so and the cell is the
    thing that moved.
    """
    fixture = {}
    for raw in (ROOT / "docs" / "wayfinder" / "ij-prefs-fixture.txt").read_text(
            encoding="utf-8").splitlines():
        if raw.startswith(".threshold."):
            key, _, value = raw.partition("=")
            fixture[key[1:]] = value
    assert fixture == {"threshold.dark": "true", "threshold.loc": "-654,126",
                       "threshold.mode": "0", "threshold.no-reset": "true",
                       "threshold.raw": "false"}
    defaults = {
        threshold_adjuster.DARK_BACKGROUND: prefs.black_background(),   # :211
        threshold_adjuster.MODE_KEY: threshold_adjuster.RED,            # :97
        threshold_adjuster.NO_RESET: True,                              # :220
        threshold_adjuster.RAW_VALUES: False,                           # :229
        threshold_adjuster.SIXTEEN_BIT: False,                          # :221
    }
    assert defaults[threshold_adjuster.DARK_BACKGROUND] is True, (
        "the one default that is another preference, and it agrees with the fixture")
    for key, default in defaults.items():
        if key not in fixture:
            assert key == threshold_adjuster.SIXTEEN_BIT and default is False
            continue
        spelled = ("true" if default is True else "false" if default is False
                   else str(default))
        assert spelled == fixture[key], key


# ===========================================================================
# 7. The window: the cell driven, both specimens, every term
# ===========================================================================

def test_the_committed_cell_is_reproduced_on_both_specimens(app, listening):
    """`command-effects.tsv:158`, driven — the ticket's landing criterion.

    Read the cell out of `cs.effects()` first and assert its shape, then drive
    `executer.run(LABEL)` and assert each term against the live state. Never against a
    literal: the `98` below comes out of `auto_thresholder.default_iso_data` over the roi's
    histogram, and the only thing that says it should be 98 is the committed row.
    """
    row = EFFECTS[LABEL]
    assert "wins=Results>Results|Threshold" in row["obs_a"]
    assert "dlg=ThresholdAdjuster[Threshold]" in row["obs_a"]
    assert "img.thr=51-199>98-255" in row["obs_a"]
    assert "img.thr" not in row["obs_b"], "the 16-bit threshold is kept"

    imp = specimen(8)
    assert (imp.min_threshold, imp.max_threshold) == (51.0, 199.0)
    assert WindowManager.get_non_image_titles() == ()

    executer.run(LABEL)

    assert WindowManager.get_non_image_titles() == (
        threshold_adjuster.WINDOW_TITLE,)                              # wins
    assert threshold_adjuster.instance.get_title() == "Threshold"      # dlg
    assert (imp.min_threshold, imp.max_threshold) == (98.0, 255.0)     # img.thr


def test_the_16_bit_specimen_keeps_the_threshold_it_arrived_with(app, listening):
    """The other half of the same cell, and the half the colour-model comparison decides.

    Same gesture, same code path, opposite answer — and the only difference is that
    `ShortProcessor.setThreshold` forked `baseCM` where `ByteProcessor`'s inherited early
    return did not. §2 is why; this is that, driven.
    """
    imp = specimen(16)
    assert imp.base_color_model is not None, "the 16-bit fork, :1148"
    assert imp.current_color_model() is not imp.get_color_model()

    executer.run(LABEL)

    assert WindowManager.get_non_image_titles() == (threshold_adjuster.WINDOW_TITLE,)
    assert (imp.min_threshold, imp.max_threshold) == (61259.0, 62009.0)


def test_the_eight_bit_answer_is_the_rois_and_not_the_planes(app, listening):
    """`IJ.java:1496`'s `ip.setRoi(imp.getRoi())`, which is one statement and the whole number.

    Dropping the roi would still have produced a plausible pair — `128-255` instead of
    `98-255` — so this is the assertion that separates *the transcription is right* from *the
    transcription produced numbers*. The two answers are derived from the same histogram
    helper the port uses, not quoted.
    """
    imp = specimen(8)
    plane = imp.plane()
    whole = np.bincount(plane.ravel(), minlength=256).tolist()
    roi = np.bincount(plane[32:48, 32:48].ravel(), minlength=256).tolist()
    assert auto_thresholder.get_threshold("Default", whole) == 127
    assert auto_thresholder.get_threshold("Default", roi) == 97

    executer.run(LABEL)
    assert imp.min_threshold == 98.0, "threshold + 1, the dark-background non-inverted arm"


def test_a_second_click_raises_the_window_rather_than_replacing_it(app, listening):
    """`:87-93` — the singleton door, and it is `contrast_adjuster`'s with the title test gone.

    One title, so there is nothing to compare: every second click is a raise. And it does
    three things `ContrastAdjuster`'s does not — re-`setup` with `enableAutoThreshold` **true**,
    arm `firstActivation`, and `updateScrollBars`.

    **`:88` is overwritten by `:90` whenever there is a current image**, because `setup` ends
    with `firstActivation = false` at `:485` on every path that gets past its null guard. So
    the statement is live exactly when `WindowManager.getCurrentImage()` is null — the one
    case where `setup` returns at `:427` before reaching `:485` — and both halves are driven
    here. Nothing in ij1 says so; it falls out of the two line numbers.
    """
    specimen(8)
    executer.run(LABEL)
    first = threshold_adjuster.instance
    first.first_activation = False

    executer.run(LABEL)

    assert threshold_adjuster.instance is first, "raised, not replaced"
    assert first.first_activation is False, ":88 armed it and :485 cleared it again"
    assert WindowManager.get_non_image_titles() == (threshold_adjuster.WINDOW_TITLE,)

    WindowManager.set_current_image(None)
    executer.run(LABEL)
    assert first.first_activation is True, ":88 stands when setup returns at :427"


def test_an_rgb_image_gets_the_error_box_and_no_window(app, listening):
    """`:76-85`, and it was unreachable before #555 because the whole row refused.

    Neither ADR 0014 specimen is RGB, so this arm has no cell and is driven instead. The
    message is the module's constant, which §6 has already checked against the Java.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    imp = ImagePlus("rgb", np.zeros((8, 8), np.uint32), image_type=COLOR_RGB)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    assert imp.bit_depth() == threshold_adjuster.RGB_BIT_DEPTH

    executer.run(LABEL)

    assert threshold_adjuster.instance is None
    assert WindowManager.get_non_image_titles() == ()
    assert ij_module.IJ.get_error_message() == threshold_adjuster.ERROR_MESSAGE


def test_the_window_has_the_widgets_the_constructor_builds(app, listening):
    """`:116-268` — the plot, the percentile label, two sliders, two fields, two choices,
    five checkboxes and four buttons, counted off the module's own tables."""
    specimen(8)
    executer.run(LABEL)
    window = threshold_adjuster.instance

    assert [name for name, _ in threshold_adjuster.CHECKBOXES] == list(window.checkboxes)
    assert list(threshold_adjuster.BUTTONS) == list(window.buttons)
    assert window.method_choice.count() == len(threshold_adjuster.METHOD_NAMES)
    assert window.method_choice.currentText() == threshold_adjuster.method
    assert window.mode_choice.count() == len(threshold_adjuster.MODES)
    assert window.min_slider.maximum() == threshold_adjuster.SLIDER_RANGE - 1
    assert window.max_slider.maximum() == threshold_adjuster.SLIDER_RANGE - 1
    # `:682-683` — both scrollbars carry `(int)` of the two 0-255 levels, and on an 8-bit
    # image `scale_down` is the identity, so they are the threshold itself.
    assert (window.min_slider.value(), window.max_slider.value()) == (98, 255)
    assert (window.min_label.text(), window.max_label.text()) == ("98", "255")
    assert window.percentiles.text().endswith("%")
    assert window.plot.histogram is not None and len(window.plot.histogram) == 256


def test_the_four_buttons_each_reach_their_action(app, listening):
    """`:301-315` into `:916-924` — one gesture per button, driven through the worker.

    `Set` is not driven here: it opens a `GenericDialog` and `:793`'s `IJ.wait(500)` would
    make this test take half a second per call. `Auto`, `Apply` and `Reset` are, and each is
    asserted on what it leaves rather than on the flag it set.
    """
    imp = specimen(8)
    executer.run(LABEL)
    window = threshold_adjuster.instance

    window.worker_idle.clear()
    window._action_performed("Reset")                                  # :304-305
    assert window.worker_idle.wait(5)
    assert not imp.is_threshold(), ":733's resetThreshold"

    window.worker_idle.clear()
    window._action_performed("Auto")                                   # :306-307
    assert window.worker_idle.wait(5)
    assert (imp.min_threshold, imp.max_threshold) == (98.0, 255.0), (
        ":831-833, a reset then a setup with auto enabled")

    # `Apply` is **not** driven on this specimen, and the reason is a finding: it is a
    # 17-slice stack, so `runThresholdCommand` reaches `Thresholder.convertStack` and its
    # `Convert Stack to Binary` dialog (`Thresholder.java:86`) rather than the mask. `apply`'s
    # `catch (Exception e) {}` (`:856`) is **empty**, so that would have passed silently with
    # the image untouched — which is what an assertion on the pixels here would have hidden.
    assert imp.stack_size() > 1


def test_apply_converts_a_single_image_to_a_mask(app, listening):
    """`:855`'s `runThresholdCommand` into `ij1/thresholder.Thresholder.run("mask")`.

    On **one** image, because a stack takes `convertStack`'s dialog instead — see the test
    above. The two statics `:860-861` write are the window's method and background choices and
    are this port's only caller of either setter.
    """
    from pyfiji.ij1 import thresholder as thresholder_module

    imp = ImagePlus("one", np.arange(256, dtype=np.uint8).reshape(16, 16))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    imp.set_threshold(98, 255, NO_LUT_UPDATE)
    executer.run(LABEL)
    window = threshold_adjuster.instance

    window._run_threshold_command()

    assert thresholder_module._static_method == threshold_adjuster.method    # :860
    assert thresholder_module._static_background == "Dark"                   # :861
    assert set(np.unique(imp.plane())) <= {0, 255}


def test_apply_on_an_unthresholded_image_errors_rather_than_converting(app, listening):
    """`:838-840` — *"Threshold is not set"*, the one guard `apply` has."""
    imp = specimen(8)
    executer.run(LABEL)
    window = threshold_adjuster.instance
    imp.reset_threshold()
    ij_module.IJ.get_error_message()                                   # drain

    window._apply(imp)

    assert ij_module.IJ.get_error_message() == "Threshold is not set"


def test_the_stack_histogram_checkbox_refuses_by_name(app, listening):
    """`:1081-1087` — the one arm of this running row a click can reach that is not built.

    Driven rather than asserted on the dict: a refusal nothing calls is a sentence, and ADR
    0018 wants the raise to be where the arm is.
    """
    imp = specimen(8)
    executer.run(LABEL)
    window = threshold_adjuster.instance
    assert imp.stack_size() > 1, "the third conjunct of entireStack"
    # `blockSignals` so the tick does not also wake the worker: `:410-411` makes this a
    # `conditionalAutoAdjust` and the image *is* thresholded, so an unblocked tick raises the
    # same refusal on the background thread, where pytest reports it as an unhandled thread
    # exception rather than as this test's finding. The arm is the same one either way.
    blocked = window.stack_histogram.blockSignals(True)
    window.stack_histogram.setChecked(True)
    window.stack_histogram.blockSignals(blocked)
    assert window.entire_stack(imp)
    with pytest.raises(NotTranscribed) as raised:
        window.plot.set_histogram(imp, True, False)
    assert threshold_adjuster.NOT_TRANSCRIBED["stack"] in str(raised.value)


def test_dragging_the_upper_slider_removes_the_no_threshold_sentinel(app, listening):
    """`:722-725`, ij1's own *"remove NO_THRESHOLD"* — and only this slider has it.

    So the **upper** thumb can re-threshold an image whose levels `setup` cleared and the
    lower one cannot, which is the asymmetry `_adjust_min_threshold`'s docstring names and
    nothing else in the class would show.

    The sentinel is in the window's `minThreshold` **field**, which `setup:471-472` writes
    when it finds no threshold and `reset` does not — so the state is produced the way a
    click produces it: reset, then invalidate so the next `setup` runs.
    """
    imp = specimen(8)
    executer.run(LABEL)
    window = threshold_adjuster.instance
    window.worker_idle.clear()
    window._action_performed("Reset")
    assert window.worker_idle.wait(5)
    assert not imp.is_threshold()

    window.previous_image_id = 0                                       # :796's invalidation
    window.setup_image(imp, False)                                     # :471-472
    assert window.min_threshold == NO_THRESHOLD

    window.worker_idle.clear()
    window._adjustment_value_changed("max", 200)
    assert window.worker_idle.wait(5)
    assert imp.is_threshold()
    assert (imp.min_threshold, imp.max_threshold) == (0.0, 200.0)


def test_closing_the_window_clears_the_static_and_stops_the_worker(app, listening):
    """`:933-946` — `super.close()`, `instance = null`, `done = true`, and the notify.

    The six `Prefs` writes are ADR 0011's absence; what is asserted is the four statements
    that are not about preferences.
    """
    specimen(8)
    executer.run(LABEL)
    window = threshold_adjuster.instance

    window.close()

    assert threshold_adjuster.instance is None                         # :935
    assert window._done is True                                        # :936
    assert WindowManager.get_non_image_titles() == ()                  # super.close()
    window._thread.join(5)
    assert not window._thread.is_alive()


def test_update_is_a_no_op_with_no_window_and_a_re_read_with_one(app, listening):
    """`:968-980`, both arms — and `ij1/binary.py:343` is the caller #555 wired.

    The closed-window arm is the one that call relies on: `Process ▸ Binary ▸ Options...`
    flipping *Black background* fires this, and with no Threshold window open it has to return
    on the first statement rather than raise.
    """
    assert threshold_adjuster.instance is None
    threshold_adjuster.update()                                        # :969, returns

    imp = specimen(8)
    executer.run(LABEL)
    window = threshold_adjuster.instance
    window.previous_image_id = imp.id
    imp.reset_threshold()

    threshold_adjuster.update()                                        # :975-977

    assert window.previous_image_id == imp.id, "setup wrote it back at :481"
    assert not imp.is_threshold(), ":976 passes enableAutoThreshold=false"


def test_binary_options_calls_update_only_when_black_background_moved(app):
    """`Binary.java:93-96` — the comparison, and `ij1/binary.py` now makes the call.

    Derived from the source rather than driven, because the dialog's listener wants a live
    `GenericDialog`: what matters is that the call is inside the `if` and that the module
    imports the name at all, which is what the struck-through absence in `binary.__doc__`
    claims.
    """
    src = (ROOT / "src" / "pyfiji" / "ij1" / "binary.py").read_text(encoding="utf-8")
    assert "threshold_adjuster.update()" in src
    body = src.split("if prefs.black_background() != bb:")[1].splitlines()[1]
    assert body.strip() == "threshold_adjuster.update()"
    assert "~~" in binary.__doc__, "the absence is struck through, not deleted"


# ===========================================================================
# 8. The arithmetic #555 added, graded where it can be
# ===========================================================================

def test_bilevel_short_circuits_above_the_switch_for_one_and_two_bin_histograms():
    """`:46-48` and `:166-188` — a binary mask never reaches an algorithm.

    Both the one-bin and the two-bin answers subtract one, and `bilevelSubractOne` is
    `addOne`, which `setAutoThreshold` clears only for a 16-bit histogram. So the third
    assertion is the shape that reaches the switch.
    """
    one = [0] * 256
    one[200] = 50
    assert auto_thresholder.bilevel(one) == 199
    assert auto_thresholder.bilevel(one, False) == 200
    two = [0] * 256
    two[0] = two[255] = 50
    assert auto_thresholder.bilevel(two) == 254, "the *second* bin, less one"
    three = [0] * 256
    three[0] = three[128] = three[255] = 50
    assert auto_thresholder.bilevel(three) == -1
    assert auto_thresholder.get_threshold("Default", list(one)) == 199


def test_ij_iso_data_restores_the_two_sentinel_bins_on_both_exits():
    """`:131-134` zero them and `:140`/`:161` put them back — the mutation is net nothing.

    Asserted on both exits, because only one of them is on the common path: the early
    `min>=max` return at `:141-144` is the one a reader is likely to miss.
    """
    data = [0] * 256
    data[0], data[255] = 7, 9
    for i in range(60, 200):
        data[i] = 3
    before = list(data)
    auto_thresholder.ij_iso_data(data)
    assert data == before, "the loop exit"

    empty = [0] * 256
    empty[0], empty[255] = 7, 9
    before = list(empty)
    assert auto_thresholder.ij_iso_data(empty) == 128, "data.length/2, :143"
    assert empty == before, "the min>=max exit"


def test_default_iso_data_damps_the_mode_and_ij_iso_data_does_not():
    """`:118-121` against `:126-163` — one spike, two answers, and the difference is the damp.

    A histogram with a background spike more than twice the runner-up is what the damp exists
    for; the two functions agree on a histogram without one, which is the control.
    """
    spiked = [0] * 256
    spiked[5] = 5000
    for i in range(60, 250):
        spiked[i] = 20
    assert (auto_thresholder.default_iso_data(spiked)
            != auto_thresholder.ij_iso_data(list(spiked)))
    flat = [0] * 256
    for i in range(50, 200):
        flat[i] = 100
    assert (auto_thresholder.default_iso_data(flat)
            == auto_thresholder.ij_iso_data(list(flat)))


def test_the_option_string_is_default_dark_no_reset_on_a_fresh_install():
    """`:508` — four words, and which four is what `command-effects.tsv:158` is the answer to.

    `"16"` sets `histogram16` *and* clears `addOne` through two separate `String.contains`
    tests (`ImageProcessor.java:599-600`), which is why the `16-bit` word is not merely a bin
    count.
    """
    assert threshold_adjuster.method_and_options(True, False, False, True) == \
        "Default dark no-reset"
    assert threshold_adjuster.method_and_options(False, False, False, False) == "Default"
    assert threshold_adjuster.method_and_options(True, True, True, True) == \
        "Default dark 16-bit stack no-reset"


def test_scale_and_set_threshold_sends_255_to_the_type_ceiling():
    """`ImageProcessor.java:763-768` — the asymmetry `scale_up` does not have.

    An `upper` of exactly 255.0 means *the top of the type* on 16- and 32-bit and a position
    in the display range on anything else, which is the arithmetic
    `test_an_auto_threshold_on_16_bit_could_not_have_left_62009_in_place` argues from.
    """
    imp = ImagePlus("s", np.full((8, 8), 1000, np.uint16))
    imp.set_display_range(900.0, 1100.0)
    imp.scale_and_set_threshold(128.0, 255.0, NO_LUT_UPDATE)
    assert imp.max_threshold == 65535.0, ":764-765"
    # `ShortProcessor.setThreshold:1160` rounds the pair it stores, so the interpolated
    # 1000.39 lands as 1000 — the one place a 16-bit threshold is not the expression.
    assert imp.min_threshold == 1000.0
    assert java_round_to_int(900 + (128.0 / 255.0) * 200) == 1000
    # And 0.0 at the other end is **not** interpolated either: `:758-760` has a 32-bit arm
    # and no 16-bit one, so a lower of exactly zero passes straight through to `setThreshold`
    # and a 16-bit image's band starts at 0 rather than at its display minimum. The two ends
    # are asymmetric in which types they special-case, not only in what they special-case to.
    imp.scale_and_set_threshold(0.0, 128.0, NO_LUT_UPDATE)
    assert imp.min_threshold == 0.0


def test_roi_hash_code_changes_when_the_roi_moves_and_not_otherwise():
    """`:961-963` over `Roi.java:2873-2876` — the staleness term `setup:449` reads.

    ij1's comment is *"typically changes if it is moved, even though it is still the same
    object"*; the identity half has no exact counterpart (`id()` stands in for Java's
    `hashCode()`), so what is asserted is the equivalence, which is all `!=` needs.
    """
    assert threshold_adjuster.roi_hash_code(None) == 0
    roi = Roi(10, 20, 30, 40)
    first = threshold_adjuster.roi_hash_code(roi)
    assert threshold_adjuster.roi_hash_code(roi) == first, "unmoved"
    roi.x = 11
    assert threshold_adjuster.roi_hash_code(roi) != first, "moved in x"
    roi.x = 10
    assert threshold_adjuster.roi_hash_code(roi) == first
    roi.y = 21
    assert threshold_adjuster.roi_hash_code(roi) != first, "moved in y"


# ---------------------------------------------------------------------------
# AutoThresholder.Otsu — brief P6. The oracle is a headless `jjs` run against the pinned
# `ij-1.54p.jar` (`-Djava.awt.headless=true`, static calls only, no ImageJ instance): the
# four histograms below were built identically in the script and here, and the answers are
# what `AutoThresholder.Otsu(int[])` and `new AutoThresholder().getThreshold(Method.Otsu, h)`
# printed on 2026-11-12. Both agreed on every case.
# ---------------------------------------------------------------------------

def _otsu_specimen(kind: str, n: int) -> list[int]:
    """The script's four histogram recipes. `floor(x + 0.5)` is JavaScript's `Math.round`."""
    import math

    out = []
    for i in range(n):
        if kind == "bimodal":
            v = math.floor(1000 * math.exp(-((i - 60) / 15) ** 2)
                           + 600 * math.exp(-((i - 180) / 25) ** 2) + 0.5)
        elif kind == "ramp":
            v = (i * 37 + 11) % 101
        elif kind == "sparse":
            v = 1 + (i % 5) if i % 8 == 0 else 0
        else:                                   # "wide16": a 16-bit histogram, cropped at :51-61
            v = 5 + ((i * 13) % 29) if 300 <= i < 900 else 0
        out.append(v)
    return out


#: (recipe, length, what headless ij1 answered for both `Otsu` and `getThreshold`).
OTSU_ORACLE = [("bimodal", 256, 120), ("ramp", 256, 127), ("sparse", 256, 120),
               ("wide16", 1200, 598)]


@pytest.mark.parametrize("kind,n,expected", OTSU_ORACLE)
def test_otsu_agrees_with_headless_ij1(kind, n, expected):
    hist = _otsu_specimen(kind, n)
    assert auto_thresholder.get_threshold("Otsu", hist) == expected
    if n == 256:
        # No crop on an 8-bit histogram, so the direct call answers the same.
        assert auto_thresholder.otsu(hist) == expected


def test_otsu_on_an_empty_histogram_is_integer_min_value():
    """`:869`'s `1.0/0` is Infinity and every `histo` is NaN, so `:898` never fires and
    `:891`'s `Integer.MIN_VALUE` comes back — headless ij1 printed `-2147483648`. Python's
    division would have raised instead."""
    assert auto_thresholder.otsu([0] * 256) == -2147483648


def test_otsu_is_short_circuited_by_bilevel():
    """`:46-48` run `bilevel` before the switch, so a two-bin histogram never reaches Otsu."""
    hist = [0] * 256
    hist[10], hist[200] = 50, 70
    assert auto_thresholder.get_threshold("Otsu", hist) == 199


def test_otsu_dark_sets_the_threshold_above_the_otsu_bin(app):
    """Workflow 1's `setAutoThreshold("Otsu dark")`: the dark, non-inverted arm keeps the band
    above the answer, `threshold+1 .. 255`, as `Default` does in
    `test_the_eight_bit_answer_is_the_rois_and_not_the_planes`."""
    hist = _otsu_specimen("bimodal", 256)
    plane = np.repeat(np.arange(256, dtype=np.uint8), hist)
    side = int(np.ceil(np.sqrt(plane.size)))
    pad = side * side - plane.size
    # Pad with copies of the mode bin's value so the histogram is a known edit of the recipe.
    plane = np.concatenate([plane, np.full(pad, 60, np.uint8)]).reshape(side, side)
    padded = np.bincount(plane.ravel(), minlength=256).tolist()
    expected = auto_thresholder.otsu(padded)
    imp = ImagePlus("otsu", plane)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    ij_module.IJ.set_auto_threshold(imp, "Otsu dark")

    assert (imp.min_threshold, imp.max_threshold) == (expected + 1.0, 255.0)
