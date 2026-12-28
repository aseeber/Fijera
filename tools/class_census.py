"""ij1's class hierarchy, read out of the jar's own bytes, so a count *about ij1* has an oracle.

    python tools/class_census.py                          # the report
    python tools/class_census.py --check                   # offline: the pinned claims
    python tools/class_census.py --check --ijpath <inst>   # and the provenance proofs (~20 s)
    python tools/class_census.py --write --ijpath <inst>   # regenerate the asset

[#152](https://github.com/aseeber/PyFiji/issues/152) collected six committed claims the
frontier survey found wrong. Two of the six are not about this repository at all:

* **"ij1 has ~40 `Roi` subclasses."** It has **eleven**. Four documents were named in the
  ticket; the sweep found **eight**.
* **"the inventory's `iface` column identifies a frame row."** It does not:
  `ij.plugin.frame.PlugInDialog` is a second frame base class and its rows file as plain
  `PlugIn`.

`CONTEXT.md` already records the asymmetry those two share, for refusals rather than counts:
*"Nothing catches a gap that names a branch ij1 never takes, because the claim is about the
fidelity target and not about this repository."* A claim about **ij1's shape** has no oracle
inside PyFiji, so it can only ever be re-read by hand — and four files agreeing with each
other while disagreeing with the jar is what that looks like after a year.

The jar is the oracle, it is 469 classes, and reading it needs no JVM. That is this tool.

WHY THERE IS NO GENERAL PROSE-COUNT CHECK, MEASURED
===================================================
#152 asked for a mechanical check on **prose count claims** — a number in a docstring that a
live value contradicts — *"or state plainly why it cannot be mechanical."* It cannot, and the
number is the argument.

The tightest honest rule available is *a number inside the `#:` comment block that **owns** a
module-level sized collection, compared against its live `len()`* — no proximity across files,
no curated name list. Over `src/` and `tools/` that rule finds **132 owning blocks and 710
disagreements, of which 2 are real.** The other 708 are numbers that are not counts of
anything: RGB triples (`(0,120,215)`), pixel widths (`609`), ADR and issue numbers (`0001`,
`109`), and the ordinary English *"one tuple"*, *"all three"*. That is 0.3% signal, which is
`claim_audit.py`'s own stated failure mode arriving with a measurement: *"a check that flags
them all reports thousands of findings and gets switched off, which is worse than no check."*

**And one of the 710 shows the rule cannot be tightened into correctness.**
`fiji_hooks.py:137` says *"`MenuRefresher.overrideCommands`' three label-to-class pairs"* over
a block that binds `PLUG_IN_INSTALLER` (one pair) **and** `OVERRIDES` (two). The count is
right; it is the count of their union, and no `len()` in the file equals it. A rule sharp
enough to keep that one has already given up on reading which noun the number counts.

WHAT REPLACES IT, AND WHY THIS SHAPE SURVIVES THE MEASUREMENT
=============================================================
> **Do not scan prose for numbers. Pin the number, and check the sites you authored for it.**

`CLAIMS` below is a small authored table: a claim's name, the expression over the census that
answers it, its value, and **every site that quotes it**. `--check` recomputes the expression
from the committed census, compares it against the pinned value, and then asserts each cited
site still spells that value. There is no scanning and no heuristic, so there are no false
positives — the population is the sites an author wrote down.

The cost is honest and is the point: quoting one of these numbers in a ninth place without
adding a line here means the ninth place is unchecked, and `docs/wayfinder/the-stale-count.md`
says so where a reader meets it. This is the same authored-membership shape ADR 0018 §2 took
for `executer.NO_FAITHFUL_FORM`, for the same reason: **when no property decides membership,
the table is written and both directions are asserted.**

WHY THE BYTES, AND NOT THE SOURCE, AND NOT A JVM
================================================
* **Not the source.** The modules here cite `Roi.java:51-52`, so a source tree exists on
  somebody's disk — but it is not committed and its line numbers are not a hierarchy. A
  `extends` keyword is also the wrong oracle for an *indirect* subclass: five of `Roi`'s
  eleven reach it through `PolygonRoi` or `Line`, and a grep for `extends Roi` finds six.
* **Not a JVM.** `tools/command_inventory.js` answers the same kind of question with
  `Class.isAssignableFrom` and needs a running Fiji to do it — one of the 29 instruments
  `tools/fiji_locks.py --census` books a session for. A class file's `super_class` and
  `interfaces` are two `u2` arrays behind the constant pool; parsing them is fifty lines and
  runs in a pre-commit hook. So `--check` is offline and the census is a provenance proof,
  which is `tools/jar_plugins.py`'s split.

WHAT `--check` ASSERTS, IN TWO TIERS
====================================
**Offline** — every `CLAIMS` expression against the committed census, and every cited site
against the pinned value. This is the tier the hook runs, and it is the one that catches a
number going stale, because a number goes stale when the *claim* moves, not when the jar does.

**With `--ijpath`** — the committed census rebuilt from that install's `ij-1.54p.jar` and
compared byte for byte, **and** the inventory's two derivable columns rebuilt from the whole
classpath. This is provenance, not staleness: it establishes that the numbers this repo
asserts came out of a jar rather than out of a docstring. Two things make it fail honestly
rather than mysteriously — the jar's release is in the asset's own name, and `ADR 0005` pins
the spec at **1.54p**, so a mismatch is either a release bump (in which case the pinned claims
are *supposed* to go red and the prose gets re-read) or a parse bug.

THE SECOND PROVENANCE PROOF: THE INVENTORY'S `iface` AND `super` COLUMNS
=======================================================================
`docs/wayfinder/command-inventory.tsv` carries two columns that are pure functions of the
install's class bytes, and until [#200](https://github.com/aseeber/PyFiji/issues/200) nothing
asserted a single cell of either. `command_inventory.js`'s `classify` computes them in a
running Fiji — `iface` is the first `IFACE_NAMES` entry `isAssignableFrom` accepts, `super` is
one `getSuperclass()` — and both answers are in the jars on disk. So `--check --ijpath`
rebuilds them off `scan_install`: every jar under `jars/` and `plugins/`, and every row
carrying a resolved class compared. Read the populations off `install_jars`, `scan_install`
and `resolved_rows`; on this desktop the parse is about twenty seconds.

**Why the whole classpath and not `ij-1.54p.jar`.** The inventory covers Fiji's whole menu bar
and not just its ij1-labelled rows, so **most of the classes it resolves are not ij1's** — read
the split off `resolved_rows` against `load(ASSET)`, and `tests/test_class_census.py` asserts
the majority rather than the figure. A jar-only oracle would therefore answer for a minority
and *skip* the rest without a word, which is the failure mode a provenance proof exists to make
impossible; the `ABSENT` clause is what makes it loud. Those rows are also the whole reason
this tier costs twenty seconds and not one.

**It is a staleness and provenance proof, not a correctness one**, and conflating those is
`CONTEXT.md`'s hundred-and-fifteenth caution. It reads the same `INVENTORY_BASES` the
generator does, so it answers *"is the committed column this install's own?"* and **a wrong
list still passes it**. `derive_bases` answers the other question — *"is the list right?"* —
and it **cannot be asked here**: over the whole classpath that same predicate returns
twenty-six names rather than six, because a third-party plugin base class satisfies it too
(`fiji.tool.AbstractTool`, `mpicbg.ij.InteractiveMapping`, `Sync_Windows`). Read it off
`derive_bases(scan_install(...)[0])` to see it. So the two readings do not share a key: one is
the authored list over the install, the other is the census over ij1's jar alone.

`origin` IS THE THIRD SUCH COLUMN, AND IT IS EXCLUDED FOR A MEASURED REASON
--------------------------------------------------------------------------
`classify` computes `origin` off the same class object and it cannot be reproduced from bytes:
`getProtectionDomain().getCodeSource()` is a fact about the running JVM's classloaders. A
population of rows answers with a **null location** because Fiji reloads a patched ij1 through
`ij1-patcher` — read it off `null_origin_rows`, which derives it. Every class in that
population is in `ij-1.54p.jar`'s own committed census, and *that* is the proof rather than
the excuse: the bytes are right there on disk and the column still says null.
`command_survey.kind_of` already depends on the same asymmetry, which is why it reads the
package and not the jar. So this tool claims two columns, and `null_origin_rows` is the
measurement that says why it declines the third.
"""
import argparse
import collections
import os
import re
import struct
import sys
import zipfile

