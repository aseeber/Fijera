"""Tests for the display-free `layerb3` api_bench suite (hyperstack, OME-Zarr, ROI quant, montage)."""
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


class _BlockQt:
    """Meta-path finder that forbids importing `PySide6` in zero-Qt benchmark tests."""

    def find_spec(self, fullname: str, path=None, target=None):
        if fullname == "PySide6" or fullname.startswith("PySide6."):
            raise AssertionError(f"Unexpected PySide6 import: {fullname}")
        return None


@pytest.fixture(autouse=True)
def _block_qt_meta_path():
    before_qt = {m for m in sys.modules if m == "PySide6" or m.startswith("PySide6.")}
    blocker = _BlockQt()
    sys.meta_path.insert(0, blocker)
    try:
        yield
        after_qt = {m for m in sys.modules if m == "PySide6" or m.startswith("PySide6.")}
        assert after_qt == before_qt, f"Unexpected PySide6 modules loaded: {sorted(after_qt - before_qt)}"
    finally:
        if blocker in sys.meta_path:
            sys.meta_path.remove(blocker)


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
LAYERB3_NAMES = {
    "hyperstack_ops",
    "ome_zarr_display_roundtrip",
    "roi_multichannel_quant",
    "line_profile_montage",
}


@pytest.fixture(scope="module")
def payload() -> dict:
    """Run `layerb3` once in a fresh zero-Qt subprocess and return its JSON payload."""
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT / "src"), str(REPO_ROOT)])
    probe = (
        "import json, sys; "
        "from benchmarks import api_bench; "
        "p = api_bench.run_all_benchmarks(suite='layerb3'); "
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


def test_layerb3_is_a_valid_suite() -> None:
    assert "layerb3" in api_bench.VALID_SUITES
    assert {"default", "core", "bioimaging", "all", "layerb2"} <= set(api_bench.VALID_SUITES)


def test_layerb3_payload_shape(payload: dict) -> None:
    assert payload["suite"] == "layerb3"
    assert payload["display_free"] is True
    assert "bioimaging_benchmarks" not in payload
    assert payload["total_wall_ms"] == pytest.approx(sum(r["wall_ms"] for r in payload["benchmarks"]))


def test_layerb3_rows_are_unique_and_disjoint_from_existing_suites(payload: dict) -> None:
    names = [r["name"] for r in payload["benchmarks"]]
    assert names and all(names)
    assert len(names) == len(set(names))
    assert set(names) == LAYERB3_NAMES
    assert set(names).isdisjoint(ALL_NAMES)
    assert set(names).isdisjoint(LAYERB2_NAMES)


def test_layerb3_rows_pass_with_sane_measurements(payload: dict) -> None:
    for row in payload["benchmarks"]:
        assert row["wall_ms"] >= 0.0
        assert row["peak_kb"] >= 0.0
        for key in ("operation", "throughput", "detail"):
            assert isinstance(row[key], str) and row[key]


def test_layerb3_markdown_reports_all_passed(payload: dict) -> None:
    text = api_bench.format_markdown_table(payload)
    n = len(payload["benchmarks"])
    assert f"{n}/{n} benchmarks passed" in text
    for name in LAYERB3_NAMES:
        assert f"`{name}`" in text


def test_layerb3_never_imports_pyside6(payload: dict) -> None:
    assert payload["display_free"] is True
    assert len(payload["benchmarks"]) == 4


@pytest.mark.parametrize("damage", ["metadata", "pixels"])
def test_ome_zarr_benchmark_rejects_a_corrupt_roundtrip(monkeypatch, damage):
    from pyfiji import api

    if damage == "metadata":
        inspect = api.inspect_metadata

        def inspect_without_display(path):
            metadata = inspect(path)
            metadata.pop("channel_ranges")
            return metadata

        monkeypatch.setattr(api, "inspect_metadata", inspect_without_display)
    else:
        open_image = api.open_image

        def open_with_bad_pixel(path, **kwargs):
            imp = open_image(path, **kwargs)
            api.to_numpy(imp, copy=False, axes="TZCYX")[0, 0, 0, 0, 0] = 999
            return imp

        monkeypatch.setattr(api, "open_image", open_with_bad_pixel)

    with pytest.raises(AssertionError, match=f"OME-Zarr .*{damage.rstrip('s')} mismatch"):
        api_bench._bench_ome_zarr_display_roundtrip()
