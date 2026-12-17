"""Which instruments need the session they book, measured by taking it away — #161.

Three tiers, ADR 0017's:

* **derived** — the sweep walks the census, so a new Fiji-side instrument lands in
  `fiji_locks.unmeasured_sessions()` the day it is added, and the two censuses (what a header
  declares, what a JVM found) are kept level by a ratchet rather than by memory.
* **fixture** — `repoint`, `live_lines` and `difference_kind` against inputs built here, each in
  both directions. Every one of these was wrong in its first draft and the wrongness was invisible
  from the outside: a guard that read comments refused eleven instruments, a re-point that moved an
  *input* directory turned a reproducing instrument into a differing one, and a search that ignored
  mtimes would have called every instrument reproduced by matching the last launch's leftovers.
* **reference** — the committed `session-need.tsv`. Not re-run here: the sweep is a JVM per
  instrument, one of them sits on a modal dialog until its timeout, and it holds the `desktop` lock.
  `--sweep` is the re-measurement. **What is re-derived, since
  [#203](https://github.com/aseeber/PyFiji/issues/203), is every part of a committed row that is
  source arithmetic** — five outcomes decided before a JVM starts, seventeen table counts, eight
  line citations — which is a freshness check and not a re-measurement, and the difference is the
  `desktop` lock.

What is deliberately **not** asserted: that an instrument which reproduces under `jjs` would
reproduce for a *different* specimen. The sweep measures the committed specimens, and
`slice_reference.js` is the standing example of an instrument whose session requirement is a
precaution against a specimen its committed one does not reach.
"""
from __future__ import annotations

import copy
import os
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import fiji_locks as fl
import session_witness as sw

#: Five read-only scans dominate this module's wall time, and each is re-run by nearly every test
#: against a tree no test touches: `fl.census` (a read of every `tools/*.js` and `*.py`),
#: `sw.ij_jar_classes` (the whole jar's directory, once per instrument per call), `sw.committed`
#: (a walk of `docs/wayfinder/`), `sw.module_source` and `sw._sweep_functions` (the module's own
#: text, parsed over and over). Each is served from a memo keyed on what the scan actually reads --
#: the stat stamp (path, mtime, size) of its inputs -- and a hit is handed back as a copy. A test
#: that repoints `fl.TOOLS`, `fl.DESKTOP`, `fl.SESSION_NEED`, `sw.REPO`, `sw.WAYFINDER` or
#: `sw.IJ_JAR`, replaces `sw.repoint` or any wrapped function itself, or passes any argument,
#: bypasses the memo and runs the real scan.
_ORIGINAL = {
    "fl_census": fl.census, "sw_jar": sw.ij_jar_classes, "sw_committed": sw.committed,
    "sw_source": sw.module_source, "sw_functions": sw._sweep_functions,
    "sw_repoint": sw.repoint,
}
_GLOBALS = ((fl, "TOOLS", fl.TOOLS), (fl, "DESKTOP", fl.DESKTOP),
            (fl, "SESSION_NEED", fl.SESSION_NEED), (sw, "REPO", sw.REPO),
            (sw, "WAYFINDER", sw.WAYFINDER), (sw, "IJ_JAR", sw.IJ_JAR))
_DESKTOP_ITEMS = tuple(sorted(fl.DESKTOP.items()))


def _stamp(path: pathlib.Path) -> tuple | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return str(path), stat.st_mtime_ns, stat.st_size


def _pristine(wrappers: dict) -> bool:
    """True while nothing this module memoises, or reads through, has been repointed or replaced."""
    return (all(getattr(mod, name) is original for mod, name, original in _GLOBALS)
            and tuple(sorted(fl.DESKTOP.items())) == _DESKTOP_ITEMS
            and all(getattr(mod, name) is wrapper for mod, name, wrapper in wrappers["live"])
            and sw.repoint is _ORIGINAL["sw_repoint"])


def _dir_stamp(root: pathlib.Path, suffixes: tuple[str, ...] | None) -> tuple:
    """Every file under `root` (matching `suffixes`) as (name, mtime, size) -- from the listing's
    own stat, so no second call per file."""
    out = []
    with os.scandir(root) as listing:
        for entry in listing:
            if suffixes is None or entry.name.endswith(suffixes):
                stat = entry.stat()
                out.append((entry.name, stat.st_mtime_ns, stat.st_size))
    return tuple(sorted(out))


def _tree_stamp(root: pathlib.Path) -> tuple:
    """Every directory under `root` with its mtime: a file added or removed moves its directory's."""
    out = []
    stack = [root]
    while stack:
        here = stack.pop()
        with os.scandir(here) as listing:
            entries = list(listing)
        out.append((str(here), here.stat().st_mtime_ns, len(entries)))
        stack.extend(pathlib.Path(e.path) for e in entries if e.is_dir())
    return tuple(sorted(out))


