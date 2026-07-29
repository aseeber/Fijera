"""Measure a Python decoder against the JDK's own JPEG, GIF and PNG output.

Asset for https://github.com/aseeber/PyFiji/issues/53, written up in
``docs/wayfinder/jdk-image-decoders.md``.

``tools/jdk_decoders.js`` decodes each sample on Fiji's bundled JVM and dumps the
result as netpbm under gitignored ``build/jdk-decoders/`` — P5 for a one-band image
(the raw palette indices or grey levels, which is the array ij1 keeps) and P6 for a
three-band one. Netpbm deliberately, not PNG: a PNG dump would put a *second* image
library in the chain on both sides, and then a disagreement could belong to either.
Nothing but ``struct``-free byte slicing stands between the JVM's bytes and numpy here.

Run, in this order::

    JRE=C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin
    "$JRE/jjs.exe" -J-Xmx3g -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar \\
        -scripting tools/jdk_decoders.js
    ./.venv/Scripts/python.exe tools/jdk_decoders.py

``--check`` additionally joins the JVM probe's ``ij.*`` columns against
``docs/wayfinder/command-effects.tsv``, which a *running* Fiji wrote by driving the real
menu row. That join is what makes the probe evidence rather than a self-consistent
tautology: two programs, two runs, one set of numbers.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
TSV = REPO / "docs" / "wayfinder" / "jdk-decoders.tsv"
OUT = REPO / "docs" / "wayfinder" / "jdk-decoders-python.tsv"
STSV = REPO / "docs" / "wayfinder" / "jdk-decoders-stress.tsv"
SOUT = REPO / "docs" / "wayfinder" / "jdk-decoders-stress-python.tsv"
EFFECTS = REPO / "docs" / "wayfinder" / "command-effects.tsv"
SAMPLES = REPO / "build" / "samples"


# --------------------------------------------------------------------- netpbm
def read_pnm(path: Path) -> np.ndarray:
    """A raw P5/P6 netpbm, as (h, w) uint8 or (h, w, 3) uint8.

    Deliberately strict: the writer is ``tools/jdk_decoders.js`` and emits exactly
    ``P5\\n<w> <h>\\n255\\n``, so anything else is a bug rather than a dialect.
    """
    raw = path.read_bytes()
    m = re.match(rb"(P[56])\n(\d+) (\d+)\n(255|65535)\n", raw)
    if m is None:
        raise ValueError(f"{path.name}: not a header this writer produces")
    magic, w, h, maxv = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    body = raw[m.end():]
    bands = 3 if magic == b"P6" else 1
    # netpbm's 16-bit samples are big-endian, which is also what `bytesOf` produced.
    dt = np.dtype(">u2") if maxv == 65535 else np.dtype(np.uint8)
    n = w * h * bands * dt.itemsize
    if len(body) != n:
        raise ValueError(f"{path.name}: {len(body)} body bytes, expected {n}")
    a = np.frombuffer(body, dtype=dt)
    return a.reshape(h, w, 3) if bands == 3 else a.reshape(h, w)


def read_palette(path: Path) -> np.ndarray:
    """The JVM's ``IndexColorModel``: n reds, then n greens, then n blues -> (n, 3)."""
    raw = np.frombuffer(path.read_bytes(), dtype=np.uint8)
    n = len(raw) // 3
    return np.stack([raw[:n], raw[n:2 * n], raw[2 * n:]], axis=1)


# --------------------------------------------------------------------- digests
def hex8(b: bytes) -> str:
    """The first four bytes of SHA-256, hex — ``tools/command_effects.js:398``."""
    return hashlib.sha256(b).hexdigest()[:8]


