"""Pure-offline, zero-Qt tests for `pyfiji.ext.annotations` (M2D)."""
from __future__ import annotations

import builtins
import json
import pathlib
import subprocess
import sys
import types
import zipfile
from typing import Any

import numpy as np
import pytest
import tifffile

import pyfiji.ext.annotations as annotations
from pyfiji import api
from pyfiji.ext import napari_npe2, zarr_writer
from pyfiji.ext.smlm import Emitter
from pyfiji.ext.tracking import Spot, Track, _build_track
from pyfiji.ij1 import roi as roi_module, roi_manager, shape_roi
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.roi import (
    COMPOSITE,
    FREEROI,
    LINE,
    OVAL,
    POINT,
    POLYGON,
    POLYLINE,
    RECTANGLE,
    TRACED_ROI,
    Roi,
)


@pytest.fixture(autouse=True)
def _clean_roi_manager() -> Any:
    roi_manager.reset_statics()
    try:
        yield
    finally:
        roi_manager.reset_statics()


def _make_ring_shape_roi(
    outer_box: tuple[int, int, int, int] = (2, 2, 16, 16),
    hole_box: tuple[int, int, int, int] = (6, 6, 8, 8),
    name: str | None = "ring",
) -> Roi:
    ox, oy, ow, oh = outer_box
    hx, hy, hw, hh = hole_box
    p = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    p.append_polygon(
        [ox, ox + ow, ox + ow, ox],
        [oy, oy, oy + oh, oy + oh],
        4,
    )
    p.append_polygon(
        [hx, hx + hw, hx + hw, hx],
        [hy, hy, hy + hh, hy + hh],
        4,
    )
    sr = shape_roi.new(p)
    sr.name = name
    return sr


# ---------------------------------------------------------------------------
# 1. Zero-Qt & Zero-Heavy-Dependency Import Contract
# ---------------------------------------------------------------------------


def test_annotations_import_has_zero_qt_and_no_heavy_deps() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import pyfiji.ext.annotations, sys; "
            "bad = [m for m in sys.modules if m.startswith(("
            "'PySide6', 'shiboken6', 'pyfiji.ui', 'scipy', 'shapely', 'cellpose', 'napari'"
            "))]; "
            "assert not bad, f'Unexpected heavy/Qt imports: {bad}'",
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 2. .roi and .zip (RoiSet.zip) I/O
# ---------------------------------------------------------------------------


def test_save_and_load_single_roi_and_zip_preserves_order_and_deduplicates(
    tmp_path: pathlib.Path,
) -> None:
    rect = Roi(2, 4, 10, 8, type=RECTANGLE, name="cell")
    oval = Roi(20, 5, 12, 10, type=OVAL, name="cell")  # duplicate name!
    unnamed = roi_module.polygon_roi_from_points([1, 8, 5], [1, 2, 9], POLYGON)
    line = roi_module.line_roi(3.0, 4.0, 15.5, 12.25)
    line.name = "axon"
    pts = roi_module.make_point_roi([4.5, 9.0], [7.0, 11.5])
    pts.name = "puncta"
    ring = _make_ring_shape_roi(name="donut")

    single_path = tmp_path / "single.roi"
    assert annotations.save_rois([rect], single_path) == single_path
    loaded_single = annotations.load_rois(single_path)
    assert len(loaded_single) == 1
    assert loaded_single[0].bounds_rect() == rect.bounds_rect()
    assert loaded_single[0].name == "cell"

    zip_path = tmp_path / "RoiSet.zip"
    assert annotations.save_rois([rect, oval, unnamed, line, pts, ring], zip_path) == zip_path

    with zipfile.ZipFile(zip_path, "r") as zf:
        names_in_zip = zf.namelist()
    assert len(names_in_zip) == 6
    assert len(set(names_in_zip)) == 6
    assert names_in_zip[0] == "cell.roi"
    assert names_in_zip[1] == "cell-2.roi"
    assert names_in_zip[2] == "roi-0003.roi"
    assert names_in_zip[3] == "axon.roi"
    assert names_in_zip[4] == "puncta.roi"
    assert names_in_zip[5] == "donut.roi"

    loaded = annotations.load_rois(zip_path)
    assert len(loaded) == 6
    assert [r.type for r in loaded] == [RECTANGLE, OVAL, POLYGON, LINE, POINT, COMPOSITE]
    assert loaded[0].bounds_rect() == (2, 4, 10, 8)
    assert loaded[1].bounds_rect() == (20, 5, 12, 10)
    assert list(loaded[2].xs) == [1, 8, 5]
    assert roi_module.line_ends(loaded[3]) == pytest.approx((3.0, 4.0, 15.5, 12.25), abs=1e-5)
    assert list(loaded[4].xs) == pytest.approx([4.5, 9.0], abs=1e-5)
    assert np.array_equal(
        api.roi_to_mask(loaded[5], (24, 24)),
        api.roi_to_mask(ring, (24, 24)),
    )


