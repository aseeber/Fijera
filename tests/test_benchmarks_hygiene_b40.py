"""Tests for Batch 40 expanded display-free benchmark suite."""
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


@pytest.fixture(scope="module")
def fresh_default_run(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, dict]:
    """Run all 22 benchmarks once in a fresh zero-PySide6 subprocess via CLI `--json <out>`."""
    out_json = tmp_path_factory.mktemp("api_bench") / "bench_default.json"
    probe = (
        "import sys; "
        "from benchmarks import api_bench; "
        "rc = api_bench.main(['--suite', 'default', '--json', sys.argv[1]]); "
        "assert rc == 0, f'api_bench exited with {rc}'; "
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe, str(out_json)],
        capture_output=True,
        text=True,
        env=_subprocess_env(),
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert out_json.is_file()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    return proc.stdout, payload


def test_fresh_subprocess_runs_all_22_benchmarks_display_free_and_writes_json(
    fresh_default_run: tuple[str, dict],
) -> None:
    stdout_md, payload = fresh_default_run
    assert payload["display_free"] is True
    assert payload["suite"] == "default"
    _assert_rows_valid(payload["benchmarks"], CORE_NAMES)
    _assert_rows_valid(payload["bioimaging_benchmarks"], BIOIMAGING_NAMES)
    _assert_rows_valid(payload["all_benchmarks"], ALL_NAMES)
    assert payload["total_wall_ms"] > 0.0
    assert payload["bioimaging_wall_ms"] > 0.0
    assert payload["combined_wall_ms"] == pytest.approx(
        payload["total_wall_ms"] + payload["bioimaging_wall_ms"]
    )
    for name in ALL_NAMES:
        assert f"`{name}`" in stdout_md
    assert "22/22 benchmarks passed" in stdout_md
    assert "PySide6" in stdout_md


