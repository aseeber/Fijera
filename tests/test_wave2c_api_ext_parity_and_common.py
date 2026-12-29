"""Zero-Qt tests for Wave 2C: `ext/_common.py`, `mypy` coverage (#693), and `api.py <-> ext/` parity ratchet."""
from __future__ import annotations

import ast
import importlib
import inspect
import pathlib
import re
import sys
from typing import Any

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import _common
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

ROOT = pathlib.Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 1. `pyfiji.ext._common` helpers
# ---------------------------------------------------------------------------


def test_common_rgb_unpackers_and_luminance() -> None:
    packed = np.array([[0xFF102030, 0xFFFF8000]], dtype=np.uint32)
    u8 = _common.unpack_rgb_uint8(packed)
    assert u8.dtype == np.uint8 and u8.shape == (1, 2, 3) and u8.flags["C_CONTIGUOUS"]
    assert u8[0, 0].tolist() == [0x10, 0x20, 0x30]
    assert u8[0, 1].tolist() == [0xFF, 0x80, 0x00]

    # Non-contiguous slice exercises fallback path identically
    u8_nc = _common.unpack_rgb_uint8(packed[:, ::-1])
    assert np.array_equal(u8_nc, u8[:, ::-1])

    f64 = _common.unpack_rgb_float(packed)
    assert f64.dtype == np.float64 and np.allclose(f64, u8.astype(np.float64))

    lum = _common.unpack_rgb_luminance(packed)
    expected = 0.299 * f64[..., 0] + 0.587 * f64[..., 1] + 0.114 * f64[..., 2]
    assert lum.dtype == np.float64 and np.allclose(lum, expected)


def test_common_cast_metadata_validators_and_scipy(monkeypatch: pytest.MonkeyPatch) -> None:
    vals = np.array([-5.0, 0.4, 0.6, 260.0], dtype=np.float64)
    assert _common.cast_to_dtype(vals, np.uint8).tolist() == [0, 0, 1, 255]
    assert _common.cast_to_dtype(vals, bool, bool_threshold=0.5).tolist() == [False, False, True, True]
    assert _common.cast_to_dtype(np.array([0.0, 0.1, -1.0]), bool, bool_threshold=None).tolist() == [False, True, True]

    assert _common.validate_positive_finite(2.5, "sigma") == 2.5
    with pytest.raises(ValueError, match="sigma"):
        _common.validate_positive_finite(0.0, "sigma")
    with pytest.raises(ValueError, match="sigma"):
        _common.validate_positive_finite(float("nan"), "sigma")

    assert _common.validate_voxel_size((1.0, 0.5, 0.5)) == (1.0, 0.5, 0.5)
    with pytest.raises(ValueError, match="voxel_size"):
        _common.validate_voxel_size((1.0, 0.5))
    with pytest.raises(ValueError, match="voxel_size"):
        _common.validate_voxel_size((1.0, -0.5, 0.5))

    src = ImagePlus("src", ArrayPlanes(np.zeros((1, 2, 1, 4, 4), dtype=np.uint8)))
    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.25
    cal.pixel_depth = 1.5
    cal.set_unit("um")
    src.set_calibration(cal)
    src.slice_labels = ["z1", "z2"]
    src.set_prop("Key", "Val")
    src.set_property("Prop", 123)
    src.luts = [Lut(np.zeros((256, 3), dtype=np.uint8), min=10.0, max=200.0)]

    dst = ImagePlus("dst", ArrayPlanes(np.zeros((1, 2, 1, 4, 4), dtype=np.uint8)))
    _common.copy_image_metadata(src, dst)
    assert dst.calibration.pixel_width == pytest.approx(0.25)
    assert dst.calibration.pixel_depth == pytest.approx(1.5)
    assert dst.slice_labels == ["z1", "z2"]
    assert dst.props["Key"] == "Val"
    assert dst.get_property("Prop") == 123
    assert dst.luts[0].min == 10.0 and dst.luts[0].max == 200.0

    dst_nolut = ImagePlus("dst2", ArrayPlanes(np.zeros((1, 2, 1, 4, 4), dtype=np.uint8)))
    _common.copy_image_metadata(src, dst_nolut, copy_luts=False, preserve_slice_labels=False)
    assert dst_nolut.calibration.pixel_width == pytest.approx(0.25)
    assert dst_nolut.slice_labels is None
    assert dst_nolut.luts[0].min is None

    monkeypatch.setitem(sys.modules, "scipy", None)
    assert _common.scipy_ndimage() is None


