"""Compare PyFiji's `File ▸ Save As ▸ Results...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/measurements_writer_survey.py --write-synth
    .venv/Scripts/python.exe tools/measurements_writer_survey.py --measure
    .venv/Scripts/python.exe tools/measurements_writer_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `roi_writer_survey` and
`xy_writer_survey` gave the pair one and two props lines above this row: an unattended session
cannot type a `jjs` command line, and the same measurement behind a tool's flag can. Findings
in `docs/wayfinder/measurements-writer-rows.md`
([#373](https://github.com/aseeber/PyFiji/issues/373)).

WHAT A CASE IS, AND WHY THE DOOR IS A COLUMN
============================================

A case is **a table, a door and a basename**. The door is the point: `MeasurementsWriter.save`
has three arms and they end at *two* writers — `ResultsTable.saveAndRename` on `:20` and `:35`,
`ResultsTable.save` on `:44` — which differ by one private field whose only effect is to
rename the table. Not a byte of the file moves. So `door` is a column and the table is
recorded **after** every call: `title2`, `delim2`, `rownums2`, `quote2`, `size2`, `headings2`.

That is [#430](https://github.com/aseeber/PyFiji/issues/430)'s lesson read forward. Its
reference could not see `RoiEncoder.java:82-83` mutating the selection it was handed, because
every column graded the blob; this one grades the subject too, and two of its findings are
only in those columns.

NOTHING HERE IS GATED, AND THE ROW STILL REFUSES
=================================================

`GATED` is empty and that is not the same as the row running. Every case drives a door
**below** the chooser — `results_table.save`, `save_and_rename`, `save_as`, and
`measurements_writer.MeasurementsWriter.save` with a path already in hand — and a click has
no path, so `measurements_writer.MENU_GAPS` names `ij.io.SaveDialog` and the label answers
`NeedsMechanism`. What this reference grades is therefore the whole of the row except the one
statement that stops it, which is exactly the claim `roi_writer_survey` makes one props line
up and the reason both tools exist.

THE FOUR BAD-PATH CASES NEVER CREATE THE DIRECTORY THEY NAME
=============================================================

`missing/out.csv` is under `build/measurements-writer-{out,py}` and `missing/` is not made by
either side. It is the input, not an accident: `saveAs` sets `delimiter` at `:1370`, opens the
stream at `:1372` and restores the delimiter at `:1388`, so a throw between them is the only
way to observe that `save`'s catch (`:1346`) is the only thing that repairs it.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "measurements-writer-synth"
OUT = REPO / "build" / "measurements-writer-py"
REFERENCE = REPO / "docs" / "wayfinder" / "measurements-writer-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "measurements-writer-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "measurements_writer_reference.js"

MISSING = "<absent>"

#: Empty, and `compare` prints the fact rather than the absence — a gate that is not printed
#: is a gate nobody re-examines. See the module docstring on why an empty `GATED` is not the
#: same claim as *the row runs*.
GATED: dict[str, str] = {}

#: The eleven tables, mirrored from `tools/measurements_writer_reference.js`'s `makeTable`.
#: The set is chosen around **what `saveAs` reads**: `empty` and `cols` are the two halves of
#: `emptyTable` (`:1361`), `noheads` and `rownums` two different suppressions of the header,
#: `label` and `string` the two different things the comma switches on (`:714-715`'s `,`→`;`
#: against `:723-726`'s quoting), and `titled`/`results` the two sides of `saveAndRename`'s
#: `:1353` guard.
RECIPES = ("empty", "cols", "two", "rownums", "noheads", "label", "string", "nan",
           "wide", "titled", "results")

#: `door` is which of the three writers this row reaches is called. `saveas` is here because
#: `save` is *only* a `try`/`catch` around it and the catch's second statement is the finding
#: of `docs/wayfinder/measurements-writer-rows.md` §3.
DOORS = ("save", "rename", "saveas", "writer")

CASES: dict[str, dict] = {
    "empty": {"table": "empty", "door": "save", "fname": "out.csv"},
    "cols": {"table": "cols", "door": "save", "fname": "out.csv"},
    "two": {"table": "two", "door": "save", "fname": "out.csv"},
    "two-txt": {"table": "two", "door": "save", "fname": "out.txt"},
    "rownums": {"table": "rownums", "door": "save", "fname": "out.csv"},
    "rownums-txt": {"table": "rownums", "door": "save", "fname": "out.txt"},
    "noheads": {"table": "noheads", "door": "save", "fname": "out.csv"},
    "noheads-txt": {"table": "noheads", "door": "save", "fname": "out.txt"},
    "label": {"table": "label", "door": "save", "fname": "out.csv"},
    "label-txt": {"table": "label", "door": "save", "fname": "out.txt"},
    "string": {"table": "string", "door": "save", "fname": "out.csv"},
    "string-txt": {"table": "string", "door": "save", "fname": "out.txt"},
    "nan": {"table": "nan", "door": "save", "fname": "out.csv"},
    "nan-txt": {"table": "nan", "door": "save", "fname": "out.txt"},
    "wide": {"table": "wide", "door": "save", "fname": "out.csv"},
    "wide-txt": {"table": "wide", "door": "save", "fname": "out.txt"},
    "titled": {"table": "titled", "door": "save", "fname": "out.csv"},
    "results": {"table": "results", "door": "save", "fname": "out.csv"},
    "rename-titled": {"table": "titled", "door": "rename", "fname": "out.csv"},
    "rename-titled-txt": {"table": "titled", "door": "rename", "fname": "out.txt"},
    "rename-results": {"table": "results", "door": "rename", "fname": "out.csv"},
    "rename-plain": {"table": "two", "door": "rename", "fname": "out.csv"},
    "saveas": {"table": "two", "door": "saveas", "fname": "out.csv"},
    "saveas-bad": {"table": "two", "door": "saveas", "fname": "missing/out.csv"},
    "save-bad": {"table": "two", "door": "save", "fname": "missing/out.csv"},
    "rename-bad": {"table": "titled", "door": "rename", "fname": "missing/out.csv"},
    "upper": {"table": "two", "door": "save", "fname": "out.CSV"},
    "noext": {"table": "two", "door": "save", "fname": "out"},
    "tsvext": {"table": "two", "door": "save", "fname": "out.tsv"},
    "writer": {"table": "two", "door": "writer", "fname": "out.txt"},
    "writer-csv": {"table": "two", "door": "writer", "fname": "out.csv"},
    "writer-empty": {"table": "empty", "door": "writer", "fname": "out.txt"},
    "writer-cols": {"table": "cols", "door": "writer", "fname": "out.csv"},
    "writer-titled": {"table": "titled", "door": "writer", "fname": "out.csv"},
    "writer-bad": {"table": "two", "door": "writer", "fname": "missing/out.csv"},
}

#: The columns `--compare` grades, in the order the reference writes them. `case`, `table`,
#: `door` and `fname` are the key and are not graded — they are what the case *is*. Two more
#: are recorded and not graded, each for its own reason:
#:
#: * `threw`, because it is the exception's **class**, which no port can match:
#:   `FileNotFoundException` against `FileNotFoundError`, and `ij1/binary_processor.py:241`
#:   fixes the shape of that translation. `outcome` is the same fact graded, and `errhead` is
#:   the message ij1 wrote with the path taken off it, which **is** graded.
#: * `log`, because nothing on any path here writes to stdout. The column is there so a
#:   future `IJ.log` shows up in the table rather than in nobody's console.
GRADED = ("outcome", "returned", "errhead", "bytes", "md5", "text",
          "title2", "delim2", "rownums2", "quote2", "size2", "headings2")


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def make_table(kind: str):
    """One recipe, built against `ij1/results_table.py`.

    Mirrored from `tools/measurements_writer_reference.js`'s `makeTable` rather than shared:
    the two are two spellings of one rule and `env.table.<recipe>` is the assertion that they
    agree, which `mirror_check` diffs before a single graded cell.

    **The one place the two spellings cannot be the same shape** is `titled` and `results`.
    `ResultsTable.title` is `private` in ij1 with no setter — `show(String)` writes it at
    `:1070` and needs a `TextWindow` — so the oracle opens the field with
    `Field.setAccessible(true)` and this side writes the attribute. That difference is the
    row's §4 and is why `env.reflect.title` is recorded.
    """
    on_path()
    from pyfiji.ij1.results_table import ResultsTable

    rt = ResultsTable()
    if kind == "empty":
        return rt
    if kind == "cols":
        rt.increment_counter()
        rt.add_value("Area", 1.0)
        rt.delete_row(0)
        return rt
    if kind == "label":
        rt.increment_counter()
        rt.add_label("Label", "a,b")
        rt.add_value("V", 1.0)
        return rt
    if kind == "string":
        rt.increment_counter()
        rt.add_value("Name", "x,y")
        rt.add_value("V", 2.0)
        return rt
    if kind == "nan":
        rt.increment_counter()
        rt.add_value("Area", math.nan)
        rt.add_value("Mean", 1.0)
        rt.increment_counter()
        rt.add_value("Area", 5.0)
        rt.add_value("Mean", math.nan)
        return rt
    if kind == "wide":
        rt.set_precision(6)
        for i in range(3):
            rt.increment_counter()
            rt.add_value("Area", 1.0 / (i + 7))
            rt.add_value("Mean", 1000000.0 + i)
        return rt
    for i in range(2):
        rt.increment_counter()
        rt.add_value("Area", 10.0 + i)
        rt.add_value("Mean", 1.0 / (i + 3))
    if kind == "rownums":
        rt.show_row_numbers(True)
    if kind == "noheads":
        rt.save_column_headings(False)
    if kind == "titled":
        rt.title = "My Data"
    if kind == "results":
        rt.title = "Results"
    return rt


def table_description(rt) -> str:
    """Everything about a table that a writer can read, in one cell.

    The same ten facts the oracle's `tableDescription` records, in the same order. `title` is
    the **attribute** and never `get_title()`, which writes `"Results"` into the accumulator
    as it answers (`:1577-1578`) — asking the question would answer it.
    """
    rows = [rt.get_row_as_string(i) for i in range(rt.size())]
    return " ".join([
        f"size={rt.size()}",
        f"last={rt.get_last_column()}",
        # `null` and not `None`: the oracle concatenates a Java field into a string and this
        # cell is compared to that one character for character.
        "title=" + ("null" if rt.title is None else rt.title),
        "delim=" + _cell(rt.delimiter),
        "rn=" + ("true" if rt.show_row_numbers() else "false"),
        "heads=" + ("true" if rt.save_column_headers else "false"),
        f"prec={rt.precision}",
        "quote=" + ("true" if rt._quote_commas else "false"),
        "hdr=" + _cell(rt.get_column_headings()),
        "rows=" + _cell("|".join(rows)),
    ])


def write_synth() -> int:
    """Print every table and what each recipe makes of it.

    Nothing downstream reads a file — both sides build from the rule — so this is a
    **listing**, and its job is to make a recipe edit visible before the jjs step runs rather
    than after it. `roi_writer_survey.write_synth`'s wording and its reason.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    listing = {"tables": {k: table_description(make_table(k)) for k in RECIPES},
               "doors": {d: sorted(n for n, c in CASES.items() if c["door"] == d)
                         for d in DOORS}}
    (SYNTH / "recipes.json").write_text(json.dumps(listing, indent=2), encoding="utf-8")
    for name in RECIPES:
        print(f"table {name:9s} {listing['tables'][name]}")
    for door in DOORS:
        print(f"door  {door:9s} {len(listing['doors'][door])} case(s)")
    print(f"\n{len(RECIPES)} tables and {len(CASES)} cases under {SYNTH}")
    return 0


