"""Compare PyFiji's `Image ▸ Type ▸ 32-bit` against ij1's own answer.

Three commands, in this order:

    python tools/convert32_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/convert32_reference.js
    python tools/convert32_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3, the instrument #85 found and #86, #87, #88, #89, #90 and #91 widened. This file does the
two Python-side halves: building the specimens, and diffing PyFiji's 32-bit conversion
against ij1's row by row. Findings in `docs/wayfinder/thirty-two-bit-conversion.md` (#92).

**#59 measured the sibling arm (`8-bit`) against a running Fiji**, because that was before
the `jjs` instrument existed; `tools/convert_reference.js` and
`docs/wayfinder/convert-reference.tsv` are still that measurement and are not re-run here.

THE SUBJECT IS THE CALIBRATION, SO SEVEN COLUMNS ARE ABOUT ONE SENTENCE
======================================================================

`ImageConverter.convertToGray32` reads the display range through `Calibration.getCValue`
before converting and writes it back through `IJ.setMinAndMax` — whose first act is
`getRawValue` — after (`:177-178`, `:188`). Those cancel unless something clears the
calibration in between, and something does: `ImagePlus.setType` calls
`Calibration.setImage`, which disables the density calibration for a 32-bit image.

`calfunc`, `calcoeff`, `calbits`, `calunit`, `calibrated`, `ctablen` and `ctabvals` are
seven columns for that, and the `cal`, `ctab`, `setimg` and `live` groups exist because none
of it shows up in a pixel digest.

NOTHING IS OPENED, AND THIS CONVERSION READS NO PREFERENCE AT ALL
================================================================

`convertToGray8` reads `Prefs.calibrateConversions` and `Prefs.useInvertingLut` and records
a macro option through `ImageConverter.record()`. **The 32-bit arm reads neither and records
nothing** — `record()` has four callers and neither 32-bit method is one. #87's rule
therefore applies at its strongest: both sides build the specimens from the same fill
recipe, `in_md5` is the join, and `convert32-env.tsv` records `ijPrefs` empty **three**
times — before any `Java.type`, after all of them, and after the whole sweep.

WHAT EACH SPECIMEN SEPARATES
============================

    a8/a8r      8-bit, range unset and range 20..100. An 8-bit image's range does not
                derive from its pixels (`ByteProcessor.java:20` is a field initialiser), so
                the two are 0..255 and 20..100 and the second is the only one that moves.
    a8cal       **a calibrated 8-bit image**, whose cTable is 256 entries where a 16-bit
                one's is 65536 — and `convertByteToFloat` tests the *length*
                (`TypeConverter.java:216`), so a table of the wrong size falls silently
                through to the uncalibrated arm. This is the specimen that found a latent
                divergence: `Calibration.c_table` returned 65536 entries whatever the bit
                depth until #92.
    a8clip      the 8-bit table's own `zeroClip` clamp (`:377-380`), which
                `make16BitCTable` has no counterpart for.
    a8od        `UNCALIBRATED_OD`, which reaches `makeCTable`'s logarithm arm and **no**
                arm of `make16BitCTable` — so the same function gives a 256-entry table on
                an 8-bit image and none at all on a 16-bit one. Its calibrated range comes
                back **inverted** (2.707/0), because `od(0) > od(255)`.
    inv8        an inverting LUT, so the colour model `convertToFloat` carries over is
                visible in `palette` — the only row whose cell is not the grey ramp.
    c256        `COLOR_256`, which `convertToGray32`'s guard does **not** allow: the row is
                a refusal, and the *Supported Conversions* list agrees.
    b16/b16r    16-bit, range derived and range set.
    s16/s16r    **signed 16-bit** — an unsigned image carrying a calibration that subtracts
                32,768. Its pixels come out at -32768..32767 and its range has to follow
                them, which is the whole `getCValue`/`getRawValue` pair in one row.
    cal16       a 16-bit calibration that is not the signed one, so `setImage`'s first arm
                does not re-install anything.
    f32/f32r    already 32-bit: `:172-173` returns before anything, so these two rows say
                the pixels, the range and the calibration are all left exactly as they were.
    rgb         `convertRGBToFloat` — the weighted mean with **no** `+0.5` and no
                truncation, so not the 8-bit conversion's arithmetic.
    st8..st32   the same sources as stacks, with slice labels, because `StackConverter`
                copies `getSliceLabel(1)` onto each slice it writes.
    stcal8      a calibrated stack, which is where the live-calibration finding shows:
                `:197` drops the LUTs while it is still calibrated and `:220` restores the
                range because by then it is not.
    stc256      the refusal with a stack, so the guard is shown to be `ImageConverter`'s and
                not `StackConverter`'s.
    hyp8        **one channel, three slices, two frames, not a composite** — which
                satisfies `isHyperStack() && luts!=null` and reaches
                `((CompositeImage)imp)` at `:219`. ij1 throws `ClassCastException`
                *after* the conversion has landed, and `Converter.convert` catches only
                `IllegalArgumentException`.
    cmp8        a real composite whose channel-1 LUT is a colour LUT, so `setLuts` puts the
                pre-conversion ranges back over what `setStack` derived.
    cmp8cal     the same composite calibrated, so `luts` is dropped and `:221` runs
                instead — with (0, 0), which is the reset sentinel on two processors and a
                stored range on the other two.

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
SYNTH = REPO / "build" / "convert32-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "convert32-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "convert32-env.tsv"

sys.path.insert(0, str(REPO / "src"))

#: ij1's four `getBitDepth()` answers against the numpy dtype each specimen is built in.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: **The same recipe as `tools/convert32_reference.js`**, and `in_md5` is what says so. A
#: fill is `(z0, z1, y0, y1, x0, x1, value)` over the half-open box, applied in order; a
#: value written as a `("bits", n)` pair is a float32 **bit pattern**, the only way to put a
#: chosen NaN payload in a specimen and have both languages agree on it.
#:
#: **No stack's slice 1 is uniform.** The display range this conversion reads is the
#: *current* slice's, so a first slice with one value gives `min == max` and a row that
#: cannot tell a min from a max — which is what the reference's first run had on five of
#: them.
SPECIMENS: dict[str, dict] = {
    # ---- single plane -------------------------------------------------------
    "a8": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "plain8", "fills": (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255),
        (0, 1, 3, 4, 0, 1, 0))},
    "a8r": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "ranged8", "range": (20, 100),
            "fills": (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255))},
    "a8cal": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "cal8",
              "cal": {"func": 0, "coeff": (100.0, 0.5), "unit": "OD"}, "fills": (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255),
        (0, 1, 3, 4, 0, 1, 0))},
    "a8clip": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "clip8",
               "cal": {"func": 0, "coeff": (-50.0, 0.25), "unit": "OD",
                       "zeroClip": True}, "fills": (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 250), (0, 1, 1, 2, 1, 2, 199),
        (0, 1, 3, 4, 0, 1, 201))},
    "a8od": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "od8",
             "cal": {"func": 21, "coeff": None, "unit": "OD"}, "fills": (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255),
        (0, 1, 3, 4, 0, 1, 0))},
    "inv8": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "inverted8", "lut": "invert",
             "fills": (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255))},
    "c256": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "indexed8", "lut": "color",
             "color256": True, "fills": (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255))},
    "b16": {"bits": 16, "d": 1, "h": 4, "w": 5, "title": "plain16", "fills": (
        (0, 1, 0, 4, 0, 5, 1000), (0, 1, 0, 4, 3, 5, 40000), (0, 1, 1, 2, 1, 2, 65535),
        (0, 1, 3, 4, 0, 1, 0))},
    "b16r": {"bits": 16, "d": 1, "h": 4, "w": 5, "title": "ranged16",
             "range": (500, 3000), "fills": (
        (0, 1, 0, 4, 0, 5, 1000), (0, 1, 0, 4, 3, 5, 40000), (0, 1, 1, 2, 1, 2, 65535))},
    "s16": {"bits": 16, "d": 1, "h": 4, "w": 5, "title": "signed16",
            "cal": {"signed": True}, "fills": (
        (0, 1, 0, 4, 0, 5, 32768), (0, 1, 0, 4, 3, 5, 40000), (0, 1, 1, 2, 1, 2, 65535),
        (0, 1, 3, 4, 0, 1, 0))},
    "s16r": {"bits": 16, "d": 1, "h": 4, "w": 5, "title": "signed16 ranged",
             "cal": {"signed": True}, "range": (10000, 50000), "fills": (
        (0, 1, 0, 4, 0, 5, 32768), (0, 1, 0, 4, 3, 5, 40000), (0, 1, 1, 2, 1, 2, 65535))},
    "cal16": {"bits": 16, "d": 1, "h": 4, "w": 5, "title": "cal16",
              "cal": {"func": 0, "coeff": (100.0, 0.5), "unit": "OD"}, "fills": (
        (0, 1, 0, 4, 0, 5, 1000), (0, 1, 0, 4, 3, 5, 40000), (0, 1, 1, 2, 1, 2, 65535))},
    "f32": {"bits": 32, "d": 1, "h": 4, "w": 5, "title": "float32", "fills": (
        (0, 1, 0, 4, 0, 5, 1.5), (0, 1, 0, 4, 3, 5, -12.25),
        (0, 1, 1, 2, 1, 2, ("bits", 0x7FC0DEAD)))},
    "f32r": {"bits": 32, "d": 1, "h": 4, "w": 5, "title": "float32 ranged",
             "range": (-5.5, 20.25), "fills": (
        (0, 1, 0, 4, 0, 5, 1.5), (0, 1, 0, 4, 3, 5, -12.25))},
    "rgb": {"bits": 24, "d": 1, "h": 4, "w": 5, "title": "colour", "fills": (
        (0, 1, 0, 4, 0, 5, 0x0A14C8), (0, 1, 0, 4, 3, 5, 0xFF8040),
        (0, 1, 1, 2, 1, 2, 0x00FFFFFF), (0, 1, 3, 4, 0, 1, 0))},
    # ---- stacks -------------------------------------------------------------
    "st8": {"bits": 8, "d": 3, "h": 3, "w": 4, "title": "stack8",
            "labels": ("one", "two", "three"), "fills": (
        (0, 3, 0, 3, 0, 4, 20), (0, 1, 0, 3, 0, 2, 5), (2, 3, 0, 3, 0, 4, 255),
        (1, 2, 1, 2, 2, 3, 128))},
    "st8r": {"bits": 8, "d": 3, "h": 3, "w": 4, "title": "stack8 ranged",
             "range": (30, 90), "labels": ("one", "two", "three"), "fills": (
        (0, 3, 0, 3, 0, 4, 20), (0, 1, 0, 3, 0, 2, 5), (2, 3, 0, 3, 0, 4, 255))},
    "st16": {"bits": 16, "d": 3, "h": 3, "w": 4, "title": "stack16",
             "labels": ("a", "b", "c"), "fills": (
        (0, 3, 0, 3, 0, 4, 1000), (0, 1, 0, 3, 0, 2, 40000), (2, 3, 0, 3, 0, 4, 65535))},
    "sts16": {"bits": 16, "d": 3, "h": 3, "w": 4, "title": "stack signed16",
              "cal": {"signed": True}, "labels": ("a", "b", "c"), "fills": (
        (0, 3, 0, 3, 0, 4, 32768), (0, 1, 0, 3, 0, 2, 40000), (2, 3, 0, 3, 0, 4, 65535))},
    "stcal8": {"bits": 8, "d": 3, "h": 3, "w": 4, "title": "stack cal8",
               "cal": {"func": 0, "coeff": (100.0, 0.5), "unit": "OD"},
               "labels": ("a", "b", "c"), "fills": (
        (0, 3, 0, 3, 0, 4, 20), (0, 1, 0, 3, 0, 2, 5), (2, 3, 0, 3, 0, 4, 255))},
    "strgb": {"bits": 24, "d": 3, "h": 3, "w": 4, "title": "stack rgb",
              "labels": ("a", "b", "c"), "fills": (
        (0, 3, 0, 3, 0, 4, 0x0A14C8), (0, 1, 0, 3, 0, 2, 0xFF8040),
        (2, 3, 0, 3, 0, 4, 0x00FFFFFF))},
    "st32": {"bits": 32, "d": 3, "h": 3, "w": 4, "title": "stack32",
             "labels": ("a", "b", "c"), "fills": (
        (0, 3, 0, 3, 0, 4, 1.5), (0, 1, 0, 3, 0, 2, -12.25),
        (2, 3, 0, 3, 0, 4, ("bits", 0x7FC0DEAD)))},
    "stc256": {"bits": 8, "d": 3, "h": 3, "w": 4, "title": "stack indexed",
               "lut": "color", "color256": True, "labels": ("a", "b", "c"), "fills": (
        (0, 3, 0, 3, 0, 4, 20), (0, 1, 0, 3, 0, 2, 5), (2, 3, 0, 3, 0, 4, 255))},
    "hyp8": {"bits": 8, "d": 6, "h": 3, "w": 4, "title": "hyper8", "dims": (1, 3, 2),
             "fills": (
        (0, 6, 0, 3, 0, 4, 100), (0, 1, 0, 3, 0, 2, 1), (5, 6, 0, 3, 0, 4, 200))},
    "cmp8": {"bits": 8, "d": 4, "h": 3, "w": 4, "title": "composite8", "dims": (2, 2, 1),
             "composite": "cyan", "fills": (
        (0, 4, 0, 3, 0, 4, 150), (0, 1, 0, 3, 0, 2, 151), (1, 2, 0, 3, 0, 2, 40),
        (3, 4, 0, 3, 0, 4, 159))},
    "cmp8cal": {"bits": 8, "d": 4, "h": 3, "w": 4, "title": "composite8 cal",
                "dims": (2, 2, 1), "composite": "cyan",
                "cal": {"func": 0, "coeff": (100.0, 0.5), "unit": "OD"}, "fills": (
        (0, 4, 0, 3, 0, 4, 150), (0, 1, 0, 3, 0, 2, 151), (1, 2, 0, 3, 0, 2, 40),
        (3, 4, 0, 3, 0, 4, 159))},
}

SINGLE = ("a8", "a8r", "a8cal", "a8clip", "a8od", "inv8", "c256", "b16", "b16r",
          "s16", "s16r", "cal16", "f32", "f32r", "rgb")
STACKS = ("st8", "st8r", "st16", "sts16", "stcal8", "strgb", "st32", "stc256",
          "hyp8", "cmp8", "cmp8cal")
SPECIMEN_ORDER = SINGLE + STACKS


def _fill_value(v, bits):
    if isinstance(v, tuple):
        return struct.unpack("<f", struct.pack("<I", v[1] & 0xFFFFFFFF))[0]
    return v


def build(name: str) -> np.ndarray:
    """One specimen's `(depth, height, width)` volume, from the fill recipe alone.

    The same order the reference's `makeStack` applies, so `in_md5` joins the two sides.
    """
    s = SPECIMENS[name]
    a = np.zeros((s["d"], s["h"], s["w"]), dtype=DTYPE[s["bits"]])
    for z0, z1, y0, y1, x0, x1, value in s["fills"]:
        a[z0:z1, y0:y1, x0:x1] = _fill_value(value, s["bits"])
    return a


def digest(a) -> str:
    """MD5 of the little-endian bytes, slice 1 first — the reference's `stackDigest`."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def probe_points(w: int, h: int, d: int):
    """The nine coordinates, computed from the shape alone — the reference's `probeOf`."""
    return ((0, 0, 0), (w - 1, h - 1, 0), (0, 0, d - 1), (w - 1, h - 1, d - 1),
            (w // 2, h // 2, d // 2), (1 % w, 1 % h, 1 % d),
            (w // 3, h // 4, 0), (w - 1, 0, d // 2), (0, h - 1, d - 1))


def probe(a, bits: int) -> str:
    """The nine probes. **A 32-bit value is its float32 bit pattern**, because a decimal
    rendering cannot distinguish two NaN payloads and rounds everything else."""
    d, h, w = a.shape
    out = []
    for x, y, z in probe_points(w, h, d):
        v = a[z, y, x]
        if bits == 32:
            out.append(f"{struct.unpack('<I', struct.pack('<f', float(v)))[0]:08x}")
        elif bits == 24:
            out.append(f"{int(v) & 0xFFFFFFFF:08x}")
        else:
            out.append(str(int(v)))
    return "|".join(out)


def _colour_model():
    """The reference's `colourModel()` — a 256-entry palette whose consecutive-difference
    variance is large enough that `isPseudoColorLut()` is false, which is what
    `setTypeToColor256` requires. Deterministic, so both languages build the same one."""
    i = np.arange(256, dtype=np.int64)
    return np.stack([(i * 7) & 255, (i * 61) & 255, (i * 151) & 255],
                    axis=1).astype(np.uint8)


def make_image(name: str):
    """One specimen as a PyFiji `ImagePlus`, freshly built.

    **The order matters and is fixed to the reference's**: dimensions, then the LUT, then
    the calibration through `set_calibration` (which is what sets `bit_depth` and can
    disable what was just installed), then `COLOR_256`, then the display range. Building it
    in a different order gives a different `bit_depth` and so a different cTable length.
    """
    from pyfiji.ij1 import composite_image, image_plus, image_stack
    from pyfiji.ij1 import calibration as cal_mod
    from pyfiji.ij1 import lut as lut_mod

    s = SPECIMENS[name]
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
                  24: image_plus.COLOR_RGB}[s["bits"]]
    volume = build(name)
    imp = image_plus.ImagePlus(
        s["title"], volume.reshape(1, s["d"], 1, s["h"], s["w"]), image_type)
    if "dims" in s:
        imp.set_dimensions(*s["dims"])
    if s.get("lut") == "invert":
        imp.color_model = lut_mod.inverting()
    elif s.get("lut") == "color":
        imp.color_model = lut_mod.Lut(_colour_model())
    if "cal" in s:
        cal = imp.calibration
        if s["cal"].get("signed"):
            cal.set_signed_16bit()
        else:
            cal.set_function(s["cal"]["func"], s["cal"]["coeff"], s["cal"]["unit"],
                             bool(s["cal"].get("zeroClip")))
        imp.set_calibration(cal)
    if s.get("color256"):
        # `ImagePlus.setTypeToColor256` (`:1422-1430`) — an 8-bit image whose LUT is a
        # colour LUT and not a pseudocolour one. The palette above satisfies both tests, so
        # the type is asserted rather than tested for here; the reference's `intype` column
        # is what says ij1 agreed.
        imp.image_type = image_plus.COLOR_256
    if "labels" in s:
        # **`ImagePlus.slice_labels` and not the cached stack's**, because `set_stack` clears
        # the cache — so a label written onto a throwaway `Stack` is gone by the time the
        # conversion reads it. ADR 0007 keeps the canonical copy on the image and
        # `image_stack.stack_of` carries it onto each stack it builds.
        imp.slice_labels = list(s["labels"])
    if "range" in s:
        imp.set_display_range(*s["range"])
    if "composite" in s:
        imp = composite_image.wrap(imp, composite_image.COMPOSITE)
        if s["composite"] != "plain":
            composite_image.set_channel_lut(
                imp, composite_image.lut_from_color(composite_image.COLORS[4]), 1)
    return imp


def write_synth() -> int:
    """Write each specimen's volume and print its digest.

    Not a fixture anything reads back: it is a **listing**, and its job is to make a recipe
    edit visible as a changed digest before the five-second jjs step runs rather than after.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        s = SPECIMENS[name]
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        shape = f'{s["w"]}x{s["h"]}x{s["d"]}'
        extra = "".join(f" {k}={s[k]!r}" for k in
                        ("dims", "labels", "cal", "range", "lut", "color256", "composite")
                        if k in s)
        print(f'{name:8s} {shape:8s} {s["bits"]:2d}-bit  {digest(a)}  '
              f'{s["title"]!r}{extra}')
        print(f'         probe={probe(a, s["bits"])}')
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


# ---------------------------------------------------------------------------
# --compare
# ---------------------------------------------------------------------------

#: What the reference records about the *outcome* of a row, and therefore what `--compare`
#: reads. Asserted against the reference's header in `tests/test_convert32.py`, because a
#: column quietly dropped from one side still reports "every cell agrees".
RESULT_COLUMNS = ("outcome", "title", "type", "bits", "dims", "stacksize", "hyper",
                  "composite", "mode", "luts", "range", "palette",
                  "calfunc", "calcoeff", "calbits", "calunit", "calibrated", "calzero",
                  "ctablen", "ctabvals", "out_md5", "probe", "outdepth", "labels",
                  "changes", "locked", "roi", "abort", "log", "error", "answer")

#: The columns that describe the *input* — the recipe half of the join, plus the three
#: pre-conversion readings that make a row self-describing.
INPUT_COLUMNS = ("group", "door", "specimen", "in_md5", "arg",
                 "intype", "inrange", "inctab")

#: **And those three are compared, not merely recorded.** A column that is written and never
#: diffed is a column that cannot fail — which a mutation found: skipping `setImage` inside
#: `ImagePlus.set_calibration` leaves `bit_depth` at UNKNOWN, so a calibrated 16-bit
#: specimen's table comes out 256 entries long instead of 65,536, and nothing noticed because
#: `inctab` sat on the input side of the join. They are pre-conversion *readings* of the
#: specimen, so they belong to the answer as much as the range does.
PRE_COLUMNS = ("intype", "inrange", "inctab")

#: **Two cells PyFiji is expected to disagree on, each with the decision that says why.**
#: Keyed by `(group, door, specimen, column)`, printed as a named line by `--compare` and
#: asserted exactly — count, key and reason — by `tests/test_convert32.py`. A divergence that
#: is merely tolerated becomes a divergence nobody remembers; one that has to be listed here
#: to pass is one a later ticket can find.
KNOWN_DIVERGENCES = {
    ("cmd", "Converter.run", "hyp8", "locked"): (
        "ADR 0008 — `Converter.run` unlocks in a `finally` where ij1 unlocks on the "
        "success path only (`Converter.java:28-31`), so ij1 leaves the image permanently "
        "locked when `StackConverter:219`'s ClassCastException escapes and PyFiji does not. "
        "The decision predates this ticket; the row is what makes it measurable."),
    ("sentinel", "ColorProcessor", "-", "answer"): (
        "`ImagePlus.setDisplayRange` on an RGB image reaches "
        "`ColorProcessor.setMinAndMax`, which applies a 256-entry table to the **pixels** "
        "(`:181-185`) where PyFiji only stores the range. Found by #91 at "
        "`color_processor.set_min_and_max`, deliberately deferred there because closing it "
        "means re-measuring the DICOM and canvas references — and now backed by a measured "
        "row rather than by prose."),
}

#: A row ij1 threw on is compared on everything **except** the exception's own text, which
#: would be matching the JVM's wording. `answer` is therefore dropped for those rows and the
#: named tests pin the two that reach it. Stronger than #91's convention, which compared
#: `outcome` alone: the `hyp8` throw lands *after* the conversion, so the image columns are
#: exactly what says the failure is in the same place.
THREW_COLUMNS = tuple(c for c in RESULT_COLUMNS if c != "answer")


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run the jjs step first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def _js(x) -> str:
    """Nashorn prints a Java `double` as a **JavaScript** number — `measuring.md` §1."""
    x = float(x)
    if x != x:
        return "NaN"
    if x in (float("inf"), float("-inf")):
        return "Infinity" if x > 0 else "-Infinity"
    if x == int(x) and abs(x) < 1e21:
        return str(int(x))
    return repr(x)


def _hex_float(v) -> str:
    return f"{struct.unpack('<I', struct.pack('<f', float(v)))[0]:08x}"


def _palette_cell(imp) -> str:
    """The front processor's `IndexColorModel` as 768 planar bytes, digested.

    A composite is excluded for #91's documented reason (ij1 answers the grey ramp until
    `updateImage` runs; PyFiji's `color_model` getter derives the channel's palette eagerly),
    and an RGB image has a `DirectColorModel` and so no palette at all.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    if imp.composite:
        return "composite"
    if imp.image_type == COLOR_RGB:
        return "-"
    palette = np.asarray(imp.color_model.palette, dtype=np.uint8)
    if palette.shape[0] != 256:
        return "notsize256"
    return hashlib.md5(palette.T.tobytes()).hexdigest()


def _luts_cell(imp) -> str:
    """Per channel, the palette digest and the range inside it — `-` for a non-composite.

    **An unset range reads `0:0`**, because ij1's `LUT.min`/`max` are plain `double` fields
    with no flag beside them and `getChannelLut` hands them back whatever they are.
    """
    if not imp.composite:
        return "-"
    out = []
    for c in range(imp.n_channels):
        lut = imp.luts[c]
        raw = lut.get_bytes()
        cell = "notsize256" if raw is None else hashlib.md5(raw).hexdigest()
        lo = 0.0 if lut.min is None else lut.min
        hi = 0.0 if lut.max is None else lut.max
        out.append(f"{cell}@{_js(lo)}:{_js(hi)}")
    return "|".join(out)


def _cal_cells(cal) -> dict[str, str]:
    coeff = "-"
    if cal.coefficients is not None:
        coeff = ",".join(_js(c) for c in cal.coefficients)
    return {"calfunc": str(cal.function), "calcoeff": coeff,
            "calbits": str(cal.bit_depth), "calunit": cal.value_unit,
            "calibrated": "true" if cal.calibrated() else "false",
            "calzero": "true" if cal.zero_clip else "false"}


def _ctab_cells(cal) -> dict[str, str]:
    """The table's length and four of its entries, as float32 bit patterns."""
    table = cal.c_table()
    if table is None:
        return {"ctablen": "-", "ctabvals": "-"}
    n = len(table)
    idx = (0, 1, n // 2, n - 1)
    return {"ctablen": str(n),
            "ctabvals": "|".join(_hex_float(table[i]) for i in idx)}


def _labels_cell(imp) -> str:
    from pyfiji.ij1 import image_stack

    stack = image_stack.stack_of(imp)
    if stack.size() == 0:
        return "-"
    return "|".join("~" if lab is None else str(lab).replace("\t", " ")
                    for lab in stack.labels)


def _roi_cell(imp) -> str:
    """The reference prints `java.awt.Rectangle`'s own `toString`, so this does too — the
    ROI is a rectangle in every row that has one."""
    if imp.roi is None:
        return "-"
    x, y, w, h = imp.roi.x, imp.roi.y, imp.roi.width, imp.roi.height
    return f"java.awt.Rectangle[x={x},y={y},width={w},height={h}]"


def image_cells(imp) -> dict[str, str]:
    """Everything a converted `ImagePlus` is, as a row's cells.

    Kept here rather than in the test, so `--compare` and `tests/test_convert32.py` cannot
    drift apart on how a result is read.
    """
    from pyfiji.ij1 import image_stack

    if imp is None:
        return {"outcome": "NULL"}
    stack = image_stack.stack_of(imp)
    volume = stack.volume()
    lo, hi = imp.display_range()
    cells = {
        "outcome": "OK",
        "title": imp.title,
        "type": str(imp.image_type),
        "bits": str(imp.bit_depth()),
        "dims": f"{imp.n_channels}/{imp.n_slices}/{imp.n_frames}",
        "stacksize": str(imp.stack_size()),
        "hyper": "true" if imp.is_hyperstack() else "false",
        "composite": "true" if imp.composite else "false",
        "mode": str(imp.display_mode) if imp.composite else "-",
        "luts": _luts_cell(imp),
        "range": f"{_js(lo)}/{_js(hi)}",
        "palette": _palette_cell(imp),
        "out_md5": digest(volume),
        "probe": probe(volume, imp.bit_depth()),
        "outdepth": str(stack.size()),
        "labels": _labels_cell(imp),
        "changes": "true" if imp.changes else "false",
        "locked": "true" if imp.locked else "false",
        "roi": _roi_cell(imp),
    }
    cells.update(_cal_cells(imp.calibration))
    cells.update(_ctab_cells(imp.calibration))
    return cells


def _in_cells(imp) -> dict[str, str]:
    """The three pre-conversion readings the reference records per row."""
    lo, hi = imp.display_range()
    table = imp.calibration.c_table()
    return {"intype": str(imp.image_type),
            "inrange": f"{_js(lo)}/{_js(hi)}",
            "inctab": "-" if table is None else str(len(table))}


def _log_cells() -> dict[str, str]:
    """The Log and the error channel, drained.

    **PyFiji's `IJ.error` writes into the Log with an `<<error>>` prefix** — a declared
    divergence, since a dialog PyFiji cannot draw must not be silently swallowed — so those
    entries are filtered out of the `log` cell and `IJ.get_error_message()` supplies the
    `error` one. ij1's Log would not have them: `IJ.error` shows a `MessageDialog`.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.ij import IJ

    lines = [s for s in IJ.logs if not s.startswith("<<error>>")]
    msg = IJ.get_error_message()
    return {"log": "\\n".join(lines) if lines else "-",
            "error": "-" if msg is None else str(msg).replace("\n", "\\n"),
            "abort": "true" if macro.aborted() else "false"}


def _reset_world():
    from pyfiji.ij1 import macro
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.undo import Undo
    from pyfiji.ij1.window_manager import WindowManager

    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.progress.clear()
    IJ.get_error_message()
    macro.reset_abort()
    Undo.reset()
    WindowManager.reset()


def _run_door(row: dict[str, str], imp):
    """The three conversion doors, dispatched by the reference's own `group`."""
    from pyfiji.ij1 import converter
    from pyfiji.ij1.image_converter import ImageConverter
    from pyfiji.ij1.stack_converter import StackConverter
    from pyfiji.ij1.window_manager import WindowManager

    group = row["group"]
    if group == "ic":
        ImageConverter(imp).convert_to_gray32()
        return
    if group == "sc":
        StackConverter(imp).convert_to_gray32()
        return
    if group == "cmd":
        if imp is None:
            converter.Converter().run(row["arg"])
            return
        WindowManager.set_current_image(imp)
        try:
            converter.Converter().run(row["arg"])
        finally:
            WindowManager.reset()
        return
    raise AssertionError(f'no door for group {group!r}')


#: The reference's `cmd` rows carry no column for the three extras `convertRow` applies, so
#: they are keyed by **position within the group** — the same list, in the same order, on
#: both sides. Named here rather than inferred, because a silent mismatch would compare the
#: wrong row against the wrong setup.
CMD_EXTRAS = {21: {"roi": True}, 22: {"changes": True}, 23: {"lock": True}}


def pyfiji_row(row: dict[str, str], cmd_index: int | None = None) -> dict[str, str]:
    """PyFiji's answer for one reference row, as the same cells."""
    from pyfiji.ij1.image_converter import NotTranscribed
    from pyfiji.ij1.roi import Roi

    blank = {c: "-" for c in RESULT_COLUMNS}
    group = row["group"]
    if group in ("cal", "setimg", "live", "sentinel"):
        return dict(blank, **_answer_row(row))

    _reset_world()
    name = row["specimen"]
    if name == "-":
        # The no-current-image row: `Converter.run` reaches `IJ.noImage()`.
        try:
            _run_door(row, None)
            cells = dict(blank, outcome="OK")
        except NotTranscribed:
            return dict(blank, outcome="REFUSED")
        cells.update(_log_cells())
        return cells

    imp = make_image(name)
    extra = CMD_EXTRAS.get(cmd_index) if group == "cmd" else None
    if extra:
        if extra.get("roi"):
            imp.roi = Roi(1, 1, 2, 2)
        if extra.get("changes"):
            imp.changes = True
        if extra.get("lock"):
            imp.lock()
    pre = _in_cells(imp)
    try:
        _run_door(row, imp)
        cells = dict(blank, **image_cells(imp))
    except NotTranscribed as exc:
        return dict(blank, outcome="REFUSED", answer=str(exc))
    except (TypeError, ValueError) as exc:
        # `UnsupportedConversion` is a `ValueError` and stands in for ij1's
        # `IllegalArgumentException`; the `ClassCastException` at `StackConverter:219` is a
        # `TypeError`. Both leave the image half-converted, and the columns below say so —
        # which is why the row is read **after** the throw, exactly as the reference does.
        cells = dict(blank, outcome="THREW", answer=type(exc).__name__)
        try:
            cells.update({k: v for k, v in image_cells(imp).items() if k != "outcome"})
        except Exception:                                     # noqa: BLE001
            pass
        cells.update(_log_cells())
        cells.update(pre)
        return cells
    cells.update(_log_cells())
    cells.update(pre)
    return cells


def _answer_row(row: dict[str, str]) -> dict[str, str]:
    """The four groups whose observable is a string rather than an image."""
    if row["group"] == "cal":
        return _cal_answer(row)
    if row["group"] == "setimg":
        return _setimg_answer(row)
    if row["group"] == "live":
        return _live_answer(row)
    return _sentinel_answer(row)


#: The reference's seven calibrations, keyed by its own `door` cell: `(function,
#: coefficients, bitDepth)`. `bitDepth` is set by reflection there and assigned directly
#: here, because it is what `makeCTable` branches on and neither language has a setter.
CAL_CASES = {
    "none": (20, None, 0),
    "signed": (0, (-32768.0, 1.0), 16),
    "affine": (0, (100.0, 0.5), 16),
    "affine8": (0, (100.0, 0.5), 8),
    "flat": (0, (42.0, 0.0), 8),
    "od": (21, None, 8),
    "exprec": (13, (10.0, 0.001, 2.0), 8),
}


def _make_cal(door: str):
    from pyfiji.ij1 import calibration as cal_mod

    function, coeff, bit_depth = CAL_CASES[door]
    cal = cal_mod.Calibration()
    cal.bit_depth = bit_depth
    if function != 20 or coeff is not None:
        cal.set_function(function, coeff, "OD")
    return cal


def _cal_answer(row: dict[str, str]) -> dict[str, str]:
    cal = _make_cal(row["door"])
    v = float(row["arg"])
    try:
        answer = "|".join((_js(cal.get_c_value(v)),
                           _js(cal.get_c_value_int(int(v))),
                           _js(cal.get_raw_value(v))))
    except Exception as exc:                                  # noqa: BLE001
        answer = f"THREW:{type(exc).__name__}"
    cells = {"outcome": "OK", "answer": answer}
    cells.update(_cal_cells(cal))
    cells.update(_ctab_cells(cal))
    return cells


def _setimg_answer(row: dict[str, str]) -> dict[str, str]:
    """The `setimg` rows build a **bare** `new Calibration()` — `bitDepth` at UNKNOWN.

    That is not the same input as the `cal` group's, which sets `bitDepth` by reflection, and
    it is the whole point of the group: `setImage`'s disable arm tests
    `newBitDepth!=bitDepth && bitDepth!=UNKNOWN`, so a fresh calibration attached to an 8- or
    16-bit image is left alone and only the GRAY32/COLOR_RGB arms fire.
    """
    from pyfiji.ij1 import calibration as cal_mod

    imp = make_image(row["specimen"])
    cal = cal_mod.Calibration()
    if row["door"] == "signed":
        # `setSigned16BitCalibration`'s **body** (`Calibration.java:495-500`) rather than
        # PyFiji's `set_signed_16bit`, which additionally sets `bit_depth = 16` — a
        # workaround for the `setImage` hook PyFiji did not have until #92, retained because
        # its callers all mutate `imp.calibration` in place and so never reach one.
        cal.set_function(0, (-32768.0, 1.0), cal_mod.DEFAULT_VALUE_UNIT)
    elif row["door"] == "affine":
        cal.set_function(0, (100.0, 0.5), "OD")
    elif row["door"] == "od":
        cal.set_function(21, None, "OD")
    before = f"f={cal.function} bd={cal.bit_depth} u={cal.value_unit}"
    cal.set_image(imp)
    after = (f"f={cal.function} bd={cal.bit_depth} u={cal.value_unit} "
             f"cal={'true' if cal.calibrated() else 'false'}")
    return {"outcome": "OK", "type": str(imp.image_type), "bits": str(imp.bit_depth()),
            "answer": f"{before} -> {after}",
            "calfunc": str(cal.function), "calbits": str(cal.bit_depth),
            "calunit": cal.value_unit,
            "calibrated": "true" if cal.calibrated() else "false"}


def _live_answer(row: dict[str, str]) -> dict[str, str]:
    """The two `live` rows: the local calibration is the image's own, and `setType` disables
    it in place — but only when the type actually changed."""
    from pyfiji.ij1 import type_converter
    from pyfiji.ij1.image_plus import GRAY16, GRAY32

    imp = make_image(row["specimen"])
    cal = imp.calibration
    if row["door"] == "setProcessor":
        same = imp.calibration is cal
        before = (f"cal={'true' if cal.calibrated() else 'false'} f={cal.function} "
                  f"bd={cal.bit_depth}")
        ip = imp.processor()
        out = type_converter.convert_to_float(ip, ip.c_table)
        imp.set_processor(None, out.pixels, GRAY32)
        mid = (f"cal={'true' if cal.calibrated() else 'false'} f={cal.function} "
               f"bd={cal.bit_depth}")
        imp.set_calibration(cal)
        still = imp.calibration is cal
        answer = (f"sameObjectBefore={'true' if same else 'false'} {before} -> {mid} "
                  f"sameObjectAfterSetCalibration={'true' if still else 'false'}")
    else:
        before = f"cal={'true' if cal.calibrated() else 'false'}"
        ip = imp.processor()
        out = type_converter.convert_to_short(ip, True)
        imp.set_processor(None, out.pixels, GRAY16)
        answer = (f"sameObject={'true' if imp.calibration is cal else 'false'} {before} "
                  f"-> cal={'true' if cal.calibrated() else 'false'}")
    return {"outcome": "OK", "type": str(imp.image_type), "answer": answer}


#: The reference's four `sentinel` rows drive real ij1 processors. PyFiji has none — ADR
#: 0007 keeps the range on the LUT — so the equivalent is a one-plane image of each type,
#: and the mapping from a processor class to an image type is written here rather than
#: assumed.
SENTINEL_TYPES = {"ByteProcessor": (8, (7, 8, 9, 200)),
                  "ShortProcessor": (16, (7, 8, 9, 200)),
                  "FloatProcessor": (32, (1.0, 2.0, 3.0, 4.0)),
                  "ColorProcessor": (24, (0x00AABBCC, 0x00112233, 0x00445566,
                                          0x00778899))}


def _sentinel_answer(row: dict[str, str]) -> dict[str, str]:
    from pyfiji.ij1 import image_plus

    bits, values = SENTINEL_TYPES[row["door"]]
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
                  24: image_plus.COLOR_RGB}[bits]

    def fresh():
        a = np.array(values, dtype=DTYPE[bits]).reshape(1, 1, 1, 2, 2)
        return image_plus.ImagePlus("s", a, image_type)

    def cell(imp):
        lo, hi = imp.display_range()
        v = imp.plane()[0, 0]
        px = _hex_float(v) if bits == 32 else f"{int(v) & 0xFFFFFFFF:08x}"
        return f"{_js(lo)}/{_js(hi)} px0={px}"

    a = fresh()
    before = cell(a)
    a.set_display_range(0, 0)
    zero = cell(a)
    b = fresh()
    b.set_display_range(10, 20)
    return {"outcome": "OK",
            "answer": f"before {before} | (0,0) -> {zero} | (10,20) -> {cell(b)}"}


def compare() -> int:
    rows = read_reference()
    bad: list[tuple[dict, dict, list[str]]] = []
    declared: list[tuple[dict, dict, list[str]]] = []
    skipped: collections.Counter[str] = collections.Counter()
    cells = 0
    cmd_index = -1
    for r in rows:
        if r["group"] == "cmd":
            cmd_index += 1
        got = pyfiji_row(r, cmd_index if r["group"] == "cmd" else None)
        if got["outcome"] in ("REFUSED", "NOT RUN"):
            skipped[f'{got["outcome"]}: {r["group"]}/{r["specimen"]}'] += 1
            continue
        columns = (THREW_COLUMNS if "THREW" in (r["outcome"], got["outcome"])
                   else RESULT_COLUMNS)
        if r["specimen"] != "-" and r["group"] in ("ic", "sc", "cmd"):
            columns = columns + PRE_COLUMNS
        diff = [c for c in columns if str(r[c]) != str(got.get(c))]
        cells += len(columns)
        if not diff:
            continue
        key = (r["group"], r["door"], r["specimen"])
        if all((*key, c) in KNOWN_DIVERGENCES for c in diff):
            declared.append((r, got, diff))
        else:
            bad.append((r, got, diff))

    ok = len(rows) - sum(skipped.values()) - len(bad) - len(declared)
    print(f"{len(rows)} reference rows, {cells} cells: {ok} rows agree, "
          f"{len(bad)} disagree, {len(declared)} diverge by decision, "
          f"{sum(skipped.values())} not answerable")
    for reason, n in skipped.most_common():
        print(f"    {n:4d}  {reason}")
    for r, got, diff in declared:
        for c in diff:
            print(f'  DECLARED  {r["group"]}/{r["door"]}/{r["specimen"]} {c}: '
                  f'{KNOWN_DIVERGENCES[(r["group"], r["door"], r["specimen"], c)]}')
    for r, got, diff in bad[:25]:
        where = " ".join(f'{c}={r[c]!r}->{got.get(c)!r}' for c in diff)
        print(f'  {r["group"]:8s} {r["door"]:28s} {r["specimen"]:9s} '
              f'{r["arg"][:8]:8s}  {where[:400]}')
    if len(bad) > 25:
        print(f"  ... and {len(bad) - 25} more")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens and print their digests")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the committed reference")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.compare:
        return compare()
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
