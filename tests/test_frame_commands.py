"""`Plugins ▸ Utilities ▸ Commands...` and `Image ▸ Color ▸ Channels Tool...` — #535.

The two smallest subclass bodies under `a non-image top-level window`: a
`ij.plugin.frame.PlugInFrame` and a `ij.plugin.frame.PlugInDialog`, written on the two frames
[#406](https://github.com/aseeber/PyFiji/issues/406) and
[#499](https://github.com/aseeber/PyFiji/issues/499) landed. **No Fiji was launched and no
reference was taken**: every figure here comes off `docs/wayfinder/command-effects.tsv` and
the pinned 1.54p tree under `build/ij1src/`.

WHAT EACH SECTION GRADES
========================
    §1  the two committed cells, reproduced as deltas              command-effects.tsv
    §2  `Commands...`' list model — the preference, the divider, the cap    arithmetic
    §3  `Commands...`' two widgets, and the one that refuses
    §4  `Channels Tool...`' column, its Choice and its popup              arithmetic
    §5  the one arm that still refuses, and what it is **not**
    §6  the citations this file's two modules make, against the pinned tree

§6 exists because of what §6 found. `tools/range_citations.py` keys its index on a Java
**file name**, and `Commands.java` is one of the two basenames ij1 duplicates, so every
`Commands.java:A-B` in `ij1/frame_commands.py` resolves against `ij/plugin/Commands.java` —
a different class, 175 lines — and has never been graded. Eleven of them were wrong. The
assertions below re-derive the ones that matter from the pinned tree directly, which is the
narrowest thing that can be done without fixing the tool.
"""
from __future__ import annotations

import io
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

import numpy as np                                                 # noqa: E402

from pyfiji.ij1 import channels, composite_image, executer, frame_commands   # noqa: E402
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus             # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402
from pyfiji.ui.channels import ChannelsWindow                      # noqa: E402
from pyfiji.ui.frame_commands import CommandsWindow                # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

EFFECTS = {r["label"]: r for r in cs.effects()}

#: The two rows this ticket frees.
COMMANDS = "Commands..."
CHANNELS = "Channels Tool..."


@pytest.fixture(autouse=True)
def _empty_registry():
    """`WindowManager.reset()` around every test, and both module statics with it.

    `tests/test_plug_in_dialog.py`'s fixture, doubled. A leaked `instance` makes the next
    `executer.run` take the `to_front` arm on a window that is gone, which is the silent row
    ADR 0018 §3 refuses to have; a leaked `channels.location` makes the *next* window open
    somewhere the test did not choose, which is this pair's extra hazard — `Channels` keeps
    its position in a `static Point` where `ColorPicker` keeps it in a preference nothing
    reads.
    """
    WindowManager.reset()
    channels.instance = frame_commands.instance = None
    channels.location = None
    yield
    WindowManager.reset()
    channels.instance = frame_commands.instance = None
    channels.location = None


@pytest.fixture
def listening(app):
    """Both `show_listener`s installed and taken away again.

    Takes `conftest.app` because every factory here builds Qt widgets and `to_front` emits on
    `ui/command_thread.marshal`; without a `QApplication` the first construction blocks rather
    than failing, which is the slowest way this file could have told anybody.

    The application installs them in `ui/main_window.MainWindow.__init__`; a test installs a
    bare factory, which is `tests/test_plug_in_dialog.py`'s arrangement. **The two signatures
    differ** — `frame_commands`' takes the list's entries and `channels`' takes nothing — and
    that difference is asserted in §2 rather than hidden here.
    """
    channels.show_listener = lambda: ChannelsWindow()
    frame_commands.show_listener = lambda entries: CommandsWindow(entries)
    try:
        yield
    finally:
        channels.show_listener = frame_commands.show_listener = None


def stack(n_planes, channels_, slices, frames, dtype=np.uint8):
    """`tests/test_composite_image.py`'s `_stack`, copied rather than imported.

    A test module importing another test module is `tests/test_bridge_rows.py`'s arrangement
    and it couples two files' collection order; four lines are cheaper than that here.
    """
    arr = (np.arange(n_planes * 4) % 256).astype(dtype).reshape(n_planes, 2, 2)
    imp = ImagePlus.from_array("s", arr)
    imp.set_dimensions(channels_, slices, frames)
    return imp


def java(name: str) -> str:
    """One of ij1's two `frame/` sources, read whole.

    Named by its **package path** and not by its basename, which is the whole subject of §6:
    `ij/plugin/Commands.java` and `ij/plugin/frame/Commands.java` are different files and a
    helper keyed on `Commands.java` would silently pick the first.
    """
    return io.open(TREE / "plugin" / "frame" / name, encoding="utf-8").read()