# --------------------------------------------------------------------- the oracle
def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument**: the oracle catches a failed case into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would go
    on to `--compare` against a table with a hole in it and report the hole as agreement.
    `outcome` is the tell, and so are `windows.open` and `threads.timed.out` — a non-zero in
    either means a modal dialog reached somebody's desktop, which is the one thing this
    instrument is built not to do.

    **Four cases are expected to be `THREW`**, the ones whose basename is under `missing/`,
    so the check below asks for the outcome each case is *supposed* to have rather than for
    `OK` everywhere. `writer-bad` is not one of them: `MeasurementsWriter.save` returns
    `ResultsTable.save`'s `false` and swallows the throw.

    **The three window cells are checked and not merely recorded.** `front.window`,
    `is.results.window` and `frame.results` are the three tests
    `measurements_writer.MeasurementsWriter.save` walks past, and a run in which any of them
    was true would have measured a different arm of the class than the one this port is
    transcribed against.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves its output directory and both
    TSVs off `System.getProperty("user.dir")`.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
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
    if env.get("threads.timed.out") != "0":
        print(f"the oracle timed out on {env.get('threads.timed.out')} case(s), which means "
              f"a thread was sitting in a modal setVisible(true)", file=sys.stderr)
        return 1
    if env.get("windows.open") != "0" or env.get("frames.up") != "0":
        print(f"the oracle left {env.get('windows.open')} window(s) showing and "
              f"{env.get('frames.up')} AWT frame(s) — nothing here should build one",
              file=sys.stderr)
        return 1
    for key in ("front.window", "frame.results"):
        if env.get(key) != "<null>":
            print(f"{key} was {env.get(key)!r} — the run measured a windowed arm",
                  file=sys.stderr)
            return 1
    if env.get("is.results.window") != "false":
        print(f"is.results.window was {env.get('is.results.window')!r} — the run measured "
              f"MeasurementsWriter.save:21 rather than :27-45", file=sys.stderr)
        return 1
    reference = read_reference()
    want = {name: expected_outcome(case) for name, case in CASES.items()}
    bad = [r["case"] for r in reference if r["outcome"] != want.get(r["case"])]
    if bad or len(reference) != len(CASES):
        print(f"{len(reference)} of {len(CASES)} case(s) recorded, "
              f"{len(bad)} unexpected: {', '.join(bad) or '-'}", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, 0 window(s) showing, "
          f"ext={env.get('prefs.default.results.extension')}, "
          f"encoding={env.get('file.encoding')}")
    return 0


