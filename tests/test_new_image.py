"""PyFiji's `File ▸ New ▸ Image...` and `IJ.createImage` against ij1 1.54p's own, cell for cell.

Three references, measured by `tools/new_image_reference.js` under the bundled JRE's `jjs` with
no Fiji running and nothing opened:

    docs/wayfinder/new-image-reference.tsv   929 windowless rows, 16 groups
    docs/wayfinder/new-image-dialog.tsv       43 rows of `showDialog` under macro options,
                                              in its own JVM (#94's rule)
    docs/wayfinder/new-image-oom.tsv          28 rows of `createStack`'s out-of-memory arm
                                              and `ImageStack.trim`, at a stated -Xmx

Findings in `docs/wayfinder/new-image.md` (#93).

Three tiers, failing differently on purpose — the arrangement `test_duplicator.py`,
`test_concatenator.py`, `test_filters3d.py` and `test_file_saver.py` share:

- **Against the committed references** — one test per group over every cell, plus a test of
  each reference's own *shape*, because a table that has quietly lost a column still reports
  that every cell agrees. Runs anywhere: no Fiji, nothing under `build/`, and both sides build
  every specimen from the row's own recipe.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it: that `white` is an inverted LUT and not a pixel value on two of the four bit
  depths; that two creators dereference the null they just assigned; that `getFill`'s zero
  alias is what makes the dialog's choice index work; that the fill clamp turns a bad
  preference into a guaranteed exception; that `java.util.Random`'s cached second gaussian is
  cleared by `setSeed`; and that `strict_math.log` is fdlibm rather than the platform's.
- **The three smFRET call sites and the named absences** — what
  `IJ.createImage(title, "16-bit black", w, h, 1)` produces, and every arm that refuses.
"""
from __future__ import annotations

import csv
import math
import re
import pathlib
import struct
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import new_image_survey as ns                                        # noqa: E402

from pyfiji.ij1 import byte_processor, color_processor, image_plus    # noqa: E402
from pyfiji.ij1 import image_processor                                # noqa: E402
from pyfiji.ij1 import image_stack, java_random, macro, new_image     # noqa: E402
from pyfiji.ij1 import prefs, short_processor, strict_math            # noqa: E402
from pyfiji.ij1 import ij as ij_module                               # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                # noqa: E402

REF = ns.read_rows(ns.REFERENCE)
DLG = ns.read_rows(ns.DIALOG)
OOM = ns.read_rows(ns.OOM)
GROUPS = sorted({r["group"] for r in REF})
OOM_GROUPS = sorted({r["group"] for r in OOM})


def _env(path) -> dict[str, str]:
    with path.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


@pytest.fixture(autouse=True)
def _macro_thread():
    """**The thread has to be named `Run$_…` or a dialog test opens a real modal window.**

    `Macro.getOptions()` gates on the thread's *name* (`Macro.java:86-95`), so
    `macro.set_options(...)` writes an entry nothing can read unless the name starts with
    `Run$_` or `RMI TCP` — and `GenericDialog` then latches `macro=false` and reaches
    `show_listener`. Under pytest that raises rather than blocking (#94's fifty-eighth caution
    made it raise on purpose), but the failure would name the listener and not the thread.

    Put back afterwards, along with the options table and `NewImage`'s six statics, because all
    three are process-global and a leak makes a *later* test fail in whatever order pytest chose.
    """
    saved_name = threading.current_thread().name
    saved_statics = dict(new_image.STATICS)
    threading.current_thread().name = "Run$_test_new_image"
    yield
    macro.set_options(None)
    threading.current_thread().name = saved_name
    new_image.STATICS.clear()
    new_image.STATICS.update(saved_statics)
    image_processor.set_random_seed(float("nan"))


# ===========================================================================
# 1. Against the committed references
# ===========================================================================

@pytest.mark.parametrize("group", GROUPS)
def test_every_cell_of_the_windowless_reference_agrees(group):
    """One test per group, over every column the survey compares.

    `ns.pyfiji_row` is `--compare`'s own driver, shared deliberately: two spellings of *how a
    row is driven* is how a suite and its survey come to disagree about what passed.

    A row either side threw on is compared on everything **except** the exception's wording,
    which would be matching Java's `IllegalArgumentException` spelling;
    `test_the_bad_bit_depth_is_the_only_throw_createImage_has` and
    `test_two_creators_dereference_the_null_they_just_assigned` pin the two that reach it.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows, group
    for row in rows:
        got = ns.pyfiji_row(row)
        if got["outcome"] in ("REFUSED", "NO SPECIMEN", "POINTER"):
            continue
        columns = (ns.THREW_COLUMNS if "THREW" in (row["outcome"], got["outcome"])
                   else ns.RESULT_COLUMNS)
        if (row["outcome"] != "OK" or got["outcome"] != "OK"
                or ns.group_has_no_image(row)):
            columns = tuple(c for c in columns if c != "title")
        for column in columns:
            if row.get(column, "-") == "-" and column not in got:
                continue
            if (row["group"], row["note"], column) in ns.KNOWN_DIVERGENCES:
                continue
            assert str(got.get(column, "-")) == str(row[column]), (
                group, row["door"], row["bd"], row["fill"], row["opts"],
                f'{row["w"]}x{row["h"]}x{row["slices"]}', column)


@pytest.mark.parametrize("group", OOM_GROUPS)
def test_every_cell_of_the_out_of_memory_reference_agrees(group):
    """The `trim` rows exactly; the `oom` rows refuse by name.

    Split because the two halves of that table are different kinds of claim, and the survey's
    `OOM_REFUSAL` says which: `ImageStack.trim`'s slice arithmetic is a rule and is compared,
    `createStack`'s `catch(OutOfMemoryError)` is an arm PyFiji has no heap to reach.
    """
    rows = [r for r in OOM if r["group"] == group]
    assert rows, group
    for row in rows:
        got = ns.pyfiji_row(row)
        if group == "oom":
            assert got["outcome"] == "REFUSED"
            assert "no JVM heap" in got["answer"]
            continue
        assert got["stacksize"] == row["stacksize"], row["slices"]
        assert got["answer"] == row["answer"], row["slices"]


def test_every_cell_of_the_dialog_reference_agrees():
    """All 43 `showDialog` rows, including the four that throw and the one with no instrument."""
    saved = dict(new_image.STATICS)
    try:
        for row in DLG:
            got = ns.dialog_row(row)
            for column in ns.DIALOG_RESULT:
                if column not in got:
                    continue
                want, have = str(row[column]), str(got[column])
                if column == "answer" and want.startswith("THREW"):
                    assert have.startswith("THREW"), (row["group"], row["options"])
                    continue
                assert have == want, (row["group"], row["options"], column)
    finally:
        new_image.STATICS.clear()
        new_image.STATICS.update(saved)


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A table that has quietly lost a column still reports *"every cell agrees"*.

    `measuring.md` §3's rule from #87. The counts are the assertion: fourteen groups whose
    sizes say each door was driven, three tables, and a header that is exactly the two column
    lists the survey declares.
    """
    assert len(REF) == 934
    assert len(DLG) == 43
    assert len(OOM) == 28
    sizes = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert sizes == {
        # 4 bit depths x 5 fills x 7 shapes x 3 slice counts.
        "create": 420,
        # The same, at bit depth 24 with SIGNED_INT: 5 x 7 x 3.
        "signed": 105,
        # 12 odd options x 4 bit depths, plus 7 invalid bit depths.
        "odd": 55,
        # `getFill` over 0..17, exhaustively.
        "getfill": 18,
        # `getSize`'s boundary, at the two-gigapixel edge and either side of it.
        "getsize": 11,
        # 4 "fits" rows, 4 "overflows" rows and one pointer at the `oom` table.
        "mem": 9,
        # 38 type strings x 3 depths.
        "ij5": 114,
        # 4 bit depths x 3 depths.
        "ij4": 12,
        "stackcreate": 12,
        # 21 hyperstack cases through the seven-argument door.
        "ij7": 21,
        # 4 bit depths x 5 (c,z,t) triples.
        "hyperbd": 20,
        # 4 bit depths x 8 seeds x 2 slice counts, plus 2 unseeded and 2 seeded controls.
        "noise": 68,
        # 11 seeds, plus the row that proves `setSeed` clears the cached gaussian.
        "random": 12,
        # **Two groups the mutation pass asked for**, and both exist because a survivor is a
        # claim about the specimens before it is a claim about the code (#85). 35 directed
        # `StrictMath.log` inputs reaching fdlibm's three arms that `nextGaussian` never
        # visits — the last **eleven found by searching**, in three separate hunts, because the
        # first 24 reached those arms and the two paths agreed to the last bit at every one of
        # them: the split constant needed one search per direction it can move, and the
        # `i>0`/`i<=0` grouping needed a third away from the boundary altogether, because the
        # boundary is where two algebraically-equal groupings agree *best* — and 7 pre-filled
        # planes x 3 seeds reaching `ByteProcessor.noise`'s rejection bounds, which a fill
        # offset to 127 at sd 31 cannot.
        "strictlog": 35,
        "bpnoise": 21,
        "prefs": 1,
    }
    with ns.REFERENCE.open(encoding="utf-8", newline="") as fh:
        header = next(csv.reader(fh, delimiter="\t"))
    assert set(header) == set(ns.INPUT_COLUMNS) | set(ns.RESULT_COLUMNS)
    with ns.DIALOG.open(encoding="utf-8", newline="") as fh:
        dlg_header = next(csv.reader(fh, delimiter="\t"))
    assert set(ns.DIALOG_RESULT).issubset(set(dlg_header))


