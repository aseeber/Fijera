"""Compare PyFiji's `Image ▸ Stacks ▸ Tools  ▸ Concatenate...` against ij1's own answer.

Three commands, in this order:

    python tools/concatenator_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/concatenator_reference.js
    python tools/concatenator_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** —
`docs/agents/measuring.md` §3, the instrument #85 found and #86, #89, #87, #88 and #90
widened. This file does the two Python-side halves: building the specimens, and diffing
PyFiji's `concatenator` against ij1's row by row. Findings in
`docs/wayfinder/concatenator.md` (#91).

THE SUBJECT IS A PAIR CONTRACT, SO THREE COLUMNS ARE ABOUT ONE ANSWER
====================================================================

`smFRETSpotFinder.run` concatenates the overlap mask and the background mask, saves the
result as `_spotf_masks.tif`, and `smFRETAnalyzer.loadMasks` reads slice 1 and slice 2 back
out **by index**. `createHypervol` ends in `setDimensions(1, stackSize, total/stackSize)`
and `setOpenAsHyperStack(true)` whenever every source has the same slice count
(`Concatenator.java:200-203`), so two single planes come back as a **two-frame hyperstack
whose `getNSlices()` is 1**. `dims`, `stacksize` and `hyper` are three columns for that one
sentence.

NOTHING IS OPENED, AND THIS SUBJECT READS NO PREFERENCE AT ALL
=============================================================

`Concatenator` mentions `Prefs` nowhere. #88's rule — extend the check to the static
initialiser of every class the *specimens* travel through — reaches `ij.gui.NewImage`
(`ImageStack.create`'s route, five `Prefs.getInt` field initialisers), `ij.CompositeImage`,
`ij.process.LUT` and `ij.measure.Calibration`. Both sides therefore build the specimens
from the same **fill recipe**, `in_md5` is the join, and `concatenator-env.tsv` records
`ijPrefs` empty before *and* after the whole sweep.

WHAT EACH SPECIMEN SEPARATES
============================

    msk1/msk2   the two 8-bit masks `smFRETSpotFinder` concatenates, in its own order —
                5x4x1, and the pair the whole ticket is about.
    stk3/stk3b  three-slice 8-bit stacks **with slice labels**, so `concat`'s
                `getSliceLabel`/`addSlice(label, ip)` pair is visible as something other
                than a column of nulls. Equal depths, so `im4D` survives.
    stk2        two slices, so a pair has unequal depths and `im4D` is cleared (`:172-174`)
                — which is what decides whether `:201`'s re-cut happens at all.
    big8/odd8   7x6 and 6x5, for `findMaxDimensions` and the **centred** insert at
                `:220-223`. 7x6 against 5x4 offsets by (1, 1); against 6x5 by (0, 0), so
                the pad lands entirely on the right and bottom.
    s16         16-bit and deliberately **larger** than the 8-bit specimens, because
                `findMaxDimensions` skips an image whose type differs from the first's
                (`:483-484`) — so a bigger 16-bit *second* image does not enlarge the
                canvas and a bigger 16-bit *first* one does.
    f32/f32b    a same-type 32-bit pair, so the `0x7FC0DEAD` NaN has a row that carries it
                across rather than a row that omits it.
    rgb24/b     24-bit with an alpha-0 voxel, for the same reason.
    cal8        a calibration, for both rules: `createHypervol` takes the **first** image's
                unconditionally (`:159`, `:195`) and `concatenateHyperstacks` drops it
                unless every source agrees (`:252-256`).
    rng8        a display range that is not the 8-bit default, so `:166-167` and `:199` are
                visible as something other than 0/255.
    inf8        an `Info` property, which `concatenate` copies off `images[0]` at `:131` —
                and `setProperty(key, null)` **removes** rather than storing a null.
    hyp8/b      one-channel hyperstacks, 3 slices x 2 frames. `getNChannels()` is 1, so
                these go through `createHypervol` and their frame split is **discarded**
                and rebuilt by `:201`.
    mc8/mc8b    two channels, three slices, one frame — `getNChannels()>1` sends these down
                `concatenateHyperstacks`, where `concatSlices` is true and they join along z.
    mc8t/mc8tb  two channels, one slice, three frames — `concatSlices` false, so they join
                along t and `slices2` ends up the *last* image's slice count (`:274`).
    cmp8/cmp8b  real composites in COMPOSITE mode, one with a **custom** LUT, so
                `copyLuts`' three effects (palettes, mode, `customLuts`) are observable and
                so the order of the two says which source they come from.

Every voxel is explicit arithmetic — no RNG. The specimens are not committed (they live
under `build/`, which is gitignored); `--compare` rebuilds them and checks each digest
against the column the reference recorded.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import struct
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "concatenator-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "concatenator-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "concatenator-env.tsv"

#: ij1's four `getBitDepth()` answers against the numpy dtype each specimen is built in.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The specimens. **A dict per specimen rather than a positional tuple**, unlike #86..#90's
#: surveys, because `Concatenator` reads seven things beyond the voxels — title, hyperstack
#: dimensions, slice labels, calibration, display range, `Info` and compositeness — and a
#: seven-slot tuple with four `None`s in it is a worse join than a keyed one.
#:
#: **The same recipe is in `tools/concatenator_reference.js`**, and `in_md5` is what says
#: so. A fill is `(z0, z1, y0, y1, x0, x1, value)` over the half-open box, applied in
#: order, and the first fill of every specimen covers the whole volume. A value written as
#: a `("bits", n)` pair is a float32 **bit pattern** — the only way to put a chosen NaN
#: payload in a specimen and have both languages agree on it.
SPECIMENS: dict[str, dict] = {
    "msk1": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "overlap mask", "fills": (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255),
        (0, 1, 3, 4, 0, 1, 0))},
    "msk2": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "background mask", "fills": (
        (0, 1, 0, 4, 0, 5, 90), (0, 1, 2, 4, 0, 5, 3), (0, 1, 0, 1, 4, 5, 250))},
    "stk3": {"bits": 8, "d": 3, "h": 3, "w": 4, "title": "movie.tif",
             "labels": ("one", "two", "three"), "fills": (
        (0, 3, 0, 3, 0, 4, 20), (0, 1, 0, 3, 0, 4, 5), (2, 3, 0, 3, 0, 4, 255),
        (1, 2, 1, 2, 2, 3, 128))},
    "stk3b": {"bits": 8, "d": 3, "h": 3, "w": 4, "title": "third.tif",
              "labels": ("alpha", "beta", "gamma"), "fills": (
        (0, 3, 0, 3, 0, 4, 60), (1, 2, 0, 3, 0, 4, 0), (0, 1, 2, 3, 3, 4, 200))},
    "stk2": {"bits": 8, "d": 2, "h": 3, "w": 4, "title": "second.tif",
             "labels": ("only", "other"), "fills": (
        (0, 2, 0, 3, 0, 4, 33), (1, 2, 0, 1, 0, 4, 111))},
    "big8": {"bits": 8, "d": 1, "h": 6, "w": 7, "title": "bigger", "fills": (
        (0, 1, 0, 6, 0, 7, 44), (0, 1, 0, 2, 0, 2, 255), (0, 1, 5, 6, 6, 7, 1))},
    "odd8": {"bits": 8, "d": 1, "h": 5, "w": 6, "title": "odd", "fills": (
        (0, 1, 0, 5, 0, 6, 77), (0, 1, 4, 5, 5, 6, 222))},
    "s16": {"bits": 16, "d": 1, "h": 6, "w": 7, "title": "sixteen", "fills": (
        (0, 1, 0, 6, 0, 7, 1000), (0, 1, 0, 6, 5, 7, 65535), (0, 1, 2, 3, 1, 2, 0))},
    "f32": {"bits": 32, "d": 1, "h": 4, "w": 5, "title": "float", "fills": (
        (0, 1, 0, 4, 0, 5, -1000.0), (0, 1, 0, 4, 2, 5, 1000000.0),
        (0, 1, 1, 2, 1, 2, 0.25), (0, 1, 3, 4, 4, 5, ("bits", 0x7FC0DEAD)))},
    "f32b": {"bits": 32, "d": 1, "h": 4, "w": 5, "title": "float two", "fills": (
        (0, 1, 0, 4, 0, 5, 2.5), (0, 1, 0, 1, 0, 5, -0.0))},
    "rgb24": {"bits": 24, "d": 1, "h": 4, "w": 5, "title": "rgb one", "fills": (
        (0, 1, 0, 4, 0, 5, 0xFF0A14C8), (0, 1, 0, 4, 3, 5, 0xFFC81400),
        (0, 1, 1, 2, 1, 2, 0xFFFFFFFF), (0, 1, 2, 3, 2, 3, 0x00FFFFFF))},
    "rgb24b": {"bits": 24, "d": 1, "h": 4, "w": 5, "title": "rgb two", "fills": (
        (0, 1, 0, 4, 0, 5, 0xFF102030), (0, 1, 3, 4, 0, 5, 0x00000000))},
    "cal8": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "calibrated",
             "cal": (0.5, 0.25, 2.0, "micron"), "fills": (
        (0, 1, 0, 4, 0, 5, 17), (0, 1, 1, 3, 1, 4, 199))},
    "rng8": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "ranged", "range": (20, 100),
             "fills": ((0, 1, 0, 4, 0, 5, 55), (0, 1, 0, 1, 0, 5, 5))},
    "inf8": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "with info",
             "info": "Concatenator=yes\nSlice=1", "fills": (
        (0, 1, 0, 4, 0, 5, 66), (0, 1, 2, 4, 2, 5, 9))},
    "hyp8": {"bits": 8, "d": 6, "h": 3, "w": 4, "title": "hyper one", "dims": (1, 3, 2),
             "fills": (
        (0, 6, 0, 3, 0, 4, 11), (0, 1, 0, 3, 0, 4, 1), (1, 2, 0, 3, 0, 4, 2),
        (2, 3, 0, 3, 0, 4, 3), (3, 4, 0, 3, 0, 4, 4), (4, 5, 0, 3, 0, 4, 5),
        (5, 6, 0, 3, 0, 4, 250))},
    "hyp8b": {"bits": 8, "d": 6, "h": 3, "w": 4, "title": "hyper two", "dims": (1, 3, 2),
              "fills": (
        (0, 6, 0, 3, 0, 4, 70), (0, 3, 1, 2, 1, 3, 0), (3, 6, 0, 1, 0, 4, 255))},
    "mc8": {"bits": 8, "d": 6, "h": 3, "w": 4, "title": "twochan", "dims": (2, 3, 1),
            "fills": (
        (0, 6, 0, 3, 0, 4, 100), (0, 1, 0, 3, 0, 4, 1), (1, 2, 0, 3, 0, 4, 2),
        (2, 3, 0, 3, 0, 4, 3), (3, 4, 0, 3, 0, 4, 4), (4, 5, 0, 3, 0, 4, 5),
        (5, 6, 0, 3, 0, 4, 6))},
    "mc8b": {"bits": 8, "d": 6, "h": 3, "w": 4, "title": "twochan two",
             "dims": (2, 3, 1), "fills": (
        (0, 6, 0, 3, 0, 4, 200), (0, 2, 0, 3, 0, 4, 210), (4, 6, 0, 3, 0, 4, 220))},
    "mc8t": {"bits": 8, "d": 6, "h": 3, "w": 4, "title": "framed", "dims": (2, 1, 3),
             "fills": (
        (0, 6, 0, 3, 0, 4, 130), (0, 2, 0, 3, 0, 4, 131), (4, 6, 0, 3, 0, 4, 139))},
    "mc8tb": {"bits": 8, "d": 6, "h": 3, "w": 4, "title": "framed two",
              "dims": (2, 1, 3), "fills": (
        (0, 6, 0, 3, 0, 4, 230), (2, 4, 0, 3, 0, 4, 239))},
    "cmp8": {"bits": 8, "d": 4, "h": 3, "w": 4, "title": "composite", "dims": (2, 2, 1),
             "composite": "cyan", "fills": (
        (0, 4, 0, 3, 0, 4, 150), (0, 1, 0, 3, 0, 4, 151), (3, 4, 0, 3, 0, 4, 159))},
    "cmp8b": {"bits": 8, "d": 4, "h": 3, "w": 4, "title": "composite two",
              "dims": (2, 2, 1), "composite": "plain", "fills": (
        (0, 4, 0, 3, 0, 4, 250), (1, 2, 0, 3, 0, 4, 251))},
    "inv8": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "inverted", "lut": "invert",
             "fills": ((0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200),
                       (0, 1, 1, 2, 1, 2, 255))},
    "inf8b": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "more info",
              "info": "Second=yes", "fills": (
        (0, 1, 0, 4, 0, 5, 88), (0, 1, 0, 2, 0, 3, 4))},
}

SPECIMEN_ORDER = ("msk1", "msk2", "stk3", "stk3b", "stk2", "big8", "odd8", "s16",
                  "f32", "f32b", "rgb24", "rgb24b", "cal8", "rng8", "inf8", "hyp8",
                  "hyp8b", "mc8", "mc8b", "mc8t", "mc8tb", "cmp8", "cmp8b",
                  "inv8", "inf8b")


def _value(v):
    """A recipe value: `("bits", n)` is a float32 bit pattern, anything else itself."""
    if isinstance(v, tuple):
        return struct.unpack("<f", struct.pack("<I", v[1]))[0]
    return v


def build(name: str) -> np.ndarray:
    """One specimen's voxels, from the fill recipe — shape `(depth, height, width)`."""
    s = SPECIMENS[name]
    out = np.zeros((s["d"], s["h"], s["w"]), dtype=DTYPE[s["bits"]])
    for z0, z1, y0, y1, x0, x1, value in s["fills"]:
        out[z0:z1, y0:y1, x0:x1] = _value(value)
    return out


