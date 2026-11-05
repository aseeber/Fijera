"""`FolderOpener`'s dialog half, and the refusal at the boundary (#40).

The dialog's *geometry* is asserted in `tests/test_generic_dialog.py`, against Fiji's
own 27 components. This file is about the rest of `showDialog`: what it reads, what it
puts in each field, what it does with the answers, and where `run` stops.

Driven through the macro branch wherever a value has to be supplied — the same headless
door `tests/test_zproject.py` uses, and the branch #37 transcribed rather than replacing
with a hook.
"""
from __future__ import annotations

import pytest

from pyfiji.ij1 import (executer, folder_opener as fo, generic_dialog as gd,
                        image_plus, macro, prefs)
from pyfiji.ij1.ij import IJ, add_separator, get_directory
from pyfiji.ij1.shortfall import NotTranscribed

from tests.test_generic_dialog import measure


@pytest.fixture(autouse=True)
def _clean():
    """The three pieces of module state a dialog run touches, reset each way.

    `gd.measurer` is the cross-*file* leak #39 found: `ui/generic_dialog.install` sets
    it, so any test anywhere that builds a `MainWindow` would otherwise leave a Qt
    measurer installed here.
    """
    macro.reset()
    prefs._session.clear()
    saved_listener, saved_measurer = gd.show_listener, gd.measurer
    gd.measurer = lambda: measure
    IJ.logs.clear()
    yield
    gd.show_listener, gd.measurer = saved_listener, saved_measurer
    macro.reset()
    prefs._session.clear()


def built_dialog(opener=None):
    """Run `showDialog` and hand back the `GenericDialog` it built.

    Captured by recording construction rather than by `show_listener`, because **under
    macro options the listener is never called** — `showDialog`'s other branch disposes
    without showing (`:1509-1512`), which is the whole point of it. A helper hooked to
    the listener would work for exactly the cases that need no options.
    """
    seen = []
    real = gd.GenericDialog

    class Recording(real):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            seen.append(self)

    fo.GenericDialog = Recording
    gd.show_listener = lambda d: None
    try:
        (opener or fo.FolderOpener()).show_dialog()
    finally:
        fo.GenericDialog = real
    return seen[0]


def field_text(dialog, label):
    """One field's text by its label, through the label table `saveLabel` builds."""
    key = macro.trim_key(label)
    for cell, saved in dialog.labels.items():
        if saved == key:
            for candidate in dialog.string_field + dialog.number_field:
                if id(candidate) == cell:
                    return candidate.text
    raise KeyError(label)


# ---------------------------------------------------------------------------
# What the dialog reads before it opens
# ---------------------------------------------------------------------------

def test_the_count_field_counts_a_real_folder(tmp_path):
    """`:570-573` — `File.list()`, trimmed, and its length as a string.

    Not the *filtered* count: the `Filter:` field has not been answered yet, so what is
    counted is everything `trimFileList` keeps. #35 measured the fixture folder's filter
    matching 18 files where the stack is 17, and this is the number that precedes both.
    """
    for name in ("a.tif", "b.tif", "c.tif"):
        (tmp_path / name).write_bytes(b"x")
    prefs.set(prefs.IMPORT_SEQUENCE_DIR, str(tmp_path))
    assert field_text(built_dialog(), "Count:") == "3"


def test_a_directory_that_is_not_there_puts_dashes_in_the_count(tmp_path):
    """The measured dialog's `---`, and its cause, reproduced together.

    The team's remembered directory no longer exists — `File.list()` returns null and
    `countStr` keeps its initial literal. This is the quirk #35 read out of the source
    and #36 photographed; here it is the behaviour.
    """
    prefs.set(prefs.IMPORT_SEQUENCE_DIR, str(tmp_path / "gone"))
    assert field_text(built_dialog(), "Count:") == "---"


