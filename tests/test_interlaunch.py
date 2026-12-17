"""What one launch hands the next, held to being a derivation rather than a list.

[#186](https://github.com/aseeber/PyFiji/issues/186) asked which channels outlive a JVM and what
the precondition owes each. `tools/interlaunch.py` answers it in two halves that disagree, and
this module holds both:

THE FLOOR IS THE REFERENCE ITSELF
=================================
The two committed halves carry each launch's whole precondition at row 1, so the diff between
them *is* the enumeration -- 45 witnessed fields, 13 differing, 12 of the 13 the specimen and the
thirteenth the OS clipboard. Five of the twelve are **predicted** from the env table's specimen
line rather than asserted, and `img.h` is the control that keeps the prediction honest: it is
predicted the same way, the specimens agree on it, and so it must be absent from the diff.

THE CEILING IS THE MACHINE
==========================
A control-row diff can only find a channel the witness records absolutely, and two do not
(`prefs` is a delta, `props` a count). So the six channels are enumerated against four conjuncts
-- survives, named, written, differed -- and exactly one satisfies all four. Every one of the
other five names the conjunct it fails, which is what stops the table being a list of reassurances.

WHY SOME TESTS ALSO HOLD THE ASSET
==================================
`docs/wayfinder/interlaunch.tsv` is the derivation, so a planted fault in any derivation moves the
table too and the `asset` clause fires alongside the clause under test. Where that would blur the
verdict these tests point `committed()` at `table()`, which keeps the asset clause quiet **without
silencing it** -- `test_the_asset_is_the_derivation` holds it on its own.
"""
from __future__ import annotations

import copy
import functools
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import interlaunch as il
import run_order_tiers

REPO = pathlib.Path(__file__).resolve().parent.parent

#: The five pure Java-tree scans, and nothing else. `findings()`, `table()` and the rest are
#: deliberately not here: tests plant faults in what *they* read, so they must run every time.
_SCANS = ("prefs_writers", "props_sites", "props_escapes", "props_loaders", "init_guards")

#: Every global any of the five scans reads, captured once. Strong references live in this tuple
#: for the whole session, so a temporarily patched object can never be collected and have its
#: identity reused. A scan is served from the memo only while *each* of these still `is` its
#: original; a test that patches any of them (or the scan itself) bypasses the memo entirely.
_SCAN_INPUTS = ("TREE", "PROPS_HOME", "_PROPS_WRITE", "_PROPS_QUALIFIED", "_PROPS_IMPORT",
                "INIT_GUARD", "_tree_lines", "re")
_ORIGINAL_INPUTS = tuple(getattr(il, name) for name in _SCAN_INPUTS)
_ORIGINAL_SCANS = {name: getattr(il, name) for name in _SCANS}


def _memoised(name: str, scan):
    cache: list = []

    @functools.wraps(scan)
    def wrapper(*args, **kwargs):
        pristine = all(getattr(il, n) is o
                       for n, o in zip(_SCAN_INPUTS, _ORIGINAL_INPUTS, strict=True))
        if args or kwargs or not pristine:
            return scan(*args, **kwargs)
        if not cache:
            cache.append(scan())
        return copy.deepcopy(cache[0])

    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _memoised_tree_scans():
    """Scan the pinned ij1 tree once per module rather than once per fault-planting test."""
    with pytest.MonkeyPatch.context() as mp:
        for name, scan in _ORIGINAL_SCANS.items():
            mp.setattr(il, name, _memoised(name, scan))
        yield

#: The floor, spelled here as well as in the module: a ratchet the suite cannot see is a ratchet
#: the suite does not hold, and these are the figures the resolution and `measuring.md` quote.
WITNESSED = 45
DIFFER = 13
SPECIMEN = 12
CHANNEL = 1


def tags() -> set[str]:
    """The tag of every clause that fired, so a test names the clause and not the exit code."""
    return {f.split(":", 1)[0] for f in il.findings()}


@pytest.fixture
def asset_follows(monkeypatch):
    """Hold the committed asset to whatever the derivation now says.

    A planted fault in a derivation changes the table, and the `asset` clause is right to fire on
    that -- but it would then appear in every tag set and hide the clause under test. This makes
    the asset agree by construction for the duration of one test.
    """
    monkeypatch.setattr(il, "committed", il.table)


