"""`File ▸ Import`'s seven remaining rows, seven ij1 classes, one submenu — #331.

`docs/wayfinder/import-rows.md` is the prose; this is what grades it. Three rows ran at #331
and four refused on a mechanism, every one of the four naming a mechanism another row had
already named — so that ticket's whole cost to the mechanism vocabulary was zero.

**ALL SEVEN RUN AS OF [#637](https://github.com/aseeber/PyFiji/issues/637)**, and the four
refusals left one at a time over 306 issue numbers: `Raw...` at
[#510](https://github.com/aseeber/PyFiji/issues/510), `Text File... ` at
[#528](https://github.com/aseeber/PyFiji/issues/528), `TIFF Virtual Stack...` at
[#581](https://github.com/aseeber/PyFiji/issues/581) and `AVI...` last. Nothing below is
deleted for it: §6 is a derivation over `OWNED`'s own outcome column, so it goes on asking
the registry the same questions and gets an empty set back. An empty population is what this
submenu's claim looks like when it is finished, and a test that had been rewritten into a
list of surviving labels could not have said so.

THE SPECIMEN IS ONE FILE AND IT IS IN NO ROW'S FORMAT
=====================================================
The effect sweep hands every `File ▸ Import` row the same `path=<tmp>/o.tif`
(`tools/command_effects.js:517`) — the 224-byte TIFF #372 rebuilt through PyFiji's own
`FileSaver` — so all seven cells are one file read seven ways. §2 rebuilds it here for the
same reason that ticket did: nothing out of `build/` is involved, so this file grades on a
cold checkout.

WHAT EACH SECTION GRADES
========================
    §1  the seven rows are discharged, and by which route          the registry
    §2  the specimen, byte for byte                                FileSaver
    §3  `Text Image... `'s cell, and `XY Coordinates... `' too     the log line
    §4  `TextReader`'s walk on real text                            arithmetic
    §5  `Stack From List...`'s cell, 158 bytes of it                the log line
    §6  the refusals — now none — and the vocabulary they cost      MECHANISM_GAPS
    §7  `LutLoader.openTextLut`, which this ticket un-refused       the palette
"""
from __future__ import annotations

import ast
import io
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (avi_reader, executer, file_info_virtual_stack,      # noqa: E402
                        list_virtual_stack, lut_loader, macro, prefs,
                        raw as raw_module,
                        text_file_reader, text_reader, xy_reader)
from pyfiji.ij1.file_info import FileInfo                          # noqa: E402
from pyfiji.ij1.file_saver import FileSaver                        # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                        # noqa: E402
from pyfiji.ij1.lut import SIZE                                    # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

ROWS = {r["label"]: r for r in cs.effects()}

#: `command_effects.js:1970-1977` — the 8x8 image the harness answers every file dialog with.
#: `oi.set(x, y, x*8+y)` on a `ByteProcessor(8, 8)`, so column `x` row `y`. Copied from
#: `tests/test_lut_loader.py`, which is the file that first needed it.
O_TIF_PIXELS = np.array([[x * 8 + y for x in range(8)] for y in range(8)], dtype=np.uint8)

#: Derived rather than copied — §2 rebuilds the file and reads this off it.
O_TIF_BYTES = 224

