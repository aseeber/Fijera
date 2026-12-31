"""Tests for Layer-B headless folder batch runner (`pyfiji.ext.batch` and `--batch-folder`).

Verifies deterministic file discovery, headless macro/eval/script/command execution
across TIFF, OME-TIFF, and `.npy` inputs (including `virtual=True` and `out_dir`),
session-state isolation, error handling (`continue_on_error` vs `--fail-fast`),
JSON/human CLI output, exit codes, and strict display-free guarantees (zero `PySide6`
imports).
"""
from __future__ import annotations

import csv
import json
import os
import pathlib
import subprocess
import sys
from concurrent.futures import Future, ThreadPoolExecutor

import numpy as np
import pytest
import tifffile

from pyfiji import __main__ as entry, api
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


def _run_cli_concurrently(
    argvs: list[list[str]], timeouts: list[int]
) -> list[subprocess.CompletedProcess[str]]:
    """Run independent CLI subprocesses at once, each with its own env snapshot."""
    with ThreadPoolExecutor(max_workers=min(4, len(argvs))) as pool:
        futures = [
            pool.submit(
                subprocess.run,
                argv,
                cwd=str(REPO_ROOT),
                env=_worktree_env(),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            for argv, timeout in zip(argvs, timeouts, strict=True)
        ]
        return [f.result() for f in futures]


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

    cli_py = tmp_path / "cli_script.py"
    cli_py.write_text(
        "assert imp.is_virtual() is True\n"
        "IJ.log('cli-py:' + input_path.name)\n",
        encoding="utf-8",
    )
    probe = (
        "import sys\n"
        "import pyfiji.ext.batch\n"
        "from pyfiji.__main__ import main\n"
        f"rc = main(['--no-prefs', '--batch-folder', {str(in_dir)!r}, '--pattern', '*.npy', '--eval', 'print(getTitle());', '--json'])\n"
        "assert rc == 0, rc\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    # These five CLI runs only read in_dir (or write a separate out_dir): run them concurrently.
    proc, table_proc, py_proc, missing_proc, qt_proc = _run_cli_concurrently(
        [
            [
                sys.executable, "-m", "pyfiji", "--no-prefs",
                "--batch-folder", str(in_dir),
                "--pattern", "*.tif*,*.npy",
                "--recursive",
                "--out-dir", str(out_dir),
                "--eval", 'run("Invert"); print("ok:" + getTitle());',
                "--json",
            ],
            # Human-readable table output + --run mode.
            [
                sys.executable, "-m", "pyfiji", "--no-prefs",
                "--batch-folder", str(in_dir),
                "--run", "Invert",
            ],
            # --macro with a .py script and --virtual flag via CLI.
            [
                sys.executable, "-m", "pyfiji", "--no-prefs",
                "--batch-folder", str(in_dir),
                "--virtual",
                "--macro", str(cli_py),
                "--json",
            ],
            # Missing input_dir exits with code 1.
            [
                sys.executable, "-m", "pyfiji", "--no-prefs",
                "--batch-folder", str(tmp_path / "no_such_dir"),
                "--eval", "print(1);",
            ],
            # Zero PySide6 imports in both `pyfiji.ext.batch` and `--batch-folder` CLI execution.
            [sys.executable, "-c", probe],
        ],
        [60, 60, 60, 30, 60],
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

    assert table_proc.returncode == 0, table_proc.stderr
    assert "Summary: total=2 succeeded=2 failed=0" in table_proc.stdout
    assert "a_stack.ome.tif" in table_proc.stdout

    assert py_proc.returncode == 0, py_proc.stderr
    py_payload = json.loads(py_proc.stdout)
    assert py_payload["succeeded"] == 2
    assert py_payload["files"][0]["logs"] == ["cli-py:a_stack.ome.tif"]

    # Failing file returns exit code 1 and still emits valid JSON when --json is passed.
    (in_dir / "zz_corrupt.tif").write_bytes(b"corrupt")
    (fail_proc,) = _run_cli_concurrently(
        [
            [
                sys.executable, "-m", "pyfiji", "--no-prefs",
                "--batch-folder", str(in_dir),
                "--eval", 'run("Invert");',
                "--fail-fast",
                "--json",
            ]
        ],
        [60],
    )
    assert fail_proc.returncode == 1
    fail_payload = json.loads(fail_proc.stdout)
    assert fail_payload["failed"] == 1

    # Missing input_dir exits with code 1.
    assert missing_proc.returncode == 1
    assert "does not exist" in missing_proc.stderr

    # Zero PySide6 imports in both `pyfiji.ext.batch` and `--batch-folder` CLI execution.
    assert qt_proc.returncode == 0, f"stderr={qt_proc.stderr!r} stdout={qt_proc.stdout!r}"


# ---------------------------------------------------------------------------
# Batch safety: planning collisions, resume completeness, export verification
# ---------------------------------------------------------------------------
def _two_tifs(in_dir: pathlib.Path, names: tuple[str, ...]) -> None:
    in_dir.mkdir(parents=True, exist_ok=True)
    for idx, name in enumerate(names):
        _write_sample_tiff(in_dir / name, np.full((6, 6), 10 + idx, dtype=np.uint8))


def _read_rows(path):
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _measure_twice(imp):
    return [{"value": int(api.to_numpy(imp)[0, 0])}, {"value": 42}]


@pytest.mark.parametrize("workers", [1, 2])
def test_full_resume_preserves_all_csv_rows(tmp_path, workers):
    in_dir = tmp_path / "in"
    _two_tifs(in_dir, ("a.tif", "b.tif"))
    csv_path = tmp_path / "measurements.csv"
    kwargs = dict(
        out_dir=tmp_path / "out", output_format="tiff",
        results_csv_path=str(csv_path), fn=_measure_twice,
    )
    assert batch.run_batch_folder(in_dir, **kwargs)["succeeded"] == 2
    before = csv_path.read_bytes()
    assert len(_read_rows(csv_path)) == 4

    resumed = batch.run_batch_folder(in_dir, resume=True, workers=workers, **kwargs)
    assert resumed["skipped"] == 2
    assert csv_path.read_bytes() == before


def test_partial_resume_replaces_zero_row_success_and_keeps_failures_and_unmatched(tmp_path):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif", "b.tif", "d.tif", "other.tif"))
    csv_path = tmp_path / "measurements.csv"
    kwargs = dict(out_dir=out_dir, output_format="tiff", results_csv_path=csv_path)
    batch.run_batch_folder(in_dir, fn=_measure_twice, **kwargs)
    (out_dir / "b.tif").unlink()
    (out_dir / "d.tif").unlink()
    (in_dir / "other.tif").unlink()
    _two_tifs(in_dir, ("c.tif",))

    def measure(imp, path):
        if path.name == "d.tif":
            raise RuntimeError("measurement failed")
        return [] if path.name == "b.tif" else {"new": "line 1,\nline 2"}

    summary = batch.run_batch_folder(in_dir, resume=True, fn=measure, **kwargs)
    assert [e["status"] for e in summary["files"]] == ["skipped", "ok", "ok", "error"]
    rows = _read_rows(csv_path)
    assert [(r["file"], r["value"]) for r in rows] == [
        ("a.tif", "10"), ("a.tif", "42"), ("c.tif", ""),
        ("d.tif", "12"), ("d.tif", "42"), ("other.tif", "13"), ("other.tif", "42"),
    ]
    assert rows[2]["new"] == "line 1,\nline 2"


def test_resume_removing_last_row_keeps_original_columns(tmp_path):
    in_dir = tmp_path / "in"
    _two_tifs(in_dir, ("a.tif",))
    csv_path = tmp_path / "measurements.csv"
    header = b"file,rel_path,row_index,Label,Mean\n"
    csv_path.write_bytes(header + b"a.tif,a.tif,0,cell,10\n")
    summary = batch.run_batch_folder(
        in_dir, out_dir=tmp_path / "out", output_format="tiff",
        resume=True, results_csv_path=csv_path,
    )
    assert summary["succeeded"] == 1
    assert csv_path.read_bytes() == header


def test_resume_csv_distinguishes_duplicate_basenames_and_normalizes_separators(tmp_path):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    for directory in ("dir1", "dir2"):
        _two_tifs(in_dir / directory, ("a.tif",))
    _two_tifs(out_dir / "dir1", ("a.tif",))
    csv_path = tmp_path / "measurements.csv"
    csv_path.write_text(
        "file,rel_path,row_index,value\na.tif,dir1/a.tif,0,001\na.tif,dir2\\a.tif,0,002\n",
        encoding="utf-8",
    )
    summary = batch.run_batch_folder(
        in_dir, out_dir=out_dir, recursive=True, resume=True, output_format="tiff",
        results_csv_path=csv_path, fn=lambda imp: {"value": 3},
    )
    assert summary["skipped"] == summary["succeeded"] == 1
    assert [(r["rel_path"], r["value"]) for r in _read_rows(csv_path)] == [
        ("dir1/a.tif", "001"), ("dir2/a.tif", "3"),
    ]


def _two_scenes(in_dir):
    in_dir.mkdir()
    with tifffile.TiffWriter(in_dir / "multi.ome.tif", ome=True) as tw:
        for name, value in (("left", 11), ("right", 22)):
            tw.write(np.full((8, 8), value, dtype=np.uint8), metadata={"Name": name})


def test_resume_csv_replaces_only_the_rerun_scene(tmp_path):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_scenes(in_dir)
    csv_path = tmp_path / "scenes.csv"
    kwargs = dict(out_dir=out_dir, output_format="tiff", all_scenes=True, results_csv_path=csv_path)
    assert batch.run_batch_folder(in_dir, fn=_measure_twice, **kwargs)["succeeded"] == 2
    (out_dir / "multi_scene0.tif").unlink()
    result = batch.run_batch_folder(in_dir, fn=lambda imp: {"value": 77}, resume=True, **kwargs)
    assert [e["status"] for e in result["files"]] == ["ok", "skipped"]
    assert [(r["scene"], r["value"]) for r in _read_rows(csv_path)] == [
        ("0", "77"), ("1", "22"), ("1", "42"),
    ]


@pytest.mark.parametrize("source", ["macro", "mapping", "list"])
def test_user_measurements_cannot_change_batch_identity(tmp_path, source):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_scenes(in_dir)
    csv_path = tmp_path / "results.csv"
    values = {
        "scene": "1", "scene_name": "alias", "rel_path": "other.tif", "file": "other",
        "row_index": "wrong", "result_scene": "already used",
    }
    if source == "macro":
        action = {"eval_code": "".join(f'setResult("{k}", 0, "{v}");' for k, v in values.items())}
    else:
        action = {"fn": lambda imp: values if source == "mapping" else [values]}
    kwargs = dict(out_dir=out_dir, output_format="tiff", results_csv_path=csv_path, all_scenes=True)
    first = batch.run_batch_folder(in_dir, **kwargs, **action)
    assert first["succeeded"] == 2
    rows = _read_rows(csv_path)
    assert [(row["scene"], row["scene_name"]) for row in rows] == [("0", "left"), ("1", "right")]
    for row in rows:
        assert row["file"] == row["rel_path"] == "multi.ome.tif"
        assert row["row_index"] == "0"
        assert row["result_scene"] == "already used"
        assert row["result_result_scene"] == "1"
        for key in ("file", "rel_path", "row_index", "scene_name"):
            assert row[f"result_{key}"] == values[key]

    (out_dir / "multi_scene0.tif").unlink()
    resumed = batch.run_batch_folder(in_dir, resume=True, fn=lambda imp: {"new": 99}, **kwargs)
    assert [entry["status"] for entry in resumed["files"]] == ["ok", "skipped"]
    assert [(row["scene"], row["new"], row["result_file"]) for row in _read_rows(csv_path)] == [
        ("0", "99", ""), ("1", "", "other"),
    ]


@pytest.mark.parametrize("with_csv", [False, True])
def test_single_scene_resume_requires_matching_scene(tmp_path, capsys, with_csv):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_scenes(in_dir)
    csv_path = tmp_path / "scenes.csv"
    args = [
        "--no-prefs", "--batch-folder", str(in_dir), "--out-dir", str(out_dir),
        "--output-format", "tiff", "--json",
    ]
    if with_csv:
        args.extend(["--results-csv", str(csv_path), "--eval", 'setResult("value", 0, getPixel(0, 0));'])

    def run(scene, *flags):
        assert entry.main([*args, "--scene", str(scene), *flags]) == 0
        return json.loads(capsys.readouterr().out)

    assert run(0)["succeeded"] == 1
    assert int(tifffile.imread(out_dir / "multi.tif")[0, 0]) == 11
    assert run(0, "--resume")["skipped"] == 1
    assert run(1, "--dry-run", "--resume")["planned"] == 1
    assert run(1, "--resume")["succeeded"] == 1
    assert int(tifffile.imread(out_dir / "multi.tif")[0, 0]) == 22
    assert run(1, "--resume")["skipped"] == 1
    if with_csv:
        assert [(r["scene"], r["value"]) for r in _read_rows(csv_path)] == [
            ("1", "22.0"), ("0", "11.0"),
        ]


def test_skipped_csv_round_trips_lone_carriage_return(tmp_path):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    _two_tifs(out_dir, ("a.tif",))
    csv_path = tmp_path / "results.csv"
    before = b'file,rel_path,row_index,Label\na.tif,a.tif,0,"abc\rdef"\n'
    csv_path.write_bytes(before)
    for _ in range(2):
        summary = batch.run_batch_folder(
            in_dir, out_dir=out_dir, output_format="tiff", results_csv_path=csv_path, resume=True,
        )
        assert summary["skipped"] == 1
        assert csv_path.read_bytes() == before
        assert _read_rows(csv_path)[0]["Label"] == "abc\rdef"


@pytest.mark.parametrize(("workers", "fmt"), [(1, "tiff"), (2, "tiff"), (1, "ome-zarr")])
def test_csv_publication_failure_forces_resume_of_updated_image(tmp_path, monkeypatch, workers, fmt):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif", "b.tif"))
    csv_path = tmp_path / "results.csv"
    kwargs = dict(out_dir=out_dir, output_format=fmt, results_csv_path=csv_path, fn=_measure_twice)
    assert batch.run_batch_folder(in_dir, **kwargs)["succeeded"] == 2
    old = csv_path.read_bytes()
    _write_sample_tiff(in_dir / "b.tif", np.full((6, 6), 75, dtype=np.uint8))
    target = out_dir / ("b.tif" if fmt == "tiff" else "b.ome.zarr")
    if fmt == "tiff":
        target.unlink()
    else:
        (target / ".zgroup").unlink()
    real_replace = os.replace

    def fail_csv(src, dst):
        if dst == csv_path:
            raise OSError("CSV publication failed")
        real_replace(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", fail_csv)
        with pytest.raises(OSError, match="CSV publication failed"):
            batch.run_batch_folder(in_dir, resume=True, **kwargs)
    assert csv_path.read_bytes() == old
    with api.open_image(target) as updated:
        assert int(api.to_numpy(updated)[0, 0]) == 75
    dry = batch.run_batch_folder(in_dir, resume=True, dry_run=True, **kwargs)
    assert [e["status"] for e in dry["files"]] == ["skipped", "planned"]
    retry = batch.run_batch_folder(in_dir, resume=True, workers=workers, **kwargs)
    assert [e["status"] for e in retry["files"]] == ["skipped", "ok"]
    assert [r["value"] for r in _read_rows(csv_path)] == ["10", "42", "75", "42"]
    assert batch.run_batch_folder(in_dir, resume=True, **kwargs)["skipped"] == 2


def test_resume_checks_measurements_including_zero_row_commits(tmp_path):
    in_dir = tmp_path / "in"
    _two_tifs(in_dir, ("a.tif",))
    csv_path = tmp_path / "results.csv"
    kwargs = dict(out_dir=tmp_path / "out", output_format="tiff", results_csv_path=csv_path)
    assert batch.run_batch_folder(in_dir, fn=_measure_twice, **kwargs)["succeeded"] == 1
    csv_path.write_bytes(csv_path.read_bytes().replace(b",42", b",00"))
    assert batch.run_batch_folder(in_dir, resume=True, **kwargs)["succeeded"] == 1
    assert not _read_rows(csv_path)
    assert batch.run_batch_folder(in_dir, resume=True, **kwargs)["skipped"] == 1
    csv_path.unlink()
    assert batch.run_batch_folder(in_dir, resume=True, **kwargs)["succeeded"] == 1


def test_image_only_export_does_not_commit_stale_csv_on_resume(tmp_path):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    in_dir.mkdir()
    source = _write_sample_tiff(in_dir / "a.tif", np.full((6, 6), 11, dtype=np.uint8))
    csv_path = tmp_path / "results.csv"
    measure = dict(results_csv_path=csv_path, fn=_measure_twice)
    export = dict(out_dir=out_dir, output_format="tiff")
    assert batch.run_batch_folder(in_dir, **measure)["succeeded"] == 1
    assert _read_rows(csv_path)[0]["value"] == "11"
    _write_sample_tiff(source, np.full((6, 6), 55, dtype=np.uint8))
    assert batch.run_batch_folder(in_dir, **export)["succeeded"] == 1
    image = out_dir / "a.tif"
    assert tifffile.imread(image)[0, 0] == 55
    # Even a later touch of the stale CSV cannot establish a commit.
    csv_path.touch()
    state = out_dir / ".fijera-batch-state.json"
    assert json.loads(state.read_text(encoding="utf-8"))["outputs"]["a.tif"]["results_committed"] is False
    assert batch.run_batch_folder(in_dir, resume=True, **measure, **export)["succeeded"] == 1
    assert _read_rows(csv_path)[0]["value"] == "55"
    assert json.loads(state.read_text(encoding="utf-8"))["outputs"]["a.tif"]["results_committed"] is True
    assert batch.run_batch_folder(in_dir, resume=True, **export)["skipped"] == 1
    assert batch.run_batch_folder(in_dir, resume=True, **measure, **export)["skipped"] == 1
    other = tmp_path / "other.csv"
    other.write_bytes(csv_path.read_bytes())
    retry = batch.run_batch_folder(in_dir, resume=True, results_csv_path=other, fn=_measure_twice, **export)
    assert retry["succeeded"] == 1


def test_resume_reruns_legacy_image_newer_than_csv(tmp_path):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    _two_tifs(out_dir, ("a.tif",))
    csv_path = tmp_path / "results.csv"
    csv_path.write_bytes(b"file,rel_path,row_index,value\na.tif,a.tif,0,11\n")
    os.utime(csv_path, (1_000_000_000, 1_000_000_000))
    summary = batch.run_batch_folder(
        in_dir, resume=True, out_dir=out_dir, output_format="tiff",
        fn=_measure_twice, results_csv_path=csv_path,
    )
    assert summary["succeeded"] == 1
    assert _read_rows(csv_path)[0]["value"] == "10"


@pytest.mark.parametrize("fail_csv", [False, True])
def test_parallel_fail_fast_collects_already_committed_outputs(tmp_path, monkeypatch, fail_csv):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif", "b.tif", "c.tif"))
    (in_dir / "a.tif").write_bytes(b"invalid")
    csv_path = tmp_path / "measurements.csv"
    csv_path.write_text(
        "file,row_index,value\na.tif,0,old\nb.tif,0,stale\nc.tif,0,pending\n", encoding="utf-8"
    )

    # Control scheduling without sleeps. One task fails, one is already running,
    # and the last task must still be cancellable when the failure is delivered.
    class ControlledPool:
        def __init__(self):
            self.tasks = []

        def submit(self, worker, task):
            future = Future()
            if len(self.tasks) < 2:
                future.set_running_or_notify_cancel()
            if not self.tasks:
                future.set_result(worker(task))
            self.tasks.append((future, worker, task))
            return future

        def shutdown(self, **kwargs):
            future, worker, task = self.tasks[1]
            if not future.done():
                future.set_result(worker(task))

    pool = ControlledPool()
    monkeypatch.setattr(batch.concurrent.futures, "ProcessPoolExecutor", lambda **kwargs: pool)
    monkeypatch.setattr(batch, "_WORKER_EXT_INSTALLED", False)
    kwargs = dict(
        out_dir=out_dir, output_format="tiff", workers=2, continue_on_error=False,
        fn=_measure_twice, results_csv_path=csv_path, resume=True,
    )
    if fail_csv:
        def fail_write(*args):
            raise OSError("disk full")

        with monkeypatch.context() as patch:
            patch.setattr(batch, "_write_results_csv", fail_write)
            with pytest.raises(OSError, match="disk full"):
                batch.run_batch_folder(in_dir, **kwargs)
        assert (out_dir / "b.tif").is_file() and pool.tasks[2][0].cancelled()
        assert _read_rows(csv_path)[1]["value"] == "stale"
        # Retrying must dispatch even the image that finished during shutdown.
        pool.tasks.clear()

    result = batch.run_batch_folder(in_dir, **kwargs)
    assert result["failed"] == result["succeeded"] == 1
    assert (out_dir / "b.tif").is_file()
    assert pool.tasks[2][0].cancelled()
    assert [(r["file"], r["value"]) for r in _read_rows(csv_path)] == [
        ("a.tif", "old"), ("b.tif", "11"), ("b.tif", "42"), ("c.tif", "pending"),
    ]


def test_failed_csv_replace_preserves_prior_file(tmp_path, monkeypatch):
    path = tmp_path / "results.csv"
    path.write_bytes(b"file,rel_path,row_index\na.tif,a.tif,0\n")
    before = path.read_bytes()

    def fail_replace(src, dst):
        assert pathlib.Path(src).parent == path.parent and dst == path
        assert pathlib.Path(src).read_bytes().endswith(b"b.tif,b.tif,0\n")
        raise OSError("replace failed")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(OSError, match="replace failed"):
        batch._write_results_csv(path, [{"file": "b.tif", "rel_path": "b.tif", "row_index": 0}])
    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("resume", [False, True])
@pytest.mark.parametrize("dry_run", [False, True])
def test_batch_plan_rejects_tif_tiff_output_collisions(tmp_path, resume, dry_run):
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    _two_tifs(in_dir, ("sample.tif", "sample.tiff"))

    with pytest.raises(ValueError, match="collision"):
        batch.run_batch_folder(
            in_dir, out_dir=out_dir, output_format="ome-zarr", resume=resume, dry_run=dry_run
        )
    assert not out_dir.exists()


def test_batch_plan_rejects_ome_tif_and_tif_collision_and_casefold(tmp_path):
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    _two_tifs(in_dir, ("sample.tif", "Sample.TIFF"))
    with pytest.raises(ValueError, match="collision"):
        batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="tiff", dry_run=True)

    in2 = tmp_path / "in2"
    in2.mkdir()
    _write_sample_ome_tiff(in2 / "s.ome.tif", np.zeros((4, 4), dtype=np.uint8))
    _write_sample_tiff(in2 / "s.tif", np.zeros((4, 4), dtype=np.uint8))
    with pytest.raises(ValueError, match="collision"):
        batch.run_batch_folder(in2, out_dir=tmp_path / "out2", output_format="ome-zarr", dry_run=True)


def test_batch_plan_rejects_input_output_alias(tmp_path):
    in_dir = tmp_path / "in"
    _two_tifs(in_dir, ("a.tif",))
    for resume in (False, True):
        with pytest.raises(ValueError, match="overwrite its own input"):
            batch.run_batch_folder(
                in_dir, out_dir=in_dir, output_format="tiff", resume=resume, dry_run=True
            )
    with pytest.raises(ValueError, match="overwrite its own input"):
        batch.run_batch_folder(in_dir, out_dir=in_dir, output_format="tiff")
    assert [p.name for p in in_dir.iterdir()] == ["a.tif"]


@pytest.mark.parametrize("option", [
    "results_csv_path", "report_path", "qc_report_path", "methods_path", "quarep_report_path",
])
@pytest.mark.parametrize("alias", ["input", "output"])
def test_batch_artifact_aliases_fail_before_execution(tmp_path, option, alias):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif", "b.tif"))
    before = (in_dir / "b.tif").read_bytes()
    calls = []
    # Even an input excluded by --limit must be protected, including without --out-dir.
    target = in_dir / "b.tif" if alias == "input" else out_dir / "a.tif"
    export = {} if alias == "input" else dict(out_dir=out_dir, output_format="tiff")
    with pytest.raises(ValueError, match=r"aliases|collision"):
        batch.run_batch_folder(
            in_dir, limit=1, fn=lambda imp: calls.append(imp), **export,
            **{option: target.parent / "nested" / ".." / target.name},
        )
    assert not calls and not out_dir.exists()
    assert (in_dir / "b.tif").read_bytes() == before


def test_artifact_cannot_write_inside_planned_zarr(tmp_path):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    with pytest.raises(ValueError, match="collision"):
        batch.run_batch_folder(
            in_dir, out_dir=out_dir, output_format="ome-zarr", dry_run=True,
            report_path=out_dir / "a.ome.zarr" / "zarr.json",
        )
    assert not out_dir.exists()


def test_report_hard_link_to_input_is_rejected(tmp_path):
    in_dir = tmp_path / "in"
    _two_tifs(in_dir, ("a.tif",))
    report = tmp_path / "report.json"
    report.hardlink_to(in_dir / "a.tif")
    before = report.read_bytes()
    with pytest.raises(ValueError, match="aliases a batch input"):
        batch.run_batch_folder(in_dir, fn=_measure_twice, report_path=report)
    assert report.read_bytes() == before


@pytest.mark.parametrize(("source", "name", "code"), [
    ("macro_path", "measure.ijm", b'run("Measure");'),
    ("script_path", "run.py", b"pass"),
])
@pytest.mark.parametrize("alias", [
    "results_csv_path", "report_path", "qc_report_path", "methods_path", "quarep_report_path",
    "linked_report", "linked_image",
])
def test_batch_protects_program_files_before_execution(tmp_path, source, name, code, alias):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif", "b.tif"))
    program = tmp_path / name
    program.write_bytes(code)
    options = {source: program}
    if alias == "linked_image":
        out_dir.mkdir()
        (out_dir / "a.tif").hardlink_to(program)
        options.update(out_dir=out_dir, output_format="tiff")
    elif alias == "linked_report":
        report = tmp_path / "report.json"
        report.hardlink_to(program)
        options["report_path"] = report
    else:
        options[alias] = program

    with pytest.raises(ValueError, match=r"aliases|overwrite"):
        batch.run_batch_folder(in_dir, limit=1, fn=lambda imp: pytest.fail("ran item"), **options)
    assert program.read_bytes() == code
    assert not (out_dir / ".fijera-batch-state.json").exists()


@pytest.mark.parametrize(("name", "marker"), [
    ("image.ome.zarr", ".zgroup"), ("image.zarr", "zarr.json"),
    ("array", ".zarray"), ("incomplete.zarr", None),
])
@pytest.mark.parametrize("nested", [False, True])
def test_batch_cannot_use_input_store_as_output_directory(tmp_path, name, marker, nested):
    in_dir = tmp_path / "in"
    _two_tifs(in_dir, ("a.tif",))
    store = in_dir / name
    store.mkdir()
    if marker:
        (store / marker).write_bytes(b'{"zarr_format":2}')
    before = {p: p.read_bytes() for p in store.iterdir()}
    with pytest.raises(ValueError, match="input"):
        batch.run_batch_folder(
            in_dir, pattern="*.tif,*.zarr", out_dir=store / "new" if nested else store,
            output_format="tiff", results_csv_path=store / ".zgroup",
            fn=lambda imp: pytest.fail("ran item"),
        )
    assert {p: p.read_bytes() for p in store.iterdir()} == before


def test_batch_cannot_prune_input_file_as_output_directory(tmp_path):
    in_dir = tmp_path / "in"
    _two_tifs(in_dir, ("a.tif",))
    with pytest.raises(ValueError, match="input"):
        batch.run_batch_folder(in_dir, out_dir=in_dir / "a.tif", output_format="tiff", dry_run=True)


def test_discover_files_skips_out_dir_nested_in_input_and_zarr_internals(tmp_path):
    in_dir = tmp_path / "in"
    _two_tifs(in_dir, ("a.tif",))
    nested_out = in_dir / "processed"
    nested_out.mkdir()
    _write_sample_tiff(nested_out / "old.tif", np.zeros((2, 2), dtype=np.uint8))
    store = in_dir / "x.ome.zarr"
    (store / "0").mkdir(parents=True)
    (store / "0" / "chunk.tif").write_bytes(b"not an image")
    (store / "zarr.json").write_text("{}", encoding="utf-8")

    found = batch.discover_files(in_dir, pattern="*.tif,*.zarr", recursive=True)
    assert [p.relative_to(in_dir).as_posix() for p in found] == [
        "a.tif",
        "processed/old.tif",
        "x.ome.zarr",
    ]
    found = batch.discover_files(
        in_dir, pattern="*.tif,*.zarr", recursive=True, exclude_dirs=[nested_out]
    )
    assert [p.relative_to(in_dir).as_posix() for p in found] == ["a.tif", "x.ome.zarr"]


def test_run_batch_folder_out_dir_inside_input_dir_is_not_reprocessed(tmp_path):
    in_dir = tmp_path / "in"
    out_dir = in_dir / "out"
    _two_tifs(in_dir, ("a.tif",))

    first = batch.run_batch_folder(
        in_dir, out_dir=out_dir, output_format="ome-zarr", recursive=True, pattern="*.tif"
    )
    assert first["total"] == 1 and first["succeeded"] == 1
    second = batch.run_batch_folder(
        in_dir, out_dir=out_dir, output_format="tiff", recursive=True, pattern="*.tif*", resume=True
    )
    assert second["total"] == 1 and second["succeeded"] == 1


def _make_store(path: pathlib.Path, zarr_format: int) -> None:
    from pyfiji.ext import zarr_writer

    imp = api.from_numpy(np.full((6, 6), 7, dtype=np.uint8), title="pre")
    zarr_writer.save_ome_zarr(imp, path, pyramid_levels=1, zarr_format=zarr_format)


@pytest.mark.parametrize("zarr_format", [2, 3])
def test_resume_skips_only_complete_ome_zarr_store(tmp_path, zarr_format):
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    _two_tifs(in_dir, ("a.tif", "b.tif", "c.tif", "d.tif"))
    out_dir.mkdir()
    _make_store(out_dir / "a.ome.zarr", zarr_format)  # complete
    (out_dir / "b.ome.zarr").mkdir()  # empty directory
    _make_store(out_dir / "c.ome.zarr", zarr_format)  # metadata present, level 0 missing
    import shutil

    shutil.rmtree(out_dir / "c.ome.zarr" / "0")
    _make_store(out_dir / "d.ome.zarr", zarr_format)  # root metadata missing
    root_meta = "zarr.json" if zarr_format == 3 else ".zgroup"
    (out_dir / "d.ome.zarr" / root_meta).unlink()

    kwargs = dict(out_dir=out_dir, output_format="ome-zarr", zarr_format=zarr_format, resume=True)
    dry = batch.run_batch_folder(in_dir, dry_run=True, **kwargs)
    assert [e["status"] for e in dry["files"]] == ["skipped", "planned", "planned", "planned"]

    live = batch.run_batch_folder(in_dir, **kwargs)
    assert [e["status"] for e in live["files"]] == ["skipped", "ok", "ok", "ok"]
    assert live["skipped"] == 1 and live["succeeded"] == 3 and live["failed"] == 0
    for name in ("b", "c", "d"):
        assert batch._target_is_complete(out_dir / f"{name}.ome.zarr")


def test_resume_reruns_zero_byte_and_empty_dir_outputs(tmp_path):
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    _two_tifs(in_dir, ("a.tif", "b.tif", "c.tif"))
    out_dir.mkdir()
    (out_dir / "a.tif").write_bytes(b"")
    (out_dir / "b.tif").mkdir()
    _write_sample_tiff(out_dir / "c.tif", np.full((6, 6), 99, dtype=np.uint8))

    summary = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="tiff", resume=True)
    assert [e["status"] for e in summary["files"]] == ["ok", "ok", "skipped"]
    assert (out_dir / "a.tif").stat().st_size > 0
    assert (out_dir / "b.tif").is_file()
    assert int(api.to_numpy(api.open_image(out_dir / "c.tif"))[0, 0]) == 99


@pytest.mark.parametrize("relative", ["notes.txt", "0/notes.txt", "0/c/notes.txt"])
def test_resume_refuses_rootless_zarr_with_unrelated_files(tmp_path, relative):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    store = out_dir / "a.ome.zarr"
    _make_store(store, 3)
    (store / "zarr.json").unlink()
    notes = store / relative
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_bytes(b"keep")
    summary = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="ome-zarr", resume=True)
    assert summary["failed"] == 1
    assert notes.read_bytes() == b"keep" and not (store / "zarr.json").exists()


def test_batch_file_export_refuses_nonempty_directory(tmp_path):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    target = out_dir / "a.tif"
    target.mkdir(parents=True)
    (target / "notes.txt").write_bytes(b"keep")
    result = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="tiff", resume=True)
    assert result["failed"] == 1
    assert (target / "notes.txt").read_bytes() == b"keep"
    assert set(out_dir.iterdir()) == {target, out_dir / ".fijera-batch-state.json"}


