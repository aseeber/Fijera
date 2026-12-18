"""Which joins key on a column that is actually a key, and why the count cannot say (#192).

[#192](https://github.com/aseeber/PyFiji/issues/192) asked for the join-key check to be a standing
`--check` clause rather than one reading, and `tools/join_keys.py` is that. Three things this module
holds, because each of them is a place a green run could be lying:

THE POPULATION IS DERIVED, SO THE TESTS ASSERT THE DERIVATION AND NOT THE COUNT
==============================================================================
The ticket costed the population as *"23 sites across 15 tools"*, greppable. Walked as an AST it is
**93 sites in 30 files**, 68 groups, because a grep cannot see a comprehension whose `{` and whose
`for` are on different lines nor the `for r in T: d[r["k"]] = r` spelling. So the tests plant each
shape and each near-shape in source text -- `test_the_shapes_are_read_and_the_counter_is_not` is
where the exclusion lives -- rather than trusting a number this file would then have to retype.

EVERY CLAUSE GETS A FAULT ONLY IT CATCHES
=========================================
`docs/agents/testing-instruments.md`: a test asserting a non-zero exit cannot tell one clause from
another. `tags()` reads the tag off each complaint and every clause below is planted for
individually, which is what keeps `CLAUSE_DEBT["join_keys"]` at zero. The population clause is the
one that fires *alongside* others by construction -- a planted site moves the count -- so
`derived_pins` quiets it by pinning what was measured, which is not the same as silencing it:
`test_the_population_pin_fires_in_both_directions` holds it on its own.

BOTH HALVES OF THE ONE COLLISION THAT STAYS
===========================================
`command_survey.pane_tier`'s `iface_of` keys on a label that collides on 10 keys over 20 rows, and
it is right anyway because all 10 agree on the columns it reads. A count of the harm today cannot
tell that from `pane_pyfiji`'s `by_label`, which was inert because the branch reading it is dead
and **wrong for all 36 of its collisions**. So the tests assert the two halves separately, and
`test_the_two_inert_collisions_were_inert_for_opposite_reasons` is the pair read side by side.
"""
from __future__ import annotations

import ast
import collections
import copy
import functools
import gc
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs
import join_keys as jk

#: `sites()` and `accumulators()` re-read every file in `tools/` on each call, and most of this
#: module's runtime was that walk repeated by every test that asks. `_scan` and `_scan_reads` are
#: already `lru_cache`d in `join_keys` and hand back fresh copies, so the only thing left to
#: remember is the directory walk, keyed on each file's name, mtime and size.
_WALKS = ("sites", "accumulators")


def _stamp():
    return (jk.TOOLS, tuple((p.name, st.st_mtime_ns, st.st_size)
                            for p in sorted(jk.TOOLS.glob("*.py"))
                            for st in (p.stat(),)))


def _walk_cached(real):
    """`real()`, answered from a copy of the last answer while `tools/` is unchanged."""
    seen: dict = {}

    @functools.wraps(real)
    def wrapper(*args, **kwargs):
        if args or kwargs:
            return real(*args, **kwargs)
        stamp = _stamp()
        if seen.get("stamp") != stamp:
            seen["stamp"], seen["value"] = stamp, real()
        return [copy.copy(s) for s in seen["value"]]
    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _walk_each_tree_once():
    patch = pytest.MonkeyPatch()
    for name in _WALKS:
        patch.setattr(jk, name, _walk_cached(getattr(jk, name)))
    yield
    patch.undo()


def tags(found=None) -> set[str]:
    """The tag of every complaint, so a test can assert WHICH clause fired."""
    return {f.split(":", 1)[0] for f in jk.findings(found)}


@pytest.fixture()
def derived_pins(monkeypatch):
    """Pin `POPULATION` at what the tree actually holds, so the population clause is quiet.

    Quiet, not silenced: a test that plants a site would otherwise trip the count clause as well
    as the one under test, and a two-tag verdict cannot say which clause caught the fault.
    """
    def pin(found):
        seen = jk.resolve(found)
        rows = jk.enumeration(found)
        monkeypatch.setitem(jk.POPULATION, "sites", len(found))
        monkeypatch.setitem(jk.POPULATION, "groups", len(jk.groups(found)))
        monkeypatch.setitem(jk.POPULATION, "files", len({s.tool for s in found}))
        monkeypatch.setitem(jk.POPULATION, "measured",
                            sum(1 for k, _ in seen["matched"] if k.kind in jk._MEASURED))
        monkeypatch.setitem(jk.POPULATION, "tables", len({r[4] for r in rows if r[4]}))
    return pin


# --------------------------------------------------------------------------- the derivation

PLANTED = '''
def a_comprehension(rows):
    return {r["label"]: r for r in rows}


def a_comprehension_with_a_filter(rows):
    return {r["label"]: r for r in rows if r["kind"] == "item"}


def a_loop(rows):
    out = {}
    for r in rows:
        out[r["label"]] = r
    return out


def a_nested_loop(rows):
    out = {}
    for r in rows:
        out[r["mechanism"]][r["reading"]] = r
    return out


def a_dict_call(rows):
    return dict((r["label"], r) for r in rows)


def a_two_generator_comprehension(groups):
    return {r["label"]: r for group in groups for r in group}


def keyed_on_the_first_of_two_generators(rows):
    return {r["label"]: x for r in rows for x in r["cells"]}


def two_generators_binding_one_name(a, b):
    return {r["label"]: 1 for r in a for r in b}


def a_dict_call_binding_one_name(a, b):
    return dict((r["label"], 1) for r in a for r in b)


def a_counter(rows):
    out = {}
    for r in rows:
        out[r["label"]] = out.get(r["label"], 0) + 1
    return out


def a_subscript_counter(rows):
    out = {}
    for r in rows:
        out[r["label"]] = out[r["label"]] + 1
    return out


def a_setdefault(rows):
    out = {}
    for r in rows:
        out.setdefault(r["label"], []).append(r)
    return out


def keyed_on_something_else(rows):
    return {r.label: r for r in rows}
'''


def test_the_shapes_are_read_and_the_counter_is_not():
    """Five spellings of the lossy build; three near-shapes that are not it."""
    lossy, accum = jk._scan(PLANTED, "planted")
    assert [(s.func, s.cols, s.shape) for s in lossy] == [
        ("a_comprehension", ("label",), "comp"),
        ("a_comprehension_with_a_filter", ("label",), "comp"),
        ("a_loop", ("label",), "loop"),
        # nested, because `per[row["mechanism"]][row["reading"]] = ...` loses a row exactly as
        # the flat spelling does -- `mechanism_reach` has two, keyed on the same pair in
        # opposite orders, and a scanner reading only the outer subscript would miss both.
        ("a_nested_loop", ("mechanism", "reading"), "loop"),
        ("a_dict_call", ("label",), "dict()"),
        # keyed on the LAST generator's target, which reading `generators[0]` would have called
        # keyless. The tree holds none today; the mutation pass is what asked for it.
        ("a_two_generator_comprehension", ("label",), "comp"),
        # and the other way round, because reading only the last generator is the same shortcut
        # from the other end -- round 2 of the pass flipped `generators` to `generators[-1:]`
        # and the case above could not tell.
        ("keyed_on_the_first_of_two_generators", ("label",), "comp"),
        ("two_generators_binding_one_name", ("label",), "comp"),
        ("a_dict_call_binding_one_name", ("label",), "dict()"),
    ]
    # ONE site per comprehension, which is what the `break` is for: two generators may bind the
    # same name -- legal Python, and absent from this tree -- and without it the same build would
    # be counted twice and resolved twice.
    for func in ("two_generators_binding_one_name", "a_dict_call_binding_one_name"):
        assert len([s for s in lossy if s.func == func]) == 1, func
        assert next(s for s in lossy if s.func == func).source == "a", func
    # and the iterable recorded is the generator the rows come from, not the outer loop
    assert next(s for s in lossy
                if s.func == "a_two_generator_comprehension").source == "group"
    # both spellings of a counter: the `.get` arm and the subscript arm. Only the first occurs
    # in `tools/` today, so the second is planted -- an unfired arm is a guaranteed survivor.
    assert [(s.func, s.cols) for s in accum] == [("a_counter", ("label",)),
                                                 ("a_subscript_counter", ("label",))]
    # `setdefault(...).append(...)` and a key that is not a column never had the shape at all.
    assert "a_setdefault" not in {s.func for s in lossy + accum}
    assert "keyed_on_something_else" not in {s.func for s in lossy + accum}


def test_the_filter_is_part_of_the_sites_identity():
    """Narrow a comprehension's `if` and the group is new, so a stale resolution cannot ride on.

    This is what makes the typed half of the table safe: `FILTERS` holds a *copy* of the site's
    own filter, and a copy that stops matching would otherwise answer with the old rows.
    """
    lossy, _ = jk._scan(PLANTED, "planted")
    plain = next(s for s in lossy if s.func == "a_comprehension")
    filtered = next(s for s in lossy if s.func == "a_comprehension_with_a_filter")
    assert plain.where == ""
    assert filtered.where == "r['kind'] == 'item'"
    assert plain.group != filtered.group
    # the same tool, the same key and the same iterable: the filter is the whole difference
    assert ((plain.group[0], plain.group[2], plain.group[3])
            == (filtered.group[0], filtered.group[2], filtered.group[3]))
    assert plain.group[4] != filtered.group[4]


