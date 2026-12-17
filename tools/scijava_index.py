"""The install's own SciJava annotation index, as a second reference for the 52
`command:` bridge rows — the oracle this repo said three times did not exist.

    python tools/scijava_index.py --ijpath C:/Utility/Fiji.app
    python tools/scijava_index.py --check --ijpath C:/Utility/Fiji.app

[#199](https://github.com/aseeber/PyFiji/issues/199) is the ticket and
[#170](https://github.com/aseeber/PyFiji/issues/170) is why it exists.
`src/pyfiji/fiji_bridge_rows.tsv` holds 106 rows; `tools/bridge_rows.py --check --ijpath`
regenerates the 54 that name a **file** from the install's own directories, and the other
52 name a SciJava **class** and nothing else. Three documents said no second opinion about
those 52 existed anywhere in the install — this ADR 0017 addendum, `bridge_rows.py`'s
docstring, and a test asserting it over 131 index files and 2418 entries. All three were
wrong, and the cost was measured: `smFRETAnalyzer-1.0.0-SNAPSHOT.jar` added three of these
rows on 2026-08-01 at 22:01 and **no check reported it for three weeks**, because a jar
with no `plugins.config` is invisible to `install_drift.py` too.

WHAT THE INDEX IS
=================
Every jar carrying SciJava plugins carries `META-INF/json/org.scijava.plugin.Plugin`: a
stream of **concatenated** JSON objects, one per plugin, each shaped
`{"class": ..., "values": {...}}`. It is read with `raw_decode` in a loop rather than
`json.load`, because the stream is not a JSON array.

**The sweep that said otherwise could not read a `class` key at all**, and that is the one
detail worth carrying: it matched `\\{[^{}]*\\}` — a brace group with no nested brace — over
objects whose `values` is itself an object, so every one of its 2421 matches was an inner
`values` and **0 carried a `class` key**. Its assertion was `cm is None or cm.group(1) not
in want`, whose second half therefore never once evaluated. The two numbers that made it
look thorough were not about what it claimed. `docs/agents/measuring.md`'s *a sweep that
asserts an absence owes a count of what it read* is the general form, and `blind:` below is
this module paying it.

THE PATH RULE IS SCIJAVA'S OWN, NOT A WHITESPACE NORMALISATION
==============================================================
A menu path arrives in **two spellings** and both are needed — of the 52, **37** carry a
flat `menuPath` string and **15** a `menu` array of `{label, weight, mnemonic, accelerator}`
objects. `org.scijava.MenuPath` is the class that reconciles them, and its constant pool
carries exactly four strings that matter: `split`, `>`, `trim`, and
`PATH_SEPARATOR` = `" > "`. So the rule is *split a flat path on `>`, trim every component,
and render with `" > "`* — the array spelling being the same thing with the components
already separated.

**This is a transcription, not a normalisation, and #199 costed it as one.** That ticket
asked for "a named normalisation with its population listed: nine rows need it". There are
no nine rows. All nine were an artifact of the *measurement's* own
`path.replace(">", " > ")`, applied to a flat `menuPath` that already writes `" > "` with
spaces — `'Window > Console'` became `'Window  >  Console'` and read as a disagreement.
Under `MenuPath`'s own rule the population needing anything at all is **zero**, and the
comparison lands 49 of 52 character for character.

`TrackMate-7.11.1.jar` is the one jar whose raw bytes are genuinely irregular
(`'Edit >  Options > Configure TrackMate display settings...'`, a double space after the
first separator) and `trim` absorbs it with no special case, which is the argument for
transcribing the rule rather than inventing one.

THE THREE ROWS THAT DO NOT MATCH, AND WHY THEY MUST NOT BE MADE TO
==================================================================
`DISAMBIGUATED` below is the real population: 3 rows where Fiji's **measured** label
carries a trailing space the annotation cannot have. It is not drift and not a parse
difference — it is ij1's flat command table asserting itself. `Menus.getCommands()` is one
`Hashtable` keyed by exact menu text (`src/pyfiji/ij1/menus.py:28-38`), so a second row
wanting a label already taken gets a space appended, and a third gets two:

    File > New    > Image...      ij1's own, props
    File > Import > Image...      one space  -- `Image...` is taken
    File > Export > Image...      two spaces -- `Image... ` is taken as well

A reader that trimmed these away would merge five distinct commands into two, which is
`command-inventory.md`'s *37 labels end in a space* trap. So the comparison strips the
**index** side, which is annotation text, and never the **inventory** side, which is a
measurement of the bar — and the three rows are named rather than normalised.

WHAT THIS IS NOT
================
Not a source for PyFiji's menu bar. The bridge rows come from a committed table for the
**order** reason ADR 0017's #71 addendum gives — 4 of 20 multi-row blocks are not in
`String.compareTo` order, so a live read would get 52 labels right and put them in wrong
places, which is worse than a table because it would look generated. This is the
*instrument*, and `tools/install_drift.py` is where it names a direction per row.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
INVENTORY = ROOT / "docs" / "wayfinder" / "command-inventory.tsv"

#: `tools/check_sweep.py` reads this (#196). The comparison is between a committed
#: measurement and an install, and there is no default install, so a bare `--check` has
#: nothing on one side and argparse refuses before any derivation runs. Declared rather
#: than left to the exit code, because an argparse 2 and a traceback are the same number
#: to a sweep. Same shape as `install_drift.BARE_CHECK` and `jar_plugins.BARE_CHECK`.
BARE_CHECK = "needs: --ijpath <install>"

#: The one index key that carries menu rows. Named as a constant because a SciJava that
#: renamed it would make this whole module read zero entries and report nothing wrong —
#: which is #170's failure exactly — and `blind:` is the clause that catches it.
#:
#: Measured on the team's install: 61 jars carry this key, and the only other
#: `META-INF/json/` keys anywhere are n5 compression (3) and spim I/O (3). So it is one
#: key rather than a family, and a glob over the directory would be a wider claim than
#: this module makes.
INDEX_KEY = "META-INF/json/org.scijava.plugin.Plugin"

#: `org.scijava.MenuPath.PATH_SEPARATOR`, read off `scijava-common-2.99.0.jar`'s constant
#: pool rather than out of documentation. The same pool carries `split`, `>` and `trim`,
#: which together are the rule `components` transcribes.
PATH_SEPARATOR = " > "

#: The separator a **flat** `menuPath` string uses. `>` and not `" > "`: TrackMate writes
#: `Edit >  Options` with a double space, and splitting on the rendered form would keep the
#: stray space as part of the next component instead of trimming it away.
FLAT_SEPARATOR = ">"

#: **The three rows where the measurement and the annotation legitimately differ**, and the
#: reason they are a named population rather than a `strip()` in the comparison.
#:
#: The value is the inventory's path; the key is the path the index declares. ij1's command
#: table is keyed by exact menu text, so a row whose label is already taken gets a trailing
#: space appended — see this module's docstring and `src/pyfiji/ij1/menus.py:28-38`. The
#: annotation is the *input* to that mechanism and cannot carry its output.
#:
#: A count that moves is a finding in either direction: a fourth row here means ij1
#: disambiguated something new, and one fewer means a collision stopped happening.
DISAMBIGUATED = {
    "File > Import > Image...": "File > Import > Image... ",
    "File > Export > Image...": "File > Export > Image...  ",
    "File > Export > Table...": "File > Export > Table...  ",
}

#: The spelling census over the 52 `command:` rows, asserted because both spellings are
#: load-bearing and a reader that handled one would still find 37 of 52 and look correct.
#: `scifio`, `script-editor` and `scijava-ui-swing` are among the array-spelled ones.
SPELLINGS = {"menuPath": 37, "menu": 15}

#: One index entry that declares a menu path.
Entry = collections.namedtuple("Entry", "klass jar spelling path")


def class_path(ijpath):
    """The jars SciJava's own class loader reads the index out of: `jars/` then `plugins/`.

    **Not `rglob`, and not `plugins/` alone.** ADR 0017's #76 addendum already established
    this population for `plugins.config` — `ClassLoader.getResources` over both roots — and
    the index is found the same way. `rglob` would add the bundled JRE's 28 jars, which are
    not on Fiji's class path; `plugins/` alone holds **5** of the 61 index-bearing jars and
    would be the hand-picked list #76 was asked to avoid.
    """
    app = pathlib.Path(ijpath)
    return (sorted((app / "jars").glob("*.jar"))
            + sorted((app / "plugins").glob("*.jar")))


#: `index_jars`' per-jar verdicts, keyed `(path, st_mtime_ns, st_size, INDEX_KEY)` and
#: holding either the decoded index text or `_ABSENT`. Immutable values only, so no caller
#: can poison it; bounded by `_CACHE_MAX` with oldest-first eviction. Unreadable jars are
#: never stored. A key that moved is simply a miss, and the stale entry ages out.
_JAR_CACHE = {}
_CACHE_MAX = 4096
_ABSENT = object()


def _stat_key(jar):
    """`(path, mtime_ns, size, INDEX_KEY)` for a jar, or `None` if it cannot be stat'ed."""
    try:
        st = os.stat(jar)
    except OSError:
        return None
    return (os.fspath(jar), st.st_mtime_ns, st.st_size, INDEX_KEY)


