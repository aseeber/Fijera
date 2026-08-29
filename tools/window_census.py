"""What the reference sees of a window ij1 did not open -- #172's reader for the two arms.

    .venv/Scripts/python.exe tools/window_census.py            # the report
    .venv/Scripts/python.exe tools/window_census.py --check    # every finding below still holds

`tools/window_census.js` is the instrument and its header carries the ruling. This is the half that
makes the ruling **falsifiable from the committed tables** rather than from a session's log, which
is the difference `docs/wayfinder/the-window-census.md` exists to keep.

WHAT THE TWO ARMS ARE
---------------------
Both drive the same seven labels in `command-effects.tsv`'s own row order, twice each.

* `order` closes nothing, so it is what the effect reference would have recorded had the term been
  a key of `command_effects.js` when the committed halves were taken.
* `reset` disposes every showing unregistered window before every pass, so it is what the reference
  would record if `closeEverything` could reach one. It cannot: it walks
  `WindowManager.getAllNonImageWindows()`, and that is the list the Script Editor never joins.

READING THE ARMS SIDE BY SIDE IS THE ANSWER TO "CAN `reset()` CLOSE A SCRIPT EDITOR IT DID NOT OPEN"
---------------------------------------------------------------------------------------------------
It **can** -- ten disposals, none stalled, no dialog raised -- and it **must not**. `Startup
Macros...` is `IJ.open` on `StartupMacros.fiji.ijm` (`Commands.java:149-167`), and with the editor
alive that is exactly what the census reads. With the editor disposed first, the same click leaves a
*dirty untitled* buffer instead. So the dispose does not merely change the row's observable, it
changes what the row does -- and a reset that did it would put the row before's residue into the row
after's cell, which is the very class of defect #163 and #185 were spent removing.

WHAT `--check` CANNOT SEE
------------------------
Whether the term is the right term. It asserts that the committed tables say what the ruling says
they say; the argument for the term's four filters is measurement recorded in the instrument's
header, and the argument against a second, ordering key is the `focus_before`/`focus_after` columns
below -- which is a refutation this check *can* see, and does.
"""
from __future__ import annotations

import argparse
import csv
import io
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
INSTRUMENT = ROOT / "tools" / "window_census.js"
EFFECTS = WAYFINDER / "command-effects.tsv"

ARMS = ("order", "reset")

#: The one term, spelled once. `window_census.js`'s `unregStr` writes it and every cell of the
#: `moved` column is this key or `-`, so a rename that missed one end would go red here.
KEY = "unreg"

#: The label a row of the census names, and the class it is backed by. Not derived from
#: `command-effects.tsv`, deliberately: the point of `--check` is to catch the instrument and the
#: reference disagreeing about which row is which, and a list read out of one of them cannot.
EXPECTED = (
    ("Text Window", "ij.plugin.NewPlugin", "text"),
    ("Startup Macros...", "ij.plugin.Commands", "startup"),
    ("Control Panel...", "ij.plugin.ControlPanel", ""),
    ("Macro", "ij.plugin.NewPlugin", "macro"),
    ("Macro Tool", "ij.plugin.NewPlugin", "macro-tool"),
    ("Show All", "ij.plugin.WindowOrganizer", "show"),
    ("Main Window [enter]", "ij.plugin.WindowOrganizer", "imagej"),
)

#: The two rows #172 proposed a second, ordering key for. Both are here to be **refused**: their
#: whole effect is a `Window.toFront()`, and no in-JVM accessor reports the result.
RAISERS = ("Show All", "Main Window [enter]")

#: Which labels the term gives a cell to in the reference's own row order, and it is four rather
#: than the six the ticket names. `Macro Tool` is absent because `Macro` ran at 400 and left the
#: editor's selected tab titled `New_.ijm`, which is also what `Macro Tool`'s tab is titled -- so
#: the window-level term cannot separate them at that point in the walk. From a clean precondition
#: it can, by one character: the Script Editor stars a modified buffer, and `Macro Tool` loads the
#: 615-byte `macros/Circle_Tool.txt` template while `Macro` and `Text Window` open an empty one.
MOVES_IN_ORDER = ("Text Window", "Startup Macros...", "Control Panel...", "Macro")