def test_save_and_load_rois_edge_cases_and_validation(tmp_path: pathlib.Path) -> None:
    empty_zip = tmp_path / "empty.zip"
    annotations.save_rois([], empty_zip)
    assert annotations.load_rois(empty_zip) == []

    with pytest.raises(FileNotFoundError):
        annotations.load_rois(tmp_path / "missing.zip")
    with pytest.raises(ValueError, match="Unsupported ROI file extension"):
        annotations.save_rois([], tmp_path / "bad.txt")
    with pytest.raises(ValueError, match="exactly 1 ROI"):
        annotations.save_rois([Roi(0, 0, 5, 5), Roi(1, 1, 5, 5)], tmp_path / "two.roi")

    bad_ext = tmp_path / "bad.txt"
    bad_ext.write_text("hi", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported ROI file extension"):
        annotations.load_rois(bad_ext)


# ---------------------------------------------------------------------------
# 3. GeoJSON & QuPath Interop (including holes & MultiPolygon)
# ---------------------------------------------------------------------------


def test_rois_geojson_round_trip_all_types_and_qupath_metadata(
    tmp_path: pathlib.Path,
) -> None:
    rect = Roi(1, 2, 10, 6, type=RECTANGLE, name="r1", stroke_color=(255, 0, 0))
    oval = Roi(15, 3, 8, 8, type=OVAL, name="o1")
    poly = roi_module.polygon_roi_from_points([2, 10, 8, 3], [2, 3, 9, 8], POLYGON)
    poly.name = "p1"
    free = roi_module.polygon_roi_from_points([30, 36, 34], [2, 4, 10], FREEROI)
    free.name = "f1"
    traced = roi_module.polygon_roi_from_points([40, 44, 44, 40], [2, 2, 6, 6], TRACED_ROI)
    traced.name = "t1"
    line = roi_module.line_roi(1.5, 2.5, 11.5, 8.5)
    line.name = "l1"
    polyline = roi_module.polygon_roi_from_points([0, 4, 9], [15, 18, 16], POLYLINE)
    polyline.name = "pl1"
    pt_single = roi_module.make_point_roi([5.5], [6.5])
    pt_single.name = "pt1"
    pt_multi = roi_module.make_point_roi([1.0, 4.0], [2.0, 5.0])
    pt_multi.name = "pts"
    hole_roi = _make_ring_shape_roi((50, 2, 20, 20), (55, 7, 10, 10), name="ring_hole")

    # MultiPolygon: two disjoint rectangles, one with a hole
    mp = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    mp.append_polygon([2, 12, 12, 2], [30, 30, 40, 40], 4)
    mp.append_polygon([5, 9, 9, 5], [33, 33, 37, 37], 4)
    mp.append_polygon([20, 28, 28, 20], [30, 30, 38, 38], 4)
    multi_roi = shape_roi.new(mp)
    multi_roi.name = "multi_comp"

    rois = [rect, oval, poly, free, traced, line, polyline, pt_single, pt_multi, hole_roi, multi_roi]
    cls_arg = {"name": "Tumor", "color": [255, 0, 0]}
    fc = annotations.rois_to_geojson(
        rois,
        object_type="annotation",
        classification=cls_arg,
    )
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == len(rois)

    geom_types = [f["geometry"]["type"] for f in fc["features"]]
    assert geom_types == [
        "Polygon",
        "Polygon",
        "Polygon",
        "Polygon",
        "Polygon",
        "LineString",
        "LineString",
        "Point",
        "MultiPoint",
        "Polygon",
        "MultiPolygon",
    ]
    # Ring with hole has 2 rings (outer + hole)
    assert len(fc["features"][9]["geometry"]["coordinates"]) == 2
    # MultiPolygon has 2 polygons: first has 2 rings (outer + hole), second has 1 ring
    assert len(fc["features"][10]["geometry"]["coordinates"]) == 2
    assert len(fc["features"][10]["geometry"]["coordinates"][0]) == 2
    assert len(fc["features"][10]["geometry"]["coordinates"][1]) == 1

    for feat, src in zip(fc["features"], rois, strict=True):
        props = feat["properties"]
        assert props["objectType"] == "annotation"
        assert props["name"] == src.name
        assert props["classification"]["name"] == "Tumor"

    gj_path = tmp_path / "annotations.geojson"
    gj_path.write_text(json.dumps(fc), encoding="utf-8")

    restored = annotations.geojson_to_rois(gj_path)
    assert len(restored) == len(rois)
    assert [r.name for r in restored] == [r.name for r in rois]
    assert restored[5].type == LINE
    assert restored[6].type == POLYLINE
    assert restored[7].type == POINT
    assert restored[8].type == POINT
    assert restored[9].type == COMPOSITE
    assert restored[10].type == COMPOSITE
    assert restored[0].stroke_color == (255, 0, 0)
    assert restored[0].properties is not None
    assert "objectType: annotation" in restored[0].properties

    # Hole mask check on restored ShapeRoi
    hole_mask = api.roi_to_mask(restored[9], (30, 80))
    assert hole_mask[4, 52]  # inside outer ring
    assert not hole_mask[12, 60]  # inside interior hole!

    # MultiPolygon mask check
    multi_mask = api.roi_to_mask(restored[10], (45, 35))
    assert multi_mask[31, 3]
    assert not multi_mask[35, 7]  # inside hole of first component
    assert multi_mask[34, 24]  # inside second component

    # QuPath properties survive RoiSet.zip round-trip AND re-export to GeoJSON!
    zip_path = tmp_path / "qupath_rois.zip"
    annotations.save_rois(restored, zip_path)
    reloaded = annotations.load_rois(zip_path)
    fc2 = annotations.rois_to_geojson(reloaded)
    assert fc2["features"][9]["properties"]["classification"] == {"name": "Tumor", "color": [255, 0, 0]}
    assert fc2["features"][9]["properties"]["objectType"] == "annotation"
    assert len(fc2["features"][9]["geometry"]["coordinates"]) == 2


def test_geojson_single_feature_geometry_and_labels_to_geojson() -> None:
    single_feat = {
        "type": "Feature",
        "id": "feat-1",
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]],
                [[3, 3], [3, 7], [7, 7], [7, 3], [3, 3]],
            ],
        },
        "properties": {"objectType": "detection", "classification": "Immune"},
    }
    rois = annotations.geojson_to_rois(single_feat)
    assert len(rois) == 1
    assert rois[0].type == COMPOSITE
    assert rois[0].name == "feat-1"

    # Bare Geometry
    pt_rois = annotations.geojson_to_rois({"type": "Point", "coordinates": [4.25, 7.5]})
    assert len(pt_rois) == 1
    assert pt_rois[0].type == POINT

    # labels_to_geojson with hole + multi-component ID + simplification
    labels = np.zeros((32, 32), dtype=np.int32)
    labels[2:8, 2:10] = 2
    labels[12:26, 12:26] = 5
    labels[16:22, 16:22] = 0  # hole inside label 5
    labels[2:5, 22:27] = 5    # second component of label 5 -> MultiPolygon

    fc_cells = annotations.labels_to_geojson(
        labels,
        properties={2: {"area_um2": 48.0}, 5: {"classification": "Stroma"}},
        object_type="cell",
        classification="Epithelial",
        simplify_tolerance=0.5,
    )
    assert fc_cells["type"] == "FeatureCollection"
    assert len(fc_cells["features"]) == 2
    f2, f5 = fc_cells["features"]
    assert f2["properties"]["label_id"] == 2
    assert f2["properties"]["objectType"] == "cell"
    assert f2["properties"]["classification"] == {"name": "Epithelial"}
    assert f2["properties"]["area_um2"] == 48.0
    assert f2["geometry"]["type"] == "Polygon"

    assert f5["properties"]["label_id"] == 5
    assert f5["properties"]["classification"] == {"name": "Stroma"}
    assert f5["geometry"]["type"] == "MultiPolygon"

    # Round-trip labels_to_geojson -> geojson_to_rois -> rois_to_labels matches mask!
    cell_rois = annotations.geojson_to_rois(fc_cells)
    reconstructed = api.rois_to_labels(cell_rois, labels.shape)
    assert np.array_equal(reconstructed == 1, labels == 2)
    assert np.array_equal(reconstructed == 2, labels == 5)