@pytest.mark.parametrize("fmt", ["tiff", "png"])
def test_export_that_writes_nothing_is_a_failure_not_a_success(tmp_path, monkeypatch, fmt):
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    monkeypatch.setattr(IJ, "save_as", lambda *args, **kwargs: None)

    summary = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format=fmt)
    assert summary["succeeded"] == 0 and summary["failed"] == 1
    assert summary["files"][0]["status"] == "error"
    assert "no complete output" in summary["files"][0]["error"]


def test_export_silent_failure_cannot_pass_on_stale_existing_file(tmp_path, monkeypatch):
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    out_dir.mkdir()
    _write_sample_tiff(out_dir / "a.tif", np.full((6, 6), 99, dtype=np.uint8))
    monkeypatch.setattr(IJ, "save_as", lambda *args, **kwargs: None)

    summary = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="tiff")
    assert summary["succeeded"] == 0 and summary["failed"] == 1
    assert int(tifffile.imread(out_dir / "a.tif")[0, 0]) == 99
    assert set(out_dir.iterdir()) == {out_dir / "a.tif", out_dir / ".fijera-batch-state.json"}


@pytest.mark.parametrize(("fmt", "suffix"), [("tiff", ".tif"), ("ome-tiff", ".ome.tif"), ("png", ".png")])
def test_truncated_export_preserves_prior_file(tmp_path, monkeypatch, fmt, suffix):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    kwargs = dict(out_dir=out_dir, output_format=fmt)
    assert batch.run_batch_folder(in_dir, **kwargs)["succeeded"] == 1
    target = out_dir / ("a" + suffix)
    before = target.read_bytes()

    def truncate(imp, *args):
        staged = pathlib.Path(args[-1])
        assert staged != target and staged.parent == out_dir and staged.name.endswith(suffix)
        staged.write_bytes(before[:16])

    monkeypatch.setattr(api, "save_ome_tiff", truncate)
    monkeypatch.setattr(IJ, "save_as", truncate)
    summary = batch.run_batch_folder(in_dir, **kwargs)
    assert summary["succeeded"] == 0 and summary["failed"] == 1
    assert "no complete output" in summary["files"][0]["error"]
    assert target.read_bytes() == before
    assert set(out_dir.iterdir()) == {target, out_dir / ".fijera-batch-state.json"}
    target.write_bytes(b"junk")
    assert not batch._target_is_complete(target)