def digest(a) -> str:
    """The pixel digest both sides record — little-endian raw bytes in C order."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def probe_points(w: int, h: int, d: int) -> tuple[tuple[int, int, int], ...]:
    """The nine voxels every stack row records in full, from the shape alone.

    The same nine #88 and #90 chose, for the same reason: `md5` is what discriminates and
    these are so a failure can be read without re-running anything. **(0, 0, 0) is the
    load-bearing one here** — it is inside the border a centred `insert` leaves and outside
    the one a top-left insert would, so it alone separates `concat`'s padding rule
    (`Concatenator.java:220-223`, centred) from `ImageStack.addSlice`'s (`:110-113`,
    top-left) without a digest to interpret.
    """
    return ((0, 0, 0), (w - 1, h - 1, 0), (0, 0, d - 1), (w - 1, h - 1, d - 1),
            (w // 2, h // 2, d // 2), (1 % w, 1 % h, 1 % d),
            (w // 3, h // 4, 0), (w - 1, 0, d // 2), (0, h - 1, d - 1))


def probe(a: np.ndarray, bits: int) -> str:
    """The nine probes, formatted as the reference formats them.

    Float voxels go out as their **float32 bit pattern**, not as a decimal: a NaN has no
    decimal spelling that survives a round trip and `-0.0` and `0.0` share theirs.
    """
    d, h, w = a.shape
    out = []
    for x, y, z in probe_points(w, h, d):
        v = a[z, y, x]
        if bits == 32:
            out.append(f"{np.float32(v).view(np.uint32):08x}")
        elif bits == 24:
            out.append(f"{int(v):08x}")
        else:
            out.append(str(int(v)))
    return "|".join(out)


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads these files — both sides build from the recipe — so this is a
    **listing**, and its job is to make a recipe edit visible as a changed digest before
    the jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        s = SPECIMENS[name]
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        shape = f'{s["w"]}x{s["h"]}x{s["d"]}'
        extra = "".join(f" {k}={s[k]!r}" for k in
                        ("dims", "labels", "cal", "range", "info", "composite")
                        if k in s)
        print(f'{name:7s} {shape:8s} {s["bits"]:2d}-bit  {digest(a)}  '
              f'{s["title"]!r}{extra}')
        print(f'        probe={probe(a, s["bits"])}')
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


# ---------------------------------------------------------------------------
# --compare
# ---------------------------------------------------------------------------

#: What the reference records about the *outcome* of a row, and therefore what `--compare`
#: reads. Asserted against the reference's header in `tests/test_concatenator.py`, because
#: a column quietly dropped from one side still reports "every cell agrees".
RESULT_COLUMNS = ("outcome", "title", "dims", "stacksize", "bits", "composite", "mode",
                  "hyper", "customluts", "luts", "range", "cal", "out_md5", "probe",
                  "outdepth", "labels", "nstacks", "imagetitles", "stacksprops", "info",
                  "palette", "srcsizes", "srcstacksizes", "srcchanges", "log", "error",
                  "answer")

#: The columns that describe the *input* — the recipe half of the join.
INPUT_COLUMNS = ("group", "door", "specimen", "in_md5", "images", "keep", "value")


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run the jjs step first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def _js(x: float) -> str:
    """Nashorn prints a Java `double` as a **JavaScript** number.

    `measuring.md` §1's rule, and the two-line version `tests/test_readers.py` calls `_js`:
    a `1.0` written into a TSV comes out `1`, a `-0.0` comes out `0`.
    """
    x = float(x)
    if x != x:
        return "NaN"
    if x in (float("inf"), float("-inf")):
        return "Infinity" if x > 0 else "-Infinity"
    if x == int(x) and abs(x) < 1e21:
        return str(int(x))
    return repr(x)


def make_image(name: str):
    """One specimen as a PyFiji `ImagePlus`, freshly built.

    Fresh per row, because `createHypervol` with `keep=False` **empties the stacks of the
    images it was given** — a shared specimen would make the second case of a group measure
    the first case's leftovers.
    """
    from pyfiji.ij1 import composite_image, image_plus, image_stack
    from pyfiji.ij1 import lut as lut_mod
    s = SPECIMENS[name]
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
                  24: image_plus.COLOR_RGB}[s["bits"]]
    volume = build(name)
    imp = image_plus.ImagePlus(
        s["title"], volume.reshape(1, s["d"], 1, s["h"], s["w"]), image_type)
    # The JS is `new ImagePlus(s.title, makeStack(name))` (`:322`), so `stack!=null` from the
    # constructor — **including for the one-plane specimens**, where PyFiji's `has_stack` seed
    # (`stack_size() > 1`) says otherwise. It decides whether `getStack()` invents a label out
    # of the title and `Info` (`ImagePlus.java:1776-1780`), which `inf8` is the specimen for:
    # ij1 reports **no** label for it because it never took that arm. #94 is where the arm
    # started being taken and this line is where the recipes were found to disagree.
    imp.set_has_stack()
    if "dims" in s:
        imp.set_dimensions(*s["dims"])
    if "range" in s:
        imp.set_display_range(*s["range"])
    if "cal" in s:
        imp.calibration.pixel_width = s["cal"][0]
        imp.calibration.pixel_height = s["cal"][1]
        imp.calibration.pixel_depth = s["cal"][2]
        imp.calibration.set_unit(s["cal"][3])
    if "info" in s:
        imp.set_property("Info", s["info"])
    if s.get("lut") == "invert":
        imp.color_model = lut_mod.inverting()
    if "labels" in s:
        # `ImageStack.setSliceLabel` on the *cached* stack, which is where ij1's labels
        # live — `stack_of` carries them from the image and this puts them there first.
        image_stack.stack_of(imp).labels[:] = list(s["labels"])
    if "composite" in s:
        imp = composite_image.wrap(imp, composite_image.COMPOSITE)
        if s["composite"] != "plain":
            composite_image.set_channel_lut(
                imp, composite_image.lut_from_color(composite_image.COLORS[4]), 1)
    return imp


def _lut_cell(imp) -> str:
    """The `luts` column: per channel, the palette digest and the range inside it.

    **An unset range reads `0:0`**, because ij1's `LUT.min`/`LUT.max` are plain `double`
    fields with no flag beside them (`LUT.java:11`) and `getChannelLut` hands them back
    whatever they are. PyFiji spells "unset" as `None` — `lut.Lut`'s docstring says why — so
    the two agree on the value and not on the spelling, and this is where the spelling is
    resolved. `copy_luts` is what makes it reachable: `lut_from_color` sets no range, so a
    composite whose palettes came from one carries ij1's field initialiser.
    """
    if not imp.composite:
        return "-"
    out = []
    for c in range(imp.n_channels):
        lut = imp.luts[c]
        raw = lut.get_bytes()
        cell = "notsize256" if raw is None else digest(raw)
        lo = 0.0 if lut.min is None else lut.min
        hi = 0.0 if lut.max is None else lut.max
        out.append(f"{cell}@{_js(lo)}:{_js(hi)}")
    return "|".join(out)


def _cal_cell(imp) -> str:
    cal = imp.calibration
    return (f"{_js(cal.pixel_width)},{_js(cal.pixel_height)},{_js(cal.pixel_depth)},"
            f"{cal.unit}")


def _labels_cell(stack) -> str:
    """Every slice label, `|`-joined, with `~` for a null — the reference's `labelsOf`."""
    if stack.size() == 0:
        return "-"
    return "|".join("~" if lab is None else str(lab).replace("\t", " ")
                    for lab in stack.labels)


