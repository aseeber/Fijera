"""Display-free CLI diagnostic flags (`--info`, `--list-plugins`, `--json`).

Verifies `src/pyfiji/__main__.py` environment reporting and plugin discovery across
subprocess and in-process invocations without importing `PySide6.QtWidgets` or opening
any window.
"""
from __future__ import annotations

import importlib.metadata
import json
import os
import pathlib
import platform
import subprocess
import sys
from types import SimpleNamespace

import pytest

from pyfiji import __main__ as entry
from pyfiji import __version__
from pyfiji.ext import readers

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _worktree_env() -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC_ROOT)
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


def _make_synthetic_ij_dir(root: pathlib.Path) -> pathlib.Path:
    """Create a synthetic ImageJ root with valid and ignored `pyfiji.config` entries."""
    plugins_dir = root / "plugins"
    alpha_dir = plugins_dir / "alpha_plugin"
    beta_dir = plugins_dir / "beta_plugin"
    dotted_dir = plugins_dir / "bad.dotted"
    nested_dir = plugins_dir / "alpha_plugin" / "nested"
    no_cfg_dir = plugins_dir / "empty_dir"

    for d in (alpha_dir, beta_dir, dotted_dir, nested_dir, no_cfg_dir):
        d.mkdir(parents=True, exist_ok=True)

    (alpha_dir / "pyfiji.config").write_text(
        'Plugins>Alpha, "Run Alpha", mod.Alpha\n', encoding="utf-8"
    )
    (beta_dir / "pyfiji.config").write_text(
        'Plugins>Beta, "Run Beta", mod.Beta\n', encoding="utf-8"
    )
    # Misplaced top-level pyfiji.config, dotted directory, and two-level-deep config must be ignored.
    (plugins_dir / "pyfiji.config").write_text('"Shared", mod.Shared\n', encoding="utf-8")
    (dotted_dir / "pyfiji.config").write_text('"Dotted", mod.Dotted\n', encoding="utf-8")
    (nested_dir / "pyfiji.config").write_text('"Nested", mod.Nested\n', encoding="utf-8")
    return root


