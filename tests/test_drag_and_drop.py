"""#62 — dropping a file on the main window, the toolbar or the status bar.

Seven sections, and the split is by what the evidence is:

  1. **The measured rule.** `docs/wayfinder/dragdrop-rule.tsv` is `dragOver` *driven*
     inside the running Fiji — ij1's own listener handed a `Point` and asked what it
     decided — so the boundary is a measurement and these assert against the file
     rather than against arithmetic retyped from the source.
  2. **The mixed coordinate spaces**, which is what that measurement found: the
     boundary lands at the same `loc.x` on all three surfaces even though two of them
     are 16 px narrower than the frame.
  3. **The installation**, from `dragdrop-install.tsv` — three targets, one listener.
  4. **The flavour walk**, which has no measurement and is a transcription.
  5. **`openFile`'s five arms**, one built and four refused by name.
  6. **The two status strings**, and the Fiji divergence in what "clear" means.
  7. **The drop end to end on all three widgets**, against `--open`'s own window.
"""
import csv
import os
import pathlib
import sys
import zipfile

import numpy as np
import pytest
from PySide6.QtGui import QImage

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

from pyfiji.ij1 import drag_and_drop as dnd                          # noqa: E402
from pyfiji.ij1 import image_plus, imagej, opener, toolbar                       # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                # noqa: E402

import canvas_pixels_survey as cps                                   # noqa: E402

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"


def _tsv(name):
    """One of the three reference dumps as `{key: value}`."""
    with (WAYFINDER / name).open(encoding="utf-8", newline="") as f:
        return {r[0]: r[1] for r in csv.reader(f, delimiter="\t") if len(r) >= 2}


@pytest.fixture(autouse=True)
def _drop_state():
    """The two pieces of process-wide state a drop writes, put back afterwards.

    `open_dialog`'s four statics are ij1's `private static` fields, so they outlive a
    test the way they outlive a dialog — and `open_file` writes three of them on every
    success, which would let one test decide another's outcome.

    `image_plus.show_listener` is installed because `open_file` really does show: ij1's
    `openAndAddToRecent` calls `Opener.open`, which ends in `imp.show()`
    (`Opener.java:114`), not in `openImage`. So the plain arm cannot be exercised
    without the show seam, and a stand-in is what lets these tests drive it with no
    window — `conftest`'s standing rule. The Qt tests below install a real
    `MainWindow`, which supplies its own.
    """
    from pyfiji.ij1 import image_plus, open_dialog
    from pyfiji.ij1.window_manager import WindowManager

    saved = image_plus.show_listener
    shown = []

    def stand_in(imp):
        shown.append(imp)
        WindowManager.set_current_image(imp)
        return None

    image_plus.show_listener = stand_in
    yield shown
    image_plus.show_listener = saved
    open_dialog.reset()
    WindowManager.reset()
    IJ.logs.clear()
    IJ.statuses.clear()


@pytest.fixture
def no_windows(monkeypatch):
    """Substitute `main_window.display`, so a drop shows nothing.

    **Needed, and its absence was a real defect in these tests.** A drop goes through
    `MainWindow.open_image` with `show=True`, so without this the suite put real image
    windows on a teammate's screen — which `conftest` forbids and
    `ui/main_window.display` exists to prevent (`tests/test_command_marshal.py` uses the
    same substitution for the same reason).

    It also made one assertion meaningless: a **shown** window has its final geometry
    and an unshown one does not, so comparing the dropped window against an unshown
    reference compared 120x85 with 74x85 and said nothing about the drop. With both
    unshown they are comparable.
    """
    from pyfiji.ui import main_window as mw

    shown = []
    monkeypatch.setattr(mw, "display", shown.append)
    return shown


@pytest.fixture(scope="session")
def rule():
    return _tsv("dragdrop-rule.tsv")


@pytest.fixture(scope="session")
def install():
    return _tsv("dragdrop-install.tsv")


# ---------------------------------------------------------------------------
# 1. The rule, against the boundary Fiji itself reported
# ---------------------------------------------------------------------------

def test_the_boundary_is_the_one_fiji_reported(rule):
    """**The ticket's arithmetic, and it is measured rather than read.**

    `tools/dragdrop_rule.js` walked `loc.x` upward through ij1's own `dragOver`
    until the flag flipped, then re-drove the two locations either side. Fiji said
    584 false, 585 true. So this asserts the transcription reproduces a
    *measurement*, and a mutation to the rule's `<=`, its `//3` or its `+` fails
    here rather than passing against arithmetic copied from the same source it
    would be checked against.
    """
    width = int(rule["frame.width"])
    button = int(rule["buttonSize"])
    first_true = int(rule["frame.first_true_x"])

    assert dnd.open_as_virtual_stack(first_true, width, button) is True
    assert dnd.open_as_virtual_stack(first_true - 1, width, button) is False


def test_the_band_is_a_button_and_a_third_wide(rule):
    """40 px, and the `/3` is integer division that truncates.

    Java's `/` on `int` truncates toward zero and `buttonSize` is 30 here, so the
    term is 10 rather than 10.0 — `30 + 30/3`. At a `guiScale` that made the button
    size indivisible by three the two would differ, which is why this asserts the
    floor and not a float.
    """
    button = int(rule["buttonSize"])
    assert button == toolbar.BUTTON_WIDTH == 30
    assert dnd.band_width(button) == 40
    assert dnd.band_width(button) == button + button // 3
    # A button size that is not a multiple of 3 is where truncation shows.
    assert dnd.band_width(31) == 41
    assert dnd.band_width(32) == 42


def test_the_rule_is_inclusive_at_exactly_one_band_from_the_edge(rule):
    """`<=`, not `<` — so `width-loc.x == 40` is already the virtual-stack arm.

    The measurement pins this without naming it: 585 is `625-40`, so the first true
    location is the one where the difference *equals* the band. A `<` would have put
    Fiji's first true at 586.
    """
    width, button = int(rule["frame.width"]), int(rule["buttonSize"])
    assert width - int(rule["frame.first_true_x"]) == dnd.band_width(button)
    assert dnd.open_as_virtual_stack(width - 40, width, button) is True
    assert dnd.open_as_virtual_stack(width - 41, width, button) is False