def _memoised() -> tuple[dict, list]:
    wrappers: dict = {"live": []}
    census_cache: dict[tuple, dict] = {}
    jar_cache: dict[tuple, set] = {}
    committed_cache: dict[tuple, dict] = {}
    source_cache: dict[tuple, str] = {}
    functions_cache: dict[str, list] = {}

    def census():
        if not _pristine(wrappers):
            return _ORIGINAL["fl_census"]()
        key = _dir_stamp(fl.TOOLS, (".js", ".py"))
        if key not in census_cache:
            census_cache[key] = _ORIGINAL["fl_census"]()
        return copy.deepcopy(census_cache[key])

    def jar_classes():
        stamp = _stamp(sw.IJ_JAR)
        if stamp is None or not _pristine(wrappers):
            return _ORIGINAL["sw_jar"]()
        if stamp not in jar_cache:
            jar_cache[stamp] = _ORIGINAL["sw_jar"]()
        return set(jar_cache[stamp])

    def committed():
        if not _pristine(wrappers):
            return _ORIGINAL["sw_committed"]()
        key = _tree_stamp(sw.WAYFINDER)
        if key not in committed_cache:
            committed_cache[key] = _ORIGINAL["sw_committed"]()
        return dict(committed_cache[key])

    def module_source():
        stamp = _stamp(pathlib.Path(sw.__file__).resolve())
        if stamp is None or not _pristine(wrappers):
            return _ORIGINAL["sw_source"]()
        if stamp not in source_cache:
            source_cache[stamp] = _ORIGINAL["sw_source"]()
        return source_cache[stamp]

    def sweep_functions(src):
        # A pure function of `src`, keyed on the text itself, so a planted source parses afresh.
        if not _pristine(wrappers):
            return _ORIGINAL["sw_functions"](src)
        if src not in functions_cache:
            functions_cache[src] = _ORIGINAL["sw_functions"](src)
        return list(functions_cache[src])

    live = [(fl, "census", census), (sw, "ij_jar_classes", jar_classes),
            (sw, "committed", committed), (sw, "module_source", module_source),
            (sw, "_sweep_functions", sweep_functions)]
    wrappers["live"] = live
    return wrappers, live


@pytest.fixture(scope="module", autouse=True)
def _memoised_scans():
    _, live = _memoised()
    with pytest.MonkeyPatch.context() as mp:
        for mod, name, wrapper in live:
            mp.setattr(mod, name, wrapper)
        yield


def outcomes() -> dict[str, str]:
    return {rel: outcome for rel, outcome, _ in sw.read_sweep()}


# ---------------------------------------------------------------------------------------
# derived: the two censuses, kept level
# ---------------------------------------------------------------------------------------

def test_every_session_instrument_has_been_run_without_its_session():
    """The ratchet. A Fiji-side instrument nobody has swept is one whose lock is still a claim."""
    assert fl.unmeasured_sessions() == []


def test_the_sweep_covers_exactly_the_session_set():
    declared = {rel for locks, paths in fl.census().items() if "fiji-session" in locks
                for rel in paths}
    assert set(outcomes()) == declared


def test_only_a_script_is_swept_and_the_python_ones_are_named_not_a_script():
    """Three of them, and two were invisible to the census until #161 counted: `menutree.py` drives
    the Windows menu API with a `Robot`, and `prefs_isolation.py` and `launch_forms.py` are the
    launchers #149 and #160 wrote. None is a script a JVM can be handed."""
    python = sorted(rel for rel in outcomes() if not rel.endswith(".js"))
    assert python == ["tools/launch_forms.py", "tools/menutree.py", "tools/prefs_isolation.py"]
    for rel in python:
        assert outcomes()[rel] == "not-a-script"
        assert rel not in sw.jjs_instruments()


def test_the_census_finds_a_python_launcher_by_the_lock_it_takes(tmp_path, monkeypatch):
    """The positive control for the derived population. A `.py` that takes a lock is in; one that
    only reads a committed table is out — and the old rule, a hand-written list, had both of the
    repo's own launchers on the wrong side of that line."""
    takes = tmp_path / "takes_lock.py"
    takes.write_text("with fiji_locks.Lock('fiji-session'):\n    pass\n", encoding="utf-8")
    reads = tmp_path / "reads_table.py"
    reads.write_text("rows = open('docs/wayfinder/x.tsv').read()\n", encoding="utf-8")
    monkeypatch.setattr(fl, "TOOLS", tmp_path)
    monkeypatch.setattr(fl, "DESKTOP", {})
    found = {p.name for p in fl.instruments()}
    assert "takes_lock.py" in found
    assert "reads_table.py" not in found


def test_the_module_that_is_the_lock_is_not_counted_as_holding_it():
    assert fl.REPO / "tools" / "fiji_locks.py" not in fl.instruments()
    assert fl.HOLDS_LOCK.search((fl.REPO / "tools" / "fiji_locks.py").read_text(
        encoding="utf-8")), "the exclusion is load-bearing: the module does name both locks"


def test_the_instruments_that_did_not_need_the_session_keep_their_lock():
    """The ruling: they are listed so a queue can skip them, and their headers are left alone.

    Moving a header from `--launch` to `jjs` would re-attribute a committed table to a technique it
    was not taken with, which is ADR 0015's business rather than a scheduler's.
    """
    skippable = fl.declared_but_not_needed()
    assert skippable, "the sweep found none, so this list has stopped meaning anything"
    for rel in skippable:
        assert outcomes()[rel] == "reproduced"
        assert fl.needs_session(REPO / rel), f"{rel} no longer declares a session"
        assert "fiji-session" in fl.locks_for(REPO / rel)


