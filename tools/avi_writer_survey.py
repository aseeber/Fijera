"""Compare PyFiji's `ij.plugin.filter.AVI_Writer.writeImage` against ij1's own bytes.

Three commands, in this order:

    .venv/Scripts/python.exe tools/avi_writer_survey.py --write-synth
    .venv/Scripts/python.exe tools/avi_writer_survey.py --measure
    .venv/Scripts/python.exe tools/avi_writer_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `projector_survey` and
`stack_combiner_survey` gave the pair: an unattended session cannot type a `jjs` command
line, and the same measurement behind a tool's flag can. Findings in
`docs/wayfinder/avi-writer-rows.md` ([#410](https://github.com/aseeber/PyFiji/issues/410)).

FOUR COLUMNS THAT TILE THE FILE, AND ONE THAT CANNOT BE FAKED
=============================================================
`hdr`, `lut`, `trailer` and `body` partition every byte of the written AVI — see the
oracle's header for the offsets — and `md5` is taken over the whole file, so getting three
of the four right does not make the row agree. The three hex columns are run-length
encoded (`xx` or `xx*n` for a run of four or more), which is what makes a 4 KiB file with a
2.8 KiB zero pad fit in a table cell.

WHY A GATED ROW IS AN ASSERTION AND NOT A SKIP
==============================================
`writeCompressedFrame:527-535` hands each frame to `javax.imageio`, so the PNG and JPEG arms
are the JDK's encoder output rather than ij1's arithmetic. PyFiji refuses them by name, and
`--compare` checks that it **raises** on exactly those rows — a row that silently produced
bytes would be a port claiming an encoder it does not have.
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
SYNTH = REPO / "build" / "avi-writer-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "avi-writer-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "avi-writer-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "avi_writer_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 24: np.uint32, 32: np.float32}

#: The oracle's `SPECIMENS`, `[bits, w, h, depth, lut, fps]`.
SPECIMENS: dict[str, list] = {
    "g8":    [8,  5, 4, 3, "ramp",  0.0],
    "q8":    [8,  4, 3, 2, "ramp",  7.5],
    "inv8":  [8,  5, 4, 2, "inv",   0.0],
    "map8":  [8,  5, 4, 2, "short", 0.0],
    "one8":  [8,  5, 4, 1, "ramp",  0.0],
    "s16":   [16, 5, 4, 3, "ramp",  0.0],
    "f32":   [32, 5, 4, 2, "ramp",  0.0],
    "rgb":   [24, 5, 4, 2, "-",     0.0],
    "qrgb":  [24, 4, 3, 2, "-",     3.0],
    "slow8": [8,  4, 4, 2, "ramp",  0.2],
    "fast8": [8,  4, 4, 2, "ramp",  100.0],
}
SPECIMEN_ORDER = ("g8", "q8", "inv8", "map8", "one8", "s16", "f32",
                  "rgb", "qrgb", "slow8", "fast8")

MISSING = "<absent>"

#: The answer columns `--compare` diffs on an ungated row.
ANSWERS = ("outcome", "bytes", "bpp", "md5", "hdr", "lut", "trailer", "body")


def value_at(name: str, s: int, x: int, y: int):
    """One pixel of one slice — the oracle's `valueAt`, character for character."""
    if name == "g8":
        return (s * 7 + x * 3 + y * 13) % 256
    if name == "q8":
        return (s * 31 + x * 11 + y * 5) % 256
    if name == "inv8":
        return (s * 19 + x * 4 + y * 6) % 256
    if name == "map8":
        return (s * 3 + x * 2 + y) % 256
    if name == "one8":
        return (x * 7 + y * 3) % 256
    if name == "s16":
        return ((x * 313 + y * 37 + s * 1000) % 4000) + 50
    if name == "f32":
        return (s * 2.5) + (x * 0.25) - (y * 1.5)
    if name == "rgb":
        return (((s * 40 + x * 9) % 256) * 65536
                + ((s * 17 + y * 11) % 256) * 256
                + ((s * 5 + x * 3 + y * 7) % 256))
    if name == "qrgb":
        return (((s * 30 + x * 13) % 256) * 65536
                + ((s * 21 + y * 7) % 256) * 256
                + ((s * 9 + x * 5 + y * 3) % 256))
    if name == "slow8":
        return (s * 23 + x * 15 + y * 9) % 256
    return (s * 5 + x * 21 + y * 3) % 256                            # fast8


