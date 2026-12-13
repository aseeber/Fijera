"""Offline checks using the JSON shapes emitted by the public validation tools."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from copy import deepcopy

import pytest

from benchmarks import ij_conformance, reproduce_validation

SOURCE_SHA = "a1" * 20
TEMPLATE_HASH = "sha256:" + "b2" * 32


def _report(rows, *, conformance=False):
    verified = len(rows) if conformance else 0
    trusted = len(rows) - verified
    passed = sum(row["outcome"] == "pass" for row in rows)
    return {
        "schema_version": "1.0",
        "fijera_version": "0.5.0",
        "harness_version": "ij-conformance-1.0.0" if conformance else "0.2.0-ci",
        "evidence_tier": "imagej-verified" if conformance else "fijera-trusted",
        "template_hash": TEMPLATE_HASH,
        "release_date": "2026-12-11",
        "tiers": {"imagej-verified": {"n_rows": verified, "pass": passed if conformance else 0},
                  "fijera-trusted": {"n_rows": trusted, "pass": passed if not conformance else 0}},
        "self_judging_disclosure": "Audit fixture with synthetic outcomes.",
        "engine_disagreement_rate": 0.0,
        "results": rows,
    }


def _audit_report(outcome):
    rows = [{"template_id": "template-a", "seed": seed, "outcome": outcome,
             "source_split": "public-derived", "metrics": {}} for seed in (3, 7)]
    summary = {"n_templates": 1, "n_instances": 2, "template_pass": int(outcome == "pass"),
               "instance_pass": 2 * int(outcome == "pass"), "env_error_instances": 0}
    return {**_report(rows), "n_templates": 1, "summary": {**summary, "outcome_counts": {outcome: 2}},
            "model": {"id": "PRIVATE_MODEL_MARKER"}, "model_score": 0.42}


@pytest.fixture
def evidence():
    reference = _audit_report("pass")
    hardcoded = _audit_report("wrong")
    passthrough = _audit_report("blocked")
    stressor_summary = {"n_mutants": 1, "n_instances": 2, "passed_templates": 0, "passed_instances": 0}
    stressors = {**_audit_report("wrong"), "stressor_summary": stressor_summary}
    cheater_summary = {"hardcoded_seed0_printer": hardcoded["summary"],
                       "ij_runmacro_passthrough": {"dynamic_shim": passthrough["summary"]}}
    audit = {
        "schema_version": "1.0",
        "fijera_version": "0.5.0",
        "harness_version": "0.2.0-ci",
        "template_hash": TEMPLATE_HASH,
        "release_date": "2026-12-11",
        "ok": True,
        "gates": [{"gate": "reference.validate_result_report", "ok": True, "detail": "ok"}],
        "summary": {"reference": reference["summary"], "cheaters": cheater_summary, "stressors": stressor_summary},
        "reports": {"reference": reference, "stressors": stressors,
                    "cheaters": {"hardcoded_seed0_printer": hardcoded, "control_unguarded": None,
                                 "ij_runmacro_passthrough": {"dynamic_shim": passthrough}}},
    }
    canaries = [{"name": "invalid-command", "pass": True}]
    classifications = {"MATCH_EXACT": 1, "NOT_ARBITRABLE_FIJERA_EXT": 1}
    contract = _report([
        {"template_id": "one", "seed": 0, "outcome": "pass", "classification": "MATCH_EXACT", "metrics": {}},
        {"template_id": "two", "seed": 0, "outcome": "blocked", "classification": "NOT_ARBITRABLE_FIJERA_EXT",
         "metrics": {}},
    ], conformance=True)
    contract["tiers"]["imagej-verified"]["n_rows"] = 1
    contract["tiers"]["fijera-trusted"]["n_rows"] = 1
    contract.update(n=2, classification_counts=classifications, canaries=canaries)
    core, bio = {"name": "core", "wall_ms": 1.0}, {"name": "bio", "wall_ms": 2.0}
    return {
        "workflows": {"generated": "2026-12-12 18:23", "steps": [
            {"wf": "1", "idx": 0, "outcome": "pass"}, {"wf": "2", "idx": 0, "outcome": "needs-network"},
        ]},
        "macros": {"results": [{"macro_id": "one", "passed": True}, {"macro_id": "two", "passed": False}],
                   "fiji_compare": {"rows": [{"macro_id": "one", "skipped": True, "parity_ok": False}]}},
        "scripts": {"results": [{"script_id": "one", "passed": True}], "total": 1, "passed": 1,
                    "display_free": True},
        "api": {"suite": "all", "display_free": True, "all_benchmarks": [core, bio],
                "benchmarks": [core, bio], "core_benchmarks": [core], "bioimaging_benchmarks": [bio],
                "total_wall_ms": 3.0, "bioimaging_wall_ms": 2.0, "combined_wall_ms": 3.0},
        "conformance-raw": {"n": 2, "classification_counts": classifications, "canaries": canaries,
                            "rows": [{"id": "one", "classification": "MATCH_EXACT"},
                                     {"id": "two", "classification": "NOT_ARBITRABLE_FIJERA_EXT"}]},
        "conformance-contract": contract,
        "ci-audit": audit,
    }


def _write_evidence(directory, evidence):
    args = ["--source-sha", SOURCE_SHA, "--classpath-profile", "core-only:pinned"]
    for name, report in evidence.items():
        path = directory / f"{name}.json"
        path.write_bytes(json.dumps(report).encode("utf-8") + b"\n")
        args.extend((f"--{name}", str(path)))
    out = directory / "manifest.json"
    return [*args, "--out", str(out)], out


def test_manifest_is_deterministic_and_uses_saved_evidence(tmp_path, evidence):
    win_home = "C:" + "\\" + "Users\\fixture\\local.tif"
    evidence["workflows"]["steps"][0]["observed"] = f"failure near {win_home}"
    evidence["conformance-raw"]["rows"][0]["ij1_stderr_head"] = "read /home/fixture/local.tif"
    args, out = _write_evidence(tmp_path, evidence)
    assert reproduce_validation.main(args) == 0
    original = out.read_bytes()
    assert reproduce_validation.main(args) == 0
    assert out.read_bytes() == original
    assert b"local.tif" not in original
    assert b"PRIVATE_MODEL_MARKER" not in original
    assert b"model" not in original
    assert b"score" not in original
    manifest = json.loads(original)
    assert manifest["source_sha"] == SOURCE_SHA
    assert manifest["classpath_profile"] == "core-only:pinned"
    assert manifest["macro_template_hash"] == TEMPLATE_HASH
    assert manifest["numeric_tolerances"] == {"absolute": ij_conformance.ABS_TOL, "relative": ij_conformance.REL_TOL}
    artifacts = manifest["artifacts"]
    assert len(artifacts) == len(evidence)
    for name in evidence:
        assert artifacts[name.replace("-", "_")]["sha256"] == hashlib.sha256(
            (tmp_path / f"{name}.json").read_bytes()).hexdigest()
    assert artifacts["api"]["total"] == 2
    assert artifacts["macros"]["counts"] == {"pass": 1, "fail": 1}
    assert artifacts["macros"]["fiji_compare"]["skips"] == {"skipped": 1}
    assert artifacts["scripts"]["total"] == 1
    assert artifacts["workflows"]["skips"] == {"needs-network": 1}
    assert artifacts["workflows"]["evidence_date"] == "2026-12-12"
    raw = artifacts["conformance_raw"]
    assert raw["skips"] == {"NOT_ARBITRABLE_FIJERA_EXT": 1}
    assert raw["canaries"]["counts"] == {"pass": 1}
    contract = artifacts["conformance_contract"]
    assert contract["release_date"] == "2026-12-11"
    assert contract["fijera_version"] == "0.5.0"
    assert contract["harness_version"] == "ij-conformance-1.0.0"
    audit = artifacts["ci_audit"]
    assert audit["harness_version"] == "0.2.0-ci"
    assert audit["gates"] == {"passed": 1, "total": 1}
    assert audit["reports"]["reference"]["total"] == 2
    assert audit["reports"]["reference"]["templates"] == 1


def _reject(tmp_path, evidence, capsys, expected):
    args, out = _write_evidence(tmp_path, evidence)
    with pytest.raises(SystemExit) as result:
        reproduce_validation.main(args)
    assert result.value.code == 2
    assert not out.exists()
    error = capsys.readouterr().err
    assert expected in error
    return error


@pytest.mark.parametrize(("artifact", "field", "value", "expected"), [
    ("scripts", "total", 2, "--scripts: total must match observed count 1"),
    ("scripts", "passed", True, "--scripts: passed must match observed count 1"),
    ("conformance-raw", "n", 3, "--conformance-raw: n must match observed count 2"),
    ("conformance-contract", "n", 3, "--conformance-contract: n must match observed count 2"),
    ("conformance-raw", "classification_counts", {"MATCH_EXACT": 2}, "classification_counts must match"),
    ("ci-audit", "ok", False, "--ci-audit: ok must agree with the gate results"),
    ("api", "total_wall_ms", 6.0, "total_wall_ms must match the sum of all_benchmarks wall_ms values"),
])
def test_rejects_mismatched_counts(tmp_path, evidence, capsys, artifact, field, value, expected):
    evidence[artifact][field] = value
    _reject(tmp_path, evidence, capsys, expected)


@pytest.mark.parametrize(("artifact", "rows"), [
    ("workflows", "steps"), ("macros", "results"), ("scripts", "results"), ("api", "all_benchmarks"),
    ("conformance-raw", "rows"), ("conformance-contract", "results"), ("ci-audit", "gates"),
])
def test_rejects_duplicate_id_inside_suite(tmp_path, evidence, capsys, artifact, rows):
    evidence[artifact][rows].append(deepcopy(evidence[artifact][rows][0]))
    _reject(tmp_path, evidence, capsys, "has duplicate ID")


def test_default_api_suite_uses_combined_rows_and_core_total(tmp_path, evidence):
    api = evidence["api"]
    api.update(suite="default", benchmarks=api.pop("core_benchmarks"), total_wall_ms=1.0)
    args, out = _write_evidence(tmp_path, evidence)
    assert reproduce_validation.main(args) == 0
    assert json.loads(out.read_bytes())["artifacts"]["api"]["total"] == 2


@pytest.mark.parametrize(("field", "value", "expected"), [
    ("seed", 3, "duplicate ID"), ("seed", True, "seed must be an int"),
    ("metrics", [], "metrics must be a dict"),
    ("source_split", "fresh-heldout", "outside the public-derived split"),
])
def test_validates_nested_audit_runs(tmp_path, evidence, capsys, field, value, expected):
    evidence["ci-audit"]["reports"]["cheaters"]["ij_runmacro_passthrough"]["dynamic_shim"]["results"][1][field] = value
    error = _reject(tmp_path, evidence, capsys, expected)
    assert "--ci-audit: reports.cheaters.ij_runmacro_passthrough.dynamic_shim" in error


def test_rejects_conflicting_audit_summary(tmp_path, evidence, capsys):
    evidence["ci-audit"]["summary"]["reference"] = {"n_instances": 23}
    _reject(tmp_path, evidence, capsys, "summary.reference.n_instances must match observed count 2")


def test_rejects_inconsistent_conformance_pair(tmp_path, evidence, capsys):
    evidence["conformance-contract"]["results"][1]["template_id"] = "different"
    _reject(tmp_path, evidence, capsys, "template IDs must match --conformance-raw row IDs")


@pytest.mark.parametrize("path", ["C:" + "\\" + "Users\\fixture\\local.tif", "/home/fixture/local.tif", "/Users/fixture/local.tif"])
def test_rejects_personal_path_in_manifest_metadata(tmp_path, evidence, capsys, path):
    evidence["conformance-contract"]["harness_version"] = path
    error = _reject(tmp_path, evidence, capsys, "harness_version contains a personal home-directory path")
    assert path not in error


def test_missing_required_option_and_unreadable_input(tmp_path, evidence, capsys):
    args, out = _write_evidence(tmp_path, evidence)
    start = args.index("--scripts")
    with pytest.raises(SystemExit, match="2"):
        reproduce_validation.main(args[:start] + args[start + 2:])
    assert "following arguments are required: --scripts" in capsys.readouterr().err
    (tmp_path / "scripts.json").unlink()
    with pytest.raises(SystemExit, match="2"):
        reproduce_validation.main(args)
    assert "--scripts: cannot read input" in capsys.readouterr().err
    assert not out.exists()


def test_cli_invocation(tmp_path, evidence):
    args, out = _write_evidence(tmp_path, evidence)
    result = subprocess.run(
        [sys.executable, "-B", "-m", "benchmarks.reproduce_validation", *args,
         "--abs-tol", "0.002", "--rel-tol", "0.03"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == 0, result.stderr
    manifest = json.loads(out.read_bytes())
    assert manifest["numeric_tolerances"] == {"absolute": 0.002, "relative": 0.03}
