"""Tests for the display-free `layerb2` api_bench suite (filaments, registration, spectral, profiling)."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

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
LAYERB2_NAMES = {"filaments", "registration", "spectral", "profiling"}


@pytest.fixture(scope="module")
def payload() -> dict:
    """Run `layerb2` once in a fresh zero-Qt subprocess and return its JSON payload."""
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT / "src"), str(REPO_ROOT)])
    probe = (
        "import json, sys; "
        "from benchmarks import api_bench; "
        "p = api_bench.run_all_benchmarks(suite='layerb2'); "
        "assert p['display_free'] is True; "
        "assert len(p['benchmarks']) == 4; "
        "assert 'PySide6' not in sys.modules; "
        "assert not [m for m in sys.modules if m.startswith('PySide6.')]; "
        "print(json.dumps(p))"
    )
    done = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_layerb2_is_a_valid_suite() -> None:
    assert "layerb2" in api_bench.VALID_SUITES
    assert {"default", "core", "bioimaging", "all"} <= set(api_bench.VALID_SUITES)


def test_layerb2_payload_shape(payload: dict) -> None:
    assert payload["suite"] == "layerb2"
    assert payload["display_free"] is True
    assert "bioimaging_benchmarks" not in payload
    assert payload["total_wall_ms"] == pytest.approx(sum(r["wall_ms"] for r in payload["benchmarks"]))


def test_layerb2_rows_are_unique_and_disjoint_from_the_22(payload: dict) -> None:
    names = [r["name"] for r in payload["benchmarks"]]
    assert names and all(names)
    assert len(names) == len(set(names))
    assert set(names) == LAYERB2_NAMES
    assert set(names).isdisjoint(ALL_NAMES)


def test_layerb2_rows_pass_with_sane_measurements(payload: dict) -> None:
    for row in payload["benchmarks"]:
        assert row["wall_ms"] >= 0.0
        assert row["peak_kb"] >= 0.0
        for key in ("operation", "throughput", "detail"):
            assert isinstance(row[key], str) and row[key]


def test_layerb2_markdown_reports_all_passed(payload: dict) -> None:
    text = api_bench.format_markdown_table(payload)
    n = len(payload["benchmarks"])
    assert f"{n}/{n} benchmarks passed" in text
    for name in LAYERB2_NAMES:
        assert f"`{name}`" in text


def test_layerb2_never_imports_pyside6(payload: dict) -> None:
    assert payload["display_free"] is True
    assert len(payload["benchmarks"]) == 4


def test_registration_benchmark_rejects_a_no_op(monkeypatch):
    from pyfiji import api

    monkeypatch.setattr(api, "register_rigid_stack", lambda stack, **kwargs: (stack, [None] * len(stack)))
    with pytest.raises(AssertionError, match="registration did not reduce error"):
        api_bench._bench_registration()
