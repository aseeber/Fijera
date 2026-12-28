"""What a build ticket asserts for a cell that is a sample -- #188, and the unit is the TERM.

    python tools/sampled_cells.py            # the report
    python tools/sampled_cells.py --write    # write docs/wayfinder/sampled-cells.tsv
    python tools/sampled_cells.py --check    # the ruling still holds
    python tools/sampled_cells.py --terms    # the term-level diff, run one against run two
    python tools/sampled_cells.py --literals # the values no file in the tree may assert

`cell_reproducibility` measured which rows of `docs/wayfinder/command-effects.tsv` cannot be
measured twice: two full sweeps of specimen a in separate JVMs, 406 rows reproducing their
observable and 18 not. It classes each difference and stops there, which is what
[#188](https://github.com/aseeber/PyFiji/issues/188) was raised to finish: **a build ticket
transcribing one of the 18 is transcribing one draw, and a ticket that skips the cell has no
evidence at all.** This is the ruling, and every column of it but one is derived.

THE ROW IS THE WRONG UNIT, AND THAT IS THE WHOLE ANSWER
=======================================================
The census answers one question per row -- *did this row's observable reproduce?* -- and a row's
observable is a dozen terms. Told only *"this row is a sample"*, a build ticket asserts nothing;
told *"the term `files` is a sample and the other five terms are states"*, it asserts five sixths
of the cell. So the unit here is the term.

Naming the terms costs nothing that was not already committed. The census writes `run_one_obs` in
full for every differing row, `command-effects.a.tsv` holds the second run, and both are the same
`k=before>after` encoding `command_effects_join` already parses -- anchored on a key list and
proved by re-encoding it twice, cutting at the earliest marker and at the latest. The census's own
`fields` column reads *"same fields, different values"* for 12 of the 18 because it compares the
`changed` **name sets**; every one of those 12 has its terms named here, and no cell refused a
parse.

WHICH SIDE OF THE TERM MOVED, WHICH IS NOT THE SAME QUESTION
============================================================
A term is `before>after`. So a moved term has four shapes, and they do not mean the same thing:

* **`after`** -- both runs hold the term and its after-values differ. The row's effect is a draw.
* **`precondition`** -- both runs hold the term, the **after-values are identical**, and the
  befores differ. The row's effect reproduces exactly; what moved is what it started from.
* **`appeared`** / **`vanished`** -- one run holds the term and the other does not.

**Four of the eighteen reproduce their effect**, and each is a witness of the wrong kind rather
than a row that cannot be measured. `Copy to System` puts the same `image:16x16:3cbc0a77` on the
clipboard both runs and is in the census because its *before* moved from `text:df8a414f` to
`text:404dd7b1` -- which is `CONTEXT.md`'s hundred-and-thirty-eighth caution, from
[#186](https://github.com/aseeber/PyFiji/issues/186), one level up: the census compared a delta
where the value was what it wanted. The other three are the `GelAnalyzer` rows, whose observable
is byte-identical across the two runs -- empty -- and whose **outcome** moved. That is the
hundred-and-fortieth caution: a fingerprint over a tuple cannot say which member moved, and
`cell_reproducibility.fingerprint` is a digest of `outcome + obs`.

THE TIER IS AT RISK FOR TEN ROWS, AND THE TWO WAYS ARE DIFFERENT
================================================================
ADR 0014 charges evidence against the tier and `command_effects_join.join` computes the tier from
the **after** side: `invariant` iff the two specimens' `after` cells agree over the union of their
changed names. So a tier is a coin two ways, and both are derivable:

1. **A drawn term decides it.** Drop the terms whose after side is a draw and ask whether anything
   is left that made the two halves disagree. `ZIP...` is decided by `files` alone and `files` is
   a draw, so its `specimen-dependent` is a coin; `Jpeg...` differs on five more terms and none of
   them is a draw, so its tier survives the same defect.
2. **The outcome crosses the tier gate.** `TIERED` gates on the outcome, so a row that read
   `TIMED OUT` on one run and `OK` on the other would have had **no tier at all** had the other
   draw landed. Run one's outcome is not committed as a string -- but the census's digest is over
   `outcome + "\\x00" + obs`, `obs` is committed in full, and the outcome vocabulary has six
   members, so the digest inverts. It inverts **uniquely for all 18**, and it says
   `Cache Sample Images ` and the three `GelAnalyzer` rows crossed the gate.

**Ten of the eighteen carry a tier that is a coin, seven carry one that survives, one has none.**
`Copy to System` is in the seven, and only because the tier reads the after side -- on the whole
term it looks at risk and is not.

WHY THE TIER IS RECORDED AND NOT WITHHELD
=========================================
#188 offered withholding the tier for a row in this census, and called it the sharpest option and
the most disruptive. It is refused, on the measurement: it would erase a tier that **survives** for
7 of the 18, and put a third value in a column every reader in this repo branches on to say
something a column beside it says better. The reference already withholds a tier -- six rows carry
the empty string, and the rule is the outcome rather than the reproducibility -- so the third value
exists and its meaning is taken. This is #186's remedy at one more level: a channel that cannot be
closed is **recorded at the reader**, and so is a tier that cannot be trusted.

FIVE DISCHARGES FOR EIGHT CLASSES
=================================
#188 asked how many answers the eight classes need and said finding out was most of the work. It is
five, and the split is not by class -- it is by **whose sample it is**. The class names the channel
the difference came through; it is silent on whether the row or the instrument drew, and the
discharge follows the owner. `a channel outside the JVM` holds both `Copy to System`, whose effect
reproduces, and `Home`, which never touches the clipboard at all -- the *harness's* probe of it
threw `IllegalStateException` on one run. Same class, same term, opposite discharges.

WHAT CANNOT BE MADE REPRODUCIBLE, DERIVED FROM THE TREE
=======================================================
#188 named three candidates as tractable. Two are answered here without a launch:

* **Seed the `Random`.** The hook exists and **ij1 already uses it, in the one place it wants a
  repeatable draw**, which is what settles this. `ImageProcessor.setRandomSeed` has two callers in
  the 1.54p tree: `ij/macro/Functions.java`, inside `random("seed", n)`, and
  `ij/plugin/Benchmark.java:41-43`, which seeds `12345`, creates its 16-bit noise image, and
  clears the seed again. `Benchmark` is a row of this reference, it reads **`invariant`**, and it
  is absent from the census -- so a row whose pixels are pseudo-random and whose cell reproduces
  exists, and it reproduces because ij1 seeded it. ij1 does not seed the three `Noise` rows, and
  `noise()` clears the seed after one use (`seed = Double.NaN`) so it could not cover a stack
  anyway. `SaltAndPepper` has no seed path at all -- `Random r = new Random()` is a field
  initialiser. **So a port that seeded these rows would be unfaithful**, and the discharge is the
  faithful answer rather than a workaround.

  A bare grep for `setRandomSeed` reads three files, and the third is a false positive worth
  naming rather than silently dropping: `ij/measure/Minimizer.java:356` declares a method of its
  own by that name and never calls this one. `seed_callers()` asks for the qualified call.
* **Normalise the clipboard.** Already refused twice -- #156 put it to the human and the human
  refused, #178 measured it unreliable -- and now measured **unnecessary**: `Copy to System`'s
  after side reproduces, and `Home`'s difference is the probe rather than the channel.

The third, draining the window-focus race before the snapshot, is a harness change this cannot
measure offline. It is left open and it is not on the critical path: `Orthogonal Views`' tier
survives.

THE RATCHET, AND WHY IT IS NOT A GREP FOR EVERY DRAWN VALUE
===========================================================
#188 asks that a build ticket asserting one of these cells be told by something that runs. A cell's
value is a literal -- an 8-hex digest -- so the check is a grep, and the whole design is which
literals it may look for.

Every drawn value is 32 literals and grepping for them hits 957 lines, because `249b9eb4` is the
specimen and `ff14f723` is `o.tif` and `e3b0c442` is the digest of the empty string. Subtracting
every value that is also a state elsewhere in the reference leaves 19 and **two live hits**, and
both are legitimate: `tests/test_import_url.py` and `tools/url_open_survey.py` name `URL...`'s
`img.px=f4413661`, which a running Fiji computed from its own download and which PyFiji's decode of
the bytes reproduces. That is the strongest assertion in this file's subject matter, and a check
that flagged it would be switched off -- `claim_audit`'s docstring already priced that failure.

So the population the ratchet looks for is the drawn values of the rows whose discharge is `the
argument at the boundary` **only**. `URL...` is not one of them: the network decides *whether* that
row runs, not what it produces, and its discharge is `the cell, and it is already corroborated`.

WHAT THIS DOES NOT DO
=====================
Bound the census from above, and the obvious tightening is refused **by measurement**: most of the
specimen-dependent rows have a tier decided only by terms this census proves are a draw *on some
other row*, because `img.px` moving under `Add Noise` says nothing about `img.px` moving under
`Smooth`. The risk is carried by the cause and a cause is a property of the arm, not of the term,
so a per-term watchlist would flag most of the table and mean nothing. `loose_screen()` is the
figure and the report prints it -- this paragraph does not name it, which is the
hundred-and-first caution applied to the one number the argument turns on.

**`tools/cause_bounds.py` DOES bound it, and it is the sentence above taken at its word rather
than a contradiction of it.** [#220](https://github.com/aseeber/PyFiji/issues/220) built the
per-cause screen this paragraph says a per-term one cannot be: eight candidate populations, each
derived from a committed table or from the pinned tree, each narrowed by a predicate over the
**arm**. `loose_screen()`'s refusal is why that is the only shape that could have worked.

Two of its findings reach this file rather than only that one. **The ceiling is low**: three of
the eight predicates keep exactly the rows the census caught and nothing more, so most of the 18 are
not a sample of a larger population -- they are close to the population. And the discharge
vocabulary was **not** extended to cover the rows the predicates keep and two runs missed. #220
weighed that and refused it: a discharge says *what to assert instead*, every one of the five is
grounded in something the two runs measured about that row, and an unwitnessed row has no such
thing. `cause-bounds.tsv`'s `missed_labels` column is where those rows are named, and a build
ticket reading a cell of one of them is told it is **unwitnessed** rather than handed a discharge
that would be a reading dressed as a measurement.
"""
from __future__ import annotations