def line_of(name: str, pattern: str) -> int:
    """The 1-based line of the first match of `pattern` in `frame/<name>`."""
    for n, text in enumerate(java(name).splitlines(), 1):
        if re.search(pattern, text):
            return n
    raise AssertionError(f"{pattern!r} is not in frame/{name}")


# ===========================================================================
# 1. The two committed cells
# ===========================================================================

@pytest.mark.parametrize("label,title", [(COMMANDS, "Commands"), (CHANNELS, "Channels")])
def test_each_rows_committed_cell_is_a_window_and_nothing_else(label, title):
    """`command-effects.tsv:391` and `:170`, which say the same thing twice over.

    Both cells are `invariant`, both record `wins=Results>Results|<title>` and neither moves a
    single `img.` term: these two rows open a window and touch no image. That is what makes
    them gradeable with no screen — the observable is a registration, and
    `WindowManager.add_window` is `:39` and `:59`, above `show()` in both constructors.

    **`Channels Tool...` carries a `dlg=` term and `Commands...` does not**, which is the
    reference's probe telling a `java.awt.Dialog` from a `java.awt.Frame` and is the one place
    the two cells differ in kind rather than in a string. `ui/plug_in_dialog.PlugInDialog`
    carries `IS_AWT_DIALOG` for the same distinction.
    """
    row = EFFECTS[label]
    assert row["tier"] == "invariant"
    for which in ("a", "b"):
        cell = dict(cs.cell_keys(row[f"after_{which}"]))
        assert cell["wins"].endswith(f"|{title}")
        assert cell.get("log", "none") == "none"
    assert "dlg=" in row["after_a"] if label == CHANNELS else "dlg=" not in row["after_a"]


@pytest.mark.parametrize("label,title,module", [
    (COMMANDS, "Commands", frame_commands),
    (CHANNELS, "Channels", channels),
])
def test_a_click_registers_the_window_the_cell_names(listening, label, title, module):
    """The landing rule, #150's: the row runs and its cell's `wins` term arrives.

    `executer.run` is the macro door and the click door reaches the same `run`; what the cell
    records is `WindowManager`'s list, so the assertion is on `get_non_image_titles()` before
    and after. Nothing is shown — `ui/main_window._build_plug_in_frame` owns `show()` — and the
    registration happens anyway, which is ij1's own order and the reason this is gradeable.
    """
    assert WindowManager.get_non_image_titles() == ()
    executer.run(label)
    assert WindowManager.get_non_image_titles() == (title,)
    assert module.instance is not None
    assert module.WINDOW_TITLE == title


@pytest.mark.parametrize("module", [frame_commands, channels])
def test_a_second_click_raises_the_window_rather_than_building_one(listening, module):
    """`Commands.java:34-37` and `Channels.java:54-57` — the singleton, and the one difference.

    Both guard on a static and return; **`Commands` goes through
    `WindowManager.toFront(instance)` and `Channels` calls `instance.toFront()` directly**, on
    a field typed `java.awt.Frame` in one and as the class in the other. The static helper asks
    `getState()==Frame.ICONIFIED` first (`WindowManager.java:636-645`), so a minimised
    `Commands` window is restored by its row and a minimised `Channels` dialog is not — a
    difference between two rows rather than between two spellings, and both are transcribed as
    ij1 wrote them.
    """
    executer.run(next(iter(module.MENU_ROWS)))
    first = module.instance
    executer.run(next(iter(module.MENU_ROWS)))
    assert module.instance is first, "the second click raised rather than built"
    assert len(WindowManager.get_non_image_titles()) == 1


@pytest.mark.parametrize("module", [frame_commands, channels])
def test_close_deregisters_and_clears_the_static_so_the_row_works_again(listening, module):
    """`ij/plugin/frame/Commands.java` lines 175-177 and `Channels.java:303-305`, in order.

    The first is spelled in words and the second is not, which is the collision this file's §6
    measures: 177 is past the end of `ij/plugin/Commands.java`, the file a basename-keyed index
    resolves the citation against, and `Channels.java` has no twin to be confused with.

    `super.close()` first — hide plus `WindowManager.removeWindow` — then `instance = null`.
    The second is what makes the row work a second time, and without it a later click would
    take the `to_front` arm on a window that is gone.
    """
    executer.run(next(iter(module.MENU_ROWS)))
    module.instance.close()
    assert WindowManager.get_non_image_titles() == ()
    assert module.instance is None
    executer.run(next(iter(module.MENU_ROWS)))
    assert WindowManager.get_non_image_titles() == (module.WINDOW_TITLE,)


# ===========================================================================
# 2. `Commands...`' list model
# ===========================================================================

