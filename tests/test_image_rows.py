"""`Image`'s two remaining invariant rows — #319.

`docs/wayfinder/image-rows.md` is the reading. This file is the evidence: every figure that
document states about a cell is read back off `docs/wayfinder/command-effects.tsv` here, every
citation into ij1 is checked against the pinned 1.54p tree under `build/ij1src/`, and every
piece of arithmetic the two classes compute before they stop is graded against ij1's own rules
rather than against a number typed twice.

**Both rows refuse**, so neither can be graded by running it. What can be graded is what each
one had computed when it stopped, what the cell says the reference saw, and — for
`Show Info...` — that its refusal's census of *other* absences is true in both directions.

`ImageProperties`' post-OK writes are a third thing again: `apply_properties` is reachable in
principle and is a fixed point on both reference specimens, which is the only assertion in this
file that stands where a measured behaviour would.
"""
from __future__ import annotations

import csv
import inspect
import math
import pathlib
import re

import numpy as np
import pytest

from pyfiji.ij1 import (analyzer, generic_dialog, gui, image_info, image_properties,
                        lut, macro, opener, overlay, roi, scale_dialog, thread_lister)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.executer import COMMANDS, MECHANISM_GAPS, NeedsMechanism
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.plugin_filter import DOES_ALL, NO_CHANGES
from pyfiji.ij1.shortfall import NotTranscribed

ROOT = pathlib.Path(__file__).resolve().parents[1]
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
INFO_JAVA = IJ1 / "plugin" / "ImageInfo.java"
PROPS_JAVA = IJ1 / "plugin" / "filter" / "ImageProperties.java"

#: The ticket's two owned paths, from the issue body's `pyfiji-ticket-paths` marker.
OWNED = ("Image > Properties...", "Image > Show Info...")


def cells():
    """`paths -> (row, line number)` for the two rows, off the committed reference."""
    with EFFECTS.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        out = {}
        for lineno, row in enumerate(reader, start=2):
            if row["paths"] in OWNED:
                out[row["paths"]] = (row, lineno)
    return out


def java_lines(path):
    """One file of the pinned tree as a 1-based list, so a `:NNN` citation can be graded."""
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def specimen_a():
    """ADR 0014's first precondition — `img=64x64x17:8bit`, uncalibrated.

    Built from the cell's own `pre_a` term rather than from three numbers typed here; see
    `test_the_two_specimens_are_the_shapes_the_cells_precondition_states`.
    """
    return ImagePlus("s.tif", np.zeros((17, 64, 64), np.uint8))


def specimen_b():
    """ADR 0014's second — `img=96x64x16:16bit`, uncalibrated."""
    return ImagePlus("s.tif", np.zeros((16, 64, 96), np.uint16))


# --------------------------------------------------------------------------- the two rows


def test_one_row_runs_now_and_the_other_still_refuses():
    """~~*"The ticket's criterion ... each label is in the registry, under
    `NeedsMechanism`"*~~ — half of it, since
    [#525](https://github.com/aseeber/PyFiji/issues/525) built `GenericDialog.addToSameRow`
    and `Properties...` became a `MENU_ROWS` entry. Both halves are still asserted, because
    the pair is what this file is about: two rows of one menu that stopped for two unrelated
    reasons, and only one of the two reasons has been paid."""
    assert COMMANDS["Properties..."][0] is image_properties.ImageProperties
    assert "Properties..." not in MECHANISM_GAPS
    assert COMMANDS["Show Info..."][0] is NeedsMechanism
    assert "Show Info..." in MECHANISM_GAPS


def test_the_row_that_still_refuses_names_the_window_and_not_the_widget():
    """§0's table, with one line of it struck. The ticket's shape was **no new vocabulary** —
    one row stopping on the widget `Edit ▸ Selection ▸ Enlarge...` already waited on, the
    other on the window twenty-five labels already wait on — and that is exactly why the
    first half could be paid by a ticket about neither row: the two labels on
    `addToSameRow` were `Enlarge...` and this one, and they landed together."""
    assert "non-image top-level window" in MECHANISM_GAPS["Show Info..."]
    assert MECHANISM_GAPS["Show Info..."] is image_info.NOT_TRANSCRIBED_SENTENCE
    assert not hasattr(GenericDialog, "SAME_ROW_ABSENT"), \
        "the constant was deleted rather than kept struck -- dead vocabulary"


def test_the_surviving_refusal_sentence_quotes_no_other_mechanisms_name():
    """#314's rule, which `command_survey.mechanism_named` enforces by first-match-wins.
    `ImageInfo`'s census names eight absences, any one of which could have been spelled in
    the sentence instead of referred to.

    `addToSameRow` stays in the forbidden list after #525 built it, and that is deliberate:
    the rule is about *spelling another mechanism's name*, and a name that has retired is one
    `mechanism_named` no longer has a pattern for — so a sentence mentioning it would now
    file the row under nothing at all, which is worse than filing it under the wrong entry.
    """
    for forbidden in ("addToSameRow", "addPanel", "MultiLineLabel", "displayed ResultsTable",
                      "ij.macro.Interpreter", "ij.io.FileOpener", "ij.gui.RoiProperties"):
        assert forbidden not in MECHANISM_GAPS["Show Info..."], forbidden


def test_the_two_cells_are_where_the_prose_says_they_are():
    """Both module docstrings and `docs/wayfinder/image-rows.md` cite a line number of
    `command-effects.tsv`. A citation nothing checks is the class of claim this repository does
    not trust, so the two are read back off the file."""
    at = {paths: lineno for paths, (_row, lineno) in cells().items()}
    assert at["Image > Show Info..."] == 164
    assert at["Image > Properties..."] == 165


def test_properties_moved_nothing_on_either_specimen():
    """§2. `Properties...` is `--pane tier`'s `silent` predicate, and the prose reads it as a
    completed click rather than an early return."""
    row = cells()["Image > Properties..."][0]
    assert row["outcome_a"] == "OK" and row["outcome_b"] == "OK"
    assert row["after_a"] == "-" and row["obs_a"] == "-"
    assert row["after_b"] == "-" and row["obs_b"] == "-"


def test_show_info_moved_exactly_one_window_and_nothing_else():
    """§2. The cell's `after` term is a window list and its `obs` term is the same list with
    the Results window promoted — so the whole of what the reference saw is one text window
    named for the specimen, which is what `NOT_TRANSCRIBED_SENTENCE` files the row under."""
    row = cells()["Image > Show Info..."][0]
    assert row["outcome_a"] == "OK" and row["outcome_b"] == "OK"
    for after in (row["after_a"], row["after_b"]):
        assert after == "wins=Results|Info for s.tif"
    for obs in (row["obs_a"], row["obs_b"]):
        assert obs == "wins=Results>Results|Info for s.tif"
    # The title the cell shows is this module's constant plus the specimen's own name, which
    # is the one term of the window `command-effects.tsv` can grade.
    assert image_info.WINDOW_TITLE_PREFIX + "s.tif" in row["after_a"]


def test_the_two_specimens_are_the_shapes_the_cells_precondition_states():
    """The specimens this file builds come off the cell's `pre` terms, so a reference
    re-measured on a different image cannot leave the fixtures behind quietly."""
    row = cells()["Image > Properties..."][0]
    assert "img=64x64x17:8bit" in row["pre_a"]
    assert "img=96x64x16:16bit" in row["pre_b"]
    a, b = specimen_a(), specimen_b()
    assert (a.width, a.height, a.stack_size()) == (64, 64, 17)
    assert (b.width, b.height, b.stack_size()) == (96, 64, 16)


def test_both_rows_are_hard_coded_menu_items_rather_than_props_rows():
    """§1. `MENU_GAPS` in both modules cites `Menus.java` where most of this package cites an
    `IJ_Props.txt` key, and the reason is that ij1 builds the `Image` menu by hand."""
    menus = java_lines(IJ1 / "Menus.java")
    assert 'addPlugInItem(image, "Show Info...", "ij.plugin.ImageInfo"' in menus[172]
    assert ('addPlugInItem(image, "Properties...", "ij.plugin.filter.ImageProperties"'
            in menus[173])


# ------------------------------------------------- Show Info...: the census of absences


def test_every_cited_line_of_imageinfo_really_carries_the_token():
    """`ABSENT_ABOVE_THE_WINDOW`, graded from the ij1 end. The pairs carry a token as well as
    a line for exactly this: a bare line number cites nothing a test can check."""
    lines = java_lines(INFO_JAVA)
    for name, sites, _ruling, _why in image_info.ABSENT_ABOVE_THE_WINDOW:
        for lineno, token in sites:
            assert 1 <= lineno <= len(lines), (name, lineno)
            assert token in lines[lineno - 1], (name, lineno, token, lines[lineno - 1])


