"""What the team's install has that the committed measurement never saw, per row.

    python tools/install_drift.py --ijpath C:/Utility/Fiji.app

[#105](https://github.com/aseeber/PyFiji/issues/105) is the ticket, and its finding is a
property of the *asset* rather than of any code: **`docs/wayfinder/command-inventory.tsv` is
a measurement of an install that keeps moving.** `TurboReg_-2.0.1.jar` was dropped into
`plugins/` after the walk, so the install grew one row, and five tests that pin counts read
off that walk went red saying things like

    923 == 922
    1 row(s) PyFiji shows with a label no Fiji menu has
          Plugins > TurboReg

Every one of those blames **PyFiji** for a row the reference is missing. The truth is the
exact opposite — Fiji's bar has a row the measurement has not — and nothing in the output
could tell the two apart, because the measurement was the only reference either check had.
So this module supplies the second one.

TWO SOURCES, NEITHER OF THEM THE SUBJECT
========================================
The subject under test is PyFiji's menu *tree*, so neither side of this comparison may be
built from it:

  * **what the measurement saw** — the `jar` column of `command-inventory.tsv`, written by
    the running Fiji through `Menus.getJarFileForMenuEntry` (`Menus.java:727`), and
    `luts-listing.tsv`'s filenames. Fiji's own answer, committed.
  * **what the install holds now** — the `plugins.config` lines inside `plugins/*.jar` and
    the `.lut` files in `luts/`. Third-party bytes on disk.

A row PyFiji invents out of nothing appears in neither, so it stays a failure. That is the
property that makes this a *classifier* and not a licence.

**Contributing jars on both sides, never the raw listing.** Five of the install's jars carry
no `plugins.config` and one carries a config that is all comment, so they are in `plugins/`
and contribute no row — comparing against the raw listing reports six phantom gains every
run. `tools/jar_plugins.py` already knows the difference and this reads it from there.

WHAT THIS CANNOT SEE
====================
Only the two mechanisms whose measurement is a committed manifest of names. A row an install
adds any other way is outside it, and the count tests say so where they use it:

  * a loose `plugins/**/*.class` through `installUserPlugin` — the measurement records the
    two `wrmtrck` rows it found with an **empty** `jar` column, indistinguishable from
    ij1's own rows, so there is no manifest to diff;
  * a `macros/` declaration, and `StartupMacros`' own rows;
  * anything a jar installs that is not a `plugins.config` line.

**AND THE THIRD ONE HAS NOW COST THREE WEEKS, SO IT IS NOT A HYPOTHETICAL.**
[#170](https://github.com/aseeber/PyFiji/issues/170) went to Fiji for six unrelated cells and
found four rows this tool had reported nothing about: `smFRETAnalyzer-1.0.0-SNAPSHOT.jar` went
into `plugins/` on 2026-08-01 at 22:01, ten hours after the walk, and `--check --ijpath` was
green every day since. It carries **no `plugins.config`** — its rows come from
`META-INF/json/org.scijava.plugin.Plugin`, the SciJava annotation index — so both sides of the
comparison here are silent about it, which reads exactly like an install that has not moved.

That is worse than the two limits above, because those two produce rows the *measurement* also
cannot attribute, whereas this one is a manifest of names sitting in the jar unread: the index
holds one JSON object per plugin with the class and its menu path, and #170 measured that it
names **all 52** `command:` rows with all 52 paths agreeing once whitespace is collapsed. So the
third source exists and this tool does not read it. Building that is
[#199](https://github.com/aseeber/PyFiji/issues/199); the measurement is in
`tests/test_bridge_rows.py`, and the reason nobody looked is in `tools/bridge_rows.py`'s
docstring — the sweep that established *"no second opinion"* used a non-nested brace regex over
nested objects and matched 0 class keys in 2421 tries.

And the live half reads each jar's config through `menus.get_configuration_file`, so a jar
whose bytes PyFiji cannot read reads here as a **loss**. That is the honest reading — an
unreadable config is not an absent one — and `lost` is reported separately for it.
"""
import argparse
import collections
import csv
import glob
import hashlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)

#: `tools/check_sweep.py` reads this (#196). The comparison is against an install and
#: there is no default one, so a bare `--check` has nothing to compare and argparse
#: refuses before this file runs. **Declared rather than left to the exit code**: an
#: argparse 2 and a crash are the same number, and a sweep cannot tell them apart.
BARE_CHECK = "needs: --ijpath <install>"

INVENTORY = os.path.join(ROOT, "docs", "wayfinder", "command-inventory.tsv")
LUTS = os.path.join(ROOT, "docs", "wayfinder", "luts-listing.tsv")

