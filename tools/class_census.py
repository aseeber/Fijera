"""ij1's class hierarchy, read out of the jar's own bytes, so a count *about ij1* has an oracle.

    python tools/class_census.py                          # the report
    python tools/class_census.py --check                   # offline: the pinned claims
    python tools/class_census.py --check --ijpath <inst>   # and the provenance proof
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
compared byte for byte. This is provenance, not staleness: it establishes that the numbers
this repo asserts came out of a jar rather than out of a docstring. Two things make it fail
honestly rather than mysteriously — the jar's release is in the asset's own name, and
`ADR 0005` pins the spec at **1.54p**, so a mismatch is either a release bump (in which case
the pinned claims are *supposed* to go red and the prose gets re-read) or a parse bug.
"""
import argparse
import io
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

#: ij1's own five base types, in `command_inventory.js`'s `IFACE_NAMES` order. The order is
#: load-bearing, because that generator takes the **first** `isAssignableFrom` match and stops:
#: `ExtendedPlugInFilter` before `PlugInFilter` is what keeps 50 rows from collapsing into 55.
#:
#: **Two defects live in this list, and both are #152's claim 6.** `PlugInDialog` is missing
#: from it, so its four subclasses file as plain `PlugIn` — the column answers a five-name
#: question truthfully and a reader takes `PlugIn` to mean *"not a frame"*. And the list is
#: **not** most-specific-first at the end: `PlugInTool` sits *after* `PlugIn`, which every tool
#: implements, so the fifth entry is unreachable and no row of the 1274 has ever read
#: `PlugInTool`. That one is latent rather than live — ij1's six tool classes install on the
#: toolbar and back **no menu row** — which is why it is recorded here and not corrected in a
#: reference this ticket has no business regenerating. A correct list would read
#: `Extended, PlugInFilter, PlugInFrame, PlugInDialog, PlugInTool, PlugIn`.
INVENTORY_BASES = (
    "ij.plugin.filter.ExtendedPlugInFilter",
    "ij.plugin.filter.PlugInFilter",
    "ij.plugin.frame.PlugInFrame",
    "ij.plugin.PlugIn",
    "ij.plugin.tool.PlugInTool",
)

#: The base class `INVENTORY_BASES` leaves out, and the whole of claim 6.
MISSING_BASE = "ij.plugin.frame.PlugInDialog"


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


def render(hierarchy):
    lines = [HEADER]
    for name in sorted(hierarchy):
        sup, ifaces = hierarchy[name]
        lines.append(f"{name}\t{sup or ''}\t{','.join(ifaces)}\n")
    return "".join(lines)


def load(asset_path):
    """The committed census."""
    out = {}
    with io.open(asset_path, encoding="utf-8", newline="") as fh:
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


def inventory_iface(hierarchy, klass):
    """What `command-inventory.tsv`'s `iface` column says about `klass`, and why.

    Returns `(answer, honest)` — the five-name list's first match, and the most specific
    base type that is actually true of the class including `PlugInDialog`. They differ for
    exactly the rows of claim 6.
    """
    answer = "OTHER"
    for base in INVENTORY_BASES:
        if assignable(hierarchy, klass, base):
            answer = base.rsplit(".", 1)[-1]
            break
    honest = answer
    if assignable(hierarchy, klass, MISSING_BASE):
        honest = MISSING_BASE.rsplit(".", 1)[-1]
    return answer, honest


# ------------------------------------------------------------------ the pinned claims
def _roi_subclasses(h):
    return len(subclasses(h, "ij.gui.Roi"))


def _plugindialog_subclasses(h):
    return len(subclasses(h, MISSING_BASE))


