"""Regenerate and check `src/pyfiji/fiji_bridge_rows.tsv` — the 106 rows Fiji's legacy
bridge adds, which no ij1 mechanism generates.

[The 103 rows no ij1 mechanism generates, as a measured table that says
so](https://github.com/aseeber/PyFiji/issues/71).

WHAT THIS TOOL IS FOR, AND WHY IT IS NOT A STALENESS GUARD
==========================================================
Every other reference here has a `--check` that fails when PyFiji and the committed table
disagree. That check is necessary and, for this table alone, **not sufficient** — because
the table and PyFiji can agree with each other while both disagree with the *install*,
which is exactly what an updater run produces. #71 named that third state as the
interesting one.

So `--check` has two halves and they answer different questions:

  * **`--check`** — the table is what `docs/wayfinder/command-inventory.tsv` measured.
    Reproducible on any checkout, no install needed. Catches a hand-edit.
  * **`--check --ijpath <install>`** — the **derivation**, and the answer to the third
    state. It covers **all 106 rows through two readers**, and they are two because the
    entries are two shapes. When the updater adds or removes a script or a plugin, this half
    goes red and the other half stays green.

    **That sentence was true of the readers' scope and false of their coverage until
    [#238](https://github.com/aseeber/PyFiji/issues/238)**, which is a distinction worth
    keeping: #199 wrote *"all 106 rows through two readers"* when the run reported 105, the
    54th script row being out of `derive`'s reach by a measured trade. Two readers addressing
    all 106 and 106 rows being read are different claims, and only the second is what a green
    `--check --ijpath` now means.

**54 rows name a file**, and the file's own location in the install implies the row's menu
path, so those are regenerated from the install's directories **and its class-path jars** by
`derive` below and compared row for row. **52 name a SciJava class**, and their oracle is the
install's own annotation index — `tools/scijava_index.py`, which owns that reader.

**This file said there was no second opinion to be had about those 52 anywhere in the
install, and that was wrong** — [#170](https://github.com/aseeber/PyFiji/issues/170) found it
and [#199](https://github.com/aseeber/PyFiji/issues/199) built the reader. Every jar carrying
SciJava plugins carries `META-INF/json/org.scijava.plugin.Plugin`, an index of one JSON object
per plugin holding the class **and** its menu path; read with a JSON parser these name **all
52** of these classes. The sweep that concluded otherwise matched `{[^{}]*}`, which cannot span
the nested `values` object, so 0 of its 2421 matches carried a `class` key and the assertion
built around it never ran.

**What that cost is measurable.** `smFRETAnalyzer-1.0.0-SNAPSHOT.jar` added three of these rows
on 2026-08-01 and no check reported it for three weeks: `install_drift.py` read `plugins.config`
and the jar has none, PyFiji does not read the index either, so the table and the tree agreed
with each other while both disagreed with the install — the third state named at the top of this
docstring, arriving in the one half said to have no oracle. That half now has one, and
`install_drift.py`'s third mechanism names the direction per row.

**49 of the 52 match character for character and the other 3 are ij1's doing, not drift.**
`File ▸ Import ▸ Image... ` and the two `File ▸ Export` rows carry a disambiguating trailing
space, because `Menus.getCommands()` is one flat table keyed by exact menu text and `Image...`
is already `File ▸ New`'s. The annotation is the input to that mechanism and cannot carry its
output, so `scijava_index.DISAMBIGUATED` names those three rather than trimming them —
trimming would merge five distinct commands into two. #199's costing said *nine* rows needed a
whitespace normalisation; there are none, and the nine were an artifact of the measurement's own
`replace(">", " > ")` over a flat path that already writes `" > "`.
"""
from __future__ import annotations

import argparse
import collections
import csv
import io
import os
import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
INVENTORY = ROOT / "docs" / "wayfinder" / "command-inventory.tsv"
TABLE = ROOT / "src" / "pyfiji" / "fiji_bridge_rows.tsv"

#: What the measurement holds, so a silent drift in any of these is a failure rather than
#: a smaller number. `rows` counts every line of the table including the separators and
#: the submenu titles the bridge creates; `leaves` is what lands in `paths_and_labels`.
#:
#: **Re-measured by [#170](https://github.com/aseeber/PyFiji/issues/170), and the movement is
#: the install rather than this tool**: `smFRETAnalyzer-1.0.0-SNAPSHOT.jar` went into
#: `plugins/` on 2026-08-01 at 22:01, ten hours after the walk `command-inventory.tsv` was
#: taken from, and #170's launch is the first that saw it. It adds `Plugins > smFRET` and
#: three `command:` rows, so `rows` 139->143, `leaves` 103->106, `command_rows` 49->52,
#: `submenus` 12->13, `parents` 37->38. `script_rows` and `separators` did not move, which
#: is the shape that says a SciJava command arrived and no script did. Three weeks unseen,
#: for the reason `DERIVATION` below now records.
EXPECTED = {
    "rows": 143,
    "leaves": 106,
    "separators": 24,
    "submenus": 13,
    "command_rows": 52,
    "script_rows": 54,
    "parents": 38,
    # **One of the 103 is generated by ij1 as well**, and it is the reason this table has
    # an `ij1` column rather than 103 rows to insert. `Plugins ▸ wrmtrck ▸ Stack
    # Deflicker` is on PyFiji's bar already, put there by `Menus.installUserPlugin` out
    # of `plugins/wrmtrck/Stack_Deflicker.class`
    # ([#69](https://github.com/aseeber/PyFiji/issues/69)'s two loose-class rows) — and
    # Fiji's bridge then overwrote its *command-table entry* with
    # `script:wrmtrck/Stack_Deflicker.java`, the sibling source file. So the row is ij1's
    # and the target is the bridge's, which is the one place this ticket's title —
    # *"rows no ij1 mechanism generates"* — is false.
    "also_ij1": 1,
}

