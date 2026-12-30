"""Tests for Wave 3C: scale speedups, virtual/OME-XML parity, H5VirtualStack, and OME-NGFF v0.5 sharding."""
from __future__ import annotations

import json
import pathlib
import sys
import types
from typing import Any

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ext import (
    classify,
    readers,
    single_cell,
    smlm,
    tracking,
    virtual_stack,
    volumes,
    writers,
    zarr_writer,
)
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32, ArrayPlanes, ImagePlus

# ---------------------------------------------------------------------------
# 1. Cardano 3x3 symmetric eigenvalues in classify.py
# ---------------------------------------------------------------------------


def test_cardano_eigvalsh_matches_numpy_across_edge_cases() -> None:
    rng = np.random.default_rng(42)
    n = 512
    raw = rng.normal(0.0, 10.0, size=(n, 3, 3))
    sym = 0.5 * (raw + np.swapaxes(raw, 1, 2))

    # Inject edge cases: zero, diagonal, negative diagonal, repeated eigenvalues, tiny off-diag
    sym[0] = 0.0
    sym[1] = np.diag([5.0, -2.0, 1.0])
    sym[2] = np.diag([3.0, 3.0, 3.0])
    sym[3] = np.diag([-7.0, -7.0, 2.0])
    sym[4] = np.array([[10.0, 1e-16, 0.0], [1e-16, 2.0, 0.0], [0.0, 0.0, -4.0]])
    sym[5] = np.array([[1.0, 1.0, 1.0], [1.0, 1.0, 1.0], [1.0, 1.0, 1.0]])

    l_min, l_mid, l_max = classify._eigvalsh_sym3x3(
        sym[:, 0, 0],
        sym[:, 1, 1],
        sym[:, 2, 2],
        sym[:, 0, 1],
        sym[:, 0, 2],
        sym[:, 1, 2],
    )
    got = np.stack([l_min, l_mid, l_max], axis=1)
    ref = np.linalg.eigvalsh(sym)
    np.testing.assert_allclose(got, ref, rtol=1e-10, atol=1e-10)


def test_extract_pixel_features_3d_hessian_and_structure_accuracy() -> None:
    rng = np.random.default_rng(7)
    vol = rng.uniform(0.0, 100.0, size=(8, 12, 12)).astype(np.float32)
    feats, names = classify.extract_pixel_features_3d(
        vol, sigmas=(1.0,), features=("hessian", "structure")
    )
    assert names == (
        "hessian_l1_s1",
        "hessian_l2_s1",
        "hessian_l3_s1",
        "structure_energy_s1",
        "structure_coherency_s1",
    )
    # Eigenvalues ordered l1 >= l2 >= l3 everywhere
    assert np.all(feats[0] >= feats[1] - 1e-5)
    assert np.all(feats[1] >= feats[2] - 1e-5)
    assert np.all((feats[4] >= 0.0) & (feats[4] <= 1.0))


# ---------------------------------------------------------------------------
# 2. Tracking: sparse spatial hash, component decomposition & lazy SciPy paths
# ---------------------------------------------------------------------------


def test_tracking_large_frame_spatial_hash_matches_dense_lap() -> None:
    rng = np.random.default_rng(123)
    n = 90  # n * m = 8100 > 4096 triggers pure-NumPy spatial hash grid + components
    pts0 = rng.uniform(0.0, 200.0, size=(n, 3))
    pts1 = pts0 + rng.normal(0.0, 1.5, size=(n, 3))
    # Shuffle frame 1 order
    perm = rng.permutation(n)
    pts1 = pts1[perm]

    max_d = 8.0
    dummy = max_d * max_d + 1.0
    links_sparse = tracking._solve_gated_lap_coords(pts0, pts1, max_d, dummy)

    diff = pts0[:, None, :] - pts1[None, :, :]
    d_sq = np.sum(diff * diff, axis=2)
    # Compare total matching cost (optimal matching cost must be identical)
    cost_sparse = sum(float(d_sq[i, j]) for i, j in links_sparse) + (n - len(links_sparse)) * dummy

    # Force dense Hungarian directly
    forb = (n + 2) * dummy + 1000.0
    valid = d_sq <= max_d * max_d
    full_cost = np.full((n, n + n), forb, dtype=np.float64)
    full_cost[:, :n] = np.where(valid, d_sq, forb)
    for i in range(n):
        full_cost[i, n + i] = dummy
    assign_dense = tracking._hungarian_rectangular(full_cost)
    links_dense = [(i, int(assign_dense[i])) for i in range(n) if 0 <= int(assign_dense[i]) < n and valid[i, int(assign_dense[i])]]
    cost_dense = sum(float(d_sq[i, j]) for i, j in links_dense) + (n - len(links_dense)) * dummy

    assert len(links_sparse) == len(links_dense)
    assert cost_sparse == pytest.approx(cost_dense, rel=1e-12, abs=1e-12)


