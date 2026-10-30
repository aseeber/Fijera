"""`Image ▸ Color ▸ Show LUT` driven end to end, and the window it leaves open.

[#629](https://github.com/aseeber/PyFiji/issues/629). `tests/test_image_color_rows.py` §5
and §5b hold this row's geometry and every pixel of its picture but the glyphs, which is
where they were written; this file is the two things that arrived when the glyphs did — the
**whole committed cell** on both specimens, and `LutWindow`.

WHY THE CELL IS THE ORACLE AND WHAT IT CANNOT SAY
=================================================
`docs/wayfinder/command-effects.tsv:173` is a running Fiji's answer: a third image appears,
titled `Look-Up Table`, 326x188 and 24-bit, with `img.px=2c623b95` **the same on both
specimens** — because the two differ in bit depth and not in LUT, and this row draws the
LUT. A digest over 61,288 pixels is a strong oracle and a useless debugger, which is why
`docs/wayfinder/lut-viewer-picture.png` exists beside it: `tools/lut_picture_reference.js`
draws the same picture in a JVM with no Fiji in it and hashes it to the same eight hex
digits, so the two agree from two instruments.

What the cell cannot say is anything about the **widget**. `command_survey.precondition`
installs a stand-in for `image_plus.show_listener` that answers a frame rectangle and no
Qt — CONTEXT.md's thirty-fifth caution — so every cell in PyFiji's column is silent about
the canvas. §3 drives the ij1 half of `LutWindow` directly for that reason, and the Qt half
is `ui/lut_window.py`, which `tests/test_command_marshal.py`'s window population covers.
"""
from __future__ import annotations

import pathlib
import sys
import tempfile

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                       # noqa: E402

from pyfiji.ij1 import executer, image_plus, lut_viewer, lut_window, macro   # noqa: E402
from pyfiji.ij1.ij import IJ                                      # noqa: E402
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus     # noqa: E402
from pyfiji.ij1.lut import Lut                                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager               # noqa: E402

LABEL = "Show LUT"

ROW = {r["label"]: r for r in cs.effects()}[LABEL]

#: The keys `after_a` records that are about the image this row **produced**, in the
#: reference's own order. `nimg`, `titles`, `front` and `nwin` are about the registry and
#: are asserted beside them; `undo` is the third kind, and it is what
#: `WindowManager.setCurrentWindow`'s `Undo.reset()` leaves behind.
PRODUCED_KEYS = ("img.w", "img.h", "img.bd", "img.n", "img.dims", "img.title", "img.chg",
                 "img.dmin", "img.dmax", "img.lut", "img.px", "img.labels", "img.roi",
                 "img.ovl", "img.thr", "img.fi")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the window seam this row needs and the log."""
    saved = lut_window.show_listener
    yield
    lut_window.show_listener = saved
    macro.reset()
    IJ.logs.clear()


def _install_window_stand_in():
    """`lut_window.show_listener`, standing in for `ui/lut_window.LutWindow`.

    It does what `LutWindow`'s `super(imp, ic)` does and nothing else: registers the picture
    through the listener `command_survey.precondition` already installed for
    `ImagePlus.show`, and parks the result on `imp.win` the way `ImageWindow`'s constructor
    parks itself. That is exactly the division ij1 has — `LutViewer.java:122` never calls
    `ImagePlus.show()`, and what it does call reaches `WindowManager.addWindow` through the
    superclass — so the registry half of the cell is produced by the same statements that
    produce it for every other image window.
    """
    def listener(window):
        if image_plus.show_listener is not None:
            window.imp.win = image_plus.show_listener(window.imp)
        else:
            # No `precondition` in this test, so there is no frame arithmetic to borrow.
            # The registration is still ij1's — `ImageWindow`'s constructor reaches
            # `WindowManager.addWindow` — and that is what the tests below read.
            WindowManager.set_current_image(window.imp)
            window.imp.win = window
        return window.imp.win

    lut_window.show_listener = listener


def cell(key, specimen="a"):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    return dict(cs.cell_keys(ROW[f"after_{specimen}"])).get(key)


def ran(which, directory):
    """One specimen's precondition, then a click on the row. Returns nothing."""
    cs.precondition(which, directory)
    _install_window_stand_in()
    IJ.logs.clear()
    executer.run(LABEL)


# ===========================================================================
# 1. The row runs, and the registry is what says so
# ===========================================================================

def test_this_class_owns_the_one_row_and_the_registry_calls_it_built():
    """One label, one class, `is_built` true — and no `MENU_GAPS` left in the module.

    `command_survey.classify_row` files a row as `runs` on its registration alone, so this
    is necessary and nowhere near sufficient; §2 is the sufficiency.
    """
    claimed = executer._register_command_modules()
    assert claimed[LABEL] == lut_viewer.__name__
    factory, argument = executer.COMMANDS[LABEL]
    assert factory is lut_viewer.MENU_COMMAND and argument == ""
    assert cs.is_built(factory, LABEL)
    assert LABEL not in executer.MECHANISM_GAPS
    assert not hasattr(lut_viewer, "MENU_GAPS")


