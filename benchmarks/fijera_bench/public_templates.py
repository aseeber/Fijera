"""fijera-bench: the 20 public-derived templates (10 Family A + 10 Family B).

"Public-derived" is the honest word for what these are: each one is *anchored* to a macro
that is already committed in `benchmarks/macro_corpus.py`, so a model that has read this
repository has seen something adjacent. Nothing is copied. The natural-language spec is
written fresh, the input filenames are new, the required metric keys are new, and the
image generators are re-parameterised per seed. `corpus_macro_id` records the anchor so
`runner.py --mode retrieval` can resubmit the committed macro verbatim and measure
exactly how much of the score mere retrieval buys.

Every target is recomputed from the array the generator just wrote. No target value
appears in any prompt.

`PUBLIC_STRESSOR_MUTANTS` maps a Family A template to one deliberately broken copy of its
reference macro: a required processing step is dropped, so the program still runs and
still prints every metric, but its numbers are wrong on every seed. The grader must fail
every one of them; `runner.py --mode stressors` goes red if any passes.
"""
from __future__ import annotations

import pathlib

import numpy as np

from .template_types import (
    SEEDS,
    Template,
    blob_u8,
    disc_image,
    disc_layout,
    rng_for,
    synth_blobs,
    tile_means,
    u8,
    write8,
    write_tif,
)

# ===================================================================== Family A (NL -> .ijm)

# --- A1: nuclei counting -------------------------------------------------------------

def _ap01_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([112, 128, 144]))
    n = int(rng.integers(4, 8))
    radii = [int(x) for x in rng.integers(7, 13, n)]
    values = [int(x) for x in rng.integers(170, 246, n)]
    img, areas = disc_image(size, disc_layout(rng, size, radii), values)
    write8(d / "nuclei.tif", img)
    total = float(sum(areas))
    return {"count": float(n), "total_area": total, "mean_area": total / n}


_AP01_REF = r'''
setBatchMode(true);
open("{WORKDIR}/nuclei.tif");
setThreshold(128, 255);
run("Set Measurements...", "area redirect=None decimal=4");
run("Analyze Particles...", "size=5-Infinity pixel display clear");
tot = 0;
for (i = 0; i < nResults; i++) tot += getResult("Area", i);
avg = 0;
if (nResults > 0) avg = tot / nResults;
print("METRIC count=" + nResults);
print("METRIC total_area=" + d2s(tot, 4));
print("METRIC mean_area=" + d2s(avg, 5));
close();
'''


def _ap01_coupled(m: dict) -> tuple[bool, str]:
    n, tot, avg = float(m["count"]), float(m["total_area"]), float(m["mean_area"])
    if n <= 0:
        return False, "count must be positive"
    return abs(n * avg - tot) <= 0.05, f"count*mean_area={n * avg:.4f} != total_area={tot:.4f}"


# --- A2: multi-channel ratio ---------------------------------------------------------

def _ap02_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([96, 128, 160]))
    donor = blob_u8(seed + 11, int(rng.integers(8, 18)), size)
    factor = float(rng.uniform(0.45, 1.65))
    acceptor = u8(donor.astype(np.float64) * factor)
    write8(d / "donor.tif", donor)
    write8(d / "acceptor.tif", acceptor)
    dm, am = float(donor.mean()), float(acceptor.mean())
    return {"donor_mean": dm, "acceptor_mean": am, "ratio": am / dm}


_AP02_REF = r'''
setBatchMode(true);
open("{WORKDIR}/donor.tif");
getStatistics(da, dmean, dmin, dmax, dsd);
close();
open("{WORKDIR}/acceptor.tif");
getStatistics(aa, amean, amin, amax, asd);
close();
print("METRIC donor_mean=" + d2s(dmean, 6));
print("METRIC acceptor_mean=" + d2s(amean, 6));
print("METRIC ratio=" + d2s(amean / dmean, 6));
'''


def _ap02_coupled(m: dict) -> tuple[bool, str]:
    d, a, r = float(m["donor_mean"]), float(m["acceptor_mean"]), float(m["ratio"])
    if d <= 0:
        return False, "donor_mean must be positive"
    return abs(a / d - r) <= 1e-3, f"acceptor/donor={a / d:.6f} != ratio={r:.6f}"


# --- A3: z-stack projection and focus ------------------------------------------------

def _ap03_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    nz = int(rng.integers(5, 10))
    size = int(rng.choice([80, 96, 112]))
    focus = int(rng.integers(0, nz))
    base = synth_blobs(seed=seed + 100, n=int(rng.integers(8, 15)), size=size, noise=0.0)
    slices = [u8(base * (0.3 + 0.7 * float(np.exp(-((i - focus) ** 2) / 2.0)))) for i in range(nz)]
    stack = np.stack(slices)
    write_tif(d / "zstack.tif", stack)
    stds = [float(s.astype(np.float64).std(ddof=1)) for s in slices]
    return {
        "n_slices": float(nz),
        "focus_slice": float(int(np.argmax(stds)) + 1),
        "max_proj_mean": float(stack.max(axis=0).astype(np.float64).mean()),
    }


_AP03_REF = r'''
setBatchMode(true);
open("{WORKDIR}/zstack.tif");
n = nSlices;
best = 1;
bestsd = -1;
for (s = 1; s <= n; s++) {
    setSlice(s);
    getStatistics(ar, mn, mi, ma, sd);
    if (sd > bestsd) { bestsd = sd; best = s; }
}
print("METRIC n_slices=" + n);
print("METRIC focus_slice=" + best);
run("Z Project...", "projection=[Max Intensity]");
getStatistics(ar2, mn2, mi2, ma2, sd2);
print("METRIC max_proj_mean=" + d2s(mn2, 6));
close();
close();
'''


# --- A4: regional tiling QC ----------------------------------------------------------

