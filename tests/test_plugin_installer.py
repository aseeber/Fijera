"""One row, refused on the gap eleven lines above the one it was predicted to stop at — #339.

`Plugins ▸ Install... ` is `ij.plugin.PluginInstaller`, and
[#315](https://github.com/aseeber/PyFiji/issues/315) left it pre-answered in writing:
`PluginInstaller.java:97` is the third caller of `Menus.updateImageJMenus`, so the row *"is
already sited and will land on"* that mechanism. The siting is right and the landing is
wrong. `install`'s destination fork opens a **second** chooser as its fall-through, so the
row waited on `ij.io.SaveDialog` — the mechanism `File ▸ Save As`' eleven
`ij.plugin.filter.Writer` rows waited on too — and the menu rebuild was its *second* gap.

[#482](https://github.com/aseeber/PyFiji/issues/482) built that chooser and the row did not
turn green: `:86`'s **second argument** is `Menus.getPlugInsPath()`, the same read `:67` and
`:76` refuse at, so the fall-through arm stops where the two named arms already did and the
row's mechanism is the menu rebuild after all. The siting was right, the landing was wrong,
and the correction to the correction is one argument wide.

WHAT THIS FILE ASSERTS AND WHERE EACH ASSERTION'S EVIDENCE COMES FROM
=====================================================================
* **The committed effect cell**, for the one arm the reference measured. That arm is
  `run`'s `:22-24` and it never enters `install`, so the cell's recorded log line is
  `errorMessage()` byte for byte — which makes it the one thing in this row that can be
  graded against a reading of the running Fiji rather than against a re-reading of ij1.
* **ij1's own source**, for every claim about the fork. Each reads the pinned tree and
  skips when `build/ij1src` is not unpacked, which is `tests/test_overlay_labels.py`' rule.
* **The module's own census**, driven. `plugin_installer.DESTINATION_SHAPES` spells one file
  name per shape the fork distinguishes and the tests below run `install` on every one of
  them, so the table is graded from both ends rather than read.
* **The declarations**, for the registration: the row answers `NeedsMechanism`, the sentence
  is the registry's own object, and `command_survey.MECHANISM_NAMES` matches exactly one
  name in it.

THE SELF-SWEEP TRAP, AND WHY IT CANNOT FIRE HERE
================================================
`line_citations`, `range_citations` and `bullet_citations` read `git ls-files`, so this file
is in their corpus from the commit that lands it and every `File.java:NNN` below is a real
citation that resolves against the pinned tree. **No refusal sentence is spelled here** —
each one is read off `plugin_installer`, so this file cannot become a second home for a
claim `tools/claim_audit.py` would then find twice, and the count the sentence refers to is
derived from the module's table rather than written down beside it (#319's lesson).
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                      # noqa: E402
from pyfiji.ij1 import executer, macro, opener, plugin_installer
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

LABEL = "Install... "

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")


@pytest.fixture(autouse=True)
def _clean():
    """`IJ.logs`, the abort flag and this thread's macro options.

    `IJ.error` writes to all three — it appends a log line and calls `macro.abort()`
    (`ij/ij.py`) — and `run`'s measured arm goes through it. A leaked options string is the
    worse of the two: `OpenDialog`'s constructor reads it before showing anything, so a
    later test in the suite that expected a dialog would silently get a decoded path.
    """
    saved_logs = list(IJ.logs)
    macro.reset()
    macro.reset_abort()
    yield
    macro.reset()
    macro.reset_abort()
    IJ.logs[:] = saved_logs


@pytest.fixture
def picked():
    """Substitute `open_dialog.show_listener` — the seam, and what its refusal asks for.

    `OpenDialog._open` raises rather than reaching Qt when nothing is installed
    (`open_dialog.py`), and its message says a test wanting no window should substitute the
    listener. The fixture takes what `getFile()`/`getDirectory()` should answer: `None` is
    ij1's cancel, a `(directory, name)` pair is a chosen file.
    """
    from pyfiji.ij1 import open_dialog                            # noqa: PLC0415

    saved = open_dialog.show_listener

    def install(answer):
        open_dialog.show_listener = lambda _title, _path, _name: answer

    yield install
    open_dialog.show_listener = saved


def _lines(relative):
    """One file of the pinned tree as a 1-based line list, or a skip.

    `build/` is gitignored, so a test that quietly stopped comparing would be exactly the
    failure a ratchet is for.
    """
    path = IJ1 / relative
    if not path.exists():
        pytest.skip(f"pinned ij1 tree not unpacked: {path}")
    return [""] + path.read_text(encoding="utf-8", errors="replace").splitlines()


def _cell():
    """`docs/wayfinder/command-effects.tsv`'s row for this label."""
    return {row["label"]: row for row in cs.effects()}[LABEL]


