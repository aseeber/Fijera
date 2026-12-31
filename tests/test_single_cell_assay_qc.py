"""Tests for M2E (Item 9): cleanroom `single_cell`, `assay_qc`, and plate heatmap SVG."""
from __future__ import annotations

import builtins
import math
import pathlib
import subprocess
import sys
import types
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import assay_qc, colocalization, reporting, single_cell
from pyfiji.ext.smlm import Emitter
from pyfiji.ext.tracking import Spot
from pyfiji.ij1.calibration import Calibration

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# single_cell: relate_objects, assign_spots_to_cells, colocalize_by_label
# ---------------------------------------------------------------------------


def test_relate_objects_2d_and_3d_hierarchy_and_edge_cases() -> None:
    parents = np.zeros((10, 10), dtype=np.int32)
    parents[0:5, 0:5] = 1
    parents[5:10, 5:10] = 2

    children = np.zeros((10, 10), dtype=np.int32)
    children[1:3, 1:3] = 10  # 100% inside parent 1
    children[1:3, 3:5] = 11  # 100% inside parent 1
    children[4:6, 4:6] = 12  # 1 px in parent 1, 1 px in parent 2, 2 px background -> max overlap 0.25
    children[7:9, 7:9] = 13  # 100% inside parent 2

    res = single_cell.relate_objects(parents, children, min_overlap=0.5)
    assert res["child_to_parent"] == {10: 1, 11: 1, 13: 2}
    assert res["parent_to_children"] == {1: [10, 11], 2: [13]}
    assert res["child_counts"] == {1: 2, 2: 1}
    assert [r["child_id"] for r in res["rows"]] == [10, 11, 12, 13]
    row12 = next(r for r in res["rows"] if r["child_id"] == 12)
    assert row12["parent_id"] == 0
    assert row12["overlap_fraction"] == pytest.approx(0.25)

    # Lower min_overlap links child 12 to parent 1 (tie broken by smallest parent_id).
    res_loose = single_cell.relate_objects(parents, children, min_overlap=0.25)
    assert res_loose["child_to_parent"][12] == 1

    # 3D hierarchy
    p3 = np.zeros((4, 6, 6), dtype=np.int32)
    p3[0:3, 0:4, 0:4] = 5
    c3 = np.zeros((4, 6, 6), dtype=np.int32)
    c3[1:3, 1:3, 1:3] = 2
    res3 = single_cell.relate_objects(p3, c3, min_overlap=0.5)
    assert res3["child_to_parent"] == {2: 5}
    assert res3["child_counts"] == {5: 1}

    # Empty child labels
    empty_res = single_cell.relate_objects(parents, np.zeros_like(parents))
    assert empty_res["child_to_parent"] == {}
    assert empty_res["parent_to_children"] == {1: [], 2: []}
    assert empty_res["child_counts"] == {1: 0, 2: 0}
    assert empty_res["rows"] == []

    with pytest.raises(ValueError, match="does not match"):
        single_cell.relate_objects(parents, np.zeros((8, 8), dtype=np.int32))