#: The launcher's committed identity, owned by `tools/launch_forms.py` -- which is the instrument
#: that measured what the launcher does with an argument, so it is the one that has to be re-run
#: if the launcher moves. Not retyped here: one owner per fact.
LAUNCHER_ENV = os.path.join(ROOT, "docs", "wayfinder", "launch-forms-env.tsv")

#: One drifted row. `where` is the mechanism (`jar` or `lut`), `source` the file that adds
#: it, and `label` the row's own label — with its trailing space, if it has one, because
#: `TurboReg ` has and ij1 disambiguates on exactly that.
Row = collections.namedtuple("Row", "where source label")


class Drift(collections.namedtuple("Drift", "gained lost")):
    """`gained` is rows the install has and the measurement has not; `lost` the reverse.

    Truthy when either is non-empty, so a caller reads `if drift(...)` rather than
    remembering which half to check — and a caller that checks only `gained` would call a
    *removed* plugin agreement.
    """

    __slots__ = ()

    def __bool__(self):
        return bool(self.gained or self.lost)

    def labels(self):
        """`{label: Row}` over `gained` — what a label-keyed check wants."""
        return {row.label: row for row in self.gained}

    def report(self):
        """The drift as lines, each naming the row and the file that adds it."""
        out = []
        for row in self.gained:
            out.append(f"  install has, measurement has not: {row.label!r}"
                       f"  ({row.where} {row.source})")
        for row in self.lost:
            out.append(f"  measurement has, install has not: {row.label!r}"
                       f"  ({row.where} {row.source})")
        return out