def test_tracking_lazy_scipy_hungarian_and_ckdtree_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, int] = {"lsa": 0, "kdtree": 0}

    def fake_lsa(cost: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        calls["lsa"] += 1
        # Solve via greedy/exact using pure-python fallback by temporarily clearing scipy
        n_r, _n_c = cost.shape
        monkeypatch.setattr(tracking, "_scipy_linear_sum_assignment", lambda: None)
        assign = tracking._hungarian_rectangular(cost)
        monkeypatch.setattr(tracking, "_scipy_linear_sum_assignment", lambda: fake_lsa)
        return np.arange(n_r, dtype=np.intp), assign

    class FakeKDTree:
        def __init__(self, pts: np.ndarray) -> None:
            calls["kdtree"] += 1
            self.pts = np.asarray(pts, dtype=np.float64)

        def query_ball_tree(self, other: FakeKDTree, r: float) -> list[list[int]]:
            diff = self.pts[:, None, :] - other.pts[None, :, :]
            d2 = np.sum(diff * diff, axis=2)
            return [np.nonzero(d2[i] <= r * r)[0].tolist() for i in range(len(self.pts))]

    monkeypatch.setattr(tracking, "_scipy_linear_sum_assignment", lambda: fake_lsa)
    monkeypatch.setattr(tracking, "_scipy_ckdtree", lambda: FakeKDTree)

    rng = np.random.default_rng(5)
    src = rng.uniform(0.0, 50.0, size=(20, 3))
    dst = src + rng.normal(0.0, 0.5, size=(20, 3))
    links = tracking._solve_gated_lap_coords(src, dst, 5.0, 26.0)
    assert len(links) == 20
    assert calls["kdtree"] >= 2
    assert calls["lsa"] >= 1


# ---------------------------------------------------------------------------
# 3. Single-cell O(N) nearest-neighbor
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ndim", [2, 3])
def test_single_cell_nn_grid_exact_parity_with_brute(ndim: int) -> None:
    rng = np.random.default_rng(100 + ndim)
    dst = rng.uniform(0.0, 100.0, size=(120, ndim))
    src = rng.uniform(-15.0, 115.0, size=(120, ndim))
    # Inject exact ties and an extreme outlier outside the search box
    src[0] = dst[10]
    src[1] = np.full(ndim, 500.0)
    if ndim == 2:
        dst[5] = np.array([10.0, 10.0])
        dst[25] = np.array([10.0, 10.0])
        src[2] = np.array([10.0, 10.0])

    grid_res = single_cell._pairwise_nn_grid(src, dst)
    assert grid_res is not None
    d_grid, idx_grid = grid_res
    d_brute, idx_brute = single_cell._pairwise_nn_brute(src, dst)

    np.testing.assert_allclose(d_grid, d_brute, rtol=1e-12, atol=1e-12)
    np.testing.assert_array_equal(idx_grid, idx_brute)


def test_single_cell_nn_degenerate_and_scipy_path(monkeypatch: pytest.MonkeyPatch) -> None:
    # Planar 3D (Z span == 0) + all-identical dst
    dst_flat = np.column_stack([np.linspace(0, 50, 80), np.linspace(0, 50, 80), np.zeros(80)])
    src_flat = dst_flat + np.array([0.1, -0.1, 2.0])
    d1, i1 = single_cell._pairwise_nn_distances(src_flat, dst_flat)
    d_ref, i_ref = single_cell._pairwise_nn_brute(src_flat, dst_flat)
    np.testing.assert_allclose(d1, d_ref, rtol=1e-12, atol=1e-12)
    np.testing.assert_array_equal(i1, i_ref)

    dst_same = np.ones((80, 2)) * 5.0
    src_same = np.arange(160, dtype=np.float64).reshape(80, 2)
    d2, i2 = single_cell._pairwise_nn_distances(src_same, dst_same)
    assert np.all(i2 == 0)
    np.testing.assert_allclose(d2, np.linalg.norm(src_same - 5.0, axis=1))

    # Mock scipy.spatial.cKDTree path
    used = {"called": False}

    class FakeCKDTree:
        def __init__(self, pts: np.ndarray) -> None:
            self.pts = pts

        def query(self, q: np.ndarray, k: int = 1) -> tuple[np.ndarray, np.ndarray]:
            assert k == 1
            used["called"] = True
            return single_cell._pairwise_nn_brute(q, self.pts)

    fake_spatial = types.ModuleType("scipy.spatial")
    fake_spatial.cKDTree = FakeCKDTree  # type: ignore[attr-defined]
    fake_scipy = types.ModuleType("scipy")
    fake_scipy.spatial = fake_spatial  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "scipy", fake_scipy)
    monkeypatch.setitem(sys.modules, "scipy.spatial", fake_spatial)

    d3, i3 = single_cell._pairwise_nn_distances(src_flat, dst_flat)
    assert used["called"] is True
    np.testing.assert_allclose(d3, d_ref, rtol=1e-12, atol=1e-12)
    np.testing.assert_array_equal(i3, i_ref)


# ---------------------------------------------------------------------------
# 4. SMLM batched LM parity
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("method", ["lsq", "wlsq", "mle"])
def test_smlm_batched_lm_matches_single_patch_fitter(method: str) -> None:
    h, w = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    img = np.full((h, w), 12.0, dtype=np.float64)
    true_emitters = [
        (10.3, 12.7, 1800.0, 1.3, 1.3),
        (25.8, 18.2, 2400.0, 1.4, 1.2),
        (42.1, 30.6, 1500.0, 1.2, 1.5),
        (16.4, 48.9, 2100.0, 1.35, 1.35),
        (50.2, 50.4, 1900.0, 1.25, 1.3),
        (1.2, 32.3, 1600.0, 1.3, 1.3),  # near border (edge-clipped patch shape)
    ]
    for x0, y0, ph, sx, sy in true_emitters:
        img += ph * (1.0 / (2.0 * np.pi * sx * sy)) * np.exp(
            -0.5 * (((xx - x0) / sx) ** 2 + ((yy - y0) / sy) ** 2)
        )

    batch_emitters = smlm.localize_emitters(
        img, sigma_psf=1.3, threshold_factor=4.0, fit_radius=3, method=method, pixel_size=100.0
    )
    assert len(batch_emitters) == len(true_emitters)

    # Compare every batched emitter against single-patch `fit_gaussian_emitter_2d`
    for em in batch_emitters:
        cx = int(round(em.x))
        cy = int(round(em.y))
        y0 = max(0, cy - 3)
        y1 = min(h, cy + 4)
        x0 = max(0, cx - 3)
        x1 = min(w, cx + 4)
        single = smlm.fit_gaussian_emitter_2d(
            img[y0:y1, x0:x1],
            initial_sigma=1.3,
            method=method,
            pixel_size=100.0,
        )
        assert em.x == pytest.approx(x0 + single.x, abs=1e-5)
        assert em.y == pytest.approx(y0 + single.y, abs=1e-5)
        assert em.photons == pytest.approx(single.photons, rel=1e-4)
        assert em.background == pytest.approx(single.background, rel=1e-4, abs=1e-4)
        assert em.uncertainty_xy == pytest.approx(single.uncertainty_xy, rel=1e-4)