@pytest.mark.parametrize(("fmt", "suffix", "error"), [
    ("tiff", ".tif", "expected 2"),
    ("ome-tiff", ".ome.tif", "OME-XML"),
])
def test_truncation_after_readable_first_plane_preserves_prior_export(tmp_path, monkeypatch, fmt, suffix, error):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    in_dir.mkdir()
    arr = np.arange(2 * 8 * 8, dtype=np.uint8).reshape(2, 8, 8)
    _write_sample_tiff(in_dir / "a.tif", arr)

    def stack(imp):
        # Fix the ImageJ description length so plane 1 ends at byte 267.
        result = api.from_numpy(arr, title="stack")
        result.calibration.info = "testinfo"
        return result

    kwargs = dict(out_dir=out_dir, output_format=fmt, fn=stack)
    first = batch.run_batch_folder(in_dir, **kwargs)
    assert first["succeeded"] == 1, first["files"]
    target = out_dir / ("a" + suffix)
    before = target.read_bytes()
    assert np.array_equal(tifffile.imread(target), arr)
    if fmt == "tiff":
        assert len(before) == 469
    damaged = before[:267] if fmt == "tiff" else before[:-2]
    header_checks = []

    def truncate(imp, *args):
        staged = pathlib.Path(args[-1])
        staged.write_bytes(damaged)
        header_checks.append(batch._target_is_complete(staged))

    monkeypatch.setattr(api, "save_ome_tiff", truncate)
    monkeypatch.setattr(IJ, "save_as", truncate)
    summary = batch.run_batch_folder(in_dir, **kwargs)
    assert header_checks == [True], (len(before), len(damaged))
    assert summary["failed"] == 1 and error in summary["files"][0]["error"]
    assert target.read_bytes() == before
    assert set(out_dir.iterdir()) == {target, out_dir / ".fijera-batch-state.json"}