HEADER = "class\tsuper\tinterfaces\n"

#: The release ADR 0005 pins the spec at, and the one the asset's name carries. A different
#: jar is not an error here — it is a re-measurement, and the `CLAIMS` table is what makes
#: somebody read the prose again when it happens.
RELEASE = "1.54p"
JAR_NAME = f"ij-{RELEASE}.jar"
ASSET = os.path.join("docs", "wayfinder", f"ij1-{RELEASE}-classes.tsv")

#: The inventory whose `iface` and `super` columns this tool is the offline oracle for. Its
#: `origin` column is the third one `classify` computes the same way, and the one that cannot
#: be reproduced from bytes — see `null_origin_rows`.
INVENTORY = os.path.join("docs", "wayfinder", "command-inventory.tsv")

#: Where a Fiji install keeps its classpath, and **not** `java/`. The bundled JRE is the
#: bootstrap rather than the classpath, and pulling it in is measurably worse than merely
#: wasteful: it doubles the parse and adds six class names two jars disagree about (`rt.jar`
#: against `jakarta.xml.bind-api` and `xml-apis`). Nothing an `iface` or a `super` cell needs
#: is in there — a JDK class cannot implement one of ij1's two contracts, and `super` is one
#: level of `getSuperclass()`.
CLASSPATH_DIRS = ("jars", "plugins")

#: What `classify` writes into `iface` **instead of** a base type when there is no class to
#: ask: a Fiji legacy-bridge `command:`/`script:` name that is not a class name, and a name
#: `Class.forName` refused. So the column doubles as `resolved_rows`' filter.
UNRESOLVED_IFACE = ("NO_CLASS", "NOT_LOADED")

