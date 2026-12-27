"""Pure-Python Zarr reader integrity: v3 transpose/codec order, v2 preflight, fallback, units.

Every chunk here is encoded by hand with numpy and the stdlib compressors, never by the
reader under test, so a decoder that undoes the wrong permutation or reshapes at the
wrong shape cannot agree with its own encoder.
"""
from __future__ import annotations

import gzip
import json
import pathlib
import sys
import types
import zlib
from typing import Any

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import readers

HUGE = [2**40, 2**30]  # allocating this would fail, so a refusal must come first


def _bytes_codec(endian: str = "little") -> dict[str, Any]:
    return {"name": "bytes", "configuration": {"endian": endian}}


def _transpose(order: list[int]) -> dict[str, Any]:
    return {"name": "transpose", "configuration": {"order": order}}


def _write_v3(
    root: pathlib.Path,
    *,
    shape: list[int],
    chunks: list[int],
    data_type: str,
    codecs: list[Any],
    chunk_bytes: dict[tuple[int, ...], bytes] | None = None,
    attributes: dict[str, Any] | None = None,
    fill_value: Any = 0,
) -> pathlib.Path:
    root.mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "zarr_format": 3,
        "node_type": "array",
        "shape": shape,
        "data_type": data_type,
        "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": chunks}},
        "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
        "fill_value": fill_value,
        "codecs": codecs,
    }
    if attributes is not None:
        meta["attributes"] = attributes
    (root / "zarr.json").write_text(json.dumps(meta), encoding="utf-8")
    for idx, payload in (chunk_bytes or {}).items():
        chunk_file = root.joinpath("c", *(str(k) for k in idx))
        chunk_file.parent.mkdir(parents=True, exist_ok=True)
        chunk_file.write_bytes(payload)
    return root


def _write_v2(
    root: pathlib.Path,
    *,
    shape: list[int],
    chunks: list[int],
    dtype: str,
    compressor: dict[str, Any] | None = None,
    filters: list[dict[str, Any]] | None = None,
    order: str = "C",
    chunk_bytes: dict[tuple[int, ...], bytes] | None = None,
    attrs: dict[str, Any] | None = None,
) -> pathlib.Path:
    root.mkdir(parents=True, exist_ok=True)
    meta = {
        "zarr_format": 2,
        "shape": shape,
        "chunks": chunks,
        "dtype": dtype,
        "compressor": compressor,
        "filters": filters,
        "fill_value": 0,
        "order": order,
    }
    (root / ".zarray").write_text(json.dumps(meta), encoding="utf-8")
    if attrs is not None:
        (root / ".zattrs").write_text(json.dumps(attrs), encoding="utf-8")
    for idx, payload in (chunk_bytes or {}).items():
        (root / ".".join(str(k) for k in idx)).write_bytes(payload)
    return root


# --------------------------------------------------------------------------
# Zarr v3: transpose is undone at the encoded shape
# --------------------------------------------------------------------------
def test_v3_transpose_of_non_square_chunk_restores_pixel_order(tmp_path: pathlib.Path) -> None:
    data = np.arange(6, dtype=np.uint8).reshape(2, 3)
    encoded = np.ascontiguousarray(data.T).tobytes()  # transpose [1, 0] -> a 3x2 block
    store = _write_v3(
        tmp_path / "t.zarr",
        shape=[2, 3],
        chunks=[2, 3],
        data_type="uint8",
        codecs=[_transpose([1, 0]), _bytes_codec()],
        chunk_bytes={(0, 0): encoded},
    )
    np.testing.assert_array_equal(readers._read_pure_zarr_v3_array(store), data)
    # The old reshape-then-transpose reading of the same bytes is a different image.
    assert not np.array_equal(np.frombuffer(encoded, np.uint8).reshape(2, 3), data)

    imp = readers.open_zarr(store)
    assert (imp.width, imp.height) == (3, 2)
    np.testing.assert_array_equal(api.to_numpy(imp), data)


@pytest.mark.parametrize("order", [[2, 0, 1], [1, 2, 0]])
def test_v3_non_self_inverse_permutation(tmp_path: pathlib.Path, order: list[int]) -> None:
    data = np.arange(24, dtype=np.uint16).reshape(2, 3, 4)
    encoded = np.ascontiguousarray(np.transpose(data, order)).astype("<u2").tobytes()
    store = _write_v3(
        tmp_path / "p.zarr",
        shape=[2, 3, 4],
        chunks=[2, 3, 4],
        data_type="uint16",
        codecs=[_transpose(order), _bytes_codec("little")],
        chunk_bytes={(0, 0, 0): encoded},
    )
    np.testing.assert_array_equal(readers._read_pure_zarr_v3_array(store), data)
    # Applying the forward permutation instead of its inverse would not round-trip.
    wrong = np.transpose(np.frombuffer(encoded, "<u2").reshape(np.transpose(data, order).shape), order)
    assert wrong.shape != data.shape or not np.array_equal(wrong, data)