@pytest.mark.parametrize(("fmt", "suffix"), [("tiff", ".tif"), ("ome-tiff", ".ome.tif")])
def test_wrong_tiff_dtype_preserves_prior_stack(tmp_path, monkeypatch, fmt, suffix):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    in_dir.mkdir()
    stack = np.full((2, 6, 8), 999, dtype=np.uint16)
    _write_sample_tiff(in_dir / "a.tif", stack)
    kwargs = dict(out_dir=out_dir, output_format=fmt)
    assert batch.run_batch_folder(in_dir, **kwargs)["succeeded"] == 1
    target = out_dir / ("a" + suffix)
    before = target.read_bytes()

    def wrong_dtype(imp, *args):
        tifffile.imwrite(args[-1], stack.astype(np.uint8), photometric="minisblack", metadata={"axes": "ZYX"})

    monkeypatch.setattr(IJ, "save_as", wrong_dtype)
    monkeypatch.setattr(api, "save_ome_tiff", wrong_dtype)
    result = batch.run_batch_folder(in_dir, **kwargs)
    assert result["failed"] == 1 and "uint16" in result["files"][0]["error"]
    assert target.read_bytes() == before
    assert set(out_dir.iterdir()) == {target, out_dir / ".fijera-batch-state.json"}


@pytest.mark.parametrize(("original", "replacement", "error"), [
    (b'SizeT="1"', b'SizeT="2"', "SizeT"),
    (b'Type="uint8"', b'Type="int16"', "Type"),
    (b'IFD="0"', b'IFD="9"', "TiffData"),
    (b'PlaneCount="1"', b'FirstZ="1"    ', "TiffData"),
    (b'PlaneCount="1"', b'FirstC="1"    ', "TiffData"),
    (b'PlaneCount="1"', b'FirstT="1"    ', "TiffData"),
])
def test_wrong_ome_metadata_preserves_prior_export(tmp_path, monkeypatch, original, replacement, error):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    kwargs = dict(out_dir=out_dir, output_format="ome-tiff")
    assert batch.run_batch_folder(in_dir, **kwargs)["succeeded"] == 1
    target = out_dir / "a.ome.tif"
    before = target.read_bytes()
    damaged = before.replace(original, replacement)
    assert damaged != before and len(damaged) == len(before)
    monkeypatch.setattr(api, "save_ome_tiff", lambda imp, path: path.write_bytes(damaged))
    summary = batch.run_batch_folder(in_dir, **kwargs)
    assert summary["failed"] == 1 and error in summary["files"][0]["error"]
    assert target.read_bytes() == before
    assert set(out_dir.iterdir()) == {target, out_dir / ".fijera-batch-state.json"}