#: ij1's two plugin **contracts**, and the roots the base-type vocabulary derives from.
#: Two authored names rather than six, because the six *are* derivable and these are not:
#: measured, `ij.plugin.filter.PlugInFilter` is **not** assignable to `ij.plugin.PlugIn` — it
#: declares no interfaces at all — so ij1 has two contracts, run by two mechanisms,
#: `Executer`/`IJ.runPlugIn` for one and `PlugInFilterRunner` for the other. That is why
#: `IFACE_NAMES` is two chains interleaved and not one ladder, which is worth knowing before
#: reading its order as a taxonomy.
CONTRACT_ROOTS = ("ij.plugin.PlugIn", "ij.plugin.filter.PlugInFilter")

#: ij1's own six base types, in `command_inventory.js`'s `IFACE_NAMES` order. The order is
#: load-bearing, because that generator takes the **first** `isAssignableFrom` match and stops:
#: `ExtendedPlugInFilter` before `PlugInFilter` is what keeps 50 rows from collapsing into 55.
#:
#: **This is a mirror of the generator's list, and `--check` asserts it against
#: `derive_bases`** — membership and order both — so it is no longer a place a defect can sit
#: unseen. It read **five** names in the wrong order until
#: [#170](https://github.com/aseeber/PyFiji/issues/170), and both halves were #152's claim 6:
#: `PlugInDialog` was absent, so its four subclasses filed as plain `PlugIn` on six menu rows;
#: and `PlugInTool` sat *after* `PlugIn`, which every tool implements, so the fifth entry was
#: unreachable and no row of the 1274 ever read it. The first was live, the second latent —
#: ij1's six tool classes install on the toolbar and back **no menu row** — and the point
#: worth carrying is that **neither was found by a check**. One was found by reading and one by
#: a test written to assert the property held. `derive_bases` is what makes them findable.
INVENTORY_BASES = (
    "ij.plugin.filter.ExtendedPlugInFilter",
    "ij.plugin.filter.PlugInFilter",
    "ij.plugin.frame.PlugInFrame",
    "ij.plugin.frame.PlugInDialog",
    "ij.plugin.tool.PlugInTool",
    "ij.plugin.PlugIn",
)

#: The second frame base class, and the whole of claim 6's live half. It is named because
#: four functions and six tests ask about it by name; it was called `MISSING_BASE` until
#: #170 put it in `INVENTORY_BASES`, and the rename is the record that it is not missing.
DIALOG_BASE = "ij.plugin.frame.PlugInDialog"


# ------------------------------------------------------------------ the class file
def parse_class(data):
    """`(name, super_name, interface_names)` for one class file, all dotted.

    The constant pool has to be walked rather than indexed, because entries are
    variable-length and `Long`/`Double` take **two** slots each (JVMS 4.4.5) — the one
    quirk that turns a wrong parse into a plausible name instead of an exception.
    """
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("not a class file: bad magic")
    count = struct.unpack_from(">H", data, 8)[0]
    pool, off, i = {}, 10, 1
    while i < count:
        tag = data[off]
        off += 1
        if tag == 1:                                    # CONSTANT_Utf8
            length = struct.unpack_from(">H", data, off)[0]
            off += 2
            pool[i] = data[off:off + length].decode("utf-8", "replace")
            off += length
        elif tag == 7:                                  # CONSTANT_Class -> name index
            pool[i] = struct.unpack_from(">H", data, off)[0]
            off += 2
        elif tag in (5, 6):                             # Long, Double
            off += 8
            i += 1                                      # ...and the unusable next slot
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            off += 4
        elif tag in (8, 16, 19, 20):
            off += 2
        elif tag == 15:
            off += 3
        else:
            raise ValueError(f"unknown constant pool tag {tag}")
        i += 1
    _access, this_i, super_i = struct.unpack_from(">HHH", data, off)
    off += 6
    n_ifaces = struct.unpack_from(">H", data, off)[0]
    off += 2
    ifaces = [struct.unpack_from(">H", data, off + 2 * k)[0] for k in range(n_ifaces)]

    def name(index):
        return None if index == 0 else pool[pool[index]].replace("/", ".")

    return name(this_i), name(super_i), [name(x) for x in ifaces]


def read_jar(jar_path):
    """`{class: (super, (interfaces...))}` for every class in the jar."""
    out = {}
    with zipfile.ZipFile(jar_path) as z:
        for info in z.infolist():
            if not info.filename.endswith(".class"):
                continue
            name, sup, ifaces = parse_class(z.read(info))
            out[name] = (sup, tuple(ifaces))
    return out


def jar_in(ijpath):
    return os.path.join(ijpath, "jars", JAR_NAME)