#: The seven rows this ticket owns, in `IJ_Props.txt`'s order, against the module that
#: answers each and how. **Three of the seven labels carry a trailing space**, which is
#: `IJ_Props.txt`'s own spelling and the key `executer.COMMANDS` holds — `import04`,
#: `import05` and `import12` have one and `import02`, `import09`, `import10` and `import11`
#: do not.
OWNED = {
    # **`Raw...` ran at [#510](https://github.com/aseeber/PyFiji/issues/510)**, which built
    # `ij.io.FileOpener` and `ij.io.ImageReader` under it and `ij.io.ImportDialog` in front of
    # it. §8 is its cell.
    "Raw...": (raw_module, "runs"),                               # import02
    "Text Image... ": (text_reader, "runs"),                      # import04
    # **`Text File... ` ran at [#528](https://github.com/aseeber/PyFiji/issues/528)**, which
    # built `ij.text.TextWindow`'s **fourth** constructor — the one that does not call
    # `create` — with `openFile` and `load` under it. §9 is its cell.
    "Text File... ": (text_file_reader, "runs"),                  # import05
    "Stack From List...": (list_virtual_stack, "runs"),           # import09
    # **`TIFF Virtual Stack...` ran at
    # [#581](https://github.com/aseeber/PyFiji/issues/581)**, which built
    # `TiffDecoder.getTiffInfo` — as `opener.get_tiff_info` — and `ij.VirtualStack` in one
    # commit, because #556 had measured that the first alone frees no row. §10 is its cell.
    "TIFF Virtual Stack...": (file_info_virtual_stack, "runs"),   # import10
    # **`AVI...` ran at [#637](https://github.com/aseeber/PyFiji/issues/637)**, which built
    # the RIFF demuxer against `docs/wayfinder/avi-reader-reference.tsv` — 76 rows ij1's own
    # `AVI_Reader` answered under `jjs`, over 64 AVI files the same instrument wrote. It is
    # the **last** of the seven, so this dict's `refuses` column is now empty and §6 below
    # grades that emptiness rather than a name.
    "AVI...": (avi_reader, "runs"),                               # import11
    "XY Coordinates... ": (xy_reader, "runs"),                    # import12
}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the thread name.

    The thread name goes back for `tests/test_lut_loader.py`'s reason: `macro.get_options`
    gates on it (`Macro.java:86-95`), and a leaked `Run$_` name makes a *later* file's dialog
    take the macro fork.
    """
    name = __import__("threading").current_thread().name
    yield
    __import__("threading").current_thread().name = name
    macro.set_options(None)


def o_tif(tmp_path):
    """The harness's own file, written here through PyFiji's `FileSaver`."""
    path = tmp_path / "o.tif"
    assert FileSaver(ImagePlus("o", O_TIF_PIXELS)).save_as_tiff(str(path))
    return path


def logged():
    """The Log's lines with `ij.py`'s `<<error>>` marker stripped.

    `IJ.log(title2 + ": " + msg)` (`IJ.java:846`) is what an error redirected under a macro
    writes; the marker is PyFiji's own and `ij.py`'s `IJ.error` says why it is there.
    """
    return [line.replace("<<error>> ", "", 1) for line in IJ.logs]


# ===========================================================================
# 1. The seven rows are discharged, and the registry is what says so
# ===========================================================================

def test_all_seven_rows_are_discharged_and_each_is_owned_by_one_module():
    """#331's acceptance criterion, asked of the registry rather than of a document.

    A row is discharged when it runs or when it refuses by a mechanism — `NotBuilt` is
    neither, and `NotBuilt` is what all seven said before this ticket.
    """
    claimed = executer._register_command_modules()
    for label, (module, outcome) in OWNED.items():
        assert claimed.get(label) == module.__name__, label
        factory = executer.COMMANDS[label][0]
        if outcome == "runs":
            assert factory is module.MENU_COMMAND, label
            assert cs.is_built(factory, label), label
        else:
            assert factory is executer.NeedsMechanism, label
            assert label in executer.MECHANISM_GAPS, label
    assert not [label for label in OWNED
                if executer.COMMANDS[label][0] is executer.NotBuilt]


def test_the_three_labels_with_a_trailing_space_are_the_props_files_own():
    """The spelling, asserted because a key is what a click looks up.

    `IJ_Props.txt` is the source and `menus` reads it, so this asks the props file rather
    than the modules: a module that trimmed its key would register a label no row carries and
    the row would go on refusing as `NotBuilt` with nothing in the tree looking wrong.
    """
    props = (pathlib.Path(executer.__file__).parent / "IJ_Props.txt").read_text(
        encoding="latin-1").splitlines()
    entries = dict(line.split("=", 1) for line in props if line.startswith("import"))
    assert [label for label in OWNED if label.endswith(" ")] == [
        "Text Image... ", "Text File... ", "XY Coordinates... "]
    for key, label in (("import02", "Raw..."), ("import04", "Text Image... "),
                       ("import05", "Text File... "), ("import09", "Stack From List..."),
                       ("import10", "TIFF Virtual Stack..."), ("import11", "AVI..."),
                       ("import12", "XY Coordinates... ")):
        # The props value is `"<label>",<class>` — the label quoted, so the trailing space is
        # inside the quotes and a reader trimming the line would not lose it. That is why
        # this asks the file rather than a parse of it.
        assert entries[key].startswith(f'"{label}"'), (key, entries[key])


def test_the_backlog_moves_by_four_where_the_destination_moves_by_seven():
    """The two numbers #331's body warns about, asserted against each other.

    A `NeedsMechanism` row stays in the backlog by design (#147), so the rows that refuse are
    discharged and still counted. That is not a discrepancy to be reconciled — it is what the
    two instruments measure, and the assertion here is that the *difference* is exactly the
    refusals rather than some other pair of rows drifting.

    **Three ran at #331 and four do since
    [#510](https://github.com/aseeber/PyFiji/issues/510)**, which is why this test's name
    moved and its body did not: the derivation reads `OWNED`'s own outcome column, so the
    numbers are the ones the registry answers rather than ones written here.
    """
    left = {row["path"] for row in cs.backlog_rows(*cs.pyfiji_rows())}
    ours = {f"File > Import > {label}" for label in OWNED}
    assert {path for path in ours if path in left} == {
        f"File > Import > {label}" for label, (_m, outcome) in OWNED.items()
        if outcome == "refuses"}


# ===========================================================================
# 2. The specimen — one file, and every cell in this submenu is a read of it
# ===========================================================================

def test_the_harness_file_is_this_writers_own_tiff(tmp_path):
    """`command_effects.js:1970-1974`'s `o.tif`, rebuilt through PyFiji's `FileSaver`.

    #372 needed this file for one row's *length*; this ticket needs its **bytes**, because
    six of the seven cells are a read of them. Deriving it from the recipe rather than reading
    `build/cef/pristine/o.tif` is what makes the sections below survive a cold checkout.

    The first line is what `Stack From List...` echoes and what `TextReader` tokenises, so its
    length is asserted here: 158 bytes, ending at the `\\n` the ImageJ header carries after
    `ImageJ=1.54p`.
    """
    path = o_tif(tmp_path)
    raw = path.read_bytes()
    assert len(raw) == O_TIF_BYTES
    first_eol = min(i for i, b in enumerate(raw) if b in (10, 13))
    assert first_eol == 158 and raw[first_eol] == 10
    assert raw[:4] == b"MM\x00*", "big-endian TIFF, which is what ij1's writer emits"
    assert b"ImageJ=1.54p" in raw[:first_eol]


# ===========================================================================
# 3. `Text Image... `'s cell — and `XY Coordinates... `' is the same string
# ===========================================================================

@pytest.mark.parametrize("label", ["Text Image... ", "XY Coordinates... "])
def test_the_recorded_log_is_this_readers_own_message(tmp_path, label):
    """**Both rows' cells**, derived from this side's message by the reference's own escaping.

    `command-effects.tsv:51` and `:59` are byte-identical on both specimens, and neither key
    is one PyFiji produces (`command_survey.PRODUCED`), so this is #372's route: take the
    message this side writes, apply `command_effects.js:1599`'s newline escape, and compare
    with the recorded `log=` term.

    The message is `TextReader`'s on **both** rows, because `XY_Reader.run:18` delegates and
    never reaches a message of its own — which is why one string grades four cells.
    """
    for which in ("after_a", "after_b"):
        recorded = dict(cs.cell_keys(ROWS[label][which]))
        assert recorded["wins"] == "Results|Log"
        assert recorded["log"] == (
            "Text Reader: Line 2 is not the same length as the first line. \\n ")
    ip = text_reader.open_text(str(o_tif(tmp_path)))
    assert ip is None, "no image, which is the cell's own `nimg` staying put"
    assert logged() == [
        f"{text_reader.ERROR_TITLE}: Line 2 is not the same length as the first line."]
    # `IJ.getLog()` returns the window's whole text, so every line is terminated — which is
    # the trailing ` \n ` of the recorded value (`command_effects.js:1599`).
    assert (logged()[0] + "\n").replace("\n", " \\n ") == recorded["log"]


def test_the_guard_is_reached_under_every_candidate_charset(tmp_path):
    """**This row's own cell cannot say which charset `FileReader` used**, and that is the
    finding: all three candidates reach the same message over these 224 bytes.

    They disagree about `width` — 4, 3 and 6 — and the cell records no width, so nothing in
    it discriminates. The row that does is `Stack From List...`; see §5.
    """
    raw = o_tif(tmp_path).read_bytes()
    for charset in ("cp1252", "latin-1", "utf-8"):
        with pytest.raises(text_reader.TextReaderError) as raised:
            text_reader.count_lines(raw.decode(charset, errors="replace"))
        assert str(raised.value) == "Line 2 is not the same length as the first line."
    # The three widths, taken on the first line **and its newline** — the guard raises before
    # `count_lines` can return one, so the discrimination is shown where `width` is set
    # (`:118-119`) rather than where the walk stops.
    firsts = {charset: text_reader.count_lines(
        raw[:159].decode(charset, errors="replace"))[1]
        for charset in ("cp1252", "latin-1", "utf-8")}
    assert firsts == {"cp1252": 4, "latin-1": 3, "utf-8": 6}, (
        "three charsets, three widths, and the cell records none of them")


# ===========================================================================
# 4. `TextReader`'s walk, on text that is actually text
# ===========================================================================

def write(tmp_path, name, text):
    path = tmp_path / name
    io.open(path, "w", encoding="utf-8", newline="").write(text)
    return path


def test_a_two_column_file_opens_as_a_two_column_float_plane(tmp_path):
    """The arm no cell in this submenu reaches, graded against the class's own source.

    Tab and comma are both separators (`:106` makes `,` whitespace), so the two files below
    are one image — which is Jay Unruh's 2008 change the class docstring credits.
    """
    tabs = text_reader.open_text(str(write(tmp_path, "t.txt", "1\t2\n3\t4\n5\t6\n")))
    commas = text_reader.open_text(str(write(tmp_path, "c.txt", "1,2\n3,4\n5,6\n")))
    assert tabs.shape == (3, 2) and tabs.dtype == np.float32
    assert np.array_equal(tabs, commas)
    assert np.array_equal(tabs, [[1, 2], [3, 4], [5, 6]])
    assert IJ.logs == [], "a file that reads is not a file that reports"


def test_an_all_nan_first_row_is_dropped_as_a_header_and_a_nan_first_token_is_not(tmp_path):
    """`:67-75`, the one guess this class makes, and the exception ij1 wrote into it.

    A first row of words that parse to nothing is assumed to be column headings — unless the
    very first token *is* `NaN` or `nan`, in which case the row is data.
    """
    headed = text_reader.open_text(str(write(tmp_path, "h.txt", "X\tY\n3\t4\n5\t6\n")))
    assert headed.shape == (2, 2) and np.array_equal(headed, [[3, 4], [5, 6]])
    kept = text_reader.open_text(str(write(tmp_path, "n.txt", "NaN\tNaN\n3\t4\n5\t6\n")))
    assert kept.shape == (3, 2) and np.isnan(kept[0]).all()


def test_the_line_number_in_the_message_is_where_it_stopped_and_width_is_the_first_line(
        tmp_path):
    """`:120-121` compares against the **previous** line and the message names *the first*.

    So a 4, 4, 3 file says `Line 3` — the number is where the walk stopped and the claim is
    about line 1, which are two different things on the same line of ij1.
    """
    with pytest.raises(text_reader.TextReaderError) as raised:
        text_reader.count_lines("1 2 3 4\n5 6 7 8\n9 10 11\n")
    assert str(raised.value) == "Line 3 is not the same length as the first line."
    assert text_reader.count_lines("1 2 3 4\n5 6 7 8\n")[:2] == (2, 4)


def test_an_empty_line_is_not_a_line_and_a_final_line_counts_only_if_it_is_wide_enough(
        tmp_path):
    """`:116-117` and `:134-135`, the two places this walk counts differently from a reader.

    A blank line between rows is nothing; a last line with no newline is a line **only** when
    it is as wide as the first, so a short tail is dropped in silence rather than raising.
    """
    assert text_reader.count_lines("1 2\n\n3 4\n")[:2] == (2, 2)
    assert text_reader.count_lines("1 2\n3 4")[:2] == (2, 2)
    assert text_reader.count_lines("1 2\n3 4\n5")[:2] == (2, 2), "the short tail is dropped"


def test_the_row_shows_the_plane_it_read_through_the_macro_arm(tmp_path, monkeypatch):
    """The whole row, on a file that is a text image — dialog, walk and `show`.

    The macro options carry `path=`, which is the key `OpenDialog` falls back to and the one
    the reference used, so this is the row's own arm and not a call into `open_text`.

    `image_plus.show_listener` is the door a window opens through and it is process-wide;
    standing a recorder in it asserts what `run` handed to `show` — the title and the plane —
    without a widget, which is `conftest.sample_row_state`'s reason for saving that global.
    """
    from pyfiji.ij1 import image_plus as image_plus_module

    shown = []
    monkeypatch.setattr(image_plus_module, "show_listener", shown.append)
    path = write(tmp_path, "img.txt", "1\t2\n3\t4\n5\t6\n")
    macro.set_options(f"path={path}")
    __import__("threading").current_thread().name = "Run$_pyfiji"
    reader = text_reader.TextReader()
    reader.run("")
    assert reader.get_name() == "img.txt"
    assert len(shown) == 1 and shown[0].title == "img.txt"
    assert shown[0].bit_depth() == 32, "a text image is `FloatProcessor`'s, `:64`"
    assert np.array_equal(shown[0].plane(), [[1, 2], [3, 4], [5, 6]])


# ===========================================================================
# 5. `Stack From List...`'s cell — 158 bytes of TIFF, read back as a file path
# ===========================================================================

def test_the_first_line_of_the_tiff_is_what_the_row_reports_missing(tmp_path):
    """The cell, term by term, and **the charset measurement for the whole submenu**.

    `command-effects.tsv:56`'s `log=` holds `þ` (U+00FE), `’` (U+2019) and a non-breaking
    space (U+00A0) where the file's bytes are `0xFE`, `0x92` and `0xA0`. U+2019 for `0x92` is
    **windows-1252's** mapping and no other candidate's: `ISO-8859-1` gives U+0092 and
    `UTF-8` gives U+FFFD. So the platform default `FileReader` decoded with on the reference
    install is measured here, by a row whose own message is an accident of being handed a
    TIFF.
    """
    path = o_tif(tmp_path)
    entries = list_virtual_stack.open_list(str(path), charset="cp1252")
    line = entries[0]
    assert len(line) == 158
    assert [hex(ord(ch)) for ch in line if ord(ch) > 127] == ["0xfe", "0x2019", "0xa0"]
    for which in ("after_a", "after_b"):
        recorded = dict(cs.cell_keys(ROWS["Stack From List..."][which]))
        assert recorded["wins"] == "Results|Log"
        assert recorded["threw"] == "java.lang.RuntimeException: Macro canceled"
        # The reference strips every C0 control at source (`command_effects.md:614-623`), so
        # the recorded value is this line with its NULs and its vertical tab gone.
        for ch in line:
            if ord(ch) >= 32:
                assert ch in recorded["log"], repr(ch)


def test_the_row_reports_the_missing_first_file_and_aborts_the_macro(tmp_path):
    """`:38-42`, the statement the cell stops on, through the row's own arm.

    Two findings in one path. `File.exists()` answers **false** for a name the filesystem
    cannot hold, where `os.path.exists` *raises* for the NULs in this line — so
    `list_virtual_stack.file_exists` is ij1's `false`. And `IJ.error` with a title aborts a
    running macro, which is the cell's `threw=` term.
    """
    path = o_tif(tmp_path)
    macro.set_options(f"path={path}")
    __import__("threading").current_thread().name = "Run$_pyfiji"
    stack = list_virtual_stack.ListVirtualStack()
    stack.run("")
    assert macro.aborted(), "the cell's threw= term"
    assert len(logged()) == 1
    line = list_virtual_stack.open_list(str(path))[0]
    assert logged()[0] == (f"{list_virtual_stack.ERROR_TITLE}: "
                           f"{list_virtual_stack.MISSING_FIRST_FILE}{line}")


def test_a_path_python_cannot_ask_about_is_ij1s_false(tmp_path):
    """`file_exists` on the cell's own line, and on a name that is merely absent.

    Both answer `False` and only one of them would have raised, which is the whole reason the
    function exists.
    """
    assert list_virtual_stack.file_exists("MM\x00*\x00nonsense") is False
    assert list_virtual_stack.file_exists(str(tmp_path / "nothing-here")) is False
    assert list_virtual_stack.file_exists(str(tmp_path)) is True


def test_the_list_reader_stops_at_the_first_blank_or_indented_line(tmp_path):
    """`:101-107`'s loop **breaks**, so the list is a leading run and not every line.

    A tab-indented line is kept, because the test is a space — which is worth an assertion
    rather than a comment, since the two look the same in a file.
    """
    path = write(tmp_path, "l.txt", "one\ntwo\n\nthree\n")
    assert list_virtual_stack.open_list(str(path)) == ("one", "two")
    indented = write(tmp_path, "i.txt", "one\n two\nthree\n")
    assert list_virtual_stack.open_list(str(indented)) == ("one",)
    tabbed = write(tmp_path, "t.txt", "one\n\ttwo\n")
    assert list_virtual_stack.open_list(str(tabbed)) == ("one", "\ttwo")


def test_an_empty_list_is_its_own_message(tmp_path):
    """`:33-36`, the guard above the one the cell reaches."""
    macro.set_options(f"path={write(tmp_path, 'e.txt', '')}")
    __import__("threading").current_thread().name = "Run$_pyfiji"
    list_virtual_stack.ListVirtualStack().run("")
    assert logged() == [f"{list_virtual_stack.ERROR_TITLE}: "
                        f"{list_virtual_stack.EMPTY_LIST}"]


def test_the_stack_half_refuses_by_name_and_the_url_arm_with_it(tmp_path):
    """`:44-49` and `:119-126`, the two arms past the cell.

    Both name what PyFiji does not have rather than what ij1 does:
    `VirtualStack.getProcessor`'s names/path arm, which `folder_opener.run` names for its
    own `Use virtual stack` arm, and `IJ.openUrlAsString`, which is `lut_loader`'s split
    one class over.

    **The first sentence named the bare class until
    [#581](https://github.com/aseeber/PyFiji/issues/581)**, which built `ij.VirtualStack` —
    and built only the flat half `ij.plugin.FileInfoVirtualStack` inherits. What this row
    wants is the other half, because a *list* of files is one path per plane where a TIFF
    virtual stack is one path at many offsets. A claim left at class granularity would read
    as paid; `tools/claim_audit.py` is the instrument that would have said so.
    """
    real = write(tmp_path, "real.txt", "1 2\n3 4\n")
    listing = write(tmp_path, "list.txt", f"{real}\n")
    macro.set_options(f"path={listing}")
    __import__("threading").current_thread().name = "Run$_pyfiji"
    with pytest.raises(NotTranscribed) as raised:
        list_virtual_stack.ListVirtualStack().run("")
    assert "VirtualStack.getProcessor" in str(raised.value), (
        "the method and not the class as of #581, which built the class's flat half")
    assert "one path per plane" in str(raised.value)
    with pytest.raises(NotTranscribed) as url:
        list_virtual_stack.open_url("http://example.invalid/list.txt")
    assert "openUrlAsString" in str(url.value)


# ===========================================================================
# 6. The refusals, and the mechanism vocabulary they cost
# ===========================================================================

def test_the_refusals_name_their_mechanisms_and_two_of_them_are_this_submenus_own():
    """The doc's mechanism column, derived — and the ticket's headline, asserted.

    `mechanism_named` is `command_survey`'s reader, so a sentence that stopped matching its
    declared name would show up here rather than in a document. The second assertion is what
    made #331's claim checkable: every name its four refusals used was also used by a row
    **outside** this submenu, so none of the four introduced vocabulary.

    **That claim went false twice and then half of it came back.** `AVI...` broke it at
    #507 (see below), and [#510](https://github.com/aseeber/PyFiji/issues/510) broke it
    again from the other direction: building `ij.io.FileOpener` ran `Raw...`, which left
    `TIFF Virtual Stack...` alone on a name no other row in the tree used — and the name
    itself moved, to the call one *above* the class that was built. Then
    [#581](https://github.com/aseeber/PyFiji/issues/581) ran that row and
    `TiffDecoder.getTiffInfo` left `MECHANISM_NAMES` with it, so one refusal was left in
    this submenu and it was still the one that owned its name outright.

    **AND AT [#637](https://github.com/aseeber/PyFiji/issues/637) THAT LAST ONE RAN, SO THE
    CLAIM IS TRUE AGAIN BY BEING VACUOUS.** `AVI_Reader's RIFF demuxer` left
    `MECHANISM_NAMES` with the row, and the dict below is empty rather than deleted: both
    assertions are derivations over `OWNED`, and an empty `named` is what makes the second
    one — *no name here is this submenu's own* — hold for the only reason that can never go
    stale. The struck entry stays as the record of the two tickets it was wrong for.
    """
    named = {label: cs.mechanism_named(executer.MECHANISM_GAPS[label])
             for label, (_m, outcome) in OWNED.items() if outcome == "refuses"}
    assert named == {
        #: ~~`Text File... `: `a non-image top-level window`~~ — **ran at
        #: [#528](https://github.com/aseeber/PyFiji/issues/528)**, and it is the row whose
        #: departure finally costs this dict its *shared* name: the entry it named has twenty
        #: labels left across the tree and none of them is in this submenu, so the
        #: `elsewhere` assertion below now subtracts a set of two from a set of two.
        #: #331's no-new-vocabulary claim is unaffected — the name is still not this
        #: submenu's — but the submenu no longer contributes a row to it.
        #: ~~`TIFF Virtual Stack...`: `TiffDecoder.getTiffInfo`~~ — **ran at
        #: [#581](https://github.com/aseeber/PyFiji/issues/581)**. It was
        #: `ij.io.FileOpener` until #510, which moved the name *upwards* to the call one
        #: above the class it had built; #581 paid that call and the `ij.VirtualStack`
        #: behind it together, and the entry left `MECHANISM_NAMES` as the first one this
        #: vocabulary has lost to a ticket that paid the half it did **not** name.
        #: **`IJ.getDirectory's unbuilt arms` until
        #: [#500](https://github.com/aseeber/PyFiji/issues/500)**, which built all ten and
        #: drove the row to find out where it stops instead; then `ij.gui.MultiLineLabel`
        #: until [#507](https://github.com/aseeber/PyFiji/issues/507), which drove it again
        #: under #502's rule and found the queue was reading a **click** against a cell
        #: taken from a macro.
        #:
        #: **This row is where the submenu's no-new-vocabulary claim finally fails**, and
        #: the assertion below is edited rather than deleted so that the failure is on the
        #: record: `AVI_Reader's RIFF demuxer` is used by no row outside this submenu,
        #: because it is used by no other row at all. #500 declared that name, retired it
        #: inside the same ticket, and #507 brought it back — so the claim held for two
        #: tickets on a filing that was wrong, which is a worse way to be right than being
        #: wrong would have been.
        #: ~~`AVI...`: `AVI_Reader's RIFF demuxer`~~ — **ran at
        #: [#637](https://github.com/aseeber/PyFiji/issues/637)**, which built the demuxer
        #: and retired the name. It is the last of the seven and the only one of the four
        #: whose mechanism was retired **partly built**: five arms still refuse by name in
        #: `avi_reader.ARM_GAPS`, and none of them has a label waiting on it, which is the
        #: difference between a mechanism's last statement and a mechanism's last label.
    }
    elsewhere = {cs.mechanism_named(sentence)
                 for label, sentence in executer.MECHANISM_GAPS.items()
                 if label not in OWNED}
    assert set(named.values()) - elsewhere == set(), (
        "#331's no-new-vocabulary claim is true of this submenu again and it is vacuous: "
        "there is no refusing row left to name anything — #507 is where it first failed, "
        "#510 made a second such name, #581 retired that one and #637 retired this one")


def test_no_refusing_row_in_this_submenu_has_two_doors_left_to_keep_in_step():
    """The population of `_refuse`-shaped rows here, derived — and the loop is now **empty**.

    This was a `parametrize` over the labels whose class door and row door are one
    statement, and the list emptied one label at a time: `Text File... ` left at
    [#528](https://github.com/aseeber/PyFiji/issues/528) because its row runs, `AVI...` left
    at [#500](https://github.com/aseeber/PyFiji/issues/500) because its two doors stopped
    being one — a click raises out of `ij1/generic_dialog.py` nine statements before
    `avi_reader._refuse` is reached — and `TIFF Virtual Stack...` left at
    [#581](https://github.com/aseeber/PyFiji/issues/581) because its row runs too.

    **Kept as a derivation rather than deleted**, because the property it guarded is not
    about those three labels: a module whose `MENU_GAPS` value and whose `_refuse` body
    spell the mechanism twice is a module where the two drift silently, and the next
    refusing row added to this submenu should either have one spelling or be exempted on
    the record. So this asks the registry which rows have both doors and runs the equality
    on whatever comes back — zero today, and as of
    [#637](https://github.com/aseeber/PyFiji/issues/637) zero for a second reason: the one
    row that still had both doors has no `MENU_GAPS` entry at all, because it runs.

    **The exemption went with it, and that is the half worth keeping.** `AVI...` was exempt
    here from #500 to #637 on the ground that its two doors were deliberately different, so
    this file held a named exception to a rule that had no other instance — and an exemption
    outlives the thing it excused unless somebody deletes it. The `exempt <= both` assertion
    below is what makes that deletion checkable rather than remembered, and it is the same
    shape as the sentence `ij1/drag_and_drop.py` had gone stale on in the other direction.
    """
    #: Empty since #637. `ij1/avi_reader.py` still has a `_refuse` — `ARM_GAPS`' five arms
    #: raise through it — and no longer has a `MENU_GAPS` value, so the row is not in this
    #: population at all and needs no exception to the rule.
    exempt: dict[str, str] = {}
    both = [label for label, (module, outcome) in OWNED.items()
            if outcome == "refuses" and getattr(module, "MENU_GAPS", None)
            and hasattr(module, "_refuse")]
    assert both == [], (
        "every row in this submenu runs, so the population is empty; a new refusing row "
        "here joins the loop below rather than an exemption list")
    assert set(exempt) <= set(both), "an exemption for a row that no longer has two doors"
    for label in [l for l in both if l not in exempt]:   # pragma: no cover - empty today
        module, _ = OWNED[label]
        with pytest.raises(NotTranscribed) as direct:
            module._refuse()
        factory, arg = executer.COMMANDS[label]
        with pytest.raises(NotTranscribed) as row:
            factory().run(arg)
        assert str(direct.value) == str(row.value)
        assert module.NOT_TRANSCRIBED_SENTENCE in str(row.value)


def test_the_avi_rows_default_argument_is_eager_and_now_answers():
    """#331's sharpest finding, kept after the thing it found was paid.

    `AVI_Reader.showDialog:513` is `Prefs.get(PATH_KEY, IJ.getDir("downloads")+"movie.avi")`
    and Java evaluates that argument before the call, so `default_path` could not answer a
    stored preference without asking for the arm. That was the row's refusal from #331 to
    [#500](https://github.com/aseeber/PyFiji/issues/500); the eagerness is unchanged and
    what moved is the arm, so the test moves with it rather than being deleted.

    The two halves of the expression are graded apart — the directory against
    `IJ.getDirectory` and the file name against `AVI_Reader.java:513` — which is
    `test_the_arm_is_built_and_the_preference_default_is_the_expression_ij1_writes`'s shape
    one submenu over, and is what stops a path this repo typed from passing as ij1's.
    """
    from pyfiji.ij1 import prefs
    from pyfiji.ij1.ij import NAMED_DIRECTORY_TITLES, get_directory

    assert avi_reader.DIRECTORY_ARM in NAMED_DIRECTORY_TITLES
    directory = get_directory(avi_reader.DIRECTORY_ARM)
    assert directory is not None
    assert (prefs.AVI_READER_PATH.default
            == directory + avi_reader.DEFAULT_FILE_NAME)
    assert avi_reader.default_path() == prefs.AVI_READER_PATH.default
    assert avi_reader.DEFAULT_FILE_NAME not in directory


def test_the_avi_rows_two_doors_are_one_statement_again_and_it_is_ij1s():
    """~~**The finding [#500](https://github.com/aseeber/PyFiji/issues/500) could only get by
    running the row**~~ — **both doors open as of
    [#637](https://github.com/aseeber/PyFiji/issues/637)**, and the thing that had made them
    two is gone from under them.

    `ij1/avi_reader.py` had said *"Build it and the next absence is the demuxer"*, which was
    true of the arm the reference took and false of a click: `showDialog:529` is a two-line
    `addMessage`, so `GenericDialog` builds an `ij.gui.MultiLineLabel`, and for seven tickets
    `ij1/generic_dialog.py` could not lay that dialog out while a macro — which builds and
    disposes **without** laying out — sailed past it to `:307`. One method, two refusals,
    chosen by `Macro.getOptions()`. [#578](https://github.com/aseeber/PyFiji/issues/578)
    built the widget and #637 built the demuxer, so neither arm raises now and the pair has
    collapsed back to one statement.

    **What is asserted here is the collapse rather than the drive.**
    `tests/test_avi_reader.py` grades the pixels against ij1's own answers over 76 measured
    rows; what belongs in this file is that the row the registry hands a click is the class
    and not `NeedsMechanism`, and that the arm the committed cell recorded is reached
    *through* `run` rather than only through `make_stack`.

    The macro arm is driven at a path that does not exist, which is `command-effects.tsv:58`:
    `openAndReadHeader:633`'s `new RandomAccessFile` throws, `:308-311` catches, and
    `exceptionMessage` is logged. The log line is matched on its **shape** and not on its
    text, because the path in it is `prefs.AVI_READER_PATH`'s default — a folder under the
    measuring machine's own home directory, which `tools/redaction_sweep.py` is right to
    forbid being written down. A first draft of this docstring named that folder and the
    sweep caught it, on the ticket whose own finding is a redaction that went one character
    too far.
    """
    assert "IJ.getDirectory" not in avi_reader.NOT_TRANSCRIBED_SENTENCE
    assert "IJ.getDirectory" not in avi_reader.DEMUXER_SENTENCE
    assert avi_reader.NOT_TRANSCRIBED_SENTENCE != avi_reader.DEMUXER_SENTENCE

    #: the row door — a click gets the class, which is what `classify_row` asks (#525)
    assert executer.COMMANDS["AVI..."][0] is avi_reader.MENU_COMMAND
    assert cs.is_built(executer.COMMANDS["AVI..."][0], "AVI...")
    assert "AVI..." not in executer.MECHANISM_GAPS
    assert avi_reader.MENU_GAPS == {}

    #: the macro arm — `run:307` and the catch three statements into it
    macro.set_options("path=[nope]")
    IJ.set_macro_running(True)
    try:
        assert avi_reader.AVI_Reader().run("") is None, "ij1's run returns void"
    finally:
        macro.set_options(None)
        IJ.set_macro_running(False)
    assert len(logged()) == 1
    first, _, rest = logged()[0].partition("\n")
    assert first == "AVI Reader: An error occurred reading the AVI file."
    assert rest.strip().startswith("java.io.FileNotFoundException: "), (
        "exceptionMessage:1481-1484's first line, which is Throwable.toString()")
    assert macro.aborted() is True, "IJ.error with a title aborts, IJ.java:823-829"
    macro.reset_abort()
    #: and the dialog really ran on the way down: `:534` is below `:530`'s showDialog.
    assert prefs.get(prefs.AVI_READER_PATH) == prefs.AVI_READER_PATH.default


def test_the_two_sentences_are_both_kept_and_neither_can_file_this_row_again():
    """~~`DEMUXER_SENTENCE` is reached only on the macro arm, so no label carries it~~ —
    ~~it is the label's sentence as of
    [#507](https://github.com/aseeber/PyFiji/issues/507)~~ — **both are dead as of
    [#637](https://github.com/aseeber/PyFiji/issues/637), and both are still in the file.**

    The question this test has always asked survives all three of its answers: *can a
    sentence in this module file a row that does not exist?* It was asked of the demuxer
    sentence while that one was dead, then of the click sentence when the two swapped, and
    it is asked of both now — which is the strongest form it has had, because there is no
    third sentence left to be the live one.

    **Keeping a struck sentence is this tree's practice and it is the reason the question
    has to be re-asked.** `stack_writer.NOT_TRANSCRIBED_SENTENCE` is the precedent: a
    sentence that priced something real is worth more as a record than as a deletion, and
    the cost of keeping it is exactly this — prose that `command_survey.mechanism_named`
    still reads, in a module whose row now runs. A rewording that happened to match a live
    name would put `AVI...` back in the queue with nothing wrong in the tree, and
    `cs.live_refusals()` is where that would show.

    Both names are asserted out of the vocabulary rather than merely unmatched, which is
    stronger: no rewording of either sentence can reach a name that is not declared.
    """
    assert "AVI..." not in executer.MECHANISM_GAPS
    for sentence in (avi_reader.DEMUXER_SENTENCE, avi_reader.NOT_TRANSCRIBED_SENTENCE):
        assert sentence not in executer.MECHANISM_GAPS.values()
        assert sentence not in cs.live_refusals().values()
        assert cs.mechanism_named(sentence) is None
    declared = [n for n, _p in cs.MECHANISM_NAMES]
    assert ("ij.gui." + "MultiLineLabel") not in declared
    assert ("AVI_Reader's" + " RIFF demuxer") not in declared


def test_the_zip_guard_of_the_virtual_stack_row_is_reachable_and_transcribed():
    """`FileInfoVirtualStack.init:74-77`, the one branch of that class PyFiji runs.

    The test is a **string test on the name** and not a sniff, so this is asserted from both
    ends: a `.zip` name is refused unopened and a `.tif` name reaches the decoder.
    """
    assert file_info_virtual_stack.is_zip("stack.zip")
    assert not file_info_virtual_stack.is_zip("stack.tif")
    stack = file_info_virtual_stack.FileInfoVirtualStack()
    stack.init("/nowhere/", "stack.zip")
    assert logged() == [f"{file_info_virtual_stack.ERROR_TITLE}: "
                        f"{file_info_virtual_stack.ZIP_UNSUPPORTED}"]
    assert stack.info is None
    with pytest.raises(NotTranscribed):
        stack.init("/nowhere/", "stack.tif")


def test_the_raw_rows_dialog_defaults_are_the_cells_own_dimensions():
    """`ImportDialog.java:31-36` against `command-effects.tsv:49`.

    The recorded cell is a 512x512 8-bit single plane, and every one of those three numbers
    is a dialog default rather than a property of the file — which was the reading that made
    `ij.io.FileOpener` the only absent thing on that row's path, and
    [#510](https://github.com/aseeber/PyFiji/issues/510) is where that reading was cashed.

    **The numbers are the *macro* arm's, not the preferences'**, and the two agree here by
    coincidence rather than by construction: `ImportDialog.showDialog:75-80` overwrites
    width, height, offset, count and gap before the dialog is built whenever
    `Macro.getOptions()` is non-null, and the reference drove every row through `IJ.run`. So
    the assertion is against both — the preference defaults this module declares and the
    literals `import_dialog.MACRO_DEFAULTS` resets to.
    """
    from pyfiji.ij1 import import_dialog

    recorded = dict(cs.cell_keys(ROWS["Raw..."]["after_a"]))
    assert recorded["img.w"] == str(raw_module.DEFAULT_WIDTH) == "512"
    assert recorded["img.h"] == str(raw_module.DEFAULT_HEIGHT) == "512"
    assert recorded["img.n"] == str(raw_module.DEFAULT_N_IMAGES) == "1"
    assert raw_module.TYPES[raw_module.DEFAULT_TYPE_INDEX] == "8-bit"
    assert recorded["img.bd"] == "8"
    assert import_dialog.MACRO_DEFAULTS["width"] == raw_module.DEFAULT_WIDTH
    assert import_dialog.MACRO_DEFAULTS["height"] == raw_module.DEFAULT_HEIGHT
    assert import_dialog.MACRO_DEFAULTS["n_images"] == raw_module.DEFAULT_N_IMAGES
    # 512*512 from a 224-byte file: the plane is mostly the zero fill `ImageReader` leaves,
    # which is what the digest is of and which §8 reproduces.
    assert raw_module.DEFAULT_WIDTH * raw_module.DEFAULT_HEIGHT > O_TIF_BYTES


# ===========================================================================
# 7. `Raw...`'s cell, driven — #510
# ===========================================================================

def test_the_raw_row_reproduces_its_measured_cell_through_the_macro_arm(tmp_path):
    """`docs/wayfinder/command-effects.tsv:49`, every `img.` key, on the row's own arm.

    The two specimens record **identical** `after` columns for this row — the image it opens
    is the harness's `o.tif` and has nothing to do with what was in front — so one drive
    grades both, and the assertion below is over the keys the reference wrote rather than a
    subset chosen here.

    `img.px=cc6a9b5d` is the whole of the claim. 262,144 pixels of which 261,920 were never
    written: `ImageReader.read8bitImage` reads the 224 bytes that exist, calls `eofError()`
    once and leaves the remainder of the array at zero
    (`image_reader.ImageReader.eof_error`). A reader that raised at end of file, or that
    tiled the file, or that stopped the image at 224 pixels would all fail here and none of
    them would fail a dimensions check.
    """
    from pyfiji.ij1 import image_plus as image_plus_module

    path = o_tif(tmp_path)
    assert path.stat().st_size == O_TIF_BYTES
    shown = []
    image_plus_module.show_listener = shown.append
    try:
        macro.set_options(f"path={path}")
        __import__("threading").current_thread().name = "Run$_pyfiji"
        raw_module.Raw().run("")
    finally:
        image_plus_module.show_listener = None
    assert len(shown) == 1
    imp = shown[0]
    recorded = dict(cs.cell_keys(ROWS["Raw..."]["after_a"]))
    assert recorded == dict(cs.cell_keys(ROWS["Raw..."]["after_b"])), (
        "the reference's two specimens agree on this row, which is what lets one drive "
        "grade both")
    assert imp.title == recorded["img.title"] == "o.tif"
    assert (imp.width, imp.height) == (int(recorded["img.w"]), int(recorded["img.h"]))
    assert imp.bit_depth() == int(recorded["img.bd"])
    assert imp.stack_size() == int(recorded["img.n"])
    assert imp.display_range() == (float(recorded["img.dmin"]), float(recorded["img.dmax"]))
    assert cs.stack_digest(imp) == recorded["img.px"] == "cc6a9b5d"
    assert imp.changes is False and recorded["img.chg"] == "0"
    assert imp.roi is None and recorded["img.roi"] == "none"
    # The `FileInfo` the dialog built survives onto the image, which is the `img.fi` term.
    # The recorded value's directory half is the reference's `<tmp>` redaction and this
    # drive's is `tmp_path`, so the comparison is on the two halves that are not a path: the
    # file name, and the **empty url** that makes the second field `-`.
    assert recorded["img.fi"].endswith("/o.tif|-")
    assert cs.fi_string(imp.file_info).endswith("/o.tif|-")
    # And the plane really is the file's bytes followed by zeros, which is the statement the
    # digest makes and the one a reader can check by eye.
    plane = imp.plane()
    assert bytes(plane.reshape(-1)[:O_TIF_BYTES]) == path.read_bytes()
    assert not plane.reshape(-1)[O_TIF_BYTES:].any()


# ===========================================================================
# 8. The refusal #331 retired, one module over
# ===========================================================================

def test_the_text_lut_arm_reads_a_palette_now_that_the_reader_exists(tmp_path):
    """`LutLoader.openTextLut:395-415`, which refused until this ticket built `TextReader`.

    Its stated reason was *"a java.io.StreamTokenizer walk PyFiji does not have — that class
    is File ▸ Import ▸ Text Image...'s own row"*, and a refusal whose reason has gone false is
    worse than either building the arm or leaving it. So the arm is built, and this is the
    input that discriminates it from the `no-arm` band `tests/test_lut_loader.py` partitions:
    a real 256-row palette, over 768 bytes and not starting with `ICOL`.
    """
    rows = "\n".join(f"{i}\t{255 - i}\t{(i * 3) % 256}" for i in range(SIZE))
    path = write(tmp_path, "p.lut", rows + "\n")
    assert path.stat().st_size > 768
    fi = FileInfo(directory=str(tmp_path) + "/", file_name="p.lut",
                  palette=np.zeros((SIZE, 3), dtype=np.uint8))
    assert lut_loader.LutLoader()._open_text_lut(fi) == SIZE
    assert list(fi.palette[0]) == [0, 255, 0]
    assert list(fi.palette[255]) == [255, 0, 253], "(255*3)%256 == 253, ij1's own wrap"
    assert IJ.logs == []


def test_the_four_column_and_header_variants_are_cropped_the_way_ij1_crops_them(tmp_path):
    """`:405-406`'s two offsets, and the asymmetry between them.

    Width is tested for **exactly** 4 and height for **more than** 256, so a four-column file
    loses column 0 and a 257-row file loses row 0 — and a 258-row file loses only its first
    row, keeping the last.
    """
    body = [f"{i}\t{i}\t{255 - i}\t0" for i in range(SIZE)]
    path = write(tmp_path, "q.lut", "\n".join(["Index\tR\tG\tB"] + body) + "\n")
    fi = FileInfo(directory=str(tmp_path) + "/", file_name="q.lut",
                  palette=np.zeros((SIZE, 3), dtype=np.uint8))
    assert lut_loader.LutLoader()._open_text_lut(fi) == SIZE
    assert list(fi.palette[0]) == [0, 255, 0] and list(fi.palette[255]) == [255, 0, 0]
    # A file the window rejects: 300 rows is outside 256..258, so the arm answers 0 and
    # `_open_lut` reports it. The gate is a window and not a minimum.
    wide = write(tmp_path, "r.lut", "\n".join(f"{i}\t{i}\t{i}" for i in range(300)) + "\n")
    assert wide.stat().st_size > 768
    fi2 = FileInfo(directory=str(tmp_path) + "/", file_name="r.lut",
                   palette=np.zeros((SIZE, 3), dtype=np.uint8))
    assert lut_loader.LutLoader()._open_text_lut(fi2) == 0


# ===========================================================================
# 9. `Text File... `, and the constructor that is not `create` — #528
# ===========================================================================

def test_the_text_file_rows_cell_is_one_window_and_both_specimens_agree():
    """`docs/wayfinder/command-effects.tsv:52`, read rather than retyped.

    Both specimens are read, because the two agreeing is what makes this an invariant-tier
    cell. The `Results` half of `wins=` cannot be reproduced — it is an `ij.text.TextWindow`
    this port's `ResultsTable.show` still refuses — so the **delta** is derived off the
    reference's own `obs` term and that is what the row is graded against, which is
    `tests/test_text_window.py` §6's arrangement for the same reason.

    The gained title is `o.tif`, which is the harness's own specimen read **as text**: the
    file is a 224-byte TIFF and the window's title is the file's name, because
    `openFile:248-249` titles the window from the chooser's answer and not from the content.
    """
    row = ROWS["Text File... "]
    assert row["klass"] == "ij.plugin.TextFileReader"
    assert row["arg"] == ""
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "wins=Results|o.tif"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|o.tif"

    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [title for title in after.split("|") if title not in before.split("|")]
    assert gained == ["o.tif"]


def test_the_text_file_row_runs_and_leaves_the_window_the_reference_recorded(app, tmp_path):
    """**#150's landing rule**: a row that refused before #528 now runs, cell asserted.

    Driven through `executer.run_with_options` with the harness's own option string, because
    `TextWindow.openFile:231` opens an `ij.io.OpenDialog` and a chooser on somebody's screen
    is not a thing a 419-row sweep can drive — `OpenDialog.java:38-41`'s macro arm is the only
    reason this cell exists at all. The key is `path`, which is the *second* of the two the
    constructor tries: the first is the dialog's own title, `Open Text File...`, trimmed by
    `Macro.getValue` to the single word `open`.

    The listener is the application's seam with the `show()` taken out, which is what
    `ui/main_window._build_text_window` does for `tests/conftest.py`'s reason.
    """
    from pyfiji.ij1 import text_window
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.text_window import TextWindow

    path = o_tif(tmp_path)
    built = []

    def listener(p, width, height):
        win = TextWindow.from_file(p, width, height)
        built.append(win)
        return win

    text_window.file_show_listener = listener
    try:
        assert WindowManager.get_non_image_titles() == ()
        executer.run_with_options("Text File... ", "path=" + str(path).replace("\\", "/"))
        assert list(WindowManager.get_non_image_titles()) == ["o.tif"]
        assert len(built) == 1 and built[0] is not None
        win = built[0]
        assert (win.width(), win.height()) == (text_file_reader.WINDOW_WIDTH,
                                               text_file_reader.WINDOW_HEIGHT)
        assert win.get_title() == "o.tif", "openFile:249, and the panel's too"
        assert win.text_panel.title == "o.tif"                     # :248
    finally:
        for win in built:
            if win is not None:
                win.close()


def test_the_fourth_constructor_is_not_create_and_nine_statements_say_so(app, tmp_path):
    """The ticket's finding, asserted against `create`'s window rather than described.

    `TextWindow.java:141-154` does not call `create` (`:82-133`), so the window this row opens
    has **no menu bar**, no font pass, no `(Results)` title fold, no remembered-geometry
    lookup and a `TextPanel()` with no title. The sharpest of those is the first:
    `File ▸ Save As...` is on every other `TextWindow` in ij1 and is not on this one, which is
    the row one submenu away being unreachable from the keyboard of the window this row opens.

    Asserted as a **difference** between two windows of one class rather than as a list of
    absences, because a list of absences cannot tell a constructor that skipped `create` from
    a port that never built those statements.
    """
    from pyfiji.ij1 import text_window
    from pyfiji.ui.text_window import TextWindow

    path = o_tif(tmp_path)
    created = TextWindow("Everything (Results)", "", None, 400, 450)
    from_file = TextWindow.from_file(str(path), 400, 450)
    try:
        # `create:97-104` folds the title and `:141-154` has no such statement.
        assert created.get_title() == "Everything "
        assert created.is_results_table is True
        assert from_file.is_results_table is False, ":144, and no create to ask"
        # `TextPanel(title)` against `TextPanel()` — `TextPanel.java:91`'s Results popup test
        # is made on the constructor's argument, which the fourth constructor does not pass.
        assert created.text_panel.results_popup is True
        assert from_file.text_panel.results_popup is False
        # The panel was added to both, which is `add("Center", textPanel)` at `:85` and `:146`
        # and is what makes `TextPanel.getTextWindow()` answer.
        assert created.text_panel.get_text_window() is created
        assert from_file.text_panel.get_text_window() is from_file
        # And `create`'s four statements this constructor skips, derived off the **calls** it
        # makes rather than off its text — a prose mention of `_add_menu_bar` in its own
        # docstring is not a call, and a grep cannot tell the two apart.
        source = (pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ui"
                  / "text_window.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        bodies = {node.name: node for node in ast.walk(tree)
                  if isinstance(node, ast.FunctionDef)}

        def called(name):
            return {node.func.attr for node in ast.walk(bodies[name])
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}

        skipped = {"_add_menu_bar", "_set_font", "is_results_title", "remembered_geometry"}
        assert skipped <= called("_create"), "create makes all four"
        assert skipped & called("from_file") == set(), ":141-154 makes none of them"
    finally:
        created.close()
        from_file.close()


def test_read_line_knows_three_terminators_where_splitlines_knows_eleven(app, tmp_path):
    """`java.io.BufferedReader.readLine()` against `str.splitlines()`, on the harness's file.

    The javadoc terminates a line on `\\n`, `\\r` or `\\r\\n` and nothing else. Python adds
    eight more, and **this row is the one place in the port pointed at an arbitrary file** —
    the reference cell's specimen is a TIFF, whose bytes carry `\\x0b` and `\\x0c` in quantity.
    So the difference is measured on the very file the cell was taken with rather than on a
    fixture chosen to show it.
    """
    from pyfiji.ij1 import text_window

    path = o_tif(tmp_path)
    text = path.read_bytes().decode(text_window.PLATFORM_CHARSET, errors="replace")
    java = text_window.read_lines(text)
    python = text.splitlines()
    assert len(java) < len(python), "the specimen itself separates the two"
    # And the three it does know, spelled out — including that a trailing terminator makes no
    # final line, because `readLine()` answers null at end-of-file rather than `""`.
    assert text_window.read_lines("a\r\nb\rc\nd") == ["a", "b", "c", "d"]
    assert text_window.read_lines("a\n") == ["a"]
    assert text_window.read_lines("a") == ["a"]
    assert text_window.read_lines("") == []
    assert text_window.read_lines("\n\n") == ["", ""]
    # The eight Python knows and Java does not, as one line that stays one row.
    assert text_window.read_lines("a\x0bb\x0cc\x1cd\x1de\x1ef\x85g h i") == [
        "a\x0bb\x0cc\x1cd\x1de\x1ef\x85g h i"]
    assert len("a\x0bb\x0cc\x1cd\x1de\x1ef\x85g h i".splitlines()) == 9


def test_a_file_that_cannot_be_read_leaves_a_window_titled_with_the_empty_string(app,
                                                                                 tmp_path):
    """`openFile`'s middle exit — `:243-246`, which returns **true**.

    `textPanel.setTitle(name)` and `setTitle(name)` are `:248-249`, *below* the `catch`, so an
    unreadable file leaves the window up and still titled `""` — one entry in
    `WindowManager.getNonImageTitles()` whose title is the empty string. The `IJ.error` is the
    one-argument overload (`IJ.java:823-829`), which aborts a running macro after logging.

    Driven at a directory, because a directory is the one path a `read_bytes` refuses on every
    platform and a chooser could really hand over.
    """
    from pyfiji.ij1 import text_window
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.text_window import TextWindow

    (tmp_path / "folder.txt").mkdir()
    IJ.logs.clear()
    win = TextWindow.from_file(str(tmp_path / "folder.txt"), 400, 450)
    try:
        assert win is not None, ":245 returns true, so :153's dispose is not reached"
        assert win.get_title() == "", ":249 is below the catch"
        assert list(WindowManager.get_non_image_titles()) == [""]
        assert win.text_panel.get_line_count() == 0
        assert any("<<error>>" in line for line in IJ.logs), ":244"
        assert macro.aborted() is True, "IJ.error(String) aborts, IJ.java:823-829"
    finally:
        macro.reset_abort()
        win.close()


def test_a_cancelled_chooser_disposes_the_window_and_registers_nothing(app):
    """`:152-153`'s `else dispose()`, which is the one factory in the tree answering `None`.

    A cancel is `OpenDialog`'s `name` staying null (`openFile:234`), which needs the chooser
    arm rather than the macro one — `OpenDialog.java:46`'s `path==null||path.equals("")` —
    so the row is driven with an options string that carries **no** `path=`, and the chooser
    itself is a listener that answers `None`. That is `open_dialog.show_listener`'s own
    cancel contract (`OpenDialog.java:182`, `getFile()` was null) rather than a double.
    """
    from pyfiji.ij1 import open_dialog, text_window
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.text_window import TextWindow

    text_window.file_show_listener = lambda p, w, h: TextWindow.from_file(p, w, h)
    open_dialog.show_listener = lambda title, path, name: None
    try:
        executer.run_with_options("Text File... ", "nothing=1")
    finally:
        open_dialog.show_listener = None
    assert WindowManager.get_non_image_titles() == (), (
        "the window was built and disposed, so nothing is registered")


def test_a_row_reaching_the_file_window_with_no_listener_says_so_rather_than_refusing(app):
    """`text_window.open_file_window`'s `RuntimeError`, and it is **not** a `NotTranscribed`.

    `open_window`'s ruling quoted rather than re-argued: a caller that reached a window with no
    way to open one is a wiring fault in the application, not a shortfall in the port, so
    filing it as the second would put a running row back in the mechanism queue on a machine
    that merely forgot to build a window.

    Both doors are asserted, because they answer differently: the class door raises, and the
    *click* does not — `Executer.run`'s `catch (Throwable)` catches everything that is not a
    `NotTranscribed` and logs it.
    """
    from pyfiji.ij1 import text_window

    assert text_window.file_show_listener is None
    with pytest.raises(RuntimeError) as raised:
        text_file_reader.TextFileReader().run("")
    assert "file_show_listener is unset" in str(raised.value)

    logged_lines = []
    IJ.log_listener = logged_lines.append
    try:
        executer.run("Text File... ")
    finally:
        IJ.log_listener = None
    assert any("file_show_listener is unset" in line for line in logged_lines)


# ===========================================================================
# 10. `TIFF Virtual Stack...`'s cell, driven — #581
# ===========================================================================

def test_the_virtual_stack_rows_cell_is_the_same_digest_the_eager_reader_answers():
    """`command-effects.tsv:57` against `:9`, before either is driven.

    **The oracle for this row is forty-eight rows above it.** `File ▸ Open...` is handed the
    same `path=<tmp>/o.tif` and reads it eagerly through `tifffile`; this row reads it
    through `getTiffInfo`'s offset and `FileOpener`'s own reader. The two record the same
    `img.px`, so what the digest asserts is not *"the pixels are a ramp"* — which a reader
    that returned the file's bytes in any order would also satisfy — but that the transport
    lands on the bytes the page decoder lands on.

    Asserted off the reference rather than off the drive, so that a future re-measure that
    moved one of the two cells and not the other fails here rather than in §11.
    """
    virtual = dict(cs.cell_keys(ROWS["TIFF Virtual Stack..."]["after_a"]))
    eager = dict(cs.cell_keys(ROWS["Open..."]["after_a"]))
    assert virtual["img.px"] == eager["img.px"] == "39a3c4c7"
    assert virtual["img.labels"] == eager["img.labels"]
    assert virtual["img.n"] == eager["img.n"] == "1"
    assert ROWS["TIFF Virtual Stack..."]["after_a"] == \
        ROWS["TIFF Virtual Stack..."]["after_b"], (
        "the reference's two specimens agree on this row, which is what lets one drive "
        "grade both")


def test_the_virtual_stack_row_reproduces_its_measured_cell_through_the_macro_arm(tmp_path):
    """`docs/wayfinder/command-effects.tsv:57`, every `img.` key, on the row's own arm.

    The assertion is over the keys the reference wrote rather than a subset chosen here,
    and `img.win` is the one it cannot answer: no window is built on this path, which is
    the same exemption `Raw...`'s cell takes in §7.

    **`imp.planes` is the plugin instance itself**, which is ij1's `new ImagePlus(fi.fileName,
    this)` — so the image that reaches `show()` is backed by the stack and not by an array,
    and a transcription that had quietly materialised the plane would pass every other key
    here.
    """
    from pyfiji.ij1 import image_plus as image_plus_module
    from pyfiji.ij1.virtual_stack import VirtualStack

    path = o_tif(tmp_path)
    assert path.stat().st_size == O_TIF_BYTES
    shown = []
    image_plus_module.show_listener = shown.append
    try:
        macro.set_options(f"path={path}")
        __import__("threading").current_thread().name = "Run$_pyfiji"
        file_info_virtual_stack.FileInfoVirtualStack().run("")
    finally:
        image_plus_module.show_listener = None
    assert len(shown) == 1
    imp = shown[0]
    recorded = dict(cs.cell_keys(ROWS["TIFF Virtual Stack..."]["after_a"]))
    assert isinstance(imp.planes, VirtualStack) and imp.planes.is_virtual()
    assert imp.title == recorded["img.title"] == "o.tif"
    assert (imp.width, imp.height) == (int(recorded["img.w"]), int(recorded["img.h"]))
    assert imp.bit_depth() == int(recorded["img.bd"])
    assert imp.stack_size() == int(recorded["img.n"])
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == tuple(
        int(v) for v in recorded["img.dims"].split(","))
    assert imp.display_range() == (float(recorded["img.dmin"]), float(recorded["img.dmax"]))
    assert cs.stack_digest(imp) == recorded["img.px"] == "39a3c4c7"
    assert cs.labels_digest(imp) == recorded["img.labels"]
    assert imp.changes is False and recorded["img.chg"] == "0"
    assert imp.roi is None and recorded["img.roi"] == "none"
    assert imp.overlay is None and recorded["img.ovl"] == "none"
    # `img.fi` is `:122`'s `imp2.setFileInfo(fi)` and `fi` is the record `getTiffInfo` built,
    # **not** clone zero — see `open`'s docstring. The recorded directory is the reference's
    # `<tmp>` redaction, so the comparison is on the two halves that are not a path.
    assert recorded["img.fi"].endswith("/o.tif|-")
    assert cs.fi_string(imp.file_info).endswith("/o.tif|-")
    # AND THE PLANE REALLY IS READ OFF THE FILE ON DEMAND. Deleting the file afterwards is
    # what tells a lazy read from one that already happened, and the answer is `:225-235`'s
    # arm rather than an exception: ij1 logs *"Read error or file not found"* and hands back
    # a blank processor of the stack's declared depth, so the window stays up over a file
    # that has gone. An eager reader would still answer the ramp here.
    assert np.array_equal(imp.plane(), O_TIF_PIXELS)
    path.unlink()
    logged = []
    IJ.log_listener = logged.append
    try:
        after = imp.plane()
    finally:
        IJ.log_listener = None
    assert not after.any() and after.shape == O_TIF_PIXELS.shape
    assert any(line.startswith("Read error or file not found (1): ") for line in logged), (
        f":227's log line, and what was written was {logged}")