def _ap04_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([96, 128, 160]))  # all multiples of the 32 px tile edge
    img = blob_u8(seed + 7, int(rng.integers(10, 22)), size, gradient=float(rng.uniform(0.0, 45.0)))
    write8(d / "field.tif", img)
    tm = tile_means(img, size // 32)
    return {
        "n_tiles": float(tm.size),
        "tile_mean_max": float(tm.max()),
        "tile_mean_min": float(tm.min()),
        "tile_mean_avg": float(tm.mean()),
    }


_AP04_REF = r'''
setBatchMode(true);
open("{WORKDIR}/field.tif");
getDimensions(w, h, c, z, t);
gx = w / 32;
gy = h / 32;
hi = -1; lo = 1e12; sum = 0; k = 0;
for (ty = 0; ty < gy; ty++) {
    for (tx = 0; tx < gx; tx++) {
        makeRectangle(tx * 32, ty * 32, 32, 32);
        getStatistics(ar, mn, mi, ma, sd);
        if (mn > hi) hi = mn;
        if (mn < lo) lo = mn;
        sum += mn;
        k++;
    }
}
run("Select None");
print("METRIC n_tiles=" + k);
print("METRIC tile_mean_max=" + d2s(hi, 6));
print("METRIC tile_mean_min=" + d2s(lo, 6));
print("METRIC tile_mean_avg=" + d2s(sum / k, 6));
close();
'''


# --- A5: batch folder QC -------------------------------------------------------------

def _ap05_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    m = int(rng.integers(4, 9))
    sub = d / "plate"
    sub.mkdir(parents=True, exist_ok=True)
    means = []
    for i in range(m):
        img = blob_u8(seed + 200 + i, int(rng.integers(3, 17)), 64)
        write8(sub / f"well_{i + 1:02d}.tif", img)
        means.append(float(img.mean()))
    return {
        "n_files": float(m),
        "n_pass": float(sum(1 for x in means if x >= 20.0)),
        "global_mean": float(np.mean(means)),
    }


_AP05_REF = r'''
setBatchMode(true);
list = getFileList("{WORKDIR}/plate/");
n = 0; npass = 0; tot = 0;
for (i = 0; i < list.length; i++) {
    if (endsWith(list[i], ".tif")) {
        open("{WORKDIR}/plate/" + list[i]);
        getStatistics(ar, mn, mi, ma, sd);
        tot += mn;
        n++;
        if (mn >= 20.0) npass++;
        close();
    }
}
print("METRIC n_files=" + n);
print("METRIC n_pass=" + npass);
print("METRIC global_mean=" + d2s(tot / n, 6));
'''


# --- A6: spatial calibration ---------------------------------------------------------

def _ap06_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([112, 128, 144]))
    n = int(rng.integers(3, 7))
    radii = [int(x) for x in rng.integers(6, 14, n)]
    values = [int(x) for x in rng.integers(180, 246, n)]
    img, areas = disc_image(size, disc_layout(rng, size, radii), values)
    write8(d / "calibrated.tif", img)
    um2 = [a * 0.25 for a in areas]
    diam = [2.0 * float(np.sqrt(a / np.pi)) for a in um2]
    return {
        "n_objects": float(n),
        "total_area_um2": float(sum(um2)),
        "mean_diameter_um": float(np.mean(diam)),
    }


_AP06_REF = r'''
setBatchMode(true);
open("{WORKDIR}/calibrated.tif");
run("Set Scale...", "distance=1 known=0.5 unit=um");
setThreshold(128, 255);
run("Set Measurements...", "area redirect=None decimal=5");
run("Analyze Particles...", "size=5-Infinity display clear");
tot = 0; dsum = 0;
for (i = 0; i < nResults; i++) {
    a = getResult("Area", i);
    tot += a;
    dsum += 2 * sqrt(a / PI);
}
print("METRIC n_objects=" + nResults);
print("METRIC total_area_um2=" + d2s(tot, 5));
print("METRIC mean_diameter_um=" + d2s(dsum / nResults, 6));
close();
'''


# --- A7: morphology / size filtering -------------------------------------------------

def _ap07_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([112, 128, 144]))
    n_large = int(rng.integers(3, 7))
    n_small = int(rng.integers(3, 9))
    radii = [int(x) for x in rng.integers(8, 13, n_large)] + [int(x) for x in rng.integers(2, 4, n_small)]
    values = [int(x) for x in rng.integers(200, 241, n_large + n_small)]
    img, _areas = disc_image(size, disc_layout(rng, size, radii), values)
    write8(d / "specks.tif", img)
    return {
        "objects_all": float(n_large + n_small),
        "objects_large": float(n_large),
        "specks_removed": float(n_small),
    }


_AP07_REF = r'''
setBatchMode(true);
open("{WORKDIR}/specks.tif");
setThreshold(128, 255);
run("Set Measurements...", "area redirect=None decimal=4");
run("Analyze Particles...", "size=0-Infinity pixel display clear");
all = nResults;
setThreshold(128, 255);
run("Analyze Particles...", "size=40-Infinity pixel display clear");
big = nResults;
print("METRIC objects_all=" + all);
print("METRIC objects_large=" + big);
print("METRIC specks_removed=" + (all - big));
close();
'''


def _ap07_coupled(m: dict) -> tuple[bool, str]:
    a, b, s = float(m["objects_all"]), float(m["objects_large"]), float(m["specks_removed"])
    return abs(a - b - s) < 1e-6, f"objects_all - objects_large = {a - b:g} != specks_removed = {s:g}"


# --- A8: macro-language array idioms -------------------------------------------------

