"""Which rows leave the JVM, held to being a query rather than a list.

[#156](https://github.com/aseeber/PyFiji/issues/156) asked whether the 12 `NO INSTRUMENT` rows can
be measured. The capture every discharge asked for is refused — a `SecurityManager` sees
`checkExec(cmd=rundll32)`, so the JVM's hook names the door and never the destination — and what
`tools/outside_jvm.py` builds instead is the query ADR 0014:675 demanded: the population read out
of **ij1** rather than out of the rows.

FIVE TIERS, AND THE FOURTH IS THE ONE WITH A DATE ON IT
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
5. **A door that was declined is held to its price, not to its conclusion.**
   [#204](https://github.com/aseeber/PyFiji/issues/204) built the `toFront` scan before deciding
   and refused it on a count: 41 rows admitted to buy one, at six new `QUERY_FOUND` names whose
   cells are full. Fourteen clauses hold that arithmetic and `raise-useful` pins the bought set as
   a tuple of names, so a re-drive that buys a second row re-opens the ticket instead of leaving a
   paragraph standing.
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
    # buildable, and #204 built the scan and **declined** it: 41 rows admitted to buy this one,
    # at six new QUERY_FOUND names whose cells are full. So this entry is a priced refusal rather
    # than an open question, and tier 5 below holds the price. Asserted as the tuple rather than
    # as a length, because a length would let a third arrive unnoticed.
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
    monkeypatch.setattr(oj, "RAISE_ASSET", tmp_path / "six.tsv")
    assert oj.main(["--write"]) == 0
    assert (tmp_path / "out.tsv").read_text(encoding="utf-8") == oj.render(oj.build())
    assert ((tmp_path / "six.tsv").read_text(encoding="utf-8")
            == oj.render(oj.raise_build(), oj.RAISE_COLUMNS))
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


# ------------------------------------------- tier 5: the sixth door, priced and declined (#204)
#
# #172 left the raise as an open scope decision and #204 closed it with a count. This tier holds
# the count rather than the conclusion: every clause below can be made to fire, so a re-drive that
# changes what the door would buy re-opens the question instead of leaving a paragraph standing.
def test_the_ruling_is_that_the_door_buys_one_row_and_costs_six_pins():
    """The whole of #204, as two derivations beside each other.

    The five doors publish two lists — the rows the query alone has, and the rows the reading
    alone has — and both are worth pinning because every entry is a *finding*. A sixth door for
    the raise moves them together: one name leaves `READING_ONLY` and six arrive in
    `QUERY_FOUND`, and the six are rows whose cells are full, so the query would be claiming
    their work left the JVM while the reference reads it back.
    """
    trade = oj.raise_trade()
    assert trade["today"] == (len(oj.QUERY_FOUND), len(oj.READING_ONLY)) == (3, 2)
    assert trade["with the door"] == (9, 1)
    assert trade == {k: tuple(v) for k, v in oj.RAISE_TRADE.items()}
    # And the one row bought is the one #172 put in READING_ONLY, not some other.
    assert tuple(oj.raise_useful()) == oj.RAISE_USEFUL == (oj.MAIN_WINDOW,)


def test_the_population_the_door_would_admit_is_derived_from_the_reference():
    """41 rows over 13 classes, and neither number is a list of labels either."""
    six = oj.raise_build()
    assert len(six) == oj.RAISE_CANDIDATES == 41
    assert len({r["klass"] for r in six}) == oj.RAISE_ROW_CLASSES == 13
    assert {r["klass"] for r in six} <= set(oj.RAISE_SITES)
    # The upper bound is much bigger than the row set: 26 classes contain a raise, 13 back a row.
    assert len(oj.RAISE_SITES) == 26
    assert sum(len(v) for v in oj.RAISE_SITES.values()) == 37


def test_nine_of_the_ten_empty_candidates_are_empty_for_a_reason_that_is_not_a_raise():
    """The number the ruling rests on, and the one a scan over class names cannot produce.

    Ten of the 41 have a cell empty on both arms. If the raise explained emptiness, that would
    be the door's harvest. `empty-cells.tsv` already names a different cause for nine of them —
    an unwatched channel, an identity arm, a checkbox that read false — so the harvest is one.
    """
    six = oj.raise_build()
    empty = [r for r in six if r["cell"] == "empty"]
    assert len(empty) == oj.RAISE_BLANK == 10
    useful = [r for r in empty if r["verdict"] == oj.RAISE_VERDICTS[0]]
    assert [r["label"] for r in useful] == [oj.MAIN_WINDOW]
    others = [r for r in empty if r["verdict"] == oj.RAISE_VERDICTS[2]]
    assert len(others) == 9
    assert {r["sub"] for r in others} == {"unwatched channel", "wrote back what was there",
                                          "the guarded write was skipped",
                                          "a checkbox read false", "unwatched subsystem",
                                          "deliberately excluded"}


def test_the_six_rows_the_door_would_wrongly_claim_all_have_full_cells():
    """The cost, named. Every crossing row that is not the one bought has a populated cell."""
    crossing = [r for r in oj.raise_build() if r["reaches"] == "yes"]
    assert len(crossing) == oj.RAISE_CROSSES == 7
    incidental = [r for r in crossing if r["label"] != oj.MAIN_WINDOW]
    assert len(incidental) == 6
    assert all(r["cell"] == "full" for r in incidental)
    assert all(r["verdict"] == oj.RAISE_VERDICTS[1] for r in incidental)


def test_the_door_has_no_single_spelling_and_the_product_does_not_move_with_it():
    """The half of the ruling that is about the door rather than about the rows.

    Each of the five doors is one named API. A raise is several, and three of them are
    greppable: `w.toFront()`, the same widened to ij1's own `WindowManager.toFront(w)` wrapper,
    and that widened again to `requestFocus`. The candidate set moves 41 → 49 → 52 and the
    useful set stays at one, which is what makes the population meaningless.
    """
    counts = oj.RAISE_SPELLING_COUNTS
    assert list(counts) == ["narrow", "wrapped", "focus"]
    assert [c[3] for c in counts.values()] == [41, 49, 52]
    assert {c[4] for c in counts.values()} == {len(oj.RAISE_USEFUL)} == {1}
    # The widening is monotone in every scanned column, which is what makes them comparable.
    for wider, narrower in zip(list(counts.values())[1:], list(counts.values())):
        assert all(a >= b for a, b in zip(wider[:4], narrower[:4]))


def test_the_spelling_admits_an_arm_no_row_drives_and_misses_the_arm_that_raises():
    """`Commands` is the concrete instance, and it is why the spelling is not a detail.

    The narrow reading finds `Commands.java:40`, which is the `ij` arm — an argument no
    reference row carries. `Window ▸ Put Behind [tab]` is the row in this class that really does
    raise, through `WindowManager.putBehind()`, and the wrapper is invisible to the pattern that
    admitted the class in the first place.
    """
    arm = oj.RAISE_ARMS["ij.plugin.Commands"]
    assert arm.reaches("ij") == "yes"
    assert arm.reaches("tab") == "no"
    assert {r["arg"] for r in oj.effects() if r["klass"] == "ij.plugin.Commands"} and \
        "ij" not in {r["arg"] for r in oj.effects() if r["klass"] == "ij.plugin.Commands"}
    assert "putBehind" in arm.why and "WindowManager.java:592" in arm.citation


def test_nine_of_the_thirteen_classes_reach_no_raise_and_seven_for_one_reason():
    """Why a class-name scan over-counts here, stated as a property of the rulings.

    Nine of the thirteen reach no raise on any row they back. In seven the raise is a singleton
    window's second-invocation early return and the reference drives each row once — that is
    `run_order_tiers`' tier-2 pattern read from the other side, and no regex over class names can
    see it. The other two are shut for reasons of their own, and both are named rather than
    counted into the seven.
    """
    shut = [k for k, arm in oj.RAISE_ARMS.items()
            if all(arm.reaches(r["arg"]) == "no"
                   for r in oj.effects() if r["klass"] == k)]
    assert len(shut) == 9
    singletons = [k for k in shut
                  if "instance" in oj.RAISE_ARMS[k].citation
                  or "gd!=null" in oj.RAISE_ARMS[k].citation
                  or "the guard" in oj.RAISE_ARMS[k].citation]
    assert len(singletons) == 7
    assert set(shut) - set(singletons) == {"ij.plugin.Commands", "ij.plugin.OverlayCommands"}


def test_the_two_scans_meet_in_four_classes_and_in_none_that_backs_a_row():
    """The overlap, pinned in both forms because the first draft of the ruling got it wrong.

    It was measured over the row-backing classes, found empty, and written down as *no class has
    both* — which is false of the site tables and was caught by the clause on its first run.
    Four classes hold both; none of them backs a row, so the sixth door adds 41 candidates to
    the 93 rather than giving any of the 93 a better answer.
    """
    both = set(oj.RAISE_SITES) & set(oj.EXIT_SITES)
    assert len(both) == oj.RAISE_OVERLAP == 4
    assert both == {"ij.IJ", "ij.macro.Functions", "ij.plugin.frame.Editor", "ij.text.TextPanel"}
    assert not ({r["klass"] for r in oj.raise_build()}
                & {r["klass"] for r in oj.build()}) and oj.RAISE_ROW_OVERLAP == 0


def test_every_raise_ruling_carries_a_citation_and_a_reason():
    """A refusal is not exempt: each of the thirteen names the line that decides its arm."""
    assert set(oj.RAISE_ARMS) == {r["klass"] for r in oj.raise_build()}
    for klass, arm in oj.RAISE_ARMS.items():
        assert ".java:" in arm.citation, klass
        assert len(arm.why) > 60, klass
        assert arm.door == "raise", klass


def test_the_sixth_door_asset_redderives_and_is_pinned():
    text = oj.render(oj.raise_build(), oj.RAISE_COLUMNS)
    assert oj.RAISE_ASSET.read_text(encoding="utf-8") == text
    assert oj.digest(text) == oj.RAISE_DIGEST
    assert len(text.splitlines()) == oj.RAISE_CANDIDATES + 1              # header


def test_check_prices_the_sixth_door_rather_than_leaving_it_unmentioned(capsys):
    """A declined door that a green check never mentions reads exactly like one nobody thought
    of, which is the shape `FIFTH_DOOR` was written to avoid."""
    assert oj.check() == 0
    out = capsys.readouterr().out
    assert "sixth" in out and "declined rather than missing" in out
    assert oj.main(["--raises"]) == 0
    priced = capsys.readouterr().out
    assert "the trade, which is the whole ruling" in priced
    for verdict in oj.RAISE_VERDICTS:
        assert verdict in priced


# ------------------------------------------------------- tier 5b: one plant per raise clause
def test_the_raise_population_pin_fires_on_its_own(monkeypatch):
    monkeypatch.setattr(oj, "RAISE_CANDIDATES", oj.RAISE_CANDIDATES + 1)
    fired = tags()
    assert "raise-population" in fired
    assert "raise-classes" not in fired


def test_the_raise_class_pin_fires_on_its_own(monkeypatch):
    monkeypatch.setattr(oj, "RAISE_ROW_CLASSES", oj.RAISE_ROW_CLASSES - 1)
    fired = tags()
    assert "raise-classes" in fired
    assert "raise-population" not in fired


def test_a_raise_class_with_no_ruling_is_a_finding_and_not_a_traceback(monkeypatch):
    """`raise_build()` must survive it, for `build()`'s reason: a finding names the class."""
    arms = dict(oj.RAISE_ARMS)
    arms.pop("ij.plugin.frame.Channels")
    monkeypatch.setattr(oj, "RAISE_ARMS", arms)
    built = oj.raise_build()                                   # no raise
    assert len(built) == oj.RAISE_CANDIDATES
    assert "raise-unruled" in tags()
    assert any("Channels" in f for f in oj.findings())