#: One probe per entry of `ABSENT_ABOVE_THE_WINDOW`, and they are per-entry rather than
#: derived because the nine absences are not one kind of thing: two are missing methods on a
#: class this package has, four are classes ADR 0007 declined outright, one is a module-level
#: function, one is a whole object ADR 0002 put in `ui/`, and one is a third party's class
#: loaded by reflection. A single mechanical rule over all nine would be a rule that fits none
#: of them.
def _absent_probes():
    return {
        "IJ.getInstance": lambda: (
            not hasattr(image_info, "get_instance")
            and not any(hasattr(m, "get_instance")
                        for m in (__import__("pyfiji.ij1.ij", fromlist=["x"]),
                                  __import__("pyfiji.ij1.imagej", fromlist=["x"])))),
        "ImagePlus.getPropsInfo": lambda: not hasattr(ImagePlus, "get_props_info"),
        "Overlay.size": lambda: not hasattr(overlay, "Overlay"),
        "Roi.getTypeAsString": lambda: not hasattr(roi.Roi, "get_type_as_string"),
        "ij.gui.RotatedRectRoi": lambda: not any(
            hasattr(roi, n) for n in ("RotatedRectRoi", "EllipseRoi", "PointRoi", "Line")),
        # **Narrowed by [#599](https://github.com/aseeber/PyFiji/issues/599)**, and the probe
        # had to move with it or it would have gone on passing by a naming accident. That
        # ticket built `gui.screen_bounds`, so `not hasattr(gui, "get_screen_bounds")` — this
        # probe's old body — would still be true and would be saying nothing: PyFiji spells
        # the seam without the `get`, the way `max_window_bounds` is spelled. What is actually
        # absent is the **argument**: `ImageInfo.java:378` asks for the screen the *image*
        # window is on and the seam answers for the main window, taking no component. So the
        # probe is on the signature, which is the thing the entry's reason now names.
        "GUI.getScreenBounds": lambda: (
            not hasattr(gui, "get_screen_bounds")
            and list(inspect.signature(gui.screen_bounds).parameters) == []),
        "Interpreter.getInstance": lambda: not hasattr(macro, "Interpreter"),
        # Probed through the module that *already* refuses on the same `getExifData`, so this
        # entry is checked against a live refusal rather than against the absence of a name in
        # the module that declares it.
        "Exif_Reader": lambda: _refuses(
            opener._refuse_exif_rotation, b"\xff\xd8\xff\xe1\x00\x08Exif\x00\x00"),
    }


def _refuses(call, *args):
    """Whether a call raises `NotTranscribed` — the strongest form an absence probe takes."""
    try:
        call(*args)
    except NotTranscribed:
        return True
    return False


def test_every_named_absence_really_is_absent_in_this_package():
    """`ABSENT_ABOVE_THE_WINDOW`, graded from the PyFiji end — the half that rots. A census of
    absences goes stale the day somebody builds one of them, and a stale census inside a live
    refusal sentence is a false green of the worst kind: it *claims* a shortfall."""
    probes = _absent_probes()
    for name, _sites, _ruling, _why in image_info.ABSENT_ABOVE_THE_WINDOW:
        assert name in probes, f"{name} has no absence probe"
        assert probes[name](), f"{name} is no longer absent -- take it out of the census"


def test_the_census_has_a_probe_for_every_entry_and_no_spare_ones():
    """The pair of tests above is only an oracle if the two sets are the same set."""
    names = {name for name, _s, _r, _w in image_info.ABSENT_ABOVE_THE_WINDOW}
    assert names == set(_absent_probes())


def test_the_two_counts_the_refusal_states_are_the_tables_own():
    """The sentence says *eight collaborators* and *five made permanent by a named ruling*.
    Both are read off the table rather than typed into the sentence twice — which is the
    property the sentence is worth having at all, and which already earned its keep: this file
    was written claiming nine, and `test_every_named_absence_really_is_absent_in_this_package`
    found that `CompositeImage.getModeAsString` is **built**, at
    `ij1/composite_image.py:391`. A census of absences with no oracle would have shipped that
    claim inside a live refusal sentence."""
    table = image_info.ABSENT_ABOVE_THE_WINDOW
    assert len(table) == 8
    assert len({name for name, _s, _r, _w in table}) == 8
    ruled = [name for name, _s, ruling, _w in table if ruling is not None]
    assert len(ruled) == 5
    assert "eight collaborators" in image_info.NOT_TRANSCRIBED_SENTENCE
    assert "five of them" in image_info.NOT_TRANSCRIBED_SENTENCE
    # The name that left the census, asserted as present so the story above cannot rot either.
    from pyfiji.ij1 import composite_image

    assert callable(composite_image.mode_as_string)
    assert "getModeAsString" in composite_image.mode_as_string.__doc__


def test_the_row_refuses_at_the_window_and_the_class_door_says_the_same_sentence():
    """`profiler._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, so a second spelling in the method body is
    how the two drift."""
    with pytest.raises(NotTranscribed) as caught:
        image_info.ImageInfo().run("")
    assert str(caught.value) == f"PyFiji has no {image_info.NOT_TRANSCRIBED_SENTENCE} yet"


def test_the_refusal_is_above_the_fork_so_no_current_image_is_read():
    """`run`'s two arms both end at a `TextWindow`, so the raise sits above
    `WindowManager.getCurrentImage()` rather than inside either arm — a row that answers
    nothing should not be querying the window manager on the way to saying so."""
    source = inspect.getsource(image_info.ImageInfo.run)
    body = source.split('"""')[-1]
    assert "current_image" not in body
    assert "_refuse()" in body


# --------------------------------------------------- Show Info...: the five transcriptions


def test_d2s_is_the_classs_own_and_not_ij_d2s():
    """`:532-534`. The private static asks the number how many decimals it needs; `IJ.d2s`
    with one argument is two for everything. Fourteen of `getInfo`'s lines take the first."""
    from pyfiji.ij1.ij import d2s as ij_d2s

    assert image_info.d2s(1.0) == "1"
    assert ij_d2s(1.0) == "1.00"
    assert image_info.d2s(0.1625) == "0.1625"
    assert image_info.d2s(0.0) == "0"


def test_d2s_uses_the_same_decimal_places_rule_the_other_two_homes_use():
    """The function is imported from `ij1/scale_dialog.py` rather than copied, and
    `ij1/roi_enlarger.py:119` holds the **two**-argument overload — a different function. This
    asserts the three homes really are two functions and not three copies of one."""
    assert image_info.get_decimal_places is scale_dialog.get_decimal_places
    from pyfiji.ij1 import roi_enlarger

    assert roi_enlarger.get_decimal_places is not scale_dialog.get_decimal_places
    assert len(inspect.signature(roi_enlarger.get_decimal_places).parameters) == 2
    assert len(inspect.signature(scale_dialog.get_decimal_places).parameters) == 1


@pytest.mark.parametrize("color,inverted,expected", (
    (False, False, "grayscale LUT"),
    (True, False, "color LUT"),
    (False, True, "inverting grayscale LUT"),
    (True, True, "inverting color LUT"),
))
def test_get_lut_info_stacks_its_two_prefixes_in_one_order(color, inverted, expected):
    """`:486-495`. Four outputs from two booleans, and `"color inverting LUT"` is not one of
    them — the inverting prefix always goes outermost."""
    assert image_info.get_lut_info(color, inverted) == expected


def test_get_display_ranges_caps_at_seven_channels_and_says_nothing_about_it():
    """`:497-510`. The one place in the whole text where the output is not a function of the
    input: an eight-channel composite prints seven ranges and no note that one is missing."""
    luts = [lut.Lut(np.zeros((256, 3), np.uint8), float(i), float(i) + 10)
            for i in range(9)]
    out = image_info.get_display_ranges(luts)
    assert out.startswith("Display ranges\n")
    assert len(out.splitlines()) == 1 + 7
    assert "  7: 6-16\n" in out
    assert "  8:" not in out


def test_get_display_ranges_answers_the_empty_string_for_a_null_lut_array():
    """`:499-500`. **Not** the header with no rows under it — no arm of ij1 produces that
    second string, and a reader checking would want to know."""
    assert image_info.get_display_ranges(None) == ""
    assert image_info.get_display_ranges([]) == "Display ranges\n"


def test_get_image_properties_skips_four_keys_and_one_of_them_is_printed_elsewhere():
    """`:544-546`. `LUT.nameKey` is skipped here and printed four hundred lines later under
    `LUT name:` (`:247-249`), so the skip is a de-duplication rather than a suppression."""
    assert lut.NAME_KEY in image_info.SKIPPED_PROPERTIES
    assert image_info.SKIPPED_PROPERTIES == (lut.NAME_KEY, "UniqueName",
                                             "ShowInfo", "Slice_Label")
    props = (lut.NAME_KEY, "Fire", "UniqueName", "x", "ShowInfo", "1",
             "Slice_Label", "z", "Comment", "kept")
    assert image_info.get_image_properties(props) == "Comment: kept\n"
    lines = java_lines(INFO_JAVA)
    assert "LUT name: " in lines[248]


def test_get_image_properties_summarises_a_long_value_by_its_own_length():
    """`:547-550`. The test is `value.length()<80`, so exactly 80 is summarised and 79 is
    printed — and the key is still printed in full beside the summary."""
    assert image_info.get_image_properties(("Info", "x" * 79)) == "Info: " + "x" * 79 + "\n"
    assert image_info.get_image_properties(("Info", "x" * 80)) == "Info: <80 characters>\n"
    assert image_info.PROPERTY_VALUE_LIMIT == 80


def test_get_image_properties_has_two_nulls_and_the_caller_cannot_tell_them_apart():
    """`:539-540` for an image with no properties, `:553` for one whose every property was
    skipped. `getImageInfo:77` tests the result once and treats both the same, so `None` is
    returned for both here — an empty string would be a third state ij1 does not have."""
    assert image_info.get_image_properties(()) is None
    assert image_info.get_image_properties((lut.NAME_KEY, "Fire")) is None