#: And of those four, the only one whose SECOND invocation moves it again. `ControlPanel` builds a
#: new `JFrame` per call (`:715`, shown at `:738`) and is nobody's singleton; the three editor rows
#: share one Script Editor, so their second invocation adds a tab the window title already reads.
MOVES_TWICE_IN_ORDER = ("Control Panel...",)

#: `NewPlugin`'s name per argument, out of `ij/plugin/NewPlugin.java:27-63`. The nine rows this
#: class backs are the join that settles #172's last bullet — *"the residue three of these
#: discharges share"* — and `text+dialog` is deliberately
#: absent: it is the one row whose name comes from a *dialog* rather than from a source constant
#: (`showDialog` at `:66-68`, whose string field defaults to `Untitled`), so deriving its input
#: from the committed cell would be a check reading its own answer.
NEWPLUGIN_NAME = {
    "text": "Untitled.txt",
    "macro": "Macro.ijm",
    "macro-tool": "Circle_Tool.txt",
    "javascript": "Script.js",
    "plugin": "My_Plugin.src",
    "frame": "Plugin_Frame.src",
    "plugin-tool": "Prototype_Tool.src",
    "filter": "Filter_Plugin.src",
}

#: `net/imagej/patcher/LegacyExtensions.class` carries, as a string literal beside
#: `ij.plugin.NewPlugin` and `public void createMacro(java.lang.String name)`, the whole
#: replacement body of that method:
#:
#:     if ($1.endsWith(".txt")) {  $1 = $1.substring(0, $1.length() - 3) + "ijm";}
#:     if ($1.endsWith(".ijm") && ij.IJ._hooks.createInEditor($1, $2)) return;
#:     int options = ...;
#:     new ij.plugin.frame.Editor(rows, columns, 0, options).create($1, $2);
#:
#: So the `.ijm` arm **returns before `new Editor(...)`**, and `Editor.java:133-135`'s
#: `WindowManager.addWindow(this)` is never reached. That is the whole of #172's residue: the
#: three discharges said the registration happens at `NewPlugin.java:88` and is invisible in
#: `wins`, and it does not happen at all.
def rewritten(name: str) -> str:
    """The name after the patcher's own `.txt` rewrite, which is what its `.ijm` test sees."""
    return name[:-3] + "ijm" if name.endswith(".txt") else name


#: The contamination the `reset` arm exposes, and the reason the reset must not be extended.
CONTAMINATION = ("Startup Macros...", "StartupMacros.fiji.ijm", "*New_.ijm")


class Finding(Exception):
    """A committed table does not say what the ruling says it says."""


def read(arm: str) -> list[dict]:
    path = WAYFINDER / f"window-census.{arm}.tsv"
    with io.open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def read_env(arm: str) -> dict[str, str]:
    path = WAYFINDER / f"window-census-env.{arm}.tsv"
    with io.open(path, encoding="utf-8", newline="") as handle:
        return {r["what"]: r["value"] for r in csv.DictReader(handle, delimiter="\t")}


def driven(rows: list[dict]) -> list[dict]:
    """The seven labels' passes, without the control."""
    return [r for r in rows if r["outcome"] != "CONTROL"]


def control(rows: list[dict]) -> dict:
    only = [r for r in rows if r["outcome"] == "CONTROL"]
    if len(only) != 1:
        raise Finding(f"expected exactly one control row, found {len(only)}")
    return only[0]


def moved(row: dict) -> bool:
    return row["moved"] != "-"