def expected_outcome(case: dict) -> str:
    """`THREW` for the one door that does not catch, on the one basename that fails.

    `saveas` is `ResultsTable.saveAs`, which declares `IOException` and has no `try` in it;
    every other door wraps it. So the only case that reaches the driver's `catch` is a
    `saveas` under `missing/`, and `save-bad`, `rename-bad` and `writer-bad` are all `OK`
    with a `false` in `returned`.
    """
    return "THREW" if case["door"] == "saveas" and "missing/" in case["fname"] else "OK"


def _reset() -> None:
    """Every singleton a drive touches, back to where it started.

    **`prefs.reset()` and no `load`** — #89's rule: `prefs.load(None)` runs ij1's own search
    and finds the install's real `IJ_Prefs.txt`. Two preferences are read on this row's path —
    `dontSaveRowNumbers` at `ResultsTable.java:1376` and `dontSaveHeaders` at `:70` — and
    `env.prefs.dont.save.row.numbers` and `env.prefs.dont.save.headers` are what make *"the
    oracle read the defaults too"* a checkable claim rather than an asserted one.

    **`analyzer.set_results_table(None)` and not `reset()`**: the `writer` door swaps the
    accumulator, and a case that inherited the previous case's table would be measuring the
    case before it.
    """
    on_path()
    from pyfiji.ij1 import analyzer, macro, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()
    analyzer.set_results_table(None)
    IJ.set_macro_running(False)
    IJ.logs.clear()
    IJ.progress.clear()
    IJ.get_error_message()