# ---------------------------------------------------------------- the floor
def test_the_two_preconditions_differ_only_in_the_specimen_and_one_channel():
    """The enumeration, off the committed halves, with no launch and no reading."""
    pre = il.precondition("a")
    assert len(pre) == WITNESSED
    assert len(il.precondition("b")) == WITNESSED
    diff = il.control_diff()
    assert len(diff) == DIFFER
    kinds = [il.RULING[k][0] for k in diff]
    assert sum(1 for k in kinds if k == "a channel") == CHANNEL
    assert sum(1 for k in kinds if k != "a channel") == SPECIMEN
    assert diff["sysclip"] == ("text:404dd7b1", "image:16x16:3cbc0a77")


def test_every_prediction_the_specimen_line_makes_lands():
    """Eight fields per half, five of them in the diff, and `img.h` the control outside it."""
    for name in ("a", "b"):
        got = il.predicted(name)
        assert len(got) == 8
        for key, (want, actual, holds) in got.items():
            assert holds, (name, key, want, actual)
    assert "img.h" not in il.control_diff()
    assert il.predictions("a")["img.dmax"] == "255"
    assert il.predictions("b")["img.dmax"] == "65535"


def test_the_two_partial_predictions_discriminate_and_are_not_prefix_theatre(monkeypatch):
    """`clip` and `files` are checked against *part* of the specimen line, so each needs a negative
    control: a mutation pass loosened both to a test that any 16x16 crop and any `s.tif` satisfy,
    and 26 green tests did not notice."""
    real = il.specimen

    def wrong(field, value):
        def patched(name, base=None):
            got = dict(real(name, base))
            got[field] = value
            return got
        return patched

    monkeypatch.setattr(il, "specimen", wrong("bd", 24))
    assert il.predicted("a")["clip"][2] is False

    monkeypatch.setattr(il, "specimen", wrong("digest", "deadbeef"))
    assert il.predicted("a")["files"][2] is False


def test_the_precondition_is_the_row_that_ran_no_command(monkeypatch):
    """The control row is found by label, because the row after it is also called a control and its
    snapshot is taken *after* a command threw. Moving an index by one was a silent mutant."""
    assert il.control_row("a")["label"] == il.CONTROL_LABEL
    assert il.control_row("a")["outcome"] == "CONTROL"
    monkeypatch.setattr(il, "CONTROL_LABEL", "<unrecognised command>")
    with pytest.raises(ValueError):
        il.precondition("a")


def test_a_field_entering_the_diff_is_a_channel_until_something_rules_it(monkeypatch,
                                                                        asset_follows):
    """Tag `unruled`: the diff is the population, so an unexplained field is the finding."""
    monkeypatch.setattr(il, "RULING", {k: v for k, v in il.RULING.items() if k != "img.w"})
    assert tags() == {"unruled"}


def test_a_ruling_whose_field_stopped_differing_is_a_claim_about_nothing(monkeypatch,
                                                                        asset_follows):
    """Tag `spare`: the specimens could come to agree on a field, and the ruling must not survive
    that quietly -- it is how a table keeps explaining a difference that has gone."""
    monkeypatch.setattr(il, "RULING", dict(il.RULING, **{"img.h": ("the specimen", "planted")}))
    assert tags() == {"spare"}


def test_the_channel_ruling_and_the_hazard_keys_cannot_drift_apart(monkeypatch, asset_follows):
    """Tag `keys`: `RULING` says which field is a channel and `HAZARD_KEYS` pins it; two spellings
    of one fact drift, so the module holds them equal."""
    monkeypatch.setattr(il, "RULING",
                        dict(il.RULING, sysclip=("the specimen, predicted", "planted")))
    assert tags() == {"keys"}


def test_a_specimen_field_that_stops_being_a_reading_of_the_specimen_is_a_finding(monkeypatch,
                                                                                 asset_follows):
    """Tag `predicted`: the five predicted fields are the reason the other seven can be cited
    rather than measured, so an equality that fails takes the whole ruling with it."""
    real = il.specimen

    def wrong(name, base=None):
        got = dict(real(name, base))
        got["bd"] = 32
        return got

    monkeypatch.setattr(il, "specimen", wrong)
    fired = tags()
    assert fired == {"predicted"}