def test_owned_tables_inverts_the_walk():
    walk, owned = sw.walk(), sw.owned_tables()
    for base, tools in walk.items():
        for rel in tools:
            assert base in owned[rel]
    assert sum(len(v) for v in owned.values()) == sum(len(v) for v in walk.values())


# ---------------------------------------------------------------------------------------
# fixture: the three helpers that were each wrong first
# ---------------------------------------------------------------------------------------

def test_live_lines_drops_comments_and_keeps_code():
    src = '// writes docs/wayfinder/foo.tsv\nvar OUT = REPO + "/build/x";\n * docs/wayfinder\n'
    live = sw.live_lines(src)
    assert "docs/wayfinder" not in live
    assert "/build/x" in live


def test_repoint_ignores_a_committed_directory_named_only_in_a_comment():
    """The positive control for the false refusal. Twenty-two headers name their findings doc, and
    the first guard read them and refused eleven instruments — three of which #160 had already
    measured as reproducing."""
    src = '// findings in docs/wayfinder/foo.md\nvar OUT = REPO + "/build/x";\n'
    patched, look = sw.repoint(src, "stem")
    assert patched == src, "a comment must not be rewritten into a scratch path"
    assert look == ["build/x"]


def test_repoint_moves_a_real_write_into_the_committed_directory():
    src = "var OUT = REPO + '/docs/wayfinder/';\n"
    patched, look = sw.repoint(src, "stem")
    assert "docs/wayfinder" not in sw.live_lines(patched)
    assert "build/stem-jjs" in patched and "build/stem-jjs" in look


def test_repoint_leaves_build_exactly_where_it_is():
    """The bug that made a reproducing instrument read as differing: `build/convert-synth` is where
    `convert_reference.js` keeps synthetic *specimens*, and moving it took the inputs away."""
    src = 'var OUT = "F:/PyFiji/build/convert-reference";\nvar S = "F:/PyFiji/build/convert-synth";\n'
    patched, look = sw.repoint(src, "convert_reference")
    assert patched == src
    assert look == ["build/convert-reference", "build/convert-synth"]


@pytest.mark.parametrize("produced,committed,expected", [
    ("a\nb\n", "a\nb\n", "identical"),
    ("ij.version\t2.14.0/1.54p\n", "ij.version\t1.54p\n", "stamp-only"),
    ("ij.class\tnull\n", "ij.class\tij.ImageJ\n", "substantive"),
    ("ij.class\tnull\nv\t1.54p\n", "ij.class\tij.ImageJ\nv\t2.14.0/1.54p\n", "substantive"),
])
def test_every_branch_of_the_difference_kind(produced, committed, expected):
    """`stamp-only` is the one worth separating: a reading that differs only in its version banner
    did not need the session for its substance. One committed table is that case, so the branch is
    not hypothetical — and the last row is the control that one stamp does not launder a real
    difference."""
    kind, _ = sw.difference_kind(produced, committed)
    assert kind == expected


def test_the_refusal_guard_says_no_to_a_source_that_still_names_the_reference():
    """The last thing between a sweep and a reference table it would overwrite, so it gets an input
    it must refuse. Inside `sweep_one` it was reachable only by a real sweep, and a mutation pass
    removing it changed nothing any test could see."""
    assert sw.safe_to_run('var OUT = REPO + "/build/x";\n')
    assert not sw.safe_to_run("var OUT = REPO + '/docs/wayfinder/';\n")
    assert sw.safe_to_run("// findings in docs/wayfinder/foo.md\nvar OUT = 1;\n")


def test_the_two_technique_probe_is_skipped_and_nothing_else_is():
    """`prefs_isolation.js` is built to answer under both techniques and its launcher stages the
    directory it writes into, so running it bare would measure the staging. Everything else runs."""
    assert sw.sweep_skip("tools/prefs_isolation.js") == (
        "records-both", sw.SWEEP_EXEMPT["tools/prefs_isolation.js"])
    assert sw.sweep_skip("tools/tiff_reference.js") is None
    assert set(sw.SWEEP_EXEMPT) <= set(sw.jjs_instruments())


def test_declared_but_not_needed_ignores_an_instrument_that_books_no_session(monkeypatch, tmp_path):
    """The `needs_session` conjunct. Nothing in the live repo can falsify it — every swept
    instrument declares a session — so the control has to be built: a `reproduced` row for an
    instrument whose header books nothing must not be reported as skippable, because there is no
    lock there to skip."""
    table = tmp_path / "session-need.tsv"
    table.write_text("instrument\toutcome\tdetail\n"
                     "tools/turboreg_reference.js\treproduced\tall 1 identical\n"
                     "tools/tiff_reference.js\treproduced\tall 2 identical\n", encoding="utf-8")
    monkeypatch.setattr(fl, "SESSION_NEED", table)
    assert not fl.needs_session(fl.REPO / "tools" / "turboreg_reference.js")
    assert fl.declared_but_not_needed() == ["tools/tiff_reference.js"]


