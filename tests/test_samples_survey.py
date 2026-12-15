"""`samples_survey.findings`: one planted fault per clause tag, synthetic bytes only."""
from __future__ import annotations

import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import samples_survey


def _population(root: pathlib.Path, n: int = 36):
    rows = []
    (root / "samples").mkdir()
    for i in range(n):
        data = f"sample {i}".encode()
        (root / "samples" / f"f{i}.bin").write_bytes(data)
        rows.append({"file": f"f{i}.bin", "bytes": str(len(data)),
                     "sha256": hashlib.sha256(data).hexdigest()})
    return rows, root / "samples"


def test_clean_population_has_no_findings(tmp_path):
    rows, d = _population(tmp_path)
    assert samples_survey.findings(rows, d, str(tmp_path)) == []


def test_not_fetched_and_no_fiji_dir_are_not_complaints(tmp_path):
    rows, _ = _population(tmp_path)
    assert samples_survey.findings(rows, tmp_path / "absent", None) == []


def test_rows_tag(tmp_path):
    rows, d = _population(tmp_path, 35)
    got = samples_survey.findings(rows, d, None)
    assert got == ["rows: 36 rows expected"]


def test_bytes_tag(tmp_path):
    rows, d = _population(tmp_path)
    (d / "f3.bin").write_bytes(b"x")
    (d / "f4.bin").unlink()
    got = samples_survey.findings(rows, d, None)
    assert got == ["bytes: f3.bin: 1 bytes, 8 expected", "bytes: f4.bin: absent"]


def test_install_tag(tmp_path):
    rows, d = _population(tmp_path)
    empty = tmp_path / "nofiji"
    empty.mkdir()
    got = samples_survey.findings(rows, d, str(empty))
    assert got == ["install: no samples/ under the directory given"]


def test_differs_tag(tmp_path):
    rows, _d = _population(tmp_path)
    install = tmp_path / "fiji"
    (install / "samples").mkdir(parents=True)
    (install / "samples" / "f0.bin").write_bytes(b"sample X")
    got = samples_survey.findings(rows, tmp_path / "absent", str(install))
    assert got[0] == "differs: f0.bin: digest differs"
    assert got[1] == "differs: f1.bin: absent"
    assert len(got) == 36
