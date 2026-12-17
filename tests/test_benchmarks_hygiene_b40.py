"""Tests for Batch 40 expanded display-free benchmark suite and repository hygiene."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks import api_bench

CORE_NAMES = {
    "to_numpy_zero_copy",
    "tiff_virtual_stack_o1",
    "labels_rois_roundtrip",
    "save_ome_tiff",
    "run_batch_folder",
}

BIOIMAGING_NAMES = {
    "colocalize",
    "track_spots",
    "deconvolve_rl",
    "segment_nuclei",
    "stitch_grid",
    "morphology3d",
    "pipeline",
    "optical_flow",
    "smlm_localize",
    "kymograph_orientation",
    "volumes_3d",
    "denoise_edof",
    "timeseries",
    "pathology",
    "morphometry",
    "classify",
    "fourier",
}

ALL_NAMES = CORE_NAMES | BIOIMAGING_NAMES


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(REPO_ROOT / "src"), str(REPO_ROOT)]
    )
    return env


def _assert_rows_valid(rows: list[dict], expected_names: set[str]) -> None:
    assert {r["name"] for r in rows} == expected_names
    assert len(rows) == len(expected_names)
    for row in rows:
        assert row["wall_ms"] >= 0.0
        assert row["peak_kb"] >= 0.0
        assert isinstance(row["operation"], str) and row["operation"]
        assert isinstance(row["throughput"], str) and row["throughput"]
        assert isinstance(row["detail"], str) and row["detail"]


_SCRIPT = REPO_ROOT / "benchmarks" / "api_bench.py"
_FRESH_PROBE = (
    "import sys; "
    "from benchmarks import api_bench; "
    "p = api_bench.run_all_benchmarks(suite='all'); "
    "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]; "
    "assert not qt, f'Unexpected PySide6 imports: {qt}'; "
    "assert p['display_free'] is True; "
    "assert len(p['benchmarks']) == 22"
)
_POOLED: dict[str, object] = {}


def _argv_for(item) -> list[str] | None:
    name = item.originalname
    if name == "test_cli_json_suites_and_zero_pyside6_in_subprocess":
        return [sys.executable, str(_SCRIPT), *item.callspec.params["suite_args"], "--json"]
    if name == "test_fresh_subprocess_imports_zero_pyside6_across_all_suites":
        return [sys.executable, "-c", _FRESH_PROBE]
    if name == "test_cli_json_file_output_and_format_markdown_table":
        return [sys.executable, str(_SCRIPT), "--suite", "default", "--json", "{OUT}"]
    return None


def _run(argv: list[str]):
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out_json = pathlib.Path(tmp) / "bench_all.json"
            argv = [str(out_json) if a == "{OUT}" else a for a in argv]
            proc = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                env=_subprocess_env(),
                timeout=60,
            )
            text = out_json.read_text(encoding="utf-8") if out_json.exists() else None
            return proc, text
    except Exception as exc:  # re-raised in the owning test
        return exc


def _probe(request):
    """Run this module's *selected* subprocess probes concurrently, once; `-k` runs only those."""
    if not _POOLED:
        jobs = {
            it.nodeid: argv
            for it in request.session.items
            if getattr(it, "module", None) is request.module
            and (argv := _argv_for(it)) is not None
        }
        with ThreadPoolExecutor(max_workers=4) as pool:
            _POOLED.update(zip(jobs, pool.map(_run, jobs.values()), strict=True))
    result = _POOLED[request.node.nodeid]
    if isinstance(result, Exception):
        raise result
    return result


@pytest.fixture(scope="module")
def payloads() -> dict[str, dict]:
    """One in-process run per suite, shared by every in-process assertion."""
    return {
        "default": api_bench.run_all_benchmarks(suite="default"),
        "core": api_bench.run_core_benchmarks(),
        "bioimaging": api_bench.run_bioimaging_benchmarks(),
        "all": api_bench.run_all_benchmarks(suite="all"),
    }


