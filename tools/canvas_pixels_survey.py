"""Read #63's seven references back, and check PyFiji's drawn pixels against them.

    python tools/canvas_pixels_survey.py            # the report
    python tools/canvas_pixels_survey.py --check    # exit 1 on any disagreement

Needs **no Fiji and no JRE**: everything it compares is committed. That is the split
`tools/hinting_sweep.py` records and `tools/roi_bounds_survey.py` follows — the probe
needs Fiji's bundled JVM and cannot run in CI, so what runs in CI is a checker over what
the probe wrote.

The one input it needs that git does not carry is `build/samples/cardio.dcm.zip`, which
is 579 KB of the 63.0 MiB `File ▸ Open Samples` set that `tools/samples_survey.py` pins
by digest. Absent, the `big` pane **says so and fails** rather than skipping: a skip there
is a green tick over the only 1000×1000 comparison in the set.

WHAT IT CHECKS, AND WHY EACH ONE IS A THING THAT COULD DRIFT
===========================================================
1. **`env`** — the criterion-1 answer, so a later reading cannot quietly move it:
   `ColorProcessor` declares no `create8BitImage`, and the RGB path applies no display
   range. Both are read off the reference rather than restated here.
2. **`rgb` and `float`** — the whole 64×64 raster ij1 drew, pixel for pixel, against
   what `ImagePlus.display_image` produces. Not a digest: a digest says only *different*
   where these say *which pixel*.
3. **`big`** — the 1e6-pixel raster by digest, plus 18 probes and 16 row-band digests, so
   a disagreement narrows to a band and a pixel without committing 6 MB of hex.
4. **`sweep`** — 175 float values × ranges through `float_processor.to_display`,
   including the NaN, infinity and degenerate-range arms no specimen reaches.
5. **`nan`** — the range `findMinAndMax` derives when nobody set one, which is the one
   place `plane.min()` gives a different answer.
6. **`cast`** — what `setMinAndMax` *stores*, which is a float32 and not a double.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import command_survey as cs
import samples_survey as ss

from pyfiji.ij1 import float_processor, image_plus, opener

WAYFINDER = ROOT / "docs/wayfinder"
SPECIMENS = WAYFINDER / "tiff-specimens"

#: The one reference whose specimen is a download rather than a committed file.
BIG_SAMPLE = "cardio.dcm.zip"


def read_pane(name, base=16):
    """A reference file as `(meta, rows)`.

    Every pane is the same two shapes: `key<TAB>value` lines and, where the pane carries
    a raster, `row<TAB>y<TAB>...` lines. `#` is a comment, which is where each pane says
    what its own columns mean.
    """
    meta, rows = {}, {}
    with (WAYFINDER / name).open(encoding="utf-8") as fh:
        for rec in csv.reader(fh, delimiter="\t"):
            if not rec or rec[0] == "#":
                continue
            if rec[0] == "row":
                rows[int(rec[1])] = [int(v, base) for v in rec[2:]]
            elif len(rec) == 2:
                meta[rec[0]] = rec[1]
    raster = (np.array([rows[y] for y in sorted(rows)]) if rows else None)
    return meta, raster


def read_table(name):
    """A reference file as a list of dicts, for the panes that are tables not rasters."""
    with (WAYFINDER / name).open(encoding="utf-8") as fh:
        recs = [r for r in csv.reader(fh, delimiter="\t") if r and r[0] != "#"]
    header = recs[0]
    return [dict(zip(header, r, strict=False)) for r in recs[1:]]


def raster_digest(packed):
    """SHA-256 of a packed raster in the probe's own layout.

    Big-endian widening with the **alpha byte forced to 0xff**, which is what
    `BufferedImage.getRGB` returns for a `DirectColorModel` whose `hasAlpha()` is false.
    Forcing it here rather than asserting the array already has it keeps this comparable
    to `command_survey.bytes_of`, and the alpha itself is checked separately — a reader
    that left it at 0 would pass a digest that masked it and is caught by `pane_rgb`.
    """
    a = np.asarray(packed, dtype=np.uint32) | np.uint32(0xFF000000)
    return hashlib.sha256(a.astype(">u4").tobytes()).hexdigest()


# --------------------------------------------------------------------- panes
def pane_env(report):
    """Criterion 1 and the range's inertness, read off the reference."""
    print()
    print("== which method the canvas path reaches ==")
    meta, _ = read_pane("canvas-pixels-env.tsv")
    declared = meta["declares.ColorProcessor"].split()
    if any(d.startswith("create8BitImage") for d in declared):
        report.fail("ColorProcessor declares create8BitImage after all: "
                    f"{meta['declares.ColorProcessor']}")
    elif meta["ColorProcessor.create8BitImage()"] != "null":
        report.fail("the ImageProcessor stub no longer returns null on a ColorProcessor: "
                    f"{meta['ColorProcessor.create8BitImage()']}")
    else:
        report.ok("createImage, not create8BitImage",
                  f"ColorProcessor declares {meta['declares.ColorProcessor']}, and the "
                  f"ImageProcessor stub returns null on one")

    if (meta["rgb.range.by_field"] != meta["rgb.range.untouched"]
            or meta["rgb.range.by_setMinAndMax"] == meta["rgb.range.untouched"]):
        report.fail("the RGB range measurement no longer separates the two doors: "
                    f"field={meta['rgb.range.by_field']} "
                    f"setter={meta['rgb.range.by_setMinAndMax']} "
                    f"untouched={meta['rgb.range.untouched']}")
    else:
        report.ok("the RGB canvas path applies no display range",
                  f"the stored range leaves {meta['rgb.range.untouched']} alone; "
                  f"setMinAndMax moves it to {meta['rgb.range.by_setMinAndMax']} "
                  f"because it rewrites the pixels")

    # PyFiji's two constants are named after the AWT classes ij1 hands over, so the
    # check is that they still are: `java.awt.image.IndexColorModel` -> `IndexColorModel`.
    fmt = {image_plus.INDEX_COLOR_MODEL: meta["float.cm.class"].rsplit(".", 1)[-1],
           image_plus.DIRECT_COLOR_MODEL: meta["rgb.cm.class"].rsplit(".", 1)[-1]}
    wrong = {k: v for k, v in fmt.items() if k != v}
    if wrong:
        report.fail(f"the colour model names have drifted from ij1's classes: {wrong}")
    else:
        report.ok("two colour models, named after ij1's own classes",
                  f"{meta['rgb.cm.masks']} at {meta['rgb.cm.bits']} bits, hasAlpha="
                  f"{meta['rgb.cm.hasAlpha']}; the index model is the grey ramp: "
                  f"{meta['float.cm.is_gray_ramp']}")


