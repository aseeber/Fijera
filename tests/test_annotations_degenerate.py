"""Pure-offline, zero-Qt degenerate-input & analytical suite for ``pyfiji.ext.annotations``."""
from __future__ import annotations

import json
import subprocess
import sys
import zipfile

import numpy as np
import pytest

import pyfiji.ext.annotations as annotations
from pyfiji import api
from pyfiji.ext.tracking import Spot, _build_track
from pyfiji.ij1 import roi_manager, shape_roi
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.roi import COMPOSITE, POINT, POLYGON, RECTANGLE, Roi

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


@pytest.fixture(autouse=True)
def _clean_roi_manager():
    roi_manager.reset_statics()
    try:
        yield
    finally:
        roi_manager.reset_statics()


# ---------------------------------------------------------------- zero-Qt
def test_zero_qt_subprocess(tmp_path):
    code = (
        "import pathlib, sys\n"
        "import numpy as np\n"
        "import pyfiji.ext.annotations as annotations\n"
        "from pyfiji.ij1.roi import Roi\n"
        f"tmp = pathlib.Path({str(tmp_path)!r})\n"
        "r = Roi(1, 2, 4, 5, name='box')\n"
        "zp = tmp / 'r.zip'\n"
        "annotations.save_rois([r], zp)\n"
        "assert len(annotations.load_rois(zp)) == 1\n"
        "fc = annotations.rois_to_geojson([r])\n"
        "assert len(annotations.geojson_to_rois(fc)) == 1\n"
        "bad = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.') "
        "or m == 'shiboken6' or m.startswith('shiboken6.') "
        "or m == 'pyfiji.ui' or m.startswith('pyfiji.ui.')]\n"
        "assert not bad, bad\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ----------------------------------------------------- .roi & RoiSet.zip I/O
def test_load_save_rois_missing_malformed_and_sanitization(tmp_path):
    with pytest.raises(FileNotFoundError):
        annotations.load_rois(tmp_path / "missing.roi")
    with pytest.raises(FileNotFoundError):
        annotations.load_rois(tmp_path / "missing.zip")

    bad_ext = tmp_path / "rois.txt"
    bad_ext.write_text("hi", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported"):
        annotations.load_rois(bad_ext)
    with pytest.raises(ValueError, match="Unsupported"):
        annotations.save_rois([], tmp_path / "out.txt")

    with pytest.raises(ValueError, match="exactly 1 ROI"):
        annotations.save_rois([], tmp_path / "empty.roi")
    with pytest.raises(TypeError):
        annotations.save_rois(["not_a_roi"], tmp_path / "bad.zip")

    bad_zip = tmp_path / "corrupt.zip"
    bad_zip.write_bytes(b"not a zip archive")
    with pytest.raises(zipfile.BadZipFile):
        annotations.load_rois(bad_zip)

    bad_roi = tmp_path / "corrupt.roi"
    bad_roi.write_bytes(b"BAD")
    with pytest.raises((ValueError, EOFError)):
        annotations.load_rois(bad_roi)

    # None items skipped; __MACOSX & directories in zip ignored; path chars sanitized.
    zip_path = tmp_path / "RoiSet.zip"
    evil_roi = Roi(1, 2, 3, 4, name="../../evil:name*")
    annotations.save_rois([None, evil_roi], zip_path)
    with zipfile.ZipFile(zip_path, "a") as zf:
        zf.writestr("__MACOSX/._evil.roi", b"junk")
        zf.writestr("subdir/", b"")
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = [n for n in zf.namelist() if not n.startswith("__MACOSX") and not n.endswith("/")]
    assert len(names) == 1
    assert "/" not in names[0] and "\\" not in names[0]
    loaded = annotations.load_rois(zip_path)
    assert len(loaded) == 1 and loaded[0].bounds_rect() == (1, 2, 3, 4)


# ----------------------------------------------------------- GeoJSON & labels
def test_geojson_degenerate_and_malformed(tmp_path):
    empty_fc = annotations.rois_to_geojson([])
    assert empty_fc == {"type": "FeatureCollection", "features": []}
    assert annotations.geojson_to_rois(empty_fc) == []

    with pytest.raises(ValueError, match="entries"):
        annotations.rois_to_geojson([Roi(0, 0, 2, 2)], properties=[{}, {}])

    with pytest.raises(FileNotFoundError):
        annotations.geojson_to_rois(tmp_path / "missing.geojson")
    with pytest.raises(ValueError):
        annotations.geojson_to_rois("{not valid json")
    arr_gj = tmp_path / "arr.geojson"
    arr_gj.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON object"):
        annotations.geojson_to_rois(arr_gj)
    with pytest.raises(ValueError, match="features"):
        annotations.geojson_to_rois({"type": "FeatureCollection", "features": "bad"})
    with pytest.raises(ValueError, match="Unrecognized"):
        annotations.geojson_to_rois({"type": 123})
    with pytest.raises(ValueError, match="Unsupported GeoJSON geometry"):
        annotations.geojson_to_rois({"type": "Sphere", "coordinates": [0, 0, 1]})

    # Feature with geometry=None or degenerate ring/line/point skips cleanly.
    fc = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "geometry": None, "properties": {}},
            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": []}, "properties": {}},
            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 1]]]}, "properties": {}},
            {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[0, 0]]}, "properties": {}},
            {"type": "Feature", "geometry": {"type": "MultiPoint", "coordinates": []}, "properties": {}},
        ],
    }
    assert annotations.geojson_to_rois(fc) == []
    assert annotations.geojson_to_rois({"type": "Feature", "geometry": None}) == []
    assert annotations.geojson_to_rois({"type": "GeometryCollection", "geometries": []}) == []


