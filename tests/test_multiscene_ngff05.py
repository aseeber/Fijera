"""Tests for M2A: multi-scene vendor readers, header-only inspect, OME-NGFF v0.5 codecs, HCS plates, and remote URLs."""
from __future__ import annotations

import functools
import gzip
import http.server
import json
import pathlib
import socketserver
import struct
import subprocess
import sys
import threading
import types
import zlib
from contextlib import contextmanager, nullcontext
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
import tifffile
from PIL import Image

from pyfiji import api
from pyfiji.ext import readers, virtual_stack, zarr_writer
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import ImagePlus


def _must_not_decode(*_args: Any, **_kwargs: Any) -> Any:
    raise AssertionError("pixel decoding must not run during header-only inspection or scene listing")


# ---------------------------------------------------------------------------
# Hand-built Zarr v3 sharding_indexed / crc32c / blosc encoders (independent of reader)
# ---------------------------------------------------------------------------
def _encode_crc32c(payload: bytes) -> bytes:
    poly = 0x82F63B78
    crc = 0xFFFFFFFF
    for b in payload:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ poly if (crc & 1) else (crc >> 1)
    return payload + struct.pack("<I", crc ^ 0xFFFFFFFF)


def _encode_shard(
    shard_arr: np.ndarray,
    inner_shape: tuple[int, ...],
    *,
    inner_compress: str | None = None,
    inner_transpose: tuple[int, ...] | None = None,
    index_crc32c: bool = True,
    index_location: str = "end",
    skip_inner: set[tuple[int, ...]] | None = None,
) -> bytes:
    grid_shape = tuple(s // c for s, c in zip(shard_arr.shape, inner_shape, strict=True))
    index_arr = np.full((*grid_shape, 2), 0xFFFFFFFFFFFFFFFF, dtype="<u8")
    chunks_buf = bytearray()
    header_placeholder = 0
    if index_location == "start":
        index_size = int(np.prod(grid_shape)) * 16 + (4 if index_crc32c else 0)
        header_placeholder = index_size
        chunks_buf.extend(b"\x00" * index_size)

    for idx in np.ndindex(grid_shape):
        if skip_inner and idx in skip_inner:
            continue
        sl = tuple(slice(k * c, (k + 1) * c) for k, c in zip(idx, inner_shape, strict=True))
        block = np.ascontiguousarray(shard_arr[sl])
        if inner_transpose is not None:
            block = np.ascontiguousarray(np.transpose(block, inner_transpose))
        raw = block.astype("<u2" if block.dtype == np.uint16 else block.dtype).tobytes()
        if inner_compress == "gzip":
            raw = gzip.compress(raw)
        elif inner_compress == "crc32c":
            raw = _encode_crc32c(raw)
        offset = len(chunks_buf)
        chunks_buf.extend(raw)
        index_arr[(*idx, 0)] = offset
        index_arr[(*idx, 1)] = len(raw)

    idx_bytes = index_arr.tobytes(order="C")
    if index_crc32c:
        idx_bytes = _encode_crc32c(idx_bytes)

    if index_location == "start":
        assert len(idx_bytes) == header_placeholder
        chunks_buf[:header_placeholder] = idx_bytes
        return bytes(chunks_buf)
    return bytes(chunks_buf) + idx_bytes


def _encode_blosc1_zlib(
    raw: bytes,
    *,
    typesize: int = 2,
    shuffle: bool = True,
    memcpy: bool = False,
    blocksize: int | None = None,
) -> bytes:
    nbytes = len(raw)
    if memcpy:
        cbytes = 16 + nbytes
        header = struct.pack("<4B3I", 2, 1, 0x02 | (3 << 5), typesize, nbytes, nbytes, cbytes)
        return header + raw

    bs = blocksize or nbytes
    nblocks = max(1, (nbytes + bs - 1) // bs)
    flags = (3 << 5) | (0x01 if shuffle else 0x10)
    bstarts: list[int] = []
    body = bytearray()
    base_offset = 16 + 4 * nblocks
    for j in range(nblocks):
        bstarts.append(base_offset + len(body))
        block = raw[j * bs : (j + 1) * bs]
        if shuffle and typesize > 1 and (len(block) % typesize == 0):
            n_elems = len(block) // typesize
            arr = np.frombuffer(block, dtype=np.uint8).reshape(n_elems, typesize)
            streams = [np.ascontiguousarray(arr[:, s]).tobytes() for s in range(typesize)]
        else:
            streams = [block]
        for st in streams:
            comp = zlib.compress(st)
            body.extend(struct.pack("<i", len(comp)))
            body.extend(comp)
    cbytes = base_offset + len(body)
    header = struct.pack("<4B3I", 2, 1, flags, typesize, nbytes, bs, cbytes)
    bstarts_bytes = struct.pack(f"<{nblocks}i", *bstarts)
    return header + bstarts_bytes + bytes(body)


def _write_multiseries_ome_tiff(path: pathlib.Path) -> tuple[np.ndarray, np.ndarray]:
    s0 = np.arange(2 * 6 * 8, dtype=np.uint16).reshape(2, 6, 8)
    s1 = (np.arange(10 * 12, dtype=np.uint8).reshape(10, 12) + 5).astype(np.uint8)
    ome_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Image ID="Image:0" Name="SeriesAlpha">'
        '<Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint16" '
        'SizeX="8" SizeY="6" SizeC="1" SizeZ="2" SizeT="1" '
        'PhysicalSizeX="0.25" PhysicalSizeXUnit="um" PhysicalSizeY="0.25" PhysicalSizeYUnit="um">'
        '<Channel ID="Channel:0:0" Name="DAPI"/><TiffData IFD="0" PlaneCount="2"/>'
        "</Pixels></Image>"
        '<Image ID="Image:1" Name="SeriesBeta">'
        '<Pixels ID="Pixels:1" DimensionOrder="XYCZT" Type="uint8" '
        'SizeX="12" SizeY="10" SizeC="1" SizeZ="1" SizeT="1" '
        'PhysicalSizeX="0.5" PhysicalSizeXUnit="um" PhysicalSizeY="0.5" PhysicalSizeYUnit="um">'
        '<Channel ID="Channel:1:0" Name="Brightfield"/><TiffData IFD="2" PlaneCount="1"/>'
        "</Pixels></Image></OME>"
    )
    with tifffile.TiffWriter(str(path), ome=False) as tw:
        tw.write(s0, description=ome_xml, photometric="minisblack")
        tw.write(s1, photometric="minisblack")
    return s0, s1


# ---------------------------------------------------------------------------
# 1. Multi-series OME-TIFF & scene selection
# ---------------------------------------------------------------------------
def test_multiseries_ome_tiff_list_inspect_and_scene_selection(tmp_path: pathlib.Path) -> None:
    p = tmp_path / "multi.ome.tif"
    s0, s1 = _write_multiseries_ome_tiff(p)

    scenes = readers.list_scenes(p)
    assert len(scenes) == 2
    assert scenes[0]["index"] == 0 and scenes[0]["name"] == "SeriesAlpha"
    assert scenes[0]["dims"] == {"x": 8, "y": 6, "z": 2, "c": 1, "t": 1}
    assert scenes[1]["index"] == 1 and scenes[1]["name"] == "SeriesBeta"
    assert scenes[1]["dims"] == {"x": 12, "y": 10, "z": 1, "c": 1, "t": 1}

    meta = readers.inspect_metadata(p)
    assert meta["series_count"] == 2
    assert len(meta["scenes"]) == 2

    # Default scene=None opens series 0
    imp_default = readers.open_ome_tiff_series(p)
    assert (imp_default.width, imp_default.height, imp_default.n_slices) == (8, 6, 2)
    np.testing.assert_array_equal(api.to_numpy(imp_default), s0)

    # Select by index or exact scene name, or position alias
    imp1_idx = readers.open_ome_tiff_series(p, scene=1)
    assert (imp1_idx.width, imp1_idx.height) == (12, 10)
    assert imp1_idx.calibration.pixel_width == pytest.approx(0.5)
    assert imp1_idx.get_prop("OME.ChannelNames") == "Brightfield"
    np.testing.assert_array_equal(api.to_numpy(imp1_idx), s1)

    imp1_name = readers.open_extra(p, position="SeriesBeta")
    assert imp1_name is not None
    np.testing.assert_array_equal(api.to_numpy(imp1_name), s1)

    with pytest.raises(ValueError, match="Conflicting"):
        readers.open_ome_tiff_series(p, scene=0, position=1)
    with pytest.raises(ValueError, match="out of range"):
        readers.open_ome_tiff_series(p, scene=5)
    with pytest.raises(ValueError, match="not found"):
        readers.open_ome_tiff_series(p, scene="MissingSeries")


# ---------------------------------------------------------------------------
# 2. Header-only inspect + multi-scene ND2 / CZI / LIF
# ---------------------------------------------------------------------------
def test_nd2_header_only_inspect_list_scenes_and_position_selection(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    nd2_path = tmp_path / "positions.nd2"
    nd2_path.write_bytes(b"ND2")

    cube = np.arange(3 * 2 * 2 * 4 * 5, dtype=np.uint16).reshape(3, 2, 2, 4, 5)

    class _FakeND2:
        def __init__(self, path: str) -> None:
            self.sizes = {"P": 3, "Z": 2, "C": 2, "Y": 4, "X": 5}
            self.shape = cube.shape
            self.dtype = np.dtype(np.uint16)
            self.position_names = ["WellA", "WellB", "WellC"]
            self.metadata = SimpleNamespace(
                channels=[
                    SimpleNamespace(channel=SimpleNamespace(name="Hoechst")),
                    SimpleNamespace(channel=SimpleNamespace(name="Alexa488")),
                ]
            )

        def __enter__(self) -> _FakeND2:
            return self

        def __exit__(self, *exc: Any) -> None:
            return None

        def voxel_size(self) -> Any:
            return SimpleNamespace(x=0.2, y=0.2, z=1.0)

        def asarray(self) -> np.ndarray:
            return cube

    class _NoPixelND2(_FakeND2):
        def asarray(self) -> np.ndarray:
            return _must_not_decode()

    monkeypatch.setitem(sys.modules, "nd2", SimpleNamespace(ND2File=_NoPixelND2))
    meta = readers.inspect_metadata(nd2_path)
    assert meta["format"] == "ND2"
    assert meta["series_count"] == 3
    assert meta["dtype"] == "uint16"
    assert meta["channels"] == ["Hoechst", "Alexa488"]
    assert [s["name"] for s in meta["scenes"]] == ["WellA", "WellB", "WellC"]
    assert readers.list_scenes(nd2_path)[1]["dims"] == {"x": 5, "y": 4, "z": 2, "c": 2, "t": 1}

    monkeypatch.setitem(sys.modules, "nd2", SimpleNamespace(ND2File=_FakeND2))
    with pytest.raises(ValueError, match=r"P.*3"):
        readers.open_nd2(nd2_path)

    imp_b = readers.open_nd2(nd2_path, position="WellB")
    assert (imp_b.n_slices, imp_b.n_channels, imp_b.height, imp_b.width) == (2, 2, 4, 5)
    np.testing.assert_array_equal(api.to_numpy(imp_b, hyperstack=True)[0], cube[1])

    imp_c = readers.open_nd2(nd2_path, scene=2, position=2)
    np.testing.assert_array_equal(api.to_numpy(imp_c, hyperstack=True)[0], cube[2])


def test_czi_header_only_inspect_and_multiscene_pylibczi_and_czifile(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    czi_path = tmp_path / "multi.czi"
    czi_path.write_bytes(b"ZISRAWFILE\x00\x00")
    xml_meta = (
        "<ImageDocument><Metadata><Information><Image>"
        "<PixelType>Gray16</PixelType>"
        "<Dimensions>"
        "<Channels><Channel Id='Channel:0' Name='DAPI'/><Channel Id='Channel:1' Name='GFP'/></Channels>"
        "<S><Scenes><Scene Index='0' Name='ROI_One'/><Scene Index='1' Name='ROI_Two'/></Scenes></S>"
        "</Dimensions></Image></Information>"
        "<Scaling><Items>"
        '<Distance Id="X"><Value>3.0e-07</Value></Distance>'
        '<Distance Id="Y"><Value>3.0e-07</Value></Distance>'
        '<Distance Id="Z"><Value>1.0e-06</Value></Distance>'
        "</Items></Scaling></Metadata></ImageDocument>"
    )

    # 1. pylibCZIrw path: header-only inspect never calls read()
    class _FakePyCziDoc:
        scenes_bounding_rectangle = {0: (0, 0, 6, 4), 1: (100, 0, 6, 4)}
        total_bounding_box = {"S": (0, 2), "T": (0, 1), "Z": (0, 1), "C": (0, 2), "Y": (0, 4), "X": (0, 6)}
        raw_metadata = xml_meta

        def __enter__(self) -> _FakePyCziDoc:
            return self

        def __exit__(self, *exc: Any) -> None:
            return None

        def enumerate_subblocks_subset(self, collect: Any, only_layer0: bool = True) -> None:
            for s in (0, 1):
                for c in (0, 1):
                    collect(
                        0,
                        SimpleNamespace(
                            coordinate={"S": s, "T": 0, "Z": 0, "C": c},
                            logicalRect=(s * 100, 0, 6, 4),
                            physicalSize=(6, 4),
                            pyramidType=0,
                        ),
                    )

        def read(self, **kwargs: Any) -> np.ndarray:
            scene_val = kwargs.get("scene", 0)
            c_val = (kwargs.get("plane") or {}).get("C", 0)
            return np.full((4, 6, 1), 100 * scene_val + c_val + 1, dtype=np.uint16)

    class _NoReadPyCziDoc(_FakePyCziDoc):
        def read(self, **kwargs: Any) -> np.ndarray:
            return _must_not_decode()

    monkeypatch.setitem(sys.modules, "pylibCZIrw", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", SimpleNamespace(open_czi=lambda _: _NoReadPyCziDoc()))
    meta = readers.inspect_metadata(czi_path)
    assert meta["format"] == "CZI"
    assert meta["series_count"] == 2
    assert meta["dtype"] == "uint16"
    assert meta["channels"] == ["DAPI", "GFP"]
    assert [s["name"] for s in meta["scenes"]] == ["ROI_One", "ROI_Two"]

    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", SimpleNamespace(open_czi=lambda _: _FakePyCziDoc()))
    with pytest.raises(ValueError, match="2 scenes"):
        readers.open_czi(czi_path)
    imp_s1 = readers.open_czi(czi_path, scene="ROI_Two")
    assert int(imp_s1.planes.plane(0, 0, 1)[0, 0]) == 102

    # 2. czifile scene API path
    s0_arr = np.full((2, 4, 6), 11, dtype=np.uint16)
    s1_arr = np.full((2, 4, 6), 22, dtype=np.uint16)

    def _czi_entry(c: int) -> SimpleNamespace:
        return SimpleNamespace(
            dims=("C", "Y", "X"),
            start=(c, 0, 0),
            shape=(1, 4, 6),
            stored_shape=(1, 4, 6),
            mosaic_index=0,
        )

    sc0 = SimpleNamespace(
        dims=("C", "Y", "X"),
        shape=(2, 4, 6),
        levels=[SimpleNamespace(directory_entries=[_czi_entry(0), _czi_entry(1)])],
        asarray=lambda: s0_arr,
    )
    sc1 = SimpleNamespace(
        dims=("C", "Y", "X"),
        shape=(2, 4, 6),
        levels=[SimpleNamespace(directory_entries=[_czi_entry(0), _czi_entry(1)])],
        asarray=lambda: s1_arr,
    )
    cf = SimpleNamespace(
        scenes={0: sc0, 1: sc1},
        dtype=np.dtype(np.uint16),
        metadata=lambda: xml_meta,
    )
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", None)
    monkeypatch.setitem(sys.modules, "czifile", SimpleNamespace(CziFile=lambda _: nullcontext(cf)))
    imp_cz_s1 = readers.open_czi(czi_path, position=1)
    assert int(imp_cz_s1.planes.plane(0, 0, 0)[0, 0]) == 22


def test_lif_header_only_inspect_and_multiscene_selection(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lif_path = tmp_path / "multi.lif"
    lif_path.write_bytes(b"LIF")

    class _FakeLifImg:
        def __init__(self, idx: int, name: str, w: int, h: int) -> None:
            self._idx = idx
            self.name = name
            self.dims = SimpleNamespace(x=w, y=h, z=1, t=1, m=1)
            self.channels = 1
            self.scale = (2.0, 2.0)
            self.bit_depth = (8,)

        def get_frame(self, z: int = 0, t: int = 0, c: int = 0) -> Image.Image:
            arr = np.full((self.dims.y, self.dims.x), (self._idx + 1) * 30, dtype=np.uint8)
            return Image.fromarray(arr, mode="L")

    class _NoFrameLifImg(_FakeLifImg):
        def get_frame(self, z: int = 0, t: int = 0, c: int = 0) -> Image.Image:
            return _must_not_decode()

    class _FakeLif:
        def __init__(self, path: str, *, allow_frames: bool = True) -> None:
            cls = _FakeLifImg if allow_frames else _NoFrameLifImg
            self._imgs = [cls(0, "FieldA", 6, 4), cls(1, "FieldB", 8, 5)]
            self.num_images = 2
            self.image_list = [
                {"name": "FieldA", "dims": {"x": 6, "y": 4, "z": 1, "t": 1}, "channels": 1},
                {"name": "FieldB", "dims": {"x": 8, "y": 5, "z": 1, "t": 1}, "channels": 1},
            ]

        def get_image(self, idx: int) -> _FakeLifImg:
            return self._imgs[idx]

    fake_rl = types.ModuleType("readlif")
    fake_rl_r = types.ModuleType("readlif.reader")
    fake_rl_r.LifFile = lambda p: _FakeLif(p, allow_frames=False)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "readlif", fake_rl)
    monkeypatch.setitem(sys.modules, "readlif.reader", fake_rl_r)

    meta = readers.inspect_metadata(lif_path)
    assert meta["format"] == "LIF"
    assert meta["series_count"] == 2
    assert meta["dtype"] == "uint8"
    assert [s["name"] for s in meta["scenes"]] == ["FieldA", "FieldB"]
    assert readers.list_scenes(lif_path)[1]["dims"] == {"x": 8, "y": 5, "z": 1, "c": 1, "t": 1}

    fake_rl_r.LifFile = lambda p: _FakeLif(p, allow_frames=True)  # type: ignore[attr-defined]
    with pytest.raises(ValueError, match="2 images"):
        readers.open_lif(lif_path)
    imp_b = readers.open_lif(lif_path, scene="FieldB")
    assert (imp_b.width, imp_b.height) == (8, 5)
    assert int(imp_b.plane()[0, 0]) == 60
    assert imp_b.get_prop("Scene.Name") == "FieldB"


# ---------------------------------------------------------------------------
# 3. Pure-Python Zarr v3 sharding_indexed / crc32c / zstd / blosc & zarr>=3
# ---------------------------------------------------------------------------
def test_pure_zarr_v3_crc32c_and_corruption_detection(tmp_path: pathlib.Path) -> None:
    arr = np.arange(12, dtype=np.uint16).reshape(3, 4)
    store = tmp_path / "crc.zarr"
    store.mkdir()
    meta = {
        "zarr_format": 3,
        "node_type": "array",
        "shape": [3, 4],
        "data_type": "uint16",
        "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": [3, 4]}},
        "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
        "fill_value": 0,
        "codecs": [
            {"name": "bytes", "configuration": {"endian": "little"}},
            {"name": "crc32c"},
        ],
    }
    (store / "zarr.json").write_text(json.dumps(meta), encoding="utf-8")
    chunk_file = store / "c" / "0" / "0"
    chunk_file.parent.mkdir(parents=True)
    valid_bytes = _encode_crc32c(arr.astype("<u2").tobytes())
    chunk_file.write_bytes(valid_bytes)

    np.testing.assert_array_equal(readers._read_pure_zarr_v3_array(store), arr)

    # Flip one bit in payload -> checksum mismatch
    bad = bytearray(valid_bytes)
    bad[0] ^= 0x01
    chunk_file.write_bytes(bytes(bad))
    with pytest.raises(ValueError, match="crc32c checksum mismatch"):
        readers._read_pure_zarr_v3_array(store)


@pytest.mark.parametrize("index_location", ["end", "start"])
@pytest.mark.parametrize("index_crc32c", [True, False])
def test_pure_zarr_v3_sharding_indexed_and_virtual_stack(
    tmp_path: pathlib.Path, index_location: str, index_crc32c: bool
) -> None:
    data = (np.arange(5 * 7, dtype=np.uint16).reshape(5, 7) * 3 + 10)
    # 2x2 grid of shards of shape (4, 4); inner chunks (2, 2); edge padding filled with 777
    padded = np.full((8, 8), 777, dtype=np.uint16)
    padded[:5, :7] = data

    store = tmp_path / f"shard_{index_location}_{index_crc32c}.ome.zarr"
    arr_dir = store / "0"
    arr_dir.mkdir(parents=True)
    root_doc = {
        "zarr_format": 3,
        "node_type": "group",
        "attributes": {
            "ome": {
                "version": "0.5",
                "multiscales": [
                    {
                        "version": "0.5",
                        "axes": [{"name": "y", "type": "space", "unit": "micrometer"}, {"name": "x", "type": "space", "unit": "micrometer"}],
                        "datasets": [{"path": "0", "coordinateTransformations": [{"type": "scale", "scale": [0.5, 0.5]}]}],
                    }
                ],
            }
        },
    }
    (store / "zarr.json").write_text(json.dumps(root_doc), encoding="utf-8")

    index_codecs: list[dict[str, Any]] = [{"name": "bytes", "configuration": {"endian": "little"}}]
    if index_crc32c:
        index_codecs.append({"name": "crc32c"})

    inner_codecs = [
        {"name": "transpose", "configuration": {"order": [1, 0]}},
        {"name": "bytes", "configuration": {"endian": "little"}},
        {"name": "gzip", "configuration": {"level": 5}},
    ]
    arr_doc = {
        "zarr_format": 3,
        "node_type": "array",
        "shape": [5, 7],
        "data_type": "uint16",
        "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": [4, 4]}},
        "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
        "fill_value": 55,
        "codecs": [
            {
                "name": "sharding_indexed",
                "configuration": {
                    "chunk_shape": [2, 2],
                    "codecs": inner_codecs,
                    "index_codecs": index_codecs,
                    "index_location": index_location,
                },
            }
        ],
    }
    (arr_dir / "zarr.json").write_text(json.dumps(arr_doc), encoding="utf-8")

    # Skip inner chunk (0, 0) in shard (0, 0) to verify missing inner chunk keeps fill_value=55!
    expected = data.copy()
    expected[:2, :2] = 55
    for si in range(2):
        for sj in range(2):
            shard_block = padded[si * 4 : (si + 1) * 4, sj * 4 : (sj + 1) * 4]
            skip = {(0, 0)} if (si, sj) == (0, 0) else None
            payload = _encode_shard(
                shard_block,
                (2, 2),
                inner_compress="gzip",
                inner_transpose=(1, 0),
                index_crc32c=index_crc32c,
                index_location=index_location,
                skip_inner=skip,
            )
            shard_file = arr_dir / "c" / str(si) / str(sj)
            shard_file.parent.mkdir(parents=True, exist_ok=True)
            shard_file.write_bytes(payload)

    imp = readers.open_zarr(store)
    np.testing.assert_array_equal(api.to_numpy(imp), expected)
    assert imp.calibration.pixel_width == pytest.approx(0.5)

    # Also verify ZarrVirtualStack reads sharding_indexed + crc32c lazily (using fill_value=0).
    arr_doc["fill_value"] = 0
    (arr_dir / "zarr.json").write_text(json.dumps(arr_doc), encoding="utf-8")
    expected_virt = data.copy()
    expected_virt[:2, :2] = 0
    with virtual_stack.open_virtual_zarr(store) as v_imp:
        assert v_imp.is_virtual()
        np.testing.assert_array_equal(api.to_numpy(v_imp), expected_virt)


