"""Pure-offline, zero-Qt degenerate-input & analytical suite for ``pyfiji.ext.assay_qc``."""
from __future__ import annotations

import math
import pathlib
import re
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import assay_qc

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


# ---------------------------------------------------------------- zero-Qt
def test_zero_qt_subprocess():
    code = (
        "import sys\n"
        "from pyfiji.ext import assay_qc\n"
        "assert assay_qc.parse_plate_metadata(['Plate1_A01_s1_ch1.tif'])[0]['well'] == 'A01'\n"
        "assert assay_qc.z_prime_factor([10.0, 11.0], [0.0, 1.0]) > 0.5\n"
        "bad = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.') "
        "or m == 'shiboken6' or m.startswith('shiboken6.') "
        "or m == 'pyfiji.ui' or m.startswith('pyfiji.ui.')]\n"
        "assert not bad, bad\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ------------------------------------------------------- parse_plate_metadata
def test_parse_plate_metadata_degenerate_and_invalid():
    assert assay_qc.parse_plate_metadata([]) == []

    plain = assay_qc.parse_plate_metadata(["plain.tif", "", pathlib.Path("sub/img.ome.tif")])
    assert len(plain) == 3
    for row in plain:
        assert row["well"] is None and row["plate"] is None and row["field"] is None

    for bad_rc in ("r00c01.tif", "r27c01.tif", "r01c00.tif"):
        with pytest.raises(ValueError):
            assay_qc.parse_plate_metadata([bad_rc])

    with pytest.raises(re.error):
        assay_qc.parse_plate_metadata(["A01.tif"], pattern="[unclosed")

    # Case-insensitive well_map normalization
    res = assay_qc.parse_plate_metadata(
        ["img_a1.tif"], well_map={" a01 ": {"condition": "DMSO"}}
    )
    assert res[0]["well"] == "A01" and res[0]["condition"] == "DMSO"


# ------------------------------------------------------- summarize_replicates
def test_summarize_replicates_degenerate_and_superplots_invariant():
    assert assay_qc.summarize_replicates([], value_col="v") == {
        "conditions": {},
        "replicates": [],
        "value_col": "v",
        "condition_col": "condition",
        "replicate_col": "replicate",
    }

    # All non-finite / None values yield empty summary without RuntimeWarning
    bad_rows = [
        {"condition": "A", "replicate": "R1", "v": None},
        {"condition": "A", "replicate": "R1", "v": float("nan")},
        {"condition": "A", "replicate": "R1", "v": float("inf")},
    ]
    assert assay_qc.summarize_replicates(bad_rows, value_col="v")["conditions"] == {}

    # Missing columns raise KeyError
    with pytest.raises(KeyError):
        assay_qc.summarize_replicates([{"condition": "A", "replicate": "R1"}], value_col="v")
    with pytest.raises(KeyError):
        assay_qc.summarize_replicates([{"replicate": "R1", "v": 1.0}], value_col="v")
    with pytest.raises(KeyError):
        assay_qc.summarize_replicates([{"condition": "A", "v": 1.0}], value_col="v")

    # Single cell in single replicate -> std=0, sd_replicates=0, sem_replicates=0
    single = assay_qc.summarize_replicates(
        [{"condition": "A", "replicate": "R1", "v": 5.0}], value_col="v"
    )
    assert single["replicates"][0]["std"] == 0.0
    assert single["conditions"]["A"]["sd_replicates"] == 0.0
    assert single["conditions"]["A"]["sem_replicates"] == 0.0

    # Analytical SuperPlots invariant: unbalanced replicate sizes (100 vs 1)
    unbalanced = [{"condition": "T", "replicate": "R1", "v": 10.0} for _ in range(100)]
    unbalanced.append({"condition": "T", "replicate": "R2", "v": 30.0})
    sup = assay_qc.summarize_replicates(unbalanced, value_col="v")["conditions"]["T"]
    assert sup["mean_of_means"] == pytest.approx(20.0)
    assert sup["sd_replicates"] == pytest.approx(math.sqrt(200.0))
    assert sup["sem_replicates"] == pytest.approx(10.0)


# --------------------------------------------------------- z_prime_factor / ssmd
@pytest.mark.parametrize(
    "bad",
    [[], [float("nan")], [float("inf"), float("-inf")]],
    ids=["empty", "nan", "inf"],
)
def test_z_prime_and_ssmd_reject_no_finite_values(bad):
    with pytest.raises(ValueError, match="at least one finite"):
        assay_qc.z_prime_factor(bad, [1.0, 2.0])
    with pytest.raises(ValueError, match="at least one finite"):
        assay_qc.z_prime_factor([1.0, 2.0], bad)
    with pytest.raises(ValueError, match="at least one finite"):
        assay_qc.ssmd(bad, [1.0, 2.0])
    with pytest.raises(ValueError, match="at least one finite"):
        assay_qc.ssmd([1.0, 2.0], bad)


@pytest.mark.parametrize("robust", [False, True])
def test_z_prime_and_ssmd_boundaries_and_huge_subnormal(robust):
    # 1-element distinct controls -> s=0, Z'=1.0, SSMD=+inf/-inf
    assert assay_qc.z_prime_factor([10.0], [0.0], robust=robust) == pytest.approx(1.0)
    assert assay_qc.ssmd([10.0], [0.0], robust=robust) == math.inf
    assert assay_qc.ssmd([0.0], [10.0], robust=robust) == -math.inf

    # Constant identical controls -> Z'=-inf, SSMD=0.0
    assert assay_qc.z_prime_factor([5.0, 5.0], [5.0, 5.0], robust=robust) == -math.inf
    assert assay_qc.ssmd([5.0, 5.0], [5.0, 5.0], robust=robust) == 0.0

    # Subnormal-adjacent and huge floats without overflow/underflow bugs
    zp_sub = assay_qc.z_prime_factor([1e-300, 2e-300], [-1e-300, -2e-300], robust=robust)
    assert math.isfinite(zp_sub) and zp_sub < 0.0
    ss_sub = assay_qc.ssmd([1e-300, 2e-300], [-1e-300, -2e-300], robust=robust)
    assert math.isfinite(ss_sub) and ss_sub > 0.0

    zp_huge = assay_qc.z_prime_factor([1e150, 1.01e150], [-1e150, -1.01e150], robust=robust)
    assert math.isfinite(zp_huge) and zp_huge > 0.9


def test_analytical_z_prime_and_ssmd_closed_form():
    pos = [9.0, 11.0]  # mean=10, sd=sqrt(2)
    neg = [-1.0, 1.0]  # mean=0, sd=sqrt(2)
    expected_zp = 1.0 - (3.0 * (math.sqrt(2.0) + math.sqrt(2.0))) / 10.0
    expected_ssmd = 10.0 / math.hypot(math.sqrt(2.0), math.sqrt(2.0))  # 10 / 2 = 5.0
    assert assay_qc.z_prime_factor(pos, neg) == pytest.approx(expected_zp, rel=1e-12)
    assert assay_qc.ssmd(pos, neg) == pytest.approx(expected_ssmd, rel=1e-12)


# --------------------------------------------------------- compare_conditions
def test_compare_conditions_degenerate_and_analytical():
    assert assay_qc.compare_conditions([], value_col="v") == []
    assert assay_qc.compare_conditions([{"condition": "A", "v": 1.0}], value_col="v") == []

    rows = [
        {"condition": "A", "v": 1.0},
        {"condition": "B", "v": 2.0},
    ]
    with pytest.raises(ValueError, match="control"):
        assay_qc.compare_conditions(rows, value_col="v", control="MISSING")
    with pytest.raises(ValueError, match="method"):
        assay_qc.compare_conditions(rows, value_col="v", method="anova")
    with pytest.raises(ValueError, match="correction"):
        assay_qc.compare_conditions(rows, value_col="v", correction="holm")

    # n=1 per group: Welch returns NaN p_value cleanly; MWU returns finite exact p=1.0
    w_one = assay_qc.compare_conditions(rows, value_col="v", method="welch")
    assert math.isnan(w_one[0]["p_value"]) and math.isnan(w_one[0]["p_adj"])
    m_one = assay_qc.compare_conditions(rows, value_col="v", method="mannwhitney")
    assert m_one[0]["p_value"] == pytest.approx(1.0)
    assert m_one[0]["cliffs_delta"] == pytest.approx(1.0)

    # Constant identical and constant distinct groups
    eq_rows = [{"condition": "A", "v": 5.0}] * 3 + [{"condition": "B", "v": 5.0}] * 3
    w_eq = assay_qc.compare_conditions(eq_rows, value_col="v", method="welch")
    assert w_eq[0]["statistic"] == 0.0 and w_eq[0]["p_value"] == 1.0
    m_eq = assay_qc.compare_conditions(eq_rows, value_col="v", method="mannwhitney")
    assert m_eq[0]["p_value"] == 1.0 and m_eq[0]["cliffs_delta"] == 0.0

    sep_rows = [{"condition": "A", "v": 1.0}] * 4 + [{"condition": "B", "v": 9.0}] * 4
    w_sep = assay_qc.compare_conditions(sep_rows, value_col="v", method="welch")
    assert math.isinf(w_sep[0]["statistic"]) and w_sep[0]["p_value"] == 0.0

    # Large-N Mann-Whitney with ties (triggers normal approximation + tie term)
    big_rows = [{"condition": "A", "v": float(i % 3)} for i in range(15)] + [
        {"condition": "B", "v": float(5 + (i % 3))} for i in range(15)
    ]
    m_big = assay_qc.compare_conditions(big_rows, value_col="v", method="mannwhitney")
    assert m_big[0]["p_value"] < 1e-4 and m_big[0]["cliffs_delta"] == pytest.approx(1.0)

    # BH-FDR monotonicity & Bonferroni exactness across 3 pairwise comparisons
    multi = (
        [{"condition": "C0", "v": v} for v in (1.0, 2.0, 3.0, 4.0)]
        + [{"condition": "C1", "v": v} for v in (1.2, 2.2, 3.1, 4.1)]
        + [{"condition": "C2", "v": v} for v in (50.0, 51.0, 52.0, 53.0)]
    )
    bh = assay_qc.compare_conditions(multi, value_col="v", control="C0", correction="bh")
    bonf = assay_qc.compare_conditions(multi, value_col="v", control="C0", correction="bonferroni")
    assert all(r["p_value"] <= r["p_adj"] <= 1.0 for r in bh)
    assert all(r["p_adj"] == pytest.approx(min(1.0, 2.0 * r["p_value"])) for r in bonf)


# ------------------------------------------------------- fit_dose_response_4pl
def test_fit_dose_response_4pl_degenerate_and_analytical():
    with pytest.raises(ValueError, match="does not match"):
        assay_qc.fit_dose_response_4pl([1.0, 2.0, 3.0, 4.0], [1.0, 2.0, 3.0])
    with pytest.raises(ValueError, match="at least 4"):
        assay_qc.fit_dose_response_4pl([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
    with pytest.raises(ValueError, match="finite"):
        assay_qc.fit_dose_response_4pl([1.0, 2.0, 3.0, float("nan")], [1.0, 2.0, 3.0, 4.0])
    with pytest.raises(ValueError, match="non-negative"):
        assay_qc.fit_dose_response_4pl([-1.0, 1.0, 2.0, 3.0], [1.0, 2.0, 3.0, 4.0])
    with pytest.raises(ValueError, match="positive doses"):
        assay_qc.fit_dose_response_4pl([0.0, 0.0, 0.0, 1.0], [1.0, 1.0, 1.0, 2.0])

    # Constant response
    c_fit = assay_qc.fit_dose_response_4pl([0.1, 1.0, 10.0, 100.0], [50.0, 50.0, 50.0, 50.0])
    assert c_fit["r_squared"] == pytest.approx(1.0)
    assert all(math.isfinite(c_fit[k]) for k in ("bottom", "top", "ec50", "hill"))

    # Duplicate positive doses [1, 1, 1, 1] -> log_pos span is 0, must remain finite
    dup_fit = assay_qc.fit_dose_response_4pl([1.0, 1.0, 1.0, 1.0], [10.0, 20.0, 30.0, 40.0])
    assert all(math.isfinite(dup_fit[k]) for k in ("bottom", "top", "ec50", "hill", "r_squared"))

    # Exact noiseless activation recovery (hill < 0) with 0.0 dose included
    doses = np.array([0.0, 1e-3, 1e-2, 0.1, 1.0, 10.0, 100.0, 1e3])
    b0, t0, ec50_0, h0 = 12.0, 92.0, 0.5, -1.6
    y_act = b0 + (t0 - b0) / (1.0 + (np.where(doses > 0, doses, 1e-30) / ec50_0) ** h0)
    y_act[0] = b0  # limit at dose=0 when hill < 0
    fit = assay_qc.fit_dose_response_4pl(doses, y_act)
    assert fit["bottom"] == pytest.approx(b0, rel=1e-4)
    assert fit["top"] == pytest.approx(t0, rel=1e-4)
    assert fit["ec50"] == pytest.approx(ec50_0, rel=1e-4)
    assert fit["hill"] == pytest.approx(h0, rel=1e-4)
    assert fit["r_squared"] == pytest.approx(1.0, abs=1e-10)
    assert np.allclose(fit["residuals"], 0.0, atol=1e-6)
