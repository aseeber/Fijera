"""Zero-Qt contracts for `--set` parsing and its override of pipeline variables.

Pipeline has no resume feature, so this file covers only the `--set` coercion and
override rules absent from the other pipeline suites.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import numpy as np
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


def test_save_pipeline_json_serializes_numpy_scalars(tmp_path: pathlib.Path) -> None:
    spec = {"variables": {"i": np.int64(3), "f": np.float64(1.5), "b": np.bool_(True)}}
    path = pipeline.save_pipeline(spec, tmp_path / "p.json")
    assert json.loads(path.read_text(encoding="utf-8"))["variables"] == {
        "i": 3, "f": 1.5, "b": True,
    }


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), np.float64("-inf")])
def test_save_pipeline_json_rejects_non_finite(tmp_path: pathlib.Path, bad: float) -> None:
    with pytest.raises(ValueError):
        pipeline.save_pipeline({"variables": {"x": bad}}, tmp_path / "p.json")


def test_save_pipeline_json_rejects_unknown_objects(tmp_path: pathlib.Path) -> None:
    with pytest.raises(TypeError, match="not JSON serializable"):
        pipeline.save_pipeline({"variables": {"x": object()}}, tmp_path / "p.json")


def test_summarize_value_json_unwraps_numpy_and_nulls_non_finite() -> None:
    f = pipeline._summarize_value_json
    assert f(np.float64(1.5)) == 1.5 and type(f(np.float64(1.5))) is float
    assert f(np.int64(7)) == 7 and type(f(np.int64(7))) is int
    assert f(np.bool_(True)) is True
    assert f(float("nan")) is None and f(np.float64("inf")) is None
    assert f({"a": [np.float32(2.5), float("-inf")], "b": (np.int64(1),)}) == {
        "a": [2.5, None], "b": [1],
    }


def test_report_is_strict_json_with_numpy_and_non_finite(tmp_path: pathlib.Path) -> None:
    pipeline.register_step("w98_np", lambda v=None: {"n": np.float64(2.5), "bad": float("nan")})
    try:
        spec = {"steps": [{"id": "s", "op": "w98_np", "params": {"v": "${x}"}}]}
        report = tmp_path / "r.json"
        res = pipeline.run_pipeline(
            spec,
            variables={"x": float("nan"), "y": np.int64(4), "z": float("inf")},
            report_path=report,
        )
        text = report.read_text(encoding="utf-8")

        def _reject(token: str) -> None:
            raise AssertionError(f"non-standard JSON constant {token}")

        data = json.loads(text, parse_constant=_reject)
        assert data["provenance"]["variables"] == {"x": None, "y": 4, "z": None}
        assert len(data["steps"]) == 1 and data["steps"][0]["id"] == "s"
        assert data["steps"][0]["output_summary"] == {"n": 2.5, "bad": None}
        assert data["outputs"]["s"] == {"n": 2.5, "bad": None}

        # Dry-run step params also sanitize non-finite variables to strict JSON null.
        dry_report = tmp_path / "dry.json"
        pipeline.run_pipeline(
            spec,
            variables={"x": float("nan")},
            dry_run=True,
            report_path=dry_report,
        )
        dry_data = json.loads(dry_report.read_text(encoding="utf-8"), parse_constant=_reject)
        assert dry_data["steps"][0]["params"] == {"v": None}

        # Verify pipeline_result_to_dict preserves >32-item lists in provenance/artifacts without truncation.
        long_list = list(range(40))
        res.provenance["extra_items"] = long_list
        d = pipeline.pipeline_result_to_dict(res)
        assert d["provenance"]["extra_items"] == long_list
    finally:
        pipeline.unregister_step("w98_np")


def test_zero_pyside6() -> None:
    code = (
        "import sys; from pyfiji.ext import pipeline; "
        "pipeline.parse_cli_variables(['a=1']); "
        "sys.exit(1 if 'PySide6' in sys.modules else 0)"
    )
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