def test_labels_to_geojson_degenerate_and_validation():
    for empty in (
        np.zeros((0, 0), dtype=np.int32),
        np.zeros((0, 4), dtype=np.int32),
        np.zeros((4, 0), dtype=np.int32),
        np.zeros((6, 6), dtype=np.int32),
        np.full((4, 4), -2, dtype=np.int32),
    ):
        fc = annotations.labels_to_geojson(empty)
        assert fc == {"type": "FeatureCollection", "features": []}

    # 1x1 single pixel label
    one = np.array([[7]], dtype=np.int32)
    fc1 = annotations.labels_to_geojson(one)
    assert len(fc1["features"]) == 1
    assert fc1["features"][0]["properties"]["label_id"] == 7

    with pytest.raises(ValueError, match="2-D"):
        annotations.labels_to_geojson(np.zeros((2, 2, 2), dtype=np.int32))
    with pytest.raises(ValueError, match="integer dtype"):
        annotations.labels_to_geojson(np.zeros((4, 4), dtype=np.float32))
    with pytest.raises(ValueError, match="integer dtype"):
        annotations.labels_to_geojson(np.zeros((4, 4), dtype=bool))
    for bad_tol in (-0.1, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            annotations.labels_to_geojson(one, simplify_tolerance=bad_tol)


def test_analytical_geojson_ring_orientation_and_hole_roundtrip():
    p = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    p.append_polygon([2, 22, 22, 2], [2, 2, 22, 22], 4)
    p.append_polygon([8, 16, 16, 8], [8, 8, 16, 16], 4)
    sr = shape_roi.new(p)
    sr.name = "donut"

    fc = annotations.rois_to_geojson([sr])
    coords = fc["features"][0]["geometry"]["coordinates"]
    assert len(coords) == 2

    def _signed_area(ring):
        return 0.5 * sum(
            ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
            for i in range(len(ring) - 1)
        )

    assert _signed_area(coords[0]) > 0.0  # CCW outer
    assert _signed_area(coords[1]) < 0.0  # CW hole
    assert coords[0][0] == coords[0][-1] and coords[1][0] == coords[1][-1]

    restored = annotations.geojson_to_rois(fc)
    assert len(restored) == 1 and restored[0].type == COMPOSITE
    assert np.array_equal(api.roi_to_mask(restored[0], (26, 26)), api.roi_to_mask(sr, (26, 26)))


# ------------------------------------------------ OME-NGFF v0.4/v0.5 labels
@pytest.mark.parametrize("bad_name", ["", "   ", ".", "..", "a/b", "a\\b", "../escape"])
def test_ome_zarr_labels_rejects_bad_and_traversal_names(tmp_path, bad_name):
    lbl = np.ones((4, 4), dtype=np.uint8)
    with pytest.raises(ValueError):
        annotations.save_ome_zarr_labels(lbl, tmp_path / "z.zarr", name=bad_name)
    store = tmp_path / "valid.zarr"
    annotations.save_ome_zarr_labels(lbl, store, name="ok")
    with pytest.raises(ValueError):
        annotations.open_ome_zarr_labels(store, name=bad_name)


@pytest.mark.parametrize("bad_lvl", [0, -1, True, False, 1.5])
def test_ome_zarr_labels_rejects_bad_pyramid_levels(tmp_path, bad_lvl):
    lbl = np.ones((4, 4), dtype=np.uint8)
    with pytest.raises(ValueError):
        annotations.save_ome_zarr_labels(lbl, tmp_path / "z.zarr", pyramid_levels=bad_lvl)


@pytest.mark.parametrize("bad_lvl", [-1, True, False, 1.5, 5])
def test_ome_zarr_labels_open_rejects_bad_level(tmp_path, bad_lvl):
    store = tmp_path / "z.zarr"
    annotations.save_ome_zarr_labels(np.ones((4, 4), dtype=np.uint8), store, pyramid_levels=2)
    with pytest.raises(ValueError):
        annotations.open_ome_zarr_labels(store, level=bad_lvl)


@pytest.mark.parametrize("bad_col", ["#123", "#GGGGGG", (256, 0, 0), (-1, 0, 0), (1, 2)])
def test_ome_zarr_labels_rejects_bad_colors(tmp_path, bad_col):
    with pytest.raises(ValueError):
        annotations.save_ome_zarr_labels(
            np.ones((4, 4), dtype=np.uint8),
            tmp_path / "bad_col.zarr",
            colors={1: bad_col},
        )


def test_ome_zarr_labels_1x1_and_empty_and_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        annotations.open_ome_zarr_labels(tmp_path / "missing.zarr")

    # 1x1 label array with pyramid_levels=1
    one = np.array([[5]], dtype=np.uint16)
    s1 = tmp_path / "one.zarr"
    annotations.save_ome_zarr_labels(one, s1, pyramid_levels=1)
    arr, _ = annotations.open_ome_zarr_labels(s1)
    assert np.array_equal(arr, one)

    # 1x1 with pyramid_levels=3 (downsampling below 1x1)
    s1_pyr = tmp_path / "one_pyr.zarr"
    annotations.save_ome_zarr_labels(one, s1_pyr, pyramid_levels=3)
    arr0, meta0 = annotations.open_ome_zarr_labels(s1_pyr, level=0)
    assert np.array_equal(arr0, one)
    assert meta0["levels"] >= 1

    # Invalid ndim / float / path traversal in metadata
    with pytest.raises(ValueError, match=r"2D\.\.5D"):
        annotations.save_ome_zarr_labels(np.ones(4, dtype=np.int32), tmp_path / "1d.zarr")
    with pytest.raises(ValueError, match="integer dtype"):
        annotations.save_ome_zarr_labels(np.ones((4, 4), dtype=np.float32), tmp_path / "flt.zarr")

    # Path traversal in multiscales dataset path rejected
    trav = tmp_path / "trav.zarr"
    annotations.save_ome_zarr_labels(np.ones((4, 4), dtype=np.uint8), trav, name="n")
    zattrs = trav / "labels" / "n" / ".zattrs"
    doc = json.loads(zattrs.read_text(encoding="utf-8"))
    doc["multiscales"][0]["datasets"][0]["path"] = "../../etc"
    zattrs.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError):
        annotations.open_ome_zarr_labels(trav, name="n", level=0)


