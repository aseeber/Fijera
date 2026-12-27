"""Tests for `pyfiji.ext.plugin_scaffold` (`check_plugins`, `format_plugin_check_report`, `init_plugin`)."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

import pytest

from pyfiji.ext import entry_points, plugin_scaffold
from pyfiji.ij1 import executer, menus, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


class _FakeEntryPoint:
    def __init__(
        self,
        name: str,
        loader,
        *,
        group: str = entry_points.FIJERA_GROUP,
        value: str = "fake:get_plugins",
    ):
        self.name = name
        self.group = group
        self.value = value
        self._loader = loader

    def load(self):
        if isinstance(self._loader, Exception):
            raise self._loader
        return self._loader


@pytest.fixture(autouse=True)
def _isolated_state(tmp_path: pathlib.Path):
    saved_commands = dict(executer.COMMANDS)
    saved_reg = set(entry_points._REGISTERED_LABELS)
    saved_hooks = set(entry_points._HOOKS_RUN)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    IJ.logs.clear()
    try:
        yield
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        entry_points._REGISTERED_LABELS.clear()
        entry_points._REGISTERED_LABELS.update(saved_reg)
        entry_points._HOOKS_RUN.clear()
        entry_points._HOOKS_RUN.update(saved_hooks)
        WindowManager.reset()
        IJ.logs.clear()


def _write_tree(root: pathlib.Path, tree: dict[str, str]) -> None:
    for rel, content in tree.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")


def test_check_plugins_healthy_directory_and_entry_points(tmp_path: pathlib.Path) -> None:
    """Healthy directory plugins and `fijera.plugins`/`pyfiji.plugins` entry points pass."""
    _write_tree(
        tmp_path,
        {
            "plugins/healthy_dir/pyfiji.config": (
                '# Healthy plugin\n'
                'Plugins>Healthy, "Healthy Cmd[H]", mod.HealthyCmd("opt1")\n'
                'Plugins>Healthy, "-"\n'
                '"Implicit Dir Cmd", mod.HealthyCmd\n'
            ),
            "plugins/healthy_dir/helper.py": "FACTOR = 2\n",
            "plugins/healthy_dir/mod.py": (
                "from . import helper\n"
                "class HealthyCmd:\n"
                "    def run(self, arg=''):\n"
                "        return helper.FACTOR\n"
            ),
            "plugins/plain_subdir/notes.txt": "ignored directory without pyfiji.config\n",
        },
    )

    class EpCmd:
        def run(self, arg: str = "") -> None:
            pass

    ep_fijera = _FakeEntryPoint(
        "ep_one",
        lambda: [
            {
                "menu": "Plugins>Ep",
                "label": "Entry One Cmd",
                "command": EpCmd,
                "arg": "",
            }
        ],
        group=entry_points.FIJERA_GROUP,
        value="ep_one:get_plugins",
    )
    ep_legacy = _FakeEntryPoint(
        "ep_two",
        ("Plugins>Ep", "Entry Two Cmd", lambda arg: None),
        group=entry_points.GROUP,
        value="ep_two:desc",
    )

    def _provider(group: str):
        if group == entry_points.FIJERA_GROUP:
            return [ep_fijera]
        if group == entry_points.GROUP:
            return [ep_legacy]
        return []

    report = plugin_scaffold.check_plugins(
        ijpath=tmp_path,
        entry_points_provider=_provider,
    )
    assert report["ok"] is True
    assert report["errors"] == []
    assert report["warnings"] == []
    assert len(report["directory_plugins"]) == 1
    assert report["directory_plugins"][0]["name"] == "healthy_dir"
    assert report["directory_plugins"][0]["ok"] is True
    assert [c["label"] for c in report["directory_plugins"][0]["commands"]] == [
        "Healthy Cmd",
        "Implicit Dir Cmd",
    ]
    assert len(report["entry_points"]) == 2
    assert all(ep["ok"] for ep in report["entry_points"])

    rendered = plugin_scaffold.format_plugin_check_report(report)
    assert "Status: OK" in rendered
    assert "[OK] healthy_dir (2 command(s))" in rendered
    assert "[OK] ep_one [fijera.plugins]" in rendered
    assert "[OK] ep_two [pyfiji.plugins]" in rendered
    assert "\r" not in rendered


def test_check_plugins_catches_broken_directory_configs(tmp_path: pathlib.Path) -> None:
    """Broken syntax, missing module/attr, non-invokable target, and dotted dir fail cleanly."""
    _write_tree(
        tmp_path,
        {
            "plugins/pyfiji.config": '"TopLevel", mod.Cmd\n',
            "plugins/bad.dotted/pyfiji.config": '"Dotted", mod.Cmd\n',
            "plugins/broken_syntax/pyfiji.config": (
                'Plugins>Broken, "Unclosed\n'
                'Plugins>, "EmptySub", mod.Cmd\n'
                'Plugins>Broken, "NoTarget",\n'
                'Plugins>Broken, "MissingMod", no_such_mod.Cmd\n'
                'Plugins>Broken, "MissingAttr", mod.MissingCls\n'
                'Plugins>Broken, "NotCallable", mod.NOT_A_PLUGIN\n'
            ),
            "plugins/broken_syntax/mod.py": (
                "NOT_A_PLUGIN = 42\n"
                "class Cmd:\n"
                "    def run(self, arg=''): pass\n"
            ),
            "plugins/empty_cfg/pyfiji.config": "# comment only\n\n",
        },
    )

    report = plugin_scaffold.check_plugins(
        ijpath=tmp_path,
        entry_points_provider=[],
    )
    assert report["ok"] is False
    assert any("Misplaced pyfiji.config" in w for w in report["warnings"])
    assert any("declares no commands" in w for w in report["warnings"])

    by_name = {item["name"]: item for item in report["directory_plugins"]}
    assert by_name["bad.dotted"]["ok"] is False
    assert by_name["broken_syntax"]["ok"] is False
    assert len(by_name["broken_syntax"]["errors"]) == 6
    assert by_name["empty_cfg"]["ok"] is True
    assert by_name["empty_cfg"]["warnings"]

    rendered = plugin_scaffold.format_plugin_check_report(report)
    assert "Status: ERROR" in rendered
    assert "[ERROR] bad.dotted" in rendered
    assert "[ERROR] broken_syntax" in rendered
    assert "[WARN] empty_cfg" in rendered


def test_check_plugins_catches_broken_entry_points(tmp_path: pathlib.Path) -> None:
    """Entry-point load errors, raising factories, invalid descriptors, and bad targets fail."""
    eps = [
        _FakeEntryPoint("load_fail", RuntimeError("import boom")),
        _FakeEntryPoint("factory_fail", lambda: (_ for _ in ()).throw(ValueError("bad factory"))),
        _FakeEntryPoint("none_ep", None),
        _FakeEntryPoint("int_ep", 12345),
        _FakeEntryPoint("missing_label", {"menu": "Plugins", "command": lambda: None}),
        _FakeEntryPoint("missing_cmd", {"menu": "Plugins", "label": "NoCmd"}),
        _FakeEntryPoint(
            "bad_str_target",
            {"menu": "Plugins", "label": "Missing Target", "command": "no_such_pkg_xyz.Cls"},
        ),
    ]

    report = plugin_scaffold.check_plugins(ijpath=tmp_path, entry_points_provider=eps)
    assert report["ok"] is False
    assert len(report["entry_points"]) == len(eps)
    for item in report["entry_points"]:
        assert item["ok"] is False, item
        assert item["errors"], item


def test_check_plugins_collision_detection_and_no_self_collision(tmp_path: pathlib.Path) -> None:
    """Detects duplicate EP names, cross-plugin command collisions, and host shadowing."""
    _write_tree(
        tmp_path,
        {
            "plugins/dir_a/pyfiji.config": (
                'Plugins>A, "Shared Cmd[A]", mod.Cmd\n'
                'Plugins>A, "Cross Cmd", mod.Cmd\n'
                'File, "Host Cmd", mod.Cmd\n'
            ),
            "plugins/dir_a/mod.py": "class Cmd:\n    def run(self, arg=''): pass\n",
            "plugins/dir_b/pyfiji.config": 'Plugins>B, "Shared Cmd[B]", mod.Cmd\n',
            "plugins/dir_b/mod.py": "class Cmd:\n    def run(self, arg=''): pass\n",
        },
    )

    # Register a host command; should trigger host collision error for dir_a's "Host Cmd"
    executer.register("Host Cmd", lambda: None, "")

    # Also register an already-installed entry-point command; should NOT collide with itself
    executer.register("Installed Ep Cmd", lambda: None, "")
    entry_points._REGISTERED_LABELS.add("Installed Ep Cmd")

    class EpAction:
        def run(self, arg: str = "") -> None:
            pass

    eps = [
        _FakeEntryPoint(
            "dup_ep",
            {"menu": "Plugins>E", "label": "Cross Cmd", "command": EpAction},
        ),
        _FakeEntryPoint(
            "dup_ep",
            {"menu": "Plugins>E", "label": "Installed Ep Cmd", "command": EpAction},
        ),
    ]

    report = plugin_scaffold.check_plugins(ijpath=tmp_path, entry_points_provider=eps)
    assert report["ok"] is False
    joined_errors = "\n".join(report["errors"])
    assert "Shared Cmd" in joined_errors
    assert "Cross Cmd" in joined_errors
    assert "Host Cmd" in joined_errors
    assert "Duplicate entry-point name 'dup_ep'" in joined_errors
    assert "Installed Ep Cmd" not in joined_errors


def test_init_plugin_layout_lf_check_and_generated_test_passes(tmp_path: pathlib.Path) -> None:
    """`init_plugin` generates valid LF-only package that passes `check_plugins` and `pytest`."""
    plugin_root = plugin_scaffold.init_plugin("cell_counter", parent_dir=tmp_path)
    assert plugin_root == tmp_path / "cell_counter"

    expected_files = [
        plugin_root / "pyproject.toml",
        plugin_root / "cell_counter" / "__init__.py",
        plugin_root / "pyfiji.config",
        plugin_root / "README.md",
        plugin_root / "tests" / "test_cell_counter.py",
    ]
    for path in expected_files:
        assert path.is_file(), f"Missing scaffold file {path}"
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"CRLF found in {path}"
        assert b"\r" not in raw, f"CR found in {path}"

    pyproject = tomllib.loads((plugin_root / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["requires-python"] == ">=3.10"
    assert pyproject["project"]["entry-points"]["fijera.plugins"] == {
        "cell_counter": "cell_counter:get_plugins"
    }
    assert pyproject["tool"]["setuptools"]["packages"] == ["cell_counter"]

    init_src = (plugin_root / "cell_counter" / "__init__.py").read_text(encoding="utf-8")
    assert init_src.startswith('"""NOT A TRANSCRIPTION — ')
    assert "from fijera import api" in init_src
    assert "def get_plugins()" in init_src

    # Place scaffolded plugin under <ijpath>/plugins/ and audit with check_plugins
    ij_dir = tmp_path / "ij_home"
    plugins_dir = ij_dir / "plugins"
    plugins_dir.mkdir(parents=True)
    plugin_scaffold.init_plugin("cell_counter", parent_dir=plugins_dir)
    report = plugin_scaffold.check_plugins(ijpath=ij_dir, entry_points_provider=[])
    assert report["ok"] is True, report
    assert len(report["directory_plugins"]) == 1
    assert report["directory_plugins"][0]["ok"] is True

    # Run the generated test file in a clean subprocess
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{plugin_root}{os.pathsep}{ROOT / 'src'}"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(plugin_root / "tests" / "test_cell_counter.py")],
        cwd=str(plugin_root),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"


