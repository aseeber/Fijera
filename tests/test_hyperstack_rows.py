"""[#317](https://github.com/aseeber/PyFiji/issues/317) — `Image ▸ Hyperstacks`' last three rows.

`docs/wayfinder/hyperstack-rows.md` is the reading; this file is the evidence. Three rows, two
ij1 classes (`ij.plugin.HyperStackConverter`, `ij.plugin.HyperStackReducer`), one verdict each,
and every assertion here is against a committed cell or against the decompiled source — **no
Fiji was launched**.

The two claims worth stating at the top, because they are what the ticket turned on:

1. **Both converter rows end at the same statement and land on opposite sides.**
   `new StackWindow(imp2)` over a live window is `:229` and `:311`, and the rows differ only in
   what their cells can see: `command-effects.tsv:209` moves `undo=1>0`, which nothing above
   the swap produces, and `:210` moves nothing at all, which is the guard at `:297-298`.
2. ~~**`ij.plugin.HyperStackReducer` is transcribed whole and its row still refuses**, on
   `generic_dialog.arrange_grid`~~ — **the class is transcribed whole, the dialog still
   cannot be laid out under any of the three measurers, and the row runs**, because
   `run:32-34` returns above `showDialog:44` on both committed specimens.
   [#502](https://github.com/aseeber/PyFiji/issues/502) separated the two halves of that
   sentence, and the layout assertion is unchanged — what moved is which of the two is a
   fact about the row.
"""
from __future__ import annotations

import pathlib
import re
import threading

import numpy as np
import pytest

from pyfiji.ij1 import (channel_splitter, composite_image, executer, generic_dialog,
                        hyper_stack_converter, hyper_stack_reducer, image_plus, lut,
                        macro)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
IJ1SRC = (pathlib.Path(__file__).resolve().parent.parent
          / "build" / "ij1src" / "ImageJ-1.54p" / "ij")


def _effects_row(label):
    """One row of `command-effects.tsv`, by label — the committed cell, read not retyped."""
    for line in (WAYFINDER / "command-effects.tsv").read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if parts and parts[0] == label:
            return parts
    raise AssertionError(f"no command-effects row for {label!r}")


def _crude(text, font=None):
    """A text measurer for tests that are not measuring text — `test_profiler.py`'s shape."""
    return 7 * len(text)


def _plain_stack(n=17):
    """ADR 0014's specimen a in the one respect these rows read: a `1,n,1` z-stack."""
    return ImagePlus.from_array(
        "s.tif", np.arange(n * 8 * 8, dtype=np.uint8).reshape(n, 8, 8) % 251)


def _hyperstack(c=3, z=4, t=2):
    """A `c,z,t` hyperstack with distinguishable planes, which no committed specimen is."""
    vol = np.arange(t * z * c * 6 * 5, dtype=np.uint8).reshape(t, z, c, 6, 5)
    return ImagePlus("hs.tif", vol)


# ===========================================================================
# 1. The two converter rows end at one statement and the cells separate them
# ===========================================================================

def test_both_converter_rows_stop_at_the_same_java_statement():
    """`:229` and `:311` are the same call, and the source is what says so.

    Asserted against the decompiled file rather than against either module's prose, because
    the whole of §1's argument is that one missing mechanism produced two verdicts — and a
    reader who took that on the modules' word would have two sentences and no fact.
    """
    java = (IJ1SRC / "plugin" / "HyperStackConverter.java").read_text(
        encoding="utf-8").splitlines()
    assert java[228].strip() == "new StackWindow(imp2);", "convertStackToHS:229"
    assert java[310].strip() == "new StackWindow(imp2);", "convertHSToStack:311"
    # And the constructor those two reach: `previousWindow.close()` is the statement PyFiji
    # cannot make, at `ImageWindow.java:125`.
    window = (IJ1SRC / "gui" / "ImageWindow.java").read_text(encoding="utf-8").splitlines()
    assert window[124].strip() == "previousWindow.close();"
    assert window[106].strip() == "if (previousWindow!=null) {", "the replacing branch, :107"


