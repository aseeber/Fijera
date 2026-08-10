"""Replay `docs/wayfinder/tiff-writer-reference.tsv` through PyFiji, cell for cell.

    python tools/tiff_writer_survey.py --compare
    python tools/tiff_writer_survey.py --report

`tests/test_file_saver.py` runs `--compare` as an assertion. Findings:
`docs/wayfinder/tiff-writer.md` (#89).

THE SPECIMENS ARE A RECIPE IN TWO LANGUAGES, AND `in_md5` IS THE JOIN
====================================================================
A writer reference cannot start from a file PyFiji reads, because the metadata under test
— LUT, calibration, slice labels, composite channel LUTs — is exactly what a
read-and-rewrite would launder. So `tools/tiff_writer_reference.js` builds each specimen
in ij1's own classes from an arithmetic recipe and this module builds the same specimen
from the same arithmetic, and every row carries `in_md5`, a digest of the input pixels.
If the two recipes ever drift that column fails first, before any writer column does.

WHAT IS COMPARED
================
`RESULT_COLUMNS` — and the first of them is `hex`, **the whole file**. A writer has one
observable and it is the bytes, so the comparison is equality over all of them and not a
list of fields somebody thought to check. The `fi_*` columns are compared too, because
they are how the encoder's edits to its caller's `FileInfo` are asserted rather than
assumed (`fi_n` reads 1 for `rgb48` on a three-slice image), and because a `hex` mismatch
is much easier to read when the field that caused it has failed beside it.

THE BYTE ORDER IS SET THROUGH THE PREFERENCE, NOT AROUND IT
==========================================================
Each row's `intel` column becomes a session-scoped `prefs.set(OPTIONS, ...)` with bit 13
written, which is the door `Edit ▸ Options ▸ Input/Output...` uses. Passing
`little_endian=` to `TiffEncoder` would test the encoder and skip the thing that decides
it in practice — and `prefs.INTEL_BYTE_ORDER_BIT` is the entry whose whole point is that
its loaded default and its field initialiser disagree.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from pyfiji.ij1 import composite_image, prefs                      # noqa: E402
from pyfiji.ij1.calibration import Calibration, STRAIGHT_LINE      # noqa: E402
from pyfiji.ij1.file_saver import FileSaver                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed              # noqa: E402
from pyfiji.ij1.image_plus import (BIT_DEPTH, COLOR_256, COLOR_RGB, GRAY8, GRAY16,
                                   GRAY32, ImagePlus)              # noqa: E402
from pyfiji.ij1.lut import SIZE as LUT_SIZE, Lut                   # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "tiff-writer-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "tiff-writer-env.tsv"

#: Every column the comparison reads. **`hex` is first because it subsumes the rest**:
#: any header field that differs shows up there too. The others are kept so a failure
#: names its cause, and the *count* of them is asserted by
#: `test_the_comparison_reads_every_result_column_the_reference_records` — a comparison
#: PyFiji passes cannot fail by asking fewer questions, which is the shape #86 and #104
#: both found in their own instruments.
RESULT_COLUMNS = ("hex", "size", "md5", "returned", "desc",
                  "fi_type", "fi_n", "fi_off", "fi_lut", "fi_wiz", "fi_unit",
                  "fi_pw", "fi_ph", "fi_pd", "fi_cf", "fi_coef", "fi_vunit",
                  "fi_finterval", "fi_labels", "fi_ranges", "fi_nluts", "fi_props",
                  "fi_roi", "fi_str")

#: The input columns each row also has to agree on before its result means anything.
INPUT_COLUMNS = ("w", "h", "n", "type", "bits", "in_md5")


# ---------------------------------------------------------------------------
# palettes — `tools/tiff_writer_reference.js`'s four, same arithmetic
# ---------------------------------------------------------------------------
def _palette(red, green, blue) -> Lut:
    i = np.arange(LUT_SIZE, dtype=np.int64)
    return Lut(np.stack([red(i) & 255, green(i) & 255, blue(i) & 255],
                        axis=1).astype(np.uint8))


def gray_palette():
    return _palette(lambda i: i, lambda i: i, lambda i: i)


def colour_palette():
    return _palette(lambda i: i, lambda i: i * 3, lambda i: 255 - i)


def inverting_palette():
    return _palette(lambda i: 255 - i, lambda i: 255 - i, lambda i: 255 - i)


def scramble_palette():
    return _palette(lambda i: i * 97 + 13, lambda i: i * 53 + 71,
                    lambda i: i * 29 + 197)


def channel_palette(which):
    zero = np.zeros(LUT_SIZE, dtype=np.int64)
    parts = [zero, zero, zero]
    parts[which] = np.arange(LUT_SIZE, dtype=np.int64)
    return _palette(lambda i, p=parts[0]: p, lambda i, p=parts[1]: p,
                    lambda i, p=parts[2]: p)


# ---------------------------------------------------------------------------
# pixels — the recipes, verbatim from the reference generator
# ---------------------------------------------------------------------------
def _grid(w, h):
    y, x = np.mgrid[0:h, 0:w]
    return x.astype(np.int64), y.astype(np.int64)


def byte_pixels(w, h, s):
    x, y = _grid(w, h)
    return ((x * 7 + y * 29 + s * 3) & 255).astype(np.uint8)


def short_pixels(w, h, s):
    x, y = _grid(w, h)
    return ((x * 1103 + y * 7919 + s * 37) & 0xFFFF).astype(np.uint16)


def float_pixels(w, h, s, scale=1.0, specials=True):
    x, y = _grid(w, h)
    out = ((x + y / 8.0 - s * 0.5) * scale).astype(np.float32)
    if specials:
        flat = out.reshape(-1)
        # The generator's explicit bit pattern, not a canonical NaN: `0x7fc0dead` is
        # quiet with a payload, and the point of the specimen is that
        # `Float.floatToRawIntBits` copies the payload through. `np.float32("nan")` is
        # `0x7fc00000` and would pass the value test while failing the bytes.
        flat[0] = np.array([0x7FC0DEAD], dtype=np.uint32).view(np.float32)[0]
        flat[1] = np.float32("inf")
        flat[2] = np.float32("-inf")
        flat[3] = np.float32(-0.0)
    return out


def rgb_pixels(w, h, s):
    x, y = _grid(w, h)
    r, g, b = (x * 13 + s) & 255, (y * 31) & 255, (x * y + s * 5) & 255
    return ((r << 16) | (g << 8) | b).astype(np.uint32)


def plane_for(spec, w, h, s):
    kind = spec["kind"]
    if kind == "8":
        return byte_pixels(w, h, s)
    if kind == "16":
        return short_pixels(w, h, s)
    if kind == "32":
        return float_pixels(w, h, s, spec.get("fscale", 1.0),
                            spec.get("fspecials", True))
    return rgb_pixels(w, h, s)


_TYPE_FOR_KIND = {"8": GRAY8, "16": GRAY16, "32": GRAY32, "rgb": COLOR_RGB}


def build(spec) -> ImagePlus:
    """The specimen, from the recipe. Mirrors `build()` in the reference generator.

    The order is the generator's, and it matters in one place: `position` is applied last
    so that a composite's description reports the channel the specimen was left on. See
    `hyper`, whose `min=`/`max=` are channel 2's.
    """
    w, h, n = spec["w"], spec["h"], spec.get("n", 1)
    image_type = COLOR_256 if spec.get("color256") else _TYPE_FOR_KIND[spec["kind"]]
    if n == 1:
        arr = plane_for(spec, w, h, 0)
    else:
        arr = np.stack([plane_for(spec, w, h, s) for s in range(n)])
    lut = spec.get("lut")
    cal = Calibration(bit_depth=BIT_DEPTH[image_type])
    if spec.get("cal"):
        spec["cal"](cal)
    imp = ImagePlus.from_array(spec.get("title", spec["name"] + ".tif"), arr,
                              image_type=image_type, calibration=cal,
                              luts=[lut.copy()] if lut is not None else None)
    if spec.get("labels"):
        imp.slice_labels = tuple(spec["labels"])
    if spec.get("stackOfOne"):
        # `new ImagePlus(title, new ImageStack(w, h, lut))` in the generator (`:347-351`) —
        # the **constructor's** door, so `stack!=null` and no label is derived. The specimen
        # supplies its own, above.
        imp.set_has_stack()
    if spec.get("dims"):
        imp.set_dimensions(*spec["dims"])
    if spec.get("range"):
        imp.set_display_range(*spec["range"])
    if spec.get("info"):
        imp.info = spec["info"]
    for i in range(0, len(spec.get("props", ())), 2):
        imp.set_prop(spec["props"][i], spec["props"][i + 1])
    if spec.get("composite"):
        channels = spec.get("channels", imp.n_channels)
        imp = composite_image.wrap(
            imp, mode=spec["composite"], channels=channels,
            channel_luts=[p.palette for p in spec.get("fileChannelLuts", ())],
            display_ranges=spec.get("fileRanges", ()))
    if spec.get("roi"):
        from pyfiji.ij1.roi import Roi
        x, y, rw, rh = spec["roi"]
        imp.roi = Roi(x=x, y=y, width=rw, height=rh)
    if spec.get("position"):
        imp.set_position(*spec["position"])
    if spec.get("touchStack"):
        # `imp.getStack()`, and **last**, exactly where the generator has it (`:394`). The
        # label this derives is `title + "\n" + Info` (`ImagePlus.java:1776-1780`), so it can
        # only be right after the `Info` is on the image — which is what #94 found by deriving
        # it here instead of on every read: with the call up beside `stackOfOne` the label came
        # out empty and `derivedlbl`'s `labl` block, all 76 bytes of it, disappeared.
        imp.materialise_stack()
    return imp


# ---------------------------------------------------------------------------
# the specimen table — one entry per `SPECIMENS` entry of the generator
# ---------------------------------------------------------------------------
W, H = 7, 5


def _cal(**kw):
    def apply(cal):
        for key, value in kw.items():
            setattr(cal, key, value)
    return apply


def _signed16(cal):
    cal.set_signed_16bit()


def _origins(cal):
    cal.x_origin, cal.y_origin, cal.z_origin = 1.5, 2.0, -3.25
    cal.set_unit("mm")
    cal.set_y_unit("um")
    cal.set_z_unit("nm")
    cal.time_unit = "min"
    cal.frame_interval = 0.125
    cal.invert_y = True
    cal.info = "a short note"


SPECIMENS = {
    "g8": {"kind": "8", "w": W, "h": H},
    "g16": {"kind": "16", "w": W, "h": H},
    "g32": {"kind": "32", "w": W, "h": H},
    "g32plain": {"kind": "32", "w": W, "h": H, "fspecials": False},
    "g32small": {"kind": "32", "w": W, "h": H, "fspecials": False, "fscale": 1e-6},
    "g32huge": {"kind": "32", "w": W, "h": H, "fspecials": False, "fscale": 1e9},
    "rgb": {"kind": "rgb", "w": W, "h": H},
    "g8lut": {"kind": "8", "w": W, "h": H, "lut": colour_palette()},
    "g8inv": {"kind": "8", "w": W, "h": H, "lut": inverting_palette()},
    "g16lut": {"kind": "16", "w": W, "h": H, "lut": colour_palette()},
    "g16inv": {"kind": "16", "w": W, "h": H, "lut": inverting_palette()},
    "g32lut": {"kind": "32", "w": W, "h": H, "lut": colour_palette()},
    # `setTypeToColor256` applies three conditions in ij1 (`ImagePlus.java:1421-1430`),
    # one of which is `!isPseudoColorLut()` — a standard-deviation test PyFiji has no
    # transcription of, because nothing here needs to *decide* the type. The reference's
    # `type` column records what ij1 decided and this asserts against it, so the palette
    # having to clear that test is a property of the specimen rather than of the port.
    "c256": {"kind": "8", "w": W, "h": H, "lut": scramble_palette(), "color256": True},
    "g8range": {"kind": "8", "w": W, "h": H, "range": (10, 200)},
    "micron": {"kind": "8", "w": W, "h": H,
               "cal": _cal(pixel_width=0.25, pixel_height=0.5, unit="micron")},
    "inch": {"kind": "8", "w": W, "h": H,
             "cal": _cal(pixel_width=0.01, pixel_height=0.01, unit="inch")},
    "cmscale": {"kind": "8", "w": W, "h": H,
                "cal": _cal(pixel_width=2.0, pixel_height=4.0, unit="cm")},
    "bigscale": {"kind": "8", "w": W, "h": H,
                 "cal": _cal(pixel_width=1e-7, pixel_height=5e-7, unit="nm")},
    "escape": {"kind": "8", "w": W, "h": H,
               "cal": _cal(pixel_width=0.5, pixel_height=0.5, unit="µm\\x")},
    "calib8": {"kind": "8", "w": W, "h": H,
               "cal": lambda c: c.set_function(STRAIGHT_LINE, (3.5, 0.25), "OD", True)},
    "g16signed": {"kind": "16", "w": W, "h": H, "cal": _signed16},
    "g32vunit": {"kind": "32", "w": W, "h": H,
                 "cal": lambda c: c.set_function(STRAIGHT_LINE, (1.0, 2.0), "counts",
                                                 False)},
    # `set_unit`/`set_y_unit`/`set_z_unit` rather than the fields, because the generator
    # calls ij1's setters and `sanitizeUnit` rewrites `"um"` to `"µm"` on the way in — a
    # five-byte difference in the saved description, and the one this comparison found.
    "origins": {"kind": "8", "w": W, "h": H, "cal": _origins},
    "calinfo": {"kind": "8", "w": W, "h": H, "cal": _cal(info="has=an equals sign")},
    "tiny": {"kind": "8", "w": 1, "h": 1},
    "three": {"kind": "8", "w": 3, "h": 1},
    "stack8": {"kind": "8", "w": W, "h": H, "n": 3},
    "stack8lbl": {"kind": "8", "w": W, "h": H, "n": 3,
                  "labels": ["first", "", "thirdµ"],
                  "info": "an Info property\nover two lines",
                  "props": ["alpha", "one", "beta", "two"]},
    "stack32": {"kind": "32", "w": W, "h": H, "n": 3},
    "stackrgb": {"kind": "rgb", "w": W, "h": H, "n": 3},
    "onestacklbl": {"kind": "8", "w": W, "h": H, "stackOfOne": True,
                    "labels": ["only slice"]},
    "singlemeta": {"kind": "8", "w": W, "h": H, "info": "single-image Info",
                   "props": ["k", "v"]},
    "derivedlbl": {"kind": "8", "w": W, "h": H, "info": "single-image Info",
                   "touchStack": True},
    "stack16sp": {"kind": "16", "w": W, "h": H, "n": 3,
                  "cal": _cal(pixel_width=0.25, pixel_height=0.25, pixel_depth=2.5,
                              unit="micron", fps=8.0, frame_interval=2.0, loop=True)},
    "hyper": {"kind": "8", "w": W, "h": H, "n": 8, "dims": (2, 2, 2),
              "composite": composite_image.COMPOSITE, "channels": 2,
              "lut": channel_palette(0)},
    # The channel LUTs and ranges arrive the way a **file's** do — `setup_luts`'
    # `custom_luts = True` arm, which is `CompositeImage.java:158-160` reading
    # `getOriginalFileInfo()`. That is the door #52 measured, and it is why this specimen
    # writes both `rang` and `luts` while `hyper` above writes only `rang`.
    "hyperluts": {"kind": "8", "w": W, "h": H, "n": 4, "dims": (2, 2, 1),
                  "composite": composite_image.COMPOSITE, "channels": 2,
                  "fileChannelLuts": [channel_palette(0), channel_palette(1)],
                  "fileRanges": (0, 255, 3, 250)},
    "rgb48": {"kind": "16", "w": W, "h": H, "n": 3,
              "labels": ["Red", "Green", "Blue"],
              "composite": composite_image.COMPOSITE, "channels": 3},
    "withroi": {"kind": "8", "w": W, "h": H, "roi": (1, 1, 3, 2)},
}


# ---------------------------------------------------------------------------
# running one row
# ---------------------------------------------------------------------------
def digest(data) -> str:
    return hashlib.md5(data).hexdigest()


def input_digest(imp) -> str:
    """The reference's `in_md5`: little-endian C-order bytes, every plane in stack order.

    For RGB it is three bytes per pixel in R, G, B order rather than the packed int — the
    same convention `pixelDigest` uses in the generator, so a difference in the *packing*
    cannot hide behind a difference in the digest.
    """
    parts = []
    for n in range(1, imp.stack_size() + 1):
        plane = imp.plane(*imp.position_from_index(n))
        if imp.image_type == COLOR_RGB:
            p = np.asarray(plane, dtype=np.uint32)
            parts.append(np.stack([(p >> 16) & 255, (p >> 8) & 255, p & 255],
                                  axis=-1).astype(np.uint8).tobytes())
        elif imp.image_type == GRAY16:
            parts.append(np.asarray(plane, dtype="<u2").tobytes())
        elif imp.image_type == GRAY32:
            parts.append(np.asarray(plane, dtype="<f4").tobytes())
        else:
            parts.append(np.asarray(plane, dtype=np.uint8).tobytes())
    return digest(b"".join(parts))


def _escape_text(s):
    """The generator's `escapeText`, inverted at the other end of the TSV."""
    if s is None:
        return "-"
    out = []
    for ch in str(s):
        code = ord(ch)
        if code == 10:
            out.append("\\n")
        elif code == 9:
            out.append("\\t")
        elif code == 92:
            out.append("\\\\")
        elif code < 0x20 or code > 0x7E:
            out.append(f"\\u{code:04x}")
        else:
            out.append(ch)
    return "".join(out)


