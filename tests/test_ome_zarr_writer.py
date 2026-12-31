"""Tests for cleanroom Layer-B OME-NGFF / `.ome.zarr` writer (`pyfiji.ext.zarr_writer` & `pyfiji.api.save_ome_zarr`)."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys
import types
from contextlib import closing
from typing import Any

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import readers, zarr_writer
from pyfiji.ij1 import composite_image, opener
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.lut import inverting


# ---------------------------------------------------------------------------
# Faithful filesystem Zarr v2 / v3 test backend (writes .zgroup/.zattrs + .npy)
# ---------------------------------------------------------------------------
class _FsAttrs(dict):
    """Dict subclass persisting `.zattrs` JSON on every key assignment."""

    def __init__(self, attrs_path: pathlib.Path) -> None:
        super().__init__()
        self._attrs_path = attrs_path
        if attrs_path.is_file():
            self.update(json.loads(attrs_path.read_text(encoding="utf-8")))

    def __setitem__(self, key: str, value: Any) -> None:
        super().__setitem__(key, value)
        self._flush()

    def update(self, *args: Any, **kwargs: Any) -> None:
        super().update(*args, **kwargs)
        self._flush()

    def _flush(self) -> None:
        self._attrs_path.parent.mkdir(parents=True, exist_ok=True)
        self._attrs_path.write_text(json.dumps(dict(self), indent=2), encoding="utf-8")


class _FsZarrArray:
    """NumPy `.npy`-backed Zarr array supporting slice assignment and array coercion."""

    def __init__(self, npy_path: pathlib.Path, arr: np.ndarray, chunks: Any = None) -> None:
        self._npy_path = npy_path
        self._arr = arr
        self.chunks = chunks
        self._save()

    @property
    def shape(self) -> tuple[int, ...]:
        return self._arr.shape

    @property
    def dtype(self) -> np.dtype:
        return self._arr.dtype

    def _save(self) -> None:
        self._npy_path.parent.mkdir(parents=True, exist_ok=True)
        np.save(str(self._npy_path), self._arr, allow_pickle=False)

    def __setitem__(self, key: Any, value: Any) -> None:
        self._arr[key] = value
        self._save()

    def __getitem__(self, key: Any) -> Any:
        return self._arr[key]

    def __array__(self, dtype: Any = None) -> np.ndarray:
        loaded = np.load(str(self._npy_path), allow_pickle=False)
        return loaded if dtype is None else loaded.astype(dtype)


class _FsZarrGroup:
    """Filesystem Zarr group supporting v2 (`create_dataset`) or v3 (`create_array`) APIs."""

    def __init__(self, root: pathlib.Path, *, mode: str = "r", v3_api: bool = False) -> None:
        self._root = root
        self._v3_api = v3_api
        if mode == "w-":
            if root.exists():
                raise FileExistsError(f"Store already exists: {root}")
        if mode in ("w", "w-"):
            root.mkdir(parents=True, exist_ok=True)
            (root / ".zgroup").write_text(json.dumps({"zarr_format": 2}), encoding="utf-8")
        elif not root.exists():
            raise FileNotFoundError(f"Store not found: {root}")
        self.attrs = _FsAttrs(root / ".zattrs")

    def _make_array(
        self,
        name: str,
        *,
        data: np.ndarray | None = None,
        shape: tuple[int, ...] | None = None,
        dtype: Any = None,
        chunks: Any = None,
        overwrite: bool = False,
    ) -> _FsZarrArray:
        npy_path = self._root / f"{name}.npy"
        if npy_path.exists() and not overwrite:
            raise FileExistsError(f"Array {name!r} exists")
        if data is not None:
            arr = np.array(data, copy=True)
        else:
            assert shape is not None and dtype is not None
            arr = np.zeros(shape, dtype=dtype)
        return _FsZarrArray(npy_path, arr, chunks=chunks)

    def __getitem__(self, key: str) -> _FsZarrArray:
        npy_path = self._root / f"{key}.npy"
        if not npy_path.is_file():
            raise KeyError(key)
        loaded = np.load(str(npy_path), allow_pickle=False)
        return _FsZarrArray(npy_path, loaded)

    def keys(self) -> list[str]:
        return sorted(p.stem for p in self._root.glob("*.npy"))


class _FsZarrV2Group(_FsZarrGroup):
    def create_dataset(
        self,
        name: str,
        data: np.ndarray | None = None,
        shape: tuple[int, ...] | None = None,
        dtype: Any = None,
        chunks: Any = None,
        overwrite: bool = False,
    ) -> _FsZarrArray:
        return self._make_array(
            name, data=data, shape=shape, dtype=dtype, chunks=chunks, overwrite=overwrite
        )


class _FsZarrV3Group(_FsZarrGroup):
    def create_array(
        self,
        name: str,
        *,
        data: np.ndarray | None = None,
        shape: tuple[int, ...] | None = None,
        dtype: Any = None,
        chunks: Any = None,
        overwrite: bool = False,
    ) -> _FsZarrArray:
        return self._make_array(
            name, data=data, shape=shape, dtype=dtype, chunks=chunks, overwrite=overwrite
        )


def _install_fs_zarr_mock(
    monkeypatch: pytest.MonkeyPatch,
    *,
    v3_api: bool = False,
) -> dict[str, Any]:
    """Install a filesystem-backed mock `zarr` module (v2 or v3) into `sys.modules`."""
    calls: dict[str, Any] = {"open_group_kwargs": []}
    mod = types.ModuleType("zarr")

    if v3_api:
        def open_group(path: str, mode: str = "r", zarr_format: int | None = None) -> _FsZarrGroup:
            calls["open_group_kwargs"].append({"mode": mode, "zarr_format": zarr_format})
            return _FsZarrV3Group(pathlib.Path(path), mode=mode, v3_api=True)
    else:
        def open_group(path: str, mode: str = "r") -> _FsZarrGroup:
            calls["open_group_kwargs"].append({"mode": mode})
            return _FsZarrV2Group(pathlib.Path(path), mode=mode, v3_api=False)

    def open_any(path: str, mode: str = "r") -> _FsZarrGroup:
        return _FsZarrV2Group(pathlib.Path(path), mode=mode)

    mod.open_group = open_group  # type: ignore[attr-defined]
    mod.open = open_any  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zarr", mod)
    return calls


# ---------------------------------------------------------------------------
# 1. Pure-Python `build_ome_ngff_metadata` tests (zero zarr dependency)
# ---------------------------------------------------------------------------
def test_build_metadata_2d_and_unit_normalization() -> None:
    arr = np.arange(16, dtype=np.uint16).reshape(4, 4)
    cal = Calibration()
    cal.pixel_width = 0.325
    cal.pixel_height = 0.65
    cal.set_unit("µm")
    imp = api.from_numpy(arr, title="plane_um", calibration=cal)
    imp.set_display_range(2.0, 14.0)

    ms, omero = zarr_writer.build_ome_ngff_metadata(imp)
    assert ms["version"] == "0.4"
    assert ms["name"] == "plane_um"
    assert ms["axes"] == [
        {"name": "y", "type": "space", "unit": "micrometer"},
        {"name": "x", "type": "space", "unit": "micrometer"},
    ]
    assert ms["datasets"] == [
        {
            "path": "0",
            "coordinateTransformations": [{"type": "scale", "scale": [0.65, 0.325]}],
        }
    ]
    assert omero["name"] == "plane_um"
    assert omero["version"] == "0.4"
    assert len(omero["channels"]) == 1
    ch = omero["channels"][0]
    assert ch["label"] == "Channel 1"
    assert ch["color"] == "FFFFFF"
    assert ch["active"] is True
    assert ch["inverted"] is False
    assert ch["window"] == {"min": 0.0, "max": 65535.0, "start": 2.0, "end": 14.0}

    # Verify nm and sec -> nanometer and second, plus default pixel unit.
    cal_nm = Calibration()
    cal_nm.pixel_width = 50.0
    cal_nm.pixel_height = 50.0
    cal_nm.frame_interval = 10.0
    cal_nm.set_unit("nm")
    cal_nm.set_time_unit("sec")
    imp_t = api.from_numpy(np.zeros((3, 8, 8), dtype=np.uint8), title="t_nm", calibration=cal_nm)
    imp_t.set_dimensions(1, 1, 3)
    ms_t, _ = zarr_writer.build_ome_ngff_metadata(imp_t)
    assert ms_t["axes"] == [
        {"name": "t", "type": "time", "unit": "second"},
        {"name": "y", "type": "space", "unit": "nanometer"},
        {"name": "x", "type": "space", "unit": "nanometer"},
    ]
    assert ms_t["datasets"][0]["coordinateTransformations"][0]["scale"] == [10.0, 50.0, 50.0]

    imp_px = api.from_numpy(np.zeros((8, 8), dtype=np.uint8), title="uncal")
    ms_px, _ = zarr_writer.build_ome_ngff_metadata(imp_px)
    assert ms_px["axes"][0]["unit"] == "pixel"
    assert ms_px["axes"][1]["unit"] == "pixel"


@pytest.mark.parametrize("zarr_format", [2, 3])
@pytest.mark.parametrize("volume", [False, True])
def test_ngff_spatial_origin_at_each_resolution(
    tmp_path: pathlib.Path, zarr_format: int, volume: bool
) -> None:
    shape = (3, 8, 10) if volume else (8, 10)
    imp = api.from_numpy(np.zeros(shape, dtype=np.uint16))
    origin = (10, -3, 1.5) if volume else (10, -3)
    api.set_calibration(imp, pixel_width=0.5, pixel_height=0.25, pixel_depth=2, unit="um", origin=origin)
    ms, _ = zarr_writer.build_ome_ngff_metadata(imp, levels=2, zarr_format=zarr_format)
    path = tmp_path / "offset.ome.zarr"
    api.save_ome_zarr(imp, path, levels=2, zarr_format=zarr_format)
    for level, dataset in enumerate(ms["datasets"]):
        factor = 2**level
        assert dataset["coordinateTransformations"] == [
            {"type": "scale", "scale": ([2] if volume else []) + [0.25 * factor, 0.5 * factor]},
            {"type": "translation", "translation": ([-3] if volume else []) + [0.75, -5]},
        ]
        for virtual in (False, True):
            with closing(api.open_image(path, virtual=virtual, level=level)) as reopened:
                cal = reopened.calibration
                assert cal.unit == "µm"
                assert (cal.x_origin, cal.y_origin) == pytest.approx((10 / factor, -3 / factor))
                for i in (0, 2):
                    assert cal.get_x(i) == pytest.approx(imp.calibration.get_x(i * factor))
                    assert cal.get_y(i) == pytest.approx(imp.calibration.get_y(i * factor))
                    if volume:
                        assert cal.get_z(i) == pytest.approx(imp.calibration.get_z(i))

    api.set_calibration(imp, origin=(0, 0, 0))
    ms, _ = zarr_writer.build_ome_ngff_metadata(imp, levels=2, zarr_format=zarr_format)
    for dataset in ms["datasets"]:
        assert [tr["type"] for tr in dataset["coordinateTransformations"]] == ["scale"]


def test_single_section_with_only_z_offset_keeps_its_spatial_axis(tmp_path: pathlib.Path) -> None:
    raw = np.arange(40, dtype=np.uint16).reshape(5, 8)
    imp = api.from_numpy(raw)
    api.set_calibration(imp, pixel_depth=1.5, unit="um", origin=(0, 0, -4))
    ms, _ = zarr_writer.build_ome_ngff_metadata(imp)
    assert [ax["name"] for ax in ms["axes"]] == ["z", "y", "x"]
    assert ms["datasets"][0]["coordinateTransformations"] == [
        {"type": "scale", "scale": [1.5, 1, 1]},
        {"type": "translation", "translation": [6, 0, 0]},
    ]
    path = tmp_path / "section.ome.zarr"
    api.save_ome_zarr(imp, path)
    for virtual in (False, True):
        with closing(api.open_image(path, virtual=virtual)) as reopened:
            assert reopened.calibration.get_z(0) == 6
            np.testing.assert_array_equal(reopened.planes.plane(0, 0, 0), raw)


def test_external_ngff_transforms_compose_in_axis_order(tmp_path: pathlib.Path) -> None:
    # Handwritten NGFF v0.4 store with one implicit fill chunk, independent of the writer.
    path = tmp_path / "external.ome.zarr"
    (path / "0").mkdir(parents=True)
    (path / ".zgroup").write_text('{"zarr_format": 2}', encoding="utf-8")
    shape = [2, 2, 3, 4, 5]
    array = dict(zarr_format=2, shape=shape, chunks=shape, dtype="<u2", order="C",
                 compressor=None, filters=None, fill_value=0)
    (path / "0" / ".zarray").write_text(json.dumps(array), encoding="utf-8")
    ms = {
        "version": "0.4",
        "axes": ["t", "c", "z", "y", "x"],
        "datasets": [{
            "path": "0",
            "coordinateTransformations": [
                {"type": "scale", "scale": [2, 1, 4, 0.25, 0.5]},
                {"type": "translation", "translation": [55, 0, 2, -3, 4]},
            ],
        }],
        "coordinateTransformations": [
            {"type": "scale", "scale": [1, 1, 2, 1, 1]},
            {"type": "translation", "translation": [0, 0, -1, 0, 1]},
        ],
    }
    attrs = {"multiscales": [ms]}
    (path / ".zattrs").write_text(json.dumps(attrs), encoding="utf-8")
    assert len(readers._extract_ngff_metadata(attrs)) == 10
    for virtual in (False, True):
        with closing(api.open_image(path, virtual=virtual)) as imp:
            cal = imp.calibration
            assert cal.frame_interval == 2
            assert (cal.get_x(0), cal.get_y(0), cal.get_z(0)) == pytest.approx((5, -3, 3))
            assert (cal.get_x(1), cal.get_y(1), cal.get_z(1)) == pytest.approx((5.5, -2.75, 11))


def test_build_metadata_3d_z_stack_and_pyramid_scales() -> None:
    vol = np.zeros((5, 16, 20), dtype=np.float32)
    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.5
    cal.pixel_depth = 1.5
    cal.set_unit("mm")
    imp = api.from_numpy(vol, title="zstack", calibration=cal)

    ms, omero = zarr_writer.build_ome_ngff_metadata(imp, levels=3)
    assert ms["axes"] == [
        {"name": "z", "type": "space", "unit": "millimeter"},
        {"name": "y", "type": "space", "unit": "millimeter"},
        {"name": "x", "type": "space", "unit": "millimeter"},
    ]
    assert len(ms["datasets"]) == 3
    assert ms["datasets"][0] == {
        "path": "0",
        "coordinateTransformations": [{"type": "scale", "scale": [1.5, 0.5, 0.25]}],
    }
    assert ms["datasets"][1] == {
        "path": "1",
        "coordinateTransformations": [{"type": "scale", "scale": [1.5, 1.0, 0.5]}],
    }
    assert ms["datasets"][2] == {
        "path": "2",
        "coordinateTransformations": [{"type": "scale", "scale": [1.5, 2.0, 1.0]}],
    }
    assert len(omero["channels"]) == 1

    # Graceful stop when Y or X < 2: 5x7 supports 5x7 -> 2x3 -> 1x1 (3 levels), not 4.
    tiny = api.from_numpy(np.zeros((5, 7), dtype=np.uint8), title="tiny")
    ms_tiny, _ = zarr_writer.build_ome_ngff_metadata(tiny, levels=6)
    assert [d["path"] for d in ms_tiny["datasets"]] == ["0", "1", "2"]


def test_build_metadata_odd_size_pyramid_scale_preserves_2x_block_spacing() -> None:
    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.5
    cal.set_unit("mm")
    imp = api.from_numpy(np.zeros((5, 7), dtype=np.uint8), title="odd", calibration=cal)

    ms, _ = zarr_writer.build_ome_ngff_metadata(imp, levels=3)
    scales = [d["coordinateTransformations"][0]["scale"] for d in ms["datasets"]]
    # _downsample_2x_array crops odd trailing pixels and applies 2x2 block pooling, so true
    # physical voxel spacing doubles (2**lvl) at every level regardless of odd image dimensions.
    assert scales[0] == [0.5, 0.25]
    assert scales[1] == [1.0, 0.5]
    assert scales[2] == [2.0, 1.0]


def test_build_metadata_5d_tczyx_composite_luts_active_and_windows() -> None:
    cube = np.zeros((2, 4, 3, 12, 16), dtype=np.uint16)
    cube[:, :, 0] = 100
    cube[:, :, 1] = 500
    cube[:, :, 2] = 900
    cal = Calibration()
    cal.pixel_width = 0.2
    cal.pixel_height = 0.2
    cal.pixel_depth = 1.0
    cal.frame_interval = 2.5
    cal.set_unit("µm")
    cal.set_time_unit("min")

    imp = api.from_numpy(cube, title="hyper5d", calibration=cal)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    imp.luts = [
        composite_image.lut_from_color((255, 0, 0)),
        composite_image.lut_from_color((0, 255, 0)),
        composite_image.lut_from_color((0, 255, 255)),
    ]
    imp.luts[0].min, imp.luts[0].max = 10.0, 200.0
    imp.luts[1].min, imp.luts[1].max = 50.0, 800.0
    imp.luts[2].min, imp.luts[2].max = 100.0, 1200.0
    imp.active_channels = [True, False, True, False, False, False, False, False]

    ms, omero = zarr_writer.build_ome_ngff_metadata(
        imp, levels=2, channel_names=["RFP", "GFP", "Cyan"]
    )
    assert [a["name"] for a in ms["axes"]] == ["t", "c", "z", "y", "x"]
    assert ms["axes"][0] == {"name": "t", "type": "time", "unit": "minute"}
    assert ms["axes"][1] == {"name": "c", "type": "channel"}
    assert ms["datasets"][0]["coordinateTransformations"][0]["scale"] == [2.5, 1.0, 1.0, 0.2, 0.2]
    assert ms["datasets"][1]["coordinateTransformations"][0]["scale"] == [2.5, 1.0, 1.0, 0.4, 0.4]

    chs = omero["channels"]
    assert [c["label"] for c in chs] == ["RFP", "GFP", "Cyan"]
    assert [c["color"] for c in chs] == ["FF0000", "00FF00", "00FFFF"]
    assert [c["active"] for c in chs] == [True, False, True]
    assert chs[0]["window"] == {"min": 0.0, "max": 65535.0, "start": 10.0, "end": 200.0}
    assert chs[1]["window"] == {"min": 0.0, "max": 65535.0, "start": 50.0, "end": 800.0}
    assert chs[2]["window"] == {"min": 0.0, "max": 65535.0, "start": 100.0, "end": 1200.0}


def test_build_metadata_rgb_and_inverted_lut_and_validation() -> None:
    rgb = np.zeros((10, 12, 3), dtype=np.uint8)
    imp_rgb = api.from_numpy(rgb, title="rgb_img", rgb=True)
    ms_rgb, omero_rgb = zarr_writer.build_ome_ngff_metadata(imp_rgb)
    assert [a["name"] for a in ms_rgb["axes"]] == ["c", "y", "x"]
    assert [c["label"] for c in omero_rgb["channels"]] == ["Red", "Green", "Blue"]
    assert [c["color"] for c in omero_rgb["channels"]] == ["FF0000", "00FF00", "0000FF"]
    assert [c["active"] for c in omero_rgb["channels"]] == [True, True, True]

    # Inverted LUT preserves inverted=True and white color rather than 000000.
    imp_inv = ImagePlus.from_array("inv", np.zeros((4, 4), dtype=np.uint8), image_type=GRAY8, luts=[inverting()])
    _, omero_inv = zarr_writer.build_ome_ngff_metadata(imp_inv)
    assert omero_inv["channels"][0]["inverted"] is True
    assert omero_inv["channels"][0]["color"] == "FFFFFF"

    # Validation checks
    with pytest.raises(TypeError, match="ImagePlus"):
        zarr_writer.build_ome_ngff_metadata("not_an_imp")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="levels"):
        zarr_writer.build_ome_ngff_metadata(imp_rgb, levels=0)
    with pytest.raises(ValueError, match="channel_names"):
        zarr_writer.build_ome_ngff_metadata(imp_rgb, channel_names=["A", "B"])


# ---------------------------------------------------------------------------
# 2. Missing-`zarr` ImportError test
# ---------------------------------------------------------------------------
def test_missing_zarr_raises_actionable_formats_error(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # B37-7 implemented native pure-Python OME-Zarr write/read, so save_ome_zarr
    # succeeds even when optional external `zarr` is absent.
    arr = np.arange(64, dtype=np.uint8).reshape(8, 8)
    imp = api.from_numpy(arr, title="no_zarr")
    out = tmp_path / "native.ome.zarr"

    monkeypatch.setitem(sys.modules, "zarr", None)
    api.save_ome_zarr(imp, out)
    reopened = readers.open_zarr(out)
    assert np.array_equal(api.to_numpy(reopened), arr)


# ---------------------------------------------------------------------------
# 3. Full write & reload round-trips (filesystem mock & real zarr if installed)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("v3_api", [False, True])
@pytest.mark.parametrize(
    "dtype,expected_type",
    [
        (np.uint8, GRAY8),
        (np.uint16, GRAY16),
        (np.float32, GRAY32),
    ],
)
def test_save_and_reload_2d_grayscale_across_v2_and_v3(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    v3_api: bool,
    dtype: Any,
    expected_type: int,
) -> None:
    calls = _install_fs_zarr_mock(monkeypatch, v3_api=v3_api)

    if dtype == np.float32:
        arr = (np.arange(8 * 12, dtype=np.float32).reshape(8, 12) * 0.25) - 3.0
    else:
        arr = np.arange(8 * 12, dtype=dtype).reshape(8, 12)

    cal = Calibration()
    cal.pixel_width = 0.325
    cal.pixel_height = 0.325
    cal.set_unit("µm")
    imp = api.from_numpy(arr, title="plane_2d", calibration=cal)

    out = tmp_path / f"plane_{np.dtype(dtype).name}_v{'3' if v3_api else '2'}.ome.zarr"
    written = api.save_ome_zarr(imp, out, levels=2, chunks=(4, 6))
    assert written == out
    assert (out / ".zattrs").is_file()
    if v3_api:
        assert calls["open_group_kwargs"][0]["zarr_format"] == 2

    reopened = readers.open_zarr(out)
    assert reopened.image_type == expected_type
    assert (reopened.width, reopened.height) == (12, 8)
    assert np.array_equal(api.to_numpy(reopened), arr)
    assert reopened.calibration.pixel_width == pytest.approx(0.325)
    assert reopened.calibration.unit == "µm"


def test_save_and_reload_5d_hyperstack_pyramid_and_rgb(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_fs_zarr_mock(monkeypatch, v3_api=False)

    # 5D uint16 hyperstack: (T=2, Z=3, C=2, Y=16, X=24)
    cube = np.arange(2 * 3 * 2 * 16 * 24, dtype=np.uint16).reshape(2, 3, 2, 16, 24)
    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.25
    cal.pixel_depth = 1.5
    cal.frame_interval = 2.0
    cal.set_unit("µm")
    cal.set_time_unit("sec")
    imp = api.from_numpy(cube, title="hyper5d", calibration=cal)

    out = tmp_path / "hyper5d.ome.zarr"
    api.save_ome_zarr(
        imp,
        out,
        levels=3,
        chunks=(1, 1, 2, 8, 8),
        channel_names=["DAPI", "GFP"],
    )

    attrs = json.loads((out / ".zattrs").read_text(encoding="utf-8"))
    ms = attrs["multiscales"][0]
    assert [a["name"] for a in ms["axes"]] == ["t", "c", "z", "y", "x"]
    assert [d["path"] for d in ms["datasets"]] == ["0", "1", "2"]
    assert ms["datasets"][0]["coordinateTransformations"][0]["scale"] == [2.0, 1.0, 1.5, 0.25, 0.25]
    assert ms["datasets"][1]["coordinateTransformations"][0]["scale"] == [2.0, 1.0, 1.5, 0.5, 0.5]
    assert ms["datasets"][2]["coordinateTransformations"][0]["scale"] == [2.0, 1.0, 1.5, 1.0, 1.0]
    assert [c["label"] for c in attrs["omero"]["channels"]] == ["DAPI", "GFP"]

    # Verify pyramid shapes and deterministic 2x2 block-averaged values on disk.
    lvl0 = np.load(str(out / "0.npy"))
    lvl1 = np.load(str(out / "1.npy"))
    lvl2 = np.load(str(out / "2.npy"))
    assert lvl0.shape == (2, 2, 3, 16, 24)
    assert lvl1.shape == (2, 2, 3, 8, 12)
    assert lvl2.shape == (2, 2, 3, 4, 6)
    expected_000 = np.rint(lvl0[0, 0, 0, :2, :2].mean(dtype=np.float64)).astype(np.uint16)
    assert lvl1[0, 0, 0, 0, 0] == expected_000

    # Round-trip back via PyFiji's readers.open_zarr (and opener via readers.install).
    readers.install()
    reopened = opener.open_image(str(out))
    assert reopened is not None
    assert (reopened.n_frames, reopened.n_slices, reopened.n_channels) == (2, 3, 2)
    assert np.array_equal(api.to_numpy(reopened, hyperstack=True), cube)
    assert reopened.calibration.pixel_width == pytest.approx(0.25)
    assert reopened.calibration.pixel_depth == pytest.approx(1.5)
    assert reopened.calibration.unit == "µm"
    assert reopened.get_prop("OME.ChannelNames") == "DAPI\nGFP"

    # RGB round-trip as 3-channel CYX uint8
    rgb = np.zeros((10, 14, 3), dtype=np.uint8)
    rgb[..., 0] = 40
    rgb[..., 1] = 120
    rgb[..., 2] = 220
    imp_rgb = api.from_numpy(rgb, title="rgb_cell", rgb=True)
    rgb_out = tmp_path / "rgb_cell.ome.zarr"
    api.save_ome_zarr(imp_rgb, rgb_out, levels=2)

    rgb_attrs = json.loads((rgb_out / ".zattrs").read_text(encoding="utf-8"))
    assert [a["name"] for a in rgb_attrs["multiscales"][0]["axes"]] == ["c", "y", "x"]
    assert [c["color"] for c in rgb_attrs["omero"]["channels"]] == ["FF0000", "00FF00", "0000FF"]
    rgb_lvl0 = np.load(str(rgb_out / "0.npy"))
    rgb_lvl1 = np.load(str(rgb_out / "1.npy"))
    assert rgb_lvl0.shape == (3, 10, 14) and rgb_lvl0.dtype == np.uint8
    assert rgb_lvl1.shape == (3, 5, 7) and rgb_lvl1.dtype == np.uint8
    reopened_rgb = readers.open_zarr(rgb_out)
    assert (reopened_rgb.n_channels, reopened_rgb.height, reopened_rgb.width) == (3, 10, 14)
    assert np.array_equal(api.to_numpy(reopened_rgb), np.moveaxis(rgb, -1, 0))


def test_virtual_image_plus_streaming_and_overwrite_guard(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_fs_zarr_mock(monkeypatch, v3_api=False)

    # Create an OME-TIFF first, then open it lazily as a VirtualImagePlus and stream to .ome.zarr.
    cube = np.arange(2 * 2 * 2 * 8 * 10, dtype=np.uint16).reshape(2, 2, 2, 8, 10)
    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.pixel_depth = 2.0
    cal.set_unit("µm")
    imp = api.from_numpy(cube, title="virt_src", calibration=cal)
    tiff_path = tmp_path / "virt_src.ome.tif"
    api.save_ome_tiff(imp, tiff_path, channel_names=["Ch1", "Ch2"])

    zarr_out = tmp_path / "from_virtual.ome.zarr"
    with api.open_image(tiff_path, virtual=True) as virt:
        assert virt.is_virtual() is True
        api.save_ome_zarr(virt, zarr_out, levels=2, chunks=(1, 1, 1, 4, 4))

    reopened = readers.open_zarr(zarr_out)
    assert (reopened.n_frames, reopened.n_slices, reopened.n_channels) == (2, 2, 2)
    assert np.array_equal(api.to_numpy(reopened, hyperstack=True), cube)
    assert reopened.get_prop("OME.ChannelNames") == "Ch1\nCh2"
    assert reopened.calibration.pixel_width == pytest.approx(0.5)
    assert reopened.calibration.pixel_depth == pytest.approx(2.0)

    lvl1 = np.load(str(zarr_out / "1.npy"))
    assert lvl1.shape == (2, 2, 2, 4, 5)
    expected = np.rint(cube[1, 1, 1, :2, :2].mean(dtype=np.float64)).astype(np.uint16)
    assert lvl1[1, 1, 1, 0, 0] == expected

    # overwrite=False raises FileExistsError when store already exists; overwrite=True succeeds.
    with pytest.raises(FileExistsError, match="overwrite=False"):
        api.save_ome_zarr(imp, zarr_out, overwrite=False)
    api.save_ome_zarr(imp, zarr_out, overwrite=True)

    # Mismatched chunks dimensionality raises ValueError.
    with pytest.raises(ValueError, match="chunks has 2 dimensions"):
        api.save_ome_zarr(imp, tmp_path / "bad_chunks.ome.zarr", chunks=(4, 4))


def test_real_zarr_round_trip_when_installed(tmp_path: pathlib.Path) -> None:
    if importlib.util.find_spec("zarr") is None:
        pytest.skip("optional `zarr` package is not installed in this environment")

    cube = np.arange(1 * 2 * 2 * 8 * 8, dtype=np.uint16).reshape(1, 2, 2, 8, 8)
    cal = Calibration()
    cal.pixel_width = 0.4
    cal.pixel_height = 0.4
    cal.pixel_depth = 1.2
    cal.set_unit("µm")
    imp = api.from_numpy(cube, title="real_zarr", calibration=cal)
    out = tmp_path / "real_zarr.ome.zarr"

    api.save_ome_zarr(imp, out, levels=2, channel_names=["C1", "C2"])
    reopened = readers.open_zarr(out)
    assert np.array_equal(api.to_numpy(reopened, hyperstack=True), cube)
    assert reopened.calibration.pixel_width == pytest.approx(0.4)
    assert reopened.calibration.pixel_depth == pytest.approx(1.2)
    assert reopened.get_prop("OME.ChannelNames") == "C1\nC2"


# ---------------------------------------------------------------------------
# 4. Streaming discipline, v3 `dimension_names` and staged replacement
# ---------------------------------------------------------------------------
def _siblings_left_behind(parent: pathlib.Path) -> list[str]:
    return sorted(
        p.name
        for p in parent.iterdir()
        if p.name.startswith((zarr_writer._STAGING_PREFIX, zarr_writer._BACKUP_PREFIX))
    )


def _make_virtual_source(tmp_path: pathlib.Path, cube: np.ndarray) -> pathlib.Path:
    imp = api.from_numpy(cube, title="virt_src")
    tiff_path = tmp_path / "virt_src.ome.tif"
    api.save_ome_tiff(imp, tiff_path)
    return tiff_path


def _existing_store(out: pathlib.Path, marker: str = ".zgroup") -> None:
    out.mkdir()
    metadata = {"zarr_format": 3, "node_type": "group"} if marker == "zarr.json" else {"zarr_format": 2}
    (out / marker).write_text(json.dumps(metadata), encoding="utf-8")
    (out / "sentinel.txt").write_text("previous", encoding="utf-8")


def test_virtual_plane_000_is_read_exactly_once(tmp_path: pathlib.Path) -> None:
    cube = np.arange(2 * 2 * 2 * 8 * 10, dtype=np.uint16).reshape(2, 2, 2, 8, 10)
    tiff_path = _make_virtual_source(tmp_path, cube)

    with api.open_image(tiff_path, virtual=True) as virt:
        reads: list[tuple[int, int, int]] = []
        original = virt.planes.plane

        def counting_plane(t: int, z: int, c: int) -> np.ndarray:
            reads.append((t, z, c))
            return original(t, z, c)

        virt.planes.plane = counting_plane  # type: ignore[method-assign]
        zarr_writer.save_ome_zarr(virt, tmp_path / "once.ome.zarr", pyramid_levels=2, zarr_format=3)

    assert reads.count((0, 0, 0)) == 1
    assert len(reads) == 2 * 2 * 2


def test_streaming_fallback_is_narrowed_to_unsupported_api(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cube = np.arange(2 * 8 * 10, dtype=np.uint8).reshape(2, 1, 1, 8, 10)
    tiff_path = _make_virtual_source(tmp_path, cube)
    out = tmp_path / "keep.ome.zarr"
    _existing_store(out)

    real_create = zarr_writer._create_zarr_array

    def exploding_create(*args: Any, **kwargs: Any) -> Any:
        raise ValueError("backend rejected the array")

    monkeypatch.setattr(zarr_writer, "_create_zarr_array", exploding_create)
    with api.open_image(tiff_path, virtual=True) as virt:
        with pytest.raises(ValueError, match="backend rejected"):
            zarr_writer.save_ome_zarr(virt, out, zarr_format=3)

    assert (out / "sentinel.txt").read_text(encoding="utf-8") == "previous"
    assert _siblings_left_behind(tmp_path) == []

    # An unsupported-API TypeError still falls back to full materialization (mock without create_*).
    calls: list[str] = []

    def flaky_create(root: Any, name: str, **kwargs: Any) -> Any:
        if "data" not in kwargs:
            calls.append(name)
            raise TypeError("create_array() got an unexpected keyword")
        return real_create(root, name, **kwargs)

    monkeypatch.setattr(zarr_writer, "_create_zarr_array", flaky_create)
    with api.open_image(tiff_path, virtual=True) as virt:
        zarr_writer.save_ome_zarr(virt, tmp_path / "fallback.ome.zarr", zarr_format=3)
    assert calls == ["0"]
    reopened = readers.open_zarr(tmp_path / "fallback.ome.zarr")
    assert np.array_equal(api.to_numpy(reopened, hyperstack=True), cube)


@pytest.mark.parametrize("pure", [True, False])
def test_injected_write_failure_leaves_existing_directory_intact(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    pure: bool,
) -> None:
    if pure:
        monkeypatch.setitem(sys.modules, "zarr", None)
    else:
        _install_fs_zarr_mock(monkeypatch, v3_api=False)
    out = tmp_path / "dest.ome.zarr"
    _existing_store(out)

    imp = api.from_numpy(np.arange(8 * 12, dtype=np.uint8).reshape(8, 12), title="boom")

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(zarr_writer, "_downsample_2x_array", boom)
    with pytest.raises(RuntimeError, match="disk on fire"):
        api.save_ome_zarr(imp, out, levels=2)

    assert (out / "sentinel.txt").read_text(encoding="utf-8") == "previous"
    assert sorted(p.name for p in out.iterdir()) == [".zgroup", "sentinel.txt"]
    assert _siblings_left_behind(tmp_path) == []


@pytest.mark.parametrize("marker", [".zgroup", "zarr.json"])
def test_failed_swap_rolls_back_existing_destination(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    marker: str,
) -> None:
    monkeypatch.setitem(sys.modules, "zarr", None)
    out = tmp_path / "dest.ome.zarr"
    _existing_store(out, marker)
    before = {p.name: p.read_bytes() for p in out.iterdir()}

    imp = api.from_numpy(np.arange(8 * 12, dtype=np.uint8).reshape(8, 12), title="swap")
    real_replace = zarr_writer.os.replace

    def failing_replace(src: Any, dst: Any) -> None:
        if pathlib.Path(src).parent.name.startswith(zarr_writer._STAGING_PREFIX):
            raise OSError("simulated swap failure")
        real_replace(src, dst)

    monkeypatch.setattr(zarr_writer.os, "replace", failing_replace)
    with pytest.raises(OSError, match="simulated swap failure"):
        zarr_writer.save_ome_zarr(imp, out, zarr_format=3)
    monkeypatch.undo()

    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    assert _siblings_left_behind(tmp_path) == []


@pytest.mark.parametrize("marker", [".zgroup", "zarr.json", None])
def test_successful_overwrite_replaces_destination_and_cleans_up(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    marker: str | None,
) -> None:
    monkeypatch.setitem(sys.modules, "zarr", None)
    out = tmp_path / "dest.ome.zarr"
    if marker is None:
        out.mkdir()
    else:
        _existing_store(out, marker)

    arr = np.arange(7 * 9, dtype=np.uint8).reshape(7, 9)
    zarr_writer.save_ome_zarr(api.from_numpy(arr, title="fresh"), out, zarr_format=3)

    assert out.is_dir() and not (out / "sentinel.txt").exists()
    assert np.array_equal(api.to_numpy(readers.open_zarr(out)), arr)
    assert _siblings_left_behind(tmp_path) == []


@pytest.mark.parametrize("marker", [None, b"{invalid", b"[]"])
def test_overwrite_refuses_unrelated_or_invalid_directory(tmp_path, marker):
    out = tmp_path / "dest.ome.zarr"
    out.mkdir()
    (out / "notes.txt").write_bytes(b"keep")
    if marker is not None:
        (out / "zarr.json").write_bytes(marker)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    imp = api.from_numpy(np.zeros((6, 6), dtype=np.uint8))
    with pytest.raises(ValueError, match="Refusing to overwrite existing non-Zarr directory"):
        zarr_writer.save_ome_zarr(imp, out, overwrite=True)
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    assert _siblings_left_behind(tmp_path) == []


@pytest.mark.parametrize("marker", [".zgroup", ".zarray", "zarr.json"])
@pytest.mark.parametrize("doc", [{}, {"notes": "user"}, {"zarr_format": 2, "node_type": "invalid"}])
def test_arbitrary_json_never_authorizes_zarr_overwrite(tmp_path, marker, doc):
    out = tmp_path / "dest.ome.zarr"
    out.mkdir()
    (out / marker).write_text(json.dumps(doc), encoding="utf-8")
    (out / "notes.txt").write_bytes(b"keep")
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    imp = api.from_numpy(np.zeros((6, 6), dtype=np.uint8))
    with pytest.raises(ValueError, match="non-Zarr directory"):
        zarr_writer.save_ome_zarr(imp, out, overwrite=True, _resume_incomplete=True)
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    assert _siblings_left_behind(tmp_path) == []


_V2_ARRAY = {
    "zarr_format": 2, "shape": [0, 2], "chunks": [1, 2], "dtype": "|u1",
    "order": "C", "compressor": None, "filters": None, "fill_value": 0,
}
_V3_ARRAY = {
    "zarr_format": 3, "node_type": "array", "shape": [2], "data_type": "uint8",
    "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": [2]}},
    "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
    "codecs": [{"name": "bytes"}], "fill_value": 0,
}


def _sharding_codec(**overrides):
    return {
        "name": "sharding_indexed",
        "configuration": {
            "chunk_shape": [1],
            "codecs": [{"name": "bytes", "configuration": {"endian": "big"}}],
            "index_codecs": [{"name": "bytes"}, {"name": "crc32c"}],
            "index_location": "start",
            **overrides,
        },
    }


def _nested_sharding_codec(levels):
    codec = {"name": "bytes"}
    for _ in range(levels):
        codec = _sharding_codec(codecs=[codec])
    return codec


@pytest.mark.parametrize(("marker", "doc"), [
    (".zgroup", {"zarr_format": 2.0}),
    (".zgroup", {"zarr_format": 2, "shape": [1]}),
    (".zgroup", {"zarr_format": 2, "notes": "unrelated"}),
    (".zarray", {"zarr_format": 2}),
    (".zarray", {"zarr_format": 2, "shape": [1], "chunks": [1], "dtype": "banana", "order": 17}),
    (".zarray", {**_V2_ARRAY, "shape": [True, 2]}),
    (".zarray", {**_V2_ARRAY, "chunks": [1, 0]}),
    (".zarray", {**_V2_ARRAY, "chunks": [1]}),
    (".zarray", {**_V2_ARRAY, "dtype": "uint8"}),
    (".zarray", {**_V2_ARRAY, "dtype": "|banana"}),
    (".zarray", {**_V2_ARRAY, "dtype": [["a", "<u2"], ["b", "banana"]]}),
    (".zarray", {**_V2_ARRAY, "fill_value": {"notes": "keep"}}),
    (".zarray", {**_V2_ARRAY, "fill_value": True}),
    (".zarray", {**_V2_ARRAY, "fill_value": 256}),
    (".zarray", {**_V2_ARRAY, "dtype": "|i1", "fill_value": -129}),
    (".zarray", {**_V2_ARRAY, "dtype": "|b1", "fill_value": 1}),
    (".zarray", {**_V2_ARRAY, "dtype": "<f4", "fill_value": "0xff"}),
    (".zarray", {**_V2_ARRAY, "dtype": "<c8", "fill_value": [1, False]}),
    (".zarray", {**_V2_ARRAY, "dtype": "<U4", "fill_value": 123}),
    (".zarray", {**_V2_ARRAY, "dtype": "|S4", "fill_value": "not base64!"}),
    (".zarray", {**_V2_ARRAY, "dtype": "|S2", "fill_value": "AA=="}),
    (".zarray", {**_V2_ARRAY, "dtype": "|V1", "fill_value": "AP8="}),
    (".zarray", {**_V2_ARRAY, "dtype": [["a", "<u2"]], "fill_value": "AA=="}),
    (".zarray", {**_V2_ARRAY, "dtype": [["a", "<u2"]], "fill_value": {"notes": "keep"}}),
    (".zarray", {**_V2_ARRAY, "order": 17}),
    (".zarray", {**_V2_ARRAY, "compressor": {"id": ""}}),
    (".zarray", {**_V2_ARRAY, "filters": [{"id": "delta"}, {}]}),
    *((".zarray", {k: v for k, v in _V2_ARRAY.items() if k != key})
      for key in ("fill_value", "compressor", "filters")),
    ("zarr.json", {"zarr_format": 3, "node_type": "invalid"}),
    ("zarr.json", {"zarr_format": 3, "node_type": "group", "consolidated_metadata": []}),
    ("zarr.json", {"zarr_format": 3, "node_type": "group", "codecs": []}),
    ("zarr.json", {"zarr_format": 3, "node_type": "array", "shape": [1]}),
    ("zarr.json", {
        "zarr_format": 3, "node_type": "array", "shape": [1], "data_type": "uint8",
        "chunk_grid": False, "codecs": "not-a-list",
    }),
    ("zarr.json", {**_V3_ARRAY, "shape": [-1]}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "banana"}),
    ("zarr.json", {**_V3_ARRAY, "data_type": {"name": " "}}),
    ("zarr.json", {**_V3_ARRAY, "fill_value": {"notes": "keep"}}),
    ("zarr.json", {**_V3_ARRAY, "fill_value": None}),
    ("zarr.json", {**_V3_ARRAY, "fill_value": -1}),
    ("zarr.json", {**_V3_ARRAY, "fill_value": False}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "int64", "fill_value": 2**63}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "bool", "fill_value": 0}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "float32", "fill_value": float("inf")}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "float64", "fill_value": "0xg"}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "complex64", "fill_value": [1]}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "r16", "fill_value": 0}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "r16", "fill_value": [1]}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "r16", "fill_value": [True, 0]}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "r16", "fill_value": [0, 256]}),
    ("zarr.json", {**_V3_ARRAY, "chunk_grid": False}),
    ("zarr.json", {**_V3_ARRAY, "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": [True]}}}),
    ("zarr.json", {**_V3_ARRAY, "chunk_grid": {**_V3_ARRAY["chunk_grid"], "notes": "keep"}}),
    ("zarr.json", {**_V3_ARRAY, "chunk_key_encoding": {"name": "default", "configuration": 3}}),
    ("zarr.json", {**_V3_ARRAY, "chunk_key_encoding": {"name": "default", "notes": "keep"}}),
    ("zarr.json", {**_V3_ARRAY, "codecs": "not-a-list"}),
    ("zarr.json", {**_V3_ARRAY, "codecs": []}),
    ("zarr.json", {**_V3_ARRAY, "codecs": [{"name": "bytes"}, {}]}),
    ("zarr.json", {**_V3_ARRAY, "codecs": [{"name": "bytes", "configuration": "not-a-dict"}]}),
    ("zarr.json", {**_V3_ARRAY, "codecs": [{"name": "bytes"}, {"name": "gzip", "configuration": None}]}),
    ("zarr.json", {**_V3_ARRAY, "codecs": [{"name": "bytes", "notes": "keep"}]}),
    *(("zarr.json", {**_V3_ARRAY, "codecs": [codec]}) for codec in [
        {"name": "bytes", "configuration": {"endian": "banana"}},
        {"name": "bytes", "configuration": {"extra": True}},
        _sharding_codec(codecs=[{"name": "bytes", "configuration": "not-a-dict"}]),
        _sharding_codec(index_codecs=[{"name": "sharding_indexed", "configuration": "not-a-dict"}]),
        _sharding_codec(codecs=[_sharding_codec(index_codecs=[{"name": "bytes"}, {}])]),
        _nested_sharding_codec(9),
        _sharding_codec(chunk_shape=[True]),
        _sharding_codec(chunk_shape=[0]),
        _sharding_codec(codecs=[]),
        _sharding_codec(index_codecs=[]),
        _sharding_codec(index_location="middle"),
        _sharding_codec(index_codecs=[{"name": "transpose", "configuration": {"order": [0, 0]}}]),
        {"name": "transpose", "configuration": {"order": [False]}},
        {"name": "gzip", "configuration": {"level": True}},
        {"name": "zstd", "configuration": {"level": 1.5}},
        {"name": "blosc", "configuration": {"cname": 0}},
        {"name": "blosc", "configuration": {"clevel": False}},
        {"name": "blosc", "configuration": {"shuffle": "random"}},
    ]),
    ("zarr.json", {**_V3_ARRAY, "dimension_names": ["x", "y"]}),
    ("zarr.json", {**_V3_ARRAY, "dimension_names": [1]}),
    ("zarr.json", {**_V3_ARRAY, "attributes": None}),
    ("zarr.json", {k: v for k, v in _V3_ARRAY.items() if k != "fill_value"}),
])
def test_malformed_zarr_root_preserves_destination(tmp_path, marker, doc):
    out = tmp_path / "dest.ome.zarr"
    out.mkdir()
    (out / "notes.txt").write_bytes(b"keep")
    (out / marker).write_text(json.dumps(doc), encoding="utf-8")
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    with pytest.raises(ValueError, match="non-Zarr directory"):
        zarr_writer.save_ome_zarr(api.from_numpy(np.zeros((6, 6), dtype=np.uint8)), out, overwrite=True)
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    assert _siblings_left_behind(tmp_path) == []


@pytest.mark.parametrize(("marker", "doc"), [
    (".zarray", _V2_ARRAY),
    (".zarray", {**_V2_ARRAY, "dtype": "|b1", "fill_value": False}),
    (".zarray", {**_V2_ARRAY, "dtype": "<f8", "fill_value": "Infinity"}),
    (".zarray", {**_V2_ARRAY, "dtype": "<c8", "fill_value": [1.5, "NaN"]}),
    (".zarray", {**_V2_ARRAY, "dtype": "<U4", "fill_value": "text"}),
    (".zarray", {**_V2_ARRAY, "dtype": "|S2", "fill_value": "AP8="}),
    (".zarray", {**_V2_ARRAY, "dtype": "|V2", "fill_value": "AP8="}),
    (".zarray", {**_V2_ARRAY, "dtype": [["a", "<u2"]], "fill_value": "AP8="}),
    (".zarray", {**_V2_ARRAY, "dtype": [["x", "<u2"], ["y", ">f4"]], "fill_value": None,
                 "order": "F", "compressor": {"id": "zlib"}, "filters": [{"id": "shuffle"}]}),
    ("zarr.json", _V3_ARRAY),
    ("zarr.json", {**_V3_ARRAY, "codecs": [_sharding_codec()]}),
    ("zarr.json", {**_V3_ARRAY, "codecs": [_nested_sharding_codec(8)]}),
    ("zarr.json", {**_V3_ARRAY, "data_type": {"name": "custom"}, "dimension_names": [None]}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "bool", "fill_value": True}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "uint64", "fill_value": 2**64 - 1}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "float32", "fill_value": "0x7fc00000"}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "complex128", "fill_value": ["-Infinity", 0]}),
    ("zarr.json", {**_V3_ARRAY, "data_type": "r16", "fill_value": [0, 255]}),
])
def test_valid_zarr_array_root_allows_overwrite(tmp_path, marker, doc):
    out = tmp_path / "dest.ome.zarr"
    out.mkdir()
    (out / marker).write_text(json.dumps(doc), encoding="utf-8")
    zarr_writer.save_ome_zarr(api.from_numpy(np.zeros((6, 6), dtype=np.uint8)), out, zarr_format=2)
    assert (out / ".zgroup").is_file()
    assert not (out / marker).exists()


def test_overwrite_refuses_regular_file(tmp_path):
    out = tmp_path / "dest.ome.zarr"
    out.write_bytes(b"keep")
    imp = api.from_numpy(np.zeros((6, 6), dtype=np.uint8))
    with pytest.raises(ValueError, match="Refusing to overwrite non-directory"):
        zarr_writer.save_ome_zarr(imp, out, overwrite=True)
    assert out.read_bytes() == b"keep"
    assert _siblings_left_behind(tmp_path) == []


@pytest.mark.parametrize(("version", "marker"), [(2, ".zarray"), (3, "zarr.json")])
def test_invalid_staged_pyramid_level_preserves_previous_store(tmp_path, monkeypatch, version, marker):
    monkeypatch.setitem(sys.modules, "zarr", None)
    out = tmp_path / "dest.ome.zarr"
    _existing_store(out)
    write = pathlib.Path.write_text

    def omit_fill_value(path, data, *args, **kwargs):
        if path.name == marker and path.parent.name == "1":
            doc = json.loads(data)
            del doc["fill_value"]
            data = json.dumps(doc)
        return write(path, data, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "write_text", omit_fill_value)
    imp = api.from_numpy(np.zeros((8, 8), dtype=np.uint8))
    with pytest.raises(RuntimeError, match="level 1"):
        zarr_writer.save_ome_zarr(imp, out, zarr_format=version, pyramid_levels=2)
    assert (out / "sentinel.txt").read_text(encoding="utf-8") == "previous"
    assert _siblings_left_behind(tmp_path) == []


def test_overwrite_rechecks_destination_after_staging(tmp_path, monkeypatch):
    out = tmp_path / "dest.ome.zarr"
    out.mkdir()
    validate = zarr_writer._validate_staged_store

    def add_unrelated_file(*args, **kwargs):
        validate(*args, **kwargs)
        (out / "notes.txt").write_bytes(b"added while staging")

    monkeypatch.setattr(zarr_writer, "_validate_staged_store", add_unrelated_file)
    imp = api.from_numpy(np.zeros((6, 6), dtype=np.uint8))
    with pytest.raises(ValueError, match="Refusing to overwrite existing non-Zarr directory"):
        zarr_writer.save_ome_zarr(imp, out, overwrite=True)
    assert (out / "notes.txt").read_bytes() == b"added while staging"
    assert _siblings_left_behind(tmp_path) == []


def test_v3_dimension_names_at_every_level_eager_and_virtual(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "zarr", None)
    cube = np.arange(2 * 2 * 3 * 9 * 11, dtype=np.uint8).reshape(2, 2, 3, 9, 11)
    eager = api.from_numpy(cube, title="tzc")
    out_eager = tmp_path / "eager.ome.zarr"
    zarr_writer.save_ome_zarr(eager, out_eager, pyramid_levels=3, zarr_format=3, chunks=(1, 1, 1, 4, 4))

    tiff_path = _make_virtual_source(tmp_path, cube)
    out_virtual = tmp_path / "virtual.ome.zarr"
    with api.open_image(tiff_path, virtual=True) as virt:
        zarr_writer.save_ome_zarr(virt, out_virtual, pyramid_levels=3, zarr_format=3, chunks=(1, 1, 1, 4, 4))

    for store in (out_eager, out_virtual):
        root = json.loads((store / "zarr.json").read_text(encoding="utf-8"))
        axes = [a["name"] for a in root["attributes"]["ome"]["multiscales"][0]["axes"]]
        assert axes == ["t", "c", "z", "y", "x"]
        for lvl in range(3):
            doc = json.loads((store / str(lvl) / "zarr.json").read_text(encoding="utf-8"))
            assert doc["dimension_names"] == axes


def test_api_facade_and_display_free_imports() -> None:
    assert "save_ome_zarr" in api.__all__
    assert callable(api.save_ome_zarr)

    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import pyfiji.api, pyfiji.ext.zarr_writer, sys; "
            "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
            "z = [m for m in sys.modules if m == 'zarr' or m.startswith('zarr.')]; "
            "assert not qt, f'Unexpected PySide6: {qt}'; "
            "assert not z, f'Unexpected top-level zarr import: {z}'",
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_ome_zarr_origin_preserved_under_active_global_calibration(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Global calibration must not swallow local spatial origins on eager or virtual Zarr reads."""
    from pyfiji.ij1.image_plus import ImagePlus

    monkeypatch.setitem(sys.modules, "zarr", None)
    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.25
    cal.x_origin = 10.0
    cal.y_origin = 20.0
    cal.set_unit("µm")
    imp = api.from_numpy(np.arange(16, dtype=np.uint16).reshape(4, 4), calibration=cal)
    out = tmp_path / "global_cal_origin.ome.zarr"
    zarr_writer.save_ome_zarr(imp, out, zarr_format=3)

    gcal = Calibration()
    gcal.pixel_width = 9.0
    gcal.pixel_height = 9.0
    ImagePlus.set_global_calibration(gcal)
    try:
        for virtual in (False, True):
            opened = api.open_image(out, virtual=virtual)
            try:
                loc = opened.get_local_calibration()
                assert loc.pixel_width == pytest.approx(0.5)
                assert loc.pixel_height == pytest.approx(0.25)
                assert loc.x_origin == pytest.approx(10.0)
                assert loc.y_origin == pytest.approx(20.0)
                assert loc.get_x(0) == pytest.approx(-5.0)
                assert loc.get_y(0) == pytest.approx(-5.0)
            finally:
                if hasattr(opened, "close"):
                    opened.close()
    finally:
        ImagePlus.set_global_calibration(None)