def test_init_plugin_validation_errors_and_empty_dir_allowed(tmp_path: pathlib.Path) -> None:
    """Rejects invalid/keyword names and non-empty existing targets; allows empty target dir."""
    for bad_name in ("", "123abc", "bad-name", "has.dot", "import", "class", "for"):
        with pytest.raises(ValueError):
            plugin_scaffold.init_plugin(bad_name, parent_dir=tmp_path)

    # Non-empty directory raises FileExistsError
    existing = tmp_path / "already_there"
    existing.mkdir()
    (existing / "marker.txt").write_text("keep", encoding="utf-8", newline="\n")
    with pytest.raises(FileExistsError):
        plugin_scaffold.init_plugin("already_there", parent_dir=tmp_path)

    # Regular file at target raises FileExistsError
    file_target = tmp_path / "file_not_dir"
    file_target.write_text("x", encoding="utf-8", newline="\n")
    with pytest.raises(FileExistsError):
        plugin_scaffold.init_plugin("file_not_dir", parent_dir=tmp_path)

    # Empty existing directory succeeds
    empty_target = tmp_path / "empty_ok"
    empty_target.mkdir()
    created = plugin_scaffold.init_plugin("empty_ok", parent_dir=tmp_path)
    assert created == empty_target
    assert (empty_target / "pyproject.toml").is_file()