def test_smlm_batched_lm_singular_flat_patch_marks_inf_uncertainty() -> None:
    flat = np.full((2, 7, 7), 10.0, dtype=np.float64)
    _theta, _chi2, singular = smlm._fit_lm_2d_batch(flat, 1.3, "lsq", 30)
    assert np.all(singular)


# ---------------------------------------------------------------------------
# 5. Eager == Virtual metadata parity (.svs, .qptiff, .lsm) + lazy LSM slicing
# ---------------------------------------------------------------------------


def test_eager_virtual_metadata_parity_svs_and_qptiff(tmp_path: pathlib.Path) -> None:
    # 1. Synthetic pyramidal Aperio .svs with MPP and pyramid level 1
    svs_path = tmp_path / "slide.svs"
    lvl0 = (np.arange(32 * 32 * 3, dtype=np.uint8) % 251).reshape(32, 32, 3)
    lvl1 = lvl0[::2, ::2, :].copy()
    svs_desc = "Aperio Image Library v12.0.15\r\n32x32 |AppMag = 40|MPP = 0.2525|Filename = slide"
    with tifffile.TiffWriter(str(svs_path)) as tw:
        tw.write(lvl0, photometric="rgb", description=svs_desc, subifds=1)
        tw.write(lvl1, photometric="rgb", subfiletype=1)

    eager0 = api.open_image(svs_path, virtual=False, level=0)
    with api.open_image(svs_path, virtual=True, level=0) as virt0:
        assert virt0.is_virtual() is True
        assert (virt0.width, virt0.height, virt0.image_type) == (eager0.width, eager0.height, COLOR_RGB)
        assert virt0.calibration.pixel_width == pytest.approx(0.2525)
        assert virt0.calibration.pixel_height == pytest.approx(0.2525)
        assert virt0.calibration.unit == eager0.calibration.unit == "µm"
        assert np.array_equal(api.to_numpy(virt0), api.to_numpy(eager0))

    eager1 = api.open_image(svs_path, virtual=False, level=1)
    with api.open_image(svs_path, virtual=True, level=1) as virt1:
        assert (virt1.width, virt1.height) == (16, 16)
        assert virt1.calibration.pixel_width == pytest.approx(eager1.calibration.pixel_width)
        assert virt1.calibration.pixel_width == pytest.approx(0.505)
        assert np.array_equal(api.to_numpy(virt1), api.to_numpy(eager1))

    # 2. Synthetic PerkinElmer .qptiff with 3 biomarker channels
    qp_path = tmp_path / "panel.qptiff"
    ch_names = ["DAPI", "CD3", "PanCK"]
    ch_data = np.stack(
        [np.full((32, 32), (i + 1) * 100, dtype=np.uint16) for i in range(3)], axis=0
    )
    with tifffile.TiffWriter(str(qp_path)) as tw:
        for i, name in enumerate(ch_names):
            xml = (
                f"<PerkinElmer-QPI-ImageDescription>"
                f"<Name>{name}</Name><Biomarker>{name}</Biomarker>"
                f"</PerkinElmer-QPI-ImageDescription>"
            )
            tw.write(
                ch_data[i],
                tile=(16, 16),
                photometric="minisblack",
                description=xml,
                metadata=None,
            )

    eager_qp = api.open_image(qp_path, virtual=False)
    with api.open_image(qp_path, virtual=True) as virt_qp:
        assert virt_qp.is_virtual() is True
        assert (virt_qp.n_channels, virt_qp.n_slices, virt_qp.n_frames) == (
            eager_qp.n_channels,
            eager_qp.n_slices,
            eager_qp.n_frames,
        ) == (3, 1, 1)
        assert virt_qp.get_prop("OME.ChannelNames") == eager_qp.get_prop("OME.ChannelNames") == "DAPI\nCD3\nPanCK"
        for c in range(3):
            assert np.array_equal(virt_qp.planes.plane(0, 0, c), eager_qp.planes.plane(0, 0, c))


