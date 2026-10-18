"""[#317](https://github.com/aseeber/PyFiji/issues/317) and
[#580](https://github.com/aseeber/PyFiji/issues/580) — `Image ▸ Hyperstacks`' last three rows.

`docs/wayfinder/hyperstack-rows.md` is the reading; this file is the evidence. Three rows, two
ij1 classes (`ij.plugin.HyperStackConverter`, `ij.plugin.HyperStackReducer`), one verdict each,
and every assertion here is against a committed cell or against the decompiled source — **no
Fiji was launched**, by either ticket.

The three claims worth stating at the top, because they are what the two tickets turned on:

1. **Both converter rows end at the same statement and landed on opposite sides.**
   `new StackWindow(imp2)` over a live window is `:229` and `:311`, and the rows differed only
   in what their cells can see: `command-effects.tsv:209` moves `undo=1>0`, which nothing above
   the swap produces, and `:210` moves nothing at all, which is the guard at `:297-298`.
2. ~~**`ij.plugin.HyperStackReducer` is transcribed whole and its row still refuses**, on
   `generic_dialog.arrange_grid`~~ — **the class is transcribed whole, the dialog still
   cannot be laid out under any of the three measurers, and the row runs**, because
   `run:32-34` returns above `showDialog:44` on both committed specimens.
   [#502](https://github.com/aseeber/PyFiji/issues/502) separated the two halves of that
   sentence, and the layout assertion is unchanged — what moved is which of the two is a
   fact about the row.
3. **#580 built `ImageWindow.java:107-131` and the two rows collapsed into one bucket.**
   §5 below is that ticket's evidence: the committed cell on both specimens, the four
   behaviours of the replacing constructor, the two statements of it this port has no caller
   for, and `shuffle`'s six orderings against ij1's own index arithmetic.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import numpy as np
import pytest

from pyfiji.ij1 import (channel_splitter, composite_image, executer, generic_dialog,
                        hyper_stack_converter, hyper_stack_reducer, image_plus, lut,
                        macro, roi as roi_module, undo as undo_module)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.undo import Undo
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import main_window

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
IJ1SRC = (pathlib.Path(__file__).resolve().parent.parent
          / "build" / "ij1src" / "ImageJ-1.54p" / "ij")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))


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


def test_the_two_rows_cells_are_not_the_same_kind_of_thing_and_both_rows_now_run():
    """The cell is the oracle, and the two rows' cells are not the same kind of thing.

    `Hyperstack to Stack`'s after-columns are `-` on both specimens — a *proof of silence* —
    and `Stack to Hyperstack...`'s carry exactly one term. Read off the committed file so that
    a reference re-measured tomorrow moves this test and not just the prose.

    **The two landed in different buckets for 263 tickets and one statement freed both**, so
    the last block asserts the collapse: `MENU_GAPS` is gone, not emptied, and both labels
    are in `MENU_ROWS` at the argument their props entries carry.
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
    assert hyper_stack_converter.MENU_ROWS == {
        "Stack to Hyperstack...": "stacktohs", "Hyperstack to Stack": "hstostack"}
    assert not hasattr(hyper_stack_converter, "MENU_GAPS"), (
        "an empty gap table is a module claiming it still owes something")
    for label in ("Hyperstack to Stack", "Stack to Hyperstack..."):
        assert executer.is_built(executer.COMMANDS[label][0], label)
        assert label not in executer.MECHANISM_GAPS


def test_the_undo_term_is_produced_by_the_swap_and_by_nothing_above_it():
    """`undo=1>0` has two possible authors and both are inside the replacement.

    `Undo.reset()` is called from `WindowManager.setCurrentWindow` and from
    `WindowManager.removeWindow`, and `convertStackToHS` reaches both only through
    `new StackWindow(imp2)`. Derived from the source by finding every call site in `ij/`, so
    a future ij1 that added a third would fail this rather than the prose.

    **The module's own constant is what is checked**, not two literals typed here:
    `hyper_stack_converter.UNDO_RESET_SITES` is where #580 put the pair when
    `WINDOW_REPLACEMENT_ABSENT` — which had carried them in English — was deleted. A
    refusal sentence is read by nothing, so the half of it that was a *measurement* had to
    outlive it somewhere a test could reach.
    """
    sites = []
    for path in sorted(IJ1SRC.rglob("*.java")):
        for n, line in enumerate(path.read_text(encoding="utf-8",
                                                errors="replace").splitlines(), 1):
            if "Undo.reset()" in line:
                sites.append((path.name, n))
    for site in hyper_stack_converter.UNDO_RESET_SITES:
        assert site in sites, f"{site} is where ij1 empties the slot"
    assert hyper_stack_converter.UNDO_RESET_SITES == (
        ("WindowManager.java", 48), ("WindowManager.java", 431)), (
        "setCurrentWindow and removeWindow -- :48 is reached twice, through :104's "
        "addWindow and :131's setCurrentWindow, and :431 through the close")
    # And `HyperStackConverter` itself never calls it, so the row has no other way to move
    # the term its cell recorded.
    assert not [s for s in sites if s[0] == "HyperStackConverter.java"]


