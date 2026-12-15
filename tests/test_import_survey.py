"""`tools/import_survey.py`'s `findings()` seam: clean rows say nothing, each fault a tag."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import import_survey as isv


def test_clean_report_says_nothing():
    report = isv.Report()
    report.pane = "menu"
    report.row("a row", 1, 1)
    assert isv.findings(report) == []


def test_each_pane_has_its_own_tag():
    for name in ("menu", "filter", "labels", "sequence"):
        report = isv.Report()
        report.pane = name
        report.row("planted row", 1, 2)
        got = isv.findings(report)
        assert len(got) == 1 and got[0].startswith(f"{name}: 1 ")
        assert "planted row" in got[0]


def test_failed_rows_remember_their_pane():
    report = isv.Report()
    report.pane = "labels"
    report.row("x", "a", "b")
    assert report.failed == [("labels", "x")] and report.failures == 1
