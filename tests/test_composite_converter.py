"""`Image ▸ Color ▸ Make Composite`: four arms, three macro questions, two predicates (#357).

72 tests over four tiers, failing differently on purpose.

- **Against the committed reference** — 967 graded cells over 48 cases and eleven specimens,
  measured by ij1 under `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences.
  One test per case, so a failure names the drive rather than the table.
- **Against nothing at all** — the things about this row a person can check by hand and that
  no single reference cell states: that `:49-53` writes to the caller's image nine statements
  above the `wasCanceled()` return, that the same three planes get three answers on two axes,
  and that the dispatch reads a field nothing on screen can set.
- **Against ij1's source** — the shape of the class. The two macro predicates asked three
  times, `:38`'s call that is a no-op on every reachable path, and the line numbers the
  cancel finding is read off.
- **Against the menu** — the row is registered at the props entry the module names, a click
  reaches a real conversion, and the one statement a window makes it stop on.

What is **not** measured is a real *Cancel*: `GenericDialog.showDialog` disposes without
setting `canceled` under macro options (`GenericDialog.java:1509-1512`), and a pointer on a
modal dialog is the `desktop` lock. §3 of `docs/wayfinder/composite-converter-rows.md` is the
argument, and the assertions about it below are against ij1's source with the *writes*
measured.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import composite_converter_survey as cs

from pyfiji.ij1 import (
    composite_converter as cc,
    composite_image,
    executer,
    macro,
)
from pyfiji.ij1.window_manager import WindowManager

REFERENCE = cs.read_reference()
ENV = cs.read_env()
JAVA = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" /
        "ImageJ-1.54p" / "ij" / "plugin" / "CompositeConverter.java")

#: One key per case — `(group, specimen, door, arg)`, the reference's own four key columns.
CASES: list[tuple[str, str, str, str]] = []
CELLS: dict[tuple[str, str, str, str], dict[str, str]] = {}
for _row in REFERENCE:
    _key = (_row["group"], _row["specimen"], _row["door"], _row["arg"])
    if _key not in CELLS:
        CELLS[_key] = {}
        CASES.append(_key)
    CELLS[_key][_row["field"]] = _row["value"]


def java_lines():
    with open(JAVA, encoding="utf-8", newline="") as _fh:
        return _fh.read().splitlines()


def java_line(n: int) -> str:
    """One line of the pinned ij1 source, 1-based, stripped."""
    return java_lines()[n - 1].strip()


@pytest.fixture(autouse=True)
def _no_ij_sleep(monkeypatch):
    """`IJ.wait` records its argument and then sleeps; nothing here asserts on the clock.

    The sleep is only an AWT-redraw pause the offscreen tests have no use for, so drop it and
    keep the recording, which the `waited` cell reads through `IJ.waits`.
    """
    from pyfiji.ij1 import ij as _ij

    def _record_only(self, msecs):
        self.waits.append(msecs)

    monkeypatch.setattr(type(_ij.IJ), "wait", _record_only)


@pytest.fixture(autouse=True)
def _clean():
    """Every singleton a click touches, before and after.

    `cs.all_answers` is memoised and runs one pass inside the first test that asks for it, so
    this fixture cannot reach inside that pass; what it protects is the tests below, which
    drive the row themselves. `macro.reset_abort` is here for the reason the survey's
    `_reset` names: the abort flag is a separate global from the options table and is sticky.
    """
    cs._reset()
    yield
    cs._reset()


# ===========================================================================
# 1. Against the committed reference
# ===========================================================================

@pytest.mark.parametrize("key", CASES, ids=["/".join(k) for k in CASES])
def test_the_case_agrees_with_ij1_cell_for_cell(key):
    """One test per case, so a failure names the drive rather than the table."""
    mine = cs.all_answers()[key]
    want = CELLS[key]
    for field, value in want.items():
        if (key[1], field) in cs.GATED:
            continue
        assert mine.get(field, cs.MISSING) == value, f"{'/'.join(key)} {field}"


def test_compare_grades_every_cell_and_gates_only_the_four_it_names():
    """`--compare`'s own arithmetic, asserted here so the printed line cannot drift.

    The count is read off `grade()` rather than written down, which is #195's rule; what is
    pinned is the *shape* — nothing disagrees and the gated set is exactly `GATED` times the
    cases it appears in.
    """
    cells, diffs, _per_field, gated = cs.grade()
    assert diffs == []
    assert cells + gated == len(REFERENCE)
    assert gated == 4, "four rgb3 src.dims cells, one per arg-and-door combination"
    assert set(cs.GATED) == {("rgb3", "src.dims")}


def test_the_two_sides_built_the_same_specimens():
    """The mirror check, before any graded cell — the recipe is spelled twice."""
    assert cs.mirror_check() == []
    assert len(cs.SPECIMENS) == int(ENV["specimens"]) == 11


def test_the_reference_was_taken_with_no_fiji_no_prefs_and_no_window():
    """The four post-conditions `--measure` refuses on, asserted against the committed env.

    `batchMode` is the one this row owes that `circular_roi_maker`'s pair does not: three of
    the four arms end in `ImagePlus.show()`, so a zero `windows.open` with the flag false
    would mean the windows were closed again rather than never built.
    """
    assert ENV["ij.instance"] == "false"
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.keysBefore"] == ENV["prefs.keysAfter"] == "0"
    assert ENV["windows.open"] == "0"
    assert ENV["batchMode"] == "true"
    assert ENV["rows.threw"] == "0"


# ===========================================================================
# 2. Against nothing at all
# ===========================================================================

def test_the_same_three_planes_get_three_answers_on_two_axes():
    """`g8z3` and `g8t3` are one digest, and the row answers them three ways.

    Neither cell says this on its own: it needs the env table's two digests to be equal and
    three `run` cases to disagree, which is §2 of the rows doc.
    """
    assert ENV["pixels.g8z3"] == ENV["pixels.g8t3"]
    on_z = CELLS[("run", "g8z3", "plain", "-")]
    on_t_click = CELLS[("run", "g8t3", "plain", "-")]
    on_t_macro = CELLS[("run", "g8t3", "running", "-")]
    assert on_z["src.dims"] == "3,1,1" and on_z["src.labels"] == "Red|Green|Blue"
    assert on_t_click["error"].startswith("To create a composite")
    assert on_t_click["src.dims"] == "1,1,3" and on_t_click["src.labels"] == "-"
    assert on_t_macro["cur.composite"] == "true" and on_t_macro["cur.dims"] == "1,1,3"


def test_the_dispatch_reads_a_field_nothing_on_screen_can_set():
    """Five specimens answer the two doors differently and every one is single-channel.

    The doors differ in `IJ.macroRunning()` and in nothing else — the options string is
    identical — so this is `docs/wayfinder/macro-fork.tsv:172`'s reading.
    """
    forked = [name for name in cs.SPECIMEN_ORDER
              if CELLS[("run", name, "plain", "-")]["error"]
              != CELLS[("run", name, "running", "-")]["error"]]
    assert forked == ["g8one", "g8z2", "g8t3", "g8z17", "g16z16"]
    for name in forked:
        assert CELLS[("dispatch", name, "-", "-")]["c"] == "1"
        assert CELLS[("run", name, "plain", "-")]["aborted"] == "true"
        assert CELLS[("run", name, "running", "-")]["cur.composite"] == "true"


def test_the_argument_is_read_at_one_statement_and_only_a_stack_can_see_it():
    """`:40` is inside `:36`'s `z*t!=1` branch, so `rgb1` cannot tell the two spellings apart."""
    assert (CELLS[("run", "rgb1", "plain", "-")]["cur.mode"]
            == CELLS[("run", "rgb1", "plain", "color")]["cur.mode"] == "1")
    assert CELLS[("run", "rgb3", "plain", "-")]["cur.mode"] == "1"
    assert CELLS[("run", "rgb3", "plain", "color")]["cur.mode"] == "2"