def test_lsm_eager_virtual_parity_and_lazy_position_slicing(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lsm_path = tmp_path / "multi_pos.lsm"
    lsm_path.write_bytes(b"fake-lsm")

    # 3 positions x 2 Z slices x 8x10 uint16
    vol = np.arange(3 * 2 * 8 * 10, dtype=np.uint16).reshape(3, 2, 8, 10)
    read_pages: list[int] = []

    class FakePage:
        def __init__(self, idx: int, arr: np.ndarray) -> None:
            self.index = idx
            self._arr = arr
            self.imagewidth = 10
            self.imagelength = 8
            self.bitspersample = 16
            self.samplesperpixel = 1
            self.sampleformat = 1
            self.colormap = None
            self.compression = 1
            self.description = None
            self.tags: dict[str, Any] = {}

        def asarray(self) -> np.ndarray:
            read_pages.append(self.index)
            return self._arr.copy()

    pages = [FakePage(p * 2 + z, vol[p, z]) for p in range(3) for z in range(2)]

    class FakeSeries:
        axes = "PZYX"
        shape = (3, 2, 8, 10)
        dtype = np.dtype(np.uint16)
        name = "LSM"

        def __init__(self) -> None:
            self.pages = pages
            self.levels = [self]

        def asarray(self) -> np.ndarray:
            raise AssertionError("full series.asarray() must not be called for lazy multi-position LSM")

    class FakeTiffFile:
        is_lsm = True
        is_ome = False
        is_svs = False
        is_qpi = False
        ome_metadata = None
        lsm_metadata = {
            "VoxelSizeX": 2.5e-7,
            "VoxelSizeY": 2.5e-7,
            "VoxelSizeZ": 1.0e-6,
            "TimeIntervall": 0.5,
            "ChannelColors": {"ChannelNames": ["GFP"]},
        }

        def __init__(self, _path: str) -> None:
            self.pages = pages
            self.series = [FakeSeries()]

        def close(self) -> None:
            pass

        def __enter__(self) -> FakeTiffFile:
            return self

        def __exit__(self, *args: Any) -> None:
            pass

    monkeypatch.setattr(tifffile, "TiffFile", FakeTiffFile)

    read_pages.clear()
    eager = api.open_image(lsm_path, scene=2, virtual=False)
    assert read_pages == [4, 5]  # ONLY position 2's two Z pages!
    assert eager.calibration.pixel_width == pytest.approx(0.25)
    assert eager.calibration.pixel_depth == pytest.approx(1.0)
    assert eager.calibration.frame_interval == pytest.approx(0.5)
    assert eager.get_prop("OME.ChannelNames") == "GFP"
    assert eager.get_prop("Scene.Name") == "Position 2"
    np.testing.assert_array_equal(api.to_numpy(eager), vol[2])

    read_pages.clear()
    with api.open_image(lsm_path, scene=2, virtual=True) as virt:
        assert virt.is_virtual() is True
        # Opening virtual reads only slice 1 for 16-bit display range (page 4)
        assert read_pages == [4]
        assert virt.calibration.pixel_width == pytest.approx(eager.calibration.pixel_width)
        assert virt.calibration.pixel_depth == pytest.approx(eager.calibration.pixel_depth)
        assert virt.calibration.frame_interval == pytest.approx(eager.calibration.frame_interval)
        assert virt.get_prop("OME.ChannelNames") == "GFP"
        assert virt.get_prop("Scene.Name") == "Position 2"
        np.testing.assert_array_equal(virt.planes.plane(0, 1, 0), vol[2, 1])
        assert read_pages == [4, 5]


# ---------------------------------------------------------------------------
# 6. H5VirtualStack + open_virtual_hdf5 (.ims & .h5/.hdf5)
# ---------------------------------------------------------------------------


def _install_fake_h5py(
    monkeypatch: pytest.MonkeyPatch,
    files_map: dict[str, dict[str, Any]],
    reads: list[tuple[str, Any]],
) -> None:
    class FakeDataset:
        def __init__(self, path: str, data: np.ndarray, attrs: dict[str, Any] | None = None) -> None:
            self._path = path
            self._data = data
            self.shape = data.shape
            self.dtype = data.dtype
            self.ndim = data.ndim
            self.attrs = dict(attrs or {})

        def __getitem__(self, key: Any) -> np.ndarray:
            reads.append((self._path, key))
            return self._data[key]

    class FakeGroup(dict):
        def __init__(self, attrs: dict[str, Any] | None = None) -> None:
            super().__init__()
            self.attrs = dict(attrs or {})

    class FakeFile(FakeGroup):
        def __init__(self, path: str, mode: str = "r") -> None:
            assert mode == "r"
            spec = files_map[pathlib.Path(path).name]
            super().__init__(spec.get("attrs"))
            self.closed = False
            self._populate(self, spec["tree"], "")

        def _populate(self, grp: FakeGroup, tree: dict[str, Any], prefix: str) -> None:
            for k, v in tree.items():
                full = f"{prefix}/{k}"
                if isinstance(v, tuple) and v[0] == "ds":
                    grp[k] = FakeDataset(full, v[1], v[2] if len(v) > 2 else None)
                elif isinstance(v, dict):
                    sub = FakeGroup(v.get("__attrs__"))
                    self._populate(sub, {kk: vv for kk, vv in v.items() if kk != "__attrs__"}, full)
                    grp[k] = sub

        def __getitem__(self, key: str) -> Any:
            if "/" in key:
                cur: Any = self
                for part in key.strip("/").split("/"):
                    cur = dict.__getitem__(cur, part)
                return cur
            return dict.__getitem__(self, key)

        def visititems(self, fn: Any) -> None:
            def _walk(grp: FakeGroup, pref: str) -> None:
                for k, v in grp.items():
                    p = f"{pref}/{k}" if pref else k
                    fn(p, v)
                    if isinstance(v, FakeGroup):
                        _walk(v, p)

            _walk(self, "")

        def close(self) -> None:
            self.closed = True

        def __enter__(self) -> FakeFile:
            return self

        def __exit__(self, *args: Any) -> None:
            self.close()

    fake_mod = types.ModuleType("h5py")
    fake_mod.File = FakeFile  # type: ignore[attr-defined]
    fake_mod.Dataset = FakeDataset  # type: ignore[attr-defined]
    fake_mod.Group = FakeGroup  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "h5py", fake_mod)


