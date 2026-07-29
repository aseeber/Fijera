"""What pure-Python readers make of the team's *own* files, against Fiji's own read.

    "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
        --run tools/slice_reference.js
    python tools/slice_survey.py

`tools/slice_reference.js` records what the team's Fiji makes of every file in the
slice folder -- which layer opens it, the dimensions and calibration it lands on,
the display range it opens with, and an MD5 per plane. This reads the same files
with every importable Python candidate and compares. Findings in
`docs/wayfinder/slice-readers.md` (#28).

Needs Fiji *once*, to write the reference. After that the reference is an ordinary
TSV, committed as `docs/wayfinder/slice-reference.tsv`, and this runs anywhere.

WHAT THIS ANSWERS THAT #5 COULD NOT
----------------------------------
#5 measured nine formats Bio-Formats itself wrote, because that was the only way
to have specimens at all: `docs/wayfinder/pure-python-readers.md` says outright
that it says "nothing about the team's actual files". These are the team's actual
files -- 68 PGM off the instrument and one deconvolved TIFF written by
`tifffile.py` -- so a row here is evidence about the bytes PyFiji has to open on
day one, not about a format in the abstract.

THREE COLUMNS, AND THE THIRD IS WHY
----------------------------------
Kept from `tools/reader_survey.py`: `planes` is how many came back, `content` is
how many are byte-identical to a *Fiji* plane as an order-blind multiset, and
`order` is whether the sequence matches Fiji's own. A reader that returns every
pixel in a different order is not broken, and folding order into content is how
#5's first draft invented a bioio defect that did not exist.

DTYPE IS PART OF THE ANSWER, NOT PLUMBING
----------------------------------------
Pillow decodes a 16-bit PGM to mode `I` -- **int32** -- so its values are right and
its array is twice the width ij1's `short[]` is. That is why `content` is reported
twice, native and after a cast to the reference dtype: a reader that needs a cast
is a different answer from one that does not, and a silent int32 would double a
1.6 GB stack's footprint. Neither column is the "real" one; the pair is the answer.

A FOURTH REFERENCE NOBODY HAD TO BUILD
-------------------------------------
`zstack_index.csv`, written by the acquisition tool, carries a `mean` and a `max`
per PGM. That is the *instrument's* record of its own pixels, independent of both
Fiji and Python, so it settles a Fiji-vs-Python disagreement without either being
the judge. It is the cheapest reference in the project and it was sitting in the
folder. Its first line is a `#` comment before the header row, which is why it is
parsed by hand and why ij1 opening it as a Results table is worth a measurement of
its own.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixture                                                    # noqa: E402

#: The team's own slice folder, which no checkout carries. `None` when this machine
#: has not been told where it is, and `--slice` overrides either way. See
#: `tools/fixture.py`; `tests/test_slice_readers.py` skips loudly on it.
DEFAULT_SLICE = fixture.folder()
BUILD_REF = HERE.parent / "build" / "slice-reference" / "slice-reference.tsv"
COMMITTED_REF = HERE.parent / "docs" / "wayfinder" / "slice-reference.tsv"

# What ij1 stores a plane of each bit depth in, so `content` can be compared at
# the reference's own width rather than at the reader's.
IJ1_DTYPE = {8: "|u1", 16: "<u2", 24: "<u4", 32: "<f4"}


def md5(a: np.ndarray) -> str:
    """Digest an array the way tools/slice_reference.js digests a plane.

    Little-endian, row-major, no padding. The load-bearing part is `tobytes()`'s
    **C order**, which is ij1's own: a reader handing back an axis-swapped array
    digests differently and so is reported as different pixels rather than
    silently matching.

    `ascontiguousarray` is belt-and-braces and nothing rests on it -- numpy's
    `tobytes()` already walks any layout in C order, measured rather than assumed
    (a transposed view and its contiguous copy digest identically). It stays
    because it makes the intent explicit, not because removing it changes a digest.
    """
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def read_reference(path: pathlib.Path) -> dict[str, dict]:
    """The Fiji-side TSV, keyed by filename. Empty dict if it was never run."""
    if not path.exists():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    rows = {}
    for line in lines[1:]:
        if not line.strip():
            continue
        cells = line.split("\t")
        cells += [""] * (len(head) - len(cells))
        r = dict(zip(head, cells))
        r["planeMd5"] = [d for d in r["planeMd5"].split(",") if d]
        rows[r["file"]] = r
    return rows


# ---------------------------------------------------------------------------
# candidates
# ---------------------------------------------------------------------------
def have(mod: str):
    try:
        return importlib.import_module(mod)
    except Exception:                                          # noqa: BLE001
        return None


def read_tifffile(path: pathlib.Path) -> list[dict]:
    """Every way tifffile can be asked for this file, because they differ.

    `imread()` is the obvious call and returns **series 0 only**; on a file whose
    pages each carry their own shape that is one plane of two, silently, with
    `len(TiffFile.series) == 2` sitting right there. So the obvious call and the
    exhaustive call are separate rows rather than one verdict.
    """
    t_mod = have("tifffile")
    if t_mod is None:
        return [{"reader": "tifffile", "note": "not importable"}]
    out: list[dict] = []
    with t_mod.TiffFile(path) as t:
        tags = t.pages[0].tags
        out.append({
            "reader": "tifffile pages[]",
            "planes": [p.asarray() for p in t.pages],
            "note": f"{len(t.pages)} pages / {len(t.series)} series",
            "meta": {
                "software": tags[305].value if 305 in tags else None,
                "description": tags[270].value if 270 in tags else None,
                "imagej_metadata": t.imagej_metadata,
                "resolution": tags[282].value if 282 in tags else None,
                "resolutionunit": (str(tags[296].value)
                                   if 296 in tags else None),
                "photometric": str(tags[262].value) if 262 in tags else None,
                "compression": str(tags[259].value) if 259 in tags else None,
                "series_shapes": [s.shape for s in t.series],
            },
        })
    arr = t_mod.imread(path)
    out.append({"reader": "tifffile imread()",
                "planes": [arr] if arr.ndim == 2 else list(arr),
                # Expected to come up short, and kept in the table for exactly
                # that reason -- the hazard is that it looks complete. Marked so
                # the tool's exit status reports *unexpected* shortfalls only.
                "expected_short": True,
                "note": f"-> {arr.shape}"})
    return out


def read_pillow(path: pathlib.Path) -> list[dict]:
    if have("PIL.Image") is None:
        return [{"reader": "Pillow", "note": "not importable"}]
    from PIL import Image
    frames: list[np.ndarray] = []
    with Image.open(path) as im:
        mode, fmt = im.mode, im.format
        try:
            while True:
                frames.append(np.asarray(im))
                im.seek(im.tell() + 1)
        except EOFError:
            pass
    return [{"reader": "Pillow", "planes": frames,
             "note": f"format={fmt} mode={mode}"}]


def read_imageio(path: pathlib.Path) -> list[dict]:
    iio = have("imageio.v3")
    if iio is None:
        return [{"reader": "imageio", "note": "not importable"}]
    try:
        arr = iio.imread(path)
    except Exception as e:                                     # noqa: BLE001
        return [{"reader": "imageio", "note": f"{type(e).__name__}: {e}"}]
    return [{"reader": "imageio", "planes": [arr] if arr.ndim == 2 else list(arr),
             "note": f"-> {arr.shape}"}]


def read_pnm_by_hand(path: pathlib.Path) -> list[dict]:
    """A PGM reader in twenty lines, because that is the real alternative.

    ij1's own is `ij/plugin/PGM_Reader.java`; its raw 16-bit branch is big-endian
    (`:283`), which is the netpbm spec. Written out here so the survey has a row
    that owes nothing to a third-party package -- if Pillow disagrees with this
    *and* with Fiji, the package is wrong; if all three agree, PGM needs no
    dependency at all.

    Comments are stripped while tokenising, because netpbm allows `#` to
    end-of-line between any two header tokens and ij1 handles it with
    `StreamTokenizer.commentChar('#')`.

    No maxval rescaling: ij1's 16-bit branch (`:114-125`) does none, though its
    8-bit branch (`:146`) rescales to 0..255. Reproducing that asymmetry is a
    decision for whoever writes PyFiji's reader; this reports `maxval` so the
    decision has a number.
    """
    raw = path.read_bytes()
    if raw[:2] not in (b"P5", b"P2"):
        return [{"reader": "hand-rolled PNM", "note": f"not P5/P2: {raw[:2]!r}"}]
    pos, toks = 2, []
    while len(toks) < 3:
        while pos < len(raw) and raw[pos:pos + 1].isspace():
            pos += 1
        if raw[pos:pos + 1] == b"#":
            while pos < len(raw) and raw[pos:pos + 1] not in (b"\n", b"\r"):
                pos += 1
            continue
        start = pos
        while pos < len(raw) and not raw[pos:pos + 1].isspace():
            pos += 1
        toks.append(int(raw[start:pos]))
    pos += 1                     # exactly one whitespace byte follows maxval
    w, h, maxval = toks
    wide = maxval > 255
    if raw[:2] == b"P2":
        vals = np.array(raw[pos:].split(), dtype=np.int64)[:w * h]
        a = vals.astype("<u2" if wide else "u1").reshape(h, w)
    else:
        n = w * h * (2 if wide else 1)
        a = np.frombuffer(raw[pos:pos + n],
                          dtype=">u2" if wide else "u1").reshape(h, w)
        a = a.astype("<u2" if wide else "u1")
    return [{"reader": "hand-rolled PNM", "planes": [a],
             "note": f"{raw[:2].decode()} {w}x{h} maxval={maxval} "
                     f"{'big-endian' if wide else '8-bit'}",
             "maxval": maxval}]


READERS = {
    ".tif": [read_tifffile, read_pillow, read_imageio],
    ".pgm": [read_pnm_by_hand, read_pillow, read_imageio],
}


# ---------------------------------------------------------------------------
# comparison
# ---------------------------------------------------------------------------
def verdict(planes: list[np.ndarray], ref: dict) -> dict:
    """planes / content / content-after-cast / order, against Fiji's digests."""
    want = ref.get("planeMd5") or []
    bd = int(ref["bitDepth"]) if ref.get("bitDepth") else None
    cast = IJ1_DTYPE.get(bd)
    got = [md5(p) for p in planes]
    got_cast = [md5(p.astype(cast)) for p in planes] if cast else got

    def multiset_hits(gs: list[str]) -> int:
        need = collections.Counter(want)
        hits = 0
        for g in gs:
            if need[g] > 0:
                need[g] -= 1
                hits += 1
        return hits

    order = sum(1 for i, g in enumerate(got_cast) if i < len(want) and g == want[i])
    return {
        "planes": f"{len(planes)}/{len(want)}",
        "content": f"{multiset_hits(got)}/{len(want)}",
        "content_cast": f"{multiset_hits(got_cast)}/{len(want)}",
        "order": f"{order}/{len(want)}",
        "dtype": ",".join(sorted({str(p.dtype) for p in planes})),
        "shape": ",".join(sorted({str(p.shape) for p in planes})),
        "cast_to": cast or "?",
    }