# ---------------------------------------------------------------------------
# 4. OME-NGFF v0.4 & v0.5 Labels Pyramid
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("zarr_format,expected_ver", [(2, "0.4"), (3, "0.5")])
def test_ome_zarr_labels_v04_and_v05_pyramid_round_trip(
    tmp_path: pathlib.Path,
    zarr_format: int,
    expected_ver: str,
) -> None:
    store_path = tmp_path / f"sample_v{zarr_format}.ome.zarr"

    # First create an OME-NGFF image store, then attach labels/<name> into it.
    img = api.from_numpy(np.zeros((16, 16), dtype=np.uint8), title="raw")
    api.set_calibration(img, pixel_width=0.5, pixel_height=0.5, unit="µm")
    zarr_writer.save_ome_zarr(img, store_path, zarr_format=zarr_format, pyramid_levels=2)

    labels = np.zeros((16, 16), dtype=np.uint16)
    labels[2:8, 2:8] = 1
    labels[8:14, 8:14] = 3

    out_grp = annotations.save_ome_zarr_labels(
        labels,
        store_path,
        name="nuclei",
        colors={1: (255, 0, 0, 255), 3: "#00FF00"},
        properties=[{"label-value": 1, "type": "round"}, {"label-value": 3, "type": "oval"}],
        zarr_format=zarr_format,
        pyramid_levels=3,
    )
    assert out_grp == store_path / "labels" / "nuclei"

    # Add a second label group to verify registration preserves both.
    cells = np.where(labels > 0, np.uint16(10), np.uint16(0))
    annotations.save_ome_zarr_labels(cells, store_path, name="cells")

    arr0, meta0 = annotations.open_ome_zarr_labels(store_path, name="nuclei", level=0)
    assert arr0.dtype == np.uint16
    assert np.array_equal(arr0, labels)
    assert meta0["name"] == "nuclei"
    assert meta0["version"] == expected_ver
    assert meta0["zarr_format"] == zarr_format
    assert meta0["levels"] == 3
    assert meta0["color_map"][1] == (255, 0, 0, 255)
    assert meta0["color_map"][3] == (0, 255, 0, 255)
    assert len(meta0["properties"]) == 2

    # Nearest-neighbor pyramid levels must ONLY contain exact original label IDs (never interpolated).
    arr1, _ = annotations.open_ome_zarr_labels(store_path, name="nuclei", level=1)
    assert arr1.shape == (8, 8)
    assert set(np.unique(arr1).tolist()).issubset({0, 1, 3})
    arr2, _ = annotations.open_ome_zarr_labels(store_path, name="nuclei", level=2)
    assert arr2.shape == (4, 4)
    assert set(np.unique(arr2).tolist()).issubset({0, 1, 3})

    # Default name=None opens first registered label group ("nuclei").
    arr_default, meta_default = annotations.open_ome_zarr_labels(store_path)
    assert meta_default["name"] == "nuclei"
    assert np.array_equal(arr_default, labels)

    # Opening second label group works and root image metadata is still intact.
    arr_cells, meta_cells = annotations.open_ome_zarr_labels(store_path, name="cells")
    assert meta_cells["name"] == "cells"
    assert np.array_equal(arr_cells, cells)
    root_img = api.open_image(store_path)
    assert (root_img.height, root_img.width) == (16, 16)
    assert root_img.calibration.pixel_width == pytest.approx(0.5)


