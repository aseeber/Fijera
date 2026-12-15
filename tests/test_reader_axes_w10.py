"""Plane-by-plane checks for labelled arrays and optional microscope readers."""
from __future__ import annotations

import sys
from contextlib import nullcontext
from pathlib import Path
from types import MappingProxyType, SimpleNamespace

import numpy as np
import pytest

from pyfiji.ext import readers
from pyfiji.ij1.image_plus import COLOR_RGB


def _pixels(t=2, z=3, c=4):
    # Unique values across planes and within each non-square image.
    return np.arange(t * z * c * 5 * 7, dtype=np.uint16).reshape(t, z, c, 5, 7)


def _check_planes(imp, expected):
    assert (imp.n_frames, imp.n_slices, imp.n_channels, imp.height, imp.width) == expected.shape
    for tzc in np.ndindex(expected.shape[:3]):
        np.testing.assert_array_equal(imp.planes.plane(*tzc), expected[tzc])


@pytest.mark.parametrize("axes", ["TZCYX", "CTZYX", "XCTYZ", "ZYX", "CYX", "TYX", "YX"])
def test_named_axes_preserve_pixels(axes):
    expected = _pixels(
        t=2 if "T" in axes else 1, z=3 if "Z" in axes else 1, c=4 if "C" in axes else 1
    )
    present = [ax for ax in "TZCYX" if ax in axes]
    source = expected.squeeze().transpose([present.index(ax) for ax in axes])
    _check_planes(readers.array_to_image_plus("axes", source, axes=axes), expected)


@pytest.mark.parametrize("sample_first", [False, True])
def test_rgb_samples_are_distinct_from_channels(sample_first):
    rgb = np.arange(5 * 7 * 3, dtype=np.uint8).reshape(5, 7, 3)
    source = rgb
    axes = "YXS"
    if sample_first:
        source = np.stack([rgb, rgb + 1], axis=0).transpose(3, 1, 0, 2)
        axes = "SYCX"
    imp = readers.array_to_image_plus("rgb", source, axes=axes)
    assert imp.image_type == COLOR_RGB
    assert (imp.n_frames, imp.n_slices, imp.n_channels) == (1, 1, 2 if sample_first else 1)
    for c in range(imp.n_channels):
        r, g, b = np.moveaxis(rgb.astype(np.uint32) + c, -1, 0)
        packed = 0xFF000000 | (r << 16) | (g << 8) | b
        np.testing.assert_array_equal(imp.planes.plane(0, 0, c), packed)


def test_singleton_extras_and_repeated_singleton_axes():
    expected = _pixels()[:, :, :, :1, :]
    source = expected[None, :, None, :, :, None, :, :, None]
    imp = readers.array_to_image_plus("singletons", source, axes="BTZzCMYX0")
    _check_planes(imp, expected)


@pytest.mark.parametrize(
    "axes,shape,reason",
    [
        ("YX", (2, 5, 7), "axes.*shape"),
        ("TCYX", (2, 5, 7), "axes.*shape"),
        ("CcYX", (2, 3, 5, 7), "duplicate.*C"),
        ("ZZYX", (2, 3, 5, 7), "duplicate.*Z"),
        ("SYX0", (3, 5, 7, 3), "duplicate.*S"),
        ("MYX", (2, 5, 7), "M.*2"),
        ("TZCQYX", (2, 3, 4, 2, 5, 7), "Q.*2"),
        ("YXS", (5, 7, 4), "S.*4"),
    ],
)
def test_invalid_axes_never_reinterpret_or_drop_planes(axes, shape, reason):
    with pytest.raises(ValueError, match=reason):
        readers.array_to_image_plus("bad", np.zeros(shape, np.uint8), axes=axes)


