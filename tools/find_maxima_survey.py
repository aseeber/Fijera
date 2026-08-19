"""Compare PyFiji's `Process ▸ Find Maxima...` against ij1's own answer.

Three commands, in this order:

    python tools/find_maxima_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/find_maxima_reference.js
    python tools/find_maxima_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — see
`tools/find_maxima_reference.js` for why that is possible here when it was not for
any earlier reference. This file does the two Python-side halves: building the
specimens, and diffing PyFiji's maxima against ij1's row by row. Findings in
`docs/wayfinder/find-maxima.md` (#85).

WHY SEVEN SPECIMENS, AND WHAT EACH ONE SEPARATES
================================================

`MaximumFinder` is the first `ij/plugin/filter` class transcribed here, and its
arithmetic has more branches than any command so far: five pixel-type regimes
feeding `getPixelValue`, a sorted-int encoding that loses precision on purpose, a
retry loop for when that precision loss reverses the sort, and two whole passes
(`analyzeAndMarkMaxima`, then watershed) that only the output type decides between.
[ADR 0014](../docs/adr/0014-evidence-tiers.md) asks for specimens *chosen to
disagree*; one image cannot separate any of the above.

    peaks8    8-bit, 64x64 (square, ADR 0014's specimen A shape). The shape
              catalogue: a 4x4 plateau whose centroid falls on a half pixel, a 3x3
              plateau whose centroid is a pixel, two peaks over a 5-deep saddle and
              two over a 60-deep one, an edge peak, a corner peak, and a peak
              exactly 25 below the global maximum. Every one of those is a
              different line of `analyzeAndMarkMaxima`.
    near16    16-bit, 96x64 (non-square, values near the ceiling — ADR 0014's
              specimen B rules). `make8bit` rescales to 1..254 with an `(int)`
              cast, so a scale factor computed from the wrong extreme shows here
              and nowhere on `peaks8`. Carries a peak pair one count apart at
              65534/65535.
    wide32    32-bit float, 64x48, spanning -1e3 to 1e6. `getSortedMaxPoints`
              encodes each value as `(int)((v-globalMin)*2e9/(globalMax-globalMin))`
              (`:614,621`), so the quantum here is ~5e-4 and two maxima closer
              together than that **sort by pixel offset instead of by height**. It
              carries the only feature that reaches the `sortingError` retry at
              `:702-709`, plus a control pair just over one quantum apart that must
              *not* retry. See `wide32` below for the four conditions that took three
              attempts to get right.
    edm32     32-bit float shaped like a Euclidean distance map — the distance
              transform of two overlapping discs, **unrounded**, because
              `ij.plugin.filter.EDM` writes true Euclidean distances rather than a
              lattice. `trueEdmHeight` (`:879`) interpolates a ridge height that
              differs from the stored value, and `isEDM` changes four separate
              comparisons.
    flat8     8-bit, 16x16, uniformly 42. `globalMax>globalMin` is false, so
              `maximumPossible` is false, `maxPoints` is empty and
              `analyzeAndMarkMaxima` takes its `nMax==0` branch — which fills
              **every** pixel with `PROCESSED|MAX_AREA` (`:771-772`). One specimen
              for a branch that inverts the output.
    ramp8     8-bit, 32x32 monotone in x+y. Exactly one maximum and it is in a
              corner, so `excludeOnEdges` leaves nothing at all. The empty-result
              path, which is what a plugin sees when its tolerance is too high.
    bail25    8-bit, 24x24, range **exactly 25** — one of the swept tolerances. The
              only specimen that can tell `:507`'s `globalMax-globalMin <= tolerance`
              from a `<`.

**Four of these were sharpened by the mutation pass rather than by design**, and the
findings doc treats that as the ticket's main methodological result: seven factors
each provably moved ij1's answer while 23 of 42 mutations of the transcription
survived, because a factor-sensitivity check says nothing about whether any *line* is
load-bearing on these pixels. Each specimen comment below that begins with a
correction is one of those four.

Written with `tifffile` and **no ImageJ header**, for the reason
`convert_survey.py` gives: a TIFF ij1 saved carries `min=`/`max=` in its
`ImageDescription` and `FileOpener:458-461` restores that range instead of
autoscaling. The display range does not reach `getPixelValue`, but the header also
carries the *calibration function*, and a specimen that arrived pre-calibrated
would measure the wrong branch of `findMaxima:492-494`.

**Every pixel is explicit arithmetic — no RNG.** The specimens are not committed
(they live under `build/`, which is gitignored), so the reference TSV is only
reproducible if this file regenerates them byte for byte. `--compare` checks each
specimen's digest against the column the reference recorded rather than trusting
that; a generator edited between the two runs turns the suite red instead of
silently re-baselining it.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "find-maxima-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "find-maxima-reference.tsv"

#: One entry per specimen, in the order the reference walks them.
SPECIMENS = ("peaks8", "near16", "wide32", "edm32", "flat8", "ramp8",
             "bail25")


def _ramp(w, h, lo, step):
    """A gentle monotone background: few spurious maxima, no uniform plateau.

    `(x+y)//step` climbs by 1 every `step` diagonals, so the only local maxima it
    contributes are the ones the features below put there. A noisy background
    would bury the shape catalogue in hundreds of one-pixel maxima and make the
    coordinate lists unreadable without making them more discriminating.
    """
    y, x = np.mgrid[0:h, 0:w]
    return lo + (x + y) // step


def peaks8():
    """The shape catalogue, 8-bit and square. Global range 20..250."""
    a = _ramp(64, 64, 20, 4).astype(np.uint8)       # 20..51
    a[4:12, 4:12] = 20                              # a block *at* globalMin, so
                                                    # findMaxima:587's skip has a
                                                    # region to skip
    a[10, 20] = 250                                 # the global maximum, isolated
    a[10, 40] = 200                                 # a second isolated peak

    a[30:32, 8:10] = 180                            # two peaks over a shallow
    a[30:32, 14:16] = 180                           #   saddle: 5 deep, so they
    a[30:32, 10:14] = 175                           #   merge once tolerance >= 5

    a[44:46, 8:10] = 160                            # two peaks over a deep saddle:
    a[44:46, 14:16] = 160                           #   60 deep, so they stay
    a[44:46, 10:14] = 100                           #   separate until tolerance > 60

    a[20:24, 30:34] = 220                           # 4x4 plateau: the centroid is
                                                    #   (31.5, 21.5), on no pixel, so
                                                    #   `nearestI` is decided by the
                                                    #   list order among four ties
    a[36:39, 30:33] = 210                           # 3x3 plateau: centroid is a
                                                    #   pixel, so one obvious winner
    a[0, 50] = 240                                  # edge maximum, top row
    a[63, 63] = 230                                 # corner maximum
    a[50, 50] = 225                                 # exactly 25 below the global
                                                    #   maximum, so tolerance=25 sits
                                                    #   on findMaxima:701's boundary

    a[20, 2] = 150                                  # a peak two pixels in from the
    a[20, 1] = 148                                  #   left edge, on a shoulder that
    a[20, 0] = 146                                  #   *descends* to the edge.
                                                    # This is the only feature that
                                                    # reaches `strict`'s second use,
                                                    # at :713: `(strict || v2>=v0)`
                                                    # asks whether an edge pixel
                                                    # *lower* than the maximum still
                                                    # makes it an edge maximum. Every
                                                    # other peak here either sits on
                                                    # the edge itself (:675 decides it
                                                    # with no help from `strict`) or
                                                    # never reaches one. Without this,
                                                    # `strict` moves the answer only
                                                    # through :507's whole-image bail
                                                    # and half its meaning is
                                                    # unmeasured.
    return a


def near16():
    """16-bit, non-square, everything near the ceiling."""
    a = (_ramp(96, 64, 61000, 3)).astype(np.uint16)  # 61000..61052
    a[12, 20] = 65535                                # the ceiling itself
    a[12, 40] = 65534                                # one count below it: an
                                                     #   int-quantised sort that
                                                     #   rounded would tie these
    a[40:42, 60:62] = 65000
    a[20:23, 70:73] = 64000                          # a plateau up here too, so
                                                     #   make8bit's rescale acts on
                                                     #   a plateau as well as a spike
    a[0, 0] = 63000                                  # corner, near the ceiling
    a[63, 95] = 62000                                # far corner
    return a


def wide32():
    """32-bit float, a range wide enough to make the sort lose the order.

    `vFactor = 2e9/(globalMax-globalMin)` and the value is cast to `int`, so two
    floats closer together than `(globalMax-globalMin)/2e9` land in the same
    bucket and `Arrays.sort` orders them by pixel offset instead of by height.
    With the range below that quantum is 5.005e-4; the pairs are 1e-4 apart.
    """
    a = _ramp(64, 48, 0, 4).astype(np.float32) * 100.0   # 0..2700
    a[6:10, 6:10] = -1000.0                              # globalMin is negative, so
                                                         #   (v-globalMin) is not v

    a[10, 20] = 1.0e6                                    # globalMax, isolated
    a[20, 40] = 1.0e-3                                   # a value near zero in a
                                                         #   range of 1e6

    # THE ONLY FEATURE THAT REACHES `sortingError`, AND IT TOOK THREE TRIES
    # --------------------------------------------------------------------
    # `:702-709` fires when the flood from one maximum reaches a *higher* one, meaning
    # the sort put them the wrong way round. Reaching it needs four things at once, and
    # the mutation pass is what proved the first two attempts had none of them:
    #
    #   1. **Two separate local maxima**, not two adjacent pixels. Adjacent pixels of
    #      different value give exactly one maximum — the lower one fails `:599`'s
    #      neighbour test — so there is no pair to mis-order. That killed attempt one.
    #   2. **A tie in the quantised sort key.** They must differ by less than
    #      `(globalMax-globalMin)/2e9`, which is 5.005e-4 here, so `Arrays.sort` falls
    #      back to the pixel offset.
    #   3. **The lower one at the higher offset.** Ties sort by offset ascending and
    #      `analyzeAndMarkMaxima` walks the array *backwards* (`:659`), so the larger
    #      offset is processed first. Putting the higher value there — attempt two —
    #      makes the sort accidentally right and the retry unreachable.
    #   4. **A saddle inside the swept tolerance.** The tolerances are 0, 5, 25 and 100;
    #      on a range of 1e6 a dip of 1e4 is nothing at all, so the flood never leaves
    #      its own pixel. The dip below is 50, which only tolerance 100 spans — so this
    #      feature also makes `tol` discriminating on this specimen.
    #
    # And the difference must stay under `maxSortingError` (1.1*(gmax-gmin)/2e9, about
    # 5.5e-4), or `:698` would call it a higher point and give up instead of retrying.
    a[30, 30] = 5.0e5 + 1.0e-4                           # the higher, at the LOWER offset
    a[30, 31] = 5.0e5 - 50.0                             # the saddle, inside tolerance 100
    a[30, 32] = 5.0e5                                    # the lower, processed first

    a[40, 10] = 2.5e5                                    # the control: same shape, but
    a[40, 11] = 2.5e5 - 50.0                             #   3e-4 apart is more than one
    a[40, 12] = 2.5e5 + 3.0e-4                           #   quantum, so this pair sorts
                                                         #   correctly and must *not*
                                                         #   retry. Without it a
                                                         #   transcription that always
                                                         #   retried would pass.
    return a


def edm32():
    """A two-disc Euclidean distance map, on the lattice ij1's EDM produces.

    ij1's `EDM` writes float distances, and `trueEdmHeight` reads three pixels to
    interpolate the height of the ridge *between* them — so for an EDM the value a
    maximum is judged by is not the value stored at it. Two overlapping discs give
    a ridge with a saddle on it, which is the shape that distinction was written
    for; a single disc has one maximum and would hide it.
    """
    h, w = 48, 64
    y, x = np.mgrid[0:h, 0:w]
    d1 = np.sqrt((x - 22) ** 2 + (y - 24) ** 2)
    d2 = np.sqrt((x - 40) ** 2 + (y - 24) ** 2)
    a = np.maximum(np.where(d1 <= 14, 14 - d1, 0.0),      # background is 0, which is
                   np.where(d2 <= 14, 14 - d2, 0.0))      #   what `edmPixels[..]<=0`
                                                          #   at :689 tests for
    # **Unrounded.** A first version snapped these to a half-integer lattice, on a wrong
    # belief that ij1's EDM produces one — `ij.plugin.filter.EDM` writes true Euclidean
    # distances, which are mostly irrational. The mutation pass is what exposed it: four
    # separate mutations of `trueEdmHeight` survived, because on a coarse lattice the
    # interpolated ridge height and the stored value agree almost everywhere and the
    # function has nothing to do.
    return a.astype(np.float32)


def flat8():
    """Uniform: `globalMax>globalMin` is false, and the output inverts."""
    return np.full((16, 16), 42, dtype=np.uint8)


def ramp8():
    """Monotone: one maximum, in a corner, so excluding edges leaves nothing."""
    return _ramp(32, 32, 0, 1).astype(np.uint8)           # 0..62, max at (31,31)


def bail25():
    """Range exactly 25, which is one of the swept tolerances.

    `findMaxima:507` is `if (strict && globalMax-globalMin <= tolerance)` — and on
    every other specimen here the range is nowhere near a swept tolerance, so `<=`
    and `<` give the same answer everywhere. The mutation pass found that: changing
    that one comparison survived all 1024 rows. A specimen whose range *equals* a
    tolerance is the only thing that separates them, and this is it — 35 minus 10.
    """
    a = _ramp(24, 24, 10, 8).astype(np.uint8)             # 10..15
    a[6, 6] = 35                                          # so the range is exactly 25
    a[12, 12] = 30
    a[18, 6] = 35                                         # a tie at the global maximum
    return a


BUILDERS = {"peaks8": peaks8, "near16": near16, "wide32": wide32,
            "edm32": edm32, "flat8": flat8, "ramp8": ramp8, "bail25": bail25}


def digest(a):
    """The pixel digest the reference records, so the specimens cannot drift.

    Little-endian raw bytes in C order — the same bytes `tifffile` writes and the
    same ones `ij.io.Opener` hands to `getPixels()`, so the JS side computes this
    over the array it actually measured rather than over the file.
    """
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def write_synth():
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMENS:
        a = BUILDERS[name]()
        path = SYNTH / f"{name}.tif"
        import tifffile
        with tifffile.TiffWriter(path) as tw:
            tw.write(a, photometric="minisblack")
        print(f"{path.name:12s} {a.shape[1]}x{a.shape[0]} {a.dtype} "
              f"{a.min()}..{a.max()}  {digest(a)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")


def read_reference():
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run the jjs step first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def read_specimen(name):
    """The specimen as ij1 saw it, from the same file the reference opened."""
    import tifffile
    path = SYNTH / f"{name}.tif"
    if not path.exists():
        raise SystemExit(f"no specimen {path} — run --write-synth first")
    return tifffile.imread(path)


def pyfiji_row(row, plane):
    """Run PyFiji's `maximum_finder` for one reference row.

    Returns the same four observables the reference records, or a `note` naming the
    branch that refused. Kept here rather than in the test so `--compare` and
    `tests/test_find_maxima.py` cannot drift apart on how a row is driven.
    """
    from pyfiji.ij1 import maximum_finder as mfmod

    tol = float(row["tol"])
    out_type = mfmod.OUTPUT_TYPE_NAMES.index(
        {"SINGLE_POINTS": "Single Points", "IN_TOLERANCE": "Maxima Within Tolerance",
         "SEGMENTED": "Segmented Particles", "POINT_SELECTION": "Point Selection",
         "LIST": "List", "COUNT": "Count"}[row["out"]])
    roi = None if row["roi"] == "-" else tuple(int(v) for v in row["roi"].split(","))
    thr = mfmod.NO_THRESHOLD if row["thr"] == "-" else float(row["thr"])
    strict = row["strict"] == "true"
    excl = row["excl"] == "true"

    # `NOT RUN`, not a disagreement: the row's *precondition* cannot be built here.
    # `analyzeAndMarkMaxima:764` asks `imp.getRoi().contains(x,y)`, and ij1's
    # `OvalRoi` overrides `contains` where the base `Roi` answers for the bounding
    # box. PyFiji has only the base — `roi.py` carries the rectangle and names the
    # eleven subclasses as absent — so there is no object to hand the finder that would
    # make this row's question meaningful. Published and counted per ADR 0014, which
    # refuses to let a gap that removes rows read as agreement.
    if row["setup"] == "oval":
        return {"outcome": "NOT RUN", "note": "no OvalRoi: Roi.contains is the box"}

    previous = mfmod.EXCLUDE_ON_EDGES
    mfmod.EXCLUDE_ON_EDGES = row["static_excl"] == "true"
    try:
        finder = mfmod.MaximumFinder()
        if row["door"] == "getMaxima3":
            coords = finder.get_maxima(plane, tol, excl, roi=roi)
            out = None
        elif row["door"] == "getMaxima4":
            coords = finder.get_maxima(plane, tol, excl, strict, roi=roi)
            out = None
        else:
            out = finder.find_maxima(plane, tol, strict, thr, out_type, excl,
                                     row["is_edm"] == "true", roi=roi)
            coords = finder.xy_coordinates
    except mfmod.NotTranscribed as exc:
        return {"outcome": "REFUSED", "note": str(exc).split(":")[0]}
    finally:
        mfmod.EXCLUDE_ON_EDGES = previous

    observed = {"outcome": "OK"}
    if out is None:
        observed["out_md5"] = "-"
        observed["nonzero"] = "-"
    else:
        observed["out_md5"] = digest(out)
        observed["nonzero"] = str(int((out != 0).sum()))
    if coords is None:
        observed["npoints"] = "0"
        observed["coords_md5"] = "-"
    else:
        observed["npoints"] = str(len(coords))
        text = "".join(f"{x},{y} " for x, y in coords)
        observed["coords_md5"] = ("-" if not coords
                                  else hashlib.md5(text.encode()).hexdigest())
    return observed


def compare():
    """Diff PyFiji against every recorded cell, and say what it refused."""
    sys.path.insert(0, str(REPO / "src"))
    rows = read_reference()
    planes, seen = {}, {}
    for name in SPECIMENS:
        planes[name] = read_specimen(name)
        seen[name] = digest(planes[name])

    stale = {r["specimen"] for r in rows if seen.get(r["specimen"]) != r["in_md5"]}
    if stale:
        raise SystemExit(
            f"specimen digest disagrees with the reference for {sorted(stale)} — the "
            f"generator changed since the reference ran; re-run both steps")

    fields = ("outcome", "out_md5", "nonzero", "npoints", "coords_md5")
    bad, skipped = [], collections.Counter()
    for r in rows:
        got = pyfiji_row(r, planes[r["specimen"]])
        if got["outcome"] in ("REFUSED", "NOT RUN"):
            skipped[f'{got["outcome"]}: {got["note"]}'] += 1
            continue
        diff = [f for f in fields if str(r[f]) != str(got.get(f))]
        if diff:
            bad.append((r, got, diff))

    print(f"{len(rows)} reference rows: "
          f"{len(rows) - sum(skipped.values()) - len(bad)} agree, "
          f"{len(bad)} disagree, {sum(skipped.values())} not answerable")
    for reason, n in skipped.most_common():
        print(f"    {n:4d}  {reason}")
    for r, got, diff in bad[:25]:
        where = " ".join(f'{f}={r[f]!r}->{got.get(f)!r}' for f in diff)
        print(f'  {r["group"]:5s} {r["specimen"]:7s} {r["door"]:12s} '
              f'tol={r["tol"]:>3} strict={r["strict"]:>7} excl={r["excl"]:>5} '
              f'out={r["out"]:<15} thr={"y" if r["thr"] != "-" else "n"} '
              f'roi={r["roi"]:<10} edm={r["is_edm"]:>5}  {where}')
    if len(bad) > 25:
        print(f"  ... and {len(bad) - 25} more")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="write the six specimens under build/find-maxima-synth")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, row by row")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.compare:
        return compare()
    ap.print_help()


if __name__ == "__main__":
    sys.exit(main())
