"""Compare PyFiji's six plain-bytes `File ▸ Save As` rows against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/plain_writers_survey.py --write-synth
    .venv/Scripts/python.exe tools/plain_writers_survey.py --measure
    .venv/Scripts/python.exe tools/plain_writers_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `roi_writer_survey` and
`xy_writer_survey` gave the pair: an unattended session cannot type a `jjs` command line, and
the same measurement behind a tool's flag can. Findings in
`docs/wayfinder/plain-writers-rows.md`
([#494](https://github.com/aseeber/PyFiji/issues/494)).

NO `--check` FLAG, AND THAT IS THE WRITER FAMILY'S RULE
=======================================================
`tests/test_plain_writers.py` reads the committed reference and makes the same comparison, so
the ratchet is a test rather than a flag — `tools/writer_survey.py`'s own *NO --check*
paragraph is the precedent and its reason is arithmetic: a `tools/*.py` holding the quoted
literal for that flag joins `check_sweep`'s population and moves the running total in
`CLAUDE.md`. Six writers landing at once is not a reason to grow that population by one.

WHAT A CASE IS
==============
A **specimen, a format and three settings** — `Prefs.intelByteOrder`, `Analyzer`'s precision
and its `SCIENTIFIC_NOTATION` bit — driven through the `String`-taking arm of `FileSaver`, with
the whole file recorded as length, md5 and hex, plus what the save did to the image: its title,
its `changes` flag and its display range. Fifteen graded cells a case over 62 cases.

The eight formats are seven `FileSaver` methods over six menu rows: `raw` and `rawstack` are
`saveAsRaw(String)` and `saveAsRawStack(String)`, which one row forks between, and `textcsv`
and `texttxt` are one method at two paths, because the delimiter is decided by the filename
(`FileSaver.java:594`).

THREE CASES ARE NOT AGREEMENTS AND ALL THREE ARE ij1 REFUSING
=============================================================
`lut_rgb` and `fits_rgb` are the two guards that answer before they write, and `rawst_g8_le` is
`saveAsRawStack` handed a single image. None of the three leaves a file, so `size`, `md5` and
`hex` are `<null>` on both sides and what is graded is the **message** — which headless is
`System.out.println` on ij1's side (`IJ.java:816-817`) and `IJ.logs` on PyFiji's. `_console`
below is the one mapping between them and its docstring is the argument for it.

THE MIRROR IS THREE DIGESTS AND A RANGE
=======================================
`env.spec.<name>`, `env.pixels.<name>`, `env.lut.<name>` and `env.disp.<name>` are what the
recipes here have to reproduce before a single graded cell is read. `pixels` is big-endian
whatever the case writes, so it grades the specimen and never the byte order under test.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import os
import pathlib
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from pyfiji.ij1 import (analyzer, calibration as cal_mod, file_saver, image_plus,  # noqa: E402
                        lut as lut_mod, prefs)
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus, java_double_string  # noqa: E402
from pyfiji.ij1.measurements import SCIENTIFIC_NOTATION  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
OUT = REPO / "build" / "plain-writers-py"
SYNTH = REPO / "build" / "plain-writers-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "plain-writers-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "plain-writers-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "plain_writers_reference.js"

MISSING = "<absent>"

#: `tools/plain_writers_reference.js`' `WIDTH`, `HEIGHT` and `SLICES`, mirrored. 7 is chosen
#: for BMP: `7*3 % 4` is 1 and `7 % 4` is 3, so the 24-bit rows pad by 3 bytes and the 8-bit
#: rows by 1 — two different non-zero pads out of one width.
WIDTH = 7
HEIGHT = 5
SLICES = 3

#: The `Info` property `g16info` carries, character for character the oracle's `FITS_INFO`.
#: Only `OBSERVER` and `COMMENT` survive `createHeader:330-336` into the file; `X       = 1`
#: does not, because `s.trim().length() > 1` is a **length** test on the whole line and that
#: line is nine characters, so it does survive — which is why it is here, as the case that
#: makes the test's shape visible rather than assumed.
FITS_INFO = "\n".join([
    "SIMPLE  =                    T / conforming",
    "BITPIX  =                  -64 / a lie this writer overwrites",
    "NAXIS   =                    2",
    "OBSERVER= 'a name that survives'",
    "COMMENT   one comment card",
    "X       = 1",
    "END",
])

SPECIMENS = ("g8", "g8inv", "g8fire", "g16", "g16sig", "g16lin", "g16info", "g16disp",
             "g32", "rgb", "st8", "st16")


# ---------------------------------------------------------------------------
# the mirrored recipes
# ---------------------------------------------------------------------------
def byte_pixels(slice_index: int) -> np.ndarray:
    """`((i + slice*11) * 7) & 255` over the flat index — the oracle's `bytePixels`."""
    flat = np.arange(WIDTH * HEIGHT, dtype=np.int64)
    return (((flat + slice_index * 11) * 7) & 255).astype(np.uint8).reshape(HEIGHT, WIDTH)