def test_only_files_this_run_wrote_are_counted(tmp_path):
    """The mtime filter, and it is the most dangerous line in the sweep.

    `build/` keeps the last *launch*'s output, which matches the committed table by construction. A
    sweep that searched it without this filter would report `reproduced` for every instrument — the
    exact result the ticket hoped for, arrived at by measuring its own scratch directory.
    """
    import os
    stale = tmp_path / "stale.tsv"
    stale.write_text("from the last launch\n", encoding="utf-8")
    os.utime(stale, (1_600_000_000, 1_600_000_000))
    started = 1_700_000_000.0
    fresh = tmp_path / "fresh.tsv"
    fresh.write_text("from this run\n", encoding="utf-8")
    os.utime(fresh, (1_800_000_000, 1_800_000_000))
    assert [p.name for p in sw.written_since([tmp_path], started)] == ["fresh.tsv"]
    assert {p.name for p in sw.written_since([tmp_path], 0.0)} == {"stale.tsv", "fresh.tsv"}


def test_the_unmeasured_ratchet_fires_when_a_row_is_missing(monkeypatch, tmp_path):
    """`unmeasured_sessions() == []` is what a broken reader also returns."""
    empty = tmp_path / "session-need.tsv"
    empty.write_text("instrument\toutcome\tdetail\n", encoding="utf-8")
    monkeypatch.setattr(fl, "SESSION_NEED", empty)
    missing = fl.unmeasured_sessions()
    assert len(missing) == len({rel for locks, paths in fl.census().items()
                               if "fiji-session" in locks for rel in paths})


def test_declared_but_not_needed_is_empty_when_nothing_reproduced(monkeypatch, tmp_path):
    table = tmp_path / "session-need.tsv"
    table.write_text("instrument\toutcome\tdetail\ntools/tiff_reference.js\tdiffers\tx\n",
                     encoding="utf-8")
    monkeypatch.setattr(fl, "SESSION_NEED", table)
    assert fl.declared_but_not_needed() == []


def test_a_missing_sweep_table_reads_as_nobody_has_measured(monkeypatch, tmp_path):
    monkeypatch.setattr(fl, "SESSION_NEED", tmp_path / "absent.tsv")
    assert fl.measured_need() == {}


# ---------------------------------------------------------------------------------------
# reference: the committed sweep
# ---------------------------------------------------------------------------------------

#: The one instrument `safe_to_run` refuses, and the refusal is a false positive.
#: `command_effects.js` writes
#: `env("the joined table", "docs/wayfinder/command-effects.tsv, written by " + ...)` -- a string
#: it puts INTO its env table, not a path it opens -- and the guard cannot tell those apart.
#: `repoint` rewrites `/docs/wayfinder/` with a leading slash, so a mention without one survives it
#: and then trips the guard.
#:
#: **[#203](https://github.com/aseeber/PyFiji/issues/203) ruled how it is fixed and did not fix
#: it.** The ruling is that `safe_to_run` must NOT learn to tell a path from a sentence: `repoint`
#: redirects the bare spelling too, and then there is nothing to tell apart and the guard stays
#: total. That change makes this instrument run, and what a JVM makes of the largest instrument in
#: the tree is a reading behind the `desktop` lock -- so the change and the re-sweep are one
#: ticket, and this set stays at one until it runs. What #203 landed instead is why the row could
#: drift: `refused` is decided by `safe_to_run(repoint(src))` with no JVM at all, and
#: `session_witness.sweep_freshness()` now says so on every `--check`.
REFUSED = {"tools/command_effects.js"}


def test_the_sweep_refuses_exactly_the_one_false_positive_it_is_known_to_have():
    """`refused` is a gap in coverage rather than a reading, so the set is named and bounded.

    **It read `== []` until #172, and it was passing on a stale table**: re-running the sweep with a
    new instrument to census produced `refused` for `command_effects.js` on the version at `HEAD` as
    well as on the current one, so the committed `differs` row had gone stale and nothing could see
    it -- `fiji_locks.unmeasured_sessions()` and the tests here assert that every session instrument
    *appears* in the table and never that its outcome is what the sweep would produce now. That is
    #170's shape one layer up: an absence licences you to stop looking, a presence licences you to
    stop re-measuring. #203 owns both halves. Asserting a named exception is what keeps the gap
    visible; asserting zero on a table nobody re-derives is what hid it.
    """
    assert {rel for rel, o in outcomes().items() if o == "refused"} == REFUSED


#: THE INSTRUMENT WHOSE SWEEP VERDICT IS NOT A FUNCTION OF THE TREE, and #174 has the mechanism.
#:
#: This was `SWEEP_MISSES_RETAKEN = {"tools/tiff_reference.js"}` and it is now empty, because the
#: value it pinned drifts. Three readings, three sessions, `tools/tiff_reference.js` and both its
#: committed tables byte-identical throughout and `git status` clean each time: #160 wrote
#: `reproduced`, #173 measured `differs` twice consecutively, #174 measures `reproduced` twice
#: consecutively. So **"two consecutive sweeps agree" is not a stability control for this table**,
#: which is the thing #173 believed it was.
#:
#: The mechanism is `build/tiff-reference/compr/`. `tiff_reference.js:327-366` reads eight
#: compressed specimens from there, written by `tools/tiff_compressed.py --write`, and records
#: `MISSING` per specimen when they are absent. `session_witness.repoint` deliberately leaves
#: `build/` where it is -- its own docstring says a path an instrument names is not necessarily a
#: path it writes, and moving `build/convert-synth` once took the *inputs* away -- so the sweep
#: reads whatever scratch happens to be on disk. Populated, the `compr` rows match and the table
#: reproduces; empty, they read `MISSING` and it differs. `RETAKE_SKIP_PREFIX` exists for the same
#: absence on the hand-re-take route, which is why #173 found it and read it as the whole cause.
#:
#: Pinned as the SET rather than the value, so an instrument acquiring this property is a finding
#: and this one's flip is not. [#203](https://github.com/aseeber/PyFiji/issues/203) took the
#: decision and it is **stage the inputs**, not declare the dependency per instrument: declaring it
#: means telling a named `build/` path that is an INPUT from one that is an output, and
#: `repoint`'s own docstring already ruled that undecidable from source -- it is the mistake that
#: moved `build/convert-synth` and turned a reproducing instrument into a differing one. Staging
#: happens inside `--sweep`, which holds the `desktop` lock, so it lands with the re-sweep.
SWEEP_SCRATCH_DEPENDENT = {"tools/tiff_reference.js"}
SWEEP_MISSES_RETAKEN: set[str] = set()


