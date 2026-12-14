"""workflows/validate_scoreboard.py: the baseline passes; each malformation is named."""
from __future__ import annotations

import copy
import json
import os
import pathlib
import subprocess
import sys

import pytest

from workflows import run as wrun, validate_scoreboard as vs

REFUSAL = ("page 1 uses TIFF compression 7, which ij1 does not read either "
           "(ImageReader.java:946-952 handles PackBits, LZW and Deflate only)")


def _baseline():
    rows = []
    for w, i, name in vs.expected_steps():
        oc, msg = "pass", ""
        if (w, i) in vs.NEEDS_NETWORK:
            oc = "needs-network"
        elif (w, i) in vs.UNGRADED:
            oc = "ungraded"
        elif (w, i) == vs.REFUSED:
            oc, msg = "refused", REFUSAL
        rows.append(dict(wf=w, idx=i, name=name, outcome=oc, observed="", message=msg))
    return {"steps": rows}


def _row(data, wf, idx):
    return next(r for r in data["steps"] if r["wf"] == wf and r["idx"] == idx)


def test_baseline_is_valid_and_derived():
    data = _baseline()
    assert vs.validate_scoreboard_data(data) == []
    assert vs.REFUSED_NAME in _row(data, *vs.REFUSED)["name"].lower()
    defs = wrun._import_defs()
    assert len(data["steps"]) == sum(len(wrun.step_names(w)) for w in defs.WORKFLOWS)
    assert any(r["wf"] == "7L" for r in data["steps"])


def test_file_and_main(tmp_path, capsys):
    p = tmp_path / "sb.json"
    p.write_text(json.dumps(_baseline()), encoding="utf-8")
    assert vs.validate_scoreboard_file(p) == []
    assert vs.main([str(p)]) == 0
    out = capsys.readouterr().out
    total = len(_baseline()["steps"])
    assert f"{total - 4}/{total - 3} graded passed ({total} total;" in out
    assert "[9.35]" in out and "[1.0]" in out and "[3.12,3.20]" in out
    _row(d := _baseline(), "2", 0)["outcome"] = "wrong"
    p.write_text(json.dumps(d), encoding="utf-8")
    assert vs.main([str(p)]) == 1
    assert "2.0" in capsys.readouterr().err


def test_unreadable_file_and_cli_exit_codes(tmp_path, capsys):
    missing = tmp_path / "nope.json"
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{", encoding="utf-8")
    assert any("nope.json" in e for e in vs.validate_scoreboard_file(missing))
    assert any("bad.json" in e for e in vs.validate_scoreboard_file(bad_json))

    assert vs.main([]) == 2
    assert vs.main(["a", "b"]) == 2
    assert vs.main([str(missing)]) == 1
    assert vs.main([str(bad_json)]) == 1
    capsys.readouterr()

    p = tmp_path / "sb.json"
    p.write_text(json.dumps(_baseline()), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    script = pathlib.Path(vs.__file__).resolve()
    proc = subprocess.run(
        [sys.executable, str(script), str(p)],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "workflows: " in proc.stdout


@pytest.mark.parametrize("bad_row", ["not-a-dict", {}, {"wf": "1"}, {"wf": "1", "idx": True}, {"wf": "1", "idx": 1.5}, {"wf": 1, "idx": 0}])
def test_malformed_step_row_rejected(bad_row):
    d = _baseline()
    d["steps"][0] = bad_row
    assert any("no usable wf/idx" in e for e in vs.validate_scoreboard_data(d))


@pytest.mark.parametrize("data", [{}, [], {"steps": {}}, {"steps": "x"}])
def test_missing_steps(data):
    assert vs.validate_scoreboard_data(data)


def test_missing_row():
    d = _baseline()
    d["steps"].remove(_row(d, "2", 0))
    assert "missing step 2.0" in vs.validate_scoreboard_data(d)


def test_duplicate_row():
    d = _baseline()
    d["steps"].append(copy.deepcopy(_row(d, "2", 0)))
    assert "duplicate step 2.0" in vs.validate_scoreboard_data(d)


def test_unexpected_row():
    d = _baseline()
    d["steps"].append(dict(wf="99", idx=0, name="x", outcome="pass"))
    assert "unexpected step 99.0" in vs.validate_scoreboard_data(d)


@pytest.mark.parametrize("bad", ["wrong", "error", "absent", "blocked", "timeout",
                                 "options-unverified"])
def test_bad_outcomes(bad):
    d = _baseline()
    _row(d, "2", 0)["outcome"] = bad
    errs = vs.validate_scoreboard_data(d)
    assert any("2.0" in e and bad in e for e in errs)


def test_unknown_outcome():
    d = _baseline()
    _row(d, "2", 0)["outcome"] = "banana"
    assert any("unrecognized outcome" in e for e in vs.validate_scoreboard_data(d))


def test_refused_at_wrong_id():
    d = _baseline()
    _row(d, "9", 34)["outcome"] = "refused"
    errs = vs.validate_scoreboard_data(d)
    assert any("9.34" in e for e in errs)


def test_refused_9_35_needs_compression_7_message():
    d = _baseline()
    _row(d, "9", 35)["message"] = "something else was refused"
    assert any("9.35" in e and "compression 7" in e for e in vs.validate_scoreboard_data(d))
    d = _baseline()
    _row(d, "9", 35)["message"] = "TIFF compression 7 not supported"
    assert any("9.35" in e and "compression 7" in e for e in vs.validate_scoreboard_data(d))
    d = _baseline()
    _row(d, "9", 35)["name"] = "specimen other.tif: open"
    assert any("9.35" in e and "name" in e for e in vs.validate_scoreboard_data(d))
    d = _baseline()
    _row(d, "9", 35)["outcome"] = "pass"
    assert any("9.35" in e for e in vs.validate_scoreboard_data(d))


@pytest.mark.parametrize("key", [("1", 0), ("3", 12), ("3", 20)])
def test_altered_special_rows(key):
    d = _baseline()
    _row(d, *key)["outcome"] = "pass"
    assert any(f"{key[0]}.{key[1]}" in e for e in vs.validate_scoreboard_data(d))