def test_h5_virtual_stack_imaris_and_generic_hdf5(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ims_path = tmp_path / "sample.ims"
    ims_path.write_bytes(b"ims")
    h5_path = tmp_path / "stack.hdf5"
    h5_path.write_bytes(b"h5")

    c0_lvl0 = np.arange(4 * 16 * 16, dtype=np.uint16).reshape(4, 16, 16)
    c1_lvl0 = (c0_lvl0 + 500).astype(np.uint16)
    c0_lvl1 = c0_lvl0[::2, ::2, ::2].copy()
    c1_lvl1 = c1_lvl0[::2, ::2, ::2].copy()
    h5_arr = np.arange(3 * 2 * 10 * 12, dtype=np.uint8).reshape(3, 2, 10, 12)

    reads: list[tuple[str, Any]] = []
    files_map = {
        "sample.ims": {
            "tree": {
                "DataSet": {
                    "ResolutionLevel 0": {
                        "TimePoint 0": {
                            "Channel 0": {"Data": ("ds", c0_lvl0)},
                            "Channel 1": {"Data": ("ds", c1_lvl0)},
                        }
                    },
                    "ResolutionLevel 1": {
                        "TimePoint 0": {
                            "Channel 0": {"Data": ("ds", c0_lvl1)},
                            "Channel 1": {"Data": ("ds", c1_lvl1)},
                        }
                    },
                },
                "DataSetInfo": {
                    "Image": {
                        "__attrs__": {
                            "X": np.bytes_(b"16"),
                            "Y": np.bytes_(b"16"),
                            "Z": np.bytes_(b"4"),
                            "ExtMin0": np.bytes_(b"0.0"),
                            "ExtMax0": np.bytes_(b"3.2"),
                            "ExtMin1": np.bytes_(b"0.0"),
                            "ExtMax1": np.bytes_(b"3.2"),
                            "ExtMin2": np.bytes_(b"0.0"),
                            "ExtMax2": np.bytes_(b"4.0"),
                            "Unit": np.bytes_(b"um"),
                        }
                    },
                    "Channel 0": {"__attrs__": {"Name": np.bytes_(b"DAPI"), "Color": np.bytes_(b"0 0 1")}},
                    "Channel 1": {"__attrs__": {"Name": np.bytes_(b"GFP"), "Color": np.bytes_(b"0 1 0")}},
                },
            }
        },
        "stack.hdf5": {
            "tree": {
                "images": {
                    "raw": (
                        "ds",
                        h5_arr,
                        {
                            "axes": "ZCYX",
                            "element_size_um": np.array([1.5, 0.25, 0.25]),
                            "channel_names": ["ChA", "ChB"],
                        },
                    )
                }
            }
        },
    }
    _install_fake_h5py(monkeypatch, files_map, reads)

    # 1. Imaris virtual level 0 and level 1 match eager identically & never read full cube
    eager_ims = api.open_image(ims_path, level=0, virtual=False)
    reads.clear()
    with api.open_image(ims_path, level=0, virtual=True) as virt_ims:
        assert virt_ims.is_virtual() is True
        assert isinstance(virt_ims.planes, virtual_stack.H5VirtualStack)
        assert (virt_ims.n_channels, virt_ims.n_slices, virt_ims.n_frames) == (2, 4, 1)
        assert virt_ims.calibration.pixel_width == pytest.approx(0.2)
        assert virt_ims.calibration.pixel_depth == pytest.approx(1.0)
        assert virt_ims.get_prop("OME.ChannelNames") == "DAPI\nGFP"
        # Only slice 1 (z=0, c=0) was read for 16-bit display range
        assert len(reads) == 1
        assert np.array_equal(virt_ims.planes.plane(0, 3, 1), c1_lvl0[3])
        assert np.array_equal(virt_ims.planes.plane(0, 3, 1), eager_ims.planes.plane(0, 3, 1))
        assert virt_ims.planes.cache_hits >= 1
    assert virt_ims.planes.closed is True

    with api.open_image(ims_path, level=1, virtual=True) as virt_ims1:
        assert (virt_ims1.width, virt_ims1.height, virt_ims1.n_slices) == (8, 8, 2)
        assert virt_ims1.calibration.pixel_width == pytest.approx(0.4)
        assert virt_ims1.calibration.pixel_depth == pytest.approx(2.0)
        assert np.array_equal(virt_ims1.planes.plane(0, 1, 0), c0_lvl1[1])

    # 2. Generic .hdf5 virtual matches eager & slices single planes only
    eager_h5 = api.open_image(h5_path, virtual=False)
    reads.clear()
    with api.open_image(h5_path, virtual=True) as virt_h5:
        assert virt_h5.is_virtual() is True
        assert isinstance(virt_h5.planes, virtual_stack.H5VirtualStack)
        assert (virt_h5.n_channels, virt_h5.n_slices, virt_h5.n_frames) == (2, 3, 1)
        assert virt_h5.calibration.pixel_width == pytest.approx(0.25)
        assert virt_h5.calibration.pixel_depth == pytest.approx(1.5)
        assert virt_h5.get_prop("OME.ChannelNames") == "ChA\nChB"
        assert virt_h5.get_prop("Scene.Name") == eager_h5.get_prop("Scene.Name")
        assert len(reads) == 0  # uint8 doesn't even read slice 1 on open!
        p = virt_h5.planes.plane(0, 2, 1)
        assert np.array_equal(p, h5_arr[2, 1])
        assert len(reads) == 1
        assert reads[0][1] == (2, 1, slice(None), slice(None))


# ---------------------------------------------------------------------------
# 7. Lazy multi-scene ND2 & CZI slicing
# ---------------------------------------------------------------------------


def test_lazy_multiscene_nd2_and_czi_never_read_full_cube(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. ND2 via read_frame (3 positions x 2 Z x 6x8)
    nd2_path = tmp_path / "positions.nd2"
    nd2_path.write_bytes(b"nd2")
    vol_nd2 = np.arange(3 * 2 * 6 * 8, dtype=np.uint16).reshape(3, 2, 6, 8)
    nd2_calls: list[int] = []

    class FakeND2File:
        sizes = {"P": 3, "Z": 2, "Y": 6, "X": 8}

        def __init__(self, _p: str) -> None:
            pass

        def read_frame(self, seq_index: int) -> np.ndarray:
            nd2_calls.append(seq_index)
            p_i, z_i = divmod(seq_index, 2)
            return vol_nd2[p_i, z_i]

        def asarray(self) -> np.ndarray:
            raise AssertionError("f.asarray() must not be called when read_frame can slice P lazily")

        def __enter__(self) -> FakeND2File:
            return self

        def __exit__(self, *args: Any) -> None:
            pass

    fake_nd2 = types.ModuleType("nd2")
    fake_nd2.ND2File = FakeND2File  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "nd2", fake_nd2)

    imp_nd2 = readers.open_nd2(nd2_path, scene=1)
    assert nd2_calls == [2, 3]
    np.testing.assert_array_equal(api.to_numpy(imp_nd2), vol_nd2[1])

    # 2. Legacy czifile via filtered_subblock_directory.data()
    czi_path = tmp_path / "scenes.czi"
    czi_path.write_bytes(b"czi")
    vol_czi = np.arange(2 * 2 * 6 * 8, dtype=np.uint16).reshape(2, 2, 6, 8)
    czi_reads: list[tuple[int, int]] = []

    class FakeDimEntry:
        def __init__(self, dim: str, start: int, size: int) -> None:
            self.dimension = dim
            self.start = start
            self.size = size

    class FakeSubblock:
        def __init__(self, s_i: int, z_i: int) -> None:
            self._s = s_i
            self._z = z_i
            self.dimension_entries = [
                FakeDimEntry("S", s_i, 1),
                FakeDimEntry("Z", z_i, 1),
                FakeDimEntry("Y", 0, 6),
                FakeDimEntry("X", 0, 8),
            ]
            self.mosaic_index = None

        def data(self) -> np.ndarray:
            czi_reads.append((self._s, self._z))
            return vol_czi[self._s, self._z]

    class FakeCziFile:
        axes = "SZYX"
        shape = (2, 2, 6, 8)
        scenes = None

        def __init__(self, _p: str) -> None:
            self.filtered_subblock_directory = [
                FakeSubblock(s_i, z_i) for s_i in range(2) for z_i in range(2)
            ]

        def metadata(self) -> str:
            return "<ImageDocument/>"

        def asarray(self) -> np.ndarray:
            raise AssertionError("cf.asarray() must not be called when subblocks can slice S lazily")

        def __enter__(self) -> FakeCziFile:
            return self

        def __exit__(self, *args: Any) -> None:
            pass

    fake_czi = types.ModuleType("czifile")
    fake_czi.CziFile = FakeCziFile  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "czifile", fake_czi)
    monkeypatch.setitem(sys.modules, "pylibCZIrw", None)  # type: ignore[arg-type]
    monkeypatch.setitem(sys.modules, "pylibCZIrw.czi", None)  # type: ignore[arg-type]

    imp_czi = readers.open_czi(czi_path, scene=1)
    assert czi_reads == [(1, 0), (1, 1)]
    np.testing.assert_array_equal(api.to_numpy(imp_czi), vol_czi[1])


