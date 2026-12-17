"""`tools/dialogpos_survey.py` `findings()`: clean on the committed tables, and one planted
fault per tag (screens, center, shown, residual). The tables are faulted in memory through
`read_tsv`; the committed TSVs are never touched."""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import dialogpos_survey as ds


def _fault(monkeypatch, table, edit):
    """Make `read_tsv(table)` return rows with `edit(rows)` applied; other tables as-is."""
    real = ds.read_tsv

    def patched(name):
        rows = real(name)
        if name == table:
            edit(rows)
        return rows

    monkeypatch.setattr(ds, "read_tsv", patched)


def _screens(rows):
    for r in rows:
        if r["case"] == "env" and r["what"] == "default screen device":
            r["value"] = "\\Display9"


def _center(rows):
    next(r for r in rows if r["pred_x"] != "<no move>")["x"] = "99999"


def _shown(rows):
    rows[0]["x"] = "99999"


def _residual(rows):
    for r in rows:
        if (r["case"], r["what"]) == ("zprojection", "dialog bounds"):
            r["value"] = "9999,0 262x187"


FAULTS = {
    "screens": ("dialogpos-env.tsv", _screens),
    "center": ("dialogpos-center.tsv", _center),
    "shown": ("dialogpos-shown.tsv", _shown),
    "residual": ("stackwin-geometry.tsv", _residual),
}


def test_clean_findings_and_check_exit(capsys):
    assert ds.findings() == []
    assert ds.main(["--check"]) == 0
    assert "every comparable row agrees" in capsys.readouterr().out


@pytest.mark.parametrize("pane", sorted(FAULTS))
def test_planted_fault_fires_only_its_tag(monkeypatch, pane):
    table, edit = FAULTS[pane]
    _fault(monkeypatch, table, edit)
    found = ds.findings([pane])
    assert found
    assert {f.split(":", 1)[0] for f in found} == {pane}


def test_quiet_report_records_mismatches_without_printing(capsys):
    report = ds.Report(quiet=True)
    report.row("a", 1, 2)
    report.note("hidden")
    assert report.failures == 1
    assert report.mismatches == [("a", 1, 2)]
    assert capsys.readouterr().out == ""