def short_pixels(slice_index: int) -> np.ndarray:
    """`((i + slice*4) * 1800) & 0xffff` — the top sample is 61200, above 32767 on purpose."""
    flat = np.arange(WIDTH * HEIGHT, dtype=np.int64)
    return (((flat + slice_index * 4) * 1800) & 0xFFFF).astype(np.uint16).reshape(HEIGHT, WIDTH)


def float_pixels() -> np.ndarray:
    """`i*0.5 - 3.0`, with NaN, +Inf, -Inf and -0.0 at 0..3.

    Four values no arithmetic comparison can tell apart and four bit patterns the hex column
    can — the same reason `tiff-writer-reference.tsv`'s `g32` has them.
    """
    flat = np.arange(WIDTH * HEIGHT, dtype=np.float64) * 0.5 - 3.0
    out = flat.astype(np.float32)
    out[0] = np.float32("nan")
    out[1] = np.float32("inf")
    out[2] = np.float32("-inf")
    out[3] = np.float32(-0.0)
    return out.reshape(HEIGHT, WIDTH)


def color_pixels() -> np.ndarray:
    """`0xAARRGGBB` with alpha 0xff, r `(i*7)&255`, g `255-r`, b `(i*3)&255`."""
    flat = np.arange(WIDTH * HEIGHT, dtype=np.int64)
    r = (flat * 7) & 255
    g = 255 - r
    b = (flat * 3) & 255
    return ((0xFF << 24) | (r << 16) | (g << 8) | b).astype(np.uint32).reshape(HEIGHT, WIDTH)


def colour_palette() -> lut_mod.Lut:
    """r=i, g=255-i, b=(i*3)&255 — neither grayscale nor the identity ramp."""
    i = np.arange(256, dtype=np.int64)
    palette = np.stack([i, 255 - i, (i * 3) & 255], axis=1).astype(np.uint8)
    return lut_mod.Lut(palette)


def build(name: str) -> ImagePlus:
    """One specimen, mirroring `plain_writers_reference.js`' `makeImage`.

    Mirrored and not shared: `env.spec.<name>` and the three digests beside it are the
    assertion that the two agree, and `mirror_check` reads them before any graded cell.
    """
    if name in ("g8", "g8inv", "g8fire"):
        luts = None
        if name == "g8fire":
            luts = [colour_palette()]
        elif name == "g8inv":
            luts = [lut_mod.inverting()]
        return ImagePlus.from_array(name, byte_pixels(0), luts=luts)
    if name in ("g16", "g16sig", "g16lin", "g16info", "g16disp"):
        imp = ImagePlus.from_array(name, short_pixels(0))
        if name == "g16sig":
            cal = imp.calibration
            cal.set_signed_16bit()
            imp.set_calibration(cal)
        elif name == "g16lin":
            cal = imp.calibration
            cal.set_function(cal_mod.STRAIGHT_LINE, (100.0, 2.0), "gray")
            imp.set_calibration(cal)
        elif name == "g16info":
            imp.set_property("Info", FITS_INFO)
        elif name == "g16disp":
            imp.set_display_range(1000, 2000)
        return imp
    if name == "g32":
        return ImagePlus.from_array(name, float_pixels())
    if name == "rgb":
        return ImagePlus.from_array(name, color_pixels())
    if name in ("st8", "st16"):
        maker = byte_pixels if name == "st8" else short_pixels
        volume = np.stack([maker(s) for s in range(SLICES)])
        imp = ImagePlus.from_array(name, volume)
        imp.slice_labels = [f"s{s}" for s in range(SLICES)]
        return imp
    raise ValueError(f"unknown specimen {name}")


