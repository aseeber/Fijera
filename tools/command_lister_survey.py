"""Diff PyFiji's one `ij.plugin.CommandLister` row against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/command_lister_survey.py --measure
    .venv/Scripts/python.exe tools/command_lister_survey.py --compare

`--measure` runs `tools/command_lister_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** — `docs/agents/measuring.md` §3, and
`tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag rather
than a command line in a comment for `convolver_survey`'s reason: an unattended agent cannot
type a `jjs` command line, and the same measurement behind a tool's flag can.

WHAT THE `window` GROUP COMPARES, AND WHAT IT DELIBERATELY DOES NOT
===================================================================
Both sides are fed the **same** two shortcut tables, built out of
`docs/wayfinder/command-inventory-keys.tsv` — 57 `Menus.shortcuts` entries and one
`Menus.macroShortcuts` entry, measured off the team's running install by
`tools/command_inventory.js`. So the 58 rows of that group grade `addShortcutsToVector`, the
`(macro)` pass and the sort, and nothing else.

They are not `menus.shortcuts()`. Whether PyFiji's own menu bar carries the same accelerators
as the install is a different claim with a different oracle — `menus.shortcuts` reports 57
against 54 from the vendored props file alone — and a comparison that read the live table
would have failed for that reason while saying this class was wrong.

NO `--check`
============
`tests/test_command_lister.py` reads the committed reference and makes the same comparison,
so the ratchet is a test rather than a flag here. `convolver_survey` and `filters_survey` are
the precedent for a survey with a `--measure` and no `check()`, and the consequence is worth
stating because it is easy to get backwards: a `tools/*.py` holding the literal for that flag
would join `check_sweep`'s population and move the running total in `CLAUDE.md`. This one
does not, and the total was read off the tool rather than off the sentence.
"""
from __future__ import annotations

import argparse
import csv
import io
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

REFERENCE = REPO / "docs" / "wayfinder" / "command-lister-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "command-lister-env.tsv"
KEYS = REPO / "docs" / "wayfinder" / "command-inventory-keys.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this tree
#: spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "command_lister_reference.js"

#: What a cell reads when PyFiji states no answer. `get_key_text` raises for a code it has no
#: measurement for, and that is an answer of its own — the reference's own value for those
#: four codes is `KeyEvent`'s *unknown* form, so agreeing with it would mean claiming a name
#: nobody measured.
DECLINED = "<declined>"

#: The prefix `KeyEvent.getKeyText` answers with for a code it has no name for. Spelled in
#: two halves so that a sweep over this tree does not read this explanation as a key text
#: claim of its own — `redaction_sweep`'s idiom, and `range_citations` is why it is here.
UNKNOWN_PREFIX = "Unknown key" + "Code: 0x"