def test_a_raise_ruling_for_a_class_that_backs_no_row_is_its_own_finding(monkeypatch):
    monkeypatch.setattr(oj, "RAISE_ARMS",
                        {**oj.RAISE_ARMS,
                         "ij.plugin.Nonesuch": oj.Arm("raise", lambda a: False,
                                                      "x.java:1", "y" * 80)})
    assert "raise-spare" in tags()


def test_the_raise_crossing_pin_fires_when_a_narrowing_widens(monkeypatch):
    """Widening one ruling must be a finding: the trade was priced on this narrowing."""
    monkeypatch.setattr(oj, "RAISE_ARMS",
                        {**oj.RAISE_ARMS,
                         "ij.plugin.frame.Channels": oj.Arm("raise", lambda a: True,
                                                            "Channels.java:55", "y" * 80)})
    fired = tags()
    assert "raise-cross" in fired
    assert "raise-trade" in fired            # a seventh crossing row is a tenth QUERY_FOUND name


def test_the_raise_blank_pin_fires_when_a_cell_fills(monkeypatch):
    """A re-drive that fills one of the ten empty candidates moves the count the ruling used."""
    rows = [dict(r) for r in oj.effects()]
    for r in rows:
        if r["label"] == "Hide Overlay":
            r["after_a"] = "img.ovl=none"
    monkeypatch.setattr(oj, "effects", lambda path=oj.EFFECTS: rows)
    fired = tags()
    assert "raise-blank" in fired
    assert "raise-useful" not in fired