def test_the_population_is_four_times_the_tickets_figure():
    """#192 said 23 sites across 15 tools. Derived, it is 93 across 30, in 68 groups.

    88/28/64 when #192 resolved, and 89/29/65 once
    [#196](https://github.com/aseeber/PyFiji/issues/196) added `tools/check_sweep.py`, whose
    `findings` keys its rows by tool. **Then two tickets added a join between one reading of the
    pin and the next**, and the figures here are the merge of both rather than either:

      * [#223](https://github.com/aseeber/PyFiji/issues/223) a second `{label: row}` over
        `command-effects.tsv` inside `static_writers.findings` -- the same table on the same key
        as a site already declared, which is why `groups` did not move for it;
      * [#220](https://github.com/aseeber/PyFiji/issues/220) `cause_bounds.report` keying on
        `cause` over a table no other join reads, which moved all three.

    Each branch read 90 and **neither was the merged figure**, which is the sharpest instance of
    this pin's own lesson: a count that moves is the finding, and two counts that moved from the
    same base do not add up by inspection. Moved rather than loosened.

    91/30/66 -> 93/30/68 with [#204](https://github.com/aseeber/PyFiji/issues/204), two joins in
    `outside_jvm` that price a sixth door and decline it: `empty_rulings` keys `empty-cells.tsv`
    by label so a candidate row can be asked why its cell is empty, and `raise_trade` keys
    `command-effects.tsv` by label so a crossing row can be tested for `excluded()`. Two new
    groups and no new file, because both sit beside a join this table already declared.

    93/30/68 -> 94/31/69 with [#307](https://github.com/aseeber/PyFiji/issues/307), one join
    in `image_math_survey.read_env`, and it is #220's shape rather than #204's: a new group, in
    a file that held no join at all, over a table nothing else keys. It exists because that
    reference grew a `--measure` flag, and a run that rewrites a committed asset has to be able
    to refuse to — `rows.threw` and `prefs.loaded` are the two cells it reads back to decide.

    94/31/69 -> 95/32/70 with [#328](https://github.com/aseeber/PyFiji/issues/328), and it is
    the paragraph above repeated line for line one ticket later:
    `rank_filters_survey.read_env`, a new group, in a file that held no join, over a table
    nothing else keys, because that reference grew a `--measure` flag too. **Two consecutive
    tickets moving the same three figures by one each for the same structural reason is what
    this pin is for** — the shape is now predictable enough to say what the next `--measure`
    flag will cost before anybody writes it, which is the opposite of the #223/#220 collision
    the paragraphs above record.

    95/32/70 -> 96/33/71 with [#358](https://github.com/aseeber/PyFiji/issues/358), and
    **the prediction the paragraph above made is what this entry is.**
    `contrast_enhancer_survey.read_env`, a new group, in a file that held no join, over a
    table nothing else keys, because that reference grew a `--measure` flag as well: +1 on
    all three, third consecutive ticket, same structural reason. The cell it reads back that
    the other two did not have is `analyzer.measurements` — ij1's own measurement word,
    whose `LIMIT` bit decides whether `StackStatistics` restricts itself to a threshold — so
    the join is load-bearing for a *third* reason beyond `rows.threw` and `prefs.loaded`.

    A pin whose next move was predicted and then observed has stopped ratcheting against
    surprise here and started ratcheting against a `--measure` flag landing **without** its
    env table, which is the failure it would now catch.

    96/33/71 -> 97/34/72 with [#433](https://github.com/aseeber/PyFiji/issues/433), a
    **fourth** consecutive ticket of exactly the same shape: `shadows_survey.read_env`, a
    new group, in a file that held no join, over a table nothing else keys, because that
    reference grew a `--measure` flag too. The cell it reads back that none of the three
    above has is `ij.instance` — whether `IJ.getInstance()` was null in the measuring JVM,
    which is the condition that turned `IJ.error` from a modal dialog into a
    `System.out.println` and so made `Shadows Demo`'s refusal measurable at all. So the
    fourth instance of one structure carries a fourth distinct reason for the join to exist,
    which is the observation the entry above could not make from three.

    97/34/72 -> 98/35/73 with [#427](https://github.com/aseeber/PyFiji/issues/427), a
    **fifth**, and the reason it carries is of a different *kind* from the four above.
    `filters_survey.read_env` is the same shape — a new group, in a file that held no join,
    over a table nothing else keys — and the cell it reads back is `macro.options`, which
    the three references before it also record. What differs is what that cell **is**: for
    them it is provenance, a note about the JVM the run happened in, because each installed
    an options string around one group. `ij.plugin.filter.Filters` builds a `GenericDialog`
    inside `run` (`Filters.java:74-76`) rather than in a `showDialog` the runner could
    decline to call, so the string is in force from the first row of that table to the last
    and **every** `noise` row was measured under it. The join is therefore load-bearing for
    a fifth reason and the reason is a *precondition* rather than a fact about the JVM —
    which is what four instances of one structure could not show and a fifth could.

    98/35/73 -> 99/36/74 with [#426](https://github.com/aseeber/PyFiji/issues/426), a
    **sixth**, and this one differs from all five in the *reader* rather than in the key.
    `filler_survey.read_env` and `read_reference` pass `quoting=csv.QUOTE_NONE`, where every
    other reader in this population takes `csv.DictReader`'s default `quotechar` of `"`.
    No oracle here quotes anything — `cell()` strips tabs and newlines and nothing else — so
    a default-quoted reader silently unquotes any cell that *starts* with a double quote,
    and `Filler.clearOutside:212`'s message does: `IJ.error("\"Clear Outside\" does not work
    with line selections.")`. The first run of that survey reported eight disagreements in
    which PyFiji had the string right and the reader had eaten ij1's first and last
    characters.

    So the sixth instance says something none of the five could: the population is a census
    of **joins**, and a join is only as good as the table surviving the trip back in. Five
    entries above are keyed correctly by readers that would corrupt exactly one shape of
    cell, and none of their tables happens to hold one.

    99/36/74 -> 100/37/75 with [#413](https://github.com/aseeber/PyFiji/issues/413), a
    **seventh**, and it is the first whose *sibling* reader is the finding.
    `convolver_survey.read_env` is the same shape a seventh time — a new group, in a file
    that held no join, over a table nothing else keys — and it is back off #426's
    `QUOTE_NONE`, because this oracle's two error messages carry no double quote.
    `read_reference` beside it keys on **nothing**, and it cannot: no column or tuple of
    columns is unique over `convolver-reference.tsv`'s 235 rows, because thirteen `scale`
    rows share `specimen`, `state` and `roi` as `-` and differ only in `kernel`. So
    `--compare` iterates that table by position rather than joining on it.

    That is the distinction six entries of one shape could not draw: **an unkeyed reader of
    a committed table is not an unresolved join, it is a table that was never a map.** This
    pin counts one reader in that file and is right to count one.

    102/39/77 -> 103/40/78 with [#379](https://github.com/aseeber/PyFiji/issues/379), a
    **tenth**, and the first of the ten to move the join side while leaving `accumulators`
    where #338 put it: `scaler_survey.compare` tallies with three bare `+= 1` counters over
    locals, which `_accumulates` cannot see and should not. The join is `key` a tenth time,
    over `scaler-env.tsv`; the cell that is only this one's is `thread.name`, because
    `Macro.getOptions` gates on it (`Macro.java:86-95`) and an oracle that drives a
    `GenericDialog` under macro options without renaming its thread opens a real modal window
    on somebody's desktop. That makes it a lock claim as well as provenance, which
    `shadows_survey`'s `ij.instance` was for a softer reason.

    101/38/76 -> 102/39/77 with [#338](https://github.com/aseeber/PyFiji/issues/338), a
    **ninth**, and the first of the nine whose ticket also moved `accumulators` — `compare`
    tallies its rows per group with `counts.get(g, 0) + 1`, which is the shape that is not the
    hazard. The join itself is `key` a ninth time over `command-lister-env.tsv`; what is new in
    the cell is a second negative about ambient state, `menus.loaded`, beside the `prefs.loaded`
    every one of the eight before it reads.

    100/37/75 -> 101/38/76 with [#432](https://github.com/aseeber/PyFiji/issues/432), an
    **eighth**, and it is the first whose env table changed what a *cell* of it means rather
    than what the reader does with it. Every `measure` of the seven above refuses when
    `rows.threw` is anything but 0; nine rows of `salt-and-pepper-reference.tsv` are refusals
    ij1 makes, so that cell had to stop being a yes-or-no and become a question about which
    groups threw. The join is `key` an eighth time; what moved is the meaning downstream of
    it, which is the kind of thing a population count cannot see and an entry can.
    """
    found = jk.sites()
    # 103 -> 104, 40 -> 41 and 78 -> 79 with
    # [#392](https://github.com/aseeber/PyFiji/issues/392): `stack_statistics_survey.read_env`
    # keys `stack-statistics-env.tsv` on `key`, the eleventh of that shape. `accumulators`
    # moves with it, 6 -> 7, for #338's reason and not #379's — `compare` tallies its groups
    # with `counts.get(g, 0) + 1`, the expression that reads the dict it writes.
    #
    # 104 -> 105, 41 -> 42 and 79 -> 80 with
    # [#366](https://github.com/aseeber/PyFiji/issues/366): `gaussian_blur_3d_survey.read_env`
    # keys `gaussian-blur-3d-env.tsv` on `key`, the twelfth of that shape, and its `compare`
    # tallies groups the same way -- so `accumulators` moves too, 7 -> 8. Three of the twelve
    # have now moved both numbers and nine have moved one, which is what the two pins being
    # separate is for.
    #
    # 105 -> 106, 42 -> 43 and 80 -> 81 with
    # [#431](https://github.com/aseeber/PyFiji/issues/431): `rotator_survey.read_env` keys
    # `rotator-env.tsv` on `key`, the thirteenth of that shape. `accumulators` moves by
    # **two** this time, 8 -> 10, which no earlier ticket has done: `compare` tallies its
    # groups the usual way *and* tallies a second dict beside it — `gated`, the cells the
    # survey has no driver for. (They waited on the slider until
    # [#545](https://github.com/aseeber/PyFiji/issues/545) built it; `rotator_survey.
    # _drive_row` is still a stub, so the counter is live and the reason has changed.) A
    # survey that cannot answer part of its own table has two counters because it has two
    # answers to report.
    #
    # 106 -> 107, 43 -> 44 and 81 -> 82 with
    # [#411](https://github.com/aseeber/PyFiji/issues/411):
    # `background_subtracter_survey.read_env` keys `background-subtracter-env.tsv` on `key`,
    # the fourteenth of that shape. `accumulators` moves by **one**, 10 -> 11, which is the
    # other half of the entry above: that survey's row refuses and keeps a second `gated`
    # tally, this one's runs and keeps only `counts`. So the pair of pins now separates a
    # refusing row from a running one without either number being about refusal.
    #
    # 107 -> 108, 44 -> 45 and 82 -> 83 with
    # [#446](https://github.com/aseeber/PyFiji/issues/446): `transformer_survey.read_env`
    # keys `transformer-env.tsv` on `key`, the fifteenth of that shape. `accumulators` moves
    # by **one**, 11 -> 12, on the running-row side of the split the two entries above drew:
    # four rows, all four built, one `counts` tally over eight groups and no second dict to
    # keep. Fifteen consecutive `read_env` sites is now long enough that the interesting
    # number is the *accumulator* increment, which has been 1, 1, 2, 1, 1 over the last five.
    #
    # 108 -> 110, 45 -> 46 and 83 -> 85 with
    # [#449](https://github.com/aseeber/PyFiji/issues/449), and it is the **first ticket to
    # move `sites` by more than one since this pin existed**. `writer_survey.read_env` is the
    # sixteenth `read_env` of the usual shape; what is new is the second group beside it.
    # `asked_by_case` keys `writer-reference.tsv` on **three** columns — `(group, case,
    # specimen)` — and is the first join here built by a function that is not a `read_*`, so
    # `groups` moves by two where `files` moves by one. The third site is `compare` reading
    # that map back.
    #
    # `accumulators` moves by **one**, 12 -> 13, and it lands on the *refusing* side of the
    # split #431 and #411 drew without taking that side's second counter. Every row this
    # survey grades refuses, so by #431's reading it should keep a `gated` tally; it does not,
    # because what such a tally would count is printed straight off `agrees` — the cells
    # recorded past the chooser. So the split those two entries drew is about what a survey
    # *stores*, not about whether its row refuses, and this is the case that separates them.
    #
    # **111/47/86 with [#448](https://github.com/aseeber/PyFiji/issues/448)**, and it is the
    # entry that settles the split the paragraph above is still arguing about.
    # `unsharp_mask_survey` is the seventeenth consecutive `read_env`, and its `accumulators`
    # holds at **13**: `compare` keeps four plain integers — `agree`, `disagree`, `refused`,
    # `excused` — and not one of them is keyed by anything, so there is no tally for this
    # walk to find. #431 read the refusing side as keeping a second counter and #449 found a
    # refusing survey that kept none; this one keeps none at all and is not refusing either,
    # which is the last corner of that two-by-two and the plainest statement of what an
    # accumulator is: a count **per key**, not a count.
    #
    # **112/48/87 with [#447](https://github.com/aseeber/PyFiji/issues/447), and
    # `accumulators` 13 -> 15** -- the second landing ever to move that term by two, and the
    # first to move it for a reason the paragraph above did not anticipate. #431's pair was
    # two tallies over the **same** vocabulary (cells per group, gated per group);
    # `translator_survey.compare` keeps a third over a different one -- gated cells per
    # **gate** -- because it is the first survey in the tree whose subject waits on two
    # absences at once. 488 cells wait on that survey's own unwritten slider driver -- the
    # widget is built since #545 and `translator_survey` has not been re-driven -- and 19 on
    # `Roi.setLocation(double,double)`, and a single `gated` total would have let either hide
    # inside the other's number. So an accumulator is a count per key, and this entry adds
    # that *which* key is a design decision the tool can see.
    # **113/49/88 with [#428](https://github.com/aseeber/PyFiji/issues/428)**, the nineteenth
    # consecutive `read_env` and a `+1` on all three for the same reason as the eighteen before
    # it: a new survey file, a new group, a new site. What its env table adds to this
    # population's vocabulary is `statics.unmoved`, a key whose subject is the **instrument**
    # rather than ij1 -- `FractalBoxCounter.sizes` and `.blackBackground` are `static`, so a
    # table whose later groups read them after an earlier group had moved them would be a table
    # about two different sets of defaults.
    # **114/50/89 with [#414](https://github.com/aseeber/PyFiji/issues/414)**, the twentieth
    # consecutive `read_env` and the tenth `+1` on all three in a row. What its env table adds
    # to this population's vocabulary is `displayFilter.set`, and it is the first key here that
    # **gates the instrument's own lock classification** rather than recording what ij1 did:
    # `FFTFilter.filterLargeSmall:400-404` opens a window when that static is true, so
    # `fft_filter_survey.measure` refuses any table whose cell is not `false` and the *neither*
    # row `fiji-locks.md` claims for the oracle is enforced by the tool that writes it.
    # **#368 is the twenty-first consecutive `read_env` and the first since #448 to move
    # `accumulators`** — by two, from one tool. `grouped_z_project_survey.compare` keeps three
    # counters: cells per group, gated cells per group, and gated cells per **reason**, and the
    # third is the only entry in this population whose key is a *refusal sentence* rather than
    # a column of a table. All three read the dict they write, so a duplicate key is the whole
    # point of them and the exclusion `accumulators()` exists for holds unchanged.
    # **#374 is the twenty-second consecutive `read_env` and the second in a row to move
    # `accumulators` by two.** `montage_survey.compare` keeps the same three counters #368's
    # does, and the third of them has the same prose key -- so *"the only entry in this
    # population whose key is a refusal sentence"* is now two entries, both counting a cell a
    # row was not allowed to answer. The first was a one-off; the second is what makes it a
    # convention, and this comment is where the next one gets to stop being a finding.
    # **#409 is the twenty-third consecutive `read_env` and the third in a row to move
    # `accumulators` by two.** `z_axis_profiler_survey.compare` keeps the same three counters
    # #368's and #374's do, and this is where the second comment's *"the next one gets to stop
    # being a finding"* is taken up: the prose key is the convention now, and what the third
    # entry adds is a table with **three** reasons in it rather than one — a row can be gated
    # by more than one absence, and a counter keyed on the sentence is what makes the split
    # visible instead of a single `gated` total.
    # **#386 is the twenty-fourth consecutive `read_env` and the fourth in a row to move
    # `accumulators` by two** -- and the first to move it by two from a survey whose row
    # reaches **no absence at all**. `slicer_survey.compare` keeps the same three counters
    # the three above it do, and two of them count zero on every run: the row's one raise is
    # behind ij1's own null guard and no macro-driven click reaches it. So this term counts
    # the *shape* of a `compare` rather than what a run of it holds, which the three entries
    # above could not say because all three had something to gate.
    # **#376 is the twenty-fifth consecutive `read_env` and the fifth in a row to move
    # `accumulators` by two** -- and the first whose prose-keyed counter has to tell **two**
    # refusals apart rather than count one. `projector_survey.compare` keeps the same three
    # counters the four above it do, and the third holds `the three-argument IJ.run` and
    # `HyperStackConverter.toHyperStack` at 36 cells each: #409's entry said a row can be gated
    # by more than one absence and measured three of them on one row, and this is the first
    # where the two sentences belong to two *different* arms of the same class, each behind two
    # conditions. So the convention now has a table with two reasons, three reasons, and one
    # that counts zero -- every shape a `compare` can take.
    # **#387 is the twenty-sixth consecutive `read_env` and the first since #368 **not** to
    # move `accumulators`.** The five entries above trace a convention — three counters, the
    # third keyed on a refusal sentence — and this one shows what the convention is made of:
    # `stack_combiner_survey.compare` keeps a single `by_column` tally and no gated counter at
    # all, because the row it measures reaches no absence and the table is one row per call
    # with one column per answer rather than one row per cell. #386's entry said the term
    # counts the *shape* of a `compare` rather than what a run of it holds; this is that
    # reading's other half, a `compare` whose shape has no room for the prose key. What its env
    # table adds to the vocabulary is `toolbar.background.unloaded`/`.restored`, the first pair
    # here that brackets a value the oracle **wrote** — `Toolbar.backgroundColor` is planted
    # white by reflection for half the cases, and `measure()` refuses a table whose two cells
    # disagree.
    # **#390's entry is the plainest of the five that hold `accumulators` while moving the
    # other three**: `stack_reducer_survey.compare` tallies disagreements by column and
    # nothing else counts up, because nothing in that table is excused -- 572 of 572 agree,
    # so there is no residue dict and no gated cell for a prose key to name. Its env table's
    # contribution to the vocabulary is an **absence**: no `windows.constructed` beside
    # `windows.open`, because `Window.getWindows()` answers the garbage collector and four
    # runs of one script gave 12, 9, 11 and 6.
    # **#450's entry holds `accumulators` for a sixth reason, and it is the first that holds
    # it while carrying *two* kinds of excuse.** `xy_writer_survey` has a residue dict
    # (`D2S_RESIDUE`, one value of eighteen) **and** a gated set (`GATED` for a reference row,
    # `POLY_GATED` for two env cells) -- and all three are closed literals with the reason
    # beside them, so `compare` reports `gated` as arithmetic off `len(GATED)` and accumulates
    # nothing. #408 held the pin with a residue that was a literal and #410 with a gate that
    # was an assertion; this one is both at once, which is the case that says the pin is about
    # the **shape of the excuse** and not about how many there are.
    #
    # Its env table's contribution to the vocabulary is two groups no table here has had:
    # `cal.<name>`/`roi.<kind>` in place of the `pixels.<name>` mirror -- this row reads no
    # pixel, so a specimen *is* a calibration and a selection -- and `poly.<kind>`/
    # `fpoly.<kind>`, which are not about this row at all but about `ij.gui.Roi`'s two
    # accessors, recorded because one statement of the subject has eight implementations
    # behind it and twenty-four files reach seven.
    # **#430's entry holds `accumulators` for a seventh reason, and it is the first where the
    # excused figure is a *product*.** `roi_writer_survey.compare` reports `gated` as
    # `len(GATED) * len(GRADED)` — two rows times fourteen columns, computed once off two
    # closed literals — where the six before it reported a length or a constant. A product
    # looks more like a tally than a length does, which is exactly why it is worth the line:
    # what the pin is about is whether anything **increments**, and nothing here does.
    #
    # Its env table's contribution to the vocabulary is a group no table here has had:
    # `sdname.<fname>`, which records `ij.io.SaveDialog.getFileName()` for five basenames.
    # That is the first cell in this tree measuring **the mechanism a row refuses at** rather
    # than the row — every `ij.io.SaveDialog` entry in the queue has that chooser in common
    # and none of them had ever asked it anything.
    # **#373's entry holds `accumulators` for an eighth reason, and it is the first where the
    # excuse is *empty*.** `measurements_writer_survey.GATED` is `{}`, so `compare` reports
    # `gated` as zero — a product of an empty literal, which is the seventh reason's shape at
    # its limit. The line is worth having because the dict is still read, still printed and
    # still counted: a survey that had deleted it rather than emptying it would have put a
    # future gate *outside* the arithmetic, and `command_survey.live_refusals` makes the same
    # argument about an `OPEN_SAMPLES_GAPS` that is empty today.
    #
    # Its env table's contribution to the vocabulary is two groups no table here has had.
    # `reflect.<field>` records which six private fields the oracle opened with
    # `Field.setAccessible(true)` — the first cell in this tree about **the instrument's own
    # reach** rather than about a specimen or a mechanism. And `front.window`,
    # `is.results.window` and `frame.results` record three tests the transcription **walks
    # past**, which is a negative fact: the claim they join is that two arms of
    # `MeasurementsWriter.save` are unreachable here *and were not taken in ij1 either*.
    # **#355 moves the first three by one and `accumulators` by two**, which is the first
    # landing since #409 to move the fourth at all and the first ever to move it with an
    # **empty** `GATED`. `circular_roi_maker_survey.compare` keys a per-group counter and a
    # per-group *gated* counter, both on `row["group"]`, so the walk sees two sites where
    # #373's equivalent pair contributed one — the difference is the column, not the gate.
    # #409's +2 was three gate reasons; this one's gate reasons are none. Two landings, one
    # figure, opposite causes: read this number off `python tools/join_keys.py` and never off
    # the shape of the survey that moved it.
    # **#357 moves the first three by one and holds `accumulators` at 27**, which is the
    # first hold since #355 moved it and is that entry's own difference read from the other
    # side: `composite_converter_survey.compare` keys **one** counter on a reference column,
    # `per_field` on `row["field"]`, and reports its gated cells off a bare `gated += 1` over
    # a local. So a survey with a gate moves this figure by two or not at all, and what
    # decides it is whether the gate is tallied per key or counted in a local — not whether
    # there is a gate. #355's `GATED` was empty and moved it; this one's is not and does not.
    # **#367 moves the first three by one and `accumulators` by two, which is #355's shape
    # repeating for the first time and the prediction the entry above made holding.**
    # `grid_survey.compare` keys `counts` and `gated` both on `row["group"]`, so the walk sees
    # two sites on one column; its third tally, `reasons`, is keyed on a local sentence and is
    # not one. Two of the three landings that have moved this figure moved it for the same
    # cause and the third did not move it at all, which is the entry above's *what decides it
    # is whether the gate is tallied per key or counted in a local* arriving as a reading that
    # held rather than one taken once.
    # **#389 moves the first three by one and `accumulators` by two a third time, and it is
    # the reading that retires the question.** `stack_plotter_survey.compare` keys `counts`
    # and `gated` both on `row["group"]` and tallies `reasons` on a local sentence — and its
    # `GATED` is *not* empty, where #355's was. So the figure has now moved by two with a
    # gate and by two without one, and held at a survey that had a gate counted in a local:
    # the cause is the pair of column-keyed counters and the gate decides nothing.
    # **#445 moves the first three by one and `accumulators` by two a fourth time, and its
    # gate is the first that is not keyed by group at all.** `stack_labeler_survey.compare`
    # keys `counts` and `gated` both on `row["group"]` — the same two sites — and tallies
    # `reasons` on a local sentence. What is new is the gate's *granularity*: `GATED` is keyed
    # on `"group"` and `GATED_FIELDS` on `"group.field"`, so three of its four reasons withhold
    # single fields rather than whole groups, where #389 withheld two whole groups and #367
    # withheld nothing. The figure moved by the same two. Empty, whole-group and per-field have
    # now all been measured against it, and the reading is unchanged: the pair of column-keyed
    # counters is the cause, and neither the presence of a gate nor its granularity is.
    # **#369 moves the first three by one and holds `accumulators` at 33, and the hold has a
    # cause neither of the two the entries above have been arguing between.**
    # `histogram_survey.compare` has a gate — 975 of 4,093 cells over six reasons, of all
    # three widths: two whole groups, three whole *cases* picked out by a state string, and
    # one single field. It tallies that gate in `gated[reason] = gated.get(reason, 0) + 1`,
    # keyed on a **local sentence**, and reports `compared` and `differ` off bare integers.
    # So the walk sees no column-keyed counter at all.
    #
    # Which is a third possibility, and the reading above did not have it: a gate can be
    # tallied per key (#355, #367, #389, #445, which each moved this figure by two), counted
    # in a local (#357, which held it), **or keyed on something that is not a column of the
    # table** — which also holds it, and for a different reason. The cause is unchanged and
    # is now stated in the form that survives all three: this figure counts *sites that key
    # on a reference column*, and a tally is only one of those if its key came out of a row.
    #
    # **#378 is the first ticket here to move the first two by two and one, and the first
    # whose second `read_env` is not about a row at all.** `scale_bar_survey` declares
    # `read_env` over `scale-bar-env.tsv` and `read_ink_env` over `glyph-ink-env.tsv`, and the
    # second belongs to `src/pyfiji/ij1/glyph_ink.txt` — a **run-time asset**, the second
    # shipped font table in this package — whose `decompose.failed` cell says whether the
    # per-character rows it ships can still rebuild a string. Two readers rather than one with
    # a `path` argument, because a join keyed over `read_tsv(path)` names no table and arrives
    # unclassifiable: this tool reported exactly that before the split, which is the check
    # working on its author. Both readers are in one file, so `sites` and `groups` move by two
    # where `files` moves by one.
    #
    # `accumulators` does **not** move, and set against the five entries above that is what
    # this landing is worth here. Four of those moved it by two and each of the four had a
    # gate; #445's read the gate's granularity and #389's its scope, and the figure did the
    # same thing every time. #369 is the one that held, and it held because its gate keys on
    # something that is not a column. This one holds for a **third** reason, which is neither:
    # `scale_bar_survey.compare` keeps one counter per outcome and no prose
    # key at all, so a landing carrying two reference tables and 4,985 graded cells moves this
    # figure by nothing — which is the cleanest statement yet that what it counts is the
    # *shape of the tally* and not the size of the measurement behind it.
    #
    # **#407 moves three by one and `accumulators` by two**, from a survey with a gate that
    # is three whole cases and two single fields. Set against the entry above, the two
    # halves of this pin separate cleanly: that landing brought two reference tables and
    # moved `accumulators` by nothing, this one brings one and moves it by two -- because
    # its `compare` prints a per-group census with the gate counted in it, so `gated` has
    # to be keyed the way `counts` is. What the figure watches is the shape of the tally.
    #
    # **#371 moves three by one and `accumulators` by ONE**, which no entry above has done:
    # every landing since #355 that moved that figure moved it by two, because `compare` kept
    # a per-group counter *and* a per-group gated counter. `lut_editor_survey.compare` keeps
    # `counts` and nothing else, because the row is built and all 427 of its cells are
    # answered — there is no gate for a second key to be keyed on. So the rule this pin has
    # been tracking is unchanged and yields an odd increment for the first time, and the
    # missing half is an absence of gate rather than a different tally shape.
    #
    # **#375 moves three by one and `accumulators` by NOTHING, from a survey that does have a
    # gate and does print a per-group census** — which is the one combination #407's entry
    # above ruled out in as many words. `orthogonal_views_survey.compare` keys **one** dict on
    # `row["group"]` whose value is a three-slot list and tallies `bucket[0] += 1`, so three
    # counters live under one key and `_accumulates` — which reads `d[k] = d.get(k, 0) + 1` —
    # sees none of them. The rule the pin tracks is intact and one word sharper: the tally has
    # to be keyed per key **and recognisably**, because a counter reached through an indexed
    # list is keyed just as firmly and is invisible to this reading. That is a limit of the
    # instrument rather than of the rule, and widening `_accumulates` would move a figure whose
    # whole value is that every past increment was explained — so it is written down instead.
    #
    # **#494 moves three by one and `accumulators` by NOTHING for the second time running,
    # and this one is not a blind spot.** #375's entry above is the case where
    # `_accumulates` could not see three counters because they lived in an indexed list.
    # `plain_writers_survey.grade` writes the recognised expression outright —
    # `per_column[column] = per_column.get(column, 0) + 1` — and still adds nothing, because
    # the identity it tallies under is a *column name* already in the set. So the two
    # consecutive zeroes have opposite causes: one the instrument's reach, one the tree's
    # own arithmetic, and the pin being four numbers rather than one is what lets them be
    # told apart.
    # **#526 moves three by one and `accumulators` by nothing a THIRD time running**, and the
    # cause is the third of three: not the instrument's reach (#375), not an identity already
    # in the set from a column name (#494), but an identity already in the set from a
    # **colour**. `flatten_survey._histogram` writes `counts[key] = counts.get(key, 0) + 1`
    # over six-hex-digit pixel values, and `_accumulates` sees the expression and finds the
    # tally name taken. Three consecutive zeroes with three different causes is what the
    # four-number pin was built to be able to say.
    # **#546 moves two by one and the *file* count by nothing**, which no entry above has
    # done: `writer_survey.diff_by_case` is a second keyed read in a file already here, over
    # an asset already here. Every rise before it arrived in a new module, so the three
    # figures had always moved together and nothing had separated them; this one says what
    # the first and third count — **joins** — against what the second counts.
    # `accumulators` holds a fourth consecutive time, and this is the first of the four whose
    # cause is simply that the landing wrote no tally at all.
    # **#570 moves the trio by one and `accumulators` by nothing a FIFTH time running**, and
    # it is the shape `POPULATION`'s own entry for it predicted before it was written: a
    # reference growing a `--measure` flag, so `plot_survey.read_env` is a new group in a new
    # file over a new table. The `accumulators` zero has a fourth cause to add to the three
    # above — this tool's `compare` tallies into four plain `int`s (`compared`, `agree`,
    # `differ`, `gated`) and not into a dict at all, so there is no keyed counter to see.
    # 142 -> 143 with [#578](https://github.com/aseeber/PyFiji/issues/578), the
    # **sixth** reference to grow a `--measure` flag: `macro_survey.read_env` over
    # `macro-env.tsv`, keyed on `key`. See `join_keys.POPULATION` for the entry.
    # 143 -> 144 with [#637](https://github.com/aseeber/PyFiji/issues/637), a **seventh**
    # reference to grow a `--measure` flag: `avi_reader_survey.read_env` over
    # `avi-reader-env.tsv`, keyed on `key`. The trio moves together again — new group, new
    # file, new table — which is #570's shape exactly, and `accumulators` holds for a SIXTH
    # consecutive landing. **This is the first of the six to REPEAT a cause**: #570's fourth
    # cause was a `compare` that tallies into plain `int`s and not into a dict at all, and
    # `avi_reader_survey.compare:351-403` tallies into four of them — `disagreeing`,
    # `gated`, `declared` and `compared`. Five landings, four causes, and
    # the fifth to repeat one — which is the pin saying its explanations are a *set* and not
    # a sequence, and is the first evidence that the set is closed rather than still growing.
    #
    # A first draft of this comment claimed a fifth cause — *a dict keyed on something else,
    # a `collections.Counter` over verdicts* — and that tool has no `Counter` in it. An
    # explanation invented for a zero is the easiest kind of claim to get wrong, because the
    # number it explains is right either way.
    # **144 -> 145 with [#643](https://github.com/aseeber/PyFiji/issues/643), and the FILE
    # COUNT DOES NOT MOVE** — which has happened once before, at #546, and this is the first
    # time it has happened to a `read_env`. `avi_reader_survey.read_run_env` over
    # `avi-reader-run-env.tsv` is the twenty-ninth consecutive landing of that shape, but it
    # lands in `avi_reader_survey`, whose `read_env` arrived one entry above with #637. So
    # the run of landings in which `sites`, `groups` and `files` moved together was carried
    # by the third of the three, and only a landing that put a second `read_env` in an
    # existing survey could say so.
    # `accumulators` holds for a **seventh** consecutive landing, by #570's cause a second
    # time: `avi_reader_survey.compare_run` tallies into four plain `int`s — `disagreeing`,
    # `gated`, `skipped` and `compared` — the same shape as the `compare` beside it. The
    # entry above called the set of causes *closed rather than still growing* on the
    # strength of one repeat; this is the second repeat and no new cause, which is a
    # little more evidence for the same reading and still not a proof.
    assert len(found) == 145
    assert len({s.tool for s in found}) == 78
    assert len(jk.groups(found)) == 120
    assert len(jk.accumulators()) == 36
    # and the shape the tree does not hold today, read for anyway
    assert [s for s in found if s.shape == "dict()"] == []


