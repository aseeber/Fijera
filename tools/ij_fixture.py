"""A synthetic ImageJ install, written by this repo and committed.

    python tools/ij_fixture.py --build     rewrite docs/wayfinder/ij-fixture/
    python tools/ij_fixture.py --check     the committed tree is what --build writes
    python tools/ij_fixture.py --list      what is in it, and what each file is for

Then, on any checkout, with no Fiji anywhere:

    python -m pyfiji --ijpath docs/wayfinder/ij-fixture

WHY THIS EXISTS
===============
[ADR 0017](../docs/adr/0017-menu-row-sources.md) reads PyFiji's menu rows out of the
ImageJ directory rather than out of bytes the repo ships, and split the assertions it
would need into three tiers. The **vendored floor** (`IJ_Props.txt`) proves the tree
exists with no install at all; **this desktop's Fiji** proves the 1066; and the middle
tier — this — proves the **reader**. A test can point `--ijpath` here and assert an
exact row count on a machine that has never seen Fiji, which neither of the other two
tiers can do: the floor has no jars, and the desktop's install is 99 jars nobody may
redistribute and a version that moves when the updater runs.

TWO THINGS CALLED A FIXTURE, AND THEY ARE OPPOSITES
===================================================
`tools/fixture.py` is a **pointer** to 1.6 GB of microscope data that is deliberately
*not* committed — not ours to redistribute, per-machine, and every caller skips and
says why when it is absent. This is the other pattern: **small, synthetic, ours, and
committed precisely so it cannot go missing.** Nothing here may be skipped over, and
nothing here came from anyone else. `CONTEXT.md`'s **Fixture** entry is where the two
senses are told apart; the word doing two jobs is what that glossary exists to stop.

NO THIRD-PARTY BYTES, AND THAT IS CHECKABLE
===========================================
Every byte under `docs/wayfinder/ij-fixture/` is written by the function below, so
`--check` rebuilding it and comparing digests is a proof of provenance rather than a
staleness guard. That is why the jars are `ZIP_STORED` with a fixed 1980 timestamp:
deflate's output is a property of whichever zlib is installed, and a fixture whose
digest depends on the machine cannot certify anything.

The class names inside the configs are `fixture.*` and match nothing real — a reader
who greps Fiji for `fixture.alpha.One` should find nothing, because a fixture that
named an actual plugin would eventually be mistaken for a measurement of it.

WHAT THE CONFIGS EXERCISE, PER LINE
===================================
`Menus.installJarPlugins` (`Menus.java:734-761`) skips a jar with no `plugins.config`
(`is==null` → `continue`), skips a line shorter than 3 characters or starting with `#`,
and hands the rest to `installJarPlugin` (`:764`), whose three arms are chosen on the
line's own prefix. All three are represented:

* `Plugins>Name, "Label", class` — the first arm (`:768-775`), a plugins submenu.
* `Menu>Sub, "Label", class` — the third arm (`:785-795`), any other menu by name.
* `"Label", class` — the second arm (`:776-784`), sorted into the jar's own submenu.

and the two skip rules, a `"-"` separator, and one bracket accelerator, so the row
count and the separator count are both non-trivial. The counts live in `EXPECTED`
below and the test suite asserts them off the tree rather than off this comment.

AND ONE THIRD-PARTY PYTHON PLUGIN, WHICH IS THE ONLY IMPORTABLE CODE HERE
========================================================================
[ADR 0020](../docs/adr/0020-python-plugin-contract.md) §7 costs the plugin arm its
tier-3 rung — the running Fiji cannot be the oracle for a row Fiji does not have — so
its reader is proved *here*, which that ADR's #98 addendum §2 asked for by name. The
port itself stays behind `PYFIJI_FIXTURE_DIR`; what is committed is the toy that proves
the reader, and those are two of ADR 0017 §6's three different claims.

`PLUGIN_DIR` below is the whole of it: a `pyfiji.config` taking all three arms again
(plus the argument grammar and a declaration that names nothing), and **two** modules,
because one cannot witness the intra-plugin import §1 chose a directory for.

**The two `.py` files are also in `Menus.macroFiles`, and that is the point rather than
a wart.** `validMacroName` accepts a `.py` outright, so ij1's own scan collects them —
and `installMacros()` is never called, so they have no row. The same bytes are
simultaneously *"a Jython script by ij1's scan"* and *"a plugin module by the
declaration"*, which is ADR 0020 §2's discriminator with both readings present at once.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

#: The committed tree. Under `docs/wayfinder/` because that is where every other
#: committed reference lives, and beside `ij-prefs-fixture.txt`, which is the same
#: idea for one file.
ROOT = REPO / "docs" / "wayfinder" / "ij-fixture"

#: `path -> bytes` digest table, so `--check` reports which file moved rather than
#: only that something did.
MANIFEST = REPO / "docs" / "wayfinder" / "ij-fixture-manifest.tsv"

#: Fixed, because a zip entry's mtime is otherwise the moment of the build and the
#: committed jar would differ from a rebuild for no reason anyone can act on. 1980
#: is the earliest a zip can express.
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)

_ALPHA_CONFIG = """\
# Fixture_Alpha — synthetic, written by tools/ij_fixture.py. Names nothing real.
Plugins>Fixture Alpha, "Alpha One", fixture.alpha.One
Plugins>Fixture Alpha, "Alpha Two[Q]", fixture.alpha.Two
Plugins>Fixture Alpha, "-"
Plugins>Fixture Alpha, "Alpha Three", fixture.alpha.Three("arg")
#
ab
"""

_BETA_CONFIG = """\
# Fixture_Beta — the third arm of installJarPlugin: any menu, named outright.
File>Import, "Beta Import...", fixture.beta.Import
Image>Adjust, "Beta Adjust...", fixture.beta.Adjust
"Beta Loose", fixture.beta.Loose
"""

#: `jar file name -> plugins.config text, or None for a jar that has none`. The
#: third is not padding: `installJarPlugins` has an arm for it, and a fixture with
#: only well-formed jars cannot witness the arm being taken.
JARS: dict[str, str | None] = {
    "Fixture_Alpha-1.0.0.jar": _ALPHA_CONFIG,
    "Fixture_Beta-2.1.jar": _BETA_CONFIG,
    "Fixture_Gamma-0.3.jar": None,
}

#: `.lut` file name -> the 256 triples in it, as a function of the index. Two files
#: because `Menus.addLuts` (`Menus.java:492-515`) rewrites `_` to a space **only when
#: the name has no space already**, and one file cannot exercise both sides of that.
LUTS: dict[str, str] = {
    "Fixture_Ramp.lut": "ramp",             # -> the row reads "Fixture Ramp"
    "fixture invert.lut": "invert",         # -> the row keeps its space
}

#: Not a `.lut`, so `addLuts` skips it. Same reason as the config-less jar.
LUT_DECOY = "fixture-notes.txt"

#: **A third-party Python plugin directory** — [ADR 0020](../docs/adr/0020-python-plugin-contract.md)
#: and [#99](https://github.com/aseeber/PyFiji/issues/99). §7 costs that arm its tier-3
#: rung, because the running Fiji cannot be the oracle for a row Fiji does not have, so
#: this tier is where its reader is proved. The ADR's #98 addendum §2 asked for it here by
#: name: the port itself stays behind `PYFIJI_FIXTURE_DIR`, and *"the fixture proves the
#: **reader**"*.
#:
#: **The directory name has an underscore and the declared submenu does not, deliberately.**
#: `getSubmenuName` returns the directory's name **verbatim** — no `_` rewrite, unlike
#: `addLuts` and `autoGenerateConfigFile`, which both do — so arm 1's declared
#: `Plugins>Fixture Plugin` and arm 2's directory-named `Plugins>Fixture_Plugin` land in
#: **two different submenus**. One directory cannot witness that with one name.
PLUGIN_DIR = "Fixture_Plugin"

_PLUGIN_CONFIG = """\
# Fixture_Plugin — synthetic, written by tools/ij_fixture.py. Names nothing real.
#
# Provenance goes in `#` comments, which is where 86 of this install's 94 plugins.config
# files put it and what ADR 0020's #98 addendum documents instead of inventing a key.
# Author: this repository. Licence: the repository's.
#
# And so does a dependency — 19 of those 94 carry a `Requires:` line, two of them naming
# other plugins rather than a host version. ADR 0020's #119 addendum refuses the fourth
# key on the same ground as the provenance one, so this line is here to be *ignored*:
# nothing below it is conditional on anything it names.
# Requires: ImageJ 1.54p, a_plugin_nobody_has
Plugins>Fixture Plugin, "Plugin One", rows.One
Plugins>Fixture Plugin, "Plugin Two[Y]", rows.Two
Plugins>Fixture Plugin, "-"
Plugins>Fixture Plugin, "Plugin Absent", rows.NoSuchClass
Image>Adjust, "Plugin Adjust...", rows.One("adjust")
"Plugin Loose", rows.One
ab
"""

#: Two modules, because one cannot witness an intra-plugin import — which is the case
#: ADR 0020 §1 chose a *directory* for. `rows` reaches `helper` relatively, and the
#: returned `43` is what says the sibling was really imported and really read.
_PLUGIN_MODULES = {
    "helper.py": '"""A plugin\'s second module, reached relatively by `rows`."""\nVALUE = 42\n',
    "rows.py": '''\
"""A fixture plugin's rows. Synthetic; names nothing real.

Reached as `pyfiji._plugins.Fixture_Plugin.rows` — the private parent `pyfiji.plugins`
owns, which is what keeps a third party's module names out of `sys.modules` unscoped.
"""
from . import helper


class One:
    """The row `Plugin One`, `Plugin Adjust...` and `Plugin Loose` all reach.

    One class, three labels, and the third passes an argument — which is what
    `plugins.config`'s parenthesised grammar is for and why ij1 registers `Converter`
    nine times.
    """

    def run(self, arg):
        return helper.VALUE + 1, arg


class Two:
    """The row with a declared accelerator, `[Y]`."""

    def run(self, arg):
        return "two"
'''}

