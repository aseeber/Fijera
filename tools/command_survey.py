"""What the team's Fiji has, what backs each row, and where PyFiji stands against it.

    "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
        --run tools/command_inventory.js
    python tools/command_survey.py
    python tools/command_survey.py --check

`tools/command_inventory.js` walks Fiji's real `java.awt.MenuBar`, joins every leaf
to `Menus.getCommands()`, and asks each backing class which jar it came from and
what it implements. This reads the TSVs it wrote, and walks **PyFiji's own
`QMenuBar`** the same way — constructed but never shown, so the labels are the ones
a user would click.

Needs Fiji *once*. After that the TSVs are committed under `docs/wayfinder/` and
everything here runs anywhere.

WHY THE COMPARISON IS ASYMMETRIC
================================
PyFiji is deliberately incomplete, so a row Fiji has and PyFiji lacks is a *plan*,
not a defect, and `--check` does not fail on it. A row **PyFiji has and Fiji does
not** is a different thing: `ij1/menus.py` is hand-written from a source read, and a
label that no running Fiji shows is a transcription error that no test could have
caught until now. Same for a registered command whose label Fiji has never heard of.
Those two are what set the exit status.

SIX PANES
=========
  counts      the inventory's own decomposition -- leaves, submenus, orphans
  origin      rows by the jar their class lives in: `ij-1.54p.jar` is transcribable,
              anything else is a Fiji plugin with no ij1 source to transcribe
  mechanism   rows by what the class implements, then the backing classes ranked by
              rows-per-class -- the leverage ranking, since `PlugInFilter` rows
              share one runner and a class backing 20 rows is one file
  dead        leaves with no command-table entry at all: ij1's hardcoded chain
  pyfiji      PyFiji's QMenuBar against Fiji's MenuBar, and its registry against
              Fiji's command table
  keys        Fiji's shortcut table against PyFiji's accelerators

`--pane` limits it. Exit status is 0 when PyFiji invents nothing.
"""
from __future__ import annotations

import argparse
import collections
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"

IJ1_JAR_PREFIX = "ij-"          # `ij-1.54p.jar`: the only source this project transcribes

#: `ij1/menus.py:598` renders a submenu it has no table for as this single row. It is
#: scaffolding on purpose, so it is not a transcription error — but it is a label no
#: Fiji has, and counting them is the clearest measure of how much menu is still
#: hollow. Named here so `--check` can tell a placeholder from an invented label.
PLACEHOLDER = "(contents)"


def read_tsv(name):
    p = WAYFINDER / name
    if not p.exists():
        raise SystemExit(f"missing reference {p} -- run tools/command_inventory.js in Fiji")
    # `splitlines()`, not `split("\n")`: git converts these files to CRLF on a fresh
    # checkout, and splitting on the newline alone leaves a `\r` welded to the last
    # column of every row -- so `super` and `value` would silently stop matching.
    # Still no `.strip()` anywhere: ij1 disambiguates duplicate labels with a
    # *trailing space*, and trimming merges five distinct commands into two.
    lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l != ""]
    header = lines[0].split("\t")
    return [dict(zip(header, line.split("\t"))) for line in lines[1:]]


class Report:
    def __init__(self):
        self.failures = 0

    def fail(self, label, detail=""):
        self.failures += 1
        print(f"  FAIL  {label}")
        if detail:
            print(f"        {detail}")

    def ok(self, label, detail=""):
        print(f"  ok    {label}")
        if detail:
            print(f"        {detail}")

    def note(self, text=""):
        print(f"        {text}" if text else "")


def table(rows, widths):
    for row in rows:
        print("        " + "  ".join(
            str(c).ljust(w) if i < len(widths) - 1 else str(c)
            for i, (c, w) in enumerate(zip(row, widths))))


# --------------------------------------------------------------------- panes
def pane_counts(report):
    print("\n== counts: what the inventory found ==")
    for row in read_tsv("command-inventory-env.tsv"):
        report.note(f"{row['what']:<40} {row['value']}")


def leaves():
    return [r for r in read_tsv("command-inventory.tsv") if r["kind"] != "submenu"]