# ---------------------------------------------------------------------------
# 2. The two coordinate spaces — the finding the measurement forced
# ---------------------------------------------------------------------------

def test_the_boundary_is_the_same_x_on_all_three_surfaces(rule):
    """**The whole reason the rule cannot be reproduced from the source alone.**

    `dragOver` compares a location in the *drop target component's* coordinates
    against `IJ.getInstance().getSize().width` — the **frame's outer** width. The
    toolbar and the status bar are 609 wide at x=8 inside a 625 px frame, so if the
    width term were the component's own, their boundaries would sit at 569 and the
    frame's at 585.

    Fiji reported **585 for all three**. That is the control this file rests on: it
    is only explicable if one term is the frame's and the other is the child's.
    """
    assert rule["frame.first_true_x"] == "585"
    assert rule["toolbar.first_true_x"] == "585"
    assert rule["statusbar.first_true_x"] == "585"
    assert int(rule["frame.width"]) == 625
    assert int(rule["toolbar.width"]) == 609
    assert int(rule["toolbar.x"]) == 8


def test_the_band_a_user_can_actually_hit_is_narrower_on_the_children(rule):
    """40 px on the frame, **24** on the toolbar and status bar.

    The child loses the left inset from its origin and the right inset from its far
    end — 16 px in total, which is exactly `frame.width - toolbar.width`. So the
    affordance a teammate aims at is 24 px, and a PyFiji that helpfully gave the
    toolbar the full 40 would open a virtual stack for drops Fiji opens normally.
    """
    width, button = int(rule["frame.width"]), int(rule["buttonSize"])
    tb_width = int(rule["toolbar.width"])
    boundary = width - dnd.band_width(button)

    assert dnd.band_width(button) == 40
    assert tb_width - boundary == 24
    assert width - tb_width == 2 * int(rule["toolbar.x"])
    # The child's own right edge is inside the band, which is what makes the
    # affordance reachable at all.
    assert dnd.open_as_virtual_stack(tb_width - 1, width, button) is True


def test_the_width_term_comes_from_the_frame_and_not_from_the_widget():
    """The signature is what enforces it: the caller must supply the frame's width.

    A `open_as_virtual_stack(loc_x, button_size)` that reached for a widget itself
    would be the bug the measurement above rules out, and it would be invisible
    until someone dropped on the toolbar. Passing the two widths through separately
    is what makes the mix explicit rather than accidental.
    """
    # 609-wide child inside a 625-wide frame: 585 is in the band, 569 is not.
    assert dnd.open_as_virtual_stack(585, 625, 30) is True
    assert dnd.open_as_virtual_stack(569, 625, 30) is False
    # Had the width been the child's, 569 would have been the boundary.
    assert dnd.open_as_virtual_stack(569, 609, 30) is True


# ---------------------------------------------------------------------------
# 3. The installation
# ---------------------------------------------------------------------------

def test_fiji_runs_ij1s_own_handler_on_all_three_surfaces(install):
    """The premise #62 rests on, and it was measured rather than assumed.

    Every earlier ticket that read Fiji's behaviour off ij1's source has been
    corrected by a launch at least once — #15 on the startup line, #55 on the slice
    label, #61 on `useJFileChooser`. Here the reading held: all three components
    carry an active `DropTarget` whose listener is `ij.plugin.DragAndDrop`, and
    `tools/dragdrop_reference.js` confirmed the same in stock ij1.
    """
    for surface in ("frame", "toolbar", "statusbar"):
        assert install[f"{surface}.listener"] == "ij.plugin.DragAndDrop"
        assert install[f"{surface}.dropTarget.active"] == "true"


def test_one_listener_serves_all_three_so_the_flag_is_shared(install):
    """**Why `open_as_virtual_stack` is one piece of state and not three.**

    `run` passes `this` to all three `DropTarget`s (`DragAndDrop.java:31-33`), and
    the identity hash measured equal on all three. `openAsVirtualStack` is a plain
    instance field (`:26`), so a drag that crosses the toolbar's right edge and then
    drops on the status bar drops with the toolbar's answer.
    """
    assert install["listeners.all_same"] == "true"
    ids = {install[f"{s}.listener.identity"]
           for s in ("frame", "toolbar", "statusbar")}
    assert len(ids) == 1


def test_the_surfaces_are_named_where_ui_can_install_them():
    """The three, in ij1's own registration order (`:31-33`)."""
    assert dnd.DROP_SURFACES == ("window", "toolbar", "statusbar")


def test_drag_enter_clears_the_flag_but_drag_exit_does_not(rule):
    """A quirk the driven probe caught and no reading would have volunteered.

    `dragEnter` sets the flag false (`:126`); `dragExit` sets only the status
    (`:141-143`). So after a drag leaves the window the flag keeps whatever the last
    `dragOver` decided — measured as `dragExit.flag true` straight after a sweep
    that ended over the right edge. Harmless in ij1 because `dragEnter` runs before
    any drop, and reproduced rather than tidied.
    """
    assert rule["dragExit.flag"] == "true"
    assert rule["frame.dragEnter.flag"] == "false"

    h = dnd.DragAndDrop()
    h.open_as_virtual_stack = True
    h.drag_exit()
    assert h.open_as_virtual_stack is True          # NOT reset — :141-143
    h.drag_enter()
    assert h.open_as_virtual_stack is False         # :126


# ---------------------------------------------------------------------------
# 4. The flavour walk
# ---------------------------------------------------------------------------

def test_a_file_list_wins_over_a_text_flavour():
    """`:46-49` breaks on the first `isFlavorJavaFileListType`, before any text arm.

    Order is the whole content of the method: a desktop drag offers several flavours
    at once, and taking the text one would hand `openFile` a display name rather
    than a path.
    """
    h = dnd.DragAndDrop()
    items = h.transfer_items(file_list=["C:/a.tif"], text="not a path at all")
    assert items == ["C:/a.tif"]