def test_the_raise_verdict_vocabulary_is_closed(monkeypatch):
    """Planted on the verdict function rather than on the tuple, because the tuple is read by
    both sides of the comparison and moving it moves nothing."""
    monkeypatch.setattr(oj, "raise_verdict", lambda reached, is_blank, sub: "maybe")
    assert "raise-verdict" in tags()
    assert {r["verdict"] for r in oj.raise_build()} == {"maybe"}


def test_the_useful_pin_fires_when_a_second_row_would_be_bought(monkeypatch):
    """**The clause that re-opens #204.** Two rows is a different price from one.

    Planted the way it would really arrive: a re-drive leaves `Window ▸ Show All`'s cell empty
    and `empty-cells.tsv` files it under `outside the JVM` for the same cause. Nothing else about
    the door changes and the ruling has to be taken again.
    """
    rows = [dict(r) for r in oj.effects()]
    for r in rows:
        if r["label"] == "Show All":
            r["after_a"] = r["after_b"] = "-"
    monkeypatch.setattr(oj, "effects", lambda path=oj.EFFECTS: rows)
    ruled = {**oj.empty_rulings(),
             "Show All": {"kind": "instrument gap", "sub": "outside the JVM"}}
    monkeypatch.setattr(oj, "empty_rulings", lambda path=oj.EMPTY: ruled)
    monkeypatch.setattr(oj, "authored",
                        lambda path=oj.EMPTY: [*_authored(), "Show All"])
    assert "raise-useful" in tags()
    assert set(oj.raise_useful(rows)) == {oj.MAIN_WINDOW, "Show All"}