# ---------------------------------------------------------------------------
# 8. OME-XML <Channel> / <Plane> / <Objective> round-trips
# ---------------------------------------------------------------------------


def test_ome_xml_channel_plane_objective_roundtrip_eager_and_virtual(tmp_path: pathlib.Path) -> None:
    src_path = tmp_path / "rich_src.ome.tif"
    out_eager = tmp_path / "rich_roundtrip_eager.ome.tif"
    out_virt = tmp_path / "rich_roundtrip_virt.ome.tif"

    vol = np.arange(2 * 2 * 10 * 12, dtype=np.uint16).reshape(2, 2, 10, 12)  # Z=2, C=2
    rich_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<OME xmlns="http://www.openmicroscopy.org/Schemas/OME/2016-06">'
        '<Instrument ID="Instrument:0">'
        '<Objective ID="Objective:0" Manufacturer="Nikon" Model="Plan Apo 60x" '
        'NominalMagnification="60.0" LensNA="1.4" Immersion="Oil" WorkingDistance="130.0" WorkingDistanceUnit="µm"/>'
        "</Instrument>"
        '<Image ID="Image:0" Name="rich">'
        '<InstrumentRef ID="Instrument:0"/>'
        '<ObjectiveSettings ID="Objective:0" RefractiveIndex="1.515"/>'
        '<Pixels ID="Pixels:0" DimensionOrder="XYCZT" Type="uint16" '
        'SizeX="12" SizeY="10" SizeC="2" SizeZ="2" SizeT="1" '
        'PhysicalSizeX="0.108" PhysicalSizeXUnit="µm" '
        'PhysicalSizeY="0.108" PhysicalSizeYUnit="µm" '
        'PhysicalSizeZ="0.3" PhysicalSizeZUnit="µm">'
        '<Channel ID="Channel:0:0" Name="DAPI" Fluor="DAPI" ExcitationWavelength="405" '
        'ExcitationWavelengthUnit="nm" EmissionWavelength="460" EmissionWavelengthUnit="nm" '
        'PinholeSize="1.0" PinholeSizeUnit="AU" AcquisitionMode="LaserScanningConfocalMicroscopy"/>'
        '<Channel ID="Channel:0:1" Name="GFP" Fluor="EGFP" ExcitationWavelength="488" '
        'ExcitationWavelengthUnit="nm" EmissionWavelength="510" EmissionWavelengthUnit="nm" '
        'PinholeSize="1.2" PinholeSizeUnit="AU" AcquisitionMode="LaserScanningConfocalMicroscopy"/>'
        '<TiffData IFD="0" PlaneCount="4"/>'
        '<Plane TheC="0" TheZ="0" TheT="0" DeltaT="0.0" DeltaTUnit="s" ExposureTime="0.05" ExposureTimeUnit="s" PositionX="100.5" PositionXUnit="µm" PositionZ="0.0" PositionZUnit="µm"/>'
        '<Plane TheC="1" TheZ="0" TheT="0" DeltaT="0.06" DeltaTUnit="s" ExposureTime="0.08" ExposureTimeUnit="s" PositionX="100.5" PositionXUnit="µm" PositionZ="0.0" PositionZUnit="µm"/>'
        '<Plane TheC="0" TheZ="1" TheT="0" DeltaT="0.2" DeltaTUnit="s" ExposureTime="0.05" ExposureTimeUnit="s" PositionX="100.5" PositionXUnit="µm" PositionZ="0.3" PositionZUnit="µm"/>'
        '<Plane TheC="1" TheZ="1" TheT="0" DeltaT="0.26" DeltaTUnit="s" ExposureTime="0.08" ExposureTimeUnit="s" PositionX="100.5" PositionXUnit="µm" PositionZ="0.3" PositionZUnit="µm"/>'
        "</Pixels></Image></OME>"
    )
    tifffile.imwrite(
        str(src_path),
        vol.reshape(4, 10, 12),
        photometric="minisblack",
        description=rich_xml.encode("utf-8"),
        metadata=None,
    )

    imp = api.open_image(src_path, virtual=False)
    writers.save_ome_tiff(imp, out_eager)
    reopened = api.open_image(out_eager, virtual=False)

    ch = json.loads(reopened.get_prop("OME.Channels") or "[]")
    pl = json.loads(reopened.get_prop("OME.Planes") or "[]")
    obj = json.loads(reopened.get_prop("OME.Objective") or "{}")
    assert len(ch) == 2
    assert ch[0]["Fluor"] == "DAPI"
    assert ch[0]["ExcitationWavelength"] == pytest.approx(405.0)
    assert ch[1]["EmissionWavelength"] == pytest.approx(510.0)
    assert ch[1]["PinholeSize"] == pytest.approx(1.2)
    assert len(pl) == 4
    assert pl[3]["TheC"] == 1 and pl[3]["TheZ"] == 1
    assert pl[3]["DeltaT"] == pytest.approx(0.26)
    assert pl[3]["PositionZ"] == pytest.approx(0.3)
    assert obj["Model"] == "Plan Apo 60x"
    assert obj["Manufacturer"] == "Nikon"
    assert obj["NominalMagnification"] == pytest.approx(60.0)
    assert obj["LensNA"] == pytest.approx(1.4)
    assert obj["Immersion"] == "Oil"
    assert obj["RefractiveIndex"] == pytest.approx(1.515)

    # Also verify streaming virtual save -> virtual open round-trip
    with api.open_image(src_path, virtual=True) as v_src:
        writers.save_ome_tiff(v_src, out_virt)
    with api.open_image(out_virt, virtual=True) as v_re:
        assert json.loads(v_re.get_prop("OME.Objective") or "{}")["LensNA"] == pytest.approx(1.4)
        assert len(json.loads(v_re.get_prop("OME.Planes") or "[]")) == 4
        assert json.loads(v_re.get_prop("OME.Channels") or "[]")[1]["Fluor"] == "EGFP"