def test_nd2_ordered_sizes_and_positions(monkeypatch):
    expected = _pixels()
    source = expected.transpose(2, 0, 1, 3, 4)[None]
    sizes = dict(zip("PCTZYX", source.shape, strict=True))
    file = SimpleNamespace(sizes=MappingProxyType(sizes), asarray=lambda: source)
    monkeypatch.setitem(sys.modules, "nd2", SimpleNamespace(ND2File=lambda _: nullcontext(file)))
    _check_planes(readers.open_nd2(Path("one.nd2")), expected)

    source = np.repeat(source, 2, axis=0)
    sizes["P"] = 2
    with pytest.raises(ValueError, match=r"P.*2"):
        readers.open_nd2(Path("positions.nd2"))


@pytest.mark.parametrize("sizes", [{"Y": 5, "X": 7}, {"C": 3, "Y": 5, "X": 7}])
def test_nd2_mismatched_metadata(monkeypatch, sizes):
    file = SimpleNamespace(sizes=sizes, asarray=lambda: _pixels(c=2)[0, 0])
    monkeypatch.setitem(sys.modules, "nd2", SimpleNamespace(ND2File=lambda _: nullcontext(file)))
    with pytest.raises(ValueError, match=r"ND2.*shape"):
        readers.open_nd2(Path("bad.nd2"))


def _entry(x=0, y=0, w=7, h=5, stored=None, pyramid=0, mosaic=None, **coords):
    """A czifile DirectoryEntryDV: one DimensionEntryDV1 per axis; X/Y carry the rectangle."""
    sw, sh = stored or (w, h)
    dims = [SimpleNamespace(dimension=ax, start=v, size=1, stored_size=1) for ax, v in coords.items()]
    dims += [
        SimpleNamespace(dimension="X", start=x, size=w, stored_size=sw),
        SimpleNamespace(dimension="Y", start=y, size=h, stored_size=sh),
    ]
    entry = SimpleNamespace(dimension_entries=dims, pyramid_type=pyramid)
    if mosaic is not None:
        entry.mosaic_index = mosaic
    return entry


def _scene_entry(z=0, x=0, y=0, shape=(1, 5, 7), stored=None, mosaic=0):
    """A modern czifile scene directory entry: parallel dims/start/shape/stored_shape."""
    return SimpleNamespace(
        dims=("Z", "Y", "X"), start=(z, y, x), shape=shape, stored_shape=stored or shape, mosaic_index=mosaic
    )


def _info(t=0, z=0, c=0, rect=(0, 0, 7, 5), physical=None, m=None, coordinate=None, pyramid=None):
    """A pylibCZIrw SubBlockInfo: coordinate.to_dict(), logicalRect, physicalSize, mIndex."""
    coord = {"T": t, "Z": z, "C": c, **(coordinate or {})}
    x, y, w, h = rect
    pw, ph = physical or (w, h)
    info = SimpleNamespace(
        coordinate=SimpleNamespace(to_dict=lambda: dict(coord)),
        logicalRect=SimpleNamespace(x=x, y=y, w=w, h=h),
        physicalSize=SimpleNamespace(w=pw, h=ph),
        # libCZI leaves mIndex as garbage when it is invalid; vary it so it would show as a mosaic.
        mIndex=100 * t + 10 * z + c if m is None else m,
        is_mindex_valid=lambda: m is not None,
    )
    if pyramid is not None:
        info.pyramidType = pyramid
    return info


def _grid(ts, zs, cs, **fields):
    return [_info(t, z, c, **fields) for t in ts for z in zs for c in cs]


def _must_not_decode(*_args, **_kwargs):
    raise AssertionError("pixels were decoded before the subblocks were validated")