def kind_of(row):
    """Is there ij1 source behind this row?

    The class's *package* is the signal and the jar is the corroboration, not the
    other way round: 31 rows are backed by `ij.*` classes whose `getCodeSource()`
    location is **null**, because Fiji reloads a patched ij1 through its own
    classloader (`ij1-patcher`). Reading the jar column alone undercounts the
    transcribable rows by exactly those 31 -- `ij.plugin.Hotkeys`,
    `ij.plugin.CommandFinder`, `ij.plugin.frame.RoiManager` among them, which are
    hardly peripheral.

    And 105 rows have no class at all: Fiji's legacy bridge registers a SciJava
    command or a script under a `command:` or `script:` prefix, so the value in
    `Menus.getCommands()` is a *name*, not a class name. Those cannot be resolved,
    and reporting them as "would not load" reads as a measurement failure when it is
    the answer.
    """
    entry, klass, origin = row["entry"], row["klass"], row["origin"]
    if entry == "NONE":
        return "no command-table entry"
    if klass.startswith("command:") or klass.startswith("script:"):
        return "SciJava command or script"
    if klass.startswith("ij."):
        return "ij1 class" if origin.startswith(IJ1_JAR_PREFIX) else "ij1 class, reloaded by Fiji"
    return "Fiji plugin class"


IJ1_KINDS = ("ij1 class", "ij1 class, reloaded by Fiji")


def pane_origin(report):
    print("\n== origin: is there ij1 source behind each row? ==")
    rows = leaves()
    print(f"  {len(rows)} menu leaves")
    table([(n, k) for k, n in collections.Counter(kind_of(r) for r in rows).most_common()],
          [6, 34])
    ij1 = [r for r in rows if kind_of(r) in IJ1_KINDS]
    report.note()
    report.note(f"{len(ij1)} rows are backed by an `ij.*` class -- these have source to "
                f"transcribe, which is the only method this project has.")
    report.note(f"{len(rows) - len(ij1)} do not, and each is a scope question rather "
                f"than a ticket.")
    report.note()
    report.note("the plugin jars behind the rest:")
    jars = collections.Counter(r["origin"] for r in rows
                               if kind_of(r) == "Fiji plugin class")
    table([(n, o) for o, n in jars.most_common(12)], [6, 40])
    report.note(f"... and {max(0, len(jars) - 12)} more jars")


def pane_mechanism(report):
    print("\n== mechanism: what the backing classes implement ==")
    rows = leaves()
    ij1 = [r for r in rows if kind_of(r) in IJ1_KINDS]
    print(f"  all {len(rows)} leaves, by interface:")
    table([(n, i or "(no entry)")
           for i, n in collections.Counter(r["iface"] for r in rows).most_common()],
          [6, 30])
    print(f"\n  the {len(ij1)} ij1-backed leaves, by interface:")
    table([(n, i or "(no entry)")
           for i, n in collections.Counter(r["iface"] for r in ij1).most_common()],
          [6, 30])

    print("\n  ij1 classes ranked by rows they back -- one file, this many rows:")
    per = collections.Counter(r["klass"] for r in ij1 if r["klass"])
    table([(n, k.replace("ij.plugin.", "").replace("ij.", ""),
            next(r["iface"] for r in ij1 if r["klass"] == k))
           for k, n in per.most_common(25)], [6, 34, 24])
    multi = sum(n for k, n in per.items() if n > 1)
    report.note()
    report.note(f"{len(per)} distinct ij1 classes back {sum(per.values())} rows; "
                f"{multi} of those rows sit on a class that backs more than one")