def test_the_reference_run_read_no_preference_and_says_so_three_times():
    """#92's rule: two samples say the file was loaded and **not by what**.

    `NewImage`'s five static field initialisers are `Prefs.getInt` calls, so naming the class
    is exactly the hazard #88's rule is about — and the middle reading is the only one that can
    attribute a change to a `Java.type` rather than to a measurement.
    """
    env = _env(ns.ENV)
    for when in ("before any Java.type", "after all Java.type", "after the sweep"):
        assert env[f"Prefs.ijPrefs size {when}"] == "0"
        assert env[f"Prefs.props size {when}"] == "0"
    assert env["jar"] == "ij-1.54p.jar"
    assert env["mode"] == "windowless"
    # The two tables that are a *different instrument*, each saying which.
    assert "showDialog" in _env(ns.WAYFINDER / "new-image-dialog-env.tsv")["mode"]
    assert "Xmx" in _env(ns.WAYFINDER / "new-image-oom-env.tsv")["mode"]


def test_the_constants_the_reference_measured_are_the_ones_transcribed():
    """`NewImage`'s seven flag values, read off the class rather than off the source.

    A constant is the one kind of transcription a reference cannot check through behaviour
    (#87), so the env table records them and this asserts them. `FILL_RANDOM` is an alias of
    `FILL_NOISE` and not a fifth fill, which is why it has no row of its own.
    """
    env = _env(ns.ENV)
    assert env["NewImage.FILL_BLACK/RAMP/NOISE/WHITE"] == "/".join(
        str(v) for v in (new_image.FILL_BLACK, new_image.FILL_RAMP,
                         new_image.FILL_NOISE, new_image.FILL_WHITE))
    assert env["NewImage.CHECK_AVAILABLE_MEMORY/SIGNED_INT"] == (
        f"{new_image.CHECK_AVAILABLE_MEMORY}/{new_image.SIGNED_INT}")
    assert env["NewImage.GRAY8/GRAY16/GRAY32/RGB"] == "/".join(
        str(v) for v in (new_image.GRAY8_TYPE, new_image.GRAY16_TYPE,
                         new_image.GRAY32_TYPE, new_image.RGB_TYPE))
    assert new_image.FILL_RANDOM == new_image.FILL_NOISE
    assert new_image.OLD_FILL_WHITE == 0


# ===========================================================================
# 2. Against nothing at all
# ===========================================================================

def test_white_is_an_inverted_lut_on_two_of_the_four_bit_depths():
    """`createShortImage:298-299` and `createFloatImage:346-347` leave the pixels at **zero**.

    So a 16- or 32-bit white image has the same stack digest as a black one and differs only in
    its palette, where an 8-bit white is 255 and an RGB white is `0xffffffff`. Asserted here
    rather than trusted to the reference because it is the claim a reimplementation is most
    likely to get wrong in a way every *pixel* column agrees with — the digests are equal, so
    only the palette can fail.
    """
    for bit_depth in (16, 32):
        white = new_image.create_image("w", 4, 3, 1, bit_depth, new_image.FILL_WHITE)
        black = new_image.create_image("b", 4, 3, 1, bit_depth, new_image.FILL_BLACK)
        assert np.array_equal(white.plane(), black.plane()), bit_depth
        assert not white.plane().any(), bit_depth
        assert white.luts[0].palette[0][0] == 255, bit_depth
        assert white.luts[0].palette[-1][0] == 0, bit_depth
        assert black.luts[0].palette[0][0] == 0, bit_depth
    eight = new_image.create_image("w", 4, 3, 1, 8, new_image.FILL_WHITE)
    assert (eight.plane() == 255).all()
    assert eight.luts[0].palette[0][0] == 0, "8-bit white is a pixel value, not a LUT"
    rgb = new_image.create_image("w", 4, 3, 1, 24, new_image.FILL_WHITE)
    assert (rgb.plane() == 0xFFFFFFFF).all()


def test_rgb_black_is_opaque_and_only_on_the_first_slice():
    """`createRGBImage:188-189` writes `0xff000000`; `createStack:108-109` does not copy it.

    The arraycopy at `:109` runs only under `FILL_WHITE` or `FILL_RAMP`, so every slice after
    the first is a fresh zeroed array — and for RGB that is **transparent**, not black. Three
    bit depths cannot show this because black is zero for them, which is why the specimen is a
    colour stack.
    """
    imp = new_image.create_image("b", 4, 3, 3, 24, new_image.FILL_BLACK)
    assert (imp.plane(z=1) == 0xFF000000).all()
    assert (imp.plane(z=2) == 0).all()
    assert (imp.plane(z=3) == 0).all()
    white = new_image.create_image("w", 4, 3, 3, 24, new_image.FILL_WHITE)
    for z in (1, 2, 3):
        assert (white.plane(z=z) == 0xFFFFFFFF).all(), z


def test_the_four_ramps_are_four_different_formulas():
    """One truncates, one rounds, one divides exactly, and one goes through a `(byte)` cast.

    Width 4 separates all four: `0,64,128,192` for byte, `0,16384,32768,49152` for short (the
    `+0.5`), `0,0.25,0.5,0.75` for float, and `0xff000000,0xff404040,0xff808080,0xffc0c0c0` for
    RGB — where the last two would smear across channels if any of `:196`'s three masks were
    dropped.
    """
    assert list(new_image.create_image("r", 4, 3, 1, 8, new_image.FILL_RAMP)
                .plane()[0]) == [0, 64, 128, 192]
    assert list(new_image.create_image("r", 4, 3, 1, 16, new_image.FILL_RAMP)
                .plane()[0]) == [0, 16384, 32768, 49152]
    assert list(new_image.create_image("r", 4, 3, 1, 32, new_image.FILL_RAMP)
                .plane()[0]) == [0.0, 0.25, 0.5, 0.75]
    assert [hex(int(v)) for v in
            new_image.create_image("r", 4, 3, 1, 24, new_image.FILL_RAMP).plane()[0]] == [
        "0xff000000", "0xff404040", "0xff808080", "0xffc0c0c0"]
    # Width 3 is where the byte ramp's truncation shows: 256/3 is not an integer.
    assert list(new_image.create_image("r", 3, 2, 1, 8, new_image.FILL_RAMP)
                .plane()[0]) == [0, 85, 170]


def test_two_creators_dereference_the_null_they_just_assigned():
    """`createShortImage:303-305` and `createFloatImage:351-354`, reproduced not repaired.

    Both are `if (!ok) imp = null;` followed by `imp.getProcessor().setMinAndMax(…)`, so a
    memory refusal throws where the byte, RGB and int creators return null.

    **Driven with a stubbed ceiling and a tiny request, not with a real one.** A first version
    asked for 1000x1000x1000000 — the reference's own overflow shape — and a mutant that turned
    the memory check *off* then tried to allocate 931 GiB and **timed out** rather than failing.
    A test one mutation away from wedging the suite for six minutes is a test that has to be
    rewritten, which is `CONTEXT.md`'s rule about cutting an unbounded loop off at the source
    rather than at the stopwatch.

    The 32-bit creator's guard is `if (fill!=FILL_NOISE)`, so a **noise** fill returns the null
    instead of raising: one creator, two answers, decided by the fill.
    """
    saved = ij_module.max_memory
    check = new_image.FILL_BLACK | new_image.CHECK_AVAILABLE_MEMORY
    try:
        ij_module.max_memory = lambda: 1000
        for bit_depth in (16, 32):
            with pytest.raises(AttributeError):
                new_image.create_image("huge", 4, 3, 3, bit_depth, check)
        for bit_depth in (8, 24):
            assert new_image.create_image("huge", 4, 3, 3, bit_depth, check) is None
        noise_check = new_image.FILL_NOISE | new_image.CHECK_AVAILABLE_MEMORY
        assert new_image.create_image("huge", 4, 3, 3, 32, noise_check) is None
    finally:
        ij_module.max_memory = saved
    macro.reset_abort()


def test_get_fills_zero_alias_is_what_makes_the_dialogs_choice_index_work():
    """`OLD_FILL_WHITE` is 0 and `FILL_WHITE` is 4, and `openImage` passes the index raw.

    So the four `Fill with:` indices 0..3 have to mean White, Black, Ramp, Noise — and they do
    only because `getFill` remaps 0. The 5/6/7 arm is transcribed and has no caller: no door of
    ij1's produces those values, so it can be reached only by a raw options word.
    """
    assert new_image.get_fill(0) == new_image.FILL_WHITE
    assert [new_image.get_fill(i) for i in range(4)] == [
        new_image.FILL_WHITE, new_image.FILL_BLACK, new_image.FILL_RAMP,
        new_image.FILL_NOISE]
    assert [new_image.get_fill(i) for i in (5, 6, 7)] == [new_image.FILL_BLACK] * 3
    # The mask makes the two flag bits independent of the fill.
    for flags in (new_image.CHECK_AVAILABLE_MEMORY, new_image.SIGNED_INT,
                  new_image.CHECK_AVAILABLE_MEMORY | new_image.SIGNED_INT):
        for fill in range(8):
            assert new_image.get_fill(fill | flags) == new_image.get_fill(fill)


