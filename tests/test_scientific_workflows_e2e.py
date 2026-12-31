"""Offline, display-free scientific workflows with analytical reference data."""
from __future__ import annotations

import json
import math
import sys
from contextlib import closing
from pathlib import Path

import numpy as np
import pytest

from fijera import api as public
from pyfiji import api
from pyfiji.ext import zarr_writer
from pyfiji.ij1 import background_subtracter, file_info_virtual_stack, opener, threshold_adjuster
from pyfiji.ij1.gaussian_blur import GaussianBlur


@pytest.fixture(autouse=True)
def _isolate_workflows(monkeypatch: pytest.MonkeyPatch):
    before = set(sys.modules)
    monkeypatch.setattr(opener, "_EXTRA_READERS", [])
    monkeypatch.setattr(opener, "_TIFF_POSTPROCESSORS", [])
    monkeypatch.setattr(file_info_virtual_stack, "_TIFF_POSTPROCESSORS", [])
    monkeypatch.setattr(threshold_adjuster, "method", threshold_adjuster.method)
    yield
    assert not [m for m in set(sys.modules) - before if m.startswith(("PySide", "PyQt"))]


@pytest.mark.parametrize("format_name", ["tiff", "zarr"])
def test_calibrated_acquisition_to_max_projection(tmp_path: Path, format_name: str) -> None:
    t, z, c, y, x = np.ogrid[:2, :4, :3, :6, :8]
    raw = (10000 * t + 1000 * z + 100 * c + 10 * y + x).astype(np.uint16)
    imp = api.from_numpy(raw, axes="TZCYX", channel_names=["DAPI", "GFP", "Cy5"])
    api.set_calibration(
        imp, pixel_width=0.25, pixel_height=500, pixel_depth=1.5,
        unit="um", origin=(4, -2, 0.5), frame_interval=2.5, time_unit="s",
    )
    imp.calibration.set_y_unit("nm")
    if format_name == "tiff":
        # For this acquisition PositionX/Y/Z denotes the first pixel's stage
        # location. OME-TIFF records positions per plane, separately from size.
        imp.set_prop("OME.Planes", json.dumps([
            {"TheT": ti, "TheZ": zi, "TheC": ci,
             "PositionX": -1, "PositionXUnit": "µm", "PositionY": 1000, "PositionYUnit": "nm",
             "PositionZ": 1.5 * zi - 0.75, "PositionZUnit": "µm"}
            for ti, zi, ci in np.ndindex(raw.shape[:3])
        ]))
        path = api.save_ome_tiff(imp, tmp_path / "acquisition.ome.tif")
    else:
        path = api.save_ome_zarr(imp, tmp_path / "acquisition.ome.zarr", zarr_format=3)

    with closing(api.open_image(path)) as loaded:
        assert loaded.get_prop("OME.ChannelNames") == "DAPI\nGFP\nCy5"
        np.testing.assert_array_equal(loaded.planes.array, raw)
        sub = api.slice_hyperstack(loaded, c=[2, 0], z=slice(0, 3), t=1)
    expected = raw[1:2, :3][:, :, [2, 0]]
    np.testing.assert_array_equal(sub.planes.array, expected)
    projected = api.project_hyperstack(sub, axis="z", method="max")
    np.testing.assert_array_equal(projected.planes.array, expected[:, 2:3])
    dx = dy = 0.0
    if format_name == "tiff":
        planes = json.loads(sub.get_prop("OME.Planes"))
        assert len(planes) == 6
        for plane in planes:
            assert (plane["PositionXUnit"], plane["PositionYUnit"], plane["PositionZUnit"]) == (
                "µm", "nm", "µm"
            )
            assert plane["PositionZ"] == pytest.approx(imp.calibration.get_z(plane["TheZ"]))
            assert (plane["PositionX"], plane["PositionY"]) == (-1, 1000)
        dx, dy = planes[0]["PositionX"], planes[0]["PositionY"]
    else:
        for zi in range(3):
            assert sub.calibration.get_z(zi) == pytest.approx(1.5 * zi - 0.75)
    for image in (sub, projected):
        assert image.get_prop("OME.ChannelNames") == "Cy5\nDAPI"
        cal = image.calibration
        assert (cal.unit, cal.get_y_unit(), cal.get_z_unit()) == ("µm", "nm", "µm")
        assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (0.25, 500, 1.5)
        assert cal.frame_interval == 2.5
        assert cal.time_unit == ("s" if format_name == "tiff" else "second")
        assert cal.get_x(6) + dx == pytest.approx(0.5)
        assert cal.get_y(3) + dy == pytest.approx(2500)