def test_every_group_resolves_to_a_table_or_says_why_not():
    """The typed half is complete in both directions -- that is the whole of criterion one."""
    seen = jk.resolve()
    assert seen["unclassified"] == []
    assert seen["stale"] == []
    unmeasured = {(k.tool, k.func, k.kind) for k, _ in seen["matched"]
                  if k.kind not in jk._MEASURED}
    assert unmeasured == {
        ("check_sweep", "findings", "run"),
        ("menupopup", "drive_fiji_dropdowns", "line"),
        ("qt_origins", "predict", "live"),
        ("write_census", "control", "run"),
        ("write_census", "write_env", "run"),
    }
    # every one of the four carries its reason, because "no table" without a why is a guess
    assert all(k.note for k, _ in seen["matched"] if k.kind not in jk._MEASURED)


# --------------------------------------------------------------------------- the two collisions

def test_the_two_inert_collisions_were_inert_for_opposite_reasons():
    """`iface_of` is safe; `by_label` was unexercised. The count cannot tell them apart."""
    keys, agree = jk.agreement("leaves|ij1kind", ("label",), ("iface", "klass"))
    assert (keys, agree) == (10, 10)                   # all ten duplicates agree: correct
    keys, agree = jk.agreement("reference_leaves", ("label",), ("path",))
    assert (keys, agree) == (36, 0)                    # not one agrees: wrong, and unread
    # and both are 0-harm-today, which is exactly why the reason has to be recorded
    assert [c.agree for c in jk.COLLIDES] == [10]
    assert [r.agree for r in jk.NOT_A_KEY] == [0, 32]


