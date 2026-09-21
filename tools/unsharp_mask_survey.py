"""Compare PyFiji's `Process ▸ Filters ▸ Unsharp Mask...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/unsharp_mask_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/unsharp_mask_reference.js
    .venv/Scripts/python.exe tools/unsharp_mask_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** —
`docs/agents/measuring.md` §3 — and `--measure` is the door that runs it, which is the
shape `writer_survey` gave the pair: an unattended session cannot type a `jjs` command
line, and the same measurement behind a tool's flag can. Findings in
`docs/wayfinder/unsharp-mask-rows.md` ([#448](https://github.com/aseeber/PyFiji/issues/448)).

NOTHING IS OPENED, BECAUSE `ij.io.Opener` LOADS THE PREFERENCES
==============================================================

#89's rule, and it bites here for #87's reason: everything under this row reaches
`GaussianBlur.blur1Direction`, which reads `Prefs.getThreads()` at `GaussianBlur.java:277`.
A run that had loaded the team's `IJ_Prefs.txt` would have measured the team's thread count
without saying so. So both sides build the specimens from the same **fill recipe** — a list
of `(y0, y1, x0, x1, value)` rectangles — `in_md5` is the join, and `prefs.loaded` in the
env table is what says the run stayed clean.

WHAT EACH SPECIMEN SEPARATES
============================

    f32       32-bit, 16x24, spanning five decades with a hard vertical edge. The unsharp
              mask *amplifies*: `1/(1-w)` is 2.5 at the default weight, so an edge is where
              the overshoot this filter exists to produce actually lands.
    impulse32 a lone spike on zero, 9x9. The blurred copy is the kernel; the subtraction
              turns it into the kernel with a negative lobe, which is the whole output and
              the clearest single picture of what the class does.
    flat32    constant 77.5. `(c - w*c)/(1-w)` is `c` for every finite `c` and `w != 1`,
              so this specimen is the **control**: the answer must come back bit for bit
              equal to the input, and any accumulated rounding shows as a failure here
              before it shows anywhere else.
    nan32     NaN with a chosen payload, both infinities and a negative zero. `inf - inf`
              inside the convolution makes one NaN and the subtraction at `:56` makes a
              second, so this is the specimen that needs `qnan_md5`.
    plain8    8-bit, 24x16, edge plus impulse plus both corners — the `runner` group's
              8-bit arm, and the only place `ByteProcessor.setPixels`' `+0.5f` rounding and
              its 0..255 clamp are reached.
    tiny8     8-bit 5x3: small enough that `reduceBy` clamps to `length` and `maxRadius` is
              bumped to 50 from a line five pixels long.
    imp16     16-bit with half of it at 65535. The overshoot is the only filter here that
              can drive `ShortProcessor.setPixels`' 65535f clamp from *below* the ceiling.
    rgb       24-bit. Three channels through one `sharpenFloat`, one pixel at alpha 0 that
              `ColorProcessor.setPixels`' resetMask must keep, and the one specimen whose
              display range is not touched at all.

Every pixel is explicit arithmetic — no RNG. The specimens are not committed (they live
under `build/`, which is gitignored); `--compare` rebuilds them and checks each digest
against the `in_md5` column the reference recorded.

WHY THE TWO SIDES OF THE `runner` GROUP ARE NOT THE SAME SHAPE
==============================================================

The oracle spells out `PlugInFilterRunner.java:249-260` by hand — four lines around the
filter — because driving the real runner would have needed the `java.awt.Dialog` this
instrument opens none of. `pyfiji_row` does the opposite: it drives **PyFiji's actual
`PlugInFilterRunner`** through a macro, because that is the half of the row that was
broken. The comparison is therefore ij1's four lines against PyFiji's machine, which is
the comparison worth having: a runner that took the snapshot and threw it away — which is
what this tree did until #448 — fails the `runner` group and passes everything else.
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "unsharp-mask-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "unsharp-mask-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "unsharp-mask-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "unsharp_mask_reference.js"

#: ij1's four `getBitDepth()` answers and the numpy dtype each specimen is built in.
#: 24 is RGB, which occupies 32 bits — `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: `(bits, h, w, fills)`, a fill being `[y0, y1, x0, x1, value]` applied in order over a
#: zero background. **Mirrored literally in `tools/unsharp_mask_reference.js`**; `in_md5`
#: is what says the two agree. A value written as `("bits", n)` is a float32 **bit
#: pattern**, which is the only way to put a chosen NaN payload or a negative zero in a
#: specimen and have both languages agree on it.
SPECIMENS = {
    "f32": (32, 24, 16, [
        [0, 24, 0, 16, -1000.0], [0, 24, 8, 16, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]),
    "impulse32": (32, 9, 9, [[4, 5, 4, 5, 100.0]]),
    "flat32": (32, 8, 8, [[0, 8, 0, 8, 77.5]]),
    "nan32": (32, 8, 12, [
        [0, 8, 0, 12, 1.0],
        [3, 4, 4, 5, ("bits", 0x7FC0DEAD)],
        [3, 4, 7, 8, ("bits", 0x7F800000)],
        [5, 6, 2, 3, ("bits", 0xFF800000)],
        [0, 1, 11, 12, ("bits", 0x80000000)],
        [6, 8, 8, 12, 4.0]]),
    "plain8": (8, 16, 24, [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]),
    "tiny8": (8, 3, 5, [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]),
    "imp16": (16, 16, 24, [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]),
    "rgb": (24, 16, 24, [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]),
}

SPECIMEN_ORDER = ("f32", "impulse32", "flat32", "nan32", "plain8", "tiny8", "imp16",
                  "rgb")

#: The rois the `roi` group drives, as `(x, y, w, h)` — the reference's `ROIS`.
#:
#: `inner` and `point` are shorter than their image and `column` is the full height, which
#: is the partition that matters: `GaussianBlur.java:177`'s `hasRoi` tests the **height**
#: and never the width, so `column` is not a roi as far as the snapshot is concerned.
ROIS = {
    "inner": (3, 2, 7, 6),
    "column": (4, 0, 5, 24),
    "point": (9, 8, 1, 1),
}
ROI_ORDER = ("inner", "column", "point")

#: The reference's columns, in order. `-` is an absent cell everywhere.
COLUMNS = ("group", "specimen", "door", "arg", "sigma", "weight", "roi", "state",
           "w", "h", "bits", "in_md5", "outcome", "out_md5", "qnan_md5", "payloads",
           "nan", "value", "range", "thr", "probe", "note")

#: The cells `--compare` diffs. `in_md5` is checked separately and earlier (it is the join,
#: not an answer), the shape columns and `arg`/`sigma`/`weight`/`roi`/`state` are inputs,
#: and `note` is prose — on a `THREW` row it carries a Java exception's `toString`, which
#: no transcription can be expected to spell.
RESULT_COLUMNS = ("outcome", "out_md5", "qnan_md5", "payloads", "nan", "value",
                  "range", "thr", "probe")

#: The four columns that carry a NaN's **bits**, and the only four this comparison ever
#: excuses. Which of two NaNs survives `a + b` is the JIT's register allocation and #87
#: measured ij1 answering it two ways at two indices of one line; `payloads` is in the list
#: because how many distinct payloads an output ends up with is a consequence of the same
#: choice. What stays asserted on those rows is the part that is a property of the
#: algorithm: `qnan_md5` (every finite pixel, and every NaN's *position*), `nan` (how many
#: there are), the display range and the outcome.
PAYLOAD_COLUMNS = ("out_md5", "probe", "payloads")

#: When those are excused: **when the reference's own output carries more than one distinct
#: NaN payload.** A rule and not a list of row numbers, so a specimen added later is covered
#: and a row that stops being ambiguous stops being excused.
PAYLOAD_RULE = "payloads > 1"

#: The second exemption, and it is a **named gap in this port rather than an ambiguity in
#: ij1**: `plugin_filter_runner._write_back:756-758` copies a filter's pixels into the
#: `ImagePlus`'s plane view and **not** its display range, because ADR 0007's `Plane` is a
#: value object and the range lives on the image's LUT. ij1 has no such seam — its
#: processor *is* the image's — so `setPixels`' trailing `setMinAndMax` is already on the
#: image the moment it runs.
#:
#: It shows on exactly the two 32-bit `runner` rows, where the range ij1 reports is the
#: **pre-blur** one that `ip.snapshot()` fixed (`FloatProcessor.java:243-251`) and PyFiji
#: re-scans the sharpened pixels instead. The other four rows agree by arithmetic and not
#: by luck being fixed: an 8-bit range is `ByteProcessor`'s 0..255 field initialisers, RGB's
#: is `ColorProcessor`'s, and `imp16`'s input already spans its type.
#:
#: **Excused here and pinned in `tests/test_unsharp_mask.py`**, with ij1's two values
#: spelled out, so the day `_write_back` carries a range the pin goes red and says to delete
#: this rule rather than the exemption quietly covering a regression for ever.
RUNNER_RANGE_RULE = "group == 'runner' and column == 'range'"

#: The macro options `pyfiji_row`'s `runner` group installs, which is the string
#: `BatchProcessor.java:334` writes for this row — `run("Unsharp Mask...",
#: "radius=1 mask=0.60")`. The keys are the first words of the two labels lowercased, which
#: is how `GenericDialog.getNextNumber` finds them in macro mode.
#:
#: **It names no `stack` key**, so `IJ.setupDialog` takes `IJ.java:1266`'s bare
#: `return flags` and no *Process all N images?* box is reached — the same suppression
#: `shadows_survey` documents, and the reason every specimen here is a single plane.
MACRO_OPTIONS = "radius=1.0 mask=0.60 "


def _fill_value(v):
    """A fill's value, where `("bits", n)` is a float32 **bit pattern**."""
    if isinstance(v, (list, tuple)):
        return float(np.uint32(v[1]).view(np.float32))
    return v