def test_the_default_preference_gives_the_twelve_rows_reset_installs():
    """ADR 0007 §7 leaves reading a preferences file undecided and every key serves its
    default; `commands.cmds`' default is `null` (`Commands.java:42`), so `stored_list(None)`
    is `reset_list()`.

    **Twelve rows in a list of twenty**, because the cap at `:169` is off `commands.length`
    and the divider is not counted. The divider is at index 0 after a reset, so the *recent*
    half is empty and every one of the eleven favourites is in the editable half — which is
    the state `edit_summary` below is so odd about.
    """
    entries = frame_commands.stored_list(None)
    assert entries == frame_commands.reset_list()
    assert len(entries) == 12
    assert entries[0] == frame_commands.DIVIDER
    assert entries[1:] == frame_commands.DEFAULT_COMMANDS
    assert frame_commands.divider_index(entries) == 0
    assert len(frame_commands.DIVIDER) == 15, "fifteen hyphens, not Channels' nine"
    assert len(channels.MODES[3]) == 9, "and the sibling class's divider is nine"


@pytest.mark.parametrize("stored,expected_reset", [
    (None, True),                                             # :42, the default
    ("", True),                                               # "" splits to [""] — no divider
    ("Open...,Close", True),                                  # no divider: discarded whole
    (",".join(["x"] * 20 + [frame_commands.DIVIDER]), True),  # divider at 20, past the scan
    (",".join(["x"] * 19 + [frame_commands.DIVIDER]), False),  # divider at 19, inside it
])
def test_a_stored_preference_is_accepted_only_on_the_shape_test(stored, expected_reset):
    """`:44-57` — the whole validation is *"is the divider in the first `MAX_COMMANDS`"*.

    No version, no count, no known-label check. **The truncation applies to the scan as well
    as to the install**, which the last two cases are the boundary of: a divider at index 20
    of a 21-entry preference is not found and the whole value is discarded, and at index 19 it
    is. A port that scanned the whole list and installed twenty would accept preferences ij1
    rejects.
    """
    got = frame_commands.stored_list(stored)
    assert (got == frame_commands.reset_list()) is expected_reset
    if not expected_reset:
        assert len(got) == frame_commands.MAX_COMMANDS


def test_the_join_is_the_parses_inverse_and_an_empty_list_is_ij1s_throw():
    """`stored_value` is `close()`'s `:180-189` and **nothing calls it**: `:189`'s `Prefs.set`
    is the write ADR 0007 §7 has not ruled on.

    Built anyway because the round trip is the only thing that can show the parse is the parse
    of what ij1 writes. The empty case is ij1's `substring(0, -1)` at `:187`, reproduced as a
    refusal to answer rather than smoothed to `""` — a port answering `""` would write a
    preference ij1 cannot write, which `stored_list` would then read back as a *discard*, so
    the round trip would look clean and be broken.
    """
    entries = frame_commands.reset_list()
    assert frame_commands.stored_list(frame_commands.stored_value(entries)) == entries
    with pytest.raises(ValueError, match="substring"):
        frame_commands.stored_value(())


def test_the_divider_scan_collapses_two_cases_into_one_answer():
    """`getDividerIndex`, `:154-164` — `0` means both *"the divider is first"* and *"there is
    no divider"*, because `index` is initialised to 0 and the loop may fall through.

    The second reading is unreachable from a window (`:59-60` runs `reset()` whenever the
    preference has no divider), which is why ij1 can get away with it. The bound here is
    `min(MAX_COMMANDS, len(entries))` where ij1's is `MAX_COMMANDS` flat, so ij1 throws
    `ArrayIndexOutOfBoundsException` out of a `private` helper where this returns 0 — a
    declared divergence on a state a window cannot be in.
    """
    assert frame_commands.divider_index(frame_commands.reset_list()) == 0
    assert frame_commands.divider_index(("a", "b", frame_commands.DIVIDER)) == 2
    assert frame_commands.divider_index(("a", "b")) == 0, "ij1 throws; this returns ij1's 0"


def test_command_executing_is_the_models_half_and_quit_is_exempt():
    """`commandExecuting`, `:138-152` — the `CommandListener` half, as arithmetic.

    This function had **no caller at all** from the commit that wrote it until
    [#538](https://github.com/aseeber/PyFiji/issues/538) built
    `executer.add_command_listener`; the test below is the one that grades it with a
    publisher in front of it. Kept separate because the two ask different questions: this one
    asks what the rewrite computes and that one asks whether a command reaches it.

    `"Quit"` is exempt and **returns before the field is cleared** (`:139-140`), so a Quit
    between a click and its execution leaves `command` set — ij1's ordering, kept.
    """
    entries = frame_commands.reset_list()
    rows, clicked = frame_commands.command_executing(entries, "Histogram")
    assert rows[0] == "Histogram", "promoted to the top"
    assert rows.count("Histogram") == 1, "de-duplicated by :144"
    assert clicked is None, ":150"

    same, held = frame_commands.command_executing(entries, "Histogram", "Histogram")
    assert same == entries, "a command that is its own click is not promoted"
    assert held is None

    quit_rows, quit_clicked = frame_commands.command_executing(entries, "Quit", "Blobs")
    assert quit_rows == entries and quit_clicked == "Blobs", ":139-140 returns early"