def test_ome_zarr_labels_standalone_3d_and_validation(tmp_path: pathlib.Path) -> None:
    vol = np.zeros((3, 8, 8), dtype=np.int32)
    vol[1, 2:6, 2:6] = 7
    store = tmp_path / "standalone.ome.zarr"
    annotations.save_ome_zarr_labels(vol, store, name="seg3d", zarr_format=3, pyramid_levels=2)

    loaded, meta = annotations.open_ome_zarr_labels(store / "labels" / "seg3d", level=0)
    assert np.array_equal(loaded, vol)
    assert meta["axes"] == ["Z", "Y", "X"]

    with pytest.raises(FileExistsError):
        annotations.save_ome_zarr_labels(vol, store, name="seg3d", overwrite=False)
    with pytest.raises(ValueError, match="zarr_format"):
        annotations.save_ome_zarr_labels(vol, store, name="other", zarr_format=2)
    with pytest.raises(ValueError, match="integer dtype"):
        annotations.save_ome_zarr_labels(np.zeros((4, 4), dtype=np.float32), tmp_path / "bad.zarr")


# ---------------------------------------------------------------------------
# 5. Cellpose *_seg.npy Loader
# ---------------------------------------------------------------------------


def test_load_cellpose_seg_2d_and_3d(tmp_path: pathlib.Path) -> None:
    masks = np.zeros((20, 24), dtype=np.uint16)
    masks[2:7, 3:9] = 1
    masks[10:18, 12:22] = 2
    masks[13:15, 16:18] = 0  # hole
    outlines = np.zeros_like(masks)
    outlines[2, 3:9] = 1
    payload = {
        "masks": masks,
        "outlines": outlines,
        "flows": [np.zeros((20, 24), dtype=np.float32)],
        "img": np.zeros((20, 24), dtype=np.uint8),
        "diameter": 15.0,
        "chan_choose": [0, 0],
        "ismanual": np.array([False, True]),
        "filename": "sample_cell.tif",
    }
    seg_path = tmp_path / "sample_seg.npy"
    np.save(seg_path, payload)

    loaded = annotations.load_cellpose_seg(seg_path)
    assert np.array_equal(loaded["masks"], masks)
    assert np.array_equal(loaded["outlines"], outlines)
    assert len(loaded["rois"]) == 2
    assert [r.name for r in loaded["rois"]] == ["label-1", "label-2"]
    assert loaded["rois"][1].type == COMPOSITE
    assert loaded["metadata"]["diameter"] == pytest.approx(15.0)
    assert loaded["metadata"]["has_flows"] is True
    assert loaded["metadata"]["has_img"] is True
    assert loaded["metadata"]["img_shape"] == (20, 24)

    # 3D stack Cellpose seg
    masks_3d = np.zeros((2, 12, 12), dtype=np.int32)
    masks_3d[0, 2:5, 2:5] = 1
    masks_3d[1, 4:8, 4:8] = 2
    seg_3d = tmp_path / "vol_seg.npy"
    np.save(seg_3d, {"masks": masks_3d, "outlines": None})
    loaded_3d = annotations.load_cellpose_seg(seg_3d)
    assert loaded_3d["outlines"] is None
    assert len(loaded_3d["rois"]) == 2
    assert loaded_3d["rois"][0].z_position() == 1
    assert loaded_3d["rois"][1].z_position() == 2


def test_load_cellpose_seg_validation(tmp_path: pathlib.Path) -> None:
    bad_suffix = tmp_path / "not_npy.npz"
    bad_suffix.write_bytes(b"abc")
    with pytest.raises(ValueError, match=r"\.npy"):
        annotations.load_cellpose_seg(bad_suffix)

    plain_arr = tmp_path / "plain.npy"
    np.save(plain_arr, np.zeros((4, 4), dtype=np.uint8))
    with pytest.raises(ValueError, match="pickled dict"):
        annotations.load_cellpose_seg(plain_arr)

    bad_dict = tmp_path / "bad_dict.npy"
    np.save(bad_dict, {"foo": 123})
    with pytest.raises(ValueError, match="missing required 'masks'"):
        annotations.load_cellpose_seg(bad_dict)


# ---------------------------------------------------------------------------
# 6. Multi-Type Napari Layer Bridge
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "dtype, ids",
    [
        (np.uint32, [1, 2147483649]),
        (np.int64, [1, 2147483649, 4294967297]),
        (np.uint64, [1, 2147483649, 4294967297, 2**64 - 1]),
    ],
)
def test_napari_label_import_preserves_wide_integer_ids(dtype, ids):
    labels = np.array([[ids]], dtype=dtype)
    restored = api.from_napari_layer(labels, layer_type="labels")
    assert restored.dtype == labels.dtype
    np.testing.assert_array_equal(restored, labels)


@pytest.mark.parametrize("dtype", [np.float32, np.complex128, object, np.bool_])
def test_napari_label_import_requires_integer_dtype(dtype):
    with pytest.raises(ValueError, match="integer dtype"):
        api.from_napari_layer(np.array([[0, 1]], dtype=dtype), layer_type="labels")


@pytest.mark.parametrize(
    "dtype, ids, stored_dtype",
    [
        (np.uint8, [0, 255], np.uint8),
        (np.int8, [-128, 127], np.int8),
        (np.uint16, [1, 65535], np.uint16),
        (np.int16, [-32768, 32767], np.int16),
        (np.uint32, [2147483648, 2147483649], np.uint32),
        (np.int32, [-10, 2147483647], np.int32),
        (np.int64, [0, 2**32 - 1], np.uint32),
        (np.int64, [0, 1], np.uint32),
        (np.int64, [-(2**31), 2**31 - 1], np.int32),
        (np.uint64, [2**31, 2**32 - 1], np.uint32),
    ],
)
def test_napari_ome_tiff_labels_preserve_integer_ids(tmp_path, dtype, ids, stored_dtype):
    labels = np.array([ids], dtype=dtype)
    path = tmp_path / "ids.ome.tif"
    assert napari_npe2.write_multiple(path, [(labels, {}, "labels")]) == [str(path)]
    restored = tifffile.imread(path)
    assert restored.dtype == stored_dtype
    np.testing.assert_array_equal(restored, labels)