def build(name: str) -> np.ndarray:
    """The specimen `name`, as the 2-D array `Plane.pixels` wants."""
    bits, h, w, fills = SPECIMENS[name]
    a = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, value in fills:
        a[y0:y1, x0:x1] = _fill_value(value)
    return a


def digest(a) -> str:
    """The pixel digest both sides record — little-endian raw bytes in C order.

    The same bytes `numpy.tobytes()` produces and the same ones the reference's
    `pixelDigest` writes into a `ByteBuffer`, so an untouched specimen agrees and an edited
    builder does not.
    """
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def qnan(a: np.ndarray, bits: int) -> tuple[str, int, int]:
    """`(digest with every NaN canonicalised, distinct payloads, NaN count)`.

    Mirrors the oracle's `qnanDigest`. See `PAYLOAD_COLUMNS` for why the canonical form is
    the one that gets asserted unconditionally.
    """
    if bits != 32:
        return digest(a), 0, 0
    words = np.ascontiguousarray(a, dtype=np.float32).view(np.uint32).copy()
    is_nan = (words & 0x7FFFFFFF) > 0x7F800000
    payloads = len(np.unique(words[is_nan]))
    count = int(is_nan.sum())
    words[is_nan] = 0x7FC00000
    return hashlib.md5(words.tobytes()).hexdigest(), payloads, count


