"""Compare PyFiji's `Image ▸ Type ▸ 8-bit` against Fiji's own bytes.

Three commands, in this order:

    python tools/convert_survey.py --write-synth
    "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
        --run tools/convert_reference.js
    python tools/convert_survey.py --compare

The middle one is Fiji measuring itself; see `tools/convert_reference.js`. This
file does the two Python-side halves — building specimens the real fixture cannot
substitute for, and diffing PyFiji's conversion against the reference row by row.
Findings in `docs/wayfinder/eight-bit-conversion.md` (#29).

WHY SYNTHETIC SPECIMENS, WHEN THERE IS A REAL FIXTURE
=====================================================

`FileOpener` decides an opened stack's display range like this (`:301-303`):

    ImageProcessor ip = imp.getProcessor();
    if (ip.getMin()==ip.getMax())  // find stack min and max if first slice is blank
        setStackDisplayRange(imp);

`ip.getMin()` autoscales **slice 1** and stores its extent; only a *uniform* first
slice falls through to `setStackDisplayRange`, which takes the min of mins and max
of maxes over the whole stack (`:315-331`). So there are two rules, and on the
milestone fixture they give the same answer: plane 1 is 0..10870, plane 2 is
0..992, and plane 1 happens to hold both the global minimum and the global
maximum. **A wrong transcription — "the whole stack's extent" — passes on that
file.** Three specimens make the difference visible:

    p2max     plane 1 is 0..500, plane 2 is 0..4000.  Slice-1 rule -> 0..500;
              whole-stack rule -> 0..4000. The discriminating case.
    p1blank   plane 1 is uniformly 7, plane 2 is 0..4000. Triggers the fallback,
              so the answer *is* the whole stack's range.
    p1min     plane 1 is 100..500, plane 2 is 0..4000. A non-zero `min`, so
              plane 2's low values exercise `convertShortToByte`'s pre-scale
              clamp rather than merely passing through it.

They are written with `tifffile` and **no ImageJ header**, which is the fixture's
own shape and is load-bearing: a TIFF ij1 saved carries `min=`/`max=` in its
`ImageDescription`, and `FileOpener:458-461` restores that range instead of
autoscaling. Saving these from Fiji would measure the wrong branch.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixture                                                    # noqa: E402

REPO = Path(__file__).resolve().parent.parent
BUILD = REPO / "build" / "convert-reference"
SYNTH = REPO / "build" / "convert-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "convert-reference.tsv"

H = W = 64


def _ramp(lo, hi, seed):
    """A deterministic plane spanning exactly lo..hi.

    Both endpoints are planted so the extent is exact rather than probable, and
    the rest is a fixed-seed shuffle — `Math.random` would make the reference
    non-reproducible, which is the whole point of committing it.
    """
    rng = np.random.default_rng(seed)
    a = rng.integers(lo, hi + 1, size=H * W, dtype=np.uint64).astype(np.uint16)
    a[0], a[1] = lo, hi
    return a.reshape(H, W)


#: name -> (plane 1, plane 2). See the module docstring on what each discriminates.
SPECIMENS = {
    "p2max": lambda: (_ramp(0, 500, 1), _ramp(0, 4000, 2)),
    "p1blank": lambda: (np.full((H, W), 7, np.uint16), _ramp(0, 4000, 3)),
    "p1min": lambda: (_ramp(100, 500, 4), _ramp(0, 4000, 5)),
}


def write_synth():
    import tifffile

    SYNTH.mkdir(parents=True, exist_ok=True)
    for name, build in SPECIMENS.items():
        p1, p2 = build()
        path = SYNTH / f"synth_{name}.tif"
        # One page per plane and **no `imagej=True`**: an ImageJ header would make
        # `FileOpener` restore a saved display range instead of autoscaling, which
        # is the branch this specimen exists to avoid. See the module docstring.
        with tifffile.TiffWriter(path) as tw:
            for plane in (p1, p2):
                tw.write(plane, photometric="minisblack", contiguous=False)
        print(f"wrote {path.name}  p1={p1.min()}..{p1.max()}  "
              f"p2={p2.min()}..{p2.max()}")
    return 0


def md5(a) -> str:
    """Digest as `tools/convert_reference.js` does: little-endian, row-major."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def read_reference():
    if not REFERENCE.exists():
        print(f"no reference at {REFERENCE}", file=sys.stderr)
        return None
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return [r for r in csv.DictReader(fh, delimiter="\t")]


#: The milestone-1 fixture, from `docs/wayfinder/first-milestones.md`. It lives in
#: one teammate's private specimen folder, which no checkout carries, so the pointer
#: is `PYFIJI_FIXTURE_DIR` or `fixture.local` and everything that needs it skips when
#: absent — `None` here when nothing is configured. See `tools/fixture.py`.
FIXTURE = fixture.file(fixture.STACK_TIF)