def test_assign_spots_to_cells_2d_3d_compartments_and_types() -> None:
    cells = np.zeros((16, 16), dtype=np.int32)
    cells[2:10, 2:10] = 1
    cells[10:15, 10:15] = 2
    nuclei = np.zeros((16, 16), dtype=np.int32)
    nuclei[4:7, 4:7] = 1

    spots = [
        Spot(id=101, frame=0, y=5.0, x=5.0),    # nucleus of cell 1
        Emitter(frame=0, x=2.5, y=2.5, photons=100.0, background=1.0, sigma_x=1.0, sigma_y=1.0, uncertainty_xy=0.1, snr=10.0),  # cytoplasm of cell 1
        (11.0, 11.0),                           # cytoplasm of cell 2
        (9.0, 12.0),                            # 1 px outside cell 2
        (0.0, 15.0),                            # far extracellular
    ]
    assigned = single_cell.assign_spots_to_cells(
        spots, cells, nuclei_labels=nuclei, max_distance=1.5
    )
    assert len(assigned) == 5
    assert assigned[0]["cell_id"] == 1 and assigned[0]["nucleus_id"] == 1 and assigned[0]["compartment"] == "nucleus"
    assert assigned[1]["cell_id"] == 1 and assigned[1]["nucleus_id"] == 0 and assigned[1]["compartment"] == "cytoplasm"
    assert assigned[2]["cell_id"] == 2 and assigned[2]["compartment"] == "cytoplasm"
    assert assigned[3]["cell_id"] == 2 and assigned[3]["compartment"] == "cytoplasm"
    assert assigned[3]["distance"] == pytest.approx(1.0)
    assert assigned[4]["cell_id"] == 0 and assigned[4]["compartment"] == "extracellular"
    assert math.isinf(assigned[4]["distance"])

    # 3D ndarray spots
    cells3 = np.zeros((5, 8, 8), dtype=np.int32)
    cells3[1:4, 2:6, 2:6] = 7
    nuc3 = np.zeros((5, 8, 8), dtype=np.int32)
    nuc3[2, 3:5, 3:5] = 7
    pts3 = np.array([[2.0, 3.0, 4.0], [1.0, 2.0, 2.0], [0.0, 0.0, 0.0]], dtype=np.float64)
    res3 = single_cell.assign_spots_to_cells(pts3, cells3, nuclei_labels=nuc3, max_distance=0.0)
    assert [r["compartment"] for r in res3] == ["nucleus", "cytoplasm", "extracellular"]
    assert [r["cell_id"] for r in res3] == [7, 7, 0]

    assert single_cell.assign_spots_to_cells([], cells) == []


def test_by_label_icq_preserves_subpixel_integer_mean() -> None:
    x = np.full((1024, 1024), 32767, dtype=np.uint16)
    x.flat[:2] = [0, 65535]
    (row,) = single_cell.colocalize_by_label(x, x, np.ones_like(x))
    assert row["li_icq"] == 0.5
    assert row["pearson_r"] == pytest.approx(1.0)


@pytest.mark.parametrize("scale", [1e-200, 0.1, 1e200])
def test_by_label_float_colocalization_scale_invariance(scale: float) -> None:
    x = np.stack((scale * np.arange(3.0), np.full(3, 0.1)))
    labels = np.array([[3, 3, 3], [7, 7, 7]])
    varying, constant = single_cell.colocalize_by_label(x, x, labels)
    assert varying["li_icq"] == pytest.approx(1 / 6)
    assert varying["pearson_r"] == pytest.approx(1.0)
    assert constant["li_icq"] == constant["pearson_r"] == 0.0


def test_by_label_icq_excludes_repeated_float_means_in_ordered_runs() -> None:
    x = np.repeat([[0.0, 0.1, 0.2], [0.2, 0.1, 0.0]], 32768, axis=1)
    labels = np.broadcast_to([[1], [2]], x.shape)
    for row in single_cell.colocalize_by_label(x, x, labels):
        assert row["li_icq"] == pytest.approx(1 / 6)