def reference_order() -> dict[str, int]:
    """Each label's index in `command-effects.tsv`, which is the order the instrument drives.

    Derived rather than typed, because the `order` column's whole job is to say *when* in the
    reference's walk a cell was measured -- and a hand-typed index that drifted would make a
    run-order artefact unreadable while still looking like a measurement.
    """
    with io.open(EFFECTS, encoding="utf-8", newline="") as handle:
        return {row["label"]: i for i, row in enumerate(csv.DictReader(handle, delimiter="\t"))}


def instrument_rows() -> list[tuple[int, str]]:
    """`(order, label)` as `window_census.js` declares them, read out of the instrument."""
    source = io.open(INSTRUMENT, encoding="utf-8").read()
    match = re.search(r"^var ROWS = \[(.*?)^\];", source, re.M | re.S)
    if match is None:
        raise Finding("window_census.js declares no `var ROWS = [...]`")
    out = []
    for entry in re.finditer(r"\[(\d+),\s*\"((?:[^\"\\]|\\.)*)\"", match.group(1)):
        out.append((int(entry.group(1)), entry.group(2)))
    return out


def findings() -> list[str]:
    """Every way the committed tables could fail to say what the ruling says. Empty is the pass."""
    bad: list[str] = []

    def note(condition: bool, message: str) -> None:
        if not condition:
            bad.append(message)

    # ---- the instrument's row list is the reference's own order --------------------------
    try:
        declared = instrument_rows()
        live = reference_order()
        note([label for _, label in declared] == [label for label, _, _ in EXPECTED],
             f"the instrument drives {[l for _, l in declared]}, not {list(EXPECTED)}")
        for order, label in declared:
            note(live.get(label) == order,
                 f"{label!r} is row {live.get(label)} of command-effects.tsv and the instrument "
                 f"calls it {order}; a stale index makes a run-order artefact unreadable")
        note(declared == sorted(declared), "the instrument does not drive the labels in "
                                           "command-effects.tsv's own row order")
    except Finding as problem:
        bad.append(str(problem))

    for arm in ARMS:
        try:
            rows = read(arm)
            env = read_env(arm)
        except (OSError, Finding) as problem:
            bad.append(f"{arm}: {problem}")
            continue
        where = f"{arm}:"

        # ---- shape ---------------------------------------------------------------------
        note(len(rows) == 1 + 2 * len(EXPECTED),
             f"{where} {len(rows)} rows, expected {1 + 2 * len(EXPECTED)} "
             f"(one control plus each of {len(EXPECTED)} labels twice)")
        note(all(r["arm"] == arm for r in rows),
             f"{where} a row names a different arm than the table it is in")
        for label, klass, arg in EXPECTED:
            passes = [r for r in driven(rows) if r["label"] == label]
            note([r["pass"] for r in passes] == ["1", "2"],
                 f"{where} {label!r} has passes {[r['pass'] for r in passes]}, not both")
            note(all(r["klass"] == klass and r["arg"] == arg for r in passes),
                 f"{where} {label!r} is not driven as {klass}({arg!r})")
            note(all(r["outcome"] == "OK" for r in passes),
                 f"{where} {label!r} did not return OK on both passes")
        note(all(r["moved"] == "-" or r["moved"].startswith(KEY + "=") for r in rows),
             f"{where} a `moved` cell is neither `-` nor a {KEY} term")

        # ---- the control ---------------------------------------------------------------
        note(not moved(control(rows)),
             f"{where} the control moved the term, so what follows is this instrument's "
             f"footprint and not a row's")

        # ---- the registry never saw any of it -----------------------------------------
        note(all(r["wins_before"] == r["wins_after"] for r in rows),
             f"{where} `wins` moved, so the registry did see one of these windows and the "
             f"premise of the whole term is wrong")
        note(all(r["wins_after"] == "none" for r in rows),
             f"{where} `wins` is not empty throughout, so the reading is not about an "
             f"unregistered window alone")

        # ---- the refused ordering key -------------------------------------------------
        for label in RAISERS:
            for row in [r for r in driven(rows) if r["label"] == label]:
                note(not moved(row),
                     f"{where} {label!r} moved the census; #172 rules its raise invisible")
                note(row["focus_before"] == row["focus_after"],
                     f"{where} {label!r} moved a focus term, so the ordering key #172 asked "
                     f"for is NOT refuted and the ruling has to be re-taken")

        # ---- and the registry was not merely unmoved, it was never touched -----------
        # A before/after pair cannot tell "never registered" from "registered and unregistered
        # inside one call". A daemon sampling both registries every 2 ms for the length of the
        # call can, and over ~200 samples per call it saw `wins` non-empty on no row of either
        # arm. So the ij1 `Editor` is never constructed, which is the join below in measured form.
        note(all(r["wins_seen"] == "-" for r in rows),
             f"{where} the 2 ms sampler saw a registered non-image window during a call, so the "
             f"ij1 Editor IS constructed and #172's residue is a blind snapshot after all")
        note(all(r["unreg_seen"] != "-" or not moved(r) for r in rows),
             f"{where} a row moved the census and the sampler saw nothing, so the two readings "
             f"of the same call disagree")

        # ---- `getWindows()` never forgets ---------------------------------------------
        allwin = [int(r["allwin"]) for r in rows]
        note(allwin == sorted(allwin),
             f"{where} `allwin` decreased, so java.awt.Window.getWindows() does forget a "
             f"disposed window and the showing filter is not needed")
        note("never forgets" in env.get("array length at the end", ""),
             f"{where} the env table does not record the array's end state")

    # ---- what the arms disagree about, which is the ruling ---------------------------
    try:
        first = {(r["label"], r["pass"]): r for r in driven(read("order"))}
        clean = {(r["label"], r["pass"]): r for r in driven(read("reset"))}
    except OSError as problem:
        bad.append(str(problem))
        return bad

    in_order = sorted({label for (label, _), row in first.items() if moved(row)})
    note_expected = sorted(MOVES_IN_ORDER)
    if in_order != note_expected:
        bad.append(f"in the reference's own row order the term moves on {in_order}, and the "
                   f"ruling says {note_expected}")
    twice = sorted({label for (label, p), row in first.items() if p == "2" and moved(row)})
    if twice != sorted(MOVES_TWICE_IN_ORDER):
        bad.append(f"only {sorted(MOVES_TWICE_IN_ORDER)} should move on a second invocation in "
                   f"the `order` arm; {twice} did")

    # Every row but the two raisers moves it from `none` in the clean arm, identically on both
    # passes -- that is what "the reset would give each row its own cell" means, measured.
    for label, _, _ in EXPECTED:
        rows = [clean[(label, p)] for p in ("1", "2") if (label, p) in clean]
        if label in RAISERS:
            continue
        if not rows or not all(moved(r) for r in rows):
            bad.append(f"reset: {label!r} does not move the term from a clean precondition, so "
                       f"the arm does not show what a reset would buy")
            continue
        if len({r["moved"] for r in rows}) != 1:
            bad.append(f"reset: {label!r}'s two passes disagree, so the clean precondition is "
                       f"not clean")
        if not all(r["before"] == "none" for r in rows):
            bad.append(f"reset: {label!r} did not start from an empty census")

    label, alive, disposed = CONTAMINATION
    live_cell = first.get((label, "1"), {}).get("moved", "")
    dead_cell = clean.get((label, "1"), {}).get("moved", "")
    if alive not in live_cell:
        bad.append(f"the ruling says {label!r} reads {alive!r} with the editor alive; the "
                   f"`order` arm says {live_cell[:120]!r}")
    if disposed not in dead_cell:
        bad.append(f"the ruling says {label!r} reads {disposed!r} once the editor has been "
                   f"disposed -- which is why the reset must NOT be extended; the `reset` arm "
                   f"says {dead_cell[:120]!r}")
    if alive in dead_cell:
        bad.append(f"{label!r} still opens its file after a dispose, so the contamination this "
                   f"ruling turns on is gone and the ruling has to be re-taken")

    # ---- the join that explains all nine NewPlugin rows from one rewritten body -------
    # Map #140's #164 predicate: when a reading and a measurement answer the same question, join
    # them and refuse on disagreement. The reading is the patcher's replaced `createMacro` body;
    # the measurement is nine committed `wins` cells nobody had to re-drive.
    try:
        with io.open(EFFECTS, encoding="utf-8", newline="") as handle:
            plugin_rows = [r for r in csv.DictReader(handle, delimiter="\t")
                           if r["klass"] == "ij.plugin.NewPlugin"]
    except OSError as problem:
        bad.append(str(problem))
        return bad
    if len(plugin_rows) != 9:
        bad.append(f"command-effects.tsv holds {len(plugin_rows)} ij.plugin.NewPlugin rows, not "
                   f"the 9 this join is over")
    for row in plugin_rows:
        name = NEWPLUGIN_NAME.get(row["arg"])
        if name is None:
            if not any("wins=" in row[side] for side in ("obs_a", "obs_b")):
                bad.append(f"{row['label']!r} is the dialog-named row and it must still register "
                           f"an ij1 Editor; its cell moves no `wins`")
            continue
        registers = not rewritten(name).endswith(".ijm")
        for side in ("obs_a", "obs_b"):
            saw = "wins=" in row[side]
            if saw != registers:
                bad.append(
                    f"{row['label']!r} ({row['arg']!r} -> {rewritten(name)!r}): the patcher's "
                    f"replaced createMacro body says it should "
                    f"{'register' if registers else 'not register'} an ij1 Editor and "
                    f"command-effects.tsv's {side} says {'it did' if saw else 'it did not'}")

    stalled = [r["disposed"] for r in read("reset") if "STALLED" in r["disposed"]]
    if stalled:
        bad.append(f"a dispose stalled ({len(stalled)}), so `reset()` cannot close one after all "
                   f"and the ruling's first half is wrong")
    return bad


