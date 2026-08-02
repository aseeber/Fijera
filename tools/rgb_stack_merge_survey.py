"""Compare PyFiji's `Image ▸ Color ▸ Merge Channels...` against ij1's own answer.

Three commands, in this order:

    python tools/rgb_stack_merge_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/rgb_stack_merge_reference.js
    python tools/rgb_stack_merge_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** —
`docs/agents/measuring.md` §3, the instrument #85 found and #86, #89, #87 and #88 widened.
This file does the two Python-side halves: building the specimens, and diffing PyFiji's
`rgb_stack_merge` against ij1's row by row. Findings in
`docs/wayfinder/rgb-stack-merge.md` (#90).

NOTHING IS OPENED, AND THIS SUBJECT READS NO PREFERENCE AT ALL
=============================================================

#87's subject read one preference and #88's used it as a divisor. `RGBStackMerge` mentions
`Prefs` nowhere, on any path either door reaches — so the env table's job here is to say
the run stayed preference-free **by measurement** rather than to record which value it
took. #88's rule is what makes that non-trivial: the check extends to the static
initialiser of every class the *specimens* travel through, and these travel through
`ij.gui.NewImage` (`ImageStack.create`'s route, five `Prefs.getInt` field initialisers),
`ij.CompositeImage`, `ij.process.LUT` and `ij.process.ColorProcessor`.

Both sides therefore build the specimens from the same **fill recipe** — a list of
`(z0, z1, y0, y1, x0, x1, value)` boxes plus a title, optional hyperstack dimensions and
an optional palette — and `in_md5` is the join.

WHAT EACH SPECIMEN SEPARATES
============================

    tgt8/src8   8-bit single planes, 5x4x1, titled `target` and `transformed source` —
                **smFRETanalyzer's own two images**, and titles that match neither of
                `getName`'s two scans, so a click would offer `*None*` for all seven.
    thr8..fiv8  three more 8-bit planes titled `C3-`/`C4-`/`C5-cells`, so a merge can
                have up to seven channels and reach `defaultColors`' white, cyan,
                magenta and yellow — and so the `C`-prefix scan has something to find.
    stk8/stk8b  8-bit **stacks** of three slices titled `C1-movie.tif`/`C2-movie.tif`.
                The title is why: `mergeHyperstacks` takes `substring(3)` when
                `images[0]`'s title starts `C1-` and otherwise writes a literal
                (`:313-317`), so these are the pair that separates the two arms.
    s16/f32     16- and 32-bit, for the bit-depth guard the *row* has and the static
                does not, and for `getPixels`' `convertToByte(true)` arm — which scales
                to the processor's own display range, so the range is part of the
                measurement. `f32` carries a `0x7FC0DEAD` NaN.
    rgb         24-bit with one alpha-0 voxel, for `getPixels`' `getChannel` arm and for
                `CompositeConverter.makeComposite`.
    hyp8/hyp8b  one-channel hyperstacks, 3 slices x 2 frames. `mergeHyperstacks`' triple
                loop is `t` outermost, then `z`, then `c` — so these are what say the
                interleave rather than the slice count.
    inv8        an **inverting** LUT, which is the only way to reach `mergeStacks`' three
                `isInvertedLut()` tests and the `invert` at `:442-448`.
    col8        a **colour** LUT, which makes `mergeHyperstacks`' `allGrayLuts` scan false
                — so every channel keeps its own palette instead of taking a default
                colour. One specimen decides the whole merge's colours, which is the
                kind of coupling a per-channel reading misses.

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
SYNTH = REPO / "build" / "rgb-stack-merge-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "rgb-stack-merge-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "rgb-stack-merge-env.tsv"

#: ij1's four `getBitDepth()` answers against the numpy dtype each specimen is built in.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The specimens, as `(bits, depth, height, width, title, dims, lut, fills)`. A fill is
#: `(z0, z1, y0, y1, x0, x1, value)` over the half-open box, applied in order, and the
#: first fill of every specimen covers the whole volume. `dims` is `(nc, nz, nt)` or None,
#: `lut` is `"invert"`, a colour name, or None.
#:
#: **The same list is in `tools/rgb_stack_merge_reference.js`**, and `in_md5` is what says
#: so. A value written as a `("bits", n)` pair is a float32 **bit pattern**, the only way
#: to put a chosen NaN payload in a specimen and have both languages agree on it.
SPECIMENS: dict[str, tuple] = {
    "tgt8": (8, 1, 4, 5, "target", None, None, (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255),
        (0, 1, 3, 4, 0, 1, 0))),
    "src8": (8, 1, 4, 5, "transformed source", None, None, (
        (0, 1, 0, 4, 0, 5, 90), (0, 1, 2, 4, 0, 5, 3), (0, 1, 0, 1, 4, 5, 250))),
    "thr8": (8, 1, 4, 5, "C3-cells", None, None, (
        (0, 1, 0, 4, 0, 5, 128), (0, 1, 1, 3, 2, 4, 1))),
    "fou8": (8, 1, 4, 5, "C4-cells", None, None, (
        (0, 1, 0, 4, 0, 5, 7), (0, 1, 0, 2, 0, 2, 255))),
    "fiv8": (8, 1, 4, 5, "C5-cells", None, None, (
        (0, 1, 0, 4, 0, 5, 33),)),
    "stk8": (8, 3, 3, 4, "C1-movie.tif", None, None, (
        (0, 3, 0, 3, 0, 4, 20), (0, 1, 0, 3, 0, 4, 5), (2, 3, 0, 3, 0, 4, 255),
        (1, 2, 1, 2, 2, 3, 128))),
    "stk8b": (8, 3, 3, 4, "C2-movie.tif", None, None, (
        (0, 3, 0, 3, 0, 4, 60), (1, 2, 0, 3, 0, 4, 0), (0, 1, 2, 3, 3, 4, 200))),
    "s16": (16, 1, 4, 5, "C1-16bit", None, None, (
        (0, 1, 0, 4, 0, 5, 1000), (0, 1, 0, 4, 3, 5, 65535), (0, 1, 2, 3, 1, 2, 0))),
    "f32": (32, 1, 4, 5, "C2-32bit", None, None, (
        (0, 1, 0, 4, 0, 5, -1000.0), (0, 1, 0, 4, 2, 5, 1000000.0),
        (0, 1, 1, 2, 1, 2, 0.25), (0, 1, 3, 4, 4, 5, ("bits", 0x7FC0DEAD)))),
    "rgb": (24, 1, 4, 5, "RGB blue", None, None, (
        (0, 1, 0, 4, 0, 5, 0xFF0A14C8), (0, 1, 0, 4, 3, 5, 0xFFC81400),
        (0, 1, 1, 2, 1, 2, 0xFFFFFFFF), (0, 1, 2, 3, 2, 3, 0x00FFFFFF))),
    "hyp8": (8, 6, 3, 4, "C1-hyper", (1, 3, 2), None, (
        (0, 6, 0, 3, 0, 4, 11), (0, 1, 0, 3, 0, 4, 1), (1, 2, 0, 3, 0, 4, 2),
        (2, 3, 0, 3, 0, 4, 3), (3, 4, 0, 3, 0, 4, 4), (4, 5, 0, 3, 0, 4, 5),
        (5, 6, 0, 3, 0, 4, 250))),
    "hyp8b": (8, 6, 3, 4, "C2-hyper", (1, 3, 2), None, (
        (0, 6, 0, 3, 0, 4, 70), (0, 3, 1, 2, 1, 3, 0), (3, 6, 0, 1, 0, 4, 255))),
    "inv8": (8, 1, 4, 5, "inverted red", None, "invert", (
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255),
        (0, 1, 3, 4, 0, 1, 0))),
    "col8": (8, 1, 4, 5, "cyan channel", None, "cyan", (
        (0, 1, 0, 4, 0, 5, 40), (0, 1, 2, 4, 1, 3, 190))),
}

SPECIMEN_ORDER = ("tgt8", "src8", "thr8", "fou8", "fiv8", "stk8", "stk8b", "s16",
                  "f32", "rgb", "hyp8", "hyp8b", "inv8", "col8")


def _value(v):
    """A recipe value: `("bits", n)` is a float32 bit pattern, anything else itself."""
    if isinstance(v, tuple):
        return struct.unpack("<f", struct.pack("<I", v[1]))[0]
    return v


def build(name: str) -> np.ndarray:
    """One specimen's voxels, from the fill recipe — shape `(depth, height, width)`."""
    bits, d, h, w = SPECIMENS[name][:4]
    fills = SPECIMENS[name][7]
    out = np.zeros((d, h, w), dtype=DTYPE[bits])
    for z0, z1, y0, y1, x0, x1, value in fills:
        out[z0:z1, y0:y1, x0:x1] = _value(value)
    return out