def measured_jar_rows(inventory=INVENTORY):
    """`{jar basename: [label]}` for every row the measurement attributes to a jar.

    `QUOTE_NONE`, like every other reader of this file: Python's csv module strips a leading
    `"` by default and `props_value` opens with one.
    """
    out = collections.defaultdict(list)
    with io.open(inventory, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if row["jar"]:
                out[row["jar"].rsplit("/", 1)[-1]].append(row["label"])
    return dict(out)


def live_jar_rows(ijpath):
    """`{jar basename: [label]}` for every named `plugins.config` line in the install.

    Separators are dropped, and they have to be: a `"-"` line is a row on the bar but the
    measurement writes it with an **empty** `jar` column, so counting them here would report
    fourteen phantom gains.
    """
    import jar_plugins

    out = collections.defaultdict(list)
    for kind, jar, _arm, _menu, label, _klass in jar_plugins.rows(ijpath):
        if kind == "entry" and label != "-":
            out[jar].append(label)
    return dict(out)


def measured_luts(listing=LUTS):
    """`{filename: label}` as `luts-listing.tsv` recorded them, in its own order.

    The label comes out of the file rather than being re-derived, because the file measured
    it: `addLuts` writes `Fixture_Ramp.lut` as `Fixture Ramp` and `fixture invert.lut` with
    its space intact, and a manifest that carries both halves is a manifest that can be
    checked against the rule instead of assuming it.
    """
    out = {}
    with io.open(listing, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or line.startswith("filename\t"):
                continue
            name, label = line.rstrip("\n").split("\t")[:2]
            out[name] = label
    return out


def lut_label(name):
    """`Menus.java:505-508` — the row `addLuts` draws for a `.lut` filename.

    Transcribed here rather than imported from `pyfiji.ij1.menus`, so that **no half of this
    comparison is the subject under test**. It is three lines and one guard: strip the
    extension, then swap underscores for spaces only when the name has no space of its own.
    A file the committed manifest never saw has no measured label, so the rule is the only
    source for one — and this is the one place in the module where a rule is applied at all.
    """
    name = name[:-len(".lut")]                                       # :506
    if "_" in name and " " not in name:                              # :507
        name = name.replace("_", " ")                                # :508
    return name


def live_luts(ijpath):
    """`{filename: label}` for `luts/*.lut`, which is `addLuts`' own filter (`:505`)."""
    luts = os.path.join(ijpath, "luts")
    if not os.path.isdir(luts):
        return {}
    return {name: lut_label(name)
            for name in os.listdir(luts) if name.endswith(".lut")}


def drift(ijpath, inventory=INVENTORY, listing=LUTS):
    """The two directions, per row, over both mechanisms that have a manifest."""
    gained, lost = [], []

    measured, live = measured_jar_rows(inventory), live_jar_rows(ijpath)
    for jar in sorted(set(live) - set(measured)):
        for label in live[jar]:
            gained.append(Row("jar", jar, label))
    for jar in sorted(set(measured) - set(live)):
        for label in measured[jar]:
            lost.append(Row("jar", jar, label))
    # A jar present in both may still have gained a line — a plugin *update* rather than an
    # install, which is the same staleness wearing a name that is already there.
    for jar in sorted(set(measured) & set(live)):
        was, now = collections.Counter(measured[jar]), collections.Counter(live[jar])
        for label in sorted((now - was).elements()):
            gained.append(Row("jar", jar, label))
        for label in sorted((was - now).elements()):
            lost.append(Row("jar", jar, label))

    was_luts, now_luts = measured_luts(listing), live_luts(ijpath)
    for name in sorted(set(now_luts) - set(was_luts)):
        gained.append(Row("lut", name, now_luts[name]))
    for name in sorted(set(was_luts) - set(now_luts)):
        lost.append(Row("lut", name, was_luts[name]))
    # A filename in both whose *label* disagrees is `lut_label` diverging from the measured
    # rule, not drift at all — so it is reported as neither, and the assertion that catches
    # it lives in `tests/test_menus.py` where `addLuts` is the subject.

    return Drift(tuple(gained), tuple(lost))


def launcher_identity(ijpath):
    """The live launcher's identity: the bytes that decide what a recorded launch line does."""
    exe = os.path.join(ijpath, "ImageJ-win64.exe")
    if not os.path.isfile(exe):
        return {"launcher": "<absent>"}
    with open(exe, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    jars = sorted(glob.glob(os.path.join(ijpath, "jars", "imagej-launcher-*.jar")))
    return {
        "launcher": os.path.basename(exe),
        "launcher_bytes": str(os.path.getsize(exe)),
        "launcher_sha256_12": digest[:12],
        "launcher_jar": os.path.basename(jars[0]) if jars else "<none>",
    }


def launcher_drift(ijpath, manifest=LAUNCHER_ENV):
    """Whether the launcher is still the one the committed launch measurement was taken against.

    THE THIRD MECHANISM, AND THE ONE THAT WAS MISSING
    -------------------------------------------------
    [#160](https://github.com/aseeber/PyFiji/issues/160) asked when a recorded launch command line
    stopped working, on the reading that the install had drifted under it. It had not: the
    launcher on this desktop was built four years before the repo's first commit. But the *only*
    reason that question has a dated answer is that a file modification time happened to survive
    -- nothing here recorded the launcher at all, so a swap under 27 instruments' feet would have
    been invisible, and every launch-produced table would have silently changed meaning.

    Unlike the jar and LUT mechanisms this is not a row gain or loss: a launcher does not add
    menu rows, it decides whether a script runs at all. So it reports as its own finding list and
    names the instrument to re-run, which is `tools/launch_forms.py` -- the owner of the manifest.
    """
    if not os.path.isfile(manifest):
        # `basename`, not `relpath`: a test hands this a manifest under `tmp_path`, which on this
        # desktop is a different drive, and `os.path.relpath` raises across drives on Windows.
        return [f"no committed launcher identity at {os.path.basename(manifest)} -- "
                f"run tools/launch_forms.py --parse"]
    was = {}
    with io.open(manifest, encoding="utf-8") as fh:
        for line in fh.read().splitlines()[1:]:
            if line:
                key, _, value = line.partition("\t")
                was[key] = value
    now = launcher_identity(ijpath)
    findings = []
    for key in sorted(now):
        if key in was and was[key] != now[key]:
            findings.append(f"  launcher {key}: measured against {was[key]!r}, "
                            f"the install has {now[key]!r}")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ijpath", required=True, metavar="DIR",
                    help="the install to compare the committed measurement against")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 when the install and the measurement disagree")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.ijpath):
        ap.error(f"no install at {args.ijpath}")

    launcher = launcher_drift(args.ijpath)
    if launcher:
        print("the launcher is not the one the committed launch measurement was taken against:")
        for line in launcher:
            print(line)
        print("\nEvery launch-produced reference table was read through it. Re-measure with:\n"
              "  .venv/Scripts/python.exe tools/launch_forms.py --parse\n"
              "  .venv/Scripts/python.exe tools/launch_forms.py --live\n"
              "and read docs/wayfinder/fiji-locks.md's #160 section before trusting a launch.")

    d = drift(args.ijpath)
    if not d:
        print(f"the committed measurement is {args.ijpath}'s own: "
              f"{sum(len(v) for v in measured_jar_rows().values())} jar rows and "
              f"{len(measured_luts())} LUTs, all of them still there")
        return 0
    print(f"the install has moved ahead of the measurement by "
          f"{len(d.gained)} row(s) and behind it by {len(d.lost)}:")
    for line in d.report():
        print(line)
    print("\nNothing here is PyFiji's doing. Re-measure with:\n"
          "  .venv/Scripts/python.exe tools/fiji_locks.py --launch "
          "tools/command_inventory.js\n"
          "then copy build/command-inventory/*.tsv into docs/wayfinder/ and run\n"
          f"  python tools/jar_plugins.py --ijpath {args.ijpath}\n"
          "docs/agents/measuring.md's IJ_Prefs.txt discipline applies to that launch.")
    return 1 if args.check else 0


if __name__ == "__main__":
    raise SystemExit(main())