def test_the_sweep_reaches_the_three_instruments_160_re_took_by_hand():
    """Cross-ticket: #160 re-took three instruments by hand and got byte-identical tables. The sweep
    reaches the same three from a different direction, which is what would say neither is measuring
    its own scratch directory.

    It reaches all three -- and one of the three only reaches when its scratch inputs are there,
    which is `SWEEP_SCRATCH_DEPENDENT` and is the opposite of the reassurance this test used to
    read as. A cross-check whose subject depends on gitignored scratch is still a cross-check; it
    is just not a cross-check about the tree.
    """
    reproduced = {rel for rel, o in outcomes().items() if o == "reproduced"}
    retaken = {owner for owner, _ in sw.RETAKEN.values()}
    assert retaken - reproduced == SWEEP_MISSES_RETAKEN, \
        "the sweep's disagreement with the hand re-take moved; re-read #203 before widening this"
    assert reproduced == retaken - SWEEP_MISSES_RETAKEN, \
        "the sweep now reproduces something #160 did not re-take, which is a different claim"
    # The mechanism has to still be live, or the note above is describing a repair that landed.
    assert SWEEP_SCRATCH_DEPENDENT <= retaken
    for name, (owner, _) in sw.RETAKEN.items():
        if owner in SWEEP_SCRATCH_DEPENDENT and name.endswith(".tsv"):
            assert name in sw.RETAKE_SKIP_PREFIX, \
                f"{name} no longer has a re-take skip, so the two routes no longer disagree and " \
                f"#203 may have landed -- re-read SWEEP_SCRATCH_DEPENDENT"


def test_most_of_the_session_set_genuinely_needs_the_session():
    """The ticket hoped the queue was much shorter than 27. It is shorter by three.

    Asserted as a proportion rather than a count so a new instrument does not fail it, and with the
    direction named: if this ever flips, the fan-out story on map #140 changes and wants re-reading.
    """
    counts: dict[str, int] = {}
    for outcome in outcomes().values():
        counts[outcome] = counts.get(outcome, 0) + 1
    needed = sum(n for o, n in counts.items() if o not in ("reproduced", "records-both"))
    assert needed > 3 * counts["reproduced"]


def test_the_difference_kind_separates_a_changed_reading_from_a_stamped_one():
    """Measured, not eyeballed. Two tables were inspected by hand and both were substantive, which
    is exactly the sample size that talks a session into a general claim — so the sweep records the
    kind for every unmatched table, and it finds two that are only a version banner."""
    details = [detail for _, outcome, detail in sw.read_sweep()
               if outcome in ("differs", "partial")]
    assert details, "no differing instrument left to reason about"
    assert any("substantive" in d for d in details)
    assert sum(d.count("stamp-only") for d in details) >= 1


def test_one_instrument_differs_by_nothing_but_its_own_version_banner():
    """`undo_reference.js`'s whole difference is one line — the header it prints about itself. So its
    reading of `Edit > Undo` did not need the session either, and a count that only looked at
    `reproduced` would have missed it."""
    detail = dict((rel, d) for rel, _, d in sw.read_sweep())["tools/undo_reference.js"]
    assert "stamp-only(2)" in detail and "substantive" not in detail


def test_widening_the_census_gave_the_classification_two_more_tables_to_answer_for():
    """The ratchet across two tickets. Adding the two Python launchers to the census put their env
    manifests into #160's classification, where they promptly read `unclassified` — which is the
    check doing its job, and the reason `outside-the-jvm` exists at all."""
    kinds = {base: kind for base, kind, *_ in sw.rows()}
    assert kinds["launch-forms-env.tsv"] == "outside-the-jvm"
    assert kinds["prefs-isolation-env.tsv"] == "outside-the-jvm"
    # And the table the same launcher writes from *inside* a launch is not a manifest: its live rows
    # record `ij_instance true`, so it earns a cell witness.
    assert kinds["launch-forms.tsv"] == "session-cell"


def test_menutrees_geometry_tables_are_a_sessions_reading_not_a_manifest():
    """Ten tables, written by Python, measured off a live Fiji's menus through Win32. The first draft
    of `outside-the-jvm` called them manifests because no JVM wrote the files."""
    kinds = {base: kind for base, kind, *_ in sw.rows()}
    geometry = [b for b in kinds if b.startswith("menu-geometry")]
    # Not pinned to a number: the first draft of this test said ten because the findings doc said
    # ten, and the doc said ten because a human counted a list of nine. Derived, so it cannot.
    assert geometry, "menutree.py names no geometry table any more"
    for base in geometry:
        assert kinds[base] == "session-source", base