def test_napari_layer_bridge_labels_shapes_points_and_tracks() -> None:
    # 1. Labels
    lbl = np.array([[0, 1, 1], [0, 2, 2]], dtype=np.uint16)
    l_data, l_meta, l_type = annotations.annotations_to_napari_layer(lbl)
    assert l_type == "labels"
    assert np.array_equal(l_data, lbl)
    lbl_back = annotations.annotations_from_napari_layer(l_data, l_meta, layer_type="labels")
    assert lbl_back.dtype == np.int32
    assert np.array_equal(lbl_back, lbl)

    # 2. Shapes (RECTANGLE, OVAL, LINE, POLYLINE, POLYGON via Overlay)
    ovl = Overlay()
    ovl.add(Roi(2, 3, 10, 6, type=RECTANGLE, name="box", stroke_color=(255, 0, 0)))
    ovl.add(Roi(15, 4, 8, 8, type=OVAL, name="circle"))
    ln = roi_module.line_roi(1.0, 2.0, 9.0, 8.0)
    ln.name = "seg"
    ovl.add(ln)
    pl = roi_module.polygon_roi_from_points([0, 4, 8], [10, 12, 11], POLYLINE)
    pl.name = "curve"
    ovl.add(pl)
    pg = roi_module.polygon_roi_from_points([20, 26, 23], [20, 21, 27], POLYGON)
    pg.name = "tri"
    ovl.add(pg)

    s_data, s_meta, s_type = annotations.annotations_to_napari_layer(ovl)
    assert s_type == "shapes"
    assert s_meta["shape_type"] == ["rectangle", "ellipse", "line", "path", "polygon"]
    assert len(s_data) == 5

    rois_back = annotations.annotations_from_napari_layer(s_data, s_meta, layer_type="shapes")
    assert [r.type for r in rois_back] == [RECTANGLE, OVAL, LINE, POLYLINE, POLYGON]
    assert [r.name for r in rois_back] == ["box", "circle", "seg", "curve", "tri"]
    assert rois_back[0].bounds_rect() == (2, 3, 10, 6)
    assert rois_back[0].stroke_color == (255, 0, 0)
    assert roi_module.line_ends(rois_back[2]) == pytest.approx((1.0, 2.0, 9.0, 8.0))

    # 3. Points: 2D PointRoi -> PointRoi
    pr = roi_module.make_point_roi([3.5, 8.25], [4.0, 12.5])
    pr.name = "peaks"
    p_data, p_meta, p_type = annotations.annotations_to_napari_layer(pr)
    assert p_type == "points"
    assert p_data.shape == (2, 2)
    assert np.allclose(p_data, [[4.0, 3.5], [12.5, 8.25]])
    pr_back = annotations.annotations_from_napari_layer(p_data, p_meta, layer_type="points")
    assert isinstance(pr_back, Roi) and pr_back.type == POINT
    assert pr_back.name == "peaks"
    assert list(pr_back.xs) == pytest.approx([3.5, 8.25], abs=1e-5)
    assert list(pr_back.ys) == pytest.approx([4.0, 12.5], abs=1e-5)

    # 4. Points: list[Spot] (3D+T and 2D+T) -> list[Spot]
    spots = [
        Spot(id=10, frame=0, y=5.0, x=6.0, z=1.5, radius=2.0, intensity=100.0, quality=5.0),
        Spot(id=11, frame=2, y=7.0, x=9.0, z=2.5, radius=2.5, intensity=150.0, quality=8.0),
    ]
    sp_data, sp_meta, sp_type = annotations.annotations_to_napari_layer(spots)
    assert sp_type == "points"
    assert sp_data.shape == (2, 4)
    spots_back = annotations.annotations_from_napari_layer(sp_data, sp_meta, layer_type="points")
    assert isinstance(spots_back, list) and all(isinstance(s, Spot) for s in spots_back)
    assert spots_back == spots

    # Points: Emitter list -> (N, 3) tyx coordinates
    emitters = [
        Emitter(frame=1, x=4.2, y=5.1, photons=500.0, background=10.0, sigma_x=1.2, sigma_y=1.2, uncertainty_xy=0.05, snr=12.0),
        Emitter(frame=3, x=6.3, y=7.4, photons=600.0, background=11.0, sigma_x=1.3, sigma_y=1.3, uncertainty_xy=0.04, snr=14.0),
    ]
    em_data, em_meta, em_type = annotations.annotations_to_napari_layer(emitters)
    assert em_type == "points"
    assert em_data.shape == (2, 3)
    assert "photons" in em_meta["properties"]

    # 5. Tracks: 2D+T and 3D+T
    trk2d = _build_track(
        1,
        [
            Spot(id=0, frame=0, y=2.0, x=3.0, intensity=50.0),
            Spot(id=1, frame=1, y=2.0, x=6.0, intensity=60.0),
            Spot(id=2, frame=2, y=6.0, x=6.0, intensity=70.0),
        ],
    )
    t2_data, t2_meta, t2_type = annotations.annotations_to_napari_layer([trk2d])
    assert t2_type == "tracks"
    assert t2_data.shape == (3, 4)
    trks2_back = annotations.annotations_from_napari_layer(t2_data, t2_meta, layer_type="tracks")
    assert len(trks2_back) == 1
    assert isinstance(trks2_back[0], Track)
    assert trks2_back[0].id == 1
    assert trks2_back[0].duration == 2
    assert trks2_back[0].displacement == pytest.approx(5.0)
    assert trks2_back[0].total_distance == pytest.approx(7.0)

    trk3d = _build_track(
        4,
        [
            Spot(id=0, frame=0, y=1.0, x=2.0, z=0.5),
            Spot(id=1, frame=1, y=1.0, x=2.0, z=3.5),
        ],
    )
    t3_data, t3_meta, t3_type = annotations.annotations_to_napari_layer([trk3d])
    assert t3_type == "tracks"
    assert t3_data.shape == (2, 5)
    trks3_back = annotations.annotations_from_napari_layer(t3_data, t3_meta, layer_type="tracks")
    assert trks3_back[0].id == 4
    assert trks3_back[0].displacement == pytest.approx(3.0)

    # 6. 2D-only Spot list still round-trips to list[Spot] (not PointRoi) via Spot metadata
    spots_2d = [Spot(id=1, frame=0, y=4.0, x=5.0, z=0.0, radius=1.5, intensity=42.0, quality=3.0)]
    s2_data, s2_meta, s2_type = annotations.annotations_to_napari_layer(spots_2d)
    assert s2_type == "points"
    assert s2_data.shape == (1, 2)
    s2_back = annotations.annotations_from_napari_layer(s2_data, s2_meta, layer_type="points")
    assert s2_back == spots_2d

    # 7. RoiManager & ShapeRoi in Napari "shapes"
    rm = roi_manager.get_roi_manager()
    rm.add_roi(_make_ring_shape_roi(name="ring_rm"))
    rm_data, rm_meta, rm_type = annotations.annotations_to_napari_layer(rm)
    assert rm_type == "shapes"
    assert rm_meta["shape_type"] == ["polygon"]
    assert len(rm_data) == 1
    rm_back = annotations.annotations_from_napari_layer(rm_data, rm_meta, layer_type="shapes")
    assert len(rm_back) == 1
    assert rm_back[0].type == POLYGON
    assert rm_back[0].name == "ring_rm"