# ---------------------------------------------------------------------------
# 9. OME-NGFF v0.5 sharding_indexed + Z-chunk buffering + streaming apply_tiled
# ---------------------------------------------------------------------------


def test_ome_zarr_v05_sharding_and_z_chunk_buffering(tmp_path: pathlib.Path) -> None:
    arr = np.zeros((1, 8, 2, 32, 32), dtype=np.uint16)  # T=1, Z=8, C=2, H=32, W=32
    # Fill top-left quadrant and leave bottom-right zeros to test sparse inner chunks
    arr[0, :, 0, :16, :16] = np.arange(8 * 16 * 16, dtype=np.uint16).reshape(8, 16, 16) + 1
    arr[0, :, 1, 16:, :16] = 42
    imp = ImagePlus("sharded", ArrayPlanes(arr), image_type=GRAY16)
    imp.set_dimensions(2, 8, 1)

    # Reject shards with zarr_format=2 or non-multiple of chunks
    with pytest.raises(ValueError, match="zarr_format=3"):
        api.save_ome_zarr(imp, tmp_path / "bad.ome.zarr", zarr_format=2, chunks=(1, 2, 8, 8), shards=(1, 4, 16, 16))
    with pytest.raises(ValueError, match="multiples"):
        api.save_ome_zarr(imp, tmp_path / "bad2.ome.zarr", zarr_format=3, chunks=(1, 3, 8, 8), shards=(1, 4, 16, 16))

    # Eager sharded v0.5 pyramid (axes = ['c', 'z', 'y', 'x'], shape = (2, 8, 32, 32))
    out_eager = tmp_path / "sharded_eager.ome.zarr"
    api.save_ome_zarr(
        imp,
        out_eager,
        zarr_format=3,
        pyramid_levels=3,
        chunks=(1, 2, 8, 8),
        shards=(1, 4, 16, 16),
    )

    meta0 = json.loads((out_eager / "0" / "zarr.json").read_text(encoding="utf-8"))
    assert meta0["zarr_format"] == 3
    assert meta0["chunk_grid"]["configuration"]["chunk_shape"] == [1, 4, 16, 16]
    assert meta0["codecs"][0]["name"] == "sharding_indexed"
    assert meta0["codecs"][0]["configuration"]["chunk_shape"] == [1, 2, 8, 8]
    assert meta0["codecs"][0]["configuration"]["index_location"] == "end"

    # Outer shard count for (2, 8, 32, 32) / (1, 4, 16, 16) = 2*2*2*2 = 16 files (vs 128 unsharded chunks)
    shard_files = [p for p in (out_eager / "0" / "c").rglob("*") if p.is_file()]
    assert len(shard_files) == 16

    # Both eager and virtual readers decode sharded levels 0, 1, 2 bit-for-bit!
    read_e0 = api.open_image(out_eager, level=0, virtual=False)
    np.testing.assert_array_equal(read_e0.planes.array, arr)
    with api.open_image(out_eager, level=0, virtual=True) as read_v0:
        assert read_v0.is_virtual() is True
        for z_i in (0, 3, 7):
            for c_i in (0, 1):
                np.testing.assert_array_equal(read_v0.planes.plane(0, z_i, c_i), arr[0, z_i, c_i])
    read_e2 = api.open_image(out_eager, level=2, virtual=False)
    assert (read_e2.width, read_e2.height, read_e2.n_slices, read_e2.n_channels) == (8, 8, 8, 2)

    # Virtual streaming write with Z-chunk buffering (counts __setitem__ calls on level 0!)
    tif_src = tmp_path / "src_z8.ome.tif"
    writers.save_ome_tiff(imp, tif_src)
    setitem_calls = {"count": 0}
    orig_setitem = zarr_writer._PureZarrArrayWriter.__setitem__

    def _counting_setitem(self_w: Any, key: Any, val: Any) -> None:
        if self_w._dir.name == "0":
            setitem_calls["count"] += 1
        orig_setitem(self_w, key, val)

    out_virt = tmp_path / "sharded_virt.ome.zarr"
    with api.open_image(tif_src, virtual=True) as v_imp:
        zarr_writer._PureZarrArrayWriter.__setitem__ = _counting_setitem  # type: ignore[method-assign]
        try:
            api.save_ome_zarr(
                v_imp,
                out_virt,
                zarr_format=3,
                pyramid_levels=2,
                chunks=(1, 2, 16, 16),
                shards=(1, 4, 16, 16),
            )
        finally:
            zarr_writer._PureZarrArrayWriter.__setitem__ = orig_setitem  # type: ignore[method-assign]

    # 8 Z-slices / buf_z=4 = 2 slabs x 2 channels = 4 buffered writes (NOT 16 slice-by-slice writes!)
    assert setitem_calls["count"] == 4
    re_virt = api.open_image(out_virt, level=0, virtual=False)
    np.testing.assert_array_equal(re_virt.planes.array, arr)