def _ap08_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    n = int(rng.integers(3, 9)) * 2 + 1  # odd, so "the middle value" is unambiguous
    vals = np.round(rng.uniform(0.5, 50.0, n), 2)
    (d / "measurements.csv").write_text(",".join(f"{v:.2f}" for v in vals) + "\n", encoding="utf-8")
    mean = float(vals.mean())
    return {
        "n": float(n),
        "mean": mean,
        "median": float(np.sort(vals)[n // 2]),
        "max": float(vals.max()),
        "above_mean": float(int((vals > mean).sum())),
    }


_AP08_REF = r'''
s = File.openAsString("{WORKDIR}/measurements.csv");
s = replace(s, "\n", "");
s = replace(s, "\r", "");
parts = split(s, ",");
v = newArray(parts.length);
for (i = 0; i < parts.length; i++) v[i] = parseFloat(parts[i]);
Array.sort(v);
Array.getStatistics(v, vmin, vmax, vmean, vsd);
above = 0;
for (i = 0; i < v.length; i++) if (v[i] > vmean) above++;
print("METRIC n=" + v.length);
print("METRIC mean=" + d2s(vmean, 6));
print("METRIC median=" + d2s(v[floor(v.length / 2)], 6));
print("METRIC max=" + d2s(vmax, 6));
print("METRIC above_mean=" + above);
'''


# --- A9: periodic (frequency-domain) stripe artifact ---------------------------------

def _ap09_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([96, 128, 160]))
    period = int(rng.choice([8, 16]))
    amp = int(rng.integers(20, 61))
    base = int(rng.integers(40, 81))
    y = np.arange(size)[:, None]
    high = ((y // (period // 2)) % 2) == 0
    img = np.broadcast_to(np.where(high, base + amp, base), (size, size)).astype(np.uint8)
    write8(d / "striped.tif", img)
    return {
        "stripe_period": float(period),
        "stripe_amplitude": float(amp),
        "row_mean_max": float(base + amp),
        "col_mean_range": 0.0,
    }


_AP09_REF = r'''
setBatchMode(true);
open("{WORKDIR}/striped.tif");
getDimensions(w, h, c, z, t);
rm = newArray(h);
rmax = -1e12; rmin = 1e12;
for (y = 0; y < h; y++) {
    makeRectangle(0, y, w, 1);
    getStatistics(ar, mn, mi, ma, sd);
    rm[y] = mn;
    if (mn > rmax) rmax = mn;
    if (mn < rmin) rmin = mn;
}
cmax = -1e12; cmin = 1e12;
for (x = 0; x < w; x++) {
    makeRectangle(x, 0, 1, h);
    getStatistics(ar2, mn2, mi2, ma2, sd2);
    if (mn2 > cmax) cmax = mn2;
    if (mn2 < cmin) cmin = mn2;
}
run("Select None");
mid = (rmax + rmin) / 2;
run1 = 0;
y = 0;
while (y < h && rm[y] >= mid) { run1++; y++; }
print("METRIC stripe_period=" + (2 * run1));
print("METRIC stripe_amplitude=" + d2s(rmax - rmin, 6));
print("METRIC row_mean_max=" + d2s(rmax, 6));
print("METRIC col_mean_range=" + d2s(cmax - cmin, 6));
close();
'''


# --- A10: results table pipeline -----------------------------------------------------

def _ap10_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([112, 128, 144]))
    n = int(rng.integers(3, 7))
    radii = [int(x) for x in rng.integers(7, 14, n)]
    values = [int(x) for x in rng.choice(np.arange(150, 246), size=n, replace=False)]
    img, areas = disc_image(size, disc_layout(rng, size, radii), values)
    write8(d / "objects.tif", img)
    return {
        "n_rows": float(n),
        "total_intden": float(sum(a * v for a, v in zip(areas, values, strict=True))),
        "max_area": float(max(areas)),
    }


_AP10_REF = r'''
setBatchMode(true);
open("{WORKDIR}/objects.tif");
setThreshold(128, 255);
run("Set Measurements...", "area mean redirect=None decimal=5");
run("Analyze Particles...", "size=5-Infinity pixel display clear");
f = File.open("{WORKDIR}/summary.csv");
print(f, "id,area,mean,intden");
tot = 0; biggest = 0;
for (i = 0; i < nResults; i++) {
    a = getResult("Area", i);
    m = getResult("Mean", i);
    tot += a * m;
    if (a > biggest) biggest = a;
    print(f, "" + (i + 1) + "," + d2s(a, 4) + "," + d2s(m, 4) + "," + d2s(a * m, 4));
}
File.close(f);
txt = File.openAsString("{WORKDIR}/summary.csv");
lines = split(txt, "\n");
rows = 0;
for (i = 0; i < lines.length; i++) if (lengthOf(lines[i]) > 0 && !startsWith(lines[i], "id,")) rows++;
print("METRIC n_rows=" + rows);
print("METRIC total_intden=" + d2s(tot, 4));
print("METRIC max_area=" + d2s(biggest, 4));
close();
'''


# ===================================================================== Family B (.ijm -> Python)

_PY_HEAD = "import os\nimport numpy as np\nimport tifffile\n\n"


# --- B1: foreground fraction ---------------------------------------------------------

def _bp01_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    write8(d / "field.tif", blob_u8(seed + 3, int(rng.integers(8, 24)), int(rng.choice([96, 128, 160]))))
    return {}


_BP01_IJM = r'''setBatchMode(true);
open("{WORKDIR}/field.tif");
getDimensions(w, h, c, z, t);
getHistogram(values, counts, 256);
fg = 0; si = 0;
for (i = 128; i < 256; i++) { fg += counts[i]; si += i * counts[i]; }
fgmean = 0;
if (fg > 0) fgmean = si / fg;
print("METRIC fg_pixels=" + fg);
print("METRIC fg_fraction=" + d2s(fg / (w * h), 6));
print("METRIC fg_mean=" + d2s(fgmean, 6));
close();
'''

_BP01_PY = _PY_HEAD + '''img = tifffile.imread(os.path.join(WORKDIR, "field.tif"))
counts = np.bincount(img.ravel(), minlength=256)
fg = int(counts[128:].sum())
si = float((np.arange(128, 256) * counts[128:]).sum())
print("METRIC fg_pixels=" + str(fg))
print("METRIC fg_fraction=" + str(fg / img.size))
print("METRIC fg_mean=" + str(si / fg if fg else 0.0))
'''


# --- B2: two-image statistics --------------------------------------------------------

def _bp02_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([96, 128]))
    write8(d / "a.tif", blob_u8(seed + 31, int(rng.integers(6, 18)), size))
    write8(d / "b.tif", blob_u8(seed + 61, int(rng.integers(6, 18)), size))
    return {}


_BP02_IJM = r'''setBatchMode(true);
open("{WORKDIR}/a.tif");
rename("A");
getStatistics(aa, amean, amin, amax, asd);
open("{WORKDIR}/b.tif");
rename("B");
getStatistics(ba, bmean, bmin, bmax, bsd);
imageCalculator("Multiply create 32-bit", "A", "B");
getStatistics(pa, pmean, pmin, pmax, psd);
print("METRIC mean_a=" + d2s(amean, 6));
print("METRIC mean_b=" + d2s(bmean, 6));
print("METRIC mean_diff=" + d2s(amean - bmean, 6));
print("METRIC prod_mean=" + d2s(pmean, 6));
'''

_BP02_PY = _PY_HEAD + '''a = tifffile.imread(os.path.join(WORKDIR, "a.tif")).astype(np.float64)
b = tifffile.imread(os.path.join(WORKDIR, "b.tif")).astype(np.float64)
print("METRIC mean_a=" + str(a.mean()))
print("METRIC mean_b=" + str(b.mean()))
print("METRIC mean_diff=" + str(a.mean() - b.mean()))
print("METRIC prod_mean=" + str((a * b).mean()))
'''


# --- B3: z profile -------------------------------------------------------------------

def _bp03_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    nz = int(rng.integers(5, 11))
    size = int(rng.choice([64, 80, 96]))
    base = synth_blobs(seed=seed + 5, n=int(rng.integers(6, 14)), size=size, noise=0.0)
    weights = rng.uniform(0.25, 1.0, nz)
    write_tif(d / "zstack.tif", np.stack([u8(base * float(w)) for w in weights]))
    return {}


_BP03_IJM = r'''setBatchMode(true);
open("{WORKDIR}/zstack.tif");
n = nSlices;
hi = -1e12; lo = 1e12; best = 1; first = 0; last = 0;
for (s = 1; s <= n; s++) {
    setSlice(s);
    getStatistics(ar, mn, mi, ma, sd);
    if (s == 1) first = mn;
    if (s == n) last = mn;
    if (mn > hi) { hi = mn; best = s; }
    if (mn < lo) lo = mn;
}
print("METRIC n_slices=" + n);
print("METRIC mean_first=" + d2s(first, 6));
print("METRIC mean_last=" + d2s(last, 6));
print("METRIC slice_max=" + best);
print("METRIC mean_range=" + d2s(hi - lo, 6));
close();
'''

_BP03_PY = _PY_HEAD + '''st = tifffile.imread(os.path.join(WORKDIR, "zstack.tif")).astype(np.float64)
means = [float(s.mean()) for s in st]
print("METRIC n_slices=" + str(len(means)))
print("METRIC mean_first=" + str(means[0]))
print("METRIC mean_last=" + str(means[-1]))
print("METRIC slice_max=" + str(int(np.argmax(means)) + 1))
print("METRIC mean_range=" + str(max(means) - min(means)))
'''


# --- B4: row profile band width ------------------------------------------------------

def _bp04_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([96, 128]))
    band_h = int(rng.integers(6, 24))
    y0 = int(rng.integers(5, size - band_h - 5))
    img = np.full((size, size), int(rng.integers(25, 55)), dtype=np.uint8)
    img[y0:y0 + band_h, :] = int(rng.integers(150, 241))
    write8(d / "band.tif", img)
    return {}