def test_a_text_flavour_is_split_into_lines_and_url_decoded():
    """`:64-74` — a `BufferedReader` over the string, one entry per line.

    Two rules in those eleven lines. `+` is percent-escaped to `%2b` **before**
    decoding (`:67`), so a literal plus in a filename survives what would otherwise
    become a space. And a `file://` prefix is stripped by seven characters (`:68`),
    which leaves the leading slash of a POSIX path and eats the drive letter's
    nothing on Windows.
    """
    h = dnd.DragAndDrop()
    assert h.transfer_items(text="file:///C:/a%20b.tif") == [
        pathlib.Path("/C:/a b.tif")]
    assert h.transfer_items(text="C:/a+b.tif") == [pathlib.Path("C:/a+b.tif")]
    assert h.transfer_items(text="C:/one.tif\nC:/two.tif") == [
        pathlib.Path("C:/one.tif"), pathlib.Path("C:/two.tif")]


def test_a_text_flavour_path_is_a_file_and_not_a_string():
    """**`:73` is `list.add(new File(tmp))`, and the type is load-bearing.**

    `run` dispatches on it one method later — `obj instanceof String` sends an item to
    `openURL` and anything else to `openFile` (`:157-160`). So a text-flavour transfer
    that yields a `str` per line takes the **URL** arm, where `openURL` is refused, and
    a file dragged from anything that offers only text stops opening.

    That is exactly what happened: written with `str`, every other test in this file
    passed. It was found by review, not by the suite, which is why the assertion here
    is on the *type* and the one below is on the *outcome*.

    The `http://` arm stays a `str` (`:70-71`), because that one really is a URL.
    """
    h = dnd.DragAndDrop()
    file_items = h.transfer_items(text="C:/one.tif")
    assert [type(i) is str for i in file_items] == [False]
    assert isinstance(file_items[0], pathlib.PurePath)

    url_items = h.transfer_items(text="http://x/a.tif")
    assert isinstance(url_items[0], str)


def test_a_file_dragged_as_text_opens_rather_than_refusing(specimens):
    """The outcome the type decides, end to end through the worker.

    A file manager that offers only a text flavour is the case, and the drop must open
    the image rather than reporting a URL PyFiji cannot fetch. Asserted through
    `open_dropped` — the Runnable's own body — so the dispatch at `:157-160` is what is
    being tested and not `open_file` directly.
    """
    from pyfiji.ij1.window_manager import WindowManager

    h = dnd.DragAndDrop()
    items = h.transfer_items(text=str(specimens["tif"]))
    before = len(IJ.logs)
    h.open_dropped(items)
    assert "not transcribed" not in "\n".join(IJ.logs[before:])
    assert WindowManager.current_image is not None


def test_an_http_line_is_kept_as_the_whole_string_not_the_line():
    """`:70-71` adds **`s`**, the whole transfer, not `tmp`, the line.

    Almost certainly an ij1 bug — a two-line drop containing one `http://` would
    add the entire blob as one URL — and it is transcribed because the alternative
    is deciding on ij1's behalf which of its lines was meant. Only reachable from a
    text flavour, so no file drop can hit it.
    """
    h = dnd.DragAndDrop()
    assert h.transfer_items(text="http://x/a.tif") == ["http://x/a.tif"]
    both = h.transfer_items(text="http://x/a.tif\nhttp://x/b.tif")
    assert both == ["http://x/a.tif\nhttp://x/b.tif"] * 2


def test_an_html_drop_is_parsed_for_src_before_href():
    """`parseHTML`, `:105-120` — `src="` is tried first and `href="` second.

    A browser drag offers HTML, and an `<img>` inside an `<a>` has both. ij1 takes
    the image.
    """
    h = dnd.DragAndDrop()
    html = '<a href="http://x/page"><img src="http://x/pic.png"></a>'
    assert h.transfer_items(text=html) == ["http://x/pic.png"]
    assert h.transfer_items(text='<a href="http://x/only">t</a>') == [
        "http://x/only"]


def test_a_broken_https_prefix_is_repaired_in_the_worker():
    """`:152-156`, and it is in `run()` rather than in `drop`.

    Something upstream collapses `https://` to `https:/`, so the worker tests for
    the one-slash form and puts the slash back. `http:` is *not* covered — only
    `https:` — which is transcribed rather than generalised.
    """
    h = dnd.DragAndDrop()
    assert h.repair_https("https:/x/a.tif") == "https://x/a.tif"
    assert h.repair_https("https://x/a.tif") == "https://x/a.tif"
    assert h.repair_https("http:/x/a.tif") == "http:/x/a.tif"


def test_the_worker_thread_keeps_ij1s_own_typo(tmp_path):
    """`:80` names the thread `"DrawAndDrop"` — Draw, not Drag.

    A typo in ij1's own source, kept because a transcription that quietly corrects its
    subject stops being checkable against it. Nothing depends on the string:
    `ui/drag_and_drop` hands the thread back so a test can wait on the object, which
    is what a mutation survivor argued for.
    """
    src = WAYFINDER / "tiff-specimens" / "single.tif"
    h = dnd.DragAndDrop()
    t = h.start([src])
    assert t.name == "DrawAndDrop"
    assert t.daemon is True                      # ADR 0009's divergence; ij1's is not
    t.join(10)
    assert not t.is_alive()


def test_a_drop_with_no_usable_flavour_yields_nothing():
    """`:79` — the thread starts only when the iterator is non-null.

    `:89-95` then reports *"Drag and drop failed"*, and on macOS a longer message
    naming the toolbar as the workaround. PyFiji is Windows-only per ADR 0001, so
    the macOS arm is refused by name below rather than reproduced.
    """
    h = dnd.DragAndDrop()
    assert h.transfer_items() == []


# ---------------------------------------------------------------------------
# 5. openFile's five arms
# ---------------------------------------------------------------------------

def test_a_missing_file_is_logged_and_not_raised(tmp_path):
    """`:200-201` — `IJ.log("File not found: " + path)` and nothing else.

    No dialog, no status message, and the loop moves on to the next item. Worth a
    test because "does nothing visible" is exactly the shape #15 called worse than
    absence, and here it really is ij1's behaviour.
    """
    h = dnd.DragAndDrop()
    before = len(IJ.logs)
    assert h.open_file(tmp_path / "nope.tif") is None
    assert IJ.logs[before:] == [f"File not found: {tmp_path / 'nope.tif'}"]