def test_v3_chained_transposes_compose(tmp_path: pathlib.Path) -> None:
    data = np.arange(24, dtype=np.int32).reshape(2, 3, 4)
    step = np.transpose(np.transpose(data, (2, 0, 1)), (0, 2, 1))
    store = _write_v3(
        tmp_path / "c.zarr",
        shape=[2, 3, 4],
        chunks=[2, 3, 4],
        data_type="int32",
        codecs=[_transpose([2, 0, 1]), _transpose([0, 2, 1]), _bytes_codec()],
        chunk_bytes={(0, 0, 0): np.ascontiguousarray(step).astype("<i4").tobytes()},
    )
    np.testing.assert_array_equal(readers._read_pure_zarr_v3_array(store), data)


@pytest.mark.parametrize(("endian", "code"), [("big", ">u2"), ("little", "<u2")])
def test_v3_bytes_codec_endianness(tmp_path: pathlib.Path, endian: str, code: str) -> None:
    data = np.array([[1, 258, 65535], [4096, 7, 513]], dtype=np.uint16)
    store = _write_v3(
        tmp_path / f"{endian}.zarr",
        shape=[2, 3],
        chunks=[2, 3],
        data_type="uint16",
        codecs=[_bytes_codec(endian)],
        chunk_bytes={(0, 0): data.astype(code).tobytes()},
    )
    out = readers._read_pure_zarr_v3_array(store)
    assert out.dtype == np.dtype("=u2")
    np.testing.assert_array_equal(out, data)


def test_v3_partial_edge_chunks_with_transpose_and_gzip(tmp_path: pathlib.Path) -> None:
    data = (np.arange(35, dtype=np.uint16).reshape(5, 7) * 37) % 1000
    padded = np.full((6, 9), 999, dtype=np.uint16)  # edge chunks carry junk past the array
    padded[:5, :7] = data
    chunk_bytes = {}
    for i in range(3):
        for j in range(3):
            block = padded[i * 2:(i + 1) * 2, j * 3:(j + 1) * 3]
            chunk_bytes[(i, j)] = gzip.compress(np.ascontiguousarray(block.T).astype(">u2").tobytes())
    store = _write_v3(
        tmp_path / "edge.zarr",
        shape=[5, 7],
        chunks=[2, 3],
        data_type="uint16",
        codecs=[_transpose([1, 0]), _bytes_codec("big"), {"name": "gzip", "configuration": {"level": 5}}],
        chunk_bytes=chunk_bytes,
    )
    np.testing.assert_array_equal(readers._read_pure_zarr_v3_array(store), data)


def test_v3_missing_chunk_keeps_fill_value(tmp_path: pathlib.Path) -> None:
    data = np.arange(6, dtype=np.uint8).reshape(2, 3)
    store = _write_v3(
        tmp_path / "fill.zarr",
        shape=[2, 6],
        chunks=[2, 3],
        data_type="uint8",
        codecs=[_transpose([1, 0]), _bytes_codec()],
        chunk_bytes={(0, 1): np.ascontiguousarray(data.T).tobytes()},
        fill_value=9,
    )
    out = readers._read_pure_zarr_v3_array(store)
    np.testing.assert_array_equal(out[:, :3], np.full((2, 3), 9))
    np.testing.assert_array_equal(out[:, 3:], data)


@pytest.mark.parametrize(
    "order",
    [[0, 0], [0], [0, 1, 2], [1, 2], [0.0, 1.0], [True, False], "X", None],
)
def test_v3_invalid_transpose_permutation_raises(tmp_path: pathlib.Path, order: Any) -> None:
    store = _write_v3(
        tmp_path / "bad.zarr",
        shape=[2, 3],
        chunks=[2, 3],
        data_type="uint8",
        codecs=[{"name": "transpose", "configuration": {"order": order}}, _bytes_codec()],
        chunk_bytes={(0, 0): bytes(6)},
    )
    with pytest.raises(ValueError, match="not a permutation") as info:
        readers._read_pure_zarr_v3_array(store)
    assert not isinstance(info.value, readers._UnsupportedPureZarrCodec)