def build(name: str) -> np.ndarray:
    """One specimen as a `(depth, height, width)` array in the oracle's own fill order.

    **The 24-bit arm ORs in `0xff000000`**, which is the oracle's `processorFor`: a
    `ColorProcessor`'s pixels are packed `int`s with the alpha byte set, and `writeRGBFrame`
    masks it away again — so the OR changes no written byte and its absence would still make
    the two sides' *inputs* different, which is what the join check reports.
    """
    bits, w, h, depth, _lut, _fps = SPECIMENS[name]
    out = np.empty((depth, h, w), dtype=DTYPE[bits])
    for s in range(1, depth + 1):
        for y in range(h):
            for x in range(w):
                value = value_at(name, s, x, y)
                out[s - 1, y, x] = (value | 0xFF000000) if bits == 24 else value
    return out


def palette_for(kind: str):
    """The oracle's `lutFor` — `None` where ij1 sets no colour model at all.

    **The 16-entry map is the only way to reach `writeLUT:557`'s false arm.** `mapSize` is
    the `IndexColorModel`'s, `lutWrite` is always `4*256` bytes, and entries at or above
    `mapSize` stay zero — so a short LUT writes 64 bytes of colour and 960 of nothing.
    """
    if kind == "inv":
        ramp = np.arange(255, -1, -1, dtype=np.uint8)
        return np.stack([ramp, ramp, ramp], axis=1)
    if kind == "short":
        i = np.arange(16, dtype=np.int32)
        return np.stack([(i * 17).astype(np.uint8),
                         (255 - i * 17).astype(np.uint8),
                         (i * 3).astype(np.uint8)], axis=1)
    return None


# --------------------------------------------------------------------- byte readers
def rle_hex(raw: bytes, start: int, stop: int) -> str:
    """The oracle's `rleHex`: `xx` per byte, `xx*n` for a run of four or more."""
    if start >= stop:
        return "-"
    out: list[str] = []
    i = start
    while i < stop:
        v = raw[i]
        j = i + 1
        while j < stop and raw[j] == v:
            j += 1
        n = j - i
        if n >= 4:
            out.append(f"{v:02x}*{n}")
        else:
            out.extend([f"{v:02x}"] * n)
        i = j
    return ",".join(out)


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
        bits, w, h, depth, lut, fps = SPECIMENS[name]
        digest = hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()
        print(f"{name:6s} {w:2d}x{h:<2d} x{depth:<2d} {bits:2d}-bit  "
              f"lut={lut:<5s} fps={fps:<6g} {digest}")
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

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves all three of its paths off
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
        print("the JVM loaded this machine's IJ_Prefs.txt, so Animator.getFrameRate "
              "answered the team's saved rate and not ij1's field initialiser (#89) — the "
              "reference is not usable", file=sys.stderr)
        return 1
    if env.get("prefs.written", "-") != "-":
        print(f"the oracle left {env.get('prefs.written')} in the preference table",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} built, "
          f"raised={env.get('cases.threw')}, "
          f"animationRate={env.get('animator.frameRate')}, "
          f"instance={env.get('ij.instance')}, headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def image_of(name: str):
    """One specimen as PyFiji's `ImagePlus`, built the way the oracle builds it.

    `add_slice_processor` and not `Stack.of`, because the oracle calls `addSlice(String,
    ImageProcessor)` — the line that writes the stack's colour model and its display range
    from the **first** slice (`ImageStack.java:115-119`), and the display range is what
    `convertToByte(true)` scales a 16- or 32-bit frame by.
    """
    on_path()
    from pyfiji.ij1 import image_stack
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32
    from pyfiji.ij1.image_processor import Plane

    itype = {8: GRAY8, 16: GRAY16, 24: COLOR_RGB, 32: GRAY32}
    bits, w, h, depth, lut, fps = SPECIMENS[name]
    volume = build(name)
    stack = image_stack.Stack(w, h, None)
    palette = palette_for(lut)
    for s in range(1, depth + 1):
        stack.add_slice_processor(
            Plane(volume[s - 1], itype[bits], palette=palette), f"{name}-{s}")
    imp = image_stack.image_of(name, stack)
    imp.calibration.fps = fps
    return imp