def test_pure_zarr_blosc1_framing_and_zstd_mocked_runtime(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Force pure-Python Blosc1 framing even if optional blosc packages exist
    for mod in ("blosc", "blosc2", "numcodecs", "numcodecs.blosc", "imagecodecs"):
        monkeypatch.setitem(sys.modules, mod, None)

    arr = np.arange(24, dtype=np.uint16).reshape(4, 6)
    raw = arr.astype("<u2").tobytes()

    # 1. Blosc1 with zlib + byte shuffle in Zarr v2
    s_v2 = tmp_path / "blosc_v2.zarr"
    s_v2.mkdir()
    (s_v2 / ".zarray").write_text(
        json.dumps(
            {
                "zarr_format": 2,
                "shape": [4, 6],
                "chunks": [4, 6],
                "dtype": "<u2",
                "compressor": {"id": "blosc", "cname": "zlib", "clevel": 5, "shuffle": 1},
                "filters": None,
                "fill_value": 0,
                "order": "C",
            }
        ),
        encoding="utf-8",
    )
    (s_v2 / "0.0").write_bytes(_encode_blosc1_zlib(raw, typesize=2, shuffle=True, blocksize=16))
    np.testing.assert_array_equal(readers._read_pure_zarr_v2_array(s_v2), arr)

    # 2. Blosc1 memcpy mode in Zarr v3
    s_v3 = tmp_path / "blosc_v3.zarr"
    s_v3.mkdir()
    (s_v3 / "zarr.json").write_text(
        json.dumps(
            {
                "zarr_format": 3,
                "node_type": "array",
                "shape": [4, 6],
                "data_type": "uint16",
                "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": [4, 6]}},
                "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
                "fill_value": 0,
                "codecs": [
                    {"name": "bytes", "configuration": {"endian": "little"}},
                    {"name": "blosc", "configuration": {"cname": "zlib", "shuffle": "noshuffle"}},
                ],
            }
        ),
        encoding="utf-8",
    )
    c_file = s_v3 / "c" / "0" / "0"
    c_file.parent.mkdir(parents=True)
    c_file.write_bytes(_encode_blosc1_zlib(raw, typesize=2, memcpy=True))
    np.testing.assert_array_equal(readers._read_pure_zarr_v3_array(s_v3), arr)

    # 3. Mocked zstandard runtime for Zarr v3 zstd codec
    class _FakeZstdDecomp:
        def decompress(self, payload: bytes) -> bytes:
            return zlib.decompress(payload)

    fake_zstd = types.ModuleType("zstandard")
    fake_zstd.ZstdDecompressor = _FakeZstdDecomp  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zstandard", fake_zstd)

    s_zstd = tmp_path / "zstd_v3.zarr"
    s_zstd.mkdir()
    (s_zstd / "zarr.json").write_text(
        json.dumps(
            {
                "zarr_format": 3,
                "node_type": "array",
                "shape": [4, 6],
                "data_type": "uint16",
                "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": [4, 6]}},
                "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
                "fill_value": 0,
                "codecs": [
                    {"name": "bytes", "configuration": {"endian": "little"}},
                    {"name": "zstd", "configuration": {"level": 3}},
                ],
            }
        ),
        encoding="utf-8",
    )
    z_file = s_zstd / "c" / "0" / "0"
    z_file.parent.mkdir(parents=True)
    z_file.write_bytes(zlib.compress(raw))
    np.testing.assert_array_equal(readers._read_pure_zarr_v3_array(s_zstd), arr)


