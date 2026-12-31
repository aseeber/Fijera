"""Pure-offline, zero-Qt tests for Wave 3 Track 2 interop ecosystem upgrades.

Covers:
  1. Chunk-aligned Dask virtual stacks (`TiffVirtualStack` & `ZarrVirtualStack` with
     `da.from_zarr` fast path + native-chunk fallback) and `from_dask(...)`.
  2. `AnnData` `obsm["spatial"]` export (`to_anndata`) and zero-dep `from_anndata(...)`.
  3. Cleanroom `SpatialData` bridge (`to_spatialdata` / `from_spatialdata` in both
     `as_dict=True` zero-dep bundle mode and lazy `spatialdata` object mode).
  4. `npe2` Napari manifest (`napari.yaml`), `pyproject.toml` entry point, wheel
     packaging metadata, and live `napari_npe2` reader/writer round-trips.
"""
from __future__ import annotations

import builtins
import importlib
import importlib.resources
import inspect
import os
import pathlib
import subprocess
import sys
import types
import xml.etree.ElementTree as ET
from typing import Any

import numpy as np
import pytest
import tifffile

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from pyfiji import api
from pyfiji.ext import (
    annotations,
    napari_npe2,
    single_cell,
    spatialdata_bridge,
    virtual_stack,
    writers,
    zarr_writer,
)
from pyfiji.ext.smlm import Emitter
from pyfiji.ext.tracking import Spot
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.roi import POINT, RECTANGLE, Roi

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Helpers: rich duck-typed Dask / AnnData / SpatialData mocks
# ---------------------------------------------------------------------------


class _RichDaskArray:
    """Pure-NumPy lazy Dask-like array supporting compute, chunks, transpose, slice, rechunk."""

    def __init__(
        self,
        compute_fn: Any,
        shape: tuple[int, ...],
        dtype: np.dtype[Any],
        chunks: tuple[tuple[int, ...], ...] | None = None,
    ) -> None:
        self._compute_fn = compute_fn
        self.shape = tuple(int(d) for d in shape)
        self.ndim = len(self.shape)
        self.dtype = np.dtype(dtype)
        self.chunks = (
            chunks
            if chunks is not None
            else tuple((d,) for d in self.shape)
        )

    def compute(self) -> np.ndarray:
        return np.asarray(self._compute_fn(), dtype=self.dtype)

    def astype(self, dtype: Any) -> _RichDaskArray:
        dt = np.dtype(dtype)
        return _RichDaskArray(
            lambda: self.compute().astype(dt),
            self.shape,
            dt,
            self.chunks,
        )

    def transpose(self, axes: tuple[int, ...] | list[int]) -> _RichDaskArray:
        perm = tuple(int(a) for a in axes)
        new_shape = tuple(self.shape[a] for a in perm)
        new_chunks = tuple(self.chunks[a] for a in perm)
        return _RichDaskArray(
            lambda: np.transpose(self.compute(), perm),
            new_shape,
            self.dtype,
            new_chunks,
        )

    def reshape(self, shape: tuple[int, ...]) -> _RichDaskArray:
        new_shape = tuple(int(d) for d in shape)
        return _RichDaskArray(
            lambda: self.compute().reshape(new_shape),
            new_shape,
            self.dtype,
            tuple((d,) for d in new_shape),
        )

    def rechunk(self, chunks: tuple[Any, ...]) -> _RichDaskArray:
        norm: list[tuple[int, ...]] = []
        for c, dim in zip(chunks, self.shape, strict=True):
            if isinstance(c, tuple):
                norm.append(c)
            else:
                step = min(dim, max(1, int(c)))
                full, rem = divmod(dim, step)
                norm.append((step,) * full + ((rem,) if rem else ()))
        return _RichDaskArray(
            self._compute_fn,
            self.shape,
            self.dtype,
            tuple(norm),
        )

    def __getitem__(self, item: Any) -> _RichDaskArray:
        if not isinstance(item, tuple):
            item = (item,)
        new_shape: list[int] = []
        new_chunks: list[tuple[int, ...]] = []
        src_axis = 0
        for idx in item:
            if idx is None:
                new_shape.append(1)
                new_chunks.append((1,))
            elif isinstance(idx, int):
                src_axis += 1
            elif isinstance(idx, slice):
                start, stop, step = idx.indices(self.shape[src_axis])
                length = len(range(start, stop, step))
                new_shape.append(length)
                new_chunks.append(
                    self.chunks[src_axis] if length == self.shape[src_axis] else (length,)
                )
                src_axis += 1
            else:
                raise TypeError(f"Unsupported index: {idx!r}")
        while src_axis < self.ndim:
            new_shape.append(self.shape[src_axis])
            new_chunks.append(self.chunks[src_axis])
            src_axis += 1
        return _RichDaskArray(
            lambda: self.compute()[item],
            tuple(new_shape),
            self.dtype,
            tuple(new_chunks),
        )


def _install_rich_dask_mock(
    monkeypatch: pytest.MonkeyPatch,
    *,
    from_zarr_impl: Any = None,
) -> dict[str, Any]:
    """Install a rich lazy Dask mock recording delayed calls and `from_zarr` calls."""
    stats: dict[str, Any] = {
        "delayed_nodes": 0,
        "from_delayed_shapes": [],
        "from_zarr_calls": [],
    }
    dask_mod = types.ModuleType("dask")
    da_mod = types.ModuleType("dask.array")

    def _delayed(fn: Any) -> Any:
        def _wrapper(*args: Any, **kwargs: Any) -> Any:
            stats["delayed_nodes"] += 1
            return lambda: fn(*args, **kwargs)

        return _wrapper

    def _from_delayed(delayed_obj: Any, shape: tuple[int, ...], dtype: Any) -> _RichDaskArray:
        stats["from_delayed_shapes"].append(tuple(shape))
        return _RichDaskArray(delayed_obj, shape, np.dtype(dtype))

    def _from_array(arr: np.ndarray, chunks: Any = "auto") -> _RichDaskArray:
        arr_np = np.asarray(arr)
        return _RichDaskArray(lambda: arr_np, arr_np.shape, arr_np.dtype)

    def _concatenate(items: list[_RichDaskArray], axis: int = 0) -> _RichDaskArray:
        first = items[0]
        ax = axis + first.ndim if axis < 0 else axis
        new_shape = list(first.shape)
        new_shape[ax] = sum(it.shape[ax] for it in items)
        new_chunks = list(first.chunks)
        new_chunks[ax] = tuple(c for it in items for c in it.chunks[ax])
        return _RichDaskArray(
            lambda: np.concatenate([it.compute() for it in items], axis=ax),
            tuple(new_shape),
            first.dtype,
            tuple(new_chunks),
        )

    def _stack(items: list[_RichDaskArray], axis: int = 0) -> _RichDaskArray:
        first = items[0]
        ax = axis + first.ndim + 1 if axis < 0 else axis
        new_shape = list(first.shape)
        new_shape.insert(ax, len(items))
        new_chunks = list(first.chunks)
        new_chunks.insert(ax, (1,) * len(items))
        return _RichDaskArray(
            lambda: np.stack([it.compute() for it in items], axis=ax),
            tuple(new_shape),
            first.dtype,
            tuple(new_chunks),
        )

    dask_mod.delayed = _delayed  # type: ignore[attr-defined]
    da_mod.from_delayed = _from_delayed  # type: ignore[attr-defined]
    da_mod.from_array = _from_array  # type: ignore[attr-defined]
    da_mod.concatenate = _concatenate  # type: ignore[attr-defined]
    da_mod.stack = _stack  # type: ignore[attr-defined]

    if from_zarr_impl is not None:
        def _from_zarr(url: Any, component: str | None = None, **kwargs: Any) -> Any:
            stats["from_zarr_calls"].append((url, component, kwargs))
            return from_zarr_impl(url, component=component, **kwargs)

        da_mod.from_zarr = _from_zarr  # type: ignore[attr-defined]

    dask_mod.array = da_mod  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "dask", dask_mod)
    monkeypatch.setitem(sys.modules, "dask.array", da_mod)
    return stats