# ===========================================================================
# 2. The whole cell, on both specimens
# ===========================================================================

@pytest.mark.parametrize("which", ["a", "b"])
def test_the_whole_cell_matches_fijis_own(which, tmp_path):
    """**The ticket.** Sixteen image keys plus four registry keys, byte for byte.

    `after_a`/`after_b` and not `obs_a`/`obs_b`: the `obs` columns are the readable diff and
    a before-value belongs to the precondition, which differs by construction — ADR 0014's
    *What running it moved* is the after-side for that reason.

    Both specimens record the **same** `img.px`, which is the cell saying what this row
    reads: an 8-bit stack and a 16-bit one have different pixels and the same grayscale LUT,
    and the picture is of the LUT.
    """
    ran(which, tmp_path / which)
    got = cs.snapshot()
    for key in PRODUCED_KEYS:
        assert got[key] == cell(key, which), key
    for key in ("nimg", "titles", "front", "nwin", "undo"):
        assert got[key] == cell(key, which), key
    assert got["img.px"] == "2c623b95"


@pytest.mark.parametrize("which", ["a", "b"])
def test_the_frame_is_the_cells_width_and_is_short_by_the_button_panel(which, tmp_path):
    """**The one key of this cell that does not reproduce, asserted as the gap it is.**

    `img.win` is `1576,153,352,286` on both specimens: the origin and the width come out
    exactly, and the height is 38 px short. That difference is `addPanel`'s band —
    `:141-147` adds a `Panel` holding one `Button` and then `pack()`s — and this port has
    not derived it, because the stand-in `command_survey.precondition` installs computes
    ij1's cascade for an image window with **no** band at all (`image_window.place_window`
    over `scrollbar_axes`, which a one-slice image gives nothing).

    Declared rather than skipped: 38 px is what a running Fiji measured an AWT `Button`
    row to be, `ui/lut_window.py` builds a `QPushButton` row whose height Qt decides, and
    nothing in this tree joins those two numbers. `ui/histogram_window.py` carries the same
    gap one window over and `command-effects.tsv:356` is its cell.
    """
    ran(which, tmp_path / which)
    x, y, w, h = (int(v) for v in cs.snapshot()["img.win"].split(","))
    cx, cy, cw, ch = (int(v) for v in cell("img.win", which).split(","))
    assert (x, y, w) == (cx, cy, cw)
    assert ch - h == 38


def test_the_two_specimens_agree_on_the_picture_and_differ_on_everything_before_it():
    """The cell's own evidence that this row reads the LUT and not the pixels.

    `img.px` is identical on the two specimens and every key the *precondition* recorded is
    not — different depth, different bit depth, different data. A transcription that read
    the image instead of its colour model would reproduce one of the two and not both.
    """
    assert cell("img.px", "a") == cell("img.px", "b") == "2c623b95"
    assert cell("img.bd", "a") == cell("img.bd", "b") == "24"
    pre_a, pre_b = ROW["pre_a"], ROW["pre_b"]
    assert pre_a != pre_b
    assert "64x64x17:8bit" in pre_a and "96x64x16:16bit" in pre_b


def test_the_rgb_guard_logs_and_produces_no_window(tmp_path):
    """`:24-26` — an RGB processor has no `IndexColorModel`, so the row aborts.

    Driven through `Executer` rather than by calling `run`, because the guard is the arm a
    *click* takes on an image nothing in the committed cell has: both specimens are
    grayscale stacks, so this arm is reachable and ungraded, and what it owes is that it
    changes nothing.
    """
    cs.precondition("a", tmp_path / "a")
    _install_window_stand_in()
    packed = np.zeros((1, 1, 1, 4, 4), dtype=np.uint32) | 0xFF000000
    rgb = ImagePlus("rgb", packed, COLOR_RGB)
    rgb.show()
    before = cs.snapshot()
    IJ.logs.clear()
    executer.run(LABEL)
    assert [line.replace("<<error>> ", "", 1) for line in IJ.logs] == [
        "RGB images do not have LUTs."]
    after = cs.snapshot()
    assert after["nimg"] == before["nimg"]
    assert after["front"] == before["front"]


# ===========================================================================
# 3. LutWindow — the frame's ij1 half
# ===========================================================================