def _props_cell(imp) -> dict[str, str]:
    """The three properties `createHypervol` writes plus the `Info` `concatenate` copies.

    `Stacks Properties` is a `Properties[]` in ij1, so what is recorded is its length and
    how many entries are non-null — `count` slots are filled and the tail is not, and the
    non-null count is **0** for images that carry no properties at all, because
    `getProperties()` returns null for those.
    """
    n = imp.get_property("Number of Stacks")
    titles = imp.get_property("Image Titles")
    stacks = imp.get_property("Stacks Properties")
    out = {"nstacks": "-" if n is None else str(n),
           "imagetitles": "-", "stacksprops": "-",
           "info": "-" if imp.info is None else imp.info.replace("\n", "\\n")}
    if titles is not None:
        out["imagetitles"] = "|".join("~" if t is None else str(t) for t in titles)
    if stacks is not None:
        pattern = "".join("P" if slot is not None else "-" for slot in stacks)
        out["stacksprops"] = f"{len(stacks)}:{pattern}"
    return out


def image_cells(imp) -> dict[str, str]:
    """Everything a concatenated `ImagePlus` is, as a row's cells.

    Kept here rather than in the test so `--compare` and `tests/test_concatenator.py`
    cannot drift apart on how a result is read.
    """
    from pyfiji.ij1 import composite_image, image_stack
    if imp is None:
        return {"outcome": "NULL"}
    stack = image_stack.stack_of(imp)
    volume = stack.volume()
    lo, hi = imp.display_range()
    cells = {
        "outcome": "OK",
        "title": imp.title,
        "dims": f"{imp.n_channels}/{imp.n_slices}/{imp.n_frames}",
        "stacksize": str(imp.stack_size()),
        "bits": str(imp.bit_depth()),
        "composite": "true" if imp.composite else "false",
        "mode": str(imp.display_mode) if imp.composite else "-",
        "hyper": "true" if imp.open_as_hyperstack else "false",
        "customluts": ("true" if imp.composite
                       and composite_image.has_custom_luts(imp) else "false"),
        "luts": _lut_cell(imp),
        "range": f"{_js(lo)}/{_js(hi)}",
        "cal": _cal_cell(imp),
        "out_md5": digest(volume) if stack.size() else "-",
        "probe": probe(volume, stack.bit_depth) if stack.size() else "-",
        "outdepth": str(stack.size()),
        "labels": _labels_cell(stack),
        "palette": _palette_cell(imp),
    }
    cells.update(_props_cell(imp))
    return cells