def install_jars(ijpath):
    """Every jar on `ijpath`'s classpath, sorted, so a duplicated class resolves the same way
    twice.

    `CLASSPATH_DIRS` recursively, which is where the argument for the population lives.
    Sorted rather than walk-order because `scan_install`'s first-wins rule has to be a
    function of the install and not of the filesystem.
    """
    found = []
    for sub_dir in CLASSPATH_DIRS:
        for dirpath, _dirnames, filenames in os.walk(os.path.join(ijpath, sub_dir)):
            found += [os.path.join(dirpath, f) for f in filenames if f.endswith(".jar")]
    return sorted(found)


def scan_install(ijpath):
    """`(hierarchy, conflicts)` over the whole classpath — `read_jar`'s shape, 548 jars wide.

    The first jar in `install_jars`' order wins a duplicated class name, and that is a
    **choice** rather than a reading: a real classloader resolves it by classpath order,
    which this is not. `conflicts` is what keeps the choice honest — `{class: {(super,
    interfaces), ...}}` for every name two jars disagree about. Measured on this desktop it
    is four names, all third-party (`jnr-ffi` against `jruby-core`, `regexp` against
    `xalan`), and **not one of them backs a menu row**, so the choice cannot reach a cell
    here. `check` fires only when one of them does, which is the difference between a
    measured absence and an assumed one.
    """
    hierarchy, readings = {}, collections.defaultdict(set)
    for jar_path in install_jars(ijpath):
        with zipfile.ZipFile(jar_path) as z:
            for info in z.infolist():
                if not info.filename.endswith(".class"):
                    continue
                name, sup, ifaces = parse_class(z.read(info))
                if name is None:
                    continue
                reading = (sup, tuple(ifaces))
                readings[name].add(reading)
                hierarchy.setdefault(name, reading)
    return hierarchy, {n: r for n, r in readings.items() if len(r) > 1}


def render(hierarchy):
    lines = [HEADER]
    for name in sorted(hierarchy):
        sup, ifaces = hierarchy[name]
        lines.append(f"{name}\t{sup or ''}\t{','.join(ifaces)}\n")
    return "".join(lines)


def load(asset_path):
    """The committed census."""
    out = {}
    with open(asset_path, encoding="utf-8", newline="") as fh:
        for n, line in enumerate(fh):
            if n == 0:
                continue
            name, sup, ifaces = line.rstrip("\n").split("\t")
            out[name] = (sup or None, tuple(x for x in ifaces.split(",") if x))
    return out


# ------------------------------------------------------------------ the two questions
def subclasses(hierarchy, root):
    """Every class reaching `root` through `super_class` alone, transitively.

    Extends-only, so `Arrow` is here through `Line` — which is the half a grep for
    `extends Roi` misses, and the reason the ~40 claim was never checked against anything.
    """
    kids = {}
    for name, (sup, _) in hierarchy.items():
        kids.setdefault(sup, []).append(name)
    found, stack = set(), list(kids.get(root, ()))
    while stack:
        c = stack.pop()
        if c in found:
            continue
        found.add(c)
        stack.extend(kids.get(c, ()))
    return found


def assignable(hierarchy, klass, base):
    """`base.isAssignableFrom(klass)`, over both `super_class` and `interfaces`.

    This is the predicate `command_inventory.js:268-270` uses, reproduced offline so the
    `iface` column's answer can be *explained* without a running Fiji: `PlugInDialog` and
    `PlugInFrame` declare an identical interface list and differ only in their AWT base, so
    both are assignable to `PlugIn` and only one of them is in `INVENTORY_BASES`.
    """
    seen, stack = set(), [klass]
    while stack:
        c = stack.pop()
        if c is None or c in seen:
            continue
        seen.add(c)
        if c == base:
            return True
        entry = hierarchy.get(c)
        if entry is None:
            continue                     # outside the jar: java.awt.Frame stops the walk
        stack.append(entry[0])
        stack.extend(entry[1])
    return False


def descendant_counts(hierarchy):
    """`{type: how many jar types are assignable to it}`, over supers **and** interfaces.

    One pass per class rather than a pairwise `assignable` sweep — 469 walks instead of 469
    squared, which is the difference between a check and a check nobody runs.
    """
    counts = collections.Counter()
    for klass in hierarchy:
        seen, stack = set(), [klass]
        while stack:
            c = stack.pop()
            if c is None or c in seen:
                continue
            seen.add(c)
            if c != klass:
                counts[c] += 1
            entry = hierarchy.get(c)
            if entry is None:
                continue                 # outside the jar: java.awt.Frame stops the walk
            stack.append(entry[0])
            stack.extend(entry[1])
    return counts


