"""What the team's Fiji has, what backs each row, and where PyFiji stands against it.

    .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/command_inventory.js
    python tools/command_survey.py
    python tools/command_survey.py --check

`tools/command_inventory.js` walks Fiji's real `java.awt.MenuBar`, joins every leaf
to `Menus.getCommands()`, and asks each backing class which jar it came from and
what it implements. This reads the TSVs it wrote, and walks **PyFiji's own
`QMenuBar`** the same way — constructed but never shown, so the labels are the ones
a user would click.

Needs Fiji *once*. After that the TSVs are committed under `docs/wayfinder/` and
everything here runs anywhere.

WHY THE COMPARISON WAS ASYMMETRIC, AND WHAT #74 DID ABOUT IT
============================================================
PyFiji was deliberately incomplete, so a row Fiji has and PyFiji lacks was a *plan*,
not a defect, and `--check` did not fail on it. A row **PyFiji has and Fiji does
not** is a different thing: `ij1/menus.py` is hand-written from a source read, and a
label that no running Fiji shows is a transcription error that no test could have
caught until now. Same for a registered command whose label Fiji has never heard of.

**Those two set the exit status and they were not enough**
([#74](https://github.com/aseeber/PyFiji/issues/74)): a PyFiji missing 800 rows passed both,
so the unenforced direction was not merely unenforced but *unmeasured*. The pane now asserts
it too, at two strengths, because they need different things:

  the subsequence   *every row PyFiji shows is Fiji's, in Fiji's order, separators
                    included* — zero insertions and zero reorderings against the whole
                    1278-row walk. Needs no install, so it holds on every checkout.
  the ratchet       *every row Fiji shows, PyFiji shows*, bar `MISSING_ROW_RATCHET`
                    named rows. A claim about the machine, so it needs `--ijpath` and
                    says so out loud when it has not got one.

Plus the two per-row attributes a comparison of paths cannot see — the accelerator and the
checkbox state — and `PARTITION`, which is ADR 0018 §5's *"every leaf is built, refuses by
name, or is silent"* over the whole tree rather than over one submenu.

**AND ONE OF THOSE TWO WAS VACUOUS FOR 106 OF THE 1077 LEAVES**
([#237](https://github.com/aseeber/PyFiji/issues/237)). The rows `pyfiji.fiji_bridge`
installs reach PyFiji's bar out of `src/pyfiji/fiji_bridge_rows.tsv`, which
`tools/bridge_rows.py` generates **wholly** from the same `command-inventory.tsv` that
`reference_leaves` reads — so for those rows *"every label PyFiji shows exists in Fiji's menu
bar"* was the reference agreeing with itself, and the same chain closed the registry
assertion over the same 106 labels. Relabelling one bridge row in the inventory and
regenerating the way the repo mandates left this pane green, at exit 0, with PyFiji's bar
drawing and `Executer` registering a label no Fiji menu anywhere has. `install_bridge_paths`
is the second opinion — the install's own annotation index and script tree, neither of which
any edit to a committed file can move — and like the ratchet above it needs `--ijpath` and
says so out loud when it has not got one. `CONTEXT.md`'s hundred-and-fourteenth caution, in a
live gate rather than in a test.

The `tier` pane adds a third kind of assertion, and it is aimed at the *reference*
rather than at PyFiji: an effect reference that gets the split wrong is worse than no
reference, because every command ticket's scope is a query against it. So the pane
fails when the two controls disagree with themselves, and when a row that writes pixels
by contract comes back invariant. See [ADR 0014](../docs/adr/0014-evidence-tiers.md).

NINE PANES
==========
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
  backlog     every row PyFiji shows that does not do its job, grouped by submenu and
              measured tier -- the query ADR 0014:147 promised and #141 built. One
              grep on column one is one ticket's scope
  tickets     the same rows re-keyed under the unit #142 measured and chose: a class
              that spans two groups or owes a reference gets one ticket at every tier,
              everything else is one submenu at one tier. Asserts the two invariants
              the unit was chosen for -- no class split across two tickets, no ticket
              owing two purpose-built references
  keys        Fiji's shortcut table against PyFiji's accelerators

`--pane` limits it. Exit status is 0 when PyFiji invents nothing and the effect
reference is self-consistent.

AND ONE PAIR OF FUNCTIONS THAT NO PANE CALLS
============================================
`precondition` and `observable` are the *other end* of the effect reference: they put
PyFiji into ADR 0014's recorded pre-state and re-serialise its observable in the
reference's own key order, so a command ticket can assert its row against Fiji's
recorded cell. `tests/test_bat_cochlea_volume.py` is the first caller and #49 the
ticket that needed them.

They live here rather than in a test file because **`prefs.load()` may run once per
process** and this module already boots PyFiji for `pane_pyfiji` — two files each
booting their own would be one ordering bug away from a preference silently read from
its default. See the section header further down for the whole argument.

**Deliberately not a pane.** They need the sample bytes, and `--check` must not: every
pane above reads a committed TSV and nothing else, which is what keeps the exit status
meaningful on a machine with no Fiji and an empty build tree.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import difflib
import hashlib
import os
import pathlib
import re
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import run_order_tiers as rot

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"

IJ1_JAR_PREFIX = "ij-"          # `ij-1.54p.jar`: the only source this project transcribes

#: What `menus.submenu_items` rendered a submenu it had no table for as, up to #68 — one
#: row reading `(contents)`, scaffolding on purpose rather than a transcription error, and
#: the clearest measure of how much menu was still hollow. **28 of them before that ticket
#: and none after**, because `Menus.addMenuBar` is ported and there is nothing left to
#: stand in for. Kept as the name `--check` asserts *against*: a placeholder reappearing
#: is a table coming back, which is a different failure from an invented label and worth
#: saying differently.
PLACEHOLDER = "(contents)"

#: How many rows PyFiji may show that answer a click with **nothing at all** — the failure
#: mode #15 called worse than a row that is not there, and #67 asked for as a ratchet.
#:
#: **155 before #68, 1 after it, and 0 after
#: [#113](https://github.com/aseeber/PyFiji/issues/113).** The one was `Process ▸ Repeat
#: Command`, which ij1 adds with `addItem` rather than `addPlugInItem` (`Menus.java:208`)
#: and names no class for. This literal carried the reason it could not come down —
#: *"answered by `Executer.runCommand`'s `repeatingCommand` rung … reaching zero means
#: building that ladder"* — and the reason was wrong. The row is answered by the **click
#: constructor** (`Executer.java:37-44`), which swaps the label for the previous one before
#: `runCommand` is reached at all, so it needed a one-field slot and not an interpreter.
#:
#: **AND A WIRED ROW WITH AN EMPTY SLOT IS NOT AN UNWIRED ROW.** On a fresh session there
#: is nothing to repeat, `command` is null, and ij1's `run` returns at `:55-56` having done
#: nothing — so this row *does* answer a click with nothing at all, some of the time, in
#: Fiji too. That is the one case where this count's question ("did anybody wire it?") and
#: its wording ("answers with nothing") come apart, and the way to tell them apart is to
#: **ask the reference what IT does in the same state** rather than to argue about the
#: wording: case `A_fresh` of `docs/wayfinder/repeat-command-fiji.tsv` is that reading, and
#: it is silence measured rather than assumed. What this counts is rows nothing answers for
#: — see `pyfiji.ij1.executer.answers`, which is the predicate — and by that question the
#: floor is now genuinely zero.
#:
#: Checked in **both** directions on purpose. Exceeding it is a regression; falling below
#: it without lowering the number is how a ratchet quietly stops being one.
SILENT_ROW_RATCHET = 0

#: How many rows **Fiji** has that PyFiji does not — the converse ratchet, and the direction
#: this tool did not have until [#74](https://github.com/aseeber/PyFiji/issues/74).
#:
#: **Zero as of [#76](https://github.com/aseeber/PyFiji/issues/76)**, which built the seven
#: rows this literal used to name — and so this is the first ticket where the two ratchets
#: cannot both be lowered any further by building anything: `SILENT_ROW_RATCHET` needs a
#: mechanism and this one needs nothing.
#:
#: The seven were `File ▸ Import ▸ N5`,
#: `File ▸ Open Samples ▸ Tracks for TrackMate (807K)`, `Plugins ▸ Install PlugIn...`,
#: `Plugins ▸ Shortcuts ▸ *recent commands`, and `Plugins ▸ Tracking`'s `TrackMate`,
#: `Load a TrackMate file` and `Manual tracking with TrackMate`. They came from **three**
#: Fiji-side mechanisms and not from the patcher's extra-jar loop three tickets had credited
#: — `pyfiji.fiji_hooks` has the reading and `docs/wayfinder/seven-rows.md` the argument.
#:
#: **Only asserted with `--ijpath`.** Without an install the shortfall is the whole of what
#: an install contributes — 678 of the 1278 rows — so a bare run prints the number and says
#: it asserted nothing, which is `measuring.md`'s rule against a filter that becomes a
#: silence. `tests/test_menus.py` carries the bare number as ADR 0017's tier 1.
#:
#: A literal for `SILENT_ROW_RATCHET`'s reason: read off `len()` it would be a tautology,
#: and the point is that a ticket which stops building a row has to come here and say so.
MISSING_ROW_RATCHET = 0

# **The accelerator comparison has no allowance list, as of
# [#109](https://github.com/aseeber/PyFiji/issues/109).** There was one — `ACCEL_DIVERGENCES`,
# a path to a `(Fiji, PyFiji)` pair — and it held exactly one entry for the length of #74's
# residue: `Plugins ▸ Utilities ▸ Find Commands...`, where `IJ_Props.txt`'s
# `utilities02="Find Commands...[l]"` gives ij1 a plain `Ctrl+L` and the running Fiji draws
# none. #109 found the mechanism that removes it — `SearchBarHacker.nullShortcut`, in
# `jars/imagej-legacy-1.2.0.jar` — so the row agrees now and the dict and its guard are gone
# rather than left empty, which would be a branch no input can take.
#
# A divergence that turns up here later gets a **ticket**, not an entry: the whole lesson of
# that one is that an accelerator ij1 sets and Fiji does not means Fiji runs code, and the
# code is readable. See `docs/wayfinder/fiji-vs-imagej1.md` §6.

#: What a **shut gate** looks like in the per-row comparison, as `(path, what, Fiji, ours)`.
#: Not an allowance: every one of these is asserted to be *absent* under `--ijpath`, and is
#: expected without it, because the mechanism that produces Fiji's value ships in the install.
#: `d.missing` covers a gated mechanism that *adds* a row; this covers the one that **edits**
#: one, `SearchBarHacker` on `Find Commands...`, which is why it needs naming at all.
GATED_WITHOUT_AN_INSTALL = (
    ("Plugins > Utilities > Find Commands...", "accelerator", "", "Ctrl+L"),
)

#: `tools/check_sweep.py` reads this (#228). One entry per comparison this `--check` can
#: decline, as `<tag>: <what is not compared, and what would restore it>`. Three, because they
#: are three comparisons and not one omission: a **shut gate** softens the per-row assertion for
#: the rows above, the install's whole contribution is not ratcheted at all, and the bridge's own
#: rows have no second opinion. The comment
#: below the second one had already written #228's argument -- *a check that silently softened
#: when the flag was absent would be soft on every CI run* -- and answered it the way #228
#: settled: say so out loud rather than fail. All this adds is a shape a sweep can read.
#:
#: **The third arrived as a false green rather than as an omission** ([#237](https://github.com/aseeber/PyFiji/issues/237)),
#: which is why it is worth saying that a decline and a hole are the same line here for
#: different reasons. `bridge:` was not a comparison somebody declined to make; it was one this
#: pane believed it was making, over 106 rows, against a reference generated from the file those
#: rows come out of. Bare, there is no second opinion to be had and the honest report is a
#: decline. With `--ijpath` there is, and it is asserted.
DECLINES = (
    "gated: the accelerator of every row a Fiji-side mechanism EDITS -- pass --ijpath",
    "missing: the ratchet over the rows an install contributes -- pass --ijpath",
    "bridge: the rows fiji_bridge installs, against the install's own scripts and index"
    " -- pass --ijpath",
)

#: The classes in `ij1/executer.py` that answer a click by **refusing**, named here
#: rather than tested for one at a time. There are two here and **three in the
#: vocabulary** as of ADR 0018 — `NotIj1` joins them in #69, with the first rows read out
#: of a plugin jar. Not added ahead of that, because `is_built` below tests this tuple first
#: (`factory.__name__ in REFUSALS` — its per-arm half came later, in #141): a third name would
#: be **inert** rather than wrong,
#: and an inert entry that looks like coverage is ADR 0014's fifteenth caution. The tuple
#: is the classes `executer` defines, not the classes it is going to.
#: `NotBuilt` names the ij1 class a row would have reached, and
#: `NeedsMechanism` names what *PyFiji* lacks —
#: which is the only honest message for the `File ▸ Open Samples` rows whose ij1
#: class is `ij.plugin.URLOpener` — a class #49 and #50 went on to build, which is why
#: naming it would now be actively misleading for those rows: PyFiji *has* `URLOpener`
#: and opens **all thirty-six** rows with it as of #60, so `NeedsMechanism` answers no row of
#: that submenu any longer. The class stays because it is the seam the next gap-naming ticket
#: reuses; the count is `len(OPEN_SAMPLES_GAPS)` and not this comment.
#:
#: **`NeedsMechanism` was `NeedsDecoder` until #58**, and this comment said *"what these
#: 25 are missing is a decoder"* — which was true of 22 of them when #47 wrote it and of
#: three by the time #55 closed the DICOM rows. ADR 0015 has the rename's argument; the
#: short version is that #57 builds every remaining row whose gap really is a decoder.
#:
#: `NotBuilt` answers **no** row of that submenu since #50 (see
#: `executer.OPEN_SAMPLES_BUILT`); it still answers 35 rows of `File ▸ Import` and
#: `Image ▸ Stacks`, which is what it is for.
#:
#: Two panes below count "registered but not built" and both used to spell it
#: `f.__name__ != "NotBuilt"`, which would have counted every one of those 25 as a
#: working command — a survey that reported 43 commands running where 18 do.
#:
#: **`NoFaithfulForm` is the fourth and joins on #69's rule, with its row already behind it**
#: ([#151](https://github.com/aseeber/PyFiji/issues/151)). It is the only one whose membership
#: no property decides — `executer.NO_FAITHFUL_FORM` is a table an author writes — so it is
#: also the only one this tool asserts the *population* of, in `report_ruled_rows` below.
REFUSALS = ("NotBuilt", "NeedsMechanism", "NotIj1", "NoFaithfulForm")


def is_built(factory, label):
    """Does a click on **this label** actually run something? `executer.is_built`, delegated.

    **THE PREDICATE LIVED HERE UNTIL [#285](https://github.com/aseeber/PyFiji/issues/285) AND
    THE ARGUMENT FOR THAT WAS EXPLICIT.** This docstring used to say: *"read here rather than
    from `executer`, which could answer the whole question and must not: a survey that asks
    the registry whether the registry is right is a tautology, and `REFUSALS` above is
    deliberately the tool's own statement of the same fact."* Sound, and outgrown by a second
    consumer that is not a survey — `ui/menu_style.py` now paints a mark on every row a click
    refuses, and it cannot import `tools/`. A tools-side predicate plus a `src/`-side copy is
    one predicate in two homes, which is #141, #168 and #198 in turn, each found after it had
    already drifted.

    **What the tautology cost, since it is now real.** `report_partition` below is a slice of
    this function's own answers, so `--check` can no longer catch a bug *in* it — it can only
    catch a row that stopped being classifiable at all. `tests/test_menu_marks.py` is the
    replacement and it is a different kind of check: it **clicks** all 351 rows the predicate
    calls unbuilt and requires a `NotTranscribed` from each, which is the direction #141's
    eleven rows ran in and the one no reading answers.

    `REFUSALS` above stays the tool's own tuple **of names**, because two panes report on
    bucket names and a name is all a report needs; `tests/test_plugins.py` is what holds the
    two spellings together.
    """
    on_path()
    from pyfiji.ij1 import executer
    return executer.is_built(factory, label)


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
    return [dict(zip(header, line.split("\t"), strict=False)) for line in lines[1:]]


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
            for i, (c, w) in enumerate(zip(row, widths, strict=False))))


# --------------------------------------------------------------------- panes
def pane_counts(report):
    print("\n== counts: what the inventory found ==")
    for row in read_tsv("command-inventory-env.tsv"):
        report.note(f"{row['what']:<40} {row['value']}")


# The two structural kinds, and they are not leaves. `separator` arrived with #65,
# which stopped the walk throwing separators away and made each one a row with an
# `idx` -- so this filter is what keeps 101 separators out of the 1069-leaf count.
# Enumerate what a leaf is *not* rather than what it is: a new `kind` should show up
# here as a miscount to be looked at, not be silently swallowed by an allow-list.
STRUCTURAL = ("submenu", "separator")


def reference_rows(popup=True):
    """**Every** row of the measurement in document order — structure included (#74).

    `leaves()` below is this with the 107 submenu titles and 101 separators dropped, which
    is what every count in this repo is over. The converse assertion wants them back: *"the
    same separators"* and *"in the same order"* are claims about the rows between the leaves,
    and a comparison that dropped them could not see a separator that moved.

    Document order is the JS walk's — a submenu title immediately followed by its own rows —
    which is also the order `tree_rows` walks PyFiji's `QMenu`s in. That the two agree is not
    an assumption: it is what the sequence comparison tests.

    `popup=False` drops the 13 `<popup>` rows, for the one run where they are not comparable —
    see `pyfiji_rows` on ij1's two popup builders.

    **The eight `<roipopup>` rows come from a second file and are never dropped** (#104).
    They are `ImageCanvas.addRoiPopupMenu`'s literal eight `addPopupItem` calls, so unlike
    the image popup they are the same on every install and comparable at every tier —
    there is no props/macro fallback to make the bare floor stop being a subset of Fiji's
    tree. A second file rather than eight more rows in `command-inventory.tsv` because that
    walk reaches the menu bar and `Menus.getPopupMenu()` and says of itself that it touches
    no image, and this surface cannot be reached without one; see
    `tools/roi_popup_reference.js`.
    """
    return ([r for r in read_tsv("command-inventory.tsv")
             if popup or r["menu"] != "<popup>"]
            + read_tsv("roi-popup.tsv"))


def leaves():
    """Fiji's leaves **on the two walked surfaces**, which is what every provenance count
    in this file is over.

    Deliberately not `reference_rows`' union: the mechanism, dead-row and tier panes below
    read `generator`, `entry`, `klass`, `iface` and `origin`, and `roi-popup.tsv` carries
    none of them — because there is nothing to carry. Those eight rows are eight literal
    `addPopupItem` calls, so `generator` would be `ij1-source` on all eight and a column of
    blanks for the rest would read as *"asked and got nothing"* rather than as *"no such
    question"*. The comparison and ratchet panes are the ones the third surface belongs in,
    and they go through `reference_rows`.
    """
    return [r for r in read_tsv("command-inventory.tsv")
            if r["kind"] not in STRUCTURAL]


def popup_at_path():
    """`{<roipopup> path: the menu-bar path the same command sits at}` — the third surface's
    join onto the other two, and it is a column of the reference rather than a rule.

    **A popup item's label is not its command's label**, and that is the whole of
    [#165](https://github.com/aseeber/PyFiji/issues/165): `ImageCanvas.addRoiPopupMenu` writes
    `addPopupItem("Add to Overlay", "Add Selection...")` — the first string is what a user
    reads and the second is what `Executer` gets — so three of the eight rows send a command
    under a name no other table here uses. `roi-popup.tsv`'s `at_path` is where that command
    sits on the menu bar, which is the key both `command-inventory.tsv` and
    `command-effects.tsv` are indexed by.

    **All eight and not the three**, because the other five agree by coincidence and a join
    that leans on the coincidence is not a join: `Fit Spline`, `Create Mask`, `Measure`,
    `Roi Defaults...` and `Duplicate...` have a menu-bar row of the same label, so they
    resolved correctly while the mechanism was wrong. Four of those five are in the backlog
    today, and `<roipopup> > Duplicate...` shows what the coincidence is worth: the inventory
    holds that label at two paths, and a label join picks `<popup> > Duplicate...` — the
    *image* popup's row, on a surface this one replaces.

    **The reference's own `path` column is the key**, not `f"<roipopup> > {label}"` rebuilt
    from the label: one spelling of the path, from the file that measured it. A PyFiji label
    that drifted from Fiji's would then miss this join and fall back — so `report_backlog`
    asserts the join is total over the surface rather than leaving that quiet.
    """
    return {r["path"]: r["at_path"] for r in read_tsv("roi-popup.tsv")
            if r["kind"] not in STRUCTURAL}


def effects_by_path():
    """`command-effects.tsv` keyed by **path** — every path in a row's `paths` cell.

    The reference measures a *command*, so one row can carry more than one path: 14 do, all
    of them a menu-bar row and its image-popup twin (`Image ▸ Duplicate... | <popup> >
    Duplicate...`). Keying on the label instead works only while no two leaves share one, and
    the inventory has **32 labels at more than one path** — so the label is a key that happens
    to be unique in one file and is not in the other beside it.

    `-` is dropped rather than keyed, because it is not a path: the two rows carrying it are
    the sweep's controls, `<no command>` and `<unrecognised command>`, and letting them into
    a path index would give a separator a tier and put whichever loaded last there.
    """
    out = {}
    for row in effects():
        for path in row["paths"].split(" | "):
            if path != "-":
                out[path] = row
    return out


def paths_by_label(rows):
    """`{label: every path that label sits at}` — a *tuple*, because 36 labels sit at more
    than one.

    Not `{r["label"]: r for r in rows}`, which is what this was until
    [#192](https://github.com/aseeber/PyFiji/issues/192). Over `reference_leaves()` the label
    collides on **36 keys covering 83 rows**, and unlike `pane_tier`'s `iface_of` — whose ten
    duplicates all agree on the column it reads — every one of the 36 disagrees on `path`, which
    is the only column this map was ever read for. So the old form told a misplaced row to move to
    whichever of Fiji's paths loaded last, and it was harmless only because nothing is misplaced
    today: unexercised rather than safe, which is `CONTEXT.md`'s hundred-and-forty-sixth caution.

    Answering with all of them is the honest shape: *"Fiji has this label here, and here"* is a
    true sentence about a label at two paths, and picking one of the two is not.
    """
    out = {}
    for row in rows:
        out.setdefault(row["label"], []).append(row["path"])
    return {label: tuple(paths) for label, paths in out.items()}


def reference_leaves():
    """Every leaf Fiji draws, on **all three** surfaces — `reference_rows` without the
    structure.

    The pair with `leaves()` above, and the difference is what each is a fit subject for.
    `leaves()` answers *"what made this row and what is behind it"*, so it is over the two
    surfaces whose walk carries provenance. This one answers *"does Fiji have this row, and
    where"*, which needs nothing but a path — so it is the reference for the comparison
    panes, and leaving the ROI popup out of it is what made those panes report PyFiji's
    eight new rows as three inventions and five misplacements while the sequence comparison
    two panes down agreed with them. Two references and one subject is how a check borrows
    its direction from the wrong side (`docs/agents/measuring.md`).
    """
    return [r for r in reference_rows() if r["kind"] not in STRUCTURAL]


def sends(row):
    """The command a click on this row sends -- `MenuItem.getActionCommand()`, not the label.

    **`ImageJ.actionPerformed` builds its `Executer` from the action command**
    (`ImageJ.java:358` reads `e.getActionCommand()`, `:383` is `new Executer(cmd, imp)`), and
    AWT returns the label when nothing set one. Exactly one author sets one:
    `Menus.addExample` puts the script's *filename* there (`:406-411`), which is why the 85
    `Help > Examples` rows send `Sphere.js` rather than `Sphere` and why `Editor.openExample`
    can decide the row on five file extensions. `ui/main_window.py`'s `_build_menus` already
    does this -- `item.action_command or item.label`, then `act.setData(command)` -- so this is
    the reference's end of a key PyFiji's widgets have sent since #70.

    **The `entry` column is a lookup under the LABEL, so on six rows it is another row's
    entry.** `command_inventory.js` records `Menus.getCommands().get(label)`, and six of the 85
    share a label with a row that has a real table entry
    ([#169](https://github.com/aseeber/PyFiji/issues/169)):

        Help > Examples > Java > Plugin         My_Plugin.java      ij.plugin.NewPlugin("plugin")
        Help > Examples > Java > Plugin Filter  Filter_Plugin.java  ij.plugin.NewPlugin("filter")
        Help > Examples > Java > Plugin Frame   Plugin_Frame.java   ij.plugin.NewPlugin("frame")
        Help > Examples > Java > Plugin Tool    Prototype_Tool.java ij.plugin.NewPlugin("plugin-tool")
        Help > Examples > JavaScript > Plasma Cloud  Plasma_Cloud.js    script:Examples/Plasma_Cloud.rb
        Help > Examples > Java > Plasma Cloud        Plasma_Cloud.java  script:Examples/Plasma_Cloud.rb

    ADR 0018 SS72's *"not one duplicate disagrees on its table entry"* is still true and is a
    check of the wrong pair: a label has one entry by construction. The pair that disagrees is
    the label and the **action command**, and 22 of the 32 duplicated labels disagree on it.

    **The column stays a reading and this stays a derivation.** `action` and `label` are both
    measured and already in the file, so storing `action or label` beside them would be a
    stored derivation of two columns sitting next to it -- and it would cost a Fiji session to
    regenerate a 250K asset for a value any reader can compute. One home, imported by the
    readers that need it, is #168's answer to the same question.

    Tolerates a row with no `action` key: `roi-popup.tsv`'s eight rows carry the command in
    their own column and never reach this file's provenance panes -- see `leaves`.
    """
    return row.get("action") or row["label"]


def kind_of(row):
    """Is there ij1 source behind this row?

    The class's *package* is the signal and the jar is the corroboration, not the
    other way round: 31 rows are backed by `ij.*` classes whose `getCodeSource()`
    location is **null**, because Fiji reloads a patched ij1 through its own
    classloader (`ij1-patcher`). Reading the jar column alone undercounts the
    transcribable rows by exactly those 31 -- `ij.plugin.Hotkeys`,
    `ij.plugin.CommandFinder`, `ij.plugin.frame.RoiManager` among them, which are
    hardly peripheral.

    And a further population of rows has no class at all: Fiji's legacy bridge
    registers a SciJava command or a script under a `command:` or `script:` prefix,
    so the value in `Menus.getCommands()` is a *name*, not a class name. Those cannot
    be resolved, and reporting them as "would not load" reads as a measurement failure
    when it is the answer. **Read the count off `class_census.resolved_rows`**, which
    owns the partition since #200 -- this sentence said 105 from #75 until #241, and
    #170's re-measurement had taken it to 108 with nothing red. A count with no symbol
    beside it has no oracle, so the figure is deleted rather than corrected
    (`tools/prose_pins.py` explains which half of that rule is checkable).
    """
    # **A row that does not send its own label has no entry of its own**, whatever the
    # `entry` column holds: that cell is `Menus.getCommands().get(label)` and the label is
    # some other row's. Same answer as the 79 `Help > Examples` siblings whose entry really
    # is `NONE`, so the tree becomes one population instead of 79 of one kind and 6 of
    # another -- and `ij.plugin.NewPlugin` stops being credited with four rows it does not
    # back. See `sends` above. ADR 0014 SS4's tiers are unaffected: what answers all 85 is
    # `Editor.openExample` off `else_branch`'s fourth rung, which no `klass` column names.
    if sends(row) != row["label"]:
        return "no command-table entry"
    entry, klass, origin = row["entry"], row["klass"], row["origin"]
    if entry == "NONE":
        return "no command-table entry"
    if klass.startswith("command:") or klass.startswith("script:"):
        return "SciJava command or script"
    if klass.startswith("ij."):
        return "ij1 class" if origin.startswith(IJ1_JAR_PREFIX) else "ij1 class, reloaded by Fiji"
    return "Fiji plugin class"


IJ1_KINDS = ("ij1 class", "ij1 class, reloaded by Fiji")


def scope_floor():
    """The labels with no ij1 source behind them -- map #140's *scope floor*, as a predicate.

    `kind_of` answers it per **row** and this answers it per **label**, which is the join every
    caller needs and is where the two disagree: `COMMANDS` is keyed by label, so the floor has
    to be, and 32 labels sit on more than one row.

    **A row that does not send its own label does not get a vote**, which is the whole reason
    this is a function ([#169](https://github.com/aseeber/PyFiji/issues/169)). Without that
    guard `Help > Examples > Java > Plugin` -- a row `Editor.openExample` answers -- would put
    the label `Plugin` on the floor and take `Plugins > New > Plugin` out of the backlog, which
    is four rows of genuine ij1 work removed by a row that is not about them. Rebuilt inline by
    two test modules before this existed, so the guard would have had to be got right twice.
    """
    return {r["label"] for r in leaves()
            if sends(r) == r["label"] and kind_of(r) not in IJ1_KINDS}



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
    report_mechanism_queue(report)


#: The mechanism queue's closed vocabulary — canonical name, then a pattern that
#: recognises that mechanism in a refusal's sentence.
#:
#: **The patterns are disjoint over all of today's refusals, and that is asserted
#: rather than assumed** (`tests/test_command_registry.py`). So the tuple's order is
#: *inert* right now — said here because the first draft of this comment claimed
#: `Interactive Interpreter...` needed the precedence, and it does not: its sentence
#: names a Script Editor window and never `ij.macro.Interpreter`. First match wins is
#: the declared tie-break for when they stop being disjoint, and a synthetic sentence
#: naming two mechanisms is what keeps that branch tested while nothing real reaches it.
#:
#: A refusal whose sentence matches nothing here makes this pane **red**. That is the
#: point of the vocabulary and it is [#148](https://github.com/aseeber/PyFiji/issues/148)'s
#: `SUBS` shape one level up: the mechanism a refusal names is free text written by
#: whoever wrote the refusal, so a ranking that grouped it by regex alone would drop a
#: newly-named mechanism out of the queue *silently* — the row would still refuse, the
#: queue would just stop mentioning why. Declaring the name is one line; discovering
#: the omission six tickets later is not.
#:
#: **`a detached-process launcher` was the first entry here and is gone**, which is this
#: table's own retirement rule working as designed:
#: [#158](https://github.com/aseeber/PyFiji/issues/158) built the door, its last row left
#: `MECHANISM_GAPS`, and `test_no_declared_mechanism_is_dead_vocabulary` went red on the
#: same commit. Its three surviving rows stop one call earlier and named a mechanism nothing
#: here declared, so the *other* assertion went red too — which is the pair working: a paid
#: mechanism cannot be quietly kept and a new one cannot be quietly introduced.
MECHANISM_NAMES = (
    # **`IJ.getDirectory's unbuilt arms` was the first line of this tuple from
    # [#158](https://github.com/aseeber/PyFiji/issues/158) to
    # [#500](https://github.com/aseeber/PyFiji/issues/500), and it is the second entry
    # retired for being paid in full** — after `ij.io.SaveDialog` below, which went the
    # same way two tickets earlier. The two retirements are worth reading as a pair,
    # because they came apart in exactly one place.
    #
    # `SaveDialog` left with all eighteen of its labels at once, *"because there is no
    # partial way to build a chooser"*. This one gated **seven** and they left four
    # different ways, which is what a name over ten independent path expressions does
    # when the ticket pays all ten:
    #
    #     4 run   `Home`, `Image`, `temp` (ij1/simple_commands.py) and
    #             `Image Sequence... ` (ij1/stack_writer.py)
    #     1 ->    `ij.gui.MultiLineLabel`, a name this table already had, which is **not**
    #             where `ij1/avi_reader.py` predicted the row would go
    #     1 ->    `the JVM's own property table`, which is sharper than the old sentence
    #             rather than later than it: `System.getProperty` for one name was never
    #             the wall, `System.getProperties()`'s enumeration is
    #     1 ->    `ij.io.DirectoryChooser`, which was **misfiled from the day it was
    #             filed**: `Process > Batch > Measure...` passes a title outside the table
    #             of fourteen, so it was never waiting on an arm at all
    #
    # Two of those three are findings and they are different findings.
    #
    # The `Measure...` one is #327's tightening arriving from the dispatch side: a name
    # over a *set* of mechanisms collects rows that are not in the set, and nothing
    # notices while the set is unpaid.
    #
    # The `AVI...` one is **#144 arriving at a refusal instead of at a cell**, and it cost
    # a declared name: `AVI_Reader's RIFF demuxer` was written into this table, sited in
    # `mechanism_reach.SITES`, and taken out again inside one ticket, because driving the
    # row is what said where it stops. A macro reaches the demuxer and a *click* stops
    # nine statements earlier on `:529`'s two-line `addMessage`, which is a
    # `MultiLineLabel`. `NeedsMechanism` is what a click gets, so the click arm is the one
    # this table files. The module's own prediction — *"Build it and the next absence is
    # the demuxer"* — was right about the statement and wrong about the arm, and nothing
    # short of running it could have said so.
    # ~~`the toolbar's macro-tool slots`~~ **WAS HERE FROM
    # [#147](https://github.com/aseeber/PyFiji/issues/147) UNTIL
    # [#615](https://github.com/aseeber/PyFiji/issues/615) BUILT IT, AND IT IS THE ONLY
    # ENTRY THIS TABLE HAS EVER HELD THAT NAMED EXACTLY ONE LABEL FOR ITS WHOLE LIFE.**
    #
    # `Image > Stacks > Tools  > Magic Montage Tools` was the one row, from the ticket that
    # wrote the entry to the ticket that paid it, 468 issue numbers apart. Every other
    # retirement on this table took a name that had gated two rows or eighteen or seven,
    # and what that difference buys is a clean reading of a thing the queue's own pane
    # warns about: *one label here is one label that runs the day that mechanism lands* is
    # an **upper** bound (see `IJ.setAutoThreshold` below, where it is false by two
    # statements). Here it was exact, because there was nothing else behind the name.
    #
    # **The sentence that named it was accurate in both conjuncts and said nothing about
    # which one cost.** `simple_commands.NOT_TRANSCRIBED["magic"]` read *"MacroInstaller.
    # installFromIJJar and the toolbar's macro-tool slots"*; the first is one method over a
    # resource tree `ij1/macros/` already had, and the second is `names`/`icons`/`tools`/
    # `menus`, `addTool`'s slot search, `installMenu`, `resetTools`,
    # `installStartupMacrosTools` and two overloads of `addMacroTool`. A refusal naming two
    # mechanisms is priced by this table at one label either way, and
    # `mechanism_reach.SITES` had the same blind spot from the other side: its two seeds
    # were `Toolbar.addTool` and `PlugInTool.<init>`, and the second of those is a class
    # this port still has none of.
    #
    # **It is the third entry retired for being paid where the paying ticket was its own**,
    # against `ij.io.SaveDialog`'s eighteen-at-once and `IJ.getDirectory`'s seven-four-ways.
    # The `mechanism_reach.SITES` node goes with it on the same commit, which is that
    # tool's `vocabulary` clause in the direction it is asked for least.
    # ---- the three #500 declared, of which two remain ----
    #
    # Each is spelled for **what the row waits on** (#290).
    #
    # **`ij.io.DirectoryChooser` was here from #500 to
    # [#561](https://github.com/aseeber/PyFiji/issues/561), and it is the ninth entry retired
    # for being paid in full — on four labels, of which two run and two moved.** The entry
    # grew rather than shrank while it stood: one label at #500, four after #553 re-filed
    # `Convert...`, `Macro... ` and `Virtual Stack...` onto it off `GenericDialog.addPanel`.
    # `ij.io.SaveDialog`'s tombstone below is the precedent for the *all eighteen at once*
    # shape and this is its opposite: **a chooser can be built once and still not free every
    # row that names it**, because three of these four reach it through a dialog with other
    # walls in it.
    #
    # Where the four went: `Measure...` and `Convert...` run, and `Macro... ` and
    # `Virtual Stack...` moved to `GenericDialog.addTextAreas` below, which they reach nine
    # statements past the chooser's Button (`BatchProcessor.java:134`). So this entry's
    # departure *grew* another entry from 2 labels to 4 — the first time in this table that
    # retiring a name has made a surviving one bigger, where #482's eighteen went to nine
    # names that were mostly new.
    #
    # `mechanism_reach.SITES`' node goes with it in the same commit, which is what that
    # tool's `vocabulary` clause asks for in both directions.
    #
    # **~~`the JVM's own property table`~~ WAS HERE FROM #500 UNTIL
    # [#648](https://github.com/aseeber/PyFiji/issues/648), AND IT IS THE FIRST ENTRY THIS
    # TABLE HAS RETIRED BECAUSE THE SENTENCE WAS REFUSING THE WRONG LAYER OF ITS OWN ROW.**
    #
    # One label for its whole life — `Plugins > Utilities > ImageJ Properties` — which makes
    # it the second entry after `the toolbar's macro-tool slots` of which that is true, and
    # the two came apart in the same place the pane's own caution says they can: that one was
    # exact because nothing else sat behind the name, and this one was exact because the name
    # was never the wall.
    #
    # It was neither a class nor a method: `System.getProperties()`, with
    # `ij1/system_properties.py` as the ruling that a hand-chosen counterpart table cannot
    # stand in for it. Every clause of that was true the day it was written and the day it
    # was deleted. **What it could not say is that the fabrication lived in the heading.**
    # `JavaProperties.doFullDump:183` is `list.add("All Java Properties")`, and the sentence's
    # own phrasing — *"a fabricated table wearing a measured one's name"* — names the heading
    # as the thing doing the wearing. [#646](https://github.com/aseeber/PyFiji/issues/646)'s
    # R1 changes it to `All Python Properties`, the table underneath is this process's, and
    # nothing claims to be the JVM's.
    #
    # **The second consecutive retirement on a #646 ruling**, after #649's R3 took
    # `simple_commands.NOT_TRANSCRIBED["opencp"]`. Two rows in a row have left this queue
    # because somebody decided something, and `tests/test_command_registry.py
    # ::test_the_queue_counts_every_refusal_exactly_once` is where the seventh and sixth
    # shapes are written up: the sixth is *a true sentence waiting on a ruling about the
    # port*, this is *a true sentence whose impossibility was a property of the presentation
    # the port held fixed*. No instrument in this tree could have found either, and this one
    # is the narrower of the two — `mechanism_reach` sited the name on real methods and read
    # `name 1 / 422` on them, its narrowest reading ever, and every one of those sites is
    # still there and still unbuilt.
    #
    # `GridBagLayout's column-growth pass` and the retired `saveAsZip` wrap (see its tombstone
    # below) remain the precedents for a name whose subject is outside ij1's own class graph.
    # `mechanism_reach.SITES`' node goes with this one in the same commit, which is that
    # tool's `vocabulary` clause in both directions.
    # **`ij.io.SaveDialog` was here from #150 to
    # [#482](https://github.com/aseeber/PyFiji/issues/482), and it is the first entry retired
    # for being *paid in full*.** It was the second-largest name in this table — 18 labels —
    # and it left with all eighteen at once, because there is no partial way to build a
    # chooser: the eleven `File ▸ Save As` rows, `AVI... `, `Selection...`,
    # `XY Coordinates...`, `Results...`, `Save`, `Install... ` and `Save XY Coordinates...`
    # all reached it through one class of 269 lines, and `ij1/save_dialog.py` is that class.
    #
    # Where the eighteen went is the ticket's whole answer and it is four places: four run,
    # one became `an unbuilt arm`, ten moved to the nine encoder names below, and three moved
    # to names this table already had (`ij.gui.MultiLineLabel` twice, `a menu bar that gains
    # a row after the build` once). Not one of them stayed, which is why the entry is deleted
    # rather than re-counted — the dead-vocabulary rule
    # (`tests/test_command_registry.py::test_no_declared_mechanism_is_dead_vocabulary`) would
    # have failed on it otherwise, and that rule firing is the good outcome here.
    #
    # `mechanism_reach.SITES`' node went with it in the same commit, which is what that
    # tool's `vocabulary` clause asks for in both directions.
    #
    # ---- the encoders the `File ▸ Save As` rows stop at instead ----
    #
    # Nine names for ten labels when #482 wrote this; **four names for four labels since
    # [#494](https://github.com/aseeber/PyFiji/issues/494)**, which built the six whose output
    # is plain bytes. `writer.PATH_ARMS` is the table these are read off, and
    # `tests/test_writer.py` holds the two to each other.
    #
    # Five entries left together and the line between them and the four below is a property of
    # the **output**, not of the class: `ij.plugin.BMP_Writer`, `ij.plugin.PNM_Writer`,
    # `ij.plugin.FITS_Writer`, `ij.io.TextEncoder` and `ij.io.ImageWriter` all write bytes a
    # transcription can predict from ij1's source, and
    # `docs/wayfinder/plain-writers-reference.tsv` graded all six labels' files byte for byte —
    # 681 cells, 681 agreeing. The four that stayed were said to each have a **compression
    # codec** between the pixels and the file, and the paragraph below is #517 measuring that.
    #
    # `ij.io.ImageWriter` is the one that is worth a second sentence, because it was never the
    # gap. The class has been transcribed whole since #89 — `Raw Data...` and `LUT...` waited on
    # `FileSaver.saveAsRaw` and `saveAsLut`, which are a `FileInfo` assembly and a 768-byte
    # palette, and the mechanism was named for the class in front of them. That is #290's
    # ruling working as intended (*a mechanism is named for what a row waits on*) and it is also
    # the second time this table has carried a name whose class was already here: a broad
    # mechanism is often a narrow one wearing the name of the thing in front of it.
    #
    # **Four fell to two with [#517](https://github.com/aseeber/PyFiji/issues/517)**, and the
    # two that went were retired for the same reason `ij.io.ImageWriter` is discussed above:
    # the row was not waiting on the class the name spelled. `ij.plugin.PNG_Writer` and
    # `ij.plugin.JpegWriter` are gone because **neither row reaches its writer's encoder on
    # the arm anything measured**: `PNG_Writer.java:59-60` and `JpegWriter.java:49`+`:59`
    # both branch on the image having a visible overlay and both then call
    # `ImagePlus.flatten`, which ADR 0014's precondition guarantees by giving every specimen
    # `ovl=1:4,4,8,8`. Both labels now name `ImagePlus.flatten`, which was already in this
    # table with two labels of its own — so this is a retirement *into* an existing name,
    # the first this table has had, and the queue's 4 against that name is now the whole of
    # what `Image > Overlay > Flatten` landing would turn green.
    #
    # The sentence those two entries replaced said the four remaining writers each had *a
    # compression codec between the pixels and the file*. That was a reading of ij1's class
    # names, not of its branches, and it priced two rows at a JDK encoder question neither
    # of them asks.
    #
    # ~~`ij.plugin.GifWriter` **stays, and its sentence is sharper for the same drive.** The
    # GIF row flattens too (`GifWriter.java:89`, once per slice), but behind the flatten is
    # ij1's own code rather than the JDK's: both committed specimens are stacks, so
    # `:45-46`'s `nSlices==1` is false, the row takes `AnimatedGifEncoder2` — ij1's LZW, in
    # the same file — with `ImageConverter.convertRGBtoIndexedColor(256)`'s median cut in
    # front of it, and `javax.imageio` is on the arm the row does *not* take. So this name
    # is the one of the four the old sentence was right about, and it is right about it for
    # a reason the old sentence had backwards.~~ — **retired by
    # [#606](https://github.com/aseeber/PyFiji/issues/606), which transcribed it.**
    #
    # **The sentence was right about every clause and wrong about the price**, which is a
    # failure mode this table has not recorded before. It said *ij1's own code rather than
    # the JDK's*, and that was the finding; what it did not say is that a name whose body is
    # ij1's source costs a reading and never a measurement. The two entries beside it in the
    # same paragraph each needed a flatten that had to be *measured* against Java2D's
    # rasteriser (#526), and `ZIP...` before them needed four records of header taken under
    # `jjs` (#546) — so three consecutive retirements on this name's own paragraph each
    # bought their answer from a running JVM, and this one bought nothing from one at all.
    # `command-effects.tsv:71` is reproduced on both specimens, 29,000 bytes digesting
    # `9e65e54b` and 41,683 digesting `2c5e134b`, with no Fiji launched and no `jjs` run.
    #
    # And the entry had **one** label where the paragraph above reads as though it had the
    # four writers' worth: `Jpeg...` is a separate name (`an ImageIO encoder`) and stays,
    # which is the only entry of the original four that is a JDK encoder in the arm its row
    # takes.
    # ~~**The one of the nine that is not a class, and the only entry in this table named for
    # a JDK type.** `FileSaver.saveAsZip:295-337` wraps its own TIFF write in a
    # `java.util.zip.ZipOutputStream`; `java.util.zip` is not ij1, so `mechanism_reach.SITES`
    # has no node in ij1's class graph to point at and the substitute is `FileSaver.saveAsZip`
    # itself.~~ — **retired by [#546](https://github.com/aseeber/PyFiji/issues/546), which
    # built it.** The entry had one label, `ZIP...`, and the label runs.
    #
    # **It is the only name this table has retired that was retired by a *measurement* of the
    # thing it named rather than by a reading of ij1's source**, and what the measurement
    # found was that the name had been priced as a subsystem and was four records of header.
    # #517 reproduced the archive's *length* from the format's documentation, failed to
    # reproduce its digest under 59 million timestamp candidates, and concluded that at least
    # one byte beyond the clock was unaccounted for. **That conclusion was right and the byte
    # was the general-purpose flag's bit 11** — the JDK's `ZipOutputStream` carries a UTF-8
    # coder and writes `0x808` where a container built from the format's own documentation
    # writes `0x008`, which has the right length and a different digest. #546 asked Fiji's JVM
    # for the bytes instead of deriving them, and the flag was in the first thirty.
    #
    # The tombstone is worth the length because the shape recurs: a name that cannot be read
    # off a class graph is also a name nothing in this tree can price, and the queue carried
    # it for twenty-nine tickets at whatever size its sentence implied — during which the one
    # thing nobody did was open an archive ij1 had written.
    # ~~`("a modal message box", r"modal message box")`~~ — **retired by
    # [#620](https://github.com/aseeber/PyFiji/issues/620)**, which built
    # `ij.gui.YesNoCancelDialog` and freed `File ▸ Open Next`, the last of the four labels
    # this name ever held. #509 took the other three with `IJ.showMessage`, so the entry
    # spent 111 tickets naming one row, and that is what made it the sharpest specimen this
    # table has of its own published meaning — *one label here is one label that runs the
    # day that mechanism lands* — coming out **exact** for the second time (the first was
    # `the toolbar's macro-tool slots`, #615).
    #
    # **And it is the first entry retired while two of its three declared sites are still
    # absent.** `mechanism_reach.SITES` listed `IJ.showMessageWithCancel`,
    # `MessageDialog.<init>` and `YesNoCancelDialog.<init>`; the middle one is genuinely
    # unbuilt and reached only through `IJ.showMessage`'s `ij!=null` arm, which no headless
    # row takes, and the **first was never this mechanism at all** —
    # `IJ.java:876-881` is four statements over a `GenericDialog` and #167 found that, so a
    # built method of a different class sat in this name's reach for 286 tickets. A site
    # set is authored; three landings in a row (#613, #614, #615) have now found a way to
    # inflate one, and this is the fourth and the only one where the wrong site was already
    # contradicted in writing elsewhere in the tree.
    # ~~`("a non-image top-level window", r"non-image top-level window|Script Editor|ControlPanel")`~~
    # IS RETIRED BY PR #660 ([#652](https://github.com/aseeber/PyFiji/issues/652)), which
    # landed `Plugins > Utilities > Threads` (`ThreadLister`) under ADR 0018 R1 (`3 kept /
    # 0 renamed / 4 dropped`), retiring the final `NeedsMechanism` entry in the queue
    # (`1 -> 0` mechanisms remaining, `419 -> 420` running menu rows).
    # What remained of the eight-entry submenu in #321 left with this row; see
    # `docs/wayfinder/utilities-rows.md` §9.
    # ~~`("ij.macro.Interpreter", r"ij\.macro\.Interpreter")`~~ — **retired by
    # [#612](https://github.com/aseeber/PyFiji/issues/612)**, and it is the entry this
    # table watched shrink from the inside: four labels at #586, three at #596, two at
    # #604, one at #607, none now. **Not one of the four left because this name was
    # built** — `Measure Stack...` and `Search...` left because their *bills of built-ins*
    # were paid, `Interactive Interpreter...` because the method the refusal named was the
    # wrong one, and `Display LUTs` because its bill emptied and the thing actually in the
    # way turned out to be one arm of a class in another submenu, which the same ticket
    # built.
    # `ij1/functions.py` answers 67 of the language's ~380 built-ins today; what retired
    # the name is that no row's refusal stops on a built-in any more.
    #
    # Worth the lines because of what it says about a mechanism's *size*. This one was a
    # subsystem by any reading — `ij/macro/` is 15,000 lines — and it never once came off
    # the queue as a subsystem: every retirement was a slice sized by one macro file, and
    # the entry dies with the interpreter four-fifths unbuilt. **A name can be retired
    # without being paid, when what the rows under it were waiting on was smaller than the
    # name** — and the last of the four is the sharpest statement of that, because its
    # bill went to zero and the row still did not run.
    #
    # `ij.plugin.Selection` does **not** take its place, which was the other candidate and
    # is worth recording as rejected. The class is `NotBuilt` for nineteen of its twenty
    # rows and `ij1/selection.py` registers one, so no row of it is in `MECHANISM_GAPS` at
    # all — and `mechanism_reach`'s `second-reading` clause would have ruled the filing
    # out in one line even if it were, for #555's reason beside `IJ.setAutoThreshold`:
    # `macros/ShowAllLuts.txt:16` reaches that class through a **command string**, which
    # is not an edge in ij1's call graph.
    # **The pattern was the bare class name until
    # [#327](https://github.com/aseeber/PyFiji/issues/327), and a bare class name cannot
    # survive a second mechanism in the same file.** That ticket's second mechanism was a
    # *method* of the class rather than the window over it, and `r"ResultsTable"` swallowed
    # it whole, putting a seventh row under this name and leaving the new one undeclared
    # with the pane still green on the count. Both of the phrases below are ones every one
    # of this entry's six sentences already used; nothing was reworded to fit the
    # tightening, which is what made it safe to make. (The method in question is built as
    # of [#508](https://github.com/aseeber/PyFiji/issues/508) and its name is retired below;
    # the tightening outlives it, because the collision was about the *pattern* and would
    # happen again for any third member of this class.)
    #
    # Read it as this table's own version of #290's ruling: a mechanism is named for what a
    # row waits on, and *the class the method lives in* is not that when PyFiji builds
    # eleven hundred lines of the class.
    #
    # **`a displayed ResultsTable` was here and
    # [#493](https://github.com/aseeber/PyFiji/issues/493) built it**, so the name is gone
    # rather than shrunk: `ResultsTable.show`'s two arms are transcribed end to end and no row
    # can honestly say it waits on one. `List Commands` runs; the other six turned out to be
    # waiting on *six different things* underneath the one name, and the four below are the
    # ones that had no entry of their own. That is the tightening of #327 happening again and
    # further down: a name earned by six rows sharing a stopping point stops being earned the
    # moment the stopping point is paid, and what is left is not one mechanism but the several
    # it was standing in front of.
    #
    # The other two are entries that already existed: `Measure Overlay` joins `Analyze ▸
    # Measure` on `ResultsTable.setDefaultHeadings` below -- the very row #327's tightening was
    # made to keep separate, arriving at it from the other side -- and `List Elements` is
    # `OverlayCommands.listRois`, its own sixteen columns.
    # **All four of those are gone**, retired by
    # [#516](https://github.com/aseeber/PyFiji/issues/516), which built them:
    #
    #     ("ResultsTable.createTableFromImage", r"ResultsTable\.createTableFromImage")
    #     ("ResultsTable.getTableAsImage",      r"ResultsTable\.getTableAsImage")
    #     ("Opener.openResultsTable",           r"Opener\.openResultsTable")
    #     ("Opener.openTable",                  r"Opener\.openTable")
    #
    # one row each, four rows in total, and they left together because the paragraph above
    # was right about them: they were never one mechanism, and splitting *a live ResultsTable
    # and its window* into four names is what made each of them a day's work instead of a
    # queue. **Four names on one landing is the most this table has retired at once** -- the
    # previous high was #378's two -- and none of the four is a retirement for naming
    # nothing, which is what the other four retirements in this table's history were.
    # **Retired by [#519](https://github.com/aseeber/PyFiji/issues/519)**, which built it:
    #
    #     ("OverlayCommands.listRois", r"OverlayCommands\.listRois")
    #
    # one row, `List Elements`. It was declared by #493 and paid eighteen tickets later, and
    # the interval is the finding rather than the landing: #493 split it off
    # `a displayed ResultsTable` on the reading that *"what is above `rt.show` is sixteen
    # columns of ROI introspection this module has none of"*, and the columns cost **one
    # `Roi` method and two `ResultsTable` statements**. So the split was right about the two
    # rows being different and wrong about which half was the work — the window was 1,100
    # lines and the columns were forty. A name declared for a reason that is true can still
    # be declared at the wrong size, and nothing in this table records a size.
    #
    # [#290](https://github.com/aseeber/PyFiji/issues/290), and **`ij.plugin.PlotsCanvas` was
    # very nearly a ninth entry beside it.** `Analyze ▸ Gels`' three plot rows want two things
    # — a line profile, and an `ImageCanvas` subclass whose `mousePressed` accumulates peak
    # areas — and the second is package-private in `GelAnalyzer.java:507`, so
    # `mechanism_reach.SITES` has no node in ij1's class graph to point at and the reading
    # went red rather than quiet. That is the pair of tools working: a name here with no site
    # there is a mechanism the ranking would have been blind to. The sentences say both gaps
    # and this table declares the one a walk can find; `Label Peaks` names the canvas in prose
    # and matches on the profile, because the canvas cannot exist until `Plot Lanes` draws.
    # **Retired by [#570](https://github.com/aseeber/PyFiji/issues/570)**, which built it:
    #
    #     ("ij.gui.ProfilePlot", r"ij\.gui\.ProfilePlot")
    #
    # **and it is the first entry to retire with a row still refusing.** The other nine went
    # out empty: every label they carried either ran or moved on the same commit *because the
    # name was paid in full*. This one was paid in half — `ProfilePlot`'s constructor and its
    # two area arms are built and its three line arms are not — and both of its labels left
    # anyway, for two different reasons. `Analyze ▸ Plot Profile` runs. `Image ▸ Stacks ▸
    # Tools  ▸ Plot XY Profile` **moved to `ij.gui.Plot`**, because the loop it used to stop
    # inside now runs to its end and what stops it is `Plot.getSize` one statement past it.
    #
    # So the queue's unit says *this mechanism is no longer what any row waits on*, which is
    # true, and says nothing about the half of the class that is still absent — that is
    # `profile_plot.NOT_TRANSCRIBED["line"]`'s job, and `ij1/z_axis_profiler.py`'s `line` key
    # is its one live citation. **A name can be paid enough to retire without being paid**,
    # and nothing in this table could have said so: it ranks by rows and a half-built class
    # frees whichever rows happened to need the built half.
    # ~~`a floating paste selection`~~ IS RETIRED BY
    # [#527](https://github.com/aseeber/PyFiji/issues/527), AND IT IS THE **FIRST** ENTRY
    # THIS TABLE HAS LOST WHILE THE MECHANISM IT NAMES IS STILL ABSENT:
    #
    #     ("a floating paste selection", r"floating paste selection"),
    #
    # [#304](https://github.com/aseeber/PyFiji/issues/304) declared it, and it was named for
    # the *state* rather than for a class because that is where the mechanism is:
    # `Roi.startPaste` and `Roi.endPaste` are three fields and a repaint on a class PyFiji
    # already has (`ij1/roi.py`), and what is missing is the canvas behaviour between them —
    # the pasted pixels riding under a draggable selection until the next action commits
    # them. Every word of that is still true. `ij1/image_plus.py`'s `paste` raises it by
    # name today and a click reaches the raise.
    #
    # **What expired is not the mechanism but the claim that a row waits on it.** Its two
    # labels were `Paste` and `Benchmark`, and `ImagePlus.java:2970` is `if (IJ.isMacro())`:
    # the clicked arm is the floating selection and the macro arm is a plain `copyBits`.
    # `tools/command_effects.js` drives every row through `IJ.run`, which sets
    # `macroRunning` (`IJ.java:324-327`), so **both** committed cells were taken on the arm
    # that has no floating anything in it. #527 built that arm; `Paste` runs and `Benchmark`
    # goes one statement further, to `IJ.setAutoThreshold` below. Nothing is left in
    # `live_refusals()` naming this, so `test_command_registry`'s *every declared name has a
    # live refusal* would go red — which is the check doing its job rather than an
    # inconvenience, because a vocabulary entry is a claim about the **queue** and the queue
    # no longer contains the claim.
    #
    # **A sixth kind of exit, and it is the one this table was least able to see coming.**
    # The five on record are: retired by landing (#519's `ij.gui.ImageRoi`), retired by
    # renaming (#515's `Menus.installPlugin`), retired for naming nothing (#290's near miss,
    # recorded rather than entered), retired for naming something that was never missing
    # (#518's `a processor-level threshold`) and retired for being **mis-priced** (#525's
    # `GenericDialog.addToSameRow`, whose refusal sentence had called an arithmetic a
    # measurement). This is *retired because the rows reached past it*: the mechanism is
    # absent, reachable, and declined by name in the tree, and no row of the measured
    # inventory stops there any more. The distinction a reader needs is that the first five
    # mean *stop looking for this*, and this one means *it is still there and nothing is
    # asking*. `port_barrier` is the instrument that keeps counting it — the raise is a
    # refusing def — which is why losing the entry here is not losing the fact.
    #
    # **Counting them was its own finding, because the repo keeps two running totals and
    # they disagree.** The paragraph below this table said *"three kinds of exit were known
    # here ... and this is a fourth"* (#518), while
    # `tests/test_command_registry.py`'s queue ledger said *"this is the third way a name
    # can leave — after paid and named nothing"* (#525). Neither list contains the other's
    # last member: #518 had not seen *mis-priced* and #525 did not count *renaming* or
    # *never-missing*. So the honest number is **five before this one**, and the reason
    # both were short is the one this table keeps finding in its own prose — a running
    # total in a comment is re-read by nobody, and #527 found the same thing one file over
    # in `mechanism_reach.SITES`' *"the one entry whose site is a method PyFiji has
    # transcribed in full"*, which is eight.
    #
    # The day a row waits on it again, the entry comes back with this paragraph as its
    # history rather than as a fresh declaration.
    #
    # **THAT DAY IS [#638](https://github.com/aseeber/PyFiji/issues/638), AND THE ENTRY IS
    # BACK — THE FIRST NAME THIS TABLE HAS EVER RE-ADMITTED.** The sentence above that
    # retired it is the one that was wrong, and it is wrong by a word: *"`command_effects.js`
    # drives every row through `IJ.run`, which sets `macroRunning`"* is true at the
    # **start** of a row and says nothing about the middle of one.
    # `IJ.run(String,String)` clears the flag in its own last three statements
    # (`IJ.java:325-329`), so a row that calls `IJ.run(imp, …)` turns off the macro-ness its
    # driver turned on — and `Benchmark.analyzeParticles` calls it twice, at `:99` and
    # `:101`. `run:45-46` runs the method three times: the first pass pastes through
    # `copyBits` and completes, and the second reaches `Roi.startPaste`.
    #
    # So the retirement's premise was a property of `IJ.run` and its conclusion was a
    # property of a row, and no instrument here relates the two: `mechanism_reach` walks the
    # call graph and a flag written in a `finally` is not an edge in it. What found it was
    # driving the row with the loop in place — which is why `ij1/benchmark.py` writes
    # `:45-46` as a loop rather than unrolling it, a decision taken at #321 for a smaller
    # reason than the one it turned out to serve.
    #
    # **Four tickets re-filed this row between the two entries and every one of them was
    # standing on the cleared flag.** #527 moved it to `IJ.setAutoThreshold` below, #555
    # built that, #564 and #621 moved it twice more through `ParticleAnalyzer`'s arms, and
    # #638 built the last of those arms and found `Benchmark` back here. The *sixth kind of
    # exit* catalogued above — **retired because the rows reached past it** — is therefore
    # also the first kind this table has had to reverse, and the reason is in its own words:
    # *it is still there and nothing is asking.* Something was asking, on the pass nobody
    # drove.
    # ~~`a floating paste selection`~~ IS RETIRED A **SECOND** TIME BY
    # [#642](https://github.com/aseeber/PyFiji/issues/642), AND THE TWO RETIREMENTS ARE
    # DIFFERENT KINDS OF EVENT:
    #
    #     ("a floating paste selection", r"floating paste selection"),
    #
    # #527 retired it under the *sixth kind of exit* catalogued above — **the rows reached
    # past it** — and #638 had to reverse that, because the row had not reached past it at
    # all. This one is the **first kind**: the mechanism is built. `Roi.start_paste`,
    # `update_paste`, `end_paste`, `abort_paste` and `get_paste_mode` are transcribed from
    # `Roi.java:1741-1783` and `:2293-2298`, `ImagePlus.paste:2988-2989` calls the first,
    # and ten of ij1's eleven `endPaste`/`abortPaste` call sites are wired in their own
    # statement positions.
    #
    # **Built is not the same as paid, and the entry says which half is which.** A floating
    # paste on an image with a **window** still refuses, inside `Roi.start_paste` and by the
    # canvas's name: `ImageCanvas.java:221` calls `updatePaste()` on every repaint and
    # neither `ij1/image_canvas.py`'s `paint` (the `imageWidth==0` flattening arm only) nor
    # `ui/canvas.py`'s `paintEvent` does. That refusal is **not** in this table, because no
    # label waits on it: `Edit > Paste` has been in `clipboard.MENU_ROWS` since #527 under
    # `gel_analyzer.BUILT_LABELS`' rule, and `Benchmark`'s image is never shown
    # (`Benchmark.java:42`). A mechanism retires when its last label goes, which
    # [#637](https://github.com/aseeber/PyFiji/issues/637) is the entry that first wrote
    # down is not the same as when its last statement arrives — and this is the second.
    #
    # `Benchmark` is re-filed on `ij.measure.ResultsTable.sort` below, three statements from
    # the end of `run`, with all 62 of its operations running.
    #
    # [#527](https://github.com/aseeber/PyFiji/issues/527)'s own entry, and it is the
    # successor of the one above rather than a new gap: `Benchmark.analyzeParticles:98` is
    # `IJ.setAutoThreshold(imp, "Default")`, which `IJ.java:1492-1510` spells as
    # `ip.setRoi(imp.getRoi())` and then either `setStackThreshold` or
    # `ip.setAutoThreshold(method)`. `ij1/auto_thresholder.py` is the seventeen algorithms
    # and `ij1/thresholder.py` is the row that applies one; what is missing is the static
    # that reaches them from a plugin, and `ij1/auto_thresholder.py:88` already names its
    # instance half (`ImageProcessor.setAutoThreshold`) from the other side.
    #
    # Named for the **method** and not for `ij.IJ`, which is #290's rule: the class is one
    # PyFiji builds 2,000 lines of, so naming it would price a thing that is here. That is
    # the same reading `GenericDialog.addSlider` below is named by, and it is the reading
    # that keeps `claim_audit` quiet — `transcribes(ij.IJ, setAutoThreshold)` is false, so
    # this name is resolvable offline and pays no residue entry.
    #
    # **[#539](https://github.com/aseeber/PyFiji/issues/539) read this entry and did not pay
    # it, and the reading is the finding.** That ticket batched it with
    # `Toolbar.repaintTool` and `TiffDecoder.getTiffInfo` as *"three small statements"*. The
    # other two are; this one is not, in both directions:
    #
    # * **What it costs.** `Benchmark` passes `"Default"`, so `IJ.java:1499`'s `stack` test is
    #   false and the arm taken is `ip.setAutoThreshold(String)` —
    #   `ImageProcessor.java:594-613` parses the modifiers, `:615-625` resolves the name, and
    #   `:631-676` is the arithmetic: a `convertToByte(true)`, `getStats()`,
    #   `AutoThresholder.getThreshold` (`AutoThresholder.java:43`, the seventeen algorithms
    #   `ij1/auto_thresholder.py` declares and refuses), an inverted-LUT/dark-background fork,
    #   and then `setThreshold` or `scaleAndSetThreshold` (`:752`), whose `RED_LUT` lut-update
    #   is the arm `ij1/image_plus.set_threshold` refuses on its own account — as is
    #   `IJ.java:1507`, the `method==null` branch this row does not take. So the static is
    #   three lines and everything under it is a subsystem.
    # * **What it buys: nothing.** `report_mechanism_queue`'s sentence — *one label here is
    #   one label that runs the day that mechanism lands* — is an **upper bound** here and
    #   #541's entry is the precedent. `Benchmark.analyzeParticles:101` is
    #   `IJ.run(imp, "Analyze Particles...", ...)` two statements later, and
    #   `ij1/particle_analyzer.py:546` is `BUILT_LABELS = ()` — so the row would stop two
    #   statements further on, and `run:52`, `:56`, `:64`, `:70` and `:80` would each stop it
    #   again (`Unsharp Mask...`, `ip.snapshot`, `ip.rotate`, `ip.scale`,
    #   `ResultsTable.addValue(String,String)`).
    #
    # Written on the entry rather than acted on, which is #324's arrangement: *this entry's
    # row will not run the day this mechanism lands*, recorded six tickets before #541
    # discharged it. The entry stays because the sentence is still where the walk stops.
    #
    # **[#555](https://github.com/aseeber/PyFiji/issues/555) BUILT THIS MECHANISM AND THE
    # ENTRY STAYS, WHICH IS A STATE THIS TABLE HAS NOT BEEN IN BEFORE.** That ticket is
    # `Image > Adjust > Threshold...`, whose `autoSetLevels` is
    # `imp.setAutoThreshold("Default dark no-reset")` — the same static — and it never opened
    # `ij1/benchmark.py`. `IJ.java:1502` is built; `:1512`'s `setStackThreshold` and `:1507`'s
    # `method==null` arm are still refused by name, and `Benchmark` takes neither.
    #
    # **So the paragraphs above were right twice and in opposite directions.** #539 priced
    # the entry as a subsystem and declined it: correct — the `String` overload, the two
    # `Method` overloads, `convertToByte(true)`, `getStats`, the dark/inverted fork,
    # `scaleAndSetThreshold` and the `RED_LUT` painting arm all had to land, and #555 landed
    # them because a *different* row's committed cell grades the number at the far end
    # (`command-effects.tsv:158`, `img.thr=51-199>98-255`). And the *what it buys: nothing*
    # bullet was right to the statement: `Benchmark` moves two statements, from `:98` to
    # `:101`, and stops at `ij.plugin.filter.ParticleAnalyzer`.
    #
    # That is #545's rule — *a refusal names the obstacle a walk can find rather than the one
    # that binds the row* — measured from the **paying** side for the first time: the entry
    # was paid in full by a ticket that was not about it, and the row it was ranking did not
    # move. `report_mechanism_queue`'s *one label here is one label that runs the day that
    # mechanism lands* is false here in the loudest available way.
    #
    # **Why the entry is not re-pointed on #555's commit, with the price.** The honest
    # successor is `ParticleAnalyzer.analyze` (`ij1/particle_analyzer.ANALYSIS_ABSENT` was the
    # same sentence from that class's side). It was tried and `mechanism_reach --check`
    # refused it in one line: `second-reading: ['Benchmark -> ParticleAnalyzer.analyze']`,
    # because `Benchmark.analyzeParticles:101` is `IJ.run(imp, "Analyze Particles...", ...)`
    # and **a command string is not an edge in ij1's call graph**. So the re-filing costs a
    # vocabulary swap, a `SITES` entry for an overload pair, and a ruling on whether a
    # command-string dispatch counts as reaching — which is `Plugins > Utilities >
    # Benchmark`'s ticket. Recorded here so that ticket starts from a number rather than from
    # a rediscovery, which is #549's arrangement.
    #
    # **AND [#564](https://github.com/aseeber/PyFiji/issues/564) BUILT `ParticleAnalyzer`,
    # SO THE SUCCESSOR THIS PARAGRAPH NAMED NO LONGER EXISTS AND THE ENTRY STILL STANDS.**
    # `ANALYSIS_ABSENT` is retired: that class's `analyze` runs, and what is left of it is
    # ten named arms one checkbox each. `Benchmark.analyzeParticles:101` passes
    # `"clear overlay composite"`, measured by that ticket through
    # `executer.run_with_options` on a thresholded 16-bit image, and it stops at
    # `analyzeParticle:917`'s `ThresholdToSelection` — `NOT_TRANSCRIBED["composite"]`. So
    # the successor is now an **arm inside a row that runs**, which no mechanism entry may
    # name (a queue entry means a label waiting on it; no label waits on a checkbox), and
    # the re-filing this paragraph priced has become impossible rather than merely
    # expensive. The entry stays where the walk stops, a second time and for a third
    # distinct reason.
    #
    # **[#615](https://github.com/aseeber/PyFiji/issues/615) ASKED THE QUESTION THE
    # PARAGRAPHS ABOVE LEAVE OPEN AND THE ANSWER IS THAT THE ENTRY STAYS, FOR A FOURTH
    # DISTINCT REASON.** That ticket's premise was that the filing is wrong because
    # `Benchmark` passes `"Default"` and #555 built that arm. It is not: the **refusal
    # sentence** in `ij1/benchmark.py` already says exactly that, in full, and names where
    # the click stops — `:101`'s `"clear overlay composite"`, inside
    # `ij1/particle_analyzer.NOT_TRANSCRIBED["composite"]`. What is filed here is the
    # sentence's **lead**, because `mechanism_named` matches the first pattern it finds and
    # has no opinion about the rest of the paragraph (#614's finding), and the lead is
    # `IJ.setAutoThreshold` because that is the method the sentence is *about*.
    #
    # Re-pointing it would need a `mechanism_reach.SITES` node for
    # `ThresholdToSelection.getRoi`, and `Benchmark.analyzeParticles:101` reaches that
    # class through `IJ.run(imp, "Analyze Particles...", …)` — **a command string is not an
    # edge in ij1's call graph**, so `--check` refuses it in one line, exactly as it did
    # when #555 tried `ParticleAnalyzer.analyze`. The measurement is six tickets old and
    # nothing about it has changed.
    #
    # What #615 *did* pay is the half that was wrong: `NOT_TRANSCRIBED["composite"]` ended
    # *"it needs the ShapeRoi ADR 0007 section 6 leaves out"*, and both halves of that were
    # false — `ij1/shape_roi.py` has existed since #548, and §6 names neither `ShapeRoi` nor
    # the exclusion. The arm's real bill is `ThresholdToSelection.getRoi`'s 180-line outline
    # tracer plus `ShapeRoi.trySimplify`, which `shape_roi.py` declines by name, so building
    # `ShapeRoi` could never have unblocked it. Corrected in place.
    #
    # **And the row would not run if it were paid**, which is this entry's own *what it
    # buys: nothing* bullet still holding after two mechanisms landed under it:
    # `Benchmark.run` is 62 counted operations on a **5000x5000** 16-bit image — three
    # particle analyses over 1886 particles each, three `Median...`, twelve
    # `Unsharp Mask...`, twelve `blurGaussian(40)`, eighteen `rotate` and fourteen `scale`
    # — and ij1 itself takes 14,766 ms (`command-effects.tsv:400`). The committed cell
    # checks `rtn=1886` exactly, which is `:113`'s own self-check constant. Recorded so the
    # next reader starts from the number rather than from a rediscovery, which is #549's
    # arrangement and the fourth time this entry has used it.
    #
    # **~~`IJ.setAutoThreshold`~~ IS RETIRED BY
    # [#638](https://github.com/aseeber/PyFiji/issues/638), AND IT LEAVES BY THE SIXTH KIND
    # OF EXIT IN THE SAME DIRECTION ITS PREDECESSOR CAME BACK BY:**
    #
    #     ("IJ.setAutoThreshold", r"IJ\.setAutoThreshold"),
    #
    # `Benchmark` was its only label and the row no longer stops there — it never did. #555
    # built `IJ.java:1502`, which is the arm `Benchmark` takes, and the four paragraphs above
    # kept the entry on the ground that *the entry stays where the walk stops*. The walk did
    # not stop there: `:98` runs, `:99` runs, `:100` runs, `:101` runs, and the method
    # completes. What held the row was `:97` on the **next pass**, which is the entry
    # re-admitted above.
    #
    # **This is the most-argued entry in the table and every one of those arguments was
    # about the wrong statement.** Five paragraphs — #539's pricing, #555's landing, #564's
    # *the successor no longer exists*, #615's *for a fourth distinct reason*, and the
    # command-string ruling repeated twice — all reason about what is *under* `:98`, `:101`
    # and `analyzeParticle:917`, and none of them re-drove the row after a landing. #615's
    # own words, *"the **refusal sentence** already says exactly that, in full, and names
    # where the click stops"*, are the shape of the mistake: the sentence was trusted
    # because it was detailed. It was detailed and wrong, and a sentence cannot be driven.
    #
    # The arms of the static that are still absent — `:1512`'s `setStackThreshold` and
    # `:1507`'s `method==null` fallback — are unchanged and are named in
    # `ij1/threshold_adjuster.py` and `ij1/auto_thresholder.py`. No label waits on either,
    # which is this table's unit and is why the name goes.

    # ~~`GenericDialog.addSlider`~~ IS **RETIRED BY BEING BUILT**,
    # [#545](https://github.com/aseeber/PyFiji/issues/545) — and it is this table's first
    # retirement that leaves the vocabulary **larger** than it found it.
    #
    # [#307](https://github.com/aseeber/PyFiji/issues/307) declared it with the words *"the two
    # ways a row can be unbuildable when its arithmetic is already here"*, and five labels
    # accumulated on it: `Gamma...`, `Remove Outliers...`, `Rotate... `, `Translate...` and
    # `Make Circular Selection...`. #545 measured the peer (`jjs tools/awt_dialog_peers.js`,
    # 190 rows -> 279, a horizontal `Scrollbar` being `50 x 17` under every value, range and
    # font size), gave `arrange_grid` an `ipadx` term and a recursion, and built the method.
    #
    # **Three of the five run and two do not, and the two are the finding.** `Gamma...` and
    # `Remove Outliers...` each had a *second* obstacle that no sentence in this tree bound
    # them to, and each is declared below as its own entry: `ImageProcessor.gamma`, whose
    # `GAMMA` arm is a named absence in two processors while `image_math`'s refusal asserted
    # the arm *"computes"*, and `ImagePlus.getRawStatistics`, which `rank_filters`' refusal
    # mentioned in a subordinate clause while naming the slider as the mechanism.
    #
    # So the rule this entry leaves behind is sharper than the one it was declared under:
    # **a refusal names the obstacle a walk of ij1's classes can find, and that is not always
    # the obstacle that binds the row.** #290's ruling is why it points at a findable node at
    # all; the cost of that ruling is paid here, once, in two names. A queue entry's label
    # count is an upper bound on what retiring it frees, and this is the first measurement of
    # how loose that bound gets.
    # **The second name was `ij.process.ImageStatistics` for about an hour and
    # `claim_audit --check` refuted it**, which is that instrument doing the one thing it
    # exists for: `ij1/image_statistics.py` transcribes the class whole — `get_statistics`,
    # `std_dev`, the four per-type arms — so a refusal naming it claimed a wait on something
    # the port had already built. What `Remove Outliers...` actually lacks is the **door**:
    # `ImagePlus.getRawStatistics` (`ImagePlus.java:1111-1117`), six lines whose body is
    # `setRoi`/`resetRoi` and one `ImageStatistics.getStatistics` call, every part of which
    # is here. Recorded because the wrong name was chosen by reading a refusal sentence
    # written when neither was built, and the sentence had aged into naming the wrong half.
    #
    # ~~`ImageProcessor.gamma`~~ AND ~~`ImagePlus.getRawStatistics`~~ ARE **BOTH RETIRED BY
    # BEING BUILT**, [#556](https://github.com/aseeber/PyFiji/issues/556), eleven tickets
    # after the entry above declared them. They read:
    #
    #     ("ImageProcessor.gamma", r"ImageProcessor\.gamma"),
    #     ("ImagePlus.getRawStatistics", r"ImagePlus\.getRawStatistics|getRawStatistics"),
    #
    # **So #545's two-name cost was paid in full and the ledger closes on five labels for
    # five rows**, which is the number its own paragraph above refused to promise. What it
    # could not say, and what the landing measures, is *how big the two obstacles were*:
    # between them they are **one frozenset entry, three switch arms and five statements**
    # — `image_processor.TABLE_OPS` gained `GAMMA`, `process_table`, `float_processor` and
    # `short_processor` each gained one arm, and `ImagePlus.get_raw_statistics` is five
    # lines. Against the slider's 89 new rows of `awt-peer-metrics.tsv`, a jjs run and a
    # recursion in `arrange_grid`.
    #
    # **That is the sharpening #545's rule was missing.** It said a refusal names the
    # obstacle a walk can find, and that this is not always the one that binds the row.
    # True — and the correction is that the *found* obstacle here was also the **expensive**
    # one, so the two sentences that looked wrong were wrong about which obstacle and right
    # about which cost. A label whose refusal names a widget and hides a transcription is
    # cheap to finish once the widget lands; the queue has no column for that and this
    # comment is the only place it is written down.
    #
    # Neither name's pattern survives, which matters for `ImagePlus.getRawStatistics`'
    # second alternative: `|getRawStatistics` matched the bare method name anywhere in a
    # sentence, so it was the widest pattern in this table and the one most likely to claim
    # a refusal written about something else. Retiring it narrows the table's reach as well
    # as shortening it.
    # ~~`a processor-level threshold`~~ IS RETIRED BY
    # [#518](https://github.com/aseeber/PyFiji/issues/518), AND IT IS THE **FIRST** ENTRY
    # THIS TABLE HAS LOST BECAUSE THE MECHANISM TURNED OUT NOT TO EXIST:
    #
    #     ("a processor-level threshold", r"processor-level threshold")
    #
    # Its sentence was *"`setBackgroundToNaN` reads `ip.getMinThreshold()` off the
    # **processor**; ADR 0007 put the threshold on the `ImagePlus` ... closing it is an
    # architectural change rather than a transcription."* That made it the one entry here
    # that was an **ADR consequence** rather than an absent collaborator, and #318's
    # `an overlay's label properties` was written to its precedent.
    #
    # It is not an ADR consequence. `ImageMath.java:179` is
    # `if (lower==-1.0 && upper==-1.0)`, a **latch**: the pair is filled once, from the
    # *first* processor `PlugInFilterRunner` hands over, and that processor is
    # `imp.getProcessor()` — in ij1 the very object `ImagePlus.setThreshold` wrote to. Every
    # later slice of a stack gets a fresh `ImageStack.getProcessor` with no threshold on it
    # and is never asked. So ij1 reads the image's threshold too, once, and ADR 0007's merge
    # of the two stores is not a divergence on this path at all. The row was transcribed and
    # runs; `ij1/image_math.py`'s `MENU_GAPS` note is the correction.
    #
    # **Two things follow and neither is about this row.** The first is #502's rule reaching
    # a *refusal* rather than a transcription: a sentence about one statement, written
    # without the `if` above it, stood for eleven tickets because nothing re-reads a
    # mechanism's own prose once it is in this table. The second is about the vocabulary:
    # three kinds of exit were known here — retired by landing, retired by renaming, retired
    # for naming nothing — and this is a fourth, *retired for naming something that was never
    # missing*. `an overlay's label properties` below is the entry built on this one's
    # precedent and it is **not** in the same position: ADR 0007 §6 really does decline the
    # five `Overlay` fields its row's cell is made of, and `ij1/overlay_labels.py` prices
    # them. The precedent was wrong and the thing built on it is right, which is why both are
    # said here rather than only the correction.
    # [#288](https://github.com/aseeber/PyFiji/issues/288)'s four, over eight of
    # `ij.plugin.OverlayCommands`' thirteen rows. Two of them answer two rows each, which is
    # the first time this table has had an entry that is not one row's, and it is why the
    # sentences are indirected through `overlay_commands.NOT_TRANSCRIBED` rather than written
    # twice: `Add Image...` and `Image to Selection...` are one class apart from each other
    # and `From ROI Manager` and `To ROI Manager` are one window apart.
    #
    # **The other two of the class's eight refusals need no entry here**, and that is worth
    # recording rather than looking like an omission: `List Elements` and `Measure Overlay`
    # both named `a displayed ResultsTable`, which had been declared since the mechanism queue
    # existed, so eight refusals cost four names.
    #
    # [#493](https://github.com/aseeber/PyFiji/issues/493) **spent that saving** and the eight
    # now cost five: paying `ResultsTable.show` did not free either row, it separated them --
    # `List Elements` onto `OverlayCommands.listRois`, which is new above, and `Measure
    # Overlay` onto `ResultsTable.setDefaultHeadings`, which was already declared. One entry
    # for two rows is a bet that the two are waiting on the same thing, and this is the first
    # time in this table that the bet has been settled by building it.
    #
    # **Retired by [#519](https://github.com/aseeber/PyFiji/issues/519)**, which built it:
    #
    #     ("ij.gui.ImageRoi", r"ij\.gui\.ImageRoi")
    #
    # **and the surviving bet of #288's two was won.** `Add Image...` and
    # `Image to Selection...` really were waiting on one thing, and they left together on one
    # landing — which is the opposite outcome to `a displayed ResultsTable`'s, settled the
    # same way one ticket earlier. So this table has now had both answers to the same
    # question and they came from the same kind of evidence: pay the name and count the rows
    # that move. Two entries of its history have been settled by building, one each way, and
    # `ij.plugin.frame.RoiManager` below is the third outstanding bet.
    #
    # What paid it was **not** a `Roi` subclass. ADR 0007 §6 declines the subclass tree and
    # its #152 addendum names `ImageRoi` first among the eleven it declines, so
    # `ij1/image_roi.py` is a module of functions over three new fields on the one value
    # object, keyed by `roi_decoder.SUBTYPE_IMAGE` — which is how `roi.type_as_string`'s five
    # `instanceof` arms, `_delete_after_add`'s disjunct and both `_REFUSED_SUBTYPE` tables
    # were already written.
    # ~~`ImagePlus.flatten`~~ IS RETIRED BY
    # [#526](https://github.com/aseeber/PyFiji/issues/526), **by being built**, and it is the
    # entry whose own comment was most nearly right and still mis-priced it. The comment said
    # what is absent is *the canvas the method installs on itself for seventeen lines*, and
    # that canvas turned out to be eleven statements of `image_canvas.paint` — because
    # `ImageCanvas.paint:222` forks on `imageWidth!=0` and `createImagePlus()` hands it an
    # image with no processor, so the flattening canvas never reaches `paintDoubleBuffered`
    # and never needs the peer a `java.awt.Canvas` has not got. What the row was really
    # waiting on was a **ruling about Java2D's rasteriser**, and #526's finding is that the
    # ruling splits cleanly rather than going one way: `drawRect`, `fillRect`, an
    # axis-aligned `drawLine` and an odd `BasicStroke` are byte-identical with
    # `KEY_ANTIALIASING` on and off, and everything else blends. So one of the four labels
    # this name gated **runs** and the other three re-file, two of them onto `an ImageIO
    # encoder` and one onto `Java2D's antialiased coverage` below — a mechanism paid by
    # building, whose own queue entry fell by one row rather than by four.
    #
    # `Image ▸ Overlay ▸ Flatten` and `Analyze ▸ Tools ▸ Calibration Bar...`. **Named for
    # what was measured and not for a class**, which is the sharper name
    # [#526](https://github.com/aseeber/PyFiji/issues/526)'s ticket asked for: there is no
    # ij1 class called *antialiasing*, and the thing a port cannot reproduce is not a method
    # it lacks but a rasterisation it would have to match pixel for pixel.
    # `docs/wayfinder/flatten-reference.tsv` is the evidence and it is committed whole —
    # every flattened raster for twenty selections, so a future ticket arguing that some
    # shape is reachable has a table to argue against rather than a sentence.
    #
    # **`Image ▸ Color ▸ Show LUT` joined it at
    # [#622](https://github.com/aseeber/PyFiji/issues/622)**, by two labels on one name
    # rather than by a row arriving: `java.awt.Graphics2D's own rasterisation` is retired
    # below and the paragraph there is why. It is worth reading the pair as a statement
    # about *which* antialiasing, because all three labels this name has ever held land on
    # the same word by different routes. `Flatten` and `Calibration Bar...` set
    # `KEY_ANTIALIASING` ON and leave the text hint deferring to it; `Show LUT` sets the
    # greyscale `VALUE_TEXT_ANTIALIAS_ON` and leaves `KEY_ANTIALIASING` OFF. Opposite
    # hints, and the same missing table — which is also why the `drawString` histogram in
    # the `java2d` group is 32 **greys**, where the LCD arm `ij1/glyph_pixels.txt`
    # measured needs three channels per pixel to say what it means.
    #
    # ~~`Java2D's antialiased coverage`~~ **WAS HERE FROM #526 UNTIL
    # [#629](https://github.com/aseeber/PyFiji/issues/629) MEASURED THE TABLE, AND IT IS
    # THE SECOND CONSECUTIVE RETIREMENT ON THIS PAIR OF ROWS.** #622 retired
    # `java.awt.Graphics2D's own rasterisation` with no label freed; this one retires its
    # successor with **one** freed, which is the shape the paragraph above predicted and
    # the half of it that came out wrong is which label the other one would go to.
    #
    # `src/pyfiji/ij1/glyph_pixels_grey.txt` is the table, measured under `jjs` by
    # `tools/glyph_grey_reference.js`: the greyscale `VALUE_TEXT_ANTIALIAS_ON` coverage of
    # every code point 32..255 at the five sizes `glyph_pixels.txt` carries, with the two
    # hint settings this name's labels reach it by measured against each other at **0
    # differing pixels of 1,658,880** — so the *same missing table* above is now a
    # measurement rather than a reading, and it is one table rather than two.
    #
    # `Show LUT` **runs**: `command-effects.tsv:173`'s `img.px=2c623b95` is reproduced on
    # both specimens, and `tools/lut_picture_reference.js` hashes the same picture to the
    # same digest in a JVM with no Fiji in it.
    #
    # `Calibration Bar...` re-files onto `ij.gui.TextRoi.drawText` below, and the move is
    # #290's rule rather than bookkeeping: with the coverage built, what that row waits on
    # is an ij1 **method** it has no override for — `ImageCanvas.java:418-419` forks a
    # `TextRoi` out of the overlay walk, and ADR 0007 §6's one-Roi-with-a-subtype leaves
    # nowhere for the fork to land. Measured rather than argued: with the greyscale table
    # in, `ImagePlus.flatten` over that row's own 136-element overlay returned a digest
    # instead of raising, because five `TextRoi`s went down `roi.draw_roi`'s RECTANGLE arm
    # and drew their boxes. That silent arm is now a raise.
    #
    # **The entry retires with the thing it named paid and the row it named still refusing**,
    # which is the opposite shape from every retirement above: `ij.io.SaveDialog` freed
    # eighteen labels at once and `IJ.getDirectory` freed seven four ways. Here the
    # mechanism was real, was built, and one of its two labels turned out to be waiting on
    # something else behind it — which #502's finding (*a refusal sentence is evidence about
    # the sentence*) predicts and which only building the mechanism can show.
    #
    # `Analyze ▸ Tools ▸ Calibration Bar...`, the one label. **Named for an ij1 method**
    # where the entry it replaces was named for a rasterisation, and the swap is the whole
    # content of #629's re-filing: `TextRoi.drawText` sets the font and the justification,
    # fills the label's background where one is set, rotates by `getAngle` and then draws
    # each line through `Graphics2D.drawString` — and the last of those five is the only one
    # the retired name covered. Four fifths of the statement was never about antialiasing.
    #
    # The port has no class to override, which is the second half of why this is a mechanism
    # and not a gap: ADR 0007 §6 makes a `Roi` one class carrying a subtype, so a `TextRoi`
    # arrives at `roi.draw_roi` as a `RECTANGLE` and the refusal has to be a subtype test.
    # `image_canvas._draw_roi`'s docstring has said since #526 that this fork is *"refused
    # one level down"*; it was not refused anywhere until #629, and the sentence was a
    # prediction read as a statement for 103 tickets.
    #
    # ~~`("ij.gui.TextRoi.drawText", r"ij\.gui\.TextRoi\.drawText"),`~~ **IS RETIRED BY
    # [#636](https://github.com/aseeber/PyFiji/issues/636)**, which transcribed the method
    # into `text_roi.draw_text` and dispatched to it on the subtype — ADR 0007 §6 followed
    # and not amended, because the `instanceof` at `ImageCanvas.java:418` becomes a
    # `roi.subtype` test in the one place `Roi.draw`'s type fork already lived.
    # `Analyze ▸ Tools ▸ Calibration Bar...` reproduces its whole 21-key cell on both
    # specimens, `img.px` included, so the queue falls by one label and the vocabulary by
    # one name.
    #
    # **This entry is the fourth sentence that row wore and the third to be falsified by a
    # landing that paid what it named** (`addCheckboxGroup` → `ImagePlus.flatten` →
    # `java.awt.Graphics2D`'s rasterisation → this), and what it got wrong is the same thing
    # all three got wrong: it named the glyph, and the glyph was one of **two** things in
    # the way. The other was `addText:371`'s `y`, which `TextRoi.java:48-58` treats as a
    # baseline and `calibration_bar` had been treating as a top edge — 13 px at size 12, on
    # a 16 px line — and which no reference in this tree could have caught, because every
    # one of them reads `getBounds` and both readings give the same box *size*.
    # A refusal sentence is evidence about the sentence (#502) holds here with the sharper
    # edge #526 and #629 both missed: **a mechanism being real does not make it first.**
    # `File ▸ Save As ▸ PNG...` and `Jpeg...`. #517 retired `ij.plugin.PNG_Writer` and
    # `ij.plugin.JpegWriter` into `ImagePlus.flatten` on the finding that both writers
    # flatten before they encode; #526 built the flatten and both rows stopped one statement
    # later, at `PNG_Writer.java:60` and `JpegWriter.java:62-76`. **One name for both, and
    # the collision is the point**: those two statements are the same JDK subsystem, so the
    # pair that shared a paint now shares an encoder, and the two writer classes #517 retired
    # do not come back.
    #
    # **`PNG...` left at [#572](https://github.com/aseeber/PyFiji/issues/572) and the
    # collision survived it — which is the finding, not the leftover.** One label here where
    # there were two, and the entry does **not** retire. What that landing measured is that
    # *the same JDK subsystem* was a true statement about the package and a weak one about
    # the work: PNG's encoder has four free choices and all four fell to one `jjs` round over
    # 115 designed cases, where JPEG's is a DCT and a quantisation table and
    # `JpegWriter.java:62-76` additionally spends `FileSaver.getJpegQuality()` on an
    # `ImageWriteParam` — a **lossy** parameter PNG has no counterpart for. So this is the
    # first entry in this table whose two labels were shown to be unequal *by one of them
    # being paid*, and the bet #526 placed — that a collision marks a shared difficulty — is
    # settled against the name while the name stays. Contrast `ij.plugin.frame.RoiManager`
    # below, where both rows left on one landing and the bet was won.
    #
    # ~~`an ImageIO encoder`~~ IS RETIRED BY
    # [#628](https://github.com/aseeber/PyFiji/issues/628), **by being built**:
    #
    #     ("an ImageIO encoder", r"an ImageIO encoder")
    #
    # and the second half of #572's sentence is settled too. That landing said JPEG's
    # encoder *is a DCT and a quantisation table and a lossy parameter PNG has no
    # counterpart for*, which was true and was a price rather than a wall: one `jjs` round
    # over 72 designed cases, 32 qualities and 101 DQT segments, and `jpeg_image_writer.py`
    # under it. **So both halves of this entry's history were readings about difficulty and
    # both turned out to be about effort instead** — #526 bet that a collision marks a shared
    # difficulty and lost, #572 bet that the surviving half was differently hard and was
    # right about the kind and wrong about the scale.
    #
    # What the measurement found is the thing neither reading could: the JDK does not run
    # `jcparam.c`'s table scaling, and at **quality 85** — the one `prefs.JPEG` holds on this
    # install — the two rules disagree about four bytes of the luminance table. A reader who
    # had taken the IJG source as the specification would have built the whole encoder and
    # then watched the committed cell go red with nothing to point at.
    #
    # It is also the last entry this table has ever had whose name was a *package* rather
    # than a class or a ruling, and the pair it was invented for is now two built rows in two
    # modules with no shared code at all: `png_image_writer` is zlib and chunk framing,
    # `jpeg_image_writer` is an entropy coder. Nothing that was ever true of the name was
    # true of the work.
    # ~~`ij.plugin.frame.RoiManager`~~ IS RETIRED BY
    # [#537](https://github.com/aseeber/PyFiji/issues/537), **by being built**, and it is
    # the **third** of this table's bets to be settled by building and the second to be won:
    #
    #     ("ij.plugin.frame.RoiManager", r"ij\.plugin\.frame\.RoiManager")
    #
    # #288 filed `From ROI Manager` and `To ROI Manager` under one name on the bet that the
    # two were waiting on the same thing. They were, and they left together on one landing —
    # `a displayed ResultsTable` is the entry that answered the same question the other way
    # and `ij.gui.ImageRoi` is the one that answered it this way, so the running score is
    # two to one and all three were settled by paying the name and counting the rows.
    #
    # **It is also the only entry this table has ever had whose name was itself a menu row's
    # backing class**, and that row — `Analyze ▸ Tools ▸ ROI Manager...` — waited on a third
    # name, `a non-image top-level window`. So retiring this one moved *three* rows and the
    # third is not in this entry's group at all; `report_mechanism_queue`'s counts fall by
    # two here and by one there, which is a shape the queue cannot show because it ranks
    # mechanisms and has no edges (`the-mechanism-queue.md` §7).
    #
    # What it cost is the reason it sat here for fourteen tickets and the reason #301's
    # finding keeps being right: `RoiManager.java` is 2,987 lines, the largest class backing
    # any row in the tree, and what the three rows needed was a list, two checkboxes and
    # nine of its hundred-odd methods. Everything else — `.roi` and `.zip` I/O, the
    # measuring, the eleven set operations, the second half of `runCommand` — is still
    # absent and refuses by the **method** that is missing rather than by the class, which
    # is `ij1/roi_manager.BUTTON_REFUSALS`.
    # `Image ▸ Overlay ▸ Overlay Options...` retired in Batch 6 (`B6-7`).
    # [#318](https://github.com/aseeber/PyFiji/issues/318)'s one, `Image ▸ Overlay ▸
    # Labels...`, and it is **the second entry here that is an ADR 0007 consequence** —
    # `a processor-level threshold` above is the first and is the precedent for the name as
    # well as for the shape. The gap is five fields (`Overlay.java:15-19`) that this project
    # decided live nowhere, not `ij.gui.Overlay`, which `ij1/overlay.py` builds two hundred
    # lines of; naming the class would price those lines at one row, which is
    # `ImagePlus.flatten`'s ruling one class along.
    #
    # **Its sibling row in the same submenu names a class and this one cannot**, which is the
    # cleanest reading of why the two entries differ: `Overlay Options...` stops at a dialog
    # PyFiji has not got and `Labels...` stops at the values a dialog it *can* draw would put
    # in six widgets. Both end up writing the same `Analyzer.drawLabels` static, one field
    # further down.
    # ~~`("an overlay's label properties", r"overlay's label properties")`~~ IS RETIRED BY
    # Batch 23 (`B23-1` / [#650](https://github.com/aseeber/PyFiji/issues/650)), which
    # transcribed `ij.gui.Overlay` under ADR 0007 §6 addendum (Ruling R2), rendered overlay
    # labels in `ImageCanvas` / `ui/canvas.py`, and landed `Image > Overlay > Labels...`
    # (`OverlayLabels`), moving `Labels...` from `MENU_GAPS` to `MENU_ROWS`.
    # `mechanism_reach.SITES`' node goes with it in the same commit; only
    # `"a non-image top-level window"` (`Plugins > Utilities > Threads`) remains.
    # [#305](https://github.com/aseeber/PyFiji/issues/305)'s four, over six of
    # `ij.plugin.Commands`' seven unbuilt rows — the seventh, `Startup Macros...`, ends in an
    # `Editor` and so needed no name at all, which is #288's *"eight refusals cost four
    # names"* one class further on.
    #
    # **All four are lifecycle and that is the ticket's finding**, so they are worth reading
    # as a block rather than one at a time: a window leaving the screen, a file being written,
    # a file being read back, an application ending. `ij.plugin.Commands` is the only class in
    # this table whose whole gap is one subsystem, where `SimpleCommands`' twenty arms reach
    # eight (`docs/wayfinder/commands-lifecycle.md` §2).
    #
    # Named for the **method** in three of the four, which is `ImagePlus.flatten`'s precedent
    # and for its reason: `ij.gui.ImageWindow`, `ij.ImageJ` and `ij.IJ` are all classes PyFiji
    # builds a great deal of, so naming any of them would price a whole file at one or two
    # rows. `ij.io.FileOpener` was the exception and was named for the class because PyFiji
    # had no line of it — `ij1/opener.py` is `ij.io.Opener`, a different class in the same
    # package, and #302's `RoiDefaultsDialog`/`RoiProperties` note is the same distinction.
    # **That exception retired with the entry** ([#510]): `ij1/file_opener.py` is the class,
    # and what replaced it below is named for a method again.
    #
    # ~~`ij.gui.ImageWindow.close`~~ was here from #305 until
    # [#501](https://github.com/aseeber/PyFiji/issues/501) built it, and it left holding four
    # labels of which **three ran and one did not**. It was also the first entry to answer two
    # rows from one absence where neither is the other's popup, and that reading survived the
    # landing exactly: `File ▸ Close` was said to need the save prompt inside the method and
    # `File ▸ Close All` provably not to (`Commands.java:124-125` clears `changes` first) —
    # and the prompt turned out to be unreachable for *both*, because `:426`'s first disjunct
    # is `ij==null`, so the half the two rows were said to want differently is a half neither
    # of them reaches. The two sentences were right about the method and wrong about which of
    # its statements each row stops at, which is #495's *"a refusal sentence is evidence
    # about the sentence"* arriving on an entry whose rows both landed.
    #
    # The one that did not run is below, and its sentence was not wrong either — it named the
    # close truthfully and needs a great deal besides.
    #
    # **`Image ▸ Stacks ▸ Stack to Images` ran one statement at a time rather than by the
    # mechanism arriving**, which is the third thing this entry's departure shows: seventy-one
    # lines of
    # `StackEditor.convertStackToImages` that nothing had written, of which the close was the
    # last but one. It was briefly given a `MECHANISM_NAMES` entry of its own and the entry was
    # **withdrawn by an instrument**: `mechanism_reach`'s calibration asserts that the
    # class-level reading rules *nothing* out, because every site this table has ever named
    # lives in ij1's giant strongly-connected component — and `ij.plugin.StackEditor` is a leaf
    # plugin nothing calls, so the reading ruled out 419 of 424 rows and the clause fired. That
    # is a real property of the vocabulary and worth stating: **a mechanism is something other
    # code reaches, and a row's own plugin class is not one.** `NeedsMechanism`'s rule against
    # naming the class the reader can see is here has a second reading in it, one level down.
    #
    # ~~`ij.gui.ImageWindow's replacing constructor`~~ was the other half of the same class
    # and deliberately not the same entry, from #501 until
    # [#580](https://github.com/aseeber/PyFiji/issues/580) built it:
    # `close()` takes a window off the screen and `:107-131` builds a second one over a live
    # `ImagePlus` and then closes the first, inheriting the canvas (`:111`) or re-fitting it
    # (`:109`), the location (`:112-113`), and saving and restoring `changes` around the close
    # (`:122-126`) so the window it destroys cannot prompt.
    # `ui/image_window.ImageWindow.replace_previous_window` is that arm.
    #
    # **It is the shortest-lived entry this table has had** — one label, and the two tickets
    # either side of it are the mechanism landing and the row it did not free being noticed.
    # That is worth keeping, because the pair is the clearest case of this table's own rule
    # (#148): #317 priced the row at `ij.gui.ImageWindow.close` and was wrong by twenty-four
    # statements, #501 built the close and freed three of the four labels under it, and the
    # fourth became an entry of its own *because* a name that is not quite a row's own hides
    # it. The entry existed to make one row visible for one ticket, and then the row ran.
    #
    # It was named for the constructor and not for `ij.gui.StackWindow`, which is the class
    # `HyperStackConverter.java:229` writes: `new StackWindow(imp2)` is two lines of
    # `StackWindow.java` and `ui/stack_window.py` is those two lines. What the row waited on
    # was inside the superclass constructor it delegates to, and pricing `StackWindow` at
    # that row would have named a file that was finished — a reading the landing confirmed,
    # since `ui/stack_window.py` gained exactly one class attribute for it (`:114`'s type
    # test) and nothing else.
    # ~~`ij.io.FileOpener`~~ was here from #305 until
    # [#510](https://github.com/aseeber/PyFiji/issues/510) built it, and it is the **fourth**
    # entry retired for being paid in full — after `ij.io.SaveDialog`, `IJ.getDirectory's
    # unbuilt arms` and `ij.gui.ImageWindow.close`. It is also the first of the four whose
    # three labels left **three different ways**, and the split is worth keeping because each
    # arm was predicted by a different module and only two of the three predictions held:
    #
    #     Raw...    runs  -- `ij1/raw.py` had argued for four tickets that the dialog in front
    #                        of it was not a second gap, and `ij1/import_dialog.py` is 200
    #                        lines of form-filling that cashed the argument with nothing new
    #                        underneath. Reproduces `img.px=cc6a9b5d` from a 224-byte file.
    #     Revert    runs  -- and by an arm the sentence did not name. `commands.py`'s entry
    #                        said the row needed this class's reader; `revertToSaved:343-344`
    #                        is `if (!path.endsWith(".raw")) imp2 = IJ.openImage(path)`, so a
    #                        TIFF reverts through `ij.io.Opener` and `ImagePlus.setImage` and
    #                        reads no pixel through `ImageReader` at all.
    #     TIFF Virtual Stack... -> `TiffDecoder.getTiffInfo` below, which is **above** this
    #                        class rather than below it: the walk stops one call earlier than
    #                        the sentence claimed, at `FileInfoVirtualStack.java:78-82`.
    #
    # That third one is #502's finding on a fourth entry — *a refusal sentence is evidence
    # about the sentence* — and the module had written its own correction down since #331:
    # `file_info_virtual_stack.py`'s docstring has always said *"the walk stops one class
    # earlier, at :76's TiffDecoder"* inside a refusal naming what is forty lines below it.
    # Building the lower half is what made the upper one the only thing left.
    #
    # **Naming a decoder is not re-opening ADR 0012**, which is the thing to check before
    # reading the entry below as a reversal. That decision gave tifffile the *IFD walk* and
    # `opener.read_header` is that half, built and measured. What `getTiffInfo` owes on top of
    # it is one `FileInfo` per IFD — the offset, the type and the geometry `ij.io.FileOpener`
    # now reads — and `ij1/file_info.py:290-294` names the three decoder fields it leaves out
    # on purpose. So the entry is a transport and not 881 lines of tag parsing.
    #
    # **[#539](https://github.com/aseeber/PyFiji/issues/539) read this entry and did not pay
    # it, and left the reading on it.** The transport is as small as the paragraph above
    # says — `tifffile` gives `page.dataoffsets` and `opener._file_type` already decides the
    # type, so one `FileInfo` per page is a projection and not a decoder. What that paragraph
    # does not price is the **second** absence, which this row's own module names in its
    # docstring and which a landing has to pay in the same commit:
    # `FileInfoVirtualStack.open:120` is `new ImagePlus(fi.fileName, this)`, and `this` is
    # the class's `VirtualStack` half — `getProcessor(n)` at `:198-236`, `getSize`,
    # `getWidth`/`getHeight`, `getSliceLabel`, `deleteSlice` — none of which is transcribed.
    # ADR 0007's `image_plus.PlaneSource` is the seam it would land on (its own docstring
    # says so: *"Stands in for `ij.ImageStack`"*), and `FilePlanes` beside it is keyed on one
    # **path per plane**, where a multi-IFD TIFF is one path at many offsets. So the stack
    # half is a new `PlaneSource` and not a reuse of that one.
    #
    # The entry stayed named for the decoder because that is where the walk stops (`:82`,
    # forty lines above `:120`) and a sentence may name one mechanism — but a reader pricing
    # this row off the entry alone will under-estimate it, which is the same blind spot
    # `Toolbar.repaintTool`'s retirement recorded from the other end on the same commit: this
    # table ranks *where* a name is reachable from and has no column for what paying it costs.
    #
    # ~~`TiffDecoder.getTiffInfo`~~ RETIRED BY
    # [#581](https://github.com/aseeber/PyFiji/issues/581), **the first entry this table has
    # lost to a ticket that paid the thing the entry did not name**. The two paragraphs above
    # are what make that sayable: #539 read the entry and did not pay it, #556 priced the
    # entry's own half at forty statements and *measured that paying it frees no row*, and
    # the paragraph above recorded the second absence behind it. #581 paid both in one
    # commit — `opener.get_tiff_info` and `ij1/virtual_stack.py` — and so the one label left
    # by a name it had never been filed under.
    #
    # **The under-estimate was real and it was in the right direction.** Forty statements
    # against roughly four hundred lines across three files, and the ratio is not the
    # finding: the finding is that this table could see *neither* half's size and would have
    # shown exactly the same single row at either price. A queue keyed on labels ranks what a
    # name gates and has no column for what paying it costs — which is why the two
    # paragraphs above exist as prose rather than as a column, and why the next reader of
    # a one-label entry should read the module's own docstring before pricing it.
    # ~~`ImageJ.quit`~~ RETIRED BY [#630](https://github.com/aseeber/PyFiji/issues/630),
    # **the first entry this table has lost to a ticket that found the sentence's *reason*
    # false while every statement in it was true.** It held one label from #305 to #630 —
    # `File ▸ Quit` — and its sentence described `ImageJ.java:700-706` and `:824-854`
    # correctly, named the thread, the poll, the dialog and `closeAllWindows`, and then
    # ended *"IJ.getInstance() is null here, so the literal transcription of this row's two
    # lines (Commands.java:44-45) is a no-op"*. That clause is #493's ruling quoted
    # accurately and applied to a site #493 did not rule on. `Ij.get_text_panel`'s docstring
    # — the place the ruling lives — says in as many words that `ij!=null` *"means two
    # different things in ij1's own source"* and is answered **per site**, and
    # `Commands.java:44` asks a third thing: is there an application to **end**.
    #
    # **So an entry can be retired by a reading rather than by a build**, which is a
    # retirement cause this table has not had. The four before it went because a class was
    # built (`ij.io.FileOpener`, `IJ.saveAs`, `IJ.selectWindow`) or because the one label
    # left on a name it had never been filed under (`TiffDecoder.getTiffInfo`). This one's
    # method is built too — `ij1/imagej.py`'s quit block and
    # `window_manager.close_all_windows` — but the thing that had kept it in the queue for
    # 325 tickets was a conjunct nobody had re-read against the ruling it cited.
    #
    # **And one clause of it was true and wrongly aimed**, which is the finding to carry
    # forward: the `GenericDialog` is real and this row cannot reach it. `windowClosed` is
    # written at one statement in 1092 lines (`:670`, inside `windowClosing`) and read at
    # one (`:848`), so *Are you sure you want to quit ImageJ?* belongs to the title-bar X.
    # Three refusal sentences and this ticket's own body put that box in front of the row;
    # `imagej.asks_before_quitting` is where the condition that rules it out now lives.
    # `mechanism_reach.SITES`' node and `NARROW`'s membership go in the same commit, which
    # is what that tool's `vocabulary` clause asks for in both directions.
    # **`IJ.selectWindow` was here from #305 to
    # [#613](https://github.com/aseeber/PyFiji/issues/613), and it is the entry retired for
    # being paid whose retirement says the most about what this table cannot see.** It had
    # one label throughout — `Window ▸ Put Behind [tab]` — and the sentence under it was
    # **true in every clause**, which separates it from every retirement above: `ij.io
    # .SaveDialog`'s eighteen left because a chooser was built, `IJ.getDirectory's unbuilt
    # arms`' seven left four different ways because the name was over a set, and
    # `TiffDecoder.getTiffInfo`'s one left on a name it had never been filed under. This one
    # named `WindowManager.setCurrentWindow`, named what that method does on the way, named
    # the two statements between it and the row, and ended *"ij1/window_manager holds that
    # list's image half and no windows"*.
    #
    # Every word of that checked out, and the row was still mispriced, because the last
    # clause reads as *"a second list is missing"* and what was missing was a **derivation**:
    # `ImagePlus.win` is ij1's own window↔image bijection and `window_manager.current_window`
    # is that field read the other way round. So the entry's bill was four members and two
    # call sites, and this table — which ranks a name by the rows it gates and has no column
    # for what paying it costs — showed one row at either price. That is
    # `TiffDecoder.getTiffInfo`'s paragraph below in the **opposite** direction: there a
    # one-label entry hid four hundred lines, here one hid forty, and the common finding is
    # that neither was visible from the queue.
    #
    # `mechanism_reach.SITES`' node goes with it in the same commit, which is what that
    # tool's `vocabulary` clause asks for in both directions — and its tombstone there
    # records the second half of this, which is that the node's `sealed` column had been
    # measuring how many rows select a window rather than how many wait on this one.
    # [#327](https://github.com/aseeber/PyFiji/issues/327)'s two, over three of
    # `ij.plugin.filter.Analyzer`'s five rows -- `Measure` is one label at two paths, so the
    # two names answer three rows and one of them twice.
    #
    # **Neither of them is `ij.process.ImageStatistics`, and that is the ticket's finding.**
    # Three other tickets name the statistics engine as what stands between PyFiji and a
    # measurement, and reading `Analyzer.java` from the top agrees with them. Running it does
    # not: `measure`'s *first* statement is `rt.getColumnHeading(LAST_HEADING)` and its
    # consequence two lines later is `rt.setDefaultHeadings()`, which writes thirty-eight
    # heading strings into a table that has no columns. `ij1/results_table.py` is dense by
    # decision and its header named this door as the one a sparse model would be needed for;
    # the engine is the *second* gate and is named in `analyzer.py`'s header rather than
    # here, because a name in this table with no row refusing on it is dead vocabulary.
    #
    # Named for the method, which is `GenericDialog.addSlider`'s and `ImagePlus.flatten`'s
    # precedent and for their reason: `ij.measure.ResultsTable` is a class PyFiji builds
    # eleven hundred lines of, so naming it would price the whole file at one row -- and
    # would collide with the entry above, which is how the tightening two hundred lines up
    # came to be made.
    #
    # ~~`ResultsTable.setDefaultHeadings`~~ IS RETIRED BY
    # [#508](https://github.com/aseeber/PyFiji/issues/508), WHICH BUILT IT, AND IT IS THE
    # **THIRD** NAME THIS TABLE HAS LOST BY LANDING RATHER THAN BY RENAMING. The two
    # before it are `GenericDialog.addCheckboxGroup` and `enableYesNoCancel` below; the
    # two retired for naming nothing are `a displayed ResultsTable` (#493) and
    # `GridBagLayout's column-growth pass` (#507), and the difference between the two
    # kinds is the whole reason this table keeps its dead entries as comments.
    #
    # **The three labels behind it did not leave together, and none of the three left the
    # way the entry predicted.** #327's reading was that `Measure` stops two methods above
    # `ij.process.ImageStatistics` and that the other two queue behind `Measure`:
    #
    #     Measure              runs -- reproduces command-effects.tsv:347 on both specimens
    #     Plot Z-axis Profile  moves one statement, to `ij.gui.Plot` (4,440 lines)
    #     Measure Overlay      never reached `Measure` at all -> ImageStatistics.getCentroid
    #
    # The third is the finding. `OverlayCommands.measure:83` guards its `IJ.run(imp,
    # "Measure", "")` on whether the area selection contains the overlay element's
    # centroid, and on the recorded precondition the two rectangles are disjoint -- so the
    # row's measured cell (`-` on both specimens, nothing moved) was never a cell about
    # `Measure`, and `empty_cells.py:1094` had said so for four tickets while this entry
    # held the row. A mechanism can be right about why a row refuses and wrong about which
    # statement it refuses at, and only driving it tells the two apart.
    # ~~`ij.gui.Plot`~~ IS RETIRED BY
    # [#587](https://github.com/aseeber/PyFiji/issues/587), WHICH BUILT WHAT ITS LAST LABEL
    # WAITED ON.
    #
    # **No ordinal here, and that is deliberate.** The entry three up calls
    # `ResultsTable.setDefaultHeadings` *the third name lost by landing* and the one below
    # calls `ImageStatistics.getCentroid` *the fourth*; the series was never derived from
    # anything and stopped being maintained there. At least `ij.gui.ProfilePlot` (#570),
    # `ij.gui.ImageWindow's replacing constructor` (#580) and `TiffDecoder.getTiffInfo`
    # (#581) have left the same way since, and several entries above were retired for
    # *naming nothing* or by renaming, which is a different exit. Nothing in this tree
    # partitions them, so a running total written here would be a hand count that goes
    # stale on the next landing and has no instrument to catch it. The two older ordinals
    # are left where they are, as readings that were true when written.
    #
    #     ("ij.gui.Plot", r"ij\.gui\.Plot, which")
    #
    # **The pattern is not the bare class name, for the reason two hundred lines up.**
    # `ij.gui.Plot` is named in eight modules and in one *other* live sentence --
    # `Curve Fitting...`, which is filed on `a non-image top-level window` and mentions the
    # plot in passing as what `Fitter`'s own window would contain. A bare `ij\.gui\.Plot`
    # matches both and `test_the_patterns_are_disjoint_over_every_live_refusal` is red
    # whichever one `mechanism_named` picks. `, which` is a phrase this entry's sentence
    # already used before the tightening, which is what made it safe to make, and it is the
    # same key `z_axis_profiler_survey._GATES` reads the gate reason off.
    #
    # **THE ENTRY HELD THREE LABELS AND LOST THEM ONE AT A TIME TO THREE DIFFERENT SIZES OF
    # PAYMENT, AND ITS NAME WAS RIGHT EVERY TIME.** `Plot Profile` left at #570 for the
    # constructor and the axes (1,565 lines); `Plot XY Profile` left at #579 for
    # `getSize`, which is **four statements**; `Plot Z-axis Profile` left here for
    # `setStyle` and one shape's drawing, about fifty. Three labels, one class, and the
    # three prices differ by two orders of magnitude -- #579's entry said a `MECHANISM_NAMES`
    # row records *which* class a label waits on and has no field for *how much*, and this
    # is that read along the other axis: the same entry, unchanged, was a correct answer to
    # three questions whose answers had nothing in common.
    #
    # `Curve Fitting...`'s mention of the class is now a mention of something PyFiji
    # transcribes, which is why the tightening above outlives the entry: that sentence is
    # still live, still names the plot, and must still match `a non-image top-level window`.
    # ~~`ImageStatistics.getCentroid`~~ IS RETIRED BY
    # [#518](https://github.com/aseeber/PyFiji/issues/518), WHICH BUILT IT, AND IT IS THE
    # **FOURTH** NAME THIS TABLE HAS LOST BY LANDING RATHER THAN BY RENAMING -- after
    # `GenericDialog.addCheckboxGroup`, `enableYesNoCancel` and
    # `ResultsTable.setDefaultHeadings` three entries up.
    #
    #     ("ImageStatistics.getCentroid", r"ImageStatistics\.getCentroid")
    #
    # **It is the only entry in this table's history that held one row through three
    # namings, and the third was right.** `Image > Overlay > Measure Overlay` was filed on
    # `a displayed ResultsTable` (#288), then on `ResultsTable.setDefaultHeadings` (#493),
    # then here (#508) -- and the first two were both the same mistake, *"it needs what the
    # row next door needs"*, where the row next door is `Analyze > Measure`. Paying either
    # of them left the row where it was. Paying this one moved it on the first try, which is
    # what a name taken from the **guard** rather than from the call under it buys.
    #
    # What it cost is four overrides of one method -- `ByteStatistics.java:88`,
    # `ShortStatistics.java:136`, `FloatStatistics.java:172` and `ImageStatistics.java:187`
    # -- whose arithmetic is a coordinate sum. `image_statistics.IMPLEMENTED` gained one bit
    # and the other seven shape and moment options are still one sentence, so the entry's own
    # reading of the price held: the option word is what costs, not the class.
    #
    # **And the row arrived with its other arm already built, which nothing had noticed.**
    # `:86`'s `IJ.run(imp, "Measure", "")` is the three-argument overload that six modules of
    # `ij1/` still describe as absent; [#517](https://github.com/aseeber/PyFiji/issues/517)
    # built it as `executer.run_with_options` one ticket before this one. So the queue had
    # priced this row at one mechanism and it was one mechanism *minus* a sentence that had
    # already gone stale -- which is the `NARROW`-style property this table cannot see,
    # because a mechanism's price is a reading of the tree on the day it was taken.
    #
    # Building it also found that `Analyze > Measure` -- a row this survey has partitioned as
    # `runs` since #508 -- raised a `TypeError` on every click: `Analyzer.run` took one
    # positional where `PlugInFilterRunner._call` passes three keywords, and
    # `Executer.run`'s `catch (Throwable)` swallowed it into a log. The one caller that could
    # find it is the one this entry's row has at `:86`, two menus away.
    # ~~`GenericDialog.addCheckboxGroup`~~ and ~~`GenericDialog.enableYesNoCancel`~~ were two
    # entries here until [#378](https://github.com/aseeber/PyFiji/issues/378), and they are
    # the **first names this table has retired because the mechanism landed**. Every entry
    # before them left by being renamed or re-scoped.
    #
    # `ij.plugin.ScaleBar`'s own dialog is a 3x2 checkbox grid and a `Remove Scale Bar`
    # button, so building that row built both widgets -- and **five** live refusals stopped
    # being true the moment it did. What each of them refuses on now was **measured** by
    # laying its dialog out with the widgets present, and the five did not answer alike:
    #
    #     Set Measurements...    272px of spanning cell against 190 of column   -> layout pass
    #     Analyze Particles...   240 against 196                                -> layout pass
    #     Page Setup...          said so already in its own second clause       -> layout pass
    #     Plots...               said so already in its own second clause       -> layout pass
    #     Calibration Bar...     **fits** under both live measurers             -> its own :132
    #
    # Four name `GridBagLayout's column-growth pass` now, which takes that entry from three
    # rows to seven. The fifth does not: with nothing left in `showDialog` to stop on, the row
    # moved **down its own class** by thirty statements to `CalibrationBar.run:132` and
    # `ImagePlus.flatten`, which is the statement its one recorded cell actually reached.
    #
    # **So paying a mechanism is not one event per row**, and this is the entry that shows it.
    # A reader would expect a retired name to turn its rows green together, or failing that to
    # move them together onto whatever is behind it. These five went three ways -- four
    # sideways onto a layout pass, one down its own class, and none green -- and the only
    # thing that could tell them apart was building the dialog and measuring each one.
    #
    # **The retirement is what `test_no_declared_mechanism_is_dead_vocabulary` is for**, and
    # it fired: a name here with no live refusal is ADR 0014's fifteenth caution, and the
    # ratchet caught both within one run of building the widget. That is the reverse
    # direction of the check the queue is usually read in, and the only time it has fired.
    # [#306](https://github.com/aseeber/PyFiji/issues/306)'s two, over three of
    # `ij.plugin.Hotkeys`' seven rows -- `Add Shortcut... ` and `Add Shortcut by Name... `
    # share the first, because the two labels differ only in how their dialog asks for a
    # command and converge on the same `Menus.installPlugin` call (`Hotkeys.java:71`).
    #
    # **The first entry was named for an effect and not for a method, and it was the only one
    # here whose ij1 method PyFiji had already transcribed.** `menus.install_plugin` does
    # every write `Menus.installPlugin` does, including `menu.add(item)` at `:1520`; what
    # PyFiji could not do was *show* the result, because `ui/main_window._build_menus` walked
    # the tree once and `executer.register_menu_rows` registered once, both before any click.
    # So the gap was neither the class nor the method but the moment: ij1's `Menu` is the
    # widget and PyFiji's was a model something already read. Naming `Menus.installPlugin`
    # would have priced a function this project ships and Fiji's own `*recent commands` row
    # uses.
    #
    # ~~`a menu bar that gains a row after the build`~~ was that entry from #306 until
    # [#515](https://github.com/aseeber/PyFiji/issues/515), and it is the **fifth** retired
    # for being paid -- after `ij.io.SaveDialog`, `IJ.getDirectory's unbuilt arms`,
    # `ij.gui.ImageWindow.close` and `ij.io.FileOpener`. It is also the first retirement in
    # which the name itself is what came apart, and the entry had **written down the clause
    # that did it**: #315 added `Help > Refresh Menus` here on the argument that this name
    # *"names the widest form of that mechanism rather than the narrowest"*, three rows under
    # one word because one of them replaces every row where the other two add one.
    #
    # #515 built the narrow form and the wide one stood. `ui/main_window` is now the tree's
    # peer (`menus.set_menu_bar_peer`) and `Menu.add` on a showing menu draws the row, binds
    # its accelerator and reaches `Executer` -- so `Add Shortcut... ` and `Add Shortcut by
    # Name... ` run, and `Refresh Menus` and `Install... ` re-file onto the entry below,
    # which is the wide half spelled on its own. **Four rows, two green and two moved, and
    # the vocabulary is the same size afterwards**: a widest-form name is a bet that the
    # narrow case will not be paid first, and this is that bet losing.
    #
    # ~~`a menu bar rebuilt and replaced after the build`~~ was the entry #515 split off, and
    # [#529](https://github.com/aseeber/PyFiji/issues/529) retired it **one ticket later** --
    # the shortest life any name in this table has had, and the sixth retired for being paid.
    # Its two rows went two ways: `Help > Refresh Menus` runs, and `Plugins > Install... `
    # re-files onto the entry below.
    #
    # **What it cost to pay was one line, and the refusal that carried this name had named
    # it.** `ij1/imagej_updater.py`'s docstring, as #515 left it, read *"what is missing is the
    # statement after it -- ij1's `ij.setMenuBar(mbar)` at `Menus.java:270-273`, the
    # adoption"*, and that is what the ticket built: `addMenuBar`
    # ends on it in ij1, on the **first** build as much as on a rebuild, and PyFiji had spelled
    # it as four statements inline in `ui/main_window._build_menus`. A constructor's worth of
    # code is a thing a rebuild cannot call, so the mechanism was never a method ij1 has and
    # PyFiji lacks -- it was a method PyFiji had written as a constructor. That is the second
    # time this family of names has turned out to be about *where* a statement lives rather
    # than whether it exists; #515's was the first (*"the gap is neither the class nor the
    # method but the moment"*), and the pair is why a `Menus`-shaped refusal is worth
    # re-reading before it is priced.
    #
    # The second of its two rows is the finding this entry leaves behind. `Install... ` did not
    # move when #482 built its chooser, did not move when #515 renamed its mechanism, and does
    # not move now: `PluginInstaller.java:86` has been its refusal statement through **four**
    # accounts of what is in front of it -- `ij.io.SaveDialog`, then two spellings of the menu
    # rebuild, now a ruling -- and with `:97` built there is no transcription left there at
    # all, only the question below.
    #
    # ---- what `Install... ` waits on instead, and it is not a method ----
    #
    # **The first entry in this table whose subject is a decision rather than a thing**, and it
    # is spelled for the statement the row stops at, which is #290's rule and is how every
    # other entry here is spelled. `PluginInstaller.install`
    # asks `Menus.getPlugInsPath()` at `:64`, `:73` and `:86` and writes a file under it at
    # `:93`; `menus.plugins_path` answers that read today, pointing at the **measured install**.
    # ADR 0017 is read-the-install, ADR 0020 says where PyFiji's own plugin rows come from and
    # not where an installed file lands, and `tools/write_census.py` is the instrument built
    # because a write PyFiji makes is a thing somebody has to have decided. So the row stops at
    # the statement that asks for the destination.
    #
    # `the JVM's own property table` and `the toolbar's macro-tool slots` are the precedents
    # for a name whose subject is outside ij1's class graph; this one goes one step further,
    # because what is outside the graph is a ruling. `mechanism_reach.SITES` sites it on the
    # read itself -- `(ij.Menus, getPlugInsPath)` -- which is the statement the walk has to
    # reach for the row to be waiting on this at all.
    # ~~`("a plugins directory PyFiji may write into", r"plugins directory PyFiji may write into")`~~
    # IS RETIRED BY Batch 22 (`B22-1` / [#656](https://github.com/aseeber/PyFiji/issues/656)),
    # which completed `PluginInstaller.install` (`PluginInstaller.java:61-97`) and `getToolName`
    # (`:110-138`) under ADR 0022 Ruling R4: `Menus.getPlugInsPath()` resolves via
    # `menus.plugins_path()` (falling through to `SaveDialog` in standalone mode), `.jar` /
    # `*tool.*` / chooser / `Compiler` / `menus.update_imagej_menus()` arms run, and
    # `Install... ` moves from `MENU_GAPS` to `MENU_ROWS`.
    # `mechanism_reach.SITES`' node goes with it in the same commit.
    # **The second entry here whose subject is a decision rather than a thing**, arriving with
    # [#631](https://github.com/aseeber/PyFiji/issues/631) and filed next to the first on
    # purpose: both are rows that stop at a *write* PyFiji has ruled out, and the entry above
    # says why that is spelled for the statement the row reaches rather than for the ruling.
    #
    # One label, `Help > Examples > Open as Panel`. It was on `a non-image top-level window`
    # until #631 built that window, and the move is what ADR 0018's lie rule requires: with
    # `ui/control_panel.TreePanel` in the tree, a sentence sending a reader after `TreePanel`
    # names a transcription that exists. What is left is `SimpleCommands.java:189-190`, two
    # `Prefs.set` calls whose keys are the whole of the row's committed cell
    # (`prefs=(+.Control_Panel.@Main=…, +.Control_Panel.Help.Examples=…)`). `Prefs.set` puts
    # into `ijPrefs` and `Prefs.savePreferences` copies that to `IJ_Prefs.txt` at quit
    # (`Prefs.java:674-680`), so the in-memory half ij1 does on the click is the first half of
    # a file write [ADR 0011](../docs/adr/0011-preferences.md) rules out for good.
    #
    # **This is the broadest site in `mechanism_reach.SITES` and it is honest rather than
    # sloppy**: half of ij1 writes a preference, so the `class` and `method` readings for this
    # name are large where every other entry's are small. What makes it *this row's* barrier
    # is not narrowness, it is that the cell is made of nothing else — the window the row
    # opens is invisible to the instrument for `Control Panel...`'s own reason.
    #
    # ~~`("a preference write", r"preference write")`~~ — **retired by
    # [#649](https://github.com/aseeber/PyFiji/issues/649)**, and it is the **first entry
    # this table has lost to a ruling rather than to a transcription**. Every departure
    # before it was a mechanism being built: a window, a library, a method, a jar. This one
    # was never missing. `Prefs.set` has been in `ij1/prefs.py` since #30 and the two
    # statements the row stops on were one call each; what stood in front of them was ADR
    # 0011's *"never write it"*, and [#646](https://github.com/aseeber/PyFiji/issues/646)'s
    # R3 moved it — `IJ_Prefs.txt` is still read-only and PyFiji writes its own file beside
    # it ([ADR 0022](../docs/adr/0022-what-pyfiji-writes.md)).
    #
    # **So a mechanism queue has two populations in it and only now can tell them apart.**
    # The entry above, `the plugins directory PyFiji may write into`, is the other one and
    # is still here: both were filed as *a decision rather than a thing*, and the test of
    # that reading is what it costs to retire one. This one cost an ADR, four wired
    # listeners and no new transcription of ij1. A name that leaves this table without a
    # line of Java arriving is a name that was measuring a policy, and `mechanism_reach`
    # has no column for the difference — its site set for this entry was `("ij.Prefs",
    # "set")`, a method the port had already built, which is the clearest statement of the
    # distinction the table could have made and did not.
    # ~~`("Menus.uninstallPlugin", r"Menus\.uninstallPlugin")`~~ -- **retired by
    # [#655](https://github.com/aseeber/PyFiji/issues/655)**, which transcribed the method
    # (`Menus.java:1529-1544`), the `Vector` under it and `Hotkeys.removeHotkey`'s whole
    # dialog, so `Plugins > Shortcuts > Remove Shortcut...` runs and the name has no row.
    # It carried one label for its whole life, which is what #306 raised it with.
    #
    # It was named for the method, on `ImagePlus.flatten`'s precedent: `ij.Menus` is a class
    # PyFiji builds three thousand lines of, and this was the one public method of it with
    # no transcription. The reading beside it still holds and is still worth keeping --
    # `installPlugin` and `uninstallPlugin` are the two doors ij1 has to a post-build menu
    # and are **not** halves of one thing, because `uninstallPlugin` never touches a menu at
    # all, which is why the row's own dialog says the shortcut is not gone until ImageJ
    # restarts. #515 built the install and this row did not move; #655 built the removal and
    # the install row did not move. The claim is now tested from both ends.
    #
    # **AND IT IS THE ENTRY THAT BREAKS THE PARTITION THE COMMENT ABOVE PROPOSED.** That
    # one says a mechanism queue holds two populations -- *a decision* and *a thing* -- and
    # offers the cost of a retirement as the test: `a preference write` left on an ADR with
    # no line of Java arriving, so it had been measuring a policy. This entry was filed as a
    # thing, is unambiguously a thing, and **left on the same ADR**: the sentence that
    # refused said *"PyFiji writes no preferences and ADR 0007 section 7 leaves that
    # undecided"*, so what stood in front of fifteen lines of Java was a ruling and not the
    # Java. Both names waited on [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3
    # and one of them also waited on a transcription. So the populations are not two kinds
    # of *name*; they are two kinds of *blocker*, a name can have both, and the retirement
    # cost separates them only when there is exactly one. This table has no column for a
    # ruling, `mechanism_reach.SITES` had `("ij.Menus", "uninstallPlugin")` for this entry --
    # a real method, correctly cited, absent for a reason no site set can express -- and
    # that is the second time in two tickets the queue has been right about a name and
    # silent about what was in the way. Three of this table's last four retirements name a
    # clause of #646 as what moved them -- #649's R3, #648's R1 and this one's R3 -- which
    # is read off those three entries and claims nothing about the fourth.
    # **`ij.process.FHT` WAS AN ENTRY HERE FROM [#324](https://github.com/aseeber/PyFiji/issues/324)
    # UNTIL [#352](https://github.com/aseeber/PyFiji/issues/352), AND WHAT IT LEFT BEHIND IS A
    # RULE ABOUT THIS TABLE RATHER THAN A GAP IN IT.** It carried one row, `Process > FFT >
    # FFT`, and its comment said out loud that landing the mechanism would *not* turn that row
    # green: `pad` reads `ImageStatistics.getStatistics(ip, MEAN, null)` for a padded border's
    # fill value (`FFT.java:348`) and `doForwardTransform` reads `ps.getStats().mean` two
    # statements after the window is shown (`:289`), so `ij.process.ImageStatistics` was said
    # to gate the row from behind the transform. It was named in `ij1/fft.py`'s header rather
    # than here, for this table's own rule: a name here with no row refusing on it first is
    # dead vocabulary.
    #
    # The prediction held and its cause did not. #327 and #329 built `ij1/image_statistics.py`
    # in between, so when #352 transcribed the Hartley transform the arm had **no absent
    # mechanism left at all** -- only untranscribed lines -- and the row was built in the same
    # commit rather than turning green on its own. The entry then had no row refusing on it,
    # which is the condition its own comment gave for dead vocabulary, so it went. The three
    # places that cited it as the precedent for *"landing this does not turn the row green"*
    # (`ij1/image_info.py`, `ij1/printer.py`, `ij1/thread_lister.py`) now cite
    # `GenericDialog.enableYesNoCancel` below, which still carries a row and still has the
    # property.
    #
    # **The lesson is about a sentence naming two absences.** A refusal that names a second
    # gap behind the first is right to say so and cannot be graded on it: this table keys off
    # the first name, and the second one goes stale silently, because nothing refuses on it
    # and so nothing checks it. `tests/test_fft.py`'s
    # `test_the_forward_arm_reached_the_statistics_engine_and_that_stopped_being_a_gap` is
    # what now holds both halves.
    # `Process > FFT > FFT Options...`, same ticket, and **it is the one this table did not
    # expect**: the class's `silent` row, the one the generated body called *cheaper than
    # its row count suggests*, is the one whose absence had never been named. Every widget
    # of that dialog is transcribed and every answer it takes back is a `getNextBoolean`
    # `ij1/generic_dialog.py` has. What it cannot do is place them: ij1 gives a checkbox and
    # a message `gridwidth = 2` (`GenericDialog.java:558`), only a label/field pair makes a
    # single-column cell, and `arrange_grid` takes a column's width from the widest
    # single-column cell in it -- so a dialog with no `addNumericField`, `addStringField` or
    # `addChoice` has two zero-width columns and the first spanning cell refuses by name
    # (`generic_dialog.py:604-619`).
    #
    # **Named for the pass, which is the phrase five other places in the tree already use**,
    # rather than for a class: `java.awt.GridBagLayout` is not in ij1's class graph, so
    # `mechanism_reach.SITES` would have no node to point at and #290's ruling would make
    # the reading red rather than quiet.
    #
    # **The site over-reports and that is stated rather than hidden.** `SITES` names
    # `GenericDialog.addCheckbox`, which every dialog with a checkbox *beside a field*
    # reaches and is not blocked by; what blocks a row is the absence of the field, and no
    # walk of ij1's classes can be seeded on a call that is not made. `a menu bar that gains
    # a row after the build` is the precedent for a site that is reached without being the
    # whole mechanism, and the alternative here was #290's -- leave the gap in prose -- which
    # is not available, because this is a row's *only* refusal and prose cannot discharge it.
    #
    # **`Image > Overlay > Add Selection...` reaches the same absence today and is called
    # built**, which `arrange_grid`'s own *"the growth ij1 never needs"* says cannot happen:
    # `overlay_commands.py:467-470`'s `No Selection` dialog is one message and one checkbox
    # and needs 279 px where its columns give 0. That row is
    # [#288](https://github.com/aseeber/PyFiji/issues/288)'s and #324 does not re-verdict it;
    # it is recorded here so the second row on this name is a re-reading and not a discovery.
    #
    # ~~`("GridBagLayout's column-growth pass", r"column-growth pass")`~~ **was an entry
    # here until [#502](https://github.com/aseeber/PyFiji/issues/502), and it is the first
    # name this table has retired for naming nothing** -- #378's two left because the
    # mechanism landed, which is the opposite event and the only kind the retirement rule
    # above anticipated. Nothing was built for this one. #502 drove all seven of its labels
    # through `executer.run` under the options string `tools/command_effects.js` uses and
    # measured where each stopped: `GenericDialog.showDialog` returns at `:1509-1512` before
    # `pack()`, so **ij1 lays out none of the seven on the arm the reference took** and the
    # pass gated no committed cell at all. Four of the seven were refusing at a `_refuse`
    # call standing on a statement #378 had already built, with the sentence re-aimed at a
    # layout two lines below it and the *call site* never moved:
    #
    #     FFT Options...            nothing refused it but this table -- `_refuse("options")`
    #                               had no caller at all                        -> runs
    #     Reduce Dimensionality...  ij1's own guard at `:32-34` returns above the dialog on
    #                               both specimens                              -> runs
    #     Page Setup...             `_refuse` stood on `:48`'s enableYesNoCancel -> runs
    #     Plots...                  `_refuse` stood on `:69-71`'s checkbox group -> runs
    #     Set Measurements...       `doSetDialog:149-231` is one `_refuse` line  -> an unbuilt arm
    #     Analyze Particles...      `showDialog` below `:360`, then the analysis -> an unbuilt arm
    #     Roi Defaults...           the listener's third statement, below        -> Toolbar.repaintTool
    #
    # The paragraph above about `Add Selection...` is what should have settled it in #324:
    # that row reaches the identical raise and is **built**, and so does `Reslice [/]...`
    # (#386, *"the human click is stopped one module away by generic_dialog.layout's
    # GridBagLayout column-growth refusal"*) and **runs**. Three rows, one wall, two
    # verdicts, and the deciding fact was which ticket wrote a sentence down.
    #
    # The raise in `generic_dialog.arrange_grid` is unchanged and so is every pixel of its
    # six-dialog reading: what a click cannot draw is a true and separate claim, measured in
    # `tests/test_{fft,profiler,printer,roi_defaults,hyperstack_rows}.py`, and this table is
    # not where it belongs. `report_mechanism_queue`'s own sentence is the test -- *one label
    # here is one label that runs the day that mechanism lands* - and for all seven the
    # answer was none.
    # **`ij.gui.MultiLineLabel` stood here from #356 to
    # [#507](https://github.com/aseeber/PyFiji/issues/507), and it is the *second* name this
    # table has retired for naming nothing rather than for being paid** -- the entry above is
    # the first, and the two are the same finding at four labels' distance.
    #
    # It was `Edit > Options > Compiler...`'s, and it was the entry above read one rule
    # earlier: `ij1/generic_dialog.layout` tests for a `Label` whose text has a newline
    # *before* it calls `arrange_grid`, because `GenericDialog.addMessage` builds an
    # `ij.gui.MultiLineLabel` for such a string (`GenericDialog.java:794-795`) -- a `Canvas`
    # that measures its own lines, so no peer metric answers for it. All of that is still
    # true and the widget is still unbuilt. What it has not got is a label.
    #
    # #507 drove all four of its labels the way #502 drove the seven above and measured where
    # each stops:
    #
    #     Compiler...              nothing refuses the macro arm; it writes .javac.target=8,
    #                              which is the session half of its cell        -> runs
    #     AVI...                   `avi_reader._refuse`, nine statements lower; the module
    #                              has raised that sentence all along while `MENU_GAPS`
    #                              declared this one                 -> AVI_Reader's RIFF demuxer
    #     Save                     `FileSaver.java:53` is `if (!IJ.isMacro())` and `IJ.run`
    #                              sets `macroRunning` (`IJ.java:324-327`), so the prompt is
    #                              not on the measured arm at all               -> IJ.saveAs
    #     Save XY Coordinates...   the selection door runs and writes a file eleven bytes
    #                              from Fiji's on both specimens      -> ResultsTable.saveAs
    #
    # **The entry's own comment had written down the reason it was wrong**, twice over, and
    # that is the part worth keeping: it closed with *"landing it does not turn the row
    # green"*, and `ij1/avi_reader.py` kept a whole second sentence for *"what does paying
    # `ij.gui.MultiLineLabel` buy this row"*. Under this pane's published meaning -- *one
    # label here is one label that runs the day that mechanism lands* -- those two notes are
    # not caveats on an entry, they are the entry's refutation, written beside it and read as
    # colour for four tickets. #502 is what made them legible; the lesson is that **a name
    # whose own comment says landing it moves nothing is a name to re-drive, not to rank**,
    # and four of this table's remaining entries still carry that clause.
    #
    # `a modal message box` carried the same gap as an *internal* step from #167 and still
    # does, which is why no sentence here spells the component any more: a message box is a
    # whole window ij1 puts up, where these four rows' dialogs are their own commands' and are
    # otherwise built. `docs/wayfinder/multi-line-label-rows.md` is #507 in full.
    #
    # ---- the three #507 declared, one per re-filed label ----
    #
    # **`AVI_Reader's RIFF demuxer` was declared twice, retired twice, and the second
    # retirement is a landing.** #500 wrote it in and took it out inside one ticket, on the
    # reading that a click stopped nine statements above the demuxer at `:529`'s two-line
    # `addMessage`; #507 wrote it back under #502's opposite rule, which made it the first
    # entry this table ever re-declared. [#637](https://github.com/aseeber/PyFiji/issues/637)
    # built it, and `File > Import > AVI...` runs.
    #
    # **IT IS ALSO THE FIRST NAME TO LEAVE WITH ITS MECHANISM ONLY PARTLY BUILT, AND THE
    # REASON IS WHAT THIS COLUMN MEASURES.** The RIFF walk, the `BITMAPINFOHEADER`, the
    # `idx1` index, the uncompressed decoders and both halves of the virtual/in-memory fork
    # are transcribed and graded against `docs/wayfinder/avi-reader-reference.tsv`, 67 rows
    # measured under `jjs`. Four arms are not: the compressed frames (`javax.imageio`), the
    # YUV layouts, the AVI 2.0 index and the >4 GB arithmetic. Each refuses by name in
    # `avi_reader.ARM_GAPS` **with a measured price**, and not one of them has a menu label
    # waiting on it -- so by this table's own published meaning, *one label here is one label
    # that runs the day that mechanism lands*, there is nothing left for the name to say.
    # A mechanism retires when its last label goes, which is not the same as when its last
    # statement arrives, and this is the first entry where the two are visibly different.
    # **`IJ.saveAs` stood here for one ticket and was retired by landing**, written in by
    # #507 for `File > Save` and built by [#517](https://github.com/aseeber/PyFiji/issues/517).
    # It was the second entry named for a method of `ij.IJ` (`IJ.selectWindow` below is the
    # first and is still here), named that way for `GenericDialog.addSlider`'s reason:
    # `ij1/ij.py` is thousands of lines of `ij.IJ` and the class in this column would price
    # all of it at one row.
    #
    # **What made it a mechanism rather than one missing statement was its shape**, and that
    # reading held up: `IJ.java:2078-2150` is sixteen arms on a lowercased format string,
    # three of which return into an encoder and thirteen of which rewrite the argument into a
    # *menu label* and re-enter the command table through `run(imp, format, "save="+path)`.
    # The comment closed by saying that a transcription of the one arm the row takes *"would
    # be a dispatcher named after a single outcome"* -- so #517 built all sixteen, and the
    # re-entry with them, which is why `ij1/executer.run_with_options` exists. **That clause
    # is the only one in this table's history to have been written as a warning and then
    # honoured by the ticket that retired the entry**; the four entries whose comments say
    # landing them moves nothing are the opposite case, and the paragraph above says what to
    # do with those.
    #
    # The arm `command-effects.tsv:69` takes is the first, `:2087-2089`, into
    # `IJ.saveAsTiff`, and the row now reproduces its whole cell on both specimens.
    # **`ResultsTable.saveAs` stood here for one ticket and is the shortest-lived entry this
    # table has ever had**, written in by #507 and taken out by
    # [#516](https://github.com/aseeber/PyFiji/issues/516). It was
    # `Analyze > Tools > Save XY Coordinates...`'s, it was the only entry whose gap was a
    # claimed *disagreement* rather than an absence, and its comment closed by saying what
    # would settle it: *"a --compare over the written bytes is what would settle it and no
    # instrument in this tree does that for any row"*. #516 did it, and the disagreement was
    # not there. `ij1/results_table.save_as` writes `44123408` and `0f014fd6` -- the cell's
    # own digests, on both specimens -- once the heading line is suppressed, and the heading
    # line is there because `Edit > Options > Input/Output...` is **row 133 of the same
    # sweep** and this row is 365: `Options.java:162` sets `Prefs.dontSaveHeaders` from a
    # checkbox that read false (`command_effects.js:505-512`), and `Prefs.java:578`'s loader
    # for that bit is commented out, so nothing in `reset()` can put it back.
    #
    # **The lesson is one notch below #507's and is about this table's evidence rather than
    # its rule.** #507's finding was that a name whose own comment says landing it moves
    # nothing is a name to re-drive. This one is that a name resting on a *measured
    # disagreement* is only as good as the comparison that measured it: the test guarding
    # this entry compared a `zlib.crc32` against a four-byte SHA-256 prefix
    # (`command_effects.js:669`, `:695-705`) and asserted they differed, which no pair of
    # bytes could have falsified. A refusal whose reason is a digest is exactly what
    # `claim_audit` cannot read, and this is the first time that gap has cost a name.
    # `File > Page Setup...`, [#308](https://github.com/aseeber/PyFiji/issues/308), and it is
    # the entry the row above should be read beside: **the same dialog refuses twice and the
    # two refusals are on two arms of one click.** `Printer.pageSetup` reads the current image
    # at `:35`; with one open it reaches `gd.enableYesNoCancel(" OK ", "Print")` at `:48` and
    # stops there, and with none open `:47`'s test is false and `:49`'s `showDialog` reaches
    # the pass above instead. Both specimens of the effect reference are on the first arm
    # (`command-effects.tsv:88` carries `img=` in both preconditions), so the row is filed
    # here.
    #
    # **Named for the method and not for the button**, which is #327's rule: the No button is
    # one of two things `enableYesNoCancel(String,String)` does (`GenericDialog.java:1140-1144`
    # relabels OK as well), and `ij1/generic_dialog._add_buttons` has carried *the No button*
    # as a named absence since #37 without anything waiting on it. What waits on it is the
    # method.
    #
    # **This entry's row will not run the day this mechanism lands either**, and that is now
    # the third name in this table with the property `ij.process.FHT` was the first to state
    # out loud. It is the first one where a *second arm of the same row* is the evidence
    # rather than a separate construction: `tests/test_printer.py` lays the dialog out with
    # the three-button row `enableYesNoCancel` would give it and it is 42 px over its columns
    # where PyFiji's two-button row is 4 px over.
    # `File > Print...`, same ticket. **The one row in the backlog whose whole body is a
    # subsystem outside the JVM**, and the only ij1 class in the pinned tree that names
    # `java.awt.print` at all -- `grep -rl "java.awt.print\|PrinterJob" ij/` answers with
    # `ij/plugin/filter/Printer.java` and nothing else, which is
    # `docs/wayfinder/the-scope-floor.md` §2's grep re-run.
    #
    # **A mechanism and not a ruling, decided elsewhere and followed here.** That same
    # document ruled the row *buildable* -- *"`QPrinter` exists"* -- and §5 separates it from
    # the four rows ADR 0014 says the effect reference cannot drive, which is a property of
    # the instrument. So `NO_FAITHFUL_FORM` is the wrong table for it and this one is right.
    #
    # **The second name here whose site is not an ij1 class**, after the growth pass two
    # entries up, and `mechanism_reach.SITES` resolves it the same way: the site is the ij1
    # method whose body *is* the subsystem, `ij.plugin.filter.Printer.print`. Naming
    # `java.awt.print.PrinterJob` there would have no node in the class graph, which #290
    # measured as a reading that goes red rather than quiet.
    # ~~`("java.awt.print.PrinterJob", r"java\.awt\.print\.PrinterJob")`~~ IS RETIRED BY
    # Batch 22 (`B22-2` / [#651](https://github.com/aseeber/PyFiji/issues/651)), which
    # implemented Ruling R5 via `src/pyfiji/ui/printer_qt.py` (`QPrinter`, `QPrintDialog`,
    # `QPainter`) and `ij1/printer.print_listener`, transcribing `Printer.print`
    # (`Printer.java:69-152`) while keeping `ij1/` free of `PySide6` and leaving
    # `Page Setup...` intact on `GenericDialog.enableYesNoCancel`.
    # `mechanism_reach.SITES`' node and `NARROW`'s last member go in the same commit.
    # ~~`a listener registry`~~ IS RETIRED BY
    # [#614](https://github.com/aseeber/PyFiji/issues/614), **by being built**, and it is the
    # entry that spent longest being right about the wrong directory.
    # [#321](https://github.com/aseeber/PyFiji/issues/321) raised it for
    # `Monitor Events...` and pointed it at ij1's own four registries;
    # [#538](https://github.com/aseeber/PyFiji/issues/538) built all four with eleven of
    # ij1's thirty-eight firing sites, that row ran, and the name survived on
    # `Orthogonal Views` alone — which meant the **six AWT** registries
    # `Orthogonal_Views.addListeners:169-174` subscribes to, a disjoint set from the four
    # that had just been paid. That made it the one specimen this table has had of **a name
    # outliving every one of its sites**, and `mechanism_reach.SITES` moved by four nodes out
    # and two in while this tuple did not move at all.
    #
    # The second set was never ij1's either, and that is the finding worth keeping.
    # `addMouseListener` and its five siblings have **no ij1 source**: they are
    # `java.awt.Component`'s and `java.awt.Window`'s, and `ImageCanvas.<init>:105-107` and
    # `ImageWindow.<init>:95-101` — the two nodes `SITES` carried — are only the first
    # callers. So a walk of ij1's classes could never have found the thing that was missing,
    # and what paid it is `ij1/awt_listener.py`: `AWTEventMulticaster.add`'s two lines read
    # carefully, six `add` methods, six `remove`s and one call chain. **The category this
    # table was missing is a mechanism whose body is the JDK's**, which
    # [#611](https://github.com/aseeber/PyFiji/issues/611) named from the other side
    # (*"a mechanism whose body is ij1's source costs a reading and one whose body is the
    # JDK's costs a measurement"*) — and this one cost neither a measurement nor a launch,
    # because a listener list is a specification and not a rasteriser.
    #
    # **And the second mechanism its refusal gestured at had been paid 66 tickets earlier.**
    # That sentence ended *"the crosshair wants a selection class this port has no line of"*,
    # meaning `ij.gui.ShapeRoi`, which #548 built for `Grid...`. The clause was kept out of
    # the *lead* on purpose — `mechanism_named` matches the lead, so burying a second name
    # there would have misfiled the row — and the cost of that correct decision is that the
    # clause was checked by nothing and stayed false for 66 tickets. The rule: a refusal's
    # lead is graded on every run of this tool and every clause after it is prose.
    # [#335](https://github.com/aseeber/PyFiji/issues/335)'s **one**, over one of
    # `Image > Color`'s six rows -- and the reason it is only one is the ticket's finding:
    # two of those six end in a window that is not an image, which
    # `a non-image top-level window` above has named since this table existed, and three
    # are measured reaching a type guard and are therefore built.
    #
    # `Show LUT` is the row. Its recorded observable is a **picture**:
    # `command-effects.tsv:173` carries `img.w=326; img.h=188; img.bd=24;
    # img.px=2c623b95`, so unlike every other entry in this table the thing PyFiji would
    # have to produce is a digest and not a behaviour. `LutViewer.run` draws all of it into
    # an off-screen image with `java.awt.Graphics2D` -- a frame, 256 `drawLine` steps per
    # channel, `LookUpTable.drawColorBar`, and three `SansSerif` 12 `drawString`s with
    # `KEY_TEXT_ANTIALIASING` on (`LutViewer.java:49-119`).
    #
    # **Named for the rasteriser and not for `java.awt.Graphics2D`**, which is the opposite
    # of the two entries above whose sites are not ij1 classes -- here the difficulty is
    # that PyFiji *has* the API. `pyfiji/painter.py` is `java.awt.Graphics` narrowed, and
    # `ui/painter.py` satisfies it through Qt; naming the interface would price a seam this
    # project built and would make the row read as unreachable by a walk that can see the
    # calls. What is absent is the pixels those calls produce, and #290's ruling -- a
    # mechanism is named for what a row waits on -- puts the name on the rasterisation.
    #
    # **`mechanism_reach.SITES` points at `ij.LookUpTable.drawColorBar`**, the one ij1
    # method on this row's path that takes a `java.awt.Graphics` and therefore the only
    # node a class-graph walk can be seeded on. The `drawString`s and `drawLine`s are
    # Java2D's own and have no ij1 node at all, which is the growth pass's problem
    # (`GridBagLayout's column-growth pass`) arriving from the other direction: there the
    # site over-reports because it is reached without being the whole mechanism, and here
    # it under-reports because most of the mechanism is below ij1 entirely. Both are said
    # rather than hidden.
    #
    # ~~`("java.awt.Graphics2D's own rasterisation", r"Graphics2D's own rasterisation")`~~
    # **left this table at [#622](https://github.com/aseeber/PyFiji/issues/622), with no
    # label running** — the third retirement of a name and the first that is not a payment.
    # The two before it (`GridBagLayout's column-growth pass`, `ij.gui.MultiLineLabel`) went
    # because the thing they named got built; this one went because the row it named stopped
    # waiting on *it* and started waiting on a name already in the table.
    #
    # What #622 found is that the paragraphs above price a `Graphics2D` and the row needs a
    # `drawString`. `LutViewer.java:49-51` sets **one** rendering hint and it is the text
    # one, so `KEY_ANTIALIASING` keeps Java2D's `VALUE_ANTIALIAS_OFF` — and in that arm
    # `flatten-reference.tsv`'s `java2d` group measures all eleven primitives at two
    # colours, the slanted `drawLine`s included. `ij1/lut_viewer.py` draws the frame, the
    # 255 polyline segments and `LookUpTable.drawColorBar` through
    # `pyfiji/raster_painter.py` and stops at `:116`, where the remaining absence is the
    # greyscale `VALUE_TEXT_ANTIALIAS_ON` coverage of three glyphs — which is
    # `Java2D's antialiased coverage` below, reached by a second route.
    #
    # **The operational test is the one that decided it**: this table's own note says one
    # label here is one label that runs the day that mechanism lands, and after #622
    # `Show LUT` and `Calibration Bar...` land on the *same* day, because one measurement
    # unblocks both. #526 ruled the two names apart on the ground that this one's sites
    # *"draw into a processor"* — and that ground is gone twice over: `Show LUT` reaches
    # `Graphics2D.drawString` directly and never `ImageProcessor.drawString`, and
    # `ImageProcessor.drawString` itself stopped being an absence at #563 when the atlas
    # landed. Two of this entry's three sites were naming built methods.
    #
    # The sentences in `ij1/filler.py`, `ij1/roi.py` and `ij1/surface_plotter.py` still
    # spell the retired phrase and are left alone: all three are **arms of built rows**,
    # which `live_refusals` does not read and which this table's closing note says cannot
    # buy a name in the first place.
    # [#340](https://github.com/aseeber/PyFiji/issues/340)'s **two**, over three of
    # `Process > Batch`'s four rows -- and the finding is that the four do not share one.
    # `Measure...` waits on `IJ.getDirectory's unbuilt arms`, declared since this table
    # existed; `Convert...` waits on the first of the two below; `Macro... ` and
    # `Virtual Stack...` are **one class** and wait on the second. Four rows of one submenu,
    # three mechanisms, and no two of them stop at the same statement.
    #
    # **The first is named for the method, which is `GenericDialog.addSlider`'s precedent and
    # for its reason**: `ij.gui.GenericDialog` is a class `ij1/generic_dialog.py` builds two
    # thousand lines of, so naming the class would price the whole dialog at one row. What is
    # absent is the one door that takes a component the dialog did not make --
    # `BatchConverter.addPanels` builds a `java.awt.Panel` of a `Button` and a 45-column
    # `TextField` and hands it over (`BatchConverter.java:132`, `:140`) -- and every other
    # widget call of that dialog is already here.
    #
    # **The name has been spelled in this tree since #335 and this is the first row to wait on
    # it** -- which is not a superlative but this table's own rule read backwards, since a name
    # here with no refused row behind it goes red on `test_no_declared_mechanism_is_dead_
    # vocabulary` and so could not have been declared earlier.
    # `channel_arranger.PANEL_ABSENT` has spelled `GenericDialog.addPanel` since
    # [#335](https://github.com/aseeber/PyFiji/issues/335) and says in as many words why it is
    # *not* a `MENU_GAPS` entry there: that row is built, its measured click is a type guard,
    # and a name here with no refused row behind it is dead vocabulary. So the sentence was
    # written before the vocabulary could hold it, and what changed is a row, not a reading.
    #
    # ~~`("GenericDialog.addPanel", r"addPanel")`~~ **was an entry here from
    # [#335](https://github.com/aseeber/PyFiji/issues/335) to
    # [#553](https://github.com/aseeber/PyFiji/issues/553), and it is the eighth retired for
    # being paid in full.** It gated four labels; **one** of them runs
    # (`Analyze > Set Scale...`) and the other three re-filed on `ij.io.DirectoryChooser`,
    # which is the worst ratio of the eight -- `ij.io.SaveDialog` freed eighteen of eighteen
    # and `ij.gui.NonBlockingGenericDialog` freed none of three, and this is the first that
    # is neither all nor nothing.
    #
    # **The split is the finding and it is a property of the name rather than of the rows.**
    # `addPanel` is nine statements of `GridBagConstraints` and was never what any of the
    # four was waiting on: all six of ij1's classes that hand it a panel of `Button`s attach
    # a listener to each button in the statement after its constructor, so what a caller
    # hands that method is
    # a picture *plus a method of its own*, and the four labels split on whether that method
    # has a door in this port. `ScaleDialog`'s writes four of its own dialog's fields;
    # `BatchConverter`'s and `BatchProcessor`'s open a folder chooser.
    # `generic_dialog.Cell.action` is the seam and `generic_dialog.new_button` is the
    # constructor that refuses to build a button without one, which is what keeps the three
    # refusals honest rather than turning them into buttons that draw and do nothing.
    #
    # It is therefore the second entry here whose own sentence misdescribed what it was --
    # `GenericDialog.addToSameRow` below is the first -- and the two are opposite errors:
    # that one priced a *geometry* as unmeasurable when it was arithmetic inside
    # `ij.gui.GenericDialog`, and this one priced a *container* when the absence was one
    # call below it. Between them they say what to be suspicious of in a widget-shaped
    # name: the clause about what the widget **is**, never the clause about what reaches it.
    #
    # `Set Scale...`'s picture waits on `arrange_grid`'s column-growth raise, which is the
    # retired entry four screens down and **not** a position in this queue -- #502's ruling,
    # and this is the second label to land on the far side of it after
    # `Edit > Selection > Enlarge...`.
    # ~~`ij.gui.NonBlockingGenericDialog`~~ sat on the next line from
    # [#145](https://github.com/aseeber/PyFiji/issues/145) to
    # [#536](https://github.com/aseeber/PyFiji/issues/536), gating `Macro... ` and
    # `Virtual Stack...`, and it is the **seventh** entry retired for being paid in full --
    # and the first of the seven that freed **no label at all**. Both its rows moved to the
    # entry above, `GenericDialog.addPanel`, so this tuple is one entry shorter and the queue
    # is exactly as long as it was.
    #
    # **That outcome was written on this entry before it happened**, in the paragraph that
    # stood here: *"Both rows would refuse again one statement later, on the entry above ...
    # `showDialog:125` is `addPanels(gd)` and reaches `gd.addPanel` at `:282` or `:291`"*,
    # under #324's *"this entry's row will not run the day this mechanism lands"*. So the
    # retirement is a **prediction discharged** rather than a surprise, and what #536 adds is
    # that the same sentence is true of the third caller nobody had checked: `Fonts...` is
    # filed under `a non-image top-level window` for `ij.plugin.Text`, and `Text.java:49`
    # builds this dialog six statements before `:55`'s `addSlider`. Three labels, one
    # mechanism, and not one of them stopped by it once the four-statement constructor
    # existed.
    #
    # The entry also carried *"Building it anyway would be `GenericDialog.addSlider`'s
    # rejected move, transcribing the branch this machine does not take, one factory over"*,
    # and that was the half worth re-reading: the branch this machine does not take is the
    # **headless** one, `GUI.java:274-275`'s `new GenericDialog(title)`. The desktop arm is
    # the subclass, so building the subclass is transcribing the branch this machine *does*
    # take, and `ij1/gui.py:new_non_blocking_dialog_without_image` writes no headless arm for
    # precisely the reason the old sentence gave for the other one.
    #
    # It was `Named for the class` where the entry above is named for a method, on the ground
    # that *"PyFiji has no line of it"*. True until the ticket that paid it, and the reason a
    # name retires rather than narrows: there is no smaller class-shaped thing left to point
    # at. `ij1/non_blocking_generic_dialog.py` is the whole file.
    # ~~`GenericDialog.addToSameRow`~~ was here from
    # [#314](https://github.com/aseeber/PyFiji/issues/314) to
    # [#525](https://github.com/aseeber/PyFiji/issues/525), and it is the **sixth** entry
    # retired for being paid in full -- after `ij.io.SaveDialog`, `IJ.getDirectory's unbuilt
    # arms`, `ij.gui.ImageWindow.close`, `ij.io.FileOpener` and `a processor-level threshold`.
    # Both its labels ran in the same commit, `Edit > Selection > Enlarge...` and
    # `Image > Properties...`, and neither re-filed.
    #
    # **It is the first entry retired for being paid whose own sentence said why it could
    # not be**, and the sentence is worth keeping because the shape of the error is general.
    # It said: *"`arrange_grid` is measured against real AWT dialogs -- none of which, in
    # this repository, puts two components on one row. That is why the answer is a refusal
    # and not fifteen small branches: a layout nothing has seen still draws, and a dialog
    # that draws wrongly is the false green ADR 0012 forbids."* Every clause of that is
    # true. What it got wrong is **which** of the two tables a reader has to be able to
    # check: the sentence priced the flags as an unmeasured *geometry*, and they are ten
    # statements of `GridBagConstraints` arithmetic inside `ij.gui.GenericDialog` itself --
    # citable, line for line, in a file this port already held two thousand lines of. The
    # one thing that really was missing was `arrange_grid` counting its columns with a
    # constant, and `generic_dialog.column_count` is the fix.
    #
    # **That makes the pair this entry was always read against come apart**, and the split
    # is the ticket's finding. `GridBagLayout's column-growth pass` is still here, and it has
    # to be: it distributes width among columns by a rule that lives in
    # `java.awt.GridBagLayout` and nowhere in ij1, so there is no source to transcribe and
    # six measured dialogs reach it. This one only ever looked like that because it sat next
    # to it. **A mechanism named for a geometry is worth re-reading as a mechanism named for
    # arithmetic**, and the test is whether the lines can be cited in ij1 -- for the three
    # widget entries below (`addSlider`, `addTextAreas`, `addPanel`) they cannot, because
    # what is absent there is a *peer size* that only `tools/awt_dialog_peers.js` can
    # produce. Those three stay, and #525 is the ticket that drew the line between them.
    #
    # Its `mechanism_reach.SITES` node went with it in the same commit, which is what that
    # tool's `vocabulary` clause asks for in both directions.
    # [#301](https://github.com/aseeber/PyFiji/issues/301)'s **two**, over two of
    # `Analyze @ invariant`'s four rows. **All four of that ticket's rows stop inside
    # `ij.gui.GenericDialog`**, on four different `add*` calls, and two of the four were
    # already declared -- `addCheckboxGroup` for `Analyze Particles...` and `addPanel` for
    # `Set Scale...`. So a menu whose four backing classes are 1244, 486, 209 and 191 lines
    # of particle tracing, curve fitting, scale arithmetic and histogram statistics cost two
    # new names, and both of them are widgets.
    #
    # **Named for the method**, which is `addToSameRow`'s precedent one entry up and
    # `addSlider`'s before it: `ij.gui.GenericDialog` is a class `ij1/generic_dialog.py`
    # builds two thousand lines of, so the class in this column would price the whole dialog
    # at one row. What is absent is narrower and it is two things at once --
    # `java.awt.TextArea` has no row in `docs/wayfinder/awt-peer-metrics.tsv`, so there is no
    # width to place, and `addTextAreas` puts its pair inside a nested container
    # `arrange_grid` has no cell kind for. Either half alone refuses, which is what makes
    # this a *widget* entry rather than a second geometry one.
    #
    # `ij.plugin.filter.Calibrator` is the only row on it and its dialog asks for `addPanel`
    # two statements later, so the one class waits on two of this table's entries. The
    # sentence names the one it reaches first and says nothing about the second, for
    # `GenericDialog.SAME_ROW_ABSENT`'s reason: `mechanism_named` takes the first pattern
    # that matches and these patterns are asserted disjoint, so a refusal's sentence may not
    # quote another refusal's name.
    # ~~`("GenericDialog.addTextAreas", r"addTextAreas")`~~ sat on the next line from
    # [#301](https://github.com/aseeber/PyFiji/issues/301) to
    # [#562](https://github.com/aseeber/PyFiji/issues/562), and it is the **ninth** entry
    # retired for being paid in full. The four paragraphs above are its own and every
    # number in them is now wrong in a way worth keeping, because each was wrong for a
    # different reason:
    #
    # * *"`java.awt.TextArea` has no row in `docs/wayfinder/awt-peer-metrics.tsv`, so there
    #   is no width to place, and `addTextAreas` puts its pair inside a nested container
    #   `arrange_grid` has no cell kind for. Either half alone refuses, which is what makes
    #   this a **widget** entry rather than a second geometry one."* -- #545 took both
    #   halves in one `jjs` run and the entry stayed for seventeen more tickets. So the
    #   test the paragraph above proposes for a widget entry (*whether the lines can be
    #   cited in ij1*) answered the wrong question here: the lines **could** be cited, the
    #   peer was the only uncitable part, and once it was measured the entry was an
    #   ordinary transcription wearing a widget's name.
    # * *"`ij.plugin.filter.Calibrator` is the only row on it"* -- it had **four** when it
    #   was paid. #301 declared it with one, #413 added `Convolve...` and #561 re-filed
    #   `Macro... ` and `Virtual Stack...` onto it off `GenericDialog.addPanel`.
    # * *"its dialog asks for `addPanel` two statements later, so the one class waits on
    #   two of this table's entries"* -- true, and the two were paid nine tickets apart by
    #   two tickets that each thought the other half was somebody else's. That is the shape
    #   worth carrying forward: **a row behind two entries of this table is a row neither
    #   entry's ticket will finish**, because each is correctly scoped to its own name.
    #
    # Two of the four labels ran on the retiring commit (`Convolve...`, `Calibrate...`) and
    # two re-filed onto `ij.macro.Interpreter` -- `BatchProcessor.addButtons` binds a *Test*
    # button whose listener runs the batch, so the sentence fifteen statements below the old
    # wall is now one statement above it. Four labels, four different outcomes' worth of
    # reasons and no two alike, which is more than a count ranked by label could have said.
    # ~~`("ij.gui.HistogramWindow", r"ij\.gui\.HistogramWindow")`~~ sat on the next line
    # from [#301](https://github.com/aseeber/PyFiji/issues/301) to
    # [#598](https://github.com/aseeber/PyFiji/issues/598), and it is the **tenth** entry
    # retired for being paid in full. Its own paragraphs follow, with what each got wrong.
    #
    # *"`Analyze > Distribution...`, and the first entry here whose row was measured
    # producing a whole image. `command-effects.tsv:350` records a new 300x246 RGB
    # `X Distribution` window with `img.px=b274536f` -- identical on a 64x64x17 8-bit
    # specimen and a 96x64x16 16-bit one, because `Distribution.run(String)` reads the
    # system `ResultsTable` and never looks at the image."* -- **every word of that is
    # still true and the port now computes the digest**, which is what retires the entry.
    #
    # *"Named for the class because everything below `Distribution.java:107` is one of its
    # three constructor arguments, so there is no narrower thing to name."* -- also true,
    # and it is the reason this entry carried **two** labels rather than one: `Analyze >
    # Histogram` arrived on the same name at
    # [#369](https://github.com/aseeber/PyFiji/issues/369) and left at
    # [#569](https://github.com/aseeber/PyFiji/issues/569) through a *different one of the
    # class's seven constructors*. So the entry is the first here to be paid by two
    # tickets twenty-nine apart, each building a door the other did not need.
    #
    # **What the name hid is what #598 found, and no pattern in this table could have
    # shown it.** The sentence #569 left behind said the second door wanted a copy of the
    # drawing *"that differs from it in three statements"*. That is true of
    # `drawHistogram` and false of the four methods under it: `drawPlot` paints the frame
    # first and in black where the plot paints it last and in `(30,60,120)`, and `drawText`
    # ends with a `drawValueAndCount` the plot has no counterpart for. A mechanism name is
    # a claim about **where** a row stops and never about how wide the thing it stopped on
    # is -- #570's reading, and this is the first entry whose remainder was mis-measured
    # rather than merely unstated.
    #
    # **It was declared absent one class over before any row asked for it.**
    # `ij1/image_statistics.py:119` lists `histYMax` among the fields it does not carry,
    # *"Fields for `ij.gui.HistogramWindow` and `ij.plugin.filter.ParticleAnalyzer`, neither
    # of which PyFiji has"* -- so this entry turned a note into a queue position rather than
    # discovering anything. `ij.plugin.filter.ParticleAnalyzer` is the other half of that
    # sentence and is still absent.
    # [#380](https://github.com/aseeber/PyFiji/issues/380)'s **one**, over all three rows of
    # `ij.plugin.ScreenGrabber` -- and it is the third entry here whose site is not an ij1
    # class, after `GridBagLayout's column-growth pass` and `java.awt.print.PrinterJob`.
    #
    # **The narrowest door in the tree, measured the same way `PrinterJob`'s was.**
    # `grep -rn "new Robot\|java\.awt\.Robot" ij/ --include=*.java` over the 352 files
    # `tools/outside_jvm.SCANNED_FILES` counts answers `ij/plugin/ScreenGrabber.java:48` and
    # `:78` and nothing else, so one class holds the whole population and all three of its rows
    # reach it. `tools/cause_bounds.py` had already committed that from the other side: its
    # `the desktop` cause is *"the pinned tree: the classes reaching
    # java.awt.Robot.createScreenCapture"*, 3 candidates, `keeps 3`, `drops 0`.
    #
    # **A mechanism and not a ruling, for `PrinterJob`'s reason exactly.** The row is buildable
    # -- Qt reads the screen and `tools/capture.py` does it three ways -- and what is absent is
    # a screen read inside `src/pyfiji`, where `grep` finds none of any kind.
    # `ADR 0001:52` rules screenshot diffing out as the *fidelity test* and rules nothing about
    # a row whose product is a screenshot, which is the distinction
    # `docs/wayfinder/the-scope-floor.md` §5 draws for the printer.
    #
    # **Named for the Robot and not for `GUI.getScreenBounds`**, which is the other absence on
    # two of the three rows. Order decides it: `captureScreen` constructs the Robot at `:48`
    # and reads the rectangle at `:49`, so the rectangle is below the refusal and naming it
    # would price a row at a statement it never reaches. `captureImage` has them the other way
    # round and reaches the Robot anyway. The same argument rules out naming
    # `ImageCanvas.hideZoomIndicator` (`:75`): it is three statements above `:78` and returns
    # immediately on the unzoomed canvas both cells record, so paying it turns no row green.
    #
    # **`mechanism_reach.SITES` resolves it the way it resolves `PrinterJob`**: the sites are
    # the two ij1 methods whose bodies *are* the subsystem, `captureScreen` and `captureImage`.
    # `java.awt` has no node in the pinned tree, which #290 measured as the failure mode of
    # naming a mechanism a class-graph walk cannot find.
    #
    # ~~`("java.awt.Robot", r"java\.awt\.Robot")`~~ IS RETIRED BY
    # [#599](https://github.com/aseeber/PyFiji/issues/599), which built all three rows at
    # once -- `ui/screen_grabber` is the `QScreen.grabWindow` seam and `ij1/gui.screen_bounds`
    # is the rectangle two of the three hand it.
    #
    # **It is the only entry this table ever held whose absence was a capability of this
    # desktop rather than a line somebody could add**, which `tests/test_screen_grabber_rows.py`
    # had been saying since #589 left it alone as the last of its kind. That reading was true
    # of the *vocabulary* and false about the work: what was missing was a screen read inside
    # `src/pyfiji`, and Qt had one the whole time. So the thing that distinguished this entry
    # was not that it was harder, it was that nobody had written the seam -- which is the
    # weakest form a mechanism can take and the hardest to see from in front of it.
    #
    # **Three labels, one ticket, and the payout is the entry's own group size**, which is the
    # little table `tests/test_screen_grabber_rows.py` keeps: three-of-three, and the first
    # three-of-three it has had. The reason is the one the comment above gave for naming the
    # Robot rather than `GUI.getScreenBounds` -- order decides where a row stops, and once the
    # Robot is there the rectangle below it is reachable on both arms, so no row re-filed.
    #
    # The two sentences the comment above got wrong, kept because the corrections are the
    # finding:
    #
    #   * *"Named for the Robot and not for `GUI.getScreenBounds`"* was right about where the
    #     rows stopped and wrong about what paying them cost. `getScreenBounds` is below `:48`
    #     and was still work -- a second seam, in a second module -- so a name that is correct
    #     about the wall can be silent about half the bill.
    #   * *"paying `ImageCanvas.hideZoomIndicator` turns no row green"* was right, and the
    #     converse is what #599 found: turning the row green made paying it compulsory,
    #     because `:81` is a restore and a row that took `:75` without it would strand a
    #     canvas hiding its indicator. `image_canvas.hide_zoom_indicator` transcribes ij1's
    #     own early return and declines the repaint, which is a refusal inside a built row.
    # ~~`an unmeasured Java2D advance`~~ IS RETIRED BY
    # [#589](https://github.com/aseeber/PyFiji/issues/589), **by being measured**:
    #
    #     ("an unmeasured Java2D advance", r"unmeasured Java2D advance")
    #
    # **It is the only entry this table has ever retired by running an instrument rather
    # than by writing code**, and its own comment below predicted exactly that -- *"the day
    # it is run at 45 this row runs with no code change"*. That prediction was **two thirds
    # right**, and the third it got wrong is this ticket's finding, kept here because the
    # error is in the *form* a mechanism entry can take rather than in this one's content.
    #
    # The measurement was one line of `tools/roi_bounds_reference.js` -- `45` into `SIZES`
    # -- and two rows of `src/pyfiji/ij1/font_advances.txt` came back, and with them all
    # four numbers of `text[0]`'s rectangle. No code changed for that. What the sentence
    # could not see is that the row had **three more statements** below the one it named:
    # `imp.setOverlay` at `AboutBox.java:64`, `ImageWindow.centerNextImage()` at `:65` and
    # `imp.show()` at `:66`. `ij1/about_box.py` had named them as a tail in a `raise` of its
    # own, so the module was honest; this table had no field for them, because
    # **`MECHANISM_NAMES` records what a row stops ON and never what is below it**. That is
    # #570's *"no field for HOW MUCH"* arriving from the other side: there the error was the
    # size of the named class, here it is the length of the unnamed remainder.
    #
    # And the third statement was not free. `centerNextImage()` is `centerOnScreen = true`
    # and nothing else (`ImageWindow.java:711-713`), which reads as placement; the static
    # has **two** readers eleven lines apart, and the second is `:49`'s
    # `textGap = centerOnScreen?0:TEXT_GAP`. So this row's window has no info line and is
    # 11 px shorter than the same image's ordinary one, and `command-effects.tsv:425`'s
    # `img.win=967,229,626,475` is the evidence -- `frame_size(600, 426)` is 626x**486**.
    # `ij1/image_window._CENTER_ON_SCREEN` carries the argument and
    # `tests/test_help_rows.py` asserts the difference rather than the number, because one
    # number cannot carry a claim about a difference.
    #
    # `mechanism_reach.SITES` loses `("ij.gui.TextRoi", "updateBounds")` on this commit,
    # which is that tool's own rule for a paid name.
    #
    # [#315](https://github.com/aseeber/PyFiji/issues/315)'s **one**, over one of `Help`'s two
    # invariant rows -- and the reason it is only one is the ticket's finding: the other row,
    # `Refresh Menus`, waits on `a menu bar that gains a row after the build` fourteen entries
    # up, which has carried `Hotkeys`' two shortcut rows since this table existed.
    #
    # **The narrowest entry here, and the only one whose whole absence is a single line of a
    # committed file.** `Help > About ImageJ...` builds `SansSerif PLAIN 45` at
    # `AboutBox.java:46` and hands it to `TextRoi` at `:48`; `TextRoi.updateBounds` measures
    # the line through `stringWidth` (`TextRoi.java:544-547`); and
    # `src/pyfiji/ij1/font_advances.txt` has rows at 9 through 20 and at 24 and has none at 45.
    # Six of that row's seven boxes need only what is committed, because `SMALL_FONT` is 20.
    #
    # **Named for the advance and not for `ij.gui.TextRoi`**, which is `GenericDialog.addSlider`'s
    # precedent and for its reason turned around: naming the class would price a module that
    # deliberately transcribes *one* method of a 743-line file (`text_roi.py`'s docstring: *"What
    # a reopened overlay needs is a box, so this transcribes the method that computes one and
    # stops"*), and the class is not what is absent -- `update_bounds` is here, it runs, and it
    # answers this row's other six boxes. What is absent is one measurement.
    #
    # **And the price is two numbers of one rectangle rather than a whole box.**
    # `fonts.java_font_metrics(45, "SansSerif")` answers with no table at all, so `text[0]`'s
    # `y` and `height` are already computed correctly -- 14 and 60, which is what
    # `command-effects.tsv` records -- and the mechanism buys its `x` and `width`. That is why
    # the name is a measurement and not a font: a font would read as a whole face missing.
    #
    # **A mechanism and not a ruling**, for `java.awt.Robot`'s reason exactly: the row is
    # buildable and the instrument that builds it is committed. `tools/roi_bounds_reference.js`
    # takes advances under the JVM Fiji bundles and writes that table; it holds neither lock,
    # and the day it is run at 45 this row runs with no code change. What makes it a mechanism
    # rather than a gap is that no amount of reading substitutes for it -- the table's own
    # header records that a computed advance is wrong for 10 to 64 of its 224 characters at
    # every size in both styles, because Java2D grid-fits through the face's own hinting.
    #
    # ~~`ij.gui.ShapeRoi`~~ IS RETIRED BY
    # [#548](https://github.com/aseeber/PyFiji/issues/548), **by being built**:
    #
    #     ("ij.gui.ShapeRoi", r"ij\.gui\.ShapeRoi")
    #
    # It was [#367](https://github.com/aseeber/PyFiji/issues/367)'s **one**, over the one
    # unbuilt row of `Analyze > Tools` at the specimen-dependent tier -- `Grid...` -- and it
    # was declared with the prediction written into it that *"landing it turns this row green,
    # which is not true of four other entries here"*. **That prediction is discharged
    # exactly**: one label was on it, the label runs, and `report_mechanism_queue`'s standing
    # sentence -- *one label here is one label that runs the day that mechanism lands* -- is
    # exact for the third time, after #537's two-of-two and #539's one-of-one, against
    # #541's entry freeing none of two and #534's freeing one of four.
    #
    # **It is not one of this table's *bets*** and that is worth keeping apart from the
    # retirement kind: a bet is an entry over more than one row, saying they wait on the same
    # thing, and `a displayed ResultsTable`, `ij.gui.ImageRoi` and `ij.plugin.frame.RoiManager`
    # are the three this table has settled. An entry with one label cannot be wrong about
    # which rows move. What it can be wrong about is *where the row stops*, and the reference
    # below is what made that checkable rather than hopeful.
    #
    # **It was named for the class where most of this table is named for a method, and the
    # retirement is what shows that was the right unit.** `ij1/shape_roi.py` is 338 lines
    # against ij1's 1,212 and it does not build `or`/`and`/`xor`/`not`, `roiToShape`, the
    # parser, the flattener, the drawing or the `float[]` door -- so an entry named
    # `ShapeRoi(Shape)` would have retired on the same commit and an entry named
    # `ij.gui.ShapeRoi` *also* retires, because **no label ever waited on the rest of it**.
    # The five other sentences in this tree that name this class (`ij1/duplicator.py:706`,
    # `ij1/resizer.py:247`, `ij1/roi.py`'s two in `float_polygon`, `ij1/roi_scaler.py:152`)
    # are all arms of built rows and none is a `MENU_GAPS` label, which is why the queue falls
    # by one and the class's absences do not become a new entry: **a mechanism name is bought
    # by a label**, which is the rule #535 wrote down when it declined to declare one for an
    # arm of `Channels Tool...`.
    #
    # The retirement is cheap to check and the reference is why: `docs/wayfinder/
    # grid-reference.tsv` graded 4,227 cells with 870 gated at #367 and grades **5,037 with
    # 60** now, on the same table, un-re-measured. The 810 that moved are every cell at
    # `Grid.java:127` or below it.
    #
    # `mechanism_reach.SITES` loses `("ij.gui.ShapeRoi", "<init>")` on this commit, which is
    # that tool's own rule for a paid name.
    # `Edit > Options > Roi Defaults...` and the ROI popup's,
    # [#502](https://github.com/aseeber/PyFiji/issues/502) -- one label, two rows, and the
    # name that **replaces** the growth pass this table retired on the same commit. It is
    # the first swap this vocabulary has made: #378's two retirements were subtractions and
    # #324's, #290's and #306's additions were additions, where here one entry leaves and
    # one arrives because a single row was re-measured and found to be behind a different
    # wall than the one it named.
    #
    # **What makes it this row's mechanism is which arm the cell is on.** A click cannot
    # draw the dialog at all -- `arrange_grid`'s fourth dialog, over by one pixel on ij1's
    # own advances -- but `command-effects.tsv:140` is driven through `IJ.run`, so
    # `GenericDialog.showDialog` returns at `:1509-1512` and `dispose`'s once-only
    # `finalizeRecording` calls the listener. `RoiDefaultsDialog.dialogItemChanged` then
    # reads the Choice, sets `Roi.defaultColor` and at `:50-51` repaints two toolbar icons,
    # which is where it stops. Everything the row does after that -- stroke width, group,
    # group names, `saveGroupNames` -- is below it.
    #
    # **And the entry is load-bearing in a way most here are not**: `notify_listeners`
    # transcribes ij1's own swallow (`GenericDialog.java:1859-1863`), so without this
    # `MENU_GAPS` row the click would *succeed*, log an error nobody reads, and leave three
    # of the four settings unwritten. ADR 0018 §2's reason for `NeedsMechanism` existing.
    #
    # **`mechanism_reach.SITES` points at `ij.gui.Toolbar.repaintTool`**, a real ij1 method
    # with a real body, so this one needs none of the apologies the growth pass carried: the
    # site is the mechanism rather than a stand-in for it, which is the half of #290's
    # ruling the retired entry could never satisfy.
    # ~~`("Toolbar.repaintTool", r"Toolbar\.repaintTool")`~~ **was an entry here from
    # [#502](https://github.com/aseeber/PyFiji/issues/502) to
    # [#539](https://github.com/aseeber/PyFiji/issues/539).** It was declared on the commit
    # that retired the growth
    # pass -- the swap the paragraphs above describe -- and it is retired now the ordinary
    # way, *because the mechanism landed*: `ij1/toolbar.repaint_tool` is
    # `Toolbar.java:1069-1081`, `ij1/roi_defaults_dialog.dialog_item_changed` runs to its
    # `return true`, and `Roi Defaults...` is in `MENU_ROWS`.
    #
    # **It is the one entry here that was itself a *correction* of an entry retired for
    # naming nothing, and that then got retired for being paid**, which is what makes the
    # pair worth reading together. The growth pass left because no live refusal named it; this name was
    # written to take its place and name the thing a reader would actually have to build;
    # and when somebody built that thing it cost three tuples, a fifteen-case table ij1
    # already spells twice, and a listener. So the substitution was correct -- the row really
    # did stop at `:50-51` and not at the layout -- and the *price* the name implied was
    # wrong by about two orders of magnitude, which is a thing this table has no column for.
    #
    # `report_mechanism_queue`'s standing sentence -- *one label here is one label that runs
    # the day that mechanism lands* -- is **satisfied exactly**: one label, and it runs.
    # #541's seventh entry freed none of two and #534's freed one of four, so for both of
    # those the sentence was an upper bound; #537's freed two of two and this one frees one
    # of one, so for both of those it is exact. What makes this entry the plainest of the
    # four is that its group was a SINGLE label: the queue and the vocabulary fall by one
    # each, and no second fact is needed to explain either number.
    # **`CompositeImage.getActiveChannels` was written into this table by
    # [#535](https://github.com/aseeber/PyFiji/issues/535) and taken out again before it
    # landed**, and the reason is a rule this table had never had to state, because no ticket
    # before it had tried to add a name on a commit that made the naming row *run*:
    #
    #     ("CompositeImage.getActiveChannels", r"CompositeImage\.getActiveChannels")
    #
    # #535 built `Channels Tool...`' window and found that what was left was not the checkbox
    # column its old refusal sentence named -- `:83`'s `getNChannels()` has been here since
    # #71, so the column is as long as Fiji's -- but the array the boxes are *synced from*
    # (`CompositeImage.java:513-515`), a render cache ADR 0007 declines. That absence is real
    # and is named in `ij1/channels.ACTIVE_CHANNELS_SENTENCE`. It is **not a mechanism**, and
    # the distinction is what this comment is for.
    #
    # **This vocabulary is keyed on labels that refuse.** `live_refusals()` is the population,
    # `report_mechanism_queue` ranks it, and `one label here is one label that runs the day
    # that mechanism lands` is the entry's whole meaning. `Channels Tool...` runs, so it
    # contributes no label; an entry here would have had a count of **zero** and would have
    # been invisible to the queue it is vocabulary for -- which is precisely the condition
    # `GridBagLayout's column-growth pass` and `ij.gui.MultiLineLabel` were *retired* under,
    # *no live refusal names it any more*. Adding one in that state would have been those two
    # retirements run backwards.
    #
    # What tracks it instead is `tools/silent_arms.py`'s `ROW_EXPOSURE`, which exists for
    # exactly this shape: an absence inside a row that runs. `ij1/roi_manager.BUTTON_REFUSALS`
    # is the idiom at the same tier and names no mechanism either, for the same reason and
    # with the same five sentences. So the rule is: **a mechanism name is bought by a label,
    # and an arm of a built row has no label to pay with.**
    #
    # [#642](https://github.com/aseeber/PyFiji/issues/642)'s entry, and it is the successor
    # of `a floating paste selection` above — the **fifth** name `Plugins > Utilities >
    # Benchmark` has been filed under, after that one twice (#321, #638),
    # `IJ.setAutoThreshold` (#527), `ij.plugin.filter.ParticleAnalyzer` (#564) and
    # `ij.plugin.filter.ThresholdToSelection` (#621).
    #
    # **It is the narrowest filing this table has ever carried and the first that is a
    # single statement with nothing under it.** Every one of the four before it named
    # something with a body — a static that funnels into 1,390 lines of
    # `AutoThresholder`, a 1,100-line plugin filter, a rasteriser, a canvas gesture — and
    # each was the *first* thing a reader of `Benchmark.java` would stop at rather than the
    # thing the row stopped at. This one is `rt.sort("Time")` at `Benchmark.java:90`, with
    # all 62 of the row's operations run, its results table built to thirteen rows and two
    # statements left below it. `counter == 62 == benchmark.OPS` is derived by
    # `tests/test_utilities_rows.py` from the drive itself, so the claim *"the row stops
    # here"* is measured rather than read.
    #
    # Named for the **method** and not for `ij.measure.ResultsTable`, which is #290's rule
    # and the same reading `IJ.setAutoThreshold` and `GenericDialog.addSlider` above are
    # named by: `ij1/results_table.py` is 1,700 lines and backs
    # `Results > Summarize`/`Distribution`/`Set Measurements...`, so naming the class would
    # price a thing that is here and would put a transcribed class in `claim_audit`'s
    # residue. `transcribes(ResultsTable, sort)` is false and `transcribes(ResultsTable,
    # add_value)` is true, which is exactly the distinction the method-level name keeps.
    #
    # ~~("ij.measure.ResultsTable.sort", r"ResultsTable\.sort"),~~
    # **RETIRED AT [#647](https://github.com/aseeber/PyFiji/issues/647)**, which built the
    # method. `Benchmark` was its only label, so the entry goes with the row and the
    # vocabulary falls 6 -> 5.
    #
    # **THE METHOD-LEVEL NAMING IS WHAT MADE THE PRICE READABLE, AND THE PRICE WAS RIGHT.**
    # #642's paragraph above said this was *"the narrowest filing this table has ever
    # carried"* and that is what it cost to pay: forty-eight lines of `sort` and nineteen of
    # `ComparableEntry`, in a class the port already had whole. A class-level name
    # (`ij.measure.ResultsTable`) would have priced a 1,700-line transcription and nothing
    # would have read the filing as cheap. So the two retirements two tickets apart —
    # #642's `a floating paste selection` and this one — are the same rule paying out twice.
    #
    # **WHAT THE BUILD FOUND THAT THE FILING COULD NOT.** The forty-eight lines are not the
    # interesting part; the *order* is, and it is not derivable from them.
    # `ComparableEntry.compareTo` ends in a bare `<`/`>` pair, so a numeric NaN compares
    # equal to every value, and a column of NaNs between descending numbers comes back from
    # `Arrays.sort` **in the order it went in**, with no exception, at ten rows and at forty.
    # `tools/results_table_reference.js`' `sort` group is seventeen tables driven through
    # ij1 under `jjs` to settle that and three other questions a reading gets wrong. The
    # lesson for a future filing is the one `avi_reader`'s `run` arm already taught in
    # another register: **a mechanism's line count prices the transcription and says nothing
    # about what has to be measured before the transcription can be trusted.**
)


def mechanism_named(sentence):
    """Which mechanism a refusal's sentence names, or `None` for one nothing declares."""
    for name, pattern in MECHANISM_NAMES:
        if re.search(pattern, sentence):
            return name
    return None


def live_refusals():
    """`label -> sentence` for every label that is **transcribed and still refuses**.

    A label and not a row, which matters twice over and is `report_mechanism_queue`'s
    paragraph: two of these answer two paths each.

    The two live tables, which `tools/claim_audit.py:323` reads for the same reason: they
    are the owners, and anything else naming a mechanism is a copy. `OPEN_SAMPLES_GAPS` is
    empty today and is read anyway — an empty table is not evidence that it will stay
    empty, and reading it is what puts a future entry in front of the vocabulary check
    instead of outside the queue.

    **`pyfiji_rows()` first, and it is not decoration.** Importing `pyfiji.ij1.executer`
    imports every module it walks, and several read a preference at import; `prefs.load()`
    raises `PrefsLoadedTooLate` once a key has been served from its default. So an import
    here without the boot makes `pane_pyfiji` — which runs *after* this one under `--check`
    — die on ij1's ordering guarantee (`ImageJ.java:160`). #150 shipped that bug for one
    commit's worth of minutes and `--check` caught it. `pyfiji_rows` memoises, so this is
    one boot per process however the panes are ordered.
    """
    src = str(ROOT / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    pyfiji_rows()
    from pyfiji.ij1 import executer

    return {**executer.MECHANISM_GAPS, **executer.OPEN_SAMPLES_GAPS}


def report_mechanism_queue(report):
    """The mechanism queue: mechanisms ranked by rows that refuse **today**.

    **This is a different question from "rows a mechanism gates", and
    [#150](https://github.com/aseeber/PyFiji/issues/150) is why the difference is worth a
    reading.** That ticket ranked 38 mechanisms by rows gated — a file-level scan of ij1's
    source for the mechanism's name — and the top three entries were all wrong in a
    different way:

    * **blind through a helper.** `Writer.java` contains *no* mention of `SaveDialog`; its
      eleven `File ▸ Save As` rows reach it at `FileSaver.java:73`. So the map's own
      *"no image can be saved"* was invisible to a scan of the mechanism that gates it.
    * **a mention is not a gate.** 276 backlog rows named the modal-message family and 250
      of them named only `IJ.error`/`IJ.showMessage` — a notice on a *failure* arm, which
      `ij.Ij.error` already answers by storing `lastErrorMessage` and logging.
    * **a class over-counts the arm.** `Options` backs seven rows and one of them
      (`arg=="reset"`) reaches the `showMessageWithCancel`; `ContrastAdjuster` backs three
      and *none* of them do — both its sites are `case APPLY`, a button inside a window
      that has to exist first.

    So ADR 0014's #150 addendum rules the 38-row table a **sketch**. What is not a sketch
    is this: a row that is transcribed and refuses by name has already had its arm read,
    once, by whoever transcribed it, and the mechanism it waits on is recorded where the
    row lives. Ranking *those* needs no scan and no judgement — which is why it is a
    reading and the reach table is a ticket.

    The count is small on purpose. It is the number of rows a mechanism turns green **the
    day it lands**, and ADR 0014's #106 addendum is the reason to publish it beside nothing
    else: `PlugInFilterRunner` was *"the single largest mechanism at 105 rows"* and landing
    it produced **one** working row.

    **The unit is a label and this printed `rows` until
    [#302](https://github.com/aseeber/PyFiji/issues/302).** `live_refusals` is keyed by
    label, and two of its entries are one label at two paths — `Measure`
    (`Analyze ▸ Measure` and `<roipopup> ▸ Measure`) and `Roi Defaults...`
    (`Edit ▸ Options` and the same popup). So this total is smaller than
    `report_partition`'s `NeedsMechanism` bucket by exactly two, and the sentence promising
    *rows* was already undercounting by one before #302 doubled it. The wording is what
    moved; the derivation did not, because counting rows here means handing this function
    the tree and grading a projection of `classify_row`, which
    `docs/agents/testing-instruments.md` says to think twice about and which is a ticket of
    its own. `tests/test_roi_defaults.py`'s
    `test_the_mechanism_queue_is_keyed_by_label_so_two_of_its_entries_are_two_rows` pins the
    set of offenders rather than the gap, so a third makes somebody decide.
    """
    live = live_refusals()
    print(f"\n  the mechanism queue -- {len(live)} labels are transcribed and still refuse, "
          f"by the mechanism named:")
    per = collections.Counter()
    unknown = {}
    for label, sentence in live.items():
        name = mechanism_named(sentence)
        if name is None:
            unknown[label] = sentence
        else:
            per[name] += 1
    table([(n, name) for name, n in per.most_common()], [6, 40])
    report.note()
    # **THIS NOTE SAID *one of these sits at two paths* AND THE SET HAD BEEN EMPTY FOR 65
    # TICKETS**, found by [#604](https://github.com/aseeber/PyFiji/issues/604). #508 built
    # `Measure` and took the count from two to one; #539 built `Roi Defaults...` and took it
    # to zero, and `tests/test_roi_defaults.py` asserts `multi == set()` and has been
    # **green** across every one of those 65 landings. So this sentence and the pin it cites
    # disagreed, the pin was right, and the pin's own docstring says *"the set is now
    # empty"* three lines above the assertion.
    #
    # That is the second sentence this ticket caught in exactly that shape — the other is
    # `ij1/simple_commands.py`'s two counts of `MENU_GAPS`, which read *seven* over a table
    # of six while `tests/test_simple_commands.py` pinned `(18, 6)` and stayed green. Two
    # independent instances, two files, two different authors of the drift, one cause: **a
    # prose number that cites its oracle is still not checked by it.** A test going red
    # moves the pin and leaves the sentence; nothing reads the sentence until somebody has a
    # reason to. The repair here is to stop stating the number — the set is derived three
    # lines down and the note now points at it rather than repeating it.
    report.note("one label here is one label that runs the day that mechanism lands, which "
                "is not the same as the rows it gates -- see this function's docstring and "
                "ADR 0014's #150 addendum for the three ways those differ. And a label is "
                "not always one row: a label sitting at two paths makes the partition's "
                "NeedsMechanism bucket larger than this total, and "
                "tests/test_roi_defaults.py derives the set that does. It held `Measure` "
                "and `Roi Defaults...`, #508 and #539 built them, and it has been empty "
                "since -- so the bucket and this total agree today, which is a property of "
                "today's queue and not of the derivation.")
    if unknown:
        report.fail(f"{len(unknown)} refusal(s) name a mechanism `MECHANISM_NAMES` does not",
                    "; ".join(f"{label}: {sentence[:60]}" for label, sentence
                              in sorted(unknown.items())))
    else:
        report.ok(f"every one of the {len(live)} refusals names one of "
                  f"`MECHANISM_NAMES`' {len(MECHANISM_NAMES)} mechanisms")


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
    # **A non-unique key, kept on purpose**, and the only one left in the tree after
    # [#192](https://github.com/aseeber/PyFiji/issues/192). The label collides on 10 keys over
    # 20 of these rows — and all 10 agree on `iface` and on `klass`, because a command has one
    # interface however many paths it sits at, which is the question this map asks. So the
    # duplicates agreeing IS the answer rather than a near miss. `tools/join_keys.py` pins both
    # halves: that the 10 still collide, and that all 10 still agree. Contrast `paths_by_label`
    # above, where every collision disagreed on the column that was read.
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

    # ---- the ceiling, the other side of the same axis (#163)
    #
    # The floor above can promote a row to specimen-dependent and never demote one. This can say a
    # specimen-dependent tier is **not licensed by the specimens** and never that an invariant one
    # is wrong. It prints here rather than in a document because #141's rule is that a caveat
    # nothing reads drifts, and the tier is what a ticket author reads.
    #
    # Until #185 the reference's pass a was a row's first invocation in the JVM and pass b the
    # second, so a row with a first-time-only effect differed between the passes for a reason that
    # was not the specimens. The reference is now two launches, one specimen each, and every pass
    # is a first invocation -- so that cause is gone and what the ceiling reports instead is any
    # asymmetry between the two launches, with `run_order_tiers.CAUSES` naming the three things it
    # can be. The block stays here rather than in a document because #141's rule is that a caveat
    # nothing reads drifts, and the tier is what a ticket author reads.
    report.note()
    ceiling = None
    try:
        ceiling = rot.audit()
    except AssertionError as exc:
        # `precondition()` raises when two readings of a field disagree, which means the reference
        # itself is inconsistent. A `fail` rather than a traceback, so the rest of this pane still
        # runs and the message is the one worth reading.
        report.fail("the reference's own precondition reads two ways", str(exc)[:200])
    if ceiling is not None:
        bad = rot.findings(ceiling)
        if bad:
            report.fail(f"{len(bad)} finding(s) against run_order_tiers' census")
            table([(b[:150],) for b in bad], [150])
        else:
            report.ok(f"{len(ceiling.unlicensed)} tier(s) not licensed by the specimens and "
                      f"{len(ceiling.contaminated_cell)} clean tier(s) over a contaminated cell, "
                      f"all named")
        report.note("a tier below reads specimen-dependent because ONE LAUNCH saw something the "
                    "other did not, and none of the three causes is the specimens. Do not "
                    "commission a purpose-built reference off one without reading its cause. The "
                    "old warning here -- that (specimen b, first invocation) had never been "
                    "measured -- is discharged: #185 measured it, and of the nine tiers #163 "
                    "called unlicensed, eight corrected to invariant and the ninth is a coin "
                    "-- it corrected on one of the two sweeps and not the other.")
        flagged = ceiling.unlicensed + ceiling.contaminated_cell
        # `.get`, not `[...]`: a row that is flagged and *not* in the census is precisely what the
        # finding above reports, and this pane must not die on the condition it exists to name.
        cause_of = {v.label: rot.KNOWN.get(v.label, {}).get("cause", "NOT IN THE CENSUS")
                    for v in flagged}
        table([(v.label, cause_of[v.label],
                "cell only" if v.licensed else "tier unlicensed") for v in flagged], [26, 30, 18])
        for cause in sorted(set(cause_of.values())):
            report.note(f"  {cause}: {rot.CAUSES.get(cause, 'named by no mechanism')}")
        report.note("and one invocation order is still one reading: a row whose first-invocation "
                    "effect an EARLIER row had already spent reads invariant here, on both "
                    "launches. #185's re-take made the order symmetric rather than removing it, "
                    "so the tier is right and the cell is as understated as it was -- the four "
                    "`GelAnalyzer` rows are the measured instances: all four timed out instead "
                    "of returning on one sweep and one of them did on the other, which is a "
                    "better-labelled unknown and not a fix. cell_reproducibility.py has them.")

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
def on_path():
    """`src/` on `sys.path`, idempotently. The tool lives beside the package.

    Separate from `pyfiji_rows`' memoised boot because two callers need the import to
    work and only one of them may call `prefs.load()` — see `precondition`.
    """
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))


_PYFIJI = None

#: Which of ij1's two popup builders won, set by `pyfiji_rows` and noted by `pane_pyfiji`.
#: `"macro"`, `"props"` or `None` — see `_popup_rows`.
_POPUP_KIND = None

#: The install `--ijpath` named, or `None` for the bare tree this tool has always measured.
#: Read from `sys.argv` at import so `pyfiji_rows` can apply it before `prefs.load()`, which
#: is the one ordering that matters (`prefs.load` may run once per process).
_IJPATH = None
for _i, _arg in enumerate(sys.argv):
    if _arg == "--ijpath" and _i + 1 < len(sys.argv):
        _IJPATH = sys.argv[_i + 1]
    elif _arg.startswith("--ijpath="):
        _IJPATH = _arg.split("=", 1)[1]

_DRIFT = None


def newer_than_the_measurement():
    """`{label: Row}` for rows the install has that `command-inventory.tsv` never saw.

    **This pane's two sharpest checks used to have one reference and needed two.** Both
    *"a label no Fiji menu has"* and *"a registered command with a label Fiji does not
    have"* exist to catch **PyFiji** inventing a row, and they read the committed
    measurement to decide. That measurement is a walk of an install that keeps moving: when
    `TurboReg_-2.0.1.jar` arrived after the walk, both fired on `TurboReg `, naming PyFiji
    for a row Fiji's bar has and the file has not
    ([#105](https://github.com/aseeber/PyFiji/issues/105)). The asymmetric half that sets
    the exit status was blaming the subject for the reference moving.

    `tools/install_drift.py` is the second reference — the install's own jars and `luts/`,
    against the measurement's own `jar` column — and it needs `--ijpath`. **Without one this
    returns nothing and every label stays a failure**, which is the right default: a bare
    run has nothing to appeal to, and a check that softened on a missing flag would soften
    on every CI run.
    """
    global _DRIFT
    if _DRIFT is None:
        if not _IJPATH or not (WAYFINDER / "command-inventory.tsv").exists():
            _DRIFT = {}
        else:
            sys.path.insert(0, str(ROOT / "tools"))
            import install_drift
            _DRIFT = install_drift.drift(_IJPATH).labels()
    return _DRIFT


def bridge_leaf_paths():
    """Every menu path `pyfiji.fiji_bridge.install` puts a row at, from the table it installs.

    The **subject** of the comparison below, not its reference — this says which of PyFiji's
    rows are the bridge's, and nothing about whether they are right. Reading it out of the
    same table the bridge installs from is what makes that safe: a row the table gained is a
    row this set gains, so it enters the comparison rather than escaping it. The direction
    that could escape is a row the table *lost*, which PyFiji then does not draw either and
    which `report_converse`'s ratchet is over.

    Separators and submenu titles are dropped: `install` adds those through `add_separator`
    and `Menu`, and neither is a leaf on either side.
    """
    on_path()
    from pyfiji import fiji_bridge
    return {r["parent"] + " > " + r["label"] for r in fiji_bridge.rows()
            if r["kind"] == "item"}


def install_bridge_paths(ijpath):
    """Every menu path the **install itself** declares for a row of the bridge's two kinds.

    [#237](https://github.com/aseeber/PyFiji/issues/237)'s finding is that this pane's two
    sharpest assertions were vacuous for these rows, and the mechanism is a chain rather than
    a mistake: `reference_leaves()` reads `command-inventory.tsv`, and PyFiji's side reaches
    the same bytes — `MainWindow` → `fiji_bridge.install` →
    `src/pyfiji/fiji_bridge_rows.tsv`, which `tools/bridge_rows.py` generates **wholly** from
    that inventory and holds byte-identical to it under its own `--check`. So *"every label
    PyFiji shows exists in Fiji's menu bar"* was, for these rows, the inventory agreeing with
    itself. Relabelling one bridge row in the inventory and regenerating the way the repo
    mandates left PyFiji's bar drawing a label no Fiji menu anywhere has, with this pane
    green and exit 0.

    The second opinion is the install, and it was already built and already written down —
    which is the part worth noticing, because the hole was not that the oracle was missing:

      the 52 `command:` rows   `scijava_index.menu_paths` reads
                               `META-INF/json/org.scijava.plugin.Plugin` out of the class-path
                               jars ([#199](https://github.com/aseeber/PyFiji/issues/199))
      the 54 `script:` rows    `bridge_rows.derive` walks `plugins/Scripts`, `plugins/<Dir>`
                               and `{jars,plugins}/*.jar!/scripts/`
                               ([#238](https://github.com/aseeber/PyFiji/issues/238))

    Neither reads a committed file, so neither can be moved by an edit to one, which is the
    whole property. Both were already ratcheted by `tools/bridge_rows.py --check --ijpath`
    against the *table*; nothing had ever asked them about the rows PyFiji **draws**, and
    those are two different subjects for exactly the reason `install` skips a row whose
    parent submenu this install has not got.

    The returned paths are in the inventory's spelling: `scijava_index.DISAMBIGUATED` is the
    three rows where ij1's measured label carries a trailing space the annotation cannot,
    because `Menus.getCommands()` is one `Hashtable` keyed by exact menu text. That table is
    measured and pinned there rather than re-derived here — a general `rstrip` would accept
    a trailing space anywhere, which is the looseness those three rows exist to refuse.
    """
    sys.path.insert(0, str(ROOT / "tools"))
    import bridge_rows
    import scijava_index
    declared = set(bridge_rows.derive(ijpath))
    declared |= set(scijava_index.menu_paths(ijpath).values())
    return {scijava_index.DISAMBIGUATED.get(p, p) for p in declared}


def bridge_closure(ours, commands, bridge, declared):
    """`(rows, labels)` — the bridge rows PyFiji draws or registers that `declared` has not.

    A free function with both references passed in, rather than four lines inside the pane,
    because the defect this closes is *the comparison, not the value*: a planted `declared`
    is how a test says **which** perturbation the pane can now see, and a fault only this
    clause catches is what `docs/agents/testing-instruments.md` asks of a new clause. The
    pane supplies `install_bridge_paths(_IJPATH)`; `tests/test_menus.py` supplies a set with
    one path taken out of it.

    Two halves, because the pane makes two assertions over these rows and the bridge feeds
    both from one table line: `install` adds the `MenuItem` **and** writes
    `menus.get_commands()[label]`, so 106 of the 1077 leaves and the same 106 of the 917
    registrations were closed by the one chain. A path answers *where*, a label answers
    *what the registry will run* — and a bridge row that registered without drawing is
    invisible to the first and not to the second.
    """
    rows = [r for r in ours if r["path"] in bridge and r["path"] not in declared]
    heard = {p.rsplit(" > ", 1)[-1] for p in declared}
    ours_labels = {p.rsplit(" > ", 1)[-1] for p in bridge}
    labels = sorted(l for l in commands if l in ours_labels and l not in heard)
    return rows, labels


def pyfiji_rows():
    """`(leaves, commands)` — the rows every pane but the converse one is over.

    `STRUCTURAL` is the same filter `leaves()` applies to the measurement, so the two sides
    of every count in this file are decided by one tuple. 1069 leaves out of 1278 rows on
    the team's install — the whole of the measurement as of
    [#76](https://github.com/aseeber/PyFiji/issues/76) — and 519 out of 600 with no install
    at all.
    """
    rows, commands = pyfiji_tree()
    return [r for r in rows if r["kind"] not in STRUCTURAL], commands


def pyfiji_tree():
    """Walk PyFiji's QMenuBar the way the JS walks Fiji's MenuBar.

    Constructed, never shown -- measuring.md's rule, since the offscreen QPA has no
    font database and `show()` is not needed for either labels or metrics.

    Memoised, and that is not an optimisation: `prefs.load()` raises
    `PrefsLoadedTooLate` the second time, because by then the modules that read a
    preference at import have been imported. Three panes want these rows, and calling
    twice is exactly the ordering ij1 guarantees at `ImageJ.java:160`.
    """
    global _PYFIJI
    if _PYFIJI is not None:
        return _PYFIJI
    on_path()
    from pyfiji.ij1 import prefs
    # **`--ijpath`, which this tool did not have until #72.** Every PyFiji number this pane
    # prints has been the *bare* tree — ADR 0017's vendored floor — because nothing here
    # ever said where an install is, and for the menu bar that is a fair comparison: the
    # rows an install adds are simply absent. The popup is the one surface where the floor
    # shows something **different** rather than less, so grading it at all needs a run that
    # can see the install's `StartupMacros`. Same flag and same spelling as
    # `tools/bridge_rows.py --check --ijpath`, and applied where `python -m pyfiji` applies
    # it: before `load`, which is where ij1 parses `-ijpath` (`ImageJ.java:741-743`).
    if _IJPATH:
        prefs.set_home_dir(_IJPATH)
    prefs.load()            # before importing anything that reads a pref at import
    from PySide6.QtWidgets import QApplication

    from pyfiji.ij1 import executer
    from pyfiji.ui.main_window import MainWindow

    QApplication.instance() or QApplication(sys.argv[:1])
    win = MainWindow()

    global _POPUP_KIND
    rows, _POPUP_KIND = tree_rows(win)
    _PYFIJI = (rows, executer.COMMANDS)
    return _PYFIJI


#: The methods every `triggered.connect` in `ui/main_window.py` lands in — the sink
#: `_triggering` installs. `_connect_command`'s is conditional and is where
#: [#198](https://github.com/aseeber/PyFiji/issues/198)'s 126 inert rows came from, and the two
#: popups' connect *unconditionally* and so cannot be inert by construction.
#: `tests/test_menus.py` asserts the count, because a destination missing from here would make
#: this oracle silently incomplete: a row wired somewhere else would read as inert, and a false
#: positive is how a ratchet gets turned off.
#:
#: **Two sinks over three sites until [#515](https://github.com/aseeber/PyFiji/issues/515),
#: three over four since**, and the new one is the first that is not a *surface*. `add_item`
#: is the live bar's peer — a row that arrives after `_build_menus` has walked the tree — and
#: it connects **unconditionally**, like the popups and for a sharper reason: ij1 attaches the
#: listener at `Menus.java:1521` and writes the command table at `:1522`, one statement later,
#: so there is nothing to ask `answers` about yet. `_run_added` is `_run` plus the
#: `register_menu_rows()` that closes that gap. **No row of the measured inventory reaches it**
#: — every one of those is drawn by the walk — so this entry widens the oracle without widening
#: what it reads, which is the only shape that can be added here safely.
TRIGGER_SINKS = ("_run", "_run_popup_row", "_run_added")


@contextlib.contextmanager
def _triggering(win):
    """Every `QAction` trigger inside this block lands in a list instead of running a command.

    **The measurement [#198](https://github.com/aseeber/PyFiji/issues/198) is built on**, and
    `docs/agents/measuring.md`'s *trigger the widget rather than reasoning about the wire*:
    `executer.answers(cmd)` and `_connect_command` are two facts on either side of a `QAction`,
    and nothing in this repo compared them until 126 rows were enabled, labelled and silent.
    They are one row's two columns now.

    Patched on the **class** rather than the instance, because `triggered.connect` closed over
    `self` at build time and a per-instance attribute would not be what the bound method
    resolves to. Restored in a `finally`, so a walk that raises does not leave a window whose
    rows do nothing — which would be this ticket's own defect, installed by its instrument.
    """
    cls = type(win)
    fired = []
    saved = {name: getattr(cls, name) for name in TRIGGER_SINKS}
    for name in TRIGGER_SINKS:
        setattr(cls, name, lambda self, *a, _n=name, **k: fired.append(_n))
    try:
        yield fired
    finally:
        for name, method in saved.items():
            setattr(cls, name, method)


def _reaches_a_sink(act, fired):
    """Did triggering this row reach one of `TRIGGER_SINKS`?

    A **checkable** action is put back. `trigger()` on one flips its state and emits `toggled`,
    which for `Autorun Examples` writes `Prefs.autoRunExamples`; setting it back emits again with
    the original value, so the net effect on the preference is nil. The nine `Image ▸ Type`
    rows would otherwise leave this walk's tree ticked differently from the one a user sees.
    """
    was = act.isChecked()
    before = len(fired)
    act.trigger()
    if act.isCheckable():
        act.setChecked(was)
    return len(fired) > before


def tree_rows(win):
    """`(rows, popup_kind)` — every row `win` draws, in document order, **triggered**.

    A thin wrapper so the walk below can be written straight-line while every trigger inside it
    is caught. `_tree_rows` is the walk; this is the sink around it.
    """
    with _triggering(win) as fired:
        return _tree_rows(win, fired)


def _tree_rows(win, fired):
    """`(rows, popup_kind)` — every row `win` draws, in document order.

    Structure included, which is #74's whole change here: a submenu title is a row with
    `kind` `submenu` and a separator is one with `kind` `separator`, exactly as
    `command-inventory.tsv` records them since #65. `pyfiji_rows` filters them back out for
    the leaf counts every other pane is over, and `report_converse` is what wanted them —
    *"the same separators, in the same order"* is a claim about the rows between the leaves.

    **A free function taking the window, rather than part of `pyfiji_rows`' memoised boot.**
    `pyfiji_rows` may run once per process because `prefs.load()` may, so a test that wants
    this walk against a *different* tier — the bare tree, the synthetic fixture — cannot go
    through it. `tests/test_menus.py` builds its own window and calls this, which is what
    keeps one walk rather than two: a second transcription of the ampersand rule and the
    recent-path redaction is a second thing to get wrong.
    """
    from pyfiji.ij1 import executer, imagej

    out = []
    #: The recent paths, kept only to number the redactions and deliberately never printed.
    recent = []

    def row(path, label, kind, act, registered=None, command=None):
        out.append({
            "path": path,
            "label": label,
            "kind": kind,
            # `MenuItem.getActionCommand()`, i.e. what a click *sends* — `None` on a submenu
            # title or a separator, so `classify_row` can key on it without a lookup that
            # only happens to be total.
            "command": command,
            "accel": act.shortcut().toString(),
            # `enabled` is `yes` on all 1278 measured rows, so this is a cheap guard rather
            # than a live comparison — but a greyed-out row is a row a user cannot click,
            # and nothing else here would notice one.
            "enabled": "yes" if act.isEnabled() else "no",
            "registered": registered,
            # **The other side of the `QAction`** — and the whole of
            # [#198](https://github.com/aseeber/PyFiji/issues/198). `registered` is what the
            # *command layer* answers; this is what the *widget* does. They were two facts
            # nothing compared, and 126 rows sat between them: `answers` said yes,
            # `_connect_command` asked `label in COMMANDS` and connected nothing, and every
            # ratchet in this file read only the first. `None` for a separator, which has
            # nothing to trigger.
            "connected": None if act.isSeparator() else _reaches_a_sink(act, fired),
        })

    def kind_of(act):
        """The measurement's own `kind` vocabulary, read off the widget.

        `checkbox:off` is what the JS writes for a `CheckboxMenuItem` whose `getState()` is
        false, and all ten in the tree measure off. Spelling the state into the kind is
        deliberate: it puts *"with the same checkbox state"* inside the per-row comparison
        instead of needing a check of its own.
        """
        if act.isSeparator():
            return "separator"
        if act.menu() is not None:
            return "submenu"
        if act.isCheckable():
            return "checkbox:on" if act.isChecked() else "checkbox:off"
        return "item"

    def walk(menu, prefix):
        for act in menu.actions():
            sub = act.menu()
            # `&&` back to `&`, not `&` to nothing: `ui/main_window.qt_label` doubles the
            # ampersand because Qt reads a single one as a mnemonic marker, so undoing that
            # is what recovers ij1's label. Stripping instead — which this line did until
            # #68 — turned `Memory & Threads...` into `Memory  Threads...` and reported it
            # here as a label no Fiji menu has. The old spelling was harmless while no
            # label had an ampersand and wrong the moment the tree came out of the file.
            #
            # A separator's label is `-`, which is what the measurement writes and what ij1
            # itself uses: `Menus.addItem` reads `"-"` as `addSeparator()` (`:415`), so the
            # two spellings really are one row kind.
            label = "-" if act.isSeparator() else act.text().split("\t")[0].replace("&&", "&")
            if sub is not None:
                # The title first, then its own rows — the JS walk's order, and the one
                # thing `report_converse` cannot recover if it is wrong.
                row(f"{prefix} > {label}", label, "submenu", act)
                walk(sub, f"{prefix} > {label}")
                continue
            if act.isSeparator():
                row(f"{prefix} > -", "-", "separator", act)
                continue
            # **`act.data()`, not the label** — `Help ▸ Examples`' 85 rows send a filename
            # (`Menus.addExample`'s `setActionCommand`, `Menus.java:409`) and `ui/` stores it
            # here. Asking the label would report all 85 as silent, because the label is not
            # what `Executer` ever sees for them.
            command = act.data() or label
            if prefix == "File > Open Recent":
                # **The one place this tool must not print what it sees.** Every row here is
                # the absolute path of a file a teammate opened, and on this desktop those
                # include a company drive with project and colleague names in it. The
                # reference redacts them to `<recent N>` by index, so the comparison is
                # against the *count and position*, which is all this pane can honestly
                # claim about them — and no failure message can leak one.
                label = f"<recent {len(recent) + 1}>"
                recent.append(command)
            row(f"{prefix} > {label}", label, kind_of(act), act, command=command,
                # A checkbox `ImageJ.itemStateChanged` answers itself (`ImageJ.java:346-347`)
                # is not silent and has no command either — one row, `Autorun Examples`, and
                # counting it as silent would ask the ratchet to allow a second row for a
                # reason that has nothing to do with a missing mechanism.
                registered=(executer.answers(command)
                            or imagej.is_item_state_only(command)))

    # `.menubar`, not `menuBar()`: MainWindow is a QWidget with ij1's own layout,
    # not a QMainWindow, because ij1's main window is a toolbar and a status line
    # under a menu bar and nothing else.
    for act in win.menubar.actions():
        sub = act.menu()
        if sub is not None:
            walk(sub, act.text().replace("&&", "&"))

    # **The second surface** (#72). The image canvas's right-click popup is a
    # `java.awt.PopupMenu` hanging off no menu bar, so it is not in
    # `menus.menu_bar().leaves()` and this walk cannot reach it — but the inventory *does*
    # hold its 12 named rows, under the path `<popup>`, and the Destination's 1069 is 1057
    # menu-bar leaves **plus** these. Left out, twelve of the rows this pane grades PyFiji
    # against would be unreachable to it: no label check, no position check, and a silent
    # popup row could never fail the ratchet.
    #
    # Appended to the same list rather than given a pane of its own, so every assertion
    # below covers it by construction. `menu_bar().leaves()` is untouched, which is what
    # keeps `tests/test_menus.py`'s 519 floor and the 1054 + 12 split meaning what they
    # have always meant.
    #
    # **And it is graded only when it is Fiji's own popup**, which is the one asymmetry on
    # this surface and not a loophole. ij1 builds the popup twice: from `IJ_Props.txt` at
    # `ImageJ.java:164` and again from a `StartupMacros` `newMenu` declaration at `:193`,
    # the second replacing the first. Fiji ships such a declaration, so the inventory's 12
    # rows are the *macro* ones — and with no install PyFiji shows ij1's **props** popup,
    # whose ten labels Fiji does not draw anywhere (five of them exist at another path and
    # `Duplicate Image...` at none: ij1 renamed that command and never edited the props
    # file). Grading those against Fiji's would report ij1's own fallback as five misplaced
    # rows and one invention, which is the opposite of true. This is the **only** surface
    # where the bare floor is not a subset of Fiji's tree — the menu bar has no fallback
    # anywhere, so an absent install there only ever means absent rows.
    #
    # **#74 is where that stopped being only a count and became the sequence comparison's
    # problem.** Graded, the props popup contributes three `replace` opcodes and reads as
    # PyFiji putting rows in the wrong order; ungraded it contributes nothing at all. So the
    # kind is returned beside the rows rather than left as a note, and every caller says
    # which popup it compared.
    popup_rows, popup_kind = _popup_rows(win)
    for act in popup_rows:
        command = act.data() or act.text().replace("&&", "&")
        label = "-" if act.isSeparator() else command
        row(f"<popup> > {label}", label,
            "separator" if act.isSeparator() else kind_of(act), act,
            # **Not `executer.answers`.** A popup row does not go through the command
            # table: its listener decides, and a macro-built row reaches
            # `MacroInstaller.actionPerformed` and refuses by naming the interpreter, which
            # is an answer whatever the table says. `menus.MenuItem.listener` is the field,
            # and asking it here is what stops the two paths being conflated — the popup's
            # `Capture Screen ` has no table entry and answers perfectly well, while its
            # `Rename...` has one it never reaches.
            command=None if act.isSeparator() else command,
            registered=None if act.isSeparator() else popup_row_answers(command))

    # **The third surface** (#104). `ImageCanvas.addRoiPopupMenu`'s eight rows, shown
    # instead of the popup above whenever a selection exists and the right click lands
    # inside it. Appended here for the reason the popup's twelve are: left out, eight of
    # the rows this pane grades PyFiji against would be unreachable to it.
    #
    # **No `kind` arm and no allowance.** Unlike the image popup this surface has one
    # builder and no fallback, so it is identical at every ADR 0017 tier and graded
    # always — which is why there is no `roipopup_kind` beside `popup_kind`.
    #
    # **It needs an image, and that is a fact about the surface rather than a cost.**
    # `roiPopupMenu` is an *instance* field on the canvas (`ImageCanvas.java:90`) where
    # `Menus.popup` is a static, so there is no ROI popup in a program with no image
    # window — the walk opens one, unshown, exactly as `tests/test_main_window._canvas`
    # does.
    for act in _roi_popup_rows(win):
        # `act.data()` and not the text: three of the eight send a command their label is
        # not, and this is the only surface in the program where that is true of anything
        # but a `Help ▸ Examples` row. Asking the label would report `Add to Overlay` as a
        # row with no command.
        label = act.text().replace("&&", "&")
        row(f"<roipopup> > {label}", label, kind_of(act), act, command=act.data(),
            # `executer.answers`, plainly: every row here carries `ij` as its listener
            # (`:1822`), so it goes to `Executer` and the command table is what decides —
            # unlike the macro-built popup rows, which answer whatever the table says.
            registered=executer.answers(act.data()))
    return out, popup_kind


def _roi_popup_rows(win):
    """The ROI popup's eight `QAction`s, over a throwaway image window.

    The image is `np.zeros((8, 8))` and never shown; `open_image(..., show=False)` is the
    same door `tests/test_main_window` uses. Its window stays on `win.image_windows`, which
    costs nothing here — this walk is the last thing any caller does with the window.
    """
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus
    win.open_image(ImagePlus("<roipopup>.tif", np.zeros((8, 8), np.uint8)), show=False)
    return list(win.roi_popup(win.image_windows[-1].canvas).actions())


def _popup_rows(win):
    """`(actions, kind)` for the image popup — `kind` being which of ij1's two built it.

    `"macro"` is Fiji's, and the only one the inventory can grade; `"props"` is ij1's
    fallback from `IJ_Props.txt`, which is what a checkout with no install shows; `None` is
    no popup at all, which no `MainWindow` should be in since it installs one. The actions
    come back empty for anything but `"macro"` — see the caller for why.

    **Separators are kept as of #74**, where they were dropped before. The 13 `<popup>` rows
    of `command-inventory.tsv` are 12 items and the separator at index 5, so a walk that
    filtered it out could not compare the popup's shape — only the set of labels in it. The
    leaf counts are unaffected: `pyfiji_rows` filters on `kind`, so a separator was never a
    leaf on either side.
    """
    from pyfiji.ij1 import macro_installer, menus

    popup = menus.popup_menu()
    if popup is None or win.image_popup() is None:
        return [], None
    kind = ("macro" if any(i.listener == macro_installer.LISTENER for i in popup.items)
            else "props")
    if kind != "macro":
        return [], kind
    return list(win.image_popup().actions()), kind


def popup_row_answers(label):
    """Does a click on this popup row produce anything? (#72)

    Two arms, because the popup has two builders. A row `MacroInstaller` built answers with
    a `NeedsMechanism` naming the macro interpreter — always, so its table entry is
    irrelevant. A row `Menus.installPopupMenu` built goes to `Executer` through
    `ImageJ.actionPerformed`, so it is `answers()`' ordinary question.
    """
    from pyfiji.ij1 import executer, macro_installer, menus

    popup = menus.popup_menu()
    item = next((i for i in popup.items if i.label == label), None) if popup else None
    if item is not None and item.listener == macro_installer.LISTENER:
        return True
    return executer.answers(label)


# ------------------------------------------------- the converse, and the partition
#: A row's identity for the sequence comparison: where it is and what shape it is.
#:
#: **`checkbox:off` collapses to `item` here and is compared separately.** Both belong in
#: the assertion — ADR 0017's *"the same checkbox state"* is one of #74's five clauses — but
#: they belong in different halves of it: a checkbox drawn unchecked where Fiji draws it
#: checked is a *state* disagreement about a row both trees have, and folding it into the
#: sequence key would report it as a row deleted and a different row inserted, which is the
#: one thing this comparison exists to distinguish.
def row_key(row):
    kind = row["kind"]
    return row["path"], "item" if kind.startswith("checkbox") else kind


#: `Divergence` is the whole answer, and the four fields are four different faults.
#:
#:   `missing`    a row Fiji has that PyFiji does not build — the plan, ratcheted
#:   `invented`   a row PyFiji has that Fiji does not — a transcription error, always red
#:   `unalignable` a `(fiji rows, our rows)` pair the diff could pair no other way — a
#:                `replace` opcode, so the two runs sit at the same place and differ
#:   `mismatched` a row both trees have, drawn with a different accelerator, checkbox
#:                state or enabled state
Divergence = collections.namedtuple(
    "Divergence", "missing invented unalignable mismatched")


def accel_text(row):
    """Fiji's `MenuShortcut` for this measured row, in Qt's own spelling.

    **Both sides go through `QKeySequence`, which is the point.** The measurement records
    the AWT key code and a shift flag, and its `accel_text` column is Java's rendering —
    `Ctrl+Close Bracket` where Qt writes `Ctrl+]`. Comparing the two strings would need a
    hand-maintained spelling table, and a table like that is wrong in exactly the cases
    nobody thought of. Rebuilding the sequence from the *code* leaves one renderer on both
    sides, and the codes coincide because ij1's come from `convertShortcutToCode`, which
    emits ASCII: `VK_CLOSE_BRACKET` and `Qt::Key_BracketRight` are both 93.

    The `+200` shift encoding is **not** here: `command-inventory.tsv` splits the flag into
    its own `accel_shift` column, and only `Menus.getShortcuts()`' keys carry the offset.
    """
    if not row["accel"]:
        return ""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeySequence

    mods = Qt.KeyboardModifier.ControlModifier
    if row["accel_shift"] == "yes":
        mods |= Qt.KeyboardModifier.ShiftModifier
    return QKeySequence(mods | Qt.Key(int(row["accel"]))).toString()


def compare_trees(ref, ours, drifted=()):
    """`Divergence` — Fiji's row sequence against PyFiji's, row for row and in order.

    **One comparison covers four of #74's five clauses**, which is why it is a sequence diff
    rather than four set comparisons. *"Every row Fiji shows, PyFiji shows"* is the deletions;
    *"in the same order"* and *"with the same separators"* are the absence of insertions and
    replacements, because a reordered row cannot be aligned by `difflib` without one of each;
    and *"nothing PyFiji invents"* is the insertions. The fifth — the accelerator and the
    checkbox state — is per row, and is asked only of rows the diff **paired**, since asking
    it of a row that is missing would report two faults for one.

    **The subsequence property is the strong half and it holds on every checkout.** With no
    install PyFiji shows 600 of the measurement's 1278 rows, and they are 600 rows *in Fiji's
    order with Fiji's separators between them* — 674 deletions, zero insertions, zero
    replacements. That is assertable without a Fiji, which the 7-row ratchet is not.

    `autojunk=False` is load-bearing. `SequenceMatcher`'s heuristic treats any element
    appearing in more than 1% of a sequence longer than 200 as junk to be ignored, and at
    1278 rows the threshold is 13 — low enough for a repeated separator path to be dropped
    from the alignment silently, which would be a comparison that stopped comparing.

    `drifted` is #105's allowance, spelled the same way `pane_pyfiji` spells it: a row the
    **install** gained after the walk arrives here as an insertion, and blaming PyFiji for it
    is the exact fault that ticket was about.
    """
    a, b = [row_key(r) for r in ref], [row_key(r) for r in ours]
    missing, invented, unalignable, mismatched = [], [], [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
            None, a, b, autojunk=False).get_opcodes():
        if tag == "delete":
            missing += ref[i1:i2]
        elif tag == "insert":
            invented += ours[j1:j2]
        elif tag == "replace":
            unalignable.append((ref[i1:i2], ours[j1:j2]))
        else:
            for want, got in zip(ref[i1:i2], ours[j1:j2], strict=False):
                for what, theirs, mine in (
                        ("accelerator", accel_text(want), got["accel"]),
                        ("kind", want["kind"], got["kind"]),
                        ("enabled", want["enabled"], got["enabled"])):
                    if theirs == mine:
                        continue
                    mismatched.append((want["path"], what, theirs, mine))
    return Divergence(missing, [r for r in invented if r["label"] not in drifted],
                      unalignable, mismatched)


def report_converse(report, ours, drifted):
    """#74's own assertions: the other direction, the order, and the per-row attributes.

    Everything above this in `pane_pyfiji` asks *"is what PyFiji shows Fiji's?"*. This asks
    *"is what Fiji shows PyFiji's?"* — which was a note reading *"PyFiji puts 1059 on
    screen"* and is now a ratchet, because the Destination is a claim about **every** row and
    a note cannot go red. **The ratchet is 0 as of #76**, so the two directions are the same
    assertion from here. See `MISSING_ROW_RATCHET`.
    """
    print()
    print("== converse: every row Fiji shows, in Fiji's order ==")
    graded_popup = _POPUP_KIND == "macro"
    ref = reference_rows(popup=graded_popup)
    d = compare_trees(ref, ours, drifted)

    print(f"  {len(ref)} rows measured against PyFiji's {len(ours)}, "
          f"submenu titles and separators included"
          + ("" if graded_popup else "; the image popup is not comparable and is excluded"))

    # **The subsequence property**, and it is the one assertion here that needs no install.
    # A `replace` is reported beside an insertion rather than folded into it, because the two
    # read differently to whoever gets the failure: an insertion is a row PyFiji invented, and
    # a replacement is a row in the wrong place.
    if d.invented or d.unalignable:
        report.fail(f"{len(d.invented)} row(s) PyFiji shows that Fiji does not, and "
                    f"{len(d.unalignable)} run(s) of rows the order cannot be "
                    f"reconciled on")
        table([(r["path"], r["kind"]) for r in d.invented], [60, 12])
        for theirs, mine in d.unalignable:
            report.note(f"Fiji: {[r['path'] for r in theirs]}")
            report.note(f"ours: {[r['path'] for r in mine]}")
    else:
        report.ok("PyFiji's rows are Fiji's rows in Fiji's order, separators included")

    # **A shut gate is not a divergence, and without an install every gate is shut.** The
    # Fiji-side mechanisms in `pyfiji.fiji_hooks` each run only if their own class is in the
    # install, so on a bare checkout PyFiji is ij1 — including where ij1 and Fiji disagree.
    # One of them *edits* a row rather than adding one (`SearchBarHacker` takes
    # `Find Commands...`' `Ctrl+L`), so bare it shows up here rather than among the missing
    # rows. Reported and not asserted, for the reason the ratchet below is `--ijpath`'s: with
    # the install there is nothing to allow for and any mismatch at all fails.
    allowed = () if _IJPATH else GATED_WITHOUT_AN_INSTALL
    gated = [m for m in d.mismatched if m in allowed]
    hard = [m for m in d.mismatched if m not in allowed]
    if hard:
        report.fail(f"{len(hard)} row(s) drawn differently from Fiji's")
        table([(p, what, f"Fiji: {theirs!r}", f"ours: {mine!r}")
               for p, what, theirs, mine in hard], [44, 12, 22, 22])
    else:
        report.ok("every paired row's accelerator, checkbox state and enabled state is "
                  "Fiji's" + (", with nothing allowed for" if _IJPATH else ""))
    for path, _what, theirs, mine in gated:
        report.note(f"DECLINED gated: {path}: Fiji {theirs!r}, ij1 and so a bare PyFiji {mine!r} "
                    f"— the mechanism is in the install; NOT asserted without --ijpath")

    # **The ratchet, and it is `--ijpath`'s to assert.** Without an install the missing rows
    # are the install's whole contribution, so there is nothing to ratchet — and saying that
    # out loud is the point: a check that silently softened when the flag was absent would be
    # soft on every CI run, which is the fault `newer_than_the_measurement` documents one
    # direction over.
    if not _IJPATH:
        report.note()
        report.note(f"DECLINED missing: {len(d.missing)} of Fiji's rows are absent, which is "
                    f"what an install contributes; NOT asserted without --ijpath")
        return

    # **The install can be ahead of the measurement, and this comparison cannot see it** — a
    # row newer than the walk is in neither sequence, so it is neither a deletion nor an
    # insertion. #105's second source is what knows, and the drift it names is spent as an
    # allowance above; said out loud here, because an allowance nobody reports is how a check
    # stops being one. Not the exit status: `tools/install_drift.py --check` is where drift is
    # red, and conflating *"somebody installed a plugin"* with *"PyFiji is wrong"* is the
    # exact fault #105 removed from this pane.
    if drifted:
        report.note()
        report.note(f"and the measurement has expired: the install has {len(drifted)} row(s) "
                    f"the walk that produced this reference never saw, so they are outside "
                    f"the {len(ref)} above entirely. Re-measure, or read them with:")
        report.note(f"    python tools/install_drift.py --ijpath {_IJPATH}")
        table([(row.label, row.source) for row in sorted(drifted.values(),
                                                         key=lambda r: r.label)], [44, 40])
    if len(d.missing) > MISSING_ROW_RATCHET:
        report.fail(f"{len(d.missing)} rows of Fiji's tree are missing against a ratchet of "
                    f"{MISSING_ROW_RATCHET}")
        table([(r["path"],) for r in d.missing], [60])
    elif len(d.missing) < MISSING_ROW_RATCHET:
        report.fail(f"{len(d.missing)} rows missing against a ratchet of "
                    f"{MISSING_ROW_RATCHET} — good news, and the ratchet has to come down "
                    f"with it or it stops being one")
        table([(r["path"],) for r in d.missing], [60])
    else:
        report.ok(f"{len(ref) - len(d.missing)} of Fiji's {len(ref)} rows are on screen; "
                  f"the {len(d.missing)} that are not are #76's, by name")
        table([(r["path"],) for r in d.missing], [60])


#: What a click on a row PyFiji shows reaches, as the six answers that are not a command.
#: The order is the order `classify_row` asks in, and it is `Executer.runCommand`'s: the
#: table first, then the ladder.
#:
#: **ADR 0018 §5 asked for three buckets and the tree has nine**, which is not scope creep
#: but four later tickets. #70 built the ladder, so 140 rows answer with no table entry at
#: all and would otherwise read as silent; the same ticket built the one checkbox
#: `ImageJ.itemStateChanged` answers by itself; #72 built the popup, whose rows answer
#: through `MacroInstaller` rather than through the table; #113 built the repeat slot, which
#: is answered **before** the table and so cannot be a kind of table hit. The ADR's
#: sentence — *"every leaf is built, or refuses through one of the three classes, or is
#: silent"* — is still the shape; what moved is how many ways there are to not be a command.
#:
#: **The tenth is `an unbuilt arm`, and it is not a fourth refusal class** (#141). ADR 0018's
#: three name *classes in `executer`*; this names a row whose class is registered, transcribed
#: and dispatching on the argument, whose own branch raises `NotTranscribed` from inside. Eleven
#: rows, and they were counted under `runs` until #141 measured them.
#:
#: Kept separate from `NotBuilt` rather than folded in, because the two are different work: a
#: `NotBuilt` row needs a class nobody has read, and one of these needs one more branch of a
#: class already here with its tests and its measured cells. Folding them would make the
#: backlog's total right and its *shape* invisible, which is the error being corrected.
UNBUILT_ARM = "an unbuilt arm"

PARTITION = ("runs", "NotBuilt", "NeedsMechanism", "NotIj1", "NoFaithfulForm",
             UNBUILT_ARM, "the repeat slot", "the ladder", "item-state-only",
             "the popup installer's", "silent")

#: The buckets of `PARTITION` that are the map's **backlog** — a row PyFiji shows that does
#: not do its job *and that somebody could still build*. Named here rather than spelled at each
#: of the four sites that want it, because #141's whole finding is that the backlog had a member
#: nothing counted.
#:
#: **`NoFaithfulForm` is in `PARTITION` and deliberately not here**, which is
#: [#151](https://github.com/aseeber/PyFiji/issues/151)'s decision and the first time the two
#: tuples differ by a refusal. #147's precedent is that a refused row changes bucket *inside*
#: the backlog — true of the two refusals that are **waiting** for something. A row nothing
#: will ever build is not a queue item: leaving it here would put a line in `--pane tickets`
#: that no ticket can take, which is the shape #142's unit exists to prevent. So the backlog
#: reads *435 to build* where the partition reads *436 to answer*.
BACKLOG = ("NotBuilt", "NeedsMechanism", "NotIj1", UNBUILT_ARM)


def classify_row(row, commands):
    """Which of `PARTITION` answers a click on this row. One row, exactly one bucket.

    Asked of the row rather than of the label, because a label is not a key: `Sphere` is five
    rows and `Image...` four, and #70's correction was that the survey's own count was wrong
    by 31 for keying on the label. What is asked *of* the row is `command` — `QAction.data()`,
    i.e. `MenuItem.getActionCommand()` — for the same reason `tree_rows` records it.
    """
    from pyfiji.ij1 import executer, imagej

    if row["path"].startswith("<popup> > "):
        # The popup's rows answer through their listener and not the table, so asking the
        # table would file all 12 under whatever entry happens to share the label — and two
        # of them have one they never reach.
        #
        # First, and it stays first even though the repeat test below is `Executer`'s own
        # first act: a `<popup>` row never reaches an `Executer` at all
        # (`MacroInstaller.actionPerformed`), so the repeat branch cannot fire on one.
        return "the popup installer's"
    command = row["command"]
    # **Before the table, because `Executer`'s is** (`:37`, the click constructor, and
    # `executer.is_repeat` is the one predicate all three call sites share). Two rows, and
    # the second is the reason the order is a finding rather than a formality: `Repeat a
    # Recent Command` HAS a table entry — `fiji.util.Recent_Commands`, so it would file
    # under `NotIj1` — and a click never looks at it. #113 measured that in Fiji
    # (`repeat-command-fiji.tsv`, case `E_recent_prefix`), which is also why the entry stays
    # registered: `IJ.run` still reaches it, exactly as in ij1. Dead to the click, not gone.
    if executer.is_repeat(command):
        return "the repeat slot"
    entry = commands.get(command)
    if entry is not None:
        # **Three answers from one entry, not two** (#141). A refusal class names itself; a
        # transcribed class whose *argument's* branch is unbuilt cannot, because the class name
        # is the name of something PyFiji has — which is exactly what made those eleven rows
        # read as running.
        #
        # **`command`, not `row["label"]`, and the mutation pass is why.** The lookup above
        # succeeded on `command`, so `command` *is* the key `register` was given — which is the
        # label a module's `MENU_ROWS` declares, and therefore the key `BUILT_LABELS` uses. The
        # drawn label is a different fact and it is the one that can drift. **The two agree on
        # every row that finds an entry**, measured: 103 of the 527 rows draw a label that is
        # not their action command — the 15 `Open Recent` paths and the 85 `Help ▸ Examples`
        # rungs among them — and not one of the 103 is in the table at all. So this line and its
        # mutant produce identical output today, which `CONTEXT.md`'s thirty-ninth caution says
        # to *name* rather than assert: the reason to write `command` is that it is the right
        # key, not that a test can tell.
        if is_built(entry[0], command):
            return "runs"
        return entry[0].__name__ if entry[0].__name__ in REFUSALS else UNBUILT_ARM
    if imagej.is_item_state_only(command):
        return "item-state-only"
    return "the ladder" if row["registered"] else "silent"


def report_partition(report, ours, commands):
    """ADR 0018 §5's ratchet, tree-wide — `File ▸ Open Samples`' partition generalised.

    The submenu's version has been an assertion since #47 and this is the same claim over
    every leaf: the buckets must **partition** the rows, so a row that stopped being either
    built or refused fails `--check` here rather than becoming a silent menu entry. The
    property the two dictionaries in `ij1/executer.py` exist to hold, asserted at the size
    the Destination is about.

    A partition is not a tautology only because `classify_row` returns exactly one bucket per
    row and `silent` is the fallthrough: the sum being right says every row reached a branch,
    and `SILENT_ROW_RATCHET` above says how many reached the last one.
    """
    print()
    print("== partition: what a click reaches, over every row PyFiji shows ==")
    counted = collections.Counter(classify_row(r, commands) for r in ours)
    table([(n, counted.get(n, 0)) for n in PARTITION], [24, 6])
    if sum(counted.values()) == len(ours) and set(counted) <= set(PARTITION):
        report.ok(f"the {len(PARTITION)} outcomes partition all {len(ours)} rows: every one "
                  f"runs, refuses by name, repeats, takes a rung of Executer's ladder, or "
                  f"is counted silent above")
    else:
        report.fail(f"{sorted(set(counted) - set(PARTITION))} is outside the partition, or "
                    f"{sum(counted.values())} classifications for {len(ours)} rows")


def report_ruled_rows(report, ours, commands):
    """`executer.NO_FAITHFUL_FORM` and the rows that classify as `NoFaithfulForm` are the
    **same set** — the one ratchet the fourth refusal class needs.

    The other three refusals need no such assertion because no author decides their
    membership: `report_partition` counting every row is enough, since a row can only reach
    `NotIj1` by having a non-`ij.` entry and `NeedsMechanism` by being in a gap table something
    else already ratchets. `NoFaithfulForm` is different in kind — ADR 0018 §2's naming rule
    bends for it precisely because nothing PyFiji can check at run time decides who is in it —
    so the set is a dictionary somebody typed, and a dictionary somebody typed needs a guard in
    **both** directions:

    * a row classified and not in the table is a row that acquired a *never* promise from code
      rather than from an author, which is the failure the authored table exists to prevent;
    * an entry that classifies no row is a ruling about nothing — ADR 0014's fifteenth caution,
      and the direction that rots on its own when a label changes upstream.

    Printed as well as asserted, because a permanently out-of-scope row is the one class of row
    that never appears in `--pane backlog` or `--pane tickets` again: this is the only place a
    reader meets it.
    """
    print()
    print("== ruled: rows no faithful form of exists, and why ==")
    from pyfiji.ij1 import executer

    table = executer.NO_FAITHFUL_FORM
    classified = {r["label"] for r in ours
                  if classify_row(r, commands) == "NoFaithfulForm"}
    for label in sorted(classified | set(table)):
        print(f"        {label:<32} {table.get(label, '(no ruling)')}")
    ruled_by_code = sorted(classified - set(table))
    if ruled_by_code:
        report.fail(f"{ruled_by_code} reaches NoFaithfulForm with no ruling in "
                    f"executer.NO_FAITHFUL_FORM, so a row is permanently out of scope and "
                    f"nobody wrote it down")
    else:
        report.ok(f"every one of the {len(classified)} ruled rows names its ruling, and "
                  f"nothing reaches the class without one")
    about_nothing = sorted(set(table) - classified)
    if about_nothing:
        report.fail(f"{about_nothing} has a ruling in executer.NO_FAITHFUL_FORM and no row "
                    f"classifies as NoFaithfulForm, so the ruling is about nothing")


def inert_rows(ours):
    """Rows whose command answers and whose trigger reaches nothing — the whole of #198.

    `silent` in `pane_pyfiji` is a claim about the **command layer**: `executer.answers` said
    no. This is a claim about the **widget**: the command layer said yes and triggering the row
    reached none of `TRIGGER_SINKS`. The two live on either side of a `QAction` and nothing
    here compared them, so **126** rows were enabled, labelled and inert while this pane
    reported zero silent rows and was right to.

    **`imagej.is_item_state_only` is the one exemption and it is a different *event* rather
    than a hole.** `Autorun Examples` is a `CheckboxMenuItem`, so ij1 answers it in
    `ImageJ.itemStateChanged`'s first arm and never in `actionPerformed`; `ui/main_window`
    wires it through `toggled`, which is not the signal this walk triggers. `tree_rows` already
    folds the same name into `registered`, so the two readings of that row cannot drift apart.

    Its own function so a test can drive it over synthetic rows — the `findings()` seam
    `docs/agents/testing-instruments.md` prescribes, and here it earns its keep twice, because
    `report_inert` below has a defect of its own that only a test over a *recent* row can see.
    """
    from pyfiji.ij1 import imagej

    return [r for r in ours
            if r["registered"] and r["connected"] is False
            and not imagej.is_item_state_only(r["command"] or r["label"])]


#: The `PARTITION` buckets `classify_row` reaches **before** it consults the command table. A
#: row in one of them may carry a label whose factory is built and still not run it: the popup's
#: rows answer through `MacroInstaller`'s listener and never reach an `Executer` at all, and the
#: repeat row is decided by `executer.is_repeat` at the click constructor.
#:
#: Named by [#286](https://github.com/aseeber/PyFiji/issues/286), because it is exactly the width
#: of the gap between the two units that ticket found confused — and the width is **not zero**.
#: Two of Fiji's twelve `<popup>` labels are registered here *and* built, `Rename...` and
#: `Duplicate...`, so a projection of built labels onto rows that forgot this tuple would read
#: those two as running when a click files them under the popup installer. Measured against
#: `command-inventory.tsv`'s `<popup>` leaves — and a checkout with no install draws ij1's props
#: fallback and none of the twelve, so such a projection is right by accident here and wrong by
#: two on the team's machine.
PRE_TABLE = ("the popup installer's", "the repeat slot")

#: Registered labels no row this bar draws carries, **less** the ones ij1 puts in its own command
#: table with no row anywhere. Those are derived rather than counted here —
#: `command-inventory-orphans.tsv` is the measurement of exactly that, and `headline_findings`
#: asserts the two halves against it.
#:
#: Six today, every one a `File ▸ Open Samples` row a Fiji install contributes: `URLOpener`
#: registered them all when #60 transcribed the whole submenu, and `ij1/menus.py` draws none of
#: them. Until #286 they were counted as running on a bar they are not on.
#:
#: **A literal, checked in both directions**, for `SILENT_ROW_RATCHET`'s reason: a ninth is a
#: command registered for a row nobody can click, and a fall means a ticket drew one of the six
#: and has to come here and say so.
#:
#: **The install is the direction that is not measured.** None of the six is in
#: `fiji_bridge_rows.tsv` (its 106 paths hold five other `File ▸ Open Samples` rows and none of
#: these) and `ij1/menus.py` is static, so an install should neither draw one nor add a seventh.
#: That is a reading of two committed files and not a run with `--ijpath`, so a red here under an
#: install is a finding rather than a mystery.
REGISTERED_UNSHOWN = 6


def registered_rows(ours, commands):
    """The rows this bar draws whose command has a **command-table entry** — a row count.

    **Not `row["registered"]`**, and the collision is worth naming because the two are one word
    in this file: that key is `executer.answers`, which is the table *or* one of
    `Executer.runCommand`'s four `else` rungs, and it is true of all 527 rows on this tree. This
    is the narrower question — did `register()` see this label — and it is the one the headline's
    *"registers N of them"* has always meant. The two differ by 102 rows today.

    Keyed on `command` and not on `label` for `classify_row`'s reason: the lookup that decides
    what a click reaches is `commands.get(row["command"])`, so a count of what is registered has
    to ask the question a click asks.
    """
    return [r for r in ours if r["command"] in commands]


def running_rows(ours, commands):
    """The rows a click **runs** — `PARTITION`'s `runs` bucket, as rows.

    The headline above `report_partition` and the partition itself are one derivation on purpose
    ([#286](https://github.com/aseeber/PyFiji/issues/286)). They were two, and the two disagreed
    in print: the headline counted **built labels** and the partition counted rows, five apart in
    one invocation, for as long as `is_built` has had a per-label answer.

    So an equality assertion between the two *derivations* would now be one that cannot fail,
    which is #237's complaint about `report_backlog`'s old partition claim. What `headline_findings`
    grades instead is the **printed numeral** against this function — the only side of the defect
    that was ever free to be wrong, and the side that was.
    """
    return [r for r in ours if classify_row(r, commands) == "runs"]


def unshown_registrations(ours, commands):
    """Labels `register()` holds that no row this bar draws carries. A click can reach none of
    them, and until #286 all eight were folded into a figure offered as a count of shown leaves.

    Asked of `command` rather than of `label` for `registered_rows`' reason, and the two agree on
    this tree: the 103 rows whose drawn label is not their action command are in the table under
    neither spelling.
    """
    reached = {r["command"] for r in ours}
    return sorted(l for l in commands if l not in reached)


def headline(ours, commands, ref_paths):
    """The figures `--pane pyfiji`'s headline prints, as a dict a test can corrupt one at a time.

    **Every one but the last is a ROW count over the rows this bar draws**, which is the whole of
    [#286](https://github.com/aseeber/PyFiji/issues/286): the sentence's subject is *"Fiji's 1077
    leaves"* and two of its three numbers were counts of registered labels. A reader has no reason
    to expect the unit to change mid-clause.

    **Only one of the two was visibly wrong, and the other is the more instructive.** `runs` said
    76 where the partition said 71. `registers` said 425, which is `len(commands)` — and the rows
    the drawn registrations sit on are *also* 425, so that figure printed the right numeral for
    the wrong reason and no reading of the pane could have caught it. #286's body predicted 417
    there, which is the count of registered labels that are drawn; it is a third unit again, and
    the reason the sentence now says which one it means.

    `unshown` cannot be a row count and is the reason the dict has a fourth entry rather than a
    correction folded into the second: a registration no row carries has no row to count, so it
    is a label count, printed on its own line and said there to be one.

    Returned rather than printed so `headline_findings` can be handed a corrupted copy — the
    `fiji_locks` shape `docs/agents/testing-instruments.md` prescribes, and the only way a clause
    over a *printed figure* can be told from its own deletion.
    """
    return {
        "shown": len({r["path"] for r in ours} & ref_paths),
        "registered": len(registered_rows(ours, commands)),
        "runs": len(running_rows(ours, commands)),
        "unshown": len(unshown_registrations(ours, commands)),
    }


def headline_findings(figures, ours, commands, orphans, unshown_ratchet=REGISTERED_UNSHOWN):
    """What is wrong with the headline's figures — one tagged string per clause, `findings()`-style.

    Five clauses, and each one's right-hand side is derived by a route the figure did not take,
    which is what keeps them from being tautologies:

    * `runs:` compares the **printed** numeral to the rows `classify_row` files under `runs`. It
      is the clause [#286](https://github.com/aseeber/PyFiji/issues/286) asks for by name, and it
      fires the moment somebody puts a label count back in a sentence about rows.
    * `registered:` does the same for the second figure, against the rows the *shown* labels
      carry. **The two units coincide at 425 on this tree and the clause cannot tell them apart
      today** — 425 registered labels, and 417 of them drawn on 425 rows — which is why it is
      written over the counts of a projection rather than over `len(commands)`: it separates the
      moment one shown label gains a third path or one unshown label is drawn.
    * `unshown:` grades the fourth figure, which is the one that *cannot* be a row count and so is
      the one a reader is likeliest to take for one.
    * `orphans:` holds the ij1 half of the unshown registrations to `command-inventory-orphans.tsv`
      — derived, so no literal counts the two.
    * `ahead:` ratchets the other half, in both directions.

    **A sixth was written, and the mutation pass killed it.** `projection:` compared the built
    labels projected onto the paths that carry them, less `PRE_TABLE`, against the running rows —
    the unit claim this whole ticket is about, and the most persuasive-looking clause of the six.
    It is a **theorem of `classify_row`**, not a reading: that function returns `runs` exactly
    when `commands.get(row["command"])` is built and no earlier branch fired, so the two sets are
    equal by construction and no plant can separate them. `build/mutate286.py` reported it as the
    one survivor of seven while the other six were killed by a test each. What guards the join
    instead is `PRE_TABLE`'s own membership — an authored tuple, so it is read off `classify_row`'s
    source in `tests/test_menus.py` rather than trusted, which is `report_ruled_rows`' argument for
    `NO_FAITHFUL_FORM` one function over.

    **Not named `findings()`, and that is deliberate.** `tools/check_clauses.py` pairs a seam with
    `tests/test_<tool>.py`; this tool has none, sits in that tool's `NO_TEST_FIRST` residue, and a
    `findings()` here would claim the whole of a nine-pane, 3600-line survey while covering one
    paragraph of it. These five are graded by `tests/test_menus.py`, which is already this file's
    test module in everything but the filename.
    """
    out = []
    carried = {}
    for row in ours:
        carried.setdefault(row["command"], []).append(row)

    unshown = set(unshown_registrations(ours, commands))
    running = {r["path"] for r in running_rows(ours, commands)}
    if figures["runs"] != len(running):
        out.append(f"runs: the headline prints {figures['runs']} and the partition files "
                   f"{len(running)} rows under `runs` in the same invocation")

    drawn = [l for l in commands if l not in unshown]
    carried_by_drawn = sum(len(carried.get(l, ())) for l in drawn)
    if figures["registered"] != carried_by_drawn:
        out.append(f"registered: the headline prints {figures['registered']} and the "
                   f"{len(drawn)} drawn registrations sit on {carried_by_drawn} rows")

    if figures["unshown"] != len(unshown):
        out.append(f"unshown: the headline prints {figures['unshown']} registrations no row "
                   f"carries and there are {len(unshown)}")

    ij1_own = sorted(unshown & set(orphans))
    if ij1_own != sorted(orphans):
        out.append(f"orphans: command-inventory-orphans.tsv names {sorted(orphans)} and the "
                   f"registrations no row carries account for {ij1_own}")

    ahead = sorted(unshown - set(orphans))
    if len(ahead) > unshown_ratchet:
        out.append(f"ahead: {len(ahead)} registrations for a row this bar draws nowhere against "
                   f"a ratchet of {unshown_ratchet} — a command nobody can click")
    elif len(ahead) < unshown_ratchet:
        out.append(f"ahead: {len(ahead)} registrations for a row this bar draws nowhere against "
                   f"a ratchet of {unshown_ratchet} — good news, and the ratchet has to come "
                   f"down with it or it stops being one")
    return out


def report_headline(report, figures, ours, commands, ref):
    """The three-number sentence, its fourth line, and the assertion the three never had.

    **`report.note` is what this used to be, all of it** — printed and graded by nothing, which
    is why two of its numbers were wrong for the whole of #70's life and four green ratchets did
    not see it. `--pane pyfiji`'s other assertions ask whether PyFiji invents a label or misplaces
    a row; nothing asked whether the pane's own headline agreed with the pane's own partition.

    The sentence says the unit out loud now. That is not decoration: the figure below it *cannot*
    be a row count, so a reader meets one label count and one sentence saying which it is, rather
    than four numbers in two units and no notice.
    """
    unshown = unshown_registrations(ours, commands)
    orphans = {r["label"] for r in read_tsv("command-inventory-orphans.tsv")}
    ij1_own = sorted(set(unshown) & orphans)

    drawn_labels = len(commands) - len(unshown)
    report.note()
    report.note(f"of Fiji's {len(ref)} leaves, PyFiji puts {figures['shown']} on screen,")
    report.note(f"registers {figures['registered']} of them, and runs {figures['runs']}.")
    report.note("all three count rows this bar draws. None of them counts a registered label,")
    report.note(f"and the second is the one to read twice: {drawn_labels} of the "
                f"{len(commands)} registered labels")
    report.note(f"are drawn, on {figures['registered']} rows — so `len(commands)` is "
                f"{len(commands)} too, for a different")
    report.note("reason. Two numerals that agree by arithmetic accident, which is the same "
                "trap as")
    report.note("`--pane backlog`'s group count and the partition's running rows below.")
    report.note()
    report.note(f"{figures['unshown']} further labels are registered at no row at all: "
                f"{len(ij1_own)} ij1 keeps in its own")
    report.note(f"table with no row anywhere ({', '.join(ij1_own)}), and "
                f"{figures['unshown'] - len(ij1_own)} are `File > Open Samples`")
    report.note("rows an install contributes and this bar does not draw. A click reaches "
                "none of them.")

    bad = headline_findings(figures, ours, commands, orphans)
    if bad:
        for line in bad:
            report.fail(line)
    else:
        built = len([l for l, (f, _a) in commands.items() if is_built(f, l)])
        report.ok(f"every figure in the headline is the row count it is offered as: "
                  f"{figures['runs']} running rows off {built} built labels, and the same "
                  f"{figures['runs']} the partition prints below")


def report_inert(report, ours):
    """The wiring invariant, reported. **No literal, and that is the opposite call from
    `SILENT_ROW_RATCHET`'s.**

    That one is a *plan* with a number that comes down as rows are built, so a ticket adding a
    silent row has to come to it and say so. This one is an **invariant**: a row whose command
    answers must be connected, at every ADR 0017 tier and on every day, and there is no ticket
    that could legitimately add one. A budget would only be somewhere for the next recurrence to
    hide — and this is the third recurrence of one predicate living in two homes
    ([#141](https://github.com/aseeber/PyFiji/issues/141),
    [#168](https://github.com/aseeber/PyFiji/issues/168), and
    [#198](https://github.com/aseeber/PyFiji/issues/198)).

    **The table prints `path` and nothing else, and this clause got that wrong once.** A row's
    `command` is what a click *sends*, and for the fifteen `File ▸ Open Recent` rows that is
    the absolute path of a file a teammate opened — which is why `_tree_rows` redacts the
    *label* to `<recent N>`, and why the redaction has to survive into every **failure message**
    and not only into the census. Printing `command` here put six real paths on this console the
    first time the clause fired, on the very run that was proving the clause works.
    `tools/redaction_sweep.py` could never have caught it: its surface is `git ls-files`, and a
    leak that exists only in a failure message is committed nowhere.
    """
    inert = inert_rows(ours)
    if inert:
        report.fail(f"{len(inert)} row(s) answer at the command layer and do nothing when "
                    f"clicked — enabled, labelled and inert, which #15 called worse than a "
                    f"row that is not there")
        table([(r["path"],) for r in inert[:20]], [70])
        if len(inert) > 20:
            report.note(f"... and {len(inert) - 20} more")
    else:
        report.ok(f"every one of the {len([r for r in ours if r['registered']])} rows whose "
                  f"command answers is wired: triggering it reaches "
                  f"{' or '.join(TRIGGER_SINKS)}")


def pane_pyfiji(report):
    print("\n== pyfiji: our menu bar against Fiji's ==")
    ours, commands = pyfiji_rows()
    # **`reference_leaves`, not `leaves`** — all three surfaces, because `ours` is all three
    # and a comparison whose two sides cover different surfaces reports the difference as
    # PyFiji's fault. See `reference_leaves`.
    ref = reference_leaves()
    ref_paths = {r["path"] for r in ref}
    ref_labels = {r["label"] for r in ref}
    fiji_at = paths_by_label(ref)

    print(f"  PyFiji shows {len(ours)} leaves; Fiji shows {len(ref)}")

    # A path PyFiji shows that Fiji does not: either the label or the position is
    # wrong, and `ij1/menus.py` is hand-written, so this is the assertion that
    # matters. Split it, because a right label in the wrong menu is a different bug.
    bad_path = [r for r in ours if r["path"] not in ref_paths]
    holes = [r for r in bad_path if r["label"] == PLACEHOLDER]
    bad_path = [r for r in bad_path if r["label"] != PLACEHOLDER]
    invented = [r for r in bad_path if r["label"] not in ref_labels]
    misplaced = [r for r in bad_path if r["label"] in ref_labels]

    # A label the *install* adds and the measurement never saw is the reference being stale,
    # not PyFiji inventing anything — the opposite fault, and #105 is the ticket where it
    # arrived here wearing this check's words. Split before either verdict is printed, and
    # print the stale rows anyway: an unreported allowance is how a check stops being one.
    drifted = newer_than_the_measurement()
    newer = [r for r in invented if r["label"] in drifted]
    invented = [r for r in invented if r["label"] not in drifted]

    if invented:
        report.fail(f"{len(invented)} row(s) PyFiji shows with a label no Fiji menu has")
        table([(r["path"],) for r in invented], [60])
    else:
        report.ok("every label PyFiji shows exists in Fiji's menu bar")

    if newer:
        report.note()
        report.note(f"{len(newer)} of those are rows the install has and the committed "
                    f"measurement has not —")
        report.note(f"not PyFiji's doing. `python tools/install_drift.py --ijpath "
                    f"{_IJPATH}` names them:")
        table([(r["path"], drifted[r["label"]].source) for r in newer], [44, 40])

    if misplaced:
        report.fail(f"{len(misplaced)} row(s) whose label Fiji has at a different path")
        table([(r["path"], "Fiji: " + " | ".join(fiji_at[r["label"]]))
               for r in misplaced], [44, 50])
    else:
        report.ok("every row PyFiji shows sits where Fiji shows it")

    # **Both assertions above are vacuous for the bridge's rows, and were for eleven
    # tickets** ([#237](https://github.com/aseeber/PyFiji/issues/237)). `ref_paths` and
    # `ref_labels` come from `command-inventory.tsv`; those rows reach PyFiji's bar out of
    # `fiji_bridge_rows.tsv`, which is generated from that same inventory. Two sides, one
    # file — `CONTEXT.md`'s hundred-and-fourteenth caution, in a live ratchet rather than in
    # a test. `install_bridge_paths` is the second opinion and it needs the install; without
    # one there is none to be had, and the shape #228 settled for that is a decline and not
    # a soft pass.
    bridge = bridge_leaf_paths()
    drawn = [r for r in ours if r["path"] in bridge]
    if not _IJPATH:
        report.note()
        report.note(f"DECLINED bridge: the {len(bridge)} rows `fiji_bridge_rows.tsv` "
                    f"installs ({len(drawn)} of them on this bar) reach it from a table "
                    f"generated out of the reference they were just compared against; "
                    f"NOT asserted without --ijpath")
    else:
        declared = install_bridge_paths(_IJPATH)
        closed_rows, closed_labels = bridge_closure(ours, commands, bridge, declared)
        if closed_rows or closed_labels:
            report.fail(f"{len(closed_rows)} bridge row(s) and {len(closed_labels)} bridge "
                        f"registration(s) the install itself does not declare")
            table([(r["path"], "drawn, and no script or index entry names it")
                   for r in closed_rows], [60, 46])
            table([(l, "registered, and no script or index entry names it")
                   for l in closed_labels], [60, 46])
        else:
            report.ok(f"every one of the {len(drawn)} rows the bridge installs is at a path "
                      f"the install's own scripts or annotation index declares, and so is "
                      f"every label it registers")

    # **Fiji's own command table holds two labels its menu does not**, and PyFiji
    # transcribes both since #68: `Menus.java:275-277` puts `Lena (68K)` and
    # `Bridge (174K)` in `pluginsTable` with no row — sample images ij1 removed from the
    # menu and left callable from a macro. `command-inventory-orphans.tsv` is the
    # measurement of exactly that, every label in `Menus.getCommands()` with no
    # `MenuItem`, so the test is against menu labels **plus** orphans. Widening it is not
    # a loosening: the orphan file is two rows and reading it is what says which two.
    known = ref_labels | {r["label"] for r in read_tsv("command-inventory-orphans.tsv")}
    unknown = sorted(l for l in commands if l not in known)
    stale = [l for l in unknown if l in drifted]
    unknown = [l for l in unknown if l not in drifted]
    if unknown:
        report.fail(f"{len(unknown)} registered command(s) with a label Fiji does not have")
        table([(l,) for l in unknown], [50])
    else:
        report.ok(f"all {len(commands)} registered commands name a label Fiji has")
    if stale:
        report.note()
        report.note(f"{len(stale)} of PyFiji's registrations name a row the install has "
                    f"and the measurement has not:")
        table([(l, drifted[l].source) for l in stale], [44, 40])

    # **A ratchet at zero, as of #68.** The placeholder was `menus.submenu_items`' answer
    # for a submenu no table described, and there is no such answer any longer: every
    # submenu `add_menu_bar` creates it also fills, and a submenu with no props family is
    # never attached (`addSubMenu`'s `if (count==1) menu.add(submenu)`). So this stops being
    # a count to watch shrink and becomes an assertion — a placeholder reappearing means
    # something has gone back to standing in for rows instead of reading them.
    if holes:
        report.fail(f"{len(holes)} `{PLACEHOLDER}` row(s) — the tree is built, so a "
                    f"placeholder means a table has come back")
        table([(r["path"],) for r in holes], [60])
    else:
        report.ok(f"no `{PLACEHOLDER}` row anywhere: every submenu is built, not stood in for")

    # **Paths, not labels** — corrected by #70, which is the first ticket where a label
    # appears more than once in the tree: `Sphere` is five `Help ▸ Examples` rows and
    # `Example Plot` three, so a set of labels undercounted the tree by 31. `paths_and_labels`
    # in `tests/test_menus.py` has always keyed on the path for the same reason.
    #
    # **The comment described one statement and was three lines below the other**
    # ([#286](https://github.com/aseeber/PyFiji/issues/286)). #70 fixed `shown` here and left
    # `built = [l for l, (f, _a) in commands.items() if is_built(f, l)]` on the line *above* it —
    # a count of registered labels, printed in a sentence whose subject is Fiji's leaves, five
    # apart from the partition's own `runs` in the same invocation. `headline()` keys all three
    # figures the way this line does, so the comment now describes every statement it sits among.
    # 27 labels are drawn at more than one path today, covering 63 rows, which is why the two
    # units cannot be assumed to agree.
    silent = [r for r in ours if not r["registered"]]
    report_headline(report, headline(ours, commands, ref_paths), ours, commands, ref)
    report.note(f"{len(silent)} rows PyFiji shows answer a click with nothing at all.")
    # **Which popup was graded, always said out loud** (#72). The inventory's 12 `<popup>`
    # rows are Fiji's macro-built ones, and a checkout with no install shows ij1's
    # props-built fallback instead — see `pyfiji_rows`. A pane that silently graded one and
    # not the other would read as *"the popup agrees"* on a run where it was never looked
    # at, which is `measuring.md`'s filter-becoming-a-silence in the shape of a report.
    popup_shown = len([r for r in ours if r["path"].startswith("<popup> > ")])
    if _POPUP_KIND == "macro":
        report.note(f"the image popup is the macro file's and is graded above: "
                    f"{popup_shown} rows.")
    elif _POPUP_KIND == "props":
        report.note("the image popup is ij1's props-built fallback (no install supplied a "
                    "`newMenu` declaration), so Fiji's 12 `<popup>` rows are absent and "
                    "NOT graded.")
    else:
        report.note("no image popup is installed at all — `install_popup_menu` never ran.")

    # **The second ratchet, and the one #67 asked for.** A row that is labelled, enabled and
    # silent is the failure mode #39 found `Edit ▸ Undo` in and #15 called worse than a row
    # that is not there, so the count may fall and may not rise. 155 before #68, **1** after
    # it — because the refusal loop began walking the whole command table rather than four
    # named submenus — and **0** after #113, which built the repeat slot the last row waits
    # on. That is the whole of the map's Destination now met: no `(contents)` row, no missing
    # row, no silent row.
    #
    # **#70 added 137 rows with no command-table entry and the count did not move**, which is
    # the strongest thing this ratchet has done: the question `registered` asks changed from
    # *"is the label in `COMMANDS`?"* to `executer.answers`, i.e. the table **or** one of
    # `Executer.runCommand`'s four `else` rungs. Asking the old question here would have
    # reported 98 silent rows for rows that answer perfectly well — which is what it did, once,
    # before the tool caught up with the ladder.
    #
    # A literal, deliberately. Reading it off `len()` would make the assertion a tautology,
    # and the whole point is that a ticket which adds a silent row has to come here and say
    # so — which is also the moment to ask whether it should have refused by name instead.
    if len(silent) > SILENT_ROW_RATCHET:
        report.fail(f"{len(silent)} silent rows against a ratchet of "
                    f"{SILENT_ROW_RATCHET} — a row that is labelled, enabled and silent "
                    f"is worse than one that is not there")
        table([(r["path"],) for r in silent], [60])
    elif len(silent) < SILENT_ROW_RATCHET:
        report.fail(f"{len(silent)} silent rows against a ratchet of "
                    f"{SILENT_ROW_RATCHET} — good news, and the ratchet has to come down "
                    f"with it or it stops being one")

    report_inert(report, ours)

    # **The other direction and the partition** — #74's two, and both are over the *whole*
    # walk rather than over the leaves, which is why they take `pyfiji_tree()` and not `ours`.
    # Separate functions rather than more of this one: a pane that both compares two trees and
    # tallies six answers to a click is a pane whose failure does not say which it was.
    all_rows, _commands = pyfiji_tree()
    report_converse(report, all_rows, drifted)
    report_partition(report, ours, commands)
    # **After the partition and not inside it**, for the reason the comment above gives: the
    # partition says every row reached a branch, and this says the one branch nobody can derive
    # holds exactly the rows an author put in it. Two failures in one pane could not be told
    # apart, and the second is the only guard on a permanent scope ruling.
    report_ruled_rows(report, ours, commands)

    # `File ▸ Open Samples` counted on its own, because #45 is the one milestone whose
    # scope is a whole submenu and the global `runs 30` cannot show whether it is finished.
    # An **assertion**, not a note: the three outcomes must partition the submenu, so a row
    # that stopped being either built or refused would fail `--check` here rather than
    # becoming a silent menu entry. That is the property the two dictionaries in
    # `ij1/executer.py` exist to hold, and nothing else checks it without importing pytest.
    print()
    print("== open samples: the one submenu whose scope is a milestone ==")
    sample_rows = [r for r in ours if r["path"].startswith("File > Open Samples > ")
                   and r["label"] != PLACEHOLDER and r["label"] != "-"]
    # **On the path, since #286.** These two read `r["label"] in built` against the list of built
    # *labels* the headline above used to count, so they carried the same unit confusion at a
    # scale too small to show it: all 31 rows of this submenu run, no label here is drawn twice,
    # and both spellings give 31/0/0. Keyed on the path they are the same claim as the partition's,
    # and a sample row that ever reached `PRE_TABLE` would stop counting as open rather than
    # silently staying open on the strength of a label somewhere else.
    running = {r["path"] for r in running_rows(ours, commands)}
    opens = [r for r in sample_rows if r["path"] in running]
    refuses = [r for r in sample_rows
               if r["registered"] and r["path"] not in running]
    quiet = [r for r in sample_rows if not r["registered"]]
    print(f"  {len(sample_rows)} rows: {len(opens)} run, {len(refuses)} refuse by name, "
          f"{len(quiet)} answer with nothing")
    if len(opens) + len(refuses) + len(quiet) != len(sample_rows):
        report.fail("the three outcomes do not partition `File ▸ Open Samples`")
    else:
        report.ok(f"every one of the {len(sample_rows)} rows answers a click, or is one of "
                  f"the {len(quiet)} macro rows ij1 answers with a script path")


# ------------------------------------------------------------------ the backlog pane
#: The tier of a row whose label the effect reference has no line for at all, and of one it
#: has a line for with an empty `tier` column. Two different facts, so two different strings:
#: the first is a row the sweep never drove, the second one it drove and could not tier
#: (`command-effects.tsv`'s `outcome` says which). Spelled here because they are group keys
#: like any other and a ticket writing itself against `(not measured)` needs to see it named
#: rather than find a blank in column two.
NO_REFERENCE_ROW = "(no reference row)"
NOT_MEASURED = "(not measured)"

#: ADR 0014's two measured tiers, spelled once. `invariant` has no constant because nothing
#: below branches on it — every gate here asks *"does this row owe a purpose-built
#: reference?"*, which is the specimen-dependent side. #142's `ticket_rule` is the caller that
#: made the literal worth naming, since a typo there would silently drop the clause that
#: sizes the queue rather than raising.
SPECIMEN_DEPENDENT = "specimen-dependent"

#: Every value the `tier` half of a backlog group key may hold: ADR 0014's two measured tiers
#: and the two absences above. The *closed* half of the key — the submenu half is whatever
#: PyFiji's tree spells, which is what the pane above grades, and there is no vocabulary to
#: hold it to.
#:
#: **Named by [#237](https://github.com/aseeber/PyFiji/issues/237), to replace an assertion
#: that could not fail.** `report_backlog` used to assert that the groups partition the
#: backlog, which is an identity of `backlog_groups`' loop and not a reading of anything:
#: rewriting every `tier` in `command-effects.tsv` to a value this tool has never seen leaves
#: the partition bit-for-bit the same size. This is what that perturbation moves — the group
#: keys stop being spellable — so it is the claim the old one only looked like.
#: `TIER_SHORT` is checked against it rather than repeating it.
TIERS = ("invariant", SPECIMEN_DEPENDENT, NOT_MEASURED, NO_REFERENCE_ROW)

#: The inventory column values a backlog row falls back to when `command-inventory.tsv` has no
#: leaf at the row's path. **Nothing on this tree reaches it**, and that is the state
#: [#165](https://github.com/aseeber/PyFiji/issues/165) left it in: the eight `<roipopup>` rows
#: were the case while the join was on the label, and they resolve through `popup_at_path()`
#: now. What is left for it to catch is a row PyFiji draws at a path Fiji has no leaf for —
#: which `report_pyfiji`'s *"every row PyFiji shows sits where Fiji shows it"* denies one pane
#: up, so this is the belt to that pane's braces and a blank would read as *"asked and got
#: nothing"* rather than as *"no such row"*.
NO_INVENTORY = "(not in the inventory)"


def backlog_rows(ours, commands):
    """Every row PyFiji shows that does not do its job, one dict each, with its group key.

    **The query ADR 0014:147 promised and nothing had** — *"a query against the reference
    rather than a list somebody typed"*. Four independent reconstructions of this same set from
    these same two TSVs produced 72, 74, 75 and 78 groups while charting map #140, which is what
    a list somebody typed costs.

    `bucket` is `classify_row`'s, restricted to `BACKLOG`, so the backlog is a *slice of the
    partition* rather than a second opinion about it: `report_backlog` asserts the two agree, and
    a row that stopped being either is caught by `report_partition` one pane up.

    The group key is `(submenu, tier)` — ADR 0014's ticket unit, one submenu at one tier. The
    submenu is the row's own parent path and the tier is **measured**, read off
    `command-effects.tsv`'s `tier` column, which is the half a list cannot fake: a group is not a
    submenu, it is the part of a submenu whose rows owe the same kind of evidence.

    **THE SCOPE FLOOR IS THE SECOND FILTER, AND IT IS `kind_of`'s** — the half
    [#151](https://github.com/aseeber/PyFiji/issues/151)'s title is about. Map #140's
    Destination is the **436 leaves ij1's own classes back**; Fiji's other ~620 are delegated to
    [ADR 0020](../docs/adr/0020-python-plugin-contract.md)'s plugin arm. Two
    rows were inside the backlog anyway, because this query asked PyFiji's registry what a
    click reaches and never asked the inventory whose row it is: `IJ_Props.txt` gives
    `Plugins ▸ Compile and Run...` and `Edit ▸ Options ▸ Memory & Threads...` `ij.plugin.*`
    classes and the install retargets both to `sc.fiji.compat`, so `pane_origin` has counted
    them as `Fiji plugin class` since #72 while this pane counted them as work — one number in
    this tool contradicting another.

    **Derived, and asked only of a row the inventory has**, which is not the same predicate:
    a floor spelled *"keep only what the inventory calls ij1's"* would swallow a row the
    inventory has never heard of silently, and the two absences are `CONTEXT.md`'s fifteenth
    caution. `tests/test_no_faithful_form.py` holds both directions apart.

    **BOTH REFERENCES ARE JOINED ON THE PATH, WHICH IS WHAT
    [#165](https://github.com/aseeber/PyFiji/issues/165) CHANGED.** It joined them on the
    *label*, and a label is a key that is unique in one of these files and not in the other:
    `command-effects.tsv` has 424 distinct labels for 424 rows, and `command-inventory.tsv`
    has **32 labels at more than one path**. It cost three live rows, all on the ROI popup,
    all reading `(no reference row)` — the strongest claim this pane can make about a row's
    evidence — while their command was measured and two of the three had moved something. It
    was also silently wrong on **twelve** more: `Plugins ▸ Utilities ▸ Search...` and eleven
    like it took their `klass`, `arg` and `iface` from the other row of a label pair, which
    cost nothing only because both rows of all twelve pairs are the same command at two paths.
    A thirteenth pair that was not would have been a wrong class in the ticket queue with
    nothing to notice it.

    The popup rows redirect through `popup_at_path()` before the lookup, so the key is where
    the command sits on the menu bar. That is a **reference** column and not PyFiji's own
    `command`, which carries the same answer today and is the wrong source for the same reason
    the argument below comes from the inventory: this pane grades PyFiji.
    """
    by_path = effects_by_path()
    inventory = {r["path"]: r for r in leaves()}
    at_path = popup_at_path()
    rows = []
    for row in ours:
        bucket = classify_row(row, commands)
        if bucket not in BACKLOG:
            continue
        key = at_path.get(row["path"], row["path"])
        inv = inventory.get(key)
        if inv is not None and kind_of(inv) not in IJ1_KINDS:
            continue
        eff = by_path.get(key)
        tier = NO_REFERENCE_ROW if eff is None else (eff["tier"] or NOT_MEASURED)
        rows.append({
            "path": row["path"],
            "label": row["label"],
            "submenu": row["path"].rsplit(" > ", 1)[0],
            "tier": tier,
            "bucket": bucket,
            "klass": inv["klass"] if inv else NO_INVENTORY,
            # The argument comes from the **inventory**, not from `COMMANDS`: the question a
            # ticket asks is what ij1's props file hands the class, and PyFiji's registered
            # argument is a transcription of that which this tool must not take on trust.
            "arg": (inv["arg"] if inv else NO_INVENTORY) or "",
            "iface": (inv["iface"] if inv else NO_INVENTORY) or "(no entry)",
            # Whether the reference saw the row move anything at all, on **both** specimens —
            # `pane_tier`'s `silent` predicate, carried per row because it is the one column
            # that says a group may be cheaper than its size suggests. `None` where there is
            # no reference row to ask, which is not the same as `False`.
            "moved_nothing": None if eff is None
            else (eff["after_a"] == "-" and eff["after_b"] == "-"),
        })
    return rows


def backlog_groups(rows):
    """`{(submenu, tier): {...}}` — the ticket candidates, with what each shares.

    `shares_with` is the third candidate ticket unit arriving as data. #146 measured that
    `klass` is the class the **menu** names and that 121 of the 424 rows hand the work to
    another one, so two groups the submenu graph shows as unrelated can be one class's rows —
    and a ticket that took one without the other would transcribe half a file. The
    hand-off resolution itself is [#142](https://github.com/aseeber/PyFiji/issues/142)'s to
    decide; this is the part that is computable now, from the column the inventory already has.
    """
    groups = {}
    for row in rows:
        key = (row["submenu"], row["tier"])
        g = groups.setdefault(key, {"rows": [], "klasses": set()})
        g["rows"].append(row)
        g["klasses"].add(row["klass"])
    for key, g in groups.items():
        g["shares_with"] = sorted(
            other for other, og in groups.items()
            if other != key and (g["klasses"] & og["klasses"]))
    return groups


def group_key(key):
    """One printable string for a `(submenu, tier)` pair, and the reason it is a function.

    Column one of the per-row block is this, so `--pane backlog | grep 'Image > Type @'` is how
    a ticket gets its own rows out. A key printed one way in the group table and another way
    beside the rows would make that grep miss — which is the shape of failure this whole pane
    exists to remove.
    """
    submenu, tier = key
    return f"{submenu} @ {tier}"


def report_backlog(report, ours, commands):
    print()
    print("== backlog: every row PyFiji shows that does not do its job ==")
    rows = backlog_rows(ours, commands)
    groups = backlog_groups(rows)
    counted = collections.Counter(r["bucket"] for r in rows)
    print(f"  {len(rows)} rows in {len(groups)} groups, one submenu at one measured tier")
    table([(counted.get(b, 0), b) for b in BACKLOG], [6, 24])

    # **What stood here was an identity of `backlog_groups`' loop, and the comment above it
    # denied that in as many words** ([#237](https://github.com/aseeber/PyFiji/issues/237)).
    # It asserted `sum(len(g["rows"])) == len(rows)` and that the two path sets agree, over a
    # `groups` built from the very `rows` list on the line above: that function appends every
    # member to exactly one bucket and drops none, so both are properties of its shape and
    # neither is a reading of any file. Proved rather than argued — rewriting every `tier` in
    # `command-effects.tsv` to a value this tool has never seen left the partition
    # bit-for-bit the same size, deleting every data row of that file left it green, and 2000
    # randomised row lists produced red=0. Its `FAIL` branch was unreachable.
    #
    # The comment claimed the two sides *"are built by different walks"*. They are not: by the
    # time `backlog_groups` runs, `tier` is a plain field `backlog_rows` set. **A comment that
    # explicitly denies a tautology is what keeps it alive through review** — the same thing
    # [#197](https://github.com/aseeber/PyFiji/issues/197) found in `test_zproject.py`'s
    # docstring, and `CONTEXT.md`'s hundred-and-fourteenth caution one level out.
    #
    # What a group key *can* be wrong about is its vocabulary, and that is a claim about the
    # reference rather than about this loop: `tier` is `command-effects.tsv`'s own column
    # wherever the join lands, so a value outside `TIERS` is a reference this tool cannot read
    # and a blank submenu is a path with no parent. Both go red under the drift perturbation
    # the identity above could not see.
    keyed = sorted({tier for _submenu, tier in groups})
    unknown = [k for k in groups if k[1] not in TIERS or not k[0]]
    if unknown:
        report.fail(f"{len(unknown)} group key(s) this tool cannot spell: a tier outside "
                    f"ADR 0014's {len(TIERS)} or a submenu with no name")
        table([(group_key(k), "tiers: " + ", ".join(TIERS)) for k in unknown], [46, 60])
    else:
        report.ok(f"every one of the {len(groups)} group keys is a named submenu at one of "
                  f"ADR 0014's {len(TIERS)} tier values, and {len(keyed)} of them occur")

    # **The join onto the third surface is total, asserted rather than left to fall back**
    # ([#165](https://github.com/aseeber/PyFiji/issues/165)). `popup_at_path()` is keyed on
    # the reference's own path, so a PyFiji label that drifted from Fiji's would miss it and
    # the row would fall back to its own `<roipopup> > ...` path — which no reference has, so
    # it would read `(no reference row)`. That is precisely the quiet failure #165 fixed,
    # arriving by a different door, and it would look like a fact about the sweep.
    at_path = popup_at_path()
    unjoined = sorted(r["path"] for r in ours
                      if r["path"].startswith("<roipopup> > ") and r["path"] not in at_path)
    if unjoined:
        report.fail(f"{len(unjoined)} ROI popup row(s) have no `at_path` in roi-popup.tsv",
                    f"first: {unjoined[0]!r} — a label that drifted reads as an unmeasured row")
    else:
        report.ok(f"all {len(at_path)} ROI popup rows join onto the menu bar through "
                  f"`at_path`, so none of them can read as never measured")

    print("\n  groups ranked by rows -- this table is the ticket queue:")
    table([("rows", "cls", "shares", "nothing", "group")], [6, 5, 7, 8, 60])
    ranked = sorted(groups.items(), key=lambda kv: (-len(kv[1]["rows"]), group_key(kv[0])))
    for key, g in ranked:
        table([(len(g["rows"]), len(g["klasses"]), len(g["shares_with"]),
                sum(1 for r in g["rows"] if r["moved_nothing"]), group_key(key))],
              [6, 5, 7, 8, 60])
    report.note()
    report.note("`cls` is distinct ij1 classes in the group and `shares` is how many other "
                "groups hold one of them; `nothing` is rows the reference saw move nothing on "
                "either specimen.")

    # Every group that shares a class, written out — the pairs a ticket has to look at before
    # claiming a group is self-contained. Ranked, and **not truncated**: a cap here would read
    # as "these are the overlaps" when it meant "these are the first few", and the whole pane
    # exists because a partial reading of this data was believed four times.
    print("\n  groups that share an ij1 class, and with which:")
    shared = [(group_key(k), [group_key(o) for o in g["shares_with"]])
              for k, g in ranked if g["shares_with"]]
    for name, others in shared:
        table([(name, "->", ", ".join(others))], [46, 2, 90])
    report.note()
    report.note(f"{len(shared)} of {len(groups)} groups share a class with another. #146 "
                f"measured a second reason two groups can be one ticket — 121 of the 424 rows "
                f"are handed off to a class the menu does not name — and that one is #142's.")

    print("\n  every backlog row, `group` first so one grep is one ticket's scope:")
    table([("group", "label", "class", "arg", "iface", "bucket", "nil")],
          [46, 30, 30, 16, 22, 16, 3])
    for row in sorted(rows, key=lambda r: (group_key((r["submenu"], r["tier"])), r["path"])):
        table([(group_key((row["submenu"], row["tier"])), row["label"],
                row["klass"].replace("ij.plugin.", "").replace("ij.", ""),
                row["arg"], row["iface"], row["bucket"],
                {True: "yes", False: "no", None: "-"}[row["moved_nothing"]])],
              [46, 30, 30, 16, 22, 16, 3])


def pane_backlog(report):
    ours, commands = pyfiji_rows()
    report_backlog(report, ours, commands)


# ===========================================================================
# The ticket unit: #142's decision, computed rather than typed
# ===========================================================================
# ADR 0014 chose *one submenu at one tier* and argued it keeps a ticket off the critical
# path of a mechanism it does not use. [#142](https://github.com/aseeber/PyFiji/issues/142)
# measured that against the real backlog and corrected it twice over — see ADR 0014's #142
# addendum and `docs/wayfinder/the-ticket-unit.md`. The rule below is the correction, and it
# lives here rather than in a document because ADR 0014:148 already asked for exactly that:
# *"the ticket's scope is then a **query** against the reference rather than a list somebody
# typed, which is the direct answer to a ticket carrying the assumptions of the session that
# wrote it."* A unit stated only in prose is a unit each ticket author re-derives.

#: A ticket is one **class** when either of these holds, and one submenu at one tier
#: otherwise. Two clauses, two separate measurements, and neither subsumes the other:
#:
#:   spans      the class appears in more than one `(submenu, tier)` group, so under the
#:              submenu unit two or more tickets would edit one module. 30 classes, and they
#:              generated **all 147** of the shared-class group pairs — 91 of them
#:              `SimpleCommands` alone.
#:   measures   any of the class's rows is specimen-dependent, because ADR 0014:141 already
#:              conceded *"at the specimen-dependent tier a reference is per class"*. Without
#:              this clause eleven tickets owe more than one purpose-built reference while
#:              looking like a handful of rows — worst is `Image ▸ Stacks @
#:              specimen-dependent`, 10 rows and **8** references, against the one-class
#:              one-reference shape every landed reference ticket (#86–#95) actually had.
#:
#: The class ticket deliberately carries **every tier**. `class × tier` was #142's own
#: recommendation and it is the one option that makes things worse: 20 of the 30 spanning
#: classes hold rows at two tiers, so splitting by tier re-fragments them — 96 tickets against
#: 77, with 22 pairs still standing. The tier is not lost, because ADR 0014:144-145's assertion is
#: per row: *"PyFiji's observable on specimen A equals the reference's value for A, and
#: likewise B."* A ticket holds each of its rows to that row's own measured tier, and `tiers`
#: below prints which.
TICKET_CLASS = "class"
TICKET_SUBMENU = "submenu"

#: The four tier values abbreviated for the `tiers` column, which a class ticket can hold
#: three of at once (`ij.plugin.Commands` does). Spelled out they overflow any sane column
#: width and a truncated `(not meas+invariant+specimen-` hides the third one entirely — which
#: is the same failure mode as a capped list reading like a complete one.
#:
#: Keyed on `TIERS`' members and asserted to cover them
#: ([#237](https://github.com/aseeber/PyFiji/issues/237)), because two spellings of one
#: vocabulary is the drift `ticket_name` would take as a `KeyError` and `report_backlog`
#: would not take at all.
TIER_SHORT = {"invariant": "inv", SPECIMEN_DEPENDENT: "spec",
              NOT_MEASURED: "unmeasured", NO_REFERENCE_ROW: "no-ref"}


def ticket_rule(rows):
    """`(spanning, measuring)` — the two sets of classes that earn a ticket of their own.

    Derived from the backlog itself on every run, so a row moving between submenus or a
    re-probe promoting a tier re-shapes the queue without anybody editing a list. That is the
    whole point of computing the unit: #141 found four hand reconstructions of this backlog
    that produced 72, 74, 75 and 78 groups, none of them right.
    """
    groups = backlog_groups(rows)
    by_class = collections.defaultdict(set)
    for key, group in groups.items():
        for klass in group["klasses"]:
            by_class[klass].add(key)
    spanning = {k for k, keys in by_class.items() if len(keys) > 1}
    measuring = {r["klass"] for r in rows if r["tier"] == SPECIMEN_DEPENDENT}
    return spanning, measuring


def ticket_key(row, spanning, measuring):
    """Which ticket a backlog row belongs to. The single owner of #142's rule."""
    if row["klass"] in spanning or row["klass"] in measuring:
        return (TICKET_CLASS, row["klass"])
    return (TICKET_SUBMENU, row["submenu"], row["tier"])


def ticket_name(key):
    """One printable string per ticket, and — as with `group_key` — a function for a reason.

    Column one of the per-row block is this, so `--pane tickets | grep 'SimpleCommands'` is
    how a ticket gets its own rows out. The same failure `group_key` exists to prevent.
    """
    if key[0] == TICKET_CLASS:
        return f"{key[1]} @ all tiers"
    return f"{key[1]} @ {key[2]}"


def tickets(rows):
    """`{key: {...}}` — the queue, with what decides each ticket's size beside it.

    `references` is the count ADR 0014:141 makes the real unit of work: distinct classes
    holding a specimen-dependent row, each owing its own purpose-built reference. It is
    reported per ticket because #142's answer moved on it — the row count alone said 75
    tickets were enough and the reference count said eleven of them were secretly up to eight
    sessions each.
    """
    spanning, measuring = ticket_rule(rows)
    out = {}
    for row in rows:
        key = ticket_key(row, spanning, measuring)
        got = out.setdefault(key, {"rows": [], "klasses": set(), "tiers": set(),
                                   "submenus": set()})
        got["rows"].append(row)
        got["klasses"].add(row["klass"])
        got["tiers"].add(row["tier"])
        got["submenus"].add(row["submenu"])
    for key, got in out.items():
        got["references"] = len({r["klass"] for r in got["rows"]
                                 if r["tier"] == SPECIMEN_DEPENDENT})
        got["why"] = ("spans" if key[0] == TICKET_CLASS and key[1] in spanning
                      else "measures" if key[0] == TICKET_CLASS else "-")
    return out


def report_tickets(report, ours, commands):
    print()
    print("== tickets: the backlog under #142's unit, computed ==")
    rows = backlog_rows(ours, commands)
    queue = tickets(rows)
    kinds = collections.Counter(k[0] for k in queue)
    sizes = sorted((len(t["rows"]) for t in queue.values()), reverse=True)
    print(f"  {len(rows)} rows in {len(queue)} tickets "
          f"({kinds[TICKET_CLASS]} class, {kinds[TICKET_SUBMENU]} submenu x tier)")
    if sizes:
        report.note(f"largest {sizes[0]} rows, median {sizes[len(sizes) // 2]}, "
                    f"{sum(1 for s in sizes if s == 1)} of one row")
    else:
        report.note("empty queue: 0 backlog rows remain")

    # The partition assertion, the same shape as `report_backlog`'s (`:1663`) and for the same
    # reason: the two sides are built by different walks, so a label the reference spells
    # differently would drop a row from every ticket while leaving it in the backlog.
    placed = sum(len(t["rows"]) for t in queue.values())
    keyed = {r["path"] for r in rows}
    from_queue = {r["path"] for t in queue.values() for r in t["rows"]}
    if placed == len(rows) and keyed == from_queue:
        report.ok(f"the {len(queue)} tickets partition all {len(rows)} backlog rows")
    else:
        report.fail(f"{placed} rows across the tickets for a backlog of {len(rows)}",
                    f"{len(keyed ^ from_queue)} row(s) in one and not the other")

    # **The two invariants the unit was chosen for, and they are assertions rather than
    # notes on purpose.** #141's lesson was that a count beside a claim is only coverage if
    # something reads the count: `is_built`'s docstring named a tuple no code read, and eleven
    # rows sat wrong behind it for months. These two are exactly that shape — the whole reason
    # #142 rejected three other units — so they set the exit status.
    by_class = collections.defaultdict(set)
    for key, ticket in queue.items():
        for klass in ticket["klasses"]:
            by_class[klass].add(key)
    split = {k: keys for k, keys in by_class.items() if len(keys) > 1}
    if split:
        report.fail(f"{len(split)} ij1 class(es) split across more than one ticket",
                    ", ".join(f"{k} in {len(v)}" for k, v in sorted(split.items())))
    else:
        report.ok("no ij1 class is split across two tickets, so no two tickets edit one "
                  "module: the 147 shared-class group pairs are gone")

    over = {k: t for k, t in queue.items() if t["references"] > 1}
    if over:
        report.fail(f"{len(over)} ticket(s) owe more than one purpose-built reference",
                    ", ".join(f"{ticket_name(k)} owes {t['references']}"
                              for k, t in sorted(over.items(), key=lambda kv: -kv[1]["references"])))
    else:
        report.ok("no ticket owes more than one purpose-built reference (ADR 0014:141 — "
                  "at the specimen-dependent tier a reference is per class)")

    print("\n  the queue, ranked by rows -- one line is one ticket:")
    head = ("rows", "ref", "why", "cls", "sub", "tiers", "ticket")
    table([head], [5, 4, 9, 4, 4, 24, 60])
    for key, ticket in sorted(queue.items(),
                              key=lambda kv: (-len(kv[1]["rows"]), ticket_name(kv[0]))):
        table([(len(ticket["rows"]), ticket["references"], ticket["why"],
                len(ticket["klasses"]), len(ticket["submenus"]),
                "+".join(sorted(TIER_SHORT[t] for t in ticket["tiers"])),
                ticket_name(key))], [5, 4, 9, 4, 4, 24, 60])
    report.note()
    report.note("`ref` is purpose-built references owed -- distinct classes with a "
                "specimen-dependent row, which is what sizes the ticket. `why` is which "
                "clause of the rule earned a class its own ticket.")

    print("\n  every backlog row, `ticket` first so one grep is one ticket's scope:")
    cols = ("ticket", "label", "submenu", "tier", "arg", "bucket")
    table([cols], [46, 30, 30, 20, 16, 16])
    spanning, measuring = ticket_rule(rows)
    for row in sorted(rows, key=lambda r: (ticket_name(ticket_key(r, spanning, measuring)),
                                           r["path"])):
        table([(ticket_name(ticket_key(row, spanning, measuring)), row["label"],
                row["submenu"], row["tier"], row["arg"], row["bucket"])],
              [46, 30, 30, 20, 16, 16])


def pane_tickets(report):
    ours, commands = pyfiji_rows()
    report_tickets(report, ours, commands)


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
    built = {l for l, (f, _a) in commands.items() if is_built(f, l)}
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


# ===========================================================================
# The observable: PyFiji's side of #43's effect reference
# ===========================================================================
# ADR 0014 says the tier assertion is **absolute** — PyFiji's observable on specimen
# A equals the reference's recorded cell for A, and likewise B — because the obvious
# form of the test is vacuous: "identical across both specimens" is a property of
# PyFiji and an unbuilt row has it for free. Making that assertion possible needs two
# things PyFiji did not have, and #49 built both here:
#
#   the precondition   ADR 0014's fixed rich pre-state, reproduced in PyFiji so a row
#                      runs against what Fiji's rows ran against — `precondition`
#   the serialiser     the reference's own 42 keys, in its own order, so a comparison
#                      is against the *whole cell* — `snapshot` and `observable`
#
# WHY HERE AND NOT IN A TEST FILE
# ------------------------------
# `prefs.load()` raises `PrefsLoadedTooLate` the second time, so exactly one thing per
# process may boot PyFiji, and this module already does it for `pane_pyfiji`. Two test
# files each booting their own would be one bug away from an ordering failure that
# looks like a preference default. `pyfiji_rows` memoises for that reason and
# `precondition` resets instead — see its docstring on why the two differ.
#
# WHAT THE SERIALISER DOES *NOT* DO, AND WHY THAT IS THE POINT
# -----------------------------------------------------------
# `PRODUCED` names the 30 of 42 keys PyFiji has state for. Asking for one of the other
# 12 raises `Unmeasured`.  (It read "27 of 41 ... other 14" until #156, one out against
# `len(PRODUCED)` since #50 added `img.prop`; the test below has always asserted the
# number. #304 built the internal clipboard and `clip` joined, 28 -> 29.
# [#537](https://github.com/aseeber/PyFiji/issues/537) built `ij.plugin.frame.RoiManager`
# and `roiman` joined, 29 -> 30.)
# That is the whole reason the serialiser exists rather than a test comparing the handful
# of fields it happens to think of: a cell naming a key nobody taught this to emit must
# **fail**, not quietly compare 20 fields out of 21.

#: `command_effects.js`'s `KEYS`, verbatim and in order. The reference's `obs`
#: columns are this order filtered to the fields either specimen moved, so a cell can
#: be re-serialised only by walking it.
OBSERVABLE_KEYS = (
    "nimg", "titles", "front", "nwin", "wins", "log", "rtn", "rthead", "rt",
    "clip", "sysclip", "fg", "bg", "tool", "undo", "roiman", "prefs", "props", "files",
    "img.w", "img.h", "img.bd", "img.n", "img.dims", "img.slice", "img.pos",
    "img.title", "img.chg", "img.lock", "img.dmin", "img.dmax", "img.lut",
    "img.px", "img.labels", "img.roi", "img.ovl", "img.thr", "img.cal",
    "img.prop", "img.fi", "img.mag", "img.win")

#: The keys `snapshot` can answer. The other 12 name state PyFiji has not built:
#: `wins` (**there is a non-image window list as of
#: [#326](https://github.com/aseeber/PyFiji/issues/326) and it holds the Command Finder; what
#: it does not hold is anything the reference's launch had — `wins=Results` in every committed
#: cell — so producing the key would answer it with a different window and compare a name
#: against a name it can never equal. An empty answer and a refusal are not the same reading,
#: and the refusal is the honest one. ~~*"no non-image window list"*~~ was the reason until
#: that ticket and is now the wrong half of a true conclusion), `log` — which PyFiji *does* have as
#: `IJ.logs` and which is deliberately left out because the reference caps and folds
#: it in a shape nothing has needed yet — `rtn`/`rthead`/`rt` (no `ResultsTable`),
#: and `sysclip` — the OS clipboard, which #156 added to the
#: reference read-only so that the first cell naming it would raise here rather than
#: compare 20 fields out of 21. **THAT VALVE IS LIVE, AND WAS BEFORE ANYONE LOOKED**:
#: #185's re-take gave the key to four committed rows — `Neuron (5 channels)`, `Home`,
#: `Copy to System` and `Start Animation [\]` — so a build ticket meeting any of them
#: gets the refusal today. #178 measured why producing it would be worse than refusing:
#: the cell's *input* is the operator's clipboard, so a port that answered the key would
#: be asserting against the desktop. `tools/unreset_channel.py`; what a build ticket
#: should assert on those four instead is #188 — `fg`/`bg`/`tool`
#: (the toolbar's colours are not read anywhere), and `prefs`/`props`/`files`.
#:
#: **`img.prop` joined the list in #50**, which is worth saying because it was named
#: here as unproduced for one ticket: three of that ticket's ten rows carry an `Info`
#: string in their TIFF header and the key is in their cell, so it had to be produced or
#: three whole cells could not be compared. See `prop_string`.
#:
#: **`clip` joined in [#304](https://github.com/aseeber/PyFiji/issues/304)**, and it is the
#: `sysclip` clause above with the opposite answer, so the pair is worth reading together:
#: both keys were unproduced, one because the state did not exist and one because
#: **producing it would be wrong**. `image_plus.clipboard` now exists, so the first reason
#: is gone and the key is answered; `sysclip`'s reason is a ruling and does not expire —
#: `unreset_channel.check` fails if `sysclip` ever joins this set, and it does not fire on
#: `clip`. Two rows carry `clip` as an *observable* — `Display LUTs` and `Benchmark`, both
#: `16x16:8:ee1fb721` on the before side — so the digest is checked against Fiji's for free
#: by `test_every_produced_key_matches_fijis_before_value` rather than only by #304's own
#: tests.
#:
#: **`roiman` joined in [#537](https://github.com/aseeber/PyFiji/issues/537)**, and it is the
#: `clip` clause again with one difference worth naming: `wins` and `roiman` were one clause
#: here for the whole life of this comment, because both were *"a window PyFiji has not
#: got"*. They are not one clause. `wins` names **every** non-image window and the
#: reference's launch had a `Results` one PyFiji cannot have, so producing it compares a name
#: against a name it can never equal — a ruling, and it does not expire. `roiman` names
#: `RoiManager.getInstance()`, which is `none` or a count, and the reference's before-value
#: is `none` on every one of the six cells that carry it (`grep -o "roiman=[^;]*"` over
#: `command-effects.tsv` gives `0`, `1`, `none>0` and `none>1` and nothing else). So one of
#: the pair was a missing object and the other is a decision, and only building the object
#: could have told them apart.
PRODUCED = frozenset({
    "nimg", "titles", "front", "nwin", "undo", "clip", "roiman",
    "img.w", "img.h", "img.bd", "img.n", "img.dims", "img.slice", "img.pos",
    "img.title", "img.chg", "img.lock", "img.dmin", "img.dmax", "img.lut",
    "img.px", "img.labels", "img.roi", "img.ovl", "img.thr", "img.cal",
    "img.prop", "img.fi", "img.mag", "img.win"})


class Unmeasured(KeyError):
    """A cell names an observable key PyFiji cannot produce.

    Raised rather than skipped, which is the difference between a test that compares
    a whole cell and one that compares whatever it recognised. See `PRODUCED`.
    """


def js_number(v):
    """A Java `double` or `int` as Nashorn's `String(v)` renders it.

    The reference builds every numeric cell by string concatenation in JavaScript, so
    a Java `double` is auto-converted to a JS number first — and JS prints an integral
    number **without a decimal point**. That is why `img.dmax=255` and not `255.0`,
    and why a naive `str(float(v))` disagrees with every numeric cell in the file.

    Non-integral values agree by luck and then by design: both JS and Python print the
    shortest string that round-trips to the same double, so `0.3333333333333333` is
    the same 18 characters from either. The `1e21` bound is where JS switches to
    exponent notation; nothing here approaches it, and it is written down so that a
    caller who does gets a wrong answer loudly rather than a plausible one.
    """
    if isinstance(v, bool):
        return "true" if v else "false"
    f = float(v)
    if f == int(f) and abs(f) < 1e21:
        return str(int(f))
    return repr(f)


# ---- the four digest functions --------------------------------------------
def hex8(digest):
    """`command_effects.js`'s `hex8` — the **first four bytes** of a SHA-256, in hex.

    Eight characters, not sixty-four. A truncated digest is what makes the reference
    readable by a person, and four bytes over 424 rows is a collision risk of about
    one in fifty thousand — which is the reference's trade, recorded here rather than
    re-argued: every cell is compared against a *known* value, so a collision would
    have to be with the very value expected.
    """
    return digest[:4].hex()


def dstr(s):
    """`dstr` — SHA-256 of a string's UTF-8 bytes, through `hex8`."""
    return hex8(hashlib.sha256(str(s).encode("utf-8")).digest())


def bytes_of(plane):
    """`bytesOf` — one plane's pixels as Java would lay them out. **Big-endian.**

        if (cn === "[S") { bb = ByteBuffer.allocate(n*2); bb.asShortBuffer().put(px); }

    `ByteBuffer.allocate` returns a buffer in `ByteOrder.BIG_ENDIAN`, and nothing in
    the reference changes it — so a 16-bit stack's digest is over big-endian shorts
    while numpy on x86 hands back little-endian ones. That single byteswap is the
    difference between `95e1f19c`, which is what Fiji recorded for the 16-bit
    specimen, and `fd623a5b`, which is what forgetting it produces.

    An 8-bit plane is returned as-is (`if (cn === "[B") return px`), which is why the
    rule is invisible on `Bat Cochlea Volume`'s own cell and has to be asserted
    against the specimen the precondition builds.
    """
    if plane.dtype == np.uint8:
        return plane.tobytes()
    if plane.dtype == np.uint16:
        return plane.astype(">u2").tobytes()
    if plane.dtype == np.int32 or plane.dtype == np.uint32:
        return plane.astype(">u4").tobytes()
    if plane.dtype == np.float32:
        return plane.astype(">f4").tobytes()
    raise Unmeasured(f"bytesOf has no arm for {plane.dtype}; ij1's four are "
                     "[B, [S, [I and [F (command_effects.js's `bytesOf`)")


def stack_digest(imp):
    """`stackDigest` — one running SHA-256 over every slice, in stack order.

        MD.reset();
        for (var i = 1; i <= st.getSize(); i++) MD.update(bytesOf(st.getPixels(i)));

    **One digest over the concatenation, not a digest per slice.** So the slice *order*
    is inside the answer, which is what makes it able to catch a stack assembled
    backwards — and `ImageStack` order is ij1's index order, `position_from_index`
    here.
    """
    md = hashlib.sha256()
    for i in range(1, imp.stack_size() + 1):
        c, z, t = imp.position_from_index(i)
        md.update(bytes_of(imp.planes.plane(t - 1, z - 1, c - 1)))
    return hex8(md.digest())


def labels_digest(imp):
    """`labelsDigest` — the slice labels joined with `|`, then hashed.

        var s = "";
        for (var i = 1; i <= st.getSize(); i++) s += "|" + st.getSliceLabel(i);
        return dstr(path(s));

    **A null label contributes the four characters `null`**, because Java's `+` on a
    null reference appends `"null"`. So an unlabelled 114-slice stack hashes
    `"|null" * 114` — which is `aecd27a1`, the value Fiji recorded for
    `Bat Cochlea Volume`, and reproducing it was how this rule was confirmed rather
    than assumed.

    A leading `|` on every string, since the separator is prepended rather than joined.
    And `path()` runs over the result: a slice label can be a file name, which is how
    `FolderOpener`'s imports get redacted — **and it rewrites every backslash to a forward
    slash**, which matters far beyond paths. A DICOM's `Image Type: ORIGINAL\\PRIMARY` and its
    `Pixel Spacing: 0.5\\0.6` are full of them, and both DICOM rows' labels are DICOM tag
    dumps, so forgetting the rewrite is a mismatch with no visible cause.

    **The label of a one-slice stack is not stored anywhere — it is derived**, and #55 is
    where that arrived. `imp.slice_label(n)` carries `ImagePlus.getStack()`'s three-way rule
    (`ImagePlus.java:1776-1780`); this function used to read `imp.slice_labels` directly and
    so answered `null` for every single-image row that has an `Info` property. Three rows in
    the reference have one.
    """
    n = imp.stack_size()
    joined = "".join("|" + ("null" if (lab := imp.slice_label(i + 1)) is None else lab)
                     for i in range(n))
    return dstr(redact(joined))


def lut_string(imp):
    """`lutStr` — the palette, in three shapes.

        if (cm === null) return "none";
        if (!(cm instanceof IndexColorModel)) return "direct";
        ... return n + ":" + hex8(reds + greens + blues);

    Three outcomes and PyFiji reaches exactly one of them, which is worth saying
    plainly rather than leaving as apparent coverage:

    * **`"none"`** is a processor with no colour model at all. ij1 builds one in every
      `ImageProcessor` constructor, so this is unreachable there too — it guards
      against a processor mid-construction.
    * **`"direct"`** is a `ColorProcessor`: RGB pixels carry their own colour, so there is
      no palette to hash. **Reached by real rows since #55 and #57** — this said *"PyFiji has
      `COLOR_RGB` as an image type and no command that produces one yet"*, and there are now
      six: `Cardio (RGB DICOM)` and the five colour JPEGs of `File ▸ Open Samples`.
    * **`n + ":" + digest`** is every greyscale and indexed image — `getMapSize()` entries and
      a digest over reds, then greens, then blues. **Not always 256**, which this also used to
      say: `centipede-mivart.png` is a 2-entry indexed PNG and records `2:47e37c66`, so the
      count is `len(palette)` and `ij1.lut.Lut` holds 1..256 entries as
      `LUT.java:19-22` allows.

    The three-way branch is transcribed and `test_lut_string_has_all_three_shapes`
    exercises each, because a function with two dead arms and no test saying so is how
    a later RGB row would silently get a greyscale answer — which is exactly what #55 and
    #57 turned out to be.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    # `ip.getColorModel()`, which is **not** `luts[c]` for a composite — see
    # `ImagePlus.color_model`, and #28's `composite.tif` for the reference that
    # separates them. This read `imp.lut` until #52.
    lut = imp.color_model
    if lut is None:
        return "none"
    if imp.image_type == COLOR_RGB:
        return "direct"
    # `icm.getReds(r); icm.getGreens(g); icm.getBlues(b);` then three `MD.update`s —
    # so the digest is 256 reds, then 256 greens, then 256 blues, and **not** the
    # interleaved RGB triples `Lut.palette` stores. The transpose is the whole of the
    # difference and it is not visible on a grey ramp, where all three are equal.
    palette = lut.palette
    md = hashlib.sha256()
    for channel in range(3):
        md.update(palette[:, channel].tobytes())
    return f"{len(palette)}:{hex8(md.digest())}"


def overlay_string(imp):
    """`ovlStr` — the count, then a `type:x,y,w,h` per Roi.

        var s = "" + ov.size();
        for (...) s += ";" + ov.get(i).getType() + ":" + b.x + "," + ...

    So a one-rectangle overlay at (4,4,8,8) is `1;0:4,4,8,8`, which is the
    precondition's, and an absent overlay is `none` rather than `0`. The count comes
    first and is then redundant with the parts — ij1's shape, kept, because the
    reference's cells are what they are.
    """
    if imp.overlay is None:
        return "none"
    parts = [str(len(imp.overlay))]
    for roi in imp.overlay:
        parts.append(f"{roi.type}:{roi.x},{roi.y},{roi.width},{roi.height}")
    return ";".join(parts)


#: The `Roi` types whose mask ij1 builds with `ij.process.PolygonFiller`, which is the one
#: mask maker this tool has a measured cell for. All three are `PolygonRoi` instances in ij1
#: — a traced selection comes out of `ij.gui.Wand` as one and a freehand selection is
#: `FreehandRoi`, which extends it — so all three reach `PolygonRoi.getMask()`
#: (`PolygonRoi.java:1236-1251`). Listed as types rather than derived from anything, because
#: ADR 0007's `Roi` carries a type where ij1 carries a class and there is no hierarchy here
#: to walk.
_MASKED_BY_POLYGON_FILLER = (2, 3, 4)               # roi.POLYGON, FREEROI, TRACED_ROI


def roi_string(roi):
    """`roiStr` — `type:x,y,w,h`, plus a mask digest for anything but a rectangle.

        var s = roi.getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height;
        if (roi.getType() !== Roi.RECTANGLE) s += ":" + hexOfPixels(roi.getMask());

    **The polygon arm arrived with [#314](https://github.com/aseeber/PyFiji/issues/314) and
    this docstring used to rule the whole mask out**, in these words: *"PyFiji's `Roi` has no
    mask at all (`roi.py` is bounds plus appearance). The precondition's selection is a
    rectangle, which is the only kind any measured row's `img.roi` shows."* Both halves were
    wrong by then. `ij1/polygon_filler.py` is `ij.process.PolygonFiller`, which is precisely
    what `PolygonRoi.getMask()` runs, and `command-effects.tsv:115` shows a measured row
    whose `img.roi` is a **polygon**: `Edit ▸ Selection ▸ Scale... ` records
    `2:48,48,24,24:a240facb`, and building the mask off the scaled outline's vertices
    relative to its own bounds reproduces `a240facb` byte for byte.

    **The oval arm arrived with [#355](https://github.com/aseeber/PyFiji/issues/355), and
    the sentence it replaced was the same shape as the one above it.** That sentence read
    *"`OVAL` has `ij1/oval_mask.py` and no measured cell to check it against"* — true when it
    was written and false by the time anybody looked, because `command-effects.tsv:324` is
    `Process ▸ FFT ▸ Make Circular Selection...` recording `1:16,16,32,32:71889522` on one
    specimen and `1:24,8,48,48:b164b938` on the other. `oval_mask.get_mask(32,32)` and
    `(48,48)` digest to exactly those two. So the cell existed in this repository for the
    whole life of the refusal that said it did not, twelve rows below the one that made the
    same mistake about polygons — which is [#319](https://github.com/aseeber/PyFiji/issues/319)'s
    shape a third time: **a refusal naming an absence goes stale silently, because nothing
    checks the reason a raise gives.**

    **The composite arm arrived with [#621](https://github.com/aseeber/PyFiji/issues/621),
    and it is the first one whose own row needed both it and the arm below.**
    `Edit ▸ Selection ▸ Create Selection` records `9:0,0,64,64:de892129` on the 8-bit
    specimen and `4:0,0,96,64:5aab2559` on the 16-bit one (`command-effects.tsv:112`), and
    the fork between them is `ShapeRoi.trySimplify` — the same threshold, the same tracer,
    five subpaths on one specimen and one on the other. So this function answers that row
    twice through two different masks, and a defect in either arm shows on exactly one
    specimen. The two sentences above each record a *refusal* going stale; this one records
    the opposite shape, a widening whose oracle existed before the widening did.

    The vertices go in **relative to the bounds**, which is `PolygonRoi`'s own storage
    (`PolygonRoi.java:555-568`) and not this tool's convention: PyFiji's `Roi.xs`/`ys` are
    absolute image pixels, so the subtraction is the conversion ij1 never has to make.

    **THE FOUR ARMS MOVED INTO `ij1/roi.py` AT
    [#638](https://github.com/aseeber/PyFiji/issues/638), AND THE REASON IS WHAT THIS
    DOCSTRING HAD BEEN RECORDING ALL ALONG.** Three of its four paragraphs are an account of
    a refusal in `src/` going stale while the answer sat in this file, and that was still
    true of a fourth: `plugin_filter_runner.mask_of` raised for the polygon family and the
    composite until #638, naming *"three decisions this ticket had no reference for"* — and
    two of the three are the cells above, which this tool reproduces on every run. A tool
    that grades a transcription is not a place to keep one; `roi.get_mask` is the
    transcription now and this function is its digest. The arm-by-arm reading stays here
    because the **cells** are what it is about.

    The line and point types still raise, and for a different reason that is not about
    evidence: `ij.gui.Line` and `ij.gui.PointRoi` have no mask in ij1 at all, so
    `roi.get_mask` answers `None` for them and an `img.roi` missing its digest would compare
    equal to nothing and *look* like a value.
    """
    from pyfiji.ij1 import roi as roi_module

    if roi is None:
        return "none"
    box = f"{roi.type}:{roi.x},{roi.y},{roi.width},{roi.height}"
    if roi.type == roi_module.RECTANGLE:
        return box                                  # `roiStr` appends nothing for a rect
    if (roi.type not in _MASKED_BY_POLYGON_FILLER
            and roi.type not in (roi_module.OVAL, roi_module.COMPOSITE)):
        raise Unmeasured(
            f"roiStr appends a mask digest for a non-rectangular Roi (type "
            f"{roi.type}), and PyFiji builds a mask for the polygon family, the oval and "
            f"the composite only — the line and point types have no mask in ij1")
    return f"{box}:{hex8(hashlib.sha256(roi_module.get_mask(roi).tobytes()).digest())}"


# ---- redaction -------------------------------------------------------------
#: The roots `redact` names, as `(prefix, name)` pairs. Filled by `precondition`,
#: because neither is known until it has chosen a specimen directory and loaded the
#: preferences — module state deliberately, exactly as `command_effects.js` holds `W`
#: and `FIJI_DIR` at module level for the same reason. **Sorted longest first when it
#: is filled**, which is the reference's own rule and matters whenever one root is a
#: prefix of another; the previous comment claimed the order and the code did not
#: produce it.
_ROOTS: list = []


def redact(s):
    """`command_effects.js`'s `path`, reduced to the two roots a sample row produces.

    **`img.fi` records a redacted root**, so a comparison against the reference is
    against `<fiji>/samples/bat-cochlea-volume.zip` and not against any real path.
    Get this wrong and the assertion compares nothing — it fails on every row for the
    same uninformative reason.

    Backslashes become forward slashes **first**, then the roots are substituted, which
    is the order the reference uses and the only one that works: `FIJI_DIR` is itself
    forward-slashed with its trailing separator stripped
    (`command_effects.js:349`), so a Windows path must be normalised before it can
    match. `str.replace` rather than a regex, for the reason the reference gives — a
    directory name holding a metacharacter must not silently fail to redact.

    With `_ROOTS` empty this is just the separator normalisation, which is what a caller
    that has not run `precondition` gets. That is honest rather than convenient: a test
    handing this a path with no root in it — `test_fi_string_has_four_branches` does —
    would get the same answer either way, and one handing it a real path would see the
    real path and notice.

    Not transcribed: `<pristine>`, `<repo>`, `<home>/...` and `<elsewhere>`. Those
    exist because commands that write files put a *person's* paths into the reference;
    nothing here writes outside the specimen directory, and the two roots below cover
    every path a sample row can produce. Naming them is what stops a later row assuming
    the whole of `path` is here.
    """
    t = str(s).replace("\\", "/")
    for root, name in _ROOTS:
        t = t.replace(root, name)
    return t


def fi_string(fi):
    """`snapshot`'s `img.fi`, `command_effects.js`'s `s["img.fi"]`.

        var d = fi.directory === null ? "" : path(String(fi.directory));
        var n = fi.fileName === null ? "" : path(String(fi.fileName));
        var u = fi.url === null || String(fi.url).length === 0 ? "" : path(...);
        return (d + n === "" ? "-" : d + n) + "|" + (u === "" ? "-" : u);

    **Four branches, and the asymmetry between the halves is the interesting part.**
    The path half tests `null` on each field separately and then emptiness on the
    *concatenation*, so a `FileInfo` with a directory and no name prints the directory;
    the URL half tests null **or** empty on one field. That second test is the live one
    for a zipped sample — `TiffDecoder`'s stream constructor sets `url = ""`, not null
    (`TiffDecoder.java:90`) — and it is why `URLOpener`'s fill at `:53` uses the same
    or-empty guard.

    `fi is None` is the `imp.getOriginalFileInfo()==null` case above it, printing
    `none`, which is what 54 rows of the reference record.
    """
    if fi is None:
        return "none"
    d = "" if fi.directory is None else redact(fi.directory)
    n = "" if fi.file_name is None else redact(fi.file_name)
    u = "" if not fi.url else redact(fi.url)
    return f"{d + n if d + n else '-'}|{u if u else '-'}"


def prop_string(imp):
    """`snapshot`'s `img.prop` — `ImagePlus.getProperties()`, sorted, hashed.

        var p = imp.getProperties();
        if (p === null) return "none";
        ... ks.sort();
        for (...) b += ks[i] + "=" + p.getProperty(ks[i]) + "\\n";
        return ks.length + ":" + dstr(path(b));

    **`getProperties()` really can be null** (`ImagePlus.java:1673-1675`, *"May return
    null"*), because `properties` is a `Properties` created lazily by the first
    `setProperty` (`:1664-1666`). So an image nobody has annotated prints `none`, which
    is what the precondition's specimen and 33 of the 36 samples do — and why the key is
    absent from most cells rather than present and empty.

    **It is `properties`, not `imageProperties`.** ij1 has two maps and `setProp`
    (`:1525-1533`) writes the *other* one — the string map that survives a TIFF save and
    that `Slice_Label` lives in (`:908`). `getProperties()` returns only the first
    (`:1674`), so `img.prop` is blind to every `setProp` key. Getting that backwards
    would put PyFiji's `slice_label_prop` into the digest and make all three rows wrong.

    In practice the map has at most one entry here: **`Info`**, which
    `FileOpener.java:290-291` sets from the TIFF header's info string. Three of #50's ten
    rows carry one, and their recorded digests — `a31a0bf0`, `d63f54e8`, `a7b74a34` —
    were reproduced from the cached bytes before any of this was written, which is what
    says the formula is the reference's and not merely plausible.

    **It asks `get_properties()` and not `imp.info`, and
    [#510](https://github.com/aseeber/PyFiji/issues/510) is what made the difference
    visible.** The two agree on every key the port can hold and disagree about *null versus
    empty*: `ImagePlus.setProperty` allocates the map **before** testing the value for null
    (`:1665-1668`), so `setProperty("Info", null)` leaves a non-null map with nothing in it.
    `File ▸ Revert` does exactly that at `ImagePlus.java:740`, and
    `docs/wayfinder/command-effects.tsv:87` records the result as
    `img.prop=none>0:e3b0c442` — zero keys and the SHA-256 of the empty string, which is a
    reading `{} if imp.info is None else ...` could only ever print as `none`.

    The count is prefixed and then redundant with the digest, exactly as `ovlStr`'s is.
    """
    props = imp.get_properties()
    if props is None:
        return "none"
    body = "".join(f"{key}={props[key]}\n" for key in sorted(props))
    return f"{len(props)}:{dstr(redact(body))}"


def cal_string(cal):
    """`snapshot`'s `img.cal` — seven fields of `ij.measure.Calibration`.

        c.pixelWidth + "," + c.pixelHeight + "," + c.pixelDepth + "," + c.getUnit()
        + "," + c.fps + "," + c.frameInterval + "," + c.getFunction()

    `getFunction()` is an `int` and `Calibration.NONE` is 20, so an uncalibrated image
    reads `1,1,1,pixel,0,0,20`. Every numeric term goes through `js_number`, which is
    why the ones is not `1.0`.
    """
    return ",".join([js_number(cal.pixel_width), js_number(cal.pixel_height),
                     js_number(cal.pixel_depth), cal.unit,
                     js_number(cal.fps), js_number(cal.frame_interval),
                     js_number(cal.function)])


# ---- the snapshot ----------------------------------------------------------
def snapshot():
    """`command_effects.js`'s `snapshot()`, over the 30 keys of `PRODUCED`.

    Reads live PyFiji state — the window manager, the undo slot, the front image — and
    returns `key -> string`. No guard per accessor, unlike the reference's `g()`: there
    a bad accessor must cost a cell rather than the row of a 424-row sweep, and here a
    raise is a failing test, which is what we want.

    `img.win` comes off `imp.win`, which is whatever `image_plus.show_listener`
    returned — see `precondition` for what that is and why the frame arithmetic is
    ij1's rather than Qt's.
    """
    from pyfiji.ij1 import image_plus, roi_manager
    from pyfiji.ij1.undo import Undo
    from pyfiji.ij1.window_manager import WindowManager

    images = WindowManager.images
    imp = WindowManager.current_image
    s = {}
    # `getImageCount` (`WindowManager.java:133-139`) adds the batch-mode count and then
    # substitutes 1 for a current image when the list is empty; `getWindowCount`
    # (`:127-130`) is `imageList.size()` alone. PyFiji has no `Interpreter`, so the
    # batch term is 0 — but **the substitution is live**, and it is ADR 0009's headless
    # path: `set_temp_current_image` puts an image where `current_image` finds it
    # without putting it in `_images`, which is how `IJ.run(imp, cmd)` drives a command
    # against an image that was never shown. So `nimg` and `nwin` really do differ
    # there, exactly as ij1's do.
    s["nimg"] = str(len(images) or (1 if imp is not None else 0))
    s["nwin"] = str(len(images))
    s["titles"] = "|".join(redact(i.title) for i in images) if images else "none"
    s["front"] = "none" if imp is None else redact(imp.title)
    s["undo"] = str(Undo.what)
    # `clip`, and it is **global rather than per-image**, so it is set above the early
    # return: the internal clipboard outlives the front image and the reference's own
    # `File > New > Internal Clipboard` row makes the clipboard's window the front one.
    # `command_effects.js:1618-1622` is the accessor, and it is `stack_digest` on the same
    # one-slice `ImagePlus` this reads (#304).
    board = image_plus.clipboard
    s["clip"] = ("none" if board is None
                 else f"{board.width}x{board.height}:{board.bit_depth()}:"
                      f"{stack_digest(board)}")
    # `roiman`, `command_effects.js:1694-1697` — `RoiManager.getInstance()`, `none` for null
    # and `getCount()` otherwise. Global rather than per-image, so it is above the early
    # return with `clip`: the manager outlives the front image, and `Image > Overlay >
    # To ROI Manager` is a row whose cell moves this key and `front` together (#537).
    manager = roi_manager.get_instance()
    s["roiman"] = "none" if manager is None else str(manager.get_count())
    if imp is None:
        for key in PRODUCED:
            if key.startswith("img."):
                s[key] = "noimage"
        return s
    w, h, nC, nZ, nT = imp.dimensions()
    s["img.w"] = str(w)
    s["img.h"] = str(h)
    s["img.bd"] = str(imp.bit_depth())
    s["img.n"] = str(imp.stack_size())
    s["img.dims"] = f"{nC},{nZ},{nT}"
    s["img.slice"] = str(imp.current_slice)
    s["img.pos"] = ",".join(str(v) for v in imp.position)
    s["img.title"] = redact(imp.title)
    s["img.chg"] = "1" if imp.changes else "0"
    s["img.lock"] = "1" if imp.locked else "0"
    lo, hi = imp.display_range()
    s["img.dmin"] = js_number(lo)
    s["img.dmax"] = js_number(hi)
    s["img.lut"] = lut_string(imp)
    s["img.px"] = stack_digest(imp)
    s["img.labels"] = labels_digest(imp)
    s["img.roi"] = roi_string(imp.roi)
    s["img.ovl"] = overlay_string(imp)
    s["img.thr"] = ("none" if not imp.is_threshold()
                    else f"{js_number(imp.min_threshold)}-"
                         f"{js_number(imp.max_threshold)}")
    s["img.cal"] = cal_string(imp.calibration)
    s["img.prop"] = prop_string(imp)
    s["img.fi"] = fi_string(imp.original_file_info())
    s["img.mag"] = "none" if imp.win is None else js_number(imp.win.mag)
    s["img.win"] = ("none" if imp.win is None
                    else ",".join(str(v) for v in imp.win.bounds()))
    return s


def cell_keys(cell):
    """A recorded `obs_a`/`obs_b` cell as an ordered list of `(key, value)`.

    The cells are `"; "`-joined `key=value`, and a value may itself contain `=` — the
    `prefs` delta does — so the split is on the **first** one only.
    """
    if cell in ("", "-"):
        return []
    out = []
    for part in cell.split("; "):
        key, _, value = part.partition("=")
        out.append((key, value))
    return out


def observable(keys):
    """`keys` re-serialised from live state, in the reference's own `key=value; …` form.

    Ordered by the caller, which for a cell comparison means ordered by the cell — so
    `observable([k for k, _ in cell_keys(cell)])` against the cell itself compares
    **the whole thing**, order included. Any key `snapshot` did not produce raises
    `Unmeasured` rather than being dropped, which is the property this exists for.
    """
    s = snapshot()
    parts = []
    for key in keys:
        if key not in OBSERVABLE_KEYS:
            raise Unmeasured(f"{key!r} is not one of the reference's 42 keys")
        if key not in s:
            raise Unmeasured(
                f"the reference's cell names {key!r} and PyFiji has no state for it. "
                f"`PRODUCED` lists the {len(PRODUCED)} keys `snapshot` answers")
        parts.append(f"{key}={s[key]}")
    return "; ".join(parts)


# ---- the precondition ------------------------------------------------------
#: ADR 0014's selection, `command_effects.js`'s `ROI_X`/`ROI_Y`/`ROI_W`/`ROI_H`.
ROI_X, ROI_Y, ROI_W, ROI_H = 32, 32, 16, 16

#: `dialogpos-env.tsv`'s `ijframe bounds` and `screen1 maxWindowBounds` — the two
#: measurements the cascade's origin is derived from. Both are the *same desktop*
#: #43 ran on, measured by #42's reference, which is what makes `img.win` derivable
#: at all: `command-effects-env.tsv` records only ij1's answer (`1552,121`) and not
#: the frame it came from.
MAIN_WINDOW_BOUNDS = (1552, 0, 625, 116)
MAX_WINDOW = (0, 0, 2560, 1392)


# Imported at module level, which is safe where almost nothing in this tool's `pyfiji`
# imports is: `ij1/awt_listener.py` imports `dataclasses` and nothing else, so it cannot
# touch `prefs` and cannot disturb `precondition`'s `reset()`/`load()` ordering. A base
# class has to be resolved when the `class` statement runs, so the lazy `on_path()` every
# other importer here uses is not available.
on_path()
from pyfiji.ij1.awt_listener import ListenerRegistries as _ListenerRegistries


class _Window(_ListenerRegistries):
    """What `image_plus.show_listener` hands back here: a frame rectangle, no widget.

    `ImagePlus.win` is held opaquely, and what #43's reference reads off a window is
    exactly two things: `getBounds()` and the canvas's magnification.

    ~~`ij1/` never calls into it~~ — **it does, and it did before
    [#353](https://github.com/aseeber/PyFiji/issues/353) too.** `zoom.py:279` and `:294`
    read `imp.win.bounds()`, which ~~this class cannot answer at all: its `bounds` is an
    attribute where the protocol's is a method~~ — **it answers it now**
    ([#614](https://github.com/aseeber/PyFiji/issues/614)). The attribute moved to `_bounds`
    and `bounds()` is the protocol's method, because `Orthogonal_Views.arrangeWindows:318-339`
    reads the XY window's origin and size and moves two others by it, which is the first
    caller to need the window's *rectangle* rather than its canvas. `Image ▸ Zoom`'s eight
    rows are still driven against `image_window.ImageWindow` in `tests/test_zoom.py`, for a
    reason that was never this one: they resize a window, and this stand-in has no screen.

    **Six registries arrived with the rectangle** (#614), through
    `awt_listener.ListenerRegistries`, because `addListeners:172-174` registers on
    `imp.getWindow()` and that is this object on every row this harness drives. It is the
    same move `get_canvas` (#527) and `close` (#501) each made once: a stand-in for a window
    has to answer the protocol, and the protocol grew.

    What #353 adds is the first call it has to **answer**: `ImagePlus.set_stack` calls
    `win.update_image(self)` when the new slices are a different size
    (`ImagePlus.java:879-880`), on whichever of the three implementations of #295's window
    protocol is installed. This one satisfies that call and no other, because no other is
    reachable from a row the reference drove.

    **This is not PyFiji's window and does not pretend to be.** PyFiji's is frameless
    (`image_window.window_height`); the reference measured ij1's decorated AWT frame on
    a specific desktop. So the bounds here are `image_window.place_window`'s — ij1's
    cascade and inset arithmetic, run over the image's own dimensions — which is what
    lets `img.win` be *derived* and compared rather than copied out of the cell.
    """

    def __init__(self, imp, bounds, mag, place=None):
        from pyfiji.ij1 import image_canvas, image_window

        #: `ImageWindow.imp`, ImageWindow.java:24 — held since #501, because `close()` is
        #: the first call on this protocol that has to reach back to the image.
        self.imp = imp
        #: `bounds()` is the protocol's method and this is where it keeps its answer;
        #: `set_location` is the one writer besides `update_image`.
        self._bounds = bounds
        self.mag = mag
        #: `ImageWindow.closed`, ImageWindow.java:29. Read by
        #: `WindowManager.set_current_window:32`'s deadlock guard as of #613, which is its
        #: one reader in ij1 as well.
        self.closed = False
        #: `java.awt.Frame.getExtendedState()` — `NORMAL`, as a frame nobody has maximised
        #: starts. Written by `set_extended_state` below and read by nothing here, exactly
        #: as `image_window.ImageWindow`'s is.
        self.extended_state = image_window.NORMAL
        #: `ImageWindow.ic`, ImageWindow.java:26 — see `get_canvas` for why a fresh one is
        #: the right answer at any magnification.
        self.canvas = image_canvas.ImageCanvas(imp, self)
        self.canvas.magnification = mag
        #: `precondition`'s own `show` closure, so `update_image` re-derives through the
        #: one function that placed this window rather than through a second copy of it.
        self._place = place

    def update_image(self, imp):
        """`ImageWindow.updateImage`, ImageWindow.java:484-504 — **the size, not the origin**.

        `ImagePlus.set_stack` calls this when the new slices are a different size from the
        old ones (`ImagePlus.java:879-880`), and it is #353's row that put the method here:
        `Image ▸ Transform ▸ Bin...` records `img.win=1564,137,170,146 > 1564,137,202,114`
        on specimen a — the same origin and a frame that is **wider** for a smaller image,
        because `image_window.small_image_margins` pads anything under `MIN_WIDTH` out to
        it.

        Re-running `show` is `setLocationAndSize(true)` (`:489`): the cascade advances at
        `:210-218` as it does for a new window, the fit is recomputed at `:220-235`, and
        `:245-246` is the `if (!updating)` that withholds the move — which is why the
        origin below is this window's own and not the one the re-derivation returns.
        """
        from pyfiji.ij1 import image_canvas

        fresh = self._place(imp)
        self._bounds = tuple(self._bounds[:2]) + tuple(fresh.bounds()[2:])
        self.mag = fresh.mag
        # `:488`'s `ic.updateImage(imp)`, which re-reads the image's size. A fresh canvas is
        # that plus `setSourceRect`'s reset, and the two agree here for `get_canvas`' reason.
        self.canvas = image_canvas.ImageCanvas(imp, self)
        self.canvas.magnification = fresh.mag

    def bounds(self):
        """The frame rectangle, `(x, y, w, h)` — the **fourth** call this stand-in has to
        answer, and [#614](https://github.com/aseeber/PyFiji/issues/614)'s.

        `Orthogonal_Views.arrangeWindows:318-339` reads `xyWin.getLocation()`,
        `getWidth()` and `getHeight()` off the XY window and places the two derived ones
        relative to all three, so it is the first caller through this harness that wants
        the window's own rectangle. The two readers that were already there —
        `image_canvas.can_enlarge:670` and `:924` — reach it from `Image ▸ Zoom`, which is
        driven against the real `image_window.ImageWindow` instead.

        A method rather than the attribute it was until #614, because that is what
        `ij1/image_window.ImageWindow` and `ui/image_window.ImageWindow` both answer and
        because an attribute could not have been one of three implementations of one
        protocol while the other two were methods. `snapshot`'s `img.win` and
        `tests/test_open_samples_rows.py`'s three reads moved with it.
        """
        return self._bounds

    def get_image_plus(self):
        """`ImageWindow.getImagePlus`, ImageWindow.java:468-470 — `return imp`, and the
        **fifth** call this stand-in has to answer ([#613](https://github.com/aseeber/PyFiji/issues/613)).

        `WindowManager.setCurrentWindow:32` asks it inside its own deadlock guard and `:41`
        and `:54` ask it again, so `Window ▸ Put Behind [tab]` — which reaches that method
        through `IJ.selectWindow:1610` — is the first row driven here that calls a window
        back for its image. The field has been held since #501 for `close()`; this is ij1's
        accessor over it, added to all three implementations of #295's protocol in the same
        commit rather than read off `.imp` at the call site, because a protocol member read
        as an attribute in one place and a method in another is exactly the defect `bounds`
        above was from #353 to #614.
        """
        return self.imp

    def set_extended_state(self, state):
        """`java.awt.Frame.setExtendedState(int)` — the **sixth** call, and #613's second.

        `IJ.selectWindow:1595` calls it with `Frame.NORMAL` on the window it has just raised,
        so every caller of that method reaches it: `Put Behind [tab]` through
        `WindowManager.putBehind:516`, and `StackEditor.addSlice:47` on the arm that returns
        at the first poll. Recorded rather than acted on, for `to_front`'s reason — this
        harness has no window manager to un-maximise a frame on, and
        `image_window.ImageWindow.set_extended_state` is the implementation with the same
        note.
        """
        self.extended_state = state

    def set_location(self, x, y):
        """`java.awt.Component.setLocation` — move, keep the size, #614's second arrival.

        `arrangeWindows:331`/`:339` is the only caller through this harness, and the two
        calls are what `command-effects.tsv:186`'s `img.win=1734,137,153,124` records: the
        YZ window goes to the XY window's right edge at the XY window's own `y`. The size
        is `place_window`'s and is not touched, which is `java.awt`'s own contract and
        matches `image_window.ImageWindow.set_location`.
        """
        self._bounds = (x, y, *tuple(self._bounds[2:]))

    def to_front(self):
        """`java.awt.Window.toFront` — nothing to raise, and that is the whole method.

        This harness has no z-order: `WindowManager`'s image list is the only ordering
        anything here can read, and `toFront` does not touch it (`ImageWindow.java` leaves
        `setCurrentWindow` to the activation event AWT sends back). `arrangeWindows:341` and
        `run:74` are the two callers, and both are raising a window that is already the
        front image in this harness's sense. `ij1/image_window.ImageWindow.to_front` is the
        implementation with the same shape and the same note.
        """

    def get_canvas(self):
        """`ImageWindow.getCanvas`, ImageWindow.java:506-508 — the **third** call this
        stand-in has to answer, and [#527](https://github.com/aseeber/PyFiji/issues/527)'s.

        `ImagePlus.paste`'s centring arm reads `win.getCanvas().getSrcRect()`
        (`ImagePlus.java:2958-2959`) to decide where an off-size clipboard lands, so a
        harness whose window had no canvas drove `Edit ▸ Paste` into an `AttributeError`
        that `Executer.run`'s `catch (Throwable)` turned into an `IJ.logs` line — the exact
        failure [#518](https://github.com/aseeber/PyFiji/issues/518) found on
        `Analyze ▸ Measure`, reached a second time and caught the same way, by driving the
        row rather than the method.

        **A fresh canvas's source rectangle is the whole image, and that is derived rather
        than assumed.** `ImageCanvas`' constructor sets `srcRect = (0, 0, imageWidth,
        imageHeight)` (`ImageCanvas.java:102`) and `ImageWindow.setLocationAndSize` changes
        the magnification and the drawn size without touching it — `setSourceRect` is
        reached only by a zoom *in*, which no macro-driven row here performs. So the
        rectangle is exact for every window this harness places, at any magnification, and
        the canvas carries `self.mag` so a reader of it sees the window's own number.

        Built in the constructor rather than here, as `ImageWindow`'s is, and re-derived by
        `update_image` when the image's size changes under it.
        """
        return self.canvas

    def close(self):
        """`ImageWindow.close`, ImageWindow.java:415-466 — the second call this stand-in has
        to **answer**, and [#501](https://github.com/aseeber/PyFiji/issues/501)'s.

        `File ▸ Close`, `File ▸ Close All` and every row that closes a source reach
        `ImagePlus.close`, whose window arm is one statement — `win.close()` — so a harness
        whose window could not be closed would drive those rows into an `AttributeError`
        rather than into a cell.

        The three statements are the three the reference can see: the window leaves
        `WindowManager`, `frontWindow` is nulled (`:403`, through `removeWindow`), and the
        image is flushed. What this class does not have is a `dispose` — the same absence
        `ij1/image_window.ImageWindow.close` names, for the same reason — and it does not
        evaluate `save_location_reached`, ~~because `bounds` here is an *attribute* rather
        than the protocol's method~~ — it is a method as of
        [#614](https://github.com/aseeber/PyFiji/issues/614), so the remaining half of that
        reason is the whole of it: the predicate is false for every macro-driven row.

        **`closed` is a field and not a no-op.** `snapshot` reads `imp.win` for `img.mag` and
        `img.win`, and `flush` nulls that field, so a cell taken after a close reads `none`
        for both — which is what the reference's own `noimage` columns record when the last
        window goes.
        """
        from pyfiji.ij1.window_manager import WindowManager

        imp = self.imp
        if imp is None:                                    # :418
            return True
        self.closed = True                                 # :446
        WindowManager.remove_image(imp)                    # :451
        WindowManager.set_window(None)                     # :451 -> :403
        imp.flush()                                        # :462-463
        self.imp = None                                    # :464
        return True                                        # :465


def specimen_planes(which):
    """One of the reference's two specimens, from `command_effects.js`'s own formula.

    **The formula and not a committed file.** Fiji built these with `new ByteProcessor`,
    saved them with its own `FileSaver` and reopened them with its own `Opener`, so a
    byte comparison here would be against a TIFF nobody has. What both sides can share is
    the arithmetic — and the digests it produces are checked against the ones Fiji
    recorded, `d3ad2131`/`b59b3f49` for A and `95e1f19c`/`e223743b` for B, which is what
    makes the reproduction evidenced rather than merely plausible.

    A — `buildSpecimenA`, `:1097-1108`: 64x64x17 8-bit, `(x*4+y*7+z*11)%256`, with four
    pixels of slice 1 overwritten so the stack holds 0, 255, 127 **and** 128 — the two
    values a rounding rule has to disagree about.

    B — `buildSpecimenB`, `:1109-1129`: 96x64x16 16-bit, and slice 1 is confined to
    `61000..62294` so it holds neither the global minimum nor the global maximum. That
    is the only way a display range taken from slice 1 differs from one taken from the
    stack, which is ADR 0014's second rule with somewhere to show.

    Labels are `"A1".."A17"` and `"B1".."B16"`, which the digest is over.

    Returns `(planes, labels, display_range)`. **The third is B's alone and it is
    load-bearing**: `buildSpecimenB` ends with `imp.setDisplayRange(60000, 65535)`
    (`:1128`) and `FileSaver` then writes `min=`/`max=` into the ImageJ header, so B
    reopens at the range it was saved with. A caught this — the range was dropped here
    at first, B reopened autoscaled to slice 1's `61000..62294`, and *the row's own cell
    could not see it*, because `Bat Cochlea Volume` replaces the front image with an
    8-bit one and both cells end at `0..255`. It took the before-side comparison against
    Fiji to find, which is what that test is for. A sets no range and keeps
    `ByteProcessor`'s 0..255.
    """
    if which == "a":
        z, h, w = 17, 64, 64
        # Vectorised: the loop this replaced cost half of every `precondition()`.
        # Computed in int64 and cast after, so nothing wraps differently from it.
        x, y, k = (np.arange(n, dtype=np.int64) for n in (w, h, z))
        arr = ((x[None, None, :] * 4 + y[None, :, None] * 7
                + (k[:, None, None] + 1) * 11) % 256).astype(np.uint8)
        arr[0, 0, 0], arr[0, 0, 1] = 0, 255                    # :1105
        arr[0, 0, 2], arr[0, 0, 3] = 127, 128
        return arr, [f"A{i}" for i in range(1, z + 1)], None
    z, h, w = 16, 64, 96
    # Same vectorisation; slice 1 has its own formula and is overwritten whole.
    x, y, k = (np.arange(n, dtype=np.int64) for n in (w, h, z))
    xy = x[None, None, :] * 5 + y[None, :, None] * 13
    arr = (60000 + (xy + (k[:, None, None] + 1) * 29) % 5536).astype(np.uint16)
    arr[0] = (61000 + xy[0] % 2000).astype(np.uint16)
    # The :1125 overwrite below is slice index 1, which is slice 2.
    arr[1, 0, 0], arr[1, 0, 1] = 65535, 60000                  # :1125
    return arr, [f"B{i}" for i in range(1, z + 1)], (60000.0, 65535.0)   # :1128


def precondition(which, directory):
    """ADR 0014's fixed rich precondition, in PyFiji. Returns its pre-state string.

    `command_effects.js`'s `reset(which)` (`:1219-1319`), reduced to the state PyFiji
    has. The ADR's argument for it is the fifteenth caution's: *"nothing moved"* with
    `roi=none` is uninformative and with `roi=32,32,16,16` it is a finding, and 46 rows
    in four classes have nothing to move without a selection or a clipboard.

    **`prefs.reset()` and then `load()`, where `pyfiji_rows` memoises instead.** The
    two want opposite things from the same one-shot guard: `pyfiji_rows` must not load
    twice, and this must load *after* changing directory, because
    `Prefs.getImageJDir` freezes `user.dir` on first ask (`prefs.imagej_dir`) and the
    sample cache hangs off it. `reset()` clears both the read log and that freeze,
    which is the only honest model of a second launch — see its docstring.

    WHAT IS HERE, AND WHAT PYFIJI HAS NO STATE FOR
    ---------------------------------------------
    Twelve of the reference's thirteen pre-state terms are reproduced from live state:
    the specimen's dimensions and depth, slice 1, the magnification, the selection, the
    overlay, the threshold at 20% and 78% of the specimen's own range, the undo slot,
    the pixel edit, `changes`, **the clipboard**, the two windows and the file backing.
    **One is not**: `rt=2` reads `none` here, and
    `test_the_precondition_is_fijis_own` names exactly that one and fails if a
    second ever joins it. Emitting the literal to make the string match would be the
    fifteenth caution's own mistake with the evidence pointed the other way.

    **~~`rt=2` needs a `ResultsTable` and PyFiji has none`~~ — that reason expired and
    [#598](https://github.com/aseeber/PyFiji/issues/598) is where it was caught.**
    [#327](https://github.com/aseeber/PyFiji/issues/327) built the class and
    [#493](https://github.com/aseeber/PyFiji/issues/493) built its window, so the four
    statements `command_effects.js:2234-2237` uses — two `incrementCounter`s, four
    `addValue`s and an `Analyzer.setResultsTable` — are all available here. What keeps the
    term absent now is **reach, not absence**: every sweep that calls this function would be
    measuring a different specimen, and at least one row can already tell. `Analyze ▸
    Distribution...` reads `ResultsTable.getResultsTable()` and nothing else, returns at
    `Distribution.java:29`'s empty-table guard, and therefore records
    `run("Distribution...");` where ij1's record pass recorded four option keys —
    `tests/test_recorder.py`'s `DIFFERS` carries that entry and is the place to start from.
    So this is a reachable improvement with a blast radius, named rather than taken.

    **`clip` was the other one until [#304](https://github.com/aseeber/PyFiji/issues/304)**,
    and closing it took two changes rather than one: the `imp.copy(False)` below, which is
    the line of `reset()` this had been missing, *and* deriving the term from the live
    clipboard. Either alone leaves the test green while measuring nothing — the assertion
    is on the set of differing term **names**, so a hard-coded `clip=16x16` would agree
    with the column whether or not a clipboard existed. That is the fifteenth caution one
    level in from where the paragraph above puts it.

    **Arming the undo slot to `FILTER` is load-bearing.** `undo=0` in a cell is
    trivially true of a slot that started empty, so without this the row's `undo` key
    would assert nothing at all — which is the ADR's fifteenth caution about inertness
    needing a control, aimed at one field.
    """
    on_path()
    from pyfiji.ij1 import image_plus, image_processor, image_window, prefs
    from pyfiji.ij1.image_plus import ImagePlus, java_round
    from pyfiji.ij1.roi import Roi
    from pyfiji.ij1.undo import FILTER, Undo
    from pyfiji.ij1.window_manager import WindowManager

    directory = pathlib.Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    # **Staged before `prefs.reset()`, and the order is load-bearing since
    # [#517](https://github.com/aseeber/PyFiji/issues/517).** The two writers below are now
    # PyFiji's own `FileSaver`, and `getDescriptionString` reads `prefs.options` — so staging
    # *after* the load would leave that key in the read log and the next `prefs.load()` any
    # caller made would raise `PrefsLoadedTooLate`. `reset()` clears the log, so writing first
    # costs nothing and keeps that guard at full strength rather than carving an exemption
    # into it. `tests/test_import_url.py` is what found it, three files away and on a
    # preference no row of this function reads.
    arr, labels, display_range = specimen_planes(which)
    path = directory / "s.tif"
    _write_specimen(path, arr, labels, display_range)
    _write_other(directory / "o.tif")

    cwd = os.getcwd()
    os.chdir(ROOT / "build")                    # so the sample cache is `build/samples`
    prefs.reset()
    prefs.load()
    os.chdir(cwd)

    # Longest first, sorted rather than asserted — see `_ROOTS`. `<fiji>` is
    # `IJ.getDirectory("imagej")` with one trailing separator stripped, exactly as
    # `command_effects.js:349` builds it.
    _ROOTS[:] = sorted(
        [(str(directory).replace("\\", "/").rstrip("/"), "<tmp>"),
         (prefs.imagej_dir().replace("\\", "/").rstrip("/"), "<fiji>")],
        key=lambda pair: -len(pair[0]))

    WindowManager.reset()
    Undo.reset()
    cascade = image_window.WindowCascade()      # `resetWindowCascade`, :648-655

    def show(imp):
        """`ImageWindow`'s constructor, reduced to the two fields `snapshot` reads.

        **WHAT THIS SUBSTITUTION CANNOT WITNESS: everything a widget would refuse.**
        This is a stand-in for `ImagePlus.show`, installed because the suite puts no
        window on anyone's screen — so a whole-cell match recorded through it says
        nothing about whether `ui/canvas.py` could have drawn the image. It cost three
        tickets: `Cardio (RGB DICOM)`'s 21 keys matched Fiji's across #51, #52 and #55
        while PyFiji could not put a colour image on screen at all, because the canvas
        built every `QImage` as `Format_Grayscale8` and nothing here ever built one.
        CONTEXT.md's **thirty-fifth** caution is that incident, and its rule is that the
        naming belongs *here*, at the installation, and not only where the layer was
        missing. So: **every cell in `command-effects.tsv`'s PyFiji column is silent
        about the widget.** What covers that layer instead is
        `tests/test_canvas_pixels.py` §5, which reads the real `QImage` back through
        `pixel()` and paints the real `Canvas` into a pixmap, per image type.

        **`addWindow` before `setLocationAndSize`, and that order decides two cells.**
        `WindowManager.addWindow` (`:103`) reaches `addImageWindow`, which appends to
        `imageList` and *then* calls `setCurrentWindow` (`WindowManager.java:310-317`);
        `setLocationAndSize` is `:130`, after both. So the new image is already in the
        list when the cascade counts windows — see `image_window.WindowCascade` — and
        `setCurrentWindow`'s `Undo.reset()` has already fired, which is the whole of why
        the row's cell reads `undo=0`.

        `set_current_image` rather than `add_image`: the second appends and nothing
        else, so it would leave the undo slot armed and `front` on the outgoing image —
        two of the 21 keys wrong for one missing call.
        """
        WindowManager.set_current_image(imp)               # ImageWindow.java:103
        # One `SELECTOR_HEIGHT` per bar `StackWindow.addScrollbars` would add, which is
        # **not** one per stack: a hyperstack gets one per non-degenerate C/Z/T axis, so
        # `Mitosis (5D stack)`'s frame is 44 px taller than this used to derive. #52 found
        # it by being three rows short and moved the rule into `ij1.image_window`, where
        # `ui/stack_window.py` reads the same one.
        band = (image_window.SELECTOR_HEIGHT,) * len(image_window.scrollbar_axes(
            imp.stack_size(), imp.n_channels, imp.n_slices, imp.n_frames,
            imp.open_as_hyperstack, imp.composite))
        bounds, mag = image_window.place_window(
            cascade, imp.width, imp.height, len(WindowManager.images),
            MAIN_WINDOW_BOUNDS, MAX_WINDOW, band)          # :130
        return _Window(imp, bounds, mag, show)

    image_plus.show_listener = show

    # The second window first, so the specimen ends up frontmost and current (:1262).
    second = ImagePlus("second", np.zeros((16, 16), np.uint8))
    second.show()

    imp = _reopen(path)
    imp.title = "s.tif"
    imp.show()
    WindowManager.set_current_image(imp)                   # :1270
    imp.set_slice(1)                                       # :1272

    # `ImageStatistics` over the current slice, and the *rule* is fixed at 20% and 78%
    # of the specimen's own range while the resolved numbers are specimen-relative
    # (:1276-1279). `Math.round` is half-up on a positive value, which `java_round` is.
    plane = imp.plane()
    lo_v, hi_v = float(plane.min()), float(plane.max())
    lo = java_round(lo_v + 0.20 * (hi_v - lo_v))
    hi = java_round(lo_v + 0.78 * (hi_v - lo_v))

    imp.roi = Roi(ROI_X, ROI_Y, ROI_W, ROI_H)              # :1281
    imp.overlay = [Roi(4, 4, 8, 8)]                        # :1282-1284
    # `:1328`, and **through `set_threshold` rather than by assigning the pair**, which is
    # #154's one change to this function: the reference's call carries `NO_LUT_UPDATE`, and
    # that third argument is what `ImageProcessor.resetBinaryThreshold` reads. Assigning the
    # two fields left `lut_update_mode` at its `RED_LUT` default, which is a state ij1's own
    # `setThreshold` cannot leave behind — and it is exactly the term that decides whether a
    # later reset fires. No cell moves: `min != max` on both specimens, so the first reset
    # declines either way.
    imp.set_threshold(float(lo), float(hi), image_processor.NO_LUT_UPDATE)   # :1328

    # An undoable edit just performed: the slot set the way a filter sets it, *then* a
    # pixel actually changed (:1289-1294). Order matters — `Undo.setup` copies the
    # planes by reference, so setting up after the edit would record the edited state.
    Undo.setup(FILTER, imp)                                # :1289
    # `ip.get(0, 1)` is (x, y) and a numpy plane is [y, x] — so this is (1, 0), and
    # writing it the other way round would edit a different pixel and still produce a
    # plausible `edit=` term. It is the specimen's own values that catch it: A's (0,1)
    # is 18 and its (1,0) is 4.
    slice1 = imp.planes.plane(0, 0, 0)                     # a view, not a copy
    was = int(slice1[1, 0])                                # :1290
    now = (was + 1) % (256 if imp.bit_depth() == 8 else 65536)            # :1291
    slice1[1, 0] = now                                     # :1292
    imp.changes = True                                     # :1293

    # A clipboard, for `Edit > Paste` and `ij.plugin.Clipboard`'s six
    # (`command_effects.js:2232`, and #304 is what let this line exist here).
    # **After the pixel edit**, which is the reference's order and is observable: the ROI
    # is at 32,32 and the edited pixel is (0,1), so the crop is the same either way — but
    # a `copy` taken *before* `Undo.setup` would arm the slot with `Undo.FILTER` from the
    # copy rather than from the edit, and `undo=` is a pre-state term.
    imp.copy(False)                                        # :2232
    # `Undo` is untouched by `copy(false)`: the `Undo.setup` at `ImagePlus.java:2922` is
    # inside the `cut` arm. Asserted rather than assumed, because the term above is read
    # after this line and a `copy` that armed the slot would be invisible in it.
    assert _undo_name(Undo.what) == "FILTER", _undo_name(Undo.what)

    # The pre-state column's own format, which is **not** the observable's. `ovl`
    # here is `count:x,y,w,h` where `ovlStr` is `count;type:x,y,w,h` — the reference
    # writes this one by hand (`command_effects.js:1311-1316`) and the difference is
    # one semicolon and the Roi type. Derived from the live overlay rather than
    # written out, so the term still fails if the overlay is not there.
    ovl = imp.overlay[0]
    # `clip` is `WxH` here and `WxH:depth:digest` in the observable — two formats for one
    # state, and the reference writes this one by hand too (`command_effects.js:2251`).
    # Derived from the live clipboard for the `ovl` reason above: written out, the term
    # would agree with the column whether or not `imp.copy(False)` above ran.
    board = image_plus.clipboard
    clip = "none" if board is None else f"{board.width}x{board.height}"
    return (f"img={imp.width}x{imp.height}x{imp.stack_size()}:{imp.bit_depth()}bit"
            f" slice={imp.current_slice} mag={js_number(imp.win.mag)}"
            f" roi={ROI_X},{ROI_Y},{ROI_W},{ROI_H}"
            f" ovl={len(imp.overlay)}:{ovl.x},{ovl.y},{ovl.width},{ovl.height}"
            f" thr={lo}-{hi}"
            f" undo={_undo_name(Undo.what)} edit=0,1:{was}>{now}"
            f" chg={'1' if imp.changes else '0'}"
            # `rt` is the one term PyFiji has no state for — see the docstring; `clip`
            # was the other until #304. `wins` counts *image* windows here, which is a
            # third meaning of the word: the pre-state's `wins`, the observable's `wins`
            # key (`getNonImageTitles`) and `nwin` (`imageList.size()`) are all different.
            f" clip={clip} rt=none wins={len(WindowManager.images)}"
            f" file={redact(str(path))} wpos=reset")


def _undo_name(what):
    """`FILTER` as the pre-state column spells it. The reference writes the word where
    the `undo` observable key writes the number, so both spellings are needed."""
    from pyfiji.ij1 import undo

    for name in ("NOTHING", "FILTER", "TYPE_CONVERSION", "PASTE"):
        if getattr(undo, name) == what:
            return name
    return str(what)


def _write_specimen(path, arr, labels, display_range=None):
    """The specimen as an ij1-style TIFF stack, through **PyFiji's own `FileSaver`**.

    `command_effects.js:1964` is `new FileSaver(imp).saveAsTiffStack(p.file)`, and this is
    now the same call: the specimen is built as an `ImagePlus`, given the reference's own
    slice labels and — for B — its display range, and written by
    `ij1/file_saver.save_as_tiff_stack`. **The file on disk is Fiji's, byte for byte**:
    72,223 bytes digesting `249b9eb4` for A and 199,075 digesting `2a05a415` for B, which
    are `command-effects.tsv:69`'s own pre-state values for `s.tif`.

    **This went through `tifffile` until
    [#517](https://github.com/aseeber/PyFiji/issues/517), and the sentence that put it there
    had stopped being true two tickets after it was written.** It read *"`FileSaver`
    `.saveAsTiffStack` is what Fiji used, and PyFiji has no writer — ADR 0012 bought a
    reader"*, so it wrote the same *content* in tifffile's ImageJ mode and said in as many
    words that *"the bytes on disk are not Fiji's"*. [#89](
    https://github.com/aseeber/PyFiji/issues/89) built the TIFF arm and [#494](
    https://github.com/aseeber/PyFiji/issues/494) the six beside it; by then the claim was
    false and nothing re-asked it, because a docstring is not an oracle.

    **What it cost is every `files=` key in the reference.** A row whose cell records a
    file's length and digest could not be graded while the file it started from was a
    third party's — 400 little-endian bytes where Fiji's `o.tif` is 224 big-endian ones,
    and 72,832 where its `s.tif` is 72,223. `files` is not in `PRODUCED` and a whole-cell
    comparison therefore never asked; the rows that *write* were the ones paying for it.
    `File ▸ Save` is the first to be graded on it, and
    `tests/test_commands.py::test_save_writes_fijis_own_bytes_on_both_specimens` is where.

    `display_range` reaches `FileSaver.getDescriptionString`'s `min=`/`max=` lines through
    `ImagePlus.setDisplayRange`, which is where `FileOpener.setCalibration` reads it back
    (`:453-461`). Without it B reopens autoscaled — see `specimen_planes`.
    """
    on_path()
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ImagePlus

    # `buildSpecimenA`/`B` name the image `"s"` (`command_effects.js:1932`, `:1952`) and
    # `precondition` retitles the *reopened* one to `s.tif`. The title is in the file only
    # through `FileSaver.name`, which both path arms leave null, so this would agree either
    # way — written as ij1 wrote it so that a reader checking the mirror finds it.
    imp = ImagePlus.from_array("s", arr)
    imp.slice_labels = list(labels)
    if display_range is not None:
        imp.set_display_range(*display_range)              # :1955
    if not FileSaver(imp).save_as_tiff_stack(str(path)):   # :1964
        raise RuntimeError(f"could not save specimen {path}")   # :1965


def _write_other(path):
    """`o.tif`, the reference's **second** file in the working directory.

    `command_effects.js:2177` copies it into `W` beside `s.tif` on every reset, and
    `:1973-1979` is what built it: an 8x8 `ByteProcessor` whose (x, y) holds `x*8+y`, saved
    once and specimen-independent on purpose — *"`File > Open...` opening this must be the
    same operation on both passes"*. Written through PyFiji's own `FileSaver` here for
    `_write_specimen`'s reason, and it is the cheapest proof that the two encoders agree:
    **224 bytes digesting `ff14f723`**, which is the value `command-effects.tsv` carries for
    `o.tif` in the pre-state of every row that lists the directory. 64 pixels and an
    eleven-tag IFD, so a disagreement anywhere in the header shows up here first.

    **This was missing until [#334](https://github.com/aseeber/PyFiji/issues/334)**, and it
    was invisible until a row read the directory rather than a file in it. `File > Open Next`
    lists `W`, sorts it, and walks from the current image to the next name; with only `s.tif`
    staged, the walk wraps straight back onto itself and the row returns having done nothing
    — one arm short of the `YesNoCancelDialog` both reference specimens recorded. Every row
    before it took the working directory as a *place* and this one takes it as a *listing*.
    """
    on_path()
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.image_plus import ImagePlus

    arr = np.zeros((8, 8), np.uint8)
    for x in range(8):
        for y in range(8):
            arr[y, x] = x * 8 + y                  # command_effects.js:1976
    if not FileSaver(ImagePlus.from_array("o", arr)).save_as_tiff(str(path)):   # :1977
        raise RuntimeError(f"could not save {path}")


def _reopen(path):
    """`IJ.openImage(W + "/s.tif")` (`:1266`) — through PyFiji's own reader.

    The round trip is the point: the reference's specimen is a file ij1 authored *and
    reopened*, so anything the writer and reader disagree about is already inside
    Fiji's recorded digests. Reopening here rather than using the array in memory keeps
    that true on this side.
    """
    from pyfiji.ij1 import opener

    imp = opener.open_image(path)
    if imp is None:
        raise RuntimeError(f"could not reopen specimen {path}")
    return imp


PANES = {"counts": pane_counts, "origin": pane_origin, "mechanism": pane_mechanism,
         "dead": pane_dead, "tier": pane_tier, "pyfiji": pane_pyfiji,
         "backlog": pane_backlog, "tickets": pane_tickets, "keys": pane_keys}
#: `backlog` after `pyfiji`, because it is a slice of that pane's partition and reads better
#: below the totals it decomposes. Both boot PyFiji and `pyfiji_tree` is memoised, so the
#: second one costs nothing. `tickets` then re-keys `backlog`'s own rows under #142's unit, so
#: it sits directly below the groups it replaces — a reader sees the 77 groups and the 106
#: tickets in one scroll, which is the comparison #142's answer turns on.
ORDER = ["counts", "origin", "mechanism", "dead", "tier", "pyfiji", "backlog", "tickets",
         "keys"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="set the exit status from the two asymmetric assertions")
    ap.add_argument("--pane", choices=ORDER, action="append",
                    help="run only these panes (repeatable)")
    # Declared so `--help` lists it and a typo is an error; the value is read off `sys.argv`
    # at import instead, because `pyfiji_rows` has to apply it before `prefs.load()` and
    # `prefs.load` may run once per process. See `_IJPATH`.
    ap.add_argument("--ijpath", metavar="DIR",
                    help="build PyFiji's side against this install, as ij1's -ijpath does")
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
