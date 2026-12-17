"""Grep everything committed for what must never be committed.

    python tools/redaction_sweep.py            # the report
    python tools/redaction_sweep.py --check    # exit 1 on any hit

`docs/agents/measuring.md` records the discipline: every committed artifact is grepped
for absolute paths and the team's own folder names before it lands. Until now that grep
was a fresh script in whichever session was committing a reference, run over the TSVs
that session had just generated. `tests/test_redaction.py` makes it a standing gate over
every tracked file instead.

WHAT THE OLD SHAPE COULD NOT CATCH, AND DID NOT
===============================================
Nine committed files held an absolute path under one teammate's home directory, in
`tools/` and `tests/` and one document, and four references carried it in measured
cells. None of them was ever swept, because none of them was a freshly generated TSV:

    tools/convert_survey.py       tools/import_survey.py
    tools/slice_survey.py         tools/zproject_survey.py
    tools/convert_reference.js    tools/import_reference.js
    tools/stackwindow_reference.js tools/undo_reference.js
    tools/zproject_reference.js
    tests/test_import_sequence.py tests/test_undo.py
    docs/wayfinder/first-milestones.md
    docs/wayfinder/{import,zproject}-quirks.tsv  docs/wayfinder/slice-showinfo.txt
    docs/wayfinder/prefs-reference.txt  docs/wayfinder/ij-prefs-audit.md

So the surface is `git ls-files` and nothing narrower. A sweep that only sees the file
the current ticket wrote is a sweep that certifies one file and is quoted as having
certified the repo.

THE PATTERNS NAME A CLASS, NOT AN INCIDENT
==========================================
`Users/<one teammate>` would have caught all of the above and would let the next
teammate's home directory through, so the pattern is **any** Windows user directory.
The two account-name patterns stay because a name leaks in places that are not paths:
ij1 builds its RMI stub as `%TEMP%\\ImageJ-<account>-7.stub`, and that spelling was
committed too.

WHY THE TERMS ARE SPELLED IN HALVES
===================================
`"And" + "rew"` rather than the word, so this file is not its own first hit and can be
swept exactly like everything else. Exempting the sweep from the sweep is the one
exemption that would hide a leak in the file nobody else checks.

WHAT IS DELIBERATELY NOT A HIT
==============================
- **`C:\\Utility\\Fiji.app`** and **`F:/PyFiji`** — the Fiji install and the repo. Both
  are documented facts about the target, both are load-bearing (Fiji runs a script with
  its own install directory as the working directory), and neither is anybody's home.
- **lowercase `downloads`** — `IJ.getDir("downloads")` is ij1's own API and appears in
  nine files that are discussing it. The Windows folder is capitalised; the sweep is
  case-sensitive for exactly this reason, and a case-insensitive first draft reported
  eleven false hits and was the argument for measuring before asserting.
- **a URL** — `http://imagej.net/images/blobs.gif` is what `URLOpener` fetches and is a
  row's whole behaviour. `command_effects.js` learned this the same way: its first
  redaction pass read every URL as a leak.

If a hit is genuinely fine, the answer is to spell the artifact differently, not to add
an exemption list here. There is no exemption list on purpose — the moment one exists,
the next leak lands in it.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess

REPO = pathlib.Path(__file__).resolve().parent.parent

#: Spelled in halves so this file is sweepable by its own rules. See the docstring.
_NAME = "And" + "rew"
_DL = "Down" + "loads"

#: (name, compiled pattern, why it must not be committed).
#:
#: Case-sensitive throughout. `re.IGNORECASE` on the folder name collides with ij1's
#: `IJ.getDir("downloads")`, which nine files discuss, and a pattern that cries wolf
#: eleven times is a pattern somebody switches off.
FORBIDDEN = (
    ("home directory",
     re.compile(r"[A-Za-z]:[\\/]Users[\\/]"),
     "a Windows home directory — whoever it belongs to, it is not a property of "
     "the repo"),
    ("account name",
     re.compile(r"\b" + _NAME + r"\b"),
     "a teammate's account name; it leaks outside paths too, e.g. ij1's "
     "`ImageJ-<account>-7.stub`"),
    ("user folder",
     re.compile(r"\b" + _DL + r"\b"),
     "a folder on a teammate's machine, named in prose as often as in a path"),
)

#: One alternation over all three patterns, so a clean file costs one search instead of
#: three per line. `sweep` falls back to per-pattern search when FORBIDDEN was replaced.
_DEFAULT_FORBIDDEN = FORBIDDEN
_ANY_FORBIDDEN = re.compile("|".join(f"(?:{p.pattern})" for _t, p, _w in FORBIDDEN))

# THERE IS NO UNC PATTERN, AND THE FIRST DRAFT HAD ONE
# ---------------------------------------------------
# `command_effects.js` turns a leftover `\\server\share` into `<elsewhere>`, so a UNC
# rule looked like the obvious fourth entry. Measured over this tree it produced **34
# hits, all 34 false**: in *source*, a doubled backslash is an escape, and this repo
# discusses `\\n`, `\\uXXXX`, `\\s+`, `\\Clear`, `\\Display1` and `C\\:\\\\Users`
# constantly — ij1's Properties escaping and the Log's `\\Clear` command are two of its
# subjects. Tightening it to require a second separator kept `C\\:\\\\dir\\\\f.tif`.
#
# The distinction is not one a regex over source can draw. It is drawable over a
# *runtime value*, which is exactly where `command_effects.js` draws it and why that
# rule is right there and wrong here. A pattern that cries wolf 34 times is a pattern
# somebody switches off, which would cost the three real rules as well.

#: Extensions worth reading. Everything else tracked here is a PNG reference asset or a
#: TIFF specimen, and a binary grep would report matches nobody can act on.
#:
#: Deliberately generous with data files: `.tsv`, `.txt` and `.csv` are where the last
#: four leaks actually were, and `.md` is where two of them were quoted.
TEXT_SUFFIXES = {".py", ".js", ".ijm", ".md", ".tsv", ".txt", ".csv", ".json", ".toml",
                 ".cfg", ".ini", ".yml", ".yaml", ".gitignore", ".lock", "",
                 ".ps1", ".sh", ".bat", ".cmd", ".config", ".xml", ".svg", ".spec", ".bib"}


def tracked() -> list[pathlib.Path]:
    """Every file that would go into a commit — tracked, plus untracked and not ignored.

    `--others --exclude-standard` and not `git ls-files` alone, and the difference is the
    whole point of a *gate*: plain `ls-files` sees only what is already committed, so a
    brand-new file carrying a home directory passes the sweep right up until the moment
    it stops mattering. The first draft did that, and this repo's own test caught it —
    `tools/redaction_sweep.py` was not in its own surface on the run that introduced it.
    A walk would be wrong in the other direction: `build/`, `.venv/` and the 1.6 GB of
    specimen are full of absolute paths by design, and `--exclude-standard` is exactly
    the rule that already keeps them out of commits.

    `fixture.local` is the reason `--exclude-standard` matters twice over: it holds an
    absolute path on purpose, and it is gitignored, so it is not committable and not
    swept. A pointer to a private folder is allowed to name it; a commit is not.

    `-z` because a repo may hold a path with a space.
    """
    # This function is why the reading below is Python and not a `grep` subprocess.
    # `tools/slice_reference.js` holds four raw control bytes including a NUL (its PNM
    # header specimens), so `grep -I` classifies it as **binary and skips it**, printing
    # `Binary file ... matches` where a hit belongs. It held an absolute path under a
    # home directory and no grep over this repo had ever seen it. measuring.md's rule
    # about a filter in the walk becoming a silence in the output, arriving for the
    # second time in the same ticket.
    out = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others",
         "--exclude-standard"],
        capture_output=True, check=True).stdout
    names = [n for n in out.decode("utf-8").split("\0") if n]
    return [REPO / n for n in names]


def is_text(path: pathlib.Path) -> bool:
    return path.suffix.lower() in TEXT_SUFFIXES


def read(path: pathlib.Path) -> list[str] | None:
    """The file's lines, or None when it is not text after all.

    A tracked `.txt` can still be a dump of bytes — `docs/wayfinder/` holds one that is
    a TIFF header echoed into a Log line — so a decode failure is *skipped and counted*
    rather than crashing the sweep. Splitting on `\\r?\\n` and not `splitlines()` for the
    reason `command_survey.read_tsv` gives at length: `splitlines()` breaks on every
    Unicode line boundary, and two committed references carry vertical tabs.
    """
    try:
        return re.split(r"\r?\n", path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, OSError):
        return None


def sweep(paths=None):
    """Every hit, as `(path, lineno, term, line)`, plus the files that could not be read."""
    hits, unread, checked = [], [], 0
    use_prefilter, combined = True, None
    if FORBIDDEN is _DEFAULT_FORBIDDEN:
        combined = _ANY_FORBIDDEN
    elif not FORBIDDEN:
        combined = None
    elif all((p.flags & ~re.UNICODE) == 0 for _t, p, _w in FORBIDDEN):
        combined = re.compile("|".join(f"(?:{p.pattern})" for _t, p, _w in FORBIDDEN))
    else:
        use_prefilter = False  # per-pattern flags (re.I, re.M) must not be dropped
    for path in (paths if paths is not None else tracked()):
        if not is_text(path) or not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            unread.append(path)
            continue
        checked += 1
        if use_prefilter and (combined is None or combined.search(text) is None):
            continue
        for n, line in enumerate(re.split(r"\r?\n", text), 1):
            for term, pattern, _why in FORBIDDEN:
                if pattern.search(line):
                    hits.append((path, n, term, line))
    return hits, unread, checked


def _shown(path: pathlib.Path) -> str:
    """Repo-relative spelling when the file is inside the repo, else the path as given."""
    try:
        return path.relative_to(REPO).as_posix()
    except ValueError:
        return str(path)


def findings(paths=None) -> list[str]:
    """Every complaint, tagged: `forbidden` for a hit, `unread` for an undecodable file."""
    bad: list[str] = []
    hits, unread, _checked = sweep(paths)
    for path, n, term, _line in hits:
        bad.append(f"forbidden: {_shown(path)}:{n} [{term}]")
    for path in unread:
        bad.append(f"unread: {_shown(path)} would not decode as UTF-8")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="set the exit status from the hits, for the test suite")
    ap.add_argument("--path", type=pathlib.Path, action="append",
                    help="sweep only these files (repeatable); defaults to git ls-files")
    args = ap.parse_args(argv)

    hits, unread, checked = sweep(args.path)

    print(f"swept {checked} tracked text file(s) for {len(FORBIDDEN)} forbidden "
          f"pattern(s)")
    for term, _pattern, why in FORBIDDEN:
        print(f"  {term:<16} {why}")

    # Named, not silent: measuring.md's rule that a filter in the walk becomes a
    # silence in the output and a later reader takes the silence for a measurement.
    if unread:
        print(f"\n{len(unread)} tracked file(s) matched a text suffix and would not "
              f"decode as UTF-8, so they were NOT swept:")
        for p in unread:
            print(f"  {p.relative_to(REPO).as_posix()}")

    if not hits:
        print("\nnothing forbidden is committed")
        return 0

    print(f"\n{len(hits)} hit(s):")
    for path, n, term, line in hits:
        rel = path.relative_to(REPO).as_posix()
        print(f"  {rel}:{n}  [{term}]")
        print(f"      {line.strip()[:120]}")
    print(f"\n{len(hits)} hit(s) in {len({h[0] for h in hits})} file(s). A pointer to a "
          f"private folder belongs in `PYFIJI_FIXTURE_DIR` or `fixture.local` — see "
          f"tools/fixture.py.")
    return 1 if args.check else 0


if __name__ == "__main__":
    raise SystemExit(main())