def answers(name: str, case: dict) -> dict[str, str]:
    """PyFiji's whole answer for one case, keyed the way the reference's columns are.

    One call, then the file and then the subject — in that order and never the other way
    round, because `get_column_headings` renders with the table's *current* delimiter and the
    whole of §3 is that a throw leaves it moved.
    """
    on_path()
    from pyfiji.ij1 import analyzer, measurements_writer
    from pyfiji.ij1.ij import IJ

    _reset()
    target = OUT / case["fname"]
    target.parent.parent.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()
    # `missing/` is never created — see the module docstring.

    rt = make_table(case["table"])
    row = {"outcome": "OK", "returned": MISSING, "threw": "<null>"}
    try:
        if case["door"] == "save":
            row["returned"] = _bool(rt.save(str(target)))
        elif case["door"] == "rename":
            row["returned"] = _bool(rt.save_and_rename(str(target)))
        elif case["door"] == "saveas":
            rt.save_as(str(target))
        elif case["door"] == "writer":
            analyzer.set_results_table(rt)
            row["returned"] = _bool(
                measurements_writer.MeasurementsWriter().save(str(target)))
        else:                                                   # pragma: no cover
            raise AssertionError(f"unknown door {case['door']}")
    except Exception as e:                                      # noqa: BLE001
        row["outcome"] = "THREW"
        row["threw"] = type(e).__name__
    # Read once and last: `get_error_message` clears the slot as it reads, so a second reader
    # would find nothing and record agreement.
    row["errhead"] = _first_line(IJ.get_error_message())
    row.update(_blob_cells(target))
    row["title2"] = "<null>" if rt.title is None else _cell(rt.title)
    row["delim2"] = _cell(rt.delimiter)
    row["rownums2"] = _bool(rt.show_row_numbers())
    row["quote2"] = _bool(rt._quote_commas)
    row["size2"] = str(rt.size())
    row["headings2"] = _cell(rt.get_column_headings())
    return row


