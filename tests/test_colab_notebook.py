"""The Colab quickstart notebook is well formed and every Python cell runs headlessly."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import subprocess
import sys

import pytest

NOTEBOOK = (
    pathlib.Path(__file__).resolve().parent.parent
    / "examples"
    / "notebooks"
    / "fijera_quickstart_colab.ipynb"
)


@pytest.fixture(scope="module")
def notebook() -> dict:
    return json.loads(NOTEBOOK.read_bytes().decode("utf-8"))


def _source(cell: dict) -> str:
    return "".join(cell["source"])


def _python_source(cell: dict) -> str:
    """The cell's source without IPython `!` and `%` lines."""
    return "".join(
        line
        for line in _source(cell).splitlines(keepends=True)
        if not line.lstrip().startswith(("!", "%"))
    )


def _code_cells(notebook: dict) -> list[dict]:
    return [c for c in notebook["cells"] if c["cell_type"] == "code"]


def test_encoding_and_line_endings() -> None:
    raw = NOTEBOOK.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in raw
    raw.decode("utf-8")


def test_structure(notebook: dict) -> None:
    assert notebook["nbformat"] == 4
    assert notebook["nbformat_minor"] == 5
    assert notebook["metadata"]["colab"] == {"provenance": []}
    cells = notebook["cells"]
    assert {c["cell_type"] for c in cells} == {"markdown", "code"}
    assert all(_source(c).strip() for c in cells)
    ids = [c["id"] for c in cells]
    assert len(set(ids)) == len(ids)
    for cell in _code_cells(notebook):
        assert cell["outputs"] == []
        assert cell["execution_count"] is None


def test_no_legacy_branding_or_local_paths(notebook: dict) -> None:
    text = "\n".join(_source(c) for c in notebook["cells"])
    assert "pyfiji" not in NOTEBOOK.read_text(encoding="utf-8").lower()
    assert not re.search(r"(?<![A-Za-z])[A-Za-z]:[\\/]", text)
    assert not re.search(r"/(?:Users|home)/", text)


def test_code_cells_parse(notebook: dict) -> None:
    for cell in _code_cells(notebook):
        ast.parse(_python_source(cell))


def test_install_cell(notebook: dict) -> None:
    lines = _source(_code_cells(notebook)[0]).splitlines()
    assert lines == ["!pip install -q fijera fijera-accel", "!fijera --info --json"]

    info = subprocess.run(
        [sys.executable, "-m", "fijera", "--info", "--json"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert info.returncode == 0, info.stderr
    assert json.loads(info.stdout)


def test_code_cells_execute(
    notebook: dict, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    namespace: dict = {"__name__": "__main__"}
    for cell in _code_cells(notebook):
        code = _python_source(cell)
        if code.strip():
            exec(compile(code, f"<cell {cell['id']}>", "exec"), namespace)

    particles = namespace["particles"]
    assert len(particles) > 1
    assert all(row["Area"] >= 50 for row in particles)
    assert namespace["macro_result"]["error"] is None

    rows = namespace["rows"]
    assert len(rows) > 1
    assert all(row["area"] >= 50 for row in rows)

    doctor = namespace["doctor"]
    assert doctor.returncode == 0, doctor.stdout + doctor.stderr
    report = json.loads(doctor.stdout)
    assert report["ok"] is True
    assert report["files"][0]["findings"]
    assert (tmp_path / "sample_macro.ijm").is_file()