import argparse
import collections
import csv
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import cell_reproducibility as census_mod
import command_effects_join as join

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"

#: The committed second run of specimen a, and the b half the tier is computed against.
HALF_A = WAYFINDER / "command-effects.a.tsv"
HALF_B = WAYFINDER / "command-effects.b.tsv"
JOINED = WAYFINDER / "command-effects.tsv"
ASSET = WAYFINDER / "sampled-cells.tsv"

#: The pinned ij1 source, for the two derivations that read it. Absent in a sandbox, which is
#: why both clauses that use it are marked unfireable rather than silently passing.
TREE = ROOT / "build" / "ij1src" / "ImageJ-1.54p"

COLUMNS = ("label", "klass", "class_of_difference", "run_one_outcome", "terms",
           "tier_verdict", "tier_note", "discharge", "instead")

#: `command_effects.js`'s own vocabulary for the `outcome` column, which is what makes run one's
#: outcome recoverable: the census's digest is over `outcome + "\x00" + obs` and `obs` is
#: committed, so six candidates are six digests and the match is unique or it is a finding.
OUTCOMES = ("OK", "THREW", "NO INSTRUMENT", "NOT RUN", "TIMED OUT", "CONTROL")

#: Which side of a `before>after` term moved. Derived per term, never authored.
SIDES = ("after", "precondition", "appeared", "vanished")