@pytest.mark.parametrize("hyperstack", [False, True])
@pytest.mark.parametrize("dimensions", [(2, 3, 2), (2, 1, 2), (1, 3, 2), (2, 3, 1)])
def test_napari_multi_axis_round_trip_preserves_planes_and_calibration(dimensions, hyperstack):
    n_planes = int(np.prod(dimensions))
    pixels = np.arange(n_planes * 4 * 5, dtype=np.uint16).reshape(*dimensions, 4, 5)
    imp = api.from_numpy(pixels)
    api.set_calibration(imp, unit="um", pixel_depth=2, frame_interval=5, origin=(1, -2, 3))

    data, kwargs, _ = api.to_napari_layer(imp, hyperstack=hyperstack)
    assert data.shape == (pixels.shape if hyperstack else (n_planes, 4, 5))
    assert len(kwargs["scale"]) == len(kwargs["translate"]) == data.ndim
    assert kwargs["metadata"]["axes"] == "TZCYX"
    assert kwargs["metadata"]["dimensions"] == dimensions
    for metadata in (kwargs, kwargs["metadata"]):
        restored = api.from_napari_layer(data, metadata)
        np.testing.assert_array_equal(api.to_numpy(restored, hyperstack=True), pixels)
        cal = restored.calibration
        assert (cal.frame_interval, cal.pixel_depth, cal.z_origin) == (5, 2, 3)


_RGB_STACKS = [
    ((1, 1, 2), "CYXS"),
    ((1, 2, 1), "ZYXS"),
    ((2, 1, 1), "TYXS"),
    ((2, 2, 1), "TZCYXS"),
    ((1, 2, 2), "TZCYXS"),
    ((2, 1, 2), "TZCYXS"),
    ((2, 2, 2), "TZCYXS"),
]


def _calibrated_rgb(dimensions):
    pixels = np.arange(int(np.prod(dimensions)) * 4 * 5 * 3, dtype=np.uint8)
    imp = api.from_numpy(pixels.reshape(*dimensions, 4, 5, 3), rgb=True)
    api.set_calibration(
        imp, unit="µm", pixel_width=0.25, pixel_height=0.5, pixel_depth=2.0,
        origin=(1.25, -2.5, 3.0), frame_interval=4.5,
    )
    return imp


def _assert_rgb_round_trip(source, data, kwargs):
    assert kwargs["rgb"] is True
    assert len(kwargs["scale"]) == len(kwargs["translate"]) == data.ndim - 1
    restored = api.from_napari_layer(data, kwargs)
    assert restored.image_type == COLOR_RGB
    assert (restored.n_frames, restored.n_slices, restored.n_channels) == (
        source.n_frames, source.n_slices, source.n_channels,
    )
    np.testing.assert_array_equal(
        api.to_numpy(restored, hyperstack=True), api.to_numpy(source, hyperstack=True)
    )
    cal = restored.calibration
    assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (0.25, 0.5, 2.0)
    assert (cal.x_origin, cal.y_origin, cal.z_origin) == (1.25, -2.5, 3.0)
    assert cal.frame_interval == 4.5


@pytest.mark.parametrize("hyperstack", [False, True])
@pytest.mark.parametrize("dimensions, axes", _RGB_STACKS)
def test_napari_rgb_round_trip_preserves_planes_and_calibration(dimensions, axes, hyperstack):
    imp = _calibrated_rgb(dimensions)
    data, kwargs, _ = api.to_napari_layer(imp, hyperstack=hyperstack)
    expected_shape = (*dimensions, 4, 5, 3) if hyperstack else (np.prod(dimensions), 4, 5, 3)
    assert data.shape == expected_shape
    assert kwargs["metadata"]["axes"] == ("TZCYXS" if hyperstack else axes)
    assert kwargs["metadata"]["dimensions"] == dimensions
    _assert_rgb_round_trip(imp, data, kwargs)


