"""Why each empty cell is empty, held to the query it claims to be and to its own vocabulary.

[#148](https://github.com/aseeber/PyFiji/issues/148) rules that a row whose effect-reference cell
is empty closes on a per-row `kind` naming *why*, from a closed vocabulary, because the discharge
differs by kind. `tools/empty_cells.py` holds the rulings and derives the asset.

THREE TIERS, AND THE SECOND IS WHERE THIS TICKET'S RISK LIVES
=============================================================
1. **The population is a query, and the query is the one claimed.** Derived from
   `command-effects.tsv` twice, by two columns written by different code, and asserted equal —
   the free control. Nothing ij1 backs is absent from the reference. Offline.
2. **The vocabulary is closed and `--check` fires on every way it can open.** A `--check` that
   went green on a missing ruling, a kind outside `KINDS`, a sub outside its own kind's `SUBS`,
   an uncited ruling or a healed row would make the whole table decorative. Each is planted
   and each must turn the exit status red. **This is the tier that earned itself twice while
   #148 was being worked**: the vocabulary check caught a sub that was mapped to and never
   declared, and the population check caught three rows the backlog reports as having no
   reference row when all three have one.
3. **The rule says out loud what it cannot check.** `--check`'s own output must state that no
   query can verify a `kind` is *right*, because a green check that reads as a verified ruling is
   worse than no check — `CONTEXT.md`'s fifteenth caution, applied to the tool that enforces it.
"""
from __future__ import annotations

import collections
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import empty_cells as ec

REPO = pathlib.Path(__file__).resolve().parent.parent

#: The three counts #148 measured. Spelled here as well as in the module because a ratchet a
#: test cannot see is a ratchet the suite does not hold — and these are the numbers the findings
#: doc and ADR 0014's addendum quote.
#: 81 until #185's re-take filled three cells and emptied none. `empty_cells.LEFT` names the three
#: with whether each was a fix -- one was, two were not.
POPULATION = 79
#: A fourth bucket since #185, and it is the interesting one: four rows kept their empty cell
#: exactly and moved from `OK` to `TIMED OUT`. `empty_cells.OUTCOMES` carries the reason.
OUTCOMES = {"OK": 63, "NO INSTRUMENT": 11, "NOT RUN": 4, "TIMED OUT": 1}

#: The headline: nearly half the population is a row where ij1 did real work no watched key can
#: see. It is the measured answer to *"is a citation plus an asserted-inert argument enough"* —
#: option (a) would have closed all 39 of these on an absence of evidence.
#: 39 until #185: two of the three rows that left the population were `instrument gap`, and one of
#: them (`Copy to System`) left because the gap was *closed* -- the system-clipboard key its ruling
#: prescribed exists, and the re-drive on both specimens that ruling also asked for is what #185 ran.
#: 37 until #172, which is the first time a row left this bucket **without** leaving the
#: population: `Macro Tool` is still empty with the census term live, because `Macro` runs one row
#: earlier and leaves the shared Script Editor's tab titled the same thing -- so it is a
#: `run-order artefact`, and closing an instrument gap can reveal which cause was really holding a
#: cell rather than fill it.
#: 36 until #173, and this one is the reverse of #172's: `Properties... ` (the `Edit > Selection`
#: one -- the trailing space is the corpus's disambiguator against `Image > Properties...`) left
#: because the prescribed widening was BUILT and the cell stayed empty. `img.roi` widened to
#: class/name/position/group/stroke/fill/strokeWidth/cornerDiameter moves nothing on either
#: specimen (`docs/wayfinder/image-census.pristine.a.tsv`), so the emptiness was never the
#: instrument's -- it is an `identity arm`, which is where #148 had it before its refutation pass
#: moved it here on the grounds that kind 5 needs the instrument to have been watching. Building
#: the key is the only thing that could settle that, and it settled it the other way.
#: 35 until #177, which moved `Fonts...` BACK here from `run-order artefact`: the pass-b reading
#: that had moved it out belongs to the two-pass instrument #185 retired, and the live cause is a
#: 60 ms settle against a window that arrives 170-298 ms after the command returns. So the count
#: rose by one for a reason that is a measurement of the harness rather than of a row.
INSTRUMENT_GAPS = 36
IDENTITY_ARMS = 30