# ---------------------------------------------------------------------------
# the mirror
# ---------------------------------------------------------------------------
def _md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def spec_description(imp: ImagePlus) -> str:
    """`env.spec.<name>`'s twelve semicolon-separated readings, in the oracle's order."""
    cal = imp.calibration
    coefficients = cal.coefficients
    coef = "-" if not coefficients else ",".join(
        java_double_string(float(c)) for c in coefficients)
    info = imp.get_property("Info")
    return ";".join([
        str(imp.width), str(imp.height), str(imp.stack_size()), str(imp.bit_depth()),
        str(imp.image_type), _java_bool(imp.is_inverted_lut()),
        str(lut_mod.map_size(lut_mod.create_lut(imp))),
        str(cal.function), coef, _java_bool(cal.is_signed_16bit()),
        _java_bool(cal.calibrated()),
        "-" if info is None else _md5(info.encode("utf-8")),
    ])


def pixel_digest(imp: ImagePlus) -> str:
    """Every sample, **big-endian whatever the row writes** — the oracle's `pixelDigest`."""
    out = io.BytesIO()
    for index in range(imp.stack_size()):
        plane = imp.plane(*imp.position_from_index(index + 1)) if imp.stack_size() > 1 \
            else imp.plane()
        if imp.bit_depth() == 8:
            out.write(np.ascontiguousarray(plane, dtype=np.uint8).reshape(-1).tobytes())
        elif imp.bit_depth() == 16:
            out.write(np.ascontiguousarray(plane, dtype=np.uint16).reshape(-1)
                      .astype(">u2").tobytes())
        elif imp.bit_depth() == 32:
            out.write(np.ascontiguousarray(plane, dtype=np.float32).reshape(-1)
                      .astype(">f4").tobytes())
        else:
            out.write(np.ascontiguousarray(plane, dtype=np.uint32).reshape(-1)
                      .astype(">u4").tobytes())
    return _md5(out.getvalue())


def lut_digest(imp: ImagePlus) -> str:
    """`imp.createLut()`'s 768 bytes as a digest, or `-` for a map ij1 will not write."""
    table = lut_mod.create_lut(imp)
    if lut_mod.map_size(table) != 256:
        return "-"
    return _md5(np.ascontiguousarray(table.get_bytes(), dtype=np.uint8).tobytes())


def display_description(imp: ImagePlus) -> str:
    """`getDisplayRangeMin()..getDisplayRangeMax()` through Java's `Double.toString`."""
    low, high = imp.display_range()
    return f"{java_double_string(float(low))}..{java_double_string(float(high))}"


def _java_bool(value) -> str:
    return "true" if value else "false"


def mirror_check() -> list[str]:
    """Every specimen's four env readings, rebuilt here and diffed. Empty means agreed."""
    env = read_env()
    problems = []
    for name in SPECIMENS:
        imp = build(name)
        for key, got in (("spec", spec_description(imp)),
                         ("pixels", pixel_digest(imp)),
                         ("lut", lut_digest(imp)),
                         ("disp", display_description(imp))):
            want = env.get(f"{key}.{name}", MISSING)
            if want != got:
                problems.append(f"{key}.{name}: reference {want!r}, here {got!r}")
    return problems


