"""Which rows leave the JVM, held to being a query rather than a list.

[#156](https://github.com/aseeber/PyFiji/issues/156) asked whether the 12 `NO INSTRUMENT` rows can
be measured. The capture every discharge asked for is refused — a `SecurityManager` sees
`checkExec(cmd=rundll32)`, so the JVM's hook names the door and never the destination — and what
`tools/outside_jvm.py` builds instead is the query ADR 0014:675 demanded: the population read out
of **ij1** rather than out of the rows.

FOUR TIERS, AND THE FOURTH IS THE ONE WITH A DATE ON IT
=======================================================
1. **The population is derived, not typed.** Every candidate comes from
   `command-effects.tsv`'s `klass` column meeting `EXIT_SITES`, and the narrowing is a
   predicate on `arg`. A row added to the reference in a class with a door must appear
   without anybody editing this file.
2. **The vocabulary is closed and every way it can open turns `--check` red.** A missing arm
   ruling, a door absent from `EXIT_SITES` for that class, a `reaches` outside the vocabulary,
   an arm ruling for a class that backs nothing.
3. **Both disagreements with the authored ruling are pinned, in both directions.** The query has
   `File > New > System Clipboard` and no reader flagged it; `empty-cells.tsv` has
   `Cache Sample Images ` and the query's doors cannot see it. A *third* disagreement is a
   finding, so it must go red.
4. **The contamination ratchet is expected to go red, and that is its job.** While the reference
   still records `showsys` as `invariant` with `ef51ed10` on both arms, the correction is live.
   When the re-drive lands the check fails, and the fix is to retire the correction rather than
   re-pin it — so this suite asserts the ratchet fires when the reference moves.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import outside_jvm as oj                                          # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent

#: The three counts #156 measured. Spelled here as well as in the module, because a ratchet the
#: suite cannot see is a ratchet the suite does not hold — and these are the numbers ADR 0014's
#: addendum and the findings doc quote.
CANDIDATES = 93
CROSSES = 16
CROSSES_LIVE = 14


#: The authored `outside the JVM` labels, read once so a monkeypatched `authored` can be built
#: *from* them rather than instead of them — a planted list that replaces the real one cannot
#: move one direction while holding the other still.
_AUTHORED = tuple(oj.authored())


def _authored() -> list[str]:
    return list(_AUTHORED)


def tags() -> set[str]:
    """The tag of every clause that fired, so a test names the clause and not the exit code.

    #156's mutation pass is why this exists: `check(quiet=True) == 1` killed 13 of 28
    mutants, because a planted fault trips *a* clause and eleven clauses could therefore be
    deleted with the suite still green. Asserting the tag is what closes that.
    """
    return {f.split(":", 1)[0] for f in oj.findings()}


# ---------------------------------------------------------------- tier 1: the population
def test_the_population_is_derived_from_the_reference_and_the_sites():
    """93 candidate rows over 9 classes, and neither number is typed into a list of labels.

    `candidates()` is a join: `command-effects.tsv`'s `klass` against `EXIT_SITES`. The point of
    doing it this way rather than naming rows is that `noInstrument` names rows, and ADR 0014:675
    measured that a named set is short by however many the reader did not think of.
    """
    rows = oj.candidates()
    assert len(rows) == CANDIDATES == oj.CANDIDATES
    assert len({r["klass"] for r in rows}) == 9
    assert all(r["klass"] in oj.EXIT_SITES for r in rows)


def test_the_narrowing_is_ninetythree_to_sixteen_to_fourteen():
    """The scan is an upper bound and the arms are the narrowing; both halves are asserted.

    #150 measured three ways a per-class name scan miscounts, so a scan that was *not* narrowed
    would flag 93 rows for 14 real ones — and a narrowing with no scan behind it is the hand-written
    list this replaces.
    """
    built = oj.build()
    assert sum(1 for r in built if r["reaches"] == "yes") == CROSSES == oj.CROSSES
    live = [r for r in built if r["reaches"] == "yes" and r["excluded"] == "no"]
    assert len(live) == CROSSES_LIVE == oj.CROSSES_LIVE
    # The two that cross and are excluded are `Print...` and `Update ImageJ...`, and both are
    # excluded by `command_effects.js` for reasons that have nothing to do with this query.
    excl = sorted(r["label"] for r in built
                  if r["reaches"] == "yes" and r["excluded"] == "yes")
    assert excl == ["Print...", "Update ImageJ..."]


def test_a_new_row_in_a_door_class_joins_without_an_edit():
    """The property the derivation exists for: adding a row cannot be forgotten.

    A row appended to the reference in a class that already has a door is a candidate the moment
    it is there. It lands on `reaches=no` unless its `arg` matches, which is the honest default:
    a new arm is unruled until somebody rules it.
    """
    rows = oj.effects()
    fresh = dict(rows[0])
    fresh.update({"label": "Show Folder > Nonesuch", "paths": "File > Show Folder > Nonesuch",
                  "klass": "ij.plugin.SimpleCommands", "arg": "nonesuch"})
    built = oj.build(rows + [fresh])
    assert len(built) == CANDIDATES + 1
    mine = next(r for r in built if r["arg"] == "nonesuch")
    assert mine["reaches"] == "no"
    # ...and one that *does* match the arm joins as crossing.
    fresh2 = dict(fresh)
    # `startup` is one of IJ.getDirectory's real keys (IJ.java:1883-1884), so this is the shape
    # a row ij1 could actually grow rather than an invented one.
    fresh2.update({"label": "Show Folder > startup", "arg": "showdirStartup"})
    built2 = oj.build(rows + [fresh2])
    assert next(r for r in built2 if r["arg"] == "showdirStartup")["reaches"] == "yes"


# ---------------------------------------------------------------- tier 2: the vocabulary
def test_a_candidate_class_with_no_arm_ruling_is_a_finding_and_not_a_traceback(monkeypatch):
    """`build()` must not raise on an unruled class: a traceback says only that something is
    wrong, and a finding says which class. The mutation pass found this clause **unreachable**,
    because `build()` used to `KeyError` before `check()` could report it."""
    arms = dict(oj.ARMS)
    arms.pop("ij.plugin.BrowserLauncher")
    monkeypatch.setattr(oj, "ARMS", arms)
    built = oj.build()                                    # no raise
    assert len(built) == CANDIDATES
    assert {"unruled", "reaches", "door"} <= tags()
    assert any("BrowserLauncher" in f for f in oj.findings())


def test_an_arm_ruling_for_a_class_that_backs_no_row_is_its_own_finding(monkeypatch):
    """The other direction. Without it the table grows dead entries, and a dead entry reads
    as coverage."""
    monkeypatch.setattr(oj, "ARMS", {**oj.ARMS,
                                     "ij.plugin.Nonesuch": oj.Arm("process", lambda a: True,
                                                                  "x.java:1", "y" * 80)})
    monkeypatch.setattr(oj, "EXIT_SITES", {**oj.EXIT_SITES,
                                          "ij.plugin.Nonesuch": {"process": (1,)}})
    assert tags() == {"spare"}


def test_a_door_absent_from_exit_sites_for_that_class_is_its_own_finding(monkeypatch):
    """The citation and the door must agree, or a ruling cites a line the class does not have.

    `BrowserLauncher` has a `process` site and no `printer` one, so ruling it `printer` is a
    ruling that cannot be checked against ij1 at all.
    """
    monkeypatch.setattr(oj, "ARMS", {**oj.ARMS,
                                     "ij.plugin.BrowserLauncher": oj.Arm("printer",
                                                                        lambda a: True,
                                                                        "x.java:1", "y" * 80)})
    assert "site" in tags()


def test_a_reaches_outside_the_vocabulary_is_its_own_finding(monkeypatch):
    class Loose(oj.Arm):
        def reaches(self, arg: str) -> str:
            return "maybe"

    monkeypatch.setattr(oj, "ARMS", {**oj.ARMS,
                                     "ij.plugin.frame.Fitter": Loose("clipboard",
                                                                     lambda a: False,
                                                                     "x.java:1", "y" * 80)})
    assert "reaches" in tags()


def test_a_door_outside_the_vocabulary_is_its_own_finding(monkeypatch):
    monkeypatch.setattr(oj, "ARMS", {**oj.ARMS,
                                     "ij.plugin.frame.Fitter": oj.Arm("telepathy",
                                                                      lambda a: False,
                                                                      "x.java:1", "y" * 80)})
    assert "door" in tags()


# ---------------------------------------------------------------- tier 2b: the three pins
def test_the_candidate_pin_fires_on_its_own(monkeypatch):
    """A row appearing or vanishing must be a finding, not a silently different number."""
    rows = oj.effects()
    fresh = dict(rows[0])
    fresh.update({"label": "Nonesuch", "paths": "File > Nonesuch",
                  "klass": "ij.plugin.LutLoader", "arg": "nonesuch"})
    monkeypatch.setattr(oj, "effects", lambda path=oj.EFFECTS: rows + [fresh])
    fired = tags()
    assert "population" in fired
    # ...and the asset clauses fire too, because the table grew a row. Both are correct: the
    # point of the tag is that `population` is *reachable*, not that it fires alone.
    assert "ondisk" in fired


def test_the_crossing_pin_fires_on_its_own(monkeypatch):
    """Widening an arm must be a finding even when the population is unchanged.

    `LutLoader`'s fourteen rows cross nothing, so claiming they all do moves `crosses` and
    `live` by fourteen and leaves the candidate count alone.
    """
    monkeypatch.setattr(oj, "ARMS", {**oj.ARMS,
                                     "ij.plugin.LutLoader": oj.Arm("network", lambda a: True,
                                                                   "LutLoader.java:366",
                                                                   "y" * 80)})
    fired = tags()
    assert "crosses" in fired and "live" in fired


def test_the_live_pin_fires_when_only_the_exclusion_moves(monkeypatch):
    """`crosses` and `live` differ only by `excluded()`, so the two pins are not one pin.

    Making `excluded()` never fire leaves 16 crossing and takes `live` from 14 to 16.
    """
    monkeypatch.setattr(oj, "excluded", lambda row: False)
    fired = tags()
    assert "live" in fired
    assert "crosses" not in fired               # unchanged: 16 still cross
    assert "ondisk" in fired                    # the `excluded` column moved


def test_excluded_needs_both_halves(monkeypatch):
    """`NOT RUN` alone is not exclusion: a row can fail to run and still carry a tier.

    The live reference has no such row, so this plants one — which is the honest way to hold a
    two-clause predicate whose second clause the committed data never exercises.
    """
    rows = [dict(r) for r in oj.effects()]
    printer = next(r for r in rows if r["label"] == "Print...")
    printer["tier"] = "invariant"
    assert oj.excluded(printer) is False
    monkeypatch.setattr(oj, "effects", lambda path=oj.EFFECTS: rows)
    assert "live" in tags()


def test_the_showdir_prefix_is_showdir_and_not_show(monkeypatch):
    """`SimpleCommands` happens to have no other `show*` arg, so the live data cannot tell
    `showdir` from `show`. Plant the row that can."""
    rows = oj.effects()
    fresh = dict(rows[0])
    fresh.update({"label": "Show Something", "paths": "File > Show Something",
                  "klass": "ij.plugin.SimpleCommands", "arg": "showsomething"})
    built = oj.build(rows + [fresh])
    assert next(r for r in built if r["arg"] == "showsomething")["reaches"] == "no"


# ---------------------------------------------------------------- tier 3: the disagreements
def test_both_disagreements_with_the_authored_ruling_are_pinned():
    """The finding worth having: the query and the reading disagree in *both* directions.

    Each caught what the other missed, which is why ADR 0014:675's "a flag needs a query beside
    it" is satisfied by keeping both rather than by replacing one.
    """
    mine = {r["label"] for r in oj.build()
            if r["reaches"] == "yes" and r["excluded"] == "no"}
    theirs = set(oj.authored())
    assert len(mine) == CROSSES_LIVE
    assert mine - theirs == set(oj.QUERY_FOUND)
    # The reading-only side is EMPTY since #185, and `tools/outside_jvm.py`'s `FIFTH_DOOR` says
    # why that is a debt and not a resolution: the authored side is a table of *empty cells*, the
    # re-take filled this row's, and the only record of the fifth door left with it. The door is
    # unchanged -- `cacheSampleImages` writes under IJ.getDirectory("imagej")+"samples" and no
    # regex separates that writer from any other -- so the fact is asserted here directly, since
    # no table asserts it any more.
    #
    # **Two since #172, and the second is a SIXTH door**: `Main Window [enter]` moved from
    # `unwatched channel` to `outside the JVM` because every in-JVM reading of
    # `ij.toFront()`'s result -- focus, activation, and the window array's length and
    # order -- is identical either side of the call. `toFront` is greppable, so the door is
    # buildable; #204 prices it and `oj.MAIN_WINDOW` carries the reason. Asserted as the
    # tuple rather than as a length, because a length would let a third arrive unnoticed.
    assert theirs - mine == set(oj.READING_ONLY)
    assert oj.READING_ONLY == (oj.FIFTH_DOOR, oj.MAIN_WINDOW)
    assert oj.FIFTH_DOOR not in mine
    assert oj.MAIN_WINDOW not in mine


def test_the_query_only_pin_fires_alone(monkeypatch):
    """A row the query finds and the reading has not ruled must be a finding.

    Planted so only this direction moves: the authored list gains both pinned rows, so
    `only_query` empties while the reading-only clause stays satisfied at empty.
    """
    monkeypatch.setattr(oj, "authored",
                        lambda path=oj.EMPTY: [*_authored(), *oj.QUERY_FOUND])
    fired = tags()
    assert "query-only" in fired
    assert "reading-only" not in fired


def test_the_reading_only_pin_fires_alone(monkeypatch):
    """And the other direction: a row the reading has and the query cannot see is a finding.

    The clause now pins `only_reading` at **empty**, so the plant adds a row the source scan
    cannot find rather than removing one. `Quit` is excluded from the query by `excluded()`, which
    makes it exactly the shape the fifth door was: authored, and invisible here.
    """
    monkeypatch.setattr(oj, "authored", lambda path=oj.EMPTY: [*_authored(), "Quit"])
    fired = tags()
    assert "reading-only" in fired
    assert "query-only" not in fired


def test_the_fifth_doors_witness_is_a_row_that_can_leave(monkeypatch):
    """#185 lost this witness and got it back, so the pin is asserted to be losable.

    The authored side is a table of *empty cells*. On the first of the re-take's two runs
    `imagej.net` was unreachable, this row's cell filled with a connect failure, and the pin had
    nothing to sit on -- while the door stayed exactly as ungreppable. Dropping the row from the
    authored list reproduces that state, and it must read as a finding rather than as the
    disagreement having been resolved.
    """
    monkeypatch.setattr(oj, "authored",
                        lambda path=oj.EMPTY: [a for a in _authored() if a != oj.FIFTH_DOOR])
    assert "reading-only" in tags()


def test_the_row_the_query_found_is_the_clipboard_reader():
    """`File > New > System Clipboard` reads the OS clipboard and no reader ever flagged it.

    Both existing audits were blind for the same reason and it is the interesting one:
    `empty_cells.py`'s population is rows with an *empty* cell and this cell is **full**, and
    `noInstrument` names two classes by hand. A populated cell is what an audit trusts.
    """
    crossing = {r["label"]: r for r in oj.build() if r["reaches"] == "yes"}
    for label in oj.QUERY_FOUND:
        assert label in crossing
    # Two of the three are `ij.plugin.Clipboard`'s reader and writer of the same channel, in
    # opposite directions. The third is `Home`, a `SimpleCommands` row whose whole point is that
    # its effect leaves the JVM -- and which acquired a clipboard observable because reading the
    # Windows clipboard lost a race. Same door, three routes to it.
    pair = [l for l in oj.QUERY_FOUND if crossing[l]["klass"] == "ij.plugin.Clipboard"]
    assert {crossing[l]["arg"] for l in pair} == {"showsys", "scopy"}
    # not NO INSTRUMENT for the pair, which is the whole problem: they measure as though the
    # harness saw everything they did.
    assert all(crossing[l]["outcome"] == "OK" for l in pair)
    # Its writing sibling crosses too, in the other direction, and that pair is the channel.
    assert "Copy to System" in crossing
    assert crossing["Copy to System"]["arg"] == "scopy"


def test_the_four_clipboard_rows_that_do_not_cross_use_ij1s_internal_one():
    """The narrowing has to separate `Clipboard`'s two OS rows from its four internal ones.

    `clip` is a watched key and `reset()` clears it (`ImagePlus.resetClipboard()`), so those four
    are measured. Nothing clears Windows' clipboard, which is why the other two are not.
    """
    internal = {r["arg"] for r in oj.build()
                if r["klass"] == "ij.plugin.Clipboard" and r["reaches"] == "no"}
    assert internal == {"copy", "cut", "paste", "show"}


# ---------------------------------------------------------------- tier 4: the ratchet
def test_the_correction_landed_and_both_predicted_digests_are_now_measured():
    """#156 derived two digests by reading source; #185's re-take measures both.

    This test used to assert the *pre-landing* state -- the reference carrying `invariant` and
    `ef51ed10` on both of `System Clipboard`'s arms, a value that was a reading of the machine
    rather than of a specimen. The ratchet was written to go red the moment a re-drive proved it,
    and it did. What is asserted now is the landing: the tier #156 predicted, and each specimen's
    own crop in the cell of the row that actually writes it.
    """
    by = {r["label"]: r for r in oj.effects()}
    assert by[oj.LANDED["label"]]["tier"] == oj.LANDED["predicted_tier"] == "specimen-dependent"
    assert oj.LANDED["px_a"] in by[oj.LANDED["writer"]]["after_a"]
    assert oj.LANDED["px_b"] in by[oj.LANDED["writer"]]["after_b"]
    # And the row that only *reads* the clipboard carries neither of its own -- it carries
    # whatever the previous launch left, which is the leak the next test pins.
    assert oj.LANDED["px_b"] not in by[oj.LANDED["label"]]["after_a"]


def test_the_leak_between_the_two_launches_is_pinned_so_fixing_it_is_a_finding():
    """`System Clipboard`'s b arm holds launch **a's** crop, and that is the whole defect.

    The two launches run in sequence and nothing re-establishes the precondition between them, so
    launch b inherits whatever launch a left on the OS clipboard -- one way only, because a can
    never see b. Pinned rather than described, so that a precondition which starts normalising the
    clipboard shows up as a failing clause to retire instead of as a silent improvement.
    """
    by = {r["label"]: r for r in oj.effects()}
    assert oj.LANDED["px_a"] in by[oj.LANDED["label"]]["after_b"]
    assert oj.LANDED["px_a"] in by[oj.LANDED["writer"]]["after_a"], (
        "the same digest must be launch a's own write, or it is not a leak from a to b")


def test_the_ratchet_tier_clause_fires_if_the_landed_prediction_comes_undone(monkeypatch):
    """A ratchet nobody has watched fire may be checking the wrong thing.

    The tag matters here rather than the exit code: moving the tier also moves the asset's `tier`
    column, so an untagged assertion would have been satisfied by the `ondisk` clause alone --
    which is exactly how the mutation pass caught this clause being deletable.
    """
    rows = [dict(r) for r in oj.effects()]
    broken = next(r for r in rows if r["label"] == oj.LANDED["label"])
    broken["tier"] = "invariant"
    monkeypatch.setattr(oj, "effects", lambda path=oj.EFFECTS: rows)
    assert "ratchet-tier" in tags()


@pytest.mark.parametrize("side,tag", [("after_a", "ratchet-writer-a"),
                                      ("after_b", "ratchet-writer-b")])
def test_each_writer_clause_fires_on_its_own_arm(monkeypatch, side, tag):
    """Both arms, separately: each specimen's crop is a different digest and a different claim.

    A single clause over both would be satisfied by either, and #156's whole point was that the
    two digests are what tells a measurement from a reading of the machine.
    """
    rows = [dict(r) for r in oj._read_tsv(oj.EFFECTS)]
    broken = next(r for r in rows if r["label"] == oj.LANDED["writer"])
    broken[side] = "wiped"
    monkeypatch.setattr(oj, "effects", lambda path=oj.EFFECTS, _r=rows: _r)
    assert any(f.startswith(tag) for f in oj.findings()), (side, oj.findings())


def test_the_leak_clause_fires_when_the_leak_is_fixed(monkeypatch):
    """The one clause here that is *meant* to fail one day, and it must say what to do then."""
    rows = [dict(r) for r in oj._read_tsv(oj.EFFECTS)]
    fixed = next(r for r in rows if r["label"] == oj.LANDED["label"])
    fixed["after_b"] = fixed["after_b"].replace(oj.LANDED["px_a"], "normalised")
    monkeypatch.setattr(oj, "effects", lambda path=oj.EFFECTS, _r=rows: _r)
    hits = [f for f in oj.findings() if f.startswith("ratchet-leak")]
    assert hits, oj.findings()
    assert "retires" in hits[0], "a clause meant to fail must say what to do when it does"


@pytest.mark.parametrize("which", ["label", "writer"])
def test_the_ratchet_fires_when_either_row_leaves_the_reference(monkeypatch, which):
    """The other way a ratchet goes stale: the label moving, not the value.

    Both rows now, because the landing spans two of them -- the reader and the writer -- and a
    guard watching only the reader would go quiet if the writer were renamed.
    """
    rows = [dict(r) for r in oj._read_tsv(oj.EFFECTS)]
    for r in rows:
        if r["label"] == oj.LANDED[which]:
            r["label"] = "Renamed"
    monkeypatch.setattr(oj, "effects", lambda path=oj.EFFECTS: rows)
    assert "ratchet" in tags()


def test_the_landed_record_keeps_both_derived_values_and_they_still_differ():
    """The record has to carry values, or it is a story about something that once happened.

    `3cbc0a77` is specimen A's 16x16 crop through `getTransferData` and the harness's own
    `stackDigest`, and `ef51ed10` is B's. #156 derived both from source before either was
    measured, and the re-take measured both. They must stay distinct: one digest for two specimens
    would mean the crop is not specimen-dependent at all and the whole reading collapses.
    """
    assert oj.LANDED["predicted_tier"] == "specimen-dependent"
    assert oj.LANDED["px_a"] == "3cbc0a77"
    assert oj.LANDED["px_b"] == "ef51ed10"
    assert oj.LANDED["px_a"] != oj.LANDED["px_b"]
    assert oj.LANDED["label"] != oj.LANDED["writer"]


# ---------------------------------------------------------------- the asset and the CLI
def test_the_asset_redderives_and_is_pinned():
    text = oj.render(oj.build())
    assert oj.ASSET.read_text(encoding="utf-8") == text
    assert oj.digest(text) == oj.DIGEST
    assert len(text.splitlines()) == CANDIDATES + 1                 # header


def test_the_digest_clause_fires_alone(monkeypatch):
    """A wrong pin is a finding even when the file on disk matches what the module derives."""
    monkeypatch.setattr(oj, "DIGEST", "0" * 64)
    fired = tags()
    assert "digest" in fired
    assert "ondisk" not in fired


def test_the_ondisk_clause_fires_alone(monkeypatch, tmp_path):
    """And an edited asset is a finding even when the digest pin is empty.

    The two are separate because the digest catches a hand-edited *table* and this catches a
    table the module no longer derives — an edited ruling, say, which changes `why` and nothing
    else that any count would notice.
    """
    stale = tmp_path / "stale.tsv"
    stale.write_text(oj.render(oj.build()).replace("desktop", "descktop", 1), encoding="utf-8")
    monkeypatch.setattr(oj, "ASSET", stale)
    monkeypatch.setattr(oj, "DIGEST", "")
    fired = tags()
    assert "ondisk" in fired
    assert "digest" not in fired


def test_every_row_of_the_asset_carries_a_citation_and_a_reason():
    """A ruling with no citation is an opinion, and `empty_cells.py` already refuses those."""
    for row in oj.build():
        assert ".java:" in row["citation"] or ".js:" in row["citation"], row["label"]
        assert len(row["why"]) > 60, row["label"]


def test_check_states_what_it_cannot_assert(capsys):
    """`CONTEXT.md`'s fifteenth caution applied to the tool: a green check must not read as a
    verified ruling. Both limits are printed on every run — the authored narrowing, and the door
    the query has no pattern for."""
    assert oj.check() == 0
    out = capsys.readouterr().out
    assert "cannot hold a ruling to being right" in out
    assert "fifth door" in out
    assert oj.FIFTH_DOOR in out


def test_the_scan_warns_when_the_tree_is_partial(tmp_path, capsys):
    """A shallow tree agrees with `EXIT_SITES` for the wrong reason, so the file count is pinned."""
    (tmp_path / "ij" / "plugin").mkdir(parents=True)
    (tmp_path / "ij" / "plugin" / "Thing.java").write_text(
        "class Thing { void go() { Runtime.getRuntime().exec(\"x\"); } }", encoding="utf-8")
    found = oj.scan(str(tmp_path))
    assert found == {"ij.plugin.Thing": {"process": (1,)}}
    assert "WARNING" in capsys.readouterr().out
    assert oj.SCANNED_FILES == 352


def test_the_scan_ignores_a_door_named_only_in_a_comment(tmp_path):
    """A mention in prose is not a door, and ij1's sources discuss `exec` in comments."""
    (tmp_path / "ij").mkdir()
    (tmp_path / "ij" / "Talk.java").write_text(
        "class Talk {\n"
        "  // Runtime.getRuntime().exec would be wrong here\n"
        "   * new ProcessBuilder is also discussed\n"
        "}\n", encoding="utf-8")
    assert oj.scan(str(tmp_path)) == {}