def test_colocalize_by_label_matches_coloc2_and_handles_degenerate() -> None:
    rng = np.random.default_rng(123)
    labels = np.zeros((16, 16), dtype=np.int32)
    labels[1:7, 1:7] = 10   # correlated cell
    labels[1:7, 9:15] = 20  # anti-correlated cell
    labels[10:14, 2:6] = 30  # constant ch1 (zero variance)
    labels[12, 12] = 40     # single-pixel label

    ch1 = np.zeros((16, 16), dtype=np.float64)
    ch2 = np.zeros((16, 16), dtype=np.float64)

    patch1 = rng.uniform(10.0, 100.0, size=(6, 6))
    ch1[1:7, 1:7] = patch1
    ch2[1:7, 1:7] = 2.0 * patch1 + 5.0

    patch2 = rng.uniform(10.0, 100.0, size=(6, 6))
    ch1[1:7, 9:15] = patch2
    ch2[1:7, 9:15] = 150.0 - patch2

    ch1[10:14, 2:6] = 50.0
    ch2[10:14, 2:6] = rng.uniform(10.0, 50.0, size=(4, 4))
    ch1[12, 12] = 25.0
    ch2[12, 12] = 30.0

    rows = single_cell.colocalize_by_label(ch1, ch2, labels, threshold1=30.0, threshold2=40.0)
    assert [r["label"] for r in rows] == [10, 20, 30, 40]

    for row in rows:
        lbl_id = row["label"]
        mask = labels == lbl_id
        ref = colocalization.colocalize(ch1, ch2, mask=mask, threshold1=30.0, threshold2=40.0)
        assert row["n_pixels"] == int(np.count_nonzero(mask))
        assert row["pearson_r"] == pytest.approx(ref.pearson_r, abs=1e-12)
        assert row["manders_m1"] == pytest.approx(ref.manders_m1, abs=1e-12)
        assert row["manders_m2"] == pytest.approx(ref.manders_m2, abs=1e-12)
        assert row["manders_tM1"] == pytest.approx(ref.manders_tM1, abs=1e-12)
        assert row["manders_tM2"] == pytest.approx(ref.manders_tM2, abs=1e-12)
        assert row["li_icq"] == pytest.approx(ref.li_icq, abs=1e-12)

    assert rows[2]["pearson_r"] == 0.0
    assert rows[2]["li_icq"] == 0.0
    assert rows[3]["pearson_r"] == 0.0

    # Empty labels & ImagePlus support
    assert single_cell.colocalize_by_label(ch1, ch2, np.zeros_like(labels)) == []
    imp1 = api.from_numpy(ch1.astype(np.float32), title="c1")
    imp2 = api.from_numpy(ch2.astype(np.float32), title="c2")
    rows_imp = single_cell.colocalize_by_label(imp1, imp2, labels)
    assert len(rows_imp) == 4
    assert rows_imp[0]["pearson_r"] == pytest.approx(1.0, abs=1e-5)


# ---------------------------------------------------------------------------
# single_cell: object_colocalize & ripley_k_cross
# ---------------------------------------------------------------------------


def test_object_colocalize_2d_3d_and_permutations() -> None:
    la = np.zeros((30, 30), dtype=np.int32)
    lb = np.zeros((30, 30), dtype=np.int32)
    la[2:6, 2:6] = 1
    lb[3:7, 3:7] = 1  # overlap = 9, union = 16 + 16 - 9 = 23
    la[20:24, 20:24] = 2
    lb[20:24, 24:28] = 2  # touching/adjacent (dist = 4.0, no overlap)

    res = single_cell.object_colocalize(la, lb, max_distance=5.0, n_permutations=40, seed=42)
    assert res["n_objects_a"] == 2
    assert res["n_objects_b"] == 2
    assert res["fraction_a_overlapping"] == pytest.approx(0.5)
    assert res["fraction_a_colocalized"] == pytest.approx(1.0)
    assert res["mean_iou"] == pytest.approx(9.0 / 23.0)
    assert res["mean_dice"] == pytest.approx(18.0 / 32.0)
    assert 0.0 < res["p_value"] <= 1.0

    # Deterministic with same seed
    res2 = single_cell.object_colocalize(la, lb, max_distance=5.0, n_permutations=40, seed=42)
    assert res["p_value"] == res2["p_value"]

    # Empty labels
    empty = single_cell.object_colocalize(np.zeros((8, 8), dtype=np.int32), lb[:8, :8])
    assert empty["n_objects_a"] == 0
    assert empty["fraction_a_colocalized"] == 0.0
    assert empty["p_value"] is None


def test_ripley_k_cross_clustered_csr_and_empty() -> None:
    rng = np.random.default_rng(11)
    bounds = (0.0, 100.0, 0.0, 100.0)
    radii = np.array([0.0, 4.0, 8.0, 12.0])

    # Co-clustered A and B
    pts_a = rng.uniform(15.0, 85.0, size=(60, 2))
    pts_b_clust = pts_a + rng.normal(0.0, 1.0, size=(60, 2))
    k_clust, l_clust = single_cell.ripley_k_cross(pts_a, pts_b_clust, radii, bounds=bounds)
    assert k_clust[0] == 0.0
    assert np.all(l_clust[1:] > 2.0)

    # Independent uniform CSR A and B -> L_AB(r) - r near 0
    pts_b_csr = rng.uniform(0.0, 100.0, size=(200, 2))
    _, l_csr = single_cell.ripley_k_cross(pts_a, pts_b_csr, np.array([8.0, 12.0]), bounds=bounds)
    assert np.all(np.abs(l_csr) < 3.0)

    # Empty point set
    k_empty, l_empty = single_cell.ripley_k_cross(np.empty((0, 2)), pts_b_csr, radii, bounds=bounds)
    assert np.all(k_empty == 0.0)
    assert np.allclose(l_empty, -radii)