def _whole_raster(report, pane, path, kind):
    meta, want = read_pane(pane)
    imp = opener.open_image(path)
    pixels, color_model = imp.display_image()
    if int(meta["imp.type"]) != imp.image_type:
        report.fail(f"{kind}: ij1 read type {meta['imp.type']}, PyFiji "
                    f"{imp.image_type}")
        return
    lo, hi = imp.display_range()
    if (lo, hi) != (float(meta["ip.min"]), float(meta["ip.max"])):
        report.fail(f"{kind}: ij1's range is ({meta['ip.min']}, {meta['ip.max']}), "
                    f"PyFiji's is ({lo}, {hi})")
        return
    got = (np.asarray(pixels) & 0xFFFFFF if color_model == image_plus.DIRECT_COLOR_MODEL
           else np.asarray(pixels))
    bad = np.argwhere(got != want)
    if len(bad):
        y, x = bad[0]
        report.fail(f"{kind}: {len(bad)} of {got.size} drawn pixels differ, first at "
                    f"({x}, {y}): ij1 {want[y, x]:#08x}, PyFiji {got[y, x]:#08x}")
    else:
        report.ok(f"{kind}: {got.size}/{got.size} drawn pixels exact",
                  f"{meta['ip.class']} through {meta['cm.class']}, range "
                  f"{meta['ip.min']}..{meta['ip.max']}")