def test_the_two_rows_land_in_different_buckets_and_the_cells_say_why():
    """The cell is the oracle, and the two rows' cells are not the same kind of thing.

    `Hyperstack to Stack`'s after-columns are `-` on both specimens — a *proof of silence* —
    and `Stack to Hyperstack...`'s carry exactly one term. Read off the committed file so that
    a reference re-measured tomorrow moves this test and not just the prose.
    """
    silent = _effects_row("Hyperstack to Stack")
    moving = _effects_row("Stack to Hyperstack...")
    # The header's 1-based `after_a`/`obs_a` are columns 10 and 11, `after_b`/`obs_b` 15 and
    # 16 — read off `command-effects.tsv`'s own first line rather than counted by eye.
    header = (WAYFINDER / "command-effects.tsv").read_text(
        encoding="utf-8").splitlines()[0].split("\t")
    a, obs_a = header.index("after_a"), header.index("obs_a")
    b, obs_b = header.index("after_b"), header.index("obs_b")
    assert silent[a] == "-" and silent[obs_a] == "-", "specimen a moved nothing"
    assert silent[b] == "-" and silent[obs_b] == "-", "specimen b moved nothing"
    assert silent[header.index("outcome")] == "OK", "and it did not throw either"
    assert moving[obs_a] == "undo=1>0" and moving[obs_b] == "undo=1>0", (
        "one term, the same one, on both specimens")

    executer.register_menu_rows()
    assert "Hyperstack to Stack" in hyper_stack_converter.MENU_ROWS
    assert "Stack to Hyperstack..." in hyper_stack_converter.MENU_GAPS
    assert executer.is_built(executer.COMMANDS["Hyperstack to Stack"][0],
                             "Hyperstack to Stack")
    assert not executer.is_built(executer.COMMANDS["Stack to Hyperstack..."][0],
                                 "Stack to Hyperstack...")


def test_the_undo_term_is_produced_by_the_swap_and_by_nothing_above_it():
    """`undo=1>0` has two possible authors and both are inside the replacement.

    `Undo.reset()` is called from `WindowManager.setCurrentWindow` and from
    `WindowManager.removeWindow`, and `convertStackToHS` reaches both only through
    `new StackWindow(imp2)`. Derived from the source by finding every call site in `ij/`, so
    a future ij1 that added a third would fail this rather than the prose.
    """
    sites = []
    for path in sorted(IJ1SRC.rglob("*.java")):
        for n, line in enumerate(path.read_text(encoding="utf-8",
                                                errors="replace").splitlines(), 1):
            if "Undo.reset()" in line:
                sites.append((path.name, n))
    assert ("WindowManager.java", 48) in sites, "inside setCurrentWindow"
    assert ("WindowManager.java", 431) in sites, "inside removeWindow"
    # And `HyperStackConverter` itself never calls it, so the row has no other way to move
    # the term its cell recorded.
    assert not [s for s in sites if s[0] == "HyperStackConverter.java"]


def test_the_refused_row_is_the_only_one_left_and_it_names_the_constructor():
    """~~*"No new name: `ij.gui.ImageWindow.close` goes from three rows to four"*~~ — #317
    cost the vocabulary nothing and [#501](https://github.com/aseeber/PyFiji/issues/501)
    charged it one ticket later, which is what that entry was being read for.

    That ticket built the close. Three of the four rows ran and this one did not, because what
    it waits on is the other twenty-four statements of `ImageWindow.java:107-131` — so the
    name it carries now is `ij.gui.ImageWindow's replacing constructor`, and the sentence must
    not mention the built method at all.

    The queue is asked rather than the module, because what matters is that the *survey*
    recognises the sentence — a refusal naming a mechanism outside `MECHANISM_NAMES` makes
    that pane red, which is #148's whole design.
    """
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import command_survey

    executer.register_menu_rows()
    assert not [label for label, sentence in executer.MECHANISM_GAPS.items()
                if "ImageWindow.close" in sentence]
    waiting = {label for label, sentence in executer.MECHANISM_GAPS.items()
               if "replacing constructor" in sentence}
    assert waiting == {"Stack to Hyperstack..."}
    named = command_survey.mechanism_named(
        hyper_stack_converter.WINDOW_REPLACEMENT_ABSENT)
    assert named == "ij.gui.ImageWindow's replacing constructor"