def test_the_census_prints_the_measured_outcome_beside_the_declared_lock(capsys):
    fl.main(["--census"])
    said = capsys.readouterr().out
    assert "[reproduced]" in said
    assert "books a session and did not need one" in said
    for rel in fl.declared_but_not_needed():
        assert rel in said


# ---------------------------------------------------------------------------------------
# derived: the sweep table's freshness, without the sweep — #203
# ---------------------------------------------------------------------------------------
#
# Eleven clauses over a table nobody re-runs. Each is planted below against a base that is green
# by construction rather than against the live table, because the doc counts are a function of the
# rows: doctoring one row of the real table moves two of this document's cells with it, and the
# plant would trip three clauses and prove nothing about any of them (#213's sibling rule).

#: Three real instruments, one per branch this check reasons about: an outcome the source decides,
#: one it re-derives a table count for, and one whose `threw` cites a line.
def base_rows() -> list[tuple[str, str, str]]:
    return [
        ("tools/command_effects.js", "refused",
         "the patched source still names the committed directory"),
        ("tools/tiff_reference.js", "reproduced", "all 2 identical"),
        ("tools/menubar_fiji.js", "threw",
         "F:\\PyFiji\\build\\session-need\\menubar_fiji.js:48 "
         'TypeError: null has no such function "pack"'),
    ]


def doc_for(swept: list[tuple[str, str, str]], vocabulary: dict[str, str] | None = None) -> str:
    """A findings doc whose two tables agree with `swept` — so a plant is the only difference.

    Only outcomes the sweep can actually return go in the glossary: an outcome outside the
    vocabulary is `vocab:`'s finding, and a doc clause restating it would be a complaint about
    another complaint's rows.
    """
    counts: dict[str, int] = {}
    for _, outcome, _ in swept:
        counts[outcome] = counts.get(outcome, 0) + 1
    lines = ["| outcome | instruments | |", "| --- | --: | --- |"]
    lines += [f"| `{o}` | {n} | why |" for o, n in sorted(counts.items())]
    lines.append(f"| **total** | **{len(swept)}** | every one |")
    lines.append("## 1. the glossary")
    known = sw.sweep_vocabulary() if vocabulary is None else vocabulary
    lines += [f"| `{o}` | what it means |" for o in sorted(counts) if o in known]
    lines.append("## 2. and nothing below here is read")
    return "\n".join(lines) + "\n"


def fresh(**doctored) -> list[str]:
    """`sweep_freshness` over the green base, with whatever this plant changed."""
    swept = doctored.pop("swept", None) or base_rows()
    kw = {"swept": swept, "owned": sw.owned_tables(), "declared": {},
          "doc": doc_for(swept), "src": sw.module_source()}
    kw.update(doctored)
    return sw.sweep_freshness(**kw)


def fresh_tags(**doctored) -> set[str]:
    return {f.split(":", 1)[0] for f in fresh(**doctored)}


def test_the_committed_sweep_table_is_still_consistent_with_the_tree():
    """The ratchet itself, and the reason the eleven plants below are worth having.

    This is the assertion `unmeasured_sessions()` was standing in for and could not make: it says
    every part of every committed row that **is** source arithmetic still agrees with the source.
    It does not say a JVM would answer the same way — `--sweep` is still the only thing that does,
    and it costs the `desktop` lock.
    """
    assert sw.sweep_freshness() == []


def test_the_base_the_plants_are_measured_against_is_green():
    """A plant that fires beside a standing complaint has measured nothing."""
    assert fresh() == []


def test_five_rows_are_decided_before_a_jvm_starts_and_the_stale_one_was_one_of_them():
    """The finding. `refused`, `records-both` and `not-a-script` are source predicates, so the one
    outcome in the whole vocabulary that never needed a session is the one a presence check let
    drift for two tickets."""
    decided = {rel: sw.decided_offline(rel)[0] for rel, *_ in sw.read_sweep()
               if sw.decided_offline(rel) is not None}
    assert decided == {
        "tools/command_effects.js": "refused",
        "tools/launch_forms.py": "not-a-script",
        "tools/menutree.py": "not-a-script",
        "tools/prefs_isolation.js": "records-both",
        "tools/prefs_isolation.py": "not-a-script",
    }
    # And it is computed rather than read: every one of the five agrees with the committed row.
    committed = outcomes()
    for rel, word in decided.items():
        assert committed[rel] == word
    assert set(decided.values()) <= set(sw.sweep_vocabulary())


def test_the_stale_clause_fires_on_the_row_that_actually_went_stale():
    """#172's finding, replayed: `command_effects.js` committed as `differs` while the source says
    `refused`. This is the clause that would have caught it, and it needs no JVM to say so."""
    was = [("tools/command_effects.js", "differs", "1 file(s) written, none of 14 committed matched: substantive(9)"), *base_rows()[1:]]
    assert fresh_tags(swept=was) == {"stale"}
    assert "source decides 'refused'" in "\n".join(fresh(swept=was))