def test_czifile_scene_and_sample_axes_are_different(monkeypatch):
    source = np.full((1, 5, 7, 3), [1, 2, 3], dtype=np.uint8)
    file = SimpleNamespace(axes="SYX0", asarray=lambda: source, subblock_directory=[_entry(S=0)])
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", None)
    monkeypatch.setitem(sys.modules, "czifile", SimpleNamespace(CziFile=lambda _: nullcontext(file)))
    imp = readers.open_czi(Path("rgb.czi"))
    assert imp.image_type == COLOR_RGB
    assert np.all(imp.plane() == 0xFF010203)

    file.asarray = _must_not_decode
    file.subblock_directory = [_entry(S=s) for s in range(3)]
    with pytest.raises(ValueError, match="3 scenes"):
        readers.open_czi(Path("scenes.czi"))


@pytest.mark.parametrize(
    "directory,reason",
    [
        ([_entry(M=0), _entry(M=1, x=7)], "mosaic of 2 tiles"),
        ([_entry(mosaic=0), _entry(mosaic=1)], "mosaic of 2 tiles"),
        ([_entry(), _entry(x=6)], "2 distinct XY regions"),
        ([_entry(C=0), _entry(C=0)], r"duplicate.*\(0, 0, 0\)"),
        ([_entry(Z=0), _entry(Z=2)], r"sparse.*\(0, 1, 0\)"),
        ([_entry(H=0), _entry(H=1)], "'H' of size 2"),
        ([_entry(pyramid=1), _entry(stored=(3, 2))], "no full-resolution"),
        ([], "no full-resolution"),
        (None, "no subblock directory"),
    ],
)
def test_czifile_subblocks_validated_before_decoding(monkeypatch, directory, reason):
    file = SimpleNamespace(axes="ZCYX", asarray=_must_not_decode)
    if directory is not None:
        file.filtered_subblock_directory = directory
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", None)
    monkeypatch.setitem(sys.modules, "czifile", SimpleNamespace(CziFile=lambda _: nullcontext(file)))
    with pytest.raises(ValueError, match=reason):
        readers.open_czi(Path("bad.czi"))


def test_czifile_segments_skip_pyramid_levels_and_check_decoded_shape(monkeypatch):
    expected = _pixels(t=1, z=2, c=1)
    full = [_entry(x=-40, y=90, Z=z, M=0) for z in range(2)]
    # Downsampled copies overlap the same plane and a wider rectangle; neither counts.
    pyramid = [_entry(x=-40, y=90, w=14, h=10, stored=(7, 5), Z=0, M=0), _entry(pyramid=2, Z=5)]
    segments = [SimpleNamespace(directory_entry=e) for e in full + pyramid]
    file = SimpleNamespace(axes="ZYX", asarray=lambda: expected[0, :, 0], subblocks=lambda: iter(segments))
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", None)
    monkeypatch.setitem(sys.modules, "czifile", SimpleNamespace(CziFile=lambda _: nullcontext(file)))
    _check_planes(readers.open_czi(Path("pyramid.czi")), expected)

    file.asarray = lambda: expected[0, :1, 0]
    with pytest.raises(ValueError, match="decoded Z size 1 disagrees with 2"):
        readers.open_czi(Path("short.czi"))


def test_czifile_separate_scene_api(monkeypatch):
    source = np.full((5, 7, 3), [1, 2, 3], dtype=np.uint8)
    scene = SimpleNamespace(dims=("Y", "X", "S"), asarray=lambda: source)
    file = SimpleNamespace(scenes={4: scene}, filtered_subblock_directory=[_entry(S=4)])
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", None)
    monkeypatch.setitem(sys.modules, "czifile", SimpleNamespace(CziFile=lambda _: nullcontext(file)))
    imp = readers.open_czi(Path("single.czi"))
    assert imp.image_type == COLOR_RGB
    assert np.all(imp.plane() == 0xFF010203)

    file.scenes[5] = scene
    with pytest.raises(ValueError, match="2 scenes"):
        readers.open_czi(Path("multiple.czi"))