def _remember(key, jar, verdict):
    """Store a verdict unless the jar changed while it was being read."""
    if key is None or _stat_key(jar) != key:
        return
    if len(_JAR_CACHE) >= _CACHE_MAX:
        del _JAR_CACHE[next(iter(_JAR_CACHE))]
    _JAR_CACHE[key] = verdict


def index_jars(ijpath):
    """The jars on the class path that carry `INDEX_KEY`, in class-path order.

    **A `bytes.find` pre-test before opening any zip**, which is ADR 0017 #76's own
    measured trick applied to a second question. Reading each jar's bytes and testing for
    the key name costs 245 ms over 531 jars and yields 61 candidates with **zero** false
    positives on this install; opening all 531 with `zipfile` costs 659 ms, because it
    builds an object per entry. So the pre-test is 287 ms against 659 for an identical
    answer, and a false positive would cost only the zip open that confirms it.

    **Each jar's verdict is cached, validated by `stat`** (see `_JAR_CACHE`): the directory
    is walked fresh on every call, so an added or removed jar is always reflected, and a
    jar is only re-read when its mtime or size moved. The cache holds only a `str` or
    `_ABSENT`, both immutable, and `out` is a fresh list on every call.
    """
    import zipfile

    needle = INDEX_KEY.encode("utf-8")
    out = []
    for jar in class_path(ijpath):
        key = _stat_key(jar)
        cached = _JAR_CACHE.get(key) if key is not None else None
        if cached is not None:
            if cached is not _ABSENT:
                out.append((jar, cached))
            continue
        try:
            with open(jar, "rb") as fh:
                if needle not in fh.read():
                    _remember(key, jar, _ABSENT)
                    continue
            z = zipfile.ZipFile(jar)
        except Exception:
            # An unreadable jar is not an absent one, and it is reported as its own finding
            # rather than silently skipped -- `install_drift`'s rule for a config it cannot
            # read. `unreadable:` below. **Never cached**: the failure may be transient.
            out.append((jar, None))
            continue
        with z:
            if INDEX_KEY in z.namelist():
                raw = z.read(INDEX_KEY).decode("utf-8", "replace")
                out.append((jar, raw))
                _remember(key, jar, raw)
            else:
                _remember(key, jar, _ABSENT)
    return out