# ---------------------------------------------------------------------------
# 1. The row: one label, one mechanism, and the registry's own sentence
# ---------------------------------------------------------------------------

def test_the_row_refuses_by_a_mechanism_the_survey_declares_and_is_the_registrys_own():
    """`NeedsMechanism`, not `NotBuilt` — and the sentence is one object, not two spellings.

    Identity against `executer.MECHANISM_GAPS` for `test_overlay_labels.py`'s reason: the
    module and the registry cannot hold two wordings of one refusal. `cs.mechanism_named`
    for the other half, which is what `--pane mechanism` fails on.
    """
    factory, _entry = executer.COMMANDS[LABEL]
    assert factory.__name__ == "NeedsMechanism"
    sentence = plugin_installer.MENU_GAPS[LABEL]
    assert executer.MECHANISM_GAPS[LABEL] is sentence
    assert sentence is plugin_installer.NOT_TRANSCRIBED_SENTENCE
    assert cs.mechanism_named(sentence) == "a plugins directory PyFiji may write into"


def test_the_sentence_names_exactly_one_declared_mechanism_and_it_is_the_one_behind_it():
    """**The ruling inverted at [#482](https://github.com/aseeber/PyFiji/issues/482)**, and
    the reason it could is the whole of what that ticket found about this row.

    This test used to assert the opposite: `a menu bar that gains a row after the build` is
    `MECHANISM_NAMES`' own entry, `PluginInstaller.java:86` is above `:97`, and so a sentence
    reaching for that name would have filed the row under a mechanism whose arrival would
    leave it refusing. Sound, and it rested on `:86` being **one** gap.

    It is two. The chooser is the statement's subject and `Menus.getPlugInsPath()` is its
    second argument — the identical read `:67` and `:76` refuse at on the arms that skip the
    chooser. #482 built the chooser and the row did not move, so the name it must spell is
    now the one it was careful not to, and the count is still the assertion.

    **The name changed again at [#515](https://github.com/aseeber/PyFiji/issues/515) and the
    row still did not move.** That ticket built the half of the old name this row never
    reached — a row arriving on a bar that is already drawn — and the name retired with the
    two rows that did reach it, so the half `:97` is on got spelled on its own. Three
    tickets have now re-read this row's refusal and none of them has moved the statement it
    refuses at, which is `:86` and has been since #339.

    **And a third time at [#529](https://github.com/aseeber/PyFiji/issues/529), which is the
    one that changed what kind of thing is in front of the row.** That ticket built `:97`, so
    every statement of `install` now has a counterpart here — the chooser, the read, the
    write and the rebuild. What stops the row is no longer an absence at all: it is whether
    PyFiji may write into the measured install's `plugins/` folder, which no ADR says. Four
    tickets, four accounts of what is in front of `:86`, and `:86` every time.

    The assertion is still a whole list and still exactly one name, because the hazard it was
    written for is unchanged: a sentence that matched two patterns would file this row under
    whichever came first.
    """
    sentence = plugin_installer.NOT_TRANSCRIBED_SENTENCE
    matched = [name for name, pattern in cs.MECHANISM_NAMES
               if cs.re.search(pattern, sentence)]
    assert matched == ["a plugins directory PyFiji may write into"], matched
    assert "PluginInstaller.java:64, :73 and :86" in sentence, (
        "the three reads are the gap, and a reader who came for it should not have to open "
        "the module to find out which statement of :86 is missing")
    # The other two arms say the same thing in their own words, and the point of asserting
    # both is that `install` raises two different sentences at two different statements.
    assert (cs.mechanism_named(plugin_installer.DIRECTORY_ARM_SENTENCE)
            == "a plugins directory PyFiji may write into")


