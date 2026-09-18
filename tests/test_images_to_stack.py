"""`Image > Stacks > Images to Stack` — [#337](https://github.com/aseeber/PyFiji/issues/337).

    label             class                     bucket   where it stops
    Images to Stack   ij.plugin.ImagesToStack   runs     convertImagesToStack:71, IJ.error

**One row, one refusal, and the refusal is about a number the precondition looks like it
satisfies.** Two image windows are open when the reference clicks this row and the class
still says it needs two images, because `:62` counts the ones whose `getStackSize()` is 1
and the specimen is a stack. The measured log line is that sentence *without* the
Concatenate suffix `:70` would have added, so the cell says two things: fewer than two flat
images, and not more than one stack either.

WHAT THIS FILE GRADES
=====================
Every reading `docs/wayfinder/images-to-stack-rows.md` and `ij1/images_to_stack.py` state
as a fact, re-derived here from the pinned tree under `build/ij1src/`, from
`tools/command_effects.js` and from `docs/wayfinder/command-effects.tsv`:

1. The registry: the row is claimed by this module and a click runs it.
2. The committed cell, both specimens, and the suffix it does not carry.
3. The refusal, **driven** on `command_survey.precondition` — the same two windows the
   reference had — and the same refusal with the suffix when two stacks are open instead.
4. That the guard is about flat images and not windows: two flat images run the row
   through to a stack.
5. `find_min_max_size`: the area rule, the independent maxima, the `COLOR_256` promotion,
   the calibration test and the in-place compaction.
6. `convert`: labels, the two copy methods, the two scale methods, the fill colour, the
   overlay, the inverted LUT and what `keep` does and does not decide.
7. `exclude`, and the one wildcard the dialog understands by deleting it.
8. `decode`, against `Colors.java`'s own arms.
9. Four statements of ij1 the module's prose makes claims about, including the two dead
   locals and the missing `return`.
10. That `Calibration.equals` has **five** callers in 1.54p, which is one more than
    `ij1/calibration.py`'s docstring used to say.

**No Fiji was launched, no `jjs` was run and no reference was taken.** None was owed: the
row is at the invariant tier and its evidence was already committed.

A NOTE ON SPELLING
==================
Two instruments sweep every tracked file for prose written in their own vocabulary and both
have been tripped by a test file's fixtures ([#241](
https://github.com/aseeber/PyFiji/issues/241), [#235](
https://github.com/aseeber/PyFiji/issues/235)). So no refusal sentence is spelled here: every
assertion about one reads it off the module that owns it, and the ij1 strings are extracted
from `build/ij1src` at run time.
"""

from __future__ import annotations

import io
import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import (executer, generic_dialog, image_plus,        # noqa: E402
                        image_processor, image_stack, images_to_stack, macro)
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                          # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: `build/ij1src` is gitignored, so the readings that parse ij1 **skip** rather than pass
#: where nobody has unpacked the tarball. `tests/test_stacks_tools_rows.py`'s gate, verbatim.
needs_tree = pytest.mark.skipif(not IJ1.exists(), reason="build/ij1src is not unpacked")

#: The one path this ticket owns, off the issue body's own `pyfiji-ticket-paths` marker.
OWNED_PATH = "Image > Stacks > Images to Stack"

LABEL = "Images to Stack"

EFFECTS = {r["paths"]: r for r in cs.effects()}


def java(relative):
    return io.open(IJ1 / relative, encoding="utf-8").read()