#: The closed discharge vocabulary. Five values for #188's eight classes, and the split is by
#: **whose sample it is** rather than by the channel -- see the header. Order is the order the
#: report groups them in, cheapest evidence last.
DISCHARGES = (
    # No value is assertable, so assert what #156 ruled for the twelve rows whose effect leaves
    # the JVM: the argument handed the boundary, plus the citation. The cell is not evidence.
    "the argument at the boundary",
    # The moved term is the harness's own probe, or a race it lost. The row's other terms are
    # states and a build ticket asserts every one of them, excluding the named term BY NAME.
    "the row's other terms",
    # The term's after side reproduces and its before moved. Assert the after-value.
    "the after-value",
    # There is no cell, or the outcome itself is the draw. A mechanism ticket owns it and is named.
    "nothing until a mechanism lands",
    # The draw is whether the row runs at all; what it produces is deterministic AND has already
    # been reproduced by a second computation. Assert the cell, and cite the test that does.
    "the cell, and it is already corroborated",
)

#: Per row: `(discharge, instead)`. **The only authored thing in this file**, and authored for the
#: same reason `empty_cells.RULINGS` and `cell_reproducibility.CENSUS` are: no query over these
#: tables can tell the harness's draw from the row's. `--check` holds the vocabulary closed and
#: every derived column beside it recomputed, which is the same admission at the same seam.
RULINGS: dict[str, tuple[str, str]] = {
    "Cache Sample Images ": (
        "the argument at the boundary",
        "assert the fetch, not the cell: the row walks the sample list and writes each file, and "
        "whether the box has `imagej.net` decides what the cell records -- run one spent 308 s on "
        "connect timeouts and came back `TIMED OUT` with a MessageDialog and a Log window. #186 "
        "measured the other half of this row and it is why the committed cell is EMPTY: the "
        "directory has a fixed point, so a warm cache makes the row's own write a no-op on "
        "content while every mtime moves. Assert the 36 names and the write, and never a digest "
        "of the directory."),
    "URL...": (
        "the cell, and it is already corroborated",
        "assert the whole cell as committed. The network decides WHETHER this row runs -- run one "
        "opened nothing, so 21 terms appeared or vanished at once -- and not what it produces. "
        "`img.px=f4413661` and `img.lut=256:fbb5900f` were computed inside a running Fiji from "
        "its own download and `tests/test_import_url.py` reproduces both from the bytes, which is "
        "a second computation of a deterministic function rather than a second reading of one "
        "draw. What a ticket may NOT assert is that the row succeeds."),
    "ZIP...": (
        "the argument at the boundary",
        "assert the `ZipOutputStream` write and its entry name, not `files`: a ZIP stores a "
        "modification time, so the digest moves with no pixel changing. The tier is a coin here "
        "and not for `Jpeg...`, which differs on five more terms."),
    "Jpeg...": (
        "the argument at the boundary",
        "assert the encoder call and its quality argument, not `files`: run one left "
        "`o.tif.temp` at 224 bytes and run two `o.tif` at 1953, so the filename is a race and not "
        "only the bytes. The row's OTHER five terms -- `titles`, `front`, `img.title`, "
        "`img.chg`, `img.fi` -- are states, and the tier survives on them."),
    "FITS...": (
        "the argument at the boundary",
        "assert the header the writer emits and the pixel order, not `files`. Same shape as "
        "`ZIP...`, and the tier is a coin for the same reason: `files` is the only term that "
        "made the two specimens disagree."),
    "Copy to System": (
        "the after-value",
        "assert the after-value -- `image:16x16:3cbc0a77`, identical on both runs -- and never "
        "the term. This row's effect REPRODUCES; the census holds it because the clipboard's "
        "prior contents moved between the two launches, which is what #186 ruled recorded rather "
        "than reset. The tier survives, and it survives because the tier reads the after side."),
    "Home": (
        "the row's other terms",
        "assert the row's other terms and exclude `sysclip` by name. This row opens a file "
        "browser on the user's home directory and never touches the clipboard: `sysclip` is the "
        "HARNESS's probe of it, and reading the Windows clipboard threw "
        "`IllegalStateException` on one of the two runs. The row is already `NO INSTRUMENT` and "
        "#156 owns its discharge; the census entry is about the witness."),
    "Add Noise": (
        "the argument at the boundary",
        "assert the call and the standard deviation, not `img.px`. Seeding is not available: "
        "`ImageProcessor.setRandomSeed` has one caller in the tree and it is the macro "
        "interpreter, which is the fork the reference does not measure. The tier survives on "
        "`img.dmin`, `img.dmax` and `img.thr`, none of which is a draw."),
    "Add Specified Noise...": (
        "the argument at the boundary",
        "as `Add Noise`, with the dialog's standard deviation asserted as the argument. The tier "
        "survives on the same three terms."),
    "Salt and Pepper": (
        "the argument at the boundary",
        "assert the call and the 0.05 fraction, not `img.px`. This one cannot be seeded even "
        "through the macro arm -- `SaltAndPepper.r` is a field initialiser -- so the discharge is "
        "the whole answer. The tier survives on `log`, `threw` and `wins`."),
    "Capture Screen": (
        "the argument at the boundary",
        "assert the `Robot.createScreenCapture` call and the bounds it is given, not `img.px`: "
        "the row digests whatever was on the screen. The tier is a coin -- `img.px` is the only "
        "term that made the two specimens disagree, and it is a draw."),
    "Capture Delayed...": (
        "the argument at the boundary",
        "as `Capture Screen`, plus the delay. Eight terms moved and four of them appeared, "
        "because a Results window that was open on one run was not on the other. The tier is a "
        "coin."),
    "Plot Lanes": (
        "nothing until a mechanism lands",
        "assert nothing about the cell, and cite "
        "[#187](https://github.com/aseeber/PyFiji/issues/187). The observable is byte-identical "
        "across the two runs -- empty -- and the OUTCOME moved: `TIMED OUT` on run one, `OK` on "
        "run two. So the cell is not a sample and there is no cell; what is a sample is whether "
        "the modal `IJ.showMessage` the dismisser cannot see blocks the command thread. Its "
        "`invariant` tier is a coin through the gate rather than through a term."),
    "Re-plot Lanes": (
        "nothing until a mechanism lands",
        "as `Plot Lanes`, same three-way finding and the same ticket."),
    "Label Peaks": (
        "nothing until a mechanism lands",
        "as `Plot Lanes`, same three-way finding and the same ticket."),
    "Orthogonal Views": (
        "the row's other terms",
        "assert `titles` and the row's other states, and exclude `front`, `img.w`, `img.h`, "
        "`img.ovl`, `img.px`, `img.title` and `img.win` by name. The row opens YZ and XZ and a "
        "different one led each run, so the difference surfaces as `img.w` against `img.h` and "
        "reads exactly like a measurement of the specimen. The tier SURVIVES, on `titles`, which "
        "is why the focus-drain fix #188 floated is not on the critical path."),
    "*Tile": (
        "the row's other terms",
        "assert `img.win` and exclude `undo`. `undo` appeared on run two as `1>0` and was absent "
        "on run one, which is whether `Undo` had been cleared when the snapshot was taken -- the "
        "harness's own state, not this row's. The tier survives on `img.win`."),
    "Start Animation [\\]": (
        "nothing until a mechanism lands",
        "assert nothing: the row runs until the per-command timeout stops it, so `img.slice` "
        "records how far it got -- slice 4 on one run and 5 on the other. Its outcome REPRODUCES "
        "(`TIMED OUT` both runs), which is the mirror of the `GelAnalyzer` three, and the "
        "reference already withholds its tier. A build ticket owes it a mechanism for driving an "
        "animation, not a cell."),
}