@pytest.mark.parametrize("dimensions, axes", _RGB_STACKS)
def test_napari_rgb_ome_tiff_round_trip(tmp_path, dimensions, axes):
    imp = _calibrated_rgb(dimensions)
    source = api.save_ome_tiff(imp, tmp_path / "source.ome.tif")
    (data, kwargs, _), = napari_npe2._reader_function(source)
    path = tmp_path / "rgb.ome.tif"
    assert napari_npe2.write_single_image(path, data, kwargs) == [str(path)]
    (reopened, meta, layer_type), = napari_npe2._reader_function(path)
    assert layer_type == "image"
    expected_shape = (*dimensions, 4, 5, 3) if axes == "TZCYXS" else (2, 4, 5, 3)
    assert data.shape == reopened.shape == expected_shape
    assert meta["metadata"]["axes"] == axes
    assert meta["metadata"]["dimensions"] == dimensions
    _assert_rgb_round_trip(imp, reopened, meta)


@pytest.mark.parametrize("axes, dimensions", [("ZYX", (2, 3, 2)), ("TZCYX", (2, 3, 3))])
def test_napari_does_not_reshape_stack_from_unrelated_or_stale_metadata(axes, dimensions):
    data = np.zeros((12, 4, 5), dtype=np.uint8)
    imp = api.from_napari_layer(data, {"axes": axes, "dimensions": dimensions})
    assert (imp.n_frames, imp.n_slices, imp.n_channels) == (1, 12, 1)


@pytest.mark.parametrize("shape", [(2, 3, 2, 4, 5), (2, 3, 1, 4, 5), (3, 4, 5)])
def test_napari_reader_preserves_multi_axis_images_and_compact_z_stacks(tmp_path, shape):
    pixels = np.arange(np.prod(shape), dtype=np.uint16).reshape(shape)
    path = api.save_ome_tiff(api.from_numpy(pixels), tmp_path / "stack.ome.tif")
    reader = napari_npe2.get_reader(path)
    assert reader is not None
    (data, kwargs, layer_type), = reader(path)
    assert layer_type == "image"
    np.testing.assert_array_equal(data, pixels)
    assert len(kwargs["scale"]) == pixels.ndim


@pytest.mark.parametrize("hyperstack", [False, True])
def test_napari_mixed_units_preserve_volume_and_coordinates(hyperstack):
    imp = api.from_numpy(np.ones((2, 2, 2), dtype=np.uint8))
    api.set_calibration(
        imp, pixel_width=0.5, pixel_height=500, pixel_depth=1000, unit="µm",
        origin=(1.25, -2.5, 3.75),
    )
    imp.calibration.set_y_unit("nm")
    imp.calibration.set_z_unit("nm")
    data, kwargs, _ = api.to_napari_layer(imp, hyperstack=hyperstack)
    assert kwargs["scale"] == ((1, 1, 1, 0.5, 0.5) if hyperstack else (1, 0.5, 0.5))
    translation = (-3.75, 1.25, -0.625)
    assert kwargs["translate"] == ((0, -3.75, 0, 1.25, -0.625) if hyperstack else translation)
    meta = kwargs["metadata"]
    assert meta["unit"] == "µm"
    assert (meta["pixel_depth"], meta["pixel_height"], meta["pixel_width"]) == (1, 0.5, 0.5)

    restored = api.from_napari_layer(data, kwargs)
    cal = restored.calibration
    assert (cal.get_z_unit(), cal.get_y_unit(), cal.get_x_unit()) == ("µm",) * 3
    assert (cal.z_origin, cal.y_origin, cal.x_origin) == (3.75, -2.5, 1.25)
    assert (cal.get_z(1), cal.get_y(1), cal.get_x(1)) == (-2.75, 1.75, -0.125)
    for image in (imp, restored):
        _, (row,) = api.analyze_objects_3d(image, is_labels=True)
        assert row["volume"] == 2.0
        assert row["unit"] == "µm"

    # A consumer may keep only the nested metadata.
    fallback = api.from_napari_layer(data, meta).calibration
    assert (fallback.z_origin, fallback.y_origin, fallback.x_origin) == (3.75, -2.5, 1.25)
    assert (fallback.pixel_depth, fallback.pixel_height, fallback.pixel_width) == (1, 0.5, 0.5)


def test_napari_converts_only_metadata_sizes_when_axis_units_are_present():
    data = np.ones((2, 3, 4), dtype=np.uint8)
    fields = {
        "unit": "µm", "y_unit": "nm", "z_unit": "nm",
        "pixel_width": 0.5, "pixel_height": 500, "pixel_depth": 1000,
    }
    cal = api.from_napari_layer(data, fields).calibration
    assert (cal.pixel_depth, cal.pixel_height, cal.pixel_width) == (1, 0.5, 0.5)
    cal = api.from_napari_layer(data, {"metadata": fields, "scale": (2, 1, 1)}).calibration
    assert (cal.pixel_depth, cal.pixel_height, cal.pixel_width) == (2, 1, 1)
    assert (cal.get_z_unit(), cal.get_y_unit(), cal.get_x_unit()) == ("µm",) * 3


@pytest.mark.parametrize(
    "scale",
    [
        (0, 1),
        (1, -0.5),
        (np.nan, 1, 1),
        (np.inf, 1, 1, 1, 1),
        (1, -np.inf, 1, 1, 1),
        (True, 1),
        (1, np.bool_(True)),
        ("2", 1),
        (None, 1),
    ],
)
def test_napari_rejects_invalid_scale(scale):
    data = np.zeros((2,) * len(scale), dtype=np.uint8)
    with pytest.raises(ValueError, match="scale"):
        api.from_napari_layer(data, {"scale": scale})


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_napari_rejects_nonfinite_translation(bad):
    data = np.zeros((2, 3, 4), dtype=np.uint8)
    with pytest.raises(ValueError, match="translate"):
        api.from_napari_layer(data, {"translate": (0, bad, -1)})