def test_python_api_default_core_bioimaging_and_all_suites(payloads):
    default_payload = payloads["default"]
    assert default_payload["display_free"] is True
    assert default_payload["suite"] == "default"
    _assert_rows_valid(default_payload["benchmarks"], CORE_NAMES)
    _assert_rows_valid(default_payload["bioimaging_benchmarks"], BIOIMAGING_NAMES)
    _assert_rows_valid(default_payload["all_benchmarks"], ALL_NAMES)
    assert default_payload["total_wall_ms"] > 0.0
    assert default_payload["bioimaging_wall_ms"] > 0.0
    assert default_payload["combined_wall_ms"] == pytest.approx(
        default_payload["total_wall_ms"] + default_payload["bioimaging_wall_ms"]
    )

    core_payload = payloads["core"]
    assert core_payload["display_free"] is True
    assert core_payload["suite"] == "core"
    _assert_rows_valid(core_payload["benchmarks"], CORE_NAMES)

    bio_payload = payloads["bioimaging"]
    assert bio_payload["display_free"] is True
    assert bio_payload["suite"] == "bioimaging"
    _assert_rows_valid(bio_payload["benchmarks"], BIOIMAGING_NAMES)

    all_payload = payloads["all"]
    assert all_payload["display_free"] is True
    assert all_payload["suite"] == "all"
    _assert_rows_valid(all_payload["benchmarks"], ALL_NAMES)
    _assert_rows_valid(all_payload["bioimaging_benchmarks"], BIOIMAGING_NAMES)
    _assert_rows_valid(all_payload["all_benchmarks"], ALL_NAMES)

    with pytest.raises(ValueError, match="Unsupported benchmark suite"):
        api_bench.run_all_benchmarks(suite="unknown")


@pytest.mark.parametrize(
    ("suite_args", "expected_names", "expected_suite"),
    [
        ([], CORE_NAMES, "default"),
        (["--suite", "default"], CORE_NAMES, "default"),
        (["--suite", "core"], CORE_NAMES, "core"),
        (["--suite", "bioimaging"], BIOIMAGING_NAMES, "bioimaging"),
        (["--suite", "all"], ALL_NAMES, "all"),
    ],
)
def test_cli_json_suites_and_zero_pyside6_in_subprocess(
    suite_args: list[str],
    expected_names: set[str],
    expected_suite: str,
    request,
):
    proc, _ = _probe(request)
    assert proc.returncode == 0, proc.stderr or proc.stdout
    payload = json.loads(proc.stdout)
    assert payload["display_free"] is True
    assert payload["suite"] == expected_suite
    _assert_rows_valid(payload["benchmarks"], expected_names)

    if expected_suite == "default":
        _assert_rows_valid(payload["bioimaging_benchmarks"], BIOIMAGING_NAMES)
        _assert_rows_valid(payload["all_benchmarks"], ALL_NAMES)
        assert payload["bioimaging_wall_ms"] > 0.0
        assert payload["combined_wall_ms"] > payload["total_wall_ms"]


def test_fresh_subprocess_imports_zero_pyside6_across_all_suites(request):
    proc, _ = _probe(request)
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_cli_json_file_output_and_format_markdown_table(request, payloads):
    proc, out_text = _probe(request)
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert out_text is not None
    payload = json.loads(out_text)
    assert {r["name"] for r in payload["all_benchmarks"]} == ALL_NAMES

    md_default = api_bench.format_markdown_table(payload)
    for name in ALL_NAMES:
        assert f"`{name}`" in md_default
    assert "22/22 benchmarks passed" in md_default
    assert "PySide6" in md_default

    for suite_name, expected in (
        ("core", CORE_NAMES),
        ("bioimaging", BIOIMAGING_NAMES),
        ("all", ALL_NAMES),
    ):
        sub_payload = payloads[suite_name]
        md = api_bench.format_markdown_table(sub_payload)
        for name in expected:
            assert f"`{name}`" in md
        assert f"{len(expected)}/{len(expected)} benchmarks passed" in md


def test_b40_6_write_set_uses_lf_only_line_endings():
    for rel in (
        "benchmarks/api_bench.py",
        "tests/test_benchmarks_hygiene_b40.py",
    ):
        raw = (REPO_ROOT / rel).read_bytes()
        assert b"\r\n" not in raw, f"{rel} contains CRLF line endings"