# ---------------------------------------------------------------------------
# single_cell: measure_objects & to_anndata (lazy pandas/anndata)
# ---------------------------------------------------------------------------


def test_measure_objects_2d_multichannel_shells_neighbors_bg_and_exports(monkeypatch: pytest.MonkeyPatch) -> None:
    labels = np.zeros((32, 32), dtype=np.int32)
    yy, xx = np.ogrid[:32, :32]
    # Disk 1 centered at (10, 10), radius 5
    disk1 = (yy - 10) ** 2 + (xx - 10) ** 2 <= 25
    # Rectangle 2 touching disk 1 on the right or adjacent at x=16..22
    labels[disk1] = 1
    labels[8:13, 16:23] = 2

    ch0 = np.full((32, 32), 10.0, dtype=np.float64)
    ch1 = np.full((32, 32), 5.0, dtype=np.float64)
    # Bright core in disk 1 -> radial shell 0 (inner) brighter than outer shell
    r_from_center = np.hypot(yy - 10, xx - 10)
    ch0[disk1] = 100.0 - 15.0 * r_from_center[disk1]
    ch1[labels == 2] = 50.0

    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.set_unit("um")
    imp = api.from_numpy(np.stack([ch0, ch1], axis=0)[None, None, ...].astype(np.float32), calibration=cal)

    rows = single_cell.measure_objects(
        imp,
        labels,
        channel_names=["DAPI", "GFP"],
        background_method="percentile",
        radial_shells=3,
        measure_neighbors=True,
    )
    assert len(rows) == 2
    r1, r2 = rows[0], rows[1]
    assert r1["label"] == 1
    assert r1["unit"] == cal.unit
    assert r1["area"] == pytest.approx(r1["area_px"] * 0.25)
    assert 0.7 < r1["circularity"] <= 1.0
    assert 0.8 <= r1["solidity"] <= 1.0
    assert r1["DAPI_shell_0_mean"] > r1["DAPI_shell_2_mean"]
    assert r1["neighbor_count"] == 1
    assert r1["neighbors"] == [2]
    assert r2["neighbors"] == [1]
    assert r1["nearest_neighbor_id"] == 2
    assert r1["nearest_neighbor_distance"] > 0.0

    # Rolling-ball background option runs cleanly
    rows_rb = single_cell.measure_objects(
        ch0, labels, background_method="rolling_ball", background_radius=12.0, measure_neighbors=False
    )
    assert len(rows_rb) == 2
    assert "neighbor_count" not in rows_rb[0]

    # Empty labels
    assert single_cell.measure_objects(ch0, np.zeros_like(labels)) == []

    # Missing-package ImportError checks (even if installed or absent)
    real_import = builtins.__import__

    def _block_pkg(blocked: str):
        def _imp(name, globals=None, locals=None, fromlist=(), level=0):
            if name == blocked or name.startswith(blocked + "."):
                raise ImportError(f"blocked {blocked}")
            return real_import(name, globals, locals, fromlist, level)

        return _imp

    with monkeypatch.context() as mp:
        mp.setitem(sys.modules, "anndata", None)
        mp.setattr(builtins, "__import__", _block_pkg("anndata"))
        with pytest.raises(ImportError, match="pip install anndata"):
            single_cell.to_anndata(rows)

    with monkeypatch.context() as mp:
        mp.setitem(sys.modules, "pandas", None)
        mp.setattr(builtins, "__import__", _block_pkg("pandas"))
        with pytest.raises(ImportError, match="pip install pandas"):
            single_cell.measure_objects(ch0, labels, as_dataframe=True)

    # Mocked pandas & anndata
    fake_pd = types.ModuleType("pandas")

    class _FakeDF:
        def __init__(self, data=None, index=None):
            self.data = data
            self.columns = list(data.keys()) if isinstance(data, dict) else (list(data[0].keys()) if data else [])
            self.index = list(index) if index is not None else []

        def __getitem__(self, key):
            return types.SimpleNamespace(tolist=lambda: list(self.data[key]))

    fake_pd.DataFrame = _FakeDF

    fake_ad = types.ModuleType("anndata")

    class _FakeAnnData:
        def __init__(self, X, obs=None, var=None):
            self.X = X
            self.obs = obs
            self.var = var
            self.shape = X.shape

    fake_ad.AnnData = _FakeAnnData

    with monkeypatch.context() as mp:
        mp.setitem(sys.modules, "pandas", fake_pd)
        mp.setitem(sys.modules, "anndata", fake_ad)
        df = single_cell.measure_objects(ch0, labels, as_dataframe=True)
        assert isinstance(df, _FakeDF)
        adata = single_cell.measure_objects(ch0, labels, as_anndata=True)
        assert isinstance(adata, _FakeAnnData)
        assert adata.X.shape[0] == 2
        assert adata.X.shape[1] >= 10