def test_a_full_list_drops_the_entry_above_the_divider():
    """`:146-147` — at twenty rows the oldest *recent* entry goes, not the oldest row.

    `getDividerIndex()-1` is the item immediately above the divider, so the favourites below it
    are never evicted however long the session runs. That is the whole reason the list has two
    halves.
    """
    recent = tuple(f"r{i}" for i in range(8))
    entries = recent + frame_commands.reset_list()
    assert len(entries) == 20
    assert frame_commands.divider_index(entries) == 8

    # **A command already in the list never evicts anything**, because `:144`'s remove runs
    # first and takes the count to 19 before `:146` asks. So the eviction arm is only ever
    # reached by a command the list has not seen — which is most of them, and is the state this
    # case had to be built for rather than assumed.
    seen, _ = frame_commands.command_executing(entries, "Histogram")
    assert len(seen) == 20 and seen[0] == "Histogram"
    assert "r7" in seen, "nothing was evicted: the duplicate made the room"
    assert seen.count("Histogram") == 1

    rows, _ = frame_commands.command_executing(entries, "Invert")
    assert len(rows) == 20
    assert rows[0] == "Invert"
    assert "r7" not in rows, "the entry above the divider is the one dropped"
    assert frame_commands.DEFAULT_COMMANDS[0] in rows, "the favourites survive"


# ===========================================================================
# 3. `Commands...`' two widgets
# ===========================================================================

def test_the_window_holds_the_entries_and_shows_twenty_rows(listening):
    """`:40`'s `new List(MAX_COMMANDS)` is rows **shown**, not rows held.

    The twelve entries `reset()` installs would size a `QListWidget` to twelve, so
    `ui/frame_commands.VISIBLE_ROWS` is the explicit height and the two numbers stay the two
    different things ij1 keeps them as.
    """
    executer.run(COMMANDS)
    win = frame_commands.instance
    assert win.entries() == frame_commands.stored_list(None)
    assert win.list.count() == 12
    assert win.list.width() >= 0 and win.sizeHint().height() > 0
    from pyfiji.ui import frame_commands as ui_frame_commands
    assert ui_frame_commands.VISIBLE_ROWS == 20


def test_the_window_subscribes_to_the_command_bus_and_a_run_reorders_its_list(listening):
    """`Commands.java:63` and `:178` — the statement neither landing could pay alone.

    Two tickets wrote the two halves of this and each wrote down that the other half was
    missing. [#535](https://github.com/aseeber/PyFiji/issues/535) built the window with no
    registry in the tree and predicted that paying `a listener registry` *"would not move
    this row — the window is in front of it either way"*, which was right about the **row**
    and silent about this **statement**.
    [#538](https://github.com/aseeber/PyFiji/issues/538) built the registry with no
    `CommandListener` anywhere to subscribe. They met on `main`.

    What is asserted is the whole round trip and not the registration: run a command through
    `executer.run` — the synchronous door, which is where `Executer.java:57-63` walks the
    chain — and the label it ran is at the top of the window's list afterwards. The
    connection is `AutoConnection`, so a synchronous run is delivered before `run` returns
    and only `do_command`'s thread queues; this test takes the synchronous door for that
    reason and `ui/frame_commands.CommandsWindow.command_executing` is where the split is
    argued.

    **`:178` is asserted by the second half** and it is not symmetry: the registry is a
    module-level list, so a window left in it would go on rewriting a hidden `QListWidget`
    for the rest of the session. `tests/conftest.py`'s `_no_leaked_event_listeners` is the
    same hazard at suite scope.
    """
    executer.run(COMMANDS)
    win = frame_commands.instance
    assert executer.get_listener_count() == 1, ":63, and exactly one per window"
    assert win.entries()[0] != "Invert", "the list opens on reset()'s twelve"

    executer.run("Invert")
    assert win.entries()[0] == "Invert", ":144-148, through the bus"
    assert win.command is None, ":150's `command = null`, stored back on the window"

    win.close()
    assert executer.get_listener_count() == 0, ":178"
    executer.run("Invert")
    assert win.entries()[0] == "Invert", "and nothing wrote the hidden list again"