def test_analytical_ome_zarr_labels_nearest_pyramid_preserves_ids(tmp_path):
    lbl = np.zeros((16, 16), dtype=np.int32)
    lbl[0:8, 0:8] = 3
    lbl[8:16, 8:16] = 9
    store = tmp_path / "pyr.zarr"
    annotations.save_ome_zarr_labels(lbl, store, name="seg", zarr_format=3, pyramid_levels=3)
    for lvl, exp_shape in ((0, (16, 16)), (1, (8, 8)), (2, (4, 4))):
        arr, _ = annotations.open_ome_zarr_labels(store, name="seg", level=lvl)
        assert arr.shape == exp_shape
        assert set(np.unique(arr).tolist()) <= {0, 3, 9}


# --------------------------------------------------------- Cellpose *_seg.npy
def test_load_cellpose_seg_degenerate_and_malformed(tmp_path):
    with pytest.raises(ValueError, match=r"\.npy"):
        annotations.load_cellpose_seg(tmp_path / "bad.txt")
    with pytest.raises(FileNotFoundError):
        annotations.load_cellpose_seg(tmp_path / "missing_seg.npy")

    arr2 = tmp_path / "two_obj_seg.npy"
    np.save(arr2, np.array([{"masks": np.zeros((2, 2))}, {"masks": np.zeros((2, 2))}], dtype=object))
    with pytest.raises(ValueError, match="0-D or 1-element"):
        annotations.load_cellpose_seg(arr2)

    not_dict = tmp_path / "list_seg.npy"
    np.save(not_dict, np.array([1, 2, 3], dtype=object))
    with pytest.raises(ValueError):
        annotations.load_cellpose_seg(not_dict)

    nan_masks = tmp_path / "nan_seg.npy"
    np.save(nan_masks, {"masks": np.full((4, 4), np.nan, dtype=np.float32)})
    with pytest.raises(ValueError, match="2D or 3D integer"):
        annotations.load_cellpose_seg(nan_masks)

    bad_ndim = tmp_path / "1d_seg.npy"
    np.save(bad_ndim, {"masks": np.ones(4, dtype=np.int32)})
    with pytest.raises(ValueError, match="2D or 3D"):
        annotations.load_cellpose_seg(bad_ndim)

    # Empty (0, 4) and 1x1 valid Cellpose dicts
    empty_seg = tmp_path / "empty_seg.npy"
    np.save(empty_seg, {"masks": np.zeros((0, 4), dtype=np.int32)})
    res_e = annotations.load_cellpose_seg(empty_seg)
    assert res_e["masks"].shape == (0, 4) and res_e["rois"] == []

    one_seg = tmp_path / "one_seg.npy"
    np.save(one_seg, {"masks": np.array([[4]], dtype=np.int32)})
    res_1 = annotations.load_cellpose_seg(one_seg)
    assert len(res_1["rois"]) == 1 and res_1["rois"][0].name == "label-4"