@pytest.mark.parametrize("runs", [
    '<TiffData IFD="0"/><TiffData IFD="0" FirstZ="1"/>',
    '<TiffData IFD="0"/><TiffData IFD="1"/>',
    '<TiffData IFD="0" PlaneCount="2"/><TiffData IFD="2" PlaneCount="0"/>',
])
def test_invalid_ome_plane_mapping_preserves_prior_export(tmp_path, monkeypatch, runs):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    in_dir.mkdir()
    _write_sample_tiff(in_dir / "a.tif", np.full((2, 6, 8), 42, dtype=np.uint16))
    kwargs = dict(out_dir=out_dir, output_format="ome-tiff")
    assert batch.run_batch_folder(in_dir, **kwargs)["succeeded"] == 1
    target = out_dir / "a.ome.tif"
    before = target.read_bytes()
    xml = tifffile.tiffcomment(target)
    damaged = xml.replace('<TiffData IFD="0" PlaneCount="2"/>', runs)
    assert damaged != xml

    def invalid_mapping(imp, path):
        path.write_bytes(before)
        tifffile.tiffcomment(path, damaged)

    monkeypatch.setattr(api, "save_ome_tiff", invalid_mapping)
    summary = batch.run_batch_folder(in_dir, **kwargs)
    assert summary["failed"] == 1 and "TiffData" in summary["files"][0]["error"]
    assert target.read_bytes() == before


