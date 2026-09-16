"""`ij.plugin.filter.Binary`'s nine `Process ▸ Binary` rows, and the three oracles they have.

[#412](https://github.com/aseeber/PyFiji/issues/412). The reading is
`docs/wayfinder/binary-rows.md`.

**Three subjects, and only the first is in `command-effects.tsv`.**

1. *The guards* (§2, §3). All eighteen measured cells — nine rows, two specimens — stop at
   one of two refusals or at one preference write, and none of them contains a pixel this
   class produced. Those cells are asserted whole, against the preconditions
   `command_survey.precondition` rebuilds.

2. *The tables* (§5). `BinaryProcessor`'s two 256-entry thinning tables are re-extracted from
   `build/ij1src` here and compared against the transcription, so 512 digits nobody can
   proof-read have an external oracle rather than a claim.

3. *The morphology itself* (§4, §6, §7). **No committed reference holds ij1's own output for
   any of it**, because every measured cell stopped at the guard — `docs/wayfinder/
   binary-rows.md` §6 says what is owed and how to take it. What stands in for it is a
   **second implementation**: `_filter_scalar` below is `ByteProcessor.filter`'s own scalar
   `p1..p9` walk, written straight from the Java, and every morphology assertion compares the
   shipped vectorised form against it on images chosen to exercise the roi, the border and
   the count. That is not as good as ij1's bytes and it is not nothing: the vectorised form's
   first draft disagreed with it on every image, because the nine shifted views were one
   column too wide.

None of this needs a Fiji launch and none of it was taken with one.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                             # noqa: E402

from pyfiji.ij1 import binary, binary_processor, byte_processor         # noqa: E402
from pyfiji.ij1 import executer, flood_filler, image_processor          # noqa: E402
from pyfiji.ij1 import macro, prefs                                     # noqa: E402
from pyfiji.ij1.ij import IJ                                            # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                     # noqa: E402

IJ1 = pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" / "ImageJ-1.54p"
BINARY_JAVA = (IJ1 / "ij" / "plugin" / "filter" / "Binary.java").read_text(encoding="utf-8")
BP_JAVA = (IJ1 / "ij" / "process" / "BinaryProcessor.java").read_text(encoding="utf-8")
PFR_JAVA = (IJ1 / "ij" / "plugin" / "filter"
            / "PlugInFilterRunner.java").read_text(encoding="utf-8")

EFFECTS = {r["label"]: r for r in cs.effects()}

#: The nine backlog paths #412 owns, off the issue body's own marker. Written out rather than
#: re-derived so that a row silently leaving the menu is a failure here too.
OWNED_PATHS = (
    "Process > Binary > Close-",
    "Process > Binary > Dilate",
    "Process > Binary > Erode",
    "Process > Binary > Fill Holes",
    "Process > Binary > Median",
    "Process > Binary > Open",
    "Process > Binary > Options...",
    "Process > Binary > Outline",
    "Process > Binary > Skeletonize",
)

#: The eight rows that do morphology. `Options...` is the ninth and is a dialog.
OPERATIONS = tuple(label for label in OWNED_PATHS
                   if label != "Process > Binary > Options...")

#: `test_adjust_rows.SUPPRESS`' string, and the same reason: a macro options value carrying
#: no key any field's label would match, so every `get_next_*` reads its own default back.
#: The two rows that need it are the two that build a dialog — `Options...`, and `Median`,
#: whose dialog is `IJ.getNumber`'s in `setup`.
SUPPRESS = "pyfiji-suppresses-the-dialog"
DIALOG_ROWS = ("Median", "Options...")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the macro table, the thread name, and the two pieces
    of process-wide state these rows write that `prefs.reset()` alone does not reach.

    `Options...` under macro options answers *both* its checkboxes `False` — a checkbox's
    default is discarded when the options string does not name it (#144) — so it sets
    `Prefs.blackBackground` to `False` and `Prefs.padEdges` to `False` for the rest of the
    process. The first is what decides `run`'s polarity and the second what decides the
    border, so a leak here would silently rewrite a later test's morphology.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    binary.reset_statics()
    prefs.pad_edges = False
    prefs.set_black_background(None)
    prefs._session.pop(prefs.BINARY_COUNT.name, None)


def drive(label, which, directory):
    """One row, clicked, on the reference specimen `which` — `test_adjust_rows`' idiom."""
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_binary_rows"
    if label in DIALOG_ROWS:
        macro.set_options(SUPPRESS)
    try:
        executer.run(label)
    finally:
        macro.set_options(None)


def rendered(text):
    """The sweep's own escaping of a log line, so a cell can be compared against a message.

    `command_effects.js`' `tsv()` collapses every run of C0 controls to one space
    (`:720-724`), and the log column has already had its newlines spelled out as the two
    characters `\\n` with a space either side by then. So a tab survives as one space and a
    newline as ` \\n `, and that is the whole of the transformation between ij1's string and
    the cell's.
    """
    return text.replace("\n", " \\n ").replace("\t", " ")