def ij_px_digest(a: np.ndarray, packed: bool) -> str:
    """Reproduce ij1's ``img.px`` for one plane.

    A ``ByteProcessor``'s pixels are the ``byte[]`` itself; a ``ShortProcessor``'s are a
    ``short[]``, which ``bytesOf`` widens big-endian; a ``ColorProcessor``'s are an
    ``int[]`` that ``bytesOf`` also widens big-endian, and ij1's ints carry alpha 0xff
    (``PixelGrabber`` fills it for an opaque source), so the packed form is
    ``FF RR GG BB`` per pixel.
    """
    if not packed:
        if a.dtype.itemsize == 2:                 # 16-bit: a ShortProcessor, big-endian
            return hex8(a.astype(">u2").tobytes(order="C"))
        return hex8(a.astype(np.uint8).tobytes(order="C"))
    h, w = a.shape[:2]
    out = np.empty((h, w, 4), dtype=np.uint8)
    out[..., 0] = 0xFF
    out[..., 1:] = a
    return hex8(out.tobytes(order="C"))


# --------------------------------------------------------------------- compare
def compare(jdk: np.ndarray, py: np.ndarray) -> dict:
    """Per-sample deltas, never a bare count.

    ``docs/agents/measuring.md``: a difference count reports everything as different and
    hides everything. So: how many samples move, by how much at worst, the whole delta
    histogram, and where the worst one is.
    """
    if jdk.shape != py.shape:
        return {"shape": f"{jdk.shape} vs {py.shape}", "px": "-", "diff": "-",
                "maxd": "-", "hist": "-", "worst": "-", "frac": "-",
                "chan": "-", "parity": "-"}
    d = np.abs(jdk.astype(np.int16) - py.astype(np.int16))
    nz = d != 0
    hist = {}
    for v in np.unique(d[nz]):
        hist[int(v)] = int((d == v).sum())
    worst = "-"
    if nz.any():
        idx = np.unravel_index(int(np.argmax(d)), d.shape)
        worst = f"{tuple(int(i) for i in idx)} jdk={int(jdk[idx])} py={int(py[idx])}"
    npx = int(np.prod(jdk.shape[:2]))
    # A *pixel* differs if any of its samples do; the histogram counts samples.
    pxdiff = int(nz.any(axis=2).sum()) if jdk.ndim == 3 else int(nz.sum())
    # Per channel and per row parity, because those two together name the *mechanism*
    # rather than the size. A chroma-upsampling difference touches all three RGB channels
    # (chroma feeds all three) and both row parities; an IDCT difference would not
    # correlate with row parity at all.
    if jdk.ndim == 3:
        per = "/".join(str(int((d[..., k] != 0).sum())) + "@" + str(int(d[..., k].max()))
                       for k in range(3))
        even = int(nz[0::2].any(axis=2).sum())
        odd = int(nz[1::2].any(axis=2).sum())
        parity = f"even={even} odd={odd}"
    else:
        per = f"{int(nz.sum())}@{int(d.max())}"
        parity = f"even={int(nz[0::2].sum())} odd={int(nz[1::2].sum())}"
    return {
        "chan": per,
        "parity": parity,
        "shape": "same",
        "px": str(npx),
        "diff": str(pxdiff),
        "maxd": str(int(d.max())),
        "hist": ",".join(f"{k}:{v}" for k, v in sorted(hist.items())) or "-",
        "worst": worst,
        "frac": f"{pxdiff / npx:.6f}",
    }