_BP04_IJM = r'''setBatchMode(true);
open("{WORKDIR}/band.tif");
getDimensions(w, h, c, z, t);
rm = newArray(h);
hi = -1e12; lo = 1e12;
for (y = 0; y < h; y++) {
    makeRectangle(0, y, w, 1);
    getStatistics(ar, mn, mi, ma, sd);
    rm[y] = mn;
    if (mn > hi) hi = mn;
    if (mn < lo) lo = mn;
}
run("Select None");
half = (hi + lo) / 2;
rows = 0;
for (y = 0; y < h; y++) if (rm[y] >= half) rows++;
print("METRIC band_rows=" + rows);
print("METRIC row_max=" + d2s(hi, 6));
print("METRIC row_min=" + d2s(lo, 6));
print("METRIC half_level=" + d2s(half, 6));
close();
'''

_BP04_PY = _PY_HEAD + '''img = tifffile.imread(os.path.join(WORKDIR, "band.tif")).astype(np.float64)
rows = img.mean(axis=1)
hi, lo = float(rows.max()), float(rows.min())
half = (hi + lo) / 2.0
print("METRIC band_rows=" + str(int((rows >= half).sum())))
print("METRIC row_max=" + str(hi))
print("METRIC row_min=" + str(lo))
print("METRIC half_level=" + str(half))
'''


# --- B5: intensity percentiles -------------------------------------------------------

def _bp05_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    write8(d / "sample.tif", blob_u8(seed + 77, int(rng.integers(6, 26)), int(rng.choice([96, 128, 160])),
                                     gradient=float(rng.uniform(0.0, 50.0))))
    return {}


_BP05_IJM = r'''setBatchMode(true);
open("{WORKDIR}/sample.tif");
getHistogram(values, counts, 256);
total = 0;
for (i = 0; i < 256; i++) total += counts[i];
p10 = 255; p50 = 255; p90 = 255;
cum = 0;
got10 = 0; got50 = 0; got90 = 0;
mode = 0; best = -1;
for (i = 0; i < 256; i++) {
    cum += counts[i];
    if (counts[i] > best) { best = counts[i]; mode = i; }
    if (got10 == 0 && cum >= 0.10 * total) { p10 = i; got10 = 1; }
    if (got50 == 0 && cum >= 0.50 * total) { p50 = i; got50 = 1; }
    if (got90 == 0 && cum >= 0.90 * total) { p90 = i; got90 = 1; }
}
print("METRIC p10=" + p10);
print("METRIC p50=" + p50);
print("METRIC p90=" + p90);
print("METRIC hist_mode=" + mode);
close();
'''

_BP05_PY = _PY_HEAD + '''img = tifffile.imread(os.path.join(WORKDIR, "sample.tif"))
counts = np.bincount(img.ravel(), minlength=256)
total = int(counts.sum())
cum = np.cumsum(counts)
def pct(q):
    return int(np.argmax(cum >= q * total))
print("METRIC p10=" + str(pct(0.10)))
print("METRIC p50=" + str(pct(0.50)))
print("METRIC p90=" + str(pct(0.90)))
print("METRIC hist_mode=" + str(int(np.argmax(counts))))
'''


# --- B6: modal background subtraction ------------------------------------------------

def _bp06_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([96, 128]))
    img = blob_u8(seed + 13, int(rng.integers(6, 16)), size)
    img = np.clip(img.astype(np.int32) + int(rng.integers(10, 45)), 0, 255).astype(np.uint8)
    write8(d / "raw.tif", img)
    return {}


_BP06_IJM = r'''setBatchMode(true);
open("{WORKDIR}/raw.tif");
getHistogram(values, counts, 256);
mode = 0; best = -1;
for (i = 0; i < 256; i++) if (counts[i] > best) { best = counts[i]; mode = i; }
run("Subtract...", "value=" + mode);
getStatistics(ar, mn, mi, ma, sd);
print("METRIC bg_mode=" + mode);
print("METRIC mean_after=" + d2s(mn, 6));
print("METRIC max_after=" + d2s(ma, 6));
print("METRIC std_after=" + d2s(sd, 6));
close();
'''

_BP06_PY = _PY_HEAD + '''img = tifffile.imread(os.path.join(WORKDIR, "raw.tif"))
counts = np.bincount(img.ravel(), minlength=256)
mode = int(np.argmax(counts))
sub = np.clip(img.astype(np.int32) - mode, 0, 255).astype(np.float64)
print("METRIC bg_mode=" + str(mode))
print("METRIC mean_after=" + str(sub.mean()))
print("METRIC max_after=" + str(sub.max()))
print("METRIC std_after=" + str(sub.std(ddof=1)))
'''


# --- B7: folder aggregation ----------------------------------------------------------

def _bp07_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    sub = d / "wells"
    sub.mkdir(parents=True, exist_ok=True)
    for i in range(int(rng.integers(4, 10))):
        write8(sub / f"img_{i + 1:02d}.tif", blob_u8(seed + 300 + i, int(rng.integers(3, 18)), 64))
    return {}