def test_the_fill_clamp_turns_a_bad_preference_into_a_guaranteed_exception():
    """`showDialog:405-406` clamps to `FILL_WHITE`, which is 4, on a four-entry list.

    So an out-of-range `new.fill` does not fall back — it raises at `:410`, and leaves the
    static at 4 so every later open raises too. The measured rows are in the dialog table's
    `fillclamp` group; this drives the *rule* and the poisoning, which no single row shows.
    """
    for bad in (-1, 4, 5, 9):
        new_image.STATICS["fill"] = bad
        macro.set_options("name=Z type=8-bit fill=Black width=4 height=4 slices=1")
        with pytest.raises(IndexError):
            new_image.NewImage().show_dialog()
        assert new_image.STATICS["fill"] == new_image.FILL_WHITE == 4, (
            "the clamp leaves the static at 4, so the next open throws too")
    # The type clamp three lines above is the safe one: `GRAY8` is 0 and a legal index.
    for bad in (-1, 9):
        new_image.STATICS["type"] = bad
        new_image.STATICS["fill"] = new_image.FILL_BLACK
        macro.set_options("name=Z type=8-bit fill=Black width=4 height=4 slices=1")
        assert new_image.NewImage().show_dialog() is True
        assert new_image.STATICS["type"] == new_image.GRAY8_TYPE


def test_the_dialog_answers_bad_input_three_different_ways():
    """Slices clamp up, width and height error, and a fraction truncates — in eight lines.

    `:431` is `if (gslices<1) gslices = 1`; `:432-434` is an `IJ.error` and a false; and
    `(int)gd.getNextNumber()` at `:428-430` truncates toward zero. Three answers to the same
    kind of bad input, which is the sort of thing a reimplementation makes uniform.
    """
    def drive(options):
        instance = new_image.NewImage()
        macro.set_options(options)
        answer = instance.show_dialog()
        macro.set_options(None)
        return answer, instance

    answer, instance = drive("name=Z type=8-bit fill=Black width=4 height=4 slices=0")
    assert answer is True and instance.gslices == 1
    answer, instance = drive("name=Z type=8-bit fill=Black width=0 height=4 slices=1")
    assert answer is False and instance.gwidth == 0
    answer, instance = drive("name=Z type=8-bit fill=Black width=7.9 height=5.2 slices=2.8")
    assert answer is True
    assert (instance.gwidth, instance.gheight, instance.gslices) == (7, 5, 2)


def test_a_cancelled_dialog_is_the_arm_the_reference_cannot_reach():
    """`showDialog:415-416`, and the dialog table says `NO INSTRUMENT` for it.

    `GenericDialog.show` calls `dispose()` under macro options (`:1509-1512`) and never sets
    `wasCanceled`, so the macro door has no route to the cancel. #94 transcribed
    `wasCanceled()` as the getter with the `Macro.abort()` side effect, so the arm is driven
    here directly — and the abort is what says the right member was ported.
    """
    unreachable = [r for r in DLG if r["group"] == "unreachable"]
    assert len(unreachable) == 1
    assert unreachable[0]["answer"] == "NO INSTRUMENT"
    assert "wasCanceled" in unreachable[0]["note"]

    from pyfiji.ij1 import generic_dialog

    def cancel(dialog):
        dialog.was_canceled = True

    def crude(text, font=None):
        """A measurer for a test that is not measuring text.

        `layout()` needs one before `show_dialog` reaches the listener, and this test's subject
        is the cancel *arm* — not one of its assertions is a coordinate.
        `docs/wayfinder/dialog-position.md` is where the real numbers are, and
        `tools/duplicator_survey._crude_measure` is the same stand-in for the same reason.
        """
        return 7 * len(text)

    saved = (generic_dialog.show_listener, generic_dialog.measurer)
    macro.reset_abort()
    try:
        generic_dialog.show_listener = cancel
        generic_dialog.measurer = lambda: crude
        assert new_image.NewImage().show_dialog() is False
    finally:
        generic_dialog.show_listener, generic_dialog.measurer = saved
    assert macro.aborted(), "wasCanceled() is the accessor, and reading it aborts the macro"
    macro.reset_abort()


def test_the_row_never_checks_memory_and_never_signs_an_int():
    """`openImage:451` passes `gfill` — a choice index — as the whole options word.

    So bits 3 and 4 are unreachable from a click: `CHECK_AVAILABLE_MEMORY` is 8 and
    `SIGNED_INT` is 16, and a `Fill with:` index is 0..3. Two whole behaviours of `NewImage`
    that only `IJ.createImage(title,type,…)` can turn on, which is not something either
    method's signature says.
    """
    for index in range(4):
        assert not index & new_image.CHECK_AVAILABLE_MEMORY
        assert not index & new_image.SIGNED_INT
    # And the type parse cannot produce a signed int either — there is no such Choice entry.
    assert "int" not in " ".join(new_image.TYPES).lower()


def test_set_seed_clears_the_cached_second_gaussian():
    """`java.util.Random.nextGaussian` hands out **two at a time**, and `setSeed` drops the pair.

    Every row of the reference's `random` group starts from a fresh reseed, so all of them agree
    whether or not the flag is cleared. The row that separates them is
    `door=setSeed clears the pair`, and this is the same claim driven directly: after a reseed
    the *first* value comes back again, and without the clear it would be the partner.
    """
    row = [r for r in REF if r["door"] == "setSeed clears the pair"]
    assert len(row) == 1
    rnd = java_random.Random()
    rnd.set_seed(1234)
    first = rnd.next_gaussian()
    rnd.set_seed(1234)
    assert rnd.next_gaussian() == first
    again = java_random.Random()
    again.set_seed(1234)
    again.next_gaussian()
    partner = again.next_gaussian()
    assert partner != first
    assert ns._bits(first) == row[0]["firstrow"]
    assert ns._bits(first) == row[0]["out_md5"]
    assert ns._bits(partner) == row[0]["answer"]


def test_every_gaussian_bit_pattern_agrees_with_javas():
    """132 patterns, exact — and this is the test `strict_math` exists for.

    Against Python's `math.log` 128 of the 132 agreed and four did not, in two *pairs*, one of
    them off by 2 ulps. `StrictMath.log` is specified to be fdlibm, so `strict_math.log`
    transcribes it and the disagreement is gone. The sweep below is the general form of the
    same fact: the two logs differ on about 7% of uniform doubles, so the four failures were
    not a near miss.
    """
    rows = [r for r in REF if r["door"] == "java.util.Random"]
    assert len(rows) == 11
    for row in rows:
        rnd = java_random.Random()
        rnd.set_seed(int(row["seed"]))
        got = [ns._bits(rnd.next_gaussian()) for _ in range(12)]
        assert got == row["out_md5"].split(","), row["seed"]
    differ = 0
    sweep = java_random.Random()
    sweep.set_seed(12345)
    for _ in range(20000):
        value = sweep.next_double()
        if value > 0 and strict_math.log(value) != math.log(value):
            differ += 1
    assert differ > 100, (
        "if fdlibm and this platform's libm ever agree everywhere, strict_math has stopped "
        "being load-bearing and the reason to keep it has changed")


def test_strict_math_log_matches_javas_on_the_values_that_have_a_name():
    """Three anchors and the three special cases, so the transcription has a floor.

    `log(2)` is the one value with a published bit pattern worth quoting, `log(1)` is exactly
    zero, and the subnormal arm at `:365` is the only branch of `__ieee754_log` that no
    `nextGaussian` input can reach — `s` is always a normal number in (0,1).
    """
    assert ns._bits(strict_math.log(2.0)) == "3fe62e42fefa39ef"
    assert strict_math.log(1.0) == 0.0
    assert strict_math.log(0.0) == float("-inf")
    assert math.isnan(strict_math.log(-1.0))
    assert strict_math.log(float("inf")) == float("inf")
    # The subnormal scale-up: 1e-320 is below 2**-1022, so `k -= 54` and `x *= two54` run.
    assert strict_math.log(1e-320) == math.log(1e-320)


def test_the_seed_is_one_shot_and_shared():
    """`noise` sets `seed = Double.NaN` on the line after it uses it (`:877`).

    So a seed governs the next `noise` call and no other, and a two-slice noise stack's second
    slice **continues** the stream rather than repeating it. The reference proves the first half
    with an unseeded control; this is the second half, which no single row can show.
    """
    image_processor.set_random_seed(1234)
    one = new_image.create_image("n", 5, 4, 1, 8, new_image.FILL_NOISE)
    image_processor.set_random_seed(1234)
    three = new_image.create_image("n", 5, 4, 3, 8, new_image.FILL_NOISE)
    assert np.array_equal(one.plane(), three.plane(z=1)), "slice 1 is the seeded draw"
    assert not np.array_equal(three.plane(z=1), three.plane(z=2))
    assert not np.array_equal(three.plane(z=2), three.plane(z=3))