def test_the_row_one_trailing_space_away_belongs_to_another_class():
    """`Plugins ▸ Macros ▸ Install...` is `ij.plugin.MacroInstaller` and is built.

    Two labels one space apart, and `executer._claim` raises rather than overwriting when
    two modules claim one. The assertion is that the two strings are not equal *and* that
    each module claims only its own, because a stripped key would make this row's refusal
    answer the other row's click.
    """
    from pyfiji.ij1 import macro_installer                       # noqa: PLC0415

    assert LABEL.strip() in macro_installer.MENU_ROWS
    assert LABEL not in macro_installer.MENU_ROWS
    assert LABEL.strip() not in plugin_installer.MENU_GAPS
    assert executer.COMMANDS[LABEL.strip()][0] is macro_installer.MacroInstaller


# ---------------------------------------------------------------------------
# 2. The committed cell, which grades the one arm that needed nothing
# ---------------------------------------------------------------------------

def test_the_recorded_log_line_is_error_message_byte_for_byte_on_both_specimens():
    """`command-effects.tsv`'s `log` cell is `Plugin Installer: ` and then `errorMessage()`.

    **This is the whole of what this row's invariant cell proves**, and it proves it of a
    string: the harness drove the row as `IJ.run(label, "path=<tmp>/o.tif")`, `OpenDialog`'s
    macro arm decoded `o.tif`, and `.tif` is not one of ij1's nine extensions. So the
    reference measured `run`'s `:22-24` and nothing below it.

    Compared against the reading rather than against a second spelling of `errorMessage`'s
    loop, which is the point: the port builds the string by joining and ij1 builds it by
    `+=` with two special indices, and the equivalence is not obvious enough to assert
    against itself.
    """
    cell = _cell()
    expected = f"log=Plugin Installer: {plugin_installer.error_message()}"
    assert expected in cell["after_a"], cell["after_a"]
    assert expected in cell["after_b"], cell["after_b"]


def test_the_cell_is_invariant_and_threw_and_the_throw_is_the_half_pyfiji_does_not_have():
    """`THREW` on both specimens, and the exception is `Macro.abort()` **unwinding**.

    `ij1/macro.abort` sets a flag and raises nothing, because ij1 unwinds only on a thread
    whose name ends `Macro$` (`Macro.java:71-78`) and PyFiji names a command thread after
    its command. That divergence is argued in `macro.abort`'s own docstring; asserted here
    so the cell's `threw` term is not read as something this row owes.
    """
    cell = _cell()
    assert cell["tier"] == "invariant"
    assert cell["outcome_a"] == cell["outcome_b"] == "THREW"
    assert f"threw=java.lang.RuntimeException: {macro.MACRO_CANCELED}" in cell["after_a"]
    assert f"threw=java.lang.RuntimeException: {macro.MACRO_CANCELED}" in cell["after_b"]


def test_the_measured_arm_runs_end_to_end_here_and_never_enters_install():
    """The reference's arm, driven: options in, log line out, abort flag set, no install.

    `run` is reached by `IJ.run` and by a direct call, not by a click — the click gets
    `MECHANISM_GAPS`' refusal. So this is the class door on the argument the harness used,
    and it completes: `NotTranscribed` is never raised, which is what makes the cell
    reproducible and what makes it silent about the gap.
    """
    macro.set_options("path=nowhere/o.tif ")
    plugin_installer.PluginInstaller().run("")
    assert IJ.logs[-1] == f"<<error>> Plugin Installer: {plugin_installer.error_message()}"
    assert macro.aborted() is True


