"""Comprehensive tests for `pyfiji.ext.classify` (B41-4)."""
from __future__ import annotations

import ast
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import classify
from pyfiji.ext.classify import (
    ClassificationMetrics,
    ObjectClassifierModel,
    PixelClassifierModel,
    classifier_from_json,
    classifier_to_json,
    extract_pixel_features_2d,
    extract_pixel_features_3d,
    predict_object_classes,
    predict_pixel_labels,
    predict_pixel_probabilities,
    train_object_classifier,
    train_pixel_classifier,
)
from pyfiji.ij1 import roi as roi_mod
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.results_table import ResultsTable

_REPO_ROOT = Path(__file__).resolve().parent.parent
_CLASSIFY_PATH = _REPO_ROOT / "src" / "pyfiji" / "ext" / "classify.py"
_TEST_PATH = Path(__file__).resolve()

_FORBIDDEN_NAMES = frozenset(
    {
        "run",
        "open",
        "close",
        "show",
        "read",
        "write",
        "reset",
        "update",
        "draw",
        "copy",
        "get",
        "set",
        "clear",
        "items",
        "keys",
        "values",
        "split",
        "join",
        "load",
        "save",
        "apply",
        "process",
        "filter",
        "getattr",
        "connect",
        "NotTranscribed",
    }
)