def test_the_control_field_must_stay_outside_the_diff(monkeypatch, asset_follows):
    """Tag `control`: `img.h` is predicted and the specimens agree on it. If it ever differs, the
    prediction has stopped discriminating and every 'predicted' verdict needs re-reading.

    The plant rules `img.h` as well as making it differ, on purpose: an unruled field is already
    caught by `unruled`, and this clause has to fire on the case that gets past it -- a difference
    somebody has written an explanation for.
    """
    ruled = dict(il.RULING, **{"img.h": ("the specimen", "planted")})
    monkeypatch.setattr(il, "RULING", ruled)
    monkeypatch.setattr(il, "control_diff", lambda base=None: {k: ("x", "y") for k in ruled})
    assert tags() == {"control"}


# ---------------------------------------------------------------- the ceiling
def test_six_channels_and_exactly_one_satisfies_all_four_conjuncts():
    """The verdict is derived from the conjuncts, so a channel cannot be talked out of being a
    hazard -- and the five that are not each name the conjunct they fail."""
    rows = il.channels()
    assert [r["channel"] for r in rows] == ["clipboard", "samples", "temp", "stub", "prefs",
                                            "rundir"]
    assert il.hazards() == list(il.HAZARDS) == ["clipboard"]
    for row in rows:
        if row["verdict"] == "HAZARD":
            continue
        failed = [c for c in il.CONJUNCTS if row[c] != "yes"]
        assert failed, row["channel"]
        for c in failed:
            assert c in row["verdict"]


def test_the_temp_files_fail_two_conjuncts_independently():
    """A survivor nobody can name is a disk leak and not a channel. Both legs are measured, so
    losing one of them does not silently promote the row."""
    row = next(r for r in il.channels() if r["channel"] == "temp")
    assert row["survives"] == "no" and row["named"] == "no"
    assert il.probe()["temp_present"] == []
    assert len(il.temp_names()) == 8


def test_the_hazard_population_is_pinned(monkeypatch, asset_follows):
    """Tag `hazards`: a sixth channel passing all four conjuncts must be a finding, not a longer
    table."""
    monkeypatch.setattr(il, "HAZARDS", ())
    assert tags() == {"hazards"}


def test_the_conjunct_vocabulary_is_closed(monkeypatch, asset_follows):
    """Tag `conjunct`: a conjunct answered with anything but yes/no/n-a would make the derived
    verdict a guess."""
    real = il.channels

    def loosened():
        rows = real()
        rows[1]["differed"] = "probably"
        return rows

    monkeypatch.setattr(il, "channels", loosened)
    assert tags() == {"conjunct"}


def test_the_authored_uncontrolled_set_is_now_derived(monkeypatch, asset_follows):
    """Tag `uncontrolled`: `run_order_tiers.UNCONTROLLED` was a population of one, authored. This
    module derives the same one, and neither may move without the other."""
    assert set(run_order_tiers.UNCONTROLLED) == set(il.HAZARD_KEYS) == {"sysclip"}
    monkeypatch.setattr(run_order_tiers, "UNCONTROLLED", frozenset({"prefs"}))
    assert tags() == {"uncontrolled"}


# ---------------------------------------------------------------- the sample cache
def test_the_sample_cache_is_at_a_fixed_point_before_the_walk():
    """Why the channel is symmetric: not luck, a fixed point. The `before` snapshot is taken
    before any row runs, and it already equals the one taken at the end."""
    terminal, how = il.cache_is_terminal()
    assert terminal, how
    assert "36" in how and "66067704" in how


def test_the_fixed_point_is_compared_on_the_digests_and_not_only_the_totals(monkeypatch):
    """The negative control the mutation pass asked for: dropping the per-file digest column left
    36 files and 66,067,704 bytes agreeing, which is exactly the comparison that would miss a file
    rewritten with different content at the same length."""
    real = il.samples_snapshots

    def content_moved():
        rows = [dict(r) for r in real()]
        rows[1]["cache"] = rows[1]["cache"].replace("507d168e", "00000000")
        return rows

    monkeypatch.setattr(il, "samples_snapshots", content_moved)
    terminal, how = il.cache_is_terminal()
    assert not terminal, how
    assert "after" in how