_STARTUP_MACROS = """\
// StartupMacros.fiji.ijm — synthetic, written by tools/ij_fixture.py.
//
// Shaped like Fiji's own file rather than copied from it: Fiji's is a third party's
// 500-odd lines, and what a reader here needs is the two structures Menus and
// MacroInstaller actually look for — a named macro, and the popup block that
// MacroInstaller rebuilds the right-click menu out of.

macro "Fixture Macro One" {
    print("one");
}

macro "Fixture Macro Two [F1]" {
    print("two");
}

var pmCmds = newMenu("Popup Menu",
    newArray("Fixture Popup One", "Fixture Popup Two", "-", "Fixture Popup Three"));

macro "Popup Menu" {
    cmd = getArgument();
    print(cmd);
}
"""

#: What the tree holds, asserted by the suite off the tree itself. Here so the
#: numbers have one home; a test that read them out of the docstring above would be
#: an expectation moving with its subject (`CONTEXT.md`'s twenty-ninth caution).
EXPECTED = {
    "jars": 3,                  # files under plugins/
    "jars_with_config": 2,      # the other takes installJarPlugins' `is==null` arm
    "config_leaves": 6,         # Alpha 3 + Beta 3 — the rows a menu gains
    "config_separators": 1,     # Alpha's `"-"`
    "config_skipped": 4,        # 2 `#` comments, the bare `#`, and `ab` (< 3 chars)
    "luts": 2,                  # `.lut` files; the `.txt` beside them is skipped
    "macro_files": 1,
    # -- the plugin directory, #99 --------------------------------------------
    "plugin_dirs": 1,
    "plugin_modules": 2,        # helper.py and rows.py; one cannot witness an import
    "plugin_leaves": 5,         # rows the arm adds — the separator is not one
    "plugin_separators": 1,
    "plugin_skipped": 12,       # 11 `#` lines, two of them bare, and `ab`. Six of the
                                # eleven arrived with ADR 0020's #119 addendum, and one is
                                # a `Requires:` naming a plugin nobody has — a dependency
                                # this fixture declares in order to be ignored.
    "plugin_absent": 1,         # a declaration naming a class that is not there
    "plugin_submenus": 2,       # `Fixture Plugin` declared, `Fixture_Plugin` derived
}