@pytest.mark.parametrize("fmt", ["tiff", "ome-tiff"])
@pytest.mark.parametrize(("dtype", "rgb"), [(np.uint8, False), (np.float32, False), (np.uint8, True)])
def test_staged_verification_accepts_hyperstacks_and_rgb(tmp_path, fmt, dtype, rgb):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    shape = (2, 3, 2, 6, 8, 3) if rgb else (2, 3, 2, 6, 8)
    result = batch.run_batch_folder(
        in_dir, out_dir=out_dir, output_format=fmt,
        fn=lambda imp: api.from_numpy(np.zeros(shape, dtype=dtype), rgb=rgb),
    )
    assert result["succeeded"] == 1, result["files"]


def test_staged_verification_accepts_packed_rgb48(tmp_path):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    in_dir.mkdir()
    rgb48 = np.arange(6 * 8 * 3, dtype=np.uint16).reshape(6, 8, 3)
    tifffile.imwrite(in_dir / "rgb.tif", rgb48, photometric="rgb")
    result = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="tiff")
    assert result["succeeded"] == 1, result["files"]
    assert np.array_equal(tifffile.imread(out_dir / "rgb.tif"), rgb48)


@pytest.mark.parametrize("damage", ["size", "idat"])
def test_png_must_decode_at_expected_size(tmp_path, monkeypatch, damage):
    from PIL import Image

    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    kwargs = dict(out_dir=out_dir, output_format="png")
    assert batch.run_batch_folder(in_dir, **kwargs)["succeeded"] == 1
    target = out_dir / "a.png"
    before = target.read_bytes()

    def invalid_png(imp, fmt, path):
        if damage == "size":
            Image.new("L", (5, 6)).save(path)
        else:
            pathlib.Path(path).write_bytes(before[:before.index(b"IDAT") + 5] + before[-12:])

    monkeypatch.setattr(IJ, "save_as", invalid_png)
    result = batch.run_batch_folder(in_dir, **kwargs)
    assert result["failed"] == 1 and "Invalid staged png" in result["files"][0]["error"]
    assert target.read_bytes() == before
    assert set(out_dir.iterdir()) == {target, out_dir / ".fijera-batch-state.json"}


