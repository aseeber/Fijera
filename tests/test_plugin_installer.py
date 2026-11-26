"""Tests for `Plugins ▸ Install... ` (`ij.plugin.PluginInstaller`, #656 / ADR 0022 R4).

`Plugins ▸ Install... ` is `ij.plugin.PluginInstaller` (`IJ_Props.txt` `plug-in06`).
[#656](https://github.com/aseeber/PyFiji/issues/656) retires the
`a plugins directory PyFiji may write into` refusal under
[ADR 0022](../docs/adr/0022-what-pyfiji-writes.md) §5 (Ruling R4) and completes
`PluginInstaller.install` (`PluginInstaller.java:61-97`) and `getToolName` (`:110-138`).

WHAT THIS FILE ASSERTS AND WHERE EACH ASSERTION'S EVIDENCE COMES FROM
=====================================================================
* **The committed effect cell**, for `command-effects.tsv:410` (`run`'s `:22-24` extension
  rejection, byte-for-byte against `error_message()`).
* **ij1's own source**, for the fork's structure, line numbers, and `validExtension` /
  `errorMessage` rules (skipping if `build/ij1src` is not unpacked).
* **Every destination arm and extension** in `plugin_installer.DESTINATION_SHAPES`, driven
  against a temporary `tmp_path` plugins install (`prefs.set_home_dir` +
  `menus.setup_plugins_and_macros_paths`), plus standalone fallback (`plugins_path() is None`)
  and `menus.update_imagej_menus()` plugin discovery, without ever touching
  `C:\\Utility\\Fiji.app`.
"""
from __future__ import annotations

import os
import pathlib
import sys
import zipfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                      # noqa: E402
from pyfiji.ij1 import executer, macro, menus, opener, plugin_installer, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

LABEL = "Install... "

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")

FIJI_PLUGINS = pathlib.Path(r"C:\Utility\Fiji.app\plugins")


@pytest.fixture(autouse=True)
def _clean(tmp_path):
    """Isolate `IJ.logs`, macro state, prefs, and menus between tests."""
    from pyfiji.ij1 import open_dialog, save_dialog             # noqa: PLC0415

    saved_logs = list(IJ.logs)
    saved_open = open_dialog.show_listener
    saved_save = save_dialog.show_listener
    macro.reset()
    macro.reset_abort()
    prefs.reset()
    menus.clear_paths()
    menus.reset_menu_bar()
    open_dialog.reset()
    yield
    open_dialog.show_listener = saved_open
    save_dialog.show_listener = saved_save
    macro.reset()
    macro.reset_abort()
    prefs.reset()
    menus.clear_paths()
    menus.reset_menu_bar()
    open_dialog.reset()
    IJ.logs[:] = saved_logs


@pytest.fixture
def picked():
    """Substitute `open_dialog.show_listener` for click-path tests."""
    from pyfiji.ij1 import open_dialog                            # noqa: PLC0415

    saved = open_dialog.show_listener

    def install(answer):
        open_dialog.show_listener = lambda _title, _path, _name: answer

    yield install
    open_dialog.show_listener = saved


@pytest.fixture
def saved_to():
    """Substitute `save_dialog.show_listener` and record every `(title, dir, name)` call."""
    from pyfiji.ij1 import save_dialog                            # noqa: PLC0415

    saved = save_dialog.show_listener
    calls: list[tuple[str, str | None, str | None]] = []

    def install(answer):
        calls.clear()

        def _listener(title, default_dir, default_name):
            calls.append((title, default_dir, default_name))
            if callable(answer):
                return answer(title, default_dir, default_name)
            return answer

        save_dialog.show_listener = _listener
        return calls

    yield install
    save_dialog.show_listener = saved


@pytest.fixture
def temp_install(tmp_path):
    """Create an isolated ImageJ root in `tmp_path` and point `menus.plugins_path()` at it."""
    root = tmp_path / "fiji_root"
    plugins_dir = root / "plugins"
    plugins_dir.mkdir(parents=True)
    prefs.set_home_dir(str(root))
    menus.setup_plugins_and_macros_paths()
    assert menus.plugins_path() == str(plugins_dir) + os.sep
    assert not str(plugins_dir).lower().startswith(r"c:\utility\fiji.app")
    return plugins_dir