#: The one bridge row **ij1's own mechanisms also generate**, so `fiji_bridge.install`
#: must not add it a second time. A literal rather than a derivation, because telling it
#: apart needs the built tree and this half of `--check` runs with no install;
#: `tests/test_bridge_rows.py` asserts PyFiji really does show it already, so the day that
#: stops being true a test says which premise moved rather than a duplicate appearing on
#: screen. See `EXPECTED["also_ij1"]` for what the row is.
ALSO_IJ1 = ("Plugins > wrmtrck > Stack Deflicker",)

#: The extensions SciJava's script service turns into a menu row, measured: every one of
#: the 54 script **files** has one of these and **`.txt` never appears** — 9 `.txt` files sit
#: in `plugins/` and none is a row, because `.txt` is a macro extension to ij1 and not a
#: scripting language to SciJava.
SCRIPT_EXTENSIONS = (".py", ".bsh", ".ijm", ".clj", ".js", ".rb", ".java")

#: The prefix a jar carries its scripts under, and **the one string the jar root's two
#: readers share** — `jar_candidates` searches a jar's raw bytes for it and `jar_scripts`
#: anchors a member name against it with `startswith`. Written once because a narrowing
#: applied to only one of them is the pre-test's one fatal failure: a needle stricter than
#: the prefix is a false *negative*, and a false negative is a row that silently stops
#: being checked. `tests/test_bridge_rows.py` asserts the two spellings are this constant.
JAR_SCRIPT_ROOT = "scripts/"

#: `tools/check_sweep.py` reads this (#228). One entry per comparison this `--check` can
#: decline, as `<tag>: <what is not compared, and what would restore it>`. A bare `--check`
#: verifies the committed table against `command-inventory.tsv` and stops there; the two halves
#: below -- `derive` and `command_derivation` -- are the install's, and both are skipped.
DECLINES = (
    "derive: both derivations against a real install's scripts and jars -- pass --ijpath",
)

#: **The derivation.** A script row's menu path is its file's own path, from one of three
#: roots, and this is measured rather than transcribed — SciJava's script service is not
#: ij1 source. Fitted to all 54 files and exact on every one:
#:
#:   * `plugins/Scripts/<A>/<B>/<Name>.ext`  ->  `<A> > <B> > <label>`
#:   * `plugins/<Dir>/<Name>.ext`            ->  `Plugins > <Dir> > <label>`
#:   * `{jars,plugins}/*.jar!/scripts/<A>/<Name>.ext`  ->  `<A> > <label>`
#:
#: **The three roots are 15, 37 and 2 files**, measured 2026-08-29 over the team's install by
#: [#238](https://github.com/aseeber/PyFiji/issues/238), and the last of those figures is a
#: correction: `pyfiji/fiji_bridge`'s docstring read *"38 under `plugins/<Dir>/` … and one
#: inside a jar"*, which counts `plugins/Correct_3D_Drift-1.0.6.jar`'s
#: `scripts/Plugins/Registration/Correct_3D_drift.py` as a `plugins/<Dir>/` file. It is not
#: one: the jar sits under `plugins/`, but the *file* is inside the archive and its menu path
#: comes from the jar's own `scripts/` prefix rather than from the directory the jar is in.
#: Classifying by where the jar lives instead of where the file lives is the whole reason the
#: jar root reads two roots and not one.
#:
#: with `_` -> space on **every** component and the real extension stripped. Two details
#: are load-bearing and both differ from `Menus.installMacro`'s rule, which #69
#: transcribed and which computes the same label for 22 of these rows:
#:
#:   * **the real extension, not fixed arithmetic.** ij1 takes three characters off a
#:     `.js`/`.py` and four off anything else, which is wrong for `.rb` (`Blobs Demo in
#:     Rub`) and for `.java` (`Stack Deflicker.`).
#:   * **no trim.** `Spirals_.ijm` is `Spirals ` on Fiji's bar, `chess_.py` is `chess `
#:     and `downsample_.js` is `downsample `. ij1's `.trim()` would eat all three, and
#:     that trailing space is why #69 reported those last two as *"on Fiji's bar nowhere"*.
#:
#: And the file's basename must contain `_`: all 54 files do, and `plugins/JRuby/imagej.rb` —
#: the one non-`.txt` script file that is not a row — does not.
#:
#: **This covers the 54 `script:` rows and not the 52 `command:` ones**, which is the split the
#: docstring above describes. The `command:` half has an install-side oracle, found by
#: [#170](https://github.com/aseeber/PyFiji/issues/170) and built by
#: [#199](https://github.com/aseeber/PyFiji/issues/199) as `tools/scijava_index.py`; it is a
#: different derivation over a different manifest, so it lives there rather than here and
#: `command_derivation` below is the call site.
DERIVATION = """plugins/Scripts/<path>, plugins/<path>, {jars,plugins}/*.jar!/scripts/<path>"""