# ===========================================================================
# 2. The row that runs
# ===========================================================================

def test_the_guard_is_the_measured_click_and_it_reproduces_the_silence():
    """`:297-298` on a plain z-stack: two predicates read, nothing written.

    Both committed specimens are `1,17,1` and `1,16,1`, so this is the whole of what the
    reference measured for this row — and the assertion is that PyFiji changes *nothing*,
    which is the one thing a `-` cell can be wrong about.
    """
    imp = _plain_stack()
    WindowManager.set_current_image(imp)
    before = (imp.dimensions(), imp.open_as_hyperstack, imp.title,
              imp.planes.array.copy())
    IJ.logs.clear()
    hyper_stack_converter.HyperStackConverter().run("hstostack")
    assert imp.dimensions() == before[0]
    assert imp.open_as_hyperstack is before[1]
    assert imp.title == before[2]
    assert np.array_equal(imp.planes.array, before[3])
    assert IJ.logs == [], "no error, no message — the guard returns"


def test_the_composite_arm_is_built_whole_and_shows_a_new_image(monkeypatch):
    """`:300-314` — the arm where `new StackWindow(imp2)` is a plain show.

    `imp2` is fresh, so ij1's constructor takes its `previousWindow==null` branch and does what
    `ImagePlus.show` does. Everything the arm writes is asserted: the dimensions copied back,
    the colour model reverted to the default grey ramp, the hyperstack flag cleared, the
    overlay handed across and the source hidden.
    """
    shown = []
    monkeypatch.setattr(image_plus, "show_listener", lambda imp: shown.append(imp) or object())
    src = _hyperstack(c=3, z=2, t=1)
    composite_image.wrap(src)
    src.color_model = lut.Lut(np.repeat(np.arange(256, dtype=np.uint8)[:, None], 3, axis=1))
    WindowManager.set_current_image(src)

    hyper_stack_converter.HyperStackConverter().run("hstostack")
    out = shown[0]
    assert out is not src, "the composite arm builds a new ImagePlus"
    assert out.dimensions()[2:] == (3, 2, 1), ":304-305 copies c/z/t back"
    assert out.open_as_hyperstack is False, ":309"
    assert out.color_model.is_default, ":306-307's getDefaultColorModel"
    assert src.get_window() is None, ":314's hide()"


def test_the_replacing_arm_refuses_with_the_rows_own_sentence(monkeypatch):
    """A non-composite hyperstack that is on screen — `imp2 is imp`, and the window is live.

    One constant serves the class door and the row door, which is `gel_analyzer._refuse`'s
    contract kept without a helper: `tools/port_barrier.py` reads `def`s, so a helper would
    cost this method its raise.
    """
    monkeypatch.setattr(image_plus, "show_listener", lambda imp: object())
    src = _hyperstack(c=1, z=4, t=2)
    src.show()
    assert src.get_window() is not None and not src.composite
    WindowManager.set_current_image(src)
    with pytest.raises(NotTranscribed, match=r"replacing constructor"):
        hyper_stack_converter.HyperStackConverter().run("hstostack")
    assert (hyper_stack_converter.WINDOW_REPLACEMENT_ABSENT
            == executer.MECHANISM_GAPS["Stack to Hyperstack..."]), (
        "the arm and the row say one sentence, so they cannot drift apart")