#: The counts this ruling stands on, pinned so a re-run that moved one fails loudly rather than
#: reporting a different number in the same sentence -- `CONTEXT.md`'s ninety-fourth caution.
PINS = {
    "population": 18,       # rows of the census that do not reproduce
    "terms_named": 12,      # of those, the ones whose terms the census left as "same fields"
    "effect_reproduces": 4, # Copy to System, and the three GelAnalyzer rows
    "gate_crossers": 4,     # rows whose OUTCOME moved across `TIERED`
    "coin": 10,             # tiers a draw could have flipped
    "survives": 7,          # tiers that survive the row's own irreproducibility
    "withheld": 1,          # tiers the reference does not compute at all
    "literals": 15,         # values no file may assert (boundary rows, states subtracted)
}

#: The callers of the seed hook, derived rather than read. Absent from a sandbox with no tree.
#: Two, and the second is the argument: `Benchmark` seeds 12345 for its own noise image, so ij1
#: reaches for reproducibility exactly where it wants it and does not on the three `Noise` rows.
SEED_HOOK = ("ij/macro/Functions.java", "ij/plugin/Benchmark.java")

#: The bare-name grep's false positive, named rather than silently excluded: this file declares a
#: `setRandomSeed` of its own and never calls `ImageProcessor`'s.
SEED_HOMONYM = "ij/measure/Minimizer.java"

#: The counter-example, and it is a row of this reference rather than an argument: pseudo-random
#: pixels, a seeded draw, an `invariant` tier, and absent from the census.
BENCHMARK = "Benchmark"

#: The two live hits the whole-drawn-value grep produces, both legitimate -- kept so the argument
#: in the header stays falsifiable rather than becoming a story about a check nobody ran.
CORROBORATED = ("tests/test_import_url.py", "tools/url_open_survey.py")

HEX = re.compile(r"\b[0-9a-f]{8}\b")