def test_a_cache_that_stops_being_terminal_becomes_a_hazard(monkeypatch, asset_follows):
    """Tag `terminal`, and the cascade is the point: `Cache Sample Images `'s empty observable and
    its `invariant` tier are readings of a warm cache, so a cold one moves both."""
    real = il.samples_snapshots

    def moved():
        rows = [dict(r) for r in real()]
        rows[1]["bytes"] = "0"
        return rows

    monkeypatch.setattr(il, "samples_snapshots", moved)
    assert tags() == {"terminal", "hazards"}


def test_the_live_install_still_holds_what_the_census_recorded(monkeypatch, asset_follows):
    """Tag `samples`: the survival half is a measurement on this machine, so it is pinned."""
    if not il.SAMPLES_DIR.is_dir():
        pytest.skip("no install; the clause is a NOTE here and says so")
    monkeypatch.setattr(il, "PROBED", dict(il.PROBED, samples_files=35))
    assert tags() == {"samples"}


def test_a_surviving_temp_file_is_a_finding(monkeypatch, asset_follows, tmp_path):
    """Tag `temp`: if one of the recorded names is ever on disk after the JVM died, the first
    conjunct is wrong and only `named` is still keeping the row out."""
    (tmp_path / il.temp_names()[0]).write_text("planted", encoding="utf-8")
    monkeypatch.setattr(il, "TEMP", tmp_path)
    assert tags() == {"temp"}


# ---------------------------------------------------------------- the preferences channel
def test_the_only_writers_of_the_preferences_file_are_derived_from_the_tree():
    """Three call sites over 438 files, and the map from each to its row is the authored half."""
    if not il.TREE.exists():
        pytest.skip("no ij1 source tree; the clause is a NOTE here and says so")
    writers = il.prefs_writers()
    assert set(writers) == set(il.PREFS_WRITERS)
    assert writers["ij/ImageJ.java"] == [864]
    assert writers["ij/plugin/ImageJ_Updater.java"] == [78]
    assert writers["ij/plugin/Options.java"] == [260]


def test_a_third_call_site_would_open_the_channel(monkeypatch, asset_follows):
    """Tag `writers`: the ruling is *closed at the writer*, so the writer set is a ratchet."""
    if not il.TREE.exists():
        pytest.skip("no ij1 source tree")
    monkeypatch.setattr(il, "PREFS_WRITERS", dict(il.PREFS_WRITERS, **{"ij/Nowhere.java": "Quit"}))
    assert tags() == {"writers"}


def test_un_excluding_a_prefs_writing_row_voids_the_ruling(monkeypatch, asset_follows):
    """Tag `not-excluded`: the guarantee rests on `excluded()`, so this module asserts it rather
    than citing it -- un-excluding `Update ImageJ...` opens the channel in the same commit."""
    if not il.TREE.exists():
        pytest.skip("no ij1 source tree")
    monkeypatch.setattr(il, "excluded_rows", lambda base=None: set())
    assert tags() == {"not-excluded"}


def test_the_three_prefs_writing_rows_are_not_run_in_both_halves():
    excluded = il.excluded_rows()
    assert set(il.PREFS_WRITERS.values()) <= excluded
    assert "Print..." in excluded and len(excluded) == 4


def harness_holding(*keep: str) -> str:
    """A stand-in `command_effects.js` carrying every pinned string but the ones left out.

    Three clauses read the harness by substring, so a stand-in written for one of them fires the
    other two as well and the plant stops being surgical. Built from the module's own pins rather
    than spelled, so a fourth pin joins every plant by existing.
    """
    return "\n".join(sorted(set(keep)))


HARNESS_PINS = ("BASELINE_WITNESS", "SKIP_LINE", "PROPS_WITNESS")


def harness_without(name: str) -> str:
    return harness_holding(*(getattr(il, p) for p in HARNESS_PINS if p != name))


def test_the_baseline_witness_must_stay_in_the_harness(monkeypatch, tmp_path, asset_follows):
    """Tag `baseline`: #186's one harness change is the digest beside the key count. Without it
    the env table is back to a count, which two different files of the same size satisfy."""
    stand_in = tmp_path / "command_effects.js"
    stand_in.write_text(harness_without("BASELINE_WITNESS"), encoding="utf-8")
    monkeypatch.setattr(il, "HARNESS", stand_in)
    assert tags() == {"baseline"}