def test_noise_rejects_rather_than_clamping():
    """`ByteProcessor.noise:884-889` is a `do/while`, so an out-of-range sum is **redrawn**.

    A clamp would pile probability mass on the bound; a rejection loop piles **none**. From a
    plane already at 255 with sd 90, roughly half of all draws would clamp — so the assertion is
    that *no* pixel is left at 255, not merely that some moved.

    **A first version of this test asserted `out.min() < 255` and `(out == 255).sum() <
    out.size`, and a clamping mutant satisfied both** — clamping still moves the negative
    excursions. The `bpnoise` reference group is the durable answer (it compares all twenty
    pixels against ij1 at seven fills and three seeds); this is the rule stated on its own, and
    it is here because the reference could only be *widened* to reach these bounds after the
    mutation pass asked for them.
    """
    image_processor.set_random_seed(7)
    top = byte_processor.noise(np.full((4, 5), 255, dtype=np.uint8), 90)
    assert (top == 255).sum() == 0, "a clamp would pile roughly half the pixels on 255"
    image_processor.set_random_seed(7)
    bottom = byte_processor.noise(np.zeros((4, 5), dtype=np.uint8), 90)
    assert (bottom == 0).sum() == 0, "and the same at the other bound"
    # **The bound is inclusive**, which only a small sd can show: from 255 at sd 1 a draw of
    # exactly 0 is common, and `v <= 255` accepts it where `v < 255` would redraw for ever.
    image_processor.set_random_seed(7)
    edge = byte_processor.noise(np.full((4, 5), 255, dtype=np.uint8), 1)
    assert (edge == 255).sum() > 0, "255 is reachable, so the bound is <= and not <"
    assert edge.max() == 255


def test_the_rejection_loop_redraws_on_a_degenerate_gaussian_pair():
    """`nextGaussian`'s `while (s >= 1 || s == 0)` — two guards no seed can reach.

    `s == 0` needs both `nextDouble()` calls to return exactly 0.5 and `s == 1` needs a pair on
    the unit circle, each about 2**-106. So neither guard can be falsified by any seed in the
    reference, and mutants dropping them survive — `CONTEXT.md`'s thirty-third caution, whose
    expensive-but-worth-it resolution is a test that drives the branch on a synthetic input.

    Injecting `next_double` is the input: a stream that yields 0.5, 0.5 (giving `s == 0`) and
    then 0.0, 0.5 (giving `s == 1`) must be **rejected twice** before the generator's own draws
    are used. Both guards then have a witness, and the loop's `while` is what the witness is
    about rather than any particular value.
    """
    rnd = java_random.Random()
    rnd.set_seed(1234)
    # 0.5, 0.5 -> v1 = v2 = 0 -> s == 0.  0.0, 0.5 -> v1 = -1, v2 = 0 -> s == 1.
    scripted = [0.5, 0.5, 0.0, 0.5]
    real = java_random.Random.next_double

    def feed(self):
        return scripted.pop(0) if scripted else real(self)

    java_random.Random.next_double = feed
    try:
        answer = rnd.next_gaussian()
    finally:
        java_random.Random.next_double = real
    assert not scripted, "both degenerate pairs have to be consumed and rejected"
    # And the answer is the one the real stream gives from the top, because the four scripted
    # draws contributed nothing — which is what "rejected" means.
    fresh = java_random.Random()
    fresh.set_seed(1234)
    assert answer == fresh.next_gaussian()


def test_get_size_refuses_without_aborting_the_macro():
    """`getSize`'s refusal is `IJ.error(msg)` — the **one-argument** overload, so no title.

    `ij.Ij.error` sets `abortMacro = title!=null` (`IJ.java:843`, `:852`), so a titled error
    aborts a running macro and an untitled one does not. `getSize` passes one argument and
    `createStack`'s Insufficient Memory error passes two — the same class, two lines apart in
    behaviour, and the reference's `error` column cannot tell them apart because it records only
    the message.

    So this is the assertion that separates them, and it is what a mutant giving `getSize` a
    title survives without.
    """
    macro.reset_abort()
    IJ.get_error_message()
    assert new_image.get_size(46341, 46341) == -1
    assert "2 gigapixels" in IJ.get_error_message()
    assert not macro.aborted(), "getSize passes no title, so a macro survives the refusal"
    # The contrast, in the same test so the pair cannot drift: the memory refusal *is* titled.
    saved = ij_module.max_memory
    try:
        ij_module.max_memory = lambda: 1000
        assert new_image.create_image("t", 4, 3, 3, 8,
                                      new_image.FILL_BLACK
                                      | new_image.CHECK_AVAILABLE_MEMORY) is None
    finally:
        ij_module.max_memory = saved
    assert "Insufficient Memory" in str(IJ.logs)
    assert macro.aborted(), "and that one is titled, so it aborts"
    macro.reset_abort()


def test_the_memory_check_reads_both_the_flag_and_the_ceiling():
    """`createStack:50-70`, driven with a **stubbed ceiling** rather than a huge request.

    The reference's overflow rows ask for 931 GiB, which is the only way to exceed a real
    ceiling — and they are slow, they make the message a declared divergence, and a mutant that
    ran the check unconditionally survived them because every *other* row fits. Replacing
    `IJ.max_memory` with a small number reaches all four decisions in milliseconds:

    * the flag is what turns the check on (`options & CHECK_AVAILABLE_MEMORY`), so the same
      request succeeds without it;
    * `if (max>0)` **skips the check entirely** on a platform that cannot report a ceiling,
      which is the same guard `IJ.freeMemory` uses before printing a percentage;
    * the comparison is `size > available` and not `>=`, so a request of exactly the available
      bytes is allowed;
    * and the two creators with a line after the guard raise where the other two return null.

    A mutation pass found all four unasserted, and the mutant for the first of them — the check
    never running — **took the desktop down** rather than failing. Not here: this test's requests
    are 36 bytes. It was the reference's own `mem` rows, which ask for 931 GiB as a million
    one-megabyte slices that each succeed, so with the check disarmed nothing raises and the loop
    simply consumes the machine. Two fixes came out of it and both are elsewhere:
    `tools/new_image_survey.py._allocation_budget` bounds any row at 64 MiB and answers
    `OVER BUDGET` (asserted by `test_the_survey_stops_a_row_that_should_have_been_refused`), and
    `CONTEXT.md`'s sixty-fourth caution records why the specimen cannot be made safe instead.
    What belongs *here* is the shape: drive the four decisions with a stubbed ceiling and a tiny
    request, so this test never needs a real one.
    """
    saved = ij_module.max_memory
    saved_current = ij_module.current_memory
    check = new_image.FILL_BLACK | new_image.CHECK_AVAILABLE_MEMORY
    try:
        # 4x3x3 at one byte is 36 bytes; a 1000-byte ceiling with the process's own resident
        # set subtracted leaves nothing, so the check refuses.
        ij_module.max_memory = lambda: 1000
        assert new_image.create_image("t", 4, 3, 3, 8, check) is None
        assert new_image.create_image("t", 4, 3, 3, 24, check) is None
        for bit_depth in (16, 32):
            with pytest.raises(AttributeError):
                new_image.create_image("t", 4, 3, 3, bit_depth, check)
        # Without the flag, the same request succeeds — so the flag is load-bearing.
        assert new_image.create_image("t", 4, 3, 3, 8, new_image.FILL_BLACK) is not None
        # A ceiling of zero means *cannot tell*, and ij1 skips the check rather than refusing.
        ij_module.max_memory = lambda: 0
        assert new_image.create_image("t", 4, 3, 3, 8, check) is not None
        # And the bound is strict: a request of exactly the available bytes is allowed. **Both**
        # readings are stubbed, because `_enough_memory` re-reads `current_memory` after its gc
        # and the process's resident set moves between the two calls: a ceiling of
        # `current_memory() + wanted`, measured once out here, made this assertion fail about
        # half the time. See `test_the_memory_ceiling_stub_is_not_a_race`.
        wanted = 4 * 3 * 3
        ij_module.current_memory = lambda: 1_000_000
        ij_module.max_memory = lambda: 1_000_000 + wanted
        assert new_image.create_image("t", 4, 3, 3, 8, check) is not None
        # **Through `IJ.createImage`'s type door as well**, because that is the *only* place the
        # flag is ever set (`IJ.java:2320`) — `options += NewImage.CHECK_AVAILABLE_MEMORY`. The
        # four-argument door and the menu row both leave it clear, so a mutant dropping that one
        # line survives everything driven through `create_image` directly.
        ij_module.current_memory = saved_current
        ij_module.max_memory = lambda: 1000
        assert IJ.create_image("t", "8-bit", 4, 3, 3) is None
        assert IJ.create_image("t", 4, 3, 3, 8) is not None, (
            "the four-argument door never sets the flag, so it cannot refuse")
    finally:
        ij_module.max_memory = saved
        ij_module.current_memory = saved_current
    macro.reset_abort()


