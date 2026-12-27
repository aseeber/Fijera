"""Offline structure and report checks for the portable conformance manifest and CI step."""

import ast
import copy
import json
import re
import textwrap
from pathlib import Path

import pytest

from pyfiji.bench_core import CONTRACT_SCHEMA_VERSION, validate_result_report

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = REPO_ROOT / ".github/workflows/ij-conformance.yml"
CORPUS = REPO_ROOT / "benchmarks/macro_corpus.py"
RUNNER = REPO_ROOT / "benchmarks/ij_conformance.py"
MANIFEST_PATH = REPO_ROOT / "benchmarks/ij_portable.json"
PORTABLE_STEP = "Run and assert the portable extended subset"
PORTABLE_REPORT = "ij-conformance-portable-rows.json"
PORTABLE_CONTRACT = "ij-conformance-portable-contract.json"
STAGES = ("core", "extended_initial", "stage_a", "stage_b_staged")
EXCLUDED_NUMBERS = ("39", "60", "75", "80")


def _core_subset():
    """``CORE_SUBSET`` read from the runner's source, without importing it."""
    tree = ast.parse(RUNNER.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CORE_SUBSET" for t in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise AssertionError("CORE_SUBSET not found in benchmarks/ij_conformance.py")


def _corpus_ids():
    return set(re.findall(r'(?m)^        id="([^"]+)",', CORPUS.read_text(encoding="utf-8")))


def _number(spec_id):
    return spec_id.split("_", 1)[0]


def manifest_problems(manifest, corpus_ids, core_subset):
    """Every way ``manifest`` fails to partition the portable candidates cleanly."""
    out = []
    counts = manifest.get("expected_counts")
    if manifest.get("expected_classification") != "MATCH_EXACT":
        out.append(f"expected_classification must be MATCH_EXACT, got {manifest.get('expected_classification')!r}")
    if not all(isinstance(manifest.get(stage), list) for stage in STAGES):
        return [*out, "every stage must be a list"]
    if not isinstance(counts, dict):
        return [*out, "expected_counts must be a dict"]

    want = {
        **{stage: len(manifest[stage]) for stage in STAGES},
        "active_extended": len(manifest["extended_initial"]) + len(manifest["stage_a"]),
        "active_total": len(manifest["core"]) + len(manifest["extended_initial"]) + len(manifest["stage_a"]),
    }
    for key, value in want.items():
        if counts.get(key) != value:
            out.append(f"expected_counts[{key!r}] is {counts.get(key)!r}, manifest has {value}")
    if set(counts) != set(want):
        out.append(f"expected_counts keys differ: {sorted(set(counts) ^ set(want))}")

    if tuple(manifest["core"]) != tuple(core_subset):
        out.append("core must equal ij_conformance.CORE_SUBSET")
    every = [spec_id for stage in STAGES for spec_id in manifest[stage]]
    duplicates = sorted({i for i in every if every.count(i) > 1})
    if duplicates:
        out.append(f"IDs repeated within or across stages: {duplicates}")
    unknown = sorted(set(every) - set(corpus_ids))
    if unknown:
        out.append(f"IDs missing from macro_corpus.py: {unknown}")
    excluded = sorted(i for i in every if _number(i) in EXCLUDED_NUMBERS)
    if excluded:
        out.append(f"excluded specs present: {excluded}")
    return out


@pytest.fixture(scope="module")
def manifest():
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def workflow_steps():
    raw = WORKFLOW.read_bytes()
    assert b"\r" not in raw
    assert b"\t" not in raw
    blocks = re.split(r"(?m)^      - name: ", raw.decode("utf-8"))[1:]
    return dict(block.split("\n", 1) for block in blocks)


# ----------------------------------------------------------------------------- manifest


def test_manifest_is_lf_and_partitions_the_portable_candidates(manifest):
    assert b"\r" not in MANIFEST_PATH.read_bytes()
    assert manifest_problems(manifest, _corpus_ids(), _core_subset()) == []

    counts = manifest["expected_counts"]
    for stage in STAGES:
        assert len(manifest[stage]) == counts[stage]
    assert counts["active_extended"] == counts["extended_initial"] + counts["stage_a"]
    assert counts["active_total"] == counts["core"] + counts["active_extended"]
    assert manifest["core"] == list(_core_subset())
    assert manifest["expected_classification"] == "MATCH_EXACT"


def test_manifest_keeps_the_nonportable_specs_out(manifest):
    corpus = _corpus_ids()
    excluded = {i for i in corpus if _number(i) in EXCLUDED_NUMBERS}
    assert len(excluded) == 4
    every = {i for stage in STAGES for i in manifest[stage]}
    assert not every & excluded


def _mutations():
    def duplicate_across_stages(m):
        m["stage_b_staged"].append(m["stage_a"][0])
        m["expected_counts"]["stage_b_staged"] += 1

    def bad_counts(m):
        m["expected_counts"]["active_total"] += 1

    def unknown_id(m):
        m["stage_a"][0] = "999_not_in_the_corpus"

    def excluded_present(m):
        m["stage_a"].append(next(i for i in _corpus_ids() if _number(i) == "60"))

    def non_exact(m):
        m["expected_classification"] = "MATCH_CLOSE"

    def core_drift(m):
        m["core"] = m["core"][::-1]

    return [
        pytest.param(duplicate_across_stages, "repeated", id="duplicate-across-stages"),
        pytest.param(bad_counts, "expected_counts", id="bad-expected-counts"),
        pytest.param(unknown_id, "missing from macro_corpus", id="unknown-id"),
        pytest.param(excluded_present, "excluded specs present", id="excluded-present"),
        pytest.param(non_exact, "expected_classification", id="non-exact-classification"),
        pytest.param(core_drift, "CORE_SUBSET", id="core-drift"),
    ]


@pytest.mark.parametrize(("mutate", "needle"), _mutations())
def test_malformed_manifests_are_rejected(manifest, mutate, needle):
    broken = copy.deepcopy(manifest)
    mutate(broken)
    problems = manifest_problems(broken, _corpus_ids(), _core_subset())
    assert any(needle in problem for problem in problems), problems


# ----------------------------------------------------------------------------- workflow


def test_pinned_jars_canaries_and_existing_sweep(workflow_steps):
    assert workflow_steps["Fetch and verify the pinned ImageJ jars"] == (
        "        run: |\n"
        "          python benchmarks/ij_conformance.py --fetch-jars .ij-jars\n\n"
    )
    assert workflow_steps["Run the fatal canaries"] == (
        "        run: |\n"
        "          python benchmarks/ij_conformance.py --jars-dir .ij-jars --core-only --canaries\n\n"
    )

    sweep = workflow_steps["Run the conformance sweep"]
    assert "FULL_SWEEP: ${{ github.event_name == 'workflow_dispatch' && inputs.full_sweep }}" in sweep
    assert 'if [ "${FULL_SWEEP}" = "true" ]; then' in sweep
    full, core = sweep.replace("\\\n", "").split("          else\n")
    command = "python benchmarks/ij_conformance.py --jars-dir .ij-jars --core-only"
    assert f"{command} --full --workers 4 --contract-out ij-conformance-report.json" in " ".join(full.split())
    assert f"{command} --core-subset --contract-out ij-conformance-report.json" in " ".join(core.split())
    assert "validate_result_report" in workflow_steps["Assert the report is a valid contract v1.0 result report"]


def test_workflow_triggers_watch_the_manifest_and_the_validator():
    yaml = pytest.importorskip("yaml")
    workflow_text = WORKFLOW.read_text(encoding="utf-8")
    parsed = yaml.safe_load(workflow_text)
    on = parsed["on"] if "on" in parsed else parsed[True]
    for trigger in ("push", "pull_request"):
        paths = on[trigger]["paths"]
        for path in (
            "src/pyfiji/ij1/**",
            "src/pyfiji/bench_core.py",
            "benchmarks/ij_conformance.py",
            "benchmarks/ij_portable.json",
            "benchmarks/macro_corpus.py",
            ".github/workflows/ij-conformance.yml",
        ):
            assert path in paths, (trigger, path)

    steps = parsed["jobs"]["ij-conformance"]["steps"]
    uploads = [
        s
        for s in steps
        if re.fullmatch(r"actions/upload-artifact@[0-9a-f]{40}", str(s.get("uses", "")))
    ]
    assert uploads, "missing SHA-pinned actions/upload-artifact step"
    assert re.search(r"uses:\s+actions/upload-artifact@[0-9a-f]{40}\s+#\s*v4\b", workflow_text)
    names = [s["with"]["name"] for s in uploads]
    assert len(set(names)) == len(names), "upload-artifact@v4 fails on a repeated artifact name"
    uploaded = "\n".join(s["with"]["path"] for s in uploads)
    for report in ("ij-conformance-report.json", PORTABLE_REPORT, PORTABLE_CONTRACT):
        assert report in uploaded


def test_portable_step_reads_the_manifest_and_skips_the_full_sweep(workflow_steps):
    step = workflow_steps[PORTABLE_STEP]
    guard = "${{ !(github.event_name == 'workflow_dispatch' && inputs.full_sweep) }}"
    assert f"        if: {guard}\n" in step
    assert "        shell: bash\n" in step
    assert "          PORTABLE_MANIFEST: benchmarks/ij_portable.json\n" in step
    assert f"          PORTABLE_REPORT: {PORTABLE_REPORT}\n" in step
    assert f"          PORTABLE_CONTRACT: {PORTABLE_CONTRACT}\n" in step
    assert 'm["extended_initial"] + m["stage_a"]' in step
    assert (
        "          python benchmarks/ij_conformance.py --jars-dir .ij-jars --core-only --workers 4 \\\n"
        '            --only "$PORTABLE_IDS" --out "$PORTABLE_REPORT" --contract-out "$PORTABLE_CONTRACT"\n'
    ) in step


# ----------------------------------------------------------------------------- report validator


def _contract(ids):
    return {
        "schema_version": CONTRACT_SCHEMA_VERSION,
        "harness_version": "test",
        "fijera_version": "test",
        "template_hash": "sha256:test",
        "evidence_tier": "imagej-verified",
        "release_date": "2026-01-01",
        "results": [{"template_id": i, "seed": 0, "outcome": "pass", "metrics": {}} for i in ids],
    }


def _active_ids(manifest):
    return manifest["extended_initial"] + manifest["stage_a"]


def _cases():
    def exact(ids):
        return list(ids), len(ids), "MATCH_EXACT", _contract(ids), None

    def missing_row(ids):
        return ids[:-1], len(ids) - 1, "MATCH_EXACT", _contract(ids), f"Expected {len(ids)} rows"

    def wrong_count(ids):
        return list(ids), len(ids) - 1, "MATCH_EXACT", _contract(ids), "reported"

    def duplicate(ids):
        return [*ids[:-1], ids[0]], len(ids), "MATCH_EXACT", _contract(ids), "Duplicate spec IDs"

    def wrong_id(ids):
        return [*ids[:-1], "other"], len(ids), "MATCH_EXACT", _contract(ids), "Spec IDs differ"

    def non_exact(ids):
        return list(ids), len(ids), "MATCH_CLOSE", _contract(ids), "Expected MATCH_EXACT"

    def bad_contract(ids):
        contract = _contract(ids)
        del contract["schema_version"]
        return list(ids), len(ids), "MATCH_EXACT", contract, "validate_result_report"

    return {
        "exact": exact,
        "missing-row": missing_row,
        "wrong-count": wrong_count,
        "duplicate": duplicate,
        "wrong-id": wrong_id,
        "non-exact": non_exact,
        "invalid-contract": bad_contract,
    }


@pytest.mark.parametrize("case", list(_cases()))
def test_portable_report_assertions(workflow_steps, manifest, tmp_path, monkeypatch, case):
    step = workflow_steps[PORTABLE_STEP]
    body = step.split("          python - <<'PY'\n", 1)[1].split("\n          PY\n", 1)[0]
    validator = compile(textwrap.dedent(body), str(WORKFLOW), "exec")

    expected = _active_ids(manifest)
    assert len(expected) == manifest["expected_counts"]["active_extended"]
    ids, reported, classification, contract, error = _cases()[case](expected)
    report = tmp_path / PORTABLE_REPORT
    rows = [{"id": spec_id, "classification": classification} for spec_id in ids]
    report.write_text(json.dumps({"n": reported, "rows": rows}), encoding="utf-8")
    contract_path = tmp_path / PORTABLE_CONTRACT
    contract_path.write_text(json.dumps(contract), encoding="utf-8")
    monkeypatch.setenv("PORTABLE_MANIFEST", str(MANIFEST_PATH))
    monkeypatch.setenv("PORTABLE_REPORT", str(report))
    monkeypatch.setenv("PORTABLE_CONTRACT", str(contract_path))

    if error is None:
        exec(validator, {})
    else:
        with pytest.raises(SystemExit, match=error):
            exec(validator, {})


def test_contract_fixture_is_itself_valid(manifest):
    assert validate_result_report(_contract(_active_ids(manifest))) == []
