"""PyFiji's calibrated `Image ▸ Type ▸ 8-bit` against ij1's, cell by cell.

    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
         -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/calibrate_reference.js
    .venv/Scripts/python.exe tools/calibrate_survey.py --compare

Reads `docs/wayfinder/calibrate-reference.tsv` — what ij1 1.54p does when
`Prefs.calibrateConversions` is true — and drives PyFiji over the same specimens.
Findings in `docs/wayfinder/the-calibrated-arm.md`
([#224](https://github.com/aseeber/PyFiji/issues/224)).

**No `--check` arm, and that is the sibling's shape rather than an omission.**
`tools/convert32_survey.py` compares the same way against the same kind of table and takes
none either: the ratchet is `tests/test_calibrate.py`, which drives `findings()`,
`pyfiji_row()` **and `compare()`** and asserts the answer of every row.
`tools/check_sweep.py`'s population is every `tools/*.py` whose source contains the quoted
flag literal, so a tool joins that sweep by taking the arm — and a survey whose whole output
is a diff a test module already asserts would be a second gate over one measurement, not a
second measurement.

This sentence said the test drove `compare()` while the test drove only `findings()`, which
left `compare()` and `main()` reachable from nothing in the suite — a survey nobody runs is
one that can rot without a red anywhere. The test now drives both, which is why the claim is
spelled out rather than implied.

THE VOCABULARY, AND WHY A REFUSAL IS AN ANSWER AND NOT A GAP
============================================================
PyFiji builds this arm for **uncalibrated 16-bit** images and refuses the rest by name, so
most of the reference's rows are rows PyFiji is *supposed* not to reproduce. A comparison
that scored those as failures would be unreadable, and one that skipped them would stop
noticing when a refusal silently became a wrong answer. So every row gets one of four, and
the closed set is the point:

    agrees      PyFiji produced ij1's cells
    refused     PyFiji raised NotTranscribed, and the sentence names an ij1 method
    differs     PyFiji produced something else. The only failing answer.
    not-driven  the row is not a conversion — the `fit` and `stats` groups, which are
                measurements of ij1's own arithmetic rather than of a command

**A `refused` row is checked, not waved through.** The refusal has to name a method that
exists in the pinned tree, which is what stops *"PyFiji has not built this"* from drifting
into a sentence that names nothing a ticket can pick up.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import pathlib
import struct
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

REFERENCE = ROOT / "docs" / "wayfinder" / "calibrate-reference.tsv"
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: The specimen recipe, **the same one `tools/calibrate_reference.js` builds from** and the
#: same one `tools/convert32_survey.py` uses for the specimens they share. `in_md5` is what
#: says the two languages agree; a fill is `[z0, z1, y0, y1, x0, x1, value]` over the
#: half-open box, applied in order, and a value written as `("bits", n)` is a float32 **bit
#: pattern** — the only way to put a chosen NaN payload in a specimen and have both
#: languages agree about it.
SPECIMENS: dict[str, dict] = {
    "a8": {"bits": 8, "d": 1, "h": 4, "w": 5, "title": "plain8", "fills": [
        (0, 1, 0, 4, 0, 5, 10), (0, 1, 0, 4, 3, 5, 200), (0, 1, 1, 2, 1, 2, 255),
        (0, 1, 3, 4, 0, 1, 0)]},
    "b16": {"bits": 16, "d": 1, "h": 4, "w": 5, "title": "plain16", "fills": [
        (0, 1, 0, 4, 0, 5, 1000), (0, 1, 0, 4, 3, 5, 40000), (0, 1, 1, 2, 1, 2, 65535),
        (0, 1, 3, 4, 0, 1, 0)]},
    "b16r": {"bits": 16, "d": 1, "h": 4, "w": 5, "title": "ranged16", "range": (500, 3000),
             "fills": [
        (0, 1, 0, 4, 0, 5, 1000), (0, 1, 0, 4, 3, 5, 40000), (0, 1, 1, 2, 1, 2, 65535)]},
    "s16": {"bits": 16, "d": 1, "h": 4, "w": 5, "title": "signed16",
            "cal": {"signed": True}, "fills": [
        (0, 1, 0, 4, 0, 5, 32768), (0, 1, 0, 4, 3, 5, 40000), (0, 1, 1, 2, 1, 2, 65535),
        (0, 1, 3, 4, 0, 1, 0)]},
    "cal16": {"bits": 16, "d": 1, "h": 4, "w": 5, "title": "cal16",
              "cal": {"func": 0, "coeff": (100.0, 0.5), "unit": "OD"}, "fills": [
        (0, 1, 0, 4, 0, 5, 1000), (0, 1, 0, 4, 3, 5, 40000), (0, 1, 1, 2, 1, 2, 65535)]},
    "f32": {"bits": 32, "d": 1, "h": 4, "w": 5, "title": "float32", "fills": [
        (0, 1, 0, 4, 0, 5, 1.5), (0, 1, 0, 4, 3, 5, -12.25),
        (0, 1, 1, 2, 1, 2, ("bits", 0x7FC0DEAD))]},
    "f32r": {"bits": 32, "d": 1, "h": 4, "w": 5, "title": "float32 ranged",
             "range": (-5.5, 20.25), "fills": [
        (0, 1, 0, 4, 0, 5, 1.5), (0, 1, 0, 4, 3, 5, -12.25)]},
    "st16": {"bits": 16, "d": 3, "h": 3, "w": 4, "title": "stack16",
             "labels": ("a", "b", "c"), "fills": [
        (0, 3, 0, 3, 0, 4, 1000), (0, 1, 0, 3, 0, 2, 40000), (2, 3, 0, 3, 0, 4, 65535)]},
    "stroi16": {"bits": 16, "d": 3, "h": 3, "w": 4, "title": "roistack16", "fills": [
        (0, 3, 0, 3, 0, 4, 5000), (0, 3, 0, 1, 0, 1, 100), (0, 3, 2, 3, 3, 4, 60000)]},
    "stcal16": {"bits": 16, "d": 3, "h": 3, "w": 4, "title": "calstack16",
                "cal": {"func": 0, "coeff": (100.0, 0.5), "unit": "OD"}, "fills": [
        (0, 3, 0, 3, 0, 4, 1000), (0, 1, 0, 3, 0, 2, 40000), (2, 3, 0, 3, 0, 4, 65535)]},
}

DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32}

#: The four answers, closed. `compare` fails on `differs` and on nothing else — see the
#: module docstring for why the other three are outcomes rather than omissions.
ANSWERS = ("agrees", "refused", "differs", "not-driven")

#: The cells a conversion's row is compared on. `out_md5` and `range` are the two the ticket
#: is about; the calibration cells are here because **about half the specimens return ij1's
#: own input pixels on both arms** and would agree on `out_md5` alone while the calibration
#: this method installs went unwatched. `calfunc`/`calunit` are what separate them, and
#: `scaling_out` is what witnesses `ImageConverter.java:80`.
COMPARED = ("out_md5", "bits", "stacksize", "range", "calfunc", "calunit", "scaling_out")

#: **The input side, checked before the conversion rather than after it.** The header calls
#: `in_md5` "what says the two languages agree" and for two drafts nothing compared it, so
#: the recipe below could have drifted from the JS one and every `agrees` row would have
#: been PyFiji reproducing ij1 *on a different specimen*. Checked separately from `COMPARED`
#: because it is a property of `make_image`, not of the conversion, and it holds for the
#: `fit` rows' absence too.
COMPARED_IN = ("in_md5", "intype", "inrange", "incalibrated")


def _fill_value(v):
    if isinstance(v, tuple) and v and v[0] == "bits":
        return struct.unpack("<f", struct.pack("<I", v[1]))[0]
    return v


def build(name: str) -> np.ndarray:
    """The voxels, as `(d, h, w)` — the axis order `stackBytes` walks in the reference."""
    s = SPECIMENS[name]
    arr = np.zeros((s["d"], s["h"], s["w"]), dtype=DTYPE[s["bits"]])
    for z0, z1, y0, y1, x0, x1, value in s["fills"]:
        arr[z0:z1, y0:y1, x0:x1] = _fill_value(value)
    return arr


def make_image(name: str):
    """One specimen as an `ImagePlus`, in the reference's own order.

    **Calibration before range**, because `set_calibration` copies and runs `set_image`,
    which is the step that can disable what was just set — the same fixed order
    `calibrate_reference.js` and `convert32_survey.py` both spell out, so the two languages
    cannot disagree about it.
    """
    from pyfiji.ij1 import calibration
    from pyfiji.ij1.image_plus import ImagePlus

    s = SPECIMENS[name]
    arr = build(name)
    imp = ImagePlus(s["title"], arr if s["d"] > 1 else arr[0])
    if s.get("cal"):
        cal = calibration.Calibration()
        if s["cal"].get("signed"):
            cal.set_signed_16bit()
        else:
            cal.set_function(s["cal"]["func"], s["cal"]["coeff"], s["cal"]["unit"])
        imp.set_calibration(cal)
    if s.get("range"):
        imp.set_display_range(*s["range"])
    return imp


def digest(imp) -> str:
    """The stack's bytes, little-endian, slice 1 first — `stackBytes`' order exactly."""
    nT, nZ, nC, h, w = imp.planes.shape
    buf = bytearray()
    for t in range(nT):
        for z in range(nZ):
            for c in range(nC):
                buf += np.ascontiguousarray(imp.planes.plane(t, z, c)).tobytes()
    return hashlib.md5(bytes(buf)).hexdigest()


def hex16(v: float) -> str:
    """A double as its raw bit pattern, which is how the reference records every number
    that came out of a fit. A decimal rendering rounds and cannot separate two NaNs."""
    return f"{struct.unpack('<Q', struct.pack('<d', float(v)))[0]:016x}"


def in_cells(imp) -> dict[str, str]:
    """The reference's four input-side columns, read before the conversion runs.

    Spelled exactly as `calibrate_reference.js` spells them, including `js()`'s plain
    decimal rendering -- a mismatch here means the two languages built different specimens,
    which would make every downstream agreement meaningless.
    """
    lo, hi = imp.display_range()
    return {"in_md5": digest(imp),
            "intype": str(imp.image_type),
            "inrange": f"{_js(lo)}..{_js(hi)}",
            "incalibrated": "true" if imp.calibration.calibrated() else "false"}


def _js(v) -> str:
    """`calibrate_reference.js`'s `js()` -- a plain decimal with trailing zeros stripped."""
    d = float(v)
    if d != d:
        return "nan"
    if d == float("inf"):
        return "inf"
    if d == float("-inf"):
        return "-inf"
    from decimal import Decimal
    return format(Decimal(repr(d)).normalize(), "f")