# --------------------------------------------------------------------- Pillow
def pillow_decode(path: Path, want_indexed: bool):
    """What Pillow makes of the same file, in the JDK's own representation.

    ``want_indexed`` asks for the raw one-band array rather than RGB, because that is what
    the JDK handed AWT and therefore what ij1 stored. Returns ``(array, palette|None,
    mode, note)``.
    """
    from PIL import Image
    with Image.open(path) as im:
        mode = im.mode
        im.load()
        if mode == "P":
            pal = im.getpalette()  # flat RGB triples
            n = len(pal) // 3
            palette = np.array(pal, dtype=np.uint8).reshape(n, 3)
            return np.asarray(im, dtype=np.uint8), palette, mode, "indices+palette"
        if mode == "1":
            # A 1-bit PNG. Pillow's "1" is 0/255, not 0/1, and carries no palette.
            a = np.asarray(im, dtype=np.uint8)
            return (a > 0).astype(np.uint8), None, mode, "bilevel, 0/255 rescaled to 0/1"
        if mode == "L":
            return np.asarray(im, dtype=np.uint8), None, mode, "grey"
        if mode in ("I;16", "I;16B", "I", "I;16L"):
            return np.asarray(im).astype(np.uint16), None, mode, "16-bit grey"
        if mode in ("RGB", "RGBA", "CMYK", "YCbCr"):
            # RGBA is compared as RGB on purpose: ij1's own `openUsingImageIO` composites
            # an alpha image onto **white** before it looks at a pixel
            # (`Opener.java:756-766`), so the alpha never reaches an ImageProcessor.
            rgb = im.convert("RGB") if mode != "RGB" else im
            return np.asarray(rgb, dtype=np.uint8), None, mode, "rgb"
        raise ValueError(f"unhandled Pillow mode {mode}")


# --------------------------------------------------------------------- the join
def effects_targets() -> dict:
    """``img.bd``/``img.px``/``img.lut`` per label, from the running-Fiji effect reference."""
    out = {}
    with EFFECTS.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            after = row["after_a"]
            got = {}
            for key in ("img.bd", "img.px", "img.lut"):
                m = re.search(re.escape(key) + r"=([^;]*)", after)
                got[key] = m.group(1).strip() if m else "-"
            out[row["label"].strip()] = got
    return out