def derive_bases(hierarchy):
    """The base types `command_inventory.js`'s `IFACE_NAMES` must name, most-specific-first.

    **A base type is a jar type under one of ij1's two contracts that something else in the
    jar is assignable to.** A type nothing extends or implements is a plugin, not a contract,
    and that one predicate settles the vocabulary with no threshold and no judgement — over
    `ij-1.54p.jar` it is exactly six, and the two chains do not meet:

        ij.plugin.PlugIn                          156 descendants
          ij.plugin.frame.PlugInFrame              11
          ij.plugin.tool.PlugInTool                 6
          ij.plugin.frame.PlugInDialog              4
        ij.plugin.filter.PlugInFilter              39
          ij.plugin.filter.ExtendedPlugInFilter    12

    Ordered by descendant count ascending, which is **always** a valid most-specific-first
    order and needs nobody to choose one: a supertype's descendants are a strict superset of
    any subtype's, so the count alone sorts the partial order. That is the property `classify`
    depends on — first `isAssignableFrom` match wins — and until
    [#170](https://github.com/aseeber/PyFiji/issues/170) it was a *reading* of the list rather
    than a check over the census.
    """
    counts = descendant_counts(hierarchy)
    return tuple(sorted(
        (t for t in counts
         if t in hierarchy and any(assignable(hierarchy, t, r) for r in CONTRACT_ROOTS)),
        key=lambda t: (counts[t], t)))


def bases_out_of_order(hierarchy, bases):
    """The `(earlier, later)` pairs where the earlier name would catch the later one.

    Empty means `bases` is most-specific-first, which is the only property first-match-wins
    needs. Asserting one canonical spelling instead would **over**-specify: `PlugInFrame`,
    `PlugInDialog` and `PlugInTool` are mutually unrelated, so several orders are equally
    correct and the generator's is one of them.
    """
    return [(a, b) for i, a in enumerate(bases) for b in bases[i + 1:]
            if assignable(hierarchy, b, a)]


def _first_match(hierarchy, klass, bases):
    """The short name of the first of `bases` that `klass` is assignable to, or `"OTHER"`.

    `classify` takes the first `isAssignableFrom` match and stops, so this is the whole of
    the `iface` column's rule, and `bases` is the only thing that differs between the two
    questions asked of it.
    """
    for base in bases:
        if assignable(hierarchy, klass, base):
            return base.rsplit(".", 1)[-1]
    return "OTHER"


def iface_of(hierarchy, klass):
    """The `iface` cell `command_inventory.js` writes for `klass`, rebuilt off the bytes.

    The **authored** list over whatever hierarchy it is handed, which is the half a
    provenance proof wants: `inventory_provenance` calls it with the whole classpath, where
    `derive_bases` cannot be asked at all — twenty-six names there rather than six, and the
    module docstring carries that measurement. So this is deliberately the half a wrong
    `INVENTORY_BASES` passes, and `inventory_iface` below is where the other half lives.
    """
    return _first_match(hierarchy, klass, INVENTORY_BASES)


def inventory_iface(hierarchy, klass):
    """What `command-inventory.tsv`'s `iface` column says about `klass`, and what is true.

    Returns `(says, honest)` — the **authored** list's first match in the authored order, and
    the **derived** answer: the first of `derive_bases`' names the class is assignable to,
    where both the names and their order come from the census.

    **The two halves are two computations, and that is the whole point.** They disagreed on
    exactly claim 6's four classes and they agree on every class now; drop a name from
    `INVENTORY_BASES`, or move one above a type of its own, and they separate again. Two
    readings that share a key are not evidence — `CONTEXT.md`'s hundred-and-fifteenth caution
    — so `says` reads the list and `honest` reads the hierarchy.
    """
    return iface_of(hierarchy, klass), _first_match(hierarchy, klass,
                                                    derive_bases(hierarchy))


# ------------------------------------------------------------ the inventory's two columns
def inventory_rows(root):
    """`command-inventory.tsv` as header-keyed dicts, in file order.

    Deliberately **not** keyed on a column: `klass` is not a key in this file — 501 distinct
    classes over its resolved rows — and neither is `label`, which is
    [#165](https://github.com/aseeber/PyFiji/issues/165)'s defect and what
    `tools/join_keys.py` exists to catch. Every reader below iterates.
    """
    with open(os.path.join(root, INVENTORY), encoding="utf-8", newline="") as fh:
        head = fh.readline().rstrip("\n").split("\t")
        return [dict(zip(head, line.rstrip("\n").split("\t"), strict=False)) for line in fh]


def resolved_rows(rows):
    """The rows carrying a class `classify` resolved to a `Class` object.

    Three shapes are out, and each for its own reason — which is why this is a function and
    not a truth test on one column. A row with no command-table entry at all has an empty
    `klass` (submenu titles, separators, the `Open Recent` rule). A Fiji legacy-bridge
    `command:`/`script:` name is not a class name, so there is nothing to resolve. And a name
    `Class.forName` refused cannot be asked about either. The last two are `UNRESOLVED_IFACE`,
    which `classify` writes into the `iface` cell itself.
    """
    return [r for r in rows if r["klass"] and r["iface"] not in UNRESOLVED_IFACE]


def null_origin_rows(rows):
    """The resolved rows whose `origin` is a null `CodeSource` location — why `origin` is out.

    Fiji reloads a patched ij1 through `ij1-patcher`, so `getProtectionDomain()
    .getCodeSource().getLocation()` answers null for classes whose bytes are sitting in
    `ij-1.54p.jar` the whole time. That is the one column of the three `classify` computes
    off a class object that **no** reading of the bytes can reproduce, and this is the
    population that makes the exclusion a measurement rather than an assertion:
    `tests/test_class_census.py` asserts every class here is in the committed census.
    `command_survey.kind_of` reads the package instead for the same reason.
    """
    return [r for r in resolved_rows(rows) if r["origin"] == "null"]