def digest(a) -> str:
    """The pixel digest both sides record — little-endian raw bytes in C order.

    A stack's bytes are slice 0 first, which is the order the reference's `ByteBuffer`
    puts them in, so an untouched specimen agrees and an edited builder does not.
    """
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def probe_points(w: int, h: int, d: int) -> tuple[tuple[int, int, int], ...]:
    """The nine voxels every stack row records in full, from the shape alone.

    The same nine #88 chose, for the same reason: `md5` is what discriminates and these
    are so a failure can be read without re-running anything. Both z extremes come
    first, which for a merged composite means the **first and last channel-slice** —
    where an interleave that put `c` in the wrong loop shows up before anywhere else.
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

    Nothing downstream reads these files — both sides build from the recipe — so this is
    a **listing**, and its job is to make a recipe edit visible as a changed digest
    before the jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits, d, h, w, title, dims, lut = SPECIMENS[name][:7]
        shape = f"{w}x{h}x{d}"
        extra = f" dims={dims}" if dims else ""
        extra += f" lut={lut}" if lut else ""
        print(f"{name:6s} {shape:8s} {bits:2d}-bit  {digest(a)}  {title!r}{extra}")
        print(f"        probe={probe(a, bits)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


# ---------------------------------------------------------------------------
# --compare
# ---------------------------------------------------------------------------

#: What the reference records about the *outcome* of a row, and therefore what
#: `--compare` reads. Asserted against the reference's header in
#: `tests/test_rgb_stack_merge.py`, because a column quietly dropped from one side still
#: reports "every cell agrees".
RESULT_COLUMNS = ("outcome", "title", "dims", "stacksize", "bits", "composite", "mode",
                  "hyper", "customluts", "luts", "range", "out_md5", "probe", "outdepth",
                  "srcsizes", "srcstacksizes", "ignoreluts", "names", "answer")

#: The columns that describe the *input* — the recipe half of the join.
INPUT_COLUMNS = ("group", "door", "specimen", "in_md5", "channels", "keep", "value")


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run the jjs step first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def _js(x: float) -> str:
    """Nashorn prints a Java `double` as a **JavaScript** number.

    `measuring.md` §1's rule, and the two-line version `tests/test_readers.py` calls
    `_js`: a `1.0` written into a TSV comes out `1`, a `-0.0` comes out `0`.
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

    Fresh per row, because a merge with `keep=False` **empties the stacks of the images
    it was given** — a shared specimen would make the second case of a group measure the
    first case's leftovers, which is the same hazard #88's RGB group has.
    """
    from pyfiji.ij1 import composite_image, image_plus, lut as lut_mod
    bits, d, h, w, title, dims, palette = SPECIMENS[name][:7]
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
                  24: image_plus.COLOR_RGB}[bits]
    volume = build(name)
    imp = image_plus.ImagePlus(title, volume.reshape(1, d, 1, h, w), image_type)
    if dims:
        imp.set_dimensions(*dims)
    if palette == "invert":
        imp.color_model = lut_mod.inverting()
    elif palette:
        index = ("red", "green", "blue", "white", "cyan", "magenta",
                 "yellow").index(palette)
        imp.color_model = composite_image.lut_from_color(
            composite_image.COLORS[index])
    return imp


def _lut_cell(imp) -> str:
    """The `luts` column: per channel, the palette digest and the range inside it."""
    if not imp.composite:
        return "-"
    out = []
    for c in range(imp.n_channels):
        lut = imp.luts[c]
        raw = lut.get_bytes()
        cell = "notsize256" if raw is None else digest(raw)
        out.append(f"{cell}@{_js(lut.min)}:{_js(lut.max)}")
    return "|".join(out)


def image_cells(imp) -> dict[str, str]:
    """Everything a merged `ImagePlus` is, as a row's cells — the reference's `imageCells`.

    Kept here rather than in the test so `--compare` and `tests/test_rgb_stack_merge.py`
    cannot drift apart on how a result is read.
    """
    from pyfiji.ij1 import composite_image, image_stack
    if imp is None:
        return {"outcome": "NULL"}
    stack = image_stack.stack_of(imp)
    volume = stack.volume()
    lo, hi = imp.display_range()
    return {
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
        "out_md5": digest(volume) if stack.size() else "-",
        "probe": probe(volume, stack.bit_depth) if stack.size() else "-",
        "outdepth": str(stack.size()),
    }


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Run PyFiji's `RGBStackMerge` for one reference row.

    Returns the same cells the reference records, or a `note` naming the branch that
    refused.
    """
    from pyfiji.ij1 import composite_converter, image_stack, rgb_stack_merge

    group = row["group"]
    blank = {c: "-" for c in RESULT_COLUMNS}
    keep = row["keep"] == "true"

    if group == "names":
        titles = row["channels"].split(",")
        merge = rgb_stack_merge.RGBStackMerge()
        return dict(blank, outcome="OK",
                    names="|".join(merge.get_initial_names(titles)))

    if group == "duplicate":
        images = _duplicate_case(row["channels"])
        return dict(blank, outcome="OK",
                    answer="true" if rgb_stack_merge.is_duplicate(
                        int(row["value"]), images) else "false")

    if group == "lut":
        return _lut_row(row, blank)

    if group == "composite":
        if row["specimen"] == "rgbstack":
            imp = _rgb_stack_image()
        else:
            imp = make_image(row["specimen"])
        try:
            out = composite_converter.make_composite(imp)
        except rgb_stack_merge.NotTranscribed:
            return dict(blank, outcome="REFUSED")
        cells = dict(blank, **image_cells(out))
        cells["srcsizes"] = str(image_stack.stack_of(imp).size())
        return cells

    if group == "merge":
        names = [None if n == "-" else n for n in row["channels"].split("+")]
        if row["channels"] == "empty":
            names = []
        images = [None if n is None else make_image(n) for n in names]
        merge = rgb_stack_merge.RGBStackMerge()
        try:
            out = merge.merge_hyperstacks(images, keep)
        except rgb_stack_merge.NotTranscribed:
            return dict(blank, outcome="REFUSED")
        except (ValueError, IndexError) as exc:
            # ij1 throws here too, and the reference records `THREW` with the Java
            # exception's own `toString`. Matching that text would be matching the JVM's
            # wording, so the assertion is that **both** sides refuse to produce an image;
            # `tests/test_rgb_stack_merge.py` pins the one row this reaches by name.
            return dict(blank, outcome="THREW", names=type(exc).__name__)
        cells = dict(blank, **image_cells(out))
        cells["ignoreluts"] = "true" if merge.ignore_luts else "false"
        # The sources, **after** the call, which is where `keep=False`'s destruction
        # shows: `merge_hyperstacks` deletes slice 1 of each source stack once per plane.
        cells["srcsizes"] = "|".join(
            "-" if i is None else str(image_stack.stack_of(i).size()) for i in images)
        cells["srcstacksizes"] = "|".join(
            "-" if i is None else str(i.stack_size()) for i in images)
        return cells

    if group == "stacks":
        names = [None if n == "-" else n for n in row["channels"].split("+")]
        stacks: list = []
        for k, name in enumerate(names):
            if name is None:
                stacks.append(None)
                continue
            # Aliasing: where the same name appears twice, pass the **same** object, so
            # the `green is not red` guards are exercised rather than merely present.
            same = next((j for j in range(k) if names[j] == name), None)
            stacks.append(stacks[same] if same is not None
                          else image_stack.stack_of(make_image(name)))
        # The all-null case has no stack to take `w`/`h`/`d` from, so it is driven at the
        # specimens' own 5x4x1 — the same fallback the reference uses.
        first = next((s for s in stacks if s is not None), None)
        w, h, d = ((5, 4, 1) if first is None
                   else (first.width, first.height, first.size()))
        merge = rgb_stack_merge.RGBStackMerge()
        try:
            out = merge.merge_stacks(w, h, d, stacks[0], stacks[1], stacks[2], keep)
        except rgb_stack_merge.NotTranscribed:
            return dict(blank, outcome="REFUSED")
        volume = out.volume()
        return dict(blank, outcome="OK", out_md5=digest(volume),
                    probe=probe(volume, out.bit_depth), outdepth=str(out.size()),
                    bits=str(out.bit_depth),
                    srcsizes="|".join("-" if s is None else str(s.size())
                                      for s in stacks))

    return dict(blank, outcome="NOT RUN")