def test_a_directory_is_refused_by_name_on_both_arms(tmp_path):
    """`:178-182` — two arms, and PyFiji has neither.

    A normal drop reaches `openDirectory` (`:209-219`), which runs `FolderOpener`
    over the whole folder; a right-edge drop runs `Image Sequence...` with
    `sort use`. `ij1/folder_opener.py` exists but #41 built the dialog and the
    import, not this entry, so both refuse and name their own ij1 line.
    """
    d = tmp_path / "dir"
    d.mkdir()
    h = dnd.DragAndDrop()
    with pytest.raises(NotTranscribed, match="openDirectory"):
        h.open_file(d)
    h.open_as_virtual_stack = True
    with pytest.raises(NotTranscribed, match="Image Sequence"):
        h.open_file(d)


@pytest.mark.parametrize("name,match", [
    ("a.tif", "FileInfoVirtualStack"),
    ("a.TIF", "FileInfoVirtualStack"),
    ("a.tiff", "FileInfoVirtualStack"),
    ("a.txt", "PyFiji has no TextReader"),
])
def test_the_right_edge_arms_are_refused_by_name(tmp_path, name, match):
    """`:184-191` — three special cases, two still refused.

    The case tests are ij1's own and they are **not** case-insensitive in general:
    `.tif`/`.TIF`/`.tiff` are tested but not `.TIFF`, and `.txt` has no upper-case
    twin at all. Transcribed with the gaps, because a `.TIFF` at the right edge
    falls through to the plain open in Fiji and would have to here too.

    **The match strings are phrases rather than extensions, and a mutation survivor
    is why.** Two of them used to read `"AVI"` — which is also a substring of the
    *filename* `a.AVI`. So when a mutant dropped `.AVI` from the suffix list, the file
    fell through to the plain open, raised `"a.AVI: getFileType returned …"`, and
    matched the pattern anyway. A test that agreed for the wrong reason, over exactly
    the arm it existed to pin.

    **THE `.avi` ROWS LEFT THIS PARAMETRISATION AT
    [#643](https://github.com/aseeber/PyFiji/issues/643), WHICH IS THE THIRD TIME THEY
    HAVE MOVED AND THE LAST TIME THEY CAN.** They read `match="AVI"` until the mutation
    above; `match="PyFiji has no AVI reader"` until #637 built the reader and made the
    quotation false; `match="run_with_options"` until this ticket, which built the arm —
    so the phrase naming *what it would call* became the name of what it **does** call,
    and a pin asserting a refusal could not survive its own prediction coming true.
    `test_the_right_edge_avi_arm_runs_the_reader` below is the successor, and the lesson
    is one rung up from #637's: a pin that quotes a refusal goes stale when the reason
    does, and a pin that quotes the *fix* goes stale when the fix lands.
    """
    p = tmp_path / name
    p.write_bytes(b"\x00" * 8)
    h = dnd.DragAndDrop()
    h.open_as_virtual_stack = True
    with pytest.raises(NotTranscribed, match=match):
        h.open_file(p)


@pytest.mark.parametrize("stem", ["s-pal4", "s-y800"])
@pytest.mark.parametrize("suffix", [".avi", ".AVI"])
def test_the_right_edge_avi_arm_runs_the_reader(tmp_path, stem, suffix, monkeypatch):
    """`:186-187` — `IJ.run("AVI...", "open=["+path+"] use")`, built at #643.

    **Driven through `open_file`, which is where ij1 puts the branch.** The gesture is a
    drop on the toolbar's right edge and no instrument in this tree makes one; the *arm*
    is a function call, and conflating the two is what filed this statement as
    specimen-blocked for six tickets (`docs/wayfinder/avi-reader-rows.md` §12).

    What is asserted here is the three things this door does that `Opener`'s does not,
    because those are what a wrong option string would silently change:

    - the stack is **virtual**, which is the `use` key reaching `Use Virtual Stack`;
    - `FileInfo.directory` is **set**, because `arg == ""` means `showDialog` ran and
      `:537` wrote `fileDir` — the `Opener` door leaves it null on all 114 driven rows
      of `avi-reader-run.tsv`;
    - the image is **shown**, which is `:343`'s `arg.equals("")` being true here and
      false there, so `open_file` returns `None` and the image is on `WindowManager`.

    Both suffixes of `:186`'s list are driven, and the `.AVI` copy is a real rename of a
    real specimen rather than a touched file: the arm has to *decode* to show anything,
    so a mutant that dropped `.AVI` would fall through to `open_and_add_to_recent` and
    leave no current image at all.

    **The image list is swapped for an empty one rather than appended to**, and that is not
    tidiness. This is the only test in this file whose arm calls `ImagePlus.show`, so it is
    the only one that puts a title into `WindowManager._images` — and
    `make_unique_name:385-387` consults exactly that list, so a leaked `s-pal4.avi` would
    make `tests/test_avi_reader.py`'s titles come back as `s-pal4.avi-1` if the two files
    ever ran the other way round. `.claude/ralph/known-red.txt` records what that class of
    order-dependence costs to diagnose; `monkeypatch` is three characters cheaper than
    finding out.
    """
    from pyfiji.ij1 import virtual_stack, window_manager

    src = (pathlib.Path(__file__).resolve().parent.parent
           / "docs" / "wayfinder" / "avi-reader-specimens" / f"{stem}.avi")
    p = tmp_path / f"{stem}{suffix}"
    p.write_bytes(src.read_bytes())
    monkeypatch.setattr(window_manager.WindowManager, "_images", [])
    window_manager.WindowManager.set_current_image(None)
    h = dnd.DragAndDrop()
    h.open_as_virtual_stack = True
    assert h.open_file(p) is None
    imp = window_manager.WindowManager.current_image
    assert imp is not None
    assert imp.title == p.name
    assert isinstance(imp.planes, virtual_stack.VirtualStack)
    assert imp.original_file_info().directory == str(tmp_path) + os.sep
    assert imp.original_file_info().file_name == p.name


