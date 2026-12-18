"""Zero-Qt tests for headless CLI ergonomics (`--doctor --ijpath`/`--strict`, `--batch`, `--info`, `--inspect`)."""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest

from pyfiji import __main__ as entry, __version__
from pyfiji.ext import doctor
from pyfiji.ij1 import executer, macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"
RELEASE_CHECK_PATH = REPO_ROOT / "packaging" / "release_check.py"


class _BlockQt:
    """Meta-path finder that forbids importing `PySide6` during zero-Qt tests."""

    def find_spec(self, fullname: str, path=None, target=None):
        if fullname == "PySide6" or fullname.startswith("PySide6."):
            raise AssertionError(f"Unexpected PySide6 import: {fullname}")
        return None


@pytest.fixture(autouse=True)
def _zero_qt_and_clean_state(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path):
    blocker = _BlockQt()
    sys.meta_path.insert(0, blocker)
    monkeypatch.setenv("FIJERA_CRASH_LOG", str(tmp_path / "crash.log"))
    monkeypatch.delenv("FIJERA_THEME", raising=False)

    saved_log_listener = IJ.log_listener
    saved_batch_mode = macro.batch_mode
    IJ.log_listener = None
    macro.batch_mode = False
    WindowManager.reset()
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    try:
        yield
    finally:
        if blocker in sys.meta_path:
            sys.meta_path.remove(blocker)
        IJ.log_listener = saved_log_listener
        macro.batch_mode = saved_batch_mode
        WindowManager.reset()
        IJ.logs.clear()
        IJ.get_error_message()
        macro.reset_abort()


def _make_ij_tree(root: pathlib.Path) -> pathlib.Path:
    plugins_dir = root / "plugins"
    macros_dir = root / "macros"
    (plugins_dir / "custom_plug").mkdir(parents=True, exist_ok=True)
    (plugins_dir / "legacy_plug").mkdir(parents=True, exist_ok=True)
    (plugins_dir / "scripts").mkdir(parents=True, exist_ok=True)
    macros_dir.mkdir(parents=True, exist_ok=True)

    (plugins_dir / "custom_plug" / "pyfiji.config").write_text(
        '# Custom plugin\n'
        'Plugins>Custom, "Run Custom Tool", custom.Tool\n'
        'Plugins>Custom, "Shortcut Tool[Q]", custom.Shortcut\n'
        'Plugins>Custom, "-"\n',
        encoding="utf-8",
    )
    (plugins_dir / "legacy_plug" / "plugins.config").write_text(
        'Plugins, "Legacy Plugin", legacy.Plugin\n',
        encoding="utf-8",
    )
    (plugins_dir / "scripts" / "helper_macro.ijm").write_text('print("p");\n', encoding="utf-8")
    (macros_dir / "batch_helper.ijm").write_text('print("m");\n', encoding="utf-8")
    (macros_dir / "py_helper.py").write_text("result = 1\n", encoding="utf-8")
    return root