@pytest.mark.parametrize(("fmt", "suffix", "damage"), [
    ("jpeg", ".jpg", "stub"), ("jpeg", ".jpg", "size"),
    ("nrrd", ".nrrd", "stub"), ("nrrd", ".nrrd", "dtype"),
    ("nrrd", ".nrrd", "size"), ("nrrd", ".nrrd", "truncated"),
    ("nifti", ".nii", "truncated"), ("nifti", ".nii.gz", "size"),
    ("mrc", ".mrc", "truncated"), ("mrc", ".mrc", "size"),
])
def test_invalid_staged_conversion_preserves_prior_file(tmp_path, monkeypatch, capsys, fmt, suffix, damage):
    from PIL import Image

    shape = (6, 8) if fmt == "jpeg" else (2, 6, 8)
    source = _write_sample_tiff(tmp_path / "a.tif", np.full(shape, 17, dtype=np.uint8))
    target = tmp_path / ("a" + suffix)
    args = ["--convert", str(source), "-o", str(target), "--json"]
    assert entry.main(args) == 0
    capsys.readouterr()
    before = target.read_bytes()
    writer = IJ.save_as if fmt == "jpeg" else getattr(api, "save_" + fmt)

    def invalid_export(imp, *args):
        path = pathlib.Path(args[-1])
        if damage == "stub":
            path.write_bytes(b"\xff\xd8\x00\xff\xd9" if fmt == "jpeg" else b"NRRD0004\n\n")
        elif damage == "truncated":
            path.write_bytes(before[:-1])
        elif fmt == "jpeg":
            Image.new("L", (6, 8)).save(path)
        else:
            wrong = np.zeros(shape, np.uint16) if damage == "dtype" else np.zeros((3, 4, 8), np.uint8)
            writer(wrong, path)

    if fmt == "jpeg":
        monkeypatch.setattr(IJ, "save_as", invalid_export)
    else:
        monkeypatch.setattr(api, "save_" + fmt, invalid_export)
    assert entry.main([*args, "--overwrite"]) == 1
    assert f"Invalid staged {fmt}" in json.loads(capsys.readouterr().out)["error"]
    assert target.read_bytes() == before
    assert set(tmp_path.iterdir()) == {source, target}