# ------------------------------------------------------------------ reading the committed halves

def _read(path: pathlib.Path) -> dict:
    with open(path, encoding="utf-8", newline="") as handle:
        return {r["label"]: r for r in csv.DictReader(handle, delimiter="\t")}


def half_a() -> dict:
    return _read(HALF_A)


def joined_rows() -> dict:
    return _read(JOINED)


def census() -> dict:
    """The non-reproducing entries of `cell-reproducibility.tsv`, by label."""
    return {e["label"]: e for e in census_mod.load() if e["reproduces"] == "no"}


def keys_of(cell: str) -> list:
    """The ordered key list a cell was written with, derived from the cell itself.

    `command_effects_join.parse_terms` needs the writer's key list to anchor on, and the raw
    half's `changed` column is that list for the second run -- but run one's `changed` is not
    committed, only its `obs`. So the list is recovered by asking which keys carry a marker in
    the cell, in `ALL_KEYS` order, which is the order the writer walked. The recovery is not
    trusted: `parse_terms` re-encodes the decomposition twice, cutting at the earliest marker and
    at the latest, so a wrong list raises rather than returning a plausible field map.
    """
    if cell in ("-", ""):
        return []
    return [k for k in join.ALL_KEYS if cell.startswith(k + "=") or ("; " + k + "=") in cell]


def terms(cell: str, where: str) -> dict:
    return join.parse_terms(cell, keys_of(cell), where)


def after_of(key: str, value: str) -> str:
    """The after side of a term. A pseudo-field has no before side -- `compare` writes it whole."""
    if key in join.PSEUDO:
        return value
    return value.split(">", 1)[1] if ">" in value else value


def before_of(key: str, value: str):
    if key in join.PSEUDO:
        return None
    return value.split(">", 1)[0] if ">" in value else None


# ------------------------------------------------------------------------------ the derivations

def sides(label: str, entry: dict, two: dict) -> dict:
    """`{term: side}` for every term that moved between the two runs of specimen a."""
    one = terms(entry["run_one_obs"], f"{label} [run one]")
    now = terms(two["obs"], f"{label} [run two]")
    out = {}
    for key in sorted(set(one) | set(now)):
        if one.get(key) == now.get(key):
            continue
        if key not in one:
            out[key] = "appeared"
        elif key not in now:
            out[key] = "vanished"
        elif after_of(key, one[key]) != after_of(key, now[key]):
            out[key] = "after"
        elif before_of(key, one[key]) != before_of(key, now[key]):
            out[key] = "precondition"
        else:  # pragma: no cover - the two comparisons above are exhaustive over a moved term
            out[key] = "UNCLASSIFIED"
    return out


def drawn(side_map: dict) -> set:
    """The terms whose AFTER side is a draw -- the only ones a tier can be a coin on.

    A `precondition` move cannot reach the tier: `join` compares the two halves' `after` cells.
    """
    return {k for k, s in side_map.items() if s != "precondition"}


def run_one_outcome(entry: dict) -> str:
    """Run one's outcome, recovered by inverting the census's digest over `OUTCOMES`.

    The digest is `sha256(outcome + "\\x00" + obs)[:16]` and `obs` is committed in full for a
    differing row, so six candidates give six digests. Raises when the match is not unique --
    which would mean the census's fingerprint had changed shape under this reader.
    """
    hits = [o for o in OUTCOMES
            if census_mod.digest(o + "\x00" + entry["run_one_obs"]) == entry["run_one_digest"]]
    if len(hits) != 1:
        raise join.Refusal(f"{entry['label']!r}: run one's outcome does not invert uniquely "
                           f"from the committed digest -- {hits or 'no candidate matched'}")
    return hits[0]


def crossed_the_gate(entry: dict, two: dict) -> bool:
    """Did the outcome move from one side of `TIERED` to the other between the two runs?"""
    one = run_one_outcome(entry)
    return (one in join.TIERED) != (two["outcome"] in join.TIERED)


def tier_verdict(label: str, entry: dict, two: dict, row: dict) -> tuple:
    """`(verdict, note)` -- whether a draw could have moved this row's committed tier."""
    side_map = sides(label, entry, two)
    draw = drawn(side_map)
    if not row["tier"]:
        return "withheld", "the reference computes no tier: the outcome is not a measurement"
    if crossed_the_gate(entry, two):
        return "a coin", (f"the outcome moved {run_one_outcome(entry)} -> {two['outcome']}, "
                          f"across the gate that decides whether a tier is computed at all")
    ta = terms(row["after_a"], f"{label} [a]")
    tb = terms(row["after_b"], f"{label} [b]")
    decided = [k for k in sorted(set(ta) | set(tb)) if ta.get(k) != tb.get(k)]
    if row["tier"] == "invariant":
        if draw:
            return "a coin", ("the two halves agree, and a draw on " +
                              ",".join(sorted(draw)) + " could have made them disagree")
        return "survives", "nothing about this row is a draw on the after side"
    residue = [k for k in decided if k not in draw]
    if residue:
        return "survives", "decided by " + ",".join(residue) + ", none of them a draw"
    return "a coin", "decided only by " + ",".join(decided) + ", each of them a draw"


# ------------------------------------------------------------------------- the literals ratchet