def test_the_mechanism_name_retired_with_one_label_to_its_whole_life():
    """~~*"No new name: `ij.gui.ImageWindow.close` goes from three rows to four"*~~ — #317
    cost the vocabulary nothing, [#501](https://github.com/aseeber/PyFiji/issues/501) charged
    it one ticket later, and [#580](https://github.com/aseeber/PyFiji/issues/580) gave it
    straight back.

    `ij.gui.ImageWindow's replacing constructor` is the **shortest-lived entry**
    `MECHANISM_NAMES` has had: one label, and the two tickets either side of it are the
    sibling mechanism landing and the row it did not free being noticed. So this test asserts
    the *absence* in three places at once, because a retired entry can be left behind in any
    of them — the vocabulary, a live refusal sentence, and the module constant that carried
    it.

    The queue is asked rather than the module for #148's reason: a refusal naming a mechanism
    outside `MECHANISM_NAMES` makes that pane red, and an entry no refusal names makes it red
    the other way (`command_survey`'s own unmatched-entry clause).
    """
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import command_survey

    executer.register_menu_rows()
    assert not [label for label, sentence in executer.MECHANISM_GAPS.items()
                if "ImageWindow.close" in sentence]
    assert not [label for label, sentence in executer.MECHANISM_GAPS.items()
                if "replacing constructor" in sentence]
    assert "ij.gui.ImageWindow's replacing constructor" not in {
        name for name, _pattern in command_survey.MECHANISM_NAMES}
    assert not hasattr(hyper_stack_converter, "WINDOW_REPLACEMENT_ABSENT"), (
        "the constant was deleted rather than kept struck -- dead vocabulary, which is "
        "`ij1/image_info.py`'s rule and what keeps claim_audit's residue honest")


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


def test_the_replacing_arm_of_the_row_that_ran_replaces_a_live_window(app):
    """A non-composite hyperstack that is on screen — `imp2 is imp`, and the window is live.

    **This is the arm whose refusal was invisible to its own row's cell.**
    `command-effects.tsv:210` is `-` on both specimens because `:297-298` turns a plain
    z-stack away, so `Hyperstack to Stack` ran from #317 with a `NotTranscribed` three
    statements below the guard — and nothing in this repo could have said so, which is what
    `ij1/channel_splitter.py`'s rule names. It is asserted here through the Qt window rather
    than through a stub listener, because a stub returns an object with no
    `replace_previous_window` on it and would pass whatever `:311` did.

    `:311` is `new StackWindow(imp2)` and **not** `imp2.show()`: for `imp2 is imp` with a
    live window `show()` returns at `ImagePlus.java:493` and nothing happens at all, which is
    the divergence a port reaching for the nearest-looking method would ship silently.
    """
    win = _fresh()
    src = _hyperstack(c=1, z=4, t=2)
    src.open_as_hyperstack = True
    first = win.open_image(src, show=False)
    assert src.get_window() is first and not src.composite
    WindowManager.set_current_image(src)

    hyper_stack_converter.HyperStackConverter().run("hstostack")
    assert src.open_as_hyperstack is False, ":309"
    assert src.get_window() is not first, ":311 built a second window"
    assert first.closed is True, "ImageWindow.java:125 closed the first"
    assert WindowManager.current_image is src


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


# ===========================================================================
# 5. #580: the replacing constructor, and the row whose cell could see it
# ===========================================================================

#: The one-pixel edit `command_effects.js:2224-2227` makes on each specimen, as the cell's
#: own `edit=0,1:18>19` and `edit=0,1:61013>61014` terms state it.
_SPECIMEN_EDIT = {"a": (18, 19), "b": (61013, 61014)}


def _cell_specimen(name):
    """ADR 0014's specimen with every precondition `command-effects.tsv:209` states.

    `img=…:…bit slice=1 roi=32,32,16,16 ovl=1:4,4,8,8 thr=… undo=FILTER edit=… chg=1`.

    **Built off `command_survey.specimen_planes` and not off a second formula**, which is
    this helper's whole argument: that function is `command_effects.js:1097-1129` in numpy,
    it returns the slice **labels** and the display range as well as the pixels, and its own
    output is already graded against the four digests Fiji recorded
    (`tests/test_bat_cochlea_volume.py`'s `d3ad2131`/`b59b3f49` and `95e1f19c`/`e223743b`).
    A specimen hand-built from the pixels alone comes out `img.labels`-wrong on both
    specimens and nothing but the cell would say so — the labels are `A1..A17` and `B1..B16`
    because `reset()` saves the stack as a TIFF and reopens it.

    What this does **not** use is `command_survey.precondition` itself, which builds the same
    state and installs a `_Window` stand-in for `image_plus.show_listener`. This row needs
    the Qt window, because the mechanism under test is the one that replaces it.
    """
    import command_survey as cs
    from pyfiji.ij1.image_processor import NO_LUT_UPDATE

    planes, labels, display_range = cs.specimen_planes(name)
    n, h, w = planes.shape
    imp = ImagePlus("s.tif", planes.reshape(1, n, 1, h, w).copy(),
                    GRAY8 if name == "a" else GRAY16)
    imp.slice_labels = list(labels)
    if display_range is not None:
        # `:1128`'s `setDisplayRange(60000, 65535)`, which `FileSaver` writes into the
        # header and the reopen brings back. B's alone; A keeps `ByteProcessor`'s 0..255.
        imp.set_display_range(*display_range)
    imp.roi = roi_module.Roi(32, 32, 16, 16)                       # :1281
    # `:1282-1284`'s `new Overlay()` with one ROI in it. ADR 0007 §6: PyFiji's overlay is a
    # plain list of `Roi`, so there is no class to construct.
    imp.set_overlay([roi_module.Roi(4, 4, 8, 8)])
    imp.set_threshold(*((51, 199) if name == "a" else (61259, 62009)),
                      NO_LUT_UPDATE)                               # :1328
    # `:2227-2229` — one pixel moved so that `undo=FILTER` has something behind it. The
    # cell's own `edit=0,1:18>19` / `edit=0,1:61013>61014` term names both values, so the
    # assertion is what makes this a transcription rather than an increment.
    was, now = _SPECIMEN_EDIT[name]
    plane = imp.plane()
    assert int(plane[1, 0]) == was, "the cell's `edit=0,1:…` names the value it moved"
    plane[1, 0] = now
    imp.changes = True                                             # the cell's `chg=1`
    return imp