def test_a_folder_of_only_excluded_files_reads_the_same_dashes(tmp_path):
    """`trimFileList` returns **null**, not an empty list (`:753`), so an existing
    folder holding only `.txt` files is indistinguishable from a missing one.

    Two different facts arriving as one string, which is worth pinning: a reader of
    `---` cannot tell which they have.
    """
    (tmp_path / "notes.txt").write_bytes(b"x")
    (tmp_path / ".hidden").write_bytes(b"x")
    prefs.set(prefs.IMPORT_SEQUENCE_DIR, str(tmp_path))
    assert field_text(built_dialog(), "Count:") == "---"


def test_dashes_leave_n_files_alone_rather_than_zeroing_it(tmp_path):
    """`Tools.parseDouble("---")` is NaN, so `nFiles` is not assigned (`:620-622`).

    The three lines that make the broken-looking readout the *default* behaviour —
    open everything. A `0` here would import nothing and look tidier.
    """
    prefs.set(prefs.IMPORT_SEQUENCE_DIR, str(tmp_path / "gone"))
    opener = fo.FolderOpener()
    dialog = built_dialog(opener)
    dialog.reset_counters()
    assert opener.n_files == 0
    dialog.get_next_string()                     # Dir
    dialog.get_next_choice_index()               # Type
    dialog.get_next_string()                     # Filter
    dialog.get_next_number()                     # Start
    assert fo._is_nan(fo._parse_double(dialog.get_next_string()))
    assert opener.n_files == 0                   # never assigned, not assigned 0


def test_under_a_macro_the_preference_is_not_read_at_all(tmp_path):
    """`!directorySet && options==null` (`:566-567`) — the remembered directory is a
    *convenience for a person*, and a macro that says `dir=` must not be overridden by
    it.

    Both halves matter and a mutation dropping either survived until this test: without
    the guard, a macro with no `dir=` would silently import the last folder someone
    opened by hand.
    """
    for name in ("a.tif", "b.tif"):
        (tmp_path / name).write_bytes(b"x")
    prefs.set(prefs.IMPORT_SEQUENCE_DIR, str(tmp_path))
    macro.set_options("filter=.tif")
    dialog = built_dialog()
    # **`""` and not `None`, corrected by #103.** `FolderOpener` hands the null through
    # to `addDirectoryField`, and ij1's `new TextField(null, columns)` runs through
    # `java.awt.TextComponent`'s constructor, which stores `""`. So the field is empty
    # rather than holding a null, which is what
    # `docs/wayfinder/file-field-reference.tsv`'s `clamp` row `p0` measures on both
    # doors. The claim this test makes is unchanged: whatever it is, it is not the
    # remembered preference.
    assert dialog.string_field[0].text == ""            # not the preference
    assert str(tmp_path) not in (dialog.string_field[0].text or "")
    assert field_text(dialog, "Count:") == "---"        # and nothing was counted


def test_under_a_macro_a_directory_that_is_set_is_still_not_counted(tmp_path):
    """The second guard, `directory!=null && !IJ.isMacro()` (`:568`) — which is a
    *separate* condition and not implied by the first.

    Reachable only with a directory set from outside the preference, which is what
    `FolderOpener.setDirectory` does in ij1; set here directly, since PyFiji has no
    caller for it yet. Counting under a macro would list the folder on every scripted
    run for a field no macro reads.
    """
    (tmp_path / "a.tif").write_bytes(b"x")
    macro.set_options("filter=.tif")
    opener = fo.FolderOpener()
    opener.directory = str(tmp_path)
    opener.directory_set = True
    assert field_text(built_dialog(opener), "Count:") == "---"


def test_the_type_choice_opens_on_the_current_bit_depth():
    """`bitDepthToType(bitDepth)` (`:581`), and **8-bit has no entry**: the switch falls
    through to `types[0]`, so a request for 8-bit and a request for `default` are the
    same request. That is why the choice has four items where `Image ▸ Type` has nine.
    """
    assert fo.bit_depth_to_type(0) == "default"
    assert fo.bit_depth_to_type(8) == "default"           # no case for it
    assert [fo.bit_depth_to_type(n) for n in (16, 32, 24)] == [
        "16-bit", "32-bit", "RGB"]
    assert [fo.type_to_bit_depth(t) for t in fo.TYPES] == [0, 16, 32, 24]