def _lines(relative):
    """One file of the pinned tree as a 1-based line list, or a skip."""
    path = IJ1 / relative
    if not path.exists():
        pytest.skip(f"pinned ij1 tree not unpacked: {path}")
    return [""] + path.read_text(encoding="utf-8", errors="replace").splitlines()


def _cell():
    """`docs/wayfinder/command-effects.tsv`'s row for this label."""
    return {row["label"]: row for row in cs.effects()}[LABEL]


def _fiji_plugins_snapshot():
    """Return `(count, sorted names)` of `C:\\Utility\\Fiji.app\\plugins` if present."""
    if not FIJI_PLUGINS.is_dir():
        return None
    entries = sorted(p.name for p in FIJI_PLUGINS.iterdir())
    return (len(entries), entries)


# ---------------------------------------------------------------------------
# 1. The row: registered in MENU_ROWS, MENU_GAPS retired
# ---------------------------------------------------------------------------

def test_the_row_is_built_and_menu_gaps_is_empty():
    """`Install... ` is registered in `MENU_ROWS` / `COMMANDS` with `MENU_GAPS == {}`."""
    factory, arg = executer.COMMANDS[LABEL]
    assert factory is plugin_installer.PluginInstaller
    assert arg == ""
    assert plugin_installer.MENU_ROWS == {LABEL: ""}
    assert plugin_installer.MENU_COMMAND is plugin_installer.PluginInstaller
    assert plugin_installer.MENU_GAPS == {}
    assert LABEL not in executer.MECHANISM_GAPS


def test_the_row_one_trailing_space_away_belongs_to_another_class():
    """`Plugins ▸ Macros ▸ Install...` is `ij.plugin.MacroInstaller` and is distinct."""
    from pyfiji.ij1 import macro_installer                       # noqa: PLC0415

    assert LABEL.strip() in macro_installer.MENU_ROWS
    assert LABEL not in macro_installer.MENU_ROWS
    assert LABEL.strip() not in plugin_installer.MENU_ROWS
    assert executer.COMMANDS[LABEL.strip()][0] is macro_installer.MacroInstaller


# ---------------------------------------------------------------------------
# 2. The committed cell (`command-effects.tsv:410`)
# ---------------------------------------------------------------------------

def test_the_recorded_log_line_is_error_message_byte_for_byte_on_both_specimens():
    """`command-effects.tsv`'s `log` cell is `Plugin Installer: ` and then `errorMessage()`."""
    cell = _cell()
    expected = f"log=Plugin Installer: {plugin_installer.error_message()}"
    assert expected in cell["after_a"], cell["after_a"]
    assert expected in cell["after_b"], cell["after_b"]


def test_the_cell_is_invariant_and_threw_and_the_throw_is_the_half_pyfiji_does_not_have():
    """`THREW` on both specimens, and the exception is `Macro.abort()` unwinding."""
    cell = _cell()
    assert cell["tier"] == "invariant"
    assert cell["outcome_a"] == cell["outcome_b"] == "THREW"
    assert f"threw=java.lang.RuntimeException: {macro.MACRO_CANCELED}" in cell["after_a"]
    assert f"threw=java.lang.RuntimeException: {macro.MACRO_CANCELED}" in cell["after_b"]


def test_the_measured_arm_runs_end_to_end_here_and_never_enters_install():
    """The reference's arm via both direct `run` and `executer.run_with_options`."""
    macro.set_options("path=nowhere/o.tif ")
    plugin_installer.PluginInstaller().run("")
    assert IJ.logs[-1] == f"<<error>> Plugin Installer: {plugin_installer.error_message()}"
    assert macro.aborted() is True

    macro.reset()
    macro.reset_abort()
    executer.run_with_options(LABEL, "path=nowhere/o.tif")
    assert IJ.logs[-1] == f"<<error>> Plugin Installer: {plugin_installer.error_message()}"
    assert macro.aborted() is True