#: **The `command:` half's derivation**, named beside the `script:` one so the split is legible
#: from the constants rather than only from the prose: a class's menu path is what its own jar's
#: `META-INF/json/org.scijava.plugin.Plugin` declares, under `org.scijava.MenuPath`'s rule.
COMMAND_DERIVATION = """<jar>!/META-INF/json/org.scijava.plugin.Plugin -> {class: menuPath}"""


#: **The language census, by FILE, with the row count printed beside it so neither figure can
#: be quoted as the other** ([#169](https://github.com/aseeber/PyFiji/issues/169)). One file is
#: one interpreter's work, so a *language* count answers "what mechanisms are owed" and belongs
#: on files; the row count answers "how many rows a user can click" and belongs on rows. They
#: differ by exactly two, and only on `.rb`: `Examples/Plasma_Cloud.rb` is the one script file
#: whose menu label is shared, so `Menus.getCommands()` — keyed by label — hands its entry to
#: the two `Help ▸ Examples ▸ … ▸ Plasma Cloud` rows as well, which are `addExample` rows and
#: not the bridge's at all. `ADR 0020:43`'s **16** is already this table's `.py` figure.
#:
#: `.ijm` is ij1's own macro interpreter and `.java` is a compiler, so the **foreign engines**
#: are the other five and total 44 files. Every one of these is asserted by `--check`.
LANGUAGE_FILES = {
    ".py": 16, ".bsh": 10, ".ijm": 9, ".js": 7, ".clj": 6, ".rb": 5, ".java": 1,
}
LANGUAGE_ROWS = dict(LANGUAGE_FILES, **{".rb": 7})
#: The two extensions that are not a foreign scripting engine: ij1's own macro interpreter and
#: a compiler. Named rather than subtracted, because "foreign total" is otherwise a number
#: whose derivation lives in whoever quoted it.
NOT_A_FOREIGN_ENGINE = (".ijm", ".java")


def extension_of(entry):
    """The extension of a `script:` entry, lower-cased. `os.path.splitext` and not a `rsplit`,
    so `Manual_Threshold....js` — which really has four dots — answers `.js`."""
    return os.path.splitext(entry)[1].lower()


def language_census(table, inv=None):
    """`{extension: (files, rows)}` — the two denominators, side by side.

    **files** is one per distinct `script:` entry in the bridge's own table, which is one per
    script file in the install; **rows** is one per inventory row whose table entry is that
    file. `sends` in `tools/command_survey.py` is the reason they can differ: the inventory's
    `entry` column is a lookup under the row's **label**, and two `addExample` rows share a
    label with a bridge row.
    """
    files = collections.Counter(extension_of(r["entry"]) for r in table
                                if r["entry"].startswith("script:"))
    rows_ = collections.Counter(extension_of(r["entry"]) for r in (inv or inventory())
                                if r["entry"].startswith("script:"))
    return {e: (files[e], rows_[e]) for e in sorted(set(files) | set(rows_))}


def render_census(census):
    """The census as printed lines, so `--check` and the report say the same thing."""
    out = ["  language        files  rows"]
    for ext, (f, r) in sorted(census.items(), key=lambda kv: (-kv[1][0], kv[0])):
        flag = "" if ext not in NOT_A_FOREIGN_ENGINE else "   (not a foreign engine)"
        out.append(f"  {ext!s:<14} {f:5d} {r:5d}{flag}")
    foreign = sum(f for e, (f, _r) in census.items() if e not in NOT_A_FOREIGN_ENGINE)
    total_f = sum(f for f, _r in census.values())
    total_r = sum(r for _f, r in census.values())
    out.append(f"  {'all'!s:<14} {total_f:5d} {total_r:5d}")
    out.append(f"  {foreign} foreign-engine files over {len(census) - len(NOT_A_FOREIGN_ENGINE)} languages; the {total_r}-row figure is the same "
               f"files counted per menu row")
    return out


def inventory():
    """`command-inventory.tsv`, menu bar only, in the order Fiji draws it.

    `QUOTE_NONE` for the reason `tests/test_menus.py` gives: Python's csv reader would
    strip the leading `"` off every `props_value`.
    """
    with open(INVENTORY, encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                if r["menu"] != "<popup>"]