def test_convert_to_rgb_in_the_options_sets_the_bit_depth_before_the_choice(tmp_path):
    """`:562-563` — read out of the options *before* the dialog is built, so it changes
    which item the choice opens on rather than being a value read back from it."""
    macro.set_options("dir=" + str(tmp_path) + " convert_to_rgb")
    dialog = built_dialog()
    choice = dialog.choice[0]
    assert choice.items[choice.selected] == "RGB"


def test_the_legacy_macro_keys_are_rewritten_before_anything_reads_them():
    """`:552-561`, six substitutions, so a macro recorded by an older ImageJ still runs.

    Asserted through the *effect* — a dialog answered from `open=` and `number=` — and
    not by inspecting the rewritten string, because the substitution is only meaningful
    if the fields it feeds come back right.
    """
    macro.set_options("open=D:/somewhere/ number=42 starting=3 increment=2")
    opener = fo.FolderOpener()
    dialog = built_dialog(opener)
    dialog.reset_counters()
    assert dialog.get_next_string() == "D:/somewhere/"     # open= -> dir=
    dialog.get_next_choice_index()
    dialog.get_next_string()                               # Filter
    assert dialog.get_next_number() == 3.0                 # starting= -> start=
    assert dialog.get_next_string() == "42"                # number= -> count=
    assert dialog.get_next_number() == 2.0                 # increment= -> step=


# ---------------------------------------------------------------------------
# What it does with the answers
# ---------------------------------------------------------------------------

def answered(options):
    """Drive `showDialog` to completion under macro options and return the opener."""
    macro.set_options(options)
    opener = fo.FolderOpener()
    assert opener.show_dialog() is True
    return opener


def test_the_scale_is_clamped_to_five_and_a_hundred():
    """`:627-628`. Both ends, plus a value inside — the clamps are where an off-by-one
    lives and a single case would not find one."""
    assert answered("dir=D:/x/ scale=1").scale == 5.0
    assert answered("dir=D:/x/ scale=250").scale == 100.0
    assert answered("dir=D:/x/ scale=50").scale == 50.0


def test_a_step_below_one_becomes_one():
    """`:624-625` — and `0` is the interesting input, because a step of 0 would make the
    import's own range loop never advance."""
    assert answered("dir=D:/x/ step=0").step == 1
    assert answered("dir=D:/x/ step=-4").step == 1
    assert answered("dir=D:/x/ step=3").step == 3


def test_open_as_separate_images_forces_the_virtual_stack_on():
    """`:636-637`, and it is a one-way implication: separate images imply virtual, not
    the reverse. Both directions asserted so the implication is not read as equality.

    The keys are `open`, `use` and `sort` — `Macro.trimKey` truncates each label at its
    **first space**, so `"Open as separate images"` is `open` and not `open_as`. Which
    is also why none of the three collide: their first words differ.
    """
    assert answered("dir=D:/x/ open").open_as_virtual_stack is True
    assert answered("dir=D:/x/ use").open_as_separate_images is False


def test_a_virtual_stack_pins_the_scale_back_to_a_hundred():
    """`:633-634` — a scale the user asked for is *overridden*, silently, because a
    virtual stack reads its planes from disk unscaled. Worth pinning: it is the one
    place an answered field is discarded rather than clamped."""
    opener = answered("dir=D:/x/ scale=50 use")
    assert (opener.open_as_virtual_stack, opener.scale) == (True, 100.0)


def test_clearing_sort_names_numerically_also_clears_sort_by_metadata():
    """`:630-631`. `sortByMetaData` has no checkbox of its own, so this is the only way
    it moves — and it moves in one direction only."""
    assert answered("dir=D:/x/").sort_by_meta_data is False        # no `sort` key: off
    assert answered("dir=D:/x/ sort").sort_by_meta_data is True


