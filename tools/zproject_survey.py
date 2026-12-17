"""Reads back what Fiji recorded about the import and the six projections.

    .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/zproject_reference.js
    python tools/zproject_survey.py --check

`tools/zproject_reference.js` records what the team's Fiji makes of importing the
17 `green_cam0` slices and projecting them six ways. This parses the four TSVs it
writes, and with `--check` verifies against the files themselves. Findings in
`docs/wayfinder/z-projection.md` (#35).

Needs Fiji *once*, to write the reference. After that the four TSVs are committed
under `docs/wayfinder/` and everything here runs anywhere.

WHAT `--check` IS FOR, AND WHAT IT IS NOT
---------------------------------------
It is not a Z Project implementation -- `src/pyfiji` has none, and building one is
another ticket's work. It answers two questions *about the reference*, which have
to be settled before anything is built against it:

1. **Is the source-plane list right, and in the right order?** The reference's 17
   digests came back with **empty slice labels**, so nothing in the file names the
   plane. Reading the folder with PyFiji's own PGM reader and matching digests both
   confirms the read and recovers the order -- and cross-referencing
   `slice-reference.tsv`, written by a different ticket from the same files, names
   each slice's file without either reference being the judge of the other.

2. **What precision does the reference demand?** ij1 accumulates AVG into a
   **float32** array, divides by a **float32**, then writes
   `(short)(value+0.5f)`. Whether a float64 accumulator and whether round-half-even
   reach the same bytes is a property of *this data*, not of the algorithm, so it is
   measured. A reference that cannot be reproduced is not a reference, and one whose
   tolerance nobody established gets its assertion deleted the first time it fails.

WHY THE 17-SLICE CASE PROVES LESS THAN IT LOOKS
----------------------------------------------
The mean of 17 integers has a fractional part that is a multiple of 1/17, so it can
never be exactly 0.5 -- the closest it comes is 8/17, which is 0.0294 away, and the
reference measures exactly that. So the milestone's own stack cannot distinguish
round-half-up from round-half-even, nor float32 from float64. The reference carries
two extra cases over slices 1-2 for that reason: an **even** count puts the mean on
.5 for about half the image and the rule becomes visible. Check both, and report the
17-slice result as the weak one it is.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
BUILD = ROOT / "build" / "zproject-reference"

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fixture

#: The team's own folder, which no checkout carries. `None` when this machine has not
#: been told where it is, and `--folder` overrides either way. `--check` skips loudly
#: on it, because a green tick that measured nothing is worse than a skip.
DEFAULT_FOLDER = fixture.folder()

#: How that folder is spelled in `zproject-quirks.tsv`, which was measured through it.
#: The rows are keyed on the path Fiji was handed, so the key has to be reproducible on
#: a machine that has not got the folder at all.
REDACTED_FOLDER = fixture.redacted()
FILTER = "green_cam0"


def _rows(path: pathlib.Path) -> list[dict[str, str]]:
    """A TSV as dicts. Explicit UTF-8: the writer that made it wrote UTF-8 on
    purpose, because a `FileWriter` would have written windows-1252."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        return []
    head = lines[0].split("\t")
    out = []
    for line in lines[1:]:
        if not line.strip():
            continue
        cells = line.split("\t")
        cells += [""] * (len(head) - len(cells))
        out.append(dict(zip(head, cells, strict=False)))
    return out


def _which(name: str) -> pathlib.Path:
    """Prefer the committed reference; fall back to a fresh build directory."""
    committed = WAYFINDER / name
    return committed if committed.exists() else BUILD / name


def read_reference(path: pathlib.Path | None = None) -> dict[str, dict[str, str]]:
    """The projection table, keyed by case (`MAX`, `AVG@1-2`, ...)."""
    rows = _rows(path or _which("zproject-reference.tsv"))
    return {r["case"]: r for r in rows}


def read_source(path: pathlib.Path | None = None) -> list[str]:
    """The 17 source-plane digests, in Fiji's own slice order."""
    return [r["planeMd5"] for r in _rows(path or _which("zproject-source.tsv"))]


def read_probes(path: pathlib.Path | None = None) -> list[dict[str, str]]:
    return _rows(path or _which("zproject-probes.tsv"))


def quirks(path: pathlib.Path | None = None) -> list[tuple[str, str, str]]:
    return [(r["what"], r["input"], r["result"])
            for r in _rows(path or _which("zproject-quirks.tsv"))]


def quirk(what: str, inp: str = "", path: pathlib.Path | None = None) -> str:
    hits = [r for (w, i, r) in quirks(path) if w == what and i == inp]
    assert hits, f"no {what!r}/{inp!r} row in zproject-quirks.tsv"
    return hits[0]