def is_bridge(row):
    """A row the bridge added. **`generator == "scijava"` and not the entry's shape.**

    Two rows whose *entry* is `script:` are not the bridge's: `Help ▸ Examples ▸
    JavaScript ▸ Plasma Cloud` and its `Java` sibling are two of
    [#70](https://github.com/aseeber/PyFiji/issues/70)'s 85 `addExample` rows, and they
    carry `script:Examples/Plasma_Cloud.rb` only because `Menus.getCommands()` is keyed
    by **label** and `Plugins ▸ Examples ▸ Plasma Cloud` has the same one. So the
    `script:` population is 56 entries over 54 bridge rows, which is the discrepancy
    [#67](https://github.com/aseeber/PyFiji/issues/67) predicted and the reason this
    predicate asks the generator.
    """
    return row["generator"] == "scijava"


def rows(inv=None):
    """The table: every bridge row, plus the separators and submenu titles it needs.

    `inv` overrides the measurement, and it exists for one reason: the separator test
    below is **true of all 24 blocks on this install**, so no real input can tell
    `if prev and prev[0]["kind"] == "separator"` from `if prev`. Mutation testing found
    exactly that. Unlike the two guards this ticket deleted, the line is not unreachable —
    it guards against a *different install*, where the row before a block might be a real
    one — so `tests/test_bridge_rows.py` feeds it a synthetic inventory instead, which is
    the difference between a line that cannot matter and a line nothing had tested.

    A bridge block is a **contiguous suffix** of its submenu — measured on all 32 parents
    — so a row is emitted for the separator that opens the block and the table can be
    replayed by appending. The trailing separator is the bridge's own: PyFiji's
    `Plugins ▸ Utilities` ends at `Reset...` where Fiji's has one more row.
    """
    inv = inventory() if inv is None else inv
    bridge_paths = {r["path"] for r in inv if is_bridge(r)}
    # a submenu is the bridge's if it is not on PyFiji's tree and every row under it is
    # the bridge's -- which is how `Plugins ▸ Debug` and `Image ▸ Axes` are told apart
    # from `Plugins ▸ Utilities`, whose bridge rows hang off an ij1 submenu.
    kids = collections.defaultdict(list)
    for r in inv:
        kids[r["path"].rsplit(" > ", 1)[0]].append(r)
    submenu_paths = {r["path"] for r in inv if r["kind"] == "submenu"
                     and all(is_bridge(k) or k["path"] in bridge_paths
                             or (k["kind"] == "submenu" and k["path"] in bridge_paths)
                             for k in kids[r["path"]])
                     and kids[r["path"]]}
    # close it upward: a submenu all of whose children are the bridge's is the bridge's,
    # and then it counts as a bridge child of *its* parent. Two levels occur
    # (`Plugins ▸ Labkit ▸ Macro Recordable`), so iterate to a fixed point.
    while True:
        grown = {r["path"] for r in inv if r["kind"] == "submenu" and kids[r["path"]]
                 and all(is_bridge(k) or k["path"] in submenu_paths
                         for k in kids[r["path"]])}
        if grown == submenu_paths:
            break
        submenu_paths = grown
    mine = bridge_paths | submenu_paths

    out = []
    seen_parent = set()
    for r in inv:
        parent = r["path"].rsplit(" > ", 1)[0]
        if r["path"] not in mine:
            continue
        # the separator that opens this parent's block, emitted once, read out of the
        # measurement rather than assumed: it is the row before the block's first row.
        if parent not in seen_parent:
            seen_parent.add(parent)
            # **No `idx > 0` guard, and that is a deletion rather than an omission.** One
            # was here and mutation testing found it could not change an answer: at index
            # 0 the lookup below simply finds no row with index -1, so `prev` is empty and
            # nothing is appended — which is the same outcome the guard produced, by the
            # same line. `CONTEXT.md`'s thirty-ninth caution says name a redundant line
            # rather than assert it; here the line is PyFiji's own invention rather than
            # ij1's, so it goes instead.
            prev = [k for k in kids[parent] if int(k["idx"]) == int(r["idx"]) - 1]
            if prev and prev[0]["kind"] == "separator":
                out.append({"parent": parent, "kind": "separator",
                            "label": "-", "entry": "", "ij1": ""})
        out.append({"parent": parent,
                    "kind": "submenu" if r["kind"] == "submenu" else "item",
                    "label": r["label"], "entry": r["entry"],
                    "ij1": "yes" if r["path"] in ALSO_IJ1 else ""})
    return out


# ---------------------------------------------------------------------------
# the derivation -- the half of `--check` that can see the install
# ---------------------------------------------------------------------------
def label_of(basename):
    """`<Name>_<More>.ext` -> `Name More`. See `DERIVATION`: the real extension, no trim."""
    stem = basename.rsplit(".", 1)[0] if "." in basename else basename
    return stem.replace("_", " ")