COLS = [
    "label", "file", "fmt", "jdk.repr", "py.mode", "py.note",
    "shape", "px", "diff", "frac", "maxd", "chan", "parity", "hist", "worst",
    "pal.diff", "pal.maxd", "naive.diff", "naive.maxd", "naive.frac",
    "py.px", "jdk.px", "px.match", "verdict",
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="also join the JVM probe against the running-Fiji effect reference")
    ap.add_argument("--stress", action="store_true",
                    help="compare the synthetic stress specimens instead of the sixteen rows")
    ap.add_argument("--digests", action="store_true",
                    help="digest-only: needs build/samples/ and the committed TSV, no JVM "
                         "and none of build/jdk-decoders/'s 254 MB of dumps")
    args = ap.parse_args(argv)

    src, dst = (STSV, SOUT) if args.stress else (TSV, OUT)
    if not src.exists():
        print(f"missing {src.relative_to(REPO)} — run tools/jdk_decoders.js"
              f"{' -- stress' if args.stress else ''} first", file=sys.stderr)
        return 2
    with src.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    for r in rows:                       # the stress table keys on `case`, not `label`/`file`
        r.setdefault("label", r.get("case", "?"))
        if args.stress:
            r["label"] = r["case"]

    if args.check:
        return check(rows)
    if args.digests:
        return digests(rows, stress=args.stress)

    import PIL
    from PIL import features
    buf = io.StringIO()
    out_rows = []
    for r in rows:
        label, file_, fmt = r["label"], r["file"], r["fmt"]
        rec = {c: "-" for c in COLS}
        rec.update(label=label, file=file_, fmt=fmt)
        try:
            # `dump.ij` is the array ij1 *stores* — the ImageProcessor's own pixels, via
            # the route ij1's dispatch picks for this format. That is the thing PyFiji has
            # to reproduce, so it is what a Python decoder is judged against; `dump.tk`
            # and `dump.io` answer the different question of whether the JDK's two
            # decoders agree with each other.
            jdk = read_pnm(REPO / r["dump.ij"])
            indexed = jdk.ndim == 2
            rec["jdk.repr"] = ("indices" if r["ij.lut"] not in ("direct", "none") else "grey") \
                if indexed else "rgb"
            if jdk.dtype == np.dtype(">u2"):
                rec["jdk.repr"] = "grey16"
            subject = (REPO / file_) if args.stress else (SAMPLES / file_)
            py, pypal, mode, note = pillow_decode(subject, indexed)
            rec["py.mode"], rec["py.note"] = mode, note
            # ij1's own postlude, reproduced on the Python side: where
            # `convertGrayJpegTo8Bits` fired, ij1 collapsed three identical channels to
            # one, so the comparable Python array is one channel of the three. Measured,
            # not assumed: `ij.isgray` is ij1's own r==g==b scan over every pixel.
            if r["ij.grayjpeg"] == "yes" and py.ndim == 3:
                py = py[..., 0]
            # And where ij1 composited an alpha image onto white (`Opener.java:756-766`),
            # Pillow's plain `convert("RGB")` composites onto black. Do what ij1 does —
            # and note that ij1's `hasAlpha()` test is true of an **indexed** PNG with a
            # tRNS chunk too, so a `P`-mode Pillow image can be facing a 24-bit ij1 one.
            if jdk.ndim == 3 and (py.ndim == 2 or mode in ("RGBA", "LA", "PA")):
                from PIL import Image
                with Image.open(subject) as im2:
                    rgba = im2.convert("RGBA")
                    bg = Image.new("RGB", im2.size, (255, 255, 255))
                    bg.paste(rgba, mask=rgba.split()[3])
                    py = np.asarray(bg, dtype=np.uint8)
                    # Keep the *wrong* answer measurable, not merely described. Pillow's
                    # plain `convert("RGB")` drops alpha, which composites onto BLACK, and
                    # a reader that reached for it would be wrong by a number this column
                    # pins rather than by a paragraph of prose.
                    naive = np.asarray(rgba.convert("RGB"), dtype=np.uint8)
                nc = compare(jdk, naive)
                rec["naive.diff"], rec["naive.maxd"], rec["naive.frac"] = \
                    nc["diff"], nc["maxd"], nc["frac"]
                rec["py.note"] = "composited onto white, as Opener.java:762-768 does"
                pypal = None

            # A Pillow "P" image on a JDK "indices" image is directly comparable. A Pillow
            # "L" or "RGB" against JDK indices is not, so say so rather than comparing.
            if jdk.ndim != py.ndim:
                rec["verdict"] = (f"REPR MISMATCH: ij1 {jdk.ndim}-band, "
                                  f"Pillow {py.ndim}-band ({mode})")
                out_rows.append(rec)
                continue

            c = compare(jdk, py)
            rec.update({k: c[k] for k in ("shape", "px", "diff", "maxd", "hist",
                                          "worst", "frac", "chan", "parity")})

            palpath = r["dump.ijpal"]
            pal_ok = True
            if palpath != "-":
                jp = read_palette(REPO / palpath)
                if pypal is None:
                    # Pillow drops the palette and returns "L" when the palette is the
                    # identity grey ramp. Nothing is lost: ij1's own `getColorModel()`
                    # synthesises exactly that ramp when a ByteProcessor has none
                    # (`ImageProcessor.java:219, 2668-2680`), and `tk.ramp=yes` is the
                    # measurement that the JDK's palette *is* that ramp. Anything else
                    # would be a real loss, so the two cases are reported apart.
                    ramp = np.arange(len(jp), dtype=np.uint8)
                    is_ramp = len(jp) == 256 and (jp == ramp[:, None]).all()
                    if is_ramp:
                        rec["pal.diff"] = (f"0/256 (identity ramp; Pillow returns {mode} with no "
                                           "palette, and ij1 defaults to the same ramp)")
                        rec["pal.maxd"] = "0"
                    else:
                        rec["pal.diff"] = ("LOST: ij1 keeps " + str(len(jp)) + " entries " +
                                           ";".join(",".join(str(int(v)) for v in row) for row in jp[:4]) +
                                           (" …" if len(jp) > 4 else "") + ", Pillow returns none")
                        pal_ok = False
                else:
                    n = min(len(jp), len(pypal))
                    dp = np.abs(jp[:n].astype(np.int16) - pypal[:n].astype(np.int16))
                    nd = int((dp != 0).any(axis=1).sum())
                    rec["pal.diff"] = f"{nd}/{len(jp)}" + \
                                      ("" if len(jp) == len(pypal) else f" (Pillow {len(pypal)})")
                    rec["pal.maxd"] = str(int(dp.max()))
                    pal_ok = nd == 0

            if r["ij.route"] == "imageio":
                rec["jdk.px"] = r["ijio.px"]
            else:
                rec["jdk.px"] = r["ij.pxafter"] if r["ij.grayjpeg"] == "yes" else r["ij.px"]
            rec["py.px"] = ij_px_digest(py, packed=(py.ndim == 3))
            rec["px.match"] = "yes" if rec["py.px"] == rec["jdk.px"] else "no"

            exact = c["diff"] == "0" and pal_ok and c["shape"] == "same"
            if c["shape"] != "same":
                rec["verdict"] = f"SHAPE MISMATCH {c['shape']}"
            else:
                rec["verdict"] = "EXACT" if exact else \
                    f"DIFFERS maxd={c['maxd']} on {c['frac']} of pixels" + \
                    ("" if pal_ok else " + palette")
        except Exception as exc:                                    # noqa: BLE001
            rec["verdict"] = f"THREW: {type(exc).__name__}: {exc}"
        out_rows.append(rec)

    w = csv.DictWriter(buf, fieldnames=COLS, delimiter="\t", lineterminator="\n",
                       extrasaction="ignore")
    w.writeheader()
    for rec in out_rows:
        w.writerow(rec)
    dst.write_text(buf.getvalue(), encoding="utf-8")

    # The versions, in a file of their own, because a bit-exactness claim is a claim
    # about two named builds and nothing else. libjpeg-turbo's own README makes 4:4:0
    # upsampling a documented difference from libjpeg 6b, so the turbo version is the
    # single most load-bearing string here.
    env = REPO / "docs" / "wayfinder" / "jdk-decoders-python-env.tsv"
    lines = [f"what\t{dst.relative_to(REPO).as_posix()}, written by tools/jdk_decoders.py",
             f"python\t{sys.version.split()[0]}",
             f"Pillow\t{PIL.__version__}",
             f"numpy\t{np.__version__}"]
    for line in _pilinfo().splitlines():
        s = line.strip()
        if s.startswith(("--- ", "*** ")):
            lines.append("pilinfo\t" + s)
    lines.append("imagecodecs\tNOT INSTALLED, and there is no pip here — so every claim "
                 "about it in this asset is a reading of its source, never a measurement")
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")

    jpegv = next((line.strip() for line in _pilinfo().splitlines() if "JPEG support" in line), "?")
    print(f"Pillow {PIL.__version__}  |  {jpegv}")
    print(f"zlib: {features.version('zlib')}\n")
    wid = max(len(r["label"]) for r in out_rows)
    for rec in out_rows:
        print(f"{rec['label']:{wid}}  {rec['fmt']:4}  {rec['jdk.repr']:7} vs {rec['py.mode']:5}  "
              f"px.match={rec['px.match']:3}  {rec['verdict']}")
    print(f"\nwrote {dst.relative_to(REPO)}")
    return 0