def test_the_specimen_reuse_must_stay_recorded(monkeypatch, tmp_path, asset_follows):
    """Tag `skip`: launch b reused launch a's specimen files, and what makes that safe is that the
    skip digests what it found. Rebuilding blindly, or skipping without digesting, is the fault."""
    stand_in = tmp_path / "command_effects.js"
    stand_in.write_text(harness_without("SKIP_LINE"), encoding="utf-8")
    monkeypatch.setattr(il, "HARNESS", stand_in)
    assert tags() == {"skip"}


def test_the_two_halves_agree_on_the_specimens_they_shared():
    """The run directory carried the variable under test from one launch to the other, and the
    only thing that makes that harmless is the value being recorded in both env tables."""
    agree, how = il.specimens_agree()
    assert agree, how
    assert "249b9eb4" in how and "2a05a415" in how
    assert il.env("a")["PYFIJI_RUN_DIR as received"] == il.env("b")["PYFIJI_RUN_DIR as received"]


# ---------------------------------------------------------------- ij.Prefs.props (#219)
def needs_tree():
    if not il.TREE.exists():
        pytest.skip("no ij1 source tree; the clause is a NOTE here and says so")


def test_no_row_can_move_the_props_table_and_every_link_is_derived():
    """#219's whole answer in one place: the field, its writes, their callers, and the rows.

    Spelled here as well as in the module because the resolution, `CONTEXT.md`'s caution and
    `command_effects.js`' comment all quote these figures, and a number three documents carry
    wants something that fails when it moves.
    """
    needs_tree()
    sites = il.props_sites()
    assert len(sites) == 52
    assert sum(1 for s in sites if s["scope"] == "ij.Prefs.props") == 3
    assert il.props_writes() == {"ij/Prefs.java": [208, 324, 352]}
    assert il.props_escapes() == {"qualified": [], "static-import": []}
    assert il.props_loaders() == ["ij/IJ.java:424", "ij/ImageJ.java:160", "ij/ImageJ.java:766"]
    assert [ok for _, ok in il.init_guards()] == [True] * 4
    assert il.props_rows() == []
    assert il.props_cells() == {"a": ["378"], "b": ["378"]}


def test_the_scope_column_is_javas_rule_and_not_the_files_name():
    """A simple `props` outside `ij/Prefs.java` cannot be the field, and `ij/ImageJ.java` is the
    case that makes the rule worth stating: six bare `props.put` lines *inside package ij*, all of
    them `System.getProperties()`. Reading them as ours is the defect this column exists against.
    """
    needs_tree()
    sites = [s for s in il.props_sites() if s["scope"] == "foreign"]
    foreign = {str(s["file"]) for s in sites}
    assert "ij/ImageJ.java" in foreign and il.PROPS_HOME not in foreign
    assert len(sites) == 49 and len(foreign) == 14 and foreign == set(il.PROPS_RULINGS)
    assert sum(1 for s in sites if s["file"] == "ij/ImageJ.java") == 6


def test_the_ten_clauses_are_what_three_documents_say_they_are():
    """The `props-*` count is written in the module's docstring, in `CONTEXT.md`'s caution and in
    `measuring.md`, so it is derived here rather than trusted in three places at once.

    `CLAIMS`' rule the other way round: a figure quoted in prose either has something that fails
    when it moves, or it is a hand count and goes stale. This is the something.
    """
    source = (REPO / "tools" / "interlaunch.py").read_text(encoding="utf-8")
    assert source.count('bad.append(f"props-') == 10
    phrase = "ten `props-*` clauses"
    for doc in ("tools/interlaunch.py", "CONTEXT.md", "docs/agents/measuring.md"):
        assert phrase in (REPO / doc).read_text(encoding="utf-8"), doc


def test_a_qualified_reference_or_a_static_import_defeats_the_scoping_proof(monkeypatch):
    """Tag `props-escape`: `scope` is a proof only while both escapes are empty, so the scan for
    them is planted at the pattern rather than at its result -- a stubbed `props_escapes` would
    check the clause and not the derivation under it."""
    needs_tree()
    monkeypatch.setattr(il, "_PROPS_QUALIFIED", il.re.compile(r"\bProperties\b"))
    assert tags() == {"props-escape"}


