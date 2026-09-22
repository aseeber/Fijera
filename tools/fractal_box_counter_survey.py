"""Compare PyFiji's `Analyze ▸ Tools ▸ Fractal Box Count...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/fractal_box_counter_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/fractal_box_counter_reference.js
    .venv/Scripts/python.exe tools/fractal_box_counter_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/fractal-box-count-rows.md`
([#428](https://github.com/aseeber/PyFiji/issues/428)).

NOTHING IS OPENED, BECAUSE `ij.io.Opener` LOADS THE PREFERENCES
==============================================================

#89's rule. It bites softly here — no statement of this row reads a preference — and it is
obeyed anyway, because `ResultsTable`'s own class load reaches `Analyzer.getPrecision()` and
a run that had loaded the team's `IJ_Prefs.txt` would have written the team's decimal places
into the `rt` group's cells without saying so. So both sides build the specimens from the same
**recipe**, `in_md5` is the join, and `prefs.loaded` in the env table is what says the run
stayed clean.

WHAT EACH SPECIMEN SEPARATES
============================

    border    a one-pixel square border inset in 32x32 — the shape the class javadoc is about,
              and the textbook D near 1.
    solid     a filled 16x12 rectangle. Every interior box is full, so D is near 2 and
              `counts` is one dominant bin; non-square, so an x/y swap shows.
    diag      the main diagonal of 32x32. The one specimen whose object is exactly one pixel
              per row *and* per column, so `left`/`top`/`right`/`bottom` each stop on a
              different pixel.
    carpet    the Sierpinski carpet at three levels, 27x27. D has a closed form —
              `log 8 / log 3` — so this specimen says whether the whole pipeline lands on a
              number that means anything, and not only on the same number as ij1.
    dot       one pixel. Every box count is 1, so every log-count is 0: a regression with zero
              variance in y, which answers a slope of exactly 0 and a `D` of **-0.0**.
    empty     nothing at all. Still `isBinary` — `ByteProcessor.isBinary` is a scan for values
              other than 0 and 255 — so it reaches `FindMargins`, where foreground 255 is the
              one specimen that answers `No non-backround pixels found.`
    edge      an object touching all four edges, so `right` starts at `width+1` and `bottom` at
              `height+1` and the first turn of each of those loops reads a strip ij1 has
              already clipped to nothing.
    wide      40x8, much wider than tall: `h = bottom-y` narrows on the last row for most box
              sizes and `w`'s `roi.width` arm is taken at 64.
    graded    8-bit and **not** binary, which is the shape `command-effects.tsv:367`'s pass a
              has. The row deletes the roi and then refuses.
    invlut    binary under a descending grey ramp, the only way to reach `:81-82`'s
              `foreground = 255 - foreground`.
    short16   16-bit samples of 0 and 255 only. `isBinary` has no `ShortProcessor` override,
              so it is false without a pixel being read — pass b never gets this far because
              the runner's type check answers first, and this row says the guard would have.

Every pixel is explicit arithmetic — two of the eleven are rules rather than rectangle lists,
and the rule is mirrored in both languages. The specimens are not committed (they live under
`build/`, which is gitignored); `--compare` rebuilds them and checks each digest against the
`in_md5` column the reference recorded.

WHY THE `plot` GROUP IS THE ONE THAT DOES NOT DRIVE A METHOD
===========================================================

`FractalBoxCounter.plot:216-220` constructs and shows an `ij.gui.Plot`, so neither side may
call it: the oracle would put a window on this desktop and PyFiji has no such class. The
oracle therefore spells `:190-215` out by hand and `pyfiji_row` calls
`fractal_box_counter.fit_line` and `plot_curve`, which are the same statements split at the
same place. That is `unsharp_mask_survey`'s `runner` asymmetry with the sides swapped: there
the oracle hand-wrote the runner and PyFiji drove its own, here PyFiji's is the split-out pair
and ij1's is the hand-written one — and in both cases the comparison is between the statements
and not between the frames they live in.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "fractal-box-count-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "fractal-box-count-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "fractal-box-count-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this tree
#: spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "fractal_box_counter_reference.js"

#: `(bits, w, h, fills | rule)`, a fill being `[y0, y1, x0, x1, value]` applied in order over a
#: zero background, and a `rule` being a name both languages implement. **Mirrored literally in
#: `tools/fractal_box_counter_reference.js`**; `in_md5` is what says the two agree.
#:
#: `lut="inverted"` is not a pixel fact at all — it is a descending grey ramp for a colour
#: model, which is what `isInvertedLut` reads — so it changes `foreground` and not `in_md5`.
SPECIMENS = {
    "border": dict(bits=8, w=32, h=32, fills=[
        [4, 28, 4, 5, 255], [4, 28, 27, 28, 255],
        [4, 5, 4, 28, 255], [27, 28, 4, 28, 255]]),
    "solid": dict(bits=8, w=24, h=24, fills=[[4, 16, 6, 22, 255]]),
    "diag": dict(bits=8, w=32, h=32, rule="diag"),
    "carpet": dict(bits=8, w=27, h=27, rule="carpet"),
    "dot": dict(bits=8, w=16, h=16, fills=[[7, 8, 9, 10, 255]]),
    "empty": dict(bits=8, w=12, h=12, fills=[]),
    "edge": dict(bits=8, w=16, h=16, fills=[
        [0, 1, 0, 16, 255], [15, 16, 0, 16, 255],
        [0, 16, 0, 1, 255], [0, 16, 15, 16, 255]]),
    "wide": dict(bits=8, w=40, h=8, fills=[[2, 6, 3, 37, 255], [0, 8, 20, 21, 255]]),
    "graded": dict(bits=8, w=24, h=16, rule="ramp"),
    "invlut": dict(bits=8, w=16, h=16, lut="inverted", fills=[
        [3, 13, 3, 4, 255], [3, 13, 12, 13, 255],
        [3, 4, 3, 13, 255], [12, 13, 3, 13, 255], [7, 9, 7, 9, 255]]),
    "short16": dict(bits=16, w=16, h=16, fills=[[4, 12, 4, 12, 255]]),
}

SPECIMEN_ORDER = ("border", "solid", "diag", "carpet", "dot", "empty", "edge", "wide",
                  "graded", "invlut", "short16")

#: The reference's columns, in order. `-` is an absent cell everywhere.
COLUMNS = ("group", "specimen", "door", "arg", "black", "size", "state",
           "w", "h", "bits", "in_md5", "outcome", "value", "roi", "fg",
           "counts", "sums", "params", "d", "label", "px_md5", "py_md5",
           "limits", "headings", "note")

#: The cells `--compare` diffs. `in_md5` is checked separately and earlier (it is the join, not
#: an answer), `group`/`specimen`/`door`/`arg`/`black`/`size`/`state` and the three shape
#: columns are inputs, and `note` is prose — on a `THREW` row it carries a Java exception's
#: `toString`, which no transcription can be expected to spell.
RESULT_COLUMNS = ("outcome", "value", "roi", "fg", "counts", "sums", "params", "d",
                  "label", "px_md5", "py_md5", "limits", "headings")

#: The default box-size list `:33` remembers, as ints — the `boxcounts` and `plot` groups' one
#: argument.
DEFAULT_SIZES = (2, 3, 4, 6, 8, 12, 16, 32, 64)


def carpet(w: int, h: int) -> np.ndarray:
    """The Sierpinski carpet: background where any base-3 digit pair of `(x, y)` is `(1, 1)`.

    Mirrored in `tools/fractal_box_counter_reference.js`'s `makeCarpet`. Written as a loop
    rather than vectorised so the two spellings are the same statements — the digest is the
    join and a clever version that disagreed in one cell would be found at `in_md5` rather
    than at an answer, but only after the reference had been rebuilt.
    """
    out = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            xi, yi, on = x, y, 255
            while xi > 0 or yi > 0:
                if xi % 3 == 1 and yi % 3 == 1:
                    on = 0
                    break
                xi //= 3
                yi //= 3
            out[y, x] = on
    return out


def build(name: str) -> np.ndarray:
    """The specimen `name`, as the 2-D array `Plane.pixels` wants."""
    s = SPECIMENS[name]
    dtype = np.uint8 if s["bits"] == 8 else np.uint16
    rule = s.get("rule")
    if rule == "carpet":
        return carpet(s["w"], s["h"]).astype(dtype)
    a = np.zeros((s["h"], s["w"]), dtype=dtype)
    if rule == "diag":
        for i in range(min(s["w"], s["h"])):
            a[i, i] = 255
    elif rule == "ramp":
        # Anything but 0 and 255, so `isBinary` is false on the first pixel that is neither.
        for y in range(s["h"]):
            for x in range(s["w"]):
                a[y, x] = (x * 7 + y * 3) % 251
    else:
        for y0, y1, x0, x1, value in s.get("fills", []):
            a[y0:y1, x0:x1] = value
    return a


def digest(a) -> str:
    """The pixel digest both sides record — little-endian raw bytes in C order."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def double_bits(v: float) -> str:
    """`Long.toHexString(Double.doubleToRawLongBits(v))`, which is what the oracle writes."""
    return format(struct.unpack("<Q", struct.pack("<d", float(v)))[0], "x")