# ---------------------------------------------------------------------------
# driving one case
# ---------------------------------------------------------------------------
#: `format -> (the FileSaver method, the extension the oracle used)`. Seven methods over six
#: menu rows; see the module docstring.
FORMATS = {
    "raw": ("save_as_raw", ".raw"),
    "rawstack": ("save_as_raw_stack", ".raw"),
    "lut": ("save_as_lut", ".lut"),
    "textcsv": ("save_as_text", ".csv"),
    "texttxt": ("save_as_text", ".txt"),
    "pgm": ("save_as_pgm", ".pgm"),
    "bmp": ("save_as_bmp", ".bmp"),
    "fits": ("save_as_fits", ".fits"),
}


def set_byte_order(little: bool) -> None:
    """Write bit 13 of `prefs.options`, which is the door the Options dialog uses.

    Session-scoped, per ADR 0011: `prefs.set` never reaches `IJ_Prefs.txt`. The whole word is
    rewritten rather than the bit alone because that is what ij1's `saveOptions` does, and
    reading it back through `prefs.bit` is what `FileSaver._write_raw` will do.
    `tiff_writer_survey.set_byte_order` is the same three lines for the same bit.
    """
    word = prefs.get(prefs.OPTIONS)
    mask = prefs.INTEL_BYTE_ORDER_BIT.mask
    prefs.set(prefs.OPTIONS, word | mask if little else word & ~mask)


def _console(entries, separator: str) -> str:
    """`IJ.logs` as the console line ij1 would have printed, headless.

    ij1 with `ij==null` prints the **message** and nothing else, for both doors this survey
    reaches: `IJ.log(s)` prints `s`, and `IJ.error(title, msg)` reaches `showMessage`, whose
    null-instance arm is `System.out.println(msg)` (`IJ.java:816-817`) — the title is used for
    a dialog that is not there. PyFiji stores an error as `<<error>> {title}: {msg}` so that a
    log window could show both, so this strips back to ij1's half.

    The entries come from a listener rather than from the list, because `IJ.error` sets
    `last_error_message` **before** it appends (`ij.py:1172-1174`) and the message is the only
    part ij1 prints — which is what lets a single-positional `IJ.error(msg)`, whose text has no
    title in it at all, and a two-argument one come out the same shape.
    """
    return _cell("".join(entry + separator for entry in entries))


def _cell(value: str) -> str:
    """One TSV cell, escaped the way the oracle's `cell()` escapes it.

    Tabs, CR and LF are spelled so that a case is always one row — so a `log` cell holding a
    Windows line ending reads `\\r\\n` in the committed table and has to be compared as that
    rather than as the two control characters.
    """
    if not value:
        return "<empty>"
    return value.replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def _capture_logs():
    """A listener over `IJ.log` and `IJ.error`, returning `(entries, restore)`."""
    entries = []

    def listen(text):
        if text.startswith("<<error>> "):
            entries.append(str(IJ.last_error_message))
        else:
            entries.append(text)

    previous = IJ.log_listener
    IJ.log_listener = listen
    return entries, (lambda: setattr(IJ, "log_listener", previous))