def test_the_stack_arm_consumes_its_argument_and_the_plane_arm_does_not():
    """`stack` cannot say it and `rawstack` can, which is why the reference carries both."""
    plane = CELLS[("run", "rgb1", "plain", "-")]
    stack = CELLS[("run", "rgb3", "plain", "-")]
    assert plane["src.stack"] == stack["src.stack"] == "1"
    assert plane["src.rawstack"] == "1"
    assert stack["src.rawstack"] == "0"


def test_the_writes_the_cancel_would_not_undo_are_measured_on_the_source():
    """Driven here rather than read off the table, on the image a caller still holds."""
    imp = cs.image("g8z3")
    macro.batch_mode = True
    WindowManager.set_temp_current_image(imp)
    macro.set_options("display=Composite ")
    cc.CompositeConverter().run("")
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (3, 1, 1)
    assert list(imp.slice_labels) == ["Red", "Green", "Blue"]
    assert imp.composite is False, "the source stays a plain image; the composite is another"


def test_the_row_waits_250ms_under_a_macro_and_not_under_a_click():
    """`:74-75`'s wait, which has no `!Interpreter.isBatchMode()` conjunct where `:45-46` has."""
    waited = {(name, door): CELLS[("run", name, door, "-")]["waited"]
              for name in cs.SPECIMEN_ORDER for door in cs.DOORS}
    assert waited[("g8c2", "running")] == "ge250"
    assert waited[("g8c2", "plain")] == "0"
    # The 24-bit arm's `IJ.wait(500)` is the conjunct `Interpreter.batchMode` falsifies, so
    # it is `0` on both doors and the rows doc §6 says so rather than the table implying it.
    assert waited[("rgb3", "running")] == waited[("rgb3", "plain")] == "0"