@pytest.mark.parametrize("zarr_format", [2, 3])
def test_strided_z_origin_through_virtual_stack_and_merge(tmp_path: Path, zarr_format: int) -> None:
    raw = np.arange(6 * 4 * 5, dtype=np.uint16).reshape(6, 4, 5)
    source = api.from_numpy(raw)
    api.set_calibration(source, pixel_depth=2, unit="um", origin=(0, 0, 1))
    expected = [source.calibration.get_z(z) for z in (2, 4)]
    assert expected == [2, 6]
    path = api.save_ome_zarr(source, tmp_path / "source.ome.zarr", zarr_format=zarr_format)
    with closing(api.open_image(path, virtual=True)) as loaded:
        sliced = api.slice_hyperstack(loaded, z=slice(2, 6, 2))
    indexed = api.slice_hyperstack(source, z=[2, 4])
    merged = api.merge_channels([sliced, indexed])
    for img in (sliced, indexed, merged):
        assert [img.calibration.get_z(k) for k in (0, 1)] == expected
    ms, _ = zarr_writer.build_ome_ngff_metadata(sliced, zarr_format=zarr_format)
    transforms = ms["datasets"][0]["coordinateTransformations"]
    assert transforms[1] == {"type": "translation", "translation": [2, 0, 0]}
    out = api.save_ome_zarr(sliced, tmp_path / "slice.ome.zarr", zarr_format=zarr_format)
    with closing(api.open_image(out, virtual=True)) as reopened:
        assert [reopened.calibration.get_z(k) for k in (0, 1)] == expected
        np.testing.assert_array_equal(api.to_numpy(reopened), raw[2:6:2])
    a, b = api.split_channels(merged)
    rows = api.colocalize_by_label(a, b, np.ones_like(raw[2:6:2]))
    assert rows[0]["pearson_r"] == pytest.approx(1)


@pytest.mark.parametrize("z", [slice(None, None, -1), [0, 1, 3], [1, 1]])
def test_non_affine_z_selection_refuses_misleading_calibration(z) -> None:
    imp = api.from_numpy(np.ones((4, 3, 5), dtype=np.uint8))
    api.set_calibration(imp, pixel_depth=2, unit="um")
    with pytest.raises(ValueError, match="Z"):
        api.slice_hyperstack(imp, z=z)


def test_fluorescence_discs_to_roi_and_cylinder_measurements() -> None:
    y, x = np.ogrid[:48, :76]
    radius, pitch, depth, nz = 9, 0.25, 1.5, 3
    centres = [(20, 18), (27, 56)]
    truth = np.zeros((48, 76), dtype=np.uint8)
    for label, (cy, cx) in enumerate(centres, 1):
        truth[(x - cx) ** 2 + (y - cy) ** 2 <= radius**2] = label
    raw = np.where(truth, 210, 10).astype(np.uint8)
    image = api.from_numpy(raw)
    api.set_calibration(image, pixel_width=pitch, pixel_height=pitch, pixel_depth=depth, unit="um")

    def quantify():
        corrected = background_subtracter.rolling_ball_background(
            image.processor(), radius=25, create_background=False, light_background=False,
            use_paraboloid=False, do_presmooth=False, correct_corners_flag=True,
        )
        blurred = GaussianBlur().blur_gaussian(corrected, 0.6)
        work = api.from_numpy(blurred.pixels)
        work.set_auto_threshold("Otsu dark no-lut")
        assert work.is_threshold()
        mask = (work.plane() >= work.min_threshold) & (work.plane() <= work.max_threshold)
        labels, count = api.label_objects_3d(mask)
        assert count == 2
        rois = api.labels_to_rois(labels)
        rows = api.measure_rois(image, rois)
        volume = api.from_numpy(np.repeat(raw[None], nz, axis=0), calibration=image.calibration)
        labels3d, objects = api.analyze_objects_3d(np.repeat(mask[None], nz, axis=0), volume)
        np.testing.assert_array_equal(labels3d, np.repeat(labels[None], nz, axis=0))
        return labels, rows, objects

    labels, rows, objects = quantify()
    np.testing.assert_array_equal(labels, truth)
    assert len(rows) == len(objects) == len(centres)
    area = math.pi * (radius * pitch) ** 2
    for row, obj, (cy, cx) in zip(rows, objects, centres, strict=True):
        # The integer disc differs from the continuous circle by under 1%.
        assert row["area"] == pytest.approx(area, rel=0.01)
        assert (row["centroid_x_px"], row["centroid_y_px"]) == (cx, cy)
        assert row["mean"] == pytest.approx(210)
        assert row["integrated_density"] == pytest.approx(210 * area, rel=0.01)
        assert obj["unit"] == "µm"
        assert obj["voxel_count"] == nz * row["area_px"]
        assert obj["volume"] == pytest.approx(area * nz * depth, rel=0.01)
        assert obj["mean"] == pytest.approx(210)
        assert obj["integrated_density"] == pytest.approx(210 * obj["voxel_count"])
    again, rows2, objects2 = quantify()
    np.testing.assert_array_equal(again, labels)
    assert rows2 == rows and objects2 == objects