def pane_dead(report):
    print("\n== dead: leaves with no entry in the command table ==")
    rows = [r for r in leaves() if r["entry"] == "NONE"]
    # The recent-file rows are the ones command_inventory.js redacted. They are user
    # state, so they inflate this count without being menu at all -- separated rather
    # than dropped, because a row that vanishes is how a divergence becomes invisible.
    recent = [r for r in rows if r["label"].startswith("<recent ")]
    rows = [r for r in rows if not r["label"].startswith("<recent ")]
    print(f"  {len(rows)} rows are on screen with nothing in `Menus.getCommands()`")
    report.note("ij1 dispatches these through its own chain rather than the table;")
    report.note("they are the rows a click reaches without a registered command.")
    report.note(f"plus {len(recent)} redacted `File > Open Recent` rows, which are the "
                f"paths of recently-opened files rather than menu structure.")
    report.note()
    by_menu = collections.Counter(r["path"].rsplit(" > ", 1)[0] for r in rows)
    table([(n, p) for p, n in by_menu.most_common()], [6, 50])


# ------------------------------------------------------- PyFiji's own menu bar
_PYFIJI = None


def pyfiji_rows():
    """Walk PyFiji's QMenuBar the way the JS walks Fiji's MenuBar.

    Constructed, never shown -- measuring.md's rule, since the offscreen QPA has no
    font database and `show()` is not needed for either labels or metrics.

    Memoised, and that is not an optimisation: `prefs.load()` raises
    `PrefsLoadedTooLate` the second time, because by then the modules that read a
    preference at import have been imported. Two panes want these rows, and calling
    twice is exactly the ordering ij1 guarantees at `ImageJ.java:160`.
    """
    global _PYFIJI
    if _PYFIJI is not None:
        return _PYFIJI
    sys.path.insert(0, str(ROOT / "src"))
    from pyfiji.ij1 import prefs
    prefs.load()            # before importing anything that reads a pref at import
    from PySide6.QtWidgets import QApplication

    from pyfiji.ij1 import executer
    from pyfiji.ui.main_window import MainWindow

    QApplication.instance() or QApplication(sys.argv[:1])
    win = MainWindow()

    out = []

    def walk(menu, prefix):
        for act in menu.actions():
            if act.isSeparator():
                continue
            sub = act.menu()
            label = act.text().split("\t")[0].replace("&", "")
            if sub is not None:
                walk(sub, f"{prefix} > {label}")
                continue
            out.append({
                "path": f"{prefix} > {label}",
                "label": label,
                "accel": act.shortcut().toString(),
                "registered": label in executer.COMMANDS,
            })

    # `.menubar`, not `menuBar()`: MainWindow is a QWidget with ij1's own layout,
    # not a QMainWindow, because ij1's main window is a toolbar and a status line
    # under a menu bar and nothing else.
    for act in win.menubar.actions():
        sub = act.menu()
        if sub is not None:
            walk(sub, act.text().replace("&", ""))
    _PYFIJI = (out, executer.COMMANDS)
    return _PYFIJI


def pane_pyfiji(report):
    print("\n== pyfiji: our menu bar against Fiji's ==")
    ours, commands = pyfiji_rows()
    ref = leaves()
    ref_paths = {r["path"] for r in ref}
    ref_labels = {r["label"] for r in ref}
    by_label = {r["label"]: r for r in ref}

    print(f"  PyFiji shows {len(ours)} leaves; Fiji shows {len(ref)}")

    # A path PyFiji shows that Fiji does not: either the label or the position is
    # wrong, and `ij1/menus.py` is hand-written, so this is the assertion that
    # matters. Split it, because a right label in the wrong menu is a different bug.
    bad_path = [r for r in ours if r["path"] not in ref_paths]
    holes = [r for r in bad_path if r["label"] == PLACEHOLDER]
    bad_path = [r for r in bad_path if r["label"] != PLACEHOLDER]
    invented = [r for r in bad_path if r["label"] not in ref_labels]
    misplaced = [r for r in bad_path if r["label"] in ref_labels]

    if invented:
        report.fail(f"{len(invented)} row(s) PyFiji shows with a label no Fiji menu has")
        table([(r["path"],) for r in invented], [60])
    else:
        report.ok("every label PyFiji shows exists in Fiji's menu bar")

    if misplaced:
        report.fail(f"{len(misplaced)} row(s) whose label Fiji has at a different path")
        table([(r["path"], "Fiji: " + by_label[r["label"]]["path"]) for r in misplaced],
              [44, 50])
    else:
        report.ok("every row PyFiji shows sits where Fiji shows it")

    unknown = sorted(l for l in commands if l not in ref_labels)
    if unknown:
        report.fail(f"{len(unknown)} registered command(s) with a label Fiji does not have")
        table([(l,) for l in unknown], [50])
    else:
        report.ok(f"all {len(commands)} registered commands name a label Fiji has")

    # Not a failure -- this is the plan, and the number is the point.
    built = [l for l, (f, _a) in commands.items() if f.__name__ != "NotBuilt"]
    shown = {r["label"] for r in ours}
    report.note()
    # What the placeholders stand for: the rows Fiji actually has *under those
    # parents*, not every deep row in the bar.
    behind = 0
    for hole in holes:
        parent = hole["path"].rsplit(" > ", 1)[0] + " > "
        behind += sum(1 for r in ref if r["path"].startswith(parent))
    report.note(f"{len(holes)} submenus open onto a single `{PLACEHOLDER}` row and "
                f"nothing else,")
    report.note(f"standing in for the {behind} rows Fiji has behind those same 29 titles.")
    report.note(f"of Fiji's {len(ref)} leaves, PyFiji puts {len(shown & ref_labels)} on screen,")
    report.note(f"registers {len(commands)} of them, and runs {len(built)}.")
    report.note(f"{len([r for r in ours if not r['registered']])} rows PyFiji shows "
                f"answer a click with nothing at all.")