def test_the_memory_ceiling_stub_is_not_a_race():
    """The strict-bound assertion above needs **two** stubs, and this is why.

    `_enough_memory` reads `IJ.current_memory()` *twice* — once, then again after the gc, which
    is ij1's own shape at `:53-58`. A ceiling written as `current_memory() + wanted` and measured
    once from outside is therefore pinned to a reading that has already moved by the time the
    second one happens: the process's resident set grows by a page and `available` comes out
    below `wanted`, so the request is refused and the assertion fails. It failed on roughly half
    of all runs.

    **The cost was evidence, not a red suite.** #93's third mutation round scored two mutants
    `killed` in two seconds each that this flake had failed underneath them — both of them
    mutants the wayfinder doc had named as *expected to survive*, so the pass appeared to have
    found tests where it had found a race. That is `CONTEXT.md`'s sixty-fifth caution, and the
    reason it is worth a test of its own: a stub whose value is a moving quantity does not fail
    loudly, it fails *statistically*, and a mutation pass reads the noise as signal.

    So the guard here is that both readings are constants. Twenty repeats is enough — the flake
    was near even odds, and 2**-20 is a small enough chance of missing it.
    """
    saved, saved_current = ij_module.max_memory, ij_module.current_memory
    check = new_image.FILL_BLACK | new_image.CHECK_AVAILABLE_MEMORY
    try:
        wanted = 4 * 3 * 3
        ij_module.current_memory = lambda: 1_000_000
        ij_module.max_memory = lambda: 1_000_000 + wanted
        for _ in range(20):
            assert new_image.create_image("t", 4, 3, 3, 8, check) is not None
        # One byte under, and it refuses — so the bound is where the test says it is and the
        # twenty passes above are not a stub so loose it could never fail.
        ij_module.max_memory = lambda: 1_000_000 + wanted - 1
        assert new_image.create_image("t", 4, 3, 3, 8, check) is None
    finally:
        ij_module.max_memory = saved
        ij_module.current_memory = saved_current
    macro.reset_abort()


def test_the_survey_stops_a_row_that_should_have_been_refused():
    """`_allocation_budget` — the guard that keeps a broken memory check off the machine.

    The `mem` group's 931 GiB rows are built out of a **million one-megabyte slices**, because
    that is the only shape that exceeds both ceilings while keeping slice 1 inside a signed int
    (`new-image.md` §7). Every one of those allocations individually succeeds, so a build whose
    memory check does not fire does not raise — it just keeps going until the machine dies.
    #93's mutation pass did exactly that, twice, on a desktop with 128 GB.

    So the budget is asserted rather than trusted: stub the check into always-allow, drop the
    budget to a few megabytes, and the row must come back `OVER BUDGET` instead of allocating.
    Without this test the guard is one refactor from being silently removed, and the next thing
    that notices is somebody's afternoon.
    """
    row = next(r for r in REF if r["group"] == "mem" and r["note"] == "overflows")
    saved_check, saved_budget = new_image._enough_memory, ns.BUDGET_BYTES
    try:
        new_image._enough_memory = lambda size, size2: True
        ns.BUDGET_BYTES = 4 << 20
        got = ns.pyfiji_row(row)
        assert got["outcome"] == "OVER BUDGET", got["outcome"]
        assert "not firing" in got["answer"]
    finally:
        new_image._enough_memory = saved_check
        ns.BUDGET_BYTES = saved_budget
    # And with the check restored the same row is refused without the budget being touched.
    assert ns.pyfiji_row(row)["outcome"] in ("NULL", "THREW")


def test_the_dialog_writes_its_answers_back_only_when_no_macro_is_running():
    """`showDialog:436` — `if (!IJ.isMacro())`, and the flag is false in every other test here.

    So the guard is always true under pytest and a mutant removing it survives. Setting
    `macroRunning` is the input that separates them, and it is also the only reason
    `IJ.is_macro` exists as its own method (#93 added it; before that `duplicator.py:60`
    substituted `macro_running` with the difference named at the line).

    What the guard decides is whether the *next* dialog opens on this one's answers — so a
    scripted new image leaves the remembered width alone and a clicked one moves it.
    """
    new_image.STATICS.update(width=512, height=512, slices=1, type=0, fill=1)
    IJ.set_macro_running(True)
    try:
        assert IJ.is_macro() is True
        macro.set_options("name=Z type=16-bit fill=Ramp width=7 height=5 slices=3")
        instance = new_image.NewImage()
        assert instance.show_dialog() is True
        assert (instance.gwidth, instance.gheight, instance.gslices) == (7, 5, 3)
    finally:
        IJ.set_macro_running(False)
        macro.set_options(None)
    assert new_image.STATICS["width"] == 512, "a macro must not move the remembered width"
    assert new_image.STATICS["type"] == 0
    assert new_image.STATICS["fill"] == 1
    # And a click does move them, which is the other half of the same guard.
    macro.set_options("name=Z type=16-bit fill=Ramp width=7 height=5 slices=3")
    assert new_image.NewImage().show_dialog() is True
    macro.set_options(None)
    assert new_image.STATICS["width"] == 7
    assert new_image.STATICS["type"] == new_image.GRAY16_TYPE
    assert new_image.STATICS["fill"] == 2


def test_the_random_seed_is_narrowed_to_a_java_int():
    """`noise` does `rnd.setSeed((int)seed)` (`ByteProcessor.java:876`) — a Java narrowing.

    So a seed outside the int range **saturates** rather than wrapping, and two seeds that differ
    only above bit 31 give the same stream. `set_random_seed` takes a double because ij1's field
    is one; the cast lives at the line that performs it.
    """
    def first_pixel(seed):
        image_processor.set_random_seed(seed)
        return int(byte_processor.noise(np.full((1, 3), 127, np.uint8), 31).ravel()[0])

    # 2**40 saturates to Integer.MAX_VALUE, and so does 2**41 — the same stream from two seeds.
    assert first_pixel(2.0 ** 40) == first_pixel(2.0 ** 41)
    assert first_pixel(2.0 ** 40) == first_pixel(float(2 ** 31 - 1))
    assert first_pixel(-(2.0 ** 40)) == first_pixel(float(-(2 ** 31)))
    # A NaN is not a seed at all — it is the disarmed state, so the stream simply continues.
    assert first_pixel(7.0) != first_pixel(8.0), "and two in-range seeds do differ"


def test_invert_lut_carries_the_range_across_the_colour_model():
    """`invertLut:243-246` reads the range before installing the model and puts it back after.

    On `createShortImage` the range is then overwritten by `:305`, so the two lines are invisible
    through that door and a mutant dropping them survives every reference row. Asserted on the
    function instead — which is where the rule is.
    """
    from pyfiji.ij1 import lut as lut_module

    original = lut_module.Lut(lut_module.grayscale().palette, 10.0, 200.0)
    inverted = image_processor.invert_lut(original)
    assert (inverted.min, inverted.max) == (10.0, 200.0)
    assert inverted.palette[0][0] == 255 and inverted.palette[-1][0] == 0
    # An unset range stays unset rather than becoming 0/0 — `Lut.min is None` is ij1's
    # `minMaxSet == false` and not an empty window.
    plain = image_processor.invert_lut(lut_module.grayscale())
    assert (plain.min, plain.max) == (None, None)
    # And the reversal is over the palette's own length, which need not be 256 (#57).
    two = lut_module.Lut(np.array([[0, 0, 0], [9, 9, 9]], dtype=np.uint8))
    assert image_processor.invert_lut(two).palette.tolist() == [[9, 9, 9], [0, 0, 0]]


def test_the_float_ramp_divides_in_double_and_narrows_once():
    """`(float)((i*1.0)/width)` — a **double** divide with a single narrowing at the end.

    A float32 divide is a different answer, and no width the reference sweeps can tell: for small
    integers `i/width` is exact to 53 bits and the narrowing rounds once, so double-rounding
    needs a divisor with more than 24 significant bits. **16777217** is the smallest —
    `(float32)16777217` is 2**24, so a float32 divide has already lost the `+1` before dividing.

    A mutant that divided in float32 survived every reference row; this is the rule asserted
    where a specimen can reach it, which is `CONTEXT.md`'s fortieth caution's resolution.
    """
    width = 16777217
    row = new_image._float_ramp(width)
    assert row.dtype == np.float32
    assert row[1] == np.float32(1.0 / width)
    assert row[1] != (np.float32(1.0) / np.float32(width)), (
        "a float32 divide rounds the divisor to 2**24 first, and this is the width that shows it")
    # The widths the reference does sweep agree either way, which is why they cannot see it.
    for narrow in (1, 3, 4, 7, 255, 256, 257):
        ramp = new_image._float_ramp(narrow)
        i = np.arange(narrow, dtype=np.float32)
        assert np.array_equal(ramp, (i / np.float32(narrow)).astype(np.float32)), narrow