def test_a_cancelled_chooser_is_the_other_complete_arm_and_says_nothing(picked):
    """`:20-21` — `name==null` returns, with no message and no log line.

    `OpenDialog.get_file_name` is `None` for exactly the two ij1 cases, so the guard
    transcribes to `is None`. Driven by substituting `open_dialog.show_listener`, which is
    what that seam's own refusal tells a test to do rather than reaching the AWT arm.
    """
    before = len(IJ.logs)
    picked(None)
    plugin_installer.PluginInstaller().run("")
    assert len(IJ.logs) == before
    assert macro.aborted() is False


def test_a_chooser_that_picks_a_plugin_reaches_install_and_stops_at_the_second_one(
        picked, tmp_path):
    """`:26-27` — the click's own arm, end to end, with the first dialog answered.

    This is the row as a user meets it: the chooser at `:17` hands back a name, the
    extension passes, and `install` refuses at `:86` where ij1 would have opened a second
    chooser. So the two dialogs of this row are one built and one absent, and the built one
    is not the gap.
    """
    path = tmp_path / "My_Plugin.class"
    path.write_bytes(b"\x00")
    picked((str(tmp_path) + "\\", "My_Plugin.class"))
    with pytest.raises(NotTranscribed) as raised:
        plugin_installer.PluginInstaller().run("")
    assert _arm_of(raised.value) == "chooser"


# ---------------------------------------------------------------------------
# 3. The fork, driven on every shape it distinguishes
# ---------------------------------------------------------------------------

def _arm_of(raised):
    """Which of the module's three sentences a refusal carried."""
    text = str(raised)
    for arm, sentence in (("chooser", plugin_installer.NOT_TRANSCRIBED_SENTENCE),
                          ("directory", plugin_installer.DIRECTORY_ARM_SENTENCE),
                          ("toolname", plugin_installer.TOOL_NAME_SENTENCE)):
        if sentence in text:
            return arm
    raise AssertionError(f"no declared sentence in {text!r}")


def test_every_shape_of_the_census_lands_in_the_arm_it_says_it_does(tmp_path):
    """`PluginInstaller.java:61-91`, driven — the census graded from the other end.

    One real file per shape, because `:48`'s `download(File)` is above the fork and a
    missing file answers at `:202` instead. The bytes are a macro with a tool name in them,
    so the `toolname` shape reaches `getToolName` with something it could have parsed.

    `install` is `public boolean` in ij1 and never throws; the three raises here are
    PyFiji's, one per arm, and the mapping from shape to arm is the ruling this ticket took.
    """
    installer = plugin_installer.PluginInstaller()
    arms = {}
    for name, declared in plugin_installer.DESTINATION_SHAPES:
        path = tmp_path / name
        path.write_bytes(b'macro "Arrow Tool" {}')
        if declared == "underscore":
            assert installer.install(str(path)) is False, name
            arms[name] = "underscore"
            continue
        with pytest.raises(NotTranscribed) as raised:
            installer.install(str(path))
        arms[name] = _arm_of(raised.value)
    expected = {"chooser": "chooser", "jars": "directory", "tools": "directory",
                "toolname": "toolname", "underscore": "underscore"}
    assert arms == {name: expected[declared]
                    for name, declared in plugin_installer.DESTINATION_SHAPES}


def test_the_chooser_is_the_fall_through_so_it_holds_more_shapes_than_the_named_arms():
    """The claim `NOT_TRANSCRIBED_SENTENCE` makes about the fork, derived rather than typed.

    *"the chooser is where every other name ij1 accepts goes"* — asserted as a strict
    inequality over the census, so neither the sentence nor this test carries a number that
    a shape added later could make stale.
    """
    assert len(plugin_installer.CHOOSER_SHAPES) > len(plugin_installer.NAMED_ARM_SHAPES)
    assert (set(plugin_installer.CHOOSER_SHAPES) | set(plugin_installer.NAMED_ARM_SHAPES)
            == {name for name, _arm in plugin_installer.DESTINATION_SHAPES})