def pane_keys(report):
    print("\n== keys: Fiji's shortcut table against PyFiji's ==")
    keys = [r for r in read_tsv("command-inventory-keys.tsv")
            if r["table"] == "shortcuts"]
    print(f"  Fiji's `Menus.getShortcuts()` holds {len(keys)} entries")
    on_screen = sum(1 for r in keys if r["in_menubar"] == "yes")
    report.note(f"{on_screen} of them name a row that is on the menu bar")

    ours, commands = pyfiji_rows()
    # Three buckets, not two. "Registered" is not "works": 35 of PyFiji's 53 commands
    # are `NotBuilt`, which answers a click by naming the ij1 class it would need. An
    # accelerator that reaches one of those has a *different* kind of gap behind it
    # from one bound to a row with nothing registered at all.
    built = {l for l, (f, _a) in commands.items() if f.__name__ != "NotBuilt"}
    with_accel = [r for r in ours if r["accel"]]
    runs = [r for r in with_accel if r["label"] in built]
    refuses = [r for r in with_accel if r["registered"] and r["label"] not in built]
    silent = [r for r in with_accel if not r["registered"]]
    report.note()
    report.note(f"PyFiji binds {len(with_accel)} accelerators:")
    report.note(f"  {len(runs)} reach a command that runs")
    table([(r["accel"], r["path"]) for r in runs], [16, 50])
    report.note(f"  {len(refuses)} reach a command that refuses by name")
    table([(r["accel"], r["path"]) for r in refuses], [16, 50])
    report.note(f"  {len(silent)} reach nothing at all")

    fiji_labels = {r["label"] for r in keys}
    ours_labels = {r["label"] for r in with_accel}
    report.note()
    report.note(f"{len(ours_labels - fiji_labels)} of PyFiji's accelerator rows are not "
                f"in Fiji's shortcut table at all")
    for label in sorted(ours_labels - fiji_labels):
        report.note(f"    {label}")


PANES = {"counts": pane_counts, "origin": pane_origin, "mechanism": pane_mechanism,
         "dead": pane_dead, "pyfiji": pane_pyfiji, "keys": pane_keys}
ORDER = ["counts", "origin", "mechanism", "dead", "pyfiji", "keys"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="set the exit status from the two asymmetric assertions")
    ap.add_argument("--pane", choices=ORDER, action="append",
                    help="run only these panes (repeatable)")
    args = ap.parse_args(argv)

    report = Report()
    for name in (args.pane or ORDER):
        PANES[name](report)
    print()
    if report.failures:
        print(f"{report.failures} assertion(s) failed: PyFiji shows or registers "
              f"something Fiji does not have")
        return 1
    print("PyFiji invents nothing: every label and command it has, Fiji has")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