def _palette_cell(imp) -> str:
    """The front processor's colour model, digested — the readable end of `:165`'s `cm`.

    `new ImageStack(maxWidth, maxHeight, cm)` takes it off the **first** image's processor
    and `getProcessor` installs it on every slice it builds, so this is the only column an
    inverting-LUT source moves. A `ColorProcessor` has a `DirectColorModel` and so no
    palette, which is the `-` case.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB
    if imp.composite:
        # See the reference generator's `paletteOf`: ij1 answers the grey ramp here because
        # nothing has drawn, and PyFiji's getter derives the COLOR case from `luts[c]`
        # eagerly. Both are right about their own moment, so the column measures the plain
        # path — which is the arm `:165`'s `cm` is about.
        return "composite"
    if imp.image_type == COLOR_RGB:
        return "-"
    raw = imp.color_model.get_bytes()
    return "notsize256" if raw is None else digest(raw)


def source_cells(images) -> dict[str, str]:
    """The sources, **after** the call — three columns, because the two paths differ.

    `createHypervol` runs `stack1.deleteSlice(slice)` once per plane (`:218`), so the
    source's stack is left **empty** and `getStackSize()` then answers 1 rather than 0
    (`ImagePlus.java:1243`). `concatenateHyperstacks` deletes nothing at all; it takes the
    processors as they are and `close()`s every source (`:307-311`). `changes` is the third,
    cleared on both paths.
    """
    from pyfiji.ij1 import image_stack
    sizes, stacksizes, changes = [], [], []
    for imp in images:
        if imp is None:
            sizes.append("-")
            stacksizes.append("-")
            changes.append("-")
            continue
        sizes.append(str(image_stack.stack_of(imp).size()))
        stacksizes.append(str(imp.stack_size()))
        changes.append("true" if imp.changes else "false")
    return {"srcsizes": "|".join(sizes), "srcstacksizes": "|".join(stacksizes),
            "srcchanges": "|".join(changes)}


def _log_cells() -> dict[str, str]:
    """`IJ.log` and `IJ.error`, split the way the reference splits them.

    PyFiji's `IJ.error` records `<<error>> <title>: <msg>` in the same list `IJ.log`
    appends to (`ij.Ij.error`), where ij1 shows a dialog and stores the message in
    `lastErrorMessage`. So the split is on that marker, and the `Concatenator: ` title
    prefix comes off — `IJ.getErrorMessage()` returns the message alone.
    """
    from pyfiji.ij1.ij import IJ
    logs, error = [], "-"
    for line in IJ.logs:
        if line.startswith("<<error>> "):
            text = line[len("<<error>> "):]
            error = text.split(": ", 1)[1] if ": " in text else text
        else:
            logs.append(line.replace("\n", "\\n"))
    return {"log": "\\n".join(logs) if logs else "-", "error": error}


def _images_for(row: dict[str, str]):
    """The row's `ImagePlus[]`, where **the same name twice means the same object**.

    That is what exercises `isDuplicated`'s forward scan rather than merely reaching it,
    and it is how the reference builds them.
    """
    if row["images"] == "empty":
        return []
    by_name: dict[str, object] = {}
    out = []
    for name in row["images"].split("+"):
        if name == "-":
            out.append(None)
            continue
        if name not in by_name:
            by_name[name] = make_image(name)
        out.append(by_name[name])
    return out


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Run PyFiji's `Concatenator` for one reference row.

    Returns the same cells the reference records, or a `note` naming the branch that
    refused.
    """
    from pyfiji.ij1 import concatenator
    from pyfiji.ij1.ij import IJ

    group = row["group"]
    blank = {c: "-" for c in RESULT_COLUMNS}
    keep = row["keep"] == "true"

    if group == "fields":
        return dict(blank, outcome="OK",
                    answer=_field_answer(row["door"], row["specimen"]))

    if group == "dup":
        images = _duplicate_case(row["images"])
        return dict(blank, outcome="OK",
                    answer="true" if concatenator.is_duplicated(
                        images[int(row["value"])], int(row["value"]), images)
                    else "false")

    if group == "maxdim":
        conc = concatenator.Concatenator()
        conc.find_max_dimensions(_images_for(row))
        return dict(blank, outcome="OK",
                    answer=f"{conc.max_width}x{conc.max_height}")

    images = _images_for(row)
    IJ.logs.clear()
    try:
        out = _run_door(group, row, images, keep)
    except concatenator.NotTranscribed:
        return dict(blank, outcome="REFUSED")
    except (IndexError, ValueError) as exc:
        # ij1 throws here too, and the reference records `THREW` with the Java exception's
        # own `toString`. Matching that text would be matching the JVM's wording, so the
        # assertion is that **both** sides refuse to produce an image;
        # `tests/test_concatenator.py` pins the one row this reaches by name.
        cells = dict(blank, outcome="THREW", answer=type(exc).__name__)
        cells.update(source_cells(images))
        cells.update(_log_cells())
        return cells
    cells = dict(blank, **image_cells(out))
    cells.update(source_cells(images))
    cells.update(_log_cells())
    return cells


