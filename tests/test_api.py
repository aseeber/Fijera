"""Tests for the stable public Python API (`pyfiji.api`, ADR 0023 / #102).

Verifies:
  1. `to_numpy` zero-copy memory sharing on 8-bit, 16-bit, 32-bit float, RGB, stacks, and
     5D hyperstacks, plus `copy=True` isolation.
  2. `from_numpy` round-trips for `uint8`, `uint16`, `float32`, `float64`, `int32`, `bool`,
     RGB `(H, W, 3)` and `(N, H, W, 3)`, 3D stacks, 5D hyperstacks, custom `Calibration`,
     and `show=True` headless registration.
  3. `roi_to_mask` and `mask_to_roi` across `RECTANGLE` (plain and rounded), `OVAL`,
     `POLYGON`, `COMPOSITE` (`ShapeRoi` with holes and multiple components), `POINT`,
     `LINE`, and empty masks.
  4. `results_to_dicts` and `dicts_to_results` round-trips including row labels, string
     columns, numeric columns, and the active system `ResultsTable`.
  5. `active_image`, `open_image`, and `run` session helpers.
"""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ij1 import analyzer, roi as roi_module
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, FilePlanes, ImagePlus
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_session():
    WindowManager.reset()
    analyzer.get_results_table().reset()
    try:
        yield
    finally:
        WindowManager.reset()
        analyzer.get_results_table().reset()


def test_to_numpy_zero_copy_and_copy_for_2d_3d_5d():
    """`to_numpy` shares memory with `imp.planes.array` when `copy=False`."""
    for dtype in (np.uint8, np.uint16, np.float32):
        raw = np.arange(20, dtype=dtype).reshape(4, 5)
        imp = api.from_numpy(raw, title="2d")
        view = api.to_numpy(imp)
        assert view.shape == (4, 5)
        assert view.dtype == dtype
        assert np.shares_memory(view, imp.planes.array)

        # Mutating the view mutates the underlying ImagePlus plane in place.
        view[1, 2] = 99
        assert imp.plane()[1, 2] == 99

        copied = api.to_numpy(imp, copy=True)
        assert not np.shares_memory(copied, imp.planes.array)
        copied[1, 2] = 0
        assert imp.plane()[1, 2] == 99

    # 3D stack -> (N, H, W) view and (1, N, 1, H, W) hyperstack view.
    stack_raw = np.arange(3 * 4 * 5, dtype=np.uint16).reshape(3, 4, 5)
    imp_stack = api.from_numpy(stack_raw, title="3d")
    v3 = api.to_numpy(imp_stack)
    assert v3.shape == (3, 4, 5)
    assert np.shares_memory(v3, imp_stack.planes.array)
    v5 = api.to_numpy(imp_stack, hyperstack=True)
    assert v5.shape == (1, 3, 1, 4, 5)
    assert np.shares_memory(v5, imp_stack.planes.array)

    # 5D hyperstack -> (T, Z, C, H, W) when hyperstack=True, (T*Z*C, H, W) otherwise.
    hyper_raw = np.arange(2 * 3 * 2 * 4 * 5, dtype=np.float32).reshape(2, 3, 2, 4, 5)
    imp_hyper = api.from_numpy(hyper_raw, title="5d")
    vh = api.to_numpy(imp_hyper, hyperstack=True)
    assert vh.shape == (2, 3, 2, 4, 5)
    assert np.shares_memory(vh, imp_hyper.planes.array)
    vf = api.to_numpy(imp_hyper, hyperstack=False)
    assert vf.shape == (12, 4, 5)
    assert np.shares_memory(vf, hyper_raw)


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.float32])
@pytest.mark.parametrize("shape", [(6, 8), (3, 6, 8)])
@pytest.mark.parametrize("layout", ["slice", "transpose", "fortran", "reverse"])
def test_strided_grayscale_views_and_isolated_copies(dtype, shape, layout):
    base = np.arange(np.prod(shape), dtype=dtype).reshape(shape)
    raw = {
        "slice": base[..., 1::2, ::2],
        "transpose": base.swapaxes(-2, -1),
        "fortran": np.asfortranarray(base),
        "reverse": base[..., ::-1, ::-1],
    }[layout]
    imp = api.from_numpy(raw)
    view = api.to_numpy(imp)
    copied = api.to_numpy(imp, copy=True)
    np.testing.assert_array_equal(view, raw)
    np.testing.assert_array_equal(copied, raw)
    assert view.strides == raw.strides
    assert np.shares_memory(view, raw)
    assert not np.shares_memory(copied, raw)
    view.flat[0] = 201
    raw.flat[-1] = 202
    assert raw.flat[0] == 201 and view.flat[-1] == 202
    assert copied.flat[0] != 201 and copied.flat[-1] != 202


