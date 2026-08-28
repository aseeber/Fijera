"""Two empty cells, and why one of them emptied 84 others -- #177.

[#177](https://github.com/aseeber/PyFiji/issues/177) asked why two rows of
`docs/wayfinder/command-effects.tsv` record nothing when the term that would hold their effect
demonstrably works elsewhere in the same run. The two answers are different and only one of them
is about the two rows.

    python tools/settle_and_sweep.py             # the report
    python tools/settle_and_sweep.py --check     # offline: the ruling against the committed tables
    python tools/settle_and_sweep.py --downstream  # the population taken after the sweep parks

    python tools/fiji_locks.py --launch tools/command_effects.js --env PYFIJI_CEF_SWEEPCHECK=1

THE RULING, IN TWO SENTENCES
============================
> **`Edit > Options > Fonts...` is a SAMPLING RACE the harness lost four times in six:**
> `SimpleCommands.showFonts` (`:64-69`) starts a `Thread` and returns in 0-3 ms, its window
> arrives **179-298 ms** later, and the settle was a flat **60 ms** sleep.
>
> **`Help > About Plugins > About This Submenu...` is not about that row at all: the dismisser
> had stopped running 81 rows earlier.** `Window.dispose()` off the EDT is an
> `EventQueue.invokeAndWait` (`Window.doDispose`, `Window.java:1210`), so the sweep thread's
> no-button branch parked itself in the walk's one Swing `JFileChooser` -- corpus row **340**,
> `Process > Batch > Measure...` -- and never swept again, leaving the last **84** rows of every
> launch with nothing answering their modal boxes.

Neither is what [#148](https://github.com/aseeber/PyFiji/issues/148) diagnosed, and the second is
not what [#187](https://github.com/aseeber/PyFiji/issues/187) hypothesised. #148 read `Fonts...` as
a *run-order artefact* because `build/cef/run2-prefsdrift.tsv` recorded `wins=Results>Results|Fonts`
on pass **b** only -- true, and an artefact of the single-JVM two-pass design
[#185](https://github.com/aseeber/PyFiji/issues/185) replaced: with one specimen per launch the row
is driven once, `ij.plugin.Text`'s static `gd` is null by construction, and the cell that arrives is
the `dlg=` term rather than the `wins=` one. #187 read the missing box as a dialog whose
`isShowing()` stays false -- measured, it is showing: the settle's state triple reads `0/1/0`, one
showing `java.awt.Dialog` and zero sightings, which is the defect in one cell.

WHAT THE EVIDENCE IS
====================
`docs/wayfinder/settle-and-sweep.tsv` is 20 driven rows in two arms of **one launch**, taken by
`command_effects.js` under `PYFIJI_CEF_SWEEPCHECK=1`. The arms differ in one statement -- whether
`hideDialog` runs `setVisible(false)`/`dispose()` on the sweep thread or posts them to the EDT --
and both call the harness's own `sweepDialogs`, `runCommand` and `settle` rather than a copy. That
is why the mode lives in the harness: a probe that copies the dismisser measures a copy, which is
the same argument the #155 re-drive entry makes about `snapshot`.

`docs/wayfinder/settle-and-sweep-env.tsv` carries the thread reports. The one that matters is a
stack, not a count:

    state=WAITING  java.lang.Object.wait < java.awt.EventQueue.invokeAndWait(EventQueue.java:1343)
                   < java.awt.Window.doDispose(Window.java:1210)
                   < java.awt.Dialog.doDispose(Dialog.java:1198)

FOUR THINGS THIS TABLE SETTLES THAT A READING COULD NOT
=======================================================
* **It is the sweep and not the row.** `Insert...`, which the verbatim arm answers at row 198 of
  every committed half, times out in the verbatim arm here too once the chooser has run. A ruling
  that named `About This Submenu...`'s own code would have to explain that row as well.
* **The fixed arm still catches everything the verbatim arm caught.** `Insert...` and
  `Brightness/Contrast...` are driven under the fix and both record their dialog. A change to the
  dismisser is a change to every cell, so the regression pair is the assertion rather than the hope.
* **`Fonts...`' cell is the `dlg=` term, and its `wins=` term is a coin flip.** Six drives over two
  runs of this mode: the `dlg` term is 6 of 6, and `wins` moved in 2 -- both of them a second or
  third invocation in one JVM, which two launches never produce. So the prediction for the re-take
  is stated with the uncertainty it has: `dlg=NonBlockingGenericDialog[Fonts]`, possibly beside a
  `wins` term, because the dismisser destroys the window while ij1's registry can keep the title.
* **`Help > Refresh Menus` joins #175's four launches.** It records `dlg=MessageDialog[Message]` at
  379 ms here against `373-548 ms` and a box titled `Message` there, where the committed reference
  reads `dlg=-` at 8023 ms and 152,705 ms and a third run timed out. #187's comment thread left two
  candidates; this is the first one, measured.

WHAT IT DOES NOT SETTLE, DELIBERATELY
=====================================
* **The four `GelAnalyzer` rows.** They are driven here with **no image open**, so they refuse in
  0-55 ms without reaching the arm that shows their box, and `empty_cells` already rules all four
  `instrument gap / sampling race` on cells taken downstream of the park. Whether their cells fill
  is a reading of the re-take, not of this table. Reported, not ruled.
* **Why `invokeAndWait` never returns.** The frame is measured and the rule follows from it -- a
  sweep thread may not hand itself to the EDT it exists to unblock -- but which queue the
  invocation event is waiting on is not read here, and a candidate named in a docstring would read
  as a finding.
* **The 84 rows.** This module counts them and joins them to `empty-cells.tsv`; it does not
  re-measure one. The committed halves were all taken with the defect live, so
  `command_effects.js` is now **ahead of its table** and the re-take of both halves is its own
  ticket -- the shape #163 used when it ruled a cause and left the re-take to #185.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
WAY = REPO / "docs" / "wayfinder"
TABLE = WAY / "settle-and-sweep.tsv"
ENV = WAY / "settle-and-sweep-env.tsv"
HALF_A = WAY / "command-effects.a.tsv"
HALF_B = WAY / "command-effects.b.tsv"
EMPTY = WAY / "empty-cells.tsv"

#: The two committed tables, pinned so a hand-edit of measured evidence is a failure and not a
#: silent improvement. Same discipline as `write_census.DIGESTS`.
DIGESTS = {
    "settle-and-sweep.tsv":
        "1a9a25bb0db4d9609d8e7c7114b652a8394f9b892a7846adba608fb5e6c113b3",
    "settle-and-sweep-env.tsv":
        "2a203a3fd3e3aa5fbd74981aac31b9834ddf95712e543f1ad9f74bdf64c200a2",
}

COLUMNS = ("arm", "round", "label", "outcome", "ms", "dlg", "settle_ms", "settle_samples",
           "settle_why", "state", "wins_before", "wins_after", "latency_ms", "note")

ARMS = ("verbatim", "fixed")
ROWS = 20
VERBATIM_ROWS = 4

#: The row the sweep thread parks on, and its index in the committed halves. Derived from the half
#: rather than typed, but pinned as well, because "row 340" is the number every sentence in this
#: module leans on and a re-take that moved it would make all of them quietly wrong.
CHOOSER = "Measure..."
CHOOSER_INDEX = 340
#: Rows of the corpus after it -- the ones taken with nothing answering a dialog.
DOWNSTREAM = 84
#: Full-walk readings of the reference available on this box, and the row whose sighting is the last
#: one in every single one of them.
FULL_WALK_READINGS = 5
#: `empty-cells.tsv` rulings authored over a cell taken downstream of the park.
DOWNSTREAM_RULED = 26

#: The two rows #177 exists for.
FONTS = "Fonts..."
BOX = "About This Submenu..."
FONTS_CELL = "NonBlockingGenericDialog[Fonts]"
BOX_CELL = 'MessageDialog["About Plugins" Submenu]'
#: Drives of `Fonts...` in the committed table, and the `dlg` term in every one of them.
FONTS_DRIVES = 3
#: The latency the 60 ms settle was racing: measured per drive, command return to window.
FONTS_LATENCY_MS = (217, 179, 190)
#: The same measurement from the first run of this mode, kept as prose because `build/` is not
#: tracked: 264, 270 and 298 ms. Six drives, none of them under 170 ms, none over 300.
FONTS_LATENCY_BAND = (170, 300)
OLD_SETTLE_MS = 60

#: What a row that spawns nothing pays for the new rule. Two `Select None` drives.
QUIET_SETTLE_MS = (144, 139)
#: The ceiling, and how many of the 20 rows reached it.
SETTLE_DEADLINE_MS = 3000
SETTLE_DEADLINES = 0

#: Driven under the fix to show it did not lose what the old path caught.
REGRESSION = ("Insert...", "Brightness/Contrast...")
#: The sixth row of #187, and the value #175 measured from the other census.
REFRESH = "Refresh Menus"
REFRESH_CELL = "MessageDialog[Message]"
#: Reported and not ruled: driven with no image open, so they never reach their own box.
GEL_ROWS = ("Select Next Lane", "Plot Lanes", "Re-plot Lanes", "Label Peaks")

#: Instruments with a `sweepDialogs` of their own, and how many of them still dispose on the sweep
#: thread. Derived from the source by `sibling_sweeps()`, not listed, so the count falls as they are
#: fixed instead of a hand-typed list going stale. None of their committed tables can have hit this
#: -- every dialog they recorded has an OK button, which takes the click branch -- so this is the
#: bound on a hazard rather than a defect in an asset.
SWEEPS = 5
SIBLING_SWEEPS = 4

#: The frames the parked thread report must name. The rule follows from these three and from
#: nothing else: a sweep thread may not call `Window.dispose()`.
PARKED_FRAMES = ("EventQueue.invokeAndWait", "Window.doDispose", "Dialog.doDispose")
PARKED_STATE = "WAITING"
#: The state triple that says "a modal box is on screen and nothing has seen it".
UNSEEN = "0/1/0"


def _read(path: pathlib.Path) -> list[dict[str, str]]:
    with io.open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def table() -> list[dict[str, str]]:
    return _read(TABLE)


def env() -> dict[str, str]:
    return {r["key"]: r["value"] for r in _read(ENV)}


def settle_rule() -> tuple[int, int, int]:
    """`(stable, interval, ceiling)` read off the env table the launch wrote.

    Read rather than pinned: the JS owns those three constants, and a figure spelled in two files
    is a figure that drifts. What this module pins is the *ceiling* -- because `SETTLE_DEADLINES`
    is a count against it -- and even that is asserted against this parse.
    """
    line = env()["settle rule"]
    stable = int(line.split("stable for ")[1].split(" ")[0])
    interval = int(line.split("samples at ")[1].split(" ")[0])
    ceiling = int(line.split("ceiling ")[1].split(" ")[0])
    return stable, interval, ceiling


def digest(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def arm(name: str) -> list[dict[str, str]]:
    return [r for r in table() if r["arm"] == name]


def rows_for(label: str, name: str | None = None) -> list[dict[str, str]]:
    return [r for r in table()
            if r["label"].strip() == label and (name is None or r["arm"] == name)]


def sighted(row: dict[str, str]) -> bool:
    return row["dlg"] != "-"


def corpus_index(label: str) -> int:
    """1-based index of a label in the committed a-half, controls included."""
    for i, row in enumerate(_read(HALF_A), 1):
        if row["label"].strip() == label:
            return i
    raise KeyError(label)


def downstream_labels() -> list[str]:
    """Labels of the corpus taken after the sweep thread parks, in walk order."""
    return [r["label"] for i, r in enumerate(_read(HALF_A), 1) if i > CHOOSER_INDEX]


def last_sighting(rows: list[dict[str, str]]) -> tuple[int, str]:
    """The index and label of the last row of a half that recorded a `dlg=` term."""
    hits = [(i, r["label"].strip()) for i, r in enumerate(rows, 1) if "dlg=" in r["obs"]]
    return hits[-1] if hits else (0, "")


def halves() -> dict[str, list[dict[str, str]]]:
    """The two committed halves, plus every full-walk reading `build/` still holds.

    The committed pair is what `--check` asserts against. The others are read when they are there
    and skipped when they are not, because `build/` is not tracked and a check that needs an
    untracked file is a check that fails on somebody else's clone.
    """
    out = {"command-effects.a.tsv": _read(HALF_A), "command-effects.b.tsv": _read(HALF_B)}
    for rel in ("build/cef185/cef/command-effects.a.tsv", "build/cef185/cef/command-effects.b.tsv",
                "build/wc176b/cef/command-effects.a.tsv"):
        path = REPO / rel
        if path.exists():
            out[rel] = _read(path)
    return out


def sibling_sweeps() -> dict[str, bool]:
    """Every `sweepDialogs` in `tools/*.js` against whether it still disposes on its own thread.

    The body is taken from `function sweepDialogs` to the next line that is a bare `}`, and the test
    is whether it calls `dispose` without an `invokeLater` -- which is exactly the shape #177
    measured. `command_effects.js` passes because its branch is `hideDialog`, one function away.
    A grep would answer this too; a function answers it *and* fails when the answer changes.
    """
    out: dict[str, bool] = {}
    for path in sorted((REPO / "tools").glob("*.js")):
        text = path.read_text(encoding="utf-8", errors="replace")
        start = text.find("function sweepDialogs")
        if start < 0:
            continue
        end = text.find("\n}", start)
        body = text[start:end if end > 0 else len(text)]
        out[path.name] = "dispose" in body and "invokeLater" not in body
    return out


def downstream_rulings() -> list[str]:
    """Rows of `empty-cells.tsv` whose cell was taken after the park."""
    ruled = {r["label"] for r in _read(EMPTY)}
    return [lab.strip() for lab in downstream_labels() if lab in ruled]


def findings() -> list[str]:
    """Everything a query can settle about the ruling above. Empty list is the pass.

    **Every complaint opens with a short tag**, and that is not decoration: #180 measured all 44
    of these as clauses no test could tell from being deleted, because the only thing asserting
    them was `findings() == []`. A tag is what lets a test say *this* clause and no other, which
    is the whole of what [#213](https://github.com/aseeber/PyFiji/issues/213) paid down here --
    `tests/test_settle_and_sweep.py`'s `tags()` splits on the first colon, so a tag may not
    contain one.
    """
    bad: list[str] = []
    rows = table()

    for name, want in DIGESTS.items():
        got = digest(WAY / name)
        if got != want:
            bad.append(f"digest: {name} sha256 {got[:16]}... != pinned {want[:16]}...")

    # ---- the shape of the table
    if tuple(rows[0].keys()) != COLUMNS:
        bad.append(f"columns: {tuple(rows[0].keys())} != {COLUMNS}")
    if len(rows) != ROWS:
        bad.append(f"rows: {len(rows)} driven rows, pinned {ROWS}")
    if {r["arm"] for r in rows} != set(ARMS):
        bad.append(f"arms: {sorted({r['arm'] for r in rows})} != {sorted(ARMS)}")
    if len(arm("verbatim")) != VERBATIM_ROWS:
        bad.append(f"verbatim-rows: {len(arm('verbatim'))} verbatim rows, pinned {VERBATIM_ROWS}")

    # ---- 1. the parked frame, which is the whole mechanism
    parked = [v for k, v in env().items() if "parked frame" in k]
    if len(parked) != 1:
        bad.append(f"parked-count: {len(parked)} thread reports name the parked frame, want 1")
    else:
        if PARKED_STATE not in parked[0]:
            bad.append(f"parked-state: the parked thread is not {PARKED_STATE}: {parked[0][:80]}")
        for frame in PARKED_FRAMES:
            if frame not in parked[0]:
                bad.append(f"parked-frame: the parked frame does not name {frame}")
    ends = [v for k, v in env().items() if k.startswith("thread: fixed")]
    if not ends or any(PARKED_STATE == v.split()[0].split("=")[-1] for v in ends):
        bad.append("fixed-thread: no thread report for the fixed arm, or one of them is parked")

    # ---- 2. the verbatim arm loses the sighting after the chooser, and it is not the row
    ver = arm("verbatim")
    if not sighted(ver[0]) or ver[0]["label"].strip() != BOX:
        bad.append("control: the verbatim arm's control is not a sighted box")
    if ver[1]["label"].strip() != CHOOSER or not sighted(ver[1]):
        bad.append("chooser-row: the verbatim arm's second row is not the sighted chooser")
    after = ver[2:]
    if not after:
        bad.append("no-after: the verbatim arm has no row after the chooser")
    else:
        # The `second-box` complaint below is a statement ABOUT these rows, so it belongs under
        # the branch where there are some: an empty set is not a table that drove one box, it is
        # a table that drove none, and `no-after` has already said so. #213 needed this to plant
        # a fault only `no-after` catches; before it, both fired together and neither was
        # addressable.
        for row in after:
            if sighted(row):
                bad.append(f"after-sighted: verbatim {row['label'].strip()} after the chooser "
                           f"recorded {row['dlg']}")
            if row["outcome"] != "TIMED OUT":
                bad.append(f"after-outcome: verbatim {row['label'].strip()} after the chooser is "
                           f"{row['outcome']}")
            if row["state"] != UNSEEN:
                bad.append(f"after-state: verbatim {row['label'].strip()} state {row['state']} "
                           f"!= {UNSEEN}")
        if {r["label"].strip() for r in after} != {BOX, "Insert..."}:
            bad.append("second-box: the verbatim arm does not drive a SECOND box after the "
                       "chooser, so nothing in this table separates the sweep from the row")

    # ---- 3. the fix returns the sighting, on the same rows, in the same launch
    boxes = rows_for(BOX, "fixed")
    if len(boxes) < 3:
        bad.append(f"box-drives: {len(boxes)} fixed drives of the box, want 3 or more")
    for row in boxes:
        if row["dlg"] != BOX_CELL:
            bad.append(f"box-cell: fixed {BOX} recorded {row['dlg']!r}, want {BOX_CELL!r}")
        if row["outcome"] != "OK":
            bad.append(f"box-outcome: fixed {BOX} is {row['outcome']}")
    if not all(r["outcome"] == "THREW" and sighted(r) for r in rows_for(CHOOSER, "fixed")):
        bad.append("fixed-chooser: the fixed arm's chooser row changed outcome or lost its "
                   "sighting")

    # ---- 4. the regression pair: the fix did not lose what the old path caught
    for label in REGRESSION:
        got = rows_for(label, "fixed")
        if not got:
            bad.append(f"regression-missing: {label} is not driven under the fix, so nothing "
                       f"checks the regression")
        elif not all(sighted(r) for r in got):
            bad.append(f"regression-dlg: {label} lost its dialog under the fix")

    # ---- 5. Fonts: the sampling race, and what the cell is
    fonts = rows_for(FONTS, "fixed")
    if len(fonts) != FONTS_DRIVES:
        bad.append(f"fonts-drives: {len(fonts)} drives of {FONTS}, pinned {FONTS_DRIVES}")
    for row in fonts:
        if row["dlg"] != FONTS_CELL:
            bad.append(f"fonts-cell: {FONTS} recorded {row['dlg']!r}, want {FONTS_CELL!r}")
        if int(row["ms"]) > 10:
            bad.append(f"fonts-ms: {FONTS} cost {row['ms']} ms, so it no longer returns before "
                       f"its window")
    lat = tuple(int(r["latency_ms"]) for r in fonts)
    if lat != FONTS_LATENCY_MS:
        bad.append(f"fonts-latency: {FONTS} latencies {lat} != pinned {FONTS_LATENCY_MS}")
    lo, hi = FONTS_LATENCY_BAND
    for value in lat:
        if not lo <= value <= hi:
            bad.append(f"fonts-band: {FONTS} latency {value} ms outside the measured band "
                       f"{FONTS_LATENCY_BAND}")
        if value <= OLD_SETTLE_MS:
            bad.append(f"fonts-race: {FONTS} latency {value} ms is inside the old "
                       f"{OLD_SETTLE_MS} ms settle, so the race this module rules on is not there")

    # ---- 6. the price, and the ceiling nobody reached
    quiet = tuple(int(r["settle_ms"]) for r in rows_for("Select None", "fixed"))
    if quiet != QUIET_SETTLE_MS:
        bad.append(f"quiet: quiet settle {quiet} != pinned {QUIET_SETTLE_MS}")
    deadlines = sum(1 for r in rows if r["settle_why"] != "stable")
    if deadlines != SETTLE_DEADLINES:
        bad.append(f"deadlines: {deadlines} row(s) hit the settle ceiling, pinned "
                   f"{SETTLE_DEADLINES}")
    stable, interval, ceiling = settle_rule()
    if ceiling != SETTLE_DEADLINE_MS:
        bad.append(f"ceiling: the launch used a {ceiling} ms ceiling, pinned {SETTLE_DEADLINE_MS}")
    floor = stable * interval
    for row in rows:
        if int(row["settle_samples"]) < stable + 1:
            bad.append(f"samples: {row['label'].strip()} settled in {row['settle_samples']} "
                       f"samples, fewer than the {stable + 1} the rule needs to call anything "
                       f"quiet")
        if int(row["settle_ms"]) < floor:
            bad.append(f"floor: {row['label'].strip()} settled in {row['settle_ms']} ms, under "
                       f"the {floor} ms floor the rule's own constants set")

    # ---- 7. #187's sixth row, joined to #175's launches
    refresh = rows_for(REFRESH, "fixed")
    if len(refresh) != 1 or refresh[0]["dlg"] != REFRESH_CELL:
        bad.append(f"refresh: {REFRESH} did not record {REFRESH_CELL!r} under the fix")

    # ---- 8. the corpus: the chooser's index, the 84 rows, and the last sighting in every reading
    if corpus_index(CHOOSER) != CHOOSER_INDEX:
        bad.append(f"corpus-index: {CHOOSER} is at corpus index {corpus_index(CHOOSER)}, "
                   f"pinned {CHOOSER_INDEX}")
    if len(downstream_labels()) != DOWNSTREAM:
        bad.append(f"downstream: {len(downstream_labels())} rows downstream, pinned {DOWNSTREAM}")
    if corpus_index(BOX) <= CHOOSER_INDEX or corpus_index(FONTS) >= CHOOSER_INDEX:
        bad.append("opposite: the two rows are not on opposite sides of the chooser, which is "
                   "the whole reason their causes differ")
    seen = halves()
    if len(seen) < 2:
        bad.append("halves: neither committed half is readable")
    for name, rows_half in seen.items():
        index, label = last_sighting(rows_half)
        if label != CHOOSER:
            bad.append(f"last-sighting: {name} last sighting is row {index} {label!r}, "
                       f"not {CHOOSER!r}")
    if len(seen) >= FULL_WALK_READINGS:
        pass          # every reading `build/` still holds agreed; nothing more to assert
    # ---- 9. the same shape in the other sweeps, bounded rather than described
    sweeps = sibling_sweeps()
    if len(sweeps) != SWEEPS:
        bad.append(f"sweeps: {len(sweeps)} instruments have a sweepDialogs, pinned {SWEEPS}")
    if sweeps.get("command_effects.js", True):
        bad.append("cef-dispose: command_effects.js still disposes on the sweep thread, which is "
                   "the defect this module exists to have fixed")
    still = sorted(name for name, raw in sweeps.items() if raw)
    if len(still) != SIBLING_SWEEPS:
        bad.append(f"siblings: {len(still)} sibling sweeps still dispose on their own thread "
                   f"({', '.join(still)}), pinned {SIBLING_SWEEPS}")

    ruled = downstream_rulings()
    if len(ruled) != DOWNSTREAM_RULED:
        bad.append(f"ruled: {len(ruled)} empty-cell rulings sit downstream, pinned "
                   f"{DOWNSTREAM_RULED}")
    for label in (BOX, REFRESH) + GEL_ROWS:
        if label not in ruled:
            bad.append(f"join: {label} is downstream of the park and carries no empty-cell "
                       f"ruling, so the join this module reports is not the join it computed")

    return bad


def report(out=sys.stdout) -> None:
    rows = table()
    ver, fix = arm("verbatim"), arm("fixed")
    print(f"settle and sweep: {len(rows)} driven rows, {len(ver)} verbatim and {len(fix)} fixed, "
          f"one launch", file=out)
    print(f"  the parked frame: {PARKED_STATE} in "
          f"{' < '.join(PARKED_FRAMES)}", file=out)
    print(f"  {CHOOSER!r} is corpus row {corpus_index(CHOOSER)}; {DOWNSTREAM} rows follow it and "
          f"{len(downstream_rulings())} of them carry an empty-cell ruling", file=out)
    for name, rows_half in halves().items():
        index, label = last_sighting(rows_half)
        print(f"    last dlg= sighting in {name}: row {index}  {label}", file=out)
    print("", file=out)
    print(f"  {'arm':9s} {'label':24s} {'outcome':9s} {'ms':>7s} {'settle':>7s} {'state':7s} dlg",
          file=out)
    for row in rows:
        print(f"  {row['arm']:9s} {row['label'].strip():24s} {row['outcome']:9s} "
              f"{row['ms']:>7s} {row['settle_ms']:>7s} {row['state']:7s} {row['dlg']}", file=out)
    print("", file=out)
    print(f"  {FONTS}: {FONTS_DRIVES} drives, {FONTS_CELL} every time, window at "
          f"{', '.join(str(v) for v in FONTS_LATENCY_MS)} ms against a {OLD_SETTLE_MS} ms settle",
          file=out)
    print(f"  {BOX}: {len(rows_for(BOX, 'fixed'))} sighted under the fix, "
          f"{sum(1 for r in rows_for(BOX, 'verbatim') if not sighted(r))} unsighted before it",
          file=out)
    print(f"  quiet rows pay {' and '.join(str(v) for v in QUIET_SETTLE_MS)} ms; "
          f"{SETTLE_DEADLINES} of {len(rows)} rows reached the {SETTLE_DEADLINE_MS} ms ceiling",
          file=out)
    print(f"  reported, not ruled: {', '.join(GEL_ROWS)} -- driven with no image open", file=out)
    still = sorted(name for name, raw in sibling_sweeps().items() if raw)
    print(f"  {len(still)} of {len(sibling_sweeps())} sweeps still dispose on their own thread: "
          f"{', '.join(still)}", file=out)


def check(out=sys.stdout) -> int:
    bad = findings()
    for line in bad:
        print(f"FINDING: {line}", file=out)
    print(f"{len(bad)} finding(s)", file=out)
    if not bad:
        print("ok    the sweep thread parks in Window.doDispose, the fix returns the sighting "
              "without losing one,\n      and the two cells are a sampling race and 84 unattended "
              "rows -- not the two causes #148 named", file=out)
        print("NOT checked, and not checkable here: whether the re-take reproduces either cell. "
              "The committed\n      halves were taken with the defect live, so this instrument is "
              "ahead of its table.", file=out)
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="the ruling, offline")
    ap.add_argument("--downstream", action="store_true",
                    help="the corpus rows taken after the sweep thread parks")
    args = ap.parse_args(argv)
    if args.downstream:
        ruled = set(downstream_rulings())
        for i, label in enumerate(downstream_labels(), CHOOSER_INDEX + 1):
            mark = "  [empty-cell ruling]" if label.strip() in ruled else ""
            print(f"{i:4d}  {label.strip()}{mark}")
        print(f"\n{DOWNSTREAM} rows, {len(ruled)} of them ruled")
        return 0
    if args.check:
        return check()
    report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
