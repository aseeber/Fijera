"""What nine empty cells record once the accessors join the snapshot -- #173's reader.

    python tools/image_census.py --check
    python tools/image_census.py --rows
    python tools/image_census.py --terms

`tools/image_census.js` is the instrument and `docs/agents/measuring.md` technique 1 is how it
runs. Four launches -- two arms crossed with two specimens -- and this reader is what says the
four tables mean one thing.

THE RULING, IN ONE SENTENCE
---------------------------
Six terms answer all nine rows; four of them are new keys and two are widenings of `img.roi` and
`img.ovl`; the widenings' blast radius lands entirely on rows they buy nothing for; the one
alternative #173 offered -- drop `roiStr`'s `type != RECTANGLE` guard -- buys nothing at all,
because both roi classes in the row return a null mask; and one of the four new keys cannot be
added without also extending `reset()`, because it lives in a static that leaks into the
178 rows after it.

WHAT WAS MEASURED THAT COULD NOT BE READ
----------------------------------------
* **Every cell is `invariant`, and that is a reading rather than a prediction.** Specimen a and
  specimen b agree on every column of both arms except `spec` and `ms`. The roi and the overlay
  are built identically for both specimens by `reset()`, so this was the expected answer -- and
  #163 spent a ticket on nine tiers that were read rather than driven, so it is measured anyway.
* **`Properties... ` moves nothing even with the widening live.** That refutes the first half of
  its own ruling, which said `img.roi` must be widened "before any cell can witness :205-283".
  The cell is empty because every write puts back what was there, not because the instrument is
  blind -- so the row is an `identity arm` and #148's move to `instrument gap` was wrong.
* **`Analyzer.drawLabels` leaks past `reset()`**, 4 launches out of 4: the control row reads `1`
  and the post-walk sentinel reads `0`. It is a private static, `true` at class init and not
  prefs-backed, and `reset()`'s `restorePrefs()` restores the in-memory `ijPrefs` Properties
  rather than any Java static. So a `drawlabels` key added to a 424-row walk would read `1` for
  rows 1-244, `1>0` on row 245, and `0` on the 178 rows after it: a column that changes once,
  mid-table, for a reason that is not the row's -- exactly the shape #172 found in
  `getWindows()` never forgetting.
* **The guard-drop alternative is refuted at the source.** `Roi(32,32,16,16).getMask()` is
  `null` and `ImageRoi(32,32,ip).getMask()` is `null`, so `roiStr` with the `type != RECTANGLE`
  guard removed would append nothing on either side of `Image to Selection...` and the cell would
  stay empty. Only the roi's **class** buys that row a cell. Measured in the `armed` arm as well,
  from the other direction: with an `OvalRoi` precondition `roi0` *does* move -- so the guard
  matters when the roi being replaced is non-rectangular, which the reference's never is.
* **`Roi.setFillColor(Color)` writes `null` into the `strokeColor` FIELD.** Not a getter that
  hides it -- the field. So a fill colour destroys a stroke colour, `img.roi` cannot see either,
  and a port that stores the two independently diverges invisibly today.
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
DOCS = REPO / "docs" / "wayfinder"

#: The four launches, keyed the way the tables are named. Two arms crossed with two specimens,
#: and neither factor may be read off the other -- see the instrument's header on #185.
ARMS = ("pristine", "armed")
SPECIMENS = ("a", "b")
LAUNCHES = tuple(f"{arm}.{spec}" for arm in ARMS for spec in SPECIMENS)

#: The nine term columns, in the order the instrument emits them. The first five are candidate
#: NEW KEYS; `roi`/`ovl` are the two WIDENINGS; `roi0`/`ovl0` are today's `roiStr`/`ovlStr`
#: verbatim, carried so the table itself says whether the widening is what buys the cell.
NEW_KEYS = ("hideovl", "drawlabels", "ovllab", "scalefit", "animate")
WIDENED = ("roi", "ovl")
TODAY = ("roi0", "ovl0")
TERMS = NEW_KEYS + WIDENED + TODAY

#: `ovllab` is the odd one out and it is worth spelling: it is a widening of `img.ovl` (the
#: Overlay's own label state) rather than a new key, but it is kept in its own column here so the
#: delta is legible. `WIDENING_KEYS` is what a re-take actually changes.
WIDENING_KEYS = {"roi": "img.roi", "ovl": "img.ovl", "ovllab": "img.ovl"}
KEY_NAMES = {"hideovl": "img.hide", "drawlabels": "img.drawlab", "scalefit": "img.fit",
             "animate": "img.anim"}

#: The nine labels with their `docs/wayfinder/command-effects.tsv` row index. `Properties... `
#: CARRIES A TRAILING SPACE: `Edit > Selection > Properties...` (`ij.plugin.Selection`) and
#: `Image > Properties...` (`ij.plugin.filter.ImageProperties`) are two different rows and the
#: corpus separates them by exactly that space. The first draft of this work drove the wrong one.
EXPECTED = (
    (112, "Properties... "),
    (123, "Image to Selection..."),
    (139, "Rounded Rect Tool..."),
    (192, "Stop Animation"),
    (230, "Scale to Fit"),
    (235, "Hide Overlay"),
    (240, "Toggle Overlay"),
    (236, "Show Overlay"),
    (245, "Overlay Options..."),
)
NINE = tuple(label for _, label in EXPECTED)

#: What each row moves, per arm, as measured. `()` is an empty cell and it is a finding rather
#: than a miss: the row really does write back what was already there under that precondition.
MOVED = {
    "pristine": {
        "Properties... ": (),
        "Image to Selection...": ("roi",),
        "Rounded Rect Tool...": ("roi",),
        "Stop Animation": (),
        "Scale to Fit": ("scalefit",),
        "Hide Overlay": ("hideovl",),
        "Show Overlay": (),
        "Toggle Overlay": ("hideovl",),
        "Overlay Options...": ("drawlabels", "ovllab"),
    },
    "armed": {
        "Properties... ": ("roi",),
        "Image to Selection...": ("roi", "roi0"),
        "Rounded Rect Tool...": ("roi",),
        "Stop Animation": ("animate",),
        "Scale to Fit": ("scalefit",),
        "Hide Overlay": (),
        "Show Overlay": ("hideovl",),
        "Toggle Overlay": ("hideovl",),
        "Overlay Options...": (),
    },
}

#: The three rows that separate ONLY on `hideovl`, which is #173's own claim and the reason the
#: four new keys are not interchangeable. Read across both arms: hide is `0>1` then inert, show
#: is inert then `1>0`, and toggle moves in BOTH -- which is what toggle means.
HIDE_TRIO = ("Hide Overlay", "Show Overlay", "Toggle Overlay")

#: The four rows that move something in BOTH arms, and the five that move something in exactly
#: one. The split is the useful half of running two arms at all: a row in `BOTH_ARMS` has a cell
#: whatever the precondition, and a row outside it has a cell only on one side of its own fork --
#: so a port test written against the reference's precondition alone would assert nothing for
#: five of the nine. `Toggle Overlay` is here because a toggle moves either way, which is the
#: reading its ruling asked for by name ("a second toggle in the same JVM gives 1->0").
BOTH_ARMS = ("Image to Selection...", "Rounded Rect Tool...", "Scale to Fit", "Toggle Overlay")

#: The leak. `Analyzer.drawLabels` is `true` at class init; `Overlay Options...` sets it false at
#: `RoiProperties.java:245`; `reset()` cannot restore it. Measured as the gap between the control
#: row (which resets and drives nothing, BEFORE the walk) and the sentinel (same, AFTER it).
LEAK_TERM = "drawlabels"
LEAK_CONTROL = "1>1"
LEAK_SENTINEL = "0>0"
#: `Overlay Options...`'s row index in the committed reference, and the count of rows that
#: FOLLOW it -- the size of the poisoned region if `img.drawlab` lands without a `reset()`
#: change. Row 0 of the corpus is its own `<no command>` control, so the arithmetic is not
#: `424 - 245`; `--check` re-derives both numbers off `command-effects.tsv` rather than trusting
#: them, because a pinned count that nothing reads is the thing #170 refuses.
LEAK_FROM = 245
CORPUS_ROWS = 424
LEAK_ROWS = 178
CORPUS = "command-effects.tsv"

#: The widenings' blast radius, counted off the committed reference: cells that carry the key
#: today and would have to be re-taken. NONE of them is one of the nine -- all nine read `-` on
#: both passes -- so a widening's whole cost lands on rows it buys nothing for.
BLAST = {"img.roi": 114, "img.ovl": 90}

#: One of the eight widened roi terms is never moved by any of the nine, in either arm, and it is
#: the one #173 named first for `Rounded Rect Tool...`: `corner`. `corner=20` writes
#: `toolbar.arc.size` (a preference the existing 42 keys already read) and leaves the EXISTING
#: roi's `cornerDiameter` at 0. Recorded so a re-take does not price the term as load-bearing.
INERT_WIDENED_TERM = "corner"


class Refusal(RuntimeError):
    """A committed table does not say what this reader says it says."""


def _read(name: str) -> list:
    p = DOCS / name
    if not p.exists():
        raise Refusal(f"missing committed table: {p}")
    with open(p, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def tables() -> dict:
    """The four census tables, keyed `<arm>.<specimen>`."""
    return {k: _read(f"image-census.{k}.tsv") for k in LAUNCHES}


def envs() -> dict:
    """The four env tables, as `{launch: {what: value}}`."""
    return {k: {r["what"]: r["value"] for r in _read(f"image-census-env.{k}.tsv")}
            for k in LAUNCHES}


def _terms_of(row: dict) -> dict:
    return {t: row[t] for t in TERMS}


def _moved_set(row: dict) -> tuple:
    raw = row["moved"]
    return () if raw == "-" else tuple(raw.split(","))


def findings() -> list:
    """Everything `--check` refuses on. Empty means the tables say what the docstring says."""
    bad = []
    T = tables()

    # ---- shape
    for k, rows in T.items():
        arm, spec = k.split(".")
        if len(rows) != len(NINE) + 2:
            bad.append(f"{k}: {len(rows)} rows, expected {len(NINE) + 2} "
                       f"(the nine, plus a control and a sentinel)")
            continue
        if rows[0]["outcome"] != "CONTROL" or rows[0]["label"] != "<no command>":
            bad.append(f"{k}: the first row is not the control")
        if rows[-1]["outcome"] != "SENTINEL" or rows[-1]["label"] != "<reset only>":
            bad.append(f"{k}: the last row is not the sentinel, so nothing can see a leak")
        for r in rows:
            if r["arm"] != arm or r["spec"] != spec:
                bad.append(f"{k}: a row is labelled arm={r['arm']!r} spec={r['spec']!r}")
                break

    if bad:
        return bad

    # ---- the nine, in the corpus's own row order, with the trailing space intact
    order = sorted(EXPECTED)
    for k, rows in T.items():
        got = [(int(r["order"]), r["label"]) for r in rows[1:-1]]
        if got != order:
            bad.append(f"{k}: the nine rows are {got!r}, expected {order!r}")
        for r in rows[1:-1]:
            if r["outcome"] != "OK":
                bad.append(f"{k}: {r['label']!r} came back {r['outcome']!r}, not OK")

    # ---- the control moved nothing, in all four launches
    for k, rows in T.items():
        if _moved_set(rows[0]):
            bad.append(f"{k}: the control moved {rows[0]['moved']!r} -- that is this "
                       f"instrument's own footprint, not a row's")

    # ---- every specimen pair agrees on every column but `spec` and `ms`
    for arm in ARMS:
        A, B = T[f"{arm}.a"], T[f"{arm}.b"]
        for ra, rb in zip(A, B, strict=False):
            for col in ra:
                if col in ("spec", "ms"):
                    continue
                if ra[col] != rb[col]:
                    bad.append(f"{arm}: {ra['label']!r} differs between specimens on {col}: "
                               f"a={ra[col]!r} b={rb[col]!r} -- the cell is not invariant and "
                               f"the ruling says it is")

    # ---- what each row moved, per arm, exactly
    for k, rows in T.items():
        arm = k.split(".")[0]
        for r in rows[1:-1]:
            want = MOVED[arm][r["label"]]
            got = _moved_set(r)
            if got != want:
                bad.append(f"{k}: {r['label']!r} moved {got!r}, the ruling says {want!r}")

    # ---- the trio separates only on hideovl, and only in the direction measured
    for spec in SPECIMENS:
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}
        a = {r["label"]: r for r in T[f"armed.{spec}"]}
        for label in HIDE_TRIO:
            for src, rows in (("pristine", p), ("armed", a)):
                moved = _moved_set(rows[label])
                if set(moved) - {"hideovl"}:
                    bad.append(f"{src}.{spec}: {label!r} moved {moved!r} -- the trio is claimed "
                               f"to separate ONLY on hideovl")
        if p["Hide Overlay"]["hideovl"] != "0>1" or a["Hide Overlay"]["hideovl"] != "1>1":
            bad.append(f"{spec}: Hide Overlay reads {p['Hide Overlay']['hideovl']!r}/"
                       f"{a['Hide Overlay']['hideovl']!r}, expected '0>1'/'1>1'")
        if p["Show Overlay"]["hideovl"] != "0>0" or a["Show Overlay"]["hideovl"] != "1>0":
            bad.append(f"{spec}: Show Overlay reads {p['Show Overlay']['hideovl']!r}/"
                       f"{a['Show Overlay']['hideovl']!r}, expected '0>0'/'1>0'")
        if p["Toggle Overlay"]["hideovl"] != "0>1" or a["Toggle Overlay"]["hideovl"] != "1>0":
            bad.append(f"{spec}: Toggle Overlay reads {p['Toggle Overlay']['hideovl']!r}/"
                       f"{a['Toggle Overlay']['hideovl']!r}, expected '0>1'/'1>0' -- it is the "
                       f"only one of the three that moves in both arms")

    # ---- the widening, and whether it is what buys the cell
    for spec in SPECIMENS:
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}
        row = p["Image to Selection..."]
        if "roi" not in _moved_set(row) or "roi0" in _moved_set(row):
            bad.append(f"pristine.{spec}: Image to Selection... must move the WIDENED roi and "
                       f"not roi0 -- that is what says the class term buys the cell and the "
                       f"guard-drop would not; it moved {row['moved']!r}")
        if "ImageRoi" not in row["roi"] or "/Roi/" not in row["roi"]:
            bad.append(f"pristine.{spec}: the roi cell does not read Roi>ImageRoi: {row['roi']!r}")
        armed_row = {r["label"]: r for r in T[f"armed.{spec}"]}["Image to Selection..."]
        if "roi0" not in _moved_set(armed_row):
            bad.append(f"armed.{spec}: with an OvalRoi precondition roi0 MUST move -- that is "
                       f"the other direction of the same finding; it moved "
                       f"{armed_row['moved']!r}")

    # ---- Properties... : the widening live and the cell still empty
    for spec in SPECIMENS:
        row = {r["label"]: r for r in T[f"pristine.{spec}"]}["Properties... "]
        if _moved_set(row):
            bad.append(f"pristine.{spec}: Properties...  moved {row['moved']!r}. The ruling "
                       f"rests on it moving NOTHING with the widening live -- that is what "
                       f"makes it an identity arm rather than an instrument gap")
        armed_row = {r["label"]: r for r in T[f"armed.{spec}"]}["Properties... "]
        if _moved_set(armed_row) != ("roi",):
            bad.append(f"armed.{spec}: Properties...  moved {armed_row['moved']!r}, expected "
                       f"exactly ('roi',)")
        before, _, after = armed_row["roi"].partition(">")
        if "/fill=0xff0000ff" not in before or "/fill=null" not in after:
            bad.append(f"armed.{spec}: the fill colour must go 0xff0000ff>null -- that IS the "
                       f"fillc=\"none\" divergence; the cell reads {armed_row['roi']!r}")
        for term in ("name=dressed", "pos=2", "grp=4", "sw=3", "corner=6"):
            if term not in before or term not in after:
                bad.append(f"armed.{spec}: {term} must survive on BOTH sides -- the divergence "
                           f"is one field, not seven; cell {armed_row['roi']!r}")

    # ---- the other arms the rulings owe, measured
    for spec in SPECIMENS:
        a = {r["label"]: r for r in T[f"armed.{spec}"]}
        if a["Stop Animation"]["animate"] != "1>0":
            bad.append(f"armed.{spec}: Stop Animation's other arm must read animate 1>0; it "
                       f"reads {a['Stop Animation']['animate']!r}")
        if a["Scale to Fit"]["scalefit"] != "1>0":
            bad.append(f"armed.{spec}: Scale to Fit's second-invocation arm must read scalefit "
                       f"1>0 (Zoom.java:264-267); it reads {a['Scale to Fit']['scalefit']!r}")
        if _moved_set(a["Overlay Options..."]):
            bad.append(f"armed.{spec}: with both writes pre-applied Overlay Options... must "
                       f"move nothing -- that is what says they are unguarded; it moved "
                       f"{a['Overlay Options...']['moved']!r}")
        p = {r["label"]: r for r in T[f"pristine.{spec}"]}
        if p["Scale to Fit"]["scalefit"] != "0>1":
            bad.append(f"pristine.{spec}: Scale to Fit must read scalefit 0>1; it reads "
                       f"{p['Scale to Fit']['scalefit']!r}")
        if p["Overlay Options..."]["drawlabels"] != "1>0":
            bad.append(f"pristine.{spec}: Overlay Options... must read drawlabels 1>0; it reads "
                       f"{p['Overlay Options...']['drawlabels']!r}")
        lab = p["Overlay Options..."]["ovllab"]
        if not lab.startswith("lnb/") or ">lnB/" not in lab:
            bad.append(f"pristine.{spec}: the overlay's label state must go drawBackgrounds "
                       f"false>true and the other four hold; it reads {lab!r}")

    # ---- THE LEAK, in all four launches
    for k, rows in T.items():
        ctl, sen = rows[0][LEAK_TERM], rows[-1][LEAK_TERM]
        if ctl != LEAK_CONTROL or sen != LEAK_SENTINEL:
            bad.append(f"{k}: the leak reads control={ctl!r} sentinel={sen!r}, expected "
                       f"{LEAK_CONTROL!r}/{LEAK_SENTINEL!r} -- Analyzer.drawLabels is a static "
                       f"reset() cannot restore, and that is why img.drawlab needs a reset "
                       f"change and not only a key")
        if _moved_set(rows[-1]):
            bad.append(f"{k}: the sentinel drove nothing and moved {rows[-1]['moved']!r}")
        # And the five terms that are NOT the leak must be restored, or the finding is not
        # about `drawlabels` in particular.
        for t in TERMS:
            if t == LEAK_TERM:
                continue
            if rows[0][t] != rows[-1][t]:
                bad.append(f"{k}: {t} differs between control ({rows[0][t]!r}) and sentinel "
                           f"({rows[-1][t]!r}) -- the leak is claimed to be {LEAK_TERM} alone")

    # ---- the inert widened term
    for k, rows in T.items():
        for r in rows[1:-1]:
            before, _, after = r["roi"].partition(">")
            b = [x for x in before.split("/") if x.startswith(INERT_WIDENED_TERM + "=")]
            a = [x for x in after.split("/") if x.startswith(INERT_WIDENED_TERM + "=")]
            if b and a and b != a:
                bad.append(f"{k}: {r['label']!r} moved the {INERT_WIDENED_TERM!r} term "
                           f"({b} > {a}); the ruling records it as inert across all nine, so a "
                           f"re-take must not price it as load-bearing")

    # ---- the two-arm split, which is the reason there are two arms
    for label in NINE:
        in_both = bool(MOVED["pristine"][label]) and bool(MOVED["armed"][label])
        if in_both != (label in BOTH_ARMS):
            bad.append(f"{label!r} moves in both arms = {in_both}, but BOTH_ARMS says "
                       f"{label in BOTH_ARMS} -- the split is the ruling's own claim")
        if not MOVED["pristine"][label] and not MOVED["armed"][label]:
            bad.append(f"{label!r} moves nothing in EITHER arm, so #173 is not answered for it")

    # ---- the committed reference, tied to this reader rather than quoted at it
    corpus = _read(CORPUS)
    if len(corpus) != CORPUS_ROWS:
        bad.append(f"{CORPUS} has {len(corpus)} rows, this reader is pinned at {CORPUS_ROWS}")
    else:
        for want_i, label in EXPECTED:
            got = corpus[want_i]["label"]
            if got != label:
                bad.append(f"{CORPUS} row {want_i} is {got!r}, this reader expects {label!r} "
                           f"-- the trailing space on `Properties... ` is load-bearing")
        after = len(corpus) - LEAK_FROM - 1
        if after != LEAK_ROWS:
            bad.append(f"{LEAK_ROWS} rows are claimed to follow row {LEAK_FROM}; the corpus "
                       f"has {after}")
        for _, label in EXPECTED:
            row = next((r for r in corpus if r["label"] == label), None)
            if row is None:
                bad.append(f"{CORPUS} has no row labelled {label!r}")
            elif row["obs_a"] != "-" or row["obs_b"] != "-":
                bad.append(f"{CORPUS}: {label!r} is no longer an empty cell "
                           f"(obs_a={row['obs_a'][:40]!r}) -- either it was re-taken or this "
                           f"reader is measuring a row that already has an observable")

    # ---- the env tables say which arm and which specimen, in words
    E = envs()
    for k, e in E.items():
        arm, spec = k.split(".")
        if not e.get("arm", "").startswith(arm):
            bad.append(f"{k}: the env table's `arm` reads {e.get('arm')!r}")
        if not e.get("specimen", "").startswith(spec):
            bad.append(f"{k}: the env table's `specimen` reads {e.get('specimen')!r}")
        leak = e.get("reset restored drawlabels", "")
        if not leak.startswith("NO --"):
            bad.append(f"{k}: the env table must record the leak as NO; it reads {leak!r}")

    return bad


def _rows() -> None:
    T = tables()
    w = max(len(label) for label in NINE)
    print(f"{'row':>4}  {'label'.ljust(w)}  {'pristine':<24}  armed")
    for order, label in sorted(EXPECTED):
        p = ",".join(MOVED["pristine"][label]) or "-"
        a = ",".join(MOVED["armed"][label]) or "-"
        print(f"{order:>4}  {label.ljust(w)}  {p:<24}  {a}")
    print()
    for k in LAUNCHES:
        rows = T[k]
        n = sum(1 for r in rows[1:-1] if r["moved"] != "-")
        print(f"  {k:<12} {n} of {len(NINE)} rows moved something; "
              f"control {rows[0][LEAK_TERM]}, sentinel {rows[-1][LEAK_TERM]}")


def _terms() -> None:
    print("four NEW KEYS -- each gated on the three-launch re-take (#202):")
    for t in NEW_KEYS:
        if t in KEY_NAMES:
            print(f"  {t:<11} -> {KEY_NAMES[t]}")
    print()
    print("widenings -- NOT gated on #202 (KEYS is unchanged, so the anchored parse holds),")
    print("but each restates a value the committed reference already carries:")
    for t in (*WIDENED, "ovllab",):
        key = WIDENING_KEYS[t]
        print(f"  {t:<11} -> widens {key} ({BLAST[key]} committed cells carry it, and none of "
              f"them is one of the nine)")
    print()
    print(f"and {LEAK_TERM!r} cannot land as a key alone: it leaks into the {LEAK_ROWS} rows "
          f"after row {LEAK_FROM} of {CORPUS_ROWS}, so #202 must extend reset() too.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="refuse if the committed tables do not say what this reader says")
    ap.add_argument("--rows", action="store_true", help="what each of the nine moved, per arm")
    ap.add_argument("--terms", action="store_true", help="new key or widening, and the price")
    args = ap.parse_args(argv)
    if not (args.check or args.rows or args.terms):
        args.check = True
    if args.rows:
        _rows()
    if args.terms:
        _terms()
    if args.check:
        try:
            bad = findings()
        except Refusal as exc:
            print(f"REFUSED: {exc}")
            return 1
        if bad:
            print(f"REFUSED ({len(bad)}):")
            for b in bad:
                print(f"  - {b}")
            return 1
        print(f"OK: {len(LAUNCHES)} launches, {len(NINE)} rows, {len(TERMS)} terms; "
              f"every cell invariant across specimens; {LEAK_TERM} leaks into the "
              f"{LEAK_ROWS} rows after {LEAK_FROM}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
