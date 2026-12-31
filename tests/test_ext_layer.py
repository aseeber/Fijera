"""Tests for Layer-B architecture (`pyfiji.ext` and `pyfiji.ext.entry_points`, ADR 0023).

Verifies:
  1. One-way import rule: `src/pyfiji/ij1/` never imports `pyfiji.ext` or `pyfiji.api`.
  2. Zero invented menu rows (`invented == 0`) on a bare install with no third-party
     `entry_points` installed.
  3. Headless (`menus=None`) and GUI (`menus=pyfiji.ij1.menus` / `MainWindow` without
     calling `.show()`) installation and idempotency.
  4. All entry-point payload shapes:
     - Descriptor dicts / tuples / callable factories (with `PlugIn`, `PlugInFilter`,
       plain Python functions, and macro options).
     - `pyfiji.config` text strings and plugin directory `Path`s.
     - `register_pyfiji_plugin(menus)` hooks.
  5. First-writer-wins protection against shadowing host commands, and graceful recovery
     when an entry point fails to load.
"""
from __future__ import annotations

import ast
import pathlib
import types

import numpy as np
import pytest

from pyfiji import ext
from pyfiji.ext import entry_points
from pyfiji.ij1 import executer, menus, plugin_filter, prefs
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager

SRC_IJ1 = pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"


class _FakeEntryPoint:
    """Test double matching `importlib.metadata.EntryPoint`'s `.name`, `.value`, `.load()`."""

    def __init__(self, name: str, loader, value: str = "fake:target"):
        self.name = name
        self.value = value
        self.group = entry_points.GROUP
        self._loader = loader

    def load(self):
        if isinstance(self._loader, Exception):
            raise self._loader
        if callable(self._loader) and getattr(self._loader, "_is_ep_factory", False):
            return self._loader()
        return self._loader


@pytest.fixture(autouse=True)
def _isolated_ext_state(tmp_path):
    """Snapshot and restore `executer.COMMANDS`, `menus`, and `entry_points` tracking state."""
    saved_commands = dict(executer.COMMANDS)
    saved_derived = dict(executer.DERIVED_FROM)
    saved_reg = set(entry_points._REGISTERED_LABELS)
    saved_hooks = set(entry_points._HOOKS_RUN)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    try:
        yield
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        executer.DERIVED_FROM.clear()
        executer.DERIVED_FROM.update(saved_derived)
        entry_points._REGISTERED_LABELS.clear()
        entry_points._REGISTERED_LABELS.update(saved_reg)
        entry_points._HOOKS_RUN.clear()
        entry_points._HOOKS_RUN.update(saved_hooks)
        WindowManager.reset()


_LAYER_A_FORBIDDEN_ROOTS = (
    "PySide6",
    "pyfiji.ui",
    "pyfiji.ext",
    "pyfiji.api",
    "pyfiji.bench_core",
)
_LAYER_A_FORBIDDEN_PYFIJI_SUBS = frozenset({"ui", "ext", "api", "bench_core"})


def _matches_forbidden_root(mod: str) -> bool:
    return any(
        mod == root or mod.startswith(root + ".")
        for root in _LAYER_A_FORBIDDEN_ROOTS
    )