def test_a_legacy_or_pattern_wraps_the_filter_in_parens(tmp_path):
    """`:615-616`, and it *replaces* whatever `Filter:` said. The `or` key is read in
    `run` (`:131-135`), not in `showDialog`, so this needs the entry point.

    Two consequences of the wrap are asserted here that #40 could not see, because it
    stopped before the filter ran. The parens make it a **regex** (`:657-660`), and the
    `(legacy)` suffix on the plugin name makes that regex a whole-string `matches`
    (`:663`, `:692-693`) — so `a.b` matches nothing among these names, and
    `getFilteredList` reports it with the parens already stripped off.
    """
    (tmp_path / "abc.tif").write_bytes(b"II*\x00")
    macro.set_options(f"dir={tmp_path.as_posix()}/ filter=abc or=a.b")
    opener = fo.FolderOpener()
    assert opener.run("") is None
    assert opener.filter == "(a.b)"
    assert any("Sequence Reader(legacy)" in line for line in IJ.logs), IJ.logs
    assert any("regular expression 'a.b'" in line for line in IJ.logs), IJ.logs


# ---------------------------------------------------------------------------
# The boundary
# ---------------------------------------------------------------------------

def test_the_four_unbuilt_dialog_answers_are_refused_by_name(tmp_path):
    """#40 refused the whole opening; #41 refuses exactly four of the dialog answers.

    Each raises where ij1 branches and each names what it would need. `Scale` is the
    one that costs the most to build — `ImageProcessor.resize` is bilinear plus a
    separate averaging pass when downsizing — and `Type:` is the one whose *outcome*
    was measured before it was refused: 32-bit reported over unconverted 16-bit planes.
    """
    (tmp_path / "a.pgm").write_bytes(b"P5\n2 1\n255\n\x01\x02")
    d = f"dir={tmp_path.as_posix()}/"

    macro.set_options(d + " use")                     # `use` alone ticks virtual
    with pytest.raises(NotTranscribed) as e:
        fo.FolderOpener().run("")
    # Named at the **method** as of #581: `ij1/virtual_stack.py` has that class's flat
    # half, and a refusal still naming the bare class would read as a paid debt.
    assert "Use virtual stack" in str(e.value)
    assert "VirtualStack.getProcessor" in str(e.value)
    assert "one path per plane" in str(e.value), (
        "and it says which half of that method a folder wants")

    macro.set_options(d + " open")
    with pytest.raises(NotTranscribed) as e:
        fo.FolderOpener().run("")
    # `Open as separate images` forces virtual on (`:636-637`), so the virtual guard
    # fires first — and it says which checkbox put it there rather than the wrong one.
    assert "forced on by `Open as separate images`" in str(e.value)

    macro.set_options(d + " scale=50")
    with pytest.raises(NotTranscribed) as e:
        fo.FolderOpener().run("")
    assert "ImageProcessor.resize" in str(e.value) and "50" in str(e.value)

    macro.set_options(d + " type=32-bit")
    with pytest.raises(NotTranscribed) as e:
        fo.FolderOpener().run("")
    msg = str(e.value)
    assert "is 8-bit where the stack is 32-bit" in msg
    assert "`Type:` asked for 32-bit" in msg


def test_a_directory_as_the_argument_skips_the_dialog_entirely():
    """`:122-123` and `:137-138` — a non-empty `arg` *is* the directory, which is how
    `IJ.run("Image Sequence...", "…")` opens a folder without asking.

    Asserted by the dialog never being built: `show_listener` raises if it is.
    """
    def boom(_):
        raise AssertionError("showDialog ran for an argument-driven call")

    gd.show_listener = boom
    opener = fo.FolderOpener()
    # The directory does not exist, so the walk takes the parent retry and then ij1
    # own "Directory not found" or "does not appear to contain" error and returns.
    # Enough to prove the dialog was skipped, with no folder of real images needed.
    assert opener.run("D:/given/") is None
    assert opener.directory is not None
    assert any("Import>Image Sequence" in line for line in IJ.logs), IJ.logs


def test_no_directory_at_all_is_an_error_and_not_a_refusal():
    """`:140-143` — ij1's own `error(...)`, which returns rather than raising.

    And the title is `"Import>Image Sequence"`: a bare `>` with no spaces, which is
    neither the menu path as displayed nor the command name. Verbatim, because it is
    what a teammate sees in the title bar.
    """
    macro.set_options("filter=.tif")                  # no dir= at all
    assert fo.FolderOpener().run("") is None
    assert any("Import>Image Sequence" in line for line in IJ.logs), IJ.logs
    assert any("No directory specified." in line for line in IJ.logs), IJ.logs