def test_measure_objects_3d() -> None:
    lbl3 = np.zeros((8, 12, 12), dtype=np.int32)
    lbl3[2:6, 3:7, 3:7] = 1
    img3 = np.full((8, 12, 12), 20.0, dtype=np.float64)
    img3[3:5, 4:6, 4:6] = 80.0
    rows = single_cell.measure_objects(img3, lbl3, spacing=(2.0, 1.0, 1.0), radial_shells=2)
    assert len(rows) == 1
    r = rows[0]
    assert r["voxel_count"] == 64
    assert r["volume"] == pytest.approx(128.0)
    assert r["sphericity"] > 0.0
    assert r["ch0_shell_0_mean"] > r["ch0_shell_1_mean"]


# ---------------------------------------------------------------------------
# assay_qc: plate parser, SuperPlots, Z', SSMD, stats, 4PL
# ---------------------------------------------------------------------------


def test_parse_plate_metadata_patterns_and_well_map() -> None:
    names = [
        "Plate01_A01_s1_ch1.tif",
        "/data/plate_B/r02c12f03p01-ch2sk1fk1fl1.tiff",
        "exp_H12_fld4_GFP.ome.tif",
    ]
    wmap = {
        "A1": {"condition": "DMSO", "dose": 0.0},
        "B12": {"condition": "DrugX", "dose": 10.0},
    }
    parsed = assay_qc.parse_plate_metadata(names, well_map=wmap)
    assert parsed[0]["plate"] == "01"
    assert parsed[0]["well"] == "A01"
    assert parsed[0]["row"] == "A" and parsed[0]["col"] == 1
    assert parsed[0]["field"] == 1 and parsed[0]["channel"] == 1
    assert parsed[0]["condition"] == "DMSO"

    assert parsed[1]["well"] == "B12"
    assert parsed[1]["row"] == "B" and parsed[1]["col"] == 12
    assert parsed[1]["field"] == 3
    assert parsed[1]["condition"] == "DrugX"

    assert parsed[2]["well"] == "H12"
    assert parsed[2]["field"] == 4
    assert parsed[2]["channel"] == "GFP"

    # Custom regex pattern
    custom = assay_qc.parse_plate_metadata(
        ["ctrl_C04_rep2.tif"],
        pattern=r"(?P<condition>[a-z]+)_(?P<well>[A-H]\d{2})_rep(?P<replicate>\d+)",
    )
    assert custom[0]["condition"] == "ctrl"
    assert custom[0]["well"] == "C04"
    assert custom[0]["replicate"] == "2"


