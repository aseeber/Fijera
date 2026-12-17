"""The ceiling on each irreproducibility cause, held to being a derivation.

[#220](https://github.com/aseeber/PyFiji/issues/220) asked what bounds each of
`cell_reproducibility`'s eight causes from **above**. `tools/cause_bounds.py` answers it, and this
module holds the three moves the answer rests on -- plus one test per `check()` clause, because
`docs/agents/testing-instruments.md`'s standing finding is that a test asserting a non-zero exit
cannot tell one clause from another.

THE POPULATION IS THE QUESTION, NOT THE TABLE THAT SHARES ITS WORD
==================================================================
Two of #220's four proposed derivations name `outside-the-jvm.tsv` for a cause that table does not
measure. `the desktop` there is `java.awt.Desktop.open` -- starting a file browser -- and in the
census it is `java.awt.Robot.createScreenCapture`. `test_the_desktop_population_is_not_the_door`
asserts both halves by value: that neither caught row appears among the 24, and that the derived
population holds both. A module that had silently used the 24 would pass every count-shaped test
and fail this one.

A CONTROL THAT SCORES BOTH KNOWN ANSWERS `no` IS NOT A CONTROL
==============================================================
`outside_jvm`'s `reaches` column is the obvious predicate for `the network` and is refused, because
it scores both rows the census MEASURED as unreachable -- sound about the door it names, at depth
zero, and not this question. `test_the_reaches_column_is_refused_by_its_own_control` asserts the
refusal by value rather than trusting the header, and the `depth` clause fires if it stops holding.

THE PREDICATES ARE CHECKED AGAINST THE CENSUS, WHICH IS THE ONLY CONTROL THERE IS
=================================================================================
Every caught row must fall inside its own cause's candidate population; a population that misses one
is sized against the wrong question. That is the `control` clause, and `UNDERIVABLE` is the one
sanctioned way out of it -- for `*Tile`, whose difference is a second mechanism under one class
name. `stale` fires the moment a predicate grows to cover a declared row, so the exemption cannot
outlive its reason.

WHY SOME TESTS ALSO HOLD THE ASSET
==================================
`docs/wayfinder/cause-bounds.tsv` is the derivation, so a planted fault moves the table too and the
`asset` clause fires alongside the clause under test. Where that would blur the verdict these tests
point `committed()` at the rendered rows, which keeps the asset clause quiet **without silencing
it** -- `test_the_asset_is_the_derivation` holds it on its own.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import cause_bounds as cb
import cell_reproducibility as cr
import interlaunch
import outside_jvm as oj
import sampled_cells as sc
import settle_and_sweep as ss
import unreset_channel
import write_census

REPO = pathlib.Path(__file__).resolve().parent.parent

#: The figures the resolution comment and ADR 0014's addendum quote. Spelled here as well as in
#: `PINS`, because a ratchet the suite cannot see is a ratchet the suite does not hold.
CAUSES = 8
IN_SCOPE_MISSED = 4
LOOSE_WRITERS = 18
TIGHT_WRITERS = 3

#: The two rows the census measured under `the network`, and the whole of that predicate's control.
NETWORK_MEASURED = ("Cache Sample Images ", "URL...")

needs_tree = pytest.mark.skipif(not cb.TREE.exists(),
                                reason="the pinned ij1 tree is not on this box")


#: `cb.bounds()` runs 56 times in this module (once per fixture, once per planted fault, once more
#: inside `findings()`), and every run re-reads the same committed wayfinder TSVs -- 466,765
#: `csv.DictReader` rows, 60% of the module's wall time -- through five small readers. None of
#: what a test plants is a file: a plant replaces a constant, a lookup or a function in `cb`, `oj`,
#: `interlaunch` or `ss`. So each reader is served from a memo keyed on exactly what it reads, the
#: file's path, mtime and size, and a hit is handed back as a copy of every row so that nothing a test
#: mutates reaches the next. A file that cannot be stat'ed (absent, repointed at a synthetic path
#: that does not exist) bypasses the memo and runs the real reader, so its error is unchanged.
_READERS = (
    (sc, "_read", lambda path: path),
    (oj, "_read_tsv", lambda path: path),
    (write_census, "_read_tsv", lambda path: path),
    (ss, "_read", lambda path: path),
    (unreset_channel, "half",
     lambda name, base=unreset_channel.WAYFINDER: base / f"command-effects.{name}.tsv"),
)


def _stamp(path: pathlib.Path) -> tuple | None:
    try:
        stat = pathlib.Path(path).stat()
    except OSError:
        return None
    return str(path), stat.st_mtime_ns, stat.st_size


def _fresh(rows):
    """A copy no test can reach back through. `csv.DictReader` rows are a flat `str -> str` dict,
    so one `dict()` per row is a full copy -- `copy.deepcopy` of the same is 25x the cost and
    gave back none of the time the memo was written to save."""
    if isinstance(rows, dict):
        return {label: dict(row) for label, row in rows.items()}
    return [dict(row) for row in rows]


def _memoised(original, where):
    cache: dict[tuple, object] = {}

    def read(*args, **kwargs):
        stamp = _stamp(where(*args, **kwargs))
        if stamp is None:
            return original(*args, **kwargs)
        if stamp not in cache:
            cache[stamp] = original(*args, **kwargs)
        return _fresh(cache[stamp])

    return read


@pytest.fixture(scope="module", autouse=True)
def _memoised_reads():
    """Read each committed table once per module, not once per planted fault."""
    with pytest.MonkeyPatch.context() as mp:
        for module, name, where in _READERS:
            mp.setattr(module, name, _memoised(getattr(module, name), where))
        yield


@pytest.fixture()
def bounds():
    return cb.bounds()


@pytest.fixture()
def rows(bounds):
    return cb.build(bounds)


@pytest.fixture()
def asset_follows(monkeypatch):
    """Point `committed()` at the derivation, so only the clause under test can fire."""
    monkeypatch.setattr(cb, "committed", lambda: cb.render(cb.build(cb.bounds())))


@pytest.fixture()
def derived_follows(monkeypatch):
    """For the tests that mutate a `Bound` rather than a lookup.

    Those move the asset AND every pin, so three clauses fire and the verdict says nothing about
    which. This re-points both derived-from-the-rows clauses at the MUTATED build -- so `asset`
    and `pin` cannot fire, and anything that does is the clause under test. It silences neither
    in general: `test_the_asset_is_the_derivation` and `test_pin_fires_in_both_directions` hold
    each on its own.
    """
    def follow(bounds):
        rows = cb.build(bounds)
        monkeypatch.setattr(cb, "committed", lambda: cb.render(rows))
        for name, live in cb.counts(rows).items():
            monkeypatch.setitem(cb.PINS, name, live)
        return rows

    return follow


def tags(rows=None, bounds=None):
    return {f.split(":", 1)[0] for f in cb.findings(rows, bounds)}


def by_cause(rows):
    return {r["cause"]: r for r in rows}


# ------------------------------------------------------------------- the bounds stand as read

def test_the_bounds_are_green_and_cover_every_cause(rows, bounds):
    assert cb.findings(rows, bounds) == []
    assert {r["cause"] for r in rows} == set(cr.CLASSES)
    assert len(rows) == CAUSES


def test_what_two_runs_missed_is_four_rows_and_they_are_named(rows):
    """The ticket's third acceptance criterion, by value. A count alone would pass with the
    wrong rows in it, and two of the four are the whole argument for option 1.

    `Capture Image` is here because the first version of this module DROPPED it, on a reading
    of `ScreenGrabber.captureImage()` that the pinned tree refutes. Named by value so the
    correction cannot be undone by a count that still adds up.
    """
    assert cb.missed_rows(rows, in_scope=True) == [
        "Capture Image", "Neuron (5 channels)", "Select Next Lane", "Stack to Images"]
    assert len(cb.missed_rows(rows, in_scope=True)) == IN_SCOPE_MISSED


def test_the_distinct_count_is_not_the_column_sum(rows):
    """`Select Next Lane` reaches two causes, so summing the per-cause columns counts it twice.
    The report leads with the distinct figure and this asserts the two genuinely differ -- a
    module that had summed the columns would pass every other test here."""
    column_sum = sum(int(r["missed"]) for r in rows)
    assert column_sum > len(cb.missed_rows(rows))
    both = [r["cause"] for r in rows
            if "Select Next Lane" in r["missed_labels"].split(";")]
    assert sorted(both) == ["a modal the dismisser may not see", "the row does not terminate"]


# ------------------------------------------------------------------- the two mis-sized causes

def test_the_desktop_population_is_not_the_door(rows):
    """#220 sized this cause off `door=desktop`, which is a different door with the same word."""
    door = {r["label"] for r in oj.build() if r["door"] == "desktop"}
    caught = set(cb.caught()["the desktop"])
    assert caught == {"Capture Screen", "Capture Delayed..."}
    assert not (caught & door), "the caught rows are not among the rows #220 pointed at"
    assert int(by_cause(rows)["the desktop"]["candidates"]) == 3
    assert len(door) == 24