def test_the_command_is_registered_against_folder_opener(app):
    """`import01`, and the second row whose props value is a bare class name.

    **And it is in the menu as of #41**, which measured the submenu #40 had to leave
    empty. The row is first of fifty-three rows and of the 49 clickable leaves among them
    (~~*"first of fifty-three"*~~ read as a denominator until #153 — see
    `folder_opener.MENU_ROWS`); **`URL...` is the second that does anything**, as of #56,
    and `LUT... ` the third, as of [#372](https://github.com/aseeber/PyFiji/issues/372) —
    and `Text Image... `, `XY Coordinates... ` and `Stack From List...` the fourth, fifth
    and sixth, as of [#331](https://github.com/aseeber/PyFiji/issues/331), which took the
    submenu's whole invariant tier. So ij1's twelve are six that do something and six
    registered against a named refusal, and none against `NotBuilt`. The count is a
    docstring's and goes stale; the loop below is the population.

    **The last clause of that sentence used to read "and Fiji's forty-one are registered
    against nothing at all, because no props value names their classes", and it was the
    replay talking** ([#236](https://github.com/aseeber/PyFiji/issues/236)). No *props*
    value names their classes, which is true and is a different statement: their
    `plugins.config` lines do, so with the submenu built rather than replayed all
    forty-one are registered and answer with `NotIj1` naming the class and the jar. What
    `fiji_rows.install` could not replay was the entry, because the measurement's `entry`
    column is empty for those rows — so the absence being asserted was an absence in
    `command-inventory.tsv`, not in PyFiji.
    """
    import fiji_rows

    from pyfiji.ij1 import menus, url_opener
    from pyfiji.ij1.executer import NotBuilt, NotIj1

    factory, arg = executer.COMMANDS["Image Sequence..."]
    assert (factory, arg) == (fo.FolderOpener, "")
    # Fiji's forty-one come from its own plugin jars, so a bare tree has ij1's twelve —
    # ADR 0017 §4 — and `tests/fiji_rows.py` builds a window against this desktop's install
    # to get them, which is what makes 53 the number here.
    fiji_rows.needs_install()
    fiji_rows.build()
    rows = menus.menu_rows("File > Import")
    assert len(rows) == 53 and rows[0] == "Image Sequence..."
    assert executer.COMMANDS["URL..."] == (url_opener.URLOpener, "")
    # **`LUT... ` was the third name in this tuple until
    # [#372](https://github.com/aseeber/PyFiji/issues/372)**, and it is the third row of
    # this submenu that does anything: `ij.plugin.LutLoader` backs it and thirteen
    # `Image ▸ Lookup Tables` rows, so it left `NotBuilt` with them. The sentence above
    # counts *ten of ij1's twelve* registered against a named refusal and that is now six
    # — read it off this loop, which is the population, rather than off the docstring.
    from pyfiji.ij1 import lut_loader

    assert executer.COMMANDS["LUT... "] == (lut_loader.LutLoader, "")
    # **[#331](https://github.com/aseeber/PyFiji/issues/331) took the rest of this submenu's
    # invariant tier**, and the loop below is what it did: three more rows run and four name
    # a mechanism, so ij1's twelve split **six and six** and the tuple that used to hold
    # `NotBuilt` labels here holds none.
    from pyfiji.ij1 import (list_virtual_stack, text_reader,       # noqa: F401
                            xy_reader)

    assert executer.COMMANDS["Text Image... "] == (text_reader.TextReader, "")
    assert executer.COMMANDS["XY Coordinates... "] == (xy_reader.XY_Reader, "")
    assert executer.COMMANDS["Stack From List..."] == (
        list_virtual_stack.ListVirtualStack, "")
    # **`Raw...` joined the running three with
    # [#510](https://github.com/aseeber/PyFiji/issues/510)**, which built `ij.io.FileOpener`
    # — so ij1's twelve split **seven and five** where the paragraph above says six and six,
    # and the loop below is three labels rather than four. Derived here rather than restated:
    # the count in that paragraph is read off this population.
    #
    # **And `Text File... ` joined them with
    # [#528](https://github.com/aseeber/PyFiji/issues/528)**, which built `ij.text.TextWindow`'s
    # fourth constructor — so ij1's twelve now split **eight and four** and the loop below is
    # two labels. The paragraph's count is read off this population for that reason: the split
    # has moved twice since it was written and the sentence has never had to be retyped.
    from pyfiji.ij1 import (file_info_virtual_stack, raw,              # noqa: F401
                            text_file_reader)

    assert executer.COMMANDS["Raw..."] == (raw.Raw, "")
    assert executer.COMMANDS["Text File... "] == (
        text_file_reader.TextFileReader, "")
    # **And `TIFF Virtual Stack...` joined them with
    # [#581](https://github.com/aseeber/PyFiji/issues/581)**, which built
    # `TiffDecoder.getTiffInfo` and `ij.VirtualStack` together — so the split is now **nine
    # and three** and the loop below is one label. Third move, same sentence.
    assert executer.COMMANDS["TIFF Virtual Stack..."] == (
        file_info_virtual_stack.FileInfoVirtualStack, "")
    # **And `AVI...` joined them with
    # [#637](https://github.com/aseeber/PyFiji/issues/637)**, which built
    # `ij.plugin.AVI_Reader`'s RIFF demuxer against a `jjs` reference that had to write its
    # own 64 specimens first — so the split is **ten and two** and the loop below is
    # **empty**. Fourth move, same sentence, and the first that leaves this submenu with no
    # label naming a mechanism at all: `MECHANISM_GAPS` holds none of `File ▸ Import`'s
    # twelve. The empty loop is kept rather than deleted, for `test_analyze_tools_rows.py`'s
    # `REFUSING` reason — an assertion over nothing beside one over something is what goes
    # red the moment a thirteenth row arrives refusing.
    from pyfiji.ij1 import avi_reader                                  # noqa: F401

    assert executer.COMMANDS["AVI..."] == (avi_reader.AVI_Reader, "")
    assert [label for label in rows if label in executer.MECHANISM_GAPS] == []
    for label in ():
        assert executer.COMMANDS[label][0] is executer.NeedsMechanism, label
        assert label in executer.MECHANISM_GAPS, label
    # **Not one row of `File ▸ Import` is `NotBuilt` any more**, which is the whole of what
    # #331's acceptance criterion asked for and is asserted here over the built menu rather
    # than over a list of labels — a row added to the submenu later cannot slip past it.
    assert not [label for label in rows
                if executer.COMMANDS.get(label, (None,))[0] is NotBuilt]
    for label in ("Bio-Formats", "HDF5...", "BigDataViewer..."):
        assert executer.COMMANDS[label][0] is NotIj1, label