def test_the_edit_button_refuses_by_name_and_the_dialogs_arithmetic_is_built(listening):
    """`actionPerformed`, `:86-117` — one button, two absent widgets, one sentence.

    `GenericDialog.addTextAreas` (`:99`) is four statements above `enableYesNoCancel` (`:106`),
    so a caller only ever meets the first and `BUTTON_REFUSALS` holds one entry rather than
    two. What *is* built is the half of that method with no widget in it, and the text area's
    contents are the oddest thing in this class: `:96` appends `"Debug Mode | Hyperstack |"`
    **as a literal**, so a freshly reset list — divider at 0, loop body never entered —
    produces a summary advertising two commands and none of its eleven favourites.
    """
    executer.run(COMMANDS)
    win = frame_commands.instance
    with pytest.raises(NotTranscribed, match="addTextAreas"):
        win._edit()
    assert set(frame_commands.BUTTON_REFUSALS) == {frame_commands.EDIT_BUTTON}

    entries = frame_commands.reset_list()
    assert frame_commands.edit_summary(entries) == "| Debug Mode | Hyperstack |"
    labels = frame_commands.edit_field_labels(entries)
    assert len(labels) == 11
    assert labels[0] == ("Cmd01:", "Blobs")
    assert labels[10] == ("Cmd11:", "Find Commands...")

    with_recent = ("Histogram", frame_commands.DIVIDER, "Blobs")
    assert frame_commands.edit_summary(with_recent) == "| Histogram | Debug Mode | Hyperstack |"


def test_the_two_macro_rows_are_the_only_entries_that_are_not_menu_labels():
    """`:127-130` — `Debug Mode` and `Hyperstack` are `IJ.runMacro`, i.e.
    `ij.macro.Interpreter`, declared since #70.

    They are also the only two entries of this list that are not live menu labels, which is why
    they are the only two a click cannot run. The divider is inert at `:126` and is still
    assigned to `command` one statement earlier — so a divider click arms
    `command_executing`'s suppression for whatever runs next, which is ij1's order and not an
    accident of this transcription.
    """
    assert set(frame_commands.MACRO_ITEMS) == {"Debug Mode", "Hyperstack"}
    entries = ("Debug Mode", frame_commands.DIVIDER, "Blobs")
    with pytest.raises(NotTranscribed, match="Interpreter"):
        frame_commands.item_selected(entries, 0)
    assert frame_commands.item_selected(entries, 1) == frame_commands.DIVIDER, "inert, assigned"
    assert frame_commands.item_selected(entries, -1) is None, ":123-124"


# ===========================================================================
# 4. `Channels Tool...`' column, Choice and popup
# ===========================================================================

def test_the_checkbox_column_is_three_without_a_composite_image(listening):
    """`:83` — `ci!=null?ci.getNChannels():3`, and the reference's own case is the `3`.

    `command-effects.tsv:170`'s image is `s.tif`, a plain 8-bit stack, so `getImage()` answers
    `null`, `update` returns at `:135` and the window the reference recorded is this one.
    """
    executer.run(CHANNELS)
    win = channels.instance
    assert len(win.checkbox) == 3
    assert all(box.isChecked() for box in win.checkbox), ":88 constructs them all true"
    assert win.choice.count() == 7
    assert win.choice.currentIndex() == 0, ":77"
    assert len([a for a in win.popup.actions() if not a.isSeparator()]) == 13
    assert len(win.popup.actions()) == 14, "fourteen items, one of them the separator"


@pytest.mark.parametrize("channels_count,expected", [(1, 1), (3, 3), (8, 8), (12, 8)])
def test_the_column_is_capped_at_max_channels_and_the_rebuild_arm_is_not(channels_count,
                                                                        expected):
    """`:84-85` clamps to 8; `:138`'s rebuild test **declines** above 8.

    Two readings of `MAX_CHANNELS` three lines apart with different effects, and the asymmetry
    is ij1's: a window built for 9+ channels could not represent the image, so ij1 leaves the
    stale one up rather than rebuilding it.
    """
    imp = composite_image.wrap(stack(channels_count, channels_count, 1, 1),
                               composite_image.COLOR)
    assert channels.checkbox_count(imp) == expected
    assert channels.channel_count_changed(imp, expected) is (channels_count != expected
                                                             and channels_count <= 8)


@pytest.mark.parametrize("index,mode,cstr", [
    (channels.COMP, composite_image.COMPOSITE, "Sum"),
    (channels.COLOR, composite_image.COLOR, None),
    (channels.GRAY, composite_image.GRAYSCALE, None),
    (channels.DIVIDER, composite_image.COMPOSITE, "Sum"),
    (channels.MAX, composite_image.COMPOSITE, "Max"),
    (channels.MIN, composite_image.COMPOSITE, "Min"),
    (channels.INVERT, composite_image.COMPOSITE, "Invert"),
])
def test_each_choice_index_is_one_mode_and_one_projection_string(index, mode, cstr):
    """`:209-219`. **The divider is not inert here**: selecting it does exactly what
    `Composite` does, which is the one place those two rows are provably the same statement
    rather than merely alike. The only thing that tells them apart is the recorder at `:230`,
    which is absent.
    """
    assert channels.mode_for_index(index) == (mode, cstr)