def test_lf_only_and_port_barrier_hygiene():
    """Write-set files must use LF-only without BOM and obey cleanroom rules."""
    for path in (_CLASSIFY_PATH, _TEST_PATH):
        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM in {path}"
        assert b"\r\n" not in raw, f"CRLF detected in {path}"

    src_text = _CLASSIFY_PATH.read_text(encoding="utf-8")
    assert src_text.startswith('"""NOT A TRANSCRIPTION — ')
    assert "NotTranscribed" not in src_text
    assert "getattr(" not in src_text
    assert ".connect(" not in src_text
    for pkg in ("PySide6", "scipy", "skimage", "PIL", "sklearn"):
        assert f"import {pkg}" not in src_text
        assert f"from {pkg}" not in src_text

    tree = ast.parse(src_text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            assert node.name not in _FORBIDDEN_NAMES, f"Forbidden def: {node.name}"
        elif isinstance(node, ast.Name):
            assert node.id not in _FORBIDDEN_NAMES, f"Forbidden Name: {node.id}"
        elif isinstance(node, ast.Attribute):
            assert node.attr not in _FORBIDDEN_NAMES, f"Forbidden attr: {node.attr}"
        elif isinstance(node, ast.keyword) and node.arg is not None:
            assert node.arg not in _FORBIDDEN_NAMES, f"Forbidden kwarg: {node.arg}"


def test_zero_pyside6_fresh_subprocess():
    """Importing and executing `pyfiji.ext.classify` with PySide6 blocked must succeed."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import numpy as np; "
        "from pyfiji.ext import classify; "
        "assert 'PySide6' in sys.modules and sys.modules['PySide6'] is None; "
        "rng = np.random.default_rng(7); "
        "img = rng.normal(10.0, 1.0, (24, 24)); "
        "img[8:16, 8:16] = 100.0; "
        "lbl = np.zeros((24, 24), dtype=np.int32); "
        "lbl[0:5, 0:5] = 1; "
        "lbl[10:14, 10:14] = 2; "
        "m = classify.train_pixel_classifier(img, lbl, sigmas=(1.0,), n_trees=5, max_depth=4); "
        "p = classify.predict_pixel_probabilities(m, img); "
        "assert p.shape == (2, 24, 24) and np.allclose(p.sum(axis=0), 1.0); "
        "om = classify.train_object_classifier([{'a': 1.0}, {'a': 10.0}, {'a': 1.5}, {'a': 9.5}], [0, 1, 0, 1], n_trees=5); "
        "pred = classify.predict_object_classes(om, [{'a': 1.2}, {'a': 9.8}]); "
        "assert pred.tolist() == [0, 1]; "
        "m2 = classify.classifier_from_json(classify.classifier_to_json(m)); "
        "assert np.array_equal(classify.predict_pixel_labels(m2, img), classify.predict_pixel_labels(m, img)); "
        "qt = [k for k in sys.modules if k == 'PySide6' or k.startswith('PySide6.')]; "
        "assert qt == ['PySide6'] or not qt"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_extract_pixel_features_2d_shapes_names_and_physics():
    """2D feature extraction handles grayscale, RGB, multi-channel, and ImagePlus inputs."""
    img = np.full((32, 40), 50.0, dtype=np.float64)
    feats, names = extract_pixel_features_2d(img)
    # Default: 3 sigmas * (gaussian + gradient + laplacian + dog + 2*hessian + 2*structure) = 24
    assert feats.shape == (24, 32, 40)
    assert feats.dtype == np.float32
    assert len(names) == 24
    assert names[0] == "gaussian_s1"
    # Constant image has exact ~50 gaussian and ~0 derivatives/energy at all scales
    for f_idx, fname in enumerate(names):
        if fname.startswith("gaussian_"):
            assert np.allclose(feats[f_idx], 50.0, atol=1e-4)
        else:
            assert np.allclose(feats[f_idx], 0.0, atol=1e-4)

    # Horizontal bright ridge: high coherency, negative Hessian eigenvalue across ridge
    yy, xx = np.mgrid[0:32, 0:40]
    ridge = 100.0 * np.exp(-0.5 * ((yy - 16.0) / 1.5) ** 2)
    f_ridge, n_ridge = extract_pixel_features_2d(
        ridge, sigmas=(1.0,), features=("hessian", "structure")
    )
    assert n_ridge == (
        "hessian_l1_s1",
        "hessian_l2_s1",
        "structure_energy_s1",
        "structure_coherency_s1",
    )
    assert float(f_ridge[1, 16, 20]) < -5.0
    assert float(f_ridge[3, 16, 20]) > 0.9

    # RGB (H, W, 3) & multi-channel (C, H, W)
    rgb = np.zeros((20, 24, 3), dtype=np.uint8)
    rgb[:, :, 0] = 10
    rgb[:, :, 1] = 80
    rgb[:, :, 2] = 200
    f_rgb, n_rgb = extract_pixel_features_2d(
        rgb, sigmas=(1.0,), features=("gaussian", "gradient")
    )
    assert f_rgb.shape == (6, 20, 24)
    assert n_rgb == (
        "c0_gaussian_s1",
        "c0_gradient_s1",
        "c1_gaussian_s1",
        "c1_gradient_s1",
        "c2_gaussian_s1",
        "c2_gradient_s1",
    )
    assert np.allclose(f_rgb[0], 10.0, atol=1e-3)
    assert np.allclose(f_rgb[2], 80.0, atol=1e-3)
    assert np.allclose(f_rgb[4], 200.0, atol=1e-3)

    # Packed ImagePlus COLOR_RGB
    packed = (
        (0xFF << 24)
        | (rgb[:, :, 0].astype(np.uint32) << 16)
        | (rgb[:, :, 1].astype(np.uint32) << 8)
        | rgb[:, :, 2].astype(np.uint32)
    )
    imp_rgb = ImagePlus.from_array("rgb", packed, image_type=COLOR_RGB)
    f_imp_rgb, n_imp_rgb = extract_pixel_features_2d(
        imp_rgb, sigmas=(1.0,), features=("gaussian", "gradient")
    )
    assert n_imp_rgb == n_rgb
    assert np.allclose(f_imp_rgb, f_rgb, atol=1e-5)

    # Multi-channel (2, H, W)
    mc = np.stack((np.full((16, 18), 5.0), np.full((16, 18), 25.0)), axis=0)
    f_mc, n_mc = extract_pixel_features_2d(mc, sigmas=(1.5,), features=("gaussian",))
    assert f_mc.shape == (2, 16, 18)
    assert n_mc == ("c0_gaussian_s1.5", "c1_gaussian_s1.5")

    with pytest.raises(ValueError, match="Unknown feature family"):
        extract_pixel_features_2d(img, features=("bogus",))
    with pytest.raises(ValueError, match="sigmas"):
        extract_pixel_features_2d(img, sigmas=())
    with pytest.raises(ValueError, match="finite and > 0"):
        extract_pixel_features_2d(img, sigmas=(-1.0,))


def test_extract_pixel_features_3d_shapes_names_and_thin_stack():
    """3D feature extraction works on NumPy volumes, thin Z stacks, and ImagePlus stacks."""
    vol = np.zeros((3, 18, 20), dtype=np.float32)  # Z=3 < 3*sigma (tests reflection bounds)
    vol[1, 6:12, 7:13] = 100.0
    feats, names = extract_pixel_features_3d(vol, sigmas=(1.0, 2.0))
    # 2 sigmas * (gaussian + gradient + laplacian + dog + 3*hessian + 2*structure) = 18
    assert feats.shape == (18, 3, 18, 20)
    assert feats.dtype == np.float32
    assert len(names) == 18
    assert "hessian_l3_s1" in names
    assert "structure_coherency_s2" in names
    assert np.all(np.isfinite(feats))

    imp_3d = ImagePlus.from_array("vol", vol)
    feats_imp, names_imp = extract_pixel_features_3d(imp_3d, sigmas=(1.0, 2.0))
    assert names_imp == names
    assert np.allclose(feats_imp, feats, atol=1e-5)


def test_train_and_segment_2d_multiscale_blobs_textures_filaments():
    """Sparse scribble training separates background, blobs, texture, and filaments (>0.95 acc)."""
    rng = np.random.default_rng(123)
    h, w = 160, 160
    yy, xx = np.mgrid[0:h, 0:w]

    # Ground-truth classes:
    # 1 = smooth background (intensity ~20)
    # 2 = bright circular blobs (intensity ~185)
    # 3 = high-frequency checkerboard texture patch (alternating 20 / 160)
    # 4 = thin bright filament ridge (intensity ~150, width ~3 px)
    gt = np.ones((h, w), dtype=np.int32)
    img = rng.normal(20.0, 2.5, size=(h, w))

    for cy, cx, r in [(35, 40, 14), (120, 45, 13), (40, 125, 13)]:
        blob = ((yy - cy) ** 2 + (xx - cx) ** 2) <= r * r
        gt[blob] = 2
        img[blob] = 185.0 + rng.normal(0.0, 4.0, size=int(np.sum(blob)))

    tex_mask = (yy >= 95) & (yy < 145) & (xx >= 95) & (xx < 145)
    gt[tex_mask] = 3
    img[tex_mask] = (
        90.0
        + 60.0 * np.sin(2.0 * np.pi * yy[tex_mask] / 6.0) * np.sin(2.0 * np.pi * xx[tex_mask] / 6.0)
        + rng.normal(0.0, 3.0, size=int(np.sum(tex_mask)))
    )

    fil = (np.abs(yy - 78) <= 1.5) & (xx >= 15) & (xx <= 145)
    gt[fil] = 4
    img[fil] = 150.0 + rng.normal(0.0, 3.0, size=int(np.sum(fil)))

    # Sparse scribbles (only a tiny fraction of pixels labeled)
    scribbles = np.zeros((h, w), dtype=np.int32)
    scribbles[5:22, 5:22] = 1
    scribbles[14:21, 30:50] = 1
    scribbles[135:152, 5:22] = 1
    scribbles[24:46, 38:42] = 2
    scribbles[100:140, 105:135] = 3
    scribbles[77:80, 30:110] = 4
    scribbles[scribbles != gt] = 0

    model = train_pixel_classifier(
        img,
        scribbles,
        sigmas=(1.0, 2.0, 4.0),
        n_trees=25,
        max_depth=8,
        min_samples_leaf=4,
        max_samples_per_class=800,
        class_names=("bg", "blobs", "texture", "filament"),
        seed=42,
    )
    assert isinstance(model, PixelClassifierModel)
    assert model.classes == (1, 2, 3, 4)
    assert model.class_names == ("bg", "blobs", "texture", "filament")
    assert model.ndim == 2
    assert isinstance(model.metrics, ClassificationMetrics)
    assert model.metrics.accuracy > 0.96
    assert model.metrics.oob_accuracy is not None and model.metrics.oob_accuracy > 0.94
    assert model.metrics.macro_f1 > 0.95
    assert model.metrics.mean_iou > 0.92
    assert model.metrics.confusion_matrix.shape == (4, 4)
    assert tuple(model.metrics.feature_importances) == model.feature_names
    assert math.isclose(sum(model.metrics.feature_importances[k] for k in model.metrics.feature_importances), 1.0, rel_tol=1e-6)

    probs = predict_pixel_probabilities(model, img)
    assert probs.shape == (4, h, w)
    assert probs.dtype == np.float32
    assert np.all(probs >= 0.0) and np.all(probs <= 1.0)
    assert np.allclose(probs.sum(axis=0), 1.0, atol=1e-5)

    probs_batched = predict_pixel_probabilities(model, img, batch_rows=17)
    assert np.array_equal(probs_batched, probs)

    preds = predict_pixel_labels(model, img)
    assert preds.shape == (h, w)
    assert preds.dtype == np.int32
    seg_acc = float(np.mean(preds == gt))
    assert seg_acc > 0.95, f"Expected >0.95 segmentation accuracy, got {seg_acc:.4f}"

    # Confidence thresholding sets uncertain pixels to 0
    confident = predict_pixel_labels(model, img, min_confidence=0.99)
    assert np.any(confident == 0)
    assert np.all((confident == 0) | (confident == preds))


def test_train_pixel_classifier_roi_mapping_scribbles():
    """Roi-mapping scribbles (RECTANGLE, OVAL, POLYGON, FREELINE, POINT) train accurately."""
    rng = np.random.default_rng(77)
    h, w = 96, 96
    yy, xx = np.mgrid[0:h, 0:w]
    gt = np.ones((h, w), dtype=np.int32)
    img = rng.normal(15.0, 2.0, size=(h, w))

    disk1 = ((yy - 32) ** 2 + (xx - 60) ** 2) <= 14 ** 2
    disk2 = ((yy - 68) ** 2 + (xx - 30) ** 2) <= 12 ** 2
    gt[disk1 | disk2] = 2
    img[disk1 | disk2] = 170.0 + rng.normal(0.0, 3.0, size=int(np.sum(disk1 | disk2)))

    imp = ImagePlus.from_array("cells", img.astype(np.float32))
    bg_line = roi_mod.polygon_roi_from_points([5, 40, 85], [10, 12, 10], roi_mod.FREELINE)
    bg_rect = roi_mod.Roi(60, 70, 20, 15, type=roi_mod.RECTANGLE)
    fg_oval = roi_mod.Roi(53, 25, 14, 14, type=roi_mod.OVAL)
    fg_pts = roi_mod.make_point_roi([30, 31, 29], [68, 69, 67])

    model = train_pixel_classifier(
        imp,
        {
            "background": [bg_line, bg_rect],
            "cells": [fg_oval, fg_pts],
        },
        sigmas=(1.0, 2.0),
        n_trees=20,
        max_depth=6,
        seed=11,
    )
    assert model.classes == (1, 2)
    assert model.class_names == ("background", "cells")
    preds = predict_pixel_labels(model, imp)
    acc = float(np.mean(preds == gt))
    assert acc > 0.96, f"ROI-trained segmentation accuracy was {acc:.4f}"

    # Integer-keyed ROI mapping with polygon ROI
    poly_bg = roi_mod.polygon_roi_from_points([2, 20, 20, 2], [2, 2, 20, 20], roi_mod.POLYGON)
    model_int = train_pixel_classifier(
        img,
        {10: [poly_bg], 20: [fg_oval]},
        sigmas=(1.0, 2.0),
        n_trees=15,
        max_depth=5,
        seed=5,
    )
    assert model_int.classes == (10, 20)
    assert model_int.class_names == ("class_10", "class_20")
    preds_int = predict_pixel_labels(model_int, img)
    assert set(np.unique(preds_int).tolist()).issubset({10, 20})


def test_train_and_segment_3d_volume():
    """3D volume pixel classification achieves high accuracy with sparse 3D scribbles and slice ROIs."""
    rng = np.random.default_rng(303)
    depth, h, w = 16, 48, 48
    zz, yy, xx = np.mgrid[0:depth, 0:h, 0:w]
    vol = rng.normal(15.0, 2.0, size=(depth, h, w))
    sphere = ((zz - 8.0) ** 2 + (yy - 24.0) ** 2 + (xx - 24.0) ** 2) <= 6.5 ** 2
    gt = np.where(sphere, 2, 1).astype(np.int32)
    vol[sphere] = 140.0 + rng.normal(0.0, 3.0, size=int(np.sum(sphere)))

    scribbles = np.zeros((depth, h, w), dtype=np.int32)
    scribbles[0:4, 2:14, 2:14] = 1
    scribbles[12:16, 34:46, 34:46] = 1
    scribbles[6:10, 21:27, 21:27] = 2

    model = train_pixel_classifier(
        vol,
        scribbles,
        sigmas=(1.0, 2.0),
        n_trees=20,
        max_depth=6,
        seed=42,
    )
    assert model.ndim == 3
    probs = predict_pixel_probabilities(model, vol)
    assert probs.shape == (2, depth, h, w)
    assert np.allclose(probs.sum(axis=0), 1.0, atol=1e-5)

    probs_batched = predict_pixel_probabilities(model, vol, batch_rows=7)
    assert np.array_equal(probs_batched, probs)

    preds = predict_pixel_labels(model, vol)
    assert preds.shape == (depth, h, w)
    acc = float(np.mean(preds == gt))
    assert acc > 0.97, f"3D segmentation accuracy was {acc:.4f}"

    # 3D training via slice-positioned ROIs
    bg_roi = roi_mod.Roi(2, 2, 12, 12, type=roi_mod.RECTANGLE, slice=2)
    fg_roi = roi_mod.Roi(21, 21, 6, 6, type=roi_mod.RECTANGLE, slice=9)
    model_roi = train_pixel_classifier(
        vol,
        {"bg": [bg_roi], "sphere": [fg_roi]},
        sigmas=(1.0, 2.0),
        n_trees=15,
        max_depth=5,
        seed=9,
    )
    assert model_roi.ndim == 3
    preds_roi = predict_pixel_labels(model_roi, vol)
    assert float(np.mean(preds_roi == gt)) > 0.95


def test_object_classifier_results_table_and_row_dicts():
    """Object classifier trains and predicts on ResultsTable and row dicts accurately."""
    rng = np.random.default_rng(99)

    def _build_dataset(n_per_class: int) -> tuple[ResultsTable, list[dict], list[str]]:
        rt = ResultsTable()
        rows: list[dict] = []
        labels: list[str] = []
        specs = [
            ("nuclei", 120.0, 15.0, 210.0, 12.0, 0.90, 0.04),
            ("debris", 450.0, 45.0, 60.0, 8.0, 0.35, 0.08),
            ("mitotic", 95.0, 10.0, 240.0, 10.0, 0.62, 0.05),
        ]
        idx = 0
        for cls_name, a_mu, a_sd, m_mu, m_sd, c_mu, c_sd in specs:
            for _ in range(n_per_class):
                area = float(rng.normal(a_mu, a_sd))
                mean_val = float(rng.normal(m_mu, m_sd))
                circ = float(np.clip(rng.normal(c_mu, c_sd), 0.05, 1.0))
                rt.increment_counter()
                rt.set_label(f"obj_{idx}", idx)
                rt.add_value("Area", area)
                rt.add_value("Mean", mean_val)
                rt.add_value("Circ.", circ)
                rt.set_value("Note", idx, f"tag_{cls_name}")
                rows.append(
                    {
                        "Label": f"obj_{idx}",
                        "Area": area,
                        "Mean": mean_val,
                        "Circ.": circ,
                        "Note": f"tag_{cls_name}",
                    }
                )
                labels.append(cls_name)
                idx += 1
        return rt, rows, labels

    rt_train, rows_train, y_train = _build_dataset(30)
    rt_test, rows_test, y_test = _build_dataset(20)

    model = train_object_classifier(rt_train, y_train, n_trees=30, max_depth=6, seed=42)
    assert isinstance(model, ObjectClassifierModel)
    assert model.classes == ("debris", "mitotic", "nuclei")
    assert model.feature_names == ("Area", "Mean", "Circ.")
    assert model.metrics is not None
    assert model.metrics.accuracy > 0.95
    assert model.metrics.oob_accuracy is not None and model.metrics.oob_accuracy > 0.90

    preds_rt, probs_rt = predict_object_classes(model, rt_test, return_probabilities=True)
    assert probs_rt.shape == (60, 3)
    assert np.allclose(probs_rt.sum(axis=1), 1.0, atol=1e-5)
    assert float(np.mean(preds_rt == np.asarray(y_test))) > 0.95

    preds_dicts = predict_object_classes(model, rows_test)
    assert np.array_equal(preds_dicts, preds_rt)

    # Explicit feature_columns subset on row dicts with integer labels
    y_int = [0 if lbl == "debris" else 1 for lbl in y_train]
    model_sub = train_object_classifier(
        rows_train, y_int, feature_columns=("Area", "Mean"), n_trees=20, seed=7
    )
    assert model_sub.classes == (0, 1)
    assert model_sub.feature_names == ("Area", "Mean")
    preds_sub = predict_object_classes(model_sub, rows_test)
    y_test_int = np.array([0 if lbl == "debris" else 1 for lbl in y_test])
    assert float(np.mean(preds_sub == y_test_int)) > 0.95


def test_classifier_json_roundtrip_bit_exact(tmp_path: Path):
    """JSON serialization round-trips pixel and object models with bit-exact predictions."""
    rng = np.random.default_rng(55)
    img = rng.normal(25.0, 3.0, size=(40, 40))
    img[10:25, 12:28] = 160.0 + rng.normal(0.0, 3.0, size=(15, 16))
    scribbles = np.zeros((40, 40), dtype=np.int32)
    scribbles[0:8, 0:8] = 1
    scribbles[14:20, 16:22] = 2

    px_model = train_pixel_classifier(
        img, scribbles, sigmas=(1.0, 2.0), n_trees=15, max_depth=6, seed=17
    )
    json_str = classifier_to_json(px_model)
    parsed = json.loads(json_str)
    assert parsed["model_type"] == "pixel"

    px_from_text = classifier_from_json(json_str)
    assert isinstance(px_from_text, PixelClassifierModel)
    assert px_from_text.classes == px_model.classes
    assert px_from_text.class_names == px_model.class_names
    assert px_from_text.feature_names == px_model.feature_names
    assert px_from_text.sigmas == px_model.sigmas
    assert px_from_text.features == px_model.features
    assert px_from_text.ndim == px_model.ndim
    assert px_from_text.trees == px_model.trees
    assert px_from_text.metrics is not None and px_model.metrics is not None
    assert np.array_equal(px_from_text.metrics.confusion_matrix, px_model.metrics.confusion_matrix)

    px_path = tmp_path / "pixel_model.json"
    classifier_to_json(px_model, px_path)
    assert b"\r\n" not in px_path.read_bytes()
    px_from_file = classifier_from_json(px_path)
    px_from_path_str = classifier_from_json(str(px_path))

    probs_orig = predict_pixel_probabilities(px_model, img)
    assert np.array_equal(predict_pixel_probabilities(px_from_text, img), probs_orig)
    assert np.array_equal(predict_pixel_probabilities(px_from_file, img), probs_orig)
    assert np.array_equal(predict_pixel_probabilities(px_from_path_str, img), probs_orig)
    assert np.array_equal(
        predict_pixel_labels(px_from_file, img),
        predict_pixel_labels(px_model, img),
    )

    # Object classifier JSON round-trip
    rows = [
        {"Area": 10.0, "Mean": 50.0},
        {"Area": 12.0, "Mean": 55.0},
        {"Area": 100.0, "Mean": 200.0},
        {"Area": 110.0, "Mean": 210.0},
    ]
    obj_model = train_object_classifier(rows, ["small", "small", "large", "large"], n_trees=12, seed=3)
    obj_path = tmp_path / "object_model.json"
    obj_json = classifier_to_json(obj_model, obj_path)
    obj_loaded = classifier_from_json(obj_path)
    assert isinstance(obj_loaded, ObjectClassifierModel)
    assert obj_loaded.classes == obj_model.classes
    assert obj_loaded.feature_names == obj_model.feature_names
    assert obj_loaded.trees == obj_model.trees
    assert classifier_to_json(obj_loaded) == obj_json

    test_rows = [{"Area": 11.0, "Mean": 52.0}, {"Area": 105.0, "Mean": 205.0}]
    orig_pred, orig_prob = predict_object_classes(obj_model, test_rows, return_probabilities=True)
    load_pred, load_prob = predict_object_classes(obj_loaded, test_rows, return_probabilities=True)
    assert np.array_equal(load_pred, orig_pred)
    assert np.array_equal(load_prob, orig_prob)