def test_the_two_arms_that_skip_the_chooser_are_chosen_by_the_name_and_nothing_else(tmp_path):
    """`:62` and `:35-36`, from the other side: one underscore and one suffix decide it.

    `commons-math.jar` is a library and `commons_math.jar` is not, with nothing else
    different. The tool pair holds the underscore *fixed* so that only `:35-36` can move:
    `Arrow_tool.jar` and `Arrow_fool.jar` are both non-libraries and one letter apart, and
    only the first is a tool. So the arm a click takes is decided entirely by what the user
    picked out of the *first* dialog, which is why the row's registered sentence names the
    fall-through.
    """
    installer = plugin_installer.PluginInstaller()
    pairs = (("commons-math.jar", "directory"), ("commons_math.jar", "chooser"),
             ("Arrow_tool.jar", "directory"), ("Arrow_fool.jar", "chooser"))
    for name, expected in pairs:
        path = tmp_path / name
        path.write_bytes(b"\x00")
        with pytest.raises(NotTranscribed) as raised:
            installer.install(str(path))
        assert _arm_of(raised.value) == expected, name


def test_the_zip_rename_and_the_txt_rename_both_happen_above_the_fork(tmp_path):
    """`:52-53` and `:54-60`, which is why two shapes of the census land where they do.

    A `.zip` **with** an underscore becomes a `.jar` with an underscore, so it is not a
    library and takes the chooser; a `.txt` **without** one becomes a `.ijm`, which is not a
    tool and also takes the chooser. Both renames are complete here and neither changes the
    arm, which is the part worth asserting: the census would be the same table without them
    and the file written would not.
    """
    src = _lines("plugin/PluginInstaller.java")
    assert src[52].strip() == 'if (name.endsWith(".txt") && !name.contains("_"))'
    assert src[54].strip() == 'if (name.endsWith(".zip")) {'
    assert src[55].strip() == 'if (!name.contains("_")) {'

    installer = plugin_installer.PluginInstaller()
    for name in ("My_Plugin.zip", "Macro.txt"):
        path = tmp_path / name
        path.write_bytes(b"\x00")
        with pytest.raises(NotTranscribed) as raised:
            installer.install(str(path))
        assert _arm_of(raised.value) == "chooser", name


# ---------------------------------------------------------------------------
# 4. ij1's source: the fork's own statements, and the eleven lines
# ---------------------------------------------------------------------------

def test_the_chooser_is_eleven_lines_above_the_menu_rebuild_the_row_was_predicted_to_reach():
    """`PluginInstaller.java:86` against `:97` — the distance that makes this ticket's ruling.

    #315's residue sited the row on the menu rebuild because `:97` is a real call into
    `Menus.updateImageJMenus`. It is; the fork's fall-through is eleven lines above it, and
    a click that takes that arm never arrives. Both line numbers are read back rather than
    trusted, because the whole ruling is the arithmetic between them.
    """
    src = _lines("plugin/PluginInstaller.java")
    assert "new SaveDialog(" in src[86]
    assert src[97].strip() == "Menus.updateImageJMenus();"
    assert src[85].strip() == "if (dir==null) {"
    assert 97 - 86 == 11


def test_the_fork_has_three_arms_and_the_second_overwrites_the_first():
    """`:61-91` — two `if`s and no `else`, so a library jar that is also a tool is a tool.

    `Arrowtool.jar` satisfies both `:62` and `:35-36`, and `:73` runs after `:64`. That is
    the one shape whose destination is decided by statement order rather than by a test, and
    it is in the census for that reason.
    """
    src = _lines("plugin/PluginInstaller.java")
    assert src[61].strip() == "String dir = null;"
    assert src[62].strip() == 'boolean isLibrary = name.endsWith(".jar") && !name.contains("_");'
    assert src[63].strip() == "if (isLibrary) {"
    assert src[64].strip() == 'dir = Menus.getPlugInsPath()+"jars";'
    assert src[72].strip() == "if (isTool) {"
    assert src[73].strip().startswith('dir = Menus.getPlugInsPath()+"Tools"')
    assert "else" not in src[72] and "else" not in src[63]