def test_properties_come_out_in_the_hashtables_order_and_not_the_dicts():
    """The order is `image_plus.properties_as_array`'s, which reproduces a `Hashtable`
    enumeration and reaches the file — that method's docstring cites the `stack8lbl` specimen,
    where ij1 writes `beta|two|alpha|one` for properties **added** alpha then beta. So these
    lines come out in the reverse of the order they were set, and a reader expecting a Python
    dict's insertion order would read the block backwards."""
    imp = specimen_a()
    imp.set_prop("alpha", "1")
    imp.set_prop("beta", "2")
    assert image_info.get_image_properties(
        imp.properties_as_array()) == "beta: 2\nalpha: 1\n"


def test_the_window_size_is_a_function_of_the_text_and_has_three_outcomes():
    """`run:26-31`. Each of the three is a claim about the text rather than about the image."""
    assert image_info.window_size("x" + image_info.SEPARATOR) == image_info.WINDOW_WIDE
    assert image_info.window_size("No selection\n") == image_info.WINDOW_SHORT
    assert image_info.window_size("Rectangle Selection\n") == image_info.WINDOW_TALL
    assert image_info.WINDOW_WIDE == (450, 600)
    assert image_info.WINDOW_SHORT == (400, 500)
    assert image_info.WINDOW_TALL == (400, 500 + 130)


def test_the_separator_test_is_four_hyphens_and_the_separator_is_forty_four():
    """The finding a reading of the constants alone would miss: any property value holding
    four hyphens takes the wide arm with no metadata block present at all."""
    assert image_info.SEPARATOR.count("-") == 44
    assert image_info.window_size("Comment: ----\n") == image_info.WINDOW_WIDE


def test_the_two_window_tests_are_ordered_and_the_first_one_wins():
    """`:26` before `:29`, so a text with both is 450x600 — wider than either other arm and
    taller than only the one it displaced. `WINDOW_TALL` is the tallest of the three, which is
    the ordering a reading of `run`'s two lines alone would get backwards."""
    both = image_info.SEPARATOR + "No selection\n"
    assert image_info.window_size(both) == image_info.WINDOW_WIDE
    assert image_info.WINDOW_WIDE[1] > image_info.WINDOW_SHORT[1]
    assert image_info.WINDOW_WIDE[1] < image_info.WINDOW_TALL[1]
    assert image_info.WINDOW_WIDE[0] > image_info.WINDOW_TALL[0]


def test_the_no_image_arm_is_a_different_window_with_a_different_title():
    """`:57`, which is why it is a constant of its own rather than a fourth entry in the size
    table: `run:22-23` takes this arm before it has an image to name."""
    assert image_info.WINDOW_NO_IMAGE == ("Info", 600, 300)
    assert image_info.WINDOW_NO_IMAGE[0] != image_info.WINDOW_TITLE_PREFIX.strip()
    assert 'new TextWindow("Info", s, 600, 300)' in java_lines(INFO_JAVA)[56]