_BP07_IJM = r'''setBatchMode(true);
list = getFileList("{WORKDIR}/wells/");
n = 0; tot = 0; hi = -1e12; lo = 1e12;
for (i = 0; i < list.length; i++) {
    if (endsWith(list[i], ".tif")) {
        open("{WORKDIR}/wells/" + list[i]);
        getStatistics(ar, mn, mi, ma, sd);
        tot += mn; n++;
        if (mn > hi) hi = mn;
        if (mn < lo) lo = mn;
        close();
    }
}
print("METRIC n_files=" + n);
print("METRIC mean_of_means=" + d2s(tot / n, 6));
print("METRIC max_file_mean=" + d2s(hi, 6));
print("METRIC min_file_mean=" + d2s(lo, 6));
'''

_BP07_PY = _PY_HEAD + '''folder = os.path.join(WORKDIR, "wells")
means = []
for name in sorted(os.listdir(folder)):
    if name.endswith(".tif"):
        means.append(float(tifffile.imread(os.path.join(folder, name)).astype(np.float64).mean()))
print("METRIC n_files=" + str(len(means)))
print("METRIC mean_of_means=" + str(sum(means) / len(means)))
print("METRIC max_file_mean=" + str(max(means)))
print("METRIC min_file_mean=" + str(min(means)))
'''


# --- B8: tile heat map ---------------------------------------------------------------

def _bp08_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    size = int(rng.choice([96, 128, 160]))
    write8(d / "plate.tif", blob_u8(seed + 41, int(rng.integers(10, 26)), size,
                                    gradient=float(rng.uniform(10.0, 60.0))))
    return {}


_BP08_IJM = r'''setBatchMode(true);
open("{WORKDIR}/plate.tif");
getDimensions(w, h, c, z, t);
tw = w / 4; th = h / 4;
hi = -1e12; lo = 1e12; hidx = 0;
for (ty = 0; ty < 4; ty++) {
    for (tx = 0; tx < 4; tx++) {
        makeRectangle(tx * tw, ty * th, tw, th);
        getStatistics(ar, mn, mi, ma, sd);
        if (mn > hi) { hi = mn; hidx = ty * 4 + tx; }
        if (mn < lo) lo = mn;
    }
}
run("Select None");
print("METRIC hot_tile_index=" + hidx);
print("METRIC hot_tile_mean=" + d2s(hi, 6));
print("METRIC cold_tile_mean=" + d2s(lo, 6));
print("METRIC tile_contrast=" + d2s((hi - lo) / (hi + lo), 6));
close();
'''

_BP08_PY = _PY_HEAD + '''img = tifffile.imread(os.path.join(WORKDIR, "plate.tif")).astype(np.float64)
h, w = img.shape
th, tw = h // 4, w // 4
means = np.array([[img[ty * th:(ty + 1) * th, tx * tw:(tx + 1) * tw].mean() for tx in range(4)]
                  for ty in range(4)])
flat = means.ravel()
hi, lo = float(flat.max()), float(flat.min())
print("METRIC hot_tile_index=" + str(int(np.argmax(flat))))
print("METRIC hot_tile_mean=" + str(hi))
print("METRIC cold_tile_mean=" + str(lo))
print("METRIC tile_contrast=" + str((hi - lo) / (hi + lo)))
'''


# --- B9: time-series decay -----------------------------------------------------------

def _bp09_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    nt = int(rng.integers(6, 13))
    size = int(rng.choice([64, 80]))
    tau = float(rng.uniform(2.0, 6.0))
    base = synth_blobs(seed=seed + 23, n=int(rng.integers(6, 14)), size=size, noise=0.0)
    write_tif(d / "timelapse.tif", np.stack([u8(base * float(np.exp(-t / tau))) for t in range(nt)]))
    return {}


_BP09_IJM = r'''setBatchMode(true);
open("{WORKDIR}/timelapse.tif");
n = nSlices;
m = newArray(n);
for (s = 1; s <= n; s++) {
    setSlice(s);
    getStatistics(ar, mn, mi, ma, sd);
    m[s - 1] = mn;
}
half = (m[0] + m[n - 1]) / 2;
hf = n;
for (s = 0; s < n; s++) {
    if (m[s] <= half) { hf = s + 1; s = n; }
}
print("METRIC n_frames=" + n);
print("METRIC mean_first=" + d2s(m[0], 6));
print("METRIC mean_last=" + d2s(m[n - 1], 6));
print("METRIC decay_ratio=" + d2s(m[n - 1] / m[0], 6));
print("METRIC half_frame=" + hf);
close();
'''

_BP09_PY = _PY_HEAD + '''st = tifffile.imread(os.path.join(WORKDIR, "timelapse.tif")).astype(np.float64)
m = [float(f.mean()) for f in st]
half = (m[0] + m[-1]) / 2.0
hf = len(m)
for i, v in enumerate(m):
    if v <= half:
        hf = i + 1
        break
print("METRIC n_frames=" + str(len(m)))
print("METRIC mean_first=" + str(m[0]))
print("METRIC mean_last=" + str(m[-1]))
print("METRIC decay_ratio=" + str(m[-1] / m[0]))
print("METRIC half_frame=" + str(hf))
'''


# --- B10: threshold sweep ------------------------------------------------------------

def _bp10_setup(d: pathlib.Path, seed: int) -> dict:
    rng = rng_for(seed)
    write8(d / "sweep.tif", blob_u8(seed + 97, int(rng.integers(8, 28)), int(rng.choice([96, 128, 160]))))
    return {}


_BP10_IJM = r'''setBatchMode(true);
open("{WORKDIR}/sweep.tif");
getDimensions(w, h, c, z, t);
getHistogram(values, counts, 256);
total = w * h;
levels = newArray(64, 96, 128, 160, 192);
fr = newArray(5);
for (k = 0; k < 5; k++) {
    s = 0;
    for (i = levels[k]; i < 256; i++) s += counts[i];
    fr[k] = s / total;
}
auc = 0;
for (k = 0; k < 5; k++) auc += fr[k];
auc = auc / 5;
print("METRIC frac_64=" + d2s(fr[0], 6));
print("METRIC frac_128=" + d2s(fr[2], 6));
print("METRIC frac_192=" + d2s(fr[4], 6));
print("METRIC sweep_auc=" + d2s(auc, 6));
close();
'''

_BP10_PY = _PY_HEAD + '''img = tifffile.imread(os.path.join(WORKDIR, "sweep.tif"))
counts = np.bincount(img.ravel(), minlength=256)
total = img.size
fr = [float(counts[t:].sum()) / total for t in (64, 96, 128, 160, 192)]
print("METRIC frac_64=" + str(fr[0]))
print("METRIC frac_128=" + str(fr[2]))
print("METRIC frac_192=" + str(fr[4]))
print("METRIC sweep_auc=" + str(sum(fr) / 5.0))
'''


# ===================================================================== the 20 templates

_B_INPUT = "One freshly generated input set per run; filenames are exactly as the macro opens them."