def test_python_api_and_cli_suite_selection_and_markdown_table(
    fresh_default_run: tuple[str, dict],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Exercise default/core/bioimaging/all suite wiring, CLI `--json`, and Markdown formatting."""
    _, real_payload = fresh_default_run
    core_rows = [api_bench.ApiBenchRow(**r) for r in real_payload["benchmarks"]]
    bio_rows = [api_bench.ApiBenchRow(**r) for r in real_payload["bioimaging_benchmarks"]]
    monkeypatch.setattr(api_bench, "_run_core_rows", lambda: list(core_rows))
    monkeypatch.setattr(api_bench, "_run_bioimaging_rows", lambda: list(bio_rows))

    default_payload = api_bench.run_all_benchmarks(suite="default")
    assert default_payload["display_free"] is True
    assert default_payload["suite"] == "default"
    _assert_rows_valid(default_payload["benchmarks"], CORE_NAMES)
    _assert_rows_valid(default_payload["bioimaging_benchmarks"], BIOIMAGING_NAMES)
    _assert_rows_valid(default_payload["all_benchmarks"], ALL_NAMES)

    core_payload = api_bench.run_core_benchmarks()
    assert core_payload["suite"] == "core"
    _assert_rows_valid(core_payload["benchmarks"], CORE_NAMES)

    bio_payload = api_bench.run_bioimaging_benchmarks()
    assert bio_payload["suite"] == "bioimaging"
    _assert_rows_valid(bio_payload["benchmarks"], BIOIMAGING_NAMES)

    all_payload = api_bench.run_all_benchmarks(suite="all")
    assert all_payload["suite"] == "all"
    _assert_rows_valid(all_payload["benchmarks"], ALL_NAMES)
    _assert_rows_valid(all_payload["bioimaging_benchmarks"], BIOIMAGING_NAMES)
    _assert_rows_valid(all_payload["all_benchmarks"], ALL_NAMES)

    with pytest.raises(ValueError, match="Unsupported benchmark suite"):
        api_bench.run_all_benchmarks(suite="unknown")

    for suite_args, expected_names, expected_suite in (
        ([], CORE_NAMES, "default"),
        (["--suite", "default"], CORE_NAMES, "default"),
        (["--suite", "core"], CORE_NAMES, "core"),
        (["--suite", "bioimaging"], BIOIMAGING_NAMES, "bioimaging"),
        (["--suite", "all"], ALL_NAMES, "all"),
    ):
        assert api_bench.main([*suite_args, "--json"]) == 0
        cli_payload = json.loads(capsys.readouterr().out)
        assert cli_payload["display_free"] is True
        assert cli_payload["suite"] == expected_suite
        _assert_rows_valid(cli_payload["benchmarks"], expected_names)

        md = api_bench.format_markdown_table(cli_payload)
        md_expected = ALL_NAMES if expected_suite == "default" else expected_names
        for name in md_expected:
            assert f"`{name}`" in md
        assert f"{len(md_expected)}/{len(md_expected)} benchmarks passed" in md


def test_perf_targets_cli_validates_all_four_workloads(capsys):
    assert api_bench.main(["--suite", "perf_targets", "--json", "-"]) == 0
    payload = json.loads(capsys.readouterr().out)
    rows = payload["benchmarks"]
    assert payload["suite"] == "perf_targets"
    assert payload["display_free"]
    _assert_rows_valid(rows, {
        "perf_tiff_single_plane_and_eager",
        "perf_edt_3d_numpy",
        "perf_rolling_ball_2d",
        "perf_spatial_ripley_nn",
    })
    assert all(row["passed"] and row["peak_kb"] > 0 for row in rows)
    assert payload["backend_info"].keys() == {"fijera_accel_active", "macro_jit_active", "scipy_available"}
    assert all(isinstance(value, bool) for value in payload["backend_info"].values())
    tiff = next(row for row in rows if row["name"] == "perf_tiff_single_plane_and_eager")
    assert tiff["measurements"].keys() == {"single_plane", "eager"}
    for mode in tiff["measurements"].values():
        assert mode["wall_ms"] > 0
        assert mode["peak_kb"] > 0
        assert len(mode["sha256"]) == 64


def test_hotspots_validate_outputs_and_measure_memory():
    payload = api_bench.run_all_benchmarks(suite="hotspots")
    assert payload["display_free"]
    rows = {row["name"]: row for row in payload["benchmarks"]}
    assert len(rows) == 10
    assert all(row["passed"] and row["wall_ms"] > 0 and row["peak_kb"] > 0 for row in rows.values())
    assert rows["hotspot_macro_for_100k"]["detail"] == "s=4999950000"
    assert rows["hotspot_rank_despeckle_1024"]["detail"] in {"backend=fijera_accel", "backend=pure_python"}


def test_markdown_counts_failed_rows(fresh_default_run):
    _, payload = fresh_default_run
    core = [dict(row) for row in payload["benchmarks"]]
    core[0]["passed"] = False
    assert "21/22 benchmarks passed" in api_bench.format_markdown_table(dict(payload, benchmarks=core))
    assert "4/5 benchmarks passed" in api_bench.format_markdown_table(dict(payload, suite="core", benchmarks=core))


def test_measure_uses_one_warmup_and_a_separate_traced_pass():
    import tracemalloc

    trace_states = []

    def workload():
        trace_states.append(tracemalloc.is_tracing())
        return bytearray(4096)

    result, wall_ms, peak = api_bench._measure(workload, warmup=True)
    assert trace_states == [False, False, True]
    assert len(result) == 4096
    assert wall_ms >= 0
    assert peak >= 4096
    assert not tracemalloc.is_tracing()


def test_measure_validates_memory_pass_and_watershed_scale_checks_counts(monkeypatch):
    """Both timed and traced passes are validated, and mocked 0-object watershed fails."""
    import numpy as np

    from pyfiji import api

    seen = []

    def bad_on_second():
        seen.append(len(seen) + 1)
        return "ok" if len(seen) == 1 else "corrupt"

    def check(val):
        if val != "ok":
            raise AssertionError(f"bad value: {val}")

    with pytest.raises(AssertionError, match="bad value: corrupt"):
        api_bench._measure(bad_on_second, validate=check)

    monkeypatch.setattr(
        api,
        "watershed_3d",
        lambda *_a, **_kw: (np.zeros((1, 1, 1), dtype=np.int32), 0),
    )
    with pytest.raises(AssertionError, match="object count mismatch"):
        api_bench._bench_scale_3d_watershed()
