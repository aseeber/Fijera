"""`tools/prefs_isolation.py --check` offline: the five `findings()` tags, no JVM launched."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import prefs_isolation as pi


def _good_rows():
    return [(c, a, "prefs_dir", "x") for c, _ in pi.CONDITIONS for a in pi.ARMS]


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    monkeypatch.delenv("PYFIJI_LIVE_FIJI", raising=False)
    monkeypatch.setattr(pi, "footgun", lambda: [str(tmp_path)])


def _tags(bad):
    return sorted({b.split(":")[0] for b in bad})


def test_clean_findings():
    assert pi.findings() == []
    assert pi.findings(_good_rows()) == []


def test_main_check_declines_jjs(capsys):
    assert pi.main(["--check"]) == 0
    assert "DECLINED jjs: not run -- pass --live-jjs or set PYFIJI_LIVE_FIJI=1" in capsys.readouterr().out


def test_footgun(tmp_path):
    (tmp_path / "IJ_Prefs.txt").write_text("x", encoding="utf-8")
    assert _tags(pi.findings(_good_rows())) == ["footgun"]


def test_main_check_reports_footgun(tmp_path, capsys):
    (tmp_path / "IJ_Prefs.txt").write_text("x", encoding="utf-8")
    assert pi.main(["--check"]) == 1
    assert "FOOTGUN:" in capsys.readouterr().out


def test_missing_ref(monkeypatch, tmp_path):
    monkeypatch.setattr(pi, "REFERENCE", tmp_path / "absent.tsv")
    assert _tags(pi.findings()) == ["missing-ref"]


def test_malformed():
    assert _tags(pi.findings([*_good_rows(), ("a", "b")])) == ["malformed"]


def test_missing_arm():
    rows = _good_rows()[1:]
    bad = pi.findings(rows)
    assert _tags(bad) == ["missing-arm"]
    assert "planted/early" in bad[0]


def test_probe_error():
    rows = [*_good_rows(), ("bare", "late", "error", "boom")]
    bad = pi.findings(rows)
    assert _tags(bad) == ["probe-error"]
    assert "'boom'" in bad[0]
    assert pi.findings([*_good_rows(), ("bare", "late", "error", "<none>")]) == []