def _join_doubles(values):
    from pyfiji.ij1.image_plus import java_double_string

    if not values:
        return "-"
    # Nashorn printed these through JavaScript's number formatting, which drops a
    # trailing `.0` — `String(38294.0)` is `38294`. So the reference's `fi_ranges` and
    # `fi_coef` cells are JS-shaped and not Java-shaped, and `measuring.md`'s warning
    # about exactly that is why this is a separate formatter from `java_double_string`.
    out = []
    for v in values:
        s = java_double_string(float(v))
        out.append(s[:-2] if s.endswith(".0") else s)
    return ",".join(out)


def _label_prefix(fi):
    if not fi.slice_labels:
        return "-"
    n = min(len(fi.slice_labels), fi.n_images)
    return "|".join("<null>" if label is None else _escape_text(label)
                    for label in fi.slice_labels[:n])


def _string_prefix(values):
    if not values:
        return "-"
    return "|".join("<null>" if v is None else _escape_text(v) for v in values)


def _js_number(value):
    """Nashorn's rendering of a Java `double`, which is **JavaScript's** and not Java's.

    `measuring.md`: *"Nashorn prints a Java `double` as a JavaScript number, so a `1.0`
    written into a TSV comes out as `1`"*. Every bare numeric cell of the reference went
    through it — `fi_pw`, `fi_ph`, `fi_pd`, `fi_finterval` — so this is what a Python
    float has to be formatted as to compare.

    Two rules, and only the first is the one that warning names. A whole number loses its
    `.0`; and the exponent threshold is **not** Java's: `Number.prototype.toString`
    switches to exponent form below `1e-6` and at `1e21`, where `Double.toString` switches
    below `1e-3` and at `1e7`, and it writes `1e-7` where Java writes `1.0E-7`. The
    `bigscale` specimen's 1e-7 pixel width is what found that: reusing
    `java_double_string` here reported a difference in the *reference's formatter* as a
    difference in PyFiji.
    """
    v = float(value)
    if v != v or v in (float("inf"), float("-inf")):
        return {float("inf"): "Infinity", float("-inf"): "-Infinity"}.get(v, "NaN")
    if v == 0.0:
        return "0"
    if 1e-6 <= abs(v) < 1e21:
        s = repr(v)
        return s[:-2] if s.endswith(".0") else s
    # `repr` already gives an exponent here; JS drops the `+` for a negative exponent and
    # pads neither, so `1e-07` becomes `1e-7` and `1e+21` stays `1e+21`.
    mantissa, _, exponent = repr(v).partition("e")
    if mantissa.endswith(".0"):
        mantissa = mantissa[:-2]
    exp = int(exponent)
    return f"{mantissa}e{'+' if exp > 0 else ''}{exp}"


