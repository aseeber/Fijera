"""Compare PyFiji's `Analyze ▸ Tools ▸ Analyze Line Graph` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/line_graph_survey.py --write-synth
    .venv/Scripts/python.exe tools/line_graph_survey.py --measure
    .venv/Scripts/python.exe tools/line_graph_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/line-graph-rows.md`
([#429](https://github.com/aseeber/PyFiji/issues/429)).

TWO ROW SHAPES, AND NOTHING IS GATED
====================================

    `*`    one summary row per specimen — the outcome, the number of curves the tracer
           separated, and the plot's title and two axis labels (`:162-164`).
    `x`, `yN`
           one row per array `:177` was handed, in the order it was handed them. `x` is the
           shared, truncated x array and `yN` is a curve, labelled by ij1 so that `y1` has
           the most points.

**Every cell is an agreement and none is excused**, which is the opposite of
`avi_writer_survey` and of `z_axis_profiler_survey`: this row's only absence is
`ij.gui.Plot`, and `line_graph_analyzer.plot_data` returns everything below it. A gated cell
is a cell nobody grades, and there is nothing here to gate.

WHY THE VALUES ARE HEX AND NOT DECIMAL
======================================

`Float.toString` and `numpy.float32.__repr__` are two shortest-representation algorithms
over the same 32 bits. They agree on these specimens and there is no reason to bet a
reference on that: `first`, `last` are `Float.floatToIntBits` in eight hex digits, and `md5`
is over every element as big-endian four-byte floats, so a disagreement is about the curve
and never about the printing.

THE PREFERENCES ARE NOT LOADED ON EITHER SIDE
=============================================

#89, and it is not hygiene here: `:173` is `cal.getY(y, height)`, whose `invertY` arm reads
`Analyzer.getMeasurements()&INVERT_Y` out of `IJ_Prefs.txt`. The oracle records
`analyzer.measurements`; this side calls `prefs.reset()` and does not load.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import math
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "line-graph-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "line-graph-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "line-graph-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "line_graph_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 24: np.uint32, 32: np.float32}

#: The oracle's `SPECIMENS`, key for key — a dict where the oracle has an array of objects
#: with a `name` field, which is `avi_writer_survey.SPECIMENS`' arrangement and is here for
#: `tools/join_keys.py`'s reason: `{s["name"]: s for s in SPECIMENS}` is a key-join, and a
#: table that arrives keyed has no join to declare. Insertion order is the oracle's order.
#: `strokes` are `[x0, y0, x1, y1, thick, value]`.
SPECIMENS: dict[str, dict] = {
    "single": {"bits": 8, "w": 40, "h": 30, "bg": 255, "lut": None, "thr": None,
               "roi": None, "cal": None,
               "strokes": [[0, 3, 39, 22, 2, 0]]},
    "cross": {"bits": 8, "w": 60, "h": 40, "bg": 255, "lut": None, "thr": None,
              "roi": None, "cal": None,
              "strokes": [[0, 5, 59, 34, 2, 0], [0, 34, 59, 5, 2, 0]]},
    "parallel": {"bits": 8, "w": 60, "h": 40, "bg": 255, "lut": None, "thr": None,
                 "roi": None, "cal": None,
                 "strokes": [[0, 5, 59, 20, 2, 0], [0, 18, 59, 33, 2, 0]]},
    "dashed": {"bits": 8, "w": 50, "h": 30, "bg": 255, "lut": None, "thr": None,
               "roi": None, "cal": None,
               "strokes": [[0, 4, 4, 6, 2, 0], [8, 8, 12, 10, 2, 0], [16, 12, 20, 14, 2, 0],
                           [24, 16, 28, 18, 2, 0], [32, 20, 36, 22, 2, 0],
                           [40, 24, 44, 26, 2, 0]]},
    "bigap": {"bits": 8, "w": 50, "h": 30, "bg": 255, "lut": None, "thr": None,
              "roi": None, "cal": None,
              "strokes": [[0, 4, 17, 12, 2, 0], [32, 20, 49, 27, 2, 0]]},
    "jump": {"bits": 8, "w": 50, "h": 30, "bg": 255, "lut": None, "thr": None,
             "roi": None, "cal": None,
             "strokes": [[0, 5, 24, 9, 2, 0], [25, 26, 49, 29, 2, 0]]},
    "hop": {"bits": 8, "w": 50, "h": 30, "bg": 255, "lut": None, "thr": None,
            "roi": None, "cal": None,
            "strokes": [[0, 6, 24, 6, 2, 0], [25, 14, 49, 14, 2, 0]]},
    "band": {"bits": 8, "w": 40, "h": 30, "bg": 255, "lut": None, "thr": None,
             "roi": None, "cal": None,
             "strokes": [[0, 4, 39, 16, 7, 0]]},
    "edge": {"bits": 8, "w": 40, "h": 30, "bg": 255, "lut": None, "thr": None,
             "roi": None, "cal": None,
             "strokes": [[0, 10, 39, 34, 2, 0]]},
    "noise": {"bits": 8, "w": 50, "h": 30, "bg": 255, "lut": None, "thr": None,
              "roi": None, "cal": None,
              "strokes": [[0, 6, 49, 20, 2, 0], [7, 25, 7, 25, 1, 0], [19, 2, 19, 2, 1, 0],
                          [31, 27, 31, 27, 1, 0], [43, 3, 43, 3, 1, 0]]},
    "empty": {"bits": 8, "w": 30, "h": 20, "bg": 255, "lut": None, "thr": None,
              "roi": None, "cal": None,
              "strokes": []},
    "short16": {"bits": 16, "w": 50, "h": 30, "bg": 4000, "lut": None, "thr": None,
                "roi": None, "cal": None,
                "strokes": [[0, 4, 49, 25, 2, 100]]},
    "float32": {"bits": 32, "w": 50, "h": 30, "bg": 12.5, "lut": None, "thr": None,
                "roi": None, "cal": None,
                "strokes": [[0, 6, 49, 22, 2, -3.25]]},
    "rgb": {"bits": 24, "w": 50, "h": 30, "bg": 16777215, "lut": None, "thr": None,
            "roi": None, "cal": None,
            "strokes": [[0, 5, 49, 24, 2, 1056816]]},
    "invlut": {"bits": 8, "w": 40, "h": 30, "bg": 0, "lut": "invert", "thr": None,
               "roi": None, "cal": None,
               "strokes": [[0, 4, 39, 23, 2, 255]]},
    "thresh": {"bits": 8, "w": 50, "h": 30, "bg": 255, "lut": None,
               "thr": [100, 200], "roi": None, "cal": None,
               "strokes": [[0, 4, 49, 12, 2, 40], [0, 26, 49, 18, 2, 150]]},
    "roi": {"bits": 8, "w": 60, "h": 40, "bg": 255, "lut": None, "thr": None,
            "roi": [10, 5, 30, 25], "cal": None,
            "strokes": [[0, 8, 59, 30, 2, 0], [0, 30, 59, 8, 2, 0]]},
    "cal": {"bits": 8, "w": 60, "h": 40, "bg": 255, "lut": None, "thr": None,
            "roi": None, "cal": [0.25, 0.5, "micron"],
            "strokes": [[0, 6, 59, 31, 2, 0]]},
    "caldense": {"bits": 8, "w": 60, "h": 40, "bg": 255, "lut": None, "thr": None,
                 "roi": None, "cal": [0.1, 0.3, "mm"],
                 "strokes": [[0, 6, 59, 31, 2, 0]]},
    "calfun": {"bits": 8, "w": 50, "h": 30, "bg": 255, "lut": None, "thr": None,
               "roi": None, "cal": [1.0, 1.0, "pixel", "fn", 10.0, 2.0, "counts"],
               "strokes": [[0, 5, 49, 23, 2, 30]]},
}

#: The columns `--compare` grades, per row shape.
SUMMARY_ANSWERS = ("outcome", "ncurves", "title", "xlabel", "ylabel")
SERIES_ANSWERS = ("n", "nans", "first", "last", "md5")

MISSING = "<absent>"


def build(spec: dict) -> np.ndarray:
    """One specimen as a 2-D array — the oracle's `processorFor`, statement for statement.

    The strokes are painted column by column with `floor(t + 0.5)` rather than through a
    line-drawing routine, so the two sides have to agree about integer arithmetic and about
    nothing else. `tools/avi_writer_survey.build` is the precedent for mirroring the oracle's
    construction instead of sharing a file.
    """
    arr = np.full((spec["h"], spec["w"]), spec["bg"], dtype=DTYPE[spec["bits"]])
    for x0, y0, x1, y1, thick, value in spec["strokes"]:
        for x in range(x0, x1 + 1):
            t = 0.0 if x1 == x0 else (x - x0) / (x1 - x0)
            y = math.floor(y0 + t * (y1 - y0) + 0.5)
            for k in range(thick):
                if 0 <= y + k < spec["h"]:
                    arr[y + k, x] = value
    return arr


def digest(arr: np.ndarray) -> str:
    """Every pixel as one digest — **big-endian** raw bytes in C order, Java's own order."""
    a = np.ascontiguousarray(arr)
    if a.dtype == np.uint8:
        return hashlib.md5(a.tobytes()).hexdigest()
    if a.dtype == np.uint32:
        return hashlib.md5(a.astype(">u4").tobytes()).hexdigest()
    return hashlib.md5(a.astype(a.dtype.newbyteorder(">")).tobytes()).hexdigest()


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files — both sides build from the rule — so this is a
    **listing**, and its job is to make a rule edit visible as a changed digest before the
    jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name, spec in SPECIMENS.items():
        a = build(spec)
        np.save(SYNTH / f"{name}.npy", a)
        knobs = ",".join(k for k in ("lut", "thr", "roi", "cal") if spec[k] is not None)
        print(f"{name:9s} {spec['w']:2d}x{spec['h']:<2d} {spec['bits']:2d}-bit  "
              f"{len(spec['strokes'])} stroke(s)  {knobs or '-':14s} {digest(a)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


# --------------------------------------------------------------------- the oracle
def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument**: the oracle catches a failed case into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would go
    on to `--compare` against a table with a hole in it and report the hole as agreement.
    `rows.threw` is the tell, and so is `frames.up` — a non-zero there means `Plot.show()`
    took its window arm and something was put on the screen.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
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
    if env.get("rows.threw") != "0":
        print(f"the oracle recorded {env.get('rows.threw')} THREW rows; see the `note` "
              f"column of {REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("frames.up") != "0" or env.get("windows.open") != "0":
        print(f"the oracle left {env.get('frames.up')} AWT frame(s) and "
              f"{env.get('windows.open')} ij1 window(s) up — Plot.show() did not take its "
              f"no-window arm", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so Analyzer.getMeasurements "
              "answered the team's Set Measurements dialog and not ij1's default (#89) — "
              "the reference is not usable", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, {env.get('rows.none')} with no "
          f"plot, {env.get('series')} series, measurements={env.get('analyzer.measurements')}, "
          f"headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _reset() -> None:
    """Every singleton a drive touches, back to where it started.

    **`prefs.reset()` and no `load`**, which is where #89's rule reaches *this* side:
    `prefs.load(None)` runs ij1's own search and finds the install's real `IJ_Prefs.txt`.
    `WindowManager.reset()` matters for a second reason here — `:164` asks it for a unique
    name, so a leftover window would rename every plot after it.
    """
    on_path()
    from pyfiji.ij1 import macro, prefs
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()


def image(name: str, spec: dict):
    """The specimen as an `ImagePlus`, thresholded, calibrated and selected."""
    on_path()
    from pyfiji.ij1 import calibration as cal_module
    from pyfiji.ij1 import image_processor, roi as roi_module
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.image_processor import NO_LUT_UPDATE

    imp = ImagePlus.from_array(name, build(spec))
    if spec["lut"] == "invert":
        imp.luts[0] = image_processor.invert_lut(imp.luts[0])
        imp.color_model = imp.luts[0]
    if spec["thr"] is not None:
        imp.set_threshold(spec["thr"][0], spec["thr"][1], NO_LUT_UPDATE)
    if spec["cal"] is not None:
        cal = imp.calibration
        cal.pixel_width = spec["cal"][0]
        cal.pixel_height = spec["cal"][1]
        cal.set_unit(spec["cal"][2])
        if len(spec["cal"]) > 3:
            cal.set_function(cal_module.STRAIGHT_LINE,
                             [spec["cal"][4], spec["cal"][5]], spec["cal"][6])
        imp.set_calibration(cal)
    if spec["roi"] is not None:
        x, y, w, h = spec["roi"]
        imp.roi = roi_module.Roi(x, y, w, h)
    return imp


def answers(name: str, spec: dict) -> dict[str, dict[str, str]]:
    """PyFiji's whole answer for one specimen, keyed the way the reference's rows are.

    `{"*": {...}, "x": {...}, "y1": {...}}`, with the same column names — so `--compare` is a
    lookup and not a second transcription of the row shapes.
    """
    on_path()
    from pyfiji.ij1 import line_graph_analyzer as lga

    _reset()
    data = lga.plot_data(image(name, spec))
    if data is None:
        return {"*": {"outcome": "NONE", "ncurves": "0",
                      "title": "-", "xlabel": "-", "ylabel": "-"}}
    out = {"*": {"outcome": "OK", "ncurves": str(len(data.curves)),
                 "title": data.title, "xlabel": data.x_label, "ylabel": data.y_label}}
    out["x"] = series(data.x_values)
    for label, values in data.curves:
        out[label] = series(values)
    return out


def series(values) -> dict[str, str]:
    """One array as the five cells the reference records for it."""
    arr = np.asarray(values, dtype=np.float32)
    return {"n": str(len(arr)),
            "nans": str(int(np.isnan(arr).sum())),
            "first": bits(arr[0]) if len(arr) else "-",
            "last": bits(arr[-1]) if len(arr) else "-",
            "md5": hashlib.md5(arr.astype(">f4").tobytes()).hexdigest()}


def bits(value) -> str:
    """`Float.floatToIntBits`, eight hex digits — NaN collapses to `7fc00000` on both sides."""
    v = np.float32(value)
    if np.isnan(v):
        return "7fc00000"
    return f"{int(np.float32(v).view(np.uint32)):08x}"


def grade(reference=None):
    """`(cells, diffs, per_column, extra)` — the comparison, without printing any of it.

    Split out of `compare` so `tests/test_line_graph_analyzer.py`'s mutation pass can read
    the number of cells a one-decision change moves **off the shipped derivation** rather
    than off a scratch script. #195's rule, and #338's restatement of it.
    """
    reference = read_reference() if reference is None else reference
    computed: dict[str, dict[str, dict[str, str]]] = {}
    cells = agree = 0
    diffs: list[str] = []
    per_column: dict[str, int] = {}
    for row in reference:
        name = row["case"]
        if name not in computed:
            computed[name] = answers(name, SPECIMENS[name])
        mine = computed[name].get(row["series"])
        columns = SUMMARY_ANSWERS if row["series"] == "*" else SERIES_ANSWERS
        for column in columns:
            cells += 1
            want = row[column]
            got = MISSING if mine is None else mine.get(column, MISSING)
            if row["series"] == "*" and want == "-" and got == "-":
                agree += 1
                continue
            if got == want:
                agree += 1
            else:
                per_column[column] = per_column.get(column, 0) + 1
                diffs.append(f"{name:9s} {row['series']:3s} {column:8s} "
                             f"ij1={want!r} pyfiji={got!r}")
    extra = []
    for name, mine in computed.items():
        recorded = {r["series"] for r in reference if r["case"] == name}
        for key in mine:
            if key not in recorded:
                extra.append(f"{name}: PyFiji produced a series ij1 did not: {key}")
    return cells, diffs, per_column, extra


def compare() -> int:
    """Diff PyFiji against the recorded reference, cell by cell."""
    reference = read_reference()
    mirrored = mirror_check()
    cells, diffs, per_column, extra = grade(reference)
    agree = cells - len(diffs)
    print(f"{len(SPECIMENS)} specimens, {len(SPECIMENS) - len(mirrored)} built the same "
          f"pixels on both sides")
    for line in mirrored:
        print("  " + line)
    print(f"{cells} cells over {len(reference)} rows: {agree} agree, {cells - agree} differ")
    if per_column:
        print("  by column: " + ", ".join(f"{k}={v}" for k, v in sorted(per_column.items())))
    for line in diffs[:20]:
        print("  " + line)
    if len(diffs) > 20:
        print(f"  ... and {len(diffs) - 20} more")
    for line in extra:
        print("  " + line)
    return 1 if diffs or extra or mirrored else 0


def mirror_check() -> list[str]:
    """The specimens the two sides did **not** build identically, as lines.

    `build` here and `processorFor` there are two spellings of one drawing rule, and a
    reference that graded only the tracer would report a stroke landing one row down as a
    disagreement about curve tracing. The oracle digests each processor's own pixel array
    into `pixels.<name>`; this digests the numpy array the same way, and the pair is the
    only assertion in this tool that is about the *instrument* rather than about the row.
    """
    env = read_env()
    bad = []
    for name, spec in SPECIMENS.items():
        want = env.get(f"pixels.{name}", MISSING)
        got = digest(build(spec))
        if want != got:
            bad.append(f"{name}: ij1 built {want}, this side built {got}")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/line-graph-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/line_graph_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, cell by cell")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