def inventory_provenance(hierarchy, rows):
    """Every `(row, column, committed, rebuilt)` where a committed cell and the bytes disagree.

    `rows` is `resolved_rows(...)`; `hierarchy` is `scan_install(...)[0]`. A row whose class
    is missing from `hierarchy` is reported as a disagreement on `klass` rather than skipped
    — a committed cell naming a class this install does not have is a finding, and silently
    dropping it is exactly what a jar-only oracle would do to the majority of these rows.
    """
    out = []
    for row in rows:
        klass = row["klass"]
        entry = hierarchy.get(klass)
        if entry is None:
            out.append((row, "klass", klass, "no jar on the classpath holds it"))
            continue
        rebuilt = iface_of(hierarchy, klass)
        if rebuilt != row["iface"]:
            out.append((row, "iface", row["iface"], rebuilt))
        if (entry[0] or "") != row["super"]:
            out.append((row, "super", row["super"], entry[0] or ""))
    return out


# ------------------------------------------------------------------ the pinned claims
def _roi_subclasses(h):
    return len(subclasses(h, "ij.gui.Roi"))


def _plugindialog_subclasses(h):
    return len(subclasses(h, DIALOG_BASE))


def _plugindialog_files_as_dialog(h):
    """How many `PlugInDialog` subclasses the list files **as** `PlugInDialog`.

    Claim 6's live half, inverted by #170 and kept as a count rather than deleted. It read
    zero until the name went into `INVENTORY_BASES`; asserting the positive is the stronger
    ratchet, because a broken expression also returns zero.
    """
    return sum(1 for c in subclasses(h, DIALOG_BASE)
               if inventory_iface(h, c)[0] == "PlugInDialog")


def _base_types(h):
    return len(derive_bases(h))


def _classes(h):
    return len(h)


#: **A count about ij1, the expression that answers it, and every site that quotes it.**
#: Authored in both halves, because neither half is derivable: no property decides which
#: numbers a document chose to quote, and no scan can tell a count from an RGB triple (see
#: the module docstring's 710-to-2). The rule for editing this table is one sentence:
#: **quote one of these numbers somewhere new and add that place to `sites`, or it is
#: unchecked.**
#:
#: `sites` are checked *positively* — each file must still match the claim's `pattern`. So a
#: number that moves takes every site quoting it red and names them, which is the failure
#: #152 was raised because nothing produced.
#:
#: **The pattern requires the number beside the noun it counts, and that is not decoration.**
#: A bare search for `11` passes on `docs/adr/0007-image-data-model.md` because the file
#: cites a line `:117`, while the sentence a reader meets still says *"~40"* — measured on
#: the first run of this check, before the prose was fixed. The pattern names a **class of
#: sentence** rather than one wording, which is `redaction_sweep.py`'s rule for the same
#: reason: it survives a copy-edit and it does not survive the claim changing.
CLAIMS = {
    "roi_subclasses": {
        "value": 11,
        "of": _roi_subclasses,
        "pattern": r"(eleven|11)\s+(`?[\w.]+`?\s+)?subclass",
        "says": "ij.gui.Roi's transitive subclasses in the jar — 6 direct, 5 through "
                "PolygonRoi and Line",
        "sites": (
            "docs/adr/0007-image-data-model.md",
            "src/pyfiji/ij1/roi.py",
            "src/pyfiji/ij1/oval_mask.py",
            "src/pyfiji/ij1/polygon_filler.py",
            "src/pyfiji/ij1/roi_encoder.py",
            "docs/wayfinder/find-maxima.md",
            "docs/wayfinder/roi-encoder.md",
        ),
    },
    "plugindialog_subclasses": {
        "value": 4,
        "of": _plugindialog_subclasses,
        "pattern": r"(four|4) subclasses",
        "says": "ij.plugin.frame.PlugInDialog's subclasses — ContrastAdjuster, "
                "ThresholdAdjuster, Channels, ColorPicker, backing six menu rows",
        "sites": ("docs/wayfinder/command-inventory.md",),
    },
    "plugindialog_filed_as_dialog": {
        "value": 4,
        "of": _plugindialog_files_as_dialog,
        "pattern": r"all (four|4)[^.]{0,80}`?PlugInDialog",
        "says": "of those, how many the inventory's list files as PlugInDialog — all of "
                "them since #170, and none of them before it, which was claim 6",
        "sites": ("docs/wayfinder/command-inventory.md",),
    },
    "base_types": {
        "value": 6,
        "of": _base_types,
        "pattern": r"six (base types|names)",
        "says": "ij1's plugin base types, derived: the jar types under either contract "
                "root that something else in the jar is assignable to",
        "sites": ("docs/wayfinder/command-inventory.md",
                  "docs/wayfinder/the-stale-count.md"),
    },
    "classes_in_jar": {
        "value": 469,
        "of": _classes,
        "pattern": r"469 classes",
        "says": f"class files in {JAR_NAME} — 468 classes plus one module descriptor, "
                f"which is the population half of the claim and the half nobody writes down",
        "sites": ("docs/wayfinder/the-stale-count.md",),
    },
}