def test_the_path_is_a_key_over_the_leaves_and_not_over_the_file():
    """29 of the 30 raw path collisions are separators; the thirtieth is `Plugins > Utilities`.

    Criterion five of the ticket, and the instance `CONTEXT.md`'s seventy-sixth caution is about.
    A future edit dropping the `leaves()` filter would silently collide thirty paths.
    """
    raw = jk.read_asset(jk.WAYFINDER / "command-inventory.tsv")
    counted: dict[str, int] = {}
    for row in raw:
        counted[row["path"]] = counted.get(row["path"], 0) + 1
    dupes = sorted(p for p, n in counted.items() if n > 1)
    assert len(dupes) == 30
    not_separators = [p for p in dupes if not p.rstrip().endswith("-")]
    assert not_separators == ["Plugins > Utilities"]
    assert [r["kind"] for r in raw if r["path"] == "Plugins > Utilities"] == ["submenu"] * 2
    # and over the leaves it is a key, which is why `backlog_rows` may join on it
    assert next(iter(jk.measure("leaves", ("path",)))).colliding == 0


def test_the_one_key_that_is_unique_only_at_its_own_line():
    """`menupopup.drive_fiji_dropdowns` keys `menu` before two `rows.extend(...)` calls.

    A fourth term the ticket's `(file, column, row filter)` triple cannot express, and the reason
    is measured rather than asserted: `menu` collides twice among the rows those two calls add,
    in the very table that round writes.
    """
    rows = jk.read_asset(jk.WAYFINDER / "menubar-fiji-dropdown-drive.tsv")
    as_launched = [r for r in rows if r["case"] == "as launched"]
    menus = [r["menu"] for r in as_launched]
    assert len(menus) == 8 and len(set(menus)) == 8           # where the comprehension runs
    # and where it would not: even cut as finely as the table can be cut -- one park, one case --
    # two keys still collide, so no filter over this table makes `menu` a key.
    finest = jk.measure("asset:menubar-fiji-dropdown-drive.tsv@park,case", ("menu",))
    assert sum(r.colliding for r in finest) == 2
    whole = jk.measure("asset:menubar-fiji-dropdown-drive.tsv", ("menu",))
    assert (whole[0].rows, whole[0].colliding) == (24, 8)
    keyed = next(k for k in jk.KEYED
                 if (k.tool, k.func) == ("menupopup", "drive_fiji_dropdowns"))
    assert keyed.kind == "line"