# ---------------------------------------------------------------- tier 1: the population
def test_population_is_the_query_and_not_a_list():
    rows = ec.population()
    assert len(rows) == POPULATION == ec.POPULATION
    assert ec.CONTROL not in {r["label"] for r in rows}, \
        "the harness's own control row is a statement about the instrument, not about a command"
    assert collections.Counter(r["outcome"] for r in rows) == OUTCOMES == ec.OUTCOMES


def test_the_free_control_holds():
    """Two columns, written by different code, select the same rows.

    `obs_*` is the `pre>post` pair and `after_*` the post-state alone. They demonstrably do not
    spell a non-empty observable the same way, so agreeing on which rows are *empty* is a fact
    about the instrument rather than a tautology — and it costs nothing to assert.
    """
    raw = ec.effects()
    by_obs = {r["label"] for r in raw if ec.empty_by_obs(r)}
    by_after = {r["label"] for r in raw if ec.empty_by_after(r)}
    assert by_obs == by_after
    assert len(by_obs) == POPULATION + 1, "the control row is the +1"

    # And the control is only worth something because the two columns are *not* the same
    # predicate per specimen. `after_*` prints the post-state of every key the row touches,
    # changed or not, so `Min...` and `Max...` carry an empty `obs_a` beside a populated
    # `after_a` (`img.dmin=0; img.dmax=255; img.thr=51-199` — the specimen's own values, listed
    # because the row moved those keys on the *other* specimen). Two rows, both `ImageMath`, and
    # they are why the agreement above is a fact about the instrument rather than a restatement.
    per_specimen = [r["label"] for r in raw if (r["obs_a"] == "-") != (r["after_a"] == "-")]
    # `Fonts...` joined the two with #185 and it is a third route to the same shape: its `obs_a`
    # is empty because launch a's 120 ms sweep did not catch the dialog, while `after_a` carries
    # `dlg=-` because launch **b** did -- so the field is in the union and the a side prints its
    # absence. `Min...` and `Max...` get there by moving a key on the other specimen; this row
    # gets there by a sample. Same property of the instrument, two causes, which is worth more
    # than the two rows alone.
    assert per_specimen == ["Min...", "Max..."], per_specimen


def test_nothing_ij1_backs_is_unmeasured():
    """The claim the `never measured` kind is scoped by, asserted rather than assumed.

    Two joins, because the popup is a second door onto a command that already has a row: an
    inventory leaf joins on its own label, a popup item on its `at_path` leaf. Joining on label
    alone is what makes `command_survey --pane backlog` report three `<roipopup>` rows as
    `(no reference row)` when every one of them has one.
    """
    assert ec.unmeasured() == []


def test_the_popup_join_resolves_every_item():
    join = ec.popup_join()
    labels = {r["label"] for r in ec.effects()}
    unresolved = {label: cmd for label, cmd in join.items() if cmd not in labels}
    assert unresolved == {}
    assert join["ROI Properties... "] == "Properties... "
    assert join["Add to Overlay"] == "Add Selection..."
    assert join["Add to ROI Manager"] == "Add to Manager"


def test_two_labels_differ_only_by_a_trailing_space():
    """`RULINGS` is keyed by label, so this is the assumption that keying rests on.

    ij1 ships `Reset...` (`SimpleCommands`) beside `Reset... ` (`Options`), and `Properties...`
    (`ImageProperties`) beside `Properties... ` (`Selection`). All four are in the population and
    the pairs are one keystroke apart, which is how #148's first merge gave one row the other's
    ruling. No two rows may share a label.
    """
    labels = [r["label"] for r in ec.population()]
    assert len(labels) == len(set(labels))
    for pair in (("Reset...", "Reset... "), ("Properties...", "Properties... ")):
        assert set(pair) <= set(labels), pair


# ---------------------------------------------------------------- tier 1: the rulings
def test_every_row_carries_a_cited_ruling():
    for row in ec.population():
        kind, sub, citation, discharge, why = ec.RULINGS[row["label"]]
        assert kind in ec.KINDS
        assert sub in ec.SUBS[kind], (row["label"], kind, sub)
        assert citation, row["label"]
        assert discharge, row["label"]
        assert why, row["label"]


def test_no_ruling_names_a_row_outside_the_population():
    assert set(ec.RULINGS) == {r["label"] for r in ec.population()}