# --------------------------------------------------------------- Napari bridge
def test_napari_bridge_degenerate_and_roundtrip_invariants():
    with pytest.raises(ValueError, match="empty sequence"):
        annotations.annotations_to_napari_layer([])
    with pytest.raises(TypeError):
        annotations.annotations_to_napari_layer("not_supported")
    with pytest.raises(ValueError, match="Unsupported Napari layer_type"):
        annotations.annotations_to_napari_layer([], layer_type="mesh")
    with pytest.raises(ValueError, match="Unsupported Napari layer_type"):
        annotations.annotations_from_napari_layer([], layer_type="mesh")
    with pytest.raises(TypeError, match="Expected ImagePlus"):
        annotations.annotations_to_napari_layer(np.zeros((4, 4)), layer_type="image")

    # Empty explicit layers
    s_d, _, s_t = annotations.annotations_to_napari_layer([], layer_type="shapes")
    assert s_t == "shapes" and s_d == []
    p_d, _, p_t = annotations.annotations_to_napari_layer([], layer_type="points")
    assert p_t == "points" and p_d.shape == (0, 2)
    t_d, _, t_t = annotations.annotations_to_napari_layer([], layer_type="tracks")
    assert t_t == "tracks" and t_d.shape == (0, 4)

    # Validation failures on from_napari_layer
    with pytest.raises(ValueError, match="finite integer"):
        annotations.annotations_from_napari_layer(np.array([[1.5, 0.0]]), layer_type="labels")
    with pytest.raises(ValueError, match="finite integer"):
        annotations.annotations_from_napari_layer(np.array([[np.nan, 0.0]]), layer_type="labels")
    with pytest.raises(ValueError, match=r"\(N, 2\|3\|4\)"):
        annotations.annotations_from_napari_layer(np.zeros((2, 5)), layer_type="points")
    with pytest.raises(ValueError, match=r"\(M, 4\|5\)"):
        annotations.annotations_from_napari_layer(np.zeros((2, 3)), layer_type="tracks")
    with pytest.raises(ValueError, match="channel_axis"):
        annotations.annotations_from_napari_layer(
            np.zeros((4, 4), dtype=np.uint8), {"channel_axis": True}, layer_type="image"
        )
    with pytest.raises(ValueError, match="rgb=True"):
        annotations.annotations_from_napari_layer(
            np.zeros((4, 4), dtype=np.uint8), {"rgb": True}, layer_type="image"
        )

    # Analytical round-trip: Track displacement & duration + ImagePlus calibration
    trk = _build_track(
        9,
        [Spot(id=0, frame=0, y=1.0, x=2.0), Spot(id=1, frame=1, y=4.0, x=6.0)],
    )
    td, tm, _ = annotations.annotations_to_napari_layer([trk])
    back = annotations.annotations_from_napari_layer(td, tm, layer_type="tracks")
    assert len(back) == 1
    assert back[0].id == 9 and back[0].duration == 1 and back[0].displacement == pytest.approx(5.0)
    assert isinstance(annotations.annotations_from_napari_layer(np.zeros((2, 2)), layer_type="image"), ImagePlus)
    assert annotations.annotations_from_napari_layer(np.array([[1.0, 2.0]]), layer_type="points").type == POINT
    assert annotations.annotations_from_napari_layer(
        [np.array([[0.0, 0.0], [0.0, 3.0], [4.0, 3.0], [4.0, 0.0]])],
        {"shape_type": ["polygon"]},
        layer_type="shapes",
    )[0].type == POLYGON
    assert annotations.annotations_from_napari_layer(
        [np.array([[0.0, 0.0], [0.0, 3.0], [4.0, 3.0], [4.0, 0.0]])],
        {"shape_type": ["rectangle"]},
        layer_type="shapes",
    )[0].type == RECTANGLE
