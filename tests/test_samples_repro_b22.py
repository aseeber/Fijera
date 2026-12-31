"""Tests for Brief B22-3: Offline sample datasets (`pyfiji.ext.samples`),
QUAREP-LiMi reproducibility helpers (`pyfiji.ext.reproducibility`),
`pyfiji.api` exports, docs sync (LF line endings), and zero-`PySide6` guarantee.
"""
from __future__ import annotations

import datetime
import importlib
import importlib.metadata
import json
import os
import pathlib
import subprocess
import sys
import types

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import reproducibility, samples
from pyfiji.ij1 import analyzer, macro, roi_manager
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, GRAY16
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


@pytest.fixture(autouse=True)
def _clean_state():
    from pyfiji.ij1 import threshold_adjuster

    saved_ta_method = threshold_adjuster.method
    WindowManager.reset()
    roi_manager.reset_statics()
    analyzer.set_results_table(None)
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    macro.set_options(None)
    try:
        yield
    finally:
        threshold_adjuster.method = saved_ta_method
        WindowManager.reset()
        roi_manager.reset_statics()
        analyzer.set_results_table(None)
        IJ.logs.clear()
        IJ.get_error_message()
        macro.reset_abort()
        macro.set_options(None)


def _measure_particle_count(imp) -> int:
    """Auto-threshold (`Otsu dark`), convert to mask, and count particles via PyFiji."""
    analyzer.set_results_table(None)
    WindowManager.set_current_image(imp)
    IJ.set_auto_threshold(imp, "Otsu dark")
    api.run("Convert to Mask", "", imp=imp)
    api.run("Analyze Particles...", "size=0-Infinity clear", imp=imp)
    rt = analyzer.get_results_table()
    return 0 if rt is None else rt.size()


# ---------------------------------------------------------------------------
# 1. Registry, aliases, error messages, and display-free subprocess import
# ---------------------------------------------------------------------------
def test_sample_registry_aliases_and_unknown_error() -> None:
    expected = ("blobs", "nuclei", "cells_2ch", "zstack_beads", "timelapse_spots")
    assert samples.list_samples() == expected
    assert api.list_samples() == expected

    # Case-insensitive & alias resolution
    assert samples.load_sample("BLOBS").title == "blobs.tif"
    assert samples.load_sample("Nuclei_16bit").title == "nuclei.tif"
    assert samples.load_sample("cells").title == "cells_2ch.ome.tif"
    assert samples.load_sample("beads").title == "zstack_beads.tif"
    assert samples.load_sample("SPOTS").title == "timelapse_spots.tif"

    # Ground-truth copy isolation
    gt1 = samples.sample_ground_truth("blobs")
    gt1["expected_count"] = -1
    assert samples.sample_ground_truth("blobs")["expected_count"] != -1

    # Unknown name raises ValueError naming list_samples()
    with pytest.raises(ValueError, match=r"list_samples\(\)"):
        samples.load_sample("nonexistent_specimen")
    with pytest.raises(ValueError, match=r"list_samples\(\)"):
        samples.sample_ground_truth("nonexistent_specimen")