def _fresh():
    """A `MainWindow` over an empty `WindowManager`, an empty undo slot and **one** listener.

    Three resets, and the third is the one that was learned by being bitten.

    `command_survey.precondition` clears the manager and the undo slot, and this file's Qt
    tests need the same floor: the manager is process-global, `conftest` does not clear it,
    and the terms this row's cell carries — `nimg`, `titles`, `front` — are exactly the ones
    another test's leftovers move.

    **The `show_image` connection is process-global too, and every live `MainWindow` holds
    one** (`ui/main_window.py:305`). `image_plus.show_listener` is a single slot, so only
    the newest window's `_show_image` is *called* — but the emit it makes reaches every
    connected `_open_shown_image`, so with two windows alive one `new StackWindow(imp)`
    builds **two**, and the second re-assigns `imp.win` after the first has already done the
    replacement. That is invisible on every assertion in this file except the lock control,
    which asserts an image coming out of its own replacement with no window: the second
    build quietly gives it one back. Reproduced by running `tests/test_menus.py` first,
    whose `built_window` leaves a `MainWindow` alive; the hazard is older than this ticket
    and belongs to whatever eventually gives `Marshal` a per-window identity.
    """
    import warnings

    from pyfiji.ui.command_thread import marshal

    WindowManager.reset()
    Undo.reset()
    # PySide6 **warns** rather than raising when a signal with no receivers is
    # disconnected — `libpyside: Failed to disconnect (None)` — so the filter is what makes
    # the first call in a session quiet, and the `except` is for a binding that raises.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        try:
            marshal().show_image.disconnect()
        except (RuntimeError, TypeError):        # nothing was connected
            pass
    return main_window.MainWindow()