def class_path_jars(ijpath):
    """The jars SciJava's own class loader reads resources out of: `jars/` then `plugins/`.

    **`scijava_index.class_path`'s population, borrowed rather than restated.** The two
    halves of this file's install-side check read two different resources out of the *same*
    class path — `META-INF/json/org.scijava.plugin.Plugin` for the `command:` rows and
    `scripts/` for these — so which jars are on it is one fact with one owner, and ADR 0017's
    #76 addendum is where that population was decided (`ClassLoader.getResources` over both
    roots, which is why it is neither `rglob` nor `plugins/` alone).
    """
    import scijava_index

    return scijava_index.class_path(ijpath)


def jar_candidates(ijpath):
    """The class-path jars whose **raw bytes** contain `JAR_SCRIPT_ROOT`, unconfirmed.

    A zip stores every member's name literally in its local header and again in the central
    directory, so a jar carrying a member under `scripts/` **must** contain those bytes: the
    pre-test can produce a false positive and cannot produce a false negative. That asymmetry
    is the whole licence for it — a false positive costs the zip open that disproves it, and
    `jar_scripts` is where it is disproved.
    """
    needle = JAR_SCRIPT_ROOT.encode("utf-8")
    out = []
    for jar in class_path_jars(ijpath):
        try:
            with open(jar, "rb") as fh:
                if needle not in fh.read():
                    continue
        except OSError:
            # **A jar this cannot open is not a candidate, and the other spelling — passing
            # it forward to `jar_scripts` — is an equivalent mutant rather than a safer
            # choice.** `zipfile.ZipFile` opens the same path by the same call, so a jar that
            # raises here raises there too and reaches no row either way; what it would
            # change is `--jar-sweep`'s arithmetic, where the jar would be counted as a
            # candidate the confirm disproved, which is what a *false positive* means and
            # this is not one. Recorded rather than tested, per #157: a mutation pass found
            # both spellings green (#238's mutant 2), and no portable fixture makes `open`
            # fail where `ZipFile` would not.
            continue
        out.append(jar)
    return out


def jar_scripts(ijpath):
    """`{jar: [member]}` — the candidates whose archive really carries scripts, confirmed.

    The `startswith` is what turns the pre-test's substring match back into a prefix match,
    and it is the reason a nested `scripts/` directory is rejected rather than read.
    """
    out = {}
    for jar in jar_candidates(ijpath):
        try:
            z = zipfile.ZipFile(jar)
        except Exception:
            continue
        with z:
            names = [n for n in z.namelist()
                     if n.startswith(JAR_SCRIPT_ROOT) and not n.endswith("/")]
        if names:
            out[jar] = names
    return out


