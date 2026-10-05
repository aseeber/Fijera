"""Compare PyFiji's `Image ▸ Overlay ▸ Flatten` against ij1's own rasterisation.

Two commands, in this order:

    .venv/Scripts/python.exe tools/flatten_survey.py --measure
    .venv/Scripts/python.exe tools/flatten_survey.py --compare

The first one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is `circular_roi_maker_survey`'s and
`translator_survey`'s shape: an unattended session cannot type a `jjs` command line, and the
same measurement behind a tool's flag can. Findings in `docs/wayfinder/flatten-pixels.md`
([#526](https://github.com/aseeber/PyFiji/issues/526)).

**No `--check`**, deliberately, and the reason is the same one `circular_roi_maker_survey`
gives: a bare `--check` here would compare a committed table against a port that can only
answer part of it, and the part it can answer is already asserted cell by cell by
`tests/test_flatten.py`, which reads the same two files. `check_sweep`'s population is every
`tools/*.py` that takes a `--check` (`tools/check_sweep.py:170`), so this file joins no
ratchet and moves no running total.

WHAT `--compare` GRADES AND WHAT IT DECLINES
============================================

A gated cell is **counted and printed** rather than skipped silently, because a shape that
disappears from the arithmetic is a shape nobody re-examines. There is no `GATED` table: the
gate is whatever PyFiji actually does when the drive is attempted -- a `KeyError` for the
three ij1 subclasses ADR 0007 §6 declines to have at all, and the raised `NotTranscribed`
sentence for everything the painter refuses. So the tool cannot disagree with the port about
which shapes are claimed, because it never holds an opinion of its own.
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "flatten-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "flatten-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "flatten_reference.js"

MISSING = "<absent>"


def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def unescape(value: str) -> str:
    out, i = [], 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            out.append({"t": "\t", "r": "\r", "n": "\n", "\\": "\\"}.get(nxt, "\\" + nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument**: the oracle catches a failed case into a
    `THREW` row and keeps going, so a driver that trusted `subprocess.call` alone would go on
    to `--compare` against a table with holes in it and read the holes as agreement.
    `rows.threw` is the tell — except that this reference *expects* some, because the shapes
    it drives include ones ij1 itself cannot flatten without a window. So the threshold is
    printed rather than enforced, and `tests/test_flatten.py` pins which shapes threw.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.

    `windows.open` is checked because `ImageCanvas` is a `java.awt.Canvas` and a canvas that
    somehow acquired a peer would be a window on somebody's desktop. It never does; the
    assertion is what says so afterwards.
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
    if env.get("ij.instance") != "false" or env.get("windows.open") != "0":
        print(f"the run had an ImageJ instance ({env.get('ij.instance')}) or "
              f"{env.get('windows.open')} window(s) open — it took the desktop",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.threw')} threw, instance={env.get('ij.instance')}, "
          f"headless={env.get('headless')}, windows={env.get('windows.open')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _specimen(name: str):
    """One specimen, built the way the oracle builds it — `(x*13 + y*7) & 0xff`."""
    on_path()
    import numpy as np

    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus

    w = h = 16
    x = np.arange(w, dtype=np.int32)[None, :]
    y = np.arange(h, dtype=np.int32)[:, None]
    if name.startswith("rgb"):
        plane = (((x * 16) << 16) | ((y * 16) << 8) | ((x + y) * 8)).astype(np.uint32)
        plane = np.broadcast_to(plane, (h, w)).astype(np.uint32)
        return ImagePlus("r", plane.reshape(1, 1, 1, h, w), COLOR_RGB)
    base = ((x * 13 + y * 7) & 0xFF).astype(np.uint8)
    base = np.broadcast_to(base, (h, w))
    if name.startswith("stack"):
        planes = np.stack([np.clip(base.astype(np.int32) + i * 9, 0, 255).astype(np.uint8)
                           for i in range(3)])
        return ImagePlus("s", planes.reshape(1, 3, 1, h, w), GRAY8)
    return ImagePlus("g", base.reshape(1, 1, 1, h, w).copy(), GRAY8)


def _shape(name: str):
    """The same twenty selections the oracle's `SHAPES` builds, in PyFiji's vocabulary."""
    on_path()
    from pyfiji.ij1 import roi as roi_mod

    if name == "none":
        return None
    if name == "rect":
        return roi_mod.Roi(4, 4, 8, 8)
    if name == "rect-edge":
        return roi_mod.Roi(0, 0, 16, 16)
    if name == "rect-odd":
        return roi_mod.Roi(3, 5, 7, 5)
    if name == "rect-red":
        r = roi_mod.Roi(4, 4, 8, 8)
        r.stroke_color = (255, 0, 0)
        return r
    if name == "rect-w2":
        r = roi_mod.Roi(4, 4, 8, 8)
        r.set_stroke_width(2)
        return r
    if name == "rect-w3":
        r = roi_mod.Roi(4, 4, 8, 8)
        r.set_stroke_width(3)
        return r
    if name == "rect-fill":
        r = roi_mod.Roi(4, 4, 8, 8)
        r.set_fill_color((0, 0, 255))
        return r
    if name == "rect-round":
        r = roi_mod.Roi(4, 4, 8, 8)
        r.corner_diameter = 4
        return r
    if name == "oval":
        return roi_mod.Roi(4, 4, 8, 8, type=roi_mod.OVAL)
    if name == "line-h":
        return _line(2, 8, 13, 8)
    if name == "line-diag":
        return _line(2, 2, 13, 13)
    if name == "line-odd":
        return _line(2, 3, 13, 11)
    if name == "polygon":
        return _poly([2, 13, 8], [2, 5, 13], roi_mod.POLYGON)
    if name == "polyline":
        return _poly([2, 8, 13], [3, 12, 4], roi_mod.POLYLINE)
    if name == "freehand":
        return _poly([2, 12, 12, 2], [2, 2, 12, 12], roi_mod.FREEROI)
    if name == "point":
        return _poly([8], [8], roi_mod.POINT)
    #: `rotrect`, `composite` and `text` are ij1 **subclasses** with no PyFiji
    #: counterpart at all — ADR 0007 §6 keeps one `Roi` where ij1 has eleven classes and
    #: five subtypes, so these three cannot be built here, never mind drawn. They are
    #: gated by this raise rather than by a refusal in the port, and `--compare` says
    #: which kind of gate each cell met.
    raise KeyError(name)


def _line(x1, y1, x2, y2):
    on_path()
    from pyfiji.ij1 import roi as roi_mod

    return roi_mod.Roi(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1),
                       type=roi_mod.LINE,
                       bounds=(float(x1), float(y1), float(x2), float(y2)))


def _poly(xs, ys, kind):
    on_path()
    from pyfiji.ij1 import roi as roi_mod

    return roi_mod.Roi(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys),
                       type=kind, xs=tuple(xs), ys=tuple(ys))


def compare() -> int:
    """Drive PyFiji over every `flatten` case the reference recorded, cell by cell."""
    on_path()
    from pyfiji.ij1.shortfall import NotTranscribed

    del NotTranscribed
    rows = [r for r in read_reference() if r["group"] == "flatten"]
    if not rows:
        print("the reference holds no flatten rows", file=sys.stderr)
        return 1

    answers: dict[tuple[str, str], dict] = {}
    gate_hits: dict[str, int] = {}
    differ = []
    compared = 0
    for row in rows:
        key = (row["specimen"], row["shape"])
        if key not in answers:
            answers[key] = _drive(key[0], key[1])
        got = answers[key]
        if got.get("gated"):
            gate_hits[got["gated"]] = gate_hits.get(got["gated"], 0) + 1
            continue
        if row["outcome"] != "OK":
            continue
        want = unescape(row["value"])
        mine = got.get(row["field"], MISSING)
        compared += 1
        if str(mine) != want:
            differ.append((row, str(mine), want))

    print(f"{len(rows)} reference cells over {len(answers)} drives: {compared} compared, "
          f"{compared - len(differ)} agree, {len(differ)} disagree, "
          f"{sum(gate_hits.values())} gated")
    for shape in sorted(gate_hits):
        print(f"    gated on {shape}: {gate_hits[shape]} cell(s)")
    for r, mine, want in differ[:30]:
        print(f'  {r["specimen"]:10s} {r["shape"]:12s} {r["field"]:10s}: '
              f'want {want!r} got {mine!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def _drive(specimen: str, shape: str) -> dict:
    on_path()
    from pyfiji.ij1.shortfall import NotTranscribed

    try:
        imp = _specimen(specimen)
        roi = _shape(shape)
    except KeyError:
        return {"gated": f"{shape}: PyFiji has no such selection class"}
    if roi is not None:
        if specimen.endswith("-ovl"):
            imp.set_overlay([roi])
        else:
            imp.roi = roi
    try:
        flat = imp.flatten()
    except NotTranscribed as exc:
        return {"gated": f"{shape}: {str(exc)[:72]}"}
    raster = _raster(flat)
    hist = _histogram(raster)
    out = {"title": flat.title,
           "bitDepth": str(flat.bit_depth()),
           "size": f"{flat.width}x{flat.height}",
           "stackSize": str(flat.stack_size()),
           "roi": "none" if flat.roi is None else "?",
           "overlay": "none" if not flat.overlay else str(len(flat.overlay)),
           "colors.n": str(len(hist)),
           "colors": " ".join(f"{k}:{v}" for k, v in hist.items())}
    if shape != "none":
        base = _raster(_drive_base(specimen))
        ink = [f"{x},{y}" for y in range(len(raster))
               for x in range(len(raster[y]) // 6)
               if raster[y][x * 6:x * 6 + 6] != base[y][x * 6:x * 6 + 6]]
        out["ink.n"] = str(len(ink))
        out["ink"] = " ".join(ink)
    for y, line in enumerate(raster):
        out[f"row.{y:02d}"] = line
    return out


_BASES: dict[str, object] = {}


def _drive_base(specimen: str):
    """The same specimen flattened with nothing on it — the oracle's `none` shape.

    `ink` is a difference against this and not against the input image, because
    `flatten`'s first pixel statement is `drawImage(getImage(), ...)`, which is a LUT
    lookup: on a 16-bit or 32-bit image the flattened background is not the samples.
    """
    if specimen not in _BASES:
        _BASES[specimen] = _specimen(specimen).flatten()
    return _BASES[specimen]


def _histogram(raster) -> dict[str, int]:
    """Distinct colours by count then value — the oracle's `colorHistogram` tie-break."""
    counts: dict[str, int] = {}
    for line in raster:
        for i in range(0, len(line), 6):
            key = line[i:i + 6]
            counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def _raster(imp) -> list[str]:
    plane = imp.planes.plane(0, 0, 0)
    return ["".join(f"{int(v) & 0xFFFFFF:06x}" for v in row) for row in plane]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/flatten_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, cell by cell")
    args = ap.parse_args(argv)
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