def objects(raw):
    """The concatenated JSON objects in one index file.

    `raw_decode` in a loop: the file is a *stream* of objects, not an array, so `json.load`
    raises on the second one. A trailing decode error ends the stream rather than raising,
    because a truncated index is a fact about the jar and `truncated:` reports it.
    """
    decoder, i, out = json.JSONDecoder(), 0, []
    while i < len(raw):
        while i < len(raw) and raw[i].isspace():
            i += 1
        if i >= len(raw):
            break
        try:
            obj, i = decoder.raw_decode(raw, i)
        except ValueError:
            break
        out.append(obj)
    return out


def components(values):
    """`(spelling, [component])` for one entry's menu path, or `None` if it declares none.

    `org.scijava.MenuPath`'s rule, transcribed: split a flat path on `>` and trim every
    component. The `menu` array arrives pre-split, so trimming is all that is left — and
    it is applied to both, because `scifio` and `scijava-table` write array labels with
    their own stray spaces.
    """
    flat = values.get("menuPath")
    if flat is not None:
        parts = flat.split(FLAT_SEPARATOR)
    elif isinstance(values.get("menu"), list):
        parts = [m.get("label", "") for m in values["menu"]]
    else:
        return None
    spelling = "menuPath" if flat is not None else "menu"
    parts = [p.strip() for p in parts]
    # An entry whose every component is empty declares no path. Tested rather than
    # assumed: `">".join([])` is `""` but `">".join(["", ""])` is `">"`, which is truthy
    # and would have entered the table as a row with no label.
    if not any(parts):
        return None
    return spelling, parts