def test_summarize_replicates_superplots_math() -> None:
    # Unbalanced cell counts per replicate: rep1 has 100 cells at ~10, rep2 has 2 cells at ~20.
    # SuperPlots mean_of_means MUST be 15.0 (average of replicate means), NOT ~10.2!
    rows = [{"condition": "ctrl", "replicate": "R1", "intensity": 10.0} for _ in range(100)]
    rows += [{"condition": "ctrl", "replicate": "R2", "intensity": 20.0} for _ in range(2)]
    rows += [{"condition": "drug", "replicate": "R1", "intensity": 30.0} for _ in range(5)]
    rows += [{"condition": "drug", "replicate": "R2", "intensity": 40.0} for _ in range(5)]

    sup = assay_qc.summarize_replicates(rows, value_col="intensity")
    ctrl = sup["conditions"]["ctrl"]
    assert ctrl["n_replicates"] == 2
    assert ctrl["n_cells_total"] == 102
    assert ctrl["mean_of_means"] == pytest.approx(15.0)
    assert ctrl["sd_replicates"] == pytest.approx(math.sqrt(50.0))
    assert ctrl["sem_replicates"] == pytest.approx(5.0)
    assert ctrl["pooled_mean"] < 11.0


def test_z_prime_factor_and_ssmd_classic_robust_and_degenerate() -> None:
    pos = [100.0, 102.0, 98.0, 101.0, 99.0]
    neg = [10.0, 11.0, 9.0, 10.5, 9.5]
    zp = assay_qc.z_prime_factor(pos, neg)
    assert 0.85 < zp < 1.0
    zp_rob = assay_qc.z_prime_factor([*pos, 500.0], neg, robust=True)
    assert 0.80 < zp_rob < 1.0

    s_val = assay_qc.ssmd(pos, neg)
    assert s_val > 30.0
    assert assay_qc.ssmd(pos, neg, robust=True) > 20.0

    # Zero separation -> -inf for Z', 0.0 for identical SSMD
    same = [5.0, 6.0, 7.0]
    assert assay_qc.z_prime_factor(same, same) == -math.inf
    assert assay_qc.z_prime_factor([5.0, 5.0], [5.0, 5.0]) == -math.inf
    assert assay_qc.ssmd(same, same) == 0.0
    assert assay_qc.ssmd([10.0, 10.0], [5.0, 5.0]) == math.inf

    with pytest.raises(ValueError, match="at least one finite"):
        assay_qc.z_prime_factor([math.nan], [1.0, 2.0])


def test_compare_conditions_welch_mwu_cliffs_delta_and_bh_fdr() -> None:
    rows = []
    for cond, vals in [
        ("DMSO", [10.0, 11.0, 9.0, 10.5, 9.5, 10.2]),
        ("DoseLow", [10.2, 11.1, 9.3, 10.4, 9.8, 10.1]),
        ("DoseHigh", [20.0, 21.0, 19.5, 20.5, 20.2, 19.8]),
    ]:
        for idx, v in enumerate(vals):
            rows.append({"condition": cond, "replicate": f"R{idx}", "val": v})

    res_welch = assay_qc.compare_conditions(
        rows, value_col="val", control="DMSO", method="welch", correction="bh"
    )
    assert len(res_welch) == 2
    by_cond = {r["condition_b"]: r for r in res_welch}
    assert by_cond["DoseHigh"]["p_value"] < 1e-6
    assert by_cond["DoseHigh"]["p_adj"] < 1e-6
    assert by_cond["DoseHigh"]["cliffs_delta"] == pytest.approx(1.0)
    assert by_cond["DoseLow"]["p_value"] > 0.5
    assert by_cond["DoseLow"]["p_adj"] >= by_cond["DoseLow"]["p_value"]

    # Check Welch t-test CDF calibration: t=2.22813885 at df=10 => p ~ 0.05
    p_calib = assay_qc._regularized_incomplete_beta(5.0, 0.5, 10.0 / (10.0 + 2.22813885 ** 2))
    assert p_calib == pytest.approx(0.05, abs=1e-6)

    # Mann-Whitney U + hierarchical replicate_col
    res_mwu = assay_qc.compare_conditions(
        rows, value_col="val", control="DMSO", replicate_col="replicate", method="mannwhitney"
    )
    by_mwu = {r["condition_b"]: r for r in res_mwu}
    assert by_mwu["DoseHigh"]["p_value"] < 0.01
    assert by_mwu["DoseHigh"]["cliffs_delta"] == pytest.approx(1.0)