# ===========================================================================
# 3. Against ij1's source
# ===========================================================================

def test_the_class_asks_about_macros_three_times_with_two_predicates():
    """`:45` and `:74` are `IJ.isMacro()`; `:47`, between them, is `IJ.macroRunning()`."""
    assert "IJ.isMacro()" in java_line(45)
    assert "IJ.macroRunning()" in java_line(47)
    assert "IJ.isMacro()" in java_line(74)
    assert "macroRunning()" not in java_line(45)
    assert "isMacro()" not in java_line(47)


def test_the_three_labels_are_written_before_the_dialog_and_the_cancel_returns_below_them():
    """The ordering the cancel finding is read off, since no drive can produce a Cancel."""
    assert "setSliceLabel(\"Red\",1)" in java_line(51).replace(" ", "")
    assert "setSliceLabel(\"Green\",2)" in java_line(52).replace(" ", "")
    assert "setSliceLabel(\"Blue\",3)" in java_line(53).replace(" ", "")
    assert "imp.setDimensions(3,1,1)" in java_line(49).replace(" ", "")
    assert "gd.showDialog()" in java_line(61)
    assert "gd.wasCanceled()" in java_line(62) and "return" in java_line(62)
    with open(JAVA, encoding="utf-8", newline="") as _fh:
        assert "Undo" not in _fh.read()


def test_setcurrentwindow_is_a_no_op_on_every_path_that_can_reach_it():
    """`:38`, and the argument it can be given is always null.

    `WindowManager.setCurrentWindow` returns at its first statement for a null window
    (`WindowManager.java:31-33`), and `imp2` has one only if `imp` had one — which is the
    condition `:33`'s raise took eight statements earlier.

    **The reading is unchanged and the code under it is not.** Until
    [#613](https://github.com/aseeber/PyFiji/issues/613) this test asserted the *absence* of
    the call on both sides — `"set_current_window" not in source` and `not hasattr(WindowManager,
    "set_current_window")` — which made it a pin on PyFiji's own gap rather than on ij1's
    guard. #613 built the method, so the port now writes the line ij1 writes and the thing
    that makes it inert is ij1's statement rather than this port's omission. What is
    asserted is therefore the two facts that were always load-bearing: the guard is still
    the first thing in ij1's method, and the argument this call site can produce is `None`.
    """
    wm_java = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" /
               "ImageJ-1.54p" / "ij" / "WindowManager.java")
    with open(wm_java, encoding="utf-8", newline="") as _fh:
        lines = _fh.read().splitlines()
    assert "public static void setCurrentWindow(ImageWindow win)" in lines[30]
    assert "if (win==null" in lines[31] and "return;" in lines[32].strip()
    with open(pathlib.Path(cc.__file__), encoding="utf-8", newline="") as _fh:
        source = _fh.read()
    assert "WindowManager.set_current_window(imp2.get_window())" in source

    # And the argument really is `None` on the reachable path: `:33` has already raised for
    # an `imp` with a window, so `imp2` — made by `make_composite` from it — has none, and
    # ij1's own guard is what the call then meets.
    from pyfiji.ij1.window_manager import WindowManager as _wm
    before = _wm.current_image
    _wm.set_current_window(None)
    assert _wm.current_image is before, "WindowManager.java:32-33"


