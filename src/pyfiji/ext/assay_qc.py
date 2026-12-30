"""NOT A TRANSCRIPTION — cleanroom Layer-B high-content plate metadata, SuperPlots replicate aggregation, assay QC, statistics, and 4PL dose-response fitting.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, pandas, or PySide6):
  * `parse_plate_metadata`: extracts plate, well (`A01`), row, column, field/site, and
    channel tokens from filenames/paths and merges optional `well_map` annotations.
  * `summarize_replicates`: hierarchical SuperPlots aggregation computing per-replicate
    statistics and condition-level summaries over biological replicate means.
  * `z_prime_factor`: classic and robust MAD-based $Z'$-factor assay quality metric.
  * `ssmd`: classic and robust Strictly Standardized Mean Difference (SSMD).
  * `compare_conditions`: Welch's t-test (pure-Python regularized incomplete beta CDF),
    Mann-Whitney U test, Cliff's delta effect size, and Benjamini-Hochberg FDR.
  * `fit_dose_response_4pl`: damped Levenberg-Marquardt 4-parameter logistic curve fitting
    with $R^2$, residuals, and Jacobian-derived `param_stderr`.
"""
from __future__ import annotations

import math
import os
import pathlib
import re
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

__all__ = [
    "compare_conditions",
    "fit_dose_response_4pl",
    "parse_plate_metadata",
    "ssmd",
    "summarize_replicates",
    "z_prime_factor",
]

_OPERA_RC_RE = re.compile(r"(?:^|[_\-/\\])r(?P<row>\d{2})c(?P<col>\d{2})(?:f(?P<field>\d+))?(?:p\d+)?(?:[_\-./\\]|$)", re.IGNORECASE)
_WELL_RE = re.compile(r"(?:^|[_\-/\\])(?P<row>[A-Pa-p])(?P<col>\d{1,2})(?=$|[_\-./\\])")
_FIELD_RE = re.compile(r"(?:^|[_\-/\\])(?:s|f|fld|site|field)[_-]?(?P<field>\d+)(?=$|[_\-./\\])", re.IGNORECASE)
_CHANNEL_NUM_RE = re.compile(r"(?:^|[_\-/\\])(?:ch|c|w)[_-]?(?P<channel>\d+)(?=$|[_\-./\\])", re.IGNORECASE)
_CHANNEL_NAME_RE = re.compile(r"(?:^|[_\-/\\])(?P<channel>DAPI|GFP|RFP|YFP|CFP|FITC|TRITC|Cy3|Cy5|TxRed)(?=$|[_\-./\\])", re.IGNORECASE)
_PLATE_RE = re.compile(r"(?:^|[_\-/\\])plate[_-]?(?P<plate>[A-Za-z0-9]+)(?=$|[_\-./\\])", re.IGNORECASE)


def _normalize_well_token(row_str: str, col_str: str) -> tuple[str, str, int, int, int]:
    """Normalize well identifiers into `(well_norm, row_letter, col_int, row_idx, col_idx)`."""
    if row_str.isdigit():
        r_num = int(row_str)
        if r_num < 1 or r_num > 26:
            raise ValueError(f"Row index out of range 1..26: {row_str!r}")
        row_letter = chr(ord("A") + r_num - 1)
    else:
        row_letter = row_str.strip().upper()
    col_int = int(col_str)
    if col_int < 1:
        raise ValueError(f"Column index must be >= 1: {col_str!r}")
    row_idx = ord(row_letter) - ord("A")
    col_idx = col_int - 1
    well_norm = f"{row_letter}{col_int:02d}"
    return well_norm, row_letter, col_int, row_idx, col_idx