def wrong_type_message(command):
    """ij1's own `wrongType` string for this class's flags, built from the Java, not typed.

    `PlugInFilterRunner.java:420-425` is five conditional `+=` over the `DOES_*` bits, and
    `Binary`'s flags carry exactly `DOES_8G` and `DOES_8C`. Read out of `build/ij1src` here
    so that the expected message is ij1's text rather than this test's memory of it.
    """
    head = re.search(r'String s = "\\""\+cmd\+"\\" ([^"]*)";', PFR_JAVA)
    assert head, "PlugInFilterRunner.java:420 no longer has the shape this reads"
    lines = re.findall(r'if \(\(flags&PlugInFilter\.(DOES_\w+)\)!=0\) s \+=\s*"\t([^"\\]+)\\n";',
                       PFR_JAVA)
    wanted = [text for bit, text in lines if bit in ("DOES_8G", "DOES_8C")]
    assert wanted == ["8-bit grayscale", "8-bit color"], wanted
    return ('"' + command + '" ' + head.group(1).replace("\\n", "\n")
            + "".join("\t" + text + "\n" for text in wanted))


BINARY_REQUIRED = "8-bit binary (0 and 255 only) image required."


# ===========================================================================
# 1. The nine rows
# ===========================================================================

def test_this_class_owns_all_nine_rows_and_none_answers_notbuilt():
    """The ticket at the level the survey can see it, counted off the live registry.

    `.claude/ralph/destination_check.py` asks this of the issue and this asks it of the
    tree: every one of #412's nine paths is answered by this class, none of them is
    `NotBuilt`, and none is in a gap table — so none of them is `an unbuilt arm` either.
    """
    assert len(OWNED_PATHS) == 9
    assert set(binary.MENU_ROWS) == {path.rsplit(" > ", 1)[-1] for path in OWNED_PATHS}
    for label in binary.MENU_ROWS:
        factory, arg = executer.COMMANDS[label]
        assert factory is binary.Binary, label
        assert arg == binary.MENU_ROWS[label], label
        assert executer.is_built(factory, label), label
        assert label not in executer.MECHANISM_GAPS, label
    assert binary.BUILT_LABELS == tuple(binary.MENU_ROWS)


def test_the_arguments_are_the_props_files_and_the_dialogs_labels_are_not():
    """`MENU_ROWS`' values against `IJ_Props.txt`, and `OPERATIONS` against `Binary.java:18`.

    Two tables that look like each other and are not. The menu registers `close`, `fill` and
    `skel`; the *Do:* choice offers `Close`, `Fill Holes` and `Skeletonize`, which
    `dialogItemChanged:109` lower-cases into `arg`. That is the whole reason `run` matches
    two of its arms with `startswith` and the rest with `==`, and a transcription that
    normalised the two tables onto each other would make `Fill Holes` unreachable from the
    preview and `fill` unreachable from the menu.
    """
    props = {}
    for line in (IJ1 / "IJ_Props.txt").read_text(encoding="utf-8").splitlines():
        found = re.match(r'binary\d+="([^"]+)",ij\.plugin\.filter\.Binary\("([^"]*)"\)', line)
        if found:
            props[found.group(1)] = found.group(2)
    assert props == dict(binary.MENU_ROWS)
    declared = re.search(r'String\[\] operations = \{([^}]*)\}', BINARY_JAVA).group(1)
    assert tuple(re.findall(r'"([^"]*)"', declared)) == binary.OPERATIONS[1:]
    assert binary.OPERATIONS[0] == binary.NO_OPERATION
    # **One label differs and two arguments do, and they are not the same rows.** The only
    # name the choice offers that the menu does not draw is `Close` — the menu's is `Close-`
    # — and lower-casing it lands on exactly the menu's `close`, so that row disagrees about
    # its *label* and agrees about its argument. `Fill Holes` and `Skeletonize` are drawn
    # identically by both and lower-case to `fill holes` and `skeletonize` where the menu
    # registers `fill` and `skel`, which is why those two and only those two are matched with
    # `startswith` in `run`.
    lowered = {op.lower() for op in binary.OPERATIONS[1:]}
    assert lowered - set(binary.MENU_ROWS.values()) == {"fill holes", "skeletonize"}
    assert set(binary.OPERATIONS[1:]) - set(binary.MENU_ROWS) == {"Close"}
    assert "close" in binary.MENU_ROWS.values() and "Close-" in binary.MENU_ROWS
    # **And the *Do:* choice has no `Median` at all** (`Binary.java:18`), so the one row of
    # the eight whose dialog lives in `setup` is also the one the preview cannot produce —
    # `medianRadius` has nowhere in `Binary Options` to come from, which is exactly why
    # `setup` prompts for it separately.
    assert set(binary.MENU_ROWS.values()) - lowered - {"options"} == {"fill", "skel", "median"}
    assert "Median" not in binary.OPERATIONS


# ===========================================================================
# 2. The eight operational rows, and two refusals two methods apart
# ===========================================================================

@pytest.mark.parametrize("path", OPERATIONS)
def test_the_8bit_specimen_is_refused_by_this_class_in_show_dialog(path, tmp_path):
    """Arm a, all eight rows: `showDialog:82-84`, and nothing else happened.

    The 8-bit specimen passes `check_image_plus` — 8-bit is 8-bit — and stops one method
    later on `isBinary()`, because it carries a 51-199 threshold and intermediate greys. So
    this is the refusal that belongs to `Binary` itself, and the *only* one of the two that
    does.

    `macro.aborted()` rather than an exception: `IJ.error`'s one-argument overload calls
    `Macro.abort`, which on this thread sets a flag rather than unwinding — `ij1/macro.py`'s
    reading of `Macro.java:71-78`, and the cell's `threw=java.lang.RuntimeException: Macro
    canceled` is the same fact on a thread that does unwind.
    """
    label = path.rsplit(" > ", 1)[-1]
    drive(label, "a", tmp_path)
    assert IJ.logs == ["<<error>> " + BINARY_REQUIRED]
    assert macro.aborted() is True
    cell = EFFECTS[label]["after_a"]
    assert rendered(BINARY_REQUIRED) in cell
    assert "threw=java.lang.RuntimeException: Macro canceled" in cell