def report() -> list[str]:
    """The lines a human reads first."""
    out = []
    for arm in ARMS:
        rows = read(arm)
        env = read_env(arm)
        movers = [r for r in driven(rows) if moved(r)]
        out.append(f"{arm}: {len(driven(rows))} passes over {len(EXPECTED)} labels, "
                   f"{len(movers)} of them moved `{KEY}`")
        out.append(f"  at rest: {env.get('at rest, sample 1', '?')[:96]}")
        out.append(f"  at the end: {env.get('array length at the end', '?').split(' -- ')[0]}")
        for label, _, _ in EXPECTED:
            cells = [r["moved"] for r in driven(rows) if r["label"] == label]
            mark = "".join("*" if c != "-" else "." for c in cells)
            shown = next((c for c in cells if c != "-"), "-")
            if shown != "-":
                shown = shown.split(">", 1)[-1]
            out.append(f"    {mark}  {label:<20} {shown[:88]}")
    out.append("")
    out.append(f"the term moves in the reference's own row order on: "
               f"{', '.join(MOVES_IN_ORDER)}")
    out.append(f"and on a second invocation only on: {', '.join(MOVES_TWICE_IN_ORDER)}")
    out.append(f"{CONTAMINATION[0]} reads {CONTAMINATION[1]} with the editor alive and "
               f"{CONTAMINATION[2]} after a dispose -- so the reset must not be extended")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="every finding the instrument's header rules on still holds")
    args = parser.parse_args(argv)

    for line in report():
        print(line)
    if not args.check:
        return 0
    bad = findings()
    print()
    for line in bad:
        print(f"FINDING: {line}")
    print(f"{len(ARMS)} arm(s), {len(EXPECTED)} label(s), {len(bad)} finding(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