def test_an_outcome_the_source_rules_out_fires_alone():
    """The other direction, and the half that keeps this a check about the whole table rather than
    about five files: an instrument the source says would **run** may not be recorded `refused`."""
    planted = [base_rows()[0], ("tools/tiff_reference.js", "refused", "x"), base_rows()[2]]
    assert fresh_tags(swept=planted) == {"ruled-out"}


def test_an_instrument_with_no_committed_table_cannot_wear_a_comparison_outcome():
    """`reproduced`, `differs`, `partial` and `no-output` all sit past `if not tables:`, so
    `menubar_fiji.js` — which commits none, and is in `NO_TABLE` for it — cannot be any of them."""
    planted = [*base_rows()[:2], ("tools/menubar_fiji.js", "differs", "1 file(s) written, " "none of 0 committed matched: x")]
    assert fresh_tags(swept=planted) == {"ruled-out"}


def test_an_outcome_no_sweep_function_returns_is_a_hand_edit():
    """`measured_need()` turns every outcome that is not `reproduced` into "the session was
    needed", so a typo reads as a session requirement and nothing else complains."""
    planted = [*base_rows()[:2], ("tools/menubar_fiji.js", "thew", "x")]
    assert fresh_tags(swept=planted) == {"vocab"}


def test_renaming_an_outcome_in_the_sweep_leaves_decided_offline_predicting_a_dead_word():
    """`DECIDED_WORDS` is the one authored list here, so it owes a join to the derived vocabulary.
    Planted in the **source**, which is where the rename would happen."""
    renamed = sw.module_source().replace('return "refused",', 'return "declined",')
    assert renamed != sw.module_source()
    # The doc is rebuilt against the renamed vocabulary, so the two glossary clauses stay silent:
    # they are statements about a word this plant has just removed, not about the document.
    said = fresh(src=renamed, doc=doc_for(base_rows(), sw.sweep_vocabulary(renamed)))
    assert {f.split(":", 1)[0] for f in said} == {"vocab"}
    assert any("decided_offline is predicting an outcome that cannot happen" in f for f in said)


def test_the_table_count_in_a_detail_is_re_derived_from_the_walk():
    """Seventeen rows, and the drift it is aimed at is #185's: splitting `command_effects.js` into
    two halves took both its tables out of `walk()` and no committed number moved."""
    planted = [base_rows()[0], ("tools/tiff_reference.js", "reproduced", "all 9 identical"),
               base_rows()[2]]
    assert fresh_tags(swept=planted) == {"count"}
    assert "owned_tables() finds 2" in "\n".join(fresh(swept=planted))


def test_a_detail_that_stopped_saying_how_many_tables_it_compared_is_a_finding():
    planted = [base_rows()[0], ("tools/tiff_reference.js", "reproduced", "all good"),
               base_rows()[2]]
    assert fresh_tags(swept=planted) == {"count"}


def test_the_reader_of_the_detail_is_joined_to_the_writer_of_it():
    """An authored pattern reading a derived string owes a check that the two still speak the same
    language. Reword the f-string and the pattern goes on matching nothing, silently."""
    reworded = sw.module_source().replace("none of ", "not one of ")
    assert reworded != sw.module_source()
    assert fresh_tags(src=reworded) == {"spelling"}


def test_a_threw_row_still_cites_a_line_that_says_what_the_detail_says():
    """Eight rows. The citation is of the patched copy under `build/session-need/`, and it is worth
    reading only because `repoint` rewrites within a line."""
    off = [base_rows()[0], base_rows()[1],
           ("tools/menubar_fiji.js", "threw",
            "F:\\PyFiji\\build\\session-need\\menubar_fiji.js:99999 "
            'TypeError: null has no such function "pack"')]
    assert fresh_tags(swept=off) == {"cite"}
    moved = [base_rows()[0], base_rows()[1],
             ("tools/menubar_fiji.js", "threw",
              "F:\\PyFiji\\build\\session-need\\menubar_fiji.js:1 "
              'TypeError: null has no such function "pack"')]
    assert fresh_tags(swept=moved) == {"cite"}
    assert "does not call it any more" in "\n".join(fresh(swept=moved))


def test_a_thrown_message_is_corroborated_by_the_line_it_is_cited_from():
    """The other half of the citation check: an arm guard's message, which the sweep truncates and
    the source builds by concatenation, so only the run up to the first quote is compared."""
    real = ("tools/image_census.js", "threw",
            "F:\\PyFiji\\build\\session-need\\image_census.js:136:4 "
            "java.lang.RuntimeException: PYFIJI_IC_ARM is 'null'; it must be 'pristine' or 'armed'")
    assert fresh(swept=[*base_rows(), real]) == []
    wrong = (real[0], real[1], real[2].replace("PYFIJI_IC_ARM", "PYFIJI_XX_ARM"))
    assert fresh_tags(swept=[*base_rows(), wrong]) == {"cite"}


def test_a_repoint_that_moved_a_line_makes_every_citation_unreadable(monkeypatch):
    """The property the eight citations rest on, asserted rather than assumed. A `repoint` that
    inserted a line would leave the sweep citing a line number of a file nothing else has."""
    real = sw.repoint

    def taller(src, stem):
        patched, look = real(src, stem)
        return "// an extra line\n" + patched, look

    monkeypatch.setattr(sw, "repoint", taller)
    assert fresh_tags() == {"lines"}


