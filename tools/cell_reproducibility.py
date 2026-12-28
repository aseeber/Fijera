"""Which cells of the effect reference cannot be measured twice — #185, and it needed no new launch.

    python tools/cell_reproducibility.py                        # the report
    python tools/cell_reproducibility.py --write RUN_ONE.tsv     # write the census
    python tools/cell_reproducibility.py --check                 # the census still holds

Every audit of `docs/wayfinder/command-effects.tsv` asks what a cell *says*: `empty_cells` takes the
blanks, `outside_jvm` the rows whose effect leaves the JVM, `run_order_tiers` the tiers a comparison
does not license. None asks the prior question — **can this cell be measured twice at all?** — and a
cell that cannot is not evidence about a specimen however carefully it was recorded.

WHY THIS IS A MEASUREMENT AND NOT A READING
-------------------------------------------
The obvious way to answer it is to read each row's source and judge whether anything in it is
non-deterministic. That is a reading, and map #140's standing lesson is that a reading of 27 arms
found one instance where a measurement found more.

So this is a **diff of two drives**. [#185](https://github.com/aseeber/PyFiji/issues/185)'s re-take
ran the full 424-row sweep on specimen a **twice**, in separate JVMs, with the same specimen, the
same precondition and the same row order: the design is held fixed and only the run differs, so a row
whose observable moves between them has a cell that is a sample rather than a state.

That is the one comparison #185's headline diff cannot make. Comparing the new reference to the old
one moves the design *and* the run at once — which is
[#163](https://github.com/aseeber/PyFiji/issues/163)'s own confound, one level up. Two runs of one
design is the control for it, and it came free: the first run lost three rows to a network outage, so
the sweep was taken again.

**And it is why the headline diff must be read against this one.** Several rows that moved between the
old reference and the new moved for a reason that has nothing to do with #185's change — they simply
do not reproduce. Subtracting this census is what leaves the rows the *design* moved.

WHAT IS COMMITTED, AND WHY IT IS A DIGEST
-----------------------------------------
The first run's table is **not** committed. It is 470 KB and its only job is to answer one question
per row, so what is committed is that answer: a digest of the first run's `outcome` and `obs` per
label, plus the differing rows' observable in full so the difference is *readable* rather than merely
counted. `--check` recomputes the digest from the committed `command-effects.a.tsv` and compares, so
both halves of the claim are falsifiable — that 406 rows reproduced and that 18 did not — at about 5%
of the bytes. A census with neither would be an authored list, which is what this repo keeps ruling
against.

WHAT `--check` CANNOT DO
------------------------
Tell a *class* from a wrong class. `empty_cells` states the same limit about its `kind` column for the
same reason: no query over these tables separates `the network` from `a file this row wrote`, since
both look like a moved `files` digest. So the column is authored, and the check holds the vocabulary
closed rather than the ruling right.

WHAT IT CANNOT SEE
------------------
A row that is irreproducible **rarely**. Two runs bound the population from below; a row whose cell
moves one run in ten reads as stable here. So a row absent from this census is *not* certified
stable -- it is merely not caught yet.

**SOMETHING BOUNDS IT FROM ABOVE NOW, AND THIS PARAGRAPH SAID NOTHING DID UNTIL
[#220](https://github.com/aseeber/PyFiji/issues/220).** `tools/cause_bounds.py` derives each of the
eight `CLASSES` a candidate population -- from a committed table or from the pinned tree -- and a
predicate narrowing it to the rows that can actually reach the cause. Read the ceiling off that
tool, and read two things beside it. **The ceiling is far below what the absence of one suggested**:
three of the eight predicates keep exactly the rows this census already caught and nothing more,
and the whole in-scope answer to *what two runs missed* is four rows. And **two of the four were
already measured**, in two different places: `docs/wayfinder/unreset-channel.tsv` has held
`Neuron (5 channels)` since #178, in half **b**, which is where a census comparing two runs of
specimen *a* cannot look; and `Select Next Lane` is this reference's own second `TIMED OUT` row.
So the floor and the ceiling are closer than either sentence implied, and the gap between them was
never mostly unknown rows; it was one unmade join.

**AND A CELL THAT IS WRONG THE SAME WAY EVERY RUN.** This census holds the design fixed and varies
only the run, so a contamination that is *stable* is invisible to it by construction. #189
measured one: `Image ▸ Type ▸ 8-bit`'s cell records the unscaled conversion of the 16-bit specimen
-- a blank white stack -- because `Edit ▸ Options ▸ Conversions...` runs fifteen rows earlier and
the harness's arm unticks its *Scale when converting* box, writing a `private static` no snapshot
key records. Both sweeps inherited it identically, so the row reproduces perfectly and is absent
from here; the two tiers it feeds are unaffected for the same reason. `tools/static_writers.py` is
the census of that class, and a row whose cell is wrong for a known reason is reachable from
**both** tools.

WHAT THIS SAYS THAT IT DOES NOT MEAN, AND WHERE THE RULING IS
------------------------------------------------------------
`reproduces = no` means *this row's fingerprint moved*, and the fingerprint is a digest of
`outcome + obs`. [#188](https://github.com/aseeber/PyFiji/issues/188) split it and **four of the 18
have a cell that reproduced**: `Copy to System`'s after-value is byte-identical across the two runs
and only its precondition moved, and the three `GelAnalyzer` rows' observable is identical -- empty
-- while their *outcome* moved. Nothing here is wrong; the reading the column invites is, which is
`CONTEXT.md`'s hundred-and-fortieth caution.

So a build ticket does not read this table. It reads `tools/sampled_cells.py` and
`docs/wayfinder/sampled-cells.tsv`, which name each row's moved **terms** and which side of
`before>after` moved, recover run one's outcome by inverting the digest above, say whether a draw
could have flipped the row's tier, and give each row one of five discharges saying what to assert
instead. The `fields` column here reads *"same fields, different values"* for 12 of the 18; all 12
have their terms named there.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"

#: The second run's half of specimen a, which is the committed reference, and the census against it.
RUN_TWO = WAYFINDER / "command-effects.a.tsv"
ASSET = WAYFINDER / "cell-reproducibility.tsv"

COLUMNS = ("label", "klass", "reproduces", "class_of_difference", "fields",
           "run_one_digest", "run_one_obs")

#: One class per differing row. Each is a property of what the row *reaches*, not of what its code
#: looks like, and each is stated with the instance that made it legible.
CLASSES = {
    "the network": "the cell records this box's connectivity rather than the specimen. Measured "
                   "rather than read: `imagej.net` went unreachable during the first run, so "
                   "`Cache Sample Images ` spent 308 s on connect timeouts and its cell recorded "
                   "the failure instead of the fetch.",
    "a file this row wrote": "the `files` key digests the working directory per file and these rows "
                             "write into it. A ZIP stores a modification time, so its digest moves "
                             "with no pixel changing -- and `Jpeg...` left `o.tif.temp` on one run "
                             "and `o.tif` on the other, so even the filename is a race.",
    "a channel outside the JVM": "the OS clipboard survives a JVM and therefore survives a run. "
                                 "`Copy to System` reads a different precondition each time, and "
                                 "`Home` shows the sharper form: `sysclip` came back "
                                 "`ERR:IllegalStateException` once, because reading the Windows "
                                 "clipboard can lose a race with whatever else holds it.",
    "unseeded pseudo-randomness": "the row fills pixels from a `Random` nothing seeds, so the cell "
                                  "is one draw and its digest is a sample.",
    "the desktop": "the row digests whatever was on the screen.",
    "a modal the dismisser may not see": "three `GelAnalyzer` rows timed out on the first run and "
                                         "returned on the second, with `obs` empty both times. "
                                         "`IJ.showMessage` is modal and `IJ.redirectErrorMessages` "
                                         "does not cover it, so whether the 120 ms sweep sees the "
                                         "dialog decides whether the row returns at all -- the "
                                         "*outcome* moves while the cell does not.",
    "a race in the harness": "which window is frontmost, or whether `Undo` has been cleared, when "
                             "the snapshot is taken. `Orthogonal Views` opens YZ and XZ and a "
                             "different one led each run, which changes which dimension the "
                             "snapshot reads -- so the difference surfaces as `img.w` against "
                             "`img.h` and looks like a measurement.",
    "the row does not terminate": "the row runs until the per-command timeout stops it, so its cell "
                                  "records how far it got in 300 s: `Start Animation` reached slice "
                                  "4 on one run and slice 5 on the other.",
}

#: Which class each non-reproducing row's difference belongs to. **Authored, and that is the point:**
#: no query over the two tables can tell `the network` from `a file this row wrote`, because both
#: look like a moved `files` digest. So the column is a reading, and `--check` holds the vocabulary
#: closed rather than the ruling right -- the same shape, and the same admission, as
#: `empty_cells.RULINGS`.
CENSUS = {
    "Cache Sample Images ": "the network",
    "URL...": "the network",
    "ZIP...": "a file this row wrote",
    "Jpeg...": "a file this row wrote",
    "FITS...": "a file this row wrote",
    "Copy to System": "a channel outside the JVM",
    "Home": "a channel outside the JVM",
    "Add Noise": "unseeded pseudo-randomness",
    "Add Specified Noise...": "unseeded pseudo-randomness",
    "Salt and Pepper": "unseeded pseudo-randomness",
    "Capture Screen": "the desktop",
    "Capture Delayed...": "the desktop",
    "Plot Lanes": "a modal the dismisser may not see",
    "Re-plot Lanes": "a modal the dismisser may not see",
    "Label Peaks": "a modal the dismisser may not see",
    "Orthogonal Views": "a race in the harness",
    "*Tile": "a race in the harness",
    "Start Animation [\\]": "the row does not terminate",
}


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def read(path: pathlib.Path) -> dict:
    with open(path, encoding="utf-8", newline="") as handle:
        return {r["label"]: r for r in csv.DictReader(handle, delimiter="\t")}


def fingerprint(row: dict) -> str:
    """What "the same cell" means here: the outcome and the observable, and nothing else.

    Not `after_all`, which carries every field's value including the precondition's -- so two runs
    would differ on any row where an *earlier* row left the JVM differently, which is a fact about
    the run and not about this row. `obs` is what the row itself moved.
    """
    return digest(row["outcome"] + "\x00" + row["obs"])


def load(path: pathlib.Path = ASSET) -> list:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def audit(census: list | None = None, two: dict | None = None) -> tuple:
    """`(differs, agrees, unknown)` -- the census checked against the committed second run."""
    census = load() if census is None else census
    two = read(RUN_TWO) if two is None else two
    differs, agrees, unknown = [], [], []
    for entry in census:
        row = two.get(entry["label"])
        if row is None:
            unknown.append(entry["label"])
            continue
        (agrees if fingerprint(row) == entry["run_one_digest"] else differs).append(entry)
    return differs, agrees, unknown


def render(rows: list) -> str:
    lines = ["\t".join(COLUMNS)]
    lines.extend("\t".join(str(r[c]) for c in COLUMNS) for r in rows)
    return "\n".join(lines) + "\n"


def build(one: dict, two: dict) -> list:
    """One row per label the second run holds, with the first run's fingerprint beside it."""
    out = []
    for label, row in two.items():
        first = one.get(label)
        if first is None:
            continue
        same = fingerprint(first) == fingerprint(row)
        was = {f for f in (first["changed"] or "").split(",") if f}
        now = {f for f in (row["changed"] or "").split(",") if f}
        moved = sorted(was ^ now)
        out.append({
            "label": label, "klass": row["klass"],
            "reproduces": "yes" if same else "no",
            "class_of_difference": "-" if same else CENSUS.get(label, "UNCLASSIFIED"),
            "fields": "-" if same else (",".join(moved) or "same fields, different values"),
            # The first run's fingerprint, always: it is the record of a measurement taken at a
            # moment, and it is what `--check` compares the committed reference against.
            "run_one_digest": fingerprint(first),
            # The full observable only where they differ, so the difference is readable.
            "run_one_obs": "-" if same else first["obs"],
        })
    return out