def test_this_row_is_a_label_on_the_queues_largest_entry():
    """§0's table. The mechanism was not invented here — `thread_lister` is one of the
    twenty-five that were already on it, and this row joins them.

    **The name said *twenty-sixth* until [#333](https://github.com/aseeber/PyFiji/issues/333)**,
    whose `File ▸ Save As ▸ Text...` made it twenty-seventh. An ordinal in a test's *name* is a
    pin nothing can update but a rename, and a rename cannot be made without touching a file the
    renaming ticket has no other business in — which is what happened here. The
    ordinal is gone and the count below is kept, because the count is what a reader of §0's table
    needs and the position never was.
    """
    from tools import command_survey

    on_the_window = [label for label, sentence in MECHANISM_GAPS.items()
                     if command_survey.mechanism_named(sentence)
                     == "a non-image top-level window"]
    assert "Show Info..." in on_the_window
    # `Threads` was asserted here from #321 until
    # [#652](https://github.com/aseeber/PyFiji/issues/652), beside
    # `thread_lister.NOT_TRANSCRIBED_SENTENCE in MECHANISM_GAPS.values()`. Both are gone
    # because the row runs: #646's R1 drops the `java.lang.ThreadGroup` its sentence named
    # second rather than refusing on it. **The sibling this test was arranged against was
    # freed by a ruling and this row was not** -- `Show Info...`' eight collaborators are
    # still above its window, which is the distinction every fall below has failed to touch
    # and the first one a *ruling* has failed to touch as well. Its own runtime lines are
    # [#653](https://github.com/aseeber/PyFiji/issues/653) under the same R1, so the next
    # landing on this entry may be the one that does.
    assert "Threads" not in on_the_window
    # **26 -> 27 with [#333](https://github.com/aseeber/PyFiji/issues/333)**, whose
    # `File ▸ Save As ▸ Text...` is the entry's fourth `ij.text.TextWindow` and its first label
    # to name two window classes at once.
    # **27 -> 28 with [#338](https://github.com/aseeber/PyFiji/issues/338)**, whose
    # `Plugins ▸ Shortcuts ▸ List Shortcuts` is the fifth, and the one that stands closest to
    # this row: `ImageInfo.showInfo` constructs a `TextWindow` at `:526` and
    # `CommandLister.showList` at `:83`, two rows away from each other in this entry and one
    # statement away from each other in ij1.
    # **28 -> 31 with [#451](https://github.com/aseeber/PyFiji/issues/451)**, and the three are
    # one window: `ij.plugin.frame.ContrastAdjuster`'s `Brightness/Contrast...`,
    # `Window/Level...` and `Color Balance...` are three titles of one `java.awt.Dialog` its
    # own constructor builds. They stand furthest from this row of anything on the entry —
    # `ImageInfo.showInfo` finishes a 360-line string and *then* wants a window, where those
    # three want theirs before `run(String)` has read its argument.
    # **31 -> 32 with [#452](https://github.com/aseeber/PyFiji/issues/452)**, whose
    # `Image ▸ Adjust ▸ Threshold...` is the fourth `ij.plugin.frame.PlugInDialog` class on the
    # entry and stands where those three do: `ThresholdAdjuster`'s window is `super("Threshold")`
    # at `:74`, built before `:76` has asked what kind of image is open. It differs from them in
    # one way this row's own reading cares about — the class overrides no `run(String)` at all,
    # so unlike `ContrastAdjuster` there is no second method for the refusal to be above.
    # **32 -> 31 with [#483](https://github.com/aseeber/PyFiji/issues/483)**, and it is the
    # entry's **first fall**: that ticket built `ij.text.TextWindow` — the class *this* row's
    # sentence names — and freed `Plugins ▸ Shortcuts ▸ List Shortcuts`, one of the five
    # labels on it. **This row is not one of them**, and its own refusal is why: it said, and
    # still says, that paying the window would not make it faithful, because the 360 lines
    # above the window reach eight collaborators this package has not got. What changed in the
    # sentence is only the noun `PyFiji has no ...` governs — the text, not the window — and
    # it still names both the class and the mechanism, which is what keeps this row here.
    # `tests/test_text_window.py` §6 is the derivation and
    # `docs/wayfinder/text-window.md` §1 is the corrected prediction.
    # **31 -> 23 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, the entry's
    # second fall and by far its largest: `ij.plugin.frame.Editor` is the third of the seven
    # window classes and the group with ten of the entry's labels. Seven rows run, one is
    # re-filed inside the entry onto Fiji's Script Editor, and one -- `Interactive
    # Interpreter...` -- leaves the entry altogether for `ij.macro.Interpreter`.
    #
    # **This row is not one of the nine**, for the reason the paragraph above gives about #483:
    # its sentence says paying the window would not make it faithful. Two consecutive window
    # classes have now been built and this row has been freed by neither, which is the claim
    # the number beside it is worth keeping for.
    # **23 -> 22 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, the entry's
    # third fall and its smallest: `ij.plugin.frame.PlugInDialog` is the fourth of the seven
    # window classes, with six of the entry's labels, and **one** of the six comes back --
    # `Image > Color > Color Picker...`. **This row is not it**, for the reason the two
    # paragraphs above give twice: its sentence says paying the window would not make it
    # faithful. Three consecutive window classes have now been built and this row has been
    # freed by none of them, which is the claim the number beside it is worth keeping for.
    # **22 -> 20 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, the entry's
    # fourth fall — and the **first that is not a window class landing at all**.
    # `ij.text.TextWindow` and `ij.plugin.frame.Editor` were built two and four tickets ago;
    # what this ticket builds is the *file* half of each (`TextWindow`'s fourth constructor,
    # `TextPanel.saveAs` and `Editor.saveAs`), and the two labels it frees — `Text File... `
    # and `Text...` — are exactly the two whose sentences named something **past** the class.
    #
    # **This row is not one of the two**, for the fourth time and now for a sharper reason than
    # the three paragraphs above give: those said *paying the window would not make it
    # faithful*, and this landing paid something that is not the window and freed two rows on
    # the strength of their own sentences. `Show Info...`' sentence names eight collaborators
    # and none of them is a file; nothing this ticket built is in its path. Four consecutive
    # falls, three window classes and one pair of methods, and this row has been freed by none.
    # **20 -> 19 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, the entry's fifth
    # fall and its smallest: `ij.plugin.frame.RoiManager` is the fifth of the seven window
    # classes and it had exactly **one** of the entry's labels, `Analyze ▸ Tools ▸ ROI
    # Manager...`. So this fall is a whole window class's group emptying by one row, where
    # #495's emptied by nine — the entry's labels are not evenly spread over its classes and
    # this is the extreme of that.
    #
    # **This row is not it**, for the fifth time, and the reason has stopped being worth
    # re-stating and started being worth counting: five consecutive falls, four window classes
    # and one pair of methods, and `Show Info...` has been freed by none of them. Its sentence
    # names eight collaborators above the window; a window landing can only ever free a row
    # whose sentence stops **at** the window, and five landings have now demonstrated that
    # without one of them being about this row.
    #
    # **19 -> 17 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, and this row is
    # not it for the **sixth** time — the first fall where two window classes' groups move at
    # once and still not this one. Six consecutive falls now, and the count has become the
    # argument: `Show Info...`' sentence names eight collaborators *above* the window, and a
    # window landing can only free a row whose sentence stops **at** the window. #535 is the
    # sharpest instance yet, because it freed a row whose sentence named the window **and** an
    # example past it (`Channels Tool...`' checkbox column) — so naming a second thing is not
    # what keeps this row here. What keeps it here is that its eight are real.
    # **17 -> 16 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, and this row is
    # not it for the **seventh** time. Seven consecutive falls, and the entry above's reading
    # survives the one landing that could have tested it hardest: `Synchronize Windows`'
    # sentence named the window **and** everything below it in one breath — the list, the six
    # checkboxes, the two buttons and the broadcast — and it was still freed by the window
    # landing, because every one of those is *inside* the frame rather than above it.
    # `Show Info...`' eight collaborators are above, which is the whole difference and is why
    # a count of clauses has never predicted this.
    # **16 -> 13 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, and this row
    # is not it for the **eighth** time — by three labels at once, which is the first time
    # this entry has fallen by more than two. `ContrastAdjuster`'s three sentences each
    # named the window and a list of widgets inside it, and the widgets were inside, which
    # is `Synchronize Windows`' case one entry up repeated three times on one commit.
    # `Show Info...`' eight collaborators are still *above* its window.
    # **13 -> 12 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, and this row is
    # not it for the **ninth** time -- by one label, which is the smallest this entry can
    # fall by and the complement of the entry directly above. `Threshold...`' sentence named
    # the window and then nine kinds of widget inside it (a plot canvas, two scrollbars, two
    # text fields, two choices, five checkboxes, four buttons and a worker thread), the most
    # any sentence on this entry has listed, and all nine were *inside* the frame. So three
    # consecutive landings now say the same thing at three sizes -- one, three, one -- and
    # `Show Info...`' eight collaborators are still **above** its window, which is the one
    # distinction nine falls have failed to touch.
    # **12 -> 13 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, which is this
    # entry's first **rise** since #562 and the first caused by a label *returning*:
    # `Interactive Interpreter...` left for `ij.macro.Interpreter` at #495, when the Editor
    # landed, and came back when the interpreter did. A label whose refusal names two
    # mechanisms sits under whichever is still absent, and these two classes have now taken
    # turns — so nine falls and one rise, and the rise is not a new row.
    #
    # `Show Info...`' eight collaborators are still above its window, untouched by it.
    # **13 -> 12 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, which built
    # `ij.plugin.frame.Fitter` and freed `Analyze > Tools > Curve Fitting...`. `Show Info...`
    # is still on the entry and its collaborators above it are still untouched; what left is
    # the last of `Analyze > Tools`' three.
    # 12 -> 11 with [#597](https://github.com/aseeber/PyFiji/issues/597), `Record...`.
    # **11 -> 10 with [#607](https://github.com/aseeber/PyFiji/issues/607)**: `Plugins > Macros > Interactive Interpreter...`, which ran at [#607](https://github.com/aseeber/PyFiji/issues/607) -- its class was built at #495 and what it was short of was one statement, `Editor.java:163`'s `ta.addKeyListener(this)`, described by four documents as `keyPressed:1135` when `:1135` is inside `keyReleased:1126-1137`.
    # **10 -> 9 with [#623](https://github.com/aseeber/PyFiji/issues/623)**:
    # `Edit > Options > Fonts...`, which left because its sentence named a window and the
    # thing it needed was an `ij.gui.GenericDialog` subclass built at #536. `Show Info...`
    # is still on the entry and its eight collaborators above it are still untouched; what
    # left this time is a label that was never on the right entry at all.
    # **9 -> 7 with [#631](https://github.com/aseeber/PyFiji/issues/631)**: `Control Panel...`
    # ran and `Open as Panel` re-filed onto `a preference write`, two labels in one landing.
    # `Show Info...` is still on the entry and its eight collaborators above it are still
    # untouched for the fourth landing running — which is this ledger's point, and the first
    # time it has been made against a landing that built a window class of its own.
    # **7 -> 6 with [#652](https://github.com/aseeber/PyFiji/issues/652)**: `Threads` ran
    # under #646's R1. `Show Info...` is still on the entry and its eight collaborators above
    # it are still untouched for the fifth landing running -- and this is the first of the
    # five where the landing paid **nothing**, because #483 had already built the
    # `ij.text.TextWindow` that label's sentence named and the row went on refusing. So the
    # distinction this ledger keeps making has now survived a fall it could not have caused.
    assert len(on_the_window) == 6
    # The predicate is the survey's own and not a substring test, because a label can reach
    # this name through the pattern's other two alternatives — `Script Editor` and
    # `ControlPanel` — rather than through the phrase itself.
    #
    # **1 -> 0 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, and the one that
    # left is `Interactive Interpreter...`: its sentence read *"the Script Editor —
    # ij.plugin.frame.Editor's INTERACTIVE_NAME window"*, which reached this entry through the
    # alternation alone, and the ticket re-pointed it at `ij.macro.Interpreter` because the
    # window is built and the interpreter inside it is not. So every live member of this entry
    # now spells the phrase, and the alternation is carried by nothing — which is a finding
    # about the *vocabulary* rather than about any row, and the reason this is asserted as a
    # count rather than as a set: a sentence added tomorrow that reaches the entry only
    # through `Script Editor` moves this back to 1 and says so here.
    assert sum(1 for label in on_the_window
               if "non-image top-level window" not in MECHANISM_GAPS[label]) == 0


# ------------------------------------------------- Properties...: where the click stops


@pytest.mark.parametrize("specimen", ["a", "b"])
def test_the_row_runs_end_to_end_and_reproduces_its_empty_cell(specimen, monkeypatch):
    """§3, and ~~*"the row stops on the seventh dialog call"*~~ — #525 built the widget.

    `command-effects.tsv:165` records `after=-` and `obs=-` on both specimens, which is an
    **invariance** and not a row that stopped: every write `apply_properties` makes writes
    the value that was already there. That was asserted through `apply_properties` alone
    before the widget landed; this drives the whole class, so the nineteen dialog calls, the
    thirteen reads and the fixed point are one assertion.

    **Driven through `executer.run` and not through the plugin**, which is #518's rule and
    this class's own history: `ImageProperties.run` took `(self, ip=None)` where
    `PlugInFilterRunner._call` passes `run(plane, roi=…, mask=…, snapshot=…)`, so every click
    would have raised a `TypeError` into `Executer.run`'s `catch (Throwable)` and become a
    log line. #507 measured exactly that from a probe and could not land it, because the
    class was `MENU_GAPS`-only and no click reached the runner. A test that constructs the
    plugin and calls `run` is not a test that the row runs.
    """
    import threading

    from pyfiji.ij1 import executer
    from pyfiji.ij1.window_manager import WindowManager

    imp = specimen_a() if specimen == "a" else specimen_b()
    before = imp.calibration.copy()
    # **An empty cell cannot tell a working row from a row that returned at statement one**,
    # which is this file's own §3 warning, so the fixed point is witnessed as well as
    # asserted: the answers list `apply_properties` was handed is the dialog's thirteen
    # reads, and a row that stopped anywhere above `:116` never produces one.
    seen = []
    real = image_properties.apply_properties
    monkeypatch.setattr(image_properties, "apply_properties",
                        lambda *a, **k: (seen.append(a[3]), real(*a, **k))[1])
    WindowManager.set_temp_current_image(imp)
    saved = threading.current_thread().name
    threading.current_thread().name = "Run$_test_image_rows"
    macro.set_options("pyfiji-suppresses-the-dialog")
    # `IJ.logs` is module state and this file writes into it from `apply_properties`' own
    # `IJ.error` arm, so the emptiness below is about *this* drive and not about the file.
    IJ.logs.clear()
    try:
        executer.run("Properties...")
    finally:
        macro.set_options(None)
        threading.current_thread().name = saved
        WindowManager.set_temp_current_image(None)
    assert IJ.logs == [], "Executer.run swallows a TypeError into the log"
    assert len(seen) == 1 and len(seen[0]) == 13
    assert seen[0][:3] == [1.0, float(imp.stack_size()), 1.0]
    assert imp.calibration == before
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (1, imp.stack_size(), 1)