def test_the_window_holds_the_picture_and_the_source_images_processor():
    """`:136-139` — two fields, and the second is the one a reader gets wrong.

    `ip` is the **source** image's processor and not the picture's, because
    `LutViewer.java:122` passes `run(ImageProcessor)`'s own argument. The picture is an RGB
    image and has no `IndexColorModel` at all, so a window that kept the wrong one could not
    answer its own button.
    """
    lut = Lut(np.arange(256, dtype=np.uint8).repeat(3).reshape(256, 3))
    source = ImagePlus("s", np.zeros((1, 1, 1, 4, 4), dtype=np.uint8), GRAY8)
    source.color_model = lut
    _install_window_stand_in()

    viewer = lut_viewer.LutViewer()
    viewer.setup("", source)
    picture = viewer.run(source.processor())

    assert picture.title == lut_viewer.IMAGE_TITLE
    assert picture.image_type == COLOR_RGB
    assert (picture.width, picture.height) == (326, 188)
    assert WindowManager.current_image is picture


def test_the_button_lists_the_lut_as_four_columns_and_shows_it_as_a_table(app):
    """`list(ip)`, `:159-176` — `Index`, `Red`, `Green`, `Blue`, one row per entry.

    `rt.show("LUT")` is the statement that was `a displayed ResultsTable`, a mechanism this
    queue held until [#493](https://github.com/aseeber/PyFiji/issues/493) built it. The
    button was unreachable then because the window was; both are built now, so this is the
    first test that presses it.

    The palette is a non-identity ramp on purpose: a `list` that read the picture's pixels
    or re-derived a grayscale ramp would pass on the identity and fail here.
    """
    palette = np.zeros((256, 3), dtype=np.uint8)
    palette[:, 0] = np.arange(256, dtype=np.uint8)              # red ramps
    palette[:, 1] = 255 - np.arange(256, dtype=np.uint8)        # green ramps down
    palette[:, 2] = 7                                           # blue is flat
    source = ImagePlus("s", np.zeros((1, 1, 1, 4, 4), dtype=np.uint8), GRAY8)
    source.color_model = Lut(palette)

    window = lut_window.LutWindow(ImagePlus("p", np.zeros((1, 1, 1, 2, 2), np.uint8),
                                            GRAY8), source.processor())
    # `ResultsTable.show` opens a `ij.text.TextWindow`, so the seam five other labels come
    # through is given a stand-in here — `conftest._no_leaked_text_window_door` is what
    # shuts it afterwards, and `tests/test_analyzer.py` is the precedent for the shape.
    from pyfiji.ij1 import text_window
    from pyfiji.ui.text_window import TextWindow

    opened = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        opened.append((title, win))
        return win

    text_window.show_listener = listener
    try:
        rt = window.action_performed(lut_window.BUTTON_LABEL)
    finally:
        for _title, win in opened:
            win.close()

    assert opened and opened[0][0] == lut_window.TABLE_TITLE == "LUT"
    assert rt.get_headings()[:4] == ["Index", "Red", "Green", "Blue"]
    assert rt.size() == 256
    assert rt.get_value("Index", 255) == 255
    assert rt.get_value("Red", 200) == 200
    assert rt.get_value("Green", 200) == 55
    assert rt.get_value("Blue", 200) == 7


def test_a_source_that_is_not_the_button_runs_nothing():
    """`:155-156`'s `b==button` — a window with one control still asks which one it was."""
    window = lut_window.LutWindow(ImagePlus("p", np.zeros((1, 1, 1, 2, 2), np.uint8),
                                            GRAY8), None)
    assert window.action_performed("Something Else") is None


def test_the_window_refuses_rather_than_keeping_the_picture_when_there_is_no_screen():
    """`ImageWindow.java:146` names `HistogramWindow` and not this class.

    So a `LutWindow` with no ImageJ instance takes the `else` arm and shows, and a port with
    no listener installed has to say so rather than quietly return a window nobody can see.
    `text_window.open_window` is the sentence this follows; `histogram_window._show` is the
    one class ij1 exempted and the only one in this tree that may answer differently.
    """
    lut_window.show_listener = None
    picture = ImagePlus("p", np.zeros((1, 1, 1, 2, 2), np.uint8), GRAY8)
    with pytest.raises(RuntimeError, match="lut_window.show_listener is unset"):
        lut_window.open_window(picture, None)


def test_batch_mode_parks_the_picture_instead_of_showing_it():
    """`ImageWindow.java:146-147`'s first disjunct, which does not care about the class.

    `Interpreter.isBatchMode()` sends the image to the temp slot and returns, so a macro
    that runs this row in batch mode gets the picture without a frame — and that arm is
    reachable here with no listener at all, which is how it is told apart from the raise
    above.
    """
    lut_window.show_listener = None
    picture = ImagePlus("p", np.zeros((1, 1, 1, 2, 2), np.uint8), GRAY8)
    macro.batch_mode = True
    try:
        window = lut_window.open_window(picture, None)
    finally:
        macro.batch_mode = False
    assert window.imp is picture
    assert WindowManager.temp_current_image is picture