def line_of(text, n):
    """One 1-indexed line of a Java file, so a citation can be checked against it."""
    return text.split("\n")[n - 1]


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the macro table, the statics and the thread name.

    `tests/test_stacks_tools_rows.py`'s fixture: the thread name goes back because
    `macro.get_options` gates on it (`Macro.java:86-95`) and a leaked `Run$_` makes a later
    file's dialog take the macro fork, and this module's four globals go back because they
    stand for ij1's `private static` fields and therefore outlive the instance.
    """
    saved_name = threading.current_thread().name
    saved_listener = image_plus.show_listener
    image_plus.show_listener = lambda imp: WindowManager.set_current_image(imp)
    yield
    image_plus.show_listener = saved_listener
    macro.set_options(None)
    macro.reset_abort()
    generic_dialog.show_listener = None
    threading.current_thread().name = saved_name
    images_to_stack._static_method = images_to_stack.COPY_CENTER
    images_to_stack._static_bicubic = False
    images_to_stack._static_keep = False
    images_to_stack._static_titles_as_labels = True
    IJ.logs.clear()


def gray(title, width, height, depth=1, value=0, dtype=np.uint8):
    """One image, `depth` identical planes, shown — so `WindowManager` has it."""
    arr = np.full((1, depth, 1, height, width), value, dtype)
    imp = ImagePlus(title, arr)
    imp.show()
    return imp


def suppress_dialogs():
    """The harness's own way of suppressing a dialog: a `Run$_` thread and an options string
    naming no key any dialog label would match, so every `getNext*` reads its widget's own
    default back (`docs/wayfinder/command-effects.md` §"Dialogs")."""
    threading.current_thread().name = "Run$_test_images_to_stack"
    macro.set_options("pyfiji-suppresses-the-dialog")


def logged():
    """The one log line this row writes, with `ij.py`'s own marker stripped.

    The marker is read off `IJ.error`'s output rather than spelled, so this helper cannot
    disagree with `ij1/ij.py` about what PyFiji's log prefix is.
    """
    assert len(IJ.logs) == 1, IJ.logs
    return IJ.logs[0].split("> ", 1)[1]


# ------------------------------------------------------- 1. the row is registered and built
def test_the_row_is_claimed_by_this_module_and_a_click_runs_it():
    claimed = executer._register_command_modules()
    assert claimed[LABEL] == images_to_stack.__name__
    factory, arg = executer.COMMANDS[LABEL]
    assert factory is images_to_stack.ImagesToStack
    assert arg == ""
    assert executer.is_built(factory, LABEL)
    assert LABEL not in executer.MECHANISM_GAPS


def test_the_row_is_no_longer_in_the_computed_backlog():
    """The destination oracle's own question, asked from the survey's side rather than the
    registry's — `owes_a_ticket` and `backlog_rows` are reached from opposite directions and
    `tests/test_menu_marks.py` asserts they agree."""
    ours, commands = cs.pyfiji_rows()
    assert OWNED_PATH not in {row["path"] for row in cs.backlog_rows(ours, commands)}


# ---------------------------------------------------------------- 2. the committed cell
def test_both_specimens_threw_and_neither_log_carries_the_concatenate_suffix():
    """The cell, both arms. The suffix is `:70`'s and it is absent from both — which is the
    part of the reading that says the *other* window was a stack and only one was."""
    row = EFFECTS[OWNED_PATH]
    assert row["tier"] == "invariant"
    assert row["klass"] == "ij.plugin.ImagesToStack"
    for which in ("a", "b"):
        after = row["after_" + which]
        assert row["outcome_" + which] == "THREW"
        assert images_to_stack.NOT_ENOUGH in after
        assert "Concatenate" not in after
        assert "Macro canceled" in after


@needs_tree
def test_the_module_constants_are_the_literals_ij1_writes_on_the_lines_they_cite():
    text = java("plugin/ImagesToStack.java")
    assert images_to_stack.NOT_ENOUGH in line_of(text, 71)
    assert images_to_stack.ERROR_TITLE in line_of(text, 71)
    assert images_to_stack.NO_IMAGES in line_of(text, 53)
    assert images_to_stack.NOT_SAME_SIZE in line_of(text, 82)
    # `:70`'s literal is one Java string with two escapes in it; compare the halves the
    # escaping leaves alone.
    for fragment in images_to_stack.CONCATENATE_HINT.split("\n"):
        if fragment.strip():
            assert fragment in line_of(text, 70)
    assert "rgb = " + str(images_to_stack.RGB) in line_of(text, 14)
    for name in images_to_stack.METHODS:
        assert name in line_of(text, 16)


# -------------------------------------------------- 3. the refusal, driven and both ways
def test_on_the_reference_precondition_the_row_refuses_without_the_suffix(tmp_path):
    """**The measured arm, driven.** `command_survey.precondition` stages ADR 0014's own
    `reset` — a blank `second` and then the specimen — so the id list is two long and one of
    the two is a 17-slice stack. Nothing but `:71` with an empty `msg` passes this.
    """
    cs.precondition("a", tmp_path / "its-a")
    suppress_dialogs()
    assert len(WindowManager.get_id_list()) == 2
    IJ.logs.clear()
    images_to_stack.ImagesToStack().run("")
    line = logged()
    assert line == images_to_stack.ERROR_TITLE + ": " + images_to_stack.NOT_ENOUGH
    assert macro.aborted()


def test_two_stacks_and_no_flat_image_appends_the_suffix_the_cell_lacks():
    """`:69`'s `stackCount>1`, which is the term the reference's cell answers *no* to. With
    both open images stacks the same refusal carries a strictly longer message — so the
    absent suffix in the committed cell is evidence and not silence."""
    gray("one", 8, 8, depth=3)
    gray("two", 8, 8, depth=4)
    suppress_dialogs()
    images_to_stack.ImagesToStack().run("")
    line = logged()
    assert line.endswith(images_to_stack.CONCATENATE_HINT)
    assert images_to_stack.NOT_ENOUGH in line


def test_one_stack_and_one_flat_image_is_the_specimen_shape_and_has_no_suffix():
    """The reference's own arithmetic, on images built here rather than on the precondition:
    `count` reaches 1 and `stackCount` reaches 1, so `:69` is false."""
    gray("flat", 8, 8)
    gray("stack", 8, 8, depth=5)
    suppress_dialogs()
    images_to_stack.ImagesToStack().run("")
    assert logged() == images_to_stack.ERROR_TITLE + ": " + images_to_stack.NOT_ENOUGH


def test_no_open_image_at_all_takes_the_first_arm_instead():
    """`:52-54`, which the reference never reaches because its precondition always has two
    windows. A different message and a different overload — one argument, so ij1 supplies
    the title."""
    suppress_dialogs()
    images_to_stack.ImagesToStack().run("")
    assert logged() == images_to_stack.NO_IMAGES


# ----------------------------------------- 4. the guard counts flat images, not windows
def test_two_flat_images_run_the_row_through_to_a_stack():
    """The other side of the finding. Same two windows, both flat, and the row does its
    work — so what stopped the reference was the specimen's depth and nothing else."""
    gray("a", 8, 8, value=3)
    gray("b", 8, 8, value=9)
    suppress_dialogs()
    images_to_stack.ImagesToStack().run("")
    assert IJ.logs == []
    built = WindowManager.get_image(WindowManager.get_id_list()[0])
    assert built.title == "Stack"
    assert built.stack_size() == 2
    volume = image_stack.stack_of(built).volume()
    assert [int(volume[z][0][0]) for z in range(2)] == [3, 9]