@needs_tree
def test_every_screengrabber_arm_reaches_a_robot_and_none_is_dropped(rows):
    """The blocker this module shipped with, held by value.

    `captureImage()` spans ScreenGrabber.java:57-87 and constructs a Robot at :78 -- the first
    version read to :60, saw `IJ.getImage()`, and dropped the `image` arm. Two `new Robot()`
    sites, one per method, both reachable, so the predicate drops nothing. Asserting the SITE
    lines rather than the class list is the point: `robot_classes()` was right and the per-arm
    split under it was wrong, and no count of classes could tell.
    """
    assert cb.robot_sites() == [48, 78]
    assert len(cb.robot_sites()) == cb.SCREEN_ROBOT_SITES
    src = (cb.TREE / "ij/plugin/ScreenGrabber.java").read_text(encoding="utf-8")
    body = src.splitlines()[56:87]          # captureImage(), 1-based :57-:87
    assert any("new Robot()" in l for l in body)
    assert any("createScreenCapture" in l for l in body)
    row = by_cause(rows)["the desktop"]
    assert row["keeps"] == "3" and row["drops"] == "0"
    assert row["missed_labels"] == "Capture Image"


def test_the_clipboard_population_is_every_row_the_harness_probes(rows):
    """The seven `door=clipboard` rows can WRITE the channel; the rows at risk from it are the
    rows the witness reads, which is all of them."""
    door = [r["label"] for r in oj.build() if r["door"] == "clipboard"]
    assert len(door) == 7
    candidates = int(by_cause(rows)["a channel outside the JVM"]["candidates"])
    assert candidates == sum(1 for r in sc.half_a().values()
                             if r["after_all"] != sc.join.NO_SNAPSHOT)
    assert candidates > len(door) * 50