def instrument_record(slice_dir: pathlib.Path) -> dict[str, dict]:
    """`zstack_index.csv` as the acquisition tool wrote it.

    Parsed by hand rather than with `csv.DictReader` on the raw file, because line
    1 is a `#` provenance comment and line 2 is the header -- feeding it straight
    to a reader gives 22 columns named after the run's parameters.
    """
    p = slice_dir / "zstack_index.csv"
    if not p.exists():
        return {}
    lines = [ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
    body = [ln for ln in lines if not ln.startswith("#")]
    head = body[0].split(",")
    out = {}
    for ln in body[1:]:
        cells = ln.split(",")
        r = dict(zip(head, cells))
        out[r["file"]] = {"mean": float(r["mean"]), "max": int(r["max"]),
                          "z_dac": int(r["z_dac"]), "led": r["led"],
                          "camera": r["camera"]}
    return out


# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--slice", type=pathlib.Path, default=DEFAULT_SLICE)
    ap.add_argument("--reference", type=pathlib.Path, default=None,
                    help="slice-reference.tsv; defaults to build/ then docs/")
    ap.add_argument("--all-pgm", action="store_true",
                    help="cross-check every PGM against the instrument's record "
                         "(reads 1.6 GB); otherwise four representatives")
    args = ap.parse_args(argv)

    ref_path = args.reference or (BUILD_REF if BUILD_REF.exists() else COMMITTED_REF)
    ref = read_reference(ref_path)
    if not ref:
        print(f"no Fiji reference at {ref_path} -- run tools/slice_reference.js",
              file=sys.stderr)
        return 2
    why = fixture.absent(args.slice)
    if why:
        print(f"slice folder not usable: {why}", file=sys.stderr)
        return 2

    print(f"reference : {ref_path}  ({len(ref)} files)")
    print(f"slice     : {fixture.redact(args.slice)}")

    # -- 1. what Fiji makes of each kind ------------------------------------
    kinds = collections.Counter(
        (pathlib.Path(f).suffix.lower(), r["typeName"], r["stackSize"],
         r["bitDepth"], r["reader"] or "-")
        for f, r in ref.items())
    print("\n== 1. what the team's Fiji makes of each kind ==")
    print(f"{'ext':6} {'ij1 type':9} {'slices':>6} {'bits':>5} {'FileInfo':22} n")
    for (ext, tname, ss, bd, rd), n in sorted(kinds.items()):
        print(f"{ext or '(none)':6} {tname:9} {ss or '-':>6} {bd or '-':>5} "
              f"{rd:22} {n}")

    # -- 2. reader verdicts -------------------------------------------------
    names = sorted(ref)
    pgms = [n for n in names if n.endswith(".pgm")]
    subjects = [n for n in names if n.endswith(".tif")]
    subjects += pgms if args.all_pgm else pgms[:4]

    print("\n== 2. what each Python reader recovers, against Fiji's own planes ==")
    print(f"{'file':34} {'reader':20} {'planes':>7} {'content':>8} "
          f"{'+cast':>7} {'order':>7} {'dtype':>8}  note")
    fails: list[str] = []
    for name in subjects:
        r = ref[name]
        for fn in READERS.get(pathlib.Path(name).suffix.lower(), []):
            for row in fn(args.slice / name):
                if "planes" not in row:
                    print(f"{name[:34]:34} {row['reader']:20} "
                          f"{'-':>7} {'-':>8} {'-':>7} {'-':>7} {'-':>8}  "
                          f"{row['note']}")
                    continue
                v = verdict(row["planes"], r)
                got, want = v["content_cast"].split("/")
                short = got != want
                flag = ("  <-- SHORT, as documented" if short and
                        row.get("expected_short") else
                        "  <-- SHORT" if short else "")
                if short and not row.get("expected_short"):
                    fails.append(f"{name} / {row['reader']}: "
                                 f"content {v['content_cast']}")
                print(f"{name[:34]:34} {row['reader']:20} {v['planes']:>7} "
                      f"{v['content']:>8} {v['content_cast']:>7} "
                      f"{v['order']:>7} {v['dtype']:>8}  {row['note']}{flag}")
                if row.get("meta"):
                    for k, val in row["meta"].items():
                        print(f"{'':34} {'':20}   {k} = {val}")

    # -- 3. the instrument's own record -------------------------------------
    rec = instrument_record(args.slice)
    print(f"\n== 3. the instrument's own record ({len(rec)} rows in "
          f"zstack_index.csv) ==")
    if rec:
        print(f"{'file':30} {'csv mean':>9} {'read mean':>10} "
              f"{'csv max':>8} {'read max':>9} {'Fiji range':>13}  verdict")
        checked = pgms if args.all_pgm else pgms[:4]
        mismatch = 0
        for name in checked:
            if name not in rec:
                print(f"{name:30} {'-':>9} (absent from the csv)")
                continue
            a = read_pnm_by_hand(args.slice / name)[0]["planes"][0]
            got_mean, got_max = float(a.mean()), int(a.max())
            ok = (abs(got_mean - rec[name]["mean"]) < 0.005
                  and got_max == rec[name]["max"])
            mismatch += 0 if ok else 1
            fr = f"{ref[name]['dispMin']}..{ref[name]['dispMax']}"
            print(f"{name:30} {rec[name]['mean']:>9.2f} {got_mean:>10.2f} "
                  f"{rec[name]['max']:>8d} {got_max:>9d} {fr:>13}  "
                  f"{'agree' if ok else 'DISAGREE'}")
        print(f"\n  {len(checked) - mismatch}/{len(checked)} agree with the "
              f"instrument's own mean and max"
              f"{'' if args.all_pgm else '  (--all-pgm for all 68)'}")

    # -- 4. verdict ---------------------------------------------------------
    print("\n== 4. verdict ==")
    if fails:
        for f in fails:
            print(f"  UNEXPECTED SHORTFALL  {f}")
    else:
        print("  every reader recovered every Fiji plane exactly, after the dtype")
        print("  cast where one is needed -- the one documented shortfall being")
        print("  tifffile.imread(), which returns series 0 and no warning.")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