def test_the_dismissers_options_string_clears_all_three_checkboxes():
    """**The arm the reference would have measured had the specimen been flat**, and it is
    not the one ij1's statics describe. `getNextBoolean`'s macro branch is a *presence* test
    over the options string (`GenericDialog.java:1348-1350`), so a string naming no key
    leaves every box clear — including `Use titles as labels`, whose static is `true`.

    So `titlesAsLabels` is **false** under the harness and the stack this row would have
    built for the reference would have carried no slice labels at all. Read here off the
    instance the click leaves behind rather than argued.
    """
    gray("left", 8, 8)
    gray("right", 8, 8)
    suppress_dialogs()
    itos = images_to_stack.ImagesToStack()
    assert (itos.titles_as_labels, itos.keep, itos.bicubic) == (True, False, False)
    itos.run("")
    assert (itos.titles_as_labels, itos.keep, itos.bicubic) == (False, False, False)
    built = WindowManager.get_image(WindowManager.get_id_list()[0])
    assert [built.slice_label(n) for n in (1, 2)] == [None, None]
    assert len(WindowManager.get_id_list()) == 1        # :224-227, `keep` false


def test_titles_become_slice_labels_when_the_box_is_ticked():
    """`:158`'s ternary, through `convert` — the dialog cannot reach this arm under the
    harness's options string, which is the test above."""
    left = gray("left", 8, 8)
    right = gray("right", 8, 8)
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([left, right], 2)
    itos.keep = True
    built = itos.convert([left, right], count)
    assert [built.slice_label(n) for n in (1, 2)] == ["left", "right"]


