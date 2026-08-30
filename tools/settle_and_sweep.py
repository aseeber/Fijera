"""Two empty cells, and why one of them emptied 84 others -- #177.

[#177](https://github.com/aseeber/PyFiji/issues/177) asked why two rows of
`docs/wayfinder/command-effects.tsv` record nothing when the term that would hold their effect
demonstrably works elsewhere in the same run. The two answers are different and only one of them
is about the two rows.

    python tools/settle_and_sweep.py             # the report
    python tools/settle_and_sweep.py --check     # offline: the ruling against the committed tables
    python tools/settle_and_sweep.py --downstream  # the population taken after the sweep parks
    python tools/settle_and_sweep.py --siblings    # #210: the four other sweeps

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

THE FOUR OTHER SWEEPS, AND THE ARGUMENT THAT TURNED OUT TO BE FALSE (#210)
==========================================================================
This module used to say, of `menu_census.js`, `image_census.js`, `options_census.js` and
`window_census.js`: *"None of their committed tables can have hit this -- every dialog they
recorded has an OK button, which takes the click branch."* Both halves of that are wrong, and
[#210](https://github.com/aseeber/PyFiji/issues/210) fixed the four anyway.

* **Three of the four recorded no dialog at all** -- 114 rows over 10 tables. The sentence
  quantified over an empty set, which is #170's shape exactly: an absence had licensed somebody to
  stop looking.
* **The fourth's eight sightings all went down the no-button branch.** ij1's OK button is
  `"  OK  "` -- four spaces, and `ok_label()` reads them out of `stackwin-widgets.tsv` rather than
  taking anybody's word -- while `menu_census.js` compared `getLabel().toLowerCase()` to `"ok"`
  **untrimmed**. A `MessageDialog` is a box whose only answer is OK. So `findButton` returned null
  eight times of eight and the sweep disposed on its own thread eight times of eight.
* **It returned every time, and that is a measurement about eight boxes rather than a property of
  the branch.** The rows read `OK` at 348-548 ms; a park would have left them unanswered.

What makes the committed tables sound is a different argument, and it is a property of all four
instruments rather than of the dialogs they met: **each records a dialog's descriptor *before* it
dismisses it**, so a sweep that parks leaves its fingerprint in the very cell it parks on. A table
with no sighting is a table whose sweep entered neither dispose branch; a sighting followed by a
later sighting in the same launch is a dismissal the record witnesses. `sibling_sightings()`
derives both, and the number that has to sit beside the absence is **0 rows after any table's last
sighting** -- against 84 for the reference.

The derivation that says all this is new, so it was pointed at the old tree before it was trusted:
over `HEAD:tools/*.js` before the fix it reads **4 distinct spellings of `findButton` over the five
sweeps** and `(live, edt, flagged) = (2, 0, 0)` for each of the four -- two disposes apiece, the
`FileDialog` branch and the no-button one -- against `(0, 1, 1)` for the harness. That reproduces
#177's `SIBLING_SWEEPS = 4` exactly, which is the check worth having when a pin's *derivation*
changes under it: a closure walk that had quietly redefined the question would have agreed with
neither the old pin nor the new one. `build/before210.py`, one-time and not tracked.

Two things follow that a document could not have found. The five copies of one recipe had drifted
into **four spellings of `findButton`**, and nothing compared them; `button_matchers()` now does.
And the fourth thing #210 had to settle -- whether `recorded-defaults.tsv` is understated because
`recordPass` reads `dialogsSeen()` with no settle -- has a cleaner answer than yes or no: `out.dlg`
is assigned once and read nowhere, and `RD_HEADER` has no column for it. The record pass's sighting
was never under-sampled evidence. It was never written down.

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
import re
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
#: fixed instead of a hand-typed list going stale.
#:
#: [#210](https://github.com/aseeber/PyFiji/issues/210) fixed the four and this is now **0**. A pin
#: resting at zero is the shape #226 called a vacuous green -- it would also read 0 if the sweeps
#: stopped disposing altogether -- so it is not alone: `EDT_DISPOSES` below is the positive control,
#: and `KEPT_DEFECTS` is the one dispose in this tree that is *meant* to be reachable on a sweep
#: thread.
SWEEPS = 5
SIBLING_SWEEPS = 0

#: The dispose each sweep's closure DOES make, posted to the EDT. One apiece: `hideDialog`. Without
#: this the `SIBLING_SWEEPS = 0` above says only "nobody disposes", which is not what was fixed.
EDT_DISPOSES = {
    "command_effects.js": 1,
    "image_census.js": 1,
    "menu_census.js": 1,
    "options_census.js": 1,
    "window_census.js": 1,
}

#: #177 kept the defect behind `var HIDE_ON_SWEEP_THREAD = false`, reachable from the sweep-check
#: mode alone, "because a fix whose before-state cannot be re-run is a fix nobody can re-measure".
#: It is a dispose on the sweep thread, it is deliberate, and a derivation that could not tell it
#: from the four #210 fixed would have had to be lied to. `_flag_spans` is what tells them apart.
KEPT_DEFECTS = {"command_effects.js": 1}

#: How far `sweep_closure` follows a call out of `sweepDialogs`. **One hop, and pinned as one:**
#: all five put the dispose in a helper the sweep calls directly, and a deeper walk over a language
#: this module does not parse would be a guess wearing a derivation's clothes. The clause that
#: matters is `closure`, which asserts the hop actually reaches a `hideDialog` in each of the five
#: -- a hop that resolved nothing would leave every count at zero and read as a pass.
HELPER_HOPS = 1

#: ij1's OK button label, **derived** from `stackwin-widgets.tsv`, where `stackwindow_reference.js`
#: read it straight off `java.awt.Button.getLabel()` and wrote it between angle brackets. Four
#: spaces, and they are the whole of #210's second defect: `"  OK  ".toLowerCase() !== "ok"`.
OK_LABEL_SOURCE = WAY / "stackwin-widgets.tsv"
OK_LABEL = "  OK  "

#: The five copies of `findButton`, which is the predicate that decides whether a dialog is clicked
#: or disposed. #210 measured **four distinct spellings across the five files** before it: the
#: harness trimmed and reached a `javax.swing.JButton`; `options_census.js` trimmed and reached only
#: a `java.awt.Button`; `menu_census.js` neither trimmed nor reached Swing; `image_census.js` and
#: `window_census.js` read `getLabel`/`getText` off any component at all and did not trim. Four
#: spellings is what a recipe copied by hand five times produces when nothing compares the copies,
#: and comparing them is the only part of this that a document could not have done.
MATCHER_SPELLINGS_BEFORE = 4
MATCHERS = 1

#: The four siblings' committed tables, and what a sweep that had parked would have left in them.
#: `sibling_sightings()` derives all four figures; they are here because each one is load-bearing
#: for a different half of the argument.
SIBLING_TABLES = 14
SIBLING_ROWS = 142
#: Sightings, all of them one row of one instrument: `Refresh Menus`, twice per menu-census table.
SIBLING_SIGHTINGS = 8
SIBLING_DESCRIPTOR = "[Message]"
#: **The number this ticket exists to put beside the absence** (#170's sixth predicate). For
#: `command_effects.js` it is 84. Here it is the rows of any committed table that follow that
#: table's last sighting -- the rows that could have been taken with nothing answering a box.
SIBLING_AT_RISK = 0
#: Tables that recorded a sighting at all. Ten of the fourteen recorded none, and their zero above
#: means "the sweep entered neither dispose branch"; the four below mean "the last dismissal is
#: the last row". Same number, two readings, and `at-risk` alone cannot tell them apart.
SIBLING_SIGHTED_TABLES = 4
#: Rows of the four whose outcome says a modal box went unanswered. A park shows up as one of these
#: before it shows up anywhere else, and there is not one.
SIBLING_UNANSWERED = 0
SIBLING_BAD_OUTCOMES = ("TIMED OUT", "THREW")

#: The fourth thing #210 had to settle: is `recorded-defaults.tsv` understated because
#: `recordPass` reads `dialogsSeen()` with no settle? **It cannot be.** `recordPass` assigns
#: `out.dlg` and nothing ever reads it, and `RD_HEADER` has no `dlg` column for it to reach -- so
#: the record pass's sighting is not under-sampled evidence, it is evidence that was never written
#: down. The six rows of that
#: table which do carry a `dlg=` term carry it in `obs_a`/`obs_b`, which are the *drive* pass
#: through `measure()`, and `measure()` settles first.
RECORD_PASS_DLG_WRITES = 1
RECORD_PASS_DLG_READS = 0
RD_HEADER_HAS_DLG = False
RECORDED_DEFAULTS = WAY / "recorded-defaults.tsv"
#: Six rows, ten cells: `Brightness/Contrast...` and `Window/Level...` in `obs_a` alone, and the
#: four `GelAnalyzer` rows in both halves. Every one of them is a drive-pass column.
RECORDED_DEFAULTS_DLG_ROWS = 6
RECORDED_DEFAULTS_DLG_CELLS = 10
RECORD_PASS_COLUMNS = ("rec_a", "rec_b")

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


def _sources() -> dict[str, str]:
    """Every `tools/*.js` that has a `sweepDialogs`, by file name."""
    out: dict[str, str] = {}
    for path in sorted((REPO / "tools").glob("*.js")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if _function_body(text, "sweepDialogs") is not None:
            out[path.name] = text
    return out


def _strip_comments(text: str) -> str:
    """Line comments out. A comment is prose about a predicate and never the predicate."""
    return "\n".join(line for line in text.splitlines()
                     if not line.lstrip().startswith("//"))


def _function_body(text: str, name: str) -> str | None:
    """`function <name>(` to the next line that is a bare `}`, or None if there is none.

    The same cut #177 used, kept rather than replaced by a brace walk: these five files indent
    consistently and a closing brace in column zero is the end of a top-level function in all of
    them. `test_settle_and_sweep` asserts the cut against every function this module reads.
    """
    start = text.find(f"function {name}(")
    if start < 0:
        return None
    end = text.find("\n}", start)
    return text[start:end if end > 0 else len(text)]


def _brace_span(text: str, open_at: int) -> tuple[int, int]:
    """`(open_at, index just past the matching close)` for the `{` at `open_at`."""
    depth = 0
    for i in range(open_at, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return open_at, i + 1
    return open_at, len(text)


def _spans(text: str, opener: str) -> list[tuple[int, int]]:
    """Every `{...}` block introduced by `opener`, matched by brace depth."""
    out: list[tuple[int, int]] = []
    at = text.find(opener)
    while at >= 0:
        brace = text.find("{", at + len(opener) - 1)
        if brace < 0:
            break
        out.append(_brace_span(text, brace))
        at = text.find(opener, at + 1)
    return out


def _flag_spans(text: str, whole: str) -> list[tuple[int, int]]:
    """Blocks a file's own default-`false` flag gates, so a KEPT defect is not read as a live one.

    #177 left `command_effects.js`'s pre-fix branch in place behind
    `var HIDE_ON_SWEEP_THREAD = false`. A derivation that called that a live dispose would be wrong
    about the one file in this population whose fix is the subject of the whole module, so the flag
    is *derived* -- any `var SCREAMING_NAME = false` in the file -- rather than named here.
    """
    off = re.findall(r"var\s+([A-Z][A-Z0-9_]*)\s*=\s*false\s*;", whole)
    out: list[tuple[int, int]] = []
    for name in off:
        out.extend(_spans(text, f"if ({name})"))
    return out


def _disposes(body: str, whole: str) -> tuple[int, int, int]:
    """`(live, edt, flagged)` counts of `.dispose(` in `body`.

    * **live** -- on the calling thread on the default path, which is #177's defect.
    * **edt** -- inside an `EventQueue.invokeLater(function () {...})`, which is the fix.
    * **flagged** -- inside a block gated on a flag the file initialises to `false`.
    """
    edt = _spans(body, "EventQueue.invokeLater(")
    flagged = _flag_spans(body, whole)
    live = at_edt = at_flag = 0
    for m in re.finditer(r"\.dispose\(", body):
        i = m.start()
        if any(a <= i < b for a, b in edt):
            at_edt += 1
        elif any(a <= i < b for a, b in flagged):
            at_flag += 1
        else:
            live += 1
    return live, at_edt, at_flag


def sweep_closure(text: str) -> str:
    """`sweepDialogs`' body plus the body of every function it calls, `HELPER_HOPS` deep.

    One hop is what the population needs and one hop is what this does: all five sweeps put their
    dispose in a helper the sweep calls by name. Until #210 this was asked of the sweep's own body
    alone, which is why four instruments whose dispose sat one line away from that body were
    counted correctly and a fifth -- the harness, whose dispose sits one *function* away -- was
    counted correctly for the wrong reason. A closure answers both.
    """
    body = _function_body(text, "sweepDialogs")
    if body is None:
        return ""
    defined = set(re.findall(r"function\s+([A-Za-z_$][\w$]*)\s*\(", text))
    parts = [body]
    frontier = {body}
    for _ in range(HELPER_HOPS):
        nxt = set()
        for chunk in frontier:
            for called in re.findall(r"\b([A-Za-z_$][\w$]*)\s*\(", _strip_comments(chunk)):
                if called in defined and called != "sweepDialogs":
                    reached = _function_body(text, called)
                    if reached is not None and reached not in parts:
                        parts.append(reached)
                        nxt.add(reached)
        frontier = nxt
    return "\n".join(parts)


def sweep_disposes() -> dict[str, tuple[int, int, int]]:
    """`(live, edt, flagged)` per instrument, over the sweep's whole closure."""
    return {name: _disposes(_strip_comments(sweep_closure(text)), text)
            for name, text in _sources().items()}