def run_row(row: dict, separator: str) -> dict:
    """One reference row through PyFiji, into the same cells the oracle recorded."""
    method_name, extension = FORMATS[row["format"]]
    imp = build(row["specimen"])
    # `updateImp:677`'s `imp.changes = false` is the whole of what a path arm writes back to
    # the image, and it is only visible against a `true` — the oracle sets the same flag.
    imp.changes = True
    set_byte_order(row["intel"] == "true")
    previous_precision = analyzer.get_precision()
    previous_measurements = analyzer.get_measurements()
    analyzer.set_precision(int(row["precision"]))
    analyzer.set_measurements(
        previous_measurements | SCIENTIFIC_NOTATION if row["scientific"] == "true"
        else previous_measurements & ~SCIENTIFIC_NOTATION)
    entries, restore = _capture_logs()

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / (row["case"] + extension)
    if path.exists():
        path.unlink()
    out = {"returned": "<null>", "threw": "<null>", "message": "<null>",
           "title": "<null>", "changes": "<null>", "disp": "<null>"}
    try:
        returned = getattr(file_saver.FileSaver(imp), method_name)(str(path))
        out["returned"] = _java_bool(returned)
        out["title"] = imp.title
        out["changes"] = _java_bool(imp.changes)
        out["disp"] = display_description(imp)
    except Exception as error:                                # noqa: BLE001 — the cell
        out["threw"] = _java_name(error)
        out["message"] = str(error) or "<null>"
    finally:
        restore()
        analyzer.set_precision(previous_precision)
        analyzer.set_measurements(previous_measurements)

    out["log"] = _console(entries, separator) or "<empty>"
    if path.exists():
        data = path.read_bytes()
        out["size"] = str(len(data))
        out["md5"] = _md5(data)
        out["hex"] = data.hex() if data else "<empty>"
    else:
        out["size"] = "-1"
        out["md5"] = "<null>"
        out["hex"] = "<null>"
    out["disp0"] = display_description(build(row["specimen"]))
    return out


#: The Java class name each Python exception stands in for, so that a `threw` cell can be
#: compared rather than gated. Only one case throws — `raw_st8_le`, where `saveAsRaw(path)`
#: pins `fi.nImages = 1` and then hands `ImageWriter` an `Object[]` — and ij1's answer there is
#: a `ClassCastException` out of `(byte[])fi.pixels`. PyFiji reaches the same statement and
#: numpy raises on the same cast, so the pair is a correspondence and not a coincidence; any
#: other exception is reported under its own Python name and will not match.
_JAVA_NAMES = {
    "ValueError": "java.lang.ClassCastException",
    "TypeError": "java.lang.ClassCastException",
}


def _java_name(error: Exception) -> str:
    return _JAVA_NAMES.get(type(error).__name__, type(error).__name__)


# ---------------------------------------------------------------------------
# reading, grading, printing
# ---------------------------------------------------------------------------
def read_reference() -> list[dict]:
    with REFERENCE.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def read_env() -> dict:
    with ENV.open(encoding="utf-8", newline="") as handle:
        return {row["key"]: row["value"] for row in csv.DictReader(handle, delimiter="\t")}


#: The columns graded cell by cell. `group`, `case`, `specimen`, `format`, `intel`,
#: `precision` and `scientific` are the case's own key and are not graded; `disp0` is the
#: pristine display range and is graded, because a specimen whose range started somewhere else
#: would make every `disp` cell meaningless.
GRADED = ("returned", "threw", "message", "size", "md5", "hex", "title", "changes",
          "disp0", "disp", "log")

#: `(case, column) -> why this one cell is not compared`. One entry, and it is a **JVM**
#: string rather than an ij1 one: `[Ljava.lang.Object; cannot be cast to [B` is what
#: `java.lang.ClassCastException` says about a failed array cast, and reproducing it in Python
#: would be transcribing HotSpot rather than ImageJ. The cell it belongs to is graded in every
#: other column — `threw` is compared and matches, and so do the empty file, the `<null>`
#: return and the three unrecorded image readings — so what is gated here is the wording of a
#: message and not the behaviour behind it. Named rather than dropped: a gate that is not
#: printed is a gate nobody re-examines.
GATED = {
    ("raw_st8_le", "message"):
        "java.lang.ClassCastException's own text names the JVM's array type spellings "
        "([Ljava.lang.Object; and [B), which no Python exception can carry; `threw` is "
        "compared and agrees",
}