def open_display_range(imp):
    """The display range a multi-IFD 16-bit TIFF opens with. Opener.java:905-911.

        if (fi.fileType==FileInfo.GRAY16_UNSIGNED||...) {
            ImageProcessor ip = stack.getProcessor(1);
            ip.resetMinAndMax();
            stack.update(ip);
        }

    **Slice 1's extent, unconditionally** — and `stack.update(ip)` then copies it
    onto the `ImageStack`, which is why extracting a plane later inherits the
    stack's range rather than autoscaling (the `plane2_open` row).

    THERE ARE TWO RULES AND THE FIXTURE CANNOT TELL THEM APART
    ----------------------------------------------------------
    `FileOpener.openStack` has a *different* rule (`FileOpener.java:301-303`):
    slice 1's extent, falling back to the **whole stack's** when slice 1 is
    uniform, under a comment that says *"find stack min and max if first slice is
    blank"*. Reading that method is how this function was first written, and it was
    wrong — that path is for a **contiguous** stack, one `FileInfo` with
    `nImages>1` (`Opener.java:821-822`). A multi-IFD file gets one `FileInfo` per
    page and never reaches it.

    The `p1blank` specimen is what settled it: a uniform first slice opened at
    **7..7** and not the stack's 0..4000, so the fallback demonstrably did not run.
    Neither the fixture nor either other specimen could have shown that, and no
    amount of reading `FileOpener` would have either. Both rules are real; which
    one applies is a property of the file's layout.

    Lives in this tool rather than in `ij1/` because PyFiji has no `Opener`:
    putting three lines in a module named after a 1,400-line class would claim more
    than is built. It moves there with the reader.
    """
    a = imp.planes.array
    imp.set_display_range(float(a[0, 0, 0].min()), float(a[0, 0, 0].max()))


def pyfiji_convert(planes, source, scale_range=None, setup=None):
    """Run PyFiji's own command over one reference row's input.

    Deliberately goes through `Converter.run` and `WindowManager` rather than
    calling `convert_short_to_byte` directly: a comparison that skipped the command
    layer would pass while the lock, the status text, the `changes` flag and the
    post-conversion range were all wrong.

    `scale_range` pins the display range to what Fiji *recorded* for that row.
    That is the point of the parameter — it separates "did PyFiji reproduce the
    arithmetic" from "did PyFiji reproduce the open-time range rule", so a failure
    names one of the two instead of both. The range rule is asserted on its own by
    `check_open_rule`.
    """
    from pyfiji.ij1 import prefs
    from pyfiji.ij1.converter import Converter
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager

    prefs.reset()
    WindowManager.reset()
    arr = np.stack(planes) if source == "stack" else planes[0][None]
    imp = ImagePlus.from_array("specimen", arr)
    if scale_range is not None:
        imp.set_display_range(*scale_range)
    elif setup == "reset":
        imp.reset_display_range()
    else:
        open_display_range(imp)
    WindowManager.set_current_image(imp)
    Converter().run("8-bit")
    return imp


def load_case_planes(case, source):
    """The 16-bit planes a reference row was measured from, or None if absent."""
    import tifffile

    if case.startswith("synth_"):
        name = case.split("_")[1]
        return SPECIMENS[name]() if name in SPECIMENS else None
    if fixture.absent(FIXTURE):
        return None
    with tifffile.TiffFile(FIXTURE) as tf:
        pages = [p.asarray() for p in tf.pages]
    if source == "plane1":
        return [pages[0]]
    if source == "plane2":
        return [pages[1]]
    return pages


def check_open_rule(rows):
    """Assert PyFiji's open-time range against what Fiji recorded.

    Only the `*_open` rows of a **stack**, because those are the ones where the
    range came from `FileOpener`. `plane1_open` and `plane2_open` are excluded and
    the reason is worth stating: those measured `ImageStack.getProcessor(n)`
    copying the *stack's* range onto an extracted plane, which is inheritance
    rather than autoscale and has no PyFiji counterpart — there is no processor to
    inherit from.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    bad = 0
    for r in rows:
        if not (r["case"].endswith("_open") and r["source"] == "stack"
                and r["plane"] == "1"):
            continue
        planes = load_case_planes(r["case"], "stack")
        if planes is None:
            print(f"SKIP {r['case']}: input not on this machine")
            continue
        imp = ImagePlus.from_array("x", np.stack(planes))
        open_display_range(imp)
        want = (float(r["scale_min"]), float(r["scale_max"]))
        got = imp.display_range()
        if got != want:
            print(f"FAIL open-rule {r['case']}: {got} != {want}")
            bad += 1
        else:
            print(f"ok   open-rule {r['case']}  {got[0]:.0f}..{got[1]:.0f}")
    return bad


def compare():
    rows = read_reference()
    if rows is None:
        return 2
    from pyfiji.ij1.image_plus import GRAY8

    by_case: dict[str, list] = {}
    for r in rows:
        by_case.setdefault(r["case"], []).append(r)

    bad = checked = skipped = 0
    for case, group in by_case.items():
        source = group[0]["source"]
        planes = load_case_planes(case, source)
        if planes is None:
            print(f"SKIP {case}: input not on this machine")
            skipped += 1
            continue
        rng = (float(group[0]["scale_min"]), float(group[0]["scale_max"]))
        imp = pyfiji_convert(planes, source, scale_range=rng)
        ok = True
        if imp.image_type != GRAY8:
            print(f"FAIL {case}: type {imp.image_type} is not GRAY8")
            ok = False
        if imp.display_range() != (0.0, 255.0):
            print(f"FAIL {case}: range after conversion {imp.display_range()}")
            ok = False
        for r in group:
            n = int(r["plane"])
            got = md5(imp.plane(z=n))
            checked += 1
            if got != r["out_md5"]:
                print(f"FAIL {case} plane {n}: {got} != {r['out_md5']}")
                ok = False
        if ok:
            print(f"ok   {case}  ({len(group)} plane(s), "
                  f"range {rng[0]:.0f}..{rng[1]:.0f})")
        else:
            bad += 1

    print()
    bad += check_open_rule(rows)
    print(f"\n{checked} plane digests checked, {skipped} case(s) skipped, "
          f"{bad} failure(s)")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="write the discriminating specimens Fiji then opens")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji's conversion against the committed reference")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