def sibling_sweeps() -> dict[str, bool]:
    """Every `sweepDialogs` in `tools/*.js` against whether it still disposes on its own thread.

    True means a `.dispose(` on the sweep thread on the default path, which is exactly the shape
    #177 measured parking the reference for the last 84 rows of every launch. #210 fixed the four
    that had one, so every value here is now False -- and `sweep_disposes()` above is what keeps
    that from being the same answer a file with no dispose at all would give.
    """
    return {name: live > 0 for name, (live, _, _) in sweep_disposes().items()}


def button_matchers() -> dict[str, str]:
    """Each sweep's `findButton` body, comments out and whitespace collapsed.

    The predicate that decides whether a dialog is clicked or disposed, normalised so five copies
    of one recipe can be compared as the one thing they are supposed to be. Indentation and prose
    are not the predicate; `.replace(/^\\s+|\\s+$/g, "")` is.
    """
    out: dict[str, str] = {}
    for name, text in _sources().items():
        body = _function_body(text, "findButton")
        out[name] = " ".join(_strip_comments(body or "").split())
    return out


def ok_label() -> str:
    """ij1's OK button label, read out of the geometry table that measured it.

    `stackwindow_reference.js:529` writes `"<" + comp.getLabel() + ">"`, so the cell is the label
    with one delimiter each side and nothing else done to it. Two rows of two different dialogs
    agree, which is the check worth having: a single row would be a transcription.
    """
    rows = _read(WAY / "stackwin-widgets.tsv")
    seen = {r["text"][1:-1] for r in rows
            if r["class"] == "java.awt.Button"
            and r["text"].startswith("<") and r["text"].endswith(">")
            and r["text"][1:-1].strip().lower() == "ok"}
    if len(seen) != 1:
        raise ValueError(f"the geometry table reads {sorted(seen)} for ij1's OK button")
    return seen.pop()