def test_the_nineteen_dialog_calls_all_land_and_the_last_three_ride_their_own_rows():
    """~~*"PyFiji builds every widget this dialog asks for and still cannot place them"*~~ —
    #525, and this is what *place* turned out to mean: four columns rather than two.

    Three `addToSameRow` calls put the unit boxes beside pixel width, height and depth, so
    the dialog's widest row is label, field, label, field — and
    `generic_dialog.column_count` derives 4 where the constant it replaced said 2. The
    button row is the other half: `addToSameRowCalled` is never cleared, so it takes
    `GenericDialog.java:1551`'s `REMAINDER` arm for the first time in this tree.
    """
    gd = GenericDialog("s.tif")
    gd.add_numeric_field("Channels (c):", 1, 0)
    gd.add_numeric_field("Slices (z):", 17, 0)
    gd.add_numeric_field("Frames (t):", 1, 0)
    gd.set_insets(0, 5, 0)
    gd.add_message("Note: c*z*t must equal 17", None, generic_dialog.DARK_GRAY)
    gd.set_insets(15, 0, 0)
    gd.add_numeric_field("Pixel_width:", 1.0, 4, 9, None)
    gd.add_to_same_row()
    gd.add_string_field("_", "pixel", 5)
    assert len(gd.get_numeric_fields()) == 4
    assert generic_dialog.column_count(gd.cells) == 4
    # The `"_"` label becomes `""` under the flag (`GenericDialog.java:266-267`), so the
    # unit field rides beside the width field with no label of its own.
    assert gd.cells[-2].text == ""
    assert gd.cells[-1].gridy == gd.cells[-3].gridy
    gd._add_buttons()
    assert gd.cells[-1].gridwidth == generic_dialog.REMAINDER


def test_properties_is_the_control_for_the_column_growth_raise_and_lays_out():
    """`Enlarge...`, the other row #525 landed, reaches `arrange_grid`'s raise under both
    text measurers. This one does not, and it refuses under the **zero-width** measurer
    alone — so the two sit on opposite sides of that raise under opposite measurers, which
    is the sharpest statement available that the verdict is a property of the text metric.

    The zero-width overflow is 39 px against 38 on `setInsets(5, 20, 0)`'s `Global`
    checkbox: #302's one-pixel margin, on the one measurer that is not a reading of any real
    font. Pinned in the direction that fails when somebody fixes the growth pass.
    """
    def dialog():
        gd = GenericDialog("s.tif")
        gd.add_numeric_field("Channels (c):", 1, 0)
        gd.add_numeric_field("Slices (z):", 17, 0)
        gd.add_numeric_field("Frames (t):", 1, 0)
        gd.set_insets(0, 5, 0)
        gd.add_message("Note: c*z*t must equal 17", None, generic_dialog.DARK_GRAY)
        gd.set_insets(15, 0, 0)
        for label in ("Pixel_width:", "Pixel_height:", "Voxel_depth:"):
            gd.add_numeric_field(label, 1.0, 4, 9, None)
            gd.add_to_same_row()
            gd.add_string_field("_", "pixel", 5)
        gd.set_insets(10, 0, 5)
        gd.add_string_field("Frame interval:", "0 sec")
        gd.add_string_field("Origin (pixels):", "0,0,0")
        gd.set_insets(5, 20, 0)
        gd.add_checkbox("Invert Y coordinates", False)
        gd.add_checkbox("Global", False)
        gd._add_buttons()
        return gd

    assert dialog().layout(lambda s, font=None: 7 * len(s)) == (279, 351)
    assert dialog().layout(lambda s, font=None: 12 * len(s)) == (424, 351)
    assert generic_dialog.column_count(dialog().cells) == 4
    with pytest.raises(NotTranscribed) as caught:
        dialog().layout(lambda s, font=None: 0)
    assert "needs 39px where they give 38px" in str(caught.value)


def test_the_message_is_one_line_so_it_is_not_the_mechanism_the_neighbour_stops_on():
    """§3. `addMessage` builds a `MultiLineLabel` only for text containing a newline
    (`GenericDialog.java:794-795`), and #356's `Compiler...` refuses there on a four-line
    message. This one has no newline, so the dialog walks past it."""
    note = f"Note: c*z*t must equal {specimen_a().stack_size()}"
    assert "\n" not in note
    assert note == "Note: c*z*t must equal 17"


def test_the_pending_state_is_everything_the_dialog_was_seeded_with():
    """`scale_dialog.ScaleDialog.pending`'s contract — ~~*"the refusal has to happen with the
    state ij1 would have"*~~ and, since #525, the seeds a dialog nobody can draw was filled
    from. The tuple outlived the refusal it was written for because it is still the only way
    a test can read `digits_for`, `unit_fields`, `interval_string` and `origin_string`
    together, in the state the row computed them in."""
    import threading

    plugin = image_properties.ImageProperties()
    imp = specimen_a()
    plugin.setup("", imp)
    saved = threading.current_thread().name
    threading.current_thread().name = "Run$_test_image_rows"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        plugin.run()
    finally:
        macro.set_options(None)
        threading.current_thread().name = saved
    (stack_size, channels, slices, frames, digits, xunit, interval, origin,
     unit_index, units_per_cm, cal_orig, global1, legacy, project) = plugin.pending
    assert (stack_size, channels, slices, frames) == (17, 1, 17, 1)
    assert (digits, xunit) == (4, "pixel")
    assert (interval, origin) == ("0 sec", "0,0,0")
    # **`OTHER_UNIT` and not `PIXEL`** — `getUnitIndex` has no arm that returns `PIXEL`, so
    # the one unit every uncalibrated image has is the one its own table cannot name.
    assert (unit_index, units_per_cm) == (image_properties.OTHER_UNIT, 0.0)
    assert cal_orig == imp.calibration and cal_orig is not imp.calibration
    assert (global1, legacy, project) == (False, False, "Sum")


def test_the_global_read_is_the_constant_false_and_the_call_graph_says_why():
    """`:54`. `ij1/scale_dialog.py`'s `run` carries the call graph; this asserts the three
    writers it names are the three ij1 has, off the pinned tree rather than off the prose."""
    writers = []
    for java in sorted(IJ1.rglob("*.java")):
        if "tests" in java.parts:
            continue
        for lineno, line in enumerate(java_lines(java), start=1):
            if "setGlobalCalibration(global2" in line:
                writers.append(f"{java.name}:{lineno}")
    assert sorted(writers) == ["Calibrator.java:199", "ImageProperties.java:197",
                               "ScaleDialog.java:113"]


def test_the_global_arm_of_the_apply_refuses_and_the_default_arm_does_not():
    """`:197`. `setGlobalCalibration(null)` is faithfully nothing in a runtime with no global
    calibration to clear, so the default arm is complete and only the ticked one is not."""
    imp = specimen_a()
    cal = imp.calibration
    answers = _default_answers(imp)
    with pytest.raises(NotTranscribed) as caught:
        image_properties.apply_properties(imp, cal, cal.copy(), answers[:-1] + [True])
    assert "setGlobalCalibration" in str(caught.value)
    assert image_properties.apply_properties(imp, cal, cal.copy(), answers) == (
        False, False, False)


# ------------------------------------------- Properties...: the seeds the dialog shows


def test_digits_is_seven_when_any_one_dimension_is_below_one():
    """`:56`. Strictly below, so exactly 1.0 is four — and one small voxel depth widens all
    three fields."""
    cal = Calibration()
    assert image_properties.digits_for(cal) == 4
    cal.pixel_depth = 0.25
    assert image_properties.digits_for(cal) == 7
    cal.pixel_depth = 1.0
    assert image_properties.digits_for(cal) == 4


def test_the_unit_boxes_show_a_hyphen_when_y_or_z_matches_x():
    """`:77-83`. The dialog cannot tell *"the Y unit equals the X unit"* from *"the user left
    it alone"*, and does not need to: both mean leave it."""
    cal = Calibration()
    cal.set_unit("mm")
    assert image_properties.unit_fields(cal) == ("mm", "-", "-")
    cal.set_y_unit("cm")
    assert image_properties.unit_fields(cal) == ("mm", "cm", "-")
    assert image_properties.SAME == "-"


def test_the_interval_field_holds_a_number_and_a_unit_in_one_box():
    """`:86`. Two decimals for a fractional interval and none for a whole one, which is why
    `validate_interval` and the split exist at all."""
    cal = Calibration()
    assert image_properties.interval_string(cal) == "0 sec"
    cal.frame_interval = 0.04
    assert image_properties.interval_string(cal) == "0.04 sec"
    cal.frame_interval = 2.0
    cal.set_time_unit("msec")
    assert image_properties.interval_string(cal) == "2 msec"


def test_the_origin_field_grows_a_third_coordinate_on_a_multi_slice_image():
    """`:88-95`, and the test for the Z term is `getNSlices()>1` rather than the stack size —
    so a 17-frame time series with one slice shows two coordinates."""
    cal = Calibration()
    assert image_properties.origin_string(cal, 1) == "0,0"
    assert image_properties.origin_string(cal, 17) == "0,0,0"
    cal.y_origin = 1.5
    assert image_properties.origin_string(cal, 1) == "0,1.50"