def test_czifile_scene_level0_directory_entries(monkeypatch):
    expected = _pixels(t=1, z=2, c=1)
    entries = [_scene_entry(z=z, x=-40, y=90) for z in (3, 4)]
    # A downsampled copy (stored smaller than logical) at the same plane is not a duplicate.
    entries.append(_scene_entry(z=3, x=-40, y=90, shape=(1, 10, 14), stored=(1, 5, 7)))
    scene = SimpleNamespace(
        dims=("Z", "Y", "X"),
        asarray=lambda: expected[0, :, 0],
        levels=[SimpleNamespace(directory_entries=entries), SimpleNamespace(directory_entries=[])],
    )
    file = SimpleNamespace(scenes={0: scene})
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", None)
    monkeypatch.setitem(sys.modules, "czifile", SimpleNamespace(CziFile=lambda _: nullcontext(file)))
    _check_planes(readers.open_czi(Path("scene.czi")), expected)

    scene.asarray = _must_not_decode
    scene.levels[0].directory_entries = [_scene_entry(mosaic=0), _scene_entry(mosaic=1)]
    with pytest.raises(ValueError, match="mosaic of 2 tiles"):
        readers.open_czi(Path("tiles.czi"))


def _mock_pylibczi(monkeypatch, blocks=None, api="enumerate_subblocks_subset", **kwargs):
    """A pylibCZIrw CziReader whose subblocks arrive through callback(index, info) -> bool."""
    doc = SimpleNamespace(**kwargs)
    doc.calls = []

    def enumerate_blocks(callback, **options):
        doc.calls.append(options)
        source = blocks() if callable(blocks) else blocks
        for index, info in enumerate(source):
            if not callback(index, info):
                break

    if blocks is not None:
        setattr(doc, api, enumerate_blocks)
    backend = SimpleNamespace(open_czi=lambda _: nullcontext(doc))
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", backend)
    return doc


def test_pylibczi_reads_each_plane_at_its_coordinates(monkeypatch):
    expected = _pixels()

    def read(*, plane):
        return expected[plane["T"] - 1, plane["Z"] + 1, plane["C"], :, :, None]

    doc = _mock_pylibczi(
        monkeypatch,
        _grid(range(1, 3), range(-1, 2), range(4), coordinate={"B": 0}),
        read=read,
        scenes_bounding_rectangle={0: (0, 0, 7, 5)},
        total_bounding_box={"T": (1, 3), "C": (0, 4), "Z": (-1, 2), "B": (0, 1)},
    )
    _check_planes(readers.open_czi(Path("volume.czi")), expected)
    assert doc.calls == [{"only_layer0": True}]


def _plain_info(t, c, m):
    """The same record with plain shapes: a dict coordinate, width/height and tuple extents."""
    return SimpleNamespace(
        coordinate={"T": t, "C": c},
        logicalRect=SimpleNamespace(x=0, y=0, width=7, height=5),
        physicalSize=(7, 5),
        m_index=m,
    )


def _reused(blocks):
    """libCZI may hand the callback one SubBlockInfo, overwritten for every subblock."""
    shared = SimpleNamespace()
    for info in blocks:
        vars(shared).clear()
        vars(shared).update(vars(info))
        yield shared


@pytest.mark.parametrize(
    "api,make",
    [
        ("enumerate_subblocks_subset", lambda: [_info(t, 0, c, m=0) for t in range(2) for c in range(3)]),
        ("enumerate_subblocks", lambda: [_info(t, 0, c) for t in range(2) for c in range(3)]),
        ("enumerate_subblocks_subset", lambda: [_plain_info(t, c, 0) for t in range(2) for c in range(3)]),
        ("enumerate_subblocks_subset", lambda: _reused(_info(t, 0, c) for t in range(2) for c in range(3))),
    ],
    ids=["subset", "enumerate", "plain-shapes", "reused-info"],
)
def test_pylibczi_enumeration_apis_and_record_shapes(monkeypatch, api, make):
    expected = _pixels(t=2, z=1, c=3)
    _mock_pylibczi(
        monkeypatch,
        make,
        api=api,
        read=lambda *, plane: expected[plane["T"], 0, plane["C"]],
        total_bounding_box={"T": (0, 2), "C": (0, 3), "X": (0, 7), "Y": (0, 5)},
    )
    _check_planes(readers.open_czi(Path("records.czi")), expected)


