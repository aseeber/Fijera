"""Compare PyFiji's `Image ▸ Stacks ▸ Tools  ▸ Combine...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/stack_combiner_survey.py --write-synth
    .venv/Scripts/python.exe tools/stack_combiner_survey.py --measure
    .venv/Scripts/python.exe tools/stack_combiner_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `projector_survey` and
`slicer_survey` gave the pair: an unattended session cannot type a `jjs` command line, and the
same measurement behind a tool's flag can. Findings in
`docs/wayfinder/stack-combiner-rows.md` ([#387](https://github.com/aseeber/PyFiji/issues/387)).

ONE ROW PER CALL, NOT ONE ROW PER CELL
======================================
`projector_survey`'s reference is long-form — `group`/`field`/`value` — because a 3D Project
click writes ten statics and an image. A combine writes one stack and empties two, so the
table is `image_calculator_reference.js`' shape instead: one row per call, thirteen answer
columns, and `--compare` diffs them column by column.

WHAT THE BACKGROUND COLUMN IS FOR
=================================
`combineHorizontally:87-88` and `combineVertically:122-123` fill the unused area with
`Toolbar.getBackgroundColor()`, whose bare-JVM value is **black** (`Toolbar.java:103`,
`Prefs.getColor(Prefs.BCOLOR, Color.black)`). On a grey ramp black is index 0 and
`ip.createProcessor` has already written zeros, so on the default the fill cannot be told
from its own absence. Every pair is swept twice — the JVM's black and a planted white — and
that is what makes `:86`'s guard readable.

The plant is `toolbar.BACKGROUND_COLOR` here and the private static field there; neither side
goes through the setter, because ij1's `Toolbar.setBackgroundColor` also repaints a tool and
updates the colour picker (`Toolbar.java:964-968`).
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
SYNTH = REPO / "build" / "stack-combiner-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "stack-combiner-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "stack-combiner-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "stack_combiner_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 24: np.uint32, 32: np.float32}

#: The oracle's `SPECIMENS`, `[bits, w, h, depth, invertedLut]`.
SPECIMENS: dict[str, list] = {
    "a8": [8, 5, 4, 3, False],
    "b8": [8, 5, 4, 3, False],
    "t8": [8, 5, 2, 3, False],
    "one8": [8, 5, 4, 1, False],
    "n8": [8, 3, 4, 3, False],
    "d8": [8, 5, 4, 5, False],
    "inv8": [8, 5, 4, 3, True],
    "mt8": [8, 5, 4, 0, False],
    "a16": [16, 5, 4, 3, False],
    "t16": [16, 5, 2, 3, False],
    "o16": [16, 5, 4, 1, False],
    "f32": [32, 5, 4, 3, False],
    "t32": [32, 5, 2, 3, False],
    "rgb": [24, 5, 4, 3, False],
    "trgb": [24, 5, 2, 3, False],
}
SPECIMEN_ORDER = ("a8", "b8", "t8", "one8", "n8", "d8", "inv8", "mt8",
                  "a16", "t16", "o16", "f32", "t32", "rgb", "trgb")

MISSING = "<absent>"

#: The answer columns `--compare` diffs. `in1`/`in2` are the join and are checked first and
#: separately; `case`, `stack1`, `stack2`, `direction` and `background` are the key.
ANSWERS = ("outcome", "w", "h", "slices", "bits", "cm", "dmin", "dmax",
           "md5", "probes", "labels", "after1", "after2")


def value_at(name: str, s: int, x: int, y: int):
    """One pixel of one slice — the oracle's `valueAt`, character for character."""
    if name == "a8":
        return (s * 7 + x * 3 + y) % 256
    if name == "b8":
        return (s * 11 + x * 5 + y * 2) % 256
    if name == "t8":
        return (s * 13 + x * 2 + y * 9) % 256
    if name == "one8":
        return (x * 7 + y * 3) % 256
    if name == "n8":
        return (s * 3 + x * 17 + y * 4) % 256
    if name == "d8":
        return (s * 5 + x * 6 + y * 8) % 256
    if name == "inv8":
        return (s * 19 + x * 4 + y * 6) % 256
    if name == "a16":
        return ((x * 313 + y * 37) % (s * 400 + 100)) + s * 50
    if name == "t16":
        return ((x * 211 + y * 53) % (s * 300 + 80)) + s * 40
    if name == "o16":
        return ((x * 97 + y * 23) % 5000) + 700
    if name == "f32":
        return (s * 2.5) + (x * 0.25) + (y * 1.5)
    if name == "t32":
        return (s * 1.5) - (x * 0.75) + (y * 2.25)
    if name == "rgb":
        return (((s * 40 + x * 9) % 256) * 65536
                + ((s * 17 + y * 11) % 256) * 256
                + ((s * 5 + x * 3 + y * 7) % 256))
    return (((s * 30 + x * 13) % 256) * 65536                        # trgb
            + ((s * 21 + y * 7) % 256) * 256
            + ((s * 9 + x * 5 + y * 3) % 256))