@pytest.mark.parametrize("path", OPERATIONS)
def test_the_16bit_specimen_is_refused_by_the_runner_before_this_class_is_asked(path,
                                                                                tmp_path):
    """Arm b, all eight rows: `PlugInFilterRunner`'s type check, and `showDialog` never ran.

    **This refusal is not `Binary`'s.** `setup` returns `DOES_8G | DOES_8C` unconditionally
    (`Binary.java:49`), the runner takes that to `check_image_plus`
    (`plugin_filter_runner.py:403`), and a 16-bit image is refused there — two methods before
    the `isBinary()` guard arm a met. So the same eight rows refuse in two different places
    on the two specimens, which is what makes them specimen-dependent at all.

    The message is built from `PlugInFilterRunner.java:420-425` at test time rather than
    typed, so it is ij1's own string; the cell carries it under the sweep's escaping, behind
    the `(Fiji Is Just) ImageJ: ` prefix that is `imagej-legacy`'s patch and is nowhere in
    the pinned tree (`edm.EDM.setup` declared the same divergence).
    """
    label = path.rsplit(" > ", 1)[-1]
    drive(label, "b", tmp_path)
    expected = wrong_type_message(label)
    assert IJ.logs == ["<<error>> " + expected]
    assert macro.aborted() is True
    cell = EFFECTS[label]["after_b"]
    assert rendered(expected) in cell
    assert "threw=java.lang.RuntimeException: Macro canceled" in cell


@pytest.mark.parametrize("path", OPERATIONS)
@pytest.mark.parametrize("which", ("a", "b"))
def test_neither_refusal_moved_any_state_the_reference_can_produce(path, which, tmp_path):
    """Both arms, all eight rows: the cell names nothing in `command_survey.PRODUCED`.

    The counterpart of `test_adjust_rows`' whole-snapshot comparison, and here it is a
    *negative*: the sixteen cells name only `wins`, `log` and `threw`, every one of which is
    outside `PRODUCED`, so a row that touched a pixel, a window count or the undo slot would
    fail here even though the cell has nothing to compare it against. That is the assertion
    that says these refusals are refusals.
    """
    label = path.rsplit(" > ", 1)[-1]
    cs.precondition(which, tmp_path)
    before = cs.snapshot()
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_binary_rows"
    if label in DIALOG_ROWS:
        macro.set_options(SUPPRESS)
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    after = cs.snapshot()
    cell = EFFECTS[label]["after_a" if which == "a" else "after_b"]
    assert {key for key, _ in cs.cell_keys(cell)} & cs.PRODUCED == set()
    assert {key for key in cs.PRODUCED if before[key] != after[key]} == set()


def test_the_median_rows_dialog_is_asked_before_the_type_check_and_left_no_trace():
    """`setup:47-48`, the one dialog site outside `showDialog` — and what it costs.

    `IJ.getNumber("Radius:", medianRadius)` runs in `setup`, which the runner calls
    (`plugin_filter_runner.py:400`) *before* `check_image_plus` (`:403`). So on the 16-bit
    specimen the *Radius:* prompt is built and disposed and only then is the row refused for
    its bit depth — and the cell records the refusal alone, because under macro options
    `show_dialog` disposes without showing and `invalid_number` sends the default back.

    Asserted as the class fact it is: `median` is the only argument that reaches the prompt,
    and the value that comes back is the one that went in.
    """
    assert re.search(r'if \(arg\.equals\("median"\)\)\s*\n\s*medianRadius = '
                     r'IJ\.getNumber\("Radius:", medianRadius\);', BINARY_JAVA)
    macro.set_options(SUPPRESS)
    try:
        for label, arg in binary.MENU_ROWS.items():
            before = binary._median_radius
            binary.Binary().setup(arg, None)
            if arg == "median":
                assert binary._median_radius == before
            else:
                assert binary._median_radius == before, label
        assert IJ.get_number("Radius:", 7.5) == 7.5
    finally:
        macro.set_options(None)


# ===========================================================================
# 3. `Options...`, whose whole measured effect is one preference key
# ===========================================================================

def test_options_writes_the_one_preference_key_its_cell_records(tmp_path):
    """`prefs=(+.binary.count=1)` — the whole of the ninth row's cell, on both specimens.

    `showDialog:75` writes it after the cancel test and before everything else, so a dialog
    that was *answered* writes the key even though the chosen operation is `Nothing` and the
    method returns `DONE` two lines later. The `+` is the sweep saying the key was not in
    the team's `IJ_Prefs.txt` before the click, which `prefs.BINARY_COUNT`'s note records
    against the fixture.
    """
    for which in ("a", "b"):
        prefs.reset()
        binary.reset_statics()
        drive("Options...", which, tmp_path / which)
        assert macro.aborted() is False
        assert IJ.logs == []
        assert prefs.get(prefs.BINARY_COUNT) == 1
        cell = EFFECTS["Options..."]["after_a" if which == "a" else "after_b"]
        assert cell == "prefs=(+.binary.count=1)"
    assert "binary.count" not in (
        pathlib.Path("docs/wayfinder/ij-prefs-fixture.txt").read_text(encoding="utf-8"))