def test_grouping_is_the_third_term_and_it_is_load_bearing():
    """`menu` is a key within one park of the clicked-park table and not over the three."""
    spec = "asset:menubar-fiji-dropdown-clicked-park.tsv|message@park"
    per_park = jk.measure(spec, ("menu",))
    assert len(per_park) == 1 and per_park[0].colliding == 0
    whole = jk.measure("asset:menubar-fiji-dropdown-clicked-park.tsv|message", ("menu",))
    # all three figures, because `distinct` is the one a report prints and no clause reads --
    # so nothing but this line can tell it from a count of the rows.
    assert (whole[0].rows, whole[0].distinct, whole[0].colliding) == (24, 8, 8)
    assert (per_park[0].rows, per_park[0].distinct) == (24, 24)


# --------------------------------------------------------------------------- the re-key

def test_agreement_wants_every_column_the_caller_reads_and_not_any_of_them(monkeypatch):
    """Planted, because on this tree's data `all` and `any` give the same answer.

    `iface_of`'s ten duplicates agree on both columns and `reference_leaves`' read list is one
    column long, so nothing here could tell the two quantifiers apart -- which is exactly what
    #192's mutation pass reported. A row pair agreeing on one column and not the other is the
    discriminating case and it does not occur, so it is made.
    """
    rows = [{"label": "Sphere", "iface": "PlugIn", "klass": "ij.plugin.A"},
            {"label": "Sphere", "iface": "PlugIn", "klass": "ij.plugin.B"},
            {"label": "Crop", "iface": "PlugInFilter", "klass": "ij.plugin.C"}]
    monkeypatch.setattr(jk, "tables", lambda spec: [("planted", rows)])
    assert jk.agreement("planted", ("label",), ("iface",)) == (1, 1)
    assert jk.agreement("planted", ("label",), ("klass",)) == (1, 0)
    assert jk.agreement("planted", ("label",), ("iface", "klass")) == (1, 0)