def test_composite_projection_is_a_dead_local_and_max_beats_min():
    """`:60-64`. Five statements, nothing reads the result, and the tests are `contains` rather
    than `equals` — so `"Max Intensity"` answers `Max` and a value holding both answers
    `Max`."""
    imp = specimen_a()
    assert image_properties.composite_projection(imp) == "Sum"
    imp.set_prop("CompositeProjection", "Max Intensity")
    assert image_properties.composite_projection(imp) == "Max"
    # **The second test reads the local the first has just overwritten**, so a value holding
    # both words answers `Min` — the `Max` arm can only fire on a value the `Min` arm did not.
    imp.set_prop("CompositeProjection", "min and max")
    assert image_properties.composite_projection(imp) == "Min"
    imp.set_prop("CompositeProjection", "anything else")
    assert image_properties.composite_projection(imp) == "Sum"


def test_the_five_dead_locals_are_really_dead_in_the_pinned_source():
    """§5. `project` and `reset` in `showDialog`, and `channels`, `depth` and `frames` in
    `textValueChanged`. Asserted off `ImageProperties.java` rather than off the prose, because
    a claim that ij1 computes something and never reads it is exactly the kind that goes stale
    when a release moves."""
    lines = java_lines(PROPS_JAVA)
    assert "String project = imp.getProp(" in lines[59]
    assert "boolean reset = false;" in lines[138].strip()
    # After `:64` nothing mentions `project` again, and `reset` is never read after `:139`.
    below_project = "\n".join(lines[64:])
    assert not re.search(r"\bproject\b", below_project)
    # `reset` appears once more and it is the `// reset` comment at `:160`, above the branch
    # the local was named for — so the declaration is dead and only its name survives.
    later = [n for n, line in enumerate(lines[139:], start=140)
             if re.search(r"\breset\b", line)]
    assert later == [160]
    assert lines[159].strip() == "// reset"
    # `:298-300` — three locals of `textValueChanged`, none of them read afterwards.
    method = "\n".join(lines[300:356])
    for dead in ("channels", "depth", "frames"):
        assert not re.search(rf"\b{dead}\b", method), dead


def test_the_three_dead_locals_read_the_wrong_fields_as_well_as_no_field():
    """§5's second half. `showDialog` takes the width, height and depth trio from numeric
    fields 3, 4 and 5 (`:101-103`), so `elementAt(2)` named `channels` is *Frames (t):* and
    `elementAt(3)` named `depth` is *Pixel_width:*."""
    lines = java_lines(PROPS_JAVA)
    assert "pixelWidthField  = (TextField)nfields.elementAt(3)" in lines[100]
    assert "pixelHeightField  = (TextField)nfields.elementAt(4)" in lines[101]
    assert "pixelDepthField  = (TextField)nfields.elementAt(5)" in lines[102]
    assert "int channels = (int)Tools.parseDouble(((TextField)nfields.elementAt(2))" in lines[297]
    assert "int depth = (int)Tools.parseDouble(((TextField)nfields.elementAt(3))" in lines[298]


# ------------------------------------------ Properties...: the unit-conversion arithmetic


@pytest.mark.parametrize("unit,index", (
    ("cm", image_properties.CENTIMETER), ("centimeter", image_properties.CENTIMETER),
    ("mm", image_properties.MILLIMETER), ("millimetre", image_properties.MILLIMETER),
    ("inch", image_properties.INCH), ("inches", image_properties.INCH),
    ("um", image_properties.MICROMETER), ("µm", image_properties.MICROMETER),
    ("micron", image_properties.MICROMETER), ("MICRO", image_properties.MICROMETER),
    ("nm", image_properties.NANOMETER), ("nanometer", image_properties.NANOMETER),
    ("m", image_properties.METER), ("meters", image_properties.METER),
    ("km", image_properties.KILOMETER), ("kilometer", image_properties.KILOMETER),
    ("ft", image_properties.FOOT), ("foot", image_properties.FOOT),
    ("feet", image_properties.FOOT),
    ("mi", image_properties.MILE), ("miles", image_properties.MILE),
    ("pixel", image_properties.OTHER_UNIT), ("", image_properties.OTHER_UNIT),
))
def test_get_unit_index_over_the_whole_ladder(unit, index):
    """`:255-277`, every arm."""
    assert image_properties.get_unit_index(unit) == index


def test_the_unit_ladder_has_two_asymmetries_worth_writing_down():
    """`"metre"` is not `"meter"` and so is `OTHER_UNIT`; and `"u"` is a prefix test wide
    enough to catch `"units"`, which therefore rescales as if it were microns."""
    assert image_properties.get_unit_index("metre") == image_properties.OTHER_UNIT
    assert image_properties.get_unit_index("meters") == image_properties.METER
    assert image_properties.get_unit_index("units") == image_properties.MICROMETER


def test_pixel_and_other_unit_have_no_conversion_and_that_is_a_zero():
    """`:279-292`'s `default` arm, expressed as a number rather than as a branch."""
    assert image_properties.get_units_per_cm(image_properties.PIXEL) == 0.0
    assert image_properties.get_units_per_cm(image_properties.OTHER_UNIT) == 0.0
    assert image_properties.get_units_per_cm(image_properties.CENTIMETER) == 1.0
    assert set(image_properties.UNITS_PER_CM) == {
        image_properties.NANOMETER, image_properties.MICROMETER,
        image_properties.MILLIMETER, image_properties.CENTIMETER,
        image_properties.METER, image_properties.KILOMETER,
        image_properties.INCH, image_properties.FOOT, image_properties.MILE}


def test_three_of_the_nine_conversions_are_rounded_rather_than_exact():
    """`:287-289`. So an inch-to-micron rescale in this dialog is right to five figures and no
    more — ij1's arithmetic, not a transcription loss."""
    assert image_properties.UNITS_PER_CM[image_properties.INCH] == 0.3937
    assert image_properties.UNITS_PER_CM[image_properties.INCH] != 1 / 2.54
    assert image_properties.UNITS_PER_CM[image_properties.FOOT] == 0.0328083
    assert image_properties.UNITS_PER_CM[image_properties.MILE] == 0.000006213
    assert abs(image_properties.UNITS_PER_CM[image_properties.INCH] - 1 / 2.54) < 1e-6


def test_get_new_scale_answers_zero_three_different_ways():
    """`:241-253`. The old unit has no conversion, the new unit is the same unit, or the new
    unit has no conversion — and the caller tests `!=0.0` once for all three."""
    mm = image_properties.get_unit_index("mm")
    per_cm = image_properties.get_units_per_cm(mm)
    # the old unit has none
    assert image_properties.get_new_scale("cm", 1.0, image_properties.PIXEL, 0.0) == 0.0
    # the new unit is the same unit
    assert image_properties.get_new_scale("mm", 1.0, mm, per_cm) == 0.0
    # the new unit has none
    assert image_properties.get_new_scale("pixel", 1.0, mm, per_cm) == 0.0
    # and a real conversion: 1 pixel per mm is 10 pixels per cm
    assert image_properties.get_new_scale("cm", 1.0, mm, per_cm) == pytest.approx(10.0)


def test_the_rescale_round_trips_through_the_reciprocal_and_it_is_lossy():
    """`:331-355`. 3.0 µm is 0.003 mm, and it comes back as `0.0030000` — seven digits,
    because `:344` recomputes the count from the **converted** sizes where `showDialog:56`
    computes it from the originals. The same rule on 3000 µm gives `3.0000` at four, so one
    dialog shows the same quantity to seven places or to four depending on the unit typed
    into it."""
    um = image_properties.get_unit_index("µm")
    got = image_properties.rescale_on_unit_change(
        "mm", 3.0, 3.0, 3.0, um, image_properties.get_units_per_cm(um))
    assert got[:3] == ("0.0030000", "0.0030000", "0.0030000")
    assert got[3] == image_properties.MILLIMETER
    assert got[4] == 10.0
    assert image_properties.rescale_on_unit_change(
        "mm", 3000.0, 3000.0, 3000.0, um,
        image_properties.get_units_per_cm(um))[:3] == ("3.0000", "3.0000", "3.0000")


def test_a_zero_width_freezes_all_three_fields_rather_than_dividing_by_zero():
    """`:334-336`, and the zero then reaches `newXScale` alone — so one empty width field
    leaves the height and the depth alone too."""
    um = image_properties.get_unit_index("µm")
    assert image_properties.rescale_on_unit_change(
        "mm", 0.0, 3.0, 3.0, um, image_properties.get_units_per_cm(um)) is None


def test_retyping_the_same_unit_changes_nothing():
    """`:340`'s single test covering `getNewScale`'s three zeros."""
    um = image_properties.get_unit_index("µm")
    assert image_properties.rescale_on_unit_change(
        "µm", 3.0, 3.0, 3.0, um, image_properties.get_units_per_cm(um)) is None


def test_typing_in_pixel_width_types_in_the_other_two_until_it_does_not():
    """`:302-330`, all three ways the rule switches off."""
    dup = image_properties.duplicate_pixel_width
    assert dup("width", "2", "1", "1", 2, 1.0, 1.0) == (True, "2", "2", "2")
    # editing the height to different text turns it off, permanently
    flag, w, h, d = dup("height", "2", "3", "1", 2, 1.0, 1.0)
    assert (flag, w, h, d) == (False, "2", "3", "1")
    assert dup("width", "5", "3", "1", 3, 1.0, 1.0, duplicating=flag) == (
        False, "5", "3", "1")
    # editing the depth does the same
    assert dup("depth", "2", "2", "9", 2, 1.0, 1.0)[0] is False
    # and the first event of any kind on a calibrated image turns it off before anyone types
    assert dup(None, "1", "1", "1", 1, 2.0, 1.0)[0] is False
    assert dup(None, "1", "1", "1", 2, 2.0, 1.0)[0] is True