def set_byte_order(little: bool) -> None:
    """Write bit 13 of `prefs.options`, which is the door the Options dialog uses.

    Session-scoped, per ADR 0011: `prefs.set` never reaches `IJ_Prefs.txt`. The whole
    word is rewritten rather than the bit alone because that is what ij1's `saveOptions`
    does, and reading it back through `prefs.bit` is what `TiffEncoder` will do.
    """
    word = prefs.get(prefs.OPTIONS)
    mask = prefs.INTEL_BYTE_ORDER_BIT.mask
    prefs.set(prefs.OPTIONS, word | mask if little else word & ~mask)


def run_row(row) -> dict:
    """One reference row through PyFiji, into the same cells the generator recorded."""
    spec = dict(SPECIMENS[row["case"]])
    spec["name"] = row["case"]
    out = {}
    set_byte_order(row["intel"] == "true")
    try:
        imp = build(spec)
    except NotTranscribed as e:
        return {"returned": "REFUSED-BUILD", "note": str(e)}
    out["w"], out["h"] = str(imp.width), str(imp.height)
    out["n"] = str(imp.stack_size())
    out["type"] = str(imp.image_type)
    out["bits"] = str(imp.bit_depth())
    out["in_md5"] = input_digest(imp)

    saver = FileSaver(imp)
    with tempfile.TemporaryDirectory() as tmp:
        path = str(pathlib.Path(tmp) / (row["case"] + ".tif"))
        try:
            ok = (saver.save_as_tiff_stack(path) if row["door"] == "stack"
                  else saver.save_as_tiff(path))
        except NotTranscribed as e:
            out["returned"] = "REFUSED"
            out["note"] = str(e)
            return out
        out["returned"] = "true" if ok else "false"
        blob = pathlib.Path(path).read_bytes() if pathlib.Path(path).exists() else None

    fi = saver.fi
    if blob is None:
        out["size"] = out["md5"] = out["hex"] = "-"
    else:
        out["size"] = str(len(blob))
        out["md5"] = digest(blob)
        out["hex"] = blob.hex()
    out["fi_type"] = str(fi.file_type)
    out["fi_n"] = str(fi.n_images)
    out["fi_off"] = str(fi.offset)
    out["fi_lut"] = str(fi.lut_size)
    out["fi_wiz"] = "true" if fi.white_is_zero else "false"
    out["fi_unit"] = _escape_text(fi.unit)
    out["fi_pw"] = _js_number(fi.pixel_width)
    out["fi_ph"] = _js_number(fi.pixel_height)
    out["fi_pd"] = _js_number(fi.pixel_depth)
    out["fi_cf"] = str(fi.calibration_function)
    out["fi_coef"] = _join_doubles(fi.coefficients)
    out["fi_vunit"] = _escape_text(fi.value_unit)
    out["fi_finterval"] = _js_number(fi.frame_interval)
    out["fi_labels"] = _label_prefix(fi)
    out["fi_ranges"] = _join_doubles(fi.display_ranges)
    out["fi_nluts"] = "-" if not fi.channel_luts else str(len(fi.channel_luts))
    out["fi_props"] = _string_prefix(fi.properties)
    out["fi_roi"] = "-" if fi.roi is None else str(len(fi.roi))
    out["fi_str"] = str(fi)
    out["desc"] = _escape_text(fi.description)
    return out