def md5_plane(a: np.ndarray) -> str:
    """The reference's digest convention: little-endian samples, row-major.

    `tools/slice_reference.js` set it and `tools/zproject_reference.js` keeps it, so
    `<u2` for 16-bit and `<f4` for 32-bit float. ij1 hashes a *signed* `short[]`,
    but the sixteen bits of `(short)-1` and of `65535` are the same sixteen bits, so
    no mask is needed -- and a mask would be a claim that one is needed.
    """
    if a.dtype == np.uint16:
        return hashlib.md5(a.astype("<u2").tobytes()).hexdigest()
    if a.dtype == np.float32:
        return hashlib.md5(a.astype("<f4").tobytes()).hexdigest()
    raise AssertionError(f"unexpected dtype {a.dtype}")


def slice_files(folder: pathlib.Path) -> list[str]:
    """The names `Image Sequence...` would import, in the order it would use.

    `File.list()`, then `trimFileList`, then the substring filter, then
    `StringSorter.sortNumerically` -- and on this folder a numeric sort and a
    lexical one agree, which the reference records as `numeric order == lexical
    order  true`. So `sorted()` is correct *here* and would not be on a folder
    whose z values cross a power of ten. Anything relying on that has to say so.
    """
    names = sorted(p.name for p in folder.iterdir() if p.is_file())
    return [n for n in names if FILTER in n]


def ij1_avg(planes: np.ndarray) -> np.ndarray:
    """ZProjector's AVG for a 16-bit stack, arithmetic for arithmetic.

    `AverageIntensity.projectSlice` does `fpixels[i] += pixels[i]&0xffff` into a
    **float32** array, `postProcess` does `fpixels[i] /= (float)num`, and
    `makeOutputImage` writes `(short)(pixels[i]+0.5f)` (`ZProjector.java:568`).
    Three separate rules: a float32 accumulate, a float32 divide, and a
    round-half-up followed by a truncating cast.

    Every partial sum here is an integer below 2^24, so the accumulation is exact
    in float32 whatever order it runs in -- which is why numpy's pairwise summation
    is allowed to stand in for ij1's sequential loop. The *division* is where
    float32 starts to matter.
    """
    total = planes.astype(np.float32).sum(axis=0, dtype=np.float32)
    mean = (total / np.float32(planes.shape[0])).astype(np.float32)
    return (mean + np.float32(0.5)).astype(np.uint16)


def f64_avg(planes: np.ndarray) -> np.ndarray:
    """The same thing a reasonable person writes first: float64 throughout."""
    mean = planes.astype(np.float64).mean(axis=0)
    return np.floor(mean + 0.5).astype(np.uint16)


def banker_avg(planes: np.ndarray) -> np.ndarray:
    """And the same thing with `np.round`, which rounds half to **even**."""
    return np.round(planes.astype(np.float64).mean(axis=0)).astype(np.uint16)


