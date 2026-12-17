"""Read `tools/menu_census.js`'s four tables and refuse if the ruling they carry has moved -- #175.

    python tools/menu_census.py --check     # the whole ruling, as assertions
    python tools/menu_census.py --rows      # the two rows, cell by cell
    python tools/menu_census.py --terms     # the fourteen terms and what each would cost

WHAT #175 ASKED AND WHAT THE FOUR LAUNCHES ANSWERED
---------------------------------------------------
The ticket asked three things about `Help > Refresh Menus` and
`Image > Stacks > Tools  > Magic Montage Tools`, both ruled `instrument gap` in
`docs/wayfinder/empty-cells.tsv` because they write a surface no watched key reads.

**Can the native `MN_GETHMENU` label read happen inside the harness's own launch, or does it
need `menutree.py`'s separate pass?** Neither. ij1's menu bar is a `java.awt.MenuBar`
(`Menus.java:859`) and on Windows AWT builds the `HMENU` *from* it, so the native side cannot
carry a label the Java side does not have: the label-path digest is a walk over
`getMenuCount()` / `getMenu(i)` / `getItem(j).getLabel()` inside the same launch, no Win32 and
no desktop lock. `MN_GETHMENU` answers a *geometry* question, which this row does not ask. And
the reading joins to one this repo already owns: `pyfiji.fiji_menubar.LABEL_WIDTHS`' eight keys
were measured off the running Fiji's real `HMENU` by `tools/native_menubar.py`, and `--check`
holds the Java-side top-level labels to them.

**Can `reset()` undo a menu-bar rebuild or a toolbar with seven extra slots, and if not, where
in the run order do these two rows go?** It cannot undo either -- 11 of the 14 terms differ from
the control after the walk -- but the two rows are not symmetric, and the asymmetry is the
answer. `Refresh Menus` sits at corpus index 421 of 424, so its six leaking terms reach **2**
downstream cells. `Magic Montage Tools` sits at 198, so its eight reach **225** each. And
`Refresh Menus` is itself the repair for four of the five surfaces the other row writes -- it
re-installs the startup macro set (`Menus.java:1710`) -- which the `mr` order measures directly
and which is 223 rows too late to help. So: `Refresh Menus` stays where it is, `Magic Montage
Tools` needs the real repair, and `restoreStatics()` is it.

**The re-drive, with `Magic Montage Tools` held to the three predictions the discharge made.**
One exact, one confirmed, one half right -- see `MAGIC_PREDICTIONS`.

WHAT THE CENSUS FOUND THAT THE TICKET DID NOT ASK FOR
-----------------------------------------------------
* **`Refresh Menus` makes this Fiji permanently smaller.** The rebuilt bar has 126 fewer leaves
  and 13 fewer submenus, and `Menus.getCommands()` goes 917 -> 812: **105 commands lost** until
  the next restart. ij1-patcher rewrites `updateImageJMenus` to call
  `IJ._hooks.runAfterRefreshMenus()`, which iterates SciJava `LegacyPostRefreshMenus` plugins --
  and **no jar in this install declares one** (548 jars scanned for a
  `META-INF/json/org.scijava.plugin.Plugin` entry naming it), so nothing re-adds what
  `addMenuBar` did not find. The row is `OK` and destructive, which is exactly the shape a
  `menubar` key exists to catch.
* **The Window menu loses its open images.** 10 items -> 6: `second`, `s.tif` and `Console` are
  gone from `Window` after the rebuild, so the menu no longer lists windows that are on screen.
* **A whole-bar digest is specimen-dependent by construction.** ij1 writes each open image's
  SIZE into its Window-menu label, so the same walk reads `s.tif 68K` on specimen a and
  `s.tif 192K` on b. `menubar` differs across specimens for that reason and `menubarx` -- the
  same walk with the Window menu's contents replaced by their count -- does not. A key in the
  first form would tier all 424 rows `specimen-dependent`.
* **The command layer and the click take different branches, and the difference is three
  statics.** `IJ.run` sets `IJ.macroRunning` for the whole command (`IJ.java:324-327`);
  `Executer.run()` (`:54-84`), which is what a menu click uses, does not. `MacroInstaller`
  reads exactly that flag at `:112`, so the startup set's `AutoRun` macro is parked in
  `autoRunPgm` on the click path and is not parked on the harness's. Measured both ways in the
  same launch, four launches out of four. **175 call sites over 71 files** read
  `IJ.isMacro()`/`macroRunning()`, and **132 of the 424 corpus rows** are backed by one of those
  files -- an upper bound, since a mention is not a gate (#150).
* **A restore that writes references undoes assignment and nothing else.** Three times in one
  session: `Menus.getShortcuts()` (a table `addShortcut` mutates in place),
  `Toolbar.menus[i]` (popups `resetTools` empties in place), and #174's `Menus.pluginsPrefs`
  before them. Each was found by the `<reset+restore>` row reading a residue, not by reading the
  source.
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
WAY = REPO / "docs" / "wayfinder"
IJ_SRC = REPO / "build" / "ij1src" / "ImageJ-1.54p"

RUNS = ("rm", "mr")
SPECIMENS = ("a", "b")
LAUNCHES = tuple(f"{r}.{s}" for r in RUNS for s in SPECIMENS)

#: In table order. `barlabels`, `tool` and `frame` are the three that never move.
TERMS = ("menubar", "menubarx", "barlabels", "mbgen", "cmds", "tools", "menutool", "macros",
         "popup", "winmenu", "shortcuts", "macroinst", "tool", "frame")

POSITIONS = ("control", "first", "second", "sentinel", "restore", "arm", "click")

REFRESH = "Refresh Menus"
MAGIC = "Magic Montage Tools"

#: 0-based data-row index in `docs/wayfinder/command-effects.a.tsv`; also the leak reach, since a
#: term leaking from row i contaminates 423 - i later cells.
INDEX = {REFRESH: 421, MAGIC: 198}
CORPUS_ROWS = 424

#: What each row moves, measured from the control's state -- so `rm`'s `first` for `Refresh
#: Menus` and `mr`'s `first` for `Magic Montage Tools`.
MOVES = {
    REFRESH: ("menubar", "menubarx", "mbgen", "cmds", "winmenu", "macroinst"),
    MAGIC: ("menubar", "menubarx", "tools", "menutool", "macros", "popup", "shortcuts",
            "macroinst"),
}

#: Terms that still differ from the control after the whole walk, per run order. `mr` is shorter
#: because `Refresh Menus`, driven second, re-installs the startup macro set and puts four of
#: `Magic Montage Tools`' five surfaces back.
LEAKS = {
    "rm": ("menubar", "menubarx", "mbgen", "cmds", "tools", "menutool", "macros", "popup",
           "winmenu", "shortcuts", "macroinst"),
    "mr": ("menubar", "menubarx", "mbgen", "cmds", "menutool", "winmenu", "macroinst"),
}

#: The four `Magic Montage Tools` surfaces `Refresh Menus` restores exactly, and the one it does
#: not. `menutool` comes back to the control's three popups PLUS an orphan: `resetTools`
#: (`Toolbar.java:1851-1860`) empties `menus[i]` without nulling it, so slot 20 keeps an empty
#: PopupMenu belonging to a tool that no longer has a menu.
REFRESH_REPAIRS = ("tools", "macros", "popup", "shortcuts")
REFRESH_LEAVES_ORPHAN = "menutool"

#: The `<reset+restore>` row's reading: every term back at the control, all four launches.
RESTORE_RESIDUE = ()

#: `pyfiji.fiji_menubar.LABEL_WIDTHS`' keys, which `tools/native_menubar.py` measured off the
#: running Fiji's real HMENU with `GetMenu`/`GetMenuItemRect`. The Java-side walk must agree.
NATIVE_TOPS = ("File", "Edit", "Image", "Process", "Analyze", "Plugins", "Window", "Help")

#: The three predictions `empty-cells.tsv`'s `Magic Montage Tools` discharge made, and what the
#: launch says about each.
MAGIC_PREDICTIONS = (
    ("seven new tool slots",
     "HALF RIGHT: seven macro tools ARE installed, but `addMacroTool(name, mi, 0)` calls "
     "`resetTools()` first (Toolbar.java:1826-1830), so they REPLACE the Fiji startup set's "
     "six -- slots 15-20 are overwritten and only slot 21 is new. `resetTools` loops "
     "`i < getNumTools()-1`, so `\"More Tools\"` at 22 survives, and the filled count goes 7 "
     "to 8 rather than 7 to 14. `nExtraTools` stays 0, so the toolbar never grows and the main "
     "window stays 625x116 -- no `pack()`, which the prediction would have implied."),
    ("a replaced popup menu carrying the set's own command list",
     "EXACT: 13 items to 25, and the 25 are MagicMontageTools.txt's own `commands` array "
     "(19 labels and 6 separators, `installPopupMenu` at MacroInstaller.java:306-320)."),
    ("tool unchanged",
     "CONFIRMED: `0:rectangle` before and after. Both doors are shut -- :179-180 needs the "
     "current tool to be >= CUSTOM1 and `addTool`'s Action-Tool branch needs `tool == current`."),
)

#: Surfaces the discharge did not name and the row writes anyway.
MAGIC_UNNAMED = {
    "menutool": "the three Fiji startup MENU tools' own popups (20, 19 and 52 items) are "
                "emptied in place, and a 25-item one appears at slot 20",
    "shortcuts": "`getShortcuts()` gains F1-F5 (57 to 62) and `getMacroShortcuts()` goes 1 to "
                 "0, dropping the startup set's `j` (Save As JPEG...)",
    "macros": "`resetMenu` truncates Plugins>Macros to MACROS_MENU_COMMANDS=7 first, so the "
              "five Fiji startup-set items below it are lost as well as nine gained (12 to 16)",
}

#: `Refresh Menus`, measured.
REFRESH_BEFORE = {"leaves": 1144, "subs": 108, "cmds": 917, "winmenu": 10}
REFRESH_AFTER = {"leaves": 1018, "subs": 95, "cmds": 812, "winmenu": 6}

#: The hook ij1-patcher inserts, and the plugin count that makes it a no-op here. Re-derivable:
#: scan every jar under <fiji>/jars and <fiji>/plugins for a META-INF/json entry naming it.
POSTREFRESH_HOOK = "net.imagej.legacy.plugin.LegacyPostRefreshMenus"
POSTREFRESH_IMPLEMENTORS = 0
JARS_SCANNED = 548

#: The branch the harness cannot take. Both are line numbers in the pinned source and `--check`
#: reads them off disk rather than trusting this comment.
MACRO_FLAG_READERS_FILES = 71
MACRO_FLAG_READERS_SITES = 175
MACRO_FLAG_CORPUS_ROWS = 132


def read(name: str) -> list[dict]:
    p = WAY / name
    with open(p, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def tables() -> dict[str, list[dict]]:
    return {k: read(f"menu-census.{k}.tsv") for k in LAUNCHES}


def envs() -> dict[str, dict[str, str]]:
    out = {}
    for k in LAUNCHES:
        out[k] = {r["what"]: r["value"] for r in read(f"menu-census-env.{k}.tsv")}
    return out


def halves(cell: str) -> tuple[str, str]:
    """A cell is `before>after`; the digests contain no `>` so the first split is the right one."""
    before, sep, after = cell.partition(">")
    assert sep, cell
    return before, after


def moved(row: dict) -> tuple[str, ...]:
    return () if row["moved"] == "-" else tuple(row["moved"].split(","))


def by_pos(rows: list[dict]) -> dict[str, dict]:
    return {r["pos"]: r for r in rows}


def leak_reach() -> tuple[int, dict[str, int]]:
    """Cells downstream of each row that a leaking term contaminates, re-derived off the corpus.

    A term first moved by row `i` reaches `CORPUS_ROWS - 1 - i` later cells. Terms both rows
    move are attributed to the EARLIER one, because that is where the contamination starts.
    """
    per = {}
    for term in TERMS:
        owners = [lbl for lbl, moves in MOVES.items() if term in moves]
        if not owners:
            continue
        first = min(INDEX[lbl] for lbl in owners)
        per[term] = CORPUS_ROWS - 1 - first
    return sum(per.values()), per


def flag_readers() -> tuple[set[str], int]:
    """Files under the pinned ij1 source that read `IJ.isMacro()` or `IJ.macroRunning()`.

    `IJ.java` itself is excluded: it is where the flag lives, so its own reads are not forks a
    driven row takes one side of.
    """
    files, sites = set(), 0
    if not (IJ_SRC / "ij").exists():
        return files, sites
    for path in sorted((IJ_SRC / "ij").rglob("*.java")):
        rel = path.relative_to(IJ_SRC).as_posix()
        if rel == "ij/IJ.java":
            continue
        raw = path.read_bytes()
        if b"isMacro()" not in raw and b"macroRunning()" not in raw:
            continue
        # one site per matching line, as `grep -rn -e A -e B` counted them
        for line in raw.decode("utf-8", errors="replace").split("\n"):
            if "isMacro()" in line or "macroRunning()" in line:
                files.add(rel)
                sites += 1
    return files, sites


def corpus_rows_backed_by(files: set[str]) -> list[dict]:
    classes = {f[:-5].replace("/", ".") for f in files}
    rows = read("command-effects.a.tsv")
    return [r for r in rows if r["klass"] in classes]


def native_tops() -> tuple[str, ...]:
    sys.path.insert(0, str(REPO / "src"))
    from pyfiji import fiji_menubar
    return tuple(fiji_menubar.LABEL_WIDTHS)


def findings() -> list[str]:
    out = []
    T = tables()
    E = envs()

    # ---- 1. shape: four launches, seven positions, fourteen terms
    for key, rows in T.items():
        if len(rows) != len(POSITIONS):
            out.append(f"{key}: {len(rows)} rows, expected {len(POSITIONS)}")
        if tuple(r["pos"] for r in rows) != POSITIONS:
            out.append(f"{key}: positions {[r['pos'] for r in rows]}")
        for term in TERMS:
            if term not in rows[0]:
                out.append(f"{key}: no `{term}` column")
        for r in rows:
            if r["outcome"] not in ("CONTROL", "SENTINEL", "RESTORE", "OK"):
                out.append(f"{key}/{r['pos']}: outcome {r['outcome']}")

    # ---- 2. the control moved nothing, in all four
    for key, rows in T.items():
        if moved(by_pos(rows)["control"]):
            out.append(f"{key}: the control moved {by_pos(rows)['control']['moved']} -- that is "
                       f"this instrument's own footprint, not a row's")

    # ---- 3. specimen invariance, and the TWO columns that are not invariant, with the reason
    for run in RUNS:
        a, b = T[f"{run}.a"], T[f"{run}.b"]
        cols = [c for c in a[0] if c not in ("spec", "ms")]
        differ = sorted({c for x, y in zip(a, b, strict=False) for c in cols if x[c] != y[c]})
        if differ != ["menubar", "winmenu"]:
            out.append(f"{run}: columns differing across specimens are {differ}, expected "
                       f"['menubar', 'winmenu'] -- and only because ij1 writes each open "
                       f"image's size into its Window-menu label")
        if "menubarx" in differ:
            out.append(f"{run}: `menubarx` is supposed to be the invariant form and it moved")

    # ---- 4. the two rows, each measured from a pristine control in one of the two orders
    pristine = {REFRESH: T["rm.a"][1], MAGIC: T["mr.a"][1]}
    for label, row in pristine.items():
        if row["label"] != label:
            out.append(f"expected {label} first in its order, found {row['label']}")
            continue
        if int(row["idx"]) != INDEX[label]:
            out.append(f"{label}: idx {row['idx']}, expected {INDEX[label]}")
        if moved(row) != MOVES[label]:
            out.append(f"{label} from pristine moved {moved(row)}, expected {MOVES[label]}")

    # ---- 5. `Refresh Menus` makes the install smaller, by the measured amounts
    row = pristine[REFRESH]
    b, a = halves(row["menubar"])
    got_b, got_a = b.split("/"), a.split("/")
    for name, i, want_b, want_a in (("subs", 1, REFRESH_BEFORE["subs"], REFRESH_AFTER["subs"]),
                                    ("leaves", 2, REFRESH_BEFORE["leaves"],
                                     REFRESH_AFTER["leaves"])):
        if (int(got_b[i]), int(got_a[i])) != (want_b, want_a):
            out.append(f"{REFRESH}: menubar {name} {got_b[i]}>{got_a[i]}, expected "
                       f"{want_b}>{want_a}")
    cb, ca = halves(row["cmds"])
    if (int(cb), int(ca)) != (REFRESH_BEFORE["cmds"], REFRESH_AFTER["cmds"]):
        out.append(f"{REFRESH}: cmds {cb}>{ca}, expected "
                   f"{REFRESH_BEFORE['cmds']}>{REFRESH_AFTER['cmds']}")
    wb, wa = halves(row["winmenu"])
    if (int(wb.split(":")[0]), int(wa.split(":")[0])) != (REFRESH_BEFORE["winmenu"],
                                                          REFRESH_AFTER["winmenu"]):
        out.append(f"{REFRESH}: winmenu items {wb.split(':')[0]}>{wa.split(':')[0]}, expected "
                   f"{REFRESH_BEFORE['winmenu']}>{REFRESH_AFTER['winmenu']}")
    gb, ga = halves(row["mbgen"])
    if not (gb.startswith("gen") and ga.startswith("gen") and gb != ga):
        out.append(f"{REFRESH}: mbgen {gb}>{ga} -- the rebuild must produce a NEW MenuBar object")
    if not (gb.endswith("/worn") and ga.endswith("/worn")):
        out.append(f"{REFRESH}: mbgen {gb}>{ga} -- the frame must be wearing the bar both sides")
    if row["dlg"] == "-":
        out.append(f"{REFRESH}: dlg is `-`; the row opened a modal box in every measured launch")

    # ---- 6. the three predictions, and `tool` and `frame` staying put
    row = pristine[MAGIC]
    tb, ta = halves(row["tools"])
    nb, na = tb.split("/")[0], ta.split("/")[0]
    if (nb, na) != ("n7", "n8"):
        out.append(f"{MAGIC}: filled tool slots {nb}>{na}, expected n7>n8 -- seven tools go in "
                   f"and resetTools() takes the startup set's out")
    if tb.split("/")[1] != "x0" or ta.split("/")[1] != "x0":
        out.append(f"{MAGIC}: nExtraTools moved ({tb.split('/')[1]}>{ta.split('/')[1]}); the "
                   f"toolbar grew, and then `frame` should have moved too")
    # Six startup tools at 15-20 plus `"More Tools"` at 22 before; seven montage tools at 15-21
    # plus the same `"More Tools"` after. `resetTools` runs `i < getNumTools()-1`, so slot 22 is
    # never cleared -- which is the whole of why the filled count goes 7 to 8 and only ONE slot
    # (21) is genuinely new.
    montage = [n for n in ta.split("/")[3].split("|")
               if any(w in n for w in ("Montage", "Panels", "Annotation"))]
    if len(montage) != 7:
        out.append(f"{MAGIC}: {len(montage)} montage-named tool slots, expected 7")
    if not ta.split("/")[3].split("|")[-1].startswith("22:"):
        out.append(f"{MAGIC}: slot 22 is not the last filled one; resetTools stops at "
                   f"getNumTools()-1 and must leave `More Tools` alone")
    pb, pa = halves(row["popup"])
    if (int(pb.split(":")[0]), int(pa.split(":")[0])) != (13, 25):
        out.append(f"{MAGIC}: popup items {pb.split(':')[0]}>{pa.split(':')[0]}, expected 13>25")
    if not pa.split(":", 1)[1].startswith("Copy|Paste|-|Scale Bar..."):
        out.append(f"{MAGIC}: the popup does not begin with the macro set's own command list")
    mb, ma = halves(row["macros"])
    if (int(mb.split(":")[0]), int(ma.split(":")[0])) != (12, 16):
        out.append(f"{MAGIC}: Plugins>Macros items {mb.split(':')[0]}>{ma.split(':')[0]}, "
                   f"expected 12>16")
    sb, sa = halves(row["shortcuts"])
    if not (sb.startswith("57/1/") and sa == "62/0"):
        out.append(f"{MAGIC}: shortcuts {sb}>{sa}, expected 57/1/... > 62/0")
    for term in ("tool", "frame"):
        x, y = halves(row[term])
        if x != y:
            out.append(f"{MAGIC}: `{term}` moved {x}>{y}; the discharge predicts it does not")

    # ---- 7. the leak, and the two rows' reach
    for run in RUNS:
        for spec in SPECIMENS:
            rows = by_pos(T[f"{run}.{spec}"])
            ctrl = {t: halves(rows["control"][t])[0] for t in TERMS}
            sent = {t: halves(rows["sentinel"][t])[0] for t in TERMS}
            got = tuple(t for t in TERMS if ctrl[t] != sent[t])
            if got != LEAKS[run]:
                out.append(f"{run}.{spec}: leaks {got}, expected {LEAKS[run]}")
    stable = tuple(t for t in TERMS if t not in set(LEAKS["rm"]))
    if stable != ("barlabels", "tool", "frame"):
        out.append(f"terms that never leak are {stable}, expected barlabels, tool, frame")
    total, per = leak_reach()
    if total != 1806:
        out.append(f"leak reach re-derives to {total} cells, the ruling says 1806")
    if per.get("tools") != 225 or per.get("cmds") != 2:
        out.append(f"per-term reach wrong: tools={per.get('tools')} (want 225), "
                   f"cmds={per.get('cmds')} (want 2)")
    if total <= 1034:
        out.append(f"the reach {total} is not larger than #174's 1034; one of them is stale")

    # ---- 8. `Refresh Menus` is the other row's partial repair, and the orphan it leaves
    for spec in SPECIMENS:
        rows = by_pos(T[f"mr.{spec}"])
        ctrl = {t: halves(rows["control"][t])[0] for t in TERMS}
        sent = {t: halves(rows["sentinel"][t])[0] for t in TERMS}
        for term in REFRESH_REPAIRS:
            if ctrl[term] != sent[term]:
                out.append(f"mr.{spec}: `{term}` was supposed to come back exactly and did not")
        if ctrl[REFRESH_LEAVES_ORPHAN] == sent[REFRESH_LEAVES_ORPHAN]:
            out.append(f"mr.{spec}: `{REFRESH_LEAVES_ORPHAN}` came back clean; the ruling says "
                       f"resetTools() leaves an emptied popup behind")
        if not sent[REFRESH_LEAVES_ORPHAN].startswith(ctrl[REFRESH_LEAVES_ORPHAN]):
            out.append(f"mr.{spec}: `{REFRESH_LEAVES_ORPHAN}` is "
                       f"{sent[REFRESH_LEAVES_ORPHAN]}, expected the control's reading plus an "
                       f"orphan slot")

    # ---- 9. the repair, against the CONTROL and not against the sentinel
    for key, rows in T.items():
        d = by_pos(rows)
        ctrl = {t: halves(d["control"][t])[0] for t in TERMS}
        rest = {t: halves(d["restore"][t])[0] for t in TERMS}
        sent = {t: halves(d["sentinel"][t])[0] for t in TERMS}
        residue = tuple(t for t in TERMS if ctrl[t] != rest[t])
        if residue != RESTORE_RESIDUE:
            out.append(f"{key}: restore residue {residue}, expected {RESTORE_RESIDUE}")
        if all(rest[t] == sent[t] for t in TERMS):
            out.append(f"{key}: the restore row agrees with the sentinel on every term, so it "
                       f"is measuring nothing")
        tally = E[key].get("restoreStatics()", "")
        if "0 failed" not in tally:
            out.append(f"{key}: restoreStatics() reports `{tally}`")
        if "refilled in place" not in tally:
            out.append(f"{key}: restoreStatics() no longer refills anything in place -- that is "
                       f"the half that undoes a mutation rather than an assignment")

    # ---- 10. the click path arms what IJ.run does not
    for key, rows in T.items():
        d = by_pos(rows)
        click = d["click"]
        if click["label"] != REFRESH:
            out.append(f"{key}: the click row drives {click['label']}, expected {REFRESH}")
            continue
        cb, ca = halves(click["macroinst"])
        if "ARMED" not in ca:
            out.append(f"{key}: the click path left macroinst `{ca}`; Executer.run() does not "
                       f"set IJ.macroRunning, so MacroInstaller.java:112 must park the AutoRun")
        _rb, ra = halves(d["first" if key.startswith("rm") else "second"]["macroinst"])
        if "ARMED" in ra:
            out.append(f"{key}: the IJ.run path left macroinst `{ra}`; IJ.java:324 sets "
                       f"macroRunning, so the branch must NOT be taken")

    # ---- 11. the Java-side walk agrees with the committed native reading
    tops = native_tops()
    if tops != NATIVE_TOPS:
        out.append(f"pyfiji.fiji_menubar.LABEL_WIDTHS is now {tops}, not {NATIVE_TOPS}")
    for key, rows in T.items():
        for r in rows:
            for side in halves(r["barlabels"]):
                added, _, labels = side.partition(":")
                if tuple(labels.split("|")) != tops:
                    out.append(f"{key}/{r['pos']}: top-level labels {labels}, but the native "
                               f"HMENU reading has {'|'.join(tops)}")
                    break
                if added != f"{len(tops)}+0":
                    out.append(f"{key}/{r['pos']}: barlabels counts `{added}`; a non-zero "
                               f"second figure means setHelpMenu stopped adding and the walk "
                               f"needed getHelpMenu() after all")
                    break

    # ---- 12. the branch's population, re-derived off the pinned source
    if IJ_SRC.is_dir():
        files, sites = flag_readers()
        if len(files) != MACRO_FLAG_READERS_FILES or sites != MACRO_FLAG_READERS_SITES:
            out.append(f"IJ.isMacro()/macroRunning() readers are now {len(files)} files / "
                       f"{sites} sites, the ruling says {MACRO_FLAG_READERS_FILES} / "
                       f"{MACRO_FLAG_READERS_SITES}")
        hit = corpus_rows_backed_by(files)
        if len(hit) != MACRO_FLAG_CORPUS_ROWS:
            out.append(f"{len(hit)} corpus rows are backed by a class that reads the flag, the "
                       f"ruling says {MACRO_FLAG_CORPUS_ROWS}")
    return out


def print_rows(out=sys.stdout) -> None:
    T = tables()
    for label, key in ((REFRESH, "rm.a"), (MAGIC, "mr.a")):
        row = T[key][1]
        print(f"{label}  (index {INDEX[label]} of {CORPUS_ROWS}, reach "
              f"{CORPUS_ROWS - 1 - INDEX[label]} rows, from `{key}`'s pristine control)",
              file=out)
        for term in TERMS:
            b, a = halves(row[term])
            mark = "  " if b == a else "->"
            print(f"  {mark} {term:10s} {b}", file=out)
            if b != a:
                print(f"     {'':10s} {a}", file=out)
        print(f"     dialogs   {row['dlg']}", file=out)
        print(file=out)
    print("the three predictions the discharge made", file=out)
    for claim, verdict in MAGIC_PREDICTIONS:
        print(f"  * {claim}", file=out)
        for line in _wrap(verdict, 92):
            print(f"      {line}", file=out)
    print(file=out)
    print("surfaces the discharge did not name", file=out)
    for term, why in MAGIC_UNNAMED.items():
        print(f"  * {term}: ", end="", file=out)
        lines = _wrap(why, 84)
        print(lines[0], file=out)
        for line in lines[1:]:
            print(f"      {line}", file=out)


def print_terms(out=sys.stdout) -> None:
    total, per = leak_reach()
    T = tables()
    ctrl = by_pos(T["rm.a"])["control"]
    print(f"{'term':11s} {'leaks from':22s} {'reach':>6s}  control reading", file=out)
    for term in TERMS:
        owners = sorted((lbl for lbl in MOVES if term in MOVES[lbl]), key=lambda l: INDEX[l])
        who = owners[0] if owners else "-"
        reach = per.get(term, 0)
        val = halves(ctrl[term])[0]
        print(f"{term:11s} {who:22s} {reach:6d}  {val[:60]}", file=out)
    print(file=out)
    print(f"{total} cells, against #174's 1034 and #173's 178. Three terms never move: "
          f"barlabels, tool, frame.", file=out)
    print(f"`Refresh Menus` is at index {INDEX[REFRESH]} of {CORPUS_ROWS}, so its own leak "
          f"reaches {CORPUS_ROWS - 1 - INDEX[REFRESH]} cells -- it is already almost last, "
          f"and that is where it belongs.", file=out)
    print(f"`{MAGIC}` is at {INDEX[MAGIC]}, so each of its eight terms reaches "
          f"{CORPUS_ROWS - 1 - INDEX[MAGIC]}. `Refresh Menus` would repair four of them, "
          f"{INDEX[REFRESH] - INDEX[MAGIC] - 1} rows too late.", file=out)


def _wrap(text: str, width: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}" if cur else w
    if cur:
        lines.append(cur)
    return lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="assert the whole ruling; exit 1 on any")
    ap.add_argument("--rows", action="store_true", help="the two rows, cell by cell")
    ap.add_argument("--terms", action="store_true", help="the fourteen terms and their reach")
    args = ap.parse_args(argv)
    if args.rows:
        print_rows()
    if args.terms:
        if args.rows:
            print()
        print_terms()
    if args.check or not (args.rows or args.terms):
        bad = findings()
        if bad:
            print(f"FAIL: {len(bad)} finding(s)")
            for line in bad:
                print(f"  - {line}")
            return 1
        total, _ = leak_reach()
        print(f"OK: {len(LAUNCHES)} launches, {len(POSITIONS)} positions, {len(TERMS)} terms; "
              f"12 of {len(TERMS)} invariant across specimens; {REFRESH} loses "
              f"{REFRESH_BEFORE['cmds'] - REFRESH_AFTER['cmds']} commands and "
              f"{REFRESH_BEFORE['leaves'] - REFRESH_AFTER['leaves']} leaves; "
              f"{len(LEAKS['rm'])} terms leak into {total} cells and restoreStatics() puts all "
              f"of them back")
    return 0


if __name__ == "__main__":
    sys.exit(main())