def pane_rgb(report):
    """`rgb.tif`, whole. The COLOR_RGB target."""
    print()
    print("== COLOR_RGB: rgb.tif, every pixel ==")
    _whole_raster(report, "canvas-pixels-rgb.tsv", SPECIMENS / "rgb.tif", "rgb.tif")
    # The alpha byte, which the raster comparison masks off deliberately: ij1's
    # `getRGB` forces 0xff whatever the buffer holds, so it cannot witness what the
    # reader packed. Qt's `Format_RGB32` ignores it too — but `Format_ARGB32` would
    # blend it, so a reader that left it at 0 is one format constant from invisible.
    imp = opener.open_image(SPECIMENS / "rgb.tif")
    alpha = np.unique(np.asarray(imp.display_image().pixels) >> 24)
    if list(alpha) != [0xFF]:
        report.fail(f"the packed alpha byte is not uniformly 0xff: {alpha}")
    else:
        report.ok("the packed alpha byte is 0xff everywhere",
                  "FileOpener.java:120's `0xFF000000 | r | g | b`, which getRGB cannot "
                  "witness because DirectColorModel.hasAlpha() is false")


def pane_float(report):
    """`float.tif`, whole. The GRAY32 target, and the range really is applied."""
    print()
    print("== GRAY32: float.tif, every pixel ==")
    _whole_raster(report, "canvas-pixels-float.tsv", SPECIMENS / "float.tif",
                  "float.tif")
    # **The range is the FILE's and not the data's, which is what makes this specimen
    # able to witness that the window was applied at all.** `float.tif`'s pixels run
    # 0..70.875 and its saved range is 0.5..60.25, so the two candidate models are
    # separable: under the file's window everything above 60.25 saturates, and under the
    # data's own extent nothing does but the single maximum. #55's trap in reverse — there
    # the identity table meant a pixel digest agreed either way, here the counterfactual
    # is computed and shown to disagree, which is the only way "the range is applied" is
    # an assertion rather than a hope.
    meta, want = read_pane("canvas-pixels-float.tsv")
    lo, hi = float(meta["ip.min"]), float(meta["ip.max"])
    dlo, dhi = float(meta["data.min"]), float(meta["data.max"])
    if not (dlo < lo and hi < dhi):
        report.fail(f"float.tif no longer has a window inside its data: range "
                    f"{lo}..{hi} against data {dlo}..{dhi}")
        return
    plane = opener.open_image(SPECIMENS / "float.tif").plane()
    counterfactual = float_processor.to_display(plane, dlo, dhi)
    saturated = int((want == 255).sum())
    cf_saturated = int((counterfactual == 255).sum())
    differ = int((counterfactual != want).sum())
    if saturated <= cf_saturated or differ < want.size // 2:
        report.fail("the specimen cannot separate the file's window from the data's "
                    f"extent: {saturated} saturated under {lo}..{hi} against "
                    f"{cf_saturated} under {dlo}..{dhi}, and only {differ} of "
                    f"{want.size} pixels differ between them")
    else:
        report.ok("the display range is applied, not merely stored",
                  f"{saturated} of {want.size} pixels saturate under the file's "
                  f"{lo}..{hi}; under the data's own {dlo}..{dhi} only {cf_saturated} "
                  f"would, and {differ} pixels differ between the two — so ij1's raster "
                  f"is the window's and could not be the data's")