def test_help_lists_diagnostic_flags(capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for flag in ("--info", "--list-plugins", "--json"):
        assert flag in out


def test_json_requires_info_or_list_plugins(capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--json"])
    assert exc.value.code == 2
    assert "--json requires --info or --list-plugins" in capsys.readouterr().err


def test_info_and_list_plugins_are_mutually_exclusive(capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--info", "--list-plugins"])
    assert exc.value.code == 2
    assert "not allowed with argument" in capsys.readouterr().err


def test_info_in_process_human_and_json(tmp_path, capsys, monkeypatch):
    ij_root = _make_synthetic_ij_dir(tmp_path / "ij_home")
    fake_ep = SimpleNamespace(name="sample_ep", value="sample_pkg.plugin:register", group="pyfiji.plugins")

    class _FakeEntryPoints:
        def select(self, *, group=None):
            return [fake_ep] if group == "pyfiji.plugins" else []

    monkeypatch.setattr(importlib.metadata, "entry_points", lambda: _FakeEntryPoints())

    def _forbid(*args, **kwargs):
        raise AssertionError("prefs.load / QApplication must not run for --info")

    monkeypatch.setattr("pyfiji.ij1.prefs.load", _forbid)

    rc_text = entry.main(["--ijpath", str(ij_root), "--info"])
    assert rc_text == 0
    text_out = capsys.readouterr().out
    assert f"PyFiji {__version__}" in text_out
    assert f"Python: {platform.python_version()}" in text_out
    assert sys.platform in text_out
    assert "Qt:" in text_out
    for pkg in ("numpy", "tifffile", "Pillow", "simplejpeg", "imagecodecs"):
        assert pkg in text_out
    for pkg in ("nd2", "pylibczirw", "czifile", "readlif", "zarr"):
        assert pkg in text_out
    assert "sample_ep" in text_out
    assert "alpha_plugin" in text_out
    assert "beta_plugin" in text_out

    rc_json = entry.main(["--ijpath", str(ij_root), "--info", "--json"])
    assert rc_json == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["pyfiji_version"] == __version__
    assert payload["python_version"] == platform.python_version()
    assert sys.platform in payload["platform"]
    assert platform.platform() in payload["platform"]
    assert set(payload["qt"]) == {"package", "installed", "version"}
    assert set(payload["codecs"]) == {"numpy", "tifffile", "Pillow", "simplejpeg", "imagecodecs"}
    assert set(payload["optional_formats"]) == {"nd2", "pylibczirw", "czifile", "readlif", "zarr"}
    assert payload["supported_extensions"] == list(readers.supported_extensions())
    assert payload["entry_point_plugins"] == ["sample_ep"]
    assert payload["directory_plugins"] == ["alpha_plugin", "beta_plugin"]
    assert payload["plugins_dir"] == str(ij_root / "plugins")


def test_probe_qt_handles_missing_and_fallback_metadata(monkeypatch):
    def _only_pyside6(name: str) -> str:
        if name == "PySide6":
            return "6.8.0"
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", _only_pyside6)
    assert entry._probe_qt() == {"package": "PySide6", "installed": True, "version": "6.8.0"}

    def _none_installed(name: str) -> str:
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", _none_installed)
    monkeypatch.setattr(entry.importlib.util, "find_spec", lambda _name: None)
    assert entry._probe_qt() == {"package": None, "installed": False, "version": None}


def test_list_plugins_in_process_respects_ijpath_and_entry_points(tmp_path, capsys, monkeypatch):
    ij_root = _make_synthetic_ij_dir(tmp_path / "ij_home")
    fake_ep = SimpleNamespace(name="pip_plug", value="pip_plug.ext:Plugin", group="pyfiji.plugins")

    class _FakeEntryPoints:
        def select(self, *, group=None):
            return [fake_ep] if group == "pyfiji.plugins" else []

    monkeypatch.setattr(importlib.metadata, "entry_points", lambda: _FakeEntryPoints())

    rc_text = entry.main(["--ijpath", str(ij_root), "--list-plugins"])
    assert rc_text == 0
    text_out = capsys.readouterr().out
    expected_plugins_dir = str(ij_root / "plugins")
    assert expected_plugins_dir in text_out
    assert "alpha_plugin" in text_out
    assert "beta_plugin" in text_out
    assert "pip_plug = pip_plug.ext:Plugin" in text_out
    assert "bad.dotted" not in text_out

    # Passing the `plugins/` directory itself (ending in `plugins`) is also supported cleanly.
    rc_json = entry.main(["--ijpath", f"{expected_plugins_dir}{os.sep}", "--list-plugins", "--json"])
    assert rc_json == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["plugins_dir"] == expected_plugins_dir
    assert payload["directory_plugins"] == [
        {
            "name": "alpha_plugin",
            "config": str(ij_root / "plugins" / "alpha_plugin" / "pyfiji.config"),
        },
        {
            "name": "beta_plugin",
            "config": str(ij_root / "plugins" / "beta_plugin" / "pyfiji.config"),
        },
    ]
    assert payload["entry_point_plugins"] == [
        {"name": "pip_plug", "value": "pip_plug.ext:Plugin"}
    ]


def test_list_plugins_with_local_cwd_plugins_and_missing_ijpath(tmp_path, capsys, monkeypatch):
    ij_root = _make_synthetic_ij_dir(tmp_path / "cwd_ij")
    monkeypatch.chdir(ij_root)

    rc = entry.main(["--list-plugins", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["plugins_dir"] == str(ij_root / "plugins")
    assert [d["name"] for d in payload["directory_plugins"]] == ["alpha_plugin", "beta_plugin"]

    missing_dir = tmp_path / "does_not_exist"
    rc_missing = entry.main(["--ijpath", str(missing_dir), "--list-plugins", "--json"])
    assert rc_missing == 0
    missing_payload = json.loads(capsys.readouterr().out)
    assert missing_payload["plugins_dir"] is None
    assert missing_payload["directory_plugins"] == []


def test_subprocess_cli_info_and_list_plugins(tmp_path):
    ij_root = _make_synthetic_ij_dir(tmp_path / "sub_ij")
    env = _worktree_env()

    info_proc = subprocess.run(
        [sys.executable, "-m", "pyfiji", "--info"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert info_proc.returncode == 0, info_proc.stderr
    assert f"PyFiji {__version__}" in info_proc.stdout
    assert "Supported extensions:" in info_proc.stdout

    info_json_proc = subprocess.run(
        [sys.executable, "-m", "pyfiji", "--info", "--json"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert info_json_proc.returncode == 0, info_json_proc.stderr
    info_data = json.loads(info_json_proc.stdout)
    assert info_data["pyfiji_version"] == __version__
    assert info_data["supported_extensions"] == list(readers.supported_extensions())
    assert info_data["codecs"]["numpy"]["installed"] is True

    list_proc = subprocess.run(
        [sys.executable, "-m", "pyfiji", "--list-plugins"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert list_proc.returncode == 0, list_proc.stderr
    assert "Directory plugins (pyfiji.config):" in list_proc.stdout
    assert "Entry-point plugins (pyfiji.plugins):" in list_proc.stdout

    list_json_proc = subprocess.run(
        [sys.executable, "-m", "pyfiji", "--ijpath", str(ij_root), "--list-plugins", "--json"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert list_json_proc.returncode == 0, list_json_proc.stderr
    list_data = json.loads(list_json_proc.stdout)
    assert list_data["plugins_dir"] == str(ij_root / "plugins")
    assert [p["name"] for p in list_data["directory_plugins"]] == [
        "alpha_plugin",
        "beta_plugin",
    ]
    for item in list_data["directory_plugins"]:
        assert item["config"].endswith(f"{os.sep}pyfiji.config")


@pytest.mark.parametrize(
    "argv",
    [
        ["--info"],
        ["--info", "--json"],
        ["--list-plugins"],
        ["--list-plugins", "--json"],
        ["--version"],
    ],
)
def test_diagnostic_and_version_flags_never_import_qt_widgets(argv):
    probe = (
        "import sys\n"
        "from pyfiji.__main__ import main\n"
        "try:\n"
        f"    rc = main({argv!r})\n"
        "except SystemExit as exc:\n"
        "    rc = exc.code\n"
        "assert rc == 0, rc\n"
        "assert 'PySide6.QtWidgets' not in sys.modules, list(sys.modules)\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"argv={argv!r} stderr={proc.stderr!r} stdout={proc.stdout!r}"