def state_values(skip: set) -> set:
    """Every 8-hex value the reference carries on a row this census does not call irreproducible.

    Subtracted from the drawn values, because `249b9eb4` is the specimen and `ff14f723` is
    `o.tif`: a value that is somewhere a state is not a literal anybody may be told not to write.
    """
    out = set()
    for path in (HALF_A, HALF_B):
        for label, row in _read(path).items():
            if label in skip:
                continue
            for column in ("obs", "after_all"):
                out.update(HEX.findall(row[column]))
    return out


def literals(rows: list | None = None) -> dict:
    """`{value: [labels]}` -- the drawn values of boundary rows, with every state subtracted."""
    rows = build() if rows is None else rows
    entries, two = census(), half_a()
    boundary = [r["label"] for r in rows
                if r["discharge"] == "the argument at the boundary"]
    keep = state_values(set(entries))
    out = collections.defaultdict(list)
    for label in boundary:
        side_map = sides(label, entries[label], two[label])
        one = terms(entries[label]["run_one_obs"], label)
        now = terms(two[label]["obs"], label)
        for key in side_map:
            for source in (one, now):
                if key not in source:
                    continue
                for value in HEX.findall(after_of(key, source[key])):
                    if value not in keep:
                        out[value].append(f"{label}/{key}")
    return {v: sorted(set(w)) for v, w in sorted(out.items())}


def spelled(values: dict | None = None) -> list:
    """`[(path, line, value)]` -- where the tree spells a literal no file may assert."""
    values = literals() if values is None else values
    if not values:
        return []
    pat = re.compile("|".join(re.escape(v) for v in sorted(values)))
    bpat = re.compile(b"|".join(re.escape(v.encode("utf-8")) for v in sorted(values)))
    out = []
    for top in ("src", "tests", "tools"):
        for dirpath, dirnames, filenames in os.walk(ROOT / top):
            dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
            for name in sorted(filenames):
                if name.endswith((".pyc", ".pyo")):
                    continue
                path = pathlib.Path(dirpath) / name
                try:
                    raw = path.read_bytes()
                except OSError:
                    continue
                if b"\x00" in raw or not bpat.search(raw):
                    continue                       # `grep -I`: binary or no hit
                content = raw.decode("utf-8", errors="replace")
                rel = path.relative_to(ROOT).as_posix()
                for lineno, text in enumerate(content.split("\n"), 1):
                    text = text.rstrip("\r")
                    if pat.search(text):
                        for value in values:
                            if value in text:
                                out.append((rel, str(lineno), value))
    return out


def loose_screen() -> tuple:
    """`(flagged, specimen_dependent)` for the screen this module refuses.

    The refusal is the strongest claim in the header, so it is computed rather than written: how
    many `specimen-dependent` rows OUTSIDE the census have a tier decided only by terms that are a
    draw on some row INSIDE it. A term name is not a cause -- `img.px` moving under `Add Noise`
    says nothing about `img.px` moving under `Smooth` -- and this is the number that says so.
    """
    entries, two, rows = census(), half_a(), joined_rows()
    drawn_terms = set()
    for label, entry in entries.items():
        drawn_terms |= drawn(sides(label, entry, two[label]))
    flagged = pool = 0
    for label, row in rows.items():
        if row["tier"] != "specimen-dependent":
            continue
        pool += 1                      # the denominator is the whole tier, census rows included
        if label in entries:
            continue                   # the numerator is what the screen would ADD to the census
        ta = terms(row["after_a"], f"{label} [a]")
        tb = terms(row["after_b"], f"{label} [b]")
        decided = [k for k in set(ta) | set(tb) if ta.get(k) != tb.get(k)]
        if decided and all(k in drawn_terms for k in decided):
            flagged += 1
    return flagged, pool


# ------------------------------------------------------------------- the tree-side derivations

def seed_callers(bare: bool = False) -> list:
    """Every file in the pinned tree that calls `ImageProcessor.setRandomSeed`.

    Derived, because the refusal of #188's *"seed the Random"* rests on which two arms reach the
    hook. `bare=True` greps the unqualified name instead, which is how `SEED_HOMONYM` stays a
    named false positive rather than a silent exclusion -- the trap #219 spells out for `props`.
    """
    if not TREE.exists():
        return []
    ij_dir = TREE / "ij"
    if not ij_dir.exists():
        return []
    needle = b"setRandomSeed" if bare else b"ImageProcessor.setRandomSeed"
    out = []
    for dirpath, dirnames, filenames in os.walk(ij_dir):
        dirnames.sort()
        for name in sorted(filenames):
            path = pathlib.Path(dirpath) / name
            try:
                raw = path.read_bytes()
            except OSError:
                continue
            if b"\x00" in raw:
                continue
            if needle in raw:
                out.append(path.relative_to(TREE).as_posix())
    return sorted(p for p in out if not p.endswith("ij/process/ImageProcessor.java"))


def salt_has_no_seed() -> bool:
    """`SaltAndPepper`'s `Random` is a field initialiser with no seed path at all."""
    path = TREE / "ij" / "plugin" / "filter" / "SaltAndPepper.java"
    if not path.exists():
        return True
    source = path.read_text(encoding="utf-8", errors="replace")
    return "Random r = new Random();" in source and "setSeed" not in source


# ------------------------------------------------------------------------------- the asset