def test_duplicate_roi_edits_filtering_and_masking_leave_raw_pixels_untouched() -> None:
    raw = np.full((2, 24, 28), 10, dtype=np.uint16)
    raw[:, 10, 12] = [500, 900]
    original = raw.copy()
    source = api.from_numpy(raw)
    source.set_roi_rect(3, 4, 12, 11)
    before = api.roi_to_mask(source.roi, raw.shape[-2:])
    work = source.duplicate()
    assert not np.shares_memory(work.planes.array, raw)
    work.set_roi(source.roi.clone())
    work.roi.translate(4, 2)
    mask = api.roi_to_mask(work.roi, raw.shape[-2:])
    assert not np.array_equal(mask, before)
    for z in (1, 2):
        filtered = GaussianBlur().blur_gaussian(work.processor(z=z), 1.0)
        filtered.pixels[~mask] = 0
        assert not work.plane(z=z)[~mask].any()
        assert 0 < work.plane(z=z)[10, 12] < original[z - 1, 10, 12]
    np.testing.assert_array_equal(api.roi_to_mask(source.roi, raw.shape[-2:]), before)
    np.testing.assert_array_equal(api.to_numpy(source), original)
    np.testing.assert_array_equal(raw, original)


def test_unmix_colocalize_and_track_calibrated_spots() -> None:
    # Two co-moving fluorophores on a 4-pixel lattice. A third detector has
    # a large irreducible residual after dark-current subtraction.
    truth = np.zeros((3, 3, 40, 42), dtype=np.float64)  # fluorophore, time, Y, X
    for t in range(3):
        truth[:2, t, 4:37:4, 4 + t : 37 + t : 4] = 100
        truth[:2, t, 4, 8 + t] = 150
    truth[0, :, 0, 6:9] = 1
    truth[1, :, 0, [4, 5, 8]] = 1
    mixing = np.array([[1, 0.25, 0], [0, 1, 0], [0, 0, 1]])
    observed = np.einsum("ij,jtyx->ityx", mixing, truth)
    unmixed, rms = api.unmix_spectral(observed, mixing, background=[0, 0, 1e9])
    np.testing.assert_allclose(unmixed, truth, atol=1e-10)
    assert rms == pytest.approx(1e9 / math.sqrt(3))

    # Nine background pairs have exactly zero covariance. Include two moving
    # peaks and a large shared baseline to exercise Costes threshold precision.
    region = np.zeros(truth.shape[-2:], bool)
    region[0, :9] = True
    region[4, [4, 8]] = True
    offset = 1e9
    result = api.colocalize(unmixed[0, 0] + offset, unmixed[1, 0] + offset, mask=region)
    assert result.mask_pixels == 11
    assert offset + 1 <= result.costes_threshold_ch1 < offset + 100
    assert offset + 1 <= result.costes_threshold_ch2 < offset + 100
    assert result.pearson_above_threshold == pytest.approx(1)
    assert result.manders_tM1 == pytest.approx((2 * offset + 250) / (11 * offset + 253))

    movie = api.from_numpy(unmixed[0], axes="TYX")
    api.set_calibration(movie, pixel_width=0.1, pixel_height=0.1, unit="um")
    spots = api.detect_spots(movie, radius=0.05, threshold=1, min_separation=0.4, subpixel=False)
    assert len(spots) == 3 * 81
    tracks = api.link_tracks(spots, max_distance=0.15, spacing=(1, 0.1, 0.1), min_track_length=3)
    assert len(tracks) == 81
    assert {(tr.spots[0].y, tr.spots[0].x) for tr in tracks} == {
        (y, x) for y in range(4, 37, 4) for x in range(4, 37, 4)
    }
    for tr in tracks:
        assert [(s.frame, s.y, s.x) for s in tr.spots] == [
            (t, tr.spots[0].y, tr.spots[0].x + t) for t in range(3)
        ]
        assert tr.displacement == pytest.approx(0.2)
        assert tr.mean_speed == pytest.approx(0.1)