def test_an_uppercase_tiff_at_the_right_edge_falls_through_to_the_plain_open(
        tmp_path):
    """`.TIFF` is not in `:184`'s list, so it takes the else and opens normally.

    The one case where reproducing ij1's asymmetry is observable, and it fails as a
    read rather than as a refusal — which is what says the fall-through happened.
    """
    p = tmp_path / "a.TIFF"
    p.write_bytes(b"\x00" * 8)
    h = dnd.DragAndDrop()
    h.open_as_virtual_stack = True
    with pytest.raises(NotTranscribed, match="getFileType"):
        h.open_file(p)


def test_the_recorder_bracket_is_absent_and_says_so(tmp_path, monkeypatch):
    """`:193` calls `Recorder.recordOpen(path)` and PyFiji has no macro recorder.

    A named absence rather than a refusal: refusing here would stop the plain
    open, which is the one arm this ticket builds. `executer.py` already lists the
    `Recorder` bracket among its own untranscribed pieces, so this is the second
    site of one gap and not a new one.
    """
    assert "Recorder.recordOpen" in dnd.DragAndDrop.open_file.__doc__


def test_the_plain_arm_opens_through_the_reader_that_already_exists(tmp_path):
    """`:194` — `(new Opener()).openAndAddToRecent(path)`.

    The whole of what this ticket adds to the reader, which is nothing: the drop is
    one call into `opener.open_image`. `Menus.addOpenRecentItem` (`Opener.java:312`)
    has no PyFiji counterpart — `File ▸ Open Recent` is not built — so the
    `addToRecent` half is a named absence too.
    """
    src = WAYFINDER / "tiff-specimens" / "single.tif"
    h = dnd.DragAndDrop()
    imp = h.open_file(src)
    assert imp is not None
    assert imp.width == opener.open_image(src).width


# ---------------------------------------------------------------------------
# 6. The two status strings, and what "clear" means in Fiji
# ---------------------------------------------------------------------------

def test_the_two_drag_strings_are_verbatim_including_the_brackets(rule):
    """`<<Drag and Drop>>` and `<<Open as virtual stack or text image>>`.

    Round-tripped through Fiji's own status bar to confirm the angle brackets are
    plain text: nothing in the chain interprets them, and the `!` prefix that *is*
    special (`IJ.java:452-462`) appears in neither.
    """
    assert dnd.DRAG_AND_DROP == "<<Drag and Drop>>"
    assert dnd.OPEN_AS_VIRTUAL_STACK == "<<Open as virtual stack or text image>>"
    assert rule["frame.at_585.status"] == f"[{dnd.OPEN_AS_VIRTUAL_STACK}]"
    assert rule["frame.at_584.status"] == f"[{dnd.DRAG_AND_DROP}]"


def test_drag_over_writes_the_string_that_matches_its_decision():
    """Both readouts of one decision, which is how the probe recorded it.

    A flag that says one thing while the status line says another is the failure
    this pairing rules out — and it is the one a user would actually notice, since
    the string is the only feedback before the drop.
    """
    h = dnd.DragAndDrop()
    h.drag_over(584, 625)
    assert (h.open_as_virtual_stack, IJ.statuses[-1]) == (False, dnd.DRAG_AND_DROP)
    h.drag_over(585, 625)
    assert (h.open_as_virtual_stack, IJ.statuses[-1]) == (
        True, dnd.OPEN_AS_VIRTUAL_STACK)


def test_drag_exit_writes_the_empty_string_ij1_writes():
    """`:142` is `IJ.showStatus("")` and the transcription is that, literally.

    What the *label* then shows is a separate question and Fiji's answer is not
    ij1's — see the next test. Keeping the two apart is what stops a Fiji fact from
    being written into a module named after an ij1 file.
    """
    h = dnd.DragAndDrop()
    h.drag_exit()
    assert IJ.statuses[-1] == ""


def test_clearing_the_status_shows_the_version_line_as_fiji_does():
    """**Measured, and stock ij1 disagrees — so this is a Fiji divergence.**

    `docs/wayfinder/dragdrop-status.tsv` holds both engines. Stock ij1 at the same
    jar leaves the label `[]`; Fiji replaces it with `version()`'s exact string, and
    a non-empty message sampled at 0, 1.5 s and 4 s never moved — so it is an
    empty-string substitution and not a timer.

    ADR 0005 makes Fiji the target, so `dragExit` must leave the version line on
    screen. It lives in `ui/status_bar` rather than in `ij1/`, because the
    substitution happens between `IJ.showStatus` and the label in Fiji too, and
    because it applies to **every** empty status — `Executer.run`'s error handler
    clears the status the same way.
    """
    rows = {}
    with (WAYFINDER / "dragdrop-status.tsv").open(encoding="utf-8",
                                                  newline="") as f:
        for r in csv.reader(f, delimiter="\t"):
            if len(r) >= 3:
                rows[(r[0], r[1])] = r[2]

    # The two engines disagree, which is what makes this Fiji's and not ij1's.
    assert rows[("stock-ij1", "empty")] == "[]"
    assert rows[("fiji", "empty.t0")] != "[]"

    # **And the substituted string is `version()`'s, cross-referenced against a
    # reference measured for a different ticket.** #15 called the private
    # `ImageJ.version()` by reflection and recorded its exact return; the empty status
    # measured here is that string character for character. Which rules out SciJava's
    # own default app title — that would not carry ij1's trailing `"; "` — and means
    # PyFiji's counterpart is `imagej.version()` rather than something new.
    startup = _tsv("startup-line-reference.tsv")
    assert rows[("fiji", "empty.t0")] == f"[{startup['ImageJ.version() [reflected]']}]"

    # The control, and it is what separates a substitution from a timer: a non-empty
    # message was sampled at 0, 1.5 s and 4 s and never moved.
    for t in ("t0", "t1500", "t4000"):
        assert rows[("fiji", f"nonempty.{t}")] == f"[{dnd.DRAG_AND_DROP}]"


def test_pyfijis_status_bar_substitutes_its_own_version_line(app):
    """PyFiji's end of the same rule — `ui/status_bar`, not `ij1/`.

    The widget shows `imagej.version()` for an empty message, which is Fiji's
    behaviour with PyFiji's own honest string in place of the one that claims to be
    ImageJ 2.14.0 (ADR 0005's title divergence, applied a third time — see
    `imagej.version`).
    """
    from pyfiji.ui.status_bar import StatusBar

    bar = StatusBar()
    bar.set_status(dnd.DRAG_AND_DROP)
    assert bar.label.text() == dnd.DRAG_AND_DROP
    bar.set_status("")
    assert bar.label.text() == imagej.version()
    bar.set_status(None)
    assert bar.label.text() == imagej.version()