def test_a_windowless_hyperstack_takes_neither_arm():
    """`:310`'s condition is `getWindow()!=null || imp!=imp2`, and both disjuncts can be false.

    A plain hyperstack nobody has shown gets `setOpenAsHyperStack(false)` and no window at
    all — so the method has a third outcome that is neither the refusal nor a show, and it is
    the one a headless caller reaches.
    """
    src = _hyperstack(c=1, z=4, t=2)
    src.open_as_hyperstack = True
    WindowManager.set_current_image(src)
    hyper_stack_converter.HyperStackConverter().run("hstostack")
    assert src.open_as_hyperstack is False
    assert src.get_window() is None


def test_the_recorded_script_does_something_the_click_does_not():
    """`toStack` sets the dimensions; `convertHSToStack`'s non-composite arm does not.

    `:236-237` writes `HyperStackConverter.toStack(imp);` into the Recorder, so the two doors
    onto this command disagree — which is why the public static is transcribed for an audience
    that is not a menu row.
    """
    clicked = _hyperstack(c=1, z=4, t=2)
    clicked.open_as_hyperstack = True
    WindowManager.set_current_image(clicked)
    hyper_stack_converter.HyperStackConverter().run("hstostack")
    assert clicked.dimensions()[2:] == (1, 4, 2), "the click leaves c/z/t alone"

    replayed = _hyperstack(c=1, z=4, t=2)
    replayed.open_as_hyperstack = True
    hyper_stack_converter.to_stack(replayed)
    assert replayed.dimensions()[2:] == (1, 8, 1), ":102 flattens them"


def test_the_new_argument_is_not_a_row_and_refuses_by_name():
    """`arg="new"` runs a **macro** out of the jar, and no props entry sends a click here.

    Both hyperstack-maker rows carry `ij.plugin.HyperStackMaker` with an empty argument, so
    this is a third door onto `ij1/hyper_stack_maker.py` open only to a script.
    """
    props = (pathlib.Path(__file__).resolve().parent.parent
             / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'HyperStackConverter("new")' not in props
    assert props.count("ij.plugin.HyperStackConverter") == 2
    with pytest.raises(NotTranscribed, match=r"ij\.macro\.Interpreter"):
        hyper_stack_converter.HyperStackConverter().run("new")


# ===========================================================================
# 3. The reducer: transcribed whole, refused on the layout
# ===========================================================================

@pytest.mark.parametrize("name,measure", [
    ("zero", lambda text, font=None: 0),
    ("crude", _crude),
    ("wide", lambda text, font=None: 12 * len(text)),
])
def test_the_reduce_dialog_refuses_under_every_measurer(monkeypatch, name, measure):
    """`tests/test_profiler.py`'s bar: three measurers, one verdict.

    The dialog has no `addNumericField`, `addStringField` or `addChoice`, so it has no
    single-column cell and both of `GridBagLayout`'s columns stay 0 px wide while every cell
    spans two. Under the zero-width measurer what overflows is the **insets** alone, which is
    why the verdict is measurer-independent rather than a fact about strings.
    """
    monkeypatch.setattr(generic_dialog, "measurer", lambda: measure)
    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: None)
    reducer = hyper_stack_reducer.HyperStackReducer(_hyperstack())
    reducer.image_size = 0.03
    with pytest.raises(NotTranscribed, match="column-growth pass") as raised:
        reducer.show_dialog()
    need, have = (int(n) for n in re.findall(r"(\d+)px", str(raised.value)))
    assert have == 0, "both columns are zero-width whatever the measurer says"
    assert need > 0, f"{name}: the spanning cell always wants more than nothing"