# ---------------------------------------------------------------------------
# 3. Click and macro paths, cancel aborts, and menu bar refresh
# ---------------------------------------------------------------------------

def test_a_cancelled_open_dialog_says_nothing_and_writes_nothing(picked, temp_install):
    """`:20-21` — cancelling the first chooser returns with no log, no abort, no write."""
    before = len(IJ.logs)
    picked(None)
    plugin_installer.PluginInstaller().run("")
    assert len(IJ.logs) == before
    assert macro.aborted() is False
    assert list(temp_install.iterdir()) == []


def test_a_cancelled_save_dialog_writes_nothing_and_returns_false(
        picked, saved_to, tmp_path, temp_install):
    """`:88-89` — cancelling the second chooser returns `False` and leaves disk untouched."""
    src = tmp_path / "src" / "My_Plugin.class"
    src.parent.mkdir()
    src.write_bytes(b"\xca\xfe\xba\xbe")
    calls = saved_to(None)
    assert plugin_installer.PluginInstaller().install(str(src)) is False
    assert len(calls) == 1
    assert calls[0] == (
        "Save Plugin, Macro or Script...",
        str(temp_install) + os.sep,
        "My_Plugin.class",
    )
    assert list(temp_install.iterdir()) == []


def test_click_path_installs_plugin_and_updates_imagej_menus(
        picked, saved_to, tmp_path, temp_install):
    """Click path (`PluginInstaller().run("")` and `executer.run`) installs and refreshes menus."""
    fiji_before = _fiji_plugins_snapshot()
    src = tmp_path / "src" / "Demo_Plugin.class"
    src.parent.mkdir()
    payload = b"\xca\xfe\xba\xbe\x00\x00\x00\x34"
    src.write_bytes(payload)

    picked((str(src.parent) + os.sep, "Demo_Plugin.class"))
    calls = saved_to((str(temp_install) + os.sep, "Demo_Plugin.class"))

    executer.run(LABEL)

    installed = temp_install / "Demo_Plugin.class"
    assert installed.is_file()
    assert installed.read_bytes() == payload
    assert calls[0][1] == str(temp_install) + os.sep
    # `menus.update_imagej_menus()` rescans `plugins_path()` and puts `"Demo Plugin"` in commands.
    assert menus.get_commands().get("Demo Plugin") == "Demo_Plugin"
    plugins_menu = menus.get_menu("Plugins")
    assert any(item.label == "Demo Plugin" for item in plugins_menu.items)
    assert _fiji_plugins_snapshot() == fiji_before


def test_macro_path_ij_run_with_options_installs_without_opening_dialogs(
        tmp_path, temp_install):
    """Macro path (`IJ.run("Install... ", "path=...")`) works with no dialog listeners set."""
    fiji_before = _fiji_plugins_snapshot()
    src_dir = tmp_path / "src"
    src_dir.mkdir()

    # 1. Library jar goes straight to `<plugins_dir>/jars/` with only `path=`.
    lib_src = src_dir / "helper-lib.jar"
    lib_src.write_bytes(b"PK\x03\x04lib")
    executer.run_with_options(LABEL, f"path={lib_src}")
    assert (temp_install / "jars" / "helper-lib.jar").read_bytes() == b"PK\x03\x04lib"

    # 2. Fall-through `.class` uses `path=` for OpenDialog and `save=` for SaveDialog.
    cls_src = src_dir / "Macro_Installed.class"
    cls_dest = temp_install / "Macro_Installed.class"
    cls_src.write_bytes(b"\xca\xfe\xba\xbe")
    executer.run_with_options(LABEL, f"path={cls_src} save={cls_dest}")
    assert cls_dest.read_bytes() == b"\xca\xfe\xba\xbe"
    assert menus.get_commands().get("Macro Installed") == "Macro_Installed"
    assert _fiji_plugins_snapshot() == fiji_before