def build() -> list:
    """One row per non-reproducing cell: everything derived but `discharge` and `instead`."""
    entries, two, rows = census(), half_a(), joined_rows()
    out = []
    for label, entry in entries.items():
        side_map = sides(label, entry, two[label])
        verdict, note = tier_verdict(label, entry, two[label], rows[label])
        discharge, instead = RULINGS.get(label, ("UNRULED", ""))
        out.append({
            "label": label,
            "klass": entry["klass"],
            "class_of_difference": entry["class_of_difference"],
            "run_one_outcome": run_one_outcome(entry),
            "terms": ",".join(f"{k}:{s}" for k, s in sorted(side_map.items())) or "-",
            "tier_verdict": verdict,
            "tier_note": note,
            "discharge": discharge,
            "instead": instead,
        })
    return out


def render(rows: list) -> str:
    lines = ["\t".join(COLUMNS)]
    lines.extend("\t".join(str(r[c]) for c in COLUMNS) for r in rows)
    return "\n".join(lines) + "\n"


def committed() -> str:
    if not ASSET.exists():
        return ""
    with open(ASSET, encoding="utf-8", newline="") as _fh:
        return _fh.read()


def write() -> str:
    text = render(build())
    with open(ASSET, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write(text)
    return text


# ------------------------------------------------------------------------------- the report

def counts(rows: list | None = None) -> dict:
    rows = build() if rows is None else rows
    entries, two = census(), half_a()
    named = sum(1 for e in entries.values()
                if e["fields"] == "same fields, different values")
    # An empty side map is the after side reproducing too -- the three `GelAnalyzer` rows moved
    # nothing at all in their observable -- so the test is `drawn()` rather than `all()`.
    reproduces = sum(1 for r in rows
                     if not drawn(sides(r["label"], entries[r["label"]], two[r["label"]])))
    by = collections.Counter(r["tier_verdict"] for r in rows)
    return {
        "population": len(rows),
        "terms_named": named,
        "effect_reproduces": reproduces,
        "gate_crossers": sum(1 for lab, e in entries.items()
                             if crossed_the_gate(e, two[lab])),
        "coin": by["a coin"],
        "survives": by["survives"],
        "withheld": by["withheld"],
        "literals": len(literals(rows)),
    }


def report(rows: list | None = None) -> str:
    rows = build() if rows is None else rows
    got = counts(rows)
    out = [f"sampled-cells: {got['population']} cells of "
           f"docs/wayfinder/command-effects.tsv are a sample rather than a state, ruled by term. "
           f"{got['coin']} carry a tier a draw could have flipped, {got['survives']} a tier that "
           f"survives, {got['withheld']} no tier at all.", ""]
    for discharge in DISCHARGES:
        mine = [r for r in rows if r["discharge"] == discharge]
        out.append(f"  {discharge}  ({len(mine)})")
        for row in mine:
            out.append(f"      {row['label']:<24} {row['tier_verdict']:<9} {row['terms'][:44]}")
        out.append("")
    out.append("  the effect reproduces and the census holds the row anyway:")
    entries, two = census(), half_a()
    for row in rows:
        side_map = sides(row["label"], entries[row["label"]], two[row["label"]])
        if not side_map:
            out.append(f"      {row['label']:<24} the obs is byte-identical; the OUTCOME moved "
                       f"{row['run_one_outcome']} -> {two[row['label']]['outcome']}")
        elif all(s == "precondition" for s in side_map.values()):
            out.append(f"      {row['label']:<24} the after side is identical; the precondition "
                       f"moved on {','.join(sorted(side_map))}")
    out.append("")
    out.append(f"  values no file may assert: {got['literals']}")
    hits = spelled()
    out.append(f"  files spelling one: {len(hits)}")
    out.append("")
    flagged, pool = loose_screen()
    out.append("a row absent from this ruling is not certified stable, and the census cannot be")
    out.append(f"bounded from above by term name: {flagged} of the {pool} specimen-dependent rows")
    out.append("have a tier decided only by terms that are a draw on SOME OTHER row, which means")
    out.append(f"nothing. That is {100 * flagged // pool}% of the tier, and a check flagging that")
    out.append("many gets switched off.")
    return "\n".join(out)


def terms_text() -> str:
    """The term-level diff, run one against run two, which is what the census left unnamed."""
    entries, two = census(), half_a()
    out = [f"{'label':<24} {'side':<13} terms", "-" * 92]
    for label, entry in entries.items():
        side_map = sides(label, entry, two[label])
        if not side_map:
            out.append(f"{label:<24} {'outcome':<13} the obs is identical; the outcome moved "
                       f"{run_one_outcome(entry)} -> {two[label]['outcome']}")
            continue
        for side in SIDES:
            mine = [k for k, s in side_map.items() if s == side]
            if mine:
                out.append(f"{label:<24} {side:<13} {','.join(mine)}")
    return "\n".join(out)


def literals_text() -> str:
    values = literals()
    out = [f"{len(values)} values are a draw on a boundary row and a state nowhere in the "
           f"reference:", ""]
    for value, where in values.items():
        out.append(f"  {value}  {', '.join(where)}")
    out.append("")
    hits = spelled(values)
    out.append(f"{len(hits)} file(s) in src/ tests/ tools/ spell one:")
    for path, number, value in hits:
        out.append(f"  {path}:{number}  {value}")
    return "\n".join(out)


# ------------------------------------------------------------------------------- the findings

def findings(rows: list | None = None) -> list:
    rows = build() if rows is None else rows
    entries, two = census(), half_a()
    out = []

    for row in rows:
        if row["discharge"] == "UNRULED":
            out.append(f"unruled: {row['label']!r} does not reproduce and RULINGS gives it no "
                       f"discharge. Read the terms and rule, or the ruling is a subset of the "
                       f"census.")
        elif row["discharge"] not in DISCHARGES:
            out.append(f"vocabulary: {row['label']!r} carries discharge "
                       f"{row['discharge']!r}, which is not in DISCHARGES")
        if row["discharge"] != "UNRULED" and not row["instead"]:
            out.append(f"instead: {row['label']!r} has a discharge and no prose saying what to "
                       f"assert -- a discharge with no instead is a label")

    for label in sorted(set(RULINGS) - set(entries)):
        out.append(f"spare: RULINGS rules {label!r} and the census does not hold it as "
                   f"irreproducible. If a harness change earned that, delete the entry and say "
                   f"which.")

    for discharge in DISCHARGES:
        if not any(r["discharge"] == discharge for r in rows):
            out.append(f"dead: DISCHARGES names {discharge!r} and no row claims it")

    for label, entry in entries.items():
        side_map = sides(label, entry, two[label])
        for key, side in side_map.items():
            if side not in SIDES:
                out.append(f"side: {label!r}'s term {key!r} moved and no side describes it")

    # A row whose discharge is `the after-value` is claiming the effect reproduced. That claim is
    # derivable, so it is checked rather than trusted -- and the same in reverse.
    for row in rows:
        label = row["label"]
        side_map = sides(label, entries[label], two[label])
        only_pre = bool(side_map) and all(s == "precondition" for s in side_map.values())
        if row["discharge"] == "the after-value" and not only_pre:
            out.append(f"effect: {label!r} is discharged as `the after-value` and its after side "
                       f"moved on {sorted(k for k, s in side_map.items() if s != 'precondition')}")
        if row["discharge"] == "the argument at the boundary" and only_pre:
            out.append(f"boundary: {label!r} is discharged as `the argument at the boundary` and "
                       f"only its precondition moved, so a value IS assertable")

    got = counts(rows)
    for name, want in PINS.items():
        if got[name] != want:
            out.append(f"pin: {name} is {got[name]} and PINS says {want}. Say what moved.")

    for path, number, value in spelled():
        out.append(f"literal: {path}:{number} spells {value}, which is a draw on a row whose "
                   f"discharge is `the argument at the boundary`. Assert the call, not the value.")

    callers = seed_callers()
    if TREE.exists() and callers != sorted(SEED_HOOK):
        out.append(f"seed: ImageProcessor.setRandomSeed's callers in the pinned tree are "
                   f"{callers} and the refusal of #188's seeding option rests on their being "
                   f"{sorted(SEED_HOOK)}")
    if TREE.exists() and SEED_HOMONYM not in seed_callers(bare=True):
        out.append(f"homonym: {SEED_HOMONYM} no longer spells setRandomSeed, so the false "
                   f"positive this derivation names has gone and the note should go with it")
    if TREE.exists():
        bench = joined_rows().get(BENCHMARK)
        if bench is None or bench["tier"] != "invariant" or BENCHMARK in entries:
            out.append(f"counter: {BENCHMARK!r} is the counter-example the seeding refusal rests "
                       f"on -- a seeded pseudo-random row, `invariant`, absent from the census -- "
                       f"and it no longer reads that way")
    if not TREE.exists():
        out.append(f"NOTE no pinned tree at {TREE.relative_to(ROOT).as_posix()}, so the seed "
                   f"derivation did not run")  # unfireable: a NOTE, not a complaint
    if TREE.exists() and not salt_has_no_seed():
        out.append("salt: SaltAndPepper has a seed path now, so its discharge is no longer the "
                   "whole answer")

    for path in CORROBORATED:
        if not (ROOT / path).exists():
            out.append(f"corroborated: {path} is gone, and the header's argument that a "
                       f"whole-value grep would flag a legitimate assertion cites it")

    if committed() != render(rows):
        out.append("asset: docs/wayfinder/sampled-cells.tsv is not what this module derives. "
                   "Run --write and say what moved.")
    return out


def check(quiet: bool = False) -> int:
    rows = build()
    bad = findings(rows)
    if not quiet:
        for line in bad:
            print(f"  FAIL  {line}")
        print(f"\n{len(bad)} finding(s)")
        print("NOT checked: whether a DISCHARGE is right. Telling the harness's draw from the "
              "row's takes reading the row, which is why that column is authored -- the same "
              "seam, and the same admission, as `cell_reproducibility.CENSUS`.")
    return 1 if bad else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="write the ruling table")
    parser.add_argument("--check", action="store_true", help="the ruling still holds")
    parser.add_argument("--terms", action="store_true", help="the term-level diff")
    parser.add_argument("--literals", action="store_true", help="the values no file may assert")
    args = parser.parse_args(argv)

    if args.write:
        write()
        print(f"wrote {ASSET.relative_to(ROOT).as_posix()}  ({len(build())} rows)")
        return 0
    if args.terms:
        print(terms_text())
        return 0
    if args.literals:
        print(literals_text())
        return 0
    print(report())
    if args.check:
        print()
        return check()
    return 0


if __name__ == "__main__":
    sys.exit(main())