def grade(reference=None) -> tuple[int, list[str], int, dict]:
    """`(cells, diffs, gated, per_column)` — pure, prints nothing.

    Split out so that the mutation pass can read the cell counts off the shipped derivation
    rather than off a probe (#195/#338).
    """
    rows = read_reference() if reference is None else reference
    separator = read_env().get("line.separator", "\\r\\n").replace("\\r", "\r").replace(
        "\\n", "\n")
    cells = gated = 0
    diffs: list[str] = []
    per_column: dict[str, int] = {}
    for row in rows:
        got = run_row(row, separator)
        for column in GRADED:
            if (row["case"], column) in GATED:
                gated += 1
                continue
            want = row[column]
            mine = got.get(column, MISSING)
            if mine == "":
                mine = "<empty>"
            if want in ("<null>", "<empty>") and mine in ("<null>", "<empty>") \
                    and want != mine and column in ("hex", "md5", "message", "log"):
                # `<null>` and `<empty>` are the oracle's two spellings for *no cell*; the
                # distinction is real for a file (absent versus zero-length) and is not for a
                # console capture, so it is only enforced on `size`.
                mine = want
            cells += 1
            if want != mine:
                diffs.append(f"{row['case']}.{column}: reference {want!r}, here {mine!r}")
                per_column[column] = per_column.get(column, 0) + 1
    return cells, diffs, gated, per_column


def write_synth() -> int:
    """Write the mirrored recipes out, so a recipe edit is visible before the jjs step runs."""
    SYNTH.mkdir(parents=True, exist_ok=True)
    lines = []
    for name in SPECIMENS:
        imp = build(name)
        lines.append(f"{name}\t{spec_description(imp)}\t{pixel_digest(imp)}"
                     f"\t{lut_digest(imp)}\t{display_description(imp)}")
    (SYNTH / "recipes.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(SPECIMENS)} specimen(s) -> {SYNTH / 'recipes.tsv'}")
    for line in lines:
        print("  " + line)
    return 0


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine."""
    for path in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not path.exists():
            print(f"missing: {path}")
            return 1
    command = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE)]
    done = subprocess.run(command, cwd=str(REPO), capture_output=True, text=True)
    sys.stdout.write(done.stdout)
    sys.stderr.write(done.stderr)
    if done.returncode != 0:
        return done.returncode
    env = read_env()
    for key in ("threads.timed.out", "windows.open", "frames.up"):
        if env.get(key) != "0":
            print(f"REFUSED: {key} is {env.get(key)!r} — the run touched something")
            return 1
    if env.get("ij.version") != "1.54p":
        print(f"REFUSED: ij.version is {env.get('ij.version')!r}")
        return 1
    if env.get("cases") != env.get("rows"):
        print(f"REFUSED: {env.get('cases')} case(s) and {env.get('rows')} row(s)")
        return 1
    print(f"measured {env.get('rows')} row(s) against ij {env.get('ij.version')}")
    return 0


def compare() -> int:
    """The printer, and the only place exit status is decided."""
    mirrored = mirror_check()
    print(f"{len(SPECIMENS)} specimens, {len(mirrored)} recipe check(s) dirty")
    for problem in mirrored:
        print("  mirror " + problem)
    rows = read_reference()
    cells, diffs, gated, per_column = grade(rows)
    print(f"{cells} cells over {len(rows)} rows: {cells - len(diffs)} agree, "
          f"{len(diffs)} differ, {gated} gated")
    for (case, column), why in sorted(GATED.items()):
        print(f"  gated {case}.{column}: {why}")
    for diff in diffs[:40]:
        print("  " + _trim(diff))
    if len(diffs) > 40:
        print(f"  ... and {len(diffs) - 40} more")
    if per_column:
        print("  by column: " + ", ".join(f"{k}={v}" for k, v in sorted(per_column.items())))
    return 1 if diffs or mirrored else 0


def _trim(text: str, limit: int = 300) -> str:
    return text if len(text) <= limit else text[:limit] + f"… ({len(text)} chars)"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-synth", action="store_true",
                        help="write the mirrored recipes to build/plain-writers-synth")
    parser.add_argument("--measure", action="store_true",
                        help="run tools/plain_writers_reference.js under jjs")
    parser.add_argument("--compare", action="store_true",
                        help="diff PyFiji against the committed reference, cell by cell")
    args = parser.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