def _lut_bytes(kind: str) -> bytes:
    """768 raw bytes — ij1's own shortest LUT form, so the file is a real LUT and
    not a placeholder with the right extension. `LutLoader.open` reads 256 reds, then
    256 greens, then 256 blues (`LutLoader.java:596-610`)."""
    if kind == "ramp":
        ramp = bytes(range(256))
    elif kind == "invert":
        ramp = bytes(255 - i for i in range(256))
    else:                                                        # pragma: no cover
        raise ValueError(kind)
    return ramp * 3


def _jar_bytes(config: str | None) -> bytes:
    """One synthetic jar. `ZIP_STORED` and a fixed timestamp, so the digest is a
    property of the content and not of this machine's zlib."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        manifest = zipfile.ZipInfo("META-INF/MANIFEST.MF", date_time=ZIP_EPOCH)
        manifest.create_system = 0
        z.writestr(manifest, "Manifest-Version: 1.0\r\n\r\n")
        if config is not None:
            info = zipfile.ZipInfo("plugins.config", date_time=ZIP_EPOCH)
            info.create_system = 0
            z.writestr(info, config)
    return buf.getvalue()


def tree() -> dict[str, bytes]:
    """`relative posix path -> bytes`, the whole fixture install as data.

    Returned rather than written, so `--check` can compare without a temp directory
    and a test can assert on the content without touching the disk at all.
    """
    out: dict[str, bytes] = {}
    for name, config in JARS.items():
        out[f"plugins/{name}"] = _jar_bytes(config)
    for name, kind in LUTS.items():
        out[f"luts/{name}"] = _lut_bytes(kind)
    out[f"luts/{LUT_DECOY}"] = (
        b"Not a .lut, so Menus.addLuts skips it. See tools/ij_fixture.py.\n"
    )
    out[f"plugins/{PLUGIN_DIR}/pyfiji.config"] = _PLUGIN_CONFIG.encode()
    for name, text in _PLUGIN_MODULES.items():
        out[f"plugins/{PLUGIN_DIR}/{name}"] = text.encode()
    out["macros/StartupMacros.fiji.ijm"] = _STARTUP_MACROS.encode()
    out["README.md"] = _README.encode()
    return out


_README = """\
# A synthetic ImageJ install