def _duplicate_case(label: str):
    """The `duplicate` group's arrays, where the same letter means the same object."""
    a, b, c = make_image("tgt8"), make_image("src8"), make_image("tgt8")
    by_letter = {"a": a, "b": b, "c": c}
    return [by_letter[ch] for ch in label.split(",")]


def _rgb_stack_image():
    """The `composite` group's two-slice RGB stack, built the way the reference builds it."""
    from pyfiji.ij1 import image_plus
    volume = np.zeros((2, 3, 4), dtype=np.uint32)
    for z in range(2):
        for y in range(3):
            for x in range(4):
                volume[z, y, x] = 0xFF000000 | (x << 16) | (y << 8) | z
    return image_plus.ImagePlus("RGB stack", volume.reshape(1, 2, 1, 3, 4),
                                image_plus.COLOR_RGB)


def _lut_row(row: dict[str, str], blank: dict[str, str]) -> dict[str, str]:
    """The `lut` group: `createLutFromColor`'s bytes and `isColorLut`'s answer."""
    from pyfiji.ij1 import composite_image
    if row["door"] == "createLutFromColor":
        order = ("red", "green", "blue", "white", "cyan", "magenta", "yellow")
        lut = composite_image.lut_from_color(
            composite_image.COLORS[order.index(row["channels"])])
        # Two answers per colour, because ij1 has two different rules and the reference
        # asks both: `isInvertedLut` (`ImageProcessor.java:299-319`, an ascending-step
        # scan) and `isColorLut` (`:328-347`, a per-entry R==G==B scan). `white` is the
        # grey ramp, so it is the one colour that answers `gray` to the second.
        colour = bool(np.any((lut.palette[:, 0] != lut.palette[:, 1])
                             | (lut.palette[:, 1] != lut.palette[:, 2])))
        return dict(blank, outcome="OK", luts=digest(lut.get_bytes()),
                    answer=("inverted" if lut.is_inverted() else "ascending")
                           + ("/color" if colour else "/gray"))
    imp = make_image(row["specimen"])
    lo, hi = imp.display_range()
    return dict(blank, outcome="OK",
                answer="true" if _is_color_lut(imp) else "false",
                range=f"{_js(lo)}/{_js(hi)}")