def _bool(value) -> str:
    """Java's spelling of a boolean, which is what the oracle wrote."""
    return "true" if value else "false"


def _first_line(message) -> str:
    """The first line of `IJ.error`'s message — the only part that carries no path."""
    if message is None:
        return "<null>"
    return _cell(str(message).split("\n", 1)[0])


def _blob_cells(target: pathlib.Path) -> dict[str, str]:
    """`bytes`, `md5` and `text` for one save, or the absent triple.

    Decoded as UTF-8 to match the oracle's `new java.lang.String(bytes, "UTF-8")`. The write
    itself is in the platform charset on both sides (`results_table.PLATFORM_CHARSET` against
    `PrintWriter`'s default, both `Cp1252` here), and every recipe is ASCII, so the two
    readings cannot differ — which is a claim `bytes` and `md5` check independently of `text`.
    """
    if not target.exists():
        return {"bytes": "-1", "md5": "<null>", "text": "<null>"}
    data = target.read_bytes()
    return {"bytes": str(len(data)),
            "md5": hashlib.md5(data).hexdigest(),
            "text": _cell(data.decode("utf-8"))}


def _cell(value: str) -> str:
    """One TSV cell, escaped as the oracle escapes it."""
    if value == "":
        return "<empty>"
    return value.replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def grade(reference=None):
    """`(cells, diffs, gated, per_column)` — the comparison, without printing any of it.

    Split out of `compare` so a mutation pass can read the number of cells a one-decision
    change moves **off the shipped derivation** rather than off a scratch script. #195's rule,
    and #338's restatement of it.
    """
    reference = read_reference() if reference is None else reference
    cells = 0
    gated = 0
    diffs: list[str] = []
    per_column: dict[str, int] = {}
    for row in reference:
        name = row["case"]
        if name in GATED:
            gated += len(GRADED)
            continue
        mine = answers(name, CASES[name])
        for column in GRADED:
            cells += 1
            want = row[column]
            got = mine.get(column, MISSING)
            if got == want:
                continue
            per_column[column] = per_column.get(column, 0) + 1
            diffs.append(f"{name:18s} {column:9s} ij1={_short(want)} pyfiji={_short(got)}")
    return cells, diffs, gated, per_column