Every byte here is written by [`tools/ij_fixture.py`](../../tools/ij_fixture.py) and
none of it came from Fiji. It exists so a checkout with no ImageJ installed can still
read a plugins tree:

    python -m pyfiji --ijpath docs/wayfinder/ij-fixture

`python tools/ij_fixture.py --check` rebuilds it and compares digests, so this
directory being what the tool writes is a proof of provenance rather than a staleness
guard. Do not hand-edit anything under it — edit the tool and rebuild.

The class names inside the jars' `plugins.config` files are `fixture.*` and match
nothing real, deliberately: a fixture that named an actual plugin would eventually be
mistaken for a measurement of it.

`plugins/Fixture_Plugin/` is a third-party **Python** plugin declared by a
`pyfiji.config`, per [ADR 0020](../../adr/0020-python-plugin-contract.md). It is the
only importable code under this directory, and it is imported *only* when one of its
rows is clicked — discovery reads bytes and never executes. Its two `.py` files are the
one thing here a reader might mistake for part of PyFiji: they are not, they are a toy
that proves the reader, and the real ported plugin is never committed.

This is **not** the fixture `tools/fixture.py` points at. That one is 1.6 GB of
microscope data that is not ours to redistribute and is never committed; callers skip
and say why when it is absent. This one is small, ours, and committed precisely so it
cannot go missing. `CONTEXT.md`'s **Fixture** entry tells the two apart.
"""


def digests(files: dict[str, bytes]) -> list[tuple[str, int, str]]:
    """`(path, bytes, sha256)` per file, sorted — the manifest's rows."""
    return sorted((p, len(b), hashlib.sha256(b).hexdigest()) for p, b in files.items())