def pane_big(report):
    """`Cardio (RGB DICOM)` at 1000×1000: the digest, the probes and the bands."""
    print()
    print("== COLOR_RGB at scale: Cardio (RGB DICOM) ==")
    meta, _ = read_pane("canvas-pixels-big.tsv")
    path = ss.SAMPLES / BIG_SAMPLE
    if not path.exists():
        report.fail(f"{meta['file']} is absent, so the only 1000x1000 comparison in the "
                    f"set did not run", "fetch it with `python tools/samples_survey.py "
                    "--fetch`; this fails rather than skipping on purpose")
        return
    probes, bands = [], []
    with (WAYFINDER / "canvas-pixels-big.tsv").open(encoding="utf-8") as fh:
        for rec in csv.reader(fh, delimiter="\t"):
            if not rec or rec[0] == "#":
                continue
            if rec[0] == "probe":
                probes.append((rec[1], int(rec[2]), int(rec[3]), int(rec[4], 16)))
            elif rec[0] == "band":
                bands.append((int(rec[1]), rec[2]))

    imp = opener.open_image(path)
    px = np.asarray(imp.display_image().pixels)
    got = raster_digest(px)
    if got != meta["raster.sha256"]:
        report.fail(f"the whole raster disagrees: ij1 {meta['raster.sha256'][:16]}, "
                    f"PyFiji {got[:16]}")
    bad_p = [(n, x, y, int(px[y, x] & 0xFFFFFF), v)
             for n, x, y, v in probes if int(px[y, x] & 0xFFFFFF) != v]
    bad_b = [y for y, d in bands if raster_digest(px[y]) != d]
    if bad_p or bad_b:
        report.fail(f"{len(bad_p)} of {len(probes)} probes and {len(bad_b)} of "
                    f"{len(bands)} row bands disagree",
                    f"probes {bad_p[:3]}, bands {bad_b[:5]}")
    elif got == meta["raster.sha256"]:
        report.ok(f"{px.size} pixels exact, and localised",
                  f"{len(probes)} probes at the channel extremes and the nine "
                  f"geometric points, plus {len(bands)} row-band digests")

    # **The two-door control, and for RGB it is also the finding.** `img.px` in
    # `command-effects.tsv` was recorded inside a running Fiji that had *shown* this
    # image; `raster.sha256` came from `jjs` with no window at all. That they agree makes
    # either usable as the target — and *why* they agree is the RGB arm's whole content:
    # the drawn raster **is** the pixel array, so nothing between the reader and the
    # screen can have touched it. On a GRAY32 row the two would differ by construction,
    # because there the drawn buffer is 8-bit and the pixels are floats.
    row = [r for r in cs.effects() if r["label"] == meta["label"]]
    if not row:
        report.fail(f"no `{meta['label']}` row in command-effects.tsv to cross-check "
                    f"the raster digest against")
        return
    cell = dict(p.split("=", 1) for p in row[0]["after_a"].split("; ") if "=" in p)
    shown = cell.get("img.px")
    if not shown or not meta["raster.sha256"].startswith(shown):
        report.fail(f"the two doors disagree: a Fiji that showed the image recorded "
                    f"img.px={shown}, the windowless probe {meta['raster.sha256'][:8]}")
    else:
        report.ok("two doors, one raster",
                  f"img.px={shown} off a Fiji that had shown the image, "
                  f"{meta['raster.sha256'][:8]} off a windowless Opener — equal because "
                  f"the RGB path draws the pixel array itself")


def pane_sweep(report):
    """The float arithmetic where no specimen reaches."""
    print()
    print("== FloatProcessor.create8BitImage: the contrived sweep ==")
    rows = read_table("canvas-pixels-sweep.tsv")
    bad = []
    for r in rows:
        lo, hi = float(r["ip_min"]), float(r["ip_max"])
        got = int(float_processor.to_display(
            np.array([float(r["value"])], np.float32), lo, hi)[0])
        if got != int(r["drawn"]):
            bad.append((r["ask_min"], r["ask_max"], r["value"], int(r["drawn"]), got))
    ranges = sorted({(r["ask_min"], r["ask_max"]) for r in rows})
    if bad:
        report.fail(f"{len(bad)} of {len(rows)} sweep values disagree with ij1: "
                    f"{bad[:5]}")
    else:
        report.ok(f"{len(rows)}/{len(rows)} exact over {len(ranges)} ranges",
                  "including NaN, both infinities, the collapsed range (5,5) and the "
                  "inverted (10,5) where the `(byte)` cast wraps")


