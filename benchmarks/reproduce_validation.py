"""NOT A TRANSCRIPTION — Summarize saved public validation artifacts offline.

The manifest uses the evidence timestamps and versions in the supplied reports.
The macro template hash pins the macro specs evaluated by ij-conformance.
Artifact digests cover the original bytes, including any omitted diagnostics.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

if __package__:
    from . import ij_conformance
else:
    import ij_conformance

from pyfiji.bench_core import (
    CONTRACT_SCHEMA_VERSION,
    OUTCOME_KINDS,
    PIN_FIELDS,
    validate_result_report,
)

_HOME_PATH = re.compile(
    r"(?:[/\\]+(?:users|home|documents and settings)[/\\]+|(?:^|\s)(?:~[/\\]|/root/))",
    re.IGNORECASE,
)
_WORKFLOW_OUTCOMES = {
    "pass", "wrong", "refused", "absent", "error", "timeout", "options-unverified",
    "needs-network", "ungraded", "blocked",
}
_WORKFLOW_SKIPS = {"needs-network", "ungraded", "blocked"}
_CONTRACT_SKIPS = {"absent", "blocked", "refused"}


def _object(value, where):
    if not isinstance(value, dict):
        raise ValueError(f"{where} must be an object")
    return value


def _rows(report, key):
    rows = report.get(key)
    if not isinstance(rows, list):
        raise ValueError(f"{key} must be an array of objects")
    return [_object(row, f"{key}[{index}]") for index, row in enumerate(rows)]


def _string(record, key):
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a non-empty string")
    if _HOME_PATH.search(value):
        raise ValueError(f"{key} contains a personal home-directory path")
    return value


def _boolean(record, key):
    value = record.get(key)
    if type(value) is not bool:
        raise ValueError(f"{key} must be a boolean")
    return value


def _indexed(rows, key, identify):
    indexed = {}
    for index, row in enumerate(rows):
        try:
            item_id = identify(row)
        except ValueError as exc:
            raise ValueError(f"{key}[{index}].{exc}") from None
        if item_id in indexed:
            raise ValueError(f"{key}[{index}] has duplicate ID {item_id!r}")
        indexed[item_id] = row
    return indexed


def _index(report, rows_key, id_key):
    return _indexed(_rows(report, rows_key), rows_key, lambda row: _string(row, id_key))


def _outcomes(rows, key, allowed):
    counts = Counter(_string(row, key) for row in rows)
    if counts.keys() - allowed:
        raise ValueError(f"unsupported {key}; expected one of {', '.join(sorted(allowed))}")
    return counts


def _check_counts(report, expected, *, where="", required=False):
    for key, count in expected.items():
        if required or key in report:
            value = report.get(key)
            if type(value) is not int or value != count:
                raise ValueError(f"{where}{key} must match observed count {count}")


def _check_breakdown(report, key, observed, allowed):
    declared = _object(report.get(key), key)
    if declared.keys() - allowed or any(type(n) is not int or n < 0 for n in declared.values()):
        raise ValueError(f"{key} must contain only recognized names and nonnegative counts")
    if Counter(declared) != observed:
        raise ValueError(f"{key} must match the counts derived from the rows")


def _count_summary(counts, skip_kinds):
    return {"total": counts.total(), "counts": dict(counts),
            "skips": {k: counts[k] for k in sorted(skip_kinds) if counts[k]}}


def _workflow_id(row):
    idx = row.get("idx")
    if type(idx) is not int or idx < 0:
        raise ValueError("idx must be a nonnegative integer")
    return _string(row, "wf"), idx


def _workflows(report):
    rows = _indexed(_rows(report, "steps"), "steps", _workflow_id)
    counts = _outcomes(rows.values(), "outcome", _WORKFLOW_OUTCOMES)
    _check_counts(report, {"total": len(rows), "passed": counts["pass"]})
    generated = _string(report, "generated")
    try:
        evidence_date = datetime.fromisoformat(generated).date().isoformat()
    except ValueError:
        raise ValueError("generated must be an ISO date or timestamp") from None
    return {**_count_summary(counts, _WORKFLOW_SKIPS), "evidence_date": evidence_date}


def _corpus(report, id_key, *, declared_totals=False):
    rows = _index(report, "results", id_key)
    passed = sum(_boolean(row, "passed") for row in rows.values())
    _check_counts(report, {"total": len(rows), "passed": passed}, required=declared_totals)
    return rows, {"total": len(rows), "counts": {"pass": passed, "fail": len(rows) - passed},
                  "skips": {}}


def _macros(report):
    rows, summary = _corpus(report, "macro_id")
    if report.get("fiji_compare") is not None:
        comparison = _object(report["fiji_compare"], "fiji_compare")
        compared = _index(comparison, "rows", "macro_id")
        if compared.keys() - rows.keys():
            raise ValueError("fiji_compare.rows contains IDs absent from results")
        counts = Counter()
        for row in compared.values():
            parity_ok = _boolean(row, "parity_ok")
            skipped = _boolean(row, "skipped")
            counts["skipped" if skipped else "pass" if parity_ok else "fail"] += 1
        summary["fiji_compare"] = _count_summary(counts, {"skipped"})
    return summary


def _scripts(report):
    _, summary = _corpus(report, "script_id", declared_totals=True)
    return {**summary, "display_free": _boolean(report, "display_free")}


def _wall_ms(rows):
    times = []
    for row in rows:
        value = row.get("wall_ms")
        if type(value) not in (float, int) or not 0 <= value < math.inf:
            raise ValueError("benchmark wall_ms must be a finite nonnegative number")
        times.append(value)
    return sum(times)


def _api(report):
    suite = _string(report, "suite")
    if suite not in {"default", "all", "core", "bioimaging"}:
        raise ValueError("suite must be default, all, core, or bioimaging")
    canonical = "all_benchmarks" if suite in {"default", "all"} else "benchmarks"
    rows = _index(report, canonical, "name")
    groups = {canonical: rows}
    for key in ("benchmarks", "core_benchmarks", "bioimaging_benchmarks"):
        if key != canonical and key in report:
            alias = _index(report, key, "name")
            if any(rows.get(name) != row for name, row in alias.items()):
                raise ValueError(f"{key} must agree with {canonical}")
            if ((suite, key) in {("all", "benchmarks"), ("bioimaging", "bioimaging_benchmarks")}
                    and alias.keys() != rows.keys()):
                raise ValueError(f"{key} must cover every row in {canonical}")
            groups[key] = alias
    core_key = "benchmarks" if suite == "default" else "core_benchmarks"
    bio_key = "bioimaging_benchmarks"
    if suite in {"default", "all"} and {core_key, bio_key} <= groups.keys():
        core, bio = groups[core_key].keys(), groups[bio_key].keys()
        if core & bio or (core | bio) != rows.keys():
            raise ValueError(f"{core_key} and {bio_key} must partition {canonical}")
    totals = {"total_wall_ms": "benchmarks" if suite == "default" else canonical,
              "bioimaging_wall_ms": bio_key, "combined_wall_ms": canonical}
    _wall_ms(rows.values())
    for field, key in totals.items():
        if field in report and key in groups:
            value = report[field]
            if (type(value) not in (int, float) or not 0 <= value < math.inf
                    or not math.isclose(value, _wall_ms(groups[key].values()), abs_tol=1e-9)):
                raise ValueError(f"{field} must match the sum of {key} wall_ms values")
    _check_counts(report, {"total": len(rows)})
    return {"total": len(rows), "suite": suite, "display_free": _boolean(report, "display_free"),
            "skips": {}}


def _canaries(report):
    if report.get("canaries") is None:
        return {}
    rows = _index(report, "canaries", "name")
    counts = Counter("pass" if _boolean(row, "pass") else "fail" for row in rows.values())
    return _count_summary(counts, set())


def _classifications(report, rows):
    allowed = set(ij_conformance.CLASSIFICATIONS)
    counts = _outcomes(rows, "classification", allowed)
    _check_breakdown(report, "classification_counts", counts, allowed)
    return counts


def _raw(report):
    rows = _index(report, "rows", "id")
    _check_counts(report, {"n": len(rows)}, required=True)
    counts = _classifications(report, rows.values())
    if any(row.get("ij1_err") is not None and not isinstance(row["ij1_err"], str) for row in rows.values()):
        raise ValueError("rows[].ij1_err must be a string or null")
    skips = {kind for kind in counts if ij_conformance.contract_outcome(
        {"classification": kind})[1] == "skipped"}
    return rows, {**_count_summary(counts, skips), "canaries": _canaries(report)}


def _pins(report, fields=PIN_FIELDS):
    pins = {field: _string(report, field) for field in fields}
    try:
        if date.fromisoformat(pins["release_date"]).isoformat() != pins["release_date"]:
            raise ValueError
    except ValueError:
        raise ValueError("release_date must be ISO YYYY-MM-DD") from None
    return pins


def _contract(report):
    pins = _pins(report)
    rows = _rows(report, "results")
    if "source_split" in report and report["source_split"] != "public-derived":
        raise ValueError("source_split must be public-derived")
    for row in rows:
        _string(row, "template_id")
        _string(row, "outcome")
        if "source_split" in row and row["source_split"] != "public-derived":
            raise ValueError("results contains evidence outside the public-derived split")
    violations = validate_result_report(report)
    if violations:
        # The validator quotes values. Omit those details if they contain a private path.
        error = next((v for v in violations if not _HOME_PATH.search(v)), None)
        raise ValueError(error or "invalid contract field contains a personal home-directory path")
    _indexed(rows, "results", lambda row: (row["template_id"], row["seed"]))
    counts = Counter(row["outcome"] for row in rows)
    _check_counts(report, {"n": len(rows), "total": len(rows)})
    _string(report, "self_judging_disclosure")
    disagreement = report.get("engine_disagreement_rate")
    if type(disagreement) not in (int, float) or not 0 <= disagreement <= 1:
        raise ValueError("engine_disagreement_rate must be between 0 and 1")
    tiers = _object(report.get("tiers"), "tiers")
    if not {"imagej-verified", "fijera-trusted"} <= tiers.keys():
        raise ValueError("tiers must include imagej-verified and fijera-trusted")
    tier_rows = tier_pass = 0
    for tier in tiers.values():
        tier = _object(tier, "tiers entry")
        n, passed = tier.get("n_rows"), tier.get("pass")
        if type(n) is not int or type(passed) is not int or not 0 <= passed <= n:
            raise ValueError("tiers entries need integer counts with 0 <= pass <= n_rows")
        tier_rows += n
        tier_pass += passed
    if tier_rows != len(rows) or tier_pass != counts["pass"]:
        raise ValueError("tiers row and pass totals must match results")
    return rows, {**pins, **_count_summary(counts, _CONTRACT_SKIPS)}


def _conformance_contract(report, raw_rows):
    rows, summary = _contract(report)
    indexed = _indexed(rows, "results", lambda row: row["template_id"])
    if indexed.keys() != raw_rows.keys():
        raise ValueError("template IDs must match --conformance-raw row IDs")
    for name, row in indexed.items():
        raw = raw_rows[name]
        outcome, _ = ij_conformance.contract_outcome(raw)
        if row["outcome"] != outcome or row.get("classification", raw["classification"]) != raw["classification"]:
            raise ValueError(f"result for {name!r} disagrees with --conformance-raw")
    if "classification_counts" in report:
        _classifications(report, indexed.values())
    return {**summary, "canaries": _canaries(report)}


def _audit_result(report):
    rows, manifest = _contract(report)
    templates = defaultdict(list)
    for row in rows:
        templates[row["template_id"]].append(row["outcome"])
    counts = manifest["counts"]
    expected = {"n_templates": len(templates), "n_instances": len(rows),
                "instance_pass": counts.get("pass", 0), "env_error_instances": counts.get("env_error", 0),
                "template_pass": sum(all(v == "pass" for v in outcomes) for outcomes in templates.values())}
    _check_counts(report, expected)
    summary = _object(report.get("summary"), "summary")
    _check_counts(summary, expected, where="summary.", required=True)
    if "outcome_counts" in summary:
        _check_breakdown(summary, "outcome_counts", Counter(counts), OUTCOME_KINDS)
    return {**manifest, "templates": len(templates)}, expected


def _ci_audit(report):
    if report.get("schema_version") != CONTRACT_SCHEMA_VERSION:
        raise ValueError(f"schema_version must be {CONTRACT_SCHEMA_VERSION}")
    pins = _pins(report, ("fijera_version", "harness_version", "template_hash", "release_date"))
    gates = _index(report, "gates", "gate")
    if not gates:
        raise ValueError("gates must contain at least one gate")
    passed = sum(_boolean(gate, "ok") for gate in gates.values())
    ok = _boolean(report, "ok")
    if ok != (passed == len(gates)):
        raise ValueError("ok must agree with the gate results")

    reports = _object(report.get("reports"), "reports")
    summaries = _object(report.get("summary"), "summary")

    def summarize(value, location):
        try:
            return _audit_result(_object(value, "report"))
        except ValueError as exc:
            raise ValueError(f"{location}: {exc}") from None

    reference, expected = summarize(reports.get("reference"), "reports.reference")
    _check_counts(_object(summaries.get("reference"), "summary.reference"), expected,
                  where="summary.reference.")
    stressor_report = _object(reports.get("stressors"), "reports.stressors")
    stressors, expected = summarize(stressor_report, "reports.stressors")
    stressor_counts = {"n_mutants": expected["n_templates"], "n_instances": expected["n_instances"],
                       "passed_templates": expected["template_pass"], "passed_instances": expected["instance_pass"]}
    _check_counts(stressor_report, stressor_counts, where="reports.stressors.")
    for container, name in ((stressor_report, "stressor_summary"), (summaries, "stressors")):
        _check_counts(_object(container.get(name), name), stressor_counts, where=f"{name}.")

    cheaters = _object(reports.get("cheaters"), "reports.cheaters")
    cheater_summaries = _object(summaries.get("cheaters"), "summary.cheaters")
    hardcoded, expected = summarize(cheaters.get("hardcoded_seed0_printer"), "reports.cheaters.hardcoded_seed0_printer")
    _check_counts(_object(cheater_summaries.get("hardcoded_seed0_printer"), "summary.cheaters.hardcoded_seed0_printer"),
                  expected, where="summary.cheaters.hardcoded_seed0_printer.")
    variants = _object(cheaters.get("ij_runmacro_passthrough"), "reports.cheaters.ij_runmacro_passthrough")
    variant_summaries = _object(cheater_summaries.get("ij_runmacro_passthrough"), "summary.cheaters.ij_runmacro_passthrough")
    # Variant names are fixed by the public CI audit, independent of any model identity.
    if variants.keys() - {"static", "dynamic_shim", "dynamic_core"} or variants.keys() != variant_summaries.keys():
        raise ValueError("cheaters passthrough variants must be recognized and match the summary")
    passthrough = {}
    for name, value in variants.items():
        passthrough[name], expected = summarize(value, f"reports.cheaters.ij_runmacro_passthrough.{name}")
        _check_counts(_object(variant_summaries[name], "passthrough summary"), expected,
                      where=f"summary.cheaters.ij_runmacro_passthrough.{name}.")
    cheater_results = {"hardcoded_seed0_printer": hardcoded, "ij_runmacro_passthrough": passthrough}
    if cheaters.get("control_unguarded") is not None:
        control, _ = summarize(cheaters["control_unguarded"], "reports.cheaters.control_unguarded")
        cheater_results["control_unguarded"] = control
    return {**pins, "ok": ok, "gates": {"total": len(gates), "passed": passed},
            "reports": {"reference": reference, "stressors": stressors, "cheaters": cheater_results}}


def _load(path):
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"cannot read input ({exc.strerror}); provide a readable JSON file") from None
    try:
        report = json.loads(data)
    except (ValueError, UnicodeError) as exc:
        location = f" at line {exc.lineno}, column {exc.colno}" if isinstance(exc, json.JSONDecodeError) else ""
        raise ValueError(f"invalid JSON{location}") from None
    return _object(report, "input"), hashlib.sha256(data).hexdigest()


def _nonnegative_tolerance(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("expected a finite, nonnegative tolerance")
    return number


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build an offline manifest from public validation JSON.")
    validators = {"workflows": _workflows, "macros": _macros, "scripts": _scripts, "api": _api,
                  "conformance-raw": _raw, "conformance-contract": _conformance_contract, "ci-audit": _ci_audit}
    for name in validators:
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--source-sha", required=True, help="Full Git commit SHA of the evidence source")
    parser.add_argument("--classpath-profile", required=True, help="Named classpath profile used by ij-conformance")
    parser.add_argument("--abs-tol", type=_nonnegative_tolerance, default=ij_conformance.ABS_TOL)
    parser.add_argument("--rel-tol", type=_nonnegative_tolerance, default=ij_conformance.REL_TOL)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        _string({"--classpath-profile": args.classpath_profile}, "--classpath-profile")
    except ValueError as exc:
        parser.error(str(exc))
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.+:-]*", args.classpath_profile):
        parser.error("--classpath-profile must be a profile name")
    if not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", args.source_sha):
        parser.error("--source-sha must be a full hexadecimal Git commit SHA")
    artifacts = {}
    raw_rows = {}
    for name, validate in validators.items():
        key = name.replace("-", "_")
        path = getattr(args, key)
        try:
            if path.resolve() == args.out.resolve():
                raise ValueError("--out must differ from the input file")
            report, digest = _load(path)
            if name == "conformance-raw":
                raw_rows, summary = _raw(report)
            elif name == "conformance-contract":
                summary = _conformance_contract(report, raw_rows)
            else:
                summary = validate(report)
        except (ValueError, OSError) as exc:
            parser.error(f"--{name}: {exc}")
        artifacts[key] = {"sha256": digest, **summary}

    manifest = {"schema_version": "1.0", "source_sha": args.source_sha.lower(),
                "classpath_profile": args.classpath_profile,
                "macro_template_hash": artifacts["conformance_contract"]["template_hash"],
                "numeric_tolerances": {"absolute": args.abs_tol, "relative": args.rel_tol},
                "artifacts": artifacts}
    try:
        args.out.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    except OSError as exc:
        parser.error(f"--out: cannot write manifest ({exc.strerror})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