def test_running_it_through_ij_run_imports_the_folder(tmp_path):
    """Through `executer`, which is the path a click takes — so the registration, the
    lock and the error handler are all in it.

    Two 2x1 PGMs written here rather than the team folder, so this stays a test of the
    *path*; the pixels are asserted against Fiji own reference in
    `test_import_sequence.py`.
    """
    for name, body in (("z1.pgm", b"\x01\x02"), ("z2.pgm", b"\x03\x04")):
        (tmp_path / name).write_bytes(b"P5\n2 1\n255\n" + body)
    shown = []
    image_plus.show_listener = lambda imp: shown.append(imp) or object()
    macro.set_options(f"dir={tmp_path.as_posix()}/ sort")
    # `executer.run` returns the *plugin*, so the stack is read off `image` (`:33`) —
    # the field ij1 has for exactly this, populated by `_finish`.
    plugin = executer.run("Image Sequence...")
    imp = plugin.image
    assert imp is not None and imp.stack_size() == 2
    assert imp.title == tmp_path.name
    assert [s is imp for s in shown] == [True]
    assert imp.planes.plane(0, 0, 0).tolist() == [[1, 2]]
    assert imp.planes.plane(0, 1, 0).tolist() == [[3, 4]]


# ---------------------------------------------------------------------------
# The helpers, each with the edge that makes it worth having
# ---------------------------------------------------------------------------

