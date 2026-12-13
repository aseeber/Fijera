"""Offline checks for the unpatched ImageJ comparison protocol."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from pyfiji import bench_core as core

START = "===JOB_START probe==="
END = "===JOB_END probe MS=1.250 ERR===="
BODY = "METRIC value=1"
VALID = f"{START}\n{BODY}\n{END}"


@pytest.fixture
def compare(monkeypatch, tmp_path):
    jjs = tmp_path / "jjs.exe"
    jar = tmp_path / "ij-1.54p.jar"
    jjs.touch()
    jar.touch()

    def invoke(stdout=VALID, *, py_lines=(BODY,), keys=("value",), tol=1e-2, run=None):
        spec = core.MacroSpec(
            id="probe", category="test", title="probe", setup=lambda _: None,
            ijm="", check=lambda _: (True, ""), fiji_compatible=True,
            compare_keys=keys, compare_tol=tol,
        )
        result = core.MacroRunResult(
            macro_id=spec.id, category=spec.category, title=spec.title,
            passed=True, detail="", wall_ms=1, peak_kb=None,
            metrics=core.parse_metrics(list(py_lines)), logs=list(py_lines), errors=[],
        )

        def fake_run(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 0, stdout, "")

        monkeypatch.setattr(core.subprocess, "run", run or fake_run)
        return core.compare_with_headless_fiji(
            (spec,), {spec.id: result}, jjs_path=jjs, ij_jar=jar
        )

    return invoke


def test_disposable_home_and_utf8_decoding(compare):
    homes = []

    def inspect_run(cmd, **kwargs):
        home = Path(next(arg.split("=", 1)[1] for arg in cmd if arg.startswith("-J-Duser.home=")))
        assert home.is_dir() and home == Path(cmd[-1]).parent
        homes.append(home)
        assert "-J-Djava.awt.headless=true" in cmd
        assert "-J-Dfile.encoding=UTF-8" in cmd
        assert Path(cmd[cmd.index("-cp") + 1]).name == "ij-1.54p.jar"
        assert kwargs["encoding"] == "utf-8"
        assert kwargs["errors"] == "replace"
        raw = b"warning: \xff\n" + VALID.replace("ERR=", "ERR=café").encode()
        return subprocess.CompletedProcess(cmd, 0, raw.decode(kwargs["encoding"], kwargs["errors"]), "")

    for _ in range(2):
        rows, _, error = compare(run=inspect_run)
        assert error is None
        assert not rows[0].parity_ok and rows[0].match_kind is None
        assert rows[0].parity_detail == "IJ1 error: café"
        assert not homes[-1].exists()
    assert homes[0] != homes[1]


@pytest.mark.parametrize("stdout", [
    "", END, START, f"{VALID}\n{VALID}", f"{VALID}\n{END}",
    f"{START}\n{VALID}", VALID.replace("JOB_END probe", "JOB_END other"),
    VALID.replace("probe", "unknown"), f"{BODY}\n{VALID}",
    f"{VALID}\n===JOB_START broken", f"{VALID}\n===JOB_END probe===",
])
def test_incomplete_or_ambiguous_jobs_invalidate_the_run(compare, stdout):
    rows, _, error = compare(stdout)
    assert not rows and "invalid jjs output" in error


@pytest.mark.parametrize("ms", ["", ".", "1.2.3", "-1", "NaN", "Infinity", "9" * 400])
def test_bad_timings_are_reported_without_raising(compare, ms):
    rows, _, error = compare(VALID.replace("1.250", ms))
    assert not rows and "invalid jjs output" in error


@pytest.mark.parametrize("side", ["py", "ij1"])
@pytest.mark.parametrize("bad", ["METRIC value=2", "METRIC broken"])
def test_invalid_metrics_cannot_be_hidden_by_a_later_match(compare, side, bad):
    stdout = VALID.replace(BODY, f"{bad}\n{BODY}") if side == "ij1" else VALID
    rows, _, error = compare(stdout, py_lines=(bad, BODY) if side == "py" else (BODY,))
    assert error is None
    assert not rows[0].parity_ok and rows[0].match_kind is None
    assert f"{side}:" in rows[0].parity_detail


@pytest.mark.parametrize("py, ij", [
    ("NaN", "1"), ("1", "nan"), ("NaN", "NaN"), ("inf", "Infinity"),
    ("-inf", "-inf"), ("1e999", "1e999"),
])
def test_nonfinite_values_never_match(compare, py, ij):
    rows, _, error = compare(
        VALID.replace(BODY, f"METRIC value={ij}"), py_lines=(f"METRIC value={py}",)
    )
    assert error is None
    assert not rows[0].parity_ok and "nonfinite" in rows[0].parity_detail


@pytest.mark.parametrize("tol", [float("nan"), float("inf"), -1])
def test_invalid_tolerance_cannot_turn_a_difference_into_a_match(compare, tol):
    rows, _, error = compare(tol=tol, py_lines=("METRIC value=2",))
    assert error is None
    assert not rows[0].parity_ok and rows[0].match_kind is None


def test_one_inexact_metric_makes_the_entire_match_tolerance_only(compare):
    rows, _, error = compare(
        VALID.replace(BODY, f"METRIC fit=0.005\n{BODY}"),
        py_lines=("METRIC fit=0", BODY), keys=("fit", "value"),
    )
    assert error is None
    assert rows[0].parity_ok and rows[0].match_kind == "tolerance"
    assert "fit" in rows[0].parity_detail


@pytest.mark.parametrize("py, ij, kind", [
    ("1", "1.000", "exact"), ("1", "1.009", "tolerance"), ("1", "1.011", None),
    ("B03", "B03", "exact"), ("plate_A02.ome.tif", "plate_A02.ome.tif", "exact"),
    ("B03", "b03", None), ("ctrl_01.nd2", "ctrl_02.nd2", None),
])
def test_numeric_and_string_matches(compare, py, ij, kind):
    metric = f"METRIC value={ij}"
    rows, _, error = compare(
        VALID.replace(BODY, f"{metric}\n{metric}"), py_lines=(f"METRIC value={py}",)
    )
    assert error is None
    (row,) = rows
    assert row.ij1_in_jvm_ms == 1.25
    assert row.parity_ok is (kind is not None)
    assert row.match_kind == kind
    assert ("exact parity" in row.parity_detail) == (kind == "exact")
    if kind == "tolerance":
        assert "tolerance" in row.parity_detail and "0.01" in row.parity_detail