def test_zero_qt_imports_in_fresh_subprocess(tmp_path: pathlib.Path) -> None:
    """`plugin_scaffold` imports zero Qt (`PySide6`, `shiboken6`, `pyfiji.ui`) across check & init."""
    script = f"""
import pathlib
import sys

sys.modules["PySide6"] = None
sys.modules["shiboken6"] = None

from pyfiji.ext import plugin_scaffold

tmp = pathlib.Path({str(tmp_path)!r})
ij_dir = tmp / "ij"
plugins_dir = ij_dir / "plugins"
plugins_dir.mkdir(parents=True)

created = plugin_scaffold.init_plugin("zero_qt_demo", parent_dir=plugins_dir)
assert created.is_dir()

report = plugin_scaffold.check_plugins(ijpath=ij_dir, entry_points_provider=[])
assert report["ok"] is True, report
text = plugin_scaffold.format_plugin_check_report(report)
assert "Status: OK" in text

bad_mods = [
    k for k, v in sys.modules.items()
    if (k == "PySide6" or k.startswith("PySide6.")
        or k == "shiboken6" or k.startswith("shiboken6.")
        or k == "pyfiji.ui" or k.startswith("pyfiji.ui."))
    and v is not None
]
assert not bad_mods, bad_mods
print("ZERO_QT_OK")
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "ZERO_QT_OK" in proc.stdout