def test_object_measurement_uses_one_calibration_and_explicit_overrides():
    labels = np.zeros((2, 2, 2), dtype=np.uint8)
    labels[0, 0, 0] = labels[1, 1, 1] = 1
    weights = labels.copy()
    weights[1, 1, 1] = 3

    def calibrated(data):
        imp = api.from_numpy(data)
        api.set_calibration(
            imp, unit="um", pixel_width=0.25, pixel_height=500, pixel_depth=2000,
            origin=(2, -1, 0.25),
        )
        imp.calibration.set_y_unit("nm")
        imp.calibration.set_z_unit("nm")
        return imp

    mask = calibrated(labels)
    other = api.from_numpy(weights)
    api.set_calibration(other, unit="mm", pixel_depth=17, origin=(3, 4, 5))
    for source, signal in [(mask, other), (labels, calibrated(weights))]:
        _, (row,) = api.analyze_objects_3d(source, signal)
        assert api.measure_objects_3d(source, signal) == [row]
        assert row["unit"] == "µm"
        assert row["volume"] == 0.5
        assert [row[f"centroid_phys_{a}"] for a in "zyx"] == [0.5, 0.75, -0.375]
        assert [row[f"weighted_centroid_phys_{a}"] for a in "zyx"] == [1, 0.875, -0.3125]

    for options, unit, volume, centroid in [
        ({"spacing": (1, 1, 1)}, "µm", 2, [0.25, 1.5, -1.5]),
        ({"unit": "pixel"}, "pixel", 0.5, [0.5, 0.75, -0.375]),
        ({"origin": (0, 0, 0)}, "µm", 0.5, [1, 0.25, 0.125]),
    ]:
        _, (row,) = api.analyze_objects_3d(mask, other, is_labels=True, **options)
        assert api.measure_objects_3d(mask, other, **options) == [row]
        assert (row["unit"], row["volume"]) == (unit, volume)
        assert [row[f"centroid_phys_{a}"] for a in "zyx"] == centroid


@pytest.mark.parametrize("z", [0, 2])
def test_single_plane_crop_retains_voxel_depth_and_position(z):
    stack = api.from_numpy(np.ones((4, 2, 2), dtype=np.uint8))
    api.set_calibration(stack, unit="um", pixel_depth=2000, origin=(1, -1, 0))
    stack.calibration.set_z_unit("nm")
    plane = api.slice_hyperstack(stack, z=slice(z, z + 1))
    assert plane.calibration.z_origin == -z
    data, kwargs, _ = api.to_napari_layer(plane)
    for image in (plane, api.from_napari_layer(data, kwargs)):
        labels, (row,) = api.analyze_objects_3d(image, image)
        assert labels.shape == (2, 2)
        assert api.measure_objects_3d(image, image) == [row]
        assert api.measure_objects_3d(labels, image) == [row]
        assert row["volume"] == 8
        assert row["centroid_phys_z"] == row["weighted_centroid_phys_z"] == 2 * z


def test_public_api_identity_measurements_and_multichannel_errors() -> None:
    # fijera.api is a live proxy exposing the same callable objects.
    for name in ("from_numpy", "set_calibration", "split_channels", "analyze_objects_3d"):
        assert getattr(public, name) is getattr(api, name)
    raw = np.zeros((3, 2, 6, 8), dtype=np.uint16)
    raw[:, 0, 1:4, 2:6] = 1
    raw[:, 1, 1:4, 2:6] = 73
    results = []
    for facade in (public, api):
        imp = facade.from_numpy(raw, axes="ZCYX")
        facade.set_calibration(imp, pixel_width=0.25, pixel_height=500, pixel_depth=2, unit="um")
        imp.calibration.set_y_unit("nm")
        mask, intensity = facade.split_channels(imp)
        for operands in ((imp, intensity), (mask, imp)):
            with pytest.raises(ValueError, match=r"one channel and one frame .*C=2"):
                facade.analyze_objects_3d(*operands)
        labels, rows = facade.analyze_objects_3d(mask, intensity)
        np.testing.assert_array_equal(labels, raw[:, 0])
        assert len(rows) == 1
        assert rows[0]["volume"] == pytest.approx(36 * 0.25 * 0.5 * 2)
        assert rows[0]["mean"] == 73
        results.append(rows)
    assert results[0] == results[1]