def planted_tree(root: pathlib.Path) -> pathlib.Path:
    """A three-file tree spelling every near-miss the four scans have to refuse.

    Each line is one mutation survivor from `build/mutate219.py` made fireable: the real 1.54p
    tree happens to contain none of them, so without this the narrowings below are all
    individually deletable with the suite green -- which is the exact shape
    `testing-instruments.md` says a `--check` cannot see.
    """
    tree = root / "ij"
    tree.mkdir()
    (tree / "Prefs.java").write_text(
        "class Prefs {\n"
        "    static Properties props = new Properties(ijPrefs);\n"
        "    void f(InputStream s) { props.load(s); }\n"
        "    void g() { if (props != null) myprops.clear(); }\n"
        "    void h(Roi roi) { roi.props.clear(); }\n"
        "}\n", encoding="utf-8")
    (tree / "Menus.java").write_text(
        "class Menus {\n"
        "    void a() { Prefs.propsTable.clear(); }\n"
        # `ij.Prefs.*` rather than `ij.Prefs.props`: the qualified scan is line-based and a
        # commented mention of the field is a hit it is right to report, so the anchor and the
        # word boundary get one near-miss each instead of sharing a line.
        "    // import static ij.Prefs.*;\n"
        "    void b() { Prefs.loadOptions(); }\n"
        "    void c() { Prefs.load(this, null); }\n"
        "}\n", encoding="utf-8")
    (tree / "IJ.java").write_text(
        "class IJ {\n"
        "    static void x() {\n"
        "        // if (ij==null && Menus.getCommands()==null)\n"
        "        init();\n"
        "    }\n"
        "}\n", encoding="utf-8")
    return tree


def test_every_scan_reads_the_write_and_not_the_word(monkeypatch, tmp_path):
    """The five narrowings 1.54p does not exercise, each with the line that would defeat it.

    `myprops.clear()` and `roi.props.clear()` are not writes of a simple `props`; `Prefs.propsTable`
    is not the field; a commented-out import is not an import; `Prefs.loadOptions()` is not
    `Prefs.load(`; and a guard quoted in a comment is not a guard. Every one of these was a live
    mutant that survived the whole module until this fixture existed.
    """
    monkeypatch.setattr(il, "TREE", planted_tree(tmp_path))
    assert [(s["file"], s["line"]) for s in il.props_sites()] == [("ij/Prefs.java", 2),
                                                                 ("ij/Prefs.java", 3)]
    assert il.props_escapes() == {"qualified": [], "static-import": []}
    assert il.props_loaders() == ["ij/Menus.java:5"]
    assert il.init_guards() == [(4, False)]


def test_a_control_rows_dash_is_not_a_path_into_the_tree():
    """`klass_file` answers `""` for a row with no class, so the two control rows cannot collide
    with a file. Asserted rather than left to `props_rows()`, whose set they miss either way."""
    assert il.klass_file("-") == "" and il.klass_file("") == ""
    assert il.klass_file("ij.plugin.Options") == "ij/plugin/Options.java"


def test_the_field_owns_the_qualified_spelling_of_its_own_name(monkeypatch, tmp_path):
    """`props_escapes()` skips `ij/Prefs.java` when it looks for a qualified `Prefs.props`, and
    nothing in 1.54p exercises that: the file never spells its own field out.

    A guard the tree cannot fire is one nobody can tell from a deletion (#233), and the difference
    from the ones #233 deleted is that this predicate has inputs -- so it gets a planted tree
    rather than a paragraph, the way #212 kept `_WHY_SHADOW`. `Prefs` writing `Prefs.props` is
    still `Prefs`; the same line in `Menus.java` is a class outside the scoping proof reaching in.
    """
    tree = tmp_path / "ij"
    tree.mkdir()
    (tree / "Prefs.java").write_text("class Prefs { void f() { Prefs.props.clear(); } }\n",
                                     encoding="utf-8")
    monkeypatch.setattr(il, "TREE", tree)
    assert il.props_escapes() == {"qualified": [], "static-import": []}

    (tree / "Menus.java").write_text("class Menus { void f() { Prefs.props.clear(); } }\n",
                                     encoding="utf-8")
    assert il.props_escapes()["qualified"] == ["ij/Menus.java:1"]

    (tree / "Menus.java").write_text("import static ij.Prefs.props;\n", encoding="utf-8")
    assert il.props_escapes()["static-import"] == ["ij/Menus.java:1"]