def _install_mock_anndata(
    monkeypatch: pytest.MonkeyPatch,
    *,
    accept_obsm_kwarg: bool = True,
) -> types.ModuleType:
    mod = types.ModuleType("anndata")

    if accept_obsm_kwarg:
        class _MockAnnData:
            def __init__(
                self,
                X: Any,
                obs: Any = None,
                var: Any = None,
                obsm: dict[str, Any] | None = None,
            ) -> None:
                self.X = np.asarray(X)
                self.obs = obs
                self.var = var
                self.obsm = dict(obsm) if obsm is not None else {}
                self.shape = self.X.shape
                if isinstance(var, dict) and "feature" in var:
                    self.var_names = list(var["feature"])
                elif hasattr(var, "index"):
                    self.var_names = list(var.index)
                else:
                    self.var_names = [f"feature_{j}" for j in range(self.X.shape[1])]
    else:
        class _MockAnnData:  # type: ignore[no-redef]
            def __init__(self, X: Any, obs: Any = None, var: Any = None) -> None:
                self.X = np.asarray(X)
                self.obs = obs
                self.var = var
                self.shape = self.X.shape

    mod.AnnData = _MockAnnData  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "anndata", mod)
    return mod


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Minimal pure-stdlib YAML parser for validating `napari.yaml` without PyYAML."""
    lines = [
        (len(raw) - len(raw.lstrip(" ")), raw.strip())
        for raw in text.splitlines()
        if raw.strip() and not raw.lstrip().startswith("#")
    ]

    def _parse_scalar(val: str) -> Any:
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            return val[1:-1]
        if val == "true":
            return True
        if val == "false":
            return False
        if val == "null":
            return None
        return val

    def _parse_block(idx: int, min_indent: int) -> tuple[Any, int]:
        if idx >= len(lines):
            return {}, idx
        indent0, first = lines[idx]
        if first.startswith("- "):
            items: list[Any] = []
            while idx < len(lines) and lines[idx][0] == indent0 and lines[idx][1].startswith("- "):
                rest = lines[idx][1][2:].strip()
                if ":" in rest and not (rest.startswith('"') or rest.startswith("'")):
                    k, _, v = rest.partition(":")
                    entry: dict[str, Any] = {}
                    if v.strip():
                        entry[k.strip()] = _parse_scalar(v)
                        idx += 1
                    else:
                        idx += 1
                        val, idx = _parse_block(idx, indent0 + 2)
                        entry[k.strip()] = val
                    while idx < len(lines) and lines[idx][0] > indent0:
                        sub_indent, sub_line = lines[idx]
                        sk, _, sv = sub_line.partition(":")
                        if sv.strip():
                            entry[sk.strip()] = _parse_scalar(sv)
                            idx += 1
                        else:
                            idx += 1
                            sval, idx = _parse_block(idx, sub_indent + 2)
                            entry[sk.strip()] = sval
                    items.append(entry)
                else:
                    items.append(_parse_scalar(rest))
                    idx += 1
            return items, idx

        mapping: dict[str, Any] = {}
        while idx < len(lines) and lines[idx][0] >= min_indent:
            cur_indent, line = lines[idx]
            if cur_indent != indent0:
                break
            key, _, val_str = line.partition(":")
            if val_str.strip():
                mapping[key.strip()] = _parse_scalar(val_str)
                idx += 1
            else:
                idx += 1
                sub_val, idx = _parse_block(idx, cur_indent + 2)
                mapping[key.strip()] = sub_val
        return mapping, idx

    parsed, _ = _parse_block(0, 0)
    assert isinstance(parsed, dict)
    return parsed


# ---------------------------------------------------------------------------
# 0. Cross-track exact signatures, __all__, and zero-Qt / zero-heavy-dep contract
# ---------------------------------------------------------------------------


def test_cross_track_exact_signatures_and_all_exports() -> None:
    assert "from_dask" in annotations.__all__
    assert "from_anndata" in single_cell.__all__
    assert "to_spatialdata" in spatialdata_bridge.__all__
    assert "from_spatialdata" in spatialdata_bridge.__all__

    assert str(inspect.signature(annotations.from_dask)) == (
        "(array: 'Any', title: 'str' = 'dask', *, axes: 'str | None' = None, "
        "calibration: 'Mapping[str, Any] | None' = None) -> 'ImagePlus'"
    )
    assert str(inspect.signature(single_cell.from_anndata)) == (
        "(adata: 'Any', *, include_spatial: 'bool' = True) -> 'list[dict[str, Any]]'"
    )
    assert str(inspect.signature(spatialdata_bridge.to_spatialdata)) == (
        "(image: 'ImagePlus | np.ndarray', *, labels: 'np.ndarray | ImagePlus | None' = None, "
        "table: 'Any' = None, points: 'Any' = None, shapes: 'Any' = None, "
        "name: 'str' = 'image', as_dict: 'bool' = False) -> 'Any'"
    )
    assert str(inspect.signature(spatialdata_bridge.from_spatialdata)) == (
        "(sdata: 'Any', *, image_key: 'str | None' = None, "
        "labels_key: 'str | None' = None, table_key: 'str | None' = None) -> 'dict[str, Any]'"
    )


def test_wave3_interop_modules_zero_qt_and_zero_eager_heavy_imports() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    probe = (
        "import sys\n"
        "import pyfiji.ext.annotations\n"
        "import pyfiji.ext.single_cell\n"
        "import pyfiji.ext.spatialdata_bridge\n"
        "import pyfiji.ext.napari_npe2\n"
        "forbidden = (\n"
        "    'PySide6', 'shiboken6', 'pyfiji.ui', 'pyfiji.ij1.executer',\n"
        "    'dask', 'anndata', 'spatialdata', 'napari', 'npe2', 'scipy',\n"
        ")\n"
        "bad = [m for m in sys.modules if any(m == f or m.startswith(f + '.') for f in forbidden)]\n"
        "assert not bad, f'Forbidden eager imports: {bad}'\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 1. Chunk-aligned Dask virtual stacks + from_dask
# ---------------------------------------------------------------------------


def test_tiff_virtual_stack_to_dask_groups_chunks_lazily(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vol = np.arange(10 * 8 * 12, dtype=np.uint16).reshape(10, 8, 12)
    tif_path = tmp_path / "zstack10.tif"
    tifffile.imwrite(tif_path, vol)

    stats = _install_rich_dask_mock(monkeypatch)

    imp_v = api.open_image(tif_path, virtual=True)
    try:
        reads: list[int] = []
        orig_read = imp_v.planes._read_physical_page

        def _count_read(idx: int) -> np.ndarray:
            reads.append(idx)
            return orig_read(idx)

        monkeypatch.setattr(imp_v.planes, "_read_physical_page", _count_read)

        # 10 Z slices with chunk size 4 -> 3 chunk-aligned delayed nodes (4, 4, 2), NOT 10!
        d5 = api.to_dask(imp_v, chunks=(1, 4, 1, 8, 12), hyperstack=True)
        assert d5.shape == (1, 10, 1, 8, 12)
        assert d5.chunks == ((1,), (4, 4, 2), (1,), (8,), (12,))
        assert stats["delayed_nodes"] == 3
        assert stats["from_delayed_shapes"] == [
            (1, 4, 1, 8, 12),
            (1, 4, 1, 8, 12),
            (1, 2, 1, 8, 12),
        ]
        assert reads == []

        computed = d5.compute()
        assert computed.shape == (1, 10, 1, 8, 12)
        assert np.array_equal(computed[0, :, 0], vol)
        assert len(reads) == 10

        # Squeezed hyperstack=False with chunks=(5, 8, 12) -> 2 delayed nodes!
        stats["delayed_nodes"] = 0
        stats["from_delayed_shapes"].clear()
        reads.clear()
        d3 = api.to_dask(imp_v, chunks=(5, 8, 12), hyperstack=False)
        assert d3.shape == (10, 8, 12)
        assert d3.chunks == ((5, 5), (8,), (12,))
        assert stats["delayed_nodes"] == 2
        assert reads == []
        assert np.array_equal(d3.compute(), vol)

        # Dict chunks and 3-tuple chunks on 5D hyperstack
        stats["delayed_nodes"] = 0
        d_dict = api.to_dask(imp_v, chunks={"Z": 5}, hyperstack=True)
        assert stats["delayed_nodes"] == 2
        assert d_dict.chunks[1] == (5, 5)

        stats["delayed_nodes"] = 0
        d_short = api.to_dask(imp_v, chunks=(5, 8, 12), hyperstack=True)
        assert stats["delayed_nodes"] == 2
        assert d_short.chunks == ((1,), (5, 5), (1,), (8,), (12,))

        # Spatial rechunk requested
        d_rechunk = api.to_dask(imp_v, chunks=(1, 5, 1, 4, 6), hyperstack=True)
        assert d_rechunk.chunks == ((1,), (5, 5), (1,), (4, 4), (6, 6))
        assert np.array_equal(d_rechunk.compute()[0, :, 0], vol)

        # Invalid chunk specs fail fast
        with pytest.raises(ValueError, match="positive"):
            api.to_dask(imp_v, chunks=(1, 0, 1, 8, 12))
        with pytest.raises(ValueError, match="boolean"):
            api.to_dask(imp_v, chunks=(True, 4, 1, 8, 12))
        with pytest.raises(ValueError, match="Unknown chunk axis"):
            api.to_dask(imp_v, chunks={"Q": 2})
    finally:
        imp_v.close()


def test_zarr_virtual_stack_to_dask_from_zarr_and_chunk_aligned_fallback(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    arr = np.arange(8 * 2 * 12 * 12, dtype=np.uint16).reshape(1, 8, 2, 12, 12)
    imp = api.from_numpy(arr, title="zarr_hyp")
    store = tmp_path / "chunked.ome.zarr"
    zarr_writer.save_ome_zarr(
        imp,
        store,
        zarr_format=3,
        pyramid_levels=1,
        chunks=(2, 4, 12, 12),  # (C, Z, Y, X) -> Z chunks of 4, C chunks of 2!
    )

    # Case A: da.from_zarr available and succeeds!
    def _fake_from_zarr(url: Any, component: str | None = None, **_kw: Any) -> _RichDaskArray:
        # OME-Zarr writes 4D CZYX shape (2, 8, 12, 12) when nT=1
        czyx = np.moveaxis(arr[0], 0, 1)  # (2, 8, 12, 12)
        return _RichDaskArray(
            lambda: czyx,
            czyx.shape,
            czyx.dtype,
            chunks=((2,), (4, 4), (12,), (12,)),
        )

    stats = _install_rich_dask_mock(monkeypatch, from_zarr_impl=_fake_from_zarr)
    imp_z = virtual_stack.open_virtual_zarr(store)
    try:
        misses_before = imp_z.planes.cache_misses
        da_zarr = api.to_dask(imp_z, chunks="auto", hyperstack=True)
        assert len(stats["from_zarr_calls"]) == 1
        assert stats["delayed_nodes"] == 0
        assert da_zarr.shape == (1, 8, 2, 12, 12)
        assert da_zarr.chunks == ((1,), (4, 4), (2,), (12,), (12,))
        assert np.array_equal(da_zarr.compute(), arr)
        # Zero additional ZarrVirtualStack cache misses occurred because da.from_zarr handled it directly
        assert imp_z.planes.cache_misses == misses_before

        # Explicit chunks rechunks the from_zarr result
        da_re = api.to_dask(imp_z, chunks=(1, 8, 1, 12, 12), hyperstack=True)
        assert da_re.chunks == ((1,), (8,), (1, 1), (12,), (12,))
        assert np.array_equal(da_re.compute(), arr)
    finally:
        imp_z.close()

    # Case B: da.from_zarr absent / raises ImportError -> falls back to Zarr native-chunk delayed blocks!
    def _failing_from_zarr(*_a: Any, **_kw: Any) -> Any:
        raise ImportError("zarr not installed")

    stats_fb = _install_rich_dask_mock(monkeypatch, from_zarr_impl=_failing_from_zarr)
    imp_z2 = virtual_stack.open_virtual_zarr(store)
    try:
        misses_before_fb = imp_z2.planes.cache_misses
        da_fb = api.to_dask(imp_z2, chunks="auto", hyperstack=True)
        # Native Zarr chunks along Z=4 (2 blocks), C=2 (1 block), T=1 (1 block) => 2 delayed nodes, NOT 16!
        assert stats_fb["delayed_nodes"] == 2
        assert imp_z2.planes.cache_misses == misses_before_fb
        assert da_fb.shape == (1, 8, 2, 12, 12)
        assert np.array_equal(da_fb.compute(), arr)
        assert imp_z2.planes.cache_misses > misses_before_fb

        # Flattened hyperstack=False also groups into chunk-aligned blocks
        stats_fb["delayed_nodes"] = 0
        da_flat = api.to_dask(imp_z2, chunks=(8, 12, 12), hyperstack=False)
        assert stats_fb["delayed_nodes"] == 2
        assert da_flat.shape == (16, 12, 12)
        assert np.array_equal(da_flat.compute(), arr.reshape(16, 12, 12))
    finally:
        imp_z2.close()

    # Closed ZarrVirtualStack raises ValueError
    with pytest.raises(ValueError, match="closed"):
        api.to_dask(imp_z2)


def test_from_dask_duck_typed_axes_and_calibration() -> None:
    class _DuckDask:
        def __init__(self, arr: np.ndarray) -> None:
            self._arr = arr
            self.computed = False

        def compute(self) -> np.ndarray:
            self.computed = True
            return self._arr

    # 1. 2D YX with calibration mapping
    arr_yx = np.arange(20, dtype=np.uint16).reshape(4, 5)
    d_yx = _DuckDask(arr_yx)
    imp_yx = annotations.from_dask(
        d_yx,
        title="plane_yx",
        axes="YX",
        calibration={"pixel_width": 0.25, "pixel_height": 0.5, "unit": "um", "origin": (1.0, 2.0)},
    )
    assert d_yx.computed is True
    assert imp_yx.title == "plane_yx"
    assert imp_yx.image_type == GRAY16
    assert np.array_equal(api.to_numpy(imp_yx), arr_yx)
    assert imp_yx.calibration.pixel_width == pytest.approx(0.25)
    assert imp_yx.calibration.pixel_height == pytest.approx(0.5)
    assert imp_yx.calibration.x_origin == pytest.approx(1.0)
    assert imp_yx.calibration.y_origin == pytest.approx(2.0)

    # 2. CYX
    arr_cyx = np.arange(3 * 6 * 7, dtype=np.uint8).reshape(3, 6, 7)
    imp_cyx = annotations.from_dask(
        _DuckDask(arr_cyx),
        title="ch3",
        axes="CYX",
        calibration={"channel_names": ["DAPI", "GFP", "RFP"]},
    )
    assert (imp_cyx.n_frames, imp_cyx.n_slices, imp_cyx.n_channels) == (1, 1, 3)
    assert api.get_calibration(imp_cyx)["channel_names"] == ["DAPI", "GFP", "RFP"]
    assert np.array_equal(api.to_numpy(imp_cyx, axes="CYX"), arr_cyx)

    # 3. CZYX, TZYX, TCZYX (permuted axis orders!)
    arr_czyx = np.arange(2 * 3 * 4 * 5, dtype=np.float32).reshape(2, 3, 4, 5)
    imp_czyx = annotations.from_dask(_DuckDask(arr_czyx), axes="CZYX")
    assert (imp_czyx.n_frames, imp_czyx.n_slices, imp_czyx.n_channels) == (1, 3, 2)
    assert imp_czyx.image_type == GRAY32
    assert np.array_equal(api.to_numpy(imp_czyx, axes="CZYX"), arr_czyx)

    arr_tzyx = np.arange(2 * 4 * 5 * 6, dtype=np.uint8).reshape(2, 4, 5, 6)
    imp_tzyx = annotations.from_dask(
        _DuckDask(arr_tzyx),
        axes="TZYX",
        calibration={"scale": (3.0, 1.5, 0.5, 0.25)},
    )
    assert (imp_tzyx.n_frames, imp_tzyx.n_slices, imp_tzyx.n_channels) == (2, 4, 1)
    assert imp_tzyx.calibration.frame_interval == pytest.approx(3.0)
    assert imp_tzyx.calibration.pixel_depth == pytest.approx(1.5)
    assert imp_tzyx.calibration.pixel_height == pytest.approx(0.5)
    assert imp_tzyx.calibration.pixel_width == pytest.approx(0.25)

    arr_tczyx = np.arange(2 * 3 * 4 * 5 * 6, dtype=np.uint16).reshape(2, 3, 4, 5, 6)
    imp_tczyx = annotations.from_dask(_DuckDask(arr_tczyx), axes="TCZYX")
    assert (imp_tczyx.n_frames, imp_tczyx.n_slices, imp_tczyx.n_channels) == (2, 4, 3)
    assert np.array_equal(api.to_numpy(imp_tczyx, axes="TCZYX"), arr_tczyx)

    # 4. Shape inference when axes=None (2D, 3D ZYX, 4D ZCYX, 5D TZCYX, 6D RGB)
    assert annotations.from_dask(_DuckDask(np.zeros((4, 5), dtype=np.uint8))).n_slices == 1
    assert annotations.from_dask(_DuckDask(np.zeros((3, 4, 5), dtype=np.uint8))).n_slices == 3
    imp_4d_inf = annotations.from_dask(_DuckDask(np.zeros((3, 2, 4, 5), dtype=np.uint8)))
    assert (imp_4d_inf.n_slices, imp_4d_inf.n_channels) == (3, 2)
    imp_5d_inf = annotations.from_dask(_DuckDask(np.zeros((2, 3, 2, 4, 5), dtype=np.uint8)))
    assert (imp_5d_inf.n_frames, imp_5d_inf.n_slices, imp_5d_inf.n_channels) == (2, 3, 2)
    imp_rgb = annotations.from_dask(_DuckDask(np.zeros((4, 5, 3), dtype=np.uint8)), axes="YXS")
    assert imp_rgb.image_type == COLOR_RGB

    # 5. Accepts api.get_calibration(imp) dict and Calibration instance directly
    cal_dict = api.get_calibration(imp_yx)
    imp_from_cal = annotations.from_dask(_DuckDask(arr_yx), calibration=cal_dict)
    assert imp_from_cal.calibration.pixel_width == pytest.approx(0.25)

    cal_obj = Calibration(pixel_width=0.75, pixel_height=0.75, unit="mm")
    imp_from_cal_obj = annotations.from_dask(_DuckDask(arr_yx), calibration=cal_obj)
    assert imp_from_cal_obj.calibration.pixel_width == pytest.approx(0.75)
    assert imp_from_cal_obj.calibration.unit == "mm"

    # 6. Validation errors
    with pytest.raises(ValueError, match="None"):
        annotations.from_dask(None)
    with pytest.raises(ValueError, match=">=2D"):
        annotations.from_dask(np.zeros(4))
    with pytest.raises(ValueError, match="Expected one axis label"):
        annotations.from_dask(arr_yx, axes="ZYX")
    with pytest.raises(ValueError, match="Unsupported calibration keys"):
        annotations.from_dask(arr_yx, calibration={"bogus_key": 1})


# ---------------------------------------------------------------------------
# 2. AnnData obsm["spatial"] + from_anndata
# ---------------------------------------------------------------------------


def test_to_anndata_obsm_spatial_2d_3d_xy_and_from_anndata_roundtrip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_mock_anndata(monkeypatch, accept_obsm_kwarg=True)

    # 2D measure_objects -> obsm["spatial"] shape (N, 2) float64
    labels2 = np.zeros((20, 20), dtype=np.int32)
    labels2[2:6, 4:8] = 1
    labels2[12:16, 10:16] = 2
    img2 = np.full((20, 20), 40.0, dtype=np.float64)
    img2[labels2 == 2] = 120.0
    rows2 = single_cell.measure_objects(img2, labels2, spacing=(0.5, 0.25))

    adata_compat = single_cell.to_anndata(rows2)
    assert "spatial" in adata_compat.obsm
    sp2 = adata_compat.obsm["spatial"]
    assert sp2.dtype == np.float64
    assert sp2.shape == (2, 2)
    assert sp2[0, 0] == pytest.approx(rows2[0]["centroid_x"])
    assert sp2[0, 1] == pytest.approx(rows2[0]["centroid_y"])
    # Backwards-compatible default keeps centroid columns in X too
    assert "centroid_x" in adata_compat.var_names
    assert "centroid_y" in adata_compat.var_names

    # exclude_spatial_from_x=True omits centroid_x/centroid_y from X while keeping obsm["spatial"]
    adata_clean = single_cell.to_anndata(rows2, exclude_spatial_from_x=True)
    assert "centroid_x" not in adata_clean.var_names
    assert "centroid_y" not in adata_clean.var_names
    assert np.array_equal(adata_clean.obsm["spatial"], sp2)

    # from_anndata round-trips with include_spatial=True and omits with include_spatial=False
    back_with_sp = single_cell.from_anndata(adata_clean, include_spatial=True)
    assert len(back_with_sp) == 2
    assert back_with_sp[0]["label"] == 1
    assert back_with_sp[0]["centroid_x"] == pytest.approx(rows2[0]["centroid_x"])
    assert back_with_sp[0]["centroid_y"] == pytest.approx(rows2[0]["centroid_y"])
    assert back_with_sp[1]["mean"] == pytest.approx(120.0, rel=1e-5)

    back_no_sp = single_cell.from_anndata(adata_clean, include_spatial=False)
    assert "centroid_x" not in back_no_sp[0]
    assert "centroid_y" not in back_no_sp[0]

    # 3D measure_objects -> obsm["spatial"] shape (N, 3) float64
    labels3 = np.zeros((6, 10, 10), dtype=np.int32)
    labels3[1:4, 2:6, 3:7] = 1
    rows3 = single_cell.measure_objects(np.ones((6, 10, 10)), labels3, spacing=(2.0, 1.0, 0.5))
    adata3 = single_cell.to_anndata(rows3, exclude_spatial_from_x=True)
    assert adata3.obsm["spatial"].shape == (1, 3)
    assert adata3.obsm["spatial"].dtype == np.float64
    assert adata3.obsm["spatial"][0].tolist() == pytest.approx(
        [rows3[0]["centroid_x"], rows3[0]["centroid_y"], rows3[0]["centroid_z"]]
    )
    rows3_back = single_cell.from_anndata(adata3, include_spatial=True)
    assert rows3_back[0]["centroid_z"] == pytest.approx(rows3[0]["centroid_z"])

    # x/y/z coordinate rows
    xy_rows = [
        {"label": 1, "x": 10.5, "y": 20.25, "intensity": 55.0},
        {"label": 2, "x": 30.0, "y": 40.75, "intensity": 80.0},
    ]
    adata_xy = single_cell.to_anndata(xy_rows, exclude_spatial_from_x=True)
    assert adata_xy.obsm["spatial"].shape == (2, 2)
    assert np.allclose(adata_xy.obsm["spatial"], [[10.5, 20.25], [30.0, 40.75]])

    # Rows without spatial columns do NOT create obsm["spatial"]
    plain_adata = single_cell.to_anndata([{"label": 1, "area": 10.0}])
    assert "spatial" not in plain_adata.obsm

    # Legacy AnnData mock lacking obsm kwarg still gets obsm["spatial"] attached
    _install_mock_anndata(monkeypatch, accept_obsm_kwarg=False)
    legacy_ad = single_cell.to_anndata(xy_rows)
    assert hasattr(legacy_ad, "obsm")
    assert np.allclose(legacy_ad.obsm["spatial"], [[10.5, 20.25], [30.0, 40.75]])


def test_from_anndata_duck_typed_sparse_dataframe_and_errors() -> None:
    class _SparseLike:
        def __init__(self, arr: np.ndarray) -> None:
            self._arr = arr

        def toarray(self) -> np.ndarray:
            return self._arr

    class _ColWrapper:
        def __init__(self, vals: list[Any]) -> None:
            self._vals = vals

        def tolist(self) -> list[Any]:
            return list(self._vals)

    class _DataFrameLike:
        def __init__(self, data: dict[str, list[Any]], index: list[str] | None = None) -> None:
            self._data = data
            self.columns = list(data.keys())
            self.index = index if index is not None else [str(i) for i in range(len(next(iter(data.values()), [])))]

        def __getitem__(self, key: str) -> _ColWrapper:
            return _ColWrapper(self._data[key])

    duck = types.SimpleNamespace(
        X=_SparseLike(np.array([[1.5, 2.5], [3.5, 4.5]], dtype=np.float32)),
        var=_DataFrameLike({}, index=["area", "intensity"]),
        obs=_DataFrameLike({"label": [10, 20], "cell_type": ["T", "B"]}),
        obsm={"spatial": np.array([[5.0, 6.0, 1.0], [7.0, 8.0, 2.0]])},
    )
    rows = single_cell.from_anndata(duck)
    assert len(rows) == 2
    assert rows[0] == {
        "label": 10,
        "cell_type": "T",
        "area": pytest.approx(1.5),
        "intensity": pytest.approx(2.5),
        "centroid_x": 5.0,
        "centroid_y": 6.0,
        "centroid_z": 1.0,
    }

    # Empty AnnData -> []
    empty_ad = types.SimpleNamespace(X=np.empty((0, 0), dtype=np.float32), obs={}, var={})
    assert single_cell.from_anndata(empty_ad) == []

    # Invalid inputs
    with pytest.raises(TypeError, match="AnnData-like"):
        single_cell.from_anndata({"not": "anndata"})
    with pytest.raises(ValueError, match="2-D"):
        single_cell.from_anndata(types.SimpleNamespace(X=np.zeros(4)))
    with pytest.raises(ValueError, match="rows"):
        single_cell.from_anndata(
            types.SimpleNamespace(
                X=np.zeros((2, 2)),
                obsm={"spatial": np.zeros((3, 2))},
            )
        )


# ---------------------------------------------------------------------------
# 3. Cleanroom SpatialData bridge
# ---------------------------------------------------------------------------


def test_spatialdata_as_dict_roundtrip_all_modalities() -> None:
    arr = np.arange(2 * 12 * 16, dtype=np.uint16).reshape(2, 12, 16)
    imp = api.from_numpy(arr, title="fov_01", axes="CYX")
    api.set_calibration(
        imp,
        pixel_width=0.325,
        pixel_height=0.325,
        unit="um",
        origin=(1.5, -2.0),
        channel_names=["DAPI", "GFP"],
    )

    labels = np.zeros((12, 16), dtype=np.int32)
    labels[2:6, 2:7] = 1
    labels[6:10, 8:14] = 2

    rows = single_cell.measure_objects(imp, labels, channel_names=["DAPI", "GFP"])
    spots = [Spot(id=1, frame=0, y=3.5, x=4.0, intensity=99.0), Spot(id=2, frame=1, y=7.5, x=10.0, intensity=120.0)]
    ovl = Overlay()
    ovl.add(Roi(2, 2, 5, 4, type=RECTANGLE, name="cell1"))
    ovl.add(Roi(8, 6, 6, 4, type=RECTANGLE, name="cell2"))

    bundle = spatialdata_bridge.to_spatialdata(
        imp,
        labels=labels,
        table=rows,
        points=spots,
        shapes=ovl,
        name="fov_01",
        as_dict=True,
    )
    assert set(bundle.keys()) == {"images", "labels", "tables", "points", "shapes", "coordinate_system"}
    assert bundle["coordinate_system"] == "global"
    assert "fov_01" in bundle["images"]
    assert "labels" in bundle["labels"]
    assert "table" in bundle["tables"]
    assert "points" in bundle["points"]
    assert "shapes" in bundle["shapes"]
    assert bundle["tables"]["table"]["spatial"].shape == (2, 2)

    restored = spatialdata_bridge.from_spatialdata(bundle)
    imp_back = restored["image"]
    assert isinstance(imp_back, ImagePlus)
    assert imp_back.title == "fov_01"
    assert np.array_equal(api.to_numpy(imp_back, axes="CYX"), arr)
    assert imp_back.calibration.pixel_width == pytest.approx(0.325)
    assert imp_back.calibration.pixel_height == pytest.approx(0.325)
    assert imp_back.calibration.x_origin == pytest.approx(1.5)
    assert imp_back.calibration.y_origin == pytest.approx(-2.0)
    assert api.get_calibration(imp_back)["channel_names"] == ["DAPI", "GFP"]

    assert np.array_equal(restored["labels"], labels)
    assert len(restored["table"]) == 2
    assert restored["table"][0]["label"] == 1
    assert restored["points"]["coordinates"].shape == (2, 2)
    assert np.allclose(restored["points"]["coordinates"], [[3.5, 4.0], [7.5, 10.0]])
    assert len(restored["shapes"]) == 2
    assert [r.name for r in restored["shapes"]] == ["cell1", "cell2"]

    # Also test bare numpy array, ResultsTable, Emitter points, and PointRoi
    rt = api.dicts_to_results([{"Area": 10.0, "Mean": 25.0}])
    emitters = [Emitter(frame=0, x=2.0, y=3.0, photons=500.0, background=5.0, sigma_x=1.0, sigma_y=1.0, uncertainty_xy=0.1, snr=10.0)]
    bundle_np = spatialdata_bridge.to_spatialdata(
        np.arange(16, dtype=np.float32).reshape(4, 4),
        table=rt,
        points=emitters,
        as_dict=True,
    )
    res_np = spatialdata_bridge.from_spatialdata(bundle_np)
    assert np.array_equal(api.to_numpy(res_np["image"]), np.arange(16, dtype=np.float32).reshape(4, 4))
    assert res_np["table"] == [{"Area": 10.0, "Mean": 25.0}]
    assert res_np["labels"] is None
    assert res_np["shapes"] is None

    pt_roi = Roi(3, 5, 1, 1, type=POINT, name="p1")
    bundle_pt = spatialdata_bridge.to_spatialdata(
        np.zeros((8, 8), dtype=np.uint8), points=pt_roi, as_dict=True
    )
    assert np.allclose(bundle_pt["points"]["points"]["coordinates"], [[5.0, 3.0]])


def test_spatialdata_lazy_import_missing_and_mocked_real_roundtrip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imp = api.from_numpy(np.arange(24, dtype=np.uint16).reshape(4, 6), title="raw2d")
    api.set_calibration(imp, pixel_width=0.5, pixel_height=0.25, unit="um")
    labels = np.zeros((4, 6), dtype=np.int32)
    labels[1:3, 1:4] = 1
    rows = [{"label": 1, "area": 6.0, "centroid_x": 1.0, "centroid_y": 0.5}]

    # 1. Missing spatialdata raises actionable ImportError recommending pip install spatialdata
    real_import = builtins.__import__

    def _block_sd(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "spatialdata" or name.startswith("spatialdata."):
            raise ImportError("No module named 'spatialdata'")
        return real_import(name, *args, **kwargs)

    with monkeypatch.context() as mp:
        mp.delitem(sys.modules, "spatialdata", raising=False)
        mp.delitem(sys.modules, "spatialdata.models", raising=False)
        mp.setattr(builtins, "__import__", _block_sd)
        with pytest.raises(ImportError, match="pip install spatialdata"):
            spatialdata_bridge.to_spatialdata(imp, labels=labels, as_dict=False)

    # 2. Mocked real spatialdata + anndata verifies Image2DModel/Image3DModel/Labels/Table/Points/Shapes
    _install_mock_anndata(monkeypatch, accept_obsm_kwarg=True)

    sd_mod = types.ModuleType("spatialdata")
    sd_models = types.ModuleType("spatialdata.models")
    sd_trans = types.ModuleType("spatialdata.transformations")
    calls: list[str] = []

    class _Scale:
        def __init__(self, scale: tuple[float, ...], axes: tuple[str, ...]) -> None:
            self.scale = tuple(scale)
            self.axes = tuple(axes)

    class _ParsedArray:
        def __init__(self, data: np.ndarray, dims: tuple[str, ...], transformations: dict[str, Any] | None = None) -> None:
            self.data = np.asarray(data)
            self.values = self.data
            self.dims = tuple(dims)
            self.attrs = {"transform": dict(transformations or {})}

    class _ModelStub:
        def __init__(self, tag: str) -> None:
            self.tag = tag

        def parse(self, data: Any, dims: tuple[str, ...] = (), transformations: dict[str, Any] | None = None, **_kw: Any) -> Any:
            calls.append(self.tag)
            if self.tag.startswith(("Image", "Labels")):
                return _ParsedArray(np.asarray(data), dims=dims, transformations=transformations)
            return data

    class _SpatialData:
        def __init__(
            self,
            images: dict[str, Any] | None = None,
            labels: dict[str, Any] | None = None,
            tables: dict[str, Any] | None = None,
            points: dict[str, Any] | None = None,
            shapes: dict[str, Any] | None = None,
        ) -> None:
            self.images = dict(images or {})
            self.labels = dict(labels or {})
            self.tables = dict(tables or {})
            self.points = dict(points or {})
            self.shapes = dict(shapes or {})

    sd_trans.Scale = _Scale  # type: ignore[attr-defined]
    sd_models.Image2DModel = _ModelStub("Image2DModel")  # type: ignore[attr-defined]
    sd_models.Image3DModel = _ModelStub("Image3DModel")  # type: ignore[attr-defined]
    sd_models.Labels2DModel = _ModelStub("Labels2DModel")  # type: ignore[attr-defined]
    sd_models.Labels3DModel = _ModelStub("Labels3DModel")  # type: ignore[attr-defined]
    sd_models.TableModel = _ModelStub("TableModel")  # type: ignore[attr-defined]
    sd_models.PointsModel = _ModelStub("PointsModel")  # type: ignore[attr-defined]
    sd_models.ShapesModel = _ModelStub("ShapesModel")  # type: ignore[attr-defined]
    sd_mod.SpatialData = _SpatialData  # type: ignore[attr-defined]
    sd_mod.models = sd_models  # type: ignore[attr-defined]
    sd_mod.transformations = sd_trans  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "spatialdata", sd_mod)
    monkeypatch.setitem(sys.modules, "spatialdata.models", sd_models)
    monkeypatch.setitem(sys.modules, "spatialdata.transformations", sd_trans)

    pts = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float64)
    shp = [Roi(1, 1, 3, 2, type=RECTANGLE, name="r1")]
    sdata = spatialdata_bridge.to_spatialdata(
        imp,
        labels=labels,
        table=rows,
        points=pts,
        shapes=shp,
        name="sample",
        as_dict=False,
    )
    assert isinstance(sdata, _SpatialData)
    assert calls == ["Image2DModel", "Labels2DModel", "TableModel", "PointsModel", "ShapesModel"]

    back = spatialdata_bridge.from_spatialdata(
        sdata, image_key="sample", labels_key="labels", table_key="table"
    )
    assert isinstance(back["image"], ImagePlus)
    assert np.array_equal(api.to_numpy(back["image"]), api.to_numpy(imp))
    assert back["image"].calibration.pixel_width == pytest.approx(0.5)
    assert back["image"].calibration.pixel_height == pytest.approx(0.25)
    assert np.array_equal(back["labels"], labels)
    assert back["table"][0]["label"] == 1
    assert back["table"][0]["centroid_x"] == pytest.approx(1.0)
    assert np.allclose(back["points"]["coordinates"], pts)
    assert len(back["shapes"]) == 1

    # 3D volume uses Image3DModel and Labels3DModel
    calls.clear()
    imp3 = api.from_numpy(np.arange(2 * 4 * 5, dtype=np.uint8).reshape(2, 4, 5), title="vol3d")
    lbl3 = np.zeros((2, 4, 5), dtype=np.int32)
    sdata3 = spatialdata_bridge.to_spatialdata(imp3, labels=lbl3, as_dict=False)
    assert calls == ["Image3DModel", "Labels3DModel"]
    assert np.array_equal(api.to_numpy(spatialdata_bridge.from_spatialdata(sdata3)["image"]), api.to_numpy(imp3))

    # Multiscale DataTree element unwraps scale0/image cleanly
    tree_elem = {"scale0": {"image": _ParsedArray(np.ones((1, 4, 5), dtype=np.uint8), dims=("c", "y", "x"))}}
    tree_sd = _SpatialData(images={"pyr": tree_elem})
    tree_back = spatialdata_bridge.from_spatialdata(tree_sd)
    assert tree_back["image"].height == 4 and tree_back["image"].width == 5

    # Error handling: missing key, time series in real SpatialData, bad labels, bad sdata
    with pytest.raises(KeyError, match="missing"):
        spatialdata_bridge.from_spatialdata(sdata, image_key="missing")
    imp_t = api.from_numpy(np.zeros((2, 1, 1, 4, 4), dtype=np.uint8))
    with pytest.raises(ValueError, match="time series"):
        spatialdata_bridge.to_spatialdata(imp_t, as_dict=False)
    with pytest.raises(ValueError, match="integer dtype"):
        spatialdata_bridge.to_spatialdata(imp, labels=np.zeros((4, 6), dtype=np.float32), as_dict=True)
    with pytest.raises(TypeError, match="SpatialData"):
        spatialdata_bridge.from_spatialdata(12345)


# ---------------------------------------------------------------------------
# 4. npe2 Napari plugin manifest & live reader/writer round-trips
# ---------------------------------------------------------------------------


def test_npe2_manifest_schema_entry_point_and_command_resolution() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    ep_groups = pyproject["project"]["entry-points"]
    assert "napari.manifest" in ep_groups
    assert ep_groups["napari.manifest"]["fijera"] == "pyfiji.ext:napari.yaml"

    manifest_res = importlib.resources.files("pyfiji.ext").joinpath("napari.yaml")
    raw_bytes = manifest_res.read_bytes()
    assert b"\r\n" not in raw_bytes, "napari.yaml must use LF line endings"
    text = raw_bytes.decode("utf-8")
    assert "\t" not in text, "napari.yaml must not contain tab indentation"

    manifest = _parse_simple_yaml(text)
    assert manifest["name"] == "fijera"
    assert manifest["display_name"] == "Fijera"

    contribs = manifest["contributions"]
    commands = contribs["commands"]
    cmd_ids = {c["id"] for c in commands}
    assert cmd_ids == {
        "fijera.get_reader",
        "fijera.write_single_image",
        "fijera.write_multiple",
    }

    # Verify every command python_name resolves cleanly to a callable
    for cmd in commands:
        mod_name, _, attr_name = cmd["python_name"].partition(":")
        mod = importlib.import_module(mod_name)
        target = getattr(mod, attr_name)
        assert callable(target), cmd["python_name"]

    # Readers cover all 10 required bioimaging formats and accept directories (.ome.zarr)
    readers_cfg = contribs["readers"]
    assert len(readers_cfg) >= 1
    assert any(r.get("accepts_directories") is True for r in readers_cfg)
    all_patterns = {p for r in readers_cfg for p in r["filename_patterns"]}
    required_patterns = {
        "*.ome.zarr",
        "*.ome.tif",
        "*.ome.tiff",
        "*.nd2",
        "*.czi",
        "*.lif",
        "*.lsm",
        "*.svs",
        "*.qptiff",
        "*.ims",
    }
    assert required_patterns <= all_patterns
    assert all(r["command"] in cmd_ids for r in readers_cfg)

    # Writers cover .ome.tif and .ome.zarr for single and multiple layers
    writers_cfg = contribs["writers"]
    assert len(writers_cfg) == 2
    assert all(w["command"] in cmd_ids for w in writers_cfg)
    writer_exts = {ext for w in writers_cfg for ext in w["filename_extensions"]}
    assert {".ome.tif", ".ome.zarr"} <= writer_exts


@pytest.mark.parametrize(
    "dtype, ids",
    [
        (np.int64, [0, 2**32]),
        (np.int64, [-(2**31) - 1, 0]),
        (np.int64, [-1, 2**31]),
        (np.uint64, [0, 2**32]),
        (np.uint64, [1, 2**64 - 1]),
    ],
)
def test_napari_ome_tiff_rejects_unrepresentable_label_ids(tmp_path, dtype, ids):
    path = tmp_path / "labels.ome.tiff"
    labels = np.array([ids], dtype=dtype)
    with pytest.raises(ValueError, match=r"OME-Zarr.*save_ome_zarr_labels"):
        napari_npe2.write_multiple(path, [(labels, {}, "labels")])
    assert not path.exists()


@pytest.mark.parametrize(("labels", "metadata", "error"), [
    (np.array([[0, 2**32]], dtype=np.uint64), {}, "32-bit OME-TIFF"),
    (np.zeros((2, 3), dtype=np.uint16), {"scale": (1, 0)}, "Label scale"),
    (np.zeros((2, 3), dtype=np.uint16), {"metadata": {"unit": 3}}, "unit"),
    (np.zeros((0, 3), dtype=np.int32), {}, "nonempty"),
])
def test_napari_invalid_tiff_labels_preserve_existing_image(tmp_path, labels, metadata, error):
    path = tmp_path / "existing.ome.tif"
    tifffile.imwrite(path, np.full((3, 4), 42, dtype=np.uint8), ome=True, photometric="minisblack")
    before = path.read_bytes()
    with pytest.raises(ValueError, match=error):
        napari_npe2.write_multiple(path, [
            (np.zeros((3, 4), dtype=np.uint8), {}, "image"),
            (labels, metadata, "labels"),
        ])
    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]


def test_napari_empty_second_image_preserves_both_tiffs(tmp_path):
    for name, value in (("A", 17), ("B", 42)):
        tifffile.imwrite(
            tmp_path / f"probe_{name}.ome.tif", np.full((4, 5), value, dtype=np.uint8),
            ome=True, photometric="minisblack",
        )
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    with pytest.raises(ValueError):
        napari_npe2.write_multiple(tmp_path / "probe.ome.tif", [
            (np.zeros((4, 5), dtype=np.uint8), {"name": "A"}, "image"),
            (np.zeros((0, 3), dtype=np.uint8), {"name": "B"}, "image"),
        ])
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before


@pytest.mark.parametrize("extension", [".ome.tif", ".ome.zarr"])
def test_napari_empty_image_creates_no_outputs(tmp_path, extension):
    path = tmp_path / f"probe{extension}"
    empty = np.zeros((2, 3, 0), dtype=np.uint8)
    with pytest.raises(ValueError, match="nonempty"):
        napari_npe2.write_single_image(path, empty, {})
    with pytest.raises(ValueError, match="nonempty"):
        napari_npe2.write_multiple(path, [
            (np.zeros((4, 5), dtype=np.uint8), {"name": "A"}, "image"),
            (empty, {"name": "B"}, "image"),
        ])
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("extension", [".ome.tif", ".ome.zarr"])
@pytest.mark.parametrize("invalid", [np.zeros((2, 3), dtype=np.float32), np.zeros(3, dtype=np.uint8)])
def test_napari_invalid_last_layer_creates_no_outputs(tmp_path, extension, invalid):
    with pytest.raises(ValueError):
        napari_npe2.write_multiple(tmp_path / f"pair{extension}", [
            (np.zeros((2, 3), dtype=np.uint8), {}, "image"),
            (np.ones((2, 3), dtype=np.uint8), {"name": "first"}, "labels"),
            (invalid, {"name": "last"}, "labels"),
        ])
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("extension", [".ome.tif", ".ome.zarr"])
def test_napari_invalid_later_destination_leaves_first_image_unwritten(tmp_path, extension):
    blocked = tmp_path / f"pair_second{extension}"
    blocked.mkdir()
    (blocked / "notes.txt").write_bytes(b"keep")
    with pytest.raises(ValueError):
        napari_npe2.write_multiple(tmp_path / f"pair{extension}", [
            (np.ones((2, 3), dtype=np.uint8), {"name": "first"}, "image"),
            (np.ones((4, 5), dtype=np.uint8), {"name": "second"}, "image"),
        ])
    assert list(tmp_path.iterdir()) == [blocked]
    assert (blocked / "notes.txt").read_bytes() == b"keep"


def test_napari_tiff_labels_cannot_overwrite_an_image_with_the_same_sanitized_name(tmp_path):
    cells = np.arange(12, dtype=np.uint16).reshape(3, 4)
    other = np.full((5, 6), 42, dtype=np.uint8)
    labels = np.array([[2147483648, 2147483649]], dtype=np.uint32)
    outputs = napari_npe2.write_multiple(tmp_path / "foo.ome.tif", [
        (cells, {"name": "Cell 1"}, "image"),
        (other, {"name": "other"}, "image"),
        (labels, {"name": "Cell_1"}, "labels"),
    ])
    assert [pathlib.Path(p).name for p in outputs] == [
        "foo_Cell_1.ome.tif", "foo_other.ome.tif", "foo_Cell_1_2.ome.tif",
    ]
    for path, expected in zip(outputs, (cells, other, labels), strict=True):
        assert pathlib.Path(path).is_file()
        restored = tifffile.imread(path)
        assert restored.dtype == expected.dtype
        np.testing.assert_array_equal(restored, expected)


@pytest.mark.parametrize("extension", [".ome.tiff", ".ome.zarr"])
def test_napari_image_sidecars_reserve_case_insensitive_names(tmp_path, extension):
    arrays = [np.full((i, 5), i, dtype=np.uint8) for i in (2, 3, 4)]
    outputs = napari_npe2.write_multiple(tmp_path / f"pair{extension}", [
        (arrays[0], {"name": "Cell 1"}, "image"),
        (arrays[1], {"name": "Cell_1_2"}, "image"),
        (arrays[2], {"name": "cell_1"}, "image"),
    ])
    assert [pathlib.Path(p).name for p in outputs] == [
        f"pair_Cell_1{extension}", f"pair_Cell_1_2{extension}", f"pair_cell_1_3{extension}",
    ]
    for path, expected in zip(outputs, arrays, strict=True):
        np.testing.assert_array_equal(api.to_numpy(api.open_image(path)), expected)


def test_napari_zarr_label_groups_reserve_case_insensitive_names(tmp_path):
    path = tmp_path / "pair.ome.zarr"
    first = np.array([[2**32]], dtype=np.uint64)
    second = np.array([[2**32 + 1]], dtype=np.uint64)
    assert napari_npe2.write_multiple(path, [
        (first, {"name": "Cell 1"}, "labels"),
        (second, {"name": "cell_1"}, "labels"),
    ]) == [str(path)]
    for name, expected in (("Cell_1", first), ("cell_1_2", second)):
        restored, _ = api.open_ome_zarr_labels(path, name=name)
        np.testing.assert_array_equal(restored, expected)


def test_napari_split_zarr_images_report_the_separate_label_store_once(tmp_path):
    path = tmp_path / "pair.ome.zarr"
    labels = np.array([[0, 2**32]], dtype=np.uint64)
    outputs = napari_npe2.write_multiple(path, [
        (np.ones((2, 3), dtype=np.uint8), {"name": "cells"}, "image"),
        (np.ones((4, 5), dtype=np.uint8), {"name": "other"}, "image"),
        (labels, {"name": "cells"}, "labels"),
        (labels, {"name": "other"}, "labels"),
    ])
    assert [pathlib.Path(p).name for p in outputs] == [
        "pair_cells.ome.zarr", "pair_other.ome.zarr", "pair.ome.zarr",
    ]
    for name in ("cells", "other"):
        restored, _ = api.open_ome_zarr_labels(path, name=name)
        np.testing.assert_array_equal(restored, labels)


def test_napari_ome_tiff_label_sidecars_preserve_ids_and_spatial_scale(tmp_path):
    path = tmp_path / "pair.ome.tif"
    labels = np.array([[[2147483648, 2147483649]], [[1, 0]]], dtype=np.uint32)
    signed = np.array([[-10, 2147483647]], dtype=np.int32)
    cells = {"name": "cells", "scale": (2, 0.5, 0.25), "metadata": {"unit": "um"}}
    outputs = napari_npe2.write_multiple(
        path,
        [
            (np.zeros((1, 2), dtype=np.uint8), {}, "image"),
            (labels, cells, "labels"),
            (signed, {"name": "edges", "scale": iter((5, 3)), "unit": "nm"}, "labels"),
        ],
    )
    assert outputs == [
        str(path), str(tmp_path / "pair_cells.ome.tif"), str(tmp_path / "pair_edges.ome.tif")
    ]
    for target, expected, sizes, unit in (
        (outputs[1], labels, {"X": 0.25, "Y": 0.5, "Z": 2}, "µm"),
        (outputs[2], signed, {"X": 3, "Y": 5}, "nm"),
    ):
        with tifffile.TiffFile(target) as tif:
            assert tif.is_ome
            pixels = ET.fromstring(tif.ome_metadata).find(".//{*}Pixels")
            assert pixels is not None
            assert pixels.get("Type") == expected.dtype.name
            for axis, step in sizes.items():
                assert float(pixels.attrib[f"PhysicalSize{axis}"]) == step
                assert pixels.get(f"PhysicalSize{axis}Unit") == unit
            np.testing.assert_array_equal(tif.asarray(), expected)


def test_ome_tiff_labels_keep_channel_scale_separate_from_z(tmp_path):
    labels = np.arange(24, dtype=np.uint16).reshape(2, 3, 4)
    path = writers.save_ome_tiff_labels(
        labels, tmp_path / "channels.ome.tif", compression="deflate",
        metadata={"axes": "CYX", "scale": (1, 0.5, 0.25), "unit": "µm", "pixel_depth": 2},
    )
    with tifffile.TiffFile(path) as tif:
        pixels = ET.fromstring(tif.ome_metadata).find(".//{*}Pixels")
        assert pixels is not None
        assert pixels.get("SizeC") == "2"
        assert pixels.get("SizeZ") == "1"
        assert float(pixels.attrib["PhysicalSizeZ"]) == 2
        np.testing.assert_array_equal(tif.asarray(), labels)


def test_napari_npe2_get_reader_dispatch_and_live_roundtrips(tmp_path: pathlib.Path) -> None:
    # Dispatch checks across all 10 supported extensions + rejections
    for ext in napari_npe2.SUPPORTED_READER_EXTENSIONS:
        assert callable(napari_npe2.get_reader(f"sample{ext}")), ext
    assert callable(napari_npe2.get_reader(["a.ome.tif", "b.nd2"]))
    assert napari_npe2.get_reader("notes.txt") is None
    assert napari_npe2.get_reader(["a.ome.tif", "notes.txt"]) is None
    assert napari_npe2.get_reader([]) is None
    assert napari_npe2.get_reader(str(tmp_path)) is None

    # 1. Single image round-trip: OME-TIFF
    img_arr = np.arange(48, dtype=np.uint16).reshape(6, 8)
    meta = {
        "name": "dapi_fov",
        "scale": (0.5, 0.25),
        "metadata": {"unit": "um"},
    }
    tif_out = tmp_path / "out.ome.tif"
    written_tif = napari_npe2.write_single_image(tif_out, img_arr, meta)
    assert written_tif == [str(tif_out)]
    assert tif_out.is_file()

    reader_tif = napari_npe2.get_reader(tif_out)
    assert callable(reader_tif)
    tif_layers = reader_tif(tif_out)
    assert len(tif_layers) == 1
    r_data, r_meta, r_type = tif_layers[0]
    assert r_type == "image"
    assert np.array_equal(r_data, img_arr)
    assert r_meta["scale"] == pytest.approx((0.5, 0.25))

    # 2. Single image round-trip: OME-Zarr
    zarr_out = tmp_path / "out.ome.zarr"
    written_zarr = napari_npe2.write_single_image(zarr_out, img_arr, meta)
    assert written_zarr == [str(zarr_out)]
    assert zarr_out.is_dir()

    reader_zarr = napari_npe2.get_reader(zarr_out)
    assert callable(reader_zarr)
    zarr_layers = reader_zarr(zarr_out)
    assert len(zarr_layers) == 1
    assert zarr_layers[0][2] == "image"
    assert np.array_equal(zarr_layers[0][0], img_arr)
    assert zarr_layers[0][1]["scale"] == pytest.approx((0.5, 0.25))

    # 3. Multi-layer round-trip (image + labels) into OME-Zarr -> get_reader loads BOTH!
    lbl_arr = np.zeros((6, 8), dtype=np.uint16)
    lbl_arr[1:4, 2:6] = 3
    multi_zarr = tmp_path / "multi.ome.zarr"
    written_multi = napari_npe2.write_multiple(
        multi_zarr,
        [
            (img_arr, meta, "image"),
            (lbl_arr, {"name": "nuclei"}, "labels"),
        ],
    )
    assert written_multi == [str(multi_zarr)]
    multi_layers = napari_npe2.get_reader(multi_zarr)(multi_zarr)  # type: ignore[misc]
    assert len(multi_layers) == 2
    assert multi_layers[0][2] == "image"
    assert np.array_equal(multi_layers[0][0], img_arr)
    assert multi_layers[1][2] == "labels"
    assert multi_layers[1][1]["name"] == "nuclei"
    assert np.array_equal(multi_layers[1][0], lbl_arr)

    # 4. Multi-channel merge in write_multiple -> OME-TIFF
    ch1 = np.full((6, 8), 10, dtype=np.uint8)
    ch2 = np.full((6, 8), 200, dtype=np.uint8)
    merged_tif = tmp_path / "merged.ome.tif"
    written_merged = napari_npe2.write_multiple(
        merged_tif,
        [
            (ch1, {"name": "DAPI", "scale": (0.5, 0.5)}, "image"),
            (ch2, {"name": "GFP", "scale": (0.5, 0.5)}, "image"),
        ],
    )
    assert written_merged == [str(merged_tif)]
    merged_layers = napari_npe2.get_reader(merged_tif)(merged_tif)  # type: ignore[misc]
    assert len(merged_layers) == 1
    assert merged_layers[0][0].shape == (2, 6, 8)
    assert np.array_equal(merged_layers[0][0][0], ch1)
    assert np.array_equal(merged_layers[0][0][1], ch2)

    # 5. Image + labels in write_multiple -> OME-TIFF writes main + sidecar
    pair_tif = tmp_path / "pair.ome.tif"
    written_pair = napari_npe2.write_multiple(
        pair_tif,
        [
            (img_arr, meta, "image"),
            (lbl_arr, {"name": "seg"}, "labels"),
        ],
    )
    assert len(written_pair) == 2
    assert all(pathlib.Path(p).is_file() for p in written_pair)

    # 6. Validation errors
    with pytest.raises(ValueError, match="Unsupported"):
        napari_npe2.write_single_image(tmp_path / "bad.png", img_arr, meta)
    with pytest.raises(ValueError, match="at least one"):
        napari_npe2.write_multiple(tmp_path / "empty.ome.tif", [])
    with pytest.raises(ValueError, match="Unsupported layer_type"):
        napari_npe2.write_multiple(tmp_path / "bad.ome.tif", [(img_arr, {}, "tracks")])