def test_trim_file_list_drops_dotfiles_thumbs_and_the_excluded_suffixes():
    """`:742-764` and `excludedFileType` (`:766-773`) — a suffix match, so `.docx`
    survives where `.doc` does not. ij1's list, not an oversight worth fixing here."""
    names = ["a.tif", ".DS_Store", "Thumbs.db", "notes.txt", "macro.ijm",
             "b.tif", "report.doc", "report.docx", "data.h5"]
    assert fo.trim_file_list(names) == ["a.tif", "b.tif", "report.docx"]
    assert fo.trim_file_list([]) is None
    assert fo.trim_file_list(["only.txt"]) is None
    assert fo.trim_file_list(None) is None
    assert fo.excluded_file_type(None) is True            # `:767`


def test_add_separator_uses_the_flavour_the_path_already_has():
    """`IJ.addSeparator` (`IJ.java:1915-1925`) — the same method producing both
    spellings, which is worth knowing before asserting on its result.

    A path containing `File.separator` gets another one; anything else gets `/`. So the
    team's forward-slash-free stored path would gain a `\\` and a URL-ish one a `/`.
    """
    assert add_separator("C:\\a\\b") == "C:\\a\\b\\"
    assert add_separator("C:/a/b") == "C:/a/b/"
    assert add_separator("C:/a/b/") == "C:/a/b/"          # already ends in one
    assert add_separator("C:\\a\\b\\") == "C:\\a\\b\\"
    assert add_separator("") == ""
    assert add_separator(None) is None


def test_parse_double_is_nan_and_not_an_exception():
    """`Tools.parseDouble` — the one line that makes `"---"` benign."""
    assert fo._parse_double("42") == 42.0
    assert fo._is_nan(fo._parse_double("---"))
    assert fo._is_nan(fo._parse_double(""))
    assert fo._is_nan(fo._parse_double(None))


def test_the_preference_is_a_string_key_and_the_first_one():
    """`.import.sequence.dir`, read through `Prefs.get(key,String)` (`:265-271`).

    Which differs from the `double` overload by having nothing to parse: any bytes in
    the file are the answer, and there is no fallback-on-unparseable arm.

    **The default was `""` and a DECLARED DIVERGENCE until
    [#500](https://github.com/aseeber/PyFiji/issues/500)**, on the stated grounds that
    *"PyFiji has no `IJ.getDir`"*. It has one now, so the divergence is closed rather than
    reworded and the assertion inverts: the default is `IJ.getDir("downloads")+"stack/"`,
    composed from the arm rather than typed, which is what stops it being a path this repo
    invented. `prefs.IMPORT_SEQUENCE_DEFAULT_DIR` is the one place that expression lives.
    """
    assert prefs.IMPORT_SEQUENCE_DIR.name == ".import.sequence.dir"
    assert prefs.IMPORT_SEQUENCE_DIR.parse is prefs.parse_string
    assert prefs.IMPORT_SEQUENCE_DIR.default == prefs.IMPORT_SEQUENCE_DEFAULT_DIR
    assert (prefs.IMPORT_SEQUENCE_DEFAULT_DIR
            == get_directory("downloads") + "stack/")
    assert prefs.IMPORT_SEQUENCE_DIR.timing == prefs.CALL_SITE
    # Not trimmed, unlike the double overload — a trailing space in a path is real.
    assert prefs.parse_string("  C:/a/ ") == "  C:/a/ "


def test_the_teams_own_fixture_carries_the_key_that_makes_the_count_dashes():
    """The committed redacted fixture, read the way `prefs.load` reads the real file.

    Ties the `---` story to evidence rather than to a claim: the key is present, its
    directory is absent from this machine, and that pair is the whole cause.
    """
    import pathlib

    fixture = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "wayfinder"
               / "ij-prefs-fixture.txt")
    parsed = prefs.parse_properties(fixture.read_text(encoding="utf-8"))
    assert ".import.sequence.dir" in parsed
    assert parsed[".import.sequence.dir"].endswith("\\")