def declarations(ijpath):
    """**Every** `Entry` the install's indexes declare, in class-path order, undeduplicated.

    Undeduplicated on purpose, and the first draft of this module got it wrong in a way
    worth recording: it deduplicated here, which made `collides:` in `findings` **impossible
    to fire** — a `Counter` over an already-unique list cannot exceed 1. That is #156's
    unreachable-clause defect exactly, in a clause written to guard against it. So the
    dedup moved to `menu_paths`, where it is the lookup's own business, and this function
    reports what the bytes say.
    """
    out = []
    for jar, raw in index_jars(ijpath):
        if raw is None:
            continue
        for obj in objects(raw):
            got = components(obj.get("values", {}))
            if got is None or "class" not in obj:
                continue
            spelling, parts = got
            out.append(Entry(obj["class"], os.path.basename(jar), spelling,
                             PATH_SEPARATOR.join(parts)))
    return out


def menu_paths(ijpath):
    """`{class: menu path}` — the reader #199 asked for, and what `install_drift` diffs.

    First declaration wins on a repeated class, in class-path order. That is a **measured**
    tie-break rather than a policy: 220 classes declare a path on this install and none is
    declared twice, so it has never fired — and `findings`' `collides:` says so if it
    starts to, because two jars disagreeing about a class's menu path is a fact somebody
    wants told rather than silently resolved.
    """
    out = {}
    for e in declarations(ijpath):
        out.setdefault(e.klass, e.path)
    return out