def derive(ijpath):
    """Every script row the install itself implies: `{menu path: script: entry}`.

    Three roots, and the jar root reads **both** class-path jar directories through a
    `bytes.find` pre-test. That was `plugins/*.jar` alone until
    [#238](https://github.com/aseeber/PyFiji/issues/238), on a measured trade that no longer
    holds, and the paragraph it replaces is worth stating so the correction is legible: it
    said *sweeping all 576 jars costs 1323 ms against 13 ms for the two directory roots, and
    buys exactly one further row.* The row is right and the price was `zipfile`'s, not the
    question's.

    **Re-measured 2026-08-29 on the team's install, and reproducible with `--jar-sweep
    --ijpath`** — which is why these are figures rather than a claim. Each is a best of three
    on a warm cache over 531 class-path jars totalling 303 MB, and the spread is across four
    runs of the flag, because a timing is the one number in this repo that cannot have an
    oracle and a single reading would hide that:

      * reading every candidate's bytes and testing for `JAR_SCRIPT_ROOT` — **227-244 ms**;
        the `zipfile` opens that confirm the survivors are a further **2 ms**, and the whole
        walk timed as one is **237-244 ms**.
      * `zipfile` over the same 531 — **602-618 ms**; over all 579 jars the install holds —
        **774 ms**.
      * the shape this replaces, `zipfile` over `plugins/*.jar` alone — **33 ms**.

    So reaching `jars/` costs **about 200 ms more than the 33 ms this walk used to spend**,
    not the 1310 ms the old paragraph priced it at, and the widened walk is *cheaper* than
    opening the same two roots' zips at 602-618 ms. ADR 0017 budgeted 46 ms for reading the
    whole tree; this walk is an instrument rather than a startup path, and `--check --ijpath`
    is its only caller.

    **The 1323 ms is not recoverable, and the tree is not what changed.** Its *576* is this
    same install — map #140 reconciles the four jar populations, and 576 is `rglob`'s 579 less
    `retro/`'s three — so the same naive sweep over the same jars prices at about 770 ms here
    against the 1323 ms recorded. Whether the gap is a cold cache, a different disk or a
    machine under load cannot be settled now, which is exactly the argument for a flag that
    re-takes a measurement over a paragraph that remembers one: a duration is the one figure
    in this repo that nothing can go red about.

    It is the same trick a third time — ADR 0017's #76 addendum for `plugins.config`, and
    `scijava_index.index_jars` for the annotation index — and it buys the **54th** script
    row, `jars/imagej-legacy-1.2.0.jar`'s `Image ▸ Adjust ▸ Manual Threshold...`, so nothing
    is out of the derivation's reach any more.

    **The trade's own cost is one false positive and it is a real jar, not a hypothetical**:
    `plugins/bigwarp_fiji-7.0.7.jar` holds a directory member named `bigwarp/scripts/`, whose
    bytes answer the substring test and whose name fails `jar_scripts`' `startswith`. Three
    candidates, two carrying, one disproved — and the confirm step over all three is the 2 ms
    above, so the false positive is inside the rounding of the walk it is a cost of.

    **No menu path is produced by two roots on this install** — 15 + 37 + 2 files give 54
    distinct paths — so the `found[...] = ...` overwrite below has never had to choose, and
    `tests/test_bridge_rows.py` measures that rather than assuming it.
    """
    app = pathlib.Path(ijpath)
    found = {}

    def take(rel, root_is_menu_path):
        parts = rel.split("/")
        base = parts[-1]
        if not base.endswith(SCRIPT_EXTENSIONS) or "_" not in base:
            return
        dirs = [d.replace("_", " ") for d in parts[:-1]]
        lead = [] if root_is_menu_path else ["Plugins"]
        found[" > ".join([*(lead + dirs), label_of(base)])] = "script:" + rel

    scripts_root = app / "plugins" / "Scripts"
    for dirpath, _dirs, files in os.walk(scripts_root):
        for f in files:
            take(os.path.relpath(os.path.join(dirpath, f),
                                 scripts_root).replace(os.sep, "/"), True)
    plugins_root = app / "plugins"
    for dirpath, _dirs, files in os.walk(plugins_root):
        if pathlib.Path(dirpath) == scripts_root or scripts_root in pathlib.Path(dirpath).parents:
            continue
        for f in files:
            take(os.path.relpath(os.path.join(dirpath, f),
                                 plugins_root).replace(os.sep, "/"), False)
    # `sorted` is for a reproducible walk and **nothing else**, which a mutation pass had to
    # say out loud (#238's mutant 12 survives and is equivalent): the value `take` writes is
    # `"script:" + rel`, naming the file's path *inside* the archive and never the archive,
    # so two jars carrying the same member produce byte-identical entries and the overwrite
    # is a no-op by construction. The order cannot decide an answer here even in principle.
    for _jar, names in sorted(jar_scripts(ijpath).items()):
        for n in names:
            take(n[len(JAR_SCRIPT_ROOT):], True)
    return found


def command_derivation(ijpath, table):
    """The `command:` half of the install-side check: `(covered, findings)`.

    `COMMAND_DERIVATION`'s call site. The table's own 52 `command:` entries against what the
    install's annotation indexes declare for those classes — `tools/scijava_index.py` owns
    the reader and `agrees` owns the one allowance, ij1's disambiguating trailing space.

    Returns the number of rows the index could speak for, so `--check` can print a coverage
    figure rather than a bare pass: a derivation that silently spoke for 3 rows and passed
    would read exactly like one that spoke for 52.
    """
    import scijava_index

    declared = scijava_index.menu_paths(ijpath)
    want = {r["entry"][len("command:"):]: r["parent"] + " > " + r["label"]
            for r in table if r["entry"].startswith("command:")}
    findings, covered = [], 0
    for klass in sorted(want):
        if klass not in declared:
            findings.append(f"    no index on the class path names {klass}, whose row the table "
                            f"has at {want[klass]!r}")
            continue
        covered += 1
        if not scijava_index.agrees(declared[klass], want[klass]):
            findings.append(f"    {klass}: table {want[klass]!r}, the install's own index {declared[klass]!r}")
    return covered, findings