# ===========================================================================
# 4. The jjs reference, and what it shares with the cell
# ===========================================================================

def test_the_reference_picture_agrees_with_the_cell_and_names_its_one_substitution():
    """Two instruments, one digest — and the substitution written down rather than hidden.

    `tools/lut_picture_reference.js` cannot call `IJ.getInstance().createImage`, so it seeds
    a `TYPE_INT_RGB` with `ij.ImageJ.backgroundColor` — the field `OffScreenImage.
    initBackground` would have filled the real surface from. That is the whole of what it
    substitutes, it is in the TSV, and the digest it produces is the committed cell's.
    """
    table = dict(line.rstrip("\n").split("\t", 1)
                 for line in (pathlib.Path(__file__).resolve().parent.parent / "docs"
                              / "wayfinder" / "lut-viewer-picture.tsv")
                 .read_text(encoding="utf-8").splitlines()[1:])
    assert table["digest"] == cell("img.px", "a") == cell("img.px", "b")
    assert table["frameBackground"] == "java.awt.Color[r=237,g=237,b=237]"
    assert (int(table["imageWidth"]), int(table["imageHeight"])) == (
        lut_viewer.IMAGE_WIDTH, lut_viewer.IMAGE_HEIGHT)
    assert table["isGrayscale"] == "true" and table["drawSteps"] == "false"
    assert int(table["textBaseline"]) == 177
    assert "OffScreenImage" in table["offscreenProbe"], (
        "the probe says which class the surface is, which is the half of the reading the "
        "field read cannot give")
    assert (pathlib.Path(__file__).resolve().parent.parent / table["png"]).exists()


def test_the_committed_png_is_the_picture_this_port_draws():
    """Pixel for pixel, against the image a reader can open — not against a digest.

    This is the assertion the cell cannot make. A digest says *not this*; a mismatch here
    says which column, which row and whether it is a glyph, a line or the one column `:53`
    never paints.
    """
    from PIL import Image

    png = Image.open(pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
                     / "lut-viewer-picture.png").convert("RGB")
    rgb = np.asarray(png, dtype=np.uint32)
    reference = (0xFF000000 | (rgb[..., 0] << 16) | (rgb[..., 1] << 8)
                 | rgb[..., 2]).astype(np.uint32)

    lut = Lut(np.arange(256, dtype=np.uint8).repeat(3).reshape(256, 3))
    source = ImagePlus("s", np.zeros((1, 1, 1, 4, 4), dtype=np.uint8), GRAY8)
    source.color_model = lut
    _install_window_stand_in()
    viewer = lut_viewer.LutViewer()
    viewer.setup("", source)
    picture = viewer.run(source.processor())

    drawn = picture.planes.plane(0, 0, 0)
    assert drawn.shape == reference.shape
    differing = np.argwhere(drawn != reference)
    assert differing.size == 0, f"{len(differing)} pixels differ, first at {differing[:3]}"


def test_the_last_column_is_the_one_the_fill_misses_and_the_reference_measured_it():
    """`:53`'s `fillRect(-1, 0, 326, 188)` covers `-1..324`, so column 325 is untouched.

    The reference reads that column off its own raster rather than asserting it, which is
    what makes `CREATED_IMAGE_PIXEL` a measurement with two witnesses instead of a reading.
    """
    table = dict(line.rstrip("\n").split("\t", 1)
                 for line in (pathlib.Path(__file__).resolve().parent.parent / "docs"
                              / "wayfinder" / "lut-viewer-picture.tsv")
                 .read_text(encoding="utf-8").splitlines()[1:])
    # Nashorn prints a Java int as a JavaScript number, so an opaque pixel is signed.
    assert int(table["lastColumn"]) & 0xFFFFFFFF == lut_viewer.CREATED_IMAGE_PIXEL
    assert lut_viewer.CREATED_IMAGE_PIXEL == 0xFFEDEDED


def test_a_scratch_specimen_of_the_row_can_be_rebuilt_without_a_jvm():
    """The survey's `--measure-lut` is the only way to re-take the PNG, and it names the
    command line in its own header so `tools/fiji_locks.py` can read which lock it needs.

    Neither lock: a bare JVM with one jar on the classpath. A reference whose header names
    no command line reads as UNMARKED, which is the census refusing to guess.
    """
    head = (pathlib.Path(__file__).resolve().parent.parent / "tools"
            / "lut_picture_reference.js").read_text(encoding="utf-8")[:2000]
    assert "glyph_grey_survey.py --measure-lut" in head
    assert "jjs.exe" in head
    assert "no Fiji" in head