@pytest.mark.parametrize(
    ("layout", "shares_flat"),
    [("spatial", True), ("swap_tz", False), ("reverse_c", False), ("fortran", False)],
)
def test_strided_hyperstack_flattening_preserves_plane_order(layout, shares_flat):
    base = np.arange(2 * 3 * 2 * 4 * 6, dtype=np.uint16).reshape(2, 3, 2, 4, 6)
    raw = {
        "spatial": base[..., ::-1, ::2],
        "swap_tz": base.swapaxes(0, 1),
        "reverse_c": base[:, :, ::-1],
        "fortran": np.asfortranarray(base),
    }[layout]
    imp = api.from_numpy(raw)
    hyper = api.to_numpy(imp, hyperstack=True)
    assert hyper.strides == raw.strides
    assert np.shares_memory(hyper, raw)
    np.testing.assert_array_equal(hyper, raw)
    assert not np.shares_memory(api.to_numpy(imp, hyperstack=True, copy=True), raw)

    # ImageJ stack order advances C first, then Z, then T.
    expected = np.stack([raw[t, z, c] for t, z, c in np.ndindex(raw.shape[:3])])
    flat = api.to_numpy(imp)
    np.testing.assert_array_equal(flat, expected)
    assert np.shares_memory(flat, raw) == shares_flat
    plane = api.to_numpy(imp, slice_index=8)
    assert np.shares_memory(plane, raw)
    np.testing.assert_array_equal(plane, expected[7])
    plane[0, 0] = 999
    assert flat[7, 0, 0] == (999 if shares_flat else expected[7, 0, 0])


@pytest.mark.parametrize("copy", [False, True])
@pytest.mark.parametrize("rgb", [False, True])
def test_virtual_slice_reads_only_requested_plane(copy, rgb):
    reads = []
    pixels = np.arange(20, dtype=np.uint16).reshape(4, 5)[:, ::-1]
    if rgb:
        pixels = (np.uint32(0xFF123400) + pixels.astype(np.uint32))[:, ::-1]

    def read(index):
        reads.append(index)
        return pixels

    source = FilePlanes(range(12), (2, 3, 2, 4, 5), pixels.dtype, read)
    imp = ImagePlus("virtual", source)
    for index in (0, 13):
        with pytest.raises(ValueError, match="out of range"):
            api.to_numpy(imp, slice_index=index)
    assert reads == []
    result = api.to_numpy(imp, slice_index=10, copy=copy, hyperstack=True)
    assert reads == [9]
    assert np.shares_memory(result, pixels) == (not copy)
    if rgb:
        assert result.shape == (4, 5, 3)
        np.testing.assert_array_equal(result[0, 0], [0x12, 0x34, pixels[0, 0] & 255])
    else:
        np.testing.assert_array_equal(result, pixels)