def _plugindialog_files_as_plugin(h):
    """How many `PlugInDialog` subclasses the five-name list calls plain `PlugIn`."""
    return sum(1 for c in subclasses(h, MISSING_BASE)
               if inventory_iface(h, c)[0] == "PlugIn")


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
            "tools/find_maxima_survey.py",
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
    "plugindialog_filed_as_plugin": {
        "value": 4,
        "of": _plugindialog_files_as_plugin,
        "pattern": r"all (four|4)[^.]{0,80}plain `?PlugIn",
        "says": "of those, how many the inventory's five-name list calls plain PlugIn — "
                "all of them, which is claim 6",
        "sites": ("docs/wayfinder/command-inventory.md",),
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

    out("the two frame base classes, which the inventory's `iface` column cannot tell apart:")
    for base in ("ij.plugin.frame.PlugInFrame", MISSING_BASE):
        sup, ifaces = hierarchy[base]
        out(f"  {base}")
        out(f"    extends {sup}, implements {', '.join(ifaces)}")
        subs = sorted(subclasses(hierarchy, base))
        out(f"    {len(subs)} subclasses; `iface` files them as "
            f"{sorted({inventory_iface(hierarchy, c)[0] for c in subs})}")
    out("  -> identical interface lists, different AWT bases, and only PlugInFrame is in")
    out("     command_inventory.js's IFACE_NAMES\n")

    out("the pinned claims:")
    for name, claim in CLAIMS.items():
        live = claim["of"](hierarchy)
        mark = "ok  " if live == claim["value"] else "MOVED"
        out(f"  {mark} {name:30} {live:>4}   {claim['says']}")


def check(hierarchy, root, ijpath=None, out=print, err=None):
    """The two tiers. Returns the finding count."""
    err = err or (lambda s: print(s, file=sys.stderr))
    findings = 0

    for name, claim in CLAIMS.items():
        live = claim["of"](hierarchy)
        if live != claim["value"]:
            findings += 1
            err(f"MOVED: {name} is {live} in the census and CLAIMS pins {claim['value']}")
            err(f"  {claim['says']}")
            err(f"  re-read, in order: {', '.join(claim['sites'])}")
            continue
        for site in claim["sites"]:
            path = os.path.join(root, site)
            if not os.path.exists(path):
                findings += 1
                err(f"MISSING SITE: {site} quotes {name} and is not there")
                continue
            text = io.open(path, encoding="utf-8").read()
            if not re.search(claim["pattern"], text, re.I):
                findings += 1
                err(f"UNQUOTED: {site} is listed as quoting {name}={claim['value']} "
                    f"and matches none of /{claim['pattern']}/")
    if not findings:
        out(f"{len(CLAIMS)} pinned claims hold over {len(hierarchy)} classes, and every "
            f"site quoting one still spells it")

    if ijpath:
        jar = jar_in(ijpath)
        if not os.path.exists(jar):
            err(f"NO JAR: {jar}")
            return findings + 1
        fresh = render(read_jar(jar))
        have = io.open(os.path.join(root, ASSET), encoding="utf-8", newline="").read()
        if fresh == have:
            out(f"and the committed census is {jar}'s own")
        else:
            findings += 1
            err(f"MISMATCH: the committed census is not {jar}'s")
            f, h = fresh.splitlines(), have.splitlines()
            err(f"  committed {len(h)} lines, rebuilt {len(f)}")
            for i, (a, b) in enumerate(zip(h, f)):
                if a != b:
                    err(f"  first difference at line {i + 1}:\n"
                        f"    committed {a!r}\n    rebuilt   {b!r}")
                    break
            # A release bump and a parse bug produce the identical diff, and only one of
            # them means the CLAIMS above should be re-read rather than repaired.
            err(f"\n  ADR 0005 pins the spec at {RELEASE}. If this install is a different "
                f"release,\n  that is a re-measurement: rebuild with --write and expect "
                f"the pinned claims\n  to go red, then re-read every site they name.")
    return findings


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
        io.open(asset, "w", encoding="utf-8", newline="\n").write(
            render(read_jar(jar_in(args.ijpath))))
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