def test_the_vocabulary_is_closed_and_every_member_is_used():
    """A declared sub nothing uses is the fifteenth caution's inert entry that looks like coverage."""
    used = collections.Counter((k, s) for k, s, *_ in ec.RULINGS.values())
    declared = {(kind, sub) for kind, subs in ec.SUBS.items() for sub in subs}
    assert set(used) <= declared
    assert set(ec.SUBS) == set(ec.KINDS)
    unused_kinds = set(ec.KINDS) - {k for k, _ in used}
    assert unused_kinds == {"true no-op"}, (
        "`true no-op` is the only kind #148 measured nobody needs -- 81 rows and not one of them "
        "does nothing on every input. Any other unused kind is dead vocabulary.")


def test_the_counts_the_documents_quote():
    counts = collections.Counter(k for k, *_ in ec.RULINGS.values())
    assert counts["instrument gap"] == INSTRUMENT_GAPS
    assert counts["identity arm"] == IDENTITY_ARMS
    assert counts["never measured"] == OUTCOMES["NOT RUN"]
    assert sum(counts.values()) == POPULATION


def test_precedence_order_is_the_declared_order():
    """`KINDS` is a tuple because the order *is* the rule, and a set would lose it."""
    assert isinstance(ec.KINDS, tuple)
    assert ec.KINDS.index("never measured") == 0
    assert ec.KINDS.index("run-order artefact") < ec.KINDS.index("the fork's other arm")
    assert ec.KINDS.index("the fork's other arm") < ec.KINDS.index("instrument gap")
    assert ec.KINDS.index("instrument gap") < ec.KINDS.index("identity arm")
    assert ec.KINDS.index("identity arm") < ec.KINDS.index("true no-op")


def test_the_no_instrument_rows_are_all_instrument_gaps():
    """The ruling on #148's first sub-question, asserted where a reader meets it.

    They share the vocabulary; their discharge belongs to #156 and #158. If one of them ever
    reads `identity arm`, the reference's own `NO INSTRUMENT` flag and this table disagree, and
    one of the two is wrong.
    """
    flagged = [r["label"] for r in ec.population() if r["outcome"] == "NO INSTRUMENT"]
    # Twelve until #185's re-take: `Home` acquired an observable -- `sysclip` came back
    # `ERR:IllegalStateException`, because reading the Windows clipboard lost a race -- so its cell
    # is no longer empty and it left this population. The row's `NO INSTRUMENT` flag is unchanged;
    # what moved is whether the *cell* is blank, which is what this table selects on.
    assert len(flagged) == 11
    for label in flagged:
        kind, sub, *_ = ec.RULINGS[label]
        assert kind == "instrument gap", label
        assert sub == "outside the JVM", label


def test_the_asset_re_derives_and_its_digest_is_pinned():
    text = ec.ASSET.read_text(encoding="utf-8")
    assert ec.render(ec.build()) == text
    assert ec.digest(text) == ec.DIGEST
    assert len(ec.load()) == POPULATION


# ---------------------------------------------------------------- tier 2: --check fires
def _findings(monkeypatch, **attrs):
    """Run `--check` under a planted defect and return (exit status, the findings it printed).

    **The exit status alone does not isolate a guard**, and #155 paid for learning that: a
    planted `RULINGS` also fails the re-derive guard, so a test asserting only `== 1` passes
    while the guard it means to exercise is deleted. Five of this file's mutants survived that
    way on the first pass. Each caller therefore names the sentence it expects.
    """
    for name, value in attrs.items():
        monkeypatch.setattr(ec, name, value)
    printed: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    status = ec.check()
    return status, "\n".join(printed)


def test_check_is_green_on_the_committed_state():
    assert ec.check(quiet=True) == 0


def test_check_fires_on_a_missing_ruling(monkeypatch):
    thin = dict(ec.RULINGS)
    thin.pop("Rename...")
    status, out = _findings(monkeypatch, RULINGS=thin)
    assert status == 1
    assert "no ruling for 'Rename...'" in out


def test_check_fires_on_a_ruling_for_a_row_that_healed(monkeypatch):
    """A row whose cell stopped being empty must not keep its ruling in silence."""
    wide = dict(ec.RULINGS)
    wide["Select All"] = ("identity arm", "wrote back what was there", "x", "y", "z")
    status, out = _findings(monkeypatch, RULINGS=wide)
    assert status == 1
    assert "is not in the population" in out


