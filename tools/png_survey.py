"""Diff PyFiji's PNG encoder against the JDK's, byte for byte, on 115 designed cases.

    .venv/Scripts/python.exe tools/png_survey.py --measure
    .venv/Scripts/python.exe tools/png_survey.py --compare

`--measure` runs `tools/png_reference.js` under the bundled JRE's `jjs` with **no classpath
and no Fiji anywhere** — `docs/agents/measuring.md` §3, and `tools/fiji_locks.py --census`
puts the oracle in the *neither* bucket. It is a flag rather than a command line in a comment
for `writer_survey`'s reason: an unattended agent cannot type a `jjs` command line, and the
same measurement behind a tool's flag can.

WHAT IS BEING COMPARED
======================
`src/pyfiji/ij1/png_image_writer.py` is a stand-in for `com.sun.imageio.plugins.png`, so the
comparison is the only one a stand-in admits: **the whole file, byte for byte**, on every
shape `ij.plugin.PNG_Writer` can hand `ImageIO.write`. 115 cases — seven BufferedImage kinds
over four content patterns and five sizes — and a case agrees only when its length and its
MD5 both agree, with the full hex compared as well wherever the reference committed it.

THE RECIPE IS RESTATED HERE CHARACTER FOR CHARACTER, AND `pixmd5` IS WHY THAT IS SAFE
=====================================================================================
Neither side reads the other's images: `png_reference.js` builds its BufferedImages from an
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
`tests/test_png_writer.py` reads the committed reference and makes the same comparison, so
the ratchet is a test rather than a flag here. `writer_survey`, `command_lister_survey` and
`transformer_survey` are the precedent, and the consequence is worth stating because it is
easy to get backwards: a `tools/*.py` holding the quoted literal for that flag would join
`check_sweep`'s population and move the running total in `CLAUDE.md`. This one does not, and
the total was read off the tool rather than off the sentence.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

REFERENCE = REPO / "docs" / "wayfinder" / "png-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "png-reference-env.tsv"

#: The JRE `--measure` drives, spelled the way every `.js` reference in this tree spells it.
#: **No `-cp`**: this oracle resolves no ij1 class, which is `png_reference.js`'s own first
#: section and the reason its `env` group can assert that nothing read a preference.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
ORACLE = REPO / "tools" / "png_reference.js"

# ---------------------------------------------------------------------------
# The recipe, restated from tools/png_reference.js
# ---------------------------------------------------------------------------
KINDS = ("gray8", "gray16", "rgb", "argb", "argb_opaque", "pal", "palt")
PATTERNS = ("rand", "ramp", "flat", "bands")
SIZES = ((6, 4), (17, 9), (64, 64), (97, 53))
TRANS = {"rand": 3, "ramp": 0, "flat": 200, "bands": 255}
BIG = (("gray8", "rand", 400, 400), ("rgb", "rand", 300, 300), ("pal", "rand", 400, 400))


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
    """One byte per pixel, row-major — `png_reference.js`'s `pattern`."""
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


def palette_bytes():
    """The 256-entry palette of the `pal` and `palt` kinds, as `(256, 3)` uint8."""
    import numpy as np
    return np.array([[(i * 37) & 255, (i * 91) & 255, (i * 151) & 255] for i in range(256)],
                    dtype=np.uint8)


def build(kind: str, pat: str, w: int, h: int, seed: int, trans: int):
    """`(BufferedImage, pixel bytes)` — `png_reference.js`'s `build`.

    The second element is the byte sequence `pixmd5` digests: always big-endian, always one
    plane, so neither side has to know the other's array layout to agree about it.
    """
    import numpy as np

    from pyfiji.ij1 import png_image_writer as enc

    p = pattern(pat, w, h, seed)
    n = w * h
    if kind == "gray8":
        pix = np.array(p, dtype=np.uint8).reshape(h, w)
        return enc.BufferedImage(enc.TYPE_BYTE_GRAY, pix), bytes(p)
    if kind == "gray16":
        words = [((p[i] << 8) | p[(i + 1) % n]) & 0xFFFF for i in range(n)]
        pix = np.array(words, dtype=np.uint16).reshape(h, w)
        raw = bytearray()
        for v in words:
            raw.append(v >> 8)
            raw.append(v & 255)
        return enc.BufferedImage(enc.TYPE_USHORT_GRAY, pix), bytes(raw)
    if kind in ("rgb", "argb", "argb_opaque"):
        packed = [0] * n
        raw = bytearray()
        for i in range(n):
            r, g, b = p[i], p[(i + 1) % n], p[(i + 2) % n]
            a = p[(i + 3) % n] if kind == "argb" else 255
            packed[i] = (a << 24) | (r << 16) | (g << 8) | b
            raw += bytes((r, g, b)) if kind == "rgb" else bytes((r, g, b, a))
        pix = np.array(packed, dtype=np.uint32).reshape(h, w)
        return (enc.BufferedImage(enc.TYPE_INT_RGB if kind == "rgb" else enc.TYPE_INT_ARGB,
                                  pix), bytes(raw))
    if kind in ("pal", "palt"):
        pix = np.array(p, dtype=np.uint8).reshape(h, w)
        return (enc.BufferedImage(enc.INDEX_COLOR_MODEL, pix, palette_bytes(), trans),
                bytes(p))
    raise ValueError(f"unknown kind {kind}")


def cases() -> list[tuple[str, str, int, int]]:
    """The 115 cases, in the oracle's own order."""
    out = [(k, p, w, h) for k in KINDS for p in PATTERNS for (w, h) in SIZES]
    out.extend(BIG)
    return out


def case_name(c) -> str:
    return f"{c[0]}_{c[1]}_{c[2]}x{c[3]}"


