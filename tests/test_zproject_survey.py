"""tools/zproject_survey.py: findings() on a synthetic 16-bit PGM folder, offline."""
from __future__ import annotations

import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import zproject_survey as zp


def _write_pgm(path: pathlib.Path, px: np.ndarray) -> None:
    h, w = px.shape
    path.write_bytes(f"P5\n{w} {h}\n65535\n".encode("ascii") + px.astype(">u2").tobytes())


def _planes() -> np.ndarray:
    base = np.arange(16, dtype=np.uint16).reshape(4, 4)
    return np.stack([base * 10, base * 10 + 3, base * 7 + 1])


def _make(tmp_path: pathlib.Path):
    planes = _planes()
    for i, px in enumerate(planes, start=1):
        _write_pgm(tmp_path / f"green_cam0_{i:02d}.pgm", px)
    src = [zp.md5_plane(p) for p in planes]
    ref = {
        "AVG": {"planeMd5": zp.md5_plane(zp.ij1_avg(planes))},
        "AVG@1-2": {"planeMd5": zp.md5_plane(zp.ij1_avg(planes[:2]))},
        "MAX": {"planeMd5": zp.md5_plane(planes.max(axis=0))},
    }
    return src, ref


def test_clean_folder_has_no_findings(tmp_path):
    src, ref = _make(tmp_path)
    assert zp.findings(tmp_path, ref=ref, src=src) == []


def test_rounding_helpers_on_half_means():
    planes = np.array([[[0, 2]], [[1, 3]]], dtype=np.uint16)
    assert zp.ij1_avg(planes).tolist() == [[1, 3]]
    assert zp.f64_avg(planes).tolist() == [[1, 3]]
    assert zp.banker_avg(planes).tolist() == [[0, 2]]


def test_committed_tsvs():
    assert len(zp.read_source()) == 17
    assert {"AVG", "AVG@1-2", "MAX"} <= set(zp.read_reference())


def test_missing_folder(tmp_path):
    out = zp.findings(tmp_path / "nope", ref={}, src=[])
    assert [f.split(":")[0] for f in out] == ["missing-folder"]


def test_slice_count(tmp_path):
    src, ref = _make(tmp_path)
    out = zp.findings(tmp_path, ref=ref, src=src[:2])
    assert [f.split(":")[0] for f in out] == ["slice-count"]


def test_slice_digest(tmp_path):
    src, ref = _make(tmp_path)
    src[1] = "0" * 32
    out = zp.findings(tmp_path, ref=ref, src=src)
    assert [f.split(":")[0] for f in out] == ["slice-digest"]


def test_avg_digest(tmp_path):
    src, ref = _make(tmp_path)
    ref["AVG"] = {"planeMd5": "0" * 32}
    out = zp.findings(tmp_path, ref=ref, src=src)
    assert [f.split(":")[0] for f in out] == ["avg-digest"]


def test_max_digest(tmp_path):
    src, ref = _make(tmp_path)
    ref["MAX"] = {"planeMd5": "0" * 32}
    out = zp.findings(tmp_path, ref=ref, src=src)
    assert [f.split(":")[0] for f in out] == ["max-digest"]


def test_main_check_skips_without_folder(monkeypatch, capsys):
    monkeypatch.setattr(zp, "DEFAULT_FOLDER", None)
    monkeypatch.setattr(sys, "argv", ["zproject_survey.py", "--check"])
    assert zp.main() == 0
    assert "SKIP --check:" in capsys.readouterr().err