def build(name: str) -> np.ndarray:
    """One specimen as a `(depth, height, width)` array in the oracle's own fill order.

    **The 24-bit arm ORs in `0xff000000`**, which is the oracle's `processorFor` and is not
    cosmetic: `ColorProcessor`'s pixels are packed `int`s with the alpha byte set, PyFiji
    stores the same `uint32`, and a specimen built without it digests differently on the two
    sides — which is what the join check below reports and what it caught here first.
    """
    bits, w, h, depth, _inv = SPECIMENS[name]
    out = np.empty((depth, h, w), dtype=DTYPE[bits])
    for s in range(1, depth + 1):
        for y in range(h):
            for x in range(w):
                value = value_at(name, s, x, y)
                out[s - 1, y, x] = (value | 0xFF000000) if bits == 24 else value
    return out


def inverting_palette() -> np.ndarray:
    """The oracle's `invertingLut()` — a descending grey ramp, which is what makes
    `getBestIndex(white)` answer **0** and `getBestIndex(black)` answer 255."""
    ramp = np.arange(255, -1, -1, dtype=np.uint8)
    return np.stack([ramp, ramp, ramp], axis=1)


# --------------------------------------------------------------------- digests and probes
def plane_digest(pixels: np.ndarray) -> str:
    """One plane's little-endian C-order bytes, RGB packed as int32 — the oracle's
    `planeDigest`, and `image_calculator_reference.js`' arrangement before it."""
    a = np.ascontiguousarray(pixels)
    if a.dtype == np.uint32:                                         # a ColorProcessor
        return hashlib.md5(a.astype("<u4").tobytes()).hexdigest()
    if a.dtype == np.uint8:
        return hashlib.md5(a.tobytes()).hexdigest()
    return hashlib.md5(a.astype(a.dtype.newbyteorder("<")).tobytes()).hexdigest()


def stack_digest(stack) -> str:
    """Every slice's digest, concatenated as text and digested again — the oracle's
    `stackDigest`, which hashes the **hex string** and not the bytes."""
    n = stack.size()
    if n == 0:
        return "-"
    parts = "".join(plane_digest(stack.get_pixels(s)) for s in range(1, n + 1))
    return hashlib.md5(parts.encode("utf-8")).hexdigest()


def _grey_ramp() -> np.ndarray:
    """`ImageProcessor.makeDefaultColorModel()` — the 256-entry grey ramp ij1 materialises the
    first time anything asks a processor with no colour model for one.

    It is here because **ij1 answers a palette where PyFiji answers `None`**: `ImageStack`'s
    `cm` is written from `ip.getColorModel()` (`ImageStack.java:116`), and that method's first
    line is `if (cm==null) makeDefaultColorModel()`. So a plain 8-bit combine leaves a real
    `IndexColorModel` on the result stack and PyFiji leaves `Stack.palette` at `None` — two
    spellings of the default ramp, which `cm_of` reconciles rather than reporting as a
    difference.
    """
    ramp = np.arange(256, dtype=np.uint8)
    return np.stack([ramp, ramp, ramp], axis=1)


def cm_of(stack) -> str:
    """The `cm` column: the oracle's `colorModelOf`, over PyFiji's `Stack.palette`.

    `ColorProcessor.createProcessor` is `new ColorProcessor(w,h)` with no colour model
    (`ColorProcessor.java:99`), and `ImageStack.getProcessor` hands a `ColorProcessor` `null`
    regardless (`:323`) — so an RGB result's palette is whatever `getColorModel()` invents and
    the cell records the class rather than the bytes.
    """
    on_path()
    from pyfiji.ij1.image_plus import COLOR_RGB

    if stack.size() == 0:
        return "-"
    if stack.image_type == COLOR_RGB:
        return "direct"
    palette = stack.palette
    table = _grey_ramp() if palette is None else np.asarray(palette, dtype=np.uint8)
    size = table.shape[0]
    raw = b"".join(np.ascontiguousarray(table[:, c]).tobytes() for c in range(3))
    inverted = int(table[0, 0]) > int(table[size - 1, 0])
    return (f"index:{size}:{'inv' if inverted else 'asc'}:"
            f"{hashlib.md5(raw).hexdigest()}")