def test_the_duplication_compares_the_field_text_and_not_the_number():
    """`:310`. A height typed `1.0` against a width of `1` turns duplication off while the two
    values agree."""
    flag, _w, _h, _d = image_properties.duplicate_pixel_width(
        "height", "1", "1.0", "1", 2, 1.0, 1.0)
    assert flag is False


def test_the_unparseable_sentinel_is_a_value_and_not_a_nan():
    """`:322`'s `newPixelWidth!=-99`. A width field holding the literal `-99` parses fine and
    is then read as unparseable, so typing it switches the duplication off."""
    assert image_properties.UNPARSEABLE == -99.0
    assert image_properties.duplicate_pixel_width(
        "width", "-99", "1", "1", 2, 1.0, 1.0) == (True, "-99", "1", "1")
    assert image_properties.duplicate_pixel_width(
        "width", "zzz", "1", "1", 2, 1.0, 1.0) == (True, "zzz", "1", "1")


# -------------------------------------------------------- Properties...: the string helpers


@pytest.mark.parametrize("given,expected", (
    ("0.04 sec", "0.04 sec"),      # already spaced, returned untouched
    ("0.04sec", "0.04 sec"),       # the repair
    ("sec", "sec"),                # firstLetter==0, declined
    ("0.04s", "0.04s"),            # firstLetter==len-1, declined
    ("0.04µsec", "0.04 µsec"),     # U+00B5 is category Ll, so it is a letter to both
    ("12", "12"),                  # no letter at all
))
def test_validate_interval_repairs_only_a_number_followed_by_two_or_more_letters(given, expected):
    """`:225-239`. Both bounds on `firstLetter` are exclusions, and the two strings they
    decline are the two a user is most likely to get wrong."""
    assert image_properties.validate_interval(given) == expected


def test_the_split_yields_no_empty_tokens_which_is_not_what_str_split_does():
    """`Tools.split` is a `StringTokenizer`, so `"0,,5"` is two tokens — and the `5` is
    therefore read as the *Y* origin."""
    assert image_properties.split("0,,5", " ,") == ("0", "5")
    assert "0,,5".split(",") == ["0", "", "5"]
    assert image_properties.split(" 0 , 0 ", " ,") == ("0", "0")
    assert image_properties.split("0 sec", " -") == ("0", "sec")
    assert image_properties.split("", " ,") == ()


def test_the_split_refuses_the_newline_delimiter_rather_than_guessing():
    """`:251-252` routes a newline to `splitLines`, which also handles `\\r\\n`. No caller here
    passes one, and the tokenizer's answer would differ."""
    with pytest.raises(NotTranscribed) as caught:
        image_properties.split("a\r\nb", "\n")
    assert "splitLines" in str(caught.value)


def test_parse_double_answers_rather_than_throwing():
    """**Not `prefs.parse_double`**, which is `Double.valueOf` and throws — a throwing parser
    would turn a typo in the *Origin* field into a lost click."""
    assert image_properties.parse_double("1.5") == 1.5
    assert math.isnan(image_properties.parse_double("x"))
    assert image_properties.parse_double("x", -99.0) == -99.0
    from pyfiji.ij1 import prefs

    with pytest.raises(ValueError):
        prefs.parse_double("x")


# ---------------------------------------------------- Properties...: what the OK button does


def _default_answers(imp):
    """The dialog's own defaults, as `apply_properties` reads them — the invariant arm.

    Built out of the seed functions rather than typed, so that a change to a seed moves this
    fixture with it. That is what makes the fixed-point test below an oracle for the cell
    rather than a restatement of it.
    """
    cal = imp.calibration
    xunit, yunit, zunit = image_properties.unit_fields(cal)
    return [imp.n_channels, imp.n_slices, imp.n_frames,
            cal.pixel_width, xunit, cal.pixel_height, yunit, cal.pixel_depth, zunit,
            image_properties.interval_string(cal),
            image_properties.origin_string(cal, imp.n_slices),
            False, False]


@pytest.mark.parametrize("build", (specimen_a, specimen_b))
def test_the_invariant_arm_is_a_fixed_point_on_both_reference_specimens(build):
    """§2's trace, run. The cell records `after=-` on both specimens; this is the arithmetic
    that produces it — every field of the calibration, the dimensions and the property map
    unchanged after a click that accepts every default."""
    imp = build()
    before = imp.calibration.copy()
    shape = (imp.n_channels, imp.n_slices, imp.n_frames)
    changed = image_properties.apply_properties(
        imp, imp.calibration, imp.calibration.copy(), _default_answers(imp))
    assert changed == (False, False, False)
    assert imp.calibration == before
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == shape


def test_the_equals_test_decides_only_whether_the_object_is_replaced_by_a_copy():
    """`:195`. The dialog mutates the image's live calibration, so the six fields
    `Calibration.equals` does not compare take effect either way."""
    imp = specimen_a()
    cal = imp.calibration
    cal_orig = cal.copy()
    answers = _default_answers(imp)
    answers[10] = "5,6,7"                         # a new origin, which `equals` cannot see
    image_properties.apply_properties(imp, cal, cal_orig, answers)
    assert (cal.x_origin, cal.y_origin, cal.z_origin) == (5.0, 6.0, 7.0)
    assert cal.equals(cal_orig)                   # and the test still says "unchanged"
    assert imp.calibration is cal                 # so `setCalibration` never ran


def test_a_missing_y_origin_copies_the_x_one_and_a_missing_z_origin_does_not():
    """`:190-191`. An origin field holding one number sets two coordinates."""
    imp = specimen_a()
    cal = imp.calibration
    answers = _default_answers(imp)
    answers[10] = "4"
    image_properties.apply_properties(imp, cal, cal.copy(), answers)
    assert (cal.x_origin, cal.y_origin, cal.z_origin) == (4.0, 4.0, 0.0)


def test_there_are_three_ways_to_reset_a_calibration_and_one_of_them_is_a_number():
    """`:159`. An empty unit, the word `none` in any case, or a pixel *width* of zero — and
    the reset writes all three dimensions, so clearing the width loses the height too."""
    for index, value in ((4, ""), (4, "NONE"), (3, 0.0)):
        imp = specimen_a()
        cal = imp.calibration
        cal.set_unit("mm")
        cal.pixel_width = cal.pixel_height = cal.pixel_depth = 2.0
        answers = _default_answers(imp)
        answers[3], answers[4] = 2.0, "mm"
        answers[index] = value
        image_properties.apply_properties(imp, cal, cal.copy(), answers)
        assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (1.0, 1.0, 1.0)
        assert cal.get_unit() == "pixel"


def test_the_fps_is_set_and_never_cleared():
    """`:177-178`. A 0.5 s interval writes 2 fps, and a later OK with a 10 s interval leaves
    that 2 in place — which is visible in `Show Info...`, where a non-zero `fps` displaces the
    frame-interval line entirely (`ImageInfo.java:263-269`)."""
    imp = specimen_a()
    cal = imp.calibration
    answers = _default_answers(imp)
    answers[9] = "0.5 sec"
    image_properties.apply_properties(imp, cal, cal.copy(), answers)
    assert cal.fps == pytest.approx(2.0)
    answers[9] = "10 sec"
    image_properties.apply_properties(imp, cal, cal.copy(), answers)
    assert cal.frame_interval == 10.0
    assert cal.fps == pytest.approx(2.0)
    lines = java_lines(INFO_JAVA)
    assert "if (fps!=0.0) {" in lines[264]


def test_usec_becomes_the_micron_sign_and_nothing_else_is_rewritten():
    """`:179-180`, the one rewrite this field gets — and it is the caller's, not
    `Calibration.setTimeUnit`'s, which does no `sanitizeUnit` at all."""
    imp = specimen_a()
    cal = imp.calibration
    answers = _default_answers(imp)
    answers[9] = "3 usec"
    image_properties.apply_properties(imp, cal, cal.copy(), answers)
    assert cal.get_time_unit() == "µsec"
    answers[9] = "3 um"
    image_properties.apply_properties(imp, cal, cal.copy(), answers)
    assert cal.get_time_unit() == "um"


def test_the_two_sames_change_nothing_and_a_real_unit_does():
    """`:151-156`. `SAME` coming back means *leave it*, and the three `*UnitChanged` flags are
    the recorder block's whole input."""
    imp = specimen_a()
    cal = imp.calibration
    answers = _default_answers(imp)
    answers[4], answers[6], answers[8] = "mm", "-", "-"
    changed = image_properties.apply_properties(imp, cal, cal.copy(), answers)
    assert changed == (True, False, False)
    assert (cal.get_x_unit(), cal.get_y_unit(), cal.get_z_unit()) == ("mm", "mm", "mm")
    answers[6] = "cm"
    changed = image_properties.apply_properties(imp, cal, cal.copy(), answers)
    assert changed == (False, True, False)
    assert cal.get_y_unit() == "cm"