def _pilinfo() -> str:
    from PIL import features
    buf = io.StringIO()
    features.pilinfo(out=buf, supported_formats=False)
    return buf.getvalue()


def digests(rows, stress: bool) -> int:
    """The repeatable check: Pillow's decode against the committed ij1 digests.

    Needs ``build/samples/`` and ``docs/wayfinder/jdk-decoders.tsv`` and nothing else — no
    JVM, no Fiji, and none of the 254 MB of netpbm the pixel-level comparison reads. This
    is the form a suite can assert: the target is 16 eight-character digests that a
    running Fiji produced, and a Pillow upgrade that moved one pixel would fail it.
    """
    bad, skipped = 0, 0
    for r in rows:
        subject = (REPO / r["file"]) if stress else (SAMPLES / r["file"])
        if not subject.exists():
            print(f"  --  {r['label']:26} specimen absent: {subject.name}")
            skipped += 1
            continue
        # The route ij1's dispatch picks decides BOTH the target digest and which
        # ImageProcessor is on the other side — and they are not always the same one.
        # An indexed PNG with tRNS is a `ByteProcessor` through `Toolkit` and a
        # `ColorProcessor` through `ImageIO`, and ij1 takes `ImageIO` for a PNG (§2.2 of
        # docs/wayfinder/jdk-image-decoders.md). Reading `ij.ip` here instead of `ijio.ip`
        # was a real bug: it left the alpha uncomposited and failed one specimen.
        imageio_route = r["ij.route"] == "imageio"
        target = r["ijio.px"] if imageio_route else \
            (r["ij.pxafter"] if r["ij.grayjpeg"] == "yes" else r["ij.px"])
        proc = r["ijio.ip"] if imageio_route else r["ij.ip"]
        lut = r["ijio.lut"] if imageio_route else r["ij.lut"]
        try:
            py, _pal, mode, _n = pillow_decode(subject, lut not in ("direct", "none"))
            collapsed = r["ij.grayjpeg"] == "yes"
            if collapsed and py.ndim == 3:
                py = py[..., 0]
            # ...and only then the alpha composite, because a collapsed grey JPEG is now
            # one band and would otherwise be mistaken for an image needing one.
            if not collapsed and proc == "ColorProcessor" \
                    and (py.ndim == 2 or mode in ("RGBA", "LA", "PA")):
                from PIL import Image
                with Image.open(subject) as im:
                    rgba = im.convert("RGBA")
                    bg = Image.new("RGB", im.size, (255, 255, 255))
                    bg.paste(rgba, mask=rgba.split()[3])
                    py = np.asarray(bg, dtype=np.uint8)
            got = ij_px_digest(py, packed=(py.ndim == 3))
        except Exception as exc:                                    # noqa: BLE001
            print(f"  BAD {r['label']:26} {type(exc).__name__}: {exc}")
            bad += 1
            continue
        ok = got == target
        bad += 0 if ok else 1
        print(f"  {'ok ' if ok else 'BAD'} {r['label']:26} {mode:5} py.px {got} "
              f"{'==' if ok else '!='} ij1 {target}")
    n = len(rows) - skipped
    print(f"\n{n - bad}/{n} decodes reproduce ij1's stored pixel array, digest for digest"
          + (f" ({skipped} specimen(s) absent)" if skipped else ""))
    return 1 if bad else 0