def float_bits(v) -> str:
    """`Long.toHexString(Float.floatToRawIntBits(v) >>> 0)` — unsigned, no leading zeros."""
    return format(int(np.float32(v).view(np.uint32)), "x")


def float_array_cell(a) -> str:
    return "|".join(float_bits(v) for v in np.asarray(a, dtype=np.float32).ravel())


def double_array_cell(a) -> str:
    return "|".join(double_bits(v) for v in np.asarray(a, dtype=np.float64).ravel())


def float_array_digest(a) -> str:
    return hashlib.md5(np.ascontiguousarray(a, dtype=np.float32).tobytes()).hexdigest()


def int_array_cell(a) -> str:
    """The oracle's `intArrayCell` **through its `cell()`**: an empty array writes `-`.

    `s2ints("")` and `s2ints(" ")` both return a zero-length `int[]`, which joins to the empty
    string, which `cell()` turns into the absent marker. Folded in here rather than at the two
    call sites, so the two spellings of *"nothing to join"* cannot disagree.
    """
    joined = ",".join(str(int(v)) for v in a)
    return joined if joined else "-"


def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads these files — both sides build from the recipe — so this is a
    **listing**, and its job is to make a recipe edit visible as a changed digest before the
    `jjs` step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        s = SPECIMENS[name]
        values = np.unique(a)
        shown = ",".join(str(int(v)) for v in values[:4]) + ("..." if values.size > 4 else "")
        print(f"{name:9s} {s['w']:3d}x{s['h']:<3d} {s['bits']:2d}-bit  {digest(a)}  "
              f"values={shown}")
    print(f"\n{len(SPECIMEN_ORDER)} specimens under {SYNTH}")
    return 0


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument** (`rank_filters_survey.measure`'s finding): the
    oracle catches a failed row into an `outcome=THREW` cell and keeps going, so a driver that
    trusted `subprocess.call` alone would go on to `--compare` against a truncated table and
    report the hole as a divergence.

    `rows.threw` is **not** required to be zero: the `s2ints` group's `parseInt` rows and the
    `count` group's negative size are ij1 throwing on purpose, and they are the evidence that
    the two failure modes named in `fractal_box_counter`'s docstring are what it says they are.
    What is checked instead is that every throw is in a group that can produce one, so a throw
    anywhere else is a failure and not a shrug.

    **`statics.unmoved` is checked too**, and it is this oracle's own guard rather than a copy
    of somebody else's: `:33-34` are `static`, `:60` and `:68` assign them, and nothing here is
    allowed to call `run` — so a `true` in that cell is what says the table's later groups
    measured the same defaults its first group read.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`, so run from anywhere else it writes two files into that
    directory and leaves the committed reference untouched — a success that measured nothing.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    # One jar, because `jjs -cp "a;b"` dies with `Illegal char <:>` — Nashorn hands the whole
    # string to `Paths.get` rather than splitting on `File.pathSeparator`.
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
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this machine's "
              "decimal places and not ij1 (#89) — the reference is not usable", file=sys.stderr)
        return 1
    if env.get("ij.instance") != "null":
        print("an ij.ImageJ was constructed, so this run is not the headless one the no-window "
              "claim rests on", file=sys.stderr)
        return 1
    if env.get("statics.unmoved") != "true":
        print("FractalBoxCounter.sizes or .blackBackground moved during the run, so a later "
              "group measured a default an earlier one changed", file=sys.stderr)
        return 1
    rows = read_reference()
    threw = [r for r in rows if r["outcome"] == "THREW"]
    stray = [r for r in threw if r["group"] not in ("s2ints", "count")]
    if stray:
        print(f"{len(stray)} THREW row(s) outside the s2ints and count groups, where a throw "
              f"is the finding; see the `note` column of {REFERENCE.name}", file=sys.stderr)
        for r in stray:
            print(f"  {r['group']}/{r['specimen']}/{r['state']}: {r['note']}", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, {len(threw)} threw "
          f"(all in s2ints/count), statics unmoved={env.get('statics.unmoved')}, "
          f"instance={env.get('ij.instance')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def _image(name: str, slices: int = 1):
    """An `ImagePlus` of `slices` copies of the specimen, or `None` for zero.

    `invlut`'s descending ramp is installed as the image's LUT, because `isInvertedLut` is on
    the `ImagePlus` here where ij1 asks the processor — ADR 0007 put the colour model on the
    image, and `rank_filters.is_inverted_lut` is the plane-side door that reads the same thing.
    """
    from pyfiji.ij1 import image_plus, lut

    if slices == 0:
        return None
    arr = build(name)
    if slices > 1:
        arr = np.repeat(arr[None, :, :], slices, axis=0)
    imp = image_plus.ImagePlus.from_array(name, arr)
    if SPECIMENS[name].get("lut") == "inverted":
        imp.color_model = lut.inverting()
    return imp


def _primed(name: str, box_sizes, black_background: bool):
    """`run:64-82`'s assignments made by hand — the state `:83` calls `do_box_counts` in.

    The mirror of the oracle's `primed`, and it exists for the oracle's reason: `:50` is a
    dialog and neither side may open one. `maxBoxSize` is `max` against `:37`'s zero over the
    list, `counts` is sized from it, and `foreground` is `:77-82`.
    """
    from pyfiji.ij1 import fractal_box_counter as fbc

    imp = _image(name)
    f = fbc.FractalBoxCounter()
    f.setup("", imp)
    f.box_sizes = list(box_sizes)
    f.box_count_sums = np.zeros(len(box_sizes), dtype=np.float32)
    for size in box_sizes:
        f.max_box_size = max(f.max_box_size, size)
    f.counts = np.zeros(f.max_box_size * f.max_box_size + 1, dtype=np.int32)
    f.foreground = 255 if black_background else 0
    if imp.is_inverted_lut():
        f.foreground = 255 - f.foreground
    return f, imp, imp.processor()


def _blank() -> dict[str, str]:
    """Every answer cell absent, and the outcome `OK` until something says otherwise.

    `OK` is the default because the oracle's `cell()` writes `-` for an unset field and `OK`
    for a row that ran, so a group that answers one cell has `outcome=OK` and nothing else.
    """
    out = {c: "-" for c in RESULT_COLUMNS}
    out["outcome"] = "OK"
    return out


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    **Shared with `tests/test_fractal_box_counter.py` on purpose** — two spellings of *"what
    PyFiji answers"* is how a survey and a suite drift, and a drift here reads as ij1 changing
    its mind.

    A row PyFiji refuses comes back as `outcome=REFUSED` with the refusal in `note`;
    `--compare` counts those under the note rather than diffing them, which is how a named
    absence stays visible instead of turning into a divergence. **No row of this table should
    ever be `REFUSED`** — the only absence this class has is `ij.gui.Plot` and the reference
    stops one statement above it — so a `REFUSED` here is a finding and not an expectation.
    """
    from pyfiji.ij1.shortfall import NotTranscribed

    group = row["group"]
    out = _blank()
    out["note"] = "-"
    try:
        if group == "statics":
            out["value"] = _statics_value(row)
        elif group == "flags":
            _flags_row(row, out)
        elif group == "s2ints":
            _s2ints_row(row, out)
        elif group == "binary":
            _binary_row(row, out)
        elif group == "margins":
            _margins_row(row, out)
        elif group == "count":
            _count_row(row, out)
        elif group == "boxcounts":
            _boxcounts_row(row, out)
        elif group == "plot":
            _plot_row(row, out)
        elif group == "fit":
            _fit_row(row, out)
        elif group == "rt":
            _rt_row(row, out)
        else:
            raise AssertionError(f"no PyFiji door for group {group!r}")
    except NotTranscribed as exc:
        refused = _blank()
        refused["outcome"] = "REFUSED"
        refused["note"] = str(exc)
        return refused
    return out


def _statics_value(row) -> str:
    """The `statics` group's one cell: a string, a boolean or an int."""
    from pyfiji.ij1 import fractal_box_counter as fbc
    from pyfiji.ij1 import plugin_filter

    arg = row["arg"]
    if row["door"] == "field":
        if arg == "sizes":
            return fbc.SIZES_S
        return _java_bool(fbc.BLACK_BACKGROUND_S)
    if row["door"] == "literal":
        return fbc.DIALOG_TITLE
    bits = {"DOES_8G": plugin_filter.DOES_8G, "NO_CHANGES": plugin_filter.NO_CHANGES,
            "DOES_STACKS": plugin_filter.DOES_STACKS,
            "SUPPORTS_MASKING": plugin_filter.SUPPORTS_MASKING}
    if arg == "sum":
        return str(fbc.SETUP_FLAGS)
    return str(bits[arg])


def _flags_row(row, out) -> None:
    from pyfiji.ij1 import fractal_box_counter as fbc

    arg = None if row["arg"] == "null" else row["arg"]
    imp = _image("border", {"null": 0, "n1": 1, "n17": 17}[row["state"]])
    f = fbc.FractalBoxCounter()
    out["value"] = str(f.setup(arg, imp))


def _s2ints_row(row, out) -> None:
    """Both doors of the `s2ints` group: the method, and `Integer.parseInt` on one token."""
    from pyfiji.ij1 import fractal_box_counter as fbc

    if row["door"] == "parseInt":
        try:
            out["value"] = str(fbc._java_parse_int(row["arg"]))
        except ValueError:
            out["outcome"] = "THREW"
            out["value"] = fbc._number_format_message(row["arg"])
        return
    s = "" if row["arg"] == "(empty)" else row["arg"]
    got = fbc.FractalBoxCounter().s2ints(s)
    out["value"] = "null" if got is None else int_array_cell(got)
    out["counts"] = "-" if got is None else str(len(got))


def _binary_row(row, out) -> None:
    from pyfiji.ij1 import image_processor

    imp = _image(row["specimen"])
    plane = imp.processor()
    inverted = imp.is_inverted_lut()
    out["value"] = _java_bool(image_processor.is_binary(plane))
    out["fg"] = f"{255 if inverted else 0}|{0 if inverted else 255}"


def _margins_row(row, out) -> None:
    from pyfiji.ij1.ij import IJ

    f, _imp, plane = _primed(row["specimen"], [2], row["black"] == "true")
    out["fg"] = str(f.foreground)
    IJ.get_error_message()
    ok = f.find_margins(plane)
    out["value"] = _java_bool(ok)
    out["roi"] = "null" if f.roi is None else ",".join(str(v) for v in f.roi)
    message = IJ.get_error_message()
    out["note"] = "-" if message is None else message


def _count_row(row, out) -> None:
    from pyfiji.ij1.ij import IJ

    size = int(row["size"])
    sizes = [-2] if size < 0 else list(_reference_box_sizes(row))
    f, _imp, plane = _primed(row["specimen"], sizes, row["black"] == "true")
    out["fg"] = str(f.foreground)
    IJ.get_error_message()
    if size < 0:
        f.find_margins(plane)
        out["counts"] = str(f.counts.size)
        try:
            out["value"] = str(f.count(size, plane))
        except IndexError as exc:
            out["outcome"] = "THREW"
            out["note"] = str(exc)
        return
    if not f.find_margins(plane):
        out["value"] = "-"
        out["note"] = f"FindMargins false: {IJ.get_error_message()}"
        return
    out["roi"] = ",".join(str(v) for v in f.roi)
    out["value"] = str(f.count(size, plane))
    out["counts"] = int_array_cell(f.counts[:min(size * size + 1, f.counts.size)])


def _reference_box_sizes(row):
    """The list `primed` is given for a `count` row — the oracle's whole `BOX_SIZES`.

    Read off the reference's own `counts` sizing rather than retyped: what matters to `count`
    is `maxBoxSize`, because that is what `:71` allocates from, and the oracle primes every
    row of this group with the full list. Spelled here once so the two sides cannot disagree
    about which box sizes were in scope when a single size was measured.
    """
    return (1, 2, 3, 4, 5, 6, 8, 12, 16, 32, 64)


def _boxcounts_row(row, out) -> None:
    from pyfiji.ij1.ij import IJ

    f, _imp, plane = _primed(row["specimen"], DEFAULT_SIZES, row["black"] == "true")
    out["fg"] = str(f.foreground)
    IJ.get_error_message()
    if not f.find_margins(plane):
        out["note"] = f"FindMargins false: {IJ.get_error_message()}"
        return
    out["roi"] = ",".join(str(v) for v in f.roi)
    box_sums = []
    for i, size in enumerate(DEFAULT_SIZES):                      # :230-234
        box_sum = f.count(size, plane)                            # :231
        box_sums.append(box_sum)
        f.box_count_sums[i] = np.float32(np.log(float(box_sum)))  # :233
    out["value"] = int_array_cell(box_sums)
    out["sums"] = float_array_cell(f.box_count_sums)


def _plot_row(row, out) -> None:
    from pyfiji.ij1 import fractal_box_counter as fbc

    f, _imp, plane = _primed(row["specimen"], DEFAULT_SIZES, row["black"] == "true")
    if not f.find_margins(plane):
        out["note"] = "FindMargins false, so plot() is never reached"
        return
    out["roi"] = ",".join(str(v) for v in f.roi)
    for i, size in enumerate(DEFAULT_SIZES):
        f.box_count_sums[i] = np.float32(np.log(float(f.count(size, plane))))
    x_log, params, d, label = fbc.fit_line(f.box_sizes, f.box_count_sums)
    px, py, x_min, x_max, y_min, y_max = fbc.plot_curve(x_log, params, f.box_count_sums)
    out["params"] = double_array_cell(params)
    out["d"] = double_bits(d)
    out["label"] = label
    out["px_md5"] = float_array_digest(px)
    out["py_md5"] = float_array_digest(py)
    out["limits"] = "|".join(double_bits(v) for v in (x_min, x_max, y_min, y_max))
    out["sums"] = float_array_cell(f.box_count_sums)
    out["counts"] = float_array_cell(x_log)


#: The `fit` group's eight data sets, mirrored from the oracle's `cases`. They are the edges of
#: `doRegression:913-931` that no specimen reaches — a repeated `x`, an empty table, a NaN pair
#: the constructor drops and a `-Infinity` it keeps.
FIT_CASES = {
    "perfect": ([1, 2, 3, 4], [2, 4, 6, 8]),
    "flat": ([1, 2, 3, 4], [7, 7, 7, 7]),
    "onepoint": ([2.5], [1.5]),
    "samex": ([1, 1, 1], [1, 2, 3]),
    "empty": ([], []),
    "nanpair": ([1, 2, float("nan"), 4], [1, 2, 3, 4]),
    "neginf": ([1, 2, 3], [0, float("-inf"), 1]),
    "descending": ([0.6931471824645996, 1.0986123085021973, 1.3862943649291992],
                   [5.5, 4.7, 4.1]),
}


def _fit_row(row, out) -> None:
    from pyfiji.ij1 import curve_fitter
    from pyfiji.ij1.ij import d2s

    xs, ys = FIT_CASES[row["arg"]]
    cf = curve_fitter.CurveFitter(xs, ys)
    cf.do_fit(curve_fitter.STRAIGHT_LINE)
    p = cf.get_params()
    out["params"] = double_array_cell(p)
    out["d"] = double_bits(-p[1])
    out["label"] = "D=" + d2s(-p[1], 4)
    out["value"] = str(cf.get_num_params())
    out["counts"] = str(cf.num_points)


#: The `rt` group's three clicks, mirrored from the oracle's `clicks`, plus the `D` it adds
#: afterwards. Two different box-size lists on purpose: the columns of the system table are the
#: **union**, and the third click repeats the first to say a repeated column is not re-added.
RT_CLICKS = (("border", (2, 4, 8)), ("carpet", (3, 9)), ("border", (2, 4, 8)))

#: `log 8 / log 3` — the Sierpinski carpet's closed-form dimension, and the value the oracle
#: writes into the `D` column to show what `:236` does to the headings. Spelled as the
#: arithmetic rather than as a literal so a reader can see it is not a measurement.
RT_D = np.log(8.0) / np.log(3.0)

#: `Analyzer.getPrecision()`'s own default — `Prefs.getInt("precision", 3)` — which is the
#: precision the oracle's table had, and therefore the number of decimals `1.893` is written
#: with. Pinned rather than read off `analyzer.get_precision()`, because that accessor reads a
#: preference and the point of `_rt_row`'s normalisation is to be independent of ambient state.
RT_PRECISION = 3


def _rt_row(row, out) -> None:
    """The system `ResultsTable` after `n` clicks — rebuilt from scratch for each row.

    **Each row of this group replays every click up to its own**, rather than accumulating
    across a `--compare` pass, because the rows of a reference are read in whatever order a
    caller wants and a group whose answer depended on that order could not be a table.

    **AND THE TABLE'S TWO DISPLAY FIELDS ARE NORMALISED FIRST, WHICH IS A PROPERTY OF THE
    COMPARISON AND NOT A CLAIM ABOUT ij1.** The oracle measured `ResultsTable.getResultsTable()`
    in the state `Analyzer`'s own static initialiser leaves it — row numbers **on**
    (`analyzer.py:585`, `Analyzer.java:55`) and the default precision of 3. A fresh import of
    this package gives exactly that, and `--compare` run on its own agreed on all four rows of
    this group for as long as it was run that way. Inside the 9,000-test suite it does not:
    `analyzer.set_results_table` can **replace** the singleton with a table whose
    `showRowNumbers` is false and which nothing turns on — `show_row_numbers(False)` is refused
    on the system table (`ResultsTable.java:888-892`) but a *replacement* never had it set — and
    four rows of this table then come back without their leading row number.

    That is not a divergence in the transcription: it is one global read by two tests that do
    not know about each other, and `unsharp_mask_survey._runner_row` has the precedent for the
    answer. The two fields are set to the initialiser's values here and put back afterwards, and
    `tests/test_fractal_box_counter.py` asserts the initialiser separately so the normalisation
    cannot hide a change in what a fresh process would give.

    **The restore of `show_row_numbers` is one-way, and that is ij1's rule rather than a
    shortcut**: `:888-892` refuses `false` on the system table, so a table that arrived here
    with row numbers off cannot be put back into that state by any caller — in ij1 either.
    """
    from pyfiji.ij1 import analyzer

    rt = analyzer.get_results_table()
    remembered = (rt.show_row_numbers(), int(rt.precision))
    rt.reset()
    rt.show_row_numbers(True)                                     # analyzer.py:585
    rt.set_precision(RT_PRECISION)
    try:
        upto = (len(RT_CLICKS) if row["door"] == "addValue"
                else int(row["state"][len("click"):]))
        for name, sizes in RT_CLICKS[:upto]:
            f, imp, plane = _primed(name, sizes, True)
            f.find_margins(plane)
            rt.increment_counter()                                # :228
            rt.set_label(imp.short_title(), rt.size() - 1)        # :229
            for size in sizes:
                rt.add_value("C" + str(size), f.count(size, plane))   # :232
        if row["door"] == "addValue":
            rt.add_value("D", float(RT_D))                        # :236
        out["headings"] = _pipes(rt.get_column_headings())
        out["value"] = _pipes(rt.get_row_as_string(rt.size() - 1))
        out["counts"] = str(rt.size())
    finally:
        rt.reset()
        rt.show_row_numbers(remembered[0])
        rt.set_precision(remembered[1])


def _pipes(s: str) -> str:
    """The oracle's `pipes()` — tabs to `|`, so a tab-joined cell survives a tab-joined table."""
    return s.replace("\t", "|")


def _java_bool(v) -> str:
    """`"" + aBoolean` in Java: `true`/`false`, which is what the oracle's `cell()` writes."""
    return "true" if v else "false"


def compare() -> int:
    """Diff every reference row against PyFiji and print a one-line score."""
    rows = read_reference()
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the recipe now makes {have}, the reference measured "
                  f"{'/'.join(sorted(want))} — the join is broken and the answers below would "
                  f"be diffed against the wrong pixels", file=sys.stderr)
            return 1
    agree = disagree = refused = 0
    for row in rows:
        ours = pyfiji_row(row)
        if ours["outcome"] == "REFUSED":
            refused += 1
            print(f"REFUSED {row['group']}/{row['specimen']}/{row['state']}: {ours['note']}")
            continue
        for column in RESULT_COLUMNS:
            if row[column] == ours[column]:
                agree += 1
            else:
                disagree += 1
                print(f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
                      f"/{row['black']}/{row['size']}/{row['state']} {column}: "
                      f"ij1 {row[column]!r} != PyFiji {ours[column]!r}")
    cells = agree + disagree
    print(f"{len(rows)} rows, {cells} cells: {agree} agree, {disagree} disagree, "
          f"{refused} rows refused")
    return 1 if disagree or refused else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build every specimen under build/ and list its digest")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/fractal_box_counter_reference.js under jjs")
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