def test_main_dispatches_check_and_write(tmp_path, monkeypatch, capsys):
    assert oj.main(["--check"]) == 0
    monkeypatch.setattr(oj, "ASSET", tmp_path / "out.tsv")
    assert oj.main(["--write"]) == 0
    assert (tmp_path / "out.tsv").read_text(encoding="utf-8") == oj.render(oj.build())
    assert "wrote" in capsys.readouterr().out


def test_the_doors_are_five_and_the_sixth_is_declared_rather_than_implied():
    """The honest bound. Four device doors plus the network are one named API each; a write
    outside the working directory is a runtime destination and has no pattern, so it is named
    in prose with a standing instance instead of being left to look covered."""
    assert set(oj.DOORS) == {"process", "desktop", "clipboard", "printer", "network"}
    assert "fifth door is not greppable" in oj.__doc__
    assert oj.FIFTH_DOOR in oj.__doc__
    # And no arm claims a door outside the vocabulary.
    assert {arm.door for arm in oj.ARMS.values()} <= set(oj.DOORS)


def test_the_dead_linux_arm_is_named_rather_than_scanned_away():
    """`SimpleCommands` has two doors and one is unreachable on the fidelity target.

    The `Runtime.exec` at :249 sits inside `if (IJ.isLinux())`, so on Windows all seven rows
    leave through `Desktop.open`. `EXIT_SITES` keeps both sites — the scan cannot read a guard —
    and the arm ruling records which one is live, so the disagreement is a sentence rather than
    a missing line.
    """
    assert set(oj.EXIT_SITES["ij.plugin.SimpleCommands"]) == {"process", "desktop"}
    arm = oj.ARMS["ij.plugin.SimpleCommands"]
    assert arm.door == "desktop"
    assert "isLinux" in arm.why and ":249" in arm.why