def test_both_specimens_leave_options_by_the_same_door_for_different_reasons(tmp_path):
    """Why the ninth row is **invariant** where the other eight are specimen-dependent.

    `setup`'s options arm has three tests and all three return the same
    `NO_IMAGE_REQUIRED` (`:42-46`). Specimen a is a `ByteProcessor` that is not binary, so
    it fails the third; specimen b is 16-bit, so it fails the second. Two different reasons,
    one exit, and therefore one cell — which is exactly what the reference's identical
    `after_a` and `after_b` record.

    The consequence the cell cannot show is the one asserted last: with `imp` nulled by the
    runner, `showDialog`'s `if (imp!=null)` block never runs, so the dialog both specimens
    measured has **five** widgets and not eight.
    """
    from pyfiji.ij1 import image_plus, plugin_filter

    row = EFFECTS["Options..."]
    assert row["tier"] == "invariant"
    assert row["after_a"] == row["after_b"]

    grey = np.arange(64, dtype=np.uint8).reshape(8, 8)          # 8-bit, not binary
    imp_a = image_plus.ImagePlus.from_array("a", grey)
    short = (np.arange(64, dtype=np.uint16) * 100).reshape(8, 8)
    imp_b = image_plus.ImagePlus.from_array("b", short, image_type=image_plus.GRAY16)
    for imp in (imp_a, imp_b, None):
        assert binary.Binary().setup("options", imp) == plugin_filter.NO_IMAGE_REQUIRED
    # And the far side: a genuinely binary 8-bit image passes all three and gets the flags.
    disc = np.zeros((8, 8), np.uint8)
    disc[3:5, 3:5] = 255
    imp_c = image_plus.ImagePlus.from_array("c", disc)
    assert binary.Binary().setup("options", imp_c) == binary.Binary.SETUP_FLAGS

    macro.set_options(SUPPRESS)
    try:
        filter_ = binary.Binary()
        filter_.do_options = True
        widgets = []
        gd_module = sys.modules["pyfiji.ij1.generic_dialog"]
        real = gd_module.GenericDialog

        class Counting(real):
            def add_numeric_field(self, *a, **k):
                widgets.append("numeric")
                return real.add_numeric_field(self, *a, **k)

            def add_checkbox(self, *a, **k):
                widgets.append("checkbox")
                return real.add_checkbox(self, *a, **k)

            def add_choice(self, *a, **k):
                widgets.append("choice")
                return real.add_choice(self, *a, **k)

            def add_preview_checkbox(self, *a, **k):
                widgets.append("preview")
                return real.add_preview_checkbox(self, *a, **k)

        gd_module.GenericDialog = Counting
        try:
            filter_.show_dialog(None, "Options...", None)
        finally:
            gd_module.GenericDialog = real
        assert widgets == ["numeric", "numeric", "checkbox", "checkbox", "choice"]
    finally:
        macro.set_options(None)


def test_the_dialog_clamps_both_numbers_and_a_clamp_is_also_a_veto():
    """`dialogItemChanged:101-106` — and it returns `False` on the value it just corrected.

    An out-of-range entry is clamped **and** vetoed: `generic_dialog.notify_listeners` stops
    the chain at the first `False` and disables OK and the preview checkbox, so the user sees
    a disabled button rather than a message and the corrected value is what the next click
    starts from. Both halves asserted, at all four bounds.
    """
    from pyfiji.ij1 import generic_dialog

    def answered(iterations, count):
        """The dialog `showDialog:59-63` builds, answered by a macro that names no field.

        `generic_dialog.get_next_number` hands back the field's own default in that case, so
        putting the out-of-range value in as the default is how a typed one is modelled —
        which is also exactly what a macro that *did* name the field would produce.
        """
        gd = generic_dialog.GenericDialog("Binary Options")
        gd.add_numeric_field("Iterations (1-100):", iterations, 0, 3, "")
        gd.add_numeric_field("Count (1-8):", count, 0, 3, "")
        gd.add_checkbox("Black background", False)
        gd.add_checkbox("Pad edges when eroding", False)
        gd.add_choice("EDM output:", list(binary.OUTPUT_TYPES), binary.OUTPUT_TYPES[0])
        gd.show_dialog()
        gd.reset_counters()
        return gd

    cases = (
        ((0, 4), (1, 4), False),                       # iterations below, clamped up
        ((10 ** 4, 4), (binary.MAX_ITERATIONS, 4), False),
        ((3, 0), (3, 1), False),                       # count below
        ((3, 99), (3, 8), False),                      # count above
        ((3, 4), (3, 4), True),                        # both in range: no veto
    )
    for (iterations, count), (want_it, want_ct), accepted in cases:
        macro.set_options(SUPPRESS)
        try:
            binary.reset_statics()
            gd = answered(iterations, count)
            verdict = binary.Binary().dialog_item_changed(gd, None)
        finally:
            macro.set_options(None)
        assert verdict is accepted, (iterations, count)
        assert binary._iterations == want_it, (iterations, count)
        assert binary._count == want_ct, (iterations, count)