def test_gzip_nrrd_checks_hyperstack_axes_and_payload(tmp_path, monkeypatch, capsys):
    source = _write_sample_ome_tiff(tmp_path / "a.ome.tif", np.zeros((2, 3, 4, 6, 8), np.float32))
    target = tmp_path / "a.nrrd"
    args = ["--convert", str(source), "-o", str(target), "--overwrite", "--json"]
    writer = api.save_nrrd
    monkeypatch.setattr(api, "save_nrrd", lambda imp, path: writer(imp, path, encoding="gzip"))
    assert entry.main(args) == 0
    capsys.readouterr()
    before = target.read_bytes()
    swapped = before.replace(b"time list", b"list time")
    assert swapped != before
    for damaged in (swapped, before[:-1]):
        monkeypatch.setattr(api, "save_nrrd", lambda imp, path, data=damaged: path.write_bytes(data))
        assert entry.main(args) == 1
        assert "Invalid staged nrrd" in json.loads(capsys.readouterr().out)["error"]
        assert target.read_bytes() == before


def test_batch_qc_items_are_bounded_compact_previews(tmp_path, monkeypatch):
    from pyfiji.ext import reporting

    in_dir = tmp_path / "in"
    in_dir.mkdir()
    rng = np.random.default_rng(3)
    arrays = {
        "a.tif": rng.integers(0, 60000, size=(300, 400), dtype=np.uint16),
        "b.tif": rng.integers(0, 255, size=(40, 50), dtype=np.uint8),
    }
    for name, arr in arrays.items():
        _write_sample_tiff(in_dir / name, arr)

    captured: list = []
    real_export = reporting.export_qc_report

    def _spy(summary, path, **kwargs):
        captured.extend(kwargs["images"])
        return real_export(summary, path, **kwargs)

    monkeypatch.setattr(reporting, "export_qc_report", _spy)
    qc_path = tmp_path / "qc.html"
    summary = batch.run_batch_folder(
        in_dir, out_dir=tmp_path / "out", output_format="tiff", qc_report_path=qc_path
    )

    assert summary["succeeded"] == 2 and qc_path.is_file()
    assert len(captured) == 2
    for item, (name, arr) in zip(captured, arrays.items(), strict=True):
        assert isinstance(item, reporting.QCPreview)
        assert item.label == name
        thumb = item.thumbnail_rgb_u8
        assert thumb.dtype == np.uint8 and thumb.shape == (128, 128, 3)
        proj = reporting._project_to_2d_or_rgb(arr)
        assert item.stats == reporting._compute_stats(proj)
        assert item.hist_svg == reporting.build_histogram_svg(proj, title=name)
    html_text = qc_path.read_text(encoding="utf-8")
    assert "a.tif" in html_text and "b.tif" in html_text and "<svg " in html_text


@pytest.mark.parametrize("zarr_format", [2, 3])
def test_resume_rejects_invalid_zarr_root_even_with_intact_ome_attributes(tmp_path, zarr_format):
    in_dir, out_dir = tmp_path / "in", tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    store = out_dir / "a.ome.zarr"
    _make_store(store, zarr_format)
    marker = store / (".zgroup" if zarr_format == 2 else "zarr.json")
    doc = json.loads(marker.read_bytes())
    doc["node_type"] = "invalid"
    marker.write_text(json.dumps(doc), encoding="utf-8")
    before = {p: p.read_bytes() for p in store.rglob("*") if p.is_file()}
    summary = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="ome-zarr", resume=True)
    assert summary["failed"] == 1 and "non-Zarr" in summary["files"][0]["error"]
    assert {p: p.read_bytes() for p in store.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize("zarr_format", [2, 3])
def test_zarr_store_with_arbitrary_json_is_not_complete(tmp_path, zarr_format):
    store = tmp_path / "x.ome.zarr"
    _make_store(store, zarr_format)
    assert batch._target_is_complete(store)

    root_meta = store / ("zarr.json" if zarr_format == 3 else ".zattrs")
    root_meta.write_text("{}", encoding="utf-8")
    assert not batch._target_is_complete(store)
    root_meta.write_text('{"attributes": {"other": 1}}' if zarr_format == 3 else '{"x": 1}', encoding="utf-8")
    assert not batch._target_is_complete(store)


def test_failed_ome_zarr_write_does_not_delete_existing_store(tmp_path, monkeypatch):
    from pyfiji.ext import zarr_writer

    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))
    out_dir.mkdir()
    store = out_dir / "a.ome.zarr"
    _make_store(store, 3)
    before = sorted(p.relative_to(store).as_posix() for p in store.rglob("*"))

    def _boom(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(zarr_writer, "save_ome_zarr", _boom)
    summary = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="ome-zarr")
    assert summary["failed"] == 1 and "disk full" in summary["files"][0]["error"]
    assert sorted(p.relative_to(store).as_posix() for p in store.rglob("*")) == before
    assert batch._target_is_complete(store)


def test_export_reports_ij_abort_state(tmp_path, monkeypatch):
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    _two_tifs(in_dir, ("a.tif",))

    real_save_as = IJ.save_as

    def _save_then_abort(imp, fmt, path):
        real_save_as(imp, fmt, path)
        macro.abort()

    monkeypatch.setattr(IJ, "save_as", _save_then_abort)
    summary = batch.run_batch_folder(in_dir, out_dir=out_dir, output_format="png")
    assert summary["succeeded"] == 0 and summary["failed"] == 1
    assert "aborted" in summary["files"][0]["error"]
    state = out_dir / ".fijera-batch-state.json"
    assert list(out_dir.iterdir()) == [state]
    assert json.loads(state.read_text(encoding="utf-8"))["outputs"]["a.png"] is None