@pytest.mark.parametrize("cstr,current,writes", [
    ("Sum", None, False),       # the one case the guard exists for
    ("Sum", "Max", True),
    ("Max", None, True),
    (None, None, False),        # Color and Grayscale never write
])
def test_a_plain_composite_is_never_stamped_with_the_default_projection(cstr, current, writes):
    """`:220` reads as *"write it, unless you are about to write `Sum` onto an image with no
    property at all"*.

    So the property records that somebody **chose**, and its absence and its default value are
    two different states of one image: switching a fresh composite to `Composite` leaves
    `getProp` answering `None`, and switching it to `Max` and back leaves it `"Sum"`.
    """
    assert channels.should_set_prop(cstr, current) is writes


def test_the_missing_guard_on_the_lut_inversion_clause_changes_nothing():
    """`:223-224`, where Java's `&&` binds tighter than `||` and the line break suggests
    otherwise.

    Read as written the second clause is **not** guarded by `cmode==IJ.COMPOSITE`:

        (COMPOSITE && (Min|Invert) && !inverted) || ((Max|Sum) && inverted)

    All sixteen combinations are graded against the grouping that *would* have applied if the
    guard covered both clauses, and the two agree on every one — because `mode_for_index` gives
    `Color` and `Grayscale` a `cstr` of `None`, which is neither `Max` nor `Sum`, so the
    ungrouped clause is unreachable from the only two indices that set a non-COMPOSITE mode.
    **The missing guard is not a bug**, and that is a stronger statement than *"we copied it
    faithfully"*.
    """
    for index in range(7):
        cmode, cstr = channels.mode_for_index(index)
        for inverted in (False, True):
            as_written = channels.needs_lut_inversion(cmode, cstr, inverted)
            if_guarded = bool(cmode == composite_image.COMPOSITE
                              and ((cstr in ("Min", "Invert") and not inverted)
                                   or (cstr in ("Max", "Sum") and inverted)))
            assert as_written == if_guarded, (index, inverted)


def test_the_popup_has_one_item_whose_label_is_not_its_command():
    """`:292-295` — `Create RGB Image` dispatches `Stack to RGB` and the other twelve go
    through unchanged. `"-"` at index 6 is an AWT separator and fires no action.
    """
    assert channels.popup_command("Create RGB Image") == "Stack to RGB"
    assert channels.popup_command("Split Channels") == "Split Channels"
    assert channels.popup_command("-") is None
    assert channels.MORE_ITEMS[6] == "-"
    assert len(channels.MORE_ITEMS) == 14
    remapped = [i for i in channels.MORE_ITEMS
                if channels.popup_command(i) not in (i, None)]
    assert remapped == ["Create RGB Image"], "exactly one, and this is it"


@pytest.mark.parametrize("n_slices,bit_depth,expected", [
    (3, 8, "convert"),      # :189-190, a 3-slice stack promotes to 3 channels
    (5, 8, "error"),        # four is the cap and it is a literal
    (1, 24, "convert"),     # :191's RGB arm
    (1, 8, "error"),
])
def test_the_conversion_ladder_promotes_a_short_stacks_slices_to_channels(n_slices, bit_depth,
                                                                         expected):
    """`:185-203` — what `itemStateChanged` does before either arm, on a plain image.

    `channels==1 && getStackSize()<=4` is how a 3-slice 8-bit stack becomes eligible for
    `Make Composite` though its `nChannels` is 1, and **four is a literal**: a 5-slice stack
    gets the error box instead.
    """
    imp = stack(n_slices, 1, n_slices, 1,
                dtype=np.uint32 if bit_depth == 24 else np.uint8)
    if bit_depth == 24:
        imp.image_type = COLOR_RGB
    WindowManager.set_current_image(imp)
    # `bit_depth` and `stack_size` are **methods** and `n_channels` is a property — the split
    # that made the first draft of `convert_prompt` compare a bound method with 24. Asserted
    # here as well as exercised, because a wrong call there is `False` rather than an error.
    assert imp.bit_depth() == bit_depth
    assert channels.convert_prompt() == expected


def test_the_error_message_names_the_more_button_twice():
    """`:200`, with `moreLabel` interpolated at both ends. `More »` is a space and a right
    guillemet, and it is also the string `:289` compares the action command against."""
    assert channels.MORE_LABEL == "More »"
    assert channels.error_message().count(channels.MORE_LABEL) == 2
    assert channels.error_message().startswith("A composite image is required")