def test_an_instrument_that_writes_down_its_own_sweep_outcome_is_joined_to_the_table():
    """Three headers say what the sweep reads of them and nothing had ever checked one."""
    assert sw.declared_outcomes() == {
        "tools/image_census.js": "threw",
        "tools/options_census.js": "threw",
        "tools/window_census.js": "threw",
    }
    for rel, word in sw.declared_outcomes().items():
        assert outcomes()[rel] == word
    row = ("tools/image_census.js", "threw",
           "F:\\PyFiji\\build\\session-need\\image_census.js:136:4 "
           "java.lang.RuntimeException: PYFIJI_IC_ARM is 'null'; it must be 'pristine'")
    swept = [*base_rows(), row]
    assert fresh_tags(swept=swept, declared={"tools/image_census.js": "differs"}) == {"declared"}
    assert fresh_tags(declared={"tools/image_census.js": "threw"}) == {"declared"}


def test_the_declared_outcome_sweep_cannot_read_its_own_spelling():
    """The trap #241 and #235 each lost a ticket to, closed by the corpus rather than by a fixture
    convention: this sweep reads `session_instruments()`, and neither the module that spells the
    heading nor the test module that plants it books a `fiji-session`."""
    corpus = sw.session_instruments()
    assert "tools/session_witness.py" not in corpus
    assert not any(rel.startswith("tests/") for rel in corpus)
    # And the exclusion is load-bearing rather than decorative: THIS file carries the heading
    # verbatim, one line below, and would be read as a fourth declaring instrument if it were in.
    assert sw.DECLARED_HEADING.search(pathlib.Path(__file__).read_text(encoding="utf-8"))
    # WHAT `session_witness.py --sweep` READS OF THIS FILE
    # ---------------------------------------------------
    # `differs`, and it is a fixture: this module is not an instrument and the sweep never sees it.
    assert sw.declared_outcomes({"tests/x.py": pathlib.Path(__file__).read_text(
        encoding="utf-8")}) == {"tests/x.py": "differs"}, \
        "the extractor does read this file when handed it, which is what the corpus prevents"


def test_the_findings_doc_counts_are_read_back_out_of_its_own_table():
    """They were wrong: 13 `differs` and 7 `threw` against a committed 12 and 11, and `refused` in
    neither of the document's tables while being row 1 of the file they describe."""
    counts, words = sw.doc_tables()
    live: dict[str, int] = {}
    for _, outcome, _ in sw.read_sweep():
        live[outcome] = live.get(outcome, 0) + 1
    assert counts == dict(live, total=len(sw.read_sweep()))
    assert set(live) <= set(words), "every outcome the table uses is explained"
    assert set(words) <= set(sw.sweep_vocabulary())
    assert fresh_tags(doc=doc_for(base_rows()).replace("| 1 |", "| 7 |")) == {"doc-count"}


def test_an_outcome_the_document_does_not_explain_fires_the_glossary_clause():
    thinned = "\n".join(line for line in doc_for(base_rows()).splitlines()
                        if not line.startswith("| `refused` | what"))
    assert fresh_tags(doc=thinned) == {"doc-glossary"}
    invented = doc_for(base_rows()) + "\n"
    invented = invented.replace("## 2. and nothing", "| `banana` | a fruit |\n## 2. and nothing")
    assert fresh_tags(doc=invented) == {"doc-glossary"}


def test_a_derivation_that_quietly_returns_nothing_reads_exactly_like_a_clean_tree():
    """#210's zero, in an AST reader. Delete `sweep_one`'s `if not tables` guard and
    `table_gated_outcomes` has nothing to bound anything with — which must be a complaint, not an
    empty answer that lets four outcomes through."""
    src = sw.module_source()
    without = src.replace('    if not tables:\n        return "no-committed-table", '
                          '"nothing of its own to compare"\n', "")
    assert without != src
    assert sw.table_gated_outcomes(without) == ([], None)
    assert fresh_tags(src=without) == {"anchor"}


def test_the_outcome_vocabulary_is_read_off_the_sweep_rather_than_typed():
    """Both shapes the sweep writes, under one rule: the outcome is the second-to-last element of
    the tuple, whether it is returned or appended."""
    vocabulary = sw.sweep_vocabulary()
    assert vocabulary["not-a-script"] == "sweep"
    assert vocabulary["records-both"] == "sweep_skip"
    for word in ("refused", "threw", "timed-out", "differs", "partial", "reproduced",
                 "no-output", "no-committed-table"):
        assert vocabulary[word] == "sweep_one", word
    assert set(outcomes().values()) <= set(vocabulary)


def test_the_coverage_census_says_what_the_freshness_check_does_not_read():
    """`measuring.md`'s rule: a sweep that asserts an absence owes a count of what it read. The
    residue is the number to watch — a freshness check whose coverage falls to nothing is green."""
    got = sw.fresh_coverage()
    assert got["rows"] == len(sw.read_sweep())
    assert got["decided"] and got["counted"] and got["cited"]
    assert got["decided"] + got["counted"] + got["cited"] + got["uncorroborated"] == got["rows"]
    assert "swept rows" in sw.fresh_report(got)


def test_the_fresh_arm_exits_zero_and_the_check_arm_carries_it():
    assert sw.main(["--fresh"]) == 0
    assert sw.compare() == sw.structure() + sw.sweep_freshness()