# ---------------------------------------------------------------------------
# 2. Expanded `mypy` scope (#693)
# ---------------------------------------------------------------------------


def test_pyproject_mypy_covers_ext_init_and_packaging() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r"(?ms)^\[tool\.mypy\].*?^files\s*=\s*\[(.*?)\]", text)
    assert m is not None, "Missing [tool.mypy].files in pyproject.toml"
    mypy_files = re.findall(r'"([^"]+)"', m.group(1))
    for required in (
        "src/fijera",
        "src/ij",
        "src/pyfiji/__init__.py",
        "src/pyfiji/__main__.py",
        "src/pyfiji/api.py",
        "src/pyfiji/bench_core.py",
        "src/pyfiji/ext",
        "src/pyfiji/plugins.py",
        "packaging",
    ):
        assert required in mypy_files, f"{required!r} missing from [tool.mypy].files"


# ---------------------------------------------------------------------------
# 3. Zero-Qt `api.py <-> ext/` signature & provenance-coverage parity ratchet
# ---------------------------------------------------------------------------

#: Intentional, documented wrapper enrichments where `pyfiji.api.<name>` legitimately
#: differs from `pyfiji.ext.<mod>.<name>` (e.g., calibration auto-extraction or `show=`).
_ALLOWED_SIGNATURE_DIFFS: dict[str, dict[str, Any]] = {
    "distance_transform_3d": {"default_overrides": {"spacing": None}},
    "watershed_3d": {"default_overrides": {"spacing": None}},
    "register_stack": {"extra_kwonly": {"show"}},
    "save_ome_zarr": {"default_overrides": {"pyramid_levels": None}, "ignore_kwonly_order": True},
}