# ===========================================================================
# 5. The one arm that still refuses
# ===========================================================================

def test_the_checkbox_refuses_only_in_composite_mode_and_works_in_the_other_two():
    """`:249-277` — two arms, and only the COMPOSITE half reads `getActiveChannels`.

    This is #535's whole finding on this row. The refusal that stood here from #335 to #535
    named the dialog and offered *"the GridBagLayout that sizes a checkbox column from the
    current image's channel count"* as what the dialog was hiding; `:83`'s `getNChannels()` has
    been in this port since #71, so the column was never hidden. What is absent is the array
    the boxes are **synced from**, and it gates one arm of one widget.

    The other arm has nothing absent in it: a checkbox on a COLOR or GRAYSCALE composite is a
    channel selector (`:266`), and `checked` is unread there — ij1 moves to channel `i+1`
    whichever way the box went, so unticking box 3 selects channel 3 exactly as ticking it
    does. A widget that looks like a toggle and is not one.
    """
    imp = composite_image.wrap(stack(3, 3, 1, 1), composite_image.COMPOSITE)
    WindowManager.set_current_image(imp)
    with pytest.raises(NotTranscribed, match="getActiveChannels"):
        channels.checkbox_toggled(1, False)

    composite_image.set_mode(imp, composite_image.COLOR)
    channels.checkbox_toggled(2, False)
    assert imp.position[0] == 3, ":266 selects channel i+1 whichever way the box went"
    channels.checkbox_toggled(1, True)
    assert imp.position[0] == 2


def test_the_surviving_absence_names_a_method_and_not_a_window():
    """The sentence moved from a row's door to one arm of one checkbox, and says so.

    **It is deliberately not a `MECHANISM_NAMES` entry.** That vocabulary is keyed on labels
    that refuse and `Channels Tool...` runs, so the entry would have counted zero;
    `tools/command_survey.py`'s retired-entry comment carries the rule — *a mechanism name is
    bought by a label, and an arm of a built row has no label to pay with.*
    """
    assert "getActiveChannels" in channels.ACTIVE_CHANNELS_SENTENCE
    assert "PlugInDialog" not in channels.ACTIVE_CHANNELS_SENTENCE
    assert "CompositeImage.getActiveChannels" not in dict(cs.MECHANISM_NAMES)
    assert CHANNELS not in cs.live_refusals()
    assert COMMANDS not in cs.live_refusals()
    for module in (channels, frame_commands):
        assert getattr(module, "NOT_TRANSCRIBED_SENTENCE", None) is None


def test_the_help_button_raises_through_the_modules_one_raiser(listening):
    """`:283-285` — `new HTMLDialog("Channels", help, false)`, a third window class.

    The raise goes through `channels._refuse` rather than being spelled in `ui/channels.py`,
    which is `_refuse`'s own one-raiser contract and is what keeps
    `port_barrier.REFUSING_DEFS` reading the tree's refusals rather than this ticket's spelling
    habits — see that pin's ledger.
    """
    executer.run(CHANNELS)
    with pytest.raises(NotTranscribed) as raised:
        channels.instance._help()
    assert str(raised.value) == f"PyFiji has no {channels.HTML_DIALOG_SENTENCE} yet"
    assert "Channels.java:284" in channels.HTML_DIALOG_SENTENCE


def test_set_mode_now_reaches_the_static_it_has_always_called(listening):
    """`CompositeImage.java:543`'s `Channels.updateChannels()` — **transcribed since #71 and
    unreachable until this ticket**, because the window it refreshes did not exist.

    #526's finding from the other end: there an absent thing arrived beside its caller, and
    here it arrived four hundred lines away in another package. A no-op whenever no window is
    open, which is every session that has not clicked this row.
    """
    imp = composite_image.wrap(stack(3, 3, 1, 1), composite_image.COMPOSITE)
    WindowManager.set_current_image(imp)
    composite_image.set_mode(imp, composite_image.GRAYSCALE)      # no window: a no-op

    executer.run(CHANNELS)
    composite_image.set_mode(imp, composite_image.COLOR)
    assert channels.instance.choice.currentIndex() == channels.COLOR, "the Choice followed"


# ===========================================================================
# 6. The citations, against the pinned tree
# ===========================================================================