def _run_door(group: str, row: dict[str, str], images, keep: bool):
    """The five doors, dispatched by the reference's own `group`/`door` pair."""
    from pyfiji.ij1 import concatenator
    door = row["door"]
    if group == "concat":
        return concatenator.Concatenator().concatenate(images, keep)
    if group == "pair":
        return concatenator.Concatenator().concatenate_two(images[0], images[1], keep)
    if group == "hyper":
        return concatenator.Concatenator().concatenate_hyperstacks(
            images, row["value"], keep)
    if group == "im4d":
        conc = concatenator.Concatenator()
        conc.set_im5d(row["value"] == "true")
        return conc.concatenate(images, False)
    if group == "static":
        if door == "run(imps)":
            return concatenator.run(images)
        return concatenator.run(*images)
    raise AssertionError(f"unknown group {group}")


def _field_answer(door: str, name: str) -> str:
    """The `fields` group: one field initialiser per row, as Nashorn prints it."""
    from pyfiji.ij1 import concatenator
    if door == "static":
        return {"all_option": concatenator._all_option,
                "keep_option": concatenator._keep_option,
                "im4D_option": concatenator._im4d_option}[name] and "true" or "false"
    conc = concatenator.Concatenator()
    values = {"pluginName": conc.plugin_name, "maxEntries": conc.max_entries,
              "newtitle": conc.newtitle, "im4D": conc.im4d, "keep": conc.keep,
              "batch": conc.batch, "macro": conc.macro, "none": concatenator.NONE,
              "min": conc.min, "max": conc.max, "stackSize": conc.stack_size,
              "showingDialog": conc.showing_dialog}
    v = values[name]
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return _java_float_string(v)
    return str(v)