def test_check_fires_on_a_kind_outside_the_vocabulary(monkeypatch):
    bad = dict(ec.RULINGS)
    _kind, sub, c, d, w = bad["Rename..."]
    bad["Rename..."] = ("probably fine", sub, c, d, w)
    status, out = _findings(monkeypatch, RULINGS=bad)
    assert status == 1
    assert "is not one of KINDS" in out


def test_check_fires_on_a_sub_outside_its_own_kinds_subs(monkeypatch):
    """The one that earned itself: a sub mapped to and never declared.

    `sampling race` is a real sub -- of `instrument gap`, not of `identity arm`. Holding each row
    to *its own kind's* set is what makes the sub column a vocabulary rather than free text, and
    a check that accepted any kind's sub would have passed #148's own authoring mistake.
    """
    bad = dict(ec.RULINGS)
    kind, _sub, c, d, w = bad["Rename..."]
    assert kind == "identity arm"
    bad["Rename..."] = (kind, "sampling race", c, d, w)
    status, out = _findings(monkeypatch, RULINGS=bad)
    assert status == 1
    assert "is not one of 'identity arm''s SUBS" in out


def test_check_fires_on_an_uncited_ruling(monkeypatch):
    bad = dict(ec.RULINGS)
    kind, sub, _, d, w = bad["Rename..."]
    bad["Rename..."] = (kind, sub, "", d, w)
    status, out = _findings(monkeypatch, RULINGS=bad)
    assert status == 1
    assert "no citation" in out


def test_check_fires_on_a_ruling_with_no_discharge(monkeypatch):
    """A kind with no discharge is a label, which is the whole thing #148 was asked not to ship."""
    bad = dict(ec.RULINGS)
    kind, sub, c, _, w = bad["Rename..."]
    bad["Rename..."] = (kind, sub, c, "", w)
    status, out = _findings(monkeypatch, RULINGS=bad)
    assert status == 1
    assert "no discharge" in out


def test_check_fires_when_the_asset_no_longer_re_derives(monkeypatch):
    """The guard that catches a hand-edited asset, exercised through `check` and not beside it."""
    status, out = _findings(monkeypatch, build=lambda *a, **k: [])
    assert status == 1
    assert "does not reproduce the committed asset" in out


def test_check_fires_when_the_population_moves(monkeypatch):
    status, out = _findings(monkeypatch, POPULATION=POPULATION + 1)
    assert status == 1
    assert "POPULATION pins" in out


def test_check_fires_when_an_outcome_bucket_moves(monkeypatch):
    status, out = _findings(monkeypatch, OUTCOMES={**OUTCOMES, "OK": 64})
    assert status == 1
    assert "OUTCOMES pins" in out


def test_check_fires_when_an_outcome_is_outside_outcomes(monkeypatch):
    real = ec.population()
    status, out = _findings(
        monkeypatch,
        population=lambda _raw=None: [dict(r, outcome="UNKNOWN") if i == 0 else r
                                      for i, r in enumerate(real)])
    assert status == 1
    assert "outcomes outside OUTCOMES: ['UNKNOWN']" in out


def test_check_fires_when_the_ij1_leaf_count_moves(monkeypatch):
    status, out = _findings(monkeypatch, IJ1_LEAVES=ec.IJ1_LEAVES - 1)
    assert status == 1
    assert "IJ1_LEAVES pins" in out


def test_check_fires_on_a_hand_edited_asset(monkeypatch):
    status, out = _findings(monkeypatch, DIGEST="0" * 64)
    assert status == 1
    assert "!= pinned" in out


def test_check_fires_when_an_ij1_row_has_no_reference_row(monkeypatch):
    """The assertion `never measured / no reference row` is scoped by, made to fail on purpose."""
    monkeypatch.setattr(ec, "popup_join",
                        lambda *a, **k: {"Invented Popup Row": "No Such Command"})
    status, out = _findings(monkeypatch)
    assert status == 1
    assert "no reference row at all" in out


def test_check_fires_when_the_free_control_breaks(monkeypatch):
    """Two predicates, one population. If they disagree, the population is not derived.

    The mutant drops exactly one row from the second witness. A one-sided `after_a == "-"` is
    **not** a usable mutant here and finding that out is the point: every row with an empty
    `after_a` also has an empty `after_b`, so the one-sided form selects the same 82 and the
    guard stays green. An inert mutant proves nothing about the guard.
    """
    monkeypatch.setattr(ec, "empty_by_after",
                        lambda row: ec.empty_by_obs(row) and row["label"] != "Rename...")
    status, out = _findings(monkeypatch)
    assert status == 1
    assert "the free control fails" in out


