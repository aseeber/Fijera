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

The `tier` pane adds a third kind of assertion, and it is aimed at the *reference*
rather than at PyFiji: an effect reference that gets the split wrong is worse than no
reference, because every command ticket's scope is a query against it. So the pane
fails when the two controls disagree with themselves, and when a row that writes pixels
by contract comes back invariant. See [ADR 0014](../docs/adr/0014-evidence-tiers.md).

SEVEN PANES
===========
  counts      the inventory's own decomposition -- leaves, submenus, orphans
  origin      rows by the jar their class lives in: `ij-1.54p.jar` is transcribable,
              anything else is a Fiji plugin with no ij1 source to transcribe
  mechanism   rows by what the class implements, then the backing classes ranked by
              rows-per-class -- the leverage ranking, since `PlugInFilter` rows
              share one runner and a class backing 20 rows is one file
  dead        leaves with no command-table entry at all: ij1's hardcoded chain
  tier        what each command actually changed, and so how much evidence it owes:
              the invariant/specimen-dependent split against the interface floor,
              the five outcomes, and the submenus ranked as ticket candidates
  pyfiji      PyFiji's QMenuBar against Fiji's MenuBar, and its registry against
              Fiji's command table
  keys        Fiji's shortcut table against PyFiji's accelerators

`--pane` limits it. Exit status is 0 when PyFiji invents nothing and the effect
reference is self-consistent.
"""
from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"

IJ1_JAR_PREFIX = "ij-"          # `ij-1.54p.jar`: the only source this project transcribes

#: `ij1/menus.py:598` renders a submenu it has no table for as this single row. It is
#: scaffolding on purpose, so it is not a transcription error — but it is a label no
#: Fiji has, and counting them is the clearest measure of how much menu is still
#: hollow. Named here so `--check` can tell a placeholder from an invented label.
PLACEHOLDER = "(contents)"

#: The classes in `ij1/executer.py` that answer a click by **refusing**, named here
#: rather than tested for one at a time. There are two now (#47): `NotBuilt` names the
#: ij1 class a row would have reached, and `NeedsDecoder` names what *PyFiji* lacks —
#: which is the only honest message for the 25 `File ▸ Open Samples` rows whose ij1
#: class is `ij.plugin.URLOpener`, a class #45's later tickets build.
#:
#: Two panes below count "registered but not built" and both used to spell it
#: `f.__name__ != "NotBuilt"`, which would have counted every one of those 25 as a
#: working command — a survey that reported 43 commands running where 18 do.
REFUSALS = ("NotBuilt", "NeedsDecoder")


def is_built(factory):
    """Does this registration actually run something?

    A refusal is registered exactly like a command and differs only in what it does
    when clicked, which is the point of ADR 0008's registry — so the distinction has
    to be drawn on the class, and it is drawn in one place.
    """
    return factory.__name__ not in REFUSALS


def read_tsv(name):
    p = WAYFINDER / name
    if not p.exists():
        raise SystemExit(f"missing reference {p} -- run tools/command_inventory.js in Fiji")
    # `re.split(r"\r?\n")`, not `splitlines()` and not `split("\n")`.
    #
    # Not `split("\n")`: git converts these files to CRLF on a fresh checkout, and
    # splitting on the newline alone leaves a `\r` welded to the last column of every
    # row -- so `super` and `value` would silently stop matching.
    #
    # Not `splitlines()` either, which was the first fix and was too generous. It breaks
    # on **every** Unicode line boundary, `\x0b` and `\x85` and ` ` among them, and
    # `command-effects.tsv` earns that: two rows are handed a TIFF where they expect text
    # and echo its header, so eight vertical tabs turned 168 rows into 176 -- for this
    # reader and not for the file. `command_effects.js`'s `tsv()` now strips C0 controls
    # at the source; this is the second, independent guarantee, because a reference is
    # read by more tools than the one that wrote it.
    #
    # Still no `.strip()` anywhere: ij1 disambiguates duplicate labels with a *trailing
    # space*, and trimming merges nine distinct commands.
    lines = [l for l in re.split(r"\r?\n", p.read_text(encoding="utf-8")) if l != ""]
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


# ------------------------------------------------------------------ the tier pane
#: The two rows of `command-effects.tsv` that are not commands. `<no command>` runs the
#: precondition and nothing else; `<unrecognised command>` sends a label no command
#: table has through the whole harness. Named here so the checks can find them and the
#: counts can leave them out.
CONTROL_NOTHING = "<no command>"
CONTROL_HARNESS = "<unrecognised command>"
CONTROLS = (CONTROL_NOTHING, CONTROL_HARNESS)

#: `PlugInFilter` and `ExtendedPlugInFilter` write pixels by contract, so their effect
#: cannot be identical on an 8-bit stack and a 16-bit one. `iface` is measured rather
#: than judged, which is what makes this a floor and not an opinion: it can promote a
#: row to specimen-dependent, never demote one. An invariant row here means the
#: reference is wrong, and saying so is the first job of this pane.
PIXEL_WRITERS = ("PlugInFilter", "ExtendedPlugInFilter")

def rewrote_pixels(after):
    """Did this pass change the front image's pixels *without* changing which image it is?

    The floor ADR 0014 wanted, expressed as a predicate over the observable instead of as
    a claim about an interface -- and it is a better floor for being measured. Asserting
    it on `iface` fires 22 times with three different legitimate explanations, so it would
    need a list of names to stay green; asserting it on `img.px` alone is wrong, because
    54 invariant rows move that digest by *fronting a different image* -- every
    `File > Open Samples` row among them.

    `img.px` moving while `img.title` stays put is the thing that cannot be
    specimen-independent: the same image's pixels ended up different, and an 8-bit
    64x64x17 stack and a 16-bit 96x64x16 one cannot agree on what they ended up as. 80
    rows do it and all 80 are specimen-dependent, so this covers all 422 rows rather than
    the 105 and needs no exemptions.
    """
    return "img.px=" in after and "img.title=" not in after


def effects():
    return read_tsv("command-effects.tsv")


def pane_tier(report):
    print("\n== tier: what each command changed, and so what evidence it owes ==")
    rows = effects()
    by_label = {r["label"]: r for r in rows}
    cmds = [r for r in rows if r["label"] not in CONTROLS]
    ij1 = [r for r in leaves() if kind_of(r) in IJ1_KINDS]
    iface_of = {r["label"]: r["iface"] for r in ij1}

    print(f"  {len(cmds)} commands measured against both specimens")
    for row in read_tsv("command-effects-env.tsv"):
        if row["what"].startswith(("specimen ", "window location", "options string",
                                   "excluded rows", "preference keys")):
            report.note(f"{row['what']:<42} {row['value']}")

    # ---- the controls, first, because everything below is only as good as these
    report.note()
    nothing = by_label.get(CONTROL_NOTHING)
    if nothing is None:
        report.fail("no `<no command>` control row in the reference")
    elif nothing["obs_a"] == "-" and nothing["obs_b"] == "-":
        report.ok("control: the precondition alone moves nothing, on both specimens")
    else:
        report.fail("control: the precondition alone moved something",
                    f"a={nothing['obs_a'][:120]} b={nothing['obs_b'][:120]}")
        report.note("every row's observable is contaminated by exactly that much.")

    harness = by_label.get(CONTROL_HARNESS)
    if harness is None:
        report.fail("no `<unrecognised command>` control row in the reference")
    elif harness["tier"] == "invariant":
        report.ok("control: the harness's own footprint is the same on both specimens")
        report.note(f"and it is: {harness['after_a'][:150]}")
    else:
        report.fail("control: the harness's own footprint differs between the passes",
                    f"a={harness['after_a'][:120]}  b={harness['after_b'][:120]}")

    # ---- the interface floor
    report.note()
    wrote = [r for r in cmds
             if rewrote_pixels(r["after_a"]) or rewrote_pixels(r["after_b"])]
    bad = [r for r in wrote if r["tier"] == "invariant"]
    if bad:
        report.fail(f"{len(bad)} row(s) rewrote the same image's pixels and came back "
                    f"invariant", "the reference is wrong, not the rows")
        table([(r["label"], iface_of.get(r["label"]), r["after_a"][:70]) for r in bad],
              [30, 24, 70])
    else:
        report.ok(f"all {len(wrote)} rows that rewrote the same image's pixels are "
                  f"specimen-dependent")

    # And what ADR 0014 asked for, kept as a *report* because asserting it is asserting
    # something false. `PlugInFilter` does not mean "writes pixels": `setup()`'s returned
    # capability flags do. `Printer.setup` returns DONE for arg=setup (`:23`) and
    # `LutViewer.setup` returns DOES_ALL+NO_UNDO+NO_CHANGES (`:20`).
    inv_filters = [r for r in cmds
                   if r["tier"] == "invariant" and iface_of.get(r["label"]) in PIXEL_WRITERS]
    threw = [r for r in inv_filters if r["outcome"] == "THREW"]
    inert = [r for r in inv_filters if r["outcome"] == "OK" and r["after_a"] == "-"]
    rest = [r for r in inv_filters if r not in threw and r not in inert]
    report.note()
    report.note(f"{len(inv_filters)} of the PlugInFilter/ExtendedPlugInFilter rows are "
                f"invariant, which ADR 0014 expected to be zero. Measured, they are three "
                f"things and none of them is a wrong reference:")
    report.note(f"  {len(threw)} refused for want of a specimen of the right kind -- "
                f"\"8-bit binary image (0 and 255) required\" and its kin. **This is ADR "
                f"0014's NOT RUN outcome arriving as a refusal**, which is why the "
                f"reference never emits NOT RUN for that reason: ij1 does not decline, it "
                f"errors, and an identical error on both specimens reads as invariant.")
    table([(r["label"], re.sub(r".*log=", "", r["after_a"])[:72]) for r in threw], [26, 72])
    report.note(f"  {len(inert)} ran and moved nothing -- a GenericDialog OK'd with its "
                f"own defaults writes back what was already there, or the operation is a "
                f"genuine no-op on this data (no outliers to remove, no negatives to abs)")
    table([(r["label"],) for r in inert], [30])
    report.note(f"  {len(rest)} had a real effect that is genuinely specimen-independent "
                f"-- a new window, or the ResultsTable")
    table([(r["label"], r["after_a"][:66]) for r in rest], [26, 66])

    # One label is one entry in `Menus.getCommands()`, so every menu row sharing a label
    # shares a class and therefore an interface. Asserted rather than assumed, because
    # `iface_of` is keyed on the label and a collision would silently judge one row by
    # another row's interface.
    per_label = collections.defaultdict(set)
    for r in ij1:
        per_label[r["label"]].add(r["iface"])
    clashes = {l: sorted(v) for l, v in per_label.items() if len(v) > 1}
    if clashes:
        report.fail(f"{len(clashes)} label(s) map to more than one interface",
                    f"the floor check would judge a row by another row's: {clashes}")

    # ---- completeness: every ij1-backed label measured, nothing invented
    report.note()
    want = {r["label"] for r in ij1}
    have = {r["label"] for r in cmds}
    missing = sorted(want - have)
    extra = sorted(have - want)
    if missing:
        report.fail(f"{len(missing)} ij1-backed label(s) with no row in the reference")
        table([(m,) for m in missing[:20]], [60])
    else:
        report.ok(f"all {len(want)} ij1-backed labels have a row")
    if extra:
        report.fail(f"{len(extra)} row(s) name a label no ij1-backed menu row has")
        table([(e,) for e in extra[:20]], [60])

    # ---- the split
    print("\n  the split, by label:")
    tiers = collections.Counter(r["tier"] or "(not measured)" for r in cmds)
    table([(n, t) for t, n in tiers.most_common()], [6, 30])

    print("\n  the five outcomes:")
    table([(n, o) for o, n in
           collections.Counter(r["outcome"] for r in cmds).most_common()], [6, 30])

    # What the instrument saw *nothing* of. ADR 0014 assigned NO INSTRUMENT by reading —
    # `SimpleCommands`' seven `showdir*` rows and `BrowserLauncher`'s five. This is the
    # same set arrived at by measuring, and the two are not the same size: a row whose
    # effect the reference cannot see and a row that genuinely does nothing are
    # indistinguishable *with a full precondition*, which is exactly why the precondition
    # is printed beside it. Every one of these is a row a later ticket must look at
    # before believing it is a no-op.
    silent = [r for r in cmds if r["after_a"] == "-" and r["after_b"] == "-"]
    flagged = [r for r in silent if r["outcome"] == "NO INSTRUMENT"]
    print(f"\n  {len(silent)} row(s) moved nothing the reference can see:")
    report.note(f"{len(flagged)} of them are already flagged NO INSTRUMENT by class and "
                f"argument; the other {len(silent) - len(flagged)} are not, and each is "
                f"either a true no-op or a gap this instrument has.")
    table([(r["label"], r["klass"].replace("ij.plugin.", "").replace("ij.", ""),
            r["arg"], r["outcome"]) for r in silent[:20]], [30, 26, 18, 16])
    if len(silent) > 20:
        report.note(f"... and {len(silent) - 20} more")

    with_dlg = [r for r in cmds if "dlg=" in r["after_a"] or "dlg=" in r["after_b"]]
    threw = [r for r in cmds if "threw=" in r["after_a"] or "threw=" in r["after_b"]]
    report.note()
    report.note(f"{len(with_dlg)} row(s) put up a modal dialog the dismisser had to "
                f"cancel, and {len(threw)} threw or refused. Both are recorded as part "
                f"of the effect rather than as a failure to measure.")

    print("\n  the split against the interface floor:")
    grid = collections.Counter(
        (iface_of.get(r["label"], "(not in the inventory)"), r["tier"] or "(not measured)")
        for r in cmds)
    ifaces = sorted({k[0] for k in grid})
    order = ["invariant", "specimen-dependent", "(not measured)"]
    table([("iface", *order)], [26, 12, 20, 16])
    for i in ifaces:
        table([(i, *[grid.get((i, t), 0) for t in order])], [26, 12, 20, 16])

    # ---- the ticket queue. A ticket is one submenu at one tier (ADR 0014), so this
    # table *is* the queue: rows, not labels, because a submenu holds rows.
    print("\n  submenus ranked by invariant rows -- one submenu at one tier is a ticket:")
    per = collections.defaultdict(collections.Counter)
    klasses = collections.defaultdict(set)
    for r in ij1:
        eff = by_label.get(r["label"])
        tier = (eff["tier"] or "(not measured)") if eff else "(no row)"
        sub = r["path"].rsplit(" > ", 1)[0]
        per[sub][tier] += 1
        if tier == "invariant":
            klasses[sub].add(r["klass"])
    ranked = sorted(per.items(), key=lambda kv: -kv[1]["invariant"])
    table([("rows", "inv", "spec", "inv-cls", "submenu")], [6, 6, 6, 9, 50])
    for sub, c in ranked[:15]:
        table([(sum(c.values()), c["invariant"], c["specimen-dependent"],
                len(klasses[sub]), sub)], [6, 6, 6, 9, 50])
    inv_rows = sum(c["invariant"] for _s, c in per.items())
    report.note()
    report.note(f"{inv_rows} of the {len(ij1)} ij1-backed rows are invariant, in "
                f"{sum(1 for _s, c in per.items() if c['invariant'])} of {len(per)} submenus")

    # ---- where a class disagrees with itself. ADR 0014's reason the class cannot be
    # the unit, now measured rather than argued from `Commands`.
    print("\n  classes whose rows do not all sit at the same tier:")
    byklass = collections.defaultdict(collections.Counter)
    for r in ij1:
        eff = by_label.get(r["label"])
        byklass[r["klass"]][(eff["tier"] if eff else "") or "(not measured)"] += 1
    # Only a genuine invariant-vs-specimen-dependent split counts. A class holding one
    # excluded row would otherwise show up here for having an unmeasured one, which is
    # a different fact and belongs in the outcome counts.
    split = {k: c for k, c in byklass.items()
             if c["invariant"] and c["specimen-dependent"]}
    table([(sum(c.values()), c["invariant"], c["specimen-dependent"],
            k.replace("ij.plugin.", "").replace("ij.", ""))
           for k, c in sorted(split.items(), key=lambda kv: -sum(kv[1].values()))[:12]],
          [6, 6, 6, 40])
    report.note()
    report.note(f"{len(split)} of {len(byklass)} classes span more than one tier, which "
                f"is why the ticket unit is the submenu and not the class.")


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
    built = [l for l, (f, _a) in commands.items() if is_built(f)]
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
    # `len(holes)` and not a literal: the count was written down as 29 and #47 took it
    # to 28, so the sentence would have contradicted the one above it.
    report.note(f"standing in for the {behind} rows Fiji has behind those same "
                f"{len(holes)} titles.")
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
    # Three buckets, not two. "Registered" is not "works": 72 of PyFiji's 90 commands
    # refuse, either by naming the ij1 class they would need or -- since #47 -- by
    # naming the decoder PyFiji has not got. An accelerator that reaches one of those
    # has a *different* kind of gap behind it from one bound to a row with nothing
    # registered at all.
    built = {l for l, (f, _a) in commands.items() if is_built(f)}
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
         "dead": pane_dead, "tier": pane_tier, "pyfiji": pane_pyfiji, "keys": pane_keys}
ORDER = ["counts", "origin", "mechanism", "dead", "tier", "pyfiji", "keys"]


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
              f"something Fiji does not have, or the effect reference contradicts "
              f"itself")
        return 1
    print("PyFiji invents nothing, and the effect reference is self-consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