def check(folder: pathlib.Path) -> int:
    ref = read_reference()
    src = read_source()
    names = slice_files(folder)
    pgms = [n for n in names if n.endswith(".pgm")]

    print(f"folder            {folder}")
    print(f"filter {FILTER!r}   {len(names)} files matched, {len(pgms)} are .pgm")
    non_pgm = [n for n in names if not n.endswith(".pgm")]
    if non_pgm:
        print(f"  not .pgm        {', '.join(non_pgm)}  <- dropped by size, not by the filter")
    print(f"reference         {len(src)} source planes, {len(ref)} projection cases")

    from pyfiji.ij1 import pgm_reader

    # ---- 1. the source planes, and the order -----------------------------
    planes = np.empty((len(pgms), 2862, 4302), dtype=np.uint16)
    bad = 0
    for i, name in enumerate(pgms):
        px, _, _ = pgm_reader.open_file(folder / name)
        planes[i] = px
        got, want = md5_plane(px), src[i] if i < len(src) else "?"
        ok = got == want
        bad += not ok
        if not ok:
            print(f"  slice {i + 1:>2} {name}  {got} != {want}")
    print(f"source planes     {len(pgms) - bad}/{len(pgms)} match the reference, in order")

    # The slice-to-file mapping, from a reference written by a different ticket.
    # The labels came back empty, so this is the only thing that names a plane.
    other = WAYFINDER / "slice-reference.tsv"
    if other.exists():
        by_digest = {r["planeMd5"]: r["file"] for r in _rows(other) if r.get("planeMd5")}
        # `.get(d)` and not `.get(d, "?")` (#227). A "?" never equals a filename, so a plane
        # this table does not hold lowered `agree` by exactly as much as a plane it names
        # DIFFERENTLY -- and the sentence below then read as two references disagreeing when the
        # truth was that the join found nothing. The two are counted apart now. It misses 0 of
        # 17 today, so the old default was never taken: unexercised rather than safe, which is
        # why it had to be found by reading and not by waiting for it to go wrong.
        named = [by_digest.get(d) for d in src]
        absent = sum(n is None for n in named)
        agree = sum(n == p for n, p in zip(named, pgms, strict=False))
        print(f"slice-reference   names {agree}/{len(pgms)} slices identically "
              f"(cross-check, neither reference judging the other)"
              + (f"; {absent} plane(s) it does not hold at all" if absent else ""))

    # ---- 2. what precision the reference demands -------------------------
    print()
    for case, fn in (("AVG", ij1_avg), ("AVG@1-2", ij1_avg)):
        sub = planes if case == "AVG" else planes[:2]
        want = ref[case]["planeMd5"]
        variants = {
            "float32, half-up (ij1's own)": fn(sub),
            "float64, half-up": f64_avg(sub),
            "float64, np.round (half-even)": banker_avg(sub),
        }
        print(f"{case}  ({sub.shape[0]} slices)  reference {want}")
        for label, arr in variants.items():
            got = md5_plane(arr)
            diff = int(np.count_nonzero(arr != variants["float32, half-up (ij1's own)"]))
            mark = "==" if got == want else "!="
            print(f"    {mark} {label:<32} {got}  ({diff} px differ from ij1's)")

    max17 = planes.max(axis=0)
    got = md5_plane(max17)
    print(f"\nMAX (17 slices)   reference {ref['MAX']['planeMd5']}")
    print(f"    {'==' if got == ref['MAX']['planeMd5'] else '!='} elementwise max         "
          f"      {got}")
    print("    (order-independent: this digest cannot catch a wrong slice order --"
          " only the 17 above can)")
    return bad


def findings(
    folder: pathlib.Path | None = None,
    *,
    ref: dict[str, dict[str, str]] | None = None,
    src: list[str] | None = None,
) -> list[str]:
    """Verify a slice folder's PGMs and AVG / AVG@1-2 / MAX digests; empty means clean."""
    bad: list[str] = []
    target = DEFAULT_FOLDER if folder is None else pathlib.Path(folder)
    if target is None or not target.is_dir():
        bad.append(f"missing-folder: slice folder absent ({target!r})")
        return bad
    ref = read_reference() if ref is None else ref
    src = read_source() if src is None else src
    names = slice_files(target)
    pgms = [n for n in names if n.endswith(".pgm")]
    if len(pgms) != len(src):
        bad.append(f"slice-count: found {len(pgms)} .pgm slice(s), reference expects {len(src)}")
        return bad
    if not pgms:
        return bad
    src_dir = str(ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    from pyfiji.ij1 import pgm_reader

    first_px, _, _ = pgm_reader.open_file(target / pgms[0])
    planes = np.empty((len(pgms), *first_px.shape), dtype=first_px.dtype)
    for i, name in enumerate(pgms):
        px = first_px if i == 0 else pgm_reader.open_file(target / name)[0]
        planes[i] = px
        got = md5_plane(px)
        if got != src[i]:
            bad.append(f"slice-digest: slice {i + 1} ({name}) {got} != {src[i]}")
    for case, sub in (("AVG", planes), ("AVG@1-2", planes[:2])):
        if case in ref:
            got = md5_plane(ij1_avg(sub))
            want = ref[case]["planeMd5"]
            if got != want:
                bad.append(f"avg-digest: {case} {got} != {want}")
    if "MAX" in ref:
        got = md5_plane(planes.max(axis=0))
        want = ref["MAX"]["planeMd5"]
        if got != want:
            bad.append(f"max-digest: MAX {got} != {want}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="verify against the files themselves (needs the slice folder)")
    ap.add_argument("--folder", type=pathlib.Path, default=DEFAULT_FOLDER)
    args = ap.parse_args()

    ref = read_reference()
    print(f"{'case':<9} {'bits':>4} {'range':>22}  title")
    for case, r in ref.items():
        rng = f"{r['dispMin']}..{r['dispMax']}"
        print(f"{case:<9} {r['bitDepth']:>4} {rng:>22}  {r['title']}")

    if not args.check:
        return 0
    why = fixture.absent(args.folder)
    if why:
        # Skip loudly. A green tick that measured nothing is worse than a skip.
        print(f"\nSKIP --check: {why}", file=sys.stderr)
        return 0
    sys.path.insert(0, str(ROOT / "src"))
    print()
    return 1 if check(args.folder) else 0


if __name__ == "__main__":
    raise SystemExit(main())