def cells(imp) -> dict[str, str]:
    """PyFiji's answer for the compared columns, spelled the way the reference spells it."""
    lo, hi = imp.display_range()
    cal = imp.calibration
    return {"out_md5": digest(imp),
            "bits": str(imp.bit_depth()),
            "stacksize": str(imp.stack_size()),
            "range": hex16(lo) + "," + hex16(hi),
            "calfunc": str(cal.function),
            "calunit": cal.value_unit if cal.value_unit is not None else "-"}


def read_reference() -> list[dict[str, str]]:
    with io.open(REFERENCE, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def _drive(row: dict[str, str], imp) -> None:
    """The door named in the row's `group`, driven the way the reference drove it."""
    from pyfiji.ij1 import image_converter
    from pyfiji.ij1.converter import Converter
    from pyfiji.ij1.window_manager import WindowManager

    group = row["group"]
    if group in ("roi", "noroi"):
        # The same 2x1 rectangle `calibrate_reference.js`'s `roi` group sets, and the
        # `noroi` half is the control that says the rectangle is what moved the cells.
        if group == "roi":
            from pyfiji.ij1.roi import Roi
            imp.roi = Roi(1, 1, 2, 1)
        image_converter.convert_and_calibrate(imp, "8-bit")
    elif group == "ic":
        image_converter.ImageConverter(imp).convert_to_gray8()
    elif group in ("cac", "dbg"):
        # **`dbg` is `cac`'s door and not `ic`'s**, which is worth a line because getting it
        # wrong is invisible on seven of the eight specimens: the two doors agree everywhere
        # except `a8`, where the direct call converts and the guarded one skips the branch.
        # That one row is what caught it.
        image_converter.convert_and_calibrate(imp, "8-bit")
    elif group == "cac16":
        image_converter.convert_and_calibrate(imp, "16-bit")
    elif group == "scale":
        # Two rows, and the door is the `door` column rather than the group: the point of
        # the group is that the SAME specimen takes two different arms from the same
        # starting state, so the group name cannot pick between them.
        if row["door"] == "convertAndCalibrate":
            image_converter.convert_and_calibrate(imp, "8-bit")
        else:
            image_converter.ImageConverter(imp).convert_to_gray8()
    elif group == "cmd":
        WindowManager.set_temp_current_image(imp)
        try:
            Converter().run("8-bit")
        finally:
            WindowManager.set_temp_current_image(None)
    else:                                              # pragma: no cover - guarded above
        raise AssertionError(f"no door for group {group!r}")


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """One reference row, answered: `answer`, the cells, and the refusal if there was one."""
    from pyfiji.ij1 import image_converter, prefs
    from pyfiji.ij1.shortfall import NotTranscribed

    if row["group"] in ("fit", "stats"):
        return {"answer": "not-driven", "refusal": "-"}
    imp = make_image(row["specimen"])
    got_in = in_cells(imp)
    bad_in = [c for c in COMPARED_IN if got_in[c] != row[c]]
    if bad_in:
        return {"answer": "differs", "refusal": "-", "bad": ",".join(bad_in),
                "where": "input"}
    prefs.set(prefs.CALIBRATE_CONVERSIONS, row["calib"] == "1")
    # **Read the starting state off the row rather than assuming it.** The reference starts
    # `doScaling` at ij1's own `true` on every row but the `scale` group's, which start
    # `false` on purpose so that `:80`'s write is visible. A survey that hard-coded `True`
    # would drive a different conversion than the one the row records -- and did, for one
    # draft, turning every uncalibrated row into a mismatch.
    prefs.set(prefs.DO_SCALING, row["scaling_in"] != "false")
    try:
        _drive(row, imp)
    except NotTranscribed as exc:
        return {"answer": "refused", "refusal": str(exc)}
    finally:
        prefs.set(prefs.CALIBRATE_CONVERSIONS, False)
    got = cells(imp)
    got["scaling_out"] = "true" if image_converter.get_do_scaling() else "false"
    bad = [c for c in COMPARED if got[c] != row[c]]
    out = {"answer": "differs" if bad else "agrees",
           "refusal": "-", "bad": ",".join(bad), "where": "output"}
    out.update({f"got_{k}": v for k, v in got.items()})
    return out


#: The ij1 methods a refusal is allowed to name. Derived from the pinned tree rather than
#: listed by hand would be better and is not available: a refusal names a *method*, and the
#: tree has no index of those. So the check is the weaker one that each name's **class**
#: exists as a file, which still catches the failure this is for — a refusal that names
#: something invented, or a class that was renamed out from under a committed sentence.
def _named_classes(sentence: str) -> list[str]:
    out = []
    for word in sentence.replace("(", " ").replace(")", " ").split():
        if "." in word and word.split(".")[0][:1].isupper():
            out.append(word.split(".")[0])
    return out


def findings(rows=None) -> list[str]:
    """Every disagreement, tagged. `compare` prints these and exits on them."""
    rows = read_reference() if rows is None else rows
    out: list[str] = []
    seen = set()
    for row in rows:
        answer = pyfiji_row(row)
        seen.add(answer["answer"])
        where = f"{row['group']}/{row['specimen']}/calib={row['calib']}"
        if answer["answer"] == "differs":
            out.append(f"differs: {where} on {answer['bad']} "
                       f"({answer.get('where', 'output')} side)")
        if answer["answer"] == "refused":
            named = _named_classes(answer["refusal"])
            if not named:
                out.append(f"unnamed: {where} refused without naming an ij1 method: "
                           f"{answer['refusal']}")
            for cls in named:
                if not list(TREE.rglob(f"{cls}.java")) and TREE.exists():
                    out.append(f"invented: {where} names {cls}, which is not in the tree")
    if not seen <= set(ANSWERS):
        out.append(f"vocabulary: {sorted(seen - set(ANSWERS))} outside ANSWERS")
    if not REFERENCE.exists():
        out.append(f"missing: no reference at {REFERENCE}")
    return out


def compare() -> int:
    rows = read_reference()
    tally: dict[str, int] = {a: 0 for a in ANSWERS}
    detail = []
    for row in rows:
        answer = pyfiji_row(row)
        tally[answer["answer"]] += 1
        detail.append((row, answer))
    print(f"== calibrate: PyFiji against ij1 over {len(rows)} reference rows ==")
    for a in ANSWERS:
        print(f"  {tally[a]:>4}  {a}")
    bad = findings(rows)
    for row, answer in detail:
        if answer["answer"] == "refused":
            print(f"  refused  {row['group']:<6}{row['specimen']:<7}"
                  f"calib={row['calib']:<9}{answer['refusal'][:96]}")
    for f in bad:
        print(f"  FAIL  {f}")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the committed reference")
    args = ap.parse_args(argv)
    if args.compare:
        return compare()
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
