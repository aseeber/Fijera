"""Degenerate-input, NaN/Inf and malformed-JSON contracts of `pyfiji.ext.classify`.

Each case asserts what unmodified `classify.py` does today, including the two
places where the error type is a raw `KeyError` / `JSONDecodeError` rather than
the module's usual `ValueError`.
"""

from __future__ import annotations

import json
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import classify as cl

_S = {"sigmas": (1.0,)}
_FAST = {"sigmas": (1.0,), "n_trees": 3, "max_depth": 2, "min_samples_leaf": 1}
_NUM = pytest.mark.filterwarnings("ignore::RuntimeWarning")


def _img() -> np.ndarray:
    return np.random.default_rng(0).normal(size=(8, 8))


def _labels() -> np.ndarray:
    lbl = np.zeros((8, 8), dtype=np.int32)
    lbl[0, 0] = 1
    lbl[7, 7] = 2
    return lbl


@pytest.fixture(scope="module")
def pixel_model():
    return cl.train_pixel_classifier(_img(), _labels(), **_FAST)


@pytest.fixture(scope="module")
def object_model():
    rows = [{"a": 1.0}, {"a": 9.0}, {"a": 1.5}, {"a": 9.5}]
    return cl.train_object_classifier(rows, [0, 1, 0, 1], n_trees=3)


# --- feature extraction -----------------------------------------------------


@pytest.mark.parametrize("shape", [(0, 0), (0, 5), (5, 0)])
def test_empty_image_rejected(shape):
    with pytest.raises(ValueError, match="spatial dimensions must be >= 1"):
        cl.extract_pixel_features_2d(np.zeros(shape), **_S)


@pytest.mark.parametrize("shape", [(5,), (2, 2, 2, 2)])
def test_bad_ndim_rejected(shape):
    with pytest.raises(ValueError, match="2D feature extraction expects"):
        cl.extract_pixel_features_2d(np.zeros(shape), **_S)


def test_single_pixel_image_features():
    stack, names = cl.extract_pixel_features_2d(np.array([[5.0]]), **_S)
    assert stack.shape == (8, 1, 1) and len(names) == 8 and stack.dtype == np.float32
    assert stack.ravel().tolist() == [5.0, 0, 0, 0, 0, 0, 0, 0]


def test_constant_image_has_flat_derivatives():
    stack, _ = cl.extract_pixel_features_2d(np.full((6, 6), 3.0), **_S)
    assert np.isfinite(stack).all()
    assert np.all(stack[0] == 3.0)
    assert np.abs(stack[1:]).max() < 1e-5


@_NUM
def test_nan_pixel_poisons_whole_gaussian_plane():
    img = np.zeros((6, 6))
    img[2, 2] = np.nan
    stack, _ = cl.extract_pixel_features_2d(img, **_S)
    assert np.isnan(stack[0]).all()


@_NUM
def test_inf_pixel_leaves_no_finite_gaussian_pixel():
    img = np.zeros((6, 6))
    img[2, 2] = np.inf
    stack, _ = cl.extract_pixel_features_2d(img, **_S)
    assert not np.isfinite(stack[0]).any()


# --- pixel training / prediction -------------------------------------------


@pytest.mark.parametrize(
    "lbl, msg",
    [
        (np.zeros((8, 8), dtype=int), "At least 2 positive labeled classes"),
        (np.pad(np.ones((1, 1), dtype=int), ((0, 7), (0, 7))), "At least 2 positive labeled classes"),
        (np.zeros((7, 8), dtype=int), "does not match image spatial shape"),
        (np.zeros(8, dtype=int), "labels must be 2D or 3D"),
    ],
)
def test_train_pixel_bad_labels(lbl, msg):
    with pytest.raises(ValueError, match=msg):
        cl.train_pixel_classifier(_img(), lbl, **_S)


def test_train_pixel_negative_label_rejected():
    lbl = _labels()
    lbl[3, 3] = -1
    with pytest.raises(ValueError, match="non-negative"):
        cl.train_pixel_classifier(_img(), lbl, **_S)


def test_train_pixel_empty_mapping_rejected():
    with pytest.raises(ValueError, match="At least 2 labeled classes"):
        cl.train_pixel_classifier(_img(), {}, **_S)


@_NUM
def test_train_pixel_with_nan_image_still_returns_model():
    img = _img()
    img[np.eye(8, dtype=bool)] = np.nan
    model = cl.train_pixel_classifier(img, _labels(), **_FAST)
    assert model.classes == (1, 2)


def test_predict_pixel_single_pixel_probabilities(pixel_model):
    probs = cl.predict_pixel_probabilities(pixel_model, np.array([[1.0]]))
    assert probs.shape == (2, 1, 1) and probs.dtype == np.float32
    assert probs.ravel().tolist() == pytest.approx([1 / 3, 2 / 3], abs=1e-6)


def test_predict_pixel_empty_image_rejected(pixel_model):
    with pytest.raises(ValueError, match="spatial dimensions must be >= 1"):
        cl.predict_pixel_probabilities(pixel_model, np.zeros((0, 0)))


@_NUM
def test_predict_pixel_nan_image_gives_finite_normalised_probs(pixel_model):
    img = _img()
    img[np.eye(8, dtype=bool)] = np.nan
    probs = cl.predict_pixel_probabilities(pixel_model, img)
    assert np.isfinite(probs).all()
    assert np.allclose(probs.sum(axis=0), 1.0, atol=1e-6)


@pytest.mark.parametrize("conf", [float("nan"), -0.1, 1.5, True, "x"])
def test_predict_labels_bad_min_confidence(pixel_model, conf):
    with pytest.raises(ValueError, match="min_confidence"):
        cl.predict_pixel_labels(pixel_model, _img(), min_confidence=conf)