def test_b22_api_exports_and_zero_pyside6_subprocess() -> None:
    expected = {"sample_image", "list_samples", "session_info", "export_report"}
    assert expected.issubset(set(api.__all__))
    for name in expected:
        assert callable(getattr(api, name))

    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC_ROOT)
    probe = (
        "import sys; "
        "from pyfiji import api; "
        "from pyfiji.ext import samples, reproducibility; "
        "names = api.list_samples(); "
        "assert len(names) == 5; "
        "imp = api.sample_image(names[0], show=True); "
        "info = api.session_info(); "
        "assert 'pyfiji_version' in info; "
        "meta = reproducibility.image_metadata(imp); "
        "assert meta['title'] == 'blobs.tif'; "
        "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 2. All 5 synthetic sample datasets verified with real PyFiji measurements
# ---------------------------------------------------------------------------
def test_sample_blobs_measurements_and_calibration() -> None:
    imp = api.sample_image("blobs")
    truth = samples.sample_ground_truth("blobs")

    assert imp.image_type == GRAY8
    assert imp.bit_depth() == 8
    arr = api.to_numpy(imp)
    assert arr.shape == (256, 256)
    assert arr.dtype == np.uint8

    # Dark/bright object separation
    assert float(np.percentile(arr, 10)) < 25.0
    assert float(arr.max()) > truth["foreground_peak_min"]

    cal = api.get_calibration(imp)
    assert cal["unit"] == "µm"
    assert cal["pixel_width"] == pytest.approx(truth["calibration"]["pixel_width"])
    assert cal["pixel_height"] == pytest.approx(truth["calibration"]["pixel_height"])

    # Deterministic on repeated loads
    assert np.array_equal(arr, api.to_numpy(api.sample_image("blobs")))

    count = _measure_particle_count(imp)
    assert count == truth["expected_count"]


def test_sample_nuclei_16bit_measurements() -> None:
    imp = api.sample_image("nuclei")
    truth = samples.sample_ground_truth("nuclei")

    assert imp.image_type == GRAY16
    assert imp.bit_depth() == 16
    arr = api.to_numpy(imp)
    assert arr.shape == (256, 256)
    assert arr.dtype == np.uint16
    assert truth["bit_depth"] == 16

    cal = api.get_calibration(imp)
    assert cal["unit"] == "µm"
    assert cal["pixel_width"] == pytest.approx(truth["calibration"]["pixel_width"])

    count = _measure_particle_count(imp)
    assert count == truth["expected_count"]


def test_sample_cells_2ch_composite_and_coloc() -> None:
    imp = api.sample_image("cells_2ch")
    truth = samples.sample_ground_truth("cells_2ch")

    assert imp.image_type == GRAY16
    assert imp.bit_depth() == 16
    assert imp.n_channels == 2
    assert imp.composite is True
    arr5d = api.to_numpy(imp, hyperstack=True)
    assert arr5d.shape == (1, 1, 2, 128, 128)
    assert arr5d.dtype == np.uint16

    cal = api.get_calibration(imp)
    assert cal["unit"] == "µm"
    assert cal["axes"] == "CYX"
    assert cal["channel_names"] == ["DAPI", "GFP"]
    assert truth["channels"] == 2

    # Measure each channel independently via PyFiji ParticleAnalyzer
    dapi_imp = api.from_numpy(arr5d[0, 0, 0].copy(), title="DAPI_ch")
    gfp_imp = api.from_numpy(arr5d[0, 0, 1].copy(), title="GFP_ch")
    dapi_count = _measure_particle_count(dapi_imp)
    gfp_count = _measure_particle_count(gfp_imp)

    assert dapi_count == truth["expected_channel_counts"]["DAPI"]
    assert gfp_count == truth["expected_channel_counts"]["GFP"]
    assert gfp_count == truth["expected_coloc"]


def test_sample_zstack_beads_peak_slice_and_z_projection() -> None:
    imp = api.sample_image("zstack_beads")
    truth = samples.sample_ground_truth("zstack_beads")

    assert imp.image_type == GRAY16
    assert imp.bit_depth() == 16
    assert imp.n_slices == 9
    assert truth["slices"] == 9

    arr5d = api.to_numpy(imp, hyperstack=True)
    assert arr5d.shape == (1, 9, 1, 96, 96)

    cal = api.get_calibration(imp)
    assert cal["unit"] == "µm"
    assert cal["axes"] == "ZYX"
    assert cal["pixel_depth"] == pytest.approx(truth["calibration"]["pixel_depth"])

    # Verify axial profile peaks at truth["peak_slice"] (1-based)
    slice_maxes = [float(arr5d[0, z, 0].max()) for z in range(imp.n_slices)]
    slice_means = [float(arr5d[0, z, 0].mean()) for z in range(imp.n_slices)]
    assert int(np.argmax(slice_maxes)) + 1 == truth["peak_slice"]
    assert int(np.argmax(slice_means)) + 1 == truth["peak_slice"]

    # Run PyFiji Z Project... (Max Intensity) and count beads
    WindowManager.set_current_image(imp)
    projector = api.run("Z Project...", "projection=[Max Intensity]", imp=imp)
    proj = projector.proj_image
    assert proj is not None and proj is not imp
    assert proj.n_slices == 1
    assert _measure_particle_count(proj) == truth["expected_count"]


def test_sample_timelapse_spots_per_frame_counts() -> None:
    imp = api.sample_image("timelapse_spots")
    truth = samples.sample_ground_truth("timelapse_spots")

    assert imp.image_type == GRAY8
    assert imp.bit_depth() == 8
    assert imp.n_frames == 8
    assert truth["frames"] == 8

    arr5d = api.to_numpy(imp, hyperstack=True)
    assert arr5d.shape == (8, 1, 1, 96, 96)

    cal = api.get_calibration(imp)
    assert cal["axes"] == "TYX"
    assert cal["frame_interval"] == pytest.approx(2.0)
    assert cal["time_unit"] == "s"
    assert cal["unit"] == "µm"

    counts = [
        _measure_particle_count(api.from_numpy(arr5d[t, 0, 0].copy(), title=f"t{t}"))
        for t in range(imp.n_frames)
    ]
    assert counts == truth["expected_count_per_frame"]


# ---------------------------------------------------------------------------
# 3. QUAREP-LiMi reproducibility helpers (`session_info`, `image_metadata`, `export_report`)
# ---------------------------------------------------------------------------
def test_session_info_image_metadata_and_export_report_roundtrip(tmp_path: pathlib.Path) -> None:
    info = api.session_info()
    assert info["pyfiji_version"]
    assert info["python_version"] == f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    assert isinstance(info["platform"], str) and info["platform"]
    assert info["timestamp_utc"].endswith("Z")

    pkgs = info["packages"]
    for core_pkg in ("numpy", "Pillow", "tifffile"):
        assert pkgs.get(core_pkg)

    citation = info["citation"]
    assert isinstance(citation, dict)
    assert citation["title"] == "Fijera"
    assert citation["license-url"] == "https://github.com/aseeber/Fijera/blob/main/LICENSE"
    assert citation["authors"]

    blobs = api.sample_image("blobs")
    api.show_overlay(blobs, [Roi(4, 4, 12, 12), Roi(20, 20, 8, 8)])
    cells = api.sample_image("cells_2ch")

    blobs_meta = reproducibility.image_metadata(blobs)
    assert blobs_meta["title"] == "blobs.tif"
    assert blobs_meta["dimensions"] == {
        "width": 256,
        "height": 256,
        "n_channels": 1,
        "n_slices": 1,
        "n_frames": 1,
    }
    assert blobs_meta["bit_depth"] == 8
    assert blobs_meta["image_type"] == "GRAY8"
    assert blobs_meta["overlay_count"] == 2
    assert blobs_meta["lut_count"] == 1

    cells_meta = reproducibility.image_metadata(cells)
    assert cells_meta["dimensions"]["n_channels"] == 2
    assert cells_meta["bit_depth"] == 16
    assert cells_meta["image_type"] == "GRAY16"
    assert cells_meta["channel_names"] == ["DAPI", "GFP"]
    assert cells_meta["lut_count"] == 2
    assert cells_meta["calibration"]["unit"] == "µm"

    report_path = tmp_path / "nested" / "quarep_report.json"
    out = api.export_report(
        report_path,
        images=[blobs, cells],
        extra={"experiment": "B22-3", "pixel_count": np.int64(256 * 256)},
    )
    assert out == report_path
    raw_bytes = report_path.read_bytes()
    assert b"\r\n" not in raw_bytes

    parsed = json.loads(raw_bytes.decode("utf-8"))
    assert parsed["schema"] == "pyfiji.quarep-limi/v1"
    assert parsed["session"]["pyfiji_version"] == info["pyfiji_version"]
    assert len(parsed["images"]) == 2
    assert parsed["images"][0]["overlay_count"] == 2
    assert parsed["images"][1]["channel_names"] == ["DAPI", "GFP"]
    assert parsed["images"][1]["calibration"]["unit"] == "µm"
    assert parsed["extra"] == {"experiment": "B22-3", "pixel_count": 65536}


def test_session_info_and_export_report_clock_is_deterministic(
    tmp_path: pathlib.Path,
) -> None:
    t1 = datetime.datetime(2026, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc)
    t2 = datetime.datetime(2026, 1, 2, 3, 4, 6, tzinfo=datetime.timezone.utc)

    assert reproducibility.session_info(clock=lambda: t1)["timestamp_utc"] == (
        "2026-01-02T03:04:05Z"
    )
    # A naive datetime is taken as UTC; a non-UTC aware one is converted.
    naive = datetime.datetime(2026, 1, 2, 3, 4, 5)
    assert reproducibility.session_info(clock=lambda: naive)["timestamp_utc"] == (
        "2026-01-02T03:04:05Z"
    )
    plus2 = datetime.timezone(datetime.timedelta(hours=2))
    shifted = datetime.datetime(2026, 1, 2, 5, 4, 5, tzinfo=plus2)
    assert reproducibility.session_info(clock=lambda: shifted)["timestamp_utc"] == (
        "2026-01-02T03:04:05Z"
    )

    blobs = api.sample_image("blobs")
    a = reproducibility.export_report(tmp_path / "a.json", images=blobs, clock=lambda: t1)
    b = reproducibility.export_report(tmp_path / "b.json", images=blobs, clock=lambda: t1)
    c = reproducibility.export_report(tmp_path / "c.json", images=blobs, clock=lambda: t2)
    assert a.read_bytes() == b.read_bytes()
    assert a.read_bytes() != c.read_bytes()

    parsed_a = json.loads(a.read_bytes().decode("utf-8"))
    parsed_c = json.loads(c.read_bytes().decode("utf-8"))
    assert parsed_a["session"]["timestamp_utc"] == "2026-01-02T03:04:05Z"
    assert parsed_c["session"]["timestamp_utc"] == "2026-01-02T03:04:06Z"
    parsed_a["session"]["timestamp_utc"] = parsed_c["session"]["timestamp_utc"]
    assert parsed_a == parsed_c

    # Default (no clock) is still a live UTC timestamp.
    assert reproducibility.session_info()["timestamp_utc"].endswith("Z")


def test_session_info_records_backends_by_metadata_without_importing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_versions = {
        "simplejpeg": "1.2.3",
        "imagecodecs": "2024.1.1",
        "czifile": "2019.7.2",
        "pylibCZIrw": "4.0.0",
        "h5py": "3.10.0",
        "ome-types": "0.5.0",
        "readlif": "0.6.5",
        "nd2": "0.9.0",
        "zarr": "2.18.0",
        "tifffile": "2024.2.12",
        "scipy": "1.12.0",
        "scikit-image": "0.22.0",
    }
    real_version = importlib.metadata.version

    def fake_version(name: str) -> str:
        if name in fake_versions:
            return fake_versions[name]
        return real_version(name)

    imported: list[str] = []
    real_import = importlib.import_module

    def spy_import(name: str, package: str | None = None):
        imported.append(name)
        return real_import(name, package)

    monkeypatch.setattr(importlib.metadata, "version", fake_version)
    monkeypatch.setattr(importlib, "import_module", spy_import)
    qt_before = {m for m in sys.modules if m.startswith("PySide6")}

    pkgs = reproducibility.session_info()["packages"]
    for dist, ver in fake_versions.items():
        assert pkgs[dist] == ver

    backend_modules = {
        "simplejpeg", "imagecodecs", "czifile", "pylibCZIrw", "h5py", "ome_types",
        "readlif", "nd2", "zarr", "scipy", "skimage", "xarray", "pandas",
    }
    assert not backend_modules & set(imported), imported
    # Other tests may have loaded Qt already; session_info must not load any more.
    assert {m for m in sys.modules if m.startswith("PySide6")} == qt_before


@pytest.mark.parametrize(
    ("installed", "api_version", "disabled", "mode"),
    [
        (False, None, False, "unavailable"),
        (False, None, True, "unavailable"),
        (True, None, False, "legacy_partial"),  # Legacy modules omit API_VERSION.
        (True, 0, False, "incompatible"),
        (True, 1, False, "legacy_partial"),
        (True, 1, True, "disabled"),
        (True, 2, False, "full"),
        (True, 2, True, "disabled"),
    ],
)
def test_session_info_reports_native_acceleration_mode(
    monkeypatch: pytest.MonkeyPatch,
    installed: bool,
    api_version: int | None,
    disabled: bool,
    mode: str,
) -> None:
    native = types.ModuleType("fijera_accel")
    native.__version__ = "0.1.0"
    if api_version is not None:
        native.API_VERSION = api_version
    monkeypatch.setitem(sys.modules, "fijera_accel", native if installed else None)
    monkeypatch.setenv("FIJERA_NO_ACCEL", "1" if disabled else "0")
    monkeypatch.delenv("FIJERA_NO_MACRO_JIT", raising=False)
    real_version = importlib.metadata.version

    def no_dist_info(name: str) -> str:
        if name == "fijera-accel":
            raise importlib.metadata.PackageNotFoundError(name)
        return real_version(name)

    monkeypatch.setattr(importlib.metadata, "version", no_dist_info)
    assert api.session_info()["acceleration"] == {
        "native_installed": installed,
        "native_version": "0.1.0" if installed else None,
        "native_api_version": 1 if installed and api_version is None else api_version,
        "native_compatible": api_version == 2,
        "native_disabled_by_env": disabled,
        "native_enabled": mode == "full",
        "native_partial_legacy": mode == "legacy_partial",
        "native_mode": mode,
        "macro_jit_disabled_by_env": False,
        "macro_jit_enabled": True,
    }


def test_session_info_installed_acceleration_fails_to_load(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FIJERA_NO_ACCEL", raising=False)
    real_version = importlib.metadata.version
    monkeypatch.setattr(
        importlib.metadata, "version", lambda name: "0.2.0" if name == "fijera-accel" else real_version(name)
    )
    real_import = importlib.import_module

    def broken_native(name: str, package: str | None = None):
        if name == "fijera_accel":
            raise OSError("failed to load native extension")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", broken_native)
    info = api.session_info()["acceleration"]
    assert info["native_installed"] is True
    assert info["native_compatible"] is False
    assert info["native_enabled"] is False
    assert info["native_partial_legacy"] is False
    assert info["native_mode"] == "incompatible"


def test_package_version_metadata_only_never_imports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(name: str) -> str:
        raise importlib.metadata.PackageNotFoundError(name)

    def boom(name: str, package: str | None = None):
        raise AssertionError(f"unexpected import of {name}")

    monkeypatch.setattr(importlib.metadata, "version", missing)
    monkeypatch.setattr(importlib, "import_module", boom)
    assert reproducibility._package_version("x", "x", metadata_only=True) is None
    # The default keeps the import fallback (it reaches the patched import).
    with pytest.raises(AssertionError, match="unexpected import"):
        reproducibility._package_version("x", "x")


# ---------------------------------------------------------------------------
# 4. Docs sync & LF line-ending checks
# ---------------------------------------------------------------------------
def test_docs_python_api_and_plugins_lf_and_b21_b22_coverage() -> None:
    python_api_raw = (REPO_ROOT / "docs" / "python-api.md").read_bytes()
    plugins_raw = (REPO_ROOT / "docs" / "plugins.md").read_bytes()

    assert b"\r\n" not in python_api_raw, "docs/python-api.md must use LF line endings"
    assert b"\r\n" not in plugins_raw, "docs/plugins.md must use LF line endings"

    python_api_text = python_api_raw.decode("utf-8")
    plugins_text = plugins_raw.decode("utf-8")

    for token in (
        "batch_process",
        "to_dataframe",
        "from_dataframe",
        "show_overlay",
        "Save as OME-Zarr...",
        "sample_image",
        "list_samples",
        "session_info",
        "export_report",
    ):
        assert token in python_api_text, f"docs/python-api.md missing {token!r}"
        assert token in plugins_text, f"docs/plugins.md missing {token!r}"