def test_the_three_modes_are_the_composite_image_constants_in_order():
    """`:63`'s `index+1` is what makes the order of `:55`'s array an enumeration."""
    assert cc.MODES == ("Composite", "Color", "Grayscale")
    assert [i + 1 for i in range(3)] == [composite_image.COMPOSITE,
                                         composite_image.COLOR,
                                         composite_image.GRAYSCALE]


def test_the_error_sentence_is_ij1s_including_the_leading_space_on_its_second_line():
    """`:78`, and it reaches the one-argument `IJ.error`, which aborts."""
    assert cc.NO_COMPOSITE_ERROR.splitlines() == [
        "To create a composite, the current image must be",
        " a stack with at least 2 channels or be in RGB format."]
    assert CELLS[("run", "g8one", "plain", "-")]["aborted"] == "true"


# ===========================================================================
# 4. Against the menu, and the one statement a window makes it stop on
# ===========================================================================

def test_the_row_is_registered_at_the_props_entry_the_module_names():
    """`IJ_Props.txt:140`, `color08="Make Composite",ij.plugin.CompositeConverter`."""
    assert cc.MENU_ROWS == {"Make Composite": ""}
    assert cc.MENU_COMMAND is cc.CompositeConverter
    factory, arg = executer.COMMANDS["Make Composite"]
    assert factory is cc.CompositeConverter and arg == ""
    assert not hasattr(cc, "MENU_GAPS"), (
        "the row runs; the window-only refusal is not a mechanism-queue entry")


def test_a_click_on_a_two_channel_stack_composites_it():
    """Through the registry, not the class — `executer.run` is what the menu calls."""
    imp = cs.image("g8c2")
    macro.batch_mode = True
    WindowManager.set_temp_current_image(imp)
    macro.set_options("display=Composite ")
    executer.run("Make Composite")
    out = WindowManager.current_image
    assert out is not imp
    assert out.composite and out.display_mode == composite_image.COMPOSITE
    assert imp.composite is False


def test_the_row_refuses_by_name_when_the_image_already_has_a_window():
    """`:72-73`, the half `win!=null` makes reachable — and the source is hidden by then.

    ~~*"A bare `object()`, and that is the assertion rather than a convenience"*~~ — it was,
    until [#501](https://github.com/aseeber/PyFiji/issues/501) built `ImageWindow.close` and
    `ImagePlus.hide` became `win.close(); win = null` as ij1 writes it. So the stub carries
    exactly **one** method, and that one is the assertion now: the port must take ij1's
    `win!=null` arm having made only the call ij1 makes, and must not ask the handle for a
    *number*. A transcription that read `:30`'s `getLocation()` off it would still fail here,
    and did: `tests/test_converter_rows.py`'s stub window has a `bounds` *tuple*.

    `close` is recorded rather than performed, which is what makes the stub an assertion
    about the arm: `hide()` is reached at `:71`, before the refusal at `:72-73`, so a port
    that refused first would leave `closed` false.
    """
    from pyfiji.ij1 import image_window

    class _Stub:
        closed = False

        def close(self):
            _Stub.closed = True

    imp = cs.image("g8c2")
    imp.win = _Stub()
    macro.batch_mode = True
    WindowManager.set_temp_current_image(imp)
    macro.set_options("display=Composite ")
    try:
        cc.CompositeConverter().run("")
    finally:
        image_window.clear_next_location()
        macro.set_options(None)
    assert _Stub.closed is True, "`:71`'s hide runs before `ImageWindow.setNextLocation`"