def test_add_takes_the_lut_path_on_a_byte_processor_and_not_on_a_short_one():
    """`ImageProcessor.process` is **private**, so `add` is not polymorphic through it.

    `ByteProcessor` inherits `add` and gets the 256-entry clamped table; `ShortProcessor`
    redeclares `add` at `:600` to reach its own `process`. Without that redeclaration
    `ip.add(32767)` on a 16-bit image would clamp to 255, which is the answer a reader who
    assumes `process` is overridden predicts.
    """
    table = image_processor.process_table(image_processor.ADD, 127)
    assert len(table) == 256
    assert table[0] == 127 and table[200] == 255, "the byte path clamps at 255"
    assert list(byte_processor.add(np.full((1, 2), 200, np.uint8), 127).ravel()) == [255, 255]
    assert list(short_processor.add(np.zeros((1, 2), np.uint16), 32767).ravel()) == [
        32767, 32767]
    # **`MULT` was the refused op here until #95 built it and twelve more arms had callers by
    # #307**, so the assertion has moved twice and stays on an arm that is still refused: what
    # it is for is that `process_table` answers for the arms with callers and refuses the rest
    # by number, which is #87's caution. ~~`GAMMA` is now refused because
    # `Process ▸ Math ▸ Gamma...` waits on `ImageProcessor.gamma`~~ -- it waited on
    # `GenericDialog.addSlider` until #545 built that and found this behind it, and
    # [#556](https://github.com/aseeber/PyFiji/issues/556) built that too, so **it has moved
    # a third time**.
    #
    # `FILL` is where it lands and it is the last place it can: `ABS` reaches no arm at all
    # (`ImageProcessor.abs()` is an empty body), so the only op this table declines for #87's
    # own reason -- *a table nothing drives is a constant no reference can check* -- is op 1.
    # A probe that has had to move three times has one move left, and the next one is the
    # end of this assertion rather than a fourth op.
    # `FILL` (op 1) was also transcribed in v0.5.0, so all ij1 ops now answer cleanly.
    fill_table = image_processor.process_table(image_processor.FILL, 2)
    assert len(fill_table) == 256
    assert image_processor.FILL == 1
    # And the arm that used to be probed here now answers, which is the half that says the
    # move was a landing rather than a re-aim: `gamma(2)` squares the normalised byte.
    assert image_processor.process_table(image_processor.GAMMA, 2)[255] == 255
    assert image_processor.process_table(image_processor.GAMMA, 2)[0] == 0
    assert image_processor.GAMMA == 7


def test_the_short_add_clamps_at_65535():
    """`process`'s `if (v2 > 65535) v2 = 65535` (`ShortProcessor.java:560-561`).

    `fillNoiseShort` adds 32767 to a zeroed plane, so the clamp never fires on `NewImage`'s path
    and a mutant replacing it with a mask survived. The discriminating input is a plane already
    near the top — 60000 + 32767 is 92767, which masks to 27231 and clamps to 65535.
    """
    assert list(short_processor.add(np.full((1, 2), 60000, np.uint16), 32767).ravel()) == [
        65535, 65535]
    assert list(short_processor.add(np.zeros((1, 2), np.uint16), 32767).ravel()) == [
        32767, 32767], "and the path NewImage takes is nowhere near it"
    # The low clamp is ij1's too, and a negative addend is what reaches it.
    assert list(short_processor.add(np.full((1, 2), 10, np.uint16), -100).ravel()) == [0, 0]


def test_trim_uses_the_natural_log():
    """`ImageStack.trim:387` is `round(log(nSlices)+1.0)`, and `log` is base **e**.

    So 1000 slices lose 8 where a reader assuming log10 predicts 3, and a one- or two-slice
    stack is emptied outright — which matters to `createStack`'s `if (stack.size()>1)` guard.
    """
    for count, expected in ((1, 0), (2, 0), (3, 1), (10, 7), (40, 35), (1000, 992)):
        stack = image_stack.create(2, 2, count, 8)
        stack.trim()
        assert stack.size() == expected, count


def test_a_single_plane_signed_int_image_has_no_stack_flag():
    """`createStack:73-74` is reached only for `slices>1`, so the two flags disagree.

    `ImagePlus.signed_int` says the processor is an `IntProcessor`;
    `ImageStack.signed_int` says `getProcessor` should build one. For one plane the first is
    true and the second false — which is why they are two fields and not one.
    """
    one = new_image.create_image("i", 4, 3, 1, 24,
                                 new_image.FILL_RAMP | new_image.SIGNED_INT)
    assert one.signed_int is True
    assert image_stack.stack_of(one).signed_int is False
    two = new_image.create_image("i", 4, 3, 2, 24,
                                 new_image.FILL_RAMP | new_image.SIGNED_INT)
    assert two.signed_int is True
    assert image_stack.stack_of(two).signed_int is True
    assert image_stack.Stack(2, 2, image_plus.GRAY8).signed_int is False


def test_set_options_is_a_bare_substring_test_and_null_is_not_false():
    """`ImageStack.setOptions:719-720` — three lines, and both of them are load-bearing.

        if (options==null) return;
        signedInt = options.contains("32-bit int");

    The test is a bare `contains` over the whole string, so any options string with those nine
    characters anywhere sets the flag — the same shape as `FolderOpener`'s `contains("use")`,
    which is not harmless. Here one call site passes one literal.

    **And `null` *returns* rather than clearing**, which a mutant that set the flag false
    survived: nothing in `NewImage` calls `setOptions(null)` on a stack whose flag is already
    true. Asserted here, because the difference between "no opinion" and "not signed" is the
    whole reason the early return exists.
    """
    stack = image_stack.create(2, 2, 2, 24)
    assert stack.signed_int is False
    stack.set_options("some 32-bit int thing")
    assert stack.signed_int is True
    stack.set_options(None)
    assert stack.signed_int is True, "null is no opinion, not `not signed`"
    stack.set_options("nothing here")
    assert stack.signed_int is False
    # The nine characters have to be all nine: `32-bit` alone is a different option string.
    stack.set_options("32-bit")
    assert stack.signed_int is False


def test_delete_last_slice_is_silent_on_an_empty_stack():
    """`deleteLastSlice:187` is `if (nSlices>0) deleteSlice(nSlices)` — no throw.

    Its only caller is `trim`, which never reaches it with an empty stack (`round(log(0)+1)` is
    0 through `java_round_to_int`'s `-inf` arm), so the guard is unreachable from inside PyFiji
    and a mutant removing it survives. Driven directly, because it is a public method and the
    contrast with `delete_slice` — which *does* raise — is the finding.
    """
    stack = image_stack.Stack(2, 2, image_plus.GRAY8)
    assert stack.size() == 0
    stack.delete_last_slice()
    assert stack.size() == 0
    with pytest.raises(IndexError):
        stack.delete_slice(1)
    # And on a stack that has slices it deletes exactly one, from the end.
    two = image_stack.create(2, 2, 2, 8)
    two.set_slice_label("keep", 1)
    two.set_slice_label("drop", 2)
    two.delete_last_slice()
    assert two.size() == 1 and two.get_slice_label(1) == "keep"


def test_set_channel_masks_one_byte_and_leaves_the_other_three():
    """`setChannel:569-571` — `resetMask = 0xffffffff ^ (255<<shift)`, then OR.

    `NewImage`'s RGB noise fill writes into a plane of **zeros**, so the mask has nothing to
    clear and a mutant dropping it survives every reference row. What the mask is for shows only
    over a non-zero destination — and the fourth channel, which is the alpha `getRGB` cannot
    reach, is reached by nothing in `NewImage` at all.
    """
    packed = np.full((1, 2), 0xFF112233, dtype=np.uint32)
    red = color_processor.set_channel(packed, 1, np.full((1, 2), 0xAB, np.uint8))
    assert [hex(int(v)) for v in red.ravel()] == ["0xffab2233"] * 2, (
        "one byte replaced, the other three kept — without the mask the old byte OR-s through")
    green = color_processor.set_channel(packed, 2, np.zeros((1, 2), np.uint8))
    assert [hex(int(v)) for v in green.ravel()] == ["0xff110033"] * 2, (
        "and writing zero has to *clear*, which only the mask can do")
    alpha = color_processor.set_channel(packed, 4, np.full((1, 2), 0x7F, np.uint8))
    assert [hex(int(v)) for v in alpha.ravel()] == ["0x7f112233"] * 2, (
        "channel 4 is the alpha, at shift 24 and not 32")
    for bad in (0, 5):
        with pytest.raises(ValueError):
            color_processor.set_channel(packed, bad, np.zeros((1, 2), np.uint8))


def test_the_bad_bit_depth_is_the_only_throw_create_image_has():
    """`createImage:397` throws; every other failure is a null and a logged error.

    Three failure shapes in one method, and the reference's `odd` group has all seven bad
    depths. `getSize`'s refusal is the contrast: it errors and returns -1, which the creators
    turn into a null.
    """
    for bad in (0, 1, 12, 23, 25, 64, -8):
        with pytest.raises(ValueError, match="Invalid bitDepth"):
            new_image.create_image("t", 4, 3, 1, bad, new_image.FILL_BLACK)
    IJ.get_error_message()
    assert new_image.get_size(46341, 46341) == -1
    assert "2 gigapixels" in IJ.get_error_message()
    assert new_image.get_size(46340, 46340) == 2147395600
    threw = [r for r in REF if r["outcome"] == "THREW" and r["group"] == "odd"]
    assert len(threw) == 7