# ---------------------------------------------------------------------------
# 7. The drop, end to end, on each of the three widgets
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def cardio_zip(cached_sample):
    """The zipped DICOM, which is the third format ADR 0012's readers cover."""
    return cached_sample("Cardio (RGB DICOM)")


@pytest.fixture
def specimens(tmp_path, cardio_zip):
    """One of each readable format, as files a drop can name.

    **One per *image type* as well as per format since #63**, which is the axis that
    decides whether the canvas can draw the result: `single.tif` is GRAY16, `drop.pgm`
    GRAY8, `cardio.dcm.zip` COLOR_RGB and `float.tif` GRAY32. The two colour types were
    the ones with no canvas path, so a matrix over formats alone would have gone green on
    a drop that still could not be shown.
    """
    tif = WAYFINDER / "tiff-specimens" / "single.tif"
    pgm = tmp_path / "drop.pgm"
    pgm.write_bytes(b"P5\n2 2\n255\n" + bytes([0, 50, 100, 200]))
    return {"tif": tif, "pgm": pgm, "dcm.zip": pathlib.Path(cardio_zip),
            "float.tif": WAYFINDER / "tiff-specimens" / "float.tif"}


def test_every_readable_format_opens_when_dropped(specimens):
    """A TIFF, a PGM and a zipped DICOM, each through `open_file`'s plain arm.

    The three formats ADR 0012 covers, so the drop is asserted over the whole of
    what PyFiji can read rather than over the one specimen that was handy.
    """
    h = dnd.DragAndDrop()
    for kind, path in specimens.items():
        imp = h.open_file(path)
        assert imp is not None, kind
        assert imp.width > 0 and imp.height > 0, kind


def test_a_format_pyfiji_cannot_read_refuses_by_name(tmp_path):
    """A JPEG is what a demo audience will drop, and it must say so.

    `opener.open_image` already raises naming the type `getFileType` returned, so
    this asserts the drop does not swallow it — the shape #15 refused, arrived at
    from a new direction.
    """
    jpeg = tmp_path / "photo.jpg"
    jpeg.write_bytes(bytes([0xFF, 0xD8, 0xFF, 0xE0]) + b"\x00" * 16)
    h = dnd.DragAndDrop()
    with pytest.raises(NotTranscribed, match="JPEG|jpeg|getFileType"):
        h.open_file(jpeg)


def test_the_worker_reports_a_refusal_instead_of_dying_on_its_thread(tmp_path):
    """`:203-206` is `openFile`'s own `catch (Throwable)` → `IJ.handleException`.

    PyFiji's `NotTranscribed` is not an ij1 exception and must not be filed as one,
    which is the distinction `Executer._run_reporting` draws for commands. The same
    distinction is drawn here, at ij1's own catch site, because a drop is not a
    command and has no `Executer` above it.
    """
    jpeg = tmp_path / "photo.jpg"
    jpeg.write_bytes(bytes([0xFF, 0xD8, 0xFF, 0xE0]) + b"\x00" * 16)
    h = dnd.DragAndDrop()
    before = len(IJ.logs)
    h.open_dropped([jpeg])                       # the Runnable's body, :147-162
    log = "\n".join(IJ.logs[before:])
    assert "PyFiji" in log and "not transcribed" in log


def test_a_zip_that_is_not_an_image_gives_ij1s_own_error_and_not_a_refusal(tmp_path):
    """The one readable *container* that can fail, and the answer is **ij1's**.

    `Opener.openZip`'s else arm (`Opener.java:1054-1061`) shows a dialog naming the
    archive and returns null. So this is not a PyFiji gap and must not be reported as
    one: no `NotTranscribed`, and the text is ij1's sentence. Worth its own test
    because the two outcomes look alike from the outside — both end with no window —
    and only one of them is something a ticket could fix.
    """
    z = tmp_path / "notes.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("notes.txt", "nothing to see")
    h = dnd.DragAndDrop()
    before = len(IJ.logs)
    assert h.open_file(z) is None
    reported = "\n".join(IJ.logs[before:])
    assert "does not contain a TIFF or DICOM file" in reported
    assert "not transcribed" not in reported


def test_the_drop_leaves_the_last_directory_and_name_where_open_would_find_them(
        specimens):
    """`:196-198` — three `OpenDialog` setters, so a drop moves `File ▸ Open...`.

    ADR 0011's rule applies: these stay in the session and are never written over
    the team's `IJ_Prefs.txt`. `setDefaultDirectory` runs its argument through
    `IJ.addSeparator` (`OpenDialog.java:244-247`), which is why the stored value
    ends in a separator and the other two do not.
    """
    from pyfiji.ij1 import open_dialog

    path = specimens["tif"]
    h = dnd.DragAndDrop()
    h.open_file(path)
    assert open_dialog.get_last_name() == path.name
    assert open_dialog.get_last_directory() == str(path.parent) + "\\"
    assert open_dialog.get_default_directory() == str(path.parent) + "\\"


