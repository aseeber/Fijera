"""Zero-Qt contracts for `--set` parsing and its override of pipeline variables.

Pipeline has no resume feature, so this file covers only the `--set` coercion and
override rules absent from the other pipeline suites.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

from pyfiji.ext import pipeline


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        ("a=-2.5", -2.5),
        ("a=true", True),
        ("a=None", None),
        ("a=~", None),
        ("a=", ""),
        ("a=x=y", "x=y"),
        ('a="q"', "q"),
        ("a=[1,2]", [1, 2]),
        ("a={b: 3}", {"b": 3}),
        ("a=007", "007"),
        ("a=1e3", 1000.0),
        (" a = v ", "v"),
    ],
)
def test_set_scalar_coercion(item: str, expected: object) -> None:
    assert pipeline.parse_cli_variables([item]) == {"a": expected}


def test_set_last_duplicate_wins_and_order_preserved() -> None:
    parsed = pipeline.parse_cli_variables(["a=1", "b=2", "a=3"])
    assert parsed == {"a": 3, "b": 2}
    assert list(parsed) == ["a", "b"]


@pytest.mark.parametrize("bad", ["novalue", "=1", " =1"])
def test_set_rejects_missing_key_or_equals(bad: str) -> None:
    with pytest.raises(ValueError, match="expected KEY=VALUE"):
        pipeline.parse_cli_variables([bad])


def test_set_unknown_variable_reference_is_rejected_before_running() -> None:
    calls: list[int] = []
    pipeline.register_step("w86_probe", lambda v=None: calls.append(1))
    try:
        spec = {"steps": [{"id": "s", "op": "w86_probe", "params": {"v": "${nope}"}}]}
        with pytest.raises(ValueError, match=r"Unknown reference '\$\{nope\}'"):
            pipeline.run_pipeline(spec)
        assert calls == []
        # Supplying it through variables (as --set does) makes the same spec valid.
        pipeline.run_pipeline(spec, variables=pipeline.parse_cli_variables(["nope=4"]))
        assert calls == [1]
    finally:
        pipeline.unregister_step("w86_probe")


def test_set_override_keeps_type_and_lands_in_provenance(tmp_path: pathlib.Path) -> None:
    seen: list[object] = []
    pipeline.register_step("w86_seen", lambda v=None: seen.append(v) or v)
    try:
        spec = {
            "variables": {"n": "base"},
            "steps": [{"id": "s", "op": "w86_seen", "params": {"v": "${n}"}}],
        }
        report = tmp_path / "deep" / "r.json"
        res = pipeline.run_pipeline(
            spec, variables=pipeline.parse_cli_variables(["n=2.5", "extra=1"]), report_path=report
        )
        assert seen == [2.5]
        assert res.provenance["variables"] == {"n": 2.5, "extra": 1}
        assert json.loads(report.read_text(encoding="utf-8"))["provenance"]["variables"]["n"] == 2.5
    finally:
        pipeline.unregister_step("w86_seen")


def test_dry_run_with_set_creates_no_output_directories(tmp_path: pathlib.Path) -> None:
    pipeline.register_step("w86_noop", lambda **kw: None)
    try:
        out = tmp_path / "nested" / "out"
        spec = {"steps": [{"id": "s", "op": "w86_noop", "params": {"output_path": "${o}/x.tif"}}]}
        res = pipeline.run_pipeline(spec, dry_run=True, variables={"o": out.as_posix()})
        assert res.dry_run is True
        assert not (tmp_path / "nested").exists()
    finally:
        pipeline.unregister_step("w86_noop")


def test_zero_pyside6() -> None:
    code = (
        "import sys; from pyfiji.ext import pipeline; "
        "pipeline.parse_cli_variables(['a=1']); "
        "sys.exit(1 if 'PySide6' in sys.modules else 0)"
    )
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