def test_update_imagej_menus_picks_up_installed_jar_plugin(saved_to, tmp_path, temp_install):
    """Installing a `_`-named `.jar` with `plugins.config` registers its row on `Plugins`."""
    jar_src = tmp_path / "src" / "Sample_Widget.jar"
    jar_src.parent.mkdir()
    with zipfile.ZipFile(jar_src, "w") as zf:
        zf.writestr("plugins.config", 'Plugins>Sample, "Run Sample Widget", Sample_Widget\n')

    saved_to((str(temp_install) + os.sep, "Sample_Widget.jar"))
    assert plugin_installer.PluginInstaller().install(str(jar_src)) is True
    assert (temp_install / "Sample_Widget.jar").is_file()
    assert menus.get_commands().get("Run Sample Widget") == "Sample_Widget"


# ---------------------------------------------------------------------------
# 4. Every extension and destination arm in `DESTINATION_SHAPES`
# ---------------------------------------------------------------------------

def test_every_shape_of_the_census_lands_in_the_expected_destination(
        saved_to, tmp_path, temp_install):
    """`PluginInstaller.java:61-97`, driven on every shape of `DESTINATION_SHAPES`."""
    fiji_before = _fiji_plugins_snapshot()
    src_dir = tmp_path / "incoming"
    src_dir.mkdir()
    dest_chooser = tmp_path / "chooser_out"
    dest_chooser.mkdir()

    installer = plugin_installer.PluginInstaller()
    payload = b'macro "Arrow Tool - C00f" {}'

    for name, declared in plugin_installer.DESTINATION_SHAPES:
        src = src_dir / name
        src.write_bytes(payload)
        calls = saved_to(lambda _t, _d, n: (str(dest_chooser) + os.sep, n))

        if declared == "underscore":
            assert installer.install(str(src)) is False, name
            assert calls == []
            continue

        if name == "My_Plugin.java":
            # `.java` saves via SaveDialog at `:93`, then hits `Compiler` (`javac` refusal) at `:96`.
            with pytest.raises(NotTranscribed, match="javac"):
                installer.install(str(src))
            assert (dest_chooser / "My_Plugin.java").read_bytes() == payload
            assert len(calls) == 1
            continue

        assert installer.install(str(src)) is True, name

        if declared == "jars":
            assert calls == []
            assert (temp_install / "jars" / name).read_bytes() == payload
        elif declared == "tools":
            assert calls == []
            assert (temp_install / "Tools" / name).read_bytes() == payload
        elif declared == "toolname":
            assert calls == []
            assert (temp_install / "Tools" / "Arrow_Tool.ijm").read_bytes() == payload
        elif declared == "chooser":
            assert len(calls) == 1
            expected_name = name
            if name == "My_Plugin.zip":
                expected_name = "My_Plugin.jar"
            elif name == "Macro.txt":
                expected_name = "Macro.ijm"
            assert calls[0][2] == expected_name
            assert (dest_chooser / expected_name).read_bytes() == payload
        else:
            raise AssertionError(f"unexpected arm {declared!r}")

    assert _fiji_plugins_snapshot() == fiji_before


def test_the_chooser_is_the_fall_through_so_it_holds_more_shapes_than_the_named_arms():
    """The chooser holds strictly more shapes than the four named arms together."""
    assert len(plugin_installer.CHOOSER_SHAPES) > len(plugin_installer.NAMED_ARM_SHAPES)
    assert (set(plugin_installer.CHOOSER_SHAPES) | set(plugin_installer.NAMED_ARM_SHAPES)
            == {name for name, _arm in plugin_installer.DESTINATION_SHAPES})