@pytest.mark.parametrize("surface", ["window", "toolbar", "statusbar"])
@pytest.mark.parametrize("kind", ["tif", "pgm", "dcm.zip", "float.tif"])
def test_a_real_qt_drop_on_each_surface_opens_the_same_window_open_does(
        app, real_fonts, no_windows, surface, kind, specimens):
    """**The acceptance criterion**: three formats × three surfaces, through Qt's events.

    A synthesised `QDropEvent` carrying a file URL, delivered to the widget the drop
    landed on, must produce a window indistinguishable from the one
    `python -m pyfiji --open <file>` builds. Nothing is shown: `conftest`'s standing
    rule is that the suite puts no window on anyone's screen.

    **Crossed rather than sampled, and a review is why.** This ran the TIFF on three
    surfaces and the three formats through `open_file` only, so no other format ever
    reached a Qt event.

    **The zipped DICOM and `float.tif` joined this matrix in
    [#63](https://github.com/aseeber/PyFiji/issues/63).** The DICOM used to be excluded
    for a gap rather than an omission: `Cardio.dcm` is 24-bit RGB and `ui/canvas.py` built
    every `QImage` as `Format_Grayscale8`, so the reader worked, the window did not, and
    `test_a_dropped_colour_image_reads_but_cannot_be_drawn_yet` crossed the gap on all
    three surfaces so it failed loudly. #63 gave the canvas a per-type format and that
    test is **replaced** by `test_a_dropped_colour_image_is_drawn_with_ij1s_own_pixels`
    below, which asserts the window rather than the gap.

    So the matrix is now **four specimens covering four of ij1's five image types** —
    GRAY16, GRAY8, COLOR_RGB and GRAY32 — rather than three formats, because the type is
    what decides whether the canvas can draw the result. #62's criterion is met for all
    three of its formats and #63's fourth criterion (*"A 32-bit float image likewise"*)
    reaches the drop door here.

    **And the window is compared, not just the image.** The docstring used to claim the
    comparison covered "the window's geometry" while the body checked only width,
    height and pixels. `--open`'s path is `MainWindow.open_image`, which picks
    `ImageWindow` or `StackWindow` by stack size and applies the location cascade
    (`ij1/image_window.py`), so the class and the size are the part a drop could get
    wrong while the pixels stayed right.
    """
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    widget = {"window": win, "toolbar": win.toolbar,
              "statusbar": win.status_bar}[surface]
    assert widget.acceptDrops()

    path = specimens[kind]
    dropped = _qt_drop(widget, path)
    assert dropped is not None

    # `--open`'s own two lines: `open_image(path)` then `win.open_image(imp)`.
    reference_win = MainWindow()
    expected = reference_win.open_image(opener.open_image(path), show=False)

    assert dropped.width == expected.imp.width
    assert dropped.height == expected.imp.height
    assert dropped.stack_size() == expected.imp.stack_size()
    assert np.array_equal(dropped.planes.array, expected.imp.planes.array)
    # The window the drop produced, against the window `--open` produces.
    assert type(dropped.win) is type(expected)
    assert dropped.win.size() == expected.size()


@pytest.mark.parametrize("surface", ["window", "toolbar", "statusbar"])
def test_a_dropped_colour_image_is_drawn_with_ij1s_own_pixels(
        app, real_fonts, no_windows, surface, specimens):
    """**#63 replacing #62's honest gap: the window, asserted against ij1's raster.**

    This test used to assert the *absence*. `Cardio.dcm` is 24-bit RGB and
    `ImagePlus.display_plane` had arms for GRAY8, COLOR_256 and GRAY16 only, so the
    reader worked and no path in PyFiji could put the image on screen — `--open` failed
    the same way, and what #62 owed was that the failure be **loud** rather than a
    traceback on a dead worker thread. That is what §6's `Throwable` catch bought.

    Now the canvas has a per-type `QImage` format, so what there is to assert is the
    picture: one million pixels through Qt, against the raster ij1's own
    `ImagePlus.getImage()` produced from the same archive
    (`tools/canvas_pixels_reference.js`, driven under `jjs` with no Fiji launched).

    **Through the widget and not through `display_image`.** `tests/test_canvas_pixels.py`
    already compares the transcription's buffer; the point of doing it here is that a
    *drop* is the only door that reaches this on a worker thread, and the digest covers
    the format constant and the stride as well as the bytes.
    """
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    widget = {"window": win, "toolbar": win.toolbar,
              "statusbar": win.status_bar}[surface]

    IJ.logs.clear()
    dropped = _qt_drop(widget, specimens["dcm.zip"])
    # Nothing was reported, which is the half of this that used to be inverted.
    assert IJ.logs == [], IJ.logs
    assert dropped is not None
    assert dropped.image_type == image_plus.COLOR_RGB
    assert (dropped.width, dropped.height) == (1000, 1000)
    assert dropped.stack_size() == 1

    # The window, and the pixels Qt is holding in it.
    meta, _ = cps.read_pane("canvas-pixels-big.tsv")
    qimg = dropped.win.canvas._qimg
    assert qimg.format() == QImage.Format_RGB32
    assert (qimg.width(), qimg.height()) == (1000, 1000)
    assert cps.raster_digest(dropped.win.canvas._disp) == meta["raster.sha256"]
    # Read back through Qt at the reference's own probes, so the format and the stride
    # are in the comparison and not only the buffer.
    for name, x, y, want in _big_probes():
        assert qimg.pixel(x, y) & 0xFFFFFF == want, (name, x, y)


def _big_probes():
    """`canvas-pixels-big.tsv`'s probe rows as `(name, x, y, rgb)`."""
    import csv as _csv
    out = []
    with (WAYFINDER / "canvas-pixels-big.tsv").open(encoding="utf-8") as fh:
        for rec in _csv.reader(fh, delimiter="\t"):
            if rec and rec[0] == "probe":
                out.append((rec[1], int(rec[2]), int(rec[3]), int(rec[4], 16)))
    assert out, "the probe rows are the localisation half of the comparison"
    return out


@pytest.mark.parametrize("surface", ["window", "toolbar", "statusbar"])
def test_the_measured_boundary_decides_what_a_real_qt_drop_does(
        app, real_fonts, no_windows, surface, specimens):
    """**The measurement, wired all the way to an outcome.**

    The same TIFF, the same widget, two `loc.x` values one pixel apart across Fiji's
    measured 585 — and the drop takes a different arm. At 584 it opens; at 585 it
    refuses by name, because a right-edge TIFF is `FileInfoVirtualStack`'s
    (`DragAndDrop.java:184-185`).

    This is the test the earlier sections cannot be: everything above asserts the rule
    or the refusal in isolation, and only this says the two are connected through Qt's
    event, the widget's coordinate space and the frame width `ui/drag_and_drop` chose.
    A `frame_width()` returning PyFiji's own 609 instead of Fiji's 625 passes every
    other test in this file and fails here.
    """
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    widget = {"window": win, "toolbar": win.toolbar,
              "statusbar": win.status_bar}[surface]
    boundary = int(_tsv("dragdrop-rule.tsv")["frame.first_true_x"])

    assert _qt_drop(widget, specimens["tif"], x=boundary - 1) is not None

    IJ.logs.clear()
    _qt_drop(widget, specimens["tif"], x=boundary)
    assert "FileInfoVirtualStack" in "\n".join(IJ.logs)