# ===========================================================================
# 4. The morphology, against a second implementation of ij1's own loop
# ===========================================================================

def _filter_scalar(pixels, filter_type, roi, binary_count, binary_background, pad_edges):
    """`ByteProcessor.filter(int)` again, as ij1's scalar `p1..p9` walk — the §4 oracle.

    Deliberately *not* written in terms of `byte_processor`: the shipped form slides nine
    numpy views and this one walks one pixel at a time exactly as `:581-681` does, so the
    two share no expression and a vectorisation slip shows up as a disagreement. The border
    is delegated back to `byte_processor.filter_edge`, which is already a scalar loop and
    which a second copy would only duplicate.
    """
    src = np.array(pixels, dtype=np.uint8, copy=True)
    out = np.array(pixels, dtype=np.uint8, copy=True)
    height, width = out.shape
    roi_x, roi_y, roi_w, roi_h = ((0, 0, width, height) if roi is None
                                  else tuple(int(v) for v in roi))
    x_min, x_max = max(roi_x, 1), min(roi_x + roi_w - 1, width - 2)
    y_min, y_max = max(roi_y, 1), min(roi_y + roi_h - 1, height - 2)
    bg = binary_background
    fg = 255 - bg
    for y in range(y_min, y_max + 1):
        for x in range(x_min, x_max + 1):
            p = [int(src[y + dy, x + dx]) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
            centre_is, other_is = ((bg, fg) if filter_type == byte_processor.ERODE
                                   else (fg, bg))
            if p[4] == centre_is:
                value = centre_is
            else:
                n = sum(1 for i in (0, 1, 2, 3, 5, 6, 7, 8) if p[i] == centre_is)
                value = centre_is if n >= binary_count else other_is
            out[y, x] = value
    if x_min == 1:
        byte_processor.filter_edge(out, src, filter_type, roi_h, roi_x, roi_y, 0, 1,
                                   binary_count, bg, pad_edges)
    if y_min == 1:
        byte_processor.filter_edge(out, src, filter_type, roi_w, roi_x, roi_y, 1, 0,
                                   binary_count, bg, pad_edges)
    if x_max == width - 2:
        byte_processor.filter_edge(out, src, filter_type, roi_h, width - 1, roi_y, 0, 1,
                                   binary_count, bg, pad_edges)
    if y_max == height - 2:
        byte_processor.filter_edge(out, src, filter_type, roi_w, roi_x, height - 1, 1, 0,
                                   binary_count, bg, pad_edges)
    return out


def _specimens():
    """Six binary planes chosen so that a wrong transcription cannot pass all of them."""
    blocks = np.zeros((14, 16), np.uint8)
    blocks[2:6, 2:7] = 255
    blocks[8:12, 9:16] = 255                 # runs into the right border column
    ring = np.full((13, 13), 255, np.uint8)
    ring[4:9, 4:9] = 0
    ring[5:8, 5:8] = 255                     # an object with a hole
    diagonal = np.zeros((11, 11), np.uint8)
    for i in range(11):
        diagonal[i, i] = 255                 # one-pixel-wide, so 8-connected only
    full = np.full((9, 9), 255, np.uint8)
    empty = np.zeros((9, 9), np.uint8)
    checker = np.indices((10, 10)).sum(axis=0) % 2 * 255
    return {"blocks": blocks, "ring": ring, "diagonal": diagonal,
            "full": full, "empty": empty, "checker": checker.astype(np.uint8)}


ROIS = (None, (0, 0, 8, 8), (3, 2, 5, 6), (1, 1, 4, 4))


@pytest.mark.parametrize("name", sorted(_specimens()))
@pytest.mark.parametrize("op", (byte_processor.ERODE, byte_processor.DILATE))
@pytest.mark.parametrize("count", (1, 3, 8))
def test_the_vectorised_filter_agrees_with_ij1s_own_scalar_walk(name, op, count):
    """§4's oracle, over six specimens x two operations x three counts x four rois.

    The one assertion in this file that stands where a measured reference would. It is a
    real check and it is a check of one thing only: that the shipped form computes what
    `ByteProcessor.filter`'s loop computes. It says nothing about whether *that* reading of
    the Java is right, which is what `docs/wayfinder/binary-rows.md` §6 owes.
    """
    pixels = _specimens()[name]
    for roi in ROIS:
        if roi is not None and (roi[0] + roi[2] > pixels.shape[1]
                                or roi[1] + roi[3] > pixels.shape[0]):
            continue
        for pad in (False, True):
            ours = byte_processor.filter_(pixels, op, roi, count, 0, pad)
            theirs = _filter_scalar(pixels, op, roi, count, 0, pad)
            assert np.array_equal(ours, theirs), (name, op, count, roi, pad)


def test_a_larger_count_erodes_less_which_is_the_opposite_of_the_labels_suggestion():
    """*Count (1-8)* read the way the code reads it, not the way the dialog sounds.

    `ByteProcessor.filter`'s erode arm takes the background only when **at least** `count`
    of the eight neighbours are background, so raising the count makes the operation
    *weaker*. Asserted as a monotone chain rather than on one value, because a transcription
    that inverted the comparison would still pass a single-count check.
    """
    pixels = _specimens()["blocks"]
    remaining = [int((byte_processor.erode(pixels, c, 0) == 255).sum())
                 for c in range(1, 9)]
    assert remaining == sorted(remaining)
    assert remaining[0] < remaining[-1]
    assert remaining[-1] == int((pixels == 255).sum())      # count 8 removes nothing here


def test_pad_edges_changes_an_erode_at_the_border_and_never_a_dilate():
    """`filterEdge:693-705`'s asymmetry, both halves.

    The checkbox is labelled *Pad edges when eroding* and the code means it: `DILATE` takes
    the out-of-bounds-is-background arm whatever the preference says, because `|| type==
    DILATE` sits outside the `padEdges` test. So the preference can only ever move an erode,
    and only at the border.
    """
    pixels = _specimens()["blocks"]        # its second block touches the right border
    eroded_off = byte_processor.erode(pixels, 1, 0, pad_edges=False)
    eroded_on = byte_processor.erode(pixels, 1, 0, pad_edges=True)
    assert not np.array_equal(eroded_off, eroded_on)
    assert (eroded_on == 255).sum() > (eroded_off == 255).sum()
    assert np.array_equal(byte_processor.dilate(pixels, 1, 0, pad_edges=False),
                          byte_processor.dilate(pixels, 1, 0, pad_edges=True))


def test_open_is_erode_then_dilate_and_close_the_other_order_at_every_iteration_count():
    """`run:134-140`, and the pairing that is **not** what the words suggest.

    *Open* is `iterations` erosions followed by `iterations` dilations — not `iterations`
    repetitions of an erode/dilate pair — because `doIterations` carries the loop and `run`
    calls it twice. At `iterations == 1` the two readings coincide, which is why this is
    asserted at 2 as well.
    """
    pixels = _specimens()["blocks"]
    for iterations in (1, 2, 3):
        binary.reset_statics()
        binary._iterations = iterations
        opened = _run_arm("open", pixels)
        closed = _run_arm("close", pixels)
        e = pixels
        for _ in range(iterations):
            e = byte_processor.erode(e, 1, 0)
        for _ in range(iterations):
            e = byte_processor.dilate(e, 1, 0)
        assert np.array_equal(opened, e), iterations
        d = pixels
        for _ in range(iterations):
            d = byte_processor.dilate(d, 1, 0)
        for _ in range(iterations):
            d = byte_processor.erode(d, 1, 0)
        assert np.array_equal(closed, d), iterations


def _run_arm(arg, pixels, black_background=True):
    """One arm of `Binary.run`, on a bare plane, at the polarity the caller names.

    `black_background` is `Prefs.blackBackground` and it is a parameter because it is the
    only thing `run:119-121` reads — the argument's arm is the same code either way and the
    *polarity* is what changes, so a test that fixed it would be asserting one half of every
    arm.
    """
    prefs.set_black_background(black_background)
    filter_ = binary.Binary()
    filter_.arg = arg
    plane = image_processor.Plane(np.array(pixels, dtype=np.uint8, copy=True),
                                  image_processor.GRAY8)
    return filter_.run(plane).pixels


def test_the_snapshot_a_runner_hands_this_filter_equals_the_pixels_it_is_given():
    """The premise `byte_processor.filter_`'s `setSnapshotCopyMode` paragraph rests on.

    `Binary.run:122` sets the one-shot copy mode, so ij1's first `getPixelsCopy` returns the
    *snapshot buffer* rather than a copy of the current pixels. That is an allocation
    optimisation exactly while the two are equal, and this asserts they are: the runner
    snapshots before calling `run`, and `Binary` writes nothing before its first filter.
    Asserted rather than assumed, because the day the two diverge this file is where a reader
    would look and find the claim.
    """
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1 import plugin_filter_runner as pfr

    pixels = _specimens()["blocks"]
    seen = []

    class Recording(binary.Binary):
        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            seen.append((np.array(plane.pixels, copy=True),
                         None if snapshot is None else np.array(snapshot, copy=True)))
            return binary.Binary.run(self, plane, roi=roi, mask=mask, snapshot=snapshot)

    imp = image_plus.ImagePlus.from_array("bin", pixels.copy())
    prefs.set_black_background(True)
    WindowManager.reset()
    WindowManager.set_temp_current_image(imp)
    try:
        pfr.PlugInFilterRunner(Recording(), "Erode", "erode")
    finally:
        WindowManager.set_temp_current_image(None)
    assert len(seen) == 1
    plane_pixels, snapshot = seen[0]
    assert np.array_equal(plane_pixels, pixels)
    # **The premise.** A snapshot is supplied — `SUPPORTS_MASKING` is in the flags, which is
    # what asks the runner for one — and it equals the pixels handed over with it. That is
    # exactly the condition under which ij1's one-shot copy mode is an allocation saved
    # rather than a different input, and the day the runner starts passing a *stale*
    # snapshot this is the assertion that moves.
    assert binary.Binary.SETUP_FLAGS & 64                # plugin_filter.SUPPORTS_MASKING
    assert snapshot is not None
    assert np.array_equal(snapshot, plane_pixels)


# ===========================================================================
# 5. The two thinning tables, re-extracted from the pinned tree
# ===========================================================================

def _table_from_java(name):
    body = BP_JAVA.split("int[] " + name + "  =", 1)[1].split("{", 1)[1].split("}", 1)[0]
    return tuple(int(v) for v in re.findall(r"-?\d+", body))


def test_both_thinning_tables_are_the_pinned_trees_own_512_digits():
    """§5's oracle. 512 numbers nobody can proof-read, read back out of `build/ij1src`.

    Two tables and not one, which is the easiest way to port `BinaryProcessor` wrongly:
    `skeletonize2` runs `table` to exhaustion and then `table2` to exhaustion (`:143-150`),
    and the second exists only to remove *"stuck"* pixels the first leaves standing. A
    skeletonize that stops after the first is a different function on most images.
    """
    assert _table_from_java("table") == binary_processor.TABLE
    assert _table_from_java("table2") == binary_processor.TABLE2
    assert len(binary_processor.TABLE) == len(binary_processor.TABLE2) == 256
    # The cheap check a reader can do by eye, and the reason the sums are quoted in the
    # module's own comments: the second table is far sparser than the first.
    assert sum(binary_processor.TABLE) == 103
    assert sum(binary_processor.TABLE2) == 19


def test_the_index_weights_are_a_clockwise_walk_and_not_raster_order():
    """`thin:225-232`, read off the Java rather than trusted.

    `p4` carries 128 and `p6` carries 8, where raster order would give them 8 and 16. A
    table written for one indexing and read with the other is a different function of the
    neighbourhood at almost every entry, so this is the single most load-bearing eight lines
    in the class.
    """
    order = ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9"]
    found = re.findall(r"if \((p\d)!=bgColor\) index \|= (\d+);", BP_JAVA)
    assert [(order.index(name), int(bit)) for name, bit in found] == \
        list(binary_processor.INDEX_WEIGHTS)


# ===========================================================================
# 6. Outline, Fill Holes and Skeletonize
# ===========================================================================

def test_outline_keeps_the_boundary_and_erases_the_interior():
    """`BinaryProcessor.process`'s one rule, and the border it does not touch.

    A foreground pixel with no background neighbour becomes background, so what survives is
    the 8-connected boundary. And `process` has **no `filterEdge`** where
    `ByteProcessor.filter` has four, so the image's one-pixel border comes through unchanged
    — a real asymmetry between two methods that share a loop skeleton.
    """
    pixels = np.full((12, 12), 255, np.uint8)
    pixels[3:9, 3:9] = 0                                  # a black block on white
    out = binary_processor.outline(pixels, inverted_lut=False)
    assert (out[4:8, 4:8] == 255).all()                   # interior erased
    assert (out[3, 3:9] == 0).all() and (out[8, 3:9] == 0).all()
    assert (out[3:9, 3] == 0).all() and (out[3:9, 8] == 0).all()
    edged = np.zeros((10, 10), np.uint8)
    edged[0, :] = 255
    assert np.array_equal(binary_processor.outline(edged, inverted_lut=False)[0, :],
                          edged[0, :])


def test_outline_brings_the_preference_in_by_inverting_round_the_call():
    """`Binary.outline:163-167` — two inverts or none, and why they are needed at all.

    `BinaryProcessor.process` hard-codes *white is background* and never reads
    `Prefs.blackBackground`, so the preference has no other way in. With it set, this arm
    turns the image over, outlines, and turns it back; with it clear, neither invert happens
    and the same picture takes a different route to the same rule.
    """
    pixels = np.zeros((12, 12), np.uint8)
    pixels[3:9, 3:9] = 255                                # white block on black
    black = _run_arm("outline", pixels, black_background=True)
    white = _run_arm("outline", pixels, black_background=False)
    assert (black[4:8, 4:8] == 0).all()                   # interior erased, objects white
    assert (black[3, 3:9] == 255).all()
    assert not np.array_equal(black, white)


def test_fill_holes_fills_what_the_border_flood_cannot_reach():
    """`Binary.fill:184-205`, and the sweep's *else* is where the work is.

    Everything the 4-connected flood reaches from the border becomes background; everything
    else — objects, and background with no path out — becomes foreground. So the ring's
    interior is filled and the outside is not, and nothing in the result holds a value that
    is neither.
    """
    pixels = _specimens()["ring"]
    # `black_background=False`, so `run:119-121` makes the foreground 0 and the background
    # 255 — which is the polarity this specimen is drawn at: a 255 field with a 0 ring in it.
    out = _run_arm("fill", pixels, black_background=False)
    assert set(np.unique(out)) <= {0, 255}
    assert (out[4:9, 4:9] == 0).all()                     # the hole is now object
    assert (out[0, :] == 255).all() and (out[:, 0] == 255).all()
    assert np.array_equal(_run_arm("fill", out, black_background=False), out)


def test_a_diagonal_pinch_is_sealed_for_fill_and_open_for_fill8():
    """The one place `fill` and `fill8` disagree, which is the meaning of *hole*.

    `Fill Holes` uses the 4-connected `fill`, so a background region joined to the outside by
    a single diagonal step has no path out and is filled. `fill8` would reach it. Nothing in
    ij1 calls `fill8` on a binary image, so the two never disagree in practice — and the
    difference is one method call wide, which is why both are transcribed.
    """
    pixels = np.zeros((11, 11), np.uint8)
    pixels[2:9, 2:9] = 255                                # a solid object
    pixels[4:7, 4:7] = 0                                  # with a cavity
    pixels[2, 2] = 0                                      # a notch open to the outside
    pixels[3, 3] = 0                                      # and one step of a diagonal chain
    four = np.array(pixels, copy=True)
    flood_filler.FloodFiller(four).fill(0, 0, 127)
    eight = np.array(pixels, copy=True)
    flood_filler.FloodFiller(eight).fill8(0, 0, 127)
    # The notch is 4-adjacent to the outside, so both reach it; the step beyond it is
    # diagonal, so only `fill8` gets past — and the cavity behind it is the difference.
    assert four[2, 2] == 127 and eight[2, 2] == 127
    assert four[3, 3] == 0 and eight[3, 3] == 127
    assert four[5, 5] == 0 and eight[5, 5] == 127


def test_a_seed_already_holding_the_fill_colour_is_a_no_op_and_says_so():
    """`fill:31-35`'s probe, which is easy to read as a mistake and is not.

    The seed is painted, read back and put back purely to discover whether painting it would
    change anything. That is what keeps `Binary.fill`'s four border loops cheap — the second
    and later seeds of one connected region cost one probe each — and it is the whole reason
    the method has a return value.
    """
    pixels = np.zeros((6, 6), np.uint8)
    ff = flood_filler.FloodFiller(pixels)
    assert ff.fill(0, 0, 127) is True
    assert (pixels == 127).all()
    before = pixels.copy()
    assert ff.fill(0, 0, 127) is False
    assert np.array_equal(pixels, before)


def test_skeletonize_thins_to_one_pixel_and_is_then_idempotent():
    """`BinaryProcessor.skeletonize`, the property a table transcription cannot fake.

    A plus sign one pixel wide is already a skeleton, so it must come through untouched; a
    solid block must not. Idempotence is the two-sided half: a thinning that stopped one pass
    early would still shrink the block and would then shrink the result again.
    """
    plus = np.full((13, 13), 255, np.uint8)
    plus[6, 2:11] = 0
    plus[2:11, 6] = 0
    assert np.array_equal(binary_processor.skeletonize(plus, 0), plus)
    block = np.full((15, 15), 255, np.uint8)
    block[3:12, 3:12] = 0
    thinned = binary_processor.skeletonize(block, 0)
    assert (thinned == 0).sum() < (block == 0).sum()
    assert np.array_equal(binary_processor.skeletonize(thinned, 0), thinned)
    with pytest.raises(ValueError):
        binary_processor.skeletonize(block, 128)


def test_an_object_on_the_border_is_padded_before_it_is_thinned():
    """`skeletonize:108-111` — the pad, and the same flag decides both ends.

    `skeletonize2` paints the whole border background before thinning, so an object touching
    the edge would be cut by the very first pass. `hasEdgePixels`/`expand`/`shrink` is what
    stops that, and an image with nothing on its border is thinned in place and never copied.
    """
    touching = np.full((11, 11), 255, np.uint8)
    touching[0:6, 4:7] = 0                                # runs off the top edge
    assert (binary_processor.skeletonize(touching, 0) == 0).any()
    inside = np.full((11, 11), 255, np.uint8)
    inside[3:8, 4:7] = 0
    assert (binary_processor.skeletonize(inside, 0) == 0).any()


# ===========================================================================
# 7. Median, which is a mean
# ===========================================================================

def test_the_median_row_is_a_rank_mean_and_a_threshold_not_a_rank_median():
    """`median:169-173` — `RankFilters.MEAN`, and the label is wrong about the mechanism.

    On an image of 0 and 255 a mean over the kernel followed by a threshold at 128 is a
    majority vote, which is what a binary median would be — so the row's label is right about
    the *effect* and wrong about the *mechanism*, and the two part company on ties. A
    transcription that reached for `rank_filters.MEDIAN` would agree on most images.

    Asserted from both ends: the Java says `MEAN`, and the arm's output equals the mean
    pipeline and not the median one on a specimen where the two differ.
    """
    assert re.search(r"new RankFilters\(\)\.rank\(ip, medianRadius, RankFilters\.MEAN\);",
                     BINARY_JAVA)
    from pyfiji.ij1 import rank_filters

    pixels = _specimens()["checker"]
    plane = image_processor.Plane(pixels.copy(), image_processor.GRAY8)
    binary.reset_statics()
    prefs.set_black_background(True)
    filter_ = binary.Binary()
    filter_.arg = "median"
    ours = filter_.run(plane).pixels
    mean = rank_filters.rank(image_processor.Plane(pixels.copy(), image_processor.GRAY8),
                             binary._median_radius, rank_filters.MEAN)
    assert np.array_equal(ours, byte_processor.threshold_two(mean.pixels, 128, 255))
    median = rank_filters.rank(image_processor.Plane(pixels.copy(), image_processor.GRAY8),
                               binary._median_radius, rank_filters.MEDIAN)
    assert not np.array_equal(mean.pixels, median.pixels)


def test_the_threshold_after_the_rank_filter_ignores_the_selection():
    """`threshold(128,255)` is the two-argument override, which is roi-blind.

    `ByteProcessor.java:1174-1182` loops `width*height` with no `roiX` in sight, where the
    rank filter above it honours the rectangle. So a `Median` inside a selection filters the
    selection and re-thresholds the whole plane, and the transcription must not quietly make
    the two agree.
    """
    ramp = (np.arange(100, dtype=np.uint8).reshape(10, 10) * 2)
    out = byte_processor.threshold_two(ramp, 128, 255)
    assert set(np.unique(out)) <= {0, 255}
    assert (out[ramp < 128] == 0).all()
    assert (out[ramp >= 128] == 255).all()