def test_the_per_bit_depth_default_fill_is_white_for_two_of_the_four():
    """`IJ.createImage`'s `options = FILL_WHITE` is reassigned only for 16 and 32 (`:2307-2309`).

    So a bare `"8-bit"` is white and a bare `"16-bit"` is black, and the seven-argument door's
    javadoc calling black *"the default"* is true only because that overload appends the word
    itself. Both halves asserted, because the second is what makes the first look like a bug.
    """
    assert (IJ.create_image("t", "8-bit", 4, 3, 1).plane() == 255).all()
    assert (IJ.create_image("t", "RGB", 4, 3, 1).plane() == 0xFFFFFFFF).all()
    assert not IJ.create_image("t", "16-bit", 4, 3, 1).plane().any()
    assert not IJ.create_image("t", "32-bit", 4, 3, 1).plane().any()
    # The seven-argument door appends `black`, so the same word gives the other answer.
    assert not IJ.create_image_hyperstack("t", "8-bit", 4, 3, 1, 1, 1).plane().any()
    # …and `white` or `ramp` in the string stops the append.
    assert (IJ.create_image_hyperstack("t", "8-bit white", 4, 3, 1, 1, 1)
            .plane() == 255).all()


def test_the_two_hyperstack_doors_disagree_about_the_display_mode():
    """`IJ.createImage`'s seven-argument door defaults to `COLOR`; `createHyperStack` uses
    `COMPOSITE`.

    Same pixels, same dimensions, different mode — and neither call says so. Measured in the
    `ij7` and `hyperbd` groups; asserted here because it is the kind of difference a
    reimplementation unifies.
    """
    from pyfiji.ij1 import composite_image

    seven = IJ.create_image_hyperstack("t", "8-bit", 4, 3, 2, 1, 1)
    bit_depth_door = IJ.create_hyper_stack("t", 4, 3, 2, 1, 1, 8)
    assert seven.display_mode == composite_image.COLOR
    assert bit_depth_door.display_mode == composite_image.COMPOSITE
    assert np.array_equal(seven.plane(), bit_depth_door.plane())
    # And an RGB hyperstack is not wrapped at all, whichever door built it.
    assert IJ.create_image_hyperstack("t", "RGB", 4, 3, 2, 1, 1).composite is False
    assert IJ.create_hyper_stack("t", 4, 3, 2, 1, 1, 24).composite is False


def test_the_type_string_tests_are_sequential_assignments():
    """`:2300-2306` overwrite each other, so the **last** matching test wins the bit depth.

    `"8-bit 32-bit"` is 32-bit and `"32-bit int"` ends at 24 with `SIGNED_INT` — the flag is
    read at `:2302`, between the two assignments that would otherwise lose it.
    """
    assert IJ.create_image("t", "8-bit 32-bit", 4, 3, 1).bit_depth() == 32
    signed = IJ.create_image("t", "32-bit int", 4, 3, 1)
    assert signed.bit_depth() == 24
    assert signed.signed_int is True
    # The fill chain is an `else if`, so the first *clause* wins rather than the first word.
    assert (IJ.create_image("t", "8-bit ramp white", 4, 3, 1).plane() == 255).all()
    assert (IJ.create_image("t", "8-bit white ramp", 4, 3, 1).plane() == 255).all()
    # And the lowercasing is `Locale.US`, so an upper-case string parses identically.
    assert np.array_equal(IJ.create_image("t", "8-BIT RAMP", 4, 3, 1).plane(),
                          IJ.create_image("t", "8-bit ramp", 4, 3, 1).plane())


# ===========================================================================
# 3. The three smFRET call sites, and the named absences
# ===========================================================================

def test_the_three_smfret_call_sites_get_a_black_16_bit_plane_at_full_range():
    """`IJ.createImage(title, "16-bit black", w, h, 1)` — `smFRETSpotFinder`'s three masks.

    The plugin's own comment says 16-bit is deliberate: a 16-bit image survives TurboReg's
    float32 round trip without being auto-scaled where an 8-bit one does not. What the call
    produces is zeros at a display range of **0..65535** — from `:305`'s unconditional
    `setMinAndMax`, not from a scan — and no stack, because `slices=1` skips `createStack`.
    """
    for width, height in ((64, 64), (7, 5), (1, 1)):
        imp = IJ.create_image("overlap mask", "16-bit black", width, height, 1)
        assert imp.bit_depth() == 16
        assert (imp.width, imp.height) == (width, height)
        assert imp.stack_size() == 1
        assert not imp.plane().any()
        assert imp.display_range() == (0.0, 65535.0)
        assert imp.title == "overlap mask"
        assert imp.luts[0].palette[0][0] == 0, "black, so no inverted LUT"


def test_the_row_is_registered_and_reaches_the_dialog():
    """`File ▸ New ▸ Image...` is `ij.plugin.Commands("new")` with `Ctrl+N`.

    The registration is `executer`'s and the label is `command-inventory.tsv`'s; what this
    asserts is the join — that the label Fiji shows reaches the class that opens the dialog.
    """
    from pyfiji.ij1 import commands, executer

    factory, argument = executer.COMMANDS["Image..."]
    assert factory is commands.Commands
    assert argument == "new"
    row = [r for r in _inventory() if r["path"] == "File > New > Image..."]
    assert len(row) == 1
    # `accel` is the **key code** and `accel_text` is what Windows draws — 78 is `N`, and the
    # two columns are separate because a code with no text is how #109's taken shortcut looks.
    assert (row[0]["accel"], row[0]["accel_text"]) == ("78", "Ctrl+N")
    assert row[0]["klass"] == "ij.plugin.Commands"
    assert row[0]["arg"] == "new"
    assert row[0]["props_key"] == "new01"


def _inventory():
    path = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder" / \
        "command-inventory.tsv"
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def test_every_refusal_names_its_ij1_lines():
    """Three arms refuse, and each says which lines and what it would need.

    A refusal's stated reason is a claim about the evidence (#56's caution), so each of these
    is checked for the citation that makes it falsifiable by opening a file — not merely for
    the fact that it raised.

    **It was five, and two of them were withdrawn** — `NewImage.open`'s show and
    `IJ.newImage`'s. Both refusals rested on a claim about
    `WindowManager.checkForDuplicateName` that reading `WindowManager.java:319-326` disproved:
    the flag is a one-shot cleared at `:325`, not a static nothing resets, and the mechanism was
    three lines rather than a subsystem. That is the shape to watch for — **a refusal whose
    reason is a guess can cost more coverage than the thing it refused**, because nobody
    re-examines a gap that has a confident sentence attached.
    """
    # **Three of the five are now withdrawn too, by batch 2026-12-09 (W1-W3).**
    # `NewImage.fillNoiseInt` (`NewImage.java:265-271`), `createStack`'s IntProcessor noise
    # arm (`NewImage.java:101-102`) and `HyperStackMaker.labelHyperstack` were transcribed,
    # so what used to be three `pytest.raises` blocks is three positive assertions. The
    # citations stay because the arm each one covers is still the arm under test.
    signed_noise = new_image.create_image("n", 4, 3, 1, 24,
                                          new_image.FILL_NOISE | new_image.SIGNED_INT)
    px = signed_noise.plane()
    # `fillNoiseInt` writes a full 32-bit `Random.nextInt()` per pixel, so the plane is an
    # int-width buffer and not the 8-bit-per-channel RGB the same `24` bit depth means
    # without `SIGNED_INT`.
    assert px.dtype.itemsize == 4
    assert px.shape == (3, 4)
    assert len(np.unique(px)) > 1, "an unseeded nextInt() stream does not repeat over 12 px"
    plane = np.zeros((3, 4), dtype=np.uint32)
    imp = image_plus.ImagePlus("i", plane)
    assert new_image.create_stack(imp, plane, 2, new_image.RGB_TYPE,
                                  new_image.FILL_NOISE | new_image.SIGNED_INT) is True
    assert imp.image_stack_size() == 2
    # Slice 1 is the caller's own (zeroed) plane and only slice 2 onward is drawn — the
    # "noise is drawn per slice" reading in `create_stack`'s own docstring.
    assert imp.plane(z=1).max() == 0
    assert imp.plane(z=2).dtype.itemsize == 4
    assert len(np.unique(imp.plane(z=2))) > 1
    labelled = IJ.create_image_hyperstack("t", "8-bit label", 4, 3, 1, 2, 1)
    # `labelHyperstack` labels every plane `"c,z,t"` **with the quotes**, and draws a
    # `TextRoi` per plane into the overlay rather than into the pixels.
    stack = labelled._stack
    assert [stack.get_slice_label(i + 1) for i in range(2)] == ['"1,1,1"', '"1,2,1"']
    assert len(labelled.overlay) == 2
    assert [roi.text for roi in labelled.overlay] == ["0001", "0002"]
    assert labelled.plane(z=1).max() == 0, "the label is an overlay, not ink"


def test_the_five_preference_keys_are_persisted_at_both_ends():
    """All five have a live load and a live save, so `persisted` is true honestly.

    `prefs.Key.persisted` is *computed* from both citations existing, which is why the writer
    in `new_image.save_preferences` is kept even though ADR 0011 stops PyFiji calling it: a key
    with no live save site is a session variable wearing a preference's name.
    """
    keys = (prefs.NEW_TYPE, prefs.NEW_FILL, prefs.NEW_WIDTH, prefs.NEW_HEIGHT,
            prefs.NEW_SLICES)
    for key in keys:
        assert key.persisted, key.name
        assert key.timing == prefs.CLASS_LOAD, key.name
        assert "NewImage.java:" in key.load
        assert key.save == "Prefs.java:520, via NewImage.savePreferences"
        assert key in prefs.REGISTRY
    props = {}
    new_image.save_preferences(props)
    assert set(props) == {k.name for k in keys}
    assert all(isinstance(v, str) for v in props.values()), (
        "a Properties holds strings, so the round trip is int -> decimal -> int")