def test_predict_pixel_wrong_model_type(object_model):
    with pytest.raises(TypeError, match="PixelClassifierModel"):
        cl.predict_pixel_probabilities(object_model, _img())


# --- object classifier -----------------------------------------------------


def test_train_object_empty_rejected():
    with pytest.raises(ValueError, match="empty table or zero feature columns"):
        cl.train_object_classifier([], [])


def test_train_object_single_class_rejected():
    with pytest.raises(ValueError, match="At least 2 distinct object classes"):
        cl.train_object_classifier([{"a": 1.0}, {"a": 2.0}], [0, 0])


def test_train_object_label_length_mismatch():
    with pytest.raises(ValueError, match=r"labels length \(1\) does not match row count \(2\)"):
        cl.train_object_classifier([{"a": 1.0}, {"a": 2.0}], [0])


def test_train_object_all_nonfinite_column_rejected():
    rows = [{"a": float("nan")}, {"a": float("inf")}]
    with pytest.raises(ValueError, match="no numeric feature columns"):
        cl.train_object_classifier(rows, [0, 1])


def test_train_object_non_mapping_row_and_empty_columns():
    with pytest.raises(TypeError, match="Expected row mapping; got int"):
        cl.train_object_classifier([1, 2], [0, 1])
    with pytest.raises(ValueError, match="feature_columns must not be empty"):
        cl.train_object_classifier([{"a": 1.0}, {"a": 2.0}], [0, 1], feature_columns=[])


def test_predict_object_empty_rows(object_model):
    preds = cl.predict_object_classes(object_model, [])
    assert preds.shape == (0,) and preds.dtype == np.int64
    preds, probs = cl.predict_object_classes(object_model, [], return_probabilities=True)
    assert preds.shape == (0,) and probs.shape == (0, 2) and probs.dtype == np.float32


def test_predict_object_missing_and_non_numeric(object_model):
    with pytest.raises(ValueError, match="Missing feature column 'a' at row 0"):
        cl.predict_object_classes(object_model, [{"b": 1.0}])
    with pytest.raises(ValueError, match="Non-numeric value 'x'"):
        cl.predict_object_classes(object_model, [{"a": "x"}])


def test_predict_object_nan_inf_coerced_to_zero(object_model):
    nonfinite = cl.predict_object_classes(object_model, [{"a": float("nan")}, {"a": float("inf")}])
    zero = cl.predict_object_classes(object_model, [{"a": 0.0}, {"a": 0.0}])
    assert nonfinite.tolist() == zero.tolist() == [0, 0]


def test_predict_object_wrong_model_type(pixel_model):
    with pytest.raises(TypeError, match="ObjectClassifierModel"):
        cl.predict_object_classes(pixel_model, [{"a": 1.0}])


# --- JSON ------------------------------------------------------------------


@pytest.mark.parametrize("text", ["", "abc"])
def test_from_json_undecodable_text(text):
    with pytest.raises(json.JSONDecodeError):
        cl.classifier_from_json(text)


def test_from_json_truncated_text(object_model):
    with pytest.raises(json.JSONDecodeError):
        cl.classifier_from_json(cl.classifier_to_json(object_model)[:50])


@pytest.mark.parametrize("text", ["[1]", "{}"])
def test_from_json_missing_model_type(text):
    with pytest.raises(ValueError, match="missing 'model_type'"):
        cl.classifier_from_json(text)


def test_from_json_unknown_model_type():
    with pytest.raises(ValueError, match="Unsupported classifier model_type: 'x'"):
        cl.classifier_from_json('{"model_type": "x", "trees": []}')


@pytest.mark.parametrize(
    "text, key",
    [
        ('{"model_type": "pixel"}', "trees"),
        ('{"model_type": "pixel", "trees": []}', "classes"),
        ('{"model_type": "object", "trees": []}', "classes"),
        (
            '{"model_type": "object", "trees": [{"feature": [1]}], "classes": [0],'
            ' "feature_names": ["a"], "seed": 1}',
            "threshold",
        ),
    ],
)
def test_from_json_missing_field_raises_valueerror(text, key):
    with pytest.raises(ValueError, match=key):
        cl.classifier_from_json(text)


def test_from_json_missing_metrics_is_none(object_model):
    payload = json.loads(cl.classifier_to_json(object_model))
    del payload["metrics"]
    assert cl.classifier_from_json(json.dumps(payload)).metrics is None


@pytest.mark.parametrize(
    "source", ["nonexistent_file_zz.json", "missing_dir/model.dat", "missing_dir\\model.dat"]
)
def test_from_json_missing_path_raises_filenotfounderror(source):
    with pytest.raises(FileNotFoundError, match="Classifier JSON file not found"):
        cl.classifier_from_json(source)


@pytest.mark.parametrize("source", ["", "abc", '["a/b"', '{"model_type": "pixel", "trees": ['])
def test_from_json_malformed_text_raises_jsondecodeerror(source):
    with pytest.raises(json.JSONDecodeError):
        cl.classifier_from_json(source)


def test_from_json_wrong_source_type():
    with pytest.raises(TypeError, match="source must be JSON text or a file path; got int"):
        cl.classifier_from_json(5)  # type: ignore[arg-type]


def test_to_json_wrong_model_type():
    with pytest.raises(TypeError, match="must be a PixelClassifierModel or ObjectClassifierModel"):
        cl.classifier_to_json(object())  # type: ignore[arg-type]


# --- Qt isolation ----------------------------------------------------------


def test_import_does_not_load_pyside6():
    code = "import sys; import pyfiji.ext.classify; sys.exit(1 if any(k == 'PySide6' or k.startswith('PySide6.') for k in sys.modules) else 0)"
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30, check=False)
    assert proc.returncode == 0, proc.stderr