def measured_command_rows(inventory=INVENTORY):
    """`{class: path}` for the inventory's `command:` rows — Fiji's own answer, committed.

    The **other** side of every comparison here, and neither side is PyFiji's tree: this is
    what the running Fiji drew, written by the walk in `command-inventory.tsv`, and
    `menu_paths` is what the install's bytes declare. `install_drift`'s *two sources,
    neither of them the subject* rule.

    `QUOTE_NONE`, like every other reader of this file: `props_value` opens with a `"` and
    Python's csv module would strip it.
    """
    import csv

    out = {}
    with open(inventory, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if row["menu"] != "<popup>" and row["entry"].startswith("command:"):
                out[row["entry"][len("command:"):]] = row["path"]
    return out


def agrees(declared, measured, disambiguated=None):
    """Whether one declared path and one measured path are the same row.

    Equal, or equal once ij1's disambiguating trailing space is allowed for — and only for
    the three rows `DISAMBIGUATED` names. Not a general `rstrip`: the whole point of
    `command-inventory.md`'s *37 labels end in a space* is that trimming merges commands.
    """
    allowed = DISAMBIGUATED if disambiguated is None else disambiguated
    return declared == measured or allowed.get(declared) == measured


def findings(ijpath, inventory=INVENTORY, spellings=None, disambiguated=None):
    """Every complaint, tagged, so a test can name one clause rather than an exit code.

    `docs/agents/testing-instruments.md`'s house style: the tag before the first colon is
    what `tests/test_scijava_index.py` asserts, one planted fault per clause.

    **`spellings` and `disambiguated` are injectable so that each clause can be planted
    alone**, and that is a testability fix rather than a knob. Both default to the module
    constants, which are the team's install; both are *absolute* counts over that install,
    so a synthetic fixture would trip them whatever else it was testing and no test could
    isolate a third clause. `tests/test_scijava_index.py` passes the census its own fixture
    implies. Nothing in `tools/` or `src/` overrides either.
    """
    spellings = SPELLINGS if spellings is None else spellings
    allowed = DISAMBIGUATED if disambiguated is None else disambiguated
    out = []
    jars = index_jars(ijpath)
    if not jars:
        out.append(f"blind: no jar on {ijpath}'s class path carries {INDEX_KEY} -- "
                   f"{len(class_path(ijpath))} jar(s) read. Either the install has no "
                   f"SciJava plugins or the key was renamed, and this module reports "
                   f"nothing wrong in both cases. #170 is what that costs.")
        return out

    for jar, raw in jars:
        if raw is None:
            out.append(f"unreadable: {os.path.basename(jar)} names {INDEX_KEY} in its "
                       f"bytes and could not be opened as a zip; an unreadable index is "
                       f"not an absent one")
        elif not objects(raw):
            out.append(f"truncated: {os.path.basename(jar)} carries {INDEX_KEY} and it "
                       f"yields no JSON object; {len(raw)} character(s) read")

    declared = menu_paths(ijpath)
    counted = collections.Counter(e.klass for e in declarations(ijpath))
    for klass, n in sorted(counted.items()):
        if n > 1:                                            # never fired: see `menu_paths`
            out.append(f"collides: {klass} is declared by {n} jars, so `class` is not a "
                       f"key over this class path and menu_paths() is dropping one")

    measured = measured_command_rows(inventory)
    for klass in sorted(measured):
        if klass not in declared:
            out.append(f"unnamed: {measured[klass]!r} is a command: row and no index on "
                       f"the class path names {klass}")
    spelling = collections.Counter(e.spelling for e in declarations(ijpath)
                                  if e.klass in measured)
    if dict(spelling) != spellings:
        out.append(f"spelling: the command: rows split {dict(spelling)} across the two "
                   f"annotation spellings, against {spellings}; both are load-bearing and "
                   f"a reader handling one would still find 37 of 52 and look correct")

    for klass in sorted(set(measured) & set(declared)):
        if not agrees(declared[klass], measured[klass], allowed):
            out.append(f"path: {klass} is measured at {measured[klass]!r} and its own jar "
                       f"declares {declared[klass]!r}")

    # The inventory read the other way round. Not a join over a committed column -- it is
    # this function's own dict inverted, and `measured_command_rows` already keyed it.
    klass_at = {path: klass for klass, path in measured.items()}
    live = {declared_path: measured_path
            for declared_path, measured_path in allowed.items()
            if declared.get(klass_at.get(measured_path)) == declared_path}
    if live != allowed:
        out.append(f"disambiguated: {len(live)} of the {len(allowed)} rows whose "
                   f"measured label carries ij1's disambiguating trailing space still do; "
                   f"missing {sorted(set(allowed) - set(live))}")
    return out


def report(ijpath, inventory=INVENTORY):
    """The census, as lines. What a reader wants to see before the 220 rows."""
    jars = index_jars(ijpath)
    all_entries = declarations(ijpath)
    measured = measured_command_rows(inventory)
    declared = {e.klass: e for e in all_entries}
    exact = sum(1 for k in measured
                if k in declared and declared[k].path == measured[k])
    out = [f"{len(class_path(ijpath))} jars on the class path, {len(jars)} carrying "
           f"{INDEX_KEY}",
           f"{len(all_entries)} plugin(s) declaring a menu path, "
           f"{sum(1 for e in all_entries if e.spelling == 'menuPath')} flat and "
           f"{sum(1 for e in all_entries if e.spelling == 'menu')} as an array",
           f"{sum(1 for k in measured if k in declared)} of the {len(measured)} "
           f"command: rows are named by the install's own index",
           f"{exact} of them character for character; "
           f"{len(measured) - exact} carry ij1's disambiguating trailing space "
           f"({', '.join(sorted(DISAMBIGUATED))})"]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ijpath", required=True, metavar="DIR",
                    help="the install whose annotation indexes to read")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 when the index and the committed measurement disagree")
    ap.add_argument("--paths", action="store_true",
                    help="print every class and the menu path its own jar declares")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.ijpath):
        ap.error(f"no install at {args.ijpath}")

    bad = findings(args.ijpath)
    if bad:
        print("the install's annotation index and the committed measurement disagree:")
        for line in bad:
            print("   ", line)
        print("\nNothing here is PyFiji's doing; which direction, per row:\n"
              f"  python tools/install_drift.py --ijpath {args.ijpath}")
        return 1 if args.check else 0

    print(*report(args.ijpath), sep="\n")
    if args.paths:
        print()
        for e in sorted(declarations(args.ijpath), key=lambda e: (e.path, e.klass)):
            print(f"  {e.path}\t{e.klass}\t{e.jar}\t{e.spelling}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
