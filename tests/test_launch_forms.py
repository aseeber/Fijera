"""Offline clause-coverage tests for `tools/launch_forms.py` (`check_clauses` seam)."""
from __future__ import annotations

import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
if str(REPO / "tools") not in sys.path:
    sys.path.insert(0, str(REPO / "tools"))

import launch_forms as lf


def _valid_rows() -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    for form, _ in lf.FORMS:
        for key in lf.PARSE_KEYS:
            rows.append(("parse", form, key, "ok"))
    for form in lf.LIVE_FORMS:
        rows.append(("live", form, "ran", "true"))
    return rows


def test_live_committed_table_has_no_findings_and_check_exits_zero(monkeypatch, capsys) -> None:
    monkeypatch.delenv("PYFIJI_LIVE_FIJI", raising=False)
    assert lf.findings() == []
    assert lf.reference_findings() == []
    assert lf.main(["--check"]) == 0
    out = capsys.readouterr().out
    assert "0 findings" in out
    assert "DECLINED parse" in out


def test_empty_rows_fires_no_rows_clause() -> None:
    issues = lf.findings(rows=[])
    assert len(issues) == 1
    assert issues[0].startswith("no-rows:")
    assert "no committed rows" in issues[0]


def test_malformed_row_fires_malformed_clause_only() -> None:
    rows_empty_cell = [*_valid_rows(), ("parse", "", "main_class", "x")]
    issues = lf.findings(rows=rows_empty_cell)
    assert len(issues) == 1
    assert issues[0].startswith("malformed row:")

    rows_short = [*_valid_rows(), ("parse", "no-script", "main_class")]
    issues_short = lf.findings(rows=rows_short)
    assert len(issues_short) == 1
    assert issues_short[0].startswith("malformed row:")

    # Empty 4th cell (value) is allowed by contract (e.g. no-script main_args).
    rows_empty_value = [
        (a, f, k, "" if (a, f, k) == ("parse", "no-script", "main_args") else v)
        for a, f, k, v in _valid_rows()
    ]
    assert lf.findings(rows=rows_empty_value) == []


def test_missing_parse_key_fires_parse_clause_only() -> None:
    form, _ = lf.FORMS[0]
    key = lf.PARSE_KEYS[0]
    rows = [r for r in _valid_rows() if r[:3] != ("parse", form, key)]
    issues = lf.findings(rows=rows)
    assert len(issues) == 1
    assert issues[0].startswith(f"parse/{form}/{key}:")


def test_missing_live_ran_fires_live_clause_only() -> None:
    form = lf.LIVE_FORMS[0]
    rows = [r for r in _valid_rows() if r[:3] != ("live", form, "ran")]
    issues = lf.findings(rows=rows)
    assert len(issues) == 1
    assert issues[0].startswith(f"live/{form}:")