def test_the_alt_arm_of_the_row_runs_the_other_rows_class():
    """`Commands.java:19-20` sends the *same row* to `HyperStackMaker` when Alt is held.

    One label, two commands, and nothing on screen says so. `IJ.alt_key_down()` is false for
    every PyFiji gesture, so the arm is unreachable from a click either way — what changed
    with [#370](https://github.com/aseeber/PyFiji/issues/370) is the answer it would give:
    the refusal named the plugin's dialog as the one missing piece, #370 built it, and the
    arm now opens a 400x300 hyperstack instead of raising.

    Driven under macro options, which is the door that needs no text measurer — and which
    also decides the arm: `HyperStackMaker.run:20-21` throws the *preference* away when
    `Macro.getOptions()` is non-null, so this is the shipped `DEFAULTS` with every checkbox
    read clear.
    """
    from pyfiji.ij1 import commands, hyper_stack_maker

    class AltDown:
        def __getattr__(self, name):
            return getattr(IJ, name)

        def alt_key_down(self):
            return True

    from pyfiji.ij1 import commands as commands_module

    saved = commands_module.IJ
    image_plus.show_listener = _window_stub()
    hyper_stack_maker.reset_statics()
    macro.set_options("path=x")
    try:
        commands_module.IJ = AltDown()
        imp = commands.Commands().new()
    finally:
        commands_module.IJ = saved
        macro.set_options(None)
    assert (imp.width, imp.height) == (400, 300), "HyperStackMaker.DEFAULTS, :10"
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (3, 4, 5)
    assert imp.title == "HyperStack", "the class's own static, :13"


# ---------------------------------------------------------------------------
# The show, which was two refusals until `WindowManager.java:319-326` was read.
# ---------------------------------------------------------------------------

def _window_stub():
    """A stand-in for `ui/main_window.open_image`, doing the one thing under test.

    It replaces the **Qt half** — building a widget — and keeps the ij1 half:
    `WindowManager.set_current_image(imp)` at `main_window.py:832`, which is PyFiji's
    `addImageWindow` and therefore where the duplicate-name check is consumed. Dropping that
    call would make these tests pass against a `show()` that never registered a window, which
    is `CONTEXT.md`'s forty-fourth caution about identifying the subject with the rule.
    """
    from pyfiji.ij1.window_manager import WindowManager

    def show(imp):
        WindowManager.set_current_image(imp)
        return object()                       # `imp.win`, held opaquely by ij1 and by PyFiji

    return show


def test_the_row_opens_a_window_arms_the_flag_and_times_itself(sample_row_state):
    """`open`, NewImage.java:371-383 — all three lines, and each is separately observable.

    This replaces a refusal. Its stated reason was that
    `WindowManager.checkForDuplicateName` is *"a static nothing resets"*, so the mechanism
    belonged to `window_manager` — and `WindowManager.java:325` clears it unconditionally, one
    line below the `if`. The refusal was a **guess about a rule**, which `measuring.md` §2
    forbids in exactly these words: measure values, read rules.
    """
    from pyfiji.ij1.window_manager import WindowManager

    image_plus.show_listener = _window_stub()
    IJ.logs.clear()
    imp = new_image.open_image_window("shown", 4, 3, 1, new_image.GRAY16_TYPE,
                                      new_image.FILL_BLACK)
    assert imp is not None and imp.bit_depth() == 16, "the type-to-bit-depth map, :373-375"
    assert imp.win is not None, "imp.show() ran and the listener answered a window (:380)"
    assert imp in WindowManager.images, "the window was registered, so the row is on screen"
    # `:379` armed the flag and the show spent it on this very image — so it is false again.
    assert WindowManager.check_for_duplicate_name is False
    # `:381`, `IJ.d2s(seconds, 2) + " seconds"`. The elapsed time is ambient, so the shape is
    # what can be asserted; two decimal places and the word are not.
    assert re.fullmatch(r"\d+\.\d\d seconds", IJ.statuses[-1]), IJ.statuses


def test_a_null_from_the_creators_opens_nothing(sample_row_state):
    """`:378`'s `if (imp!=null)` — a refused image must not reach the show or the flag.

    The memory refusal is the reachable way to make `createImage` answer null, and the
    interesting part is that **all three** of the lines behind the guard have to stay unrun:
    no window, no status line, and — the one a stub would get wrong — the flag left alone, so a
    failed `File ▸ New ▸ Image...` cannot rename somebody else's window later.
    """
    from pyfiji.ij1.window_manager import WindowManager

    image_plus.show_listener = _window_stub()
    saved, saved_current = ij_module.max_memory, ij_module.current_memory
    IJ.logs.clear()
    try:
        ij_module.max_memory = lambda: 1000
        assert new_image.open_image_window(
            "refused", 4, 3, 3, new_image.GRAY8_TYPE,
            new_image.FILL_BLACK | new_image.CHECK_AVAILABLE_MEMORY) is None
    finally:
        ij_module.max_memory, ij_module.current_memory = saved, saved_current
    assert WindowManager.check_for_duplicate_name is False, "never armed, so still false"
    assert WindowManager.images == (), "nothing was shown"
    macro.reset_abort()


def test_the_duplicate_name_flag_is_a_one_shot_the_next_added_image_spends(sample_row_state):
    """`checkForDuplicateName`, WindowManager.java:319-326 — five behaviours, one method.

    The refusal this replaced said the flag was *"a static nothing resets"*; `:325` resets it.
    Everything below follows from the reset existing plus the call site at `:313`, and each is a
    separate assertion because a mutant can break them one at a time.

    **What is deliberately not asserted** is that `:325` sits *outside* the `if` rather than
    inside it. The mutation pass showed the two placements differ on no input — clearing an
    already-false flag is a no-op — so pinning it would be asserting a line that does nothing.
    What assertion 4 pins instead is the reset firing on an add that did **not** rename, which
    is observable and which a reset moved inside the *inner* `if` fails.
    """
    from pyfiji.ij1.window_manager import WindowManager

    def shown(title):
        imp = image_plus.ImagePlus(title, np.zeros((3, 4), np.uint8))
        WindowManager.set_current_image(imp)
        return imp

    first = shown("t")
    # 1. Armed plus a collision renames, using the grammar #94 measured (`-1` appended).
    WindowManager.check_for_duplicate_name = True
    assert shown("t").title == "t-1"
    # 2. And the flag is spent, so a *second* collision keeps its duplicate title.
    assert WindowManager.check_for_duplicate_name is False
    assert shown("t").title == "t", "unarmed, so ij1 allows two windows named the same"
    # 3. The check runs before the list append (`:313` before `:314`), so an armed add of a
    #    *unique* title cannot collide with itself and come out renamed.
    WindowManager.check_for_duplicate_name = True
    assert shown("fresh").title == "fresh"
    # 4. ...but that add still spent the flag — which is the one-shot's sharp edge: arm it and
    #    let anything else be added first, and that image is the one uniquified.
    assert WindowManager.check_for_duplicate_name is False
    # 5. A null image never consumes it (`addImageWindow:312` returns first), and neither does
    #    a *switch* to an image already in the list — only an add is `addImageWindow`.
    WindowManager.check_for_duplicate_name = True
    WindowManager.set_current_image(None)
    assert WindowManager.check_for_duplicate_name is True, "null returned before the check"
    WindowManager.set_current_image(first)
    assert WindowManager.check_for_duplicate_name is True, "a switch is not an add"


def test_the_two_shown_doors_disagree_about_titling_and_not_for_the_reason_first_written(
        sample_row_state):
    """`NewImage.open:379` against `IJ.newImage:2381-2383` — one arms the flag, one does not.

    The first reading of this said `IJ.newImage`'s `macroRunning` bracket *"suppresses show()'s
    duplicate-name check"*. Grepping `ij/` for `macroRunning` — `measuring.md` §2's whole-tree
    rule — finds two readers on this path and neither concerns names: `ImagePlus:207` waits
    500 ms when a locked image refuses a lock, and `ImageWindow:426` suppresses the *save
    changes?* prompt. The difference is only that one door sets the flag.

    So the observable is this: the same collision, through the two doors, comes out renamed one
    way and duplicated the other. Which is a *sharper* claim than the one it replaces, and
    testable, where "suppresses" was neither.
    """
    from pyfiji.ij1.window_manager import WindowManager

    image_plus.show_listener = _window_stub()
    image_plus.ImagePlus("clash", np.zeros((3, 4), np.uint8))
    WindowManager.set_current_image(image_plus.ImagePlus("clash",
                                                        np.zeros((3, 4), np.uint8)))
    # The menu row's door arms the flag, so the colliding title is uniquified.
    through_open = new_image.open_image_window("clash", 4, 3, 1, new_image.GRAY8_TYPE,
                                              new_image.FILL_BLACK)
    assert through_open.title == "clash-1"
    # `IJ.newImage` never arms it, so the collision stands.
    through_ij = IJ.new_image("clash", "8-bit", 4, 3, 1)
    assert through_ij.title == "clash", "no flag, no rename — and two windows named alike"
    # The bracket is restored to false either way, because `:2383` clears rather than restores.
    assert IJ.macro_running() is False