def jar_sweep_report(ijpath, repeats=3):
    """`(lines, ok)` — the jar root's trade, re-taken rather than quoted.

    `derive`'s docstring carries four timings, and a timing is the one kind of number this
    repo cannot give an oracle: it is a fact about a disk on a day. So it gets the next best
    thing — the measurement is a flag, and anyone who doubts the paragraph runs it. What this
    *can* check is the half that is not a timing: the pre-test and the naive `zipfile` sweep
    must name the same jars, and `ok` is false when they do not.

    Best of `repeats`, because the interesting comparison is between two warm reads and a
    cold first read would price whichever ran first.
    """
    import time

    jars = class_path_jars(ijpath)

    def clock(fn):
        best, out = None, None
        for _ in range(repeats):
            t = time.perf_counter()
            out = fn()
            dt = (time.perf_counter() - t) * 1000
            best = dt if best is None else min(best, dt)
        return best, out

    def naive():
        hits = {}
        for jar in jars:
            try:
                z = zipfile.ZipFile(jar)
            except Exception:
                continue
            with z:
                names = [n for n in z.namelist()
                         if n.startswith(JAR_SCRIPT_ROOT) and not n.endswith("/")]
            if names:
                hits[jar] = names
        return hits

    def confirm():
        # the confirm step alone, over candidates already in hand -- **timed directly and
        # not as `both - pre`**, because each figure is its own minimum over `repeats` and
        # subtracting two minima taken from different runs can and did print a negative
        # duration. A derived number that can be negative is not a measurement.
        out = {}
        for jar in candidates:
            try:
                z = zipfile.ZipFile(jar)
            except Exception:
                continue
            with z:
                names = [n for n in z.namelist()
                         if n.startswith(JAR_SCRIPT_ROOT) and not n.endswith("/")]
            if names:
                out[jar] = names
        return out

    pre_ms, candidates = clock(lambda: jar_candidates(ijpath))
    confirm_ms, _ = clock(confirm)
    both_ms, carrying = clock(lambda: jar_scripts(ijpath))
    naive_ms, by_zip = clock(naive)
    size = sum(j.stat().st_size for j in jars) / 1e6

    ok = sorted(carrying) == sorted(by_zip) and all(
        carrying[j] == by_zip[j] for j in carrying)
    lines = [
        f"the jar root's trade, re-measured (best of {repeats}, {len(jars)} class-path jars over {size:.0f} MB)",
        f"  bytes pre-test over the class path        {pre_ms:7.1f} ms  -> {len(candidates)} candidate(s)",
        f"  the zipfile opens that confirm them       {confirm_ms:7.1f} ms  -> {len(carrying)} carrying scripts/",
        f"  both together, timed as one walk          {both_ms:7.1f} ms  -> {len(carrying)} carrying scripts/",
        f"  zipfile over the same class path          {naive_ms:7.1f} ms  -> {len(by_zip)} carrying scripts/",
        f"  the two readers agree: {('yes' if ok else 'NO')}",
    ]
    for jar in candidates:
        lines.append(f"    {os.path.basename(str(jar))!s:<46} {(f'{len(carrying[jar])} member(s)' if jar in carrying else 'disproved by the zip open -- a nested scripts/')}")
    if not ok:
        lines.append(f"    the pre-test lost a jar the zipfile sweep found: {sorted(str(j) for j in set(by_zip) - set(carrying))}")
    return lines, ok


# ---------------------------------------------------------------------------
def render(table):
    out = io.StringIO()
    out.write("# src/pyfiji/fiji_bridge_rows.tsv -- the 103 menu rows Fiji's legacy\n")
    out.write("# bridge adds, which no ij1 mechanism generates. MEASURED, from one\n")
    out.write("# install, at Fiji 2.14.0 / ij1 1.54p; see pyfiji/fiji_bridge.py on what\n")
    out.write("# kind of measured that is. Regenerate with tools/bridge_rows.py.\n")
    out.write("#\n")
    out.write("# `ij1` marks the one row ij1's own mechanisms generate as well, which\n")
    out.write("# install() therefore skips. Labels may end in a significant space --\n")
    out.write("# `Spirals `, `chess `, `downsample ` -- so nothing here may be stripped.\n")
    out.write("parent\tkind\tlabel\tentry\tij1\n")
    for r in table:
        out.write(f"{r['parent']}\t{r['kind']}\t{r['label']}\t{r['entry']}\t{r['ij1']}\n")
    return out.getvalue()


def counts(table):
    return {
        "rows": len(table),
        "leaves": sum(1 for r in table if r["kind"] == "item"),
        "separators": sum(1 for r in table if r["kind"] == "separator"),
        "submenus": sum(1 for r in table if r["kind"] == "submenu"),
        "command_rows": sum(1 for r in table if r["entry"].startswith("command:")),
        "script_rows": sum(1 for r in table if r["entry"].startswith("script:")),
        "parents": len({r["parent"] for r in table}),
        "also_ij1": sum(1 for r in table if r["ij1"]),
    }