def check(rows) -> int:
    """Join the JVM probe against the running-Fiji effect reference."""
    targets = effects_targets()
    bad = 0
    for r in rows:
        t = targets.get(r["label"])
        if t is None:
            print(f"  {r['label']}: NOT IN command-effects.tsv")
            bad += 1
            continue
        fired = r["ij.grayjpeg"] == "yes"
        bd = r["ij.bdafter"] if fired else r["ij.bd"]
        px = r["ij.pxafter"] if fired else r["ij.px"]
        ok = bd == t["img.bd"] and px == t["img.px"]
        # `img.lut` is only printed when it moved off the specimen's, so absence is not
        # a disagreement — CONTEXT.md's after-side-of-the-union rule.
        lut = "n/a" if t["img.lut"] == "-" else ("ok" if t["img.lut"] == r["ij.lut"] else "DIFF")
        if lut == "DIFF":
            ok = False
        if not ok:
            bad += 1
        print(f"  {'ok ' if ok else 'BAD'} {r['label']:26} bd {bd}=={t['img.bd']}  "
              f"px {px}=={t['img.px']}  lut {lut}"
              f"{'  (convertGrayJpegTo8Bits fired)' if fired else ''}")
    print(f"\n{len(rows) - bad}/{len(rows)} rows of the headless probe agree with the "
          f"running Fiji's effect reference")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
