"""What in the Python stack computes the affine TurboReg supplies — measured, per candidate.

[#84](https://github.com/aseeber/PyFiji/issues/84) is the ticket. `tools/turboreg_reference.js`
is the other half: it drives ij1 and TurboReg itself and writes
`docs/wayfinder/turboreg-probe.tsv` plus raw planes under `build/turboreg-probe/`. This
runs the Python candidates against those planes and writes
`docs/wayfinder/affine-fit-python.tsv`.

    python tools/affine_fit_survey.py --measure --port-mapping <run>/hel1_mapping.json
    python tools/affine_fit_survey.py            --port-mapping <run>/hel1_mapping.json
    python tools/affine_fit_survey.py --check    --port-mapping <run>/hel1_mapping.json

THE TICKET'S OWN CANDIDATE IS THE RIGHT ANSWER TO HALF THE QUESTION
==================================================================
#84 names `skimage.transform.AffineTransform.estimate` + `warp` as *the obvious candidate*.
`warp` is exactly right and `estimate` is not, and the reason is what the whole survey is
about: **`estimate` fits an affine to CORRESPONDENCES, and there are none.** TurboReg is
handed three landmark pairs that are equal — `(2iw, ih)` in both images, and so on — and
what it returns is the pairs after refinement. So the correspondence is TurboReg's *output*.
Feed `estimate` the plugin's inputs and it returns the identity, because the identity is the
exact affine through three coincident pairs; feed it TurboReg's outputs and it returns
TurboReg's answer, because three pairs determine an affine uniquely. Either way it has
computed nothing about the images. The `estimate` rows below are that, measured, so the
correction is falsifiable rather than argued.

The half `estimate` *is* the answer to is the **warp** — `smFRETChannelMapper` rebuilds 12
numbers out of `_mapping.json` and hands them straight back to TurboReg's `-transform`, and
that call is a three-pair affine and a resampling. `warp_*` below is that.

The other half — refining the landmarks — is an intensity-based registration, and the
Python stack's answer to it is not in `skimage.transform` at all.

WHAT EVERY CANDIDATE IS ASKED FOR, SO THAT TWO OF THEM CAN BE COMPARED
=====================================================================
Each returns `M`, a 2x3 matrix in **target-to-source** direction: for an output pixel at
target coordinate `x`, the sample is taken at source coordinate `M @ [x, 1]`. That is the
direction a resampler wants, and it is the direction TurboReg's own answer is already in —
`M @ [T_i, 1] == S_i`, since the warp maps `S_i` to `T_i`. So a candidate's recovered
landmarks are `M @ [T_i, 1]` and the error is in pixels, against numbers a third party
produced.

NOT `pystackreg`, AND THE REASON IS THE ONE #84 IS BUILT AROUND
==============================================================
`pystackreg` is the obvious pip install and it is **a port of TurboReg's own source** — its
own description says so. Using it would reach TurboReg's code by proxy, which is the single
step [ADR 0019](../docs/adr/0019-port-provenance.md) §1 and #84's own comment close by
choice. It is named here rather than omitted, because an unnamed candidate looks unexamined.
See `docs/wayfinder/affine-fit.md` for the second, independent reason that route stays shut.

IT DOES NOT RUN IN THE SUITE'S INTERPRETER, AND IT MUST NOT
===========================================================
`scipy`, `skimage`, `cv2` and `SimpleITK` are this tool's dependencies and **not PyFiji's** —
none of the four is in `pyproject.toml` and this ticket does not put them there, because what
a port imports is `CONTEXT.md`'s dependency sense 2 and belongs to the port. So this runs
under an interpreter that has them, and `tests/test_affine_fit.py` asserts the committed TSV
rather than importing any of it. That split is the reason the assertions survive on a checkout
with none of the four installed, which is every checkout that has not gone looking.

THE FIFTH CANDIDATE IS THE PORT'S OWN ANSWER, AND IT IS READ RATHER THAN RUN
============================================================================
[#130](https://github.com/aseeber/PyFiji/issues/130) added `--port-mapping`: a stage 1 run
directory's `hel1_mapping.json`, scored on the same three columns as the libraries. It is
**read** and never imported, which is the door
[ADR 0020](../docs/adr/0020-python-plugin-contract.md)'s #98 addendum §1 leaves open and the
same one `tools/smfret_reference.py --compare` goes through.

Its numbers are the `cv2` row's to every printed digit, and **that is the finding rather than
a redundancy**: the port takes #84's recommendation on #84's own recipe, so the two agreeing
says the port changed nothing it was not asked to. A fifth row that ever stops matching the
third is a port that has drifted, and nothing else here would notice.

THREE INPUTS ARE NOT IN THE CHECKOUT, AND THE SKIP IS A REFUSAL TO WRITE
========================================================================
`hel1.tif` is the plugin author's own test file, shared under a personal grant and not
committed — `CONTEXT.md`'s first fixture pattern. The six raw planes under
`build/turboreg-probe/` are the probe's output and `build/` is gitignored, so a checkout that
**has** the specimen and has not run `--measure` is the ordinary case rather than an edge one.
The port's mapping file is the third, and it is the same class: the port lives behind
`PYFIJI_FIXTURE_DIR` and is committed nowhere. **The cost is real and is taken on purpose** —
this survey used to be re-runnable by anyone holding the first two, and now it is not. That is
what having the port's own answer in a committed table costs, and it is cheaper than a fifth
row nobody could regenerate.

Without any of the three, this **skips and says why**, and the skip is a refusal to write *or*
to diff rather than a short reference. Every group but `landmark` needs those inputs — that one
reads the committed mapping and nothing else — so a run that emitted it alone would replace a
hundred committed rows with eleven and then report the difference as a divergence, which is
what the first version of this file did. `--check`
returns 0 and says nothing was checked, because that is the one honest answer when nothing
was measured. `missing_inputs()` is the whole guard and `main()` is the only caller;
`survey()` assumes both inputs and would raise rather than degrade.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = REPO / "docs" / "wayfinder"
PROBE_TSV = WAYFINDER / "turboreg-probe.tsv"
DUMP = REPO / "build" / "turboreg-probe"
OUT_TSV = WAYFINDER / "affine-fit-python.tsv"
MAPPING = WAYFINDER / "smfret-reference" / "hel1_mapping.json"
SPECIMEN = REPO / "hel1.tif"

#: The install this measures against — the same two jars `reference-run.md` records.
FIJI = pathlib.Path("C:/Utility/Fiji.app")
IJ_JAR = FIJI / "jars" / "ij-1.54p.jar"
TURBOREG_JAR = FIJI / "plugins" / "TurboReg_-2.0.1.jar"
JRE = FIJI / "java" / "win64" / "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64" / "jre"


# ---------------------------------------------------------------------------------------
# The reference the candidates answer to
# ---------------------------------------------------------------------------------------

def read_mapping():
    """The four `[x, y]` pairs and the two sizes out of the committed `_mapping.json`.

    `json` rather than a regex, and the fourth pair is kept: TurboReg returns a `double[4][2]`
    whatever the transformation, and the plugin writes all four. The fourth is `[0, 0]` and
    means nothing — `-affine` is three landmarks — so a reader that took `len(source points)`
    for the landmark count would get 4.
    """
    import json
    m = json.loads(MAPPING.read_text(encoding="utf-8"))
    return (np.array(m["source points"][:3], dtype=np.float64),
            np.array(m["target points"][:3], dtype=np.float64),
            int(m["image width"]), int(m["image height"]))


#: Everything `survey()` needs beyond the committed files. The specimen is per-machine by
#: licence; the five dumps are `build/`, which is gitignored — so a checkout that HAS the
#: specimen and has not run `--measure` is the ordinary case, not an edge one.
REQUIRED_DUMPS = ("warped_source_f32.raw", "warped_source_mask_f32.raw",
                  "warped_source_16.raw", "qc_blue.raw",
                  "overlap_mask_8.raw", "overlap_mask_16.raw")

#: `tools/check_sweep.py` reads this (#228). One entry per comparison this `--check` can
#: decline, as `<tag>: <what is not compared, and what would restore it>`. `missing_inputs`
#: above names four different ways to arrive here and they all decline the same comparison, so
#: the tag is one and the sentence it prints beside it is the one that says which.
DECLINES = (
    "fit: the committed affine-fit-python.tsv against a fresh survey -- pass --port-mapping, "
    "with the specimen and the five --measure dumps present",
)


def missing_inputs(port_mapping):
    """Why this cannot be measured here, or None when it can.

    One guard rather than four, and it returns the *sentence* rather than a boolean, for
    `tools/fixture.py`'s reason: *nothing is configured* and *the probe has not been run* are
    different failures wanting different fixes, and one boolean cannot say which.
    """
    if not SPECIMEN.exists():
        return (f"{SPECIMEN.name} is not in this checkout — it is the plugin author's own "
                f"test file, shared under a personal grant and deliberately not committed")
    absent = [n for n in REQUIRED_DUMPS if not (DUMP / n).exists()]
    if absent:
        return (f"{len(absent)} of {len(REQUIRED_DUMPS)} raw planes are absent under "
                f"{DUMP.relative_to(REPO).as_posix()} ({' '.join(absent)}) — that directory "
                f"is gitignored, so run --measure first")
    if port_mapping is None:
        return ("no --port-mapping, so the fifth candidate cannot be scored. It is the "
                "ported plugin's own answer read off the file it wrote, so it needs a stage "
                "1 run directory: tools/smfret_port_run.py --plugins <imagej dir>/plugins "
                "--input hel1.tif --out <a directory> --stage 1, then point this at that "
                "directory's hel1_mapping.json")
    if not pathlib.Path(port_mapping).is_file():
        return (f"--port-mapping names no file: {port_mapping}. It wants a stage 1 run "
                f"directory's hel1_mapping.json, not the committed reference's")
    return None


def probe_rows():
    """`turboreg-probe.tsv` as `{(group, subject, key): value}`."""
    if not PROBE_TSV.exists():
        return {}
    out = {}
    for line in PROBE_TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if not line:
            continue
        g, s, k, v = ([*line.split("\t"), "", "", "", ""])[:4]
        out[(g, s, k)] = v
    return out


def pyfiji():
    """Put PyFiji's own transcriptions on the path and hand back `pyfiji.ij1`.

    One place rather than three `sys.path.insert` calls: the survey reaches into `src/`
    from `preprocess`, from `overlap_mask` and from the QC comparison, and a checkout that
    has PyFiji installed rather than checked out should not get a different answer from one
    that does. `insert(0, ...)` so the working tree wins over an installed wheel — this
    measures **this** tree's transcriptions, which is the whole claim the digests support.
    """
    import importlib
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))
    return importlib.import_module("pyfiji.ij1")


def sha256(a: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def as_short_false(a: np.ndarray) -> np.ndarray:
    """`ImageProcessor.convertToShort(false)` on a float plane — TypeConverter.java:180-186.

    `doScaling` false, so `value = pixels32[i]`, both clamps AFTER (there is no multiply to
    be before), then `(short)(value + 0.5)` — round-half-up and a truncating narrowing cast,
    which for a non-negative clamped value is `floor(v + 0.5)`. `pyfiji.ij1.type_converter`
    is the transcription and carries the citation; this is the two lines of it this survey
    needs, spelled out rather than imported, so that the comparison does not depend on
    PyFiji being right about the thing being compared.
    """
    v = np.clip(a, 0.0, 65535.0)
    return np.floor(v + 0.5).astype(np.uint16)


# ---------------------------------------------------------------------------------------
# Affine bookkeeping — one direction, named once
# ---------------------------------------------------------------------------------------

def landmarks_of(M, target_points):
    """`M @ [T_i, 1]` — where a candidate says each target landmark came from."""
    T = np.hstack([target_points, np.ones((len(target_points), 1))])
    return (M @ T.T).T


def matrix_through(source_points, target_points):
    """The exact 2x3 target-to-source affine through three pairs.

    Three pairs determine an affine uniquely, so this is a linear solve rather than a fit —
    `np.linalg.solve` on a 3x3, no least squares, no residual. It is what
    `AffineTransform.estimate` reduces to at exactly three correspondences, and having it
    here in four lines is what lets the `estimate` rows below be checked against something
    that cannot itself be wrong in an interesting way.
    """
    T = np.hstack([np.asarray(target_points, float), np.ones((3, 1))])
    S = np.asarray(source_points, float)
    return np.linalg.solve(T, S).T


def source_coords(M, shape):
    """`M @ [x, 1]` for every output pixel — the sampling grid, as `(sx, sy)`.

    `(x, y)` throughout, matching TurboReg's landmarks and `AffineTransform`'s convention,
    while `map_coordinates` takes `(row, col)` — so the two rows of `M` are handed over
    swapped rather than the arrays being transposed. Doing it the other way silently
    transposes the shear terms and leaves translation looking right, which is the version
    that passes a visual check.
    """
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    return (M[0, 0] * xx + M[0, 1] * yy + M[0, 2],
            M[1, 0] * xx + M[1, 1] * yy + M[1, 2])


def resample(source, M, shape, order=3, prefilter=True, mode="reflect"):
    """Sample `source` at `M @ [x, 1]`, and say where the sample was in frame.

    **`mode` is the spline's boundary condition and it decides bytes**, which is not obvious
    because nothing here samples anywhere near an edge on purpose: a cubic B-spline's
    *prefilter* is a whole-image recursive filter, so the boundary assumption propagates
    inward. `"reflect"` — scipy's whole-sample symmetric, and the convention Unser's spline
    papers use — is what TurboReg's output agrees with, to 4e-06 counts. `"constant"` and
    `"mirror"` are 0.104 counts out in the interior, and the default of the obvious
    higher-level call is worse than either; see the `warp` group.
    """
    from scipy import ndimage
    h, w = shape
    sx, sy = source_coords(M, shape)
    out = ndimage.map_coordinates(source.astype(np.float64), [sy, sx],
                                  order=order, mode=mode, cval=0.0, prefilter=prefilter)
    inside = (sx >= 0) & (sx <= w - 1) & (sy >= 0) & (sy <= h - 1)
    return out, inside


def turboreg_mask(M, shape):
    """Where TurboReg's returned second slice is 1 — `rint` of the sample, in frame.

    The page says the source mask is warped by nearest-neighbour interpolation and that
    *"the data outside the initial image frames are considered as irrelevant"*, which leaves
    one thing open that a port has to get right: whether *nearest* is the rounded coordinate
    or the containing pixel. Measured against the real second slice over 131072 pixels, it is
    the rounded one, and the three plausible neighbours are not close — `floor` disagrees on
    254 pixels and the exact in-frame test on 490. `np.rint` is banker's rounding and the
    coordinates that land exactly on .5 here are none, so the tie rule is unmeasured; a port
    on other data should pin it.
    """
    h, w = shape
    sx, sy = source_coords(M, shape)
    return ((np.rint(sx) >= 0) & (np.rint(sx) <= w - 1)
            & (np.rint(sy) >= 0) & (np.rint(sy) <= h - 1))


def turboreg_warp(source, M, shape):
    """The whole substitution for `-transform ... -affine` + `getTransformedImage`.

    Four lines, and they are bit-identical to TurboReg through `convertToShort(false)` on
    every pixel of the reference specimen. The zeroing is not cosmetic: `mode="reflect"`
    extrapolates outside the frame and TurboReg writes 0 there, so without it the plane
    disagrees by up to 29 counts in the corner the mask excludes.
    """
    warped, _ = resample(source, M, shape, order=3, prefilter=True, mode="reflect")
    mask = turboreg_mask(M, shape)
    return np.where(mask, warped, 0.0), mask


def gray8_of(plane16):
    """`convertToGray8` on a 16-bit plane, with the display range it scaled by.

    `smFRETChannelMapper:325-334` hands `transformedSource` straight to
    `ImageConverter.convertToGray8`, and **nothing in the plugin sets a display range** — so
    `findMinAndMax` reads it off this plane's own extremes and the cast scales by
    `256/(hi-lo+1)`.

    **The range is returned rather than left inside, because it is the whole mechanism
    [#125](https://github.com/aseeber/PyFiji/issues/125) measures.** One count of movement in
    one extreme pixel changes the divisor and therefore every pixel of the output — which
    makes the 8-bit channel *more* sensitive to the fit than the 16-bit plane it came from,
    and not less. A caller that only digested the output would see the amplification and have
    no way to say where it came from.
    """
    pyfiji()
    from pyfiji.ij1 import image_converter, image_plus

    imp = image_plus.ImagePlus("qc blue", plane16)
    lo, hi = imp.display_range()                           # before the cast reads it too
    image_converter.ImageConverter(imp).convert_to_gray8()
    return imp.plane(), lo, hi


# ---------------------------------------------------------------------------------------
# The candidates for the FIT
# ---------------------------------------------------------------------------------------

def fit_skimage_estimate(source, target, initial):
    """`AffineTransform.estimate` on the plugin's own inputs — the ticket's candidate.

    The plugin hands TurboReg three pairs that are **equal**, so this is `estimate` on three
    coincident correspondences and the answer is the identity. It never reads a pixel; both
    images are arguments here only so that every candidate has one signature.
    """
    from skimage.transform import AffineTransform
    t = AffineTransform()
    ok = t.estimate(initial, initial)
    return (t.params[:2] if ok else np.eye(3)[:2]), {"read_pixels": "no"}


#: How much of the target frame the hand-rolled fit's residual leaves out, in full-resolution
#: pixels. See `fit_least_squares` — it is a *constant* evaluation region, which is the point.
BORDER = 16


def fit_least_squares(source, target, initial, levels=4):
    """The paper's description, implemented: mean square, a pyramid, Marquardt-Levenberg.

    Thevenaz, Ruttimann & Unser 1998 is what TurboReg's own page names as the algorithm, and
    its abstract is a specification — *"minimizes the mean square difference of intensities
    between a reference and a test data set ... based on a coarse-to-fine strategy (pyramid
    approach), and performs minimization according to a new variation of the iterative
    Marquardt-Levenberg algorithm"*. `scipy.optimize.least_squares(method="lm")` is
    Marquardt-Levenberg over the residual vector, a Gaussian-smoothed `ndimage.zoom` is the
    pyramid, and `map_coordinates(order=3)` is the cubic-spline interpolation TurboReg's page
    says `-align` always gets.

    Here as a demonstration that the published description is implementable from the
    published description, not as a tuned competitor to the two libraries below.

    **Translation scales with the level and the linear part does not**, which is the only
    arithmetic here that is easy to get wrong: at a half-size level the same rotation is the
    same rotation and the same shift is half the shift.

    THE EVALUATION REGION IS FIXED, AND THE FIRST VERSION'S WAS NOT
    ==============================================================
    TurboReg's page says *"the data outside the initial image frames are considered as
    irrelevant"*, and the obvious way to honour that inside `least_squares` is to multiply
    the residual by an in-frame flag — the residual vector has to keep its length, so the
    excluded pixels become zeros. **That is a biased objective**: a pixel pushed out of frame
    contributes 0 where it contributed something positive, so the fit is paid to slide the
    source off the edge. Instead the residual is taken over a fixed interior crop with
    `mode="nearest"`, so every evaluation weighs the same pixels and nothing can be gained by
    leaving.

    Measured, the bias was worth 0.017 px here and the honest version is barely different —
    which is its own finding, and the reason the row this produces is not the one to read
    first. What the fix buys is that the number means something.
    """
    from scipy import ndimage
    from scipy.optimize import least_squares

    M = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    n_eval = 0
    for level in range(levels - 1, -1, -1):
        f = 1.0 / (1 << level)
        if level == 0:
            src, tgt = source.astype(np.float64), target.astype(np.float64)
        else:
            sigma = float(level)
            src = ndimage.zoom(ndimage.gaussian_filter(source.astype(np.float64), sigma),
                               f, order=1)
            tgt = ndimage.zoom(ndimage.gaussian_filter(target.astype(np.float64), sigma),
                               f, order=1)
        lh, lw = tgt.shape
        b = max(2, int(round(BORDER * f)))
        yy, xx = np.mgrid[b:lh - b, b:lw - b].astype(np.float64)
        sub = tgt[b:lh - b, b:lw - b]

        def residual(p, src=src, sub=sub, yy=yy, xx=xx):
            nonlocal n_eval
            n_eval += 1
            Ml = p.reshape(2, 3)
            sx = Ml[0, 0] * xx + Ml[0, 1] * yy + Ml[0, 2]
            sy = Ml[1, 0] * xx + Ml[1, 1] * yy + Ml[1, 2]
            warped = ndimage.map_coordinates(src, [sy, sx], order=3, mode="nearest")
            return (warped - sub).ravel()

        start = M.copy()
        start[:, 2] *= f                                   # the translation, at this level
        got = least_squares(residual, start.ravel(), method="lm", xtol=1e-12, ftol=1e-12)
        M = got.x.reshape(2, 3).copy()
        M[:, 2] /= f                                       # ...and back to full resolution
    return M, {"read_pixels": "yes", "n_residual_evals": n_eval, "levels": levels}


def fit_opencv_ecc(source, target, initial):
    """`cv2.findTransformECC(MOTION_AFFINE)` — the same class of transform, another criterion.

    ECC maximises a zero-mean normalised correlation (Evangelidis & Psarakis) rather than
    minimising a mean square, so it is **not** the paper's objective and is invariant to
    contrast changes the paper's is not. Included because it is the answer a reader arrives
    at from the OpenCV side, and because a candidate that disagrees for a reason that is
    named is worth more than one that is left out.

    `warpAffine`'s matrix is target-to-source already, which is the direction everything
    here is in, so no inversion is needed and none is done.
    """
    import cv2
    warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 500, 1e-10)
    cc, warp = cv2.findTransformECC(
        target.astype(np.float32), source.astype(np.float32),
        warp, cv2.MOTION_AFFINE, criteria, None, 5)
    return warp.astype(np.float64), {"read_pixels": "yes", "ecc": round(float(cc), 6)}


def fit_simpleitk(source, target, initial):
    """SimpleITK: `MeanSquares` + `AffineTransform` + a shrink-factor pyramid.

    The closest off-the-shelf match to the paper's three properties at once, and the reason
    it is here rather than only the hand-rolled fit: an answer that two independent
    implementations of the same objective agree on is a property of the objective.

    ITK's transform maps **fixed to moving**, which is already target-to-source, and its
    parameters are in physical space — identical to index space here, since both planes are
    unit-spaced and origin-zero.
    """
    import SimpleITK as sitk
    fixed = sitk.GetImageFromArray(target.astype(np.float32))
    moving = sitk.GetImageFromArray(source.astype(np.float32))
    R = sitk.ImageRegistrationMethod()
    R.SetMetricAsMeanSquares()
    R.SetInterpolator(sitk.sitkBSpline)
    R.SetOptimizerAsRegularStepGradientDescent(4.0, 1e-8, 600,
                                               gradientMagnitudeTolerance=1e-10)
    R.SetOptimizerScalesFromPhysicalShift()
    R.SetShrinkFactorsPerLevel([4, 2, 1])
    R.SetSmoothingSigmasPerLevel([2, 1, 0])
    R.SmoothingSigmasAreSpecifiedInPhysicalUnitsOn()
    R.SetInitialTransform(sitk.AffineTransform(2), inPlace=False)
    out = R.Execute(fixed, moving)
    a = np.array(out.GetParameters(), dtype=np.float64)
    # ITK writes (row-major 2x2, then translation) in (x, y) index order here, because
    # GetImageFromArray puts the numpy last axis first.
    M = np.array([[a[0], a[1], a[4]], [a[2], a[3], a[5]]])
    return M, {"read_pixels": "yes",
               "stop": R.GetOptimizerStopConditionDescription(),
               "iterations": R.GetOptimizerIteration()}


#: The fifth candidate's name in the `fit` group. Not a library, which is the point.
PORT_SUBJECT = "the port's _mapping.json"


def fit_from_port_mapping(path):
    """The ported plugin's own answer, **read off the file it wrote**.

    [#130](https://github.com/aseeber/PyFiji/issues/130)'s fifth candidate, and the one that
    is not a library. It exists so the port's fit is scored on `survey`'s own three columns
    beside the others rather than trusted alone — a port that quietly changed the recipe, swapped
    the two channels, or derived its landmarks from the recorded width instead of the cropped
    one moves numbers here that nothing else in this repository would notice.

    **Reading the file is what keeps this permitted.**
    [ADR 0020](../docs/adr/0020-python-plugin-contract.md)'s #98 addendum §1 forbids anything
    committed from importing the port; a comparison over an *output* is the same door
    `tools/smfret_reference.py --compare` goes through, and for the same reason.

    It reads no pixels — the port did, three functions up its own call chain — so
    `read_pixels` says so rather than saying `no`, which would put it beside
    `skimage.estimate` and mean the opposite thing.
    """
    def fit(source, target, initial):
        import json
        m = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        return matrix_through(m["source points"][:3], m["target points"][:3]), \
            {"read_pixels": "the port did"}
    return fit


FIT_CANDIDATES = [
    ("skimage.AffineTransform.estimate", fit_skimage_estimate),
    ("scipy.least_squares(lm)+pyramid", fit_least_squares),
    ("cv2.findTransformECC(AFFINE)", fit_opencv_ecc),
    ("SimpleITK.MeanSquares+affine", fit_simpleitk),
]


# ---------------------------------------------------------------------------------------
# The survey
# ---------------------------------------------------------------------------------------

class Rows:
    def __init__(self):
        self.rows = [("group", "subject", "key", "value")]

    def __call__(self, group, subject, key, value):
        self.rows.append((group, subject, key, str(value)))

    def text(self):
        return "".join("\t".join(r) + "\n" for r in self.rows)


def ij1_average_and_split():
    """Stage 1's preprocessing, through **PyFiji's own transcriptions**.

    `opener.open_image` then `ZProjector` at `AVG_METHOD` over slices 1..30, then the two
    crops — every line of `smFRETChannelMapper:213-132` that is not TurboReg's. The point of
    running it here rather than reading `average_*.raw` off the probe is that the digests can
    then be **compared**, which turns "PyFiji has ZProjector" into a measurement on this
    specimen.
    """
    pyfiji()
    from pyfiji.ij1 import opener, z_projector as zp

    imp = opener.open_image(str(SPECIMEN))
    p = zp.ZProjector()
    p.set_image(imp)
    p.method = zp.AVG_METHOD
    p.set_start_slice(1)                                   # smFRETChannelMapper :222
    p.set_stop_slice(30)
    p.do_projection(True)
    avg = p.proj_image.plane()

    hw = avg.shape[1] // 2                                 # :124
    return avg, avg[:, :hw].copy(), avg[:, hw:].copy()       # target left, source right


def survey(port_mapping):
    row = Rows()
    probe = probe_rows()
    src_pts, tgt_pts, w, h = read_mapping()

    # -- landmark: what the committed reference says, on any checkout --------------------
    row("landmark", "turboreg", "source_points", " ".join(f"{x},{y}" for x, y in src_pts))
    row("landmark", "turboreg", "target_points", " ".join(f"{x},{y}" for x, y in tgt_pts))
    M_ref = matrix_through(src_pts, tgt_pts)
    for i in range(2):
        row("landmark", "turboreg", f"M{i}", " ".join(f"{v:.12g}" for v in M_ref[i]))
    # The displacement is the whole size of the problem, and it is worth one row: a port
    # that got the direction backwards would be wrong by twice this and look plausible.
    shift = src_pts - tgt_pts
    row("landmark", "turboreg", "landmark_shift_px",
        " ".join(f"{dx:+.4f},{dy:+.4f}" for dx, dy in shift))
    row("landmark", "turboreg", "max_shift_px", f"{np.abs(shift).max():.4f}")
    # `estimate` on TurboReg's OUTPUT reproduces the exact matrix, which is the other half
    # of the correction: the tool is right and the input the plugin has is wrong for it.
    from skimage.transform import AffineTransform
    t = AffineTransform()
    t.estimate(tgt_pts, src_pts)
    row("landmark", "skimage.estimate(on turboreg's output)", "max_abs_diff_vs_solve",
        f"{np.abs(t.params[:2] - M_ref).max():.3e}")
    t2 = AffineTransform()
    t2.estimate(tgt_pts, tgt_pts)
    row("landmark", "skimage.estimate(on the plugin's input)", "is_identity",
        bool(np.allclose(t2.params[:2], np.eye(3)[:2])))
    row("landmark", "skimage.estimate(on the plugin's input)", "recovered_shift_px",
        f"{np.abs(landmarks_of(t2.params[:2], tgt_pts) - tgt_pts).max():.4f}")

    # -- preprocess: PyFiji's ZProjector against ij1's own digests -----------------------
    avg, target, source = ij1_average_and_split()
    for name, plane in (("average", avg), ("average_target", target),
                        ("average_source", source)):
        mine = sha256(plane)
        theirs = probe.get(("fit", name, "sha256"))
        row("preprocess", name, "pyfiji_sha256", mine)
        row("preprocess", name, "ij1_sha256", theirs or "NO PROBE")
        row("preprocess", name, "agree",
            "no probe" if theirs is None else ("yes" if mine == theirs else "NO"))

    # -- warp: the resampling half, against TurboReg's own float32 -----------------------
    f32 = DUMP / "warped_source_f32.raw"
    turbo = np.fromfile(f32, dtype="<f4").reshape(source.shape).astype(np.float64)
    mask = np.fromfile(DUMP / "warped_source_mask_f32.raw",
                       dtype="<f4").reshape(source.shape) > 0.5
    shape = source.shape
    ref16 = as_short_false(turbo)

    # -- the mask's rule, before anything that depends on it ------------------------
    sx, sy = source_coords(M_ref, shape)
    h_, w_ = shape
    rules = {
        "rint(coord) in frame": turboreg_mask(M_ref, shape),
        "floor(coord) in frame": ((np.floor(sx) >= 0) & (np.floor(sx) <= w_ - 1)
                                  & (np.floor(sy) >= 0) & (np.floor(sy) <= h_ - 1)),
        "coord in frame": (sx >= 0) & (sx <= w_ - 1) & (sy >= 0) & (sy <= h_ - 1),
    }
    row("warp", "turboreg", "mask_true_px", int(mask.sum()))
    for name, cand in rules.items():
        row("warp", f"mask rule: {name}", "true_px", int(cand.sum()))
        row("warp", f"mask rule: {name}", "disagreeing_px", int((cand != mask).sum()))

    # -- the resampling, one row per candidate recipe --------------------------------
    #
    # `in_mask` is the only region reported, because the mask rule above is settled and
    # TurboReg writes 0 outside it. What separates the recipes is the SPLINE BOUNDARY
    # CONDITION, which is invisible until it is swept: nothing here samples near an
    # edge, and a cubic B-spline's prefilter is a whole-image recursive filter, so the
    # assumption made at the border propagates into the middle of the plane.
    for label, kw in (
            ("map_coordinates order=3 mode=reflect", dict(order=3, mode="reflect")),
            ("map_coordinates order=3 mode=mirror", dict(order=3, mode="mirror")),
            ("map_coordinates order=3 mode=constant", dict(order=3, mode="constant")),
            ("map_coordinates order=3 prefilter=False",
             dict(order=3, mode="reflect", prefilter=False)),
            ("map_coordinates order=1", dict(order=1, mode="reflect")),
            ("map_coordinates order=0", dict(order=0, mode="reflect"))):
        got, _ = resample(source, M_ref, shape, **kw)
        got = np.where(mask, got, 0.0)
        d = np.abs(got - turbo)
        row("warp", label, "in_mask.max_abs_diff", f"{d[mask].max():.6g}")
        row("warp", label, "in_mask.rms_diff", f"{np.sqrt((d[mask] ** 2).mean()):.6g}")
        # The number a port is judged on: `convertToShort(false)` rounds to an integer,
        # so a sub-half-count difference is a difference that never lands. Over the
        # WHOLE plane, since the mask decides the rest and the mask is now settled.
        mism = int((as_short_false(got) != ref16).sum())
        row("warp", label, "convertToShort_mismatched_px", mism)

    # `skimage.transform.warp` is #84's named candidate, and it is the one recipe here
    # whose `mode` argument changes nothing: a 2-D affine takes its fast path, which
    # interpolates by cubic CONVOLUTION rather than by the interpolating B-spline the
    # rows above use. Swept anyway, so the row is a measurement and not an assertion.
    from skimage.transform import AffineTransform, warp as sk_warp
    tform = AffineTransform(matrix=np.vstack([M_ref, [0.0, 0.0, 1.0]]))
    for m in ("constant", "symmetric", "reflect", "edge"):
        got = np.where(mask, sk_warp(source.astype(np.float64), tform, order=3,
                                     mode=m, cval=0.0, preserve_range=True), 0.0)
        d = np.abs(got - turbo)
        row("warp", f"skimage.warp order=3 mode={m}", "in_mask.max_abs_diff",
            f"{d[mask].max():.6g}")
        row("warp", f"skimage.warp order=3 mode={m}", "convertToShort_mismatched_px",
            int((as_short_false(got) != ref16).sum()))

    # -- the QC image, which is #84's own second check --------------------------------
    #
    # *"The QC image is a second, weaker check: a two-colour merge whose alignment is
    # visible by eye."* By eye is not a column, but the merge's two channels are: red is
    # `convertToGray8(averageImageTarget)` and blue is `convertToGray8(transformedSource)`
    # (`smFRETChannelMapper:325-334`), and the probe dumped ij1's own blue. Weaker than
    # §3's comparison in the ticket's sense, because a conversion stands between the warp
    # and the file — though NOT because that conversion discards range, which is what this
    # comment used to say and what the `qc` group below measured as false. Stronger in one
    # sense the ticket did not claim: it is the only row here that exercises the display
    # range `convertToGray8` scales by, which nothing upstream sets and `findMinAndMax`
    # therefore decides.
    mine, lo, hi = gray8_of(as_short_false(turboreg_warp(source, M_ref, shape)[0]))
    # `ij8` rather than `theirs`: the loop above already binds a `theirs` for a digest
    # string, and the `qc` group at the bottom reads this one long after that loop has
    # ended. Two spellings for two kinds of thing, so the shadowing cannot be misread.
    ij8 = np.fromfile(DUMP / "qc_blue.raw", dtype="<u1").reshape(shape)
    row("warp", "qc_blue convertToGray8", "pyfiji_sha256", sha256(mine))
    row("warp", "qc_blue convertToGray8", "ij1_sha256", sha256(ij8))
    row("warp", "qc_blue convertToGray8", "disagreeing_px", int((mine != ij8).sum()))
    # The divisor, under the map that produced ij1's own file — the control every `qc` row
    # below is read against. It is committed here rather than recomputed by a reader,
    # because "52" is the number the whole finding turns on.
    row("warp", "qc_blue convertToGray8", "display_min", int(lo))
    row("warp", "qc_blue convertToGray8", "display_max", int(hi))

    # -- the recipe, end to end ------------------------------------------------------
    got, got_mask = turboreg_warp(source, M_ref, shape)
    row("warp", "turboreg_warp()", "mask_disagreeing_px", int((got_mask != mask).sum()))
    row("warp", "turboreg_warp()", "float32_max_abs_diff",
        f"{np.abs(got - turbo).max():.6g}")
    row("warp", "turboreg_warp()", "convertToShort_mismatched_px",
        int((as_short_false(got) != ref16).sum()))
    row("warp", "turboreg_warp()", "plane_px", int(turbo.size))
    # ...and against ij1's own 16-bit plane rather than against our rounding of its
    # float32, which is a different claim and the one the plugin's next stage consumes.
    ij16 = np.fromfile(DUMP / "warped_source_16.raw", dtype="<u2").reshape(shape)
    row("warp", "turboreg_warp()", "vs_ij1_convertToShort_mismatched_px",
        int((as_short_false(got) != ij16).sum()))

    # -- overlap: createOverlapMask, both arms, entirely in PyFiji -----------------------
    for bits in (8, 16):
        raw = DUMP / f"overlap_mask_{bits}.raw"
        ij = np.fromfile(raw, dtype="<u1" if bits == 8 else "<u2").reshape(source.shape)
        mine = overlap_mask(bits, M_ref, w, h)
        row("overlap", f"{bits}-bit", "ij1_ones", int((ij == 1).sum()))
        row("overlap", f"{bits}-bit", "pyfiji_ones", int((mine == 1).sum()))
        row("overlap", f"{bits}-bit", "disagreeing_px", int((mine != ij).sum()))
        row("overlap", f"{bits}-bit", "pyfiji_sha256", sha256(mine))
        row("overlap", f"{bits}-bit", "ij1_sha256", sha256(ij))

    # -- fit: the refinement half --------------------------------------------------------
    #
    # Three columns per candidate, and the third is the one that decides anything.
    #
    #   * the landmark error, against numbers a third party produced;
    #   * the MEAN SQUARE the candidate's answer achieves, on one common objective, with
    #     TurboReg's own answer scored on the same scale. That column is what says whether a
    #     landmark difference is a worse fit or a flat optimum, and here it says flat;
    #   * how far the 199 spots of the committed reference MOVE under the candidate's map
    #     instead of TurboReg's. That is the only one of the three in the units the port is
    #     judged in, because a map is not an output — it is an input to stage 2.
    mse = objective(source, target)
    spots = reference_spots()
    row("fit", "turboreg", "mean_square", f"{mse(M_ref):.6f}")
    row("fit", "identity", "mean_square", f"{mse(np.array([[1., 0, 0], [0, 1., 0]])):.6f}")
    row("fit", "-", "reference_spots", len(spots))

    initial = tgt_pts.copy()                               # the plugin's own start, :266-268
    candidates = [*FIT_CANDIDATES, (PORT_SUBJECT, fit_from_port_mapping(port_mapping))]
    fits = []                                              # (name, M), for the `qc` group
    for name, fn in candidates:
        try:
            M, extra = fn(source, target, initial)
        except Exception as exc:
            row("fit", name, "THREW", f"{type(exc).__name__}: {exc}")
            continue
        fits.append((name, M))
        got = landmarks_of(M, tgt_pts)
        err = np.abs(got - src_pts)
        row("fit", name, "recovered_source_points",
            " ".join(f"{x:.6f},{y:.6f}" for x, y in got))
        row("fit", name, "max_landmark_error_px", f"{err.max():.6f}")
        row("fit", name, "rms_landmark_error_px", f"{np.sqrt((err ** 2).mean()):.6f}")
        row("fit", name, "mean_square", f"{mse(M):.6f}")
        row("fit", name, "beats_turboregs_mean_square", bool(mse(M) < mse(M_ref)))
        moved = np.linalg.norm(landmarks_of(M, spots) - landmarks_of(M_ref, spots), axis=1)
        row("fit", name, "spot_displacement_px.max", f"{moved.max():.6f}")
        row("fit", name, "spot_displacement_px.median", f"{np.median(moved):.6f}")
        for k, v in extra.items():
            row("fit", name, k, v)

    # -- qc: the same blue channel again, under each candidate's own map ------------------
    #
    # [#125](https://github.com/aseeber/PyFiji/issues/125) asked whether `convertToGray8`
    # quantises a re-fit's difference away, on the reading that an 8-bit cast throws away
    # most of a 16-bit range. It cannot: the plane occupies 0..52 counts, so the cast is a
    # 4.83x gain and consecutive values land four or five bytes apart.
    #
    # **What the ladder measures instead is `display_max`, and the answer is per candidate
    # rather than per conversion.** Read it downwards. The mask moves by a handful of
    # pixels and the float32 warp by a fraction of a count for every candidate; the 16-bit
    # plane moves by a few per cent of its area. Then the last two rows either agree with
    # the 16-bit count exactly — the candidate kept the plane's maximum, so the divisor is
    # unchanged and the cast passed the difference straight through — or saturate, because
    # a maximum one count lower makes `256/(hi-lo+1)` a different number for every pixel.
    # Whether a given candidate does the first or the second is what these rows are for,
    # and assuming it from any one of them is the mistake this group exists to prevent.
    #
    # **This is the QC image's own row and not a restatement of `fit`'s.** The two are in
    # different units: `spot_displacement_px` prices what stage 2 consumes, `disagreeing_px`
    # what somebody looking at the picture sees. #120 §2 already found the fit's own two
    # rules ranking the candidates in opposite orders, so whether a third rule agrees with
    # either is a thing to read off the table rather than to assume.
    for name, M in fits:
        warped, wmask = turboreg_warp(source, M, shape)
        short16 = as_short_false(warped)
        mine, lo, hi = gray8_of(short16)
        # `int16` rather than the two `uint8`s: `a - b` on unsigned wraps, and a 2-count
        # difference would come back as 254 without ever raising anything.
        d = np.abs(mine.astype(np.int16) - ij8.astype(np.int16))
        row("qc", name, "mask_disagreeing_px", int((wmask != mask).sum()))
        row("qc", name, "float32_max_abs_diff", f"{np.abs(warped - turbo).max():.6g}")
        row("qc", name, "convertToShort_mismatched_px", int((short16 != ij16).sum()))
        row("qc", name, "display_min", int(lo))
        row("qc", name, "display_max", int(hi))
        row("qc", name, "pyfiji_sha256", sha256(mine))
        row("qc", name, "disagreeing_px", int((mine != ij8).sum()))
        row("qc", name, "max_abs_diff", int(d.max()))
        row("qc", name, "mean_abs_diff", f"{d.mean():.6g}")

    return row


#: `smFRETSpotFinder.edgeMargin`'s declared default, and the reference ran at it.
EDGE_MARGIN = 5


def overlap_mask(bits, M, width, height):
    """`smFRETSpotFinder.createOverlapMask`, :140-166, in PyFiji and numpy.

    Every ij1 step is a transcription this repository already had — `image_calculator.run`
    for `"add create"`, `image_processor.threshold` for the `(short)255` that is not 65535,
    `image_processor.multiply` for the clamp — and the one step that was TurboReg's is
    `turboreg_warp`. So this function existing at all is the ticket's answer to *"what
    replaces it"*, assembled rather than argued.

    Run on **both** bit depths, because the method's own comment says the two behave
    differently and blames the float32 round trip. If PyFiji reproduces ij1 on both arms
    then the divergence is transcribed too, wherever it comes from.
    """
    pyfiji()
    from pyfiji.ij1 import image_calculator, image_plus, image_processor, type_converter

    dtype = np.uint8 if bits == 8 else np.uint16
    kind = image_plus.GRAY8 if bits == 8 else image_plus.GRAY16
    mask = np.zeros((height, width), dtype=dtype)          # IJ.createImage(..., black)
    hw, m = width // 2, EDGE_MARGIN
    mask[m:height - m, m:hw - m] = 100                     # :151
    mask[m:height - m, hw + m:width - m] = 100             # :152

    target_half = mask[:, :hw]                             # splitImagePlus, :127-128
    source_half = mask[:, hw:]                             # :131-132

    warped, _ = turboreg_warp(source_half.astype(np.float64), M, source_half.shape)
    short16 = type_converter.convert_to_short(
        image_processor.Plane(warped.astype(np.float32), image_plus.GRAY32), False)  # :184

    total = image_calculator.run(                          # :157
        image_plus.ImagePlus("t", target_half.copy()),
        image_plus.ImagePlus("s", short16.pixels), "add create")
    plane = image_processor.Plane(total.plane(), kind)
    plane = image_processor.threshold(plane, 190)          # :161
    plane = image_processor.multiply(plane, 1.0 / 255.0)   # :162
    return plane.pixels


def objective(source, target, border=BORDER):
    """One mean-square, so that four answers can be scored on the same scale.

    Deliberately **not** any candidate's own metric — SimpleITK normalises differently, ECC
    optimises something else entirely, and a candidate reporting its own final score answers
    a different question each time. Same interior crop, same cubic interpolation, same edge
    mode as `fit_least_squares`, applied to every matrix including TurboReg's.

    **It is not TurboReg's objective either, and the `beats_turboregs_mean_square` column has
    to be read with that in front of it.** TurboReg's own criterion is over its own crop, its
    own spline basis and its own mask, none of which are reachable without reading its source
    — so a `True` there says *this* mean square is lower, and says nothing about whether
    TurboReg converged on its own. What it is evidence for is the only claim it is used for:
    that the criterion is FLAT at the scale the candidates disagree on. Three answers spread
    over 0.27 px sit within 0.6% of each other here, which is what makes "reproduce the
    landmarks to N decimals" the wrong bar and `spot_displacement_px` the right one.
    """
    from scipy import ndimage
    h, w = target.shape
    yy, xx = np.mgrid[border:h - border, border:w - border].astype(np.float64)
    sub = target[border:h - border, border:w - border].astype(np.float64)
    src = source.astype(np.float64)

    def score(M):
        # Not `source_coords`: that one spans the whole plane and this objective is over the
        # interior crop, so the two grids are genuinely different and sharing one would mean
        # threading an offset no other caller wants.
        sx = M[0, 0] * xx + M[0, 1] * yy + M[0, 2]
        sy = M[1, 0] * xx + M[1, 1] * yy + M[1, 2]
        warped = ndimage.map_coordinates(src, [sy, sx], order=3, mode="nearest")
        return float(((warped - sub) ** 2).mean())

    return score


def reference_spots():
    """The 199 spot centres of `hel1_spotf_spots.csv`, as `(x, y)`.

    Integers, in the TARGET half's coordinates — `smFRETSpotFinder` writes `(int)spots[i][1]`
    and `(int)spots[i][2]` (`:395-396`) after finding maxima on the summed image. They are
    the map's consumers, which is why they are the right place to price a map's error.
    """
    import csv
    with MAPPING.parent.joinpath("hel1_spotf_spots.csv").open(newline="",
                                                              encoding="utf-8") as fh:
        return np.array([[float(r["x"]), float(r["y"])] for r in csv.DictReader(fh)])


def measure():
    """Run the jjs probe, which is the other half of this reference.

    **The exit status is not the instrument.** `turboreg_reference.js` catches everything
    into a `THREW` row and exits **0** on purpose — measuring.md's rule that a partial
    reference naming the group it died in beats 0 bytes — so a driver that trusted
    `subprocess.call` would go on to survey against a truncated probe and report the
    resulting nonsense as a divergence. The `DONE` row is the tell, and it is the same one
    `tests/test_affine_fit.py` asserts on.
    """
    for p in (IJ_JAR, TURBOREG_JAR, JRE / "bin" / "java.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    cp = f"{IJ_JAR};{TURBOREG_JAR}"
    cmd = [str(JRE / "bin" / "java.exe"), "-cp", cp,
           "jdk.nashorn.tools.Shell", str(REPO / "tools" / "turboreg_reference.js")]
    print(" ".join(cmd))
    status = subprocess.call(cmd)
    if status != 0:
        return status
    after = probe_rows()
    if ("env", "-", "THREW") in after:
        print(f"the probe threw: {after[('env', '-', 'THREW')]}", file=sys.stderr)
        return 1
    if after.get(("env", "-", "DONE")) != "1":
        print(f"{PROBE_TSV.name} has no DONE row — the probe did not finish",
              file=sys.stderr)
        return 1
    return 0


def findings(
    port_mapping: str | None = None,
    *,
    out_tsv: pathlib.Path | None = None,
    measured_text: str | None = None,
) -> list[str]:
    """Audit the committed affine-fit tables (and diff fresh survey text when supplied)."""
    bad: list[str] = []
    target = OUT_TSV if out_tsv is None else pathlib.Path(out_tsv)
    if not target.exists():
        bad.append(f"missing-out: {target} is not committed")
        return bad
    old = target.read_text(encoding="utf-8")
    lines = old.splitlines()
    if not lines or lines[0] != "group\tsubject\tkey\tvalue":
        head = lines[0] if lines else "<empty>"
        bad.append(f"malformed-out: {target.name} has unexpected header {head!r}")
    probe = probe_rows()
    if ("env", "-", "THREW") in probe:
        bad.append(f"probe-threw: {probe[('env', '-', 'THREW')]}")
    if probe.get(("env", "-", "DONE")) != "1":
        bad.append(f"probe-incomplete: {PROBE_TSV.name} has no DONE=1 row")
    if measured_text is None and missing_inputs(port_mapping) is None:
        measured_text = survey(port_mapping).text()
    if measured_text is not None and old != measured_text:
        bad.append(
            f"drift: {target.name} differs from measured survey "
            f"({len(lines)} vs {len(measured_text.splitlines())} lines)"
        )
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/turboreg_reference.js first (needs the two jars)")
    ap.add_argument("--check", action="store_true",
                    help="re-run and diff against the committed TSV instead of writing it")
    ap.add_argument("--port-mapping",
                    help="a stage 1 run directory's hel1_mapping.json, scored as the fifth "
                         "candidate. No default, because a checkout must not know where the "
                         "port lives — tools/smfret_port_run.py --plugins has the same rule")
    args = ap.parse_args(argv)

    if args.measure and measure() != 0:
        return 1

    # THE GATE IS HERE, BEFORE ANYTHING WRITES OR DIFFS, AND NOT A `skip` ROW INSIDE THE
    # REFERENCE. The first version of this file emitted the one group that needs no inputs
    # and wrote it out, so on a checkout without the specimen the documented command
    # replaced a 100-row committed reference with an 11-line stub and `--check` then
    # reported the difference as though something had regressed. `CONTEXT.md`'s **Fixture**
    # entry says every caller skips and says why; a caller that says why *into the
    # reference* has destroyed the thing it was measuring against.
    why = missing_inputs(args.port_mapping)
    if why:
        print(f"DECLINED fit: SKIP {OUT_TSV.name}: {why}. Nothing written, nothing checked.")
        return 0

    text = survey(args.port_mapping).text()
    if args.check:
        if not OUT_TSV.exists():
            print(f"{OUT_TSV} is not committed", file=sys.stderr)
            return 1
        old = OUT_TSV.read_text(encoding="utf-8")
        if old == text:
            print(f"{OUT_TSV.name}: agrees")
            return 0
        import difflib
        sys.stdout.writelines(difflib.unified_diff(
            old.splitlines(True), text.splitlines(True), "committed", "measured"))
        return 1
    OUT_TSV.write_text(text, encoding="utf-8")
    print(f"wrote {OUT_TSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