def test_no_row_anywhere_is_filed_under_the_column_growth_pass_any_more():
    """~~The reducer row refuses by a mechanism the survey recognises.~~

    **The set this test used to pin is empty**, and
    [#502](https://github.com/aseeber/PyFiji/issues/502) emptied it by measurement rather
    than by building anything: `GenericDialog.showDialog` returns at `:1509-1512` before
    `pack()`, so under the options string `tools/command_effects.js` drives every row with,
    **ij1 lays out none of the seven dialogs that entry named**. Four of the seven now run,
    two are `an unbuilt arm`, and `Roi Defaults...` moved to `Toolbar.repaintTool`, which is
    the wall its own listener hits three statements in — **and
    [#539](https://github.com/aseeber/PyFiji/issues/539) built that, so five of the seven now
    run** and the two `an unbuilt arm` rows are the whole remainder. The row that moved is
    therefore the clearest evidence this test's correction was right: it stood on this raise,
    refused by a *different* name, had that name paid, and runs with the raise still in front
    of a click.

    Kept in this file and renamed rather than deleted, because this is where the seven were
    enumerated and a reader arriving at #378's and #317's arithmetic needs the correction in
    front of it. The set is asserted empty *and* the name is asserted gone, which are two
    different failures: a sentence re-acquiring the phrase, and the vocabulary re-acquiring
    the entry.
    """
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import command_survey

    executer.register_menu_rows()
    waiting = {label for label, sentence in executer.MECHANISM_GAPS.items()
               if "column-growth pass" in sentence}
    assert waiting == set(), (
        "a row is filed under a layout pass again; #502 measured that the macro arm never "
        "reaches one")
    assert "GridBagLayout's column-growth pass" not in {
        name for name, _pattern in command_survey.MECHANISM_NAMES}


def test_the_reducer_row_runs_and_its_class_owns_the_row_tables():
    """`MENU_ROWS` and `MENU_COMMAND`, and **no** `MENU_GAPS` — the inverse of what this
    module declared until #502.

    The point of asserting it here is still the pair, read the other way: the class is
    transcribed whole *and* the dialog it builds cannot be laid out, and the row runs anyway,
    because the dialog is below the guard the reference stopped at. That is the one
    combination `command_survey` cannot infer from either half.

    `BUILT_LABELS` is deliberately absent: `executer.is_built` answers `True` for a
    single-label module without one, so the row classifies as `runs`. The test asserts the
    classification rather than the absence, because the absence is the mechanism and the
    classification is the claim.
    """
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import command_survey

    executer.register_menu_rows()
    assert hyper_stack_reducer.MENU_ROWS == {"Reduce Dimensionality...": ""}
    assert hyper_stack_reducer.MENU_COMMAND is hyper_stack_reducer.HyperStackReducer
    assert not hasattr(hyper_stack_reducer, "MENU_GAPS")
    assert "Reduce Dimensionality..." not in executer.MECHANISM_GAPS
    assert command_survey.is_built(hyper_stack_reducer.HyperStackReducer,
                                   "Reduce Dimensionality...")


def test_the_guard_reproduces_the_cell_through_the_row_a_click_reaches():
    """`:32-35` on a plain z-stack: `Reducer: HyperStack required`, to the log line, the
    abort, and through `executer.run` rather than past it.

    `command-effects.tsv:211` is `THREW` on both specimens with this message on each, and
    all three of its terms are checked: the log line, the `Macro canceled` the cell records,
    and `macro.aborted()`, which is PyFiji's half of the throw — `IJ.error` with a non-null
    title calls `Macro.abort()` and `ij1/macro.py` sets the flag where ij1 throws.

    **Driven through `executer.run` since #502**, which is #150's landing rule and the thing
    the old version of this test could not do: the row was a `MENU_GAPS` entry, so the
    registry refused above the guard and the class had to be instantiated by hand. What that
    hid is exactly what the ticket found — the guard is *above* `showDialog`, so the door the
    registry was closing was never the one the cell went through.

    `wins=Results>Results|Log` is the one term of the cell left unasserted and it is
    unreproducible rather than unchecked: `IJ.error` appends to `IJ.logs` and PyFiji has no
    Log *window*, which `ui/main_window.py:881-885` says in as many words.
    """
    row = _effects_row("Reduce Dimensionality...")
    assert row[7] == "THREW" and "Reducer: HyperStack required" in row[10]
    assert "threw=java.lang.RuntimeException: Macro canceled" in row[10]
    executer.register_menu_rows()
    for which in ("a", "b"):
        imp = _plain_stack()
        WindowManager.set_current_image(imp)
        IJ.logs.clear()
        macro.reset_abort()
        threading.current_thread().name = "Run$_test_hyperstack_rows"
        macro.set_options("path=x.tif", threading.current_thread())
        try:
            executer.run("Reduce Dimensionality...")
        finally:
            macro.set_options(None, threading.current_thread())
        assert IJ.logs == ["<<error>> Reducer: HyperStack required"], which
        assert macro.aborted() is True, which