#: The four siblings' committed tables. Listed rather than globbed: a glob would silently drop a
#: table somebody renamed and report the smaller population as a pass.
SIBLING_TSV = {
    "menu_census.js": ("menu-census.rm.a.tsv", "menu-census.rm.b.tsv",
                       "menu-census.mr.a.tsv", "menu-census.mr.b.tsv"),
    "image_census.js": ("image-census.armed.a.tsv", "image-census.armed.b.tsv",
                        "image-census.pristine.a.tsv", "image-census.pristine.b.tsv"),
    "options_census.js": ("options-census.armed.a.tsv", "options-census.armed.b.tsv",
                          "options-census.pristine.a.tsv", "options-census.pristine.b.tsv"),
    "window_census.js": ("window-census.order.tsv", "window-census.reset.tsv"),
}


def sibling_sightings() -> dict[str, dict]:
    """Per committed table: rows, the sighted rows, the tail after the last one, bad outcomes.

    **This is the offline proof that no sibling's evidence was taken behind a parked sweep**, and
    it rests on one property of all four instruments: each adds a dialog's descriptor to `dialogs`
    *before* it dismisses it. A sweep that parks therefore leaves its fingerprint in the very cell
    it parks on, and a table with no sighting at all is a table whose sweep entered neither dispose
    branch. The tail is what #170's sixth predicate asks for -- the count that has to sit beside an
    absence before the absence licences anything.
    """
    out: dict[str, dict] = {}
    for tool, names in SIBLING_TSV.items():
        for name in names:
            rows = _read(WAY / name)
            hits = [(i, (r.get("dlg") or "").strip())
                    for i, r in enumerate(rows, 1)
                    if (r.get("dlg") or "").strip() not in ("", "-")]
            out[name] = {
                "tool": tool,
                "rows": len(rows),
                "sightings": len(hits),
                "descriptors": sorted({d for _, d in hits}),
                "last": hits[-1][0] if hits else 0,
                # Rows that could have been taken behind a parked sweep. A table with NO sighting
                # gets 0 for a different reason than a table whose last sighting is its last row,
                # and the two are not allowed to be the same number by accident: `sightings` is in
                # the dict so a clause can say which zero it is reading.
                "at_risk": (len(rows) - hits[-1][0]) if hits else 0,
                # The outcome of the row the last sighting sits in. A sweep that parked on that
                # box would have left the row unanswered, so this is the witness for the one
                # dismissal no later sighting witnesses.
                "last_outcome": rows[hits[-1][0] - 1].get("outcome") if hits else None,
                "unanswered": sum(1 for r in rows
                                  if r.get("outcome") in SIBLING_BAD_OUTCOMES),
            }
    return out