def seed_of(c) -> int:
    return (c[2] * 7919 + c[3] * 104729 + len(case_name(c)) * 31 + 1) & 0xFFFFFFFF


def trans_of(c) -> int:
    return TRANS[c[1]] if c[0] == "palt" else -1


# ---------------------------------------------------------------------------
# The committed reference
# ---------------------------------------------------------------------------
def read_reference() -> dict[str, dict[str, str]]:
    """`case -> {field: value}` out of the committed TSV."""
    rows = {}
    with open(REFERENCE, encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        for line in handle:
            cells = line.rstrip("\n").split("\t")
            record = dict(zip(header, cells, strict=False))
            rows.setdefault(record["case"], {})[record["field"]] = record["value"]
    return rows


def read_env() -> dict[str, str]:
    env = {}
    with open(ENV, encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            key, _, value = line.rstrip("\n").partition("\t")
            env[key] = value
    return env


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured the JDK rather than this tree.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves all three of its paths off
    `System.getProperty("user.dir")`.

    Two env assertions. `png.writer` naming `com.sun.imageio.plugins.png.PNGImageWriter` says
    the bytes came from the JDK's own encoder and not from a third-party plugin some jar on a
    classpath had registered — which is exactly what `-cp ij-1.54p.jar` risks and why this
    oracle takes none. `cases` matching this module's own list says the matrix did not shrink
    between the two sides, which a comparison over the reference's keys alone could not see:
    a case the oracle stopped writing would simply stop being compared.
    """
    if not (JRE / "bin" / "jjs.exe").exists() or not ORACLE.exists():
        print(f"absent: {JRE / 'bin' / 'jjs.exe'} or {ORACLE}", file=sys.stderr)
        return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), str(ORACLE)]
    print(" ".join(cmd))
    status = subprocess.call(cmd, cwd=str(REPO))
    if status != 0:
        return status
    if not ENV.exists():
        print(f"{ENV.name} was not written — the oracle did not reach its writer",
              file=sys.stderr)
        return 1
    env = read_env()
    if env.get("png.writer") != "com.sun.imageio.plugins.png.PNGImageWriter":
        print(f"the png writer that answered was {env.get('png.writer')!r}, not the JDK's — "
              "the reference is of something else", file=sys.stderr)
        return 1
    if env.get("cases") != str(len(cases())):
        print(f"the oracle wrote {env.get('cases')} cases and this module describes "
              f"{len(cases())} — the two recipes have drifted apart", file=sys.stderr)
        return 1
    print(f"measured {env.get('cases')} cases, {env.get('rows')} rows")
    return 0


def compare() -> int:
    """Encode all 115 cases here and diff against the committed bytes.

    A case is red when its `pixmd5`, its length, its MD5 or its hex disagrees, and the line
    says which — `pixmd5` first, because a recipe that has drifted makes every other column
    meaningless and reporting the encoder red for it would be the wrong finding.
    """
    from pyfiji.ij1 import png_image_writer as enc

    reference = read_reference()
    red = 0
    graded = {"pixmd5": 0, "size": 0, "md5": 0, "hex": 0}
    for c in cases():
        name = case_name(c)
        want = reference.get(name)
        if want is None:
            print(f"RED {name}: no such case in {REFERENCE.name}")
            red += 1
            continue
        image, pixels = build(c[0], c[1], c[2], c[3], seed_of(c), trans_of(c))
        got_pix = hashlib.md5(pixels).hexdigest()
        if got_pix != want["pixmd5"]:
            print(f"RED {name}: pixmd5 {got_pix} != {want['pixmd5']} — the two recipes have "
                  f"drifted apart, so nothing here is about the encoder")
            red += 1
            continue
        graded["pixmd5"] += 1
        blob = enc.encode(image)
        if len(blob) != int(want["size"]):
            print(f"RED {name}: {len(blob)} bytes, reference {want['size']}")
            red += 1
            continue
        graded["size"] += 1
        got = hashlib.md5(blob).hexdigest()
        if got != want["md5"]:
            offset = _first_difference(blob, want.get("hex"))
            print(f"RED {name}: md5 {got} != {want['md5']}{offset}")
            red += 1
            continue
        graded["md5"] += 1
        if "hex" in want:
            if blob.hex() != want["hex"]:
                print(f"RED {name}: md5 agreed and hex did not — one of the two is corrupt")
                red += 1
                continue
            graded["hex"] += 1
    total = len(cases())
    print(f"{total - red} of {total} cases agree byte for byte "
          f"({graded['hex']} of them with the full hex committed)")
    if red:
        print(f"{red} red", file=sys.stderr)
    return 1 if red else 0


def _first_difference(blob: bytes, hexed: str | None) -> str:
    """` at offset N` when the reference committed the bytes, else nothing.

    `save-as-writers.md` §6.4 grades the three refusing writers by exactly this number, so a
    red cell here should say the same kind of thing that section does rather than only that
    two digests differ.
    """
    if not hexed:
        return ""
    other = bytes.fromhex(hexed)
    for i in range(min(len(blob), len(other))):
        if blob[i] != other[i]:
            return (f", first differing at offset {i}: "
                    f"{blob[i:i + 4].hex()} against {other[i:i + 4].hex()}")
    return ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--measure", action="store_true",
                        help="run tools/png_reference.js under jjs")
    parser.add_argument("--compare", action="store_true",
                        help="diff PyFiji's encoder against the committed reference")
    args = parser.parse_args(argv)
    if args.measure:
        status = measure()
        if status or not args.compare:
            return status
    if args.compare:
        return compare()
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    raise SystemExit(main())