@pytest.mark.parametrize(
    ("codecs", "match"),
    [
        ([{"name": "gzip"}, _bytes_codec()], "must follow"),
        ([_bytes_codec(), _transpose([1, 0])], "must precede"),
        ([_bytes_codec(), _bytes_codec()], "more than one"),
        ([_transpose([1, 0])], "no array->bytes"),
        ([{"name": "bytes", "configuration": {"endian": "middle"}}], "endian"),
    ],
)
def test_v3_codec_order_is_validated_before_allocation(
    tmp_path: pathlib.Path, codecs: list[Any], match: str
) -> None:
    store = _write_v3(tmp_path / "order.zarr", shape=HUGE, chunks=[1, 1], data_type="uint16", codecs=codecs)
    with pytest.raises(ValueError, match=match) as info:
        readers._read_pure_zarr_v3_array(store)
    assert not isinstance(info.value, readers._UnsupportedPureZarrCodec)


@pytest.mark.parametrize(
    "codecs",
    [
        [_bytes_codec(), {"name": "zfp"}],
        [{"name": "delta"}, _bytes_codec()],
        [_bytes_codec(), {"name": "lzma", "configuration": {"format": "raw"}}],
        [{"name": "sharding_indexed", "configuration": {"chunk_shape": [1, 1], "codecs": [_bytes_codec(), {"name": "zfp"}]}}],
        # An unsupported codec is handed off even when the rest of the chain is malformed.
        [_transpose([0, 0]), {"name": "zfp"}],
    ],
)
def test_v3_unsupported_codec_is_refused_before_allocation(tmp_path: pathlib.Path, codecs: list[Any]) -> None:
    store = _write_v3(tmp_path / "u.zarr", shape=HUGE, chunks=[1, 1], data_type="uint8", codecs=codecs)
    with pytest.raises(readers._UnsupportedPureZarrCodec):
        readers._read_pure_zarr_v3_array(store)