def test_the_two_commands_java_files_are_different_files_of_different_lengths():
    """The basename collision, measured — this is why §6 exists.

    `tools/range_citations.py` indexes on the **file name** and `setdefault`s, so the first
    `Commands.java` `os.walk` finds wins. `ij/plugin/Commands.java` is the shorter of the two,
    so a citation into the frame class past that length reads as `OFF THE END` of a file it is
    not about, and one inside it is graded against the wrong code — which is worse, because it
    is silent.
    """
    plugin = io.open(TREE / "plugin" / "Commands.java", encoding="utf-8").read()
    frame = java("Commands.java")
    assert plugin != frame
    assert len(plugin.splitlines()) == 174
    assert len(frame.splitlines()) == 192
    # **Both line counts of the shorter file are asserted, because the two tools disagree and
    # neither is wrong.** `range_citations` measures a file as `len(text.split("\n"))` (its
    # `:687`), which counts the empty string after the final newline, so it quotes **175**
    # where `wc -l` and `str.splitlines` say 174. `ij1/frame_commands.py` says 175, and #535
    # nearly "corrected" it to 174 before this assertion was written — a change that would
    # have made the paragraph disagree with every message the instrument prints, in a file
    # whose entire subject is that instrument misreading it. Pinned in both conventions so
    # the next reader does not have to repeat the suspicion.
    assert len(plugin.split("\n")) == 175, "the convention range_citations reports"


@pytest.mark.parametrize("pattern,expected", [
    (r'super\("Commands"\)', 33),
    (r'if \(instance!=null\)', 34),
    (r'list = new List\(MAX_COMMANDS\)', 40),
    (r'String cmds = Prefs\.get\(CMDS_KEY, null\)', 42),
    (r'Executer\.addCommandListener\(this\)', 63),
    (r'Dimension size = getSize\(\)', 79),
    (r'public void actionPerformed', 86),
    (r'gd\.addTextAreas', 99),
    (r'gd\.enableYesNoCancel', 106),
    (r'public void itemStateChanged', 119),
    (r'public String commandExecuting', 138),
    (r'private int getDividerIndex', 154),
    (r'private void reset\(\)', 166),
    (r'public void close\(\)', 175),
])
def test_every_citation_the_commands_module_makes_is_the_line_it_claims(pattern, expected):
    """The eleven corrections, re-derived off `ij/plugin/frame/Commands.java` itself.

    `ij1/frame_commands.py`'s module docstring lists what each one *was*. Every figure here was
    read with `grep -n` against the right file rather than off a window, which is the mistake
    the originals were made by: `:32` for `super("Commands")` is the constructor's own line and
    not the statement's, and the rest follow from reading a `sed` window's first line as its
    anchor.
    """
    assert line_of("Commands.java", pattern) == expected


@pytest.mark.parametrize("pattern,expected", [
    (r'super\("Channels"\)', 53),
    (r'if \(instance!=null\)', 54),
    (r'WindowManager\.addWindow\(this\)', 59),
    (r'choice = new Choice\(\)', 74),
    (r'int nCheckBoxes', 83),
    (r'checkbox\[i\] = new Checkbox', 88),
    (r'helpButton = new TrimmedButton', 103),
    (r'pm = new PopupMenu\(\)', 114),
    (r'public void update\(\)', 132),
    (r'boolean\[\] active = ci\.getActiveChannels\(\)', 145),
    (r'public static void updateChannels', 165),
    (r'public void itemStateChanged', 184),
    (r'IJ\.runMacroFile', 225),
    (r'new HTMLDialog', 284),
    (r'public void close\(\)', 303),
])
def test_every_citation_the_channels_module_makes_is_the_line_it_claims(pattern, expected):
    """`Channels.java` has no twin in the tree, so `range_citations` has been grading these all
    along — and **not one of them was wrong**.

    That contrast is the finding rather than this list: the same author, on the same kind of
    file, in the same week, was accurate where an instrument was watching and eleven-for-eleven
    wrong where it was not. Re-derived here anyway, because a citation graded by a tool that
    could in principle be pointed at the wrong file is worth one assertion.
    """
    assert line_of("Channels.java", pattern) == expected


def test_the_declaration_the_surviving_absence_names_is_the_accessor_and_not_the_copy():
    """`CompositeImage.getActiveChannels` is declared at `:513-515`.

    `ij1/composite_image.py:845` cites `:616-619` for `active[]`, which is `copyLuts`' **read**
    of the array and not the accessor — a hundred lines apart, and only one of them is a
    method. The first draft of `ACTIVE_CHANNELS_SENTENCE` took the module's citation for the
    declaration's, which is how a correct citation of one thing becomes a wrong citation of
    another.
    """
    source = io.open(TREE / "CompositeImage.java", encoding="utf-8").read().splitlines()
    assert source[512].strip() == "public boolean[] getActiveChannels() {"
    assert "getActiveChannels()" in source[614], ":615 is copyLuts' call, inside :616-619"
    assert "CompositeImage.java:513-515" in channels.ACTIVE_CHANNELS_SENTENCE
