"""Offline clause-coverage tests for `tools/native_filedialog.py` (`check_clauses` seam)."""
from __future__ import annotations

import pathlib
import sys
import types

import pytest

if sys.platform != "win32":
    pytest.skip("tools/native_filedialog.py binds Win32 user32", allow_module_level=True)

REPO = pathlib.Path(__file__).resolve().parent.parent
if str(REPO / "tools") not in sys.path:
    sys.path.insert(0, str(REPO / "tools"))

import native_filedialog as nf

from pyfiji.ij1 import prefs as real_prefs


def _write_tsv(path: pathlib.Path, header: tuple[str, ...] | list[str], rows: list[tuple[str, ...]]) -> pathlib.Path:
    lines = ["\t".join(header), *["\t".join(r) for r in rows]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _win32_rows() -> list[tuple[str, ...]]:
    return [
        ("ambient", "0", "SunAwtFrame", "ImageJ", "true", "0,0,625,116", "625x116", "", "0", "2", "ij.ImageJ", "control"),
        ("ambient", "1", nf.SHELL_CLASS, "Open", "true", "0,0,800,600", "800x600", nf.SHELL_VIEW, "1", "2", "java.awt.FileDialog", "native"),
    ]


def _env_rows() -> list[tuple[str, str]]:
    return [
        ("Prefs.useJFileChooser@t0", "false"),
        ("Prefs.useJFileChooser@t_after_3s_wait", "false"),
        ("Prefs.useJFileChooser@t_after_command", "false"),
        ("Prefs.useFileChooser@t0", "true"),
        ("JFILE_CHOOSER (1<<5) in the stored options", "false"),
        ("override would fire (all conjuncts)", "true"),
        ('Menus.getCommands().get("Open...")', 'ij.plugin.Commands("open")'),
        ("IJ_Prefs.txt prefs.options", "0"),
    ]


def _arm_rows() -> list[tuple[str, str, str, str]]:
    return [
        ("ambient", "false", "java.awt.FileDialog", "false"),
        ("forced-true", "true", "javax.swing.JDialog", "true"),
    ]


def _fake_prefs(
    *,
    jfile_bit_value: bool = False,
    use_in_options2: bool = True,
    jfile_in_options: bool = True,
) -> types.SimpleNamespace:
    jbit = real_prefs.JFILE_CHOOSER_BIT
    ubit = real_prefs.USE_FILE_CHOOSER_BIT
    return types.SimpleNamespace(
        JFILE_CHOOSER_BIT=jbit,
        USE_FILE_CHOOSER_BIT=ubit,
        OPTIONS_BITS=(jbit,) if jfile_in_options else (),
        OPTIONS2_BITS=(ubit,) if use_in_options2 else (),
        bit=lambda b: jfile_bit_value if b is jbit else False,
    )


def _valid_bundle(tmp_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    tsv = _write_tsv(tmp_path / "win32.tsv", nf.HEADER, _win32_rows())
    env_tsv = _write_tsv(tmp_path / "env.tsv", ("key", "value"), _env_rows())
    arm_tsv = _write_tsv(tmp_path / "arm.tsv", ("case", "useJFileChooser", "window_class", "multi_select"), _arm_rows())
    return tsv, env_tsv, arm_tsv


def test_live_committed_tables_clean_and_check_exits_zero(capsys) -> None:
    assert nf.findings() == []
    assert nf.check() == 0
    assert "pyfiji: prefs.bit(JFILE_CHOOSER)=" in capsys.readouterr().out


def test_synthetic_valid_bundle_has_zero_findings(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    assert nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs()) == []


def test_win32_missing_clause(tmp_path: pathlib.Path) -> None:
    _, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    issues = nf.findings(tsv=tmp_path / "absent.tsv", env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("win32-missing:")


def test_win32_header_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    _write_tsv(tsv, ("wrong", "header"), [("a", "b")])
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("win32-header:")


def test_win32_empty_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    _write_tsv(tsv, nf.HEADER, [])
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("win32-empty:")


def test_win32_dialogs_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    rows = [_win32_rows()[0]]  # control only, zero dialogs
    _write_tsv(tsv, nf.HEADER, rows)
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("win32-dialogs:")


def test_win32_control_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    rows = [_win32_rows()[1]]  # dialog only, missing 625x116 control
    _write_tsv(tsv, nf.HEADER, rows)
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("win32-control:")


def test_win32_forbidden_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    planted = "C:" + "\\Us" + "ers\\placeholder"
    rows = _win32_rows()
    rows[1] = (*rows[1][:3], planted, *rows[1][4:])
    _write_tsv(tsv, nf.HEADER, rows)
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("win32-forbidden:")


def test_env_missing_clause(tmp_path: pathlib.Path) -> None:
    tsv, _, arm_tsv = _valid_bundle(tmp_path)
    issues = nf.findings(tsv=tsv, env_tsv=tmp_path / "absent-env.tsv", arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("env-missing:")


def test_env_value_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    rows = [(k, "true" if k == "Prefs.useJFileChooser@t0" else v) for k, v in _env_rows()]
    _write_tsv(env_tsv, ("key", "value"), rows)
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("env-value:")


def test_arm_missing_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, _ = _valid_bundle(tmp_path)
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=tmp_path / "absent-arm.tsv", prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("arm-missing:")


def test_arm_case_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    _write_tsv(arm_tsv, ("case", "useJFileChooser", "window_class", "multi_select"), [_arm_rows()[1]])
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("arm-case:")


def test_arm_class_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    rows = [("ambient", "false", "javax.swing.JDialog", "false"), _arm_rows()[1]]
    _write_tsv(arm_tsv, ("case", "useJFileChooser", "window_class", "multi_select"), rows)
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("arm-class:")


def test_arm_multi_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    rows = [_arm_rows()[0], ("forced-true", "true", "javax.swing.JDialog", "false")]
    _write_tsv(arm_tsv, ("case", "useJFileChooser", "window_class", "multi_select"), rows)
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("arm-multi:")


def test_prefs_stored_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    rows = [
        (k, str(real_prefs.JFILE_CHOOSER_BIT.mask) if k == "IJ_Prefs.txt prefs.options" else v)
        for k, v in _env_rows()
    ]
    _write_tsv(env_tsv, ("key", "value"), rows)
    issues = nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert len(issues) == 1 and issues[0].startswith("prefs-stored:")


def test_prefs_bit_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    issues = nf.findings(
        tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs(jfile_bit_value=True)
    )
    assert len(issues) == 1 and issues[0].startswith("prefs-bit:")


def test_prefs_options2_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    issues = nf.findings(
        tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs(use_in_options2=False)
    )
    assert len(issues) == 1 and issues[0].startswith("prefs-options2:")


def test_prefs_options_clause(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    issues = nf.findings(
        tsv=tsv, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs(jfile_in_options=False)
    )
    assert len(issues) == 1 and issues[0].startswith("prefs-options:")


def test_blank_and_partial_tsvs_never_raise(tmp_path: pathlib.Path) -> None:
    tsv, env_tsv, arm_tsv = _valid_bundle(tmp_path)
    blank = tmp_path / "blank.tsv"
    blank.write_text("\n\n", encoding="utf-8")
    assert any(i.startswith("win32-missing:") for i in nf.findings(tsv=blank, env_tsv=env_tsv, arm_tsv=arm_tsv, prefs_mod=_fake_prefs()))
    assert any(i.startswith("env-missing:") for i in nf.findings(tsv=tsv, env_tsv=blank, arm_tsv=arm_tsv, prefs_mod=_fake_prefs()))
    assert any(i.startswith("arm-missing:") for i in nf.findings(tsv=tsv, env_tsv=env_tsv, arm_tsv=blank, prefs_mod=_fake_prefs()))

    # Truncated short rows and non-integer prefs.options report findings instead of KeyError/ValueError.
    short_env = _write_tsv(tmp_path / "short-env.tsv", ("key", "value"), [("IJ_Prefs.txt prefs.options", "not-an-int"), ("only-key",)])
    issues = nf.findings(tsv=tsv, env_tsv=short_env, arm_tsv=arm_tsv, prefs_mod=_fake_prefs())
    assert any(i.startswith("env-value:") for i in issues)
    assert any(i.startswith("prefs-stored:") for i in issues)