def test_pylibczi_keeps_acquired_zero_planes_and_skips_pyramids(monkeypatch):
    expected = _pixels(t=2, z=1, c=1)
    expected[1] = 0  # acquired, genuinely dark
    blocks = _grid(range(5, 7), [4], [2], rect=(100, 200, 7, 5), m=0)
    blocks += [
        _info(5, 4, 2, rect=(100, 200, 14, 10), physical=(7, 5), m=0),
        _info(9, 4, 2, rect=(0, 0, 7, 5), pyramid=1),
    ]
    _mock_pylibczi(
        monkeypatch,
        lambda: iter(blocks),
        read=lambda *, plane: expected[plane["T"] - 5, 0, 0],
        # pylibCZIrw drops the singleton Z (here at origin 4) from the bounding box.
        total_bounding_box={"T": (5, 7), "C": (2, 3), "X": (100, 107), "Y": (200, 205)},
    )
    _check_planes(readers.open_czi(Path("dark.czi")), expected)


@pytest.mark.parametrize(
    "blocks,bounds,reason",
    [
        (_grid([0], [0], [0], m=0) + _grid([0], [0], [0], m=1), {"T": (0, 1)}, "mosaic of 2 tiles"),
        ([_info(rect=(0, 0, 7, 5)), _info(c=1, rect=(4, 0, 7, 5))], {}, "2 distinct XY regions"),
        ([*_grid([0], [0], range(2)), _info(c=1)], {}, r"duplicate.*\(0, 0, 1\)"),
        (_grid(range(2), [0], range(2))[:-1], {}, r"sparse.*1 T, Z, C.*\(1, 0, 1\)"),
        (_grid(range(2), [0], [0]), {"T": (0, 3)}, r"T bounds \(0, 3\) disagree"),
        ([_info(coordinate={"R": r}) for r in range(2)], {}, "'R' of size 2"),
        ([_info(coordinate={"I": 0}), _info(t=1, coordinate={"I": 1})], {}, "'I' of size 2"),
    ],
)
def test_pylibczi_subblocks_validated_before_read(monkeypatch, blocks, bounds, reason):
    _mock_pylibczi(monkeypatch, blocks, read=_must_not_decode, total_bounding_box=bounds)
    with pytest.raises(ValueError, match=reason):
        readers.open_czi(Path("bad.czi"))


def test_pylibczi_without_enumeration_falls_back_to_czifile(monkeypatch):
    expected = _pixels(t=1, z=2, c=1)
    _mock_pylibczi(monkeypatch, read=_must_not_decode, total_bounding_box={"Z": (0, 2)})
    file = SimpleNamespace(axes="ZYX", asarray=lambda: expected[0, :, 0], subblock_directory=[_entry(Z=0), _entry(Z=1)])
    monkeypatch.setitem(sys.modules, "czifile", SimpleNamespace(CziFile=lambda _: nullcontext(file)))
    _check_planes(readers.open_czi(Path("old.czi")), expected)

    # The fallback is for a missing API only: a file czifile rejects stays rejected.
    file.subblock_directory = [_entry(Z=0), _entry(Z=2)]
    with pytest.raises(ValueError, match="sparse"):
        readers.open_czi(Path("old-sparse.czi"))

    monkeypatch.setitem(sys.modules, "czifile", None)
    with pytest.raises(ValueError, match=r"lacks subblock enumeration.*pylibCZIrw>=6\.1 or czifile"):
        readers.open_czi(Path("opaque.czi"))