def test_the_tsv_reading_never_lets_csv_interpret_a_quote(monkeypatch):
    """`QUOTE_NONE`, because this tree spells the same read two ways and that is the one they
    agree on.

    No key cell in any joined table carries a quote today, so the choice moves no measurement --
    which is why the mutation pass could flip it with the suite green. Planted rather than left:
    the day a label carries a quote, this tool has to see what the sites see.
    """
    text = 'label\tvalue\n"a\tb"\tx\n'
    assert [r["label"] for r in jk.parse_tsv(text)] == ['"a']
    import csv
    import io as _io
    lenient = list(csv.DictReader(_io.StringIO(text), delimiter="\t"))
    assert [r["label"] for r in lenient] == ["a\tb"]


def test_paths_by_label_answers_with_every_path_and_not_the_last_one():
    """#192's one re-key, planted both ways.

    It lives here rather than in `tests/test_menus.py` because the reason it is right is
    `join_keys`': a label at two paths is a true plural, and `{r["label"]: r for r in rows}`
    answered with whichever row loaded last.
    """
    rows = [{"label": "Sphere", "path": "File > Examples > Sphere"},
            {"label": "Sphere", "path": "Help > Examples > JavaScript > Sphere"},
            {"label": "Crop", "path": "Image > Crop"}]
    assert cs.paths_by_label(rows) == {
        "Sphere": ("File > Examples > Sphere", "Help > Examples > JavaScript > Sphere"),
        "Crop": ("Image > Crop",),
    }
    # the old shape's answer, for contrast: one path, and the wrong one for the other caller
    assert {r["label"]: r for r in rows}["Sphere"]["path"] \
        == "Help > Examples > JavaScript > Sphere"


def test_the_re_keyed_join_is_gone_from_the_population():
    """`pane_pyfiji` no longer builds a lossy label lookup, and the reading of it survives."""
    assert not [s for s in jk.sites()
                if (s.tool, s.func) == ("command_survey", "pane_pyfiji")]
    ruled = next(r for r in jk.NOT_A_KEY if r.spec == "reference_leaves")
    assert (ruled.keys, ruled.rows, ruled.agree) == (36, 83, 0)


# --------------------------------------------------------------------------- one per clause

def _site(tool="planted", func="f", cols=("label",), source="rows", where=""):
    return jk.Site(tool, func, cols, source, where, "comp", 1)


def test_the_population_pin_fires_in_both_directions(monkeypatch):
    """Both offsets computed from the DERIVATION rather than typed, and rather than from the pin.

    Typed, this test set the pin to two literals, 88 and 90, one either side. The day the live
    count reached one of them, half of it was setting the pin to the TRUE value and asserting a
    finding that cannot fire -- a test passing for the wrong reason, which is worse than one that
    fails. **#223 and #220 each hit that independently and each fixed it**, which is the evidence
    it was a real defect rather than a judgement call; this is the merge of the two fixes.

    The offsets come off `len(jk.sites())` and not off `jk.POPULATION["sites"]`. Reading the pin
    would make this test *"the pin plus or minus one differs from the pin"*, which holds even when
    the pin itself disagrees with the derivation -- the one state the clause exists to catch.
    Reading the derivation makes it *"a pin that disagrees with the count fires"*, which is the
    clause.
    """
    live = len(jk.sites())
    for planted in (live - 1, live + 1):
        monkeypatch.setitem(jk.POPULATION, "sites", planted)
        assert tags() == {"population"}, planted


def test_an_unresolved_join_fires_its_own_clause(derived_pins):
    found = [*jk.sites(), _site()]
    derived_pins(found)
    assert tags(found) == {"unclassified"}


def test_a_resolution_with_no_join_left_fires_its_own_clause(monkeypatch):
    spare = jk.Keyed("planted", "f", ("label",), "rows", "", "asset:command-effects.tsv")
    monkeypatch.setattr(jk, "KEYED", (*jk.KEYED, spare))
    assert tags() == {"stale"}


def test_the_copy_of_structural_is_held_to_command_surveys_own(monkeypatch):
    """A proxy is worth keeping only while it is checked -- `command_survey`'s own words."""
    monkeypatch.setattr(jk, "STRUCTURAL", ("submenu",))
    assert tags() == {"structural"}


def test_a_missing_command_survey_is_one_complaint_and_not_a_crash(monkeypatch):
    """The same clause's other arm: no import, so no figure below it is worth printing.

    A hard return rather than a partial verdict, because a run that reported 63 of 64 groups
    green while one raised would read as a pass with a footnote.
    """
    def gone():
        raise ImportError("planted")

    monkeypatch.setattr(jk, "_cs", gone)
    assert jk.findings() == [
        "structural: command_survey is not importable, so neither the `nonstructural` filter "
        "nor `leaves()` can be read: planted"]


def test_an_unexcused_collision_fires_its_own_clause(monkeypatch):
    monkeypatch.setattr(jk, "COLLIDES", ())
    assert tags() == {"collides"}


def test_the_collision_count_pin_fires_on_its_own(monkeypatch):
    monkeypatch.setitem(jk.POPULATION, "colliding", 0)
    assert tags() == {"colliding"}


def test_a_collision_that_stopped_colliding_is_a_finding(monkeypatch):
    """An exemption nothing revokes outlives its reason, so the pin fails downward too."""
    kept = jk.COLLIDES[0]
    monkeypatch.setattr(jk, "COLLIDES", (jk.Collision(
        kept.tool, kept.func, kept.cols, kept.reads, keys=9, rows=kept.rows,
        agree=kept.agree, why=kept.why),))
    assert tags() == {"excused-moved"}


def test_a_collision_whose_rows_stopped_agreeing_is_a_finding(monkeypatch):
    kept = jk.COLLIDES[0]
    monkeypatch.setattr(jk, "COLLIDES", (jk.Collision(
        kept.tool, kept.func, kept.cols, kept.reads, keys=kept.keys, rows=kept.rows,
        agree=9, why=kept.why),))
    assert tags() == {"disagrees"}


def test_an_exemption_whose_site_went_away_fires_its_own_clause(monkeypatch):
    bogus = jk.Collision("planted", "f", ("label",), ("path",), keys=1, rows=2, agree=0,
                         why="planted")
    monkeypatch.setattr(jk, "COLLIDES", (*jk.COLLIDES, bogus))
    assert tags() == {"unexcused"}


def test_a_ruled_out_key_that_became_a_key_fires_its_own_clause(monkeypatch):
    """The other direction of the hundred-and-forty-fifth caution: a ruling can expire too."""
    monkeypatch.setattr(jk, "NOT_A_KEY", (jk.NotAKey(
        "asset:command-effects.tsv", ("label",), ("klass",), keys=4, rows=8, agree=0,
        why="planted: the label IS a key in this file, so the ruling has expired."),))
    assert tags() == {"not-a-key"}


def test_a_ruled_out_keys_reading_moving_fires_its_own_clause(monkeypatch):
    ruled = jk.NOT_A_KEY[0]
    monkeypatch.setattr(jk, "NOT_A_KEY", (jk.NotAKey(
        ruled.spec, ruled.cols, ruled.reads, keys=1, rows=ruled.rows, agree=ruled.agree,
        why=ruled.why),))
    assert tags() == {"ruled-moved"}


def test_a_ruled_out_keys_agreement_moving_fires_its_own_clause(monkeypatch):
    ruled = jk.NOT_A_KEY[0]
    monkeypatch.setattr(jk, "NOT_A_KEY", (jk.NotAKey(
        ruled.spec, ruled.cols, ruled.reads, keys=ruled.keys, rows=ruled.rows, agree=5,
        why=ruled.why),))
    assert tags() == {"ruled-agrees"}


# ------------------------------------------------------------------- the read side (#227)