def test_the_arm_a_window_makes_unreachable_is_named_once_for_both_of_its_sites():
    """Batch 35 (`B35-1`): `ImageWindow.setNextLocation` is now built, retiring `NEXT_LOCATION_ABSENT`."""
    assert not hasattr(cc, "NEXT_LOCATION_ABSENT")
    with open(pathlib.Path(cc.__file__), encoding="utf-8", newline="") as _fh:
        source = _fh.read()
    assert "NotTranscribed" not in source


# ===========================================================================
# 5. The two additions to `composite_image`, and the field on `ImagePlus`
# ===========================================================================

def test_new_composite_returns_a_second_object_over_the_same_pixels():
    """`:58`'s `stack2` is the argument's own stack, so the two images share their planes."""
    imp = cs.image("g8c2")
    out = composite_image.new_composite(imp, composite_image.COMPOSITE)
    assert out is not imp
    # **The array and not the `PlaneSource`**: `wrap` ends in `set_dimensions`, which rebinds
    # `out.planes` to a `reshaped` view (`image_plus.py:1155`) — which is the half of the
    # sharing that makes `g8z2`'s composite `2,1,1` while its source stays `1,2,1`. What is
    # shared is the memory under both, and a write through either is seen by both, which is
    # what `:58`'s `stack2` means.
    assert np.shares_memory(out.planes.array, imp.planes.array)
    out.plane(1, 1, 1)[0, 0] = 200
    assert imp.plane(1, 1, 1)[0, 0] == 200
    assert out.composite and not imp.composite
    assert out.title == imp.title and out.calibration is imp.calibration


def test_dimensions_set_is_carried_from_the_argument_and_decides_the_channel_count():
    """`:62` reads the **argument's** flag, so `new_composite` copies it onto the sibling."""
    declared = cs.image("g8t3")
    assert declared.dimensions_set is True
    assert composite_image.new_composite(declared, 1).n_channels == 1
    undeclared = cs.image("g8z2")
    assert undeclared.dimensions_set is False
    assert composite_image.new_composite(undeclared, 1).n_channels == 2


def test_the_rgb_split_names_its_three_slices():
    """`CompositeImage.java:465-467`, quoted in `rgb_stack_of` since #90 and absent until now."""
    imp = cs.image("rgb1")
    out = composite_image.rgb_stack_of(imp)
    assert list(out.slice_labels) == ["Red", "Green", "Blue"]


def test_composite_image_reset_clamps_the_mode_and_rebuilds_the_luts():
    """`:630-635`, whose one caller is `run:66` behind `imp.getBitDepth()!=8`."""
    imp = cs.image("g16z16")
    ci = composite_image.new_composite(imp, composite_image.COMPOSITE)
    before = [lut.palette.copy() for lut in ci.luts]
    composite_image.reset(ci)
    assert len(ci.luts) == len(before)
    assert ci.display_mode == composite_image.COMPOSITE


def test_the_rgb_stack_arm_of_setup_is_named_rather_than_written():
    """`:131-135` cannot be reached from `reset`'s one caller — 24-bit took `:28` nine lines up."""
    assert "unreachable from this method's one caller" in composite_image.reset.__doc__
    for name in cs.SPECIMEN_ORDER:
        cell = CELLS[("dispatch", name, "-", "-")]
        if cell["bitDepth"] == "24":
            assert CELLS[("run", name, "plain", "-")].get("src.bd") == "24", (
                "an RGB specimen never reaches the arm reset() is called on")


# ===========================================================================
# 6. The retirement on the other side of the tree
# ===========================================================================

def test_stack_converters_rgb_hyperstack_arm_is_a_call_now():
    """#388's rule: building a class retires every sentence that named it."""
    from pyfiji.ij1 import stack_converter

    with open(pathlib.Path(stack_converter.__file__),
              encoding="utf-8", newline="") as _fh:
        source = _fh.read()
    body = source[source.index("def convert_to_rgb_hyperstack"):]
    body = body[:body.index("def convert_to_hsb_hyperstack")]
    assert "CompositeConverter().run(\"composite\")" in body
    assert "raise NotTranscribed" not in body