def test_pylibczi_validation_failure_never_falls_back(monkeypatch):
    _mock_pylibczi(monkeypatch, _grid([0], [0], [0], m=0) + _grid([0], [0], [0], m=1), read=_must_not_decode)
    file = SimpleNamespace(axes="YX", asarray=_must_not_decode, subblock_directory=[_entry()])
    monkeypatch.setitem(sys.modules, "czifile", SimpleNamespace(CziFile=lambda _: nullcontext(file)))
    with pytest.raises(ValueError, match="mosaic of 2 tiles"):
        readers.open_czi(Path("tiles.czi"))


def test_pylibczi_unlabelled_plane_geometry(monkeypatch):
    source = np.full((5, 7, 3), [1, 2, 3], dtype=np.uint8)
    _mock_pylibczi(monkeypatch, [_info()], read=lambda: source)
    imp = readers.open_czi(Path("bgr.czi"))
    assert imp.image_type == COLOR_RGB
    assert (imp.height, imp.width) == (5, 7)
    assert np.all(imp.plane() == 0xFF030201)
    source = np.zeros((2, 5, 7), np.uint8)
    with pytest.raises(ValueError, match="shape"):
        readers.open_czi(Path("ambiguous.czi"))


def test_pylibczi_rejects_extra_axes_before_default_read(monkeypatch):
    doc = _mock_pylibczi(monkeypatch, [_info()], read=_must_not_decode, scenes_bounding_rectangle={0: (), 1: ()})
    with pytest.raises(ValueError, match="2 scenes"):
        readers.open_czi(Path("scenes.czi"))
    doc.scenes_bounding_rectangle = {}
    doc.total_bounding_box = {"H": (0, 3)}
    with pytest.raises(ValueError, match=r"'H' of size 3"):
        readers.open_czi(Path("phases.czi"))
    assert doc.calls == []  # rejected from the bounding box, before any enumeration


def test_lif_rejects_multiple_images_and_tiles(monkeypatch):
    expected = _pixels()
    img = SimpleNamespace(
        dims=SimpleNamespace(z=3, t=2, m=1),
        channels=4,
        get_frame=lambda z, t, c: expected[t, z, c],
    )
    file = SimpleNamespace(num_images=2)
    monkeypatch.setitem(sys.modules, "readlif.reader", SimpleNamespace(LifFile=lambda _: file))
    with pytest.raises(ValueError, match=r"2.*images"):
        readers.open_lif(Path("multiple.lif"))
    file.num_images = 1
    file.get_image = lambda index: img
    _check_planes(readers.open_lif(Path("single.lif")), expected)
    img.dims.m = 2
    with pytest.raises(ValueError, match="mosaic"):
        readers.open_lif(Path("mosaic.lif"))
    img.dims.m = 1
    img.dims_n = {1: 7, 2: 5, 3: 3, 4: 2, 5: 6}
    with pytest.raises(ValueError, match=r"dimension 5.*6"):
        readers.open_lif(Path("wavelength.lif"))


def test_zarr_honors_declared_axes(monkeypatch):
    expected = _pixels()
    source = expected.transpose(2, 0, 1, 3, 4)[None]
    ms = {"axes": ["scene", "c", "t", "z", "y", "x"], "datasets": [{"path": "0"}]}

    class Group(dict):
        attrs = {"multiscales": [ms]}

    group = Group({"0": source})
    monkeypatch.setitem(sys.modules, "zarr", SimpleNamespace(open=lambda path, mode: group))
    path = Path("volume.ome.zarr")
    _check_planes(readers.open_zarr(path), expected)
    group["0"] = np.repeat(source, 2, axis=0)
    with pytest.raises(ValueError, match=r"SCENE.*2"):
        readers.open_zarr(path)
    group["0"] = source[0]
    for axes in (["y", "x"], []):
        ms["axes"] = axes
        with pytest.raises(ValueError, match=r"axes.*shape"):
            readers.open_zarr(path)