def test_underscore_and_tool_suffix_decide_the_two_named_arms(saved_to, tmp_path, temp_install):
    """`:62` (`_` in jar) and `:35-36` (`tool.` suffix) route identical-dir files differently."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    chooser_dir = tmp_path / "chosen"
    chooser_dir.mkdir()
    installer = plugin_installer.PluginInstaller()

    for name in ("commons-math.jar", "commons_math.jar", "Arrow_tool.jar", "Arrow_fool.jar"):
        (src_dir / name).write_bytes(b"\x00")

    calls = saved_to(lambda _t, _d, n: (str(chooser_dir) + os.sep, n))
    assert installer.install(str(src_dir / "commons-math.jar")) is True
    assert (temp_install / "jars" / "commons-math.jar").is_file()
    assert calls == []

    assert installer.install(str(src_dir / "commons_math.jar")) is True
    assert (chooser_dir / "commons_math.jar").is_file()
    assert len(calls) == 1

    calls.clear()
    assert installer.install(str(src_dir / "Arrow_tool.jar")) is True
    assert (temp_install / "Tools" / "Arrow_tool.jar").is_file()
    assert calls == []

    assert installer.install(str(src_dir / "Arrow_fool.jar")) is True
    assert (chooser_dir / "Arrow_fool.jar").is_file()
    assert len(calls) == 1


def test_tool_macro_without_tool_keyword_keeps_original_filename(tmp_path, temp_install):
    """`:80-82` — if `getToolName` returns `None`, the original filename is kept in `Tools/`."""
    src = tmp_path / "plain_tool.ijm"
    src.write_bytes(b'macro "Just A Macro" {}')
    assert plugin_installer.PluginInstaller().install(str(src)) is True
    assert (temp_install / "Tools" / "plain_tool.ijm").is_file()


def test_mkdir_failure_fallbacks_for_jars_and_tools(
        saved_to, tmp_path, temp_install, monkeypatch):
    """`:68-69` falls back to `plugins_dir` for `jars`; `:77` falls back to `SaveDialog` for `Tools`."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    lib = src_dir / "mylib.jar"
    tool = src_dir / "My_Tool.jar"
    lib.write_bytes(b"jar")
    tool.write_bytes(b"tool")

    def fail_mkdir(_path):
        raise OSError("read-only")

    monkeypatch.setattr(os, "mkdir", fail_mkdir)

    # Library jar `:68-69`: mkdir fails -> writes directly into `plugins_dir` without SaveDialog.
    calls = saved_to(None)
    assert plugin_installer.PluginInstaller().install(str(lib)) is True
    assert (temp_install / "mylib.jar").read_bytes() == b"jar"
    assert calls == []

    # Tool `:77`: mkdir fails -> `dir = None` -> falls through to SaveDialog.
    chooser_dir = tmp_path / "fallback"
    chooser_dir.mkdir()
    calls = saved_to((str(chooser_dir) + os.sep, "My_Tool.jar"))
    assert plugin_installer.PluginInstaller().install(str(tool)) is True
    assert len(calls) == 1
    assert (chooser_dir / "My_Tool.jar").read_bytes() == b"tool"


def test_standalone_without_fiji_install_falls_through_cleanly_to_save_dialog(
        saved_to, tmp_path):
    """When `menus.plugins_path()` is `None` (no Fiji install), all arms fall through to SaveDialog."""
    assert menus.plugins_path() is None
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    chooser_dir = tmp_path / "standalone_dest"
    chooser_dir.mkdir()

    installer = plugin_installer.PluginInstaller()

    # Cancel returns False cleanly even for library/tool names.
    lib = src_dir / "standalone-lib.jar"
    lib.write_bytes(b"lib")
    calls = saved_to(None)
    assert installer.install(str(lib)) is False
    assert calls[0] == ("Save Plugin, Macro or Script...", None, "standalone-lib.jar")

    # Confirmed SaveDialog writes to the chosen directory for library, tool, and plugin alike.
    tool = src_dir / "Brush_Tool.ijm"
    tool.write_bytes(b'macro "Brush Tool" {}')
    calls = saved_to(lambda _t, _d, n: (str(chooser_dir) + os.sep, n))
    assert installer.install(str(tool)) is True
    assert calls[0] == ("Save Plugin, Macro or Script...", None, "Brush_Tool.ijm")
    assert (chooser_dir / "Brush_Tool.ijm").is_file()