def test_the_guard_is_and_and_not_or(monkeypatch):
    """A single-slice multi-channel image is **not** a hyperstack and gets through.

    `!isHyperStack() && getNChannels()==1` admits `3,1,1`, which the row's own name excludes.
    Read from the source; no committed cell is that shape.
    """
    monkeypatch.setattr(generic_dialog, "measurer", lambda: _crude)
    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: None)
    imp = ImagePlus("c3", np.arange(3 * 4 * 4, dtype=np.uint8).reshape(1, 1, 3, 4, 4), GRAY8)
    imp.set_dimensions(3, 1, 1)
    assert not imp.is_hyperstack() and imp.n_channels == 3
    WindowManager.set_current_image(imp)
    IJ.logs.clear()
    with pytest.raises(NotTranscribed, match="column-growth pass"):
        hyper_stack_reducer.HyperStackReducer().run("")
    assert IJ.logs == [], "past the guard, so the dialog is what stopped it"


def test_reduce_copies_the_axes_it_keeps_and_the_current_position_for_the_rest():
    """`if (channels==1) c = c1;` and its two siblings — the whole algorithm.

    A destination with one slice does not mean *slice 1*, it means *the slice the source is
    showing*. Asserted at a position that is neither, so a transcription that read `1` would
    copy different planes.
    """
    src = _hyperstack(c=3, z=4, t=2)
    src.set_position(2, 3, 2)
    reducer = hyper_stack_reducer.HyperStackReducer(src)
    dst = src.create_hyper_stack("r", 3, 1, 1, src.bit_depth())
    reducer.reduce(dst)
    volume = src.planes.array
    for c in range(3):
        assert np.array_equal(dst.planes.array[0, 0, c], volume[1, 2, c]), (
            "channel kept, z and t pinned to the source's 3 and 2")
    assert src.position == (2, 3, 2), ":127 puts the source back"
    assert dst.position == (1, 1, 1), ":129"


def test_reduce_keeping_everything_is_the_identity_on_the_pixels():
    """Every slot visited exactly once, which is what makes ADR 0007's fork unobservable.

    `image_plus.create_hyper_stack` allocates zeroed planes where ij1 leaves nulls, so
    `HyperStackReducer.java:112-115` takes `insert` here and `setPixels` there. The zeros
    cannot survive, and this is the assertion that says so.
    """
    src = _hyperstack(c=3, z=4, t=2)
    reducer = hyper_stack_reducer.HyperStackReducer(src)
    dst = src.create_hyper_stack("r2", 3, 4, 2, src.bit_depth())
    assert not dst.planes.array.any(), "every plane starts zeroed"
    reducer.reduce(dst)
    assert np.array_equal(dst.planes.array, src.planes.array)


def test_the_overlay_ladder_has_seven_arms_and_a_fall_through():
    """`reduce(Overlay)`'s `:142-156` enumerates every case except all-three-kept.

    The eighth outcome is the duplicate returned uncropped, which is a fall-through rather
    than an arm — so an overlay survives a reduction that reduces nothing.
    """
    java = (IJ1SRC / "plugin" / "HyperStackReducer.java").read_text(encoding="utf-8")
    body = java.split("private Overlay reduce(Overlay overlay)")[1].split("\n    \n")[0]
    assert body.count("overlay2.crop(") == 7
    assert "return overlay2;" in body