def _left_labels():
    """Labels for the `LEFT` guards, derived from the data rather than named.

    Returns (in the population, filled-with-both-cells-empty-but-outside-it, filled-and-outside-it).
    The last two are in the reference, not in the population and not in `RULINGS`, so planting
    one in `LEFT` trips exactly one guard apiece.
    """
    raw = ec.effects()
    in_pop = {r["label"] for r in ec.population(raw)}
    outside = [r for r in raw if r["label"] not in in_pop and r["label"] not in ec.RULINGS]
    both_empty = next(r["label"] for r in outside
                      if r["after_a"] in ("-", "") and r["after_b"] in ("-", ""))
    filled = next(r["label"] for r in outside
                  if r["after_a"] not in ("-", "") or r["after_b"] not in ("-", ""))
    return sorted(in_pop)[0], both_empty, filled


def test_check_fires_on_a_left_label_back_in_the_population(monkeypatch):
    label, _empty, _filled = _left_labels()
    status, out = _findings(monkeypatch, LEFT={label: "DISCHARGED x"})
    assert status == 1
    assert f"LEFT names {label!r} and it is back in the population" in out


def test_check_fires_on_a_left_label_the_reference_no_longer_holds(monkeypatch):
    status, out = _findings(monkeypatch, LEFT={"No Such Label...": "DISCHARGED x"})
    assert status == 1
    assert "LEFT names 'No Such Label...', which the reference no longer holds at all" in out


def test_check_fires_on_a_left_label_whose_cells_are_still_empty(monkeypatch):
    _pop, empty, _filled = _left_labels()
    status, out = _findings(monkeypatch, LEFT={empty: "DISCHARGED x"})
    assert status == 1
    assert f"LEFT names {empty!r} as having filled and both its cells are empty" in out


def test_check_fires_on_a_left_label_that_still_has_a_ruling(monkeypatch):
    label, _empty, _filled = _left_labels()
    assert label in ec.RULINGS
    status, out = _findings(monkeypatch, LEFT={label: "DISCHARGED x"})
    assert status == 1
    assert f"{label!r} is in LEFT and still has a ruling" in out


def test_check_fires_on_a_left_reason_that_names_neither_outcome(monkeypatch):
    _pop, _empty, filled = _left_labels()
    status, out = _findings(monkeypatch, LEFT={filled: "because"})
    assert status == 1
    assert f"LEFT's reason for {filled!r} says neither DISCHARGED nor NOT A FIX" in out


def test_check_fires_when_the_asset_is_missing(monkeypatch):
    status, out = _findings(monkeypatch, ASSET=ec.ROOT / "does-not-exist.tsv")
    assert status == 1
    assert "no asset at does-not-exist.tsv; run --write" in out


def test_the_two_predicates_read_the_two_columns_they_name(monkeypatch):
    """Synthetic rows, because the committed data cannot separate these.

    `empty_by_obs` and `empty_by_after` select the same 82 rows -- that agreement *is* the free
    control -- so on real data a mutant that makes one of them read the other's columns, or
    loosen its `and` to an `or`, changes nothing. Four hand-made rows pin which columns each
    function reads and that both halves are required.
    """
    both = {"obs_a": "-", "obs_b": "-", "after_a": "x", "after_b": "y"}
    assert ec.empty_by_obs(both) and not ec.empty_by_after(both)
    flip = {"obs_a": "x", "obs_b": "y", "after_a": "-", "after_b": "-"}
    assert ec.empty_by_after(flip) and not ec.empty_by_obs(flip)
    half_obs = {"obs_a": "-", "obs_b": "y", "after_a": "-", "after_b": "y"}
    assert not ec.empty_by_obs(half_obs), "one specimen is not both"
    assert not ec.empty_by_after(half_obs), "one specimen is not both"