def test_without_titles_as_labels_the_slice_label_property_is_the_fallback():
    """`:158-160` — the ternary answers null and `getProp("Slice_Label")` is what fills it.
    ij1 reads a *property*, not the image's own title, so an image with neither gets no
    label at all."""
    left = gray("left", 8, 8)
    right = gray("right", 8, 8)
    left.set_prop("Slice_Label", "from the property")
    itos = images_to_stack.ImagesToStack()
    itos.titles_as_labels = False
    count = itos.find_min_max_size([left, right], 2)
    itos.keep = True
    built = itos.convert([left, right], count)
    assert built.slice_label(1) == "from the property"
    assert built.slice_label(2) is None


def test_an_info_string_is_appended_to_the_label_after_a_newline():
    """`:161-164`. The Info arm is guarded by the label being non-null, so an image with an
    `Info` and no label contributes neither."""
    left = gray("left", 8, 8)
    left.set_property("Info", "acquired at noon")
    right = gray("right", 8, 8)
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([left, right], 2)
    itos.keep = True
    built = itos.convert([left, right], count)
    assert built.slice_label(1) == "left\nacquired at noon"


# -------------------------------------------------------------- 5. `find_min_max_size`
def test_the_target_size_is_the_two_maxima_taken_separately():
    """The reading the module docstring states: `width`/`height` are independent maxima and
    `minWidth`/`minHeight` are the smallest-**area** image's pair, so a 100x1 beside a 1x100
    asks for a 100x100 neither of them has."""
    wide = gray("wide", 100, 1)
    tall = gray("tall", 1, 100)
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([wide, tall], 2)
    assert count == 2
    assert (itos.width, itos.height) == (100, 100)
    assert (itos.min_width, itos.min_height) == (100, 1)
    assert (itos.max_width, itos.max_height) == (100, 1)
    assert itos.min_size == itos.max_size == 100


def test_one_indexed_image_promotes_the_whole_stack_to_rgb_in_either_order():
    """`:261-262` assigns unconditionally where `:267` only ever raises, and `rgb` is 33."""
    indexed = gray("indexed", 4, 4)
    indexed._set_type(image_plus.COLOR_256)
    floats = gray("floats", 4, 4, dtype=np.float32)
    for order in ([indexed, floats], [floats, indexed]):
        itos = images_to_stack.ImagesToStack()
        itos.find_min_max_size(list(order), 2)
        assert itos.stack_type == images_to_stack.RGB


def test_the_deepest_plain_type_wins_when_no_image_is_indexed():
    eight = gray("eight", 4, 4)
    sixteen = gray("sixteen", 4, 4, dtype=np.uint16)
    itos = images_to_stack.ImagesToStack()
    itos.find_min_max_size([eight, sixteen], 2)
    assert itos.stack_type == 16