def probes_of(stack) -> str:
    """The four corners of slice 1 and of the last slice — the oracle's `probesOf`.

    The last slice is the whole point: when two stacks differ only in **depth** it is the one
    nothing was inserted into, and the cell is what says whether the background reached it.
    """
    n = stack.size()
    if n == 0:
        return "-"
    w, h = stack.width, stack.height
    slices = [1] if n == 1 else [1, n]
    corners = ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))
    out = []
    for s in slices:
        pixels = stack.get_pixels(s)
        for x, y in corners:
            value = pixels[y, x]
            if pixels.dtype == np.uint32:                            # `ip.get(x,y)&0xffffff`
                out.append(f"{s},{x},{y}={int(value) & 0xffffff}")
            elif pixels.dtype == np.float32:                         # `getPixelValue`
                out.append(f"{s},{x},{y}={_jfloat(value)}")
            else:
                out.append(f"{s},{x},{y}={int(value)}")
    return " ".join(out)


def _jfloat(value) -> str:
    """Java's `"" + aFloat`, near enough for a probe cell — `agrees` parses both sides as
    numbers, so only the parse has to succeed."""
    return repr(float(np.float32(value)))


def labels_of(stack) -> str:
    n = stack.size()
    if n == 0:
        return "-"
    return "|".join("null" if stack.get_slice_label(s) is None
                    else str(stack.get_slice_label(s)) for s in range(1, n + 1))


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files — both sides build from the rule — so this is a
    **listing**, and its job is to make a rule edit visible as a changed digest before the
    jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits, w, h, depth, inv = SPECIMENS[name]
        print(f"{name:5s} {w:2d}x{h:<2d} x{depth:<2d} {bits:2d}-bit  "
              f"{'inv' if inv else '   '}  "
              f"{'-' if depth == 0 else plane_digest(a[0])}")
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

    **The exit status is not the instrument**: the oracle catches a failed call into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would go
    on to `--compare` against a truncated table and report the hole as agreement.
    `rows.threw` is the tell — and it is **not** `cases.threw`, which counts the calls that
    raised on purpose and is a finding rather than a failure.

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
        print(f"the oracle recorded {env.get('rows.threw')} rows it could not build; see "
              f"the `note` column of {REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so Toolbar.backgroundColor "
              "answered the team's saved colour and not ij1's field initialiser (#89) — the "
              "reference is not usable", file=sys.stderr)
        return 1
    if env.get("prefs.written", "-") != "-":
        print(f"the oracle left {env.get('prefs.written')} in the preference table",
              file=sys.stderr)
        return 1
    if env.get("toolbar.background.unloaded") != env.get("toolbar.background.restored"):
        print("the oracle did not put Toolbar.backgroundColor back", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} built, "
          f"raised={env.get('cases.threw')}, background={env.get('toolbar.background.unloaded')}, "
          f"instance={env.get('ij.instance')}, headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def stack_of(name: str):
    """One specimen as PyFiji's `image_stack.Stack`, built the way the oracle builds it.

    `add_slice_processor` and not `Stack.of`, because the oracle calls `addSlice(String,
    ImageProcessor)` — which is the line that writes the stack's colour model and its display
    range from the **first** slice (`ImageStack.java:115-119`), and both of those are terms in
    what a combine produces.
    """
    on_path()
    from pyfiji.ij1 import image_stack
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32
    from pyfiji.ij1.image_processor import Plane

    itype = {8: GRAY8, 16: GRAY16, 24: COLOR_RGB, 32: GRAY32}
    bits, w, h, depth, inv = SPECIMENS[name]
    volume = build(name)
    stack = image_stack.Stack(w, h, None)
    palette = inverting_palette() if inv else None
    for s in range(1, depth + 1):
        stack.add_slice_processor(
            Plane(volume[s - 1], itype[bits], palette=palette), f"{name}-{s}")
    return stack


def _reset(background: str) -> None:
    """Every singleton a call touches, back to where it started — and the background planted.

    **`prefs.reset()` and no `load`**, which is where #89's rule reaches this side: the oracle
    ran on a JVM that had never read `IJ_Prefs.txt`, so neither may this. The plant on top of
    it is `toolbar.BACKGROUND_COLOR`, the module constant `ij1/toolbar.py` reads from
    `prefs.get(prefs.BCOLOR)` at import — see the module docstring for why the field and not
    the setter.
    """
    on_path()
    from pyfiji.ij1 import prefs, toolbar

    prefs.reset()
    toolbar.BACKGROUND_COLOR = (0, 0, 0) if background == "black" else (255, 255, 255)


