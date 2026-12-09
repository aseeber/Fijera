"""Diff PyFiji's JPEG encoder against the JDK's, byte for byte, on 72 designed cases.

    .venv/Scripts/python.exe tools/jpeg_survey.py --measure
    .venv/Scripts/python.exe tools/jpeg_survey.py --compare

`--measure` runs `tools/jpeg_reference.js` under the bundled JRE's `jjs` with **no classpath
and no Fiji anywhere** — `docs/agents/measuring.md` §3, and `tools/fiji_locks.py --census`
puts the oracle in the *neither* bucket. It is a flag rather than a command line in a comment
for `png_survey`'s reason: an unattended agent cannot type a `jjs` command line, and the same
measurement behind a tool's flag can.

WHAT IS BEING COMPARED
======================
`src/pyfiji/ij1/jpeg_image_writer.py` is a stand-in for `com.sun.imageio.plugins.jpeg` and the
IJG libjpeg 6b the JDK compiles in under it, so the comparison is the only one a stand-in
admits: **the whole file, byte for byte**, on every shape `ij.plugin.JpegWriter` can hand
`ImageIO`. 72 cases in the `bytes` group — two BufferedImage kinds over four content patterns
and nine sizes — plus a 32-case `quality` group that drives `JpegWriter.java:80`'s own
`quality>=90` fork, plus 101 `qtable` rows that pin the quantisation tables at every quality
the preference can hold.

A case agrees only when its length and its MD5 both agree, with the full hex compared as well
wherever the reference committed it.

THE RECIPE IS RESTATED HERE CHARACTER FOR CHARACTER, AND `pixmd5` IS WHY THAT IS SAFE
=====================================================================================
Neither side reads the other's images: `jpeg_reference.js` builds its BufferedImages from an
LCG and four patterns, and the functions below build the same pixels again from the same
description. That is `writer_reference.js`'s rule — *an agreement means something only when
the two sides are independent* — and it has one failure mode, which is the two recipes
drifting apart and both halves of the comparison moving together.

`pixmd5` closes it. The reference commits the digest of the **pixel bytes** as the JavaScript
side built them, so a red cell is attributable on sight: `pixmd5` wrong means the recipes
disagree and nothing has been learned about the encoder, `pixmd5` right and `md5` wrong means
the encoder. Without the split a mismatch would be a bisection rather than a reading.

NO `--check`
============
`tests/test_jpeg_writer.py` reads the committed reference and makes the same comparison, so
the ratchet is a test rather than a flag here. `png_survey`, `writer_survey`,
`command_lister_survey` and `transformer_survey` are the precedent, and the consequence is
worth stating because it is easy to get backwards: a `tools/*.py` holding the quoted literal
for that flag would join `check_sweep`'s population and move the running total in `CLAUDE.md`.
This one does not, and the total was read off the tool rather than off the sentence — 60 said
and 60 derived.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

REFERENCE = ROOT / "docs" / "wayfinder" / "jpeg-reference.tsv"
ENV = ROOT / "docs" / "wayfinder" / "jpeg-reference-env.tsv"

#: The JRE `--measure` drives, spelled the way every `.js` reference in this tree spells it.
#: **No `-cp`**: this oracle resolves no ij1 class, which is `jpeg_reference.js`'s own second
#: section and the reason its `env` group can assert that nothing read a preference.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
ORACLE = ROOT / "tools" / "jpeg_reference.js"

# ---------------------------------------------------------------------------
# The recipe, restated from tools/jpeg_reference.js
# ---------------------------------------------------------------------------
KINDS = ("rgb", "gray")
PATTERNS = ("rand", "ramp", "flat", "bands")
SIZES = ((1, 1), (7, 3), (8, 8), (9, 17), (16, 16), (17, 9), (23, 31), (64, 64), (96, 64))

#: `FileSaver.getJpegQuality()` on this install. Not `JpegWriter.DEFAULT_QUALITY`'s 75.
INSTALL_QUALITY = 85

#: The oracle's own sweep, restated so `--compare` can walk the `quality` group without
#: parsing the group's membership out of the table it is grading.
QUALITIES = (0, 1, 5, 10, 25, 49, 50, 51, 74, 75, 85, 89, 90, 95, 99, 100)


def lcg(seed: int, n: int) -> list[int]:
    """The oracle's 32-bit LCG, split into 16-bit halves exactly as Nashorn needs it.

    Python would not need the split — its integers do not lose the low bits — but writing it
    the other way would make the two recipes *look* different at the one place a reader would
    check first, and an identical spelling is what makes the restatement auditable.
    """
    s = seed & 0xFFFFFFFF
    out = []
    for _ in range(n):
        lo = (s & 0xFFFF) * 1664525
        hi = ((s >> 16) * 1664525) & 0xFFFF
        s = (((hi << 16) & 0xFFFFFFFF) + lo + 1013904223) % 4294967296
        out.append((s >> 16) & 255)
    return out


def pattern(kind: str, w: int, h: int, seed: int) -> list[int]:
    """One byte per pixel, row-major — `jpeg_reference.js`'s `pattern`."""
    n = w * h
    if kind == "rand":
        return lcg(seed, n)
    out = [0] * n
    for y in range(h):
        for x in range(w):
            i = y * w + x
            if kind == "ramp":
                out[i] = ((x * 256) // w) & 255
            elif kind == "flat":
                out[i] = (seed * 7 + 29) & 255
            elif kind == "bands":
                out[i] = (((x >> 2) ^ (y >> 2)) * 17) & 255
            else:
                raise ValueError(f"unknown pattern {kind}")
    return out


def case_name(kind: str, pat: str, w: int, h: int) -> str:
    return f"{kind}_{pat}_{w}x{h}"


def seed_of(kind: str, pat: str, w: int, h: int) -> int:
    """`jpeg_reference.js`'s `seedOf`, which keys on the case *name*'s length."""
    return (w * 7919 + h * 104729 + len(case_name(kind, pat, w, h)) * 31 + 1) & 0xFFFFFFFF


def build(kind: str, pat: str, w: int, h: int, seed: int):
    """`(BufferedImage, pixel bytes)` — `jpeg_reference.js`'s `build`.

    The second element is the byte sequence `pixmd5` digests: R,G,B per pixel for `rgb` and one
    byte per pixel for `gray`, always row-major, so neither side has to know the other's array
    layout to agree about it.
    """
    import numpy as np

    from pyfiji.ij1 import jpeg_image_writer as enc

    p = pattern(pat, w, h, seed)
    n = w * h
    if kind == "gray":
        pix = np.array(p, dtype=np.uint8).reshape(h, w)
        return enc.BufferedImage(enc.TYPE_BYTE_GRAY, pix), bytes(p)
    if kind == "rgb":
        packed = [0] * n
        raw = bytearray()
        for i in range(n):
            r, g, b = p[i], p[(i + 1) % n], p[(i + 2) % n]
            packed[i] = (r << 16) | (g << 8) | b
            raw += bytes((r, g, b))
        pix = np.array(packed, dtype=np.uint32).reshape(h, w)
        return enc.BufferedImage(enc.TYPE_INT_RGB, pix), bytes(raw)
    raise ValueError(f"unknown kind {kind}")


def md5(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()


# ---------------------------------------------------------------------------
# Reading the committed reference
# ---------------------------------------------------------------------------
def reference_cases() -> dict:
    """`{(group, case): {field: value}}` off the committed TSV."""
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    cases: dict = {}
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            cases.setdefault((r["group"], r["case"]), {})[r["field"]] = r["value"]
    return cases


def _run_oracle() -> int:
    """Run the reference under `jjs`, and refuse before it if the JVM is not where it was."""
    for p in (ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"missing: {p}", file=sys.stderr)
            return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), str(ORACLE)]
    print(" ".join(cmd))
    proc = subprocess.run(cmd, cwd=ROOT, text=True)
    if proc.returncode != 0:
        print(f"jpeg_reference.js: jjs exited {proc.returncode}", file=sys.stderr)
    return proc.returncode