def test_the_popup_filter_is_inert_today_and_says_why(monkeypatch):
    """`popup_join`'s `kind == "item"` filter, and the reason a mutant of it survives.

    `roi-popup.tsv` holds eight rows and every one is an item, so dropping the filter changes
    nothing -- an inert mutant. ADR 0014's rule is that an inert mutant is tolerable only when
    the reason names something that will change: ij1's ROI popup gains a separator in
    `ImageCanvas.addPopupItem`'s neighbourhood the moment a row is inserted, and
    `command_survey.leaves()` filters `STRUCTURAL` for exactly that reason. So the filter stays
    and the inertness is pinned rather than assumed.
    """
    kinds = {r["kind"] for r in ec._read_tsv(ec.POPUP)}
    assert kinds == {"item"}, "the filter is no longer inert -- the mutant is now killable"
    assert len(ec.popup_join()) == 8

    monkeypatch.setattr(ec, "_read_tsv", lambda path: [
        {"label": "Sep", "kind": "separator", "at_path": "Edit"},
        {"label": "Real", "kind": "item", "at_path": "Edit > Real"}])
    assert ec.popup_join() == {"Real": "Real"}


# ---------------------------------------------------------------- tier 3: what it cannot check
def test_check_says_out_loud_that_it_cannot_verify_a_kind(capsys):
    """#147 measured why, and the check has to carry it or a green run reads as a verified kind."""
    assert ec.check() == 0
    out = capsys.readouterr().out
    assert "presence, vocabulary and population" in out
    assert "not checkable by any query" in out
    # The caveat must carry its *evidence*, not just its claim. It used to name two rows; #185
    # filled one of their cells, so it now states the population-wide fact -- one cell, five kinds
    # -- which is the stronger form and cannot be retired by a single row moving.
    assert "five" in out and "kinds" in out


def test_rows_with_identical_cells_carry_different_kinds():
    """The example the rule rests on, asserted rather than quoted, and derived rather than named.

    Two rows with the same cell and different kinds is the whole evidence for *"no query can
    produce this column"*. It used to be pinned at `Fonts...` against `Rename...`; #185's re-take
    filled `Fonts...`' cell and took it out of the population, which would have left the sentence
    without its example -- so the pair is now **found** rather than named, and the assertion is
    that the population contains one at all.

    Derived is better here than a fresh pair of names for the reason this test exists: a named pair
    is one edit from vanishing again, and the claim is about the column and not about two rows.
    """
    cells = {r["label"]: (r["obs_a"], r["obs_b"]) for r in ec.population()}
    groups = collections.defaultdict(set)
    for label, cell in cells.items():
        if label in ec.RULINGS:
            groups[cell].add(ec.RULINGS[label][0])
    ambiguous = {cell: kinds for cell, kinds in groups.items() if len(kinds) > 1}
    assert ambiguous, "no cell maps to two kinds, so no query could be wrong about the column"
    # And the flagship instance is still `-` on both specimens, which is the cell most rows have:
    # 78 rows share it and it carries five different kinds.
    assert len(groups[("-", "-")]) >= 2


def test_report_names_every_kind_it_counts():
    text = ec.report(ec.load())
    for kind in ec.KINDS:
        if any(k == kind for k, *_ in ec.RULINGS.values()):
            assert kind in text
    assert "no query can check it is right" in text


@pytest.mark.parametrize("argv", [[], ["--rows"], ["--check"]])
def test_main_runs_every_pane(argv, capsys):
    assert ec.main(argv) == 0
    assert capsys.readouterr().out.strip()


def test_gel_analyzer_downstream_ruling_docs_reflect_dead_dismisser():
    """#187: clarify dead-dismisser park on the four GelAnalyzer rows without breaking pins."""
    gel_rows = ("Select Next Lane", "Plot Lanes", "Re-plot Lanes", "Label Peaks")
    for label in gel_rows:
        kind, sub, *_ = ec.RULINGS[label]
        assert kind == "instrument gap"
        assert sub == "sampling race"
    assert ec.OUTCOMES == {"OK": 63, "NO INSTRUMENT": 11, "NOT RUN": 4, "TIMED OUT": 1}
    assert ec.POPULATION == 79
    assert "dead" in ec.__doc__ or "parks its sweep thread" in ec.__doc__
    assert "Window.doDispose" in ec.__doc__
    src_text = ec.pathlib.Path(ec.__file__).read_text(encoding="utf-8") if hasattr(ec, "pathlib") else __import__("pathlib").Path(ec.__file__).read_text(encoding="utf-8")
    assert "dead-dismisser park at row 340" in src_text