def test_from_numpy_and_to_numpy_rgb_round_trip_and_zero_copy():
    """RGB `(H, W, 3)` and `(N, H, W, 3)` pack to `COLOR_RGB` and unpack as a view."""
    rgb = np.zeros((4, 6, 3), dtype=np.uint8)
    rgb[..., 0] = 10   # R
    rgb[..., 1] = 120  # G
    rgb[..., 2] = 240  # B

    imp = api.from_numpy(rgb, title="rgb", rgb=True)
    assert imp.image_type == COLOR_RGB
    assert imp.bit_depth() == 24

    out = api.to_numpy(imp)
    assert out.shape == (4, 6, 3)
    assert out.dtype == np.uint8
    assert np.array_equal(out, rgb)
    assert np.shares_memory(out, imp.planes.array)

    # Mutating R channel in `out` updates the packed 0xFFRRGGBB pixel directly.
    out[0, 0, 0] = 255
    assert (int(imp.plane()[0, 0]) >> 16) & 0xFF == 255

    # RGB stack (N, H, W, 3)
    rgb_stack = np.stack([rgb, rgb // 2], axis=0)
    imp_rgb_stack = api.from_numpy(rgb_stack, title="rgb_stack", rgb=True)
    out_stack = api.to_numpy(imp_rgb_stack)
    assert out_stack.shape == (2, 4, 6, 3)
    assert np.array_equal(out_stack, rgb_stack)


@pytest.mark.parametrize("layout", ["fortran", "transpose", "reverse"])
def test_strided_rgba_hyperstack_packing_and_writable_rgb_channels(layout):
    base = np.arange(2 * 2 * 2 * 3 * 5 * 4).astype(np.uint8).reshape(2, 2, 2, 3, 5, 4)
    rgba = {
        "fortran": np.asfortranarray(base),
        "transpose": base.swapaxes(-3, -2),
        "reverse": base[..., ::-1, ::-1, ::-1],
    }[layout]
    imp = api.from_numpy(rgba, rgb=True)
    packed = imp.planes.array
    assert not np.shares_memory(packed, rgba)
    r, g, b = np.moveaxis(rgba[..., :3].astype(np.uint32), -1, 0)
    np.testing.assert_array_equal(packed, 0xFF000000 | (r << 16) | (g << 8) | b)
    view = api.to_numpy(imp, hyperstack=True)
    assert view.dtype == np.uint8 and np.shares_memory(view, packed)
    np.testing.assert_array_equal(view, rgba[..., :3])
    copied = api.to_numpy(imp, hyperstack=True, copy=True)
    assert not np.shares_memory(copied, packed)
    view[0, 0, 0, 0, 0] = [254, 127, 1]
    assert packed.flat[0] == 0xFFFE7F01
    np.testing.assert_array_equal(copied, rgba[..., :3])


@pytest.mark.parametrize("dtype", [np.bool_, np.float64, np.int16, np.uint32])
def test_strided_dtype_conversion_owns_pixels(dtype):
    raw = np.arange(12).reshape(3, 4).astype(dtype)[::-1, ::-1]
    view = api.to_numpy(api.from_numpy(raw))
    expected = raw.astype(np.uint8) * 255 if dtype == np.bool_ else raw.astype(np.float32)
    assert view.dtype == expected.dtype
    assert not np.shares_memory(view, raw)
    np.testing.assert_array_equal(view, expected)


def test_from_numpy_dtype_conversions_calibration_and_show():
    """`float64`, `int32`, and `bool` convert cleanly; `calibration` and `show=True` work."""
    f64 = np.array([[0.5, 1.5], [2.5, 3.5]], dtype=np.float64)
    imp_f = api.from_numpy(f64, title="f64")
    assert imp_f.image_type == GRAY32
    assert np.allclose(api.to_numpy(imp_f), f64.astype(np.float32))

    i32 = np.array([[-10, 0], [500, 1000]], dtype=np.int32)
    imp_i = api.from_numpy(i32, title="i32")
    assert imp_i.image_type == GRAY32
    assert np.array_equal(api.to_numpy(imp_i), i32.astype(np.float32))

    b = np.array([[True, False], [False, True]], dtype=bool)
    imp_b = api.from_numpy(b, title="bool")
    assert imp_b.image_type == GRAY8
    assert np.array_equal(api.to_numpy(imp_b), np.array([[255, 0], [0, 255]], dtype=np.uint8))

    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.25
    cal.set_unit("um")
    imp_cal = api.from_numpy(np.zeros((8, 8), dtype=np.uint16), title="cal", calibration=cal, show=True)
    assert imp_cal.image_type == GRAY16
    assert imp_cal.calibration.pixel_width == 0.25
    assert api.active_image() is imp_cal


@pytest.mark.parametrize("axes", ["C", "T", "TZC", "RGB"])
@pytest.mark.parametrize(
    "operation",
    [
        api.label_objects_3d,
        api.distance_transform_3d,
        api.watershed_3d,
        api.analyze_objects_3d,
        api.measure_objects_3d,
    ],
)
def test_object_analysis_rejects_nonspatial_axes_before_reading(operation, axes):
    shape = {"C": (1, 1, 2), "T": (2, 1, 1), "TZC": (2, 3, 2), "RGB": (1, 1, 1)}[axes]
    dtype = np.uint32 if axes == "RGB" else np.uint8

    def unexpected_read(index):
        pytest.fail(f"read plane {index} of an ambiguous {axes} image")

    imp = ImagePlus(axes, FilePlanes(range(np.prod(shape)), (*shape, 4, 5), dtype, unexpected_read))
    with pytest.raises(ValueError, match=r"channel|frame|RGB"):
        operation(imp)


@pytest.mark.parametrize("axes", ["C", "T", "TZC", "RGB"])
@pytest.mark.parametrize("operation", [api.analyze_objects_3d, api.measure_objects_3d])
def test_object_analysis_rejects_nonspatial_intensity_even_if_flat_shape_matches(operation, axes):
    shape = {"C": (1, 1, 2), "T": (2, 1, 1), "TZC": (2, 3, 2), "RGB": (1, 1, 1)}[axes]
    rgb = axes == "RGB"
    raw = np.ones((4, 5, 3) if rgb else (*shape, 4, 5), dtype=np.uint8)
    intensity = api.from_numpy(raw, rgb=rgb)
    mask = np.ones_like(api.to_numpy(intensity))
    with pytest.raises(ValueError, match=r"channel|frame|RGB"):
        operation(mask, intensity, spacing=(1, 1, 1), unit="mm")


def _counting_imp(shape5d, dtype=np.uint8, reads=None):
    reads = [] if reads is None else reads

    def read(index):
        reads.append(index)
        return np.ones(shape5d[3:], dtype=dtype)

    n = int(np.prod(shape5d[:3]))
    return ImagePlus("v", FilePlanes(range(n), shape5d, dtype, read)), reads


@pytest.mark.parametrize("bad", [(1, 1, 2, 4, 5), (2, 1, 1, 4, 5), (2, 3, 2, 4, 5)])
@pytest.mark.parametrize("operation", [api.analyze_objects_3d, api.measure_objects_3d])
def test_object_analysis_invalid_intensity_reads_no_planes(operation, bad):
    reads = []
    mask, _ = _counting_imp((1, 3, 1, 4, 5), reads=reads)
    intensity, _ = _counting_imp(bad, reads=reads)
    with pytest.raises(ValueError, match=r"channel|frame"):
        operation(mask, intensity)
    assert reads == []


@pytest.mark.parametrize("operation", [api.analyze_objects_3d, api.measure_objects_3d])
def test_object_analysis_rgb_intensity_reads_no_planes(operation):
    reads = []
    mask, _ = _counting_imp((1, 3, 1, 4, 5), reads=reads)
    intensity, _ = _counting_imp((1, 3, 1, 4, 5), dtype=np.uint32, reads=reads)
    intensity.image_type = COLOR_RGB
    with pytest.raises(ValueError, match="RGB"):
        operation(mask, intensity)
    assert reads == []


def test_analyze_objects_3d_invalid_mask_reads_no_planes():
    reads = []
    mask, _ = _counting_imp((2, 1, 1, 4, 5), reads=reads)
    intensity, _ = _counting_imp((1, 3, 1, 4, 5), reads=reads)
    with pytest.raises(ValueError, match="frame"):
        api.analyze_objects_3d(mask, intensity)
    assert reads == []


@pytest.mark.parametrize("mask_kind", ["imp", "array"])
@pytest.mark.parametrize("int_kind", ["imp", "array"])
@pytest.mark.parametrize(
    ("mask_shape", "int_shape"),
    [((1, 4, 5), (3, 4, 5)), ((3, 4, 5), (1, 4, 5)), ((3, 4, 5), (3, 4, 6))],
)
@pytest.mark.parametrize("is_labels", [False, True])
def test_analyze_objects_3d_shape_mismatch_reads_no_planes(
    mask_kind, int_kind, mask_shape, int_shape, is_labels
):
    reads = []

    def make(kind, shape):
        if kind == "imp":
            return _counting_imp((1, shape[0], 1, *shape[1:]), reads=reads)[0]
        return np.ones(shape[1:] if shape[0] == 1 else shape, dtype=np.uint8)

    mask = make(mask_kind, mask_shape)
    intensity = make(int_kind, int_shape)
    with pytest.raises(ValueError, match="does not match"):
        api.analyze_objects_3d(mask, intensity, is_labels=is_labels)
    assert reads == []


@pytest.mark.parametrize("shape", [(4, 5), (3, 4, 5)])
def test_object_analysis_uses_spatial_calibration_in_array_order(shape):
    cal = Calibration(pixel_width=0.25, pixel_height=0.5, pixel_depth=2.5,
                      frame_interval=7.5, unit="mm")
    spacing = (2.5, 0.5, 0.25)[-len(shape):]
    mask = np.ones(shape, dtype=np.uint8)[..., ::-1]
    mask.flat[0] = 0
    imp = api.from_numpy(mask, calibration=cal)
    # The only background pixel is at the origin.
    expected = np.sqrt(sum((axis * step) ** 2 for axis, step in zip(np.indices(shape), spacing, strict=True)))
    np.testing.assert_allclose(api.distance_transform_3d(imp), expected)
    labels, count = api.label_objects_3d(imp)
    assert count == 1
    np.testing.assert_array_equal(labels, mask)

    intensity = api.from_numpy(mask * 42, calibration=cal)
    for source, signal in [(imp, mask * 42), (mask, intensity)]:
        _, (row,) = api.analyze_objects_3d(source, signal)
        assert row["unit"] == "mm"
        assert row["volume"] == pytest.approx(mask.sum() * np.prod(spacing))
        assert row["mean"] == 42
    _, (row,) = api.analyze_objects_3d(imp, intensity, spacing=(1,) * len(shape), unit="px")
    assert row["unit"] == "px"
    assert row["volume"] == mask.sum()


@pytest.mark.parametrize("x_unit", ["um", "µm", "μm", "micron", "microns"])
def test_object_analysis_converts_spatial_axes_to_x_unit(x_unit):
    labels = np.ones((2, 2, 2), dtype=np.uint8)
    reference = api.from_numpy(labels)
    api.set_calibration(reference, unit="um", pixel_width=0.5, pixel_height=0.5, pixel_depth=1)
    mixed = api.from_numpy(labels)
    api.set_calibration(mixed, unit=x_unit, pixel_width=0.5, pixel_height=0.0005, pixel_depth=1000)
    mixed.calibration.set_y_unit("mm")
    mixed.calibration.set_z_unit("nm")

    _, (expected,) = api.analyze_objects_3d(reference, is_labels=True)
    _, (row,) = api.analyze_objects_3d(mixed, is_labels=True)
    assert row["unit"] == expected["unit"] == "µm"
    assert row["volume"] == expected["volume"] == 2.0
    assert row["surface_area"] == expected["surface_area"] == 10.0
    for axis, value in zip("xyz", (0.25, 0.25, 0.5), strict=True):
        key = f"centroid_phys_{axis}"
        assert row[key] == expected[key] == value


def test_object_analysis_2d_converts_y_and_ignores_unused_z():
    image = api.from_numpy(np.ones((2, 2), dtype=np.uint8))
    api.set_calibration(image, unit="cm", pixel_height=0.02)
    image.calibration.set_y_unit("m")
    image.calibration.set_z_unit("sec")
    _, (row,) = api.analyze_objects_3d(image, is_labels=True)
    assert row["unit"] == "cm"
    assert row["volume"] == 8.0


@pytest.mark.parametrize(("axis", "unit"), [("Y", "pixel"), ("Z", "sec")])
def test_object_analysis_rejects_incompatible_spatial_units(axis, unit):
    image = api.from_numpy(np.ones((2, 2, 2), dtype=np.uint8))
    api.set_calibration(image, unit="um")
    if axis == "Y":
        image.calibration.set_y_unit(unit)
    else:
        image.calibration.set_z_unit(unit)
    with pytest.raises(ValueError, match=rf"X.*µm.*{axis}.*{unit}"):
        api.analyze_objects_3d(image, is_labels=True)
    # A caller supplying all spatial scales does not use the incompatible metadata.
    _, (row,) = api.analyze_objects_3d(image, is_labels=True, spacing=(2, 1, 1), unit="mm")
    assert row["unit"] == "mm" and row["volume"] == 16.0


def test_roi_to_mask_and_mask_to_roi_across_roi_types():
    """`roi_to_mask` and `mask_to_roi` handle rectangles, ovals, polygons, holes, points, lines."""
    shape = (20, 24)

    # 1. None and empty mask
    assert not np.any(api.roi_to_mask(None, shape))
    assert api.mask_to_roi(np.zeros(shape, dtype=bool)) is None

    # 2. Rectangle round-trip
    rect_roi = Roi(x=4, y=3, width=10, height=8, type=roi_module.RECTANGLE)
    rect_mask = api.roi_to_mask(rect_roi, shape)
    assert rect_mask.shape == shape and rect_mask.dtype == bool
    assert int(rect_mask.sum()) == 80
    traced_rect = api.mask_to_roi(rect_mask)
    assert traced_rect is not None
    assert traced_rect.bounds_rect() == (4, 3, 10, 8)
    assert np.array_equal(api.roi_to_mask(traced_rect, shape), rect_mask)

    # 3. Rounded rectangle
    rounded = Roi(x=2, y=2, width=12, height=12, type=roi_module.RECTANGLE, corner_diameter=6)
    rmask = api.roi_to_mask(rounded, shape)
    assert 0 < int(rmask.sum()) < 144
    assert not rmask[2, 2]  # rounded corner excluded
    assert rmask[8, 8]      # interior included

    # 4. Oval ROI
    oval = Roi(x=5, y=4, width=10, height=10, type=roi_module.OVAL)
    omask = api.roi_to_mask(oval, shape)
    assert 0 < int(omask.sum()) < 100
    assert np.array_equal(api.roi_to_mask(api.mask_to_roi(omask), shape), omask)

    # 5. Polygon ROI
    poly = Roi(
        x=2, y=2, width=10, height=10,
        type=roi_module.POLYGON,
        xs=(2, 12, 12, 2),
        ys=(2, 2, 12, 12),
    )
    pmask = api.roi_to_mask(poly, shape)
    assert int(pmask.sum()) == 100

    # 6. Composite mask with hole and second disconnected island -> ShapeRoi round-trip
    complex_mask = np.zeros(shape, dtype=bool)
    complex_mask[2:12, 2:12] = True
    complex_mask[5:9, 5:9] = False     # hole
    complex_mask[14:18, 16:21] = True  # second component
    comp_roi = api.mask_to_roi(complex_mask)
    assert comp_roi is not None
    assert comp_roi.type == roi_module.COMPOSITE
    assert np.array_equal(api.roi_to_mask(comp_roi, shape), complex_mask)

    # 7. Point and Line ROIs
    pt_roi = Roi(x=3, y=4, width=1, height=1, type=roi_module.POINT, xs=(3, 10), ys=(4, 15))
    pt_mask = api.roi_to_mask(pt_roi, shape)
    assert int(pt_mask.sum()) == 2 and pt_mask[4, 3] and pt_mask[15, 10]

    line_roi = Roi(x=2, y=5, width=7, height=1, type=roi_module.LINE, xs=(2, 8), ys=(5, 5))
    line_mask = api.roi_to_mask(line_roi, shape)
    assert np.all(line_mask[5, 2:9]) and int(line_mask.sum()) == 7


def test_results_to_dicts_and_dicts_to_results_round_trip():
    """`dicts_to_results` and `results_to_dicts` preserve numbers, strings, and labels."""
    rows = [
        {"Label": "cell_1", "Area": 120.0, "Mean": 45.5, "Tag": "control"},
        {"Label": "cell_2", "Area": 85.0, "Mean": 92.25, "Tag": "treated"},
    ]
    rt = api.dicts_to_results(rows, title="Results", show=True)
    assert rt.size() == 2
    assert api.results_to_dicts(rt) == rows
    # Default `results_to_dicts()` reads the active system table installed by `show=True`.
    assert api.results_to_dicts() == rows


def test_open_image_and_run_helpers(tmp_path):
    """`open_image` reads a saved TIFF and `run` executes a command on it."""
    src = np.full((8, 10), 40, dtype=np.uint8)
    imp = api.from_numpy(src, title="sample.tif")
    tif_path = tmp_path / "sample.tif"
    assert FileSaver(imp).save_as_tiff(str(tif_path))

    opened = api.open_image(tif_path)
    assert np.array_equal(api.to_numpy(opened), src)

    api.run("Add...", "value=15", imp=opened)
    assert np.all(api.to_numpy(opened) == 55)
