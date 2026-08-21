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
* **reference** — the committed `session-need.tsv`. Not re-run here: the sweep is 26 JVMs and one of
  them sits on a modal dialog until its timeout. `--sweep` is the re-measurement.

What is deliberately **not** asserted: that an instrument which reproduces under `jjs` would
reproduce for a *different* specimen. The sweep measures the committed specimens, and
`slice_reference.js` is the standing example of an instrument whose session requirement is a
precaution against a specimen its committed one does not reach.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import fiji_locks as fl                                                        # noqa: E402
import session_witness as sw                                                   # noqa: E402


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

#: The one instrument `safe_to_run` refuses, and the refusal is a false positive whose fix is
#: [#203](https://github.com/aseeber/PyFiji/issues/203)'s. `command_effects.js` writes
#: `env("the joined table", "docs/wayfinder/command-effects.tsv, written by " + ...)` -- a string
#: it puts INTO its env table, not a path it opens -- and the guard cannot tell those apart.
#: `repoint` rewrites `/docs/wayfinder/` with a leading slash, so a mention without one survives it
#: and then trips the guard.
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
#: and this one's flip is not. [#203](https://github.com/aseeber/PyFiji/issues/203) owns the fix,
#: and the fix is a decision this test must not pre-empt: either the sweep stages the inputs, or
#: it declares the dependency per instrument.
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