def test_a_differing_calibration_clears_the_one_the_first_image_supplied():
    """`:283-284`, the fifth caller of `Calibration.equals` in 1.54p — and the only one that
    asks about two *different* images rather than about an edit to one."""
    first = gray("first", 4, 4)
    second = gray("second", 4, 4)
    itos = images_to_stack.ImagesToStack()
    itos.find_min_max_size([first, second], 2)
    assert itos.cal2 is not None
    second.calibration.pixel_width = 2.5
    itos.find_min_max_size([first, second], 2)
    assert itos.cal2 is None


def test_the_filter_compacts_the_array_in_place_and_returns_the_survivors():
    """`:285`'s `images[index++] = images[i]`, which is why the second call at `:119` can
    walk its own output."""
    keep = gray("keep-me", 4, 4)
    drop = gray("other", 4, 4)
    images = [keep, drop, None]
    itos = images_to_stack.ImagesToStack()
    itos.filter = "keep"
    assert itos.find_min_max_size(images, 2) == 1
    assert images[0] is keep


# ------------------------------------------------------------------------ 6. `convert`
def test_a_smaller_image_is_centred_by_the_default_method():
    """`:196-198`'s two integer divisions. A 4x4 inside an 8x8 lands at (2,2)."""
    big = gray("big", 8, 8, value=0)
    small = gray("small", 4, 4, value=5)
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([big, small], 2)
    itos.keep = True
    built = itos.convert([big, small], count)
    plane = image_stack.stack_of(built).get_processor(2)
    assert int(plane.pixels[2, 2]) == 5
    assert int(plane.pixels[0, 0]) == 0
    assert int(plane.pixels.sum()) == 5 * 16


def test_the_top_left_method_puts_it_in_the_corner_instead():
    big = gray("big", 8, 8, value=0)
    small = gray("small", 4, 4, value=5)
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([big, small], 2)
    itos.method = images_to_stack.COPY_TOP_LEFT
    itos.keep = True
    built = itos.convert([big, small], count)
    plane = image_stack.stack_of(built).get_processor(2)
    assert int(plane.pixels[0, 0]) == 5
    assert int(plane.pixels[7, 7]) == 0


def test_a_fill_colour_paints_the_new_processor_before_the_insert():
    """`:191-194`, and `decode` is what turns the dialog's third string field into it."""
    big = gray("big", 8, 8, value=0)
    small = gray("small", 4, 4, value=5)
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([big, small], 2)
    itos.fill_color = images_to_stack.decode("white", None)
    itos.keep = True
    built = itos.convert([big, small], count)
    plane = image_stack.stack_of(built).get_processor(2)
    assert int(plane.pixels[0, 0]) == 255
    assert int(plane.pixels[2, 2]) == 5


def test_the_scale_methods_resize_rather_than_pad():
    """`:134-139` choose the target and `:203-207` reach it. `SCALE_SMALL` takes the
    smallest-area image's own pair, so nothing is padded and nothing is cropped."""
    big = gray("big", 8, 8, value=7)
    small = gray("small", 4, 4, value=5)
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([big, small], 2)
    itos.method = images_to_stack.SCALE_SMALL
    itos.width, itos.height = itos.min_width, itos.min_height
    itos.keep = True
    built = itos.convert([big, small], count)
    assert (built.width, built.height) == (4, 4)
    assert built.stack_size() == 2


def test_an_overlay_rides_across_with_its_position_set_to_the_slice():
    """`:212-219`, which is reached only on the equal-size arm — a padded or scaled image
    loses its overlay, because `:183-208` never looks at one."""
    from pyfiji.ij1.roi import Roi

    first = gray("first", 8, 8)
    second = gray("second", 8, 8)
    first.set_overlay([Roi(1, 2, 3, 4)])
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([first, second], 2)
    itos.keep = True
    built = itos.convert([first, second], count)
    assert built.overlay is not None
    assert len(built.overlay) == 1
    assert built.overlay[0].position == 1