def test_apply_tiled_streaming_v05_pyramids_and_sharding(tmp_path: pathlib.Path) -> None:
    vol = np.arange(8 * 32 * 32, dtype=np.float32).reshape(8, 32, 32)
    imp = ImagePlus("vol3d", ArrayPlanes(vol[None, :, None, :, :]), image_type=GRAY32)
    imp.set_dimensions(1, 8, 1)

    fn = lambda tile: tile * 2.0 + 1.0  # noqa: E731
    expected = volumes.apply_tiled(imp, fn, tile_size=(4, 16, 16), overlap=(1, 4, 4))
    assert isinstance(expected, ImagePlus)

    out_zarr = tmp_path / "tiled_v05.ome.zarr"
    with api.apply_tiled(
        imp,
        fn,
        tile_size=(4, 16, 16),
        overlap=(1, 4, 4),
        out_path=out_zarr,
        zarr_format=3,
        pyramid_levels=3,
        chunks=(2, 16, 16),
        shards=(4, 16, 16),
    ) as streamed:
        assert streamed.is_virtual() is True
        root_doc = json.loads((out_zarr / "zarr.json").read_text(encoding="utf-8"))
        assert root_doc["zarr_format"] == 3
        assert root_doc["attributes"]["ome"]["version"] == "0.5"
        assert len(root_doc["attributes"]["ome"]["multiscales"][0]["datasets"]) == 3
        arr0_doc = json.loads((out_zarr / "0" / "zarr.json").read_text(encoding="utf-8"))
        assert arr0_doc["codecs"][0]["name"] == "sharding_indexed"
        for z_i in range(8):
            np.testing.assert_allclose(
                streamed.planes.plane(0, z_i, 0), expected.planes.plane(0, z_i, 0)
            )

    lvl1 = api.open_image(out_zarr, level=1, virtual=False)
    assert (lvl1.width, lvl1.height, lvl1.n_slices) == (16, 16, 8)
    lvl2 = api.open_image(out_zarr, level=2, virtual=False)
    assert (lvl2.width, lvl2.height, lvl2.n_slices) == (8, 8, 8)
