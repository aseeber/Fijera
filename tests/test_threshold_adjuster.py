"""`Image ▸ Adjust ▸ Threshold...` — [#452](https://github.com/aseeber/PyFiji/issues/452).

Three kinds of evidence, and none of them is a reading somebody typed:

* **the committed cell** (`docs/wayfinder/command-effects.tsv:158`), which is where the finding
  starts: one click moves the 8-bit specimen's threshold and leaves the 16-bit one's alone;
* **the pinned 1.54p tree**, which is where the reason is — the five statements in four files
  that make `ThresholdAdjuster.java:452-453` answer differently for a `ByteProcessor` and a
  `ShortProcessor` that were thresholded the same way;
* **the registry**, which is where the answer lands: one `NeedsMechanism` row under
  `a non-image top-level window`, naming `ij.plugin.frame.PlugInDialog`.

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

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import (auto_thresholder, binary, executer,          # noqa: E402
                        threshold_adjuster)
from pyfiji.ij1 import results_table                                 # noqa: E402
from pyfiji.ij1 import ij as ij_module                               # noqa: E402
from pyfiji.ij1.image_plus import NO_THRESHOLD                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

needs_tree = pytest.mark.skipif(not IJ1.exists(),
                                reason="build/ij1src is not unpacked")

#: The one label this ticket owns, exactly as `IJ_Props.txt:124` spells it once the `[T]`
#: shortcut is parsed out.
LABEL = "Threshold..."
PATH = "Image > Adjust > " + LABEL

#: The mechanism the refusal names — the queue's largest entry, and not a new name.
MECHANISM = "a non-image top-level window"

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
    defect §4 is about, and leaking it would make §4 pass for the wrong reason."""
    saved = threshold_adjuster.method
    yield
    threshold_adjuster.method = saved


# ===========================================================================
# 1. The row: one label, one mechanism, and the bucket the ticket asked for
# ===========================================================================

def test_the_row_refuses_by_a_mechanism_already_in_the_queue():
    """`MENU_GAPS` reaches `executer.MECHANISM_GAPS`, and the sentence names one mechanism.

    The name is deliberately not new: `docs/wayfinder/non-image-windows.md` §1's reading is
    that this entry falls in *class-sized* groups, and this row joins the
    `ij.plugin.frame.PlugInDialog` group rather than starting one.
    """
    assert executer.MECHANISM_GAPS[LABEL] is threshold_adjuster.NOT_TRANSCRIBED_SENTENCE
    assert cs.mechanism_named(threshold_adjuster.NOT_TRANSCRIBED_SENTENCE) == MECHANISM
    matched = [name for name, pattern in cs.MECHANISM_NAMES
               if re.search(pattern, threshold_adjuster.NOT_TRANSCRIBED_SENTENCE)]
    assert matched == [MECHANISM]


def test_the_row_classifies_NeedsMechanism_and_leaves_the_backlog_answerable():
    """The ticket's destination criterion, asserted at the row rather than at the count.

    `NotBuilt` and `an unbuilt arm` are the two buckets #452 had to leave; `NeedsMechanism` is
    a row that is answered and still queued, which is what `command_survey.BACKLOG` means.
    """
    ours, commands = cs.pyfiji_rows()
    shown = [r for r in ours if r["path"] == PATH]
    assert len(shown) == 1
    assert cs.classify_row(shown[0], commands) == "NeedsMechanism"
    factory, sentence = executer.COMMANDS[LABEL]
    assert factory is executer.NeedsMechanism
    assert sentence is threshold_adjuster.NOT_TRANSCRIBED_SENTENCE


def test_a_click_raises_rather_than_returning_quietly():
    """`ThresholdAdjuster.run` is never reached through `executer` — the row is a gap — but
    the class is declared, and a class that answered a click with `None` would be the false
    green ADR 0018 exists to prevent."""
    with pytest.raises(NotTranscribed) as excinfo:
        threshold_adjuster.ThresholdAdjuster().run("")
    assert MECHANISM in str(excinfo.value)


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

    This is why one row is `MENU_ROWS` and the other `MENU_GAPS`, and it is the measurement
    `docs/wayfinder/adjust-rows.md` §1 makes for the submenu's other pair.
    """
    mine = line("plugin/frame/ThresholdAdjuster.java", 76)
    theirs = line("plugin/frame/ColorThresholder.java", 96)
    assert "getBitDepth()==24" in mine
    assert "getBitDepth()!=24" in theirs
    assert threshold_adjuster.RGB_BIT_DEPTH == 24
    from pyfiji.ij1 import color_thresholder
    assert color_thresholder.RGB_BIT_DEPTH == threshold_adjuster.RGB_BIT_DEPTH
    assert "Color Threshold..." in color_thresholder.MENU_ROWS
    assert LABEL in threshold_adjuster.MENU_GAPS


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

    `ij1/prefs.py` carries none of them, `contrast_adjuster.LOC_KEY`'s reason: nothing here can
    open the window that would save one.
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