def findings(got: dict, census: dict, committed: str | None = None,
             measured: str | None = None, expected: dict | None = None,
             language_files: dict | None = None,
             language_rows: dict | None = None) -> list[str]:
    """What the offline half of `--check` fails on, tagged per clause (#214).

    The three pinned populations are arguments rather than the module constants for the
    reason `scijava_index` records: a figure taken over the committed table trips on any
    synthetic fixture, so without injecting them no other clause could be planted alone.
    The install half stays in `main()` -- it needs an `--ijpath`, and a clause behind one
    returns no verdict in a checkout with no Fiji.
    """
    expected = EXPECTED if expected is None else expected
    language_files = LANGUAGE_FILES if language_files is None else language_files
    language_rows = LANGUAGE_ROWS if language_rows is None else language_rows
    bad: list[str] = []
    for key, want in expected.items():
        if got.get(key) != want:
            bad.append(f"counts: {key}: {got.get(key)} against {want}")
    for ext, (files, rws) in census.items():
        pinned = (language_files.get(ext), language_rows.get(ext))
        if (files, rws) != pinned:
            bad.append(f"language: {ext}: {files} file(s) over {rws} row(s), "
                       f"against {pinned[0]} over {pinned[1]}")
    for ext in sorted(set(language_files) - set(census)):
        bad.append(f"vanished: {ext}: no script row has this extension any more")
    if committed is not None and measured is not None and committed != measured:
        bad.append("table: the committed table is not what command-inventory.tsv measures")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="compare the committed table against the measurement, and "
                         "with --ijpath also against the install's own directories")
    ap.add_argument("--ijpath", help="an install to run the derivation against")
    ap.add_argument("--jar-sweep", action="store_true",
                    help="re-take the jar root's trade against --ijpath: the bytes pre-test "
                         "and the naive zipfile sweep, timed, with their answers compared")
    args = ap.parse_args(argv)

    if args.jar_sweep:
        if not args.ijpath or not os.path.isdir(args.ijpath or ""):
            print("--jar-sweep needs an install: pass --ijpath")
            return 1
        lines, ok = jar_sweep_report(args.ijpath)
        print(*lines, sep="\n")
        return 0 if ok else 1

    table = rows()
    got = counts(table)
    census = language_census(table)
    bad = findings(got, census)
    if bad:
        print("the measurement no longer holds:")
        for b in bad:
            print("   ", b)
        return 1

    text = render(table)
    if not args.check:
        with open(TABLE, "w", encoding="utf-8", newline="") as _fh:
            _fh.write(text)
        print(f"wrote {TABLE.relative_to(ROOT)}, {got['rows']} rows")
        return 0

    # `newline=""`, so a CRLF checkout is a difference rather than being normalised away
    # — the same reason `.gitattributes` marks this file `-text`.
    if TABLE.exists():
        with open(TABLE, encoding="utf-8", newline="") as _fh:
            have = _fh.read()
    else:
        have = ""
    stale = findings(got, census, committed=have, measured=text)
    if stale:
        print(*stale, sep="\n")
        h, t = have.splitlines(), text.splitlines()
        for i in range(max(len(h), len(t))):
            a = h[i] if i < len(h) else "(missing)"
            b = t[i] if i < len(t) else "(extra)"
            if a != b:
                print(f"   line {i + 1}\n     committed {a!r}\n     measured  {b!r}")
                break
        return 1

    if not args.ijpath:
        print(f"DECLINED derive: the committed table is command-inventory.tsv's own, {got['rows']} rows "
              f"({got['leaves']} leaves); pass --ijpath to run the derivation")
        print(*render_census(census), sep="\n")
        return 0

    if not os.path.isdir(args.ijpath):
        print(f"no install at {args.ijpath}")
        return 1
    want = {r["parent"] + " > " + r["label"]: r["entry"]
            for r in table if r["entry"].startswith("script:")}
    derived = derive(args.ijpath)
    invented = sorted(set(derived) - set(want))
    absent = sorted(set(want) - set(derived))
    wrong = sorted(p for p in set(want) & set(derived) if want[p] != derived[p])
    # **`OUT_OF_REACH` is gone, and it held one row** — `Image ▸ Adjust ▸ Manual Threshold...`,
    # inside `jars/imagej-legacy-1.2.0.jar`, excluded by a trade whose price was `zipfile`'s
    # rather than the question's. #238 widened `derive` to reach it, so the filter that used to
    # drop it from `absent` has nothing left to drop and an exemption nobody can name is worse
    # than none.
    covered, command_bad = command_derivation(args.ijpath, table)
    if invented or absent or wrong or command_bad:
        print("the table and the install disagree:")
        for p in invented:
            print("    the install has a script row the table does not:", p)
        for p in absent:
            print("    the table has a script row the install does not:", p)
        for p in wrong:
            print(f"    {p}: table {want[p]}, install {derived[p]}")
        for line in command_bad:
            print(line)
        return 1
    # **Both halves, and the coverage said out loud** (#199). This line read *"53 of its 54
    # script rows"* and stopped there, so the 52 `command:` rows were absent from a message
    # that looked complete — which is the shape of the three weeks #170 cost.
    #
    # **The block that named the residue is gone with `OUT_OF_REACH`, and it went because
    # emptying that list made it unreachable rather than merely empty** (#238). Reaching this
    # line means the `EXPECTED` comparison above passed, so `script_rows + command_rows`
    # is `leaves` by arithmetic; `want` is those `script_rows` and a shortfall in `covered`
    # has already returned 1 through `command_bad`. So `scripts + covered != leaves` could not
    # be true here. `CONTEXT.md`'s thirty-ninth caution and #156's rule: name a line that
    # cannot fire rather than leave it looking like a guard.
    # `tests/test_bridge_rows.py` holds the identity, which is where a third entry shape
    # would break it.
    scripts = len(want)
    print(f"the committed table is command-inventory.tsv's own, {got['rows']} rows ({got['leaves']} leaves), and "
          f"all {scripts + covered} of its {got['leaves']} leaves are the install's own: {scripts} script rows from its directories "
          f"and jars, {covered} command rows from its annotation index")
    print(*render_census(census), sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