def _discover_api_ext_delegates() -> tuple[dict[str, tuple[str, str]], set[str]]:
    src = (ROOT / "src" / "pyfiji" / "api.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    all_set = set(api.__all__)
    delegates: dict[str, tuple[str, str]] = {}
    prov_covered: set[str] = set()

    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name not in all_set:
            continue
        mod_aliases: dict[str, str] = {}
        fn_aliases: dict[str, tuple[str, str]] = {}
        ext_calls: list[tuple[str, str]] = []
        for sub in ast.walk(node):
            if isinstance(sub, ast.ImportFrom) and sub.module:
                if sub.module == "pyfiji.ext":
                    for al in sub.names:
                        mod_aliases[al.asname or al.name] = al.name
                elif sub.module.startswith("pyfiji.ext."):
                    mod = sub.module.split(".", 2)[2]
                    for al in sub.names:
                        fn_aliases[al.asname or al.name] = (mod, al.name)
            elif isinstance(sub, ast.Call):
                if isinstance(sub.func, ast.Name):
                    if sub.func.id == "_maybe_record_provenance":
                        prov_covered.add(node.name)
                    elif sub.func.id in fn_aliases:
                        ext_calls.append(fn_aliases[sub.func.id])
                elif isinstance(sub.func, ast.Attribute) and isinstance(sub.func.value, ast.Name):
                    if sub.func.value.id in mod_aliases:
                        ext_calls.append((mod_aliases[sub.func.value.id], sub.func.attr))
        same = [pair for pair in ext_calls if pair[1] == node.name]
        if same:
            delegates[node.name] = same[0]
    return delegates, prov_covered


def _norm_params(
    params: list[inspect.Parameter],
    *,
    default_overrides: dict[str, Any],
    ignore_kw_order: bool,
    apply_overrides: bool,
) -> list[tuple[str, inspect._ParameterKind, bool, Any]]:
    items = []
    for p in params:
        dval = default_overrides[p.name] if (apply_overrides and p.name in default_overrides) else p.default
        items.append((p.name, p.kind, dval is inspect.Parameter.empty, dval))
    if ignore_kw_order:
        pos = [x for x in items if x[1] != inspect.Parameter.KEYWORD_ONLY]
        kw = sorted((x for x in items if x[1] == inspect.Parameter.KEYWORD_ONLY), key=lambda x: x[0])
        return pos + kw
    return items


def test_api_ext_wrapper_signature_parity_ratchet() -> None:
    """Every same-name `api.py` wrapper must match its `ext/` target's signature (params, kinds, defaults)."""
    delegates, _ = _discover_api_ext_delegates()
    assert len(delegates) >= 195, f"Expected >= 195 api->ext delegates, found {len(delegates)}"

    drifts: list[str] = []
    for name, (mod_name, fn_name) in sorted(delegates.items()):
        mod = importlib.import_module(f"pyfiji.ext.{mod_name}")
        target = getattr(mod, fn_name, None)
        wrapper = getattr(api, name)
        if target is None or not callable(target):
            continue

        rule = _ALLOWED_SIGNATURE_DIFFS.get(name, {})
        extra_kwonly: set[str] = set(rule.get("extra_kwonly", ()))
        default_overrides: dict[str, Any] = dict(rule.get("default_overrides", {}))
        ignore_kw_order = bool(rule.get("ignore_kwonly_order", False))

        w_params = [
            p for p in inspect.signature(wrapper).parameters.values()
            if not (p.name in extra_kwonly and p.kind == inspect.Parameter.KEYWORD_ONLY)
        ]
        t_params = list(inspect.signature(target).parameters.values())

        nw = _norm_params(
            w_params,
            default_overrides=default_overrides,
            ignore_kw_order=ignore_kw_order,
            apply_overrides=False,
        )
        nt = _norm_params(
            t_params,
            default_overrides=default_overrides,
            ignore_kw_order=ignore_kw_order,
            apply_overrides=True,
        )
        if nw != nt:
            drifts.append(f"{name} -> {mod_name}.{fn_name}\n  api={nw}\n  ext={nt}")

    assert not drifts, "api.py <-> ext/ signature drift detected:\n" + "\n".join(drifts)


def test_api_provenance_coverage_ratchet() -> None:
    """Lock the set of core I/O and processing wrappers calling `_maybe_record_provenance`."""
    _, prov_covered = _discover_api_ext_delegates()
    assert len(prov_covered) >= 33, f"Provenance coverage shrank to {len(prov_covered)}"
    required = {
        "apply_chromatic_correction",
        "batch_process",
        "calibrate_chromatic_shift",
        "colocalize",
        "correct_z_attenuation",
        "deconvolve_hyperstack",
        "deconvolve_rl",
        "deconvolve_wiener",
        "estimate_psf_from_beads",
        "localize_emitters",
        "measure_objects",
        "open_image",
        "predict_pixel_labels",
        "predict_pixel_probabilities",
        "register_elastic_stack",
        "register_rigid_stack",
        "register_volume_timelapse",
        "relate_objects",
        "run",
        "run_fiji_python",
        "run_macro",
        "save_mrc",
        "save_nifti",
        "save_nrrd",
        "save_numpy",
        "save_ome_tiff",
        "save_ome_zarr",
        "segment_cytoplasm",
        "segment_nuclei",
        "shading_correction",
        "stitch_grid",
        "track_spots",
        "train_pixel_classifier",
    }
    missing = required - prov_covered
    assert not missing, f"Core api wrappers dropped provenance recording: {sorted(missing)}"