def test_the_legacy_macro_arm_clears_y_and_z_where_the_field_arm_never_does():
    """`:141-146`. A macro written before the three-unit dialog says `unit=mm` and means all
    three."""
    imp = specimen_a()
    cal = imp.calibration
    cal.set_unit("mm")
    cal.set_y_unit("cm")
    answers = [1, 17, 1, "µm", 1.0, "mm", 1.0, "-", 1.0, "-", "0 sec", "0,0,0", False, False]
    image_properties.apply_properties(imp, cal, cal.copy(), answers, legacy_macro=True)
    assert cal.get_unit() == "µm"
    assert cal.y_unit is None and cal.z_unit is None


def test_the_dimension_guard_errors_rather_than_reshaping_when_the_product_disagrees():
    """`:125-129`. `set_dimensions` is only reached when the product already matches, which is
    why `image_plus.set_dimensions`' own `ValueError` never fires from this row."""
    imp = specimen_a()
    cal = imp.calibration
    answers = _default_answers(imp)
    answers[1] = 3                                # 1*3*1 != 17
    logged = []
    from pyfiji.ij1.ij import IJ

    original, IJ.error = IJ.error, lambda title, msg=None: logged.append((title, msg))
    try:
        image_properties.apply_properties(imp, cal, cal.copy(), answers)
    finally:
        IJ.error = original
    assert logged and logged[0][0] == "Properties"
    assert "must equal the stack size (17)" in logged[0][1]
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (1, 17, 1)


def test_each_of_the_three_counts_is_clamped_up_to_one():
    """`:120`, `:122`, `:124`. Zero and negative both become 1, which is what lets a user
    blank the *Frames* field without losing the image."""
    imp = specimen_a()
    cal = imp.calibration
    answers = _default_answers(imp)
    answers[0], answers[2] = 0, -4
    image_properties.apply_properties(imp, cal, cal.copy(), answers)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (1, 17, 1)


def test_the_macro_rewrite_replaces_the_threads_options_and_not_a_local():
    """`:39-45`. `Macro.setOptions` replaces the thread's entry, so `depth=` reaches
    `Slices (z):` and the rewrite outlives this method."""
    import threading

    saved = threading.current_thread().name
    threading.current_thread().name = "Run$_test_image_rows"
    macro.set_options("path=/tmp/o.tif depth=17 interval=0.5")
    try:
        plugin = image_properties.ImageProperties()
        plugin.setup("", specimen_a())
        plugin.run()
        options = macro.get_options()
        assert " slices=17" in options and " frame=0.5" in options
        assert "depth=" not in options and "interval=" not in options
    finally:
        macro.set_options(None)
        threading.current_thread().name = saved


def test_a_unit_key_in_the_options_takes_the_legacy_arm():
    """`:43-44`, which is the only reader of the original options string — the rewrite above
    is tested against `options2` and this against `options`.

    **The legacy arm adds a field**, so it is the one case where the thirteen reads become
    fourteen: `addStringField("Unit of length:", …)` at `:73` and `getNextString` at `:132`.
    Driving the row rather than stopping at the seeds is what asserts the pair stays matched
    — a rewrite that added the widget and not the read would shift every later string answer
    by one, silently.
    """
    import threading

    saved = threading.current_thread().name
    threading.current_thread().name = "Run$_test_image_rows"
    macro.set_options("path=/tmp/o.tif unit=mm")
    try:
        imp = specimen_a()
        plugin = image_properties.ImageProperties()
        plugin.setup("", imp)
        plugin.run()
        assert plugin.pending[12] is True
        assert imp.calibration.get_unit() == "mm"
    finally:
        macro.set_options(None)
        threading.current_thread().name = saved


# ------------------------------------------------------------ Calibration's three new methods


def test_calibration_equals_compares_five_fields_where_python_compares_twenty():
    """`Calibration.java:475-486`. A calibration that differs only in its origin is `equals`
    and not `==`, and both answers are correct about different questions."""
    a, b = Calibration(), Calibration()
    b.x_origin = 7.0
    assert a.equals(b) and not (a == b)
    b = Calibration()
    b.frame_interval = 3.0
    assert a.equals(b) and not (a == b)
    b = Calibration()
    b.set_y_unit("cm")
    assert a.equals(b) and not (a == b)
    b = Calibration()
    b.pixel_width = 2.0
    assert not a.equals(b)
    b = Calibration()
    b.set_unit("mm")
    assert not a.equals(b)
    assert a.equals(None) is False


def test_calibration_equals_has_four_callers_in_ij1_and_one_asks_a_different_question():
    """Three are *"has the user changed anything worth writing back"*; `FFTMath:154` asks
    whether two **different** images are calibrated alike, which is the one site where the
    short field list is the whole of the answer."""
    callers = []
    for java in sorted(IJ1.rglob("*.java")):
        if "tests" in java.parts:
            continue
        for lineno, line in enumerate(java_lines(java), start=1):
            if re.search(r"\bcal\d?\.equals\(cal", line):
                callers.append(f"{java.name}:{lineno}")
    assert sorted(callers) == ["Calibrator.java:196", "FFTMath.java:154",
                               "ImageProperties.java:195", "ScaleDialog.java:109"]


def test_set_x_unit_is_set_unit_and_the_pair_is_kept_because_ij1_keeps_it():
    """`Calibration.java:108-110`. One statement under a second name, and `ImageProperties`
    reaches both — `setXUnit` at `:150` for the X box and `setUnit` at `:146` for the legacy
    macro's single unit, five lines apart."""
    cal = Calibration()
    cal.set_x_unit("um")
    assert cal.get_x_unit() == "µm" == cal.get_unit()
    lines = java_lines(PROPS_JAVA)
    assert "cal.setXUnit(xunit2)" in lines[149]
    assert "cal.setUnit(unit)" in lines[145]


def test_set_time_unit_is_the_third_rule_of_three_and_does_no_sanitising():
    """`Calibration.java:193-198`. `setUnit` sends `""` to `"pixel"`, `setYUnit` stores null,
    and this one substitutes the field initialiser — and unlike the other two it runs no
    `sanitizeUnit`, so a time unit of `"um"` stays `"um"`."""
    cal = Calibration()
    cal.set_time_unit("")
    assert cal.get_time_unit() == "sec"
    cal.set_time_unit(None)
    assert cal.get_time_unit() == "sec"
    cal.set_time_unit("um")
    assert cal.get_time_unit() == "um"
    other = Calibration()
    other.set_unit("um")
    assert other.get_unit() == "µm"


# ------------------------------------------------------------------------- the module pair


def test_one_module_declares_a_row_that_runs_and_the_other_still_does_not():
    """~~*"Neither module declares a row that runs. Both are `MENU_GAPS`-only modules —
    `thread_lister` and `roi_enlarger` are the precedent"*~~ — and #525 moved **both** of
    that sentence's examples at once, since `roi_enlarger` was the other row on the widget
    `image_properties` waited for. ~~`thread_lister` is the precedent that is left.~~
    **And it is not, as of [#652](https://github.com/aseeber/PyFiji/issues/652)**: that module
    declares `MENU_ROWS` and `MENU_COMMAND` now and no `MENU_GAPS` at all, which is the same
    shape `image_properties` has below. So a sentence whose two examples were struck out by
    one ticket had its replacement struck out by another, and what is asserted here was never
    the examples — it is the two declaration shapes, which `executer._register_module` is
    about and which no landing can take away. Six modules are `MENU_GAPS`-only today
    (`benchmark`, `hotkeys`, `image_info`, `memory_monitor`, `overlay_labels`,
    `plugin_installer`) and naming one of them here would be the third version of a sentence
    two tickets have already struck out, so none is named: the shape is the claim.

    `executer._register_module`'s early return is what the two shapes are about, so the
    assertion is on the declarations rather than on the registry: a module with `MENU_ROWS`
    and `MENU_GAPS` for the *same* label is the invariant that forbids both.
    """
    assert set(image_properties.MENU_ROWS) == {"Properties..."}
    assert image_properties.MENU_COMMAND is image_properties.ImageProperties
    assert not hasattr(image_properties, "MENU_GAPS")
    assert not hasattr(image_info, "MENU_ROWS")
    assert not hasattr(image_info, "MENU_COMMAND")
    assert len(image_info.MENU_GAPS) == 1


def test_the_analyzer_and_the_two_modules_agree_about_where_update_y_lives():
    """`ImageInfo`'s `yy` (`:513-520`) is `Analyzer.updateY`, which `ij1/analyzer.py` already
    holds — so it is named in the module docstring rather than re-homed here."""
    assert hasattr(analyzer, "update_y")
    assert not hasattr(image_info, "yy")
    assert "Analyzer.updateY" in image_info.__doc__


def test_the_two_modules_cite_their_ij1_files_by_name():
    """`tests/test_command_registry.py` collects `.java` filenames out of live refusal
    sentences, so the spellings in the docstrings and the sentences have to be real files."""
    assert (IJ1 / "plugin" / "ImageInfo.java").exists()
    assert (IJ1 / "plugin" / "filter" / "ImageProperties.java").exists()
    assert "ImageInfo.java" in image_info.__doc__
    assert "ImageProperties.java" in image_properties.__doc__