def test_a_callers_own_base_and_tree_are_read_fresh_not_from_the_vendored_cache(monkeypatch, tmp_path):
    """`half` caches only the committed TSVs and the scans cache only the vendored tree: a
    same-size rewrite under `tmp_path` must be seen, never aliased to a cached read."""
    header = "command\tx\n"
    (tmp_path / "command-effects.a.tsv").write_text(header + "A\t1\n", encoding="utf-8")
    assert il.half("a", base=tmp_path) == [{"command": "A", "x": "1"}]
    (tmp_path / "command-effects.a.tsv").write_text(header + "A\t2\n", encoding="utf-8")
    assert il.half("a", base=tmp_path) == [{"command": "A", "x": "2"}]
    rows = il.half("a")
    key = next(iter(rows[0]))
    rows[0][key] = "scribbled"
    assert il.half("a")[0][key] != "scribbled"

    tree = tmp_path / "ij"
    tree.mkdir()
    (tree / "Menus.java").write_text("class M { void f() { props.clear(); } }\n", encoding="utf-8")
    monkeypatch.setattr(il, "TREE", tree)
    assert [(s["file"], s["line"]) for s in il.props_sites()] == [("ij/Menus.java", 1)]
    (tree / "Menus.java").write_text("class M { void f() { props.put(1); } }\n", encoding="utf-8")
    assert [s["text"] for s in il.props_sites()] == ["class M { void f() { props.put(1); } }"]


def test_a_fourth_write_of_the_field_is_the_rows_way_in(monkeypatch):
    """Tag `props-sites`: three writes and all three are `IJ_Props.txt` arriving. A `put` or a
    `clear` anywhere in `Prefs` would be a table a row could reach without `Prefs.load`."""
    needs_tree()
    monkeypatch.setattr(il, "PROPS_WRITES", {"ij/Prefs.java": [208, 324, 352, 999]})
    assert tags() == {"props-sites"}


def test_an_unruled_foreign_writer_is_a_reading_nobody_has_done(monkeypatch):
    """Tag `props-unruled`: 49 of the 52 sites are somebody else's table and #212's rule is that
    each one says whose. Dropping them silently is how a grep comes to look like a derivation."""
    needs_tree()
    monkeypatch.setattr(il, "PROPS_RULINGS",
                        {k: v for k, v in il.PROPS_RULINGS.items() if k != "ij/gui/Roi.java"})
    assert tags() == {"props-unruled"}


def test_a_ruling_about_a_file_that_stopped_writing_props_is_a_ruling_about_nothing(monkeypatch):
    """Tag `props-spare`: the residue goes red in both directions, which is the other half of
    #212's rule -- a ruling naming a member that has left the population is unfindable."""
    needs_tree()
    monkeypatch.setattr(il, "PROPS_RULINGS", dict(il.PROPS_RULINGS, **{"ij/Nowhere.java": "no"}))
    assert tags() == {"props-spare"}


def test_a_fourth_prefs_load_call_site_is_a_path_to_the_writes(monkeypatch):
    """Tag `props-loaders`: the two writes are inside `Prefs.load`, so its call sites are the
    entire reachability question and an unruled one is an unanswered one."""
    needs_tree()
    monkeypatch.setattr(il, "PROPS_LOADERS", dict(il.PROPS_LOADERS, **{"ij/Nowhere.java:1": "?"}))
    assert tags() == {"props-loaders"}


def test_losing_the_init_guard_lets_a_driven_row_re_enter_prefs_load(monkeypatch):
    """Tag `props-guard`: `IJ.run` is the harness's driver and `IJ.init()` is what it would reach.
    Four call sites carry the guard; the clause reads it rather than repeating the claim."""
    needs_tree()
    monkeypatch.setattr(il, "INIT_GUARD", "if (ij==null)")
    assert tags() == {"props-guard"}