# ------------------------------------------------------------------ the panes
def report(hierarchy, out=print):
    out(f"{len(hierarchy)} classes in {JAR_NAME}\n")

    out("ij.gui.Roi's subclass tree, which four documents called \"~40\" and one \"forty\":")
    kids = {}
    for name, (sup, _) in hierarchy.items():
        kids.setdefault(sup, []).append(name)

    def walk(root, depth):
        for c in sorted(kids.get(root, ())):
            out(f"  {'  ' * depth}{c}")
            walk(c, depth + 1)

    walk("ij.gui.Roi", 1)
    out(f"  -> {_roi_subclasses(hierarchy)} subclasses, "
        f"{len(kids.get('ij.gui.Roi', ()))} of them direct\n")

    out("the two frame base classes, which the `iface` column has told apart since #170:")
    for base in ("ij.plugin.frame.PlugInFrame", DIALOG_BASE):
        sup, ifaces = hierarchy[base]
        out(f"  {base}")
        out(f"    extends {sup}, implements {', '.join(ifaces)}")
        subs = sorted(subclasses(hierarchy, base))
        out(f"    {len(subs)} subclasses; `iface` files them as "
            f"{sorted({inventory_iface(hierarchy, c)[0] for c in subs})}")
    out("  -> identical interface lists, different AWT bases, and both of them in")
    out("     command_inventory.js's IFACE_NAMES since #170\n")

    counts = descendant_counts(hierarchy)
    derived = derive_bases(hierarchy)
    out("the base-type vocabulary, derived rather than authored -- a jar type under one of")
    out("ij1's two contracts that something else in the jar is assignable to:")
    for base in derived:
        out(f"  {base:46} {counts[base]:>4} descendants"
            f"{'' if base in INVENTORY_BASES else '   <- NOT IN THE GENERATOR LIST'}")
    bad = bases_out_of_order(hierarchy, INVENTORY_BASES)
    out(f"  -> {len(derived)} names; the generator's list "
        f"{'is' if set(derived) == set(INVENTORY_BASES) else 'IS NOT'} that set, and "
        f"{'is' if not bad else 'IS NOT'} most-specific-first\n")

    out("the pinned claims:")
    for name, claim in CLAIMS.items():
        live = claim["of"](hierarchy)
        mark = "ok  " if live == claim["value"] else "MOVED"
        out(f"  {mark} {name:30} {live:>4}   {claim['says']}")


def findings(hierarchy, root, bases=None, claims=None) -> list[str]:
    """The offline tier of `--check`, tagged so a test can say *which* clause fired (#214).

    `bases` and `claims` are arguments rather than the module constants for the reason
    `scijava_index` records: both are figures taken over the committed census, so a
    synthetic hierarchy trips every clause at once and no one of them can be planted alone.

    The install tier stays in `check()`. It needs an `--ijpath`, and a clause behind one
    returns no verdict in a checkout with no Fiji -- #161 measured that only 3 of 25
    Fiji-side instruments reproduce their table off a machine with no install.
    """
    bases = INVENTORY_BASES if bases is None else bases
    claims = CLAIMS if claims is None else claims
    bad: list[str] = []

    # The vocabulary, before the claims. A name missing from `INVENTORY_BASES` makes the
    # `iface` column answer a narrower question than it reads; a name above a type of its
    # own makes that name unreachable. Both were #152's claim 6, both were found by a
    # person rather than by a check, and these two properties are what finds them -- see
    # `derive_bases`. A failure here is a reason to regenerate the reference, not to edit
    # a cell: the column is this list's output.
    derived = derive_bases(hierarchy)
    missing = sorted(set(derived) - set(bases))
    spurious = sorted(set(bases) - set(derived))
    if missing or spurious:
        bad.append("VOCABULARY: command_inventory.js's IFACE_NAMES is not the census's own "
                   f"set; in the jar and not the list {missing}, in the list and not the "
                   f"jar {spurious}")
    for a, b in bases_out_of_order(hierarchy, bases):
        bad.append(f"ORDER: `classify` takes the first isAssignableFrom match and stops, so "
                   f"{a} precedes {b} and catches it, leaving {b} unreachable")

    for name, claim in claims.items():
        live = claim["of"](hierarchy)
        if live != claim["value"]:
            bad.append(f"MOVED: {name} is {live} in the census and CLAIMS pins "
                       f"{claim['value']} -- {claim['says']}; re-read, in order: "
                       f"{', '.join(claim['sites'])}")
            continue
        for site in claim["sites"]:
            path = os.path.join(root, site)
            if not os.path.exists(path):
                bad.append(f"MISSING SITE: {site} quotes {name} and is not there")
                continue
            with open(path, encoding="utf-8") as _fh:
                text = _fh.read()
            if not re.search(claim["pattern"], text, re.I):
                bad.append(f"UNQUOTED: {site} is listed as quoting {name}={claim['value']} "
                           f"and matches none of /{claim['pattern']}/")
    return bad