def test_the_two_suffix_tables_are_ij1s_and_are_tested_against_different_strings():
    """`:35-36` reads the lower-cased **path**; `:37` and `:52` read the **name**.

    A directory component ending `tool.jar` would make `isTool` true for a file that is not
    one. Reproduced rather than tidied, and asserted from the source because the difference
    is invisible in the port unless someone looks for it.
    """
    src = _lines("plugin/PluginInstaller.java")
    assert src[32].strip() == "String lcPath = path.toLowerCase();"
    joined = src[35].strip() + " " + src[36].strip()
    for suffix in plugin_installer.TOOL_SUFFIXES:
        assert f'lcPath.endsWith("{suffix}")' in joined, suffix
    assert joined.count("lcPath.endsWith") == len(plugin_installer.TOOL_SUFFIXES)
    for extension in plugin_installer.MACRO_EXTENSIONS:
        assert f'lcPath.endsWith("{extension}")' in src[37]


def test_the_nine_extensions_are_ij1s_in_ij1s_order():
    """`:14`, read back — the order is what `errorMessage` reads and the cell recorded.

    A re-sorted tuple would offer the same nine and print a different sentence, because
    `errorMessage`'s two special cases are the last two indices and not two named values.
    """
    line = _lines("plugin/PluginInstaller.java")[14]
    quoted = [part for i, part in enumerate(line.split('"')) if i % 2 == 1]
    assert tuple(quoted) == plugin_installer.VALID_EXTENSIONS


def test_valid_extension_lower_cases_against_locale_us_and_the_port_is_right_for_free():
    """`:223` — `toLowerCase(Locale.US)`, and Python's `str.lower()` is already that.

    ij1 is avoiding the Turkish dotless `ı`. Asserted because a reader who checks the
    citation finds a locale argument with no counterpart in the port, and the reason it needs
    none is a property of Python rather than a decision of this transcription.
    """
    src = _lines("plugin/PluginInstaller.java")
    assert src[223].strip() == "name = name.toLowerCase(Locale.US);"
    assert plugin_installer.valid_extension("MY_PLUGIN.CLASS") is True
    assert plugin_installer.valid_extension("plugin.tif") is False


def test_error_messages_two_special_indices_are_the_last_two_and_nothing_else():
    """`:232-244`, and the join in the port is asserted against the loop's shape.

    `i==len-2` gets `" or "` and `i==len-1` gets the full stop; every other index gets a
    comma. So the string is a comma-join of the first eight with the last two spliced, which
    is what the port builds directly.
    """
    src = _lines("plugin/PluginInstaller.java")
    assert src[233].strip() == 'String s = "File name must end in ";'
    assert src[236].strip() == "if (i==len-2)"
    assert '" or "' in src[237]
    assert '"."' in src[239] or '\\".";' in src[239]
    message = plugin_installer.error_message()
    assert message.startswith("File name must end in ")
    assert message.endswith(f'"{plugin_installer.VALID_EXTENSIONS[-2]}" or '
                            f'"{plugin_installer.VALID_EXTENSIONS[-1]}".')


# ---------------------------------------------------------------------------
# 5. The three members below the fork
# ---------------------------------------------------------------------------

def test_download_file_answers_a_missing_file_the_way_ij1_does_and_never_raises(tmp_path):
    """`:201-220` — `:202`'s `exists` test is above every statement of the fork.

    So a path that is not there gets `IJ.error` and `None`, and `install` returns `False` at
    `:51` without reaching a refusal at all. That is ij1's complete answer and the port's.
    """
    installer = plugin_installer.PluginInstaller()
    missing = tmp_path / "Not_There.class"
    assert installer.download_file(str(missing)) is None
    assert IJ.logs[-1] == f"<<error>> Plugin Installer: File not found: {missing}"
    assert installer.install(str(missing)) is False