def test_a_drag_over_the_toolbar_writes_the_status_the_measurement_recorded(
        app, real_fonts, no_windows, specimens):
    """The live feedback, on the widget the user aims at, at both sides of 585.

    The status string is the only thing a teammate sees before letting go, so a drag
    that decides one thing and says another is the failure that actually costs the
    demo. Asserted through Qt's own delivery rather than by calling `drag_over`.
    """
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    mime = _mime(path=specimens["tif"])
    _send(win.toolbar, "enter", mime, 5)
    assert win.status_bar.label.text() == dnd.DRAG_AND_DROP

    _send(win.toolbar, "move", mime, 584)
    assert win.status_bar.label.text() == dnd.DRAG_AND_DROP
    _send(win.toolbar, "move", mime, 585)
    assert win.status_bar.label.text() == dnd.OPEN_AS_VIRTUAL_STACK

    # And drag-exit, which in Fiji leaves the version line rather than a blank label.
    _send(win.toolbar, "leave", mime)
    assert win.status_bar.label.text() == imagej.version()


def test_a_drag_carrying_nothing_usable_is_not_accepted(app, real_fonts):
    """The one place `ui/` is not a translation, and it is declared.

    ij1 accepts every drag and reports *"Drag and drop failed"* at drop time
    (`:89-95`). Qt can refuse during the drag, so PyFiji shows the no-drop cursor
    where Fiji would show a copy cursor and then an error dialog — a divergence in a
    *cursor*, taken because PyFiji has no dialog to put the error in.
    """
    from PySide6.QtCore import QMimeData

    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    empty = QMimeData()
    event = _send(win.toolbar, "enter", empty)
    assert not event.isAccepted()


def test_the_frame_width_the_rule_is_given_is_fijis_and_not_pyfijis(app, real_fonts):
    """625, measured — and PyFiji's own window is 609 outer, which is the whole point.

    `fiji_menubar.FRAME_SIZE`'s docstring is the justification: AWT's 8 px side insets
    are the **invisible** resize border, PyFiji's fixed-size window gets none from
    Windows, and *the two windows' visible edges still coincide*. So the 16 px gap is a
    difference in what `getSize()` reports about one visible frame, not a difference
    between two frames — and feeding the rule PyFiji's number would move the boundary
    16 px and half a toolbar button away from Fiji's.
    """
    from pyfiji.ui.main_window import MainWindow
    from pyfiji.ui.drag_and_drop import frame_width

    win = MainWindow()
    assert frame_width() == 625
    assert win.frameGeometry().width() == 609 == win.toolbar.width()
    assert frame_width() != win.frameGeometry().width()


def _mime(path=None, text=None):
    from PySide6.QtCore import QMimeData, QUrl

    m = QMimeData()
    if path is not None:
        m.setUrls([QUrl.fromLocalFile(str(path))])
    if text is not None:
        m.setText(text)
    return m


def _send(widget, kind, mime, x=5):
    """One drag event, through `QApplication.sendEvent`.

    **Sent rather than called**, which is the point. The handling is an event
    *filter* — `ui/drag_and_drop.py` says why: it is the same mechanism as
    `new DropTarget(comp, this)`, an observer bolted onto a widget from outside. A
    filter only sees what Qt delivers, so calling `widget.dragEnterEvent(...)`
    directly would reach `QWidget`'s default and test nothing. This exercises the
    real delivery path.
    """
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDragMoveEvent
    from PySide6.QtGui import QDropEvent
    from PySide6.QtWidgets import QApplication

    # The two drag events take a `QPoint` and the drop a `QPointF` — a Qt 6 asymmetry,
    # not a choice here, and `position()` returns a `QPointF` from all three either way.
    tail = (Qt.CopyAction, mime, Qt.NoButton, Qt.NoModifier)
    event = {"enter": lambda: QDragEnterEvent(QPoint(x, 5), *tail),
             "move": lambda: QDragMoveEvent(QPoint(x, 5), *tail),
             "drop": lambda: QDropEvent(QPointF(x, 5), *tail),
             "leave": lambda: QDragLeaveEvent()}[kind]()
    QApplication.sendEvent(widget, event)
    return event


def _qt_drop(win_or_widget, path, x=5, window=None):
    """A full drag session — enter, move, drop — then wait for the worker.

    The drop starts a thread (`DragAndDrop.java:80-82`), so the image is not there
    when `dropEvent` returns. Waiting on the filter's own `last_thread` is what makes
    the assertion about the *result* rather than about the timing.
    """
    from pyfiji.ij1.window_manager import WindowManager

    widget = win_or_widget
    root = window if window is not None else widget.window()
    mime = _mime(path=path)
    _send(widget, "enter", mime, x)
    _send(widget, "move", mime, x)
    _send(widget, "drop", mime, x)
    _drain(root.drop_filter)
    return WindowManager.current_image


def _drain(drop_filter, timeout=10.0):
    """Pump Qt until this filter's last drop worker has finished.

    `open_dropped` runs off the GUI thread and `ImagePlus.show` emits **and waits**,
    so a test that only joined would deadlock: the worker blocks on the Event and the
    GUI thread is the one that has to set it. Pumping and joining together is the
    pattern `tests/test_command_marshal.py` established for the same reason.

    **The filter's own handle rather than a scan of `threading.enumerate()` for ij1's
    thread name, and a mutation survivor is why.** A name-based wait passes vacuously
    the moment the name changes — the drop tests would go racy rather than red, which
    is the failure mode hardest to notice and hardest to reproduce.
    """
    import time

    from PySide6.QtWidgets import QApplication

    t = drop_filter.last_thread
    assert t is not None, "the drop started no worker"
    deadline = time.monotonic() + timeout
    while t.is_alive():
        QApplication.processEvents()
        if time.monotonic() > deadline:
            raise AssertionError("a drop worker did not finish within the timeout")
        time.sleep(0.005)
    QApplication.processEvents()