def check(hierarchy, root, ijpath=None, out=print, err=None):
    """The two tiers. Returns the finding count."""
    err = err or (lambda s: print(s, file=sys.stderr))
    offline = findings(hierarchy, root)
    for line in offline:
        err(line)
    tally = len(offline)
    if not any(line.startswith(("VOCABULARY:", "ORDER:")) for line in offline):
        out(f"the {len(derive_bases(hierarchy))} base types are the census's own, "
            f"most-specific-first")
    if not tally:
        out(f"{len(CLAIMS)} pinned claims hold over {len(hierarchy)} classes, and every "
            f"site quoting one still spells it")

    if ijpath:
        jar = jar_in(ijpath)
        if not os.path.exists(jar):
            err(f"NO JAR: {jar}")
            return tally + 1
        fresh = render(read_jar(jar))
        with open(os.path.join(root, ASSET), encoding="utf-8", newline="") as _fh:
            have = _fh.read()
        if fresh == have:
            out(f"and the committed census is {jar}'s own")
        else:
            tally += 1
            err(f"MISMATCH: the committed census is not {jar}'s")
            f, h = fresh.splitlines(), have.splitlines()
            err(f"  committed {len(h)} lines, rebuilt {len(f)}")
            for i, (a, b) in enumerate(zip(h, f, strict=False)):
                if a != b:
                    err(f"  first difference at line {i + 1}:\n"
                        f"    committed {a!r}\n    rebuilt   {b!r}")
                    break
            # A release bump and a parse bug produce the identical diff, and only one of
            # them means the CLAIMS above should be re-read rather than repaired.
            err(f"\n  ADR 0005 pins the spec at {RELEASE}. If this install is a different "
                f"release,\n  that is a re-measurement: rebuild with --write and expect "
                f"the pinned claims\n  to go red, then re-read every site they name.")

        # The inventory's two derivable columns, against the **whole classpath** and not
        # against ij1's jar alone: most of the classes backing a menu row live in some
        # other jar of the install, and a jar-only oracle would drop them without a word.
        # This is provenance and not correctness -- it reads the same `INVENTORY_BASES` the
        # generator does, so a wrong list passes. `derive_bases` above is the other
        # question, and the module docstring says why it cannot be asked over an install.
        rows = resolved_rows(inventory_rows(root))
        install, conflicts = scan_install(ijpath)
        ambiguous = sorted({r["klass"] for r in rows} & set(conflicts))
        if ambiguous:
            tally += 1
            err("AMBIGUOUS: a class backing a menu row is in more than one classpath jar "
                "with a different hierarchy, so the rebuilt cell is a choice and not a "
                "reading")
            for name in ambiguous:
                err(f"  {name}")
                for reading in sorted(conflicts[name]):
                    err(f"    {reading}")
        bad = inventory_provenance(install, rows)
        absent = [d for d in bad if d[1] == "klass"]
        cells = [d for d in bad if d[1] != "klass"]
        if absent:
            tally += 1
            err(f"ABSENT: {len(absent)} of {len(rows)} rows name a class no jar under "
                f"{', '.join(d + '/' for d in CLASSPATH_DIRS)} of {ijpath} holds")
            for row, _column, klass, _rebuilt in absent:
                err(f"  {klass}  ({row['path']})")
        if cells:
            tally += 1
            err(f"INVENTORY: {len(cells)} cells over {len(rows)} rows disagree with "
                f"{ijpath}'s bytes. The first, with both readings:")
            row, column, committed, rebuilt = cells[0]
            err(f"  {row['path']}")
            err(f"  {row['klass']}")
            err(f"  {column}: committed {committed!r}, rebuilt {rebuilt!r}")
            err("\n  The columns are this install's output, so a disagreement is a "
                "regenerated\n  asset or a moved install and never a cell to edit: "
                "re-run tools/command_inventory.js.")
        if not (ambiguous or bad):
            out(f"and the inventory's iface and super are this install's own over "
                f"{len(rows)} rows, {len({r['klass'] for r in rows})} classes, "
                f"{len(install)} on the classpath")
    return tally


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ijpath", help="an install to read the jar out of")
    ap.add_argument("--check", action="store_true",
                    help="the pinned claims, and with --ijpath the provenance proof")
    ap.add_argument("--write", action="store_true",
                    help="regenerate the census from --ijpath's jar")
    args = ap.parse_args(argv)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    asset = os.path.join(root, ASSET)

    if args.write:
        if not args.ijpath:
            ap.error("--write needs --ijpath: the census is a jar's own")
        with open(asset, "w", encoding="utf-8", newline="\n") as _fh:
            _fh.write(render(read_jar(jar_in(args.ijpath))))
        print(f"wrote {asset}")
        return 0

    hierarchy = load(asset)
    if args.check:
        findings = check(hierarchy, root, args.ijpath)
        return 1 if findings else 0
    report(hierarchy)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