def test_download_file_returns_the_bytes_it_was_given(tmp_path):
    """The read itself, which is the one statement of `install` above the fork that opens a
    file."""
    path = tmp_path / "My_Plugin.class"
    path.write_bytes(b"\xca\xfe\xba\xbe\x00\x00\x00\x34")
    assert (plugin_installer.PluginInstaller().download_file(str(path))
            == b"\xca\xfe\xba\xbe\x00\x00\x00\x34")


def test_save_plugin_writes_and_reports_an_oserror_the_way_ij1_reports_an_ioexception(tmp_path):
    """`:140-150`, transcribed although nothing in this package reaches it.

    `imagej_updater.menus_updated_status`' reason: the assertable part of a class that stops
    early is its shape. A directory as the destination is the cheapest `OSError` a test can
    arrange, and it exercises the `catch` that returns `False`.
    """
    installer = plugin_installer.PluginInstaller()
    target = tmp_path / "written.class"
    assert installer.save_plugin(str(target), b"abc") is True
    assert target.read_bytes() == b"abc"

    directory = tmp_path / "adir"
    directory.mkdir()
    assert installer.save_plugin(str(directory), b"abc") is False
    assert IJ.logs[-1].startswith("<<error>> Plugin Installer: ")


def test_get_tool_name_refuses_and_names_the_package_this_port_has_two_fields_of():
    """`:110-138` — `ij.macro.Tokenizer` and three classes beside it.

    `ij1/macro.py` is this package's whole of `ij.macro`: two static fields and no parser.
    The sentence is read off the module rather than spelled, so this file adds no second
    home for it.
    """
    src = _lines("plugin/PluginInstaller.java")
    assert src[113].strip() == "Tokenizer tok = new Tokenizer();"
    with pytest.raises(NotTranscribed) as raised:
        plugin_installer.PluginInstaller().get_tool_name(b'macro "Arrow Tool" {}')
    assert plugin_installer.TOOL_NAME_SENTENCE in str(raised.value)


# ---------------------------------------------------------------------------
# 6. The other caller, whose hand-written sentence named the wrong gap
# ---------------------------------------------------------------------------

def test_openers_jar_and_class_arm_goes_through_the_class_opener_java_93_names(tmp_path):
    """`Opener.java:92-95`, and the correction this ticket earned.

    Until #339 that arm raised a sentence saying the path *copies it into the plugins folder
    and calls Menus.updateImageJMenus*. For a `.class`, and for a `.jar` whose name carries
    an underscore, it does not — the fork sends both to the chooser. The call is the honest
    form, and the two refusals below are the evidence that one sentence could not have been
    right for both.
    """
    src = _lines("io/Opener.java")
    assert src[93].strip() == "(new PluginInstaller()).install(path);"

    a_class = tmp_path / "My_Plugin.class"
    a_class.write_bytes(b"\x00")
    with pytest.raises(NotTranscribed) as raised:
        opener.open(str(a_class))
    assert _arm_of(raised.value) == "chooser"

    library = tmp_path / "commons-math.jar"
    library.write_bytes(b"\x00")
    with pytest.raises(NotTranscribed) as raised:
        opener.open(str(library))
    assert _arm_of(raised.value) == "directory"


def test_the_static_download_still_answers_the_caller_it_was_brought_here_for():
    """`URLOpener.java:169` hands `download(url, null)` a null name, which is the flag that
    silences its two status lines.

    #48's caller, asserted unchanged by #339: the row this file is about does not reach the
    static overload at all — `install`'s URL arm (`:44`) does, and no menu row carries a
    `://`.
    """
    src = _lines("plugin/URLOpener.java")
    assert "PluginInstaller.download(url, null)" in src[169]
    assert plugin_installer.download("file:///nowhere/nothing", None) is None
    assert IJ.logs[-1].startswith("<<error>> Plugin Installer: ")