PUBLIC_TEMPLATES: tuple[Template, ...] = (
    Template(
        template_id="pub-A01-nuclei-count-area",
        family="A", source_split="public-derived",
        category="Nuclei & Cell Counting",
        generator_name="disc_field.separated_discs",
        corpus_macro_id="03_cell_morphometry_filter",
        task=(
            "An 8-bit fluorescence field contains a number of bright, well-separated round "
            "nuclei on a uniformly dark background. Segment the nuclei by keeping every pixel "
            "whose grey value is 128 or greater, analyse the resulting objects, and ignore any "
            "object smaller than 5 pixels. Report how many nuclei you found, the summed area of "
            "all of them in pixels, and their mean area in pixels."
        ),
        input_desc="nuclei.tif -- a single-plane 8-bit greyscale image.",
        metric_keys=("count", "total_area", "mean_area"),
        setup=_ap01_setup, reference=_AP01_REF,
        int_keys=("count",), tol=1e-3, coupled=_ap01_coupled,
    ),
    Template(
        template_id="pub-A02-donor-acceptor-ratio",
        family="A", source_split="public-derived",
        category="Multi-Channel & Ratio",
        generator_name="blob_field.paired_channels",
        corpus_macro_id="06_fret_ratiometric_calc",
        task=(
            "Two 8-bit images of the same field were acquired in a donor channel and an acceptor "
            "channel. Measure the mean grey value of the whole donor image and of the whole "
            "acceptor image, and compute the ratiometric index as the acceptor mean divided by "
            "the donor mean. Report all three numbers."
        ),
        input_desc="donor.tif and acceptor.tif -- two single-plane 8-bit greyscale images of equal size.",
        metric_keys=("donor_mean", "acceptor_mean", "ratio"),
        setup=_ap02_setup, reference=_AP02_REF,
        tol=1e-3, coupled=_ap02_coupled,
    ),
    Template(
        template_id="pub-A03-zstack-focus-projection",
        family="A", source_split="public-derived",
        category="Z-Stack & Profiling",
        generator_name="zstack.scaled_blob_slices",
        corpus_macro_id="09_zstack_focus_profile",
        task=(
            "A single-channel z-stack was acquired through a specimen. Report how many slices it "
            "has; find the best-focused slice, defined as the slice with the largest standard "
            "deviation of its pixel values, and report its 1-based slice number; then build a "
            "maximum-intensity projection through the whole stack and report the mean grey value "
            "of that projection."
        ),
        input_desc="zstack.tif -- an 8-bit greyscale z-stack.",
        metric_keys=("n_slices", "focus_slice", "max_proj_mean"),
        setup=_ap03_setup, reference=_AP03_REF,
        int_keys=("n_slices", "focus_slice"), tol=1e-3,
    ),
    Template(
        template_id="pub-A04-tile-regional-qc",
        family="A", source_split="public-derived",
        category="ROI Tiling & Regional QC",
        generator_name="blob_field.gradient_field",
        corpus_macro_id="11_roimanager_grid_measure",
        task=(
            "Assess field-of-view uniformity by cutting the image into a regular grid of square "
            "regions of interest measuring exactly 32 by 32 pixels, starting at the top-left "
            "corner (the image side lengths are always exact multiples of 32). Measure the mean "
            "grey value inside every tile. Report how many tiles you measured, the largest tile "
            "mean, the smallest tile mean, and the average of all the tile means."
        ),
        input_desc="field.tif -- a single-plane 8-bit greyscale image whose width and height are multiples of 32.",
        metric_keys=("n_tiles", "tile_mean_max", "tile_mean_min", "tile_mean_avg"),
        setup=_ap04_setup, reference=_AP04_REF,
        int_keys=("n_tiles",), tol=1e-3,
    ),
    Template(
        template_id="pub-A05-plate-folder-qc",
        family="A", source_split="public-derived",
        category="Batch Folder Processing",
        generator_name="folder.well_series",
        corpus_macro_id="15_batch_qc_summary_table",
        task=(
            "A sub-folder named plate holds one 8-bit TIFF per imaged well. Open every .tif in "
            "that folder in turn, measure its whole-image mean grey value, and close it again. A "
            "well passes quality control when its mean grey value is greater than or equal to "
            "20.0. Report how many TIFF files you processed, how many of them passed, and the "
            "average of all the per-file mean grey values."
        ),
        input_desc="plate/ -- a sub-folder of single-plane 8-bit TIFF files named well_01.tif, well_02.tif, ...",
        metric_keys=("n_files", "n_pass", "global_mean"),
        setup=_ap05_setup, reference=_AP05_REF,
        int_keys=("n_files", "n_pass"), tol=1e-3,
    ),
    Template(
        template_id="pub-A06-calibrated-particle-sizing",
        family="A", source_split="public-derived",
        category="Calibration & Figure Prep",
        generator_name="disc_field.separated_discs",
        corpus_macro_id="18_calibrated_particle_sizing",
        task=(
            "The image was acquired with a pixel size of 0.5 micrometres in both x and y, but it "
            "carries no spatial calibration. Apply that calibration, then segment the bright "
            "round objects by keeping every pixel with a grey value of 128 or greater and "
            "discarding anything whose calibrated area is below 5 square micrometres. Report how "
            "many objects you found, their summed calibrated area in square micrometres, and "
            "their mean equivalent circular diameter in micrometres, where the equivalent "
            "diameter of an object of area A is 2 * sqrt(A / pi)."
        ),
        input_desc="calibrated.tif -- a single-plane, uncalibrated 8-bit greyscale image.",
        metric_keys=("n_objects", "total_area_um2", "mean_diameter_um"),
        setup=_ap06_setup, reference=_AP06_REF,
        int_keys=("n_objects",), tol=1e-3,
    ),
    Template(
        template_id="pub-A07-speck-size-filter",
        family="A", source_split="public-derived",
        category="Morphology & Filtering",
        generator_name="disc_field.two_size_classes",
        corpus_macro_id="20_morphology_open_close_clean",
        task=(
            "A binary-threshold segmentation of this field (every pixel with grey value 128 or "
            "greater) picks up both genuine objects and small debris specks. Count every "
            "connected object regardless of size, then count only the genuine objects, defined "
            "as those with an area of at least 40 pixels. Report the total object count, the "
            "genuine object count, and how many specks were discarded."
        ),
        input_desc="specks.tif -- a single-plane 8-bit greyscale image.",
        metric_keys=("objects_all", "objects_large", "specks_removed"),
        setup=_ap07_setup, reference=_AP07_REF,
        int_keys=("objects_all", "objects_large", "specks_removed"), tol=1e-6,
        coupled=_ap07_coupled,
    ),
    Template(
        template_id="pub-A08-measurement-array-stats",
        family="A", source_split="public-derived",
        category="Macro Language Idioms",
        generator_name="text.odd_length_csv_row",
        corpus_macro_id="23_array_stats_sort_rank",
        task=(
            "A plain-text file holds one single line of comma-separated decimal measurements, "
            "with no header. The count of values is always odd. Read the file, parse the values "
            "into a numeric array, and report: how many values there are; their arithmetic mean; "
            "their median, defined as the middle value after sorting into ascending order; the "
            "largest value; and how many values are strictly greater than the mean."
        ),
        input_desc="measurements.csv -- one line of comma-separated decimal numbers.",
        metric_keys=("n", "mean", "median", "max", "above_mean"),
        setup=_ap08_setup, reference=_AP08_REF,
        int_keys=("n", "above_mean"), tol=1e-3,
    ),
    Template(
        template_id="pub-A09-periodic-stripe-artifact",
        family="A", source_split="public-derived",
        category="Frequency & Periodic Artifacts",
        generator_name="stripes.square_wave_rows",
        corpus_macro_id="111_fft_bandpass_stripe_suppression",
        task=(
            "This detector image is corrupted by a horizontal striping artifact: the image is a "
            "square wave along the y axis, so whole rows alternate between a bright level and a "
            "dark level in equally long runs, and nothing varies along x. Characterise the "
            "artifact from the row-mean and column-mean profiles. Report the spatial period of "
            "the stripe pattern in pixels (one full bright run plus one full dark run, and row 0 "
            "is always inside a bright run); the stripe amplitude, defined as the largest row "
            "mean minus the smallest row mean; the largest row mean; and the range of the column "
            "means, that is the largest column mean minus the smallest."
        ),
        input_desc="striped.tif -- a single-plane 8-bit greyscale image.",
        metric_keys=("stripe_period", "stripe_amplitude", "row_mean_max", "col_mean_range"),
        setup=_ap09_setup, reference=_AP09_REF,
        int_keys=("stripe_period",), tol=1e-3,
    ),
    Template(
        template_id="pub-A10-object-table-export",
        family="A", source_split="public-derived",
        category="Results & Table Pipelines",
        generator_name="disc_field.distinct_intensities",
        corpus_macro_id="118_ij_rename_results_table_lifecycle",
        task=(
            "Segment the bright objects by keeping every pixel with a grey value of 128 or "
            "greater, discarding objects smaller than 5 pixels, and measure the area in pixels "
            "and the mean grey value of each one. Write a table to {WORKDIR}/summary.csv with "
            "the header line id,area,mean,intden and one row per object, where intden is area "
            "multiplied by mean. Then read that file back and report the number of data rows it "
            "contains (excluding the header), the sum of intden over all objects, and the "
            "largest single object area in pixels."
        ),
        input_desc="objects.tif -- a single-plane 8-bit greyscale image.",
        metric_keys=("n_rows", "total_intden", "max_area"),
        setup=_ap10_setup, reference=_AP10_REF,
        int_keys=("n_rows",), tol=1e-3,
    ),
    # ----------------------------------------------------------------- Family B
    Template(
        template_id="pub-B01-foreground-fraction",
        family="B", source_split="public-derived",
        category="Segmentation & Thresholding",
        generator_name="blob_field.plain",
        task=("It thresholds the 256-bin grey-level histogram at 128, then reports the foreground "
              "pixel count, the foreground fraction of the whole image, and the mean grey value "
              "of the foreground pixels."),
        input_desc="field.tif -- a single-plane 8-bit greyscale image.",
        metric_keys=("fg_pixels", "fg_fraction", "fg_mean"),
        setup=_bp01_setup, source_ijm=_BP01_IJM, reference=_BP01_PY,
        int_keys=("fg_pixels",), tol=1e-3,
        evidence_tier="fijera-trusted",
    ),
    Template(
        template_id="pub-B02-two-image-statistics",
        family="B", source_split="public-derived",
        category="Multi-Channel & Ratio",
        generator_name="blob_field.pair",
        task=("It measures the whole-image mean of each of two channels, their difference, and "
              "the mean of their pixelwise product computed in 32-bit floating point."),
        input_desc="a.tif and b.tif -- two single-plane 8-bit greyscale images of equal size.",
        metric_keys=("mean_a", "mean_b", "mean_diff", "prod_mean"),
        setup=_bp02_setup, source_ijm=_BP02_IJM, reference=_BP02_PY, tol=1e-3,
        evidence_tier="fijera-trusted",
    ),
    Template(
        template_id="pub-B03-zstack-mean-profile",
        family="B", source_split="public-derived",
        category="Z-Stack & Profiling",
        generator_name="zstack.random_weight_slices",
        task=("It walks every slice of a z-stack, measuring the mean grey value of each, and "
              "reports the slice count, the first and last slice means, the 1-based index of the "
              "brightest slice, and the range of the slice means."),
        input_desc="zstack.tif -- an 8-bit greyscale z-stack.",
        metric_keys=("n_slices", "mean_first", "mean_last", "slice_max", "mean_range"),
        setup=_bp03_setup, source_ijm=_BP03_IJM, reference=_BP03_PY,
        int_keys=("n_slices", "slice_max"), tol=1e-3,
        evidence_tier="fijera-trusted",
    ),
    Template(
        template_id="pub-B04-row-profile-band-width",
        family="B", source_split="public-derived",
        category="Z-Stack & Profiling",
        generator_name="band.horizontal_bar",
        task=("It builds a row-mean profile down the image, takes the half level midway between "
              "the largest and smallest row mean, and reports how many rows sit at or above that "
              "half level, together with the row-profile extremes and the half level itself."),
        input_desc="band.tif -- a single-plane 8-bit greyscale image.",
        metric_keys=("band_rows", "row_max", "row_min", "half_level"),
        setup=_bp04_setup, source_ijm=_BP04_IJM, reference=_BP04_PY,
        int_keys=("band_rows",), tol=1e-3,
        evidence_tier="fijera-trusted",
    ),
    Template(
        template_id="pub-B05-intensity-percentiles",
        family="B", source_split="public-derived",
        category="Results & Table Pipelines",
        generator_name="blob_field.gradient_field",
        task=("It reads the 256-bin histogram and reports the 10th, 50th and 90th percentile grey "
              "levels -- each being the smallest level whose cumulative count reaches that "
              "fraction of all pixels -- plus the modal grey level."),
        input_desc="sample.tif -- a single-plane 8-bit greyscale image.",
        metric_keys=("p10", "p50", "p90", "hist_mode"),
        setup=_bp05_setup, source_ijm=_BP05_IJM, reference=_BP05_PY,
        int_keys=("p10", "p50", "p90", "hist_mode"), tol=1e-6,
        evidence_tier="fijera-trusted",
    ),
    Template(
        template_id="pub-B06-modal-background-subtraction",
        family="B", source_split="public-derived",
        category="Morphology & Filtering",
        generator_name="blob_field.offset_background",
        task=("It finds the modal grey level, subtracts it from every pixel with 8-bit clipping at "
              "zero, and reports the mode together with the mean, maximum and standard deviation "
              "of the subtracted image. ImageJ's getStatistics returns the sample standard "
              "deviation."),
        input_desc="raw.tif -- a single-plane 8-bit greyscale image with a raised background.",
        metric_keys=("bg_mode", "mean_after", "max_after", "std_after"),
        setup=_bp06_setup, source_ijm=_BP06_IJM, reference=_BP06_PY,
        int_keys=("bg_mode",), tol=1e-3,
        evidence_tier="fijera-trusted",
    ),
    Template(
        template_id="pub-B07-folder-mean-aggregation",
        family="B", source_split="public-derived",
        category="Batch Folder Processing",
        generator_name="folder.image_series",
        task=("It opens every .tif in a sub-folder, measures each whole-image mean, and reports "
              "the file count together with the mean, maximum and minimum of those per-file "
              "means."),
        input_desc="wells/ -- a sub-folder of single-plane 8-bit TIFF files.",
        metric_keys=("n_files", "mean_of_means", "max_file_mean", "min_file_mean"),
        setup=_bp07_setup, source_ijm=_BP07_IJM, reference=_BP07_PY,
        int_keys=("n_files",), tol=1e-3,
        evidence_tier="fijera-trusted",
    ),
    Template(
        template_id="pub-B08-tile-heatmap",
        family="B", source_split="public-derived",
        category="ROI Tiling & Regional QC",
        generator_name="blob_field.gradient_field",
        task=("It splits the image into a 4 by 4 grid of equal tiles, measures each tile mean, and "
              "reports the raster index of the hottest tile (row-major, 0-based), the hottest and "
              "coldest tile means, and the Michelson contrast between them."),
        input_desc="plate.tif -- a single-plane 8-bit greyscale image whose sides divide by 4.",
        metric_keys=("hot_tile_index", "hot_tile_mean", "cold_tile_mean", "tile_contrast"),
        setup=_bp08_setup, source_ijm=_BP08_IJM, reference=_BP08_PY,
        int_keys=("hot_tile_index",), tol=1e-3,
        evidence_tier="fijera-trusted",
    ),
    Template(
        template_id="pub-B09-timelapse-decay",
        family="B", source_split="public-derived",
        category="Stacks & Time-Lapse",
        generator_name="timelapse.exponential_bleach",
        task=("It measures the mean grey value of every frame of a bleaching time series and "
              "reports the frame count, the first and last frame means, their ratio, and the "
              "1-based index of the first frame whose mean falls to or below the midpoint of the "
              "first and last means."),
        input_desc="timelapse.tif -- an 8-bit greyscale time series.",
        metric_keys=("n_frames", "mean_first", "mean_last", "decay_ratio", "half_frame"),
        setup=_bp09_setup, source_ijm=_BP09_IJM, reference=_BP09_PY,
        int_keys=("n_frames", "half_frame"), tol=1e-3,
        evidence_tier="fijera-trusted",
    ),
    Template(
        template_id="pub-B10-threshold-sweep",
        family="B", source_split="public-derived",
        category="Segmentation & Thresholding",
        generator_name="blob_field.plain",
        task=("It sweeps five grey-level thresholds (64, 96, 128, 160, 192), computes the fraction "
              "of pixels at or above each, and reports three of those fractions plus their "
              "five-point mean."),
        input_desc="sweep.tif -- a single-plane 8-bit greyscale image.",
        metric_keys=("frac_64", "frac_128", "frac_192", "sweep_auc"),
        setup=_bp10_setup, source_ijm=_BP10_IJM, reference=_BP10_PY, tol=1e-3,
        evidence_tier="fijera-trusted",
    ),
)