def test_the_raise_overlap_pin_fires_on_its_own(monkeypatch):
    monkeypatch.setattr(oj, "RAISE_OVERLAP", 0)
    fired = tags()
    assert "raise-overlap" in fired
    assert "raise-disjoint" not in fired


def test_the_disjointness_pin_fires_when_a_class_gains_both(monkeypatch):
    """A row-backing class in both scans means the sixth door refines the 93 rather than adding
    to them, which is a different argument and has to be re-taken."""
    monkeypatch.setattr(oj, "RAISE_SITES",
                        {**oj.RAISE_SITES, "ij.plugin.BrowserLauncher": (1,)})
    fired = tags()
    assert "raise-disjoint" in fired
    assert "raise-overlap" in fired          # the site tables now meet in five, not four


def test_the_trade_pin_fires_on_its_own(monkeypatch):
    monkeypatch.setattr(oj, "RAISE_TRADE", {"today": (3, 2), "with the door": (4, 1)})
    fired = tags()
    assert "raise-trade" in fired
    assert "raise-useful" not in fired


def test_the_spelling_pin_fires_when_a_wider_reading_admits_less(monkeypatch):
    """A wider regex that finds fewer classes means one of the three rows was mis-scanned, and
    then the sensitivity argument has nothing under it."""
    monkeypatch.setattr(oj, "RAISE_SPELLING_COUNTS",
                        {**oj.RAISE_SPELLING_COUNTS, "focus": (2, 2, 2, 2, 1)})
    fired = tags()
    assert "raise-spelling" in fired
    assert "raise-product" not in fired


def test_the_product_pin_fires_when_the_useful_set_moves_with_the_spelling(monkeypatch):
    """If a wider reading bought more rows, the door would be worth re-pricing at that reading
    rather than declined at this one."""
    counts = dict(oj.RAISE_SPELLING_COUNTS)
    counts["focus"] = (*counts["focus"][:4], 3)
    monkeypatch.setattr(oj, "RAISE_SPELLING_COUNTS", counts)
    fired = tags()
    assert "raise-product" in fired
    assert "raise-spelling" not in fired


def test_the_raise_digest_clause_fires_alone(monkeypatch):
    monkeypatch.setattr(oj, "RAISE_DIGEST", "0" * 64)
    fired = tags()
    assert "raise-digest" in fired
    assert "raise-ondisk" not in fired


def test_the_raise_ondisk_clause_fires_alone(monkeypatch, tmp_path):
    stale = tmp_path / "stale.tsv"
    stale.write_text(oj.render(oj.raise_build(), oj.RAISE_COLUMNS).replace("raise", "raize", 1),
                     encoding="utf-8")
    monkeypatch.setattr(oj, "RAISE_ASSET", stale)
    monkeypatch.setattr(oj, "RAISE_DIGEST", "")
    fired = tags()
    assert "raise-ondisk" in fired
    assert "raise-digest" not in fired