def test_the_two_missed_channel_rows_were_already_measured(rows):
    """Neither needed a sweep: `unreset-channel.tsv` has held them since #178, in half b, which
    is where a census comparing two runs of specimen a cannot look.

    The predicate is `in_changed` and NOT `kind`. Screening on `kind` for the moves that are not
    the row doing its job reads right and drops `Copy to System`, whose `kind` is `door` and which
    the census measured under this cause -- its own write is its job, and what moved its
    fingerprint is the `before` it read. The `keeps` clause is what refused that, so the kept set
    is asserted here by value rather than remembered.
    """
    import unreset_channel

    moved = [r for r in unreset_channel.table()
             if r["in_changed"] == cb.CHANNEL_IN_WINDOW]
    assert {r["label"] for r in moved} == {
        "Home", "Copy to System", "Neuron (5 channels)", "Start Animation [\\]"}
    assert {r["half"] for r in moved
            if r["label"] not in ("Home", "Copy to System")} == {"b"}
    row = by_cause(rows)["a channel outside the JVM"]
    assert row["missed_labels"] == "Neuron (5 channels)"
    assert row["cross_labels"] == "Start Animation [\\]"


# ------------------------------------------------------------------- the refused predicates

def test_the_reaches_column_is_refused_by_its_own_control():
    """Both measured network rows read `reaches=no`, which is why that column is not the
    predicate -- asserted by value so the header's argument cannot rot silently."""
    network = {r["label"]: r for r in oj.build() if r["door"] == "network"}
    for label in NETWORK_MEASURED:
        assert network[label]["reaches"] == "no"
        assert label in cr.CENSUS
    # and it is right for the three classes whose door is at depth zero. Asserted by VALUE,
    # not by a loop: the loop this replaced could not fail -- only `Update ImageJ...` is
    # `reaches=yes` among those classes and it is `excluded=yes`, so the `or` short-circuited
    # true on the one row it ever saw, and the branch behind it was an unrecorded equivalent
    # mutant. Review finding, #220.
    depth_zero_reaching = sorted(r["label"] for r in network.values()
                                 if r["klass"] in cb.NETWORK_DEPTH_ZERO
                                 and r["reaches"] == "yes")
    assert depth_zero_reaching == ["Update ImageJ..."]
    assert network["Update ImageJ..."]["excluded"] == "yes"
    # excluded rows never ran, so they have no cell and the predicate must not keep them
    assert "Update ImageJ..." not in cb.bound_network().kept


