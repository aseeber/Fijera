"""Zero-Qt HPC command fixes and CLI --json/--quiet/--help/--info tests (Wave 1D)."""
from __future__ import annotations

import importlib
import json
import pathlib
import shutil
import subprocess

import numpy as np
import pytest
import tifffile

from pyfiji import __main__ as cli

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_hpc_sbatch_and_docs_supply_valid_batch_folder_actions() -> None:
    sbatch = (REPO_ROOT / "examples" / "hpc" / "submit_fijera.sbatch").read_text(encoding="utf-8")
    assert "--output-format" in sbatch
    assert "MACRO_PATH" in sbatch
    assert "EVAL_CODE" in sbatch

    docs = (REPO_ROOT / "docs" / "hpc-containers.md").read_text(encoding="utf-8")
    # Every --batch-folder example in docs/hpc-containers.md must include an action flag
    for line in docs.splitlines():
        if "--batch-folder" in line:
            assert any(
                flag in line
                for flag in ("--output-format", "--pipeline", "--macro", "--eval", "--run", "--dry-run")
            ), f"docs/hpc-containers.md --batch-folder example lacks action flag: {line!r}"

    # Verify sbatch builds a valid fijera argv when PIPELINE_PATH="" (no exit 2!)
    git_bash = pathlib.Path(r"C:\Program Files\Git\bin\bash.exe")
    bash_exe = str(git_bash) if git_bash.is_file() else shutil.which("bash")
    if bash_exe is not None:
        sbatch_path = REPO_ROOT / "examples" / "hpc" / "submit_fijera.sbatch"
        proc = subprocess.run(
            [bash_exe, "-n", str(sbatch_path)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 0, proc.stderr


def test_cli_help_groups_flags_and_info_includes_pandas(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--help"], prog="fijera", brand="Fijera")
    assert exc_info.value.code == 0
    help_text = capsys.readouterr().out
    for section in (
        "Diagnostics, Conversion & Info:",
        "Output & Strictness Modifiers:",
        "GUI Startup & Preferences:",
        "Macro, Script & Command Execution:",
        "Headless Folder Batch & Pipeline Processing:",
    ):
        assert section in help_text, f"missing help group {section!r}"

    assert cli.main(["--no-prefs", "--info", "--json"], prog="fijera", brand="Fijera") == 0
    info = json.loads(capsys.readouterr().out)
    assert "pandas" in info["optional_packages"]
    assert "DataFrame" in info["optional_packages"]["pandas"]["purpose"]


def test_cli_json_error_envelopes_unified_across_modes(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cases = [
        ["--no-prefs", "--inspect", str(tmp_path / "missing.tif"), "--json"],
        ["--no-prefs", "--doctor", str(tmp_path / "missing.ijm"), "--json"],
        ["--no-prefs", "--doctor", str(tmp_path / "missing.ijm"), "--rewrite-bioformats", "--json"],
        ["--no-prefs", "--convert", str(tmp_path / "missing.tif"), "-o", str(tmp_path / "out.tif"), "--json"],
        ["--no-prefs", "--batch-folder", str(tmp_path / "missing_dir"), "--eval", "1;", "--json"],
        ["--no-prefs", "--pipeline", str(tmp_path / "missing.yaml"), "--json"],
    ]
    for argv in cases:
        rc = cli.main(argv, prog="fijera", brand="Fijera")
        cap = capsys.readouterr()
        assert rc == 1, (argv, cap)
        assert "fijera: error:" in cap.err, (argv, cap.err)
        payload = json.loads(cap.out)
        assert payload["ok"] is False, (argv, payload)
        assert payload["exit_code"] == 1
        assert isinstance(payload["error"], str) and payload["error"]
        assert isinstance(payload["errors"], list) and len(payload["errors"]) >= 1


@pytest.mark.parametrize(
    ("suffix", "modules", "extra"),
    [
        (".nd2", {"nd2"}, "formats"),
        (".czi", {"pylibCZIrw", "czifile"}, "formats"),
        (".lif", {"readlif"}, "lif-gpl"),
        (".h5", {"h5py"}, "science"),
    ],
)
@pytest.mark.parametrize("with_qc", [False, True])
def test_inspect_missing_optional_reader_returns_json(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str], suffix: str, modules: set[str], extra: str,
    with_qc: bool,
) -> None:
    import_module = importlib.import_module

    def block_optional_reader(name: str, package: str | None = None):
        if name.split(".")[0] in modules:
            raise ModuleNotFoundError(name, name=name)
        return import_module(name, package)

    monkeypatch.setattr(importlib, "import_module", block_optional_reader)
    path = tmp_path / f"dummy{suffix}"
    path.write_bytes(b"dummy image")
    report = tmp_path / "qc.html"
    args = ["--no-prefs", "--inspect", str(path), "--json"]
    if with_qc:
        args.extend(["--qc-report", str(report)])

    assert cli.main(args, prog="fijera") == 1
    cap = capsys.readouterr()
    payload = json.loads(cap.out)
    assert payload["ok"] is False
    assert payload["exit_code"] == 1
    assert payload["errors"] == [{"kind": "ImportError", "message": payload["error"]}]
    assert f'pip install "fijera[{extra}]"' in payload["error"]
    if suffix == ".lif":
        assert "GPLv3" in payload["error"] and "fijera[formats]" not in payload["error"]
    assert cap.err == f"fijera: error: {payload['error']}\n"
    assert not report.exists()


def test_inspect_qc_reports_import_error_during_image_open(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from pyfiji import api

    def missing_reader(*args, **kwargs):
        raise ImportError("reader is unavailable for QC")

    path = tmp_path / "image.tif"
    tifffile.imwrite(path, np.ones((8, 8), dtype=np.uint8))
    monkeypatch.setattr(api, "open_image", missing_reader)
    report = tmp_path / "qc.html"
    assert cli.main(["--no-prefs", "--inspect", str(path), "--qc-report", str(report), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["errors"] == [
        {"kind": "ImportError", "message": "reader is unavailable for QC"}
    ]
    assert not report.exists()


def test_cli_quiet_suppresses_batch_folder_and_pipeline_text_summaries(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    img_path = in_dir / "a.tif"
    tifffile.imwrite(img_path, np.full((8, 8), 10, dtype=np.uint8))

    rc_bf = cli.main(
        [
            "--no-prefs",
            "--batch-folder",
            str(in_dir),
            "--eval",
            "x = 1;",
            "--quiet",
        ],
        prog="fijera",
        brand="Fijera",
    )
    cap_bf = capsys.readouterr()
    assert rc_bf == 0
    assert cap_bf.out == ""

    pipe_path = tmp_path / "pipe.yaml"
    pipe_path.write_text(
        f'version: 1\nsteps:\n  - id: load\n    op: open\n    params:\n      path: "{img_path.as_posix()}"\n',
        encoding="utf-8",
        newline="\n",
    )
    rc_pipe = cli.main(
        ["--no-prefs", "--pipeline", str(pipe_path), "--quiet"],
        prog="fijera",
        brand="Fijera",
    )
    cap_pipe = capsys.readouterr()
    assert rc_pipe == 0
    assert cap_pipe.out == ""

    # --json + --quiet still emits JSON (structured output wins)
    rc_pipe_json = cli.main(
        ["--no-prefs", "--pipeline", str(pipe_path), "--quiet", "--json"],
        prog="fijera",
        brand="Fijera",
    )
    cap_pipe_json = capsys.readouterr()
    assert rc_pipe_json == 0
    assert json.loads(cap_pipe_json.out)["steps"]


def test_cli_json_error_envelopes_for_bad_set_scene_and_breakpoints(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    macro_file = tmp_path / "m.ijm"
    macro_file.write_text("x = 1;\n", encoding="utf-8", newline="\n")

    # --batch --json with malformed --set
    rc_b_set = cli.main(
        ["--no-prefs", "--batch", str(macro_file), "--set", "bad_var", "--json"],
        prog="fijera",
        brand="Fijera",
    )
    cap = capsys.readouterr()
    assert rc_b_set == 1
    payload = json.loads(cap.out)
    assert payload["ok"] is False and payload["errors"][0]["kind"] == "ValueError"

    # --batch --json with malformed --break
    rc_b_bp = cli.main(
        ["--no-prefs", "--batch", str(macro_file), "--break", "notanint", "--json"],
        prog="fijera",
        brand="Fijera",
    )
    cap = capsys.readouterr()
    assert rc_b_bp == 1
    payload = json.loads(cap.out)
    assert payload["ok"] is False and payload["errors"][0]["kind"] == "ValueError"

    # --batch-folder --json with malformed --set
    rc_bf_set = cli.main(
        ["--no-prefs", "--batch-folder", str(in_dir), "--eval", "x=1;", "--set", "bad_var", "--json"],
        prog="fijera",
        brand="Fijera",
    )
    cap = capsys.readouterr()
    assert rc_bf_set == 1
    payload = json.loads(cap.out)
    assert payload["ok"] is False and payload["errors"][0]["kind"] == "ValueError"