def test_v3_zstd_and_blosc_without_runtime_compressor_refused_before_allocation(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for mod in (
        "compression.zstd",
        "zstandard",
        "numcodecs",
        "numcodecs.zstd",
        "numcodecs.blosc",
        "numcodecs.lz4",
        "blosc",
        "blosc2",
        "lz4",
        "lz4.block",
        "imagecodecs",
        "pyzstd",
    ):
        monkeypatch.setitem(sys.modules, mod, None)
    for codecs in (
        [_bytes_codec(), {"name": "zstd", "configuration": {"level": 0}}],
        [_bytes_codec(), {"name": "blosc", "configuration": {"cname": "lz4"}}],
    ):
        store = _write_v3(tmp_path / "opt.zarr", shape=HUGE, chunks=[1, 1], data_type="uint8", codecs=codecs)
        with pytest.raises(readers._UnsupportedPureZarrCodec):
            readers._read_pure_zarr_v3_array(store)


def test_v3_truncated_chunk_is_reported(tmp_path: pathlib.Path) -> None:
    store = _write_v3(
        tmp_path / "trunc.zarr",
        shape=[2, 3],
        chunks=[2, 3],
        data_type="uint16",
        codecs=[_bytes_codec()],
        chunk_bytes={(0, 0): bytes(10)},
    )
    with pytest.raises(ValueError, match="decodes to 10 bytes, expected 12"):
        readers._read_pure_zarr_v3_array(store)


# --------------------------------------------------------------------------
# Zarr v2: filters and compressors are checked before allocation
# --------------------------------------------------------------------------
def test_v2_fortran_order_edge_chunks_with_zlib(tmp_path: pathlib.Path) -> None:
    data = np.arange(15, dtype=np.int16).reshape(3, 5) - 7
    padded = np.zeros((4, 6), dtype=np.int16)
    padded[:3, :5] = data
    chunk_bytes = {}
    for i in range(2):
        for j in range(2):
            block = padded[i * 2:(i + 1) * 2, j * 3:(j + 1) * 3]
            chunk_bytes[(i, j)] = zlib.compress(block.astype(">i2").tobytes(order="F"))
    store = _write_v2(
        tmp_path / "f.zarr",
        shape=[3, 5],
        chunks=[2, 3],
        dtype=">i2",
        compressor={"id": "zlib", "level": 1},
        order="F",
        chunk_bytes=chunk_bytes,
    )
    np.testing.assert_array_equal(readers._read_pure_zarr_v2_array(store), data)


@pytest.mark.parametrize(
    ("compressor", "filters"),
    [
        (None, [{"id": "delta", "dtype": "<u2"}]),
        ({"id": "zfp", "mode": 4, "tolerance": 0.01}, None),
        ({"id": "lzma", "format": 3, "filters": [{"id": 33}]}, None),
    ],
)
def test_v2_unsupported_filters_and_compressors_refused_before_allocation(
    tmp_path: pathlib.Path, compressor: dict[str, Any] | None, filters: list[dict[str, Any]] | None
) -> None:
    store = _write_v2(
        tmp_path / "u2.zarr", shape=HUGE, chunks=[1, 1], dtype="<u2", compressor=compressor, filters=filters
    )
    with pytest.raises(readers._UnsupportedPureZarrCodec):
        readers._read_pure_zarr_v2_array(store)


def test_v2_truncated_chunk_is_reported(tmp_path: pathlib.Path) -> None:
    store = _write_v2(
        tmp_path / "t2.zarr", shape=[2, 2], chunks=[2, 2], dtype="<u2", chunk_bytes={(0, 0): bytes(6)}
    )
    with pytest.raises(ValueError, match="decodes to 6 bytes, expected 8"):
        readers._read_pure_zarr_v2_array(store)


# --------------------------------------------------------------------------
# open_zarr hands refused stores to an installed `zarr`, or re-raises cleanly
# --------------------------------------------------------------------------
class _FakeZarrArray:
    def __init__(self, data: np.ndarray, attrs: dict[str, Any]) -> None:
        self._data = data
        self.attrs = attrs
        self.shape = data.shape
        self.dtype = data.dtype

    def __array__(self, dtype: Any = None, copy: Any = None) -> np.ndarray:
        return self._data if dtype is None else self._data.astype(dtype)


def _install_fake_zarr(monkeypatch: pytest.MonkeyPatch, data: np.ndarray, attrs: dict[str, Any]) -> list[str]:
    opened: list[str] = []
    fake = types.ModuleType("zarr")

    def _open(path: str, mode: str = "r") -> _FakeZarrArray:
        opened.append(path)
        return _FakeZarrArray(data, attrs)

    fake.open = _open  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zarr", fake)
    return opened


def test_open_zarr_v2_unsupported_falls_back_to_external_zarr(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _write_v2(
        tmp_path / "zfp.zarr",
        shape=HUGE,
        chunks=[1, 1],
        dtype="<u2",
        compressor={"id": "zfp", "mode": 4},
        attrs={},
    )
    data = np.arange(12, dtype=np.uint16).reshape(3, 4)
    opened = _install_fake_zarr(monkeypatch, data, {})
    # A single array has no multiscales datasets, so the root itself is read.
    imp = readers.open_zarr(store)
    assert opened == [str(store)]
    np.testing.assert_array_equal(api.to_numpy(imp), data)


def test_open_zarr_v3_unsupported_falls_back_to_external_zarr(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _write_v3(
        tmp_path / "zfp.zarr",
        shape=HUGE,
        chunks=[1, 1],
        data_type="uint8",
        codecs=[_bytes_codec(), {"name": "zfp"}],
    )
    data = np.arange(6, dtype=np.uint8).reshape(2, 3)
    ngff = {
        "multiscales": [
            {
                "axes": [
                    {"name": "y", "type": "space", "unit": "nanometer"},
                    {"name": "x", "type": "space", "unit": "micrometer"},
                ],
                "datasets": [{"path": "0", "coordinateTransformations": [{"type": "scale", "scale": [2.0, 0.5]}]}],
            }
        ]
    }

    class _Group(_FakeZarrArray):
        def __getitem__(self, key: str) -> np.ndarray:
            assert key == "0"
            return data

    fake = types.ModuleType("zarr")
    fake.open = lambda path, mode="r": _Group(data, ngff)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zarr", fake)

    imp = readers.open_zarr(store)
    np.testing.assert_array_equal(api.to_numpy(imp), data)
    cal = imp.calibration
    assert (cal.pixel_width, cal.pixel_height) == (0.5, 2.0)
    assert cal.unit == "µm"
    assert cal.get_y_unit() == "nm"


@pytest.mark.parametrize("version", [2, 3])
def test_open_zarr_unsupported_without_zarr_reraises(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, version: int
) -> None:
    monkeypatch.setitem(sys.modules, "zarr", None)  # import zarr -> ImportError
    if version == 2:
        store = _write_v2(tmp_path / "x.zarr", shape=HUGE, chunks=[1, 1], dtype="<u2", filters=[{"id": "delta"}])
    else:
        store = _write_v3(
            tmp_path / "x.zarr", shape=HUGE, chunks=[1, 1], data_type="uint8", codecs=[_bytes_codec(), {"name": "zfp"}]
        )
    with pytest.raises(readers._UnsupportedPureZarrCodec, match="Install the `zarr` package"):
        readers.open_zarr(store)


def test_open_zarr_malformed_chain_is_not_handed_off(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened = _install_fake_zarr(monkeypatch, np.zeros((2, 3), np.uint8), {})
    store = _write_v3(
        tmp_path / "m.zarr",
        shape=[2, 3],
        chunks=[2, 3],
        data_type="uint8",
        codecs=[_transpose([1, 1]), _bytes_codec()],
    )
    with pytest.raises(ValueError, match="not a permutation"):
        readers.open_zarr(store)
    assert opened == []


# --------------------------------------------------------------------------
# Per-axis physical units
# --------------------------------------------------------------------------
def _ngff_attrs(axes: list[dict[str, Any]], scale: list[float]) -> dict[str, Any]:
    return {
        "multiscales": [
            {
                "version": "0.4",
                "axes": axes,
                "datasets": [{"path": "0", "coordinateTransformations": [{"type": "scale", "scale": scale}]}],
            }
        ]
    }


def _ngff_group_v2(root: pathlib.Path, attrs: dict[str, Any], shape: list[int]) -> pathlib.Path:
    root.mkdir(parents=True)
    (root / ".zgroup").write_text(json.dumps({"zarr_format": 2}), encoding="utf-8")
    (root / ".zattrs").write_text(json.dumps(attrs), encoding="utf-8")
    _write_v2(root / "0", shape=shape, chunks=shape, dtype="|u1")
    return root


def _ngff_group_v3(root: pathlib.Path, attrs: dict[str, Any], shape: list[int]) -> pathlib.Path:
    root.mkdir(parents=True)
    group = {"zarr_format": 3, "node_type": "group", "attributes": {"ome": {"version": "0.5", **attrs}}}
    (root / "zarr.json").write_text(json.dumps(group), encoding="utf-8")
    _write_v3(root / "0", shape=shape, chunks=shape, data_type="uint8", codecs=[_bytes_codec()])
    return root


def _space(name: str, unit: str | None = None) -> dict[str, Any]:
    axis: dict[str, Any] = {"name": name, "type": "space"}
    if unit is not None:
        axis["unit"] = unit
    return axis


@pytest.mark.parametrize("make", [_ngff_group_v2, _ngff_group_v3])
def test_distinct_axis_units_survive(tmp_path: pathlib.Path, make: Any) -> None:
    axes = [_space("z", "micrometer"), _space("y", "millimeter"), _space("x", "nanometer")]
    imp = readers.open_zarr(make(tmp_path / "u.zarr", _ngff_attrs(axes, [2.0, 0.5, 0.25]), [2, 3, 4]))
    cal = imp.calibration
    assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (0.25, 0.5, 2.0)
    assert cal.unit == "nm"
    assert cal.get_y_unit() == "mm"
    assert cal.get_z_unit() == "µm"


def test_axis_without_unit_is_pixel_not_its_neighbours(tmp_path: pathlib.Path) -> None:
    axes = [_space("z"), _space("y", "micrometer"), _space("x")]
    imp = readers.open_zarr(_ngff_group_v2(tmp_path / "p.zarr", _ngff_attrs(axes, [1.0, 0.5, 0.5]), [2, 3, 4]))
    cal = imp.calibration
    assert cal.unit == "pixel"
    assert cal.get_y_unit() == "µm"
    assert cal.get_z_unit() == "pixel"
    assert cal.z_unit is None  # same as X, so no override is stored


def test_unknown_unit_is_kept_verbatim(tmp_path: pathlib.Path) -> None:
    axes = [_space("y", "parsec"), _space("x", "parsec")]
    imp = readers.open_zarr(_ngff_group_v2(tmp_path / "k.zarr", _ngff_attrs(axes, [3.0, 3.0]), [3, 4]))
    cal = imp.calibration
    assert cal.unit == "parsec"
    assert cal.y_unit is None and cal.z_unit is None


def test_no_declared_units_keeps_default_length_unit(tmp_path: pathlib.Path) -> None:
    imp = readers.open_zarr(
        _ngff_group_v2(tmp_path / "d.zarr", _ngff_attrs([_space("y"), _space("x")], [0.5, 0.5]), [3, 4])
    )
    cal = imp.calibration
    assert cal.unit == "µm"
    assert cal.y_unit is None and cal.z_unit is None


def test_2d_image_does_not_get_a_z_override(tmp_path: pathlib.Path) -> None:
    axes = [_space("y", "nanometer"), _space("x", "micrometer")]
    imp = readers.open_zarr(_ngff_group_v3(tmp_path / "2d.zarr", _ngff_attrs(axes, [0.1, 0.2]), [3, 4]))
    cal = imp.calibration
    assert cal.unit == "µm"
    assert cal.get_y_unit() == "nm"
    assert cal.z_unit is None