def test_the_loose_writer_predicate_is_computed_rather_than_dismissed(rows):
    """#220's own predicate keeps 18 of 19 and the mechanism predicate keeps 3, so what this
    module knows is a bracket. Both ends are asserted; publishing only one would hide it."""
    assert len(cb.loose_writers()) == LOOSE_WRITERS
    assert int(by_cause(rows)["a file this row wrote"]["keeps"]) == TIGHT_WRITERS
    inside = {r["label"] for r in write_census.census() if int(r["inside_w"]) > 0}
    assert sorted(inside - set(cb.loose_writers())) == ["Measure..."]


def test_latency_alone_does_not_separate_a_fetch_and_bytes_per_ms_does_part_way():
    """The first predicate tried for the network, refused by measurement: a cached row reads
    longer than the fetching one. Both halves asserted, because a test of only the second would
    pass with the refusal deleted."""
    a = sc.half_a()
    assert int(a["Nile Bend"]["ms"]) > int(a["URL..."]["ms"])
    aggregate, above, below = cb.throughput()
    assert len(above) + len(below) == 36
    assert next(label for _rate, label in above) == "Malaria Sporozoites (9.2MB)"
    assert all(rate > aggregate for rate, _l in above)
    assert all(rate <= aggregate for rate, _l in below)


@needs_tree
def test_the_mechanism_scan_returns_a_superset_and_the_spare_is_nameable():
    """The evidence the writer scan was not narrowed until only the answer remained."""
    sites = cb.zip_entry_sites()
    assert "ij/io/FileSaver.java" in sites
    assert "ij/plugin/frame/RoiManager.java" in sites
    # and the spare is MEASURED rather than argued: that class does back a reference row, and the
    # row wrote nothing at all, so the walk cannot reach the mechanism through it.
    spare = [r for r in write_census.census() if r["klass"] == "ij.plugin.frame.RoiManager"]
    assert [r["label"] for r in spare] == ["ROI Manager..."]
    assert [int(r["events"]) for r in spare] == [0]


@needs_tree
def test_the_new_image_arm_is_refused_by_measurement_not_by_reading():
    """Two independently launched JVMs agree on these rows' pixels, which a noise fill cannot do."""
    joined = sc.joined_rows()
    for label in cb.NEW_IMAGE_ROWS:
        row = joined[label]
        px_a = sc.terms(row["after_a"], label)["img.px"]
        px_b = sc.terms(row["after_b"], label)["img.px"]
        assert px_a == px_b and px_a


# ------------------------------------------------------------------- one test per clause

def test_uncovered_fires_for_a_cause_no_bound_derives(monkeypatch, asset_follows):
    monkeypatch.setitem(cr.CLASSES, "a ninth thing", "invented for this test")
    assert tags() == {"uncovered"}


def test_spare_fires_for_a_cause_the_vocabulary_does_not_own(derived_follows, bounds):
    bounds[0].cause = "a cause of this module's own"
    rows = derived_follows(bounds)
    assert tags(rows, bounds) == {"spare", "uncovered", "order"}


def test_order_fires_when_a_cause_is_not_in_the_report_order(monkeypatch, asset_follows):
    monkeypatch.setattr(cb, "ORDER", cb.ORDER[:-1])
    assert tags() == {"order"}


def test_control_fires_when_a_caught_row_is_outside_its_population(derived_follows, bounds):
    race = next(b for b in bounds if b.cause == "a race in the harness")
    race.candidates = [c for c in race.candidates if c != "Orthogonal Views"]
    race.kept = [k for k in race.kept if k != "Orthogonal Views"]
    assert tags(derived_follows(bounds), bounds) == {"control"}


def test_keeps_fires_when_a_predicate_drops_its_own_control(derived_follows, bounds):
    """The clause the mutation pass asked for, and it found a real defect in this module's first
    channel predicate before any mutant did. `control` cannot see this: the row stays in the
    candidate population and only the predicate's answer moves."""
    net = next(b for b in bounds if b.cause == "the network")
    net.kept = [k for k in net.kept if k != "Cache Sample Images "]
    assert tags(derived_follows(bounds), bounds) == {"keeps"}


def test_stale_fires_when_the_predicate_grows_to_cover_an_exempt_row(derived_follows, bounds):
    race = next(b for b in bounds if b.cause == "a race in the harness")
    race.candidates = sorted([*race.candidates, "*Tile"])
    race.kept = sorted([*race.kept, "*Tile"])
    assert tags(derived_follows(bounds), bounds) == {"stale"}


