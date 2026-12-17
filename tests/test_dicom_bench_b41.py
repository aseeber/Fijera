"""Tests for Batch 41 (B41-6): 5 Batch-40 bioimaging benchmarks and LF/CRLF-invariant DICOM hash."""
from __future__ import annotations

import hashlib
import os
import pathlib
import subprocess
import sys
from concurrent.futures import Future, ThreadPoolExecutor

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import dicom_dictionary

from benchmarks import api_bench

B40_BENCH_NAMES = (
    "optical_flow",
    "smlm_localize",
    "kymograph_orientation",
    "volumes_3d",
    "denoise_edof",
)

EXPECTED_DICOM_DIGEST = "7bfc6fbdd701806662bb64d47c8cacad5294e9ffcb68d6a7c1983201a7e58f08"


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT / "src"), str(REPO_ROOT)])
    return env


@pytest.mark.parametrize(
    ("bench_fn", "expected_name"),
    [
        (api_bench._bench_optical_flow, "optical_flow"),
        (api_bench._bench_smlm_localize, "smlm_localize"),
        (api_bench._bench_kymograph_orientation, "kymograph_orientation"),
        (api_bench._bench_volumes_3d, "volumes_3d"),
        (api_bench._bench_denoise_edof, "denoise_edof"),
    ],
)
def test_individual_b40_bioimaging_benchmarks(bench_fn, expected_name: str):
    row = bench_fn()
    assert isinstance(row, api_bench.ApiBenchRow)
    assert row.name == expected_name
    assert row.wall_ms >= 0.0
    assert row.peak_kb >= 0.0
    assert row.operation
    assert row.throughput
    assert row.detail


_PROBE = (
    "import sys; "
    "from benchmarks import api_bench; "
    "bio = api_bench.run_bioimaging_benchmarks(); "
    "all_p = api_bench.run_all_benchmarks(suite='all'); "
    "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]; "
    "assert not qt, f'Unexpected PySide6 imports: {qt}'; "
    "assert len(bio['benchmarks']) == 17; "
    "assert len(all_p['benchmarks']) == 22; "
    "assert all_p['display_free'] is True"
)
_DICOM_SCRIPT = REPO_ROOT / "tools" / "dicom_dictionary.py"
_JOBS = {
    "test_bioimaging_and_all_suites_22_rows_zero_pyside6": ([sys.executable, "-c", _PROBE], 60),
    "test_dicom_dictionary_check_subprocess_passes": (
        [sys.executable, str(_DICOM_SCRIPT), "--check"],
        30,
    ),
}
_POOLED: dict[str, Future] = {}


def _run(argv: list[str], timeout: int):
    try:
        return subprocess.run(
            argv, capture_output=True, text=True, env=_subprocess_env(), timeout=timeout
        )
    except Exception as exc:  # re-raised in the owning test
        return exc


def _probe(request):
    """Start this module's *selected* subprocess probes together, once; `-k` starts only those.

    Returns the owning test's future, so it can overlap in-process work before collecting.
    """
    if not _POOLED:
        pool = ThreadPoolExecutor(max_workers=3)
        for it in request.session.items:
            if getattr(it, "module", None) is request.module and it.originalname in _JOBS:
                argv, timeout = _JOBS[it.originalname]
                _POOLED[it.nodeid] = pool.submit(_run, argv, timeout)
        pool.shutdown(wait=False)
    return _POOLED[request.node.nodeid]


def _collect(future: Future):
    result = future.result()
    if isinstance(result, Exception):
        raise result
    return result


def test_bioimaging_and_all_suites_22_rows_zero_pyside6(request):
    fresh = _probe(request)
    bio_payload = api_bench.run_bioimaging_benchmarks()
    assert bio_payload["display_free"] is True
    assert bio_payload["suite"] == "bioimaging"
    assert len(bio_payload["benchmarks"]) == 17
    bio_names = {row["name"] for row in bio_payload["benchmarks"]}
    assert set(B40_BENCH_NAMES) <= bio_names

    all_payload = api_bench.run_all_benchmarks(suite="all")
    assert all_payload["display_free"] is True
    assert all_payload["suite"] == "all"
    assert len(all_payload["benchmarks"]) == 22
    assert set(B40_BENCH_NAMES) <= {row["name"] for row in all_payload["benchmarks"]}

    proc = _collect(fresh)
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_dicom_dictionary_check_subprocess_passes(request):
    proc = _collect(_probe(request))
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "5126 entries, digest pinned, positional split sound" in proc.stdout


def test_dicom_dictionary_normalized_bytes_crlf_and_lf_match(tmp_path: pathlib.Path):
    assert dicom_dictionary.DIGEST == EXPECTED_DICOM_DIGEST

    lf_bytes = dicom_dictionary._normalized_bytes(dicom_dictionary.ASSET)
    assert b"\r\n" not in lf_bytes
    crlf_bytes = lf_bytes.replace(b"\n", b"\r\n")
    assert crlf_bytes != lf_bytes

    lf_path = tmp_path / "dicom_lf.txt"
    crlf_path = tmp_path / "dicom_crlf.txt"
    lf_path.write_bytes(lf_bytes)
    crlf_path.write_bytes(crlf_bytes)

    norm_lf = dicom_dictionary._normalized_bytes(lf_path)
    norm_crlf = dicom_dictionary._normalized_bytes(crlf_path)
    assert norm_lf == norm_crlf == lf_bytes

    assert hashlib.sha256(norm_lf).hexdigest() == EXPECTED_DICOM_DIGEST
    assert hashlib.sha256(norm_crlf).hexdigest() == EXPECTED_DICOM_DIGEST
    assert hashlib.sha256(crlf_bytes).hexdigest() != EXPECTED_DICOM_DIGEST
