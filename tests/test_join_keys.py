"""Which joins key on a column that is actually a key, and why the count cannot say (#192).

[#192](https://github.com/aseeber/PyFiji/issues/192) asked for the join-key check to be a standing
`--check` clause rather than one reading, and `tools/join_keys.py` is that. Three things this module
holds, because each of them is a place a green run could be lying:

THE POPULATION IS DERIVED, SO THE TESTS ASSERT THE DERIVATION AND NOT THE COUNT
==============================================================================
The ticket costed the population as *"23 sites across 15 tools"*, greppable. Walked as an AST it is
**91 sites in 30 files**, 66 groups, because a grep cannot see a comprehension whose `{` and whose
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

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                       # noqa: E402
import join_keys as jk                                            # noqa: E402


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
    """#192 said 23 sites across 15 tools. Derived, it is 91 across 30, in 66 groups.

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
    """
    found = jk.sites()
    assert len(found) == 91
    assert len({s.tool for s in found}) == 30
    assert len(jk.groups(found)) == 66
    assert len(jk.accumulators()) == 5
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
    assert [r for r in jk.measure("leaves", ("path",))][0].colliding == 0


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
    found = jk.sites() + [_site()]
    derived_pins(found)
    assert tags(found) == {"unclassified"}


def test_a_resolution_with_no_join_left_fires_its_own_clause(monkeypatch):
    spare = jk.Keyed("planted", "f", ("label",), "rows", "", "asset:command-effects.tsv")
    monkeypatch.setattr(jk, "KEYED", jk.KEYED + (spare,))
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
    monkeypatch.setattr(jk, "COLLIDES", jk.COLLIDES + (bogus,))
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


def test_the_tree_is_green(capsys):
    assert jk.findings() == []
    assert jk.check() == 0
    out = capsys.readouterr().out
    assert "91 sites in 30 file(s), 66 groups" in out
    assert "<-- collides" in out                       # the one that stays, printed as such
    # every counter named, including the two in tools that hold no lossy build -- the whole-tree
    # report read "3 counter(s)" until this line, because it was narrowing by the tools present
    assert "5 counter(s) excluded" in out
    for site in jk.accumulators():
        assert "%s.%s:%d" % (site.tool, site.func, site.line) in out
    # and the four that resolve to no committed table, each with its reason printed
    for kind in ("line:", "live:", "run:"):
        assert kind in out