def read_manifest() -> list[tuple[str, int, str]]:
    """The committed manifest, parsed. Raises if it is absent, which is a finding."""
    rows = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines()[1:]:
        if not line:
            continue
        path, size, sha = line.split("\t")
        rows.append((path, int(size), sha))
    return rows


def read_tree() -> dict[str, bytes]:
    """What is actually on disk under `ROOT`, keyed the same way as `tree()`.

    **`__pycache__` is skipped, and the exception is the plugin directory's fault in the
    best way** ([#99](https://github.com/aseeber/PyFiji/issues/99)). This tree now holds
    importable Python, and CPython writes a `.pyc` beside any source it imports — so the
    very act the plugin fixture exists to witness leaves bytes here that this tool did not
    write, and `--check`'s *"third-party bytes?"* fired on them the first time the reader
    ran. The provenance claim is unweakened: a `.pyc` is *derived* from a file that is
    already digest-checked, it is git-ignored, and nothing reads it as evidence.

    Skipping in `read_tree` rather than in `check` is deliberate — `build`'s stale-file
    sweep reads this too, and deleting a reader's cache on every rebuild would be a tool
    reaching outside its own output.
    """
    return {p.relative_to(ROOT).as_posix(): p.read_bytes()
            for p in sorted(ROOT.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


def build() -> int:
    """Write the tree and the manifest. Returns the number of files written."""
    files = tree()
    for rel, data in files.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for stale in read_tree():
        if stale not in files:
            (ROOT / stale).unlink()
    lines = ["path\tbytes\tsha256"]
    lines += ["\t".join((p, str(n), sha)) for p, n, sha in digests(files)]
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(files)


def check() -> list[str]:
    """Every way the committed tree differs from what `build` would write."""
    want, got = tree(), read_tree()
    bad = [f"{p}: absent" for p in sorted(set(want) - set(got))]
    bad += [f"{p}: not written by this tool — third-party bytes?"
            for p in sorted(set(got) - set(want))]
    bad += [f"{p}: {len(got[p])} bytes, want {len(want[p])}"
            for p in sorted(set(want) & set(got)) if got[p] != want[p]]
    if digests(want) != read_manifest():
        bad.append(f"{MANIFEST.name}: does not match the tree")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ij_fixture", description=__doc__.split("\n")[0])
    ap.add_argument("--build", action="store_true", help="rewrite the committed tree")
    ap.add_argument("--check", action="store_true", help="verify it, exit 1 if not")
    ap.add_argument("--list", action="store_true", help="what is in it and why")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])
    if args.build:
        print(f"wrote {build()} files to {ROOT.relative_to(REPO).as_posix()}")
        return 0
    if args.list:
        for path, size, sha in digests(tree()):
            print(f"{size:>7}  {sha[:12]}  {path}")
        for key, value in EXPECTED.items():
            print(f"{key:>18} = {value}")
        return 0
    bad = check()
    if bad:
        print("the fixture install is not what tools/ij_fixture.py writes:")
        for line in bad:
            print(f"  {line}")
        print("run `python tools/ij_fixture.py --build`")
        return 1
    print(f"the fixture install is this repo's own bytes, {len(tree())} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