def double_bits(v: float) -> str:
    """`Long.toHexString(Double.doubleToRawLongBits(v))`, which is what the oracle writes.

    Unsigned and with no leading zeros, so a `format(bits, "x")` is the whole of it — and
    the oracle uses the *static* `Long.toHexString` rather than `aLong.toString(16)`
    precisely so that this side has no sign to reconcile. See its declaration comment.
    """
    return format(struct.unpack("<Q", struct.pack("<d", float(v)))[0], "x")


def probe_points(w: int, h: int) -> tuple[tuple[int, int], ...]:
    """The four corners, the four edge midpoints and the centre, deduplicated.

    y outer and x inner, which is the order the oracle's `probePoints` builds them in.
    `md5` is what discriminates; these are so a failure can be read without re-running
    anything.
    """
    xs, ys = (0, w // 2, w - 1), (0, h // 2, h - 1)
    seen, out = set(), []
    for y in ys:
        for x in xs:
            if (x, y) not in seen:
                seen.add((x, y))
                out.append((x, y))
    return tuple(out)


def _cell(value, bits: int) -> str:
    if bits == 8:
        return f"{int(value) & 0xff:02x}"
    if bits == 16:
        return f"{int(value) & 0xffff:04x}"
    if bits == 24:
        return f"{int(value) & 0xffffffff:08x}"
    # A **reinterpret**, not a widen-and-narrow round trip: a NaN payload survives the
    # first and is only guaranteed not to be quietened by the second on this platform.
    return f"{np.float32(value).view(np.uint32):08x}"


def probe(a: np.ndarray, bits: int) -> str:
    """The probe cells, formatted as the reference formats them."""
    h, w = a.shape
    return "|".join(f"{x},{y}=" + _cell(a[y, x], bits)
                    for x, y in probe_points(w, h))


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads these files — both sides build from the recipe — so this is a
    **listing**, and its job is to make a recipe edit visible as a changed digest before the
    jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits = SPECIMENS[name][0]
        print(f"{name:10s} {a.shape[1]:3d}x{a.shape[0]:<3d} {bits:2d}-bit  "
              f"{digest(a)}  probe={probe(a, bits)}")
    print(f"\n{len(SPECIMEN_ORDER)} specimens under {SYNTH}")
    return 0


def read_env() -> dict[str, str]:
    import csv

    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def read_reference() -> list[dict[str, str]]:
    import csv

    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument** (`rank_filters_survey.measure`'s finding): the
    oracle catches a failed row into an `outcome=THREW` cell and keeps going, so a driver
    that trusted `subprocess.call` alone would go on to `--compare` against a truncated table
    and report the hole as a divergence.

    `rows.threw` is therefore **not** required to be zero here, which is the one place this
    driver differs from `shadows_survey`'s: five rows of this table are ij1 throwing on
    purpose — the `nosnap` group and one arm of `roi` — and they are the evidence that
    `SNAPSHOT` is load-bearing. What is checked instead is that the count is exactly the
    number those two groups can produce, so a *sixth* throw is a failure and not a shrug.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`, so run from anywhere else it writes two files into that
    directory and leaves the committed reference untouched — a success that measured nothing.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    # One jar, because `jjs -cp "a;b"` dies with `Illegal char <:>` — Nashorn hands the
    # whole string to `Paths.get` rather than splitting on `File.pathSeparator`.
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE)]
    print(" ".join(cmd))
    status = subprocess.call(cmd, cwd=str(REPO))
    if status != 0:
        return status
    if not ENV.exists():
        print(f"{ENV.name} was not written — the oracle did not reach its writer",
              file=sys.stderr)
        return 1
    env = read_env()
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this "
              "machine's thread count and not ij1 (#89) — the reference is not usable",
              file=sys.stderr)
        return 1
    if env.get("ij.instance") != "null":
        print("an ij.ImageJ was constructed, so this run is not the headless one the "
              "no-window claim rests on", file=sys.stderr)
        return 1
    rows = read_reference()
    threw = [r for r in rows if r["outcome"] == "THREW"]
    stray = [r for r in threw if r["group"] not in ("nosnap", "roi")]
    if stray:
        print(f"{len(stray)} THREW row(s) outside the nosnap and roi groups, where a "
              f"throw is the finding; see the `note` column of {REFERENCE.name}",
              file=sys.stderr)
        for r in stray:
            print(f"  {r['group']}/{r['specimen']}/{r['state']}: {r['note']}",
                  file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, {len(threw)} threw "
          f"(all in nosnap/roi), threads={env.get('threads')}, "
          f"instance={env.get('ij.instance')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def _plane(name: str):
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1.image_processor import Plane

    bits = SPECIMENS[name][0]
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16,
                  32: image_plus.GRAY32, 24: image_plus.COLOR_RGB}[bits]
    return Plane(pixels=build(name), image_type=image_type)


def _range_cell(plane) -> str:
    """`getMin()|getMax()` as the oracle writes it — the two doubles' bit patterns.

    `Plane.range()` is the port's `getMin()/getMax()` pair, including the *scan if unset*
    that makes reading it not free of consequence. Taken in the same order ij1's
    `setMinAndMax(fp.getMin(), fp.getMax())` takes it.
    """
    lo, hi = plane.range()
    return f"{double_bits(lo)}|{double_bits(hi)}"


def _blank() -> dict[str, str]:
    """Every answer cell absent, and the outcome `OK` until something says otherwise.

    `OK` is the default because the oracle's `cell()` writes `-` for an unset field and
    `OK` for a row that ran — so a group with no pixels (`statics`, `flags`, `macro`,
    `passes`) has `outcome=OK` and nothing else, and a `_blank` that defaulted the outcome
    to `-` would disagree with all 47 of them.
    """
    out = {c: "-" for c in RESULT_COLUMNS}
    out["outcome"] = "OK"
    return out


def _as_cell(value: str) -> str:
    """The oracle's `cell()`: an empty string is written `-`.

    One line, and it is here rather than inlined because the `macro` group's empty option
    string is the only row it changes and a reader would otherwise read that `-` as a
    missing measurement instead of as a measured empty string.
    """
    return "-" if value == "" else value


def _record(out: dict[str, str], plane, bits: int) -> None:
    qmd5, payloads, nan = qnan(plane.pixels, bits)
    out["outcome"] = "OK"
    out["out_md5"] = digest(plane.pixels)
    out["qnan_md5"] = qmd5
    out["payloads"] = str(payloads)
    out["nan"] = str(nan)
    out["range"] = _range_cell(plane)
    out["probe"] = probe(plane.pixels, bits)


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    **Shared with `tests/test_unsharp_mask.py` on purpose** — two spellings of *"what PyFiji
    answers"* is how a survey and a suite drift, and a drift here reads as ij1 changing its
    mind.

    A row PyFiji refuses comes back as `outcome=REFUSED` with the refusal in `note`;
    `--compare` counts those under the note rather than diffing them, which is how a named
    absence stays visible instead of turning into a divergence. `NullSnapshot` is **not** a
    refusal — it is the transcription of ij1's own `NullPointerException` and it has to
    match a `THREW` cell.
    """
    from pyfiji.ij1 import gaussian_blur, image_processor, plugin_filter, unsharp_mask
    from pyfiji.ij1.shortfall import NotTranscribed

    group, name = row["group"], row["specimen"]
    bits = SPECIMENS[name][0] if name in SPECIMENS else 0
    out = _blank()
    out["note"] = "-"
    try:
        if group == "statics":
            out["value"] = _statics_value(row, unsharp_mask, plugin_filter)
        elif group == "flags":
            arg = None if row["arg"] == "null" else row["arg"]
            imp = _image(name, {"null": 0, "n1": 1, "n17": 17}[row["state"]])
            out["value"] = str(unsharp_mask.UnsharpMask().setup(arg, imp))
        elif group == "macro":
            out["value"] = _as_cell(_macro_value(row, unsharp_mask))
        elif group == "passes":
            out["value"] = _passes_value(row, unsharp_mask)
        elif group == "runner":
            _runner_row(row, out, name, bits)
        else:                                            # sharpen, weight, roi, nosnap
            plane = _plane(name)
            roi = None if row["roi"] == "-" else ROIS[row["roi"]]
            snapshot = None
            if group != "nosnap" and row["state"] != "filter":
                plane, snapshot = image_processor.snapshot(plane)
            um = unsharp_mask.UnsharpMask()
            try:
                result = um.sharpen_float(plane, float(row["sigma"]),
                                          float(row["weight"]), roi=roi,
                                          snapshot=snapshot)
            except gaussian_blur.NullSnapshot as exc:
                out["outcome"] = "THREW"
                out["note"] = str(exc)
                return out
            _record(out, result, 32)
    except NotTranscribed as exc:
        refused = _blank()
        refused["outcome"] = "REFUSED"
        refused["note"] = str(exc)
        return refused
    return out


def _statics_value(row, unsharp_mask, plugin_filter) -> str:
    """The `statics` group's one cell: a double's bits, an int, or the bit union."""
    if row["door"] == "field":
        if row["arg"] == "sigma":
            return double_bits(unsharp_mask.SIGMA_S)
        if row["arg"] == "weight":
            return double_bits(unsharp_mask.WEIGHT_S)
        return str(unsharp_mask.SETUP_FLAGS)
    bits = {"DOES_ALL": plugin_filter.DOES_ALL,
            "SUPPORTS_MASKING": plugin_filter.SUPPORTS_MASKING,
            "CONVERT_TO_FLOAT": plugin_filter.CONVERT_TO_FLOAT,
            "SNAPSHOT": plugin_filter.SNAPSHOT,
            "KEEP_PREVIEW": plugin_filter.KEEP_PREVIEW}
    if row["arg"] == "union":
        union = 0
        for value in bits.values():
            union |= value
        return str(union)
    return str(bits[row["arg"]])


def _macro_value(row, unsharp_mask) -> str:
    """`showDialog`'s two halves of the pre-1.38u rule, without the dialog between them."""
    if row["state"] == "sigma/2.5":
        return double_bits(float(row["arg"]) / unsharp_mask.OLD_MACRO_SIGMA_RATIO)
    options = "" if row["arg"] == "(empty)" else row["arg"]
    if unsharp_mask.OLD_MACRO_KEY in options:
        return options.replace(unsharp_mask.OLD_MACRO_KEY, unsharp_mask.NEW_MACRO_KEY)
    return options


def _passes_value(row, unsharp_mask) -> str:
    """`nPasses` on the lazily-made `GaussianBlur`, or `null` when there is none yet."""
    um = unsharp_mask.UnsharpMask()
    if row["state"] == "fresh":
        return "null" if um.gb is None else str(um.gb.n_passes)
    if row["state"] == "sharpen only":
        _sharpen_impulse(um)
        return str(um.gb.n_passes)
    um.set_n_passes(int(row["arg"]))
    if row["state"].endswith("then sharpen"):
        _sharpen_impulse(um)
    return "null" if um.gb is None else str(um.gb.n_passes)


def _sharpen_impulse(um) -> None:
    from pyfiji.ij1 import image_processor

    plane, snapshot = image_processor.snapshot(_plane("impulse32"))
    um.sharpen_float(plane, 1.0, 0.6, snapshot=snapshot)


def _image(name: str, slices: int):
    """An `ImagePlus` of `slices` copies of the specimen, or `None` for zero."""
    from pyfiji.ij1 import image_plus

    if slices == 0:
        return None
    arr = np.repeat(build(name)[None, :, :], slices, axis=0)
    return image_plus.ImagePlus(name, arr if slices > 1 else arr[0])


#: The thresholds the `runner` group sets before the row, per bit depth — 8 and 16 are
#: `command-effects.tsv:331`'s own preconditions (`thr=51-199` on A, `61259-62009` on B) and
#: 32 is a pair that exists to show the direct arm *keeping* its threshold. `None` is RGB,
#: which cannot carry one.
RUNNER_THRESHOLDS = {8: (51.0, 199.0), 16: (61259.0, 62009.0), 32: (1.0, 2.0),
                     24: None}


def _runner_row(row, out, name: str, bits: int) -> None:
    """Drive PyFiji's real `PlugInFilterRunner` over the specimen, through a macro.

    The oracle's counterpart writes out `PlugInFilterRunner.java:249-260` by hand; this
    drives the machine. See the module docstring on why the two sides are different shapes,
    and `plugin_filter_runner._process_one_image` on the two lines #448 changed.
    """
    from pyfiji.ij1 import image_plus, macro, unsharp_mask
    from pyfiji.ij1 import plugin_filter_runner as pfr
    from pyfiji.ij1.image_plus import NO_THRESHOLD
    from pyfiji.ij1.window_manager import WindowManager

    imp = image_plus.ImagePlus.from_array("s", build(name).copy())
    thresholds = RUNNER_THRESHOLDS[bits]
    if thresholds is not None:
        imp.min_threshold, imp.max_threshold = thresholds
    WindowManager.reset()
    WindowManager.set_temp_current_image(imp)
    macro.reset_abort()
    macro.set_options(MACRO_OPTIONS)
    # **The remembered defaults are restored afterwards, and the reason is the oracle's.**
    # `dialogItemChanged` assigns ij1's two `static` fields and nothing guards that on
    # `Macro.getOptions()`, so driving the dialog here moves module state that a later row
    # of this same `--compare` would read — `_statics_value` reads exactly those two. The
    # reference has no such problem: it never drove `showDialog`, so every one of its 126
    # rows measured untouched statics. Restoring is what makes this side answer the same
    # question in the same state, and it is a property of the *comparison* rather than a
    # claim that ij1 restores anything.
    remembered = (unsharp_mask.SIGMA_S, unsharp_mask.WEIGHT_S)
    try:
        pfr.PlugInFilterRunner(unsharp_mask.UnsharpMask(), "Unsharp Mask...", "")
    finally:
        unsharp_mask.SIGMA_S, unsharp_mask.WEIGHT_S = remembered
        macro.set_options(None)
        WindowManager.set_temp_current_image(None)
    _record(out, imp.processor(), bits)
    out["thr"] = ("none" if imp.min_threshold == NO_THRESHOLD
                  else _java_double(imp.min_threshold))


def _java_double(v: float) -> str:
    """`"" + aDouble` in Java, for the whole numbers this column carries.

    Java's `Double.toString` always writes a decimal point — `51.0`, not `51` — and the
    `thr` cells are all integral, so one branch is the whole of it. Anything else would be
    a threshold no specimen here sets, and is spelled with `repr` so a surprise is visible
    rather than rounded away.
    """
    return f"{v:.1f}" if float(v).is_integer() else repr(float(v))


def compare() -> int:
    """Diff every reference row against PyFiji and print a one-line score."""
    rows = read_reference()
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the recipe now makes {have}, the reference measured "
                  f"{'/'.join(sorted(want))} — the join is broken and the answers below "
                  f"would be diffed against the wrong pixels", file=sys.stderr)
            return 1
    agree = disagree = refused = excused = 0
    for row in rows:
        ours = pyfiji_row(row)
        if ours["outcome"] == "REFUSED":
            refused += 1
            print(f"REFUSED {row['group']}/{row['specimen']}/{row['state']}: "
                  f"{ours['note']}")
            continue
        ambiguous = row["payloads"] not in ("-", "0", "1")
        for column in RESULT_COLUMNS:
            if ambiguous and column in PAYLOAD_COLUMNS:
                excused += 1
                continue
            if row["group"] == "runner" and column == "range":
                excused += 1
                continue
            if row[column] == ours[column]:
                agree += 1
            else:
                disagree += 1
                print(f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
                      f"/{row['roi']}/{row['state']} {column}: "
                      f"ij1 {row[column]!r} != PyFiji {ours[column]!r}")
    cells = agree + disagree
    print(f"{len(rows)} rows, {cells} cells: {agree} agree, {disagree} disagree, "
          f"{refused} rows refused, {excused} cells excused under "
          f"{PAYLOAD_RULE!r} or {RUNNER_RANGE_RULE!r}")
    return 1 if disagree or refused else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build every specimen under build/ and list its digest")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/unsharp_mask_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the committed reference, row by row")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "src"))
    raise SystemExit(main())