def record_pass_dlg() -> tuple[int, int, bool]:
    """`(writes, reads, header_has_dlg)` for `recordPass`'s dialog sighting in the harness.

    The fourth thing #210 had to settle, answered by reading the harness rather than by
    re-driving it. The assignment is `out.dlg = dialogsSeen()`; the reads are every other `.dlg` in
    the file; the header is `RD_HEADER`, which is the row `recorded-defaults.tsv` is written from.
    """
    text = _strip_comments((REPO / "tools" / "command_effects.js")
                           .read_text(encoding="utf-8", errors="replace"))
    writes = len(re.findall(r"\bout\.dlg\s*=", text))
    reads = len([m for m in re.finditer(r"\.dlg\b", text)
                 if not re.match(r"\.dlg\s*=[^=]", text[m.start():])])
    start = text.find("var RD_HEADER")
    header = text[start:text.find("];", start)] if start >= 0 else ""
    return writes, reads, '"dlg"' in header


def recorded_defaults_dlg_rows() -> list[str]:
    """Labels of `recorded-defaults.tsv` whose obs columns carry a `dlg=` term, and which pass."""
    out = []
    for row in _read(RECORDED_DEFAULTS):
        for col in ("obs_a", "obs_b", "stack_obs_a", "stack_obs_b", "again_obs"):
            if "dlg=" in (row.get(col) or ""):
                out.append(f"{row['label'].strip()} [{col}]")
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

    # ---- 10. #210: what the zero above rests on, so it is not the zero a deleted sweep gives
    disposes = sweep_disposes()
    edt = {name: counts[1] for name, counts in disposes.items()}
    if edt != EDT_DISPOSES:
        bad.append(f"edt-disposes: {edt} != pinned {EDT_DISPOSES}, so 'nobody disposes on the "
                   f"sweep thread' may just mean nobody disposes")
    flagged = {name: counts[2] for name, counts in disposes.items() if counts[2]}
    if flagged != KEPT_DEFECTS:
        bad.append(f"kept-defect: {flagged} disposes sit behind a default-false flag, pinned "
                   f"{KEPT_DEFECTS} -- #177 kept exactly one and it is the harness's")
    for name, text in _sources().items():
        closure = sweep_closure(text)
        if "function hideDialog(" not in closure:
            bad.append(f"closure: {name}'s sweep closure does not reach a hideDialog in "
                       f"{HELPER_HOPS} hop(s), so every count above is read off the wrong text")

    # ---- 11. #210: five copies of one predicate, and the four spellings that produced the defect
    matchers = button_matchers()
    spellings = set(matchers.values())
    if len(spellings) != MATCHERS:
        odd = sorted(name for name, body in matchers.items()
                     if body != matchers.get("command_effects.js"))
        bad.append(f"matchers: {len(spellings)} spellings of findButton across {len(matchers)} "
                   f"sweeps, pinned {MATCHERS} -- {', '.join(odd)} differ from the harness's")
    try:
        label = ok_label()
    except (OSError, KeyError, ValueError) as exc:
        label = ""
        bad.append(f"ok-label: ij1's OK button label does not derive: {exc}")
    if label and label != OK_LABEL:
        bad.append(f"ok-pin: the geometry table reads {label!r} for ij1's OK button, "
                   f"pinned {OK_LABEL!r}")
    if label:
        # The mechanism, derived rather than asserted: the label is in `CANCEL_ORDER` only once
        # trimmed, which is why an untrimmed comparison sends every OK-only box to `hideDialog`.
        order = re.search(r"var CANCEL_ORDER = \[(.*?)\];",
                          _sources()["command_effects.js"], re.S)
        terms = re.findall(r'"([^"]*)"', order.group(1)) if order else []
        if label.strip().lower() not in terms:
            bad.append(f"ok-term: {label.strip().lower()!r} is not in CANCEL_ORDER {terms}, so "
                       f"nothing here is about ij1's OK button")
        if label.lower() in terms:
            bad.append(f"ok-untrimmed: {label.lower()!r} is in CANCEL_ORDER, which would make the "
                       f"trim #210 added unnecessary and this whole clause a decoration")

    # ---- 12. #210: the four siblings' committed tables, and the count beside the absence
    #
    # `record-first` is the clause the whole of section 12 rests on. Every argument below is of the
    # form "the table would have said so", and it holds only because each sweep adds a dialog's
    # descriptor to `dialogs` BEFORE it dismisses it -- a park therefore leaves its fingerprint in
    # the very cell it parks on. Reorder those two statements in any of the five and the sightings
    # stop being evidence about the sweep at all.
    for name, text in _sources().items():
        body = _strip_comments(_function_body(text, "sweepDialogs") or "")
        add = body.find("dialogs.add")
        hides = [m.start() for m in re.finditer(r"hideDialog\(", body)]
        if add < 0 or not hides or any(hide < add for hide in hides):
            bad.append(f"record-first: {name} dismisses a dialog before it records it, so a "
                       f"parked sweep would leave no fingerprint and sibling_sightings() proves "
                       f"nothing")

    seen = sibling_sightings()
    if len(seen) != SIBLING_TABLES:
        bad.append(f"sibling-tables: {len(seen)} committed tables over the four sweeps, pinned "
                   f"{SIBLING_TABLES}")
    rows_read = sum(v["rows"] for v in seen.values())
    if rows_read != SIBLING_ROWS:
        bad.append(f"sibling-rows: {rows_read} rows read, pinned {SIBLING_ROWS} -- the absence "
                   f"below is worth nothing without this number beside it")
    sightings = sum(v["sightings"] for v in seen.values())
    if sightings != SIBLING_SIGHTINGS:
        bad.append(f"sibling-sightings: {sightings} dialogs recorded across the four, pinned "
                   f"{SIBLING_SIGHTINGS}")
    descs = sorted({d for v in seen.values() for d in v["descriptors"]})
    if descs != [SIBLING_DESCRIPTOR]:
        bad.append(f"sibling-descriptor: the four recorded {descs}, pinned "
                   f"[{SIBLING_DESCRIPTOR!r}] -- a second descriptor is a second argument")
    at_risk = sum(v["at_risk"] for v in seen.values())
    if at_risk != SIBLING_AT_RISK:
        bad.append(f"at-risk: {at_risk} committed row(s) follow a table's last sighting, pinned "
                   f"{SIBLING_AT_RISK}; for the harness the same figure is {DOWNSTREAM}")
    sighted_tables = sum(1 for v in seen.values() if v["sightings"])
    if sighted_tables != SIBLING_SIGHTED_TABLES:
        bad.append(f"sighted-tables: {sighted_tables} of {len(seen)} tables recorded a dialog, "
                   f"pinned {SIBLING_SIGHTED_TABLES} -- the other zeros mean the sweep entered "
                   f"neither branch, which is a different fact")
    unanswered = sum(v["unanswered"] for v in seen.values())
    if unanswered != SIBLING_UNANSWERED:
        bad.append(f"unanswered: {unanswered} row(s) of the four record {SIBLING_BAD_OUTCOMES}, "
                   f"pinned {SIBLING_UNANSWERED} -- a park shows up here first")
    for name, v in seen.items():
        if v["sightings"] and v["last_outcome"] in SIBLING_BAD_OUTCOMES:
            bad.append(f"witness: {name}'s last sighting sits in a {v['last_outcome']} row, so "
                       f"the one dismissal no later sighting witnesses is not witnessed at all")

    # ---- 13. the fourth thing #210 had to settle: recordPass's sighting is not
    #          understated, it is unwritten
    writes, reads, has_dlg = record_pass_dlg()
    if (writes, reads, has_dlg) != (RECORD_PASS_DLG_WRITES, RECORD_PASS_DLG_READS,
                                    RD_HEADER_HAS_DLG):
        bad.append(f"record-dlg: recordPass's sighting is written {writes}x and read {reads}x "
                   f"with RD_HEADER dlg={has_dlg}, pinned "
                   f"({RECORD_PASS_DLG_WRITES}, {RECORD_PASS_DLG_READS}, {RD_HEADER_HAS_DLG}); "
                   f"a read would make the missing settle an understatement rather than a "
                   f"dropped measurement")
    cells = recorded_defaults_dlg_rows()
    labels = {c.rsplit(" [", 1)[0] for c in cells}
    if (len(labels), len(cells)) != (RECORDED_DEFAULTS_DLG_ROWS, RECORDED_DEFAULTS_DLG_CELLS):
        bad.append(f"rd-dlg: {len(labels)} rows / {len(cells)} cells of recorded-defaults.tsv "
                   f"carry a dlg term, pinned {RECORDED_DEFAULTS_DLG_ROWS} / "
                   f"{RECORDED_DEFAULTS_DLG_CELLS}")
    for cell in cells:
        col = cell.rsplit(" [", 1)[1].rstrip("]")
        if col in RECORD_PASS_COLUMNS:
            bad.append(f"rd-column: {cell} puts a sighting in a record-pass column, which is the "
                       f"thing this module says cannot happen")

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
    print(f"  {len(still)} of {len(sibling_sweeps())} sweeps still dispose on their own thread"
          f"{': ' + ', '.join(still) if still else ''}", file=out)
    print("", file=out)
    siblings(out)


