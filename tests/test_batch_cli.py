"""Tests for Layer-B headless folder batch runner (`pyfiji.ext.batch` and `--batch-folder`).

Verifies deterministic file discovery, headless macro/eval/script/command execution
across TIFF, OME-TIFF, and `.npy` inputs (including `virtual=True` and `out_dir`),
session-state isolation, error handling (`continue_on_error` vs `--fail-fast`),
JSON/human CLI output, exit codes, and strict display-free guarantees (zero `PySide6`
imports).
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest
import tifffile

from pyfiji import __main__ as entry
from pyfiji import api
from pyfiji.ext import batch
from pyfiji.ij1 import analyzer, imagej, macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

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


@pytest.fixture(autouse=True)
def _clean_batch_state():
    saved_log_listener = IJ.log_listener
    saved_batch_mode = macro.batch_mode
    saved_exit = imagej.exit_when_quitting
    IJ.log_listener = None
    macro.batch_mode = False
    imagej.exit_when_quitting = False
    WindowManager.reset()
    analyzer.set_results_table(None)
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    try:
        yield
    finally:
        IJ.log_listener = saved_log_listener
        macro.batch_mode = saved_batch_mode
        imagej.exit_when_quitting = saved_exit
        WindowManager.reset()
        analyzer.set_results_table(None)
        IJ.logs.clear()
        IJ.get_error_message()
        macro.reset_abort()


def _write_sample_tiff(path: pathlib.Path, arr: np.ndarray) -> pathlib.Path:
    tifffile.imwrite(str(path), arr, photometric="minisblack")
    return path


def _write_sample_ome_tiff(path: pathlib.Path, arr: np.ndarray) -> pathlib.Path:
    imp = api.from_numpy(arr, title=path.name)
    api.set_calibration(imp, pixel_width=0.25, pixel_height=0.25, unit="um")
    return api.save_ome_tiff(imp, path)


def _populate_mixed_folder(root: pathlib.Path) -> dict[str, pathlib.Path]:
    root.mkdir(parents=True, exist_ok=True)
    sub = root / "nested"
    sub.mkdir(exist_ok=True)
    hidden_dir = root / ".hidden_cache"
    hidden_dir.mkdir(exist_ok=True)

    b_tif = _write_sample_tiff(root / "b_img.tif", np.full((8, 10), 10, dtype=np.uint8))
    a_ome = _write_sample_ome_tiff(root / "a_stack.ome.tif", np.arange(2 * 6 * 8, dtype=np.uint16).reshape(2, 6, 8))
    c_npy = root / "c_arr.npy"
    np.save(str(c_npy), np.full((5, 7), 3, dtype=np.uint8))
    sub_tif = _write_sample_tiff(sub / "z_nested.tiff", np.full((4, 4), 42, dtype=np.uint8))

    # Hidden / temporary files that must always be skipped.
    _write_sample_tiff(root / ".DS_Store.tif", np.zeros((2, 2), dtype=np.uint8))
    _write_sample_tiff(root / "._appledouble.tif", np.zeros((2, 2), dtype=np.uint8))
    _write_sample_tiff(root / "~$locked.tif", np.zeros((2, 2), dtype=np.uint8))
    _write_sample_tiff(root / "backup.tif~", np.zeros((2, 2), dtype=np.uint8))
    (root / "partial.tif.tmp").write_bytes(b"tmp")
    _write_sample_tiff(hidden_dir / "ignored.tif", np.zeros((2, 2), dtype=np.uint8))
    (root / "notes.txt").write_text("ignore", encoding="utf-8")

    return {
        "a_ome": a_ome,
        "b_tif": b_tif,
        "c_npy": c_npy,
        "sub_tif": sub_tif,
    }


def test_discover_files_globs_dedup_recursive_and_hidden_filtering(tmp_path):
    files = _populate_mixed_folder(tmp_path / "inputs")
    input_dir = tmp_path / "inputs"

    # Non-recursive default *.tif* finds only top-level visible TIFF / OME-TIFF in sorted order.
    found_tif = batch.discover_files(input_dir)
    assert found_tif == [files["a_ome"], files["b_tif"]]

    # Comma-separated overlapping globs deduplicate and sort deterministically.
    found_multi = batch.discover_files(input_dir, pattern="*.npy, *.tif, *.ome.tif, *.tif*")
    assert found_multi == [files["a_ome"], files["b_tif"], files["c_npy"]]

    # Recursive traversal descends into normal subdirectories while skipping .hidden_cache.
    found_rec = batch.discover_files(input_dir, pattern="*.tif*,*.npy", recursive=True)
    assert found_rec == [files["a_ome"], files["b_tif"], files["c_npy"], files["sub_tif"]]


def test_discover_files_rejects_missing_or_non_directory(tmp_path):
    with pytest.raises(FileNotFoundError):
        batch.discover_files(tmp_path / "does_not_exist")

    plain_file = tmp_path / "single.tif"
    _write_sample_tiff(plain_file, np.zeros((4, 4), dtype=np.uint8))
    with pytest.raises(NotADirectoryError):
        batch.discover_files(plain_file)


def test_run_batch_folder_eval_across_tiff_ometiff_and_npy(tmp_path):
    in_dir = tmp_path / "mixed"
    out_dir = tmp_path / "out"
    files = _populate_mixed_folder(in_dir)

    eval_code = (
        'run("Invert");\n'
        'setResult("W", 0, getWidth());\n'
        'setResult("H", 0, getHeight());\n'
        'print("title=" + getTitle() + " arg=" + getArgument());\n'
    )
    summary = batch.run_batch_folder(
        in_dir,
        eval_code=eval_code,
        pattern="*.tif*,*.npy",
        out_dir=out_dir,
        write_summary=True,
    )

    assert summary["total"] == 3
    assert summary["succeeded"] == 3
    assert summary["failed"] == 0
    assert out_dir.is_dir()
    assert (out_dir / "batch_summary.json").is_file()

    # JSON serializable cleanly.
    roundtrip = json.loads(json.dumps(summary))
    assert roundtrip["succeeded"] == 3

    entries = summary["files"]
    assert [pathlib.Path(e["path"]) for e in entries] == [
        files["a_ome"],
        files["b_tif"],
        files["c_npy"],
    ]
    assert [e["shape"] for e in entries] == [
        [1, 2, 1, 6, 8],
        [1, 1, 1, 8, 10],
        [1, 1, 1, 5, 7],
    ]
    for entry_row in entries:
        assert entry_row["status"] == "ok"
        assert entry_row["error"] is None
        assert entry_row["results_rows"] == 1
        assert entry_row["elapsed_ms"] >= 0.0
        assert any("input=" in line and "output=" in line for line in entry_row["logs"])

    # Clean state restored after run_batch_folder.
    assert WindowManager.get_image_count() == 0
    assert analyzer.get_counter() == 0
    assert IJ.logs == []
    assert macro.batch_mode is False


def test_run_batch_folder_ijm_macro_and_out_dir_outputs(tmp_path):
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "processed"
    in_dir.mkdir()
    _write_sample_tiff(in_dir / "img1.tif", np.full((6, 6), 20, dtype=np.uint8))
    _write_sample_tiff(in_dir / "img2.tif", np.full((6, 6), 40, dtype=np.uint8))

    ijm = tmp_path / "invert_save.ijm"
    ijm.write_text(
        'run("Invert");\n'
        'saveAs("Tiff", "' + out_dir.as_posix() + '/" + getTitle());\n'
        'print("saved:" + getTitle());\n',
        encoding="utf-8",
    )

    summary = batch.run_batch_folder(in_dir, macro_path=ijm, out_dir=out_dir)
    assert summary["total"] == 2
    assert summary["succeeded"] == 2
    assert summary["failed"] == 0

    for name, expected_val in (("img1.tif", 235), ("img2.tif", 215)):
        saved = out_dir / name
        assert saved.is_file()
        reopened = api.open_image(saved)
        assert int(api.to_numpy(reopened)[0, 0]) == expected_val


def test_run_batch_folder_python_script_receives_globals_and_env(tmp_path):
    in_dir = tmp_path / "py_in"
    out_dir = tmp_path / "py_out"
    in_dir.mkdir()
    _write_sample_tiff(in_dir / "sample.tif", np.full((3, 4, 5), 11, dtype=np.uint16))

    py_script = tmp_path / "proc.py"
    py_script.write_text(
        "import os, pathlib\n"
        "assert imp is api.active_image()\n"
        "assert isinstance(input_path, pathlib.Path)\n"
        "assert isinstance(output_dir, pathlib.Path)\n"
        "assert os.environ['PYFIJI_INPUT_FILE'] == str(input_path)\n"
        "assert os.environ['PYFIJI_OUTPUT_DIR'] == str(output_dir)\n"
        "arr = api.to_numpy(imp) * 2\n"
        "out_imp = api.from_numpy(arr, title='out_' + imp.title)\n"
        "api.save_ome_tiff(out_imp, output_dir / (input_path.stem + '.ome.tif'))\n"
        "IJ.log('py-done:' + input_path.name)\n",
        encoding="utf-8",
    )

    summary = batch.run_batch_folder(in_dir, script_path=py_script, out_dir=out_dir)
    assert summary["total"] == 1
    assert summary["succeeded"] == 1
    assert summary["failed"] == 0
    assert summary["files"][0]["logs"] == ["py-done:sample.tif"]
    assert "PYFIJI_INPUT_FILE" not in os.environ
    assert "PYFIJI_OUTPUT_DIR" not in os.environ

    out_ome = out_dir / "sample.ome.tif"
    assert out_ome.is_file()
    reopened = api.open_image(out_ome)
    assert np.all(api.to_numpy(reopened) == 22)


def test_run_batch_folder_virtual_stack_closes_handles_cleanly(tmp_path):
    in_dir = tmp_path / "virt"
    in_dir.mkdir()
    t1 = _write_sample_tiff(in_dir / "stack1.tif", np.arange(3 * 4 * 5, dtype=np.uint16).reshape(3, 4, 5))
    t2 = _write_sample_ome_tiff(in_dir / "stack2.ome.tif", np.ones((2, 4, 5), dtype=np.uint8))

    py_script = tmp_path / "check_virt.py"
    py_script.write_text(
        "assert imp.is_virtual() is True\n"
        "IJ.log(f'slices={imp.stack_size()}')\n",
        encoding="utf-8",
    )

    summary = batch.run_batch_folder(in_dir, script_path=py_script, virtual=True)
    assert summary["total"] == 2
    assert summary["succeeded"] == 2
    assert summary["failed"] == 0
    assert summary["files"][0]["logs"] == ["slices=3"]
    assert summary["files"][1]["logs"] == ["slices=2"]

    # On Windows, unlinking confirms VirtualImagePlus.close() released all TiffFile handles.
    t1.unlink()
    t2.unlink()
    assert not t1.exists()
    assert not t2.exists()


def test_run_batch_folder_continue_on_error_vs_fail_fast(tmp_path):
    in_dir = tmp_path / "err_in"
    in_dir.mkdir()
    _write_sample_tiff(in_dir / "01_good.tif", np.zeros((4, 4), dtype=np.uint8))
    (in_dir / "02_bad.tif").write_bytes(b"not a valid tiff")
    _write_sample_tiff(in_dir / "03_good.tif", np.ones((4, 4), dtype=np.uint8))

    cont = batch.run_batch_folder(
        in_dir,
        eval_code='run("Invert");',
        continue_on_error=True,
    )
    assert cont["total"] == 3
    assert cont["succeeded"] == 2
    assert cont["failed"] == 1
    assert [e["status"] for e in cont["files"]] == ["ok", "error", "ok"]
    assert cont["files"][1]["error"]

    fast = batch.run_batch_folder(
        in_dir,
        eval_code='run("Invert");',
        continue_on_error=False,
    )
    assert fast["total"] == 3
    assert fast["succeeded"] == 1
    assert fast["failed"] == 1
    assert [e["status"] for e in fast["files"]] == ["ok", "error"]


def test_cli_help_and_flag_validation(capsys):
    with pytest.raises(SystemExit) as exc_help:
        entry.main(["--help"])
    assert exc_help.value.code == 0
    help_out = capsys.readouterr().out
    for flag in ("--batch-folder", "--pattern", "--recursive", "--out-dir", "--virtual", "--fail-fast"):
        assert flag in help_out

    with pytest.raises(SystemExit) as exc_missing_action:
        entry.main(["--no-prefs", "--batch-folder", "."])
    assert exc_missing_action.value.code == 2
    assert "--batch-folder requires --macro, --eval, or --run" in capsys.readouterr().err

    with pytest.raises(SystemExit) as exc_conflict:
        entry.main(["--no-prefs", "--batch", "--batch-folder", ".", "--eval", "print(1);"])
    assert exc_conflict.value.code == 2
    assert "--batch-folder cannot be combined with --batch" in capsys.readouterr().err


def test_cli_subprocess_batch_folder_json_exit_codes_and_zero_pyside6(tmp_path):
    in_dir = tmp_path / "cli_in"
    out_dir = tmp_path / "cli_out"
    files = _populate_mixed_folder(in_dir)

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyfiji",
            "--no-prefs",
            "--batch-folder",
            str(in_dir),
            "--pattern",
            "*.tif*,*.npy",
            "--recursive",
            "--out-dir",
            str(out_dir),
            "--eval",
            'run("Invert"); print("ok:" + getTitle());',
            "--json",
        ],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["total"] == 4
    assert payload["succeeded"] == 4
    assert payload["failed"] == 0
    assert [pathlib.Path(f["path"]) for f in payload["files"]] == [
        files["a_ome"],
        files["b_tif"],
        files["c_npy"],
        files["sub_tif"],
    ]

    # Human-readable table output + --run mode.
    table_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyfiji",
            "--no-prefs",
            "--batch-folder",
            str(in_dir),
            "--run",
            "Invert",
        ],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert table_proc.returncode == 0, table_proc.stderr
    assert "Summary: total=2 succeeded=2 failed=0" in table_proc.stdout
    assert "a_stack.ome.tif" in table_proc.stdout

    # --macro with a .py script and --virtual flag via CLI.
    cli_py = tmp_path / "cli_script.py"
    cli_py.write_text(
        "assert imp.is_virtual() is True\n"
        "IJ.log('cli-py:' + input_path.name)\n",
        encoding="utf-8",
    )
    py_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyfiji",
            "--no-prefs",
            "--batch-folder",
            str(in_dir),
            "--virtual",
            "--macro",
            str(cli_py),
            "--json",
        ],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert py_proc.returncode == 0, py_proc.stderr
    py_payload = json.loads(py_proc.stdout)
    assert py_payload["succeeded"] == 2
    assert py_payload["files"][0]["logs"] == ["cli-py:a_stack.ome.tif"]

    # Failing file returns exit code 1 and still emits valid JSON when --json is passed.
    (in_dir / "zz_corrupt.tif").write_bytes(b"corrupt")
    fail_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyfiji",
            "--no-prefs",
            "--batch-folder",
            str(in_dir),
            "--eval",
            'run("Invert");',
            "--fail-fast",
            "--json",
        ],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert fail_proc.returncode == 1
    fail_payload = json.loads(fail_proc.stdout)
    assert fail_payload["failed"] == 1

    # Missing input_dir exits with code 1.
    missing_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pyfiji",
            "--no-prefs",
            "--batch-folder",
            str(tmp_path / "no_such_dir"),
            "--eval",
            "print(1);",
        ],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert missing_proc.returncode == 1
    assert "does not exist" in missing_proc.stderr

    # Zero PySide6 imports in both `pyfiji.ext.batch` and `--batch-folder` CLI execution.
    probe = (
        "import sys\n"
        "import pyfiji.ext.batch\n"
        "from pyfiji.__main__ import main\n"
        f"rc = main(['--no-prefs', '--batch-folder', {str(in_dir)!r}, '--pattern', '*.npy', '--eval', 'print(getTitle());', '--json'])\n"
        "assert rc == 0, rc\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    qt_proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert qt_proc.returncode == 0, f"stderr={qt_proc.stderr!r} stdout={qt_proc.stdout!r}"