def case_answers(row: dict[str, str], work: pathlib.Path) -> dict[str, object]:
    """Drive one reference row through PyFiji and return its answer cells."""
    on_path()
    from pyfiji.ij1 import avi_writer
    from pyfiji.ij1.shortfall import NotTranscribed

    compression = {"none": avi_writer.NO_COMPRESSION,
                   "png": avi_writer.PNG_COMPRESSION,
                   "jpeg": avi_writer.JPEG_COMPRESSION}.get(row["compression"], 7)
    path = work / f'{row["specimen"]}-{row["compression"]}.avi'
    answers: dict[str, object] = {}
    try:
        avi_writer.AVI_Writer().write_image(image_of(row["specimen"]), str(path),
                                            compression, 90)
        answers["outcome"] = "OK"
    except NotTranscribed as exc:
        answers["outcome"] = "REFUSED"
        answers["note"] = str(exc)
        return answers
    except Exception as exc:                                    # the oracle's `catch (e)`
        answers["outcome"] = "THREW"
        answers["note"] = f"{type(exc).__name__}: {exc}"
        return answers
    raw = path.read_bytes()
    n = len(raw)
    # `biBitCount`, 14 bytes into the BITMAPINFOHEADER at 172 — the oracle reads the same
    # two bytes out of ij1's file, so `bpp` is a measurement of both files rather than a
    # restatement of `write_image`'s `:180-183`.
    bit_count = raw[186] | (raw[187] << 8)
    bpp = bit_count // 8
    answers.update({
        "bytes": n, "bpp": bpp, "md5": hashlib.md5(raw).hexdigest(),
        "hdr": rle_hex(raw, 0, avi_writer.LUT_OFFSET),
    })
    after = avi_writer.LUT_OFFSET
    if bpp == 1:
        answers["lut"] = hashlib.md5(
            raw[avi_writer.LUT_OFFSET:avi_writer.LUT_OFFSET + avi_writer.LUT_LENGTH]
        ).hexdigest()
        after += avi_writer.LUT_LENGTH
    else:
        answers["lut"] = "-"
    answers["trailer"] = rle_hex(raw, after, avi_writer.END_HEAD_POINTER)
    answers["body"] = rle_hex(raw, avi_writer.END_HEAD_POINTER, n)
    return answers


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with a number **parsed** rather than matched."""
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


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say which column moved."""
    on_path()
    rows = read_reference()
    work = REPO / "build" / "avi-writer-py"
    work.mkdir(parents=True, exist_ok=True)

    differ = []
    gated_ok = 0
    gated_bad = []
    cells = 0
    for row in rows:
        answers = case_answers(row, work)
        if row["gated"] != "-" or row["compression"] == "bogus":
            # A gated row is an assertion: PyFiji must refuse, by the name the oracle
            # recorded — and the `bogus` row must raise ij1's own IllegalArgumentException.
            want = "REFUSED" if row["gated"] != "-" else "THREW"
            if answers.get("outcome") == want:
                gated_ok += 1
            else:
                gated_bad.append((row, answers.get("outcome"), answers.get("note", "")))
            continue
        for column in ANSWERS:
            want = row[column]
            if want == "-" and column not in answers:
                continue
            cells += 1
            got = answers.get(column, MISSING)
            if not agrees(want, got):
                differ.append((row, column, got, want))

    print(f"{cells} reference cells over {len(rows)} calls: "
          f"{cells - len(differ)} agree, {len(differ)} disagree; "
          f"{gated_ok} gated call(s) refused as recorded, {len(gated_bad)} did not")
    by_column: dict[str, int] = {}
    for _r, column, _g, _w in differ:
        by_column[column] = by_column.get(column, 0) + 1
    for column in sorted(by_column):
        print(f"    {column:8s} {by_column[column]:4d} disagree")
    for r, column, got, want in differ[:20]:
        print(f'  {r["specimen"]:6s} {r["compression"]:5s} {column}: '
              f'want {str(want)[:90]!r} got {str(got)[:90]!r}')
    if len(differ) > 20:
        print(f"  ... and {len(differ) - 20} more")
    for r, got, note in gated_bad:
        print(f'  {r["specimen"]:6s} {r["compression"]:5s} gated={r["gated"]}: '
              f'outcome {got!r} {str(note)[:120]}')
    return 1 if (differ or gated_bad) else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/avi-writer-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/avi_writer_reference.js under jjs")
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