def test_the_file_info_ij1_hands_the_new_stack_is_the_first_sources_own_object():
    """`:236-239` — **ij1 does not clone it.** `:150` takes `images[0]`'s `FileInfo` and
    `:237-238` write through to it, so with `Keep source images` ticked the first source
    image's own recorded file name is blanked. `ij1/duplicator.py:1337` is the contrast:
    `Duplicator.java:2659` really does call `fi.clone()`.

    `:151`'s guard is the other half — a `FileInfo` with no directory is dropped before the
    loop, which is what `getOriginalFileInfo`'s lazy URL arm produces.
    """
    from pyfiji.ij1.opener import FileInfo

    first = gray("first", 4, 4)
    second = gray("second", 4, 4)
    first.file_info = FileInfo(directory="/tmp/", file_name="first.tif")
    second.file_info = FileInfo(directory="/tmp/", file_name="second.tif")
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([first, second], 2)
    itos.keep = True
    built = itos.convert([first, second], count)
    assert built.file_info is first.file_info
    assert first.file_info.file_name == ""
    assert first.file_info.n_images == 2
    assert first.file_info.pixels is None


def test_two_sources_from_different_directories_drop_the_file_info_entirely():
    """`:165-168`, and `:151` for the no-directory case."""
    from pyfiji.ij1.opener import FileInfo

    first = gray("first", 4, 4)
    second = gray("second", 4, 4)
    first.file_info = FileInfo(directory="/one/", file_name="first.tif")
    second.file_info = FileInfo(directory="/two/", file_name="second.tif")
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([first, second], 2)
    itos.keep = True
    assert itos.convert([first, second], count).file_info is None
    first.file_info = FileInfo(directory=None, file_name="first.tif")
    assert itos.convert([first, second], count).file_info is None


def test_an_empty_count_answers_none_and_shows_nothing():
    """`:229-230`, which is what the missing `return` at `:122` walks into."""
    only = gray("only", 8, 8)
    itos = images_to_stack.ImagesToStack()
    itos.width, itos.height = 8, 8
    assert itos.convert([only], 0) is None


def test_a_sixteen_bit_result_carries_the_range_the_loop_accumulated():
    """`:232-233`, and the range is read at `:156-157` **before** the type switch — so it
    describes the inputs and not the converted planes."""
    first = gray("first", 4, 4, dtype=np.uint16, value=100)
    second = gray("second", 4, 4, dtype=np.uint16, value=900)
    first.set_display_range(100, 500)
    second.set_display_range(0, 900)
    itos = images_to_stack.ImagesToStack()
    count = itos.find_min_max_size([first, second], 2)
    itos.keep = True
    built = itos.convert([first, second], count)
    assert built.display_range() == (0.0, 900.0)


# -------------------------------------------------------------- 7. `exclude`, 8. `decode`
def test_exclude_is_a_substring_test_and_a_null_filter_excludes_nothing():
    itos = images_to_stack.ImagesToStack()
    assert itos.exclude("anything") is False
    itos.filter = "ell"
    assert itos.exclude("hello") is False
    assert itos.exclude("goodbye") is True
    assert itos.exclude(None) is False


@needs_tree
def test_the_star_is_the_one_wildcard_and_it_is_read_as_no_filter():
    """`:116-117` — `""` and `"*"` both become null, so `exclude` never sees either."""
    text = java("plugin/ImagesToStack.java")
    assert 'filter.equals("*")' in line_of(text, 116).replace(" ", "")


def test_decode_answers_the_named_colours_the_hex_forms_and_the_default():
    """`Colors.java:150-171`. The named half is `roi_defaults_dialog.get_color`'s, which is
    why `"lightgray"` is not plain grey and `"greyhound"` is."""
    from pyfiji.ij1 import roi_defaults_dialog

    assert images_to_stack.decode("white", None) == (255, 255, 255)
    assert images_to_stack.decode("lightgray", None) == roi_defaults_dialog._awt("lightgray")
    assert images_to_stack.decode("#80ff00", None) == (0x80, 0xFF, 0x00)
    assert images_to_stack.decode("0x80ff00", None) == (0x80, 0xFF, 0x00)
    assert images_to_stack.decode("ff80ff00", None) == (0x80, 0xFF, 0x00)
    assert images_to_stack.decode("", None) is None
    assert images_to_stack.decode(None, None) is None
    assert images_to_stack.decode("zzzz", "fallback") == "fallback"
    assert images_to_stack.decode("12345", "fallback") == "fallback"