def _is_color_lut(imp) -> bool:
    """`ImageProcessor.isColorLut`, `:328-347` — and it has **no** map-size guard.

    Unlike `LookUpTable.isGrayscale`, which returns false below 256 entries
    (`lut.Lut.is_grayscale`), this walks whatever the palette holds. So the two are not
    each other's negation on a small palette, and `mergeHyperstacks` asks *this* one.
    An RGB processor has a `DirectColorModel` and so no `IndexColorModel` at all, which
    is the `icm==null` early false at `:330-331`.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB
    if imp.image_type == COLOR_RGB:
        return False
    p = imp.color_model.palette.astype(np.int32)
    return bool(np.any((p[:, 0] != p[:, 1]) | (p[:, 1] != p[:, 2])))


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say what it refused."""
    sys.path.insert(0, str(REPO / "src"))
    rows = read_reference()

    # **The recipe join, per row and per channel.** A `merge` or `stacks` row's `in_md5`
    # is one digest per channel slot, so the check is positional: a recipe edit that moved
    # one specimen's voxels has to fail here rather than turn into thirty disagreeing
    # output digests with no column naming the cause.
    seen = {name: digest(build(name)) for name in SPECIMENS}
    stale = []
    for r in rows:
        if r["group"] in ("merge", "stacks"):
            recorded = r["in_md5"].split("|")
            slots = [] if r["channels"] == "empty" else r["channels"].split("+")
            for i, name in enumerate(slots):
                if name == "-" or i >= len(recorded):
                    continue
                if seen.get(name) != recorded[i]:
                    stale.append(name)
        elif r["specimen"] in seen and r["in_md5"] != "-" \
                and seen[r["specimen"]] != r["in_md5"]:
            stale.append(r["specimen"])
    if stale:
        raise SystemExit(
            f"specimen digest disagrees with the reference for {sorted(set(stale))} — "
            f"the recipe changed since the reference ran; re-run both steps")

    bad, skipped, cells = [], collections.Counter(), 0
    for r in rows:
        got = pyfiji_row(r)
        if got["outcome"] in ("REFUSED", "NOT RUN"):
            skipped[f'{got["outcome"]}: {r["group"]}/{r["channels"]}'] += 1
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
        print(f'  {r["group"]:9s} {r["door"]:18s} {r["channels"][:34]:34s} '
              f'keep={r["keep"]:5s}  {where}')
    if len(bad) > 25:
        print(f"  ... and {len(bad) - 25} more")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/rgb-stack-merge-synth")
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