def test_the_zip_rename_and_the_txt_rename_both_happen_above_the_fork(
        saved_to, tmp_path, temp_install):
    """`:52-53` and `:54-60` rename `.zip` -> `.jar` and `_`-less `.txt` -> `.ijm`."""
    src = _lines("plugin/PluginInstaller.java")
    assert src[52].strip() == 'if (name.endsWith(".txt") && !name.contains("_"))'
    assert src[54].strip() == 'if (name.endsWith(".zip")) {'
    assert src[55].strip() == 'if (!name.contains("_")) {'

    src_dir = tmp_path / "src"
    src_dir.mkdir()
    dest = tmp_path / "out"
    dest.mkdir()
    installer = plugin_installer.PluginInstaller()
    for name, expected in (("My_Plugin.zip", "My_Plugin.jar"), ("Macro.txt", "Macro.ijm")):
        path = src_dir / name
        path.write_bytes(b"\x00")
        calls = saved_to((str(dest) + os.sep, expected))
        assert installer.install(str(path)) is True, name
        assert calls[0][2] == expected
        assert (dest / expected).is_file()


# ---------------------------------------------------------------------------
# 5. ij1's source: the fork's own statements
# ---------------------------------------------------------------------------

def test_the_chooser_is_eleven_lines_above_the_menu_rebuild():
    """`PluginInstaller.java:86` against `:97` — the exact lines preserved in citations."""
    src = _lines("plugin/PluginInstaller.java")
    assert "new SaveDialog(" in src[86]
    assert src[97].strip() == "Menus.updateImageJMenus();"
    assert src[85].strip() == "if (dir==null) {"
    assert 97 - 86 == 11


def test_the_fork_has_three_arms_and_the_second_overwrites_the_first():
    """`:61-91` — two `if`s and no `else`, so a library jar that is also a tool is a tool."""
    src = _lines("plugin/PluginInstaller.java")
    assert src[61].strip() == "String dir = null;"
    assert src[62].strip() == 'boolean isLibrary = name.endsWith(".jar") && !name.contains("_");'
    assert src[63].strip() == "if (isLibrary) {"
    assert src[64].strip() == 'dir = Menus.getPlugInsPath()+"jars";'
    assert src[72].strip() == "if (isTool) {"
    assert src[73].strip().startswith('dir = Menus.getPlugInsPath()+"Tools"')
    assert "else" not in src[72] and "else" not in src[63]


def test_the_two_suffix_tables_are_ij1s_and_are_tested_against_different_strings():
    """`:35-36` reads the lower-cased path; `:37` and `:52` read the name."""
    src = _lines("plugin/PluginInstaller.java")
    assert src[32].strip() == "String lcPath = path.toLowerCase();"
    joined = src[35].strip() + " " + src[36].strip()
    for suffix in plugin_installer.TOOL_SUFFIXES:
        assert f'lcPath.endsWith("{suffix}")' in joined, suffix
    assert joined.count("lcPath.endsWith") == len(plugin_installer.TOOL_SUFFIXES)
    for extension in plugin_installer.MACRO_EXTENSIONS:
        assert f'lcPath.endsWith("{extension}")' in src[37]


def test_the_nine_extensions_are_ij1s_in_ij1s_order():
    """`:14`, read back — the order is what `errorMessage` reads and the cell recorded."""
    line = _lines("plugin/PluginInstaller.java")[14]
    quoted = [part for i, part in enumerate(line.split('"')) if i % 2 == 1]
    assert tuple(quoted) == plugin_installer.VALID_EXTENSIONS


def test_valid_extension_lower_cases_against_locale_us_and_the_port_is_right_for_free():
    """`:223` — `toLowerCase(Locale.US)`, and Python's `str.lower()` is already that."""
    src = _lines("plugin/PluginInstaller.java")
    assert src[223].strip() == "name = name.toLowerCase(Locale.US);"
    assert plugin_installer.valid_extension("MY_PLUGIN.CLASS") is True
    assert plugin_installer.valid_extension("plugin.tif") is False