def test_the_mb_label_rounds_the_way_java_does():
    """`(int)Math.round(...)` is not Python's `round`, and 0.5 MB is reachable.

    Java rounds half **up** where Python rounds half to even, so two 512x512 8-bit planes read
    `1MB` in ij1 and would have read `0MB` from the obvious spelling.
    """
    reducer = hyper_stack_reducer.HyperStackReducer(_hyperstack())
    reducer.channels2, reducer.slices2, reducer.frames2 = 2, 1, 1
    reducer.image_size = 512 * 512 / (1024.0 * 1024.0)       # 0.25 MB a plane
    assert reducer.get_new_dimensions() == "2x1x1 (1MB)"
    assert round(0.5) == 0, "Python's, for contrast — the reason the helper exists"


def test_bytes_per_pixel_is_not_the_bit_depth_over_eight():
    """RGB is 24 bits and four bytes (`ImagePlus.java:1401-1407`)."""
    rgb = ImagePlus("rgb", np.zeros((1, 1, 1, 4, 4), dtype=np.uint32), COLOR_RGB)
    assert rgb.bit_depth() == 24 and rgb.bytes_per_pixel() == 4
    assert _plain_stack().bytes_per_pixel() == 1
    sixteen = ImagePlus.from_array("s16", np.zeros((2, 4, 4), dtype=np.uint16))
    assert sixteen.bytes_per_pixel() == 2


# ===========================================================================
# 4. The four callers were never waiting on the reducer
# ===========================================================================

def test_the_splitters_arm_moved_two_tickets_after_the_reducer_landed():
    """The class arrived with #317 and the arm arrived with #374, and the gap is the finding.

    **This test asserted the opposite until
    [#374](https://github.com/aseeber/PyFiji/issues/374)** — that the arm *still refused* — and
    it was right about the refusal and wrong about its width. `:89`'s three-argument `IJ.run`
    sits under `:88`'s guard, `imp.isComposite() && getMode()==IJ.GRAYSCALE`, so an ordinary
    two-channel hyperstack never reaches the call ij1 cannot make. A raise at the top of the
    arm answered `NotTranscribed` for images whose split needs nothing that is missing, and
    `MontageMaker.makeHyperstackMontage` is the caller that found it.

    So the split now runs and the sentence is asserted where ij1 makes the call.
    """
    assert hasattr(hyper_stack_reducer, "HyperStackReducer")
    imp = ImagePlus("c2", np.zeros((1, 1, 2, 4, 4), dtype=np.uint8), GRAY8)
    imp.set_dimensions(2, 1, 1)
    channels = channel_splitter.split(imp)
    assert [c.title for c in channels] == ["C1-c2", "C2-c2"], (
        '`"C"+c+"-"+imp.getTitle()`, ChannelSplitter.java:82')
    assert [(c.n_channels, c.n_slices, c.n_frames) for c in channels] == [(1, 1, 1)] * 2, (
        "`:85`'s setDimensions(1, slices, frames), and both are 1 here")


def test_the_splitters_grays_call_still_refuses_where_ij1_makes_it():
    """The other half of #374's narrowing: the guard's own arm is still the wall.

    A `CompositeImage` in `GRAYSCALE` mode is the one input `:88` lets through to `:89`, and
    the sentence names the door rather than the class above it — which is what #317 corrected
    and #374 did not have to correct again.
    """
    imp = ImagePlus("c2", np.zeros((1, 1, 2, 4, 4), dtype=np.uint8), GRAY8)
    imp.set_dimensions(2, 1, 1)
    composite = composite_image.wrap(imp, composite_image.GRAYSCALE)
    with pytest.raises(NotTranscribed, match=r"IJ\.run\(ImagePlus") as raised:
        channel_splitter.split(composite)
    message = str(raised.value)
    assert "HyperStackReducer" not in message or "hyper_stack_reducer" in message, (
        "if the old name appears at all it is to say the class is here now")