def test_save_ome_zarr_v3_with_mocked_zarr3_backend(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify `save_ome_zarr(..., zarr_format=3)` uses `zarr>=3` group/array APIs and `attributes.ome`."""

    class _V3Attrs(dict):
        def __init__(self, json_path: pathlib.Path, base_doc: dict[str, Any]) -> None:
            super().__init__()
            self._json_path = json_path
            self._base_doc = base_doc

        def __setitem__(self, key: str, value: Any) -> None:
            super().__setitem__(key, value)
            self._flush()

        def _flush(self) -> None:
            doc = dict(self._base_doc)
            doc["attributes"] = dict(self)
            self._json_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")

    class _V3Group:
        def __init__(self, root: pathlib.Path, zarr_format: int = 3) -> None:
            assert zarr_format == 3
            self._root = root
            self._root.mkdir(parents=True, exist_ok=True)
            base_doc = {"zarr_format": 3, "node_type": "group", "attributes": {}}
            (self._root / "zarr.json").write_text(json.dumps(base_doc), encoding="utf-8")
            self.attrs = _V3Attrs(self._root / "zarr.json", base_doc)

        def create_array(
            self,
            name: str,
            *,
            data: np.ndarray,
            chunks: Any = None,
            overwrite: bool = True,
            dimension_names: list[str] | None = None,
        ) -> Any:
            arr_dir = self._root / name
            arr_dir.mkdir(parents=True, exist_ok=True)
            c_shape = tuple(chunks) if chunks is not None else data.shape
            arr_meta = {
                "zarr_format": 3,
                "node_type": "array",
                "shape": list(data.shape),
                "data_type": np.dtype(data.dtype).name,
                "chunk_grid": {"name": "regular", "configuration": {"chunk_shape": list(c_shape)}},
                "chunk_key_encoding": {"name": "default", "configuration": {"separator": "/"}},
                "fill_value": 0,
                "codecs": [{"name": "bytes", "configuration": {"endian": "little"}}],
                "dimension_names": dimension_names,
            }
            (arr_dir / "zarr.json").write_text(json.dumps(arr_meta), encoding="utf-8")
            writer = zarr_writer._PureZarrArrayWriter(
                arr_dir,
                shape=data.shape,
                dtype=data.dtype,
                chunks=c_shape,
                zarr_format=3,
                dimension_names=dimension_names,
            )
            writer.write_full(data)
            return writer

    fake_zarr3 = types.ModuleType("zarr")
    fake_zarr3.__version__ = "3.1.0"  # type: ignore[attr-defined]
    fake_zarr3.open_group = lambda path, mode="w", zarr_format=3: _V3Group(pathlib.Path(path), zarr_format=zarr_format)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "zarr", fake_zarr3)

    arr = np.arange(2 * 8 * 10, dtype=np.uint16).reshape(2, 8, 10)
    imp = api.from_numpy(arr, title="z3")
    out = tmp_path / "ngff05_mocked.ome.zarr"
    zarr_writer.save_ome_zarr(imp, out, pyramid_levels=2, zarr_format=3)

    root_doc = json.loads((out / "zarr.json").read_text(encoding="utf-8"))
    assert root_doc["attributes"]["ome"]["version"] == "0.5"
    reopened = readers.open_zarr(out, level=0)
    np.testing.assert_array_equal(api.to_numpy(reopened), arr)


# ---------------------------------------------------------------------------
# 4. HCS Plate Round-Trip (v0.4 and v0.5) + list_scenes
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("zarr_format,expected_ver", [(2, "0.4"), (3, "0.5")])
def test_hcs_plate_roundtrip_and_list_scenes(
    tmp_path: pathlib.Path, zarr_format: int, expected_ver: str
) -> None:
    cal = Calibration()
    cal.pixel_width = 0.325
    cal.pixel_height = 0.325
    cal.set_unit("µm")

    a1_f0 = api.from_numpy(np.full((8, 10), 11, dtype=np.uint8), title="A1_0", calibration=cal)
    a1_f1 = api.from_numpy(np.full((8, 10), 22, dtype=np.uint8), title="A1_1", calibration=cal)
    b2_f0 = api.from_numpy(np.full((8, 10), 33, dtype=np.uint8), title="B2_0", calibration=cal)

    plate_path = tmp_path / f"screen_v{zarr_format}.ome.zarr"
    written = zarr_writer.save_ome_zarr_plate(
        {("A", "1"): [a1_f0, a1_f1], ("B", "2"): b2_f0},
        plate_path,
        plate_name="DrugScreen",
        zarr_format=zarr_format,
        pyramid_levels=2,
    )
    assert written == plate_path

    scenes = readers.list_scenes(plate_path)
    assert [s["name"] for s in scenes] == ["A/1/0", "A/1/1", "B/2/0"]
    assert scenes[0]["shape"] == [8, 10]

    meta = readers.inspect_metadata(plate_path)
    assert meta["ome_zarr_version"] == expected_ver
    assert meta["series_count"] == 3

    all_wells = readers.open_ome_zarr_plate(plate_path)
    assert isinstance(all_wells, dict)
    assert list(all_wells.keys()) == ["A/1/0", "A/1/1", "B/2/0"]
    assert int(api.to_numpy(all_wells["A/1/0"])[0, 0]) == 11
    assert int(api.to_numpy(all_wells["A/1/1"])[0, 0]) == 22
    assert int(api.to_numpy(all_wells["B/2/0"])[0, 0]) == 33

    # Single well/field at pyramid level 1
    single = readers.open_ome_zarr_plate(plate_path, row="A", column="1", field=1, level=1)
    assert isinstance(single, ImagePlus)
    assert (single.width, single.height) == (5, 4)
    assert int(api.to_numpy(single)[0, 0]) == 22
    assert single.calibration.pixel_width == pytest.approx(0.65)

    # open_zarr on plate requires scene=
    with pytest.raises(ValueError, match="HCS plate"):
        readers.open_zarr(plate_path)
    imp_via_scene = readers.open_zarr(plate_path, scene="B/2/0")
    assert int(api.to_numpy(imp_via_scene)[0, 0]) == 33

    with pytest.raises(FileExistsError):
        zarr_writer.save_ome_zarr_plate({("A", "1"): a1_f0}, plate_path, overwrite=False)
    with pytest.raises(ValueError, match="not found"):
        readers.open_ome_zarr_plate(plate_path, row="Z", column="9")


# ---------------------------------------------------------------------------
# 5. Remote .ome.zarr URLs (HTTP server + mocked s3:// / gs://)
# ---------------------------------------------------------------------------
@contextmanager
def _serve_directory(root: pathlib.Path):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))

    class _QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(root), **kwargs)

        def log_message(self, format: str, *args: Any) -> None:
            return None

    class _ThreadedServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True

    del handler
    server = _ThreadedServer(("127.0.0.1", 0), _QuietHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


def test_is_ome_zarr_url() -> None:
    assert readers.is_ome_zarr_url("https://example.org/data/sample.ome.zarr")
    assert readers.is_ome_zarr_url("http://127.0.0.1:8080/bucket/img.zarr/?token=abc")
    assert readers.is_ome_zarr_url("s3://my-bucket/idr0062/6001240.ome.zarr")
    assert readers.is_ome_zarr_url("gs://public-data/cells.ome.zarr/")
    assert not readers.is_ome_zarr_url("https://example.org/blobs.tif")
    assert not readers.is_ome_zarr_url("file:///tmp/sample.ome.zarr")
    assert not readers.is_ome_zarr_url("/tmp/sample.ome.zarr")


def test_remote_http_ome_zarr_and_plate(tmp_path: pathlib.Path) -> None:
    cube = np.arange(2 * 6 * 8, dtype=np.uint16).reshape(2, 6, 8)
    cal = Calibration()
    cal.pixel_width = 0.4
    cal.pixel_height = 0.4
    cal.pixel_depth = 1.2
    cal.set_unit("µm")
    imp = api.from_numpy(cube, title="remote", calibration=cal)
    store = tmp_path / "remote_v05.ome.zarr"
    zarr_writer.save_ome_zarr(imp, store, pyramid_levels=2, zarr_format=3, chunks=(1, 3, 4))

    plate_dir = tmp_path / "remote_plate.ome.zarr"
    zarr_writer.save_ome_zarr_plate(
        {("A", "1"): api.from_numpy(np.full((4, 6), 42, dtype=np.uint8), title="w")},
        plate_dir,
        zarr_format=3,
    )

    with _serve_directory(tmp_path) as base_url:
        url = f"{base_url}/remote_v05.ome.zarr"
        meta = readers.inspect_metadata(url)
        assert meta["format"] == "OME-ZARR"
        assert meta["ome_zarr_version"] == "0.5"
        assert meta["pyramid_levels"] == 2
        assert meta["dims"] == {"x": 8, "y": 6, "z": 2, "c": 1, "t": 1}

        reopened = readers.open_zarr(url, level=0)
        np.testing.assert_array_equal(api.to_numpy(reopened), cube)
        assert reopened.calibration.pixel_width == pytest.approx(0.4)

        reopened_l1 = readers.open_zarr(url, level=1)
        assert (reopened_l1.width, reopened_l1.height, reopened_l1.n_slices) == (4, 3, 2)

        plate_url = f"{base_url}/remote_plate.ome.zarr"
        plate_scenes = readers.list_scenes(plate_url)
        assert [s["name"] for s in plate_scenes] == ["A/1/0"]
        well_imp = readers.open_ome_zarr_plate(plate_url, row="A", column="1", field=0)
        assert isinstance(well_imp, ImagePlus)
        assert int(api.to_numpy(well_imp)[0, 0]) == 42


def test_remote_s3_and_gs_routing_and_missing_fsspec_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    arr = np.arange(12, dtype=np.uint8).reshape(3, 4)
    attrs = {
        "ome": {
            "version": "0.5",
            "multiscales": [
                {
                    "axes": [{"name": "y", "type": "space"}, {"name": "x", "type": "space"}],
                    "datasets": [{"path": "0", "coordinateTransformations": [{"type": "scale", "scale": [0.5, 0.5]}]}],
                }
            ],
        }
    }

    class _RemoteGrp:
        def __init__(self) -> None:
            self.attrs = attrs

        def __getitem__(self, key: str) -> Any:
            assert key == "0"
            return SimpleNamespace(shape=arr.shape, dtype=arr.dtype, __array__=lambda *a, **kw: arr)

    fake_fsspec = types.ModuleType("fsspec")
    fake_fsspec.get_mapper = lambda url: url  # type: ignore[attr-defined]
    fake_zarr = types.ModuleType("zarr")
    fake_zarr.open = lambda mapper, mode="r": _RemoteGrp()  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "fsspec", fake_fsspec)
    monkeypatch.setitem(sys.modules, "zarr", fake_zarr)

    imp = readers.open_zarr("s3://bio-bucket/sample.ome.zarr")
    np.testing.assert_array_equal(api.to_numpy(imp), arr)
    meta = readers.inspect_metadata("gs://bio-bucket/sample.ome.zarr")
    assert meta["ome_zarr_version"] == "0.5"
    assert meta["shape"] == [3, 4]

    monkeypatch.setitem(sys.modules, "fsspec", None)
    with pytest.raises(ImportError, match="fsspec"):
        readers.open_zarr("s3://bio-bucket/sample.ome.zarr")


def test_zero_pyside6_imported() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; from pyfiji.ext import readers, zarr_writer; "
            "assert not [m for m in sys.modules if m.startswith('PySide6')]",
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