def pane_nan(report):
    """The range ij1 derives when nobody set one, NaN skipped."""
    print()
    print("== findMinAndMax: the range nobody set ==")
    rows = read_table("canvas-pixels-nan.tsv")
    bad = []
    for r in rows:
        vals = np.array([float(v) for v in r["pixels"].split(",")], np.float32)
        lo, hi = float_processor.find_min_and_max(vals)
        want = (float(r["found_min"]), float(r["found_max"]))
        same = all((np.isnan(a) and np.isnan(b)) or a == b
                   for a, b in ((lo, want[0]), (hi, want[1])))
        drawn = list(map(int, float_processor.to_display(vals, lo, hi)))
        expect = [int(v) for v in r["drawn"].split(",")]
        if not same or drawn != expect:
            bad.append((r["case"], (lo, hi), want, drawn, expect))
    nan_cases = [r["case"] for r in rows if "NaN" in r["pixels"]]
    if bad:
        report.fail(f"{len(bad)} of {len(rows)} derived ranges disagree: {bad[:3]}")
    else:
        report.ok(f"{len(rows)}/{len(rows)} exact",
                  f"NaN skipped in {len(nan_cases)} of them ({', '.join(nan_cases)}) "
                  f"— numpy's .min() would propagate it and draw the image black")


def pane_cast(report):
    """What `setMinAndMax` stores: a float32, not a double."""
    print()
    print("== setMinAndMax on a 32-bit image: the range quantises to float32 ==")
    rows = read_table("canvas-pixels-cast.tsv")
    imp = image_plus.ImagePlus.from_array(
        "cast", np.zeros((1, 1), np.float32), image_type=image_plus.GRAY32)
    bad, moved = [], 0
    for r in rows:
        ask = (float(r["ask_min"]), float(r["ask_max"]))
        if ask == (0.0, 0.0):                    # the reset sentinel, not a store
            continue
        imp.set_display_range(*ask)
        got = imp.display_range()
        want = (float(r["stored_min"]), float(r["stored_max"]))
        if got != want:
            bad.append((ask, want, got))
        if want != ask:
            moved += 1
    if bad:
        report.fail(f"{len(bad)} stored ranges disagree with ij1's `(float)`: {bad[:3]}")
    else:
        report.ok(f"{len(rows)}/{len(rows)} stored ranges exact",
                  f"{moved} of them move under the cast, 1.0E40 all the way to an "
                  f"infinity — which is why this is a precision rule and not a rounding "
                  f"one")


class _Tally(cs.Report):
    """`command_survey.Report` that also says which pane each failure came from."""

    def __init__(self):
        super().__init__()
        self.by_pane: dict[str, int] = {}
        self.pane = ""

    def fail(self, label, detail=""):
        self.by_pane[self.pane] = self.by_pane.get(self.pane, 0) + 1
        super().fail(label, detail)


def panes():
    """The seven panes `--check` runs, in order, keyed by name."""
    return {"env": pane_env, "rgb": pane_rgb, "float": pane_float, "big": pane_big,
            "sweep": pane_sweep, "nan": pane_nan, "cast": pane_cast}


def findings(panes_=None) -> list[str]:
    """Every pane that disagreed with its reference, tagged. `panes_` is injectable."""
    panes_ = panes() if panes_ is None else panes_
    report = _Tally()
    for name, pane in panes_.items():
        report.pane = name
        pane(report)
    got = report.by_pane
    bad: list[str] = []
    if got.get("env"):
        bad.append(f"env: {got['env']} disagreement(s) in pane_env")
    if got.get("rgb"):
        bad.append(f"rgb: {got['rgb']} disagreement(s) in pane_rgb")
    if got.get("float"):
        bad.append(f"float: {got['float']} disagreement(s) in pane_float")
    if got.get("big"):
        bad.append(f"big: {got['big']} disagreement(s) in pane_big")
    if got.get("sweep"):
        bad.append(f"sweep: {got['sweep']} disagreement(s) in pane_sweep")
    if got.get("nan"):
        bad.append(f"nan: {got['nan']} disagreement(s) in pane_nan")
    if got.get("cast"):
        bad.append(f"cast: {got['cast']} disagreement(s) in pane_cast")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="exit 1 on any disagreement")
    args = ap.parse_args(argv)

    bad = findings()
    return (1 if bad else 0) if args.check else 0


if __name__ == "__main__":
    sys.exit(main())