def _java_float_string(v: float) -> str:
    """`String.valueOf(double)` as Nashorn prints it — `Float.MAX_VALUE`'s spelling.

    `max`'s field initialiser is `Float.MAX_VALUE` widened to a `double`
    (`Concatenator.java:38`), which Java prints `3.4028234663852886E38` and Nashorn
    `3.4028234663852886e+38`. `_js` cannot answer this one because the value is neither
    integral nor a Python `repr` match, so the one exponent-form cell has its own spelling.
    """
    s = repr(v)
    if "e" in s:
        mantissa, exponent = s.split("e")
        sign = "+" if not exponent.startswith("-") else "-"
        return f"{mantissa}e{sign}{exponent.lstrip('+-')}"
    return _js(v)


def _duplicate_case(label: str):
    """The `dup` group's arrays, where the same letter means the same object.

    `c` is a **second build of `a`'s recipe**, so it has identical pixels and a different
    identity — `==` is what `Concatenator.java:429` asks.
    """
    a, b, c = make_image("msk1"), make_image("msk2"), make_image("msk1")
    by_letter = {"a": a, "b": b, "c": c}
    return [by_letter[ch] for ch in label.split(",")]


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say what it refused."""
    sys.path.insert(0, str(REPO / "src"))
    rows = read_reference()

    # **The recipe join, per row and per slot.** A row's `in_md5` is one digest per image
    # slot, so the check is positional: a recipe edit that moved one specimen's voxels has
    # to fail here rather than turn into thirty disagreeing output digests with no column
    # naming the cause.
    seen = {name: digest(build(name)) for name in SPECIMENS}
    stale = []
    for r in rows:
        if r["in_md5"] == "-" or r["images"] in ("empty", "-"):
            continue
        if r["group"] == "dup":
            if seen["msk1"] != r["in_md5"]:
                stale.append("msk1")
            continue
        recorded = r["in_md5"].split("|")
        for i, name in enumerate(r["images"].split("+")):
            if name == "-" or i >= len(recorded):
                continue
            if seen.get(name) != recorded[i]:
                stale.append(name)
    if stale:
        raise SystemExit(
            f"specimen digest disagrees with the reference for {sorted(set(stale))} — "
            f"the recipe changed since the reference ran; re-run both steps")

    bad, skipped, cells = [], collections.Counter(), 0
    for r in rows:
        got = pyfiji_row(r)
        if got["outcome"] in ("REFUSED", "NOT RUN"):
            skipped[f'{got["outcome"]}: {r["group"]}/{r["images"]}'] += 1
            continue
        if r["outcome"] == "THREW" or got["outcome"] == "THREW":
            # A row ij1 threw on is compared on `outcome` alone — see `pyfiji_row`.
            cells += 1
            if r["outcome"] != got["outcome"]:
                bad.append((r, got, ["outcome"]))
            continue
        diff = [c for c in RESULT_COLUMNS if str(r[c]) != str(got.get(c))]
        cells += len(RESULT_COLUMNS)
        if diff:
            bad.append((r, got, diff))

    ok = len(rows) - sum(skipped.values()) - len(bad)
    print(f"{len(rows)} reference rows, {cells} cells: {ok} rows agree, "
          f"{len(bad)} disagree, {sum(skipped.values())} not answerable")
    for reason, n in skipped.most_common():
        print(f"    {n:4d}  {reason}")
    for r, got, diff in bad[:25]:
        where = " ".join(f'{c}={r[c]!r}->{got.get(c)!r}' for c in diff)
        print(f'  {r["group"]:7s} {r["door"]:22s} {r["images"][:30]:30s} '
              f'keep={r["keep"]:5s}  {where}')
    if len(bad) > 25:
        print(f"  ... and {len(bad) - 25} more")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/concatenator-synth")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, row by row")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