def test_unmeasured_fires_for_an_exemption_with_nothing_to_be_about(monkeypatch, asset_follows):
    monkeypatch.setitem(cb.UNDERIVABLE, "the network", {"Blobs": "invented for this test"})
    assert tags() == {"unmeasured"}


def test_depth_fires_when_reaches_stops_scoring_the_measured_rows_no(monkeypatch, asset_follows):
    real = oj.build

    def scored(*a, **k):
        out = real(*a, **k)
        for row in out:
            if row["label"] in NETWORK_MEASURED:
                row["reaches"] = "yes"
        return out

    monkeypatch.setattr(oj, "build", scored)
    assert "depth" in tags()


def test_cached_fires_when_a_sample_arm_stops_resolving_in_the_cache(monkeypatch,
                                                                    asset_follows):
    """The clause the mutation pass earned: two mutants survived because breaking an arm still
    produced the right answer through the fall-through, so the ONLY thing that catches a wrong
    derivation there is asserting what the arms resolve to."""
    real = cb.sample_cache()
    monkeypatch.setattr(cb, "sample_cache",
                        lambda: {k: v for k, v in real.items() if k != "blobs.gif"})
    assert "cached" in tags()


def test_every_sample_arm_but_two_is_a_name_the_committed_cache_holds():
    """The network narrowing, by value. 36 of the 38 `URLOpener` arms are filenames the cache
    holds and short-circuit before any URL is opened; the two that are not are the caching row
    itself and the dialog."""
    assert cb.uncached_sample_arms() == sorted(cb.NOT_A_SAMPLE_NAME)
    urlopener = [r for r in oj.build() if r["klass"] == "ij.plugin.URLOpener"]
    assert len(urlopener) == 38
    assert len(cb.sample_cache()) == 36


def test_cache_fires_when_the_snapshot_and_the_probe_disagree(monkeypatch, asset_follows):
    monkeypatch.setattr(cb, "sample_cache", lambda: {"blobs.gif": 1})
    assert "cache" in tags()


def test_fixedpoint_fires_when_the_cache_stops_being_terminal(monkeypatch, asset_follows):
    monkeypatch.setattr(interlaunch, "cache_is_terminal", lambda: (False, "planted"))
    assert tags() == {"fixedpoint"}


def test_dialog_fires_when_the_row_stops_opening_the_dialogs_default(monkeypatch, asset_follows):
    monkeypatch.setattr(cb, "URL_DIALOG_DEFAULT", "somethingelse.gif")
    assert "dialog" in tags()


@needs_tree
def test_robot_fires_when_the_tree_stops_holding_exactly_one_capture_class(monkeypatch,
                                                                          asset_follows):
    monkeypatch.setattr(cb, "robot_classes",
                        lambda: ["ij/plugin/ScreenGrabber.java", "ij/plugin/Invented.java"])
    assert tags() == {"robot"}


@needs_tree
def test_sites_fires_when_the_per_arm_grain_moves(monkeypatch, asset_follows):
    """The clause that exists because a count of CLASSES passed while the split under it was
    wrong. `robot` and `sites` are two grains of one reading and both are needed."""
    monkeypatch.setattr(cb, "SCREEN_ROBOT_SITES", 1)
    assert tags() == {"sites"}


@needs_tree
def test_random_fires_when_the_trees_unseeded_draw_files_move(monkeypatch, asset_follows):
    """`RANDOM_ARMS` is authored -- no query tells a reachable `new Random()` from an
    unreachable one -- but the file set it was read out of is a grep, and this holds it."""
    monkeypatch.setattr(cb, "RANDOM_FILES", cb.RANDOM_FILES[:-1])
    assert tags() == {"random"}


@needs_tree
def test_scan_fires_when_a_mechanism_grep_stops_returning_its_own_file(monkeypatch,
                                                                      asset_follows):
    """Two of the three mechanism scans had no caller at all until this was reviewed, so
    "each grepped tree-wide" described how they were found and nothing the module ran."""
    monkeypatch.setitem(cb.MECHANISM_SCANS, "an append behind an unchecked delete",
                        (lambda: ["ij/plugin/Nowhere.java"], "ij/plugin/FITS_Writer.java"))
    assert tags() == {"scan"}