def test_a_loader_in_a_rows_own_class_empties_the_argument(monkeypatch):
    """Tag `props-row`: `ij.plugin.Options` backs seven rows, so a `Prefs.load` there would put
    the call behind a label a user can click -- which is exactly the population #219 asked for."""
    needs_tree()
    site = "ij/plugin/Options.java:1"
    # Ruled as well as planted: an unruled call site is the `props-loaders` clause's business, and
    # a plant that fires two clauses cannot say which of them the suite can see.
    monkeypatch.setattr(il, "props_loaders", lambda: [site])
    monkeypatch.setattr(il, "PROPS_LOADERS", {site: "planted"})
    assert tags() == {"props-row"}


def test_the_env_table_is_what_falsifies_the_guards_second_conjunct(monkeypatch):
    """Tag `props-commands`: `init()` runs only when `Menus.getCommands()` is null, and the thing
    that says it was not is the committed env table's own row, not an argument about launches."""
    assert il.env("a")[il.COMMANDS_ROW] == "917" == il.env("b")[il.COMMANDS_ROW]
    # A recorded `0` and a missing row say the same thing -- that nothing witnessed a command
    # table -- and both have to reach the clause, which is the whole of `_positive`.
    assert il._positive("917") and not il._positive("0")
    assert not il._positive(None) and not il._positive("-")
    monkeypatch.setattr(il, "COMMANDS_ROW", "Menus.getCommands().size() (absent)")
    assert tags() == {"props-commands"}


def test_the_column_that_cannot_move_is_the_observation_that_it_did_not(monkeypatch):
    """Tag `props-cell`: the derivation says no row can move the table and this says none did,
    840 cells of it. Either half alone is weaker, which is why both are ratchets."""
    monkeypatch.setattr(il, "PROPS_CELL", "379")
    assert tags() == {"props-cell"}


def test_the_columns_one_line_of_explanation_must_stay_beside_it(monkeypatch, tmp_path):
    """Tag `props-witness`: #219's whole cost to the harness is a citation, and a ruling nothing
    checks is the thing this repository distrusts most -- so the citation is checked."""
    stand_in = tmp_path / "command_effects.js"
    stand_in.write_text(harness_without("PROPS_WITNESS"), encoding="utf-8")
    monkeypatch.setattr(il, "HARNESS", stand_in)
    assert tags() == {"props-witness"}


def test_the_props_report_names_every_member_rather_than_counting_them():
    """#212's rule is that a limit is derived as a list before its size is pinned, and the list is
    the arm: `--props` prints all 52 with the ruling that decides each."""
    needs_tree()
    text = il.props_text()
    assert "52 write(s)" in text and "49 foreign writes" in text
    assert "UNRULED" not in text
    for name in ("ij/Prefs.java", "ij/ImageJ.java", "ij/plugin/ProxySettings.java"):
        assert name in text
    assert "Menus.getCommands().size() = 917" in text


# ---------------------------------------------------------------- the asset and the exit
def test_the_asset_is_the_derivation(monkeypatch):
    """Tag `asset`: a table edited by hand stops being the derivation, so it goes red.

    Held on its own, because every other test here points `committed()` at `table()` to keep this
    clause quiet while it plants a fault elsewhere.
    """
    assert il.committed() == il.table()
    edited = [dict(r) for r in il.table()]
    edited[0]["verdict"] = "not a hazard"
    monkeypatch.setattr(il, "committed", lambda: edited)
    assert tags() == {"asset"}


def test_a_missing_asset_is_a_finding_and_not_a_pass(monkeypatch):
    """Tag `asset`, its other clause: an absent table must not read as an agreeing one."""
    monkeypatch.setattr(il, "ASSET", REPO / "docs" / "wayfinder" / "no-such-asset.tsv")
    assert tags() == {"asset"}


def test_a_note_states_a_limit_of_the_machine_and_never_fails_the_run():
    """`hard()` is what keeps an absent install from reading as a defect -- #161 measured that a
    Fiji-side reading without the install is not a reading, and this is that rule as code."""
    assert il.hard(["NOTE no install", "temp: planted"]) == ["temp: planted"]
    assert il.check(quiet=True) == 0