def test_doctor_ijpath_classifies_plugins_without_mutating_registry(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ij_root = _make_ij_tree(tmp_path / "ij")
    macro_file = tmp_path / "workflow.ijm"
    macro_file.write_text(
        'run("Run Custom Tool");\n'
        'run("Shortcut Tool");\n'
        'run("Legacy Plugin");\n'
        'run("helper macro");\n'
        'run("batch_helper.ijm");\n'
        'run("py helper");\n',
        encoding="utf-8",
    )

    assert doctor.check_macro_text('run("Run Custom Tool");')["ok"] is False
    assert doctor.check_macro_text('run("Run Custom Tool");', ijpath=ij_root)["ok"] is True

    before = dict(executer.COMMANDS)
    rc = entry.main(
        ["--no-prefs", "--ijpath", str(ij_root), "--doctor", str(macro_file), "--json"],
        prog="fijera",
    )
    assert rc == 0
    assert executer.COMMANDS == before

    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["counts"] == {"supported": 6}
    msgs = [f["message"] for f in payload["files"][0]["findings"]]
    assert all(f["status"] == "supported" for f in payload["files"][0]["findings"])
    assert any("pyfiji.config" in m for m in msgs)
    assert any("plugins.config" in m for m in msgs)
    assert any("helper_macro.ijm" in m for m in msgs)
    assert any("batch_helper.ijm" in m for m in msgs)
    assert any("py_helper.py" in m for m in msgs)


def test_doctor_strict_exit_codes(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ij_root = _make_ij_tree(tmp_path / "ij")
    clean = tmp_path / "clean.ijm"
    clean.write_text('run("Invert");\n', encoding="utf-8")
    custom = tmp_path / "custom.ijm"
    custom.write_text('run("Run Custom Tool");\n', encoding="utf-8")

    assert entry.main(["--no-prefs", "--doctor", str(clean), "--strict"], prog="fijera") == 0
    capsys.readouterr()

    assert entry.main(["--no-prefs", "--doctor", str(custom)], prog="fijera") == 0
    capsys.readouterr()

    assert entry.main(["--no-prefs", "--doctor", str(custom), "--strict"], prog="fijera") == 1
    out = capsys.readouterr().out
    assert "UNKNOWN" in out

    assert (
        entry.main(
            ["--no-prefs", "--ijpath", str(ij_root), "--doctor", str(custom), "--strict"],
            prog="fijera",
        )
        == 0
    )
    capsys.readouterr()


def test_batch_macro_error_diagnostics_and_strict(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc_default = entry.main(["--no-prefs", "--batch", "--eval", "x = ;"], prog="fijera")
    assert rc_default == 0
    cap = capsys.readouterr()
    assert "fijera: Macro Error:" in cap.err
    assert "line 1" in cap.err
    err_msg = IJ.get_error_message()
    assert err_msg is not None and "line 1" in err_msg

    IJ.logs.clear()
    rc_strict = entry.main(
        ["--no-prefs", "--batch", "--strict", "--eval", "x = ;"], prog="fijera"
    )
    assert rc_strict == 1
    cap_strict = capsys.readouterr()
    assert "fijera: Macro Error:" in cap_strict.err
    assert "line 1" in cap_strict.err

    bad_file = tmp_path / "bad.ijm"
    bad_file.write_text("a = 1;\nb = ;\n", encoding="utf-8")
    IJ.logs.clear()
    rc_file = entry.main(["--no-prefs", "--batch", str(bad_file), "--strict"], prog="fijera")
    assert rc_file == 1
    cap_file = capsys.readouterr()
    assert "fijera: Macro Error:" in cap_file.err
    assert "line 2" in cap_file.err

    py_err = tmp_path / "boom.py"
    py_err.write_text('raise RuntimeError("script boom")\n', encoding="utf-8")
    with pytest.raises(RuntimeError, match="script boom"):
        entry.main(["--no-prefs", "--batch", str(py_err), "--strict"], prog="fijera")


def test_info_native_crash_log_theme_warning_and_validate_payload(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = importlib.util.spec_from_file_location("_rc_check", RELEASE_CHECK_PATH)
    assert spec is not None and spec.loader is not None
    rc_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc_mod)

    native_log = tmp_path / "crash-native.log"
    native_log.write_text("Fatal Python error: test\n", encoding="utf-8")
    monkeypatch.setenv("FIJERA_THEME", "neon-purple")

    info = entry.collect_info(ijpath=str(tmp_path), no_prefs=True)
    assert rc_mod.validate_info_payload(info, __version__) == []

    text = entry.format_info_text(info, brand="Fijera", prog="fijera")
    assert f"Native fault log: {native_log} ({native_log.stat().st_size} bytes)" in text
    assert "FIJERA_THEME='neon-purple'" in text

    native_log.unlink()
    monkeypatch.setenv("FIJERA_THEME", "dark")
    info_clean = entry.collect_info(ijpath=str(tmp_path), no_prefs=True)
    assert rc_mod.validate_info_payload(info_clean, __version__) == []
    text_clean = entry.format_info_text(info_clean, brand="Fijera", prog="fijera")
    assert f"Native fault log: {native_log} (none)" in text_clean
    assert "Theme warning:" not in text_clean


def test_format_inspect_text_renders_optional_series_compression_endianness() -> None:
    base_meta = {
        "path": "/tmp/sample.ome.tif",
        "format": "OME-TIFF",
        "shape": [2, 64, 64],
        "axes": "ZYX",
        "dtype": "uint16",
        "dims": {"x": 64, "y": 64, "z": 2, "c": 1, "t": 1},
        "voxel_size": {"x": 0.5, "y": 0.5, "z": 1.0, "t": None},
        "unit": "um",
        "channels": ["DAPI"],
        "pyramid_levels": 2,
    }
    plain = entry.format_inspect_text(base_meta)
    assert "Series:" not in plain
    assert "Compression:" not in plain
    assert "Endianness:" not in plain

    rich_meta = dict(
        base_meta,
        series_count=3,
        compression="lzw",
        endianness="little",
    )
    rich = entry.format_inspect_text(rich_meta)
    assert "Series: 3" in rich
    assert "Compression: lzw" in rich
    assert "Endianness: little" in rich


def test_zero_qt_subprocess_probe_doctor_batch_and_info(tmp_path: pathlib.Path) -> None:
    ij_root = _make_ij_tree(tmp_path / "ij")
    macro_file = tmp_path / "ok.ijm"
    macro_file.write_text('run("Run Custom Tool");\n', encoding="utf-8")

    probe = (
        "import io, os, sys\n"
        "from contextlib import redirect_stderr, redirect_stdout\n"
        "class BlockQt:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name == 'PySide6' or name.startswith('PySide6.'):\n"
        "            raise AssertionError(f'Unexpected PySide6 import: {name}')\n"
        "        return None\n"
        "sys.meta_path.insert(0, BlockQt())\n"
        "from pyfiji.ij1 import executer\n"
        "before = dict(executer.COMMANDS)\n"
        "from pyfiji.__main__ import main\n"
        "out, err = io.StringIO(), io.StringIO()\n"
        "with redirect_stdout(out), redirect_stderr(err):\n"
        f"    rc1 = main(['--no-prefs', '--ijpath', {str(ij_root)!r}, '--doctor', {str(macro_file)!r}, '--strict'], prog='fijera')\n"
        "    rc3 = main(['--no-prefs', '--info'], prog='fijera')\n"
        "assert rc1 == 0, (rc1, out.getvalue(), err.getvalue())\n"
        "assert rc3 == 0, (rc3, out.getvalue(), err.getvalue())\n"
        "assert 'FIJERA_THEME' in out.getvalue(), out.getvalue()\n"
        "assert executer.COMMANDS == before\n"
        "with redirect_stdout(out), redirect_stderr(err):\n"
        f"    rc2 = main(['--no-prefs', '--batch', '--strict', '--eval', 'x = ;'], prog='fijera')\n"
        "assert rc2 == 1, (rc2, out.getvalue(), err.getvalue())\n"
        "assert 'fijera: Macro Error:' in err.getvalue() and 'line 1' in err.getvalue(), err.getvalue()\n"
        "assert not [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
    )
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC_ROOT)
    env["PYTHONPATH"] = src_str if not existing else src_str + os.pathsep + existing
    env["FIJERA_CRASH_LOG"] = str(tmp_path / "crash.log")
    env["FIJERA_THEME"] = "invalid-mode"

    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
