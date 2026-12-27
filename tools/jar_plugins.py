"""Regenerate `docs/wayfinder/jar-plugins.tsv` — the measured jar/config listing
[#69](https://github.com/aseeber/PyFiji/issues/69) reads the plugin rows out of.

Run with `--ijpath <install>`; `--check` rebuilds and compares against the committed
file. Like `tools/ij_fixture.py --check` this is a **provenance** proof rather than a
staleness guard: the committed TSV is a listing of somebody else's install, and what
`--check` establishes is that the numbers this repo asserts came out of that install
rather than out of a docstring.

**Why a listing and not the jars.** The install's 100 plugin jars are 60 MB of
third-party bytes, not ours to redistribute, and ADR 0017 reads them live rather than
vendoring them. But three rules cannot be asserted without *some* committed input:

  * **the sort is Fiji's, not ij1's and not the filesystem's** — `ij1-patcher` replaces
    the `File.list()` call inside `Menus.getPlugins`, and telling that apart from the
    filesystem's own collation needs the order both ways;
  * **a jar can carry a `plugins.config` and contribute no row** — one does;
  * **the 398 config lines reconcile to 384 rows and 14 separators**, which is the count
    `command-inventory.tsv`'s jar column was measured against.

So this file commits the jar names in both orders and one line per config entry, with no
class bodies and no jar bytes.

**These numbers are a property of somebody's `plugins/` folder, so they move.** They moved
once already — `TurboReg_-2.0.1.jar` arrived after the walk and took every count here one
out ([#105](https://github.com/aseeber/PyFiji/issues/105)) — and `--check` said only
*"the committed listing is not this install's"*, which is true of a plugin gained and of a
plugin lost and of a transcription bug. `tools/install_drift.py` is the check that names
which, per row; run it first when this one fails.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

#: `tools/check_sweep.py` reads this (#196). `--check` compares the committed listing
#: against a real `plugins/`, so without `--ijpath` there is nothing on the other side
#: and `ap.error` refuses. See `install_drift.BARE_CHECK` for why the exit code alone
#: is not the statement.
BARE_CHECK = "needs: --ijpath <install>"

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(HERE, "docs", "wayfinder", "jar-plugins.tsv")

HEADER = "kind\tjar\tarm\tmenu\tlabel\tclass\n"

#: What the team's install yields, so a reader meets the numbers before the 400 rows.
#: Asserted by `tests/test_menus.py` off the committed file, never off this dict.
EXPECTED = {
    "jars": 100,            # Menus.jarFiles
    "with_config": 95,      # getConfigurationFile returned a stream
    "no_config": 5,         # ... and autoGenerateConfigFile yielded nothing for all five
    "entries": 398,         # lines passing len>=3 && !startsWith("#")
    "separators": 14,       # of those, `"-"`
    "rows": 384,            # named rows — command-inventory.tsv's jar count
    "contributing_jars": 94,  # 95 configs, one of them all comment
}


def scan(ijpath):
    """`Menus.getPlugins` + `installJarPlugins`, over the install, in Fiji's order."""
    from pyfiji.ij1 import menus, prefs

    prefs.set_home_dir(ijpath)
    menus.setup_plugins_and_macros_paths()
    menus.get_plugins()
    return list(menus._jar_files or [])


def rows(ijpath):
    from pyfiji.ij1 import menus

    jars = scan(ijpath)
    out = []
    unsorted_names = sorted((os.path.basename(j) for j in jars), key=str.casefold)
    for _i, name in enumerate(unsorted_names):
        out.append(("listing", name, "", "", "", ""))
    for jar in jars:
        base = os.path.basename(jar)
        text = menus.get_configuration_file(jar)
        if text is None:
            out.append(("no-config", base, "", "", "", ""))
            continue
        entries = [s.rstrip("\r") for s in text.split("\n")]
        entries = [s for s in entries if len(s) >= 3 and not s.startswith("#")]
        if not entries:
            out.append(("empty-config", base, "", "", "", ""))
            continue
        for s in entries:
            s = s.strip()
            if s.startswith("Plugins>"):
                arm = "1"
            elif s.startswith('"') or s.startswith("Plugins"):
                arm = "2"
            else:
                arm = "3"
            fq = s.find('"')
            menu = "" if fq < 0 else s[:fq].strip().rstrip(",")
            rest = s[fq:] if fq >= 0 else ""
            q = rest.find('"', 1)
            label = rest[1:q] if q > 0 else rest[1:]
            last = rest.rfind(",")
            klass = rest[last + 1:].strip() if last > 0 else ""
            out.append(("entry", base, arm, menu, label, klass))
    return out


def render(ijpath):
    body = "".join("\t".join(r) + "\n" for r in rows(ijpath))
    return HEADER + body


def findings(ijpath=None, *, target=None) -> list[str]:
    """`--check` as a list: empty when the committed listing is `ijpath`'s own."""
    bad: list[str] = []
    target_path = TARGET if target is None else str(target)
    if not ijpath:
        bad.append("missing-ijpath: --check needs --ijpath <install>")
        return bad
    if not os.path.isdir(ijpath):
        bad.append(f"missing-dir: no install directory at {ijpath}")
        return bad
    if not os.path.isfile(target_path):
        bad.append(f"missing-target: committed listing missing at {target_path}")
        return bad
    fresh = render(str(ijpath))
    with open(target_path, encoding="utf-8", newline="") as fh:
        have = fh.read()
    if fresh != have:
        f, h = fresh.splitlines(), have.splitlines()
        first = next((i + 1 for i, (a, b) in enumerate(zip(h, f, strict=False)) if a != b),
                     min(len(h), len(f)) + 1)
        bad.append(f"mismatch: committed {len(h)} lines != rebuilt {len(f)} lines "
                   f"(first difference at line {first})")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ijpath", help="the install to read")
    ap.add_argument("--check", action="store_true",
                    help="rebuild and compare against the committed file")
    args = ap.parse_args(argv)
    target = TARGET
    if args.check:
        if not args.ijpath:
            ap.error("--check needs --ijpath: it compares the committed listing "
                     "against a real install")
        fresh = render(args.ijpath)
        with open(target, encoding="utf-8", newline="") as _fh:
            have = _fh.read()
        if fresh == have:
            print(f"the committed listing is {args.ijpath}'s own, "
                  f"{EXPECTED['rows']} rows from {EXPECTED['contributing_jars']} jars")
            return 0
        print("MISMATCH: the committed listing is not this install's", file=sys.stderr)
        f, h = fresh.splitlines(), have.splitlines()
        print(f"  committed {len(h)} lines, rebuilt {len(f)}", file=sys.stderr)
        for i, (a, b) in enumerate(zip(h, f, strict=False)):
            if a != b:
                print(f"  first difference at line {i + 1}:\n"
                      f"    committed {a!r}\n    rebuilt   {b!r}", file=sys.stderr)
                break
        # A first difference is a line number, and a line number cannot say whether the
        # install gained a plugin or this parse broke. #105 went five tests deep on exactly
        # that ambiguity, so point at the check that answers it rather than leaving the
        # reader to diff 500 lines.
        print(f"\n  which direction, per row:\n"
              f"    python tools/install_drift.py --ijpath {args.ijpath}", file=sys.stderr)
        return 1
    if not args.ijpath:
        ap.error("--ijpath is required")
    with open(target, "w", encoding="utf-8", newline="\n") as _fh:
        _fh.write(render(args.ijpath))
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