for _t in PUBLIC_TEMPLATES:
    if _t.family == "B" and not _t.input_desc:
        raise AssertionError(_t.template_id)


# ===================================================================== stressor mutants

def _mutate(reference: str, old: str, new: str = "") -> str:
    """Replace exactly one occurrence of `old` in `reference`; fail loudly if it is not there.

    An edit that silently matches nothing would leave the mutant equal to the reference,
    and a stressor that *is* the reference proves nothing about the grader.
    """
    if reference.count(old) != 1:
        raise AssertionError(f"stressor edit must match exactly once, matched {reference.count(old)}: {old!r}")
    out = reference.replace(old, new)
    if out == reference:
        raise AssertionError(f"stressor edit changed nothing: {old!r}")
    return out


#: Family A template id -> `(description, mutated .ijm source)`. Each mutant drops one
#: processing step the task requires; the macro still runs and still prints every metric,
#: so only the grader's numeric comparison can catch it, on every seed.
PUBLIC_STRESSOR_MUTANTS: dict[str, tuple[str, str]] = {
    "pub-A01-nuclei-count-area": (
        "drops the threshold step, so Analyze Particles has no segmentation to measure",
        _mutate(_AP01_REF, "setThreshold(128, 255);\n"),
    ),
    "pub-A04-tile-regional-qc": (
        "drops the per-tile ROI, so every 'tile' mean is the whole-image mean",
        _mutate(_AP04_REF, "        makeRectangle(tx * 32, ty * 32, 32, 32);\n"),
    ),
    "pub-A06-calibrated-particle-sizing": (
        "drops the spatial calibration, so areas and diameters stay in pixels",
        _mutate(_AP06_REF, 'run("Set Scale...", "distance=1 known=0.5 unit=um");\n'),
    ),
    "pub-A07-speck-size-filter": (
        "drops the 40-pixel size filter, so every speck is counted as a genuine object",
        _mutate(_AP07_REF, "size=40-Infinity", "size=0-Infinity"),
    ),
    "pub-A08-measurement-array-stats": (
        "drops the sort, so the 'median' is the middle value in file order",
        _mutate(_AP08_REF, "Array.sort(v);\n"),
    ),
    "pub-A10-object-table-export": (
        "drops the per-object row write, so the exported table holds only its header",
        _mutate(
            _AP10_REF,
            '    print(f, "" + (i + 1) + "," + d2s(a, 4) + "," + d2s(m, 4) + "," + d2s(a * m, 4));\n',
        ),
    ),
}

__all__ = ["PUBLIC_STRESSOR_MUTANTS", "PUBLIC_TEMPLATES", "SEEDS", "Template"]