def siblings(out=sys.stdout) -> None:
    """#210: what the four siblings recorded, and what the five copies of one predicate say."""
    seen = sibling_sightings()
    print(f"  the four siblings: {sum(v['rows'] for v in seen.values())} committed rows over "
          f"{len(seen)} tables, {sum(v['sightings'] for v in seen.values())} sightings, "
          f"{sum(v['at_risk'] for v in seen.values())} rows after a last sighting", file=out)
    for name, v in sorted(seen.items()):
        print(f"    {name:32s} {v['rows']:3d} rows  {v['sightings']} sighting(s)  "
              f"last row {v['last']:3d} ({v['last_outcome'] or '-'})  "
              f"{v['at_risk']} at risk  {', '.join(v['descriptors']) or '-'}", file=out)
    print("", file=out)
    print(f"  findButton, normalised: {len(set(button_matchers().values()))} spelling(s) over "
          f"{len(button_matchers())} sweeps ({MATCHER_SPELLINGS_BEFORE} before #210); "
          f"ij1's OK button is {ok_label()!r}", file=out)
    for name, (live, edt, flagged) in sorted(sweep_disposes().items()):
        print(f"    {name:32s} dispose: {live} on the sweep thread, {edt} posted to the EDT, "
              f"{flagged} behind a default-false flag", file=out)
    writes, reads, has_dlg = record_pass_dlg()
    print(f"  recordPass's sighting: written {writes}x, read {reads}x, RD_HEADER carries a dlg "
          f"column: {has_dlg}", file=out)


def check(out=sys.stdout) -> int:
    bad = findings()
    for line in bad:
        print(f"FINDING: {line}", file=out)
    print(f"{len(bad)} finding(s)", file=out)
    if not bad:
        print("ok    the sweep thread parks in Window.doDispose, the fix returns the sighting "
              "without losing one,\n      and the two cells are a sampling race and 84 unattended "
              "rows -- not the two causes #148 named", file=out)
        print("ok    the four sibling sweeps are fixed too, and their evidence stands on a "
              "different argument\n      than the one this module used to make: a sweep records "
              "before it dismisses, so 0 of 142\n      committed rows follow a table's last "
              "sighting", file=out)
        print("NOT checked, and not checkable here: whether the re-take reproduces either cell. "
              "The committed\n      halves were taken with the defect live, so this instrument is "
              "ahead of its table.", file=out)
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="the ruling, offline")
    ap.add_argument("--downstream", action="store_true",
                    help="the corpus rows taken after the sweep thread parks")
    ap.add_argument("--siblings", action="store_true",
                    help="#210: the four other sweeps, their committed tables and their matchers")
    args = ap.parse_args(argv)
    if args.siblings:
        siblings()
        return 0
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