def test_fit_dose_response_4pl_recovery_and_stderr() -> None:
    doses = np.array([0.0, 0.01, 0.1, 1.0, 10.0, 100.0, 1000.0])
    # Inhibition curve (hill > 0)
    true_b, true_t, true_ec50, true_h = 10.0, 100.0, 5.0, 1.4
    clean = true_b + (true_t - true_b) / (1.0 + (doses / true_ec50) ** true_h)
    fit = assay_qc.fit_dose_response_4pl(doses, clean)
    assert fit["bottom"] == pytest.approx(true_b, rel=1e-4)
    assert fit["top"] == pytest.approx(true_t, rel=1e-4)
    assert fit["ec50"] == pytest.approx(true_ec50, rel=1e-4)
    assert fit["hill"] == pytest.approx(true_h, rel=1e-4)
    assert fit["r_squared"] == pytest.approx(1.0, abs=1e-10)
    assert set(fit["param_stderr"]) == {"bottom", "top", "ec50", "hill"}
    assert all(v >= 0.0 and math.isfinite(v) for v in fit["param_stderr"].values())

    # Noisy activation curve (hill < 0)
    rng = np.random.default_rng(7)
    act_doses = np.array([0.001, 0.01, 0.1, 1.0, 10.0, 100.0, 1000.0])
    act_y = 5.0 + (95.0 - 5.0) / (1.0 + (act_doses / 2.5) ** (-1.2)) + rng.normal(0.0, 1.0, size=7)
    fit_act = assay_qc.fit_dose_response_4pl(act_doses, act_y)
    assert fit_act["ec50"] == pytest.approx(2.5, rel=0.25)
    assert fit_act["hill"] < 0.0
    assert fit_act["r_squared"] > 0.99
    assert fit_act["param_stderr"]["ec50"] > 0.0

    with pytest.raises(ValueError, match="at least 4"):
        assay_qc.fit_dose_response_4pl([1.0, 2.0, 3.0], [10.0, 20.0, 30.0])


# ---------------------------------------------------------------------------
# reporting: build_plate_heatmap_svg & export_qc_report(plate_values=...)
# ---------------------------------------------------------------------------


def test_build_plate_heatmap_svg_and_export_qc_report(tmp_path: pathlib.Path) -> None:
    wells = {
        "A01": 1.0,
        "A12": 50.0,
        "H01": 25.0,
        "H12": 100.0,
        "B02": float("nan"),
    }
    svg = reporting.build_plate_heatmap_svg(wells, title='Plate <QC> "96"')
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    well_rects = [el for el in root.iter() if el.attrib.get("class") == "plate-well"]
    assert len(well_rects) == 96
    text_blob = " ".join(el.text or "" for el in root.iter() if el.text)
    assert "Plate <QC>" in text_blob
    assert "max=100" in text_blob

    # Export HTML QC report with plate_values
    img = np.arange(64, dtype=np.uint8).reshape(8, 8)
    out_html = tmp_path / "plate_qc.html"
    reporting.export_qc_report(
        img,
        out_html,
        plate_values={"A01": 10.0, "P24": 90.0},
    )
    html_text = out_html.read_text(encoding="utf-8")
    assert "Plate Heatmap" in html_text
    assert 'data-well="P24"' in html_text

    with pytest.raises(ValueError, match="exceeds plate dimensions"):
        reporting.build_plate_heatmap_svg({"P24": 1.0}, rows=8, cols=12)


# ---------------------------------------------------------------------------
# Zero-Qt / Zero-SciPy isolation check
# ---------------------------------------------------------------------------


def test_zero_qt_and_zero_scipy_imports() -> None:
    probe = (
        "import sys\n"
        "from pyfiji.ext import single_cell, assay_qc, reporting\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.') or m == 'shiboken6']\n"
        "assert qt == [], f'Qt leaked: {qt}'\n"
        "assert 'scipy' not in sys.modules, 'scipy leaked'\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