def _layer_a_import_violations(tree: ast.AST, label: str) -> list[str]:
    """Return every Layer-A -> forbidden-layer import violation in `tree`."""
    violations: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _matches_forbidden_root(alias.name):
                    violations.append(f"{label}:{node.lineno} imports {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level == 0:
                if _matches_forbidden_root(mod):
                    violations.append(f"{label}:{node.lineno} imports from {mod}")
                elif mod == "pyfiji":
                    for alias in node.names:
                        if alias.name in _LAYER_A_FORBIDDEN_PYFIJI_SUBS:
                            violations.append(
                                f"{label}:{node.lineno} imports pyfiji.{alias.name}"
                            )
            elif node.level >= 2:
                # Relative escape out of `pyfiji.ij1` into sibling `pyfiji.{ui,ext,api,bench_core}`
                top = mod.split(".", 1)[0] if mod else ""
                if top in _LAYER_A_FORBIDDEN_PYFIJI_SUBS:
                    violations.append(
                        f"{label}:{node.lineno} relative-imports from {'.' * node.level}{mod}"
                    )
                elif not mod:
                    for alias in node.names:
                        if alias.name in _LAYER_A_FORBIDDEN_PYFIJI_SUBS:
                            violations.append(
                                f"{label}:{node.lineno} relative-imports {'.' * node.level}{alias.name}"
                            )
    return violations


def test_one_way_import_rule_ij1_never_imports_ext_or_api():
    """ADR 0023 §1 / ADR 0024 §1: Layer A (`src/pyfiji/ij1/`) must never import
    `PySide6`, `pyfiji.ui`, `pyfiji.ext`, `pyfiji.api`, or `pyfiji.bench_core`."""
    violations: list[str] = []
    for path in sorted(SRC_IJ1.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        violations.extend(_layer_a_import_violations(tree, path.name))
    assert not violations, f"Layer-A forbidden import violations: {violations}"


def test_opener_leaves_ome_xml_to_layer_b():
    """A local copy of the OME reader would pass the one-way import guard."""
    path = SRC_IJ1 / "opener.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert not any(alias.name.split(".")[0] == "xml" for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] != "xml"
        elif isinstance(node, (ast.ClassDef, ast.FunctionDef)):
            assert "ome" not in node.name.lower().split("_") and not node.name.startswith("OmeTiff")
        elif isinstance(node, ast.Attribute):
            assert node.attr not in {"is_ome", "ome_metadata", "ome_xml", "ome_plane"}
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert not any(key in node.value for key in (
                "<OME", "TiffData", "PhysicalSizeX", "DimensionOrder", "OME.Channels", "OME.Planes",
            ))


@pytest.mark.parametrize(
    "snippet",
    [
        "import PySide6",
        "from PySide6.QtCore import QRectF",
        "import pyfiji.ui.theme",
        "from pyfiji.ui import painter",
        "from pyfiji import ui",
        "import pyfiji.ext.scripting",
        "from pyfiji import ext",
        "import pyfiji.api",
        "from pyfiji import api",
        "import pyfiji.bench_core",
        "from pyfiji.bench_core import runner",
        "from pyfiji import bench_core",
        "from .. import ui",
        "from ..ui import theme",
        "from ..ext import entry_points",
    ],
)
def test_layer_a_import_guard_catches_every_forbidden_shape(snippet):
    """Positive control: the AST guard flags every forbidden absolute/relative import form."""
    tree = ast.parse(snippet, filename="<synthetic>")
    assert _layer_a_import_violations(tree, "<synthetic>"), snippet


def test_bare_install_adds_zero_invented_rows():
    """On a bare install with no third-party entry points, `ext.install(menus)` adds 0 rows."""
    before_cmds = dict(menus.get_commands())
    before_exec = dict(executer.COMMANDS)
    installed = ext.install(menus, entry_points_provider=lambda _group: [])
    assert installed == []
    assert menus.get_commands() == before_cmds
    assert executer.COMMANDS == before_exec


def test_descriptor_plugin_registers_menu_row_and_runs_with_macro_options():
    """Descriptor entry point adds submenu row, registers in COMMANDS, and reads options."""
    recorded = []

    class ThresholdPlugin:
        def run(self, arg):
            gd = GenericDialog("Ext Threshold")
            gd.add_numeric_field("Cutoff:", 10.0, 1)
            gd.show_dialog()
            recorded.append((arg, gd.get_next_number()))

    ep = _FakeEntryPoint(
        "my_thresh",
        lambda: [
            {
                "menu": "Plugins>MyExt",
                "label": "Run Ext Threshold...[T]",
                "command": ThresholdPlugin,
                "arg": "mode=fast",
            }
        ],
    )

    added = ext.install(menus, entry_points_provider=[ep])
    assert added == ["Run Ext Threshold..."]

    # Idempotent second call on the same menu bar adds no duplicate rows.
    assert ext.install(menus, entry_points_provider=[ep]) == []
    submenu = menus.find_menu("Plugins > MyExt")
    assert submenu is not None
    assert [item.label for item in submenu.items] == ["Run Ext Threshold..."]

    # `register_menu_rows` leaves the registered command intact and built.
    executer.register_menu_rows()
    factory, arg = executer.COMMANDS["Run Ext Threshold..."]
    assert executer.is_built(factory, "Run Ext Threshold...")
    assert arg == "mode=fast"

    # Run synchronously with macro options.
    executer.run_with_options("Run Ext Threshold...", "cutoff=42.5 ")
    assert recorded == [("mode=fast", 42.5)]


def test_headless_install_then_gui_install_populates_menus_once():
    """Calling `ext.install(None)` headlessly and later `ext.install(menus)` works cleanly."""
    calls = []
    ep = _FakeEntryPoint(
        "callable_ep",
        [("Plugins>HeadlessPkg", "Headless Action", lambda arg: calls.append(arg), "ping")],
    )

    assert ext.install(None, entry_points_provider=[ep]) == ["Headless Action"]
    assert "Headless Action" in executer.COMMANDS
    assert "Headless Action" not in menus.get_commands()

    executer.run("Headless Action")
    assert calls == ["ping"]

    # Subsequent GUI menu build adds the menu item once.
    assert ext.install(menus, entry_points_provider=[ep]) == ["Headless Action"]
    assert "Headless Action" in menus.get_commands()
    submenu = menus.find_menu("Plugins > HeadlessPkg")
    assert [item.label for item in submenu.items] == ["Headless Action"]


def test_plugin_filter_via_entry_points_runs_on_active_image():
    """An entry-point class with `setup(self, arg, imp)` runs through `PlugInFilterRunner`."""

    class AddTenFilter:
        def setup(self, arg, imp):
            self.arg = arg
            return plugin_filter.DOES_8G

        def run(self, ip, **_kw):
            return ip.like(ip.pixels + 10)

    ep = _FakeEntryPoint(
        "filter_ep",
        {"menu": "Plugins>Filters", "label": "Add Ten Filter", "command": AddTenFilter},
    )
    ext.install(menus, entry_points_provider=[ep])

    arr = np.full((4, 5), 7, dtype=np.uint8)
    imp = ImagePlus.from_array("test.tif", arr)
    WindowManager.set_current_image(imp)

    executer.run("Add Ten Filter")
    assert np.all(imp.plane() == 17)


def test_pyfiji_config_text_and_directory_entry_points(tmp_path):
    """Entry points may return a `pyfiji.config` text string or a plugin directory Path."""
    plugin_dir = tmp_path / "DirPlugin"
    plugin_dir.mkdir()
    (plugin_dir / "pyfiji.config").write_text(
        '# comment\n'
        'Plugins>DirSub, "Dir Command", mod.DirCmd("from_dir")\n'
        'Plugins>DirSub, "-"\n'
        '"Implicit Sub", mod.DirCmd("implicit")\n',
        encoding="utf-8",
    )
    (plugin_dir / "helper.py").write_text("OFFSET = 100\n", encoding="utf-8")
    (plugin_dir / "mod.py").write_text(
        "from . import helper\n"
        "RAN = []\n"
        "class DirCmd:\n"
        "    def run(self, arg):\n"
        "        RAN.append((arg, helper.OFFSET))\n",
        encoding="utf-8",
    )

    config_text = 'File>Import, "Text Config Cmd...", math.sin\n'
    ep_dir = _FakeEntryPoint("dir_ep", plugin_dir)
    ep_txt = _FakeEntryPoint("txt_ep", config_text)

    installed = ext.install(menus, entry_points_provider=[ep_dir, ep_txt])
    assert set(installed) == {"Dir Command", "Implicit Sub", "Text Config Cmd..."}

    dir_sub = menus.find_menu("Plugins > DirSub")
    assert [i.label for i in dir_sub.items] == ["Dir Command", "-"]
    implicit_sub = menus.find_menu("Plugins > DirPlugin")
    assert [i.label for i in implicit_sub.items] == ["Implicit Sub"]

    executer.run("Dir Command")
    executer.run("Implicit Sub")
    mod = __import__(f"{entry_points.PACKAGE}.dir_ep.mod", fromlist=["RAN"])
    assert mod.RAN == [("from_dir", 100), ("implicit", 100)]


def test_register_pyfiji_plugin_hook():
    """A module or entry point exposing `register_pyfiji_plugin(menus)` is invoked once."""
    mod = types.ModuleType("fake_hook_module")
    seen_menus = []

    def register_pyfiji_plugin(m):
        seen_menus.append(m)
        return [
            {
                "menu": "Plugins>Hooked",
                "label": "Hooked Command",
                "command": lambda: seen_menus.append("clicked"),
            }
        ]

    mod.register_pyfiji_plugin = register_pyfiji_plugin
    ep = _FakeEntryPoint("hook_pkg", mod)

    added = ext.install(menus, entry_points_provider=[ep])
    assert added == ["Hooked Command"]
    assert seen_menus == [menus]

    # Idempotent on same menu bar
    assert ext.install(menus, entry_points_provider=[ep]) == []
    assert seen_menus == [menus]

    executer.run("Hooked Command")
    assert seen_menus == [menus, "clicked"]


def test_host_command_cannot_be_overwritten_and_broken_ep_is_logged():
    """First writer wins for existing host commands, and a failing load logs cleanly."""
    IJ.logs.clear()
    ep_bad = _FakeEntryPoint("broken_ep", RuntimeError("boom at load"))
    ep_shadow = _FakeEntryPoint(
        "shadow_ep",
        {"menu": "File", "label": "Open...", "command": lambda: None},
    )

    orig_open = executer.COMMANDS["Open..."]
    added = ext.install(menus, entry_points_provider=[ep_bad, ep_shadow])
    assert added == []
    assert executer.COMMANDS["Open..."] == orig_open
    assert any("broken_ep" in line and "boom at load" in line for line in IJ.logs)
    assert any("Open..." in line and "first claimant" in line for line in IJ.logs)


def test_qt_main_window_builds_entry_point_qaction_and_dispatches_click(monkeypatch):
    """`MainWindow` wires `ext.install(menus)` into `QMenuBar` without calling `.show()`."""
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.main_window import MainWindow

    clicked = []
    ep = _FakeEntryPoint(
        "qt_ep",
        [
            {
                "menu": "Plugins>QtExt",
                "label": "Qt Entry Action",
                "command": lambda arg: clicked.append(arg),
                "arg": "from_qt",
            }
        ],
    )
    monkeypatch.setattr(
        entry_points,
        "discover",
        lambda entry_points_provider=None: [ep],
    )

    _app = QApplication.instance() or QApplication([])
    win = MainWindow()  # NEVER call win.show()

    # Locate `Plugins > QtExt > Qt Entry Action` in the real QMenuBar.
    plugins_qmenu = next(
        a.menu() for a in win.menubar.actions() if a.text() == "Plugins"
    )
    qtext_qmenu = next(
        a.menu() for a in plugins_qmenu.actions() if a.text() == "QtExt"
    )
    action = next(
        a for a in qtext_qmenu.actions() if a.text() == "Qt Entry Action"
    )
    assert action.isEnabled()

    # Triggering the command via executer (or QAction) runs our handler.
    executer.run("Qt Entry Action")
    assert clicked == ["from_qt"]