def case_answers(row: dict[str, str]) -> dict[str, object]:
    """Drive one reference row through PyFiji and return its thirteen answer cells."""
    on_path()
    from pyfiji.ij1 import stack_combiner

    _reset(row["background"])
    stack1 = stack_of(row["stack1"])
    stack2 = stack1 if row["case"].startswith("self:") else stack_of(row["stack2"])
    answers: dict[str, object] = {"in1": stack_digest(stack1),
                                  "in2": "same-object" if stack2 is stack1
                                  else stack_digest(stack2)}
    combiner = stack_combiner.StackCombiner()
    out = None
    try:
        out = (combiner.combine_horizontally(stack1, stack2)
               if row["direction"] == "horizontal"
               else combiner.combine_vertically(stack1, stack2))
        answers["outcome"] = "OK"
    except Exception as exc:                                    # the oracle's `catch (e)`
        answers["outcome"] = "THREW"
        answers["note"] = f"{type(exc).__name__}: {exc}"
    if out is not None:
        answers.update({
            "w": out.width, "h": out.height, "slices": out.size(),
            "bits": "-" if out.size() == 0 else out.bit_depth,
            "cm": cm_of(out), "md5": stack_digest(out),
            "probes": probes_of(out), "labels": labels_of(out),
        })
        if out.size() == 0:
            answers["dmin"] = answers["dmax"] = "-"
        else:
            lo, hi = out.get_processor(1).range()
            answers["dmin"], answers["dmax"] = lo, hi
    answers["after1"] = stack1.size()
    answers["after2"] = "same-object" if stack2 is stack1 else stack2.size()
    return answers


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with a `double` **parsed** rather than matched.

    Java writes every `double` through `Double.toString`, which is the shortest decimal that
    round-trips — and Python's `repr` is a different shortest decimal for the same 64 bits
    (`1.0E7` against `10000000.0`). So a cell that parses as a number on both sides is
    compared as a number and everything else as a string.
    """
    if got is MISSING:
        return False
    if str(got) == want:
        return True
    try:
        target, value = float(want), float(got)
    except (TypeError, ValueError):
        return False
    if math.isnan(target) or math.isnan(value):
        return math.isnan(target) and math.isnan(value)
    return value == target


def probes_agree(want: str, got) -> bool:
    """The probe cell, token by token — eight `z,x,y=v` pairs, each compared as a number.

    A whole-string compare would fail on `4.25` against `4.25` written by two languages'
    float printers, which is the same reason `agrees` parses.
    """
    if got is MISSING:
        return False
    wants, gots = str(want).split(), str(got).split()
    if len(wants) != len(gots):
        return False
    for w, g in zip(wants, gots, strict=False):
        wk, _, wv = w.partition("=")
        gk, _, gv = g.partition("=")
        if wk != gk or not agrees(wv, gv):
            return False
    return True


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say which column moved."""
    on_path()
    rows = read_reference()

    # The join, and it fails before a single answer is diffed: if the specimen rule has moved
    # since the measurement, every digest below is comparing two different images.
    for name in SPECIMEN_ORDER:
        want = {r["in1"] for r in rows if r["stack1"] == name} - {"-"}
        if not want:
            continue
        have = stack_digest(stack_of(name))
        if want != {have}:
            print(f"specimen {name}: the rule now makes {have}, the reference measured "
                  f"{'/'.join(sorted(want))} — the join is broken", file=sys.stderr)
            return 1

    differ = []
    cells = 0
    for row in rows:
        answers = case_answers(row)
        for column in ANSWERS:
            want = row[column]
            if want == "-" and column not in answers:
                continue
            cells += 1
            got = answers.get(column, MISSING)
            ok = (probes_agree(want, got) if column == "probes"
                  else agrees(want, got))
            if not ok:
                differ.append((row, column, got, want))

    print(f"{cells} reference cells over {len(rows)} calls: "
          f"{cells - len(differ)} agree, {len(differ)} disagree")
    by_column: dict[str, int] = {}
    for _r, column, _g, _w in differ:
        by_column[column] = by_column.get(column, 0) + 1
    for column in sorted(by_column):
        print(f"    {column:8s} {by_column[column]:4d} disagree")
    for r, column, got, want in differ[:30]:
        print(f'  {r["case"]:12s} {r["direction"]:10s} {r["background"]:5s} '
              f'{column}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/stack-combiner-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/stack_combiner_reference.js under jjs")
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