def _short(value: str) -> str:
    """A cell for a diff line — `text` can be a whole file and a failure has to stay
    readable."""
    return repr(value) if len(value) <= 48 else repr(value[:45] + "...")


def mirror_check() -> list[str]:
    """The tables the two sides did **not** build identically, as lines.

    The recipes here and in `tools/measurements_writer_reference.js` are two spellings of one
    rule, and a reference that graded only the file would report a table built one column over
    as a disagreement about the writer. Ten facts a table and not one: on this row a specimen
    that differs only in `saveColumnHeaders` produces a file that differs by exactly its first
    line, and a size-and-headings check would pass a specimen whose `precision` had moved.

    This and `window_check` are the only assertions in this tool that are about the
    *instrument* rather than about the row.
    """
    env = read_env()
    bad = []
    for kind in RECIPES:
        want = env.get(f"table.{kind}", MISSING)
        got = table_description(make_table(kind))
        if want != got:
            bad.append(f"table.{kind}: ij1 built {want}, this side built {got}")
    return bad


def window_check() -> tuple[int, int, list[str]]:
    """`(asked, agreed, unexpected)` for the three window tests `save` walks past.

    `measurements_writer.MeasurementsWriter.save` does not transcribe `:18`'s
    `instanceof ij.text.TextWindow` or `:21`'s `IJ.isResultsWindow()` as branches, because
    neither has a reachable body in this port. That is a claim about **ij1's answer on the
    JVM the reference ran on**, and this is where it is checked: the oracle asked all three
    and recorded what it got, and this asks PyFiji the two of them it can.

    `is.results.window` has no PyFiji side at all — `ij.text.TextPanel` is the class that
    would set it — so it is counted as asked-and-agreed against the literal `false`, which is
    the whole of what the transcription assumes. If ij1 ever answered `true` here, `--measure`
    would have refused the run before this function was reached.
    """
    on_path()
    from pyfiji.ij1.window_manager import WindowManager

    env = read_env()
    asked = agreed = 0
    unexpected = []
    _reset()
    pairs = [("front.window", WindowManager.front_window is None),
             ("frame.results", WindowManager.get_frame("Results") is None),
             ("is.results.window", True)]
    for key, mine in pairs:
        asked += 1
        want = env.get(key, MISSING)
        theirs = want in ("<null>", "false")
        if mine and theirs:
            agreed += 1
        else:
            unexpected.append(f"{key}: ij1 {want!r}, this side "
                              f"{'absent' if mine else 'present'}")
    return asked, agreed, unexpected


def compare() -> int:
    """Diff PyFiji against the recorded reference, cell by cell."""
    reference = read_reference()
    mirrored = mirror_check()
    asked, agreed, unexpected = window_check()
    cells, diffs, gated, per_column = grade(reference)
    print(f"{len(RECIPES)} tables, {len(RECIPES) - len(mirrored)} recipe check(s) clean")
    for line in mirrored:
        print("  " + line)
    print(f"{cells} cells over {len(reference) - len(GATED)} rows: {cells - len(diffs)} "
          f"agree, {len(diffs)} differ, {gated} gated over {len(GATED)} row(s)")
    for name, why in sorted(GATED.items()):
        print(f"  gated {name}: {why}")
    if per_column:
        print("  by column: " + ", ".join(f"{k}={v}" for k, v in sorted(per_column.items())))
    for line in diffs[:20]:
        print("  " + line)
    if len(diffs) > 20:
        print(f"  ... and {len(diffs) - 20} more")
    print(f"the three window tests: {asked} asked, {agreed} agree")
    for line in unexpected:
        print("  UNEXPECTED " + line)
    return 1 if diffs or mirrored or unexpected else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="list the recipes under build/measurements-writer-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/measurements_writer_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, cell by cell")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
