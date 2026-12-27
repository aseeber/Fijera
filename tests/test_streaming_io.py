"""Tests for Milestone M1B: 132-byte opener sniff + BigTIFF 43 + streaming OME-TIFF + ZarrVirtualStack."""
from __future__ import annotations

import gzip
import http.server
import io
import json
import pathlib
import subprocess
import sys
import threading
import tracemalloc
import types
import xml.etree.ElementTree as ET
import zlib
from typing import Any

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ext import writers
from pyfiji.ext.virtual_stack import (
    TiffVirtualStack,
    VirtualImagePlus,
    ZarrVirtualStack,
    open_virtual_tiff,
    open_virtual_zarr,
)
from pyfiji.ij1 import opener
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32


# ---------------------------------------------------------------------------
# 1. Layer-A `opener.get_file_type` 132-byte read limit & BigTIFF magic 43
# ---------------------------------------------------------------------------
def test_get_file_type_reads_strictly_132_bytes(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`opener.get_file_type` must open and read at most 132 bytes, never `read_bytes()`."""
    tif_path = tmp_path / "huge.tif"
    # Build a valid classic TIFF header padded out to 1 MiB.
    tifffile.imwrite(str(tif_path), np.zeros((512, 1024), dtype=np.uint16), photometric="minisblack")
    assert tif_path.stat().st_size > 512 * 1024

    read_sizes: list[int | None] = []
    orig_open = pathlib.Path.open

    class _SpyFile:
        def __init__(self, inner: io.BufferedReader) -> None:
            self._inner = inner

        def read(self, size: int = -1) -> bytes:
            read_sizes.append(size)
            assert size == 132, f"Expected fh.read(132), got fh.read({size!r})"
            return self._inner.read(size)

        def __enter__(self) -> _SpyFile:
            self._inner.__enter__()
            return self

        def __exit__(self, *args: Any) -> Any:
            return self._inner.__exit__(*args)

    def _spy_open(self: pathlib.Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        fh = orig_open(self, mode, *args, **kwargs)
        if self == tif_path and "b" in mode:
            return _SpyFile(fh)
        return fh

    def _forbid_read_bytes(self: pathlib.Path) -> bytes:
        raise AssertionError("path.read_bytes() must not be called by get_file_type")

    monkeypatch.setattr(pathlib.Path, "open", _spy_open)
    monkeypatch.setattr(pathlib.Path, "read_bytes", _forbid_read_bytes)

    assert opener.get_file_type(tif_path) == opener.TIFF
    assert read_sizes == [132]


def test_bigtiff_magic_43_sniff_and_open(tmp_path: pathlib.Path) -> None:
    """BigTIFF (`II+\\0` and `MM\\0+`, magic 43) sniffs as TIFF and opens via `opener.open_image`."""
    g = opener.get_file_type_bytes
    assert g(b"II+\x00" + b"\x00" * 128) == opener.TIFF
    assert g(b"MM\x00+" + b"\x00" * 128) == opener.TIFF
    # Classic TIFF-42 and priority order remain unchanged.
    assert g(b"II*\x00" + b"\x00" * 128) == opener.TIFF
    assert g(b"MM\x00*" + b"\x00" * 128) == opener.TIFF
    assert g(b"II+\x00", "x.msr") == opener.UNKNOWN
    assert g(b"II+\x00", "x.lsm") == opener.UNKNOWN
    both = bytearray(b"II+\x00" + b"\x00" * 128)
    both[128:132] = b"DICM"
    assert g(bytes(both)) == opener.TIFF_AND_DICOM

    big_path = tmp_path / "sample_big.tif"
    arr = np.arange(3 * 12 * 16, dtype=np.uint16).reshape(3, 12, 16)
    tifffile.imwrite(str(big_path), arr, bigtiff=True, photometric="minisblack")
    with tifffile.TiffFile(str(big_path)) as tf:
        assert tf.is_bigtiff is True

    assert opener.get_file_type(big_path) == opener.TIFF
    imp = opener.open_image(big_path)
    assert imp is not None
    assert (imp.width, imp.height, imp.stack_size()) == (16, 12, 3)
    assert np.array_equal(api.to_numpy(imp), arr)


# ---------------------------------------------------------------------------
# 2. Streaming `save_ome_tiff` on virtual stacks
# ---------------------------------------------------------------------------
def _make_v2_zarr(
    root: pathlib.Path,
    arr: np.ndarray,
    *,
    chunks: tuple[int, ...],
    axes_meta: list[dict[str, str]] | None = None,
    scale: list[float] | None = None,
    omero: dict[str, Any] | None = None,
    compressor: dict[str, Any] | None = None,
    order: str = "C",
) -> pathlib.Path:
    root.mkdir(parents=True, exist_ok=True)
    if axes_meta is not None:
        (root / ".zgroup").write_text(json.dumps({"zarr_format": 2}), encoding="utf-8")
        attrs: dict[str, Any] = {
            "multiscales": [
                {
                    "version": "0.4",
                    "name": root.name,
                    "axes": axes_meta,
                    "datasets": [
                        {
                            "path": "0",
                            "coordinateTransformations": [
                                {"type": "scale", "scale": scale or [1.0] * len(axes_meta)}
                            ],
                        }
                    ],
                }
            ]
        }
        if omero is not None:
            attrs["omero"] = omero
        (root / ".zattrs").write_text(json.dumps(attrs), encoding="utf-8")
        arr_dir = root / "0"
        arr_dir.mkdir(parents=True, exist_ok=True)
    else:
        arr_dir = root

    meta = {
        "zarr_format": 2,
        "shape": list(arr.shape),
        "chunks": list(chunks),
        "dtype": arr.dtype.str,
        "compressor": compressor,
        "filters": None,
        "fill_value": 0,
        "order": order,
    }
    (arr_dir / ".zarray").write_text(json.dumps(meta), encoding="utf-8")

    counts = [int(np.ceil(s / c)) for s, c in zip(arr.shape, chunks, strict=True)]
    for idx in np.ndindex(*counts):
        slices = tuple(slice(i * c, min((i + 1) * c, s)) for i, c, s in zip(idx, chunks, arr.shape, strict=True))
        sub = arr[slices]
        if sub.shape != chunks:
            padded = np.zeros(chunks, dtype=arr.dtype)
            padded[tuple(slice(0, d) for d in sub.shape)] = sub
            sub = padded
        raw = sub.tobytes(order=order)
        if compressor and compressor.get("id") == "zlib":
            raw = zlib.compress(raw)
        elif compressor and compressor.get("id") == "gzip":
            raw = gzip.compress(raw)
        (arr_dir / ".".join(str(i) for i in idx)).write_bytes(raw)
    return root


def _make_v3_zarr(
    root: pathlib.Path,
    arr: np.ndarray,
    *,
    chunks: tuple[int, ...],
    axes_meta: list[dict[str, str]] | None = None,
    scale: list[float] | None = None,
    transpose_order: list[int] | None = None,
    use_gzip: bool = False,
) -> pathlib.Path:
    root.mkdir(parents=True, exist_ok=True)
    codecs: list[dict[str, Any]] = []
    if transpose_order is not None:
        codecs.append({"name": "transpose", "configuration": {"order": transpose_order}})
    codecs.append({"name": "bytes", "configuration": {"endian": "little"}})
    if use_gzip:
        codecs.append({"name": "gzip", "configuration": {"level": 5}})

    if axes_meta is not None:
        group_meta = {
            "zarr_format": 3,
            "node_type": "group",
            "attributes": {
                "ome": {
                    "version": "0.5",
                    "multiscales": [
                        {
                            "name": root.name,
                            "axes": axes_meta,
                            "datasets": [
                                {
                                    "path": "0",
                                    "coordinateTransformations": [
                                        {"type": "scale", "scale": scale or [1.0] * len(axes_meta)}
                                    ],
                                }
                            ],
                        }
                    ],
                }
            },
        }
        (root / "zarr.json").write_text(json.dumps(group_meta), encoding="utf-8")
        arr_dir = root / "0"
        arr_dir.mkdir(parents=True, exist_ok=True)
    else:
        arr_dir = root

    arr_meta = {
        "zarr_format": 3,
        "node_type": "array",
        "shape": list(arr.shape),
        "data_type": str(arr.dtype.name),
        "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": list(chunks)}},
        "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
        "fill_value": 0,
        "codecs": codecs,
    }
    (arr_dir / "zarr.json").write_text(json.dumps(arr_meta), encoding="utf-8")

    le_dtype = arr.dtype.newbyteorder("<")
    counts = [int(np.ceil(s / c)) for s, c in zip(arr.shape, chunks, strict=True)]
    for idx in np.ndindex(*counts):
        slices = tuple(slice(i * c, min((i + 1) * c, s)) for i, c, s in zip(idx, chunks, arr.shape, strict=True))
        sub = arr[slices]
        if sub.shape != chunks:
            padded = np.zeros(chunks, dtype=arr.dtype)
            padded[tuple(slice(0, d) for d in sub.shape)] = sub
            sub = padded
        if transpose_order is not None:
            sub = np.transpose(sub, transpose_order)
        raw = np.ascontiguousarray(sub, dtype=le_dtype).tobytes()
        if use_gzip:
            raw = gzip.compress(raw)
        c_file = arr_dir.joinpath("c", *(str(i) for i in idx))
        c_file.parent.mkdir(parents=True, exist_ok=True)
        c_file.write_bytes(raw)
    return root


def test_streaming_save_ome_tiff_from_tiff_virtual_stack_skips_extract_5d(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`save_ome_tiff` streams `TiffVirtualStack` plane-by-plane without `_extract_5d_planes`."""
    cube = np.arange(2 * 3 * 2 * 16 * 20, dtype=np.uint16).reshape(2, 3, 2, 16, 20)
    src = tmp_path / "src_hyper.ome.tif"
    tifffile.imwrite(
        str(src),
        cube,
        ome=True,
        metadata={
            "axes": "TZCYX",
            "PhysicalSizeX": 0.4,
            "PhysicalSizeXUnit": "µm",
            "PhysicalSizeY": 0.4,
            "PhysicalSizeYUnit": "µm",
            "PhysicalSizeZ": 1.2,
            "PhysicalSizeZUnit": "µm",
            "TimeIncrement": 2.5,
            "TimeIncrementUnit": "s",
            "Channel": {"Name": ["DAPI", "RFP"]},
        },
    )

    monkeypatch.setattr(
        writers,
        "_extract_5d_planes",
        lambda _imp: (_ for _ in ()).throw(AssertionError("_extract_5d_planes must not be called for virtual stacks")),
    )

    dst = tmp_path / "streamed_out.ome.tif"
    with open_virtual_tiff(src, cache_size=2) as virt:
        assert isinstance(virt.planes, TiffVirtualStack)
        writers.save_ome_tiff(virt, dst, compression="deflate")

    with tifffile.TiffFile(str(dst)) as tf:
        assert tf.is_ome
        assert tf.series[0].shape == (2, 3, 2, 16, 20)
        assert tf.series[0].axes == "TZCYX"
        root = ET.fromstring(tf.ome_metadata)
        pixels = next(e for e in root.iter() if e.tag.endswith("Pixels"))
        assert (pixels.attrib["SizeT"], pixels.attrib["SizeZ"], pixels.attrib["SizeC"]) == ("2", "3", "2")
        assert float(pixels.attrib["PhysicalSizeX"]) == pytest.approx(0.4)
        assert float(pixels.attrib["PhysicalSizeZ"]) == pytest.approx(1.2)
        assert float(pixels.attrib["TimeIncrement"]) == pytest.approx(2.5)
        names = [ch.attrib.get("Name") for ch in pixels if ch.tag.endswith("Channel")]
        assert names == ["DAPI", "RFP"]

    reopened = api.open_image(dst)
    assert np.array_equal(api.to_numpy(reopened, hyperstack=True), cube)


def test_streaming_save_ome_tiff_from_zarr_virtual_stack_and_auto_bigtiff(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`save_ome_tiff` streams `ZarrVirtualStack` without `_extract_5d_planes` and toggles BigTIFF."""
    # NGFF canonical TCZYX -> ImagePlus TZCYX
    raw = np.arange(2 * 2 * 3 * 12 * 14, dtype=np.uint16).reshape(2, 2, 3, 12, 14)
    zarr_dir = _make_v2_zarr(
        tmp_path / "hyper.ome.zarr",
        raw,
        chunks=(1, 1, 1, 6, 7),
        axes_meta=[
            {"name": "t", "type": "time", "unit": "second"},
            {"name": "c", "type": "channel"},
            {"name": "z", "type": "space", "unit": "micrometer"},
            {"name": "y", "type": "space", "unit": "micrometer"},
            {"name": "x", "type": "space", "unit": "micrometer"},
        ],
        scale=[5.0, 1.0, 1.5, 0.3, 0.3],
        omero={
            "channels": [
                {"label": "Hoechst", "color": "0000FF"},
                {"label": "GFP", "color": "00FF00"},
            ]
        },
    )

    monkeypatch.setattr(
        writers,
        "_extract_5d_planes",
        lambda _imp: (_ for _ in ()).throw(AssertionError("_extract_5d_planes must not be called")),
    )
    monkeypatch.setattr(writers, "_BIGTIFF_THRESHOLD_BYTES", 1024)

    out = tmp_path / "from_zarr.ome.tif"
    with open_virtual_zarr(zarr_dir, cache_size=4) as virt:
        assert isinstance(virt.planes, ZarrVirtualStack)
        writers.save_ome_tiff(virt, out)

    with tifffile.TiffFile(str(out)) as tf:
        assert tf.is_bigtiff is True
        assert tf.is_ome is True
        assert tf.series[0].shape == (2, 3, 2, 12, 14)
        root = ET.fromstring(tf.ome_metadata)
        pixels = next(e for e in root.iter() if e.tag.endswith("Pixels"))
        assert (pixels.attrib["SizeT"], pixels.attrib["SizeZ"], pixels.attrib["SizeC"]) == ("2", "3", "2")
        names = [ch.attrib.get("Name") for ch in pixels if ch.tag.endswith("Channel")]
        assert names == ["Hoechst", "GFP"]

    expected_tzcyx = np.transpose(raw, (0, 2, 1, 3, 4))
    reopened = api.open_image(out)
    assert np.array_equal(api.to_numpy(reopened, hyperstack=True), expected_tzcyx)


def test_streaming_save_ome_tiff_rgb_and_o1_memory(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Streaming RGB Z-stack & O(single plane) peak RAM under `tracemalloc`."""
    rgb = np.zeros((4, 8, 10, 3), dtype=np.uint8)
    for z in range(4):
        rgb[z, ..., 0] = 30 + z * 20
        rgb[z, ..., 1] = 120
        rgb[z, ..., 2] = 200 - z * 20

    src_rgb = tmp_path / "src_rgb.tif"
    tifffile.imwrite(str(src_rgb), rgb, photometric="rgb")
    out_rgb = tmp_path / "stream_rgb.ome.tif"
    monkeypatch.setattr(
        writers,
        "_extract_5d_planes",
        lambda _imp: (_ for _ in ()).throw(AssertionError("_extract_5d_planes must not be called")),
    )
    with open_virtual_tiff(src_rgb, cache_size=2) as virt_rgb:
        assert virt_rgb.image_type == COLOR_RGB
        writers.save_ome_tiff(virt_rgb, out_rgb)
    assert np.array_equal(api.to_numpy(api.open_image(out_rgb)), rgb)

    # Now verify O(single plane) peak allocation when streaming a 20 MB stack.
    n_slices, h, w = 40, 512, 512  # ~20 MB uint16
    big_src = tmp_path / "big_src.tif"
    plane = np.arange(h * w, dtype=np.uint16).reshape(h, w)
    with tifffile.TiffWriter(str(big_src)) as tw:
        for i in range(n_slices):
            tw.write((plane + i).astype(np.uint16), photometric="minisblack", contiguous=True)

    big_out = tmp_path / "big_stream.ome.tif"
    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        with open_virtual_tiff(big_src, cache_size=2) as virt_big:
            writers.save_ome_tiff(virt_big, big_out)
        _cur, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < 8 * 1024 * 1024, f"streaming peak allocation too high: {peak / (1024 * 1024):.2f} MB"
    with tifffile.TiffFile(str(big_out)) as tf:
        assert tf.is_ome and tf.series[0].shape == (40, 512, 512)


# ---------------------------------------------------------------------------
# 3. `ZarrVirtualStack` & `open_virtual_zarr` (Zarr v2/v3, LRU cache, zero full-alloc)
# ---------------------------------------------------------------------------
def test_zarr_virtual_stack_v2_chunk_aligned_lru_hits_and_misses(tmp_path: pathlib.Path) -> None:
    """Zarr v2 reads zero chunks at open and tracks chunk-aligned LRU cache hits/misses."""
    # Shape: (Z=3, Y=12, X=16), chunks: (1, 6, 8) -> 4 chunks per plane, 12 chunks total
    vol = np.arange(3 * 12 * 16, dtype=np.uint16).reshape(3, 12, 16)
    store = _make_v2_zarr(
        tmp_path / "v2.ome.zarr",
        vol,
        chunks=(1, 6, 8),
        axes_meta=[
            {"name": "z", "type": "space", "unit": "micrometer"},
            {"name": "y", "type": "space", "unit": "micrometer"},
            {"name": "x", "type": "space", "unit": "micrometer"},
        ],
        scale=[2.0, 0.5, 0.5],
        compressor={"id": "zlib", "level": 3},
        order="F",
    )

    with open_virtual_zarr(store, cache_size=4) as imp:
        stack = imp.planes
        assert isinstance(stack, ZarrVirtualStack)
        assert isinstance(imp, VirtualImagePlus)
        assert imp.is_virtual() is True
        assert stack.is_virtual() is True
        assert imp.image_type == GRAY16
        assert (imp.width, imp.height, imp.n_slices) == (16, 12, 3)
        assert imp.calibration.pixel_width == pytest.approx(0.5)
        assert imp.calibration.pixel_depth == pytest.approx(2.0)
        assert imp.calibration.unit == "µm"

        # Zero chunks decoded at open!
        assert stack.cache_misses == 0
        assert stack.cache_hits == 0
        assert stack.cached_chunks() == ()

        # Reading plane z=1 reads only the 4 intersecting chunks (1, :, :)
        p1 = stack.plane(0, 1, 0)
        assert np.array_equal(p1, vol[1])
        assert stack.cache_misses == 4
        assert stack.cache_hits == 0
        assert len(stack.cached_chunks()) == 4
        assert all(idx[0] == 1 for idx in stack.cached_chunks())

        # Re-reading plane z=1 hits all 4 chunks with 0 new misses
        p1_again = stack.get_pixels(2)
        assert np.array_equal(p1_again, vol[1])
        assert stack.cache_misses == 4
        assert stack.cache_hits == 4

        # Reading z=0 and z=2 evicts z=1 chunks while keeping cache bounded to cache_size=4
        assert np.array_equal(stack.plane(0, 0, 0), vol[0])
        assert len(stack.cached_chunks()) == 4
        assert np.array_equal(stack.plane(0, 2, 0), vol[2])
        assert len(stack.cached_chunks()) == 4
        assert all(idx[0] == 2 for idx in stack.cached_chunks())

        # Shrinking cache_size evicts oldest entries; clear_cache empties it
        stack.cache_size = 2
        assert len(stack.cached_chunks()) == 2
        stack.clear_cache()
        assert stack.cached_chunks() == ()

    assert stack.closed is True
    with pytest.raises(ValueError, match="closed"):
        stack.plane(0, 0, 0)


def test_zarr_virtual_stack_v3_transpose_edge_chunks_and_levels(tmp_path: pathlib.Path) -> None:
    """Zarr v3 supports OME-NGFF v0.5 levels, transpose codec, gzip, and edge chunks."""
    lvl0 = (np.arange(2 * 5 * 7, dtype=np.float32).reshape(2, 5, 7) * 0.5) - 3.0
    lvl1 = (np.arange(2 * 2 * 3, dtype=np.float32).reshape(2, 2, 3) * 1.0)
    store = tmp_path / "v3_pyr.ome.zarr"
    _make_v3_zarr(
        store,
        lvl0,
        chunks=(1, 2, 3),
        axes_meta=[
            {"name": "z", "type": "space", "unit": "micrometer"},
            {"name": "y", "type": "space", "unit": "micrometer"},
            {"name": "x", "type": "space", "unit": "micrometer"},
        ],
        scale=[2.0, 0.25, 0.25],
        transpose_order=[0, 2, 1],
        use_gzip=True,
    )
    # Add level 1 array and update group datasets
    _make_v3_zarr(store / "1", lvl1, chunks=(1, 2, 3), use_gzip=False)
    group_meta = json.loads((store / "zarr.json").read_text(encoding="utf-8"))
    group_meta["attributes"]["ome"]["multiscales"][0]["datasets"].append(
        {"path": "1", "coordinateTransformations": [{"type": "scale", "scale": [2.0, 0.5, 0.5]}]}
    )
    (store / "zarr.json").write_text(json.dumps(group_meta), encoding="utf-8")

    with open_virtual_zarr(store, level=0, cache_size=8) as imp0:
        assert imp0.image_type == GRAY32
        assert (imp0.width, imp0.height, imp0.n_slices) == (7, 5, 2)
        assert imp0.planes.cache_misses == 0
        assert np.allclose(imp0.planes.plane(0, 0, 0), lvl0[0])
        assert np.allclose(imp0.planes.plane(0, 1, 0), lvl0[1])

    with open_virtual_zarr(store, level=1, cache_size=8) as imp1:
        assert (imp1.width, imp1.height, imp1.n_slices) == (3, 2, 2)
        assert imp1.calibration.pixel_width == pytest.approx(0.5)
        assert np.allclose(api.to_numpy(imp1), lvl1)


def test_zarr_virtual_stack_missing_chunks_and_rgb_and_external_fallback(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing chunks stay fill_value, RGB sample axis works, and external zarr fallback is lazy."""
    # Sparse Zarr v2 with 1 missing chunk
    store = tmp_path / "sparse.zarr"
    store.mkdir()
    (store / ".zarray").write_text(
        json.dumps(
            {
                "zarr_format": 2,
                "shape": [4, 6],
                "chunks": [2, 3],
                "dtype": "|u1",
                "compressor": None,
                "filters": None,
                "fill_value": 42,
                "order": "C",
            }
        ),
        encoding="utf-8",
    )
    (store / "0.1").write_bytes(np.full((2, 3), 99, dtype=np.uint8).tobytes())

    with open_virtual_zarr(store) as imp:
        assert imp.image_type == GRAY8
        plane = imp.planes.plane(0, 0, 0)
        assert np.array_equal(plane[:2, :3], np.full((2, 3), 42, dtype=np.uint8))
        assert np.array_equal(plane[:2, 3:], np.full((2, 3), 99, dtype=np.uint8))
        assert np.array_equal(plane[2:, :], np.full((2, 6), 42, dtype=np.uint8))

    # RGB sample axis (Y, X, S)
    rgb = np.zeros((6, 8, 3), dtype=np.uint8)
    rgb[..., 0] = 10
    rgb[..., 1] = 20
    rgb[..., 2] = 30
    rgb_store = _make_v2_zarr(
        tmp_path / "rgb.ome.zarr",
        rgb,
        chunks=(3, 4, 3),
        axes_meta=[
            {"name": "y", "type": "space"},
            {"name": "x", "type": "space"},
            {"name": "s", "type": "channel"},
        ],
    )
    with open_virtual_zarr(rgb_store) as imp_rgb:
        assert imp_rgb.image_type == COLOR_RGB
        assert np.array_equal(api.to_numpy(imp_rgb), rgb)

    # Unsupported codec with mocked external zarr fallback (must slice chunks lazily, never np.asarray(root))
    zfp_store = tmp_path / "zfp.zarr"
    zfp_store.mkdir()
    (zfp_store / ".zarray").write_text(
        json.dumps(
            {
                "zarr_format": 2,
                "shape": [2, 6, 8],
                "chunks": [1, 3, 4],
                "dtype": "<u2",
                "compressor": {"id": "zfp"},
                "filters": None,
                "fill_value": 0,
                "order": "C",
            }
        ),
        encoding="utf-8",
    )

    sliced_requests: list[Any] = []
    backing = np.arange(2 * 6 * 8, dtype=np.uint16).reshape(2, 6, 8)

    class _MockZarrArray:
        shape = (2, 6, 8)
        chunks = (1, 3, 4)
        dtype = np.dtype("<u2")
        fill_value = 0

        def __getitem__(self, key: Any) -> np.ndarray:
            sliced_requests.append(key)
            return backing[key]

        def __array__(self, *args: Any, **kwargs: Any) -> np.ndarray:
            raise AssertionError("full-array materialization must never be called")

    mock_zarr = types.ModuleType("zarr")
    mock_zarr.open = lambda _path, mode="r": _MockZarrArray()  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zarr", mock_zarr)

    with open_virtual_zarr(zfp_store, cache_size=4) as imp_ext:
        assert sliced_requests == []
        p0 = imp_ext.planes.plane(0, 0, 0)
        assert np.array_equal(p0, backing[0])
        assert len(sliced_requests) == 4  # 1 * 2 * 2 chunks only for z=0


def test_open_virtual_zarr_over_http_url_lazy_chunks_and_lru(tmp_path: pathlib.Path) -> None:
    """`open_virtual_zarr` over HTTP reads only metadata on open and fetches intersecting chunks lazily."""
    vol = np.arange(3 * 8 * 10, dtype=np.uint16).reshape(3, 8, 10)
    store_root = tmp_path / "srv"
    _make_v2_zarr(
        store_root / "sample.ome.zarr",
        vol,
        chunks=(1, 4, 5),
        axes_meta=[
            {"name": "z", "type": "space", "unit": "micrometer"},
            {"name": "y", "type": "space", "unit": "micrometer"},
            {"name": "x", "type": "space", "unit": "micrometer"},
        ],
        scale=[2.0, 0.5, 0.5],
        compressor={"id": "zlib", "level": 3},
    )

    requested_paths: list[str] = []

    class _Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(store_root), **kwargs)

        def do_GET(self) -> None:
            requested_paths.append(self.path)
            super().do_GET()

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        url = f"http://127.0.0.1:{port}/sample.ome.zarr"
        with open_virtual_zarr(url, level=0, cache_size=4) as imp:
            assert isinstance(imp, VirtualImagePlus)
            assert isinstance(imp.planes, ZarrVirtualStack)
            assert imp.is_virtual() is True
            assert (imp.width, imp.height, imp.n_slices) == (10, 8, 3)
            assert imp.calibration.pixel_width == pytest.approx(0.5)
            assert imp.calibration.pixel_depth == pytest.approx(2.0)

            # Only JSON metadata files should be requested at open; zero chunk files fetched.
            assert requested_paths
            assert all(
                p.endswith((".zgroup", ".zarray", ".zattrs", "zarr.json"))
                for p in requested_paths
            ), f"Unexpected non-metadata GETs on open: {requested_paths}"

            requested_paths.clear()
            p1 = imp.planes.plane(0, 1, 0)
            assert np.array_equal(p1, vol[1])
            assert sorted(requested_paths) == [
                "/sample.ome.zarr/0/1.0.0",
                "/sample.ome.zarr/0/1.0.1",
                "/sample.ome.zarr/0/1.1.0",
                "/sample.ome.zarr/0/1.1.1",
            ]
            assert imp.planes.cache_misses == 4

            # Second access to plane z=1 hits LRU cache with zero HTTP requests.
            requested_paths.clear()
            p1_cached = imp.planes.plane(0, 1, 0)
            assert np.array_equal(p1_cached, vol[1])
            assert requested_paths == []
            assert imp.planes.cache_hits == 4
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


def test_virtual_stack_and_writers_import_zero_qt() -> None:
    """Importing `pyfiji.ext.virtual_stack` and `pyfiji.ext.writers` never loads `PySide6`."""
    code = (
        "import sys\n"
        "import pyfiji.ext.virtual_stack\n"
        "import pyfiji.ext.writers\n"
        "assert 'PySide6' not in sys.modules, f'PySide6 loaded: {list(sys.modules)}'\n"
        "assert 'shiboken6' not in sys.modules\n"
    )
    res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert res.returncode == 0, res.stderr