def test_error_messages_two_special_indices_are_the_last_two_and_nothing_else():
    """`:232-244`, and the join in the port is asserted against the loop's shape."""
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
# 6. The three helper members (`download_file`, `save_plugin`, `get_tool_name`)
# ---------------------------------------------------------------------------

def test_download_file_answers_a_missing_file_the_way_ij1_does_and_never_raises(tmp_path):
    """`:201-220` — `:202`'s `exists` test returns `None` and `install` returns `False`."""
    installer = plugin_installer.PluginInstaller()
    missing = tmp_path / "Not_There.class"
    assert installer.download_file(str(missing)) is None
    assert IJ.logs[-1] == f"<<error>> Plugin Installer: File not found: {missing}"
    assert installer.install(str(missing)) is False


def test_download_file_returns_the_bytes_it_was_given(tmp_path):
    """`:209-219` reads the file bytes directly."""
    path = tmp_path / "My_Plugin.class"
    path.write_bytes(b"\xca\xfe\xba\xbe\x00\x00\x00\x34")
    assert (plugin_installer.PluginInstaller().download_file(str(path))
            == b"\xca\xfe\xba\xbe\x00\x00\x00\x34")


def test_save_plugin_writes_and_reports_an_oserror_the_way_ij1_reports_an_ioexception(tmp_path):
    """`:140-150` writes bytes and returns `False` after `IJ.error` on `OSError`."""
    installer = plugin_installer.PluginInstaller()
    target = tmp_path / "written.class"
    assert installer.save_plugin(str(target), b"abc") is True
    assert target.read_bytes() == b"abc"

    directory = tmp_path / "adir"
    directory.mkdir()
    assert installer.save_plugin(str(directory), b"abc") is False
    assert IJ.logs[-1].startswith("<<error>> Plugin Installer: ")


def test_get_tool_name_tokenizes_macro_source_and_truncates_at_tool():
    """`:110-138` finds `macro "...Tool..."`, truncates after `Tool`, replaces spaces."""
    installer = plugin_installer.PluginInstaller()
    assert installer.get_tool_name(
        b'macro "Custom Brush Tool - C00fL1188" {}') == "Custom_Brush_Tool.ijm"
    assert installer.get_tool_name(b'macro "Not A T00l" {}') is None
    assert installer.get_tool_name(b"var x = 1;") is None


# ---------------------------------------------------------------------------
# 7. Other callers (`Opener.open` and static `download`)
# ---------------------------------------------------------------------------

def test_openers_jar_and_class_arm_goes_through_plugin_installer(
        saved_to, tmp_path, temp_install):
    """`Opener.java:92-95` delegates `.jar` and `.class` files to `PluginInstaller.install`."""
    src = _lines("io/Opener.java")
    assert src[93].strip() == "(new PluginInstaller()).install(path);"

    src_dir = tmp_path / "drop"
    src_dir.mkdir()

    a_class = src_dir / "My_Plugin.class"
    a_class.write_bytes(b"\xca\xfe")
    calls = saved_to((str(temp_install) + os.sep, "My_Plugin.class"))
    assert opener.open(str(a_class)) is None
    assert len(calls) == 1
    assert (temp_install / "My_Plugin.class").read_bytes() == b"\xca\xfe"

    library = src_dir / "commons-math.jar"
    library.write_bytes(b"jar-bytes")
    assert opener.open(str(library)) is None
    assert (temp_install / "jars" / "commons-math.jar").read_bytes() == b"jar-bytes"


def test_the_static_download_still_answers_the_caller_it_was_brought_here_for():
    """`URLOpener.java:169` hands `download(url, null)` a null name."""
    src = _lines("plugin/URLOpener.java")
    assert "PluginInstaller.download(url, null)" in src[169]
    assert plugin_installer.download("file:///nowhere/nothing", None) is None
    assert IJ.logs[-1].startswith("<<error>> Plugin Installer: ")