# Fed to `_scan_reads` as SOURCE TEXT, exactly as `PLANTED` is fed to `_scan`, and that is what
# keeps this module out of its own corpus. `join_keys` walks the AST, so a `.get(k, {})` spelled
# inside a string literal here is a `Constant` and not a call -- which is why
# `test_the_ruling_that_tests_do_not_join_the_population` can scan `tests/` including this file
# and still measure zero. The property is structural, not an exemption: widen the corpus to
# `tests/` tomorrow and these fixtures STILL cannot be their own hit.
PLANTED_READS = '''
def builds_and_reads(rows):
    by = {r["label"]: r for r in rows}
    raises = by["a"]
    branch = by.get("b")
    claim = by.get("c", {})
    return raises, branch, claim


def hands_it_on(rows):
    by = {r["label"]: r for r in rows}
    return takes_a_parameter(by, 1)


def takes_a_parameter(sizes, index):
    return sizes.get("d", (0, 0))


def hands_it_to_a_builtin(rows):
    by = {r["label"]: r for r in rows}
    return len(by)


def hands_it_past_the_named_parameters(rows):
    by = {r["label"]: r for r in rows}
    return takes_star_args(1, by)


def takes_star_args(first, *rest):
    return rest


def a_counters_reads_are_not_joins(rows):
    out = {}
    for r in rows:
        out[r["label"]] = out.get(r["label"], 0) + 1
    return out.get("e", 0)


def an_unrelated_dict(rows):
    other = dict(zip("ab", rows))
    return other.get("f", "not a join")
'''


def test_the_three_read_shapes_are_read_and_only_from_a_lossy_build():
    """A miss raises, branches or becomes a value -- and the two near-shapes are not read.

    The counter is excluded for the reason `_accumulates` exists (its reads are not joins), and
    `an_unrelated_dict` is not keyed on a column at all, so neither reaches the population.
    """
    read, escaped = jk._scan_reads(PLANTED_READS, "planted")
    assert [(r.func, r.kind, r.key, r.default, r.hop) for r in read] == [
        ("builds_and_reads", "index", "'a'", "", ""),
        ("builds_and_reads", "branch", "'b'", "", ""),
        ("builds_and_reads", "default", "'c'", "{}", ""),
        ("takes_a_parameter", "default", "'d'", "(0, 0)", "hands_it_on"),
    ]
    # the residue the one hop declines to follow, named rather than swallowed
    assert [(e[1], e[2]) for e in escaped] == [("len", "by")]


def test_an_argument_past_the_callees_named_parameters_binds_nothing():
    """`takes_star_args(1, by)` puts `by` in `*rest`, which this analysis does not follow.

    The `pos < len(names)` bound. Planted because the real tree holds no near miss for it -- the
    first mutation pass flipped it to `<=` and nothing could tell, which is
    `docs/agents/testing-instruments.md`'s *narrowing the corpus holds no near miss for*. With the
    `<=`, `names[pos]` is an IndexError on this fixture, so the bound is now load-bearing.
    """
    read, escaped = jk._scan_reads(PLANTED_READS, "planted")
    assert [r for r in read if r.func == "takes_star_args"] == []
    # and it is not silently dropped either: a call this module DOES define is not a residue
    assert "takes_star_args" not in {e[1] for e in escaped}


def test_the_one_hop_is_what_recovers_the_three_defaults_the_ticket_listed():
    """#227's own table and #227's own query disagreed, and the hop is the disagreement.

    Its method sentence puts a dict *"passed as a parameter"* outside its lower bound; its table
    then lists `menupopup`'s three `(0, 0)` sites, which are reached only that way. Without the
    hop the derived population is 10 defaults and the ticket's is 8, overlapping on four.
    """
    hopped = [r for r in jk.reads() if r.hop and r.kind == "default"]
    assert {(r.tool, r.func, r.hop) for r in hopped} == {
        ("menupopup", "_drive_third_branch", "drive_fiji_dropdowns"),
        ("menupopup", "_drive_clamps", "drive_fiji_dropdowns"),
        ("menupopup", "_drive_below_boundary", "drive_fiji_dropdowns"),
    }
    # and one hop is the tree's DEPTH, not a limit chosen to make a number work: every argument
    # the hop declines to follow goes to a builtin, so no second hop is being skipped.
    assert {e[1] for e in jk.escapes()} == {"len", "set", "sorted"}


def test_every_reads_build_resolves_to_a_keyed_group():
    """The joined side is inherited from #192's table, so it cannot drift from it.

    This is the whole argument for `MISSES` being a column on `KEYED` rather than a second table
    of pairs: if any read's build were unresolved, its ruling would have to name a table itself,
    and a second answer to the same question is what #165 was.
    """
    resolved = {k.group for k in jk.KEYED}
    assert [r for r in jk.reads() if r.build not in resolved] == []


def test_the_pair_is_derivable_for_only_two_of_the_defaults_which_is_the_ruling():
    """Six key on a literal, where a set difference degenerates to naming one row.

    Over the twelve #227 found -- so `REMOVED` is counted in, because the ruling was taken on
    the population as it stood and a fix must not be able to move the evidence for it.
    """
    kinds = collections.Counter(m.probe.partition(":")[0] for m in jk.MISSES + jk.REMOVED)
    assert kinds == {"row": 6, "": 4, "pair": 2}
    assert collections.Counter(m.kind for m in jk.MISSES + jk.REMOVED) == {
        "claim": 6, "fires": 5, "named": 1}
    # and the one `pair:` that stays measures the direction a lookup can miss
    named = next(m for m in jk.MISSES if m.kind == "named")
    assert (named.tool, named.func) == ("command_survey", "pane_tier")
    assert (named.misses, named.of) == (2, 424)


def test_a_literal_key_can_be_missing_and_the_row_filter_is_what_makes_it_missing():
    """The `1` arm of a `row:` probe, and the filter that produces it -- one row does both.

    Every `row:` probe in `MISSES` hits today, so the "this literal is absent" branch has no
    specimen in the tree and the first mutation pass survived `return 0, 1` outright. It also
    survived ignoring the site's own row filter, for the same reason: no membership question
    turned on it.

    `('<no command>', '1')` is the specimen for both at once. It is a row of
    `window-census.order.tsv` and it is a `CONTROL`, so the site's `driven` filter drops it: the
    key is **present in the file and absent from the join**, which is exactly the state a filter
    exists to create and exactly what `join_keys` measures uniqueness under (§3's third term).
    """
    keyed = next(k for k in jk.KEYED
                 if k.spec == "asset:window-census.order.tsv|driven")
    probe = jk.Miss("planted", "f", "d", "k", "{}", "claim",
                    "row:label=<no command>,pass=1", 1, 1, "planted")
    assert jk.miss_measure(probe, keyed) == (1, 1)

    unfiltered = jk.Keyed(keyed.tool, keyed.func, keyed.cols, keyed.source, keyed.where,
                          "asset:window-census.order.tsv")
    assert jk.miss_measure(probe, unfiltered) == (0, 1)

    # and the control: the row the ruling actually names is there under the filter
    live = next(m for m in jk.MISSES if m.name == "first")
    assert jk.miss_measure(live, keyed) == (0, 1)


def test_the_default_that_names_itself_is_silent_about_the_rate():
    """`(not in the inventory)` is honest per row and says nothing about how often it is taken.

    Both misses are the harness's own controls, which is why the pin is 2 and not 0: a pin of 0
    would be wrong, and a pin of "some" would be the silence this clause exists to end.
    """
    ij1 = [r for r in cs.leaves() if cs.kind_of(r) in cs.IJ1_KINDS]
    labels = {r["label"] for r in ij1}
    effects = jk.read_asset(jk.WAYFINDER / "command-effects.tsv")
    missing = sorted({r["label"] for r in effects if r["label"] not in labels})
    assert missing == ["<no command>", "<unrecognised command>"]


def test_the_ruling_that_tests_do_not_join_the_population():
    """Measured, not assumed: the dangerous shape has an EMPTY population in `tests/`.

    #227 asks whether `tests/` joins the corpus. It does not, and the first reason is the
    measurement rather than the convenience: `tests/` holds hundreds of these reads and every one
    of them is `d[k]`, whose miss is a KeyError -- which in a test is the assertion failing, i.e.
    working. Zero defaults, so there is nothing there for `MISSES` to rule.
    """
    read = []
    for path in sorted((jk.ROOT / "tests").glob("*.py")):
        read += jk._scan_reads(path.read_text(encoding="utf-8"), path.stem)[0]
    assert read, "the scan found nothing at all, so the zero below would be vacuous"
    assert [r for r in read if r.kind == "default"] == []
    assert sum(1 for r in read if r.kind == "index") > 200


def test_src_holds_no_lossy_build_at_all():
    """The other half of the corpus question, and it is emptier still."""
    read = []
    for path in sorted((jk.ROOT / "src" / "pyfiji" / "ij1").glob("*.py")):
        read += jk._scan_reads(path.read_text(encoding="utf-8"), path.stem)[0]
    assert read == []


# --------------------------------------------------------- one per clause, on the read side

@pytest.fixture()
def derived_read_pins(monkeypatch):
    """Pin `READS` at what an injected read list holds, so the count clause is quiet.

    Quiet, not silenced, for the reason `derived_pins` gives: a planted read moves four of the
    eight counts at once, and a five-tag verdict cannot say which clause caught the fault.
    `test_the_read_population_pin_fires_in_both_directions` holds it on its own.
    """
    def pin(read):
        monkeypatch.setitem(jk.READS, "reads", len(read))
        for kind, name in (("index", "index"), ("branch", "branch"), ("default", "default")):
            monkeypatch.setitem(jk.READS, name, sum(1 for r in read if r.kind == kind))
        monkeypatch.setitem(jk.READS, "defaults", len(jk.defaults(read)))
        monkeypatch.setitem(jk.READS, "files", len({r.tool for r in read}))
        monkeypatch.setitem(jk.READS, "hops", sum(1 for r in read if r.hop))
    return pin


