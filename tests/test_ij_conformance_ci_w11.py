"""Offline structure and report checks for the portable conformance CI step."""

import json
import re
import textwrap
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = REPO_ROOT / ".github/workflows/ij-conformance.yml"
CORPUS = REPO_ROOT / "benchmarks/macro_corpus.py"
PORTABLE_STEP = "Run and assert the portable extended subset"
PORTABLE_REPORT = "ij-conformance-portable-rows.json"
PORTABLE_IDS = (
    "15_batch_qc_summary_table",
    "25_recursion_functions_and_tables",
    "35_convolve_custom_kernel_laplacian",
    "52_dialog_image_choice_ratio",
    "73_overlay_rotate_and_transform",
    "117_ij_redirect_error_messages_capture",
    "118_ij_rename_results_table_lifecycle",
)


@pytest.fixture(scope="module")
def workflow_steps():
    raw = WORKFLOW.read_bytes()
    assert b"\r" not in raw
    assert b"\t" not in raw
    blocks = re.split(r"(?m)^      - name: ", raw.decode("utf-8"))[1:]
    return dict(block.split("\n", 1) for block in blocks)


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


def test_portable_step_runs_proven_corpus_ids(workflow_steps):
    step = workflow_steps[PORTABLE_STEP]
    guard = "${{ !(github.event_name == 'workflow_dispatch' && inputs.full_sweep) }}"
    assert f"        if: {guard}\n" in step
    assert "        shell: bash\n" in step
    assert f"          PORTABLE_REPORT: {PORTABLE_REPORT}\n" in step
    ids_block = re.search(r"(?m)^          PORTABLE_IDS: >-\n((?: {12}\S[^\n]*\n)+)", step)
    assert ids_block is not None
    ids = tuple(spec_id.strip() for spec_id in ids_block[1].strip().split(","))
    assert ids == PORTABLE_IDS
    corpus_ids = set(re.findall(r'(?m)^        id="([^"]+)",', CORPUS.read_text(encoding="utf-8")))
    assert set(ids) <= corpus_ids
    assert (
        "          python benchmarks/ij_conformance.py --jars-dir .ij-jars --core-only \\\n"
        '            --only "$PORTABLE_IDS" --out "$PORTABLE_REPORT"\n'
    ) in step


@pytest.mark.parametrize(
    ("ids", "reported_count", "classification", "error"),
    [
        pytest.param(PORTABLE_IDS[::-1], 7, "MATCH_EXACT", None, id="exact"),
        pytest.param(PORTABLE_IDS[:-1], 6, "MATCH_EXACT", "Expected 7 rows", id="missing-row"),
        pytest.param(PORTABLE_IDS, 6, "MATCH_EXACT", "reported 6", id="wrong-count"),
        pytest.param(PORTABLE_IDS[:-1] + PORTABLE_IDS[:1], 7, "MATCH_EXACT", "Duplicate spec IDs", id="duplicate"),
        pytest.param(PORTABLE_IDS[:-1] + ("other",), 7, "MATCH_EXACT", "Spec IDs differ", id="wrong-id"),
        pytest.param(PORTABLE_IDS, 7, "MATCH_CLOSE", "Expected MATCH_EXACT", id="non-exact"),
    ],
)
def test_portable_report_assertions(workflow_steps, tmp_path, monkeypatch, ids, reported_count, classification, error):
    step = workflow_steps[PORTABLE_STEP]
    body = step.split("          python - <<'PY'\n", 1)[1].split("\n          PY\n", 1)[0]
    validator = compile(textwrap.dedent(body), str(WORKFLOW), "exec")
    report = tmp_path / PORTABLE_REPORT
    rows = [{"id": spec_id, "classification": classification} for spec_id in ids]
    report.write_text(json.dumps({"n": reported_count, "rows": rows}), encoding="utf-8")
    monkeypatch.setenv("PORTABLE_IDS", ", ".join(PORTABLE_IDS))
    monkeypatch.setenv("PORTABLE_REPORT", str(report))

    if error is None:
        exec(validator, {})
    else:
        with pytest.raises(SystemExit, match=error):
            exec(validator, {})