@needs_tree
def test_all_three_mechanism_scans_run_and_each_returns_its_own_file():
    """The claim the `scan` clause makes good on, asserted by value."""
    for name, (scan, expect) in cb.MECHANISM_SCANS.items():
        hits = scan()
        assert expect in hits, (name, hits)
    assert len(cb.MECHANISM_SCANS) == 3


@needs_tree
def test_superset_fires_when_the_zip_scan_loses_its_spare(monkeypatch, asset_follows):
    monkeypatch.setattr(cb, "zip_entry_sites", lambda: ["ij/io/FileSaver.java"])
    assert tags() == {"superset"}


@needs_tree
def test_mechanism_fires_for_an_arm_no_row_has(monkeypatch, asset_follows):
    monkeypatch.setitem(cb.WRITE_MECHANISMS, ("ij.plugin.Invented", "nope"),
                        ("invented", "for this test"))
    assert "mechanism" in tags()


@needs_tree
def test_newimage_fires_when_the_measurement_refusing_the_noise_fill_goes(monkeypatch,
                                                                         asset_follows):
    # `Internal Clipboard` is the discriminating row: it is `specimen-dependent`, so its two
    # halves carry DIFFERENT pixel digests -- which is what a noise fill would look like.
    monkeypatch.setattr(cb, "NEW_IMAGE_ROWS", ("Image...", "Internal Clipboard"))
    assert "newimage" in tags()


@needs_tree
def test_newimage_fires_when_the_row_leaves_the_reference_entirely(monkeypatch, asset_follows):
    """The other arm of the same clause. Without this the branch is a guaranteed mutation
    survivor -- `check_clauses` reports it as NEVER FIRES, which is a proof and not a suspicion."""
    monkeypatch.setattr(cb, "NEW_IMAGE_ROWS", ("Image...", "a row no reference holds"))
    assert "newimage" in tags()


def test_downstream_fires_when_the_park_moves(monkeypatch, asset_follows):
    monkeypatch.setattr(ss, "DOWNSTREAM", ss.DOWNSTREAM + 1)
    assert tags() == {"downstream"}


def test_pin_fires_in_both_directions(monkeypatch, asset_follows):
    """Both offsets computed from the live figure, so neither half can accidentally set the pin
    to the true value and assert a finding that cannot fire."""
    live = cb.counts()["keeps"]
    for planted in (live - 1, live + 1):
        monkeypatch.setitem(cb.PINS, "keeps", planted)
        assert tags() == {"pin"}


def test_the_asset_is_the_derivation(rows):
    """Held on its own, so the `asset_follows` fixture above silences nothing."""
    assert cb.committed() == cb.render(rows)
    assert cb.ASSET.relative_to(REPO).as_posix() == "docs/wayfinder/cause-bounds.tsv"


def test_asset_fires_when_the_table_is_not_what_the_module_derives(monkeypatch):
    monkeypatch.setattr(cb, "committed", lambda: "cause\tcandidates\n")
    assert tags() == {"asset"}


def test_the_asset_comparison_survives_a_crlf_checkout(monkeypatch, tmp_path):
    """`core.autocrlf=true` checks this file out CRLF on a fresh clone while `--write` writes it
    LF. A byte comparison would read red there and green here, which is the failure
    `.gitattributes`' own first comment block was written about."""
    crlf = tmp_path / "cause-bounds.tsv"
    crlf.write_bytes(cb.ASSET.read_bytes().replace(b"\n", b"\r\n"))
    monkeypatch.setattr(cb, "ASSET", crlf)
    assert "asset" not in tags()


# ------------------------------------------------------------------- the arms

def test_check_is_green_and_the_report_and_loose_arms_run(capsys):
    assert cb.main(["--check"]) == 0
    assert cb.main(["--loose"]) == 0
    out = capsys.readouterr().out
    assert "MB/s" in out and "does not separate them" in out


def test_grep_tree_bypasses_cache_for_monkeypatched_tree(tmp_path, monkeypatch):
    """The vendored tree is memoised; any other `TREE` is read fresh, including after a rewrite."""
    (tmp_path / "ij").mkdir()
    java = tmp_path / "ij" / "A.java"
    java.write_text("class A { Robot r; }\n", encoding="utf-8")
    monkeypatch.setattr(cb, "TREE", tmp_path)
    assert cb.grep_tree("Robot") == ["ij/A.java"]
    java.write_text("class A { Rabbit r; }\n", encoding="utf-8")
    assert cb.grep_tree("Robot") == []
    assert cb.grep_tree("Rabbit") == ["ij/A.java"]