def parse_plate_metadata(
    paths_or_names: Sequence[str | os.PathLike[str]],
    *,
    pattern: str | None = None,
    well_map: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Parse plate/well/field/channel metadata from filenames or paths.

    Parameters
    ----------
    paths_or_names:
        Sequence of filenames or filesystem paths.
    pattern:
        Optional custom regex with named groups (`well`, `row`, `col`, `plate`, `field`,
        `channel`, `condition`, etc.).
    well_map:
        Optional mapping from well ID (e.g. `"A01"` or `"A1"`) to metadata dict
        (e.g. `{"condition": "DMSO", "dose": 0.0}`).
    """
    compiled = re.compile(pattern) if pattern is not None else None
    norm_map: dict[str, Mapping[str, Any]] = {}
    if well_map is not None:
        for k, v in well_map.items():
            m = re.match(r"^\s*([A-Za-z]+)(\d+)\s*$", str(k))
            if m:
                w_norm, _, _, _, _ = _normalize_well_token(m.group(1), m.group(2))
                norm_map[w_norm] = v
            norm_map[str(k)] = v

    rows: list[dict[str, Any]] = []
    for raw_item in paths_or_names:
        raw_str = os.fspath(raw_item)
        p = pathlib.Path(raw_str)
        stem = p.stem
        if stem.endswith(".ome"):
            stem = stem[:-4]

        entry: dict[str, Any] = {
            "source": raw_str,
            "name": p.name,
            "plate": None,
            "well": None,
            "row": None,
            "col": None,
            "row_index": None,
            "col_index": None,
            "field": None,
            "channel": None,
        }

        if compiled is not None:
            m = compiled.search(raw_str) or compiled.search(p.name) or compiled.search(stem)
            if m:
                gd = m.groupdict()
                for key, val in gd.items():
                    if val is None:
                        continue
                    if key in ("col", "field"):
                        entry[key] = int(val) if str(val).isdigit() else val
                    else:
                        entry[key] = val
                if entry.get("well") and (entry.get("row") is None or entry.get("col") is None):
                    wm = re.match(r"^([A-Za-z]+)(\d+)$", str(entry["well"]))
                    if wm:
                        w_norm, r_l, c_i, r_idx, c_idx = _normalize_well_token(wm.group(1), wm.group(2))
                        entry["well"] = w_norm
                        entry["row"] = r_l
                        entry["col"] = c_i
                        entry["row_index"] = r_idx
                        entry["col_index"] = c_idx
                elif entry.get("row") is not None and entry.get("col") is not None:
                    w_norm, r_l, c_i, r_idx, c_idx = _normalize_well_token(str(entry["row"]), str(entry["col"]))
                    entry["well"] = w_norm
                    entry["row"] = r_l
                    entry["col"] = c_i
                    entry["row_index"] = r_idx
                    entry["col_index"] = c_idx
        else:
            # Check Opera/Phenix `r01c01f01` first, then standard `A01`.
            op = _OPERA_RC_RE.search(stem) or _OPERA_RC_RE.search(raw_str)
            if op:
                w_norm, r_l, c_i, r_idx, c_idx = _normalize_well_token(op.group("row"), op.group("col"))
                entry["well"] = w_norm
                entry["row"] = r_l
                entry["col"] = c_i
                entry["row_index"] = r_idx
                entry["col_index"] = c_idx
                if op.group("field") is not None:
                    entry["field"] = int(op.group("field"))
            else:
                wm = _WELL_RE.search(stem) or _WELL_RE.search(raw_str)
                if wm:
                    w_norm, r_l, c_i, r_idx, c_idx = _normalize_well_token(wm.group("row"), wm.group("col"))
                    entry["well"] = w_norm
                    entry["row"] = r_l
                    entry["col"] = c_i
                    entry["row_index"] = r_idx
                    entry["col_index"] = c_idx

            if entry["field"] is None:
                fm = _FIELD_RE.search(stem) or _FIELD_RE.search(raw_str)
                if fm:
                    entry["field"] = int(fm.group("field"))

            cm = _CHANNEL_NUM_RE.search(stem) or _CHANNEL_NAME_RE.search(stem)
            if cm:
                ch_val = cm.group("channel")
                entry["channel"] = int(ch_val) if ch_val.isdigit() else ch_val

            pm = _PLATE_RE.search(raw_str)
            if pm:
                entry["plate"] = pm.group("plate")

        well_key = entry.get("well")
        if well_key is not None and well_key in norm_map:
            for mk, mv in norm_map[well_key].items():
                entry[mk] = mv

        rows.append(entry)

    return rows


def summarize_replicates(
    rows: Sequence[Mapping[str, Any]],
    *,
    value_col: str,
    replicate_col: str = "replicate",
    condition_col: str = "condition",
) -> dict[str, Any]:
    """Hierarchical SuperPlots aggregation across biological replicates and conditions.

    Per-condition summary statistics (`mean_of_means`, `sd_replicates`, `sem_replicates`)
    are computed over the biological replicate means rather than pooled cell counts.
    """
    grouped: dict[tuple[str, str], list[float]] = {}
    condition_order: list[str] = []
    seen_cond: set[str] = set()
    rep_order: list[tuple[str, str]] = []
    seen_rep: set[tuple[str, str]] = set()

    for idx, row in enumerate(rows):
        if condition_col not in row:
            raise KeyError(f"Row {idx} missing condition_col {condition_col!r}")
        if replicate_col not in row:
            raise KeyError(f"Row {idx} missing replicate_col {replicate_col!r}")
        if value_col not in row:
            raise KeyError(f"Row {idx} missing value_col {value_col!r}")

        cond = str(row[condition_col])
        rep = str(row[replicate_col])
        raw_v = row[value_col]
        if raw_v is None:
            continue
        fval = float(raw_v)
        if not math.isfinite(fval):
            continue

        if cond not in seen_cond:
            seen_cond.add(cond)
            condition_order.append(cond)
        key = (cond, rep)
        if key not in seen_rep:
            seen_rep.add(key)
            rep_order.append(key)
            grouped[key] = []
        grouped[key].append(fval)

    rep_rows: list[dict[str, Any]] = []
    cond_to_rep_means: dict[str, list[float]] = {c: [] for c in condition_order}
    cond_to_all_vals: dict[str, list[float]] = {c: [] for c in condition_order}

    for cond, rep in rep_order:
        vals = np.asarray(grouped[(cond, rep)], dtype=np.float64)
        if vals.size == 0:
            continue
        r_mean = float(np.mean(vals))
        r_med = float(np.median(vals))
        r_std = float(np.std(vals, ddof=1)) if vals.size >= 2 else 0.0
        rep_rows.append(
            {
                "condition": cond,
                "replicate": rep,
                "n_cells": int(vals.size),
                "mean": r_mean,
                "median": r_med,
                "std": r_std,
            }
        )
        cond_to_rep_means[cond].append(r_mean)
        cond_to_all_vals[cond].extend(vals.tolist())

    conditions_summary: dict[str, dict[str, Any]] = {}
    for cond in condition_order:
        rep_means = np.asarray(cond_to_rep_means[cond], dtype=np.float64)
        all_vals = np.asarray(cond_to_all_vals[cond], dtype=np.float64)
        n_rep = int(rep_means.size)
        if n_rep == 0:
            continue
        mean_of_means = float(np.mean(rep_means))
        med_of_means = float(np.median(rep_means))
        sd_rep = float(np.std(rep_means, ddof=1)) if n_rep >= 2 else 0.0
        sem_rep = sd_rep / math.sqrt(float(n_rep))
        pooled_mean = float(np.mean(all_vals))
        pooled_sd = float(np.std(all_vals, ddof=1)) if all_vals.size >= 2 else 0.0
        conditions_summary[cond] = {
            "condition": cond,
            "n_replicates": n_rep,
            "n_cells_total": int(all_vals.size),
            "mean_of_means": mean_of_means,
            "median_of_means": med_of_means,
            "sd_replicates": sd_rep,
            "sem_replicates": sem_rep,
            "pooled_mean": pooled_mean,
            "pooled_sd": pooled_sd,
            "replicate_means": [float(v) for v in rep_means.tolist()],
        }

    return {
        "conditions": conditions_summary,
        "replicates": rep_rows,
        "value_col": value_col,
        "condition_col": condition_col,
        "replicate_col": replicate_col,
    }


def _finite_1d(values: Sequence[float] | np.ndarray, name: str) -> np.ndarray:
    arr = np.asarray(values, dtype=np.float64).ravel()
    fin = arr[np.isfinite(arr)]
    if fin.size == 0:
        raise ValueError(f"{name} must contain at least one finite value")
    return fin


def _mean_and_std_ddof1(arr: np.ndarray) -> tuple[float, float]:
    """Scale-safe mean and sample SD avoiding squaring underflow/overflow."""
    c = float(np.mean(arr))
    if arr.size < 2:
        return c, 0.0
    dev = arr - c
    scale = float(np.max(np.abs(dev)))
    if scale == 0.0:
        return c, 0.0
    scaled = dev / scale
    return c, scale * math.sqrt(float(np.sum(scaled * scaled)) / (arr.size - 1))


def z_prime_factor(
    positive_controls: Sequence[float] | np.ndarray,
    negative_controls: Sequence[float] | np.ndarray,
    *,
    robust: bool = False,
) -> float:
    """Compute Zhang's $Z'$-factor (or MAD-based robust $Z'$ when `robust=True`).

    Returns `-math.inf` cleanly when controls have zero separation (`mu_+ == mu_-`).
    """
    pos = _finite_1d(positive_controls, "positive_controls")
    neg = _finite_1d(negative_controls, "negative_controls")

    if robust:
        c_pos = float(np.median(pos))
        c_neg = float(np.median(neg))
        s_pos = 1.4826 * float(np.median(np.abs(pos - c_pos)))
        s_neg = 1.4826 * float(np.median(np.abs(neg - c_neg)))
    else:
        c_pos, s_pos = _mean_and_std_ddof1(pos)
        c_neg, s_neg = _mean_and_std_ddof1(neg)

    sep = abs(c_pos - c_neg)
    if sep == 0.0:
        return -math.inf
    return float(1.0 - (3.0 * (s_pos + s_neg)) / sep)


def ssmd(
    positive_controls: Sequence[float] | np.ndarray,
    negative_controls: Sequence[float] | np.ndarray,
    *,
    robust: bool = False,
) -> float:
    """Compute Strictly Standardized Mean Difference (SSMD) between controls."""
    pos = _finite_1d(positive_controls, "positive_controls")
    neg = _finite_1d(negative_controls, "negative_controls")

    if robust:
        c_pos = float(np.median(pos))
        c_neg = float(np.median(neg))
        s_pos = 1.4826 * float(np.median(np.abs(pos - c_pos)))
        s_neg = 1.4826 * float(np.median(np.abs(neg - c_neg)))
    else:
        c_pos, s_pos = _mean_and_std_ddof1(pos)
        c_neg, s_neg = _mean_and_std_ddof1(neg)

    diff = c_pos - c_neg
    denom = math.hypot(s_pos, s_neg)
    if denom == 0.0:
        if diff == 0.0:
            return 0.0
        return math.copysign(math.inf, diff)
    return float(diff / denom)


def _betacf(a: float, b: float, x: float) -> float:
    """Evaluate continued fraction for incomplete beta function (Lentz's method)."""
    max_iter = 200
    eps = 3.0e-14
    fpmin = 1.0e-300

    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d

    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function $I_x(a, b)$ in `[0.0, 1.0]`."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return max(0.0, min(1.0, bt * _betacf(a, b, x) / a))
    return max(0.0, min(1.0, 1.0 - bt * _betacf(b, a, 1.0 - x) / b))


def _welch_ttest(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """Two-sided Welch's t-test returning `(t_stat, df, p_value)` for `b` vs `a`."""
    na = int(a.size)
    nb = int(b.size)
    if na < 2 or nb < 2:
        return (math.nan, math.nan, math.nan)
    ma = float(np.mean(a))
    mb = float(np.mean(b))
    va = float(np.var(a, ddof=1))
    vb = float(np.var(b, ddof=1))
    se2_a = va / float(na)
    se2_b = vb / float(nb)
    se2 = se2_a + se2_b
    if se2 <= 0.0:
        if mb == ma:
            return (0.0, float(na + nb - 2), 1.0)
        return (math.copysign(math.inf, mb - ma), float(na + nb - 2), 0.0)
    t_stat = (mb - ma) / math.sqrt(se2)
    denom_df = (se2_a * se2_a) / float(na - 1) + (se2_b * se2_b) / float(nb - 1)
    df = (se2 * se2) / denom_df if denom_df > 0.0 else float(na + nb - 2)
    x = df / (df + t_stat * t_stat)
    p_val = _regularized_incomplete_beta(0.5 * df, 0.5, x)
    return (float(t_stat), float(df), float(max(0.0, min(1.0, p_val))))


def _mann_whitney_u(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """Two-sided Mann-Whitney U test returning `(U_b, p_value)`."""
    na = int(a.size)
    nb = int(b.size)
    if na == 0 or nb == 0:
        return (math.nan, math.nan)
    combined = np.concatenate((b, a))
    n_tot = na + nb
    order = np.argsort(combined, kind="mergesort")
    sorted_vals = combined[order]

    ranks = np.empty(n_tot, dtype=np.float64)
    tie_counts: list[int] = []
    i = 0
    while i < n_tot:
        j = i + 1
        while j < n_tot and sorted_vals[j] == sorted_vals[i]:
            j += 1
        avg_rank = 0.5 * ((i + 1) + j)
        ranks[i:j] = avg_rank
        cnt = j - i
        if cnt > 1:
            tie_counts.append(cnt)
        i = j

    inv_ranks = np.empty(n_tot, dtype=np.float64)
    inv_ranks[order] = ranks
    r_b = float(np.sum(inv_ranks[:nb]))
    u_b = r_b - 0.5 * nb * (nb + 1)
    u_a = float(na * nb) - u_b
    u_min = min(u_a, u_b)

    # Exact DP when small and tie-free.
    if not tie_counts and na + nb <= 20:
        max_u = na * nb
        # Exact partition DP over n_tot steps choosing nb items:
        ways = [[0] * (max_u + 1) for _ in range(nb + 1)]
        ways[0][0] = 1
        for k in range(1, n_tot + 1):
            for c in range(min(k, nb), 0, -1):
                prev_row = ways[c - 1]
                cur_row = ways[c]
                shift = k - c
                for u_val in range(max_u - shift + 1):
                    if prev_row[u_val]:
                        cur_row[u_val + shift] += prev_row[u_val]
        total_comb = math.comb(n_tot, nb)
        u_int = int(round(u_min))
        tail = sum(ways[nb][: u_int + 1])
        p_val = min(1.0, (2.0 * float(tail)) / float(total_comb))
        return (float(u_b), float(p_val))

    tie_term = sum(t * t * t - t for t in tie_counts)
    var_u = (na * nb / 12.0) * ((n_tot + 1.0) - tie_term / float(n_tot * (n_tot - 1)))
    if var_u <= 0.0:
        return (float(u_b), 1.0)
    mu_u = 0.5 * na * nb
    z = max(0.0, abs(u_b - mu_u) - 0.5) / math.sqrt(var_u)
    p_val = math.erfc(z / math.sqrt(2.0))
    return (float(u_b), float(max(0.0, min(1.0, p_val))))


def _cliffs_delta(a: np.ndarray, b: np.ndarray) -> float:
    """Compute Cliff's delta in `[-1, 1]` for `b` relative to `a` (`+1` => all `b > a`)."""
    if a.size == 0 or b.size == 0:
        return 0.0
    diff = b[:, None] - a[None, :]
    gt = int(np.count_nonzero(diff > 0.0))
    lt = int(np.count_nonzero(diff < 0.0))
    return float(gt - lt) / float(a.size * b.size)


def compare_conditions(
    rows: Sequence[Mapping[str, Any]],
    *,
    value_col: str,
    condition_col: str = "condition",
    control: str | None = None,
    replicate_col: str | None = None,
    method: str = "welch",
    correction: str | None = "bh",
) -> list[dict[str, Any]]:
    """Compare conditions statistically with Welch's t-test or Mann-Whitney U and FDR.

    When `replicate_col` is given, observations are first aggregated into replicate means
    (SuperPlots hierarchical inference) before hypothesis testing.
    """
    meth = str(method).strip().lower()
    if meth in ("mann_whitney", "mwu", "mann-whitney"):
        meth = "mannwhitney"
    if meth not in ("welch", "mannwhitney"):
        raise ValueError(f"method must be 'welch' or 'mannwhitney'; got {method!r}")

    corr = "none" if correction is None else str(correction).strip().lower()
    if corr not in ("bh", "bonferroni", "none"):
        raise ValueError(f"correction must be 'bh', 'bonferroni', or 'none'; got {correction!r}")

    if replicate_col is not None:
        rep_summary = summarize_replicates(
            rows,
            value_col=value_col,
            replicate_col=replicate_col,
            condition_col=condition_col,
        )
        cond_groups: dict[str, list[float]] = {
            cond: list(info["replicate_means"])
            for cond, info in rep_summary["conditions"].items()
        }
    else:
        cond_groups = {}
        for idx, row in enumerate(rows):
            if condition_col not in row:
                raise KeyError(f"Row {idx} missing condition_col {condition_col!r}")
            if value_col not in row:
                raise KeyError(f"Row {idx} missing value_col {value_col!r}")
            val = row[value_col]
            if val is None:
                continue
            fval = float(val)
            if not math.isfinite(fval):
                continue
            cond = str(row[condition_col])
            cond_groups.setdefault(cond, []).append(fval)

    cond_names = list(cond_groups.keys())
    if len(cond_names) < 2:
        return []

    pairs: list[tuple[str, str]] = []
    if control is not None:
        ctrl_name = str(control)
        if ctrl_name not in cond_groups:
            raise ValueError(f"control condition {control!r} not found in data: {cond_names}")
        for cond in cond_names:
            if cond != ctrl_name:
                pairs.append((ctrl_name, cond))
    else:
        for i in range(len(cond_names)):
            for j in range(i + 1, len(cond_names)):
                pairs.append((cond_names[i], cond_names[j]))

    results: list[dict[str, Any]] = []
    for cond_a, cond_b in pairs:
        arr_a = np.asarray(cond_groups[cond_a], dtype=np.float64)
        arr_b = np.asarray(cond_groups[cond_b], dtype=np.float64)
        mean_a = float(np.mean(arr_a))
        mean_b = float(np.mean(arr_b))
        delta = _cliffs_delta(arr_a, arr_b)

        if meth == "welch":
            stat, df, p_val = _welch_ttest(arr_a, arr_b)
        else:
            stat, p_val = _mann_whitney_u(arr_a, arr_b)
            df = math.nan

        results.append(
            {
                "condition_a": cond_a,
                "condition_b": cond_b,
                "n_a": int(arr_a.size),
                "n_b": int(arr_b.size),
                "mean_a": mean_a,
                "mean_b": mean_b,
                "mean_diff": mean_b - mean_a,
                "statistic": stat,
                "df": df,
                "p_value": p_val,
                "p_adj": p_val,
                "cliffs_delta": delta,
                "method": meth,
                "correction": corr,
            }
        )

    finite_indices = [i for i, r in enumerate(results) if math.isfinite(r["p_value"])]
    m = len(finite_indices)
    if m > 0 and corr == "bh":
        ordered = sorted(finite_indices, key=lambda idx: results[idx]["p_value"])
        adj_vals = [0.0] * m
        running_min = 1.0
        for rank_rev in range(m - 1, -1, -1):
            idx = ordered[rank_rev]
            raw_p = results[idx]["p_value"]
            q = min(1.0, (raw_p * float(m)) / float(rank_rev + 1))
            running_min = min(running_min, q)
            adj_vals[rank_rev] = running_min
        for k, idx in enumerate(ordered):
            results[idx]["p_adj"] = adj_vals[k]
    elif m > 0 and corr == "bonferroni":
        for idx in finite_indices:
            results[idx]["p_adj"] = min(1.0, results[idx]["p_value"] * float(m))

    return results


def _eval_4pl_and_jac_log_ec50(
    doses: np.ndarray,
    bottom: float,
    top: float,
    log_ec50: float,
    hill: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Evaluate 4PL model and Jacobian wrt `(bottom, top, log_ec50, hill)`."""
    n = int(doses.size)
    y_pred = np.empty(n, dtype=np.float64)
    jac = np.zeros((n, 4), dtype=np.float64)

    pos = doses > 0.0
    zero = ~pos

    if np.any(zero):
        if hill >= 0.0:
            y_pred[zero] = top
            jac[zero, 1] = 1.0
        else:
            y_pred[zero] = bottom
            jac[zero, 0] = 1.0

    if np.any(pos):
        log_d = np.log(doses[pos])
        delta_log = log_d - log_ec50
        u = np.clip(hill * delta_log, -60.0, 60.0)
        # g = 1 / (1 + exp(u))
        exp_u = np.exp(u)
        g = 1.0 / (1.0 + exp_u)
        one_minus_g = exp_u * g  # = 1 - g without cancellation
        span = top - bottom
        y_pred[pos] = bottom + span * g
        jac[pos, 0] = 1.0 - g
        jac[pos, 1] = g
        # dg / d(log_ec50) = hill * g * (1 - g)
        # dg / d(hill) = -delta_log * g * (1 - g)
        g_prod = g * one_minus_g
        jac[pos, 2] = span * hill * g_prod
        jac[pos, 3] = -span * delta_log * g_prod

    return y_pred, jac


def fit_dose_response_4pl(
    doses: Sequence[float] | np.ndarray,
    responses: Sequence[float] | np.ndarray,
) -> dict[str, Any]:
    """Fit a 4-parameter logistic (4PL) dose-response curve via damped Levenberg-Marquardt.

    Model: $y(x) = \\text{bottom} + \\frac{\\text{top} - \\text{bottom}}{1 + (x / \\text{EC}_{50})^{\\text{hill}}}$.
    """
    d_arr = np.asarray(doses, dtype=np.float64).ravel()
    y_arr = np.asarray(responses, dtype=np.float64).ravel()
    if d_arr.shape != y_arr.shape:
        raise ValueError(
            f"doses length ({d_arr.size}) does not match responses length ({y_arr.size})"
        )
    if d_arr.size < 4:
        raise ValueError(f"4PL regression requires at least 4 data points; got {d_arr.size}")
    if not (np.all(np.isfinite(d_arr)) and np.all(np.isfinite(y_arr))):
        raise ValueError("doses and responses must contain only finite values")
    if np.any(d_arr < 0.0):
        raise ValueError("doses must be non-negative")

    pos_doses = d_arr[d_arr > 0.0]
    if pos_doses.size < 2:
        raise ValueError("At least 2 strictly positive doses are required for 4PL fitting")

    y_min = float(np.min(y_arr))
    y_max = float(np.max(y_arr))
    log_pos = np.log(pos_doses)
    log_ec50_mid = 0.5 * (float(np.min(log_pos)) + float(np.max(log_pos)))

    order = np.argsort(d_arr)
    low_y = float(np.mean(y_arr[order[: max(1, d_arr.size // 4)]]))
    high_y = float(np.mean(y_arr[order[-max(1, d_arr.size // 4) :]]))
    hill_sign = 1.0 if low_y >= high_y else -1.0

    best_ssr = math.inf
    best_params = np.array([y_min, y_max, log_ec50_mid, hill_sign], dtype=np.float64)

    for hill_mag in (0.7, 1.5, 3.0):
        params = np.array([y_min, y_max, log_ec50_mid, hill_sign * hill_mag], dtype=np.float64)
        lam = 1e-3
        y_pred, jac = _eval_4pl_and_jac_log_ec50(d_arr, *params)
        res = y_pred - y_arr
        ssr = float(np.dot(res, res))

        for _ in range(150):
            jtj = jac.T @ jac
            jtr = jac.T @ res
            diag = np.maximum(np.diag(jtj), 1e-6)
            step_accepted = False
            for _ in range(12):
                a_mat = jtj + lam * np.diag(diag)
                try:
                    delta = -np.linalg.solve(a_mat, jtr)
                except np.linalg.LinAlgError:
                    lam *= 10.0
                    continue
                cand = params + delta
                # Keep log_ec50 and hill within numerically stable bounds.
                cand[2] = max(float(np.min(log_pos)) - 15.0, min(float(np.max(log_pos)) + 15.0, float(cand[2])))
                cand[3] = max(-30.0, min(30.0, float(cand[3])))
                if abs(cand[3]) < 1e-4:
                    cand[3] = math.copysign(1e-4, hill_sign)
                c_pred, c_jac = _eval_4pl_and_jac_log_ec50(d_arr, *cand)
                c_res = c_pred - y_arr
                c_ssr = float(np.dot(c_res, c_res))
                if c_ssr < ssr:
                    rel_impr = (ssr - c_ssr) / max(1.0, ssr)
                    params = cand
                    y_pred, jac, res, ssr = c_pred, c_jac, c_res, c_ssr
                    lam = max(1e-9, lam * 0.3)
                    step_accepted = True
                    if rel_impr < 1e-12 and float(np.linalg.norm(delta)) < 1e-10:
                        break
                    break
                lam = min(1e12, lam * 5.0)
            if not step_accepted and lam >= 1e10:
                break
            if step_accepted and float(np.linalg.norm(delta)) < 1e-10:
                break

        if ssr < best_ssr:
            best_ssr = ssr
            best_params = params.copy()

    bottom_f = float(best_params[0])
    top_f = float(best_params[1])
    log_ec50_f = float(best_params[2])
    ec50_f = float(math.exp(log_ec50_f))
    hill_f = float(best_params[3])

    y_hat, jac_log = _eval_4pl_and_jac_log_ec50(d_arr, bottom_f, top_f, log_ec50_f, hill_f)
    residuals = y_arr - y_hat
    ss_res = float(np.dot(residuals, residuals))
    y_centered = y_arr - float(np.mean(y_arr))
    ss_tot = float(np.dot(y_centered, y_centered))
    r_squared = float(1.0 - ss_res / ss_tot) if ss_tot > 0.0 else (1.0 if ss_res <= 1e-15 else 0.0)

    # Convert Jacobian column 2 from d/d(log_ec50) to d/d(ec50) = (1 / ec50) * d/d(log_ec50).
    jac_ec50 = jac_log.copy()
    jac_ec50[:, 2] = jac_log[:, 2] / max(ec50_f, 1e-300)
    dof = max(1, int(d_arr.size) - 4)
    s2 = ss_res / float(dof)
    try:
        cov = s2 * np.linalg.pinv(jac_ec50.T @ jac_ec50, rcond=1e-12)
        diag_cov = np.maximum(np.diag(cov), 0.0)
        stderr_arr = np.sqrt(diag_cov)
    except np.linalg.LinAlgError:
        stderr_arr = np.full(4, math.nan, dtype=np.float64)

    return {
        "bottom": bottom_f,
        "top": top_f,
        "ec50": ec50_f,
        "hill": hill_f,
        "r_squared": r_squared,
        "residuals": residuals,
        "param_stderr": {
            "bottom": float(stderr_arr[0]),
            "top": float(stderr_arr[1]),
            "ec50": float(stderr_arr[2]),
            "hill": float(stderr_arr[3]),
        },
    }