# ---------------------------------------------------------------------------
# the comparison
# ---------------------------------------------------------------------------
def reference_rows():
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def compare(rows=None):
    """Every row, every cell. Returns `(checked, findings)`.

    **The two `group=gap` rows are compared like any other now.** They used to be asserted
    to *refuse* — PyFiji had #60's `RoiEncoder` reader and no writer, so a file produced
    without its ROI would have been worse than one that said so.
    [#123](https://github.com/aseeber/PyFiji/issues/123) built `ij1/roi_encoder.py` and
    the group name is kept rather than renamed, because it is what
    `tools/roi_encoder_survey.py` looks these rows up by: they are that table's
    **independent witness**, a ROI blob measured here through `FileSaver` months earlier
    and on a different ticket.
    """
    rows = reference_rows() if rows is None else rows
    findings = []
    checked = 0
    for row in rows:
        got = run_row(row)
        label = f"{row['case']}/{row['door']}/{'le' if row['intel'] == 'true' else 'be'}"
        if got.get("returned") in ("REFUSED", "REFUSED-BUILD"):
            findings.append(f"{label}: refused — {got.get('note')}")
            checked += 1
            continue
        for column in INPUT_COLUMNS + RESULT_COLUMNS:
            checked += 1
            want, have = row[column], got.get(column)
            if want != have:
                findings.append(f"{label} {column}: ij1 {_trim(want)} != PyFiji "
                                f"{_trim(have)}")
    return checked, findings


def _trim(value, width=96):
    s = "<missing>" if value is None else str(value)
    return s if len(s) <= width else s[:width] + f"...({len(s)} chars)"


def report() -> int:
    checked, findings = compare()
    rows = reference_rows()
    groups = {}
    for row in rows:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    print(f"{len(rows)} reference rows {groups}, {checked} cells compared")
    for f in findings:
        print("  " + f)
    print("OK" if not findings else f"{len(findings)} findings")
    return 0 if not findings else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--compare", action="store_true",
                    help="compare every reference row and exit non-zero on a finding")
    ap.add_argument("--report", action="store_true", help="the same, with a summary")
    args = ap.parse_args(argv)
    if not (args.compare or args.report):
        ap.error("nothing to do: pass --compare or --report")
    return report()


if __name__ == "__main__":
    raise SystemExit(main())