def _after(name):
    """This row's **whole** post-state for one specimen, as a `key -> value` dict.

    Off `command-effects.<name>.tsv`'s `after_all` and not off `command-effects.tsv`, whose
    `after_a` column is the *diff* — `undo=0`, one key. The merged file is what says the row
    moved one term; the per-specimen file is what says the other twenty did not, and this
    test needs both.

    Split on `"; "` and not on `";"`, because `img.ovl=1;0:4,4,8,8` has a bare semicolon in
    its value — `command_survey.cell_keys` is where that reading lives.
    """
    lines = (WAYFINDER / f"command-effects.{name}.tsv").read_text(
        encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    row = [line.split("\t") for line in lines
           if line.startswith("Stack to Hyperstack...\t")][0]
    column = row[header.index("after_all")]
    return {k.strip(): v.strip() for k, v in
            (p.split("=", 1) for p in column.split("; ") if "=" in p)}


def _drive(slices=17, channels=1, frames=1, display="Color"):
    """The row at `recorded-macros.tsv:76-77`'s own option string."""
    executer.register_menu_rows()
    executer.run_with_options(
        "Stack to Hyperstack...",
        f"order=xyczt(default) channels={channels} slices={slices} "
        f"frames={frames} display={display}")


@pytest.mark.parametrize("name", ["a", "b"])
def test_the_running_fijis_own_cell_comes_back_out_of_this_port(app, name):
    """**The headline.** `command-effects.tsv:209` on both specimens, driven through
    `executer.run_with_options` with the macro string `recorded-macros.tsv:76-77` recorded.

    `obs` is `undo=1>0` and nothing else, so the assertion has two halves and the second is
    the larger one: the undo slot empties, and **twenty other terms do not move**. Three of
    them are the replacing constructor's own behaviours rather than incidental state —
    `img.chg=1` is `:123-126`'s save and restore (a modified image whose old window closes
    must not lose its flag, and must not prompt), `img.lock=0` is `:127-128` releasing what
    `:122` took, and `titles=second|s.tif` is the list `previousWindow.close()` takes the
    image out of and `:131` puts it back into.

    `img.win` and `img.mag` are the two terms this test does not assert, and the reason is
    older than this row by five hundred tickets: the reference's window carries AWT's
    42,8,8,8 frame and `ui/image_window.py`'s is frameless. `ij1/image_window.py`'s own
    docstring is where that divergence lives.
    """
    import command_survey as cs

    want = _after(name)
    win = _fresh()
    other = ImagePlus("second", np.zeros((4, 4), np.uint8))
    win.open_image(other, show=False)
    imp = _cell_specimen(name)
    first = win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    Undo.setup(undo_module.FILTER, imp)
    assert Undo.what == undo_module.FILTER, "the cell's `undo=FILTER` precondition"

    _drive(slices=17 if name == "a" else 16)

    assert str(Undo.what) == want["undo"] == "0", "the one term the cell moved"
    assert imp.get_window() is not first, "a second window, and the first is gone"
    assert first.closed is True
    assert [i.title for i in WindowManager.images] == want["titles"].split("|")
    assert WindowManager.current_image is imp
    assert imp.title == want["front"] == want["img.title"]
    assert str(len(WindowManager.images)) == want["nimg"]

    w, h, n_c, n_z, n_t = imp.dimensions()
    assert (str(w), str(h)) == (want["img.w"], want["img.h"])
    assert str(imp.bit_depth()) == want["img.bd"]
    assert str(imp.stack_size()) == want["img.n"]
    assert f"{n_c},{n_z},{n_t}" == want["img.dims"]
    assert str(imp.current_slice) == want["img.slice"]
    assert ",".join(str(v) for v in imp.position) == want["img.pos"]
    assert ("1" if imp.changes else "0") == want["img.chg"] == "1", ":123-126"
    assert ("1" if imp.locked else "0") == want["img.lock"] == "0", ":127-128"
    assert cs.stack_digest(imp) == want["img.px"]
    assert cs.labels_digest(imp) == want["img.labels"]
    assert cs.roi_string(imp.roi) == want["img.roi"]
    assert cs.overlay_string(imp) == want["img.ovl"]
    lo, hi = imp.display_range()
    assert (cs.js_number(lo), cs.js_number(hi)) == (want["img.dmin"], want["img.dmax"])
    assert (f"{cs.js_number(imp.min_threshold)}-{cs.js_number(imp.max_threshold)}"
            == want["img.thr"])
    assert cs.cal_string(imp.calibration) == want["img.cal"]
    assert cs.lut_string(imp) == want["img.lut"]
    assert cs.prop_string(imp) == want["img.prop"]


def test_the_cell_is_a_hyperstack_afterwards_and_its_window_is_the_same_size(app):
    """`:224` sets `openAsHyperStack` before the window is built and `:130` sets it again
    after the old one is destroyed — **two writes of the same value**, and the second is
    ij1 defending a field against whatever `previousWindow.close()` does on the way through.
    Here `:122`'s lock already stops `flush()` touching anything, so the restore is a fixed
    point; asserted as one, because a reader who found the statement gone would have to
    re-derive why it was safe to drop.

    The visible consequence is in `img.win`, which this row's cell records as **unchanged**:
    a `1,17,1` hyperstack and a 17-slice plain stack both get one scrollbar labelled `t`
    (`image_window.scrollbar_axes`' demotion gauntlet, #52), so the frame is the same height
    either way. That is why the cell shows no window change over a conversion that changes
    what the image *is*.
    """
    from pyfiji.ij1 import image_window as iw

    win = _fresh()
    imp = _cell_specimen("a")
    first = win.open_image(imp, show=False)
    before = (first.bounds(), [s.icon.type for s in first.selectors])
    WindowManager.set_current_image(imp)
    _drive()

    assert imp.open_as_hyperstack is True, ":224 and :130"
    second = imp.get_window()
    assert (second.bounds(), [s.icon.type for s in second.selectors]) == before
    assert iw.scrollbar_axes(17, 1, 17, 1, True, False) == (("z", "t", 17),)


def test_the_replacing_constructor_takes_the_outgoing_windows_location(app):
    """`:112-113`, which is the behaviour a user sees and no committed cell of this row can.

    The window is moved somewhere it would never land by itself and the replacement has to
    follow it. `:109`'s `setLocationAndSize(false)` — the `newCanvas` arm, which this port
    takes in `__init__` — would put the new window wherever the fit decides, so this is the
    one statement separating *the hyperstack appears where the stack was* from *the
    hyperstack appears somewhere else*.
    """
    win = _fresh()
    imp = _cell_specimen("a")
    first = win.open_image(imp, show=False)
    first.set_location(1564, 137)
    assert first.bounds()[:2] == (1564, 137)
    WindowManager.set_current_image(imp)
    _drive()
    assert imp.get_window().bounds()[:2] == (1564, 137)


def test_a_changed_image_does_not_prompt_while_its_old_window_closes(app, monkeypatch):
    """`:123-126` — the fourth behaviour, asserted by **watching for the prompt**.

    `ImageWindow.close` reaches `image_window.prompts_before_closing` on the way out and
    `imp.changes` is the first thing that predicate reads, so an image a filter has modified
    would put a *"Save changes?"* dialog on screen in the middle of a conversion. The
    committed cell's `img.chg=1` says the flag came back; what this adds is that the
    predicate was `False` **at the moment it was asked**, which an end state cannot show.
    """
    from pyfiji.ij1 import image_window as iw

    prompted = []
    monkeypatch.setattr(iw, "raise_save_prompt", lambda imp: prompted.append(imp))
    win = _fresh()
    imp = _cell_specimen("a")
    win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    _drive()
    assert prompted == [], ":124 cleared the flag before :125 closed the window"
    assert imp.changes is True, ":126 put it back"


def test_the_lock_is_what_keeps_the_image_holding_its_new_window(app, monkeypatch):
    """`:122` and `:127-128`, with the control that says why they are not decoration.

    `ImageWindow.close` ends in `imp.flush()`, which returns on its first line for a locked
    image (`ImagePlus.java:2488`) and otherwise nulls `win`, `roi`, `overlay` and the
    properties. `win` at that moment points at the **incoming** window, so without the lock
    the image comes out of its own replacement with no window, no selection and no overlay —
    four of the committed cell's terms at once.

    Asserted by removing the lock rather than by reasoning about it: `lock_silently` is
    patched to decline, which is exactly the state `:122` is defending against.
    """
    win = _fresh()
    imp = _cell_specimen("a")
    win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    monkeypatch.setattr(type(imp), "lock_silently", lambda self: False)
    _drive()
    assert imp.get_window() is None and imp.roi is None and imp.overlay is None, (
        "this is what the row looks like without :122 -- the control for the lock")


def test_the_two_statements_of_the_constructor_this_port_has_no_caller_for():
    """`:110-111`, the arm that **inherits** the outgoing window's canvas.

    It is selected by `newCanvas` being false at `:87-90`, which needs a caller passing an
    `ImageCanvas`. ij1 has four and all four are `ij.plugin.Converter`'s; `ij1/converter.py`
    has named them absent since #353, and this port's window constructors take no canvas at
    all. So twenty-five statements is **twenty-three paid and two named**, asserted against
    `Converter.java` rather than against either module's prose — the rule
    `test_both_converter_rows_stop_at_the_same_java_statement` applies one class over.

    The general finding is worth more than the row: a refusal's statement *count* is no
    better a price than #571 found a refusal's statement *number* to be. Two of these
    twenty-five were unreachable from this port before the ticket started and still are.
    """
    import inspect

    from pyfiji.ui.image_window import ImageWindow
    from pyfiji.ui.stack_window import StackWindow

    java = (IJ1SRC / "plugin" / "Converter.java").read_text(
        encoding="utf-8").splitlines()
    sites = [n for n, line in enumerate(java, 1)
             if "new ImageWindow(imp, imp.getCanvas())" in line]
    assert sites == [62, 65, 68, 71], "ij1's four canvas-passing constructor calls"
    window = (IJ1SRC / "gui" / "ImageWindow.java").read_text(
        encoding="utf-8").splitlines()
    assert window[109].strip() == "else"
    assert window[110].strip() == "ic.update(previousWindow.getCanvas());", ":111"
    for cls in (ImageWindow, StackWindow):
        assert list(inspect.signature(cls.__init__).parameters) == ["self", "app", "imp"]


def test_only_a_stack_window_defers_its_layout_past_the_replacement():
    """`:114`'s `!(this instanceof StackWindow || this instanceof PlotWindow)`, written as a
    class attribute for `window_manager.is_frame`'s reason.

    The base class lays out and shows inside the replacement; `StackWindow` cannot, because
    `addScrollbars` has not run yet and the frame would be sized without its band — ij1 lays
    that class out at `StackWindow.java:33` and shows it at `:39`. `PlotWindow` is `:114`'s
    other exclusion and has no Qt counterpart at all, so this is the only override there is,
    and that is asserted: a second one appearing silently is how a type test written as a
    flag goes wrong.
    """
    from pyfiji.ui.histogram_window import HistogramWindow
    from pyfiji.ui.image_window import ImageWindow
    from pyfiji.ui.stack_window import StackWindow

    assert ImageWindow.LAYS_OUT_WHEN_REPLACING is True
    assert StackWindow.LAYS_OUT_WHEN_REPLACING is False
    assert HistogramWindow.LAYS_OUT_WHEN_REPLACING is True, (
        "HistogramWindow is neither of :114's two exclusions")
    java = (IJ1SRC / "gui" / "ImageWindow.java").read_text(
        encoding="utf-8").splitlines()
    assert java[113].strip().startswith(
        "if (!(this instanceof StackWindow || this instanceof PlotWindow))")


def test_the_image_moves_to_the_end_of_the_managers_list_where_ij1s_does_not(app):
    """The one divergence the replacement costs this port, asserted rather than left to be
    rediscovered.

    ij1's `:451` is `WindowManager.removeWindow(this)` and removes the **outgoing window**
    from an `imageList` that already holds the incoming one, so the image never leaves the
    list and never moves inside it. `WindowManager` here keys on *images* — its own
    docstring says so — so `remove_image` takes the image out and `:131`'s
    `setCurrentWindow` appends it again, at the end.

    It is invisible on this row's committed cell, where `s.tif` is already last on both
    specimens (`titles=second|s.tif`). It is visible here, with a third image opened after
    the one being converted.
    """
    win = _fresh()
    imp = _cell_specimen("a")
    win.open_image(imp, show=False)
    last = ImagePlus("third", np.zeros((4, 4), np.uint8))
    win.open_image(last, show=False)
    assert [i.title for i in WindowManager.images] == ["s.tif", "third"]

    WindowManager.set_current_image(imp)
    _drive()
    assert [i.title for i in WindowManager.images] == ["third", "s.tif"], (
        "ij1 would answer s.tif|third -- see ImageWindow.replace_previous_window")


# --- the dialog, the shuffle, the guards and the two statics ---------------

def _lay_out_the_convert_dialog(monkeypatch, measure):
    """Build and lay out `:175-185`'s dialog under one measurer; return the laid-out object."""
    laid = []
    if measure is not None:
        monkeypatch.setattr(generic_dialog, "measurer", lambda: measure)
    monkeypatch.setattr(generic_dialog, "show_listener", laid.append)
    imp = ImagePlus("s.tif", np.zeros((17, 8, 8), np.uint8))
    WindowManager.set_current_image(imp)
    hyper_stack_converter.HyperStackConverter().convert_stack_to_hs(imp)
    return laid


def test_the_convert_dialog_lays_out_under_this_desktops_own_measurer(app, monkeypatch):
    """#525's rule is that a row runs when a **click** reaches the end, and a click lays the
    dialog out — so this is the assertion that separates this row from
    `Reduce Dimensionality...`, which is transcribed whole and whose dialog no measurer can
    place (section 3).

    Under the real `ui/generic_dialog.measurer` — QFontMetrics over the dialog font, which is
    what a click uses — all eleven cells get a rectangle.
    """
    from pyfiji.ui import generic_dialog as gdui

    monkeypatch.setattr(generic_dialog, "measurer", gdui.measurer)
    laid = _lay_out_the_convert_dialog(monkeypatch, None)
    assert len(laid) == 1, "the dialog was built, laid out and shown"
    kinds = [c.kind for c in laid[0].cells]
    assert kinds.count("Choice") == 2 and kinds.count("TextField") == 3, (
        ":176-180's five widgets")
    assert "Checkbox" not in kinds, ":181's `if (rgb)` -- an 8-bit stack draws none"
    assert all(c.w > 0 and c.h > 0 for c in laid[0].cells)


@pytest.mark.parametrize("name,measure", [
    ("crude", _crude),
    ("wide", lambda text, font=None: 12 * len(text)),
])
def test_the_convert_dialog_lays_out_under_a_measurer_that_gives_text_a_width(
        monkeypatch, name, measure):
    """Section 3's bar, applied to the dialog that passes it: two synthetic measurers, one
    verdict, so the answer is not a fact about one font's advances."""
    assert len(_lay_out_the_convert_dialog(monkeypatch, measure)) == 1, name


def test_the_degenerate_measurer_is_one_pixel_short_and_that_is_the_discriminator(
        monkeypatch):
    """The **zero-width** measurer is the one case this dialog does not survive, and saying
    so is worth more than dropping it.

    Section 3's reducer test uses that measurer to show its verdict is measurer-independent:
    `Reduce Dimensionality...` has no single-column cell at all, so both of
    `GridBagLayout`'s columns stay **0 px** wide and the overflow is the insets alone. Here
    the columns grow to **42 px** out of the `addChoice`/`addNumericField` rows even when
    every string measures zero, and the button panel is short by exactly one pixel. Two
    dialogs, one degenerate measurer, and the numbers say they fail for unrelated reasons —
    which is what makes `42 > 0` the discriminator rather than the raise.
    """
    with pytest.raises(NotTranscribed, match="column-growth pass") as raised:
        _lay_out_the_convert_dialog(monkeypatch, lambda text, font=None: 0)
    need, have = (int(n) for n in re.findall(r"(\d+)px", str(raised.value)))
    assert (need, have) == (43, 42), "one pixel, and the columns did grow"


@pytest.mark.parametrize("order,spelling", list(enumerate(hyper_stack_converter.ORDERS)))
def test_shuffle_is_ij1s_index_arithmetic_on_every_one_of_the_six_orderings(order, spelling):
    """`:251-294` against a loop written the way ij1 writes it, on a 2x3x4 hyperstack whose
    every plane is distinguishable.

    The reference is **ij1's own expression**, re-derived here from the Java rather than
    from this port's vectorised form — so the test is a second implementation and not a
    restatement. `CZT` is included and is the identity, which is `:274`'s guard and the arm
    both committed specimens take.
    """
    n_c, n_z, n_t = 2, 3, 4
    planes = np.arange(n_t * n_z * n_c * 2 * 2, dtype=np.uint8).reshape(
        n_t, n_z, n_c, 2, 2)
    imp = ImagePlus("s.tif", planes.copy())
    imp.set_dimensions(n_c, n_z, n_t)
    imp.slice_labels = [f"p{i}" for i in range(n_t * n_z * n_c)]
    flat = planes.reshape(-1, 2, 2)

    # ij1's switch and its triple loop, transcribed straight out of `:255-292`.
    axis_c, axis_z, axis_t = 0, 1, 2
    table = {0: (axis_c, axis_z, axis_t, n_c, n_z),
             1: (axis_c, axis_t, axis_z, n_c, n_t),
             2: (axis_z, axis_c, axis_t, n_z, n_c),
             3: (axis_z, axis_t, axis_c, n_z, n_t),
             4: (axis_t, axis_c, axis_z, n_t, n_c),
             5: (axis_t, axis_z, axis_c, n_t, n_z)}
    first, middle, last, n_first, n_middle = table[order]
    want = [None] * (n_c * n_z * n_t)
    for it in range(n_t):
        for iz in range(n_z):
            for ic in range(n_c):
                idx = (ic, iz, it)
                dst = ic + iz * n_c + it * n_c * n_z
                want[dst] = (idx[first] + idx[middle] * n_first
                             + idx[last] * n_first * n_middle)

    hyper_stack_converter.HyperStackConverter().shuffle(imp, order)
    got = imp.planes.array.reshape(-1, 2, 2)
    for dst, src in enumerate(want):
        assert np.array_equal(got[dst], flat[src]), f"{spelling}: plane {dst}"
    assert imp.slice_labels == [f"p{s}" for s in want], f"{spelling}: :279-281"
    if order == 0:
        assert want == list(range(n_c * n_z * n_t)), "CZT is the identity"


def test_shuffle_permutes_the_array_the_image_already_holds():
    """`:288-289` writes into the live `Object[]`, so a sibling sharing the stack sees it.

    `composite_image.new_composite` makes exactly such a share four statements later, which
    is why a write-into-a-copy would be a different statement for a later caller to find
    rather than an optimisation.
    """
    imp = ImagePlus("s.tif", np.arange(6 * 2 * 2, dtype=np.uint8).reshape(6, 2, 2))
    imp.set_dimensions(2, 3, 1)
    held = imp.planes.array
    hyper_stack_converter.HyperStackConverter().shuffle(imp, hyper_stack_converter.ZCT)
    assert imp.planes.array is held, "the same object, with its contents permuted"


def test_an_unlabelled_stack_is_where_ij1_would_have_thrown():
    """`:279-281` on `slice_labels is None`.

    ij1's `getSliceLabels()` returns an array for any non-empty stack and `null` only for an
    empty one (`ImageStack.java:250-255`), where `:280`'s `labels1.length` would throw; ADR
    0007's canonical store is `None` until somebody labels a slice. The two are not the same
    predicate — this port's guard protects a state ij1 cannot reach, and ij1's absent guard
    would have failed on a state this port reaches constantly — so it is recorded rather
    than tidied.
    """
    imp = ImagePlus("s.tif", np.arange(4 * 2 * 2, dtype=np.uint8).reshape(4, 2, 2))
    imp.set_dimensions(2, 2, 1)
    assert imp.slice_labels is None
    hyper_stack_converter.HyperStackConverter().shuffle(imp, hyper_stack_converter.ZCT)
    assert imp.slice_labels is None


def test_the_lut_branch_is_dead_for_a_plain_stack_and_live_for_a_composite():
    """`:213-214`, and the reading is the inversion of what the code looks like.

    `ImagePlus.getLuts` answers with exactly **one** LUT for a non-composite image
    (`:410-420`), `:212` requires `nChannels>1`, and `:214` discards anything shorter than
    `nChannels`. So `setLuts` at `:217` is unreachable from a plain stack and unavoidable
    from a composite one, whose override pads from `lut[0]` and cannot return a short array
    (`CompositeImage.java:575-587`).
    """
    plain = ImagePlus("s.tif", np.arange(6 * 2 * 2, dtype=np.uint8).reshape(6, 2, 2))
    assert len(plain.get_luts()) == 1, "the non-composite arm, whatever the channel count"
    plain.set_dimensions(3, 2, 1)
    assert len(plain.get_luts()) == 1 < 3, ":214 nulls it"

    comp = ImagePlus("c.tif", np.arange(6 * 2 * 2, dtype=np.uint8).reshape(
        1, 2, 3, 2, 2), GRAY8)
    composite_image.wrap(comp)
    assert len(comp.get_luts()) == comp.n_channels == 3, "never short"
    assert comp.get_luts()[0] is not comp.luts[0], ":582's clone()"


def test_the_two_statics_this_row_writes_and_the_one_the_sweep_recorded():
    """`docs/wayfinder/static-writers.tsv:24` carries `splitRGB` and has **no row for
    `ordering`** — and `ordering` is the one written on every click.

    `:187` writes `ordering` unconditionally; `:193` writes `splitRGB` only inside
    `if (rgb)`, which neither committed specimen can reach. Both readers live inside
    `convertStackToHS`, so both reader sets are closed under any row set and the recorded
    verdict — *no later reader* — is right about the write it recorded and would have been
    right about the one it did not.

    It is the harmless half of [#577](https://github.com/aseeber/PyFiji/issues/577)'s
    finding, and it is asserted because that is what makes it a control: there, a sweep
    ranking a static by whether a later row reads it put the harmless write above the
    harmful one, because the harmful one is read inside a defaulting static method on a
    third class. Here the *omitted* write is read two statements from where it is written,
    and nothing moves.
    """
    rows = [line.split("\t") for line in (WAYFINDER / "static-writers.tsv").read_text(
        encoding="utf-8").splitlines()[1:]]
    mine = [r for r in rows if r[1] == "ij.plugin.HyperStackConverter"]
    assert [r[3] for r in mine] == ["HyperStackConverter.splitRGB"]
    assert mine[0][11] == "no later reader"
    java = (IJ1SRC / "plugin" / "HyperStackConverter.java").read_text(
        encoding="utf-8").splitlines()
    assert java[186].strip() == "ordering = gd.getNextChoiceIndex();", ":187"
    assert java[192].strip() == "splitRGB = gd.getNextBoolean();", ":193"
    writers = [n for n, line in enumerate(java, 1)
               if re.match(r"\s*(static )?int ordering\s*=|\s*ordering\s*=", line)]
    assert writers == [18, 187], "declared once, written once, and that write is a click"
    assert hyper_stack_converter.HyperStackConverter.ordering == \
        hyper_stack_converter.CZT, "the shipped default"
    assert hyper_stack_converter.HyperStackConverter.split_rgb is True


def test_to_hyperstack_has_exactly_one_caller_in_ij1_and_it_is_a_row_of_this_port():
    """#317's bullet said *nothing in ij1 calls it either* and ij1's own source disagrees.

    `Projector.java:220` calls the five-argument overload, and `ij1/projector.py` has carried
    `TO_HYPERSTACK_ABSENT` since #376 — quoting that bullet's reason approvingly, inside its
    own refusal message. Both halves of the quoted reason were false by #580: the LUT
    accessor it named arrived with this row, and the call-graph claim was never true.

    **Nothing in this repo could have caught either half**, which is why this test exists.
    `claim_audit` reads which class a sentence names and has no opinion on whether its
    explanation is true (#572's reading of refusal messages, reached here through a
    docstring a second module quoted). So the claim is pinned against ij1's source: the
    caller set, and the absence of the retired sentence from the refusal that borrowed it.
    """
    from pyfiji.ij1 import projector

    callers = []
    for path in sorted(IJ1SRC.rglob("*.java")):
        for n, line in enumerate(path.read_text(encoding="utf-8",
                                                errors="replace").splitlines(), 1):
            if "toHyperStack(" in line and "recordCall" not in line:
                callers.append((path.name, n))
    declarations = [c for c in callers if c[0] == "HyperStackConverter.java"]
    assert [c for c in callers if c not in declarations] == [("Projector.java", 220)], (
        "one caller in the whole tree, and #317's bullet said there were none")
    assert [n for _f, n in declarations] == [33, 34, 40, 41, 56], "the four overloads"

    assert "no accessor" not in projector.TO_HYPERSTACK_ABSENT
    assert "an accessor no file of this tree holds" not in projector.TO_HYPERSTACK_ABSENT, (
        "ImagePlus.get_luts landed with this row, so that reason expired")
    assert hasattr(ImagePlus, "get_luts")


def test_the_virtual_arm_of_the_ordering_branch_went_live_when_a_lazy_source_arrived(
        tmp_path):
    """`:207-208`, `reorderVirtualStack`, **built** by #581 and reachable for the first time.

    The assertion this replaced said *"no module builds a virtual plane source"* and read
    `src/pyfiji` for the literal `FilePlanes(`. Both halves were true and the conclusion was
    about to stop being: `ij1/file_info_virtual_stack.py` builds a
    `virtual_stack.VirtualStack`, not a `FilePlanes`, so the grep would have gone on
    answering *"unreachable"* over a tree where the arm ran. **A predicate that names one
    class cannot say that a *kind* of thing is absent** — which is the same shape as the
    `isinstance(imp.planes, FilePlanes)` the production condition itself used to be, and is
    why both are now `PlaneSource.is_virtual()`.

    What is asserted instead is the permutation. `shuffle_virtual` returns ij1's
    `indexes1`, which is `shuffle`'s own source vector, so the two arms of `:207-210` can be
    graded against each other: the virtual one reorders a lookup table and the resident one
    reorders the pixels, and reading the stack back through the table must give what the
    permuted array gives.
    """
    source = (pathlib.Path(__file__).resolve().parent.parent
              / "src" / "pyfiji").rglob("*.py")
    builders = sorted(p.name for p in source
                      if "is_virtual(self)" in p.read_text(encoding="utf-8"))
    assert builders == ["image_plus.py", "image_stack.py", "virtual_stack.py"], (
        "the predicate's base and its two overrides, and nothing else answering it")

    # A resident image and a virtual one over the same planes, reordered the same way.
    vol = (np.arange(12, dtype=np.uint8)[:, None, None] * 16
           + np.arange(4, dtype=np.uint8).reshape(2, 2))
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.file_info_virtual_stack import FileInfoVirtualStack
    path = tmp_path / "v.tif"
    # Written **first**: `shuffle` permutes `imp.planes.array` in place (`:288-289`), so the
    # resident image below rewrites `vol` and a TIFF saved after it would already be shuffled.
    assert FileSaver(ImagePlus("v", vol)).save_as_tiff_stack(str(path))

    resident = ImagePlus("s.tif", vol)
    resident.set_dimensions(2, 3, 2)
    hyper_stack_converter.HyperStackConverter().shuffle(resident, 2)        # ZCT

    stack = FileInfoVirtualStack()
    stack.init(str(tmp_path), path.name)
    virtual = stack.open()
    virtual.set_dimensions(2, 3, 2)
    hyper_stack_converter.HyperStackConverter().reorder_virtual_stack(virtual, 2)
    assert virtual.planes.indexes is not None, ":112's setIndexes ran"
    for n in range(1, 13):
        c, z, t = virtual.position_from_index(n)
        assert np.array_equal(virtual.plane(c, z, t), resident.plane(c, z, t)), (
            f"slice {n}: the index table and the permutation disagree")


def test_the_product_guard_is_above_the_statement_that_could_raise(app):
    """`:202-205` is what keeps ADR 0007's product invariant unreachable from a click.

    `image_plus.set_dimensions` raises on a `c*z*t` that disagrees with the plane count,
    where ij1's `verifyDimensions` silently repairs it — a deliberate divergence, recorded
    in ADR 0007 §2 — and this dialog offers three free integers. So the guard at `:202` is
    the reason a user typing a triple that does not multiply out gets ij1's own error
    message instead of a traceback, and it is `IJ.error` rather than a bare return, which
    makes the message the observable.
    """
    win = _fresh()
    imp = _cell_specimen("a")
    win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    IJ.logs.clear()
    _drive(channels=2, slices=5)
    assert any("channels x slices x frames <> stack size" in line for line in IJ.logs)
    assert imp.dimensions()[2:] == (1, 17, 1), "nothing was reshaped"
    assert imp.open_as_hyperstack is False


def test_a_one_slice_image_is_turned_away_at_the_first_guard(monkeypatch):
    """`:169-172`, `Stack to HyperStack: Stack required` — **above** the dialog, so a plain
    image never draws one."""
    shown = []
    monkeypatch.setattr(generic_dialog, "show_listener", shown.append)
    imp = ImagePlus("s.tif", np.zeros((4, 4), np.uint8))
    WindowManager.set_current_image(imp)
    IJ.logs.clear()
    hyper_stack_converter.HyperStackConverter().convert_stack_to_hs(imp)
    assert shown == [] and any("Stack required" in line for line in IJ.logs)


def test_more_than_one_channel_builds_a_composite_sibling_and_hides_the_source(app):
    """`:212-217` and `:231-235` — the arm neither committed specimen takes, because both
    recorded clicks ask for one channel.

    Everything the arm writes is asserted: the sibling is a different object sharing the
    source's planes (`composite_image.new_composite`'s own reading), it carries the overlay
    across, the source is **hidden** rather than closed, and the sibling ends up current.
    """
    win = _fresh()
    imp = _cell_specimen("a")
    win.open_image(imp, show=False)
    WindowManager.set_current_image(imp)
    _drive(channels=17, slices=1, display="Composite")
    out = WindowManager.current_image
    assert out is not imp, ":215 builds a second object"
    assert out.composite and out.n_channels == 17
    assert np.shares_memory(out.planes.array, imp.planes.array), (
        "the stack is shared, not copied -- `new_composite`'s `:58`. It is not the same "
        "`PlaneSource` object, because `set_dimensions` rebinds the field rather than the "
        "source; what ij1 shares is the pixels")
    assert out.overlay is not None, ":232"
    assert imp.get_window() is None, ":233's hide()"
    assert out.open_as_hyperstack is True, ":224"