def compare(verbose: bool = False) -> int:
    """Drive the port's encoder over the reference's own cases. No JVM."""
    from pyfiji.ij1 import jpeg_image_writer as enc

    cases = reference_cases()
    bad = []
    seen = 0
    for kind in KINDS:
        for pat in PATTERNS:
            for w, h in SIZES:
                name = case_name(kind, pat, w, h)
                want = cases.get(("bytes", name))
                if want is None:
                    bad.append((name, "absent", "the reference has no such case"))
                    continue
                seen += 1
                bi, raw = build(kind, pat, w, h, seed_of(kind, pat, w, h))
                if md5(raw) != want["pixmd5"]:
                    bad.append((name, "pixmd5", f"{md5(raw)} != {want['pixmd5']}"))
                    continue
                got = enc.write(bi, INSTALL_QUALITY, subsampling=enc.YUV420)
                if len(got) != int(want["size"]) or md5(got) != want["md5"]:
                    bad.append((name, "bytes",
                                f"{len(got)}:{md5(got)} != {want['size']}:{want['md5']}"))
                    continue
                if "hex" in want and got.hex() != want["hex"]:
                    bad.append((name, "hex", "length and md5 agreed, hex did not"))
    for kind in KINDS:
        for q in QUALITIES:
            name = f"{kind}_rand_17x9_q{q}"
            want = cases.get(("quality", name))
            if want is None:
                bad.append((name, "absent", "the reference has no such case"))
                continue
            seen += 1
            bi, _ = build(kind, "rand", 17, 9, seed_of(kind, "rand", 17, 9))
            sub = enc.YUV444 if q >= 90 else enc.YUV420     # JpegWriter.java:80
            got = enc.write(bi, q, subsampling=sub)
            if len(got) != int(want["size"]) or md5(got) != want["md5"]:
                bad.append((name, "bytes",
                            f"{len(got)}:{md5(got)} != {want['size']}:{want['md5']}"))
    for q in range(101):
        want = cases.get(("qtable", f"q{q}"))
        if want is None:
            bad.append((f"q{q}", "absent", "the reference has no such qtable"))
            continue
        seen += 1
        got = "|".join(enc.dqt_body(q, c).hex() for c in (0, 1))
        if got != want["dqt"]:
            bad.append((f"q{q}", "dqt", f"{got} != {want['dqt']}"))

    for name, field, detail in bad:
        print(f"{name}: {field}: {detail}")
    print(f"{seen} cases compared, {len(bad)} disagreed")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/jpeg_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="drive the port's encoder against the committed reference")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    if args.measure:
        return _run_oracle()
    if args.compare:
        return compare(args.verbose)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