def test_napari_edited_transforms_override_snapshot_metadata():
    imp = api.from_numpy(np.ones((2, 3, 4), dtype=np.uint8))
    api.set_calibration(imp, unit="um", pixel_width=0.1, origin=(3, 2, 1))
    data, kwargs, _ = api.to_napari_layer(imp)
    assert api.from_napari_layer(data, kwargs).calibration.get_x(3) == 0
    kwargs.update(scale=(4, 0.5, 0.25), translate=(8, -1.5, 0.5))
    cal = api.from_napari_layer(data, kwargs).calibration
    assert (cal.pixel_depth, cal.pixel_height, cal.pixel_width) == (4, 0.5, 0.25)
    assert (cal.z_origin, cal.y_origin, cal.x_origin) == (-2, 3, -2)


@pytest.mark.parametrize("axes", ["TYX", "CYX"])
def test_napari_nonspatial_axis_does_not_shift_z(axes):
    imp = api.from_numpy(np.ones((3, 2, 2), dtype=np.uint8), axes=axes)
    api.set_calibration(imp, unit="µm", pixel_depth=2, origin=(-1, 2, 3), frame_interval=5)
    data, kwargs, _ = api.to_napari_layer(imp)
    assert kwargs["translate"] == (0, -2, 1)
    kwargs["translate"] = (17, 3, -4)
    cal = api.from_napari_layer(data, kwargs).calibration
    assert (cal.z_origin, cal.y_origin, cal.x_origin) == (3, -3, 4)
    assert (cal.pixel_depth, cal.frame_interval) == (2, 5)


@pytest.mark.parametrize("axis,unit", [("y", "pixel"), ("y", "sec"), ("z", "pixel")])
def test_napari_rejects_incompatible_spatial_units(axis, unit):
    imp = api.from_numpy(np.ones((2, 2, 2), dtype=np.uint8))
    api.set_calibration(imp, unit="µm")
    getattr(imp.calibration, f"set_{axis}_unit")(unit)
    with pytest.raises(ValueError, match=rf"Incompatible spatial units.*{axis.upper()}.*{unit}"):
        api.to_napari_layer(imp)


@pytest.mark.parametrize(
    "unit,size",
    [
        ("pm", 500000), ("Å", 5000), ("angstrom", 5000), ("microns", 0.5),
        ("mm", 0.0005), ("cm", 0.00005), ("m", 0.0000005), ("inch", 0.5 / 25400),
    ],
)
def test_napari_converts_y_and_allows_unused_pixel_z(unit, size):
    imp = api.from_numpy(np.ones((3, 4), dtype=np.uint8))
    api.set_calibration(imp, unit="um", pixel_height=size, origin=(2, -3))
    imp.calibration.set_y_unit(unit)
    imp.calibration.set_z_unit("pixel")
    data, kwargs, _ = api.to_napari_layer(imp)
    assert kwargs["scale"] == pytest.approx((0.5, 1))
    assert kwargs["translate"] == pytest.approx((1.5, -2))
    cal = api.from_napari_layer(data, kwargs).calibration
    assert (cal.y_origin, cal.x_origin) == pytest.approx((-3, 2))


def test_napari_layer_bridge_image_lazy_and_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    imp = api.from_numpy(np.arange(12, dtype=np.uint8).reshape(3, 4), title="img2d")
    api.set_calibration(imp, pixel_width=0.5, pixel_height=0.25, unit="µm")
    img_data, img_meta, img_type = annotations.annotations_to_napari_layer(imp)
    assert img_type == "image"
    assert np.array_equal(img_data, np.arange(12, dtype=np.uint8).reshape(3, 4))
    imp_back = annotations.annotations_from_napari_layer(img_data, img_meta, layer_type="image")
    assert isinstance(imp_back, ImagePlus)
    assert imp_back.calibration.pixel_width == pytest.approx(0.5)

    # Missing dask raises actionable ImportError when lazy=True
    real_import = builtins.__import__

    def _block_dask(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "dask" or name.startswith("dask."):
            raise ImportError("No module named 'dask'")
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(sys.modules, "dask", raising=False)
    monkeypatch.delitem(sys.modules, "dask.array", raising=False)
    monkeypatch.setattr(builtins, "__import__", _block_dask)
    with pytest.raises(ImportError, match="pip install"):
        annotations.annotations_to_napari_layer(imp, lazy=True)
    monkeypatch.undo()

    # Mock dask lazy=True verification
    dask_mod = types.ModuleType("dask")
    da_mod = types.ModuleType("dask.array")

    class _MockDaskArray:
        def __init__(self, arr: np.ndarray, chunks: Any = "auto") -> None:
            self._arr = arr
            self.shape = arr.shape
            self.dtype = arr.dtype
            self.ndim = arr.ndim
            self.chunks = chunks

        def compute(self) -> np.ndarray:
            return self._arr

    da_mod.from_array = lambda arr, chunks="auto": _MockDaskArray(arr, chunks=chunks)  # type: ignore[attr-defined]
    dask_mod.array = da_mod  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "dask", dask_mod)
    monkeypatch.setitem(sys.modules, "dask.array", da_mod)
    lazy_data, _, lazy_type = annotations.annotations_to_napari_layer(imp, lazy=True)
    assert lazy_type == "image"
    assert isinstance(lazy_data, _MockDaskArray)
    assert np.array_equal(lazy_data.compute(), img_data)

    with pytest.raises(ValueError, match="Unsupported Napari layer_type"):
        annotations.annotations_to_napari_layer(imp, layer_type="surface")
    with pytest.raises(ValueError, match="Unsupported Napari layer_type"):
        annotations.annotations_from_napari_layer(img_data, layer_type="surface")