# ------------------------------------------------ 9. four readings of ij1's own source
@needs_tree
def test_the_two_dead_locals_are_written_and_never_read():
    """`:50`'s `scale` and `:282`'s `cal`, both assigned once and read nowhere — which is why
    neither has a Python statement. Derived by counting occurrences in the method's own text
    rather than asserted."""
    text = java("plugin/ImagesToStack.java")
    assert re.search(r"boolean\s+scale\s*=\s*false", line_of(text, 50))
    body = "\n".join(text.split("\n")[49:144])
    assert len(re.findall(r"\bscale\b", body)) == 1
    assert "Calibration cal = images[i].getCalibration();" in line_of(text, 282)
    sizes = "\n".join(text.split("\n")[245:288])
    assert len(re.findall(r"(?<![a-zA-Z])cal(?![a-zA-Z0-9_])", sizes)) == 1


@needs_tree
def test_the_empty_filter_result_is_not_followed_by_a_return():
    """`:120-123`. The three lines after the notice close two blocks and open none, so the
    row falls through to `:134` — which is the reading that makes `:229-230` reachable."""
    text = java("plugin/ImagesToStack.java")
    assert "IJ.error" in line_of(text, 121)
    assert "return" not in "".join(line_of(text, n) for n in (121, 122, 123))


@needs_tree
def test_the_rgb_sentinel_sits_above_every_bit_depth_it_is_compared_with():
    """`:14`'s 33, `:266`'s remap of 24 onto it and `:267`'s `>` — together the reason an
    indexed image cannot be demoted by a deeper one."""
    text = java("plugin/ImagesToStack.java")
    assert "type = rgb" in line_of(text, 266)
    assert "type>stackType" in line_of(text, 267).replace(" ", "")
    assert images_to_stack.RGB > 32


@needs_tree
def test_calibration_equals_has_five_callers_in_1_54p_and_this_class_is_one():
    """**The figure `ij1/calibration.py` used to get wrong.** Its docstring said four and
    named `ScaleDialog`, `ImageProperties`, `Calibrator` and `FFTMath`; `:283` is the fifth.
    Derived by grep over the pinned tree, so the sentence has an oracle rather than a
    reading."""
    pattern = re.compile(r"\)\.equals\(cal|\w+\.equals\(cal")
    callers = sorted({
        path.name for path in IJ1.rglob("*.java")
        if any(pattern.search(line) and "getXUnit" not in line and "getYUnit" not in line
               and "getZUnit" not in line and "DEFAULT_VALUE_UNIT" not in line
               for line in io.open(path, encoding="utf-8", errors="replace"))
    })
    assert callers == ["Calibrator.java", "FFTMath.java", "ImageProperties.java",
                       "ImagesToStack.java", "ScaleDialog.java"]
    doc = io.open(ROOT / "src" / "pyfiji" / "ij1" / "calibration.py",
                  encoding="utf-8").read()
    assert "Five callers in ij1" in doc
    assert "ImagesToStack:283" in doc


# --------------------------------------------------------------- 10. the static door
def test_the_static_run_skips_the_guard_the_menu_row_stops_on():
    """`:39-43`. One image is legal through this door and the `count<2` refusal is
    unreachable from it, which is the whole difference between the two `run`s."""
    only = gray("only", 4, 4, value=6)
    built = images_to_stack.run([only])
    assert built.stack_size() == 1
    assert built.title == "Stack"
    assert IJ.logs == []