def report(census: list) -> str:
    differs, agrees, unknown = audit(census)
    out = [f"cell-reproducibility: {len(agrees)} of {len(census)} rows of "
           f"docs/wayfinder/command-effects.tsv reproduce their observable across two full sweeps "
           f"of specimen a in separate JVMs; {len(differs)} do not.", ""]
    for name, n in collections.Counter(e["class_of_difference"] for e in differs).most_common():
        out.append(f"  {name}  ({n})")
        out.append(f"      {CLASSES.get(name, 'NAMED BY NO CLASS')}")
        for entry in differs:
            if entry["class_of_difference"] == name:
                out.append(f"        {entry['label']:<26} {entry['fields'][:52]}")
        out.append("")
    if unknown:
        out.append(f"  named here and absent from the reference: {unknown}")
        out.append("")
    out.append("a row absent from this census is not certified stable: two runs bound the")
    out.append("population from below, and `tools/cause_bounds.py` bounds it from above -- per")
    out.append("cause, from the tables that already exist. Neither is a certificate.")
    return "\n".join(out)


def findings(census: list | None = None) -> list:
    census = load() if census is None else census
    differs, agrees, unknown = audit(census)
    bad = []
    for label in unknown:
        bad.append(f"MISSING ROW: the census names {label!r} and the reference does not hold it")
    live = {e["label"] for e in differs}
    for label in sorted(set(CENSUS) - live):
        bad.append(f"NOW REPRODUCES: CENSUS names {label!r} and the two runs agree on it. If a "
                   f"harness change earned that, delete the entry and say which.")
    for entry in census:
        declared = entry["reproduces"] == "yes"
        if declared != (entry in agrees):
            bad.append(f"MOVED: {entry['label']!r} is recorded as "
                       f"{'reproducing' if declared else 'not reproducing'} and the committed "
                       f"reference says otherwise. Re-run --write and say what changed.")
        if declared and entry["class_of_difference"] != "-":
            bad.append(f"{entry['label']!r} reproduces and still carries a class of difference")
        if not declared and entry["class_of_difference"] not in CLASSES:
            bad.append(f"UNCLASSIFIED: {entry['label']!r} does not reproduce and its class "
                       f"{entry['class_of_difference']!r} is not in CLASSES. Read the difference "
                       f"and name it, or the census is a subset of itself.")
    for name in sorted(CLASSES):
        if name not in set(CENSUS.values()):
            bad.append(f"DEAD CLASS: CLASSES names {name!r} and no row claims it")
    return bad


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", metavar="RUN_ONE",
                        help="build the census from a first-run half of specimen a")
    parser.add_argument("--check", action="store_true",
                        help="the committed census still holds against the committed reference")
    args = parser.parse_args(argv)

    if args.write:
        first = pathlib.Path(args.write)
        if not first.exists():
            print(f"REFUSING: {first} does not exist")
            return 1
        rows = build(read(first), read(RUN_TWO))
        with open(ASSET, "w", encoding="utf-8", newline="\n") as _fh:
            _fh.write(render(rows))
        n = sum(1 for r in rows if r["reproduces"] == "no")
        print(f"wrote {ASSET.relative_to(ROOT).as_posix()}  ({len(rows)} rows, {n} differing)")
        return 0

    if not ASSET.exists():
        print(f"REFUSING: no census at {ASSET.name}; run --write with a first-run table")
        return 1
    census = load()
    print(report(census))
    if args.check:
        bad = findings(census)
        for line in bad:
            print(f"  FAIL  {line}")
        print(f"\n{len(bad)} finding(s)")
        print("NOT checked, and not checkable by any query over these tables: whether a *class* is "
              "right. Telling `the network` from `a file this row wrote` takes reading the row, "
              "which is why that column is authored.")
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