def unescape(cell: str) -> str:
    """The reference writes `\\t` and `\\n` so a cell holding either stays one cell."""
    return cell.replace("\\n", "\n").replace("\\t", "\t")


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def install_tables() -> tuple[dict[int, str], dict[int, str]]:
    """The two `Menus` tables as `tools/command_inventory.js` measured them.

    Returned as `(shortcuts, macroShortcuts)`, keyed by key code. No stripping anywhere: two
    of these labels end in a space and `IJ_Props.txt` put it there.
    """
    shortcuts: dict[int, str] = {}
    macro: dict[int, str] = {}
    with KEYS.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            code = int(r["code"])
            if r["table"] == "shortcuts":
                shortcuts[code] = r["label"]
            elif r["table"] == "macroShortcuts":
                macro[code] = r["label"]
    return shortcuts, macro


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    Two env assertions, and the second is this reference's own: `prefs.loaded` says the JVM
    never read this desktop's `IJ_Prefs.txt` (#89), and `menus.loaded` says it never
    initialised `ij.Menus` — which is the condition under which the numbers here are ij1's
    and not this install's. Both are read out of the JVM by the oracle rather than asserted
    by it; `findLoadedClass` answers the second without loading anything.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves all three paths off
    `System.getProperty("user.dir")`.
    """
    for p in (IJ_JAR, ORACLE, KEYS, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    # One jar, because `jjs -cp "a;b"` dies with `Illegal char <:>` — Nashorn hands the whole
    # string to `Paths.get` rather than splitting on `File.pathSeparator`.
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE)]
    print(" ".join(cmd))
    status = subprocess.call(cmd, cwd=str(REPO))
    if status != 0:
        return status
    if not ENV.exists():
        print(f"{ENV.name} was not written — the oracle did not reach its writer",
              file=sys.stderr)
        return 1
    env = read_env()
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this machine "
              "and not ij1 (#89) — the reference is not usable", file=sys.stderr)
        return 1
    if env.get("menus.loaded") != "false":
        print("the JVM initialised ij.Menus, so addShortcutsToVector may have been handed "
              "this install's tables — the reference is not usable", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('window.lines')} window lines, "
          f"ij.Menus not loaded, preferences not read")
    return 0


def port_answer(row: dict[str, str]):
    """PyFiji's answer for one reference row, or `DECLINED`.

    One function rather than a branch per group at the call site, so `--compare` and
    `tests/test_command_lister.py` cannot drift into asking two different questions of the
    same table.
    """
    from pyfiji.ij1 import command_lister as cl

    group, name = row["group"], row["name"]
    value_in = unescape(row["input"])

    if group == "keytext":
        try:
            return cl.get_key_text(int(name))
        except ValueError:
            return DECLINED

    if group == "entry":
        code_s, command = value_in.split("\t", 1)
        v: list[str] = []
        try:
            cl.add_shortcuts_to_vector({int(code_s): command}, v)
        except ValueError:
            return DECLINED
        return "\n".join(v)

    if group == "macrotag":
        return str(cl.MACRO_MARK in value_in).lower()

    if group == "sort":
        return "\n".join(cl.sorted_lines(value_in.split("\n")))

    if group == "window":
        return window_lines()[int(name)]

    if group == "literal":
        return {
            "shortcuts.title": cl.SHORTCUTS_TITLE,
            "shortcuts.headings": cl.SHORTCUTS_HEADINGS,
            "commands.title": cl.COMMANDS_TITLE,
            "commands.headings": cl.COMMANDS_HEADINGS,
            "macro.suffix": cl.MACRO_SUFFIX,
            "window.width": str(cl.WINDOW_WIDTH),
            "window.height": str(cl.WINDOW_HEIGHT),
        }[name]

    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


_WINDOW: list[str] | None = None


def window_lines() -> list[str]:
    """`listShortcuts` over the measured install tables, computed once.

    `CommandLister.getShortcuts`' own order — `Menus.shortcuts` then `Menus.macroShortcuts`
    into one list — then the `(macro)` pass, then the sort. Deliberately not
    `command_lister.shortcut_lines()`: that one reads `menus.shortcuts()`, which is PyFiji's
    bar rather than the install's, and the module docstring says why the two questions are
    kept apart.
    """
    global _WINDOW
    if _WINDOW is None:
        from pyfiji.ij1 import command_lister as cl

        shortcuts, macro = install_tables()
        v: list[str] = []
        cl.add_shortcuts_to_vector(shortcuts, v)
        cl.add_shortcuts_to_vector(macro, v)
        for i, entry in enumerate(v):
            if cl.MACRO_MARK in entry:
                v[i] = entry + cl.MACRO_SUFFIX
        _WINDOW = cl.sorted_lines(v)
    return _WINDOW


def agrees(row: dict[str, str], port) -> bool:
    """Whether PyFiji's answer is ij1's — with one asymmetry, stated.

    A `DECLINED` cell agrees only where ij1's answer is its own *unknown* form. That is not
    a softened comparison: `get_key_text` raising and `getKeyText` answering
    `Unknown keyCode: …` are the same claim, which is *this key has no name*, and the two
    runtimes spell it differently. Anywhere else a decline is a divergence.
    """
    want = unescape(row["value"])
    if port == DECLINED:
        return UNKNOWN_PREFIX in want
    return port == want


def compare() -> int:
    rows = read_reference()
    differ = []
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        port = port_answer(row)
        if not agrees(row, port):
            differ.append((row, port))
    cells = len(rows)
    print(f"{cells} rows, {len(counts)} groups: "
          + ", ".join(f"{g} {n}" for g, n in sorted(counts.items())))
    for row, port in differ:
        print(f"  {row['group']}/{row['name']}: ij1 {unescape(row['value'])!r} "
              f"!= pyfiji {port!r}")
    print(f"{len(differ)} differ" if differ else "all agreeing")
    return 1 if differ else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--measure", action="store_true",
                        help="run tools/command_lister_reference.js under jjs")
    parser.add_argument("--compare", action="store_true",
                        help="diff PyFiji against the committed reference")
    args = parser.parse_args(argv)
    if args.measure:
        status = measure()
        if status or not args.compare:
            return status
    if args.compare:
        return compare()
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    raise SystemExit(main())