def test_the_empty_stack_the_splitter_needs_is_the_one_this_ticket_built():
    """`ChannelSplitter.java:80-83` and `ImagePlus.java:2671-2681` are the same three lines.

    So the second candidate wall came down with `create_hyper_stack`, and what is left in
    `split` is one call. Asserted from the source, since the claim is that two methods of two
    classes do the same thing.
    """
    splitter = (IJ1SRC / "plugin" / "ChannelSplitter.java").read_text(encoding="utf-8")
    plus = (IJ1SRC / "ImagePlus.java").read_text(encoding="utf-8")
    shape = "// create empty stack"
    assert shape in splitter and shape in plus
    assert "can't create ImagePlus will null 1st image" in splitter
    assert "can't create ImagePlus will null 1st image" in plus
    # And PyFiji's answer to it allocates rather than nulling, which is the recorded
    # divergence: every plane readable, no shared array.
    made = _hyperstack(c=2, z=3, t=1).create_hyper_stack("e", 2, 3, 1, 8)
    assert made.stack_size() == 6 and not made.planes.array.any()
    assert made.open_as_hyperstack is True


def test_every_module_that_named_the_reducer_now_names_what_it_waits_on():
    """Four modules, one corrected sentence, and none of them still says the class is absent.

    `tools/claim_audit.py` catches a sentence that has gone false; this asserts the *direction*
    of the correction, which the tool cannot see — each of the four names the door rather than
    the class it could see furthest.
    """
    root = pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"
    for name in ("channel_splitter", "filters3d", "binner", "channel_arranger"):
        text = (root / f"{name}.py").read_text(encoding="utf-8")
        assert "no file of this tree holds any part of that class" not in text.lower()
        assert "SPLIT_GREYS_ABSENT" in text, f"{name} points at the corrected sentence"
    assert "IJ.run(ImagePlus, String, String)" in channel_splitter.SPLIT_GREYS_ABSENT
    assert "ChannelSplitter.split:89" in channel_splitter.SPLIT_GREYS_ABSENT


def test_the_macro_forks_arm_is_one_neither_specimen_can_reach():
    """`macro-fork.tsv:209`'s checkbox lives inside `if (rgb)`, and both specimens are not RGB.

    So the table's *one arm of two* is a fork that neither recorded run drew a widget for. The
    site is argument-dependent and on these two arguments there is no fork at all.
    """
    java = (IJ1SRC / "plugin" / "HyperStackConverter.java").read_text(
        encoding="utf-8").splitlines()
    assert java[180].strip() == "if (rgb) {", ":181 guards the checkbox"
    assert "addCheckbox" in java[182], ":183 is the fork site macro-fork.tsv names"
    fork = [line for line in (WAYFINDER / "macro-fork.tsv").read_text(
        encoding="utf-8").splitlines() if line.startswith("Stack to Hyperstack...\t")][0]
    assert "arg:checkbox@HyperStackConverter.convertStackToHS:183" in fork
    cell = _effects_row("Stack to Hyperstack...")
    assert "8bit" in cell[6] and "16bit" in cell[11], "neither specimen is 24-bit"


def test_the_class_spans_this_module_cites_are_the_files_real_ones():
    """`grep -n "^}"` on each file, which #316 made a rule after two wrong ranges landed."""
    for name, closes in (("HyperStackConverter", 324), ("HyperStackReducer", 198)):
        lines = (IJ1SRC / "plugin" / f"{name}.java").read_text(
            encoding="utf-8").splitlines()
        assert lines[closes - 1] == "}", f"{name}.java closes at :{closes}"