def _read(kind="default", tool="planted", func="f", name="by", key="'k'", default="{}"):
    build = (tool, func, ("label",), "rows", "")
    return jk.Read(tool, func, name, key, default, kind, 1, build, "")


def _like(miss, **fields):
    """A copy of a `Miss` with one field moved -- the shape the COLLIDES tests use."""
    got = {s: getattr(miss, s) for s in jk.Miss.__slots__}
    got.update(fields)
    # Pass in `Miss.__init__` positional order (not `__slots__`, which Ruff sorts).
    return jk.Miss(
        got["tool"],
        got["func"],
        got["name"],
        got["key"],
        got["default"],
        got["kind"],
        got["probe"],
        got["misses"],
        got["of"],
        got["why"],
    )


def test_the_read_population_pin_fires_in_both_directions(monkeypatch):
    """Offsets off the DERIVATION, never off the pin -- #223 and #220's fix, applied here."""
    live = len(jk.reads())
    for planted in (live - 1, live + 1):
        monkeypatch.setitem(jk.READS, "reads", planted)
        assert tags() == {"read-population"}, planted


def test_a_default_nobody_ruled_fires_its_own_clause(derived_read_pins):
    read = [*jk.reads(), _read()]
    derived_read_pins(read)
    assert {f.split(":", 1)[0] for f in jk.findings(read=read)} == {"unnamed-default"}


def test_a_ruling_with_no_default_left_fires_its_own_clause(monkeypatch):
    spare = jk.Miss("planted", "f", "by", "'k'", "{}", "claim", "", None, None, "planted")
    monkeypatch.setattr(jk, "MISSES", (*jk.MISSES, spare))
    assert tags() == {"stale-default"}


def test_a_verdict_outside_the_closed_vocabulary_fires_its_own_clause(monkeypatch):
    """`empty_cells.SUBS`' move: a closed list is what stops a verdict becoming free text."""
    monkeypatch.setattr(jk, "MISSES",
                        (_like(jk.MISSES[0], kind="harmless"), *jk.MISSES[1:]))
    assert tags() == {"miss-kind"}


def test_a_ruling_that_pins_nothing_and_a_ruling_that_pins_too_much_both_fire(monkeypatch):
    """Both arms of the shape clause: a probe owes two figures and an empty probe owes none."""
    probed = next(m for m in jk.MISSES if m.probe)
    rest = tuple(m for m in jk.MISSES if m is not probed)
    monkeypatch.setattr(jk, "MISSES", (*rest, _like(probed, probe="")))
    assert tags() == {"miss-shape"}

    bare = next(m for m in jk.MISSES if not m.probe)
    rest = tuple(m for m in jk.MISSES if m is not bare)
    monkeypatch.setattr(jk, "MISSES", (*rest, _like(bare, misses=0, of=1)))
    assert tags() == {"miss-shape"}


def test_a_ruling_with_no_reason_is_a_label_and_fires(monkeypatch):
    rest = jk.MISSES[1:]
    monkeypatch.setattr(jk, "MISSES", (*rest, _like(jk.MISSES[0], why="")))
    assert tags() == {"miss-shape"}


def test_a_measured_miss_moving_fires_its_own_clause(monkeypatch):
    """The half a count cannot hold: `pane_tier` misses 2 of 424 and both are its own controls.

    Moved downward on purpose. A pin that only failed upward would call a join that started
    finding EVERYTHING green, and #192's whole finding is that a reading which stops being true
    is a finding in either direction.
    """
    named = next(m for m in jk.MISSES if m.kind == "named")
    rest = tuple(m for m in jk.MISSES if m is not named)
    monkeypatch.setattr(jk, "MISSES", (*rest, _like(named, misses=1)))
    assert tags() == {"miss-moved"}


def test_a_removed_default_coming_back_fires_its_own_clause(monkeypatch):
    """`NOT_A_KEY`'s shape one column over: fixing a site must not delete the reading.

    Planted by pointing `REMOVED` at a default that IS in the tree, which is exactly the state
    the clause is for -- somebody re-wrote a default #227 measured and took out.
    """
    live = jk.MISSES[0]
    monkeypatch.setattr(jk, "REMOVED", (_like(live, probe="", misses=None, of=None),))
    assert tags() == {"revived"}


def test_the_removed_defaults_pair_is_still_measured_after_the_fix(monkeypatch):
    """The measurement outlives the site, so re-writing it does not mean re-taking the reading."""
    gone = jk.REMOVED[0]
    assert (gone.tool, gone.func, gone.kind) == ("zproject_survey", "check", "claim")
    assert (gone.misses, gone.of) == (0, 17)
    monkeypatch.setattr(jk, "REMOVED", (_like(gone, misses=3),))
    assert tags() == {"miss-moved"}


def test_the_tree_is_green(capsys):
    assert jk.findings() == []
    assert jk.check() == 0
    out = capsys.readouterr().out
    assert "145 sites in 78 file(s), 120 groups" in out
    # the read side, and the three shapes with the count that makes each one interesting
    assert "11 default(s) ruled: 5 claim, 5 fires, 1 named" in out
    # **133 as of [#305](https://github.com/aseeber/PyFiji/issues/305)**, and it is the first
    # time this line has moved while the one above it has not: all three new reads are
    # `mechanism_reach.findings` spelling `by_reading.get('guarded'/'partial', {})` again at two
    # more clauses, so the site count rises and the *ruling* count holds. That gap is what
    # `READS['default']` and `READS['defaults']` are two numbers for.
    # Batch AO (`batch/desktop-dx-tier2`, Wave 110): splitting `native_filedialog.check` into
    # `findings` moved 2 summary-print `env.get(...)` reads into `check()`'s formatter (`133 -> 131`).
    assert "131 read(s) in 22 tool(s); 3 reached one hop" in out
    assert "2 of 424" in out                              # the rate the named default hid
    assert "REMOVED, and pinned so the reading outlives the fix" in out
    assert "<-- collides" in out                       # the one that stays, printed as such
    # every counter named, including the two in tools that hold no lossy build -- the whole-tree
    # report read "3 counter(s)" until this line, because it was narrowing by the tools present
    assert "36 counter(s) excluded" in out
    for site in jk.accumulators():
        assert f"{site.tool}.{site.func}:{site.line:d}" in out
    # and the four that resolve to no committed table, each with its reason printed
    for kind in ("line:", "live:", "run:"):
        assert kind in out


def test_scan_cache_returns_fresh_lists_and_tracks_nested_def_owner():
    src = (
        "def outer(rows):\n"
        "    def inner():\n"
        "        return {r['k']: r for r in rows}\n"
        "    counts = {}\n"
        "    for r in rows:\n"
        "        counts[r['k']] = counts.get(r['k'], 0) + 1\n"
        "    return inner(), counts\n"
    )
    lossy1, accum1 = jk._scan(src, "demo")
    assert [(s.func, s.cols) for s in lossy1] == [("inner", ("k",))]
    assert [(s.func, s.cols) for s in accum1] == [("outer", ("k",))]
    lossy1.clear()
    accum1.clear()
    lossy2, accum2 = jk._scan(src, "demo")
    assert len(lossy2) == 1 and len(accum2) == 1


# ------------------------------------------------------------------ the read prefilter

_READS_SRC = """
def plain(x):
    return x


def build(rows):
    by = {r["k"]: r for r in rows}
    return by["a"], by.get("b", 0)
"""


def test_scan_reads_prefilter_matches_the_full_walk_with_and_without_lossy_builds():
    assert jk._scan_reads("def f(x):\n    return x\n", "t") == ([], [])
    assert jk._scan_reads("def f(rows):\n    return [r for r in rows]\n", "t") == ([], [])
    reads, escaped = jk._scan_reads(_READS_SRC, "t")
    assert [(r.func, r.name, r.kind) for r in reads] == [("build", "by", "index"),
                                                           ("build", "by", "default")]
    assert escaped == []


def test_scan_reads_sees_a_lossy_build_inside_an_async_def():
    src = _READS_SRC.replace("def build", "async def build")
    reads, _ = jk._scan_reads(src, "t")
    assert [(r.func, r.kind) for r in reads] == [("build", "index"), ("build", "default")]
    lossy, _ = jk._scan(src, "t")
    assert [s.func for s in lossy] == ["build"]


def test_no_parsed_tree_outlives_a_call(monkeypatch):
    """`_parse` once sat behind an `lru_cache`, which held up to 512 `ast.Module`s -- millions of
    GC-tracked nodes -- for the life of the process, and every later `gc.collect()` (pytest's Qt
    module teardown, 200 ms each) paid for them. Both callers cache `__slots__` results instead."""
    assert not hasattr(jk._parse, "cache_info")
    jk._scan_cached.cache_clear()
    jk._scan_reads_of.cache_clear()
    # the module's own fixture memoises the `tools/` walk and `_read_scan` memoises its stamp,
    # so go round both to scan for real
    monkeypatch.setattr(jk._read_scan, "stamp", None)
    gc.collect()
    before_ids = {id(o) for o in gc.get_objects() if isinstance(o, ast.Module)}
    jk.findings(jk.sites.__wrapped__(), jk.reads())
    jk.accumulators.__wrapped__()
    gc.collect()
    leaked = [o for o in gc.get_objects() if isinstance(o, ast.Module) and id(o) not in before_ids]
    assert leaked == []
    for fn in (jk._scan_cached, jk._scan_reads_of):
        assert fn.cache_info().currsize > 0
